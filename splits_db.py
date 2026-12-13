"""Splits (/split): datos, cálculo y cierre. Sin Discord: solo SQLite y matemática.

Cálculo (todo en enteros de silver, redondeando siempre hacia abajo):
    bruto           = total + Σ looteado de los looters
    reparación tot. = reparación + Σ reparación de los looters
    neto            = bruto − reparación tot.            (si da negativo se toma 0)
    tax de venta    = neto × tax_venta %
    tax de guild    = neto × tax_guild %
    tax looter (c/u)= (looteado − reparación del looter, mínimo 0) × tax_looter %
    a splitear      = neto − tax de venta − tax de guild − Σ tax looters
    por persona     = a splitear ÷ cantidad de personas listadas
Al cerrar: cada persona listada recibe `por persona` y cada looter recibe además su tax looter.
"""
import math
import json
import sqlite3
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Dict, Iterable, List, Optional, Tuple

import economy_db as eco
from dbutil import connect, utcnow_iso, write_tx

DEFAULT_TAX_SALE = 20.0
DEFAULT_TAX_GUILD = 5.0
DEFAULT_TAX_LOOTER = 10.0
MAX_PEOPLE = 300
MAX_LOOTERS = 25
MAX_TITLE, MAX_TEXT = 100, 60

SCHEMA = """
CREATE TABLE IF NOT EXISTS splits (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id         INTEGER NOT NULL,
    title            TEXT NOT NULL,
    tab              TEXT,
    city             TEXT,
    role_id          INTEGER,
    total            INTEGER NOT NULL DEFAULT 0,
    repair           INTEGER NOT NULL DEFAULT 0,
    tax_sale         REAL NOT NULL DEFAULT 20,
    tax_guild        REAL NOT NULL DEFAULT 5,
    tax_looter       REAL NOT NULL DEFAULT 10,
    channel_id       INTEGER,
    message_id       INTEGER,
    thread_id        INTEGER,
    list_message_id  INTEGER,
    data_message_id  INTEGER,
    creator_id       INTEGER NOT NULL,
    status           TEXT NOT NULL DEFAULT 'open',    -- open | closing | closed | cancelled
    created_at       TEXT NOT NULL,
    closed_at        TEXT,
    closed_by        INTEGER,
    source_cta_id    INTEGER,                          -- CTA de la que salió este split (NULL = creado a mano)
    kind             TEXT NOT NULL DEFAULT 'normal',   -- normal | ava (scouts con pago fijo, sin looters)
    bolsitas         INTEGER NOT NULL DEFAULT 0,       -- se suma al total a splitear (sin pagar taxes)
    scout_pay        INTEGER NOT NULL DEFAULT 0,       -- pago fijo por scout (solo kind=ava)
    pay_round        INTEGER NOT NULL DEFAULT 0,       -- cuántas veces se pagó (0 = nunca; >=1 y abierto = en edición)
    edit_snapshot    TEXT                              -- copia de los datos al reabrir, para poder cancelar la edición
);
CREATE TABLE IF NOT EXISTS split_payouts (             -- lo que se le acreditó a cada persona en cada pago
    split_id INTEGER NOT NULL,
    round    INTEGER NOT NULL,
    user_id  INTEGER NOT NULL,
    amount   INTEGER NOT NULL,
    PRIMARY KEY (split_id, round, user_id)
);
CREATE TABLE IF NOT EXISTS split_scouts (
    split_id INTEGER NOT NULL,
    user_id  INTEGER NOT NULL,
    pos      INTEGER NOT NULL,
    PRIMARY KEY (split_id, user_id)
);
CREATE TABLE IF NOT EXISTS split_requests (            -- anotados después del cierre de la CTA: el organizador decide
    split_id   INTEGER NOT NULL,
    user_id    INTEGER NOT NULL,
    slot_no    INTEGER,
    status     TEXT NOT NULL DEFAULT 'pending',        -- pending | accepted | rejected
    message_id INTEGER,
    created_at TEXT NOT NULL,
    decided_by INTEGER,
    PRIMARY KEY (split_id, user_id)
);
CREATE INDEX IF NOT EXISTS idx_split_requests_msg ON split_requests(message_id);
CREATE TABLE IF NOT EXISTS split_suggestions (          -- el bot sugiere sacar (anotado sin conectarse) o sumar (estuvo en el killboard sin anotarse)
    split_id   INTEGER NOT NULL,
    user_id    INTEGER NOT NULL,
    kind       TEXT NOT NULL,                           -- remove (sin conectarse) | nokb (no salió en el killboard) | add
    status     TEXT NOT NULL DEFAULT 'pending',         -- pending | accepted | rejected | void
    message_id INTEGER,
    created_at TEXT NOT NULL,
    decided_by INTEGER,
    PRIMARY KEY (split_id, user_id, kind)
);
CREATE INDEX IF NOT EXISTS idx_split_suggestions_msg ON split_suggestions(message_id);
CREATE TABLE IF NOT EXISTS split_people (
    split_id INTEGER NOT NULL,
    user_id  INTEGER NOT NULL,
    pos      INTEGER NOT NULL,
    PRIMARY KEY (split_id, user_id)
);
CREATE TABLE IF NOT EXISTS split_half (                -- (solo AVA) personas que cobran la mitad de la parte de la lista general
    split_id INTEGER NOT NULL,
    user_id  INTEGER NOT NULL,
    pos      INTEGER NOT NULL,
    PRIMARY KEY (split_id, user_id)
);
CREATE TABLE IF NOT EXISTS split_looters (
    split_id INTEGER NOT NULL,
    user_id  INTEGER NOT NULL,
    looted   INTEGER NOT NULL DEFAULT 0,
    repair   INTEGER NOT NULL DEFAULT 0,
    tax_pct  REAL,                                    -- NULL = usa el tax looter por defecto del split
    pos      INTEGER NOT NULL,
    PRIMARY KEY (split_id, user_id)
);
CREATE INDEX IF NOT EXISTS idx_splits_thread ON splits(thread_id);
CREATE INDEX IF NOT EXISTS idx_splits_message ON splits(message_id);
"""


class SplitError(ValueError):
    """Mensaje que se le puede mostrar tal cual a quien lo causó."""


@dataclass
class Looter:
    user_id: int
    looted: int = 0
    repair: int = 0
    tax_pct: Optional[float] = None


