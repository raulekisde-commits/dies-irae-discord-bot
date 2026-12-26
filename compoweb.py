"""Importar composiciones de AlbionZvZ (con permiso del dueño del sitio) o de la web de Smogg: /compo importar y /compo actualizar.

Consulta mínima y solo cuando alguien ejecuta el comando: 1 pedido a la página de la compo + 1 por cada build distinta (con caché).
Cada posición toma el rol de Discord según el arma de la build (reglas de /compo reglas)."""
import json
import os
import re
import sqlite3
import time
import urllib.error
import urllib.request
from typing import Dict, List, Optional, Tuple

from dbutil import connect, write_tx, utcnow_iso

SITE = "https://www.albionzvz.com"
BUILD_API = SITE + "/api/public-library/builds/{id}"
UA = "DiesIraeGuildBot/1.0 (consulta puntual autorizada por el dueño de AlbionZvZ; solo al ejecutar /compo importar|actualizar)"
# a la web de Smogg / Supabase: solo ASCII (Supabase responde 500 si un encabezado lleva «ñ» u otros caracteres no ASCII)
SMOGG_UA = "DiesIraeGuildBot/1.0 (bot de la guild Smogg; solo al ejecutar /compo importar|actualizar)"
ID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)
CACHE_SECONDS = 3600                       # una build ya consultada hace menos de 1 hora no se vuelve a pedir al importar
UPDATE_COOLDOWN = 300                      # entre /compo actualizar de la misma compo
PAUSE = 0.4                                # pausa entre pedidos de builds
PLAY_TO_LABEL = {"dtank": "tank", "tank": "tank", "healer": "healer", "support": "supp", "dps": "dps"}
LABEL_EMOJI = {"tank": "🛡️", "healer": "💚", "supp": "✨", "dps": "⚔️", "clump maker": "🌀", "pierce": "🗡️", "galatinas": "⚔️", "shaper": "🔮", "bloodletter": "🩸", "battle mount": "🐴", "bomb": "💣"}
ROLE_NAME_MAX = 40
FILL_BATTLEMOUNT_ID = "8d5f2182-aa41-451a-8565-b021beff69e5"        # la plaza «Fill — Battlemount» de la web no es una build
# Web de Smogg: la composición se comparte con un link «…?compo=TOKEN»; el bot lee los datos ya armados (posiciones, opciones y builds)
# con la función pública bd_shared_comp de Supabase. Solo hace falta la URL del proyecto y la clave pública (publishable/anon), nunca la secreta.
SMOGG_LINK_RE = re.compile(r"[?&#]compo=([A-Za-z0-9]{20,64})")
SMOGG_PREFIX = "smogg:"                    # web_id de una compo de Smogg = "smogg:TOKEN"
SMOGG_BUILD_PREFIX = "smogg-"              # id de una build de Smogg en la caché del bot (incluye la versión: smogg-ID-vN)
ICON_RE = re.compile(r'"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})":\{"src":"/item-icons/([A-Z0-9_]+?)__t\d(?:_e\d)?\.png"')

SCHEMA = """
CREATE TABLE IF NOT EXISTS compoweb_links (
    composition_id INTEGER PRIMARY KEY, web_id TEXT NOT NULL, url TEXT NOT NULL, last_sync_at TEXT NOT NULL, last_sync_ts REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS compoweb_parsed (
    composition_id INTEGER PRIMARY KEY, json TEXT NOT NULL, fetched_ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS compoweb_builds (
    build_id TEXT PRIMARY KEY, json TEXT NOT NULL, fetched_ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS compoweb_slot_builds (
    composition_id INTEGER NOT NULL, party_no INTEGER NOT NULL, position_no INTEGER NOT NULL,
    build_id TEXT NOT NULL, name TEXT NOT NULL, playstyle TEXT NOT NULL DEFAULT '', weapon TEXT NOT NULL DEFAULT '', weapon_alts_json TEXT NOT NULL DEFAULT '[]',
    PRIMARY KEY (composition_id, party_no, position_no)
);
"""


class WebError(Exception):
    pass


def init_schema(db_path: str) -> None:
    conn = connect(db_path)
    try:
        conn.executescript(SCHEMA)
    finally:
        conn.close()


def disabled() -> bool:
    """Interruptor de emergencia: ALBIONZVZ_OFF=1 apaga toda consulta al sitio."""
    return os.getenv("ALBIONZVZ_OFF", "").strip().lower() in ("1", "si", "sí", "yes", "true")


def comp_id_from(text: str) -> Optional[str]:
    s = SMOGG_LINK_RE.search(text or "")
    if s:
        return SMOGG_PREFIX + s.group(1)
    m = ID_RE.search(text or "")
    return m.group(0).lower() if m else None


def is_smogg(web_id: Optional[str]) -> bool:
    return str(web_id or "").startswith(SMOGG_PREFIX)


def smogg_site() -> str:
    return (os.getenv("SMOGG_WEB_URL") or "https://smogg-web-stock.raulekisde.workers.dev").rstrip("/")


