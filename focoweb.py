"""Tickets de Foco Donor abiertos, vistos desde la web de Smogg.

El bot manda la lista COMPLETA de quién tiene un ticket de Foco Donor abierto (al abrir, al cerrar y al arrancar)
a la función bot_foco_tickets_set de Supabase (migración v19 de la web), con la misma clave que las specs y las CTA:
SMOGG_SPECS_KEY o la cargada con /clave-specs. Sin clave no se manda nada y los tickets en Discord siguen igual.
La web usa la lista para marcar a esos crafters ("tienen foco") y ponerlos primero en "¿Quién puede craftearlo?".
Acá está la parte sin Discord: armar la lista a partir de los topics de los canales."""
from typing import Callable, Dict, Iterable, List, Optional, Tuple

FOCO_TOPIC_PREFIX = "FOCO_DONOR"   # igual que bot.py


def parse_topic(topic: Optional[str]) -> dict:
    """Mismo formato que make_foco_topic de bot.py: FOCO|uid=..|foco=..|items=..|biomas=.."""
    data: dict = {}
    if not topic or not topic.startswith(f"{FOCO_TOPIC_PREFIX}|"):
        return data
    for p in topic.split("|")[1:]:
        if "=" in p:
            k, v = p.split("=", 1)
            data[k.strip()] = v.strip()
    return data


def _split(v: Optional[str]) -> List[str]:
    return [x.strip() for x in (v or "").split(",") if x.strip() and x.strip() != "-"]


def build_tickets(channels: Iterable[Tuple[Optional[str], Optional[str]]],
                  name_of: Callable[[int], Optional[str]]) -> List[Dict[str, str]]:
    """channels: (topic, creado_en ISO) de cada canal de texto. Una entrada por persona (puede tener un ticket por ciudad):
    ítems y biomas juntos, el foco del primer ticket y la fecha del más viejo."""
    out: Dict[str, dict] = {}
    for topic, created in channels:
        info = parse_topic(topic)
        uid = (info.get("uid") or "").strip()
        if not uid.isdigit():
            continue
        t = out.get(uid)
        if t is None:
            t = out[uid] = {"discord_id": uid, "name": (name_of(int(uid)) or "")[:60], "foco": (info.get("foco") or "")[:40],
                            "items": [], "biomes": [], "opened_at": created or ""}
        for it in _split(info.get("items")):
            if it not in t["items"]:
                t["items"].append(it)
        for b in _split(info.get("biomas")):
            if b not in t["biomes"]:
                t["biomes"].append(b)
        if created and (not t["opened_at"] or created < t["opened_at"]):
            t["opened_at"] = created
    return [{**t, "items": ", ".join(t["items"])[:800], "biomes": ", ".join(t["biomes"])[:200]}
            for t in sorted(out.values(), key=lambda x: x["opened_at"] or "")]


def push(tickets: List[Dict[str, str]], key: str):
    """1 pedido a Supabase (RPC bot_foco_tickets_set). Lanza compoweb.WebError si falla."""
    import compoweb
    if not key:
        raise compoweb.WebError("Falta la clave del bot para la web de Smogg (/clave-specs o SMOGG_SPECS_KEY).")
    return compoweb._smogg_post("bot_foco_tickets_set", {"p_key": key, "p_tickets": tickets})
