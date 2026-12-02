"""Sistema de CTA de Smogg: composiciones (/compo), /cta, /content, /cta-admin, paneles, hilos, Bomb y combatlog.

Las composiciones, CTA y reservas se guardan en SQLite usando la base del bot.

bot.py lo carga con `cta.setup(bot, ...)` y usa solo lo que importa explícitamente de acá
(vistas persistentes, el housekeeping y los manejadores de mensajes de los hilos).
"""
import asyncio
import io
import os
import re
import sqlite3
import time
from datetime import datetime, timezone, timedelta
from typing import Optional

import discord
from discord import app_commands
from discord.ext import tasks

import botsettings as bs
import mainrole_db as _mrdb_recruit
import permisos
from permisos import CALLER_ROLE_ID, CONTENT_CREATOR_ROLE_ID, COUNCIL_ROLE_ID
from permisos import can_upload_logs, is_council_or_admin, is_cta_manager, is_staff_or_council

# ---------- Lo que pone bot.py al llamar a setup() ----------
bot = None
DB_PATH: Optional[str] = None
GUILD_ID: Optional[int] = None
GUILD_OBJ = None
db_execute = db_fetchall = db_ensure_column = send_log = None

FLEX_ROLE_ID = 1558522576743964762                # puede anotarse en cualquier posición de una CTA, sin importar los roles pedidos

import json
import copy
import contextlib
import ctautil as cu
CONTENT_CHANNEL_ID = int(os.getenv("CONTENT_CHANNEL_ID", "0")) or cu.CTA_CHANNEL_ID      # canal donde se publica /content (por defecto, el de CTA)
bs.register("cta", "Canal de CTA", cu.CTA_CHANNEL_ID, "Acá se publican las CTA (/cta)")
bs.register("content", "Canal de content", lambda: CONTENT_CHANNEL_ID if CONTENT_CHANNEL_ID != cu.CTA_CHANNEL_ID else bs.get("cta"),
            "Acá se publican los /content (si no se elige, el mismo de CTA)")
import ctavoice as cv

CTA_EMOJIS_DEFAULT = {
    "Golem": "🔨", "Heavy Mace": "🛡️", "Monarch": "🛡️", "GA": "🛡️",
    "Carving": "🔮", "Shadowcaller": "🔮", "Rootbound": "🔮", "Locus": "🔮",
    "Hallow Fall": "✨", "Exalted": "✨", "1h Nature": "✨", "Longbow": "🏹",
    "Spiked": "🐻", "Realmbraker": "✨", "Dawnsong": "🏹", "HoJ": "🛡️",
}
CTA_BRAWL_SLOTS = [
    (1, "Golem"), (2, "Heavy Mace"), (3, "Monarch"), (4, "GA"),
    (5, "Carving"), (6, "Shadowcaller"), (7, "Rootbound"), (8, "Locus"),
    (9, "Hallow Fall"), (10, "Hallow Fall"), (11, "Exalted"), (12, "1h Nature"),
    (13, "Longbow"), (14, "Longbow"), (15, "Longbow"), (16, "Longbow"),
    (17, "Spiked"), (18, "Realmbraker"), (19, "Dawnsong"), (20, "HoJ"),
]


def cta_slot_label(s: dict) -> str:
    """Nombre de la posición, con emoji solo si la composición tiene uno cargado a mano."""
    emoji = (s.get("emoji") or "").strip()
    return f"{emoji} {s['role_name']}" if emoji else str(s["role_name"])


