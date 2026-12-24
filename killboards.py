"""Killboards cargados por el staff (/killboard cargar|borrar|probar), tops (/top) y estadísticas (/stats jugador · /stats casino)."""
import asyncio
import io
import os
import re
import time
import traceback
from typing import Dict, List, Optional

import discord
from discord import app_commands
from discord.ext import commands

import ctautil as cu
import ctavoice as cv
import cta_autowarn as aw
import cta_topos
import killboard_db as kb
import registration_db as rdb
import splits_db as sdb
import cores_db as odb
import chestaudit_db as ca
import foco_db as fdb
from dbutil import connect
from permisos import is_council_or_admin as can_manage

try:
    import statscard                                   # tarjeta PNG de /stats (Pillow); si falla, /stats manda el embed de texto
except Exception:
    traceback.print_exc()
    statscard = None

NO_MENTIONS = discord.AllowedMentions.none()
GUILD_NAME = os.getenv("ALBION_GUILD_NAME", "Smogg")
# Guilds hermanas que cuentan igual en los killboards (mismo formato que en bot.py: "Nombre:ID,...").
KB_GUILDS = (GUILD_NAME,) + tuple(x.split(":", 1)[0].strip() for x in os.getenv("ALBION_EXTRA_GUILDS", "Smogged:PrAIGLB7QDiq2aARE6brwQ").split(",") if ":" in x)
GUILD_LABEL = "/".join(KB_GUILDS)
REGION = os.getenv("ALBIONBB_REGION", "eu")
BASE_URL = f"https://api.albionbb.com/{REGION}"
# API oficial de Albion (la misma que usa el analizador de killboard de la web): primero se prueba acá y, si falla, AlbionBB.
GAMEINFO_BASE = os.getenv("KB_GAMEINFO_BASE", "https://gameinfo.albiononline.com").rstrip("/")   # Smogg/Smogged están en Américas
GI_PAGE, GI_MAX_PAGES = 51, 40                           # 51 = máximo por pedido de la API; 40 páginas ≈ 2000 muertes
RESULTS_BATCH = 150                                     # killboards viejos por uso de /killboard resultados
from permisos import BOMB_ROLE_ID
from permisos import STAFF_ROLE_ID
from permisos import CALLER_ROLE_ID
from permisos import OPINOLOGO_ROLE_ID
from permisos import MIEMBRO_ROLE_ID
MAX_BATTLES_PER_LOAD = 15
USER_COOLDOWN = 10
from permisos import LEGACY_ROLE_ID as CORE_MEMBER_ROLE_ID   # ex Legacy: se destaca en /stats
from permisos import COUNCIL_ROLE_ID
# Rango que muestra la tarjeta de /stats: el de mayor prioridad que tenga la persona (Staff = Municipal).
STATS_BLOCKED_CHANNEL_ID = int(os.getenv("STATS_BLOCKED_CHANNEL_ID", "1557135745523912875"))   # /stats no se usa acá…
STATS_CHANNEL_HINT_ID = int(os.getenv("STATS_CHANNEL_HINT_ID", "1565174643642597467"))         # …se indica usar este
PER_FIGHT_KEYS = ("kills", "assists", "damage")   # en /top muestran también el promedio por killboard de referencia
STATS_COOLDOWN = float(os.getenv("STATS_COOLDOWN", "8"))   # segundos entre dos /stats de la misma persona
RANK_PRIORITY = (("council", COUNCIL_ROLE_ID), ("municipal", STAFF_ROLE_ID), ("core", CORE_MEMBER_ROLE_ID), ("member", MIEMBRO_ROLE_ID))


def guild_rank(member) -> Optional[str]:
    ids = {getattr(r, "id", None) for r in getattr(member, "roles", [])}
    return next((rank for rank, rid in RANK_PRIORITY if rid in ids), None)


def voice_without_kb(present, signed, regs, kb_names):
    """Gente que estuvo en voz, no se anotó y no figura en el killboard.
    regs: [(discord_id, nombre de personaje)] · kb_names: nombres normalizados del killboard.
    Devuelve ([(discord_id, [personajes])] sin killboard, [discord_id] sin personaje registrado que no se puede comprobar)."""
    chars: dict = {}
    for did, name in regs:
        chars.setdefault(int(did), []).append(name)
    missing, unknown = [], []
    for uid in sorted(set(present) - set(signed)):
        names = chars.get(uid)
        if not names:
            unknown.append(uid)
        elif not any(kb.norm(n) in kb_names for n in names):
            missing.append((uid, names))
    return missing, unknown


def weapon_mismatches(expected: Dict[int, tuple], regs, used: Dict[str, Dict[str, int]]) -> List[tuple]:
    """Anotados que en el killboard usaron un arma distinta a la de su posición.
    expected = {user_id: (posición, {armas válidas})} · regs = [(discord_id, personaje)] · used = {personaje_norm: {arma: veces}}.
    Quien no aparece con arma en el killboard no se lista. Devuelve [(user_id, posición, armas válidas, {arma: veces})]."""
    chars: Dict[int, set] = {}
    for did, name in regs:
        chars.setdefault(int(did), set()).add(kb.norm(name))
    out = []
    for uid, (pos, valid) in expected.items():
        if not valid:
            continue
        seen: Dict[str, int] = {}
        for c in chars.get(int(uid), ()):
            for w, n in (used.get(c) or {}).items():
                seen[w] = seen.get(w, 0) + n
        if seen and not (set(seen) & set(valid)):
            out.append((int(uid), pos, set(valid), seen))
    return out


def weapon_check_text(rows: List[tuple], name_of, limit: int = 1900) -> str:
    title = f"🔀 **Usaron otra arma que la de su posición** ({len(rows)})"
    if not rows:
        return title + "\nNadie: todos los que aparecen en el killboard usaron el arma de su posición."
    lines = []
    for uid, pos, valid, seen in rows:
        want = " / ".join(sorted(name_of(w) for w in valid))
        got = ", ".join(name_of(w) for w, _n in sorted(seen.items(), key=lambda x: -x[1]))
        lines.append(f"• <@{uid}> · {pos} · anotado: {want} · usó: {got}")
    text = title + "\n" + "\n".join(lines)
    if len(text) > limit:
        text = text[:limit].rsplit("\n", 1)[0] + "\n…"
    return text


def voice_kb_text(missing, unknown, has_kb: bool, limit: int = 1900) -> str:
    head = "🎧 **En voz, sin anotar y sin killboard**"
    if not has_kb:
        return head + "\n⏳ Falta cargar el killboard para saber quiénes no aparecen. Se actualiza solo al cargarlo."
    lines = [f"{head} ({len(missing)})"] + ([f"• <@{u}> ({', '.join(n)[:60]})" for u, n in missing] or ["Nadie. 🎉"])
    if unknown:
        lines.append(f"❔ **Sin personaje registrado** ({len(unknown)}): no se puede comprobar si estuvieron en el killboard")
        lines += [f"• <@{u}>" for u in unknown]
    out, size = [], 0
    for i, ln in enumerate(lines):
        if size + len(ln) + 1 > limit:
            out.append(f"… y {len(lines) - i} línea(s) más")
            break
        out.append(ln)
        size += len(ln) + 1
    return "\n".join(out)


from permisos import role_ids as _roles


from permisos import is_staff_or_council


def is_loader_in_cta(m) -> bool:
    """Pueden cargar el killboard y la lista de conectados de una CTA (botones del hilo de stats): Staff, Council, Caller y Opinólogo."""
    return is_staff_or_council(m) or bool({CALLER_ROLE_ID, OPINOLOGO_ROLE_ID} & _roles(m))


def is_member(m) -> bool:
    return MIEMBRO_ROLE_ID in _roles(m) or is_staff_or_council(m)


def parse_ids(text: str) -> List[str]:
    """Acepta IDs, links de una batalla o links /battles/multi?ids=a,b,c. Sin repetidos y en orden."""
    t = (text or "").strip()
    m = re.search(r"[?&]ids=([^&\s]+)", t, re.I)
    if m:
        t = m.group(1)
    out: List[str] = []
    for x in re.findall(r"\d{5,}", t):
        if x not in out:
            out.append(x)
    return out


def extract_guild_names(data, guild_name) -> List[str]:
    """Nombres de la guild (o guilds) que figuran en cualquier parte de la ficha de la batalla (para la asistencia)."""
    gls = {kb.norm(g) for g in ([guild_name] if isinstance(guild_name, str) else guild_name)}
    found = {}

    def walk(o):
        if isinstance(o, dict):
            n = o.get("Name") or o.get("name")
            g = o.get("GuildName") or o.get("guildName")
            go = o.get("Guild") or o.get("guild")
            if not g and isinstance(go, dict):
                g = go.get("Name") or go.get("name")
            elif not g and isinstance(go, str):
                g = go
            if isinstance(n, str) and isinstance(g, str) and kb.norm(g) in gls:
                found.setdefault(kb.norm(n), n)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(data)
    return list(found.values())


async def _say(interaction, text, **kw):
    try:
        if interaction.response.is_done():
            return await interaction.followup.send(text, ephemeral=True, allowed_mentions=NO_MENTIONS, **kw)
        return await interaction.response.send_message(text, ephemeral=True, allowed_mentions=NO_MENTIONS, **kw)
    except Exception:
        traceback.print_exc()


