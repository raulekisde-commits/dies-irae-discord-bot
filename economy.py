"""Wuju Coins — capa de Discord (comandos, paneles, permisos).

Toda la lógica de dinero vive en economy_db.py; acá solo se resuelven usuarios/roles,
se valida el contexto y se arman los Embeds.
"""
import asyncio
import os
import functools
import io
import json
import re
import traceback
import uuid
from datetime import datetime, timedelta, timezone
from typing import Callable, List, Optional, Tuple

import discord
from discord import app_commands
from discord.ext import commands, tasks

import audit_db
import economy_db as eco
import embo_db
import killboard_db as kb
from slashctx import SlashContext
from paging import PagedView, chunk
import stats_db
from names import clean as clean_name

NO_MENTIONS = discord.AllowedMentions.none()
EMBED_DESC_BUDGET = 3600          # margen bajo el límite de 4096 caracteres de la descripción
_MENTION_USER_RE = re.compile(r"^<@!?(\d{15,25})>$")
_MENTION_ROLE_RE = re.compile(r"^<@&(\d{15,25})>$")
_ID_RE = re.compile(r"^\d{15,25}$")


# ============================================================
# Helpers puros (probables sin Discord real)
# ============================================================
def chunk_lines(lines: List[str], budget: int = EMBED_DESC_BUDGET) -> List[str]:
    """Agrupa líneas en bloques que no superen `budget` caracteres. Nunca devuelve una lista vacía."""
    pages: List[str] = []
    current: List[str] = []
    size = 0
    for line in lines:
        extra = len(line) + 1
        if current and size + extra > budget:
            pages.append("\n".join(current))
            current, size = [], 0
        current.append(line)
        size += extra
    if current:
        pages.append("\n".join(current))
    return pages or [""]


def is_admin_member(member: discord.abc.User) -> bool:
    """Propietario del servidor o permiso nativo Administrator (se evalúa en cada ejecución)."""
    guild = getattr(member, "guild", None)
    if guild is None:
        return False
    if guild.owner_id == member.id:
        return True
    perms = getattr(member, "guild_permissions", None)
    return bool(perms and perms.administrator)


def guard(func):
    """Evita que un error inesperado muestre detalles técnicos al usuario."""
    @functools.wraps(func)
    async def wrapper(self, ctx, *args, **kwargs):
        try:
            return await func(self, ctx, *args, **kwargs)
        except Exception:
            traceback.print_exc()
            try:
                await ctx.reply(
                    "❌ Ocurrió un error inesperado. Revisá el estado con `!bal` antes de repetir la operación.",
                    mention_author=False, allowed_mentions=NO_MENTIONS,
                )
            except Exception:
                pass
    return wrapper


class ImportConfirmView(discord.ui.View):
    def __init__(self, cog: "EconomyCog", owner_id: int, matched, token: int):
        super().__init__(timeout=300.0)
        self.cog, self.owner_id, self.matched, self.token, self.done = cog, owner_id, matched, token, False
        ok = discord.ui.Button(label="Confirmar y cargar", style=discord.ButtonStyle.danger)
        no = discord.ui.Button(label="Cancelar", style=discord.ButtonStyle.secondary)
        ok.callback, no.callback = self._ok, self._no
        self.add_item(ok)
        self.add_item(no)

    async def interaction_check(self, interaction) -> bool:
        if interaction.user.id != self.owner_id or not is_admin_member(interaction.user):
            await interaction.response.send_message("Este mensaje no es tuyo.", ephemeral=True)
            return False
        return True

    async def _ok(self, interaction):
        if self.done:
            return await interaction.response.send_message("Ya fue procesado.", ephemeral=True)
        self.done = True
        self.stop()
        await interaction.response.edit_message(content="⏳ Cargando saldos…", view=None)
        applied, unchanged, repeated, failed = await self.cog.apply_import(self.owner_id, self.matched, self.token)
        msg = f"✅ Listo: **{applied}** saldo(s) ajustado(s)."
        if unchanged:
            msg += f" {unchanged} ya estaban en ese valor."
        if repeated:
            msg += f" {repeated} ya se habían procesado en esta ejecución."
        if failed:
            msg += f" ⚠️ {failed} fallaron; revisá con `!bal`."
        await interaction.edit_original_response(content=msg)

    async def _no(self, interaction):
        self.done = True
        self.stop()
        await interaction.response.edit_message(content="Cancelado. No se modificó ningún balance.", view=None)


class ConfirmActionView(discord.ui.View):
    """Confirmación para acciones destructivas: solo la persona que ejecutó el comando, una sola vez."""

    def __init__(self, owner_id: int, on_confirm: Callable, label: str = "Confirmar"):
        super().__init__(timeout=120.0)
        self.owner_id, self.on_confirm, self.done = owner_id, on_confirm, False
        ok = discord.ui.Button(label=label, style=discord.ButtonStyle.danger)
        no = discord.ui.Button(label="Cancelar", style=discord.ButtonStyle.secondary)
        ok.callback, no.callback = self._ok, self._no
        self.add_item(ok)
        self.add_item(no)

    async def interaction_check(self, interaction) -> bool:
        if interaction.user.id != self.owner_id or not is_admin_member(interaction.user):
            await interaction.response.send_message("Este mensaje no es tuyo.", ephemeral=True)
            return False
        return True

    async def _ok(self, interaction):
        if self.done:
            return await interaction.response.send_message("Ya fue procesado.", ephemeral=True)
        self.done = True
        self.stop()
        await self.on_confirm(interaction)

    async def _no(self, interaction):
        self.done = True
        self.stop()
        await interaction.response.edit_message(content="Cancelado. No se modificó nada.", view=None)


class GiveConfirmView(discord.ui.View):
    """Confirmación previa de /give-money: solo quien ejecutó el comando, una sola vez."""

    def __init__(self, owner_id: int, on_confirm: Callable):
        super().__init__(timeout=180.0)
        self.owner_id, self.on_confirm, self.done = owner_id, on_confirm, False
        ok = discord.ui.Button(label="Confirmar y enviar", style=discord.ButtonStyle.success)
        no = discord.ui.Button(label="Cancelar", style=discord.ButtonStyle.secondary)
        ok.callback, no.callback = self._ok, self._no
        self.add_item(ok)
        self.add_item(no)

    async def interaction_check(self, interaction) -> bool:
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("Este mensaje no es tuyo.", ephemeral=True)
            return False
        return True

    async def _ok(self, interaction):
        if self.done:
            return await interaction.response.send_message("Ya fue procesado.", ephemeral=True)
        self.done = True
        self.stop()
        await self.on_confirm(interaction)

    async def _no(self, interaction):
        self.done = True
        self.stop()
        await interaction.response.edit_message(content="Cancelado. No se movió nada.", view=None)


