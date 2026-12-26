"""Datos de /gastos (SQLite): cada compra hecha para la guild que alguien pide que le devuelvan en Wuju Coins."""
from typing import Optional, Tuple

import economy_db as eco
from dbutil import connect, utcnow_iso, write_tx

SCHEMA = """
CREATE TABLE IF NOT EXISTS gastos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    amount INTEGER NOT NULL CHECK (amount > 0),
    paid_amount INTEGER,
    tab TEXT NOT NULL,
    place TEXT NOT NULL CHECK (place IN ('ho', 'city')),
    photo TEXT NOT NULL,                       -- nombres de los adjuntos, separados por coma
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
    message_id INTEGER,
    created_at TEXT NOT NULL,
    decided_by INTEGER,
    decided_at TEXT,
    reject_reason TEXT
);
CREATE INDEX IF NOT EXISTS gastos_by_message ON gastos(message_id);
"""


def init_schema(db_path: str) -> None:
    conn = connect(db_path)
    try:
        conn.executescript(SCHEMA)
    finally:
        conn.close()


def _write(db_path: str, sql: str, args=()) -> int:
    """Ejecuta una escritura y devuelve el id insertado (si fue un INSERT)."""
    conn = connect(db_path)
    try:
        with write_tx(conn):
            return conn.execute(sql, args).lastrowid
    finally:
        conn.close()


def create(db_path: str, *, guild_id: int, user_id: int, amount: int, tab: str, place: str, photo: str) -> int:
    return int(_write(db_path, "INSERT INTO gastos(guild_id, user_id, amount, tab, place, photo, created_at) VALUES (?,?,?,?,?,?,?)",
                      (guild_id, user_id, int(amount), tab, place, photo, utcnow_iso())))


def set_message(db_path: str, gasto_id: int, message_id: int) -> None:
    _write(db_path, "UPDATE gastos SET message_id=? WHERE id=?", (message_id, gasto_id))


def drop(db_path: str, gasto_id: int) -> None:
    """No se pudo publicar: el gasto no queda registrado."""
    _write(db_path, "DELETE FROM gastos WHERE id=? AND status='pending' AND message_id IS NULL", (gasto_id,))


def by_message(db_path: str, message_id: int) -> Optional[dict]:
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT * FROM gastos WHERE message_id=?", (message_id,)).fetchone()
        return dict(r) if r else None
    finally:
        conn.close()


def decide(db_path: str, gasto_id: int, actor_id: int, *, amount: Optional[int] = None, reason: Optional[str] = None) -> Tuple[bool, dict]:
    """Con `amount` aprueba y paga ese monto (en la misma transacción); sin él, rechaza con `reason`.
    (True, gasto) si se aplicó; (False, gasto) si ya estaba resuelto."""
    approve = amount is not None
    conn = connect(db_path)
    try:
        with write_tx(conn):
            n = conn.execute("UPDATE gastos SET status=?, paid_amount=?, reject_reason=?, decided_by=?, decided_at=? WHERE id=? AND status='pending'",
                             ("approved" if approve else "rejected", amount, None if approve else reason, actor_id, utcnow_iso(), gasto_id)).rowcount
            r = dict(conn.execute("SELECT * FROM gastos WHERE id=?", (gasto_id,)).fetchone())
            if n and approve:
                text, related = f"Gasto #{r['id']} — {r['tab']}"[:200], f"gasto:{r['id']}"
                op = eco.tx_new_operation(conn, kind="add", actor_id=actor_id, request_key=related, total_amount=amount, target_count=1,
                                          reason=text, related_id=related)
                eco.tx_move(conn, op_id=op, user_id=r["user_id"], delta=amount, mov_type="gasto", reason=text, actor_id=actor_id, related_id=related)
            return bool(n), r
    finally:
        conn.close()