@dataclass
class Split:
    id: int
    guild_id: int
    title: str
    tab: Optional[str]
    city: Optional[str]
    role_id: Optional[int]
    total: int
    repair: int
    tax_sale: float
    tax_guild: float
    tax_looter: float
    channel_id: Optional[int]
    message_id: Optional[int]
    thread_id: Optional[int]
    list_message_id: Optional[int]
    data_message_id: Optional[int]
    creator_id: int
    status: str
    source_cta_id: Optional[int] = None
    kind: str = "normal"
    bolsitas: int = 0
    scout_pay: int = 0
    pay_round: int = 0
    edit_snapshot: Optional[str] = None
    scouts: List[int] = field(default_factory=list)
    people: List[int] = field(default_factory=list)
    half: List[int] = field(default_factory=list)
    looters: List[Looter] = field(default_factory=list)

    @property
    def is_ava(self) -> bool:
        return self.kind == "ava"

    @property
    def is_editing(self) -> bool:
        """Split ya pagado que se reabrió para corregirlo: el pago anterior sigue vigente hasta confirmar."""
        return self.status == "open" and self.pay_round > 0

    @property
    def is_open(self) -> bool:
        return self.status == "open"

    def looter_pct(self, lt: Looter) -> float:
        return self.tax_looter if lt.tax_pct is None else lt.tax_pct


@dataclass
class Calc:
    looted_total: int
    repair_total: int
    gross: int
    net: int
    sale_tax: int
    guild_tax: int
    looter_taxes: Dict[int, int]
    to_split: int
    people: int
    per_person: int
    leftover: int
    scouts_total: int = 0
    half: int = 0                 # cantidad de personas de la lista "mitad"
    per_half: int = 0             # lo que cobra cada una (la mitad de per_person)

    @property
    def looter_tax_total(self) -> int:
        return sum(self.looter_taxes.values())


def _floor(x: Decimal) -> int:
    return int(math.floor(x))


def compute(s: Split) -> Calc:
    looters = [] if s.is_ava else s.looters                  # en el split ava no hay looters
    looted_total = sum(l.looted for l in looters)
    repair_total = s.repair + sum(l.repair for l in looters)
    gross = s.total + looted_total                          # las bolsitas NO suman acá: no pagan taxes
    net = max(gross - repair_total, 0)
    sale = _floor(Decimal(net) * Decimal(str(s.tax_sale)) / 100)
    guild = _floor(Decimal(net) * Decimal(str(s.tax_guild)) / 100)
    lt = {l.user_id: _floor(Decimal(max(l.looted - l.repair, 0)) * Decimal(str(s.looter_pct(l))) / 100) for l in looters}
    scouts_total = s.scout_pay * len(s.scouts) if s.is_ava else 0
    to_split = max(net - sale - guild - sum(lt.values()) - scouts_total, 0) + s.bolsitas      # las bolsitas se suman al total a splitear
    n = len(s.people)
    h = len(s.half) if s.is_ava else 0
    if h:                                                   # la lista mitad cobra la mitad de la parte: el total se divide en "medias partes"
        unit = to_split // (2 * n + h)
        return Calc(looted_total, repair_total, gross, net, sale, guild, lt, to_split, n, 2 * unit, to_split - unit * (2 * n + h), scouts_total, h, unit)
    per = to_split // n if n else 0
    return Calc(looted_total, repair_total, gross, net, sale, guild, lt, to_split, n, per, to_split - per * n, scouts_total)


# ---------- validaciones ----------
def parse_money(text, *, field_name: str, allow_zero: bool = True) -> int:
    t = (text or "").strip()
    if t in ("", "0") and allow_zero:
        return 0
    try:
        v = eco.parse_amount(t)
    except Exception as exc:
        raise SplitError(f"{field_name}: {exc}") from None
    if v > eco.MAX_AMOUNT:
        raise SplitError(f"{field_name}: el valor es demasiado grande.")
    return v


def parse_pct(text, *, field_name: str) -> float:
    t = (text or "").strip().replace("%", "").replace(",", ".")
    try:
        d = Decimal(t)
    except (InvalidOperation, ValueError):
        raise SplitError(f"{field_name}: poné un porcentaje válido (ej: 20 o 7.5).") from None
    if not d.is_finite() or d < 0 or d > 100:
        raise SplitError(f"{field_name}: tiene que estar entre 0 y 100.")
    return float(d)


def _clean(text: Optional[str], limit: int, name: str, required: bool = False) -> Optional[str]:
    t = " ".join((text or "").split())
    if not t:
        if required:
            raise SplitError(f"{name}: no puede estar vacío.")
        return None
    if len(t) > limit:
        raise SplitError(f"{name}: máximo {limit} caracteres.")
    return t


# ---------- carga ----------
def init_schema(db_path: str) -> None:
    conn = connect(db_path)
    try:
        conn.executescript(SCHEMA)
        cols = {r[1] for r in conn.execute("PRAGMA table_info(splits)")}
        if "source_cta_id" not in cols:                      # base creada antes de esta columna
            conn.execute("ALTER TABLE splits ADD COLUMN source_cta_id INTEGER")
            conn.commit()
        if "mirror_message_id" not in {r[1] for r in conn.execute("PRAGMA table_info(split_requests)")}:
            conn.execute("ALTER TABLE split_requests ADD COLUMN mirror_message_id INTEGER")
            conn.commit()
        for col, ddl in (("kind", "TEXT NOT NULL DEFAULT 'normal'"), ("bolsitas", "INTEGER NOT NULL DEFAULT 0"),
                         ("scout_pay", "INTEGER NOT NULL DEFAULT 0"),
                         ("pay_round", "INTEGER NOT NULL DEFAULT 0"), ("edit_snapshot", "TEXT")):
            if col not in {r[1] for r in conn.execute("PRAGMA table_info(splits)")}:
                conn.execute(f"ALTER TABLE splits ADD COLUMN {col} {ddl}")
                conn.commit()
    finally:
        conn.close()


_COLS = ("id, guild_id, title, tab, city, role_id, total, repair, tax_sale, tax_guild, tax_looter, channel_id, message_id, "
         "thread_id, list_message_id, data_message_id, creator_id, status, source_cta_id, kind, bolsitas, scout_pay, pay_round, edit_snapshot")


def _load(conn: sqlite3.Connection, split_id: int) -> Optional[Split]:
    r = conn.execute(f"SELECT {_COLS} FROM splits WHERE id = ?", (split_id,)).fetchone()
    if r is None:
        return None
    s = Split(*tuple(r))
    s.people = [int(x["user_id"]) for x in conn.execute("SELECT user_id FROM split_people WHERE split_id=? ORDER BY pos", (split_id,))]
    s.scouts = [int(x["user_id"]) for x in conn.execute("SELECT user_id FROM split_scouts WHERE split_id=? ORDER BY pos", (split_id,))]
    s.half = [int(x["user_id"]) for x in conn.execute("SELECT user_id FROM split_half WHERE split_id=? ORDER BY pos", (split_id,))]
    s.looters = [Looter(int(x["user_id"]), int(x["looted"]), int(x["repair"]), x["tax_pct"])
                 for x in conn.execute("SELECT user_id, looted, repair, tax_pct FROM split_looters WHERE split_id=? ORDER BY pos", (split_id,))]
    return s


