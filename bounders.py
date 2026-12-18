"""Servidor Bounders (World Boss): /wb, registro propio con aprobación de reclutadores, invitados y sync con el Discord de Smogg.

Los eventos de este servidor NO pasan por los listeners del resto del bot (ver MyBot.dispatch en bot.py): llegan acá por
`handle_guild_event`. Los slash, botones y formularios sí llegan directo (Discord los entrega por el árbol de comandos).
Las stats de World Boss solo se muestran en el server main (killboards.py / economy.py leen bounders_db).
"""
import asyncio
import json
import os
import re
import time
import traceback
from datetime import timedelta
from typing import Dict, List, Optional, Set, Tuple

import discord
from discord import app_commands
from discord.ext import commands, tasks

import bounders_db as bdb
import permisos


def _env_id(name: str, default: int) -> int:
    v = (os.getenv(name) or "").strip()
    return int(v) if v.isdigit() else default


# ---------- servidor Bounders ----------
BND_GUILD_ID = _env_id("BND_GUILD_ID", 1509699859635245097)
ROLE_SMOGG = _env_id("BND_SMOGG_ROLE_ID", 1582107871225708554)
ROLE_SMOGGED = _env_id("BND_SMOGGED_ROLE_ID", 1582110586114809896)
ROLE_GM = _env_id("BND_GM_ROLE_ID", 1582107794046193784)                 # smogg-gm: Council del main
ROLE_BASILISK = _env_id("BND_BASILISK_ROLE_ID", 1582110910540156968)
ROLE_MONASTERY = _env_id("BND_MONASTERY_ROLE_ID", 1575764658261069834)   # permisos (invitado normal)
ROLE_APPROVED = _env_id("BND_APPROVED_ROLE_ID", 1582107878402297986)
ROLE_MIEMBRO = _env_id("BND_MIEMBRO_ROLE_ID", 1509704233816031352)       # invitado premium
ROLE_OFFICER = _env_id("BND_OFFICER_ROLE_ID", 1574534547608182887)
ROLE_RECLUTADOR = _env_id("BND_RECLUTADOR_ROLE_ID", 1574535290305912902)
ROLE_WB_CALLER = _env_id("BND_WB_CALLER_ROLE_ID", 1512845515220320338)
ROLE_WB_MANAGER = _env_id("BND_WB_MANAGER_ROLE_ID", 1509700396816535703)  # puede anotar / desanotar gente en el /wb

SMOGG_PRIORITY_SECONDS = 120        # los primeros 2 min solo se anota (y escribe en el hilo) gente de Smogg...
SMOGG_PRIORITY_LABEL = "2 min"
WB_LOCK_KEY = "wb_thread_lock"     # permisos del canal guardados mientras el hilo es solo para Smogg
SMOGG_PRIORITY_COUNT = 2            # ...o hasta que se anoten 2 de Smogg
GRACE_HOURS = 24                    # aprobado a mano: 24 h sin chequeo de guild
RETRY_HOURS = (1, 2)                # reintentos ante "no coincide": a la 1 h y 2 h después (3 h en total), después reclutadores
API_DOWN_RETRY_MIN = 10             # API caída: se reintenta cada 10 min, nunca se escala
PING_EVERY_MIN = 15                 # tag a Reclutador como máximo cada 15 min
MENTIONS_PER_MSG = 80               # /registro pendientes: tags por mensaje (límite de 2000 caracteres)
AMERICAS = "https://gameinfo.albiononline.com"
NAME_RE = re.compile(r"[\w .'\-]{2,30}", re.UNICODE)

NO_MENTIONS = discord.AllowedMentions.none()
SHOT_WAIT_MIN = 30                  # minutos que espera la screenshot del loot al finalizar el /wb
PING_ALL = discord.AllowedMentions(everyone=True, users=True, roles=False)
GOLD = discord.Color.gold()

# Roles que la transición saca a los que no se registraron (además de los de cada guild habilitada).
TRANSITION_EXTRA_ROLES = (ROLE_APPROVED, ROLE_MIEMBRO, ROLE_SMOGG, ROLE_SMOGGED, ROLE_GM, ROLE_MONASTERY)
# A estos nunca se les sacan roles por la transición.
TRANSITION_EXEMPT_ROLES = (ROLE_OFFICER, ROLE_RECLUTADOR, ROLE_WB_CALLER)


# ============================================================
# Reglas (funciones puras, se testean sin Discord)
# ============================================================
def role_ids(member) -> Set[int]:
    return permisos.role_ids(member)


# miembro y Monastery son excluyentes: si el registro da uno, se saca el otro.
EXCLUSIVE_ROLES = (ROLE_MIEMBRO, ROLE_MONASTERY)


def exclusive_drop(granted: Set[int]) -> Set[int]:
    """Roles a sacar al registrarse según lo que da la guild (vacío si da los dos o ninguno)."""
    got = granted & set(EXCLUSIVE_ROLES)
    return set(EXCLUSIVE_ROLES) - got if len(got) == 1 else set()


def signup_block(roles: Set[int]) -> Optional[str]:
    """None si puede anotarse al /wb. Approved o miembro; si es Smogg/Smogged, Approved sí o sí."""
    if not roles & {ROLE_APPROVED, ROLE_MIEMBRO}:
        return f"🔒 Para anotarte necesitás el rol <@&{ROLE_APPROVED}> o <@&{ROLE_MIEMBRO}>."
    if roles & {ROLE_SMOGG, ROLE_SMOGGED} and ROLE_APPROVED not in roles:
        return f"🔒 La gente de Smogg / Smogged necesita el rol <@&{ROLE_APPROVED}> para anotarse."
    if ROLE_MONASTERY in roles and ROLE_APPROVED not in roles:
        return f"🔒 Con el rol <@&{ROLE_MONASTERY}> necesitás también <@&{ROLE_APPROVED}> para anotarte."
    return None


# ---------- /approved list: criterio del bot ----------
APPROVED_MIN_DAYS = 20              # antigüedad mínima en Smogg/Smogged (sin cortes)
APPROVED_WEEKS = 4                  # asistencia a CTA de las últimas 4 semanas

# /etiquetados: cuánto historial del canal se lee como máximo.
TAGS_DEFAULT_MSGS = 1000
TAGS_MAX_MSGS = 10000
# Grupos de /etiquetados, en el orden en que se muestran.
TAG_BUCKETS = (("ambos", "Miembro + Monastery"), ("solo_monastery", "Solo Monastery"),
               ("solo_miembro", "Solo Miembro"), ("ninguno", "Sin Miembro ni Monastery"),
               ("fuera", "Ya no están en el servidor"))


def count_tags(messages) -> Dict[int, int]:
    """Cuántos mensajes etiquetan a cada usuario (dos tags en el mismo mensaje cuentan una vez)."""
    out: Dict[int, int] = {}
    for m in messages:
        for uid in set(getattr(m, "raw_mentions", None) or []):
            out[uid] = out.get(uid, 0) + 1
    return out


def tag_bucket(roles: Optional[Set[int]]) -> str:
    """Grupo de /etiquetados según los roles (None = ya no está en el servidor)."""
    if roles is None:
        return "fuera"
    mi, mo = ROLE_MIEMBRO in roles, ROLE_MONASTERY in roles
    return "ambos" if mi and mo else "solo_monastery" if mo else "solo_miembro" if mi else "ninguno"


def classify_tags(counts: Dict[int, int], roles_of) -> Dict[str, List[int]]:
    """Reparte a los etiquetados en los grupos de TAG_BUCKETS. `roles_of(uid)` → set de roles, None si se fue,
    o False si es un bot (no cuenta). Cada lista va de más a menos etiquetado."""
    out: Dict[str, List[int]] = {k: [] for k, _ in TAG_BUCKETS}
    for uid in sorted(counts, key=lambda u: (-counts[u], u)):
        roles = roles_of(uid)
        if roles is False:
            continue
        out[tag_bucket(roles)].append(uid)
    return out


APPROVED_CTA_FACTOR = 1.5          # 50% más que el mínimo de /actividad (7 por semana → 10,5)


def approved_required(f) -> int:
    """CTA que pide el bot: 1,5 × el mínimo semanal por los días evaluados, sin pasar de las CTA que hubo."""
    import math
    import actividad_db as adb
    need = math.ceil(adb.CTA_WEEKLY_MIN * APPROVED_CTA_FACTOR * float(getattr(f, "dias", 0) or 0) / 7)
    return min(need, int(getattr(f, "cta_hechas", 0) or 0))


