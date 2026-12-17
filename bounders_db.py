"""Datos del servidor Bounders (World Boss): /wb, registro propio, invitados y stats de World Boss.

SQLite del bot (mismo archivo que el resto). Las horas se guardan en ISO UTC sin microsegundos.
El registro del servidor main (albion_links) solo se LEE desde bounders.py: acá no se toca.
"""
import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

from dbutil import connect, write_tx

ACTIVE = ("signup", "running")
SCOUT_LIMIT = 3

SCHEMA = """
CREATE TABLE IF NOT EXISTS bnd_settings (
    key   TEXT PRIMARY KEY,
    value TEXT
);
CREATE TABLE IF NOT EXISTS bnd_guilds (                 -- guilds habilitadas para el registro de Bounders
    name            TEXT PRIMARY KEY COLLATE NOCASE,
    albion_guild_id TEXT,
    role_id         INTEGER NOT NULL,                     -- rol de la guild
    perm_role_id    INTEGER NOT NULL,                     -- rol de permisos
    added_by        INTEGER,
    added_at        TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS bnd_links (                  -- registro de Bounders (independiente de albion_links del main)
    discord_id   INTEGER PRIMARY KEY,
    char_id      TEXT,
    char_name    TEXT NOT NULL,
    guild_name   TEXT NOT NULL,
    method       TEXT NOT NULL DEFAULT 'auto',            -- auto | manual (aprobado por reclutador)
    grace_until  TEXT,                                    -- aprobado a mano: no se chequea hasta esta hora
    status       TEXT NOT NULL DEFAULT 'ok',              -- ok | revoked
    approved_by  INTEGER,
    registered_at TEXT NOT NULL,
    updated_at   TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_bnd_links_char ON bnd_links(lower(char_name)) WHERE status = 'ok';
CREATE TABLE IF NOT EXISTS bnd_requests (               -- cola del botón Registrarme
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    discord_id  INTEGER NOT NULL,
    char_name   TEXT NOT NULL,
    guild_name  TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'queued',           -- queued | retry | review | approved | rejected | done
    tries       INTEGER NOT NULL DEFAULT 0,
    next_try_at TEXT NOT NULL,
    char_id     TEXT,
    api_guild   TEXT,
    message_id  INTEGER,
    pinged      INTEGER NOT NULL DEFAULT 0,
    actor_id    INTEGER,
    reason      TEXT,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_bnd_requests_status ON bnd_requests(status, next_try_at);
CREATE INDEX IF NOT EXISTS ix_bnd_requests_user ON bnd_requests(discord_id, created_at);
CREATE TABLE IF NOT EXISTS bnd_approvers (              -- /permisos-approve: quién puede dar Approved a los de su guild
    discord_id INTEGER NOT NULL,
    guild_name TEXT NOT NULL COLLATE NOCASE,
    added_by   INTEGER,
    added_at   TEXT NOT NULL,
    PRIMARY KEY (discord_id, guild_name)
);
CREATE TABLE IF NOT EXISTS bnd_guests (
    discord_id INTEGER PRIMARY KEY,
    kind       TEXT NOT NULL,                             -- normal | premium
    invited_by INTEGER NOT NULL,
    invited_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS bnd_pending_msgs (           -- /registro pendientes: mensajes que se van editando
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_id       INTEGER NOT NULL,
    message_ids_json TEXT NOT NULL DEFAULT '[]',
    role_ids_json    TEXT NOT NULL DEFAULT '[]',
    user_ids_json    TEXT NOT NULL DEFAULT '[]',          -- a quiénes se tagueó al publicar
    active           INTEGER NOT NULL DEFAULT 1,
    created_at       TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS wb_runs (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id      INTEGER NOT NULL,
    channel_id    INTEGER NOT NULL,
    message_id    INTEGER,
    thread_id     INTEGER,
    created_by    INTEGER NOT NULL,
    comp_name     TEXT NOT NULL,
    snapshot_json TEXT NOT NULL,
    basilisk_pos  INTEGER,
    status        TEXT NOT NULL DEFAULT 'signup',         -- signup | running | closed | cancelled
    created_at    TEXT NOT NULL,
    started_at    TEXT,
    ended_at      TEXT,
    smogg_open    INTEGER NOT NULL DEFAULT 0              -- 1 = quien tiró el /wb sacó la prioridad Smogg
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_wb_runs_active ON wb_runs(guild_id) WHERE status IN ('signup', 'running');
CREATE TABLE IF NOT EXISTS wb_signups (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id        INTEGER NOT NULL,
    slot_key      TEXT NOT NULL,                          -- p:N | scout:N | bg:N
    user_id       INTEGER NOT NULL,
    chosen_option TEXT,                                   -- basilisk | opción del slot | NULL
    has_scout     INTEGER NOT NULL DEFAULT 0,
    is_smogg      INTEGER NOT NULL DEFAULT 0,
    assigned_by   INTEGER,
    joined_at     TEXT NOT NULL,
    left_at       TEXT,                                   -- NULL = sigue anotado
    left_reason   TEXT,
    FOREIGN KEY(run_id) REFERENCES wb_runs(id) ON DELETE CASCADE
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_wb_signups_slot ON wb_signups(run_id, slot_key) WHERE left_at IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS ux_wb_signups_user ON wb_signups(run_id, user_id) WHERE left_at IS NULL;
CREATE INDEX IF NOT EXISTS ix_wb_signups_user ON wb_signups(user_id);
CREATE TABLE IF NOT EXISTS wb_bumps (                   -- quién pisó a quién (con scout se pisa una sola vez por /wb)
    run_id     INTEGER NOT NULL,
    bumper_id  INTEGER NOT NULL,
    bumped_id  INTEGER NOT NULL,
    slot_key   TEXT NOT NULL,
    at         TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_wb_bumps ON wb_bumps(run_id, bumper_id);
CREATE TABLE IF NOT EXISTS wb_vacancies (               -- slots liberados con !cambio durante la actividad
    run_id    INTEGER NOT NULL,
    slot_key  TEXT NOT NULL,
    opened_by INTEGER NOT NULL,
    opened_at TEXT NOT NULL,
    PRIMARY KEY (run_id, slot_key)
);
"""