def web_url(web_id: str) -> str:
    """Link para ver la compo en su sitio."""
    return f"{smogg_site()}/?compo={web_id[len(SMOGG_PREFIX):]}" if is_smogg(web_id) else f"{SITE}/comps/{web_id}"


def source_name(web_id: Optional[str]) -> str:
    return "la web de Smogg" if is_smogg(web_id) else "AlbionZvZ"


def _get(url: str, timeout: int = 20) -> str:
    if disabled():
        raise WebError("La consulta a AlbionZvZ está desactivada (ALBIONZVZ_OFF).")
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", "replace")
    except Exception as exc:
        raise WebError(f"No pude consultar AlbionZvZ ({exc.__class__.__name__}: {exc})")


# ---------------------------------------------------------------- lectura de la página de la compo
def _balanced(s: str, start: int) -> str:
    depth, inside, esc = 0, False, False
    for i in range(start, len(s)):
        c = s[i]
        if inside:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                inside = False
        elif c == '"':
            inside = True
        elif c in "{[":
            depth += 1
        elif c in "}]":
            depth -= 1
            if depth == 0:
                return s[start:i + 1]
    raise WebError("La página de la compo tiene un formato que no entiendo (JSON incompleto).")


def parse_comp_html(html: str) -> dict:
    """Devuelve {"title", "parties": [{"title", "slots": [[build_id, ...], ...]}], "builds": {id: {"name", "playstyle"}}}."""
    chunks = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', html, re.S)
    if not chunks:
        raise WebError("No encontré los datos de la compo en la página (¿cambió el sitio?).")
    try:
        text = "".join(json.loads('"' + c + '"') for c in chunks)
    except ValueError:
        raise WebError("No pude leer los datos de la página de la compo.")
    pk = text.find('"payload":{"comp":')
    if pk >= 0:                                                       # formato nuevo: payload {comp: {title, parties: [[build_id, ...], ...]}, builds: {id: {...}}}
        payload = json.loads(_balanced(text, pk + len('"payload":')))
        return _parse_payload(payload)
    k = text.find('"roleOptions"')
    a = text.find('"layout":{')
    if k < 0 or a < 0:
        raise WebError("Esa página no parece ser una compo (no tiene grupos ni builds).")
    layout = json.loads(_balanced(text, a + len('"layout":')))
    options = json.loads(_balanced(text, text.find("[", k)))
    t = re.search(r'public-library-detail_title[^"]*","children":"((?:[^"\\]|\\.)*)"', text)
    parties = [{"title": p.get("title") or f"Party {i}", "slots": [list(s) for s in p.get("slots", [])]} for i, p in enumerate(layout.get("parties", []), start=1)]
    if not parties:
        raise WebError("La compo no tiene grupos.")
    weapons = {m.group(1): m.group(2) for m in ICON_RE.finditer(text)}              # id de build -> arma principal (viene en la propia página)
    return {"title": json.loads('"' + t.group(1) + '"') if t else "", "parties": parties, "weapons": weapons,
            "builds": {o["id"]: {"name": o.get("name") or "Build", "playstyle": (o.get("playstyle") or "").lower()} for o in options}}


_SRC_RE = re.compile(r"/item-icons/([A-Z0-9_]+?)(?:__t\d(?:_e\d)?)?\.png")       # las monturas vienen sin tier


def _parse_payload(payload: dict) -> dict:
    comp = payload.get("comp") or {}
    builds = payload.get("builds") or {}
    parties = [{"title": f"Party {i}", "slots": [[b for b in bid if b] if isinstance(bid, list) else ([bid] if bid else []) for bid in (p or [])]}   # una posición puede traer varias builds: [id, id]
               for i, p in enumerate(comp.get("parties") or [], start=1)]
    if not parties:
        raise WebError("La compo no tiene grupos.")
    weapons, alts = {}, {}
    for bid, b in builds.items():                                     # id de build -> arma principal (del ícono del arma)
        m = _SRC_RE.search(((b or {}).get("weapon") or {}).get("src") or "")
        if m:
            weapons[bid] = m.group(1)
        a = weapon_alts_of(b, weapons.get(bid, ""))
        if a:
            alts[bid] = a
    return {"title": comp.get("title") or "", "parties": parties, "weapons": weapons, "weapon_alts": alts,
            "builds": {bid: {"name": (b or {}).get("name") or "Build", "playstyle": ((b or {}).get("playstyle") or "").lower()} for bid, b in builds.items()}}


def fetch_comp(web_id: str, db_path: Optional[str] = None) -> dict:
    if is_smogg(web_id):
        return fetch_smogg_comp(web_id[len(SMOGG_PREFIX):], db_path)
    return parse_comp_html(_get(f"{SITE}/comps/{web_id}"))


# ---------------------------------------------------------------- web de Smogg
_smogg_cfg_cache: dict = {}