def approved_row(f, now) -> dict:
    """Datos de una persona para /approved list y si el bot la considera aprobada (20 días + 50% más que el mínimo de CTA)."""
    days = int((now - f.ingreso).total_seconds() // 86400) if getattr(f, "ingreso", None) else 0
    req = approved_required(f)
    pct = (f.cta_total * 100 // req) if req else 100
    return {"user_id": f.user_id, "char": f.char_name or "?", "guild": f.guild or "", "days": days,
            "cta": f.cta_total, "pedidas": req, "pct": pct,
            "ok": days >= APPROVED_MIN_DAYS and f.cta_total >= req}


def sort_approved(rows: List[dict]) -> List[dict]:
    """Primero los que el bot no aprueba, de menos a más (asistencia y después antigüedad)."""
    return sorted(rows, key=lambda r: (r["ok"], r["pct"], r["cta"], r["days"]))


def smogg_only_now(run: bdb.Run, signups: List[bdb.Signup], now=None) -> bool:
    """True mientras la party es solo para Smogg: primeros 2 min o hasta que se anoten 2 de Smogg."""
    if run.status != "signup" or run.smogg_open:
        return False
    now = now or bdb.now_dt()
    created = bdb.parse(run.created_at)
    if created is None or now >= created + timedelta(seconds=SMOGG_PRIORITY_SECONDS):
        return False
    return bdb.smogg_count(signups) < SMOGG_PRIORITY_COUNT


def can_bump(actor_roles: Set[int], actor_has_scout: bool, occupant_roles: Set[int], scouts_taken: int,
             occupant_has_scout: bool = False, already_bumped: bool = False, slot_key: str = "") -> bool:
    """smogg-gm pisa cualquier slot. Smogg pisa a quien no tenga scout en una posición que no sea la 1 (salvo smogg-gm
    u Officer). Con scout y mientras haya lugar de Scout (menos de 3 ocupados), se pisa a quien no tenga scout y no sea
    smogg-gm ni Officer, y una sola vez por /wb."""
    if ROLE_GM in actor_roles:
        return True
    if ROLE_SMOGG in actor_roles and slot_key.startswith("p:") and slot_key != "p:1" and not occupant_has_scout \
            and not (occupant_roles & {ROLE_GM, ROLE_OFFICER}):
        return True
    if actor_has_scout and scouts_taken < bdb.SCOUT_LIMIT and not occupant_has_scout and not already_bumped:
        return not (occupant_roles & {ROLE_GM, ROLE_OFFICER})
    return False


def scouts_full(signups, user_id: int) -> bool:
    """True si ya hay 3 anotados con scout sin contar a esta persona (solo los primeros 3 figuran con scout)."""
    return sum(1 for s in signups if s.has_scout and s.user_id != user_id) >= bdb.SCOUT_LIMIT


def bump_block(actor_has_scout: bool, occupant_roles: Set[int], scouts_taken: int, occupant_has_scout: bool,
               already_bumped: bool = False, actor_smogg: bool = False, slot_key: str = "") -> str:
    """Por qué no se puede pisar a quien ocupa el slot (para explicarlo en el hilo)."""
    if already_bumped and actor_has_scout and not occupant_has_scout:
        return "no podés pisarlo: con scout se pisa a una sola persona por World Boss y vos ya pisaste a alguien"
    if occupant_has_scout:
        return "tiene scout: solo un smogg-gm puede pisarlo"
    if occupant_roles & {ROLE_GM, ROLE_OFFICER}:
        return "es smogg-gm u Officer: no se lo puede pisar"
    if actor_smogg and slot_key == "p:1":
        return "está en la posición 1, que no se puede pisar"
    if not actor_has_scout:
        return "solo se pisa a alguien sin scout si vos tenés scout"
    return f"ya están ocupados los {bdb.SCOUT_LIMIT} lugares de Scout, así que no se puede pisar"


WB_LEAVE_WORDS = {"-", "salir", "cancelar", "baja"}


def parse_thread_cmd(text: Optional[str]) -> Optional[Tuple[str, Optional[str]]]:
    """Lo que se escribe en el hilo del /wb (igual que /cta).
    `5` / `#5` → ("join", "p:5") · `scout` → ("join", "scout") · `bg` → ("join", "bg") · `-5` → ("leave", "p:5")
    · `-scout` → ("leave", "scout") · `-` / `salir` → ("leave", None) · otro texto → None."""
    t = (text or "").strip().lower()
    if not t:
        return None
    m = re.fullmatch(r"#?\s*(\d{1,3})", t)
    if m:
        return "join", f"p:{int(m.group(1))}"
    if t == "scout":
        return "join", "scout"
    if re.fullmatch(r"[-−–]\s*scout", t):
        return "leave", "scout"
    if t in ("bg", "bodyguard"):
        return "join", "bg"
    m = re.fullmatch(r"[-−–]\s*#?\s*(\d{1,3})", t)
    if m:
        return "leave", f"p:{int(m.group(1))}"
    if t in WB_LEAVE_WORDS:
        return "leave", None
    return None


def slot_label(run: bdb.Run, key: str) -> str:
    kind, _, n = key.partition(":")
    if kind == "p":
        pos = next((p for p in run.positions if str(p.get("no")) == n), None)
        name = pos["name"] if pos else "?"
        if run.basilisk_pos and str(run.basilisk_pos) == n:
            name += " / Basilisk"
        return f"{n}. {name}"
    if kind == "scout":
        return f"Scout {n}"
    if kind == "bg":
        return f"BodyGuard {n}"
    return key


def parse_cambio(content: str) -> Optional[Tuple[bool, Optional[int]]]:
    """'!cambio' → (True, None); '!cambio 4' → (True, 4); otra cosa → None."""
    m = re.fullmatch(r"\s*!cambio(?:\s+(\d{1,3}))?\s*", content or "", re.I)
    if not m:
        return None
    return True, (int(m.group(1)) if m.group(1) else None)


def chunk_mentions(user_ids: List[int], per: int = MENTIONS_PER_MSG) -> List[List[int]]:
    return [user_ids[i:i + per] for i in range(0, len(user_ids), per)] or [[]]


async def _say(interaction: discord.Interaction, text: str, **kw):
    try:
        if interaction.response.is_done():
            return await interaction.followup.send(text, ephemeral=True, allowed_mentions=NO_MENTIONS, **kw)
        return await interaction.response.send_message(text, ephemeral=True, allowed_mentions=NO_MENTIONS, **kw)
    except Exception:
        traceback.print_exc()


def _esc(s: str) -> str:
    return discord.utils.escape_markdown(s or "")


# ============================================================
# Vistas del /wb
# ============================================================
class WBPanelView(discord.ui.View):
    """Botones fijos del panel (persisten entre reinicios: la run se busca por el id del mensaje)."""

    def __init__(self, cog: "BoundersCog", compo_url: Optional[str] = None):
        super().__init__(timeout=None)
        self.cog = cog
        if compo_url and compo_url.startswith(("http://", "https://")):
            self.add_item(discord.ui.Button(label="Ver compo", style=discord.ButtonStyle.link, url=compo_url, emoji="📋"))

    @discord.ui.button(label="Ver mi build", style=discord.ButtonStyle.secondary, custom_id="wb:build", emoji="🧩")
    async def build(self, interaction: discord.Interaction, button):
        await self.cog.on_build(interaction)

    @discord.ui.button(label="Tengo / no tengo scout", style=discord.ButtonStyle.secondary, custom_id="wb:scout", emoji="🔭")
    async def scout(self, interaction: discord.Interaction, button):
        await self.cog.on_scout_toggle(interaction)

    @discord.ui.button(label="Empezar", style=discord.ButtonStyle.primary, custom_id="wb:start", emoji="▶️")
    async def start(self, interaction: discord.Interaction, button):
        await self.cog.on_start(interaction)

    @discord.ui.button(label="Abrir a todos", style=discord.ButtonStyle.secondary, custom_id="wb:open", emoji="🔓")
    async def open_all(self, interaction: discord.Interaction, button):
        await self.cog.on_open_smogg(interaction)

    @discord.ui.button(label="Finalizar", style=discord.ButtonStyle.danger, custom_id="wb:end", emoji="🏁")
    async def end(self, interaction: discord.Interaction, button):
        await self.cog.on_end(interaction)

    @discord.ui.button(label="Cancelar", style=discord.ButtonStyle.secondary, custom_id="wb:cancel", emoji="✖️")
    async def cancel(self, interaction: discord.Interaction, button):
        await self.cog.on_cancel(interaction)


class SignupFlow(discord.ui.View):
    """Pasos privados para anotarse: ¿scout? → slot → (Basilisk u opción) → listo."""

    def __init__(self, cog: "BoundersCog", run_id: int, user_id: int, target_id: Optional[int] = None):
        super().__init__(timeout=180)
        self.cog, self.run_id, self.user_id = cog, run_id, user_id
        self.target_id = target_id or user_id                # /wb-anotar: el caller anota a otra persona
        self.has_scout = False
        self.slot_key: Optional[str] = None
        self.replace_user: Optional[int] = None

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id

    def ask_scout(self):
        self.clear_items()
        yes = discord.ui.Button(label="Sí, tengo scout", style=discord.ButtonStyle.success)
        no = discord.ui.Button(label="No tengo scout", style=discord.ButtonStyle.secondary)

        async def pick(interaction, value):
            self.has_scout = value
            await self.ask_slot(interaction)

        yes.callback = lambda i: pick(i, True)
        no.callback = lambda i: pick(i, False)
        self.add_item(yes)
        self.add_item(no)

    async def ask_slot(self, interaction: discord.Interaction):
        opts = await self.cog.slot_options(self.run_id, interaction.user, self.target_id, self.has_scout)
        if isinstance(opts, str):
            return await interaction.response.edit_message(content=opts, view=None)
        self.clear_items()
        sel = discord.ui.Select(placeholder="Elegí tu lugar", options=[discord.SelectOption(label=l[:100], value=v, description=(d or None) and d[:100])
                                                                     for l, v, d in opts[:25]])

        async def chosen(i: discord.Interaction):
            value = sel.values[0]
            key, _, rep = value.partition("|")
            self.slot_key, self.replace_user = key, (int(rep) if rep else None)
            await self.ask_option(i)

        sel.callback = chosen
        self.add_item(sel)
        await interaction.response.edit_message(content="¿Dónde te anotás?", view=self)

    async def ask_option(self, interaction: discord.Interaction):
        choices = await self.cog.option_choices(self.run_id, self.slot_key, self.target_id)
        if isinstance(choices, str):
            return await interaction.response.edit_message(content=choices, view=None)
        if not choices:
            return await self.finish(interaction, None)
        self.clear_items()
        sel = discord.ui.Select(placeholder="¿Qué vas a jugar?", options=[discord.SelectOption(label=l[:100], value=v[:100]) for l, v in choices[:25]])

        async def chosen(i: discord.Interaction):
            await self.finish(i, sel.values[0])

        sel.callback = chosen
        self.add_item(sel)
        await interaction.response.edit_message(content="Elegí qué vas a jugar en ese slot:", view=self)

    async def finish(self, interaction: discord.Interaction, option: Optional[str]):
        self.stop()
        text = await self.cog.commit_signup(self.run_id, interaction.user, self.target_id, self.slot_key, option, self.has_scout, self.replace_user)
        await interaction.response.edit_message(content=text, view=None)


class ThreadAskView(discord.ui.View):
    """Pregunta en el hilo del /wb (¿tenés scout? / ¿qué jugás?): solo la persona preguntada puede contestar."""

    def __init__(self, user_id: int, on_pick, choices: Optional[List[Tuple[str, str]]] = None):
        super().__init__(timeout=300)
        self.user_id, self.on_pick = user_id, on_pick
        if choices is None:
            yes = discord.ui.Button(label="Sí, tengo scout", style=discord.ButtonStyle.success, emoji="🔭")
            no = discord.ui.Button(label="No tengo scout", style=discord.ButtonStyle.secondary)
            yes.callback = lambda i: self._pick(i, True)
            no.callback = lambda i: self._pick(i, False)
            self.add_item(yes)
            self.add_item(no)
        else:
            sel = discord.ui.Select(placeholder="¿Qué vas a jugar?", options=[discord.SelectOption(label=l[:100], value=v[:100]) for l, v in choices[:25]])
            sel.callback = lambda i: self._pick(i, sel.values[0])
            self.add_item(sel)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await _say(interaction, "❌ Esta pregunta es para otra persona.")
            return False
        return True

    async def _pick(self, interaction: discord.Interaction, value):
        self.stop()
        await self.on_pick(interaction, value)


class BasiliskSetupView(discord.ui.View):
    """/wb: ¿Basilisk? Sí/No y, si es Sí, en qué slot."""

    def __init__(self, cog: "BoundersCog", user_id: int, comp_name: str, positions: List[dict], comp_id: Optional[int] = None):
        super().__init__(timeout=180)
        self.cog, self.user_id, self.comp_name, self.positions, self.comp_id = cog, user_id, comp_name, positions, comp_id
        yes = discord.ui.Button(label="Basilisk: Sí", style=discord.ButtonStyle.success)
        no = discord.ui.Button(label="Basilisk: No", style=discord.ButtonStyle.secondary)
        yes.callback, no.callback = self._yes, self._no
        self.add_item(yes)
        self.add_item(no)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id

    async def _no(self, interaction: discord.Interaction):
        self.stop()
        await interaction.response.edit_message(content=await self.cog.publish_run(interaction, self.comp_name, self.positions, None, self.comp_id), view=None)

    async def _yes(self, interaction: discord.Interaction):
        self.clear_items()
        sel = discord.ui.Select(placeholder="Slot de la compo que puede ir Basilisk",
                                options=[discord.SelectOption(label=f"{p['no']}. {p['name']}"[:100], value=str(p["no"])) for p in self.positions[:25]])

        async def chosen(i: discord.Interaction):
            self.stop()
            await i.response.edit_message(content=await self.cog.publish_run(i, self.comp_name, self.positions, int(sel.values[0]), self.comp_id), view=None)

        sel.callback = chosen
        self.add_item(sel)
        await interaction.response.edit_message(content="¿En qué slot va la opción Basilisk?", view=self)


class WBCloseActiveView(discord.ui.View):
    """/wb con un World Boss activo: ¿cerrarlo? Sí/No."""

    def __init__(self, cog: "BoundersCog", user_id: int, run_id: int):
        super().__init__(timeout=120)
        self.cog, self.user_id, self.run_id = cog, user_id, run_id
        yes = discord.ui.Button(label="Sí, cerrarlo", style=discord.ButtonStyle.danger)
        no = discord.ui.Button(label="No", style=discord.ButtonStyle.secondary)
        yes.callback, no.callback = self._yes, self._no
        self.add_item(yes)
        self.add_item(no)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id

    async def _no(self, interaction: discord.Interaction):
        self.stop()
        await interaction.response.edit_message(content="👍 El World Boss activo sigue abierto.", view=None)

    async def _yes(self, interaction: discord.Interaction):
        self.stop()
        run = await self.cog.run(bdb.get_run, self.run_id)
        if run is None or run.status not in ("signup", "running"):
            return await interaction.response.edit_message(content="ℹ️ Ese World Boss ya no está activo: tirá `/wb` de nuevo.", view=None)
        await self.cog.run(bdb.cancel_run, run.id)
        await interaction.response.edit_message(content="✖️ World Boss activo cerrado (no suma stats). Ya podés tirar `/wb` de nuevo.", view=None)
        await self.cog.refresh_panel(run.id)
        await self.cog.delete_thread(run)


# ============================================================
# Vistas del registro
# ============================================================
class RegisterPanelView(discord.ui.View):
    def __init__(self, cog: "BoundersCog"):
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(label="Registrarme", style=discord.ButtonStyle.success, custom_id="bnd:register", emoji="📝")
    async def register(self, interaction: discord.Interaction, button):
        await self.cog.on_register_click(interaction)


class GuildPickView(discord.ui.View):
    def __init__(self, cog: "BoundersCog", user_id: int, guild_names: List[str]):
        super().__init__(timeout=180)
        self.cog, self.user_id = cog, user_id
        sel = discord.ui.Select(placeholder="¿En qué guild estás?", options=[discord.SelectOption(label=g[:100], value=g[:100]) for g in guild_names[:25]])

        async def chosen(i: discord.Interaction):
            self.stop()
            await i.response.send_modal(NickModal(self.cog, sel.values[0]))

        sel.callback = chosen
        self.add_item(sel)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id


class NickModal(discord.ui.Modal):
    def __init__(self, cog: "BoundersCog", guild_name: str):
        super().__init__(title=f"Registro — {guild_name}"[:45])
        self.cog, self.guild_name = cog, guild_name
        self.nick = discord.ui.TextInput(label="Tu nick en Albion (exacto)", min_length=2, max_length=30)
        self.add_item(self.nick)

    async def on_submit(self, interaction: discord.Interaction):
        await self.cog.on_register_submit(interaction, self.guild_name, str(self.nick.value))


class ReviewView(discord.ui.View):
    def __init__(self, cog: "BoundersCog"):
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(label="Aprobar", style=discord.ButtonStyle.success, custom_id="bnd:rv:ok", emoji="✅")
    async def approve(self, interaction: discord.Interaction, button):
        await self.cog.on_review(interaction, True)

    @discord.ui.button(label="Rechazar", style=discord.ButtonStyle.danger, custom_id="bnd:rv:no", emoji="✖️")
    async def reject(self, interaction: discord.Interaction, button):
        await self.cog.on_review(interaction, False)


# ============================================================
# Cog
# ============================================================
class BoundersCog(commands.Cog):
    def __init__(self, bot: commands.Bot, db_path: str, guild_id: int, main_guild_id: int, main_council_role_id: int):
        self.bot, self.db_path = bot, db_path
        self.guild_id, self.main_guild_id, self.main_council_role_id = guild_id, main_guild_id, main_council_role_id
        self.rosters: Dict[str, Dict[str, Tuple[str, str]]] = {}     # guild (casefold) → {nick casefold: (char_id, nick)}
        self.rosters_fresh: Set[str] = set()
        self._followups: Dict[int, Tuple[discord.Interaction, float]] = {}
        self._shot_wait: Dict[int, dict] = {}                         # canal del /wb → screenshot de loot pendiente (en memoria)
        self._pending_dirty = False
        self._worker_busy = False
        self.fetch_json = None                                        # los tests lo reemplazan

    async def run(self, fn, *args, **kwargs):
        return await asyncio.to_thread(fn, self.db_path, *args, **kwargs)

    async def cog_load(self):
        await self.run(bdb.init_schema)
        self.bot.add_view(WBPanelView(self))
        self.bot.add_view(RegisterPanelView(self))
        self.bot.add_view(ReviewView(self))
        for loop in (self.worker_loop, self.hourly_loop, self.ping_loop, self.pending_loop, self.wb_lock_loop):
            if not loop.is_running():
                loop.start()

    async def cog_unload(self):
        for loop in (self.worker_loop, self.hourly_loop, self.ping_loop, self.pending_loop, self.wb_lock_loop):
            loop.cancel()

    # ---------- utilidades ----------
    @property
    def guild(self) -> Optional[discord.Guild]:
        return self.bot.get_guild(self.guild_id)

    @property
    def main_guild(self) -> Optional[discord.Guild]:
        return self.bot.get_guild(self.main_guild_id)

    def reg_cog(self):
        return self.bot.get_cog("RegistrationCog")

    @staticmethod
    def is_admin(member) -> bool:
        return permisos.is_owner_or_admin(member)

    def is_caller(self, member) -> bool:
        return self.is_admin(member) or ROLE_WB_CALLER in role_ids(member)

    def main_family(self) -> Set[str]:
        """Guilds que se validan contra el Discord de Smogg (Smogg / Smogged), en minúsculas."""
        reg = self.reg_cog()
        names = set(getattr(reg, "guild_names", set()) or set()) if reg is not None else set()
        return names or {"smogg", "smogged"}

    async def _get_channel(self, channel_id):
        if not channel_id:
            return None
        ch = self.bot.get_channel(int(channel_id))
        if ch is None:
            try:
                ch = await self.bot.fetch_channel(int(channel_id))
            except Exception:
                return None
        return ch

    async def _member(self, guild: Optional[discord.Guild], uid: int):
        if guild is None:
            return None
        m = guild.get_member(uid)
        if m is None:
            try:
                m = await guild.fetch_member(uid)
            except Exception:
                return None
        return m

    async def _api(self, path: str, params: Optional[dict] = None):
        fetch = self.fetch_json
        if fetch is None:
            reg = self.reg_cog()
            fetch = getattr(reg, "fetch_json", None)
        if fetch is None:
            raise RuntimeError("API de Albion no disponible")
        return await asyncio.wait_for(fetch(f"{AMERICAS}{path}", params), 30)

    async def _dm(self, uid: int, text: str):
        try:
            user = self.bot.get_user(uid) or await self.bot.fetch_user(uid)
            await user.send(text, allowed_mentions=NO_MENTIONS)
        except Exception:
            pass

    async def _admin_log(self, text: str):
        ch = await self._get_channel(await self.run(bdb.get_setting, "approve_channel"))
        if ch is not None:
            try:
                await ch.send(text[:1990], allowed_mentions=NO_MENTIONS)
            except Exception:
                pass

    # ---------- eventos del servidor Bounders (llegan desde MyBot.dispatch) ----------
    def handle_guild_event(self, event_name: str, *args):
        if event_name == "message" and args:
            asyncio.ensure_future(self._safe(self.on_bnd_message(args[0])))
        elif event_name == "member_join" and args:
            asyncio.ensure_future(self._safe(self.on_bnd_join(args[0])))

    @staticmethod
    async def _safe(coro):
        try:
            await coro
        except Exception:
            traceback.print_exc()

    async def on_bnd_join(self, member: discord.Member):
        """Vuelve a entrar: se le devuelven los roles de su registro (si sigue vigente) y de invitado."""
        if member.bot:
            return
        link = await self.run(bdb.get_link, member.id)
        add = []
        if link and link.status == "ok":
            g = await self.run(bdb.get_guild, link.guild_name)
            if g:
                add += [g.role_id, g.perm_role_id]
        kind = await self.run(bdb.get_guest, member.id)
        if kind:
            add.append(ROLE_MIEMBRO if kind == "premium" else ROLE_MONASTERY)
        roles = [r for r in (member.guild.get_role(i) for i in add) if r is not None]
        if roles:
            try:
                await member.add_roles(*roles, reason="Bounders: vuelve a entrar (registro / invitado vigente)")
            except Exception:
                traceback.print_exc()
        await self.sync_gm(member)

    @commands.Cog.listener()
    async def on_guild_join(self, guild):
        """Si el bot entra a Bounders con el bot ya andando, registra sus comandos sin reiniciar."""
        if getattr(guild, "id", None) == self.guild_id:
            try:
                synced = await self.bot.tree.sync(guild=discord.Object(id=self.guild_id))
                print(f"✅ Bounders: {len(synced)} comandos sincronizados al entrar al servidor.")
            except Exception:
                traceback.print_exc()

    # ---------- eventos del server main (pasan por el dispatch normal) ----------
    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        if getattr(member.guild, "id", None) != self.main_guild_id:
            return
        link = await self.run(bdb.get_link, member.id)
        if link and link.status == "ok" and link.guild_name.casefold() in self.main_family():
            await self.revoke(member.id, f"se fue del Discord de {link.guild_name}")
        bm = await self._member(self.guild, member.id)
        if bm is not None:
            await self.sync_gm(bm, main_member=None)

    @commands.Cog.listener()
    async def on_member_update(self, before: discord.Member, after: discord.Member):
        if getattr(after.guild, "id", None) != self.main_guild_id:
            return
        if (self.main_council_role_id in role_ids(before)) == (self.main_council_role_id in role_ids(after)):
            return
        bm = await self._member(self.guild, after.id)
        if bm is not None:
            await self.sync_gm(bm, main_member=after)

    async def sync_gm(self, member, main_member="lookup"):
        """smogg-gm = Council en el Discord de Smogg."""
        if member is None or getattr(member, "bot", False):
            return
        if main_member == "lookup":
            main_member = self.main_guild.get_member(member.id) if self.main_guild else None
        want = main_member is not None and self.main_council_role_id in role_ids(main_member)
        has = ROLE_GM in role_ids(member)
        role = member.guild.get_role(ROLE_GM)
        if role is None or want == has:
            return
        try:
            if want:
                await member.add_roles(role, reason="Bounders: es Council en el Discord de Smogg")
            else:
                await member.remove_roles(role, reason="Bounders: ya no es Council en el Discord de Smogg")
        except Exception:
            traceback.print_exc()

    # ============================================================
    # /wb
    # ============================================================
    @app_commands.command(name="wb-canal", description="(Wb Caller) Canal donde se publica el /wb")
    @app_commands.describe(canal="Canal del World Boss")
    async def wb_canal(self, interaction: discord.Interaction, canal: discord.TextChannel):
        if not self.is_caller(interaction.user):
            return await _say(interaction, "❌ Solo Wb Caller o administradores.")
        await self.run(bdb.set_setting, "wb_channel", str(canal.id))
        await _say(interaction, f"✅ El /wb se publica en {canal.mention}.")

    @app_commands.command(name="wb-canal-loot", description="(Admin) Canal donde el bot manda la party y la screenshot del loot al cerrar el /wb")
    @app_commands.describe(canal="Canal del loot (el mismo donde llega el CSV del recolector)")
    async def wb_canal_loot(self, interaction: discord.Interaction, canal: discord.TextChannel):
        if not self.is_admin(interaction.user):
            return await _say(interaction, "❌ Solo administradores.")
        await self.run(bdb.set_setting, "wb_loot_channel", str(canal.id))
        await _say(interaction, f"✅ La party y la screenshot del loot del /wb se envían a {canal.mention}.")

    async def _comp_autocomplete(self, interaction: discord.Interaction, current: str):
        comps = await self.run(bdb.main_compositions, self.main_guild_id)
        cur = (current or "").casefold()
        return [app_commands.Choice(name=n[:100], value=n[:100]) for _i, n in comps if cur in n.casefold()][:25]

    @app_commands.command(name="wb-compo", description="(Wb Caller) Compo del World Boss (una de /compo del Discord de Smogg)")
    @app_commands.describe(nombre="Composición (se importa y edita con /compo en el Discord de Smogg)")
    @app_commands.autocomplete(nombre=_comp_autocomplete)
    async def wb_compo(self, interaction: discord.Interaction, nombre: str):
        if not self.is_caller(interaction.user):
            return await _say(interaction, "❌ Solo Wb Caller o administradores.")
        comps = await self.run(bdb.main_compositions, self.main_guild_id)
        hit = next(((i, n) for i, n in comps if n.casefold() == nombre.strip().casefold()), None)
        if hit is None:
            return await _say(interaction, "❌ No encontré esa composición. Importala con `/compo importar` en el Discord de Smogg.")
        positions = await self.run(bdb.comp_positions, hit[0])
        if not positions:
            return await _say(interaction, "❌ Esa composición no tiene posiciones.")
        await self.run(bdb.set_setting, "wb_comp", str(hit[0]))
        await _say(interaction, f"✅ Compo del World Boss: **{_esc(hit[1])}** ({len(positions)} posiciones).")

    @app_commands.command(name="wb", description="(Wb Caller) Publicar un World Boss en el canal del /wb")
    async def wb_cmd(self, interaction: discord.Interaction):
        if not self.is_caller(interaction.user):
            return await _say(interaction, "❌ Solo Wb Caller o administradores pueden tirar el /wb.")
        active = await self.run(bdb.active_run, self.guild_id)
        if active:
            return await interaction.response.send_message("⚠️ Ya hay un World Boss activo. ¿Querés cerrarlo?",
                                                           view=WBCloseActiveView(self, interaction.user.id, active.id), ephemeral=True)
        if not await self.run(bdb.get_setting, "wb_channel"):
            return await _say(interaction, "❌ Primero configurá el canal con `/wb-canal`.")
        comp_id = await self.run(bdb.get_setting, "wb_comp")
        comps = dict(await self.run(bdb.main_compositions, self.main_guild_id))
        if not comp_id or int(comp_id) not in comps:
            return await _say(interaction, "❌ Primero elegí la compo con `/wb-compo`.")
        positions = await self.run(bdb.comp_positions, int(comp_id))
        await interaction.response.send_message("¿Este World Boss lleva **Basilisk**?",
                                                view=BasiliskSetupView(self, interaction.user.id, comps[int(comp_id)], positions, int(comp_id)), ephemeral=True)

    async def publish_run(self, interaction: discord.Interaction, comp_name: str, positions: List[dict], basilisk_pos: Optional[int],
                          comp_id: Optional[int] = None) -> str:
        ch = await self._get_channel(await self.run(bdb.get_setting, "wb_channel"))
        if ch is None:
            return "❌ No encuentro el canal del /wb."
        run_id = await self.run(bdb.create_run, self.guild_id, ch.id, interaction.user.id, comp_name, positions, basilisk_pos, comp_id=comp_id)
        if run_id is None:
            return "❌ Ya hay un World Boss activo."
        creator = interaction.user
        try:                                                                # quien tira el /wb queda en la posición 1
            await self.run(bdb.take_slot, run_id, creator.id, "p:1", is_smogg=ROLE_SMOGG in role_ids(creator), assigned_by=creator.id)
        except bdb.SlotError:
            traceback.print_exc()
        run = await self.run(bdb.get_run, run_id)
        try:
            msg = await ch.send("@everyone @here", embed=await self.panel_embed(run),
                                view=WBPanelView(self, await self.run(bdb.comp_url, comp_id)), allowed_mentions=PING_ALL)
        except Exception as exc:
            await self.run(bdb.cancel_run, run_id)
            return f"❌ No pude publicar en {ch.mention}: {exc}"
        thread_id = None
        try:
            th = await msg.create_thread(name=f"World Boss #{run_id}", auto_archive_duration=1440)
            thread_id = th.id
        except Exception:
            traceback.print_exc()
        await self.run(bdb.set_run_messages, run_id, msg.id, thread_id)
        self.wbweb_request_push(run_id)
        if thread_id:
            await self.lock_thread_writes(ch)
            await self.ask_scout_after(await self.run(bdb.get_run, run_id), creator.id)
        return f"✅ World Boss publicado en {ch.mention}." + (f" Basilisk en el slot **{basilisk_pos}**." if basilisk_pos else "")

    # ---------- /wb en la web de Smogg (para el recolector de loot; wbweb.py, migración v25 de la web) ----------
    WBWEB_RETRY = 90.0                                                    # si Supabase falla, se reintenta una vez más tarde
    _wbweb_warned = False

    def wbweb_request_push(self, run_id: int, delay: float = 0.0):
        """Pide mandar el /wb a la web. Nunca frena ni rompe el /wb en Discord (se manda en segundo plano)."""
        try:
            task = asyncio.create_task(self._wbweb_worker(run_id, delay))
            self._wbweb_tasks = getattr(self, "_wbweb_tasks", set())
            self._wbweb_tasks.add(task)
            task.add_done_callback(self._wbweb_tasks.discard)
        except RuntimeError:                                              # sin loop de asyncio (pruebas)
            pass

    async def _wbweb_worker(self, run_id: int, delay: float):
        import ctaweb
        import wbweb
        for attempt in (1, 2):
            if delay:
                await asyncio.sleep(delay)
            try:
                key = await asyncio.to_thread(ctaweb.bot_key, self.db_path)
                if not key:
                    if not self._wbweb_warned:
                        self._wbweb_warned = True
                        print("[wbweb] sin clave del bot (/clave-specs o SMOGG_SPECS_KEY): el /wb no se manda a la web (el recolector no lo ve)")
                    return
                run = await self.run(bdb.get_run, run_id)                 # siempre el estado más nuevo
                if run is None or run.guild_id != self.guild_id:
                    return                                                # solo el /wb de Bounders
                guild = self.guild
                member = guild.get_member(run.created_by) if guild is not None else None
                link = await self.run(bdb.get_link, run.created_by)
                payload = wbweb.build_payload(run, self.guild_id, member.display_name if member is not None else None,
                                              link.char_name if link is not None else None)
                await asyncio.to_thread(wbweb.push, payload, key)
                return
            except Exception as exc:
                print(f"[wbweb] /wb #{run_id}: no pude mandarlo a la web (intento {attempt}): {exc!r}")
                delay = self.WBWEB_RETRY

    # ---------- hilo solo para Smogg los primeros minutos ----------
    async def lock_thread_writes(self, ch):
        """Mientras la party es solo para Smogg, el rol miembro no puede escribir en los hilos del canal y Smogg sí.
        Se guardan los valores previos para volver a dejarlos igual."""
        if await self.run(bdb.get_setting, WB_LOCK_KEY):
            return
        saved = {}
        try:
            for rid, value in ((ROLE_MIEMBRO, False), (ROLE_SMOGG, True)):
                role = ch.guild.get_role(rid)
                if role is None:
                    continue
                ow = ch.overwrites_for(role)
                saved[str(rid)] = ow.send_messages_in_threads
                ow.send_messages_in_threads = value
                await ch.set_permissions(role, overwrite=ow, reason="/wb: hilo solo para Smogg los primeros minutos")
        except Exception:
            traceback.print_exc()
        if saved:
            await self.run(bdb.set_setting, WB_LOCK_KEY, json.dumps({"channel": ch.id, "roles": saved}))

    async def unlock_thread_writes(self, raw: str):
        try:
            data = json.loads(raw)
        except ValueError:
            data = {}
        ch = await self._get_channel(data.get("channel"))
        if ch is not None:
            for rid, value in (data.get("roles") or {}).items():
                role = ch.guild.get_role(int(rid))
                if role is None:
                    continue
                ow = ch.overwrites_for(role)
                ow.send_messages_in_threads = value
                try:
                    await ch.set_permissions(role, overwrite=None if ow.is_empty() else ow, reason="/wb: hilo abierto a todos")
                except Exception:
                    traceback.print_exc()
        await self.run(bdb.set_setting, WB_LOCK_KEY, None)

    @tasks.loop(seconds=5)
    async def wb_lock_loop(self):
        """Devuelve los permisos del hilo cuando termina la prioridad de Smogg (tiempo, 2 de Smogg, «Abrir a todos» o fin del /wb)."""
        try:
            raw = await self.run(bdb.get_setting, WB_LOCK_KEY)
            if not raw:
                return
            run = await self.run(bdb.active_run, self.guild_id)
            if run is not None and smogg_only_now(run, await self.run(bdb.active_signups, run.id)):
                return
            await self.unlock_thread_writes(raw)
        except Exception:
            traceback.print_exc()

    @wb_lock_loop.before_loop
    async def _before_wb_lock(self):
        await self.bot.wait_until_ready()

    async def panel_embed(self, run: bdb.Run) -> discord.Embed:
        signups = await self.run(bdb.active_signups, run.id)
        vac = set(await self.run(bdb.vacancies, run.id))
        by_slot = {s.slot_key: s for s in signups}
        state = {"signup": "📝 Inscripción abierta", "running": "⚔️ En curso (inscripción cerrada, solo !cambio)",
                 "closed": "🏁 Finalizado", "cancelled": "✖️ Cancelado"}.get(run.status, run.status)
        lines = []
        for p in run.positions:
            key = f"p:{p['no']}"
            s = by_slot.get(key)
            label = slot_label(run, key)
            if s:
                extra = f" ({_esc(s.chosen_option if s.chosen_option != 'basilisk' else 'Basilisk')})" if s.chosen_option else ""
                lines.append(f"`{label}` — <@{s.user_id}>{extra}{' 🔭' if s.has_scout else ''}")
            else:
                lines.append(f"`{label}` — {'🔁 **LIBRE (cambio)**' if key in vac else '—'}")
        scouts = [s for s in signups if s.slot_key.startswith("scout:")]
        bgs = [s for s in signups if s.slot_key.startswith("bg:")]
        scout_vac = [k for k in vac if k.startswith("scout:")]
        bg_vac = [k for k in vac if k.startswith("bg:")]
        desc = [state]
        if run.status == "signup" and smogg_only_now(run, signups):
            created = bdb.parse(run.created_at)
            desc.append(f"⏳ Solo Smogg hasta <t:{int((created + timedelta(seconds=SMOGG_PRIORITY_SECONDS)).timestamp())}:t> "
                        f"o hasta que se anoten {SMOGG_PRIORITY_COUNT} de Smogg.")
        if run.started_at:
            desc.append(f"▶️ Empezó <t:{int(bdb.parse(run.started_at).timestamp())}:t>"
                        + (f" · 🏁 Terminó <t:{int(bdb.parse(run.ended_at).timestamp())}:t> "
                           f"({bdb.fmt_hours((bdb.parse(run.ended_at) - bdb.parse(run.started_at)).total_seconds())})" if run.ended_at else ""))
        desc.append("")
        desc += lines
        desc.append("")
        with_scout = sum(1 for s in signups if s.has_scout)
        desc.append(f"**🔭 Scout ({len(scouts)}/{bdb.SCOUT_LIMIT}):** " + (" ".join(f"<@{s.user_id}>" for s in scouts) or "—")
                    + (f" · 🔁 {len(scout_vac)} libre(s)" if scout_vac else "") + f" · Anotados con scout: **{with_scout}/{bdb.SCOUT_LIMIT}**")
        desc.append(f"**🛡️ BodyGuard ({len(bgs)}):** " + (" ".join(f"<@{s.user_id}>" for s in bgs) or "—")
                    + (f" · 🔁 {len(bg_vac)} libre(s)" if bg_vac else ""))
        if run.status in bdb.ACTIVE:
            desc.append("")
            desc.append("✍️ Anotate escribiendo en el hilo el **número** de la posición (o `scout` / `bg`). `-` para salir, `-scout` para dejar el scout.")
        creator = await self._member(self.guild, run.created_by)
        desc.append("")
        desc.append(f"Para entrar a la party: `/join {getattr(creator, 'display_name', None) or run.created_by}`")
        e = discord.Embed(title=f"🐉 World Boss — {run.comp_name}", description="\n".join(desc)[:4000], color=GOLD)
        e.set_footer(text=f"WB #{run.id} · !cambio para dejar tu lugar durante la actividad")
        return e

    async def refresh_panel(self, run_id: int):
        run = await self.run(bdb.get_run, run_id)
        if run is not None:
            self.wbweb_request_push(run.id)                                 # copia para el recolector de loot (no frena el panel)
        if run is None or not run.message_id:
            return
        ch = await self._get_channel(run.channel_id)
        if ch is None:
            return
        try:
            msg = ch.get_partial_message(run.message_id)
            view = WBPanelView(self, await self.run(bdb.comp_url, run.comp_id)) if run.status in bdb.ACTIVE else None
            await msg.edit(embed=await self.panel_embed(run), view=view)
        except Exception:
            traceback.print_exc()

    async def thread_say(self, run: bdb.Run, text: str, mentions=NO_MENTIONS):
        ch = await self._get_channel(run.thread_id or run.channel_id)
        if ch is not None:
            try:
                await ch.send(text[:1990], allowed_mentions=mentions)
            except Exception:
                traceback.print_exc()

    async def _run_from(self, interaction: discord.Interaction) -> Optional[bdb.Run]:
        mid = getattr(getattr(interaction, "message", None), "id", None)
        run = await self.run(bdb.run_by_message, mid) if mid else None
        if run is None or run.status not in bdb.ACTIVE:
            await _say(interaction, "❌ Este World Boss ya no está activo.")
            return None
        return run

    async def slot_options(self, run_id: int, actor, target_id: int, has_scout: bool):
        """[(etiqueta, valor 'slot|pisado', descripción)] o un texto de error."""
        run = await self.run(bdb.get_run, run_id)
        if run is None or run.status not in bdb.ACTIVE:
            return "❌ Este World Boss ya terminó."
        signups = await self.run(bdb.active_signups, run_id)
        caller_assign = target_id != actor.id
        target = await self._member(self.guild, target_id)
        troles = role_ids(target)
        if run.status == "running":
            vac = await self.run(bdb.vacancies, run_id)
            if any(s.user_id == target_id for s in signups):
                return "❌ Ya está anotado en este World Boss."
            opts = [(slot_label(run, k), k, "Slot liberado por cambio") for k in vac if not (k.startswith("scout:") and not has_scout)]
            return opts or "❌ La inscripción está cerrada y no hay slots liberados con !cambio."
        if not caller_assign and smogg_only_now(run, signups) and ROLE_SMOGG not in troles:
            return f"⏳ Los primeros {SMOGG_PRIORITY_LABEL} la party es solo para gente de Smogg (o hasta que se anoten {SMOGG_PRIORITY_COUNT})."
        by_slot = {s.slot_key: s for s in signups}
        scouts_taken = sum(1 for s in signups if s.slot_key.startswith("scout:"))
        aroles = role_ids(actor)
        bumped = await self.run(bdb.has_bumped, run_id, target_id)
        if has_scout and scouts_full(signups, target_id):
            has_scout = False
        out = []
        for p in run.positions:
            key = f"p:{p['no']}"
            s = by_slot.get(key)
            if s is None:
                out.append((slot_label(run, key), key, "Libre"))
            elif s.user_id != target_id:
                occ = await self._member(self.guild, s.user_id)
                if caller_assign or can_bump(aroles, has_scout, role_ids(occ), scouts_taken, s.has_scout, bumped, key):
                    name = getattr(occ, "display_name", str(s.user_id))
                    out.append((slot_label(run, key), f"{key}|{s.user_id}", f"Ocupado por {name}: lo pisás"))
        if has_scout and scouts_taken < bdb.SCOUT_LIMIT:
            out.append((f"Scout ({scouts_taken}/{bdb.SCOUT_LIMIT})", "scout", "Solo con scout"))
        out.append(("BodyGuard", "bg", "Sin límite"))
        return out

    async def option_choices(self, run_id: int, slot_key: str, target_id: int):
        run = await self.run(bdb.get_run, run_id)
        if run is None:
            return "❌ Este World Boss ya terminó."
        kind, _, n = (slot_key or "").partition(":")
        if kind != "p":
            return []
        pos = next((p for p in run.positions if str(p.get("no")) == n), None)
        if pos is None:
            return "❌ Ese slot no existe."
        choices = [(o, o) for o in (pos.get("options") or [])]
        if run.basilisk_pos and str(run.basilisk_pos) == n:
            base = choices or [(pos["name"], pos["name"])]
            target = await self._member(self.guild, target_id)
            if ROLE_BASILISK in role_ids(target):
                return [("Basilisk (sin build)", "basilisk")] + base
            return base if len(base) > 1 else []
        return choices if len(choices) > 1 else []

    async def commit_signup(self, run_id: int, actor, target_id: int, slot_key: str, option: Optional[str], has_scout: bool,
                            replace_user: Optional[int]) -> str:
        run = await self.run(bdb.get_run, run_id)
        if run is None or run.status not in bdb.ACTIVE:
            return "❌ Este World Boss ya terminó."
        target = await self._member(self.guild, target_id)
        troles = role_ids(target)
        caller_assign = target_id != actor.id
        if not caller_assign:
            block = signup_block(troles)
            if block:
                return block
        if option == "basilisk" and ROLE_BASILISK not in troles:
            return f"🔒 Para ir Basilisk necesitás el rol <@&{ROLE_BASILISK}>."
        signups = await self.run(bdb.active_signups, run_id)
        scout_note = ""
        if slot_key == "scout" or slot_key.startswith("scout:"):
            has_scout = True
        elif has_scout and scouts_full(signups, target_id):       # solo los primeros 3 figuran con scout
            has_scout = False
            scout_note = f" Ya hay {bdb.SCOUT_LIMIT} anotados con scout: quedaste **sin scout**."
        if replace_user is not None and not caller_assign:          # se vuelve a validar al confirmar (pudo cambiar en el medio)
            occ = await self._member(self.guild, replace_user)
            scouts_taken = sum(1 for s in signups if s.slot_key.startswith("scout:"))
            occ_scout = any(s.user_id == replace_user and s.has_scout for s in signups)
            bumped = await self.run(bdb.has_bumped, run_id, target_id)
            if not can_bump(role_ids(actor), has_scout, role_ids(occ), scouts_taken, occ_scout, bumped, slot_key):
                return "❌ Ya no podés pisar ese slot." + (" Con scout se pisa a una sola persona por World Boss." if bumped else "")
        try:
            key, replaced = await self.run(bdb.take_slot, run_id, target_id, slot_key, chosen_option=option, has_scout=has_scout,
                                           is_smogg=ROLE_SMOGG in troles, assigned_by=(actor.id if caller_assign else None),
                                           replace_user=replace_user)
        except bdb.SlotError as exc:
            return f"❌ {exc}"
        label = slot_label(run, key)
        if replaced:
            text = f"⚠️ <@{replaced}> quedó afuera del World Boss: <@{target_id}> tomó el slot **{_esc(label)}**."
            await self.thread_say(run, text, discord.AllowedMentions(users=[discord.Object(id=replaced)]))
            await self._dm(replaced, f"⚠️ Te sacaron del World Boss: otra persona tomó tu slot **{label}**.")
        if run.status == "running":
            await self.thread_say(run, f"🔁 <@{target_id}> entra en el slot **{_esc(label)}** (cambio).")
        await self.refresh_panel(run_id)
        who = "Quedaste" if not caller_assign else f"<@{target_id}> quedó"
        return (("ℹ️" if scout_note else "✅") + f" {who} anotado en **{_esc(label)}**"
                + (f" ({'Basilisk' if option == 'basilisk' else _esc(option)})" if option else "") + "." + scout_note)

    async def on_build(self, interaction: discord.Interaction):
        """«Ver mi build»: la build del slot donde está anotado quien lo toca (misma lógica que /cta)."""
        mid = getattr(getattr(interaction, "message", None), "id", None)
        run = await self.run(bdb.run_by_message, mid) if mid else None
        if run is None:
            return await _say(interaction, "❌ No encontré este World Boss.")
        s = await self.run(bdb.last_signup, run.id, interaction.user.id)
        if s is None:
            return await _say(interaction, "ℹ️ No estás anotado en este World Boss.")
        label = slot_label(run, s.slot_key)
        if not s.slot_key.startswith("p:"):
            return await _say(interaction, f"ℹ️ Estás en **{_esc(label)}**: ese lugar no tiene build en la compo.")
        if s.chosen_option == "basilisk":
            return await _say(interaction, f"🐍 Estás en **{_esc(label)}** como **Basilisk** (sin build).")
        pos = next((p for p in run.positions if f"p:{p.get('no')}" == s.slot_key), None)
        viewer = getattr(self.bot, "cta_build_viewer", None)
        if pos is None or viewer is None or not run.comp_id or pos.get("party") is None:
            return await _say(interaction, f"ℹ️ Tu slot es **{_esc(label)}**, pero no puedo mostrar la build de este World Boss.")
        await viewer(interaction, int(run.comp_id), int(pos["party"]), int(pos["pos"]), label)

    async def on_scout_toggle(self, interaction: discord.Interaction):
        """Botón del panel: cambia si tenés scout o no."""
        run = await self._run_from(interaction)
        if run is None:
            return
        mine = next((x for x in await self.run(bdb.active_signups, run.id) if x.user_id == interaction.user.id), None)
        if mine is None:
            return await _say(interaction, "ℹ️ No estás anotado: escribí el número de tu posición en el hilo del World Boss.")
        try:
            await self.run(bdb.set_has_scout, run.id, interaction.user.id, not mine.has_scout)
        except bdb.SlotError as exc:
            return await _say(interaction, f"❌ {exc}")
        await self.refresh_panel(run.id)
        await _say(interaction, "✅ Ahora figurás **con scout** 🔭." if not mine.has_scout else "✅ Ahora figurás **sin scout**.")

    def _can_drive(self, member, run: bdb.Run) -> bool:
        return member.id == run.created_by

    @staticmethod
    def can_manage(member, run: bdb.Run) -> bool:
        """Anotar / desanotar a otra gente: quien tiró el /wb, smogg-gm o el rol ROLE_WB_MANAGER."""
        return member.id == run.created_by or bool(role_ids(member) & {ROLE_GM, ROLE_WB_MANAGER})

    async def on_start(self, interaction: discord.Interaction):
        run = await self._run_from(interaction)
        if run is None:
            return
        if not self._can_drive(interaction.user, run):
            return await _say(interaction, "❌ Solo quien tiró el /wb puede empezar.")
        if not await self.run(bdb.start_run, run.id):
            return await _say(interaction, "ℹ️ Ya había empezado.")
        await interaction.response.defer()
        await self.refresh_panel(run.id)
        n = len(await self.run(bdb.active_signups, run.id))
        await self.thread_say(run, f"▶️ **Inscripción finalizada.** Arranca el contador con {n} anotados. "
                                   f"Para dejar tu lugar: `!cambio`.")

    async def on_open_smogg(self, interaction: discord.Interaction):
        run = await self._run_from(interaction)
        if run is None:
            return
        if not self._can_drive(interaction.user, run):
            return await _say(interaction, "❌ Solo quien tiró el /wb puede sacar la prioridad de Smogg.")
        if not smogg_only_now(run, await self.run(bdb.active_signups, run.id)):
            return await _say(interaction, "ℹ️ La inscripción ya está abierta a todos.")
        if not await self.run(bdb.open_smogg, run.id):
            return await _say(interaction, "ℹ️ La inscripción ya está abierta a todos.")
        await interaction.response.defer()
        await self.refresh_panel(run.id)
        await self.thread_say(run, "🔓 **Inscripción abierta a todos** (se sacó la prioridad de Smogg).")

    async def on_end(self, interaction: discord.Interaction):
        run = await self._run_from(interaction)
        if run is None:
            return
        if not self._can_drive(interaction.user, run):
            return await _say(interaction, "❌ Solo quien tiró el /wb puede finalizar.")
        if run.status != "running":
            return await _say(interaction, "ℹ️ Todavía no empezó: usá **Empezar** o **Cancelar**.")
        if not await self.run(bdb.end_run, run.id):
            return await _say(interaction, "ℹ️ Ya estaba finalizado.")
        await interaction.response.defer()
        await self.refresh_panel(run.id)
        done = await self.run(bdb.get_run, run.id)
        span = bdb.fmt_hours((bdb.parse(done.ended_at) - bdb.parse(done.started_at)).total_seconds())
        await self.delete_thread(run)
        await _say(interaction, f"🏁 **World Boss finalizado** ({span}). El tiempo ya cuenta en las stats de Smogg.")
        await self.send_loot_party(done)
        await self.ask_loot_screenshot(done, interaction.user.id)

    async def _loot_channel(self):
        return await self._get_channel(await self.run(bdb.get_setting, "wb_loot_channel"))

    def party_embed(self, run: bdb.Run, signups: List[bdb.Signup]) -> discord.Embed:
        """Panel de la party para el canal del loot (quién estuvo en cada posición al finalizar)."""
        by_slot = {s.slot_key: s for s in signups}
        lines = []
        for p in run.positions:
            key = f"p:{p['no']}"
            s = by_slot.get(key)
            extra = f" ({_esc(s.chosen_option if s.chosen_option != 'basilisk' else 'Basilisk')})" if s and s.chosen_option else ""
            lines.append(f"`{slot_label(run, key)}` — " + (f"<@{s.user_id}>{extra}{' 🔭' if s.has_scout else ''}" if s else "—"))
        scouts = [s for s in signups if s.slot_key.startswith("scout:")]
        bgs = [s for s in signups if s.slot_key.startswith("bg:")]
        lines.append("")
        lines.append(f"**🔭 Scout ({len(scouts)}):** " + (" ".join(f"<@{s.user_id}>" for s in scouts) or "—"))
        lines.append(f"**🛡️ BodyGuard ({len(bgs)}):** " + (" ".join(f"<@{s.user_id}>" for s in bgs) or "—"))
        head = [f"Compo: **{_esc(run.comp_name)}** · {len(signups)} jugadores"]
        if run.started_at and run.ended_at:
            head.append(f"⏱️ {bdb.fmt_hours((bdb.parse(run.ended_at) - bdb.parse(run.started_at)).total_seconds())}"
                        f" · terminó <t:{int(bdb.parse(run.ended_at).timestamp())}:t>")
        e = discord.Embed(title=f"🐉 Party del World Boss #{run.id}", description="\n".join(head + [""] + lines)[:4000], color=GOLD)
        e.set_footer(text=f"WB #{run.id}")
        return e

    async def send_loot_party(self, run: bdb.Run):
        ch = await self._loot_channel()
        if ch is None:
            return
        try:
            signups = await self.run(bdb.final_signups, run.id)
            await ch.send(embed=self.party_embed(run, signups), allowed_mentions=NO_MENTIONS)
        except Exception:
            traceback.print_exc()

    async def ask_loot_screenshot(self, run: bdb.Run, requester_id: int):
        """Pide en el canal del /wb la screenshot de la tab con el loot depositado; se reenvía al canal del loot."""
        loot = await self._loot_channel()
        ch = await self._get_channel(run.channel_id)
        if loot is None or ch is None:
            return
        try:
            await ch.send(f"<@{requester_id}> 📸 Subí acá una **screenshot de la tab con el loot depositado** "
                          f"(la reenvío a {loot.mention}). Tenés {SHOT_WAIT_MIN} minutos.",
                          allowed_mentions=discord.AllowedMentions(users=[discord.Object(id=requester_id)]))
        except Exception:
            traceback.print_exc()
            return
        self._shot_wait[ch.id] = {"run_id": run.id, "users": {requester_id, run.created_by}, "loot": loot.id,
                                  "until": time.time() + SHOT_WAIT_MIN * 60}

    async def on_loot_shot(self, message: discord.Message) -> bool:
        """True si el mensaje era la screenshot esperada (y se reenvió)."""
        wait = self._shot_wait.get(message.channel.id)
        if wait is None:
            return False
        if time.time() > wait["until"]:
            self._shot_wait.pop(message.channel.id, None)
            return False
        imgs = [a for a in message.attachments if (a.content_type or "").startswith("image/")
                or a.filename.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif"))]
        if not imgs or not (message.author.id in wait["users"] or self.is_caller(message.author)):
            return False
        loot = await self._get_channel(wait["loot"])
        if loot is None:
            return False
        try:
            files = [await a.to_file() for a in imgs[:10]]
            await loot.send(f"📸 Loot depositado del World Boss #{wait['run_id']} (de {message.author.mention})", files=files,
                            allowed_mentions=NO_MENTIONS)
        except Exception:
            traceback.print_exc()
            return False
        self._shot_wait.pop(message.channel.id, None)
        try:
            await message.add_reaction("✅")
        except discord.HTTPException:
            pass
        return True

    async def on_cancel(self, interaction: discord.Interaction):
        run = await self._run_from(interaction)
        if run is None:
            return
        if not (self.is_caller(interaction.user) or ROLE_OFFICER in role_ids(interaction.user)):
            return await _say(interaction, "❌ Solo un Wb Caller u Officer puede cancelar el World Boss.")
        await self.run(bdb.cancel_run, run.id)
        await interaction.response.defer()
        await self.refresh_panel(run.id)
        await self.delete_thread(run)
        await _say(interaction, "✖️ World Boss cancelado: no suma stats.")

    @app_commands.command(name="wb-anotar", description="(Quien tiró el /wb / smogg-gm) Anotar a alguien en el World Boss activo (pisa el slot)")
    @app_commands.describe(usuario="A quién anotar")
    async def wb_anotar(self, interaction: discord.Interaction, usuario: discord.Member):
        run = await self.run(bdb.active_run, self.guild_id)
        if run is None:
            return await _say(interaction, "❌ No hay un World Boss activo.")
        if not self.can_manage(interaction.user, run):
            return await _say(interaction, f"❌ Solo quien tiró el /wb, <@&{ROLE_GM}> o <@&{ROLE_WB_MANAGER}> pueden anotar o sacar a otras personas.")
        flow = SignupFlow(self, run.id, interaction.user.id, target_id=usuario.id)
        flow.ask_scout()
        await interaction.response.send_message(f"Anotando a {usuario.mention}: ¿tiene **scout**?", view=flow, ephemeral=True, allowed_mentions=NO_MENTIONS)

    @app_commands.command(name="wb-desanotar", description="(Quien tiró el /wb / smogg-gm) Sacar a alguien del World Boss activo")
    @app_commands.describe(usuario="A quién sacar")
    async def wb_desanotar(self, interaction: discord.Interaction, usuario: discord.Member):
        run = await self.run(bdb.active_run, self.guild_id)
        if run is None:
            return await _say(interaction, "❌ No hay un World Boss activo.")
        if not self.can_manage(interaction.user, run):
            return await _say(interaction, f"❌ Solo quien tiró el /wb, <@&{ROLE_GM}> o <@&{ROLE_WB_MANAGER}> pueden anotar o sacar a otras personas.")
        key = await self.run(bdb.remove_user, run.id, usuario.id)
        if key is None:
            return await _say(interaction, "ℹ️ No estaba anotado.")
        await self.refresh_panel(run.id)
        await self.thread_say(run, f"➖ <@{usuario.id}> fue desanotado de **{_esc(slot_label(run, key))}** por <@{interaction.user.id}>.")
        await self._dm(usuario.id, f"ℹ️ Te sacaron del World Boss (slot {slot_label(run, key)}).")
        await _say(interaction, f"✅ Saqué a {usuario.mention} de **{_esc(slot_label(run, key))}**.")

    # ---------- anotarse en el hilo (igual que /cta: número, `-`, `@persona N`) ----------
    @staticmethod
    async def _reply(message: discord.Message, text: str, seconds: int = 15):
        """Respuesta breve en el hilo que se borra sola."""
        try:
            await message.reply(text[:1990], mention_author=False, delete_after=seconds, allowed_mentions=NO_MENTIONS)
        except discord.HTTPException:
            pass

    @staticmethod
    async def _ok(message: discord.Message, text: str):
        try:
            await message.add_reaction("✅")
        except discord.HTTPException:
            await BoundersCog._reply(message, text, 8)

    async def delete_thread(self, run: bdb.Run):
        """Al terminar o cancelar el /wb se borra su hilo."""
        th = await self._get_channel(run.thread_id) if run.thread_id else None
        if th is not None:
            try:
                await th.delete()
            except Exception:
                traceback.print_exc()

    async def ask_scout_after(self, run: bdb.Run, user_id: int):
        """Pregunta en el hilo si tiene scout a alguien que ya quedó anotado (el que tira el /wb, o anotado por el caller)."""
        th = await self._get_channel(run.thread_id) if run.thread_id else None
        if th is None:
            return

        async def picked(i: discord.Interaction, value: bool):
            try:
                key = await self.run(bdb.set_has_scout, run.id, user_id, value)
            except bdb.SlotError as exc:
                key, text = True, f"❌ {exc}"
            else:
                text = ("✅ Anotado **con scout** 🔭." if value else "✅ Anotado **sin scout**.") if key else "ℹ️ Ya no estás anotado."
            await i.response.edit_message(content=text, view=None)
            await self.refresh_panel(run.id)
            try:
                await i.message.delete(delay=10)
            except Exception:
                pass

        try:
            await th.send(f"<@{user_id}>, ¿tenés **scout**? (lo podés cambiar después con el botón 🔭 del panel)",
                          view=ThreadAskView(user_id, picked), delete_after=300,
                          allowed_mentions=discord.AllowedMentions(users=[discord.Object(id=user_id)]))
        except Exception:
            traceback.print_exc()

    async def on_thread_message(self, message: discord.Message):
        run = await self.run(bdb.active_run, self.guild_id)
        if run is None or not run.thread_id or message.channel.id != run.thread_id:
            return
        mentions = [m for m in message.mentions if not getattr(m, "bot", False) and m.id != message.author.id]
        cmd = parse_thread_cmd(re.sub(r"<@!?\d+>", "", message.content or "") if mentions else message.content)
        if cmd is None:
            return
        action, key = cmd
        caller = self.can_manage(message.author, run)
        if mentions and not caller:
            return await self._reply(message, f"❌ Solo quien tiró el /wb, <@&{ROLE_GM}> o <@&{ROLE_WB_MANAGER}> pueden anotar o sacar a otras personas.")
        if key and key.startswith("p:") and not any(f"p:{p.get('no')}" == key for p in run.positions):
            return await self._reply(message, f"❌ La posición {key[2:]} no existe. Elegí un número del 1 al {len(run.positions)}.")
        if action == "leave":
            return await self.thread_leave(message, run, mentions, key, caller)
        if mentions:
            if len(mentions) > 1:
                return await self._reply(message, "❌ Anotá de a una persona por mensaje: `@persona 5`.")
            return await self.thread_join(message, run, mentions[0], key)
        await self.thread_join(message, run, message.author, key)

    async def thread_leave(self, message: discord.Message, run: bdb.Run, mentions, key: Optional[str], caller: bool):
        author = message.author
        if key == "scout" and not mentions:                       # «-scout»: dejar de figurar como scout
            return await self.thread_unscout(message, run)
        if run.status == "running" and not (caller and (mentions or key)):
            return await self._reply(message, "ℹ️ El World Boss ya arrancó: para dejar tu lugar escribí `!cambio`.")
        if mentions or key:                                        # «@persona -» (caller) o «-5»
            if mentions:
                targets = [m.id for m in mentions]
            else:
                occ = next((x for x in await self.run(bdb.active_signups, run.id) if x.slot_key == key), None)
                if occ is None:
                    return await self._reply(message, f"ℹ️ La posición {key[2:]} ya está libre.")
                if occ.user_id != author.id and not caller:
                    return await self._reply(message, f"❌ La posición {key[2:]} no es tuya, la tiene <@{occ.user_id}>.")
                targets = [occ.user_id]
            done = []
            for uid in targets:
                k = await self.run(bdb.remove_user, run.id, uid)
                if k is None:
                    await self._reply(message, f"ℹ️ <@{uid}> no estaba anotado.")
                    continue
                done.append((uid, k))
                if uid != author.id:
                    await self._dm(uid, f"ℹ️ Te sacaron del World Boss (slot {slot_label(run, k)}).")
            if done:
                await self.refresh_panel(run.id)
                await self._ok(message, " ".join(f"Saqué a <@{u}> de **{_esc(slot_label(run, k))}**." for u, k in done))
            return
        k = await self.run(bdb.leave, run.id, author.id)
        if k is None:
            return await self._reply(message, "ℹ️ No estás anotado en este World Boss.")
        await self.refresh_panel(run.id)
        await self._ok(message, f"Saliste de **{_esc(slot_label(run, k))}**.")

    async def thread_unscout(self, message: discord.Message, run: bdb.Run):
        """«-scout»: en un lugar de Scout te desanota de ese lugar; en otra posición te deja anotado sin scout."""
        mine = next((x for x in await self.run(bdb.active_signups, run.id) if x.user_id == message.author.id), None)
        if mine is None:
            return await self._reply(message, "ℹ️ No estás anotado en este World Boss.")
        if mine.slot_key.startswith("scout:"):
            if run.status == "running":
                return await self._reply(message, "ℹ️ El World Boss ya arrancó: para dejar tu lugar de Scout escribí `!cambio`.")
            k = await self.run(bdb.leave, run.id, message.author.id)
            if k is None:
                return await self._reply(message, "ℹ️ No estás anotado en este World Boss.")
            await self.refresh_panel(run.id)
            return await self._ok(message, f"Saliste de **{_esc(slot_label(run, k))}**.")
        if not mine.has_scout:
            return await self._reply(message, "ℹ️ No figurás con scout.")
        await self.run(bdb.set_has_scout, run.id, message.author.id, False)
        await self.refresh_panel(run.id)
        await self._ok(message, f"Seguís en **{_esc(slot_label(run, mine.slot_key))}**, ahora sin scout.")

    async def thread_join(self, message: discord.Message, run: bdb.Run, target, key: str):
        """Anota a `target` (quien escribe, o a quien etiqueta el caller) en el slot. Explica en el hilo por qué no se puede."""
        actor = message.author
        by_caller = target.id != actor.id
        troles = role_ids(target)
        signups = await self.run(bdb.active_signups, run.id)
        mine = next((x for x in signups if x.user_id == target.id), None)
        if not by_caller:
            block = signup_block(troles)
            if block:
                return await self._reply(message, block, 20)
        if run.status == "running":
            vac = await self.run(bdb.vacancies, run.id)
            if mine is not None:
                return await self._reply(message, "ℹ️ Ya estás anotado y la party ya arrancó: para dejar tu lugar usá `!cambio`.")
            if not any(v == key or v.startswith(key + ":") for v in vac):
                return await self._reply(message, "🔒 La party ya arrancó: la inscripción está cerrada. Solo se puede entrar en un slot "
                                                  "liberado con `!cambio`.", 20)
        elif not by_caller and smogg_only_now(run, signups) and ROLE_SMOGG not in troles:
            return await self._reply(message, f"⏳ Los primeros {SMOGG_PRIORITY_LABEL} la party es solo para gente de Smogg "
                                              f"(o hasta que se anoten {SMOGG_PRIORITY_COUNT}). Probá en un rato.", 20)
        if mine is not None and mine.slot_key == key:
            return await self._reply(message, f"ℹ️ Ya estás anotado en **{_esc(slot_label(run, key))}**.")
        if key == "scout":
            return await self.thread_continue(message, run.id, actor, target, key, True)
        if mine is not None:                                       # ya anotado: se usa lo que dijo del scout
            return await self.thread_continue(message, run.id, actor, target, key, mine.has_scout)
        if by_caller:                                              # el caller lo anota y después se le pregunta a él
            await self.thread_continue(message, run.id, actor, target, key, False)
            if any(x.user_id == target.id for x in await self.run(bdb.active_signups, run.id)):
                await self.ask_scout_after(run, target.id)
            return

        async def picked(i: discord.Interaction, value: bool):
            await self.thread_continue(i, run.id, actor, target, key, value)

        try:
            await message.reply(f"{target.mention}, antes de anotarte: ¿tenés **scout**?", view=ThreadAskView(target.id, picked),
                                mention_author=False, delete_after=300, allowed_mentions=NO_MENTIONS)
        except discord.HTTPException:
            traceback.print_exc()

    async def thread_continue(self, src, run_id: int, actor, target, key: str, has_scout: bool):
        """Sigue el anotado: pisar (si se puede), elegir opción y guardar. `src` es el mensaje del hilo o la interacción de la pregunta."""
        async def show(text: str, view=None):
            if isinstance(src, discord.Message):
                if view is not None:
                    try:
                        await src.reply(text, view=view, mention_author=False, delete_after=300, allowed_mentions=NO_MENTIONS)
                    except discord.HTTPException:
                        traceback.print_exc()
                elif text.startswith("✅"):
                    await self._ok(src, text)
                else:
                    await self._reply(src, text, 20)
                return
            await src.response.edit_message(content=text, view=view)
            if view is None:
                try:
                    await src.message.delete(delay=15)
                except Exception:
                    pass

        run = await self.run(bdb.get_run, run_id)
        if run is None or run.status not in bdb.ACTIVE:
            return await show("❌ Este World Boss ya terminó.")
        by_caller = target.id != actor.id
        replace = None
        if key.startswith("p:"):
            signups = await self.run(bdb.active_signups, run_id)
            occ = next((x for x in signups if x.slot_key == key), None)
            if occ is not None and occ.user_id != target.id:
                if not by_caller:
                    scouts_taken = sum(1 for x in signups if x.slot_key.startswith("scout:"))
                    occ_roles = role_ids(await self._member(self.guild, occ.user_id))
                    scout = has_scout and not scouts_full(signups, target.id)
                    bumped = await self.run(bdb.has_bumped, run_id, target.id)
                    aroles = role_ids(actor)
                    if not can_bump(aroles, scout, occ_roles, scouts_taken, occ.has_scout, bumped, key):
                        why = bump_block(scout, occ_roles, scouts_taken, occ.has_scout, bumped, ROLE_SMOGG in aroles, key)
                        if scout != has_scout:
                            why += f" (ya hay {bdb.SCOUT_LIMIT} anotados con scout, así que contás sin scout)"
                        return await show(f"❌ **{_esc(slot_label(run, key))}** la tiene <@{occ.user_id}>, que {why}. Elegí otra posición.")
                replace = occ.user_id
        choices = await self.option_choices(run_id, key, target.id)
        if isinstance(choices, str):
            return await show(choices)

        async def commit(i, option):
            text = await self.commit_signup(run_id, actor, target.id, key, option, has_scout, replace)
            if isinstance(i, discord.Message):
                await (self._ok(i, text) if text.startswith("✅") else self._reply(i, text, 20))
            else:
                await i.response.edit_message(content=text, view=None)
                try:
                    await i.message.delete(delay=15)
                except Exception:
                    pass

        if choices:
            return await show(f"<@{target.id}>, **{_esc(slot_label(run, key))}** tiene varias opciones: ¿cuál jugás? No quedás anotado hasta elegir.",
                              ThreadAskView(target.id, commit, choices))
        await commit(src, None)

    async def on_bnd_message(self, message: discord.Message):
        if message.author.bot:
            return
        if message.attachments and message.channel.id in self._shot_wait and await self.on_loot_shot(message):
            return
        parsed = parse_cambio(message.content)
        if parsed is None:
            return await self.on_thread_message(message)
        run = await self.run(bdb.active_run, self.guild_id)
        if run is None or message.channel.id not in (run.channel_id, run.thread_id):
            return
        if run.status != "running":
            return await message.reply("ℹ️ `!cambio` se usa con el World Boss en curso. Antes de empezar escribí `-` en el hilo para salir.",
                                       mention_author=False, allowed_mentions=NO_MENTIONS)
        _ok, number = parsed
        if number is not None:
            if not self.can_manage(message.author, run):
                return await message.reply(f"❌ `!cambio <slot>` es solo para quien tiró el /wb, <@&{ROLE_GM}> o <@&{ROLE_WB_MANAGER}>.",
                                           mention_author=False, allowed_mentions=NO_MENTIONS)
            if not any(str(p.get("no")) == str(number) for p in run.positions):
                return await message.reply("❌ Ese slot no existe.", mention_author=False, allowed_mentions=NO_MENTIONS)
            key = f"p:{number}"
        else:
            mine = next((s for s in await self.run(bdb.active_signups, run.id) if s.user_id == message.author.id), None)
            if mine is None:
                return await message.reply("❌ No estás anotado en este World Boss.", mention_author=False, allowed_mentions=NO_MENTIONS)
            key = mine.slot_key
        try:
            prev = await self.run(bdb.open_vacancy, run.id, key, message.author.id)
        except bdb.SlotError as exc:
            return await message.reply(f"❌ {exc}", mention_author=False, allowed_mentions=NO_MENTIONS)
        await self.refresh_panel(run.id)
        if prev and prev != message.author.id:
            await self._dm(prev, f"ℹ️ Liberaron tu slot **{slot_label(run, key)}** en el World Boss.")
        ch = await self._get_channel(run.channel_id)
        if ch is not None:
            who = f" (se va <@{prev}>)" if prev else ""
            await ch.send(f"@everyone @here 🔁 **Se libera el slot {_esc(slot_label(run, key))}**{who}. "
                          f"El primero que escriba el número del slot en el hilo del panel lo reemplaza.", allowed_mentions=PING_ALL)

    # ============================================================
    # Registro
    # ============================================================
    panel_g = app_commands.Group(name="panel", description="Paneles del servidor", guild_only=True)
    canal_g = app_commands.Group(name="canal", description="Canales del bot", guild_only=True)
    registro_g = app_commands.Group(name="registro", description="(Admin) Registro de Bounders", guild_only=True)

    @panel_g.command(name="registro", description="(Admin) Publica el panel con el botón Registrarme en este canal")
    async def panel_registro(self, interaction: discord.Interaction):
        if not self.is_admin(interaction.user):
            return await _say(interaction, "❌ Solo administradores.")
        e = discord.Embed(title="📝 Registro", color=GOLD,
                          description="Tocá **Registrarme**, elegí tu guild y escribí tu nick de Albion (exacto).\n"
                                      "El bot verifica tu guild y te da los permisos. Si no coincide, lo revisa un reclutador.")
        await interaction.channel.send(embed=e, view=RegisterPanelView(self))
        await _say(interaction, "✅ Panel publicado.")

    @canal_g.command(name="registroaprobar", description="(Admin) Canal donde llegan las solicitudes para reclutadores")
    @app_commands.describe(canal="Canal de aprobación")
    async def canal_registroaprobar(self, interaction: discord.Interaction, canal: discord.TextChannel):
        if not self.is_admin(interaction.user):
            return await _say(interaction, "❌ Solo administradores.")
        await self.run(bdb.set_setting, "approve_channel", str(canal.id))
        await _say(interaction, f"✅ Las solicitudes llegan a {canal.mention} (tag a <@&{ROLE_RECLUTADOR}>).")

    async def _find_albion_guild(self, name: str) -> Optional[Tuple[str, str]]:
        data = await self._api("/api/gameinfo/search", {"q": name})
        for g in (data.get("guilds", []) if isinstance(data, dict) else []):
            if isinstance(g, dict) and str(g.get("Name") or "").casefold() == name.casefold():
                return str(g.get("Id")), str(g.get("Name"))
        return None

    @registro_g.command(name="agregar", description="(Admin) Habilita una guild para el registro y los roles que da")
    @app_commands.describe(guild="Nombre exacto de la guild en Albion", rol="Rol de la guild", rol_permiso="Rol de permisos")
    async def registro_agregar(self, interaction: discord.Interaction, guild: str, rol: discord.Role, rol_permiso: discord.Role):
        if not self.is_admin(interaction.user):
            return await _say(interaction, "❌ Solo administradores.")
        name = guild.strip()
        await interaction.response.defer(ephemeral=True)
        albion_id = None
        if name.casefold() not in self.main_family():
            try:
                found = await self._find_albion_guild(name)
            except Exception as exc:
                return await _say(interaction, f"❌ No pude consultar la API de Albion ({exc}). Probá de nuevo en un rato.")
            if found is None:
                return await _say(interaction, f"❌ No encontré la guild **{_esc(name)}** en Albion (América).")
            albion_id, name = found
        await self.run(bdb.upsert_guild, name, albion_id, rol.id, rol_permiso.id, interaction.user.id)
        how = "se valida contra el Discord de Smogg" if albion_id is None else "se valida con la API de Albion"
        await _say(interaction, f"✅ **{_esc(name)}** habilitada: da {rol.mention} + {rol_permiso.mention} ({how}).")

    async def _guild_autocomplete(self, interaction: discord.Interaction, current: str):
        cur = (current or "").casefold()
        return [app_commands.Choice(name=g.name[:100], value=g.name[:100]) for g in await self.run(bdb.list_guilds) if cur in g.name.casefold()][:25]

    @registro_g.command(name="quitar", description="(Admin) Saca una guild del registro (no toca a los ya registrados)")
    @app_commands.autocomplete(guild=_guild_autocomplete)
    async def registro_quitar(self, interaction: discord.Interaction, guild: str):
        if not self.is_admin(interaction.user):
            return await _say(interaction, "❌ Solo administradores.")
        ok = await self.run(bdb.remove_guild, guild)
        await _say(interaction, "✅ Guild quitada." if ok else "ℹ️ Esa guild no estaba habilitada.")

    @registro_g.command(name="listar", description="(Admin) Guilds habilitadas para el registro")
    async def registro_listar(self, interaction: discord.Interaction):
        if not self.is_admin(interaction.user):
            return await _say(interaction, "❌ Solo administradores.")
        gs = await self.run(bdb.list_guilds)
        links = await self.run(bdb.active_links)
        lines = [f"• **{_esc(g.name)}** → <@&{g.role_id}> + <@&{g.perm_role_id}> · "
                 f"{sum(1 for l in links if l.guild_name.casefold() == g.name.casefold())} registrados" for g in gs]
        until = await self.run(bdb.get_setting, "transition_until")
        if until and not await self.run(bdb.get_setting, "transition_done"):
            lines.append(f"\n⏳ Transición hasta <t:{int(bdb.parse(until).timestamp())}:f>.")
        await _say(interaction, "\n".join(lines) or "No hay guilds habilitadas. Usá `/registro agregar`.")

    @registro_g.command(name="transicion", description="(Admin) N días para registrarse; al vencer se sacan los permisos a quien no se registró")
    @app_commands.describe(dias="Días de transición (0 = cancelar)")
    async def registro_transicion(self, interaction: discord.Interaction, dias: app_commands.Range[int, 0, 60]):
        if not self.is_admin(interaction.user):
            return await _say(interaction, "❌ Solo administradores.")
        if dias == 0:
            await self.run(bdb.set_setting, "transition_until", None)
            return await _say(interaction, "✅ Transición cancelada: no se le saca nada a nadie por no estar registrado.")
        until = bdb.now_dt() + timedelta(days=dias)
        await self.run(bdb.set_setting, "transition_until", bdb.iso(until))
        await self.run(bdb.set_setting, "transition_done", None)
        await _say(interaction, f"✅ Transición hasta <t:{int(until.timestamp())}:f>. Al vencer, los que no se registraron pierden los "
                                f"permisos (roles de las guilds habilitadas, Approved, miembro, Monastery, Smogg, Smogged, smogg-gm). "
                                f"Officer, Reclutador, Wb Caller, administradores e invitados quedan afuera.")

    async def on_register_click(self, interaction: discord.Interaction):
        uid = interaction.user.id
        req = await self.run(bdb.open_request, uid)
        if req is not None:
            if req.status == "queued":
                pos = await self.run(bdb.queue_position, req.id)
                return await _say(interaction, f"⏳ Ya tenés una solicitud en cola (posición **{pos}**).")
            if req.status == "retry":
                return await _say(interaction, f"⏳ Tu solicitud se reintenta sola <t:{int(bdb.parse(req.next_try_at).timestamp())}:R>.")
            return await _say(interaction, "⏳ Tu solicitud la está revisando un reclutador.")
        wait = await self.run(bdb.seconds_until_next_attempt, uid)
        if wait:
            return await _say(interaction, f"⏳ Podés intentar de nuevo <t:{int(time.time()) + wait}:R> (1 intento por hora).")
        gs = await self.run(bdb.list_guilds)
        if not gs:
            return await _say(interaction, "❌ Todavía no hay guilds habilitadas para el registro.")
        link = await self.run(bdb.get_link, uid)
        pre = f"ℹ️ Ya estás registrado como **{_esc(link.char_name)}** ({_esc(link.guild_name)}). Si cambiaste de guild, registrate de nuevo.\n" \
            if link and link.status == "ok" else ""
        await interaction.response.send_message(pre + "Elegí tu guild:", view=GuildPickView(self, uid, [g.name for g in gs]), ephemeral=True)

    async def on_register_submit(self, interaction: discord.Interaction, guild_name: str, nick: str):
        uid = interaction.user.id
        nick = re.sub(r"\s+", " ", (nick or "").strip())
        if not NAME_RE.fullmatch(nick):
            return await _say(interaction, "❌ Ese nick no es válido.")
        if await self.run(bdb.open_request, uid):
            return await _say(interaction, "⏳ Ya tenés una solicitud en curso.")
        if await self.run(bdb.seconds_until_next_attempt, uid):
            return await _say(interaction, "⏳ Solo se puede intentar 1 vez por hora.")
        owner = await self.run(bdb.char_owner, nick)
        if owner and owner != uid:
            return await _say(interaction, "❌ Ese personaje ya está registrado por otra cuenta. Hablá con un reclutador.")
        req_id = await self.run(bdb.create_request, uid, nick, guild_name)
        self._followups[req_id] = (interaction, time.monotonic())
        pos = await self.run(bdb.queue_position, req_id)
        await _say(interaction, f"📨 Solicitud en cola (posición **{pos}**). Te aviso acá y por privado.")

    async def notify(self, req_id: int, uid: int, text: str):
        fu = self._followups.pop(req_id, None)
        if fu and time.monotonic() - fu[1] < 14 * 60:
            try:
                await fu[0].followup.send(text, ephemeral=True, allowed_mentions=NO_MENTIONS)
            except Exception:
                pass
        await self._dm(uid, text)

    # ---------- cola ----------
    @tasks.loop(seconds=3)
    async def worker_loop(self):
        if self._worker_busy:
            return
        self._worker_busy = True
        try:
            for _ in range(5):                                   # hasta 5 por vuelta, de a una (una consulta a la API a la vez)
                req = await self.run(bdb.next_due)
                if req is None:
                    break
                try:
                    await self.process_request(req)
                except Exception:
                    traceback.print_exc()
                    await self.run(bdb.update_request, req.id, status="retry",
                                   next_try_at=bdb.iso(bdb.now_dt() + timedelta(minutes=API_DOWN_RETRY_MIN)))
        finally:
            self._worker_busy = False

    @worker_loop.before_loop
    async def _before_worker(self):
        await self.bot.wait_until_ready()

    async def process_request(self, req: bdb.Req):
        g = await self.run(bdb.get_guild, req.guild_name)
        if g is None:
            await self.run(bdb.update_request, req.id, status="rejected", reason="guild no habilitada")
            return await self.notify(req.id, req.discord_id, f"❌ La guild **{req.guild_name}** ya no está habilitada para el registro.")
        if g.name.casefold() in self.main_family():
            return await self._process_main(req, g)
        return await self._process_api(req, g)

    async def _process_main(self, req: bdb.Req, g: bdb.BGuild):
        """Smogg / Smogged: tiene que estar en el Discord de Smogg, con ese personaje vinculado a su cuenta y en esa guild."""
        import registration_db as rdb
        main_member = await self._member(self.main_guild, req.discord_id)
        if main_member is None:
            return await self._reject(req, f"❌ No te encuentro en el Discord de {g.name}: registrate ahí primero.")
        regs = await asyncio.to_thread(rdb.get_registrations, self.db_path, req.discord_id)
        reg = next((r for r in regs if r.char_name.casefold() == req.char_name.casefold()), None)
        if reg is None:
            return await self._reject(req, f"❌ **{req.char_name}** no está vinculado a tu cuenta en el Discord de {g.name}.")
        rc = self.reg_cog()
        found = rc.guild_of_char(reg.char_name, reg.char_id) if rc is not None else None
        if found is None and (rc is None or not rc.roster_fresh()):
            found = reg.guild_name
        if (found or "").casefold() != g.name.casefold():
            return await self._reject(req, f"❌ Según el Discord de Smogg, **{reg.char_name}** no está en **{g.name}**"
                                           + (f" (figura en {found})." if found else "."))
        await self.grant(req, g, reg.char_id, reg.char_name, method="auto")

    async def _reject(self, req: bdb.Req, text: str):
        await self.run(bdb.update_request, req.id, status="rejected", reason=text[:200])
        await self.notify(req.id, req.discord_id, text)

    async def _process_api(self, req: bdb.Req, g: bdb.BGuild):
        cached = self.rosters.get(g.name.casefold(), {}).get(req.char_name.casefold())
        if cached:
            return await self.grant(req, g, cached[0], cached[1], method="auto")
        try:
            data = await self._api("/api/gameinfo/search", {"q": req.char_name})
        except Exception:
            await self.run(bdb.update_request, req.id, status="retry",
                           next_try_at=bdb.iso(bdb.now_dt() + timedelta(minutes=API_DOWN_RETRY_MIN)))
            if req.status == "queued":
                await self.notify(req.id, req.discord_id, "⏳ La API de Albion no responde: tu solicitud queda en espera y se reintenta sola.")
            return
        players = [p for p in (data.get("players", []) if isinstance(data, dict) else [])
                   if isinstance(p, dict) and str(p.get("Name") or "").casefold() == req.char_name.casefold()]
        if not players:
            await self.run(bdb.update_request, req.id, status="rejected", reason="no existe")
            await asyncio.to_thread(_forget_attempt, self.db_path, req.id)     # error de tipeo: no cuenta para el límite de 1 por hora
            return await self.notify(req.id, req.discord_id, f"❌ No encontré **{req.char_name}** en Albion (América). Revisá el nick y probá de nuevo.")
        hit = next((p for p in players if str(p.get("GuildName") or "").casefold() == g.name.casefold()), None)
        if hit is not None:
            return await self.grant(req, g, str(hit.get("Id")), str(hit.get("Name")), method="auto")
        p = players[0]
        api_guild = str(p.get("GuildName") or "") or "sin guild"
        tries = req.tries + 1
        if tries <= len(RETRY_HOURS):
            nxt = bdb.now_dt() + timedelta(hours=RETRY_HOURS[tries - 1])
            await self.run(bdb.update_request, req.id, status="retry", tries=tries, next_try_at=bdb.iso(nxt),
                           char_id=str(p.get("Id")), api_guild=api_guild)
            if tries == 1:
                await self.notify(req.id, req.discord_id,
                                  f"⏳ La API de Albion todavía te muestra en **{api_guild}**, no en **{g.name}** (a veces tarda en actualizar). "
                                  f"Reintento solo en 1 h y en 3 h; si sigue igual, lo revisa un reclutador.")
            return
        await self.run(bdb.update_request, req.id, status="review", tries=tries, char_id=str(p.get("Id")), api_guild=api_guild)
        await self.send_review(await self.run(bdb.get_request, req.id))
        await self._dm(req.discord_id, f"📨 Tu registro en **{g.name}** pasó a revisión de un reclutador.")

    async def send_review(self, req: bdb.Req):
        ch = await self._get_channel(await self.run(bdb.get_setting, "approve_channel"))
        if ch is None:
            print("⚠️ Bounders: no hay canal de aprobación (/canal registroaprobar).")
            return
        member = await self._member(self.guild, req.discord_id)
        e = discord.Embed(title="📝 Registro para revisar", color=discord.Color.orange())
        e.add_field(name="Discord", value=f"<@{req.discord_id}>" + (f" ({_esc(member.name)})" if member else ""), inline=False)
        e.add_field(name="Nick en Albion", value=_esc(req.char_name), inline=True)
        e.add_field(name="Guild que puso", value=_esc(req.guild_name), inline=True)
        e.add_field(name="Guild en la API", value=_esc(req.api_guild or "—"), inline=True)
        e.set_footer(text=f"Solicitud #{req.id} · reintentada {req.tries} vez/veces")
        try:
            msg = await ch.send(embed=e, view=ReviewView(self), allowed_mentions=NO_MENTIONS)
            await self.run(bdb.update_request, req.id, message_id=msg.id)
        except Exception:
            traceback.print_exc()

    async def on_review(self, interaction: discord.Interaction, approve: bool):
        if not (self.is_admin(interaction.user) or ROLE_RECLUTADOR in role_ids(interaction.user)):
            return await _say(interaction, "❌ Solo reclutadores.")
        req = await self.run(bdb.request_by_message, interaction.message.id)
        if req is None:
            return await _say(interaction, "❌ No encuentro esta solicitud.")
        done = await self.run(bdb.close_review, req.id, "approved" if approve else "rejected", interaction.user.id)
        if done is None:
            return await _say(interaction, "ℹ️ Esta solicitud ya fue resuelta.")
        await interaction.response.defer()
        if approve:
            g = await self.run(bdb.get_guild, req.guild_name)
            if g is None:
                result = "❌ La guild ya no está habilitada."
            else:
                result = await self.grant(done, g, done.char_id, done.char_name, method="manual", approver=interaction.user.id, notify_status=False)
        else:
            result = "✖️ Rechazado."
            await self._dm(req.discord_id, f"❌ Tu registro en **{req.guild_name}** fue rechazado por un reclutador.")
        try:
            e = interaction.message.embeds[0] if interaction.message.embeds else discord.Embed(title="Registro")
            e.add_field(name="Resultado", value=f"{'✅ Aprobado' if approve else '✖️ Rechazado'} por <@{interaction.user.id}>\n{result}"[:1000], inline=False)
            await interaction.message.edit(embed=e, view=None)
        except Exception:
            traceback.print_exc()

    async def grant(self, req: bdb.Req, g: bdb.BGuild, char_id: Optional[str], char_name: str, *, method: str,
                    approver: Optional[int] = None, notify_status: bool = True) -> str:
        member = await self._member(self.guild, req.discord_id)
        if member is None:
            await self.run(bdb.update_request, req.id, status="rejected", reason="no está en el servidor")
            return "❌ La persona ya no está en el servidor."
        owner = await self.run(bdb.char_owner, char_name)
        if owner and owner != req.discord_id:
            await self._reject(req, "❌ Ese personaje ya está registrado por otra cuenta. Hablá con un reclutador.")
            return "❌ Personaje registrado por otra cuenta."
        prev = await self.run(bdb.save_link, req.discord_id, char_id, char_name, g.name, method=method,
                              grace_hours=(GRACE_HOURS if method == "manual" else 0), approved_by=approver)
        if prev:
            pg = await self.run(bdb.get_guild, prev)
            if pg:
                old = [r for r in (member.guild.get_role(i) for i in (pg.role_id, pg.perm_role_id) if i not in (g.role_id, g.perm_role_id)) if r]
                if old:
                    try:
                        await member.remove_roles(*old, reason=f"Bounders: cambió de guild ({prev} → {g.name})")
                    except Exception:
                        traceback.print_exc()
        roles = [r for r in (member.guild.get_role(i) for i in (g.role_id, g.perm_role_id)) if r is not None]
        drop = [r for r in member.roles if r.id in exclusive_drop({g.role_id, g.perm_role_id})]
        try:
            if roles:
                await member.add_roles(*roles, reason=f"Bounders: registrado en {g.name} como {char_name}")
            if drop:
                await member.remove_roles(*drop, reason=f"Bounders: {g.name} da el otro rol (miembro / Monastery son excluyentes)")
        except Exception:
            traceback.print_exc()
        nick = await self._nickname(member, char_name)
        await self.sync_gm(member)
        if notify_status:
            await self.run(bdb.update_request, req.id, status="done")
        else:
            await self.run(bdb.update_request, req.id, status="approved")
        self._pending_dirty = True
        text = f"✅ Registrado como **{char_name}** en **{g.name}**. Ya tenés los permisos. {nick}"
        await self.notify(req.id, req.discord_id, text)
        return text

    async def _nickname(self, member, name: str) -> str:
        rc = self.reg_cog()
        if rc is not None and hasattr(rc, "apply_nickname"):
            try:
                return await rc.apply_nickname(member, name)
            except Exception:
                traceback.print_exc()
        try:
            await member.edit(nick=name[:32], reason="Registro de Bounders")
            return ""
        except Exception:
            return "ℹ️ No pude cambiarte el apodo."

    # ---------- revocar ----------
    async def revoke(self, uid: int, reason: str) -> bool:
        """Saca TODOS los roles del servidor Bounders (menos el de invitado, si lo es) y anula el registro."""
        await self.run(bdb.revoke_link, uid)
        member = await self._member(self.guild, uid)
        if member is None:
            return False
        kind = await self.run(bdb.get_guest, uid)
        keep = {ROLE_MIEMBRO if kind == "premium" else ROLE_MONASTERY} if kind else set()
        me = member.guild.me
        removable = [r for r in member.roles if not r.is_default() and not r.managed and r.id not in keep
                     and (me is None or r < me.top_role)]
        if removable:
            try:
                await member.remove_roles(*removable, reason=f"Bounders: {reason}")
            except Exception:
                traceback.print_exc()
                return False
        await self._dm(uid, f"ℹ️ Perdiste los permisos en Bounders: {reason}. Si volvés a la guild, registrate de nuevo con el botón **Registrarme**.")
        self._pending_dirty = True
        return True

    # ---------- chequeo cada hora ----------
    async def refresh_rosters(self):
        fresh = set()
        for g in await self.run(bdb.list_guilds):
            if not g.albion_guild_id or g.name.casefold() in self.main_family():
                continue
            try:
                data = await self._api(f"/api/gameinfo/guilds/{g.albion_guild_id}/members")
            except Exception as exc:
                print(f"⚠️ Bounders: no pude bajar la lista de {g.name}: {exc!r}")
                continue
            members = {str(p.get("Name") or "").casefold(): (str(p.get("Id") or ""), str(p.get("Name") or ""))
                       for p in (data if isinstance(data, list) else []) if isinstance(p, dict) and p.get("Name")}
            if members:                                         # lista vacía = respuesta sospechosa: no se usa
                self.rosters[g.name.casefold()] = members
                fresh.add(g.name.casefold())
        self.rosters_fresh = fresh

    def still_in_guild(self, link: bdb.Link) -> Optional[bool]:
        """True / False según la lista; None si no hay lista confiable (no se toca)."""
        gname = link.guild_name.casefold()
        if gname in self.main_family():
            rc = self.reg_cog()
            if rc is None or not rc.roster_fresh():
                return None
            fresh = getattr(rc, "_fresh_guilds", set()) or set()
            if fresh and gname not in fresh:
                return None
            found = rc.guild_of_char(link.char_name, link.char_id)
            return (found or "").casefold() == gname
        if gname not in self.rosters_fresh:
            return None
        roster = self.rosters.get(gname, {})
        if link.char_id and any(cid == link.char_id for cid, _n in roster.values()):
            return True
        return link.char_name.casefold() in roster

    @tasks.loop(hours=1)
    async def hourly_loop(self):
        try:
            await self.hourly_check()
        except Exception:
            traceback.print_exc()

    @hourly_loop.before_loop
    async def _before_hourly(self):
        await self.bot.wait_until_ready()
        await asyncio.sleep(120)                                   # deja que el registro del main baje su lista primero

    async def hourly_check(self):
        guild = self.guild
        if guild is None:
            return
        await self.refresh_rosters()
        configured = {g.name.casefold() for g in await self.run(bdb.list_guilds)}
        revoked = []
        for link in await self.run(bdb.active_links):
            if bdb.in_grace(link) or link.guild_name.casefold() not in configured:
                continue
            if link.guild_name.casefold() in self.main_family() and self.main_guild is not None \
                    and await self._member(self.main_guild, link.discord_id) is None:
                ok = False
            else:
                ok = self.still_in_guild(link)
            if ok is False:
                if await self.revoke(link.discord_id, f"ya no figurás en la guild {link.guild_name}"):
                    revoked.append(link.discord_id)
                await asyncio.sleep(0.5)
        for m in list(guild.members):                               # smogg-gm
            if not m.bot:
                await self.sync_gm(m)
        if revoked:
            await self._admin_log(f"🔻 Chequeo de guilds: perdieron los permisos {len(revoked)} persona(s): " + " ".join(f"<@{u}>" for u in revoked))
        await self.transition_check()

    async def transition_check(self):
        until = bdb.parse(await self.run(bdb.get_setting, "transition_until"))
        if until is None or bdb.now_dt() < until or await self.run(bdb.get_setting, "transition_done"):
            return
        await self.run(bdb.set_setting, "transition_done", "1")
        guild = self.guild
        if guild is None:
            return
        strip = set(TRANSITION_EXTRA_ROLES)
        for g in await self.run(bdb.list_guilds):
            strip |= {g.role_id, g.perm_role_id}
        registered = {l.discord_id for l in await self.run(bdb.active_links)}
        guests = {int(r["discord_id"]) for r in await self.run(bdb.list_guests)}
        n = 0
        for m in list(guild.members):
            if m.bot or self.is_admin(m) or m.id in registered or m.id in guests or role_ids(m) & set(TRANSITION_EXEMPT_ROLES):
                continue
            roles = [r for r in m.roles if r.id in strip]
            if not roles:
                continue
            try:
                await m.remove_roles(*roles, reason="Bounders: terminó la transición y no se registró")
                n += 1
            except Exception:
                traceback.print_exc()
            await asyncio.sleep(0.5)
        self._pending_dirty = True
        await self._admin_log(f"⏳ Terminó la transición del registro: se sacaron los permisos a **{n}** persona(s) sin registro.")

    # ---------- tags a reclutadores (agrupados) ----------
    @tasks.loop(minutes=1)
    async def ping_loop(self):
        try:
            ids = await self.run(bdb.unpinged_reviews)
            if not ids:
                return
            last = float(await self.run(bdb.get_setting, "last_ping", "0") or 0)
            if time.time() - last < PING_EVERY_MIN * 60:
                return
            ch = await self._get_channel(await self.run(bdb.get_setting, "approve_channel"))
            if ch is None:
                return
            total = await self.run(bdb.count_reviews)
            await ch.send(f"<@&{ROLE_RECLUTADOR}> hay **{total}** registro(s) para revisar.",
                          allowed_mentions=discord.AllowedMentions(roles=[discord.Object(id=ROLE_RECLUTADOR)]))
            await self.run(bdb.mark_pinged, ids)
            await self.run(bdb.set_setting, "last_ping", str(time.time()))
        except Exception:
            traceback.print_exc()

    @ping_loop.before_loop
    async def _before_ping(self):
        await self.bot.wait_until_ready()

    # ---------- lista viva de pendientes ----------
    @registro_g.command(name="pendientes", description="(Admin) Lista (que se va actualizando) de quienes tienen el rol y no se registraron")
    @app_commands.describe(rol="Rol a revisar", rol2="Otro rol (opcional)")
    async def registro_pendientes(self, interaction: discord.Interaction, rol: discord.Role, rol2: Optional[discord.Role] = None):
        if not self.is_admin(interaction.user):
            return await _say(interaction, "❌ Solo administradores.")
        await interaction.response.defer(ephemeral=True)
        rids = [rol.id] + ([rol2.id] if rol2 else [])
        registered = {l.discord_id for l in await self.run(bdb.active_links)}
        guests = {int(r["discord_id"]) for r in await self.run(bdb.list_guests)}
        users = sorted({m.id for r in (rol, rol2) if r is not None for m in r.members if not m.bot})
        pending = [u for u in users if u not in registered and u not in guests]
        if not pending:
            return await _say(interaction, "✅ Todos los que tienen esos roles ya están registrados.")
        ids = []
        try:
            for i, part in enumerate(chunk_mentions(pending)):
                head = self._pending_header(len(users), len(users) - len(pending)) + "\n" if i == 0 else ""
                msg = await interaction.channel.send(head + " ".join(f"<@{u}>" for u in part),
                                                     allowed_mentions=discord.AllowedMentions(users=True, roles=False, everyone=False))
                ids.append(msg.id)
        except Exception as exc:
            return await _say(interaction, f"❌ No pude publicar la lista: {exc}")
        await self.run(bdb.save_pending_msg, interaction.channel.id, ids, rids, users)
        await _say(interaction, f"✅ Lista publicada: {len(pending)} pendientes en {len(ids)} mensaje(s). Se actualiza sola.")

    @staticmethod
    def _pending_header(total: int, done: int) -> str:
        return f"📋 **Registro pendiente** — {done}/{total} registrados. Registrate con el botón **Registrarme** del canal de registro."

    @tasks.loop(seconds=30)
    async def pending_loop(self):
        if not self._pending_dirty:
            return
        self._pending_dirty = False
        try:
            data = await self.run(bdb.active_pending_msg)
            if not data:
                return
            ch = await self._get_channel(data["channel_id"])
            if ch is None:
                return
            users = data["user_ids"]
            registered = {l.discord_id for l in await self.run(bdb.active_links)}
            guests = {int(r["discord_id"]) for r in await self.run(bdb.list_guests)}
            pending = [u for u in users if u not in registered and u not in guests]
            parts = chunk_mentions(pending)
            for i, mid in enumerate(data["message_ids"]):
                part = parts[i] if i < len(parts) else []
                head = self._pending_header(len(users), len(users) - len(pending)) + "\n" if i == 0 else ""
                body = " ".join(f"<@{u}>" for u in part) or ("✅ ¡Todos registrados!" if i == 0 else "—")
                try:
                    await ch.get_partial_message(mid).edit(content=head + body, allowed_mentions=NO_MENTIONS)
                except Exception:
                    traceback.print_exc()
        except Exception:
            traceback.print_exc()

    @pending_loop.before_loop
    async def _before_pending(self):
        await self.bot.wait_until_ready()

    # ============================================================
    # /permisos-approve y /approve
    # ============================================================
    @app_commands.command(name="permisos-approve", description="(Admin) Da permiso para usar /approve con los registrados de una guild")
    @app_commands.describe(persona="Quién podrá aprobar", guild="Guild del registro")
    @app_commands.autocomplete(guild=_guild_autocomplete)
    async def permisos_approve(self, interaction: discord.Interaction, persona: discord.Member, guild: str):
        if not self.is_admin(interaction.user):
            return await _say(interaction, "❌ Solo administradores.")
        g = await self.run(bdb.get_guild, guild)
        if g is None:
            return await _say(interaction, f"❌ La guild **{_esc(guild)}** no está habilitada en /registro.")
        new = await self.run(bdb.add_approver, persona.id, g.name, interaction.user.id)
        await _say(interaction, f"✅ {persona.mention} puede usar /approve con los registrados en **{_esc(g.name)}**."
                   if new else f"ℹ️ {persona.mention} ya tenía permiso de approve en **{_esc(g.name)}**.")

    @app_commands.command(name="approve", description="Da el rol Approved a un registrado de tu guild (requiere /permisos-approve)")
    @app_commands.describe(miembro="Persona registrada en tu guild")
    async def approve(self, interaction: discord.Interaction, miembro: discord.Member):
        mine = {n.casefold() for n in await self.run(bdb.approver_guilds, interaction.user.id)}
        if not mine:
            return await _say(interaction, "❌ No tenés permiso de approve (lo da un admin con /permisos-approve).")
        link = await self.run(bdb.get_link, miembro.id)
        if link is None or link.status != "ok":
            return await _say(interaction, f"❌ {miembro.mention} no está registrado.")
        if link.guild_name.casefold() not in mine:
            return await _say(interaction, f"❌ {miembro.mention} está registrado en **{_esc(link.guild_name)}**, no en tu guild.")
        role = interaction.guild.get_role(ROLE_APPROVED)
        if role is None:
            return await _say(interaction, "❌ No encuentro el rol Approved.")
        if role in miembro.roles:
            return await _say(interaction, f"ℹ️ {miembro.mention} ya tiene {role.mention}.")
        try:
            await miembro.add_roles(role, reason=f"Bounders: /approve por {interaction.user} ({link.guild_name})")
        except discord.Forbidden:
            return await _say(interaction, "❌ No pude dar el rol (permisos del bot).")
        await _say(interaction, f"✅ {miembro.mention} ahora tiene {role.mention}.")
        await self._admin_log(f"✅ <@{interaction.user.id}> dio Approved a <@{miembro.id}> ({_esc(link.guild_name)}).")

    # ============================================================
    # /approved list
    # ============================================================
    def _can_list_approved(self, interaction: discord.Interaction) -> bool:
        u = interaction.user
        if self.is_admin(u):
            return True
        if interaction.guild_id == self.guild_id:
            return bool(role_ids(u) & {ROLE_OFFICER, ROLE_RECLUTADOR})
        return permisos.is_staff_or_council(u)

    async def approved_list(self, interaction: discord.Interaction, todos: bool):
        if not self._can_list_approved(interaction):
            return await _say(interaction, "❌ Solo Officer / Reclutador (Bounders) o Staff / Council (Smogg).")
        guild = self.guild
        if guild is None:
            return await _say(interaction, "❌ El bot no está en el servidor Bounders.")
        await interaction.response.defer(ephemeral=True)
        import actividad_db as adb
        now = bdb.now_dt()
        members = {m.id: m for m in guild.members if not m.bot and ROLE_APPROVED in role_ids(m)}
        try:
            fichas = await asyncio.to_thread(adb.build, self.db_path, self.main_guild_id, list(members),
                                             now - timedelta(weeks=APPROVED_WEEKS), now)
        except Exception as exc:
            traceback.print_exc()
            return await _say(interaction, f"❌ No pude armar la asistencia: {exc}")
        fam = self.main_family()
        rows = sort_approved([approved_row(f, now) for f in fichas.values() if (f.guild or "").casefold() in fam])
        shown = rows if todos else [r for r in rows if not r["ok"]]
        from paging import PagedView, chunk
        lines = [f"{'✅' if r['ok'] else '❌'} **{_esc(r['char'])}** · {_esc(members[r['user_id']].name)} (<@{r['user_id']}>) · "
                 f"{_esc(r['guild'])}\n   ⚔️ CTA {r['cta']}/{r['pedidas']} ({r['pct']}%) · 📅 {r['days']} días en la guild"
                 for r in shown]
        title = "Approved: " + ("todos" if todos else "los que el bot no aprueba")
        foot = (f"{sum(1 for r in rows if r['ok'])}/{len(rows)} cumplen: {APPROVED_MIN_DAYS}+ días en la guild y 50% más que el mínimo "
                f"de CTA de /actividad en las últimas {APPROVED_WEEKS} semanas")
        pages = chunk(lines, 10) or [[]]
        embeds = []
        for n, page in enumerate(pages, start=1):
            e = discord.Embed(title=title, color=GOLD, description="\n".join(page) or "✅ Todos los Approved cumplen el criterio del bot.")
            e.set_footer(text=foot + (f" · Página {n}/{len(pages)}" if len(pages) > 1 else ""))
            embeds.append(e)
        if len(embeds) > 1:
            await interaction.followup.send(embed=embeds[0], view=PagedView(embeds, owner_id=interaction.user.id), ephemeral=True)
        else:
            await interaction.followup.send(embed=embeds[0], ephemeral=True)

    # ============================================================
    # /etiquetados: a quiénes se etiqueta en un canal y con qué roles
    # ============================================================
    async def _read_tags(self, canal, dias: Optional[int], mensajes: int):
        """Lee el historial del canal (los más nuevos primero) y devuelve (conteo por usuario, mensajes leídos, mensajes por usuario)."""
        after = bdb.now_dt() - timedelta(days=dias) if dias else None
        msgs, by_user = [], {}
        kw = {"limit": mensajes}
        if after is not None:
            kw["after"], kw["oldest_first"] = after, False
        async for m in canal.history(**kw):
            msgs.append(m)
            for uid in set(getattr(m, "raw_mentions", None) or []):
                by_user.setdefault(uid, []).append(m)
        return count_tags(msgs), len(msgs), by_user

    @app_commands.command(name="etiquetados", description="(Officer/Reclutador) Cuenta a los etiquetados de un canal por rol Miembro / Monastery")
    @app_commands.describe(canal="Canal a leer (por defecto, este)", dias="Solo los últimos N días (por defecto, todo lo que alcance)",
                           mensajes=f"Cuántos mensajes leer como máximo (por defecto {TAGS_DEFAULT_MSGS}, tope {TAGS_MAX_MSGS})",
                           persona="Ver solo a esta persona: cuántas veces la etiquetaron en el canal")
    async def etiquetados(self, interaction: discord.Interaction, canal: Optional[discord.TextChannel] = None,
                          dias: Optional[app_commands.Range[int, 1, 3650]] = None,
                          mensajes: Optional[app_commands.Range[int, 1, TAGS_MAX_MSGS]] = None,
                          persona: Optional[discord.Member] = None):
        u = interaction.user
        if not (self.is_admin(u) or role_ids(u) & {ROLE_OFFICER, ROLE_RECLUTADOR}):
            return await _say(interaction, "❌ Solo Officer / Reclutador.")
        canal = canal or interaction.channel
        if canal is None or not hasattr(canal, "history"):
            return await _say(interaction, "❌ Elegí un canal de texto.")
        await interaction.response.defer(ephemeral=True)
        n_max = int(mensajes or TAGS_DEFAULT_MSGS)
        try:
            counts, leidos, by_user = await self._read_tags(canal, dias, n_max)
        except discord.Forbidden:
            return await _say(interaction, f"❌ No puedo leer el historial de {canal.mention} (le falta al bot «Leer el historial de mensajes»).")
        except Exception as exc:
            traceback.print_exc()
            return await _say(interaction, f"❌ No pude leer {canal.mention}: {exc}")
        alcance = (f"{leidos} mensajes" + (f" de los últimos {dias} días" if dias else "")
                   + (f" (llegó al tope de {n_max}: puede haber más viejos)" if leidos >= n_max else ""))
        guild = interaction.guild

        if persona is not None:
            veces = counts.get(persona.id, 0)
            label = dict(TAG_BUCKETS)[tag_bucket(role_ids(persona))]
            lines = [f"🏷️ {persona.mention} fue etiquetado/a **{veces}** {'vez' if veces == 1 else 'veces'} en {canal.mention}.",
                     f"Rol: {label}", f"Leí {alcance}."]
            ult = by_user.get(persona.id, [])[:5]
            if ult:
                lines.append("Últimas: " + " · ".join(
                    f"[<t:{int(m.created_at.timestamp())}:d>]({m.jump_url})" if getattr(m, "created_at", None) else f"[mensaje]({m.jump_url})"
                    for m in ult))
            return await interaction.followup.send(embed=discord.Embed(title="Etiquetas de una persona", color=GOLD,
                                                                       description="\n".join(lines)), ephemeral=True)

        def roles_of(uid):
            m = guild.get_member(uid) if guild else None
            if m is None:
                return None
            return False if m.bot else role_ids(m)

        groups = classify_tags(counts, roles_of)
        total = sum(len(v) for v in groups.values())
        resumen = [f"Canal {canal.mention} · leí {alcance}.", f"👥 **{total}** personas etiquetadas (sin bots).", ""]
        resumen += [f"• {label}: **{len(groups[k])}**" for k, label in TAG_BUCKETS]
        resumen += ["", f"Con Miembro (con o sin Monastery): **{len(groups['ambos']) + len(groups['solo_miembro'])}** · "
                        f"con Monastery: **{len(groups['ambos']) + len(groups['solo_monastery'])}**"]
        embeds = [discord.Embed(title="Etiquetados por rol", color=GOLD, description="\n".join(resumen))]
        from paging import PagedView, chunk
        for k, label in TAG_BUCKETS:
            for n, page in enumerate(chunk(groups[k], 25), start=1):
                body = "\n".join(f"<@{uid}> · {counts[uid]}×" for uid in page)
                pages = (len(groups[k]) + 24) // 25
                embeds.append(discord.Embed(title=f"{label} ({len(groups[k])})" + (f" · {n}/{pages}" if pages > 1 else ""),
                                            color=GOLD, description=body))
        if len(embeds) > 1:
            for i, e in enumerate(embeds, start=1):
                e.set_footer(text=f"Página {i}/{len(embeds)}")
            await interaction.followup.send(embed=embeds[0], view=PagedView(embeds, owner_id=u.id), ephemeral=True)
        else:
            await interaction.followup.send(embed=embeds[0], ephemeral=True)

    # ============================================================
    # Invitados
    # ============================================================
    def _officer(self, member) -> bool:
        return self.is_admin(member) or ROLE_OFFICER in role_ids(member)

    async def _invite(self, interaction: discord.Interaction, usuario: discord.Member, kind: str):
        if not self._officer(interaction.user):
            return await _say(interaction, "❌ Solo Officer puede invitar.")
        if usuario.bot:
            return await _say(interaction, "❌ No se invita a bots.")
        prev = await self.run(bdb.set_guest, usuario.id, kind, interaction.user.id)
        give = interaction.guild.get_role(ROLE_MIEMBRO if kind == "premium" else ROLE_MONASTERY)
        drop = interaction.guild.get_role(ROLE_MONASTERY if kind == "premium" else ROLE_MIEMBRO) if prev and prev != kind else None
        try:
            if give is not None:
                await usuario.add_roles(give, reason=f"Invitado {kind} por {interaction.user}")
            if drop is not None and drop in usuario.roles:
                await usuario.remove_roles(drop, reason=f"Invitado {kind}: reemplaza al anterior")
        except discord.Forbidden:
            return await _say(interaction, "⚠️ Guardado, pero no pude cambiar los roles (permisos del bot).")
        label = "invitado premium" if kind == "premium" else "invitado"
        await _say(interaction, f"✅ {usuario.mention} es {label}" + (f" (antes: {prev})." if prev and prev != kind else "."))

    @app_commands.command(name="invitado", description="(Officer) Invitar a alguien: le da el rol Monastery")
    @app_commands.describe(usuario="Persona a invitar")
    async def invitado(self, interaction: discord.Interaction, usuario: discord.Member):
        await self._invite(interaction, usuario, "normal")

    @app_commands.command(name="invitado-premium", description="(Officer) Invitado premium: le da el rol miembro")
    @app_commands.describe(usuario="Persona a invitar")
    async def invitado_premium(self, interaction: discord.Interaction, usuario: discord.Member):
        await self._invite(interaction, usuario, "premium")

    @app_commands.command(name="invitado-quitar", description="(Officer) Saca a alguien de invitado y el rol que le dio")
    @app_commands.describe(usuario="Invitado")
    async def invitado_quitar(self, interaction: discord.Interaction, usuario: discord.Member):
        if not self._officer(interaction.user):
            return await _say(interaction, "❌ Solo Officer.")
        kind = await self.run(bdb.remove_guest, usuario.id)
        if not kind:
            return await _say(interaction, "ℹ️ No era invitado.")
        role = interaction.guild.get_role(ROLE_MIEMBRO if kind == "premium" else ROLE_MONASTERY)
        link = await self.run(bdb.get_link, usuario.id)
        keep = set()
        if link and link.status == "ok":
            g = await self.run(bdb.get_guild, link.guild_name)
            keep = {g.role_id, g.perm_role_id} if g else set()
        if role is not None and role in usuario.roles and role.id not in keep:
            try:
                await usuario.remove_roles(role, reason=f"Ya no es invitado ({interaction.user})")
            except discord.Forbidden:
                return await _say(interaction, "⚠️ Quitado de la lista, pero no pude sacarle el rol.")
        await _say(interaction, f"✅ {usuario.mention} ya no es invitado.")

    @app_commands.command(name="invitado-listar", description="Lista de invitados y quién los invitó")
    async def invitado_listar(self, interaction: discord.Interaction):
        rows = await self.run(bdb.list_guests)
        if not rows:
            return await _say(interaction, "No hay invitados.")
        lines = [f"• <@{r['discord_id']}> — {'⭐ premium' if r['kind'] == 'premium' else 'normal'} · invitó <@{r['invited_by']}> · "
                 f"<t:{int(bdb.parse(r['invited_at']).timestamp())}:d>" for r in rows]
        chunks, cur = [], ""
        for ln in lines:
            if len(cur) + len(ln) + 1 > 1900:
                chunks.append(cur)
                cur = ""
            cur += ln + "\n"
        chunks.append(cur)
        await _say(interaction, f"**Invitados ({len(rows)})**\n" + chunks[0])
        for c in chunks[1:]:
            await _say(interaction, c)


def _forget_attempt(db_path: str, req_id: int) -> None:
    """Un nick que no existe (error de tipeo) no cuenta para el límite de 1 intento por hora."""
    from dbutil import connect
    conn = connect(db_path)
    try:
        conn.execute("DELETE FROM bnd_requests WHERE id=?", (req_id,))
    finally:
        conn.close()


def _approved_group(cog: "BoundersCog") -> app_commands.Group:
    """/approved list: va en los dos servidores (Bounders y el main), por eso no vive dentro del cog."""
    grp = app_commands.Group(name="approved", description="Gente de Smogg/Smogged con rol Approved en Bounders", guild_only=True)

    @grp.command(name="list", description="Approved de Smogg/Smogged: los que el bot no aprueba primero, de menos a más")
    @app_commands.describe(todos="true = también los que el bot sí aprueba (por defecto, solo los que no)")
    async def approved_list(interaction: discord.Interaction, todos: bool = False):
        await cog.approved_list(interaction, todos)

    return grp


async def setup_bounders(bot: commands.Bot, db_path: str, guild_id: int, main_guild_id: int, main_council_role_id: int) -> BoundersCog:
    cog = BoundersCog(bot, db_path, guild_id, main_guild_id, main_council_role_id)
    await bot.add_cog(cog, guilds=[discord.Object(id=guild_id)])
    bot.tree.add_command(_approved_group(cog), guilds=[discord.Object(id=guild_id), discord.Object(id=main_guild_id)])
    return cog
