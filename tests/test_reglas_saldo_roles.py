"""Reglas de roles, saldo y listas parciales. Nunca toca la red."""
import ast
import asyncio
import os
import re
import sys
import types
import unittest
from datetime import datetime, timezone
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import test_raffles as tr  # noqa: E402
from test_give_deposits import DiscordBase, run, GUILD_ID  # noqa: E402
import discord  # noqa: E402
import bombs as bm  # noqa: E402
import casino_db  # noqa: E402
import economy_db as eco  # noqa: E402
import raffles_db  # noqa: E402
import registration as rg  # noqa: E402
import registration_db as rdb  # noqa: E402
import wujupon_db as wdb  # noqa: E402

with open(os.path.join(os.path.dirname(HERE), "bot.py"), encoding="utf-8") as _f:
    _SRC = _f.read()


def from_bot(name, ns):
    """Ejecuta una función de bot.py (sin decoradores) en el espacio de nombres `ns`."""
    node = next(n for n in ast.parse(_SRC).body if isinstance(n, ast.AsyncFunctionDef) and n.name == name)
    node.decorator_list = []
    exec(compile(ast.Module([node], []), "bot.py", "exec"), ns)
    return ns[name]


def admin_role(rid, guild, name="Jefe"):
    r = discord.Role(rid, name, guild)
    r.permissions = discord.Permissions(administrator=True)
    return r


class RolesTests(DiscordBase):
    def setUp(self):
        super().setUp()
        self.boss = admin_role(9001, self.guild)
        self.high = discord.Role(9002, "Alto", self.guild)
        self.high.position = 50
        self.low = discord.Role(9003, "Bajo", self.guild)
        self.low.position = 1
        self.guild.roles += [self.boss, self.high, self.low]
        self.council.top_role = types.SimpleNamespace(position=10)

    def addroll(self, rol=None, nombre=None):
        disc = types.SimpleNamespace(utils=types.SimpleNamespace(
            get=lambda seq, name: next((r for r in seq if r.name == name), None)), Forbidden=discord.Forbidden, Guild=object, Role=object)
        fn = from_bot("addroll_list_run", {"discord": disc, "re": re, "Optional": __import__("typing").Optional})
        self.alice.global_name = None
        return run(fn(self.guild, self.council, self.alice.mention, rol, nombre))

    def test_addroll_list_rechaza_roles_peligrosos_o_por_encima(self):
        for kw in ({"rol": self.boss}, {"nombre": "Jefe"}, {"rol": self.high}):
            self.assertNotIn("asignado", self.addroll(**kw))
        self.assertEqual(self.alice.roles, [self.r_member])
        self.assertIn("OK: 1", self.addroll(rol=self.low))
        self.assertIn(self.low, self.alice.roles)

    def test_addroll_list_con_prefijo_tambien(self):
        disc = types.SimpleNamespace(utils=types.SimpleNamespace(get=lambda seq, name: None), Forbidden=discord.Forbidden,
                                     AllowedMentions=discord.AllowedMentions)
        fn = from_bot("addroll_list", {"discord": disc, "commands": types.SimpleNamespace(Context=object)})
        out = []

        async def reply(text, **kw):
            out.append(text)
        ctx = types.SimpleNamespace(guild=self.guild, author=self.council, reply=reply,
                                    message=types.SimpleNamespace(mentions=[self.alice], role_mentions=[self.boss]))
        run(fn(ctx, args=f"{self.boss.mention} {self.alice.mention}"))
        self.assertNotIn(self.boss, self.alice.roles)
        self.assertNotIn("asignado", out[-1])

    def test_bomb_crear_rechaza_un_rol_por_encima_de_quien_lo_pide(self):
        cog = run(bm.setup_bombs(self.bot, self.db, GUILD_ID))
        i = self.inter(self.council)
        run(cog.crear.callback(cog, i, "Norte", self.high, self.bob))
        self.assertIn("por encima", i.text)
        i = self.inter(self.council)
        run(cog.crear.callback(cog, i, "Norte", self.low, self.bob))
        self.assertIn("creada", i.text)
        i = self.inter(self.council)
        run(cog.editar.callback(cog, i, "Norte", None, self.high, None))
        self.assertIn("por encima", i.text)

    def test_recuperar_devuelve_solo_los_roles_permitidos_y_avisa(self):
        cog = run(rg.setup_registration(self.bot, self.db, GUILD_ID, required_guild="Smogg", albion_guild_id="G",
                                        member_role_id=self.r_member.id))
        rdb.admin_link(self.db, self.alice.id, "Cazador", 1, char_id="x")
        rdb.save_left_member(self.db, self.alice.id, name="a", nick=None, roles=[(9001, "Jefe"), (9003, "Bajo")],
                             regs=rdb.get_registrations(self.db, self.alice.id))
        i = self.inter(self.council)
        run(cog.recuperar.callback(cog, i, self.alice))
        self.assertIn(self.low, self.alice.roles)
        self.assertNotIn(self.boss, self.alice.roles)
        self.assertIn("Jefe", i.text)


