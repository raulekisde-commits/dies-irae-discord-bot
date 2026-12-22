"""Balance de embo (embotelladas de Albion): solo contabilidad, separada de los Wuju Coins.

Una cuenta por persona y un historial de movimientos. Cada movimiento lleva `request_key` única, así un reintento o un
doble evento no aplica dos veces la misma operación. El balance puede quedar negativo (quitar o fijar desde /eco embo,
cartas malas del Wujupón), igual que los Wuju Coins.
"""
import sqlite3
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from dbutil import connect, utcnow_iso, write_tx

NAME = "Embo"
EMOJI = "🍾"
MAX_EMBO = 10 ** 9

SCHEMA = """
CREATE TABLE IF NOT EXISTS embo_accounts (
    user_id    INTEGER PRIMARY KEY,
    balance    INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS embo_movements (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    request_key    TEXT NOT NULL UNIQUE,
    user_id        INTEGER NOT NULL,
    delta          INTEGER NOT NULL,
    balance_before INTEGER NOT NULL,
    balance_after  INTEGER NOT NULL,
    kind           TEXT NOT NULL,          -- add | remove | set | wujupon_prize
    reason         TEXT,
    actor_id       INTEGER NOT NULL,
    created_at     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_embo_movements_user ON embo_movements(user_id);
-- Tramos del log de embotelladas que alguien vio completos (recolector, web o /eco embo cargar-dia), por guild.
-- Un día de una guild está completo si un tramo (o varios pegados) lo cubre de 00:00 a 00:00 (UTC).
CREATE TABLE IF NOT EXISTS embo_windows (
    guild_tag  TEXT NOT NULL,              -- '' = Smogg, 'smogged' = Smogged (igual que Movement.guild_tag)
    from_ts    TEXT NOT NULL,              -- 'YYYY-MM-DD HH:MM:SS' UTC
    to_ts      TEXT NOT NULL,
    source     TEXT NOT NULL,              -- recolector | web | manual | discord
    created_at TEXT NOT NULL,
    PRIMARY KEY (guild_tag, from_ts, to_ts)
);
"""

# Las dos guilds: la clave de guild ('' para Smogg) y el nombre que se muestra.
GUILD_TAGS = ("", "smogged")
GUILD_NAMES = {"": "Smogg", "smogged": "Smogged"}


class EmboError(ValueError):
    """Operación inválida (texto apto para mostrar)."""


def init_schema(db_path: str) -> None:
    conn = connect(db_path)
    try:
        conn.executescript(SCHEMA)
    finally:
        conn.close()


def _balance(conn: sqlite3.Connection, user_id: int) -> int:
    r = conn.execute("SELECT balance FROM embo_accounts WHERE user_id = ?", (user_id,)).fetchone()
    return int(r["balance"]) if r else 0


def get_balance(db_path: str, user_id: int) -> int:
    conn = connect(db_path)
    try:
        try:
            return _balance(conn, user_id)
        except sqlite3.OperationalError as exc:
            if "no such table" in str(exc):
                return 0
            raise
    finally:
        conn.close()


@dataclass
class Change:
    before: int
    after: int
    duplicate: bool = False


def tx_apply(conn: sqlite3.Connection, *, user_id: int, mode: str, amount: int, actor_id: int,
             request_key: str, reason: str, kind: Optional[str] = None) -> Change:
    """Aplica add/remove/set dentro de una transacción ya abierta (la usa también Wujupón)."""
    if mode not in ("add", "remove", "set"):
        raise ValueError("modo inválido")
    amount = int(amount)
    if mode != "set" and (amount <= 0 or amount > MAX_EMBO):
        raise EmboError("La cantidad tiene que ser un número positivo.")
    if mode == "set" and abs(amount) > MAX_EMBO:
        raise EmboError("La cantidad excede el límite.")
    prev = conn.execute("SELECT balance_before, balance_after FROM embo_movements WHERE request_key = ?", (request_key,)).fetchone()
    if prev is not None:
        return Change(int(prev["balance_before"]), int(prev["balance_after"]), duplicate=True)
    before = _balance(conn, user_id)
    after = before + amount if mode == "add" else before - amount if mode == "remove" else amount
    if abs(after) > MAX_EMBO:
        raise EmboError("El balance resultante excede el límite.")
    now = utcnow_iso()
    conn.execute("INSERT INTO embo_accounts(user_id, balance, updated_at) VALUES (?,?,?) "
                 "ON CONFLICT(user_id) DO UPDATE SET balance = excluded.balance, updated_at = excluded.updated_at",
                 (user_id, after, now))
    conn.execute("INSERT INTO embo_movements(request_key, user_id, delta, balance_before, balance_after, kind, reason, actor_id, created_at) "
                 "VALUES (?,?,?,?,?,?,?,?,?)",
                 (request_key, user_id, after - before, before, after, kind or mode, reason, actor_id, now))
    return Change(before, after)