def get_split(db_path: str, split_id: int) -> Optional[Split]:
    conn = connect(db_path)
    try:
        return _load(conn, split_id)
    finally:
        conn.close()


def _find(db_path: str, col: str, value: int) -> Optional[Split]:
    conn = connect(db_path)
    try:
        r = conn.execute(f"SELECT id FROM splits WHERE {col} = ? ORDER BY id DESC LIMIT 1", (value,)).fetchone()
        return _load(conn, int(r["id"])) if r else None
    finally:
        conn.close()


def find_by_thread(db_path: str, thread_id: int) -> Optional[Split]:
    return _find(db_path, "thread_id", thread_id)


def find_by_cta(db_path: str, cta_id: int) -> Optional[Split]:
    return _find(db_path, "source_cta_id", cta_id)


def closed_by(db_path: str, split_id: int) -> Optional[int]:
    """Quién cerró (pagó) el split; None si no está cerrado."""
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT closed_by FROM splits WHERE id=? AND status='closed'", (split_id,)).fetchone()
        return int(r["closed_by"]) if r and r["closed_by"] else None
    finally:
        conn.close()


def find_by_message(db_path: str, message_id: int) -> Optional[Split]:
    return _find(db_path, "message_id", message_id)


def _next_pos(conn, table: str, split_id: int) -> int:
    r = conn.execute(f"SELECT COALESCE(MAX(pos), 0) + 1 AS p FROM {table} WHERE split_id=?", (split_id,)).fetchone()
    return int(r["p"])


def _require_open(conn, split_id: int) -> None:
    r = conn.execute("SELECT status FROM splits WHERE id=?", (split_id,)).fetchone()
    if r is None:
        raise SplitError("Ese split no existe.")
    if r["status"] != "open":
        raise SplitError("Ese split ya está cerrado: no se puede modificar.")


# ---------- alta y edición ----------
def create_split(db_path: str, *, guild_id: int, creator_id: int, title: str, tab: Optional[str] = None, city: Optional[str] = None,
                 role_id: Optional[int] = None, total: int = 0, repair: int = 0,
                 people: Iterable[int] = (), looters: Iterable[int] = (), source_cta_id: Optional[int] = None,
                 kind: str = "normal", bolsitas: int = 0, scouts: Iterable[int] = (), scout_pay: int = 0) -> int:
    title = _clean(title, MAX_TITLE, "Título", required=True)
    tab, city = _clean(tab, MAX_TEXT, "Tab"), _clean(city, MAX_TEXT, "City")
    people_l = list(dict.fromkeys(int(p) for p in people))
    looters_l = list(dict.fromkeys(int(p) for p in looters)) if kind != "ava" else []
    scouts_l = list(dict.fromkeys(int(p) for p in scouts)) if kind == "ava" else []
    if len(scouts_l) > MAX_PEOPLE:
        raise SplitError(f"Máximo {MAX_PEOPLE} scouts.")
    for l in looters_l:
        if l not in people_l:
            people_l.append(l)
    if len(people_l) > MAX_PEOPLE:
        raise SplitError(f"Máximo {MAX_PEOPLE} personas en un split (hay {len(people_l)}).")
    if len(looters_l) > MAX_LOOTERS:
        raise SplitError(f"Máximo {MAX_LOOTERS} looters.")
    conn = connect(db_path)
    try:
        with write_tx(conn):
            cur = conn.execute(
                "INSERT INTO splits(guild_id, title, tab, city, role_id, total, repair, tax_sale, tax_guild, tax_looter, creator_id, status, created_at, source_cta_id, kind, bolsitas, scout_pay) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?, 'open', ?, ?, ?, ?, ?)",
                (guild_id, title, tab, city, role_id, total, repair, DEFAULT_TAX_SALE, DEFAULT_TAX_GUILD, DEFAULT_TAX_LOOTER, creator_id, utcnow_iso(), source_cta_id, kind, bolsitas, scout_pay))
            sid = int(cur.lastrowid)
            for i, uid in enumerate(people_l, 1):
                conn.execute("INSERT INTO split_people(split_id, user_id, pos) VALUES (?,?,?)", (sid, uid, i))
            for i, uid in enumerate(looters_l, 1):
                conn.execute("INSERT INTO split_looters(split_id, user_id, pos) VALUES (?,?,?)", (sid, uid, i))
            for i, uid in enumerate(scouts_l, 1):
                conn.execute("INSERT INTO split_scouts(split_id, user_id, pos) VALUES (?,?,?)", (sid, uid, i))
            return sid
    finally:
        conn.close()


def set_location(db_path: str, split_id: int, **cols) -> None:
    allowed = {"channel_id", "message_id", "thread_id", "list_message_id", "data_message_id"}
    if not cols or set(cols) - allowed:
        raise ValueError("columnas inválidas")
    conn = connect(db_path)
    try:
        with write_tx(conn):
            conn.execute(f"UPDATE splits SET {', '.join(k + '=?' for k in cols)} WHERE id=?", (*cols.values(), split_id))
    finally:
        conn.close()


def abort_unpublished(db_path: str, split_id: int) -> None:
    conn = connect(db_path)
    try:
        with write_tx(conn):
            for t in ("split_people", "split_looters"):
                conn.execute(f"DELETE FROM {t} WHERE split_id=?", (split_id,))
            conn.execute("DELETE FROM splits WHERE id=? AND message_id IS NULL", (split_id,))
    finally:
        conn.close()


def update_info(db_path: str, split_id: int, *, title=None, tab=None, city=None, clear_tab=False, clear_city=False) -> None:
    conn = connect(db_path)
    try:
        with write_tx(conn):
            _require_open(conn, split_id)
            if title is not None:
                conn.execute("UPDATE splits SET title=? WHERE id=?", (_clean(title, MAX_TITLE, "Título", required=True), split_id))
            if tab is not None or clear_tab:
                conn.execute("UPDATE splits SET tab=? WHERE id=?", (_clean(tab, MAX_TEXT, "Tab"), split_id))
            if city is not None or clear_city:
                conn.execute("UPDATE splits SET city=? WHERE id=?", (_clean(city, MAX_TEXT, "City"), split_id))
    finally:
        conn.close()