def smogg_config(timeout: int = 15) -> Tuple[str, str]:
    """(URL de Supabase, clave pública) de la web de Smogg. Sin configurar nada: se leen del config.js que la web ya publica
    (son los mismos datos públicos que usa cualquier navegador). SMOGG_SUPABASE_URL / SMOGG_SUPABASE_KEY, si están, tienen prioridad."""
    url = (os.getenv("SMOGG_SUPABASE_URL") or "").strip().rstrip("/")
    key = (os.getenv("SMOGG_SUPABASE_KEY") or "").strip()
    if not (url and key):
        c = _smogg_cfg_cache.get("cfg")
        if not c or time.time() - c[2] > 3600:
            req = urllib.request.Request(smogg_site() + "/config.js", headers={"User-Agent": SMOGG_UA})
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    js = r.read().decode("utf-8", "replace")
                m = re.search(r"SMOGG_CONFIG\s*=\s*(\{.*?\})\s*;", js, re.S)
                cfg = json.loads(m.group(1)) if m else {}
            except Exception as exc:
                raise WebError(f"No pude leer la configuración de la web de Smogg ({exc.__class__.__name__}).")
            c = (str(cfg.get("supabaseUrl") or "").rstrip("/"), str(cfg.get("supabaseKey") or ""), time.time())
            _smogg_cfg_cache["cfg"] = c
        url, key = url or c[0], key or c[1]
    if not re.match(r"^https://[a-z0-9-]+\.supabase\.co$", url or "", re.I) or not key:
        raise WebError("La web de Smogg no tiene configurada la conexión (o SMOGG_SUPABASE_URL / SMOGG_SUPABASE_KEY están mal).")
    if key.startswith("sb_secret_"):
        raise WebError("SMOGG_SUPABASE_KEY tiene una clave secreta: usá la pública (publishable).")
    return url, key


def _smogg_post(fn: str, body: dict, timeout: int = 20):
    url, key = smogg_config()
    headers = {"apikey": key, "Content-Type": "application/json", "User-Agent": SMOGG_UA}
    if not key.startswith("sb_"):
        headers["Authorization"] = "Bearer " + key                    # claves «anon» viejas (JWT)
    req = urllib.request.Request(f"{url}/rest/v1/rpc/{fn}", data=json.dumps(body).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "replace") or "null")
    except urllib.error.HTTPError as exc:                              # Supabase explica el motivo en el cuerpo
        detail, code = "", ""
        try:
            err = json.loads(exc.read().decode("utf-8", "replace") or "{}")
            detail, code = str(err.get("message") or "")[:200], str(err.get("code") or "")
        except Exception:
            pass
        e = WebError(f"No pude consultar la web de Smogg (HTTP {exc.code}" + (f": {detail}" if detail else "") + ")")
        e.status, e.code, e.detail = exc.code, code, detail
        raise e
    except Exception as exc:
        raise WebError(f"No pude consultar la web de Smogg ({exc.__class__.__name__}: {exc})")


def parse_smogg(data: dict) -> Tuple[dict, Dict[str, dict]]:
    """Datos compartidos por la web de Smogg -> (parsed con el mismo formato que AlbionZvZ, {id de build: build para la caché})."""
    if not isinstance(data, dict) or not data.get("parties"):
        raise WebError("La composición de Smogg no tiene grupos.")
    builds_in = data.get("builds") or {}
    parties = []
    for i, p in enumerate(data["parties"], start=1):
        slots = [[b for b in (slot or []) if b in builds_in][:3] for slot in (p.get("slots") or [])]
        parties.append({"title": p.get("title") or f"Party {i}", "slots": slots, "labels": list(p.get("labels") or []),
                        "pid": p.get("pid"), "ids": list(p.get("ids") or [])})     # ids de la party y de cada posición (regear)
    parsed = {"title": data.get("title") or "", "parties": parties, "source": "smogg",
              "weapons": {bid: b["weapon"] for bid, b in builds_in.items() if b.get("weapon")},
              "weapon_alts": {bid: b["weapon_alts"] for bid, b in builds_in.items() if b.get("weapon_alts")},
              "builds": {bid: {"name": b.get("name") or "Build", "playstyle": (b.get("playstyle") or "").lower()} for bid, b in builds_in.items()}}
    return parsed, {bid: b.get("data") or {} for bid, b in builds_in.items()}


def save_builds(db_path: str, builds: Dict[str, dict]) -> None:
    conn = connect(db_path)
    try:
        now = time.time()
        conn.executemany("INSERT INTO compoweb_builds(build_id,json,fetched_ts) VALUES (?,?,?) ON CONFLICT(build_id) DO UPDATE SET json=excluded.json, fetched_ts=excluded.fetched_ts",
                         [(bid, json.dumps(d), now) for bid, d in builds.items()])
    finally:
        conn.close()