def now_dt() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat()


def parse(text: Optional[str]) -> Optional[datetime]:
    if not text:
        return None
    dt = datetime.fromisoformat(text)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def init_schema(db_path: str) -> None:
    conn = connect(db_path)
    try:
        conn.executescript(SCHEMA)
        cols = {r[1] for r in conn.execute("PRAGMA table_info(wb_runs)")}
        if "smogg_open" not in cols:                                  # bases creadas antes de la columna
            conn.execute("ALTER TABLE wb_runs ADD COLUMN smogg_open INTEGER NOT NULL DEFAULT 0")
            conn.commit()
    finally:
        conn.close()


# ============================================================
# Ajustes
# ============================================================
def get_setting(db_path: str, key: str, default: str = "") -> str:
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT value FROM bnd_settings WHERE key=?", (key,)).fetchone()
        return r["value"] if r and r["value"] is not None else default
    finally:
        conn.close()


def set_setting(db_path: str, key: str, value: Optional[str]) -> None:
    conn = connect(db_path)
    try:
        if value is None:
            conn.execute("DELETE FROM bnd_settings WHERE key=?", (key,))
        else:
            conn.execute("INSERT INTO bnd_settings(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))
    finally:
        conn.close()


# ============================================================
# Guilds habilitadas
# ============================================================
@dataclass
class BGuild:
    name: str
    albion_guild_id: Optional[str]
    role_id: int
    perm_role_id: int


def _bguild(r) -> BGuild:
    return BGuild(r["name"], r["albion_guild_id"], int(r["role_id"]), int(r["perm_role_id"]))


def upsert_guild(db_path: str, name: str, albion_guild_id: Optional[str], role_id: int, perm_role_id: int, actor_id: int) -> None:
    conn = connect(db_path)
    try:
        conn.execute("""INSERT INTO bnd_guilds(name, albion_guild_id, role_id, perm_role_id, added_by, added_at) VALUES (?,?,?,?,?,?)
                        ON CONFLICT(name) DO UPDATE SET albion_guild_id=excluded.albion_guild_id, role_id=excluded.role_id,
                        perm_role_id=excluded.perm_role_id, added_by=excluded.added_by""",
                     (name.strip(), albion_guild_id, int(role_id), int(perm_role_id), actor_id, iso(now_dt())))
    finally:
        conn.close()


def remove_guild(db_path: str, name: str) -> bool:
    conn = connect(db_path)
    try:
        return conn.execute("DELETE FROM bnd_guilds WHERE name=?", (name.strip(),)).rowcount > 0
    finally:
        conn.close()


def list_guilds(db_path: str) -> List[BGuild]:
    conn = connect(db_path)
    try:
        return [_bguild(r) for r in conn.execute("SELECT * FROM bnd_guilds ORDER BY name")]
    finally:
        conn.close()


def get_guild(db_path: str, name: str) -> Optional[BGuild]:
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT * FROM bnd_guilds WHERE name=?", ((name or "").strip(),)).fetchone()
        return _bguild(r) if r else None
    finally:
        conn.close()


# ============================================================
# Registro
# ============================================================
@dataclass
class Link:
    discord_id: int
    char_id: Optional[str]
    char_name: str
    guild_name: str
    method: str
    grace_until: Optional[str]
    status: str


def _link(r) -> Link:
    return Link(int(r["discord_id"]), r["char_id"], r["char_name"], r["guild_name"], r["method"], r["grace_until"], r["status"])


def get_link(db_path: str, discord_id: int) -> Optional[Link]:
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT * FROM bnd_links WHERE discord_id=?", (discord_id,)).fetchone()
        return _link(r) if r else None
    finally:
        conn.close()


def active_links(db_path: str) -> List[Link]:
    conn = connect(db_path)
    try:
        return [_link(r) for r in conn.execute("SELECT * FROM bnd_links WHERE status='ok'")]
    finally:
        conn.close()


def char_owner(db_path: str, char_name: str) -> Optional[int]:
    """Cuenta de Discord que ya tiene registrado ese personaje en Bounders (activo)."""
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT discord_id FROM bnd_links WHERE lower(char_name)=lower(?) AND status='ok'", (char_name,)).fetchone()
        return int(r["discord_id"]) if r else None
    finally:
        conn.close()


def save_link(db_path: str, discord_id: int, char_id: Optional[str], char_name: str, guild_name: str, *, method: str = "auto",
              grace_hours: int = 0, approved_by: Optional[int] = None) -> Optional[str]:
    """Guarda (o pisa) el registro de una persona. Devuelve la guild anterior si cambió, para sacarle esos roles."""
    now = now_dt()
    grace = iso(now + timedelta(hours=grace_hours)) if grace_hours else None
    conn = connect(db_path)
    try:
        with write_tx(conn):
            old = conn.execute("SELECT guild_name, status FROM bnd_links WHERE discord_id=?", (discord_id,)).fetchone()
            conn.execute("""INSERT INTO bnd_links(discord_id, char_id, char_name, guild_name, method, grace_until, status, approved_by, registered_at, updated_at)
                            VALUES (?,?,?,?,?,?,'ok',?,?,?)
                            ON CONFLICT(discord_id) DO UPDATE SET char_id=excluded.char_id, char_name=excluded.char_name,
                              guild_name=excluded.guild_name, method=excluded.method, grace_until=excluded.grace_until, status='ok',
                              approved_by=excluded.approved_by, updated_at=excluded.updated_at""",
                         (discord_id, char_id, char_name, guild_name, method, grace, approved_by, iso(now), iso(now)))
        if old and old["status"] == "ok" and (old["guild_name"] or "").casefold() != guild_name.casefold():
            return old["guild_name"]
        return None
    finally:
        conn.close()


def revoke_link(db_path: str, discord_id: int) -> bool:
    conn = connect(db_path)
    try:
        return conn.execute("UPDATE bnd_links SET status='revoked', updated_at=? WHERE discord_id=? AND status='ok'",
                            (iso(now_dt()), discord_id)).rowcount > 0
    finally:
        conn.close()


def in_grace(link: Link, now: Optional[datetime] = None) -> bool:
    g = parse(link.grace_until)
    return bool(g and g > (now or now_dt()))


# ---------- cola de solicitudes ----------
@dataclass
class Req:
    id: int
    discord_id: int
    char_name: str
    guild_name: str
    status: str
    tries: int
    next_try_at: str
    char_id: Optional[str]
    api_guild: Optional[str]
    message_id: Optional[int]
    created_at: str


def _req(r) -> Req:
    return Req(int(r["id"]), int(r["discord_id"]), r["char_name"], r["guild_name"], r["status"], int(r["tries"]), r["next_try_at"],
               r["char_id"], r["api_guild"], r["message_id"], r["created_at"])


OPEN_REQ = ("queued", "retry", "review")


def open_request(db_path: str, discord_id: int) -> Optional[Req]:
    conn = connect(db_path)
    try:
        r = conn.execute(f"SELECT * FROM bnd_requests WHERE discord_id=? AND status IN {OPEN_REQ} ORDER BY id DESC LIMIT 1", (discord_id,)).fetchone()
        return _req(r) if r else None
    finally:
        conn.close()


def seconds_until_next_attempt(db_path: str, discord_id: int, per_hours: int = 1, now: Optional[datetime] = None) -> int:
    """0 si puede intentar; si no, cuántos segundos faltan (1 intento por hora)."""
    now = now or now_dt()
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT created_at FROM bnd_requests WHERE discord_id=? ORDER BY id DESC LIMIT 1", (discord_id,)).fetchone()
    finally:
        conn.close()
    last = parse(r["created_at"]) if r else None
    if last is None:
        return 0
    left = (last + timedelta(hours=per_hours) - now).total_seconds()
    return max(0, int(left))


def create_request(db_path: str, discord_id: int, char_name: str, guild_name: str, now: Optional[datetime] = None) -> int:
    now = now or now_dt()
    conn = connect(db_path)
    try:
        cur = conn.execute("INSERT INTO bnd_requests(discord_id, char_name, guild_name, status, next_try_at, created_at, updated_at) "
                           "VALUES (?,?,?,'queued',?,?,?)", (discord_id, char_name, guild_name, iso(now), iso(now), iso(now)))
        return int(cur.lastrowid)
    finally:
        conn.close()


def queue_position(db_path: str, req_id: int) -> int:
    conn = connect(db_path)
    try:
        return int(conn.execute("SELECT COUNT(*) FROM bnd_requests WHERE status='queued' AND id<=?", (req_id,)).fetchone()[0])
    finally:
        conn.close()


def next_due(db_path: str, now: Optional[datetime] = None) -> Optional[Req]:
    """Próxima solicitud a procesar: primero las nuevas (en orden), después los reintentos vencidos."""
    now = now or now_dt()
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT * FROM bnd_requests WHERE status IN ('queued','retry') AND next_try_at<=? "
                         "ORDER BY CASE status WHEN 'queued' THEN 0 ELSE 1 END, id LIMIT 1", (iso(now),)).fetchone()
        return _req(r) if r else None
    finally:
        conn.close()


