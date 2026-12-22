"""Tickets de cambio de moneda, embo y Guild Shop: ticket propio, canal borrado a mano y doble envío. Nunca toca la red."""
import asyncio
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import test_casino_duels_cm as cm  # noqa: E402
import test_guildshop_ticket as tgt  # noqa: E402
from test_give_deposits import DiscordBase, run, GUILD_ID  # noqa: E402
import discord  # noqa: E402
import deposits_db as ddb  # noqa: E402
import economy_db as eco  # noqa: E402
import embo_db  # noqa: E402
import embo_tickets as et  # noqa: E402
import embo_tickets_db as etdb  # noqa: E402
import guildshop_db as gdb  # noqa: E402


async def _slow(guild):
    """create_text_channel que cede el control, como el real: deja entrar un segundo envío en el medio."""
    old = guild.create_text_channel

    async def create(*a, **kw):
        await asyncio.sleep(0.02)
        return await old(*a, **kw)
    guild.create_text_channel = create


async def _both(guild, call):
    await _slow(guild)
    await asyncio.gather(call(), call())


class CambioMonedaCuidados(DiscordBase):
    def setUp(self):
        super().setUp()
        self.cog = run(cm.dp.setup_deposits(self.bot, self.db, GUILD_ID))
        self.cog.close_delay = 0

    last_channel = cm.CambioMonedaTests.last_channel
    open_sell = cm.CambioMonedaTests.open_sell
    open_buy = cm.CambioMonedaTests.open_buy
    press = cm.CambioMonedaTests.press

    def test_council_no_acredita_su_propia_compra(self):
        self.open_buy(self.council)
        ch = self.last_channel()
        i = self.press("on_buy_add", self.council, ch)
        self.assertIn("tu propio ticket", i.text)
        j = self.inter(self.council, ch)
        run(self.cog.confirm_buy_add(j, ddb.get_by_channel(self.db, ch.id).id, ch.sent[0]))
        self.assertIn("tu propio ticket", j.text)
        self.assertEqual(self.bal(self.council), 0)

    def test_council_no_acepta_su_propio_cobro(self):
        self.fund(self.council, 5000)
        self.open_sell(self.council)
        ch = self.last_channel()
        i = self.press("on_sell_accept", self.council, ch)
        self.assertEqual(i.modals, [])
        self.assertIn("tu propio ticket", i.text)
        j = self.inter(self.council, ch)
        run(self.cog.on_sell_submitted(j, ddb.get_by_channel(self.db, ch.id).id, "5000", ch.sent[0]))
        self.assertEqual(self.bal(self.council), 5000)

    def test_borrar_el_canal_cierra_el_ticket_y_descongela(self):
        self.fund(self.alice, 5000)
        self.open_sell()
        ch = self.last_channel()
        self.assertTrue(eco.is_frozen(self.db, self.alice.id))
        run(self.cog.on_guild_channel_delete(ch))
        self.assertEqual(ddb.get_by_channel(self.db, ch.id).status, "closed")
        self.assertFalse(eco.is_frozen(self.db, self.alice.id))

    def test_al_arrancar_cierra_solo_los_tickets_sin_canal(self):
        self.open_buy(self.alice)
        gone = self.last_channel()
        self.open_buy(self.bob)
        alive = self.last_channel()
        self.guild._channels.pop(gone.id)                      # se borró con el bot apagado
        run(self.cog.on_ready())
        self.assertEqual(ddb.get_by_channel(self.db, gone.id).status, "closed")
        self.assertEqual(ddb.get_by_channel(self.db, alive.id).status, "open")

    def test_al_arrancar_un_error_de_discord_no_cierra_nada(self):
        self.open_buy(self.alice)
        ch = self.last_channel()
        self.guild._channels.pop(ch.id)

        async def boom(_cid):
            raise discord.Forbidden("no lo veo")
        self.bot.fetch_channel = boom
        run(self.cog.on_ready())
        self.assertEqual(ddb.get_by_channel(self.db, ch.id).status, "open")

    def test_doble_envio_abre_un_solo_ticket(self):
        run(_both(self.guild, lambda: self.cog.on_buy_submitted(self.inter(self.alice), "1000")))
        self.assertEqual(len(self.guild.created_channels), 1)