def save_crafter_specs(discord_id: int, name: str, specs: Dict[str, int], key: Optional[str] = None) -> dict:
    """Guarda specs de un jugador en su perfil de crafter de la web de Smogg (RPC bot_set_crafter_specs, migración v15 de la web).
    Clave: SMOGG_SPECS_KEY o, si no está, la cargada con /clave-specs (`key`); su hash tiene que estar en bot_keys de Supabase."""
    key = (os.getenv("SMOGG_SPECS_KEY") or "").strip() or (key or "").strip()
    if not key:
        raise WebError("Falta la clave del bot para la web de Smogg (/clave-specs o SMOGG_SPECS_KEY).")
    return _smogg_post("bot_set_crafter_specs", {"p_key": key, "p_discord_id": str(int(discord_id)),
                                                 "p_name": (name or "")[:40], "p_specs": {k: int(v) for k, v in specs.items()}}) or {}


def fetch_smogg_comp(token: str, db_path: Optional[str] = None) -> dict:
    """1 consulta a la web de Smogg. Las builds vienen completas y quedan en la caché del bot (para «ver build» sin volver a consultar)."""
    data = _smogg_post("bd_shared_comp", {"p_token": token})
    if not data:
        raise WebError("Ese link de Smogg no existe o se dejó de compartir.")
    parsed, builds = parse_smogg(data)
    if db_path and builds:
        save_builds(db_path, builds)
    return parsed


# ---------------------------------------------------------------- builds (con caché)
def cached_build(db_path: str, build_id: str, max_age: float = CACHE_SECONDS) -> Optional[dict]:
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT json, fetched_ts FROM compoweb_builds WHERE build_id=?", (build_id,)).fetchone()
        if r and time.time() - float(r["fetched_ts"]) <= max_age:
            return json.loads(r["json"])
        return None
    finally:
        conn.close()


def fetch_build(db_path: str, build_id: str, force: bool = False) -> dict:
    if str(build_id).startswith(SMOGG_PREFIX):
        raise WebError("Ese link es de una composición de Smogg; acá va el link de una build de AlbionZvZ.")
    if str(build_id).startswith(SMOGG_BUILD_PREFIX):                    # las builds de Smogg llegan con la compo: no hay API por build
        c = cached_build(db_path, build_id, max_age=float("inf"))
        if c is None:
            raise WebError("No tengo guardada esa build de Smogg: usá /compo actualizar.")
        return c
    if not force:
        c = cached_build(db_path, build_id)
        if c is not None:
            return c
    data = json.loads(_get(BUILD_API.format(id=build_id)))
    conn = connect(db_path)
    try:
        conn.execute("INSERT INTO compoweb_builds(build_id,json,fetched_ts) VALUES (?,?,?) ON CONFLICT(build_id) DO UPDATE SET json=excluded.json, fetched_ts=excluded.fetched_ts",
                     (build_id, json.dumps(data), time.time()))
    finally:
        conn.close()
    return data


def fetch_build_any_age(db_path: str, build_id: str) -> dict:
    """Para VER una build: sirve lo guardado aunque sea viejo (no vuelve a consultar el sitio); solo lo pide si nunca se bajó."""
    c = cached_build(db_path, build_id, max_age=float("inf"))
    return c if c is not None else fetch_build(db_path, build_id)


def fetch_builds(db_path: str, ids: List[str], force: bool = False) -> Tuple[Dict[str, dict], List[str]]:
    """Pide cada build una sola vez (las que están en caché no se piden). Devuelve ({id: data}, [ids que fallaron])."""
    out, failed, went_online = {}, [], False
    for bid in dict.fromkeys(ids):
        try:
            if force or cached_build(db_path, bid) is None:
                if went_online:
                    time.sleep(PAUSE)                         # espaciar los pedidos al sitio
                went_online = True
            out[bid] = fetch_build(db_path, bid, force=force)
        except Exception:
            failed.append(bid)
    return out, failed


def weapon_of(build: Optional[dict]) -> str:
    b = (build or {}).get("build") or build or {}
    draft = b.get("draft") or b
    mh = draft.get("mainHand") or {}
    return str(mh.get("itemId") or "")


def _base_item(iid: str) -> str:
    return re.sub(r"__T\d+(?:_E\d)?$", "", str(iid or ""), flags=re.I)


def weapon_alts_of(build: Optional[dict], primary: str = "") -> List[List[str]]:
    """Armas alternativas de la build (las «permutas» del arma principal en AlbionZvZ) como [[id, nombre]], sin repetir la principal.
    Solo cambian el nombre de la posición: el permiso sigue siendo el rol del arma principal (una posición pide un único rol)."""
    b = (build or {}).get("build") or build or {}
    mh = (b.get("draft") or b).get("mainHand") or {}
    main = _base_item(primary or mh.get("itemId"))
    out = []
    for sw in mh.get("swaps") or []:
        w = _base_item((sw or {}).get("itemId"))
        if w and w != main and w not in [x[0] for x in out]:
            out.append([w, str((sw or {}).get("itemName") or "")])
    return out


