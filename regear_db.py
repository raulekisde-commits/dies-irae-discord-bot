"""Datos del regear de CTA (SQLite): un panel por CTA cerrada, los pedidos y la copia de la lista de aprobados de la web.

La lista de aprobados (builds, parties, slots y bombs con su monto en Wuju Coins) vive en Supabase (tabla regear_rules, migración v46 de
la web) y se cambia desde la web o con /regear. Acá se guarda la última copia, para que el panel ande aunque la web no responda."""
import json
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

import economy_db as eco
from dbutil import connect, utcnow_iso, write_tx

SCHEMA = """
CREATE TABLE IF NOT EXISTS regear_config (
    guild_id INTEGER PRIMARY KEY,
    panel_channel_id INTEGER NOT NULL,
    panel_message_id INTEGER,
    review_channel_id INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS regear_cache (
    guild_id INTEGER PRIMARY KEY,
    json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS regear_ctas (
    cta_id INTEGER PRIMARY KEY,
    guild_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL,
    data_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS regear_panels (
    cta_id INTEGER PRIMARY KEY,
    guild_id INTEGER NOT NULL,
    channel_id INTEGER NOT NULL,
    message_id INTEGER NOT NULL,
    expires_at TEXT NOT NULL,
    closed INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS regear_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id INTEGER NOT NULL,
    cta_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    cta_title TEXT NOT NULL,
    label TEXT NOT NULL,
    amount INTEGER NOT NULL CHECK (amount > 0),
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
    photo TEXT NOT NULL,
    build_image INTEGER NOT NULL DEFAULT 0,
    channel_id INTEGER,
    message_id INTEGER,
    created_at TEXT NOT NULL,
    decided_by INTEGER,
    decided_at TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS regear_one_per_cta ON regear_requests(cta_id, user_id) WHERE status <> 'rejected';
CREATE INDEX IF NOT EXISTS regear_by_message ON regear_requests(message_id);
"""
SMOGG_BUILD_RE = re.compile(r"^smogg-(.+)-v\d+$")
STALE_MINUTES = 5                          # un pedido que no llegó a publicarse (bot reiniciado en el medio) deja de bloquear


def init_schema(db_path: str) -> None:
    conn = connect(db_path)
    try:
        conn.executescript(SCHEMA)
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(regear_requests)")}
        if "reject_reason" not in cols:
            conn.execute("ALTER TABLE regear_requests ADD COLUMN reject_reason TEXT")
        if "list_amount" not in cols:
            conn.execute("ALTER TABLE regear_requests ADD COLUMN list_amount INTEGER")     # monto de la lista, si el Staff pagó otro
    finally:
        conn.close()


def _one(db_path: str, sql: str, args=()) -> Optional[dict]:
    conn = connect(db_path)
    try:
        r = conn.execute(sql, args).fetchone()
        return dict(r) if r else None
    finally:
        conn.close()


def _write(db_path: str, sql: str, args=()) -> int:
    conn = connect(db_path)
    try:
        with write_tx(conn):
            return conn.execute(sql, args).rowcount
    finally:
        conn.close()


# ---------------------------------------------------------------- panel y copia de la web
def get_config(db_path: str, guild_id: int) -> Optional[dict]:
    return _one(db_path, "SELECT * FROM regear_config WHERE guild_id=?", (guild_id,))


def set_config(db_path: str, guild_id: int, channel_id: int, review_id: int) -> None:
    _write(db_path, "INSERT INTO regear_config(guild_id, panel_channel_id, review_channel_id) VALUES (?,?,?) "
                    "ON CONFLICT(guild_id) DO UPDATE SET panel_channel_id=excluded.panel_channel_id, "
                    "review_channel_id=excluded.review_channel_id", (guild_id, channel_id, review_id))


def forget_fixed_panel(db_path: str, guild_id: int) -> None:
    """El panel fijo de antes (regear_config.panel_message_id) ya se borró del canal."""
    _write(db_path, "UPDATE regear_config SET panel_message_id=NULL WHERE guild_id=?", (guild_id,))


def get_cache(db_path: str, guild_id: int) -> dict:
    r = _one(db_path, "SELECT json FROM regear_cache WHERE guild_id=?", (guild_id,))
    return json.loads(r["json"]) if r else {"rules": [], "builds": [], "comps": []}


