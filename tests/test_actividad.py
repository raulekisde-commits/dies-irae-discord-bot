"""/inactividad (actividad.py / actividad_db.py): fichas, niveles, pases entre guilds, fama semanal y el comando."""
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

from test_give_deposits import DiscordBase, run, GUILD_ID  # noqa: E402
import discord  # noqa: E402
import actividad as act  # noqa: E402
import actividad_db as adb  # noqa: E402
import guildcheck_db as gdb  # noqa: E402
import registration as rg  # noqa: E402
import registration_db as rdb  # noqa: E402
import ausencias as aus  # noqa: E402
from dbutil import connect  # noqa: E402
from permisos import STAFF_ROLE_ID  # noqa: E402


def member(cid, name, pve=0, kill=0, craft=0, gath=0, life=True):
    m = {"Id": cid, "Name": name, "KillFame": kill, "DeathFame": 0}
    if life:
        m["LifetimeStatistics"] = {"PvE": {"Total": pve, "Avalon": 0, "Mists": 0, "Hellgate": 0, "CorruptedDungeon": 0},
                                   "Gathering": {"All": {"Total": gath}}, "Crafting": {"Total": craft},
                                   "FishingFame": 0, "FarmingFame": 0}
    return m


class FameTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "t.sqlite3")

    def tearDown(self):
        self.tmp.cleanup()

    def test_parse(self):
        f = adb.parse_member_fame(member("a", "Ana", pve=10, kill=5, craft=3, gath=2))
        self.assertEqual((f["pve"], f["kill_fame"], f["crafting"], f["gathering"]), (10, 5, 3, 2))
        f = adb.parse_member_fame(member("a", "Ana", kill=5, life=False))
        self.assertIsNone(f.get("pve"))
        self.assertIsNone(adb.parse_member_fame({"Name": "x"}))

    def test_una_foto_por_semana_por_guild(self):
        t0 = datetime(2026, 11, 2, tzinfo=timezone.utc)
        self.assertEqual(adb.save_fame(self.db, "Smogg", [member("a", "Ana")], now=t0), 1)
        self.assertEqual(adb.save_fame(self.db, "Smogg", [member("a", "Ana")], now=t0 + timedelta(days=3)), 0)
        self.assertEqual(adb.save_fame(self.db, "Smogged", [member("b", "Beto")], now=t0 + timedelta(days=3)), 1)
        self.assertEqual(adb.save_fame(self.db, "Smogg", [member("a", "Ana")], now=t0 + timedelta(days=7)), 1)


