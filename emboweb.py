"""Embotelladas desde la web Smogg (migración v42 de la web: embo_rows, embo_windows, embo_state, embo_pay).

Cada POLL_SECONDS:
  1. Trae las filas del log de energía de los últimos días (las manda el recolector o staff las sube en la web) y las carga al
     balance de embo con las mismas claves que /eco embo cargar-dia, así nada se carga dos veces. Las de jugadores sin
     personaje registrado quedan en la web y se cargan solas cuando se registran (mientras sigan dentro de LOOKBACK_DAYS).
  2. Guarda los tramos del log vistos completos (embo_db.add_windows): con eso el encargo diario pide solo lo que falta.
  3. Ejecuta los cobros pedidos desde la web ("Cobrar embo", precio por unidad) como /eco embo-pagar, solo si quien lo pidió
     es administrador en Discord.
  4. Sube a la web la foto de los balances, el estado de los días de cada guild y los jugadores sin registrar.
Sin clave del bot (/clave-specs o SMOGG_SPECS_KEY) no hace nada."""
import asyncio
import traceback
from datetime import datetime, timedelta, timezone
from typing import Optional

import discord
from discord.ext import commands, tasks

import economy_db as eco
import embo_db

POLL_SECONDS = 120
LOOKBACK_DAYS = 10                 # filas de la web que se vuelven a mirar en cada vuelta (las ya cargadas no se repiten)
STATE_DAYS = 30                    # días que muestra la web
GUILD_BY_WEB = {"smogg": "Smogg", "smogged": "Smogged"}
TAG_BY_WEB = {"smogg": "", "smogged": "smogged"}
WEB_BY_TAG = {"": "smogg", "smogged": "smogged"}


def web_movements(rows) -> list:
    """Filas de bot_embo_rows ([guild, 'YYYY-MM-DD HH:MM:SS', jugador, motivo, cantidad, n]) → Movement del bot."""
    out = []
    for r in rows if isinstance(rows, list) else []:
        try:
            g, when, player, reason, amount, n = r[:6]
            amount, n = int(amount), int(n or 1)
        except (TypeError, ValueError):
            continue
        if g not in GUILD_BY_WEB or not player or not when or len(str(when)) < 19 or amount == 0:
            continue
        out.append(embo_db.Movement(when=str(when)[:19], player=str(player), amount=amount, src="web",
                                    reason=str(reason or ("Deposit" if amount > 0 else "Withdrawal")),
                                    guild=GUILD_BY_WEB[g], nth=max(1, n)))
    return out


def web_windows(windows) -> list:
    out = []
    for w in windows if isinstance(windows, list) else []:
        try:
            g, a, b, src = w[:4]
        except (TypeError, ValueError):
            continue
        if g in TAG_BY_WEB:
            out.append((TAG_BY_WEB[g], str(a)[:19], str(b)[:19], str(src or "web")))
    return out