def set_cache(db_path: str, guild_id: int, data: dict) -> bool:
    """Guarda lo que mandó la web. True si cambió algo."""
    clean = {k: list(data.get(k) or []) for k in ("rules", "builds", "comps", "bomb_builds")}
    if clean == get_cache(db_path, guild_id):
        return False
    _write(db_path, "INSERT INTO regear_cache(guild_id, json, updated_at) VALUES (?,?,?) ON CONFLICT(guild_id) DO UPDATE SET "
                    "json=excluded.json, updated_at=excluded.updated_at", (guild_id, json.dumps(clean), utcnow_iso()))
    return True


# ---------------------------------------------------------------- CTA de cada panel
def cta_slots(snapshot: dict, parsed: Optional[dict]) -> Dict[str, dict]:
    """{"party:pos": {name, pid, id, builds: [{id, name}]}}: los puestos de la CTA con los ids y las builds que tiene la compo de la web."""
    parties = (parsed or {}).get("parties") or []
    names = (parsed or {}).get("builds") or {}
    out = {}
    for s in snapshot.get("slots") or []:
        pn, pos = int(s["party_no"]), int(s["position_no"])
        p = parties[pn - 1] if 0 < pn <= len(parties) else {}
        at = lambda key: (p.get(key) or [])[pos - 1] if 0 < pos <= len(p.get(key) or []) else None
        out[f"{pn}:{pos}"] = {"name": s.get("role_name") or "", "pid": p.get("pid"), "id": at("ids"),
                              "builds": [{"id": b, "name": (names.get(b) or {}).get("name") or "Build"} for b in at("slots") or []]}
    return out


def finished_run(db_path: str, guild_id: int, run_id: Optional[int] = None) -> Optional[dict]:
    """La /cta cerrada `run_id`, o la última si no se indica (las canceladas y los /content no cuentan)."""
    return _one(db_path, "SELECT * FROM cta_runs WHERE guild_id=? AND final_state='finished' AND COALESCE(kind,'cta')='cta' "
                         "AND (? IS NULL OR id=?) ORDER BY final_at DESC, id DESC LIMIT 1", (guild_id, run_id, run_id))


def save_cta(db_path: str, run: dict, title: str, token: Optional[str], slots: Dict[str, dict]) -> None:
    _write(db_path, "INSERT INTO regear_ctas(cta_id, guild_id, title, created_at, data_json) VALUES (?,?,?,?,?) "
                    "ON CONFLICT(cta_id) DO UPDATE SET title=excluded.title, data_json=excluded.data_json",
           (int(run["id"]), int(run["guild_id"]), title, run["created_at"], json.dumps({"token": token, "slots": slots})))


def get_cta(db_path: str, cta_id: int) -> Optional[dict]:
    r = _one(db_path, "SELECT * FROM regear_ctas WHERE cta_id=?", (cta_id,))
    if r:
        r.update(json.loads(r.pop("data_json")))
    return r


# ---------------------------------------------------------------- paneles (uno por CTA, con vencimiento)
def add_panel(db_path: str, guild_id: int, cta_id: int, channel_id: int, message_id: int, expires_at: datetime) -> None:
    _write(db_path, "INSERT INTO regear_panels(cta_id, guild_id, channel_id, message_id, expires_at) VALUES (?,?,?,?,?)",
           (cta_id, guild_id, channel_id, message_id, expires_at.isoformat()))


def panel_of(db_path: str, cta_id: int) -> Optional[dict]:
    return _one(db_path, "SELECT * FROM regear_panels WHERE cta_id=?", (cta_id,))


def panel_by_message(db_path: str, message_id: int) -> Optional[dict]:
    return _one(db_path, "SELECT * FROM regear_panels WHERE message_id=?", (message_id,))


def open_panels(db_path: str, guild_id: int) -> List[dict]:
    """Paneles que siguen en el canal, vencidos o no."""
    conn = connect(db_path)
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM regear_panels WHERE guild_id=? AND closed=0 ORDER BY cta_id", (guild_id,))]
    finally:
        conn.close()


def close_panel(db_path: str, cta_id: int) -> None:
    _write(db_path, "UPDATE regear_panels SET closed=1 WHERE cta_id=?", (cta_id,))


