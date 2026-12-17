import asyncio, os, sys, tempfile, unittest
from datetime import timedelta
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import discord_stub  # noqa: E402
discord_stub.install()
import bounders_db as bdb  # noqa: E402
import bounders as bnd  # noqa: E402

G = 1509699859635245097
POS = [{"no": 1, "name": "Tank", "emoji": "", "options": []},
       {"no": 2, "name": "Healer", "emoji": "", "options": ["Hallowfall", "Blight"]},
       {"no": 3, "name": "DPS", "emoji": "", "options": []}]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "t.sqlite3")
        bdb.init_schema(self.db)
        self.t0 = bdb.now_dt() - timedelta(hours=5)

    def tearDown(self):
        self.tmp.cleanup()

    def run_(self, basi=None):
        rid = bdb.create_run(self.db, G, 10, 1, "WB", POS, basi, now=self.t0)
        self.assertIsNotNone(rid)
        return rid


class ReglasTests(unittest.TestCase):
    def test_signup_block(self):
        self.assertIsNotNone(bnd.signup_block(set()))
        self.assertIsNone(bnd.signup_block({bnd.ROLE_MIEMBRO}))
        self.assertIsNone(bnd.signup_block({bnd.ROLE_APPROVED}))
        self.assertIsNotNone(bnd.signup_block({bnd.ROLE_MIEMBRO, bnd.ROLE_SMOGG}))       # Smogg necesita Approved
        self.assertIsNone(bnd.signup_block({bnd.ROLE_APPROVED, bnd.ROLE_SMOGGED}))
        self.assertIsNotNone(bnd.signup_block({bnd.ROLE_MIEMBRO, bnd.ROLE_MONASTERY}))   # Monastery necesita Approved
        self.assertIsNone(bnd.signup_block({bnd.ROLE_APPROVED, bnd.ROLE_MONASTERY}))

    def test_criterio_approved(self):
        import actividad_db as adb
        now = bdb.now_dt()
        mk = lambda uid, days, kb: adb.Ficha(uid, char_name=f"P{uid}", guild="Smogg", ingreso=now - timedelta(days=days),
                                              cta_kb=kb, dias=28, cta_hechas=60)
        # 4 semanas: mínimo 28 CTA, el bot pide 50% más = 42
        rows = bnd.sort_approved([bnd.approved_row(f, now) for f in (mk(1, 30, 42), mk(2, 10, 50), mk(3, 60, 5), mk(4, 40, 30))])
        self.assertEqual([(r["user_id"], r["ok"]) for r in rows], [(3, False), (4, False), (2, False), (1, True)])
        self.assertEqual(rows[-1]["pedidas"], 42)
        pocas = adb.Ficha(5, guild="Smogg", ingreso=now - timedelta(days=30), cta_kb=20, dias=28, cta_hechas=20)
        self.assertTrue(bnd.approved_row(pocas, now)["ok"])                              # no se pide más de las CTA que hubo

    def test_can_bump(self):
        self.assertTrue(bnd.can_bump({bnd.ROLE_GM}, False, {bnd.ROLE_OFFICER}, 3))
        self.assertTrue(bnd.can_bump(set(), True, set(), 2))
        self.assertFalse(bnd.can_bump(set(), True, set(), 3))                            # ya hay 3 scouts
        self.assertFalse(bnd.can_bump(set(), True, {bnd.ROLE_OFFICER}, 0))
        self.assertFalse(bnd.can_bump(set(), True, {bnd.ROLE_GM}, 0))
        self.assertFalse(bnd.can_bump(set(), False, set(), 0))
        self.assertFalse(bnd.can_bump(set(), True, set(), 0, occupant_has_scout=True))     # con scout no lo pisa otro con scout...
        self.assertTrue(bnd.can_bump({bnd.ROLE_GM}, False, set(), 3, occupant_has_scout=True))  # ...salvo smogg-gm
        self.assertFalse(bnd.can_bump(set(), True, set(), 0, already_bumped=True))          # con scout se pisa una sola vez
        S = {bnd.ROLE_SMOGG}
        self.assertTrue(bnd.can_bump(S, False, set(), 3, slot_key="p:2"))                    # Smogg pisa sin scout propio...
        self.assertFalse(bnd.can_bump(S, False, set(), 0, slot_key="p:1"))                   # ...salvo la posición 1
        self.assertFalse(bnd.can_bump(S, False, set(), 0, occupant_has_scout=True, slot_key="p:2"))  # ...o si tiene scout
        self.assertFalse(bnd.can_bump(S, False, {bnd.ROLE_OFFICER}, 0, slot_key="p:2"))
        self.assertIn("posición 1", bnd.bump_block(False, set(), 0, False, actor_smogg=True, slot_key="p:1"))
        self.assertTrue(bnd.can_bump({bnd.ROLE_GM}, False, set(), 0, already_bumped=True))

    def test_parse_thread_cmd(self):
        p = bnd.parse_thread_cmd
        self.assertEqual(p("5"), ("join", "p:5"))
        self.assertEqual(p("#12"), ("join", "p:12"))
        self.assertEqual(p("Scout"), ("join", "scout"))
        self.assertEqual(p("bg"), ("join", "bg"))
        self.assertEqual(p("-3"), ("leave", "p:3"))
        self.assertEqual(p("-"), ("leave", None))
        self.assertEqual(p("-scout"), ("leave", "scout"))
        self.assertIsNone(p("hola"))

    def test_parse_cambio(self):
        self.assertEqual(bnd.parse_cambio("!cambio"), (True, None))
        self.assertEqual(bnd.parse_cambio("!CAMBIO 4"), (True, 4))
        self.assertIsNone(bnd.parse_cambio("!cambios"))
        self.assertIsNone(bnd.parse_cambio("hola"))

    def test_chunk_mentions(self):
        parts = bnd.chunk_mentions(list(range(200)))
        self.assertEqual([len(p) for p in parts], [80, 80, 40])


