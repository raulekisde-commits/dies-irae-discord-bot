"""/inactividad ranking · /inactividad jugador (Staff y Council): actividad de los miembros de Smogg y Smogged.

  ranking   Lista pública (sin pings) con páginas y un Excel adjunto. Arriba, los que no llegan al mínimo de CTA por semana
            (los más cerca de la expulsión); después los que cumplen y al final los nuevos. Sugiere pases entre guilds
            según las últimas 2 semanas completas.
  jugador   Ficha de una persona con todo el detalle.

La lógica vive en actividad_db.py (sin Discord)."""
import asyncio
import io
import os
import traceback
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

import discord
from discord import app_commands
from discord.ext import commands

import actividad_db as adb
import guildcheck_db as gdb
import registration_db as rdb
from paging import PagedView, chunk
from permisos import MIEMBRO_ROLE_ID, is_staff_or_council

NO_MENTIONS = discord.AllowedMentions.none()
PAGE_SIZE = 8
MAIN_GUILD = rdb.MAIN_GUILD
SISTER_GUILD = next((x.split(":", 1)[0].strip() for x in os.getenv("ALBION_EXTRA_GUILDS", "Smogged:PrAIGLB7QDiq2aARE6brwQ").split(",")
                     if ":" in x), "Smogged")
PERIODOS = [("semana-anterior", "Semana anterior (lunes a lunes UTC)"), ("semana-actual", "Semana actual"),
            ("7", "Últimos 7 días"), ("14", "Últimos 14 días"), ("30", "Últimos 30 días"), ("60", "Últimos 60 días"),
            ("ingreso", "Desde que entró a la guild")]
NIVEL_FILTROS = [("todos", "Todos"), ("bajo-minimo", "Bajo el mínimo de CTA"), ("inactivo", "Inactivos"),
                 ("fuera-cta", "Activos fuera de CTA"), ("cumple", "Cumplen"), ("muy-activo", "Muy activos"), ("nuevo", "Nuevos")]
NIVEL_MAP = {"bajo-minimo": set(adb.BAJO_MINIMO), "inactivo": {"inactivo"}, "fuera-cta": {"fuera_cta"},
             "cumple": {"cumple", "muy_activo"}, "muy-activo": {"muy_activo"}, "nuevo": {"nuevo"}}


def period_bounds(key: str, now: Optional[datetime] = None) -> Tuple[Optional[datetime], datetime, str]:
    now = now or datetime.now(timezone.utc)
    if key == "semana-actual":
        s, _e = gdb.week_bounds(0, now)
        return s, now, "semana actual"
    if key in ("7", "14", "30", "60"):
        return now - timedelta(days=int(key)), now, f"últimos {key} días"
    if key == "ingreso":
        return None, now, "desde que entró"
    s, e = gdb.week_bounds(-1, now)
    return s, e, "semana anterior"


def _ts(dt: Optional[datetime], style: str = "d") -> str:
    return f"<t:{int(dt.timestamp())}:{style}>" if dt else "—"


def _fmt(n: Optional[int]) -> str:
    if n is None:
        return "—"
    for div, suf in ((1_000_000_000, "B"), (1_000_000, "M"), (1_000, "k")):
        if abs(n) >= div:
            return f"{n / div:.1f}{suf}"
    return str(n)