class EconomyCog(commands.Cog):
    def __init__(self, bot: commands.Bot, db_path: str, member_role_id: int, staff_role_id: Optional[int] = None,
                 guild_id: Optional[int] = None):
        self.bot = bot
        self.guild_id = guild_id
        self.db_path = db_path
        self.member_role_id = member_role_id
        self.staff_role_id = staff_role_id
        # roles que pueden usar el comando sin /eco perms-comando (además de los configurados y de los admins)
        # Los invitados (rol Invitado) tienen acceso a la economía (bal, top, give); el casino se les da con /eco perms-comando.
        self.guest_role_id = int(os.getenv("GUEST_ROLE_ID", "1565993695461777468"))
        self.default_roles = {"bal": {member_role_id, self.guest_role_id}, "top": {member_role_id, self.guest_role_id},
                              "stats": {member_role_id, self.guest_role_id}}
        self._emoji_raw: Optional[str] = None
        self._embo_emoji: Optional[str] = None
        self._log_lock = asyncio.Lock()
        self._csv_last: dict = {}

    # ---------------- ciclo de vida ----------------
    async def cog_load(self):
        await self._db(eco.init_schema)
        await self._db(embo_db.init_schema)
        self._emoji_raw = await self._db(eco.get_setting, "currency_emoji")
        self._embo_emoji = await self._db(eco.get_setting, "embo_emoji")
        self.retry_pending_logs.start()
        self.embo_daily_task.start()

    async def cog_unload(self):
        self.retry_pending_logs.cancel()
        self.embo_daily_task.cancel()

    async def _db(self, fn: Callable, *args, **kwargs):
        """Las consultas SQLite corren en un hilo para no bloquear al bot."""
        return await asyncio.to_thread(fn, self.db_path, *args, **kwargs)

    # ---------------- moneda ----------------
    def icon(self) -> Optional[str]:
        parsed = eco.parse_custom_emoji(self._emoji_raw or "")
        if not parsed:
            return None
        emoji = self.bot.get_emoji(parsed[1])
        return str(emoji) if emoji else None   # None => el emoji ya no está disponible

    @property
    def embo_icon(self) -> str:
        """Icono del embo: el configurado con /eco embo icono, o 🍾 por defecto."""
        return self._embo_emoji or embo_db.EMOJI

    def money(self, amount: int, signed: bool = False) -> str:
        text = eco.format_amount(amount)
        if signed and amount > 0:
            text = "+" + text
        icon = self.icon()
        return f"{icon} {text}" if icon else f"{text} {eco.CURRENCY_NAME}"

    def plain(self, amount: int, signed: bool = False) -> str:
        text = eco.format_amount(amount)
        return "+" + text if signed and amount > 0 else text

    # ---------------- resolución de usuarios / roles ----------------
    async def _ensure_members(self, guild: discord.Guild) -> bool:
        """Baja la lista completa de miembros si falta. False si no se pudo (la lista en memoria puede estar incompleta)."""
        if not guild.chunked:
            try:
                await guild.chunk(cache=True)
            except Exception:
                return False
        return True

    async def _member_by_id(self, guild: discord.Guild, user_id: int) -> Optional[discord.Member]:
        member = guild.get_member(user_id)
        if member is None:
            try:
                member = await guild.fetch_member(user_id)
            except Exception:
                member = None
        return member

    async def _resolve_member_strict(self, guild: discord.Guild, token: str) -> Optional[discord.Member]:
        """Solo mención o ID (para comandos que modifican dinero)."""
        token = token.strip()
        m = _MENTION_USER_RE.match(token)
        if m:
            return await self._member_by_id(guild, int(m.group(1)))
        if _ID_RE.match(token):
            return await self._member_by_id(guild, int(token))
        return None

    async def _resolve_member_flexible(self, guild: discord.Guild, text: str) -> Tuple[Optional[discord.Member], Optional[str]]:
        """Mención, ID o nombre EXACTO (sin coincidencias parciales). Devuelve (miembro, mensaje_de_error)."""
        text = text.strip()
        member = await self._resolve_member_strict(guild, text)
        if member is not None:
            return member, None
        if _MENTION_USER_RE.match(text) or _ID_RE.match(text):
            return None, "No encontré a ese usuario en el servidor."

        await self._ensure_members(guild)
        query = text.casefold()
        found = {}
        for m in guild.members:
            for name in (m.name, m.display_name, m.nick, getattr(m, "global_name", None)):
                if name and name.casefold() == query:
                    found[m.id] = m
                    break
        if len(found) == 1:
            return next(iter(found.values())), None
        if len(found) > 1:
            sample = ", ".join(f"{m.display_name} (`{m.id}`)" for m in list(found.values())[:5])
            return None, f"Hay varios usuarios con ese nombre: {sample}. Usá una mención o el ID para indicar a quién te referís."
        return None, f"No encontré a ningún miembro llamado **{discord.utils.escape_markdown(text)}**. Probá con una mención o con su ID."

    # ---------------- autorización ----------------
    async def _authorize(self, ctx: commands.Context, command: str) -> bool:
        member = ctx.author
        if ctx.guild is None or not isinstance(member, discord.Member):
            return False
        configured_channel = await self._db(eco.get_command_channel, command)
        db_roles = await self._db(eco.get_command_roles, command)
        allowed = set(db_roles) | self.default_roles.get(command, set())
        result = eco.authorize(
            command=command,
            is_admin=is_admin_member(member),
            member_role_ids={r.id for r in member.roles},
            allowed_role_ids=allowed,
            channel_id=ctx.channel.id,
            configured_channel_id=configured_channel,
        )
        if not result.ok:
            await ctx.reply(f"❌ {result.reason}", mention_author=False, allowed_mentions=NO_MENTIONS)
        return result.ok

    async def slash_authorize(self, interaction: discord.Interaction, command: str) -> bool:
        """Misma regla que _authorize (roles por defecto + /eco perms-comando, canal de /eco perms-canal) pero para comandos slash."""
        member = interaction.user
        if interaction.guild is None or not isinstance(member, discord.Member):
            await self._ephemeral(interaction, "❌ Este comando solo se usa dentro del servidor.")
            return False
        configured_channel = await self._db(eco.get_command_channel, command)
        allowed = set(await self._db(eco.get_command_roles, command)) | self.default_roles.get(command, set())
        result = eco.authorize(command=command, is_admin=is_admin_member(member), member_role_ids={r.id for r in member.roles},
                               allowed_role_ids=allowed, channel_id=interaction.channel_id or 0, configured_channel_id=configured_channel)
        if not result.ok:
            await self._ephemeral(interaction, f"❌ {result.reason}")
        return result.ok

    async def _require_admin(self, interaction: discord.Interaction) -> bool:
        member = interaction.user
        if interaction.guild is None or not isinstance(member, discord.Member) or not is_admin_member(member):
            await self._ephemeral(interaction, "❌ Este comando es solo para el propietario del servidor o administradores.")
            return False
        return True

    async def has_command_permission(self, member, command: str, *, staff_ok: bool = False) -> bool:
        """Administrador/propietario, o un rol otorgado con /eco perms-comando (y, si staff_ok, el rol Staff)."""
        if not isinstance(member, discord.Member):
            return False
        if is_admin_member(member):
            return True
        role_ids = {r.id for r in member.roles}
        if staff_ok and self.staff_role_id and self.staff_role_id in role_ids:
            return True
        granted = await self._db(eco.get_command_roles, command)
        return bool(role_ids & set(granted))

    @staticmethod
    async def _ephemeral(interaction: discord.Interaction, content: str):
        try:
            if interaction.response.is_done():
                await interaction.followup.send(content, ephemeral=True, allowed_mentions=NO_MENTIONS)
            else:
                await interaction.response.send_message(content, ephemeral=True, allowed_mentions=NO_MENTIONS)
        except Exception:
            pass

    # ---------------- paneles ----------------
    def build_pages(self, op: eco.OperationResult, *, detail: bool) -> List[discord.Embed]:
        """Embeds de una operación. detail=True => versión de auditoría (balances e IDs)."""
        is_add = op.kind == "add"
        verb = "agregado" if is_add else "retirado"
        color = discord.Color.green() if is_add else discord.Color.red()
        title = ("➕ Wuju Coins agregados" if is_add else "➖ Wuju Coins retirados")
        if detail:
            title = "🧾 " + title
        created = datetime.fromisoformat(op.created_at)
        short_id = op.op_id[:8]

        if op.scope == "user":
            mv = op.movements[0]
            emb = discord.Embed(title=title, color=color, timestamp=created)
            emb.add_field(name="Ejecutado por", value=f"<@{op.actor_id}>", inline=True)
            emb.add_field(name="Destinatario", value=f"<@{mv.user_id}>", inline=True)
            emb.add_field(name=f"Cantidad {verb}", value=f"**{self.money(op.per_user_amount)}**", inline=False)
            if op.reason:
                emb.add_field(name="Motivo", value=op.reason[:1000], inline=False)
            emb.add_field(name="Balance anterior", value=self.money(mv.before), inline=True)
            emb.add_field(name="Balance nuevo", value=f"**{self.money(mv.after)}**", inline=True)
            if detail:
                emb.add_field(name="IDs", value=f"```actor: {op.actor_id}\ndestinatario: {mv.user_id}```", inline=False)
            emb.set_footer(text=f"Operación {short_id}")
            return [emb]

        # operación por rol
        lines = []
        for i, mv in enumerate(op.movements, start=1):
            line = f"`{i}.` <@{mv.user_id}> · **{self.plain(mv.delta, signed=True)}**"
            if detail:
                line += f" ({eco.format_amount(mv.before)} → {eco.format_amount(mv.after)})"
            lines.append(line)
        pages = chunk_lines(lines)

        embeds: List[discord.Embed] = []
        total_pages = len(pages)
        for idx, body in enumerate(pages):
            emb = discord.Embed(
                title=title if idx == 0 else f"{title} (cont.)",
                description=body, color=color, timestamp=created,
            )
            if idx == 0:
                emb.add_field(name="Rol", value=f"<@&{op.role_id}>", inline=True)
                emb.add_field(name=f"Por miembro", value=self.money(op.per_user_amount), inline=True)
                emb.add_field(name="Destinatarios", value=str(len(op.movements)), inline=True)
                emb.add_field(name=f"Total {verb}", value=f"**{self.money(op.total_amount)}**", inline=True)
                emb.add_field(name="Ejecutado por", value=f"<@{op.actor_id}>", inline=True)
                emb.add_field(name="Estado", value="✅ Completada", inline=True)
                if op.reason:
                    emb.add_field(name="Motivo", value=op.reason[:1000], inline=False)
                if detail:
                    emb.add_field(name="IDs", value=f"```actor: {op.actor_id}\nrol: {op.role_id}```", inline=False)
            emb.set_footer(text=f"Operación {short_id} · Página {idx + 1}/{total_pages}")
            embeds.append(emb)
        return embeds

    # ---------------- registro de auditoría ----------------
    async def _get_log_channel(self) -> Optional[discord.abc.Messageable]:
        raw = await self._db(eco.get_setting, "log_channel_id")
        if not raw:
            return None
        channel_id = int(raw)
        channel = self.bot.get_channel(channel_id)
        if channel is None:
            try:
                channel = await self.bot.fetch_channel(channel_id)
            except Exception:
                return None
        return channel if hasattr(channel, "send") else None

    async def publish_log(self, op_id: str) -> bool:
        """Publica (o continúa publicando) el registro de una operación YA confirmada.

        Nunca vuelve a aplicar la operación: solo envía los Embeds que faltan, recordando en la base
        de datos cuántas páginas ya salieron.
        """
        async with self._log_lock:
            op = await self._db(eco.get_operation, op_id)
            if op is None or op.log_status == "sent":
                return True
            channel = await self._get_log_channel()
            if channel is None:
                return False
            pages = self.build_pages(op, detail=True)
            for i in range(op.log_pages_sent, len(pages)):
                try:
                    await channel.send(embed=pages[i], allowed_mentions=NO_MENTIONS)
                except Exception as exc:
                    print(f"⚠️ No pude publicar el registro económico {op_id[:8]} (página {i + 1}): {exc!r}")
                    await self._db(eco.set_log_progress, op_id, i, False, True)
                    return False
                await self._db(eco.set_log_progress, op_id, i + 1, i + 1 == len(pages))
            return True

    @tasks.loop(minutes=2)
    async def retry_pending_logs(self):
        try:
            for op_id in await self._db(eco.pending_log_operations):
                if not await self.publish_log(op_id):
                    break   # sin canal o con error: se reintenta en el próximo ciclo
        except Exception:
            traceback.print_exc()

    @retry_pending_logs.before_loop
    async def _before_retry(self):
        await self.bot.wait_until_ready()

    # ============================================================
    # Comandos de prefijo
    # ============================================================
    async def _bal_values(self, target):
        """Las consultas de `!bal` (las mismas para el embed y para la tarjeta PNG)."""
        balance = await self._db(eco.get_balance, target.id)
        lifetime = await self._db(eco.get_lifetime_deposits, target.id)
        embo = await self._db(embo_db.get_balance, target.id)
        gamble = await self._db(stats_db.get_user_stats, target.id)
        return balance, lifetime, embo, gamble

    async def bal_embed(self, target, values=None) -> discord.Embed:
        """El mismo panel de `!bal` (se reutiliza en los tickets de cambio de moneda)."""
        balance, lifetime, embo, gamble = values or await self._bal_values(target)
        color = discord.Color.green() if balance > 0 else (discord.Color.red() if balance < 0 else discord.Color.light_grey())
        emb = discord.Embed(title=eco.CURRENCY_NAME, color=color)
        emb.description = f"{target.mention}\n\n**Balance actual**\n# {self.money(balance)}"
        emb.add_field(name="📈 Balance histórico", value=self.money(lifetime), inline=False)
        emb.add_field(name=f"{self.embo_icon} Balance Energías Embotelladas", value=f"{eco.format_amount(embo)} embo", inline=False)
        emb.add_field(name="🎲 Total apostado", value=self.money(gamble.wagered), inline=True)
        # Mismos números que los paneles «Top ganado» / «Top perdido» de /panel apuestas (ganado − perdido): positivo o negativo.
        net = gamble.net
        emb.add_field(name="🏆 Total ganado apostando", value=self.money(net, signed=True) if net > 0 else self.money(0), inline=True)
        emb.add_field(name="📉 Total perdido apostando", value=self.money(net) if net < 0 else self.money(0), inline=True)
        try:
            emb.set_thumbnail(url=target.display_avatar.url)
        except Exception:
            pass
        emb.set_footer(text=eco.CURRENCY_NAME)
        return emb

    @commands.command(name="bal")
    @guard
    async def bal(self, ctx: commands.Context, *, objetivo: str = ""):
        if ctx.guild is None:
            return
        if not await self._authorize(ctx, "bal"):
            return

        if objetivo.strip():
            target, error = await self._resolve_member_flexible(ctx.guild, objetivo)
            if target is None:
                return await ctx.reply(f"❌ {error}", mention_author=False, allowed_mentions=NO_MENTIONS)
        else:
            target = ctx.author

        inter = getattr(ctx, "interaction", None)               # /bal: dibujar puede pasar los 3 s que da Discord
        if inter is not None and not inter.response.is_done():
            try:
                await inter.response.defer(thinking=True)
            except Exception:
                pass
        values = await self._bal_values(target)
        png = await self._bal_card(target, values)
        if png is not None:
            return await ctx.send(content=f"<@{target.id}>", file=discord.File(io.BytesIO(png), filename="wuju.png"),
                                  allowed_mentions=NO_MENTIONS)
        emb = await self.bal_embed(target, values)
        await ctx.send(embed=emb, allowed_mentions=NO_MENTIONS)   # público, sin respuestas efímeras

    async def _bal_card(self, target, values) -> Optional[bytes]:
        """Tarjeta PNG de `!bal` (walletcard.py, caché y semáforo de statscard). None si no se puede: va el embed."""
        try:
            import walletcard
            import statscard
            from killboards import guild_rank
        except Exception:
            traceback.print_exc()
            return None
        balance, lifetime, embo, gamble = values
        net = gamble.net                                       # mismos números que el embed (ganado/perdido = neto)
        data = {"name": getattr(target, "display_name", str(target.id)), "currency": eco.CURRENCY_NAME, "rank": guild_rank(target),
                "guild": statscard.member_guild(target),
                "balance": balance, "lifetime": lifetime, "embo": embo, "wagered": gamble.wagered,
                "won": net if net > 0 else 0, "lost": net if net < 0 else 0}
        try:
            asset = target.display_avatar.replace(size=statscard.AVATAR_SIZE, format="png")
            avatar_url, loader = str(asset.url), asset.read
        except Exception:
            avatar_url, loader = "", None
        try:
            return await statscard.render_async(data, avatar_url, loader, renderer=walletcard.render, ns=walletcard.NS)
        except Exception:
            traceback.print_exc()
            return None

    @commands.command(name="top")
    @guard
    async def top(self, ctx: commands.Context):
        if ctx.guild is None:
            return
        if not await self._authorize(ctx, "top"):
            return
        await self._ensure_members(ctx.guild)
        balances = await self._db(eco.get_all_balances)
        eligible = [m.id for m in ctx.guild.members if not m.bot]
        ranking = eco.rank_top(balances, eligible, limit=len(eligible) or 1)
        page_size = 10
        groups = chunk(ranking, page_size)
        pages = len(groups)
        medals = {1: "🥇", 2: "🥈", 3: "🥉"}
        names = {m.id: clean_name(m.display_name) for m in ctx.guild.members}

        def build(page: int) -> discord.Embed:
            rows = groups[page]
            title = f"🏆 Top 10 — {eco.CURRENCY_NAME}" if page == 0 else f"🏆 Puestos {rows[0][0]}–{rows[-1][0]} — {eco.CURRENCY_NAME}"
            emb = discord.Embed(title=title, color=discord.Color.gold())
            if not rows:
                emb.description = "Todavía no hay usuarios para mostrar."
            else:
                emb.description = "\n".join(
                    f"{medals.get(pos, f'`{pos}.`')} {names.get(uid) or f'Usuario {uid}'} — **{self.money(bal)}**" for pos, uid, bal in rows)
            emb.set_footer(text=f"{eco.CURRENCY_NAME} · Página {page + 1}/{pages}" if pages > 1 else eco.CURRENCY_NAME)
            return emb

        if pages > 1:
            view = PagedView([build(i) for i in range(pages)], owner_id=ctx.author.id)
            await ctx.send(embed=build(0), view=view, allowed_mentions=NO_MENTIONS)
        else:
            await ctx.send(embed=build(0), allowed_mentions=NO_MENTIONS)

    # ---------------- addmoney / remove-money ----------------
    async def _parse_amount_or_reply(self, ctx: commands.Context, text: str) -> Optional[int]:
        try:
            return eco.parse_amount_short(text)
        except eco.AmountError as exc:
            await ctx.reply(f"❌ {exc}", mention_author=False, allowed_mentions=NO_MENTIONS)
            return None

    async def _reason_or_reply(self, ctx: commands.Context, tokens: List[str], default: str) -> Optional[str]:
        try:
            return eco.reason_from_tokens(tokens, default)
        except eco.AmountError as exc:
            await ctx.reply(f"❌ {exc}", mention_author=False, allowed_mentions=NO_MENTIONS)
            return None

    async def _apply_and_report(self, ctx: commands.Context, *, kind: str, user_ids: List[int],
                                amount: int, role_id: Optional[int], reason: Optional[str] = None):
        try:
            op = await self._db(
                eco.apply_operation, kind=kind, actor_id=ctx.author.id, user_ids=user_ids, amount=amount,
                request_key=f"msg:{ctx.message.id}", role_id=role_id, reason=reason,
            )
        except OverflowError:
            return await ctx.reply("❌ El balance resultante superaría el límite permitido. No se modificó nada.",
                                   mention_author=False, allowed_mentions=NO_MENTIONS)
        except Exception:
            traceback.print_exc()
            return await ctx.reply("❌ No se pudo completar la operación. No se modificó ningún balance.",
                                   mention_author=False, allowed_mentions=NO_MENTIONS)

        if not op.created:
            return await ctx.reply("ℹ️ Esta solicitud ya había sido procesada; no se repitió.",
                                   mention_author=False, allowed_mentions=NO_MENTIONS)

        pages = self.build_pages(op, detail=False)
        await ctx.reply(embed=pages[0], mention_author=False, allowed_mentions=NO_MENTIONS)
        for extra in pages[1:]:
            await ctx.send(embed=extra, allowed_mentions=NO_MENTIONS)

        # El registro se publica DESPUÉS de confirmar en la base de datos; si falla, se reintenta solo
        # (sin volver a aplicar el dinero).
        try:
            await self.publish_log(op.op_id)
        except Exception:
            traceback.print_exc()

    @commands.command(name="addmoney")
    @guard
    async def addmoney(self, ctx: commands.Context, *, args: str = ""):
        if ctx.guild is None:
            return
        if not await self._authorize(ctx, "addmoney"):
            return
        tokens = args.split(None, 2)          # usuario, cantidad y motivo opcional (varias palabras)
        if len(tokens) < 2:
            return await ctx.reply("Uso: `!addmoney @Usuario cantidad [motivo]` (ej: `!addmoney @Jugador 150.000 recompensa evento`)",
                                   mention_author=False, allowed_mentions=NO_MENTIONS)
        member = await self._resolve_member_strict(ctx.guild, tokens[0])
        if member is None:
            return await ctx.reply("❌ Indicá al usuario con una mención o su ID.", mention_author=False, allowed_mentions=NO_MENTIONS)
        if member.bot:
            return await ctx.reply("❌ No se puede operar sobre bots.", mention_author=False, allowed_mentions=NO_MENTIONS)
        amount = await self._parse_amount_or_reply(ctx, tokens[1])
        if amount is None:
            return
        reason = await self._reason_or_reply(ctx, tokens, eco.REASON_ADD_DEFAULT)
        if reason is None:
            return
        await self._apply_and_report(ctx, kind="add", user_ids=[member.id], amount=amount, role_id=None, reason=reason)

    async def _role_members(self, guild: discord.Guild, role: discord.Role) -> Optional[List[discord.Member]]:
        """Miembros del rol sin bots, o None si no se pudo bajar la lista completa."""
        if not await self._ensure_members(guild):
            return None
        return sorted((m for m in role.members if not m.bot), key=lambda m: m.id)

    async def _role_operation(self, ctx: commands.Context, kind: str, role: discord.Role, amount: int, reason: Optional[str] = None):
        members = await self._role_members(ctx.guild, role)
        if members is None:
            return await ctx.reply("❌ Discord no me dio la lista completa de miembros. No se modificó ningún balance: probá de nuevo en un rato.",
                                   mention_author=False, allowed_mentions=NO_MENTIONS)
        if not members:
            return await ctx.reply(f"❌ El rol {role.mention} no tiene miembros elegibles (los bots no cuentan). No se modificó ningún balance.",
                                   mention_author=False, allowed_mentions=NO_MENTIONS)
        await self._apply_and_report(ctx, kind=kind, user_ids=[m.id for m in members], amount=amount, role_id=role.id, reason=reason)

    @commands.command(name="addmoney-role")
    @guard
    async def addmoney_role(self, ctx: commands.Context, *, args: str = ""):
        if ctx.guild is None:
            return
        if not await self._authorize(ctx, "addmoney-role"):
            return
        tokens = args.split(None, 2)
        m = _MENTION_ROLE_RE.match(tokens[0]) if len(tokens) >= 2 else None
        if not m:
            return await ctx.reply("Uso: `!addmoney-role @Rol cantidad [motivo]` (la cantidad es para **cada** miembro).",
                                   mention_author=False, allowed_mentions=NO_MENTIONS)
        role = ctx.guild.get_role(int(m.group(1)))
        if role is None:
            return await ctx.reply("❌ No encontré ese rol.", mention_author=False, allowed_mentions=NO_MENTIONS)
        amount = await self._parse_amount_or_reply(ctx, tokens[1])
        if amount is None:
            return
        reason = await self._reason_or_reply(ctx, tokens, eco.REASON_ADD_DEFAULT)
        if reason is None:
            return
        await self._role_operation(ctx, "add", role, amount, reason)

    @commands.command(name="remove-money")
    @guard
    async def remove_money(self, ctx: commands.Context, *, args: str = ""):
        if ctx.guild is None:
            return
        if not await self._authorize(ctx, "remove-money"):
            return
        tokens = args.split(None, 2)
        if len(tokens) < 2:
            return await ctx.reply("Uso: `!remove-money @Usuario cantidad [motivo]` o `!remove-money @Rol cantidad [motivo]`",
                                   mention_author=False, allowed_mentions=NO_MENTIONS)
        target_token = tokens[0]
        role: Optional[discord.Role] = None
        rm = _MENTION_ROLE_RE.match(target_token)
        if rm:
            role = ctx.guild.get_role(int(rm.group(1)))
            if role is None:
                return await ctx.reply("❌ No encontré ese rol.", mention_author=False, allowed_mentions=NO_MENTIONS)
        elif _ID_RE.match(target_token) and ctx.guild.get_role(int(target_token)) is not None:
            role = ctx.guild.get_role(int(target_token))
        amount = await self._parse_amount_or_reply(ctx, tokens[1])
        if amount is None:
            return
        reason = await self._reason_or_reply(ctx, tokens, eco.REASON_REMOVE_DEFAULT)
        if reason is None:
            return
        if role is not None:
            return await self._role_operation(ctx, "remove", role, amount, reason)

        member = await self._resolve_member_strict(ctx.guild, target_token)
        if member is None:
            return await ctx.reply("❌ Indicá a la persona o al rol con una mención (o ID).", mention_author=False, allowed_mentions=NO_MENTIONS)
        if member.bot:
            return await ctx.reply("❌ No se puede operar sobre bots.", mention_author=False, allowed_mentions=NO_MENTIONS)
        await self._apply_and_report(ctx, kind="remove", user_ids=[member.id], amount=amount, role_id=None, reason=reason)

    # ============================================================
    # Versiones slash de los comandos con "!" (misma lógica, mismos permisos y canales)
    # ============================================================
    @app_commands.command(name="bal", description="Mirá tu balance de Wuju Coins (o el de otra persona)")
    @app_commands.describe(usuario="Persona (opcional)")
    @app_commands.guild_only()
    async def bal_slash(self, interaction: discord.Interaction, usuario: Optional[discord.Member] = None):
        await self.bal.callback(self, SlashContext(interaction), objetivo=usuario.mention if usuario else "")

    # Ordenadas por categoría (Discord admite 25 como máximo): combate, asistencia, equipo, economía y casino.
    TOP_CHOICES = ([app_commands.Choice(name="💰 Wuju Coins (por defecto)", value="wuju")]
                   + [app_commands.Choice(name=kb.TOP_KEYS[k][0], value=k)
                      for k in ("kills", "deaths", "assists", "kda", "damage", "death_fame", "first5", "attendance", "skips")]
                   + [app_commands.Choice(name="⚔ Rol secundario: los que menos juegan su main", value="rolsec"),
                      app_commands.Choice(name="💣 Bombs: por KDA de la bomb", value="bomb")]
                   + [app_commands.Choice(name=kb.TOP_KEYS[k][0], value=k) for k in ("avg_ip", "max_ip", "min_ip")]
                   + [app_commands.Choice(name="🗡️ Arma: los que más la jugaron (completá `arma`)", value="arma"),
                      app_commands.Choice(name="🍾 Embo: mayor deuda", value="embo"),
                      app_commands.Choice(name="🃏 Wujupón: los que más ganaron", value="wujupon"),
                      app_commands.Choice(name="🔆 Foco donado", value="foco"),
                      app_commands.Choice(name="🔮 Cores reportados", value="core"),
                      app_commands.Choice(name="🌀 Vortex reportados", value="vortex"),
                      app_commands.Choice(name="🎰 Wujupón dado por /core, /vortex y /arania", value="orbspins"),
                      app_commands.Choice(name="🎲 Winrate (dados y coinflip)", value="winrate"),
                      app_commands.Choice(name="🔥 Rachas de coinflip", value="racha")])

    async def _top_arma_autocomplete(self, interaction: discord.Interaction, current: str) -> List[app_commands.Choice[str]]:
        other = self.bot.get_cog("KillboardCog")
        return await other.arma_autocomplete(interaction, current) if other is not None else []

    @app_commands.command(name="top", description="Todos los tops: Wuju Coins, combate, asistencia, IP, armas, economía y casino")
    @app_commands.describe(tipo="Qué top ver (si no elegís, el de Wuju Coins)", arma="Solo para el top de arma: escribí parte del nombre")
    @app_commands.choices(tipo=TOP_CHOICES)
    @app_commands.autocomplete(arma=_top_arma_autocomplete)
    @app_commands.guild_only()
    async def top_slash(self, interaction: discord.Interaction, tipo: Optional[app_commands.Choice[str]] = None,
                        arma: Optional[str] = None):
        key = getattr(tipo, "value", tipo) or "wuju"
        if key == "wuju":
            return await self.top.callback(self, SlashContext(interaction))
        if not await self.slash_authorize(interaction, "top"):
            return
        if key in kb.TOP_KEYS:
            other = self.bot.get_cog("KillboardCog")
            if other is None:
                return await self._ephemeral(interaction, "❌ Los rankings de killboards no están disponibles ahora.")
            return await other.send_ranking(interaction, key)
        if key == "winrate":
            other = self.bot.get_cog("GamesCog")
            if other is None:
                return await self._ephemeral(interaction, "❌ El ranking de winrate no está disponible ahora.")
            return await other.topwinrate.callback(other, SlashContext(interaction))
        if key == "racha":
            other = self.bot.get_cog("GamesCog")
            if other is None:
                return await self._ephemeral(interaction, "❌ El ranking de rachas no está disponible ahora.")
            return await other.send_top_rachas(SlashContext(interaction))
        if key == "arma":
            other = self.bot.get_cog("KillboardCog")
            if other is None:
                return await self._ephemeral(interaction, "❌ Los rankings de killboards no están disponibles ahora.")
            return await other.send_weapon_top(interaction, arma)
        if key == "embo":
            return await self.send_top_embo_debt(interaction)
        if key == "wujupon":
            return await self.send_top_wujupon(interaction)
        if key == "foco":
            return await self.send_top_foco(interaction)
        if key in ("core", "vortex"):
            return await self.send_top_orbs(interaction, key)
        if key == "orbspins":
            return await self.send_orb_spins(interaction)
        if key == "rolsec":
            other = self.bot.get_cog("MainRoleCog")
            if other is None:
                return await self._ephemeral(interaction, "❌ El top de rol secundario no está disponible ahora.")
            return await other.send_top(interaction)
        if key == "bomb":
            other = self.bot.get_cog("BombsCog")
            if other is None:
                return await self._ephemeral(interaction, "❌ El top de bombs no está disponible ahora.")
            return await other.send_top(interaction)
        await self._ephemeral(interaction, "❌ Tipo de top desconocido.")

    async def send_top_embo_debt(self, interaction: discord.Interaction):
        """`/top embo`: quién debe más embo (balance negativo), de a 10 por página."""
        from paging import PagedView, chunk
        rows = await self._db(embo_db.debtors)
        total = sum(b for _u, b in rows)
        pages = chunk(list(enumerate(rows, start=1)), 10)
        embeds = []
        for n, page in enumerate(pages, start=1):
            emb = discord.Embed(title=f"{self.embo_icon} Top embo — mayor deuda", color=discord.Color.red(),
                                description="\n".join(f"`{i}.` <@{u}> — **-{eco.format_amount(-b)}** embo" for i, (u, b) in page)
                                or "✅ Nadie debe embo.")
            if rows:
                emb.set_footer(text=f"{len(rows)} con deuda · total -{eco.format_amount(-total)} embo"
                                    + (f" · Página {n}/{len(pages)}" if len(pages) > 1 else ""))
            embeds.append(emb)
        if len(embeds) > 1:
            view = PagedView(embeds, owner_id=interaction.user.id)
            await interaction.response.send_message(embed=embeds[0], view=view, allowed_mentions=NO_MENTIONS)
            try:
                view.message = await interaction.original_response()
            except Exception:
                pass
        else:
            await interaction.response.send_message(embed=embeds[0], allowed_mentions=NO_MENTIONS)

    async def send_top_wujupon(self, interaction: discord.Interaction):
        """`/top wujupon`: quién más ganó con Wujupón (Wuju neto + silver entregado), de a 10 por página."""
        import wujupon_db as wdb
        f = eco.format_amount
        rows = await self._db(wdb.top_winners)
        pages = chunk(list(enumerate(rows, start=1)), 10)
        embeds = []
        for n, page in enumerate(pages, start=1):
            emb = discord.Embed(title="🃏 Top Wujupón — los que más ganaron", color=discord.Color.gold(),
                                description="\n".join(f"`{i}.` <@{w.user_id}> — **{f(w.total)}** "
                                                      f"(Wuju {f(w.wuju)} · Silver {f(w.silver)} · {w.pulls} tiradas)" for i, w in page)
                                or "Todavía nadie ganó nada con Wujupón.")
            emb.set_footer(text="Wuju neto (premios − cartas malas) + silver entregado"
                                + (f" · Página {n}/{len(pages)}" if len(pages) > 1 else ""))
            embeds.append(emb)
        if not embeds:
            embeds = [discord.Embed(title="🃏 Top Wujupón — los que más ganaron", color=discord.Color.gold(),
                                    description="Todavía nadie ganó nada con Wujupón.")]
        if len(embeds) > 1:
            view = PagedView(embeds, owner_id=interaction.user.id)
            await interaction.response.send_message(embed=embeds[0], view=view, allowed_mentions=NO_MENTIONS)
            try:
                view.message = await interaction.original_response()
            except Exception:
                pass
        else:
            await interaction.response.send_message(embed=embeds[0], allowed_mentions=NO_MENTIONS)

    async def _send_paged_top(self, interaction: discord.Interaction, title: str, lines: List[str], empty: str,
                              color: discord.Color, footer: str = ""):
        """Top en embeds de a 10 líneas, con páginas si hace falta."""
        pages = chunk(lines, 10) or [[]]
        embeds = []
        for n, page in enumerate(pages, start=1):
            emb = discord.Embed(title=title, color=color, description="\n".join(page) or empty)
            foot = footer + (f" · Página {n}/{len(pages)}" if len(pages) > 1 else "")
            if foot.strip(" ·"):
                emb.set_footer(text=foot.strip(" ·"))
            embeds.append(emb)
        if len(embeds) > 1:
            view = PagedView(embeds, owner_id=interaction.user.id)
            await interaction.response.send_message(embed=embeds[0], view=view, allowed_mentions=NO_MENTIONS)
            try:
                view.message = await interaction.original_response()
            except Exception:
                pass
        else:
            await interaction.response.send_message(embed=embeds[0], allowed_mentions=NO_MENTIONS)

    async def send_top_foco(self, interaction: discord.Interaction):
        """`/top foco`: quién donó más foco (tickets de Foco Donor cerrados como exitosos)."""
        import foco_db
        rows = await self._db(foco_db.top)
        lines = [f"`{i}.` <@{u}> — **{foco_db.fmt_short(t)}** en {n} donación" + ("" if n == 1 else "es")
                 for i, (u, t, n) in enumerate(rows, start=1)]
        total = sum(t for _u, t, _n in rows)
        await self._send_paged_top(interaction, "🔆 Top foco donado", lines, "Todavía nadie donó foco.", discord.Color.gold(),
                                   f"{len(rows)} donante(s) · total {foco_db.fmt_short(total)}" if rows else "")

    async def send_top_orbs(self, interaction: discord.Interaction, kind: str):
        """`/top core` y `/top vortex`: quién reportó más orbes aprobados o repartidos, con el detalle por rareza."""
        import cores_db as odb
        rows = await self._db(odb.top, kind)
        lines = [f"`{i}.` <@{u}> — **{t}** · " + " ".join(f"{odb.RARITY_EMOJI[r]} {c[r]}" for r in odb.RARITIES if c.get(r))
                 for i, (u, t, c) in enumerate(rows, start=1)]
        label = odb.KIND_LABEL[kind]
        await self._send_paged_top(interaction, f"{'🔮' if kind == 'core' else '🌀'} Top {label.lower()} reportados", lines,
                                   f"Todavía nadie reportó un {label.lower()} aprobado.", discord.Color.purple(),
                                   f"Aprobados o repartidos · total {sum(t for _u, t, _c in rows)}" if rows else "")

    async def send_orb_spins(self, interaction: discord.Interaction):
        """`/top orbspins`: cuántas tiradas de Wujupón se dieron por /core, /vortex y /arania."""
        import cores_db as odb
        data = await self._db(odb.spins_by_kind)
        emoji = {"core": "🔮", "vortex": "🌀", "arania": "🕷️", "dragones": "🐉"}
        lines = [f"{emoji.get(k, '•')} **/{k}** — **{t}** tirada(s) · {n} reporte(s)" for k, (n, t) in data.items()]
        total = sum(t for _n, t in data.values())
        await self._send_paged_top(interaction, "🎰 Wujupón dado por comando", lines, "Todavía no se dio nada.",
                                   discord.Color.gold(), f"Aprobados o repartidos · total {total} tirada(s)")

    eco_g = app_commands.Group(name="eco", description="Administración de Wuju Coins y permisos económicos", guild_only=True)

    @eco_g.command(name="addmoney", description="Agrega Wuju Coins a una persona")
    @app_commands.describe(usuario="Persona que recibe", cantidad="Cantidad (ej: 150.000)", motivo="Motivo (opcional)")
    async def addmoney_slash(self, interaction: discord.Interaction, usuario: discord.Member, cantidad: str, motivo: Optional[str] = None):
        await self.addmoney.callback(self, SlashContext(interaction), args=f"{usuario.mention} {cantidad} {motivo or ''}".strip())

    @eco_g.command(name="addmoney-role", description="Agrega Wuju Coins a CADA miembro de un rol")
    @app_commands.describe(rol="Rol", cantidad="Cantidad para cada miembro", motivo="Motivo (opcional)")
    async def addmoney_role_slash(self, interaction: discord.Interaction, rol: discord.Role, cantidad: str, motivo: Optional[str] = None):
        await self.addmoney_role.callback(self, SlashContext(interaction), args=f"{rol.mention} {cantidad} {motivo or ''}".strip())

    @eco_g.command(name="remove-money", description="Retira Wuju Coins a una persona o a un rol")
    @app_commands.describe(cantidad="Cantidad a retirar", usuario="Persona (o usá rol)", rol="Rol (o usá usuario)", motivo="Motivo (opcional)")
    async def remove_money_slash(self, interaction: discord.Interaction, cantidad: str, usuario: Optional[discord.Member] = None,
                                 rol: Optional[discord.Role] = None, motivo: Optional[str] = None):
        if (usuario is None) == (rol is None):
            return await self._ephemeral(interaction, "❌ Indicá una persona **o** un rol (uno solo de los dos).")
        target = usuario.mention if usuario is not None else rol.mention
        await self.remove_money.callback(self, SlashContext(interaction), args=f"{target} {cantidad} {motivo or ''}".strip())

    # ============================================================
    # Comandos slash de administración
    # ============================================================
    @eco_g.command(name="config-moneda", description="(Admin) Configura el emoji de Wuju Coins")
    @app_commands.describe(icono="Emoji personalizado del servidor (ej: :wuju:). Escribí 'quitar' para borrarlo.")
    async def config_moneda(self, interaction: discord.Interaction, icono: str):
        if not await self._require_admin(interaction):
            return
        value = icono.strip()
        if value.casefold() in ("quitar", "borrar", "reset", "ninguno"):
            await self._db(eco.set_setting, "currency_emoji", None)
            self._emoji_raw = None
            return await self._ephemeral(interaction, f"✅ Icono eliminado. Se mostrará «{eco.CURRENCY_NAME}».")
        parsed = eco.parse_custom_emoji(value)
        if parsed is None:
            return await self._ephemeral(
                interaction,
                "❌ Tiene que ser un emoji **personalizado** de Discord (al escribir `:` elegilo de la lista para que quede como `<:nombre:id>`)."
            )
        raw, emoji_id = parsed
        emoji = self.bot.get_emoji(emoji_id)
        if emoji is None:
            return await self._ephemeral(interaction, "❌ No puedo usar ese emoji: tiene que pertenecer a un servidor donde esté el bot.")
        await self._db(eco.set_setting, "currency_emoji", raw)
        self._emoji_raw = raw
        await self._ephemeral(interaction, f"✅ Icono de {eco.CURRENCY_NAME} actualizado: {emoji}")

    async def registro_bal(self, interaction: discord.Interaction, canal: discord.TextChannel):
        if not await self._require_admin(interaction):
            return
        me = interaction.guild.me
        perms = canal.permissions_for(me)
        if not (perms.view_channel and perms.send_messages and perms.embed_links):
            return await self._ephemeral(interaction, f"❌ No tengo permisos para escribir embeds en {canal.mention}.")
        await self._db(eco.set_setting, "log_channel_id", str(canal.id))
        await self._ephemeral(interaction, f"✅ Los movimientos económicos se publicarán en {canal.mention}. "
                                           "Si había registros pendientes se publicarán en unos minutos.")

    @eco_g.command(name="bal-reintentar-registro", description="(Admin) Reintenta publicar registros económicos pendientes")
    async def registro_reintentar(self, interaction: discord.Interaction):
        if not await self._require_admin(interaction):
            return
        await interaction.response.defer(ephemeral=True)
        pending = await self._db(eco.pending_log_operations, 100)
        done = 0
        for op_id in pending:
            if await self.publish_log(op_id):
                done += 1
        await interaction.followup.send(f"✅ Registros publicados: {done}/{len(pending)}.", ephemeral=True)

    @staticmethod
    def _cmd_label(command: str) -> str:
        if command == "1v1":
            return "`/casino 1v1`"
        if command == "embo":
            return "`/eco embo`"
        if command in eco.GAME_COMMANDS or command in eco.ECON_COMMANDS:
            return f"`/{command}` y `!{command}`"
        return f"`/{command}`" if command in ("verhistorial", "apuesta", "apuestas", "eco-stats", "give-money", "stats") else f"`!{command}`"

    @eco_g.command(name="perms-canal", description="(Admin) Habilita un comando en ESTE canal; si ya estaba habilitado acá, lo deshabilita")
    @app_commands.describe(comando="Comando a habilitar en este canal (si ya está acá, se deshabilita)")
    @app_commands.choices(comando=[app_commands.Choice(name=c, value=c) for c in eco.CHANNEL_COMMANDS])
    async def perms_canal(self, interaction: discord.Interaction, comando: app_commands.Choice[str]):
        if not await self._require_admin(interaction):
            return
        current = await self._db(eco.get_command_channel, comando.value)
        if current == interaction.channel_id:
            await self._db(eco.clear_command_channel, comando.value)
            if comando.value in eco.DEFAULT_ANY_CHANNEL:
                return await self._ephemeral(interaction, f"✅ {self._cmd_label(comando.value)} vuelve a funcionar en **cualquier canal**.")
            return await self._ephemeral(
                interaction,
                f"🚫 {self._cmd_label(comando.value)} quedó **deshabilitado** (ya no funciona en <#{interaction.channel_id}> ni en ningún otro canal). "
                f"Volvé a usar `/eco perms-canal` en el canal que quieras para habilitarlo de nuevo.")
        await self._db(eco.set_command_channel, comando.value, interaction.channel_id)
        await self._ephemeral(interaction, f"✅ {self._cmd_label(comando.value)} ahora solo funciona en <#{interaction.channel_id}>.")

    @eco_g.command(name="perms-comando", description="(Admin) Otorga o revoca a un rol el uso de un comando económico")
    @app_commands.describe(rol="Rol", comando="Comando económico", accion="Otorgar (por defecto) o revocar")
    @app_commands.choices(
        comando=[app_commands.Choice(name=c, value=c) for c in eco.GRANTABLE_COMMANDS],
        accion=[app_commands.Choice(name="Otorgar", value="otorgar"), app_commands.Choice(name="Revocar", value="revocar")],
    )
    async def perms_comando(self, interaction: discord.Interaction, rol: discord.Role,
                            comando: app_commands.Choice[str], accion: Optional[app_commands.Choice[str]] = None):
        if not await self._require_admin(interaction):
            return
        revoke = accion is not None and accion.value == "revocar"
        if revoke:
            changed = await self._db(eco.revoke_command_role, comando.value, rol.id)
            msg = (f"✅ {rol.mention} ya no puede usar {self._cmd_label(comando.value)}." if changed
                   else f"ℹ️ {rol.mention} no tenía permiso para {self._cmd_label(comando.value)}.")
        else:
            changed = await self._db(eco.grant_command_role, comando.value, rol.id)
            msg = (f"✅ {rol.mention} ahora puede usar {self._cmd_label(comando.value)}." if changed
                   else f"ℹ️ {rol.mention} ya tenía permiso para {self._cmd_label(comando.value)}.")
        await self._ephemeral(interaction, msg)

    @eco_g.command(name="perms-ver", description="(Admin) Muestra roles y canales configurados de los comandos económicos")
    async def perms_ver(self, interaction: discord.Interaction):
        if not await self._require_admin(interaction):
            return
        overview = await self._db(eco.get_permissions_overview)
        log_raw = await self._db(eco.get_setting, "log_channel_id")
        lines = []
        for cmd in eco.ECON_COMMANDS:
            info = overview[cmd]
            roles = set(info["roles"]) | self.default_roles.get(cmd, set())
            roles_txt = ", ".join(f"<@&{r}>" for r in sorted(roles)) or "solo administradores"
            if cmd in eco.ANY_CHANNEL_COMMANDS:
                chan_txt = "cualquier canal"
            else:
                chan_txt = f"<#{info['channel']}>" if info["channel"] else "⚠️ sin canal (deshabilitado)"
            lines.append(f"**!{cmd}** — canal: {chan_txt} — roles: {roles_txt}")
        for extra in eco.EXTRA_PERMISSION_COMMANDS:
            roles = set(await self._db(eco.get_command_roles, extra))
            roles_txt = ", ".join(f"<@&{r}>" for r in sorted(roles)) or "solo administradores" + (" y Staff" if extra in ("verhistorial", "eco-stats") else "")
            if extra in eco.DEFAULT_ANY_CHANNEL:
                chan = await self._db(eco.get_command_channel, extra)
                chan_txt = f"<#{chan}>" if chan else "cualquier canal"
                roles = roles | self.default_roles.get(extra, set())
                roles_txt = ", ".join(f"<@&{r}>" for r in sorted(roles)) or "solo administradores"
            elif extra in eco.GAME_COMMANDS:
                chan = await self._db(eco.get_command_channel, extra)
                chan_txt = f"<#{chan}>" if chan else "⚠️ sin canal (deshabilitado)"
            else:
                chan_txt = "cualquier canal"
            lines.append(f"**{'/' + extra}** — canal: {chan_txt} — roles: {roles_txt}")
        lines.append(f"\n**Registro:** {f'<#{log_raw}>' if log_raw else '⚠️ sin configurar'}")
        icon = self.icon()
        lines.append(f"**Icono:** {icon if icon else f'{eco.CURRENCY_NAME} (sin emoji)'}")
        await self._ephemeral(interaction, "\n".join(lines))


    # ============================================================
    # Importación única de saldos (admin)
    # ============================================================
    def _match_nickname(self, guild: discord.Guild, name: str):
        """Coincidencia EXACTA (sin distinguir mayúsculas) con el nombre de usuario de Discord o su nombre visible global.
        No se usan los apodos del servidor."""
        key = " ".join(name.split()).casefold()
        found = {}
        for m in guild.members:
            if m.bot:
                continue
            for candidate in (m.name, getattr(m, "global_name", None)):
                if candidate and " ".join(candidate.split()).casefold() == key:
                    found[m.id] = m
                    break
        return list(found.values())

    @eco_g.command(name="importar-bal", description="(Admin) Deja el saldo de cada persona EXACTAMENTE en el valor del archivo (nombre;cantidad)")
    @app_commands.describe(archivo="Archivo .txt o .csv con líneas `nombre_de_discord;saldo` (ej: juan123;5000)")
    async def importar_bal(self, interaction: discord.Interaction, archivo: discord.Attachment):
        if not await self._require_admin(interaction):
            return
        try:
            await interaction.response.defer(ephemeral=True)
            if archivo.size > 256 * 1024:
                return await self._ephemeral(interaction, "❌ El archivo es demasiado grande (máximo 256 KB).")
            raw = await archivo.read()
            text = raw.decode("utf-8-sig", errors="replace")
            try:
                entries, errors = eco.parse_import_text(text)
            except eco.AmountError as exc:
                return await self._ephemeral(interaction, f"❌ {exc}")
            await self._ensure_members(interaction.guild)

            matched, not_found, ambiguous, seen = [], [], [], {}
            for line, name, amount in entries:
                users = self._match_nickname(interaction.guild, name)
                if len(users) == 1:
                    uid = users[0].id
                    if uid in seen:
                        errors.append((line, name, f"Repetido (ya estaba en la línea {seen[uid]}); se ignora."))
                        continue
                    seen[uid] = line
                    matched.append((users[0], amount))
                elif not users:
                    not_found.append((line, name, amount))
                else:
                    ambiguous.append((line, name, amount, len(users)))

            report = None
            if not_found or ambiguous or errors:
                parts = [f"# Personas NO encontradas: {len(not_found)}. Corregí los nombres y volvé a importar este mismo archivo",
                         "# (las líneas que empiezan con # se ignoran)."]
                parts += [f"{name};{amount}" for _, name, amount in not_found] or ["# (ninguna)"]
                if ambiguous:
                    parts += ["", "# --- Nombres con más de una coincidencia (usá el nombre de usuario exacto) ---"]
                    parts += [f"# línea {l}: {n};{a} — {c} personas" for l, n, a, c in ambiguous]
                if errors:
                    parts += ["", "# --- Otras líneas con problemas ---"]
                    parts += [f"# línea {l}: {t[:60]} — {m}" for l, t, m in errors]
                report = "\n".join(parts) + "\n"

            def attach():
                return discord.File(io.BytesIO(report.encode("utf-8")), filename="no_encontrados.txt") if report else None

            def problems_summary() -> str:
                lines = []
                if not_found:
                    shown = ", ".join(f"**{n}**" for _, n, _ in not_found[:10])
                    lines.append(f"🔎 **{len(not_found)} no encontrado(s):** {shown}" + (" …" if len(not_found) > 10 else ""))
                if ambiguous:
                    lines.append(f"👥 {len(ambiguous)} con más de una coincidencia")
                if errors:
                    lines.append(f"⚠️ {len(errors)} línea(s) con formato inválido o repetidas")
                lines.append("📎 La lista completa va en el archivo adjunto `no_encontrados.txt`.")
                return "\n".join(lines)

            if not matched:
                body = "❌ No pude vincular a nadie. No se modificó ningún balance."
                if report:
                    body += "\n" + problems_summary()
                kwargs = {"file": attach()} if report else {}
                return await interaction.followup.send(body[:1900], ephemeral=True, allowed_mentions=NO_MENTIONS, **kwargs)

            current = await self._db(eco.get_all_balances)
            changing = sum(1 for m, a in matched if current.get(m.id, 0) != a)
            preview = [f"{m.mention}: {self.plain(current.get(m.id, 0))} → **{self.plain(a)}**" for m, a in matched[:10]]
            if len(matched) > 10:
                preview.append(f"… y {len(matched) - 10} más")
            body = (f"**Vista previa** — el saldo de **{len(matched)}** persona(s) quedará **exactamente** en el valor del archivo "
                    f"({changing} cambian, {len(matched) - changing} ya estaban igual).\n" + "\n".join(preview))
            if report:
                body += "\n\n" + problems_summary() + "\nEsas líneas NO se cargarán."
            body += "\n\nSi está bien, tocá **Confirmar**. Es seguro repetirlo con el mismo archivo: el saldo queda igual."
            view = ImportConfirmView(self, interaction.user.id, matched, interaction.id)
            kwargs = {"file": attach()} if report else {}
            await interaction.followup.send(body[:1950], view=view, ephemeral=True, allowed_mentions=NO_MENTIONS, **kwargs)
        except Exception:
            traceback.print_exc()
            await self._ephemeral(interaction, "❌ No pude procesar el archivo.")

    async def apply_import(self, actor_id: int, matched, token: int) -> Tuple[int, int, int, int]:
        """Deja cada saldo en el valor pedido (operación propia e idempotente por persona).
        Devuelve (ajustadas, sin_cambio, repetidas, fallidas)."""
        applied = unchanged = repeated = failed = 0
        for member, target in matched:
            try:
                status, _, _ = await self._db(eco.set_balance, user_id=member.id, target=target, actor_id=actor_id,
                                              request_key=f"import:{token}:{member.id}", reason=eco.IMPORT_REASON)
                if status == "applied":
                    applied += 1
                elif status == "unchanged":
                    unchanged += 1
                else:
                    repeated += 1
            except Exception:
                traceback.print_exc()
                failed += 1
        return applied, unchanged, repeated, failed

    # ============================================================
    # Salida del servidor, /eco set-balance, /eco historico-bal, /eco eco-stats
    # ============================================================
    async def _audit_note(self, embed: discord.Embed):
        """Aviso en el canal de registro (mejor esfuerzo: si falla no afecta a la operación ya confirmada)."""
        try:
            channel = await self._get_log_channel()
            if channel is not None:
                await channel.send(embed=embed, allowed_mentions=NO_MENTIONS)
        except Exception as exc:
            print(f"⚠️ No pude publicar el aviso en el registro económico: {exc!r}")

    @commands.Cog.listener()
    async def on_member_remove(self, member):
        """Cuando alguien sale (o lo echan/banean) su balance vuelve a 0 (una deuda se conserva). Queda anotado en su historial."""
        try:
            if getattr(member, "bot", False):
                return
            if self.guild_id and getattr(getattr(member, "guild", None), "id", self.guild_id) != self.guild_id:
                return
            actor = self.bot.user.id if getattr(self.bot, "user", None) else 0
            status, before = "debt", await self._db(eco.get_balance, member.id)
            if before >= 0:
                status, before, _ = await self._db(
                    eco.set_balance, user_id=member.id, target=0, actor_id=actor,
                    request_key=f"leave:{member.id}:{uuid.uuid4().hex}", reason="Salió del servidor", mov_type="balance_reset")
            try:                                  # además de la plata, se reinician sus estadísticas (tops y winrate)
                await self._db(stats_db.reset_user, member.id)
            except Exception:
                traceback.print_exc()
            if status == "applied":
                emb = discord.Embed(title="🚪 Balance restablecido por salida del servidor", color=discord.Color.orange())
                emb.add_field(name="Usuario", value=f"<@{member.id}> (`{member.id}`)", inline=True)
                emb.add_field(name="Balance anterior", value=self.money(before), inline=True)
                await self._audit_note(emb)
        except Exception:
            traceback.print_exc()

    @eco_g.command(name="set-balance", description="(Admin) Deja el balance de una persona EXACTAMENTE en el número indicado")
    @app_commands.describe(usuario="Persona", cantidad="Nuevo balance (admite 0 y negativos, ej: 5,000)")
    async def set_balance_cmd(self, interaction: discord.Interaction, usuario: discord.Member, cantidad: str):
        try:
            member = interaction.user
            if interaction.guild is None or not is_admin_member(member):   # solo propietario/Administrator: no es delegable
                return await self._ephemeral(interaction, "❌ Este comando es solo para el propietario del servidor o administradores.")
            if usuario.bot:
                return await self._ephemeral(interaction, "❌ No se puede operar sobre bots.")
            try:
                target = eco.parse_balance_value(cantidad)
            except eco.AmountError as exc:
                return await self._ephemeral(interaction, f"❌ {exc}")
            try:
                status, before, after = await self._db(
                    eco.set_balance, user_id=usuario.id, target=target, actor_id=member.id,
                    request_key=f"setbal:{interaction.id}", reason=f"Balance fijado por {member.display_name}")
            except OverflowError:
                return await self._ephemeral(interaction, "❌ El número supera el límite permitido.")
            if status == "unchanged":
                return await self._ephemeral(interaction, f"ℹ️ {usuario.mention} ya tenía exactamente {self.money(before)}. No se cambió nada.")
            await self._ephemeral(interaction, f"✅ Balance de {usuario.mention} fijado en **{self.money(after)}** (antes: {self.money(before)}).")
            emb = discord.Embed(title="🧾 Balance fijado", color=discord.Color.blurple())
            emb.add_field(name="Ejecutado por", value=member.mention, inline=True)
            emb.add_field(name="Usuario", value=usuario.mention, inline=True)
            emb.add_field(name="Antes → Ahora", value=f"{self.money(before)} → **{self.money(after)}**", inline=False)
            await self._audit_note(emb)
        except Exception:
            traceback.print_exc()
            await self._ephemeral(interaction, "❌ No se pudo completar la operación. No se modificó el balance.")

    @eco_g.command(name="embo-pagar", description="(Admin) Cobra en Wuju Coins el embo negativo de todos (precio por unidad) y les deja el embo en 0")
    @app_commands.describe(precio="Wuju Coins por cada unidad de embo (ej: 5,000)")
    async def embo_pagar_cmd(self, interaction: discord.Interaction, precio: str):
        try:
            member = interaction.user
            if interaction.guild is None or not is_admin_member(member):   # solo propietario/Administrator: no es delegable
                return await self._ephemeral(interaction, "❌ Este comando es solo para el propietario del servidor o administradores.")
            try:
                price = eco.parse_amount(precio)
            except eco.AmountError as exc:
                return await self._ephemeral(interaction, f"❌ {exc}")
            await interaction.response.defer(ephemeral=True)
            try:
                rows = await self._db(eco.pay_embo_debts, price=price, actor_id=member.id,
                                      request_key=f"embopay:{interaction.id}", reason="Pago de embo")
            except OverflowError:
                return await self._ephemeral(interaction, "❌ El monto supera el límite permitido. No se cobró nada.")
            if not rows:
                return await self._ephemeral(interaction, "ℹ️ Nadie tiene embo en negativo. No se cobró nada.")
            units = sum(r[1] for r in rows)
            total = sum(r[2] for r in rows)
            lines = [f"<@{uid}>: {eco.format_amount(u)} embo → −{self.money(c)} (queda {self.money(a)})" for uid, u, c, a in rows]
            detail = "\n".join(lines)
            await self._ephemeral(interaction, f"✅ Pago de embo: **{len(rows)}** personas · **{eco.format_amount(units)}** embo × "
                                               f"{self.money(price)} = **{self.money(total)}** cobrados. El embo de todos quedó en 0.")
            emb = discord.Embed(title=f"{self.embo_icon} Pago de embo", color=discord.Color.teal())
            emb.add_field(name="Ejecutado por", value=member.mention, inline=True)
            emb.add_field(name="Precio por unidad", value=self.money(price), inline=True)
            emb.add_field(name="Total", value=f"{len(rows)} personas · {eco.format_amount(units)} embo · {self.money(total)}", inline=False)
            emb.description = detail if len(detail) <= 4000 else detail[:3990] + "\n…"
            await self._audit_note(emb)
        except Exception:
            traceback.print_exc()
            await self._ephemeral(interaction, "❌ No se pudo completar la operación. No se cobró nada.")

    embo_g = app_commands.Group(name="embo", description="Balance de embo (embotelladas)", parent=eco_g)

    async def _embo_op(self, interaction: discord.Interaction, mode: str, usuario: discord.Member, cantidad: str,
                       motivo: Optional[str]):
        try:
            member = interaction.user
            if interaction.guild is None or not await self.has_command_permission(member, "embo"):
                return await self._ephemeral(interaction, "❌ No tenés permiso para administrar el balance de embo "
                                                          "(administradores o un rol con `/eco perms-comando comando:embo`).")
            if usuario.bot:
                return await self._ephemeral(interaction, "❌ No se puede operar sobre bots.")
            try:
                amount = eco.parse_amount(cantidad) if mode != "set" else eco.parse_balance_value(cantidad)
            except eco.AmountError as exc:
                return await self._ephemeral(interaction, f"❌ {exc}")
            reason = eco.clean_reason(motivo, {"add": "Embo agregado", "remove": "Embo retirado", "set": "Embo fijado"}[mode])
            try:
                ch = await self._db(embo_db.apply, user_id=usuario.id, mode=mode, amount=amount, actor_id=member.id,
                                    request_key=f"embo:{interaction.id}", reason=f"{reason} · por {member.display_name}")
            except embo_db.EmboError as exc:
                return await self._ephemeral(interaction, f"❌ {exc}")
            verb = {"add": "Agregado", "remove": "Retirado", "set": "Fijado"}[mode]
            await self._ephemeral(interaction, f"✅ {verb}. Balance de embo de {usuario.mention}: "
                                               f"**{eco.format_amount(ch.before)} → {eco.format_amount(ch.after)}**.")
            emb = discord.Embed(title=f"{self.embo_icon} Embo · {verb.lower()}", color=discord.Color.teal())
            emb.add_field(name="Ejecutado por", value=member.mention, inline=True)
            emb.add_field(name="Usuario", value=usuario.mention, inline=True)
            emb.add_field(name="Antes → Ahora", value=f"{eco.format_amount(ch.before)} → **{eco.format_amount(ch.after)}**", inline=False)
            emb.add_field(name="Motivo", value=reason[:1000], inline=False)
            await self._audit_note(emb)
        except Exception:
            traceback.print_exc()
            await self._ephemeral(interaction, "❌ No se pudo completar la operación. No se modificó el balance de embo.")

    @embo_g.command(name="add", description="Suma embo a una persona")
    @app_commands.describe(usuario="Persona", cantidad="Cantidad de embo", motivo="Motivo (opcional)")
    async def embo_add(self, interaction: discord.Interaction, usuario: discord.Member, cantidad: str, motivo: Optional[str] = None):
        await self._embo_op(interaction, "add", usuario, cantidad, motivo)

    @embo_g.command(name="remove", description="Resta embo a una persona (puede quedar en negativo)")
    @app_commands.describe(usuario="Persona", cantidad="Cantidad de embo", motivo="Motivo (opcional)")
    async def embo_remove(self, interaction: discord.Interaction, usuario: discord.Member, cantidad: str, motivo: Optional[str] = None):
        await self._embo_op(interaction, "remove", usuario, cantidad, motivo)

    @embo_g.command(name="set", description="Deja el balance de embo de una persona EXACTAMENTE en el número indicado")
    @app_commands.describe(usuario="Persona", cantidad="Nuevo balance de embo (puede ser negativo)", motivo="Motivo (opcional)")
    async def embo_set(self, interaction: discord.Interaction, usuario: discord.Member, cantidad: str, motivo: Optional[str] = None):
        await self._embo_op(interaction, "set", usuario, cantidad, motivo)

    EMBO_HISTORY_LIMIT = 100

    @embo_g.command(name="historial", description="Historial de movimientos de embo (tuyo; staff: de otra persona o de todos)")
    @app_commands.describe(usuario="(Staff) Persona cuyo historial querés ver",
                           todos="(Staff) true: últimos movimientos de embo de todos")
    async def embo_historial(self, interaction: discord.Interaction, usuario: Optional[discord.Member] = None,
                             todos: Optional[bool] = False):
        try:
            member = interaction.user
            if interaction.guild is None or not isinstance(member, discord.Member):
                return await self._ephemeral(interaction, "❌ Usá este comando dentro del servidor.")
            target = usuario or member
            if (todos or target.id != member.id) and not await self.has_command_permission(member, "embo", staff_ok=True):
                return await self._ephemeral(interaction, "❌ Solo el staff puede ver el historial de embo de otra persona o de todos.")

            def when_txt(created_at: str) -> str:
                when = datetime.fromisoformat(created_at)
                if when.tzinfo is None:
                    when = when.replace(tzinfo=timezone.utc)
                return f"<t:{int(when.timestamp())}:f>"

            def short(reason: str) -> str:
                return reason if len(reason) <= 70 else reason[:67] + "…"

            def signed(n: int) -> str:
                return ("+" if n >= 0 else "-") + eco.format_amount(abs(n))

            if todos:
                rows = await self._db(embo_db.history_all, self.EMBO_HISTORY_LIMIT)
                title = f"{self.embo_icon} Historial de embo — todos"
                lines = [f"{when_txt(d)} · <@{u}> · `{signed(delta)}` · {short(r)} · saldo: `{signed(after)}`"
                         for d, u, delta, after, r in rows]
            else:
                rows = await self._db(embo_db.history, target.id, self.EMBO_HISTORY_LIMIT)
                title = f"{self.embo_icon} " + ("Tu historial de embo" if target.id == member.id else f"Historial de embo de {target.display_name}")
                lines = [f"{when_txt(d)} · `{signed(delta)}` · {short(r)} · saldo: `{signed(after)}`"
                         for d, delta, after, _k, r in rows]
            if not lines:
                return await self._ephemeral(interaction, "ℹ️ No hay movimientos de embo.")
            pages = chunk(lines, 10)
            embeds = []
            for n, page in enumerate(pages, start=1):
                emb = discord.Embed(title=title, description="\n".join(page)[:4000], color=discord.Color.teal())
                emb.set_footer(text=f"Últimos {len(lines)} movimientos · del más reciente al más antiguo"
                                    + (f" · Página {n}/{len(pages)}" if len(pages) > 1 else ""))
                embeds.append(emb)
            if len(embeds) > 1:
                view = PagedView(embeds, owner_id=member.id)
                await interaction.response.send_message(embed=embeds[0], view=view, ephemeral=True, allowed_mentions=NO_MENTIONS)
                try:
                    view.message = await interaction.original_response()
                except Exception:
                    pass
            else:
                await interaction.response.send_message(embed=embeds[0], ephemeral=True, allowed_mentions=NO_MENTIONS)
        except Exception:
            traceback.print_exc()
            await self._ephemeral(interaction, "❌ No pude obtener el historial de embo en este momento.")

    @embo_g.command(name="icono", description="(Admin) Cambia el icono del embo (emoji del servidor o común). 'quitar' vuelve a 🍾")
    @app_commands.describe(icono="Emoji (ej: :embo: o 🍾). Escribí 'quitar' para volver al de siempre.")
    async def embo_icono(self, interaction: discord.Interaction, icono: str):
        if not await self._require_admin(interaction):
            return
        value = icono.strip()
        if value.casefold() in ("quitar", "borrar", "reset", "ninguno"):
            await self._db(eco.set_setting, "embo_emoji", None)
            self._embo_emoji = None
            return await self._ephemeral(interaction, f"✅ Icono del embo restablecido: {embo_db.EMOJI}")
        parsed = eco.parse_custom_emoji(value)
        if parsed is not None:
            raw, emoji_id = parsed
            if self.bot.get_emoji(emoji_id) is None:
                return await self._ephemeral(interaction, "❌ No puedo usar ese emoji: tiene que pertenecer a un servidor donde esté el bot.")
        elif not value or len(value) > 8 or any(ch.isalnum() or ch in "<>:@#" for ch in value):
            return await self._ephemeral(interaction, "❌ Tiene que ser un emoji: uno del servidor (elegilo de la lista al escribir `:`) "
                                                      "o uno común como 🍾.")
        else:
            raw = value
        await self._db(eco.set_setting, "embo_emoji", raw)
        self._embo_emoji = raw
        await self._ephemeral(interaction, f"✅ Icono del embo actualizado: {raw}")

    # ---------- importar movimientos del log de embotelladas ----------
    EMBO_TASK_PREFIX = "embo:dia:"
    EMBO_FILE_MAX = 5_000_000

    async def _embo_name_map(self) -> dict:
        import registration_db as rdb
        return {r.char_name.casefold(): r.discord_id for r in await self._db(rdb.all_registrations)}

    async def _embo_import(self, interaction: discord.Interaction, archivo: discord.Attachment, *, kind: str,
                           only_day: Optional[str], title: str, before_day: Optional[str] = None,
                           extra: Optional[dict] = None):
        """Lee el archivo, carga los movimientos y responde (privado) con el resumen y los jugadores no encontrados.
        `extra`: {nombre: archivo} con otros logs (ej. el de Smogged) que se cargan junto con el principal."""
        files = {"principal": archivo, **(extra or {})}
        if any((getattr(f, "size", 0) or 0) > self.EMBO_FILE_MAX for f in files.values()):
            return await self._ephemeral(interaction, "❌ El archivo es demasiado grande (máx. 5 MB).")
        await interaction.response.defer(ephemeral=True)
        movements = []
        read = set()
        for label, f in files.items():
            where = "" if label == "principal" else f" de {label}"
            try:
                data = await f.read()
                if data in read:
                    return await self._ephemeral(interaction, f"❌ El log{where} es el mismo archivo que otro de los adjuntos. No se cargó nada.")
                read.add(data)
                parsed = embo_db.parse_movements(data)
                for m in parsed:
                    m.src = label
                movements += parsed
            except embo_db.EmboError as exc:
                return await self._ephemeral(interaction, f"❌ Log{where}: {exc}")
            except Exception:
                traceback.print_exc()
                return await self._ephemeral(interaction, f"❌ No pude leer el archivo{where}.")
        if not movements:
            return await self._ephemeral(interaction, "❌ No encontré movimientos en el archivo.")
        # una fila igual en Smogg y en Smogged son dos movimientos (cada guild tiene su log); el mismo log entero en los
        # dos adjuntos, no
        by_src: dict = {}
        for m in movements:
            by_src.setdefault(m.src, []).append(m)
        if len(by_src) > 1 and any(embo_db.same_rows(by_src.get("principal", []), v) for k, v in by_src.items() if k != "principal"):
            return await self._ephemeral(interaction, "❌ El log de Smogged tiene exactamente las mismas filas que el de Smogg: "
                                                      "parece el mismo log subido dos veces. No se cargó nada.")
        skip_days = None
        if before_day:                                                # sin fecha: se saltean los días que ya estaban cargados
            # por guild: que Smogg tenga cargado un día no saltea el log de Smogged de ese día. Lo que trajo el recolector
            # (import_web) no cuenta: puede ser parte del día, y las claves son las mismas, así que no se duplica.
            file_days = {m.day for m in movements if m.day < before_day}
            legacy = await asyncio.to_thread(self._done_embo_days, file_days)
            skip_days = (await self._db(embo_db.loaded_guild_days, file_days, ("import_web",))
                         | {(t, d) for d in legacy for t in embo_db.GUILD_TAGS})
        try:
            res = await self._db(embo_db.import_movements, movements, await self._embo_name_map(), actor_id=interaction.user.id,
                                 kind=kind, only_day=only_day, before_day=before_day, skip_days=skip_days)
        except embo_db.EmboError as exc:
            return await self._ephemeral(interaction, f"❌ {exc} No se cargó nada.")
        if kind == "import_dia":                                       # esos días ya no se piden en el encargo
            try:
                await self._db(embo_db.add_windows, self._embo_loaded_windows(files, by_src, only_day, before_day))
            except Exception:
                traceback.print_exc()
        day_txt = f" del **{only_day[8:10]}/{only_day[5:7]}/{only_day[:4]}** (UTC)" if only_day else ""
        lines = [f"{self.embo_icon} **{title}**{day_txt}",
                 f"• Movimientos{' de ese día' if only_day else ''}: **{res.rows}** · cargados ahora: **{res.applied}** · "
                 f"ya estaban cargados: **{res.duplicates}** · jugadores: **{len(res.users)}**"]
        if only_day:
            lines.append(f"• Filas de otros días ignoradas: **{res.skipped_days}**")
        elif before_day:
            dd = lambda ds: ", ".join(f"{d[8:10]}/{d[5:7]}" for d in sorted(ds)) or "ninguno"
            lines.append(f"• Días que faltaban (cargados ahora): **{dd(res.days)}**")
            lines.append(f"• Ya estaban cargados (salteados): **{dd(res.already_days)}**")
            lines.append(f"• Filas de hoy ignoradas: **{res.skipped_days}** (se cargan con el log de mañana)")
        if res.not_found:
            nf = sorted(res.not_found.items(), key=lambda kv: kv[0].casefold())
            lines.append(f"\n**❌ Jugadores no encontrados ({len(nf)})** — no tienen personaje registrado con ese nick, no se les cargó nada:")
            lines += [f"• {discord.utils.escape_markdown(n)} · {c} mov. · {eco.format_amount(t) if t >= 0 else '-' + eco.format_amount(-t)} embo"
                      for n, (c, t) in nf]
        else:
            lines.append("✅ Todos los jugadores con movimientos están registrados.")
        text = "\n".join(lines)
        if len(text) <= 1900:
            await self._ephemeral(interaction, text)
        else:
            head = "\n".join(lines[:3]) + f"\n\n**❌ Jugadores no encontrados: {len(res.not_found)}** (lista completa en el archivo)."
            body = "\n".join(f"{n}\t{c}\t{t}" for n, (c, t) in sorted(res.not_found.items(), key=lambda kv: kv[0].casefold()))
            await interaction.followup.send(head, ephemeral=True, allowed_mentions=NO_MENTIONS,
                                            file=discord.File(io.BytesIO(("Jugador\tMovimientos\tTotal\n" + body).encode("utf-8")),
                                                              filename="embo_no_encontrados.tsv"))
        emb = discord.Embed(title=f"{self.embo_icon} Embo · {title.lower()}", color=discord.Color.teal())
        emb.add_field(name="Ejecutado por", value=interaction.user.mention, inline=True)
        if only_day:
            emb.add_field(name="Día", value=only_day, inline=True)
        emb.add_field(name="Resultado", value=f"{res.applied} cargados · {res.duplicates} repetidos · {len(res.users)} jugadores · "
                                              f"{len(res.not_found)} no encontrados", inline=False)
        await self._audit_note(emb)
        done_days = [only_day] if only_day else (sorted(res.days) if before_day else [])
        enc = self.bot.get_cog("EncargosCog") if done_days else None
        for d in done_days if enc is not None else []:
            try:
                await enc.complete_by_source(f"{self.EMBO_TASK_PREFIX}{d}", interaction.user.id)
            except Exception:
                traceback.print_exc()
        if kind == "import_dia":
            await self.close_covered_embo_tasks(interaction.user.id)

    @staticmethod
    def _embo_loaded_windows(files: dict, by_src: dict, only_day: Optional[str], before_day: Optional[str]) -> list:
        """Días que quedan completos después de /eco embo cargar-dia, como tramos (guild_tag, desde, hasta, origen).
        Con fecha: ese día de las dos guilds. Sin fecha: por guild, los días anteriores a hoy con filas de esa guild; si el
        log de una guild vino vacío, los días del otro log (igual que antes, cuando el encargo del día se cerraba)."""
        nd = lambda d: (datetime.fromisoformat(d) + timedelta(days=1)).date().isoformat()
        win = lambda t, d: (t, f"{d} 00:00:00", f"{nd(d)} 00:00:00", "discord")
        if only_day:
            return [win(t, only_day) for t in embo_db.GUILD_TAGS]
        if not before_day:
            return []
        rows = [m for ms in by_src.values() for m in ms if m.day < before_day]
        all_days = {m.day for m in rows}
        out = []
        for label in files:
            tag = "smogged" if label == "Smogged" else ""
            mine = [m for m in by_src.get(label, []) if m.day < before_day]
            by_tag: dict = {}
            for m in mine:
                by_tag.setdefault(m.guild_tag, set()).add(m.day)
            if not mine:
                by_tag = {tag: all_days}
            for t, ds in by_tag.items():
                out += [win(t, d) for d in ds if t in embo_db.GUILD_TAGS]
        return out

    @embo_g.command(name="importar-historico", description="(Admin) Carga al balance de embo todos los movimientos de un archivo")
    @app_commands.describe(archivo="CSV con Fecha y hora / Jugador / Motivo / Cantidad (o Date / Player / Reason / Amount)")
    async def embo_import_history(self, interaction: discord.Interaction, archivo: discord.Attachment):
        if not is_admin_member(interaction.user):
            return await self._ephemeral(interaction, "❌ Solo el dueño del servidor o un administrador puede importar el histórico de embo.")
        await self._embo_import(interaction, archivo, kind="import", only_day=None, title="Histórico importado")

    @staticmethod
    def _parse_day(text: str, today: datetime) -> Optional[str]:
        t = (text or "").strip()
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
            try:
                return datetime.strptime(t, fmt).date().isoformat()
            except ValueError:
                pass
        try:
            d = datetime.strptime(f"{t}/{today.year}", "%d/%m/%Y")
            if d.date() > today.date():
                d = d.replace(year=today.year - 1)
            return d.date().isoformat()
        except ValueError:
            return None

    def _done_embo_days(self, days) -> set:
        """De los días dados, los que tienen el encargo diario de embo terminado."""
        days = sorted(set(days))
        if not days:
            return set()
        import dbutil
        conn = dbutil.connect(self.db_path)
        try:
            q = ",".join("?" * len(days))
            rows = conn.execute(f"SELECT source FROM tasks WHERE status = 'done' AND source IN ({q})",
                                [self.EMBO_TASK_PREFIX + d for d in days]).fetchall()
            return {r["source"][len(self.EMBO_TASK_PREFIX):] for r in rows}
        except Exception:
            return set()
        finally:
            conn.close()

    def _oldest_open_embo_day(self) -> Optional[str]:
        import dbutil
        conn = dbutil.connect(self.db_path)
        try:
            r = conn.execute("SELECT source FROM tasks WHERE source LIKE ? AND status IN ('scheduled','open','taken') ORDER BY source LIMIT 1",
                             (self.EMBO_TASK_PREFIX + "%",)).fetchone()
            return r["source"][len(self.EMBO_TASK_PREFIX):] if r else None
        except Exception:
            return None
        finally:
            conn.close()

    @embo_g.command(name="cargar-dia", description="(Staff) Carga las embotelladas del log: todos los días anteriores a hoy, o solo la fecha indicada")
    @app_commands.describe(archivo="Log de embotelladas de Smogg: Date / Player / Reason / Amount",
                           smogged="Log de embotelladas de Smogged: Date / Player / Reason / Amount",
                           fecha="(Opcional) Cargar solo ese día, DD/MM o AAAA-MM-DD. Sin fecha: todos los días del log anteriores a hoy (UTC)")
    async def embo_load_day(self, interaction: discord.Interaction, archivo: discord.Attachment, smogged: discord.Attachment,
                            fecha: Optional[str] = None):
        if not await self.has_command_permission(interaction.user, "embo", staff_ok=True):
            return await self._ephemeral(interaction, "❌ Solo el Staff, los administradores o un rol con `/eco perms-comando comando:embo` "
                                                      "pueden cargar las embotelladas.")
        now = datetime.now(timezone.utc)
        if fecha:
            day = self._parse_day(fecha, now)
            if day is None:
                return await self._ephemeral(interaction, "❌ Fecha inválida. Usá DD/MM o AAAA-MM-DD (ej: 04/11).")
            return await self._embo_import(interaction, archivo, kind="import_dia", only_day=day, title="Embotelladas del día cargadas",
                                           extra={"Smogged": smogged})
        await self._embo_import(interaction, archivo, kind="import_dia", only_day=None, before_day=now.date().isoformat(),
                                title="Embotelladas cargadas", extra={"Smogged": smogged})

    @embo_g.command(name="ultima-fecha", description="(Staff) Última fecha cargada del log de embotelladas y estado del encargo diario")
    async def embo_last_date(self, interaction: discord.Interaction):
        if not await self.has_command_permission(interaction.user, "embo", staff_ok=True):
            return await self._ephemeral(interaction, "❌ Solo el Staff, los administradores o un rol con `/eco perms-comando comando:embo` "
                                                      "pueden ver esto.")
        import encargos_db as edb
        last = await self._db(embo_db.last_loaded)
        if last is None:
            lines = [f"{self.embo_icon} **Embotelladas:** todavía no se cargó ningún archivo."]
        else:
            mv, loaded_at, actor = last
            lines = [f"{self.embo_icon} **Última fecha cargada:** **{mv[8:10]}/{mv[5:7]}/{mv[:4]}** (último movimiento: {mv[11:16]} UTC)",
                     f"• Cargado <t:{self._unix(loaded_at)}:R> por <@{actor}>"]
        if not self.embo_daily_task.is_running():                     # red de seguridad: si el loop se detuvo, se vuelve a arrancar
            self.embo_daily_task.start()
            lines.append("\n⚠️ El encargo diario estaba **detenido**: lo volví a arrancar.")
        else:
            nxt = getattr(self.embo_daily_task, "next_iteration", None)
            lines.append(f"\n🕛 Encargo diario activo (se revisa cada 5 min" + (f", próxima <t:{int(nxt.timestamp())}:R>)" if nxt else ")"))
        today = datetime.now(timezone.utc).date()
        missing = await asyncio.to_thread(self._embo_missing, today)
        lines.append("• Últimos 7 días: " + (f"faltan {self.embo_missing_text(missing)}" if missing else "✅ no falta ninguno de las dos guilds"))
        t = await asyncio.to_thread(edb.find_by_source, self.db_path, f"{self.EMBO_MISSING_PREFIX}{today.isoformat()}")
        state = {"scheduled": "⏳ creado, sin publicar todavía", "publishing": "⏳ publicándose", "open": "🟠 pendiente",
                 "taken": "🔵 tomado", "done": "🟢 terminado", "cancelled": "✖️ cancelado"}
        lines.append("• Encargo de hoy: " + (f"#{t.id} · {state.get(t.status, t.status)}" if t else
                                              f"no hay (se crea desde las {self.EMBO_ASK_HOUR_UTC}:00 UTC solo si falta algo)"))
        await self._ephemeral(interaction, "\n".join(lines))

    @staticmethod
    def _unix(iso: str) -> int:
        try:
            d = datetime.fromisoformat(iso)
            return int((d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp())
        except Exception:
            return 0

    @tasks.loop(minutes=5)
    async def embo_daily_task(self):
        await self.ensure_embo_daily_task()

    # El encargo diario pide solo lo que falta: por guild, los días (UTC) de la última semana que nadie dejó completos
    # (ni el recolector, ni la web, ni /eco embo cargar-dia). Si no falta nada, no se crea.
    EMBO_MISSING_PREFIX = "embo:faltan:"
    EMBO_ASK_HOUR_UTC = 12          # a esa hora ya pudo pasar alguien con el recolector por el log del día anterior
    EMBO_LOOKBACK_DAYS = 7          # el log de la guild muestra 7 días

    def _embo_task_pairs(self, statuses) -> dict:
        """{source: [(guild_tag, día)]} de los encargos de embo en esos estados (nuevos por guild y los viejos por día)."""
        import dbutil
        conn = dbutil.connect(self.db_path)
        try:
            q = ",".join("?" * len(statuses))
            rows = conn.execute(f"SELECT source FROM tasks WHERE status IN ({q}) AND (source LIKE ? OR source LIKE ?)",
                                [*statuses, self.EMBO_MISSING_PREFIX + "%", self.EMBO_TASK_PREFIX + "%"]).fetchall()
        except Exception:
            return {}
        finally:
            conn.close()
        out = {}
        for r in rows:
            src = r["source"]
            if src.startswith(self.EMBO_TASK_PREFIX):
                d = src[len(self.EMBO_TASK_PREFIX):]
                out[src] = [(t, d) for t in embo_db.GUILD_TAGS]
            else:
                try:
                    out[src] = [tuple(x) for x in json.loads(eco.get_setting(self.db_path, f"embo_task:{src}") or "[]")]
                except Exception:
                    out[src] = []
        return out

    def embo_status(self, days) -> dict:
        """{(guild_tag, día): 'ok' | 'falta'} para los días dados. 'ok' = algún tramo lo cubre entero, o un encargo
        de ese día/guild se terminó (a mano o solo)."""
        days = sorted(set(days))
        ok = embo_db.covered_days(self.db_path, days)
        for pairs in self._embo_task_pairs(("done",)).values():
            ok |= {p for p in pairs if p[1] in days}
        return {(t, d): ("ok" if (t, d) in ok else "falta") for d in days for t in embo_db.GUILD_TAGS}

    def _embo_missing(self, today) -> list:
        days = [(today - timedelta(days=i)).isoformat() for i in range(self.EMBO_LOOKBACK_DAYS, 0, -1)]
        st = self.embo_status(days)
        return sorted((p for p, v in st.items() if v == "falta"), key=lambda p: (p[0], p[1]))

    @staticmethod
    def embo_missing_text(pairs) -> str:
        parts = []
        for t in embo_db.GUILD_TAGS:
            ds = sorted(d for g, d in pairs if g == t)
            if ds:
                parts.append(f"**{embo_db.GUILD_NAMES[t]}**: " + ", ".join(f"{d[8:10]}/{d[5:7]}" for d in ds))
        return " · ".join(parts)

    async def close_covered_embo_tasks(self, user_id: Optional[int] = None) -> int:
        """Cierra los encargos de embo abiertos cuyos días ya están completos (los trajo el recolector o se cargaron)."""
        enc = self.bot.get_cog("EncargosCog")
        if enc is None:
            return 0
        open_tasks = await asyncio.to_thread(self._embo_task_pairs, ("scheduled", "publishing", "open", "taken"))
        if not open_tasks:
            return 0
        days = {d for pairs in open_tasks.values() for _, d in pairs}
        ok = await asyncio.to_thread(embo_db.covered_days, self.db_path, days)
        closed = 0
        actor = user_id or getattr(self.bot.user, "id", 0)
        for src, pairs in open_tasks.items():
            if pairs and all(p in ok for p in pairs):
                try:
                    closed += bool(await enc.complete_by_source(src, actor))
                except Exception:
                    traceback.print_exc()
        return closed

    async def ensure_embo_daily_task(self):
        """Desde las EMBO_ASK_HOUR_UTC (UTC) crea, una vez por día, el encargo con las guilds y los días que faltan cargar.
        Si no falta nada, o lo que falta ya está en un encargo abierto, no crea nada. Cierra solos los que ya se completaron."""
        try:
            enc = self.bot.get_cog("EncargosCog")
            if enc is None or getattr(self.bot, "user", None) is None:
                return
            await self.close_covered_embo_tasks()
            now = datetime.now(timezone.utc)
            if now.hour < self.EMBO_ASK_HOUR_UTC:
                return
            import encargos_db as edb
            source = f"{self.EMBO_MISSING_PREFIX}{now.date().isoformat()}"
            if await asyncio.to_thread(edb.find_by_source, self.db_path, source) is not None:
                return
            missing = await asyncio.to_thread(self._embo_missing, now.date())
            asked = {p for pairs in (await asyncio.to_thread(self._embo_task_pairs, ("scheduled", "publishing", "open", "taken"))).values()
                     for p in pairs}
            missing = [p for p in missing if p not in asked]
            if not missing:
                return
            await self._db(eco.set_setting, f"embo_task:{source}", json.dumps([list(p) for p in missing]))
            await enc.create(text=f"🍾 Faltan logs de embotelladas que el recolector no trajo (días UTC): {self.embo_missing_text(missing)}. "
                                  f"Abrí en el juego el log de energía de esa guild con el recolector abierto (pasando las páginas hasta esos días), "
                                  f"o exportalo y subilo en la web (Embotelladas → Cargar log) o con /eco embo cargar-dia. "
                                  f"La tarea se cierra sola cuando estén todos.",
                             created_by=self.bot.user.id, source=source)
        except Exception:
            traceback.print_exc()

    @embo_daily_task.before_loop
    async def _before_embo_daily(self):
        await self.bot.wait_until_ready()

    historico_bal = app_commands.Group(name="historico-bal", description="Balance histórico de Wuju Coins", parent=eco_g)

    @historico_bal.command(name="reset", description="(Admin) Pone en cero el Balance histórico de TODOS (no toca los balances)")
    async def historico_reset(self, interaction: discord.Interaction):
        try:
            if interaction.guild is None or not is_admin_member(interaction.user):
                return await self._ephemeral(interaction, "❌ Este comando es solo para el propietario del servidor o administradores.")

            async def go(inter):
                affected = await self._db(eco.reset_lifetime, interaction.user.id)
                await inter.response.edit_message(
                    content=f"✅ Balance histórico reiniciado para todos ({affected} persona(s) tenían histórico). Los balances no cambiaron.", view=None)
                emb = discord.Embed(title="♻️ Balance histórico reiniciado", color=discord.Color.orange())
                emb.add_field(name="Ejecutado por", value=interaction.user.mention, inline=True)
                emb.add_field(name="Personas con histórico", value=str(affected), inline=True)
                await self._audit_note(emb)
            view = ConfirmActionView(interaction.user.id, go, "Sí, reiniciar histórico de todos")
            await interaction.response.send_message(
                "⚠️ Vas a poner en **cero el Balance histórico de TODOS**. Los balances actuales y el historial de movimientos no se tocan. "
                "Desde ahora el histórico contará solo lo que se deposite de nuevo. ¿Confirmás?",
                view=view, ephemeral=True, allowed_mentions=NO_MENTIONS)
        except Exception:
            traceback.print_exc()
            await self._ephemeral(interaction, "❌ No pude completar la operación.")

    @historico_bal.command(name="ajustar", description="(Admin) Corrige el Balance histórico de una persona (no toca su balance)")
    @app_commands.describe(usuario="Persona a corregir", operacion="Sumar, restar o fijar el valor exacto",
                           cantidad="Cantidad (ej: 5.000.000 o 5m; con fijar se acepta 0)", motivo="(Opcional) Motivo de la corrección")
    @app_commands.choices(operacion=[app_commands.Choice(name="Sumar", value="sumar"), app_commands.Choice(name="Restar", value="restar"),
                                     app_commands.Choice(name="Fijar valor exacto", value="fijar")])
    async def historico_ajustar(self, interaction: discord.Interaction, usuario: discord.Member, operacion: app_commands.Choice[str],
                                cantidad: str, motivo: Optional[str] = None):
        try:
            if interaction.guild is None or not is_admin_member(interaction.user):
                return await self._ephemeral(interaction, "❌ Este comando es solo para el propietario del servidor o administradores.")
            mode = operacion.value
            try:
                amount = 0 if mode == "fijar" and (cantidad or "").strip() == "0" else eco.parse_amount_short(cantidad)
            except eco.AmountError as exc:
                return await self._ephemeral(interaction, f"❌ {exc}")
            reason = eco.clean_reason(motivo, "Corrección del balance histórico")
            before, after = await self._db(eco.adjust_lifetime, usuario.id, interaction.user.id, mode, amount, reason)
            await interaction.response.send_message(
                f"✅ Balance histórico de {usuario.mention}: {self.money(before)} → **{self.money(after)}**. El balance actual no cambió.",
                ephemeral=True, allowed_mentions=NO_MENTIONS)
            if before != after:
                emb = discord.Embed(title="📈 Balance histórico corregido", color=discord.Color.orange())
                emb.add_field(name="Persona", value=usuario.mention, inline=True)
                emb.add_field(name="Ejecutado por", value=interaction.user.mention, inline=True)
                emb.add_field(name="Antes → después", value=f"{self.money(before)} → {self.money(after)}", inline=False)
                emb.add_field(name="Motivo", value=reason, inline=False)
                await self._audit_note(emb)
        except Exception:
            traceback.print_exc()
            await self._ephemeral(interaction, "❌ No pude completar la operación.")

    @eco_g.command(name="eco-stats", description="(Staff) Muestra cuánto Wuju Coins hay cargado en total")
    async def eco_stats(self, interaction: discord.Interaction):
        try:
            if interaction.guild is None or not await self.has_command_permission(interaction.user, "eco-stats", staff_ok=True):
                return await self._ephemeral(interaction, "❌ Este comando es solo para el staff.")
            st = await self._db(eco.get_stats)
            emb = discord.Embed(title=f"📊 {eco.CURRENCY_NAME} — estadísticas", color=discord.Color.gold())
            emb.add_field(name="Total cargado (suma de todos los balances)", value=f"**{self.money(st.total)}**", inline=False)
            emb.add_field(name="Balances positivos", value=f"{self.money(st.positive)} · {st.holders_positive} persona(s)", inline=True)
            emb.add_field(name="Balances negativos", value=self.money(st.negative), inline=True)
            emb.add_field(name="Balance histórico total (depositado)", value=self.money(st.lifetime_total), inline=False)
            emb.set_footer(text=f"{st.accounts} cuenta(s) registradas")
            await interaction.response.send_message(embed=emb, ephemeral=True, allowed_mentions=NO_MENTIONS)
        except Exception:
            traceback.print_exc()
            await self._ephemeral(interaction, "❌ No pude obtener las estadísticas.")

    # ============================================================
    # /give-money: pasar Wuju Coins propios a otra persona
    # ============================================================
    @app_commands.command(name="give-money", description="Dale Wuju Coins de tu balance a otra persona")
    @app_commands.describe(usuario="Quién los recibe", cantidad="Cantidad (ej: 5,000)", motivo="Motivo (opcional)")
    @app_commands.guild_only()
    async def give_money(self, interaction: discord.Interaction, usuario: discord.Member, cantidad: str, motivo: Optional[str] = None):
        try:
            member = interaction.user
            if interaction.guild is None or not isinstance(member, discord.Member):
                return await self._ephemeral(interaction, "❌ Solo disponible en el servidor.")
            if not await self._can_give(member):
                return await self._ephemeral(interaction, "❌ No tenés permiso para usar este comando.")
            if usuario.bot:
                return await self._ephemeral(interaction, "❌ No se puede dar Wuju Coins a un bot.")
            if usuario.id == member.id:
                return await self._ephemeral(interaction, "❌ No te podés dar Wuju Coins a vos mismo.")
            try:
                amount = eco.parse_amount(cantidad)
            except eco.AmountError as exc:
                return await self._ephemeral(interaction, f"❌ {exc}")
            reason = eco.clean_reason(motivo, eco.GIVE_DEFAULT_REASON)
            if await self._db(eco.is_frozen, member.id):
                return await self._ephemeral(interaction, eco.FROZEN_TEXT)

            async def go(inter):
                try:
                    # Se revalida al confirmar: pudo cambiar el permiso o congelarse la cuenta mientras tanto.
                    if not await self._can_give(member):
                        return await inter.response.edit_message(content="❌ No tenés permiso para usar este comando.", view=None)
                    if await self._db(eco.is_frozen, member.id):
                        return await inter.response.edit_message(content=eco.FROZEN_TEXT, view=None)
                    try:
                        status, after_from, after_to = await self._db(
                            eco.transfer, from_id=member.id, to_id=usuario.id, amount=amount,
                            request_key=f"give:{interaction.id}", reason=reason)
                    except eco.InsufficientFunds:
                        balance = await self._db(eco.get_balance, member.id)
                        return await inter.response.edit_message(content=f"❌ No tenés saldo suficiente. Tu saldo: {self.money(balance)}.", view=None)
                    except OverflowError:
                        return await inter.response.edit_message(content="❌ El balance de esa persona superaría el límite permitido. No se movió nada.", view=None)
                    if status == "repeated":
                        return await inter.response.edit_message(content="ℹ️ Esta solicitud ya había sido procesada; no se repitió.", view=None)
                    await inter.response.edit_message(
                        content=f"✅ Enviaste **{self.money(amount)}** a {usuario.mention}. Tu nuevo saldo: **{self.money(after_from)}**.", view=None)
                    text = f"💸 {member.mention} le dio **{self.money(amount)}** a {usuario.mention}."
                    if reason != eco.GIVE_DEFAULT_REASON:
                        text += f"\nMotivo: {reason}"
                    await inter.followup.send(text, ephemeral=False, allowed_mentions=discord.AllowedMentions(users=[usuario]))
                    emb = discord.Embed(title="💸 Transferencia entre usuarios", color=discord.Color.blurple())
                    emb.add_field(name="De", value=f"{member.mention} → saldo {self.money(after_from)}", inline=True)
                    emb.add_field(name="Para", value=f"{usuario.mention} → saldo {self.money(after_to)}", inline=True)
                    emb.add_field(name="Cantidad", value=self.money(amount), inline=True)
                    emb.add_field(name="Motivo", value=reason, inline=False)
                    await self._audit_note(emb)
                    await self._alert_if_suspicious(inter, member, usuario, amount, f"give:{interaction.id}")
                except Exception:
                    traceback.print_exc()
                    await self._ephemeral(inter, "❌ No se pudo completar la transferencia. Revisá tu saldo antes de reintentar.")

            await interaction.response.send_message(
                f"¿Confirmás enviar **{self.money(amount)}** a {usuario.mention}?"
                + (f"\nMotivo: {reason}" if reason != eco.GIVE_DEFAULT_REASON else "")
                + "\nNo se mueve nada hasta que confirmes.",
                view=GiveConfirmView(member.id, go), ephemeral=True, allowed_mentions=NO_MENTIONS)
        except Exception:
            traceback.print_exc()
            await self._ephemeral(interaction, "❌ No se pudo completar la transferencia. No se movió nada.")

    async def _can_give(self, member) -> bool:
        return bool({self.member_role_id, self.guest_role_id} & {r.id for r in member.roles}) or await self.has_command_permission(
            member, "give-money", staff_ok=True)

    # ---------------- alertas privadas de transferencias sospechosas ----------------
    ALERT_WINDOW_DAYS = 7              # ventana de transferencias que se analiza
    ALERT_REPEAT_SECONDS = 12 * 3600   # un aviso por caso cada 12 h (en memoria; si el bot reinicia puede repetirse)
    ALERT_MIN_TOTAL = 30_000_000       # solo avisa si el patrón mueve al menos esto en la ventana (30 M); por debajo es ruido

    async def _alert_if_suspicious(self, interaction, sender, receiver, amount: int, ref: str):
        """Avisa por DM a Council y administradores si esta transferencia encaja en un patrón de audit_db. NUNCA bloquea ni modifica nada."""
        try:
            since = (datetime.now(timezone.utc) - timedelta(days=self.ALERT_WINDOW_DAYS)).isoformat()
            transfers = await self._db(audit_db.collect_transfers, since)
            pairs, collectors = audit_db.transfer_report(transfers)
            findings = []
            for r in pairs:
                if r.sender == sender.id and r.receiver == receiver.id and r.total >= self.ALERT_MIN_TOTAL:
                    findings.append((("pair", r.sender, r.receiver),
                                     f"**Envíos casi siempre en un solo sentido:** {r.count} transferencias de {sender.mention} a {receiver.mention} "
                                     f"en {self.ALERT_WINDOW_DAYS} días, por {self.money(r.total)} (devuelto: {self.money(r.back_total)})."))
            for c in collectors:
                if c.user_id == receiver.id and c.total >= self.ALERT_MIN_TOTAL:
                    findings.append((("collector", c.user_id),
                                     f"**Recibe de muchas cuentas:** {receiver.mention} recibió de {c.senders} personas distintas "
                                     f"en {self.ALERT_WINDOW_DAYS} días, por {self.money(c.total)} en total."))
            if not findings:
                return
            import time
            now = time.monotonic()
            sent = getattr(self, "_alert_sent", None)
            if sent is None:
                sent = self._alert_sent = {}
            fresh = [(k, t) for k, t in findings if now - sent.get(k, -1e12) >= self.ALERT_REPEAT_SECONDS]
            if not fresh:
                return
            for k, _ in fresh:
                sent[k] = now
            emb = discord.Embed(title="⚠️ Posible patrón sospechoso en /give-money", color=discord.Color.orange())
            emb.add_field(name="Operación", value=(f"De {sender.mention} a {receiver.mention}\nMonto: **{self.money(amount)}**\n"
                                                  f"Referencia: `{ref}`\nCanal: <#{getattr(interaction.channel, 'id', 0)}>"), inline=False)
            emb.add_field(name="Qué se detectó", value="\n".join(t for _, t in fresh)[:1000], inline=False)
            emb.set_footer(text="Es un aviso para revisar a mano, no una prueba: la transferencia ya se completó y no se bloqueó.")
            from permisos import is_council_or_admin as can_manage
            guild = interaction.guild
            reached = 0
            for m in list(getattr(guild, "members", [])):
                if getattr(m, "bot", False) or not can_manage(m):
                    continue
                try:
                    await m.send(embed=emb)
                    reached += 1
                except Exception:
                    pass                       # DM cerrado o rechazado: se sigue con el resto
            print(f"⚠️ Alerta de transferencia {ref}: avisada a {reached} persona(s) de Admin/Council.")
        except Exception:
            traceback.print_exc()              # la alerta es de mejor esfuerzo: nunca afecta a la transferencia ya hecha

    # ============================================================
    # Historial de movimientos
    # ============================================================
    def history_embed(self, rows: List["eco.HistoryRow"], title: str) -> discord.Embed:
        lines = []
        for r in rows:
            when = datetime.fromisoformat(r.created_at)
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
            reason = r.reason if len(r.reason) <= 70 else r.reason[:67] + "…"
            lines.append(f"<t:{int(when.timestamp())}:f> · **{r.label}** · `{self.plain(r.delta, signed=True)}` · {reason} · saldo: `{eco.format_amount(r.balance_after)}`")
        emb = discord.Embed(title=title, description="\n".join(lines)[:4000], color=discord.Color.blurple())
        emb.set_footer(text=f"Últimos {len(rows)} movimientos · del más reciente al más antiguo")
        return emb

    HISTORY_CSV_COOLDOWN = 60            # segundos entre pedidos de historial completo por persona
    HISTORY_CSV_MAX_BYTES = 7_000_000    # por archivo (Discord admite ~10 MB); si no entra, se parte en varios

    @staticmethod
    def history_csv_files(rows: List["eco.HistoryRow"], base_name: str) -> List[Tuple[str, bytes]]:
        """CSV(s) con el historial completo (más antiguo primero). Se arma en memoria; se parte si pasa el tamaño máximo."""
        import csv
        header = ["fecha_utc", "tipo", "monto", "saldo_despues", "motivo", "referencia"]
        parts: List[Tuple[str, bytes]] = []
        buf, writer, size = None, None, 0

        def start():
            nonlocal buf, writer, size
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(header)
            size = buf.tell()

        def flush():
            if buf is not None:
                parts.append(("", ("\ufeff" + buf.getvalue()).encode("utf-8")))     # BOM: Excel abre bien los acentos

        start()
        for r in reversed(rows):
            if size > EconomyCog.HISTORY_CSV_MAX_BYTES:
                flush()
                start()
            writer.writerow([r.created_at, r.label, r.delta, r.balance_after, (r.reason or "").replace("\n", " "), r.related_id or ""])
            size = buf.tell()
        flush()
        total = len(parts)
        return [(f"{base_name}.csv" if total == 1 else f"{base_name}_parte{i}.csv", data) for i, (_, data) in enumerate(parts, 1)]

    async def send_full_history(self, interaction: discord.Interaction, target: discord.abc.User, own: bool):
        now = asyncio.get_running_loop().time()
        last = self._csv_last.get(interaction.user.id)
        if last is not None and now - last < self.HISTORY_CSV_COOLDOWN:
            return await self._ephemeral(interaction, f"⏳ Esperá {int(self.HISTORY_CSV_COOLDOWN - (now - last)) + 1} segundos antes de pedir otro historial completo.")
        await interaction.response.defer(ephemeral=True)
        rows = await self._db(eco.get_history, target.id, 10_000_000)
        if not rows:
            return await self._ephemeral(interaction, "ℹ️ Todavía no tenés movimientos de Wuju Coins." if own else f"ℹ️ {target.mention} todavía no tiene movimientos.")
        self._csv_last[interaction.user.id] = now
        files = await asyncio.to_thread(self.history_csv_files, rows, f"historial_{target.id}")
        sent = 0
        while sent < len(files):                   # máx. 10 archivos por mensaje
            chunk_files = files[sent:sent + 10]
            await interaction.followup.send(
                f"📜 Historial completo de **{clean_name(getattr(target, 'display_name', str(target.id)))}**: {len(rows):,} movimientos (del más antiguo al más reciente).",
                files=[discord.File(io.BytesIO(data), filename=name) for name, data in chunk_files],
                ephemeral=True, allowed_mentions=NO_MENTIONS)
            sent += len(chunk_files)

    @app_commands.command(name="verhistorial", description="Mirá tu historial de Wuju Coins (el staff puede ver el de otra persona)")
    @app_commands.describe(usuario="(Solo staff) Persona cuyo historial querés consultar",
                           completo="true: te envío TODO el historial como archivo CSV, solo visible para vos")
    @app_commands.guild_only()
    async def verhistorial(self, interaction: discord.Interaction, usuario: Optional[discord.Member] = None, completo: Optional[bool] = False):
        try:
            member = interaction.user
            if interaction.guild is None or not isinstance(member, discord.Member):
                return await self._ephemeral(interaction, "❌ Usá este comando dentro del servidor.")

            if completo:
                target = usuario or member
                if target.id != member.id and not await self.has_command_permission(member, "verhistorial", staff_ok=True):
                    return await self._ephemeral(interaction, "❌ Solo el staff puede consultar el historial de otra persona.")
                return await self.send_full_history(interaction, target, own=target.id == member.id)

            if usuario is not None and usuario.id != member.id:
                if not await self.has_command_permission(member, "verhistorial", staff_ok=True):
                    return await self._ephemeral(interaction, "❌ Solo el staff puede consultar el historial de otra persona.")
                rows = await self._db(eco.get_history, usuario.id, 20)
                if not rows:
                    return await self._ephemeral(interaction, f"ℹ️ {usuario.mention} todavía no tiene movimientos.")
                emb = self.history_embed(rows, f"📜 Historial de {usuario.display_name}")
                # Respuesta efímera: solo la ve quien ejecutó el comando; nunca va al canal ni a un DM.
                return await interaction.response.send_message(embed=emb, ephemeral=True, allowed_mentions=NO_MENTIONS)

            rows = await self._db(eco.get_history, member.id, 20)
            if not rows:
                return await self._ephemeral(interaction, "ℹ️ Todavía no tenés movimientos de Wuju Coins.")
            emb = self.history_embed(rows, "📜 Tu historial de Wuju Coins")
            try:
                await member.send(embed=emb)
            except (discord.Forbidden, discord.HTTPException):
                return await self._ephemeral(interaction, "❌ No pude enviarte el historial por mensaje privado. Activá tus DMs para este servidor y probá de nuevo.")
            await self._ephemeral(interaction, "✅ Te envié tu historial por mensaje privado.")
        except Exception:
            traceback.print_exc()
            await self._ephemeral(interaction, "❌ No pude obtener el historial en este momento.")


async def setup_economy(bot: commands.Bot, db_path: str, guild_id: int, member_role_id: int,
                        staff_role_id: Optional[int] = None) -> EconomyCog:
    cog = EconomyCog(bot, db_path, member_role_id, staff_role_id, guild_id)
    await bot.add_cog(cog, guilds=[discord.Object(id=guild_id)])
    return cog
