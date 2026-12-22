"""Tickets cuyo canal ya no existe (lo borraron a mano o con el bot apagado): se cierran para que no queden abiertos para siempre.

Lo usan cambio de moneda, embo y Guild Shop."""
import traceback
from typing import Awaitable, Callable, Iterable, Tuple

import discord


async def close_orphans(bot, guild_id: int, tickets: Iterable[Tuple[int, int]], close: Callable[[int], Awaitable]) -> int:
    """Llama a `close(ticket_id)` por cada (ticket, canal) cuyo canal Discord confirma que no existe. Ante cualquier otro error
    (sin permiso, red) no toca nada."""
    guild = bot.get_guild(guild_id)
    if guild is None or getattr(guild, "unavailable", False):
        return 0
    closed = 0
    for ticket_id, channel_id in tickets:
        if guild.get_channel(channel_id) is not None:
            continue
        try:
            await bot.fetch_channel(channel_id)
        except discord.NotFound:
            try:
                await close(ticket_id)
                closed += 1
            except Exception:
                traceback.print_exc()
        except Exception as exc:
            print(f"⚠️ Ticket #{ticket_id}: no pude comprobar su canal: {exc!r}")
    return closed
