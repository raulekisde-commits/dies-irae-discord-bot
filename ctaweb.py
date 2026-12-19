"""CTA en la web de Smogg: el bot manda una copia de cada /cta (y /content) con su composición y quién está anotado.

La web solo la muestra (no se puede anotar ni mover gente desde ahí). El dato de verdad sigue en la base del bot.
Se guarda con la función bot_cta_push de Supabase (migración v16 de la web), con la misma clave que las specs:
SMOGG_SPECS_KEY o la cargada con /clave-specs. Sin clave no se manda nada y la CTA en Discord sigue igual.
Acá está la parte sin Discord: leer la CTA de la base del bot y armar lo que se manda."""
import hashlib
import json
import os
import sqlite3
from typing import Dict, Iterable, List, Optional

from dbutil import connect

MAX_SLOTS = 300                  # /reset llega hasta 300 posiciones con !agregarparty (CTA_RESET_MAX_SLOTS del bot)


def _int(v, default: int = 0) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def collect(db_path: str, run_id: int) -> Optional[dict]:
    """Lee la CTA de la base del bot. None si no existe o es de otro tipo (p. ej. 'combatlog')."""
    conn = connect(db_path)
    try:
        run = conn.execute("SELECT * FROM cta_runs WHERE id=?", (run_id,)).fetchone()
        if run is None:
            return None
        run = dict(run)
        if (run.get("kind") or "cta") not in ("cta", "content"):
            return None
        # nick de Albion: el primer personaje vinculado de cada persona (albion_links)
        signups = [dict(r) for r in conn.execute(
            "SELECT s.slot_key, s.user_id, s.chosen_option, s.signed_at, "
            "(SELECT l.char_name FROM albion_links l WHERE l.discord_id = s.user_id ORDER BY l.id LIMIT 1) AS char_name "
            "FROM cta_signups s WHERE s.cta_id=? ORDER BY s.signed_at", (run_id,))]

        def users(table: str) -> List[int]:
            try:
                return [int(r["user_id"]) for r in conn.execute(
                    f"SELECT user_id FROM {table} WHERE cta_id=? ORDER BY added_at, user_id", (run_id,))]
            except sqlite3.OperationalError:
                return []

        bombs, cls = users("cta_bombs"), users("cta_looters")
        # todos los personajes vinculados de cada persona (alters incluidos): la web los usa para saber si alguien
        # que figura conectado con otro personaje está anotado
        alts: Dict[int, List[str]] = {}
        everyone = list(dict.fromkeys([int(s["user_id"]) for s in signups] + bombs + cls))
        if everyone:
            try:
                q = ",".join("?" * len(everyone))
                for r in conn.execute(f"SELECT discord_id, char_name FROM albion_links WHERE discord_id IN ({q}) ORDER BY id", everyone):
                    if r["char_name"]:
                        alts.setdefault(int(r["discord_id"]), []).append(str(r["char_name"])[:40])
            except sqlite3.OperationalError:
                pass
        chars: Dict[int, str] = {}
        extra = bombs + cls
        if extra:
            try:
                q = ",".join("?" * len(extra))
                for r in conn.execute(f"SELECT discord_id, char_name FROM albion_links WHERE discord_id IN ({q}) ORDER BY id DESC", extra):
                    chars[int(r["discord_id"])] = r["char_name"]
            except sqlite3.OperationalError:
                pass
    except sqlite3.OperationalError:
        return None
    finally:
        conn.close()
    return {"run": run, "signups": signups, "bombs": bombs, "cls": cls, "chars": chars, "alts": alts, "split": split_info(db_path, run_id)}


def split_info(db_path: str, run_id: int) -> Optional[dict]:
    """El split que creó esta CTA (si hay): estado, quién está y el enlace al panel. La web lo muestra y pide sacar gente."""
    try:
        import splits_db as sdb
        s = sdb.find_by_cta(db_path, int(run_id))
    except Exception:
        return None
    if s is None:
        return None
    url = (f"https://discord.com/channels/{int(s.guild_id)}/{int(s.channel_id)}/{int(s.message_id)}"
           if s.channel_id and s.message_id else None)
    return {"id": int(s.id), "status": str(s.status), "url": url,
            "people": [str(int(u)) for u in s.people][:MAX_SLOTS],
            "looters": [str(int(lt.user_id)) for lt in s.looters][:MAX_SLOTS]}


def user_ids(raw: dict) -> List[int]:
    """Todas las personas de la CTA (para buscar su nombre en Discord)."""
    out = [int(s["user_id"]) for s in raw["signups"]] + list(raw["bombs"]) + list(raw["cls"])
    return list(dict.fromkeys(out))


