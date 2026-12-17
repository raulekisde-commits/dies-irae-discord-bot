import asyncio, os, sys, tempfile, unittest
from datetime import timedelta
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import discord_stub  # noqa: E402
discord_stub.install()
import bounders_db as bdb  # noqa: E402
import bounders as bnd  # noqa: E402
import wbweb  # noqa: E402

G = 1509699859635245097
POS = [{"no": 1, "name": "Tank", "emoji": "", "options": []}]


class FakeBot:
    def get_guild(self, _id):
        return None


class WbWebTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "t.sqlite3")
        bdb.init_schema(self.db)
        self.t0 = bdb.now_dt() - timedelta(hours=2)

    def tearDown(self):
        self.tmp.cleanup()

    def test_payload_lleva_horas_y_estado(self):
        rid = bdb.create_run(self.db, G, 10, 77, "WB", POS, None, now=self.t0)
        bdb.start_run(self.db, rid, now=self.t0 + timedelta(minutes=10))
        bdb.end_run(self.db, rid, now=self.t0 + timedelta(minutes=40))
        p = wbweb.build_payload(bdb.get_run(self.db, rid), G, "Wuju", "WujuChar")
        self.assertEqual((p["guild_id"], p["run_id"], p["status"], p["creator_id"]), (str(G), rid, "closed", "77"))
        self.assertEqual((p["creator_name"], p["creator_char"], p["comp"]), ("Wuju", "WujuChar", "WB"))
        self.assertTrue(p["created_at"] and p["started_at"] and p["ended_at"])
        self.assertLess(p["created_at"], p["started_at"]); self.assertLess(p["started_at"], p["ended_at"])

    def test_payload_cancelado_y_sin_nombres(self):
        rid = bdb.create_run(self.db, G, 10, 77, "WB", POS, None, now=self.t0)
        bdb.cancel_run(self.db, rid)
        p = wbweb.build_payload(bdb.get_run(self.db, rid), G)
        self.assertEqual((p["status"], p["creator_name"], p["started_at"]), ("cancelled", "", None))

    def test_el_cog_manda_el_wb_de_bounders_y_nunca_rompe(self):
        cog = bnd.BoundersCog(FakeBot(), self.db, G, 1, 2)
        rid = bdb.create_run(self.db, G, 10, 77, "WB", POS, None, now=self.t0)
        sent = []
        with mock.patch("ctaweb.bot_key", return_value="k" * 20), mock.patch("wbweb.push", side_effect=lambda p, k: sent.append((p, k))):
            asyncio.run(cog._wbweb_worker(rid, 0))
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0][0]["run_id"], rid)
        # sin clave: no manda nada
        sent.clear()
        with mock.patch("ctaweb.bot_key", return_value=""), mock.patch("wbweb.push", side_effect=lambda p, k: sent.append(p)):
            asyncio.run(cog._wbweb_worker(rid, 0))
        self.assertEqual(sent, [])
        # si Supabase falla se reintenta una vez y no levanta error
        cog.WBWEB_RETRY = 0
        calls = []
        def boom(p, k):
            calls.append(1); raise RuntimeError("caído")
        with mock.patch("ctaweb.bot_key", return_value="k" * 20), mock.patch("wbweb.push", side_effect=boom):
            asyncio.run(cog._wbweb_worker(rid, 0))
        self.assertEqual(len(calls), 2)

    def test_otro_servidor_no_se_manda(self):
        cog = bnd.BoundersCog(FakeBot(), self.db, 999999, 1, 2)
        rid = bdb.create_run(self.db, G, 10, 77, "WB", POS, None, now=self.t0)   # run de otra guild
        sent = []
        with mock.patch("ctaweb.bot_key", return_value="k" * 20), mock.patch("wbweb.push", side_effect=lambda p, k: sent.append(p)):
            asyncio.run(cog._wbweb_worker(rid, 0))
        self.assertEqual(sent, [])


if __name__ == "__main__":
    unittest.main()