# ---------------------------------------------------------------- de la web a posiciones del bot
def build_slot_defs(parsed: dict, builds: Dict[str, dict], role_for, discord_role_for, name_for=None, role_icon_for=None) -> Tuple[List[dict], dict]:
    """Arma las posiciones: el ROL sale del arma real de cada build, y el NOMBRE es el que le puso quien armó la compo.
    role_for(weapon_id) -> rol de combate o None · discord_role_for(label) -> id de rol de Discord o None · name_for(weapon_id) -> nombre del arma ·
    role_icon_for(role_id) -> ícono (emoji) del rol de Discord o "": la posición lleva el MISMO ícono que su rol de permiso; si el rol no tiene, el de siempre por rol de combate.
    Devuelve (posiciones, avisos) con avisos = {"sin_regla": [arma], "sin_discord": [rol], "sin_datos": [build]}."""
    notes = {"sin_regla": set(), "sin_discord": set(), "sin_datos": set()}
    weapons = parsed.get("weapons", {})
    defs: List[dict] = []
    for pn, party in enumerate(parsed["parties"], start=1):
        for pos, slot in enumerate(party["slots"], start=1):
            names, role_ids, label_seen = [], [], ""
            for bid in slot or []:
                if bid == FILL_BATTLEMOUNT_ID:
                    names.append("Battlemount")
                    label = "battle mount"
                elif parsed["builds"].get(bid, {}).get("playstyle") == "battlemount":     # formato nuevo: la battlemount es una build más
                    names.append(parsed["builds"][bid]["name"])
                    label = "battle mount"
                else:
                    meta = parsed["builds"].get(bid, {"name": "Build", "playstyle": ""})
                    weapon = weapons.get(bid) or weapon_of(builds.get(bid))
                    label = ""
                    names.append(meta["name"])                        # en el panel va el nombre que le puso quien armó la compo
                    if weapon:
                        label = role_for(weapon) or ""
                        if not label:
                            notes["sin_regla"].add(weapon)
                        for alt_id, alt_item in parsed.get("weapon_alts", {}).get(bid) or weapon_alts_of(builds.get(bid), weapon):
                            alt_name = (name_for(alt_id) if name_for else None) or alt_item      # arma alternativa (permuta del arma en la web): se muestra en la posición
                            if alt_name and alt_name.lower() not in meta["name"].lower():
                                names.append(alt_name)
                    else:
                        notes["sin_datos"].add(meta["name"])
                rid = discord_role_for(label) if label else None
                if label and not rid:
                    notes["sin_discord"].add(label)
                if rid and rid not in role_ids:
                    role_ids.append(rid)
                label_seen = label_seen or label
            labels = party.get("labels") or []                       # web de Smogg: nombre del puesto si no lleva build (rol flexible)
            name = (" / ".join(dict.fromkeys(names)) or (labels[pos - 1] if pos <= len(labels) else "") or "Libre")[:ROLE_NAME_MAX]
            icon = next((i for i in ((role_icon_for(r) if role_icon_for else "") for r in role_ids) if i), "")
            defs.append({"party_no": pn, "position_no": pos, "role_name": name, "emoji": icon or LABEL_EMOJI.get(label_seen, ""),
                         "role_ids": role_ids, "access_mode": "roles" if role_ids else "any"})
    return defs, {k: sorted(v) for k, v in notes.items()}


# ---------------------------------------------------------------- base de datos del bot
def link_for(db_path: str, composition_id: int) -> Optional[dict]:
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT * FROM compoweb_links WHERE composition_id=?", (composition_id,)).fetchone()
        return dict(r) if r else None
    finally:
        conn.close()


def save_link(db_path: str, composition_id: int, web_id: str, url: str) -> None:
    conn = connect(db_path)
    try:
        conn.execute("INSERT INTO compoweb_links(composition_id,web_id,url,last_sync_at,last_sync_ts) VALUES (?,?,?,?,?) "
                     "ON CONFLICT(composition_id) DO UPDATE SET web_id=excluded.web_id, url=excluded.url, last_sync_at=excluded.last_sync_at, last_sync_ts=excluded.last_sync_ts",
                     (composition_id, web_id, url, utcnow_iso(), time.time()))
    finally:
        conn.close()


def cooldown_left(link: Optional[dict]) -> int:
    if not link:
        return 0
    return max(0, int(UPDATE_COOLDOWN - (time.time() - float(link["last_sync_ts"] or 0))))


def create_composition(db_path: str, guild_id: int, name: str, created_by: int, builds_url: str, defs: List[dict], now_iso: str) -> int:
    conn = sqlite3.connect(db_path, timeout=30)
    try:
        with conn:
            cur = conn.execute("INSERT INTO cta_compositions(guild_id,name,created_by,updated_at,builds_url) VALUES (?,?,?,?,?)", (guild_id, name, created_by, now_iso, builds_url))
            cid = int(cur.lastrowid)
            conn.executemany("INSERT INTO cta_slots(composition_id,party_no,position_no,role_name,emoji,access_mode,role_ids_json,access_match) VALUES (?,?,?,?,?,?,?,'any')",
                             [(cid, d["party_no"], d["position_no"], d["role_name"], d["emoji"], d["access_mode"], json.dumps(d["role_ids"])) for d in defs])
        return cid
    finally:
        conn.close()