def panel_active(panel: Optional[dict], grace: timedelta = timedelta(0)) -> bool:
    return bool(panel) and datetime.now(timezone.utc) < datetime.fromisoformat(panel["expires_at"]) + grace


def signup(db_path: str, cta_id: int, user_id: int) -> Optional[dict]:
    """Dónde se anotó: {"slot": "1:3", "option": build elegida o None} · {"bomb": id elegido o None} · None si no se anotó."""
    pos = _one(db_path, "SELECT p.slot_key, s.chosen_option FROM cta_positions p LEFT JOIN cta_signups s ON s.cta_id=p.cta_id AND s.user_id=p.user_id "
                        "AND s.slot_key=p.slot_key WHERE p.cta_id=? AND p.user_id=?", (cta_id, user_id))
    if pos and re.fullmatch(r"\d+:\d+", str(pos["slot_key"])):
        return {"slot": pos["slot_key"], "option": pos["chosen_option"]}
    b = _one(db_path, "SELECT bomb_id FROM cta_bombs WHERE cta_id=? AND user_id=?", (cta_id, user_id))
    return {"bomb": b["bomb_id"]} if b else None


# ---------------------------------------------------------------- qué está aprobado
def rule_map(data: dict) -> Dict[Tuple[str, str], int]:
    return {(r["kind"], str(r["ref"])): int(r["amount"]) for r in data.get("rules") or []}


def web_build_id(bot_build_id: str) -> Optional[str]:
    m = SMOGG_BUILD_RE.match(str(bot_build_id or ""))
    return m.group(1) if m else None


def resolve_slot(data: dict, cta: dict, slot_key: str, option: Optional[str] = None) -> Optional[dict]:
    """Regear del puesto: {amount, rule, build} o None. Manda lo más específico: slot → party → build (igual que regear.js de la web).
    `option` = build que eligió quien se anotó: si el puesto tiene varias, solo cuenta esa. `build` = la que hay que mostrar (o None)."""
    slot = (cta.get("slots") or {}).get(slot_key)
    if slot is None:
        return None
    rules = rule_map(data)
    pn, pos = (int(x) for x in slot_key.split(":"))
    pid, sid = slot.get("pid"), slot.get("id")
    if not (pid and sid):                                     # compo compartida antes de la v46: los ids salen de la lista de la web, por lugar
        comp = next((c for c in data.get("comps") or [] if c.get("token") and c["token"] == cta.get("token")), None)
        party = comp["parties"][pn - 1] if comp and pn <= len(comp["parties"]) else {}
        ids = party.get("slots") or []
        pid, sid = pid or party.get("id"), sid or (ids[pos - 1] if pos <= len(ids) else None)
    builds = slot.get("builds") or []
    if option:
        builds = [b for b in builds if b["name"].casefold() == option.casefold()] or builds
    first = builds[0] if builds else None
    for kind, ref in (("slot", sid), ("party", pid)):
        if ref and (kind, ref) in rules:
            return {"amount": rules[(kind, ref)], "rule": kind, "build": first}
    for b in builds:
        amount = rules.get(("build", web_build_id(b["id"]) or ""))
        if amount:
            return {"amount": amount, "rule": "build", "build": b}
    return None


def approved_slots(data: dict, cta: dict) -> List[dict]:
    """Puestos de la CTA con regear, agrupados por party, nombre y monto: [{party, name, amount, positions}]."""
    out: Dict[tuple, dict] = {}
    for key in sorted(cta.get("slots") or {}, key=lambda k: tuple(int(x) for x in k.split(":"))):
        r = resolve_slot(data, cta, key)
        if r is None:
            continue
        pn, pos = (int(x) for x in key.split(":"))
        name = r["build"]["name"] if r["rule"] == "build" else cta["slots"][key]["name"]
        out.setdefault((pn, name, r["amount"]), {"party": pn, "name": name, "amount": r["amount"], "positions": []})["positions"].append(pos)
    return list(out.values())


