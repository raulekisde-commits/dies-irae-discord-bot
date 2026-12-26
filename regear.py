"""Regear de CTA: panel con la última CTA cerrada, pedido con foto de la muerte, aprobación del Staff y pago en Wuju Coins.

Qué está aprobado y cuánto se paga se define en la web de Smogg (Guild → Regear) o con /regear. El panel se publica con /panel regear."""
import asyncio
import io
import json
import traceback
from datetime import datetime
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands, tasks

import bombs_db as bdb
import compoweb
import ctaweb
import economy_db as eco
import regear_db as rdb
from permisos import is_council_or_admin, is_staff_or_council

NO_MENTIONS = discord.AllowedMentions.none()
PHOTO_SUPPORTED = hasattr(discord.ui, "FileUpload") and hasattr(discord.ui, "Label")
IMAGE_EXT = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "image/gif": ".gif"}
RULE_LABEL = {"build": "Build", "party": "Party", "slot": "Slot", "bomb": "Bomb"}
RULE_LABEL_PLURAL = {"build": "Builds", "party": "Parties", "slot": "Slots", "bomb": "Bombs"}


async def _say(interaction: discord.Interaction, text: str):
    try:
        if interaction.response.is_done():
            return await interaction.followup.send(text[:1990], ephemeral=True, allowed_mentions=NO_MENTIONS)
        return await interaction.response.send_message(text[:1990], ephemeral=True, allowed_mentions=NO_MENTIONS)
    except Exception:
        traceback.print_exc()


def coins(n: int) -> str:
    return f"{eco.format_amount(int(n))} Wuju Coins"


def explain(exc) -> str:
    """Texto claro según lo que respondió Supabase."""
    status, code, detail = getattr(exc, "status", None), getattr(exc, "code", ""), getattr(exc, "detail", "") or ""
    if code in ("PGRST202", "42P01") or status == 404:
        return "A la base de la web le falta el regear: hay que correr migracion_regear_v46.sql en el SQL Editor de Supabase."
    if code == "42501":
        return "La web no reconoce la clave del bot (/clave-specs)."
    return detail or str(exc)


def _web(db_path: str, fn: str, **body):
    """(Bloqueante) Llama a una función del regear en la web con la clave del bot."""
    key = ctaweb.bot_key(db_path)
    if not key:
        raise compoweb.WebError("Falta la clave del bot para la web de Smogg (/clave-specs o SMOGG_SPECS_KEY).")
    return compoweb._smogg_post(fn, {"p_key": key, **body})


class PanelView(discord.ui.View):
    def __init__(self, cog: "RegearCog"):
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(label="Pedir regear", style=discord.ButtonStyle.primary, custom_id="regear:ask")
    async def ask(self, interaction: discord.Interaction, button):
        await self.cog.on_ask(interaction)


class ReviewView(discord.ui.View):
    """Botones del Staff: el pedido se busca por el id del mensaje, así sirven aunque el bot se reinicie."""
    def __init__(self, cog: "RegearCog"):
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(label="Aprobar", style=discord.ButtonStyle.success, custom_id="regear:ok")
    async def ok(self, interaction: discord.Interaction, button):
        await self.cog.on_review(interaction, True)

    @discord.ui.button(label="Rechazar", style=discord.ButtonStyle.danger, custom_id="regear:no")
    async def no(self, interaction: discord.Interaction, button):
        await self.cog.on_review(interaction, False)


class DeathModal(discord.ui.Modal):
    def __init__(self, cog: "RegearCog", cta_id: int):
        super().__init__(title="Pedir regear", timeout=600)
        self.cog, self.cta_id = cog, cta_id
        self.upload = discord.ui.FileUpload(min_values=1, max_values=1, required=True)
        self.add_item(discord.ui.Label(text="Foto de tu muerte en la CTA", component=self.upload))

    async def on_submit(self, interaction: discord.Interaction):
        await self.cog.on_photo(interaction, self.cta_id, list(getattr(self.upload, "values", None) or []))


