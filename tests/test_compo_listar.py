import asyncio, os, sqlite3, sys, tempfile, unittest
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import compoweb  # noqa: E402

T1, T2 = "a" * 32, "b" * 32


class CompoListar(unittest.TestCase):
    """bot.py no se puede importar (arranca el bot): se ejecuta solo el código de /compo listar."""
    def setUp(self):
        self.db = os.path.join(tempfile.mkdtemp(), "t.db")
        compoweb.init_schema(self.db)
        c = sqlite3.connect(self.db)
        c.executescript("CREATE TABLE cta_compositions(id INTEGER PRIMARY KEY, guild_id INT, name TEXT, track INT DEFAULT 0, content INT DEFAULT 0, builds_url TEXT);"
                        "CREATE TABLE cta_slots(id INTEGER PRIMARY KEY, composition_id INT, party_no INT);"
                        "INSERT INTO cta_slots(composition_id,party_no) VALUES(1,1),(1,2),(4,1);")
        c.executemany("INSERT INTO cta_compositions(id,guild_id,name,content,builds_url) VALUES(?,?,?,?,?)", [
            (1, 9, "Importada", 0, None), (2, 9, "Con builds", 0, f"https://x.dev/?compo={T2}"), (3, 9, "Sin link", 0, None),
            (4, 9, "Ava", 1, None), (5, 9, "Vieja", 0, None), (6, 8, "Otra guild", 0, None)])
        c.commit(); c.close()
        compoweb.save_link(self.db, 1, compoweb.SMOGG_PREFIX + T1, "u")
        compoweb.save_link(self.db, 5, "8d5f2182-aa41-451a-8565-b021beff69e5", "https://www.albionzvz.com/comps/x")

        def db_fetchall(q, p=()):
            conn = sqlite3.connect(self.db); conn.row_factory = sqlite3.Row
            try:
                return conn.execute(q, p).fetchall()
            finally:
                conn.close()

        src = open(os.path.join(ROOT, "bot.py"), encoding="utf-8").read()
        deco = lambda *a, **k: (lambda f: f)  # noqa: E731
        self.ns = {"db_fetchall": db_fetchall, "compoweb": compoweb, "discord": SimpleNamespace(Interaction=object),
                   "app_commands": SimpleNamespace(command=deco, describe=deco)}
        body = src[src.index('    @app_commands.command(name="listar"'):src.index('    @app_commands.command(name="ver", description="Ver una composición')]
        exec(src[src.index("def cta_smogg_links"):src.index("class CTACompositionGroup")] + "class G:\n" + body, self.ns)

    def run_cmd(self, admin=True, **kw):
        sent = []

        async def send(text, **k):
            sent.append(text)

        async def check(_):
            return admin
        g = self.ns["G"](); g._admin_check = check
        it = SimpleNamespace(guild_id=9, response=SimpleNamespace(send_message=send), followup=SimpleNamespace(send=send))
        asyncio.run(g.listar(it, **kw))
        return sent

    def test_por_defecto_solo_cta_con_link_de_smogg(self):
        lines = self.run_cmd()[0].split("\n")
        self.assertEqual(lines, ["**Composiciones de CTA**",
                                 f"• **Con builds** · 🔗 [Ver en la web]({compoweb.web_url('smogg:' + T2)})",
                                 f"• **Importada** · 🔗 [Ver en la web]({compoweb.web_url('smogg:' + T1)})",
                                 "• **Sin link**", "• **Vieja**"])

    def test_todas_es_el_listado_anterior(self):
        text = self.run_cmd(todas=True)[0]
        self.assertTrue(text.startswith("**Composiciones guardadas**\n• **Ava** · 1 parties · 1 posiciones"))
        self.assertIn("• **Importada** · 2 parties · 2 posiciones", text)
        self.assertNotIn("http", text)

    def test_lista_larga_se_parte_en_varios_mensajes(self):
        c = sqlite3.connect(self.db)
        for i in range(100, 150):
            c.execute("INSERT INTO cta_compositions(id,guild_id,name,builds_url) VALUES(?,9,?,?)", (i, f"Compo {i}", f"https://x.dev/?compo={T1}"))
        c.commit(); c.close()
        sent = self.run_cmd()
        self.assertGreater(len(sent), 1)
        self.assertTrue(all(len(t) <= 2000 for t in sent))
        self.assertEqual("\n".join(sent).count("• "), 54)

    def test_sin_permiso(self):
        self.assertIn("Solo el Council", self.run_cmd(admin=False)[0])


if __name__ == "__main__":
    unittest.main()