def get_request(db_path: str, req_id: int) -> Optional[Req]:
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT * FROM bnd_requests WHERE id=?", (req_id,)).fetchone()
        return _req(r) if r else None
    finally:
        conn.close()


def request_by_message(db_path: str, message_id: int) -> Optional[Req]:
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT * FROM bnd_requests WHERE message_id=?", (message_id,)).fetchone()
        return _req(r) if r else None
    finally:
        conn.close()


def update_request(db_path: str, req_id: int, **cols) -> None:
    allowed = {"status", "tries", "next_try_at", "char_id", "api_guild", "message_id", "pinged", "actor_id", "reason"}
    cols = {k: v for k, v in cols.items() if k in allowed}
    if not cols:
        return
    cols["updated_at"] = iso(now_dt())
    conn = connect(db_path)
    try:
        conn.execute(f"UPDATE bnd_requests SET {', '.join(f'{k}=?' for k in cols)} WHERE id=?", (*cols.values(), req_id))
    finally:
        conn.close()


def close_review(db_path: str, req_id: int, status: str, actor_id: int) -> Optional[Req]:
    """Aprobar / rechazar una solicitud en revisión. None si ya la resolvió otro reclutador."""
    conn = connect(db_path)
    try:
        with write_tx(conn):
            n = conn.execute("UPDATE bnd_requests SET status=?, actor_id=?, updated_at=? WHERE id=? AND status='review'",
                             (status, actor_id, iso(now_dt()), req_id)).rowcount
        if not n:
            return None
        return _req(conn.execute("SELECT * FROM bnd_requests WHERE id=?", (req_id,)).fetchone())
    finally:
        conn.close()