def line(f: adb.Ficha, now: datetime) -> str:
    esc = discord.utils.escape_markdown
    emo, _name = adb.NIVELES.get(f.nivel, ("•", f.nivel))
    dias_g = f"{(now - f.ingreso).days} d en la guild" if f.ingreso else "ingreso desconocido"
    pct = f" ({f.cta_total * 100 // f.cta_pedidas}%)" if f.cta_pedidas else ""
    out = (f"{emo} **{esc(f.char_name or '?')}** · <@{f.user_id}> · {esc(f.guild or '?')} · {dias_g}\n"
           f"   ⚔️ CTA **{f.cta_total}/{f.cta_pedidas}**{pct} (🗡️ {f.cta_kb} killboard · 📝 {f.cta_anotado} anotado)")
    extra = []
    if f.content or f.splits:
        extra.append(f"🎯 content {f.content}" + (f" · splits {f.splits}" if f.splits else ""))
    if f.orbes:
        extra.append(f"🔮 orbes {f.orbes} ({f.orbes_pts} pts)")
    if f.fama_total is not None:
        extra.append(f"⭐ fama +{_fmt(f.fama_total)}")
    if extra:
        out += " · " + " · ".join(extra)
    d = f.dias_sin_actividad(now)
    out += f"\n   🕒 última actividad: {_ts(f.ultima, 'R') if f.ultima else 'sin registros'}" + (f" ({d} d)" if d is not None else "")
    tags = []
    if f.ausencia_activa:
        tags.append(f"🟡 /ausencia hasta {_ts(adb._dt(f.ausencia_activa['hasta']))}")
    elif f.ausencias:
        tags.append(f"🟡 {len(f.ausencias)} /ausencia en el período")
    if f.discord_eco:
        tags.append("🎰 activo en Discord")
    if tags:
        out += " · " + " · ".join(tags)
    return out


class RankingView(PagedView):
    """Páginas del ranking sin tiempo límite (los botones duran hasta que se reinicia el bot) y que puede mover
    cualquiera del Staff o del Council, porque el mensaje es público."""

    def __init__(self, pages: List[discord.Embed]):
        super().__init__(pages, owner_id=None, timeout=None)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if not is_staff_or_council(interaction.user):
            await interaction.response.send_message("🔒 Solo el Staff y el Council pueden mover este ranking.", ephemeral=True)
            return False
        return True