def update_amounts(db_path: str, split_id: int, *, total=None, repair=None, tax_sale=None, tax_guild=None, tax_looter=None, bolsitas=None, scout_pay=None) -> None:
    sets = {k: v for k, v in dict(total=total, repair=repair, tax_sale=tax_sale, tax_guild=tax_guild, tax_looter=tax_looter,
                                  bolsitas=bolsitas, scout_pay=scout_pay).items() if v is not None}
    if not sets:
        return
    conn = connect(db_path)
    try:
        with write_tx(conn):
            _require_open(conn, split_id)
            conn.execute(f"UPDATE splits SET {', '.join(k + '=?' for k in sets)} WHERE id=?", (*sets.values(), split_id))
    finally:
        conn.close()


def add_people(db_path: str, split_id: int, user_ids: Iterable[int], *, role_id: Optional[int] = None) -> int:
    """Agrega personas a la lista general. Devuelve cuántas eran nuevas."""
    new = 0
    conn = connect(db_path)
    try:
        with write_tx(conn):
            _require_open(conn, split_id)
            have = {int(r["user_id"]) for r in conn.execute("SELECT user_id FROM split_people WHERE split_id=?", (split_id,))}
            for uid in dict.fromkeys(int(u) for u in user_ids):
                if uid in have:
                    continue
                if len(have) >= MAX_PEOPLE:
                    raise SplitError(f"Máximo {MAX_PEOPLE} personas en un split.")
                conn.execute("DELETE FROM split_half WHERE split_id=? AND user_id=?", (split_id, uid))      # la parte entera pisa a la mitad
                conn.execute("INSERT INTO split_people(split_id, user_id, pos) VALUES (?,?,?)", (split_id, uid, _next_pos(conn, "split_people", split_id)))
                have.add(uid)
                new += 1
            if role_id is not None:
                conn.execute("UPDATE splits SET role_id=? WHERE id=?", (role_id, split_id))
        return new
    finally:
        conn.close()


def add_half(db_path: str, split_id: int, user_ids: Iterable[int]) -> Tuple[int, int]:
    """Agrega gente a la lista MITAD (solo splits AVA): cobran la mitad de la parte. Si estaban en la lista general, pasan a la mitad.
    Devuelve (nuevas en la lista mitad, movidas desde la lista general)."""
    new = moved = 0
    conn = connect(db_path)
    try:
        with write_tx(conn):
            _require_open(conn, split_id)
            s = _load(conn, split_id)
            if not s.is_ava:
                raise SplitError("La lista mitad solo existe en los splits AVA (/split-ava).")
            have = set(s.half)
            for uid in dict.fromkeys(int(u) for u in user_ids):
                if uid in have:
                    continue
                if len(have) >= MAX_PEOPLE:
                    raise SplitError(f"Máximo {MAX_PEOPLE} personas en la lista mitad.")
                if conn.execute("DELETE FROM split_people WHERE split_id=? AND user_id=?", (split_id, uid)).rowcount:
                    moved += 1
                conn.execute("INSERT INTO split_half(split_id, user_id, pos) VALUES (?,?,?)", (split_id, uid, _next_pos(conn, "split_half", split_id)))
                have.add(uid)
                new += 1
        return new, moved
    finally:
        conn.close()


def remove_half(db_path: str, split_id: int, user_ids: Iterable[int]) -> int:
    n = 0
    conn = connect(db_path)
    try:
        with write_tx(conn):
            _require_open(conn, split_id)
            for uid in dict.fromkeys(int(u) for u in user_ids):
                n += conn.execute("DELETE FROM split_half WHERE split_id=? AND user_id=?", (split_id, uid)).rowcount
        return n
    finally:
        conn.close()


def remove_people(db_path: str, split_id: int, user_ids: Iterable[int]) -> Tuple[int, List[int]]:
    """Quita personas de la lista. Si eran looters, también salen de los looters. Devuelve (quitadas, looters_quitados)."""
    removed, lost_looters = 0, []
    conn = connect(db_path)
    try:
        with write_tx(conn):
            _require_open(conn, split_id)
            for uid in dict.fromkeys(int(u) for u in user_ids):
                removed += conn.execute("DELETE FROM split_people WHERE split_id=? AND user_id=?", (split_id, uid)).rowcount
                removed += conn.execute("DELETE FROM split_half WHERE split_id=? AND user_id=?", (split_id, uid)).rowcount
                if conn.execute("DELETE FROM split_looters WHERE split_id=? AND user_id=?", (split_id, uid)).rowcount:
                    lost_looters.append(uid)
        return removed, lost_looters
    finally:
        conn.close()


def add_looters(db_path: str, split_id: int, user_ids: Iterable[int]) -> int:
    """Agrega looters (y los suma a la lista general). Devuelve cuántos eran nuevos."""
    new = 0
    conn = connect(db_path)
    try:
        with write_tx(conn):
            _require_open(conn, split_id)
            have_l = {int(r["user_id"]) for r in conn.execute("SELECT user_id FROM split_looters WHERE split_id=?", (split_id,))}
            have_p = {int(r["user_id"]) for r in conn.execute("SELECT user_id FROM split_people WHERE split_id=?", (split_id,))}
            for uid in dict.fromkeys(int(u) for u in user_ids):
                if uid not in have_l:
                    if len(have_l) >= MAX_LOOTERS:
                        raise SplitError(f"Máximo {MAX_LOOTERS} looters.")
                    conn.execute("INSERT INTO split_looters(split_id, user_id, pos) VALUES (?,?,?)", (split_id, uid, _next_pos(conn, "split_looters", split_id)))
                    have_l.add(uid)
                    new += 1
                if uid not in have_p:
                    if len(have_p) >= MAX_PEOPLE:
                        raise SplitError(f"Máximo {MAX_PEOPLE} personas en un split.")
                    conn.execute("INSERT INTO split_people(split_id, user_id, pos) VALUES (?,?,?)", (split_id, uid, _next_pos(conn, "split_people", split_id)))
                    have_p.add(uid)
        return new
    finally:
        conn.close()


def add_scouts(db_path: str, split_id: int, user_ids: Iterable[int]) -> int:
    """Agrega scouts (cobran un monto fijo; no entran a la lista general). Devuelve cuántos eran nuevos."""
    new = 0
    conn = connect(db_path)
    try:
        with write_tx(conn):
            _require_open(conn, split_id)
            have = {int(r["user_id"]) for r in conn.execute("SELECT user_id FROM split_scouts WHERE split_id=?", (split_id,))}
            for uid in dict.fromkeys(int(u) for u in user_ids):
                if uid in have:
                    continue
                if len(have) >= MAX_PEOPLE:
                    raise SplitError(f"Máximo {MAX_PEOPLE} scouts.")
                conn.execute("INSERT INTO split_scouts(split_id, user_id, pos) VALUES (?,?,?)", (split_id, uid, _next_pos(conn, "split_scouts", split_id)))
                have.add(uid)
                new += 1
        return new
    finally:
        conn.close()


