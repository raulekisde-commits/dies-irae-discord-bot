"""Avisos de loot no depositado que staff manda desde el Analizador de loot de la web (migración v33 de la web).
Guarda cada mensaje publicado (para los botones Solucionado / Cobrar) y arma el cobro sugerido: valor estimado +20%."""
import json
import math
import re
from typing import List, Optional, Tuple

from dbutil import connect, write_tx, utcnow_iso

CHARGE_MARKUP = 1.20                      # se cobra el valor estimado de la web +20%

SCHEMA = """
CREATE TABLE IF NOT EXISTS loot_web_tags (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    notice_id   INTEGER NOT NULL UNIQUE,      -- id de loot_notices en Supabase
    guild_id    INTEGER NOT NULL,
    run_id      INTEGER,
    channel_id  INTEGER NOT NULL,
    message_id  INTEGER NOT NULL UNIQUE,
    thread_id   INTEGER,
    player      TEXT NOT NULL,
    discord_id  INTEGER,
    title       TEXT,
    items       TEXT NOT NULL,                -- JSON [{id, name, ench, qty, est}]
    status      TEXT NOT NULL DEFAULT 'open', -- open | solved
    charged     INTEGER NOT NULL DEFAULT 0,   -- total cobrado del balance (0 = no se cobró)
    created_at  TEXT NOT NULL,
    resolved_by INTEGER,
    resolved_at TEXT
);
"""


def init_schema(db_path: str) -> None:
    conn = connect(db_path)
    try:
        conn.executescript(SCHEMA)
    finally:
        conn.close()


# ---------- ítems que manda la web ----------
_ID_RE = re.compile(r"^[A-Za-z0-9_@]{2,80}$")


def clean_items(raw) -> List[dict]:
    """Ítems de un aviso: [{id, name, ench, qty, est}] válidos (qty > 0); est = valor estimado por unidad o None."""
    out = []
    for it in raw if isinstance(raw, list) else []:
        if not isinstance(it, dict):
            continue
        iid = str(it.get("id") or "").strip()
        try:
            qty = int(it.get("qty") or 0)
        except (TypeError, ValueError):
            qty = 0
        if not _ID_RE.match(iid) or qty <= 0:
            continue
        try:
            est = float(it.get("est")) if it.get("est") not in (None, "") else None
        except (TypeError, ValueError):
            est = None
        try:
            ench = int(it.get("ench") or 0)
        except (TypeError, ValueError):
            ench = 0
        out.append({"id": iid, "name": str(it.get("name") or iid)[:80], "ench": max(0, min(ench, 4)), "qty": min(qty, 999999),
                    "est": est if est and est > 0 else None})
    return out


def card_items(items: List[dict]) -> List[dict]:
    """Formato de chestcard.render_with_icons."""
    return [{"item": m["name"], "item_id": m["id"], "enchant": m["ench"], "qty": m["qty"]} for m in items]


def item_label(m: dict) -> str:
    return m["name"] + (f" .{m['ench']}" if m.get("ench") else "")


def charge_lines(items: List[dict]) -> Tuple[List[Tuple[str, int, Optional[int]]], int]:
    """([(ítem, cantidad, precio total o None si no tiene estimado)], total). Precio = estimado × 1,2 × cantidad (redondeado arriba)."""
    lines, total = [], 0
    for m in items:
        price = int(math.ceil(m["est"] * CHARGE_MARKUP * m["qty"])) if m.get("est") else None
        lines.append((item_label(m), m["qty"], price))
        total += price or 0
    return lines, total


# ---------- persistencia ----------
def add_tag(db_path: str, notice: dict, guild_id: int, channel_id: int, message_id: int, discord_id: Optional[int],
            items: List[dict]) -> int:
    conn = connect(db_path)
    try:
        with write_tx(conn):
            cur = conn.execute(
                "INSERT INTO loot_web_tags(notice_id, guild_id, run_id, channel_id, message_id, player, discord_id, title, items, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (int(notice["id"]), guild_id, notice.get("run_id"), channel_id, message_id, str(notice.get("player") or "")[:60],
                 discord_id, str(notice.get("title") or "")[:120], json.dumps(items, ensure_ascii=False), utcnow_iso()))
            return int(cur.lastrowid)
    finally:
        conn.close()


def by_notice(db_path: str, notice_id: int) -> Optional[dict]:
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT * FROM loot_web_tags WHERE notice_id=?", (int(notice_id),)).fetchone()
        return _row(r)
    finally:
        conn.close()


def set_thread(db_path: str, tag_id: int, thread_id: int) -> None:
    conn = connect(db_path)
    try:
        with write_tx(conn):
            conn.execute("UPDATE loot_web_tags SET thread_id=? WHERE id=?", (thread_id, tag_id))
    finally:
        conn.close()


def _row(r) -> Optional[dict]:
    if r is None:
        return None
    d = dict(r)
    try:
        d["items"] = clean_items(json.loads(d.get("items") or "[]"))
    except ValueError:
        d["items"] = []
    return d


def by_message(db_path: str, message_id: int) -> Optional[dict]:
    conn = connect(db_path)
    try:
        return _row(conn.execute("SELECT * FROM loot_web_tags WHERE message_id=?", (int(message_id),)).fetchone())
    finally:
        conn.close()


def get(db_path: str, tag_id: int) -> Optional[dict]:
    conn = connect(db_path)
    try:
        return _row(conn.execute("SELECT * FROM loot_web_tags WHERE id=?", (int(tag_id),)).fetchone())
    finally:
        conn.close()


def resolve(db_path: str, tag_id: int, actor_id: int) -> bool:
    """Marca solucionado. False si ya lo estaba."""
    conn = connect(db_path)
    try:
        with write_tx(conn):
            cur = conn.execute("UPDATE loot_web_tags SET status='solved', resolved_by=?, resolved_at=? WHERE id=? AND status='open'",
                               (actor_id, utcnow_iso(), tag_id))
            return cur.rowcount > 0
    finally:
        conn.close()


def set_charged(db_path: str, tag_id: int, amount: int) -> None:
    conn = connect(db_path)
    try:
        with write_tx(conn):
            conn.execute("UPDATE loot_web_tags SET charged=charged+? WHERE id=?", (int(amount), tag_id))
    finally:
        conn.close()
