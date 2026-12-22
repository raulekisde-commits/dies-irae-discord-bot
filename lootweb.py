"""Avisos del Analizador de loot de la web Smogg (migración v33 de la web, tablas loot_notices).

Staff marca en la web a quién avisar y qué ítems pedir; acá cada 30 s se toman los avisos pendientes (bot_loot_notices_take)
y se publica uno por jugador en el canal de auditoría del chest: mención, el mensaje fijo, imagen de los ítems (chestcard),
un hilo donde se lo vuelve a mencionar y dos botones persistentes:
  - Solucionado: borra el mensaje y el hilo, y ofrece ponerle un warning por loot no depositado (con la cantidad de ítems).
  - Cobrar: publica en el hilo el cobro sugerido (valor estimado de la web +20%, ítem por ítem) con Aceptar / Cancelar /
    Modificar. Aceptar lo resta del balance (puede quedar negativo). Modificar cambia el total y vuelve a pedir confirmación.
Solo Staff, Council o administradores usan los botones. Sin clave del bot (/clave-specs o SMOGG_SPECS_KEY) no hace nada."""
import asyncio
import io
import traceback
from typing import List, Optional

import discord
from discord.ext import commands, tasks

import botsettings as bs
import chestaudit_db as ca
import economy_db as eco
import lootweb_db as lw
from killboards import is_staff_or_council

try:
    import chestcard                                   # imagen de los ítems (Pillow); si falla, el aviso va solo con texto
except Exception:
    traceback.print_exc()
    chestcard = None

POLL_SECONDS = 30
NOTICE_TEXT = ("📦 Se detectó loot que no figura como depositado. Queremos saber qué pasó con esos objetos.\n"
               "Si se trata de un error o existe alguna explicación, respondé a este mensaje presentando las pruebas correspondientes.\n"
               "El señalamiento no es un ataque personal ni una acusación definitiva.")
NO_MENTIONS = discord.AllowedMentions.none()
TAG_MENTIONS = discord.AllowedMentions(everyone=False, roles=False, users=True)


def notice_text(player: str, discord_id: Optional[int], title: str, units: int) -> str:
    who = f"<@{discord_id}> (**{discord.utils.escape_markdown(player)}**)" if discord_id else \
        f"**{discord.utils.escape_markdown(player)}** (sin Discord vinculado)"
    head = f"{who}\n{NOTICE_TEXT}"
    tail = f"\n-# {units} ítem(s) · {discord.utils.escape_markdown(title)}" if title else f"\n-# {units} ítem(s)"
    return (head + tail)[:1900]


def charge_text(tag: dict, total: Optional[int] = None) -> str:
    """Lista del cobro sugerido. `total` distinto del calculado = total modificado a mano."""
    lines, calc = lw.charge_lines(tag["items"])
    who = f"<@{tag['discord_id']}>" if tag.get("discord_id") else f"**{discord.utils.escape_markdown(tag['player'])}**"
    out = [f"💰 **Cobro sugerido a {who}** (valor estimado +20%)"]
    for label, qty, price in lines:
        out.append(f"• {discord.utils.escape_markdown(label)}{f' ×{qty}' if qty > 1 else ''}: "
                   + (f"**${eco.format_amount(price)}**" if price is not None else "sin valor estimado (no suma)"))
    out.append(f"**Total: ${eco.format_amount(calc)}**")
    if total is not None and total != calc:
        out.append(f"✏️ **Total modificado: ${eco.format_amount(total)}**")
    text = "\n".join(out)
    if len(text) > 1900:
        text = text[:1850].rsplit("\n", 1)[0] + f"\n… · **Total: ${eco.format_amount(total if total is not None else calc)}**"
    return text


async def _card(player: str, items: List[dict], title: str) -> Optional[discord.File]:
    if chestcard is None:
        return None
    try:
        png = await asyncio.to_thread(chestcard.render_with_icons, player, lw.card_items(items), title)
        return discord.File(io.BytesIO(png), filename=f"loot-{ca.norm(player).replace(' ', '_')[:40]}.png")
    except Exception:
        traceback.print_exc()
        return None