def unpinged_reviews(db_path: str) -> List[int]:
    conn = connect(db_path)
    try:
        return [int(r[0]) for r in conn.execute("SELECT id FROM bnd_requests WHERE status='review' AND pinged=0")]
    finally:
        conn.close()


def count_reviews(db_path: str) -> int:
    conn = connect(db_path)
    try:
        return int(conn.execute("SELECT COUNT(*) FROM bnd_requests WHERE status='review'").fetchone()[0])
    finally:
        conn.close()


def mark_pinged(db_path: str, ids: List[int]) -> None:
    if not ids:
        return
    conn = connect(db_path)
    try:
        conn.execute(f"UPDATE bnd_requests SET pinged=1 WHERE id IN ({','.join('?' * len(ids))})", ids)
    finally:
        conn.close()


# ============================================================
# Permiso de approve por guild
# ============================================================
def add_approver(db_path: str, discord_id: int, guild_name: str, actor_id: int) -> bool:
    """False si ya lo tenía."""
    conn = connect(db_path)
    try:
        return conn.execute("INSERT OR IGNORE INTO bnd_approvers(discord_id, guild_name, added_by, added_at) VALUES (?,?,?,?)",
                            (discord_id, guild_name.strip(), actor_id, iso(now_dt()))).rowcount > 0
    finally:
        conn.close()


def approver_guilds(db_path: str, discord_id: int) -> List[str]:
    conn = connect(db_path)
    try:
        return [r["guild_name"] for r in conn.execute("SELECT guild_name FROM bnd_approvers WHERE discord_id=? ORDER BY guild_name", (discord_id,))]
    finally:
        conn.close()


# ============================================================
# Invitados
# ============================================================
def set_guest(db_path: str, discord_id: int, kind: str, invited_by: int) -> Optional[str]:
    """Guarda el invitado (premium reemplaza a normal y viceversa). Devuelve el tipo anterior, si tenía."""
    conn = connect(db_path)
    try:
        with write_tx(conn):
            old = conn.execute("SELECT kind FROM bnd_guests WHERE discord_id=?", (discord_id,)).fetchone()
            conn.execute("INSERT INTO bnd_guests(discord_id, kind, invited_by, invited_at) VALUES (?,?,?,?) "
                         "ON CONFLICT(discord_id) DO UPDATE SET kind=excluded.kind, invited_by=excluded.invited_by, invited_at=excluded.invited_at",
                         (discord_id, kind, invited_by, iso(now_dt())))
        return old["kind"] if old else None
    finally:
        conn.close()


def remove_guest(db_path: str, discord_id: int) -> Optional[str]:
    conn = connect(db_path)
    try:
        with write_tx(conn):
            old = conn.execute("SELECT kind FROM bnd_guests WHERE discord_id=?", (discord_id,)).fetchone()
            conn.execute("DELETE FROM bnd_guests WHERE discord_id=?", (discord_id,))
        return old["kind"] if old else None
    finally:
        conn.close()


def get_guest(db_path: str, discord_id: int) -> Optional[str]:
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT kind FROM bnd_guests WHERE discord_id=?", (discord_id,)).fetchone()
        return r["kind"] if r else None
    finally:
        conn.close()


def list_guests(db_path: str) -> List[sqlite3.Row]:
    conn = connect(db_path)
    try:
        return list(conn.execute("SELECT * FROM bnd_guests ORDER BY invited_at"))
    finally:
        conn.close()


# ============================================================
# Lista viva de pendientes
# ============================================================
def save_pending_msg(db_path: str, channel_id: int, message_ids: List[int], role_ids: List[int], user_ids: List[int]) -> int:
    conn = connect(db_path)
    try:
        with write_tx(conn):
            conn.execute("UPDATE bnd_pending_msgs SET active=0")                 # solo una lista viva a la vez
            cur = conn.execute("INSERT INTO bnd_pending_msgs(channel_id, message_ids_json, role_ids_json, user_ids_json, created_at) VALUES (?,?,?,?,?)",
                               (channel_id, json.dumps(message_ids), json.dumps(role_ids), json.dumps(user_ids), iso(now_dt())))
        return int(cur.lastrowid)
    finally:
        conn.close()


