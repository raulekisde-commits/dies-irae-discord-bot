import ast, os, sqlite3, tempfile, unittest
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Optional  # noqa: F401  (lo usa el código de bot.py)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class R:
    def __init__(self, i): self.id = i


class M:
    def __init__(self, ids): self.roles = [R(i) for i in ids]


class CoreReplace(unittest.TestCase):
    """bot.py no se puede importar (arranca el bot): se ejecutan solo el chequeo de Core y el reemplazo en la base."""
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        conn = sqlite3.connect(self.db)
        conn.executescript("""
            CREATE TABLE cta_runs (id INTEGER PRIMARY KEY, status TEXT, closes_at TEXT);
            CREATE TABLE cta_signups (cta_id INTEGER, slot_key TEXT, user_id INTEGER, assigned_by INTEGER, signed_at TEXT,
                                      chosen_option TEXT, UNIQUE(cta_id, slot_key), UNIQUE(cta_id, user_id));""")
        conn.execute("INSERT INTO cta_runs VALUES (1,'open',?)", ((datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),))
        conn.commit()
        conn.close()
        db = self.db

        @contextmanager
        def db_immediate():
            c = sqlite3.connect(db, isolation_level=None)
            c.execute("BEGIN IMMEDIATE")
            try:
                yield c
                c.execute("COMMIT")
            finally:
                c.close()

        src = open(os.path.join(ROOT, "bot.py"), encoding="utf-8").read()
        import permisos
        ns = {"Optional": Optional, "permisos": permisos, "db_immediate": db_immediate, "datetime": datetime, "timezone": timezone,
              "_cta_parse_dt": lambda v: datetime.fromisoformat(v), "cta_now_iso": lambda: datetime.now(timezone.utc).isoformat()}
        want = {"CTA_CORE_ROLE_ID", "cta_has_core", "cta_core_takeover"}
        for node in ast.parse(src).body:
            names = {t.id for t in getattr(node, "targets", []) if isinstance(t, ast.Name)} | ({node.name} if hasattr(node, "name") else set())
            if names & want:
                exec(compile(ast.Module([node], []), "bot.py", "exec"), ns)
        self.ns = ns

    def tearDown(self):
        os.remove(self.db)

    def rows(self):
        with sqlite3.connect(self.db) as c:
            return dict(c.execute("SELECT slot_key, user_id FROM cta_signups").fetchall())

    def add(self, key, uid, by=None):
        with sqlite3.connect(self.db) as c:
            c.execute("INSERT INTO cta_signups(cta_id,slot_key,user_id,assigned_by,signed_at) VALUES (1,?,?,?, 'x')", (key, uid, by))

    def test_core(self):
        core = self.ns["CTA_CORE_ROLE_ID"]
        self.assertEqual(core, 1465833385804038427)
        self.assertTrue(self.ns["cta_has_core"](M([core])))
        self.assertFalse(self.ns["cta_has_core"](M([5])))
        self.assertFalse(self.ns["cta_has_core"](None))

    def test_reemplazo(self):
        t = self.ns["cta_core_takeover"]
        self.add("1:1", 10)
        self.assertEqual(t(1, 99, 10, "1:1"), ("replaced", None))
        self.assertEqual(self.rows(), {"1:1": 99})
        self.add("1:2", 11)                                         # el Core ya anotado se mueve
        self.assertEqual(t(1, 99, 11, "1:2"), ("replaced", "1:1"))
        self.assertEqual(self.rows(), {"1:2": 99})
        self.assertEqual(t(1, 99, 11, "1:2"), ("same", None))
        self.add("1:3", 12)
        self.assertEqual(t(1, 99, 13, "1:3"), ("other", 12))        # el puesto cambió de dueño mientras decidía

    def test_plaza_asignada(self):
        self.add("1:1", 10)
        self.add("1:5", 99, by=1)
        self.assertEqual(self.ns["cta_core_takeover"](1, 99, 10, "1:1"), ("locked", "1:5"))
        self.assertEqual(self.rows(), {"1:1": 10, "1:5": 99})


if __name__ == "__main__":
    unittest.main()