class SaldoTests(DiscordBase):
    def test_salir_del_servidor_no_borra_la_deuda(self):
        eco.apply_operation(self.db, kind="remove", actor_id=1, user_ids=[self.alice.id], amount=5000, request_key="d")
        self.fund(self.bob, 700)
        run(self.ecog.on_member_remove(self.alice))
        run(self.ecog.on_member_remove(self.bob))
        self.assertEqual((self.bal(self.alice), self.bal(self.bob)), (-5000, 0))

    def test_pago_por_rol_se_frena_si_no_estan_todos_los_miembros(self):
        self.guild.chunked = False

        async def boom(cache=True):
            raise asyncio.TimeoutError()
        self.guild.chunk = boom
        out = []

        async def reply(text=None, **kw):
            out.append(text)
        ctx = types.SimpleNamespace(guild=self.guild, author=self.admin, reply=reply)
        self.ecog._apply_and_report = mock.AsyncMock()
        run(self.ecog._role_operation(ctx, "add", self.r_member, 100, "t"))
        self.ecog._apply_and_report.assert_not_called()
        self.assertIn("No se modificó ningún balance", out[-1])

    def test_tiradas_por_ventas_tienen_tope_diario(self):
        wdb.init_schema(self.db)

        def sale(amount, key):
            return wdb.add_sale_progress(self.db, actor_id=1, user_id=7, amount=amount, threshold=4, request_key=key, reason="t", daily_cap=10)
        self.assertEqual(sale(4 * 8 + 1, "a"), (8, 8, 1))
        self.assertEqual(sale(4 * 100, "b"), (2, 10, 1))               # solo las 2 que faltaban
        self.assertEqual(sale(4, "c"), (0, 10, 1))
        with mock.patch.object(wdb, "utcnow_iso", lambda: "2999-01-01T00:00:00+00:00"):
            self.assertEqual(sale(4, "d")[0], 1)                       # otro día: vuelve a ganar


class RifaTests(DiscordBase):
    def test_bloqueado_del_casino_no_compra_rifa(self):
        self.cog = run(tr.rf.setup_raffles(self.bot, self.db, 1))
        self.fund(self.alice, 1000)
        r = raffles_db.create_raffle(self.db, guild_id=GUILD_ID, channel_id=2, creator_id=3, prize="X", price=100, duration_seconds=3600)
        raffles_db.set_message(self.db, r.id, 555)
        casino_db.toggle_ban(self.db, GUILD_ID, self.alice.id, 1)
        i = self.inter(self.alice)
        run(self.cog.on_buy(i, 1, 555))
        self.assertIn("bloqueado", i.text)
        self.assertEqual(self.bal(self.alice), 1000)


class HousekeepingTests(unittest.TestCase):
    def test_un_error_de_la_base_no_detiene_el_cierre_automatico(self):
        remind = mock.AsyncMock()

        def boom(*a):
            raise RuntimeError("database is locked")
        fn = from_bot("cta_housekeeping", {"cta_run_scheduled": mock.AsyncMock(), "db_fetchall": boom, "datetime": datetime,
                                           "timezone": timezone, "cta_remind_unclosed": remind})
        asyncio.run(fn())
        remind.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