class ApproveModal(discord.ui.Modal, title="Aprobar regear"):
    """El monto viene puesto con el de la lista (web o /regear); el Staff lo deja así o lo cambia solo para este pedido."""
    monto = discord.ui.TextInput(label="Monto en Wuju Coins", max_length=20, required=True, placeholder="500000, 500k o 1.5m")

    def __init__(self, cog: "RegearCog", amount: int):
        super().__init__(timeout=600)
        self.cog = cog
        self.monto.default = eco.format_amount(amount)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            amount = eco.parse_amount_short(str(self.monto.value or ""))
        except eco.AmountError as exc:
            return await _say(interaction, f"❌ {exc} El pedido sigue pendiente.")
        await self.cog.on_decide(interaction, True, amount)


class RejectModal(discord.ui.Modal, title="Rechazar regear"):
    """La razón se le manda por privado a la persona y queda en el registro."""
    razon = discord.ui.TextInput(label="Razón", style=discord.TextStyle.paragraph, max_length=500, required=True,
                                 placeholder="Se la mando por privado a la persona")

    def __init__(self, cog: "RegearCog"):
        super().__init__(timeout=600)
        self.cog = cog

    async def on_submit(self, interaction: discord.Interaction):
        reason = str(self.razon.value or "").strip()
        if not reason:
            return await _say(interaction, "❌ Escribí la razón del rechazo. El pedido sigue pendiente.")
        await self.cog.on_decide(interaction, False, reason=reason)