def apply(db_path: str, *, user_id: int, mode: str, amount: int, actor_id: int, request_key: str, reason: str) -> Change:
    init_schema(db_path)
    conn = connect(db_path)
    try:
        with write_tx(conn):
            return tx_apply(conn, user_id=user_id, mode=mode, amount=amount, actor_id=actor_id,
                            request_key=request_key, reason=reason)
    finally:
        conn.close()


def debtors(db_path: str, limit: int = 1000) -> List[Tuple[int, int]]:
    """[(discord_id, balance)] de quienes tienen el balance de embo en negativo, de la mayor deuda a la menor."""
    conn = connect(db_path)
    try:
        return [(int(r["user_id"]), int(r["balance"])) for r in
                conn.execute("SELECT user_id, balance FROM embo_accounts WHERE balance < 0 ORDER BY balance ASC, user_id LIMIT ?", (limit,))]
    finally:
        conn.close()


def last_loaded(db_path: str) -> Optional[Tuple[str, str, int]]:
    """Movimiento del log de embotelladas más reciente que se cargó: (fecha y hora del log UTC, cuándo se cargó, quién lo cargó).
    None si todavía no se cargó ningún archivo. Solo cuenta movimientos de jugadores registrados (los demás no se guardan)."""
    init_schema(db_path)
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT substr(request_key, 9, 19) AS mv, created_at, actor_id FROM embo_movements "
                         "WHERE request_key LIKE 'embomov:%' ORDER BY mv DESC, id DESC LIMIT 1").fetchone()
        return (r["mv"], r["created_at"], int(r["actor_id"])) if r else None
    finally:
        conn.close()


def loaded_days(db_path: str, days) -> set:
    """De los días dados ("YYYY-MM-DD"), los que ya tienen algún movimiento del log de embotelladas cargado."""
    days = sorted(set(days))
    if not days:
        return set()
    init_schema(db_path)
    conn = connect(db_path)
    try:
        q = ",".join("?" * len(days))
        rows = conn.execute(f"SELECT DISTINCT substr(request_key, 9, 10) AS d FROM embo_movements "
                            f"WHERE request_key LIKE 'embomov:%' AND substr(request_key, 9, 10) IN ({q})", days).fetchall()
        return {r["d"] for r in rows}
    finally:
        conn.close()


def key_tag(request_key: str) -> str:
    """Guild de un movimiento importado por su clave: 'embomov:<fecha>|jugador|motivo|cantidad|n' es Smogg (''),
    con '|<guild>' al final es la otra guild."""
    last = request_key.rsplit("|", 1)[-1]
    return "" if last.isdigit() else last


def loaded_guild_days(db_path: str, days, exclude_kinds=()) -> set:
    """De los días dados, los pares (guild_tag, día) que ya tienen algún movimiento del log cargado.
    A diferencia de loaded_days, distingue la guild: que Smogg tenga cargado un día no dice nada de Smogged.
    exclude_kinds: no contar los movimientos de esos tipos (ej. 'import_web': lo que trajo el recolector puede ser parte del día)."""
    days = sorted(set(days))
    if not days:
        return set()
    init_schema(db_path)
    conn = connect(db_path)
    try:
        q = ",".join("?" * len(days))
        ex = tuple(exclude_kinds)
        rows = conn.execute(f"SELECT request_key FROM embo_movements "
                            f"WHERE request_key LIKE 'embomov:%' AND substr(request_key, 9, 10) IN ({q})"
                            + (f" AND kind NOT IN ({','.join('?' * len(ex))})" if ex else ""), [*days, *ex]).fetchall()
        return {(key_tag(r["request_key"]), r["request_key"][8:18]) for r in rows}
    finally:
        conn.close()