def diff_slots(old_slots: List[dict], defs: List[dict]) -> dict:
    """Compara las posiciones actuales (dicts de cta_slots con role_ids) con las nuevas de la web, por (party, posición)."""
    old = {(int(s["party_no"]), int(s["position_no"])): s for s in old_slots}
    new = {(d["party_no"], d["position_no"]): d for d in defs}
    changed = [k for k in new if k in old and (old[k]["role_name"] != new[k]["role_name"] or sorted(old[k].get("role_ids") or []) != sorted(new[k]["role_ids"]))]
    return {"added": sorted(k for k in new if k not in old), "removed": sorted(k for k in old if k not in new), "changed": sorted(changed),
            "same": len(new) - len([k for k in new if k not in old]) - len(changed)}


def apply_update(db_path: str, composition_id: int, defs: List[dict], now_iso: str) -> None:
    conn = sqlite3.connect(db_path, timeout=30)
    try:
        with conn:
            old = {(int(r[1]), int(r[2])): int(r[0]) for r in conn.execute("SELECT id, party_no, position_no FROM cta_slots WHERE composition_id=?", (composition_id,))}
            new_keys = {(d["party_no"], d["position_no"]) for d in defs}
            for d in defs:
                key = (d["party_no"], d["position_no"])
                if key in old:
                    conn.execute("UPDATE cta_slots SET role_name=?, emoji=?, access_mode=?, role_ids_json=?, access_match='any' WHERE id=?",
                                 (d["role_name"], d["emoji"], d["access_mode"], json.dumps(d["role_ids"]), old[key]))
                else:
                    conn.execute("INSERT INTO cta_slots(composition_id,party_no,position_no,role_name,emoji,access_mode,role_ids_json,access_match) VALUES (?,?,?,?,?,?,?,'any')",
                                 (composition_id, d["party_no"], d["position_no"], d["role_name"], d["emoji"], d["access_mode"], json.dumps(d["role_ids"])))
            for key, sid in old.items():
                if key not in new_keys:
                    conn.execute("DELETE FROM cta_slots WHERE id=?", (sid,))
            conn.execute("UPDATE cta_compositions SET updated_at=? WHERE id=?", (now_iso, composition_id))
    finally:
        conn.close()


# ---------------------------------------------------------------- build puesta a mano en una posición (pisa lo que trae la web)
def build_meta(build_id: str, data: dict) -> dict:
    """Datos mínimos de una build bajada de la API para usarla en una posición."""
    name, play, _ = build_summary(data)
    weapon = _base_item(weapon_of(data))
    return {"build_id": build_id, "name": name or "Build", "playstyle": play, "weapon": weapon, "weapon_alts": weapon_alts_of(data, weapon)}


def set_slot_build(db_path: str, composition_id: int, party_no: int, position_no: int, meta: dict) -> None:
    conn = connect(db_path)
    try:
        conn.execute("INSERT INTO compoweb_slot_builds(composition_id,party_no,position_no,build_id,name,playstyle,weapon,weapon_alts_json) VALUES (?,?,?,?,?,?,?,?) "
                     "ON CONFLICT(composition_id,party_no,position_no) DO UPDATE SET build_id=excluded.build_id, name=excluded.name, playstyle=excluded.playstyle, "
                     "weapon=excluded.weapon, weapon_alts_json=excluded.weapon_alts_json",
                     (composition_id, party_no, position_no, meta["build_id"], meta["name"], meta.get("playstyle") or "", meta.get("weapon") or "",
                      json.dumps(meta.get("weapon_alts") or [])))
    finally:
        conn.close()


def clear_slot_build(db_path: str, composition_id: int, party_no: int, position_no: int) -> bool:
    conn = connect(db_path)
    try:
        return conn.execute("DELETE FROM compoweb_slot_builds WHERE composition_id=? AND party_no=? AND position_no=?",
                            (composition_id, party_no, position_no)).rowcount > 0
    finally:
        conn.close()


def slot_builds(db_path: str, composition_id: int) -> Dict[Tuple[int, int], dict]:
    conn = connect(db_path)
    try:
        rows = conn.execute("SELECT * FROM compoweb_slot_builds WHERE composition_id=?", (composition_id,)).fetchall()
    finally:
        conn.close()
    return {(int(r["party_no"]), int(r["position_no"])): {"build_id": r["build_id"], "name": r["name"], "playstyle": r["playstyle"], "weapon": r["weapon"],
                                                         "weapon_alts": json.loads(r["weapon_alts_json"] or "[]")} for r in rows}


