import os, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import discord_stub  # noqa: E402
discord_stub.install()
import ctapresence as cp  # noqa: E402
from dbutil import connect  # noqa: E402

G, U, BOT = 1, 10, 99
ROW = {"id": 3, "guild_id": "1", "run_id": 517, "title": "CTA ZvZ #517", "kind": "skipper", "name": "Mortadela4",
       "albion_guild": "Smogged", "discord_id": None, "pct": 73.4, "left_at": None, "warn": True, "warning_id": None}


class CtaPresenceTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".sqlite3"); os.close(fd)

    def tearDown(self):
        os.remove(self.db)

    def warnings(self):
        c = connect(self.db)
        try:
            return [dict(r) for r in c.execute("SELECT id, user_id, reason, issued_by FROM warnings")]
        finally:
            c.close()

    def test_pone_y_saca_el_warning(self):
        wid, err = cp.apply(self.db, G, ROW, {"mortadela4": U}, BOT)
        self.assertEqual(err, "")
        w = self.warnings()
        self.assertEqual([(x["id"], x["user_id"], x["issued_by"]) for x in w], [(wid, U, BOT)])
        self.assertIn("73 %", w[0]["reason"])
        self.assertIn("skipper", w[0]["reason"])
        # tomado otra vez (reintento): no duplica
        self.assertEqual(cp.apply(self.db, G, dict(ROW, warning_id=wid), {"mortadela4": U}, BOT), (wid, ""))
        self.assertEqual(len(self.warnings()), 1)
        # staff lo desmarca: se borra
        self.assertEqual(cp.apply(self.db, G, dict(ROW, warn=False, warning_id=wid), {}, BOT), (None, ""))
        self.assertEqual(self.warnings(), [])

    def test_sin_personaje_registrado_avisa_el_error(self):
        wid, err = cp.apply(self.db, G, ROW, {}, BOT)
        self.assertIsNone(wid)
        self.assertIn("no tiene personaje registrado", err)
        self.assertEqual(self.warnings(), [])

    def test_desconectado_antes_usa_el_discord_de_la_web(self):
        row = dict(ROW, kind="left_early", discord_id=str(U), name="Alter1", pct=None)
        wid, err = cp.apply(self.db, G, row, {}, BOT)
        self.assertEqual(err, "")
        self.assertIn("se desconectó antes", self.warnings()[0]["reason"])

    def test_no_duplica_el_skipper_de_la_lista_subida_a_mano(self):
        import cta_autowarn
        cta_autowarn.init_schema(self.db)
        c = connect(self.db)
        c.execute("INSERT INTO warnings(id, guild_id, user_id, reason, issued_by, created_at) VALUES (50, 1, 10, 'x', 1, 'now')")
        c.execute("INSERT INTO cta_auto_warnings(cta_id, user_id, kind, warning_id) VALUES (517, 10, 'skipper', 50)")
        c.commit(); c.close()
        self.assertEqual(cp.apply(self.db, G, ROW, {"mortadela4": U}, BOT), (None, ""))
        self.assertEqual(len(self.warnings()), 1)
        cp.apply(self.db, G, dict(ROW, warn=False), {}, BOT)          # desmarcarlo en la web no toca el del hilo de stats
        self.assertEqual(len(self.warnings()), 1)

    def test_motivos_nuevos(self):
        self.assertIn("no estuvo en la party", cp.reason(dict(ROW, kind="not_in_party")))
        self.assertIn("no se conectó", cp.reason(dict(ROW, kind="no_show")))
        wid, err = cp.apply(self.db, G, dict(ROW, kind="no_show", discord_id=str(U)), {}, BOT)
        self.assertEqual(err, "")
        self.assertIsNotNone(wid)

    def test_sacar_del_split(self):
        import splits_db as sdb
        sdb.init_schema(self.db)
        sid = sdb.create_split(self.db, guild_id=G, creator_id=BOT, title="CTA", people=[U, 11], looters=[12], source_cta_id=517)
        row = {"id": 1, "run_id": 517, "discord_id": str(U), "name": "Mortadela4"}
        s, err = cp.remove_from_split(self.db, row)
        self.assertEqual((s.id, err), (sid, ""))
        self.assertNotIn(U, sdb.get_split(self.db, sid).people)
        s, err = cp.remove_from_split(self.db, row)                   # repetido: no falla
        self.assertEqual(err, "")
        _, err = cp.remove_from_split(self.db, dict(row, discord_id=str(12)))   # looter: sale de los dos
        self.assertEqual(err, "")
        got = sdb.get_split(self.db, sid)
        self.assertEqual((got.people, [lt.user_id for lt in got.looters]), ([11], []))
        self.assertEqual(cp.remove_from_split(self.db, dict(row, run_id=1))[1], "esta CTA no tiene split")
        self.assertIn("Discord", cp.remove_from_split(self.db, dict(row, discord_id=None))[1])


if __name__ == "__main__":
    unittest.main()
