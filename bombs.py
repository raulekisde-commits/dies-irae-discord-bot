"""Grupo /bomb: cada bomb tiene nombre, rol y caller.
- Council (o admin/propietario): /bomb crear, /bomb editar, /bomb eliminar.
- Staff, Reclutador y Council: /bomb agregar, /bomb sacar (también el caller, solo en su bomb) (dan / quitan el rol y queda quién lo hizo) y /bomb cargar
  (anota en la lista a quienes ya tienen el rol de la bomb pero no fueron agregados con el comando).
- /bomb listar: lo anterior y además el caller de cualquier bomb.
- /bomb stats (cualquiera): stats de la bomb (winrate, kills, muertes, asistencias, KDA, tops). /top bomb: las bombs por KDA.
  Mismas reglas que la web (statsweb.bomb_stats): cuentan las peleas de las CTA en que cada uno se anotó como Bomb con esa bomb.
- Agregar o cargar también da el rol común de bomb (BOMB_COMMON_ROLE_ID) a todos los integrantes, sea cual sea su bomb;
  sacar a alguien que no queda en ninguna otra bomb le quita el rol común."""
import asyncio
import os
import traceback
from datetime import datetime, timezone
from typing import List, Optional

import discord
from discord import app_commands
from discord.ext import commands

import bombs_db as bdb
from permisos import is_council_or_admin as can_manage

import permisos
from permisos import STAFF_ROLE_ID
from permisos import RECRUITER_ROLE_ID
BOMB_COMMON_ROLE_ID = int(os.getenv("BOMB_COMMON_ROLE_ID") or permisos.BOMB_ROLE_ID)     # rol que tienen todos los de cualquier bomb
NO_MENTIONS = discord.AllowedMentions.none()


from permisos import role_ids as _roles


def can_define(member) -> bool:
    """Crear / editar / eliminar bombs: Council, propietario o administrador."""
    return can_manage(member)


def can_staff(member) -> bool:
    """Agregar / sacar gente: Council, Staff o Reclutador (y administradores)."""
    return can_manage(member) or bool({STAFF_ROLE_ID, RECRUITER_ROLE_ID} & _roles(member))


async def ensure_common_role(guild, members, reason: str) -> tuple:
    """Da el rol común de bomb a quien no lo tenga. Devuelve (cuántos lo recibieron, error o None)."""
    role = guild.get_role(BOMB_COMMON_ROLE_ID)
    if role is None:
        return 0, f"⚠️ No encuentro el rol común de bomb (<@&{BOMB_COMMON_ROLE_ID}>): no se pudo dar."
    given, error = 0, None
    for m in members:
        if getattr(m, "bot", False) or role in m.roles:
            continue
        try:
            await m.add_roles(role, reason=reason)
            given += 1
        except discord.HTTPException as exc:
            error = f"⚠️ No pude dar el rol común {role.mention} (revisá que mi rol esté por encima): {exc}"
    return given, error


