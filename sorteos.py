"""/sorteo — sorteos con botón para anotarse (capa de Discord). La lógica y el estado están en sorteos_db.py.

Un chequeo cada pocos segundos atiende los sorteos vencidos (con la hora real), así que no se atrasa por reinicios, reconexiones
ni relojes suspendidos, y el resultado se guarda ANTES de anunciarlo: un fallo al anunciar se reintenta sin volver a sortear."""
import asyncio
import re
import traceback
from datetime import datetime, timedelta, timezone
from typing import Iterable, List, Optional, Sequence

import discord
from discord import app_commands
from discord.ext import commands, tasks

import economy_db as eco
import mainrole_db as mdb
import sorteos_db as sdb
from permisos import is_council_or_admin as can_manage
from memberguard import button_block_reason

NO_MENTIONS = discord.AllowedMentions.none()
REFRESH_SECONDS = 5
MAX_ROLES = 15               # roles permitidos por sorteo (entran en un campo del panel)
MAX_HOURS = 24 * 30          # un tiempo enorme rompía la cuenta de la fecha (OverflowError); tope de 30 días


def _staff_role_id(bot) -> Optional[int]:
    return getattr(bot, "staff_role_id", None)


def parse_duration_hhmm(text: str) -> Optional[tuple]:
    if ":" not in text:
        return None
    parts = text.split(":")
    if len(parts) != 2:
        return None
    try:
        h, m = int(parts[0]), int(parts[1])
    except ValueError:
        return None
    if h < 0 or m < 0 or m > 59 or h > MAX_HOURS:
        return None
    return h, m


def mentions(role_ids: Iterable[int]) -> str:
    return ", ".join(f"<@&{rid}>" for rid in role_ids)


def main_names(role_ids: Iterable[int]) -> str:
    return ", ".join(mdb.role_name(rid) for rid in role_ids)


def parse_mains(text: str) -> tuple:
    """'Healer, Tank' (o menciones @Healer) → ([ids de rol main], [lo que no se reconoció])."""
    by_name = {name.casefold(): rid for rid, name in mdb.MAIN_ROLES.items()}
    found, bad = [], []
    for part in re.sub(r"(<@&\d+>)", r",\1,", text).split(","):
        part = part.strip()
        if not part:
            continue
        m = re.fullmatch(r"<@&(\d+)>", part)
        rid = int(m.group(1)) if m else by_name.get(part.lstrip("@").casefold())
        if rid not in mdb.MAIN_ROLES:
            bad.append(part)
        elif rid not in found:
            found.append(rid)
    return found, bad


async def main_autocomplete(interaction: discord.Interaction, current: str) -> List[app_commands.Choice]:
    """Completa el último rol de la lista y conserva los ya escritos, así se pueden poner varios separados por coma."""
    head, _, last = current.rpartition(",")
    chosen, _bad = parse_mains(head)
    last = last.strip().casefold()
    out = []
    for rid, name in mdb.MAIN_ROLES.items():
        if rid not in chosen and last in name.casefold():
            text = main_names(chosen + [rid])
            if len(text) <= 100:                               # tope de Discord para una sugerencia
                out.append(app_commands.Choice(name=text, value=text))
    return out[:25]


async def _say(interaction: discord.Interaction, text: str):
    try:
        if interaction.response.is_done():
            return await interaction.followup.send(text, ephemeral=True, allowed_mentions=NO_MENTIONS)
        return await interaction.response.send_message(text, ephemeral=True, allowed_mentions=NO_MENTIONS)
    except Exception:
        traceback.print_exc()


