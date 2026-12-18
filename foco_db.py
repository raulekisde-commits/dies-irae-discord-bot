"""Foco donado: se suma al cerrar como exitoso un ticket de Foco Donor (bot.py, FocoCloseModal) y se muestra en /stats jugador."""
import json
import re
from typing import Dict, List, Optional, Tuple

from dbutil import connect, utcnow_iso, write_tx
from foco_specs_data import SPEC_TREE

SCHEMA = """
CREATE TABLE IF NOT EXISTS foco_donations (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL,                 -- quien donó
    amount     INTEGER NOT NULL,                 -- foco donado (lo confirma quien cierra el ticket)
    channel_id INTEGER NOT NULL UNIQUE,          -- ticket: evita contar dos veces el mismo cierre
    closed_by  INTEGER,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_foco_donations_user ON foco_donations(user_id);
-- último ticket de foco de cada persona (para "¿lo mismo que antes?"); se guarda desde este cambio
CREATE TABLE IF NOT EXISTS foco_choices (
    user_id    INTEGER PRIMARY KEY,
    items      TEXT NOT NULL,                    -- JSON: ["Sword", "Bow"]
    updated_at TEXT NOT NULL
);
-- spec de la rama main de cada arma (copia local; también se manda a la web de Smogg)
CREATE TABLE IF NOT EXISTS foco_specs (
    user_id    INTEGER NOT NULL,
    spec_key   TEXT NOT NULL,                    -- ítem base de la web, ej. MAIN_SWORD
    level      INTEGER NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (user_id, spec_key)
);
-- clave del bot para la web de Smogg (/clave-specs), si no está en SMOGG_SPECS_KEY
CREATE TABLE IF NOT EXISTS foco_config (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    updated_by INTEGER,
    updated_at TEXT NOT NULL
);
"""
MAX_AMOUNT = 100_000_000
SPEC_MAX = 100   # spec de Albion: 0 a 100
# Arma del ticket -> (ítem base de la rama main en la web, nombre de esa rama)
WEAPON_MAIN = {
    "Nature Staff": ("MAIN_NATURESTAFF", "Nature Staff"),
    "Mace": ("MAIN_MACE", "Mace"),
    "Fire Staff": ("MAIN_FIRESTAFF", "Fire Staff"),
    "War Gloves": ("2H_KNUCKLES_SET1", "Brawler Gloves"),
    "Shapeshifter Staffs": ("2H_SHAPESHIFTER_SET1", "Prowling Staff"),
    "Sword": ("MAIN_SWORD", "Broadsword"),
    "Bow": ("2H_BOW", "Bow"),
    "Arcane Staff": ("MAIN_ARCANESTAFF", "Arcane Staff"),
    "Crossbow": ("2H_CROSSBOW", "Crossbow"),
    "Dagger": ("MAIN_DAGGER", "Dagger"),
    "Cursed Staff": ("MAIN_CURSEDSTAFF", "Cursed Staff"),
    "Axe": ("MAIN_AXE", "Battleaxe"),
    "Quarterstaff": ("2H_QUARTERSTAFF", "Quarterstaff"),
    "Frost Staff": ("MAIN_FROSTSTAFF", "Frost Staff"),
    "Hammer": ("MAIN_HAMMER", "Hammer"),
    "Spear": ("MAIN_SPEAR", "Spear"),
    "Holy Staff": ("MAIN_HOLYSTAFF", "Holy Staff"),
}
# Armadura del ticket -> (ítem base de la rama main en la web, nombre de esa rama)
ARMOR_MAIN = {
    "Leather Jacket": ("ARMOR_LEATHER_SET1", "Mercenary Jacket"),
    "Leather Hood": ("HEAD_LEATHER_SET1", "Mercenary Hood"),
    "Leather Shoes": ("SHOES_LEATHER_SET1", "Mercenary Shoes"),
    "Cloth Cowl": ("HEAD_CLOTH_SET1", "Scholar Cowl"),
    "Cloth Robe": ("ARMOR_CLOTH_SET1", "Scholar Robe"),
    "Cloth Sandals": ("SHOES_CLOTH_SET1", "Scholar Sandals"),
    "Plate Armor": ("ARMOR_PLATE_SET1", "Soldier Armor"),
    "Plate Helmet": ("HEAD_PLATE_SET1", "Soldier Helmet"),
    "Plate Boots": ("SHOES_PLATE_SET1", "Soldier Boots"),
}
# Off-hands: una sola opción del ticket con las 3 líneas (escudos, libros y antorchas)
OFFHAND_MAIN = {
    "Off-hands": ("OFF_SHIELD", "Shield"),
}
# Refinamiento: material del ticket -> (clave de la spec T4, nombre). La línea es T4 a T8 (spec de refinado por tier).
REFINE_MATERIALS = {"Metal Bar": "METALBAR", "Planks": "PLANKS", "Cloth": "CLOTH", "Leather": "LEATHER", "Stone Block": "STONEBLOCK"}
REFINE_MAIN = {mat: (f"T4_{code}", f"T4 {mat}") for mat, code in REFINE_MATERIALS.items()}
REFINE_TREE = {f"T4_{code}": [(f"T{t}_{code}", f"T{t} {mat}") for t in range(4, 9)] for mat, code in REFINE_MATERIALS.items()}
SPEC_ITEMS = {**WEAPON_MAIN, **ARMOR_MAIN, **OFFHAND_MAIN, **REFINE_MAIN}   # todo lo que tiene spec en el ticket
_NUM = re.compile(r"^(\d+(?:[.,]\d+)*)\s*([km]?)$")