def build_payload(raw: dict, guild_id: int, names: Optional[Dict[int, str]] = None) -> dict:
    """Lo que se guarda en la web. Los ids de Discord van como texto (en JavaScript un número tan largo pierde precisión)."""
    names = names or {}
    run = raw["run"]
    try:
        snap = json.loads(run.get("snapshot_json") or "{}")
    except ValueError:
        snap = {}
    ordered = sorted(snap.get("slots") or [], key=lambda s: (_int(s.get("party_no"), 1), _int(s.get("position_no"))))[:MAX_SLOTS]
    slots = [{"n": n, "party": _int(s.get("party_no"), 1), "pos": _int(s.get("position_no")),
              "role": str(s.get("role_name") or "")[:60], "emoji": str(s.get("emoji") or "")[:16]}
             for n, s in enumerate(ordered, start=1)]

    alts = raw.get("alts") or {}

    def person(uid: int, char: Optional[str]) -> dict:
        out = {"discord_id": str(uid), "name": str(names.get(uid) or "")[:40], "char": (char or None)}
        others = [c for c in alts.get(uid, []) if c != char][:5]
        if others:
            out["alts"] = others
        return out

    signups = []
    for s in raw["signups"]:
        p = person(int(s["user_id"]), s.get("char_name"))
        p.update({"slot": str(s["slot_key"]), "option": s.get("chosen_option") or None, "at": s.get("signed_at") or None})
        signups.append(p)
    chars = raw.get("chars") or {}
    status = "open" if run.get("status") == "open" else "closed"
    final = run.get("final_state") if run.get("final_state") in ("finished", "cancelled") else None
    title = run.get("title") or f"{'Contenido' if run.get('kind') == 'content' else 'CTA'} {run.get('composition_name') or ''} #{run['id']}"
    return {
        "guild_id": str(int(guild_id)), "run_id": int(run["id"]), "kind": "content" if run.get("kind") == "content" else "cta",
        "title": str(title)[:120], "composition": str(run.get("composition_name") or "")[:80],
        "status": status, "final_state": final,
        "created_at": run.get("created_at") or None, "closes_at": run.get("closes_at") or None, "closed_at": run.get("closed_at") or None,
        "data": {"slots": slots, "signups": signups,
                 "bombs": [person(u, chars.get(u)) for u in raw["bombs"]],
                 "cls": [person(u, chars.get(u)) for u in raw["cls"]],
                 "builds_url": snap.get("builds_url") or None,
                 "final_at": run.get("final_at") or None,        # cuándo se terminó / canceló (ventana de los conectados)
                 "split": raw.get("split")},                    # split de la CTA (None si todavía no hay)
    }


def payload_hash(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def bot_key(db_path: str) -> str:
    """Misma clave que las specs: SMOGG_SPECS_KEY o la de /clave-specs. "" si no hay."""
    key = (os.getenv("SMOGG_SPECS_KEY") or "").strip()
    if key:
        return key
    try:
        import foco_db
        return (foco_db.get_config(db_path, "specs_key") or "").strip()
    except Exception:
        return ""


def push(payload: dict, key: str):
    """1 pedido a Supabase (RPC bot_cta_push). Lanza compoweb.WebError si falla."""
    import compoweb
    if not key:
        raise compoweb.WebError("Falta la clave del bot para la web de Smogg (/clave-specs o SMOGG_SPECS_KEY).")
    return compoweb._smogg_post("bot_cta_push", {"p_key": key, "p_payload": payload})


LOOT_WAIT_SECONDS = 240          # al terminar la CTA se espera esto para que lleguen los últimos lotes del recolector


def fetch_loot(guild_id: int, run_id: int, key: str) -> dict:
    """RPC bot_cta_loot_get (migración v22 de la web): mezcla los logs de loot de la CTA. Lanza compoweb.WebError si falla."""
    import compoweb
    if not key:
        raise compoweb.WebError("Falta la clave del bot para la web de Smogg (/clave-specs o SMOGG_SPECS_KEY).")
    return compoweb._smogg_post("bot_cta_loot_get", {"p_key": key, "p_guild": str(int(guild_id)), "p_run": int(run_id)}, timeout=60)


def loot_summary(res, run_id: int) -> Optional[tuple]:
    """(texto del archivo, resumen) o None si no hay loot para subir."""
    if not isinstance(res, dict) or not str(res.get("txt") or "").strip():
        return None
    lines, dups, ups = _int(res.get("lines")), _int(res.get("dups")), _int(res.get("uploaders"))
    note = (f"📦 **Loot de la CTA #{run_id}**: {lines} líneas · {dups} duplicadas descartadas · "
            f"{ups} {'persona aportó' if ups == 1 else 'personas aportaron'} su log.")
    return str(res["txt"]), note