# ---------------------------------------------------------------- pedidos
def active_request(db_path: str, cta_id: int, user_id: int) -> Optional[dict]:
    limit = (datetime.now(timezone.utc) - timedelta(minutes=STALE_MINUTES)).isoformat()
    return _one(db_path, "SELECT * FROM regear_requests WHERE cta_id=? AND user_id=? AND status<>'rejected' AND (message_id IS NOT NULL OR created_at>?)",
                (cta_id, user_id, limit))


def create_request(db_path: str, *, guild_id: int, cta: dict, user_id: int, label: str, amount: int, photo: str, build_image: bool) -> Optional[int]:
    """Reserva el pedido (uno por persona y CTA; uno rechazado se puede repetir). None si ya tenía uno."""
    limit = (datetime.now(timezone.utc) - timedelta(minutes=STALE_MINUTES)).isoformat()
    conn = connect(db_path)
    try:
        with write_tx(conn):
            conn.execute("DELETE FROM regear_requests WHERE cta_id=? AND user_id=? AND status='pending' AND message_id IS NULL AND created_at<=?",
                         (cta["cta_id"], user_id, limit))
            return int(conn.execute("INSERT INTO regear_requests(guild_id, cta_id, user_id, cta_title, label, amount, photo, build_image, created_at) "
                                    "VALUES (?,?,?,?,?,?,?,?,?)", (guild_id, cta["cta_id"], user_id, cta["title"], label, int(amount), photo,
                                                                 int(build_image), utcnow_iso())).lastrowid)
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()


def set_message(db_path: str, request_id: int, channel_id: int, message_id: int) -> None:
    _write(db_path, "UPDATE regear_requests SET channel_id=?, message_id=? WHERE id=?", (channel_id, message_id, request_id))


def drop_request(db_path: str, request_id: int) -> None:
    """No se pudo publicar el pedido: se libera para que la persona pruebe de nuevo."""
    _write(db_path, "DELETE FROM regear_requests WHERE id=? AND status='pending' AND message_id IS NULL", (request_id,))


def by_message(db_path: str, message_id: int) -> Optional[dict]:
    return _one(db_path, "SELECT * FROM regear_requests WHERE message_id=?", (message_id,))


def totals(db_path: str) -> Dict[int, Tuple[int, int]]:
    """{discord_id: (regears aprobados, Wuju Coins pagadas)}."""
    conn = connect(db_path)
    try:
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='regear_requests'").fetchone() is None:
            return {}
        return {int(r["user_id"]): (int(r["n"]), int(r["t"])) for r in conn.execute(
            "SELECT user_id, COUNT(*) AS n, SUM(amount) AS t FROM regear_requests WHERE status='approved' GROUP BY user_id")}
    finally:
        conn.close()


def decide(db_path: str, request_id: int, approve: bool, actor_id: int, amount: Optional[int] = None,
           reason: Optional[str] = None) -> Tuple[bool, dict]:
    """Aprueba (y paga, en la misma transacción) o rechaza. `amount` = monto que eligió el Staff; None = el del pedido. `reason` = por qué se rechaza. (True, pedido) si se aplicó; (False, pedido) si ya estaba resuelto."""
    conn = connect(db_path)
    try:
        with write_tx(conn):
            n = conn.execute("UPDATE regear_requests SET status=?, decided_by=?, decided_at=? WHERE id=? AND status='pending'",
                             ("approved" if approve else "rejected", actor_id, utcnow_iso(), request_id)).rowcount
            if n and approve and amount is not None:
                conn.execute("UPDATE regear_requests SET list_amount=amount, amount=? WHERE id=? AND amount<>?", (int(amount), request_id, int(amount)))
            if n and not approve:
                conn.execute("UPDATE regear_requests SET reject_reason=? WHERE id=?", (reason, request_id))
            r = dict(conn.execute("SELECT * FROM regear_requests WHERE id=?", (request_id,)).fetchone())
            if n and approve:
                tx_reason, related = f"Regear — {r['cta_title']}"[:200], f"regear:{r['id']}"
                op = eco.tx_new_operation(conn, kind="add", actor_id=actor_id, request_key=related, total_amount=r["amount"],
                                          target_count=1, reason=tx_reason, related_id=related)
                eco.tx_move(conn, op_id=op, user_id=r["user_id"], delta=r["amount"], mov_type="regear", reason=tx_reason,
                            actor_id=actor_id, related_id=related)
            return bool(n), r
    finally:
        conn.close()