def parse_amount(text: Optional[str]) -> Optional[int]:
    """'30000', '30.000', '30,000', '30k', '1.5k', '1,2m' → entero. None si no se entiende."""
    s = (text or "").strip().lower().replace(" ", "")
    m = _NUM.match(s)
    if not m:
        return None
    num, suf = m.groups()
    if suf:
        try:
            return int(round(float(num.replace(",", ".")) * (1_000 if suf == "k" else 1_000_000)))
        except ValueError:
            return None
    return int(num.replace(".", "").replace(",", ""))


def fmt_short(n: int) -> str:
    """150000 → '150k', 1500000 → '1.5m', 2000000000 → '2b' (un decimal, sin '.0')."""
    n = int(n or 0)
    for div, suf in ((1_000_000_000, "b"), (1_000_000, "m"), (1_000, "k")):
        if abs(n) >= div:
            v = f"{n / div:.1f}".rstrip("0").rstrip(".")
            return v + suf
    return str(n)


def _conn(db_path: str):
    conn = connect(db_path)
    conn.executescript(SCHEMA)
    return conn


def record(db_path: str, user_id: int, amount: int, channel_id: int, closed_by: int) -> bool:
    """Suma una donación. False si ese ticket ya estaba registrado."""
    conn = _conn(db_path)
    try:
        with write_tx(conn):
            cur = conn.execute("INSERT OR IGNORE INTO foco_donations(user_id, amount, channel_id, closed_by, created_at) "
                               "VALUES (?,?,?,?,?)", (user_id, amount, channel_id, closed_by, utcnow_iso()))
            return cur.rowcount > 0
    finally:
        conn.close()


def user_total(db_path: str, user_id: int) -> Tuple[int, int]:
    """(foco donado en total, cantidad de donaciones)."""
    conn = _conn(db_path)
    try:
        r = conn.execute("SELECT COALESCE(SUM(amount), 0) AS t, COUNT(*) AS n FROM foco_donations WHERE user_id=?",
                         (user_id,)).fetchone()
        return int(r["t"]), int(r["n"])
    finally:
        conn.close()


def top(db_path: str) -> List[Tuple[int, int, int]]:
    """[(user_id, foco donado, donaciones)] de mayor a menor."""
    conn = _conn(db_path)
    try:
        rows = conn.execute("SELECT user_id, SUM(amount) AS t, COUNT(*) AS n FROM foco_donations GROUP BY user_id "
                            "HAVING SUM(amount) > 0 ORDER BY t DESC, n DESC").fetchall()
        return [(int(r["user_id"]), int(r["t"]), int(r["n"])) for r in rows]
    finally:
        conn.close()


def weapons_of(items: List[str]) -> List[str]:
    """Las armas, armaduras y materiales de refinamiento (con spec) entre los ítems elegidos, en el mismo orden."""
    return [it for it in items if it in SPEC_ITEMS]