class ActividadCog(commands.Cog):
    inactividad_g = app_commands.Group(name="inactividad", description="(Staff/Council) Actividad e inactividad de los miembros", guild_only=True)

    def __init__(self, bot: commands.Bot, db_path: str, guild_id: int):
        self.bot, self.db_path, self.guild_id = bot, db_path, guild_id

    async def cog_load(self):
        await asyncio.to_thread(adb.init_schema, self.db_path)

    async def run(self, fn, *a, **kw):
        return await asyncio.to_thread(fn, self.db_path, *a, **kw)

    @staticmethod
    async def _say(interaction: discord.Interaction, text: str):
        if interaction.response.is_done():
            return await interaction.followup.send(text, ephemeral=True, allowed_mentions=NO_MENTIONS)
        return await interaction.response.send_message(text, ephemeral=True, allowed_mentions=NO_MENTIONS)

    def _guest_ids(self, guild_id: int) -> set:
        conn = None
        try:
            from dbutil import connect
            conn = connect(self.db_path)
            return {int(r[0]) for r in conn.execute("SELECT user_id FROM guests WHERE guild_id=? AND active=1", (guild_id,))}
        except Exception:
            return set()
        finally:
            if conn is not None:
                conn.close()

    async def _pool(self, guild: discord.Guild) -> List[int]:
        role = guild.get_role(MIEMBRO_ROLE_ID)
        guests = await asyncio.to_thread(self._guest_ids, guild.id)
        return [m.id for m in (role.members if role else []) if not getattr(m, "bot", False) and m.id not in guests]

    async def _gate(self, interaction: discord.Interaction) -> bool:
        if interaction.guild is None or not is_staff_or_council(interaction.user):
            await self._say(interaction, "🔒 Solo el Staff y el Council pueden usar /inactividad.")
            return False
        return True

    # ---------- /inactividad ranking ----------
    @inactividad_g.command(name="ranking", description="(Staff/Council) Ranking de actividad: primero los que no llegan a las CTA pedidas")
    @app_commands.describe(periodo="Qué período mirar (por defecto, la semana anterior)", guild="Smogg, Smogged o las dos",
                           nivel="Mostrar solo un nivel", ausencias="Con o sin /ausencia en el período",
                           dias_sin_actividad="Solo quienes llevan al menos esta cantidad de días sin actividad")
    @app_commands.choices(periodo=[app_commands.Choice(name=n, value=v) for v, n in PERIODOS],
                          guild=[app_commands.Choice(name="Las dos", value="ambas"), app_commands.Choice(name=MAIN_GUILD, value=MAIN_GUILD),
                                 app_commands.Choice(name=SISTER_GUILD, value=SISTER_GUILD)],
                          nivel=[app_commands.Choice(name=n, value=v) for v, n in NIVEL_FILTROS],
                          ausencias=[app_commands.Choice(name="Todos", value="todos"), app_commands.Choice(name="Con /ausencia", value="con"),
                                     app_commands.Choice(name="Sin /ausencia", value="sin")])
    async def ranking(self, interaction: discord.Interaction, periodo: Optional[app_commands.Choice[str]] = None,
                      guild: Optional[app_commands.Choice[str]] = None, nivel: Optional[app_commands.Choice[str]] = None,
                      ausencias: Optional[app_commands.Choice[str]] = None,
                      dias_sin_actividad: Optional[app_commands.Range[int, 1, 365]] = None):
        if not await self._gate(interaction):
            return
        await interaction.response.defer()                    # público
        try:
            await self._ranking(interaction, getattr(periodo, "value", None) or "semana-anterior", getattr(guild, "value", None) or "ambas",
                                getattr(nivel, "value", None) or "todos", getattr(ausencias, "value", None) or "todos", dias_sin_actividad)
        except Exception:
            traceback.print_exc()
            await interaction.followup.send("❌ No pude armar el ranking. Avisale a un administrador.", allowed_mentions=NO_MENTIONS)

    async def _ranking(self, interaction, periodo: str, guild_f: str, nivel_f: str, aus_f: str, dias_min: Optional[int]):
        g = interaction.guild
        now = datetime.now(timezone.utc)
        start, end, label = period_bounds(periodo, now)
        pool = await self._pool(g)
        fichas = await self.run(adb.build, g.id, pool, start, end, now)
        weeks = []
        for off in (-1, -2):                                  # pases entre guilds: últimas 2 semanas completas
            ws, we = gdb.week_bounds(off, now)
            weeks.append(await self.run(adb.build, g.id, pool, ws, we, now))
        sug = adb.sugerencias_guild(weeks, MAIN_GUILD, SISTER_GUILD)
        sin_pj = len(pool) - len(fichas)

        rows = list(fichas.values())
        if guild_f != "ambas":
            rows = [f for f in rows if (f.guild or "").casefold() == guild_f.casefold()]
            sug = {k: [f for f in v if (f.guild or "").casefold() == guild_f.casefold()] for k, v in sug.items()}
        if nivel_f in NIVEL_MAP:
            rows = [f for f in rows if f.nivel in NIVEL_MAP[nivel_f]]
        if aus_f == "con":
            rows = [f for f in rows if f.ausencias or f.ausencia_activa]
        elif aus_f == "sin":
            rows = [f for f in rows if not (f.ausencias or f.ausencia_activa)]
        if dias_min:
            rows = [f for f in rows if (f.dias_sin_actividad(now) is None) or f.dias_sin_actividad(now) >= dias_min]
        rows = adb.ordenar(rows, now)

        titulo = (f"Actividad · {label} ({_ts(start) if start else 'ingreso'} → {_ts(end - timedelta(seconds=1))})"
                  f" · {'Smogg y Smogged' if guild_f == 'ambas' else guild_f}")
        counts: Dict[str, int] = {}
        for f in rows:
            counts[f.nivel] = counts.get(f.nivel, 0) + 1
        resumen = [f"Se piden **{adb.CTA_WEEKLY_MIN} CTA por semana** (proporcional si entró después o si hubo menos CTA). "
                   "Cuenta si aparece en el killboard o si se anotó y estuvo más de 20 min en voz.",
                   "Content, orbes y fama son puntajes aparte. /ausencia y la actividad en Discord solo se mencionan: no cambian nada.", ""]
        resumen += [f"{adb.NIVELES[k][0]} {adb.NIVELES[k][1]}: **{counts[k]}**" for k in adb.NIVELES if counts.get(k)] or ["Nadie con esos filtros."]
        if sin_pj:
            resumen.append(f"\nℹ️ {sin_pj} con rol Miembro sin personaje registrado no se evalúan (`/miembros sin-vincular`).")
        if not any(f.fama for f in rows):
            resumen.append("ℹ️ Todavía no hay dos fotos semanales de fama para este período: la fama aparece cuando se juntan.")
        esc = discord.utils.escape_markdown
        if sug["subir"] or sug["bajar"]:
            resumen += ["", f"**🔁 Pases sugeridos** (últimas 2 semanas completas)"]
            resumen += [f"⬆️ **{esc(f.char_name or '?')}** <@{f.user_id}>: {esc(SISTER_GUILD)} → {esc(MAIN_GUILD)} · CTA {f.cta_total}/{f.cta_pedidas}"
                        for f in sug["subir"][:10]]
            resumen += [f"⬇️ **{esc(f.char_name or '?')}** <@{f.user_id}>: {esc(MAIN_GUILD)} → {esc(SISTER_GUILD)} · CTA {f.cta_total}/{f.cta_pedidas}"
                        + (" · juega otro contenido" if f.otro_contenido else "") for f in sug["bajar"][:10]]
            if len(sug["subir"]) > 10 or len(sug["bajar"]) > 10:
                resumen.append("(La lista completa está en el Excel.)")
        pages = [discord.Embed(title=f"📊 {titulo}"[:256], description="\n".join(resumen)[:4000], color=discord.Color.blurple())]
        for n, part in enumerate(chunk(rows, PAGE_SIZE), 1):
            if not part:
                continue
            emb = discord.Embed(title=f"📊 Ranking · {label}"[:256], description="\n\n".join(line(f, now) for f in part)[:4000],
                                color=discord.Color.red() if part[0].nivel in adb.BAJO_MINIMO else discord.Color.green())
            pages.append(emb)
        for i, emb in enumerate(pages, 1):
            emb.set_footer(text=f"Página {i}/{len(pages)} · {len(rows)} personas")

        data = await asyncio.to_thread(adb.to_xlsx, rows, sug, titulo.replace("<t:", "").replace(":d>", ""), now)
        kw = {}
        if data:
            kw["file"] = discord.File(io.BytesIO(data), filename=f"actividad_{now:%Y-%m-%d}.xlsx")
        view = RankingView(pages)
        msg = await interaction.followup.send(embed=pages[0], view=view, allowed_mentions=NO_MENTIONS, **kw)
        view.message = msg

    # ---------- /inactividad jugador ----------
    @inactividad_g.command(name="jugador", description="(Staff/Council) Ficha de actividad de una persona")
    @app_commands.describe(persona="De quién", periodo="Qué período mirar (por defecto, los últimos 30 días)")
    @app_commands.choices(periodo=[app_commands.Choice(name=n, value=v) for v, n in PERIODOS])
    async def jugador(self, interaction: discord.Interaction, persona: discord.Member,
                      periodo: Optional[app_commands.Choice[str]] = None):
        if not await self._gate(interaction):
            return
        await interaction.response.defer()                    # público
        now = datetime.now(timezone.utc)
        start, end, label = period_bounds(getattr(periodo, "value", None) or "30", now)
        f = (await self.run(adb.build, interaction.guild.id, [persona.id], start, end, now)).get(persona.id)
        if f is None:
            return await interaction.followup.send(f"ℹ️ {persona.mention} no tiene personaje de Albion registrado.", allowed_mentions=NO_MENTIONS)
        await interaction.followup.send(embed=self.ficha_embed(f, label, now), allowed_mentions=NO_MENTIONS)

    @staticmethod
    def ficha_embed(f: adb.Ficha, label: str, now: datetime) -> discord.Embed:
        esc = discord.utils.escape_markdown
        emo, nivel = adb.NIVELES.get(f.nivel, ("•", f.nivel))
        emb = discord.Embed(title=f"{emo} {f.char_name or '?'} · {nivel}"[:256], color=discord.Color.blurple(),
                            description=f"<@{f.user_id}> · **{esc(f.guild or '?')}** · {label} (desde {_ts(f.desde)})")
        dias = (now - f.ingreso).days if f.ingreso else None
        emb.add_field(name="🏰 Guild", inline=False,
                      value=f"Ingreso: {_ts(f.ingreso)}" + (f" ({dias} días)" if dias is not None else "")
                            + (f"\nEn {esc(f.guild or '?')} desde: {_ts(f.en_guild_desde)}" if f.en_guild_desde and f.en_guild_desde != f.ingreso else ""))
        pct = f" ({f.cta_total * 100 // f.cta_pedidas}%)" if f.cta_pedidas else ""
        emb.add_field(name="⚔️ CTA", inline=False,
                      value=(f"Asistidas **{f.cta_total}/{f.cta_pedidas}**{pct} · {'✅ cumple' if f.cumple else '❌ no cumple'}\n"
                             f"🗡️ killboard {f.cta_kb} · 📝 solo anotado (+20 min voz) {f.cta_anotado} · anotado en total {f.cta_anotado_total}"
                             f" de {f.cta_hechas} CTA hechas · skips {f.skips}"))
        emb.add_field(name="🎯 Content", value=f"/content {f.content} · splits sin CTA {f.splits}", inline=True)
        emb.add_field(name="🔮 Orbes", value=f"{f.orbes} ({f.orbes_pts} pts)", inline=True)
        if f.fama:
            fama = (f"PvE {_fmt(f.fama.get('pve'))} · PvP {_fmt(f.fama.get('pvp'))} · crafteo {_fmt(f.fama.get('crafting'))}"
                    f" · recolección {_fmt(f.fama.get('gathering'))}\nTotal **+{_fmt(f.fama_total)}** ({_ts(f.fama_desde)} → {_ts(f.fama_hasta)})")
        else:
            fama = "Sin dos fotos semanales en el período todavía."
        emb.add_field(name="⭐ Fama del juego", value=fama, inline=False)
        emb.add_field(name="💀 Killboards", value=f"Kills {f.kills} · muertes {f.deaths} · asistencias {f.asistencias_kb}", inline=True)
        emb.add_field(name="🎥 Coaching", value=f"VODs {f.vods} · nota {f.nota_coach if f.nota_coach is not None else '—'}", inline=True)
        d = f.dias_sin_actividad(now)
        emb.add_field(name="🕒 Actividad", inline=False,
                      value=(f"Última: {_ts(f.ultima, 'R') if f.ultima else 'sin registros'}" + (f" · {f.ultima_fuente} ({d} d)" if f.ultima else "")
                             + f"\nÚltima conexión a Albion (archivo de la guild): {_ts(f.ultima_conexion, 'R') if f.ultima_conexion else '—'}"))
        notas = []
        if f.ausencia_activa:
            notas.append(f"🟡 /ausencia activa hasta {_ts(adb._dt(f.ausencia_activa['hasta']))}: «{esc(str(f.ausencia_activa.get('texto') or ''))[:80]}»")
        if f.ausencias:
            notas.append(f"🟡 {len(f.ausencias)} /ausencia en el período")
        if f.discord_eco:
            notas.append(f"🎰 {f.discord_eco} movimientos de Wuju Coins (actividad en Discord)")
        if notas:
            emb.add_field(name="ℹ️ Solo informativo (no cambia nada)", value="\n".join(notas)[:1024], inline=False)
        return emb


async def setup_actividad(bot, db_path: str, guild_id: int) -> ActividadCog:
    cog = ActividadCog(bot, db_path, guild_id)
    await bot.add_cog(cog, guilds=[discord.Object(id=guild_id)])
    return cog