def remove_scouts(db_path: str, split_id: int, user_ids: Iterable[int]) -> int:
    n = 0
    conn = connect(db_path)
    try:
        with write_tx(conn):
            _require_open(conn, split_id)
            for uid in dict.fromkeys(int(u) for u in user_ids):
                n += conn.execute("DELETE FROM split_scouts WHERE split_id=? AND user_id=?", (split_id, uid)).rowcount
        return n
    finally:
        conn.close()


def set_looter(db_path: str, split_id: int, user_id: int, *, looted=None, repair=None, tax_pct=None, reset_tax: bool = False) -> None:
    conn = connect(db_path)
    try:
        with write_tx(conn):
            _require_open(conn, split_id)
            if not conn.execute("SELECT 1 FROM split_looters WHERE split_id=? AND user_id=?", (split_id, user_id)).fetchone():
                raise SplitError("Esa persona no es looter de este split.")
            if looted is not None:
                conn.execute("UPDATE split_looters SET looted=? WHERE split_id=? AND user_id=?", (looted, split_id, user_id))
            if repair is not None:
                conn.execute("UPDATE split_looters SET repair=? WHERE split_id=? AND user_id=?", (repair, split_id, user_id))
            if reset_tax:
                conn.execute("UPDATE split_looters SET tax_pct=NULL WHERE split_id=? AND user_id=?", (split_id, user_id))
            elif tax_pct is not None:
                conn.execute("UPDATE split_looters SET tax_pct=? WHERE split_id=? AND user_id=?", (tax_pct, split_id, user_id))
    finally:
        conn.close()


def looted_total(db_path: str, user_id: int) -> int:
    """Total looteado por la persona como looter, sumando los splits cerrados (solo estadística para /stats)."""
    conn = connect(db_path)
    try:
        try:                                       # los splits de un /content no suman a /stats
            r = conn.execute("SELECT COALESCE(SUM(l.looted), 0) FROM split_looters l JOIN splits s ON s.id=l.split_id "
                             "WHERE l.user_id=? AND s.status='closed' AND (s.source_cta_id IS NULL OR s.source_cta_id NOT IN "
                             "(SELECT id FROM cta_runs WHERE kind='content'))", (user_id,)).fetchone()
        except sqlite3.OperationalError:           # sin tabla cta_runs
            r = conn.execute("SELECT COALESCE(SUM(l.looted), 0) FROM split_looters l JOIN splits s ON s.id=l.split_id "
                             "WHERE l.user_id=? AND s.status='closed'", (user_id,)).fetchone()
        return int(r[0] or 0)
    except sqlite3.OperationalError:               # tablas de splits todavía no creadas
        return 0
    finally:
        conn.close()


def looted_ctas(db_path: str, user_id: int) -> int:
    """En cuántas CTA fue looter (mismos splits que `looted_total`: cerrados y sin /content). Un split sin CTA cuenta como una."""
    conn = connect(db_path)
    try:
        q = ("SELECT COUNT(DISTINCT COALESCE('c' || s.source_cta_id, 's' || s.id)) FROM split_looters l JOIN splits s ON s.id=l.split_id "
             "WHERE l.user_id=? AND s.status='closed'")
        try:
            r = conn.execute(q + " AND (s.source_cta_id IS NULL OR s.source_cta_id NOT IN (SELECT id FROM cta_runs WHERE kind='content'))",
                             (user_id,)).fetchone()
        except sqlite3.OperationalError:           # sin tabla cta_runs
            r = conn.execute(q, (user_id,)).fetchone()
        return int(r[0] or 0)
    except sqlite3.OperationalError:               # tablas de splits todavía no creadas
        return 0
    finally:
        conn.close()


def remove_looters(db_path: str, split_id: int, user_ids: Iterable[int]) -> int:
    """Quita el apartado de looter (la persona sigue en la lista general)."""
    n = 0
    conn = connect(db_path)
    try:
        with write_tx(conn):
            _require_open(conn, split_id)
            for uid in dict.fromkeys(int(u) for u in user_ids):
                n += conn.execute("DELETE FROM split_looters WHERE split_id=? AND user_id=?", (split_id, uid)).rowcount
        return n
    finally:
        conn.close()


# ---------- cancelar ----------
def cancel_split(db_path: str, split_id: int, actor_id: int) -> str:
    """Cierra el split SIN pagar nada. Devuelve 'cancelled' | 'closed' (ya estaba cerrado) | 'cancelled_before' | 'closing' | 'missing'."""
    conn = connect(db_path)
    try:
        with write_tx(conn):
            r = conn.execute("SELECT status FROM splits WHERE id=?", (split_id,)).fetchone()
            if r is None:
                return "missing"
            if r["status"] == "closed":
                return "closed"
            if r["status"] == "cancelled":
                return "cancelled_before"
            if r["status"] == "closing":
                return "closing"                      # ya empezó a pagar: no se puede cancelar a mitad
            if conn.execute("SELECT pay_round FROM splits WHERE id=?", (split_id,)).fetchone()["pay_round"] > 0:
                return "closed"                       # ya se pagó: para deshacerlo está «cancelar edición»/reajuste
            conn.execute("UPDATE splits SET status='cancelled', closed_at=?, closed_by=? WHERE id=? AND status='open'",
                         (utcnow_iso(), actor_id, split_id))
            conn.execute("UPDATE split_requests SET status='rejected', decided_by=? WHERE split_id=? AND status='pending'", (actor_id, split_id))
            return "cancelled"
    finally:
        conn.close()


# ---------- solicitudes tardías ----------
@dataclass
class Request:
    split_id: int
    user_id: int
    slot_no: Optional[int]
    status: str
    message_id: Optional[int]


def _req(r) -> Optional[Request]:
    return Request(int(r["split_id"]), int(r["user_id"]), r["slot_no"], r["status"], r["message_id"]) if r else None


