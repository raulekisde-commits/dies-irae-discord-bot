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

    def test_topo_en_el_detalle(self):
        import ctavoice
        ctavoice.init_schema(self.db)
        conn = connect(self.db)
        try:
            conn.execute("ALTER TABLE cta_runs ADD COLUMN final_state TEXT")
            for cid in (1, 2):
                conn.execute("INSERT INTO cta_runs(id, guild_id, status, closes_at, final_state) VALUES (?,?,'closed','2026-12-01T20:00:00+00:00','finished')", (cid, GUILD))
                for uid in (ALICE, BOB):
                    conn.execute("INSERT INTO cta_voice_sessions(cta_id, user_id, joined_at, left_at) VALUES (?,?,?,?)",
                                 (cid, uid, "2026-12-01T20:00:00+00:00", "2026-12-01T20:30:00+00:00"))
            conn.execute("INSERT INTO cta_positions(cta_id, user_id, slot_key) VALUES (1,?,'P1-1')", (BOB,))
        finally:
            conn.close()
        p = statsweb.collect(self.db, GUILD, {u: {"name": str(u), "guild": "Smogg", "role_ids": []} for u in (ALICE, BOB)})
        topo = {x["discord_id"]: x["detail"]["topo"] for x in p["players"]}
        self.assertEqual(topo[str(BOB)], [1, 2, "2026-12-01T20:30:00+00:00"])
        self.assertEqual(topo[str(ALICE)], [0, 2, None])                           # integrante de una bomb: nunca es topo

    def test_winrate_parties_bombs(self):
        import ctautil as cu
        cu.init_positions(self.db)
        conn = connect(self.db)
        try:
            conn.execute("UPDATE kb_battles SET ally_kills=10, ally_deaths=4 WHERE battle_id='b1'")      # suelta, ganada
            for bid, cta, k, d in (("c1", 1, 5, 9), ("c2", 2, 8, 2), ("c3", 3, 6, 1)):
                conn.execute("INSERT INTO kb_battles(battle_id, cta_id, loaded_by, loaded_at, ally_kills, ally_deaths) VALUES (?,?,1,'x',?,?)",
                             (bid, cta, k, d))
            conn.execute("INSERT INTO kb_battles(battle_id, cta_id, loaded_by, loaded_at) VALUES ('old', 1, 1, 'x')")  # sin resultado
            for bid, nm, k, d, a, f in (("c1", "kingnian", 1, 1, 2, 1), ("c2", "kingnian", 4, 0, 3, 0), ("old", "kingnian", 9, 9, 9, 1),
                                        ("c3", "zabonin", 2, 1, 1, 0)):
                conn.execute("INSERT INTO kb_players(battle_id, name_norm, name, kills, deaths, assists, first5) VALUES (?,?,?,?,?,?,?)",
                             (bid, nm, nm, k, d, a, f))
            healer = next(rid for rid, n in cu.PLAYED_ROLES.items() if n == "Healer")
            conn.executescript("CREATE TABLE IF NOT EXISTS cta_runs (id INTEGER PRIMARY KEY, guild_id INTEGER, status TEXT, closes_at TEXT, kind TEXT DEFAULT 'cta');")
            conn.execute("INSERT INTO cta_runs(id, guild_id, status) VALUES (1, ?, 'closed')", (GUILD,))
            conn.execute("INSERT INTO cta_positions(cta_id, user_id, slot_key, role_id) VALUES (1, ?, '1:3', ?)", (ALICE, healer))
            conn.execute("INSERT INTO cta_positions(cta_id, user_id, slot_key) VALUES (3, ?, '5:1')", (BOB,))
            conn.execute("INSERT INTO cta_positions(cta_id, user_id, slot_key) VALUES (2, ?, 'bomb')", (ALICE,))
            conn.execute("INSERT INTO cta_bombs(cta_id, user_id, added_at) VALUES (2, ?, 'x')", (ALICE,))   # una sola bomb: cuenta esa
        finally:
            conn.close()
        members = {ALICE: {"name": "Alice", "guild": "Smogg", "role_ids": []}, BOB: {"name": "Bob", "guild": "Smogg", "role_ids": []}}
        p = statsweb.collect(self.db, GUILD, members)
        by = {x["discord_id"]: x for x in p["players"]}
        a, b = by[str(ALICE)], by[str(BOB)]
        self.assertEqual((a["wins"], a["fights"]), (2, 3))            # b1 ganada, c1 perdida, c2 ganada; 'old' no cuenta
        self.assertEqual(a["detail"]["parties"], [[1, 1, 100, 0, 1]])
        self.assertEqual(a["detail"]["roles_played"], [["Healer", 1, 100, 0, 1]])   # CTA 1: c1 perdida
        self.assertEqual(b["detail"]["parties"], [])                   # party 5: fuera del conteo
        wr = statsweb.player_winrate(self.db, ALICE, ["kingnian"])
        self.assertEqual((wr["wins"], wr["fights"], wr["parties"], wr["roles"], wr["bomb"]), (2, 3, [[1, 1, 100, 0, 1]], [["Healer", 0, 1]], [1, 1]))
        self.assertIn("67%", statsweb.winrate_text(wr))
        self.assertIsNone(statsweb.winrate_text({"wins": 0, "fights": 0}))
        bomb = p["bombs"][0]
        self.assertEqual((bomb["name"], bomb["signups"], bomb["fights"], bomb["wins"]), ("Bomb A", 1, 1, 1))
        self.assertEqual((bomb["kills"], bomb["deaths"], bomb["assists"], bomb["first5"], bomb["kda"]), (4, 0, 3, 0, 4.0))
        self.assertEqual(bomb["top_kills"], [["Alice", 4]])
        self.assertEqual(bomb["top_deaths"], [])
        self.assertEqual((bomb["caller"], bomb["member_names"], bomb["ctas"]), ("Alice", ["Alice"], 1))
        self.assertEqual((bomb["kills_fight"], bomb["deaths_fight"]), (4.0, 0.0))
        self.assertNotIn("top_assists", bomb)                          # sin asistencias: la API las trae mal
        self.assertEqual(bomb["top_kda"], [])                          # 1 pelea: menos de MIN_FIGHTS_KDA
        self.assertEqual(bomb["players"], [["Alice", 1, 1, 1, 4, 0, 3, 0]])
        # el bot (/bomb stats y /top bomb) calcula lo mismo que la web
        self.assertEqual(statsweb.bomb_stats(self.db, GUILD, {ALICE: "Alice", BOB: "Bob"}), p["bombs"])
        import bombs
        emb = bombs.stats_embed(bomb)
        self.assertIn("Bomb A", emb.title)
        text = emb.description + " ".join(f[1] for f in emb.fields)
        self.assertIn("100%", text); self.assertIn("4.00", text); self.assertIn("Alice", text)
        lines = bombs.top_lines([{"name": "Vacía", "members": 2}, bomb, {**bomb, "name": "Mejor", "kda": 9.5}])
        self.assertTrue(lines[0].startswith("`1.` **Mejor**") and "KDA **9.50**" in lines[0])
        self.assertIn("**Bomb A**", lines[1]); self.assertIn("sin peleas", lines[2])

    def test_ally_totals(self):
        me = lambda n, a="AL1", g="Smogg": {"Name": n, "GuildName": g, "AllianceId": a}
        foe = lambda n: {"Name": n, "GuildName": "Enemy", "AllianceId": "AL9"}
        evs = [{"Killer": me("a"), "Victim": foe("x")}, {"Killer": me("b", g="Friend"), "Victim": foe("y")},
               {"Killer": foe("x"), "Victim": me("a")}]
        p = kb.parse_events(evs, ("Smogg", "Smogged"))
        self.assertEqual((p["ally_kills"], p["ally_deaths"]), (2, 1))   # la guild aliada (misma alianza) también cuenta
        self.assertTrue(kb.won(2, 1))
        self.assertFalse(kb.won(1, 1))
        self.assertIsNone(kb.won(None, 1))
        noal = [{"Killer": me("a", a=""), "Victim": foe("x")}, {"Killer": foe("x"), "Victim": me("a", a="")}]
        self.assertEqual(kb.ally_totals(noal, {"smogg"}), (1, 1))

    def test_push_needs_key(self):
        import compoweb
        with self.assertRaises(compoweb.WebError):
            statsweb.push({"players": [], "warnings": [], "ausencias": []}, "")


if __name__ == "__main__":
    unittest.main()