class GiveawayJoinView(discord.ui.View):
    """Botón persistente (mismo custom_id de siempre, así sirven los sorteos ya publicados)."""
    def __init__(self, cog: Optional["SorteosCog"] = None, disabled: bool = False):
        super().__init__(timeout=None)
        self.cog = cog
        if disabled:
            for child in self.children:
                child.disabled = True

    @discord.ui.button(label="🎟️ Anotarme", style=discord.ButtonStyle.success, custom_id="giveaway_join_btn")
    async def join(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.on_join(interaction)


class SorteosCog(commands.Cog):
    def __init__(self, bot: commands.Bot, db_path: str, guild_id: int, staff_role_id: int):
        self.bot, self.db_path, self.guild_id, self.staff_role_id = bot, db_path, guild_id, staff_role_id
        self._dirty: set = set()
        self._last_refresh: dict = {}
        self._busy: set = set()

    async def cog_load(self):
        await self.run(sdb.init_schema)
        await self.run(mdb.init_schema)                        # el filtro por main lee esa tabla
        self.bot.add_view(GiveawayJoinView(self))
        if not self.ticker.is_running():
            self.ticker.start()

    async def cog_unload(self):
        self.ticker.cancel()

    async def run(self, fn, *args, **kwargs):
        return await asyncio.to_thread(fn, self.db_path, *args, **kwargs)

    # ---------- permisos ----------
    def _can_create(self, member) -> bool:
        return can_manage(member) or any(getattr(r, "id", None) == self.staff_role_id for r in getattr(member, "roles", []))

    # ---------- panel ----------
    def embed(self, g: sdb.Giveaway, entrants: Optional[int] = None, winners: Optional[List[int]] = None, finished: bool = False,
              note: Optional[str] = None) -> discord.Embed:
        end_unix = int(g.end_at.timestamp())
        n = len(g.entrants) if entrants is None else entrants
        emb = discord.Embed(title="🕳️ Sorteo del topo" if not finished else "🕳️ Sorteo finalizado",
                            description="Tocá el botón para anotarte." if not finished else "Este sorteo ya terminó.",
                            color=discord.Color.gold() if not finished else discord.Color.dark_grey())
        emb.add_field(name="🎁 Premio", value=f"`{g.prize}`", inline=False)
        emb.add_field(name="🏆 Ganadores", value=str(g.winners_count), inline=True)
        if g.spins:
            emb.add_field(name="🎰 Tiradas de Wujupón por ganador", value=str(g.spins), inline=True)
        if g.bal:
            emb.add_field(name="💰 Balance por ganador", value=f"`{eco.format_amount(g.bal)}`", inline=True)
        if g.closed:
            emb.add_field(name="🔒 Solo jugadores anotados", value="Participan únicamente los elegidos al crear el sorteo.", inline=True)
        if g.role_ids:
            emb.add_field(name="🔒 Solo con el rol" if len(g.role_ids) == 1 else "🔒 Solo con alguno de estos roles",
                          value=mentions(g.role_ids), inline=True)
        if g.main_roles:
            emb.add_field(name="⚔ Solo con rol main", value=main_names(g.main_roles), inline=True)
        if finished:
            emb.add_field(name="👥 Anotados", value=str(n), inline=True)
            if winners:
                emb.add_field(name="🎉 Ganadores del sorteo", value="\n".join(f"{i}. <@{uid}>" for i, uid in enumerate(winners, start=1)), inline=False)
            elif note:
                emb.add_field(name="Resultado", value=note, inline=False)
        else:
            emb.add_field(name="⏳ Termina", value=f"<t:{end_unix}:t> (<t:{end_unix}:R>)", inline=False)
            emb.add_field(name="👥 Anotados", value=str(n), inline=True)
        emb.set_footer(text="Smogg Sorteos System")
        return emb

    async def _channel(self, channel_id: int):
        ch = self.bot.get_channel(channel_id)
        if ch is None:
            try:
                ch = await self.bot.fetch_channel(channel_id)
            except Exception:
                return None
        return ch if hasattr(ch, "send") and hasattr(ch, "fetch_message") else None

    # ---------- /sorteo ----------
    @app_commands.command(name="sorteo", description="Crear sorteo (Staff y Council)")
    @app_commands.describe(premio="Qué se sortea (texto libre)", tiempo="Duración en H:M (ej: 0:30, 2:00, 6:10)",
                           ganadores=f"Cantidad de ganadores (1 a {sdb.MAX_WINNERS}). Por defecto 1",
                           rol="(Opcional) Si lo ponés, solo pueden anotarse y ganar quienes tengan este rol",
                           anotar_rol="Con «rol»: anota solo a todos los que tengan alguno de los roles (no hace falta tocar el botón)",
                           otros_roles="(Opcional) Más roles que también pueden anotarse: mencionalos (@rol1 @rol2 ...). Alcanza con tener uno",
                           main="(Opcional) Solo se anotan quienes tengan este rol main. Varios separados por coma: Healer, Tank",
                           bal="(Opcional) Balance que se le acredita a cada ganador al sortear (ej: 5.000.000 o 5m)",
                           tiradas="(Opcional) Total de tiradas de Wujupón a repartir entre los ganadores (ej: 5 tiradas y 5 ganadores = 1 c/u)",
                           jugadores="(Opcional) Mencioná a los jugadores (@a @b ...): quedan anotados y solo ellos participan")
    @app_commands.autocomplete(main=main_autocomplete)
    @app_commands.guild_only()
    async def sorteo(self, interaction: discord.Interaction, premio: str, tiempo: str,
                     ganadores: app_commands.Range[int, 1, sdb.MAX_WINNERS] = 1, rol: Optional[discord.Role] = None, bal: Optional[str] = None,
                     anotar_rol: bool = False, tiradas: Optional[app_commands.Range[int, 1, 1000]] = None, jugadores: Optional[str] = None,
                     otros_roles: Optional[str] = None, main: Optional[str] = None):
        if interaction.guild is None or not isinstance(interaction.user, discord.Member):
            return await _say(interaction, "❌ Este comando solo funciona dentro del servidor.")
        if not self._can_create(interaction.user):
            return await _say(interaction, "❌ Solo el **Staff** y el **Council** pueden crear sorteos.")
        if not premio or not premio.strip():
            return await _say(interaction, "❌ El premio no puede estar vacío.")
        dur = parse_duration_hhmm(tiempo.strip())
        if dur is None:
            return await _say(interaction, "❌ Tiempo inválido.\nUsá `H:M` (ej: `0:30`, `2:00`, `6:10`).")
        h, m = dur
        if h == 0 and m == 0:
            return await _say(interaction, "❌ La duración tiene que ser mayor a `0:00`.")
        roles = [rol] if rol is not None else []
        if otros_roles is not None and otros_roles.strip():
            extra = [interaction.guild.get_role(int(x)) for x in dict.fromkeys(re.findall(r"<@&(\d+)>", otros_roles))]
            leftover = re.sub(r"<@&\d+>|[\s,]", "", otros_roles)
            if leftover or not extra or None in extra:
                return await _say(interaction, "❌ No reconocí todos los roles de **otros_roles**. Mencionalos así: `@rol1 @rol2`.")
            roles += [r for r in extra if rol is None or r.id != rol.id]
        if any(r.id == interaction.guild.id for r in roles):
            return await _say(interaction, "❌ Elegí un rol del servidor (no @everyone).")
        if len(roles) > MAX_ROLES:
            return await _say(interaction, f"❌ Podés poner hasta **{MAX_ROLES}** roles por sorteo.")
        role_ids = [r.id for r in roles]
        mains: List[int] = []
        if main is not None and main.strip():
            mains, bad = parse_mains(main)
            if bad or not mains:
                return await _say(interaction, f"❌ No reconocí estos roles main: **{discord.utils.escape_markdown(', '.join(bad) or main)[:300]}**.\n"
                                               f"Opciones (separadas por coma): {main_names(mdb.MAIN_ROLES)}.")
        if anotar_rol and not roles:
            return await _say(interaction, "❌ Para anotar a la gente del rol tenés que elegir también el **rol**.")
        players: List[int] = []
        if jugadores is not None and jugadores.strip():
            if anotar_rol:
                return await _say(interaction, "❌ Usá **jugadores** o **anotar_rol**, no los dos juntos.")
            for uid in dict.fromkeys(int(x) for x in re.findall(r"\d{15,20}", jugadores)):
                member = interaction.guild.get_member(uid)
                if member is None:
                    try:
                        member = await interaction.guild.fetch_member(uid)
                    except Exception:
                        member = None
                if member is not None and not member.bot:
                    players.append(uid)
            if not players:
                return await _say(interaction, "❌ No encontré jugadores válidos en **jugadores**. Mencionalos así: `@jugador1 @jugador2`.")
        bal_amount = 0
        if bal is not None and bal.strip():
            try:
                bal_amount = eco.parse_amount_short(bal)
            except eco.AmountError as exc:
                return await _say(interaction, f"❌ Balance inválido: {exc}")
        spins_each = 0
        if tiradas:
            if int(tiradas) % int(ganadores):
                return await _say(interaction, f"❌ Las **{tiradas}** tiradas tienen que repartirse en partes iguales entre los "
                                               f"**{ganadores}** ganadores (ej: 5 tiradas y 5 ganadores = 1 cada uno).")
            spins_each = int(tiradas) // int(ganadores)
        end_at = datetime.now(timezone.utc) + timedelta(hours=h, minutes=m)
        await interaction.response.defer(ephemeral=True)
        role_id = role_ids[0] if role_ids else None
        draft = sdb.Giveaway(0, premio.strip(), end_at, interaction.channel.id, interaction.user.id, interaction.guild.id, int(ganadores), "open",
                             bal=bal_amount, role_id=role_id, spins=spins_each, closed=bool(players),
                             extra_roles=role_ids[1:], main_roles=mains)
        try:
            msg = await interaction.channel.send(embed=self.embed(draft), view=GiveawayJoinView(self))
        except Exception:
            traceback.print_exc()
            return await _say(interaction, "❌ No pude publicar el sorteo. Revisá que el bot pueda enviar mensajes en este canal.")
        try:
            await self.run(sdb.create, message_id=msg.id, prize=draft.prize, end_at=end_at, channel_id=interaction.channel.id,
                           creator_id=interaction.user.id, guild_id=interaction.guild.id, winners_count=int(ganadores), role_id=role_id, bal=bal_amount, auto_role=bool(anotar_rol),
                           spins=spins_each, closed=bool(players), extra_roles=role_ids[1:], main_roles=mains)
        except Exception:
            traceback.print_exc()
            try:
                await msg.delete()
            except Exception:
                pass
            return await _say(interaction, "❌ No pude guardar el sorteo en la base de datos, así que lo cancelé. Avisale a un administrador.")
        auto_n = 0
        if anotar_rol:
            auto_n = await self.auto_enroll(msg.id, interaction.guild, role_ids, mains)
            if auto_n:
                self._dirty.add(msg.id)
        if players:
            await self.run(sdb.add_entrants_bulk, msg.id, players)
            self._dirty.add(msg.id)
        await _say(interaction, f"✅ Sorteo creado. Premio: `{draft.prize}` · Ganadores: {ganadores}"
                             + (f" · Solo con el rol {' o '.join(r.name for r in roles)}" if roles else "")
                             + (f" · Solo con main {main_names(mains)}" if mains else "")
                             + (f" · Balance por ganador: {eco.format_amount(bal_amount)}" if bal_amount else "")
                             + (f" · Tiradas de Wujupón por ganador: {spins_each}" if spins_each else "")
                             + (f" · Anotados con el rol: {auto_n}" if anotar_rol else "")
                             + (f" · Solo jugadores anotados: {len(players)}" if players else "") + f" · Termina: <t:{int(end_at.timestamp())}:R>")

    @staticmethod
    def role_members(guild: discord.Guild, role_ids: Iterable[int]) -> set:
        """IDs de quienes tienen al menos uno de los roles (sin bots)."""
        found = (guild.get_role(rid) for rid in role_ids)
        return {m.id for role in found if role is not None for m in role.members if not m.bot}

    async def with_main(self, user_ids: Iterable[int], main_roles: Sequence[int]) -> List[int]:
        """Los que tienen cargado uno de esos roles main (todos si no se pide main). Un error de la base se propaga:
        no puede confundirse con «nadie tiene main» y dejar el sorteo sin participantes."""
        if not main_roles:
            return list(user_ids)
        mains = await self.run(sdb.main_roles_of, user_ids)
        return [uid for uid in user_ids if mains.get(uid) in main_roles]

    async def auto_enroll(self, message_id: int, guild: discord.Guild, role_ids: Iterable[int], main_roles: Sequence[int] = ()) -> int:
        """Anota a todos los que tienen alguno de los roles (sin bots) y, si se pide, uno de los main. Devuelve cuántos se sumaron."""
        ids = await self.with_main(sorted(self.role_members(guild, role_ids)), main_roles)
        return await self.run(sdb.add_entrants_bulk, message_id, ids) if ids else 0

    # ---------- anotarse ----------
    async def on_join(self, interaction: discord.Interaction):
        if interaction.guild is None or not isinstance(interaction.user, discord.Member):
            return await _say(interaction, "❌ Solo disponible en el servidor.")
        if interaction.message is None:
            return await _say(interaction, "❌ No pude leer el mensaje del sorteo.")
        if interaction.user.bot:
            return await _say(interaction, "❌ Los bots no pueden participar.")
        blocked = await button_block_reason(self.bot, interaction.user)          # Miembro + registrado (admins exentos)
        if blocked:
            return await _say(interaction, blocked)
        g = await self.run(sdb.get, interaction.message.id)
        if g is not None and g.role_ids and not any(r.id in g.role_ids for r in interaction.user.roles):
            return await _say(interaction, f"🔒 Este sorteo es solo para quienes tienen el rol {mentions(g.role_ids)}." if len(g.role_ids) == 1
                              else f"🔒 Este sorteo es solo para quienes tienen alguno de estos roles: {mentions(g.role_ids)}.")
        if g is not None and g.main_roles:
            try:
                mine = (await self.run(sdb.main_roles_of, [interaction.user.id])).get(interaction.user.id)
            except Exception:
                traceback.print_exc()
                return await _say(interaction, "❌ No pude leer tu rol main. Probá de nuevo en unos segundos.")
            if mine not in g.main_roles:
                yours = f"Tu main es **{mdb.role_name(mine)}**." if mine else "No tenés rol main cargado."
                return await _say(interaction, f"⚔ Este sorteo es solo para quienes tienen de main: **{main_names(g.main_roles)}**. {yours} "
                                               "Si está mal, pedile a un reclutador o al staff que lo corrija.")
        if g is not None and g.closed:
            if interaction.user.id in g.entrants:
                return await _say(interaction, "✅ Ya estabas anotado.")
            return await _say(interaction, "🔒 Este sorteo es solo para los jugadores anotados al crearlo.")
        try:
            res = await self.run(sdb.add_entrant, interaction.message.id, interaction.user.id)
        except Exception:
            traceback.print_exc()
            return await _say(interaction, "❌ No pude guardar tu inscripción. Probá de nuevo en unos segundos.")
        if res == "notfound":
            return await _say(interaction, "❌ Este sorteo ya terminó o no está activo.")
        if res == "closed":
            return await _say(interaction, "⏰ Llegaste tarde, el sorteo ya terminó.")
        if res == "already":
            return await _say(interaction, "✅ Ya estabas anotado.")
        self._dirty.add(interaction.message.id)
        await _say(interaction, "✅ Listo, quedaste anotado.")

    # ---------- chequeo periódico ----------
    @tasks.loop(seconds=REFRESH_SECONDS)
    async def ticker(self):
        try:
            await self.process_due()
            await self.refresh_dirty()
        except Exception:
            traceback.print_exc()

    @ticker.before_loop
    async def _before_ticker(self):
        await self.bot.wait_until_ready()

    async def refresh_dirty(self):
        for mid in list(self._dirty):
            self._dirty.discard(mid)
            g = await self.run(sdb.get, mid)
            if g is None or g.state != "open":
                continue
            ch = await self._channel(g.channel_id)
            if ch is None:
                continue
            try:
                await ch.get_partial_message(mid).edit(embed=self.embed(g)) if hasattr(ch, "get_partial_message") else None
            except Exception as exc:
                print(f"Sorteo {mid}: no pude actualizar el contador: {exc!r}")

    async def process_due(self, now: Optional[datetime] = None) -> int:
        done = 0
        for mid in await self.run(sdb.pending, now):
            if mid in self._busy:
                continue
            self._busy.add(mid)
            try:
                if await self.process_one(mid, now):
                    done += 1
            except Exception:
                traceback.print_exc()
            finally:
                self._busy.discard(mid)
        return done

    async def valid_entrants(self, guild: discord.Guild, entrants, role_ids: Sequence[int] = (), main_roles: Sequence[int] = ()) -> List[int]:
        """Siguen en el servidor, no son bots y (si el sorteo los pide) todavía tienen alguno de los roles y de los main. Un error pasajero de Discord NO descarta a nadie (solo «no existe» lo descarta)."""
        valid = []
        for uid in entrants:
            member = guild.get_member(uid)
            if member is None:
                try:
                    member = await guild.fetch_member(uid)
                except discord.NotFound:
                    member = None
                except Exception as exc:
                    print(f"Sorteo: no pude verificar a {uid} ({exc!r}); lo dejo participar.")
                    valid.append(uid)
                    continue
            if member is not None and not member.bot and (not role_ids or any(r.id in role_ids for r in member.roles)):
                valid.append(uid)
        return await self.with_main(valid, main_roles)

    async def process_one(self, message_id: int, now: Optional[datetime] = None) -> bool:
        g = await self.run(sdb.get, message_id)
        if g is None:
            return False
        if g.state == "open":
            guild = self.bot.get_guild(g.guild_id)
            ch = await self._channel(g.channel_id) if guild is not None else None
            if guild is None or ch is None:
                return False                                   # sigue abierto: se reintenta en el próximo ciclo
            if not await self.run(sdb.claim_draw, message_id, now):
                return False
            try:
                entrants = set(g.entrants)
                if g.auto_role:                               # también los que recibieron el rol mientras corría el sorteo
                    entrants |= self.role_members(guild, g.role_ids)
                valid = await self.valid_entrants(guild, sorted(entrants), g.role_ids, g.main_roles)
                g = await self.run(sdb.record_result, message_id, valid)
            except Exception:
                traceback.print_exc()
                await self.run(sdb.release_claim, message_id)
                return False
            if g is None:
                return False
        if g.state != "announcing":
            return False
        return await self.announce(g)

    async def announce(self, g: sdb.Giveaway) -> bool:
        """Muestra el resultado ya guardado. Si falla algo, queda en 'announcing' y se reintenta (sin volver a sortear)."""
        ch = await self._channel(g.channel_id)
        if ch is None:
            return False
        no_pings = NO_MENTIONS
        if g.outcome == "no_entrants":
            note, text, allowed = "No hubo participantes válidos.", f"📭 Sorteo de `{g.prize}` cancelado: no se anotó nadie.", no_pings
        elif g.outcome == "insufficient":
            note = f"Se pidieron {g.winners_count} ganadores pero solo hay {g.valid_count} participantes válidos."
            text = (f"⚠️ No se pudo sortear `{g.prize}`: se pidieron **{g.winners_count}** ganadores y solo hay **{g.valid_count}** participantes válidos. "
                    f"<@{g.creator_id}>, creá el sorteo de nuevo con menos ganadores si querés repetirlo.")
            allowed = discord.AllowedMentions(users=[discord.Object(id=g.creator_id)], roles=False, everyone=False)
        else:
            note = None
            lines = [f"🏆 **¡Sorteo finalizado!** Premio: `{g.prize}`", ""]
            lines += [f"{i}. <@{uid}>" for i, uid in enumerate(g.winners, start=1)]
            lines += ["", f"Participantes válidos: **{g.valid_count}**" + (f" (con el rol {mentions(g.role_ids)})" if g.role_ids else "")
                      + (f" (main {main_names(g.main_roles)})" if g.main_roles else "") + "."]
            if g.outcome == "partial":
                lines.append(f"Se pidieron {g.winners_count} ganadores, pero solo había {len(g.winners)} participantes válidos.")
            text = "\n".join(lines)
            allowed = discord.AllowedMentions(users=[discord.Object(id=u) for u in g.winners], roles=False, everyone=False)
        if g.bal and g.winners:
            try:                                               # idempotente: si el anuncio se reintenta, no se paga dos veces
                res = await asyncio.to_thread(eco.apply_operation, self.db_path, kind="add", actor_id=g.creator_id, user_ids=g.winners,
                                              amount=g.bal, request_key=f"sorteo:{g.message_id}:premio",
                                              reason=f"Premio del sorteo #{g.message_id}")
            except Exception:
                traceback.print_exc()
                return False
            if res.created:
                e = self.bot.get_cog("EconomyCog")
                if e is not None:
                    try:
                        await e.publish_log(res.op_id)
                    except Exception:
                        traceback.print_exc()
            text += f"\n💰 Se acreditó **{eco.format_amount(g.bal)}** a cada ganador."
        if g.spins and g.winners:
            import wujupon_db as wdb
            try:                                               # idempotente por ganador: un reintento no las vuelve a dar
                await asyncio.to_thread(wdb.gift_spins_many, self.db_path, actor_id=g.creator_id, user_ids=g.winners,
                                        count=g.spins, request_key=f"sorteo:{g.message_id}:tiradas",
                                        reason=f"Premio del sorteo #{g.message_id}")
            except Exception:
                traceback.print_exc()
                return False
            text += f"\n🎰 Cada ganador recibió **{g.spins}** tirada(s) de Wujupón."
        try:
            msg = await ch.fetch_message(g.message_id)
            await msg.edit(embed=self.embed(g, entrants=len(g.entrants), winners=g.winners or None, finished=True, note=note),
                           view=GiveawayJoinView(self, disabled=True))
        except Exception as exc:
            if not isinstance(exc, discord.NotFound):          # si borraron el mensaje original igual se anuncia el resultado
                print(f"Sorteo {g.message_id}: no pude editar el panel ({exc!r}); lo reintento.")
                return False
        try:
            await ch.send(text, allowed_mentions=allowed)
        except Exception as exc:
            print(f"Sorteo {g.message_id}: no pude anunciar el resultado ({exc!r}); lo reintento.")
            return False
        await self.run(sdb.finish, g.message_id)
        return True


async def setup_sorteos(bot: commands.Bot, db_path: str, guild_id: int, staff_role_id: int) -> SorteosCog:
    cog = SorteosCog(bot, db_path, guild_id, staff_role_id)
    await bot.add_cog(cog, guilds=[discord.Object(id=guild_id)])
    return cog