def parse_level(text: Optional[str]) -> Optional[int]:
    """'80' → 80. None si está vacío; ValueError si no es un nivel válido (0..SPEC_MAX)."""
    s = (text or "").strip()
    if not s:
        return None
    if not s.isdigit() or int(s) > SPEC_MAX:
        raise ValueError(s)
    return int(s)


def save_choice(db_path: str, user_id: int, items: List[str]) -> None:
    conn = _conn(db_path)
    try:
        with write_tx(conn):
            conn.execute("INSERT INTO foco_choices(user_id, items, updated_at) VALUES (?,?,?) "
                         "ON CONFLICT(user_id) DO UPDATE SET items=excluded.items, updated_at=excluded.updated_at",
                         (user_id, json.dumps(list(items)), utcnow_iso()))
    finally:
        conn.close()


def last_choice(db_path: str, user_id: int) -> List[str]:
    """Ítems del último ticket de la persona (vacío si nunca abrió uno desde este cambio)."""
    conn = _conn(db_path)
    try:
        r = conn.execute("SELECT items FROM foco_choices WHERE user_id=?", (user_id,)).fetchone()
        try:
            return [str(x) for x in json.loads(r["items"])] if r else []
        except (ValueError, TypeError):
            return []
    finally:
        conn.close()


def set_specs(db_path: str, user_id: int, specs: Dict[str, int]) -> None:
    conn = _conn(db_path)
    try:
        with write_tx(conn):
            for key, level in specs.items():
                conn.execute("INSERT INTO foco_specs(user_id, spec_key, level, updated_at) VALUES (?,?,?,?) "
                             "ON CONFLICT(user_id, spec_key) DO UPDATE SET level=excluded.level, updated_at=excluded.updated_at",
                             (user_id, key, int(level), utcnow_iso()))
    finally:
        conn.close()


def get_specs(db_path: str, user_id: int) -> Dict[str, int]:
    conn = _conn(db_path)
    try:
        return {r["spec_key"]: int(r["level"]) for r in
                conn.execute("SELECT spec_key, level FROM foco_specs WHERE user_id=?", (user_id,)).fetchall()}
    finally:
        conn.close()


def set_config(db_path: str, key: str, value: str, actor_id: int) -> None:
    conn = _conn(db_path)
    try:
        with write_tx(conn):
            conn.execute("INSERT INTO foco_config(key, value, updated_by, updated_at) VALUES (?,?,?,?) "
                         "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_by=excluded.updated_by, updated_at=excluded.updated_at",
                         (key, value, actor_id, utcnow_iso()))
    finally:
        conn.close()


def get_config(db_path: str, key: str) -> Optional[str]:
    conn = _conn(db_path)
    try:
        r = conn.execute("SELECT value FROM foco_config WHERE key=?", (key,)).fetchone()
        return r["value"] if r else None
    finally:
        conn.close()


def tree_of(item: str) -> List[Tuple[str, str]]:
    """[(ítem base, nombre)] de toda la línea de crafteo del ítem del ticket (rama main primero)."""
    main = SPEC_ITEMS[item][0]
    return SPEC_TREE.get(main) or REFINE_TREE.get(main) or [(main, SPEC_ITEMS[item][1])]


def tree_text(item: str, specs: Dict[str, int]) -> str:
    """Texto del formulario: una línea 'Nombre: nivel' por ítem de la línea (0 si todavía no tiene spec)."""
    return "\n".join(f"{name}: {specs.get(key, 0)}" for key, name in tree_of(item))


def parse_tree_text(item: str, text: Optional[str]) -> Dict[str, int]:
    """'Broadsword: 80\nClaymore: 0' -> {ítem base: nivel}. Ignora líneas vacías o de otros ítems; ValueError(línea) si un nivel no sirve."""
    by_name = {name.lower(): key for key, name in tree_of(item)}
    out: Dict[str, int] = {}
    for line in (text or "").splitlines():
        if not line.strip():
            continue
        name, sep, val = line.rpartition(":")
        key = by_name.get(name.strip().lower()) if sep else None
        if key is None:
            continue
        lv = parse_level(val)
        if lv is None:
            raise ValueError(line.strip())
        out[key] = lv
    return out