def loaded_counts(db_path: str, since_day: str) -> dict:
    """{(guild_tag, día): movimientos cargados} desde since_day ("YYYY-MM-DD")."""
    init_schema(db_path)
    conn = connect(db_path)
    try:
        out: dict = {}
        for r in conn.execute("SELECT request_key FROM embo_movements WHERE request_key LIKE 'embomov:%' "
                              "AND substr(request_key, 9, 10) >= ?", (since_day,)):
            k = (key_tag(r["request_key"]), r["request_key"][8:18])
            out[k] = out.get(k, 0) + 1
        return out
    finally:
        conn.close()


def add_windows(db_path: str, windows) -> int:
    """Guarda tramos vistos completos: [(guild_tag, desde, hasta, origen)] con fechas 'YYYY-MM-DD HH:MM:SS' UTC.
    Los repetidos no se duplican. Devuelve cuántos eran nuevos."""
    clean = []
    for tag, a, b, src in windows:
        a, b = str(a)[:19], str(b)[:19]
        if tag in GUILD_TAGS and len(a) == 19 and len(b) == 19 and a <= b:
            clean.append((tag, a, b, str(src or "")[:20]))
    if not clean:
        return 0
    init_schema(db_path)
    conn = connect(db_path)
    try:
        with write_tx(conn):
            now = utcnow_iso()
            n = 0
            for tag, a, b, src in clean:
                n += conn.execute("INSERT OR IGNORE INTO embo_windows(guild_tag, from_ts, to_ts, source, created_at) VALUES (?,?,?,?,?)",
                                  (tag, a, b, src, now)).rowcount
            return n
    finally:
        conn.close()


def _next_day(day: str) -> str:
    from datetime import date, timedelta
    return (date.fromisoformat(day) + timedelta(days=1)).isoformat()


def covered_days(db_path: str, days, tags=GUILD_TAGS) -> set:
    """Pares (guild_tag, día) que algún tramo guardado cubre entero (de 00:00:00 a las 00:00:00 del día siguiente, UTC).
    Tramos que se pisan o se tocan se juntan antes de mirar."""
    days = sorted(set(days))
    if not days:
        return set()
    init_schema(db_path)
    lo, hi = f"{days[0]} 00:00:00", f"{_next_day(days[-1])} 00:00:00"
    conn = connect(db_path)
    try:
        out = set()
        for tag in tags:
            rows = conn.execute("SELECT from_ts, to_ts FROM embo_windows WHERE guild_tag = ? AND to_ts >= ? AND from_ts <= ? "
                                "ORDER BY from_ts, to_ts", (tag, lo, hi)).fetchall()
            merged: list = []
            for r in rows:
                a, b = r["from_ts"], r["to_ts"]
                if merged and a <= merged[-1][1]:
                    merged[-1][1] = max(merged[-1][1], b)
                else:
                    merged.append([a, b])
            for d in days:
                start, end = f"{d} 00:00:00", f"{_next_day(d)} 00:00:00"
                if any(a <= start and b >= end for a, b in merged):
                    out.add((tag, d))
        return out
    finally:
        conn.close()


def history(db_path: str, user_id: int, limit: int = 15) -> List[Tuple[str, int, int, str, str]]:
    """(fecha, delta, balance_after, kind, reason) más recientes primero."""
    init_schema(db_path)
    conn = connect(db_path)
    try:
        rows = conn.execute("SELECT created_at, delta, balance_after, kind, reason FROM embo_movements WHERE user_id = ? "
                            "ORDER BY id DESC LIMIT ?", (user_id, limit)).fetchall()
        return [(r["created_at"], int(r["delta"]), int(r["balance_after"]), r["kind"], r["reason"] or "") for r in rows]
    finally:
        conn.close()