def apply_slot_builds(parsed: Optional[dict], overrides: Dict[Tuple[int, int], dict]) -> Optional[dict]:
    """Copia de la compo con la build puesta a mano en cada posición (reemplaza las builds de esa posición). Sin compo de la web arma una vacía."""
    if not overrides:
        return parsed
    out = json.loads(json.dumps(parsed)) if parsed else {"title": "", "parties": [], "weapons": {}, "builds": {}}
    out.setdefault("weapons", {}); out.setdefault("builds", {}); out.setdefault("weapon_alts", {})
    for (pn, pos), m in sorted(overrides.items()):
        while len(out["parties"]) < pn:
            out["parties"].append({"title": f"Party {len(out['parties']) + 1}", "slots": []})
        slots = out["parties"][pn - 1].setdefault("slots", [])
        while len(slots) < pos:
            slots.append([])
        bid = m["build_id"]
        slots[pos - 1] = [bid]
        out["builds"][bid] = {"name": m["name"], "playstyle": m.get("playstyle") or ""}
        if m.get("weapon"):
            out["weapons"][bid] = m["weapon"]
        if m.get("weapon_alts"):
            out["weapon_alts"][bid] = m["weapon_alts"]
    return out


def with_slot_builds(db_path: str, composition_id: int, parsed: Optional[dict]) -> Optional[dict]:
    return apply_slot_builds(parsed, slot_builds(db_path, composition_id))


# ---------------------------------------------------------------- ver las builds (sin volver a consultar el sitio)
SLOT_LABELS = [("mainHand", "⚔️ Arma"), ("offHand", "🛡️ Mano secundaria"), ("head", "🪖 Cabeza"), ("chest", "🥋 Pecho"), ("shoes", "👢 Botas"),
               ("cape", "🧣 Capa"), ("mount", "🐎 Montura"), ("food", "🍖 Comida"), ("potion", "🧪 Poción")]
PLAYSTYLE_ES = {"dtank": "Tank", "tank": "Tank", "healer": "Healer", "dps": "DPS", "support": "Soporte"}


def save_parsed(db_path: str, composition_id: int, parsed: dict) -> None:
    conn = connect(db_path)
    try:
        conn.execute("INSERT INTO compoweb_parsed(composition_id,json,fetched_ts) VALUES (?,?,?) "
                     "ON CONFLICT(composition_id) DO UPDATE SET json=excluded.json, fetched_ts=excluded.fetched_ts",
                     (composition_id, json.dumps(parsed), time.time()))
    finally:
        conn.close()


def load_parsed(db_path: str, composition_id: int) -> Optional[dict]:
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT json FROM compoweb_parsed WHERE composition_id=?", (composition_id,)).fetchone()
        return json.loads(r["json"]) if r else None
    finally:
        conn.close()


def build_usage(parsed: dict) -> Dict[str, List[str]]:
    """{id de build: ['P1-1', 'P1-2', ...]} en el orden de la compo."""
    out: Dict[str, List[str]] = {}
    for pn, party in enumerate(parsed.get("parties", []), start=1):
        for pos, slot in enumerate(party.get("slots", []), start=1):
            for bid in slot or []:
                out.setdefault(bid, []).append(f"P{pn}-{pos}")
    return out


def build_list(parsed: dict, weapon_name=None) -> List[dict]:
    """Builds distintas de la compo: [{id, name, playstyle, weapon, positions}] (sin la plaza «Fill — Battlemount»)."""
    usage = build_usage(parsed)
    weapons = parsed.get("weapons", {})
    out = []
    for bid, meta in parsed.get("builds", {}).items():
        if bid == FILL_BATTLEMOUNT_ID or bid not in usage:
            continue
        w = weapons.get(bid, "")
        out.append({"id": bid, "name": meta.get("name") or "Build", "playstyle": meta.get("playstyle") or "",
                    "weapon": (weapon_name(w) if weapon_name and w else None) or w, "positions": usage[bid]})
    out.sort(key=lambda b: (b["positions"][0].split("-")[0], int(b["positions"][0].split("-")[1])))
    return out


def plate_armor_of(build: Optional[dict]) -> str:
    """Nombre de la armadura de placas (pecho) de la build, o "" si no es de placas."""
    b = (build or {}).get("build") or build or {}
    chest = (b.get("draft") or b).get("chest") or {}
    iid = str(chest.get("itemId") or "")
    if "ARMOR_PLATE" not in iid.upper():
        return ""
    return str(chest.get("itemName") or iid)


def plate_armors_by_party(parsed: dict, builds: Dict[str, dict]) -> List[Tuple[str, List[Tuple[str, int]]]]:
    """[(título de la party, [(armadura de placas, cantidad), ...])] por party, contando la build principal de cada posición."""
    out = []
    for i, party in enumerate(parsed.get("parties", []), start=1):
        counts: Dict[str, int] = {}
        for slot in party.get("slots", []):
            bid = next((x for x in slot or [] if x != FILL_BATTLEMOUNT_ID), None)
            name = plate_armor_of(builds.get(bid)) if bid else ""
            if name:
                counts[name] = counts.get(name, 0) + 1
        out.append((party.get("title") or f"Party {i}", sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))))
    return out