def active_pending_msg(db_path: str) -> Optional[dict]:
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT * FROM bnd_pending_msgs WHERE active=1 ORDER BY id DESC LIMIT 1").fetchone()
        if not r:
            return None
        return {"id": r["id"], "channel_id": r["channel_id"], "message_ids": json.loads(r["message_ids_json"]),
                "role_ids": json.loads(r["role_ids_json"]), "user_ids": json.loads(r["user_ids_json"])}
    finally:
        conn.close()


# ============================================================
# World Boss
# ============================================================
@dataclass
class Run:
    id: int
    guild_id: int
    channel_id: int
    message_id: Optional[int]
    thread_id: Optional[int]
    created_by: int
    comp_name: str
    positions: List[dict]
    basilisk_pos: Optional[int]
    status: str
    created_at: str
    started_at: Optional[str]
    ended_at: Optional[str]
    comp_id: Optional[int] = None
    smogg_open: bool = False


def _run(r) -> Run:
    snap = json.loads(r["snapshot_json"] or "{}")
    return Run(int(r["id"]), int(r["guild_id"]), int(r["channel_id"]), r["message_id"], r["thread_id"], int(r["created_by"]), r["comp_name"],
               list(snap.get("positions") or []), r["basilisk_pos"], r["status"], r["created_at"], r["started_at"], r["ended_at"],
               snap.get("comp_id"), bool(r["smogg_open"]))


@dataclass
class Signup:
    id: int
    slot_key: str
    user_id: int
    chosen_option: Optional[str]
    has_scout: bool
    is_smogg: bool
    joined_at: str
    left_at: Optional[str]


def _signup(r) -> Signup:
    return Signup(int(r["id"]), r["slot_key"], int(r["user_id"]), r["chosen_option"], bool(r["has_scout"]), bool(r["is_smogg"]),
                  r["joined_at"], r["left_at"])


FREE_SLOT_NAME = "libre"            # así queda en /compo un puesto de la web sin build: en el /wb no existe


def comp_positions(db_path: str, composition_id: int) -> List[dict]:
    """Posiciones de una composición de /compo (todas las parties en una sola lista), con sus opciones. Numeradas desde 1.
    Los puestos «Libre» (sin build en la web) se saltean: una party con builds hasta el 9 es de 9 personas."""
    conn = connect(db_path)
    try:
        slots = list(conn.execute("SELECT id, party_no, position_no, role_name, emoji FROM cta_slots WHERE composition_id=? "
                                  "ORDER BY party_no, position_no", (composition_id,)))
        slots = [s for s in slots if (s["role_name"] or "").strip().casefold() != FREE_SLOT_NAME]
        out = []
        for i, s in enumerate(slots, start=1):
            try:
                opts = [o["name"] for o in conn.execute("SELECT name FROM cta_slot_options WHERE slot_id=? ORDER BY rowid", (s["id"],))]
            except sqlite3.OperationalError:
                opts = []
            out.append({"no": i, "name": s["role_name"], "emoji": s["emoji"] or "", "options": opts,
                        "party": int(s["party_no"]), "pos": int(s["position_no"])})                  # para «Ver mi build»
        return out
    finally:
        conn.close()


def main_compositions(db_path: str, guild_id: int) -> List[Tuple[int, str]]:
    conn = connect(db_path)
    try:
        return [(int(r["id"]), r["name"]) for r in conn.execute("SELECT id, name FROM cta_compositions WHERE guild_id=? ORDER BY name", (guild_id,))]
    except sqlite3.OperationalError:
        return []
    finally:
        conn.close()


def create_run(db_path: str, guild_id: int, channel_id: int, created_by: int, comp_name: str, positions: List[dict],
               basilisk_pos: Optional[int], now: Optional[datetime] = None, comp_id: Optional[int] = None) -> Optional[int]:
    """None si ya hay un /wb activo."""
    conn = connect(db_path)
    try:
        try:
            cur = conn.execute("INSERT INTO wb_runs(guild_id, channel_id, created_by, comp_name, snapshot_json, basilisk_pos, created_at) "
                               "VALUES (?,?,?,?,?,?,?)", (guild_id, channel_id, created_by, comp_name, json.dumps({"positions": positions, "comp_id": comp_id}),
                                                          basilisk_pos, iso(now or now_dt())))
        except sqlite3.IntegrityError:
            return None
        return int(cur.lastrowid)
    finally:
        conn.close()


def set_run_messages(db_path: str, run_id: int, message_id: Optional[int] = None, thread_id: Optional[int] = None) -> None:
    conn = connect(db_path)
    try:
        if message_id is not None:
            conn.execute("UPDATE wb_runs SET message_id=? WHERE id=?", (message_id, run_id))
        if thread_id is not None:
            conn.execute("UPDATE wb_runs SET thread_id=? WHERE id=?", (thread_id, run_id))
    finally:
        conn.close()


def get_run(db_path: str, run_id: int) -> Optional[Run]:
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT * FROM wb_runs WHERE id=?", (run_id,)).fetchone()
        return _run(r) if r else None
    finally:
        conn.close()


def active_run(db_path: str, guild_id: int) -> Optional[Run]:
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT * FROM wb_runs WHERE guild_id=? AND status IN ('signup','running') ORDER BY id DESC LIMIT 1", (guild_id,)).fetchone()
        return _run(r) if r else None
    finally:
        conn.close()