class EmboWebCog(commands.Cog):
    def __init__(self, bot, db_path: str, guild_id: int):
        self.bot, self.db_path, self.guild_id = bot, db_path, guild_id
        self._warned = False
        self.not_found: dict = {}

    async def cog_load(self):
        await asyncio.to_thread(embo_db.init_schema, self.db_path)
        self.poll.start()

    async def cog_unload(self):
        self.poll.cancel()

    @tasks.loop(seconds=POLL_SECONDS)
    async def poll(self):
        import ctaweb
        key = await asyncio.to_thread(ctaweb.bot_key, self.db_path)
        if not key:
            return
        try:
            await self.sync_once(key)
            self._warned = False
        except Exception as exc:
            if not self._warned:                            # sin la migración v42 o sin red: se avisa una vez en la consola
                print(f"[emboweb] no pude sincronizar las embotelladas con la web: {exc!r}")
                self._warned = True

    @poll.before_loop
    async def _wait_ready(self):
        await self.bot.wait_until_ready()

    async def _post(self, fn: str, body: dict):
        import compoweb
        return await asyncio.to_thread(compoweb._smogg_post, fn, body)

    async def sync_once(self, key: str) -> None:
        since = (datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)).isoformat()
        data = await self._post("bot_embo_rows", {"p_key": key, "p_since": since}) or {}
        await self.load_rows(data)
        pays = await self._post("bot_embo_pay_take", {"p_key": key})
        for p in pays if isinstance(pays, list) else []:
            result, err = await self.run_pay(p)
            try:
                await self._post("bot_embo_pay_done", {"p_key": key, "p_id": int(p["id"]), "p_result": result, "p_error": err or ""})
            except Exception as exc:
                print(f"[emboweb] no pude marcar el cobro {p.get('id')}: {exc!r}")
        ecog = self.bot.get_cog("EconomyCog")
        if ecog is not None:
            await ecog.close_covered_embo_tasks()
        await self._post("bot_embo_state", {"p_key": key, "p_state": await self.build_state()})

    async def load_rows(self, data: dict):
        """Carga las filas y guarda los tramos que trajo bot_embo_rows."""
        movements = web_movements(data.get("rows"))
        if movements:
            ecog = self.bot.get_cog("EconomyCog")
            names = await ecog._embo_name_map() if ecog is not None else {}
            res = await asyncio.to_thread(embo_db.import_movements, self.db_path, movements, names,
                                          actor_id=getattr(self.bot.user, "id", 0), kind="import_web")
            self.not_found = {n: v for n, v in res.not_found.items()}
            if res.applied:
                print(f"[emboweb] {res.applied} movimiento(s) de embo cargados desde la web/recolector")
        else:
            self.not_found = {}
        wins = web_windows(data.get("windows"))
        if wins:
            await asyncio.to_thread(embo_db.add_windows, self.db_path, wins)

    async def _member(self, uid: int) -> Optional[discord.Member]:
        guild = self.bot.get_guild(self.guild_id)
        if guild is None:
            return None
        m = guild.get_member(uid)
        if m is None:
            try:
                m = await guild.fetch_member(uid)
            except Exception:
                m = None
        return m

    async def run_pay(self, p: dict):
        """Cobra el embo negativo de todos con el precio pedido. Devuelve (resultado, error)."""
        from economy import is_admin_member
        try:
            uid, price, pid = int(p.get("created_by") or 0), int(p.get("price") or 0), int(p["id"])
        except (TypeError, ValueError, KeyError):
            return None, "pedido inválido"
        member = await self._member(uid) if uid else None
        if member is None or not is_admin_member(member):
            return None, "solo un administrador de Discord puede cobrar el embo (igual que /eco embo-pagar)"
        try:
            rows = await asyncio.to_thread(eco.pay_embo_debts, self.db_path, price=price, actor_id=uid,
                                           request_key=f"webembopay:{pid}", reason="Pago de embo (web)")
        except Exception as exc:
            traceback.print_exc()
            return None, str(exc)[:300]
        units, total = sum(u for _, u, _, _ in rows), sum(c for _, _, c, _ in rows)
        ecog = self.bot.get_cog("EconomyCog")
        if ecog is not None and rows:
            emb = discord.Embed(title=f"{ecog.embo_icon} Pago de embo (desde la web)", color=discord.Color.teal())
            emb.add_field(name="Ejecutado por", value=member.mention, inline=True)
            emb.add_field(name="Precio por unidad", value=ecog.money(price), inline=True)
            emb.add_field(name="Total", value=f"{len(rows)} personas · {eco.format_amount(units)} embo · {ecog.money(total)}", inline=False)
            lines = [f"<@{u}>: {eco.format_amount(n)} embo → −{ecog.money(c)}" for u, n, c, _ in rows]
            emb.add_field(name="Detalle", value="\n".join(lines)[:1000] or "—", inline=False)
            await ecog._audit_note(emb)
        return {"people": len(rows), "units": units, "total": total,
                "rows": [{"d": str(u), "units": n, "charge": c, "after": a} for u, n, c, a in rows][:300]}, None

    async def build_state(self) -> dict:
        """Foto para la web: balances (con personajes y nombre de Discord), días de cada guild y jugadores sin registrar."""
        import registration_db as rdb
        regs = await asyncio.to_thread(rdb.all_registrations, self.db_path)
        chars: dict = {}
        for r in regs:
            chars.setdefault(r.discord_id, []).append(r.char_name)
        accounts = await asyncio.to_thread(self._accounts)
        guild = self.bot.get_guild(self.guild_id)
        balances = []
        for uid, bal in accounts:
            m = guild.get_member(uid) if guild is not None else None
            balances.append({"d": str(uid), "n": (m.display_name if m else ""), "c": chars.get(uid, [])[:5], "b": bal})
        today = datetime.now(timezone.utc).date()
        days = [(today - timedelta(days=i)).isoformat() for i in range(STATE_DAYS, 0, -1)]
        ecog = self.bot.get_cog("EconomyCog")
        status = await asyncio.to_thread(ecog.embo_status, days) if ecog is not None else {}
        counts = await asyncio.to_thread(embo_db.loaded_counts, self.db_path, days[0])
        out_days = [{"g": WEB_BY_TAG[t], "d": d, "st": status.get((t, d), "falta"), "loaded": counts.get((t, d), 0)}
                    for d in days for t in embo_db.GUILD_TAGS]
        last = await asyncio.to_thread(embo_db.last_loaded, self.db_path)
        return {"balances": balances, "days": out_days,
                "unknown": [{"p": n, "rows": c, "sum": s} for n, (c, s) in sorted(self.not_found.items(), key=lambda kv: kv[0].casefold())][:300],
                "last_loaded": last[0] if last else None,
                "ask_hour_utc": getattr(ecog, "EMBO_ASK_HOUR_UTC", None)}

    def _accounts(self):
        import dbutil
        embo_db.init_schema(self.db_path)
        conn = dbutil.connect(self.db_path)
        try:
            return [(int(r["user_id"]), int(r["balance"])) for r in
                    conn.execute("SELECT user_id, balance FROM embo_accounts WHERE balance <> 0 ORDER BY balance ASC, user_id")]
        finally:
            conn.close()


async def setup_emboweb(bot, db_path: str, guild_id: int) -> EmboWebCog:
    cog = EmboWebCog(bot, db_path, guild_id)
    await bot.add_cog(cog, guilds=[discord.Object(id=guild_id)])
    return cog