class WBTests(Base):
    def test_un_solo_wb_activo(self):
        rid = self.run_()
        self.assertIsNone(bdb.create_run(self.db, G, 10, 1, "WB", POS, None))
        bdb.cancel_run(self.db, rid)
        self.assertIsNotNone(bdb.create_run(self.db, G, 10, 1, "WB", POS, None))

    def test_smogg_primeros_minutos(self):
        rid = bdb.create_run(self.db, G, 10, 1, "WB", POS, None)
        run = bdb.get_run(self.db, rid)
        self.assertTrue(bnd.smogg_only_now(run, []))
        bdb.take_slot(self.db, rid, 100, "p:1", is_smogg=True)
        bdb.take_slot(self.db, rid, 101, "p:2", is_smogg=True)
        self.assertFalse(bnd.smogg_only_now(run, bdb.active_signups(self.db, rid)))      # ya se anotaron 2 de Smogg
        self.assertFalse(bnd.smogg_only_now(run, [], now=bdb.parse(run.created_at) + timedelta(seconds=121)))
        self.assertTrue(bnd.smogg_only_now(run, [], now=bdb.parse(run.created_at) + timedelta(seconds=110)))

    def test_sacar_prioridad_smogg(self):
        rid = bdb.create_run(self.db, G, 10, 1, "WB", POS, None)
        self.assertTrue(bnd.smogg_only_now(bdb.get_run(self.db, rid), []))
        self.assertTrue(bdb.open_smogg(self.db, rid))
        self.assertFalse(bdb.open_smogg(self.db, rid))                                   # ya estaba abierto
        self.assertFalse(bnd.smogg_only_now(bdb.get_run(self.db, rid), []))

    def test_slots_scout_bg_y_pisar(self):
        rid = self.run_()
        bdb.take_slot(self.db, rid, 100, "p:1")
        with self.assertRaises(bdb.SlotError):
            bdb.take_slot(self.db, rid, 101, "p:1")
        key, rep = bdb.take_slot(self.db, rid, 101, "p:1", replace_user=100)
        self.assertEqual((key, rep), ("p:1", 100))
        for u in (200, 201, 202):
            self.assertTrue(bdb.take_slot(self.db, rid, u, "scout")[0].startswith("scout:"))
        with self.assertRaises(bdb.SlotError):
            bdb.take_slot(self.db, rid, 203, "scout")
        self.assertEqual(bdb.take_slot(self.db, rid, 300, "bg")[0], "bg:1")
        self.assertEqual(bdb.take_slot(self.db, rid, 301, "bg")[0], "bg:2")
        bdb.take_slot(self.db, rid, 300, "p:2")                                           # cambia de slot antes de empezar
        keys = {s.user_id: s.slot_key for s in bdb.active_signups(self.db, rid)}
        self.assertEqual(keys[300], "p:2")
        self.assertEqual(bdb.leave(self.db, rid, 300), "p:2")

    def test_scout_pisa_una_vez_y_maximo_3(self):
        rid = self.run_()
        bdb.take_slot(self.db, rid, 100, "p:1")
        bdb.take_slot(self.db, rid, 101, "p:2")
        bdb.take_slot(self.db, rid, 200, "p:1", has_scout=True, replace_user=100)
        self.assertTrue(bdb.has_bumped(self.db, rid, 200))
        bdb.take_slot(self.db, rid, 102, "p:3", replace_user=None, assigned_by=1)
        self.assertFalse(bdb.has_bumped(self.db, rid, 102))
        for u in (201, 202):
            bdb.take_slot(self.db, rid, u, "bg", has_scout=True)
        with self.assertRaises(bdb.SlotError):                                            # el 4.º con scout no entra como scout
            bdb.take_slot(self.db, rid, 203, "bg", has_scout=True)
        bdb.take_slot(self.db, rid, 203, "bg")
        with self.assertRaises(bdb.SlotError):
            bdb.set_has_scout(self.db, rid, 203, True)
        self.assertTrue(bnd.scouts_full(bdb.active_signups(self.db, rid), 203))
        self.assertFalse(bnd.scouts_full(bdb.active_signups(self.db, rid), 200))

    def test_cambiar_scout(self):
        rid = self.run_()
        bdb.take_slot(self.db, rid, 100, "p:1")
        self.assertEqual(bdb.set_has_scout(self.db, rid, 100, True), "p:1")
        self.assertTrue(bdb.active_signups(self.db, rid)[0].has_scout)
        self.assertIsNone(bdb.set_has_scout(self.db, rid, 999, True))
        bdb.take_slot(self.db, rid, 200, "scout", has_scout=True)
        with self.assertRaises(bdb.SlotError):                                            # en un lugar de Scout no se saca el scout
            bdb.set_has_scout(self.db, rid, 200, False)

    def test_cambio_y_tiempo(self):
        rid = self.run_(basi=2)
        bdb.take_slot(self.db, rid, 100, "p:1", is_smogg=True)
        bdb.take_slot(self.db, rid, 101, "p:2", chosen_option="basilisk", is_smogg=True)
        bdb.take_slot(self.db, rid, 102, "p:3", is_smogg=False)
        self.assertTrue(bdb.start_run(self.db, rid, now=self.t0))
        with self.assertRaises(bdb.SlotError):                                             # inscripción cerrada
            bdb.take_slot(self.db, rid, 103, "bg")
        prev = bdb.open_vacancy(self.db, rid, "p:1", 100, now=self.t0 + timedelta(hours=1))
        self.assertEqual(prev, 100)
        bdb.take_slot(self.db, rid, 104, "p:1", is_smogg=True, now=self.t0 + timedelta(hours=1, minutes=30))
        self.assertEqual(bdb.vacancies(self.db, rid), [])
        self.assertTrue(bdb.end_run(self.db, rid, now=self.t0 + timedelta(hours=3)))
        s100, s101, s104 = (bdb.user_stats(self.db, u) for u in (100, 101, 104))
        self.assertEqual((s100.seconds, s100.parties), (3600, 1))
        self.assertEqual((s104.seconds, s104.parties), (5400, 1))
        self.assertEqual((s101.seconds, s101.basi_seconds, s101.basi_count), (10800, 10800, 1))
        self.assertEqual(bdb.user_stats(self.db, 102).seconds, 0)                          # no es de Smogg: no suma
        self.assertEqual([w.user_id for w in bdb.top_wb(self.db)], [101, 104, 100])
        self.assertEqual([w.user_id for w in bdb.top_basilisk(self.db)], [101])

    def test_ver_mi_build_datos(self):
        import sqlite3
        c = sqlite3.connect(self.db)
        c.executescript("""CREATE TABLE cta_compositions(id INTEGER PRIMARY KEY, guild_id INT, name TEXT);
            CREATE TABLE cta_slots(id INTEGER PRIMARY KEY, composition_id INT, party_no INT, position_no INT, role_name TEXT, emoji TEXT);
            CREATE TABLE cta_slot_options(slot_id INT, name TEXT);
            INSERT INTO cta_slots VALUES (1, 7, 1, 2, 'Healer', ''), (2, 7, 1, 1, 'Tank', ''), (3, 7, 2, 1, 'DPS', ''),
                                         (4, 7, 2, 2, 'Libre', ''), (5, 7, 2, 3, 'libre', '');
            INSERT INTO cta_slot_options VALUES (1, 'Hallowfall'), (1, 'Blight');""")
        c.commit(); c.close()
        pos = bdb.comp_positions(self.db, 7)
        self.assertEqual([(p["no"], p["name"], p["party"], p["pos"]) for p in pos], [(1, "Tank", 1, 1), (2, "Healer", 1, 2), (3, "DPS", 2, 1)])
        self.assertEqual(pos[1]["options"], ["Hallowfall", "Blight"])
        rid = bdb.create_run(self.db, G, 10, 1, "WB", pos, None, comp_id=7)
        self.assertEqual(bdb.get_run(self.db, rid).comp_id, 7)
        bdb.take_slot(self.db, rid, 100, "p:2")
        self.assertEqual(bdb.last_signup(self.db, rid, 100).slot_key, "p:2")
        self.assertIsNone(bdb.last_signup(self.db, rid, 101))

    def test_cancelado_no_suma(self):
        rid = self.run_()
        bdb.take_slot(self.db, rid, 100, "p:1", is_smogg=True)
        bdb.start_run(self.db, rid, now=self.t0)
        bdb.cancel_run(self.db, rid, now=self.t0 + timedelta(hours=1))
        self.assertEqual(bdb.user_stats(self.db, 100).seconds, 0)


