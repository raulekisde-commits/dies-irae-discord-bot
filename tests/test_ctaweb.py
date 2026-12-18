import json, os, sqlite3, sys, tempfile, unittest
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import ctaweb  # noqa: E402

SCHEMA = """
CREATE TABLE cta_runs (id INTEGER PRIMARY KEY, guild_id INTEGER, composition_name TEXT, snapshot_json TEXT, created_at TEXT,
  closes_at TEXT, closed_at TEXT, status TEXT, final_state TEXT, kind TEXT DEFAULT 'cta', title TEXT);
CREATE TABLE cta_signups (id INTEGER PRIMARY KEY, cta_id INTEGER, slot_key TEXT, user_id INTEGER, chosen_option TEXT, signed_at TEXT);
CREATE TABLE albion_links (id INTEGER PRIMARY KEY, discord_id INTEGER, char_name TEXT);
CREATE TABLE cta_bombs (cta_id INTEGER, user_id INTEGER, added_at TEXT);
"""
BIG = 123456789012345678          # ids de Discord: más largos que lo que JavaScript guarda exacto
SNAP = {"name": "ZvZ", "builds_url": "https://x.workers.dev/?compo=abc",
        "slots": [{"party_no": 2, "position_no": 1, "role_name": "Healer", "emoji": ""},
                  {"party_no": 1, "position_no": 2, "role_name": "GALATINAS / Spiked", "emoji": "⚔️"},
                  {"party_no": 1, "position_no": 1, "role_name": "Tank", "emoji": ""}]}


class CtaWebTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".sqlite3"); os.close(fd)
        c = sqlite3.connect(self.db); c.executescript(SCHEMA)
        c.execute("INSERT INTO cta_runs VALUES (7, 999999999999, 'ZvZ', ?, '2026-12-10T20:00:00+00:00', '2026-12-10T21:00:00+00:00', NULL, 'open', NULL, 'cta', NULL)",
                  (json.dumps(SNAP),))
        c.execute("INSERT INTO cta_signups VALUES (1, 7, '1:1', ?, NULL, '2026-12-10T20:01:00')", (BIG,))
        c.execute("INSERT INTO cta_signups VALUES (2, 7, '1:2', 55555, 'Spiked', '2026-12-10T20:02:00')")
        c.execute("INSERT INTO albion_links VALUES (1, ?, 'Wujumecanicos')", (BIG,))
        c.execute("INSERT INTO albion_links VALUES (2, ?, 'OtroPj')", (BIG,))
        c.execute("INSERT INTO cta_bombs VALUES (7, 77777, '2026-12-10T20:03:00')")
        c.commit(); c.close()

    def tearDown(self):
        os.remove(self.db)

    def test_payload(self):
        raw = ctaweb.collect(self.db, 7)
        self.assertEqual(ctaweb.user_ids(raw), [BIG, 55555, 77777])
        p = ctaweb.build_payload(raw, 999999999999, {BIG: "Wuju_"})
        self.assertEqual(p["guild_id"], "999999999999")
        self.assertEqual(p["status"], "open")
        self.assertEqual(p["title"], "CTA ZvZ #7")
        self.assertEqual([(s["n"], s["party"], s["pos"], s["role"]) for s in p["data"]["slots"]],
                         [(1, 1, 1, "Tank"), (2, 1, 2, "GALATINAS / Spiked"), (3, 2, 1, "Healer")])
        s1, s2 = p["data"]["signups"]
        self.assertEqual(s1, {"discord_id": str(BIG), "name": "Wuju_", "char": "Wujumecanicos", "alts": ["OtroPj"], "slot": "1:1",
                              "option": None, "at": "2026-12-10T20:01:00"})
        self.assertEqual((s2["char"], s2["option"], s2["name"]), (None, "Spiked", ""))
        self.assertEqual(p["data"]["bombs"], [{"discord_id": "77777", "name": "", "char": None}])
        self.assertEqual(p["data"]["cls"], [])
        self.assertEqual(p["data"]["builds_url"], SNAP["builds_url"])
        self.assertIsNone(p["data"]["final_at"])                  # sin terminar (y la tabla de prueba no tiene la columna)
        json.dumps(p)                                             # se puede mandar tal cual
        self.assertIsNone(p["data"]["split"])                     # todavía sin split

    def test_split_de_la_cta(self):
        import splits_db as sdb
        sdb.init_schema(self.db)
        sid = sdb.create_split(self.db, guild_id=5, creator_id=1, title="CTA", people=[BIG, 55555], looters=[77777], source_cta_id=7)
        sdb.set_location(self.db, sid, channel_id=20, message_id=30)
        sp = ctaweb.build_payload(ctaweb.collect(self.db, 7), 5)["data"]["split"]
        self.assertEqual((sp["id"], sp["status"], sp["url"]), (sid, "open", "https://discord.com/channels/5/20/30"))
        self.assertEqual((sp["people"], sp["looters"]), ([str(BIG), "55555", "77777"], ["77777"]))

    def test_cancelada_y_combatlog(self):
        c = sqlite3.connect(self.db)
        c.execute("UPDATE cta_runs SET status='cancelled', final_state='cancelled' WHERE id=7")
        c.execute("INSERT INTO cta_runs (id, guild_id, composition_name, snapshot_json, status, kind) VALUES (8, 1, 'x', '{}', 'open', 'combatlog')")
        c.commit(); c.close()
        p = ctaweb.build_payload(ctaweb.collect(self.db, 7), 1)
        self.assertEqual((p["status"], p["final_state"]), ("closed", "cancelled"))
        raw = ctaweb.collect(self.db, 7); raw["run"]["final_at"] = "2026-12-10T22:30:00+00:00"
        self.assertEqual(ctaweb.build_payload(raw, 1)["data"]["final_at"], "2026-12-10T22:30:00+00:00")
        self.assertIsNone(ctaweb.collect(self.db, 8))
        self.assertIsNone(ctaweb.collect(self.db, 99))

    def test_hash_estable(self):
        p = ctaweb.build_payload(ctaweb.collect(self.db, 7), 1)
        self.assertEqual(ctaweb.payload_hash(p), ctaweb.payload_hash(json.loads(json.dumps(p))))

    def test_clave_y_push(self):
        with mock.patch.dict(os.environ, {"SMOGG_SPECS_KEY": "k" * 20}):
            self.assertEqual(ctaweb.bot_key(self.db), "k" * 20)
        import compoweb
        with mock.patch.object(compoweb, "_smogg_post", return_value={"ok": True}) as post:
            ctaweb.push({"run_id": 7}, "k" * 20)
        post.assert_called_once_with("bot_cta_push", {"p_key": "k" * 20, "p_payload": {"run_id": 7}})
        with self.assertRaises(compoweb.WebError):
            ctaweb.push({}, "")

    def test_loot(self):
        with mock.patch("compoweb._smogg_post", return_value={"txt": "a;b", "lines": 2, "dups": 1, "uploaders": 3}) as m:
            res = ctaweb.fetch_loot(999, 7, "k" * 20)
        m.assert_called_once()
        self.assertEqual(m.call_args[0][0], "bot_cta_loot_get")
        self.assertEqual(m.call_args[0][1], {"p_key": "k" * 20, "p_guild": "999", "p_run": 7})
        txt, note = ctaweb.loot_summary(res, 7)
        self.assertEqual(txt, "a;b")
        self.assertIn("2 líneas", note); self.assertIn("1 duplicadas", note); self.assertIn("3 personas", note)
        self.assertIsNone(ctaweb.loot_summary({"txt": "  ", "lines": 0}, 7))
        self.assertIsNone(ctaweb.loot_summary(None, 7))
        with self.assertRaises(Exception):
            ctaweb.fetch_loot(999, 7, "")


if __name__ == "__main__":
    unittest.main()