class ActividadTests(DiscordBase):
    def setUp(self):
        super().setUp()
        rdb.init_schema(self.db)
        rdb.admin_link(self.db, self.alice.id, "Kingnian", 1, char_id="id-k")
        rdb.admin_link(self.db, self.bob.id, "zabonin", 1, char_id="id-z")
        self.now = datetime.now(timezone.utc)
        self._ingreso(self.alice.id, 60)
        self._ingreso(self.bob.id, 60)
        self.ws, self.we = gdb.week_bounds(-1, self.now)
        conn = connect(self.db)
        try:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS cta_runs (id INTEGER PRIMARY KEY, guild_id INTEGER, status TEXT, closes_at TEXT, kind TEXT DEFAULT 'cta');
                CREATE TABLE IF NOT EXISTS cta_positions (cta_id INTEGER, user_id INTEGER, slot_key TEXT, PRIMARY KEY (cta_id, user_id));
                CREATE TABLE IF NOT EXISTS cta_voice_sessions (id INTEGER PRIMARY KEY AUTOINCREMENT, cta_id INTEGER, user_id INTEGER, joined_at TEXT, left_at TEXT);
                CREATE TABLE IF NOT EXISTS kb_battles (battle_id TEXT PRIMARY KEY, cta_id INTEGER, loaded_at TEXT);
                CREATE TABLE IF NOT EXISTS kb_players (battle_id TEXT, name_norm TEXT, name TEXT, kills INTEGER DEFAULT 0,
                                                       deaths INTEGER DEFAULT 0, assists INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS orb_reports (id INTEGER PRIMARY KEY, guild_id INTEGER, kind TEXT, user_id INTEGER, rarity TEXT,
                                                        status TEXT, created_at TEXT, mates TEXT);""")
        finally:
            conn.close()

    def _ingreso(self, uid, days):
        conn = connect(self.db)
        try:
            at = (self.now - timedelta(days=days)).isoformat()
            conn.execute("UPDATE albion_links SET registered_at=? WHERE discord_id=?", (at, uid))
            conn.execute("UPDATE guild_periods SET start_at=? WHERE discord_id=?", (at, uid))
        finally:
            conn.close()

    def _run(self, rid, when, kind="cta", signed=(), voice=(), kb=()):
        conn = connect(self.db)
        try:
            conn.execute("INSERT INTO cta_runs(id, guild_id, status, closes_at, kind) VALUES (?,?,?,?,?)",
                         (rid, GUILD_ID, "closed", when.isoformat(), kind))
            for u in signed:
                conn.execute("INSERT INTO cta_positions VALUES (?,?,?)", (rid, u, "p1"))
            for u in voice:
                conn.execute("INSERT INTO cta_voice_sessions(cta_id, user_id, joined_at, left_at) VALUES (?,?,?,?)",
                             (rid, u, when.isoformat(), (when + timedelta(minutes=30)).isoformat()))
            if kb:
                conn.execute("INSERT INTO kb_battles VALUES (?,?,?)", (f"b{rid}", rid, when.isoformat()))
                for n in kb:
                    conn.execute("INSERT INTO kb_players(battle_id, name_norm, name, kills) VALUES (?,?,?,1)", (f"b{rid}", gdb.norm(n), n))
        finally:
            conn.close()

    def _semana(self, base_id, start, alice_kb, sin_kb, bob_kb):
        """7 CTA en la semana: Alice va por killboard a las primeras `alice_kb`; las `sin_kb` siguientes no tienen killboard (cuentan los anotados)."""
        a, b = self.alice.id, self.bob.id
        for n in range(7):
            kb = (["Kingnian"] if n < alice_kb else []) + (["zabonin"] if n < bob_kb else [])
            kb = [] if alice_kb <= n < alice_kb + sin_kb else (kb or ["Otro"])
            self._run(base_id + n, start + timedelta(hours=10 + 20 * n), signed=[a, b], kb=kb)

    def test_sin_killboard_cuentan_los_anotados(self):
        a, b = self.alice.id, self.bob.id
        self._run(1, self.ws + timedelta(hours=10), signed=[a, b])                    # sin killboard: los dos
        self._run(2, self.ws + timedelta(hours=30), signed=[a, b], voice=[a], kb=["zabonin"])   # Alice no aparece: se la saca
        f = adb.build(self.db, GUILD_ID, [a, b], self.ws, self.we, self.now)
        self.assertEqual([(f[u].cta_kb, f[u].cta_anotado, f[u].cta_total) for u in (a, b)], [(0, 1, 1), (1, 1, 2)])

    def test_cta_separadas_content_orbes_y_ausencia(self):
        a, b = self.alice.id, self.bob.id
        self._semana(100, self.ws, alice_kb=4, sin_kb=2, bob_kb=7)
        self._run(200, self.ws + timedelta(days=2), kind="content", signed=[a])
        conn = connect(self.db)
        try:
            conn.execute("INSERT INTO orb_reports(guild_id, kind, user_id, rarity, status, created_at, mates) VALUES (?,?,?,?,?,?,?)",
                         (GUILD_ID, "core", b, "dorado", "approved", (self.ws + timedelta(days=1)).isoformat(), str(a)))
        finally:
            conn.close()
        aus.init_schema(self.db)
        aus.add_ausencia(self.db, GUILD_ID, a, "viaje", 3, now=self.ws + timedelta(days=3))
        f = adb.build(self.db, GUILD_ID, [a, b], self.ws, self.we, self.now)
        fa, fb = f[a], f[b]
        self.assertEqual((fa.cta_kb, fa.cta_anotado, fa.cta_total, fa.cta_pedidas, fa.cta_hechas), (4, 2, 6, 7, 7))
        self.assertFalse(fa.cumple)
        self.assertEqual((fa.content, fa.orbes, fa.orbes_pts), (1, 1, 5))
        self.assertEqual(fa.nivel, "fuera_cta")                      # no cumple, pero hace otro contenido
        self.assertEqual(len(fa.ausencias), 1)                       # la ausencia solo se menciona
        self.assertEqual(fa.cta_pedidas, 7)
        self.assertTrue(fb.cumple)
        self.assertEqual(fb.nivel, "muy_activo")                      # cumple y participó en un orbe
        self.assertEqual(adb.ordenar(f.values(), self.now)[0].user_id, a)

    def test_inactivo_y_nuevo(self):
        a, b = self.alice.id, self.bob.id
        self._ingreso(b, 3)
        self._semana(100, self.ws, alice_kb=0, sin_kb=0, bob_kb=0)
        conn = connect(self.db)
        try:
            conn.execute("DELETE FROM cta_positions")
        finally:
            conn.close()
        f = adb.build(self.db, GUILD_ID, [a, b], self.ws, self.we, self.now)
        self.assertEqual(f[a].nivel, "inactivo")
        self.assertEqual(f[b].nivel, "nuevo")

    def test_pases_entre_guilds(self):
        a, b = self.alice.id, self.bob.id
        rdb.set_guild(self.db, b, "Smogged", 1)
        self._ingreso(b, 60)
        w2s, w2e = gdb.week_bounds(-2, self.now)
        self._semana(100, self.ws, alice_kb=0, sin_kb=0, bob_kb=7)
        self._semana(300, w2s, alice_kb=1, sin_kb=0, bob_kb=7)
        weeks = [adb.build(self.db, GUILD_ID, [a, b], s, e, self.now) for s, e in ((self.ws, self.we), (w2s, w2e))]
        sug = adb.sugerencias_guild(weeks, "Smogg", "Smogged")
        self.assertEqual([f.user_id for f in sug["subir"]], [b])
        self.assertEqual([f.user_id for f in sug["bajar"]], [a])

    def test_fama_del_periodo(self):
        a = self.alice.id
        adb.save_fame(self.db, "Smogg", [member("id-k", "Kingnian", pve=1000, kill=10, craft=5, gath=0)], now=self.ws - timedelta(hours=1))
        adb.save_fame(self.db, "Smogg", [member("id-k", "Kingnian", pve=4000, kill=60, craft=5, gath=7)], now=self.we - timedelta(hours=1))
        f = adb.build(self.db, GUILD_ID, [a], self.ws, self.we, self.now)[a]
        self.assertEqual(f.fama, {"pve": 3000, "pvp": 50, "crafting": 0, "gathering": 7})
        self.assertEqual(f.fama_total, 3057)

    def test_excel(self):
        a, b = self.alice.id, self.bob.id
        self._semana(100, self.ws, alice_kb=2, sin_kb=0, bob_kb=7)
        f = adb.build(self.db, GUILD_ID, [a, b], self.ws, self.we, self.now)
        data = adb.to_xlsx(adb.ordenar(f.values(), self.now), {"subir": [], "bajar": [f[a]]}, "t", self.now)
        import io
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(data))
        self.assertEqual(wb.sheetnames, ["Ranking", "Bajo el mínimo", "Cambio de guild"])
        self.assertEqual(wb["Ranking"]["A3"].value, "Kingnian")
        self.assertEqual(wb["Bajo el mínimo"].max_row, 3)


class RosterHookTests(DiscordBase):
    def test_refresco_de_la_lista_guarda_la_fama_de_guilds_frescas(self):
        reg = run(rg.setup_registration(self.bot, self.db, GUILD_ID, required_guild="Smogg", albion_guild_id="GID",
                                        member_role_id=self.r_member.id))
        reg._raw_members = {"Smogg": [member("id-k", "Kingnian", pve=5)], "Smogged": [member("id-z", "zabonin")]}
        run(reg._save_fame({"smogg"}))                               # Smogged no se pudo bajar esta vez: no se guarda
        conn = connect(self.db)
        try:
            rows = [tuple(r) for r in conn.execute("SELECT char_id, guild_name, pve FROM albion_fame")]
        finally:
            conn.close()
        self.assertEqual(rows, [("id-k", "Smogg", 5)])
        self.assertEqual(reg._raw_members, {})


class ActividadCogTests(ActividadTests):
    def setUp(self):
        super().setUp()
        self.p = mock.patch.object(act, "MIEMBRO_ROLE_ID", self.r_member.id)
        self.p.start()
        self.cog = run(act.setup_actividad(self.bot, self.db, GUILD_ID))
        self.staff = discord.Member(777, "Staffer", roles=[discord.Role(STAFF_ROLE_ID, "Staff", self.guild)], guild=self.guild)
        self.guild.members.append(self.staff)

    def tearDown(self):
        self.p.stop()
        super().tearDown()

    def test_solo_staff_y_council(self):
        i = self.inter(self.alice)
        run(self.cog.ranking.callback(self.cog, i))
        self.assertIn("🔒", i.text)

    def test_ranking_publico_con_excel(self):
        self._semana(100, self.ws, alice_kb=2, sin_kb=1, bob_kb=7)
        i = self.inter(self.staff)
        run(self.cog.ranking.callback(self.cog, i))
        _c, kw = i.response.sent[-1]
        self.assertFalse(kw.get("ephemeral"))
        self.assertTrue(kw["file"].filename.endswith(".xlsx"))
        pages = kw["view"].pages
        self.assertIn("7 CTA por semana", pages[0].description)
        self.assertIn("**Kingnian**", pages[1].description)
        self.assertIn("CTA **3/7**", pages[1].description)
        self.assertIn("🗡️ 2 killboard · 📝 1 anotado", pages[1].description)
        self.assertLess(pages[1].description.index("Kingnian"), pages[1].description.index("zabonin"))
        view = kw["view"]
        self.assertIsNone(view.timeout)                              # los botones no vencen
        self.assertTrue(run(view.interaction_check(self.inter(self.alice))))   # cualquiera puede pasar de página

    def test_ficha_jugador(self):
        self._semana(100, self.ws, alice_kb=2, sin_kb=1, bob_kb=7)
        i = self.inter(self.staff)
        run(self.cog.jugador.callback(self.cog, i, self.alice))
        emb = i.response.sent[-1][1]["embed"]
        self.assertIn("Kingnian", emb.title)
        i = self.inter(self.staff)
        run(self.cog.jugador.callback(self.cog, i, self.council))
        self.assertIn("no tiene personaje", i.text)


if __name__ == "__main__":
    unittest.main()
