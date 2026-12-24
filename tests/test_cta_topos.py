"""Topos (en voz sin anotarse): se cuentan aparte de los warnings, sin la gente de bomb, y los warnings viejos se borran."""
import os, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import discord_stub  # noqa: E402  (ctavoice importa discord)
discord_stub.install()
import bombs_db  # noqa: E402
import cta_autowarn as aw  # noqa: E402
import cta_topos as ct  # noqa: E402
import ctavoice as cv  # noqa: E402
import warnings_sys  # noqa: E402
from dbutil import connect  # noqa: E402

G = 9
TOPO, ANOTADO, BOMB_ANOTADO, DE_BOMB, CALLER, ROL_BOMB = 1, 2, 3, 4, 5, 6


class ToposTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "b.sqlite3")
        cv.init_schema(self.db)
        bombs_db.init_schema(self.db)
        b = bombs_db.create_bomb(self.db, G, "Bomb A", 42, CALLER, 1)
        bombs_db.add_member(self.db, int(b["id"]), DE_BOMB, 1)
        self.sql("CREATE TABLE cta_runs (id INTEGER PRIMARY KEY, guild_id INTEGER, final_state TEXT, kind TEXT DEFAULT 'cta')")
        self.sql("CREATE TABLE cta_positions (cta_id INTEGER, user_id INTEGER, slot_key TEXT)")

    def tearDown(self):
        self.tmp.cleanup()

    def sql(self, q, *a):
        conn = connect(self.db)
        try:
            return [tuple(r) for r in conn.execute(q, a).fetchall()]
        finally:
            conn.close()

    def cta(self, cid, voice, signed=(), state="finished", kind="cta", guild=G):
        """voice: {user: minutos}. signed: {user: slot_key}."""
        self.sql("INSERT INTO cta_runs VALUES (?,?,?,?)", cid, guild, state, kind)
        for u, mins in voice.items():
            self.sql("INSERT INTO cta_voice_sessions(cta_id, user_id, joined_at, left_at) VALUES (?,?,?,?)", cid, u,
                     f"2026-12-{cid:02d}T20:00:00+00:00", f"2026-12-{cid:02d}T20:{mins:02d}:00+00:00")
        for u, slot in dict(signed).items():
            self.sql("INSERT INTO cta_positions VALUES (?,?,?)", cid, u, slot)

    def test_porcentaje(self):
        self.cta(1, {TOPO: 30, ANOTADO: 30}, {ANOTADO: "P1-1"})
        self.cta(2, {TOPO: 30, ANOTADO: 30}, {ANOTADO: "P1-1", TOPO: "P1-2"})
        self.cta(3, {TOPO: 1, ANOTADO: 30}, {ANOTADO: "P1-1"})                 # menos de 2 minutos: no cuenta
        self.cta(4, {TOPO: 30}, state="cancelled")
        self.cta(5, {TOPO: 30}, state=None)
        self.cta(6, {TOPO: 30}, kind="content")
        self.cta(7, {TOPO: 30}, guild=1)
        self.assertEqual(ct.rates(self.db, G), {TOPO: [1, 2, "2026-12-01T20:30:00+00:00"], ANOTADO: [0, 3, None]})

    def test_bomb_nunca_es_topo(self):
        bombs = ct.bomb_people(self.db, G, [ROL_BOMB])
        self.assertEqual(bombs, {DE_BOMB, CALLER, ROL_BOMB})
        self.cta(1, {u: 30 for u in (TOPO, BOMB_ANOTADO, DE_BOMB, CALLER, ROL_BOMB)}, {BOMB_ANOTADO: "bomb"})
        rows = ct.rates(self.db, G, bombs)
        self.assertEqual({u for u, r in rows.items() if r[0]}, {TOPO})

    def test_sin_tabla_de_voz(self):
        self.sql("DROP TABLE cta_voice_sessions")
        self.assertEqual(ct.rates(self.db, G), {})

    def test_los_warnings_de_voz_viejos_se_borran_y_el_resto_queda(self):
        aw.init_schema(self.db)
        for i, reason in enumerate(["voz", "killboard", "a mano"], 1):
            self.sql("INSERT INTO warnings(id, guild_id, user_id, reason, issued_by, created_at) VALUES (?,?,?,?,?,?)", i, G, TOPO, reason, 1, "x")
        self.sql("INSERT INTO cta_auto_warnings VALUES (1,?,'voice_extra',1), (1,?,'kb_missing',2)", TOPO, TOPO)
        aw.init_schema(self.db)
        self.assertEqual([w["reason"] for w in warnings_sys.list_warnings(self.db, G, TOPO)], ["a mano", "killboard"])
        self.assertEqual(aw.current(self.db, 1), {"kb_missing": [TOPO]})


class BombSinVozTests(unittest.TestCase):
    def test_anotado_de_bomb_sin_voz_no_recibe_warning(self):
        out = aw.compute([{"user_id": BOMB_ANOTADO, "slot_key": "bomb"}], False, {BOMB_ANOTADO: {"x"}}, [])
        self.assertFalse(any(out.values()))


if __name__ == "__main__":
    unittest.main()
