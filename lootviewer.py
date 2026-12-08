"""Link de «compartir vista» del AO Loot Logger Viewer (https://loot-logger.ddns.net/ao-loot-logger-viewer/) con el loot
faltante de una auditoría del chest.

El viewer no tiene API: su botón Share guarda un documento (formato v4) en su Firestore y la URL es `<viewer>/<id>`.
Acá se arma ese mismo documento con lo que la auditoría marcó como sin depositar (sin los tolerados) y se sube por la API
REST de Firestore. Los ítems van por el `Index` de ao-bin-dumps (formatted/items.txt), en el mismo commit (`sha`) que el
viewer usa para leerlos. Si madvac cambia el formato o las reglas del Firestore, esto deja de andar (create_link levanta)."""
import os
import re
import time
from typing import Dict, List, Optional, Tuple

import aiohttp

VIEWER_URL = os.getenv("LOOT_VIEWER_URL", "https://loot-logger.ddns.net/ao-loot-logger-viewer")
# Config pública del viewer (está en su JS): proyecto, API key web y la clave que piden sus reglas para escribir.
FIRESTORE_PROJECT = os.getenv("LOOT_VIEWER_FIRESTORE_PROJECT", "ao-loot-logger-eqms")
FIRESTORE_COLLECTION = "eqms-loot-logger"
FIRESTORE_API_KEY = os.getenv("LOOT_VIEWER_API_KEY", "AIzaSyDIS90ggSVvdtIHlMq75Hd21GLRXvSdHhc")
FIRESTORE_WRITE_KEY = os.getenv("LOOT_VIEWER_WRITE_KEY", "Mq75Hd21GLRXvSdHhcAIzaSyDIS90ggSVvdtIHl")
BIN_DUMPS = "ao-data/ao-bin-dumps"
ITEMS_TTL = 6 * 3600                       # cada cuánto se vuelve a mirar el último commit de ao-bin-dumps
FILENAME = "auditoria-smogg.txt"
TIMEOUT = aiohttp.ClientTimeout(total=60)

_ITEM_RE = re.compile(r"^\s*(\d+):\s*(\S+)")
_cache: Dict[str, object] = {"sha": None, "index": {}, "at": 0.0}


def parse_items_txt(text: str) -> Dict[str, str]:
    """formatted/items.txt (`  123: T4_BAG@1   : Nombre`) → {UniqueName: Index}. El Index es el mismo que en items.json."""
    out: Dict[str, str] = {}
    for ln in (text or "").splitlines():
        m = _ITEM_RE.match(ln)
        if m:
            out[m.group(2)] = m.group(1)
    return out


async def items_index(session: aiohttp.ClientSession) -> Tuple[str, Dict[str, str]]:
    """(sha, {UniqueName: Index}) del último commit de ao-bin-dumps, cacheado ITEMS_TTL."""
    if _cache["index"] and time.time() - float(_cache["at"]) < ITEMS_TTL:
        return str(_cache["sha"]), dict(_cache["index"])
    sha = "master"
    try:
        async with session.get(f"https://api.github.com/repos/{BIN_DUMPS}/commits/master", timeout=TIMEOUT,
                               headers={"Accept": "application/vnd.github+json"}) as resp:
            if resp.status == 200:
                sha = (await resp.json()).get("sha") or "master"
    except Exception as exc:
        print(f"lootviewer: no pude leer el último commit de ao-bin-dumps: {exc!r}")
    if sha == "master" and _cache["index"]:                    # GitHub falló: sigo con lo que ya tenía
        return str(_cache["sha"]), dict(_cache["index"])
    async with session.get(f"https://raw.githubusercontent.com/{BIN_DUMPS}/{sha}/formatted/items.txt", timeout=TIMEOUT) as resp:
        resp.raise_for_status()
        index = parse_items_txt(await resp.text())
    if not index:
        raise RuntimeError("ao-bin-dumps devolvió una lista de ítems vacía")
    _cache.update(sha=sha, index=index, at=time.time())
    return sha, dict(index)


def missing_lots(result: dict) -> List[tuple]:
    """[(jugador, guild, Lot)] de lo que se taguea: lotes sin depositar cuyo ítem quedó en `missing` (no en tolerados)."""
    import chestaudit_db as ca
    out = []
    for p in result["players"].values():
        keys = {ca.item_key(m["item"], m["enchant"]) for m in p.missing}
        for lot in p.lots:
            if lot.key in keys:
                out.append((p.name, p.guild, lot))
    out.sort(key=lambda t: (t[2].ts, t[0].casefold()))
    return out


def build_doc(result: dict, sha: str, index: Dict[str, str]) -> Tuple[dict, int]:
    """Documento v4 del viewer (igual que su U4) y cuántos lotes quedaron afuera por no tener Index."""
    rows, skipped = [], 0
    for name, guild, lot in missing_lots(result):
        idx = index.get(lot.item_id) or index.get(lot.item_id.upper())
        if not idx:
            skipped += 1
            continue
        rows.append(";".join(str(v).replace(";", ",") for v in (
            FILENAME, int(lot.ts.timestamp()), "", guild or "", name, idx, int(lot.qty), "", "", lot.from_name or "")))
    doc = {"version": 4, "blockSharing": True, "blockUpload": True, "sha": sha, "filters": "",
           "selectedAlliances": "", "selectedGuilds": "", "files": FILENAME, "showPlayers": {}, "hidePlayers": "",
           "chestLogs": [], "lootLogs": rows}
    return doc, skipped


def _fs_value(v):
    if isinstance(v, bool):
        return {"booleanValue": v}
    if isinstance(v, int):
        return {"integerValue": str(v)}
    if isinstance(v, dict):
        return {"mapValue": {"fields": {k: _fs_value(x) for k, x in v.items()}}}
    if isinstance(v, list):
        return {"arrayValue": {"values": [_fs_value(x) for x in v]}}
    return {"stringValue": str(v)}


def firestore_body(doc: dict) -> dict:
    return {"fields": {k: _fs_value(v) for k, v in {**doc, "writeapiKey": FIRESTORE_WRITE_KEY}.items()}}


async def create_link(session: aiohttp.ClientSession, result: dict) -> Tuple[Optional[str], int, int]:
    """Sube el faltante al viewer. Devuelve (url o None si no falta nada, lotes subidos, lotes sin Index)."""
    if not missing_lots(result):
        return None, 0, 0
    sha, index = await items_index(session)
    doc, skipped = build_doc(result, sha, index)
    if not doc["lootLogs"]:
        return None, 0, skipped
    url = (f"https://firestore.googleapis.com/v1/projects/{FIRESTORE_PROJECT}/databases/(default)/documents/"
           f"{FIRESTORE_COLLECTION}?key={FIRESTORE_API_KEY}")
    async with session.post(url, json=firestore_body(doc), timeout=TIMEOUT) as resp:
        data = await resp.json(content_type=None)
        if resp.status != 200:
            msg = (data or {}).get("error", {}).get("message") if isinstance(data, dict) else None
            raise RuntimeError(f"Firestore {resp.status}: {msg or data}")
    doc_id = str(data.get("name", "")).rsplit("/", 1)[-1]
    if not doc_id:
        raise RuntimeError("Firestore no devolvió el id del documento")
    return f"{VIEWER_URL}/{doc_id}", len(doc["lootLogs"]), skipped
