"""Warnings de los conectados de la CTA que se marcan en la web Smogg (migración v34 de la web, tabla cta_presence_review).

AlbionRecolector manda quién de Smogg / Smogged estuvo conectado mientras la CTA estaba cerrada y sin terminar. Al terminar,
la web marca:
  - skipper: conectado el 51 % o más de la CTA sin estar anotado → warning (lo marca solo).
  - left_early: anotado que se desconectó antes del 75 % de la CTA → warning solo si staff lo elige (por defecto no).
Acá, cada 30 s, se toman los cambios (bot_cta_presence_take), se pone o se saca el warning y se avisa a la web
(bot_cta_presence_done) con el id del warning que quedó. Sin clave del bot (/clave-specs o SMOGG_SPECS_KEY) no hace nada.
Si la misma persona ya tiene el warning automático de skipper de esa CTA (lista de conectados subida a mano), no se duplica.

Migración v36 de la web:
  - not_in_party: anotado que no estaba en la party del juego (lo que manda AlbionRecolector) · warning si staff lo elige.
  - no_show: anotado que no se conectó durante la CTA · warning si staff lo elige.
  - Sacar del split: staff pide sacar a alguien del split que creó la CTA (cta_split_actions). Se toma con
    bot_cta_split_take, se saca con splits_db.remove_people, se actualiza el panel y se avisa con bot_cta_split_done."""
import asyncio
import traceback
from typing import Dict, Optional, Tuple

import discord
from discord.ext import commands, tasks

from dbutil import connect, utcnow_iso, write_tx

POLL_SECONDS = 30


def reason(row: dict) -> str:
    title = str(row.get("title") or f"CTA #{row.get('run_id')}")[:120]
    name = str(row.get("name") or "")
    kind = row.get("kind")
    if kind == "skipper":
        pct = row.get("pct")
        part = f" el {float(pct):.0f} % de la CTA" if pct is not None else ""
        return f"{title}: estuvo conectado{part} con {name} y no se anotó (skipper)"
    if kind == "not_in_party":
        return f"{title}: estaba anotado y no estuvo en la party ({name})"
    if kind == "no_show":
        return f"{title}: estaba anotado y no se conectó ({name})"
    return f"{title}: se desconectó antes de terminar la CTA ({name}) y no volvió"


def remove_from_split(db_path: str, row: dict):
    """Saca a la persona del split que creó la CTA. Devuelve (split o None, error o "")."""
    import splits_db as sdb
    raw = str(row.get("discord_id") or "").strip()
    if not raw.isdigit():
        return None, "sin Discord vinculado: no sé a quién sacar"
    s = sdb.find_by_cta(db_path, int(row.get("run_id") or 0))
    if s is None:
        return None, "esta CTA no tiene split"
    if not s.is_open:
        return None, "el split ya está cerrado"
    uid = int(raw)
    if uid not in s.people and uid not in [lt.user_id for lt in s.looters]:
        return s, ""                                             # ya no estaba: nada que hacer
    try:
        sdb.remove_people(db_path, s.id, [uid])
    except sdb.SplitError as exc:
        return None, str(exc)[:300]
    return s, ""


def resolve_user(row: dict, name_to_user: Dict[str, int]) -> Optional[int]:
    """Discord de la persona: el que mandó la web (anotados) o el del personaje registrado (alters incluidos)."""
    raw = str(row.get("discord_id") or "").strip()
    if raw.isdigit():
        return int(raw)
    return name_to_user.get(str(row.get("name") or "").strip().casefold())


def apply(db_path: str, guild_id: int, row: dict, name_to_user: Dict[str, int], issued_by: int) -> Tuple[Optional[int], str]:
    """Deja el warning de la fila como pide la web. Devuelve (id del warning que quedó o None, error o "")."""
    import warnings_sys
    warnings_sys.init_schema(db_path)
    want = bool(row.get("warn"))
    have = row.get("warning_id")
    have = int(have) if have not in (None, "") else None
    conn = connect(db_path)
    try:
        with write_tx(conn):
            exists = have is not None and conn.execute("SELECT 1 FROM warnings WHERE id=? AND guild_id=?", (have, guild_id)).fetchone()
            if not want:
                if exists:
                    conn.execute("DELETE FROM warnings WHERE id=? AND guild_id=?", (have, guild_id))
                return None, ""
            if exists:
                return have, ""                                      # ya estaba puesto
            uid = resolve_user(row, name_to_user)
            if uid is None:
                return None, f"{row.get('name')} no tiene personaje registrado en el bot: no se puso el warning"
            if row.get("kind") == "skipper":
                try:
                    dup = conn.execute("SELECT warning_id FROM cta_auto_warnings WHERE cta_id=? AND user_id=? AND kind='skipper'",
                                       (int(row.get("run_id") or 0), uid)).fetchone()
                except Exception:
                    dup = None
                if dup:                                              # ya lo tiene por la lista de conectados subida a mano:
                    return None, ""                                  # ese warning es del hilo de stats (no se toca desde acá)
            cur = conn.execute("INSERT INTO warnings(guild_id, user_id, reason, issued_by, created_at) VALUES (?,?,?,?,?)",
                               (guild_id, uid, reason(row)[:500], issued_by, utcnow_iso()))
            return int(cur.lastrowid), ""
    finally:
        conn.close()