class RegearCog(commands.Cog):
    def __init__(self, bot: commands.Bot, db_path: str, guild_id: int):
        self.bot, self.db_path, self.guild_id = bot, db_path, guild_id
        self._panel_lock = asyncio.Lock()
        self._last_error = ""

    async def cog_load(self):
        await self.run(rdb.init_schema)
        self.bot.add_view(PanelView(self))
        self.bot.add_view(ReviewView(self))
        if not self.refresher.is_running():
            self.refresher.start()

    async def cog_unload(self):
        self.refresher.cancel()

    async def run(self, fn, *args, **kwargs):
        return await asyncio.to_thread(fn, self.db_path, *args, **kwargs)

    # ---------- lista de aprobados (web) ----------
    async def refresh(self) -> bool:
        """Baja la lista de la web. True si cambió. Lanza compoweb.WebError si la web no responde."""
        data = await self.run(_web, "bot_regear_get") or {}
        return await self.run(rdb.set_cache, self.guild_id, data)

    @tasks.loop(minutes=3)
    async def refresher(self):
        try:
            if await self.refresh():
                await self.update_panel()
            self._last_error = ""
        except compoweb.WebError as exc:
            if explain(exc) != self._last_error:              # el mismo error no se repite en el log cada 3 minutos
                self._last_error = explain(exc)
                print(f"[regear] no pude leer la lista de la web: {self._last_error}")
        except Exception:
            traceback.print_exc()

    @refresher.before_loop
    async def _before(self):
        await self.bot.wait_until_ready()

    async def web_comps(self) -> list:
        """Composiciones compartidas con el bot en la web: [{name, token}] (/compo importar y /compo actualizar)."""
        return [c for c in (await self.run(rdb.get_cache, self.guild_id))["comps"] if c.get("token")]

    # ---------- CTA del panel ----------
    async def load_cta(self, run_id: Optional[int] = None) -> None:
        """Carga la última CTA cerrada en el panel (bot.py lo llama al cerrar cada /cta)."""
        def work(db_path):
            run = rdb.last_finished(db_path, self.guild_id)
            if run is None:
                return
            comp_id, link, parsed = run.get("composition_id"), None, None
            if comp_id:
                link = compoweb.link_for(db_path, comp_id)
                parsed = compoweb.with_slot_builds(db_path, comp_id, compoweb.load_parsed(db_path, comp_id))
            web_id = str((link or {}).get("web_id") or "")
            token = web_id[len(compoweb.SMOGG_PREFIX):] if compoweb.is_smogg(web_id) else None
            title = run.get("title") or f"CTA {run['composition_name']} #{run['id']}"
            rdb.save_cta(db_path, run, title, token, rdb.cta_slots(json.loads(run["snapshot_json"]), parsed))
        await self.run(work)
        try:
            await self.refresh()
        except compoweb.WebError as exc:
            print(f"[regear] CTA #{run_id}: sigo con la última lista guardada: {explain(exc)}")
        await self.update_panel()

    # ---------- panel ----------
    async def panel_embed(self) -> discord.Embed:
        cta, data = await self.run(rdb.loaded_cta, self.guild_id), await self.run(rdb.get_cache, self.guild_id)
        rules = rdb.rule_map(data)
        text = ("Si moriste en la última CTA con un slot aprobado, pedí tu regear con el botón y subí una foto de tu muerte. "
                "El Staff la revisa y, si la aprueba, las Wuju Coins se suman solas a tu balance.\n"
                "• Tenés que haber estado anotado en la CTA.\n• Un solo regear por persona y por CTA.\n• Al cerrar otra CTA, el panel pasa a esa.")
        e = discord.Embed(title="Regear", description=text, color=discord.Color.gold())
        if cta is None:
            e.add_field(name="Última CTA", value="Todavía no se cerró ninguna CTA.", inline=False)
        else:
            ts = int(datetime.fromisoformat(cta["created_at"]).timestamp())
            e.add_field(name="Última CTA", value=f"**{discord.utils.escape_markdown(cta['title'])}**\nPublicada <t:{ts}:f>"[:1024], inline=False)
            parties = {}
            for s in rdb.approved_slots(data, cta):
                parties.setdefault(s["party"], []).append(f"{s['name']} (P{s['party']}-{', '.join(map(str, s['positions']))}): **{eco.format_amount(s['amount'])}**")
            for pn, lines in list(parties.items())[:20]:
                shown = _fit(lines, 800 if len(parties) <= 5 else 220)
                e.add_field(name=f"Slots aprobados · Party {pn}", value=shown, inline=False)
            if not parties:
                e.add_field(name="Slots aprobados", value="Ningún slot de esta CTA tiene regear.", inline=False)
        bombs = [f"{b['name']}: **{eco.format_amount(rules[('bomb', str(b['id']))])}**"
                 for b in await self.run(bdb.list_bombs, self.guild_id) if ("bomb", str(b["id"])) in rules]
        if bombs:
            e.add_field(name="Bombs aprobadas", value=_fit(bombs, 600), inline=False)
        e.set_footer(text="Montos en Wuju Coins")
        return e

    async def _message(self, channel_id, message_id):
        ch = self.bot.get_channel(int(channel_id)) if channel_id else None
        return await ch.fetch_message(int(message_id)) if ch is not None and message_id else None

    async def update_panel(self) -> None:
        async with self._panel_lock:
            cfg = await self.run(rdb.get_config, self.guild_id)
            if not cfg:
                return
            try:
                msg = await self._message(cfg["panel_channel_id"], cfg["panel_message_id"])
                if msg is not None:
                    await msg.edit(embed=await self.panel_embed(), view=PanelView(self))
            except discord.NotFound:
                pass                                          # borraron el panel: se vuelve a publicar con /panel regear
            except Exception:
                traceback.print_exc()

    async def publish_panel(self, interaction: discord.Interaction, revision: discord.TextChannel, canal: Optional[discord.TextChannel] = None):
        if not is_council_or_admin(interaction.user):
            return await _say(interaction, "🔒 Solo el Council puede publicar este panel.")
        await interaction.response.defer(ephemeral=True, thinking=True)
        channel, warn = canal or interaction.channel, ""
        if await self.run(rdb.loaded_cta, self.guild_id) is None:
            await self.load_cta()
        try:
            await self.refresh()
        except compoweb.WebError as exc:
            warn = f"\n⚠️ {explain(exc)}"
        old = await self.run(rdb.get_config, self.guild_id)
        try:
            msg = await channel.send(embed=await self.panel_embed(), view=PanelView(self))
        except Exception:
            traceback.print_exc()
            return await _say(interaction, f"❌ No pude publicar en {channel.mention}. Revisá que el bot pueda escribir ahí.")
        await self.run(rdb.set_config, self.guild_id, channel.id, msg.id, revision.id)
        if old:
            try:
                prev = await self._message(old["panel_channel_id"], old["panel_message_id"])
                if prev is not None:
                    await prev.delete()
            except Exception:
                pass                                          # ya no estaba
        await _say(interaction, f"✅ Panel publicado en {channel.mention}. Los pedidos llegan a {revision.mention}.{warn}")

    # ---------- pedido ----------
    async def evaluate(self, member, cta: dict) -> dict:
        """{"error": texto} o {"label", "amount", "build"}. Usa la copia guardada de la lista."""
        su = await self.run(rdb.signup, cta["cta_id"], member.id)
        if su is None:
            return {"error": f"No estabas anotado en **{cta['title']}**, así que no podés pedir regear."}
        data = await self.run(rdb.get_cache, self.guild_id)
        if "bomb" in su:
            rules, roles = rdb.rule_map(data), {r.id for r in getattr(member, "roles", [])}
            groups = await self.run(bdb.groups, self.guild_id)
            mine = [b for b in groups if b["id"] == su["bomb"]] or [b for b in groups if member.id in b["members"] or b["role_id"] in roles]
            ok = [b for b in mine if ("bomb", str(b["id"])) in rules]
            if not ok:
                return {"error": "Te anotaste como Bomb y tu bomb no tiene regear aprobado.", "rules": True}
            return {"label": f"Bomb {ok[0]['name']}", "amount": rules[("bomb", str(ok[0]["id"]))], "build": None}
        pn, pos = su["slot"].split(":")
        name = (cta["slots"].get(su["slot"]) or {}).get("name") or "sin nombre"
        r = rdb.resolve_slot(data, cta, su["slot"], su["option"])
        if r is None:
            return {"error": f"Tu slot (P{pn}-{pos} · {name}) no tiene regear aprobado.", "rules": True}
        return {"label": f"P{pn}-{pos} · {r['build']['name'] if r['build'] else name}", "amount": r["amount"], "build": r["build"]}

    @staticmethod
    def _already(req: dict) -> str:
        return ("ℹ️ Tu regear de esta CTA ya fue aprobado." if req["status"] == "approved" else "ℹ️ Ya pediste el regear de esta CTA: está esperando al Staff.")

    async def on_ask(self, interaction: discord.Interaction):
        if not PHOTO_SUPPORTED:
            return await _say(interaction, "❌ El bot no puede recibir archivos (falta actualizar discord.py).")
        cta = await self.run(rdb.loaded_cta, self.guild_id)
        if cta is None:
            return await _say(interaction, "Todavía no hay ninguna CTA cerrada para pedir regear.")
        req = await self.run(rdb.active_request, cta["cta_id"], interaction.user.id)
        if req:
            return await _say(interaction, self._already(req))
        ev = await self.evaluate(interaction.user, cta)
        if "error" not in ev:
            return await interaction.response.send_modal(DeathModal(self, cta["cta_id"]))
        if ev.get("rules"):                                   # quizás lo aprobaron recién: se mira la lista de la web antes de decir que no
            await interaction.response.defer(ephemeral=True, thinking=True)
            try:
                if await self.refresh():
                    ev = await self.evaluate(interaction.user, cta)
                    await self.update_panel()
            except compoweb.WebError as exc:
                print(f"[regear] no pude leer la lista de la web: {explain(exc)}")
            if "error" not in ev:
                return await _say(interaction, "✅ Tu slot tiene regear aprobado (se acaba de actualizar la lista). Tocá **Pedir regear** de nuevo.")
        await _say(interaction, f"❌ {ev['error']}")

    async def on_photo(self, interaction: discord.Interaction, cta_id: int, files) -> None:
        img = next((a for a in files if (getattr(a, "content_type", None) or "").split(";")[0] in IMAGE_EXT), None)
        if img is None:
            return await _say(interaction, "❌ Tiene que ser una imagen (PNG, JPG, WEBP o GIF). Tocá **Pedir regear** de nuevo.")
        await interaction.response.defer(ephemeral=True, thinking=True)
        cfg, cta = await self.run(rdb.get_config, self.guild_id), await self.run(rdb.loaded_cta, self.guild_id)
        review = self.bot.get_channel(int(cfg["review_channel_id"])) if cfg else None
        if review is None:
            return await _say(interaction, "❌ No encuentro el canal donde el Staff revisa los pedidos. Avisale al Council.")
        if cta is None or cta["cta_id"] != cta_id:
            return await _say(interaction, "❌ Se cerró otra CTA mientras completabas el pedido: el panel ya cambió.")
        try:
            await self.refresh()                              # el monto que vale es el del momento del pedido
        except compoweb.WebError as exc:
            print(f"[regear] sigo con la última lista guardada: {explain(exc)}")
        ev = await self.evaluate(interaction.user, cta)
        if "error" in ev:
            return await _say(interaction, f"❌ {ev['error']}")
        limit = getattr(interaction.guild, "filesize_limit", None)
        if limit and (getattr(img, "size", 0) or 0) > limit:
            return await _say(interaction, f"❌ La foto pesa demasiado (máximo {limit // 1048576} MB).")
        photo_name = "muerte" + IMAGE_EXT[img.content_type.split(";")[0]]
        try:
            attached = [await img.to_file(filename=photo_name)]
        except Exception:
            traceback.print_exc()
            return await _say(interaction, "❌ No pude descargar la foto. Probá de nuevo.")
        png = await self.build_image(ev["build"])
        if png:
            attached.append(discord.File(io.BytesIO(png), filename="build.png"))
        rid = await self.run(rdb.create_request, guild_id=self.guild_id, cta=cta, user_id=interaction.user.id, label=ev["label"], amount=ev["amount"],
                             photo=photo_name, build_image=bool(png))
        if rid is None:
            return await _say(interaction, "ℹ️ Ya pediste el regear de esta CTA.")
        req = {"id": rid, "user_id": interaction.user.id, "cta_title": cta["title"], "label": ev["label"], "amount": ev["amount"], "status": "pending",
               "photo": photo_name, "build_image": bool(png)}
        try:
            msg = await review.send(embeds=self.review_embeds(req), files=attached, view=ReviewView(self), allowed_mentions=NO_MENTIONS)
        except Exception:
            traceback.print_exc()
            await self.run(rdb.drop_request, rid)
            return await _say(interaction, "❌ No pude mandar tu pedido al Staff. Probá de nuevo o avisale al Council.")
        await self.run(rdb.set_message, rid, review.id, msg.id)
        await _say(interaction, f"✅ Pedido enviado: **{ev['label']}**, {coins(ev['amount'])}. Te aviso por privado cuando el Staff lo resuelva.")

    async def build_image(self, build: Optional[dict]) -> Optional[bytes]:
        if not build:
            return None
        try:
            import buildcard
            data = await self.run(compoweb.fetch_build_any_age, build["id"])
            return await buildcard.render_async(data, build["name"])
        except Exception as exc:
            print(f"[regear] sin imagen de la build {build['id']}: {exc!r}")
            return None

    @staticmethod
    def review_embeds(req: dict) -> list:
        state = {"pending": ("Pendiente", discord.Color.orange()), "approved": (f"Aprobado por <@{req.get('decided_by')}>", discord.Color.green()),
                 "rejected": (f"Rechazado por <@{req.get('decided_by')}>", discord.Color.red())}[req["status"]]
        e = discord.Embed(title=f"Regear #{req['id']}", description=f"**{state[0]}**", color=state[1])
        e.add_field(name="Jugador", value=f"<@{req['user_id']}>", inline=True)
        e.add_field(name="Slot", value=req["label"][:1024], inline=True)
        e.add_field(name="Monto", value=coins(req["amount"]) + (f"\n(en la lista: {eco.format_amount(req['list_amount'])})" if req.get("list_amount") else ""), inline=True)
        e.add_field(name="CTA", value=discord.utils.escape_markdown(req["cta_title"])[:1024], inline=False)
        if req.get("reject_reason"):
            e.add_field(name="Razón", value=req["reject_reason"][:1024], inline=False)
        if req.get("decided_at"):
            e.add_field(name="Resuelto", value=f"<t:{int(datetime.fromisoformat(req['decided_at']).timestamp())}:f>", inline=False)
        e.set_image(url=f"attachment://{req['photo']}")
        out = [e]
        if req["build_image"]:
            b = discord.Embed(title="Build del slot", color=state[1])
            b.set_image(url="attachment://build.png")
            out.append(b)
        return out

    async def on_review(self, interaction: discord.Interaction, approve: bool):
        if not is_staff_or_council(interaction.user):
            return await _say(interaction, "🔒 Solo el Staff puede resolver los regear.")
        req = await self.run(rdb.by_message, interaction.message.id)
        if req is None:
            return await _say(interaction, "❌ No encuentro este pedido.")
        if req["status"] != "pending":
            return await self.on_decide(interaction, approve)     # ya resuelto: avisa y deja el mensaje al día
        await interaction.response.send_modal(ApproveModal(self, req["amount"]) if approve else RejectModal(self))

    async def on_decide(self, interaction: discord.Interaction, approve: bool, amount: Optional[int] = None,
                        reason: Optional[str] = None):
        if not is_staff_or_council(interaction.user):
            return await _say(interaction, "🔒 Solo el Staff puede resolver los regear.")
        await interaction.response.defer(ephemeral=True, thinking=True)
        req = await self.run(rdb.by_message, interaction.message.id)
        if req is None:
            return await _say(interaction, "❌ No encuentro este pedido.")
        applied, req = await self.run(rdb.decide, req["id"], approve, interaction.user.id, amount, reason)
        try:
            await interaction.message.edit(embeds=self.review_embeds(req), view=None)     # queda como registro, sin botones y con las fotos
        except Exception:
            traceback.print_exc()
        if not applied:
            return await _say(interaction, f"ℹ️ Este pedido ya estaba {'aprobado' if req['status'] == 'approved' else 'rechazado'} por <@{req['decided_by']}>.")
        aviso = ""
        try:
            user = self.bot.get_user(req["user_id"]) or await self.bot.fetch_user(req["user_id"])
            await user.send(f"✅ Tu regear de **{req['cta_title']}** fue aprobado: {coins(req['amount'])} en tu balance." if approve
                            else f"❌ Tu regear de **{req['cta_title']}** fue rechazado.\n**Razón:** {req['reject_reason']}\nSi lo podés corregir, pedilo de nuevo.")
        except Exception:
            aviso = " No pude avisarle por privado (puede tener los mensajes cerrados)."
        await _say(interaction, (f"✅ Regear pagado: {coins(req['amount'])} a <@{req['user_id']}>." if approve
                                 else f"Regear de <@{req['user_id']}> rechazado. Puede volver a pedirlo.") + aviso)

    # ---------- comandos ----------
    regear = app_commands.Group(name="regear", description="(Staff) Qué builds, slots, parties y bombs tienen regear", guild_only=True)

    async def _set(self, interaction: discord.Interaction, kind: str, ref: str, name: str, monto: Optional[str]):
        """Guarda (o quita, con monto None) una aprobación en la web y refresca el panel."""
        try:
            amount = eco.parse_amount_short(monto) if monto is not None else None
        except eco.AmountError as exc:
            return await _say(interaction, f"❌ {exc}")
        try:
            await self.run(_web, "bot_regear_set", p_kind=kind, p_ref=ref, p_amount=amount, p_name=interaction.user.display_name[:60])
            await self.refresh()
        except compoweb.WebError as exc:
            return await _say(interaction, f"❌ {explain(exc)}")
        await self.update_panel()
        label = f"{RULE_LABEL[kind]} **{discord.utils.escape_markdown(name)}**"
        await _say(interaction, f"✅ {label}: regear de **{coins(amount)}**." if amount else f"✅ {label}: ya no tiene regear.")

    async def _start(self, interaction: discord.Interaction) -> Optional[dict]:
        """Permiso, defer y lista al día de la web. None si ya se respondió con el error."""
        if not is_staff_or_council(interaction.user):
            await _say(interaction, "🔒 Solo el Staff puede usar este comando.")
            return None
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            await self.refresh()
        except compoweb.WebError as exc:
            await _say(interaction, f"❌ {explain(exc)}")
            return None
        return await self.run(rdb.get_cache, self.guild_id)

    @staticmethod
    def _find(items, text: str) -> Optional[dict]:
        """Por id (lo que manda el autocompletado) o por nombre."""
        return next((x for x in items if str(x["id"]) == text), None) or next((x for x in items if x["name"].casefold() == text.strip().casefold()), None)

    @regear.command(name="build", description="(Staff) Aprueba una build para regear, en cualquier composición")
    @app_commands.describe(build="Build de la web de Smogg", monto="Wuju Coins que se pagan (acepta 500k, 1.5m)")
    async def cmd_build(self, interaction: discord.Interaction, build: str, monto: str):
        data = await self._start(interaction)
        if data is None:
            return
        b = self._find(data["builds"], build)
        if b is None:
            return await _say(interaction, "❌ No encuentro esa build en la web de Smogg. Elegila de la lista.")
        await self._set(interaction, "build", b["id"], b["name"], monto)

    @regear.command(name="party", description="(Staff) Aprueba todos los slots de una party de una composición")
    @app_commands.describe(compo="Composición de la web de Smogg", party="Número de party", monto="Wuju Coins que se pagan (acepta 500k, 1.5m)")
    async def cmd_party(self, interaction: discord.Interaction, compo: str, party: int, monto: str):
        data = await self._start(interaction)
        if data is None:
            return
        c = self._find(data["comps"], compo)
        if c is None or not 1 <= party <= len(c["parties"]):
            return await _say(interaction, "❌ No encuentro esa composición en la web de Smogg." if c is None else f"❌ **{c['name']}** tiene {len(c['parties'])} parties.")
        await self._set(interaction, "party", c["parties"][party - 1]["id"], f"{c['name']} · P{party}", monto)

    @regear.command(name="slot", description="(Staff) Aprueba un slot puntual de una composición")
    @app_commands.describe(compo="Composición de la web de Smogg", party="Número de party", posicion="Posición dentro de la party",
                           monto="Wuju Coins que se pagan (acepta 500k, 1.5m)")
    async def cmd_slot(self, interaction: discord.Interaction, compo: str, party: int, posicion: int, monto: str):
        data = await self._start(interaction)
        if data is None:
            return
        c = self._find(data["comps"], compo)
        if c is None:
            return await _say(interaction, "❌ No encuentro esa composición en la web de Smogg.")
        slots = c["parties"][party - 1]["slots"] if 1 <= party <= len(c["parties"]) else []
        if not 1 <= posicion <= len(slots):
            return await _say(interaction, f"❌ **{c['name']}** no tiene la posición P{party}-{posicion}.")
        await self._set(interaction, "slot", slots[posicion - 1], f"{c['name']} · P{party}-{posicion}", monto)

    @regear.command(name="bomb", description="(Staff) Aprueba una bomb para regear")
    @app_commands.describe(bomb="Bomb de /bomb", monto="Wuju Coins que se pagan (acepta 500k, 1.5m)")
    async def cmd_bomb(self, interaction: discord.Interaction, bomb: str, monto: str):
        if await self._start(interaction) is None:
            return
        b = await self.run(bdb.find_bomb, self.guild_id, bomb)
        if b is None:
            return await _say(interaction, "❌ No existe esa bomb. Mirá `/bomb listar`.")
        await self._set(interaction, "bomb", str(b["id"]), b["name"], monto)

    @regear.command(name="quitar", description="(Staff) Saca una aprobación de regear")
    @app_commands.describe(aprobado="Elegila de la lista")
    async def cmd_quitar(self, interaction: discord.Interaction, aprobado: str):
        data = await self._start(interaction)
        if data is None:
            return
        r = next((r for r in await self.named_rules(data) if r["key"] == aprobado), None)
        if r is None:
            return await _say(interaction, "❌ Elegí una aprobación de la lista.")
        await self._set(interaction, r["kind"], r["ref"], r["name"], None)

    @regear.command(name="lista", description="(Staff) Todo lo que tiene regear aprobado y su monto")
    async def cmd_lista(self, interaction: discord.Interaction):
        data = await self._start(interaction)
        if data is None:
            return
        rules = await self.named_rules(data)
        if not rules:
            return await _say(interaction, "Todavía no hay nada aprobado. Se aprueba en la web (Guild → Regear) o con `/regear`.")
        e = discord.Embed(title="Regear aprobado", color=discord.Color.gold())
        for kind, label in RULE_LABEL_PLURAL.items():
            lines = [f"{r['name']}: **{eco.format_amount(r['amount'])}**" for r in rules if r["kind"] == kind]
            if lines:
                e.add_field(name=label, value=_fit(lines, 1000), inline=False)
        e.set_footer(text="Montos en Wuju Coins · si a un slot le tocan varios, vale slot, después party, después build")
        await interaction.followup.send(embed=e, ephemeral=True, allowed_mentions=NO_MENTIONS)

    async def named_rules(self, data: dict) -> list:
        """Aprobaciones con nombre legible: [{key, kind, ref, name, amount}]. Las de cosas que ya no existen quedan como «(ya no existe)»."""
        names = {("build", b["id"]): b["name"] for b in data["builds"]}
        for c in data["comps"]:
            for pn, p in enumerate(c["parties"], start=1):
                names[("party", p["id"])] = f"{c['name']} · P{pn}"
                names.update({("slot", s): f"{c['name']} · P{pn}-{n}" for n, s in enumerate(p["slots"], start=1)})
        names.update({("bomb", str(b["id"])): b["name"] for b in await self.run(bdb.list_bombs, self.guild_id)})
        out = [{"key": f"{k}:{ref}", "kind": k, "ref": ref, "name": names.get((k, ref), "(ya no existe)"), "amount": n}
               for (k, ref), n in rdb.rule_map(data).items()]
        return sorted(out, key=lambda r: (r["kind"], r["name"].casefold()))

    # ---------- autocompletado (de la copia guardada: no consulta la web) ----------
    async def _choices(self, current: str, items) -> list:
        cur = (current or "").casefold()
        return [app_commands.Choice(name=n[:100], value=v[:100]) for n, v in items if cur in n.casefold()][:25]

    @cmd_build.autocomplete("build")
    async def ac_build(self, interaction: discord.Interaction, current: str):
        return await self._choices(current, [(b["name"], b["id"]) for b in (await self.run(rdb.get_cache, self.guild_id))["builds"]])

    async def ac_compo(self, interaction: discord.Interaction, current: str):
        return await self._choices(current, [(c["name"], c["id"]) for c in (await self.run(rdb.get_cache, self.guild_id))["comps"]])

    @cmd_bomb.autocomplete("bomb")
    async def ac_bomb(self, interaction: discord.Interaction, current: str):
        return await self._choices(current, [(b["name"], b["name"]) for b in await self.run(bdb.list_bombs, self.guild_id)])

    @cmd_quitar.autocomplete("aprobado")
    async def ac_quitar(self, interaction: discord.Interaction, current: str):
        rules = await self.named_rules(await self.run(rdb.get_cache, self.guild_id))
        return await self._choices(current, [(f"{RULE_LABEL[r['kind']]}: {r['name']} ({eco.format_amount(r['amount'])})", r["key"]) for r in rules])

    for _cmd in (cmd_party, cmd_slot):
        _cmd.autocomplete("compo")(ac_compo)
    del _cmd


def _fit(lines: list, size: int) -> str:
    """Une las líneas que entran en `size` caracteres y avisa cuántas quedaron afuera."""
    out, used = [], 0
    for i, ln in enumerate(lines):
        ln = "• " + ln
        if used + len(ln) + 1 > size:
            out.append(f"… y {len(lines) - i} más.")
            break
        out.append(ln)
        used += len(ln) + 1
    return "\n".join(out)[:1024]


async def setup_regear(bot, db_path: str, guild_id: int) -> RegearCog:
    cog = RegearCog(bot, db_path, guild_id)
    await bot.add_cog(cog, guilds=[discord.Object(id=guild_id)])
    return cog