async def _staff_only(interaction: discord.Interaction) -> bool:
    if is_staff_or_council(interaction.user):
        return True
    await interaction.response.send_message("🔒 Solo el Staff, el Council o un administrador.", ephemeral=True)
    return False


class NoticeView(discord.ui.View):
    """Botones persistentes de cada aviso."""
    def __init__(self, cog: "LootWebCog"):
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(label="Solucionado", emoji="✅", style=discord.ButtonStyle.success, custom_id="lootweb:solved")
    async def solved(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.solve(interaction)

    @discord.ui.button(label="Cobrar", emoji="💰", style=discord.ButtonStyle.danger, custom_id="lootweb:charge")
    async def charge(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.charge(interaction)


class ChargeView(discord.ui.View):
    """Aceptar / Cancelar / Modificar del cobro sugerido."""
    def __init__(self, cog: "LootWebCog", tag_id: int, total: int, modified: bool = False):
        super().__init__(timeout=3600)
        self.cog, self.tag_id, self.total, self.modified, self.done = cog, tag_id, total, modified, False

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return await _staff_only(interaction)

    @discord.ui.button(label="Aceptar", emoji="✔️", style=discord.ButtonStyle.success)
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.done:
            return await interaction.response.send_message("Este cobro ya se procesó.", ephemeral=True)
        self.done = True
        text = await self.cog.apply_charge(interaction, self.tag_id, self.total)
        if text is None:
            self.done = False
            return
        await interaction.response.edit_message(content=text, view=None, allowed_mentions=NO_MENTIONS)

    @discord.ui.button(label="Cancelar", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.done = True
        await interaction.response.edit_message(content="❌ Cobro cancelado.", view=None)

    @discord.ui.button(label="Modificar", emoji="✏️", style=discord.ButtonStyle.primary)
    async def modify(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.done:
            return await interaction.response.send_message("Este cobro ya se procesó.", ephemeral=True)
        await interaction.response.send_modal(ChargeModal(self))


class ChargeModal(discord.ui.Modal, title="Modificar el total a cobrar"):
    total = discord.ui.TextInput(label="Total a cobrar", placeholder="Ej.: 1.500.000 o 1,5m", max_length=20)

    def __init__(self, view: ChargeView):
        super().__init__()
        self.view = view

    async def on_submit(self, interaction: discord.Interaction):
        try:
            amount = eco.parse_amount_short(str(self.total.value))
        except Exception as exc:
            return await interaction.response.send_message(f"❌ {exc}", ephemeral=True)
        tag = await asyncio.to_thread(lw.get, self.view.cog.db_path, self.view.tag_id)
        if tag is None:
            return await interaction.response.send_message("❌ No encuentro este aviso.", ephemeral=True)
        self.view.done = True                               # la lista vieja queda sin botones: se confirma el total nuevo
        await interaction.response.edit_message(content=charge_text(tag, amount) + "\n¿Confirmás el cobro del total modificado?",
                                                view=ChargeView(self.view.cog, self.view.tag_id, amount, modified=True),
                                                allowed_mentions=NO_MENTIONS)


class LootWebCog(commands.Cog):
    def __init__(self, bot, db_path: str, guild_id: int):
        self.bot, self.db_path, self.guild_id = bot, db_path, guild_id
        self._warned_key = False

    async def cog_load(self):
        await asyncio.to_thread(lw.init_schema, self.db_path)
        self.bot.add_view(NoticeView(self))
        self.poll.start()

    async def cog_unload(self):
        self.poll.cancel()

    # ---------- avisos que llegan de la web ----------
    @tasks.loop(seconds=POLL_SECONDS)
    async def poll(self):
        import compoweb
        import ctaweb
        key = await asyncio.to_thread(ctaweb.bot_key, self.db_path)
        if not key:
            return
        try:
            rows = await asyncio.to_thread(compoweb._smogg_post, "bot_loot_notices_take", {"p_key": key})
        except Exception as exc:
            if not self._warned_key:                       # sin la migración v33 o sin red: se avisa una vez en la consola
                print(f"[lootweb] no pude leer los avisos de la web: {exc}")
                self._warned_key = True
            return
        self._warned_key = False
        for n in rows if isinstance(rows, list) else []:
            msg_id, err = None, None
            try:
                msg_id = await self.post_notice(n)
            except Exception as exc:
                traceback.print_exc()
                err = repr(exc)[:300]
            try:
                await asyncio.to_thread(compoweb._smogg_post, "bot_loot_notice_done",
                                        {"p_key": key, "p_id": int(n["id"]), "p_message": str(msg_id or ""), "p_error": err or ""})
            except Exception as exc:
                print(f"[lootweb] no pude marcar el aviso {n.get('id')}: {exc}")

    @poll.before_loop
    async def _wait_ready(self):
        await self.bot.wait_until_ready()

    async def _channel(self):
        ch = self.bot.get_channel(bs.get("chest_audit"))
        if ch is None:
            ch = await self.bot.fetch_channel(bs.get("chest_audit"))
        return ch

    async def post_notice(self, n: dict) -> int:
        """Publica un aviso (mensaje + imagen + botones + hilo). Devuelve el id del mensaje. Si ya se publicó, el mismo id."""
        done = await asyncio.to_thread(lw.by_notice, self.db_path, int(n["id"]))
        if done:
            return int(done["message_id"])
        items = lw.clean_items(n.get("items"))
        if not items:
            raise ValueError("aviso sin ítems válidos")
        player, title = str(n.get("player") or "")[:60], str(n.get("title") or "")
        discord_id = None
        try:
            discord_id = int(n["discord_id"]) if n.get("discord_id") else None
        except (TypeError, ValueError):
            discord_id = None
        if discord_id is None:                              # sin Discord en la web: lo busco por el personaje registrado
            ids = await asyncio.to_thread(ca.discord_ids_by_name, self.db_path, [player])
            discord_id = ids.get(ca.norm(player))
        ch = await self._channel()
        units = sum(m["qty"] for m in items)
        file = await _card(player, items, title)
        kw = {"file": file} if file else {}
        msg = await ch.send(notice_text(player, discord_id, title, units), view=NoticeView(self), allowed_mentions=TAG_MENTIONS, **kw)
        tag_id = await asyncio.to_thread(lw.add_tag, self.db_path, n, getattr(ch.guild, "id", self.guild_id) or self.guild_id,
                                         ch.id, msg.id, discord_id, items)
        try:
            th = await msg.create_thread(name=f"Loot · {player}"[:100], auto_archive_duration=10080)
            await asyncio.to_thread(lw.set_thread, self.db_path, tag_id, th.id)
            who = f"<@{discord_id}>" if discord_id else f"**{discord.utils.escape_markdown(player)}**"
            await th.send(f"{who} respondé en este hilo con la explicación y las pruebas, por favor.", allowed_mentions=TAG_MENTIONS)
        except Exception:
            traceback.print_exc()
        return msg.id

    # ---------- botones ----------
    async def _tag_of(self, interaction: discord.Interaction) -> Optional[dict]:
        tag = await asyncio.to_thread(lw.by_message, self.db_path, interaction.message.id) if interaction.message else None
        if tag is None:
            await interaction.response.send_message("❌ No encuentro este aviso.", ephemeral=True)
        return tag

    async def solve(self, interaction: discord.Interaction):
        """Solucionado: borra hilo y mensaje y ofrece un warning por loot no depositado."""
        if not await _staff_only(interaction):
            return
        tag = await self._tag_of(interaction)
        if tag is None:
            return
        if not await asyncio.to_thread(lw.resolve, self.db_path, int(tag["id"]), interaction.user.id):
            return await interaction.response.send_message("Este aviso ya estaba solucionado.", ephemeral=True)
        await interaction.response.defer(ephemeral=True, thinking=True)
        if tag.get("thread_id"):
            try:
                th = interaction.guild.get_thread(int(tag["thread_id"])) or await self.bot.fetch_channel(int(tag["thread_id"]))
                await th.delete()
            except Exception:
                traceback.print_exc()
        try:
            await interaction.message.delete()
        except Exception:
            traceback.print_exc()
        units = sum(m["qty"] for m in tag["items"])
        if not tag.get("discord_id"):
            return await interaction.followup.send("✅ Solucionado. (No tiene Discord vinculado: no se puede poner warning.)", ephemeral=True)
        from chestaudit import WarnView
        reason = f"Loot no depositado: {units} ítem(s) ({tag.get('title') or 'CTA'})"
        await interaction.followup.send(
            f"✅ Solucionado.\n¿Querés ponerle un warning a <@{tag['discord_id']}> por loot no depositado ({units} ítem(s))?",
            view=WarnView(self, interaction.user.id, int(tag["discord_id"]), tag.get("title") or "", reason=reason),
            ephemeral=True, allowed_mentions=NO_MENTIONS)

    async def charge(self, interaction: discord.Interaction):
        """Cobrar: publica en el hilo el cobro sugerido con Aceptar / Cancelar / Modificar."""
        if not await _staff_only(interaction):
            return
        tag = await self._tag_of(interaction)
        if tag is None:
            return
        if not tag.get("discord_id"):
            return await interaction.response.send_message("❌ No tiene Discord vinculado: no se le puede cobrar del balance.",
                                                           ephemeral=True)
        _, total = lw.charge_lines(tag["items"])
        text = charge_text(tag) + ("\n¿Cobrar este total del balance?" if total else
                                   "\nNingún ítem tiene valor estimado: usá **Modificar** para poner el total.")
        dest = None
        if tag.get("thread_id"):
            dest = interaction.guild.get_thread(int(tag["thread_id"])) if interaction.guild else None
            if dest is None:
                try:
                    dest = await self.bot.fetch_channel(int(tag["thread_id"]))
                except Exception:
                    dest = None
        view = ChargeView(self, int(tag["id"]), total)
        if dest is None:
            return await interaction.response.send_message(text, view=view, allowed_mentions=NO_MENTIONS)
        await dest.send(text, view=view, allowed_mentions=NO_MENTIONS)
        await interaction.response.send_message(f"💰 Cobro sugerido publicado en {dest.mention}.", ephemeral=True)

    async def apply_charge(self, interaction: discord.Interaction, tag_id: int, total: int) -> Optional[str]:
        """Resta `total` del balance (puede quedar negativo). Devuelve el texto final o None si ya respondió con un error."""
        tag = await asyncio.to_thread(lw.get, self.db_path, tag_id)
        if tag is None or not tag.get("discord_id"):
            await interaction.response.send_message("❌ No encuentro este aviso o no tiene Discord vinculado.", ephemeral=True)
            return None
        if total <= 0:
            await interaction.response.send_message("❌ El total es 0: usá **Modificar** para poner cuánto cobrar.", ephemeral=True)
            return None
        uid = int(tag["discord_id"])
        already = f"ℹ️ El loot de este aviso ya se le había cobrado a <@{uid}>: no se repitió."
        if tag.get("charged"):
            return already
        try:
            res = await asyncio.to_thread(
                eco.apply_operation, self.db_path, kind="remove", actor_id=interaction.user.id, user_ids=[uid], amount=int(total),
                request_key=f"lootweb:{tag_id}", reason=f"Loot no depositado ({tag.get('title') or 'CTA'})")
            bal = await asyncio.to_thread(eco.get_balance, self.db_path, uid)
        except Exception as exc:
            traceback.print_exc()
            await interaction.response.send_message(f"❌ No pude cobrar: {exc}", ephemeral=True)
            return None
        if not res.created:
            return already
        await asyncio.to_thread(lw.set_charged, self.db_path, tag_id, int(total))
        return (f"✅ Cobrado **${eco.format_amount(total)}** a <@{uid}> por <@{interaction.user.id}>.\n"
                f"Balance ahora: **${eco.format_amount(bal)}**")


async def setup_lootweb(bot, db_path: str, guild_id: int) -> LootWebCog:
    cog = LootWebCog(bot, db_path, guild_id)
    await bot.add_cog(cog, guilds=[discord.Object(id=guild_id)])
    return cog
