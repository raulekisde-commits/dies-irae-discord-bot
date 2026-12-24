"""Stats de jugadores en la web de Smogg (Supabase).

El bot sigue siendo la fuente (SQLite). Cada tanto arma una foto por cuenta de Discord (main + alters + nombres anteriores) y la manda
en UN pedido a la función bot_stats_sync de Supabase (migración v26 de la web), con la misma clave del bot que las specs y las CTA
(SMOGG_SPECS_KEY o /clave-specs). La web solo lee. No se mandan apuestas, economía, Wujupon, coaching ni daño.
También manda winrate (por jugador, por party 1–4 y por bomb) y las stats de cada bomb (migración v28).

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
    import cores_db as odb
    import cta_topos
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
    bomb_list = bombs_db.list_bombs(db_path, guild_id)
    bomb_ids: Dict[int, List[int]] = {}
    for b in bomb_list:
        for m in bombs_db.members(db_path, int(b["id"])):
            bombs.setdefault(int(m["user_id"]), []).append(b["name"])
            bomb_ids.setdefault(int(m["user_id"]), []).append(int(b["id"]))
    total = adb.build(db_path, guild_id, uids, None, now, now=now) if uids else {}
    ws, _we = gdb.week_bounds(0, now)
    week = adb.build(db_path, guild_id, uids, ws, now, now=now) if uids else {}
    season0 = rdb.season_start()
    bomb_people = cta_topos.bomb_people(db_path, guild_id, [u for u, i in members.items() if cu.BOMB_ROLE_ID in i.get("role_ids", ())])
    topos = cta_topos.rates(db_path, guild_id, bomb_people)

    names_of: Dict[int, List[str]] = {}
    for uid in uids:
        names = [kb.norm(r.char_name) for r in regs[uid]]
        for n in rdb.old_names(db_path, uid) + alters.get(uid, []):
            if kb.norm(n) not in names:
                names.append(kb.norm(n))
        names_of[uid] = names

    players: List[dict] = []
    conn = connect(db_path)
    try:
        fights = _fights(conn, names_of)
        parties = _parties(conn, uids)
        role_ctas = _role_ctas(conn, uids)
        for uid in uids:
            info = members[uid]
            chars = [r.char_name for r in regs[uid]]
            names = names_of[uid]
            wins, n_fights = _winrate(fights.get(uid, {}).values())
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
                "fights": n_fights, "wins": wins,
                "detail": {
                    "parties": _party_detail(parties.get(uid, {}), fights.get(uid, {})),
                    "weapons": _weapons_of(conn, names),
                    "roles_played": [[n, c, round(100.0 * c / played_total), *_role_wr(role_ctas.get(uid, {}), n, fights.get(uid, {}))]
                                     for n, c in roles_played],
                    "orbs": {k: [orbs[k][r] for r in odb.RARITIES] for k in odb.KINDS},
                    "guild_time": {g: [tenure.get(g, 0) // 3600, season.get(g, 0) // 3600] for g in set(tenure) | set(season)},
                    "fame_since": f.fama_desde.isoformat() if f and f.fama_desde else None,
                    "season": rdb.SEASON_NUMBER, "joined": f.ingreso.isoformat() if f and f.ingreso else None,
                    "topo": topos.get(uid),          # [CTA en voz sin anotarse, CTA en voz, última]; None = nunca en voz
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
        bomb_stats = _bombs(conn, bomb_list, bomb_ids, fights, {uid: members[uid].get("name") or regs[uid][0].char_name for uid in uids},
                            {uid: info.get("name") for uid, info in members.items() if info.get("name")})
    finally:
        conn.close()
    return {"players": players, "warnings": warnings, "ausencias": ausencias, "bombs": bomb_stats}


# ---------- winrate, parties y bombs ----------
# Pelea ganada = la alianza de Smogg terminó la batalla con más kills que muertes (kb_battles.ally_kills / ally_deaths).
MAX_PARTY = 4
TOP_BOMB = 5
MIN_FIGHTS_KDA = 3                                       # peleas mínimas para entrar al top de KDA de una bomb


def _fights(conn, names_of: Dict[int, List[str]]) -> Dict[int, Dict[str, dict]]:
    """{discord_id: {battle_id: {cta_id, won, kills, deaths, assists, first5}}} de las batallas con resultado donde aparece."""
    if not _has(conn, "kb_battles"):
        return {}
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(kb_battles)")}
    if "ally_kills" not in cols:
        return {}
    owner = {n: uid for uid, ns in names_of.items() for n in ns}
    out: Dict[int, Dict[str, dict]] = {}
    for r in conn.execute("SELECT p.battle_id, p.name_norm, p.kills, p.deaths, p.assists, p.first5, b.cta_id, b.ally_kills, b.ally_deaths "
                          "FROM kb_players p JOIN kb_battles b ON b.battle_id = p.battle_id WHERE b.ally_kills IS NOT NULL"):
        uid = owner.get(r["name_norm"])
        if uid is None:
            continue
        f = out.setdefault(uid, {}).setdefault(r["battle_id"], {"cta_id": r["cta_id"], "won": int(r["ally_kills"]) > int(r["ally_deaths"]),
                                                               "kills": 0, "deaths": 0, "assists": 0, "first5": 0})
        f["kills"] += int(r["kills"] or 0)
        f["deaths"] += int(r["deaths"] or 0)
        f["assists"] += int(r["assists"] or 0)
        f["first5"] += int(r["first5"] or 0)
    return out


def _winrate(fights: Iterable[dict]) -> tuple:
    fs = list(fights)
    return sum(1 for f in fs if f["won"]), len(fs)


def _parties(conn, uids: List[int]) -> Dict[int, Dict[int, int]]:
    """{discord_id: {cta_id: party}} de las posiciones de la compo (no Bomb ni CL)."""
    if not uids or not _has(conn, "cta_positions"):
        return {}
    want, out = set(uids), {}
    for r in conn.execute("SELECT cta_id, user_id, slot_key FROM cta_positions WHERE slot_key LIKE '%:%'"):
        if int(r["user_id"]) not in want:
            continue
        try:
            party = int(str(r["slot_key"]).split(":", 1)[0])
        except ValueError:
            continue
        out.setdefault(int(r["user_id"]), {})[int(r["cta_id"])] = party
    return out


def _role_ctas(conn, uids: List[int]) -> Dict[int, Dict[int, str]]:
    """{discord_id: {cta_id: nombre del rol con que se anotó}} (mismo criterio que killboard_db.role_counts)."""
    import ctautil as cu
    if not uids or not _has(conn, "cta_positions"):
        return {}
    want, out = set(uids), {}
    for r in conn.execute("SELECT cta_id, user_id, role_id, role_name FROM cta_positions"):
        if int(r["user_id"]) not in want:
            continue
        name = cu.PLAYED_ROLES.get(int(r["role_id"]), str(r["role_id"])) if r["role_id"] is not None else (r["role_name"] or "").strip()
        if name:
            out.setdefault(int(r["user_id"]), {})[int(r["cta_id"])] = name
    return out


def _role_wr(by_cta: Dict[int, str], role: str, fights: Dict[str, dict]) -> List[int]:
    """[ganadas, peleas] de las CTA en que se anotó con ese rol."""
    ctas = {c for c, n in by_cta.items() if n == role}
    return list(_winrate(f for f in fights.values() if f["cta_id"] in ctas))


def player_winrate(db_path: str, discord_id: int, names: List[str]) -> dict:
    """Para /stats jugador: {"wins", "fights", "parties": [[party, veces, %, ganadas, peleas]], "roles": [[rol, ganadas, peleas]],
    "bomb": [ganadas, peleas]} con las mismas reglas que la web."""
    uid = int(discord_id)
    conn = connect(db_path)
    try:
        fights = _fights(conn, {uid: list(names)}).get(uid, {})
        parties = _party_detail(_parties(conn, [uid]).get(uid, {}), fights)
        by_role = _role_ctas(conn, [uid]).get(uid, {})
        roles = sorted(([r, *_role_wr(by_role, r, fights)] for r in set(by_role.values())), key=lambda x: (-x[2], x[0]))
        bomb_ctas = {int(r["cta_id"]) for r in conn.execute("SELECT cta_id FROM cta_bombs WHERE user_id=?", (uid,))} \
            if _has(conn, "cta_bombs") else set()
    finally:
        conn.close()
    wins, n = _winrate(fights.values())
    return {"wins": wins, "fights": n, "parties": parties, "roles": [r for r in roles if r[2]],
            "bomb": list(_winrate(f for f in fights.values() if f["cta_id"] in bomb_ctas))}


def winrate_text(wr: dict) -> Optional[str]:
    """Texto para el embed de /stats jugador (None si no tiene peleas con resultado)."""
    if not wr["fights"]:
        return None
    pct = lambda w, n: f"{round(100.0 * w / n)}%" if n else "—"
    lines = [f"**{pct(wr['wins'], wr['fights'])}** · {wr['wins']} ganadas de {wr['fights']} peleas"]
    if wr["parties"]:
        lines.append("Party: " + " · ".join(f"P{p} {pc}% ({pct(w, f)})" for p, _n, pc, w, f in wr["parties"]))
    if wr["roles"]:
        lines.append("Rol: " + " · ".join(f"{r} {pct(w, f)} ({f})" for r, w, f in wr["roles"][:5]))
    if wr["bomb"][1]:
        lines.append(f"Como Bomb: {pct(*wr['bomb'])} ({wr['bomb'][1]})")
    return "\n".join(lines)


def _party_detail(by_cta: Dict[int, int], fights: Dict[str, dict]) -> List[list]:
    """[[party, veces, %, ganadas, peleas]] de la party 1 a la 4. El % es sobre todas las veces que se anotó en la compo."""
    total = len(by_cta)
    out = []
    for party in range(1, MAX_PARTY + 1):
        ctas = {c for c, p in by_cta.items() if p == party}
        if not ctas:
            continue
        w, n = _winrate(f for f in fights.values() if f["cta_id"] in ctas)
        out.append([party, len(ctas), round(100.0 * len(ctas) / total), w, n])
    return out


def _bombs(conn, bomb_list: List[dict], bomb_ids: Dict[int, List[int]], fights: Dict[int, Dict[str, dict]],
           label: Dict[int, str], names: Optional[Dict[int, str]] = None) -> List[dict]:
    """Stats de cada bomb: cuentan las peleas de las CTA en que el jugador se anotó como Bomb con esa bomb
    (la que eligió; si no eligió y está en una sola, esa). `names`: nombres de Discord de todo el servidor (para el caller y los
    integrantes sin personaje); si falta, se usa `label`."""
    names = {**(names or {}), **label}
    signups: Dict[int, set] = {}                         # bomb_id -> {(cta_id, uid)}
    if _has(conn, "cta_bombs"):
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(cta_bombs)")}
        sel = "cta_id, user_id, bomb_id" if "bomb_id" in cols else "cta_id, user_id, NULL AS bomb_id"
        for r in conn.execute(f"SELECT {sel} FROM cta_bombs"):
            uid = int(r["user_id"])
            if uid not in label:
                continue
            mine = bomb_ids.get(uid, [])
            bid = int(r["bomb_id"]) if r["bomb_id"] is not None else (mine[0] if len(mine) == 1 else None)
            if bid is not None:
                signups.setdefault(bid, set()).add((int(r["cta_id"]), uid))
    in_bomb: Dict[int, List[int]] = {}
    for uid, bids in bomb_ids.items():
        for bid in bids:
            in_bomb.setdefault(bid, []).append(uid)
    out = []
    for b in bomb_list:
        bid = int(b["id"])
        sg = signups.get(bid, set())
        tot = {"kills": 0, "deaths": 0, "assists": 0, "first5": 0}
        battles: Dict[str, bool] = {}
        per: Dict[int, dict] = {}
        for cta_id, uid in sg:
            pk = per.setdefault(uid, {"ctas": 0, "fights": 0, "wins": 0, "kills": 0, "deaths": 0, "assists": 0, "first5": 0})
            pk["ctas"] += 1
            for battle_id, f in fights.get(uid, {}).items():
                if f["cta_id"] != cta_id:
                    continue
                battles[battle_id] = f["won"]
                pk["fights"] += 1
                pk["wins"] += 1 if f["won"] else 0
                for k in tot:
                    tot[k] += f[k]
                    pk[k] += f[k]
        rank = lambda key: sorted(per.items(), key=lambda x: (-key(x[1]), label[x[0]]))
        top = lambda k: [[label[u], v[k]] for u, v in rank(lambda v: v[k]) if v[k] > 0][:TOP_BOMB]
        kda_of = lambda v: round(v["kills"] / max(v["deaths"], 1), 2)   # sin asistencias: la API las trae mal
        n_fights = len(battles)
        mem = sorted((names[u] for u in in_bomb.get(bid, []) if names.get(u)), key=str.casefold)
        out.append({"name": b["name"], "members": int(b.get("n") or 0), "signups": len(sg), "ctas": len({c for c, _u in sg}),
                    "fights": n_fights, "wins": sum(1 for w in battles.values() if w), **tot,
                    "kda": round(tot["kills"] / max(tot["deaths"], 1), 2),
                    "kills_fight": round(tot["kills"] / n_fights, 2) if n_fights else 0,
                    "deaths_fight": round(tot["deaths"] / n_fights, 2) if n_fights else 0,
                    "caller": names.get(int(b["caller_id"])) if b.get("caller_id") else None,
                    "member_names": mem[:60],
                    "top_kills": top("kills"), "top_deaths": top("deaths"),
                    "top_kda": [[label[u], kda_of(v)] for u, v in rank(kda_of) if v["fights"] >= MIN_FIGHTS_KDA][:TOP_BOMB],
                    # [nombre, CTA anotado, peleas, ganadas, kills, muertes, asistencias, muertes en el 1er engage]
                    "players": [[label[u], v["ctas"], v["fights"], v["wins"], v["kills"], v["deaths"], v["assists"], v["first5"]]
                                for u, v in rank(lambda v: v["kills"] * 1000 + v["fights"])][:60]})
    return out


def bomb_stats(db_path: str, guild_id: int, names: Dict[int, str]) -> List[dict]:
    """Stats de todas las bombs para el bot (/bomb stats y /top bomb), con las mismas reglas que la web.
    `names`: {discord_id: nombre} de la gente que está hoy en el servidor."""
    import alters_db
    import bombs_db
    import killboard_db as kb
    import registration_db as rdb

    bombs_db.init_schema(db_path)
    bomb_list = bombs_db.list_bombs(db_path, guild_id)
    if not bomb_list:
        return []
    conn = connect(db_path)
    try:
        has_regs, has_alters = _has(conn, "albion_links"), _has(conn, "alters")
    finally:
        conn.close()
    regs: Dict[int, list] = {}
    for r in (rdb.all_registrations(db_path) if has_regs else []):
        if r.discord_id in names:
            regs.setdefault(r.discord_id, []).append(r)
    alters: Dict[int, List[str]] = {}
    for a in (alters_db.all_alters(db_path) if has_alters else []):
        if int(a["user_id"]) in regs:
            alters.setdefault(int(a["user_id"]), []).append(a["alter_name"])
    names_of: Dict[int, List[str]] = {}
    for uid, rs in regs.items():
        ns = [kb.norm(r.char_name) for r in rs]
        for n in rdb.old_names(db_path, uid) + alters.get(uid, []):
            if kb.norm(n) not in ns:
                ns.append(kb.norm(n))
        names_of[uid] = ns
    bomb_ids: Dict[int, List[int]] = {}
    for b in bomb_list:
        for m in bombs_db.members(db_path, int(b["id"])):
            bomb_ids.setdefault(int(m["user_id"]), []).append(int(b["id"]))
    label = {uid: names.get(uid) or regs[uid][0].char_name for uid in regs}
    conn = connect(db_path)
    try:
        return _bombs(conn, bomb_list, bomb_ids, _fights(conn, names_of), label, names)
    finally:
        conn.close()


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
                                                   "p_warnings": payload["warnings"], "p_ausencias": payload["ausencias"],
                                                   "p_bombs": payload.get("bombs", [])},
                                timeout=60)