def _unix(iso: str) -> int:
    try:
        d = datetime.fromisoformat(iso)
        return int((d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp())
    except Exception:
        return 0


async def _say(interaction, text):
    try:
        if interaction.response.is_done():
            return await interaction.followup.send(text, ephemeral=True, allowed_mentions=NO_MENTIONS)
        return await interaction.response.send_message(text, ephemeral=True, allowed_mentions=NO_MENTIONS)
    except Exception:
        traceback.print_exc()


def _chunks(lines: List[str], limit: int = 1800) -> List[str]:
    out, cur = [], ""
    for ln in lines:
        if cur and len(cur) + len(ln) + 1 > limit:
            out.append(cur)
            cur = ""
        cur += ln + "\n"
    if cur:
        out.append(cur)
    return out


def role_problem(guild, role) -> Optional[str]:
    """Motivo por el que ese rol no sirve para una bomb (None si sirve)."""
    if role is None:
        return "❌ No encuentro ese rol."
    if role.id == getattr(guild, "id", None) or getattr(role, "managed", False):
        return "❌ Ese rol no se puede usar (es @everyone o lo maneja una integración)."
    perms = getattr(role, "permissions", None)
    if perms is not None and getattr(perms, "administrator", False):
        return "❌ No se puede usar un rol con permisos de administrador."
    me = getattr(guild, "me", None)
    top = getattr(me, "top_role", None)
    if top is not None and hasattr(role, "position") and role.position >= top.position:
        return "❌ Ese rol está por encima del mío: no lo puedo dar ni sacar."
    return None


# ---------- stats (mismas cuentas que la web: statsweb.bomb_stats) ----------
def _pct(w: int, n: int) -> str:
    return f"{round(100 * w / n)}%" if n else "—"


def _esc(text) -> str:
    return discord.utils.escape_markdown(str(text or ""))


def _top_text(rows, unit: str) -> str:
    return "\n".join(f"`{i}.` {_esc(n)} — **{v}** {unit}" for i, (n, v) in enumerate(rows or [], start=1)) or "—"


def stats_embed(b: dict) -> "discord.Embed":
    """Tarjeta de una bomb para /bomb stats."""
    n, w = int(b.get("fights") or 0), int(b.get("wins") or 0)
    emb = discord.Embed(title=f"💣 {_esc(b['name'])} — stats de la bomb", color=discord.Color.red())
    head = [f"Caller: **{_esc(b['caller'])}**" if b.get("caller") else "Caller: —",
            f"Integrantes: **{b.get('members', 0)}** · CTA con la bomb: **{b.get('ctas', 0)}** · anotados: **{b.get('signups', 0)}**"]
    emb.description = "\n".join(head)
    emb.add_field(name="🏆 Winrate", value=f"**{_pct(w, n)}**\n{w} ganadas · {n - w} perdidas" if n else "Sin peleas con resultado")
    emb.add_field(name="⚔️ KDA", value=f"**{float(b.get('kda') or 0):.2f}**\n(kills + asistencias) / muertes")
    emb.add_field(name="🩸 Peleas", value=f"**{n}**")
    emb.add_field(name="🗡️ Kills", value=f"**{b.get('kills', 0)}**" + (f"\n{b.get('kills_fight', 0)} por pelea" if n else ""))
    emb.add_field(name="💀 Muertes", value=f"**{b.get('deaths', 0)}**" + (f"\n{b.get('deaths_fight', 0)} por pelea" if n else ""))
    emb.add_field(name="✨ Asistencias", value=f"**{b.get('assists', 0)}**")
    emb.add_field(name="⚠️ Muertes en el 1er engage", value=f"**{b.get('first5', 0)}**")
    emb.add_field(name="🔝 Top kills", value=_top_text(b.get("top_kills"), "kills"), inline=False)
    emb.add_field(name="✨ Top asistencias", value=_top_text(b.get("top_assists"), "asist."), inline=False)
    emb.add_field(name="📈 Top KDA (3+ peleas)", value=_top_text(b.get("top_kda"), "KDA"), inline=False)
    emb.add_field(name="💀 Top muertes", value=_top_text(b.get("top_deaths"), "muertes"), inline=False)
    members = b.get("member_names") or []
    if members:
        text = ", ".join(_esc(m) for m in members)
        emb.add_field(name=f"👥 Integrantes ({len(members)})", value=text if len(text) <= 1000 else text[:997] + "…", inline=False)
    emb.set_footer(text="Cuentan las peleas de las CTA en que cada uno se anotó como Bomb con esta bomb. "
                        "Ganada = la alianza terminó con más kills que muertes.")
    return emb


def top_lines(rows: List[dict]) -> List[str]:
    """/top bomb: bombs ordenadas por KDA (las que no tienen peleas, al final)."""
    order = sorted(rows, key=lambda b: (not b.get("fights"), -float(b.get("kda") or 0), b["name"].casefold()))
    out = []
    for i, b in enumerate(order, start=1):
        n, w = int(b.get("fights") or 0), int(b.get("wins") or 0)
        if not n:
            out.append(f"`{i}.` **{_esc(b['name'])}** — sin peleas todavía · {b.get('members', 0)} integrantes")
            continue
        out.append(f"`{i}.` **{_esc(b['name'])}** — KDA **{float(b.get('kda') or 0):.2f}** · WR {_pct(w, n)} ({w}/{n}) · "
                   f"{b.get('kills', 0)} K / {b.get('deaths', 0)} M / {b.get('assists', 0)} A")
    return out


class BombsCog(commands.Cog):
    def __init__(self, bot, db_path: str, guild_id: int):
        self.bot, self.db_path, self.guild_id = bot, db_path, guild_id
        bdb.init_schema(db_path)

    async def run(self, fn, *a, **kw):
        return await asyncio.to_thread(fn, self.db_path, *a, **kw)

    bomb_g = app_commands.Group(name="bomb", description="Bombs: grupos con nombre, rol y caller", guild_only=True)

    async def bomb_autocomplete(self, interaction: discord.Interaction, current: str):
        rows = await self.run(bdb.list_bombs, interaction.guild.id)
        cur = (current or "").casefold()
        return [app_commands.Choice(name=r["name"], value=r["name"]) for r in rows if cur in r["name"].casefold()][:25]

    async def _bomb(self, interaction, name: str) -> Optional[dict]:
        b = await self.run(bdb.find_bomb, interaction.guild.id, name)
        if b is None:
            await _say(interaction, f"❌ No existe la bomb **{discord.utils.escape_markdown(bdb.clean_name(name))}**. Mirá `/bomb listar`.")
        return b

    # ---------- Council: definir bombs ----------
    @bomb_g.command(name="crear", description="(Council) Crea una bomb con su nombre, rol y caller")
    @app_commands.describe(nombre="Nombre de la bomb", rol="Rol que reciben los integrantes", caller="Caller de la bomb")
    async def crear(self, interaction: discord.Interaction, nombre: str, rol: discord.Role, caller: discord.Member):
        if not can_define(interaction.user):
            return await _say(interaction, "🔒 Solo el **Council** puede crear bombs.")
        err = role_problem(interaction.guild, rol)
        if err:
            return await _say(interaction, err)
        if caller.bot:
            return await _say(interaction, "❌ El caller no puede ser un bot.")
        try:
            b = await self.run(bdb.create_bomb, interaction.guild.id, nombre, rol.id, caller.id, interaction.user.id)
        except bdb.BombError as exc:
            return await _say(interaction, f"❌ {exc}")
        await _say(interaction, f"✅ Bomb **{discord.utils.escape_markdown(b['name'])}** creada · rol {rol.mention} · caller {caller.mention}.")

    @bomb_g.command(name="editar", description="(Council) Cambia el nombre, el rol o el caller de una bomb")
    @app_commands.describe(bomb="La bomb", nombre="Nombre nuevo", rol="Rol nuevo", caller="Caller nuevo")
    async def editar(self, interaction: discord.Interaction, bomb: str, nombre: Optional[str] = None,
                     rol: Optional[discord.Role] = None, caller: Optional[discord.Member] = None):
        if not can_define(interaction.user):
            return await _say(interaction, "🔒 Solo el **Council** puede editar bombs.")
        if nombre is None and rol is None and caller is None:
            return await _say(interaction, "Indicá al menos un cambio: nombre, rol o caller.")
        b = await self._bomb(interaction, bomb)
        if b is None:
            return
        if rol is not None:
            err = role_problem(interaction.guild, rol)
            if err:
                return await _say(interaction, err)
        if caller is not None and caller.bot:
            return await _say(interaction, "❌ El caller no puede ser un bot.")
        try:
            nb = await self.run(bdb.update_bomb, interaction.guild.id, b["id"], name=nombre,
                                role_id=rol.id if rol else None, caller_id=caller.id if caller else None)
        except bdb.BombError as exc:
            return await _say(interaction, f"❌ {exc}")
        warn = ""
        if rol is not None and rol.id != b["role_id"]:
            warn = ("\n⚠️ Los integrantes que ya estaban **conservan el rol viejo** y no reciben el nuevo solos: "
                    "sacalos y volvelos a agregar si hace falta.")
        await _say(interaction, f"✅ Bomb actualizada: **{discord.utils.escape_markdown(nb['name'])}** · rol <@&{nb['role_id']}> · caller <@{nb['caller_id']}>.{warn}")

    @bomb_g.command(name="eliminar", description="(Council) Elimina una bomb y su lista de integrantes")
    @app_commands.describe(bomb="La bomb", sacar_roles="Sacarles también el rol a los integrantes (por defecto no)")
    async def eliminar(self, interaction: discord.Interaction, bomb: str, sacar_roles: Optional[bool] = False):
        if not can_define(interaction.user):
            return await _say(interaction, "🔒 Solo el **Council** puede eliminar bombs.")
        b = await self._bomb(interaction, bomb)
        if b is None:
            return
        rows = await self.run(bdb.members, b["id"])
        await self.run(bdb.delete_bomb, interaction.guild.id, b["id"])
        removed = 0
        role = interaction.guild.get_role(b["role_id"])
        if sacar_roles and role is not None:
            for r in rows:
                m = interaction.guild.get_member(r["user_id"])
                if m is not None and role in m.roles:
                    try:
                        await m.remove_roles(role, reason=f"/bomb eliminar {b['name']} por {interaction.user}")
                        removed += 1
                    except discord.HTTPException:
                        pass
        extra = f" Se les sacó el rol a {removed}." if sacar_roles else " Los integrantes conservan el rol."
        await _say(interaction, f"🗑️ Se eliminó la bomb **{discord.utils.escape_markdown(b['name'])}** ({len(rows)} integrantes).{extra}")

    # ---------- Staff / Reclutador: gente ----------
    @bomb_g.command(name="agregar", description="(Staff/Reclutador) Agrega a alguien a una bomb y le da su rol")
    @app_commands.describe(bomb="La bomb", usuario="Persona a agregar")
    async def agregar(self, interaction: discord.Interaction, bomb: str, usuario: discord.Member):
        if not can_staff(interaction.user):
            return await _say(interaction, "🔒 Solo el Staff, los reclutadores y el Council pueden agregar gente a una bomb.")
        if usuario.bot:
            return await _say(interaction, "❌ No se puede agregar un bot.")
        b = await self._bomb(interaction, bomb)
        if b is None:
            return
        role = interaction.guild.get_role(b["role_id"])
        if role is None:
            return await _say(interaction, "❌ El rol de esa bomb ya no existe. Pedile al Council que la edite con `/bomb editar`.")
        if role not in usuario.roles:
            try:
                await usuario.add_roles(role, reason=f"/bomb agregar {b['name']} por {interaction.user} ({interaction.user.id})")
            except discord.HTTPException as exc:
                return await _say(interaction, f"❌ No pude darle el rol (revisá que mi rol esté por encima): {exc}")
        _, common_err = await ensure_common_role(interaction.guild, [usuario],
                                                 f"/bomb agregar {b['name']} por {interaction.user} ({interaction.user.id})")
        warn = f"\n{common_err}" if common_err else ""
        new = await self.run(bdb.add_member, b["id"], usuario.id, interaction.user.id)
        name = discord.utils.escape_markdown(b["name"])
        if not new:
            return await _say(interaction, f"ℹ️ {usuario.mention} ya estaba en **{name}** (se verificó que tenga el rol).{warn}")
        await _say(interaction, f"✅ {usuario.mention} agregado a **{name}** · rol {role.mention}.{warn}")

    @bomb_g.command(name="sacar", description="(Staff/Reclutador/Caller) Saca a alguien de una bomb y le quita su rol")
    @app_commands.describe(bomb="La bomb", usuario="Persona a sacar")
    async def sacar(self, interaction: discord.Interaction, bomb: str, usuario: discord.Member):
        staff = can_staff(interaction.user)
        if not staff and not any(r["caller_id"] == interaction.user.id for r in await self.run(bdb.list_bombs, interaction.guild.id)):
            return await _say(interaction, "🔒 Solo el Staff, los reclutadores, el Council y el caller de la bomb pueden sacar gente de una bomb.")
        b = await self._bomb(interaction, bomb)
        if b is None:
            return
        if not staff and b["caller_id"] != interaction.user.id:            # el caller solo saca gente de SU bomb
            return await _say(interaction, "🔒 Como caller solo podés sacar gente de tu bomb.")
        role = interaction.guild.get_role(b["role_id"])
        had_role = role is not None and role in usuario.roles
        row = await self.run(bdb.remove_member, b["id"], usuario.id)
        if row is None and not had_role:
            return await _say(interaction, f"ℹ️ {usuario.mention} no está en **{discord.utils.escape_markdown(b['name'])}**.")
        if had_role:
            try:
                await usuario.remove_roles(role, reason=f"/bomb sacar {b['name']} por {interaction.user} ({interaction.user.id})")
            except discord.HTTPException as exc:
                return await _say(interaction, f"⚠️ Lo saqué de la lista pero no pude quitarle el rol (revisá que mi rol esté por encima): {exc}")
        common_msg = await self._drop_common_if_last(interaction, b, usuario)
        await _say(interaction, f"✅ {usuario.mention} salió de **{discord.utils.escape_markdown(b['name'])}**.{common_msg}")

    async def _drop_common_if_last(self, interaction, b, usuario) -> str:
        """Si ya no está en ninguna otra bomb (ni en su lista ni con su rol), le saca el rol común de bomb."""
        common = interaction.guild.get_role(BOMB_COMMON_ROLE_ID)
        if common is None or common not in usuario.roles or b["role_id"] == BOMB_COMMON_ROLE_ID:
            return ""
        user_roles = {r.id for r in usuario.roles}
        for g in await self.run(bdb.groups, interaction.guild.id):
            if g["id"] == b["id"]:
                continue
            if usuario.id in g["members"] or (g["role_id"] != b["role_id"] and g["role_id"] in user_roles):
                return ""
        try:
            await usuario.remove_roles(common, reason=f"/bomb sacar {b['name']} por {interaction.user} ({interaction.user.id}): no está en otra bomb")
        except discord.HTTPException as exc:
            return f"\n⚠️ No pude quitarle el rol común {common.mention}: {exc}"
        return f"\n🎖️ Ya no está en ninguna bomb: se le quitó el rol común {common.mention}."

    @bomb_g.command(name="cargar", description="(Staff/Reclutador) Anota en la bomb a todos los que ya tienen su rol y no fueron cargados")
    @app_commands.describe(bomb="La bomb")
    async def cargar(self, interaction: discord.Interaction, bomb: str):
        if not can_staff(interaction.user):
            return await _say(interaction, "🔒 Solo el Staff, los reclutadores y el Council pueden cargar una bomb.")
        b = await self._bomb(interaction, bomb)
        if b is None:
            return
        role = interaction.guild.get_role(b["role_id"])
        if role is None:
            return await _say(interaction, "❌ El rol de esa bomb ya no existe. Pedile al Council que la edite con `/bomb editar`.")
        listed = {r["user_id"] for r in await self.run(bdb.members, b["id"])}
        nuevos = [m for m in role.members if not m.bot and m.id not in listed]
        name = discord.utils.escape_markdown(b["name"])
        # todos los integrantes (anotados o con el rol) tienen que tener también el rol común de bomb
        everyone = {m.id: m for m in role.members}
        for uid in listed:
            m = interaction.guild.get_member(uid)
            if m is not None:
                everyone[uid] = m
        given, common_err = await ensure_common_role(interaction.guild, list(everyone.values()),
                                                     f"/bomb cargar {b['name']} por {interaction.user} ({interaction.user.id})")
        common = (f"\n🎖️ Rol común <@&{BOMB_COMMON_ROLE_ID}> dado a **{given}**." if given else "") + (f"\n{common_err}" if common_err else "")
        if not nuevos:
            return await _say(interaction, f"✅ Todos los que tienen el rol {role.mention} ya están cargados en **{name}**.{common}")
        added = []
        for m in nuevos:
            if await self.run(bdb.add_member, b["id"], m.id, interaction.user.id):
                added.append(m)
        lines = [f"<@{m.id}>" for m in added]
        text = f"✅ Se cargaron **{len(added)}** personas en **{name}** (ya tenían el rol {role.mention}). Quedan como agregadas por vos.{common}\n"
        chunks = _chunks([text + ", ".join(lines)], limit=1900) if len(text) + len(", ".join(lines)) <= 1900 else _chunks([text] + lines)
        for c in chunks:
            await _say(interaction, c)

    # ---------- listar ----------
    @bomb_g.command(name="listar", description="Lista las bombs, o los integrantes de una")
    @app_commands.describe(bomb="(Opcional) Una bomb para ver sus integrantes")
    async def listar(self, interaction: discord.Interaction, bomb: Optional[str] = None):
        rows = await self.run(bdb.list_bombs, interaction.guild.id)
        if not (can_staff(interaction.user) or any(r["caller_id"] == interaction.user.id for r in rows)):
            return await _say(interaction, "🔒 Solo el Staff, los reclutadores, el Council y los callers pueden ver las bombs.")
        if not bomb:
            if not rows:
                return await _say(interaction, "No hay bombs creadas. El Council las crea con `/bomb crear`.")
            lines = [f"• **{discord.utils.escape_markdown(r['name'])}** · rol <@&{r['role_id']}> · caller <@{r['caller_id']}> · {r['n']} integrantes"
                     for r in rows]
            chunks = _chunks(lines)
            await _say(interaction, f"💣 **Bombs ({len(rows)})**\n" + chunks[0])
            for c in chunks[1:]:
                await _say(interaction, c)
            return
        b = await self._bomb(interaction, bomb)
        if b is None:
            return
        role = interaction.guild.get_role(b["role_id"])
        mem = await self.run(bdb.members, b["id"])
        listed = {r["user_id"] for r in mem}
        lines = []
        for r in mem:
            m = interaction.guild.get_member(r["user_id"])
            flag = "" if (m is not None and role is not None and role in m.roles) else " ⚠️ sin el rol" if m is not None else " ⚠️ ya no está en el servidor"
            lines.append(f"• <@{r['user_id']}> · agregado por <@{r['added_by']}> el <t:{_unix(r['added_at'])}:d>{flag}")
        if role is not None:
            for m in role.members:
                if m.id not in listed and not m.bot:
                    lines.append(f"• <@{m.id}> · tiene el rol pero no fue cargado (usá `/bomb cargar`)")
        head = (f"💣 **{discord.utils.escape_markdown(b['name'])}** · rol <@&{b['role_id']}> · caller <@{b['caller_id']}>\n"
                f"**Integrantes ({len(mem)})**\n")
        if not lines:
            return await _say(interaction, head + "Todavía no hay nadie.")
        chunks = _chunks(lines)
        await _say(interaction, head + chunks[0])
        for c in chunks[1:]:
            await _say(interaction, c)

    # ---------- stats ----------
    async def _stats(self, guild) -> List[dict]:
        import statsweb
        names = {m.id: m.display_name for m in getattr(guild, "members", []) if not getattr(m, "bot", False)}
        return await asyncio.to_thread(statsweb.bomb_stats, self.db_path, guild.id, names)

    @bomb_g.command(name="stats", description="Stats de una bomb: winrate, kills, muertes, asistencias, KDA y tops")
    @app_commands.describe(bomb="La bomb")
    async def stats(self, interaction: discord.Interaction, bomb: str):
        b = await self._bomb(interaction, bomb)
        if b is None:
            return
        await interaction.response.defer(thinking=True)
        try:
            rows = await self._stats(interaction.guild)
        except Exception as exc:
            traceback.print_exc()
            return await interaction.followup.send(f"❌ No pude calcular las stats: {exc}", ephemeral=True)
        st = next((r for r in rows if r["name"].casefold() == b["name"].casefold()), None)
        if st is None:
            return await interaction.followup.send("❌ No encontré esa bomb.", ephemeral=True)
        await interaction.followup.send(embed=stats_embed(st), allowed_mentions=NO_MENTIONS)

    async def send_top(self, interaction: discord.Interaction):
        """/top bomb: todas las bombs ordenadas por KDA."""
        await interaction.response.defer(thinking=True)
        try:
            rows = await self._stats(interaction.guild)
        except Exception as exc:
            traceback.print_exc()
            return await interaction.followup.send(f"❌ No pude calcular el top de bombs: {exc}", ephemeral=True)
        lines = top_lines(rows)
        embeds = []
        for n, page in enumerate(_chunks(lines, 3800) or [""], start=1):
            emb = discord.Embed(title="💣 Top bombs — por KDA", color=discord.Color.red(),
                                description=page or "No hay bombs creadas. El Council las crea con `/bomb crear`.")
            emb.set_footer(text="KDA = (kills + asistencias) / muertes · cuentan las CTA en que se anotaron como Bomb con esa bomb · "
                                "/bomb stats para ver una")
            embeds.append(emb)
        await interaction.followup.send(embed=embeds[0], allowed_mentions=NO_MENTIONS)
        for e in embeds[1:]:
            await interaction.followup.send(embed=e, allowed_mentions=NO_MENTIONS)

    for _cmd in (editar, eliminar, agregar, sacar, cargar, listar, stats):
        _cmd.autocomplete("bomb")(bomb_autocomplete)
    del _cmd


async def setup_bombs(bot, db_path: str, guild_id: int) -> BombsCog:
    cog = BombsCog(bot, db_path, guild_id)
    await bot.add_cog(cog, guilds=[discord.Object(id=guild_id)])
    return cog
