"""Stats de jugadores en la web de Smogg (Supabase).

El bot sigue siendo la fuente (SQLite). Cada tanto arma una foto por cuenta de Discord (main + alters + nombres anteriores) y la manda
en UN pedido a la función bot_stats_sync de Supabase (migración v26 de la web), con la misma clave del bot que las specs y las CTA
(SMOGG_SPECS_KEY o /clave-specs). La web solo lee. No se mandan apuestas, economía, Wujupon, coaching, daño ni asistencias de kill.

También guarda, al terminar cada CTA, el total looteado / dropeado por personaje que sale del log de loot del recolector
(tabla st_loot). El log en sí no se guarda."""
import csv
import hashlib
import io
import json
from datetime import datetime, timezone
from typing import Dict, Iterable, List, Optional

from dbutil import connect, write_tx, utcnow_iso

SCHEMA = """
CREATE TABLE IF NOT EXISTS st_loot (               -- total por personaje y CTA, sacado del log de loot del recolector (el log no se guarda)
    cta_id    INTEGER NOT NULL,
    name_norm TEXT NOT NULL,
    looted    INTEGER NOT NULL DEFAULT 0,          -- cantidad de ítems que looteó
    dropped   INTEGER NOT NULL DEFAULT 0,          -- cantidad de ítems que le lootearon (al morir)
    saved_at  TEXT NOT NULL,
    PRIMARY KEY (cta_id, name_norm)
);
CREATE INDEX IF NOT EXISTS idx_st_loot_name ON st_loot(name_norm);
"""

TOP_WEAPONS = 5


def norm(name: str) -> str:
    return " ".join(str(name or "").split()).casefold()


def init_schema(db_path: str) -> None:
    conn = connect(db_path)
    try:
        conn.executescript(SCHEMA)
    finally:
        conn.close()


# ---------- loot del recolector ----------
def parse_loot(txt: str) -> Dict[str, List[int]]:
    """{nombre normalizado: [looteado, dropeado]} del log mezclado (separado por ';', con encabezado)."""
    out: Dict[str, List[int]] = {}
    reader = csv.DictReader(io.StringIO(txt or ""), delimiter=";")
    for row in reader:
        try:
            qty = int(float(row.get("quantity") or 0))
        except (TypeError, ValueError):
            continue
        if qty <= 0:
            continue
        by, frm = norm(row.get("looted_by__name")), norm(row.get("looted_from__name"))
        if by:
            out.setdefault(by, [0, 0])[0] += qty
        if frm:
            out.setdefault(frm, [0, 0])[1] += qty
    return out


def save_loot(db_path: str, cta_id: int, txt: str) -> int:
    """Reemplaza los totales de esa CTA. Devuelve cuántos personajes quedaron."""
    init_schema(db_path)
    totals = parse_loot(txt)
    now = utcnow_iso()
    conn = connect(db_path)
    try:
        with write_tx(conn):
            conn.execute("DELETE FROM st_loot WHERE cta_id=?", (int(cta_id),))
            conn.executemany("INSERT INTO st_loot(cta_id, name_norm, looted, dropped, saved_at) VALUES (?,?,?,?,?)",
                             [(int(cta_id), n, v[0], v[1], now) for n, v in totals.items()])
    finally:
        conn.close()
    return len(totals)


def _loot_of(conn, names: List[str]) -> dict:
    if not names:
        return {"looted": 0, "dropped": 0, "ctas": 0}
    q = ",".join("?" * len(names))
    r = conn.execute(f"SELECT COALESCE(SUM(looted),0) AS l, COALESCE(SUM(dropped),0) AS d, COUNT(DISTINCT cta_id) AS n "
                     f"FROM st_loot WHERE name_norm IN ({q})", names).fetchone()
    return {"looted": int(r["l"]), "dropped": int(r["d"]), "ctas": int(r["n"])}


def _weapons_of(conn, names: List[str]) -> List[list]:
    if not names:
        return []
    q = ",".join("?" * len(names))
    try:
        rows = conn.execute(f"SELECT weapon, COUNT(DISTINCT battle_id) AS n FROM kb_weapons WHERE name_norm IN ({q}) "
                            f"GROUP BY weapon ORDER BY n DESC, weapon LIMIT {TOP_WEAPONS}", names).fetchall()
    except Exception:
        return []
    return [[r["weapon"], int(r["n"])] for r in rows]


def _iso(text) -> Optional[str]:
    if not text:
        return None
    try:
        d = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc).isoformat()