def run_by_message(db_path: str, message_id: int) -> Optional[Run]:
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT * FROM wb_runs WHERE message_id=?", (message_id,)).fetchone()
        return _run(r) if r else None
    finally:
        conn.close()


def last_signup(db_path: str, run_id: int, user_id: int) -> Optional[Signup]:
    """Fila actual de la persona en ese /wb (o la última, si ya terminó)."""
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT * FROM wb_signups WHERE run_id=? AND user_id=? ORDER BY (left_at IS NULL) DESC, id DESC LIMIT 1",
                         (run_id, user_id)).fetchone()
        return _signup(r) if r else None
    finally:
        conn.close()


def active_signups(db_path: str, run_id: int) -> List[Signup]:
    conn = connect(db_path)
    try:
        return [_signup(r) for r in conn.execute("SELECT * FROM wb_signups WHERE run_id=? AND left_at IS NULL ORDER BY id", (run_id,))]
    finally:
        conn.close()


def final_signups(db_path: str, run_id: int) -> List[Signup]:
    """La party tal como terminó el /wb: los anotados activos, o los que se cerraron con el fin (no los que se fueron antes)."""
    conn = connect(db_path)
    try:
        return [_signup(r) for r in conn.execute(
            "SELECT * FROM wb_signups WHERE run_id=? AND (left_at IS NULL OR left_reason='fin') ORDER BY id", (run_id,))]
    finally:
        conn.close()


def vacancies(db_path: str, run_id: int) -> List[str]:
    conn = connect(db_path)
    try:
        return [r["slot_key"] for r in conn.execute("SELECT slot_key FROM wb_vacancies WHERE run_id=? ORDER BY opened_at", (run_id,))]
    finally:
        conn.close()


def scout_key_free(signups: List[Signup]) -> Optional[str]:
    used = {s.slot_key for s in signups}
    return next((f"scout:{k}" for k in range(1, SCOUT_LIMIT + 1) if f"scout:{k}" not in used), None)


def bg_key_next(conn, run_id: int) -> str:
    n = 0
    for r in conn.execute("SELECT slot_key FROM wb_signups WHERE run_id=? AND slot_key LIKE 'bg:%'", (run_id,)):
        try:
            n = max(n, int(r["slot_key"].split(":", 1)[1]))
        except ValueError:
            pass
    return f"bg:{n + 1}"


class SlotError(Exception):
    pass


def take_slot(db_path: str, run_id: int, user_id: int, slot_key: str, *, chosen_option: Optional[str] = None, has_scout: bool = False,
              is_smogg: bool = False, assigned_by: Optional[int] = None, replace_user: Optional[int] = None,
              now: Optional[datetime] = None) -> Tuple[str, Optional[int]]:
    """Anota a alguien en un slot. slot_key 'scout' / 'bg' eligen el número solos.
    replace_user: el ocupante que se puede pisar (si el slot está ocupado por otra persona, falla).
    Durante la actividad solo se puede entrar en un slot liberado con !cambio.
    Devuelve (slot_key final, id del pisado o None)."""
    now_s = iso(now or now_dt())
    conn = connect(db_path)
    try:
        with write_tx(conn):
            run = conn.execute("SELECT status FROM wb_runs WHERE id=?", (run_id,)).fetchone()
            if run is None or run["status"] not in ACTIVE:
                raise SlotError("Este World Boss ya terminó.")
            running = run["status"] == "running"
            rows = [_signup(r) for r in conn.execute("SELECT * FROM wb_signups WHERE run_id=? AND left_at IS NULL", (run_id,))]
            if slot_key == "scout":
                slot_key = scout_key_free([s for s in rows if s.user_id != user_id]) or ""
                if not slot_key:
                    raise SlotError(f"Los {SCOUT_LIMIT} lugares de Scout están ocupados.")
            elif slot_key == "bg":
                slot_key = bg_key_next(conn, run_id)
            if running:
                vac = conn.execute("SELECT 1 FROM wb_vacancies WHERE run_id=? AND slot_key=?", (run_id, slot_key)).fetchone()
                if vac is None:
                    raise SlotError("La inscripción está cerrada: solo se puede entrar en un slot liberado con !cambio.")
            mine = next((s for s in rows if s.user_id == user_id), None)
            if has_scout and not (mine and mine.has_scout) and sum(1 for s in rows if s.has_scout and s.user_id != user_id) >= SCOUT_LIMIT:
                raise SlotError(f"Ya hay {SCOUT_LIMIT} anotados con scout (entran solo los primeros {SCOUT_LIMIT}).")
            if running and mine is not None:
                raise SlotError("Ya estás anotado en este World Boss.")
            occupant = next((s for s in rows if s.slot_key == slot_key), None)
            replaced = None
            if occupant is not None and occupant.user_id != user_id:
                if replace_user is None or occupant.user_id != replace_user:
                    raise SlotError("Ese slot ya está ocupado.")
                replaced = occupant.user_id
                if assigned_by is None:                                  # se pisó solo (no lo anotó un caller)
                    conn.execute("INSERT INTO wb_bumps(run_id, bumper_id, bumped_id, slot_key, at) VALUES (?,?,?,?,?)",
                                 (run_id, user_id, replaced, slot_key, now_s))
                if running:
                    conn.execute("UPDATE wb_signups SET left_at=?, left_reason='pisado' WHERE id=?", (now_s, occupant.id))
                else:
                    conn.execute("DELETE FROM wb_signups WHERE id=?", (occupant.id,))
            if mine is not None:                                        # cambio de slot antes de empezar
                conn.execute("DELETE FROM wb_signups WHERE id=?", (mine.id,))
            conn.execute("INSERT INTO wb_signups(run_id, slot_key, user_id, chosen_option, has_scout, is_smogg, assigned_by, joined_at) "
                         "VALUES (?,?,?,?,?,?,?,?)", (run_id, slot_key, user_id, chosen_option, int(has_scout), int(is_smogg), assigned_by, now_s))
            if running:
                conn.execute("DELETE FROM wb_vacancies WHERE run_id=? AND slot_key=?", (run_id, slot_key))
        return slot_key, replaced
    finally:
        conn.close()