class RegistroTests(Base):
    def test_link_y_cambio_de_guild(self):
        bdb.upsert_guild(self.db, "Otra", "abc", 1, 2, 9)
        self.assertIsNone(bdb.save_link(self.db, 5, "id5", "Pepe", "Otra"))
        self.assertEqual(bdb.char_owner(self.db, "pepe"), 5)
        self.assertEqual(bdb.save_link(self.db, 5, "id5", "Pepe", "Smogg"), "Otra")
        self.assertTrue(bdb.revoke_link(self.db, 5))
        self.assertIsNone(bdb.char_owner(self.db, "Pepe"))

    def test_gracia_manual(self):
        bdb.save_link(self.db, 6, None, "Juan", "Otra", method="manual", grace_hours=24)
        self.assertTrue(bdb.in_grace(bdb.get_link(self.db, 6)))
        self.assertFalse(bdb.in_grace(bdb.get_link(self.db, 6), now=bdb.now_dt() + timedelta(hours=25)))

    def test_cola_y_limite(self):
        a = bdb.create_request(self.db, 1, "A", "Otra")
        b = bdb.create_request(self.db, 2, "B", "Otra")
        self.assertEqual(bdb.queue_position(self.db, b), 2)
        self.assertEqual(bdb.next_due(self.db).id, a)
        self.assertGreater(bdb.seconds_until_next_attempt(self.db, 1), 3500)
        self.assertEqual(bdb.seconds_until_next_attempt(self.db, 1, now=bdb.now_dt() + timedelta(hours=1, seconds=5)), 0)
        bdb.update_request(self.db, a, status="retry", next_try_at=bdb.iso(bdb.now_dt() + timedelta(hours=1)))
        self.assertEqual(bdb.next_due(self.db).id, b)
        bdb.update_request(self.db, b, status="review")
        self.assertEqual(bdb.unpinged_reviews(self.db), [b])
        self.assertIsNotNone(bdb.close_review(self.db, b, "approved", 9))
        self.assertIsNone(bdb.close_review(self.db, b, "rejected", 9))                     # ya resuelta

    def test_invitados(self):
        self.assertIsNone(bdb.set_guest(self.db, 7, "normal", 1))
        self.assertEqual(bdb.set_guest(self.db, 7, "premium", 1), "normal")
        self.assertEqual(bdb.get_guest(self.db, 7), "premium")
        self.assertEqual(len(bdb.list_guests(self.db)), 1)
        self.assertEqual(bdb.remove_guest(self.db, 7), "premium")