# ---------- la foto completa ----------
def collect(db_path: str, guild_id: int, members: Dict[int, dict], now: Optional[datetime] = None) -> dict:
    """Arma el pedido para bot_stats_sync. `members`: {discord_id: {"name", "guild", "role_ids"}} de la gente que está hoy en el
    servidor (lo arma el cog desde Discord). Solo entran los que tienen personaje registrado."""
    import actividad_db as adb
    import alters_db
    import bombs_db
    import bounders_db as bnd
    import cores_db as odb
    import ctautil as cu
    import foco_db as fdb
    import guildcheck_db as gdb
    import killboard_db as kb
    import mainrole_db as mdb
    import registration_db as rdb

    now = now or datetime.now(timezone.utc)
    init_schema(db_path)
    regs: Dict[int, list] = {}
    for r in rdb.all_registrations(db_path):
        if r.discord_id in members:
            regs.setdefault(r.discord_id, []).append(r)
    uids = list(regs)
    alters: Dict[int, List[str]] = {}
    for a in alters_db.all_alters(db_path):
        if int(a["user_id"]) in regs:
            alters.setdefault(int(a["user_id"]), []).append(a["alter_name"])
    mains = mdb.all_mains(db_path)
    bombs: Dict[int, List[str]] = {}
    for b in bombs_db.list_bombs(db_path, guild_id):
        for m in bombs_db.members(db_path, int(b["id"])):
            bombs.setdefault(int(m["user_id"]), []).append(b["name"])
    total = adb.build(db_path, guild_id, uids, None, now, now=now) if uids else {}
    ws, _we = gdb.week_bounds(0, now)
    week = adb.build(db_path, guild_id, uids, ws, now, now=now) if uids else {}
    season0 = rdb.season_start()

    players: List[dict] = []
    conn = connect(db_path)
    try:
        for uid in uids:
            info = members[uid]
            chars = [r.char_name for r in regs[uid]]
            names = [kb.norm(n) for n in chars]
            for n in rdb.old_names(db_path, uid) + alters.get(uid, []):
                if kb.norm(n) not in names:
                    names.append(kb.norm(n))
            s = kb.player_stats(db_path, names)
            f, fw = total.get(uid), week.get(uid)
            fama = (f.fama if f else {}) or {}
            main_id = mains.get(uid)
            roles = [cu.PLAYED_ROLES[rid] for rid in info.get("role_ids", ()) if rid in cu.PLAYED_ROLES and rid != main_id]
            played = kb.role_counts(db_path, uid, names)
            played_total = sum(played.values()) or 1
            roles_played = sorted(([cu.PLAYED_ROLES.get(k, str(k)) if isinstance(k, int) else str(k), n] for k, n in played.items()),
                                  key=lambda x: (-x[1], x[0]))[:5]
            foco_total, foco_n = fdb.user_total(db_path, uid)
            orbs = odb.user_stats(db_path, uid)
            w = bnd.user_stats(db_path, uid)
            tenure, season = rdb.guild_seconds(db_path, uid), rdb.guild_seconds(db_path, uid, season0)
            loot = _loot_of(conn, names)
            players.append({
                "discord_id": str(uid), "name": (info.get("name") or chars[0])[:60], "chars": chars,
                "alters": alters.get(uid, []), "guild": info.get("guild") or (f.guild if f else None),
                "main_role": cu.PLAYED_ROLES.get(main_id) if main_id else None, "roles": roles, "bombs": bombs.get(uid, []),
                "kills": s["kills"], "deaths": s["deaths"], "battles": s["attendance"], "first5": s["first5"],
                "avg_ip": round(s["avg_ip"] or 0), "max_ip": round(s["max_ip"] or 0), "min_ip": round(s["min_ip"] or 0),
                "skips": kb.skip_count(db_path, names),
                "cta_total": f.cta_total if f else 0, "cta_week": fw.cta_total if fw else 0,
                "content_total": f.content if f else 0, "content_week": fw.content if fw else 0,
                "fame_pve": fama.get("pve"), "fame_pvp": fama.get("pvp"),
                "fame_craft": fama.get("crafting"), "fame_gather": fama.get("gathering"),
                "foco_total": int(foco_total or 0), "foco_n": int(foco_n or 0),
                "loot_qty": loot["looted"], "drop_qty": loot["dropped"], "loot_ctas": loot["ctas"],
                "detail": {
                    "weapons": _weapons_of(conn, names),
                    "roles_played": [[n, c, round(100.0 * c / played_total)] for n, c in roles_played],
                    "orbs": {k: [orbs[k][r] for r in odb.RARITIES] for k in odb.KINDS},
                    "wb": {"hours": round(w.seconds / 3600, 1), "parties": w.parties,
                           "basi_hours": round(w.basi_seconds / 3600, 1), "basi_count": w.basi_count},
                    "guild_time": {g: [tenure.get(g, 0) // 3600, season.get(g, 0) // 3600] for g in set(tenure) | set(season)},
                    "fame_since": f.fama_desde.isoformat() if f and f.fama_desde else None,
                    "season": rdb.SEASON_NUMBER, "joined": f.ingreso.isoformat() if f and f.ingreso else None,
                },
            })
        warnings = [{"id": int(r["id"]), "discord_id": str(r["user_id"]), "reason": (r["reason"] or "")[:300],
                     "issued_by": str(r["issued_by"]), "created_at": _iso(r["created_at"])}
                    for r in conn.execute("SELECT id, user_id, reason, issued_by, created_at FROM warnings WHERE guild_id=?", (guild_id,))
                    if int(r["user_id"]) in regs] if _has(conn, "warnings") else []
        ausencias = [{"id": int(r["id"]), "discord_id": str(r["user_id"]), "texto": (r["texto"] or "")[:300], "dias": int(r["dias"]),
                      "created_at": _iso(r["created_at"]), "hasta": _iso(r["hasta"])}
                     for r in conn.execute("SELECT id, user_id, texto, dias, created_at, hasta FROM ausencias WHERE guild_id=?", (guild_id,))
                     if int(r["user_id"]) in regs] if _has(conn, "ausencias") else []
    finally:
        conn.close()
    return {"players": players, "warnings": warnings, "ausencias": ausencias}


def _has(conn, table: str) -> bool:
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone() is not None


def payload_hash(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def push(payload: dict, key: str):
    """1 pedido a Supabase (RPC bot_stats_sync). Lanza compoweb.WebError si falla."""
    import compoweb
    if not key:
        raise compoweb.WebError("Falta la clave del bot para la web de Smogg (/clave-specs o SMOGG_SPECS_KEY).")
    return compoweb._smogg_post("bot_stats_sync", {"p_key": key, "p_players": payload["players"],
                                                   "p_warnings": payload["warnings"], "p_ausencias": payload["ausencias"]},
                                timeout=60)