def add_request(db_path: str, split_id: int, user_id: int, slot_no: Optional[int]) -> Tuple[str, int]:
    """Registra a alguien que se anotó después del cierre. Devuelve (estado, cantidad_total_de_solicitudes):
    'new' · 'listed' (ya está en la lista) · 'pending' / 'accepted' / 'rejected' (ya había pedido antes) · 'closed' (el split ya cerró)."""
    conn = connect(db_path)
    try:
        with write_tx(conn):
            st = conn.execute("SELECT status FROM splits WHERE id=?", (split_id,)).fetchone()
            if st is None or st["status"] != "open":
                return "closed", 0
            if conn.execute("SELECT 1 FROM split_people WHERE split_id=? AND user_id=?", (split_id, user_id)).fetchone():
                return "listed", 0
            old = conn.execute("SELECT status FROM split_requests WHERE split_id=? AND user_id=?", (split_id, user_id)).fetchone()
            if old is not None:
                return old["status"], 0
            conn.execute("INSERT INTO split_requests(split_id, user_id, slot_no, status, created_at) VALUES (?,?,?, 'pending', ?)",
                         (split_id, user_id, slot_no, utcnow_iso()))
            n = conn.execute("SELECT COUNT(*) AS n FROM split_requests WHERE split_id=?", (split_id,)).fetchone()["n"]
            return "new", int(n)
    finally:
        conn.close()


def set_request_message(db_path: str, split_id: int, user_id: int, message_id: int) -> None:
    conn = connect(db_path)
    try:
        with write_tx(conn):
            conn.execute("UPDATE split_requests SET message_id=? WHERE split_id=? AND user_id=?", (message_id, split_id, user_id))
    finally:
        conn.close()


def set_request_mirror(db_path: str, split_id: int, user_id: int, message_id: int) -> None:
    """Segundo mensaje con los mismos botones (en el hilo de la CTA)."""
    conn = connect(db_path)
    try:
        with write_tx(conn):
            conn.execute("UPDATE split_requests SET mirror_message_id=? WHERE split_id=? AND user_id=?", (message_id, split_id, user_id))
    finally:
        conn.close()


def mirror_of(db_path: str, split_id: int, user_id: int) -> Tuple[Optional[int], Optional[int]]:
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT message_id, mirror_message_id FROM split_requests WHERE split_id=? AND user_id=?", (split_id, user_id)).fetchone()
        return (r["message_id"], r["mirror_message_id"]) if r else (None, None)
    finally:
        conn.close()


def get_request_by_message(db_path: str, message_id: int) -> Optional[Request]:
    conn = connect(db_path)
    try:
        return _req(conn.execute("SELECT * FROM split_requests WHERE message_id=? OR mirror_message_id=?", (message_id, message_id)).fetchone())
    finally:
        conn.close()


def decide_request(db_path: str, split_id: int, user_id: int, accept: bool, actor_id: int) -> str:
    """Acepta (la persona entra a la lista) o rechaza. Devuelve 'accepted' | 'rejected' | 'decided' (ya estaba decidida) | 'closed' | 'missing'."""
    conn = connect(db_path)
    try:
        with write_tx(conn):
            r = conn.execute("SELECT status FROM split_requests WHERE split_id=? AND user_id=?", (split_id, user_id)).fetchone()
            if r is None:
                return "missing"
            if r["status"] != "pending":
                return "decided"
            st = conn.execute("SELECT status FROM splits WHERE id=?", (split_id,)).fetchone()
            if st is None or st["status"] != "open":
                return "closed"
            if accept:
                if not conn.execute("SELECT 1 FROM split_people WHERE split_id=? AND user_id=?", (split_id, user_id)).fetchone():
                    n = conn.execute("SELECT COUNT(*) AS n FROM split_people WHERE split_id=?", (split_id,)).fetchone()["n"]
                    if n >= MAX_PEOPLE:
                        raise SplitError(f"La lista ya tiene el máximo de {MAX_PEOPLE} personas.")
                    conn.execute("INSERT INTO split_people(split_id, user_id, pos) VALUES (?,?,?)", (split_id, user_id, _next_pos(conn, "split_people", split_id)))
            conn.execute("UPDATE split_requests SET status=?, decided_by=? WHERE split_id=? AND user_id=?",
                         ("accepted" if accept else "rejected", actor_id, split_id, user_id))
            return "accepted" if accept else "rejected"
    finally:
        conn.close()


def pending_requests(db_path: str, split_id: int) -> List[int]:
    conn = connect(db_path)
    try:
        return [int(r["user_id"]) for r in conn.execute("SELECT user_id FROM split_requests WHERE split_id=? AND status='pending' ORDER BY created_at", (split_id,))]
    finally:
        conn.close()


# ---------- sugerencias del bot (conectados / killboard) ----------
@dataclass
class Suggestion:
    split_id: int
    user_id: int
    kind: str
    status: str
    message_id: Optional[int]


def _sug(r) -> Optional[Suggestion]:
    return Suggestion(int(r["split_id"]), int(r["user_id"]), r["kind"], r["status"], r["message_id"]) if r else None


def suggestions_of(db_path: str, split_id: int, kind: str) -> Dict[int, Suggestion]:
    conn = connect(db_path)
    try:
        return {int(r["user_id"]): _sug(r) for r in conn.execute("SELECT * FROM split_suggestions WHERE split_id=? AND kind=?", (split_id, kind))}
    finally:
        conn.close()


def add_suggestion(db_path: str, split_id: int, user_id: int, kind: str) -> bool:
    """Registra una sugerencia pendiente. False si ya había una (en cualquier estado): no se vuelve a preguntar."""
    conn = connect(db_path)
    try:
        with write_tx(conn):
            return conn.execute("INSERT OR IGNORE INTO split_suggestions(split_id, user_id, kind, status, created_at) VALUES (?,?,?, 'pending', ?)",
                                (split_id, user_id, kind, utcnow_iso())).rowcount > 0
    finally:
        conn.close()


def set_suggestion_message(db_path: str, split_id: int, user_id: int, kind: str, message_id: int) -> None:
    conn = connect(db_path)
    try:
        with write_tx(conn):
            conn.execute("UPDATE split_suggestions SET message_id=? WHERE split_id=? AND user_id=? AND kind=?", (message_id, split_id, user_id, kind))
    finally:
        conn.close()


def get_suggestion_by_message(db_path: str, message_id: int) -> Optional[Suggestion]:
    conn = connect(db_path)
    try:
        return _sug(conn.execute("SELECT * FROM split_suggestions WHERE message_id=?", (message_id,)).fetchone())
    finally:
        conn.close()


def void_suggestion(db_path: str, split_id: int, user_id: int, kind: str) -> Optional[int]:
    """Una sugerencia pendiente que ya no aplica. Devuelve el id de su mensaje (para limpiarlo) o None si no estaba pendiente."""
    conn = connect(db_path)
    try:
        with write_tx(conn):
            r = conn.execute("SELECT message_id FROM split_suggestions WHERE split_id=? AND user_id=? AND kind=? AND status='pending'",
                             (split_id, user_id, kind)).fetchone()
            if r is None:
                return None
            conn.execute("UPDATE split_suggestions SET status='void' WHERE split_id=? AND user_id=? AND kind=?", (split_id, user_id, kind))
            return int(r["message_id"] or 0)
    finally:
        conn.close()


