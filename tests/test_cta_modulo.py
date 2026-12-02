"""cta.py: la CTA vive en su propio módulo, que se puede importar y conectar a un bot de prueba."""
import ast
import os
import sqlite3
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

from test_give_deposits import DiscordBase  # noqa: E402,F401  (instala el stub de discord)
import discord  # noqa: E402
import cta  # noqa: E402


class _Tree:
    def __init__(self):
        self.added = []

    def add_command(self, cmd, guild=None):
        self.added.append((cmd.name, guild))


class _Bot:
    def __init__(self):
        self.tree, self.events = _Tree(), {}

    def event(self, coro):
        self.events[coro.__name__] = coro
        return coro


class SetupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "bot.sqlite3")
        self.guild = discord.Object(id=123)
        self.bot = _Bot()
        self.logs = []

        async def send_log(guild, message):
            self.logs.append(message)

        # Las mismas ayudas de SQLite que le pasa bot.py
        def execute(q, p=()):
            with sqlite3.connect(self.db, timeout=30) as c:
                c.execute("PRAGMA foreign_keys = ON")
                c.execute(q, p)
                c.commit()

        def fetchall(q, p=()):
            with sqlite3.connect(self.db, timeout=30) as c:
                c.row_factory = sqlite3.Row
                return c.execute(q, p).fetchall()

        def ensure_column(conn, table, column, ddl):
            cols = {row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
            if cols and column not in cols:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")

        cta.setup(self.bot, db_path=self.db, guild_id=123, guild_obj=self.guild, db_execute_=execute,
                  db_fetchall_=fetchall, db_ensure_column_=ensure_column, send_log_=send_log)

    def tearDown(self):
        self.tmp.cleanup()

    def test_registra_los_comandos_en_el_servidor(self):
        nombres = {name for name, guild in self.bot.tree.added if guild is self.guild}
        self.assertEqual(nombres, {"compo", "cta", "content", "cta-admin"})

    def test_registra_el_aviso_de_roles_perdidos(self):
        self.assertIs(self.bot.events.get("on_member_update"), cta.on_member_update)

    def test_crea_las_tablas_de_la_cta(self):
        with sqlite3.connect(self.db) as c:
            tablas = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertTrue({"cta_compositions", "cta_runs", "cta_signups"} <= tablas, tablas)

    def test_comparte_la_base_y_el_log_con_bot_py(self):
        self.assertEqual(cta.DB_PATH, self.db)
        self.assertIs(cta.GUILD_OBJ, self.guild)
        self.assertEqual(cta.db_fetchall("SELECT 1 AS x")[0]["x"], 1)


class BotPyUsaSoloLoQueImporta(unittest.TestCase):
    def test_bot_py_ya_no_define_la_cta(self):
        src = open(os.path.join(ROOT, "bot.py"), encoding="utf-8").read()
        self.assertIn("cta.setup(bot,", src)
        for marca in ("def cta_close_run(", "class CTAPanelView(", 'name="cta"', "class CTACompositionGroup("):
            self.assertNotIn(marca, src)

    def test_todo_lo_que_importa_existe_en_cta(self):
        tree = ast.parse(open(os.path.join(ROOT, "bot.py"), encoding="utf-8").read())
        nombres = [a.name for n in tree.body if isinstance(n, ast.ImportFrom) and n.module == "cta" for a in n.names]
        self.assertTrue(nombres)
        for nombre in nombres:
            self.assertTrue(hasattr(cta, nombre), nombre)


if __name__ == "__main__":
    unittest.main()