def leave(db_path: str, run_id: int, user_id: int) -> Optional[str]:
    """Salir antes de empezar (se borra la fila). Devuelve el slot que tenía."""
    conn = connect(db_path)
    try:
        with write_tx(conn):
            r = conn.execute("SELECT w.id, w.slot_key FROM wb_signups w JOIN wb_runs r ON r.id=w.run_id "
                             "WHERE w.run_id=? AND w.user_id=? AND w.left_at IS NULL AND r.status='signup'", (run_id, user_id)).fetchone()
            if r is None:
                return None
            conn.execute("DELETE FROM wb_signups WHERE id=?", (r["id"],))
            return r["slot_key"]
    finally:
        conn.close()


def set_has_scout(db_path: str, run_id: int, user_id: int, value: bool) -> Optional[str]:
    """Cambia si la persona anotada tiene scout. Devuelve su slot (None si no está anotada).
    En un lugar de Scout no se puede pasar a «sin scout»."""
    conn = connect(db_path)
    try:
        with write_tx(conn):
            r = conn.execute("SELECT id, slot_key FROM wb_signups WHERE run_id=? AND user_id=? AND left_at IS NULL", (run_id, user_id)).fetchone()
            if r is None:
                return None
            if not value and str(r["slot_key"]).startswith("scout:"):
                raise SlotError("Estás en un lugar de Scout: para sacarte el scout primero cambiá de posición.")
            if value:
                n = conn.execute("SELECT COUNT(*) FROM wb_signups WHERE run_id=? AND left_at IS NULL AND has_scout=1 AND user_id<>?",
                                 (run_id, user_id)).fetchone()[0]
                if n >= SCOUT_LIMIT:
                    raise SlotError(f"Ya hay {SCOUT_LIMIT} anotados con scout (entran solo los primeros {SCOUT_LIMIT}).")
            conn.execute("UPDATE wb_signups SET has_scout=? WHERE id=?", (int(value), r["id"]))
            return r["slot_key"]
    finally:
        conn.close()


def has_bumped(db_path: str, run_id: int, user_id: int) -> bool:
    """True si la persona ya pisó a alguien en este /wb."""
    conn = connect(db_path)
    try:
        return conn.execute("SELECT 1 FROM wb_bumps WHERE run_id=? AND bumper_id=? LIMIT 1", (run_id, user_id)).fetchone() is not None
    finally:
        conn.close()


def comp_url(db_path: str, composition_id: Optional[int]) -> Optional[str]:
    """Link de la compo en la web (el que se importó con /compo importar), si lo hay."""
    if not composition_id:
        return None
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT url FROM compoweb_links WHERE composition_id=?", (int(composition_id),)).fetchone()
        return (r["url"] or None) if r else None
    except sqlite3.OperationalError:
        return None
    finally:
        conn.close()


def open_vacancy(db_path: str, run_id: int, slot_key: str, actor_id: int, now: Optional[datetime] = None) -> Optional[int]:
    """!cambio: libera un slot durante la actividad. Devuelve el id de quien lo ocupaba (o None si estaba vacío)."""
    now_s = iso(now or now_dt())
    conn = connect(db_path)
    try:
        with write_tx(conn):
            run = conn.execute("SELECT status FROM wb_runs WHERE id=?", (run_id,)).fetchone()
            if run is None or run["status"] != "running":
                raise SlotError("El !cambio solo se usa con el World Boss en curso.")
            occ = conn.execute("SELECT id, user_id FROM wb_signups WHERE run_id=? AND slot_key=? AND left_at IS NULL", (run_id, slot_key)).fetchone()
            if occ is not None:
                conn.execute("UPDATE wb_signups SET left_at=?, left_reason='cambio' WHERE id=?", (now_s, occ["id"]))
            conn.execute("INSERT OR IGNORE INTO wb_vacancies(run_id, slot_key, opened_by, opened_at) VALUES (?,?,?,?)",
                         (run_id, slot_key, actor_id, now_s))
            return int(occ["user_id"]) if occ else None
    finally:
        conn.close()


def remove_user(db_path: str, run_id: int, user_id: int, now: Optional[datetime] = None) -> Optional[str]:
    """Desanotar (Wb Caller): antes de empezar se borra; durante la actividad se cierra su tiempo y el slot queda libre para !cambio."""
    now_s = iso(now or now_dt())
    conn = connect(db_path)
    try:
        with write_tx(conn):
            run = conn.execute("SELECT status FROM wb_runs WHERE id=?", (run_id,)).fetchone()
            r = conn.execute("SELECT id, slot_key FROM wb_signups WHERE run_id=? AND user_id=? AND left_at IS NULL", (run_id, user_id)).fetchone()
            if run is None or r is None:
                return None
            if run["status"] == "running":
                conn.execute("UPDATE wb_signups SET left_at=?, left_reason='desanotado' WHERE id=?", (now_s, r["id"]))
            else:
                conn.execute("DELETE FROM wb_signups WHERE id=?", (r["id"],))
            return r["slot_key"]
    finally:
        conn.close()