def find_cta_by_stats_thread(db_path: str, thread_id: int) -> Optional[dict]:
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT * FROM cta_runs WHERE stats_thread_id=?", (thread_id,)).fetchone()
        return dict(r) if r else None
    except Exception:
        return None
    finally:
        conn.close()


def battle_exists(db_path: str, battle_id: str) -> bool:
    conn = connect(db_path)
    try:
        return conn.execute("SELECT 1 FROM kb_battles WHERE battle_id=?", (battle_id,)).fetchone() is not None
    finally:
        conn.close()


class ConfirmDeleteView(discord.ui.View):
    def __init__(self, cog: "KillboardCog", battle_id: str, user_id: int):
        super().__init__(timeout=120)
        self.cog, self.battle_id, self.user_id, self.done = cog, battle_id, user_id, False
        ok = discord.ui.Button(label="Sí, borrar", style=discord.ButtonStyle.danger)
        no = discord.ui.Button(label="Cancelar", style=discord.ButtonStyle.secondary)
        ok.callback, no.callback = self._ok, self._no
        self.add_item(ok)
        self.add_item(no)

    async def interaction_check(self, interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("Esto no es tuyo.", ephemeral=True)
            return False
        return True

    async def _no(self, interaction):
        self.done = True
        await interaction.response.edit_message(content="Listo, no se borró nada.", view=None)

    async def _ok(self, interaction):
        if self.done:
            return await interaction.response.send_message("Ya fue procesado.", ephemeral=True)
        self.done = True
        row = await self.cog.run(self.cog._battle_row, self.battle_id)
        ok = await self.cog.run(kb.delete_battle, self.battle_id, interaction.user.id)
        await interaction.response.edit_message(content=("🗑️ Killboard borrado. Sus datos ya no cuentan en las stats." if ok else "Ese killboard ya no existe."), view=None)
        if ok and row and row.get("cta_id"):
            await self.cog.refresh_stats_panel(int(row["cta_id"]))


def _kb_answer(db_path: str, cta_id: int) -> Optional[int]:
    """Respuesta al terminar la CTA: 1 = hubo killboard, 0 = no hubo, None = todavía no se cerró (o no se respondió)."""
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT has_killboard FROM cta_runs WHERE id=?", (cta_id,)).fetchone()
        return None if not r or r["has_killboard"] is None else int(r["has_killboard"])
    except Exception:
        return None
    finally:
        conn.close()


def kb_block_reason(answer: Optional[int]) -> Optional[str]:
    """El killboard de una CTA solo se carga si al cerrarla se respondió que hubo. Devuelve el motivo si no se puede."""
    if answer == 1:
        return None
    if answer == 0:
        return "🚫 Al terminar esta CTA se indicó que no hubo killboard: no se carga."
    return "🔒 El killboard se habilita al cerrar la CTA, si se indica que hubo killboard."


def cta_of_panel_message(db_path: str, message_id: int) -> Optional[dict]:
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT * FROM cta_runs WHERE stats_message_id=?", (message_id,)).fetchone()
        return dict(r) if r else None
    except Exception:
        return None
    finally:
        conn.close()


class KillboardModal(discord.ui.Modal, title="Cargar killboard"):
    links = discord.ui.TextInput(label="Links o IDs de AlbionBB", style=discord.TextStyle.paragraph,
                                 placeholder="Pegá uno o varios links, separados por espacio o coma", max_length=1500)

    def __init__(self, cog: "KillboardCog", cta_id: int):
        super().__init__(timeout=600)
        self.cog, self.cta_id = cog, cta_id

    async def on_submit(self, interaction: discord.Interaction):
        if not is_loader_in_cta(interaction.user):
            return await _say(interaction, "🔒 Solo el Staff, el Council, el Caller y el Opinólogo pueden cargar killboards.")
        await self.cog.do_load(interaction, self.cta_id, str(self.links.value))


class StatsPanelView(discord.ui.View):
    """Botones del panel de stats de cada CTA (persistentes: sobreviven a los reinicios)."""
    def __init__(self, cog: "KillboardCog", kb_enabled: bool = True):
        super().__init__(timeout=None)
        self.cog = cog
        self.load_kb.disabled = not kb_enabled       # se habilita al cerrar la CTA si hubo killboard

    async def _cta(self, interaction: discord.Interaction) -> Optional[dict]:
        if not is_loader_in_cta(interaction.user):
            await _say(interaction, "🔒 Solo el Staff, el Council, el Caller y el Opinólogo pueden usar estos botones.")
            return None
        cta = await self.cog.run(cta_of_panel_message, interaction.message.id) if interaction.message else None
        if cta is None:
            await _say(interaction, "❌ No encuentro la CTA de este panel.")
        return cta

    @discord.ui.button(label="Cargar killboard", emoji="🗡️", style=discord.ButtonStyle.primary, custom_id="kbpanel:killboard")
    async def load_kb(self, interaction: discord.Interaction, button: discord.ui.Button):
        cta = await self._cta(interaction)
        if cta:
            reason = kb_block_reason(cta.get("has_killboard"))
            if reason:
                return await _say(interaction, reason)
            await interaction.response.send_modal(KillboardModal(self.cog, int(cta["id"])))

    @discord.ui.button(label="Cargar conectados", emoji="📋", style=discord.ButtonStyle.secondary, custom_id="kbpanel:online")
    async def load_online(self, interaction: discord.Interaction, button: discord.ui.Button):
        cta = await self._cta(interaction)
        if cta:
            where = f"<#{cta['stats_thread_id']}>" if cta.get("stats_thread_id") else "el hilo de stats"
            await _say(interaction, f"📋 Subí el bloc de notas con los conectados (.txt) en {where} y lo leo solo. "
                                    "También podés usar `/killboard conectados` ahí adentro. Si lo subís de nuevo, reemplaza al anterior.")


class KillboardCog(commands.Cog):
    killboard = app_commands.Group(name="killboard", description="Cargar y administrar killboards", guild_only=True)

    def __init__(self, bot, db_path: str, guild_id: int):
        self.bot, self.db_path, self.guild_id = bot, db_path, guild_id
        self._last_use: dict = {}

    async def cog_load(self):
        await asyncio.to_thread(kb.init_schema, self.db_path)
        await asyncio.to_thread(aw.init_schema, self.db_path)
        self.bot.add_view(StatsPanelView(self))

    async def run(self, fn, *a):
        return await asyncio.to_thread(fn, self.db_path, *a)

    def _battle_row(self, db_path: str, battle_id: str):
        conn = connect(db_path)
        try:
            r = conn.execute("SELECT * FROM kb_battles WHERE battle_id=?", (battle_id,)).fetchone()
            return dict(r) if r else None
        finally:
            conn.close()

    # ---------- AlbionBB ----------
    async def fetch_json(self, url: str, params: Optional[dict] = None):
        import aiohttp
        headers = {"User-Agent": "Mozilla/5.0 (compatible; SmoggBot/1.0)", "Accept": "application/json"}
        async with self.bot.http_session.get(url, params=params, headers=headers, timeout=aiohttp.ClientTimeout(total=45)) as resp:
            if resp.status != 200:
                raise RuntimeError(f"HTTP {resp.status}")
            return await resp.json(content_type=None)

    async def _gameinfo_events(self, battle_id: str) -> list:
        """Todas las muertes de la batalla desde la API oficial (events/battle/<id>, de a 51)."""
        out = []
        for page in range(GI_MAX_PAGES):
            part = await self.fetch_json(f"{GAMEINFO_BASE}/api/gameinfo/events/battle/{battle_id}",
                                         {"offset": page * GI_PAGE, "limit": GI_PAGE})
            if not isinstance(part, list):
                raise RuntimeError("la API de Albion no devolvió una lista de eventos")
            out += [e for e in part if isinstance(e, dict)]
            if len(part) < GI_PAGE:
                break
        if not out:
            raise RuntimeError("la API de Albion no tiene eventos de esa batalla")
        return out

    async def fetch_events(self, battle_id: str) -> list:
        """Eventos de la batalla: API oficial de Albion y, si falla, AlbionBB (como antes)."""
        try:
            return await self._gameinfo_events(battle_id)
        except Exception as exc:
            print(f"Killboard {battle_id}: API oficial falló ({exc!r}), pruebo AlbionBB")
        events = await self.fetch_json(f"{BASE_URL}/battles/kills", {"ids": battle_id})
        if not isinstance(events, list):
            raise RuntimeError("la respuesta de kills no tiene el formato esperado")
        return events

    async def fetch_detail(self, battle_id: str):
        try:
            d = await self.fetch_json(f"{GAMEINFO_BASE}/api/gameinfo/battles/{battle_id}")
            if isinstance(d, dict) and d:
                return d
        except Exception as exc:
            print(f"Killboard {battle_id}: ficha en la API oficial falló ({exc!r}), pruebo AlbionBB")
        return await self.fetch_json(f"{BASE_URL}/battles/{battle_id}")

    async def fetch_battle(self, battle_id: str) -> dict:
        events = await self.fetch_events(battle_id)
        parsed = kb.parse_events(events, KB_GUILDS)
        try:
            detail = await self.fetch_detail(battle_id)
            kb.add_attendees(parsed, extract_guild_names(detail, KB_GUILDS))
        except Exception as exc:                         # la ficha solo suma asistencia: si falla, se sigue con los eventos
            print(f"Killboard {battle_id}: no pude leer la ficha de la batalla: {exc!r}")
        return parsed

    # ---------- /killboard cargar ----------
    @killboard.command(name="cargar", description="Cargar killboards de AlbionBB (en el hilo de stats de una CTA, o sueltos)")
    @app_commands.describe(enlaces="Links o IDs de AlbionBB (varios separados por coma o espacio)")
    async def cargar(self, interaction: discord.Interaction, enlaces: str):
        me = interaction.user
        cta = await self.run(find_cta_by_stats_thread, interaction.channel.id) if interaction.channel else None
        if cta is not None:
            if not is_loader_in_cta(me):
                return await _say(interaction, "🔒 Solo el Staff, el Council, el Caller y el Opinólogo pueden cargar killboards.")
        elif not is_staff_or_council(me):
            return await _say(interaction, "🔒 Solo el Staff y el Council pueden cargar killboards sueltos. Para el de una CTA, usá el hilo de stats de esa CTA.")
        await self.do_load(interaction, int(cta["id"]) if cta else None, enlaces, me)

    async def do_load(self, interaction: discord.Interaction, cta_id: Optional[int], enlaces: str, me=None):
        """Carga los killboards (comando /killboard cargar o botón del panel de stats). Los permisos se chequean antes."""
        me = me or interaction.user
        if cta_id is not None:
            reason = kb_block_reason(await self.run(_kb_answer, cta_id))
            if reason:
                return await _say(interaction, reason)
        ids = parse_ids(enlaces)
        if not ids:
            return await _say(interaction, "❌ No encontré ningún ID de batalla en lo que mandaste.")
        if len(ids) > MAX_BATTLES_PER_LOAD:
            return await _say(interaction, f"❌ Máximo {MAX_BATTLES_PER_LOAD} batallas por vez.")
        await interaction.response.defer(ephemeral=True)
        lines, loaded, linked = [], 0, 0                  # linked: ya cargadas que quedan (o ya estaban) en esta CTA
        for bid in ids:
            if await self.run(battle_exists, bid):
                if cta_id is None:
                    lines.append(f"↪️ `{bid}` ya estaba cargado: lo salteé.")
                    continue
                state, other = await self.run(kb.attach_to_cta, bid, cta_id, me.id)
                if state == "attached":
                    linked += 1
                    lines.append(f"🔗 `{bid}` ya estaba cargado suelto: ahora cuenta para esta CTA.")
                elif state == "same":
                    linked += 1
                    lines.append(f"↪️ `{bid}` ya estaba cargado en esta CTA.")
                elif state == "other":
                    lines.append(f"⚠️ `{bid}` ya está cargado en la CTA #{other}: no lo moví. Si es de esta, borralo con `/killboard borrar` y cargalo acá.")
                else:
                    lines.append(f"↪️ `{bid}` ya estaba cargado: lo salteé.")
                continue
            try:
                parsed = await self.fetch_battle(bid)
            except Exception as exc:
                lines.append(f"❌ `{bid}`: no pude leerlo de AlbionBB ({exc}).")
                continue
            if not parsed["players"]:
                lines.append(f"⚠️ `{bid}`: no encontré jugadores de **{GUILD_LABEL}** (¿otro ID o servidor?). No se guardó.")
                continue
            try:
                res = await self.run(kb.save_battle, bid, cta_id, me.id, parsed)
            except Exception:
                traceback.print_exc()
                lines.append(f"❌ `{bid}`: error guardando.")
                continue
            if res == "dup":
                lines.append(f"↪️ `{bid}` ya estaba cargado: lo salteé.")
                continue
            loaded += 1
            warn = f" ⚠️ {parsed['ts_missing']} muerte(s) sin hora" if parsed["ts_missing"] else ""
            lines.append(f"✅ `{bid}`: {len(parsed['players'])} jugadores de {GUILD_LABEL}, {parsed['smogg_deaths']} muertes propias.{warn}")
        await _say(interaction, "\n".join(lines))
        if cta_id is not None and (loaded or linked):
            await self.after_cta_load(interaction, cta_id)

    async def after_cta_load(self, interaction: discord.Interaction, cta_id: int):
        # primero la tarea, y cada paso aislado: si uno falla, los demás igual se hacen
        enc = self.bot.get_cog("EncargosCog")
        if enc is not None:
            try:
                await enc.complete_by_source(f"cta:{cta_id}:killboard", interaction.user.id)
            except Exception:
                traceback.print_exc()
        for step in (self.refresh_stats_panel, self.sync_split_suggestions):
            try:
                await step(cta_id)
            except Exception:
                traceback.print_exc()
        if not is_staff_or_council(interaction.user):
            return await _say(interaction, "📎 Killboard cargado. Las comparaciones con voz las ve el Staff.")
        try:
            text = await self.comparison_text(cta_id)
        except Exception:
            traceback.print_exc()
            return
        for chunk in _chunks(text):
            await _say(interaction, chunk)

    async def comparison_text(self, cta_id: int) -> str:
        regs = await self.run(rdb.all_registrations)
        name2id = {kb.norm(r.char_name): int(r.discord_id) for r in regs}
        kb_names = await self.run(kb.names_in_cta, cta_id)
        kb_ids = {name2id[n] for n in kb_names if n in name2id}
        unmapped = sorted(v for n, v in kb_names.items() if n not in name2id)
        voice = await self.run(cv.present_users, cta_id)
        signed = {int(p["user_id"]) for p in await self.run(cu.positions, cta_id)}
        voice_not_kb = sorted(voice - kb_ids)
        kb_not_voice = sorted(kb_ids - voice)
        topos = sorted(voice - signed - kb_ids)

        def block(title, ids):
            return f"{title} ({len(ids)})\n" + ("\n".join(f"• <@{u}>" for u in ids) if ids else "Nadie.")
        parts = [block("🎧 **En voz pero NO en el killboard**", voice_not_kb),
                 block("🗡️ **En el killboard pero NO estuvieron en voz**", kb_not_voice),
                 block("🕳️ **Topos** (en voz, sin anotarse y sin estar en el killboard)", topos)]
        if unmapped:
            parts.append("ℹ️ Sin Discord registrado (no se pudieron comparar): " + ", ".join(f"`{n}`" for n in unmapped[:40]))
        return "\n\n".join(parts)

    async def recompute_skips(self, cta_id: int) -> List[str]:
        """Skippers = conectados que no están en el killboard ni anotados en la composición (por los personajes registrados)."""
        regs = await self.run(rdb.all_registrations)
        signed = {int(p["user_id"]) for p in await self.run(cu.positions, cta_id)}
        in_compo = [r.char_name for r in regs if int(r.discord_id) in signed]
        return await self.run(kb.recompute_skips, cta_id, in_compo)

    async def sync_split_suggestions(self, cta_id: int) -> None:
        """Cruza conectados y killboard con la lista del split de la CTA y deja las preguntas en el hilo del split:
        · anotados (con personaje registrado) que no estaban conectados ni salen en el killboard → ¿sacarlos?
        · anotados que estaban conectados (o sin lista de conectados) pero no salen en el killboard → ¿sacarlos?
        · gente del killboard que no estaba en la lista → ¿sumarla?"""
        splits_cog = self.bot.get_cog("SplitsCog")
        if splits_cog is None:
            return
        try:
            s = await self.run(sdb.find_by_cta, cta_id)
            if s is None or s.status != "open":
                return
            regs = await self.run(rdb.all_registrations)
            chars: Dict[int, set] = {}
            for r in regs:
                chars.setdefault(int(r.discord_id), set()).add(kb.norm(r.char_name))
            name2id = {kb.norm(r.char_name): int(r.discord_id) for r in regs}
            try:                                          # un alter que peleó cuenta como su dueño
                import alters_db
                for al in await self.run(alters_db.all_alters):
                    name2id.setdefault(kb.norm(al["alter_name"]), int(al["user_id"]))
            except Exception:
                pass
            online = await self.run(kb.online_of_cta, cta_id)
            kb_names = await self.run(kb.names_in_cta, cta_id)
            kb_ids = {name2id[n] for n in kb_names if n in name2id}
            remove = []
            if online:
                remove = [u for u in s.people if u in chars and not (chars[u] & set(online)) and u not in kb_ids]
            no_kb = None                                  # None = sin killboard cargado: no se toca lo ya preguntado
            if kb_names:
                no_kb = [u for u in s.people if u in chars and u not in kb_ids and u not in remove]
            await splits_cog.apply_suggestions(cta_id, remove, sorted(kb_ids - set(s.people)), no_kb=no_kb)
        except Exception:
            traceback.print_exc()

    async def process_online(self, cta_id: int, raw: bytes, actor_id: int) -> str:
        """Procesa el bloc de notas con los conectados. Devuelve el texto para responder."""
        names, total = kb.parse_online_file(raw)
        if not total:
            return "❌ No pude leer el archivo. Tiene que ser el bloc de notas con las columnas \"Character Name\", \"Last Seen\" y \"Roles\"."
        try:                                          # el mismo archivo trae la última conexión de toda la guild (/miembros inactivos)
            import guildcheck_db
            await self.run(guildcheck_db.save_from_export, raw)
        except Exception:
            traceback.print_exc()
        if not names:
            return f"⚠️ El archivo tiene {total} jugadores pero ninguno figura como **Online**. No se guardó."
        await self.run(kb.save_online, cta_id, names)
        await self.refresh_stats_panel(cta_id)
        await self.sync_split_suggestions(cta_id)
        enc = self.bot.get_cog("EncargosCog")
        if enc is not None:
            try:
                await enc.complete_by_source(f"cta:{cta_id}:conectados", actor_id)
            except Exception:
                traceback.print_exc()
        text = f"✅ Lista de conectados cargada: **{len(names)}** online (de {total} en el archivo)."
        skips = await self.run(kb.skips_of_cta, cta_id)
        if not await self.run(kb.battles_of_cta, cta_id):
            return text + "\nℹ️ Falta cargar el killboard para saber quiénes skipearon."
        if skips:
            regs = await self.run(rdb.all_registrations)
            name2id = {kb.norm(r.char_name): int(r.discord_id) for r in regs}
            shown = [f"• {n}" + (f" (<@{name2id[kb.norm(n)]}>)" if kb.norm(n) in name2id else "") for n in skips]
            text += f"\n🚫 **Skippers** ({len(skips)}): estaban conectados y no aparecen en el killboard ni anotados\n" + "\n".join(shown)
        else:
            text += "\n🚫 Skippers: nadie. 🎉"
        return text

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        """Un .txt/.csv con la lista de conectados soltado en un hilo de stats por Staff/Council/Caller se procesa solo."""
        if message.author.bot or not message.attachments or message.guild is None:
            return
        files = [a for a in message.attachments if a.filename.lower().endswith((".txt", ".csv", ".tsv"))]
        if not files or not is_loader_in_cta(message.author):
            return
        cta = await self.run(find_cta_by_stats_thread, message.channel.id)
        if cta is None:
            return
        att = files[0]
        if att.size > 1_000_000:
            return
        try:
            raw = await att.read()
            names, total = kb.parse_online_file(raw)
            if not total:
                return                          # no es la lista de conectados: se ignora
            text = await self.process_online(int(cta["id"]), raw, message.author.id)
            for chunk in _chunks(text):
                await message.reply(chunk, mention_author=False, allowed_mentions=NO_MENTIONS)
        except Exception:
            traceback.print_exc()

    @killboard.command(name="conectados", description="Cargar la lista de conectados (bloc de notas) de una CTA, en su hilo de stats")
    @app_commands.describe(archivo="El .txt con Character Name / Last Seen / Roles")
    async def conectados(self, interaction: discord.Interaction, archivo: discord.Attachment):
        cta = await self.run(find_cta_by_stats_thread, interaction.channel.id) if interaction.channel else None
        if cta is None:
            return await _say(interaction, "❌ Usalo dentro del hilo de stats de una CTA.")
        if not is_loader_in_cta(interaction.user):
            return await _say(interaction, "🔒 Solo el Staff, el Council, el Caller y el Opinólogo pueden cargar la lista de conectados.")
        if archivo.size > 1_000_000:
            return await _say(interaction, "❌ El archivo es demasiado grande.")
        await interaction.response.defer(ephemeral=True)
        text = await self.process_online(int(cta["id"]), await archivo.read(), interaction.user.id)
        for chunk in _chunks(text):
            await _say(interaction, chunk)

    _voice_col_ready = False
    _weapon_col_ready = False
    expected_weapons = None          # bot.py lo define: async (cta_id) -> {user_id: (posición, {armas})}
    weapon_name = None               # bot.py lo define: (arma) -> nombre

    async def refresh_voice_kb(self, cta_id: int):
        """Mantiene en el hilo de stats UN mensaje con «en voz, sin anotar y sin killboard» (se edita al cargar o borrar killboards). Solo con la CTA ya terminada."""
        def load():
            conn = connect(self.db_path)
            try:
                if not KillboardCog._voice_col_ready:
                    try:
                        conn.execute("ALTER TABLE cta_runs ADD COLUMN voice_kb_msg_id INTEGER")
                    except Exception:
                        pass
                    KillboardCog._voice_col_ready = True
                return conn.execute("SELECT stats_thread_id, final_state, voice_kb_msg_id FROM cta_runs WHERE id=?", (cta_id,)).fetchone()
            finally:
                conn.close()
        try:
            run = await asyncio.to_thread(load)
            if not run or not run["stats_thread_id"] or run["final_state"] != "finished":
                return
            present = await self.run(cv.present_users, cta_id)
            signed = {int(p["user_id"]) for p in await self.run(cu.positions, cta_id)}
            names = await self.run(kb.players_of_cta, cta_id)
            regs = [(r.discord_id, r.char_name) for r in await self.run(rdb.all_registrations)]
            missing, unknown = voice_without_kb(present, signed, regs, names)
            text = voice_kb_text(missing, unknown, bool(await self.run(kb.battles_of_cta, cta_id)))
            thread = self.bot.get_channel(int(run["stats_thread_id"])) or await self.bot.fetch_channel(int(run["stats_thread_id"]))
            if run["voice_kb_msg_id"]:
                try:
                    msg = await thread.fetch_message(int(run["voice_kb_msg_id"]))
                    return await msg.edit(content=text, allowed_mentions=NO_MENTIONS)
                except discord.NotFound:
                    pass
            msg = await thread.send(text, allowed_mentions=NO_MENTIONS)

            def save():
                conn = connect(self.db_path)
                try:
                    conn.execute("UPDATE cta_runs SET voice_kb_msg_id=? WHERE id=?", (msg.id, cta_id))
                finally:
                    conn.close()
            await asyncio.to_thread(save)
        except Exception as exc:
            print(f"CTA #{cta_id}: no pude actualizar la lista de voz sin killboard: {exc!r}")

    async def refresh_weapon_check(self, cta_id: int):
        """Mantiene en el hilo de stats UN mensaje con los anotados que usaron otra arma que la de su posición. Solo con la CTA terminada y killboard cargado."""
        if self.expected_weapons is None:
            return

        def load():
            conn = connect(self.db_path)
            try:
                if not KillboardCog._weapon_col_ready:
                    try:
                        conn.execute("ALTER TABLE cta_runs ADD COLUMN weapon_check_msg_id INTEGER")
                    except Exception:
                        pass
                    KillboardCog._weapon_col_ready = True
                return conn.execute("SELECT stats_thread_id, final_state, weapon_check_msg_id FROM cta_runs WHERE id=?", (cta_id,)).fetchone()
            finally:
                conn.close()
        try:
            run = await asyncio.to_thread(load)
            if not run or not run["stats_thread_id"] or run["final_state"] != "finished":
                return
            used = await self.run(kb.weapons_of_cta, cta_id)
            thread = self.bot.get_channel(int(run["stats_thread_id"])) or await self.bot.fetch_channel(int(run["stats_thread_id"]))
            old = None
            if run["weapon_check_msg_id"]:
                try:
                    old = await thread.fetch_message(int(run["weapon_check_msg_id"]))
                except discord.NotFound:
                    old = None
            if not used:                                        # sin killboard (o borrado): no hay nada que comparar
                if old is not None:
                    await old.delete()
                return
            expected = await self.expected_weapons(cta_id) or {}
            regs = [(r.discord_id, r.char_name) for r in await self.run(rdb.all_registrations)]
            rows = weapon_mismatches(expected, regs, used)
            name_of = self.weapon_name or (lambda w: w)
            text = weapon_check_text(rows, lambda w: name_of(w) or w)
            if old is not None:
                return await old.edit(content=text, allowed_mentions=NO_MENTIONS)
            msg = await thread.send(text, allowed_mentions=NO_MENTIONS)

            def save():
                conn = connect(self.db_path)
                try:
                    conn.execute("UPDATE cta_runs SET weapon_check_msg_id=? WHERE id=?", (msg.id, cta_id))
                finally:
                    conn.close()
            await asyncio.to_thread(save)
        except Exception as exc:
            print(f"CTA #{cta_id}: no pude actualizar la lista de armas: {exc!r}")

    _autowarn_col_ready = False
    AUTOWARN_HEADERS = {
        "kb_missing": "🗡️ **Anotados que NO aparecen en el killboard**",
        "weapon_mismatch": "🔀 **Usaron otra arma que la de su posición**",
        "skipper": "🚫 **Skippers** (conectados, sin anotarse y sin killboard)",
    }

    async def refresh_auto_warnings(self, cta_id: int):
        """Warnings automáticos de la CTA terminada (ver cta_autowarn): se recalculan sin duplicar y el hilo de stats
        muestra UN mensaje (o varios si no entra) con los warnings vigentes, agrupados por caso. Se edita en cada cambio."""
        def load():
            conn = connect(self.db_path)
            try:
                if not KillboardCog._autowarn_col_ready:
                    try:
                        conn.execute("ALTER TABLE cta_runs ADD COLUMN autowarn_msg_ids TEXT")
                    except Exception:
                        pass
                    KillboardCog._autowarn_col_ready = True
                return conn.execute("SELECT * FROM cta_runs WHERE id=?", (cta_id,)).fetchone()
            finally:
                conn.close()
        try:
            run = await asyncio.to_thread(load)
            if not run or run["final_state"] != "finished" or self.bot.user is None:
                return
            run = dict(run)
            chars: Dict[int, set] = {}
            for r in await self.run(rdb.all_registrations):
                chars.setdefault(int(r.discord_id), set()).add(kb.norm(r.char_name))
            name2id = {c: u for u, cs in chars.items() for c in cs}
            kb_loaded = bool(await self.run(kb.battles_of_cta, cta_id))
            online = await self.run(kb.online_of_cta, cta_id)
            weapon_rows = []
            if kb_loaded and self.expected_weapons is not None:   # mismo criterio que tenía la lista de armas del hilo
                regs = [(u, c) for u, cs in chars.items() for c in cs]
                weapon_rows = weapon_mismatches(await self.expected_weapons(cta_id) or {}, regs, await self.run(kb.weapons_of_cta, cta_id))
            skip_names = {kb.norm(n): n for n in await self.run(kb.skips_of_cta, cta_id)}
            skippers = {name2id[n] for n in skip_names if n in name2id}
            positions = await self.run(cu.positions, cta_id)
            desired = aw.compute(positions, kb_loaded, chars, await self.run(kb.names_in_cta, cta_id), [r[0] for r in weapon_rows], skippers)
            title = run.get("title") or f"CTA {run.get('composition_name')} #{cta_id}"
            added, removed = await self.run(aw.reconcile, int(run["guild_id"]), cta_id, desired, title, self.bot.user.id)
            name_of = self.weapon_name or (lambda w: w)
            extra: Dict[str, Dict[int, str]] = {"weapon_mismatch": {}, "skipper": {}}
            for uid, pos, valid, seen in weapon_rows:
                want = " / ".join(sorted((name_of(w) or w) for w in valid))
                got = ", ".join((name_of(w) or w) for w, _n in sorted(seen.items(), key=lambda x: -x[1]))
                extra["weapon_mismatch"][uid] = f" · {pos} · anotado: {want} · usó: {got}"
            self._autowarn_dms(cta_id, title, added, removed, extra["weapon_mismatch"])
            if not run.get("stats_thread_id"):
                return
            # ---- mensaje del hilo ----
            for n, shown in skip_names.items():
                if n in name2id:
                    extra["skipper"][name2id[n]] = f" · {shown}"
            cur = await self.run(aw.current, cta_id)
            parts = []
            for kind in aw.KINDS:
                ids = cur.get(kind) or []
                if ids:
                    parts.append(f"{self.AUTOWARN_HEADERS[kind]} ({len(ids)})\n" +
                                 "\n".join(f"• <@{u}>{extra.get(kind, {}).get(u, '')}" for u in ids))
            pending = [t for t, ok in (("killboard", kb_loaded), ("lista de conectados", bool(online))) if not ok]
            text = f"⚠️ **Warnings automáticos** · {discord.utils.escape_markdown(title)}\n\n" + ("\n\n".join(parts) or "✅ Nadie tiene warnings.")
            guild = self.bot.get_guild(int(run["guild_id"]))
            bomb_role = guild.get_role(BOMB_ROLE_ID) if guild else None
            bombs = await self.run(cta_topos.bomb_people, int(run["guild_id"]), [m.id for m in getattr(bomb_role, "members", [])])
            topos = sorted(cta_topos.of_cta(await self.run(cv.present_users, cta_id), positions, bombs))
            if topos:
                text += (f"\n\n🕳️ **En voz sin anotarse** ({len(topos)}) · no es warning, suma al % de topo de la web\n"
                         + "\n".join(f"• <@{u}>" for u in topos))
            if pending:
                text += "\n\n⏳ Falta cargar: " + " y ".join(pending) + " (se actualiza solo al cargarlo)."
            chunks = _chunks(text)
            thread = self.bot.get_channel(int(run["stats_thread_id"])) or await self.bot.fetch_channel(int(run["stats_thread_id"]))
            old_ids = [int(x) for x in str(run.get("autowarn_msg_ids") or "").split(",") if x.strip().isdigit()]
            new_ids = []
            for i, chunk in enumerate(chunks):
                msg = None
                if i < len(old_ids):
                    try:
                        msg = await thread.fetch_message(old_ids[i])
                        await msg.edit(content=chunk, allowed_mentions=NO_MENTIONS)
                    except discord.NotFound:
                        msg = None
                if msg is None:
                    msg = await thread.send(chunk, allowed_mentions=NO_MENTIONS)
                new_ids.append(msg.id)
            for mid in old_ids[len(chunks):]:                  # sobran mensajes de una versión más larga
                try:
                    await (await thread.fetch_message(mid)).delete()
                except discord.NotFound:
                    pass

            def save():
                conn = connect(self.db_path)
                try:
                    conn.execute("UPDATE cta_runs SET autowarn_msg_ids=? WHERE id=?", (",".join(map(str, new_ids)), cta_id))
                finally:
                    conn.close()
            await asyncio.to_thread(save)
        except Exception as exc:
            print(f"CTA #{cta_id}: no pude actualizar los warnings automáticos: {exc!r}")

    # ---------- MD al que recibe un warning automático ----------
    AUTOWARN_DM_KINDS = ()     # MD de warnings desactivados: ningún warning automático se avisa por MD (queda en el hilo de stats y en los logs)
    AUTOWARN_DM_DELAY = 600          # seg: da tiempo a cargar todos los killboards antes de avisar

    def _autowarn_dms(self, cta_id: int, title: str, added, removed, weapon_detail: Dict[int, str]):
        """Programa el MD de los warnings nuevos (con demora) y avisa si se quitó uno ya avisado. No bloquea."""
        pending = self.__dict__.setdefault("_autowarn_dm_pending", set())
        for kind, uid in added:
            key = (cta_id, kind, int(uid))
            if kind in self.AUTOWARN_DM_KINDS and key not in pending:
                pending.add(key)
                asyncio.create_task(self._autowarn_dm_later(key, title, weapon_detail.get(int(uid), "")))
        for kind, uid in removed:
            if kind in self.AUTOWARN_DM_KINDS:
                asyncio.create_task(self._autowarn_dm_removed(cta_id, kind, int(uid), title))

    async def _send_dm(self, user_id: int, text: str) -> bool:
        try:
            user = self.bot.get_user(user_id) or await self.bot.fetch_user(user_id)
            await user.send(text, allowed_mentions=NO_MENTIONS)
            return True
        except discord.HTTPException:           # MD cerrados o usuario inexistente: el warning queda igual
            return False

    async def _autowarn_dm_later(self, key, title: str, detail: str):
        cta_id, kind, uid = key
        try:
            await asyncio.sleep(self.AUTOWARN_DM_DELAY)
            if uid not in ((await self.run(aw.current, cta_id)).get(kind) or []):
                return                           # se quitó antes de avisar
            if not await self.run(aw.mark_dm, cta_id, kind, uid):
                return                           # ya se le avisó
            text = (f"⚠️ Recibiste un **warning automático** en **{discord.utils.escape_markdown(title)}**: "
                    f"{aw.reason(kind, title).rsplit(': ', 1)[-1]}{detail}.\n"
                    "Si creés que es un error, hablá con el Staff.")
            if not await self._send_dm(uid, text):
                await self.run(aw.unmark_dm, cta_id, kind, uid)
        except Exception as exc:
            print(f"CTA #{cta_id}: no pude avisar por MD el warning de {uid}: {exc!r}")
        finally:
            self.__dict__.get("_autowarn_dm_pending", set()).discard(key)

    async def _autowarn_dm_removed(self, cta_id: int, kind: str, uid: int, title: str):
        try:
            if await self.run(aw.unmark_dm, cta_id, kind, uid):
                await self._send_dm(uid, f"✅ Se te quitó el warning automático de **{discord.utils.escape_markdown(title)}** "
                                         f"({aw.reason(kind, title).rsplit(': ', 1)[-1]}).")
        except Exception as exc:
            print(f"CTA #{cta_id}: no pude avisar por MD que se quitó el warning de {uid}: {exc!r}")

    async def refresh_stats_panel(self, cta_id: int):
        """Actualiza el check «Killboard» del panel de stats de la CTA."""
        conn = connect(self.db_path)
        try:
            run = conn.execute("SELECT stats_channel_id, stats_message_id FROM cta_runs WHERE id=?", (cta_id,)).fetchone()
        finally:
            conn.close()
        try:
            skips = await self.recompute_skips(cta_id)          # siempre, aunque la CTA no tenga panel
        except Exception:
            traceback.print_exc()                               # si falla, el panel igual se actualiza
            skips = []
        await self.refresh_auto_warnings(cta_id)                # único mensaje del hilo: warnings por caso (solo si la CTA ya terminó)
        if not run or not run["stats_message_id"]:
            return
        n = len(await self.run(kb.battles_of_cta, cta_id))
        answer = await self.run(_kb_answer, cta_id)
        value = (f"✅ Cargado ({n} batalla{'s' if n != 1 else ''})" if n else
                 "🚫 No hubo" if answer == 0 else "⏳ Sin cargar" if answer == 1 else "🔒 Al cerrar la CTA")
        online = await self.run(kb.online_of_cta, cta_id)
        online_value = f"✅ {len(online)} conectados" if online else "⏳ Sin cargar"
        if online and n:
            skips_value = f"**{len(skips)}**"
        else:
            skips_value = "—"
        try:
            ch = self.bot.get_channel(run["stats_channel_id"]) or await self.bot.fetch_channel(run["stats_channel_id"])
            msg = await ch.fetch_message(run["stats_message_id"])
            emb = msg.embeds[0]
            for i, f in enumerate(emb.fields):
                if f.name.startswith("🗡️"):
                    emb.set_field_at(i, name=f.name, value=value, inline=f.inline)
                elif f.name.startswith("📋"):
                    emb.set_field_at(i, name=f.name, value=online_value, inline=f.inline)
                elif f.name.startswith("🚫"):
                    emb.set_field_at(i, name=f.name, value=skips_value, inline=f.inline)
            await msg.edit(embed=emb, view=StatsPanelView(self, kb_enabled=answer == 1), allowed_mentions=NO_MENTIONS)
        except Exception as exc:
            print(f"CTA #{cta_id}: no pude actualizar el panel de stats: {exc!r}")

    # ---------- /killboard borrar ----------
    @killboard.command(name="borrar", description="(Staff/Council) Borrar un killboard cargado para que deje de contar")
    @app_commands.describe(batalla="ID o link de la batalla")
    async def borrar(self, interaction: discord.Interaction, batalla: str):
        if not is_staff_or_council(interaction.user):
            return await _say(interaction, "🔒 Solo el Staff y el Council pueden borrar killboards.")
        ids = parse_ids(batalla)
        if len(ids) != 1:
            return await _say(interaction, "❌ Indicá una sola batalla.")
        row = await self.run(self._battle_row, ids[0])
        if row is None:
            return await _say(interaction, "❌ Esa batalla no está cargada.")
        where = f"de la CTA #{row['cta_id']}" if row["cta_id"] else "suelto"
        await interaction.response.send_message(f"¿Borrar el killboard `{ids[0]}` ({where})? Dejan de contar sus kills, muertes y asistencias. Queda registrado quién lo borró.",
                                                view=ConfirmDeleteView(self, ids[0], interaction.user.id), ephemeral=True)

    # ---------- /killboard probar ----------
    @killboard.command(name="probar", description="(Staff/Council) Muestra qué datos trae AlbionBB para una batalla, sin guardar nada")
    @app_commands.describe(batalla="ID o link de la batalla")
    async def probar(self, interaction: discord.Interaction, batalla: str):
        if not is_staff_or_council(interaction.user):
            return await _say(interaction, "🔒 Solo el Staff y el Council.")
        ids = parse_ids(batalla)
        if len(ids) != 1:
            return await _say(interaction, "❌ Indicá una sola batalla.")
        await interaction.response.defer(ephemeral=True)
        try:
            events = await self.fetch_events(ids[0])
        except Exception as exc:
            return await _say(interaction, f"❌ Ni la API de Albion ni AlbionBB respondieron: {exc}")
        if not isinstance(events, list):
            return await _say(interaction, "❌ La respuesta no es una lista de eventos. Formato inesperado.")
        p = kb.parse_events(events, KB_GUILDS)
        with_ts = sum(1 for e in events if isinstance(e, dict) and e.get("TimeStamp"))
        with_dmg = sum(1 for e in events if isinstance(e, dict) and any(isinstance(x, dict) and x.get("DamageDone") for x in e.get("Participants") or []))
        with_fame = sum(1 for e in events if isinstance(e, dict) and e.get("TotalVictimKillFame"))
        with_ip = sum(1 for e in events if isinstance(e, dict) and isinstance(e.get("Victim"), dict) and e["Victim"].get("AverageItemPower"))
        firsts = sorted((v for v in p["players"].values() if v.get("death_rank")), key=lambda v: v["death_rank"])[:5]
        txt = (f"🔎 Batalla `{ids[0]}`\n• Eventos recibidos: **{len(events)}**\n• Con hora de muerte (TimeStamp): **{with_ts}**\n"
               f"• Víctimas con IP: **{with_ip}**\n• Con daño de participantes: **{with_dmg}** · con fame: **{with_fame}**\n• Jugadores de {GUILD_LABEL}: **{len(p['players'])}** · muertes propias: **{p['smogg_deaths']}**\n"
               f"• Alianza: **{p['ally_kills']}** kills · **{p['ally_deaths']}** muertes → {'ganada ✅' if kb.won(p['ally_kills'], p['ally_deaths']) else 'perdida ❌'}\n"
               f"• Primeras muertes propias: " + (", ".join(f"{v['name']} ({(v['death_time'] or 'sin hora')[11:19]})" for v in firsts) or "—") +
               "\n\nSi los eventos son muchos menos que las muertes reales de la batalla, AlbionBB está recortando la lista: avisame antes de confiar en estos números.")
        await _say(interaction, txt)

    # ---------- /killboard resultados ----------
    @killboard.command(name="resultados", description="(Staff/Council) Calcula ganada/perdida de los killboards cargados antes (los vuelve a pedir)")
    async def resultados(self, interaction: discord.Interaction):
        if not is_staff_or_council(interaction.user):
            return await _say(interaction, "🔒 Solo el Staff y el Council.")
        await interaction.response.defer(ephemeral=True)
        pending = await self.run(kb.battles_without_result)
        batch, done, failed = pending[:RESULTS_BATCH], 0, []
        for bid in batch:                                   # de a uno y con pausa, para no saturar AlbionBB
            try:
                events = await self.fetch_events(bid)
                if not isinstance(events, list) or not events:
                    raise RuntimeError("sin eventos")
                k, d = kb.ally_totals(events, {kb.norm(g) for g in KB_GUILDS})
                await self.run(kb.set_ally_totals, bid, k, d)
                done += 1
            except Exception as exc:
                failed.append(f"`{bid}` ({exc})")
            await asyncio.sleep(1.5)
        left = len(pending) - len(batch)
        txt = f"✅ Calculé {done} de {len(batch)} killboards." + (f" Quedan {left}: volvé a usar el comando." if left else "")
        if failed:
            txt += "\n❌ No pude: " + ", ".join(failed[:10]) + (" …" if len(failed) > 10 else "")
        await _say(interaction, txt)

    # ---------- tops ----------
    async def top_embed(self, key: str) -> discord.Embed:
        title, _field, _desc, unit = kb.TOP_KEYS[key]
        rows = await self.run(kb.top, key, 10)
        medals = {1: "🥇", 2: "🥈", 3: "🥉"}
        lines = []
        num = lambda x: f"{x:,.0f}".replace(",", ".")
        for i, (name, value, d) in enumerate(rows, start=1):
            if key == "deaths":       # ordenado por ratio; el total y los killboards quedan de referencia
                ratio = f"{value:.2f}".replace(".", ",")
                text = f"**{ratio}** por killboard ({num(d['deaths'])} muertes en {d['attendance']} killboards)"
            else:
                v = f"{value:.2f}" if key == "kda" else num(value)
                text = f"{v} {unit}"
                if key == "first5":
                    text += f" ({d['first5_pct']:.0f}% de sus peleas)"
                elif key in PER_FIGHT_KEYS and d.get("attendance"):
                    text += f" · {value / d['attendance']:.1f} por killboard".replace(".", ",")
            lines.append(f"{medals.get(i, f'`{i:>2}.`')} **{discord.utils.escape_markdown(name)}** — {text}")
        empty = ("Todavía nadie tiene " + str(kb.DEATHS_MIN_FIGHTS) + " killboards cargados." if key == "deaths"
                 else "Todavía no hay killboards cargados.")
        emb = discord.Embed(title=f"{title} · {GUILD_NAME}", description="\n".join(lines) or empty, color=discord.Color.gold())
        footer = "Solo cuentan los killboards cargados por el staff"
        if key == "deaths":
            footer = f"Muertes por killboard · mínimo {kb.DEATHS_MIN_FIGHTS} killboards · " + footer.lower()
        emb.set_footer(text=footer)
        return emb

    def _cooldown(self, user_id: int, bucket: Optional[str] = None, seconds: float = USER_COOLDOWN) -> bool:
        key = user_id if bucket is None else (bucket, user_id)
        now = time.time()
        if now - self._last_use.get(key, 0.0) < seconds:
            return True
        self._last_use[key] = now
        return False

    async def _allowed(self, interaction, command: str) -> bool:
        """Permisos por defecto (Miembro/Invitado, cualquier canal) editables con /eco perms-canal y /eco perms-comando."""
        eco_cog = self.bot.get_cog("EconomyCog")
        if eco_cog is not None:
            return await eco_cog.slash_authorize(interaction, command)
        if not is_member(interaction.user):
            await _say(interaction, "❌ Este comando es solo para miembros de la guild.")
            return False
        return True

    async def send_ranking(self, interaction: discord.Interaction, key: str):
        """Lo usa `/top tipo` para los rankings que salen de los killboards cargados."""
        if not await self._allowed(interaction, "top"):
            return
        if self._cooldown(interaction.user.id):
            return await _say(interaction, "⏳ Esperá unos segundos antes de volver a usarlo.")
        await interaction.response.send_message(embed=await self.top_embed(key), allowed_mentions=NO_MENTIONS)

    async def send_weapon_top(self, interaction: discord.Interaction, arma: Optional[str]):
        """Lo usa `/top tipo:arma`: los que más jugaron un arma en los killboards cargados."""
        if not arma or not arma.strip():
            return await _say(interaction, "❌ Para el top de arma completá también la opción `arma` (elegila de la lista).")
        if not await self._allowed(interaction, "top"):
            return
        if self._cooldown(interaction.user.id):
            return await _say(interaction, "⏳ Esperá unos segundos antes de volver a usarlo.")
        labels = await self.run(self._weapon_labels, interaction.guild_id or 0)
        t = arma.strip().casefold()
        weapon = next((w for w, (en, es, _n) in labels.items() if t in (w.casefold(), en.casefold(), es.casefold())), None)
        if weapon is None:
            return await _say(interaction, f"❌ No encontré **{discord.utils.escape_markdown(arma)}** en los killboards cargados. Elegila de la lista.")
        en, es, _n = labels[weapon]
        rows = await self.run(kb.weapon_top, weapon, 10)
        medals = {1: "🥇", 2: "🥈", 3: "🥉"}
        lines = [f"{medals.get(i, f'`{i:>2}.`')} **{discord.utils.escape_markdown(name)}** — {battles} killboard{'s' if battles != 1 else ''}"
                 for i, (name, battles, _uses) in enumerate(rows, start=1)]
        title = f"⚔️ Top {en}" + (f" ({es})" if es != en else "")
        emb = discord.Embed(title=f"{title} · {GUILD_NAME}", description="\n".join(lines) or "Nadie la usó todavía.", color=discord.Color.gold())
        emb.set_footer(text="Killboards cargados por el staff en los que aparece con esa arma en mano principal")
        await interaction.response.send_message(embed=emb, allowed_mentions=NO_MENTIONS)

    async def _main_data(self, discord_id: int) -> Optional[dict]:
        """{name, n, total}: rol main guardado y en cuántas de sus CTA cerradas lo jugó. None si no tiene."""
        try:
            import mainrole_db as mdb
            share = await self.run(mdb.main_share, discord_id)
        except Exception:
            traceback.print_exc()
            return None
        if share is None:
            return None
        rid, n_main, total = share
        return {"name": mdb.role_name(rid), "n": n_main, "total": total}

    @staticmethod
    def _main_text(main: Optional[dict]) -> str:
        if main is None:
            return "Sin cargar · lo elige el reclutador al aceptar o el staff con `/mainrole set`"
        if not main["total"]:
            return f"**{main['name']}** · todavía sin CTA cerradas"
        return f"**{main['name']}** · lo jugó en **{100.0 * main['n'] / main['total']:.0f}%** de sus CTA ({main['n']} de {main['total']})"

    async def _roles_top(self, guild, discord_id: int, names) -> list:
        """Top 3 de roles jugados [(nombre, %, CTA)]: cuenta todas las CTA cerradas en las que la persona estuvo anotada (haya killboard o no)."""
        counts = await self.run(kb.role_counts, discord_id, names)
        total = sum(counts.values())
        if not total:
            return []

        def label(key) -> str:
            if isinstance(key, int):
                role = guild.get_role(key) if guild is not None else None
                return cu.PLAYED_ROLES.get(key) or (role.name if role is not None else f"Rol {key}")
            return str(key)
        top3 = sorted(counts.items(), key=lambda kv: (-kv[1], str(kv[0])))[:3]
        return [(label(key), 100.0 * n / total, n) for key, n in top3]

    @staticmethod
    def _roles_text(top: list) -> Optional[str]:
        if not top:
            return None
        medals = ["🥇", "🥈", "🥉"]
        lines = []
        for i, (name, pct, _n) in enumerate(top):
            bar = "█" * round(pct / 10) + "░" * (10 - round(pct / 10))
            lines.append(f"{medals[i]} **{name}** · {pct:.0f}%\n`{bar}`")
        return "\n".join(lines)

    # ---------- /stats jugador · /stats casino ----------
    stats_g = app_commands.Group(name="stats", description="Estadísticas: de jugador (CTA y killboards) o del casino", guild_only=True)

    @staticmethod
    async def _stats_blocked(interaction) -> bool:
        """/stats no se usa en STATS_BLOCKED_CHANNEL_ID: se avisa (solo a esa persona) qué canal usar."""
        if getattr(interaction, "channel_id", None) == STATS_BLOCKED_CHANNEL_ID:
            await _say(interaction, f"📊 /stats no se puede usar en este canal. Usalo en <#{STATS_CHANNEL_HINT_ID}>.")
            return True
        return False

    @stats_g.command(name="casino", description="Stats del casino: winrate, total apostado, nivel de ludópata, ganado/perdido (por defecto, vos)")
    @app_commands.describe(usuario="Persona a consultar")
    async def stats_casino(self, interaction: discord.Interaction, usuario: Optional[discord.Member] = None):
        if await self._stats_blocked(interaction):
            return
        games = self.bot.get_cog("GamesCog")
        if games is None:
            return await _say(interaction, "❌ El módulo de juegos no está cargado.")
        await games.winrate_slash(interaction, usuario)

    def _weapon_labels(self, db_path: str, guild_id: int) -> Dict[str, tuple]:
        """{arma: (nombre en inglés, nombre en español, killboards)} de las armas que aparecen en killboards cargados."""
        import armas_roles as ar
        used = kb.weapons_used(db_path)
        rules = {r["weapon_id"]: r for r in ar.list_rules(db_path, guild_id)}
        return {w: ((rules[w]["name_en"], rules[w]["name_es"]) if w in rules else (w, w)) + (n,) for w, n in used.items()}

    async def arma_autocomplete(self, interaction: discord.Interaction, current: str) -> List[app_commands.Choice[str]]:
        try:
            labels = await self.run(self._weapon_labels, interaction.guild_id or 0)
        except Exception:
            traceback.print_exc()
            return []
        t = (current or "").strip().casefold()
        hits = [(w, en, es, n) for w, (en, es, n) in labels.items()
                if not t or t in w.casefold() or t in en.casefold() or t in es.casefold()]
        hits.sort(key=lambda h: (-h[3], h[1].casefold()))
        return [app_commands.Choice(name=(f"{en} · {es}" if es != en else en)[:100], value=w) for w, en, es, _n in hits[:25]]

    @stats_g.command(name="jugador", description="Estadísticas de un jugador (si no indicás a nadie, las tuyas)")
    @app_commands.describe(usuario="Jugador (por defecto, vos)")
    async def stats(self, interaction: discord.Interaction, usuario: Optional[discord.Member] = None):
        if await self._stats_blocked(interaction):
            return
        if not await self._allowed(interaction, "stats"):
            return
        if self._cooldown(interaction.user.id, "stats", STATS_COOLDOWN):
            return await _say(interaction, "⏳ Esperá unos segundos antes de volver a usar /stats jugador.")
        target = usuario or interaction.user
        regs = await self.run(rdb.get_registrations, target.id)
        if not regs:
            return await _say(interaction, f"{target.mention} no tiene un personaje de Albion registrado.")
        # Juntar los datos puede pasar los 3 s que da Discord (la asistencia a CTA recorre todas las CTA):
        # se avisa "pensando…" ya, y la tarjeta (o el embed) llega por followup.
        await interaction.response.defer(thinking=True)
        names = [kb.norm(r.char_name) for r in regs]
        names += [kb.norm(n) for n in await self.run(rdb.old_names, target.id) if kb.norm(n) not in names]   # renombrados
        s = await self.run(kb.player_stats, names)
        emb = discord.Embed(title=f"📊 Stats · {', '.join(r.char_name for r in regs)}", color=discord.Color.gold())
        try:
            emb.set_thumbnail(url=target.display_avatar.url)
        except Exception:
            pass
        skips = await self.run(kb.skip_count, names)
        roles_top = await self._roles_top(interaction.guild, target.id, names)
        roles_field = self._roles_text(roles_top)
        main_data = await self._main_data(target.id)
        main_field = self._main_text(main_data)
        looted = await self.run(sdb.looted_total, target.id)
        looted_n = await self.run(sdb.looted_ctas, target.id)
        looted_value = f"**{looted:,}**".replace(",", ".") + f" en **{looted_n}** CTA"
        loot_avg, drop_avg, loot_ctas = await self.run(ca.loot_averages, names)   # auditoría del chest (/chest auditar)
        loot_value = (f"Looteado: **{loot_avg:.1f}** · Dropeado: **{drop_avg:.1f}** · en **{loot_ctas}** CTA".replace(".", ",")
                      if loot_ctas else None)
        orbs = await self.run(odb.user_stats, target.id)                 # /core y /vortex que le dieron tiradas
        foco_total, foco_n = await self.run(fdb.user_total, target.id)   # tickets de Foco Donor cerrados como exitosos
        orbs_value = "\n".join(f"**{odb.KIND_LABEL[k]}** · " + " · ".join(f"{odb.RARITY_LABEL[r]} ({orbs[k][r]})" for r in odb.RARITIES)
                                for k in odb.KINDS)
        if not s["attendance"]:
            emb.description = f"{target.mention}\n\nTodavía no aparece en ningún killboard cargado."
            if skips:
                emb.add_field(name="🚫 CTAs skipeadas", value=f"**{skips}**", inline=True)
            if looted:
                emb.add_field(name="💰 Total looteado", value=looted_value, inline=True)
            if roles_field:
                emb.add_field(name="🎭 Roles más jugados", value=roles_field, inline=False)
            if main_field:
                emb.add_field(name="⚔ Rol main", value=main_field, inline=False)
        else:
            emb.description = target.mention
            emb.add_field(name="⚔️ Kills", value=f"**{s['kills']:,}**".replace(",", "."), inline=True)
            emb.add_field(name="💀 Muertes", value=f"**{s['deaths']:,}**".replace(",", "."), inline=True)
            emb.add_field(name="🛡️ Asistencia", value=f"**{s['attendance']:,}**".replace(",", ".") + " peleas", inline=True)
            emb.add_field(name="🎯 KDA", value=f"**{s['kda']:.2f}**", inline=True)
            emb.add_field(name="💥 Muertes en el primer engage", value=f"**{s['first5_pct']:.0f}%** · {s['first5']} de {s['attendance']} peleas", inline=False)
            try:                                  # pelea ganada = la alianza terminó con más kills que muertes (/killboard resultados)
                import statsweb
                wr_text = statsweb.winrate_text(await self.run(statsweb.player_winrate, target.id, names))
            except Exception:
                traceback.print_exc()
                wr_text = None
            if wr_text:
                emb.add_field(name="🏆 Winrate", value=wr_text, inline=False)
            emb.add_field(name="🚫 CTAs skipeadas", value=f"**{skips}**", inline=True)
            if looted:
                emb.add_field(name="💰 Total looteado", value=looted_value, inline=True)
            if roles_field:
                emb.add_field(name="🎭 Roles más jugados", value=roles_field, inline=False)
            if main_field:
                emb.add_field(name="⚔ Rol main", value=main_field, inline=False)
            if s["avg_ip"]:
                emb.add_field(name="📈 IP promedio", value=f"**{s['avg_ip']:.0f}**", inline=True)
                emb.add_field(name="⬆️ IP máxima", value=f"**{s['max_ip']:.0f}**", inline=True)
                emb.add_field(name="⬇️ IP mínima", value=f"**{s['min_ip']:.0f}**", inline=True)
        if loot_value:
            emb.add_field(name="📦 Loot por CTA (promedio)", value=loot_value, inline=False)
        emb.add_field(name="🔮 Cores y vortex", value=orbs_value, inline=False)
        if foco_n:
            emb.add_field(name="🔆 Foco donado", value=f"**{fdb.fmt_short(foco_total)}** en **{foco_n}** donación(es)",
                          inline=False)
        cta = None
        try:                                          # regla: guildcheck_db.ATTEND_RULE
            import guildcheck_db as gdb
            chars = await self.run(gdb.chars_by_user)
            ws, we = gdb.week_bounds(0)
            gid, uid = interaction.guild.id, target.id
            n_w, week = await asyncio.to_thread(lambda: gdb.cta_attendance(self.db_path, gid, ws, we, chars, user_id=uid))
            n_t, tot = await asyncio.to_thread(lambda: gdb.cta_attendance(self.db_path, gid, None, None, chars, user_id=uid))
            cta = (tot.get(target.id, 0), week.get(target.id, 0), gdb.CTA_WEEKLY_MIN)   # semana: sobre el mínimo semanal
            emb.add_field(name="🗓️ Asistencias a CTA",
                          value=f"Total: **{tot.get(target.id, 0)}** · Esta semana: **{week.get(target.id, 0)}/{gdb.CTA_WEEKLY_MIN}**", inline=False)
        except Exception:
            traceback.print_exc()
        coach_avg, coach_n = None, 0
        try:                                          # promedio de las notas de coaching (1 a 10) de sus VODs
            import coaching_db as cdb
            coach_avg, coach_n = await self.run(cdb.player_avg, target.id)
            if coach_n:
                emb.add_field(name="⭐ Nota de coaching", value=f"**{coach_avg:.1f}/10** en **{coach_n}** VOD(s)", inline=False)
        except Exception:
            traceback.print_exc()
        guilds = [statscard.MAIN_GUILD] + list(statscard.SISTER_GUILDS) if statscard is not None else [rdb.MAIN_GUILD]
        tenure = await self.run(rdb.guild_seconds, target.id)                          # antigüedad: total en cada guild
        season = await self.run(rdb.guild_seconds, target.id, rdb.season_start())     # días en la season actual, por guild
        for g in tenure:
            if g not in guilds:
                guilds.append(g)

        def _per_guild(secs: dict) -> str:
            return " · ".join(f"{g}: **{rdb.fmt_span(secs.get(g, 0))}**" for g in guilds)
        emb.add_field(name=f"📅 Season {rdb.SEASON_NUMBER}", value=_per_guild(season), inline=False)
        emb.add_field(name="🏰 Antigüedad", value=_per_guild(tenure).replace("**", ""), inline=False)
        alters = []
        try:
            import alters_db
            alters = [a["alter_name"] for a in await self.run(alters_db.alters_of, target.id)]
        except Exception:
            traceback.print_exc()
        if alters:
            emb.add_field(name="👥 Alters", value=discord.utils.escape_markdown(", ".join(alters)), inline=False)
        emb.set_footer(text=f"Smogg · datos de los killboards cargados por el staff")
        data = {"title": ", ".join(r.char_name for r in regs), "display": getattr(target, "display_name", ""),
                "rank": guild_rank(target), "guild": statscard.member_guild(target) if statscard is not None else None,
                "has_kb": bool(s["attendance"]), "kills": s["kills"], "deaths": s["deaths"], "attendance": s["attendance"],
                "kda": s["kda"], "first5": s["first5"], "first5_pct": s["first5_pct"],
                "avg_ip": s["avg_ip"], "max_ip": s["max_ip"], "min_ip": s["min_ip"],
                "skips": skips, "looted": looted, "looted_ctas": looted_n, "roles": roles_top, "main": main_data,
                "loot_avg": round(loot_avg, 1), "drop_avg": round(drop_avg, 1), "loot_ctas": loot_ctas,
                "orbs": {k: [orbs[k][r] for r in odb.RARITIES] for k in odb.KINDS},
                "foco_total": foco_total, "foco_n": foco_n, "foco_short": fdb.fmt_short(foco_total),
                "cta_total": cta[0] if cta else None, "cta_week": cta[1] if cta else 0, "cta_week_n": cta[2] if cta else 0,
                "coach_avg": round(coach_avg, 1) if coach_n else None, "coach_n": coach_n,
                "guild_time": [(g, tenure.get(g, 0) // 3600, season.get(g, 0) // 3600) for g in guilds],   # (guild, h total, h season)
                "season_n": rdb.SEASON_NUMBER, "alters": alters}
        await self._send_stats(interaction, target, data, emb)

    async def _send_stats(self, interaction: discord.Interaction, target, data: dict, fallback: discord.Embed):
        """Manda la tarjeta PNG (caché / dibujo en hilo, ver statscard.py). Si no se puede dibujar, manda el embed de texto de siempre."""
        async def send(**kw):
            if interaction.response.is_done():
                return await interaction.followup.send(allowed_mentions=NO_MENTIONS, **kw)
            return await interaction.response.send_message(allowed_mentions=NO_MENTIONS, **kw)

        if statscard is None:
            return await send(embed=fallback)
        try:
            asset = target.display_avatar.replace(size=statscard.AVATAR_SIZE, format="png")
            avatar_url, loader = str(asset.url), asset.read
        except Exception:
            avatar_url, loader = "", None
        try:
            png = statscard.cached(data, avatar_url)
            if png is None:
                if not interaction.response.is_done():
                    await interaction.response.defer(thinking=True)      # dibujar puede esperar turno: no vence la interacción
                png = await statscard.render_async(data, avatar_url, loader)
            # adjunto suelto (sin embed): Discord lo muestra bastante más grande que la imagen de un embed
            await send(content=target.mention, file=discord.File(io.BytesIO(png), filename="stats.png"))
        except Exception:
            traceback.print_exc()
            await send(embed=fallback)


def _chunks(text: str, limit: int = 1800) -> List[str]:
    out, cur = [], ""
    for ln in text.split("\n"):
        if len(cur) + len(ln) + 1 > limit:
            out.append(cur)
            cur = ""
        cur += ln + "\n"
    if cur.strip():
        out.append(cur)
    return out


async def setup_killboards(bot, db_path: str, guild_id: int) -> KillboardCog:
    cog = KillboardCog(bot, db_path, guild_id)
    await bot.add_cog(cog, guilds=[discord.Object(id=guild_id)])
    return cog