def item_type(it: dict) -> str:
    """itemId de AlbionZvZ -> id de ítem de Albion para el render (T8_MAIN_MACE, T7_MEAL_X@2)."""
    iid = it.get("itemId") or ""
    if iid.startswith("UNIQUE_"):                            # monturas de batalla de temporada: no llevan tier
        return iid
    tier = (it.get("tier") or "").upper()
    m = re.match(r"^(.*)__T(\d)$", iid)
    if m:
        iid, tier = m.group(1), f"T{m.group(2)}"
    return f"{tier or 'T8'}_{iid}" + (f"@{it['enchantment']}" if it.get("enchantment") else "")


def build_detail_lines(build: dict) -> List[Tuple[str, str]]:
    """[(etiqueta, texto)] de cada ítem de la build, con sus habilidades."""
    b = (build or {}).get("build") or build or {}
    draft = b.get("draft") or b
    out = []
    for key, label in SLOT_LABELS:
        it = draft.get(key)
        if not it:
            continue
        tier = (it.get("tier") or "").upper()
        text = (f"{tier}" + (f".{it['enchantment']}" if it.get("enchantment") else "") + " " if tier else "") + (it.get("itemName") or it.get("itemId") or "?")
        abil = []
        for a in it.get("abilities") or []:
            name = a.get("abilityName") or ""
            if not name or name == a.get("abilityId"):
                name = re.sub(r"^PASSIVE_", "", a.get("abilityId") or "").replace("_", " ").title()
            slot = str(a.get("slot") or "")
            abil.append(f"{slot[:1].upper() + slot[1:] + ': ' if slot else ''}{name}")
        if abil:
            text += "\n" + " · ".join(abil)
        out.append((label, text))
    return out


def build_inventory(build: dict) -> List[dict]:
    """Ítems que hay que llevar en la mochila («Swap / llevar en inventario» de la web de Smogg). Vacío si la build no tiene."""
    b = (build or {}).get("build") or build or {}
    draft = b.get("draft") or b
    inv = draft.get("inventory") if isinstance(draft, dict) else None
    return [it for it in inv if isinstance(it, dict) and it.get("itemId")] if isinstance(inv, list) else []


def inventory_text(build: dict, limit: int = 900) -> str:
    """'2× Great Holy Staff (T8.2), 5× Minor Healing Potion (T2)'; vacío si la build no lleva nada en el inventario."""
    parts = []
    for it in build_inventory(build):
        try:
            qty = int(it.get("quantity") or 1)
        except (TypeError, ValueError):
            qty = 1
        tier = (it.get("tier") or "").upper()
        tt = f"{tier}" + (f".{it['enchantment']}" if it.get("enchantment") else "") if tier else ""
        parts.append((f"{qty}× " if qty > 1 else "") + (it.get("itemName") or it.get("itemId") or "?") + (f" ({tt})" if tt else ""))
    text = ", ".join(parts)
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def build_summary(build: dict) -> Tuple[str, str, str]:
    """(nombre, playstyle, descripción) de una build."""
    b = (build or {}).get("build") or build or {}
    draft = b.get("draft") or b
    return draft.get("name") or "Build", (draft.get("playstyle") or "").lower(), draft.get("description") or ""


def build_caption(comp_name: str, build_name: str, where: str, description: Optional[str], limit: int = 1900, inventory: str = "") -> str:
    """Texto que acompaña la imagen de una build: nombre, composición, dónde se usa, lo que hay que llevar en el inventario
    y la descripción que escribió quien armó la build."""
    text = f"🧩 **{build_name}** · {comp_name}\n{where}"
    if inventory:
        text += "\n🎒 Llevar en el inventario: " + inventory
    desc = (description or "").strip()
    if desc:
        text += "\n📝 " + desc
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def list_description(db_path: str, build_id: str, size: int = 90) -> str:
    """Descripción corta (una línea) de una build ya guardada; vacío si no hay o nunca se bajó. No consulta el sitio."""
    try:
        data = cached_build(db_path, build_id, max_age=float("inf"))
    except Exception:
        return ""
    if not data:
        return ""
    desc = " ".join((build_summary(data)[2] or "").split())
    return desc if len(desc) <= size else desc[:size - 1].rstrip() + "…"


_NAME_ICON_RE = re.compile(r"^\s*(\S+)\s")


def icon_of_role(role) -> str:
    """Ícono de un rol de Discord para usar en texto: su emoji de rol (unicode_emoji) o, si no tiene, el emoji con que empieza su nombre ('🛡️ Tank').
    Los íconos de imagen de un rol no se pueden escribir en un mensaje, así que no cuentan. Vacío si no hay."""
    uni = (getattr(role, "unicode_emoji", None) or "").strip()
    if uni:
        return uni
    m = _NAME_ICON_RE.match(getattr(role, "name", "") or "")
    if m and not re.search(r"\w", m.group(1)) and len(m.group(1)) <= 8:
        return m.group(1)
    return ""
