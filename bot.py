# ================== BOT ==================
import discord
from discord.ext import commands, tasks
from discord import app_commands
import os
import time
import re
import traceback
import io
import aiohttp
import guildfilter
from datetime import datetime, timezone, timedelta
from dataclasses import dataclass, field
from typing import List, Optional
from dotenv import load_dotenv
import asyncio
import random
import sqlite3
import botsettings as bs
import permisos
import foco_db as _foco_db
import json
from decimal import Decimal
from economy import setup_economy
from bets import setup_bets
from guildshop import setup_guildshop
from games import setup_games
from rankings import setup_rankings
try:
    from utcclock import setup_utcclock
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_utcclock(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar utcclock.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from splits import setup_splits
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_splits(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar splits.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from registration import setup_registration, RegistrationRequired
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    class RegistrationRequired(Exception):
        pass
    async def setup_registration(*_a, _imp_err=_imp_err, **_k):
        raise RuntimeError('No se pudo importar registration.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from deposits import setup_deposits
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_deposits(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar deposits.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from embo_tickets import setup_embo_tickets
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_embo_tickets(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar embo_tickets.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from casino import setup_casino
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_casino(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar casino.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from duels import setup_duels
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_duels(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar duels.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from raffles import setup_raffles
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_raffles(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar raffles.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from encargos import setup_encargos
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_encargos(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar encargos.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from wujupon import setup_wujupon
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_wujupon(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar wujupon.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from wujupon_efectos import setup_efectos
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_efectos(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar wujupon_efectos.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from coaching import setup_coaching
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_coaching(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar coaching.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from sorteos import setup_sorteos
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_sorteos(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar sorteos.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from configpanel import setup_config
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_config(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar configpanel.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from warnings_sys import setup_warnings
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_warnings(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar warnings_sys.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from miembros import setup_miembros
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_miembros(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar miembros.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from guildcheck import setup_guildcheck
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_guildcheck(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar guildcheck.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from reactionroles import setup_reactionroles
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_reactionroles(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar reactionroles.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from invitados import setup_invitados
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_invitados(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar invitados.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from alters import setup_alters
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_alters(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar alters.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from blacklist import setup_blacklist
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_blacklist(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar blacklist.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from exmiembros import setup_exmiembros
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_exmiembros(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar exmiembros.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from mainrole import setup_mainrole
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_mainrole(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar mainrole.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from bombs import setup_bombs
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_bombs(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar bombs.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from rolesmgmt import setup_rolesmgmt
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_rolesmgmt(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar rolesmgmt.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from ctavoice import setup_ctavoice
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_ctavoice(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar ctavoice.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from killboards import setup_killboards
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_killboards(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar killboards.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from roulette import setup_roulette
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_roulette(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar roulette.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from chestaudit import setup_chestaudit
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_chestaudit(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar chestaudit.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from partycheck import setup_partycheck
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_partycheck(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar partycheck.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from rentas import setup_rentas
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_rentas(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar rentas.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from nodesync import setup_nodesync
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_nodesync(*_a, _imp_err=_imp_err, **_k):
        raise RuntimeError('No se pudo importar nodesync.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from ausencias import setup_ausencias
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_ausencias(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar ausencias.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from expulsar import setup_expulsar
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_expulsar(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar expulsar.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from cores import setup_cores
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_cores(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar cores.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from diagnostico import setup_diagnostico
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_diagnostico(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar diagnostico.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from panels import setup_panels
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_panels(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar panels.py (¿falta subirlo al repo?):\n' + _imp_err)

# ================== TOKEN (env o /root/discordbot/.env) ==================
TOKEN = os.getenv("DISCORD_TOKEN")
if not TOKEN:
    env_path = "token.env"
    if os.path.exists(env_path):
        load_dotenv(dotenv_path=env_path)
        TOKEN = os.getenv("DISCORD_TOKEN")

if not TOKEN:
    raise RuntimeError("Falta DISCORD_TOKEN en variables de entorno o en /root/discordbot/.env")

# ================== BASE DE DATOS PERSISTENTE ==================
# Por defecto queda junto a bot.py. Se puede cambiar con BOT_DB_PATH.
DB_PATH = os.getenv("BOT_DB_PATH", os.path.join(os.path.dirname(os.path.abspath(__file__)), "bot_data.sqlite3"))


def db_execute(query: str, params: tuple = ()):
    """Ejecuta una escritura SQLite en una conexión corta y segura."""
    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute(query, params)
        conn.commit()


def db_fetchall(query: str, params: tuple = ()):
    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        conn.row_factory = sqlite3.Row
        return conn.execute(query, params).fetchall()


def db_ensure_column(conn: sqlite3.Connection, table: str, column: str, ddl: str):
    """Agrega una columna solo si falta (migración segura, conserva los datos)."""
    cols = {row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if cols and column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def init_database():
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS giveaways (
                message_id INTEGER PRIMARY KEY,
                prize TEXT NOT NULL,
                end_at TEXT NOT NULL,
                channel_id INTEGER NOT NULL,
                creator_id INTEGER NOT NULL,
                guild_id INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS giveaway_entrants (
                message_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                PRIMARY KEY (message_id, user_id),
                FOREIGN KEY (message_id) REFERENCES giveaways(message_id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS giveaway_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message_id INTEGER NOT NULL,
                guild_id INTEGER,
                channel_id INTEGER,
                prize TEXT NOT NULL,
                winners_requested INTEGER NOT NULL,
                entrants_count INTEGER NOT NULL,
                valid_count INTEGER NOT NULL,
                winners_json TEXT NOT NULL,
                outcome TEXT NOT NULL,
                finished_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS timers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                material TEXT NOT NULL,
                tier TEXT NOT NULL,
                map_name TEXT NOT NULL,
                end_at TEXT NOT NULL,
                created_by_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                warned_30 INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS timer_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                category TEXT NOT NULL,
                material TEXT NOT NULL,
                tier TEXT,
                mapa TEXT NOT NULL,
                spawn_at TEXT NOT NULL,
                created_by INTEGER NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS timer_panels (
                guild_id INTEGER NOT NULL,
                category TEXT NOT NULL,
                channel_id INTEGER NOT NULL,
                message_id INTEGER NOT NULL,
                PRIMARY KEY (guild_id, category)
            );
            CREATE TABLE IF NOT EXISTS venta_panels (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                name_key TEXT NOT NULL,
                total INTEGER NOT NULL,
                channel_id INTEGER NOT NULL,
                message_id INTEGER,
                created_by INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE (guild_id, name_key)
            );
            CREATE TABLE IF NOT EXISTS venta_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                panel_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                amount INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (panel_id) REFERENCES venta_panels(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS ticket_images (
                user_id INTEGER PRIMARY KEY,
                url TEXT NOT NULL,
                filename TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS recruit_rejections (
                user_id INTEGER PRIMARY KEY,
                rejected_at REAL NOT NULL,
                rejected_by INTEGER
            );
            CREATE TABLE IF NOT EXISTS split_log_ids (
                panel_message_id INTEGER PRIMARY KEY,
                log_message_id INTEGER NOT NULL
            );
        """)
        # Migraciones aditivas: nunca borran ni recrean datos existentes.
        db_ensure_column(conn, "giveaways", "winners_count", "INTEGER NOT NULL DEFAULT 1")
        db_ensure_column(conn, "timer_entries", "fixed", "INTEGER NOT NULL DEFAULT 0")
        db_ensure_column(conn, "venta_panels", "stock_added", "INTEGER NOT NULL DEFAULT 0")
        conn.commit()


init_database()
bs.configure(DB_PATH)

# ================== CONFIG ==================
GUILD_ID = 1257878770841288724
NODES_SOURCE_GUILD_ID = 1086080340587712584      # servidor del otro bot (solo se LEE ese canal; no se escucha nada más de ese servidor)
NODES_SOURCE_CHANNEL_ID = 1546326872097427516    # canal donde el otro bot mantiene su panel de timers
NODES_SOURCE_BOT_ID = 1546325145503928431
NODES_SOURCE_OWNER_ID = 542775576461705218       # los timers copiados quedan a nombre de la persona dueña de ese bot
PREFIX_COMMANDS_ON = {"bal", "coinflip", "1v1", "dados", "agregarlista", "agregarlistamitad", "eliminarlista", "votacion", "killboard", "ts"}          # comandos con «!» que siguen funcionando (el resto está apagado)
EVENT_GUILD_IDS = {GUILD_ID}          # servidores cuyos eventos se atienden (el resto se ignora)
RENT_GUILD_ID = 1571721151023947906           # servidor de rentas de Albion (rentas.py): solo slash, botones y formularios
RENT_COUNCIL_ROLE_ID = 1571728246586740877    # rol Council del servidor de rentas
CATEGORY_ID = 1257902293609742346
LOG_CHANNEL_ID = 1462207061902496037
bs.register("log", "Logs generales del bot", LOG_CHANNEL_ID, "Registro general de acciones del bot (staff, reclutamiento, etc.)")

# Roles de la guild: salen de permisos.py (un solo lugar para todo el bot)
from permisos import (RECRUITER_ROLE_ID, CONTENT_CREATOR_ROLE_ID, LOG_UPLOADER_ROLE_ID, MIEMBRO_ROLE_ID,
                      PUBLIC_ROLE_ID, STAFF_ROLE_ID, CALLER_ROLE_ID, COUNCIL_ROLE_ID, OBSERVACION_ROLE_ID)
TANK_ROLE_ID = 1260755129754189854
HEALER_ROLE_ID = 1260755151296266331
SUPP_ROLE_ID = 1260755342472646656
DPS_ROLE_ID = 1260755289062248458
BATTLE_MOUNT_ROLE_ID = 1469369363739181087

COOLDOWN_SECONDS = 60
RECRUIT_COOLDOWN_SECONDS = 20 * 60   # entre aperturas de postulación (botón ⚡ Abrir Postulación)

# ✅ Timers
TIMERS_ROLE_ID = 1462515835326169159
TIMERS_ROLE_NAME_FALLBACK = "timers"

TIMER_ALERT_CHANNEL_ID = 1462184630835740732
TIMER_ALERT_MINUTES_BEFORE = 60

TIMERS_ALERT_ROLE_ID = 1258562816512884808   # rol al que se avisa de los timers (hoy es el mismo rol de Discord que Content Creator)

TIMERS_BOARD_CHANNEL_ID = 1462516135361777875
TIMERS_BOARD_TITLE = "⏱ Timers Activos"
timers_board_message_id: Optional[int] = None

MATERIALS_NORMAL = {"fibra", "cuero", "mineral", "madera"}
MATERIALS_SPECIAL = {"vortex", "core"}
MATERIALS_NO_TIER = {"dragon"}   # materiales que se publican sin tier

# Iconos centralizados por material (se usan en el anuncio de /timeradd)
MATERIAL_ICONS = {
    "fibra": "🌿",
    "cuero": "🐄",
    "mineral": "🪨",
    "madera": "🪵",
    "vortex": "🌀",
    "core": "💎",
    "dragon": "🐉",
}
DEFAULT_MATERIAL_ICON = "📦"

TIERS_NORMAL = {"4.4", "5.4", "6.4", "7.4", "8.4"}
TIERS_SPECIAL = {"common", "rare", "epic", "legendary"}

TIER_LABELS_SPECIAL = {
    "common": "Common (Verde)",
    "rare": "Rare (Azul)",
    "epic": "Epic (Violeta)",
    "legendary": "Legendary (Amarillo)",
}

ALBIONBB_REGION = os.getenv("ALBIONBB_REGION", "eu")

ALBIONBB_BASE_URL = f"https://api.albionbb.com/{ALBIONBB_REGION}"
# Plantel de la guild en Albion (API oficial del juego). El ID es el mismo que aparece en la URL de AlbionBB.
ALBION_GUILD_NAME = os.getenv("ALBION_GUILD_NAME", "Smogg")
ALBION_GUILD_ID = os.getenv("ALBION_GUILD_ID", "FkCFeONGTeqETPtZhJEubg")
# Guilds hermanas que se tratan igual que la principal: "Nombre:ID,Nombre2:ID2". Su gente recibe un rol con el nombre de la guild.
ALBION_EXTRA_GUILDS = [tuple(x.split(":", 1)) for x in os.getenv("ALBION_EXTRA_GUILDS", "Smogged:PrAIGLB7QDiq2aARE6brwQ").split(",") if ":" in x]
ALBIONBB_BATTLE_URL = f"{ALBIONBB_BASE_URL}/battles"
ALBIONBB_KILLS_URL = f"{ALBIONBB_BASE_URL}/battles/kills"
# ================== FOCO DONOR TICKETS (NUEVO) ==================
FOCO_CATEGORY_ID = 1468340293571973273        
FOCO_NOTIFY_USER_ID = 350688193903067140       # a quien se etiqueta cuando se abre un ticket de Foco Donor (en vez del Staff)
FOCO_LOG_CHANNEL_ID = 1468345144502915313
bs.register("foco_log", "Log de Foco Donor", FOCO_LOG_CHANNEL_ID, "Donaciones de foco aprobadas (/canal log-foco)")

FOCO_TOPIC_PREFIX = "FOCO_DONOR"
FOCO_PANEL_DESC = (
    "Presioná el botón para donar foco a la guild.\n\n"
    "🎰 **Por cada donación aprobada recibís una tirada del Wujupón.**"
)

ticket_images = {}         
active_applications = {}
cooldowns = {}
recruit_cooldowns = {}   # user_id -> última vez que abrió el formulario de postulación

# NUEVO: foco tickets
active_foco_tickets = {}   # user_id -> channel_id (ayuda rápida, pero además validamos por topic)

def _clamp_command_texts(tree, guild=None) -> int:
    """Discord rechaza TODA la sincronización si un comando o parámetro tiene una descripción de más de 100 caracteres.
    Antes de sincronizar se recortan, así un texto largo no deja al bot sin comandos nuevos. Devuelve cuántos recortó.
    Nunca lanza errores: si algo falla acá, el sync sigue igual."""
    fixed = 0

    def walk(cmd):
        nonlocal fixed
        name = getattr(cmd, "qualified_name", None) or getattr(cmd, "name", "?")
        try:
            d = str(getattr(cmd, "description", "") or "")             # puede ser un locale_str: str() devuelve el texto
            if len(d) > 100:
                cmd.description = d[:99] + "…"
                fixed += 1
                print(f"⚠️ Descripción demasiado larga recortada en /{name}")
            for p in (getattr(cmd, "_params", None) or {}).values():
                pd = str(getattr(p, "description", "") or "")
                if len(pd) > 100:
                    p.description = pd[:99] + "…"
                    fixed += 1
                    print(f"⚠️ Descripción de parámetro recortada en /{name} ({getattr(p, 'name', '?')})")
        except Exception as exc:
            print(f"⚠️ No pude revisar las descripciones de /{name}: {exc!r}")
        for sub in getattr(cmd, "commands", None) or []:
            walk(sub)

    try:
        for c in tree.get_commands(guild=guild):
            walk(c)
    except Exception as exc:
        print(f"⚠️ No pude revisar las descripciones de los comandos: {exc!r}")
    return fixed


intents = discord.Intents.default()
intents.members = True
intents.message_content = True
intents.guilds = True

GUILD_OBJ = discord.Object(id=GUILD_ID)

STARTUP_INFO: dict = {}


def _git_version() -> str:
    """Último commit que está corriendo (si la carpeta es un repo de git); si no, la fecha de bot.py."""
    import subprocess
    here = os.path.dirname(os.path.abspath(__file__))
    try:
        out = subprocess.run(["git", "log", "-1", "--format=%h|%s|%cd", "--date=format:%d/%m %H:%M"], cwd=here, capture_output=True, text=True, timeout=5)
        if out.returncode == 0 and out.stdout.strip():
            h, subject, when = (out.stdout.strip().split("|", 2) + ["", ""])[:3]
            return f"`{h}` — {subject[:120]} ({when})"
    except Exception:
        pass
    try:
        return "sin git · bot.py modificado " + datetime.fromtimestamp(os.path.getmtime(os.path.abspath(__file__)), timezone.utc).strftime("%d/%m %H:%M UTC")
    except Exception:
        return "desconocida"


async def _report_startup_errors(bot):
    """Cuando el bot está listo, le manda un DM al dueño de la app: versión, resultado de la sincronización de comandos y errores de arranque."""
    try:
        await bot.wait_until_ready()
        owner = (await bot.application_info()).owner
        sync = STARTUP_INFO.get("sync", "sin dato")
        lines = [f"🟢 **Bot iniciado** · <t:{int(datetime.now(timezone.utc).timestamp())}:f>",
                 f"📦 Versión: {_git_version()}",
                 f"🔁 Comandos: {sync}"]
        rent = STARTUP_INFO.get("rent_sync", "sin dato")
        if bot.get_guild(RENT_GUILD_ID) is None:
            rent += " · ⚠️ el bot no está en el servidor de rentas (al entrar sincroniza solo)"
        lines.append(f"🏰 Comandos /renta: {rent}")
        if STARTUP_INFO.get("clamped"):
            lines.append(f"✂️ Descripciones recortadas por ser muy largas: {STARTUP_INFO['clamped']} (revisá el log)")
        if STARTUP_ERRORS:
            lines.append("⚠️ **Errores al arrancar el bot:**\n" + "\n".join(f"**{n}**\n```{e[-900:]}```" for n, e in STARTUP_ERRORS))
        else:
            lines.append("✅ Todos los módulos cargaron bien.")
        txt = "\n".join(lines)
        for i in range(0, len(txt), 1900):
            await owner.send(txt[i:i + 1900])
    except Exception as e:
        print("No pude enviar el reporte de arranque:", e)



STARTUP_ERRORS = []


async def _safe_setup(name, fn, *args):
    """Corre un setup_*; si falla, NO frena a los demás: guarda el error en startup_errors.log y en STARTUP_ERRORS."""
    import traceback as _tb
    try:
        await fn(*args)
        print(f"✅ setup {name} OK")
    except Exception:
        err = _tb.format_exc()
        STARTUP_ERRORS.append((name, err))
        print(f"❌ setup {name} FALLÓ:\n{err}")
        try:
            with open("startup_errors.log", "a", encoding="utf-8") as _f:
                _f.write(f"[{datetime.now(timezone.utc).isoformat()}] setup {name}\n{err}\n")
        except Exception:
            pass



async def _setup_registration(bot, db_path, guild_id):
    """Registro Discord ↔ Albion. Se exige que el personaje esté en la guild configurada (ALBION_GUILD_NAME)."""
    await setup_registration(bot, db_path, guild_id, required_guild=os.getenv("REGISTRO_GUILD", ALBION_GUILD_NAME),
                              albion_guild_id=("" if os.getenv("REGISTRO_GUILD") else ALBION_GUILD_ID),
                              member_role_id=MIEMBRO_ROLE_ID, public_role_id=PUBLIC_ROLE_ID,
                              extra_guilds=([] if os.getenv("REGISTRO_GUILD") else ALBION_EXTRA_GUILDS))


class MyBot(commands.Bot):
    async def _setup_nodesync(self):
        """Copia los timers de nodos/vortex del panel de otro bot (en otro servidor) al panel de este servidor."""
        await setup_nodesync(
            self, DB_PATH, source_channel_id=NODES_SOURCE_CHANNEL_ID, source_bot_id=NODES_SOURCE_BOT_ID, owner_id=NODES_SOURCE_OWNER_ID,
            target_guild_id=GUILD_ID, find_entries=timer_find_entries, add_entry=timer_add_entry, category_of=timer_category,
            refresh=timer_panel_refresh)

    def dispatch(self, event_name, /, *args, **kwargs):
        # Solo se atienden los eventos del servidor propio: si el bot está invitado a otro, nada de eso toca la lógica de acá
        # (incluye los comandos con prefijo, que viven en on_message).
        if not guildfilter.event_allowed(args, EVENT_GUILD_IDS):
            return
        return super().dispatch(event_name, *args, **kwargs)

    async def setup_hook(self):
        self.http_session = aiohttp.ClientSession()
        # Wuju Coins: se carga ANTES del sync para que sus comandos slash se registren
        try:
            await _safe_setup("economy", setup_economy, self, DB_PATH, GUILD_ID, MIEMBRO_ROLE_ID, STAFF_ROLE_ID)
            await _safe_setup("bets", setup_bets, self, DB_PATH, GUILD_ID)
            await _safe_setup("guildshop", setup_guildshop, self, DB_PATH, GUILD_ID)
            await _safe_setup("games", setup_games, self, DB_PATH, GUILD_ID)
            await _safe_setup("rankings", setup_rankings, self, DB_PATH, GUILD_ID)
            await _safe_setup("deposits", setup_deposits, self, DB_PATH, GUILD_ID)
            await _safe_setup("embo_tickets", setup_embo_tickets, self, DB_PATH, GUILD_ID)
            await _safe_setup("casino", setup_casino, self, DB_PATH, GUILD_ID)
            await _safe_setup("duels", setup_duels, self, DB_PATH, GUILD_ID)
            await _safe_setup("raffles", setup_raffles, self, DB_PATH, GUILD_ID)
            await _safe_setup("roulette", setup_roulette, self, DB_PATH, GUILD_ID)
            await _safe_setup("encargos", setup_encargos, self, DB_PATH, GUILD_ID)
            await _safe_setup("coaching", setup_coaching, self, DB_PATH, GUILD_ID)
            await _safe_setup("wujupon", setup_wujupon, self, DB_PATH, GUILD_ID)
            await _safe_setup("wujupon_efectos", setup_efectos, self, DB_PATH, GUILD_ID)
            await _safe_setup("invitados", setup_invitados, self, DB_PATH, GUILD_ID)
            await _safe_setup("alters", setup_alters, self, DB_PATH, GUILD_ID)
            await _safe_setup("blacklist", setup_blacklist, self, DB_PATH, GUILD_ID)
            await _safe_setup("exmiembros", setup_exmiembros, self, DB_PATH, GUILD_ID)
            await _safe_setup("mainrole", setup_mainrole, self, DB_PATH, GUILD_ID)
            await _safe_setup("bombs", setup_bombs, self, DB_PATH, GUILD_ID)
            await _safe_setup("rolesmgmt", setup_rolesmgmt, self, DB_PATH, GUILD_ID)
            await _safe_setup("miembros", setup_miembros, self, DB_PATH, GUILD_ID)
            await _safe_setup("reactionroles", setup_reactionroles, self, DB_PATH, GUILD_ID)
            await _safe_setup("warnings", setup_warnings, self, DB_PATH, GUILD_ID)
            await _safe_setup("ausencias", setup_ausencias, self, DB_PATH, GUILD_ID)
            await _safe_setup("ctavoice", setup_ctavoice, self, DB_PATH, GUILD_ID)
            await _safe_setup("killboards", setup_killboards, self, DB_PATH, GUILD_ID)
            _kb_cog = self.get_cog("KillboardCog")
            if _kb_cog is not None:                       # para comparar el arma del killboard con la de la posición
                _kb_cog.expected_weapons = cta_expected_weapons
                _kb_cog.weapon_name = lambda w: _armas.weapon_names(DB_PATH, GUILD_ID).get(w)
            await _safe_setup("chestaudit", setup_chestaudit, self, DB_PATH, GUILD_ID)
            await _safe_setup("partycheck", setup_partycheck, self, DB_PATH, GUILD_ID)
            await _safe_setup("sorteos", setup_sorteos, self, DB_PATH, GUILD_ID, STAFF_ROLE_ID)
            await _safe_setup("config", setup_config, self, DB_PATH, GUILD_ID)
            await _safe_setup("panels", setup_panels, self, GUILD_ID)
            await _safe_setup("splits", setup_splits, self, DB_PATH, GUILD_ID)
            await _safe_setup("utcclock", setup_utcclock, self, DB_PATH, GUILD_ID)
            await _safe_setup("registration", _setup_registration, self, DB_PATH, GUILD_ID)
            await _safe_setup("guildcheck", setup_guildcheck, self, DB_PATH, GUILD_ID)
            await _safe_setup("diagnostico", setup_diagnostico, self, DB_PATH, GUILD_ID)
            await _safe_setup("expulsar", setup_expulsar, self, GUILD_ID)
            await _safe_setup("cores", setup_cores, self, DB_PATH, GUILD_ID)
            await _safe_setup("nodesync", self._setup_nodesync)
            await _safe_setup("rentas", setup_rentas, self, DB_PATH, RENT_GUILD_ID, RENT_COUNCIL_ROLE_ID)
            self.loop.create_task(_report_startup_errors(self))
            print("✅ Wuju Coins y apuestas cargados")
        except Exception as e:
            print("❌ Error cargando Wuju Coins:", e)
        try:
            STARTUP_INFO["clamped"] = _clamp_command_texts(self.tree, GUILD_OBJ)
            synced = await self.tree.sync(guild=GUILD_OBJ)
            STARTUP_INFO["sync"] = f"✅ {len(synced)} sincronizados"
            print(f"✅ Slash commands sincronizados (guild) [setup_hook]: {len(synced)} comandos")
        except Exception as e:
            STARTUP_INFO["sync"] = f"❌ falló la sincronización: {str(e)[:500]}"
            print("❌ Error sync slash commands [setup_hook]:", e)
        try:
            rent_synced = await self.tree.sync(guild=discord.Object(id=RENT_GUILD_ID))
            STARTUP_INFO["rent_sync"] = f"✅ {len(rent_synced)} sincronizado(s)"
            print(f"✅ Slash commands sincronizados (servidor de rentas): {len(rent_synced)} comandos")
        except Exception as e:
            STARTUP_INFO["rent_sync"] = f"❌ falló la sincronización: {str(e)[:500]}"
            print("❌ Error sync slash commands (servidor de rentas):", e)

    async def close(self):
        if hasattr(self, "http_session"):
            await self.http_session.close()
        await super().close()
        
bot = MyBot(command_prefix="!", intents=intents)

# ================== TIMERS DATA ==================
@dataclass
class TimerItem:
    material: str
    tier: str
    map_name: str
    end_at: datetime
    created_by_id: int
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    warned_30: bool = False
    db_id: Optional[int] = None

timers: List[TimerItem] = []

def save_timer(t: TimerItem):
    values = (t.material, t.tier, t.map_name, t.end_at.astimezone(timezone.utc).isoformat(),
              t.created_by_id, t.created_at.astimezone(timezone.utc).isoformat(), int(t.warned_30))
    if t.db_id is None:
        with sqlite3.connect(DB_PATH, timeout=30) as conn:
            cur = conn.execute(
                "INSERT INTO timers(material, tier, map_name, end_at, created_by_id, created_at, warned_30) VALUES (?, ?, ?, ?, ?, ?, ?)",
                values,
            )
            t.db_id = cur.lastrowid
            conn.commit()
    else:
        db_execute(
            "UPDATE timers SET material=?, tier=?, map_name=?, end_at=?, created_by_id=?, created_at=?, warned_30=? WHERE id=?",
            values + (t.db_id,),
        )


def delete_timer(t: TimerItem):
    if t.db_id is not None:
        db_execute("DELETE FROM timers WHERE id = ?", (t.db_id,))


def save_ticket_image(user_id: int, url: str, filename: str):
    db_execute(
        "INSERT INTO ticket_images(user_id, url, filename) VALUES (?, ?, ?) "
        "ON CONFLICT(user_id) DO UPDATE SET url=excluded.url, filename=excluded.filename",
        (user_id, url, filename),
    )
    ticket_images[user_id] = {"url": url, "filename": filename}


def delete_ticket_image(user_id: int):
    ticket_images.pop(user_id, None)
    db_execute("DELETE FROM ticket_images WHERE user_id = ?", (user_id,))


RECRUIT_REJECT_COOLDOWN_HOURS = float(os.getenv("RECRUIT_REJECT_COOLDOWN_HOURS", "1") or 1)


def save_recruit_rejection(user_id: int, rejected_by: Optional[int]):
    db_execute("INSERT OR REPLACE INTO recruit_rejections(user_id, rejected_at, rejected_by) VALUES (?, ?, ?)",
               (user_id, time.time(), rejected_by))


def recruit_reject_cooldown_left(user_id: int) -> float:
    """Segundos que le faltan para volver a postularse tras un rechazo (0 si puede)."""
    rows = db_fetchall("SELECT rejected_at FROM recruit_rejections WHERE user_id = ?", (user_id,))
    if not rows:
        return 0.0
    return max(0.0, rows[0]["rejected_at"] + RECRUIT_REJECT_COOLDOWN_HOURS * 3600 - time.time())


def save_split_log_mapping(panel_message_id: int, log_message_id: int):
    split_log_ids[panel_message_id] = log_message_id
    db_execute(
        "INSERT INTO split_log_ids(panel_message_id, log_message_id) VALUES (?, ?) "
        "ON CONFLICT(panel_message_id) DO UPDATE SET log_message_id=excluded.log_message_id",
        (panel_message_id, log_message_id),
    )


def restore_persistent_state(guild: discord.Guild):
    """Restaura sorteos, participantes, timers y referencias locales desde SQLite."""
    timers.clear()
    for row in db_fetchall("SELECT * FROM timers ORDER BY end_at"):
        try:
            end_at = datetime.fromisoformat(row["end_at"])
            created_at = datetime.fromisoformat(row["created_at"])
            if end_at.tzinfo is None:
                end_at = end_at.replace(tzinfo=timezone.utc)
            if created_at.tzinfo is None:
                created_at = created_at.replace(tzinfo=timezone.utc)
            timers.append(TimerItem(
                material=row["material"], tier=row["tier"], map_name=row["map_name"],
                end_at=end_at.astimezone(timezone.utc), created_by_id=int(row["created_by_id"]),
                created_at=created_at.astimezone(timezone.utc), warned_30=bool(row["warned_30"]),
                db_id=int(row["id"]),
            ))
        except Exception as exc:
            print(f"⚠️ No pude restaurar un timer guardado: {exc}")

    ticket_images.clear()
    for row in db_fetchall("SELECT user_id, url, filename FROM ticket_images"):
        ticket_images[int(row["user_id"])] = {"url": row["url"], "filename": row["filename"]}

    split_log_ids.clear()
    for row in db_fetchall("SELECT panel_message_id, log_message_id FROM split_log_ids"):
        split_log_ids[int(row["panel_message_id"])] = int(row["log_message_id"])

    # Los canales con tickets abiertos ya existen en Discord: reconstruir los índices en memoria.
    active_applications.clear()
    active_foco_tickets.clear()
    for channel in guild.text_channels:
        topic = channel.topic or ""
        if topic.startswith(f"{RECRUIT_TOPIC_PREFIX}|"):
            uid = parse_recruit_topic(topic).get("uid")
            if uid:
                active_applications[int(uid)] = channel.id
        elif topic.startswith(f"{FOCO_TOPIC_PREFIX}|"):
            uid = parse_foco_topic(topic).get("uid")
            if uid:
                active_foco_tickets[int(uid)] = channel.id


# Reglas de permisos: viven en permisos.py; acá solo se exponen con los nombres que usa el resto de bot.py.
is_staff_member = permisos.is_staff
is_council_or_admin = permisos.is_council_or_admin
is_staff_or_council = permisos.is_staff_or_council
can_upload_logs = permisos.can_upload_logs
is_cta_manager = permisos.is_cta_manager


# ---------- UTILIDADES ----------
async def send_log(guild: discord.Guild, message: str):
    channel = guild.get_channel(bs.get("log"))
    if channel is None:
        try:
            channel = await guild.fetch_channel(bs.get("log"))
        except Exception:
            return
    try:
        await channel.send(message)
    except Exception:
        pass

async def create_transcript(channel: discord.TextChannel):
    messages = []
    async for msg in channel.history(limit=200, oldest_first=True):
        content = msg.content if msg.content else ""
        messages.append(f"[{msg.author}] {content}")
    return "\n".join(messages)

def staff_only():
    async def predicate(ctx: commands.Context):
        if ctx.guild is None:
            return False
        staff_role = ctx.guild.get_role(STAFF_ROLE_ID)
        if staff_role is None:
            await ctx.reply("❌ No encontré el rol de Staff. Avisale a un administrador.")
            return False
        if staff_role not in ctx.author.roles:
            await ctx.reply("❌ Solo los miembros con el rol **Staff** pueden usar este comando.")
            return False
        return True
    return commands.check(predicate)

def _get_timers_role(guild: discord.Guild) -> Optional[discord.Role]:
    if TIMERS_ROLE_ID and TIMERS_ROLE_ID != 0:
        return guild.get_role(TIMERS_ROLE_ID)
    return discord.utils.get(guild.roles, name=TIMERS_ROLE_NAME_FALLBACK)

def parse_duration_hhmm(s: str) -> Optional[tuple[int, int]]:
    if ":" not in s:
        return None
    parts = s.split(":")
    if len(parts) != 2:
        return None
    try:
        h = int(parts[0])
        m = int(parts[1])
    except ValueError:
        return None
    if h < 0 or m < 0 or m > 59:
        return None
    return h, m

def fmt_utc(dt: datetime) -> str:
    now = datetime.now(timezone.utc)
    if dt.date() != now.date():
        return dt.strftime("%H:%M UTC (%d/%m)")
    return dt.strftime("%H:%M UTC")

def time_left_str(end_at: datetime) -> str:
    now = datetime.now(timezone.utc)
    delta = end_at - now
    total_seconds = int(delta.total_seconds())
    if total_seconds <= 0:
        return "0m"
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    if hours > 0:
        return f"{hours}h {minutes}m"
    return f"{minutes}m"

def is_timers_member(member: discord.Member) -> bool:
    """Pueden cargar y borrar timers los miembros REGISTRADOS (rol Miembro + registro de Albion). El rol «timers» ya no hace falta."""
    import registration_db as _rdb
    if not any(r.id == MIEMBRO_ROLE_ID for r in member.roles):
        return False
    try:
        if not _rdb.registration_required(DB_PATH):
            return True
        return _rdb.is_registered(DB_PATH, member.id)
    except Exception:
        return False

# ✅ helper anti-40060
async def respond_ephemeral(interaction: discord.Interaction, content: str):
    try:
        if interaction.response.is_done():
            return await interaction.followup.send(content, ephemeral=True)
        return await interaction.response.send_message(content, ephemeral=True)
    except Exception:
        try:
            return await interaction.followup.send(content, ephemeral=True)
        except Exception:
            return

def safe_channel_name(user_name: str, user_id: int) -> str:
    base = f"postulacion-{user_name}-{user_id}".lower()
    base = re.sub(r"[^a-z0-9\-]", "-", base)
    base = re.sub(r"-{2,}", "-", base).strip("-")
    return base[:90]

def _format_timer_line(t: TimerItem) -> str:
    # Mostrar tier lindo si es special
    tier_txt = TIER_LABELS_SPECIAL.get(t.tier, f"T{t.tier}")
    return f"• 🧱 **{t.material.title()}** | ⭐ **{tier_txt}** | 🗺️ **{t.map_name}** → 🕒 **{fmt_utc(t.end_at)}** (en {time_left_str(t.end_at)})"

async def ensure_timers_board_message(guild: discord.Guild):
    global timers_board_message_id

    ch = guild.get_channel(TIMERS_BOARD_CHANNEL_ID)
    if ch is None:
        try:
            ch = await guild.fetch_channel(TIMERS_BOARD_CHANNEL_ID)
        except Exception:
            return
    if not isinstance(ch, discord.TextChannel):
        return

    # 1) Buscar en pins un mensaje del bot con el título esperado
    try:
        pins = await ch.pins()
        for m in pins:
            if m.author.id == bot.user.id and m.embeds:
                emb = m.embeds[0]
                if emb.title == TIMERS_BOARD_TITLE:
                    timers_board_message_id = m.id
                    return
    except Exception:
        pass

    # 2) Si no existe, crear uno nuevo y pinearlo
    embed = discord.Embed(title=TIMERS_BOARD_TITLE, description="(cargando...)", color=discord.Color.blurple())
    try:
        m = await ch.send(embed=embed)
        try:
            await m.pin(reason="Timers board message")
        except Exception:
            pass
        timers_board_message_id = m.id
    except Exception:
        return

async def update_timers_board(guild: discord.Guild):
    global timers_board_message_id

    ch = guild.get_channel(TIMERS_BOARD_CHANNEL_ID)
    if ch is None:
        try:
            ch = await guild.fetch_channel(TIMERS_BOARD_CHANNEL_ID)
        except Exception:
            return
    if not isinstance(ch, discord.TextChannel):
        return

    if timers_board_message_id is None:
        await ensure_timers_board_message(guild)

    if timers_board_message_id is None:
        return

    # Ordenar por tiempo
    sorted_timers = sorted(timers, key=lambda x: x.end_at)

    if not sorted_timers:
        desc = "📭 No hay timers activos."
    else:
        lines = [_format_timer_line(t) for t in sorted_timers]
        desc = "\n".join(lines)
        if len(desc) > 3900:
            desc = desc[:3900] + "\n…"

    embed = discord.Embed(
        title=TIMERS_BOARD_TITLE,
        description=desc,
        color=discord.Color.blurple(),
        timestamp=datetime.now(timezone.utc)
    )

    try:
        msg = await ch.fetch_message(timers_board_message_id)
        await msg.edit(embed=embed)
    except Exception:
        # si se borró el mensaje, recrear
        timers_board_message_id = None
        await ensure_timers_board_message(guild)
        if timers_board_message_id:
            try:
                msg = await ch.fetch_message(timers_board_message_id)
                await msg.edit(embed=embed)
            except Exception:
                pass

RECRUIT_TOPIC_PREFIX = "RECRUIT"
def make_recruit_topic(user_id: int) -> str:
    return f"{RECRUIT_TOPIC_PREFIX}|uid={user_id}"
def parse_recruit_topic(topic: Optional[str]) -> dict:
    if not topic or not topic.startswith(f"{RECRUIT_TOPIC_PREFIX}|"):
        return {}
    data = {}
    for p in topic.split("|")[1:]:
        if "=" in p:
            k, v = p.split("=", 1)
            data[k.strip()] = v.strip()
    return data

async def download_as_file(url: str, filename: str) -> Optional[discord.File]:
    try:
        async with bot.http_session.get(url) as resp:
            if resp.status != 200:
                return None
            data = await resp.read()
        return discord.File(fp=io.BytesIO(data), filename=filename)
    except Exception:
        return None
NO_MENTIONS = discord.AllowedMentions.none()
# ================== FOCO DONOR HELPERS (NUEVO) ==================
def _sanitize_topic_value(s: str, max_len: int = 200) -> str:
    s = (s or "").strip()
    s = s.replace("|", "/").replace("\n", " ").replace("\r", " ")
    s = re.sub(r"\s{2,}", " ", s)
    if len(s) > max_len:
        s = s[:max_len - 1] + "…"
    return s

def make_foco_topic(user_id: int, foco: str, t6: str, spec70: str, quiero: str = "") -> str:
    # topic de Discord: máx. 1024 caracteres
    foco_v = _sanitize_topic_value(foco, 40)
    t6_v = _sanitize_topic_value(t6, 280)
    spec_v = _sanitize_topic_value(spec70, 280)
    quiero_v = _sanitize_topic_value(quiero, 200) or "-"
    return f"{FOCO_TOPIC_PREFIX}|uid={user_id}|foco={foco_v}|t6={t6_v}|spec={spec_v}|quiero={quiero_v}"

def parse_foco_topic(topic: Optional[str]) -> dict:
    data = {}
    if not topic:
        return data
    if not topic.startswith(f"{FOCO_TOPIC_PREFIX}|"):
        return data
    parts = topic.split("|")
    for p in parts[1:]:
        if "=" in p:
            k, v = p.split("=", 1)
            data[k.strip()] = v.strip()
    return data

def safe_foco_channel_name(display_name: str) -> str:
    # pedido: "Apodo - Foco Donor" (en canal, sin espacios -> guiones)
    base = f"{display_name}-foco-donor".lower()
    base = re.sub(r"[^a-z0-9\-]", "-", base)
    base = re.sub(r"-{2,}", "-", base).strip("-")
    return base[:90]

def find_open_foco_channel(guild: discord.Guild, user_id: int) -> Optional[discord.TextChannel]:
    # Busca por topic (sirve incluso si el bot reinicia)
    uid_str = str(user_id)
    for ch in guild.text_channels:
        if not ch.topic:
            continue
        if ch.topic.startswith(f"{FOCO_TOPIC_PREFIX}|uid={uid_str}|"):
            return ch
        # formato normal: FOCO_DONOR|uid=...|...
        if ch.topic.startswith(f"{FOCO_TOPIC_PREFIX}|"):
            info = parse_foco_topic(ch.topic)
            if info.get("uid") == uid_str:
                return ch
    return None

async def send_foco_log(guild: discord.Guild, message: str):
    target_id = bs.get("foco_log") or bs.get("log")
    channel = guild.get_channel(target_id)
    if channel is None:
        try:
            channel = await guild.fetch_channel(target_id)
        except Exception:
            return
    try:
        await channel.send(message)
    except Exception:
        pass

def get_foco_category(guild: discord.Guild) -> Optional[discord.CategoryChannel]:
    foco_cat_id = FOCO_CATEGORY_ID if FOCO_CATEGORY_ID and FOCO_CATEGORY_ID != 0 else CATEGORY_ID
    return discord.utils.get(guild.categories, id=foco_cat_id)


# ---------- TIMERS HOUSEKEEPING ----------
@tasks.loop(seconds=30)
async def timers_housekeeping():
    now = datetime.now(timezone.utc)

    expired = [t for t in timers if now >= t.end_at]
    for t in expired:
        try:
            timers.remove(t)
            delete_timer(t)
        except ValueError:
            pass

    if not TIMER_ALERT_CHANNEL_ID or TIMER_ALERT_CHANNEL_ID == 0:
        return

    guild = bot.get_guild(GUILD_ID)
    if not guild:
        return

    channel = guild.get_channel(TIMER_ALERT_CHANNEL_ID)
    if channel is None:
        try:
            channel = await guild.fetch_channel(TIMER_ALERT_CHANNEL_ID)
        except Exception:
            return

    if expired:
        await update_timers_board(guild)

    for t in timers:
        if t.warned_30:
            continue
        seconds_left = (t.end_at - now).total_seconds()
        if 0 < seconds_left <= (TIMER_ALERT_MINUTES_BEFORE * 60):
            t.warned_30 = True
            save_timer(t)
            
            tier_txt = TIER_LABELS_SPECIAL.get(t.tier, f"T{t.tier}")

            alert_role_mention = f"<@&{TIMERS_ALERT_ROLE_ID}>"
            msg = (
                f"{alert_role_mention}\n"
                f"**Las inteadas de daitza no se pagan solas, armen la party**\n"
                f"⏰ **Faltan {TIMER_ALERT_MINUTES_BEFORE} min**\n"
                f"🧱 **{t.material.title()}** | ⭐ **{tier_txt}**\n"
                f"🗺️ **{t.map_name}**\n"
                f"🕒 Sale a **{fmt_utc(t.end_at)}**"
            )

            try:
                await channel.send(msg)
            except Exception:
                pass

@timers_housekeeping.before_loop
async def before_timers_housekeeping():
    await bot.wait_until_ready()

# ================== TIMER POSTS (/timeradd) ==================
TIMER_POST_CHANNEL_ID = 1462184630835740732
TIMER_POST_DELETE_AFTER_MINUTES = 15
ARGENTINA_TZ = timezone(timedelta(hours=-3))   # UTC-3 fijo (Argentina no usa horario de verano)

# Lee el timestamp de "Falta" del propio mensaje (formato nuevo con ** y formato anterior sin **)
_TIMER_POST_TS_RE = re.compile(r"Falta:\**\s*<t:(\d+):R>")
_CLOCK_HHMM_RE = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*$")


def parse_clock_hhmm(s: str) -> Optional[tuple[int, int]]:
    """'16:10' / '6:05' -> (16, 10) / (6, 5). Hora de reloj válida (0-23 : 0-59) o None."""
    match = _CLOCK_HHMM_RE.match(s or "")
    if not match:
        return None
    h, m = int(match.group(1)), int(match.group(2))
    if h > 23 or m > 59:
        return None
    return h, m


def next_utc_occurrence(h: int, m: int, now: Optional[datetime] = None) -> datetime:
    """Próxima vez (UTC) que el reloj marque h:m. Si ya pasó hoy, es mañana (cruza medianoche sin problemas)."""
    now = now or datetime.now(timezone.utc)
    target = now.replace(hour=h, minute=m, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return target


# ---- Paneles de timers: 3 mensajes fijos (Nodos · Vortex y Cores · Dragones) que se editan solos ----
TIMER_CATEGORY_ORDER = ("nodos", "vortex", "dragones")
TIMER_CATEGORY_TITLES = {"nodos": "🌿 Nodos", "vortex": "🌀 Vortex y Cores", "dragones": "🐉 Dragones"}
TIMER_MATERIAL_NAMES = {"fibra": "Fibra", "cuero": "Cuero", "mineral": "Mineral", "madera": "Madera",
                        "vortex": "Vortex", "core": "Core", "dragon": "Dragón"}
TIMER_KEEP_MINUTES = 20          # un timer se borra del panel 20 minutos después de la hora en que salió
TIMER_KEEP_MINUTES_BY_CATEGORY = {"dragones": 60}   # los dragones quedan 1 hora en el panel


def timer_keep_minutes(category: str) -> int:
    return TIMER_KEEP_MINUTES_BY_CATEGORY.get(category, TIMER_KEEP_MINUTES)
TIMER_PANEL_MAX_LINES = 30
TIMER_MAPA_MAX = 60
_timer_panel_lock = asyncio.Lock()


def timer_category(material: str) -> str:
    if material in MATERIALS_NO_TIER:
        return "dragones"
    return "vortex" if material in MATERIALS_SPECIAL else "nodos"


def timer_entry_line(entry: dict) -> str:
    """'🌿 7.4 Fibra - Wetgrave Marsh - en 2 horas 18:12 UTC - @quien'.
    El «en 2 horas» (o «hace 2 horas») es el timestamp de Discord y se actualiza solo en pantalla;
    la hora fija va siempre al lado."""
    spawn = _timer_parse_dt(entry["spawn_at"])
    material = entry["material"]
    tier = entry.get("tier")
    tier_text = TIER_LABELS_SPECIAL.get(tier, tier) if tier else ""
    name = TIMER_MATERIAL_NAMES.get(material, str(material).title())
    label = " ".join(x for x in (tier_text, name) if x)
    icon = MATERIAL_ICONS.get(material, DEFAULT_MATERIAL_ICON)
    when = f"<t:{int(spawn.timestamp())}:R> {spawn.strftime('%H:%M')} UTC"
    who = f" - <@{entry['created_by']}>" if entry.get("created_by") else ""
    tid = f"`#{entry['id']}` " if entry.get("id") else ""       # ID para borrarlo con /deltimer id
    return f"{tid}{icon} {label} - {entry['mapa']} - {when}{who}"


def _timer_parse_dt(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def timer_build_embed(category: str, entries: list) -> discord.Embed:
    ordered = sorted(entries, key=lambda e: (e["spawn_at"], e["id"]))[-TIMER_PANEL_MAX_LINES:]
    lines = [timer_entry_line(e) for e in ordered]
    while len("\n".join(lines)) > 3900 and len(lines) > 1:
        lines.pop(0)                       # se descartan primero los más viejos
    embed = discord.Embed(title=TIMER_CATEGORY_TITLES[category],
                          description="\n".join(lines) if lines else "📭 No hay timers por ahora.",
                          color=discord.Color.blurple())
    embed.set_footer(text=f"Ordenado por hora de aparición · horario UTC · se borran {timer_keep_minutes(category)} min después de salir")
    return embed


def timer_add_entry(guild_id: int, material: str, tier: Optional[str], mapa: str, spawn_at: datetime, user_id: int,
                    fixed: bool = False) -> int:
    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        cur = conn.execute(
            "INSERT INTO timer_entries(guild_id,category,material,tier,mapa,spawn_at,created_by,created_at,fixed) VALUES (?,?,?,?,?,?,?,?,?)",
            (guild_id, timer_category(material), material, tier, mapa, spawn_at.astimezone(timezone.utc).isoformat(),
             user_id, datetime.now(timezone.utc).isoformat(), 1 if fixed else 0))
        conn.commit()
        return int(cur.lastrowid)


def timer_list_entries(guild_id: int, category: str) -> list:
    return [dict(r) for r in db_fetchall(
        "SELECT * FROM timer_entries WHERE guild_id=? AND category=? ORDER BY spawn_at, id", (guild_id, category))]


def timer_purge_expired(guild_id: int, now: Optional[datetime] = None) -> set:
    """Borra los timers que salieron hace más de su tiempo de permanencia (20 min; dragones 1 h). Devuelve las categorías afectadas."""
    now = now or datetime.now(timezone.utc)
    changed = set()
    for row in db_fetchall("SELECT DISTINCT category FROM timer_entries WHERE guild_id=?", (guild_id,)):
        category = row["category"]
        limit = (now - timedelta(minutes=timer_keep_minutes(category))).isoformat()
        if db_fetchall("SELECT 1 FROM timer_entries WHERE guild_id=? AND category=? AND spawn_at<? LIMIT 1", (guild_id, category, limit)):
            db_execute("DELETE FROM timer_entries WHERE guild_id=? AND category=? AND spawn_at<?", (guild_id, category, limit))
            changed.add(category)
    return changed


def timer_find_entries(guild_id: int, material: str, mapa: str, clock: tuple, tier: Optional[str] = None) -> list:
    """Timers que coinciden con material, mapa (sin distinguir mayúsculas), hora UTC (HH, MM) y, si se indica, tier."""
    wanted = (mapa or "").strip().casefold()
    found = []
    for e in db_fetchall("SELECT * FROM timer_entries WHERE guild_id=? AND material=? ORDER BY spawn_at, id", (guild_id, material)):
        e = dict(e)
        spawn = _timer_parse_dt(e["spawn_at"])
        if e["mapa"].strip().casefold() == wanted and (spawn.hour, spawn.minute) == clock and (tier is None or e.get("tier") == tier):
            found.append(e)
    return found


async def timer_panel_refresh(guild: discord.Guild, only: Optional[set] = None):
    """Actualiza (o crea, si no existen) los paneles de timers. Los mensajes se editan, nunca se duplican."""
    async with _timer_panel_lock:
        channel = guild.get_channel(TIMER_POST_CHANNEL_ID)
        if channel is None:
            try:
                channel = await guild.fetch_channel(TIMER_POST_CHANNEL_ID)
            except Exception:
                channel = None
        if channel is None or not hasattr(channel, "send"):
            raise RuntimeError("No encontré el canal de timers.")
        for category in TIMER_CATEGORY_ORDER:
            if only is not None and category not in only:
                continue
            embed = timer_build_embed(category, timer_list_entries(guild.id, category))
            row = db_fetchall("SELECT message_id FROM timer_panels WHERE guild_id=? AND category=?", (guild.id, category))
            if row:
                try:
                    await channel.get_partial_message(int(row[0]["message_id"])).edit(embed=embed, view=None)   # view=None: saca el botón de las versiones anteriores
                    continue
                except discord.NotFound:
                    pass                      # lo borraron: se vuelve a crear abajo
            sent = await channel.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())
            db_execute("INSERT INTO timer_panels(guild_id,category,channel_id,message_id) VALUES (?,?,?,?) "
                       "ON CONFLICT(guild_id,category) DO UPDATE SET channel_id=excluded.channel_id, message_id=excluded.message_id",
                       (guild.id, category, channel.id, sent.id))


class TimerDeleteView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="🗑️ Eliminar", style=discord.ButtonStyle.danger, custom_id="timer_post_delete")
    async def delete_post(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.guild is None or not isinstance(interaction.user, discord.Member):
            return await respond_ephemeral(interaction, "❌ Solo disponible en el servidor.")

        if not (is_timers_member(interaction.user) or is_staff_member(interaction.user)):
            return await respond_ephemeral(interaction, "❌ No tenés permiso para eliminar este timer.")

        try:
            await interaction.message.delete()
        except discord.NotFound:
            pass
        except Exception:
            return await respond_ephemeral(interaction, "❌ No pude eliminar el mensaje.")

        await respond_ephemeral(interaction, "🗑️ Timer eliminado.")


@tasks.loop(seconds=60)
async def timer_posts_cleanup():
    """Borra los posts de /timeradd 15 min después de la hora indicada.
    Lee la hora del propio mensaje, así funciona aunque el bot se reinicie."""
    guild = bot.get_guild(GUILD_ID)
    if not guild:
        return

    channel = guild.get_channel(TIMER_POST_CHANNEL_ID)
    if channel is None:
        try:
            channel = await guild.fetch_channel(TIMER_POST_CHANNEL_ID)
        except Exception:
            return
    if not isinstance(channel, discord.TextChannel):
        return

    # Paneles nuevos: se quitan los timers vencidos y se actualiza solo lo que cambió.
    try:
        changed = timer_purge_expired(guild.id)
        if changed:
            await timer_panel_refresh(guild, changed)
    except Exception as exc:
        print(f"timers: error en la limpieza de paneles: {exc}")

    # Mensajes sueltos del sistema anterior (uno por timer): se siguen borrando 15 min después de la hora.
    limit_unix = int(datetime.now(timezone.utc).timestamp()) - TIMER_POST_DELETE_AFTER_MINUTES * 60

    try:
        async for msg in channel.history(limit=100):
            if bot.user is None or msg.author.id != bot.user.id:
                continue
            match = _TIMER_POST_TS_RE.search(msg.content or "")
            if not match:
                continue
            if int(match.group(1)) <= limit_unix:
                try:
                    await msg.delete()
                except Exception:
                    pass
    except Exception:
        pass

@timer_posts_cleanup.before_loop
async def before_timer_posts_cleanup():
    await bot.wait_until_ready()


TIMER_LOG_CHANNEL_ID = 1574815266293022771     # log de timers agregados y de conflictos
TIMERADD_NODE_TIERS = ("8.4",)                 # /timeradd: los materiales solo se cargan en 8.4
TIMERADD_SPECIAL_TIERS = {"vortex": ("epic", "legendary"), "core": ("legendary",)}   # vortex violeta/dorado, core solo dorado
TIMER_DUP_TOLERANCE_MINUTES = 2                # mismo objetivo/tier/mapa a ±2 min = el mismo timer (duplicado)
TIMER_CONFIRM_TIMEOUT = 120
_TIMER_DURATION_RE = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*$")


def parse_duration_hhmm(s: str) -> Optional[timedelta]:
    """'1:15' -> 1h15m que faltan desde ahora. Minutos 0-59, horas 0-48, mayor a 0. Si no, None."""
    match = _TIMER_DURATION_RE.match(s or "")
    if not match:
        return None
    h, m = int(match.group(1)), int(match.group(2))
    if m > 59 or h > 48 or (h == 0 and m == 0):
        return None
    return timedelta(hours=h, minutes=m)


def timer_same_target(guild_id: int, material: str, mapa: str, tier: Optional[str]) -> list:
    """Timers activos del mismo objetivo, tier y mapa (sin distinguir mayúsculas)."""
    wanted = (mapa or "").strip().casefold()
    return [dict(e) for e in db_fetchall(
        "SELECT * FROM timer_entries WHERE guild_id=? AND material=? AND tier IS ? ORDER BY spawn_at, id",
        (guild_id, material, tier)) if e["mapa"].strip().casefold() == wanted]


def _timer_label(material: str, tier: Optional[str], mapa: str, spawn: datetime) -> str:
    tier_text = TIER_LABELS_SPECIAL.get(tier, tier) if tier else ""
    name = TIMER_MATERIAL_NAMES.get(material, str(material).title())
    return f"{' '.join(x for x in (tier_text, name) if x)} · {mapa} · {spawn.strftime('%H:%M')} UTC (<t:{int(spawn.timestamp())}:R>)"


async def timer_log(guild: discord.Guild, text: str):
    try:
        ch = guild.get_channel(TIMER_LOG_CHANNEL_ID) or await guild.fetch_channel(TIMER_LOG_CHANNEL_ID)
        await ch.send(text[:2000], allowed_mentions=discord.AllowedMentions.none())
    except Exception as exc:
        print(f"timers: no pude escribir el log: {exc}")


async def timer_gift_spin(user_id: int, entry_id: int, label: str) -> Optional[int]:
    """1 tirada de Wujupón por timer agregado. Devuelve el total nuevo o None si falló."""
    wcog = bot.get_cog("WujuponCog")
    if wcog is None:
        return None
    try:
        import wujupon_db as _wdb
        return await wcog.run(_wdb.gift_spins, actor_id=bot.user.id if bot.user else 0, user_id=user_id, count=1,
                              request_key=f"timeradd:{entry_id}", reason=f"Timer agregado: {label}"[:300])
    except Exception:
        traceback.print_exc()
        return None


async def timer_revoke_spin(entry: dict, by_user_id: int) -> Optional[int]:
    """Le saca la tirada al que cargó un timer que resultó mal (puede quedar en negativo). None si no había recibido tirada."""
    wcog = bot.get_cog("WujuponCog")
    if wcog is None or not entry.get("created_by"):
        return None
    try:
        import wujupon_db as _wdb
        return await wcog.run(_wdb.take_spins_debt, actor_id=bot.user.id if bot.user else 0, user_id=int(entry["created_by"]), count=1,
                              request_key=f"timeradd-revert:{entry['id']}", only_if_key=f"timeradd:{entry['id']}",
                              reason=f"Timer mal cargado (lo corrigió {by_user_id})"[:300])
    except Exception:
        traceback.print_exc()
        return None


async def timer_save_and_announce(interaction: discord.Interaction, mat: str, tr: Optional[str], mapa: str,
                                  target_utc: datetime, replaced: Optional[list] = None) -> str:
    """Guarda el timer (borrando antes los que reemplaza), actualiza el panel, da 1 tirada y deja log. Devuelve el texto para el usuario."""
    guild = interaction.guild
    if replaced:
        ids = tuple(e["id"] for e in replaced)
        db_execute(f"DELETE FROM timer_entries WHERE id IN ({','.join('?' * len(ids))})", ids)
    entry_id = timer_add_entry(guild.id, mat, tr, mapa, target_utc, interaction.user.id)
    label = _timer_label(mat, tr, mapa, target_utc)
    category = timer_category(mat)

    after = await timer_gift_spin(interaction.user.id, entry_id, label)
    spin_txt = f"🎰 +1 tirada de Wujupón (ahora tiene {after})." if after is not None else "⚠️ No pude dar la tirada de Wujupón."
    log = f"⏱ {interaction.user.mention} agregó un timer: **{label}**\n{spin_txt}"
    if replaced:
        olds = "\n".join(f"• {_timer_label(e['material'], e.get('tier'), e['mapa'], _timer_parse_dt(e['spawn_at']))} — <@{e['created_by']}>"
                         for e in replaced)
        log += f"\n♻️ Reemplazó (lo verificó de nuevo):\n{olds}"
        for e in replaced:
            left = await timer_revoke_spin(e, interaction.user.id)
            if left is not None:
                log += f"\n🎰 -1 tirada a <@{e['created_by']}> por el timer mal cargado (ahora tiene {left})."
    await timer_log(guild, log)

    try:
        await timer_panel_refresh(guild, {category})
    except discord.Forbidden:
        return "⚠️ Guardé el timer, pero no tengo permisos para escribir en el canal de timers."
    except Exception as exc:
        print(f"timers: no pude actualizar los paneles: {exc}")
        return "⚠️ Guardé el timer, pero no pude actualizar los paneles. Revisá el canal de timers."
    return f"✅ Timer `#{entry_id}` agregado al panel **{TIMER_CATEGORY_TITLES[category]}**: {label}\n{spin_txt}"


class TimerConflictView(discord.ui.View):
    """Otro miembro cargó el mismo objetivo/tier/mapa con otra hora: se le pide al segundo que lo verifique.
    Si confirma, se le cree a él y se reemplaza el timer anterior. Si es otro nodo del mismo mapa, se agregan los dos."""

    def __init__(self, guild_id: int, author_id: int, mat: str, tr: Optional[str], mapa: str, target_utc: datetime, conflicts: list):
        super().__init__(timeout=TIMER_CONFIRM_TIMEOUT)
        self.guild_id = guild_id
        self.author_id, self.mat, self.tr, self.mapa, self.target_utc = author_id, mat, tr, mapa, target_utc
        self.conflict_ids = {e["id"] for e in conflicts}
        self.done = False
        self.interaction: Optional[discord.Interaction] = None

    def _log_text(self, user: discord.abc.User, outcome: str) -> str:
        olds = ", ".join(f"<@{e['created_by']}> → {_timer_parse_dt(e['spawn_at']).strftime('%H:%M')} UTC"
                         for e in self._current_conflicts())
        return (f"⚠️ Conflicto de timer: {user.mention} cargó **{_timer_label(self.mat, self.tr, self.mapa, self.target_utc)}**"
                f" pero ya estaba: {olds or '(ya no está)'}\n{outcome}")

    def _current_conflicts(self) -> list:
        return [e for e in timer_same_target(self.guild_id, self.mat, self.mapa, self.tr) if e["id"] in self.conflict_ids]

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.author_id

    async def _finish(self, interaction: discord.Interaction, content: str):
        self.done = True
        self.stop()
        await interaction.response.edit_message(content=content, view=None)

    @discord.ui.button(label="✅ Lo verifiqué, mi timer es correcto", style=discord.ButtonStyle.success)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Si mientras tanto alguien cargó este mismo timer, no se duplica.
        tol = timedelta(minutes=TIMER_DUP_TOLERANCE_MINUTES)
        if any(abs(_timer_parse_dt(e["spawn_at"]) - self.target_utc) <= tol
               for e in timer_same_target(self.guild_id, self.mat, self.mapa, self.tr)):
            return await self._finish(interaction, "⚠️ Mientras tanto alguien ya cargó ese mismo timer. No lo subí de nuevo.")
        replaced = self._current_conflicts()
        await self._finish(interaction, "⏳ Guardando…")
        msg = await timer_save_and_announce(interaction, self.mat, self.tr, self.mapa, self.target_utc, replaced)
        await interaction.edit_original_response(content=msg)

    @discord.ui.button(label="➕ Es otro nodo (dejar los dos)", style=discord.ButtonStyle.primary)
    async def add_both(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Dos nodos iguales en el mismo mapa: se suma el nuevo sin tocar el anterior (no se le saca la tirada a nadie).
        tol = timedelta(minutes=TIMER_DUP_TOLERANCE_MINUTES)
        if any(abs(_timer_parse_dt(e["spawn_at"]) - self.target_utc) <= tol
               for e in timer_same_target(self.guild_id, self.mat, self.mapa, self.tr)):
            return await self._finish(interaction, "⚠️ Mientras tanto alguien ya cargó ese mismo timer. No lo subí de nuevo.")
        await self._finish(interaction, "⏳ Guardando…")
        msg = await timer_save_and_announce(interaction, self.mat, self.tr, self.mapa, self.target_utc)
        await interaction.edit_original_response(content=msg)

    @discord.ui.button(label="❌ Cancelar", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        await timer_log(interaction.guild, self._log_text(interaction.user, "❌ Lo canceló; quedó el timer anterior."))
        await self._finish(interaction, "❌ Cancelado. Quedó el timer que ya estaba cargado.")

    async def on_timeout(self):
        if self.done or self.interaction is None:
            return
        await timer_log(self.interaction.guild, self._log_text(self.interaction.user, "⌛ No respondió; quedó el timer anterior."))
        try:
            await self.interaction.edit_original_response(content="⌛ Se venció el tiempo. No subí el timer.", view=None)
        except Exception:
            pass


# ================== SLASH COMMANDS TIMERS ==================
@bot.tree.command(name="timeradd", description="Agregar un timer", guild=discord.Object(id=GUILD_ID))
@app_commands.rename(material="objetivo")
@app_commands.describe(
    material="Objetivo",
    mapa="Nombre del mapa",
    tiempo="Cuánto falta desde AHORA hasta que salga, en HH:MM (ej 1:15 = 1 hora 15 min)",
    tier="Tier: materiales 8.4 · Vortex violeta/dorado · Core dorado (Dragon sin tier)",
)
@app_commands.choices(
    material=[
        app_commands.Choice(name="Fibra", value="fibra"),
        app_commands.Choice(name="Cuero", value="cuero"),
        app_commands.Choice(name="Mineral", value="mineral"),
        app_commands.Choice(name="Madera", value="madera"),
        app_commands.Choice(name="Vortex", value="vortex"),
        app_commands.Choice(name="Core", value="core"),
        app_commands.Choice(name="Dragon", value="dragon"),
    ],
    tier=[
        app_commands.Choice(name="8.4", value="8.4"),
        app_commands.Choice(name="Epic (Violeta)", value="epic"),
        app_commands.Choice(name="Legendary (Amarillo)", value="legendary"),
    ],
)
async def timeradd_slash(
    interaction: discord.Interaction,
    material: app_commands.Choice[str],
    mapa: str,
    tiempo: str,
    tier: Optional[app_commands.Choice[str]] = None,
):
    if interaction.guild is None or not isinstance(interaction.user, discord.Member):
        return await respond_ephemeral(interaction, "❌ Solo disponible en el servidor.")

    mapa = mapa.strip()
    if not mapa:
        return await respond_ephemeral(interaction, "❌ El nombre del mapa no puede estar vacío.")
    if len(mapa) > TIMER_MAPA_MAX:
        return await respond_ephemeral(interaction, f"❌ El nombre del mapa es muy largo (máximo {TIMER_MAPA_MAX} caracteres).")

    mat = material.value
    tr: Optional[str] = tier.value if tier is not None else None

    # Validación objetivo/tier (Dragon no lleva tier; si lo mandan se ignora)
    if mat in MATERIALS_NO_TIER:
        tr = None
    elif tr is None:
        return await respond_ephemeral(interaction, "❌ Falta el **tier**. Solo **Dragon** se puede publicar sin tier.")
    elif mat in MATERIALS_SPECIAL:
        if tr not in TIMERADD_SPECIAL_TIERS.get(mat, ()):
            return await respond_ephemeral(
                interaction,
                "❌ Para **Vortex** solo se puede **Epic (Violeta)** o **Legendary (Dorado)**." if mat == "vortex"
                else "❌ Para **Core** solo se puede **Legendary (Dorado)**.")
    elif tr not in TIMERADD_NODE_TIERS:
        return await respond_ephemeral(interaction, "❌ Para **Fibra/Cuero/Mineral/Madera** solo se pueden cargar timers **8.4**.")

    delta = parse_duration_hhmm(tiempo)
    if delta is None:
        return await respond_ephemeral(
            interaction,
            "❌ Tiempo inválido. Poné **cuánto falta desde ahora** en `HH:MM` (máx 48:00), ej: `1:15` = 1 hora 15 minutos."
        )
    target_utc = (datetime.now(timezone.utc) + delta).replace(second=0, microsecond=0)

    # Duplicado: mismo objetivo/tier/mapa a ±TIMER_DUP_TOLERANCE_MINUTES.
    same = timer_same_target(interaction.guild.id, mat, mapa, tr)
    tol = timedelta(minutes=TIMER_DUP_TOLERANCE_MINUTES)
    dup = [e for e in same if abs(_timer_parse_dt(e["spawn_at"]) - target_utc) <= tol]
    if dup:
        who = dup[0].get("created_by")
        return await respond_ephemeral(
            interaction,
            f"⚠️ Ese timer ya está cargado ({_timer_label(mat, tr, mapa, _timer_parse_dt(dup[0]['spawn_at']))})"
            + (f" por <@{who}>" if who else "") + ". No lo subí de nuevo.")

    # Conflicto: el mismo objetivo/tier/mapa con otra hora -> se le pide al segundo que lo verifique.
    if same:
        olds = "\n".join(f"• <@{e['created_by']}> lo cargó para las **{_timer_parse_dt(e['spawn_at']).strftime('%H:%M')} UTC** "
                         f"(<t:{int(_timer_parse_dt(e['spawn_at']).timestamp())}:R>)" for e in same)
        view = TimerConflictView(interaction.guild.id, interaction.user.id, mat, tr, mapa, target_utc, same)
        await interaction.response.send_message(
            f"⚠️ Ojo: otra persona ya cargó **{_timer_label(mat, tr, mapa, target_utc).split(' · ')[0]} · {mapa}** con otro horario:\n{olds}\n\n"
            f"Vos lo estás cargando para las **{target_utc.strftime('%H:%M')} UTC** (<t:{int(target_utc.timestamp())}:R>). "
            f"Si es **el mismo nodo**, uno de los dos lo puso mal: **volvé a verificar el timer en el juego**; si confirmás, "
            f"se reemplaza el anterior por el tuyo. Si es **otro nodo** en el mismo mapa, tocá **➕ Es otro nodo** y quedan los dos.",
            view=view, ephemeral=True, allowed_mentions=discord.AllowedMentions.none())
        view.interaction = interaction
        return

    await interaction.response.defer(ephemeral=True)
    msg = await timer_save_and_announce(interaction, mat, tr, mapa, target_utc)
    await interaction.followup.send(msg, ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

@bot.tree.command(name="deltimer", description="Eliminar un timer del panel por su ID (o completando sus mismos datos)", guild=discord.Object(id=GUILD_ID))
@app_commands.rename(timer_id="id")
@app_commands.describe(
    timer_id="ID del timer (el número #N que aparece en el panel). Con esto alcanza",
    material="Material del timer",
    mapa="Nombre del mapa (el mismo que pusiste)",
    tiempo="Horario UTC del timer (HH:MM) ej 16:10",
    tier="Tier (opcional; ayuda si hay dos timers iguales con distinto tier)",
)
@app_commands.choices(
    material=[
        app_commands.Choice(name="Fibra", value="fibra"),
        app_commands.Choice(name="Cuero", value="cuero"),
        app_commands.Choice(name="Mineral", value="mineral"),
        app_commands.Choice(name="Madera", value="madera"),
        app_commands.Choice(name="Vortex", value="vortex"),
        app_commands.Choice(name="Core", value="core"),
        app_commands.Choice(name="Dragon", value="dragon"),
    ],
    tier=[
        app_commands.Choice(name="4.4", value="4.4"),
        app_commands.Choice(name="5.4", value="5.4"),
        app_commands.Choice(name="6.4", value="6.4"),
        app_commands.Choice(name="7.4", value="7.4"),
        app_commands.Choice(name="8.4", value="8.4"),
        app_commands.Choice(name="Common (Verde)", value="common"),
        app_commands.Choice(name="Rare (Azul)", value="rare"),
        app_commands.Choice(name="Epic (Violeta)", value="epic"),
        app_commands.Choice(name="Legendary (Amarillo)", value="legendary"),
    ],
)
async def deltimer_slash(
    interaction: discord.Interaction,
    timer_id: Optional[app_commands.Range[int, 1]] = None,
    material: Optional[app_commands.Choice[str]] = None,
    mapa: Optional[str] = None,
    tiempo: Optional[str] = None,
    tier: Optional[app_commands.Choice[str]] = None,
):
    if interaction.guild is None or not isinstance(interaction.user, discord.Member):
        return await respond_ephemeral(interaction, "❌ Solo disponible en el servidor.")
    if not (is_timers_member(interaction.user) or is_staff_member(interaction.user)):
        return await respond_ephemeral(interaction, "❌ Solo los miembros registrados o el Staff pueden usar este comando.")

    if timer_id is not None:                                   # por ID: alcanza con el número del panel
        row = db_fetchall("SELECT * FROM timer_entries WHERE guild_id=? AND id=?", (interaction.guild.id, int(timer_id)))
        if not row:
            return await respond_ephemeral(interaction, f"❌ No hay ningún timer `#{timer_id}` en el panel (puede que ya se haya borrado).")
        matches = [dict(row[0])]
        mat = matches[0]["material"]
    else:
        if material is None or not mapa or not tiempo:
            return await respond_ephemeral(
                interaction, "❌ Poné el **id** del timer (el `#N` del panel), o completá **material**, **mapa** y **tiempo**.")
        clock = parse_clock_hhmm(tiempo)
        if clock is None:
            return await respond_ephemeral(interaction, "❌ Tiempo inválido. Usá el horario UTC en formato `HH:MM` (00:00 a 23:59), ej: `16:10`.")
        mat = material.value
        tr = None if mat in MATERIALS_NO_TIER else (tier.value if tier is not None else None)
        matches = timer_find_entries(interaction.guild.id, mat, mapa, clock, tr)
        if not matches:
            return await respond_ephemeral(
                interaction,
                "❌ No encontré un timer con esos datos. Tienen que coincidir el material, el mapa y la hora UTC "
                "tal como aparecen en el panel.")
    db_execute(f"DELETE FROM timer_entries WHERE id IN ({','.join('?' * len(matches))})", tuple(e["id"] for e in matches))
    category = timer_category(mat)
    await interaction.response.defer(ephemeral=True)
    try:
        await timer_panel_refresh(interaction.guild, {category})
    except Exception as exc:
        print(f"timers: no pude actualizar el panel: {exc}")
        return await interaction.followup.send("⚠️ Eliminé el timer, pero no pude actualizar el panel.", ephemeral=True)
    plural = f" `#{matches[0]['id']}`" if len(matches) == 1 else f"s ({len(matches)} timers iguales)"
    await interaction.followup.send(f"🗑️ Timer{plural} eliminado del panel **{TIMER_CATEGORY_TITLES[category]}**.", ephemeral=True)


@deltimer_slash.autocomplete("timer_id")
async def deltimer_id_autocomplete(interaction: discord.Interaction, current):
    if interaction.guild is None:
        return []
    rows = [dict(r) for r in db_fetchall("SELECT * FROM timer_entries WHERE guild_id=? ORDER BY spawn_at, id", (interaction.guild.id,))]
    cur = str(current or "").strip().lstrip("#")
    out = []
    for e in rows:
        if cur and not str(e["id"]).startswith(cur):
            continue
        spawn = _timer_parse_dt(e["spawn_at"])
        tier_text = TIER_LABELS_SPECIAL.get(e.get("tier"), e.get("tier")) if e.get("tier") else ""
        name = " ".join(x for x in (tier_text, TIMER_MATERIAL_NAMES.get(e["material"], str(e["material"]).title())) if x)
        out.append(app_commands.Choice(name=f"#{e['id']} · {name} · {e['mapa']} · {spawn.strftime('%H:%M')} UTC"[:100], value=int(e["id"])))
    return out[:25]


@deltimer_slash.autocomplete("mapa")
async def deltimer_mapa_autocomplete(interaction: discord.Interaction, current: str):
    if interaction.guild is None:
        return []
    rows = db_fetchall("SELECT DISTINCT mapa FROM timer_entries WHERE guild_id=? ORDER BY mapa", (interaction.guild.id,))
    cur = (current or "").casefold()
    return [app_commands.Choice(name=r["mapa"][:100], value=r["mapa"][:100]) for r in rows if cur in r["mapa"].casefold()][:25]

def staff_only_slash():
    async def predicate(interaction: discord.Interaction) -> bool:
        if interaction.guild is None or not isinstance(interaction.user, discord.Member):
            return False
        return is_staff_member(interaction.user)
    return app_commands.check(predicate)


def staff_council_admin_slash():
    """Staff, Council, propietario o Administrator (se evalúa en cada ejecución; no depende de ocultar el comando)."""
    async def predicate(interaction: discord.Interaction) -> bool:
        if interaction.guild is None or not isinstance(interaction.user, discord.Member):
            return False
        return is_staff_or_council(interaction.user)
    return app_commands.check(predicate)


@bot.tree.command(
    name="list_role",
    description="(Staff, Council y Admin) Lista los miembros (apodo del server) que tienen un rol",
    guild=discord.Object(id=GUILD_ID)
)
@staff_council_admin_slash()
@app_commands.describe(rol="Rol del que querés listar miembros")
async def list_role_slash(interaction: discord.Interaction, rol: discord.Role):
    if interaction.guild is None:
        return await respond_ephemeral(interaction, "❌ Solo disponible en el servidor.")

    await interaction.response.defer(ephemeral=True)
    guild = interaction.guild

    try:
        await guild.chunk(cache=True)
    except Exception:
        pass

    members = [m for m in guild.members if rol in m.roles]

    if not members:
        return await interaction.followup.send(f"📭 No hay nadie con el rol **{rol.name}**.", ephemeral=True)

    lines = [m.nick or m.display_name or m.name for m in members]
    lines.sort(key=lambda s: s.lower())

    text = "\n".join(lines)
    header = f"Rol: {rol.name} ({len(lines)} miembros)\n" + ("-" * 32) + "\n"
    full = header + text

    if len(full) > 1800:
        file = discord.File(fp=io.BytesIO(full.encode("utf-8")), filename=f"list_role_{rol.name}.txt")
        return await interaction.followup.send(
            content=f"📄 Lista para **{rol.name}** ({len(lines)}):",
            file=file,
            ephemeral=True
        )

    await interaction.followup.send(f"```{full}```", ephemeral=True)

@list_role_slash.error
async def list_role_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.CheckFailure):
        return await respond_ephemeral(interaction, "❌ Solo el **Staff**, el **Council** y los administradores pueden usar `/list_role`.")
    return await respond_ephemeral(interaction, "❌ Error ejecutando el comando.")

# ---------- COMANDOS STAFF ----------
def council_only():
    async def predicate(ctx: commands.Context):
        if ctx.guild is None:
            return False
        if not is_council_or_admin(ctx.author):
            await ctx.reply("❌ Solo el **Council** y los administradores pueden usar este comando.")
            return False
        return True
    return commands.check(predicate)


@bot.command(name="addroll-list")
@council_only()
@commands.guild_only()
async def addroll_list(ctx: commands.Context, *, args: str = None):
    if not args:
        return await ctx.reply("Uso: `!addroll-list NombreDelRol @Usuario1 @Usuario2 ...` (o `@Rol @Usuario1 @Usuario2 ...` para usar un rol que ya existe)")

    mentioned_members = ctx.message.mentions
    if not mentioned_members:
        return await ctx.reply("Tenés que mencionar al menos 1 usuario.\nUso: `!addroll-list NombreDelRol @Usuario1 @Usuario2 ...`")

    role_name = args
    for m in mentioned_members:
        role_name = role_name.replace(m.mention, "").strip()
    # Si se etiquetó un rol existente (@Rol), se usa ese rol: no se crea uno nuevo.
    tagged_roles = [r for r in ctx.message.role_mentions if r.id != ctx.guild.id]
    for r in tagged_roles:
        role_name = role_name.replace(r.mention, "").strip()
    role_name = " ".join(role_name.split())

    if len(tagged_roles) > 1:
        return await ctx.reply("Etiquetá un solo rol por comando.")
    role = tagged_roles[0] if tagged_roles else None

    if role is None and not role_name:
        return await ctx.reply("Falta el nombre del rol.\nUso: `!addroll-list NombreDelRol @Usuario1 @Usuario2 ...`")

    if role is None:
        role = discord.utils.get(ctx.guild.roles, name=role_name)

    if role is None:
        try:
            role = await ctx.guild.create_role(name=role_name, reason=f"Rol creado automáticamente por {ctx.author} (Staff)")
        except discord.Forbidden:
            return await ctx.reply("❌ No pude crear el rol. Me falta el permiso **Gestionar roles** o el rol está por encima del mío.")
        except Exception:
            return await ctx.reply("❌ Ocurrió un error inesperado al crear el rol.")

    ok, fail = 0, 0
    for member in mentioned_members:
        try:
            await member.add_roles(role, reason=f"Asignado por {ctx.author} (Staff)")
            ok += 1
        except Exception:
            fail += 1

    await ctx.reply(f"✅ Rol **{role.name}** asignado. OK: {ok} | Fallos: {fail}")

async def addroll_list_run(guild: discord.Guild, actor, personas: str, rol: Optional[discord.Role], nombre: Optional[str]) -> str:
    """Lógica de /addroll-list: da un rol (existente o nuevo con ese nombre) a las personas mencionadas. Devuelve el texto de respuesta."""
    members, not_found = [], []
    for m in re.finditer(r"<@!?(\d+)>", personas or ""):
        member = guild.get_member(int(m.group(1)))
        if member is None:
            not_found.append(m.group(0))
        elif member not in members:
            members.append(member)
    # Nombres sin mención: separados por coma/salto de línea, o por espacios si no hay comas.
    rest = re.sub(r"<@[!&]?\d+>", " ", personas or "")
    tokens = re.split(r"[,\n;]+", rest) if re.search(r"[,\n;]", rest) else rest.split()
    for raw in tokens:
        name = raw.strip().lstrip("@").strip()
        if not name:
            continue
        low = name.lower()
        matches = [mb for mb in guild.members
                   if low in {(mb.name or "").lower(), (mb.display_name or "").lower(), (mb.global_name or "").lower()}]
        if len(matches) == 1:
            if matches[0] not in members:
                members.append(matches[0])
        else:
            not_found.append(f"{name} (ambiguo: {len(matches)})" if matches else name)
    if not members:
        msg = "❌ No encontré a nadie. Mencioná o escribí nombres de Discord. Ej: `@Ana @Beto` o `Ana, Beto`."
        if not_found:
            msg += "\nNo encontrados: " + ", ".join(f"`{n}`" for n in not_found)
        return msg[:1990]
    name = " ".join((nombre or "").split())
    if rol is not None and rol.id == guild.id:
        return "❌ No se puede usar @everyone."
    if rol is None and not name:
        return "❌ Elegí un rol existente o escribí el nombre del rol a crear."
    role = rol or discord.utils.get(guild.roles, name=name)
    if role is None:
        try:
            role = await guild.create_role(name=name, reason=f"Rol creado automáticamente por {actor} (Staff)")
        except discord.Forbidden:
            return "❌ No pude crear el rol. Me falta el permiso **Gestionar roles** o el rol está por encima del mío."
        except Exception:
            return "❌ Ocurrió un error inesperado al crear el rol."
    ok, fail = 0, 0
    for member in members:
        try:
            await member.add_roles(role, reason=f"Asignado por {actor} (Staff)")
            ok += 1
        except Exception:
            fail += 1
    text = f"✅ Rol **{role.name}** asignado. OK: {ok} | Fallos: {fail}"
    if not_found:
        text += f"\n⚠️ No encontrados ({len(not_found)}): " + ", ".join(f"`{n}`" for n in not_found)
    return text[:1990]


@bot.tree.command(name="addroll-list", description="(Council) Da un rol a varias personas (si el rol no existe, lo crea)", guild=discord.Object(id=GUILD_ID))
@app_commands.describe(personas="@Ana @Beto o nombres: Ana, Beto (si el nombre tiene espacios, separá con comas)", rol="Rol que ya existe (o escribí el nombre abajo para crear uno)",
                       nombre="Nombre del rol: si no existe, se crea")
@app_commands.guild_only()
async def addroll_list_slash(interaction: discord.Interaction, personas: str, rol: Optional[discord.Role] = None, nombre: Optional[str] = None):
    if interaction.guild is None or not isinstance(interaction.user, discord.Member) or not is_council_or_admin(interaction.user):
        return await respond_ephemeral(interaction, "❌ Solo el **Council** y los administradores pueden usar este comando.")
    await interaction.response.defer(ephemeral=True)
    text = await addroll_list_run(interaction.guild, interaction.user, personas, rol, nombre)
    await interaction.followup.send(text, ephemeral=True, allowed_mentions=discord.AllowedMentions.none())


# ---------- RECRUIT VIEW ----------
class RecruitView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            return False

        recruiter_role = interaction.guild.get_role(RECRUITER_ROLE_ID)
        is_recruiter = recruiter_role is not None and recruiter_role in interaction.user.roles
        if not is_recruiter and not is_council_or_admin(interaction.user):
            await respond_ephemeral(interaction, "❌ Solo reclutadores y Council pueden usar estos botones.")
            return False

        # Validar que el canal sea un ticket válido
        ch = interaction.channel
        if not isinstance(ch, discord.TextChannel):
            await respond_ephemeral(interaction, "❌ Esto solo funciona en un canal de ticket.")
            return False

        info = parse_recruit_topic(ch.topic)
        if not info.get("uid"):
            await respond_ephemeral(interaction, "❌ No pude identificar al postulante de este ticket (puede ser un ticket viejo o mal creado).")
            return False

        return True

    async def _get_applicant(self, interaction: discord.Interaction) -> Optional[discord.Member]:
        ch = interaction.channel
        if not isinstance(ch, discord.TextChannel) or interaction.guild is None:
            return None

        info = parse_recruit_topic(ch.topic)
        uid = info.get("uid")
        if not uid:
            return None

        member = interaction.guild.get_member(int(uid))
        if member is None:
            try:
                member = await interaction.guild.fetch_member(int(uid))
            except Exception:
                member = None
        return member

    async def accept_player(self, interaction: discord.Interaction, role_id: int, role_name: str, extra_role_ids=(), main_role_id: Optional[int] = None,
                            nick_override: Optional[str] = None, guild_name: Optional[str] = None, bomb_id: Optional[int] = None):
        member = await self._get_applicant(interaction)
        if member is None:
            return await respond_ephemeral(interaction, "❌ No encontré al postulante (se fue del servidor o su ID no es válido).")

        role = interaction.guild.get_role(role_id)
        extra_roles = [r for r in (interaction.guild.get_role(int(x)) for x in extra_role_ids) if r is not None]
        member_role = interaction.guild.get_role(MIEMBRO_ROLE_ID)
        public_role = interaction.guild.get_role(PUBLIC_ROLE_ID)

        if role is None or member_role is None:
            return await respond_ephemeral(interaction, "❌ Los roles del bot no están bien configurados. Avisale a un administrador.")

        # Si el ticket trae el nick de Albion: se REGISTRA al postulante y los roles se dan recién cuando figure dentro de la guild.
        original_nick = recruit_nick_from_message(getattr(interaction, "message", None))
        nick = nick_override or original_nick
        reg_cog = interaction.client.get_cog("RegistrationCog") if nick else None
        roles_pending = False
        gname = guild_name or ALBION_GUILD_NAME
        if nick and reg_cog is not None:
            ok, reg_text, granted_now = await reg_cog.accept_recruit(member, nick, role_id, role_name, interaction.user, tuple(extra_role_ids),
                                                                    guild_name=gname)
            if not ok:
                return await respond_ephemeral(interaction, f"❌ No se aceptó: {reg_text}")
            roles_pending = not granted_now
            await respond_ephemeral(interaction, f"✅ {reg_text}")
            try:
                if roles_pending:
                    await interaction.channel.send(f"✅ {member.mention} aceptado como **{role_name}** en **{gname}** ⚔️ Ya tiene sus roles; falta que entre "
                                                   f"a la guild en el juego como **{discord.utils.escape_markdown(nick)}**.")
                else:
                    await interaction.channel.send(f"✅ {member.mention} aceptado como **{role_name}** en **{gname}** ⚔️")
            except Exception:
                pass
        else:
            sister = None
            if gname.casefold() != ALBION_GUILD_NAME.casefold():          # ticket viejo sin nick pero aceptado para Smogged: igual lleva su rol
                any_reg = interaction.client.get_cog("RegistrationCog")
                sister = await any_reg.guild_role(interaction.guild, gname) if any_reg is not None else None
            try:
                await member.add_roles(*dict.fromkeys([member_role, role, *extra_roles] + ([sister] if sister else [])), reason=f"Aceptado como {role_name}")
                if public_role and public_role in member.roles:
                    await member.remove_roles(public_role, reason="Aceptado: se quita rol Public")
            except discord.Forbidden:
                return await respond_ephemeral(interaction, "❌ No tengo permisos para asignar roles. Revisá que mi rol esté por encima de los roles a asignar.")
            except Exception:
                return await respond_ephemeral(interaction, "❌ Ocurrió un error inesperado al asignar los roles.")

            try:
                await interaction.channel.send(f"✅ {member.mention} aceptado como **{role_name}** en **{gname}** ⚔️")
            except Exception:
                pass

        spin_text = await recruit_accept_spin(interaction, member)

        main_fields = []
        if main_role_id:
            raw_main = next((v for n, v, _i in recruit_data_fields(getattr(interaction, "message", None)) if n == RECRUIT_MAIN_FIELD), None)
            try:
                await asyncio.to_thread(_mrdb_recruit.set_main, DB_PATH, member.id, main_role_id, "reclutador", raw_main, interaction.user.id)
            except Exception:
                traceback.print_exc()
            main_fields = [("⚔ Rol main confirmado", _mrdb_recruit.role_name(main_role_id), True)]
        if bomb_id:
            bomb_text = await recruit_add_to_bomb(interaction, member, bomb_id)
            main_fields.append(("💣 Bomb", bomb_text, True))
            try:
                await interaction.followup.send(f"💣 {member.mention} cargado a la bomb: {bomb_text}", ephemeral=True,
                                                allowed_mentions=discord.AllowedMentions.none())
            except Exception:
                pass
        if nick_override and nick_override != original_nick:
            main_fields.append(("✏️ Nick corregido", f"{discord.utils.escape_markdown(original_nick or '—')} → "
                                                     f"**{discord.utils.escape_markdown(nick_override)}**", True))

        # LOG
        try:
            log_channel = interaction.guild.get_channel(bs.get("log")) or await interaction.guild.fetch_channel(bs.get("log"))
        except Exception:
            log_channel = None

        if log_channel:
            embed = recruit_record_embed(
                "✅ POSTULACIÓN ACEPTADA" + (" (falta confirmar ingreso a la guild)" if roles_pending else ""),
                discord.Color.green(), member, interaction.user, getattr(interaction, "message", None),
                extra=main_fields + [("🏰 Guild", gname, True), ("🎭 Rol asignado", role_name, False)] + ([("🎰 Wujupón", spin_text, False)] if spin_text else []))

            # Imagen: la guardás por uid
            img_data = ticket_images.get(member.id)
            try:
                if img_data and img_data.get("url"):
                    filename = img_data.get("filename", "image.png")
                    file = await download_as_file(img_data["url"], filename)
                    if file:
                        embed.set_image(url=f"attachment://{filename}")
                        await log_channel.send(embed=embed, file=file)
                    else:
                        await log_channel.send(embed=embed)
                        await log_channel.send(img_data["url"])
                else:
                    await log_channel.send(embed=embed)
            except Exception:
                pass

        # Cleanup (aunque reinicies, esto solo limpia memoria)
        active_applications.pop(member.id, None)
        delete_ticket_image(member.id)

        enc = bot.get_cog("EncargosCog")
        if enc is not None:                                    # cerrar una postulación cuenta como tarea hecha para /top tareas
            who = member.display_name if member else "postulante"
            await enc.record_done(f"Aceptar la postulación de {who}", interaction.user.id, f"recruit:{interaction.channel.id}")
        try:
            await interaction.channel.delete(reason=f"Postulación aceptada por {interaction.user}")
        except Exception:
            pass

    async def reject_player(self, interaction: discord.Interaction, reason: str = "", message=None):
        member = await self._get_applicant(interaction)
        message = message or getattr(interaction, "message", None)
        reason = (reason or "").strip()
        if member:
            try:
                save_recruit_rejection(member.id, interaction.user.id)
            except Exception:
                traceback.print_exc()
            hours = RECRUIT_REJECT_COOLDOWN_HOURS
            text = "❌ Tu postulación en **Smogg** fue rechazada."
            if reason:
                text += f"\n\n📝 **Mensaje del reclutador:**\n{reason}"
            text += f"\n\nPodés volver a postularte en **{hours:g} hora{'s' if hours != 1 else ''}**."
            try:
                await member.send(text)
            except Exception:
                pass

        try:
            log_channel = interaction.guild.get_channel(bs.get("log")) or await interaction.guild.fetch_channel(bs.get("log"))
            extra = [("📝 Mensaje al postulante", reason[:1000], False)] if reason else None
            await log_channel.send(embed=recruit_record_embed("❌ POSTULACIÓN RECHAZADA", discord.Color.red(), member, interaction.user,
                                                              message, extra=extra),
                                   allowed_mentions=discord.AllowedMentions.none())
        except Exception:
            pass

        if member:
            active_applications.pop(member.id, None)
            delete_ticket_image(member.id)

        enc = bot.get_cog("EncargosCog")
        if enc is not None:                                    # cerrar una postulación cuenta como tarea hecha para /top tareas
            who = member.display_name if member else "postulante"
            await enc.record_done(f"Rechazar la postulación de {who}", interaction.user.id, f"recruit:{interaction.channel.id}")
        try:
            await interaction.channel.delete(reason=f"Postulación rechazada por {interaction.user}")
        except Exception:
            pass

    async def close_ticket(self, interaction: discord.Interaction):
        member = await self._get_applicant(interaction)
        enc = bot.get_cog("EncargosCog")
        if enc is not None:                                    # cerrar una postulación cuenta como tarea hecha para /top tareas
            who = member.display_name if member else "postulante"
            await enc.record_done(f"Cerrar la postulación de {who}", interaction.user.id, f"recruit:{interaction.channel.id}")
        try:
            log_channel = interaction.guild.get_channel(bs.get("log")) or await interaction.guild.fetch_channel(bs.get("log"))
            await log_channel.send(embed=recruit_record_embed("🔒 POSTULACIÓN CERRADA", discord.Color.dark_grey(), member, interaction.user,
                                                              getattr(interaction, "message", None)),
                                   allowed_mentions=discord.AllowedMentions.none())
        except Exception:
            pass

        if member:
            active_applications.pop(member.id, None)
            delete_ticket_image(member.id)

        try:
            await interaction.channel.delete(reason=f"Ticket cerrado por {interaction.user}")
        except Exception:
            pass

    # BOTONES (con custom_id fijo => persistente)
    @discord.ui.button(label="✔ Miembro", style=discord.ButtonStyle.success, custom_id="recruit_accept_miembro")
    async def miembro(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await self.accept_player(interaction, MIEMBRO_ROLE_ID, "Miembro")

    @discord.ui.button(label="🛡 Tank", style=discord.ButtonStyle.primary, custom_id="recruit_accept_tank")
    async def tank(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await self.accept_player(interaction, TANK_ROLE_ID, "Tank")

    @discord.ui.button(label="✨ Healer", style=discord.ButtonStyle.primary, custom_id="recruit_accept_healer")
    async def healer(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await self.accept_player(interaction, HEALER_ROLE_ID, "Healer")

    @discord.ui.button(label="🧙 Support", style=discord.ButtonStyle.primary, custom_id="recruit_accept_supp")
    async def supp(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await self.accept_player(interaction, SUPP_ROLE_ID, "Support")

    @discord.ui.button(label="⚔ DPS", style=discord.ButtonStyle.primary, custom_id="recruit_accept_dps")
    async def dps(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await self.accept_player(interaction, DPS_ROLE_ID, "DPS")

    @discord.ui.button(label="🐎 Battle Mount", style=discord.ButtonStyle.primary, custom_id="recruit_accept_bm")
    async def battle_mount(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await self.accept_player(interaction, BATTLE_MOUNT_ROLE_ID, "Battle Mount")

    @discord.ui.button(label="❌ Rechazar", style=discord.ButtonStyle.secondary, custom_id="recruit_reject")
    async def reject(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(RecruitRejectModal(self, interaction.message))


class RecruitRejectModal(discord.ui.Modal, title="Rechazar postulación"):
    """Mensaje opcional que le llega por privado al postulante rechazado."""
    motivo = discord.ui.TextInput(label="Mensaje para el postulante (opcional)", style=discord.TextStyle.paragraph,
                                  placeholder="Le llega por privado. Dejalo vacío para no enviar mensaje.", required=False, max_length=1000)

    def __init__(self, ticket_view, message):
        super().__init__()
        self.ticket_view, self.message = ticket_view, message

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        await self.ticket_view.reject_player(interaction, str(self.motivo.value or ""), self.message)


RECRUIT_NICK_FIELD = "🎮 Nick en Albion"
RECRUIT_DATA_TITLE = "📋 Datos del postulante"


def recruit_data_fields(message) -> list:
    """Datos que escribió el postulante, leídos del embed de datos del ticket: [(nombre, valor, inline)]. [] si no están."""
    for emb in (getattr(message, "embeds", None) or []):
        if getattr(emb, "title", None) == RECRUIT_DATA_TITLE:
            return [(f.name, f.value, f.inline) for f in emb.fields]
    return []


async def recruit_accept_spin(interaction: discord.Interaction, member) -> str:
    """1 tirada de Wujupón al reclutador que acepta una postulación (una vez por ticket; no si se acepta a sí mismo).
    Devuelve el texto del aviso ('' si no corresponde o falló). Nunca frena la aceptación."""
    if member is None or interaction.user.id == member.id:
        return ""
    wcog = bot.get_cog("WujuponCog")
    if wcog is None:
        return ""
    try:
        import wujupon_db as _wdb
        after = await wcog.run(_wdb.gift_spins, actor_id=bot.user.id if bot.user else 0, user_id=interaction.user.id, count=1,
                               request_key=f"recruit-accept:{interaction.channel.id}", reason=f"Aceptó la postulación de {member.display_name}"[:300])
    except Exception:
        traceback.print_exc()
        return ""
    text = f"🎰 {interaction.user.mention} ganó **1** tirada de Wujupón por aceptar a {member.mention} (ahora tiene {after})."
    try:
        log = await wcog._channel("gift_log_channel")
        if log is not None:
            await log.send(f"{text}\n📝 Postulación aceptada", allowed_mentions=discord.AllowedMentions.none())
    except Exception:
        traceback.print_exc()
    return text


def recruit_record_embed(title: str, color, member, closer, message, extra: Optional[list] = None) -> discord.Embed:
    """Registro de una postulación: lo que ingresó la persona y quién la cerró (sin transcripción del chat)."""
    emb = discord.Embed(title=title, color=color, timestamp=datetime.now(timezone.utc))
    emb.add_field(name="👤 Postulante", value=getattr(member, "mention", None) or "—", inline=True)
    emb.add_field(name="🧑‍💼 Cerrada por", value=closer.mention, inline=True)
    for name, value, inline in (extra or []):
        emb.add_field(name=name, value=value, inline=inline)
    for name, value, inline in recruit_data_fields(message):
        emb.add_field(name=name, value=(value or "—")[:1000], inline=inline)
    return emb



def recruit_nick_from_message(message) -> str:
    """Nick de Albion que escribió el postulante, leído del embed de datos del ticket ('' si es un ticket viejo sin ese dato)."""
    for emb in (getattr(message, "embeds", None) or []):
        for f in emb.fields:
            if f.name == RECRUIT_NICK_FIELD and f.value and f.value.strip() not in ("", "—"):
                return f.value.strip()
    return ""


RECRUIT_MAIN_FIELD = "⚔ Rol main"
import mainrole_db as _mrdb_recruit


import ctautil as _cu_recruit
import bombs_db as _bdb_recruit
RECRUIT_CTA_ROLES = {rid: name for rid, name in _cu_recruit.PLAYED_ROLES.items() if name != "Bomb"}


class RecruitRolesView(discord.ui.View):
    """Paso al aceptar (efímero, solo para el reclutador): roles de CTA que se le dan (Observación se da siempre)."""
    def __init__(self, ticket_view, origin: discord.Interaction, default_role_id: Optional[int]):
        super().__init__(timeout=300)
        self.ticket_view = ticket_view
        self.origin = origin
        self.main_id = default_role_id if default_role_id in _mrdb_recruit.MAIN_ROLES else None
        mopts = [discord.SelectOption(label=name, value=str(rid), default=(rid == self.main_id)) for rid, name in _mrdb_recruit.MAIN_ROLES.items()]
        self.main_select = discord.ui.Select(placeholder="⚔ Rol MAIN (obligatorio)", min_values=1, max_values=1, options=mopts)
        self.main_select.callback = self.picked_main
        self.add_item(self.main_select)
        opts = [discord.SelectOption(label=name, value=str(rid), default=(rid == default_role_id)) for rid, name in RECRUIT_CTA_ROLES.items()]
        self.select = discord.ui.Select(placeholder="Roles de CTA a dar (el main se da siempre)", min_values=0, max_values=len(opts), options=opts)
        self.select.callback = self.picked
        self.add_item(self.select)
        self.chosen = [default_role_id] if default_role_id in RECRUIT_CTA_ROLES else []
        self.guild_name = ALBION_GUILD_NAME
        if ALBION_EXTRA_GUILDS:                      # Smogg o una guild hermana (Smogged): define el registro y el rol que recibe
            gopts = [discord.SelectOption(label=n, value=n, emoji="🏰", default=(n == ALBION_GUILD_NAME))
                     for n in [ALBION_GUILD_NAME] + [g[0].strip() for g in ALBION_EXTRA_GUILDS]]
            self.guild_select = discord.ui.Select(placeholder="🏰 Guild a la que entra", min_values=1, max_values=1, options=gopts)
            self.guild_select.callback = self.picked_guild
            self.add_item(self.guild_select)
        self.raw_main = ""
        self.bombs, self.bomb_id, self.bomb_select = [], None, None   # main = Bomb: a qué bomb se lo carga
        self.original_nick = recruit_nick_from_message(getattr(origin, "message", None))
        self.nick = self.original_nick
        ok = discord.ui.Button(label="Confirmar y aceptar", emoji="✅", style=discord.ButtonStyle.success)
        ok.callback = self.confirm
        self.add_item(ok)
        if self.original_nick:                       # tickets viejos sin nick: siguen el flujo de siempre
            edit = discord.ui.Button(label="Editar nick", emoji="✏️", style=discord.ButtonStyle.secondary)
            edit.callback = self.edit_nick
            self.add_item(edit)

    def render(self) -> str:
        text = (f"⚔ **Rol main** (escribió: *{discord.utils.escape_markdown(self.raw_main or '—')}*) y 🎭 **roles de CTA** que le vas a dar.\n"
                "👁️ El rol **Observación** se le da siempre.")
        if ALBION_EXTRA_GUILDS:
            text += f"\n🏰 **Guild:** **{self.guild_name}**" + ("" if self.guild_name == ALBION_GUILD_NAME else f" (recibe el rol **{self.guild_name}**)")
        if self.is_bomb():
            if not self.bombs:
                text += "\n💣 **Bomb:** no hay bombs creadas (`/bomb crear`): se le da solo el rol Bomb."
            else:
                b = next((x for x in self.bombs if x["id"] == self.bomb_id), None)
                text += "\n💣 **Bomb:** " + (f"**{discord.utils.escape_markdown(b['name'])}**" if b else "elegí a qué bomb entra (obligatorio)")
        if self.nick:
            changed = " *(corregido)*" if self.nick != self.original_nick else ""
            text += (f"\n🎮 **Nick en Albion:** `{self.nick}`{changed} — ¿está bien escrito? "
                     "Si no, tocá **✏️ Editar nick** antes de aceptar.")
        return text

    async def edit_nick(self, interaction: discord.Interaction):
        await interaction.response.send_modal(RecruitNickModal(self))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.origin.user.id:
            await interaction.response.send_message("Esto lo decide quien apretó Aceptar.", ephemeral=True)
            return False
        return True

    def is_bomb(self) -> bool:
        return self.main_id is not None and _mrdb_recruit.role_name(self.main_id) == "Bomb"

    async def sync_bomb(self) -> None:
        """Main = Bomb: muestra el selector de bombs (creadas con /bomb crear). Otro main: lo saca."""
        if not self.is_bomb():
            if self.bomb_select is not None:
                self.remove_item(self.bomb_select)
            self.bomb_select, self.bomb_id = None, None
            return
        if self.bomb_select is not None:
            return
        try:
            self.bombs = (await asyncio.to_thread(_bdb_recruit.list_bombs, DB_PATH, self.origin.guild.id))[:25]
        except Exception:
            traceback.print_exc()
            self.bombs = []
        if not self.bombs:
            return
        opts = [discord.SelectOption(label=b["name"][:100], value=str(b["id"]), emoji="💣") for b in self.bombs]
        self.bomb_select = discord.ui.Select(placeholder="💣 ¿De qué bomb es? (obligatorio)", min_values=1, max_values=1, options=opts)
        self.bomb_select.callback = self.picked_bomb
        self.add_item(self.bomb_select)

    async def picked_bomb(self, interaction: discord.Interaction):
        self.bomb_id = int(self.bomb_select.values[0])
        for o in self.bomb_select.options:
            o.default = o.value == self.bomb_select.values[0]
        await interaction.response.edit_message(content=self.render(), view=self)

    async def picked_main(self, interaction: discord.Interaction):
        self.main_id = int(self.main_select.values[0])
        for o in self.main_select.options:
            o.default = o.value == self.main_select.values[0]
        await self.sync_bomb()
        await interaction.response.edit_message(content=self.render(), view=self)

    async def picked_guild(self, interaction: discord.Interaction):
        self.guild_name = self.guild_select.values[0]
        for o in self.guild_select.options:
            o.default = o.value == self.guild_name
        await interaction.response.edit_message(content=self.render(), view=self)

    async def picked(self, interaction: discord.Interaction):
        self.chosen = [int(v) for v in self.select.values]
        for o in self.select.options:
            o.default = o.value in self.select.values
        await interaction.response.edit_message(view=self)

    async def confirm(self, interaction: discord.Interaction):
        if self.main_id is None:
            return await interaction.response.send_message("⚔ Elegí primero el **rol main** del postulante.", ephemeral=True)
        if self.is_bomb() and self.bomb_select is not None and self.bomb_id is None:
            return await interaction.response.send_message("💣 Elegí de qué **bomb** es.", ephemeral=True)
        ids =[self.main_id] + [i for i in self.chosen if i != self.main_id]     # el main va primero y siempre se da
        names = [RECRUIT_CTA_ROLES.get(i) or _mrdb_recruit.role_name(i) for i in ids]
        extra = ids[1:]
        extra.append(OBSERVACION_ROLE_ID)             # todo recluta entra con Observación
        primary = ids[0] if ids else MIEMBRO_ROLE_ID
        label = ", ".join(names + ["Observación"]) if names else "Miembro, Observación"
        for child in self.children:
            child.disabled = True
        self.stop()
        await interaction.response.edit_message(content=f"⏳ Aceptando en **{self.guild_name}** con: **{label}**…", view=self)
        nick_override = None
        if self.nick and self.nick != self.original_nick:
            nick_override = self.nick
            await recruit_set_ticket_nick(getattr(self.origin, "message", None), self.nick)
        # accept_player responde con followups sobre la interacción del botón original
        await self.ticket_view.accept_player(self.origin, primary, label, extra, main_role_id=self.main_id, nick_override=nick_override,
                                             guild_name=self.guild_name, bomb_id=self.bomb_id if self.is_bomb() else None)


async def recruit_add_to_bomb(interaction: discord.Interaction, member: discord.Member, bomb_id: int) -> str:
    """Carga al recluta en la bomb elegida (como /bomb agregar): le da el rol de la bomb y lo anota. Devuelve el texto para el log."""
    try:
        b = next((x for x in await asyncio.to_thread(_bdb_recruit.list_bombs, DB_PATH, interaction.guild.id) if x["id"] == bomb_id), None)
        if b is None:
            return "⚠️ La bomb elegida ya no existe: no se cargó."
        role = interaction.guild.get_role(b["role_id"])
        warn = ""
        if role is None:
            warn = " · ⚠️ el rol de la bomb ya no existe"
        elif role not in member.roles:
            try:
                await member.add_roles(role, reason=f"Reclutamiento: bomb {b['name']} por {interaction.user} ({interaction.user.id})")
            except discord.HTTPException:
                warn = " · ⚠️ no pude darle el rol (revisá que mi rol esté por encima)"
        await asyncio.to_thread(_bdb_recruit.add_member, DB_PATH, bomb_id, member.id, interaction.user.id)
        return f"**{discord.utils.escape_markdown(b['name'])}**" + (f" · {role.mention}" if role else "") + warn
    except Exception:
        traceback.print_exc()
        return "⚠️ No se pudo cargar a la bomb (usá `/bomb agregar`)."


async def recruit_set_ticket_nick(message, nick: str) -> None:
    """Corrige el nick de Albion en el embed de datos del ticket (queda bien en el ticket y en el log)."""
    if message is None:
        return
    for emb in (getattr(message, "embeds", None) or []):
        for i, f in enumerate(emb.fields):
            if f.name == RECRUIT_NICK_FIELD:
                emb.set_field_at(i, name=f.name, value=nick[:1000], inline=f.inline)
                try:
                    await message.edit(embeds=message.embeds)
                except discord.HTTPException:
                    pass
                return


class RecruitNickModal(discord.ui.Modal, title="Corregir nick en Albion"):
    """Lo abre el reclutador al aceptar, si el nick que escribió el postulante está mal."""
    def __init__(self, roles_view: "RecruitRolesView"):
        super().__init__(timeout=300)
        self.roles_view = roles_view
        self.nick = discord.ui.TextInput(label="Nick en Albion", default=roles_view.nick[:40], placeholder="Nombre exacto en el juego",
                                         required=True, max_length=40)
        self.add_item(self.nick)

    async def on_submit(self, interaction: discord.Interaction):
        value = (self.nick.value or "").strip()
        if not value:
            return await interaction.response.send_message("❌ El nick no puede quedar vacío.", ephemeral=True)
        self.roles_view.nick = value
        await interaction.response.edit_message(content=self.roles_view.render(), view=self.roles_view)


class RecruitTicketView(discord.ui.View):
    """Botones del ticket de reclutamiento: SOLO aceptar o rechazar."""
    interaction_check = RecruitView.interaction_check
    _get_applicant = RecruitView._get_applicant
    accept_player = RecruitView.accept_player
    reject_player = RecruitView.reject_player
    close_ticket = RecruitView.close_ticket

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="✔ Aceptar", style=discord.ButtonStyle.success, custom_id="recruit2_accept")
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        main = ""
        for emb in (getattr(interaction.message, "embeds", None) or []):
            for f in emb.fields:
                if f.name == RECRUIT_MAIN_FIELD:
                    main = f.value
        view = RecruitRolesView(self, interaction, _mrdb_recruit.parse_main(main))
        view.raw_main = main
        await view.sync_bomb()
        await interaction.response.send_message(view.render(), view=view, ephemeral=True)

    @discord.ui.button(label="❌ Rechazar", style=discord.ButtonStyle.secondary, custom_id="recruit2_reject")
    async def reject(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(RecruitRejectModal(self, interaction.message))


# ================== FOCO DONOR SYSTEM ==================
class FocoDonorModal(discord.ui.Modal, title="Foco Donor"):
    foco = discord.ui.TextInput(
        label="¿Cuánto foco tenés?",
        placeholder="Ej: 30000",
        required=True,
        max_length=40
    )
    t6 = discord.ui.TextInput(
        label="¿Qué ítems a T6 podés craftear?",
        placeholder="Ej: Hellion Jacket, Bloodletter, Cleric Robe",
        required=True,
        style=discord.TextStyle.paragraph,
        max_length=280
    )
    spec70 = discord.ui.TextInput(
        label="¿Qué ítems tenés con spec 70+?",
        placeholder="Ej: Hellion Jacket 100, Bloodletter 80",
        required=True,
        style=discord.TextStyle.paragraph,
        max_length=280
    )
    quiero = discord.ui.TextInput(
        label="¿Querés craftear algún ítem en específico?",
        placeholder="Opcional. Ej: Bloodletter",
        required=False,
        max_length=200
    )

    def __init__(self, opener: discord.Member):
        super().__init__(timeout=None)
        self.opener = opener

    async def on_submit(self, interaction: discord.Interaction):
        if interaction.guild is None or not isinstance(interaction.user, discord.Member):
            return await respond_ephemeral(interaction, "❌ Solo disponible en el servidor.")

        guild = interaction.guild
        user_id = interaction.user.id

        # Anti-duplicado (incluye reinicios)
        existing = find_open_foco_channel(guild, user_id)
        if existing is not None:
            return await respond_ephemeral(interaction, f"❌ Ya tenés un ticket de **Foco Donor** abierto: {existing.mention}")

        category = get_foco_category(guild)
        if category is None:
            return await respond_ephemeral(
                interaction,
                "❌ No encontré la categoría de tickets de Foco Donor. Avisale a un administrador."
            )

        # Crear canal
        display_name = interaction.user.display_name
        channel_name = safe_foco_channel_name(display_name)

        bot_member = guild.get_member(bot.user.id) if bot.user else None
        staff_role = guild.get_role(STAFF_ROLE_ID)

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True),
        }
        if staff_role:
            overwrites[staff_role] = discord.PermissionOverwrite(view_channel=True, send_messages=True)
        if bot_member:
            overwrites[bot_member] = discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True)

        # La persona que recibe el aviso tiene que poder ver el canal.
        notify_member = guild.get_member(FOCO_NOTIFY_USER_ID)
        if notify_member is None:
            try:
                notify_member = await guild.fetch_member(FOCO_NOTIFY_USER_ID)
            except Exception:
                notify_member = None
        if notify_member is not None:
            overwrites[notify_member] = discord.PermissionOverwrite(view_channel=True, send_messages=True)

        topic = make_foco_topic(user_id, str(self.foco.value), str(self.t6.value), str(self.spec70.value), str(self.quiero.value or ""))

        try:
            channel = await guild.create_text_channel(
                name=channel_name,
                category=category,
                overwrites=overwrites,
                topic=topic
            )
        except discord.Forbidden:
            return await respond_ephemeral(interaction, "❌ No tengo permisos para crear canales ni configurar sus permisos.")
        except Exception:
            return await respond_ephemeral(interaction, "❌ No pude crear el canal del ticket.")

        active_foco_tickets[user_id] = channel.id

        # Mensaje inicial en el canal
        embed = discord.Embed(
            title="💠 Foco Donor",
            description=(
                f"**Foco:** `{self.foco.value}`\n"
                f"**Ítems que puede craftear a T6:** `{self.t6.value}`\n"
                f"**Ítems con spec 70+:** `{self.spec70.value}`\n"
                f"**Ítem que quiere craftear:** `{self.quiero.value or '-'}`\n\n"
                "Un Staff va a revisar tu donación."
            ),
            color=discord.Color.blurple()
        )
        embed.set_footer(text="Smogg Foco Donor System")

        await channel.send(
            content=f"{interaction.user.mention} <@{FOCO_NOTIFY_USER_ID}>",
            embed=embed,
            view=FocoTicketActionView(),
            allowed_mentions=discord.AllowedMentions(users=True, roles=False, everyone=False),
        )

        await respond_ephemeral(interaction, f"✅ Ticket creado: {channel.mention}")

class FocoCloseModal(discord.ui.Modal, title="Cerrar donación de foco"):
    tiradas = discord.ui.TextInput(
        label="Tiradas de Wujupón a dar (0 = ninguna)",
        default="1",
        required=True,
        max_length=4
    )
    foco_donado = discord.ui.TextInput(
        label="Foco donado (para /stats)",
        placeholder="Ej: 30000 o 30k",
        required=True,
        max_length=20
    )

    def __init__(self, foco_default: Optional[int] = None):
        super().__init__()
        if foco_default is not None:
            self.foco_donado.default = str(foco_default)

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)

        ch = interaction.channel
        if not isinstance(ch, discord.TextChannel) or interaction.guild is None:
            return await respond_ephemeral(interaction, "❌ Este canal no es válido para esta acción.")

        try:
            n = int(str(self.tiradas.value).strip())
        except ValueError:
            return await respond_ephemeral(interaction, "❌ La cantidad de tiradas tiene que ser un número (0 o más).")
        if n < 0 or n > 1000:
            return await respond_ephemeral(interaction, "❌ La cantidad de tiradas tiene que estar entre 0 y 1000.")
        foco_amount = _foco_db.parse_amount(str(self.foco_donado.value))
        if foco_amount is None or foco_amount > _foco_db.MAX_AMOUNT:
            return await respond_ephemeral(interaction, "❌ El foco donado tiene que ser un número (ej: 30000 o 30k).")

        info = parse_foco_topic(ch.topic)
        uid = info.get("uid")
        foco = info.get("foco", "N/D")
        item = info.get("t6") or info.get("item", "N/D")
        if not uid:
            return await respond_ephemeral(interaction, "❌ No pude leer los datos del ticket.")

        member = interaction.guild.get_member(int(uid))
        if member is None:
            try:
                member = await interaction.guild.fetch_member(int(uid))
            except Exception:
                member = None

        # Tiradas de Wujupón (antes de borrar el canal: si falla, el ticket queda abierto)
        tiradas_txt = ""
        if n > 0 and member is not None:
            cog = bot.get_cog("WujuponCog")
            if cog is None:
                return await respond_ephemeral(interaction, "❌ El módulo de Wujupón no está cargado. No cerré el ticket.")
            try:
                import wujupon_db as _wdb
                after = await cog.run(_wdb.gift_spins, actor_id=interaction.user.id, user_id=member.id, count=n,
                                      request_key=f"foco:{ch.id}", reason="Donación de foco")
            except Exception as exc:
                traceback.print_exc()
                return await respond_ephemeral(interaction, f"❌ No pude dar las tiradas ({exc}). No cerré el ticket.")
            tiradas_txt = f" | 🎰 **{n}** tirada(s) de Wujupón (ahora tiene {after})"

        # Foco donado para /stats jugador (si falla, el ticket se cierra igual)
        if foco_amount > 0:
            try:
                await asyncio.to_thread(_foco_db.record, DB_PATH, int(uid), foco_amount, ch.id, interaction.user.id)
            except Exception:
                traceback.print_exc()

        if member:
            await send_foco_log(
                interaction.guild,
                f"✅ **FOCO DONADO (OK)** {member.mention} → **{foco_amount:,}** foco donado".replace(",", ".") +
                f" (en el ticket: {foco}) | Item: **{item}**{tiradas_txt}"
            )
            try:
                extra = f" Recibiste **{n}** tirada(s) de Wujupón 🎰" if tiradas_txt else ""
                await ch.send(f"✅ Donación aprobada. Gracias {member.mention} 💚{extra}")
            except Exception:
                pass
            active_foco_tickets.pop(member.id, None)

        try:
            await ch.delete(reason=f"Foco donor ticket cerrado exitoso por {interaction.user}")
        except Exception:
            pass

        await respond_ephemeral(interaction, f"✅ Ticket cerrado como exitoso.{' Tiradas entregadas: ' + str(n) if tiradas_txt else ''}")

class FocoTicketActionView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.guild is None or not isinstance(interaction.user, discord.Member):
            return False
        staff_role = interaction.guild.get_role(STAFF_ROLE_ID)
        if staff_role is None or staff_role not in interaction.user.roles:
            await respond_ephemeral(interaction, "❌ Solo **Staff** puede aceptar/rechazar donaciones.")
            return False
        return True

    @discord.ui.button(
        label="✅ Cerrar Exitoso",
        style=discord.ButtonStyle.success,
        custom_id="foco_ticket_success"
    )
    async def foco_success(self, interaction: discord.Interaction, button: discord.ui.Button):
        ch = interaction.channel
        if not isinstance(ch, discord.TextChannel) or interaction.guild is None:
            return await respond_ephemeral(interaction, "❌ Este canal no es válido para esta acción.")
        if not parse_foco_topic(ch.topic).get("uid"):
            return await respond_ephemeral(interaction, "❌ No pude leer los datos del ticket.")
        info = parse_foco_topic(getattr(interaction.channel, "topic", None))
        await interaction.response.send_modal(FocoCloseModal(_foco_db.parse_amount(info.get("foco"))))

    @discord.ui.button(
        label="❌ Rechazar Donación",
        style=discord.ButtonStyle.danger,
        custom_id="foco_ticket_reject"
    )
    async def foco_reject(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)

        ch = interaction.channel
        if not isinstance(ch, discord.TextChannel) or interaction.guild is None:
            return await respond_ephemeral(interaction, "❌ Este canal no es válido para esta acción.")

        info = parse_foco_topic(ch.topic)
        uid = info.get("uid")
        item = info.get("quiero") if info.get("quiero") not in (None, "", "-") else info.get("item", "ese ítem")

        if not uid:
            return await respond_ephemeral(interaction, "❌ No pude leer los datos del ticket.")

        member = interaction.guild.get_member(int(uid))
        if member is None:
            try:
                member = await interaction.guild.fetch_member(int(uid))
            except Exception:
                member = None

        if member:
            try:
                await member.send(
                    "❌ Donación rechazada.\n"
                    f"En este momento no necesitamos craftear **{item}**."
                )
            except Exception:
                pass

            try:
                await ch.send(f"❌ Donación rechazada. Le avisé por DM a {member.mention}.")
            except Exception:
                pass

            active_foco_tickets.pop(member.id, None)

        try:
            await ch.delete(reason=f"Foco donor ticket rechazado por {interaction.user}")
        except Exception:
            pass

        await respond_ephemeral(interaction, "✅ Ticket rechazado y cerrado.")

class FocoPanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="💠 Abrir Foco Donor",
        style=discord.ButtonStyle.success,
        custom_id="open_foco_donor"
    )
    async def open_foco(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.guild is None or not isinstance(interaction.user, discord.Member):
            return await respond_ephemeral(interaction, "❌ Solo disponible en el servidor.")

        user_id = interaction.user.id
        now = time.time()

        # Anti-spam cooldown
        if user_id in cooldowns and (now - cooldowns[user_id] < COOLDOWN_SECONDS):
            return await respond_ephemeral(interaction, "⏳ Esperá un momento antes de volver a intentar.")
        cooldowns[user_id] = now

        # Anti-duplicado (incluye reinicios)
        existing = find_open_foco_channel(interaction.guild, user_id)
        if existing is not None:
            return await respond_ephemeral(interaction, f"❌ Ya tenés un ticket de **Foco Donor** abierto: {existing.mention}")

        # Abrir modal con 4 preguntas antes de crear el canal
        try:
            await interaction.response.send_modal(FocoDonorModal(interaction.user))
        except Exception:
            return await respond_ephemeral(interaction, "❌ No pude abrir el formulario. Probá de nuevo.")

# Limpieza si borran el canal manualmente (por si acaso)
@bot.event
async def on_guild_channel_delete(channel: discord.abc.GuildChannel):
    try:
        if not isinstance(channel, discord.TextChannel) or not channel.topic:
            return

        # FOCO
        if channel.topic.startswith(f"{FOCO_TOPIC_PREFIX}|"):
            info = parse_foco_topic(channel.topic)
            uid = info.get("uid")
            if uid:
                active_foco_tickets.pop(int(uid), None)

        # RECRUIT
        if channel.topic.startswith(f"{RECRUIT_TOPIC_PREFIX}|"):
            info = parse_recruit_topic(channel.topic)
            uid = info.get("uid")
            if uid:
                active_applications.pop(int(uid), None)
                delete_ticket_image(int(uid))

    except Exception:
        pass

# ---------- PANEL VIEW (RECLUTAMIENTO) ----------
class PanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="⚡ Abrir Postulación", style=discord.ButtonStyle.success, custom_id="open_postulacion")
    async def open_application(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.guild is None:
            return

        user_id = interaction.user.id
        now = time.time()

        if user_id in active_applications:
            return await respond_ephemeral(interaction, "❌ Ya tenés una postulación activa.")

        left = await asyncio.to_thread(recruit_reject_cooldown_left, user_id)
        if left > 0:
            return await respond_ephemeral(interaction, f"⏳ Tu última postulación fue rechazada. Podés volver a postularte <t:{int(time.time() + left)}:R>.")

        last = recruit_cooldowns.get(user_id)
        if last is not None and now - last < RECRUIT_COOLDOWN_SECONDS:
            return await respond_ephemeral(interaction, f"⏳ Ya abriste una postulación hace poco. Podés volver a intentar <t:{int(last + RECRUIT_COOLDOWN_SECONDS)}:R>.")

        recruit_cooldowns[user_id] = now
        await interaction.response.send_modal(RecruitFormModal())


class RecruitFormModal(discord.ui.Modal, title="Postulación a Smogg"):
    nick = discord.ui.TextInput(label="Nick en Albion", placeholder="Tu nombre exacto en el juego", required=True, max_length=40)
    main = discord.ui.TextInput(label="Rol main", placeholder="Ej: Healer, Tank, DPS, Support, Battle Mount", required=True, max_length=60)
    otros = discord.ui.TextInput(label="Otros roles que sabés jugar", placeholder="Ej: Tank y Support (o «ninguno»)", required=True,
                                 style=discord.TextStyle.paragraph, max_length=300)
    horarios = discord.ui.TextInput(label="Horarios UTC en los que jugás", placeholder="Ej: 18:00 a 23:00 UTC", required=True, max_length=100)
    gremio = discord.ui.TextInput(label="Gremio anterior donde estuviste", placeholder="Nombre del gremio (o «ninguno»)", required=True,
                                  style=discord.TextStyle.paragraph, max_length=300)

    def __init__(self):
        super().__init__(timeout=None)

    async def on_submit(self, interaction: discord.Interaction):
        answers = {
            "nick": str(self.nick).strip(), "main": str(self.main).strip(), "otros": str(self.otros).strip(),
            "horarios": str(self.horarios).strip(), "gremio": str(self.gremio).strip(),
        }
        await interaction.response.send_message(
            "🌎 **¿En qué idioma hablás?** (por defecto: Español)", view=RecruitLangView(answers), ephemeral=True)

    async def on_error(self, interaction: discord.Interaction, error: Exception):
        traceback.print_exc()
        await respond_ephemeral(interaction, "❌ No pude procesar tu postulación. Probá de nuevo.")


class RecruitLangView(discord.ui.View):
    """Paso del formulario (efímero): idioma del postulante. Por defecto, Español."""
    def __init__(self, answers: dict):
        super().__init__(timeout=300)
        self.answers = answers

    async def _next(self, interaction: discord.Interaction, lang: str):
        self.answers["idioma"] = lang
        for b in self.children:
            b.disabled = True
        self.stop()
        try:
            await interaction.response.edit_message(content="🎥 Última pregunta: **¿podés grabar tus CTAs en la guild?**",
                                                    view=RecruitRecordView(self.answers))
        except Exception:
            pass

    @discord.ui.button(label="Español (por defecto)", style=discord.ButtonStyle.success, emoji="🇦🇷")
    async def es(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._next(interaction, "Español")

    @discord.ui.button(label="Português", style=discord.ButtonStyle.secondary, emoji="🇧🇷")
    async def pt(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._next(interaction, "Portugués")


class RecruitRecordView(discord.ui.View):
    """Paso final del formulario (efímero): al responder se crea el ticket."""
    def __init__(self, answers: dict):
        super().__init__(timeout=300)
        self.answers = answers

    @discord.ui.button(label="Sí, puedo grabar", style=discord.ButtonStyle.success, emoji="✅")
    async def yes(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._create(interaction, True)

    @discord.ui.button(label="No puedo grabar", style=discord.ButtonStyle.secondary, emoji="🚫")
    async def no(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._create(interaction, False)

    async def _create(self, interaction: discord.Interaction, can_record: bool):
        for b in self.children:
            b.disabled = True
        self.stop()
        try:
            await interaction.response.edit_message(content="👥 **¿Tenés amigos en la guild?** (por defecto: No)",
                                                    view=RecruitFriendsView(self.answers, can_record))
        except Exception:
            pass


class RecruitFriendsModal(discord.ui.Modal, title="Amigos en la guild"):
    quienes = discord.ui.TextInput(label="¿Quiénes? (nicks en Albion)", placeholder="Ej: Juan, Pedro", required=False, max_length=300)

    def __init__(self, view: "RecruitFriendsView"):
        super().__init__(timeout=300)
        self.friends_view = view

    async def on_submit(self, interaction: discord.Interaction):
        names = str(self.quienes).strip()
        await self.friends_view.finish(interaction, f"Sí: {names}" if names else "Sí")

    async def on_error(self, interaction: discord.Interaction, error: Exception):
        traceback.print_exc()
        await respond_ephemeral(interaction, "❌ No pude procesar tu postulación. Probá de nuevo.")


class RecruitFriendsView(discord.ui.View):
    """Último paso (efímero): ¿tenés amigos en la guild? Por defecto, No."""
    def __init__(self, answers: dict, can_record: bool):
        super().__init__(timeout=300)
        self.answers = answers
        self.can_record = can_record

    async def finish(self, interaction: discord.Interaction, amigos: str):
        self.answers["amigos"] = amigos
        for b in self.children:
            b.disabled = True
        self.stop()
        try:
            await interaction.response.edit_message(content="⏳ Creando tu postulación…", view=self)
        except Exception:
            pass
        await create_recruit_ticket(interaction, self.answers, self.can_record)

    @discord.ui.button(label="No tengo (por defecto)", style=discord.ButtonStyle.success, emoji="🙅")
    async def no(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.finish(interaction, "No")

    @discord.ui.button(label="Sí, tengo", style=discord.ButtonStyle.secondary, emoji="👥")
    async def yes(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(RecruitFriendsModal(self))


async def create_recruit_ticket(interaction: discord.Interaction, answers: dict, can_record: bool):
    async def say(text: str):
        try:
            await interaction.edit_original_response(content=text, view=None)
        except Exception:
            try:
                await interaction.followup.send(text, ephemeral=True)
            except Exception:
                pass

    guild = interaction.guild
    user = interaction.user
    if guild is None:
        return
    if user.id in active_applications:
        return await say("❌ Ya tenés una postulación activa.")

    category = discord.utils.get(guild.categories, id=CATEGORY_ID)
    recruiter_role = guild.get_role(RECRUITER_ROLE_ID)
    if category is None:
        return await say("❌ No encontré la categoría de postulaciones. Avisale a un administrador.")
    if recruiter_role is None:
        return await say("❌ No encontré el rol de reclutador. Avisale a un administrador.")

    bot_member = guild.get_member(bot.user.id) if bot.user else None
    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        user: discord.PermissionOverwrite(view_channel=True, send_messages=True, attach_files=True, embed_links=True, read_message_history=True),
        recruiter_role: discord.PermissionOverwrite(view_channel=True, send_messages=True),
    }
    council_role = guild.get_role(COUNCIL_ROLE_ID)
    if council_role is not None:
        overwrites[council_role] = discord.PermissionOverwrite(view_channel=True, send_messages=True)
    if bot_member:
        overwrites[bot_member] = discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True)

    channel = await guild.create_text_channel(
        name=safe_channel_name(user.name, user.id), category=category, overwrites=overwrites, topic=make_recruit_topic(user.id))
    active_applications[user.id] = channel.id

    data = discord.Embed(title=RECRUIT_DATA_TITLE, color=discord.Color.gold())
    data.add_field(name=RECRUIT_NICK_FIELD, value=answers["nick"][:1000] or "—", inline=True)
    data.add_field(name=RECRUIT_MAIN_FIELD, value=answers["main"][:1000] or "—", inline=True)
    data.add_field(name="🎭 Otros roles que sabe jugar", value=answers["otros"][:1000] or "—", inline=False)
    data.add_field(name="🕒 Horarios (UTC)", value=answers["horarios"][:1000] or "—", inline=False)
    data.add_field(name="📜 Gremio anterior", value=answers["gremio"][:1000] or "—", inline=False)
    data.add_field(name="🎥 ¿Puede grabar sus CTAs?", value="✅ Sí" if can_record else "🚫 No", inline=True)
    data.add_field(name="🌎 Idioma", value=(answers.get("idioma") or "Español")[:100], inline=True)
    data.add_field(name="👥 Amigos en la guild", value=(answers.get("amigos") or "No")[:1000], inline=True)
    data.set_footer(text=f"Postulante: {user} · Aceptar / Rechazar / Cerrar: solo reclutadores")

    pedido = discord.Embed(
        title="⚔️ Reclutamiento Smogg",
        description=(
            f"{user.mention}, para que un reclutador pueda evaluarte **subí en este canal**:\n\n"
            "📸 **Foto (captura) de tu perfil de Albion**\n"
            "🎥 **VODs jugando** el rol con el que postulás (links de YouTube/Twitch o los videos)\n\n"
            "Un reclutador revisará tu postulación."
        ),
        color=discord.Color.gold(),
    )
    bl_embeds, bl_by = [], []
    try:                                      # blacklist: se avisa en el ticket (visible para todos) pero el ticket se abre igual
        import blacklist as _bl, blacklist_db as _bldb
        bl_matches = await asyncio.to_thread(_bldb.find_matches, DB_PATH, user.id, [answers.get("nick") or ""])
        if bl_matches:
            bl_embeds = [_bl.ticket_warning_embed(bl_matches)]
            bl_by = list(dict.fromkeys(int(r["added_by"]) for r in bl_matches))
            await send_log(guild, f"⛔ **POSTULANTE EN BLACKLIST** {user} → {channel.mention} · blacklisteado por "
                                  + ", ".join(f"<@{u}>" for u in bl_by))
    except Exception:
        traceback.print_exc()
    ex_cog, ex_matches = bot.get_cog("ExMembersCog"), []
    try:                                      # ex-miembro: se marca en el ticket que quiere volver a entrar
        if ex_cog is not None:
            ex_matches = await ex_cog.ticket_matches(user.id, answers.get("nick") or "")
            if ex_matches:
                import exmiembros as _exm
                bl_embeds.append(_exm.ticket_embed(ex_matches))
                await send_log(guild, f"🔁 **EX-MIEMBRO QUIERE VOLVER** {user} → {channel.mention}")
    except Exception:
        traceback.print_exc()
    await channel.send(
        content=f"{user.mention} {recruiter_role.mention}"
                + (f"\n⛔ Blacklisteado por " + ", ".join(f"<@{u}>" for u in bl_by) if bl_by else ""),
        embeds=bl_embeds + [pedido, data],
        view=RecruitTicketView(),
        allowed_mentions=discord.AllowedMentions(users=[user] + [discord.Object(id=u) for u in bl_by], roles=[recruiter_role], everyone=False),
    )
    if ex_matches:
        try:
            await ex_cog.post_ticket_question(channel, user, ex_matches)
        except Exception:
            traceback.print_exc()
    await send_log(guild, f"📥 **NUEVA POSTULACIÓN** {user} → {channel.mention}")
    await say(f"✅ Postulación creada: {channel.mention}")

# ---------- COMANDO PANEL (RECLUTAMIENTO) ----------
@bot.command()
@commands.has_permissions(administrator=True)
async def panel(ctx: commands.Context):
    embed = discord.Embed(
        title="⚔️ Smogg Reclutamiento",
        description="Presioná el botón para abrir tu **postulación oficial**.",
        color=discord.Color.orange()
    )
    embed.set_footer(text="Albion Online Recruitment System")
    await ctx.send(embed=embed, view=PanelView())

# ---------- COMANDO PANEL (FOCO DONOR) NUEVO ----------
@bot.command(name="panel_foco")
@commands.has_permissions(administrator=True)
async def panel_foco(ctx: commands.Context):
    embed = discord.Embed(
        title="Foco Donor",
        description=FOCO_PANEL_DESC,
        color=discord.Color.blurple()
    )
    embed.set_footer(text="Smogg Foco Donor System")
    await ctx.send(embed=embed, view=FocoPanelView())


async def _publish_admin_panel(interaction: discord.Interaction, embed: discord.Embed, view: discord.ui.View):
    """Versión slash de !panel / !panel_foco: solo administradores; el panel se publica en el canal actual."""
    if interaction.guild is None or not isinstance(interaction.user, discord.Member) or not interaction.user.guild_permissions.administrator:
        return await respond_ephemeral(interaction, "❌ Este comando es solo para administradores.")
    channel = interaction.channel
    if channel is None or not hasattr(channel, "send"):
        return await respond_ephemeral(interaction, "❌ No puedo publicar en este canal.")
    try:
        await channel.send(embed=embed, view=view)
    except (discord.Forbidden, discord.HTTPException) as exc:
        return await respond_ephemeral(interaction, f"❌ No pude publicar el panel: {exc}")
    await respond_ephemeral(interaction, "✅ Panel publicado.")


async def panel_slash(interaction: discord.Interaction):         # se usa desde /panel reclutamiento (panels.py)
    embed = discord.Embed(
        title="⚔️ Smogg Reclutamiento",
        description="Presioná el botón para abrir tu **postulación oficial**.",
        color=discord.Color.orange()
    )
    embed.set_footer(text="Albion Online Recruitment System")
    await _publish_admin_panel(interaction, embed, PanelView())


async def panel_foco_slash(interaction: discord.Interaction):    # se usa desde /panel foco (panels.py)
    embed = discord.Embed(
        title="Foco Donor",
        description=FOCO_PANEL_DESC,
        color=discord.Color.blurple()
    )
    embed.set_footer(text="Smogg Foco Donor System")
    await _publish_admin_panel(interaction, embed, FocoPanelView())


# /panel reclutamiento y /panel foco viven en el grupo /panel (panels.py); acá solo se registran sus funciones
bot.panel_handlers = {"reclutamiento": panel_slash, "foco": panel_foco_slash}


def cta_wujupon_open_runs(guild_id: int) -> list:
    """CTA abiertas (para la carta «Staff a tu elección»): [(id, título)]."""
    rows = db_fetchall("SELECT * FROM cta_runs WHERE guild_id=? AND status='open' AND final_state IS NULL ORDER BY closes_at", (guild_id,))
    return [(int(r["id"]), cta_run_title(dict(r))) for r in rows]


def cta_wujupon_slot(run_id: int, number: int):
    """(clave, texto) de la posición `number` de una CTA abierta, o None si no existe."""
    run = cta_run_get(run_id)
    if not run or run["status"] != "open":
        return None
    slot = cta_slot_by_number(json.loads(run["snapshot_json"])["slots"], number)
    if slot is None:
        return None
    return cta_slot_key(slot), f"posición {number} · {slot['role_name']} (Party {slot['party_no']})"


def cta_wujupon_assign(run_id: int, target_id: int, slot_key: str, actor_id: int):
    code, extra = cta_staff_assign(run_id, target_id, slot_key, actor_id)
    if code in ("assigned", "moved"):
        run = cta_run_get(run_id)
        cta_audit(int(run["guild_id"]), actor_id, "wujupon_staff_card", run_id, f"{slot_key}; member={target_id}")
        cta_request_board_refresh(run_id)
    return code, extra


bot.cta_hooks = {"open_runs": cta_wujupon_open_runs, "slot": cta_wujupon_slot, "assign": cta_wujupon_assign}


# ============================================================
# FUNCIONES AUXILIARES
# ============================================================

def normalizar_nombre(nombre: str) -> str:
    """
    Normaliza un nombre para comparar ignorando MAYÚSCULAS/minúsculas.

    NO elimina:
    - espacios
    - guiones
    - números
    - símbolos
    - caracteres especiales

    Ejemplos:

    Carlos == carlos       -> True
    CARLOS == Carlos       -> True
    Carlos123 == Carlos    -> False
    Carlitos == Carlos     -> False
    """

    return nombre.casefold()


def extraer_ids(texto: str) -> list[str]:
    """
    Acepta:

    1461052597
    1461052597,1461051559,1461048629

    https://albionbb.com/battles/1461052597

    https://albionbb.com/battles/multi?ids=1461052597,1461051559,1461048629

    y devuelve únicamente los IDs.
    """

    texto = texto.strip()

    # Si es una URL con ?ids=
    match = re.search(r"[?&]ids=([^&\s]+)", texto, re.IGNORECASE)

    if match:
        texto = match.group(1)

    # Extraer todos los números
    ids = re.findall(r"\d+", texto)

    # Eliminar duplicados manteniendo el orden
    resultado = []

    for battle_id in ids:
        if battle_id not in resultado:
            resultado.append(battle_id)

    return resultado


async def obtener_jugadores_batalla_albion(
    session: aiohttp.ClientSession,
    battle_id: str,
) -> list[dict[str, str]]:
    """
    Obtiene los participantes de UNA batalla desde el endpoint de detalle
    de AlbionBB: /battles/{id}.

    AlbionBB puede cambiar ligeramente la estructura JSON, por eso el
    extractor acepta las variantes habituales de Name/GuildName/Guild.
    """
    url = f"{ALBIONBB_BATTLE_URL}/{battle_id}"

    async with session.get(url) as response:
        if response.status != 200:
            raise RuntimeError(
                f"AlbionBB batalla {battle_id}: HTTP {response.status}"
            )
        data = await response.json(content_type=None)

    encontrados: dict[tuple[str, str], dict[str, str]] = {}

    def extraer(obj):
        if isinstance(obj, dict):
            nombre = obj.get("Name") or obj.get("name")

            guild_name = obj.get("GuildName") or obj.get("guildName")
            guild_obj = obj.get("Guild") or obj.get("guild")

            if not guild_name and isinstance(guild_obj, dict):
                guild_name = guild_obj.get("Name") or guild_obj.get("name")
            elif not guild_name and isinstance(guild_obj, str):
                guild_name = guild_obj

            if isinstance(nombre, str) and isinstance(guild_name, str) and guild_name.strip():
                clave = (normalizar_nombre(nombre), normalizar_nombre(guild_name))
                encontrados.setdefault(
                    clave,
                    {"name": nombre, "guild": guild_name}
                )

            for value in obj.values():
                extraer(value)

        elif isinstance(obj, list):
            for value in obj:
                extraer(value)

    extraer(data)
    return list(encontrados.values())


async def obtener_jugadores_albion(
    battle_ids: list[str],
) -> dict[str, dict[str, str]]:
    """
    Obtiene los participantes de todas las batallas solicitadas.

    Primero usa /battles/{id}, que es la fuente adecuada para obtener la
    tabla de participantes de una batalla. Si una batalla no devuelve
    participantes, usa /battles/kills como respaldo.

    El resultado se indexa por nombre normalizado y elimina duplicados.
    """
    timeout = aiohttp.ClientTimeout(total=45)
    jugadores: dict[str, dict[str, str]] = {}

    async with aiohttp.ClientSession(timeout=timeout) as session:
        for battle_id in battle_ids:
            try:
                participantes = await obtener_jugadores_batalla_albion(
                    session, battle_id
                )
            except Exception as error:
                print(f"⚠️ Error obteniendo detalle de batalla {battle_id}: {error}")
                participantes = []

            for jugador in participantes:
                clave = normalizar_nombre(jugador["name"])
                jugadores.setdefault(clave, jugador)

        # Fallback: si el detalle no entregó jugadores, intentamos el endpoint
        # de kills para no dejar el comando inutilizable ante cambios de API.
        if not jugadores:
            ids = ",".join(battle_ids)
            async with session.get(ALBIONBB_KILLS_URL, params={"ids": ids}) as response:
                if response.status != 200:
                    raise RuntimeError(
                        f"AlbionBB fallback kills: HTTP {response.status}"
                    )
                data = await response.json(content_type=None)

            if not isinstance(data, list):
                raise RuntimeError("La respuesta de AlbionBB no tiene el formato esperado.")

            def agregar_participante(jugador):
                if not isinstance(jugador, dict):
                    return

                nombre = jugador.get("Name") or jugador.get("name")
                guild = jugador.get("GuildName") or jugador.get("guildName")

                if not nombre or not guild:
                    return

                clave = normalizar_nombre(nombre)
                jugadores.setdefault(
                    clave,
                    {"name": nombre, "guild": guild}
                )

            for evento in data:
                agregar_participante(evento.get("Killer", {}))
                agregar_participante(evento.get("Victim", {}))
                for participante in evento.get("Participants", []) or []:
                    agregar_participante(participante)
                for participante in evento.get("GroupMembers", []) or []:
                    agregar_participante(participante)

    return jugadores


# ============================================================
# MATCHING DISCORD
# ============================================================

def construir_indice_discord(
    guild: discord.Guild
) -> dict[str, list[discord.Member]]:

    """
    Construye un índice:

    nombre -> miembros Discord

    Busca tanto:
    - nickname/apodo
    - username

    Todo comparado ignorando mayúsculas.
    """

    indice = {}

    for member in guild.members:

        # ----------------------------------------------------
        # Username
        # ----------------------------------------------------

        username = normalizar_nombre(member.name)

        indice.setdefault(username, [])
        indice[username].append(member)

        # ----------------------------------------------------
        # Nickname / apodo
        # ----------------------------------------------------

        if member.nick:

            nickname = normalizar_nombre(member.nick)

            indice.setdefault(nickname, [])
            indice[nickname].append(member)

    return indice


# ============================================================
# SLASH COMMAND: ROL DESDE ALBIONBB
# ============================================================

@bot.tree.command(
    name="rolalbion",
    description="Crea un rol y lo asigna a participantes de AlbionBB.",
    guild=GUILD_OBJ,
)
@app_commands.describe(
    ids="IDs o link de AlbionBB. Ej: 1461052597,1461051559,1461048629",
    guild="Nombre exacto de la guild de Albion. Ej: Smogg",
    rol="Nombre del rol que se creará. Ej: Smogg ZvZ"
)
async def rolalbion(
    interaction: discord.Interaction,
    ids: str,
    guild: str,
    rol: str,
):
    """Crea un rol y lo asigna mediante coincidencia exacta de nombres."""
    await interaction.response.defer(ephemeral=True)

    if interaction.guild is None or not isinstance(interaction.user, discord.Member):
        return await interaction.followup.send(
            "❌ Este comando solo puede usarse dentro del servidor.",
            ephemeral=True,
        )

    if not interaction.user.guild_permissions.manage_roles:
        return await interaction.followup.send(
            "❌ Necesitás el permiso **Gestionar roles** para usar este comando.",
            ephemeral=True,
        )

    battle_ids = extraer_ids(ids)
    if not battle_ids:
        return await interaction.followup.send(
            "❌ No encontré ningún ID de batalla.\n\n"
            "Ejemplo:\n"
            "`/rolalbion ids:1461052597,1461051559,1461048629 guild:Smogg rol:Smogg ZvZ`",
            ephemeral=True,
        )

    if len(battle_ids) > 50:
        return await interaction.followup.send(
            "❌ Podés consultar como máximo 50 batallas por comando.",
            ephemeral=True,
        )

    guild_name = guild.strip()
    role_name = rol.strip()
    if not guild_name or not role_name:
        return await interaction.followup.send(
            "❌ La guild y el nombre del rol no pueden estar vacíos.",
            ephemeral=True,
        )

    # Obtener participantes reales de las batallas.
    try:
        jugadores = await obtener_jugadores_albion(battle_ids)
    except Exception as error:
        print(f"❌ /rolalbion AlbionBB: {error!r}")
        return await interaction.followup.send(
            "❌ No pude obtener los participantes de AlbionBB.\n"
            "Revisá los IDs y que AlbionBB esté disponible.",
            ephemeral=True,
        )

    guild_key = normalizar_nombre(guild_name)
    jugadores_guild = []

    for datos in jugadores.values():
        if normalizar_nombre(datos["guild"]) == guild_key:
            jugadores_guild.append(datos["name"])

    # Deduplicar jugadores que aparecieron en varias batallas.
    jugadores_guild = list(dict.fromkeys(jugadores_guild))

    if not jugadores_guild:
        return await interaction.followup.send(
            f"❌ No encontré participantes de **{guild_name}** en las "
            f"{len(battle_ids)} batallas consultadas.",
            ephemeral=True,
        )

    # Discord necesita la lista de miembros para poder comparar apodos.
    try:
        await interaction.guild.chunk(cache=True)
    except Exception:
        pass

    indice_discord: dict[str, dict[int, discord.Member]] = {}

    for member in interaction.guild.members:
        # Username actual de Discord.
        username_key = normalizar_nombre(member.name)
        indice_discord.setdefault(username_key, {})[member.id] = member

        # Apodo dentro del servidor.
        if member.nick:
            nickname_key = normalizar_nombre(member.nick)
            indice_discord.setdefault(nickname_key, {})[member.id] = member

    encontrados: list[tuple[str, discord.Member]] = []
    no_encontrados: list[str] = []
    ambiguos: list[tuple[str, list[discord.Member]]] = []

    for jugador in jugadores_guild:
        candidatos = list(indice_discord.get(normalizar_nombre(jugador), {}).values())

        if len(candidatos) == 0:
            no_encontrados.append(jugador)
        elif len(candidatos) == 1:
            encontrados.append((jugador, candidatos[0]))
        else:
            ambiguos.append((jugador, candidatos))

    # Crear o reutilizar el rol.
    role = discord.utils.get(interaction.guild.roles, name=role_name)

    if role is None:
        try:
            role = await interaction.guild.create_role(
                name=role_name,
                reason=f"Creado por /rolalbion para la guild {guild_name}",
            )
        except discord.Forbidden:
            return await interaction.followup.send(
                "❌ No puedo crear roles. Necesito **Gestionar roles**.",
                ephemeral=True,
            )
        except discord.HTTPException as error:
            return await interaction.followup.send(
                f"❌ Discord rechazó la creación del rol: `{error}`",
                ephemeral=True,
            )

    bot_member = interaction.guild.me
    if bot_member is None or role >= bot_member.top_role:
        return await interaction.followup.send(
            "❌ El rol está por encima o al mismo nivel que el rol del bot.\n"
            "Mové el rol del bot por encima del rol que querés asignar.",
            ephemeral=True,
        )

    asignados = []
    ya_tenian = []
    errores = []

    for jugador, member in encontrados:
        try:
            if role in member.roles:
                ya_tenian.append((jugador, member))
            else:
                await member.add_roles(
                    role,
                    reason=f"Participación AlbionBB - {guild_name}",
                )
                asignados.append((jugador, member))
        except discord.Forbidden:
            errores.append((jugador, member))
        except discord.HTTPException as error:
            print(f"⚠️ Error asignando {role_name} a {member}: {error}")
            errores.append((jugador, member))

    # Resultado compacto. Los detalles se mandan en mensajes efímeros separados
    # para no superar el límite de 2000 caracteres de Discord.
    resumen = (
        "## ⚔️ Rol AlbionBB\n"
        f"**Guild:** `{guild_name}`\n"
        f"**Batallas:** `{len(battle_ids)}`\n"
        f"**Jugadores de la guild:** `{len(jugadores_guild)}`\n"
        f"**Encontrados:** `{len(encontrados)}`\n"
        f"**Asignados ahora:** `{len(asignados)}`\n"
        f"**Ya tenían el rol:** `{len(ya_tenian)}`\n"
        f"**No encontrados:** `{len(no_encontrados)}`\n"
        f"**Ambiguos:** `{len(ambiguos)}`\n"
        f"**Errores:** `{len(errores)}`\n\n"
        f"**Rol:** {role.mention}"
    )

    await interaction.followup.send(
        resumen,
        ephemeral=True,
        allowed_mentions=discord.AllowedMentions(roles=True),
    )

    detalles: list[str] = []
    detalles.extend(f"✓ `{j}` → {m.display_name}" for j, m in asignados)
    detalles.extend(f"↪ `{j}` → {m.display_name} (ya lo tenía)" for j, m in ya_tenian)
    detalles.extend(f"✗ `{j}` → NO ENCONTRADO" for j in no_encontrados)
    detalles.extend(
        f"⚠ `{j}` → {', '.join(m.display_name for m in miembros)}"
        for j, miembros in ambiguos
    )
    detalles.extend(f"🚫 `{j}` → {m.display_name} (sin permisos)" for j, m in errores)

    if detalles:
        for inicio in range(0, len(detalles), 25):
            bloque = "\n".join(detalles[inicio:inicio + 25])
            await interaction.followup.send(
                bloque,
                ephemeral=True,
                allowed_mentions=discord.AllowedMentions.none(),
            )

async def albion_participantes_para_split(guild: discord.Guild, texto: str, guild_name: str) -> dict:
    """Misma búsqueda que /rolalbion (AlbionBB + coincidencia exacta de nombre/apodo), pero solo devuelve el resultado.
    Lo usa el botón «Agregar killboard» del panel de edición de /split."""
    battle_ids = extraer_ids(texto)
    if not battle_ids:
        return {"error": "No encontré ningún ID de batalla en ese link."}
    if len(battle_ids) > 50:
        return {"error": "Podés consultar como máximo 50 batallas por vez."}
    jugadores = await obtener_jugadores_albion(battle_ids)
    clave = normalizar_nombre(guild_name)
    nombres = list(dict.fromkeys(d["name"] for d in jugadores.values() if normalizar_nombre(d["guild"]) == clave))
    if not nombres:
        return {"error": f"No encontré participantes de **{guild_name}** en las {len(battle_ids)} batalla(s) consultadas."}
    try:
        await guild.chunk(cache=True)
    except Exception:
        pass
    indice: dict[str, dict[int, discord.Member]] = {}
    for member in guild.members:
        if member.bot:
            continue
        indice.setdefault(normalizar_nombre(member.name), {})[member.id] = member
        if member.nick:
            indice.setdefault(normalizar_nombre(member.nick), {})[member.id] = member
    found, not_found, ambiguous = [], [], []
    for nombre in nombres:
        cands = list(indice.get(normalizar_nombre(nombre), {}).values())
        if not cands:
            not_found.append(nombre)
        elif len(cands) == 1:
            found.append((nombre, cands[0]))
        else:
            ambiguous.append((nombre, cands))
    return {"battles": len(battle_ids), "players": nombres, "found": found, "not_found": not_found, "ambiguous": ambiguous}


try:
    import splits as _splits_mod
    _splits_mod.set_albion_lookup(albion_participantes_para_split)
except Exception as _exc:                         # si splits.py no está, el resto del bot sigue funcionando
    print(f"⚠️ No pude conectar AlbionBB con los splits: {_exc!r}")

# ============================================================
# TAB SELL / CALCULAR SPLIT
# ============================================================
SPLIT_PANEL_CHANNEL_ID = 1557432820257923183
bs.register("split_panel", "Panel de venta de tabs (/tabsell)", SPLIT_PANEL_CHANNEL_ID, "")
SPLIT_LOG_CHANNEL_ID = 1557434386775932969
bs.register("split_log", "Registro de ventas de tabs (/tabsell)", SPLIT_LOG_CHANNEL_ID, "")
SPLIT_SELLER_ROLE_IDS = {STAFF_ROLE_ID, COUNCIL_ROLE_ID}
SPLIT_PING_ROLE_ID = 1468314531825713338
SPLIT_DEFAULT_DISCOUNT = 15.0

split_log_ids: dict[int, int] = {}   # panel_message_id -> log_message_id
split_locks: dict[int, asyncio.Lock] = {}


def fmt_num(n: float) -> str:
    """1234567.0 -> '1,234,567' | 15.5 -> '15.5'"""
    if float(n).is_integer():
        return f"{int(n):,}"
    return f"{n:,.2f}".rstrip("0").rstrip(".")


def build_split_log(
    panel_url: str, city: str, tab: str, creator_id: int,
    total: float, reparacion: float, pct: float, tax: float, precio_venta: float,
) -> str:
    return (
        f"Link al mensaje: {panel_url}\n"
        f"City: {city}\n"
        f"Nombre tab: {tab}\n"
        f"Creador de la tab: <@{creator_id}>\n"
        f"Vendedor: \n"
        f"Comprador: \n"
        f"Total: {fmt_num(total)}\n"
        f"Reparacion: {fmt_num(reparacion)}\n"
        f"Tax venta: {fmt_num(pct)}% ({fmt_num(tax)})\n"
        f"Precio de venta: {fmt_num(precio_venta)}"
    )


async def _get_channel(guild: discord.Guild, channel_id: int):
    ch = guild.get_channel(channel_id)
    if ch is None:
        try:
            ch = await guild.fetch_channel(channel_id)
        except Exception:
            return None
    return ch


async def find_split_log_message(guild: discord.Guild, panel_msg: discord.Message) -> Optional[discord.Message]:
    log_ch = await _get_channel(guild, bs.get("split_log"))
    if not isinstance(log_ch, discord.TextChannel):
        return None

    log_id = split_log_ids.get(panel_msg.id)
    if log_id:
        try:
            return await log_ch.fetch_message(log_id)
        except Exception:
            pass

    # Fallback (por si el bot reinició): buscar por el link del panel
    needle = f"Link al mensaje: {panel_msg.jump_url}"
    try:
        async for m in log_ch.history(limit=500):
            if m.author.id == bot.user.id and m.content.startswith(needle):
                save_split_log_mapping(panel_msg.id, m.id)
                return m
    except Exception:
        pass
    return None


class SplitBuyerModal(discord.ui.Modal, title="Marcar tab como vendido"):
    comprador = discord.ui.TextInput(
        label="¿A quién se lo vendiste?",
        placeholder="Nombre del comprador",
        min_length=1,
        max_length=100,
        required=True,
    )

    def __init__(self, panel_msg: discord.Message):
        super().__init__()
        self.panel_msg = panel_msg

    async def on_submit(self, interaction: discord.Interaction):
        guild = interaction.guild
        buyer = self.comprador.value.strip()
        if not buyer:
            return await respond_ephemeral(interaction, "❌ Tenés que indicar el comprador.")

        await interaction.response.defer(ephemeral=True)
        lock = split_locks.setdefault(self.panel_msg.id, asyncio.Lock())

        async with lock:
            # Releer el panel para saber si alguien ya lo vendió
            try:
                panel = await self.panel_msg.channel.fetch_message(self.panel_msg.id)
            except Exception:
                return await interaction.followup.send("❌ No pude leer el panel.", ephemeral=True)

            if "Vendido por" in (panel.content or ""):
                return await interaction.followup.send("❌ Este tab ya fue marcado como vendido.", ephemeral=True)

            log_msg = await find_split_log_message(guild, panel)
            if log_msg is None:
                return await interaction.followup.send("❌ No encontré el registro de este tab en el canal de logs.", ephemeral=True)

            # Editar log: completar Vendedor y Comprador
            new_content = re.sub(
                r"^Vendedor:.*$", lambda _m: f"Vendedor: {interaction.user.mention}",
                log_msg.content, count=1, flags=re.MULTILINE,
            )
            new_content = re.sub(
                r"^Comprador:.*$", lambda _m: f"Comprador: {buyer}",
                new_content, count=1, flags=re.MULTILINE,
            )
            try:
                await log_msg.edit(content=new_content, allowed_mentions=discord.AllowedMentions.none())
            except Exception:
                return await interaction.followup.send("❌ No pude editar el registro.", ephemeral=True)

            # Editar panel: marcar vendido, agregar comprador y deshabilitar botón
            try:
                await panel.edit(
                    content=(
                        f"{panel.content}\n\n"
                        f"✅ **Vendido por** {interaction.user.display_name}\n"
                        f"Vendido a: {buyer}"
                    ),
                    view=SplitSoldView(disabled=True),
                    allowed_mentions=discord.AllowedMentions.none(),
                )
            except Exception:
                pass

        await interaction.followup.send("✅ Registrado como vendido.", ephemeral=True)

    async def on_error(self, interaction: discord.Interaction, error: Exception):
        try:
            await respond_ephemeral(interaction, "❌ Ocurrió un error al registrar la venta.")
        except Exception:
            pass


class SplitSoldView(discord.ui.View):
    def __init__(self, disabled: bool = False):
        super().__init__(timeout=None)
        if disabled:
            for child in self.children:
                child.disabled = True

    @discord.ui.button(label="💰 Vendido", style=discord.ButtonStyle.success, custom_id="split_sold_btn")
    async def sold(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.guild is None or not isinstance(interaction.user, discord.Member):
            return await respond_ephemeral(interaction, "❌ Solo disponible en el servidor.")

        user_role_ids = {r.id for r in interaction.user.roles}
        if not (user_role_ids & SPLIT_SELLER_ROLE_IDS):
            return await respond_ephemeral(interaction, "❌ No tenés permiso para marcar este tab como vendido.")

        msg = interaction.message
        if msg is None:
            return await respond_ephemeral(interaction, "❌ No pude leer el panel.")

        if "Vendido por" in (msg.content or ""):
            return await respond_ephemeral(interaction, "❌ Este tab ya fue marcado como vendido.")

        await interaction.response.send_modal(SplitBuyerModal(msg))


@bot.tree.command(
    name="tabsell",
    description="Calcula el precio de venta de un tab y crea el panel.",
    guild=GUILD_OBJ,
)
@app_commands.describe(
    nombre_tab="Nombre del tab",
    city="Ciudad donde se vende",
    total="Total",
    reparacion="Costo de reparación",
    descuento="Porcentaje de tax de venta (opcional, por defecto 15)",
)
async def tabsell(
    interaction: discord.Interaction,
    nombre_tab: str,
    city: str,
    total: float,
    reparacion: float,
    descuento: Optional[app_commands.Range[float, 0, 100]] = None,
):
    if not is_council_or_admin(interaction.user):
        return await interaction.response.send_message("❌ Solo el **Council** y los administradores pueden usar `/tabsell`.", ephemeral=True)
    if interaction.guild is None:
        return await respond_ephemeral(interaction, "❌ Solo disponible en el servidor.")

    await interaction.response.defer(ephemeral=True)

    panel_ch = await _get_channel(interaction.guild, bs.get("split_panel"))
    if not isinstance(panel_ch, discord.TextChannel):
        return await interaction.followup.send("❌ No encontré el canal de paneles.", ephemeral=True)

    log_ch = await _get_channel(interaction.guild, bs.get("split_log"))
    if not isinstance(log_ch, discord.TextChannel):
        return await interaction.followup.send("❌ No encontré el canal de logs.", ephemeral=True)

    nombre_tab = nombre_tab.strip()
    city = city.strip()
    pct = SPLIT_DEFAULT_DISCOUNT if descuento is None else descuento

    tax = round(total * pct / 100)
    precio_venta = round(total - tax - reparacion)

    content = (
        f"<@&{SPLIT_PING_ROLE_ID}>\n"
        "Tab Sell\n"
        f"Nombre tab: {nombre_tab}\n"
        f"City: {city}\n"
        f"Precio de venta (-{fmt_num(pct)}%): {fmt_num(precio_venta)}"
    )

    try:
        panel_msg = await panel_ch.send(
            content,
            view=SplitSoldView(),
            allowed_mentions=discord.AllowedMentions(roles=True),
        )
    except discord.Forbidden:
        return await interaction.followup.send("❌ No tengo permisos para escribir en el canal de paneles.", ephemeral=True)
    except Exception:
        return await interaction.followup.send("❌ No pude crear el panel.", ephemeral=True)

    # Log creado al ejecutar el comando
    log_text = build_split_log(
        panel_msg.jump_url, city, nombre_tab, interaction.user.id,
        total, reparacion, pct, tax, precio_venta,
    )
    try:
        log_msg = await log_ch.send(log_text, allowed_mentions=discord.AllowedMentions.none())
        save_split_log_mapping(panel_msg.id, log_msg.id)
    except Exception:
        await interaction.followup.send(
            "⚠️ Panel creado pero no pude escribir el registro en el canal de logs.",
            ephemeral=True,
        )

    thread_warning = ""
    try:
        await panel_msg.create_thread(name=nombre_tab[:100] or "Tab Sell")
    except Exception:
        thread_warning = "\n⚠️ No pude crear el hilo (revisá el permiso **Crear hilos públicos**)."

    await interaction.followup.send(
        f"✅ Panel creado: {panel_msg.jump_url}\n"
        f"Total {fmt_num(total)} - {fmt_num(pct)}% ({fmt_num(tax)}) - reparación {fmt_num(reparacion)}\n"
        f"Precio de venta: **{fmt_num(precio_venta)}**"
        f"{thread_warning}",
        ephemeral=True,
    )


# ================== SISTEMA CTA SMOGG ==================
# Vive en cta.py: composiciones (/compo), /cta, /content, /cta-admin, paneles, hilos, Bomb y combatlog.
import cta
cta.setup(bot, db_path=DB_PATH, guild_id=GUILD_ID, guild_obj=GUILD_OBJ, db_execute_=db_execute, db_fetchall_=db_fetchall,
          db_ensure_column_=db_ensure_column, send_log_=send_log)
from cta import (BombPanelView, CTADeleteMessageButton, CTAPanelView, CTA_LEGACY_MINUTES, CombatlogPanelView,
                 _armas, cta_audit, cta_create_track_split, cta_ensure_brawl, cta_ensure_thread_and_board,
                 cta_expected_weapons, cta_handle_bomb_message, cta_handle_combatlog_message, cta_handle_thread_message, cta_housekeeping,
                 cta_request_board_refresh, cta_run_get, cta_run_title, cta_slot_by_number, cta_slot_key,
                 cta_staff_assign)


# ================== /disarray ==================
# Disarray no usa una fórmula: Albion define una TABLA de umbrales de jugadores por nivel.
# Valores vigentes desde el patch 22.090.1 (todos los umbrales de la temporada 13 bajaron 5 jugadores).
# Fuentes: AlbionZVZ (niveles 1-60, con rangos) y AlbionManager (niveles 1-67), ambas basadas en la wiki de Albion.
# Cada valor es la cantidad MÍNIMA de jugadores para alcanzar ese nivel. Las monturas de batalla suman puntos
# aparte y NO se cuentan acá.
DISARRAY_THRESHOLDS = (
    21, 22, 23, 24, 25, 26, 27, 28, 29, 30,          # 1-10
    31, 32, 33, 34, 36, 37, 39, 41, 44, 46,          # 11-20
    48, 49, 51, 54, 56, 58, 61, 64, 67, 70,          # 21-30
    74, 79, 83, 89, 95, 99, 103, 108, 114, 119,      # 31-40
    126, 133, 141, 148, 154, 160, 167, 175, 183, 192,  # 41-50
    200, 207, 215, 223, 232, 242, 252, 264, 276, 290,  # 51-60
    305, 322, 341, 361, 385, 412, 445,               # 61-67
)
DISARRAY_MAX_LEVEL = len(DISARRAY_THRESHOLDS)
DISARRAY_SINGLE_SOURCE_FROM = 62     # del 62 en adelante solo lo trae una fuente (el 61 coincide con el fin del rango del 60)
DISARRAY_PATCH = "22.090.1"


def disarray_players_for_level(level: int) -> int:
    if not isinstance(level, int) or not 1 <= level <= DISARRAY_MAX_LEVEL:
        raise ValueError(f"El nivel de Disarray tiene que estar entre 1 y {DISARRAY_MAX_LEVEL}.")
    return DISARRAY_THRESHOLDS[level - 1]


def disarray_range(level: int):
    """(mínimo, máximo) de jugadores que dan exactamente ese nivel. El máximo es None en el último nivel."""
    lo = disarray_players_for_level(level)
    hi = DISARRAY_THRESHOLDS[level] - 1 if level < DISARRAY_MAX_LEVEL else None
    return lo, hi


def disarray_message(level: int) -> str:
    lo, hi = disarray_range(level)
    text = f"🌀 El nivel de Disarray **{level}** requiere **{lo} jugadores**, sin contar monturas de batalla."
    if hi is None:
        text += f"\nEs el nivel máximo: {lo} jugadores o más."
    elif hi > lo:
        text += f"\nCon entre {lo} y {hi} jugadores quedás en el nivel {level}; el nivel {level + 1} empieza en {hi + 1}."
    else:
        text += f"\nEl nivel {level + 1} empieza en {hi + 1} jugadores."
    if level >= DISARRAY_SINGLE_SOURCE_FROM:
        text += "\n⚠️ Este valor sale de una sola fuente de la comunidad; no pude confirmarlo con la wiki oficial."
    text += f"\n_Tabla vigente desde el patch {DISARRAY_PATCH}._"
    return text


def disarray_allowed(member) -> bool:
    """Rol Miembro (o Staff)."""
    return any(r.id in {MIEMBRO_ROLE_ID, STAFF_ROLE_ID} for r in getattr(member, "roles", []))


@bot.tree.command(name="disarray", description="Cuántos jugadores hacen falta para un nivel de Disarray (sin contar monturas)", guild=GUILD_OBJ)
@app_commands.describe(numero=f"Nivel de Disarray (1 a {DISARRAY_MAX_LEVEL})")
async def disarray_slash(interaction: discord.Interaction, numero: int):
    if not (isinstance(interaction.user, discord.Member) and disarray_allowed(interaction.user)):
        return await respond_ephemeral(interaction, "❌ Solo los miembros de la guild pueden usar `/disarray`.")
    if not 1 <= numero <= DISARRAY_MAX_LEVEL:
        return await respond_ephemeral(interaction, f"❌ El nivel de Disarray tiene que ser un número entero entre 1 y {DISARRAY_MAX_LEVEL}.")
    await interaction.response.send_message(disarray_message(numero))


# ================== /ts y !ts: datos del TeamSpeak ==================
TS_ADDRESS = os.getenv("TS_ADDRESS", "voleurs.ts356.ovh")
TS_DOWNLOAD_URL = os.getenv("TS_DOWNLOAD_URL", "https://www.teamspeak.com/en/downloads/")


def ts_embed() -> discord.Embed:
    emb = discord.Embed(title="🎧 TeamSpeak de la guild", color=discord.Color.blurple())
    emb.add_field(name="🌐 Dirección del servidor", value=f"`{TS_ADDRESS}`", inline=False)
    emb.add_field(name="⬇️ Descargar TeamSpeak 3", value=f"[teamspeak.com/downloads]({TS_DOWNLOAD_URL}) · elegí **TeamSpeak 3 Client** para tu sistema.",
                  inline=False)
    emb.add_field(name="🔌 Cómo entrar", value="En TeamSpeak: **Connections → Connect** (Ctrl+S), pegá la dirección y poné tu nick de Albion.",
                  inline=False)
    return emb


@bot.tree.command(name="ts", description="Dirección del TeamSpeak de la guild y link para descargar TeamSpeak 3", guild=GUILD_OBJ)
async def ts_slash(interaction: discord.Interaction):
    await interaction.response.send_message(embed=ts_embed())


@bot.command(name="ts")
async def ts_prefix(ctx: commands.Context):
    await ctx.send(embed=ts_embed())


# ================== !topkills / !topattend / !topdeaths ==================
# Salen SOLO de los killboards que cargó el staff (ver killboards.py). También existe /top tipo.
TOP_PREFIX_KEYS = {"kills": "kills", "attendance": "attendance", "deaths": "deaths"}
_top_last_use: dict = {}


async def _top_command(ctx: commands.Context, key: str):
    if ctx.guild is None or not isinstance(ctx.author, discord.Member):
        return
    cog = bot.get_cog("KillboardCog")
    if cog is None:
        return await ctx.reply("❌ El módulo de killboards no está disponible.", mention_author=False)
    member_role = ctx.guild.get_role(MIEMBRO_ROLE_ID)
    if not ((member_role is not None and member_role in ctx.author.roles) or is_staff_member(ctx.author)):
        return await ctx.reply("❌ Este comando es solo para miembros de la guild.", mention_author=False)
    now = time.time()
    if now - _top_last_use.get(ctx.author.id, 0.0) < 15:
        return await ctx.reply("⏳ Esperá unos segundos antes de volver a usar este comando.", mention_author=False, delete_after=15)
    _top_last_use[ctx.author.id] = now
    await ctx.send(embed=await cog.top_embed(key), allowed_mentions=discord.AllowedMentions.none())


@bot.command(name="topkills")
async def topkills_cmd(ctx: commands.Context):
    await _top_command(ctx, "kills")


@bot.command(name="topattend")
async def topattend_cmd(ctx: commands.Context):
    await _top_command(ctx, "attendance")


@bot.command(name="topdeaths")
async def topdeaths_cmd(ctx: commands.Context):
    await _top_command(ctx, "deaths")


# ============================================================
# /help: lista de comandos
# ============================================================
# (sección, [(comando, quién puede usarlo, explicación breve)])
HELP_SECTIONS = [
    ("🛡️ CTA y composiciones", [
        ("/compo ver-builds nombre [build]", "Miembros", "Muestra las builds de una composición importada de AlbionZvZ: la lista con las posiciones donde se usa cada una y un menú para elegir una y ver su imagen (equipo, comida, poción y habilidades). Con `build` va directo a la imagen. Usa lo ya guardado: no consulta el sitio."),
        ("/compo ver-armaduras nombre", "Miembros", "Cuántas armaduras de placas (pecho) hay en cada party de una composición importada de AlbionZvZ, por ejemplo P1: Royal Armor 3, Judicator Armor 3. Cuenta la build principal de cada posición."),
        ("/cta nombre [tiempo] [titulo] [programar]", "Staff, Caller, Council", "Publica una CTA en el canal de CTA. Cada posición pide uno de los 11 roles de juego. Dura 40 min por defecto (mínimo 10). El título por defecto es la fecha y hora UTC redondeada del cierre (ej: CTA 31/10 22 UTC). `programar` (HH:MM UTC) la publica más tarde con @everyone y @here. Al cerrar la inscripción se arma el hilo del split y se crea el panel del combatlog con su tarea; al cerrar la CTA se crea la tarea del split. El rol Bomb se anota escribiendo `bomb` en el hilo de la CTA (y se desanota con `- bomb`); van al split y cuentan como anotados, en una lista aparte del panel. El rol Combat Looter se anota con `cl` (y se desanota con `- cl`) y entra al split como looter. Staff, Caller y Council pueden anotar o sacar a otros con «@persona bomb», «@persona cl», «@persona - bomb» o «@persona - cl». Al cerrar o cancelar la CTA se borra su hilo."),
        ("/content nombre [tiempo]", "Content Creator, Council", "Publica una CTA de content en el canal donde se usa el comando: igual que /cta pero sin Bomb ni tareas de combatlog, y su split es split-ava. Solo acepta composiciones creadas con `/compo crear content:True`. Quien la lanza puede terminarla o cancelarla con los botones. En el hilo, el Content Creator anota o saca gente con «@persona 21» / «@persona -21»."),
        ("/cta-admin combatlog titulo", "Staff, Council", "Crea un panel de combatlog suelto (sin CTA) en el canal de combatlog, con su hilo y la copia privada: los botones Subir combatlog, Subir chestlog y Auditar funcionan igual que en el de una CTA."),
        ("/compo ava nombre activar", "Council / Admin", "Marca si el split que sale de esa composición es un split-ava."),
        ("/compo content nombre activar", "Council / Admin", "true/false: marca si la composición se puede publicar con /content."),
        ("/config", "Administrador", "Panel para cambiar, sin tocar código, los canales del bot (logs, CTA, content, tareas, splits…) y qué roles pueden usar cada comando de economía/casino. Los cambios valen al instante y quedan avisados en el canal de logs."),
        ("/cta-admin activas", "Todos", "Muestra las CTA abiertas y cuándo cierran."),
        ("/cta-admin programadas", "Staff, Caller, Council", "Lista las CTA programadas que todavía no se publicaron (cuándo salen, composición y quién las programó)."),
        ("/cta-admin cancelar-programada programada", "Staff, Caller, Council", "Cancela una CTA programada antes de que se publique (elegila de la lista). Queda registrado en el canal de logs."),
        ("/cta-admin cerrar cta_id", "Staff, Caller, Council", "Cierra una CTA antes de tiempo."),
        ("/cta-admin asignar · /cta-admin liberar", "Staff, Caller, Council", "Pone o saca a un jugador de una posición."),
        ("/cta-admin historial", "Todos", "Últimas CTA cerradas."),
        ("/compo crear · listar · ver · editar", "Council / Admin", "Crear y administrar composiciones (`/compo crear content:True` la marca para /content; por defecto false): parties, posiciones y roles necesarios para anotarse. En el editor, «Editar party completa» te muestra la lista de la party para reescribirla de una."),
        ("/compo duplicar · renombrar · eliminar", "Council / Admin", "Copiar, renombrar o borrar una composición."),
        ("/compo legacy nombre activar", "Council / Admin", f"true/false: si está activada, en cada /cta con esa composición la Party 1 es solo para el rol Legacy los primeros {CTA_LEGACY_MINUTES} minutos."),
        ("/compo importar nombre link [content] · actualizar nombre", "Council / Admin", "Importa una compo de albionzvz.com (cada posición toma el rol de Discord según el arma) y la vuelve a leer del sitio cuando la modificás, mostrando los cambios antes de aplicar."),
        ("/compo builds nombre link", "Council / Admin", "Pone (o quita) el link de builds que aparece como «Builds» en el panel de la CTA."),
        ("/compo reglas listar|agregar|quitar|discord|restablecer", "Council / Admin", "Qué rol de combate (tank, healer, dps...) es cada arma. Viene con una lista por defecto y se puede editar."),
    ]),
    ("✍️ Dentro del hilo de una CTA", [
        ("`!lock @Rol` · `!unlock [@Rol]`", "Staff, Caller, Council", "Dentro del hilo de la CTA: bloquea un rol de permiso (ej. `!lock @Healer`, también por nombre y varios separados por coma). Quien tenga ese rol solo puede anotarse en posiciones de ese rol, aunque tenga otros. Dura hasta `!unlock @Rol` (o `!unlock` para todos). El Staff igual puede anotarlo a mano. `!lock` solo muestra los bloqueos."),
        ("`!libre @Rol` · `!nolibre [@Rol]`", "Staff, Caller, Council", "Dentro del hilo de la CTA: libera un rol de permiso (ej. `!libre @Tank`, también por nombre y varios separados por coma). Cualquiera puede anotarse en posiciones de ese rol aunque no lo tenga. El `!lock` tiene prioridad. Dura hasta `!nolibre @Rol` (o `!nolibre` para todos). `!libre` solo muestra los roles libres."),
        ("`!voice`", "Staff, Caller, Council", "Dentro del hilo de la CTA: quién está en el canal de voz de la CTA sin estar anotado y quién está anotado (posición, Bomb o CL) sin estar en voz."),
        ("`!liberar1y2`", "Staff, Caller, Council", "Dentro del hilo de la CTA: en cada /cta la Party 1 y 2 son solo para el rol Core; esto las abre para todos en esa CTA. Se sigue respetando el rol que pide cada posición (tank, healer, dps…)."),
        ("`!agregartiempo [minutos]`", "Staff, Caller, Council", "Dentro del hilo de la CTA: suma tiempo a la inscripción abierta (10 min si no ponés cuántos; ej: `!agregartiempo 15` o `1h`). Máx. 2 horas por vez."),
        ("`21`", "Todos", "Te anota en la posición 21 (si escribís otro número libre, te cambia)."),
        ("`-21` · `salir`", "Todos", "Te saca de la posición 21 / de donde estés."),
        ("`@persona 21` · `@persona -21`", "Staff", "Anota o saca a otra persona de una posición."),
    ]),
    ("📊 Estadísticas de la guild", [
        ("/stats casino [usuario]", "Miembros", "Tarjeta de stats de casino de una persona (por defecto, la tuya): winrate en dados y coinflip, total apostado, nivel de ludópata, ganado, perdido y si está en la lista negra. También `!winrate`."),
        ("/top [tipo]", "Miembros", "Todos los tops en un solo comando: Wuju Coins (por defecto), kills, muertes, asistencia, skippers, muertes en el primer engage, IP promedio/máxima/mínima, winrate, tareas del staff y coaches (quién da más devoluciones). Los de killboard solo cuentan lo cargado por el staff. También `!topkills`, `!topattend`, `!topdeaths`."),
        ("/stats jugador [usuario]", "Miembros", "Tarjeta pública PLAYER PERFORMANCE de un jugador (por defecto, vos): kills, muertes, peleas, KDA, primer engage, item power, roles más jugados, rol main y actividad en CTA."),
        ("/killboard cargar · conectados · borrar · probar", "Staff / Council (cargar y conectados también Caller y Opinólogo en el hilo de stats de una CTA, con los botones del panel)", "Carga killboards de AlbionBB (sin repetir), los borra o prueba qué datos trae una batalla."),
        ("/ts · `!ts`", "Todos", "Dirección del TeamSpeak de la guild (voleurs.ts356.ovh) y link para descargar TeamSpeak 3."),
        ("/disarray numero", "Miembros", "Cuántos jugadores hacen falta para un nivel de Disarray (sin contar monturas de batalla). Niveles 1 a 67."),
        ("/rolalbion ids", "Gestionar roles", "Crea un rol y se lo da a los participantes de una batalla de AlbionBB."),
    ]),
    ("💰 Economía y timers", [
        ("/tabsell nombre_tab …", "Council / Admin", "Calcula el precio de venta de un tab y arma el panel."),
        ("/deltimer id | material mapa tiempo [tier]", "Miembros registrados, Staff", "Elimina un timer del panel con su ID (el #N del panel) o completando los mismos datos con que lo cargaste."),
        ("/casino apuestas crear enunciado opciones", "Admin / rol autorizado", "Crea una apuesta con Wuju Coins: panel público + hilo. Opciones separadas por coma."),
        ("/casino apuestas apostar · !apostar opción cantidad", "Todos (dentro del hilo)", "Apuesta Wuju Coins a una opción de una apuesta abierta. Se descuentan al instante."),
        ("/casino apuestas cerrar · /casino apuestas resolver opcion · /casino apuestas cancelar", "Quien creó la apuesta", "Cierra las apuestas, define la opción ganadora (reparte el pozo) o cancela y devuelve todo."),
        ("!dados cantidad", "Habilitado con /eco perms-canal y /eco perms-comando", "Partida de dados de 5 minutos. El panel se publica en el canal definido con `/canal dados`; botón Anotarse (con confirmación). Gana el número más alto y se lleva todo el pozo (empates vuelven a tirar). Máx. 5.000.000; no hay baja."),
        ("/canal dados canal", "Council / Admin", "Define el canal donde se publican los paneles de `!dados`."),
        ("/panel apuestas", "Admin / rol autorizado", "Publica los paneles de apuestas: Top apostado, Top ganado (solo positivos), Top perdido (solo negativos) y la lista negra del casino. Solo aparece gente que sigue en el servidor; al salir se reinician sus datos."),
        ("/addhorautc [categoria]", "Council / Admin", "Crea un canal de voz «🕒 HH:MM UTC» (solo para mirar) que se renombra cada 10 minutos, el máximo que permite Discord de forma segura."),
        ("/split titulo [tab] [city] [rol] [total] [reparacion] [bolsitas] [looters]", "Council / Admin", "Crea un split: panel con botón Cerrar split + hilo con la lista de personas y el cálculo (taxes, total por persona). Al cerrar (solo Council) se acredita a cada persona su parte y a cada looter su tax."),
        ("/split-ava titulo [tab] [city] [rol] [total] [reparacion] [bolsitas] [scouts] [pago_scout]", "Council / Admin", "Igual que /split pero sin looters: cada scout cobra un monto fijo (pago_scout) que se descuenta del total a repartir. Las bolsitas se suman al total. Con `!agregarlistamitad @personas` en el hilo, esas personas cobran la mitad de la parte."),
        ("/editar [id]", "Council / Admin / creador", "(Alternativa al botón «Editar» del panel del split.) Edita un split abierto (usalo dentro de su hilo): datos, montos y taxes, looters (agregar/editar/quitar) y personas o roles. El hilo se actualiza al instante. Si el split ya está cerrado, el Council puede reabrirlo: al «Confirmar edición» se resta a cada persona lo que cobró antes (puede quedar en negativo) y se reparte de nuevo con los datos nuevos."),
        ("/panel cambiomoneda [canal]", "Council / Admin", "Publica dos paneles con tickets: vender Wuju Coins por silver (el Council acepta y retira el balance) y comprar Wuju Coins (depósito + foto; el Council los agrega con doble confirmación)."),
        ("/casino abrir|cerrar", "Council", "Abre o cierra el casino: mientras está cerrado se bloquean /casino dados, /casino coinflip y /casino 1v1."),
        ("/casino limite juego cantidad", "Council", "Pone la apuesta máxima de dados, coinflip o 1v1 (0 quita el límite). Se aplica a las partidas nuevas."),
        ("/registrar usuario_de_albion [usuario]", "Miembros", "Vincula tu cuenta con un personaje de Albion (un personaje solo puede tener un Discord; un Discord puede tener varios personajes). Con `usuario` iniciás el registro de otra persona, pero ella tiene que aceptar desde su cuenta."),
        ("/miembros panel · sin-vincular · fuera-discord [archivo]", "Council / Admin", "Panel con botones de todos los reportes. Miembros con rol y sin personaje de Albion (no lista invitados premium) y jugadores de la guild sin Discord vinculado (no lista alters; con archivo, el mensaje es público)."),
        ("/miembros inactivos · kick-lista · fuera-guild", "Staff / Council / Admin", "Más de 7 días sin conectarse (según el último export de la guild), candidatos a expulsar por motivo (inactivos, menos de 5 CTA, menos de 3 VODs) marcando quién tiene /ausencia, y registrados que ya no están en la guild con opción de expulsarlos."),
        ("/miembros canal-avisos", "Council / Admin", "Canal donde el bot avisa solo cuando un registrado sale de la guild de Albion, con botones Expulsar / Ignorar."),
        ("/limpiar-miembros [dar_public]", "Admin", "Saca el rol Miembro (y da Public) a quienes no tienen cuenta de Albion enlazada, con confirmación. No toca Staff, Council, admins, invitados premium ni aceptados en espera; no borra balance ni estadísticas."),
        ("/tarea crear titulo descripcion [tags] [foto] [cuando] [tiradas]", "Council", "Publica una tarea en el canal de tareas con el botón Tarea terminada (no hay que tomarla). `tiradas` = tiradas de Wujupón que gana quien la termina (0 a 100, por defecto 1; se ven en el panel). `foto` = para terminarla hay que subir una foto, que queda en el log (`/canal logs tareas`). Las tareas automáticas no tienen botón: se cierran solas cuando el bot detecta que se hicieron. `tags` = una o varias personas y/o roles: se etiqueta solo a ellos y solo ellos (y el Council) la pueden terminar; sin tags se etiqueta al Staff y la terminan Staff, Council, Opinólogo o Coaching. `cuando` = HH:MM UTC o +90m para programarla."),
        ("/invitar usuario quien_es personaje_de_albion", "Legacy", "Invita a alguien: indicás su personaje de Albion y confirmás que es tu amigo; se registra, pierde Public, recibe Invitado (con acceso a la economía) y queda registrado quién lo invitó."),
        ("/quien-invito usuario", "Miembros", "Muestra quién invitó a un invitado y el motivo."),
        ("/warning usuario razon", "Staff / Council", "Le pone un warning a alguien (queda guardado quién lo puso y cuándo). La respuesta la ve solo quien lo ejecuta."),
        ("/blacklist agregar motivo [personaje] [usuario] · sacar · listar", "Staff / Council (sacar: solo Council · listar: también Miembros)", "Blacklist de personajes de Albion y cuentas de Discord con motivo. Si alguien en la lista abre un ticket de reclutamiento, el ticket se abre igual pero muestra el aviso con el motivo para todos."),
        ("/exmiembros listar · ver [personaje] [usuario]", "Staff / Council / Reclutador", "Gente que estuvo en la guild de Albion y se fue (historial reconstruido + cada salida nueva, detectada sola). Si un ex-miembro abre ticket de reclutamiento, el ticket se marca como «quiere volver a entrar» y se le pregunta por qué se fue y por qué vuelve."),
        ("/mainrole sync", "Council", "Carga el rol main de cada miembro leyendo los logs de «POSTULACIÓN ACEPTADA» (vale el más reciente; no pisa lo que eligió un reclutador o se cargó a mano). Devuelve un CSV con los que no se pudieron resolver."),
        ("/mainrole set [usuario] [rol]", "Staff / Council / Reclutador", "Cambia a mano el rol main de un miembro. Al aceptar un reclutamiento el reclutador lo elige siempre; /stats muestra en qué % de sus CTA lo jugó."),
        ("/mainrole sin", "Staff / Council / Reclutador", "Lista los miembros de la guild que no tienen rol main cargado."),
        ("/mainrole lista [rol]", "Staff / Council / Reclutador", "Cuántos miembros tienen cada rol main; con un rol (ej: Healer, Dps), quiénes lo tienen como main."),
        ("/warnings usuario", "Staff / Council", "Lista los warnings de una persona con fecha, quién lo puso y motivo (respuesta privada)."),
        ("/warning-top", "Staff / Council", "Top de quién tiene más warnings (lo ve solo quien lo ejecuta)."),
        ("/canal entradas [canal] [desactivar]", "Council / Admin", "Define el canal donde el bot menciona a quien entra al servidor («@persona entró al servidor»), sin bienvenida."),
        ("/canal salidas [canal] [desactivar]", "Council / Admin", "Define el canal donde se registra quién se fue, qué roles tenía y qué cuenta de Albion tenía registrada."),
        ("/reaction-roles crear · agregar · quitar · eliminar · listar", "Council / Admin", "Mensajes de roles por reacción: `crear nombre` publica el panel y `agregar nombre rol emoji` suma un rol. Quien reacciona recibe el rol y al sacar la reacción se lo quita (si ya lo tenía, no pasa nada)."),
        ("/invitados", "Staff", "Lista los invitados actuales con quién los invitó y el motivo."),
        ("/bomb crear|editar|eliminar", "Council", "Define cada bomb: nombre, rol y caller (editar cambia cualquiera de los tres; eliminar borra la bomb y opcionalmente saca el rol)."),
        ("/bomb agregar|sacar bomb usuario", "Staff / Reclutador / Council", "Agrega o saca a alguien de una bomb: le da o le quita el rol y queda guardado quién lo agregó."),
        ("/bomb cargar bomb", "Staff / Reclutador / Council", "Anota en la lista de la bomb a todos los que ya tienen su rol pero no fueron agregados con el comando (quedan como agregados por quien lo usa)."),
        ("/bomb listar [bomb]", "Staff / Reclutador / Council / Callers", "Lista las bombs (rol, caller, integrantes) o los integrantes de una, con quién los agregó."),
        ("/invitar-premium usuario quien_es personaje_de_albion", "Staff / Council", "Invitación premium: se registra, pierde Public (e Invitado), recibe Miembro y queda registrado quién lo invitó."),
        ("/invitados-premium", "Staff", "Lista los invitados premium actuales con quién los invitó y el motivo."),
        ("/info tema", "Todos", "Explica cómo funciona un sistema del servidor (invitados, warnings, casino, economía y zvz-vods)."),
        ("/mi_registro", "Miembros", "Ver tu personaje vinculado."),
        ("/desvincular", "Council / Admin", "Quita el personaje vinculado a tu propia cuenta (con confirmación). Los miembros piden al staff que use /admin_desvincular."),
        ("/admin_registro · /admin_desvincular · /admin_vincular", "Staff / Council / Admin", "Ver los personajes de un miembro, retirarlos, o vincular a mano sin que la persona acepte (queda auditado)."),
        ("/sincronizar-apodos [solo_ver]", "Staff / Council / Admin", "Revisa que el apodo de cada miembro registrado sea su personaje de Albion y corrige los que no coinciden (`solo_ver:true` solo muestra qué cambiaría)."),
        ("/recuperar-lista", "Staff / Council / Admin", "Lista los últimos 5 miembros registrados que se fueron del servidor (se guardan sus datos; el sexto pisa al más viejo)."),
        ("/recuperar persona", "Staff / Council / Admin", "Si alguien de esa lista volvió al servidor, le devuelve su registro de Albion, sus roles y su apodo. Solo funciona de a una persona y únicamente si ya volvió."),
        ("/sincronizar-registros", "Staff / Council / Admin", "Busca en Albion el ID, servidor y guild de los registros que quedaron solo con nombre (p. ej. vinculados cuando la API no respondía) y lista los que no pudo verificar."),
        ("/estado-api", "Admin", "Revisa si la API de Albion está respondiendo en cada región (búsqueda de jugadores y lista de la guild), cuánto tarda, el estado de la lista guardada en el bot y cuántos registros/reclutas quedaron pendientes."),
        ("/panel coaching", "Council / Admin", "Publica el panel de coaching: el botón abre un post por persona en el foro de VODs (lo pueden usar Observación y Miembros). Cada VOD (link o video) genera una tarea en el canal del coach de su rol (Dps, Tank, Supp, Healer) y un panel debajo del video con el botón **Puntuar**: el coach de ese rol pone la nota (1 a 10) y la devolución, el VOD queda listo y cobra su tirada. Ya puntuado, el jugador puede apretar **Pedir segunda opinión** (una vez por VOD): se etiqueta al coach de su rol, otro coach propone una nota y solo se cambia si la autoriza el Council; Observación debe subir 3 por semana (lunes a domingo, UTC)."),
        ("/coaching reporte [semana] [publico]", "Council / Staff / Coaching / Opinólogo", "Quién cumplió los 3 VODs semanales (en curso o anterior), quién no, y cuántos VODs subió cada persona (total histórico). Los miembros sin Observación aparecen aparte. Con `publico` la respuesta la ve todo el canal."),
        ("/coaching sin-vods [publico]", "Council / Staff / Coaching / Opinólogo", "Los de Observación que nunca subieron un VOD: nick de Albion, hace cuánto están en la guild, asistencia a CTA desde que entraron (killboard y anotados) y si tienen post. Con `publico` la respuesta la ve todo el canal."),
        ("/coaching notas [usuario]", "Miembros (las propias) · Staff / Coaching / Opinólogo / Council (las de otro)", "Promedio de las notas (1 a 10) que pusieron los coaches a los VODs del jugador y sus últimas notas. Escala: 7 cumplió su papel, 8-9 más de lo esperado, 10 gameplay de core member. Cada video con nota le da 1 tirada de Wujupón al coach que hizo la review (se cobra al puntuar con el botón del VOD; cambiar la nota no vuelve a pagar). También sale en /stats."),
        ("/coaching nota-lista mayor_a menor_a", "Staff / Coaching / Opinólogo / Council", "Lista de jugadores con promedio de nota de coaching entre esos dos números (incluidos), de mayor a menor."),
        ("/coaching notas-coaches [coach]", "Staff / Coaching / Opinólogo / Council", "Promedio de las notas que pone cada coach y cuántas puso."),
        ("/coaching mis-vods", "Miembros", "Cuántos VODs subiste esta semana y cuántos te faltan para el mínimo (si tenés el rol Observación)."),
        ("/canal registro · /registro_obligatorio", "Council / Admin", "Canal de avisos de registros / exigir (o no) estar registrado para usar los comandos de miembros."),
        ("/canal miembros canal [desactivar] [guild]", "Council / Admin", "Renombra un canal de voz a 'Smogg N/300' (o 'Smogged N/300' con guild) con los miembros de la guild en el juego; se actualiza solo cada 30 min."),
        ("/casino ban usuario", "Council", "Bloquea a una persona del casino; si lo usás de nuevo con la misma persona, la saca de la lista."),
        ("/casino 1v1 usuario cantidad", "Miembros", "Retá a alguien a un duelo de cara o cruz (si lo rechaza o lo deja vencer, el bot lo cargada públicamente): la persona retada acepta o rechaza y el que sale se queda con todo. Sin tope (hasta tu balance); la persona retada tiene que tener al menos lo apostado. Se habilita en un canal con /eco perms-canal (como dados y coinflip). Con el casino cerrado no se pueden crear duelos nuevos, pero sí aceptar los ya creados."),
        ("!coinflip cantidad [cara|cruz]", "Habilitado con /eco perms-canal y /eco perms-comando", "Desafío de cara o cruz de 5 minutos (podés elegir tu lado con `!coinflip 5k cruz` o `/casino coinflip cantidad lado`; si no, sos cara y quien acepta toma el otro): lo acepta UNA persona y el que sale se queda con todo. Solo uno vivo a la vez (igual que !dados); el panel queda en el canal donde lo creás."),
        ("/casino apuestas todo opción · !apostartodo opción", "Todos (dentro del hilo)", "Apuesta TODO tu saldo a una opción de una apuesta abierta, con confirmación."),
        ("/panel shop [canal]", "Council", "Publica el Top Vendedores y el panel de compra del shop de la guild (botón Comprar → ticket con Seller)."),
        ("/canal logs guildshop [canal]", "Council", "Define el canal donde se registra cada transacción del Guild Shop."),
        ("/eco set-balance usuario cantidad", "Admin", "Deja el balance de una persona exactamente en ese número."),
        ("/eco eco-stats", "Staff", "Muestra el total de Wuju Coins cargado en el servidor."),
        ("/eco historico-bal reset", "Admin", "Pone en cero el Balance histórico de todos (no toca los balances)."),
        ("/eco embo icono emoji", "Admin", "Cambia el icono del embo (emoji del servidor o común); 'quitar' vuelve a 🍾."),
        ("/top tipo:embo", "Miembros", "Quién debe más embo (balance negativo), de la mayor deuda a la menor."),
        ("/top tipo:wujupon", "Miembros", "Quién más ganó con Wujupón: Wuju neto (premios − cartas malas) + silver entregado."),
        ("/top tipo:rolsec", "Miembros", "Los que menos juegan su rol main: % de sus CTA cerradas en las que jugaron el main (mínimo 5 CTA) y qué rol juegan más."),
        ("/eco embo importar-historico archivo", "Admin", "Carga al balance de embo todos los movimientos del archivo a los jugadores registrados con ese nick y lista los no encontrados (sin duplicar si se sube dos veces)."),
        ("/eco embo cargar-dia archivo smogged [fecha]", "Staff", "Carga las embotelladas de los logs de Smogg y Smogged (los dos juntos): sin fecha, todos los días anteriores a hoy (UTC) sin repetir lo ya cargado; con fecha, solo ese día. Lista los no encontrados y cierra los encargos diarios."),
        ("/verhistorial [usuario] [completo]", "Todos / Staff", "Tus últimos 20 movimientos de Wuju Coins por DM. Con `completo:true` te llega TODO el historial como archivo CSV, solo visible para vos en el canal. El staff puede ver los de otra persona."),
        ("/timeradd material mapa tiempo [tier]", "Miembros registrados", "Agrega un timer (hora UTC en que sale; si ya hay uno igual con el mismo material, mapa, tier y hora, no lo duplica) al panel que corresponde: Nodos, Vortex y Cores o Dragones. Los paneles se ordenan solos por hora y etiquetan a quien puso el timer. Cada línea muestra en cuánto sale (timestamp de Discord) y la hora UTC fija."),
    ]),
    ("🎁 Sorteos y roles", [
        ("/sorteo premio tiempo [ganadores]", "Staff / Council", "Crea un sorteo con botón para anotarse; elige ganadores reales y sin repetir."),
        ("/list_role rol", "Staff / Council / Admin", "Lista los miembros que tienen un rol."),
        ("!addroll-list NombreRol @u1 @u2 …", "Council / Admin", "Crea un rol y se lo da a las personas mencionadas."),
    ]),
    ("⚙️ Administración", [
        ("!panel", "Administradores", "Publica el panel de reclutamiento."),
        ("!panel_foco", "Administradores", "Publica el panel de tickets de foco."),
        ("/borrar", "Council / Admin", "Borra los últimos 100 mensajes del canal donde lo uses (no toca fijados ni los paneles del bot)."),
        ("/help", "Todos", "Muestra esta lista."),
    ]),
]


def build_help_embeds() -> list:
    embeds = []
    for title, entries in HELP_SECTIONS:
        lines = [f"**{cmd}** · _{who}_\n{text}" for cmd, who, text in entries]
        embeds.append(discord.Embed(title=title, description="\n\n".join(lines), color=discord.Color.blurple()))
    embeds[0].set_author(name="Comandos del bot de Smogg")
    embeds[-1].set_footer(text="Si un comando no te aparece o te dice que no tenés permiso, es porque necesita un rol que no tenés.")
    return embeds


@bot.tree.command(name="help", description="Lista y explica los comandos del bot", guild=GUILD_OBJ)
async def help_slash(interaction: discord.Interaction):
    embeds = build_help_embeds()
    # Discord permite hasta 10 embeds y 6000 caracteres por mensaje: se manda en grupos que entren.
    groups, current, used = [], [], 0
    for emb in embeds:
        size = len(emb)          # discord.Embed: total de caracteres
        if current and (len(current) >= 10 or used + size > 5500):
            groups.append(current); current, used = [], 0
        current.append(emb); used += size
    if current:
        groups.append(current)
    await interaction.response.send_message(embeds=groups[0], ephemeral=True)
    for group in groups[1:]:
        await interaction.followup.send(embeds=group, ephemeral=True)


# ============================================================
# /borrar: limpia los últimos 100 mensajes del canal
# ============================================================
BORRAR_LIMIT = 100


def borrar_protected_ids(guild_id: int) -> set:
    """Mensajes del bot que no se deben borrar porque son paneles que siguen funcionando."""
    ids = set()
    queries = (
        ("SELECT message_id FROM timer_panels WHERE guild_id=?", (guild_id,)),
        ("SELECT message_id FROM gshop_panels WHERE guild_id=?", (guild_id,)),
        ("SELECT message_id FROM cta_runs WHERE guild_id=? AND status='open' AND message_id IS NOT NULL", (guild_id,)),
        ("SELECT message_id FROM bets WHERE guild_id=? AND status IN ('open','closed') AND message_id IS NOT NULL", (guild_id,)),
    )
    for query, params in queries:
        try:
            ids.update(int(r[0]) for r in db_fetchall(query, params) if r[0])
        except Exception as exc:
            print(f"borrar: no pude leer paneles protegidos ({exc})")
    return ids


def borrar_allowed(member) -> bool:
    return is_council_or_admin(member)


@bot.tree.command(name="borrar", description=f"Borra los últimos {BORRAR_LIMIT} mensajes de este canal (no toca fijados ni paneles del bot)", guild=GUILD_OBJ)
async def borrar_slash(interaction: discord.Interaction):
    if interaction.guild is None or not isinstance(interaction.user, discord.Member):
        return await respond_ephemeral(interaction, "❌ Solo disponible en el servidor.")
    if not borrar_allowed(interaction.user):
        return await respond_ephemeral(interaction, "❌ Solo el **Council** y los administradores pueden usar este comando.")
    channel = interaction.channel
    if channel is None or not hasattr(channel, "purge"):
        return await respond_ephemeral(interaction, "❌ No puedo borrar mensajes en este tipo de canal.")
    await interaction.response.defer(ephemeral=True)
    protected = borrar_protected_ids(interaction.guild.id)
    try:
        deleted = await channel.purge(limit=BORRAR_LIMIT, check=lambda m: not m.pinned and m.id not in protected)
    except discord.Forbidden:
        return await interaction.followup.send("❌ No tengo permiso de **Gestionar mensajes** en este canal.", ephemeral=True)
    except discord.HTTPException as exc:
        return await interaction.followup.send(f"❌ Discord no me dejó borrar: {exc}", ephemeral=True)
    await interaction.followup.send(f"🧹 Borré **{len(deleted)}** mensajes.", ephemeral=True)


# ---------- READY (AL FINAL, así PanelView existe) ----------
@bot.event
async def on_ready():
    print(f"✅ Bot conectado como {bot.user}")

    # Views persistentes (1 vez)
    if not hasattr(bot, "_views_registered"):
        bot.add_view(PanelView())
        bot.add_view(FocoPanelView())
        bot.add_view(FocoTicketActionView())
        bot.add_view(RecruitView())            # tickets viejos (con los botones por rol)
        bot.add_view(RecruitTicketView())      # tickets nuevos: Aceptar / Rechazar / Cerrar
        bot.add_view(SplitSoldView())
        bot.add_view(TimerDeleteView())
        bot.add_view(CTAPanelView())
        bot.add_dynamic_items(CTADeleteMessageButton)
        bot.add_view(BombPanelView())
        bot.add_view(CombatlogPanelView())
        bot._views_registered = True
        print("✅ Views persistentes registradas")

    # Restaurar datos locales una sola vez por proceso. Los sorteos y sus anotados
    # se cargan antes de volver a programar sus finales.
    guild = bot.get_guild(GUILD_ID)
    if guild:
        try:
            cta_ensure_brawl(guild.id, bot.user.id if bot.user else 0)
        except Exception as exc:
            print(f"❌ No se pudo inicializar la composición Brawl: {exc}")
    if guild and not getattr(bot, "_persistent_state_loaded", False):
        try:
            restore_persistent_state(guild)
            bot._persistent_state_loaded = True
            print(f"✅ SQLite restaurado: {len(timers)} timers y {len(ticket_images)} imágenes de postulación")
        except Exception as exc:
            print(f"❌ Error restaurando SQLite: {exc}")


    # CTA: recuperar paneles persistentes y reanudar cierres después de reinicios.
    if not cta_housekeeping.is_running():
        cta_housekeeping.start()
        print("✅ CTA housekeeping iniciado")
    if not getattr(bot, "_cta_views_restored", False):
        for cta_row in db_fetchall("SELECT id, status, message_id, final_state FROM cta_runs WHERE message_id IS NOT NULL AND status<>'cancelled'"):
            try:
                bot.add_view(CTAPanelView(run_id=int(cta_row["id"]), closed=cta_row["status"] != "open", final=cta_row["final_state"] is not None), message_id=int(cta_row["message_id"]))
            except Exception as exc:
                print(f"CTA #{cta_row['id']}: no se pudo restaurar la vista: {exc}")
        bot._cta_views_restored = True
        # Recuperar las CTA abiertas: hilo, tablero y panel (las inscripciones están en SQLite).
        async def _restore_open_ctas():
            # CTA cerradas hace menos de un día cuya asignación de rol quedó pendiente o cortada por un reinicio.
            limit = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
            # CTA track cerradas hace menos de un día cuyo split quedó pendiente o cortado por un reinicio.
            db_execute("UPDATE cta_runs SET split_state=NULL WHERE status='closed' AND track=1 AND split_state=-1 AND closed_at>?", (limit,))
            for r in db_fetchall("SELECT id FROM cta_runs WHERE status='closed' AND track=1 AND split_state IS NULL AND closed_at>?", (limit,)):
                try:
                    await cta_create_track_split(int(r["id"]))
                except Exception as exc:
                    print(f"CTA #{r['id']}: no se pudo generar el split pendiente: {exc!r}")
            for r in db_fetchall("SELECT id FROM cta_runs WHERE status='open'"):
                try:
                    await cta_ensure_thread_and_board(int(r["id"]))
                except Exception as exc:
                    print(f"CTA #{r['id']}: no se pudo recuperar: {exc}")
        asyncio.create_task(_restore_open_ctas())

    # Tasks
    if not timer_posts_cleanup.is_running():
        timer_posts_cleanup.start()
        print("✅ Timer posts cleanup iniciado")

    if not timers_housekeeping.is_running():
        timers_housekeeping.start()
        print("✅ Timers housekeeping iniciado")

    guild = bot.get_guild(GUILD_ID)
    if guild:
        try:
            await timer_panel_refresh(guild)          # deja los 3 paneles de timers creados y al día
        except Exception as exc:
            print(f"timers: no pude preparar los paneles: {exc}")
        await ensure_timers_board_message(guild)
        await update_timers_board(guild)

# ✅ Ignorar comandos desconocidos (!bal, etc.)
@bot.event
async def on_command_error(ctx: commands.Context, error: Exception):
    if isinstance(error, (commands.CommandNotFound, RegistrationRequired)):
        return
    raise error

def _is_image_attachment(att: discord.Attachment) -> bool:
    ct = (att.content_type or "").lower()
    if ct.startswith("image/"):
        return True
    # fallback por extensión, por si content_type viene vacío
    name = (att.filename or "").lower()
    return name.endswith((".png", ".jpg", ".jpeg", ".webp", ".gif"))

def _get_recruit_uid_from_channel(ch: discord.abc.GuildChannel) -> Optional[int]:
    if not isinstance(ch, discord.TextChannel):
        return None
    info = parse_recruit_topic(ch.topic)
    uid = info.get("uid")
    if not uid:
        return None
    try:
        return int(uid)
    except ValueError:
        return None

@bot.event
async def on_message(message: discord.Message):
    # Los comandos con prefijo «!» están apagados salvo los de PREFIX_COMMANDS_ON (hoy !bal, !coinflip, !1v1, !dados, !agregarlista, !agregarlistamitad, !eliminarlista, !votacion, !killboard y !ts): todo lo demás se hace con los comandos /.
    # Los objetos de comando siguen existiendo porque varios comandos / reutilizan su código con .callback.
    if message.guild is not None and not message.author.bot and message.content.startswith(bot.command_prefix):
        ctx = await bot.get_context(message)
        if ctx.command is not None and ctx.command.name in PREFIX_COMMANDS_ON:
            await bot.invoke(ctx)

    if message.guild is None or message.author.bot:
        return

    # ✅ CTA: inscripción escribiendo el número de la posición en el hilo de la CTA
    if isinstance(message.channel, discord.Thread):
        try:
            if await cta_handle_combatlog_message(message):
                return
            if await cta_handle_bomb_message(message):
                return
            if await cta_handle_thread_message(message):
                return
        except Exception as exc:
            print(f"Error procesando mensaje en hilo de CTA: {exc}")
            return

    # ✅ RECRUIT: guardar screenshot aunque el bot haya reiniciado (por topic)
    recruit_uid = _get_recruit_uid_from_channel(message.channel)
    if recruit_uid is not None:
        # Solo guardamos si el que manda la imagen es el postulante del ticket
        if message.author.id != recruit_uid:
            return

        if not message.attachments:
            return

        img = None
        for att in message.attachments:
            if _is_image_attachment(att):
                img = att
                break
        if img is None:
            return

        save_ticket_image(message.author.id, img.url, img.filename or "image.png")
        return

    # (Opcional) Si querés conservar tu modo viejo para tickets recién creados:
    opener_channel_id = active_applications.get(message.author.id)
    if opener_channel_id is None or opener_channel_id != message.channel.id:
        return

    if not message.attachments:
        return

    img = None
    for att in message.attachments:
        if _is_image_attachment(att):
            img = att
            break
    if img is None:
        return

    ticket_images[message.author.id] = {
        "url": img.url,
        "filename": img.filename or "image.png",
    }
# ---------- RUN ----------
bot.run(TOKEN)