class CtaPresenceCog(commands.Cog):
    def __init__(self, bot, db_path: str, guild_id: int):
        self.bot, self.db_path, self.guild_id = bot, db_path, guild_id
        self._warned = False
        self._warned_split = False

    async def cog_load(self):
        self.poll.start()

    async def cog_unload(self):
        self.poll.cancel()

    async def _names(self) -> Dict[str, int]:
        import registration_db as rdb
        regs = await asyncio.to_thread(rdb.all_registrations, self.db_path)
        return {r.char_name.casefold(): r.discord_id for r in regs if r.char_name}

    @tasks.loop(seconds=POLL_SECONDS)
    async def poll(self):
        import ctaweb
        key = await asyncio.to_thread(ctaweb.bot_key, self.db_path)
        if not key:
            return
        await self._presence(key)
        await self._splits(key)

    async def _presence(self, key: str):
        import compoweb
        try:
            rows = await asyncio.to_thread(compoweb._smogg_post, "bot_cta_presence_take", {"p_key": key})
        except Exception as exc:
            if not self._warned:                                 # sin la migración v34 o sin red: se avisa una vez en la consola
                print(f"[ctapresence] no pude leer los conectados de la web: {exc}")
                self._warned = True
            return
        self._warned = False
        rows = rows if isinstance(rows, list) else []
        if not rows:
            return
        names = await self._names()
        issued_by = int(self.bot.user.id) if self.bot.user else 0
        for row in rows:
            wid, err = None, ""
            try:
                wid, err = await asyncio.to_thread(apply, self.db_path, self.guild_id, row, names, issued_by)
            except Exception as exc:
                traceback.print_exc()
                err = repr(exc)[:300]
            try:
                await asyncio.to_thread(compoweb._smogg_post, "bot_cta_presence_done",
                                        {"p_key": key, "p_id": int(row["id"]), "p_warning": wid, "p_error": err})
            except Exception as exc:
                print(f"[ctapresence] no pude marcar la fila {row.get('id')}: {exc}")

    async def _splits(self, key: str):
        """Pedidos de la web de sacar gente del split de la CTA (migración v36)."""
        import compoweb
        try:
            rows = await asyncio.to_thread(compoweb._smogg_post, "bot_cta_split_take", {"p_key": key})
        except Exception as exc:
            if not self._warned_split:                           # sin la migración v36: se avisa una vez en la consola
                print(f"[ctapresence] no pude leer los pedidos de split de la web: {exc}")
                self._warned_split = True
            return
        self._warned_split = False
        cog = self.bot.get_cog("SplitsCog")
        for row in rows if isinstance(rows, list) else []:
            err = ""
            try:
                s, err = await asyncio.to_thread(remove_from_split, self.db_path, row)
                if s is not None and not err and cog is not None:
                    await cog.sync_split(s.id)
                    th = await cog._get_channel(s.thread_id) if s.thread_id else None
                    if th is not None:
                        who = row.get("created_by_name") or "staff desde la web"
                        await th.send(f"➖ <@{int(row['discord_id'])}> salió del split ({row.get('name') or ''}: no estaba en la party). Lo pidió {who}.",
                                      allowed_mentions=discord.AllowedMentions.none())
            except Exception as exc:
                traceback.print_exc()
                err = repr(exc)[:300]
            try:
                await asyncio.to_thread(compoweb._smogg_post, "bot_cta_split_done", {"p_key": key, "p_id": int(row["id"]), "p_error": err})
            except Exception as exc:
                print(f"[ctapresence] no pude marcar el pedido de split {row.get('id')}: {exc}")

    @poll.before_loop
    async def _wait_ready(self):
        await self.bot.wait_until_ready()


async def setup_ctapresence(bot, db_path: str, guild_id: int) -> CtaPresenceCog:
    cog = CtaPresenceCog(bot, db_path, guild_id)
    await bot.add_cog(cog, guilds=[discord.Object(id=guild_id)])
    return cog