class FakeBot:
    def get_cog(self, name):
        return None

    def get_guild(self, gid):
        return None


class ProcesoApiTests(Base):
    """El botón Registrarme con una guild que no es Smogg/Smogged: API → reintentos 1 h / 3 h → reclutadores."""

    def setUp(self):
        super().setUp()
        bdb.upsert_guild(self.db, "Otra", "gid", 1, 2, 9)
        self.cog = bnd.BoundersCog(FakeBot(), self.db, G, 1, 2)
        self.sent, self.granted, self.reviews = [], [], []

        async def notify(req_id, uid, text):
            self.sent.append(text)

        async def grant(req, g, cid, name, **kw):
            self.granted.append(name)

        async def review(req):
            self.reviews.append(req.id)

        async def dm(uid, text):
            pass
        self.cog.notify, self.cog.grant, self.cog.send_review, self.cog._dm = notify, grant, review, dm

    def api(self, guild):
        async def fetch(url, params=None):
            return {"players": [{"Id": "x", "Name": "Pepe", "GuildName": guild}]}
        self.cog.fetch_json = fetch

    def process(self, rid):
        asyncio.run(self.cog.process_request(bdb.get_request(self.db, rid)))

    def test_coincide(self):
        self.api("Otra")
        self.process(bdb.create_request(self.db, 1, "Pepe", "Otra"))
        self.assertEqual(self.granted, ["Pepe"])

    def test_no_coincide_reintenta_y_escala(self):
        self.api("Lejana")
        rid = bdb.create_request(self.db, 1, "Pepe", "Otra")
        self.process(rid)
        self.assertEqual(bdb.get_request(self.db, rid).status, "retry")
        self.process(rid)
        self.assertEqual(bdb.get_request(self.db, rid).status, "retry")
        self.process(rid)
        r = bdb.get_request(self.db, rid)
        self.assertEqual((r.status, r.api_guild), ("review", "Lejana"))
        self.assertEqual(self.reviews, [rid])

    def test_api_caida_no_escala(self):
        async def fetch(url, params=None):
            raise RuntimeError("HTTP 503")
        self.cog.fetch_json = fetch
        rid = bdb.create_request(self.db, 1, "Pepe", "Otra")
        for _ in range(5):
            self.process(rid)
        r = bdb.get_request(self.db, rid)
        self.assertEqual((r.status, r.tries), ("retry", 0))

    def test_nick_inexistente_no_cuenta_para_el_limite(self):
        async def fetch(url, params=None):
            return {"players": []}
        self.cog.fetch_json = fetch
        rid = bdb.create_request(self.db, 1, "Pepe", "Otra")
        self.process(rid)
        self.assertIsNone(bdb.get_request(self.db, rid))
        self.assertEqual(bdb.seconds_until_next_attempt(self.db, 1), 0)