def history_all(db_path: str, limit: int = 100) -> List[Tuple[str, int, int, int, str]]:
    """Movimientos de embo de todos: (fecha, user_id, delta, balance_after, reason), más recientes primero."""
    init_schema(db_path)
    conn = connect(db_path)
    try:
        rows = conn.execute("SELECT created_at, user_id, delta, balance_after, reason FROM embo_movements "
                            "ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [(r["created_at"], int(r["user_id"]), int(r["delta"]), int(r["balance_after"]), r["reason"] or "") for r in rows]
    finally:
        conn.close()


# ============================================================
# Importar movimientos del log de la guild (embotelladas depositadas / retiradas)
# ============================================================
@dataclass
class Movement:
    when: str            # "YYYY-MM-DD HH:MM:SS" (UTC, tal cual viene del log)
    player: str
    reason: str
    amount: int          # con signo: Deposit +, Withdrawal −
    src: str = ""        # archivo de origen (log de Smogg / de Smogged): las repeticiones se cuentan por archivo
    guild: str = ""      # columna Guild (la agrega AlbionRecolector); si falta, la guild sale del adjunto (src)
    nth: int = 0         # número de repetición ya calculado (filas que llegan de la web); 0 = contarlo en este archivo

    @property
    def guild_tag(self) -> str:
        """'' para Smogg (las claves de siempre); el nombre de la otra guild (ej. 'smogged') para el resto."""
        g = (self.guild or ("Smogged" if "smogged" in (self.src or "").casefold() else "")).strip().casefold()
        return "" if g in ("", "smogg") else g

    @property
    def day(self) -> str:
        return self.when[:10]


@dataclass
class ImportResult:
    rows: int = 0                                   # movimientos considerados (después del filtro por día)
    applied: int = 0                                # cargados ahora
    duplicates: int = 0                             # ya estaban cargados (mismo archivo subido otra vez)
    users: dict = field(default_factory=dict)       # discord_id -> suma cargada
    not_found: dict = field(default_factory=dict)   # nick -> [cantidad de movimientos, suma]
    skipped_days: int = 0                           # filas de otros días (ignoradas)
    days: set = field(default_factory=set)          # días ("YYYY-MM-DD") con filas consideradas
    already_days: set = field(default_factory=set)  # días salteados porque ya estaban cargados (skip_days)


HEADER_ALIASES = {
    "when": ("fecha y hora", "date", "fecha"),
    "player": ("jugador", "player"),
    "reason": ("motivo", "reason"),
    "amount": ("cantidad", "amount"),
}
OPTIONAL_HEADERS = {"guild": ("guild", "gremio")}


def parse_movements(data: bytes) -> List[Movement]:
    """Lee el CSV/TSV del log de embotelladas. Acepta los dos formatos:
    `Fecha y hora | Jugador | Motivo | Cantidad | ...` (export propio) y `"Date" "Player" "Reason" "Amount"` (log de Albion).
    Separado por tabs, comas o punto y coma; UTF-8 o UTF-16. Lanza EmboError si no reconoce el encabezado."""
    import csv
    import io
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = data.decode("utf-16")
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("latin-1")
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        raise EmboError("El archivo está vacío.")
    delim = "\t" if "\t" in lines[0] else ("," if lines[0].count(",") >= 3 else ";")
    rows = list(csv.reader(io.StringIO("\n".join(lines)), delimiter=delim))
    head = [(c or "").strip().strip('"').strip().casefold() for c in rows[0]]
    cols = {}
    for key, names in HEADER_ALIASES.items():
        idx = next((i for i, c in enumerate(head) if c in names), None)
        if idx is None:
            raise EmboError("No reconozco el encabezado: tiene que tener las columnas Fecha y hora / Jugador / Motivo / Cantidad "
                            "(o Date / Player / Reason / Amount).")
        cols[key] = idx
    for key, names in OPTIONAL_HEADERS.items():
        idx = next((i for i, c in enumerate(head) if c in names), None)
        if idx is not None:
            cols[key] = idx
    out: List[Movement] = []
    for r in rows[1:]:
        cell = lambda k: (r[cols[k]] if len(r) > cols[k] else "").strip().strip('"').strip()
        when, player, reason, raw = cell("when"), cell("player"), cell("reason"), cell("amount")
        if not player or not when:
            continue
        try:
            amount = int(raw.replace(".", "").replace(",", "").replace(" ", ""))
        except ValueError:
            continue
        if amount == 0 or len(when) < 10:
            continue
        out.append(Movement(when=when[:19], player=player, reason=reason, amount=amount,
                            guild=cell("guild") if "guild" in cols else ""))
    return out


def same_rows(a: List[Movement], b: List[Movement]) -> bool:
    """True si dos logs tienen exactamente las mismas filas (el mismo log subido como Smogg y como Smogged)."""
    from collections import Counter
    row = lambda m: (m.when, m.player.casefold(), m.reason.casefold(), m.amount)
    return bool(a) and Counter(map(row, a)) == Counter(map(row, b))


def import_movements(db_path: str, movements: List[Movement], name_to_user: dict, *, actor_id: int, kind: str,
                     only_day: Optional[str] = None, before_day: Optional[str] = None,
                     skip_days: Optional[set] = None) -> ImportResult:
    """Carga cada movimiento al balance de embo de quien tiene ese personaje registrado (name_to_user: nick casefold -> discord_id).
    Cada movimiento se identifica por fecha+jugador+motivo+cantidad (+ cuántas veces se repite igual en su archivo), así subir
    el mismo archivo dos veces, el mismo log en los dos adjuntos, o el mismo día por el import histórico y por el diario,
    no lo carga de nuevo.
    Con only_day ("YYYY-MM-DD") se ignoran las filas de otros días; con before_day, las de ese día en adelante;
    con skip_days, las de esos días (ya cargados), que se informan en already_days. skip_days puede traer días sueltos
    ("YYYY-MM-DD": las dos guilds) o pares (guild_tag, día): así un día cargado de Smogg no saltea el log de Smogged.
    Todo en una sola transacción."""
    res = ImportResult()
    seen: dict = {}
    # Smogg y Smogged pueden tener la misma fila (misma hora, jugador, motivo y cantidad): son dos movimientos distintos.
    # Smogg usa la clave de siempre; la otra guild suma su nombre a la clave. Una fila de Smogged cargada antes de este
    # cambio (con la clave vieja) no se vuelve a cargar, salvo que en este mismo archivo esa clave sea de una fila de Smogg.
    main_keys: set = set()
    cnt: dict = {}
    for m in movements:
        if not m.guild_tag:
            b = f"{m.when}|{m.player.casefold()}|{m.reason.casefold()}|{m.amount}"
            k = cnt[(m.src, b)] = cnt.get((m.src, b), 0) + 1
            k = m.nth or k
            main_keys.add(f"embomov:{b}|{k}")
    conn = connect(db_path)
    try:
        with write_tx(conn):
            for m in movements:
                if (only_day and m.day != only_day) or (before_day and m.day >= before_day):
                    res.skipped_days += 1
                    continue
                if skip_days and (m.day in skip_days or (m.guild_tag, m.day) in skip_days):
                    res.already_days.add(m.day)
                    continue
                res.rows += 1
                res.days.add(m.day)
                base = f"{m.when}|{m.player.casefold()}|{m.reason.casefold()}|{m.amount}"
                n = seen[(m.src, base)] = seen.get((m.src, base), 0) + 1
                n = m.nth or n
                key = f"embomov:{base}|{n}" if not m.guild_tag else f"embomov:{base}|{n}|{m.guild_tag}"   # el día queda en la misma posición (loaded_days)
                if m.guild_tag and f"embomov:{base}|{n}" not in main_keys and conn.execute(
                        "SELECT 1 FROM embo_movements WHERE request_key=?", (f"embomov:{base}|{n}",)).fetchone():
                    res.duplicates += 1                                  # de Smogged, cargada antes con la clave vieja
                    continue
                uid = name_to_user.get(m.player.casefold())
                if uid is None:
                    nf = res.not_found.setdefault(m.player, [0, 0])
                    nf[0] += 1
                    nf[1] += m.amount
                    continue
                ch = tx_apply(conn, user_id=uid, mode="add" if m.amount > 0 else "remove", amount=abs(m.amount), actor_id=actor_id,
                              request_key=key, reason=f"{m.reason or 'Movimiento'} {m.when} ({m.player})",
                              kind=kind)
                if ch.duplicate:
                    res.duplicates += 1
                    continue
                res.applied += 1
                res.users[uid] = res.users.get(uid, 0) + m.amount
        return res
    finally:
        conn.close()