def decide_suggestion(db_path: str, split_id: int, user_id: int, kind: str, accept: bool, actor_id: int) -> Tuple[str, List[int]]:
    """Aplica la decisión. Devuelve (estado, looters_quitados): 'accepted' | 'rejected' | 'decided' (ya estaba decidida o no aplica) |
    'closed' (el split no está abierto) | 'missing'. Aceptar un 'remove' saca a la persona de la lista; un 'add' la suma."""
    conn = connect(db_path)
    try:
        with write_tx(conn):
            r = conn.execute("SELECT status FROM split_suggestions WHERE split_id=? AND user_id=? AND kind=?", (split_id, user_id, kind)).fetchone()
            if r is None:
                return "missing", []
            if r["status"] != "pending":
                return "decided", []
            st = conn.execute("SELECT status FROM splits WHERE id=?", (split_id,)).fetchone()
            if st is None or st["status"] != "open":
                return "closed", []
            lost: List[int] = []
            if accept and kind in ("remove", "nokb"):
                conn.execute("DELETE FROM split_people WHERE split_id=? AND user_id=?", (split_id, user_id))
                conn.execute("DELETE FROM split_half WHERE split_id=? AND user_id=?", (split_id, user_id))
                if conn.execute("DELETE FROM split_looters WHERE split_id=? AND user_id=?", (split_id, user_id)).rowcount:
                    lost.append(user_id)
            elif accept and kind == "add":
                if not conn.execute("SELECT 1 FROM split_people WHERE split_id=? AND user_id=?", (split_id, user_id)).fetchone():
                    n = conn.execute("SELECT COUNT(*) AS n FROM split_people WHERE split_id=?", (split_id,)).fetchone()["n"]
                    if n >= MAX_PEOPLE:
                        raise SplitError(f"La lista ya tiene el máximo de {MAX_PEOPLE} personas.")
                    conn.execute("INSERT INTO split_people(split_id, user_id, pos) VALUES (?,?,?)", (split_id, user_id, _next_pos(conn, "split_people", split_id)))
            conn.execute("UPDATE split_suggestions SET status=?, decided_by=? WHERE split_id=? AND user_id=? AND kind=?",
                         ("accepted" if accept else "rejected", actor_id, split_id, user_id, kind))
            return ("accepted" if accept else "rejected"), lost
    finally:
        conn.close()


# ---------- cierre ----------
def begin_close(db_path: str, split_id: int, actor_id: int) -> Tuple[str, Optional[Split]]:
    """Pasa el split de 'open' a 'closing' (una sola vez). Devuelve (estado, split):
    'started' = lo cerrás vos ahora · 'resume' = quedó a medias antes (se reintenta; los pagos son idempotentes) ·
    'closed' = ya estaba cerrado · 'missing' / 'cancelled'.
    """
    conn = connect(db_path)
    try:
        with write_tx(conn):
            s = _load(conn, split_id)
            if s is None:
                return "missing", None
            if s.status == "closed":
                return "closed", s
            if s.status == "cancelled":
                return "cancelled", s
            if s.status == "closing":
                return "resume", s
            conn.execute("UPDATE splits SET status='closing', closed_by=? WHERE id=? AND status='open'", (actor_id, split_id))
            return "started", _load(conn, split_id)
    finally:
        conn.close()


def finish_close(db_path: str, split_id: int, paid: Optional[Dict[int, int]] = None) -> None:
    """Marca el split como cerrado y guarda lo pagado en esta vuelta (para poder reajustarlo después)."""
    conn = connect(db_path)
    try:
        with write_tx(conn):
            n = conn.execute("UPDATE splits SET status='closed', closed_at=?, pay_round=pay_round+1, edit_snapshot=NULL "
                             "WHERE id=? AND status='closing'", (utcnow_iso(), split_id)).rowcount
            if n and paid is not None:
                rnd = int(conn.execute("SELECT pay_round FROM splits WHERE id=?", (split_id,)).fetchone()["pay_round"])
                for uid, amount in paid.items():
                    conn.execute("INSERT OR REPLACE INTO split_payouts(split_id, round, user_id, amount) VALUES (?,?,?,?)",
                                 (split_id, rnd, uid, amount))
    finally:
        conn.close()


def _rk(split_id: int, rnd: int) -> str:
    return f"split:{split_id}" if rnd <= 1 else f"split:{split_id}:r{rnd}"       # la 1.ª vuelta conserva las claves de siempre


def share_key(split_id: int, rnd: int = 1) -> str:
    return f"{_rk(split_id, rnd)}:share"


def tax_key(split_id: int, user_id: int, rnd: int = 1) -> str:
    return f"{_rk(split_id, rnd)}:tax:{user_id}"


def scout_key(split_id: int, user_id: int, rnd: int = 1) -> str:
    return f"{_rk(split_id, rnd)}:scout:{user_id}"


def undo_key(split_id: int, user_id: int, rnd: int) -> str:
    return f"{_rk(split_id, rnd)}:undo:{user_id}"


def pay_out(db_path: str, s: Split, actor_id: int, skip: Iterable[int] = ()) -> Tuple[Calc, Dict[int, int], List[str]]:
    """Acredita los pagos (idempotente por request_key). Devuelve (cálculo, {usuario: total acreditado}, [op_id nuevos]).
    Si el split ya se había pagado (reajuste), primero le resta a cada persona lo que recibió en el pago anterior.
    `skip`: personas penalizadas por warning: cuentan para el dividendo pero no cobran su parte (la pierden)."""
    calc = compute(s)
    skip = set(skip)
    people = [u for u in s.people if u not in skip]
    half = [u for u in s.half if u not in skip]
    rnd = s.pay_round + 1
    paid: Dict[int, int] = {}
    ops: List[str] = []
    if s.pay_round > 0:
        for uid, amount in get_payouts(db_path, s.id, s.pay_round).items():
            if amount > 0:
                res = eco.apply_operation(db_path, kind="remove", actor_id=actor_id, user_ids=[uid], amount=amount,
                                          request_key=undo_key(s.id, uid, rnd),
                                          reason=f"Split {s.title} (#{s.id}): reajuste, se resta lo pagado antes")
                if res.created:
                    ops.append(res.op_id)
    if calc.per_person > 0 and people:
        res = eco.apply_operation(db_path, kind="add", actor_id=actor_id, user_ids=people, amount=calc.per_person,
                                  request_key=share_key(s.id, rnd),
                                  reason=f"Split {s.title} (#{s.id}): " + ("parte por persona (reajuste)" if rnd > 1 else "parte por persona"))
        if res.created:
            ops.append(res.op_id)
        for u in people:
            paid[u] = paid.get(u, 0) + calc.per_person
    if calc.per_half > 0 and half:
        res = eco.apply_operation(db_path, kind="add", actor_id=actor_id, user_ids=half, amount=calc.per_half,
                                  request_key=f"{_rk(s.id, rnd)}:half",
                                  reason=f"Split {s.title} (#{s.id}): media parte" + (" (reajuste)" if rnd > 1 else ""))
        if res.created:
            ops.append(res.op_id)
        for u in half:
            paid[u] = paid.get(u, 0) + calc.per_half
    if s.is_ava and s.scout_pay > 0:
        for uid in s.scouts:
            res = eco.apply_operation(db_path, kind="add", actor_id=actor_id, user_ids=[uid], amount=s.scout_pay,
                                      request_key=scout_key(s.id, uid, rnd), reason=f"Split {s.title} (#{s.id}): pago de scout")
            if res.created:
                ops.append(res.op_id)
            paid[uid] = paid.get(uid, 0) + s.scout_pay
    for uid, tax in calc.looter_taxes.items():
        if tax > 0:
            res = eco.apply_operation(db_path, kind="add", actor_id=actor_id, user_ids=[uid], amount=tax,
                                      request_key=tax_key(s.id, uid, rnd), reason=f"Split {s.title} (#{s.id}): tax looter")
            if res.created:
                ops.append(res.op_id)
            paid[uid] = paid.get(uid, 0) + tax
    return calc, paid, ops


