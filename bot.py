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
    from regear import setup_regear
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_regear(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar regear.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from gastos import setup_gastos
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_gastos(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar gastos.py (¿falta subirlo al repo?):\n' + _imp_err)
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
    from lootweb import setup_lootweb
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_lootweb(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar lootweb.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from emboweb import setup_emboweb
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_emboweb(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar emboweb.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from ctapresence import setup_ctapresence
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_ctapresence(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar ctapresence.py (¿falta subirlo al repo?):\n' + _imp_err)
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
    from ausencias import setup_ausencias
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_ausencias(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar ausencias.py (¿falta subirlo al repo?):\n' + _imp_err)
try:
    from actividad import setup_actividad
except Exception:
    import traceback as _tb
    _imp_err = _tb.format_exc()
    async def setup_actividad(*_a, _imp_err=_imp_err):
        raise RuntimeError('No se pudo importar actividad.py (¿falta subirlo al repo?):\n' + _imp_err)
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
PREFIX_COMMANDS_ON = {"bal", "coinflip", "1v1", "dados", "agregarlista", "agregarlistamitad", "eliminarlista", "votacion", "killboard", "ts"}          # comandos con «!» que siguen funcionando (el resto está apagado)
EVENT_GUILD_IDS = {GUILD_ID}          # servidores cuyos eventos se atienden (el resto se ignora)
# Servidores de los que el bot sale solo al arrancar: Bounders (World Boss) y el del panel de timers que se copiaba. Ya no tiene nada que hacer ahí.
LEAVE_GUILD_IDS = (1509699859635245097, 1086080340587712584)
RENT_GUILD_ID = 1571721151023947906           # servidor de rentas de Albion (rentas.py): solo slash, botones y formularios
RENT_COUNCIL_ROLE_ID = 1571728246586740877    # rol Council del servidor de rentas
CATEGORY_ID = 1257902293609742346
LOG_CHANNEL_ID = 1462207061902496037
bs.register("log", "Logs generales del bot", LOG_CHANNEL_ID, "Registro general de acciones del bot (staff, reclutamiento, etc.)")

# Roles de la guild: salen de permisos.py (un solo lugar para todo el bot)
from permisos import (RECRUITER_ROLE_ID, CONTENT_CREATOR_ROLE_ID, LOG_UPLOADER_ROLE_ID, MIEMBRO_ROLE_ID,
                      PUBLIC_ROLE_ID, STAFF_ROLE_ID, CALLER_ROLE_ID, COUNCIL_ROLE_ID, OBSERVACION_ROLE_ID)
FLEX_ROLE_ID = 1558522576743964762                # puede anotarse en cualquier posición de una CTA, sin importar los roles pedidos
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
FOCO_LOG_CHANNEL_ID = 1468345144502915313
bs.register("foco_log", "Log de Foco Donor", FOCO_LOG_CHANNEL_ID, "Donaciones de foco aprobadas (/canal log-foco)")

FOCO_TOPIC_PREFIX = "FOCO_DONOR"
FOCO_SPINS_MAX = 8   # tope de tiradas que puede dar quien cierra el ticket
FOCO_PANEL_DESC = (
    "¿Te sobra foco? Donalo a la guild para que los Crafters lo usen en el equipo de las CTAs.\n\n"
    "**Cómo funciona:**\n"
    "1️⃣ Presioná **💠 Abrir Foco Donor**.\n"
    "2️⃣ Elegí qué querés que se craftee o refine con tu foco. Hay un menú por bioma "
    "(Thetford, Lymhurst, Bridgewatch, Martlock y Fort Sterling) y podés elegir ítems de varios. "
    "Para **refinamiento** elegí el material de cada ciudad (Metal Bar, Cloth, Stone Block, Leather o Planks).\n"
    "3️⃣ Presioná **Continuar** y escribí cuánto foco donás (ej: 30000 o 30k).\n"
    "4️⃣ Se abre un ticket privado por cada ciudad que elegiste y se etiqueta a su rol **Crafter**.\n"
    "5️⃣ Un Staff revisa la donación y la aprueba o rechaza.\n\n"
    "📝 Con **Cargar specs** (acá o en tu ticket) guardás la spec de crafteo de tus armas, armaduras y off-hands, "
    "y la de refinamiento (T4 a T8) de cada material, en la web de Smogg.\n\n"
    f"🎰 **Por cada donación aprobada recibís tiradas del Wujupón (hasta {FOCO_SPINS_MAX}).**"
)
# Bioma (ciudad) -> (rol Crafter que se etiqueta, ítems que se craftean ahí)
FOCO_BIOMES = {
    "Thetford": (1577816302956060834, ["Nature Staff", "Mace", "Fire Staff", "Leather Jacket", "Cloth Cowl", "War Gloves",
                                       "Shapeshifter Staffs", "Gathering Tools", "Gathering Gear", "Food", "Metal Bar"]),
    "Lymhurst": (1577815833122439260, ["Sword", "Bow", "Arcane Staff", "Leather Hood", "Leather Shoes", "Cloth"]),
    "Bridgewatch": (1577816001788252273, ["Crossbow", "Dagger", "Cursed Staff", "Plate Armor", "Cloth Sandals", "Stone Block"]),
    "Martlock": (1577816022814163085, ["Axe", "Quarterstaff", "Frost Staff", "Plate Boots", "Off-hands", "Leather"]),
    "Fort Sterling": (1577816373541998682, ["Hammer", "Spear", "Holy Staff", "Plate Helmet", "Cloth Robe", "Planks"]),
}
# Ciudad -> categoría de Discord donde se crea su ticket (un canal por ciudad elegida)
FOCO_CITY_CATEGORY_IDS = {
    "Lymhurst": 1579726498854600704,
    "Thetford": 1579726777884872814,
    "Martlock": 1579726639057608714,
    "Bridgewatch": 1579727042428149761,
    "Fort Sterling": 1579727523556622480,
}
FOCO_SPINS_LOW_SPEC = 1
FOCO_SPINS_SPEC = 3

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



async def _leave_old_guilds(bot):
    """Cuando el bot está listo, sale de los servidores de LEAVE_GUILD_IDS en los que siga (si lo vuelven a invitar, sale al próximo arranque)."""
    try:
        await bot.wait_until_ready()
        for gid, name in await guildfilter.leave_guilds(bot, LEAVE_GUILD_IDS):
            print(f"👋 El bot salió del servidor {name} ({gid})")
    except Exception as e:
        print("No pude salir de los servidores viejos:", e)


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
            await _safe_setup("regear", setup_regear, self, DB_PATH, GUILD_ID)
            await _safe_setup("gastos", setup_gastos, self, DB_PATH, GUILD_ID)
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
            await _safe_setup("lootweb", setup_lootweb, self, DB_PATH, GUILD_ID)   # avisos del Analizador de loot de la web
            await _safe_setup("emboweb", setup_emboweb, self, DB_PATH, GUILD_ID)   # embotelladas: recolector/web, días y cobros
            await _safe_setup("ctapresence", setup_ctapresence, self, DB_PATH, GUILD_ID)   # warnings de conectados de la web
            await _safe_setup("partycheck", setup_partycheck, self, DB_PATH, GUILD_ID)
            await _safe_setup("sorteos", setup_sorteos, self, DB_PATH, GUILD_ID, STAFF_ROLE_ID)
            await _safe_setup("config", setup_config, self, DB_PATH, GUILD_ID)
            await _safe_setup("panels", setup_panels, self, GUILD_ID)
            await _safe_setup("splits", setup_splits, self, DB_PATH, GUILD_ID)
            await _safe_setup("utcclock", setup_utcclock, self, DB_PATH, GUILD_ID)
            await _safe_setup("registration", _setup_registration, self, DB_PATH, GUILD_ID)
            await _safe_setup("guildcheck", setup_guildcheck, self, DB_PATH, GUILD_ID)
            await _safe_setup("actividad", setup_actividad, self, DB_PATH, GUILD_ID)
            await _safe_setup("diagnostico", setup_diagnostico, self, DB_PATH, GUILD_ID)
            await _safe_setup("expulsar", setup_expulsar, self, GUILD_ID)
            await _safe_setup("cores", setup_cores, self, DB_PATH, GUILD_ID)
            await _safe_setup("rentas", setup_rentas, self, DB_PATH, RENT_GUILD_ID, RENT_COUNCIL_ROLE_ID)
            self.loop.create_task(_report_startup_errors(self))
            self.loop.create_task(_leave_old_guilds(self))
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

def make_foco_topic(user_id: int, foco: str, items: List[str]) -> str:
    # topic de Discord: máx. 1024 caracteres (30 ítems entran de sobra)
    foco_v = _sanitize_topic_value(foco, 40)
    items_v = _sanitize_topic_value(", ".join(items), 700) or "-"
    biomes_v = ", ".join(foco_biomes_of(items)) or "-"
    return f"{FOCO_TOPIC_PREFIX}|uid={user_id}|foco={foco_v}|items={items_v}|biomas={biomes_v}"

def foco_biomes_of(items: List[str]) -> List[str]:
    """Biomas distintos de los ítems elegidos, en el orden de FOCO_BIOMES."""
    chosen = set(items)
    return [b for b, (_r, its) in FOCO_BIOMES.items() if chosen.intersection(its)]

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

def foco_items_of_topic(info: dict) -> List[str]:
    v = info.get("items") or ""
    return [x.strip() for x in v.split(",") if x.strip() and x.strip() != "-"]

async def save_foco_specs(member: discord.abc.User, specs: dict) -> str:
    """Guarda specs {ítem base: nivel} en el bot y en la web de Smogg. Devuelve un aviso si la web falló ("" si salió bien)."""
    if not specs:
        return ""
    await asyncio.to_thread(_foco_db.set_specs, DB_PATH, member.id, specs)
    try:
        import compoweb
        key = await asyncio.to_thread(_foco_db.get_config, DB_PATH, "specs_key")
        await asyncio.to_thread(compoweb.save_crafter_specs, member.id, getattr(member, "display_name", member.name), specs, key)
        return ""
    except Exception as exc:
        print(f"[foco] specs a la web de Smogg: {exc!r}")
        return "\n⚠️ No pude guardarlas en la web de Smogg (quedaron en el bot). Avisale a un administrador."

async def send_foco_spec_card(channel, member: discord.abc.User, weapons: List[str]) -> None:
    """Manda al canal la imagen con la spec de cada arma/armadura de la persona."""
    weapons = _foco_db.weapons_of(weapons)
    if not weapons:
        return
    try:
        import speccard
        specs = await asyncio.to_thread(_foco_db.get_specs, DB_PATH, member.id)
        png = await asyncio.to_thread(speccard.render, getattr(member, "display_name", member.name), weapons, specs)
        await channel.send(file=discord.File(io.BytesIO(png), filename="specs.png"), allowed_mentions=NO_MENTIONS)
    except Exception as exc:
        print(f"[foco] imagen de specs: {exc!r}")

def parse_foco_spec_inputs(inputs: List[tuple]) -> dict:
    """[(arma/armadura, TextInput)] -> {ítem base: nivel} de todos los ítems de cada línea. ValueError con la línea que no sirve."""
    out = {}
    for item, ti in inputs:
        out.update(_foco_db.parse_tree_text(item, str(ti.value)))
    return out

def foco_spec_error(exc: Exception) -> str:
    return f"❌ Revisá `{exc}`: cada línea es `Nombre: nivel`, con un nivel de 0 a {_foco_db.SPEC_MAX}."

def foco_spec_input(item: str, specs: dict) -> discord.ui.TextInput:
    """Un campo por arma/armadura: todos los ítems de su línea de crafteo, uno por línea (0 por defecto)."""
    return discord.ui.TextInput(label=f"Spec de {item} (0 a {_foco_db.SPEC_MAX})"[:45], style=discord.TextStyle.paragraph,
                                default=_foco_db.tree_text(item, specs or {}), required=True, max_length=1000)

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

def find_open_foco_channels(guild: discord.Guild, user_id: int) -> List[discord.TextChannel]:
    """Todos los tickets de foco abiertos del usuario (uno por ciudad)."""
    uid_str = str(user_id)
    return [ch for ch in guild.text_channels
            if ch.topic and parse_foco_topic(ch.topic).get("uid") == uid_str]

async def close_other_foco_tickets(guild: discord.Guild, user_id: int, keep_id: int, reason: str):
    """Al cerrar un ticket de foco se cierran los demás abiertos de esa persona."""
    for other in find_open_foco_channels(guild, user_id):
        if other.id == keep_id:
            continue
        try:
            await other.delete(reason=reason)
        except Exception:
            pass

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

def get_foco_category(guild: discord.Guild, city: Optional[str] = None) -> Optional[discord.CategoryChannel]:
    city_cat = discord.utils.get(guild.categories, id=FOCO_CITY_CATEGORY_IDS.get(city or "", 0))
    if city_cat is not None:
        return city_cat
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

    from rolesmgmt import masivo_role_problem
    problem = masivo_role_problem(ctx.guild, ctx.author, role, "dar") if role is not None else None
    if problem:
        return await ctx.reply(problem, allowed_mentions=discord.AllowedMentions.none())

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
    from rolesmgmt import masivo_role_problem
    problem = masivo_role_problem(guild, actor, role, "dar") if role is not None else None
    if problem:
        return problem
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
class FocoItemSelect(discord.ui.Select):
    """Un menú por bioma con sus ítems."""
    def __init__(self, owner: "FocoItemsView", biome: str):
        self.owner, self.biome = owner, biome
        pre = set(owner.chosen.get(biome, []))
        options = [discord.SelectOption(label=item, value=item, default=item in pre) for item in FOCO_BIOMES[biome][1]]
        super().__init__(placeholder=f"{biome}: elegí ítems", min_values=0, max_values=len(options), options=options)

    async def callback(self, interaction: discord.Interaction):
        self.owner.chosen[self.biome] = list(self.values)
        await interaction.response.defer()


class FocoItemsView(discord.ui.LayoutView):
    """Paso 1 del ticket: elegir qué craftear (un menú por bioma, varios ítems)."""
    def __init__(self, opener: discord.Member, preset: Optional[List[str]] = None):
        super().__init__(timeout=600)
        self.opener = opener
        pre = set(preset or [])   # "Agregar algo": vienen marcados los ítems del ticket anterior
        self.chosen: dict = {b: [it for it in its if it in pre] for b, (_r, its) in FOCO_BIOMES.items() if pre.intersection(its)}
        # Components v2: permite un menú por bioma + el botón (el View clásico tiene máx. 5 filas).
        self.add_item(discord.ui.TextDisplay(
            "**¿Qué querés craftear o refinar con tu foco?**\n"
            "Elegí ítems o materiales en uno o varios biomas y presioná **Continuar**. "
            "Se va a etiquetar al rol Crafter de cada bioma elegido."))
        for biome in FOCO_BIOMES:
            self.add_item(discord.ui.ActionRow(FocoItemSelect(self, biome)))
        btn = discord.ui.Button(label="Continuar", style=discord.ButtonStyle.success)
        btn.callback = self.next_step
        self.add_item(discord.ui.ActionRow(btn))

    async def next_step(self, interaction: discord.Interaction):
        items = [it for b in FOCO_BIOMES for it in self.chosen.get(b, [])]
        if not items:
            return await respond_ephemeral(interaction, "❌ Elegí al menos un ítem para craftear.")
        specs = await asyncio.to_thread(_foco_db.get_specs, DB_PATH, self.opener.id)
        await interaction.response.send_modal(FocoDonorModal(self.opener, items, specs))


class FocoDonorModal(discord.ui.Modal, title="Foco Donor"):
    foco = discord.ui.TextInput(
        label="¿Cuánto foco querés donar?",
        placeholder="Ej: 30000 o 30k",
        required=True,
        max_length=40
    )

    MAX_SPEC_INPUTS = 4   # el modal admite 5 campos: 1 de foco + 4 specs (el resto, con 📝 Cargar specs en el ticket)

    def __init__(self, opener: discord.Member, items: List[str], specs: Optional[dict] = None):
        super().__init__(timeout=None)
        self.opener = opener
        self.items = items
        self.weapons = _foco_db.weapons_of(items)
        self.spec_inputs = []
        for w in self.weapons[:self.MAX_SPEC_INPUTS]:
            ti = foco_spec_input(w, specs or {})
            self.add_item(ti)
            self.spec_inputs.append((w, ti))

    async def on_submit(self, interaction: discord.Interaction):
        if interaction.guild is None or not isinstance(interaction.user, discord.Member):
            return await respond_ephemeral(interaction, "❌ Solo disponible en el servidor.")
        amount = _foco_db.parse_amount(str(self.foco.value))
        if amount is None or amount <= 0 or amount > _foco_db.MAX_AMOUNT:
            return await respond_ephemeral(interaction, "❌ El foco tiene que ser un número (ej: 30000 o 30k).")
        try:
            new_specs = parse_foco_spec_inputs(self.spec_inputs)
        except ValueError as exc:
            return await respond_ephemeral(interaction, foco_spec_error(exc))

        guild = interaction.guild
        user_id = interaction.user.id

        # Anti-duplicado (incluye reinicios)
        existing = find_open_foco_channel(guild, user_id)
        if existing is not None:
            return await respond_ephemeral(interaction, f"❌ Ya tenés un ticket de **Foco Donor** abierto: {existing.mention}")

        await interaction.response.defer(ephemeral=True)  # crear varios canales puede pasar los 3 s
        biomes = foco_biomes_of(self.items)
        categories = {b: get_foco_category(guild, b) for b in biomes}
        if any(c is None for c in categories.values()):
            return await respond_ephemeral(
                interaction,
                "❌ No encontré la categoría de tickets de Foco Donor. Avisale a un administrador."
            )

        display_name = interaction.user.display_name
        bot_member = guild.get_member(bot.user.id) if bot.user else None
        staff_role = guild.get_role(STAFF_ROLE_ID)
        chosen = set(self.items)
        created: List[discord.TextChannel] = []

        # Un canal por ciudad, en la categoría de esa ciudad
        for biome in biomes:
            city_items = [it for it in FOCO_BIOMES[biome][1] if it in chosen]
            overwrites = {
                guild.default_role: discord.PermissionOverwrite(view_channel=False),
                interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True),
            }
            if staff_role:
                overwrites[staff_role] = discord.PermissionOverwrite(view_channel=True, send_messages=True)
            if bot_member:
                overwrites[bot_member] = discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True)
            # Rol Crafter de la ciudad: se etiqueta y tiene que poder ver el canal.
            crafter_roles = [r for r in [guild.get_role(FOCO_BIOMES[biome][0])] if r is not None]
            for role in crafter_roles:
                overwrites[role] = discord.PermissionOverwrite(view_channel=True, send_messages=True)

            channel_name = safe_foco_channel_name(f"{display_name}-{biome}")
            topic = make_foco_topic(user_id, str(self.foco.value), city_items)

            try:
                channel = await guild.create_text_channel(
                    name=channel_name,
                    category=categories[biome],
                    overwrites=overwrites,
                    topic=topic
                )
            except discord.Forbidden:
                await close_other_foco_tickets(guild, user_id, 0, "Foco donor: falló la creación de tickets")
                return await respond_ephemeral(interaction, "❌ No tengo permisos para crear canales ni configurar sus permisos.")
            except Exception:
                await close_other_foco_tickets(guild, user_id, 0, "Foco donor: falló la creación de tickets")
                return await respond_ephemeral(interaction, "❌ No pude crear el canal del ticket.")

            created.append(channel)
            active_foco_tickets[user_id] = channel.id

            embed = discord.Embed(
                title=f"💠 Foco Donor · {biome}",
                description=(
                    f"**Foco a donar:** `{self.foco.value}`\n\n"
                    f"**Quiere craftear ({biome}):** " + ", ".join(city_items) + "\n\n"
                    "Un Staff va a revisar tu donación."
                    + ("\nAl cerrar este ticket se cierran también los demás tickets de foco de esta persona."
                       if len(biomes) > 1 else "")
                ),
                color=discord.Color.blurple()
            )
            embed.set_footer(text="Smogg Foco Donor System")

            await channel.send(
                content=" ".join([interaction.user.mention] + [r.mention for r in crafter_roles]),
                embed=embed,
                view=FocoTicketActionView(),
                allowed_mentions=discord.AllowedMentions(users=True, roles=crafter_roles, everyone=False),
            )

        await asyncio.to_thread(_foco_db.save_choice, DB_PATH, user_id, self.items)
        focoweb_request_push()
        warn = await save_foco_specs(interaction.user, new_specs)
        for channel in created:
            city_items = [it for it in foco_items_of_topic(parse_foco_topic(channel.topic)) if it in _foco_db.SPEC_ITEMS]
            await send_foco_spec_card(channel, interaction.user, city_items)
        extra = ""
        if len(self.weapons) > self.MAX_SPEC_INPUTS:
            extra = "\n📝 Cargá la spec de los demás ítems con **Cargar specs** en tu ticket."
        await respond_ephemeral(interaction, "✅ Ticket(s) creado(s): " + " ".join(c.mention for c in created) + extra + warn)


@bot.tree.command(name="clave-specs", description="(Admin) Clave del bot para guardar specs en la web de Smogg", guild=GUILD_OBJ)
@app_commands.default_permissions(administrator=True)
@app_commands.describe(clave="La misma clave cuyo hash cargaste en bot_keys de Supabase (16 caracteres o más)")
async def clave_specs(interaction: discord.Interaction, clave: str):
    if not isinstance(interaction.user, discord.Member) or not interaction.user.guild_permissions.administrator:
        return await respond_ephemeral(interaction, "❌ Solo administradores.")
    clave = clave.strip()
    if len(clave) < 16:
        return await respond_ephemeral(interaction, "❌ La clave tiene que tener 16 caracteres o más.")
    await asyncio.to_thread(_foco_db.set_config, DB_PATH, "specs_key", clave, interaction.user.id)
    extra = "\nOjo: SMOGG_SPECS_KEY está cargada en el host y tiene prioridad." if os.getenv("SMOGG_SPECS_KEY") else ""
    await respond_ephemeral(interaction, "✅ Clave guardada. Las specs ahora se guardan también en la web de Smogg." + extra)


web_group = app_commands.Group(name="web", description="(Staff/Council) Quién puede entrar a la web de Smogg con Discord", guild_only=True)
bot.tree.add_command(web_group, guild=GUILD_OBJ)


async def _web_key() -> str:
    import ctaweb
    return await asyncio.to_thread(ctaweb.bot_key, DB_PATH)


@web_group.command(name="habilitar", description="Habilitar a alguien para entrar a la web de Smogg con su Discord")
@app_commands.describe(usuario="La persona", rol="staff (por defecto) = crea y edita builds, compos, mapa… · miembro = solo ve")
@app_commands.choices(rol=[app_commands.Choice(name="staff (crea y edita)", value="staff"),
                           app_commands.Choice(name="miembro (solo ve)", value="miembro")])
async def web_habilitar(interaction: discord.Interaction, usuario: discord.Member, rol: Optional[app_commands.Choice[str]] = None):
    if not isinstance(interaction.user, discord.Member) or not is_staff_or_council(interaction.user):
        return await respond_ephemeral(interaction, "❌ Solo Staff o Council.")
    if usuario.bot:
        return await respond_ephemeral(interaction, "❌ Los bots no entran a la web.")
    import webaccess
    role = rol.value if rol else "staff"
    await interaction.response.defer(ephemeral=True, thinking=True)
    try:
        await asyncio.to_thread(webaccess.enable, await _web_key(), usuario.id, role, usuario.display_name, interaction.user.id)
    except Exception as exc:
        print(f"[web] habilitar {usuario.id}: {exc!r}")
        return await interaction.followup.send(f"❌ No pude habilitarlo en la web: {exc}", ephemeral=True)
    await interaction.followup.send(f"✅ {usuario.mention} ya puede entrar a la web de Smogg con su Discord como "
                                    f"**{webaccess.ROLE_LABEL[webaccess.ROLES[role]]}**.", ephemeral=True,
                                    allowed_mentions=discord.AllowedMentions.none())


@web_group.command(name="quitar", description="Quitarle a alguien el acceso a la web de Smogg con Discord")
@app_commands.describe(usuario="La persona")
async def web_quitar(interaction: discord.Interaction, usuario: discord.User):
    if not isinstance(interaction.user, discord.Member) or not is_staff_or_council(interaction.user):
        return await respond_ephemeral(interaction, "❌ Solo Staff o Council.")
    import webaccess
    await interaction.response.defer(ephemeral=True, thinking=True)
    try:
        res = await asyncio.to_thread(webaccess.disable, await _web_key(), usuario.id)
    except Exception as exc:
        print(f"[web] quitar {usuario.id}: {exc!r}")
        return await interaction.followup.send(f"❌ No pude quitarle el acceso: {exc}", ephemeral=True)
    msg = (f"✅ {usuario.mention} ya no puede entrar a la web con su Discord." if res.get("ok")
           else f"ℹ️ {usuario.mention} no estaba habilitado en la web.")
    await interaction.followup.send(msg, ephemeral=True, allowed_mentions=discord.AllowedMentions.none())


@web_group.command(name="lista", description="Ver quién puede entrar a la web de Smogg con Discord")
async def web_lista(interaction: discord.Interaction):
    if not isinstance(interaction.user, discord.Member) or not is_staff_or_council(interaction.user):
        return await respond_ephemeral(interaction, "❌ Solo Staff o Council.")
    import webaccess
    await interaction.response.defer(ephemeral=True, thinking=True)
    try:
        rows = await asyncio.to_thread(webaccess.listing, await _web_key())
    except Exception as exc:
        print(f"[web] lista: {exc!r}")
        return await interaction.followup.send(f"❌ No pude leer la lista: {exc}", ephemeral=True)
    text = webaccess.format_list(rows)
    await interaction.followup.send(text[:1990], ephemeral=True, allowed_mentions=discord.AllowedMentions.none())


# ---------- stats de jugadores en la web (statsweb.py · migración v26 de la web) ----------
STATS_WEB_MINUTES = int(os.getenv("STATS_WEB_MINUTES", "60"))
_stats_web_last_hash = {"h": None}


async def stats_web_sync(force: bool = False) -> str:
    """Manda a Supabase la foto de stats de toda la gente registrada que está en el servidor. Si nada cambió no manda nada."""
    import statsweb
    guild = bot.get_guild(GUILD_ID)
    if guild is None:
        return "No encontré el servidor."
    key = await _web_key()
    if not key:
        return "Falta la clave del bot para la web de Smogg (/clave-specs o SMOGG_SPECS_KEY)."
    try:
        import statscard as _sc
        guild_of = _sc.member_guild
    except Exception:
        guild_of = lambda m: None
    members = {}
    for m in guild.members:                           # solo gente de Smogg o de la guild hermana (Smogged), según sus roles
        g = None if m.bot else guild_of(m)
        if g:
            members[m.id] = {"name": m.display_name, "guild": g, "role_ids": [r.id for r in m.roles]}
    payload = await asyncio.to_thread(statsweb.collect, DB_PATH, GUILD_ID, members)
    if not payload["players"]:
        return "No hay jugadores registrados en el servidor: no mando nada (la web no se vacía)."
    h =statsweb.payload_hash(payload)
    if not force and h == _stats_web_last_hash["h"]:
        return "Sin cambios desde el último envío."
    res = await asyncio.to_thread(statsweb.push, payload, key)
    _stats_web_last_hash["h"] = h
    return f"Enviados {len(payload['players'])} jugadores, {len(payload['warnings'])} warnings y {len(payload['ausencias'])} ausencias." + (
        f" ({res.get('removed', 0)} borrados que ya no están)" if isinstance(res, dict) and res.get("removed") else "")


@tasks.loop(minutes=STATS_WEB_MINUTES)
async def stats_web_loop():
    try:
        print(f"[statsweb] {await stats_web_sync()}")
    except Exception as exc:
        print(f"[statsweb] no pude mandar las stats a la web: {exc!r}")


@stats_web_loop.before_loop
async def _stats_web_wait():
    await bot.wait_until_ready()
    await asyncio.sleep(120)                               # que el resto del arranque termine primero


@web_group.command(name="stats", description="Mandar ya las stats de los jugadores a la web de Smogg")
async def web_stats(interaction: discord.Interaction):
    if not isinstance(interaction.user, discord.Member) or not is_staff_or_council(interaction.user):
        return await respond_ephemeral(interaction, "❌ Solo Staff o Council.")
    await interaction.response.defer(ephemeral=True, thinking=True)
    try:
        msg = await stats_web_sync(force=True)
    except Exception as exc:
        print(f"[statsweb] /web stats: {exc!r}")
        return await interaction.followup.send(f"❌ No pude mandar las stats: {exc}", ephemeral=True)
    await interaction.followup.send(f"✅ {msg}", ephemeral=True)


class FocoSpecsModal(discord.ui.Modal, title="Cargar specs"):
    """Spec de UNA arma o armadura: todos los ítems de su línea de crafteo. Se guarda en el bot y en la web de Smogg y se manda la imagen."""
    def __init__(self, member: discord.abc.User, weapons: List[str], current: dict, channel=None):
        super().__init__(timeout=600)
        self.member, self.channel = member, channel
        self.weapons = _foco_db.weapons_of(weapons)[:1]
        self.spec_inputs = []
        for w in self.weapons:
            ti = foco_spec_input(w, current)
            self.add_item(ti)
            self.spec_inputs.append((w, ti))

    async def on_submit(self, interaction: discord.Interaction):
        try:
            specs = parse_foco_spec_inputs(self.spec_inputs)
        except ValueError as exc:
            return await respond_ephemeral(interaction, foco_spec_error(exc))
        if not specs:
            return await respond_ephemeral(interaction, "❌ No cargaste ninguna spec.")
        await interaction.response.defer(ephemeral=True)
        warn = await save_foco_specs(self.member, specs)
        if self.channel is not None:
            await send_foco_spec_card(self.channel, self.member, self.weapons)
        elif interaction.guild is not None:   # desde el panel: se actualiza la imagen en sus tickets abiertos con esas armas
            for ch in find_open_foco_channels(interaction.guild, self.member.id):
                ch_weapons = foco_items_of_topic(parse_foco_topic(ch.topic))
                if set(ch_weapons) & set(self.weapons):
                    await send_foco_spec_card(ch, self.member, ch_weapons)
        await respond_ephemeral(interaction, f"✅ Guardé {len(specs)} spec(s)." + warn)


class FocoSpecsPickView(discord.ui.View):
    """Elegir UNA arma o armadura y abrir su formulario. Panel: un menú de armas y otro de armaduras (máx. 25 opciones por menú).
    Ticket con varios ítems con spec: un menú con los ítems de ese ticket."""
    def __init__(self, member: discord.abc.User, current: dict, items: Optional[List[str]] = None, channel=None):
        super().__init__(timeout=300)
        self.member, self.current, self.channel = member, current, channel
        groups = ([("un ítem", items)] if items else
                  [("un arma", list(_foco_db.WEAPON_MAIN)), ("una armadura u off-hand", list(_foco_db.ARMOR_MAIN) + list(_foco_db.OFFHAND_MAIN)),
                   ("un material de refinamiento", list(_foco_db.REFINE_MAIN))])
        for name, its in groups:
            options = [discord.SelectOption(label=w, value=w, description=f"Rama main: {_foco_db.SPEC_ITEMS[w][1]}"
                                            + (f" · ahora {current[_foco_db.SPEC_ITEMS[w][0]]}" if _foco_db.SPEC_ITEMS[w][0] in current else ""))
                       for w in its]
            sel = discord.ui.Select(placeholder=f"Elegí {name}", min_values=1, max_values=1, options=options)
            sel.callback = self._picked(sel)
            self.add_item(sel)

    def _picked(self, sel: discord.ui.Select):
        async def cb(interaction: discord.Interaction):
            await interaction.response.send_modal(FocoSpecsModal(self.member, list(sel.values), self.current, channel=self.channel))
        return cb


class FocoRepeatView(discord.ui.View):
    """Ya abrió un ticket antes: ¿lo mismo que antes o agrega algo?"""
    def __init__(self, opener: discord.Member, previous: List[str], specs: dict):
        super().__init__(timeout=300)
        self.opener, self.previous, self.specs = opener, previous, specs

    @discord.ui.button(label="Lo mismo que antes", style=discord.ButtonStyle.success)
    async def same(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(FocoDonorModal(self.opener, self.previous, self.specs))

    @discord.ui.button(label="Agregar algo", style=discord.ButtonStyle.primary)
    async def add(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(view=FocoItemsView(self.opener, self.previous), ephemeral=True)

class FocoSpecView(discord.ui.View):
    """Al cerrar exitoso: quien cierra elige si el crafter fue de baja spec (1 tirada) o con spec (3)."""
    def __init__(self, foco_default: Optional[int]):
        super().__init__(timeout=300)
        self.foco_default = foco_default

    @discord.ui.button(label=f"Baja spec ({FOCO_SPINS_LOW_SPEC} Wujupón)", style=discord.ButtonStyle.secondary)
    async def low_spec(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(FocoCloseModal(self.foco_default, FOCO_SPINS_LOW_SPEC))

    @discord.ui.button(label=f"Con spec ({FOCO_SPINS_SPEC} Wujupones)", style=discord.ButtonStyle.success)
    async def spec(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(FocoCloseModal(self.foco_default, FOCO_SPINS_SPEC))


class FocoCloseModal(discord.ui.Modal, title="Cerrar donación de foco"):
    foco_donado = discord.ui.TextInput(
        label="Foco donado (para /stats)",
        placeholder="Ej: 30000 o 30k",
        required=True,
        max_length=20
    )
    tiradas = discord.ui.TextInput(
        label=f"Tiradas de Wujupón (0 a {FOCO_SPINS_MAX})",
        required=True,
        max_length=2
    )

    def __init__(self, foco_default: Optional[int] = None, spins: int = FOCO_SPINS_LOW_SPEC):
        super().__init__()
        self.spins = spins
        self.tiradas.default = str(spins)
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
            n = -1
        if not 0 <= n <= FOCO_SPINS_MAX:
            return await respond_ephemeral(interaction, f"❌ Las tiradas tienen que ser un número de 0 a {FOCO_SPINS_MAX}.")
        foco_amount = _foco_db.parse_amount(str(self.foco_donado.value))
        if foco_amount is None or foco_amount > _foco_db.MAX_AMOUNT:
            return await respond_ephemeral(interaction, "❌ El foco donado tiene que ser un número (ej: 30000 o 30k).")

        info = parse_foco_topic(ch.topic)
        uid = info.get("uid")
        foco = info.get("foco", "N/D")
        item = info.get("items") or info.get("t6") or info.get("item", "N/D")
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

        await close_other_foco_tickets(interaction.guild, int(uid), ch.id,
                                       f"Foco donor: cerrado junto con {ch.name} por {interaction.user}")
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
        is_staff = staff_role is not None and staff_role in interaction.user.roles
        if (interaction.data or {}).get("custom_id") == "foco_ticket_specs":
            if is_staff or parse_foco_topic(getattr(interaction.channel, "topic", None)).get("uid") == str(interaction.user.id):
                return True
            await respond_ephemeral(interaction, "❌ Solo quien abrió el ticket puede cargar sus specs.")
            return False
        if not is_staff:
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
        await interaction.response.send_message("¿El crafter fue de baja spec o con spec?",
                                                view=FocoSpecView(_foco_db.parse_amount(info.get("foco"))), ephemeral=True)

    @discord.ui.button(
        label="📝 Cargar specs",
        style=discord.ButtonStyle.primary,
        custom_id="foco_ticket_specs"
    )
    async def foco_specs(self, interaction: discord.Interaction, button: discord.ui.Button):
        info = parse_foco_topic(getattr(interaction.channel, "topic", None))
        weapons = _foco_db.weapons_of(foco_items_of_topic(info))
        if not weapons or not info.get("uid"):
            return await respond_ephemeral(interaction, "❌ Este ticket no tiene armas, armaduras, off-hands ni materiales para cargar spec.")
        member = interaction.guild.get_member(int(info["uid"])) or interaction.user
        current = await asyncio.to_thread(_foco_db.get_specs, DB_PATH, member.id)
        if len(weapons) > 1:   # se carga de a una arma o armadura: primero se elige cuál
            return await interaction.response.send_message(
                "¿De qué arma, armadura, off-hand o material querés cargar la spec?", ephemeral=True,
                view=FocoSpecsPickView(member, current, items=weapons, channel=interaction.channel))
        await interaction.response.send_modal(FocoSpecsModal(member, weapons, current, channel=interaction.channel))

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
        item = next((info.get(k) for k in ("items", "quiero") if info.get(k) not in (None, "", "-")), info.get("item", "ese ítem"))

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

        await close_other_foco_tickets(interaction.guild, int(uid), ch.id,
                                       f"Foco donor: cerrado junto con {ch.name} por {interaction.user}")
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

        # Ya abrió un ticket antes (desde que se guarda la elección): ¿lo mismo que antes o agrega algo?
        valid = {it for _r, its in FOCO_BIOMES.values() for it in its}
        previous = [it for it in await asyncio.to_thread(_foco_db.last_choice, DB_PATH, user_id) if it in valid]
        if previous:
            specs = await asyncio.to_thread(_foco_db.get_specs, DB_PATH, user_id)
            return await interaction.response.send_message(
                "En tu ticket anterior elegiste: **" + ", ".join(previous) + "**.\n¿Querés lo mismo que antes o agregar algo?",
                view=FocoRepeatView(interaction.user, previous, specs), ephemeral=True)

        # Paso 1: elegir ítems (un menú por bioma); "Continuar" abre el modal del foco y crea el canal
        await interaction.response.send_message(view=FocoItemsView(interaction.user), ephemeral=True)

    @discord.ui.button(
        label="📝 Cargar specs",
        style=discord.ButtonStyle.primary,
        custom_id="open_foco_specs"
    )
    async def open_specs(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.guild is None or not isinstance(interaction.user, discord.Member):
            return await respond_ephemeral(interaction, "❌ Solo disponible en el servidor.")
        current = await asyncio.to_thread(_foco_db.get_specs, DB_PATH, interaction.user.id)
        await interaction.response.send_message("¿De qué arma, armadura, off-hand o material querés cargar la spec?",
                                                view=FocoSpecsPickView(interaction.user, current), ephemeral=True)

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
            focoweb_request_push()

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
    _splits_mod.set_split_listener(lambda cta_id: ctaweb_request_push(int(cta_id)))   # la web muestra el split de cada CTA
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
# Las composiciones, CTA y reservas se guardan en SQLite usando la base existente.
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
        # Respuestas al terminar la CTA: NULL = no se preguntó (CTA vieja o /content), 0 = no, 1 = sí.
        db_ensure_column(conn, "cta_runs", "has_killboard", "INTEGER")
        db_ensure_column(conn, "cta_runs", "has_loot", "INTEGER")
        db_ensure_column(conn, "cta_runs", "close_reminded", "INTEGER")   # 1 = ya se le mandó el MD de «cerrala» a quien la lanzó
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


cta_db_init()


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


CTA_CORE_ROLE_ID = permisos.LEGACY_ROLE_ID          # Core: puede reemplazar en /cta a quien no tenga Core (con confirmación)


def cta_has_core(member) -> bool:
    return any(r.id == CTA_CORE_ROLE_ID for r in getattr(member, "roles", []) or [])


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
CTA_RESET_MAX_SLOTS = 300        # /cta y /reset pueden crecer con !agregarparty hasta acá (= splits_db.MAX_PEOPLE: más no entra en el split)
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


CTA_NO_TIMER_CLOSE = datetime(9999, 1, 1, tzinfo=timezone.utc)   # /cta sin tiempo: closes_at queda acá hasta que se cierra con el botón
CTA_RESET_ARCHIVE_MINUTES = 10080      # /reset dura más de un día: su hilo se archiva a los 7 días (el de /cta, a las 24 h)


def cta_is_reset(run: Optional[dict]) -> bool:
    """True si la CTA se publicó con /reset (es una CTA normal, fijada en el canal donde se mandó y de varios días)."""
    try:
        return bool(run) and bool(json.loads(run.get("snapshot_json") or "{}").get("reset"))
    except (ValueError, TypeError, AttributeError):
        return False


def cta_thread_archive_minutes(run: Optional[dict]) -> int:
    return CTA_RESET_ARCHIVE_MINUTES if cta_is_reset(run) else 1440


def cta_has_timer(run) -> bool:
    """False en las /cta sin tiempo (la inscripción se cierra con el botón «Cerrar inscripciones»)."""
    return _cta_parse_dt(run["closes_at"]) < CTA_NO_TIMER_CLOSE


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


def cta_core_takeover(run_id: int, core_id: int, victim_id: int, slot_key: str):
    """Un Core toma la posición de alguien sin Core: saca al ocupante y anota (o mueve) al Core, todo atómico.
    Devuelve (código, dato): closed · other(id del ocupante actual) · locked(clave actual del Core) · same · replaced(clave anterior del Core o None)."""
    with db_immediate() as conn:
        run = conn.execute("SELECT status, closes_at FROM cta_runs WHERE id=?", (run_id,)).fetchone()
        if not run or run[0] != "open" or _cta_parse_dt(run[1]) <= datetime.now(timezone.utc):
            return ("closed", None)
        existing = conn.execute("SELECT slot_key, assigned_by FROM cta_signups WHERE cta_id=? AND user_id=?",
                                (run_id, core_id)).fetchone()
        if existing and existing[0] == slot_key:
            return ("same", None)
        occupant = conn.execute("SELECT user_id FROM cta_signups WHERE cta_id=? AND slot_key=?", (run_id, slot_key)).fetchone()
        if occupant and int(occupant[0]) != victim_id:
            return ("other", int(occupant[0]))
        if existing and existing[1] is not None:
            return ("locked", existing[0])
        conn.execute("DELETE FROM cta_signups WHERE cta_id=? AND slot_key=?", (run_id, slot_key))
        if existing:
            conn.execute("UPDATE cta_signups SET slot_key=?, signed_at=?, chosen_option=NULL WHERE cta_id=? AND user_id=?",
                         (slot_key, cta_now_iso(), run_id, core_id))
            return ("replaced", existing[0])
        conn.execute("INSERT INTO cta_signups(cta_id,slot_key,user_id,signed_at) VALUES (?,?,?,?)",
                     (run_id, slot_key, core_id, cta_now_iso()))
        return ("replaced", None)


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
    """Botones para que quien se anota en una posición con varias opciones elija cuál juega. Solo los puede usar esa persona.
    Con `signup` (dict con message, run, member, slot) la inscripción recién se hace al elegir: sin opción no queda anotado."""
    def __init__(self, run_id: int, user_id: int, slot_key: str, number: int, options: list, signup: Optional[dict] = None):
        super().__init__(timeout=600)
        self.run_id, self.user_id, self.slot_key, self.number, self.signup = run_id, user_id, slot_key, number, signup
        for opt in options[:25]:
            b = discord.ui.Button(label=opt[:80], style=discord.ButtonStyle.secondary)
            b.callback = self._make_cb(opt)
            self.add_item(b)

    def _make_cb(self, option: str):
        async def cb(interaction: discord.Interaction):
            if interaction.user.id != self.user_id:
                return await interaction.response.send_message("Esta elección no es para vos.", ephemeral=True)
            if self.signup is not None:
                return await self._signup_with(interaction, option)
            ok = await asyncio.to_thread(cta_set_signup_option, self.run_id, self.user_id, self.slot_key, option)
            self.stop()
            text = (f"✅ <@{self.user_id}> juega la posición {self.number} como **{discord.utils.escape_markdown(option)}**." if ok
                    else f"Ya no estás anotado en la posición {self.number}.")
            await interaction.response.edit_message(content=text, view=None, allowed_mentions=CTA_NO_PINGS)
            if ok:
                cta_request_board_refresh(self.run_id)
        return cb

    async def _signup_with(self, interaction: discord.Interaction, option: str):
        """Anota a la persona en la posición ya con la opción elegida."""
        self.stop()
        sg = self.signup
        run, member, slot = sg["run"], sg["member"], sg["slot"]
        try:
            code, extra = await asyncio.to_thread(cta_try_signup, self.run_id, self.user_id, self.slot_key)
        except sqlite3.Error as exc:
            print(f"CTA #{self.run_id}: error guardando inscripción: {exc}")
            code, extra = "error", None
        opt = discord.utils.escape_markdown(option)
        role_label = f"{slot['role_name']} (Party {slot['party_no']})"
        if code in ("joined", "moved", "same"):
            await asyncio.to_thread(cta_set_signup_option, self.run_id, self.user_id, self.slot_key, option)
            if code == "joined":
                cta_audit(int(run["guild_id"]), self.user_id, "signup", self.run_id, self.slot_key)
                text = f"✅ <@{self.user_id}> quedó anotado en la posición {self.number} · {role_label} como **{opt}**."
            elif code == "moved":
                old_no = cta_number_of_slot_key(json.loads(run["snapshot_json"])["slots"], extra)
                cta_audit(int(run["guild_id"]), self.user_id, "move_signup", self.run_id, f"{extra}->{self.slot_key}")
                text = f"✅ <@{self.user_id}> pasó de la posición {old_no} a la {self.number} · {role_label} como **{opt}**."
            else:
                text = f"✅ <@{self.user_id}> juega la posición {self.number} como **{opt}**."
            cta_request_board_refresh(self.run_id)
        elif code == "closed":
            text = "🔒 Las inscripciones de esta CTA ya están cerradas."
        elif code == "occupied":
            text = f"La posición {self.number} ya la tomó <@{extra}>. Elegí otra."
        elif code == "locked":
            text = "Un organizador te asignó tu plaza. Pedile a él que la cambie."
        else:
            text = "No pude guardar tu inscripción. Probá de nuevo en unos segundos."
        await interaction.response.edit_message(content=text, view=None, allowed_mentions=CTA_NO_PINGS)
        if code in ("joined", "moved"):
            try:
                await sg["message"].add_reaction("✅")
            except Exception:
                pass
            await cta_flex_notice(sg["message"], run, member, slot)


class CTACoreReplaceView(discord.ui.View):
    """El Core se anota en una posición ocupada por alguien sin Core: le pregunta si quiere sacarlo y ponerse él.
    Si acepta, avisa al reemplazado por MD y lo etiqueta en el hilo."""
    def __init__(self, message: discord.Message, run: dict, slot: dict, number: int, victim_id: int):
        super().__init__(timeout=300)
        self.message, self.run, self.slot, self.number, self.victim_id = message, run, slot, number, victim_id
        self.member = message.author

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.member.id:
            await interaction.response.send_message("Esta pregunta no es para vos.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Sí, reemplazar", style=discord.ButtonStyle.danger)
    async def yes(self, interaction: discord.Interaction, _b: discord.ui.Button):
        self.stop()
        run_id, key, victim_id = int(self.run["id"]), cta_slot_key(self.slot), self.victim_id
        guild = interaction.guild
        victim = guild.get_member(victim_id) if guild else None
        if cta_has_core(victim):
            return await interaction.response.edit_message(content=f"<@{victim_id}> tiene Core: no se lo puede reemplazar.",
                                                           view=None, allowed_mentions=CTA_NO_PINGS)
        try:
            code, extra = await asyncio.to_thread(cta_core_takeover, run_id, self.member.id, victim_id, key)
        except sqlite3.Error as exc:
            print(f"CTA #{run_id}: error en el reemplazo Core: {exc}")
            code, extra = "error", None
        role_label = f"{self.slot['role_name']} (Party {self.slot['party_no']})"
        texts = {"closed": "🔒 Las inscripciones de esta CTA ya están cerradas.",
                 "other": f"La posición {self.number} ahora la ocupa <@{extra}>. Probá de nuevo.",
                 "locked": "Un organizador te asignó tu plaza. Pedile a él que la cambie.",
                 "same": f"Ya estás anotado en la posición {self.number}.",
                 "error": "No pude guardar el cambio. Probá de nuevo en unos segundos."}
        if code != "replaced":
            return await interaction.response.edit_message(content=texts[code], view=None, allowed_mentions=CTA_NO_PINGS)
        cta_audit(int(self.run["guild_id"]), self.member.id, "core_replace_signup", run_id,
                  f"{key}; replaced={victim_id}" + (f"; from={extra}" if extra else ""))
        cta_request_board_refresh(run_id)
        await interaction.response.edit_message(
            content=f"✅ {self.member.mention} tomó la posición {self.number} · {role_label}.", view=None, allowed_mentions=CTA_NO_PINGS)
        channel = self.message.channel
        try:
            await channel.send(f"⚠️ <@{victim_id}>, fuiste reemplazado en la posición {self.number} · {role_label} por "
                               f"{self.member.mention} (Core). Anotate en otra posición.",
                               allowed_mentions=discord.AllowedMentions(users=[discord.Object(victim_id)]))
        except discord.HTTPException as exc:
            print(f"CTA #{run_id}: no pude avisar en el hilo al reemplazado {victim_id}: {exc!r}")
        try:
            user = victim or await bot.fetch_user(victim_id)
            title = self.run.get("title") or f"CTA #{run_id}"
            await user.send(f"⚠️ En **{discord.utils.escape_markdown(title)}** te reemplazó {self.member.display_name} (Core) "
                            f"en la posición {self.number} · {role_label}. Anotate en otra posición: {channel.jump_url}")
        except (discord.HTTPException, AttributeError) as exc:
            print(f"CTA #{run_id}: no pude mandar MD al reemplazado {victim_id}: {exc!r}")
        try:
            await self.message.add_reaction("✅")
        except discord.HTTPException:
            pass
        await cta_flex_notice(self.message, self.run, self.member, self.slot)
        await cta_ask_slot_option(self.message, run_id, self.member, self.slot, self.number)

    @discord.ui.button(label="No", style=discord.ButtonStyle.secondary)
    async def no(self, interaction: discord.Interaction, _b: discord.ui.Button):
        self.stop()
        await interaction.response.edit_message(content=f"Listo, no reemplazaste a nadie en la posición {self.number}.",
                                                view=None, allowed_mentions=CTA_NO_PINGS)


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
        status = ((f"🟢 **Inscripciones abiertas** · cierran <t:{int(closes.timestamp())}:R>\n" if cta_has_timer(run) else
                   "🟢 **Inscripciones abiertas** · las cierra quien publicó la CTA o el Council\n")
                  + f"Para anotarte, escribí el número de tu posición en {thread_ref}.")
    elif run.get("final_state") == "finished":
        status = f"🏁 **{cta_word(run)} finalizado** · esta es la composición final" if run.get("kind") == "content" else "🏁 **CTA finalizada** · esta es la composición final"
    else:
        status = ("🔒 **Inscripciones cerradas** · esta es la composición final" if run.get("kind") == "content" else
                  "🔒 **Inscripciones cerradas** · esta es la composición final · el masseo sigue hasta que Council o Caller cierren la CTA")
    builds_line = f"\n🔗 [Builds]({snapshot['builds_url']})" if snapshot.get("builds_url") else ""
    legacy_line = ""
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
    guild = bot.get_guild(int(guild_id))
    roles_of = {}                                  # integrar una bomb también es tener su rol (igual que al anotarse)
    for u in bombs:
        m = guild.get_member(int(u)) if guild is not None else None
        roles_of[u] = {r.id for r in m.roles} if m is not None else set()

    def in_group(u, g) -> bool:
        return u in g["members"] or g.get("role_id") in roles_of.get(u, set())

    for g in groups:
        ids = [u for u in bombs if (chosen[u] == g["id"] if chosen.get(u) in valid else in_group(u, g))]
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
        + (f"• ⏳ Los primeros {CTA_LEGACY_MINUTES} minutos la **Party 1** es solo para el rol Legacy.\n"
           if json.loads(run["snapshot_json"]).get("legacy_first") else "") +
        (f"• 🔒 La **{cu.parties_text(cu.locked_parties(json.loads(run['snapshot_json'])))}** se abren cuando las demás parties estén completas "
         f"(Staff: `!abrirparties` las abre antes).\n"
         if cu.locked_parties(json.loads(run["snapshot_json"])) else "") +
        ("• ⚔ En la **Party 3 y 4** los **DPS** se habilitan cuando se completen los demás roles de esas parties.\n"
         if json.loads(run["snapshot_json"]).get("dps_last") else "") +
        (f"• Las inscripciones cierran <t:{int(closes.timestamp())}:R>.\n" if cta_has_timer(run) else
         "• Las inscripciones las cierra quien publicó la CTA o el Council con el botón «Cerrar inscripciones».\n") +
        f"• La lista de parties y el contador de anotados están en el panel principal, arriba del hilo. Se actualiza sola.\n"
        f"• Al cerrar la inscripción se arma el hilo del split con la lista de anotados."
    )


def cta_commands_text(run: dict) -> str:
    """Comandos «!» del hilo de la CTA, con una línea de qué hace cada uno (se publica al abrir el hilo)."""
    cmds = ([("`!agregartiempo [minutos]`", "suma tiempo a la inscripción (10 min si no ponés cuántos; ej: `!agregartiempo 15` o `1h`).")]
            if cta_has_timer(run) else [])
    cmds += [("`!voice`", "quién está en el canal de voz sin anotarse (sin contar a los de bomb) y quién está anotado sin estar en voz.")]
    if run.get("kind") != "content":
        cmds += [("`!cerrarparties <números>`", "cierra parties hasta que las demás estén completas (ej: `!cerrarparties 4 5`)."),
                 ("`!abrirparties [números]`", "abre las parties cerradas (sin números, todas; ej: `!abrirparties 5`)."),
                 ("`!lock @Rol` · `!unlock [@Rol]`", "quien tenga ese rol solo puede anotarse en posiciones de ese rol / lo quita (`!unlock` solo, todos)."),
                 ("`!libre @Rol` · `!nolibre [@Rol]`", "cualquiera puede anotarse en posiciones de ese rol aunque no lo tenga / lo quita."),
                 ("`!flex [@Rol]`", "anotados en posiciones que no son de su rol main."),
                 ("`!agregarparty [número]`", f"copia esa party (sin número, la última) y la agrega al final, hasta {CTA_RESET_MAX_SLOTS} posiciones.")]
    return "🛠️ **Comandos del hilo (Staff, Caller, Council)**\n" + "\n".join(f"• {c}: {d}" for c, d in cmds)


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
    ctaweb_request_push(run_id)                      # copia para la web de Smogg (agrupada, en segundo plano)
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


# ---- CTA en la web de Smogg (solo para ver): copia de la composición y los anotados (ctaweb.py, migración v16 de la web) ----
CTAWEB_DELAY = 10.0              # agrupa los cambios de 10 s en un solo envío
CTAWEB_RETRY = 120.0             # si Supabase falla, se reintenta una vez más tarde
ctaweb_tasks: dict = {}
ctaweb_dirty: set = set()
ctaweb_sent: dict = {}           # run_id -> hash de lo último que se mandó (no se repite si no cambió nada)
ctaweb_warned: set = set()


def ctaweb_request_push(run_id: int, delay: float = CTAWEB_DELAY):
    """Pide mandar la CTA a la web. Nunca frena ni rompe la CTA en Discord."""
    try:
        task = ctaweb_tasks.get(run_id)
        if task is not None and not task.done():
            ctaweb_dirty.add(run_id)
            return
        ctaweb_tasks[run_id] = asyncio.create_task(_ctaweb_worker(run_id, delay))
    except RuntimeError:                             # sin loop de asyncio (pruebas)
        pass


async def _ctaweb_worker(run_id: int, delay: float):
    import ctaweb
    retried = False
    while True:
        await asyncio.sleep(delay)
        ctaweb_dirty.discard(run_id)
        try:
            key = await asyncio.to_thread(ctaweb.bot_key, DB_PATH)
            if not key:
                if "nokey" not in ctaweb_warned:
                    ctaweb_warned.add("nokey")
                    print("[ctaweb] sin clave del bot (/clave-specs o SMOGG_SPECS_KEY): las CTA no se mandan a la web")
                return
            raw = await asyncio.to_thread(ctaweb.collect, DB_PATH, run_id)
            if raw is None:
                return
            guild = bot.get_guild(int(raw["run"]["guild_id"]))
            names_map = {}                           # nombre visible en el servidor (sin escapar: la web lo muestra como texto)
            for u in ctaweb.user_ids(raw):
                m = guild.get_member(u) if guild is not None else None
                if m is not None:
                    names_map[u] = m.display_name
            payload = ctaweb.build_payload(raw, int(raw["run"]["guild_id"]), names_map)
            h = ctaweb.payload_hash(payload)
            if ctaweb_sent.get(run_id) != h:
                await asyncio.to_thread(ctaweb.push, payload, key)
                ctaweb_sent[run_id] = h
        except Exception as exc:
            print(f"[ctaweb] CTA #{run_id}: no pude mandarla a la web: {exc!r}")
            if not retried:
                retried, delay = True, CTAWEB_RETRY
                continue
        if run_id not in ctaweb_dirty:
            break
        delay = CTAWEB_DELAY


# ---- Foco Donor en la web de Smogg: quién tiene un ticket abierto (focoweb.py, migración v19 de la web) ----
FOCOWEB_DELAY = 5.0              # agrupa aperturas/cierres seguidos en un solo envío
FOCOWEB_RETRY = 120.0
focoweb_state: dict = {"task": None, "dirty": False, "sent": None, "warned": False}


def focoweb_request_push(delay: float = FOCOWEB_DELAY):
    """Pide mandar a la web la lista de tickets de Foco Donor abiertos. Nunca frena ni rompe los tickets en Discord."""
    try:
        task = focoweb_state["task"]
        if task is not None and not task.done():
            focoweb_state["dirty"] = True
            return
        focoweb_state["task"] = asyncio.create_task(_focoweb_worker(delay))
    except RuntimeError:                             # sin loop de asyncio (pruebas)
        pass


async def _focoweb_worker(delay: float):
    import ctaweb
    import focoweb
    retried = False
    while True:
        await asyncio.sleep(delay)
        focoweb_state["dirty"] = False
        try:
            key = await asyncio.to_thread(ctaweb.bot_key, DB_PATH)
            if not key:
                if not focoweb_state["warned"]:
                    focoweb_state["warned"] = True
                    print("[focoweb] sin clave del bot (/clave-specs o SMOGG_SPECS_KEY): los tickets de foco no se mandan a la web")
                return
            guild = bot.get_guild(GUILD_ID)
            if guild is None:
                return

            def name_of(uid: int):
                m = guild.get_member(uid)
                return m.display_name if m is not None else None

            chans = [(ch.topic, ch.created_at.isoformat() if ch.created_at else None)
                     for ch in guild.text_channels if ch.topic and ch.topic.startswith(f"{FOCO_TOPIC_PREFIX}|")]
            tickets = focoweb.build_tickets(chans, name_of)
            if tickets != focoweb_state["sent"]:
                await asyncio.to_thread(focoweb.push, tickets, key)
                focoweb_state["sent"] = tickets
        except Exception as exc:
            print(f"[focoweb] no pude mandar los tickets de foco a la web: {exc!r}")
            if not retried:
                retried, delay = True, FOCOWEB_RETRY
                continue
        if not focoweb_state["dirty"]:
            break
        delay = FOCOWEB_DELAY


async def cta_close_run(run_id: int, reason="timeout"):
    run = cta_run_get(run_id)
    if not run or run["status"] != "open":
        return
    now_iso = cta_now_iso()
    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        cur = conn.execute("UPDATE cta_runs SET status='closed', closed_at=?, closes_at=? WHERE id=? AND status='open'",
                           (now_iso, run["closes_at"] if cta_has_timer(run) else now_iso, run_id))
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
        # el split y el panel de combatlog de una CTA se crean al terminarla, solo si hay loot para splitear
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
            "Acá llegan los archivos de combatlog que se suben con el botón, con los datos de la CTA (solo lo ve la administración)")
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


def cta_combatlog_info_text(run: dict, user) -> str:
    """Datos de la CTA que acompañan al archivo en el canal de combatlogs."""
    lines = [f"📎 Combatlog de **{discord.utils.escape_markdown(cta_run_title(run))}** · CTA #{run['id']}"]
    try:
        lines.append(f"📅 Fecha: <t:{int(_cta_parse_dt(run['created_at']).timestamp())}:f>")
    except Exception:
        pass
    if run.get("created_by"):
        lines.append(f"📣 Caller: <@{int(run['created_by'])}>")
    if run.get("kind") != "combatlog" and (run.get("thread_id") or run.get("channel_id")):
        lines.append(f"🔗 https://discord.com/channels/{run['guild_id']}/{run.get('thread_id') or run['channel_id']}")
    lines.append(f"👤 Subido por {user.mention} (**{discord.utils.escape_markdown(user.display_name)}**) · <t:{int(time.time())}:f>")
    return "\n".join(lines)


async def cta_combatlog_upload(interaction: discord.Interaction, cta_id: int, files) -> None:
    """Envío del formulario: reenvía los archivos al canal de combatlogs con los datos de la CTA, avisa en el hilo público, cierra la tarea y da la tirada."""
    if not can_upload_logs(interaction.user):
        return await interaction.response.send_message("🔒 No tenés permiso para subir logs.", ephemeral=True)
    if not files:
        return await interaction.response.send_message("❌ No llegó ningún archivo.", ephemeral=True)
    run = cta_run_get(cta_id)
    if not run:
        return await interaction.response.send_message("No encontré esta CTA.", ephemeral=True)
    run = dict(run)
    await interaction.response.defer(ephemeral=True, thinking=True)
    ch = await cta_combatlog_channel(interaction.guild, "combatlog_privado")
    if ch is None:
        return await interaction.followup.send("❌ No pude guardar el archivo (no encuentro el canal de combatlogs). Avisale a un admin.", ephemeral=True)
    try:
        out = [await a.to_file() for a in files]
    except Exception as exc:
        print(f"CTA #{cta_id}: no pude descargar el combatlog: {exc!r}")
        return await interaction.followup.send("❌ No pude descargar el archivo. Probá de nuevo.", ephemeral=True)
    user = interaction.user
    try:
        await ch.send(cta_combatlog_info_text(run, user), files=out, allowed_mentions=CTA_NO_PINGS)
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
        cur = conn.execute("UPDATE cta_runs SET split_state=-1 WHERE id=? AND status='closed' AND track=1 AND split_state IS NULL "
                           "AND has_loot=1", (run_id,))     # CTA y /content: solo si al terminarla dijeron que hay loot
        claimed = cur.rowcount
        conn.commit()
    if not claimed:
        return None
    run = cta_run_get(run_id)
    thread = await cta_get_thread(run)

    async def say(text: str):
        nonlocal result
        result = text
        if thread is not None:
            try:
                await thread.send(text, allowed_mentions=CTA_NO_PINGS)
            except Exception:
                pass

    result = None
    cog = bot.get_cog("SplitsCog")
    if cog is None:
        db_execute("UPDATE cta_runs SET split_state=NULL WHERE id=?", (run_id,))     # se reintenta al reconectar
        return "⚠️ El módulo de splits no está cargado: el split se crea cuando vuelva."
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
        return result
    db_execute("UPDATE cta_runs SET split_state=?  WHERE id=?", (int(split.id), run_id))
    ctaweb_request_push(run_id)                                                         # la web muestra el split de la CTA
    cta_audit(int(run["guild_id"]), int(run["created_by"]), "cta_split_created", run_id, f"split={split.id}; anotados={len(user_ids)}")
    link = getattr(msg, "jump_url", None) if msg is not None else None
    await say(f"📊 Generé el split de {'este contenido' if is_content else 'esta CTA'} con **{len(user_ids)}** anotado(s)" + (f": {link}" if link else ".") +
              " No se creó ningún rol. Si te anotás ahora, el organizador decide si te suma al split.")
    return result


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
    """Botones para que quien integra varias bombs elija con cuál juega esta CTA. Solo los puede usar esa persona.
    Con `join` la anotación como Bomb recién se hace al elegir (sin elegir bomb no queda anotado)."""
    def __init__(self, run_id: int, user_id: int, groups: list, join: bool = False, panel_id: Optional[int] = None, react_to=None):
        super().__init__(timeout=600)
        self.run_id, self.user_id = run_id, user_id
        self.join, self.panel_id, self.react_to = join, panel_id, react_to
        for g in groups[:25]:
            b = discord.ui.Button(label=str(g["name"])[:80], style=discord.ButtonStyle.secondary, emoji="💣")
            b.callback = self._make_cb(int(g["id"]), str(g["name"]))
            self.add_item(b)

    def _make_cb(self, bomb_id: int, name: str):
        async def cb(interaction: discord.Interaction):
            if interaction.user.id != self.user_id:
                return await interaction.response.send_message("Esta elección no es para vos.", ephemeral=True)
            self.stop()
            prefix = ""
            if self.join:
                joined = await cta_bomb_join(interaction.user, self.run_id, self.panel_id)
                if not joined.startswith(("💣", "✅")):
                    return await interaction.response.edit_message(content=joined, view=None, allowed_mentions=CTA_NO_PINGS)
                prefix = joined + "\n"
                if self.react_to is not None:
                    try:
                        await self.react_to.add_reaction("💣")
                    except Exception:
                        pass
            ok = await asyncio.to_thread(cu.bomb_set_group, DB_PATH, self.run_id, self.user_id, bomb_id)
            text = prefix + (f"💣 <@{self.user_id}> juega esta CTA con **{discord.utils.escape_markdown(name)}**." if ok else "Ya no estás anotado como Bomb en esta CTA.")
            await interaction.response.edit_message(content=text, view=None, allowed_mentions=CTA_NO_PINGS)
            if ok:
                cta_request_board_refresh(self.run_id)
        return cb


async def cta_bomb_ask_group(user, run_id: int, join: bool = False, panel_id: Optional[int] = None, react_to=None):
    """Si la persona integra 2 o más bombs: (texto, vista) para preguntarle con cuál juega. Si no, None.
    Con `join` todavía no está anotada: se anota recién al elegir la bomb."""
    run = cta_run_get(run_id)
    if not run or not isinstance(user, discord.Member):
        return None
    if join and BOMB_ROLE_ID not in {r.id for r in user.roles}:
        return None                                   # sin el rol: que cta_bomb_join dé el error de siempre
    groups = await asyncio.to_thread(cta_member_bombs, user, int(run["guild_id"]))
    if len(groups) < 2:
        return None
    return (f"💣 {user.mention}, estás en varias bombs: ¿con cuál jugás **{cta_run_title(run)}**?"
            + (" No quedás anotado como Bomb hasta que elijas." if join else ""),
            BombChoiceView(run_id, user.id, groups, join=join, panel_id=panel_id, react_to=react_to))


async def cta_bomb_join_first_ask(channel, user, run_id: int, panel_id: Optional[int] = None, react_to=None) -> bool:
    """Anotación propia como Bomb: si integra varias bombs, pregunta primero con cuál juega (en `channel`) y no lo anota todavía.
    True si preguntó (quien llama no tiene que anotarlo)."""
    ask = await cta_bomb_ask_group(user, run_id, join=True, panel_id=panel_id, react_to=react_to)
    if ask is None:
        return False
    try:
        await channel.send(ask[0], view=ask[1], delete_after=600, allowed_mentions=discord.AllowedMentions(users=[user]))
    except discord.HTTPException as exc:
        print(f"CTA #{run_id}: no pude preguntar la bomb de {user.id}: {exc!r}")
    return True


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
        ask = await cta_bomb_ask_group(interaction.user, int(p["cta_id"]), join=True, panel_id=int(p["id"]))
        if ask is not None:                       # varias bombs: se anota recién al elegir con cuál juega
            return await interaction.followup.send(ask[0], view=ask[1], ephemeral=True, allowed_mentions=CTA_NO_PINGS)
        text = await cta_bomb_join(interaction.user, int(p["cta_id"]), int(p["id"]))
        await interaction.followup.send(text, ephemeral=True, allowed_mentions=CTA_NO_PINGS)


async def cta_handle_bomb_message(message: discord.Message) -> bool:
    """Mensajes de un hilo de Bomb: «+» (o similar) anota a quien lo escribe. True si el hilo es de Bomb."""
    p = cu.bomb_panel_by(DB_PATH, thread_id=message.channel.id)
    if not p:
        return False
    if cu.is_bomb_join_text(message.content):
        if await cta_bomb_join_first_ask(message.channel, message.author, int(p["cta_id"]), int(p["id"]), react_to=message):
            return True
        text = await cta_bomb_join(message.author, int(p["cta_id"]), int(p["id"]))
        if text.startswith("💣"):
            try:
                await message.add_reaction("💣")
            except Exception:
                pass
        else:
            await cta_reply_short(message, text, 10)
    return True




def is_council_or_caller(member) -> bool:
    return isinstance(member, discord.Member) and (
        is_council_or_admin(member) or any(r.id == CALLER_ROLE_ID for r in member.roles))


class CTAFinalConfirmView(discord.ui.View):
    """Confirmación privada para «Cerrar CTA» / «Cancelar CTA» (evita un clic por error)."""
    def __init__(self, run_id: int, state: str, user_id: int):
        super().__init__(timeout=600)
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
        run = cta_run_get(self.run_id)
        if self.state == "finished" and run and run.get("kind") != "content":     # CTA: antes de terminarla, killboard y loot
            return await interaction.response.edit_message(content="🗡️ ¿Hubo killboard en esta CTA?",
                                                           view=CTAFinishQuestionsView(self.run_id, self.user_id, interaction))
        if self.state == "finished" and run:                                       # /content: solo loot (sin killboard)
            return await interaction.response.edit_message(content=CTA_CONTENT_LOOT_QUESTION,
                                                           view=CTAFinishQuestionsView(self.run_id, self.user_id, interaction, ask_kb=False))
        await interaction.response.edit_message(content="⏳ Procesando…", view=None)
        if self.state == "finished":
            text, offer_delete = await cta_finish_run(self.run_id, interaction.user.id)
        else:
            text, offer_delete = await cta_abort_run(self.run_id, interaction.user.id), False
        await cta_final_reply(interaction, self.run_id, text, offer_delete)


async def cta_final_reply(interaction: discord.Interaction, run_id: int, text: str, offer_delete: bool):
    """Último paso del botón «terminado»/«cancelar»: el resultado y, si corresponde, la pregunta de borrar el mensaje."""
    if offer_delete:
        await interaction.edit_original_response(content=text + "\n\n¿Querés borrar el mensaje de la CTA del canal? (El split y las stats no se tocan.)",
                                                 view=CTADeleteMessageView(run_id, interaction.user.id))
    else:
        await interaction.edit_original_response(content=text, view=None)


CTA_CONTENT_LOOT_QUESTION = "💰 ¿Hay que generar un split de este contenido? Si es sí, te pregunto en qué tab depositaron."


class CTAFinishQuestionsView(discord.ui.View):
    """Al terminar una CTA, antes de crear nada: ¿hubo killboard? y ¿hay loot para splitear? (si hay: tab y city/HO).
    /content (`ask_kb=False`): solo la pregunta del loot."""
    def __init__(self, run_id: int, user_id: int, first: Optional[discord.Interaction] = None, ask_kb: bool = True):
        super().__init__(timeout=840)                  # < 15 min: el último clic todavía puede editar el mensaje al vencer
        self.run_id, self.user_id, self.has_kb, self.done = run_id, user_id, None, False
        self.last: Optional[discord.Interaction] = first
        self._set_buttons("kb" if ask_kb else "loot")

    async def on_timeout(self):
        if self.done or self.last is None:
            return
        try:
            await self.last.edit_original_response(content="⌛ Se venció el tiempo para responder. Apretá de nuevo el botón de cerrar.", view=None)
        except Exception:
            pass

    def _set_buttons(self, step: str):
        self.clear_items()
        self.step = step
        yes = discord.ui.Button(label="Sí", style=discord.ButtonStyle.success)
        no = discord.ui.Button(label="No", style=discord.ButtonStyle.secondary)
        back = discord.ui.Button(label="Volver", style=discord.ButtonStyle.secondary)
        yes.callback, no.callback, back.callback = self._yes, self._no, self._back
        for b in (yes, no, back):
            self.add_item(b)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("Esta confirmación es de otra persona.", ephemeral=True)
            return False
        if self.done:
            await interaction.response.send_message("Ya lo hiciste.", ephemeral=True)
            return False
        self.last = interaction
        return True

    async def _back(self, interaction: discord.Interaction):
        self.done = True
        self.stop()
        await interaction.response.edit_message(content="Listo, no se cambió nada.", view=None)

    async def _yes(self, interaction: discord.Interaction):
        if self.step == "kb":
            self.has_kb = True
            return await self._ask_loot(interaction)
        await interaction.response.send_modal(CTALootModal(self))

    async def _no(self, interaction: discord.Interaction):
        if self.step == "kb":
            self.has_kb = False
            return await self._ask_loot(interaction)
        await interaction.response.edit_message(content="⏳ Procesando…", view=None)
        await self.finish(interaction, None)

    async def _ask_loot(self, interaction: discord.Interaction):
        self._set_buttons("loot")
        await interaction.response.edit_message(
            content=f"🗡️ Killboard: **{'sí' if self.has_kb else 'no'}**.\n💰 ¿Hay loot para splitear en esta CTA? "
                    "(Si no hay, no se crean el split ni el panel de combatlog.)", view=self)

    async def finish(self, interaction: discord.Interaction, loot: Optional[tuple]):
        if self.done:
            return
        self.done = True
        self.stop()
        text, offer_delete = await cta_finish_run(self.run_id, interaction.user.id, has_killboard=self.has_kb, loot=loot)
        await cta_final_reply(interaction, self.run_id, text, offer_delete)


class CTALootModal(discord.ui.Modal, title="Loot para splitear"):
    tab = discord.ui.TextInput(label="¿En qué tab depositaron?", max_length=80, placeholder="Ej: Tab 3")
    city = discord.ui.TextInput(label="City / HO", max_length=80, placeholder="Ej: Martlock o HO de ...")

    def __init__(self, parent: "CTAFinishQuestionsView"):
        super().__init__(timeout=840)
        self.parent = parent

    async def on_submit(self, interaction: discord.Interaction):
        if self.parent.done:
            return await interaction.response.send_message("Ya lo hiciste.", ephemeral=True)
        await interaction.response.edit_message(content="⏳ Procesando…", view=None)
        await self.parent.finish(interaction, (str(self.tab.value).strip(), str(self.city.value).strip()))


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
        if run.get("kind") == "content":                  # el mensaje del /content queda siempre en el canal
            return await interaction.response.edit_message(content="🔒 El mensaje del contenido no se puede borrar.", view=None)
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


async def cta_reset_pin(message, run_id: int) -> None:
    """Fija el panel de un /reset. Sin permiso «Gestionar mensajes» el reset sigue igual, solo sin fijar."""
    try:
        await message.pin(reason=f"/reset CTA #{run_id}")
    except Exception as exc:
        print(f"CTA #{run_id}: no pude fijar el panel del /reset: {exc!r}")


async def cta_reset_unpin(run: dict) -> None:
    """Al cerrar un /reset se desfija su panel (al cancelarlo el panel se borra y el fijado se va con él)."""
    mid = run.get("panel_head_id") or run.get("message_id")
    channel = bot.get_channel(int(run["channel_id"])) if run.get("channel_id") else None
    if not mid or channel is None or not hasattr(channel, "get_partial_message"):
        return
    try:
        await channel.get_partial_message(int(mid)).unpin(reason=f"/reset CTA #{run['id']} cerrada")
    except Exception as exc:
        print(f"CTA #{run['id']}: no pude desfijar el panel del /reset: {exc!r}")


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


async def cta_finish_run(run_id: int, actor_id: int, has_killboard: Optional[bool] = None, loot: Optional[tuple] = None):
    """Botón «Cerrar CTA». Devuelve (texto para quien lo apretó, si corresponde ofrecer borrar el mensaje).
    CTA (no /content): `has_killboard` = si hubo killboard; `loot` = (tab, city/HO) si hay loot para splitear, None si no.
    Sin killboard se cancela la tarea de cargarlo y el panel de stats no deja cargarlo; sin loot no se crean el split ni el combatlog."""
    run = cta_run_get(run_id)
    if not run:
        return "No encontré esta CTA.", False
    if run["status"] == "open":
        await cta_close_run(run_id, reason=f"finish:{actor_id}")
    res = await asyncio.to_thread(cu.begin_final, DB_PATH, run_id, "finished", actor_id)
    if res != "ok":
        return "Esta CTA ya estaba cerrada o cancelada.", False
    is_content = run.get("kind") == "content"             # /content: solo el split (sin panel de stats, killboard ni tareas)
    db_execute("UPDATE cta_runs SET has_killboard=?, has_loot=?, tab=COALESCE(?, tab), city=COALESCE(?, city) WHERE id=?",
               (None if has_killboard is None else int(bool(has_killboard)), int(loot is not None),
                loot[0] if loot else None, loot[1] if loot else None, run_id))
    run = cta_run_get(run_id)
    cta_audit(int(run["guild_id"]), actor_id, "cta_finished", run_id,
              ("" if is_content else f"killboard={has_killboard}; ") + f"loot={'sí' if loot else 'no'}" + (f"; tab={loot[0]}; city={loot[1]}" if loot else ""))
    voice = bot.get_cog("CTAVoiceCog")
    if voice is not None:
        await voice.stop_run(run_id)
    if not is_content:                                    # /content: no se mueve a nadie de canal de voz
        cta_spawn(cta_move_voice_after_close(run))        # después de cortar el seguimiento de voz; en segundo plano (mover a muchos tarda)
    stats_note = "" if is_content else await cta_create_stats_panel_once(run, actor_id)   # normalmente ya existe desde que cerró la inscripción
    stats_note = (stats_note + " " + await cta_apply_finish_answers(run_id, actor_id, has_killboard, loot, is_content)).strip()
    await cta_post_voice_lists(run_id)                                    # recién ahora hay datos de voz completos
    if not is_content:
        cta_spawn(cta_post_loot_file(run))                # loot mezclado de los recolectores, unos minutos después
        regear = bot.get_cog("RegearCog")
        if regear is not None:
            cta_spawn(regear.load_cta(run_id))            # publica el panel de regear de esta CTA (dura 1 hora)
    await cta_delete_thread(run)                          # el hilo donde se anotaron se borra al cerrar la CTA
    if cta_is_reset(run):
        await cta_reset_unpin(run)
    try:
        await cta_refresh_board(run_id)
    except Exception as exc:
        print(f"CTA #{run_id}: no pude refrescar el tablero final: {exc!r}")
    await cta_refresh_panel(bot, run_id)
    # ya no se crean las tareas «Repartir el split» ni «Revisar el combat log» (ni en /cta ni en /content)
    return f"🏁 **{cta_run_title(run)}** {'cerrado' if is_content else 'cerrada'}. {stats_note}".rstrip(), not is_content   # /content: el mensaje queda en el canal


async def cta_post_loot_file(run: dict, wait: Optional[float] = None) -> None:
    """Al terminar la CTA: espera a que lleguen los últimos lotes de loot, pide a la web el log mezclado y lo sube al canal de la CTA
    como loot-cta-<id>.txt con un resumen. Sin clave o sin loot no hace nada. Si el bot se reinicia durante la espera, no se sube (no se reintenta)."""
    import ctaweb
    run_id = int(run["id"])
    await asyncio.sleep(ctaweb.LOOT_WAIT_SECONDS if wait is None else wait)
    key = await asyncio.to_thread(ctaweb.bot_key, DB_PATH)
    if not key:
        return
    res = None
    for attempt in range(2):
        try:
            res = await asyncio.to_thread(ctaweb.fetch_loot, int(run["guild_id"]), run_id, key)
            break
        except Exception as exc:
            print(f"[ctaweb] CTA #{run_id}: no pude pedir el loot a la web (intento {attempt + 1}): {exc!r}")
            await asyncio.sleep(60)
    out = ctaweb.loot_summary(res, run_id)
    if out is None:
        return
    txt, note = out
    try:                                                   # stats: solo el total por personaje (el log no se guarda)
        import statsweb
        await asyncio.to_thread(statsweb.save_loot, DB_PATH, run_id, txt)
    except Exception as exc:
        print(f"[statsweb] CTA #{run_id}: no pude guardar el total de loot: {exc!r}")
    # el log va al canal privado del combatlog (solo administración), no al canal de la CTA
    channel_id = int(bs.get("combatlog_privado") or COMBATLOG_PRIVATE_CHANNEL_ID)
    channel = bot.get_channel(channel_id)
    if channel is None:
        try:
            channel = await bot.fetch_channel(channel_id)
        except Exception:
            return
    split_line = await cta_split_link_line(run_id)
    await channel.send(f"{note}\n🔗 {cta_run_title(run)}" + (f"\n{split_line}" if split_line else ""),
                       file=discord.File(io.BytesIO(txt.encode("utf-8")), filename=f"loot-cta-{run_id}.txt"))


async def cta_split_link_line(run_id: int) -> str:
    """Línea «📊 Split: <link>» si la CTA ya tiene split armado; vacío si no hay."""
    row = db_fetchall("SELECT guild_id, split_state FROM cta_runs WHERE id=?", (run_id,))
    if not row or (row[0]["split_state"] or 0) <= 0:
        return ""
    import splits_db as _sdb
    try:
        s = await asyncio.to_thread(_sdb.get_split, DB_PATH, int(row[0]["split_state"]))
    except Exception as exc:
        print(f"CTA #{run_id}: no pude leer el split para el log de loot: {exc!r}")
        return ""
    if s is None:
        return ""
    if s.channel_id and s.message_id:
        return f"📊 Split: https://discord.com/channels/{row[0]['guild_id']}/{s.channel_id}/{s.message_id}"
    if s.thread_id:
        return f"📊 Split: https://discord.com/channels/{row[0]['guild_id']}/{s.thread_id}"
    return ""


def cta_spawn(coro):
    """Tarea en segundo plano que no se pierde (referencia en cta_role_tasks) y deja el error en el log."""
    async def runner():
        try:
            await coro
        except Exception as exc:
            print(f"CTA: falló una tarea en segundo plano: {exc!r}")
    task = asyncio.create_task(runner())
    cta_role_tasks.add(task)
    task.add_done_callback(cta_role_tasks.discard)
    return task


async def cta_apply_finish_answers(run_id: int, actor_id: int, has_killboard: Optional[bool], loot: Optional[tuple],
                                   is_content: bool = False) -> str:
    """Lo que depende de las respuestas al terminar la CTA. Lo lento (tareas, split, combatlog) corre en segundo plano
    para responderle enseguida a quien apretó el botón. Devuelve una línea para esa persona."""
    notes = []
    if has_killboard is False:
        notes.append("Sin killboard: no se pide ni se puede cargar.")
    if loot is None:
        notes.append("Sin loot: no se crea el split." if is_content else "Sin loot: no se crea el split ni el panel de combatlog.")
    elif is_content:                                        # /content: el split se crea ya (antes de borrar el hilo) y se avisa cómo salió
        return " ".join(notes + [await cta_content_split_now(run_id)])
    else:
        notes.append(f"Creando el split (tab **{discord.utils.escape_markdown(loot[0])}**, **{discord.utils.escape_markdown(loot[1])}**) "
                     "y el panel de combatlog…")
    cta_spawn(cta_apply_finish_answers_bg(run_id, actor_id, has_killboard, loot))
    return " ".join(notes)


async def cta_content_split_now(run_id: int) -> str:
    """/content: crea el split en el momento y devuelve el resultado para quien lo cerró (el hilo se borra enseguida)."""
    try:
        res = await cta_create_track_split(run_id)
    except Exception as exc:
        print(f"CTA #{run_id}: error generando el split del content: {exc!r}")
        res = "⚠️ Falló la creación del split. Podés crearlo a mano con `/split`."
    if res is None:
        row = db_fetchall("SELECT split_state FROM cta_runs WHERE id=?", (run_id,))
        res = ("📊 El split de este contenido ya estaba creado." if row and (row[0]["split_state"] or 0) > 0 else
               "⚠️ No se generó el split. Podés crearlo a mano con `/split`.")
    row = db_fetchall("SELECT guild_id, split_state FROM cta_runs WHERE id=?", (run_id,))
    if row and (row[0]["split_state"] or 0) > 0:          # split creado: pedir la foto de la tab en su hilo
        import splits_db as _sdb
        try:
            s = await asyncio.to_thread(_sdb.get_split, DB_PATH, int(row[0]["split_state"]))
        except Exception as exc:
            print(f"CTA #{run_id}: no pude leer el split del content: {exc!r}")
            s = None
        where = f"https://discord.com/channels/{row[0]['guild_id']}/{s.thread_id}" if s and s.thread_id else "el hilo del split"
        res += f"\n📸 Enviá la foto de la tab al split: {where}"
    return res


async def cta_apply_finish_answers_bg(run_id: int, actor_id: int, has_killboard: Optional[bool], loot: Optional[tuple]) -> None:
    if has_killboard is False:
        cog = bot.get_cog("EncargosCog")
        if cog is not None:
            try:
                await cog.cancel_by_prefix(f"cta:{run_id}:killboard", actor_id, "No hubo killboard")
            except Exception as exc:
                print(f"CTA #{run_id}: no pude cancelar la tarea del killboard: {exc!r}")
    if has_killboard is not None:                         # habilita (sí) o marca «No hubo» (no) en el panel de stats
        kb_cog = bot.get_cog("KillboardCog")
        if kb_cog is not None:
            try:
                await kb_cog.refresh_stats_panel(run_id)
            except Exception as exc:
                print(f"CTA #{run_id}: no pude actualizar el panel de stats: {exc!r}")
    if loot is None:
        return
    await cta_create_track_split(run_id)
    run = cta_run_get(run_id)
    if run and run.get("kind") != "content" and not run.get("combatlog_message_id"):   # /content no tiene combatlog; CTA viejas ya lo tenían
        if not await cta_create_combatlog_panel(run):
            print(f"CTA #{run_id}: no pude crear el panel de combatlog al terminarla.")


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
    emb.add_field(name="🗡️ Killboard", value="🔒 Al cerrar la CTA", inline=True)
    emb.add_field(name="📋 Conectados", value="⏳ Sin cargar", inline=True)
    emb.add_field(name="🚫 Skippers", value="—", inline=True)
    emb.add_field(name="🎭 Posiciones", value=roles_text[:1000], inline=False)
    emb.add_field(name="🔗 CTA", value=f"[Hilo de la CTA]({cta_url})", inline=False)
    emb.set_footer(text=f"CTA #{run_id}")
    try:
        import killboards as _kbm
        kb_cog = bot.get_cog("KillboardCog")
        panel_view = _kbm.StatsPanelView(kb_cog, kb_enabled=False) if kb_cog is not None else None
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
    ctaweb_request_push(run_id, delay=2.0)            # en la web queda como cancelada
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
                    name=cta_run_title(run)[:100], auto_archive_duration=cta_thread_archive_minutes(run))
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
                await thread.send(cta_commands_text(run), allowed_mentions=CTA_NO_PINGS)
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
CTA_OPEN_PARTIES_RE = re.compile(r"^!abrirparties?\b\s*(.*)$", re.I | re.S)
CTA_CLOSE_PARTIES_RE = re.compile(r"^!cerrarparties?\b\s*(.*)$", re.I | re.S)
CTA_FLEX_RE = re.compile(r"^!flex\b\s*(.*)$", re.I | re.S)
CTA_ADD_PARTY_RE = re.compile(r"^!(?:agregar|copiar)party\b\s*(.*)$", re.I | re.S)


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
    if not cta_has_timer(run):
        return False, "⏱️ Esta CTA no tiene tiempo: las inscripciones se cierran con el botón «Cerrar inscripciones» del panel.", 0, None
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


async def cta_open_locked_parties(message: discord.Message, run: dict, arg: str):
    """«!abrirparties [números]» dentro del hilo: abre las parties cerradas aunque las demás no estén llenas
    (sin números, todas). Staff, Caller y Council."""
    if not cta_is_organizer(message.author):
        return await cta_reply_short(message, "Solo Staff, Caller y Council pueden usar `!abrirparties`.", 8)
    try:
        wanted = cu.parse_parties(arg)
    except ValueError as exc:
        return await cta_reply_short(message, str(exc), 10)
    rid = int(run["id"])
    with db_immediate() as conn:
        row = conn.execute("SELECT snapshot_json FROM cta_runs WHERE id=?", (rid,)).fetchone()
        snapshot = json.loads(row[0]) if row else {}
        locked = cu.locked_parties(snapshot)
        opened = [p for p in locked if not wanted or p in wanted]
        if opened:
            snapshot["lock_p34"] = False
            snapshot["locked_parties"] = [p for p in locked if p not in opened]
            conn.execute("UPDATE cta_runs SET snapshot_json=? WHERE id=?", (json.dumps(snapshot, ensure_ascii=False), rid))
    if not opened:
        return await cta_reply_short(message, "No hay parties cerradas" + (" con esos números" if wanted and locked else "") + " en esta CTA.", 8)
    cta_audit(int(run["guild_id"]), message.author.id, "cta_open_locked_parties", rid, ",".join(map(str, opened)))
    cta_request_board_refresh(rid)
    try:
        await message.channel.send(f"🔓 La **{cu.parties_text(opened)}** ya están abiertas: cualquiera puede anotarse aunque las demás no estén llenas.",
                                   allowed_mentions=CTA_NO_PINGS)
    except discord.HTTPException:
        pass


def cta_copy_party(snapshot: dict, source: Optional[int], max_slots: int = CTA_RESET_MAX_SLOTS):
    """Agrega al final una copia de la party `source` (None = la última). Devuelve (party nueva, posiciones copiadas)
    o lanza ValueError con el mensaje listo. Las posiciones existentes no cambian de clave ni de número."""
    slots = snapshot.get("slots") or []
    parties = sorted({int(sl["party_no"]) for sl in slots})
    if not parties:
        raise ValueError("Esta CTA no tiene parties para copiar.")
    src = parties[-1] if source is None else int(source)
    if src not in parties:
        raise ValueError(f"No existe la Party {src}. Esta CTA tiene las parties {', '.join(map(str, parties))}.")
    new_no = parties[-1] + 1
    if new_no > 25:
        raise ValueError("Una CTA puede tener hasta 25 parties.")
    copies = [dict(sl, party_no=new_no) for sl in slots if int(sl["party_no"]) == src]
    if len(slots) + len(copies) > max_slots:
        raise ValueError(f"Con la Party {src} quedarían {len(slots) + len(copies)} posiciones y el máximo es {max_slots} "
                         "(más no entra en el split).")
    snapshot["slots"] = slots + copies
    access = snapshot.get("party_access") or {}
    src_access = access.get(str(src), access.get(src))
    if src_access is not None:
        access[str(new_no)] = src_access
        snapshot["party_access"] = access
    return new_no, len(copies)


async def cta_add_party(message: discord.Message, run: dict, arg: str):
    """«!agregarparty [número]» en el hilo de una /cta o un /reset: copia esa party (sin número, la última) y la agrega al final.
    Los anotados no se mueven. Staff, Caller y Council."""
    if not cta_is_organizer(message.author):
        return await cta_reply_short(message, "Solo Staff, Caller y Council pueden usar `!agregarparty`.", 8)
    if run.get("kind") == "content":
        return await cta_reply_short(message, "`!agregarparty` solo funciona en el hilo de una `/cta` o un `/reset`.", 10)
    if run["status"] != "open" or run.get("final_state") is not None:
        return await cta_reply_short(message, "Las inscripciones de esta CTA ya están cerradas.", 10)
    arg = (arg or "").strip()
    if arg and not (arg.isdigit() and 1 <= int(arg) <= 25):
        return await cta_reply_short(message, "Escribí el número de la party a copiar, ej: `!agregarparty 3`.", 10)
    rid = int(run["id"])
    with db_immediate() as conn:
        row = conn.execute("SELECT snapshot_json, status FROM cta_runs WHERE id=?", (rid,)).fetchone()
        snapshot = json.loads(row[0]) if row else {}
        try:
            if not row or row[1] != "open":
                raise ValueError("Las inscripciones de esta CTA ya están cerradas.")
            src = int(arg) if arg else None
            new_no, added = cta_copy_party(snapshot, src)
        except ValueError as exc:
            err = str(exc)
        else:
            err = None
            conn.execute("UPDATE cta_runs SET snapshot_json=? WHERE id=?", (json.dumps(snapshot, ensure_ascii=False), rid))
    if err:
        return await cta_reply_short(message, f"❌ {err}", 12)
    total = len(snapshot["slots"])
    src_no = int(arg) if arg else new_no - 1
    cta_audit(int(run["guild_id"]), message.author.id, "cta_add_party", rid, f"copia de party {src_no} -> party {new_no} ({added} posiciones)")
    cta_request_board_refresh(rid)
    try:
        await message.channel.send(f"➕ Agregué la **Party {new_no}** (copia de la Party {src_no}): posiciones **{total - added + 1} a {total}**. "
                                   f"Ya se puede anotar. Total: {total} posiciones.", allowed_mentions=CTA_NO_PINGS)
    except discord.HTTPException:
        pass


async def cta_close_parties(message: discord.Message, run: dict, arg: str):
    """«!cerrarparties <números>» dentro del hilo: cierra parties con la CTA ya abierta, hasta que las demás estén completas
    (como la opción cerrar_parties de /cta). Los ya anotados en esas parties se quedan. Staff, Caller y Council."""
    if not cta_is_organizer(message.author):
        return await cta_reply_short(message, "Solo Staff, Caller y Council pueden usar `!cerrarparties`.", 8)
    try:
        wanted = cu.parse_parties(arg)
    except ValueError as exc:
        return await cta_reply_short(message, str(exc), 10)
    if not wanted:
        return await cta_reply_short(message, "Escribí qué parties cerrar, ej: `!cerrarparties 4 5`.", 10)
    rid = int(run["id"])
    err, closed = None, []
    with db_immediate() as conn:
        row = conn.execute("SELECT snapshot_json FROM cta_runs WHERE id=?", (rid,)).fetchone()
        snapshot = json.loads(row[0]) if row else {}
        all_parties = {int(sl["party_no"]) for sl in snapshot.get("slots", [])}
        locked = set(cu.locked_parties(snapshot))
        closed = [p for p in wanted if p not in locked]
        if any(p not in all_parties for p in wanted):
            err = f"La CTA solo tiene las parties {', '.join(str(p) for p in sorted(all_parties))}."
        elif not closed:
            err = f"La **{cu.parties_text(wanted)}** ya están cerradas."
        elif all_parties <= locked | set(closed):
            err = "Tiene que quedar al menos una party abierta."
        else:
            snapshot["lock_p34"] = False
            snapshot["locked_parties"] = sorted(locked | set(closed))
            conn.execute("UPDATE cta_runs SET snapshot_json=? WHERE id=?", (json.dumps(snapshot, ensure_ascii=False), rid))
    if err:
        return await cta_reply_short(message, err, 10)
    cta_audit(int(run["guild_id"]), message.author.id, "cta_close_parties", rid, ",".join(map(str, closed)))
    cta_request_board_refresh(rid)
    try:
        await message.channel.send(f"🔒 La **{cu.parties_text(closed)}** quedan cerradas hasta que las demás parties estén completas "
                                   f"(los ya anotados se quedan; `!abrirparties` las abre antes).", allowed_mentions=CTA_NO_PINGS)
    except discord.HTTPException:
        pass


async def cta_voice_check(message: discord.Message, run: dict):
    """«!voice» dentro del hilo: quién está en el canal de voz de la CTA sin anotarse (la gente de bomb no cuenta) y quién está
    anotado sin estar en voz (Staff, Caller, Council)."""
    import ctavoice
    if not cta_is_organizer(message.author):
        return await cta_reply_short(message, "Solo Staff, Caller y Council pueden usar `!voice`.", 8)
    channel = message.guild.get_channel(cu.CTA_VOICE_ID)
    if channel is None:
        return await cta_reply_short(message, "❌ No encuentro el canal de voz de las CTA.", 10)
    rid = int(run["id"])
    people = [m for m in getattr(channel, "members", []) if not getattr(m, "bot", False)]
    in_voice = [m.id for m in people]
    signed = {int(r["user_id"]) for r in cta_get_signups(rid)}
    if run.get("kind") != "content":                                              # Bomb y Combat Looter también cuentan como anotados
        signed |= set(cu.bomb_list(DB_PATH, rid)) | set(cu.cl_list(DB_PATH, rid))
    voice_only, signed_only = ctavoice.live_gaps(signed, in_voice)
    bombs = {m.id for m in people if m.id in voice_only and (any(x.id == BOMB_ROLE_ID for x in m.roles)
                                                             or cta_member_bombs(m, int(run["guild_id"])))}
    voice_only = [u for u in voice_only if u not in bombs]

    def block(title, ids):
        return f"{title} (**{len(ids)}**):\n" + ("\n".join(f"• <@{u}>" for u in ids) if ids else "• nadie")

    text = (f"🔊 **{channel.name}**: {len(in_voice)} en voz · {len(signed)} anotados\n\n"
            + block("🎧 En voz y **no** anotados", voice_only)
            + (f"\n-# 💣 Sin contar a {len(bombs)} de bomb que tampoco se anotaron" if bombs else "") + "\n\n"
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
    open_parties = CTA_OPEN_PARTIES_RE.match((message.content or "").strip())
    if open_parties:
        await cta_open_locked_parties(message, run, open_parties.group(1))
        return True
    close_parties = CTA_CLOSE_PARTIES_RE.match((message.content or "").strip())
    if close_parties:
        await cta_close_parties(message, run, close_parties.group(1))
        return True
    free_cmd = CTA_FREE_RE.match((message.content or "").strip())
    if free_cmd:
        await cta_role_lock_command(message, run, bool(free_cmd.group(1)), free_cmd.group(2), free=True)
        return True
    add_party = CTA_ADD_PARTY_RE.match((message.content or "").strip())
    if add_party:
        await cta_add_party(message, run, add_party.group(1))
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
        if bomb_action == "join" and await cta_bomb_join_first_ask(message.channel, message.author, rid, react_to=message):
            return True
        text = await (cta_bomb_join(message.author, rid) if bomb_action == "join" else cta_bomb_leave(message.author, rid))
        if text.startswith(("💣", "👋")):
            try:
                await message.add_reaction("💣" if bomb_action == "join" else "👋")
            except Exception:
                pass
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
    if cu.locked_parties(snapshot) or snapshot.get("dps_last"):
        taken = {s["slot_key"]: s["user_id"] for s in cta_get_signups(run_id)}
        order_err = cu.fill_order_error(snapshot["slots"], taken, slot, member.id,
                                        locked=cu.locked_parties(snapshot), dps_last=bool(snapshot.get("dps_last")))
        if order_err:
            await cta_reply_short(message, order_err, 12)
            return True
    lock_err = cta_role_lock_error(member, slot, snapshot, run_id, message.guild)
    if lock_err:                                   # !lock: no se saltea con cartas; solo el Staff puede anotarlo a mano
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
    if cta_has_core(member) and run.get("kind") != "content":   # Core sobre alguien sin Core: pregunta si lo reemplaza
        occ = next((int(x["user_id"]) for x in cta_get_signups(run_id) if x["slot_key"] == cta_slot_key(slot)), None)
        if occ is not None and occ != member.id and not cta_has_core(message.guild.get_member(occ)):
            try:
                await message.channel.send(
                    f"🔁 {member.mention}, la posición {number} la tiene <@{occ}> (sin Core). ¿Querés sacarlo y ponerte vos?",
                    view=CTACoreReplaceView(message, run, slot, number, occ), delete_after=300,
                    allowed_mentions=discord.AllowedMentions(users=[member]))
            except discord.HTTPException as exc:
                print(f"CTA #{run_id}: no pude preguntar el reemplazo Core de {member.id}: {exc!r}")
            return True
    options = await cta_slot_choices(run, slot)
    if len(options) >= 2:                          # posición con varias opciones: no se anota hasta que elija cuál juega
        try:
            await message.channel.send(f"🔀 {member.mention}, la posición {number} tiene varias opciones: ¿cuál jugás? "
                                       "No quedás anotado hasta que elijas.",
                                       view=CTASlotOptionChoiceView(run_id, member.id, cta_slot_key(slot), number, options,
                                                                    signup={"message": message, "run": run, "member": member, "slot": slot}),
                                       delete_after=600, allowed_mentions=discord.AllowedMentions(users=[member]))
        except discord.HTTPException as exc:
            print(f"CTA #{run_id}: no pude preguntar la opción de {member.id}: {exc!r}")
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
            where = discord.ui.Button(label="¿Estoy anotado?", emoji="📌", style=discord.ButtonStyle.secondary, custom_id=f"cta:mysignup:{run_id}")
            where.callback = self.mysignup_callback
            self.add_item(where)
        if run_id is not None and not final:
            word = "Contenido" if cta_is_content(int(run_id)) else "CTA"
            fin = discord.ui.Button(label=f"{word} terminado", emoji="🏁", style=discord.ButtonStyle.success, custom_id=f"cta:finish:{run_id}")
            ab = discord.ui.Button(label=f"Cancelar {word}", emoji="🛑", style=discord.ButtonStyle.danger, custom_id=f"cta:abort:{run_id}")
            fin.callback, ab.callback = self.finish_callback, self.abort_callback
            if not closed:                                       # solo mientras la inscripción sigue abierta
                run = cta_run_get(int(run_id))
                if run is None or cta_has_timer(run):
                    addt = discord.ui.Button(label="Agregar tiempo", emoji="⏱️", style=discord.ButtonStyle.secondary, custom_id=f"cta:addtime:{run_id}")
                    addt.callback = self.addtime_callback
                    self.add_item(addt)
                else:                                            # /cta sin tiempo: la inscripción se cierra a mano
                    cls = discord.ui.Button(label="Cerrar inscripciones", emoji="🔒", style=discord.ButtonStyle.primary, custom_id=f"cta:closesignup:{run_id}")
                    cls.callback = self.closesignup_callback
                    self.add_item(cls)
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

    async def closesignup_callback(self, interaction: discord.Interaction):
        run = cta_run_get(self.run_id)
        if not run:
            return await interaction.response.send_message("No encontré esta CTA.", ephemeral=True)
        if not (interaction.user.id == int(run["created_by"]) or is_council_or_admin(interaction.user)):
            return await interaction.response.send_message("🔒 Solo quien publicó la CTA o el Council pueden cerrar las inscripciones.", ephemeral=True)
        if run["status"] != "open":
            return await interaction.response.send_message("🔒 Las inscripciones de esta CTA ya están cerradas.", ephemeral=True)
        await interaction.response.send_message("🔒 Inscripciones cerradas. Se crea el panel de stats con las tareas del killboard.", ephemeral=True)
        await cta_close_run(int(self.run_id), reason=f"closed_by:{interaction.user.id}")

    async def mybuild_callback(self, interaction: discord.Interaction):
        await cta_show_my_build(interaction, self.run_id)

    async def mysignup_callback(self, interaction: discord.Interaction):
        await cta_show_my_signup(interaction, self.run_id)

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
        build_link = discord.ui.Button(label="Build de la posición", style=discord.ButtonStyle.secondary, emoji="🔗", disabled=not options)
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
        """Las builds se cambian en la web de Smogg. Acá solo se quita una build puesta a mano antes, que tapa la de la web."""
        slot = self._current_slot()
        if not slot:
            return await interaction.response.send_message("Elegí primero una posición.", ephemeral=True)
        if compoweb is None:
            return await interaction.response.send_message("Las builds de la web no están disponibles ahora (revisá el log).", ephemeral=True)
        cid, pn, pos = int(self.composition["id"]), int(slot["party_no"]), int(slot["position_no"])
        if await asyncio.to_thread(compoweb.clear_slot_build, DB_PATH, cid, pn, pos):
            cta_audit(int(self.composition["guild_id"]), interaction.user.id, "composition_slot_build_clear", details=f"comp={cid}; P{pn}-{pos}")
            return await interaction.response.send_message(f"✅ P{pn}-{pos} vuelve a usar la build de la compo. El nombre y el rol se restauran con `/compo actualizar`.", ephemeral=True)
        await interaction.response.send_message("La build de cada posición se cambia en la web de Smogg (Composiciones). Después usá `/compo actualizar`.", ephemeral=True)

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


def cta_smogg_links(guild_id: int) -> dict:
    """{id de composición: link a la web de Smogg} de las compos de CTA (no content): la compo importada o, si no, el link de «Builds»."""
    if compoweb is None:
        return {}
    rows = db_fetchall("""SELECT c.id, c.builds_url, l.web_id FROM cta_compositions c LEFT JOIN compoweb_links l ON l.composition_id=c.id
                          WHERE c.guild_id=? AND c.content=0""", (guild_id,))
    out = {}
    for r in rows:
        web_id = next((w for w in (r["web_id"], compoweb.comp_id_from(r["builds_url"])) if compoweb.is_smogg(w)), None)
        if web_id:
            out[r["id"]] = compoweb.web_url(web_id)
    return out


def cta_message_chunks(lines: list, limit: int = 1900) -> list:
    """Une las líneas en mensajes que entran en el límite de Discord (2000 caracteres)."""
    out = [""]
    for line in lines:
        if out[-1] and len(out[-1]) + len(line) + 1 > limit:
            out.append("")
        out[-1] += ("\n" if out[-1] else "") + line
    return out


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

    @app_commands.command(name="listar", description="Listar las composiciones de CTA con su link a la web de Smogg")
    @app_commands.describe(todas="true = listado completo con parties y posiciones, incluye las de content (por defecto false)")
    async def listar(self, interaction: discord.Interaction, todas: bool = False):
        if not await self._admin_check(interaction):
            return await interaction.response.send_message("Solo el Council o los administradores pueden listar composiciones.", ephemeral=True)
        if todas:
            rows = db_fetchall("""SELECT c.name, c.track, COUNT(s.id) AS n, COUNT(DISTINCT s.party_no) AS p
                                  FROM cta_compositions c LEFT JOIN cta_slots s ON s.composition_id=c.id
                                  WHERE c.guild_id=? GROUP BY c.id ORDER BY c.name COLLATE NOCASE""", (interaction.guild_id,))
            title, empty = "**Composiciones guardadas**", "Todavía no hay composiciones."
            lines = [f"• **{r['name']}** · {r['p']} parties · {r['n']} posiciones" for r in rows]
        else:
            rows = db_fetchall("SELECT id, name FROM cta_compositions WHERE guild_id=? AND content=0 ORDER BY name COLLATE NOCASE", (interaction.guild_id,))
            links = cta_smogg_links(interaction.guild_id)
            title, empty = "**Composiciones de CTA**", "Todavía no hay composiciones de CTA."
            lines = [f"• **{r['name']}**" + (f" · 🔗 [Ver en la web]({links[r['id']]})" if r["id"] in links else "") for r in rows]
        first, *rest = cta_message_chunks([title] + (lines or [empty]))
        await interaction.response.send_message(first, ephemeral=True, suppress_embeds=True)
        for text in rest:
            await interaction.followup.send(text, ephemeral=True, suppress_embeds=True)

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


compo_group = CTACompositionGroup()
try:
    from armas_roles import make_reglas_group
    _combat_role_ids = {name.lower(): rid for rid, name in cu.PLAYED_ROLES.items()}      # tank, healer, supp, dps, clump maker, shaper, galatinas, bloodletter, pierce, battle mount, bomb
    _combat_role_ids["ddps"] = DPS_ROLE_ID
    compo_group.add_command(make_reglas_group(DB_PATH, is_council_or_admin, _combat_role_ids, GUILD_ID))
except Exception:
    import traceback as _tb
    print("No se pudo cargar /compo reglas (armas_roles.py):\n" + _tb.format_exc())
bot.tree.add_command(compo_group, guild=GUILD_OBJ)


async def cta_name_autocomplete(interaction: discord.Interaction, current: str):
    rows = db_fetchall("SELECT name FROM cta_compositions WHERE guild_id=? AND name LIKE ? COLLATE NOCASE ORDER BY name COLLATE NOCASE LIMIT 25",
                       (interaction.guild_id, f"%{current.strip()}%"))
    return [app_commands.Choice(name=r["name"][:100], value=r["name"]) for r in rows]


# ---------- /compo importar y /compo actualizar: composiciones desde la web de Smogg ----------
try:
    import compoweb
    import armas_roles as _armas
    compoweb.init_schema(DB_PATH)
except Exception:
    import traceback as _tb
    compoweb = None
    print("No se pudo cargar la importación desde la web (compoweb.py):\n" + _tb.format_exc())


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


CTA_ONLY_SMOGG = ("Las composiciones salen de la web de Smogg. Si la tenés en AlbionZvZ, traela primero a la web (**Composiciones → Importar de albionzvz**), "
                  "tocá **Compartir con el bot** y elegila acá.")


async def cta_web_comp_id(text: str) -> Optional[str]:
    """web_id de una compo de la web de Smogg a partir de su link, su token (autocompletado) o su nombre. None si no es de Smogg."""
    text = (text or "").strip()
    web_id = compoweb.comp_id_from(text)
    if web_id:
        return web_id if compoweb.is_smogg(web_id) else None
    regear = bot.get_cog("RegearCog")
    comps = await regear.web_comps() if regear is not None else []
    hit = next((c for c in comps if text in (c["token"], c["name"])), None) or next((c for c in comps if c["name"].casefold() == text.casefold()), None)
    return compoweb.SMOGG_PREFIX + hit["token"] if hit else None


async def cta_web_comp_autocomplete(interaction: discord.Interaction, current: str):
    regear = bot.get_cog("RegearCog")
    comps = await regear.web_comps() if regear is not None else []
    cur = (current or "").casefold()
    return [app_commands.Choice(name=c["name"][:100], value=c["token"]) for c in comps if cur in c["name"].casefold()][:25]


@compo_group.command(name="importar", description="Traer una composición de la web de Smogg al bot")
@app_commands.describe(nombre="Nombre que va a tener la composición en el bot", compo="Composición de la web de Smogg (elegila de la lista o pegá su link)",
                       content="true = composición para /content (por defecto false)")
async def compo_importar(interaction: discord.Interaction, nombre: str, compo: str, content: bool = False):
    if compoweb is None:
        return await interaction.response.send_message("La importación desde la web de Smogg no está disponible (revisá el log).", ephemeral=True)
    if not is_council_or_admin(interaction.user):
        return await interaction.response.send_message("Solo el Council o los administradores pueden importar composiciones.", ephemeral=True)
    name = nombre.strip()
    if not cta_valid_composition_name(name):
        return await interaction.response.send_message("Usá un nombre de 2 a 40 caracteres: letras, números, espacios, guiones o guion bajo.", ephemeral=True)
    if cta_get_composition(interaction.guild_id, name):
        return await interaction.response.send_message("Ya existe una composición con ese nombre. Para refrescarla desde la web usá `/compo actualizar`.", ephemeral=True)
    web_id = await cta_web_comp_id(compo)
    if not web_id:
        return await interaction.response.send_message("No encontré esa composición. " + CTA_ONLY_SMOGG, ephemeral=True)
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


compo_importar.autocomplete("compo")(cta_web_comp_autocomplete)


class CTAWebUpdateView(discord.ui.View):
    def __init__(self, comp_id: int, defs: list, web_id: str, url: str, actor_id: int, parsed: Optional[dict] = None, relink: bool = False):
        super().__init__(timeout=180)
        self.relink = relink                                 # la compo pasó a leerse de otro link: también cambia «Builds»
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
        if self.relink:
            db_execute("UPDATE cta_compositions SET builds_url=? WHERE id=?", (self.url, self.comp_id))
        cta_audit(interaction.guild_id, interaction.user.id, "composition_web_update", details=f"comp {self.comp_id} <- {self.web_id}")
        await interaction.response.edit_message(content="✅ Composición actualizada desde la web de Smogg." + cta_active_notice(self.comp_id), view=None)

    async def cancel(self, interaction: discord.Interaction):
        if interaction.user.id != self.actor_id:
            return await interaction.response.send_message("Solo quien ejecutó el comando puede cancelarlo.", ephemeral=True)
        await interaction.response.edit_message(content="Operación cancelada: no se cambió nada.", view=None)


@compo_group.command(name="actualizar", description="Volver a leer la compo desde la web de Smogg (muestra los cambios antes de aplicar)")
@app_commands.describe(nombre="Composición del bot", compo="Solo para cambiar de dónde sale: composición de la web de Smogg")
async def compo_actualizar(interaction: discord.Interaction, nombre: str, compo: Optional[str] = None):
    if compoweb is None:
        return await interaction.response.send_message("La importación desde la web de Smogg no está disponible (revisá el log).", ephemeral=True)
    if not is_council_or_admin(interaction.user):
        return await interaction.response.send_message("Solo el Council o los administradores pueden actualizar composiciones.", ephemeral=True)
    comp = cta_get_composition(interaction.guild_id, nombre)
    if not comp:
        return await interaction.response.send_message("No encontré esa composición.", ephemeral=True)
    link, relink = await asyncio.to_thread(compoweb.link_for, DB_PATH, comp["id"]), False
    if compo:
        web_id = await cta_web_comp_id(compo)
        if not web_id:
            return await interaction.response.send_message("No encontré esa composición. " + CTA_ONLY_SMOGG, ephemeral=True)
        if not link or link["web_id"] != web_id:              # pasa a leerse de otra compo: no espera el cooldown de la anterior
            link = {"web_id": web_id, "url": compoweb.web_url(web_id), "last_sync_ts": 0}
            relink = True
    if not link:
        return await interaction.response.send_message("Esa composición no viene de la web. Para enlazarla, elegí la de Smogg en `compo`.", ephemeral=True)
    if not compoweb.is_smogg(link["web_id"]):
        return await interaction.response.send_message(f"**{comp['name']}** todavía sale de AlbionZvZ. {CTA_ONLY_SMOGG} Usá `/compo actualizar` con la opción `compo`.", ephemeral=True)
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
        if relink:
            db_execute("UPDATE cta_compositions SET builds_url=? WHERE id=?", (link["url"], comp["id"]))
        return await interaction.followup.send("\n".join(lines)[:1990] + "\nNo hay nada que cambiar.", ephemeral=True)
    lines.append("Las posiciones que editaste a mano se pisan con lo de la web (las opciones agregadas con 🔀 se conservan)." + cta_active_notice(comp["id"]))
    await interaction.followup.send("\n".join(lines)[:1990], view=CTAWebUpdateView(comp["id"], defs, link["web_id"], link["url"], interaction.user.id, parsed, relink), ephemeral=True)


compo_actualizar.autocomplete("nombre")(cta_name_autocomplete)
compo_actualizar.autocomplete("compo")(cta_web_comp_autocomplete)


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
        return await interaction.followup.send(f"**{comp['name']}** no tiene builds detalladas (no viene de la web)." + (f"\n🔗 Builds: {url}" if url else "\nMirá sus posiciones con `/compo ver`."),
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
            return await interaction.followup.send(f"**{comp['name']}** no tiene builds detalladas (no viene de la web).", ephemeral=True)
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
            caption = compoweb.build_caption(comp["name"], meta["name"], where, desc, inventory=compoweb.inventory_text(data))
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
    inv = compoweb.inventory_text(data)
    if inv:
        emb.add_field(name="🎒 Llevar en el inventario", value=inv[:1000], inline=False)
    draft = data.get("build") or data
    draft = draft.get("draft") or draft
    if draft.get("mainHand"):
        emb.set_thumbnail(url=f"https://render.albiononline.com/v1/item/{compoweb.item_type(draft['mainHand'])}.png")
    emb.set_footer(text=f"Composición: {comp['name']}" + (f" · sin imagen: {reason}" if reason else ""))
    await interaction.followup.send(embed=emb, ephemeral=True)


async def cta_show_my_signup(interaction: discord.Interaction, run_id: Optional[int]):
    """Botón «¿Estoy anotado?»: dice si quien lo toca está anotado en esta CTA y en qué party/posición."""
    run = cta_run_get(run_id) if run_id else None
    if not run:
        return await interaction.response.send_message("No encontré esta CTA.", ephemeral=True)
    uid = interaction.user.id
    rows = db_fetchall("SELECT slot_key FROM cta_signups WHERE cta_id=? AND user_id=?", (run_id, uid))
    if rows:
        slots = json.loads(run["snapshot_json"]).get("slots") or []
        key = str(rows[0]["slot_key"])
        num = cta_number_of_slot_key(slots, key)
        slot = cta_slot_by_number(slots, num) if num else None
        pn = key.split(":", 1)[0]
        role = f" · {slot['role_name']}" if slot and slot.get("role_name") else ""
        text = f"✅ Estás anotado en **Party {pn}** · posición **{num or key}**{role}."
    elif uid in (cu.bomb_list(DB_PATH, run_id) or []):
        text = "✅ Estás anotado como 💣 **Bomb** (sin party asignada)."
    elif uid in (cu.cl_list(DB_PATH, run_id) or []):
        text = "✅ Estás anotado como 🪙 **Combat Looter** (sin party asignada)."
    else:
        text = "❌ No estás anotado en esta CTA." + (" Anotate escribiendo el número en el hilo." if run["status"] == "open" else "")
    await interaction.response.send_message(text, ephemeral=True)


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
                      kind: str = "cta", channel=None, lock_p34: bool = False, dps_last: bool = False,
                      locked_parties=(), reset: bool = False):
    """Publica la CTA en el canal fijo de CTA, o en `channel` si se pasa (el /content va donde se mandó el comando). Devuelve (run_id, error_text)."""
    channel_id = channel.id if channel is not None else bs.get("content") if kind == "content" else bs.get("cta")
    channel = channel or guild.get_channel(channel_id)
    if channel is None:
        try:
            channel = await bot.fetch_channel(channel_id)
        except Exception:
            return None, "❌ No encuentro el canal de CTA."
    now = datetime.now(timezone.utc)
    close_at = now + timedelta(minutes=minutes) if kind == "content" else CTA_NO_TIMER_CLOSE   # /cta: sin tiempo, se cierra con el botón
    existing = [r["title"] for r in db_fetchall("SELECT title FROM cta_runs WHERE guild_id=? AND title IS NOT NULL AND status<>'error'", (guild.id,))]
    base = " ".join(title_override.split())[:80] if title_override and title_override.strip() else cu.base_title(close_at if kind == "content" else now)
    if kind == "content" and base.startswith("CTA "):            # /content: «Contenido dd/mm HH UTC»
        base = "Contenido " + base[4:]
    title = cu.unique_title(base, existing)
    snapshot = cta_snapshot_from_comp(comp)
    snapshot["lock_p34"], snapshot["dps_last"] = bool(lock_p34), bool(dps_last)
    snapshot["locked_parties"] = sorted({int(p) for p in locked_parties})
    snapshot["reserve_msgs"] = CTA_PANEL_MESSAGES if kind == "cta" else 0
    if reset:
        snapshot["reset"] = True
    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        cur = conn.execute("INSERT INTO cta_runs(guild_id,composition_id,composition_name,snapshot_json,channel_id,created_by,created_at,closes_at,status,track,title,kind) VALUES (?,?,?,?,?,?,?,?, 'open', 1, ?, ?)",
                           (guild.id, comp["id"], comp["name"], json.dumps(snapshot, ensure_ascii=False), channel.id, creator_id, now.isoformat(), close_at.isoformat(), title,
                            "content" if kind == "content" else "cta"))
        run_id = cur.lastrowid
        conn.commit()
    run = cta_run_get(run_id)
    message = head = thread = None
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
        thread = await message.create_thread(name=title[:100], auto_archive_duration=cta_thread_archive_minutes(run))
        db_execute("UPDATE cta_runs SET thread_id=? WHERE id=?", (thread.id, run_id))
        if reset:                                  # /reset: el panel queda fijado en el canal hasta que se cierra o se cancela
            await cta_reset_pin(head or message, run_id)
        await thread.send(cta_instructions_text(cta_run_get(run_id), len(snapshot["slots"])), allowed_mentions=CTA_NO_PINGS)
        await thread.send(cta_commands_text(cta_run_get(run_id)), allowed_mentions=CTA_NO_PINGS)
        await cta_refresh_board(run_id)
        await cta_refresh_panel(bot, run_id)
        if snapshot.get("legacy_first"):
            task = asyncio.create_task(cta_legacy_refresh_later(run_id, CTA_LEGACY_MINUTES * 60 + 2))
            cta_legacy_tasks.add(task); task.add_done_callback(cta_legacy_tasks.discard)
        cta_audit(guild.id, creator_id, "cta_created", run_id, f"composition={comp['name']}; title={title}; closes={close_at.isoformat()}; minutes={minutes}; scheduled={scheduled}")
    except Exception as exc:
        print(f"Error publicando CTA #{run_id}: {exc}")
        db_execute("UPDATE cta_runs SET status='error' WHERE id=?", (run_id,))
        if thread is not None:                     # el hilo no se borra solo al borrar/editar el mensaje: no dejarlo huérfano
            try:
                await thread.delete()
            except Exception:
                pass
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
                                        lock_p34=bool(d.get("lock_p34")), dps_last=bool(d.get("dps_last")),
                                        locked_parties=cu.parse_parties(d.get("locked_parties")))
        if err:
            await send_log(guild, f"⚠️ CTA programada de <@{d['created_by']}>: {err}")


@bot.tree.command(name="cta", description="Publicar una CTA usando una composición guardada", guild=GUILD_OBJ)
@app_commands.describe(nombre="Nombre de la composición",
                       titulo="Título (opcional). Por defecto: fecha y hora UTC redondeada de publicación, ej. CTA 31/10 22 UTC",
                       programar="Hora UTC HH:MM para publicarla más tarde con @everyone y @here (opcional)",
                       cerrar_parties="Parties cerradas hasta que las demás estén completas, ej: 4,5 (se abren antes con !abrirparties)",
                       dps_al_final="true = en la Party 3 y 4 los DPS se habilitan cuando el resto de roles de esas parties está completo")
async def cta_command(interaction: discord.Interaction, nombre: str,
                      titulo: Optional[str] = None, programar: Optional[str] = None,
                      cerrar_parties: Optional[str] = None, dps_al_final: bool = False):
    if not interaction.guild or not isinstance(interaction.user, discord.Member):
        return await interaction.response.send_message("Este comando solo funciona dentro del servidor.", ephemeral=True)
    if not is_cta_manager(interaction.user):
        return await interaction.response.send_message("No tenés permisos para iniciar una CTA (solo Staff, Caller y Council).", ephemeral=True)
    minutes = CTA_DEFAULT_MINUTES                  # /cta ya no tiene tiempo (se ignora al publicar); queda por compatibilidad con las programadas
    if titulo and len(" ".join(titulo.split())) > 80:
        return await interaction.response.send_message("❌ El título puede tener hasta 80 caracteres.", ephemeral=True)
    comp, err = cta_pick_composition(interaction.guild_id, nombre, interaction.user.id)
    if comp is None:
        return await interaction.response.send_message(err, ephemeral=True)
    if comp.get("content"):
        return await interaction.response.send_message(f"**{comp['name']}** es una composición de content: publicala con `/content`.", ephemeral=True)
    try:
        locked = cu.parse_parties(cerrar_parties)
    except ValueError as exc:
        return await interaction.response.send_message(f"❌ {exc}", ephemeral=True)
    comp_parties = {int(sl["party_no"]) for sl in comp["slots"]}
    if any(p not in comp_parties for p in locked):
        return await interaction.response.send_message(
            f"❌ La composición solo tiene las parties {', '.join(str(p) for p in sorted(comp_parties))}.", ephemeral=True)
    if locked and comp_parties <= set(locked):
        return await interaction.response.send_message("❌ Tiene que quedar al menos una party abierta.", ephemeral=True)
    if programar and programar.strip():
        try:
            at = cu.parse_hhmm_utc(programar)
        except ValueError as exc:
            return await interaction.response.send_message(f"❌ {exc}", ephemeral=True)
        sid = await asyncio.to_thread(cu.schedule, DB_PATH, guild_id=interaction.guild_id, composition_name=comp["name"], minutes=minutes,
                                      title=" ".join(titulo.split()) if titulo and titulo.strip() else None, publish_at=at, created_by=interaction.user.id,
                                      dps_last=dps_al_final, locked_parties=locked)
        cta_audit(interaction.guild_id, interaction.user.id, "cta_scheduled", None, f"id={sid}; composition={comp['name']}; at={at.isoformat()}")
        return await interaction.response.send_message(
            f"⏰ CTA **{comp['name']}** programada para <t:{int(at.timestamp())}:f> (<t:{int(at.timestamp())}:R>) en <#{bs.get("cta")}>, con @everyone y @here. "
            f"Si el bot está apagado a esa hora, se publica igual al volver (hasta {cu.SCHEDULE_GRACE_SECONDS // 60} min tarde); si no, se descarta.", ephemeral=True)
    await interaction.response.defer(ephemeral=True)
    run_id, err = await cta_publish(interaction.guild, comp, minutes, titulo, interaction.user.id,
                                    dps_last=dps_al_final, locked_parties=locked)
    if err:
        return await interaction.followup.send(err, ephemeral=True)
    run = cta_run_get(run_id)
    await interaction.followup.send(f"✅ **{cta_run_title(run)}** publicada en <#{bs.get("cta")}>.", ephemeral=True)


async def cta_only_name_autocomplete(interaction: discord.Interaction, current: str):
    """Autocompletado de /cta: solo composiciones que no son de content."""
    rows = db_fetchall("SELECT name FROM cta_compositions WHERE guild_id=? AND content=0 AND name LIKE ? COLLATE NOCASE ORDER BY name COLLATE NOCASE LIMIT 25",
                       (interaction.guild_id, f"%{current.strip()}%"))
    return [app_commands.Choice(name=r["name"][:100], value=r["name"]) for r in rows]


cta_command.autocomplete("nombre")(cta_only_name_autocomplete)


@bot.tree.command(name="reset", description="Publicar una CTA de reset en este canal: queda fijada y puede durar más de un día", guild=GUILD_OBJ)
@app_commands.describe(nombre="Nombre de la composición",
                       titulo="Título (opcional). Por defecto: fecha y hora UTC redondeada de publicación, ej. CTA 31/10 22 UTC",
                       cerrar_parties="Parties cerradas hasta que las demás estén completas, ej: 4,5 (se abren antes con !abrirparties)",
                       dps_al_final="true = en la Party 3 y 4 los DPS se habilitan cuando el resto de roles de esas parties está completo")
async def reset_command(interaction: discord.Interaction, nombre: str, titulo: Optional[str] = None,
                        cerrar_parties: Optional[str] = None, dps_al_final: bool = False):
    """Igual que /cta (inscripción, split, stats, loot del recolector desde que cierra la inscripción, log final a la web al
    cerrarla), pero se publica en el canal donde se manda, el panel queda fijado y el hilo dura 7 días."""
    if not interaction.guild or not isinstance(interaction.user, discord.Member):
        return await interaction.response.send_message("Este comando solo funciona dentro del servidor.", ephemeral=True)
    if not is_cta_manager(interaction.user):
        return await interaction.response.send_message("No tenés permisos para iniciar un reset (solo Staff, Caller y Council).", ephemeral=True)
    if not isinstance(interaction.channel, discord.TextChannel):
        return await interaction.response.send_message("Usá `/reset` en un canal de texto (no en un hilo).", ephemeral=True)
    if titulo and len(" ".join(titulo.split())) > 80:
        return await interaction.response.send_message("❌ El título puede tener hasta 80 caracteres.", ephemeral=True)
    comp, err = cta_pick_composition(interaction.guild_id, nombre, interaction.user.id)
    if comp is None:
        return await interaction.response.send_message(err, ephemeral=True)
    if comp.get("content"):
        return await interaction.response.send_message(f"**{comp['name']}** es una composición de content: publicala con `/content`.", ephemeral=True)
    try:
        locked = cu.parse_parties(cerrar_parties)
    except ValueError as exc:
        return await interaction.response.send_message(f"❌ {exc}", ephemeral=True)
    comp_parties = {int(sl["party_no"]) for sl in comp["slots"]}
    if any(p not in comp_parties for p in locked):
        return await interaction.response.send_message(
            f"❌ La composición solo tiene las parties {', '.join(str(p) for p in sorted(comp_parties))}.", ephemeral=True)
    if locked and comp_parties <= set(locked):
        return await interaction.response.send_message("❌ Tiene que quedar al menos una party abierta.", ephemeral=True)
    await interaction.response.defer(ephemeral=True)
    run_id, err = await cta_publish(interaction.guild, comp, CTA_DEFAULT_MINUTES, titulo, interaction.user.id,
                                    channel=interaction.channel, dps_last=dps_al_final, locked_parties=locked, reset=True)
    if err:
        return await interaction.followup.send(err, ephemeral=True)
    run = cta_run_get(run_id)
    cta_audit(interaction.guild_id, interaction.user.id, "reset_created", run_id, f"composition={comp['name']}; channel={interaction.channel.id}")
    await interaction.followup.send(f"✅ Reset **{cta_run_title(run)}** publicado y fijado en {interaction.channel.mention}. "
                                    "El loot del recolector se empieza a juntar cuando cerrás la inscripción.", ephemeral=True)


reset_command.autocomplete("nombre")(cta_only_name_autocomplete)


def is_content_manager(member) -> bool:
    """Quién puede usar /content: el rol Content Creator, Council y administradores."""
    return isinstance(member, discord.Member) and (
        is_council_or_admin(member) or any(r.id == CONTENT_CREATOR_ROLE_ID for r in member.roles))


class ContentPrevCloseView(discord.ui.View):
    """Error de /content por tener otro abierto: botón que lleva a cerrar el anterior (mismo flujo que el botón del panel) y link al mensaje."""
    def __init__(self, run: dict):
        super().__init__(timeout=600)
        self.run_id = int(run["id"])
        close = discord.ui.Button(label="Cerrar el anterior", style=discord.ButtonStyle.danger, emoji="🏁")
        close.callback = self._close
        self.add_item(close)
        if run.get("message_id"):
            self.add_item(discord.ui.Button(label="Ir al mensaje", style=discord.ButtonStyle.link,
                                            url=f"https://discord.com/channels/{run['guild_id']}/{run['channel_id']}/{run['message_id']}"))

    async def _close(self, interaction: discord.Interaction):
        await cta_ask_final(interaction, self.run_id, "finished")


@bot.tree.command(name="content", description="Publicar un contenido en este canal (composición de content, split-ava, sin Bomb ni combatlog)", guild=GUILD_OBJ)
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
    prev = db_fetchall("SELECT id FROM cta_runs WHERE guild_id=? AND kind='content' AND created_by=? AND status IN ('open','closed') "
                       "AND final_state IS NULL ORDER BY id DESC LIMIT 1", (interaction.guild_id, interaction.user.id))
    if prev:                                              # un /content abierto por persona: hay que cerrar (o cancelar) el anterior
        prev_run = cta_run_get(int(prev[0]["id"]))
        return await interaction.response.send_message(
            f"❌ Ya tenés abierto **{cta_run_title(prev_run)}**. Cerralo o cancelalo antes de abrir otro /content.",
            view=ContentPrevCloseView(prev_run), ephemeral=True)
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
bot.tree.add_command(cta_admin_group, guild=GUILD_OBJ)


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
        when = f"cierra <t:{int(closes.timestamp())}:R>" if closes < CTA_NO_TIMER_CLOSE else "sin tiempo (cierre con botón)"
        lines.append(f"• CTA **#{r['id']} — {r['composition_name']}** · {when} · {where}")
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
async def cta_asignar(interaction: discord.Interaction, cta_id: int, miembro: discord.Member, numero: app_commands.Range[int, 1, CTA_RESET_MAX_SLOTS], excepcion: bool = False, motivo: Optional[str] = None):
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
    try:
        rows = db_fetchall("SELECT id, closes_at FROM cta_runs WHERE status='open'")
    except Exception as exc:                 # base ocupada: se reintenta en la próxima vuelta (si no, el loop se detiene para siempre)
        print(f"Error leyendo las CTA abiertas: {exc!r}")
        rows = []
    now = datetime.now(timezone.utc)
    for row in rows:
        try:
            if _cta_parse_dt(row["closes_at"]) <= now:
                await cta_close_run(int(row["id"]), reason="timeout")
        except Exception as exc:
            print(f"Error en housekeeping CTA #{row['id']}: {exc}")


    try:
        await cta_remind_unclosed()
    except Exception as exc:
        print(f"Error mandando recordatorios de CTA sin cerrar: {exc!r}")


CTA_CLOSE_REMINDER_SECONDS = 90 * 60     # 1 h 30 min después de lanzar /cta o /content


async def cta_remind_unclosed():
    """MD a quien lanzó un /cta o /content que sigue sin cerrarse 1 h 30 min después. Una sola vez por CTA."""
    now = datetime.now(timezone.utc)
    rows = db_fetchall("SELECT id FROM cta_runs WHERE kind IN ('cta','content') AND final_state IS NULL "
                       "AND status IN ('open','closed') AND close_reminded IS NULL")
    for row in rows:
        run = cta_run_get(int(row["id"]))
        if not run:
            continue
        age = (now - _cta_parse_dt(run["created_at"])).total_seconds()
        if age < CTA_CLOSE_REMINDER_SECONDS or cta_is_reset(run):     # /reset dura más de un día: sin MD de recordatorio
            continue
        with sqlite3.connect(DB_PATH, timeout=30) as conn:      # se reclama antes de mandar: nunca dos MD por la misma CTA
            claimed = conn.execute("UPDATE cta_runs SET close_reminded=1 WHERE id=? AND close_reminded IS NULL", (int(run["id"]),)).rowcount
            conn.commit()
        if not claimed or age > 86400:                          # más de un día: CTA vieja (de antes de este cambio), sin MD
            continue
        link = (f"https://discord.com/channels/{run['guild_id']}/{run['channel_id']}/{run['message_id']}"
                if run.get("message_id") else f"<#{run['channel_id']}>")
        what = "tu contenido" if run.get("kind") == "content" else "tu CTA"
        try:
            user = bot.get_user(int(run["created_by"])) or await bot.fetch_user(int(run["created_by"]))
            await user.send(f"⏰ Pasó 1 h 30 min y {what} **{cta_run_title(run)}** sigue sin cerrarse. "
                            f"Cuando termine, cerrala con el botón del panel: {link}")
        except Exception as exc:
            print(f"CTA #{run['id']}: no pude mandar el MD de recordatorio: {exc!r}")


@cta_housekeeping.before_loop
async def before_cta_housekeeping():
    await bot.wait_until_ready()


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
        ("/compo ver-builds nombre [build]", "Miembros", "Muestra las builds de una composición importada de la web: la lista con las posiciones donde se usa cada una y un menú para elegir una y ver su imagen (equipo, comida, poción y habilidades). Con `build` va directo a la imagen. Usa lo ya guardado: no consulta el sitio."),
        ("/compo ver-armaduras nombre", "Miembros", "Cuántas armaduras de placas (pecho) hay en cada party de una composición importada de la web, por ejemplo P1: Royal Armor 3, Judicator Armor 3. Cuenta la build principal de cada posición."),
        ("/cta nombre [titulo] [programar]", "Staff, Caller, Council", "Publica una CTA en el canal de CTA. Cada posición pide uno de los 11 roles de juego. No tiene tiempo: las inscripciones las cierra quien la publicó o el Council con el botón «Cerrar inscripciones» (ahí se crea el panel de stats con las tareas del killboard). El título por defecto es la fecha y hora UTC redondeada de publicación (ej: CTA 31/10 22 UTC). `programar` (HH:MM UTC) la publica más tarde con @everyone y @here. Al cerrar la inscripción se arma el hilo del split y se crea el panel del combatlog con su tarea; al cerrar la CTA se crea la tarea del split. El rol Bomb se anota escribiendo `bomb` en el hilo de la CTA (y se desanota con `- bomb`); van al split y cuentan como anotados, en una lista aparte del panel. El rol Combat Looter se anota con `cl` (y se desanota con `- cl`) y entra al split como looter. Staff, Caller y Council pueden anotar o sacar a otros con «@persona bomb», «@persona cl», «@persona - bomb» o «@persona - cl». Al cerrar o cancelar la CTA se borra su hilo."),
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
        ("/compo importar nombre compo [content] · actualizar nombre [compo]", "Council / Admin", "Trae una composición de la web de Smogg (cada posición toma el rol de Discord según el arma) y la vuelve a leer cuando la modificás, mostrando los cambios antes de aplicar. Las de AlbionZvZ se importan primero en la web (Composiciones → Importar de albionzvz). Con `compo` en actualizar, una composición que venía de AlbionZvZ pasa a usar la de Smogg."),
        ("/regear build · slot · party · bomb · quitar · lista", "Staff, Council", "Qué builds, slots, parties y bombs tienen regear y cuántas Wuju Coins se pagan (lo mismo que Guild → Regear en la web). El panel para pedirlo sale solo al cerrar cada CTA y dura 1 hora; los canales se eligen con `/panel regear`."),
        ("/compo builds nombre link", "Council / Admin", "Pone (o quita) el link de builds que aparece como «Builds» en el panel de la CTA."),
        ("/compo reglas listar|agregar|quitar|discord|restablecer", "Council / Admin", "Qué rol de combate (tank, healer, dps...) es cada arma. Viene con una lista por defecto y se puede editar."),
    ]),
    ("✍️ Dentro del hilo de una CTA", [
        ("`!lock @Rol` · `!unlock [@Rol]`", "Staff, Caller, Council", "Dentro del hilo de la CTA: bloquea un rol de permiso (ej. `!lock @Healer`, también por nombre y varios separados por coma). Quien tenga ese rol solo puede anotarse en posiciones de ese rol, aunque tenga otros. Dura hasta `!unlock @Rol` (o `!unlock` para todos). El Staff igual puede anotarlo a mano. `!lock` solo muestra los bloqueos."),
        ("`!libre @Rol` · `!nolibre [@Rol]`", "Staff, Caller, Council", "Dentro del hilo de la CTA: libera un rol de permiso (ej. `!libre @Tank`, también por nombre y varios separados por coma). Cualquiera puede anotarse en posiciones de ese rol aunque no lo tenga. El `!lock` tiene prioridad. Dura hasta `!nolibre @Rol` (o `!nolibre` para todos). `!libre` solo muestra los roles libres."),
        ("`!voice`", "Staff, Caller, Council", "Dentro del hilo de la CTA: quién está en el canal de voz de la CTA sin estar anotado (los de bomb no cuentan) y quién está anotado (posición, Bomb o CL) sin estar en voz."),
        ("`!abrirparties [números]`", "Staff, Caller, Council", "Dentro del hilo de la CTA: abre las parties cerradas con `cerrar_parties` aunque las demás no estén llenas (sin números, todas; ej: `!abrirparties 5`)."),
        ("`!cerrarparties <números>`", "Staff, Caller, Council", "Dentro del hilo de la CTA: cierra parties con la CTA ya abierta hasta que las demás estén completas, igual que `cerrar_parties` (ej: `!cerrarparties 4 5`). Los ya anotados se quedan."),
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
        ("/miembros inactivos · kick-lista · fuera-guild", "Staff / Council / Admin", "Más de 7 días sin conectarse (según el último export de la guild), candidatos a expulsar por motivo (inactivos, menos de 7 CTA, menos de 3 VODs) marcando quién tiene /ausencia, y registrados que ya no están en la guild con opción de expulsarlos."),
        ("/inactividad ranking [periodo] [guild] [nivel] [ausencias] [dias_sin_actividad] · jugador persona [periodo]", "Staff / Council", "Ranking público (sin pings, con Excel) de actividad de Smogg y Smogged: arriba los que no llegan a 7 CTA por semana (killboard o anotado + 20 min de voz, contados aparte); content, orbes y fama del juego como puntajes separados; /ausencia y actividad en Discord solo se mencionan. Sugiere pases entre guilds. `jugador` muestra la ficha completa."),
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
        ("/bomb stats bomb", "Miembros", "Stats de la bomb en general: winrate, peleas, kills, muertes, KDA (kills / muertes), muertes en el 1er engage y tops (kills, KDA, muertes). Cuentan las CTA en que cada uno se anotó como Bomb con esa bomb (igual que la web)."),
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
        ("/gastos", "Miembros", "Carga una compra hecha para la guild: pide el monto, las fotos (hasta 10), en qué tab quedó y si fue en HO o en City. Llega al canal de gastos; el Council la aprueba (confirmando o cambiando el monto, que se suma al balance) o la rechaza con un motivo que le llega a la persona por privado."),
        ("/canal gastos [canal]", "Council", "Define el canal donde llegan los pedidos de /gastos."),
        ("/canal logs guildshop [canal]", "Council", "Define el canal donde se registra cada transacción del Guild Shop."),
        ("/eco set-balance usuario cantidad", "Admin", "Deja el balance de una persona exactamente en ese número."),
        ("/eco eco-stats", "Staff", "Muestra el total de Wuju Coins cargado en el servidor."),
        ("/eco historico-bal reset", "Admin", "Pone en cero el Balance histórico de todos (no toca los balances)."),
        ("/eco embo icono emoji", "Admin", "Cambia el icono del embo (emoji del servidor o común); 'quitar' vuelve a 🍾."),
        ("/top tipo:embo", "Miembros", "Quién debe más embo (balance negativo), de la mayor deuda a la menor."),
        ("/top tipo:wujupon", "Miembros", "Quién más ganó con Wujupón: Wuju neto (premios − cartas malas) + silver entregado."),
        ("/top tipo:rolsec", "Miembros", "Los que menos juegan su rol main: % de sus CTA cerradas en las que jugaron el main (mínimo 5 CTA) y qué rol juegan más."),
        ("/top tipo:bomb", "Miembros", "Las bombs ordenadas por KDA de la bomb (kills / muertes, sin asistencias), con winrate, kills y muertes. Las que no tienen peleas van al final."),
        ("/eco embo importar-historico archivo", "Admin", "Carga al balance de embo todos los movimientos del archivo a los jugadores registrados con ese nick y lista los no encontrados (sin duplicar si se sube dos veces)."),
        ("/eco embo cargar-dia archivo smogged [fecha]", "Staff", "Carga las embotelladas de los logs de Smogg y Smogged (los dos juntos): sin fecha, todos los días anteriores a hoy (UTC) sin repetir lo ya cargado; con fecha, solo ese día. Lista los no encontrados y cierra los encargos diarios."),
        ("/verhistorial [usuario] [completo]", "Todos / Staff", "Tus últimos 20 movimientos de Wuju Coins por DM. Con `completo:true` te llega TODO el historial como archivo CSV, solo visible para vos en el canal. El staff puede ver los de otra persona."),
        ("/timeradd material mapa tiempo [tier]", "Miembros registrados", "Agrega un timer (hora UTC en que sale; si ya hay uno igual con el mismo material, mapa, tier y hora, no lo duplica) al panel que corresponde: Nodos, Vortex y Cores o Dragones. Los paneles se ordenan solos por hora y etiquetan a quien puso el timer. Cada línea muestra en cuánto sale (timestamp de Discord) y la hora UTC fija."),
    ]),
    ("🎁 Sorteos y roles", [
        ("/sorteo premio tiempo [ganadores] [rol] [otros_roles] [main]", "Staff / Council", "Crea un sorteo con botón para anotarse; elige ganadores reales y sin repetir. Con `rol` y `otros_roles` (@rol1 @rol2) solo se anota quien tenga alguno de esos roles; con `main` (ej: Healer, Tank), solo quien tenga uno de esos roles main cargado. Si ponés los dos, hay que cumplir los dos."),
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
            focoweb_request_push(1.0)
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

    if not stats_web_loop.is_running():
        stats_web_loop.start()
        print("✅ Stats a la web iniciado")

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