def cta_db_init():
    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS cta_compositions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id INTEGER NOT NULL,
            name TEXT NOT NULL COLLATE NOCASE,
            created_by INTEGER NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(guild_id, name)
        );
        CREATE TABLE IF NOT EXISTS cta_slots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            composition_id INTEGER NOT NULL,
            party_no INTEGER NOT NULL DEFAULT 1,
            position_no INTEGER NOT NULL,
            role_name TEXT NOT NULL,
            emoji TEXT NOT NULL DEFAULT '',
            access_mode TEXT NOT NULL DEFAULT 'any',
            role_ids_json TEXT NOT NULL DEFAULT '[]',
            access_match TEXT NOT NULL DEFAULT 'any',
            UNIQUE(composition_id, party_no, position_no),
            FOREIGN KEY(composition_id) REFERENCES cta_compositions(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS cta_party_access (
            composition_id INTEGER NOT NULL,
            party_no INTEGER NOT NULL,
            access_mode TEXT NOT NULL DEFAULT 'any',
            role_ids_json TEXT NOT NULL DEFAULT '[]',
            access_match TEXT NOT NULL DEFAULT 'any',
            PRIMARY KEY(composition_id, party_no),
            FOREIGN KEY(composition_id) REFERENCES cta_compositions(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS cta_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id INTEGER NOT NULL,
            composition_id INTEGER,
            composition_name TEXT NOT NULL,
            snapshot_json TEXT NOT NULL,
            channel_id INTEGER NOT NULL,
            message_id INTEGER,
            thread_id INTEGER,
            created_by INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            closes_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            closed_at TEXT,
            FOREIGN KEY(composition_id) REFERENCES cta_compositions(id) ON DELETE SET NULL
        );
        CREATE TABLE IF NOT EXISTS cta_signups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cta_id INTEGER NOT NULL,
            slot_key TEXT NOT NULL,
            user_id INTEGER NOT NULL,
            assigned_by INTEGER,
            override_reason TEXT,
            signed_at TEXT NOT NULL,
            UNIQUE(cta_id, slot_key),
            UNIQUE(cta_id, user_id),
            FOREIGN KEY(cta_id) REFERENCES cta_runs(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS cta_audit (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id INTEGER NOT NULL,
            cta_id INTEGER,
            actor_id INTEGER NOT NULL,
            action TEXT NOT NULL,
            details TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS cta_settings (
            guild_id INTEGER PRIMARY KEY,
            channel_id INTEGER
        );
        CREATE INDEX IF NOT EXISTS idx_cta_runs_status ON cta_runs(guild_id, status, closes_at);
        CREATE INDEX IF NOT EXISTS idx_cta_signups_cta ON cta_signups(cta_id);
        CREATE INDEX IF NOT EXISTS idx_cta_runs_thread ON cta_runs(thread_id);
        CREATE TABLE IF NOT EXISTS cta_slot_options (
            slot_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            PRIMARY KEY (slot_id, name)
        );
        """)
        # Migración aditiva: ids de los mensajes del tablero en el hilo de cada CTA.
        db_ensure_column(conn, "cta_runs", "board_message_ids_json", "TEXT NOT NULL DEFAULT '[]'")
        db_ensure_column(conn, "cta_runs", "panel_extra_ids_json", "TEXT NOT NULL DEFAULT '[]'")
        # /cta nuevas: primer mensaje del panel (solo lista). message_id pasa a ser el 2.º, con botones e hilo. NULL = CTA vieja.
        db_ensure_column(conn, "cta_runs", "panel_head_id", "INTEGER")
        db_ensure_column(conn, "cta_compositions", "builds_url", "TEXT")
        db_ensure_column(conn, "cta_compositions", "legacy_first", "INTEGER NOT NULL DEFAULT 0")
        # Rol creado al cerrar la CTA: NULL = pendiente, -1 = en proceso, 0 = no se pudo, otro = id del rol.
        db_ensure_column(conn, "cta_runs", "role_id", "INTEGER")
        # Posición con varias opciones («GALATINAS / Spiked off cd»): cuál eligió el anotado (NULL = sin elegir).
        db_ensure_column(conn, "cta_signups", "chosen_option", "TEXT")
        # Composiciones «track»: al cerrar la inscripción generan un split (/split) en vez de crear un rol.
        db_ensure_column(conn, "cta_compositions", "track", "INTEGER NOT NULL DEFAULT 0")
        db_ensure_column(conn, "cta_compositions", "ava", "INTEGER NOT NULL DEFAULT 0")     # 1 = el split de esta composición es un split-ava
        db_ensure_column(conn, "cta_compositions", "content", "INTEGER NOT NULL DEFAULT 0") # 1 = composición para /content
        db_ensure_column(conn, "cta_runs", "kind", "TEXT NOT NULL DEFAULT 'cta'")           # 'cta' | 'content' (/content: sin Bomb ni tareas de combatlog)  · 'combatlog' (/cta-admin combatlog)
        db_ensure_column(conn, "cta_runs", "track", "INTEGER NOT NULL DEFAULT 0")
        db_ensure_column(conn, "cta_runs", "tab", "TEXT")
        db_ensure_column(conn, "cta_runs", "city", "TEXT")
        # Split de la CTA track: NULL = pendiente, -1 = en proceso, 0 = no se pudo crear, otro = no usado (el split guarda source_cta_id).
        db_ensure_column(conn, "cta_runs", "split_state", "INTEGER")
        # El ⚔️ era el emoji automático: ya no se agrega, así que se limpia de las posiciones existentes.
        conn.execute("UPDATE cta_slots SET emoji='' WHERE emoji='⚔️' OR emoji='⚔'")
        # Las restricciones por rol ahora son siempre «alcanza con tener el rol»: se unifica lo guardado.
        conn.execute("UPDATE cta_slots SET access_match='any' WHERE access_match<>'any'")
        conn.execute("UPDATE cta_party_access SET access_match='any' WHERE access_match<>'any'")
        # Título de cada CTA (hora redonda UTC o el que se indicó). Todas las CTA son «track».
        db_ensure_column(conn, "cta_runs", "title", "TEXT")
        # Estado final de la CTA: NULL = en curso · 'finished' (botón Cerrar CTA) · 'cancelled' (botón Cancelar CTA).
        db_ensure_column(conn, "cta_runs", "final_state", "TEXT")
        db_ensure_column(conn, "cta_runs", "final_by", "INTEGER")
        db_ensure_column(conn, "cta_runs", "final_at", "TEXT")
        db_ensure_column(conn, "cta_runs", "stats_channel_id", "INTEGER")
        db_ensure_column(conn, "cta_runs", "stats_message_id", "INTEGER")
        db_ensure_column(conn, "cta_runs", "stats_thread_id", "INTEGER")
        db_ensure_column(conn, "cta_runs", "bomb_channel_id", "INTEGER")
        db_ensure_column(conn, "cta_runs", "bomb_message_id", "INTEGER")
        db_ensure_column(conn, "cta_runs", "bomb_thread_id", "INTEGER")
        db_ensure_column(conn, "cta_runs", "combatlog_channel_id", "INTEGER")
        db_ensure_column(conn, "cta_runs", "combatlog_message_id", "INTEGER")
        db_ensure_column(conn, "cta_runs", "combatlog_thread_id", "INTEGER")
        db_ensure_column(conn, "cta_runs", "combatlog_priv_message_id", "INTEGER")   # copia del panel en el canal privado (solo administración)
        db_ensure_column(conn, "cta_runs", "combatlog_priv_thread_id", "INTEGER")    # hilo privado donde llegan los archivos
        db_ensure_column(conn, "cta_runs", "stats_state", "INTEGER")        # NULL = sin crear; -1 = creándose; 1 = creado
        # Cada posición pide exactamente UN rol de juego: si tenía varios queda el primero (las que no tienen ninguno se marcan en /compo ver).
        for row in conn.execute("SELECT id, role_ids_json FROM cta_slots").fetchall():
            new_ids, changed = cu.migrate_role_ids(row[1])
            if changed:
                conn.execute("UPDATE cta_slots SET role_ids_json=?, access_mode='roles' WHERE id=?", (new_ids, row[0]))
        conn.commit()
    cu.init_schedule(DB_PATH)
    cu.init_positions(DB_PATH)
    cu.bomb_migrate_old(DB_PATH)


# cta_db_init() necesita la base: lo llama setup()


def cta_now_iso():
    return datetime.now(timezone.utc).isoformat()


def cta_audit(guild_id: int, actor_id: int, action: str, cta_id=None, details=""):
    db_execute("INSERT INTO cta_audit(guild_id, cta_id, actor_id, action, details, created_at) VALUES (?, ?, ?, ?, ?, ?)",
               (guild_id, cta_id, actor_id, action, str(details)[:1500], cta_now_iso()))


def cta_get_composition(guild_id: int, name: str):
    rows = db_fetchall("SELECT * FROM cta_compositions WHERE guild_id=? AND name=? COLLATE NOCASE", (guild_id, name.strip()))
    if not rows:
        return None
    comp = dict(rows[0])
    comp["slots"] = [dict(r) for r in db_fetchall("SELECT * FROM cta_slots WHERE composition_id=? ORDER BY party_no, position_no", (comp["id"],))]
    for slot in comp["slots"]:
        slot["role_ids"] = json.loads(slot.pop("role_ids_json", "[]"))
    return comp


CTA_SLOT_NAME_MAX = 80


def cta_slot_options(slot_id: int) -> list:
    """Opciones extra que se le agregaron a mano a una posición (ej. «Spiked off cd» en una de GALATINAS)."""
    return [r["name"] for r in db_fetchall("SELECT name FROM cta_slot_options WHERE slot_id=? ORDER BY rowid", (slot_id,))]


def cta_name_parts(name: str) -> list:
    return [x.strip() for x in (name or "").split(" / ") if x.strip()]


def cta_name_with_options(base: str, options: list) -> str:
    """«GALATINAS» + [«Spiked off cd»] -> «GALATINAS / Spiked off cd» (sin repetir)."""
    parts = cta_name_parts(base)
    low = {x.casefold() for x in parts}
    for o in options:
        if o.casefold() not in low:
            parts.append(o)
            low.add(o.casefold())
    return " / ".join(parts)[:CTA_SLOT_NAME_MAX]


def cta_add_slot_option(composition_id: int, slot_id: int, name: str) -> Optional[str]:
    """Agrega la opción a la posición (nombre y registro, para que /compo actualizar no la pierda). Devuelve el nombre nuevo o None si no existe."""
    with db_immediate() as conn:
        row = conn.execute("SELECT role_name FROM cta_slots WHERE id=? AND composition_id=?", (slot_id, composition_id)).fetchone()
        if not row:
            return None
        if not conn.execute("SELECT 1 FROM cta_slot_options WHERE slot_id=? AND name=? COLLATE NOCASE", (slot_id, name)).fetchone():
            conn.execute("INSERT INTO cta_slot_options(slot_id,name) VALUES (?,?)", (slot_id, name))
        new = cta_name_with_options(row[0], [name])
        conn.execute("UPDATE cta_slots SET role_name=? WHERE id=?", (new, slot_id))
        conn.execute("UPDATE cta_compositions SET updated_at=? WHERE id=?", (cta_now_iso(), composition_id))
        return new


def cta_remove_slot_option(composition_id: int, slot_id: int, name: str) -> Optional[str]:
    with db_immediate() as conn:
        row = conn.execute("SELECT role_name FROM cta_slots WHERE id=? AND composition_id=?", (slot_id, composition_id)).fetchone()
        if not row:
            return None
        conn.execute("DELETE FROM cta_slot_options WHERE slot_id=? AND name=? COLLATE NOCASE", (slot_id, name))
        parts = cta_name_parts(row[0])
        rest = [x for x in parts if x.casefold() != name.casefold()] or parts
        new = " / ".join(rest)
        conn.execute("UPDATE cta_slots SET role_name=? WHERE id=?", (new, slot_id))
        conn.execute("UPDATE cta_compositions SET updated_at=? WHERE id=?", (cta_now_iso(), composition_id))
        return new


def cta_defs_with_options(comp: dict, defs: list) -> list:
    """/compo actualizar: a cada posición que viene de la web le vuelve a sumar las opciones agregadas a mano."""
    ids = {(int(x["party_no"]), int(x["position_no"])): int(x["id"]) for x in comp["slots"]}
    out = []
    for d in defs:
        sid = ids.get((d["party_no"], d["position_no"]))
        opts = cta_slot_options(sid) if sid else []
        out.append(dict(d, role_name=cta_name_with_options(d["role_name"], opts)) if opts else d)
    return out


def cta_ensure_brawl(guild_id: int, creator_id: int):
    if cta_get_composition(guild_id, "brawl"):
        return
    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        cur = conn.execute("INSERT OR IGNORE INTO cta_compositions(guild_id,name,created_by,updated_at) VALUES (?,?,?,?)",
                           (guild_id, "brawl", creator_id, cta_now_iso()))
        row = conn.execute("SELECT id FROM cta_compositions WHERE guild_id=? AND name='brawl' COLLATE NOCASE", (guild_id,)).fetchone()
        if not row:
            return
        cid = row[0]
        for pos, role_name in CTA_BRAWL_SLOTS:
            conn.execute("INSERT OR IGNORE INTO cta_slots(composition_id,party_no,position_no,role_name,emoji) VALUES (?,?,?,?,?)",
                         (cid, 1, pos, role_name, ""))
        conn.commit()


def cta_slot_key(slot: dict) -> str:
    return f"{int(slot['party_no'])}:{int(slot['position_no'])}"


def cta_is_content(run_id: int) -> bool:
    rows = db_fetchall("SELECT kind FROM cta_runs WHERE id=?", (run_id,))
    return bool(rows) and rows[0]["kind"] == "content"


def cta_run_get(run_id: int):
    rows = db_fetchall("SELECT * FROM cta_runs WHERE id=?", (run_id,))
    return dict(rows[0]) if rows else None


def cta_get_signups(run_id: int):
    return [dict(r) for r in db_fetchall("SELECT * FROM cta_signups WHERE cta_id=? ORDER BY signed_at", (run_id,))]


def cta_user_has_role(member: discord.Member, role_ids: list[int], mode: str) -> bool:
    member_roles = {r.id for r in member.roles}
    required = {int(x) for x in role_ids}
    if not required:
        return True
    return bool(required & member_roles)      # alcanza con tener uno de los roles pedidos


CTA_LEGACY_ROLE_ID = permisos.LEGACY_ROLE_ID
CTA_LEGACY_MINUTES = 5


def cta_legacy_window_end(run: dict, snapshot: dict):
    """Fin de la ventana en que la Party 1 es solo para Legacy. None si la composición no tiene la opción."""
    if not snapshot.get("legacy_first"):
        return None
    return _cta_parse_dt(run["created_at"]) + timedelta(minutes=CTA_LEGACY_MINUTES)


CTA_CORE_ROLE_ID = 1576753807914705078
CTA_CORE_PARTIES = (1, 2)


def cta_core_error(member, slot: dict, snapshot: dict, run: dict) -> Optional[str]:
    """/cta: la Party 1 y 2 son solo para el rol Core (además del rol que pide cada posición) hasta que se use «!liberar1y2»."""
    if run.get("kind") == "content" or not snapshot.get("core_p12") or int(slot["party_no"]) not in CTA_CORE_PARTIES:
        return None
    if any(r.id == CTA_CORE_ROLE_ID for r in getattr(member, "roles", [])):
        return None
    return (f"🔒 La **Party 1 y 2** son solo para <@&{CTA_CORE_ROLE_ID}>. Anotate en otra party "
            f"(el Staff las puede abrir con `!liberar1y2`).")


cta_legacy_tasks: set = set()


async def cta_legacy_refresh_later(run_id: int, delay: float):
    """Cuando termina la ventana Legacy, actualiza el panel para sacar el aviso."""
    try:
        await asyncio.sleep(delay)
        run = cta_run_get(run_id)
        if run and run["status"] == "open":
            await cta_refresh_panel(bot, run_id)
    except Exception as exc:
        print(f"CTA #{run_id}: no pude actualizar el panel al terminar la ventana Legacy: {exc}")


def cta_legacy_error(member, slot: dict, snapshot: dict, run: dict, now: Optional[datetime] = None) -> Optional[str]:
    """Primeros minutos de la CTA: la Party 1 es solo para el rol Legacy (se suma a los demás permisos)."""
    if run.get("kind") == "content":                   # /content: cualquiera se anota, sin importar el rol
        return None
    end = cta_legacy_window_end(run, snapshot)
    if end is None or int(slot["party_no"]) != 1:
        return None
    now = now or datetime.now(timezone.utc)
    if now >= end:
        return None
    if any(r.id == CTA_LEGACY_ROLE_ID for r in getattr(member, "roles", [])):
        return None
    return (f"⏳ Durante los primeros {CTA_LEGACY_MINUTES} minutos la **Party 1** es solo para <@&{CTA_LEGACY_ROLE_ID}>. "
            f"Se abre para todos <t:{int(end.timestamp())}:R>. Mientras tanto podés anotarte en las otras parties.")


def cta_word(run: Optional[dict]) -> str:
    """Cómo se nombra al evento: un /content es un «Contenido», no una CTA."""
    return "Contenido" if run and run.get("kind") == "content" else "CTA"


def cta_run_title(run: dict) -> str:
    return (run.get("title") or f"{cta_word(run)} {run['composition_name']} #{run['id']}")


def cta_access_error(member: discord.Member, slot: dict, guild: discord.Guild, run_id: Optional[int] = None) -> Optional[str]:
    """Cada posición pide un único rol de juego. Flex ignora el permiso (la posición igual cuenta con su rol).
    Con run_id: si ese rol se liberó con «!libre» en la CTA, cualquiera puede anotarse."""
    if run_id is not None and cta_is_content(int(run_id)):    # /content: cualquiera se anota, sin importar el rol
        return None
    missing = cu.access_missing_role([r.id for r in member.roles], slot.get("role_ids", []), FLEX_ROLE_ID)
    if missing is None or (run_id is not None and missing in cu.role_free(DB_PATH, int(run_id))):
        return None
    role = guild.get_role(missing)
    name = role.mention if role else f"rol eliminado ({missing})"
    return f"No podés anotarte en esta posición: necesitás el rol {name}."


CTA_BUILDS_URL_MAX = 500


def cta_clean_builds_url(text: Optional[str]) -> Optional[str]:
    """Valida el link de builds. Vacío -> None (quitar el link). Lanza ValueError si no sirve."""
    t = (text or "").strip().strip("<>").strip()
    if not t or t.casefold() in {"quitar", "borrar", "ninguno", "none", "-"}:
        return None
    if len(t) > CTA_BUILDS_URL_MAX:
        raise ValueError(f"El link es demasiado largo (máximo {CTA_BUILDS_URL_MAX} caracteres).")
    if re.search(r"\s", t) or not re.fullmatch(r"https?://[^\s/$.?#][^\s]*\.[^\s]+", t, re.I):
        raise ValueError("El link no es válido. Tiene que empezar con `https://` y no llevar espacios. Ej: `https://mi-web.com/builds`")
    return t.replace("(", "%28").replace(")", "%29")


def cta_snapshot_from_comp(comp: dict):
    party_rows = db_fetchall("SELECT party_no, access_mode, role_ids_json, access_match FROM cta_party_access WHERE composition_id=?", (comp["id"],))
    party_access = {int(r["party_no"]): {"mode": r["access_mode"], "role_ids": json.loads(r["role_ids_json"] or "[]"), "match": r["access_match"]} for r in party_rows}
    slots = []
    for s in comp["slots"]:
        slots.append({
            "party_no": int(s["party_no"]), "position_no": int(s["position_no"]),
            "role_name": s["role_name"], "emoji": s["emoji"],
            "access_mode": s.get("access_mode", "any"), "role_ids": s.get("role_ids", []),
            "access_match": s.get("access_match", "any"),
            "party_access": party_access.get(int(s["party_no"]), {"mode": "any", "role_ids": [], "match": "any"})
        })
    return {"name": comp["name"], "slots": slots, "party_access": party_access, "builds_url": comp.get("builds_url") or None,
            "legacy_first": bool(comp.get("legacy_first")), "ava": bool(comp.get("ava"))}


# ================== CTA: reglas, numeración global y tablero en el hilo ==================
CTA_MIN_MINUTES = 10
CTA_DEFAULT_MINUTES = 40
CTA_MAX_MINUTES = 23 * 60 + 59
CTA_MAX_SLOTS = 250
CTA_PANEL_MESSAGES = 3           # /cta reserva 3 mensajes seguidos (panel + 2) para que la lista larga no quede debajo de otros mensajes
CTA_EMPTY_MSG = "\u200b"         # contenido de un mensaje reservado que todavía no se usa
CTA_BOARD_CHAR_BUDGET = 5200      # el límite de Discord es 6000 caracteres de embeds por mensaje
CTA_NAME_RE = re.compile(r"[\w -]{2,40}", re.UNICODE)
CTA_LEAVE_WORDS = {"salir", "cancelar", "baja", "liberar", "-"}
CTA_NO_PINGS = discord.AllowedMentions.none()


def cta_duration_help() -> str:
    return (f"Usá `HH:MM` (por ejemplo `00:{CTA_DEFAULT_MINUTES}`) o solo minutos "
            f"(por ejemplo `{CTA_DEFAULT_MINUTES}`, `45m` o `1h30`). Mínimo {CTA_MIN_MINUTES} minutos.")


def cta_parse_duration(text: Optional[str]) -> int:
    """Convierte el texto del comando en minutos.

    Sin texto devuelve la duración predeterminada (40 min). Lanza ValueError con un mensaje
    listo para mostrar al usuario si el formato es inválido o si es menor al mínimo (10 min)."""
    if text is None or not str(text).strip():
        return CTA_DEFAULT_MINUTES
    t = str(text).strip().lower()
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", t)
    if m:
        hours, minutes = int(m.group(1)), int(m.group(2))
        if minutes > 59:
            raise ValueError("Los minutos van de 00 a 59. " + cta_duration_help())
    else:
        m = re.fullmatch(r"(?:(\d{1,2})\s*h(?:s|oras?)?)?\s*(?:(\d{1,4})\s*(?:m|min|mins|minutos?)?)?", t)
        if not m or not (m.group(1) or m.group(2)):
            raise ValueError("No entendí la duración. " + cta_duration_help())
        hours, minutes = int(m.group(1) or 0), int(m.group(2) or 0)
    total = hours * 60 + minutes
    if total < CTA_MIN_MINUTES:
        raise ValueError(f"La duración mínima es de {CTA_MIN_MINUTES} minutos. " + cta_duration_help())
    if total > CTA_MAX_MINUTES:
        raise ValueError("La duración máxima es de 23:59. " + cta_duration_help())
    return total


def cta_number_slots(slots) -> list:
    """Numeración global: devuelve [(número, slot)] correlativo entre todas las parties.

    Se calcula siempre a partir de la composición real, ordenando por party y posición, así que
    no hay huecos ni repetidos aunque las parties tengan cantidades distintas de posiciones."""
    ordered = sorted(slots, key=lambda s: (int(s["party_no"]), int(s["position_no"])))
    return [(i, s) for i, s in enumerate(ordered, start=1)]


def cta_slot_by_number(slots, number: int):
    for n, s in cta_number_slots(slots):
        if n == number:
            return s
    return None


def cta_number_of_slot_key(slots, slot_key: str) -> Optional[int]:
    for n, s in cta_number_slots(slots):
        if cta_slot_key(s) == slot_key:
            return n
    return None


def cta_parse_thread_command(text: Optional[str]):
    """Interpreta lo que se escribe en el hilo.

    `21` o `#21` -> ("join", 21) · `-21` -> ("leave", 21) · `salir` / `cancelar` / `-` -> ("leave", None)
    · otro texto -> None."""
    t = (text or "").strip().lower()
    if not t:
        return None
    m = re.fullmatch(r"#?\s*(\d{1,3})", t)
    if m:
        return ("join", int(m.group(1)))
    m = re.fullmatch(r"[-−–]\s*#?\s*(\d{1,3})", t)
    if m:
        return ("leave", int(m.group(1)))
    if t in CTA_LEAVE_WORDS:
        return ("leave", None)
    return None


def _cta_parse_dt(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


@contextlib.contextmanager
def db_immediate():
    """Transacción SQLite con bloqueo de escritura inmediato (evita carreras entre inscripciones)."""
    conn = sqlite3.connect(DB_PATH, timeout=30, isolation_level=None)
    try:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("BEGIN IMMEDIATE")
        try:
            yield conn
            conn.execute("COMMIT")
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
    finally:
        conn.close()


def cta_try_signup(run_id: int, user_id: int, slot_key: str):
    """Anota o mueve a un jugador de forma atómica. Devuelve (código, dato).

    Códigos: closed · same · occupied(id del ocupante) · locked(clave actual) · moved(clave anterior) · joined."""
    with db_immediate() as conn:
        run = conn.execute("SELECT status, closes_at FROM cta_runs WHERE id=?", (run_id,)).fetchone()
        if not run or run[0] != "open" or _cta_parse_dt(run[1]) <= datetime.now(timezone.utc):
            return ("closed", None)
        existing = conn.execute("SELECT slot_key, assigned_by FROM cta_signups WHERE cta_id=? AND user_id=?",
                                (run_id, user_id)).fetchone()
        if existing and existing[0] == slot_key:
            return ("same", None)
        occupant = conn.execute("SELECT user_id FROM cta_signups WHERE cta_id=? AND slot_key=?",
                                (run_id, slot_key)).fetchone()
        if occupant:
            return ("occupied", int(occupant[0]))
        if existing:
            if existing[1] is not None:
                return ("locked", existing[0])
            conn.execute("UPDATE cta_signups SET slot_key=?, signed_at=?, chosen_option=NULL WHERE cta_id=? AND user_id=?",
                         (slot_key, cta_now_iso(), run_id, user_id))
            return ("moved", existing[0])
        conn.execute("INSERT INTO cta_signups(cta_id,slot_key,user_id,signed_at) VALUES (?,?,?,?)",
                     (run_id, slot_key, user_id, cta_now_iso()))
        return ("joined", None)


def cta_try_leave(run_id: int, user_id: int):
    """Libera la plaza del jugador. Devuelve (código, clave): closed · none · left."""
    with db_immediate() as conn:
        run = conn.execute("SELECT status, closes_at FROM cta_runs WHERE id=?", (run_id,)).fetchone()
        if not run or run[0] != "open" or _cta_parse_dt(run[1]) <= datetime.now(timezone.utc):
            return ("closed", None)
        existing = conn.execute("SELECT slot_key FROM cta_signups WHERE cta_id=? AND user_id=?",
                                (run_id, user_id)).fetchone()
        if not existing:
            return ("none", None)
        conn.execute("DELETE FROM cta_signups WHERE cta_id=? AND user_id=?", (run_id, user_id))
        return ("left", existing[0])


def cta_set_party_roles(composition_id: int, party_no: int, role_ids: list):
    """Rol general de una party: sin ese rol nadie puede anotarse en ninguna posición de la party
    (además de los roles propios de cada posición). Lista vacía = party abierta."""
    db_execute("INSERT INTO cta_party_access(composition_id,party_no,access_mode,role_ids_json,access_match) VALUES (?,?,?,?,'any') "
               "ON CONFLICT(composition_id,party_no) DO UPDATE SET access_mode=excluded.access_mode, role_ids_json=excluded.role_ids_json, access_match='any'",
               (composition_id, party_no, "roles" if role_ids else "any", json.dumps([str(r) for r in role_ids])))
    db_execute("UPDATE cta_compositions SET updated_at=? WHERE id=?", (cta_now_iso(), composition_id))


def cta_is_organizer(member) -> bool:
    """Staff / reclutadores / quien gestiona el servidor (mismo criterio que /cta-admin asignar)."""
    perms = getattr(member, "guild_permissions", None)
    return is_cta_manager(member)


def cta_staff_assign(run_id: int, target_id: int, slot_key: str, actor_id: int):
    """El Staff pone a un jugador en una posición (o lo mueve si ya estaba en otra). Devuelve (código, dato):
    closed · same · occupied(id del ocupante) · moved(clave anterior) · assigned."""
    with db_immediate() as conn:
        run = conn.execute("SELECT status, closes_at FROM cta_runs WHERE id=?", (run_id,)).fetchone()
        if not run or run[0] != "open" or _cta_parse_dt(run[1]) <= datetime.now(timezone.utc):
            return ("closed", None)
        existing = conn.execute("SELECT slot_key FROM cta_signups WHERE cta_id=? AND user_id=?", (run_id, target_id)).fetchone()
        if existing and existing[0] == slot_key:
            return ("same", None)
        occupant = conn.execute("SELECT user_id FROM cta_signups WHERE cta_id=? AND slot_key=?", (run_id, slot_key)).fetchone()
        if occupant:
            return ("occupied", int(occupant[0]))
        if existing:
            conn.execute("UPDATE cta_signups SET slot_key=?, assigned_by=?, signed_at=?, chosen_option=NULL WHERE cta_id=? AND user_id=?",
                         (slot_key, actor_id, cta_now_iso(), run_id, target_id))
            return ("moved", existing[0])
        conn.execute("INSERT INTO cta_signups(cta_id,slot_key,user_id,assigned_by,signed_at) VALUES (?,?,?,?,?)",
                     (run_id, slot_key, target_id, actor_id, cta_now_iso()))
        return ("assigned", None)


def cta_release_slot(run_id: int, slot_key: str, only_user: Optional[int] = None):
    """Libera una posición por su clave. Con only_user, solo si la ocupa esa persona.
    Devuelve (código, dato): closed · empty · other(id del ocupante) · removed(id del jugador sacado)."""
    with db_immediate() as conn:
        run = conn.execute("SELECT status, closes_at FROM cta_runs WHERE id=?", (run_id,)).fetchone()
        if not run or run[0] != "open" or _cta_parse_dt(run[1]) <= datetime.now(timezone.utc):
            return ("closed", None)
        occupant = conn.execute("SELECT user_id FROM cta_signups WHERE cta_id=? AND slot_key=?", (run_id, slot_key)).fetchone()
        if not occupant:
            return ("empty", None)
        uid = int(occupant[0])
        if only_user is not None and uid != only_user:
            return ("other", uid)
        conn.execute("DELETE FROM cta_signups WHERE cta_id=? AND slot_key=?", (run_id, slot_key))
        return ("removed", uid)


def cta_slot_restricted(slot: dict) -> bool:
    return cu.required_role(slot.get("role_ids")) is not None


def cta_party_specs(slots, assigned: Optional[dict] = None, show_roles: bool = False, color=None, locks: bool = True,
                    choices: Optional[dict] = None) -> list:
    """Genera una lista de 'specs' (título + descripción) por party, con numeración global.

    Si `assigned` es un dict slot_key -> user_id se muestra quién ocupa cada posición."""
    by_party: dict = {}
    for n, s in cta_number_slots(slots):
        by_party.setdefault(int(s["party_no"]), []).append((n, s))
    specs = []
    for party_no in sorted(by_party):
        items = by_party[party_no]
        first, last = items[0][0], items[-1][0]
        lines = []
        for n, s in items:
            mark = " 🔒" if locks and cta_slot_restricted(s) else ""          # /content: sin 🔒 (no pide roles)
            extra = ""
            if show_roles:
                rid = cu.required_role(s.get("role_ids"))
                extra = f" · <@&{rid}>" if rid else " · ⚠️ sin rol (editala con /compo editar)"
            if assigned is not None:
                uid = assigned.get(cta_slot_key(s))
                who = f"<@{uid}>" if uid else "*libre*"
                pick = (choices or {}).get(cta_slot_key(s)) if uid else None      # opción elegida en una posición con varias
                label = cta_slot_label(dict(s, role_name=pick)) if pick else cta_slot_label(s)
                lines.append(f"**{n}.** {label} — {who}{mark}")
            else:
                lines.append(f"**{n}.** {cta_slot_label(s)}{mark}{extra}")
        label = f"PARTY {party_no} · posiciones {first}–{last}" if first != last else f"PARTY {party_no} · posición {first}"
        chunk, size, part = [], 0, 0
        for line in lines:
            if chunk and size + len(line) + 1 > 3800:
                part += 1
                specs.append({"title": label if part == 1 else f"{label} (cont.)",
                              "description": "\n".join(chunk), "color": color})
                chunk, size = [], 0
            chunk.append(line)
            size += len(line) + 1
        if chunk:
            part += 1
            specs.append({"title": label if part == 1 else f"{label} (cont.)",
                          "description": "\n".join(chunk), "color": color})
    return specs


def cta_spec_chars(spec: dict) -> int:
    return len(spec.get("title") or "") + len(spec.get("description") or "") + len(spec.get("footer") or "")


def cta_pack_specs(specs: list, budget: int = CTA_BOARD_CHAR_BUDGET) -> list:
    """Agrupa specs en mensajes respetando 10 embeds y el presupuesto de caracteres por mensaje."""
    groups, current, used = [], [], 0
    for spec in specs:
        size = cta_spec_chars(spec)
        if current and (len(current) >= 10 or used + size > budget):
            groups.append(current)
            current, used = [], 0
        current.append(spec)
        used += size
    if current:
        groups.append(current)
    return groups


def cta_spec_to_embed(spec: dict) -> discord.Embed:
    emb = discord.Embed(title=spec.get("title"), description=spec.get("description"),
                        color=spec.get("color") or discord.Color.blurple())
    if spec.get("footer"):
        emb.set_footer(text=spec["footer"])
    return emb


def cta_run_context(run: dict):
    """Devuelve (snapshot, {slot_key: user_id}) de una CTA."""
    snapshot = json.loads(run["snapshot_json"])
    assigned = {s["slot_key"]: int(s["user_id"]) for s in cta_get_signups(run["id"])}
    return snapshot, assigned


def cta_signup_choices(run_id: int) -> dict:
    """{slot_key: opción elegida} de los anotados en posiciones con varias opciones."""
    return {r["slot_key"]: r["chosen_option"] for r in db_fetchall(
        "SELECT slot_key, chosen_option FROM cta_signups WHERE cta_id=? AND chosen_option IS NOT NULL", (run_id,))}


def cta_set_signup_option(run_id: int, user_id: int, slot_key: str, option: str) -> bool:
    """Guarda qué opción eligió; False si ya no está anotado en esa posición."""
    with db_immediate() as conn:
        cur = conn.execute("UPDATE cta_signups SET chosen_option=? WHERE cta_id=? AND user_id=? AND slot_key=?",
                           (option, run_id, user_id, slot_key))
        return cur.rowcount > 0


class CTASlotOptionChoiceView(discord.ui.View):
    """Botones para que quien se anotó en una posición con varias opciones elija cuál juega. Solo los puede usar esa persona."""
    def __init__(self, run_id: int, user_id: int, slot_key: str, number: int, options: list):
        super().__init__(timeout=600)
        self.run_id, self.user_id, self.slot_key, self.number = run_id, user_id, slot_key, number
        for opt in options[:25]:
            b = discord.ui.Button(label=opt[:80], style=discord.ButtonStyle.secondary)
            b.callback = self._make_cb(opt)
            self.add_item(b)

    def _make_cb(self, option: str):
        async def cb(interaction: discord.Interaction):
            if interaction.user.id != self.user_id:
                return await interaction.response.send_message("Esta elección no es para vos.", ephemeral=True)
            ok = await asyncio.to_thread(cta_set_signup_option, self.run_id, self.user_id, self.slot_key, option)
            self.stop()
            text = (f"✅ <@{self.user_id}> juega la posición {self.number} como **{discord.utils.escape_markdown(option)}**." if ok
                    else f"Ya no estás anotado en la posición {self.number}.")
            await interaction.response.edit_message(content=text, view=None, allowed_mentions=CTA_NO_PINGS)
            if ok:
                cta_request_board_refresh(self.run_id)
        return cb


def cta_choice_options(parts: list, slot_builds: list, added: list) -> list:
    """Partes del nombre «A / B» que son builds distintas de la posición: builds de la compo en esa posición
    o agregadas con 🔀. Armas alternativas u otros textos («Hallowfall / Placa») no cuentan."""
    real = {x.casefold() for x in slot_builds + added}
    opts = [p for p in parts if p.casefold() in real]
    if added and not slot_builds and parts and parts[0] not in opts:      # compo sin builds: el nombre base + lo agregado con 🔀
        opts.insert(0, parts[0])
    return list(dict.fromkeys(opts))


async def cta_slot_choices(run: dict, slot: dict) -> list:
    """Opciones para preguntar al anotarse (vacío si la posición no tiene 2 o más builds distintas)."""
    parts = cta_name_parts(slot.get("role_name"))
    if len(parts) < 2:
        return []
    row = db_fetchall("SELECT id FROM cta_slots WHERE composition_id=? AND party_no=? AND position_no=?",
                      (run["composition_id"], int(slot["party_no"]), int(slot["position_no"])))
    added = cta_slot_options(int(row[0]["id"])) if row else []
    slot_builds = []
    crow = db_fetchall("SELECT * FROM cta_compositions WHERE id=?", (run["composition_id"],))
    if crow and compoweb is not None:
        try:
            parsed = await cta_comp_parsed(dict(crow[0]))
        except Exception as exc:
            print(f"CTA #{run['id']}: no pude leer las builds para las opciones: {exc!r}")
            parsed = None
        if parsed:
            builds = parsed.get("builds", {})
            try:
                here = parsed["parties"][int(slot["party_no"]) - 1]["slots"][int(slot["position_no"]) - 1] or []
            except (IndexError, KeyError, ValueError, TypeError):
                here = []
            slot_builds = [builds[b].get("name") for b in here
                           if b in builds and builds[b].get("name") and builds[b].get("playstyle") != "battlemount"]
    opts = cta_choice_options(parts, slot_builds, added)
    return opts if len(opts) >= 2 else []


async def cta_ask_slot_option(message, run_id: int, member, slot: dict, number: int):
    """Si la posición tiene 2 o más builds distintas, pregunta en el hilo cuál juega; se borra sola si no responde."""
    run = cta_run_get(run_id)
    options = await cta_slot_choices(run, slot) if run else []
    if len(options) < 2:
        return
    try:
        await message.channel.send(f"🔀 {member.mention}, la posición {number} tiene varias opciones: ¿cuál jugás?",
                                   view=CTASlotOptionChoiceView(run_id, member.id, cta_slot_key(slot), number, options),
                                   delete_after=600, allowed_mentions=discord.AllowedMentions(users=[member]))
    except discord.HTTPException as exc:
        print(f"CTA #{run_id}: no pude preguntar la opción de {member.id}: {exc!r}")


def cta_board_specs(run: dict) -> list:
    """Embeds del panel principal: encabezado (estado + contador de anotados) y una tarjeta por party."""
    snapshot, assigned = cta_run_context(run)
    is_open = run["status"] == "open"
    color = discord.Color.green() if is_open else discord.Color.dark_grey()
    total = len(snapshot["slots"])
    occupied = sum(1 for s in snapshot["slots"] if cta_slot_key(s) in assigned)
    if is_open:
        closes = _cta_parse_dt(run["closes_at"])
        thread_ref = f"<#{run['thread_id']}>" if run.get("thread_id") else ("el hilo de este contenido" if run.get("kind") == "content" else "el hilo de esta CTA")
        status = (f"🟢 **Inscripciones abiertas** · cierran <t:{int(closes.timestamp())}:R>\n"
                  f"Para anotarte, escribí el número de tu posición en {thread_ref}.")
    elif run.get("final_state") == "finished":
        status = f"🏁 **{cta_word(run)} finalizado** · esta es la composición final" if run.get("kind") == "content" else "🏁 **CTA finalizada** · esta es la composición final"
    else:
        status = ("🔒 **Inscripciones cerradas** · esta es la composición final" if run.get("kind") == "content" else
                  "🔒 **Inscripciones cerradas** · esta es la composición final · el masseo sigue hasta que Council o Caller cierren la CTA")
    builds_line = f"\n🔗 [Builds]({snapshot['builds_url']})" if snapshot.get("builds_url") else ""
    legacy_line = (f"\n🔒 **Party 1 y 2 solo para <@&{CTA_CORE_ROLE_ID}>** (se abren con `!liberar1y2`)"
                   if is_open and run.get("kind") != "content" and snapshot.get("core_p12") else "")
    legacy_end = cta_legacy_window_end(run, snapshot) if is_open and run.get("kind") != "content" else None
    if legacy_end is not None and datetime.now(timezone.utc) < legacy_end:
        legacy_line += (f"\n⏳ **Party 1 solo para <@&{CTA_LEGACY_ROLE_ID}>** hasta las <t:{int(legacy_end.timestamp())}:t> "
                       f"(<t:{int(legacy_end.timestamp())}:R>)")
    bombs = cu.bomb_list(DB_PATH, int(run["id"]))
    cls = cu.cl_list(DB_PATH, int(run["id"]))
    extras = (f" + 💣 {len(bombs)} Bomb" if bombs else "") + (f" + 🪙 {len(cls)} CL" if cls else "")
    count_line = f"👥 **Anotados: {occupied}/{total}**" if not extras else f"👥 **Anotados: {occupied + len(bombs) + len(cls)}** · posiciones {occupied}/{total}{extras}"
    header = {"title": f"⚔️ SMOGG · {cta_run_title(run)} · {run['composition_name']}",
              "description": f"{status}\n{count_line}{builds_line}{legacy_line}", "color": color}
    specs = [header] + cta_party_specs(snapshot["slots"], assigned=assigned, color=color, locks=run.get("kind") != "content",
                                       choices=cta_signup_choices(int(run["id"])))
    if bombs:                                         # aparte, solo para mostrar: cuentan como anotados pero no ocupan posición
        specs += cta_bomb_group_specs(int(run["guild_id"]), bombs, cu.bomb_choices(DB_PATH, int(run["id"])))
    if cls:                                           # Combat Looters: también aparte, van al split como looters
        chunk_text = "\n".join(f"• <@{u}>" for u in cls)
        if len(chunk_text) > 3800:
            chunk_text = chunk_text[:3800].rsplit("\n", 1)[0] + "\n…"
        specs.append({"title": f"🪙 COMBAT LOOTER · {len(cls)}", "description": chunk_text, "color": discord.Color.gold()})
    footer_count = (f"{occupied + len(bombs) + len(cls)}" + (f" (💣 {len(bombs)})" if bombs else "") + (f" (🪙 {len(cls)})" if cls else "")
                    if (bombs or cls) else f"{occupied}/{total}")
    specs[-1] = dict(specs[-1], footer=f"Anotados: {footer_count} · {cta_word(run)} #{run['id']}")
    return specs


def cta_bomb_group_specs(guild_id: int, bombs: list, chosen: Optional[dict] = None) -> list:
    """Un panel por cada bomb registrada con /bomb con los anotados como Bomb que la integran (las que no tienen a nadie
    anotado no aparecen). Quien no está en ninguna bomb va en «Sin bomb»; quien está en varias aparece en la que eligió
    al anotarse (`chosen` = {user_id: bomb_id}) o, si no eligió, en cada una."""
    chosen = chosen or {}
    import bombs_db as _bdb
    try:
        groups = _bdb.groups(DB_PATH, guild_id)
    except Exception as exc:
        print(f"No pude leer las bombs registradas: {exc!r}")
        groups = []
    out, placed = [], set()
    valid = {g["id"] for g in groups}
    for g in groups:
        ids = [u for u in bombs if (chosen[u] == g["id"] if chosen.get(u) in valid else u in g["members"])]
        if not ids:
            continue
        placed.update(ids)
        out.append((f"💣 {g['name']} · {len(ids)}", ids))
    rest = [u for u in bombs if u not in placed]
    if rest:
        out.append((f"💣 BOMB · Sin bomb · {len(rest)}" if out else f"💣 BOMB · {len(rest)}", rest))
    specs = []
    for title, ids in out:
        text = "\n".join(f"• <@{u}>" for u in ids)
        if len(text) > 3800:
            text = text[:3800].rsplit("\n", 1)[0] + "\n…"
        specs.append({"title": title, "description": text, "color": discord.Color.dark_orange()})
    return specs


def cta_panel_groups(run: dict) -> list:
    """Divide los embeds del panel en mensajes (máx. 10 embeds y ~5200 caracteres cada uno)."""
    return [[cta_spec_to_embed(spec) for spec in group] for group in cta_pack_specs(cta_board_specs(run))]


def cta_instructions_text(run: dict, total: int) -> str:
    closes = _cta_parse_dt(run["closes_at"])
    if run.get("kind") == "content":                      # /content: solo anotarse, sin roles pedidos
        return (
            f"📋 **Inscripción a {cta_run_title(run)} ({run['composition_name']}, #{run['id']})**\n"
            f"• Escribí **el número** de la posición que querés. Ejemplo: `21`.\n"
            f"• Hay posiciones del **1 al {total}** y los números siguen entre parties.\n"
            f"• Cualquiera puede anotarse en cualquier posición.\n"
            f"• Para cambiar de posición, escribí otro número libre.\n"
            f"• Para anotar a alguien: etiquetalo y escribí el número (`@persona 21`), o `@persona -21` para sacarlo.\n"
            f"• Para salir, escribí `-` y tu número (ejemplo: `-21`) o `salir`.\n"
            f"• Las inscripciones cierran <t:{int(closes.timestamp())}:R>."
        )
    return (
        f"📋 **Inscripción a {cta_run_title(run)} ({run['composition_name']}, #{run['id']})**\n"
        f"• Escribí **el número** de la posición que querés. Ejemplo: `21`.\n"
        f"• Hay posiciones del **1 al {total}** y los números siguen entre parties.\n"
        f"• Para cambiar de posición, escribí otro número libre.\n"
        f"• Staff: etiquetá a alguien y escribí el número (`@persona 21`) para anotarlo, o `@persona -21` para sacarlo.\n"
        f"• Para salir, escribí `-` y tu número (ejemplo: `-21`) o `salir`.\n"
        f"• Las posiciones con 🔒 piden ciertos roles.\n"
        + ("• 🔒 La **Party 1 y 2** son solo para el rol Core (Staff: `!liberar1y2` las abre para todos).\n"
           if json.loads(run["snapshot_json"]).get("core_p12") and run.get("kind") != "content" else "")
        + (f"• ⏳ Los primeros {CTA_LEGACY_MINUTES} minutos la **Party 1** es solo para el rol Legacy.\n"
           if json.loads(run["snapshot_json"]).get("legacy_first") else "") +
        ("• 🔒 La **Party 3 y 4** se abren cuando la **Party 1 y 2** estén completas.\n"
         if json.loads(run["snapshot_json"]).get("lock_p34") else "") +
        ("• ⚔ En la **Party 3 y 4** los **DPS** se habilitan cuando se completen los demás roles de esas parties.\n"
         if json.loads(run["snapshot_json"]).get("dps_last") else "") +
        f"• Las inscripciones cierran <t:{int(closes.timestamp())}:R>.\n"
        f"• La lista de parties y el contador de anotados están en el panel principal, arriba del hilo. Se actualiza sola.\n"
        f"• Al cerrar la inscripción se arma el hilo del split con la lista de anotados."
    )


cta_board_tasks: dict = {}
cta_board_dirty: set = set()
cta_board_locks: dict = {}
cta_board_sent: dict = {}          # {id de mensaje: firma de lo último que se le mandó}: no se re-edita un mensaje que no cambió


def cta_board_signature(embeds, *extra) -> str:
    return json.dumps([None if embeds is None else [e.to_dict() for e in embeds], *extra], sort_keys=True, default=str)


async def cta_get_thread(run: dict):
    if not run.get("thread_id"):
        return None
    tid = int(run["thread_id"])
    guild = bot.get_guild(int(run["guild_id"]))
    thread = (guild.get_thread(tid) if guild else None) or bot.get_channel(tid)
    if thread is None:
        try:
            thread = await bot.fetch_channel(tid)
        except Exception:
            return None
    return thread


async def cta_refresh_board(run_id: int):
    """Mantiene la lista de parties en el CANAL: si no entra en el panel, continúa en mensajes siguientes
    (se editan, no se duplican). Además limpia el tablero viejo que antes vivía en el hilo."""
    lock = cta_board_locks.setdefault(run_id, asyncio.Lock())
    async with lock:
        run = cta_run_get(run_id)
        if not run:
            return
        # Tablero viejo en el hilo: se borra una sola vez. El [0] queda como marca de "hilo preparado".
        try:
            legacy = [int(x) for x in json.loads(run.get("board_message_ids_json") or "[]")]
        except Exception:
            legacy = []
        if legacy != [0]:
            thread = await cta_get_thread(run) if run.get("thread_id") else None
            for old_id in legacy:
                if old_id and thread is not None:
                    try:
                        await thread.get_partial_message(old_id).delete()
                    except Exception:
                        pass
            db_execute("UPDATE cta_runs SET board_message_ids_json='[0]' WHERE id=?", (run_id,))
        if not run.get("message_id"):
            return
        guild = bot.get_guild(int(run["guild_id"]))
        channel = (guild.get_channel(int(run["channel_id"])) if guild else None) or bot.get_channel(int(run["channel_id"]))
        if channel is None:
            return
        fixed = 2 if run.get("panel_head_id") else 1    # grupos que van en cabecera + mensaje con botones (o solo el panel)
        groups = cta_panel_groups(run)[fixed:]
        try:                                         # CTA nuevas: siempre hay mensajes reservados (vacíos si no hacen falta)
            reserve = int(json.loads(run.get("snapshot_json") or "{}").get("reserve_msgs") or 0)
        except Exception:
            reserve = 0
        groups = groups + [None] * max(0, reserve - fixed - len(groups))
        try:
            ids = [int(x) for x in json.loads(run.get("panel_extra_ids_json") or "[]")]
        except Exception:
            ids = []
        new_ids = []
        for i, embeds in enumerate(groups):
            msg_id = None
            sig = cta_board_signature(embeds)
            if i < len(ids) and cta_board_sent.get(ids[i]) == sig:
                new_ids.append(ids[i])
                continue
            if i < len(ids):
                try:
                    if embeds is None:
                        await channel.get_partial_message(ids[i]).edit(content=CTA_EMPTY_MSG, embeds=[])
                    else:
                        await channel.get_partial_message(ids[i]).edit(content=None, embeds=embeds)
                    msg_id = ids[i]
                except discord.NotFound:
                    msg_id = None
            if msg_id is None and run.get("final_state") is not None:
                continue                             # CTA terminada o cancelada: no se vuelven a publicar mensajes borrados
            if msg_id is None:
                sent = (await channel.send(CTA_EMPTY_MSG, allowed_mentions=CTA_NO_PINGS) if embeds is None
                        else await channel.send(embeds=embeds, allowed_mentions=CTA_NO_PINGS))
                msg_id = sent.id
            cta_board_sent[msg_id] = sig
            new_ids.append(msg_id)
        for old_id in ids[len(groups):]:
            cta_board_sent.pop(old_id, None)
            try:
                await channel.get_partial_message(old_id).delete()
            except Exception:
                pass
        if new_ids != ids:
            db_execute("UPDATE cta_runs SET panel_extra_ids_json=? WHERE id=?", (json.dumps(new_ids), run_id))


async def cta_refresh_panel(bot_obj, run_id: int):
    """Actualiza el panel principal del canal: estado, contador, lista de parties y botones."""
    run = cta_run_get(run_id)
    if not run or not run.get("message_id"):
        return
    guild = bot_obj.get_guild(int(run["guild_id"]))
    if not guild:
        return
    channel = guild.get_channel(int(run["channel_id"]))
    if channel is None:
        try:
            channel = await bot_obj.fetch_channel(int(run["channel_id"]))
        except Exception:
            return
    thread_url = f"https://discord.com/channels/{run['guild_id']}/{run['thread_id']}" if run.get("thread_id") else None
    mid = int(run["message_id"])
    groups = cta_panel_groups(run)
    head = int(run["panel_head_id"]) if run.get("panel_head_id") else None
    if head:                                      # 1.er mensaje: solo lista · 2.º (message_id): resto de la lista + botones + hilo
        head_embeds, embeds = groups[0], (groups[1] if len(groups) > 1 else [])
        head_sig = cta_board_signature(head_embeds)
        if cta_board_sent.get(head) != head_sig:
            try:
                await channel.get_partial_message(head).edit(embeds=head_embeds, allowed_mentions=CTA_NO_PINGS)
                cta_board_sent[head] = head_sig
            except (discord.NotFound, discord.Forbidden, discord.HTTPException) as exc:
                print(f"CTA #{run_id}: no se pudo actualizar el primer mensaje del panel: {exc}")
    else:
        embeds = groups[0]
    closed, final = run["status"] != "open", run.get("final_state") is not None
    sig = cta_board_signature(embeds, closed, final, thread_url)
    if cta_board_sent.get(mid) == sig:            # sin cambios: no gastar una edición
        return
    try:
        await channel.get_partial_message(mid).edit(content=None if embeds else CTA_EMPTY_MSG, embeds=embeds,
                       view=CTAPanelView(run_id=int(run_id), closed=closed, thread_url=thread_url, final=final),
                       allowed_mentions=CTA_NO_PINGS)
        cta_board_sent[mid] = sig
    except (discord.NotFound, discord.Forbidden, discord.HTTPException) as exc:
        print(f"CTA #{run_id}: no se pudo actualizar el panel: {exc}")


async def _cta_board_worker(run_id: int, delay: float):
    while True:
        await asyncio.sleep(delay)
        cta_board_dirty.discard(run_id)
        try:
            await cta_refresh_board(run_id)
            await cta_refresh_panel(bot, run_id)
        except Exception as exc:
            print(f"CTA #{run_id}: error actualizando tablero: {exc}")
        if run_id not in cta_board_dirty:
            break


def cta_request_board_refresh(run_id: int, delay: float = 3.0):
    """Pide actualizar tablero y panel. Agrupa varias inscripciones seguidas en una sola edición."""
    task = cta_board_tasks.get(run_id)
    if task is not None and not task.done():
        cta_board_dirty.add(run_id)
        return
    cta_board_tasks[run_id] = asyncio.create_task(_cta_board_worker(run_id, delay))


async def cta_close_run(run_id: int, reason="timeout"):
    run = cta_run_get(run_id)
    if not run or run["status"] != "open":
        return
    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        cur = conn.execute("UPDATE cta_runs SET status='closed', closed_at=? WHERE id=? AND status='open'",
                           (cta_now_iso(), run_id))
        changed = cur.rowcount
        conn.commit()
    if not changed:
        return
    cta_audit(int(run["guild_id"]), int(run["created_by"]), "cta_closed", run_id, reason)
    try:
        await asyncio.to_thread(cu.snapshot_positions, DB_PATH, run_id)       # historial: en qué posición quedó cada persona
    except Exception as exc:
        print(f"CTA #{run_id}: no pude guardar el historial de posiciones: {exc!r}")
    voice = bot.get_cog("CTAVoiceCog")
    if voice is not None:
        try:
            await voice.start(run_id)                                              # empieza el seguimiento del canal de voz
        except Exception as exc:
            print(f"CTA #{run_id}: no pude iniciar el seguimiento de voz: {exc!r}")
    try:
        await cta_refresh_board(run_id)
    except Exception as exc:
        print(f"CTA #{run_id}: no se pudo actualizar el tablero final: {exc}")
    await cta_refresh_panel(bot, run_id)
    thread = await cta_get_thread(run)
    if thread is not None:
        try:
            await thread.send(("🔒 Las inscripciones de este contenido están cerradas." if run.get("kind") == "content" else
                               "🔒 Las inscripciones de esta CTA están cerradas.") + " La composición final quedó en el panel principal.",
                              allowed_mentions=CTA_NO_PINGS)
        except Exception:
            pass
    # Todas las CTA son «track»: se arma el split y no se crea ningún rol.
    db_execute("UPDATE cta_runs SET role_id=0 WHERE id=? AND role_id IS NULL", (run_id,))
    task = asyncio.create_task(cta_create_track_split(run_id))
    cta_role_tasks.add(task)
    task.add_done_callback(cta_role_tasks.discard)
    if run.get("kind") != "content":                        # /content: solo el split (sin combatlog, panel de stats ni tareas)
        task2 = asyncio.create_task(cta_create_combatlog_task(run))
        cta_role_tasks.add(task2)
        task2.add_done_callback(cta_role_tasks.discard)
        task4 = asyncio.create_task(cta_create_stats_panel_once(run, int(run["created_by"])))      # hilo de stats + tareas del Staff, ya al cerrar la inscripción
        cta_role_tasks.add(task4)
        task4.add_done_callback(cta_role_tasks.discard)


async def cta_create_split_task(run: dict):
    """Al cerrar la CTA: tarea para el Staff (con mención) de repartir el split. Una sola por CTA."""
    cog = bot.get_cog("EncargosCog")
    if cog is None:
        print(f"CTA #{run['id']}: no hay módulo de encargos, no se creó la tarea del split.")
        return
    link = f"https://discord.com/channels/{run['guild_id']}/{run['thread_id'] or run['channel_id']}" + (f"/{run['message_id']}" if not run.get("thread_id") and run.get("message_id") else "")
    try:
        await cog.create(text=f"Repartir el split de {cta_run_title(run)}", created_by=int(run["created_by"]),
                         source=f"cta:{run['id']}:split", link=link, ping_staff=False, ping_roles=[COUNCIL_ROLE_ID])
    except Exception as exc:
        print(f"CTA #{run['id']}: no pude crear la tarea del split: {exc!r}")
        return
    scog = bot.get_cog("SplitsCog")                       # si el split ya se cerró con el botón, la tarea queda hecha por quien lo cerró
    if scog is not None:
        try:
            import splits_db as _sdb
            s = await scog.run(_sdb.find_by_cta, int(run["id"]))
            closer = await scog.run(_sdb.closed_by, s.id) if s is not None else None
            if closer:
                await cog.complete_by_source(f"cta:{run['id']}:split", closer)
        except Exception as exc:
            print(f"CTA #{run['id']}: no pude completar la tarea del split: {exc!r}")


COMBATLOG_CHANNEL_ID = int(os.getenv("COMBATLOG_CHANNEL_ID", "1562975589756043364"))
bs.register("combatlog", "Paneles de combatlog", COMBATLOG_CHANNEL_ID, "Acá se publica el panel para enviar el combatlog de una CTA")
COMBATLOG_PRIVATE_CHANNEL_ID = int(os.getenv("COMBATLOG_PRIVATE_CHANNEL_ID", "1571247913215070379"))
bs.register("combatlog_privado", "Combatlog privado", COMBATLOG_PRIVATE_CHANNEL_ID,
            "Copia del panel de combatlog: en su hilo llegan los archivos que se suben con el botón (solo lo ve la administración)")
COMBATLOG_LINK_RE = re.compile(r"https?://\S+")


def cta_combatlog_has_log(message: discord.Message) -> bool:
    """Un combatlog enviado = un archivo adjunto o un link."""
    return bool(message.attachments) or bool(COMBATLOG_LINK_RE.search(message.content or ""))


def cta_combatlog_embed(run: dict, *, private: bool = False) -> discord.Embed:
    run_id = int(run["id"])
    title = cta_run_title(run)
    cta_url = f"https://discord.com/channels/{run['guild_id']}/{run['thread_id'] or run['channel_id']}"
    desc = ("Acá llegan los archivos de combatlog que se suben con el botón del panel público (en el hilo de este mensaje)."
            if private else
            "Activá el combatlog en el juego y tocá **📤 Subir combatlog** para mandar el archivo.\n"
            "🔒 El archivo lo ve **solo la administración**: no queda en el hilo."
            + ("" if run.get("kind") == "combatlog" else "\nCon que se suba uno, la tarea del Staff se da por hecha."))
    emb = discord.Embed(title=f"🧾 Combatlog — {title}", color=discord.Color(0xE67E22), description=desc)
    if run.get("kind") == "combatlog":                      # /cta-admin combatlog: no hay hilo de CTA
        emb.set_footer(text=f"Combatlog #{run_id}")
        return emb
    emb.add_field(name="🔗 CTA", value=f"[Hilo de la CTA]({cta_url})", inline=False)
    emb.set_footer(text=f"CTA #{run_id}")
    return emb


async def cta_combatlog_channel(guild, key: str):
    ch = guild.get_channel(bs.get(key))
    if ch is None:
        try:
            ch = await bot.fetch_channel(bs.get(key))
        except Exception:
            return None
    return ch


async def cta_combatlog_private_thread(run: dict):
    """Hilo privado de la CTA (en el canal de solo administración). Lo crea con su panel si todavía no existe."""
    run_id = int(run["id"])
    guild = bot.get_guild(int(run["guild_id"]))
    if guild is None:
        return None
    if run.get("combatlog_priv_thread_id"):
        th = guild.get_thread(int(run["combatlog_priv_thread_id"])) or guild.get_channel(int(run["combatlog_priv_thread_id"]))
        if th is None:
            try:
                th = await bot.fetch_channel(int(run["combatlog_priv_thread_id"]))
            except Exception:
                th = None
        if th is not None:
            if getattr(th, "archived", False):
                try:
                    await th.edit(archived=False)
                except Exception:
                    pass
            return th
    ch = await cta_combatlog_channel(guild, "combatlog_privado")
    if ch is None:
        print(f"CTA #{run_id}: no encuentro el canal privado de combatlog ({bs.get('combatlog_privado')}).")
        return None
    try:
        msg = await ch.send(embed=cta_combatlog_embed(run, private=True), allowed_mentions=CTA_NO_PINGS)
        th = await msg.create_thread(name=f"Combatlog {cta_run_title(run)}"[:100], auto_archive_duration=10080)
    except Exception as exc:
        print(f"CTA #{run_id}: no pude crear el panel privado de combatlog: {exc!r}")
        return None
    db_execute("UPDATE cta_runs SET combatlog_priv_message_id=?, combatlog_priv_thread_id=? WHERE id=?", (msg.id, th.id, run_id))
    run["combatlog_priv_message_id"], run["combatlog_priv_thread_id"] = msg.id, th.id
    return th


async def cta_create_combatlog_panel(run: dict) -> Optional[str]:
    """Panel público (con el botón para subir el archivo) + hilo, y la copia del panel en el canal privado, donde llegan los archivos.
    Devuelve el link del hilo público (None si no se pudo)."""
    run_id = int(run["id"])
    guild = bot.get_guild(int(run["guild_id"]))
    if guild is None:
        return None
    ch = await cta_combatlog_channel(guild, "combatlog")
    if ch is None:
        print(f"CTA #{run_id}: no encuentro el canal de combatlog ({bs.get("combatlog")}).")
        return None
    title = cta_run_title(run)
    try:
        msg = await ch.send(embed=cta_combatlog_embed(run), view=CombatlogPanelView(), allowed_mentions=CTA_NO_PINGS)
        thread = await msg.create_thread(name=f"Combatlog {title}"[:100], auto_archive_duration=10080)
        await thread.send("📤 Subí el combatlog con el botón **Subir combatlog** del panel: así el archivo lo ve solo la administración.\n"
                          "Acá queda el aviso de quién lo subió.", allowed_mentions=CTA_NO_PINGS)
    except Exception as exc:
        print(f"CTA #{run_id}: no pude crear el panel de combatlog: {exc!r}")
        return None
    db_execute("UPDATE cta_runs SET combatlog_channel_id=?, combatlog_message_id=?, combatlog_thread_id=? WHERE id=?",
               (ch.id, msg.id, thread.id, run_id))
    await cta_combatlog_private_thread(dict(cta_run_get(run_id) or run))
    return f"https://discord.com/channels/{run['guild_id']}/{thread.id}"


class CombatlogUploadModal(discord.ui.Modal):
    """Formulario con el archivo: lo recibe solo el bot y lo reenvía al hilo privado."""
    def __init__(self, cta_id: int):
        super().__init__(title="Subir combatlog", timeout=600)
        self.cta_id = cta_id
        self.upload = discord.ui.FileUpload(min_values=1, max_values=5, required=True)
        self.add_item(discord.ui.Label(text="Archivo del combatlog", description="Solo lo ve la administración", component=self.upload))

    async def on_submit(self, interaction: discord.Interaction):
        await cta_combatlog_upload(interaction, self.cta_id, list(getattr(self.upload, "values", None) or []))


class CombatlogPanelView(discord.ui.View):
    """Botón persistente del panel de combatlog: la CTA se busca por el id del mensaje."""
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Subir combatlog", style=discord.ButtonStyle.primary, custom_id="combatlog:upload", emoji="📤")
    async def upload(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not can_upload_logs(interaction.user):
            return await interaction.response.send_message("🔒 No tenés permiso para subir logs.", ephemeral=True)
        rows = db_fetchall("SELECT id FROM cta_runs WHERE combatlog_message_id=?", (interaction.message.id,)) if interaction.message else []
        if not rows:
            return await interaction.response.send_message("No encontré la CTA de este panel.", ephemeral=True)
        if not (hasattr(discord.ui, "FileUpload") and hasattr(discord.ui, "Label")):
            return await interaction.response.send_message("❌ Esta versión del bot no permite subir archivos con formulario.", ephemeral=True)
        await interaction.response.send_modal(CombatlogUploadModal(int(rows[0]["id"])))

    @discord.ui.button(label="Subir chestlog", style=discord.ButtonStyle.secondary, custom_id="combatlog:chestlog", emoji="📦")
    async def chestlog(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not can_upload_logs(interaction.user):
            return await interaction.response.send_message("🔒 No tenés permiso para subir logs.", ephemeral=True)
        rows = db_fetchall("SELECT id FROM cta_runs WHERE combatlog_message_id=?", (interaction.message.id,)) if interaction.message else []
        if not rows:
            return await interaction.response.send_message("No encontré la CTA de este panel.", ephemeral=True)
        if not (hasattr(discord.ui, "FileUpload") and hasattr(discord.ui, "Label")):
            return await interaction.response.send_message("❌ Esta versión del bot no permite subir archivos con formulario.", ephemeral=True)
        await interaction.response.send_modal(ChestlogUploadModal(int(rows[0]["id"])))

    @discord.ui.button(label="Auditar", style=discord.ButtonStyle.success, custom_id="combatlog:audit", emoji="🔎")
    async def audit(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_staff_or_council(interaction.user):
            return await interaction.response.send_message("🔒 Solo el Staff o el Council pueden auditar.", ephemeral=True)
        rows = db_fetchall("SELECT id FROM cta_runs WHERE combatlog_message_id=?", (interaction.message.id,)) if interaction.message else []
        if not rows:
            return await interaction.response.send_message("No encontré la CTA de este panel.", ephemeral=True)
        cog = bot.get_cog("ChestAuditCog")
        if cog is None:
            return await interaction.response.send_message("❌ El módulo de auditoría del chest no está cargado.", ephemeral=True)
        await cog.audit_from_panel(interaction, int(rows[0]["id"]))


class ChestlogUploadModal(discord.ui.Modal):
    """Formulario del log del chest (Staff/Council): lo reenvía al mismo hilo privado que los combatlogs."""
    def __init__(self, cta_id: int):
        super().__init__(title="Subir chestlog", timeout=600)
        self.cta_id = cta_id
        self.upload = discord.ui.FileUpload(min_values=1, max_values=5, required=True)
        self.add_item(discord.ui.Label(text="Log del chest", description="Solo lo ve la administración", component=self.upload))

    async def on_submit(self, interaction: discord.Interaction):
        await cta_chestlog_upload(interaction, self.cta_id, list(getattr(self.upload, "values", None) or []))


async def cta_chestlog_upload(interaction: discord.Interaction, cta_id: int, files) -> None:
    """Reenvía el chestlog al hilo privado de la CTA. Sin tarea, sin tirada y sin aviso en el hilo público."""
    if not can_upload_logs(interaction.user):
        return await interaction.response.send_message("🔒 No tenés permiso para subir logs.", ephemeral=True)
    if not files:
        return await interaction.response.send_message("❌ No llegó ningún archivo.", ephemeral=True)
    run = cta_run_get(cta_id)
    if not run:
        return await interaction.response.send_message("No encontré esta CTA.", ephemeral=True)
    await interaction.response.defer(ephemeral=True, thinking=True)
    th = await cta_combatlog_private_thread(dict(run))
    if th is None:
        return await interaction.followup.send("❌ No pude guardar el archivo (no encuentro el canal privado).", ephemeral=True)
    try:
        out = [await a.to_file() for a in files]
        user = interaction.user
        await th.send(f"📦 Chestlog · {user.mention} (**{discord.utils.escape_markdown(user.display_name)}**) · CTA #{cta_id} · "
                      f"<t:{int(time.time())}:f>", files=out, allowed_mentions=CTA_NO_PINGS)
    except Exception as exc:
        print(f"CTA #{cta_id}: no pude reenviar el chestlog: {exc!r}")
        return await interaction.followup.send("❌ No pude guardar el archivo. Probá de nuevo.", ephemeral=True)
    await interaction.followup.send(f"✅ Chestlog guardado en {th.mention}.", ephemeral=True)


async def cta_combatlog_upload(interaction: discord.Interaction, cta_id: int, files) -> None:
    """Envío del formulario: reenvía los archivos al hilo privado, avisa en el hilo público, cierra la tarea y da la tirada."""
    if not can_upload_logs(interaction.user):
        return await interaction.response.send_message("🔒 No tenés permiso para subir logs.", ephemeral=True)
    if not files:
        return await interaction.response.send_message("❌ No llegó ningún archivo.", ephemeral=True)
    run = cta_run_get(cta_id)
    if not run:
        return await interaction.response.send_message("No encontré esta CTA.", ephemeral=True)
    run = dict(run)
    await interaction.response.defer(ephemeral=True, thinking=True)
    th = await cta_combatlog_private_thread(run)
    if th is None:
        return await interaction.followup.send("❌ No pude guardar el archivo (no encuentro el canal privado). Avisale a un admin.", ephemeral=True)
    try:
        out = [await a.to_file() for a in files]
    except Exception as exc:
        print(f"CTA #{cta_id}: no pude descargar el combatlog: {exc!r}")
        return await interaction.followup.send("❌ No pude descargar el archivo. Probá de nuevo.", ephemeral=True)
    user = interaction.user
    try:
        await th.send(f"📎 {user.mention} (**{discord.utils.escape_markdown(user.display_name)}**) · CTA #{cta_id} · <t:{int(time.time())}:f>",
                      files=out, allowed_mentions=CTA_NO_PINGS)
    except Exception as exc:
        print(f"CTA #{cta_id}: no pude reenviar el combatlog: {exc!r}")
        return await interaction.followup.send("❌ No pude guardar el archivo. Probá de nuevo.", ephemeral=True)
    cog = bot.get_cog("EncargosCog")
    if cog is not None:
        try:
            await cog.complete_by_source(f"cta:{cta_id}:combatlog", user.id)
        except Exception as exc:
            print(f"CTA #{cta_id}: no pude terminar la tarea del combatlog: {exc!r}")
    public = interaction.guild.get_thread(int(run["combatlog_thread_id"])) if run.get("combatlog_thread_id") and interaction.guild else None
    notice = None
    if public is not None:
        try:
            notice = await public.send(f"✅ {user.mention} subió su combatlog.", allowed_mentions=CTA_NO_PINGS)
        except Exception:
            notice = None
    texty = any((getattr(a, "content_type", None) or "").lower().startswith("text/")
                or (getattr(a, "filename", "") or "").lower().endswith(COMBATLOG_TEXT_EXT) for a in files)
    if texty:
        await cta_combatlog_reward_user(user, cta_id, notice)
    await interaction.followup.send("✅ Combatlog enviado. Lo ve solo la administración.", ephemeral=True)


async def cta_create_combatlog_task(run: dict):
    """Al terminar la inscripción: solo el panel + hilo para enviar el combatlog (ya no se crea tarea para el Staff)."""
    await cta_create_combatlog_panel(run)


async def cta_handle_combatlog_message(message: discord.Message) -> bool:
    """Mensaje en el hilo de combatlog de una CTA: el primer archivo/link da por hecha la tarea. True si el hilo es de combatlog."""
    rows = db_fetchall("SELECT id FROM cta_runs WHERE combatlog_thread_id=?", (message.channel.id,))
    if not rows:
        return False
    if cta_combatlog_has_log(message):
        cog = bot.get_cog("EncargosCog")
        if cog is not None:
            try:
                if await cog.complete_by_source(f"cta:{int(rows[0]['id'])}:combatlog", message.author.id):
                    await message.add_reaction("✅")
            except Exception as exc:
                print(f"CTA #{rows[0]['id']}: no pude terminar la tarea del combatlog: {exc!r}")
    if cta_combatlog_text_file(message):
        await cta_combatlog_reward(message, int(rows[0]["id"]))
    return True


COMBATLOG_REWARD_CAP = 3          # los primeros 3 (personas distintas) que suben un archivo de texto ganan 1 tirada de Wujupón
COMBATLOG_TEXT_EXT = (".txt", ".log")


def cta_combatlog_text_file(message: discord.Message) -> bool:
    """Trae un archivo de texto (.txt/.log o tipo text/*). Los links no cuentan."""
    for a in message.attachments or []:
        ctype = (getattr(a, "content_type", None) or "").lower()
        if ctype.startswith("text/") or (getattr(a, "filename", "") or "").lower().endswith(COMBATLOG_TEXT_EXT):
            return True
    return False


async def cta_combatlog_reward(message: discord.Message, cta_id: int) -> None:
    """1 tirada de Wujupón a los primeros COMBATLOG_REWARD_CAP que suben el combatlog de esta CTA. Nunca rompe el hilo."""
    await cta_combatlog_reward_user(message.author, cta_id, message)


async def cta_combatlog_reward_user(user, cta_id: int, message: Optional[discord.Message] = None) -> None:
    """Igual que cta_combatlog_reward, para quien lo subió con el botón (`message` = aviso en el hilo público, si hay)."""
    wcog = bot.get_cog("WujuponCog")
    if wcog is None:
        return
    try:
        import wujupon_db as _wdb
        after = await wcog.run(_wdb.gift_spins_capped, actor_id=bot.user.id if bot.user else 0, user_id=user.id, count=1,
                               group=f"combatlog:{cta_id}", cap=COMBATLOG_REWARD_CAP, reason=f"Combatlog de la CTA #{cta_id}")
    except Exception as exc:
        print(f"CTA #{cta_id}: no pude dar la tirada del combatlog: {exc!r}")
        return
    if after is None:                                     # ya la recibió o se llenó el cupo
        return
    texto = f"🎰 {user.mention} ganó **1** tirada de Wujupón por subir el combatlog (ahora tiene {after})."
    if message is not None:
        try:
            await message.add_reaction("🎰")
            await message.reply(texto, mention_author=False, allowed_mentions=CTA_NO_PINGS)
        except Exception as exc:
            print(f"CTA #{cta_id}: no pude avisar la tirada del combatlog: {exc!r}")
    try:
        log = await wcog._channel("gift_log_channel")
        if log is not None:
            where = f" · en {message.channel.mention}" if message is not None else ""
            await log.send(f"{texto}\n🧾 CTA #{cta_id}{where}\n🕒 <t:{int(time.time())}:f>", allowed_mentions=CTA_NO_PINGS)
    except Exception as exc:
        print(f"CTA #{cta_id}: no pude registrar la tirada del combatlog: {exc!r}")


cta_role_tasks: set = set()


async def cta_create_track_split(run_id: int):
    """Al cerrar una CTA con track: crea el split con la gente anotada (misma lógica que /split).

    Se reclama de forma atómica (split_state -1) para que nunca se cree dos veces; el split además guarda
    source_cta_id, así que aunque se reintente no se duplica."""
    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        cur = conn.execute("UPDATE cta_runs SET split_state=-1 WHERE id=? AND status='closed' AND track=1 AND split_state IS NULL", (run_id,))
        claimed = cur.rowcount
        conn.commit()
    if not claimed:
        return
    run = cta_run_get(run_id)
    thread = await cta_get_thread(run)

    async def say(text: str):
        if thread is not None:
            try:
                await thread.send(text, allowed_mentions=CTA_NO_PINGS)
            except Exception:
                pass

    cog = bot.get_cog("SplitsCog")
    if cog is None:
        db_execute("UPDATE cta_runs SET split_state=NULL WHERE id=?", (run_id,))     # se reintenta al reconectar
        return
    user_ids = [int(r["user_id"]) for r in db_fetchall("SELECT user_id FROM cta_signups WHERE cta_id=? ORDER BY signed_at", (run_id,))]
    is_content = run.get("kind") == "content"
    if not is_content:                                                                  # en /content no cuentan los Bomb
        user_ids += [u for u in cu.bomb_list(DB_PATH, run_id) if u not in user_ids]      # los Bomb también van al split
    cl_ids = [] if is_content else cu.cl_list(DB_PATH, run_id)                         # Combat Looters: al split como looters
    user_ids += [u for u in cl_ids if u not in user_ids]
    title = cta_run_title(run)
    try:
        try:
            is_ava = is_content or bool(json.loads(run["snapshot_json"]).get("ava"))     # /content siempre es split-ava
        except Exception:
            is_ava = is_content
        split, msg, error = await cog.create_from_cta(cta_id=run_id, title=title, tab=run.get("tab"), city=run.get("city"),
                                                      user_ids=user_ids, creator_id=int(run["created_by"]), kind="ava" if is_ava else "normal",
                                                      looters=cl_ids)
    except Exception as exc:
        print(f"CTA #{run_id}: error generando el split: {exc!r}")
        split, msg, error = None, None, "❌ Falló la creación del split."
    if split is None:
        db_execute("UPDATE cta_runs SET split_state=0 WHERE id=?", (run_id,))
        await say(f"⚠️ No pude generar el split de esta CTA. {error or ''} Podés crearlo a mano con `/split`.".strip())
        return
    db_execute("UPDATE cta_runs SET split_state=?  WHERE id=?", (int(split.id), run_id))
    cta_audit(int(run["guild_id"]), int(run["created_by"]), "cta_split_created", run_id, f"split={split.id}; anotados={len(user_ids)}")
    link = getattr(msg, "jump_url", None) if msg is not None else None
    await say(f"📊 Generé el split de {'este contenido' if is_content else 'esta CTA'} con **{len(user_ids)}** anotado(s)" + (f": {link}" if link else ".") +
              " No se creó ningún rol. Si te anotás ahora, el organizador decide si te suma al split.")


STATS_CHANNEL_ID = int(os.getenv("STATS_CHANNEL_ID", str(cu.STATS_CHANNEL_ID)))
bs.register("stats", "Panel de stats de las CTA", STATS_CHANNEL_ID, "Acá se publica el panel y el hilo de stats al cerrar una CTA")
BOMB_CHANNEL_ID = int(os.getenv("BOMB_CHANNEL_ID", str(cu.BOMB_CHANNEL_ID)))
bs.register("bomb", "Paneles de Bomb", BOMB_CHANNEL_ID, "Acá se publica el panel (con su hilo) para anotar a los Bomb")
BOMB_ROLE_ID = permisos.BOMB_ROLE_ID
COMBAT_LOOTER_ROLE_ID = permisos.COMBAT_LOOTER_ROLE_ID


# ---------- Bomb: panel + hilo para anotar gente del rol Bomb a una CTA ----------
def cta_bomb_embed(run: dict, bombs: list, n: int = 1) -> discord.Embed:
    title = cta_run_title(run)
    emb = discord.Embed(title=f"💣 Bomb {n} · {title}", color=discord.Color.dark_orange(),
                        description=(f"Si tenés el rol <@&{BOMB_ROLE_ID}>, anotate con el botón de abajo o escribiendo `+` en el hilo.\n"
                                     "Quienes se anotan acá van al split y cuentan como anotados en la CTA (aparte de las posiciones de la compo)."))
    emb.add_field(name=f"Anotados ({len(bombs)})", value=("\n".join(f"• <@{u}>" for u in bombs)[:1000] or "Todavía nadie."), inline=False)
    cta_url = f"https://discord.com/channels/{run['guild_id']}/{run['thread_id'] or run['channel_id']}"
    emb.add_field(name="🔗 CTA", value=f"[Hilo de la CTA]({cta_url})", inline=False)
    emb.set_footer(text=f"CTA #{run['id']}")
    return emb


async def cta_bomb_refresh_panel(run_id: int):
    """Actualiza todos los paneles de Bomb de la CTA."""
    run = cta_run_get(run_id)
    if not run:
        return
    for p in await asyncio.to_thread(cu.bomb_panels, DB_PATH, run_id):
        if not p.get("message_id") or not p.get("channel_id"):
            continue
        try:
            ch = bot.get_channel(int(p["channel_id"])) or await bot.fetch_channel(int(p["channel_id"]))
            msg = ch.get_partial_message(int(p["message_id"]))
            await msg.edit(embed=cta_bomb_embed(run, cu.bomb_list(DB_PATH, run_id, int(p["id"])), int(p["n"])), allowed_mentions=CTA_NO_PINGS)
        except Exception as exc:
            print(f"CTA #{run_id}: no pude actualizar el panel de Bomb {p.get('n')}: {exc!r}")


async def cta_bomb_join(user, run_id: int, panel_id: Optional[int] = None, by=None) -> str:
    """Anota a un Bomb. Devuelve el texto para mostrarle a quien lo pidió.
    `by`: organizador que lo anota etiquetándolo («@persona bomb»); en ese caso no se exige el rol."""
    if by is None and (not isinstance(user, discord.Member) or BOMB_ROLE_ID not in {r.id for r in user.roles}):
        return f"🔒 Solo quienes tienen el rol <@&{BOMB_ROLE_ID}> pueden anotarse acá."
    res = await asyncio.to_thread(cu.bomb_add, DB_PATH, run_id, user.id, panel_id)
    who = "Ya estabas" if by is None else f"{user.mention} ya estaba"
    if res == "final":
        return "🏁 Esta CTA ya terminó: no se aceptan más anotados."
    if res == "missing":
        return "No encontré esta CTA."
    if res == "exists":
        return f"✅ {who} anotado como Bomb."
    if res == "regular":
        return f"ℹ️ {who} anotado en una posición de la composición; no hace falta anotarlo como Bomb."
    if res == "cl":
        return f"ℹ️ {who} anotado como Combat Looter. Sacalo primero con `- cl`."
    run = cta_run_get(run_id)
    cta_audit(int(run["guild_id"]), (by or user).id, "bomb_signup", run_id, "" if by is None else f"member={user.id}")
    note = ""
    cog = bot.get_cog("SplitsCog")
    if cog is not None and run.get("status") != "open":
        try:
            state = await cog.add_bomb(cta_id=run_id, user_id=user.id, actor_id=user.id)
            note = {"added": " Ya estás en el split.", "full": " ⚠️ El split está lleno: avisale al organizador.",
                    "closed": " ⚠️ El split ya está cerrado: avisale al organizador."}.get(state, "")
        except Exception as exc:
            print(f"CTA #{run_id}: no pude sumar al Bomb {user.id} al split: {exc!r}")
            note = " ⚠️ No pude sumarte al split: avisale al organizador."
    cta_request_board_refresh(run_id)
    await cta_bomb_refresh_panel(run_id)
    if by is not None:
        return f"💣 Anoté a {user.mention} como Bomb en **{cta_run_title(run)}**.{note}"
    return f"💣 Quedaste anotado como Bomb en **{cta_run_title(run)}**.{note}"


def cta_member_bombs(member, guild_id: int) -> list:
    """Bombs de /bomb que integra la persona (por estar agregada en la bomb o por tener su rol)."""
    import bombs_db as _bdb
    role_ids = {r.id for r in getattr(member, "roles", [])}
    try:
        return [g for g in _bdb.groups(DB_PATH, guild_id) if member.id in g["members"] or g.get("role_id") in role_ids]
    except Exception as exc:
        print(f"No pude leer las bombs registradas: {exc!r}")
        return []


class BombChoiceView(discord.ui.View):
    """Botones para que quien integra varias bombs elija con cuál juega esta CTA. Solo los puede usar esa persona."""
    def __init__(self, run_id: int, user_id: int, groups: list):
        super().__init__(timeout=600)
        self.run_id, self.user_id = run_id, user_id
        for g in groups[:25]:
            b = discord.ui.Button(label=str(g["name"])[:80], style=discord.ButtonStyle.secondary, emoji="💣")
            b.callback = self._make_cb(int(g["id"]), str(g["name"]))
            self.add_item(b)

    def _make_cb(self, bomb_id: int, name: str):
        async def cb(interaction: discord.Interaction):
            if interaction.user.id != self.user_id:
                return await interaction.response.send_message("Esta elección no es para vos.", ephemeral=True)
            ok = await asyncio.to_thread(cu.bomb_set_group, DB_PATH, self.run_id, self.user_id, bomb_id)
            self.stop()
            text = f"💣 <@{self.user_id}> juega esta CTA con **{discord.utils.escape_markdown(name)}**." if ok else "Ya no estás anotado como Bomb en esta CTA."
            await interaction.response.edit_message(content=text, view=None, allowed_mentions=CTA_NO_PINGS)
            if ok:
                cta_request_board_refresh(self.run_id)
        return cb


async def cta_bomb_ask_group(user, run_id: int):
    """Si la persona (recién anotada como Bomb) integra 2 o más bombs: (texto, vista) para preguntarle con cuál juega. Si no, None."""
    run = cta_run_get(run_id)
    if not run or not isinstance(user, discord.Member):
        return None
    groups = await asyncio.to_thread(cta_member_bombs, user, int(run["guild_id"]))
    if len(groups) < 2:
        return None
    return (f"💣 {user.mention}, estás en varias bombs: ¿con cuál jugás **{cta_run_title(run)}**?",
            BombChoiceView(run_id, user.id, groups))


async def cta_bomb_ask_in_channel(channel, user, run_id: int):
    """Pregunta en el canal (hilo) con qué bomb juega; el mensaje se borra solo si no responde."""
    ask = await cta_bomb_ask_group(user, run_id)
    if ask is None:
        return
    try:
        await channel.send(ask[0], view=ask[1], delete_after=600, allowed_mentions=discord.AllowedMentions(users=[user]))
    except discord.HTTPException as exc:
        print(f"CTA #{run_id}: no pude preguntar la bomb de {user.id}: {exc!r}")


async def cta_bomb_leave(user, run_id: int, by=None) -> str:
    """Desanota a un Bomb («- bomb» en el hilo de la CTA). Si ya hay split abierto, también sale de él.
    `by`: organizador que lo saca etiquetándolo («@persona - bomb»)."""
    res = await asyncio.to_thread(cu.bomb_remove, DB_PATH, run_id, user.id)
    if res == "final":
        return "🏁 Esta CTA ya terminó: no se puede desanotar."
    if res == "missing":
        return "No encontré esta CTA."
    if res == "none":
        return "ℹ️ No estabas anotado como Bomb." if by is None else f"ℹ️ {user.mention} no estaba anotado como Bomb."
    run = cta_run_get(run_id)
    cta_audit(int(run["guild_id"]), (by or user).id, "bomb_leave", run_id, "" if by is None else f"member={user.id}")
    note = ""
    cog = bot.get_cog("SplitsCog")
    if cog is not None and run.get("status") != "open":
        import splits_db as _sdb
        try:
            s = await cog.run(_sdb.find_by_cta, run_id)
            if s is not None:
                removed, _ = await cog.run(_sdb.remove_people, s.id, [user.id])
                if removed:
                    await cog.sync_split(s.id)
                    note = " También saliste del split."
        except Exception as exc:
            print(f"CTA #{run_id}: no pude sacar al Bomb {user.id} del split: {exc!r}")
            note = " ⚠️ No pude sacarte del split: avisale al organizador."
    cta_request_board_refresh(run_id)
    if by is not None:
        return f"👋 Saqué a {user.mention} de los Bomb de **{cta_run_title(run)}**.{note.replace('También saliste', 'También salió')}"
    return f"👋 Te desanotaste como Bomb de **{cta_run_title(run)}**.{note}"


async def cta_cl_join(user, run_id: int, by=None) -> str:
    """Anota a un Combat Looter («cl» en el hilo de la CTA): entra al split como looter.
    `by`: organizador que lo anota etiquetándolo («@persona cl»); en ese caso no se exige el rol."""
    if by is None and (not isinstance(user, discord.Member) or COMBAT_LOOTER_ROLE_ID not in {r.id for r in user.roles}):
        return f"🔒 Solo quienes tienen el rol <@&{COMBAT_LOOTER_ROLE_ID}> pueden anotarse como Combat Looter."
    res = await asyncio.to_thread(cu.cl_add, DB_PATH, run_id, user.id)
    who = "Ya estabas" if by is None else f"{user.mention} ya estaba"
    if res == "final":
        return "🏁 Esta CTA ya terminó: no se aceptan más anotados."
    if res == "missing":
        return "No encontré esta CTA."
    if res == "exists":
        return f"✅ {who} anotado como Combat Looter."
    if res == "regular":
        return f"ℹ️ {who} anotado en una posición de la composición. Para pasar a Combat Looter, salí primero de la posición."
    if res == "bomb":
        return f"ℹ️ {who} anotado como Bomb. Sacalo primero con `- bomb`."
    run = cta_run_get(run_id)
    cta_audit(int(run["guild_id"]), (by or user).id, "cl_signup", run_id, "" if by is None else f"member={user.id}")
    note = ""
    cog = bot.get_cog("SplitsCog")
    if cog is not None and run.get("status") != "open":
        try:
            state = await cog.add_looter(cta_id=run_id, user_id=user.id, actor_id=(by or user).id)
            note = {"added": " Ya está en el split como looter.", "full": " ⚠️ El split está lleno: avisale al organizador.",
                    "closed": " ⚠️ El split ya está cerrado: avisale al organizador."}.get(state, "")
        except Exception as exc:
            print(f"CTA #{run_id}: no pude sumar al Combat Looter {user.id} al split: {exc!r}")
            note = " ⚠️ No pude sumarlo al split: avisale al organizador."
    cta_request_board_refresh(run_id)
    if by is not None:
        return f"🪙 Anoté a {user.mention} como Combat Looter en **{cta_run_title(run)}**.{note}"
    return f"🪙 Quedaste anotado como Combat Looter en **{cta_run_title(run)}**.{note}"


async def cta_cl_leave(user, run_id: int, by=None) -> str:
    """Desanota a un Combat Looter («- cl»). Si ya hay split abierto, también sale de él."""
    res = await asyncio.to_thread(cu.cl_remove, DB_PATH, run_id, user.id)
    if res == "final":
        return "🏁 Esta CTA ya terminó: no se puede desanotar."
    if res == "missing":
        return "No encontré esta CTA."
    if res == "none":
        return "ℹ️ No estabas anotado como Combat Looter." if by is None else f"ℹ️ {user.mention} no estaba anotado como Combat Looter."
    run = cta_run_get(run_id)
    cta_audit(int(run["guild_id"]), (by or user).id, "cl_leave", run_id, "" if by is None else f"member={user.id}")
    note = ""
    cog = bot.get_cog("SplitsCog")
    if cog is not None and run.get("status") != "open":
        import splits_db as _sdb
        try:
            s = await cog.run(_sdb.find_by_cta, run_id)
            if s is not None:
                removed, _ = await cog.run(_sdb.remove_people, s.id, [user.id])
                if removed:
                    await cog.sync_split(s.id)
                    note = " También salió del split."
        except Exception as exc:
            print(f"CTA #{run_id}: no pude sacar al Combat Looter {user.id} del split: {exc!r}")
            note = " ⚠️ No pude sacarlo del split: avisale al organizador."
    cta_request_board_refresh(run_id)
    if by is not None:
        return f"👋 Saqué a {user.mention} de los Combat Looter de **{cta_run_title(run)}**.{note}"
    return f"👋 Te desanotaste como Combat Looter de **{cta_run_title(run)}**.{note}"


class BombPanelView(discord.ui.View):
    """Botón persistente del panel de Bomb: la CTA se busca por el id del mensaje."""
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Anotarme como Bomb", style=discord.ButtonStyle.danger, custom_id="bomb:join", emoji="💣")
    async def join(self, interaction: discord.Interaction, button: discord.ui.Button):
        p = cu.bomb_panel_by(DB_PATH, message_id=interaction.message.id) if interaction.message else None
        if not p:
            return await interaction.response.send_message("No encontré la CTA de este panel.", ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        text = await cta_bomb_join(interaction.user, int(p["cta_id"]), int(p["id"]))
        await interaction.followup.send(text, ephemeral=True, allowed_mentions=CTA_NO_PINGS)
        ask = await cta_bomb_ask_group(interaction.user, int(p["cta_id"])) if text.startswith("💣") else None
        if ask is not None:
            await interaction.followup.send(ask[0], view=ask[1], ephemeral=True, allowed_mentions=CTA_NO_PINGS)


async def cta_handle_bomb_message(message: discord.Message) -> bool:
    """Mensajes de un hilo de Bomb: «+» (o similar) anota a quien lo escribe. True si el hilo es de Bomb."""
    p = cu.bomb_panel_by(DB_PATH, thread_id=message.channel.id)
    if not p:
        return False
    if cu.is_bomb_join_text(message.content):
        text = await cta_bomb_join(message.author, int(p["cta_id"]), int(p["id"]))
        if text.startswith("💣"):
            try:
                await message.add_reaction("💣")
            except Exception:
                pass
            await cta_bomb_ask_in_channel(message.channel, message.author, int(p["cta_id"]))
        else:
            await cta_reply_short(message, text, 10)
    return True




def is_council_or_caller(member) -> bool:
    return isinstance(member, discord.Member) and (
        is_council_or_admin(member) or any(r.id == CALLER_ROLE_ID for r in member.roles))


class CTAFinalConfirmView(discord.ui.View):
    """Confirmación privada para «Cerrar CTA» / «Cancelar CTA» (evita un clic por error)."""
    def __init__(self, run_id: int, state: str, user_id: int):
        super().__init__(timeout=120)
        self.run_id, self.state, self.user_id, self.used = run_id, state, user_id, False
        ok = discord.ui.Button(label="Sí, cerrar CTA" if state == "finished" else "Sí, cancelar CTA",
                               style=discord.ButtonStyle.success if state == "finished" else discord.ButtonStyle.danger)
        no = discord.ui.Button(label="Volver", style=discord.ButtonStyle.secondary)
        ok.callback, no.callback = self._ok, self._no
        self.add_item(ok)
        self.add_item(no)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("Esta confirmación es de otra persona.", ephemeral=True)
            return False
        return True

    async def _no(self, interaction: discord.Interaction):
        self.used = True
        await interaction.response.edit_message(content="Listo, no se cambió nada.", view=None)

    async def _ok(self, interaction: discord.Interaction):
        if self.used:
            return await interaction.response.send_message("Ya lo hiciste.", ephemeral=True)
        self.used = True
        await interaction.response.edit_message(content="⏳ Procesando…", view=None)
        if self.state == "finished":
            text, offer_delete = await cta_finish_run(self.run_id, interaction.user.id)
        else:
            text, offer_delete = await cta_abort_run(self.run_id, interaction.user.id), False
        if offer_delete:
            await interaction.edit_original_response(content=text + "\n\n¿Querés borrar el mensaje de la CTA del canal? (El split y las stats no se tocan.)",
                                                     view=CTADeleteMessageView(self.run_id, interaction.user.id))
        else:
            await interaction.edit_original_response(content=text, view=None)


class CTADeleteMessageButton(discord.ui.DynamicItem[discord.ui.Button], template=r"cta:delmsg:(?P<act>ok|no):(?P<run>\d+):(?P<user>\d+)"):
    """Botones «Borrar mensaje de la CTA» / «Dejarlo». Persistentes: siguen andando aunque pase el tiempo o se reinicie el bot."""
    def __init__(self, act: str, run_id: int, user_id: int):
        self.act, self.run_id, self.user_id = act, int(run_id), int(user_id)
        super().__init__(discord.ui.Button(label="Borrar mensaje de la CTA" if act == "ok" else "Dejarlo",
                                           style=discord.ButtonStyle.danger if act == "ok" else discord.ButtonStyle.secondary,
                                           custom_id=f"cta:delmsg:{act}:{self.run_id}:{self.user_id}"))

    @classmethod
    async def from_custom_id(cls, interaction: discord.Interaction, item: discord.ui.Button, match):
        return cls(match["act"], int(match["run"]), int(match["user"]))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("Esto es de otra persona.", ephemeral=True)
            return False
        return True

    async def callback(self, interaction: discord.Interaction):
        if self.act == "no":
            return await interaction.response.edit_message(content="👍 El mensaje de la CTA queda en el canal.", view=None)
        run = cta_run_get(self.run_id)
        if not run:
            return await interaction.response.edit_message(content="No encontré esta CTA.", view=None)
        await interaction.response.edit_message(content="⏳ Borrando…", view=None)
        ok = await cta_delete_message(run)
        cta_audit(int(run["guild_id"]), interaction.user.id, "cta_message_deleted", self.run_id, f"ok={ok}")
        await interaction.edit_original_response(content="🗑️ Mensaje de la CTA borrado." if ok else "⚠️ No pude borrar el mensaje (¿ya no existe o me falta permiso?).", view=None)


def CTADeleteMessageView(run_id: int, user_id: int) -> discord.ui.View:
    view = discord.ui.View(timeout=None)
    view.add_item(CTADeleteMessageButton("ok", run_id, user_id))
    view.add_item(CTADeleteMessageButton("no", run_id, user_id))
    return view


async def cta_delete_thread(run: dict) -> bool:
    """Borra el hilo de inscripción de la CTA y lo desvincula (los links pasan a apuntar al canal)."""
    if not run.get("thread_id"):
        return True
    thread = await cta_get_thread(run)
    if thread is not None:
        try:
            await thread.delete()
        except discord.NotFound:
            pass
        except Exception as exc:
            print(f"CTA #{run['id']}: no pude borrar el hilo: {exc!r}")
            return False
    db_execute("UPDATE cta_runs SET thread_id=NULL WHERE id=?", (int(run["id"]),))
    run["thread_id"] = None
    return True


async def cta_delete_message(run: dict) -> bool:
    """Borra los mensajes del panel de la CTA del canal (principal, primer mensaje y continuaciones) y su hilo de inscripción.
    No toca el split ni las stats."""
    try:
        ch = bot.get_channel(int(run["channel_id"])) or await bot.fetch_channel(int(run["channel_id"]))
        await cta_delete_thread(run)
    except Exception as exc:
        print(f"CTA #{run['id']}: no pude borrar el mensaje: {exc!r}")
        return False
    try:
        extra = [int(x) for x in json.loads(run.get("panel_extra_ids_json") or "[]")]
    except Exception:
        extra = []
    ok = True
    for mid in [run.get("panel_head_id"), run.get("message_id")] + extra:
        if not mid:
            continue
        cta_board_sent.pop(int(mid), None)
        try:
            await ch.get_partial_message(int(mid)).delete()
        except discord.NotFound:
            pass
        except Exception as exc:
            print(f"CTA #{run['id']}: no pude borrar el mensaje {mid}: {exc!r}")
            ok = False
    db_execute("UPDATE cta_runs SET panel_extra_ids_json='[]' WHERE id=?", (int(run["id"]),))
    return ok


async def cta_ask_final(interaction: discord.Interaction, run_id: Optional[int], state: str):
    run = cta_run_get(run_id) if run_id else None
    own_content = bool(run) and run.get("kind") == "content" and int(run["created_by"]) == interaction.user.id     # quien lanzó el /content
    if not (is_council_or_caller(interaction.user) or own_content):
        return await interaction.response.send_message("🔒 Solo el Council y el Caller (y quien lanzó el /content) pueden usar este botón.", ephemeral=True)
    if not run:
        return await interaction.response.send_message("No encontré esta CTA.", ephemeral=True)
    if run.get("final_state") is not None or run["status"] == "cancelled":
        return await interaction.response.send_message("Esta CTA ya fue cerrada o cancelada.", ephemeral=True)
    title = cta_run_title(run)
    if state == "finished" and run.get("kind") == "content":
        text = f"¿Cerrar **{title}**? Ya no se aceptan más anotados."
    elif state == "finished":
        text = (f"¿Cerrar **{title}**? Se crea el panel y el hilo de stats y ya no se aceptan más anotados."
                + (" Además termina la inscripción ahora." if run["status"] == "open" else ""))
    else:
        w = cta_word(run)
        text = ((f"¿Cancelar **{title}**? Se borra el contenido, queda un registro de «Contenido cancelado» en el canal de splits "
                 if w == "Contenido" else
                 f"¿Cancelar **{title}**? Se borra la CTA, queda un registro de «CTA cancelada» en el canal de splits ")
                + "y el split (si existe) queda cancelado, sin poder pagarse.")
    await interaction.response.send_message(text, view=CTAFinalConfirmView(int(run_id), state, interaction.user.id), ephemeral=True)


CTA_VOICE_FROM_ID = int(os.getenv("CTA_VOICE_FROM_ID", "1257910727843250177"))
CTA_VOICE_TO_ID = int(os.getenv("CTA_VOICE_TO_ID", "1257899850327130244"))


async def cta_move_voice_after_close(run: dict):
    """Al cerrar la CTA: mueve a todos los del voice de la CTA al voice de después."""
    guild = bot.get_guild(int(run["guild_id"]))
    if guild is None:
        return
    src, dst = guild.get_channel(CTA_VOICE_FROM_ID), guild.get_channel(CTA_VOICE_TO_ID)
    if not isinstance(src, discord.VoiceChannel) or not isinstance(dst, (discord.VoiceChannel, discord.StageChannel)):
        print(f"CTA #{run['id']}: no encuentro los voice para mover ({CTA_VOICE_FROM_ID} → {CTA_VOICE_TO_ID}).")
        return
    for m in list(src.members):
        try:
            await m.move_to(dst, reason=f"CTA #{run['id']} cerrada")
        except Exception as exc:
            print(f"CTA #{run['id']}: no pude mover a {m.id}: {exc!r}")


async def cta_finish_run(run_id: int, actor_id: int):
    """Botón «Cerrar CTA». Devuelve (texto para quien lo apretó, si corresponde ofrecer borrar el mensaje)."""
    run = cta_run_get(run_id)
    if not run:
        return "No encontré esta CTA.", False
    if run["status"] == "open":
        await cta_close_run(run_id, reason=f"finish:{actor_id}")
    res = await asyncio.to_thread(cu.begin_final, DB_PATH, run_id, "finished", actor_id)
    if res != "ok":
        return "Esta CTA ya estaba cerrada o cancelada.", False
    run = cta_run_get(run_id)
    cta_audit(int(run["guild_id"]), actor_id, "cta_finished", run_id, "")
    voice = bot.get_cog("CTAVoiceCog")
    if voice is not None:
        await voice.stop_run(run_id)
    await cta_move_voice_after_close(run)                 # después de cortar el seguimiento de voz
    is_content = run.get("kind") == "content"             # /content: solo el split (sin panel de stats ni tareas)
    stats_note = "" if is_content else await cta_create_stats_panel_once(run, actor_id)   # normalmente ya existe desde que cerró la inscripción
    await cta_post_voice_lists(run_id)                                    # recién ahora hay datos de voz completos
    await cta_delete_thread(run)                          # el hilo donde se anotaron se borra al cerrar la CTA
    try:
        await cta_refresh_board(run_id)
    except Exception as exc:
        print(f"CTA #{run_id}: no pude refrescar el tablero final: {exc!r}")
    await cta_refresh_panel(bot, run_id)
    # ya no se crean las tareas «Repartir el split» ni «Revisar el combat log» (ni en /cta ni en /content)
    return f"🏁 **{cta_run_title(run)}** {'cerrado' if is_content else 'cerrada'}. {stats_note}".rstrip(), True


def _stats_thread_mention(run_id: int) -> str:
    row = db_fetchall("SELECT stats_thread_id FROM cta_runs WHERE id=?", (run_id,))
    return f"<#{row[0]['stats_thread_id']}>" if row and row[0]["stats_thread_id"] else "el hilo de stats"


async def cta_create_stats_panel_once(run: dict, actor_id: int) -> str:
    """Crea el panel + hilo de stats una sola vez por CTA (se reclama de forma atómica; si falla, se puede reintentar)."""
    run_id = int(run["id"])
    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        claimed = conn.execute("UPDATE cta_runs SET stats_state=-1 WHERE id=? AND stats_state IS NULL AND stats_thread_id IS NULL", (run_id,)).rowcount
        conn.commit()
    if not claimed:
        return f"Panel de stats: {_stats_thread_mention(run_id)}."
    try:
        note = await cta_create_stats_panel(run, actor_id)
    except Exception as exc:
        print(f"CTA #{run_id}: falló el panel de stats: {exc!r}")
        note = "⚠️ No pude crear el panel de stats."
    ok = bool(db_fetchall("SELECT 1 FROM cta_runs WHERE id=? AND stats_thread_id IS NOT NULL", (run_id,)))
    db_execute("UPDATE cta_runs SET stats_state=? WHERE id=?", (1 if ok else None, run_id))   # sin hilo: queda libre para reintentar al terminar la CTA
    return note


async def cta_post_voice_lists(run_id: int):
    """Al terminar la CTA (recién ahí hay datos de voz completos): el hilo de stats solo muestra los warnings automáticos,
    agrupados por caso (anotados sin voz, en voz sin anotar, sin killboard, otra arma, skippers)."""
    kb_cog = bot.get_cog("KillboardCog")
    if kb_cog is not None:
        await kb_cog.refresh_auto_warnings(run_id)


async def cta_create_stats_panel(run: dict, actor_id: int) -> str:
    """Panel + hilo de stats en el canal fijo, y tareas para el Staff (killboard y conectados). Devuelve una línea de resultado."""
    run_id = int(run["id"])
    guild = bot.get_guild(int(run["guild_id"]))
    if guild is None:
        return "⚠️ No pude crear el panel de stats (no veo el servidor)."
    ch = guild.get_channel(bs.get("stats"))
    if ch is None:
        try:
            ch = await bot.fetch_channel(bs.get("stats"))
        except Exception:
            return f"⚠️ No encuentro el canal de stats (<#{bs.get("stats")}>)."
    title = cta_run_title(run)
    people = await asyncio.to_thread(cu.positions, DB_PATH, run_id)
    by_role: dict = {}
    for p in people:
        by_role[p["role_name"] or "Sin posición"] = by_role.get(p["role_name"] or "Sin posición", 0) + 1
    roles_text = " · ".join(f"{k}: {v}" for k, v in sorted(by_role.items(), key=lambda kv: -kv[1])) or "—"
    cta_url = f"https://discord.com/channels/{run['guild_id']}/{run['thread_id'] or run['channel_id']}"
    emb = discord.Embed(title=f"📊 {title}", color=discord.Color(0x5865F2),
                        description=f"Composición: **{run['composition_name']}**\nInscripción cerrada · <t:{int(datetime.now(timezone.utc).timestamp())}:f>")
    emb.add_field(name="👥 Anotados", value=str(len(people)), inline=True)
    emb.add_field(name="🗡️ Killboard", value="⏳ Sin cargar", inline=True)
    emb.add_field(name="📋 Conectados", value="⏳ Sin cargar", inline=True)
    emb.add_field(name="🚫 Skippers", value="—", inline=True)
    emb.add_field(name="🎭 Posiciones", value=roles_text[:1000], inline=False)
    emb.add_field(name="🔗 CTA", value=f"[Hilo de la CTA]({cta_url})", inline=False)
    emb.set_footer(text=f"CTA #{run_id}")
    try:
        import killboards as _kbm
        kb_cog = bot.get_cog("KillboardCog")
        panel_view = _kbm.StatsPanelView(kb_cog) if kb_cog is not None else None
        msg = await ch.send(embed=emb, view=panel_view, allowed_mentions=CTA_NO_PINGS) if panel_view else await ch.send(embed=emb, allowed_mentions=CTA_NO_PINGS)
        thread = await msg.create_thread(name=f"Stats {title}"[:100], auto_archive_duration=10080)
    except Exception as exc:
        print(f"CTA #{run_id}: no pude crear el panel de stats: {exc!r}")
        return "⚠️ No pude crear el panel de stats (revisá los permisos del bot en ese canal)."
    db_execute("UPDATE cta_runs SET stats_channel_id=?, stats_message_id=?, stats_thread_id=? WHERE id=?", (ch.id, msg.id, thread.id, run_id))
    try:
        await thread.send("📊 Acá se cargan el killboard y la lista de conectados de esta CTA (botones del panel, o soltá acá el .txt de conectados). El Staff tiene dos tareas pendientes.",
                          allowed_mentions=CTA_NO_PINGS)
    except Exception:
        pass
    cog = bot.get_cog("EncargosCog")
    if cog is not None:
        try:
            panel_link = f"https://discord.com/channels/{run['guild_id']}/{ch.id}/{msg.id}"
            await cog.create(text=f"Cargar el killboard de {title} (botón del panel de stats)", created_by=actor_id, source=f"cta:{run_id}:killboard",
                             link=panel_link)
            await cog.create(text=f"Cargar la lista de conectados de {title} (bloc de notas en el hilo de stats)", created_by=actor_id,
                             source=f"cta:{run_id}:conectados", link=panel_link)
        except Exception as exc:
            print(f"CTA #{run_id}: no pude crear la tarea del killboard: {exc!r}")
    return f"Panel de stats creado: {thread.mention}."


async def cta_delete_msg_and_thread(run_id: int, channel_id, message_id, thread_id) -> None:
    """Borra un hilo y el mensaje que lo inició (panel de stats, bomb, combatlog, split...). Nunca lanza errores."""
    th = None
    if thread_id:
        try:
            th = bot.get_channel(int(thread_id)) or await bot.fetch_channel(int(thread_id))
        except discord.NotFound:
            th = None
        except Exception as exc:
            print(f"CTA #{run_id}: no pude buscar el hilo {thread_id}: {exc!r}")
    parent_id = channel_id or getattr(th, "parent_id", None)
    if th is not None:
        try:
            await th.delete()
        except discord.NotFound:
            pass
        except Exception as exc:
            print(f"CTA #{run_id}: no pude borrar el hilo {thread_id}: {exc!r}")
    if message_id and parent_id:
        try:
            ch = bot.get_channel(int(parent_id)) or await bot.fetch_channel(int(parent_id))
            await (await ch.fetch_message(int(message_id))).delete()
        except discord.NotFound:
            pass
        except Exception as exc:
            print(f"CTA #{run_id}: no pude borrar el mensaje {message_id}: {exc!r}")


async def cta_abort_run(run_id: int, actor_id: int) -> str:
    """Botón «Cancelar CTA»: borra la CTA, sus tareas e hilos (stats, bomb, combatlog, split) y deja solo el registro en el
    canal de splits; el split (si existe) queda cancelado."""
    run = cta_run_get(run_id)
    if not run:
        return "No encontré esta CTA."
    res = await asyncio.to_thread(cu.begin_final, DB_PATH, run_id, "cancelled", actor_id)
    if res != "ok":
        return "Esta CTA ya estaba cerrada o cancelada."
    cta_audit(int(run["guild_id"]), actor_id, "cta_cancelled", run_id, "")
    voice = bot.get_cog("CTAVoiceCog")
    if voice is not None:
        await voice.stop_run(run_id)
    tasks_deleted = 0
    enc = bot.get_cog("EncargosCog")
    if enc is not None:                                   # las tareas del Staff que ya había generado esta CTA dejan de tener sentido
        try:
            tasks_deleted = await enc.cancel_by_prefix(f"cta:{run_id}:", actor_id, f"cancelada porque <@{actor_id}> canceló la CTA #{run_id}", log=False)
        except Exception as exc:
            print(f"CTA #{run_id}: no pude cancelar sus tareas: {exc!r}")
    import splits_db as _sdb
    title = cta_run_title(run)
    cog = bot.get_cog("SplitsCog")
    split, split_note = None, ""
    if cog is not None:
        try:
            split = await cog.run(_sdb.find_by_cta, run_id)
            if split is not None:
                r = await cog.run(_sdb.cancel_split, split.id, actor_id)
                if r == "cancelled":                      # cancelado: se borran su panel y su hilo (queda el registro de la CTA)
                    await cta_delete_msg_and_thread(run_id, split.channel_id, split.message_id, split.thread_id)
                    split_note = "Split cancelado y borrado."
                elif r in ("closed", "closing"):
                    split_note = "⚠️ El split ya estaba pagado o pagándose: no se pudo cancelar."
        except Exception as exc:
            print(f"CTA #{run_id}: error cancelando el split: {exc!r}")
            split_note = "⚠️ No pude cancelar el split, revisalo a mano."
    signups = [int(x["user_id"]) for x in cta_get_signups(run_id)]
    mentions = " ".join(f"<@{u}>" for u in signups)
    if len(mentions) > 1500:
        mentions = mentions[:1500].rsplit(" ", 1)[0] + " …"
    is_content = run.get("kind") == "content"
    record = (f"🛑 **{'Contenido cancelado' if is_content else 'CTA cancelada'}** · {title} ({run['composition_name']})\n"
              f"{'Cancelado' if is_content else 'Cancelada'} por <@{actor_id}> · <t:{int(datetime.now(timezone.utc).timestamp())}:f>\n"
              f"Anotados: **{len(signups)}**" + (f"\n{mentions}" if mentions else "") + (f"\n{split_note}" if split_note else "")
              + (f"\nTareas borradas: **{tasks_deleted}**" if tasks_deleted else ""))
    rec_ch = None
    if cog is not None:
        rec_ch = await cog._get_channel(split.channel_id if split is not None else cog.channel_id)
    if rec_ch is not None:
        try:
            await rec_ch.send(record, allowed_mentions=CTA_NO_PINGS)
        except Exception as exc:
            print(f"CTA #{run_id}: no pude dejar el registro de cancelación: {exc!r}")
    deleted = await cta_delete_message(run)
    for kind in ("stats", "bomb", "combatlog"):             # paneles e hilos que creó la CTA
        await cta_delete_msg_and_thread(run_id, run.get(f"{kind}_channel_id"), run.get(f"{kind}_message_id"), run.get(f"{kind}_thread_id"))
    await cta_delete_msg_and_thread(run_id, None, run.get("combatlog_priv_message_id"), run.get("combatlog_priv_thread_id"))
    if is_content:
        return f"🛑 **{title}** cancelado. " + (split_note + " " if split_note else "") + ("Se borró el contenido." if deleted else "⚠️ No pude borrar el mensaje del contenido.")
    return f"🛑 **{title}** cancelada. " + (split_note + " " if split_note else "") + ("Se borró la CTA." if deleted else "⚠️ No pude borrar el mensaje de la CTA.")


async def cta_ensure_thread_and_board(run_id: int):
    """Recupera una CTA abierta tras un reinicio: hilo, instrucciones y tablero."""
    run = cta_run_get(run_id)
    if not run or run["status"] != "open":
        return
    if not run.get("thread_id") and run.get("message_id"):
        guild = bot.get_guild(int(run["guild_id"]))
        channel = guild.get_channel(int(run["channel_id"])) if guild else None
        if channel is not None and hasattr(channel, "get_partial_message"):
            try:
                thread = await channel.get_partial_message(int(run["message_id"])).create_thread(
                    name=cta_run_title(run)[:100], auto_archive_duration=1440)
                db_execute("UPDATE cta_runs SET thread_id=? WHERE id=?", (thread.id, run_id))
            except (discord.Forbidden, discord.HTTPException) as exc:
                print(f"CTA #{run_id}: no pude crear el hilo al recuperar: {exc}")
                return
        run = cta_run_get(run_id)
    if not run.get("thread_id"):
        return
    thread = await cta_get_thread(run)
    if thread is not None and hasattr(thread, "join"):
        try:
            await thread.join()      # asegura que el bot siga recibiendo los mensajes del hilo
        except discord.HTTPException:
            pass
    ids = json.loads(run.get("board_message_ids_json") or "[]")
    if not ids:
        thread = await cta_get_thread(run)
        if thread is not None:
            snapshot = json.loads(run["snapshot_json"])
            try:
                await thread.send(cta_instructions_text(run, len(snapshot["slots"])), allowed_mentions=CTA_NO_PINGS)
            except Exception as exc:
                print(f"CTA #{run_id}: no pude publicar las instrucciones: {exc}")
    await cta_refresh_board(run_id)
    await cta_refresh_panel(bot, run_id)


async def cta_reply_short(message: discord.Message, text: str, seconds: int = 12):
    """Respuesta breve que se borra sola, para no llenar el hilo."""
    try:
        await message.reply(text, mention_author=False, delete_after=seconds, allowed_mentions=CTA_NO_PINGS)
    except discord.HTTPException:
        try:
            await message.channel.send(text, delete_after=seconds, allowed_mentions=CTA_NO_PINGS)
        except discord.HTTPException:
            pass


async def cta_ack_ok(message: discord.Message, fallback_text: str):
    """Confirma con una reacción ✅ (sin mensajes extra). Si no se puede reaccionar, responde breve."""
    try:
        await message.add_reaction("✅")
    except discord.HTTPException:
        await cta_reply_short(message, fallback_text, 8)


async def cta_ack_fail(message: discord.Message, fallback_text: str):
    """Rechazo simple (posición ocupada o inexistente) con una reacción ❌, para no llenar el hilo en plena inscripción."""
    try:
        await message.add_reaction("❌")
    except discord.HTTPException:
        await cta_reply_short(message, fallback_text, 8)


CTA_ADD_TIME_RE = re.compile(r"^!agregartiempo\b\s*(.*)$", re.I | re.S)
CTA_VOICE_RE = re.compile(r"^!voice\s*$", re.I)
CTA_LOCK_RE = re.compile(r"^!(un)?lock\b\s*(.*)$", re.I | re.S)
CTA_FREE_RE = re.compile(r"^!(no)?libre\b\s*(.*)$", re.I | re.S)
CTA_FREE_CORE_RE = re.compile(r"^!liberar\s*1\s*y\s*2\s*$", re.I)
CTA_FLEX_RE = re.compile(r"^!flex\b\s*(.*)$", re.I | re.S)


def cta_slot_played_role(slot: dict) -> Optional[int]:
    """Rol de juego (de los que se eligen como main) de una posición de la CTA."""
    return _mrdb_recruit.slot_role(cu.required_role(slot.get("role_ids")), slot.get("role_name"))


async def cta_flex_notice(message: discord.Message, run: dict, member: discord.Member, slot: dict):
    """Si alguien se anota en una posición que no es de su rol main, avisa en el hilo que está jugando Flex."""
    if run.get("kind") == "content":
        return
    played = cta_slot_played_role(slot)
    if played is None:
        return
    try:
        main = await asyncio.to_thread(_mrdb_recruit.get_main, DB_PATH, member.id)
    except Exception:
        return
    if not main or int(main["role_id"]) == played:
        return
    text = (f"🔄 {member.mention} está jugando **Flex**: se anotó de **{_mrdb_recruit.role_name(played)}** "
            f"y su main es **{_mrdb_recruit.role_name(main['role_id'])}**.")
    try:
        await message.reply(text, mention_author=False, allowed_mentions=CTA_NO_PINGS)
    except discord.HTTPException:
        pass


async def cta_flex_list(message: discord.Message, run: dict, arg: str):
    """«!flex @Rol» (o el nombre; varios separados por coma) en el hilo: anotados en posiciones de ese rol que no es su main.
    «!flex» solo: todos los anotados fuera de su main, agrupados por el rol que juegan."""
    wanted = [r.id for r in message.role_mentions if r.id in _mrdb_recruit.MAIN_ROLES]
    bad = [r for r in message.role_mentions if r.id not in _mrdb_recruit.MAIN_ROLES]
    for name in [p.strip().lstrip("@").strip() for p in re.sub(r"<@&\d+>", "", arg or "").split(",") if p.strip().lstrip("@").strip()]:
        hit = next((rid for rid, n in _mrdb_recruit.MAIN_ROLES.items() if n.casefold() == name.casefold()), None)
        hit = hit if hit is not None else _mrdb_recruit.parse_main(name)
        if hit is None:
            return await cta_reply_short(message, f"No encuentro el rol **{discord.utils.escape_markdown(name)}**. Usá `!flex @Rol` (ej: `!flex @Dps`).", 12)
        wanted.append(hit)
    if bad and not wanted:
        return await cta_reply_short(message, ", ".join(r.mention for r in bad) + " no es un rol de juego. Usá `!flex @Rol` (ej: `!flex @Dps`).", 12)
    wanted = list(dict.fromkeys(wanted))
    snapshot = json.loads(run["snapshot_json"])
    by_key = {cta_slot_key(s): (n, s) for n, s in cta_number_slots(snapshot["slots"])}
    signups = cta_get_signups(int(run["id"]))
    mains = await asyncio.to_thread(_mrdb_recruit.get_mains, DB_PATH, [s["user_id"] for s in signups])
    flex: dict = {}
    no_main = 0
    for su in signups:
        hit = by_key.get(su["slot_key"])
        if hit is None:
            continue
        number, slot = hit
        played = cta_slot_played_role(slot)
        if played is None or (wanted and played not in wanted):
            continue
        main = mains.get(int(su["user_id"]))
        if main is None:
            no_main += 1
        elif main != played:
            flex.setdefault(played, []).append((number, int(su["user_id"]), main))
    scope = ", ".join(f"**{_mrdb_recruit.role_name(r)}**" for r in wanted) if wanted else "ningún rol"
    if not flex:
        lines = [f"🔄 Nadie anotado de {scope} está jugando Flex." if wanted else "🔄 Nadie anotado está jugando Flex (todos en su main)."]
    else:
        total = sum(len(v) for v in flex.values())
        lines = [f"🔄 **Jugando Flex** ({total})" + (f" · {scope}" if wanted else "") + ":"]
        for played in sorted(flex, key=lambda r: _mrdb_recruit.role_name(r)):
            lines.append(f"\n**{_mrdb_recruit.role_name(played)}** ({len(flex[played])})")
            for number, uid, main in sorted(flex[played]):
                lines.append(f"• `{number}` <@{uid}> — main {_mrdb_recruit.role_name(main)}")
    if no_main:
        lines.append(f"\n_{no_main} anotado(s) sin rol main cargado (no se cuentan)._")
    chunk = ""
    for line in lines:
        if len(chunk) + len(line) + 1 > 1900:
            await message.channel.send(chunk, allowed_mentions=CTA_NO_PINGS)
            chunk = ""
        chunk += line + "\n"
    if chunk:
        try:
            await message.reply(chunk, mention_author=False, allowed_mentions=CTA_NO_PINGS)
        except discord.HTTPException:
            await message.channel.send(chunk, allowed_mentions=CTA_NO_PINGS)


async def cta_extend_close(run: dict, member, arg: Optional[str]):
    """Suma tiempo a la inscripción abierta. Devuelve (ok, texto, minutos, nuevo_cierre). Usado por !agregartiempo y el botón del panel."""
    if not cta_is_organizer(member):
        return False, "🔒 Solo Staff, Caller y Council pueden agregar tiempo.", 0, None
    if run["status"] != "open":
        return False, "🔒 Las inscripciones de esta CTA ya cerraron: no se puede agregar tiempo.", 0, None
    try:
        extra = cu.parse_extra_minutes(arg)
    except ValueError as exc:
        return False, f"❌ {exc}", 0, None
    now = datetime.now(timezone.utc)
    new_close = _cta_parse_dt(run["closes_at"]) + timedelta(minutes=extra)
    if (new_close - now).total_seconds() > CTA_MAX_MINUTES * 60:
        return False, "❌ Las inscripciones no pueden quedar abiertas más de 23:59 desde ahora.", 0, None
    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        changed = conn.execute("UPDATE cta_runs SET closes_at=? WHERE id=? AND status='open'", (new_close.isoformat(), int(run["id"]))).rowcount
        conn.commit()
    if not changed:
        return False, "🔒 Las inscripciones ya cerraron: no se puede agregar tiempo.", 0, None
    cta_audit(int(run["guild_id"]), member.id, "cta_add_time", int(run["id"]), f"+{extra} min -> {new_close.isoformat()}")
    cta_request_board_refresh(int(run["id"]), delay=0.5)
    ts = int(new_close.timestamp())
    return True, f"⏱️ {member.mention} agregó **{extra} min**: las inscripciones ahora cierran <t:{ts}:t> (<t:{ts}:R>).", extra, new_close


async def cta_add_time(message: discord.Message, run: dict, arg: str):
    """«!agregartiempo [tiempo]» dentro del hilo: suma tiempo a la inscripción abierta (Staff, Caller, Council)."""
    ok, text, _, _ = await cta_extend_close(run, message.author, arg)
    if not ok:
        return await cta_reply_short(message, text, 12)
    try:
        await message.channel.send(text, allowed_mentions=CTA_NO_PINGS)
    except discord.HTTPException:
        pass


async def cta_free_core_parties(message: discord.Message, run: dict):
    """«!liberar1y2» dentro del hilo: la Party 1 y 2 dejan de ser solo para Core en esta CTA (Staff, Caller, Council).
    Los roles que pide cada posición (tank, healer, dps…) se siguen respetando."""
    if not cta_is_organizer(message.author):
        return await cta_reply_short(message, "Solo Staff, Caller y Council pueden usar `!liberar1y2`.", 8)
    rid = int(run["id"])
    with db_immediate() as conn:
        row = conn.execute("SELECT snapshot_json FROM cta_runs WHERE id=?", (rid,)).fetchone()
        snapshot = json.loads(row[0]) if row else {}
        was = bool(snapshot.get("core_p12"))
        if was:
            snapshot["core_p12"] = False
            conn.execute("UPDATE cta_runs SET snapshot_json=? WHERE id=?", (json.dumps(snapshot, ensure_ascii=False), rid))
    if not was:
        return await cta_reply_short(message, "La Party 1 y 2 ya están abiertas para todos en esta CTA.", 8)
    cta_audit(int(run["guild_id"]), message.author.id, "cta_free_core_parties", rid)
    cta_request_board_refresh(rid)
    try:
        await cta_refresh_panel(bot, rid)
    except Exception as exc:
        print(f"CTA #{rid}: no pude actualizar el panel tras !liberar1y2: {exc}")
    try:
        await message.channel.send("🔓 La **Party 1 y 2** ya no son solo para Core: cualquiera puede anotarse (respetando el rol de cada posición).",
                                   allowed_mentions=CTA_NO_PINGS)
    except discord.HTTPException:
        pass


async def cta_voice_check(message: discord.Message, run: dict):
    """«!voice» dentro del hilo: quién está en el canal de voz de la CTA sin anotarse y quién está anotado sin estar en voz (Staff, Caller, Council)."""
    import ctavoice
    if not cta_is_organizer(message.author):
        return await cta_reply_short(message, "Solo Staff, Caller y Council pueden usar `!voice`.", 8)
    channel = message.guild.get_channel(cu.CTA_VOICE_ID)
    if channel is None:
        return await cta_reply_short(message, "❌ No encuentro el canal de voz de las CTA.", 10)
    rid = int(run["id"])
    in_voice = [m.id for m in getattr(channel, "members", []) if not getattr(m, "bot", False)]
    signed = {int(r["user_id"]) for r in cta_get_signups(rid)}
    if run.get("kind") != "content":                                              # Bomb y Combat Looter también cuentan como anotados
        signed |= set(cu.bomb_list(DB_PATH, rid)) | set(cu.cl_list(DB_PATH, rid))
    voice_only, signed_only = ctavoice.live_gaps(signed, in_voice)

    def block(title, ids):
        return f"{title} (**{len(ids)}**):\n" + ("\n".join(f"• <@{u}>" for u in ids) if ids else "• nadie")

    text = (f"🔊 **{channel.name}**: {len(in_voice)} en voz · {len(signed)} anotados\n\n"
            + block("🎧 En voz y **no** anotados", voice_only) + "\n\n"
            + block("📝 Anotados y **no** en voz", signed_only))
    chunks, cur = [], ""
    for line in text.split("\n"):
        if len(cur) + len(line) + 1 > 1900:
            chunks.append(cur)
            cur = ""
        cur += line + "\n"
    chunks.append(cur)
    for chunk in chunks:
        try:
            await message.channel.send(chunk, allowed_mentions=CTA_NO_PINGS)
        except discord.HTTPException:
            pass


def cta_lock_role_label(guild, role_id: int) -> str:
    role = guild.get_role(role_id) if guild else None
    return role.mention if role else cu.PLAYED_ROLES.get(role_id, f"rol {role_id}")


async def cta_role_lock_command(message: discord.Message, run: dict, unlock: bool, arg: str, free: bool = False):
    """«!lock @Rol» / «!unlock @Rol» (o el nombre del rol; varios separados por coma) dentro del hilo (Staff, Caller, Council).
    Mientras un rol está bloqueado, quien lo tenga solo puede anotarse en posiciones de ese rol. «!unlock» solo saca todos;
    «!lock» solo muestra los bloqueos. El Staff igual puede anotar a cualquiera a mano («@persona 21» o /cta-admin asignar).
    Con free=True es «!libre @Rol» / «!nolibre [@Rol]»: cualquiera puede anotarse en posiciones de ese rol aunque no lo tenga
    (el !lock se sigue chequeando antes, así que tiene prioridad)."""
    cmd, uncmd = ("libre", "nolibre") if free else ("lock", "unlock")
    if not cta_is_organizer(message.author):
        return await cta_reply_short(message, f"Solo Staff, Caller y Council pueden usar `!{cmd}` / `!{uncmd}`.", 8)
    add_fn, remove_fn, list_fn = ((cu.role_free_add, cu.role_free_remove, cu.role_free) if free
                                  else (cu.role_lock_add, cu.role_lock_remove, cu.role_locks))
    act_on, act_off = ("role_free", "role_unfree") if free else ("role_lock", "role_unlock")
    guild, rid = message.guild, int(run["id"])
    snapshot = json.loads(run["snapshot_json"])
    allowed = set(cu.PLAYED_ROLES) | {r for r in (cu.required_role(sl.get("role_ids")) for sl in snapshot["slots"]) if r is not None}
    roles = [r.id for r in message.role_mentions]
    names = [p.strip() for p in re.sub(r"<@&\d+>", "", arg or "").split(",") if p.strip()]
    for name in names:
        hit = next((rid_ for rid_, n in cu.PLAYED_ROLES.items() if n.casefold() == name.casefold()), None)
        if hit is None:
            role = discord.utils.find(lambda r: r.name.casefold() == name.casefold(), guild.roles)
            hit = role.id if role else None
        if hit is None:
            return await cta_reply_short(message, f"No encuentro el rol **{discord.utils.escape_markdown(name)}**. Usá `!{uncmd if unlock else cmd} @Rol`.", 12)
        roles.append(hit)
    roles = list(dict.fromkeys(roles))
    bad = [r for r in roles if r not in allowed]
    if bad:
        return await cta_reply_short(message, f"Solo se pueden {'liberar' if free else 'bloquear'} roles de permiso de las posiciones: "
                                     + ", ".join(cta_lock_role_label(guild, r) for r in bad) + " no lo es.", 12)
    if not roles:
        if unlock:
            n = remove_fn(DB_PATH, rid)
            if n:
                cta_audit(int(run["guild_id"]), message.author.id, act_off, rid, "all")
            if free:
                text = f"🔐 Saqué todos los roles libres ({n})." if n else "No había roles libres en esta CTA."
            else:
                text = f"🔓 Saqué todos los bloqueos de rol ({n})." if n else "No había roles bloqueados en esta CTA."
        else:
            locked = list_fn(DB_PATH, rid)
            if free:
                text = ("🆓 Roles libres en esta CTA: " + ", ".join(cta_lock_role_label(guild, r) for r in locked)) if locked \
                    else "No hay roles libres. Usá `!libre @Rol`."
            else:
                text = ("🔒 Roles bloqueados en esta CTA: " + ", ".join(cta_lock_role_label(guild, r) for r in locked)) if locked \
                    else "No hay roles bloqueados. Usá `!lock @Rol`."
        try:
            await message.channel.send(text, allowed_mentions=CTA_NO_PINGS)
        except discord.HTTPException:
            pass
        return
    done = []
    for r in roles:
        if (remove_fn(DB_PATH, rid, r) if unlock else add_fn(DB_PATH, rid, r, message.author.id)):
            done.append(r)
    if done:
        cta_audit(int(run["guild_id"]), message.author.id, act_off if unlock else act_on, rid, ",".join(map(str, done)))
    labels = ", ".join(cta_lock_role_label(guild, r) for r in roles)
    if free:
        text = (f"🔐 {labels} vuelve a pedir el rol: solo quien lo tenga puede anotarse en esas posiciones." if unlock
                else f"🆓 Libre: {labels}. Cualquiera puede anotarse en posiciones de ese rol aunque no lo tenga "
                     "(los `!lock` siguen aplicando), hasta `!nolibre`.")
    elif unlock:
        text = f"🔓 Desbloqueado: {labels}. Ya pueden anotarse en cualquier posición que les permitan sus roles."
    else:
        text = (f"🔒 Bloqueado: {labels}. Quien tenga ese rol solo puede anotarse en posiciones de ese rol, "
                "hasta `!unlock` o que el Staff lo anote a mano.")
    try:
        await message.channel.send(text, allowed_mentions=CTA_NO_PINGS)
    except discord.HTTPException:
        pass


def cta_role_lock_error(member: discord.Member, slot: dict, snapshot: dict, run_id: int, guild) -> Optional[str]:
    """Error si la persona tiene un rol bloqueado con !lock y la posición no es de ese rol."""
    if cta_is_content(run_id):                          # /content: sin restricciones de rol
        return None
    locked = cu.role_locks(DB_PATH, run_id)
    if not locked:
        return None
    block = cu.role_lock_block([r.id for r in member.roles], locked, slot.get("role_ids", []))
    if not block:
        return None
    nums = [n for n, sl in cta_number_slots(snapshot["slots"]) if cu.required_role(sl.get("role_ids")) in block]
    where = f" Posiciones: {', '.join(map(str, nums))}." if nums else ""
    return (f"🔒 Tu rol {', '.join(cta_lock_role_label(guild, r) for r in block)} está bloqueado en esta CTA: "
            f"solo podés anotarte en posiciones de ese rol.{where}")


class CTAAddTimeModal(discord.ui.Modal, title="Agregar tiempo a la CTA"):
    amount = discord.ui.TextInput(label="Tiempo a sumar", placeholder="10, 15m, 1h, 1h30 o 00:15 (vacío = 10 min)",
                                  required=False, max_length=10)

    def __init__(self, run_id: int):
        super().__init__()
        self.run_id = run_id

    async def on_submit(self, interaction: discord.Interaction):
        run = cta_run_get(self.run_id)
        if not run:
            return await interaction.response.send_message("No encontré esta CTA.", ephemeral=True)
        ok, text, _, _ = await cta_extend_close(dict(run), interaction.user, str(self.amount.value or ""))
        await interaction.response.send_message(text, ephemeral=True, allowed_mentions=CTA_NO_PINGS)
        if ok:
            thread = await cta_get_thread(dict(run)) if run["thread_id"] else None
            if thread is not None:
                try:
                    await thread.send(text, allowed_mentions=CTA_NO_PINGS)
                except discord.HTTPException:
                    pass


async def cta_handle_thread_message(message: discord.Message) -> bool:
    """Procesa los mensajes escritos en el hilo de una CTA. Devuelve True si el hilo pertenece a una CTA."""
    rows = db_fetchall("SELECT * FROM cta_runs WHERE thread_id=?", (message.channel.id,))
    if not rows:
        return False
    run = dict(rows[0])
    if not isinstance(message.author, discord.Member):
        return True
    if CTA_VOICE_RE.match((message.content or "").strip()):
        await cta_voice_check(message, run)
        return True
    lock_cmd = CTA_LOCK_RE.match((message.content or "").strip())
    if lock_cmd:
        await cta_role_lock_command(message, run, bool(lock_cmd.group(1)), lock_cmd.group(2))
        return True
    if CTA_FREE_CORE_RE.match((message.content or "").strip()):
        await cta_free_core_parties(message, run)
        return True
    free_cmd = CTA_FREE_RE.match((message.content or "").strip())
    if free_cmd:
        await cta_role_lock_command(message, run, bool(free_cmd.group(1)), free_cmd.group(2), free=True)
        return True
    flex_cmd = CTA_FLEX_RE.match((message.content or "").strip())
    if flex_cmd:
        await cta_flex_list(message, run, flex_cmd.group(1))
        return True
    add_time = CTA_ADD_TIME_RE.match((message.content or "").strip())
    if add_time:
        await cta_add_time(message, run, add_time.group(1))
        return True
    bomb_action = cu.parse_cta_bomb_text(message.content)
    if bomb_action and not message.mentions and run.get("kind") != "content":     # `bomb` / `- bomb`: lista Bomb del panel
        rid = int(run["id"])
        text = await (cta_bomb_join(message.author, rid) if bomb_action == "join" else cta_bomb_leave(message.author, rid))
        if text.startswith(("💣", "👋")):
            try:
                await message.add_reaction("💣" if bomb_action == "join" else "👋")
            except Exception:
                pass
            if text.startswith("💣"):
                await cta_bomb_ask_in_channel(message.channel, message.author, rid)
        else:
            await cta_reply_short(message, text, 10)
        return True
    cl_action = cu.parse_cta_cl_text(message.content)
    if cl_action and not message.mentions and run.get("kind") != "content":       # `cl` / `- cl`: Combat Looter (va al split como looter)
        rid = int(run["id"])
        text = await (cta_cl_join(message.author, rid) if cl_action == "join" else cta_cl_leave(message.author, rid))
        if text.startswith(("🪙", "👋")):
            try:
                await message.add_reaction("🪙" if cl_action == "join" else "👋")
            except Exception:
                pass
        else:
            await cta_reply_short(message, text, 10)
        return True
    if message.mentions and run.get("kind") != "content":                         # «@persona bomb» / «@persona cl» (y con «-» para sacar)
        rest = re.sub(r"<@!?\d+>", "", message.content or "")
        tag_bomb, tag_cl = cu.parse_cta_bomb_text(rest), cu.parse_cta_cl_text(rest)
        if tag_bomb or tag_cl:
            if not cta_is_organizer(message.author):
                await cta_reply_short(message, "Solo Staff, Caller y Council pueden anotar o sacar a otras personas.", 8)
                return True
            targets = [m for m in message.mentions if not getattr(m, "bot", False)]
            rid = int(run["id"])
            texts = []
            for t in targets:
                if tag_bomb:
                    texts.append(await (cta_bomb_join(t, rid, by=message.author) if tag_bomb == "join" else cta_bomb_leave(t, rid, by=message.author)))
                    if tag_bomb == "join" and texts[-1].startswith("💣"):
                        await cta_bomb_ask_in_channel(message.channel, t, rid)
                else:
                    texts.append(await (cta_cl_join(t, rid, by=message.author) if tag_cl == "join" else cta_cl_leave(t, rid, by=message.author)))
            if texts:
                await cta_reply_short(message, "\n".join(texts)[:1900], 15)
            return True
    mentions = [m for m in message.mentions if not getattr(m, "bot", False) and m.id != message.author.id]
    command = cta_parse_thread_command(re.sub(r"<@!?\d+>", "", message.content or "") if mentions else message.content)
    if command is None:
        return True
    action, number = command
    if run["status"] != "open":
        if run.get("final_state") is not None:
            await cta_reply_short(message, "🏁 La CTA ya fue cerrada: no se aceptan más anotados.", 10)
            return True
        if run.get("track") and action == "join" and not mentions and run["status"] == "closed":
            # CTA con track: quien se anota tarde queda como solicitud en el hilo del split (el organizador decide).
            cog = bot.get_cog("SplitsCog")
            state = None
            if cog is not None:
                try:
                    state = await cog.register_late_request(cta_id=int(run["id"]), user_id=message.author.id, slot_no=number)
                except Exception as exc:
                    print(f"CTA #{run['id']}: no pude registrar al anotado tardío: {exc!r}")
            texts = {
                "new": "🔒 Las inscripciones ya cerraron. Le avisé al organizador en el hilo del split: él decide si te suma.",
                "pending": "⏳ Ya avisé que querés sumarte; esperá la decisión del organizador.",
                "listed": "✅ Ya estás en la lista del split.",
                "accepted": "✅ Ya te sumaron al split.",
                "rejected": "🔒 El organizador ya decidió no sumarte a este split.",
                "final": "🏁 La CTA ya fue cerrada: no se aceptan más anotados.",
            }
            await cta_reply_short(message, texts.get(state, "🔒 Las inscripciones de esta CTA ya están cerradas."), 12)
            return True
        await cta_reply_short(message, "🔒 Las inscripciones de esta CTA ya están cerradas.", 8)
        return True
    run_id = int(run["id"])
    member = message.author
    snapshot = json.loads(run["snapshot_json"])

    if mentions:                                   # el Staff etiqueta a alguien: «@persona 21» o «@persona -21»
        return await cta_handle_staff_command(message, run, snapshot, mentions, action, number)

    if action == "leave" and number is not None:   # «-21»: sacarte de la posición 21
        slot = cta_slot_by_number(snapshot["slots"], number)
        if slot is None:
            await cta_ack_fail(message, f"La posición {number} no existe. Elegí un número del 1 al {len(snapshot['slots'])}.")
            return True
        organizer = cta_is_organizer(member)
        code, other = cta_release_slot(run_id, cta_slot_key(slot), only_user=None if organizer else member.id)
        if code == "closed":
            await cta_reply_short(message, "🔒 Las inscripciones de esta CTA ya están cerradas.", 8)
        elif code == "empty":
            await cta_reply_short(message, f"La posición {number} ya está libre.", 8)
        elif code == "other":
            await cta_reply_short(message, f"La posición {number} no es tuya, está ocupada por <@{other}>.")
        else:
            cta_audit(int(run["guild_id"]), member.id, "cancel_signup" if other == member.id else "staff_remove_signup",
                      run_id, f"{cta_slot_key(slot)}; member={other}")
            cta_request_board_refresh(run_id)
            await cta_ack_ok(message, f"Liberaste la posición {number}." if other == member.id
                             else f"Saqué a <@{other}> de la posición {number}.")
        return True

    if action == "leave":
        code, key = cta_try_leave(run_id, member.id)
        if code == "closed":
            await cta_reply_short(message, "🔒 Las inscripciones de esta CTA ya están cerradas.", 8)
        elif code == "none":
            await cta_reply_short(message, "No estás anotado en esta CTA.", 8)
        else:
            snapshot = json.loads(run["snapshot_json"])
            old_no = cta_number_of_slot_key(snapshot["slots"], key)
            cta_audit(int(run["guild_id"]), member.id, "cancel_signup", run_id, key)
            cta_request_board_refresh(run_id)
            await cta_ack_ok(message, f"Liberaste la posición {old_no}.")
        return True

    total = len(snapshot["slots"])
    slot = cta_slot_by_number(snapshot["slots"], number)
    if slot is None:
        await cta_ack_fail(message, f"La posición {number} no existe. Elegí un número del 1 al {total}.")
        return True
    if snapshot.get("lock_p34") or snapshot.get("dps_last"):
        taken = {s["slot_key"]: s["user_id"] for s in cta_get_signups(run_id)}
        order_err = cu.fill_order_error(snapshot["slots"], taken, slot, member.id,
                                        lock_p34=bool(snapshot.get("lock_p34")), dps_last=bool(snapshot.get("dps_last")))
        if order_err:
            await cta_reply_short(message, order_err, 12)
            return True
    lock_err = cta_role_lock_error(member, slot, snapshot, run_id, message.guild) or cta_core_error(member, slot, snapshot, run)
    if lock_err:                                   # !lock y Party 1-2 de Core: no se saltean con cartas; solo el Staff puede anotarlo a mano
        await cta_reply_short(message, lock_err, 12)
        return True
    legacy_err = cta_legacy_error(member, slot, snapshot, run)
    access_err = cta_access_error(member, slot, message.guild, run_id)
    error = legacy_err or access_err
    if error:
        # cartas de Wujupón «Anotación libre en CTA» / «Slot libre en Party 1»: si tiene una, se le ofrece usarla en esta CTA
        import wujupon_cta
        if not await wujupon_cta.offer_or_error(DB_PATH, message, member, run_id, int(slot["party_no"]), bool(legacy_err),
                                                bool(access_err), error, lambda: cta_handle_thread_message(message)):
            return True
    try:
        code, extra = cta_try_signup(run_id, member.id, cta_slot_key(slot))
    except sqlite3.Error as exc:
        print(f"CTA #{run_id}: error guardando inscripción: {exc}")
        await cta_reply_short(message, "No pude guardar tu inscripción. Probá de nuevo en unos segundos.")
        return True
    role_label = f"{slot['role_name']} (Party {slot['party_no']})"
    if code == "closed":
        await cta_reply_short(message, "🔒 Las inscripciones de esta CTA ya están cerradas.", 8)
    elif code == "same":
        await cta_reply_short(message, f"Ya estás anotado en la posición {number}.", 8)
    elif code == "occupied":
        await cta_ack_fail(message, f"La posición {number} ya está ocupada por <@{extra}>. Elegí otra.")
    elif code == "locked":
        await cta_reply_short(message, "Un organizador te asignó tu plaza. Pedile a él que la cambie.")
    elif code == "moved":
        old_no = cta_number_of_slot_key(snapshot["slots"], extra)
        cta_audit(int(run["guild_id"]), member.id, "move_signup", run_id, f"{extra}->{cta_slot_key(slot)}")
        cta_request_board_refresh(run_id)
        await cta_reply_short(message, f"Pasaste de la posición {old_no} a la {number} · {role_label}.", 10)
        await cta_flex_notice(message, run, member, slot)
        await cta_ask_slot_option(message, run_id, member, slot, number)
    else:
        cta_audit(int(run["guild_id"]), member.id, "signup", run_id, cta_slot_key(slot))
        cta_request_board_refresh(run_id)
        await cta_ack_ok(message, f"Quedaste anotado en la posición {number} · {role_label}.")
        await cta_flex_notice(message, run, member, slot)
        await cta_ask_slot_option(message, run_id, member, slot, number)
    return True


async def cta_handle_staff_command(message, run: dict, snapshot: dict, mentions: list, action: str, number):
    """Comandos del Staff en el hilo: «@persona 21» la pone en la posición 21 (o la mueve) y
    «@persona -21» (o «@persona -» / «@persona salir») la saca. El Staff puede asignar aunque la posición
    pida roles; queda anotado en la auditoría. En un /content también puede el Content Creator."""
    content_ok = run.get("kind") == "content" and is_content_manager(message.author)
    if not (cta_is_organizer(message.author) or content_ok):
        await cta_reply_short(message, "Solo el Staff (o el Content Creator en un content) puede anotar o sacar a otras personas.", 8)
        return True
    if len(mentions) > 1:
        await cta_reply_short(message, "Etiquetá a una sola persona por mensaje.", 8)
        return True
    run_id, target = int(run["id"]), mentions[0]
    slots = snapshot["slots"]

    if action == "join":
        slot = cta_slot_by_number(slots, number)
        if slot is None:
            await cta_reply_short(message, f"La posición {number} no existe. Elegí un número del 1 al {len(slots)}.")
            return True
        code, extra = cta_staff_assign(run_id, target.id, cta_slot_key(slot), message.author.id)
        label = f"{slot['role_name']} (Party {slot['party_no']})"
        if code == "closed":
            await cta_reply_short(message, "🔒 Las inscripciones de esta CTA ya están cerradas.", 8)
        elif code == "same":
            await cta_reply_short(message, f"{target.mention} ya está en la posición {number}.", 8)
        elif code == "occupied":
            await cta_reply_short(message, f"La posición {number} ya está ocupada por <@{extra}>. Sacalo primero con `-{number}`.")
        else:
            restricted = ""
            if isinstance(target, discord.Member) and cta_access_error(target, slot, message.guild, run_id):
                restricted = "; override=sin los roles pedidos"
            cta_audit(int(run["guild_id"]), message.author.id, "manual_assign_thread" if code == "assigned" else "manual_move_thread",
                      run_id, f"member={target.id}; slot={cta_slot_key(slot)}{restricted}")
            cta_request_board_refresh(run_id)
            verb = "Pasé a" if code == "moved" else "Anoté a"
            await cta_ack_ok(message, f"{verb} {target.mention} en la posición {number} · {label}.")
            await cta_flex_notice(message, run, target, slot)
        return True

    # action == "leave"
    if number is not None:
        slot = cta_slot_by_number(slots, number)
        if slot is None:
            await cta_reply_short(message, f"La posición {number} no existe. Elegí un número del 1 al {len(slots)}.")
            return True
        code, other = cta_release_slot(run_id, cta_slot_key(slot), only_user=target.id)
        if code == "closed":
            await cta_reply_short(message, "🔒 Las inscripciones de esta CTA ya están cerradas.", 8)
        elif code == "empty":
            await cta_reply_short(message, f"La posición {number} ya está libre.", 8)
        elif code == "other":
            await cta_reply_short(message, f"{target.mention} no está en la posición {number}; la ocupa <@{other}>.")
        else:
            cta_audit(int(run["guild_id"]), message.author.id, "staff_remove_signup", run_id, f"member={target.id}; slot={cta_slot_key(slot)}")
            cta_request_board_refresh(run_id)
            await cta_ack_ok(message, f"Saqué a {target.mention} de la posición {number}.")
        return True
    code, key = cta_try_leave(run_id, target.id)
    if code == "closed":
        await cta_reply_short(message, "🔒 Las inscripciones de esta CTA ya están cerradas.", 8)
    elif code == "none":
        await cta_reply_short(message, f"{target.mention} no está anotado en esta CTA.", 8)
    else:
        cta_audit(int(run["guild_id"]), message.author.id, "staff_remove_signup", run_id, f"member={target.id}; slot={key}")
        cta_request_board_refresh(run_id)
        await cta_ack_ok(message, f"Saqué a {target.mention} de la posición {cta_number_of_slot_key(slots, key)}.")
    return True


class CTAPanelView(discord.ui.View):
    """Panel del canal. La inscripción se hace escribiendo el número en el hilo; acá quedan el
    acceso al hilo y los botones de cerrar/cancelar la CTA (solo Council y Caller)."""

    def __init__(self, run_id: Optional[int] = None, closed: bool = False, thread_url: Optional[str] = None, final: bool = False):
        super().__init__(timeout=None)
        self.run_id = run_id
        self.closed = closed
        self.final = final
        if thread_url:
            self.add_item(discord.ui.Button(label="Ir al hilo para anotarte", emoji="💬",
                                            style=discord.ButtonStyle.link, url=thread_url))
        if run_id is not None:
            mine = discord.ui.Button(label="Ver mi build", emoji="🧩", style=discord.ButtonStyle.secondary, custom_id=f"cta:mybuild:{run_id}")
            mine.callback = self.mybuild_callback
            self.add_item(mine)
        if run_id is not None and not final:
            word = "Contenido" if cta_is_content(int(run_id)) else "CTA"
            fin = discord.ui.Button(label=f"{word} terminado", emoji="🏁", style=discord.ButtonStyle.success, custom_id=f"cta:finish:{run_id}")
            ab = discord.ui.Button(label=f"Cancelar {word}", emoji="🛑", style=discord.ButtonStyle.danger, custom_id=f"cta:abort:{run_id}")
            fin.callback, ab.callback = self.finish_callback, self.abort_callback
            if not closed:                                       # solo mientras la inscripción sigue abierta
                addt = discord.ui.Button(label="Agregar tiempo", emoji="⏱️", style=discord.ButtonStyle.secondary, custom_id=f"cta:addtime:{run_id}")
                addt.callback = self.addtime_callback
                self.add_item(addt)
            self.add_item(fin)
            self.add_item(ab)

    async def addtime_callback(self, interaction: discord.Interaction):
        run = cta_run_get(self.run_id)
        if not run:
            return await interaction.response.send_message("No encontré esta CTA.", ephemeral=True)
        if not cta_is_organizer(interaction.user):
            return await interaction.response.send_message("🔒 Solo Staff, Caller y Council pueden agregar tiempo.", ephemeral=True)
        if run["status"] != "open":
            return await interaction.response.send_message("🔒 Las inscripciones de esta CTA ya cerraron: no se puede agregar tiempo.", ephemeral=True)
        await interaction.response.send_modal(CTAAddTimeModal(int(self.run_id)))

    async def mybuild_callback(self, interaction: discord.Interaction):
        await cta_show_my_build(interaction, self.run_id)

    async def finish_callback(self, interaction: discord.Interaction):
        await cta_ask_final(interaction, self.run_id, "finished")

    async def abort_callback(self, interaction: discord.Interaction):
        await cta_ask_final(interaction, self.run_id, "cancelled")

    def _resolve_run_id(self, interaction: discord.Interaction):
        if self.run_id:
            return self.run_id
        msg_id = interaction.message.id if interaction.message else None
        if not msg_id:
            return None
        rows = db_fetchall("SELECT id FROM cta_runs WHERE message_id=?", (msg_id,))
        return int(rows[0]["id"]) if rows else None

    async def cancel_callback(self, interaction: discord.Interaction):
        run_id = self._resolve_run_id(interaction)
        if not run_id:
            return await interaction.response.send_message("No encontré esta CTA.", ephemeral=True)
        code, key = cta_try_leave(run_id, interaction.user.id)
        if code == "closed":
            return await interaction.response.send_message("Esta CTA ya está cerrada.", ephemeral=True)
        if code == "none":
            return await interaction.response.send_message("No tenés una plaza en esta CTA.", ephemeral=True)
        run = cta_run_get(run_id)
        cta_audit(int(run["guild_id"]), interaction.user.id, "cancel_signup", run_id, key)
        await interaction.response.send_message("Tu plaza quedó libre.", ephemeral=True)
        cta_request_board_refresh(run_id)

    async def refresh_callback(self, interaction: discord.Interaction):
        run_id = self._resolve_run_id(interaction)
        if not run_id:
            return await interaction.response.send_message("No encontré esta CTA.", ephemeral=True)
        await interaction.response.send_message("Panel actualizado.", ephemeral=True)
        cta_request_board_refresh(run_id, delay=0.2)


class CTAAddSlotModal(discord.ui.Modal, title="Agregar posición"):
    party_no = discord.ui.TextInput(label="Número de party", placeholder="1", default="1", max_length=3)
    position_no = discord.ui.TextInput(label="Lugar dentro de la party", placeholder="1", max_length=3)
    role_name = discord.ui.TextInput(label="Nombre del rol o build", placeholder="Ej. Longbow", max_length=80)
    emoji = discord.ui.TextInput(label="Emoji (opcional)", placeholder="Vacío = sin emoji", default="", max_length=30, required=False)

    def __init__(self, composition_id: int, guild_id: int, actor_id: int, party_default: int = 1, position_default: int = 1):
        super().__init__()
        self.composition_id, self.guild_id, self.actor_id = composition_id, guild_id, actor_id
        self.party_no.default = str(party_default)
        self.position_no.default = str(position_default)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            party = int(str(self.party_no.value).strip())
            pos = int(str(self.position_no.value).strip())
            role = str(self.role_name.value).strip()
            emoji = str(self.emoji.value).strip()
            if party < 1 or pos < 1 or party > 25 or pos > 25:
                raise ValueError
        except ValueError:
            return await interaction.response.send_message("La party y el lugar tienen que ser números entre 1 y 25.", ephemeral=True)
        if not role:
            return await interaction.response.send_message("El nombre del rol no puede estar vacío.", ephemeral=True)
        count = db_fetchall("SELECT COUNT(*) AS n FROM cta_slots WHERE composition_id=? AND party_no=?", (self.composition_id, party))[0]["n"]
        if pos > count + 1:
            return await interaction.response.send_message(f"Para no dejar huecos, el próximo lugar de la Party {party} es el {count + 1}.", ephemeral=True)
        try:
            with db_immediate() as conn:
                # Si el lugar está ocupado, corre hacia abajo las posiciones siguientes de esa party.
                conn.execute("UPDATE cta_slots SET position_no=-(position_no+1) WHERE composition_id=? AND party_no=? AND position_no>=?", (self.composition_id, party, pos))
                conn.execute("UPDATE cta_slots SET position_no=-position_no WHERE composition_id=? AND party_no=? AND position_no<0", (self.composition_id, party))
                conn.execute("INSERT INTO cta_slots(composition_id,party_no,position_no,role_name,emoji) VALUES (?,?,?,?,?)", (self.composition_id, party, pos, role, emoji))
                conn.execute("UPDATE cta_compositions SET updated_at=? WHERE id=?", (cta_now_iso(), self.composition_id))
        except sqlite3.IntegrityError:
            return await interaction.response.send_message("No pude agregar la posición porque ese lugar ya existe. Probá con otro.", ephemeral=True)
        cta_audit(self.guild_id, self.actor_id, "composition_add_slot", details=f"comp={self.composition_id}; party={party}; pos={pos}; role={role}")
        await interaction.response.send_message(f"✅ Agregué **{role}** en la Party **{party}**. Los números se actualizaron solos.", ephemeral=True)


class CTAEditSlotModal(discord.ui.Modal, title="Editar posición"):
    role_name = discord.ui.TextInput(label="Nombre del rol/build", max_length=80)
    emoji = discord.ui.TextInput(label="Emoji", max_length=30, required=False)

    def __init__(self, composition_id: int, slot: dict, guild_id: int, actor_id: int):
        super().__init__()
        self.composition_id, self.slot, self.guild_id, self.actor_id = composition_id, slot, guild_id, actor_id
        self.role_name.default = slot["role_name"]
        self.emoji.default = slot["emoji"] or ""

    async def on_submit(self, interaction: discord.Interaction):
        role = str(self.role_name.value).strip()
        emoji = str(self.emoji.value).strip()
        if not role:
            return await interaction.response.send_message("El nombre del rol no puede quedar vacío.", ephemeral=True)
        db_execute("UPDATE cta_slots SET role_name=?, emoji=? WHERE id=? AND composition_id=?", (role, emoji, self.slot["id"], self.composition_id))
        db_execute("UPDATE cta_compositions SET updated_at=? WHERE id=?", (cta_now_iso(), self.composition_id))
        cta_audit(self.guild_id, self.actor_id, "composition_edit_slot", details=f"comp={self.composition_id}; slot={self.slot['id']}; role={role}")
        await interaction.response.send_message("✅ Posición actualizada.", ephemeral=True)


class CTAAccessRoleView(discord.ui.View):
    def __init__(self, composition_id: int, slot: dict, guild_id: int, actor_id: int):
        super().__init__(timeout=180)
        self.composition_id, self.slot, self.guild_id, self.actor_id = composition_id, slot, guild_id, actor_id
        self.add_item(CTAAccessRoleSelect(self))


class CTAAccessRoleSelect(discord.ui.RoleSelect):
    def __init__(self, parent_view: CTAAccessRoleView):
        super().__init__(placeholder="Rol de juego que pide esta posición", min_values=1, max_values=1)
        self.parent_view = parent_view

    async def callback(self, interaction: discord.Interaction):
        role_ids = [str(r.id) for r in self.values]
        if not role_ids or int(role_ids[0]) not in cu.PLAYED_ROLES:
            return await interaction.response.send_message("❌ Elegí uno de los roles de juego: " + ", ".join(f"<@&{i}>" for i in cu.PLAYED_ROLES), ephemeral=True,
                                                           allowed_mentions=discord.AllowedMentions.none())
        match = "any"
        db_execute("UPDATE cta_slots SET access_mode=?, role_ids_json=?, access_match=? WHERE id=?", ("roles" if role_ids else "any", json.dumps(role_ids), match, self.parent_view.slot["id"]))
        db_execute("UPDATE cta_compositions SET updated_at=? WHERE id=?", (cta_now_iso(), self.parent_view.composition_id))
        cta_audit(self.parent_view.guild_id, self.parent_view.actor_id, "composition_access", details=f"slot={self.parent_view.slot['id']}; roles={','.join(role_ids)}; match={match}")
        await interaction.response.send_message("✅ Restricción guardada. Solo podrán anotarse quienes tengan ese rol." if role_ids else "✅ Posición abierta para todos.", ephemeral=True)


class CTAPartyAccessView(discord.ui.View):
    def __init__(self, composition: dict, parties: list[int], actor_id: int, selected: Optional[int] = None):
        super().__init__(timeout=180)
        self.composition, self.parties, self.actor_id = composition, parties, actor_id
        self.selected_party = selected if selected in parties else parties[0]
        self.match = "any"
        party_select = discord.ui.Select(placeholder="Party", options=[discord.SelectOption(label=f"Party {p}", value=str(p), default=(p == self.selected_party)) for p in parties[:25]])
        party_select.callback = self.select_party
        self.role_select = discord.ui.RoleSelect(placeholder="Rol necesario para anotarse en esta party", min_values=0, max_values=25)
        self.role_select.callback = self.save_roles
        self.add_item(party_select); self.add_item(self.role_select)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.actor_id:
            await interaction.response.send_message("Este editor pertenece a otro administrador.", ephemeral=True)
            return False
        return True

    async def select_party(self, interaction: discord.Interaction):
        self.selected_party = int(interaction.data["values"][0])
        await interaction.response.send_message(f"Elegiste la Party {self.selected_party}. Ahora elegí el rol necesario.", ephemeral=True)

    async def save_roles(self, interaction: discord.Interaction):
        role_ids = [str(r.id) for r in self.role_select.values]
        cta_set_party_roles(self.composition["id"], self.selected_party, role_ids)
        cta_audit(self.composition["guild_id"], self.actor_id, "composition_party_access", details=f"comp={self.composition['id']}; party={self.selected_party}; roles={','.join(role_ids)}; match={self.match}")
        await interaction.response.send_message(f"✅ Restricción guardada para la Party {self.selected_party}. {'Roles: ' + ', '.join(r.mention for r in self.role_select.values) if role_ids else 'La party queda abierta para todos.'}", ephemeral=True, allowed_mentions=discord.AllowedMentions.none())


class CTAMoveSlotModal(discord.ui.Modal, title="Mover / reordenar posición"):
    party_no = discord.ui.TextInput(label="Party destino", placeholder="1", max_length=3)
    position_no = discord.ui.TextInput(label="Posición destino", placeholder="1", max_length=3)

    def __init__(self, composition: dict, slot: dict, actor_id: int):
        super().__init__()
        self.composition, self.slot, self.actor_id = composition, slot, actor_id
        self.party_no.default = str(slot["party_no"])
        self.position_no.default = str(slot["position_no"])

    async def on_submit(self, interaction: discord.Interaction):
        try:
            dest_party, dest_pos = int(str(self.party_no.value)), int(str(self.position_no.value))
            if dest_party < 1 or dest_pos < 1:
                raise ValueError
        except ValueError:
            return await interaction.response.send_message("La party y la posición tienen que ser números positivos.", ephemeral=True)
        comp_id = self.composition["id"]
        slot_id = self.slot["id"]
        with sqlite3.connect(DB_PATH, timeout=30) as conn:
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("BEGIN IMMEDIATE")
            source_party = int(self.slot["party_no"])
            source_rows = conn.execute("SELECT id FROM cta_slots WHERE composition_id=? AND party_no=? ORDER BY position_no", (comp_id, source_party)).fetchall()
            dest_rows = conn.execute("SELECT id FROM cta_slots WHERE composition_id=? AND party_no=? ORDER BY position_no", (comp_id, dest_party)).fetchall()
            source_ids = [int(r[0]) for r in source_rows if int(r[0]) != int(slot_id)]
            dest_ids = [int(r[0]) for r in dest_rows if int(r[0]) != int(slot_id)]
            target_list = source_ids if source_party == dest_party else dest_ids
            if dest_pos > len(target_list) + 1:
                conn.rollback()
                return await interaction.response.send_message(f"La posición destino máxima es {len(target_list) + 1}.", ephemeral=True)
            if source_party == dest_party:
                target_list.insert(dest_pos - 1, int(slot_id))
                conn.execute("UPDATE cta_slots SET position_no=-id WHERE composition_id=? AND party_no=?", (comp_id, source_party))
                for new_pos, sid in enumerate(target_list, start=1):
                    conn.execute("UPDATE cta_slots SET position_no=?, party_no=? WHERE id=?", (new_pos, dest_party, sid))
            else:
                conn.execute("UPDATE cta_slots SET position_no=-id WHERE composition_id=? AND party_no IN (?,?)", (comp_id, source_party, dest_party))
                dest_ids.insert(dest_pos - 1, int(slot_id))
                conn.execute("UPDATE cta_slots SET party_no=?, position_no=-id WHERE id=?", (dest_party, slot_id))
                for new_pos, sid in enumerate(source_ids, start=1):
                    conn.execute("UPDATE cta_slots SET position_no=? WHERE id=?", (new_pos, sid))
                for new_pos, sid in enumerate(dest_ids, start=1):
                    conn.execute("UPDATE cta_slots SET party_no=?, position_no=? WHERE id=?", (dest_party, new_pos, sid))
            conn.execute("UPDATE cta_compositions SET updated_at=? WHERE id=?", (cta_now_iso(), comp_id))
            conn.commit()
        cta_audit(self.composition["guild_id"], self.actor_id, "composition_move_slot", details=f"slot={slot_id}; party={dest_party}; position={dest_pos}")
        await interaction.response.send_message(f"✅ Posición movida a Party {dest_party}, posición {dest_pos}.", ephemeral=True)


def cta_active_runs_for_composition(composition_id: int) -> list:
    rows = db_fetchall("SELECT id FROM cta_runs WHERE composition_id=? AND status='open'", (composition_id,))
    return [int(r["id"]) for r in rows]


def cta_active_notice(composition_id: int) -> str:
    runs = cta_active_runs_for_composition(composition_id)
    if not runs:
        return ""
    ids = ", ".join(f"#{r}" for r in runs[:5])
    return (f"\nℹ️ Hay {len(runs)} CTA activa(s) con esta composición ({ids}). Los cambios solo valen para "
            f"las CTA nuevas: las inscripciones actuales no se modifican.")


async def cta_send_spec_groups(interaction: discord.Interaction, header: str, specs: list):
    """Envía una composición como embeds efímeros, repartidos en varios mensajes si hace falta."""
    groups = cta_pack_specs(specs) or [[]]
    for index, group in enumerate(groups):
        embeds = [cta_spec_to_embed(spec) for spec in group]
        content = header if index == 0 else None
        if interaction.response.is_done():
            await interaction.followup.send(content=content, embeds=embeds, ephemeral=True, allowed_mentions=CTA_NO_PINGS)
        else:
            await interaction.response.send_message(content=content, embeds=embeds, ephemeral=True, allowed_mentions=CTA_NO_PINGS)


CTA_PARTY_MAX_SLOTS = 25


def cta_plan_party_edit(old_slots: list, new_lines: list) -> dict:
    """Decide qué pasa con cada posición al reescribir la lista completa de una party.
    old_slots: dicts con id, role_name, emoji, en orden. new_lines: textos nuevos, en orden.
    1) Una línea idéntica a una posición actual la conserva tal cual (con su emoji y restricciones de rol).
    2) Las líneas que quedan sin pareja se emparejan en orden con las posiciones que quedaron sin línea:
       es un renombre y conserva las restricciones de rol.
    3) Líneas de sobra = posiciones nuevas. Posiciones de sobra = eliminadas.
    Devuelve {"items": [("keep"|"rename"|"new", slot_id|None, texto)], "deleted": [ids]}"""
    by_label: dict = {}
    for s_ in old_slots:
        by_label.setdefault(cta_slot_label(s_), []).append(int(s_["id"]))
    items: list = []
    unmatched_idx = []
    used = set()
    for i, line in enumerate(new_lines):
        pool = by_label.get(line)
        if pool:
            sid = pool.pop(0); used.add(sid)
            items.append(["keep", sid, line])
        else:
            items.append(None); unmatched_idx.append(i)
    leftover_old = [int(s_["id"]) for s_ in old_slots if int(s_["id"]) not in used]
    for n, i in enumerate(unmatched_idx):
        if n < len(leftover_old):
            items[i] = ["rename", leftover_old[n], new_lines[i][:80]]
        else:
            items[i] = ["new", None, new_lines[i][:80]]
    deleted = leftover_old[len(unmatched_idx):]
    return {"items": [tuple(x) for x in items], "deleted": deleted}


def cta_apply_party_edit(composition_id: int, party: int, new_lines: list) -> dict:
    """Reescribe la party completa en una sola transacción. Devuelve los conteos del cambio."""
    with db_immediate() as conn:
        rows = conn.execute("SELECT id, role_name, emoji FROM cta_slots WHERE composition_id=? AND party_no=? ORDER BY position_no",
                            (composition_id, party)).fetchall()
        old = [{"id": r[0], "role_name": r[1], "emoji": r[2]} for r in rows]
        plan = cta_plan_party_edit(old, new_lines)
        conn.execute("UPDATE cta_slots SET position_no=-id WHERE composition_id=? AND party_no=?", (composition_id, party))
        for sid in plan["deleted"]:
            conn.execute("DELETE FROM cta_slots WHERE id=?", (sid,))
        final_ids = []
        for n, (kind, sid, text) in enumerate(plan["items"]):
            if kind == "rename":
                conn.execute("UPDATE cta_slots SET role_name=?, emoji='' WHERE id=?", (text, sid))
            elif kind == "new":
                sid = conn.execute("INSERT INTO cta_slots(composition_id,party_no,position_no,role_name,emoji) VALUES (?,?,?,?,'')",
                                   (composition_id, party, -(10 ** 6 + n), text)).lastrowid
            final_ids.append(sid)
        for pos, sid in enumerate(final_ids, start=1):
            conn.execute("UPDATE cta_slots SET position_no=? WHERE id=?", (pos, sid))
        conn.execute("UPDATE cta_compositions SET updated_at=? WHERE id=?", (cta_now_iso(), composition_id))
    kinds = [k for k, _, _ in plan["items"]]
    return {"keep": kinds.count("keep"), "rename": kinds.count("rename"), "new": kinds.count("new"), "deleted": len(plan["deleted"])}


class CTAEditPartyModal(discord.ui.Modal):
    lines = discord.ui.TextInput(label="Posiciones (una por línea)", style=discord.TextStyle.paragraph, max_length=4000)

    def __init__(self, composition_id: int, guild_id: int, actor_id: int, party: int, slots: list):
        super().__init__(title=f"Editar Party {party}"[:45])
        self.composition_id, self.guild_id, self.actor_id, self.party = composition_id, guild_id, actor_id, party
        self.lines.default = "\n".join(cta_slot_label(s_) for s_ in slots)[:4000]

    async def on_submit(self, interaction: discord.Interaction):
        names = [ln.strip() for ln in str(self.lines.value).splitlines() if ln.strip()]
        if not names:
            return await interaction.response.send_message("La lista quedó vacía. Para sacar posiciones borrá solo esas líneas (o usá «Eliminar posición»).", ephemeral=True)
        if len(names) > CTA_PARTY_MAX_SLOTS:
            return await interaction.response.send_message(f"Una party admite hasta {CTA_PARTY_MAX_SLOTS} posiciones y escribiste {len(names)}.", ephemeral=True)
        try:
            res = cta_apply_party_edit(self.composition_id, self.party, names)
        except sqlite3.Error as exc:
            print(f"compo: no pude reescribir la party: {exc}")
            return await interaction.response.send_message("❌ No pude guardar los cambios. No se modificó nada, probá de nuevo.", ephemeral=True)
        cta_audit(self.guild_id, self.actor_id, "composition_edit_party", details=f"comp={self.composition_id}; party={self.party}; {res}")
        parts = [f"{res['keep']} sin cambios"]
        if res["rename"]: parts.append(f"{res['rename']} renombrada(s)")
        if res["new"]: parts.append(f"{res['new']} nueva(s)")
        if res["deleted"]: parts.append(f"{res['deleted']} eliminada(s)")
        await interaction.response.send_message(
            f"✅ Party {self.party} actualizada: " + ", ".join(parts) + ". Los números se actualizaron solos.\n"
            "Las posiciones que solo renombraste mantienen sus roles permitidos; las nuevas quedan abiertas."
            + cta_active_notice(self.composition_id), ephemeral=True)


class CTABulkAddModal(discord.ui.Modal, title="Agregar varias posiciones"):
    party_no = discord.ui.TextInput(label="Party", placeholder="1", default="1", max_length=3)
    lines = discord.ui.TextInput(label="Una posición por línea", style=discord.TextStyle.paragraph,
                                 placeholder="Longbow\nHallow Fall\n🛡️ Tank", max_length=3000)

    def __init__(self, composition_id: int, guild_id: int, actor_id: int, party_default: int = 1):
        super().__init__()
        self.composition_id, self.guild_id, self.actor_id = composition_id, guild_id, actor_id
        self.party_no.default = str(party_default)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            party = int(str(self.party_no.value).strip())
            if not 1 <= party <= 25:
                raise ValueError
        except ValueError:
            return await interaction.response.send_message("La party tiene que ser un número entre 1 y 25.", ephemeral=True)
        names = [ln.strip() for ln in str(self.lines.value).splitlines() if ln.strip()]
        if not names:
            return await interaction.response.send_message("Escribí al menos una posición.", ephemeral=True)
        with db_immediate() as conn:
            count = conn.execute("SELECT COUNT(*) FROM cta_slots WHERE composition_id=? AND party_no=?",
                                 (self.composition_id, party)).fetchone()[0]
            if count + len(names) > 25:
                return await interaction.response.send_message(
                    f"Una party admite hasta 25 posiciones. La Party {party} tiene {count} y querés agregar {len(names)}.", ephemeral=True)
            for offset, name in enumerate(names, start=1):
                role = name[:80]
                conn.execute("INSERT INTO cta_slots(composition_id,party_no,position_no,role_name,emoji) VALUES (?,?,?,?,?)",
                             (self.composition_id, party, count + offset, role, ""))
            conn.execute("UPDATE cta_compositions SET updated_at=? WHERE id=?", (cta_now_iso(), self.composition_id))
        cta_audit(self.guild_id, self.actor_id, "composition_bulk_add", details=f"comp={self.composition_id}; party={party}; n={len(names)}")
        await interaction.response.send_message(f"✅ Agregué {len(names)} posiciones a la Party {party}.", ephemeral=True)


async def cta_comp_build_names(comp: dict, slot: dict) -> list:
    """Nombres de las builds de la compo importada para ofrecer como opción: primero las del mismo tipo (DPS, healer...) que la posición."""
    if compoweb is None:
        return []
    try:
        parsed = await cta_comp_parsed(comp)
    except Exception as exc:
        print(f"Opciones del slot: no pude leer las builds: {exc!r}")
        return []
    if not parsed:
        return []
    builds = parsed.get("builds", {})
    try:
        here = parsed["parties"][int(slot["party_no"]) - 1]["slots"][int(slot["position_no"]) - 1]
    except (IndexError, KeyError, ValueError):
        here = []
    play = next((builds.get(b, {}).get("playstyle") for b in here or [] if builds.get(b)), "")
    names = []
    for bid, b in builds.items():
        if bid == compoweb.FILL_BATTLEMOUNT_ID or b.get("playstyle") == "battlemount":
            continue
        names.append((b.get("playstyle") != play, b.get("name") or "Build"))
    return list(dict.fromkeys(n for _, n in sorted(names, key=lambda x: (x[0], x[1].casefold()))))


class CTASlotOptionModal(discord.ui.Modal, title="Agregar opción al slot"):
    name = discord.ui.TextInput(label="Nombre de la opción", max_length=40, placeholder="Spiked off cd")

    def __init__(self, parent: "CTASlotOptionsView"):
        super().__init__()
        self.parent = parent

    async def on_submit(self, interaction: discord.Interaction):
        await self.parent.add(interaction, str(self.name.value).strip())


class CTASlotOptionsView(discord.ui.View):
    """Agregar o quitar opciones a una posición: «GALATINAS» -> «GALATINAS / Spiked off cd». Se conservan al hacer /compo actualizar."""

    def __init__(self, composition: dict, slot: dict, actor_id: int, builds: list):
        super().__init__(timeout=300)
        self.composition, self.slot, self.actor_id, self.builds = composition, slot, actor_id, builds
        self.refresh()

    def text(self) -> str:
        opts = cta_slot_options(int(self.slot["id"]))
        return (f"🔀 **P{self.slot['party_no']} · {self.slot['role_name']}**\n"
                + (f"Opciones agregadas: {', '.join(opts)}\n" if opts else "")
                + "Elegí una build de la compo para sumarla como opción, o escribí otra. El rol que pide la posición no cambia.")

    def refresh(self):
        self.clear_items()
        have = {x.casefold() for x in cta_name_parts(self.slot["role_name"])}
        avail = [n for n in self.builds if n.casefold() not in have][:25]
        if avail:
            sel = discord.ui.Select(placeholder="Agregar una build de la compo", options=[discord.SelectOption(label=n[:100], value=n[:100]) for n in avail])
            async def on_add(interaction, sel=sel):
                await self.add(interaction, sel.values[0])
            sel.callback = on_add
            self.add_item(sel)
        opts = cta_slot_options(int(self.slot["id"]))
        if opts:
            rem = discord.ui.Select(placeholder="Quitar una opción", options=[discord.SelectOption(label=n[:100], value=n[:100]) for n in opts[:25]])
            async def on_rem(interaction, rem=rem):
                await self.remove(interaction, rem.values[0])
            rem.callback = on_rem
            self.add_item(rem)
        write = discord.ui.Button(label="Escribir otra", style=discord.ButtonStyle.secondary, emoji="✏️")
        async def on_write(interaction):
            await interaction.response.send_modal(CTASlotOptionModal(self))
        write.callback = on_write
        self.add_item(write)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.actor_id or not is_council_or_admin(interaction.user):
            await interaction.response.send_message("No podés usar este menú.", ephemeral=True)
            return False
        return True

    async def _show(self, interaction: discord.Interaction, new_name: Optional[str], action: str, name: str):
        if new_name is None:
            return await interaction.response.send_message("Esa posición ya no existe.", ephemeral=True)
        self.slot = dict(self.slot, role_name=new_name)
        cta_audit(int(self.composition["guild_id"]), interaction.user.id, action,
                  details=f"comp={self.composition['id']}; slot={self.slot['id']}; option={name}")
        self.refresh()
        if interaction.type == discord.InteractionType.modal_submit and interaction.message is None:
            return await interaction.response.send_message(self.text(), view=self, ephemeral=True)
        await interaction.response.edit_message(content=self.text(), view=self)

    async def add(self, interaction: discord.Interaction, name: str):
        name = " ".join((name or "").split()).replace(" / ", " ")
        if not name:
            return await interaction.response.send_message("La opción no puede quedar vacía.", ephemeral=True)
        await self._show(interaction, cta_add_slot_option(int(self.composition["id"]), int(self.slot["id"]), name), "composition_slot_option_add", name)

    async def remove(self, interaction: discord.Interaction, name: str):
        await self._show(interaction, cta_remove_slot_option(int(self.composition["id"]), int(self.slot["id"]), name), "composition_slot_option_remove", name)


class CTASlotBuildModal(discord.ui.Modal, title="Build de la posición"):
    link = discord.ui.TextInput(label="Link de la build en albionzvz.com", max_length=300, required=False,
                                placeholder="https://www.albionzvz.com/... · vacío o «quitar» = volver a la de la compo")

    def __init__(self, composition: dict, slot: dict, actor_id: int):
        super().__init__()
        self.composition, self.slot, self.actor_id = composition, slot, actor_id

    async def on_submit(self, interaction: discord.Interaction):
        cid, gid = int(self.composition["id"]), int(self.composition["guild_id"])
        pn, pos = int(self.slot["party_no"]), int(self.slot["position_no"])
        text = str(self.link.value or "").strip()
        if not text or text.casefold() == "quitar":
            removed = await asyncio.to_thread(compoweb.clear_slot_build, DB_PATH, cid, pn, pos)
            if removed:
                cta_audit(gid, interaction.user.id, "composition_slot_build_clear", details=f"comp={cid}; P{pn}-{pos}")
            return await interaction.response.send_message(
                f"✅ P{pn}-{pos} vuelve a usar la build de la compo. El nombre y el rol se restauran con `/compo actualizar`." if removed
                else f"P{pn}-{pos} no tenía una build puesta a mano.", ephemeral=True)
        bid = compoweb.comp_id_from(text)
        if not bid:
            return await interaction.response.send_message("No encontré el ID de la build en ese link.", ephemeral=True)
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            data = await asyncio.to_thread(compoweb.fetch_build, DB_PATH, bid, True)
            meta = compoweb.build_meta(bid, data)
        except compoweb.WebError as exc:
            return await interaction.followup.send(f"❌ {exc}", ephemeral=True)
        except Exception as exc:
            print(f"Build de la posición {bid}: {exc!r}")
            return await interaction.followup.send("❌ No pude leer esa build (¿el link es de una build?).", ephemeral=True)
        await asyncio.to_thread(compoweb.set_slot_build, DB_PATH, cid, pn, pos, meta)
        guild = interaction.guild
        names = _armas.weapon_names(DB_PATH, gid)
        role_icon = (lambda rid: compoweb.icon_of_role(guild.get_role(int(rid)))) if guild is not None else None
        defs, notes = compoweb.build_slot_defs(compoweb.apply_slot_builds(None, {(1, 1): meta}), {}, lambda w: _armas.role_for(DB_PATH, gid, w),
                                               lambda l: _armas.discord_role_for(DB_PATH, gid, l), lambda w: names.get(w), role_icon)
        d = defs[0]
        role_name = cta_name_with_options(d["role_name"], cta_slot_options(int(self.slot["id"])))
        db_execute("UPDATE cta_slots SET role_name=?, emoji=?, access_mode=?, role_ids_json=?, access_match='any' WHERE id=? AND composition_id=?",
                   (role_name, d["emoji"], d["access_mode"], json.dumps(d["role_ids"]), self.slot["id"], cid))
        db_execute("UPDATE cta_compositions SET updated_at=? WHERE id=?", (cta_now_iso(), cid))
        cta_audit(gid, interaction.user.id, "composition_slot_build_set", details=f"comp={cid}; P{pn}-{pos}; build={bid}")
        extra = cta_web_notes_text(notes, [])
        await interaction.followup.send((f"✅ P{pn}-{pos} ahora usa la build **{meta['name']}** (se conserva al hacer `/compo actualizar`)."
                                         + ("\n" + extra if extra else "") + cta_active_notice(cid))[:1990], ephemeral=True)


class CTACompositionEditorView(discord.ui.View):
    def __init__(self, composition: dict, actor_id: int, party_filter: Optional[int] = None):
        super().__init__(timeout=300)
        self.composition = composition
        self.actor_id = actor_id
        self.party_filter = party_filter
        parties = sorted({int(s["party_no"]) for s in composition["slots"]})
        if parties and party_filter is None:
            self.party_filter = parties[0]
        if len(parties) > 1:
            pselect = discord.ui.Select(placeholder="Elegí una party para editar", options=[discord.SelectOption(label=f"Party {p}", value=str(p), default=(p == self.party_filter)) for p in parties[:25]])
            pselect.callback = self.select_party
            self.add_item(pselect)
        numbering = {s["id"]: n for n, s in cta_number_slots(composition["slots"])}
        visible_slots = [s for s in composition["slots"] if self.party_filter is None or int(s["party_no"]) == int(self.party_filter)]
        self.selected_slot_id = visible_slots[0]["id"] if visible_slots else None
        options = [discord.SelectOption(label=f"#{numbering[s['id']]} · P{s['party_no']} · {s['role_name']}"[:100], value=str(s["id"]), default=(s["id"] == self.selected_slot_id)) for s in visible_slots[:25]]
        if options:
            select = discord.ui.Select(placeholder="Elegí una posición para editar", options=options)
            select.callback = self.select_slot
            self.add_item(select)
        add = discord.ui.Button(label="Agregar posición", style=discord.ButtonStyle.success, emoji="➕")
        bulk = discord.ui.Button(label="Agregar varias", style=discord.ButtonStyle.success, emoji="📋")
        edit_party = discord.ui.Button(label="Editar party completa", style=discord.ButtonStyle.primary, emoji="📝", disabled=not options)
        edit = discord.ui.Button(label="Editar nombre/icono", style=discord.ButtonStyle.primary, emoji="✏️", disabled=not options)
        access = discord.ui.Button(label="Restringir por roles", style=discord.ButtonStyle.secondary, emoji="🔒", disabled=not options)
        delete = discord.ui.Button(label="Eliminar posición", style=discord.ButtonStyle.danger, emoji="🗑️", disabled=not options)
        preview = discord.ui.Button(label="Ver composición", style=discord.ButtonStyle.secondary, emoji="👁️")
        party_access = discord.ui.Button(label="Restringir party", style=discord.ButtonStyle.secondary, emoji="🛡️")
        move = discord.ui.Button(label="Mover / reordenar", style=discord.ButtonStyle.primary, emoji="↕️", disabled=not options)
        option = discord.ui.Button(label="Opciones del slot", style=discord.ButtonStyle.primary, emoji="🔀", disabled=not options)
        build_link = discord.ui.Button(label="Link de build", style=discord.ButtonStyle.secondary, emoji="🔗", disabled=not options)
        option.callback = self.slot_options
        build_link.callback = self.slot_build_link
        add.callback = self.add_slot
        bulk.callback = self.bulk_add
        edit_party.callback = self.edit_party
        edit.callback = self.edit_slot
        access.callback = self.access_slot
        delete.callback = self.delete_slot
        preview.callback = self.preview
        party_access.callback = self.configure_party_access
        move.callback = self.move_slot
        for item in (add, bulk, edit_party, edit, access, delete, preview, move, option, build_link):
            self.add_item(item)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.actor_id:
            await interaction.response.send_message("Este editor lo abrió otra persona.", ephemeral=True)
            return False
        if not is_council_or_admin(interaction.user):
            await interaction.response.send_message("No tenés permisos para editar composiciones.", ephemeral=True)
            return False
        return True

    async def select_party(self, interaction: discord.Interaction):
        party = int(interaction.data["values"][0])
        fresh = cta_get_composition(int(self.composition["guild_id"]), self.composition["name"])
        await interaction.response.edit_message(content=f"**Editor de composición: {fresh['name']} · Party {party}**\nElegí una posición y después una acción.", view=CTACompositionEditorView(fresh, self.actor_id, party_filter=party))

    async def select_slot(self, interaction: discord.Interaction):
        self.selected_slot_id = int(interaction.data["values"][0])
        await interaction.response.defer()

    def _current_slot(self):
        fresh = cta_get_composition(int(self.composition["guild_id"]), self.composition["name"])
        return next((s for s in fresh["slots"] if s["id"] == self.selected_slot_id), None) if fresh else None

    async def add_slot(self, interaction: discord.Interaction):
        party = int(self.party_filter or 1)
        count = db_fetchall("SELECT COUNT(*) AS n FROM cta_slots WHERE composition_id=? AND party_no=?", (self.composition["id"], party))[0]["n"]
        await interaction.response.send_modal(CTAAddSlotModal(self.composition["id"], self.composition["guild_id"], interaction.user.id, party_default=party, position_default=int(count) + 1))

    async def bulk_add(self, interaction: discord.Interaction):
        await interaction.response.send_modal(CTABulkAddModal(self.composition["id"], self.composition["guild_id"], interaction.user.id, party_default=int(self.party_filter or 1)))

    async def edit_party(self, interaction: discord.Interaction):
        party = int(self.party_filter or 1)
        fresh = cta_get_composition(int(self.composition["guild_id"]), self.composition["name"])
        slots = [s_ for s_ in (fresh["slots"] if fresh else []) if int(s_["party_no"]) == party]
        slots.sort(key=lambda s_: int(s_["position_no"]))
        if not slots:
            return await interaction.response.send_message("Esa party todavía no tiene posiciones. Usá «Agregar varias».", ephemeral=True)
        await interaction.response.send_modal(CTAEditPartyModal(self.composition["id"], self.composition["guild_id"], interaction.user.id, party, slots))

    async def edit_slot(self, interaction: discord.Interaction):
        slot = self._current_slot()
        if not slot:
            return await interaction.response.send_message("Elegí primero una posición.", ephemeral=True)
        await interaction.response.send_modal(CTAEditSlotModal(self.composition["id"], slot, self.composition["guild_id"], interaction.user.id))

    async def access_slot(self, interaction: discord.Interaction):
        slot = self._current_slot()
        if not slot:
            return await interaction.response.send_message("Elegí primero una posición.", ephemeral=True)
        await interaction.response.send_message(f"Elegí los roles permitidos para **P{slot['party_no']} · {slot['role_name']}**. Si no elegís ninguno, la posición queda abierta para todos.", view=CTAAccessRoleView(self.composition["id"], slot, self.composition["guild_id"], interaction.user.id), ephemeral=True)

    async def move_slot(self, interaction: discord.Interaction):
        slot = self._current_slot()
        if not slot:
            return await interaction.response.send_message("Elegí primero una posición.", ephemeral=True)
        await interaction.response.send_modal(CTAMoveSlotModal(self.composition, slot, interaction.user.id))

    async def slot_options(self, interaction: discord.Interaction):
        slot = self._current_slot()
        if not slot:
            return await interaction.response.send_message("Elegí primero una posición.", ephemeral=True)
        builds = await cta_comp_build_names(self.composition, slot)
        view = CTASlotOptionsView(self.composition, slot, interaction.user.id, builds)
        await interaction.response.send_message(view.text(), view=view, ephemeral=True)

    async def slot_build_link(self, interaction: discord.Interaction):
        slot = self._current_slot()
        if not slot:
            return await interaction.response.send_message("Elegí primero una posición.", ephemeral=True)
        if compoweb is None:
            return await interaction.response.send_message("Las builds de AlbionZvZ no están disponibles ahora (revisá el log).", ephemeral=True)
        await interaction.response.send_modal(CTASlotBuildModal(self.composition, slot, interaction.user.id))

    async def delete_slot(self, interaction: discord.Interaction):
        slot = self._current_slot()
        if not slot:
            return await interaction.response.send_message("Elegí primero una posición.", ephemeral=True)
        view = CTAConfirmDeleteSlotView(self.composition, slot, interaction.user.id)
        await interaction.response.send_message(f"¿Eliminar **P{slot['party_no']} · {slot['role_name']}**? Las posiciones siguientes de esa party se renumeran.", view=view, ephemeral=True)

    async def configure_party_access(self, interaction: discord.Interaction):
        fresh = cta_get_composition(int(self.composition["guild_id"]), self.composition["name"])
        parties = sorted({int(s["party_no"]) for s in fresh["slots"]}) if fresh else []
        if not parties:
            return await interaction.response.send_message("Agregá al menos una posición antes de restringir una party.", ephemeral=True)
        await interaction.response.send_message(f"Elegí el **rol general** de la **Party {self.party_filter}** (o cambiá de party en el primer menú). Sin ese rol nadie se puede anotar en la party; las posiciones con su propio rol lo siguen pidiendo además. Sin elegir ningún rol, la party queda abierta.", view=CTAPartyAccessView(self.composition, parties, interaction.user.id, selected=self.party_filter), ephemeral=True)

    async def preview(self, interaction: discord.Interaction):
        comp = cta_get_composition(self.composition["guild_id"], self.composition["name"])
        if not comp:
            return await interaction.response.send_message("No encontré la composición.", ephemeral=True)
        specs = cta_party_specs(cta_snapshot_from_comp(comp)["slots"], show_roles=True)
        await cta_send_spec_groups(interaction, f"**Composición: {comp['name']}** · {len(comp['slots'])} posiciones" if comp["slots"] else f"**{comp['name']}** todavía no tiene posiciones.", specs)


class CTAConfirmDeleteSlotView(discord.ui.View):
    def __init__(self, composition: dict, slot: dict, actor_id: int):
        super().__init__(timeout=60)
        self.composition, self.slot, self.actor_id = composition, slot, actor_id
        yes = discord.ui.Button(label="Confirmar eliminación", style=discord.ButtonStyle.danger)
        no = discord.ui.Button(label="Cancelar", style=discord.ButtonStyle.secondary)
        yes.callback = self.confirm
        no.callback = self.cancel
        self.add_item(yes); self.add_item(no)

    async def confirm(self, interaction: discord.Interaction):
        if interaction.user.id != self.actor_id:
            return await interaction.response.send_message("Solo quien abrió la confirmación puede usarla.", ephemeral=True)
        with db_immediate() as conn:
            conn.execute("DELETE FROM cta_slots WHERE id=? AND composition_id=?", (self.slot["id"], self.composition["id"]))
            rows = conn.execute("SELECT id FROM cta_slots WHERE composition_id=? AND party_no=? ORDER BY position_no", (self.composition["id"], self.slot["party_no"])).fetchall()
            for new_pos, (sid,) in enumerate(rows, start=1):
                conn.execute("UPDATE cta_slots SET position_no=? WHERE id=?", (new_pos, sid))
            conn.execute("UPDATE cta_compositions SET updated_at=? WHERE id=?", (cta_now_iso(), self.composition["id"]))
        cta_audit(self.composition["guild_id"], interaction.user.id, "composition_delete_slot", details=f"slot={self.slot['id']}")
        await interaction.response.edit_message(content="✅ Posición eliminada. La numeración se actualizó sola.", view=None)

    async def cancel(self, interaction: discord.Interaction):
        if interaction.user.id != self.actor_id:
            return await interaction.response.send_message("Solo quien abrió la confirmación puede usarla.", ephemeral=True)
        await interaction.response.edit_message(content="Operación cancelada.", view=None)


def cta_valid_composition_name(name: str) -> bool:
    return bool(CTA_NAME_RE.fullmatch(name or ""))


class CTACompositionGroup(app_commands.Group):
    def __init__(self):
        super().__init__(name="compo", description="Administrar composiciones de Smogg")

    async def _admin_check(self, interaction: discord.Interaction):
        member = interaction.user
        return is_council_or_admin(member)

    @app_commands.command(name="crear", description="Crear una composición vacía")
    @app_commands.describe(nombre="Nombre único de la composición", content="true = composición para /content (por defecto false)")
    async def crear(self, interaction: discord.Interaction, nombre: str, content: bool = False):
        if not await self._admin_check(interaction):
            return await interaction.response.send_message("Solo el Staff o los administradores pueden crear composiciones.", ephemeral=True)
        name = nombre.strip()
        if not cta_valid_composition_name(name):
            return await interaction.response.send_message("Usá un nombre de 2 a 40 caracteres: letras, números, espacios, guiones o guion bajo.", ephemeral=True)
        try:
            db_execute("INSERT INTO cta_compositions(guild_id,name,created_by,updated_at,content) VALUES (?,?,?,?,?)",
                       (interaction.guild_id, name, interaction.user.id, cta_now_iso(), int(content)))
        except sqlite3.IntegrityError:
            return await interaction.response.send_message("Ya existe una composición con ese nombre.", ephemeral=True)
        cta_audit(interaction.guild_id, interaction.user.id, "composition_create", details=name + (" (content)" if content else ""))
        await interaction.response.send_message(f"✅ Composición **{name}** creada" + (" para `/content`" if content else "")
                                                + ". Agregale posiciones con `/compo editar`.", ephemeral=True)

    @app_commands.command(name="listar", description="Listar composiciones guardadas")
    async def listar(self, interaction: discord.Interaction):
        if not await self._admin_check(interaction):
            return await interaction.response.send_message("Solo el Council o los administradores pueden listar composiciones.", ephemeral=True)
        rows = db_fetchall("""SELECT c.name, c.track, COUNT(s.id) AS n, COUNT(DISTINCT s.party_no) AS p
                              FROM cta_compositions c LEFT JOIN cta_slots s ON s.composition_id=c.id
                              WHERE c.guild_id=? GROUP BY c.id ORDER BY c.name COLLATE NOCASE""", (interaction.guild_id,))
        lines = [f"• **{r['name']}** · {r['p']} parties · {r['n']} posiciones" for r in rows]
        await interaction.response.send_message("**Composiciones guardadas**\n" + ("\n".join(lines) if lines else "Todavía no hay composiciones."), ephemeral=True)

    @app_commands.command(name="ver", description="Ver una composición guardada")
    @app_commands.describe(nombre="Nombre de la composición")
    async def ver(self, interaction: discord.Interaction, nombre: str):
        comp = cta_get_composition(interaction.guild_id, nombre)
        if not comp:
            return await interaction.response.send_message("No existe esa composición. Mirá las guardadas con `/compo listar`.", ephemeral=True)
        if not comp["slots"]:
            return await interaction.response.send_message(f"**{comp['name']}** todavía no tiene posiciones.", ephemeral=True)
        specs = cta_party_specs(cta_snapshot_from_comp(comp)["slots"], show_roles=True)
        builds = f"\n🔗 [Builds]({comp['builds_url']})" if comp.get("builds_url") else ""
        legacy = f"\n⏳ Prioridad Legacy: la Party 1 es solo para el rol Legacy los primeros {CTA_LEGACY_MINUTES} min de la CTA." if comp.get("legacy_first") else ""
        await cta_send_spec_groups(interaction, f"**Composición: {comp['name']}** · {len(comp['slots'])} posiciones{builds}{legacy}", specs)

    @app_commands.command(name="editar", description="Abrir el editor interactivo de una composición")
    @app_commands.describe(nombre="Nombre de la composición")
    async def editar(self, interaction: discord.Interaction, nombre: str):
        if not await self._admin_check(interaction):
            return await interaction.response.send_message("No tenés permisos para editar composiciones.", ephemeral=True)
        comp = cta_get_composition(interaction.guild_id, nombre)
        if not comp:
            return await interaction.response.send_message("No existe esa composición. Podés crearla con `/compo crear`.", ephemeral=True)
        await interaction.response.send_message(f"**Editor de composición: {comp['name']}**\nElegí una posición y después una acción. Los cambios se guardan al instante." + cta_active_notice(comp["id"]), view=CTACompositionEditorView(comp, interaction.user.id), ephemeral=True)

    @app_commands.command(name="duplicar", description="Duplicar una composición")
    @app_commands.describe(nombre="Composición original", nuevo_nombre="Nombre de la copia")
    async def duplicar(self, interaction: discord.Interaction, nombre: str, nuevo_nombre: str):
        if not await self._admin_check(interaction):
            return await interaction.response.send_message("No tenés permisos para duplicar composiciones.", ephemeral=True)
        comp = cta_get_composition(interaction.guild_id, nombre)
        if not comp:
            return await interaction.response.send_message("No existe la composición original.", ephemeral=True)
        new_name = nuevo_nombre.strip()
        if not cta_valid_composition_name(new_name):
            return await interaction.response.send_message("Usá un nombre de 2 a 40 caracteres: letras, números, espacios, guiones o guion bajo.", ephemeral=True)
        try:
            with db_immediate() as conn:
                cur = conn.execute("INSERT INTO cta_compositions(guild_id,name,created_by,updated_at,builds_url,legacy_first) VALUES (?,?,?,?,?,?)", (interaction.guild_id, new_name, interaction.user.id, cta_now_iso(), comp.get("builds_url"), int(bool(comp.get("legacy_first")))))
                new_id = cur.lastrowid
                for s in comp["slots"]:
                    conn.execute("INSERT INTO cta_slots(composition_id,party_no,position_no,role_name,emoji,access_mode,role_ids_json,access_match) VALUES (?,?,?,?,?,?,?,?)", (new_id, s["party_no"], s["position_no"], s["role_name"], s["emoji"], s["access_mode"], json.dumps(s["role_ids"]), s["access_match"]))
                conn.execute("""INSERT INTO cta_party_access(composition_id,party_no,access_mode,role_ids_json,access_match)
                                SELECT ?, party_no, access_mode, role_ids_json, access_match FROM cta_party_access WHERE composition_id=?""", (new_id, comp["id"]))
        except sqlite3.IntegrityError:
            return await interaction.response.send_message("Ya existe una composición con ese nombre.", ephemeral=True)
        cta_audit(interaction.guild_id, interaction.user.id, "composition_duplicate", details=f"{comp['name']} -> {new_name}")
        await interaction.response.send_message(f"✅ **{comp['name']}** se duplicó como **{new_name}** (con sus restricciones de roles).", ephemeral=True)

    @app_commands.command(name="renombrar", description="Cambiar el nombre de una composición")
    @app_commands.describe(nombre="Nombre actual", nuevo_nombre="Nombre nuevo")
    async def renombrar(self, interaction: discord.Interaction, nombre: str, nuevo_nombre: str):
        if not await self._admin_check(interaction):
            return await interaction.response.send_message("No tenés permisos para renombrar composiciones.", ephemeral=True)
        comp = cta_get_composition(interaction.guild_id, nombre)
        if not comp:
            return await interaction.response.send_message("No existe esa composición.", ephemeral=True)
        new_name = nuevo_nombre.strip()
        if not cta_valid_composition_name(new_name):
            return await interaction.response.send_message("Usá un nombre de 2 a 40 caracteres: letras, números, espacios, guiones o guion bajo.", ephemeral=True)
        try:
            db_execute("UPDATE cta_compositions SET name=?, updated_at=? WHERE id=?", (new_name, cta_now_iso(), comp["id"]))
        except sqlite3.IntegrityError:
            return await interaction.response.send_message("Ya existe una composición con ese nombre.", ephemeral=True)
        cta_audit(interaction.guild_id, interaction.user.id, "composition_rename", details=f"{comp['name']} -> {new_name}")
        await interaction.response.send_message(f"✅ **{comp['name']}** ahora se llama **{new_name}**. Las CTA ya publicadas conservan su nombre.", ephemeral=True)

    @app_commands.command(name="legacy", description=f"Activar o desactivar la prioridad Legacy (Party 1 solo para Legacy los primeros {CTA_LEGACY_MINUTES} min)")
    @app_commands.describe(nombre="Nombre de la composición", activar=f"true = la Party 1 es solo para Legacy los primeros {CTA_LEGACY_MINUTES} minutos de cada /cta; false = sin prioridad")
    async def legacy(self, interaction: discord.Interaction, nombre: str, activar: bool):
        if not await self._admin_check(interaction):
            return await interaction.response.send_message("No tenés permisos para editar composiciones.", ephemeral=True)
        comp = cta_get_composition(interaction.guild_id, nombre)
        if not comp:
            return await interaction.response.send_message("No existe esa composición. Mirá las guardadas con `/compo listar`.", ephemeral=True)
        db_execute("UPDATE cta_compositions SET legacy_first=?, updated_at=? WHERE id=?", (int(activar), cta_now_iso(), comp["id"]))
        cta_audit(interaction.guild_id, interaction.user.id, "composition_legacy", details=f"{comp['name']}: {'activada' if activar else 'desactivada'}")
        if activar:
            msg = (f"✅ **{comp['name']}**: en las CTA nuevas, los primeros {CTA_LEGACY_MINUTES} minutos la **Party 1** es solo para <@&{CTA_LEGACY_ROLE_ID}>. "
                   "Después se abre para todos con las reglas de siempre.")
        else:
            msg = f"✅ **{comp['name']}**: sin prioridad Legacy."
        await interaction.response.send_message(msg + cta_active_notice(comp["id"]), ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

    @app_commands.command(name="ava", description="Marcar si el split de esta composición es un split-ava")
    @app_commands.describe(nombre="Nombre de la composición", activar="true = el split que sale de esta composición es split-ava; false = split normal")
    async def ava(self, interaction: discord.Interaction, nombre: str, activar: bool):
        if not await self._admin_check(interaction):
            return await interaction.response.send_message("No tenés permisos para editar composiciones.", ephemeral=True)
        comp = cta_get_composition(interaction.guild_id, nombre)
        if not comp:
            return await interaction.response.send_message("No existe esa composición. Mirá las guardadas con `/compo listar`.", ephemeral=True)
        db_execute("UPDATE cta_compositions SET ava=?, updated_at=? WHERE id=?", (int(activar), cta_now_iso(), comp["id"]))
        cta_audit(interaction.guild_id, interaction.user.id, "composition_ava", details=f"{comp['name']}: {'split-ava' if activar else 'split normal'}")
        msg = (f"✅ **{comp['name']}**: el split de las CTA nuevas va a ser un **split-ava**." if activar
               else f"✅ **{comp['name']}**: el split de las CTA nuevas va a ser un split normal.")
        await interaction.response.send_message(msg + cta_active_notice(comp["id"]), ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

    @app_commands.command(name="content", description="Marcar si una composición se puede usar en /content")
    @app_commands.describe(nombre="Nombre de la composición", activar="true = se puede publicar con /content; false = no aparece en /content")
    async def content(self, interaction: discord.Interaction, nombre: str, activar: bool):
        if not await self._admin_check(interaction):
            return await interaction.response.send_message("No tenés permisos para editar composiciones.", ephemeral=True)
        comp = cta_get_composition(interaction.guild_id, nombre)
        if not comp:
            return await interaction.response.send_message("No existe esa composición. Mirá las guardadas con `/compo listar`.", ephemeral=True)
        db_execute("UPDATE cta_compositions SET content=?, updated_at=? WHERE id=?", (int(activar), cta_now_iso(), comp["id"]))
        cta_audit(interaction.guild_id, interaction.user.id, "composition_content", details=f"{comp['name']}: {'content' if activar else 'no content'}")
        msg = (f"✅ **{comp['name']}** ahora es una composición de content: ya aparece en `/content`." if activar
               else f"✅ **{comp['name']}** ya no es de content: no aparece en `/content`.")
        await interaction.response.send_message(msg, ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

    @app_commands.command(name="builds", description="Poner o quitar el link de builds de una composición")
    @app_commands.describe(nombre="Nombre de la composición", link="Link a la web de builds (https://...). Vacío o «quitar» = sacar el link")
    async def builds(self, interaction: discord.Interaction, nombre: str, link: Optional[str] = None):
        if not await self._admin_check(interaction):
            return await interaction.response.send_message("No tenés permisos para editar composiciones.", ephemeral=True)
        comp = cta_get_composition(interaction.guild_id, nombre)
        if not comp:
            return await interaction.response.send_message("No existe esa composición. Mirá las guardadas con `/compo listar`.", ephemeral=True)
        try:
            url = cta_clean_builds_url(link)
        except ValueError as exc:
            return await interaction.response.send_message(f"❌ {exc}", ephemeral=True)
        db_execute("UPDATE cta_compositions SET builds_url=?, updated_at=? WHERE id=?", (url, cta_now_iso(), comp["id"]))
        cta_audit(interaction.guild_id, interaction.user.id, "composition_builds", details=f"{comp['name']}: {url or 'quitado'}")
        if url:
            msg = f"✅ **{comp['name']}** ahora tiene el link [Builds]({url}). Aparece en el panel de las CTA nuevas que uses con esta composición."
        else:
            msg = f"✅ Saqué el link de builds de **{comp['name']}**."
        await interaction.response.send_message(msg, ephemeral=True, suppress_embeds=True)

    @app_commands.command(name="eliminar", description="Eliminar una composición guardada")
    @app_commands.describe(nombre="Nombre de la composición")
    async def eliminar(self, interaction: discord.Interaction, nombre: str):
        if not await self._admin_check(interaction):
            return await interaction.response.send_message("No tenés permisos para eliminar composiciones.", ephemeral=True)
        comp = cta_get_composition(interaction.guild_id, nombre)
        if not comp:
            return await interaction.response.send_message("No existe esa composición.", ephemeral=True)
        view = CTAConfirmDeleteCompositionView(comp, interaction.user.id)
        await interaction.response.send_message(f"¿Eliminar **{comp['name']}**? Las CTA ya iniciadas conservan su copia y sus inscripciones." + cta_active_notice(comp["id"]), view=view, ephemeral=True)


class CTAConfirmDeleteCompositionView(discord.ui.View):
    def __init__(self, comp: dict, actor_id: int):
        super().__init__(timeout=60); self.comp, self.actor_id = comp, actor_id
        yes = discord.ui.Button(label="Eliminar composición", style=discord.ButtonStyle.danger)
        no = discord.ui.Button(label="Cancelar", style=discord.ButtonStyle.secondary)
        yes.callback = self.confirm; no.callback = self.cancel
        self.add_item(yes); self.add_item(no)
    async def confirm(self, interaction: discord.Interaction):
        if interaction.user.id != self.actor_id:
            return await interaction.response.send_message("Solo quien inició la operación puede confirmarla.", ephemeral=True)
        db_execute("DELETE FROM cta_compositions WHERE id=?", (self.comp["id"],))
        cta_audit(self.comp["guild_id"], interaction.user.id, "composition_delete", details=self.comp["name"])
        await interaction.response.edit_message(content="✅ Composición eliminada. Las CTA ya publicadas conservan su copia.", view=None)
    async def cancel(self, interaction: discord.Interaction):
        if interaction.user.id != self.actor_id:
            return await interaction.response.send_message("Solo quien inició la operación puede cancelarla.", ephemeral=True)
        await interaction.response.edit_message(content="Operación cancelada.", view=None)


compo_group = CTACompositionGroup()      # /compo reglas y el registro en el árbol se hacen en setup()


async def cta_name_autocomplete(interaction: discord.Interaction, current: str):
    rows = db_fetchall("SELECT name FROM cta_compositions WHERE guild_id=? AND name LIKE ? COLLATE NOCASE ORDER BY name COLLATE NOCASE LIMIT 25",
                       (interaction.guild_id, f"%{current.strip()}%"))
    return [app_commands.Choice(name=r["name"][:100], value=r["name"]) for r in rows]


# ---------- /compo importar y /compo actualizar: composiciones desde albionzvz.com ----------
try:
    import compoweb
    import armas_roles as _armas
except Exception:
    import traceback as _tb
    compoweb = _armas = None
    print("No se pudo cargar la importación desde AlbionZvZ (compoweb.py):\n" + _tb.format_exc())


def cta_web_load(guild_id: int, web_id: str, force: bool, comp_id: Optional[int] = None):
    """(Bloqueante: usar con asyncio.to_thread.) Lee la compo y arma las posiciones. El arma de cada build viene en la propia página;
    solo se consulta la API de una build si la página no trae su arma."""
    parsed = compoweb.fetch_comp(web_id, DB_PATH)
    patched = compoweb.with_slot_builds(DB_PATH, comp_id, parsed) if comp_id else parsed      # las builds puestas a mano en una posición pisan las de la web
    ids = [bid for party in patched["parties"] for slot in party["slots"] for bid in slot
           if bid != compoweb.FILL_BATTLEMOUNT_ID and bid not in patched.get("weapons", {})]
    builds, failed = compoweb.fetch_builds(DB_PATH, ids, force=force) if ids else ({}, [])
    names = _armas.weapon_names(DB_PATH, guild_id)
    guild = bot.get_guild(guild_id)
    role_icon = (lambda rid: compoweb.icon_of_role(guild.get_role(int(rid)))) if guild is not None else None      # la posición lleva el ícono de su rol de permiso
    defs, notes = compoweb.build_slot_defs(patched, builds, lambda w: _armas.role_for(DB_PATH, guild_id, w),
                                           lambda l: _armas.discord_role_for(DB_PATH, guild_id, l), lambda w: names.get(w), role_icon)
    return parsed, defs, notes, failed, len(parsed.get("weapons", {}))


def cta_web_notes_text(notes: dict, failed: list) -> str:
    out = []
    if notes.get("sin_regla"):
        out.append("⚠️ Armas **sin rol** (la posición queda abierta para cualquiera): " + ", ".join(notes["sin_regla"]) + ". Cargalas con `/compo reglas agregar` y ejecutá `/compo actualizar`.")
    if notes.get("sin_discord"):
        out.append("⚠️ Roles de combate **sin rol de Discord**: " + ", ".join(notes["sin_discord"]) + ". Vinculalos con `/compo reglas discord`.")
    if notes.get("sin_datos") or failed:
        out.append(f"⚠️ No pude leer {len(failed)} build(s) del sitio: esas posiciones quedan abiertas hasta el próximo `/compo actualizar`.")
    return "\n".join(out)


@compo_group.command(name="importar", description="Importar una compo de albionzvz.com o de la web de Smogg como composición del bot")
@app_commands.describe(nombre="Nombre que va a tener la composición en el bot", link="Link de la compo en albionzvz.com o de la web de Smogg",
                       content="true = composición para /content (por defecto false)")
async def compo_importar(interaction: discord.Interaction, nombre: str, link: str, content: bool = False):
    if compoweb is None:
        return await interaction.response.send_message("La importación desde AlbionZvZ no está disponible (revisá el log).", ephemeral=True)
    if not is_council_or_admin(interaction.user):
        return await interaction.response.send_message("Solo el Council o los administradores pueden importar composiciones.", ephemeral=True)
    name = nombre.strip()
    if not cta_valid_composition_name(name):
        return await interaction.response.send_message("Usá un nombre de 2 a 40 caracteres: letras, números, espacios, guiones o guion bajo.", ephemeral=True)
    if cta_get_composition(interaction.guild_id, name):
        return await interaction.response.send_message("Ya existe una composición con ese nombre. Para refrescarla desde la web usá `/compo actualizar`.", ephemeral=True)
    web_id = compoweb.comp_id_from(link)
    if not web_id:
        return await interaction.response.send_message("No encontré la compo en ese link (tiene que ser `albionzvz.com/comps/…` o el link «Compartir con el bot» de la web de Smogg).", ephemeral=True)
    await interaction.response.defer(ephemeral=True)
    try:
        parsed, defs, notes, failed, n_builds = await asyncio.to_thread(cta_web_load, interaction.guild_id, web_id, False)
    except compoweb.WebError as exc:
        return await interaction.followup.send(f"❌ {exc}", ephemeral=True)
    except Exception as exc:
        print(f"/compo importar: {exc!r}")
        return await interaction.followup.send("❌ No pude importar la compo (formato inesperado).", ephemeral=True)
    url = compoweb.web_url(web_id)
    try:
        cid = await asyncio.to_thread(compoweb.create_composition, DB_PATH, interaction.guild_id, name, interaction.user.id, url, defs, cta_now_iso())
    except sqlite3.IntegrityError:
        return await interaction.followup.send("Ya existe una composición con ese nombre.", ephemeral=True)
    await asyncio.to_thread(compoweb.save_link, DB_PATH, cid, web_id, url)
    await asyncio.to_thread(compoweb.save_parsed, DB_PATH, cid, parsed)
    if content:
        db_execute("UPDATE cta_compositions SET content=1 WHERE id=?", (cid,))
    cta_audit(interaction.guild_id, interaction.user.id, "composition_import", details=f"{name} <- {web_id}" + (" (content)" if content else ""))
    restricted = sum(1 for d in defs if d["role_ids"])
    text = (f"✅ Composición {'de content ' if content else ''}**{name}** importada de {compoweb.source_name(web_id)}: **{len(defs)}** posiciones en **{len(parsed['parties'])}** parties "
            f"({n_builds} builds distintas, {restricted} posiciones con rol de Discord asignado).\nVerla: `/compo ver nombre:{name}` · Refrescarla desde la web: `/compo actualizar`.")
    extra = cta_web_notes_text(notes, failed)
    await interaction.followup.send((text + ("\n\n" + extra if extra else ""))[:1990], ephemeral=True)


class CTAWebUpdateView(discord.ui.View):
    def __init__(self, comp_id: int, defs: list, web_id: str, url: str, actor_id: int, parsed: Optional[dict] = None):
        super().__init__(timeout=180)
        self.comp_id, self.defs, self.web_id, self.url, self.actor_id, self.parsed = comp_id, defs, web_id, url, actor_id, parsed
        ok = discord.ui.Button(label="Aplicar cambios", style=discord.ButtonStyle.success)
        no = discord.ui.Button(label="Cancelar", style=discord.ButtonStyle.secondary)
        ok.callback, no.callback = self.apply, self.cancel
        self.add_item(ok); self.add_item(no)

    async def apply(self, interaction: discord.Interaction):
        if interaction.user.id != self.actor_id:
            return await interaction.response.send_message("Solo quien ejecutó el comando puede aplicarlo.", ephemeral=True)
        await asyncio.to_thread(compoweb.apply_update, DB_PATH, self.comp_id, self.defs, cta_now_iso())
        await asyncio.to_thread(compoweb.save_link, DB_PATH, self.comp_id, self.web_id, self.url)
        if self.parsed is not None:
            await asyncio.to_thread(compoweb.save_parsed, DB_PATH, self.comp_id, self.parsed)
        cta_audit(interaction.guild_id, interaction.user.id, "composition_web_update", details=f"comp {self.comp_id} <- {self.web_id}")
        await interaction.response.edit_message(content="✅ Composición actualizada desde AlbionZvZ." + cta_active_notice(self.comp_id), view=None)

    async def cancel(self, interaction: discord.Interaction):
        if interaction.user.id != self.actor_id:
            return await interaction.response.send_message("Solo quien ejecutó el comando puede cancelarlo.", ephemeral=True)
        await interaction.response.edit_message(content="Operación cancelada: no se cambió nada.", view=None)


@compo_group.command(name="actualizar", description="Volver a leer la compo desde albionzvz.com (muestra los cambios antes de aplicar)")
@app_commands.describe(nombre="Composición importada de AlbionZvZ")
async def compo_actualizar(interaction: discord.Interaction, nombre: str):
    if compoweb is None:
        return await interaction.response.send_message("La importación desde AlbionZvZ no está disponible (revisá el log).", ephemeral=True)
    if not is_council_or_admin(interaction.user):
        return await interaction.response.send_message("Solo el Council o los administradores pueden actualizar composiciones.", ephemeral=True)
    comp = cta_get_composition(interaction.guild_id, nombre)
    if not comp:
        return await interaction.response.send_message("No encontré esa composición.", ephemeral=True)
    link = await asyncio.to_thread(compoweb.link_for, DB_PATH, comp["id"])
    if not link:
        return await interaction.response.send_message("Esa composición no viene de AlbionZvZ (se crea con `/compo importar`).", ephemeral=True)
    wait = compoweb.cooldown_left(link)
    if wait:
        return await interaction.response.send_message(f"Se actualizó hace poco: esperá {wait // 60 + 1} min para volver a consultar el sitio.", ephemeral=True)
    await interaction.response.defer(ephemeral=True)
    try:
        parsed, defs, notes, failed, n_builds = await asyncio.to_thread(cta_web_load, interaction.guild_id, link["web_id"], True, comp["id"])
    except compoweb.WebError as exc:
        return await interaction.followup.send(f"❌ {exc}", ephemeral=True)
    except Exception as exc:
        print(f"/compo actualizar: {exc!r}")
        return await interaction.followup.send("❌ No pude leer la compo (formato inesperado).", ephemeral=True)
    defs = cta_defs_with_options(comp, defs)                 # las opciones agregadas a mano se conservan
    d = compoweb.diff_slots(comp["slots"], defs)
    lines = [f"🔄 **{comp['name']}** vs la web: **{len(d['changed'])}** cambiadas · **{len(d['added'])}** nuevas · **{len(d['removed'])}** que sobran · {d['same']} iguales."]
    old = {(int(s["party_no"]), int(s["position_no"])): s for s in comp["slots"]}
    new = {(x["party_no"], x["position_no"]): x for x in defs}
    for key in d["changed"][:12]:
        lines.append(f"• P{key[0]}-{key[1]}: {old[key]['role_name']} → **{new[key]['role_name']}**")
    if len(d["changed"]) > 12:
        lines.append(f"… y {len(d['changed']) - 12} más.")
    extra = cta_web_notes_text(notes, failed)
    if extra:
        lines.append("\n" + extra)
    if not (d["changed"] or d["added"] or d["removed"]):
        await asyncio.to_thread(compoweb.save_link, DB_PATH, comp["id"], link["web_id"], link["url"])
        await asyncio.to_thread(compoweb.save_parsed, DB_PATH, comp["id"], parsed)
        return await interaction.followup.send("\n".join(lines)[:1990] + "\nNo hay nada que cambiar.", ephemeral=True)
    lines.append("Las posiciones que editaste a mano se pisan con lo de la web (las opciones agregadas con 🔀 se conservan)." + cta_active_notice(comp["id"]))
    await interaction.followup.send("\n".join(lines)[:1990], view=CTAWebUpdateView(comp["id"], defs, link["web_id"], link["url"], interaction.user.id, parsed), ephemeral=True)


compo_actualizar.autocomplete("nombre")(cta_name_autocomplete)


async def cta_comp_parsed(comp: dict):
    """Datos de la compo importada, guardados la primera vez (así ver las builds no vuelve a consultar el sitio). None si no viene de la web."""
    link = await asyncio.to_thread(compoweb.link_for, DB_PATH, comp["id"])
    parsed = None
    if link:
        parsed = await asyncio.to_thread(compoweb.load_parsed, DB_PATH, comp["id"])
        if parsed is None:
            parsed = await asyncio.to_thread(compoweb.fetch_comp, link["web_id"], DB_PATH)
            await asyncio.to_thread(compoweb.save_parsed, DB_PATH, comp["id"], parsed)
    return await asyncio.to_thread(compoweb.with_slot_builds, DB_PATH, comp["id"], parsed)      # con las builds puestas a mano en cada posición


async def cta_expected_weapons(run_id: int) -> dict:
    """{user_id: ("P1-3", {armas válidas})} para los anotados en una posición de la compo (no Bomb ni CL).
    Las armas salen de las builds de la composición web (sin tier ni encantamiento). Sin builds: {}."""
    run = cta_run_get(run_id)
    if not run or compoweb is None:
        return {}
    crow = db_fetchall("SELECT * FROM cta_compositions WHERE id=?", (run["composition_id"],))
    if not crow:
        return {}
    try:
        parsed = await cta_comp_parsed(dict(crow[0]))
    except Exception as exc:
        print(f"CTA #{run_id}: no pude leer las builds para comparar armas: {exc!r}")
        return {}
    if not parsed:
        return {}
    weapons = parsed.get("weapons", {})
    by_pos: dict = {}
    for bid, positions in compoweb.build_usage(parsed).items():
        w = _armas.normalize_id(weapons.get(bid, ""))
        if w:
            for p in positions:
                by_pos.setdefault(p, set()).add(w)
    out = {}
    for r in await asyncio.to_thread(cu.positions, DB_PATH, run_id):
        try:
            pn, pos = (int(x) for x in str(r["slot_key"]).split(":", 1))
        except Exception:
            continue                                       # Bomb, CL o posición sin número
        label = f"P{pn}-{pos}"
        if by_pos.get(label):
            out[int(r["user_id"])] = (label, by_pos[label])
    return out


async def cta_build_autocomplete(interaction: discord.Interaction, current: str):
    name = getattr(getattr(interaction, "namespace", None), "nombre", None)
    if compoweb is None or not name:
        return []
    comp = cta_get_composition(interaction.guild_id, str(name))
    parsed = await asyncio.to_thread(compoweb.load_parsed, DB_PATH, comp["id"]) if comp else None
    parsed = await asyncio.to_thread(compoweb.with_slot_builds, DB_PATH, comp["id"], parsed) if comp else None
    if not parsed:
        return []
    cur = (current or "").strip().casefold()
    return [app_commands.Choice(name=f"{b['name']} ({len(b['positions'])})"[:100], value=b["id"])
            for b in compoweb.build_list(parsed) if cur in b["name"].casefold()][:25]


@compo_group.command(name="ver-builds", description="Ver las builds de una composición (arma, armadura, habilidades)")
@app_commands.describe(nombre="Composición", build="Una build en particular (si no elegís, ves la lista y elegís una)")
async def compo_ver_builds(interaction: discord.Interaction, nombre: str, build: Optional[str] = None):
    comp = cta_get_composition(interaction.guild_id, nombre)
    if not comp:
        return await interaction.response.send_message("No existe esa composición. Mirá las guardadas con `/compo listar`.", ephemeral=True)
    url = comp.get("builds_url")
    if compoweb is None:
        return await interaction.response.send_message("Las builds no están disponibles ahora." + (f"\n🔗 {url}" if url else ""), ephemeral=True, suppress_embeds=True)
    await interaction.response.defer(ephemeral=True)
    try:
        parsed = await cta_comp_parsed(comp)
    except Exception as exc:
        print(f"/compo ver-builds: {exc!r}")
        return await interaction.followup.send("❌ No pude leer las builds ahora." + (f"\n🔗 {url}" if url else ""), ephemeral=True, suppress_embeds=True)
    if parsed is None:
        return await interaction.followup.send(f"**{comp['name']}** no tiene builds detalladas (no viene de AlbionZvZ)." + (f"\n🔗 Builds: {url}" if url else "\nMirá sus posiciones con `/compo ver`."),
                                               ephemeral=True, suppress_embeds=True)
    names = _armas.weapon_names(DB_PATH, interaction.guild_id)
    builds = compoweb.build_list(parsed, lambda w: names.get(w))
    if build:
        meta = next((b for b in builds if b["id"] == build), None)
        if meta is None:
            return await interaction.followup.send("No encontré esa build en la composición. Elegila de la lista del comando.", ephemeral=True)
        return await cta_send_build(interaction, comp, meta)
    lines = []
    for b in builds:
        pos = ", ".join(b["positions"][:6]) + (f" +{len(b['positions']) - 6}" if len(b["positions"]) > 6 else "")
        lines.append(f"• **{b['name']}**" + (f" · {b['weapon']}" if b["weapon"] else "") + f" — {pos}")
        short = await asyncio.to_thread(compoweb.list_description, DB_PATH, b["id"])      # descripción de la build (si ya se bajó)
        if short:
            lines.append(f"   ↳ _{short}_")
    emb = discord.Embed(title=f"🧩 Builds de {comp['name']}", color=discord.Color.blurple(),
                        description=("\n".join(lines) or "Esta composición no tiene builds.")[:4000])
    emb.set_footer(text="Elegí una build abajo para ver su imagen con las habilidades.")
    if url:
        emb.add_field(name="🔗 Web", value=url[:1000], inline=False)
    view = CTABuildPickView(comp, builds) if builds else None
    await interaction.followup.send(embed=emb, view=view, ephemeral=True)


@compo_group.command(name="ver-armaduras", description="Cuántas armaduras de placas hay en cada party de una composición")
@app_commands.describe(nombre="Composición")
async def compo_ver_armaduras(interaction: discord.Interaction, nombre: str):
    comp = cta_get_composition(interaction.guild_id, nombre)
    if not comp:
        return await interaction.response.send_message("No existe esa composición. Mirá las guardadas con `/compo listar`.", ephemeral=True)
    if compoweb is None:
        return await interaction.response.send_message("Las builds no están disponibles ahora.", ephemeral=True)
    await interaction.response.defer(ephemeral=True)
    try:
        parsed = await cta_comp_parsed(comp)
        if parsed is None:
            return await interaction.followup.send(f"**{comp['name']}** no tiene builds detalladas (no viene de AlbionZvZ).", ephemeral=True)
        ids = list(dict.fromkeys(b for p in parsed.get("parties", []) for s in p.get("slots", []) for b in (s or [])[:1]
                                 if b != compoweb.FILL_BATTLEMOUNT_ID))
        builds = {}
        for bid in ids:
            try:
                builds[bid] = await asyncio.to_thread(compoweb.fetch_build_any_age, DB_PATH, bid)
            except Exception as exc:
                print(f"/compo ver-armaduras {bid}: {exc!r}")
    except Exception as exc:
        print(f"/compo ver-armaduras: {exc!r}")
        return await interaction.followup.send("❌ No pude leer las builds ahora.", ephemeral=True)
    lines = []
    for n, (title, armors) in enumerate(compoweb.plate_armors_by_party(parsed, builds), start=1):
        lines.append(f"**P{n}** ({title})" if title and title != f"Party {n}" else f"**P{n}**")
        lines.append("\n".join(f"• {a}: **{c}**" for a, c in armors) if armors else "• Sin armaduras de placas")
    emb = discord.Embed(title=f"🛡️ Armaduras de placas — {comp['name']}", color=discord.Color.blurple(),
                        description="\n".join(lines)[:4000] or "La composición no tiene parties.")
    missing = len(ids) - len(builds)
    if missing:
        emb.set_footer(text=f"No pude leer {missing} build(s); no se cuentan.")
    await interaction.followup.send(embed=emb, ephemeral=True)


compo_ver_armaduras.autocomplete("nombre")(cta_name_autocomplete)


buildcard_error = ""
try:
    import buildcard
except Exception as _exc:
    buildcard = None
    buildcard_error = "falta instalar Pillow en el servidor" if "PIL" in repr(_exc) else repr(_exc)[:80]
    print(f"Sin imagen de builds ({buildcard_error}): pip install -r requirements.txt")
else:
    try:
        _ok, _txt = buildcard.cache_summary()
        print(("✅ " if _ok else "⚠️ ") + _txt.replace("`", ""))
    except Exception as _exc:
        print(f"⚠️ No pude revisar la caché de builds: {_exc!r}")


async def cta_send_build(interaction: discord.Interaction, comp: dict, meta: dict):
    """Imagen de la build (con habilidades) con el nombre que le puso quien armó la compo; si no se puede dibujar, el detalle en texto."""
    url = comp.get("builds_url")
    try:
        data = await asyncio.to_thread(compoweb.fetch_build_any_age, DB_PATH, meta["id"])
    except Exception as exc:
        print(f"/compo ver-builds {meta['id']}: {exc!r}")
        return await interaction.followup.send(f"❌ No pude leer el detalle de **{meta['name']}** ahora." + (f"\n🔗 {url}" if url else ""), ephemeral=True, suppress_embeds=True)
    where = f"Usada en: {', '.join(meta['positions'][:20])}" + (" …" if len(meta["positions"]) > 20 else "")
    reason = buildcard_error
    bname, play, desc = compoweb.build_summary(data)
    if buildcard is not None:
        waited = False

        async def _avisar():                 # solo si la imagen no estaba guardada y hay que dibujarla
            nonlocal waited
            await interaction.edit_original_response(content="⏳ Preparando tu build, un momento…")
            waited = True

        try:
            png = await buildcard.render_async(data, meta["name"], on_wait=_avisar)
            caption = compoweb.build_caption(comp["name"], meta["name"], where, desc)
            if waited:
                return await interaction.edit_original_response(content=caption, attachments=[discord.File(io.BytesIO(png), filename="build.png")])
            return await interaction.followup.send(content=caption, file=discord.File(io.BytesIO(png), filename="build.png"), ephemeral=True)
        except Exception as exc:
            print(f"/compo ver-builds: no pude dibujar la imagen de {meta['id']}: {exc!r}")
            reason = f"error al dibujar: {exc.__class__.__name__}: {exc}"[:90]
    emb = discord.Embed(title=f"🧩 {meta['name']}", color=discord.Color.blurple(),
                        description=f"**{compoweb.PLAYSTYLE_ES.get(play, play.upper() or 'Build')}**" + (f" · {desc[:1000]}" if desc else "") + f"\n{where}")
    for label, text in compoweb.build_detail_lines(data):
        emb.add_field(name=label, value=text[:1000], inline=True)
    draft = data.get("build") or data
    draft = draft.get("draft") or draft
    if draft.get("mainHand"):
        emb.set_thumbnail(url=f"https://render.albiononline.com/v1/item/{compoweb.item_type(draft['mainHand'])}.png")
    emb.set_footer(text=f"Composición: {comp['name']}" + (f" · sin imagen: {reason}" if reason else ""))
    await interaction.followup.send(embed=emb, ephemeral=True)


async def cta_show_my_build(interaction: discord.Interaction, run_id: Optional[int]):
    """Botón «Ver mi build»: muestra la build de la posición donde se anotó quien lo toca."""
    run = cta_run_get(run_id) if run_id else None
    if not run:
        return await interaction.response.send_message("No encontré esta CTA.", ephemeral=True)
    rows = db_fetchall("SELECT slot_key FROM cta_signups WHERE cta_id=? AND user_id=?", (run_id, interaction.user.id))
    if not rows:
        if cu.bomb_list(DB_PATH, run_id) and interaction.user.id in cu.bomb_list(DB_PATH, run_id):
            return await interaction.response.send_message("💣 Estás anotado como Bomb: no tenés una build asignada en la composición.", ephemeral=True)
        if interaction.user.id in cu.cl_list(DB_PATH, run_id):
            return await interaction.response.send_message("🪙 Estás anotado como Combat Looter: no tenés una build asignada en la composición.", ephemeral=True)
        return await interaction.response.send_message("No estás anotado en ninguna posición de esta CTA. Anotate escribiendo el número en el hilo.", ephemeral=True)
    slot_key = str(rows[0]["slot_key"])
    try:
        pn, pos = (int(x) for x in slot_key.split(":", 1))
    except Exception:
        return await interaction.response.send_message("No pude identificar tu posición.", ephemeral=True)
    crow = db_fetchall("SELECT * FROM cta_compositions WHERE id=?", (run["composition_id"],))
    if not crow:
        return await interaction.response.send_message(f"Tu posición es P{pn}-{pos}, pero la composición ya no existe.", ephemeral=True)
    comp = dict(crow[0])
    url = comp.get("builds_url")
    if compoweb is None:
        return await interaction.response.send_message(f"Tu posición: P{pn}-{pos}. Las builds no están disponibles ahora." + (f"\n🔗 {url}" if url else ""), ephemeral=True, suppress_embeds=True)
    await interaction.response.defer(ephemeral=True, thinking=True)
    try:
        parsed = await cta_comp_parsed(comp)
    except Exception as exc:
        print(f"CTA #{run_id} ver mi build: {exc!r}")
        return await interaction.followup.send("❌ No pude leer las builds ahora." + (f"\n🔗 {url}" if url else ""), ephemeral=True, suppress_embeds=True)
    if parsed is None:
        return await interaction.followup.send(f"Tu posición: **P{pn}-{pos}**. Esta composición no tiene builds detalladas." + (f"\n🔗 Builds: {url}" if url else ""), ephemeral=True, suppress_embeds=True)
    names = _armas.weapon_names(DB_PATH, run["guild_id"])
    mine = [b for b in compoweb.build_list(parsed, lambda w: names.get(w)) if f"P{pn}-{pos}" in b["positions"]]
    if not mine:
        return await interaction.followup.send(f"Tu posición es **P{pn}-{pos}**, pero no tiene una build definida en la composición.", ephemeral=True)
    if len(mine) == 1:
        return await cta_send_build(interaction, comp, mine[0])
    emb = discord.Embed(title=f"🧩 Tu posición P{pn}-{pos} tiene {len(mine)} builds", color=discord.Color.blurple(),
                        description="\n".join(f"• **{b['name']}**" for b in mine)[:4000])
    emb.set_footer(text="Elegí cuál querés ver.")
    await interaction.followup.send(embed=emb, view=CTABuildPickView(comp, mine), ephemeral=True)


class CTABuildPickView(discord.ui.View):
    """Menús para elegir una build de la lista (de a 25 por menú) y ver su imagen."""
    def __init__(self, comp: dict, builds: list):
        super().__init__(timeout=900)
        self.comp = comp
        self.by_id = {b["id"]: b for b in builds}
        for n in range(0, min(len(builds), 100), 25):
            chunk = builds[n:n + 25]
            sel = discord.ui.Select(placeholder=f"Ver una build ({n + 1}-{n + len(chunk)})",
                                    options=[discord.SelectOption(label=b["name"][:100], value=b["id"], description=", ".join(b["positions"][:4])[:100]) for b in chunk])
            sel.callback = self.picked
            self.add_item(sel)

    async def picked(self, interaction: discord.Interaction):
        bid = interaction.data["values"][0]
        meta = self.by_id.get(bid)
        if meta is None:
            return await interaction.response.send_message("No encontré esa build.", ephemeral=True)
        await interaction.response.defer(ephemeral=True, thinking=True)
        await cta_send_build(interaction, self.comp, meta)


compo_ver_builds.autocomplete("nombre")(cta_name_autocomplete)
compo_ver_builds.autocomplete("build")(cta_build_autocomplete)


async def cta_publish(guild: discord.Guild, comp: dict, minutes: int, title_override: Optional[str], creator_id: int, *, scheduled: bool = False,
                      kind: str = "cta", channel=None, lock_p34: bool = False, dps_last: bool = False):
    """Publica la CTA en el canal fijo de CTA, o en `channel` si se pasa (el /content va donde se mandó el comando). Devuelve (run_id, error_text)."""
    channel_id = channel.id if channel is not None else bs.get("content") if kind == "content" else bs.get("cta")
    channel = channel or guild.get_channel(channel_id)
    if channel is None:
        try:
            channel = await bot.fetch_channel(channel_id)
        except Exception:
            return None, "❌ No encuentro el canal de CTA."
    now = datetime.now(timezone.utc)
    close_at = now + timedelta(minutes=minutes)
    existing = [r["title"] for r in db_fetchall("SELECT title FROM cta_runs WHERE guild_id=? AND title IS NOT NULL AND status<>'error'", (guild.id,))]
    base = " ".join(title_override.split())[:80] if title_override and title_override.strip() else cu.base_title(close_at)
    if kind == "content" and base.startswith("CTA "):            # /content: «Contenido dd/mm HH UTC»
        base = "Contenido " + base[4:]
    title = cu.unique_title(base, existing)
    snapshot = cta_snapshot_from_comp(comp)
    snapshot["lock_p34"], snapshot["dps_last"] = bool(lock_p34), bool(dps_last)
    snapshot["reserve_msgs"] = CTA_PANEL_MESSAGES if kind == "cta" else 0
    snapshot["core_p12"] = kind == "cta"                        # Party 1 y 2 solo para Core hasta «!liberar1y2»
    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        cur = conn.execute("INSERT INTO cta_runs(guild_id,composition_id,composition_name,snapshot_json,channel_id,created_by,created_at,closes_at,status,track,title,kind) VALUES (?,?,?,?,?,?,?,?, 'open', 1, ?, ?)",
                           (guild.id, comp["id"], comp["name"], json.dumps(snapshot, ensure_ascii=False), channel.id, creator_id, now.isoformat(), close_at.isoformat(), title,
                            "content" if kind == "content" else "cta"))
        run_id = cur.lastrowid
        conn.commit()
    run = cta_run_get(run_id)
    message = head = None
    try:
        groups = cta_panel_groups(run)
        pings = discord.AllowedMentions(everyone=True) if scheduled else CTA_NO_PINGS
        if snapshot["reserve_msgs"] >= 2:          # /cta: 1.er mensaje solo lista; botones e hilo en el 2.º (debajo de toda la lista)
            head = await channel.send(content="@everyone @here" if scheduled else None, embeds=groups[0], allowed_mentions=pings)
            db_execute("UPDATE cta_runs SET panel_head_id=? WHERE id=?", (head.id, run_id))
            rest = groups[1] if len(groups) > 1 else []
            message = await channel.send(content=None if rest else CTA_EMPTY_MSG, embeds=rest, view=CTAPanelView(run_id=run_id),
                                         allowed_mentions=CTA_NO_PINGS)
        else:
            message = await channel.send(content="@everyone @here" if scheduled else None, embeds=groups[0], view=CTAPanelView(run_id=run_id),
                                         allowed_mentions=pings)
        db_execute("UPDATE cta_runs SET message_id=? WHERE id=?", (message.id, run_id))
        thread = await message.create_thread(name=title[:100], auto_archive_duration=1440)
        db_execute("UPDATE cta_runs SET thread_id=? WHERE id=?", (thread.id, run_id))
        await thread.send(cta_instructions_text(cta_run_get(run_id), len(snapshot["slots"])), allowed_mentions=CTA_NO_PINGS)
        await cta_refresh_board(run_id)
        await cta_refresh_panel(bot, run_id)
        if snapshot.get("legacy_first"):
            task = asyncio.create_task(cta_legacy_refresh_later(run_id, CTA_LEGACY_MINUTES * 60 + 2))
            cta_legacy_tasks.add(task); task.add_done_callback(cta_legacy_tasks.discard)
        cta_audit(guild.id, creator_id, "cta_created", run_id, f"composition={comp['name']}; title={title}; closes={close_at.isoformat()}; minutes={minutes}; scheduled={scheduled}")
    except Exception as exc:
        print(f"Error publicando CTA #{run_id}: {exc}")
        db_execute("UPDATE cta_runs SET status='error' WHERE id=?", (run_id,))
        if message is not None or head is not None:
            try:
                await (head or message).edit(content="❌ No pude terminar de crear esta CTA.", embeds=[], view=None)
                if head is not None and message is not None:
                    await message.delete()
            except Exception:
                pass
        return None, ("❌ No pude crear la CTA. Revisá que el bot tenga los permisos «Crear hilos públicos», "
                      "«Enviar mensajes en hilos» y «Enviar mensajes» en el canal de CTA.")
    return run_id, None


def cta_pick_composition(guild_id: int, nombre: str, user_id: int):
    comp = cta_get_composition(guild_id, nombre)
    if not comp and nombre.casefold() == "brawl":
        cta_ensure_brawl(guild_id, user_id)
        comp = cta_get_composition(guild_id, nombre)
    if not comp:
        return None, f"No existe la composición **{nombre}**. Elegila de la lista que aparece al escribir el nombre."
    if not comp["slots"]:
        return None, "Esta composición no tiene posiciones. Agregalas con `/compo editar`."
    if len(comp["slots"]) > CTA_MAX_SLOTS:
        return None, f"Una CTA no puede tener más de {CTA_MAX_SLOTS} posiciones."
    return comp, None


async def cta_run_scheduled():
    """Publica las CTA programadas que vencieron; las que se perdieron porque el bot estaba caído se descartan."""
    go, dropped = await asyncio.to_thread(cu.take_due, DB_PATH)
    for d in dropped:
        guild = bot.get_guild(int(d["guild_id"]))
        print(f"CTA programada #{d['id']} descartada: el bot no estaba disponible a la hora de publicarla.")
        if guild:
            await send_log(guild, f"⚠️ La CTA programada **{d['composition_name']}** de <@{d['created_by']}> se descartó: el bot no estaba disponible a su hora.")
    for d in go:
        guild = bot.get_guild(int(d["guild_id"]))
        if guild is None:
            continue
        comp, err = cta_pick_composition(guild.id, d["composition_name"], int(d["created_by"]))
        if comp is None:
            await send_log(guild, f"⚠️ No pude publicar la CTA programada de <@{d['created_by']}>: {err}")
            continue
        run_id, err = await cta_publish(guild, comp, int(d["minutes"]), d["title"], int(d["created_by"]), scheduled=True,
                                        lock_p34=bool(d.get("lock_p34")), dps_last=bool(d.get("dps_last")))
        if err:
            await send_log(guild, f"⚠️ CTA programada de <@{d['created_by']}>: {err}")


@app_commands.command(name="cta", description="Publicar una CTA usando una composición guardada")
@app_commands.describe(nombre="Nombre de la composición",
                       tiempo=f"Duración de las inscripciones: HH:MM o minutos (mínimo {CTA_MIN_MINUTES}, por defecto {CTA_DEFAULT_MINUTES} minutos)",
                       titulo="Título (opcional). Por defecto: fecha y hora UTC redondeada del cierre, ej. CTA 31/10 22 UTC",
                       programar="Hora UTC HH:MM para publicarla más tarde con @everyone y @here (opcional)",
                       cerrar_p34="true = la Party 3 y 4 se abren recién cuando la Party 1 y 2 están completas",
                       dps_al_final="true = en la Party 3 y 4 los DPS se habilitan cuando el resto de roles de esas parties está completo")
async def cta_command(interaction: discord.Interaction, nombre: str, tiempo: Optional[str] = None,
                      titulo: Optional[str] = None, programar: Optional[str] = None,
                      cerrar_p34: bool = False, dps_al_final: bool = False):
    if not interaction.guild or not isinstance(interaction.user, discord.Member):
        return await interaction.response.send_message("Este comando solo funciona dentro del servidor.", ephemeral=True)
    if not is_cta_manager(interaction.user):
        return await interaction.response.send_message("No tenés permisos para iniciar una CTA (solo Staff, Caller y Council).", ephemeral=True)
    try:
        minutes = cta_parse_duration(tiempo)
    except ValueError as exc:
        return await interaction.response.send_message(f"❌ {exc}", ephemeral=True)
    if titulo and len(" ".join(titulo.split())) > 80:
        return await interaction.response.send_message("❌ El título puede tener hasta 80 caracteres.", ephemeral=True)
    comp, err = cta_pick_composition(interaction.guild_id, nombre, interaction.user.id)
    if comp is None:
        return await interaction.response.send_message(err, ephemeral=True)
    if programar and programar.strip():
        try:
            at = cu.parse_hhmm_utc(programar)
        except ValueError as exc:
            return await interaction.response.send_message(f"❌ {exc}", ephemeral=True)
        sid = await asyncio.to_thread(cu.schedule, DB_PATH, guild_id=interaction.guild_id, composition_name=comp["name"], minutes=minutes,
                                      title=" ".join(titulo.split()) if titulo and titulo.strip() else None, publish_at=at, created_by=interaction.user.id,
                                      lock_p34=cerrar_p34, dps_last=dps_al_final)
        cta_audit(interaction.guild_id, interaction.user.id, "cta_scheduled", None, f"id={sid}; composition={comp['name']}; at={at.isoformat()}")
        return await interaction.response.send_message(
            f"⏰ CTA **{comp['name']}** programada para <t:{int(at.timestamp())}:f> (<t:{int(at.timestamp())}:R>) en <#{bs.get("cta")}>, con @everyone y @here. "
            "Si el bot está apagado a esa hora, se descarta.", ephemeral=True)
    await interaction.response.defer(ephemeral=True)
    run_id, err = await cta_publish(interaction.guild, comp, minutes, titulo, interaction.user.id,
                                    lock_p34=cerrar_p34, dps_last=dps_al_final)
    if err:
        return await interaction.followup.send(err, ephemeral=True)
    run = cta_run_get(run_id)
    await interaction.followup.send(f"✅ **{cta_run_title(run)}** publicada en <#{bs.get("cta")}>.", ephemeral=True)


cta_command.autocomplete("nombre")(cta_name_autocomplete)


def is_content_manager(member) -> bool:
    """Quién puede usar /content: el rol Content Creator, Council y administradores."""
    return isinstance(member, discord.Member) and (
        is_council_or_admin(member) or any(r.id == CONTENT_CREATOR_ROLE_ID for r in member.roles))


@app_commands.command(name="content", description="Publicar un contenido en este canal (composición de content, split-ava, sin Bomb ni combatlog)")
@app_commands.describe(nombre="Nombre de la composición",
                       tiempo=f"Duración de las inscripciones: HH:MM o minutos (mínimo {CTA_MIN_MINUTES}, por defecto {CTA_DEFAULT_MINUTES} minutos)")
async def content_command(interaction: discord.Interaction, nombre: str, tiempo: Optional[str] = None):
    if not interaction.guild or not isinstance(interaction.user, discord.Member):
        return await interaction.response.send_message("Este comando solo funciona dentro del servidor.", ephemeral=True)
    if not is_content_manager(interaction.user):
        return await interaction.response.send_message("No tenés permisos para publicar un content (solo Content Creator y Council).", ephemeral=True)
    try:
        minutes = cta_parse_duration(tiempo)
    except ValueError as exc:
        return await interaction.response.send_message(f"❌ {exc}", ephemeral=True)
    comp, err = cta_pick_composition(interaction.guild_id, nombre, interaction.user.id)
    if comp is None:
        return await interaction.response.send_message(err, ephemeral=True)
    if not comp.get("content"):
        return await interaction.response.send_message(f"**{comp['name']}** no es una composición de content (se marca al crearla con `/compo crear content:True`).", ephemeral=True)
    if not isinstance(interaction.channel, discord.TextChannel):
        return await interaction.response.send_message("Usá `/content` en un canal de texto (no en un hilo).", ephemeral=True)
    await interaction.response.defer(ephemeral=True)
    run_id, err = await cta_publish(interaction.guild, comp, minutes, None, interaction.user.id, kind="content", channel=interaction.channel)
    if err:
        return await interaction.followup.send(err, ephemeral=True)
    cta_audit(interaction.guild_id, interaction.user.id, "content_created", run_id, f"composition={comp['name']}")
    await interaction.followup.send(f"✅ **{cta_run_title(cta_run_get(run_id))}** publicada en {interaction.channel.mention}.", ephemeral=True)


async def content_name_autocomplete(interaction: discord.Interaction, current: str):
    rows = db_fetchall("SELECT name FROM cta_compositions WHERE guild_id=? AND content=1 AND name LIKE ? COLLATE NOCASE ORDER BY name COLLATE NOCASE LIMIT 25",
                       (interaction.guild_id, f"%{current.strip()}%"))
    return [app_commands.Choice(name=r["name"][:100], value=r["name"]) for r in rows]


content_command.autocomplete("nombre")(content_name_autocomplete)


cta_admin_group = app_commands.Group(name="cta-admin", description="Consultar y administrar las CTA (activas, programadas, cerrar, asignar, liberar)", guild_only=True)


@cta_admin_group.command(name="combatlog", description="(Staff/Council) Crear un panel de combatlog nuevo, sin CTA")
@app_commands.describe(titulo="Nombre del contenido (ej. ZvZ 22/11)")
async def combatlog_command(interaction: discord.Interaction, titulo: str):
    """Panel de combatlog suelto: registra un run mínimo (kind/status 'combatlog') para reutilizar botones, subida y auditoría."""
    if not interaction.guild or not is_staff_or_council(interaction.user):
        return await interaction.response.send_message("❌ Solo Staff o Council.", ephemeral=True)
    titulo = titulo.strip()[:80]
    if not titulo:
        return await interaction.response.send_message("❌ Indicá un título.", ephemeral=True)
    await interaction.response.defer(ephemeral=True, thinking=True)
    now = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(DB_PATH, timeout=30) as conn:     # status 'combatlog': no entra en las consultas de CTA abiertas/cerradas
        cur = conn.execute("INSERT INTO cta_runs(guild_id,composition_name,snapshot_json,channel_id,created_by,created_at,closes_at,status,closed_at,title,kind) "
                           "VALUES (?,?,'{}',?,?,?,?,'combatlog',?,?,'combatlog')",
                           (interaction.guild.id, "Combatlog", bs.get("combatlog") or COMBATLOG_CHANNEL_ID, interaction.user.id, now, now, now, titulo))
        run_id = cur.lastrowid
        conn.commit()
    link = await cta_create_combatlog_panel(cta_run_get(run_id))
    if not link:
        db_execute("UPDATE cta_runs SET status='error' WHERE id=?", (run_id,))
        return await interaction.followup.send("❌ No pude crear el panel (revisá los canales de combatlog en /config).", ephemeral=True)
    await interaction.followup.send(f"✅ Panel de combatlog **{discord.utils.escape_markdown(titulo)}** creado: {link}", ephemeral=True)


@cta_admin_group.command(name="activas", description="Consultar las CTA activas")
async def cta_activas(interaction: discord.Interaction):
    rows = db_fetchall("SELECT id, composition_name, closes_at, channel_id, thread_id FROM cta_runs WHERE guild_id=? AND status='open' ORDER BY closes_at", (interaction.guild_id,))
    if not rows:
        return await interaction.response.send_message("No hay CTA activas.", ephemeral=True)
    lines = []
    for r in rows:
        closes = _cta_parse_dt(r["closes_at"])
        where = f"<#{r['thread_id']}>" if r["thread_id"] else f"<#{r['channel_id']}>"
        lines.append(f"• CTA **#{r['id']} — {r['composition_name']}** · cierra <t:{int(closes.timestamp())}:R> · {where}")
    await interaction.response.send_message("\n".join(lines), ephemeral=True)


def _sched_line(r: dict) -> str:
    at = int(datetime.fromisoformat(r["publish_at"]).timestamp())
    title = f" · «{r['title']}»" if r.get("title") else ""
    return f"**#{r['id']}** · {r['composition_name']}{title} · <t:{at}:f> (<t:{at}:R>) · {r['minutes']} min · por <@{r['created_by']}>"


@cta_admin_group.command(name="programadas", description="Lista las CTA programadas que todavía no se publicaron")
async def cta_programadas(interaction: discord.Interaction):
    if not is_cta_manager(interaction.user):
        return await interaction.response.send_message("No tenés permisos para ver las CTA programadas (solo Staff, Caller y Council).", ephemeral=True)
    rows = await asyncio.to_thread(cu.pending_list, DB_PATH, interaction.guild_id)
    if not rows:
        return await interaction.response.send_message("No hay CTA programadas.", ephemeral=True)
    text = "⏰ **CTA programadas** (se cancelan con `/cta-admin cancelar-programada`)\n" + "\n".join(_sched_line(r) for r in rows)
    await interaction.response.send_message(text[:1990], ephemeral=True, allowed_mentions=discord.AllowedMentions.none())


async def cta_scheduled_autocomplete(interaction: discord.Interaction, current: str):
    rows = await asyncio.to_thread(cu.pending_list, DB_PATH, interaction.guild_id)
    out = []
    for r in rows:
        at = datetime.fromisoformat(r["publish_at"]).astimezone(timezone.utc).strftime("%d/%m %H:%M UTC")
        label = f"#{r['id']} · {r['composition_name']} · {at}"[:100]
        if not current or current.strip().lstrip("#") in str(r["id"]) or current.casefold() in label.casefold():
            out.append(app_commands.Choice(name=label, value=int(r["id"])))
    return out[:25]


@cta_admin_group.command(name="cancelar-programada", description="Cancela una CTA programada antes de que se publique")
@app_commands.describe(programada="La CTA programada a cancelar (elegila de la lista o escribí su número)")
@app_commands.autocomplete(programada=cta_scheduled_autocomplete)
async def cta_cancelar_programada(interaction: discord.Interaction, programada: int):
    if not is_cta_manager(interaction.user):
        return await interaction.response.send_message("No tenés permisos para cancelar CTA programadas (solo Staff, Caller y Council).", ephemeral=True)
    rows = {int(r["id"]): r for r in await asyncio.to_thread(cu.pending_list, DB_PATH, interaction.guild_id)}
    row = rows.get(int(programada))
    if row is None or not await asyncio.to_thread(cu.cancel_scheduled, DB_PATH, int(programada), interaction.guild_id):
        return await interaction.response.send_message("❌ No encontré una CTA programada pendiente con ese número (quizás ya se publicó o ya se canceló). Mirá `/cta-admin programadas`.", ephemeral=True)
    cta_audit(interaction.guild_id, interaction.user.id, "cta_scheduled_cancelled", None, f"id={programada} comp={row['composition_name']} at={row['publish_at']} by={row['created_by']}")
    await interaction.response.send_message(f"🗑️ Cancelé la CTA programada **#{programada}**:\n{_sched_line(row)}", ephemeral=True,
                                            allowed_mentions=discord.AllowedMentions.none())
    try:
        guild = interaction.guild
        await send_log(guild, f"🗑️ {interaction.user.mention} canceló la CTA programada **{row['composition_name']}** (#{programada}) que estaba para <t:{int(datetime.fromisoformat(row['publish_at']).timestamp())}:f>.")
    except Exception:
        pass


@cta_admin_group.command(name="cerrar", description="Cerrar la inscripción de una CTA antes de tiempo")
@app_commands.describe(cta_id="Número de la CTA (figura en el panel y en /cta-admin activas)")
async def cta_cerrar(interaction: discord.Interaction, cta_id: int):
    if not is_cta_manager(interaction.user):
        return await interaction.response.send_message("No tenés permisos para cerrar CTA.", ephemeral=True)
    run = cta_run_get(cta_id)
    if not run or int(run["guild_id"]) != interaction.guild_id or run["status"] != "open":
        return await interaction.response.send_message("No encontré una CTA abierta con ese número.", ephemeral=True)
    await interaction.response.send_message(f"CTA **#{cta_id}** cerrada. La composición final queda publicada en el hilo.", ephemeral=True)
    await cta_close_run(cta_id, reason=f"closed_by:{interaction.user.id}")


@cta_admin_group.command(name="asignar", description="Asignar a un jugador a una posición de una CTA")
@app_commands.describe(cta_id="Número de la CTA", miembro="Jugador", numero="Número de posición (el mismo que se usa en el hilo)", excepcion="Asignar aunque no cumpla los roles pedidos", motivo="Motivo (obligatorio si usás excepción)")
async def cta_asignar(interaction: discord.Interaction, cta_id: int, miembro: discord.Member, numero: app_commands.Range[int, 1, CTA_MAX_SLOTS], excepcion: bool = False, motivo: Optional[str] = None):
    if not is_cta_manager(interaction.user):
        return await interaction.response.send_message("No tenés permisos para asignar posiciones.", ephemeral=True)
    run = cta_run_get(cta_id)
    if not run or int(run["guild_id"]) != interaction.guild_id or run["status"] != "open":
        return await interaction.response.send_message("La CTA no existe o ya está cerrada.", ephemeral=True)
    snapshot = json.loads(run["snapshot_json"])
    slot = cta_slot_by_number(snapshot["slots"], numero)
    if not slot:
        return await interaction.response.send_message(f"La posición {numero} no existe. Esta CTA tiene posiciones del 1 al {len(snapshot['slots'])}.", ephemeral=True)
    error = cta_access_error(miembro, slot, interaction.guild, cta_id)
    if error and not excepcion:
        return await interaction.response.send_message(error + " Si querés asignarlo igual, marcá `excepcion` e indicá el motivo.", ephemeral=True)
    if excepcion and not (motivo and motivo.strip()):
        return await interaction.response.send_message("Para usar una excepción tenés que indicar el motivo.", ephemeral=True)
    key = cta_slot_key(slot)
    try:
        with db_immediate() as conn:
            if conn.execute("SELECT 1 FROM cta_signups WHERE cta_id=? AND slot_key=?", (cta_id, key)).fetchone():
                return await interaction.response.send_message(f"La posición {numero} ya está ocupada. Liberala primero con `/cta-admin liberar`.", ephemeral=True)
            if conn.execute("SELECT 1 FROM cta_signups WHERE cta_id=? AND user_id=?", (cta_id, miembro.id)).fetchone():
                return await interaction.response.send_message(f"{miembro.mention} ya está anotado en esta CTA. Liberalo primero con `/cta-admin liberar`.", ephemeral=True, allowed_mentions=CTA_NO_PINGS)
            conn.execute("INSERT INTO cta_signups(cta_id,slot_key,user_id,assigned_by,override_reason,signed_at) VALUES (?,?,?,?,?,?)", (cta_id, key, miembro.id, interaction.user.id, motivo.strip() if excepcion and motivo else None, cta_now_iso()))
    except sqlite3.IntegrityError:
        return await interaction.response.send_message("La posición se ocupó justo ahora. Probá de nuevo.", ephemeral=True)
    cta_audit(interaction.guild_id, interaction.user.id, "manual_assign_override" if excepcion else "manual_assign", cta_id, f"member={miembro.id}; slot={key}; reason={motivo or ''}")
    cta_request_board_refresh(cta_id)
    await interaction.response.send_message(f"✅ {miembro.mention} quedó asignado a la posición {numero} ({slot['role_name']}, Party {slot['party_no']}).", ephemeral=True, allowed_mentions=CTA_NO_PINGS)


@cta_admin_group.command(name="liberar", description="Liberar la posición de un jugador en una CTA")
@app_commands.describe(cta_id="Número de la CTA", miembro="Jugador")
async def cta_liberar(interaction: discord.Interaction, cta_id: int, miembro: discord.Member):
    if not is_cta_manager(interaction.user):
        return await interaction.response.send_message("No tenés permisos para liberar posiciones.", ephemeral=True)
    run = cta_run_get(cta_id)
    if not run or int(run["guild_id"]) != interaction.guild_id or run["status"] != "open":
        return await interaction.response.send_message("La CTA no existe o ya está cerrada.", ephemeral=True)
    rows = db_fetchall("SELECT slot_key FROM cta_signups WHERE cta_id=? AND user_id=?", (cta_id, miembro.id))
    if not rows:
        return await interaction.response.send_message("Ese jugador no está anotado en esta CTA.", ephemeral=True)
    db_execute("DELETE FROM cta_signups WHERE cta_id=? AND user_id=?", (cta_id, miembro.id))
    cta_audit(interaction.guild_id, interaction.user.id, "admin_release", cta_id, f"member={miembro.id}; slot={rows[0]['slot_key']}")
    cta_request_board_refresh(cta_id)
    await interaction.response.send_message(f"Liberé la posición de {miembro.mention}.", ephemeral=True, allowed_mentions=CTA_NO_PINGS)


@cta_admin_group.command(name="historial", description="Ver las últimas CTA cerradas")
async def cta_historial(interaction: discord.Interaction):
    rows = db_fetchall("SELECT id, composition_name, created_at, closed_at, status FROM cta_runs WHERE guild_id=? AND status IN ('closed','error') ORDER BY id DESC LIMIT 10", (interaction.guild_id,))
    if not rows:
        return await interaction.response.send_message("Todavía no hay CTA cerradas.", ephemeral=True)
    lines = []
    for r in rows:
        created = _cta_parse_dt(r["created_at"])
        state = "cerrada" if r["status"] == "closed" else "con error"
        lines.append(f"• **#{r['id']} {r['composition_name']}** · iniciada <t:{int(created.timestamp())}:R> · {state}")
    await interaction.response.send_message("**Últimas CTA**\n" + "\n".join(lines), ephemeral=True)


@tasks.loop(seconds=15)
async def cta_housekeeping():
    """Cierra automáticamente las CTA cuyo tiempo terminó (también las que vencieron con el bot apagado)."""
    try:
        await cta_run_scheduled()
    except Exception as exc:
        print(f"Error publicando CTA programadas: {exc!r}")
    rows = db_fetchall("SELECT id, closes_at FROM cta_runs WHERE status='open'")
    now = datetime.now(timezone.utc)
    for row in rows:
        try:
            if _cta_parse_dt(row["closes_at"]) <= now:
                await cta_close_run(int(row["id"]), reason="timeout")
        except Exception as exc:
            print(f"Error en housekeeping CTA #{row['id']}: {exc}")


@cta_housekeeping.before_loop
async def before_cta_housekeeping():
    await bot.wait_until_ready()


async def on_member_update(before: discord.Member, after: discord.Member):
    # Si pierde un rol exigido por una posición ya ocupada, avisar al organizador; no expulsarlo automáticamente.
    if before.roles == after.roles or not after.guild:
        return
    rows = db_fetchall("SELECT s.cta_id, s.slot_key, r.created_by, r.channel_id, r.thread_id, r.snapshot_json FROM cta_signups s JOIN cta_runs r ON r.id=s.cta_id WHERE s.user_id=? AND r.guild_id=? AND r.status='open'", (after.id, after.guild.id))
    for row in rows:
        try:
            snapshot = json.loads(row["snapshot_json"])
            slot = next((x for x in snapshot["slots"] if cta_slot_key(x) == row["slot_key"]), None)
            if not slot or not cta_access_error(after, slot, after.guild, int(row["cta_id"])):
                continue
            target = after.guild.get_channel(int(row["thread_id"])) if row["thread_id"] else None
            if target is None:
                target = after.guild.get_channel(int(row["channel_id"]))
            if target:
                await target.send(f"<@{row['created_by']}> ⚠️ {after.mention} ya no cumple los roles que pide la posición **{cta_number_of_slot_key(snapshot['slots'], row['slot_key'])} ({slot['role_name']}, Party {slot['party_no']})** de la CTA #{row['cta_id']}. Su plaza no se modificó.", allowed_mentions=discord.AllowedMentions(users=True, roles=False, everyone=False))
        except Exception as exc:
            print(f"Error verificando cambio de roles para CTA #{row['cta_id']}: {exc}")


def chunk_lines(lines: list, limit: int = 1900) -> list:
    chunks, current, size = [], [], 0
    for line in lines:
        if current and size + len(line) + 1 > limit:
            chunks.append("\n".join(current))
            current, size = [], 0
        current.append(line)
        size += len(line) + 1
    if current:
        chunks.append("\n".join(current))
    return chunks


# ============================================================
# Arranque
# ============================================================
def setup(bot_, *, db_path: str, guild_id: int, guild_obj, db_execute_, db_fetchall_, db_ensure_column_, send_log_):
    """Conecta la CTA al bot: guarda lo que comparte con bot.py y registra comandos y eventos."""
    global bot, DB_PATH, GUILD_ID, GUILD_OBJ, db_execute, db_fetchall, db_ensure_column, send_log, compoweb
    bot, DB_PATH, GUILD_ID, GUILD_OBJ = bot_, db_path, guild_id, guild_obj
    db_execute, db_fetchall, db_ensure_column, send_log = db_execute_, db_fetchall_, db_ensure_column_, send_log_
    cta_db_init()

    try:
        from armas_roles import make_reglas_group
        combat_role_ids = {name.lower(): rid for rid, name in cu.PLAYED_ROLES.items()}      # tank, healer, supp, dps, clump maker, shaper, galatinas, bloodletter, pierce, battle mount, bomb
        combat_role_ids["ddps"] = cu.DPS_ROLE_ID
        compo_group.add_command(make_reglas_group(DB_PATH, is_council_or_admin, combat_role_ids, GUILD_ID))
    except Exception:
        import traceback as _tb
        print("No se pudo cargar /compo reglas (armas_roles.py):\n" + _tb.format_exc())
    bot.tree.add_command(compo_group, guild=GUILD_OBJ)

    if compoweb is not None:
        try:
            compoweb.init_schema(DB_PATH)
        except Exception:
            import traceback as _tb
            compoweb = None
            print("No se pudo cargar la importación desde AlbionZvZ (compoweb.py):\n" + _tb.format_exc())

    bot.tree.add_command(cta_command, guild=GUILD_OBJ)
    bot.tree.add_command(content_command, guild=GUILD_OBJ)
    bot.tree.add_command(cta_admin_group, guild=GUILD_OBJ)
    bot.event(on_member_update)