# ---------- reajuste: reabrir un split ya pagado ----------
def list_closed(db_path: str, limit: int = 60) -> List[Tuple[int, int, int]]:
    """(split_id, channel_id, message_id) de los últimos splits cerrados que tienen panel."""
    conn = connect(db_path)
    try:
        return [(int(r["id"]), int(r["channel_id"]), int(r["message_id"])) for r in conn.execute(
            "SELECT id, channel_id, message_id FROM splits WHERE status='closed' AND channel_id IS NOT NULL AND message_id IS NOT NULL "
            "ORDER BY id DESC LIMIT ?", (limit,))]
    finally:
        conn.close()


def get_payouts(db_path: str, split_id: int, rnd: int) -> Dict[int, int]:
    conn = connect(db_path)
    try:
        return {int(r["user_id"]): int(r["amount"]) for r in
                conn.execute("SELECT user_id, amount FROM split_payouts WHERE split_id=? AND round=? ORDER BY user_id", (split_id, rnd))}
    finally:
        conn.close()


def _snapshot(s: Split) -> str:
    return json.dumps(dict(
        title=s.title, tab=s.tab, city=s.city, role_id=s.role_id, total=s.total, repair=s.repair, tax_sale=s.tax_sale,
        tax_guild=s.tax_guild, tax_looter=s.tax_looter, bolsitas=s.bolsitas, scout_pay=s.scout_pay,
        people=s.people, half=s.half, scouts=s.scouts, looters=[[l.user_id, l.looted, l.repair, l.tax_pct] for l in s.looters]))


def reopen(db_path: str, split_id: int, actor_id: int) -> str:
    """Reabre un split cerrado para editarlo. Devuelve 'reopened' | 'already' (ya estaba en edición) | 'not_closed' | 'missing'."""
    conn = connect(db_path)
    try:
        with write_tx(conn):
            s = _load(conn, split_id)
            if s is None:
                return "missing"
            if s.is_editing:
                return "already"
            if s.status != "closed":
                return "not_closed"
            if s.pay_round == 0:                       # split cerrado antes de que se guardaran los pagos: se reconstruyen (los datos no cambiaron desde el cierre)
                calc = compute(s)
                paid: Dict[int, int] = {}
                for u in s.people:
                    paid[u] = paid.get(u, 0) + calc.per_person
                for u in s.half:
                    paid[u] = paid.get(u, 0) + calc.per_half
                if s.is_ava:
                    for u in s.scouts:
                        paid[u] = paid.get(u, 0) + s.scout_pay
                for u, tax in calc.looter_taxes.items():
                    paid[u] = paid.get(u, 0) + tax
                for u, amount in paid.items():
                    if amount > 0:
                        conn.execute("INSERT OR REPLACE INTO split_payouts(split_id, round, user_id, amount) VALUES (?,?,?,?)", (split_id, 1, u, amount))
                s.pay_round = 1
            conn.execute("UPDATE splits SET status='open', pay_round=?, edit_snapshot=?, closed_at=NULL WHERE id=? AND status='closed'",
                         (s.pay_round, _snapshot(s), split_id))
            return "reopened"
    finally:
        conn.close()


def cancel_edit(db_path: str, split_id: int) -> str:
    """Descarta los cambios hechos desde que se reabrió y lo deja cerrado como estaba. 'restored' | 'not_editing' | 'missing'."""
    conn = connect(db_path)
    try:
        with write_tx(conn):
            s = _load(conn, split_id)
            if s is None:
                return "missing"
            if not s.is_editing or not s.edit_snapshot:
                return "not_editing"
            d = json.loads(s.edit_snapshot)
            conn.execute("UPDATE splits SET title=?, tab=?, city=?, role_id=?, total=?, repair=?, tax_sale=?, tax_guild=?, tax_looter=?, "
                         "bolsitas=?, scout_pay=?, status='closed', edit_snapshot=NULL, closed_at=? WHERE id=?",
                         (d["title"], d["tab"], d["city"], d["role_id"], d["total"], d["repair"], d["tax_sale"], d["tax_guild"],
                          d["tax_looter"], d["bolsitas"], d["scout_pay"], utcnow_iso(), split_id))
            for table in ("split_people", "split_half", "split_scouts", "split_looters"):
                conn.execute(f"DELETE FROM {table} WHERE split_id=?", (split_id,))
            for i, u in enumerate(d["people"], 1):
                conn.execute("INSERT INTO split_people(split_id, user_id, pos) VALUES (?,?,?)", (split_id, u, i))
            for i, u in enumerate(d.get("half", []), 1):
                conn.execute("INSERT INTO split_half(split_id, user_id, pos) VALUES (?,?,?)", (split_id, u, i))
            for i, u in enumerate(d["scouts"], 1):
                conn.execute("INSERT INTO split_scouts(split_id, user_id, pos) VALUES (?,?,?)", (split_id, u, i))
            for i, (u, looted, repair, tax) in enumerate(d["looters"], 1):
                conn.execute("INSERT INTO split_looters(split_id, user_id, looted, repair, tax_pct, pos) VALUES (?,?,?,?,?,?)",
                             (split_id, u, looted, repair, tax, i))
            return "restored"
    finally:
        conn.close()