class LootPartyTests(Base):
    def test_party_embed_y_pantalla_pendiente(self):
        rid = self.run_()
        bdb.take_slot(self.db, rid, 11, "p:1", is_smogg=True, assigned_by=1)
        bdb.take_slot(self.db, rid, 12, "p:2", is_smogg=False, assigned_by=1)
        bdb.start_run(self.db, rid)
        bdb.end_run(self.db, rid)
        cog = bnd.BoundersCog(FakeBot(), self.db, G, 1, 2)
        run = bdb.get_run(self.db, rid)
        e = cog.party_embed(run, bdb.final_signups(self.db, rid))
        self.assertIn("<@11>", e.description)
        self.assertIn("<@12>", e.description)
        self.assertIn("Compo", e.description)
        bdb.set_setting(self.db, "wb_loot_channel", "555")
        self.assertEqual(bdb.get_setting(self.db, "wb_loot_channel"), "555")


class TarjetaTests(unittest.TestCase):
    def test_tarjeta_con_world_boss(self):
        import statscard
        import test_statscard as ts
        png = statscard.render(dict(ts.DATA, wb=["12h 30m", 5, "3h 00m", 2]))
        self.assertTrue(png.startswith(b"\x89PNG"))


if __name__ == "__main__":
    unittest.main()


class ApproveTests(Base):
    def test_exclusive_drop(self):
        self.assertEqual(bnd.exclusive_drop({5, bnd.ROLE_MIEMBRO}), {bnd.ROLE_MONASTERY})
        self.assertEqual(bnd.exclusive_drop({5, bnd.ROLE_MONASTERY}), {bnd.ROLE_MIEMBRO})
        self.assertEqual(bnd.exclusive_drop({5, 6}), set())

    def test_approvers(self):
        self.assertTrue(bdb.add_approver(self.db, 1, "Smogg", 9))
        self.assertFalse(bdb.add_approver(self.db, 1, "smogg", 9))                     # mismo, sin importar mayúsculas
        bdb.add_approver(self.db, 1, "Otra", 9)
        self.assertEqual(bdb.approver_guilds(self.db, 1), ["Otra", "Smogg"])
        self.assertEqual(bdb.approver_guilds(self.db, 2), [])