class EmboCuidados(DiscordBase):
    def setUp(self):
        super().setUp()
        embo_db.init_schema(self.db)
        self.cog = run(et.setup_embo_tickets(self.bot, self.db, GUILD_ID))
        self.cog.close_delay = 0

    def open(self, user):
        run(self.cog.on_buy_submitted(self.inter(user), "5"))
        return self.guild.created_channels[-1]

    def test_council_no_acepta_su_propio_ticket_pero_lo_puede_cancelar(self):
        self.fund(self.council, 1000)
        ch = self.open(self.council)
        i = self.inter(self.council, ch, ch.sent[0])
        run(self.cog.on_accept(i))
        self.assertEqual(i.modals, [])
        self.assertIn("tu propio ticket", i.text)
        t = etdb.get_by_channel(self.db, ch.id)
        j = self.inter(self.council, ch)
        run(self.cog.on_accept_submitted(j, t.id, "5", "1"))
        self.assertIn("tu propio ticket", j.text)
        self.assertEqual(self.bal(self.council), 1000)
        run(self.cog.on_cancel(self.inter(self.council, ch)))
        self.assertEqual(etdb.get_ticket(self.db, t.id).status, "closed")

    def test_borrar_el_canal_cierra_el_ticket(self):
        ch = self.open(self.alice)
        run(self.cog.on_guild_channel_delete(ch))
        self.assertIsNone(etdb.open_ticket_of(self.db, GUILD_ID, self.alice.id))

    def test_al_arrancar_cierra_los_tickets_sin_canal(self):
        ch = self.open(self.alice)
        self.guild._channels.pop(ch.id)
        run(self.cog.on_ready())
        self.assertIsNone(etdb.open_ticket_of(self.db, GUILD_ID, self.alice.id))

    def test_doble_envio_abre_un_solo_ticket(self):
        run(_both(self.guild, lambda: self.cog.on_buy_submitted(self.inter(self.alice), "5")))
        self.assertEqual(len(self.guild.created_channels), 1)


class GuildShopCuidados(tgt._Harness):
    def setUp(self):
        super().setUp()
        import wujupon_db as wdb
        wdb.init_schema(self.db)
        wdb.give_card(self.db, actor_id=1, user_id=self.buyer.id, prize_key=tgt.T20, reason="t")

    def test_borrar_el_canal_cierra_y_devuelve_la_carta(self):
        ch, _ = self.open_ticket()
        t = gdb.get_ticket_by_channel(self.db, ch.id)
        self.assertEqual(gdb.attach_discount_card(self.db, t.id, self.buyer.id, tgt.T20), "ok")
        self.assertEqual(gdb.discount_cards_available(self.db, self.buyer.id), {})
        run(self.cog.on_guild_channel_delete(ch))
        self.assertEqual(gdb.get_ticket(self.db, t.id).status, "closed")
        self.assertEqual(gdb.discount_cards_available(self.db, self.buyer.id), {tgt.T20: 1})

    def test_al_arrancar_cierra_los_tickets_sin_canal(self):
        ch, _ = self.open_ticket()
        self.guild._channels.pop(ch.id)
        run(self.cog.on_ready())
        self.assertEqual(gdb.get_ticket_by_channel(self.db, ch.id).status, "closed")

    def test_doble_envio_abre_un_solo_ticket(self):
        run(_both(self.guild, lambda: self.cog.on_buy_submitted(self.inter(self.buyer), "1x Capa")))
        self.assertEqual(len(self.guild.created_channels), 1)


if __name__ == "__main__":
    unittest.main()