def start_run(db_path: str, run_id: int, now: Optional[datetime] = None) -> bool:
    now_s = iso(now or now_dt())
    conn = connect(db_path)
    try:
        with write_tx(conn):
            n = conn.execute("UPDATE wb_runs SET status='running', started_at=? WHERE id=? AND status='signup'", (now_s, run_id)).rowcount
            if n:
                conn.execute("UPDATE wb_signups SET joined_at=? WHERE run_id=? AND left_at IS NULL", (now_s, run_id))
        return n > 0
    finally:
        conn.close()


def open_smogg(db_path: str, run_id: int) -> bool:
    """Saca la prioridad Smogg de un /wb en inscripción. False si no estaba en inscripción o ya estaba abierto."""
    conn = connect(db_path)
    try:
        with write_tx(conn):
            return conn.execute("UPDATE wb_runs SET smogg_open=1 WHERE id=? AND status='signup' AND smogg_open=0",
                                (run_id,)).rowcount > 0
    finally:
        conn.close()


def end_run(db_path: str, run_id: int, now: Optional[datetime] = None) -> bool:
    now_s = iso(now or now_dt())
    conn = connect(db_path)
    try:
        with write_tx(conn):
            n = conn.execute("UPDATE wb_runs SET status='closed', ended_at=? WHERE id=? AND status='running'", (now_s, run_id)).rowcount
            if n:
                conn.execute("UPDATE wb_signups SET left_at=?, left_reason='fin' WHERE run_id=? AND left_at IS NULL", (now_s, run_id))
                conn.execute("DELETE FROM wb_vacancies WHERE run_id=?", (run_id,))
        return n > 0
    finally:
        conn.close()


def cancel_run(db_path: str, run_id: int, now: Optional[datetime] = None) -> bool:
    conn = connect(db_path)
    try:
        with write_tx(conn):
            n = conn.execute("UPDATE wb_runs SET status='cancelled', ended_at=? WHERE id=? AND status IN ('signup','running')",
                             (iso(now or now_dt()), run_id)).rowcount
            if n:
                conn.execute("DELETE FROM wb_vacancies WHERE run_id=?", (run_id,))
        return n > 0
    finally:
        conn.close()


def smogg_count(signups: List[Signup]) -> int:
    return sum(1 for s in signups if s.is_smogg)


# ============================================================
# Stats (solo gente de Smogg; se muestran en el server main)
# ============================================================
@dataclass
class WBStats:
    user_id: int
    seconds: int = 0
    parties: int = 0
    basi_seconds: int = 0
    basi_count: int = 0


def _collect(db_path: str, user_id: Optional[int] = None) -> Dict[int, WBStats]:
    conn = connect(db_path)
    try:
        q = ("SELECT w.run_id, w.user_id, w.chosen_option, w.joined_at, w.left_at, r.started_at, r.ended_at "
             "FROM wb_signups w JOIN wb_runs r ON r.id=w.run_id WHERE r.status='closed' AND w.is_smogg=1")
        args: tuple = ()
        if user_id is not None:
            q += " AND w.user_id=?"
            args = (user_id,)
        rows = list(conn.execute(q, args))
    except sqlite3.OperationalError:
        rows = []
    finally:
        conn.close()
    out: Dict[int, WBStats] = {}
    runs: Dict[int, set] = {}
    basi_runs: Dict[int, set] = {}
    for r in rows:
        start, end = parse(r["started_at"]), parse(r["ended_at"])
        if start is None or end is None:
            continue
        a = max(parse(r["joined_at"]) or start, start)
        b = min(parse(r["left_at"]) or end, end)
        secs = int((b - a).total_seconds())
        if secs <= 0:
            continue
        uid = int(r["user_id"])
        st = out.setdefault(uid, WBStats(uid))
        st.seconds += secs
        runs.setdefault(uid, set()).add(int(r["run_id"]))
        if (r["chosen_option"] or "") == "basilisk":
            st.basi_seconds += secs
            basi_runs.setdefault(uid, set()).add(int(r["run_id"]))
    for uid, st in out.items():
        st.parties = len(runs.get(uid, ()))
        st.basi_count = len(basi_runs.get(uid, ()))
    return out


def user_stats(db_path: str, user_id: int) -> WBStats:
    return _collect(db_path, user_id).get(user_id, WBStats(user_id))


def top_wb(db_path: str) -> List[WBStats]:
    return sorted((s for s in _collect(db_path).values() if s.seconds > 0), key=lambda s: (-s.seconds, -s.parties))


def top_basilisk(db_path: str) -> List[WBStats]:
    return sorted((s for s in _collect(db_path).values() if s.basi_seconds > 0), key=lambda s: (-s.basi_seconds, -s.basi_count))


def fmt_hours(seconds: int) -> str:
    h, m = divmod(max(0, int(seconds)) // 60, 60)
    return f"{h}h {m:02d}m" if h else f"{m}m"
