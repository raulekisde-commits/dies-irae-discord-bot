"""/gastos: compras hechas para la guild. Formulario (monto, foto, tab, HO o City) → canal de revisión → el Council aprueba (y paga) o rechaza.

El canal se elige con /canal gastos (o /config)."""
import asyncio
import traceback
from datetime import datetime

import discord
from discord import app_commands
from discord.ext import commands

import botsettings as bs
import economy_db as eco
import gastos_db as gdb
from permisos import is_council_or_admin, is_member

NO_MENTIONS = discord.AllowedMentions.none()
IMAGE_EXT = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "image/gif": ".gif"}
MAX_PHOTOS = 10                            # tope de Discord por formulario y por mensaje
PLACES = {"ho": "HO", "city": "City"}
bs.register("gastos", "Gastos", 0, "Acá llegan los pedidos de /gastos para que el Council los apruebe")


async def _say(interaction: discord.Interaction, text: str):
    try:
        if interaction.response.is_done():
            return await interaction.followup.send(text[:1990], ephemeral=True, allowed_mentions=NO_MENTIONS)
        return await interaction.response.send_message(text[:1990], ephemeral=True, allowed_mentions=NO_MENTIONS)
    except Exception:
        traceback.print_exc()


def coins(n: int) -> str:
    return f"{eco.format_amount(int(n))} Wuju Coins"


class GastoModal(discord.ui.Modal):
    def __init__(self, cog: "GastosCog"):
        super().__init__(title="Cargar gasto", timeout=900)
        self.cog = cog
        self.monto = discord.ui.TextInput(label=None, placeholder="500000, 500k o 1.5m", max_length=20)
        self.tab = discord.ui.TextInput(label=None, max_length=100)
        self.lugar = discord.ui.Select(placeholder="Elegí uno", options=[discord.SelectOption(label=v, value=k) for k, v in PLACES.items()])
        self.foto = discord.ui.FileUpload(min_values=1, max_values=MAX_PHOTOS, required=True)
        self.add_item(discord.ui.Label(text="Monto gastado", component=self.monto))
        self.add_item(discord.ui.Label(text="Fotos de la compra", description=f"Hasta {MAX_PHOTOS} imágenes", component=self.foto))
        self.add_item(discord.ui.Label(text="¿En qué tab lo dejaste?", component=self.tab))
        self.add_item(discord.ui.Label(text="¿Fue en HO o en City?", component=self.lugar))

    async def on_submit(self, interaction: discord.Interaction):
        await self.cog.on_gasto(interaction, str(self.monto.value or ""), str(self.tab.value or "").strip(), (list(self.lugar.values) or [""])[0],
                                list(self.foto.values or []))


class ApproveModal(discord.ui.Modal, title="Aprobar gasto"):
    """El monto viene puesto con el que cargó la persona; el Council lo confirma o lo cambia."""
    monto = discord.ui.TextInput(label="Monto a pagar en Wuju Coins", max_length=20, required=True, placeholder="500000, 500k o 1.5m")

    def __init__(self, cog: "GastosCog", amount: int):
        super().__init__(timeout=600)
        self.cog = cog
        self.monto.default = eco.format_amount(amount)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            amount = eco.parse_amount_short(str(self.monto.value or ""))
        except eco.AmountError as exc:
            return await _say(interaction, f"❌ {exc} El gasto sigue pendiente.")
        await self.cog.decide(interaction, amount=amount)


class RejectModal(discord.ui.Modal, title="Rechazar gasto"):
    motivo = discord.ui.TextInput(label="Motivo (se le envía por privado)", style=discord.TextStyle.paragraph, max_length=500, required=True)

    def __init__(self, cog: "GastosCog"):
        super().__init__(timeout=600)
        self.cog = cog

    async def on_submit(self, interaction: discord.Interaction):
        reason = str(self.motivo.value or "").strip()
        if not reason:
            return await _say(interaction, "❌ Escribí el motivo. El gasto sigue pendiente.")
        await self.cog.decide(interaction, reason=reason)


