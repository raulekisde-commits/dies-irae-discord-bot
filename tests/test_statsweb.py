import os, sys, tempfile, unittest
from datetime import datetime, timedelta, timezone
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import statsweb  # noqa: E402
import registration_db as rdb  # noqa: E402
import killboard_db as kb  # noqa: E402
from dbutil import connect  # noqa: E402

GUILD = 999
ALICE, BOB = 111, 222
LOOT = ("timestamp_utc;looted_by__alliance;looted_by__guild;looted_by__name;item_id;item_name;quantity;"
        "looted_from__alliance;looted_from__guild;looted_from__name;server__region\n"
        "2026-12-13T00:04:07.544Z;A;Smogg;Kingnian;T8_BAG;Bag;2;B;Enemy;Rival;west\n"
        "2026-12-13T00:04:09.000Z;B;Enemy;Rival;T6_CAPE;Cape;1;A;Smogg;KingAlt;west\n"
        "2026-12-13T00:04:10.000Z;A;Smogg;kingnian;T4_POTION;Pot;5;;;;west\n")


class StatsWebTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "bot.sqlite3")
        rdb.init_schema(self.db)
        kb.init_schema(self.db)
        rdb.admin_link(self.db, ALICE, "Kingnian", 1, char_id="id-k")
        rdb.admin_link(self.db, BOB, "Zabonin", 1, char_id="id-z")
        import alters_db, bombs_db, warnings_sys, ausencias
        alters_db.init_schema(self.db)
        bombs_db.init_schema(self.db)
        warnings_sys.init_schema(self.db)
        ausencias.init_schema(self.db)
        conn = connect(self.db)
        try:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS cta_runs (id INTEGER PRIMARY KEY, guild_id INTEGER, status TEXT, closes_at TEXT, kind TEXT DEFAULT 'cta');
                CREATE TABLE IF NOT EXISTS cta_positions (cta_id INTEGER, user_id INTEGER, slot_key TEXT, role_id INTEGER, role_name TEXT);""")
            conn.execute("INSERT INTO alters(user_id, alter_name, added_by, created_at) VALUES (?,?,?,?)",
                         (ALICE, "KingAlt", 1, "2026-01-01T00:00:00+00:00"))
            conn.execute("INSERT INTO kb_battles(battle_id, cta_id, loaded_by, loaded_at) VALUES ('b1', NULL, 1, '2026-12-01T00:00:00+00:00')")
            conn.execute("INSERT INTO kb_players(battle_id, name_norm, name, kills, deaths, ip_avg, ip_max, ip_min, first5) "
                         "VALUES ('b1','kingnian','Kingnian',3,1,1400,1450,1350,1)")
            conn.execute("INSERT INTO kb_players(battle_id, name_norm, name, kills, deaths) VALUES ('b1','kingalt','KingAlt',2,0)")
            conn.execute("INSERT INTO kb_weapons(battle_id, name_norm, weapon, uses) VALUES ('b1','kingnian','2H_HOLYSTAFF',4)")
            for i, reason in enumerate(["Skip", "Skip", "Tarde"], 1):
                conn.execute("INSERT INTO warnings(id, guild_id, user_id, reason, issued_by, created_at) VALUES (?,?,?,?,?,?)",
                             (i, GUILD, ALICE, reason, 5, f"2026-12-0{i}T10:00:00+00:00"))
            conn.execute("INSERT INTO warnings(id, guild_id, user_id, reason, issued_by, created_at) VALUES (9,?,?,?,?,?)",
                         (GUILD, 333, "No registrado", 5, "2026-12-01T10:00:00+00:00"))
            hasta = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
            conn.execute("INSERT INTO ausencias(id, guild_id, user_id, texto, dias, created_at, hasta) VALUES (1,?,?,?,?,?,?)",
                         (GUILD, BOB, "Viaje", 5, "2026-12-10T00:00:00+00:00", hasta))
        finally:
            conn.close()
        b = bombs_db.create_bomb(self.db, GUILD, "Bomb A", 42, ALICE, 1)
        bombs_db.add_member(self.db, int(b["id"]), ALICE, 1)

    def tearDown(self):
        self.tmp.cleanup()

    def test_parse_loot(self):
        self.assertEqual(statsweb.parse_loot(LOOT), {"kingnian": [7, 0], "rival": [1, 2], "kingalt": [0, 1]})

    def test_collect(self):
        statsweb.save_loot(self.db, 7, LOOT)
        statsweb.save_loot(self.db, 7, LOOT)          # se reemplaza, no se suma dos veces
        import ctautil as cu
        tank = next(rid for rid, n in cu.PLAYED_ROLES.items() if n == "Tank")
        healer = next(rid for rid, n in cu.PLAYED_ROLES.items() if n == "Healer")
        members = {ALICE: {"name": "Alice", "guild": "Smogg", "role_ids": [tank, healer, 1]},
                   BOB: {"name": "Bob", "guild": "Smogged", "role_ids": []},
                   444: {"name": "Sin registro", "guild": None, "role_ids": []}}
        with mock.patch("mainrole_db.all_mains", return_value={ALICE: healer}):
            p = statsweb.collect(self.db, GUILD, members)
        by = {x["discord_id"]: x for x in p["players"]}
        self.assertEqual(set(by), {str(ALICE), str(BOB)})
        a = by[str(ALICE)]
        self.assertEqual((a["kills"], a["deaths"], a["first5"]), (5, 1, 1))       # main + alter
        self.assertEqual(a["alters"], ["KingAlt"])
        self.assertEqual(a["main_role"], "Healer")
        self.assertEqual(a["roles"], ["Tank"])
        self.assertEqual(a["bombs"], ["Bomb A"])
        self.assertEqual((a["loot_qty"], a["drop_qty"], a["loot_ctas"]), (7, 1, 1))
        self.assertEqual(a["detail"]["weapons"], [["2H_HOLYSTAFF", 1]])
        self.assertNotIn("assists", a)
        self.assertNotIn("damage", a)
        self.assertEqual(len([w for w in p["warnings"] if w["discord_id"] == str(ALICE)]), 3)
        self.assertFalse([w for w in p["warnings"] if w["discord_id"] == "333"])   # no registrado: no va
        self.assertEqual([x["discord_id"] for x in p["ausencias"]], [str(BOB)])
        self.assertEqual(statsweb.payload_hash(p), statsweb.payload_hash(p))

    def test_push_needs_key(self):
        import compoweb
        with self.assertRaises(compoweb.WebError):
            statsweb.push({"players": [], "warnings": [], "ausencias": []}, "")


if __name__ == "__main__":
    unittest.main()