class ReviewView(discord.ui.View):
    """Botones del Council: el gasto se busca por el id del mensaje, así sirven aunque el bot se reinicie."""
    def __init__(self, cog: "GastosCog"):
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(label="Aprobar", style=discord.ButtonStyle.success, custom_id="gastos:ok")
    async def ok(self, interaction: discord.Interaction, button):
        await self.cog.on_button(interaction, True)

    @discord.ui.button(label="Rechazar", style=discord.ButtonStyle.danger, custom_id="gastos:no")
    async def no(self, interaction: discord.Interaction, button):
        await self.cog.on_button(interaction, False)


class GastosCog(commands.Cog):
    def __init__(self, bot: commands.Bot, db_path: str, guild_id: int):
        self.bot, self.db_path, self.guild_id = bot, db_path, guild_id

    async def cog_load(self):
        await self.run(gdb.init_schema)
        self.bot.add_view(ReviewView(self))

    async def run(self, fn, *args, **kwargs):
        return await asyncio.to_thread(fn, self.db_path, *args, **kwargs)

    # ---------- cargar ----------
    @app_commands.command(name="gastos", description="Cargar una compra hecha para la guild para que te la devuelvan en tu balance")
    @app_commands.guild_only()
    async def gastos_cmd(self, interaction: discord.Interaction):
        if not is_member(interaction.user):
            return await _say(interaction, "🔒 Solo los miembros de la guild pueden cargar gastos.")
        if self.bot.get_channel(bs.get("gastos")) is None:
            return await _say(interaction, "❌ Todavía no hay un canal para revisar los gastos. El Council lo elige con `/canal gastos`.")
        await interaction.response.send_modal(GastoModal(self))

    async def on_gasto(self, interaction: discord.Interaction, monto: str, tab: str, place: str, files) -> None:
        try:
            amount = eco.parse_amount_short(monto)
        except eco.AmountError as exc:
            return await _say(interaction, f"❌ {exc} Usá `/gastos` de nuevo.")
        if not tab or place not in PLACES:
            return await _say(interaction, "❌ Falta la tab o si fue en HO o en City. Usá `/gastos` de nuevo.")
        ctype = lambda a: (getattr(a, "content_type", None) or "").split(";")[0]
        if not files or any(ctype(a) not in IMAGE_EXT for a in files):
            return await _say(interaction, "❌ Las fotos tienen que ser imágenes (PNG, JPG, WEBP o GIF). Usá `/gastos` de nuevo.")
        limit = getattr(interaction.guild, "filesize_limit", None)
        if limit and any((getattr(a, "size", 0) or 0) > limit for a in files):
            return await _say(interaction, f"❌ Una de las fotos pesa demasiado (máximo {limit // 1048576} MB cada una).")
        await interaction.response.defer(ephemeral=True, thinking=True)
        channel = self.bot.get_channel(bs.get("gastos"))
        if channel is None:
            return await _say(interaction, "❌ No encuentro el canal donde se revisan los gastos. Avisale al Council.")
        names = [f"compra{n}{IMAGE_EXT[ctype(a)]}" for n, a in enumerate(files, 1)]
        try:
            attached = [await a.to_file(filename=name) for a, name in zip(files, names)]
        except Exception:
            traceback.print_exc()
            return await _say(interaction, "❌ No pude descargar las fotos. Probá de nuevo.")
        gid = await self.run(gdb.create, guild_id=self.guild_id, user_id=interaction.user.id, amount=amount, tab=tab, place=place, photo=",".join(names))
        g = {"id": gid, "user_id": interaction.user.id, "amount": amount, "tab": tab, "place": place, "status": "pending"}
        try:
            msg = await channel.send(embed=self.embed(g), files=attached, view=ReviewView(self), allowed_mentions=NO_MENTIONS)
        except Exception:
            traceback.print_exc()
            await self.run(gdb.drop, gid)
            return await _say(interaction, "❌ No pude mandar tu gasto al Council. Probá de nuevo (con menos fotos, si subiste varias) o avisales.")
        await self.run(gdb.set_message, gid, msg.id)
        await _say(interaction, f"✅ Gasto #{gid} enviado: {coins(amount)}. Te aviso por privado cuando el Council lo resuelva.")

    @staticmethod
    def embed(g: dict) -> discord.Embed:
        state, color = {"pending": ("Pendiente", discord.Color.orange()), "approved": (f"Aprobado por <@{g.get('decided_by')}>", discord.Color.green()),
                        "rejected": (f"Rechazado por <@{g.get('decided_by')}>", discord.Color.red())}[g["status"]]
        e = discord.Embed(title=f"Gasto #{g['id']}", description=f"**{state}**", color=color)
        paid = g.get("paid_amount")
        e.add_field(name="Jugador", value=f"<@{g['user_id']}>", inline=True)
        e.add_field(name="Monto", value=coins(paid or g["amount"]) + (f"\n(pidió: {eco.format_amount(g['amount'])})" if paid and paid != g["amount"] else ""),
                    inline=True)
        e.add_field(name="Lugar", value=PLACES[g["place"]], inline=True)
        e.add_field(name="Tab", value=discord.utils.escape_markdown(g["tab"])[:1024], inline=False)
        if g.get("reject_reason"):
            e.add_field(name="Motivo del rechazo", value=g["reject_reason"][:1024], inline=False)
        if g.get("decided_at"):
            e.add_field(name="Resuelto", value=f"<t:{int(datetime.fromisoformat(g['decided_at']).timestamp())}:f>", inline=False)
        return e                                              # las fotos van como adjuntos del mensaje: Discord las muestra juntas

    # ---------- resolver (solo Council) ----------
    async def _pending(self, interaction: discord.Interaction):
        """El gasto del mensaje si todavía se puede resolver; None si ya se respondió con el motivo."""
        if not is_council_or_admin(interaction.user):
            await _say(interaction, "🔒 Solo el Council puede resolver los gastos.")
            return None
        g = await self.run(gdb.by_message, interaction.message.id)
        if g is None:
            await _say(interaction, "❌ No encuentro este gasto.")
        elif g["status"] != "pending":
            await self._already(interaction, g)
            return None
        return g

    async def _already(self, interaction: discord.Interaction, g: dict):
        await _say(interaction, f"ℹ️ Este gasto ya estaba {'aprobado' if g['status'] == 'approved' else 'rechazado'} por <@{g['decided_by']}>.")
        await self._refresh(interaction, g)

    async def _refresh(self, interaction: discord.Interaction, g: dict):
        try:
            await interaction.message.edit(embed=self.embed(g), view=None)       # queda como registro, con las fotos y sin botones
        except Exception:
            traceback.print_exc()

    async def on_button(self, interaction: discord.Interaction, approve: bool):
        g = await self._pending(interaction)
        if g is not None:
            await interaction.response.send_modal(ApproveModal(self, g["amount"]) if approve else RejectModal(self))

    async def decide(self, interaction: discord.Interaction, *, amount=None, reason=None):
        await interaction.response.defer(ephemeral=True, thinking=True)
        g = await self._pending(interaction)
        if g is None:
            return
        try:
            applied, g = await self.run(gdb.decide, g["id"], interaction.user.id, amount=amount, reason=reason)
        except Exception:
            traceback.print_exc()
            return await _say(interaction, "❌ No pude guardar la decisión. El gasto sigue pendiente.")
        if not applied:
            return await self._already(interaction, g)
        await self._refresh(interaction, g)
        text = (f"✅ Tu gasto #{g['id']} fue aprobado: {coins(amount)} en tu balance." if g["status"] == "approved"
                else f"❌ Tu gasto #{g['id']} de {coins(g['amount'])} fue rechazado.\n**Motivo:** {reason}")
        try:
            user = self.bot.get_user(g["user_id"]) or await self.bot.fetch_user(g["user_id"])
            await user.send(text, allowed_mentions=NO_MENTIONS)
            note = ""
        except Exception:
            note = "\n⚠️ No le pude avisar por privado (tiene los mensajes cerrados)."
        await _say(interaction, (f"✅ Gasto #{g['id']} pagado: {coins(amount)} a <@{g['user_id']}>." if g["status"] == "approved"
                                 else f"Gasto #{g['id']} de <@{g['user_id']}> rechazado.") + note)


async def setup_gastos(bot, db_path: str, guild_id: int) -> GastosCog:
    cog = GastosCog(bot, db_path, guild_id)
    await bot.add_cog(cog, guilds=[discord.Object(id=guild_id)])
    return cog
