import ast, contextlib, os, sqlite3, tempfile, unittest
from typing import Optional  # noqa: F401  (lo usa el código de bot.py)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class SlotOption(unittest.TestCase):
    """bot.py no se puede importar (arranca el bot): se ejecutan solo las funciones de la opción elegida en posiciones «A / B»."""
    def setUp(self):
        src = (open(os.path.join(ROOT, "bot.py"), encoding="utf-8").read() + "\n" + open(os.path.join(ROOT, "cta.py"), encoding="utf-8").read())  # la CTA vive en cta.py
        tree = ast.parse(src)
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        ns = {"Optional": Optional, "sqlite3": sqlite3, "contextlib": contextlib, "DB_PATH": self.db,
              "cta_slot_restricted": lambda s: False, "cu": None}
        want = {"db_fetchall", "db_immediate", "cta_signup_choices", "cta_set_signup_option", "cta_party_specs",
                "cta_slot_label", "cta_slot_key", "cta_number_slots", "cta_name_parts", "cta_choice_options"}
        for node in tree.body:
            name = getattr(node, "name", None)
            if name in want:
                exec(compile(ast.Module([node], []), "bot.py", "exec"), ns)
        self.ns = ns
        with sqlite3.connect(self.db) as c:
            c.execute("CREATE TABLE cta_signups (cta_id INTEGER, slot_key TEXT, user_id INTEGER, assigned_by INTEGER, "
                      "signed_at TEXT, chosen_option TEXT, UNIQUE(cta_id, slot_key), UNIQUE(cta_id, user_id))")
            c.execute("INSERT INTO cta_signups(cta_id, slot_key, user_id, signed_at) VALUES (1, ?, 7, 'x')", (self.key(),))

    def tearDown(self):
        os.remove(self.db)

    def slot(self):
        return {"party_no": 1, "role_name": "GALATINAS / Spiked off cd", "id": 1, "position_no": 1}

    def key(self):
        return self.ns["cta_slot_key"](self.slot()) if hasattr(self, "ns") else None

    def test_parts(self):
        self.assertEqual(self.ns["cta_name_parts"]("GALATINAS / Spiked off cd"), ["GALATINAS", "Spiked off cd"])
        self.assertEqual(self.ns["cta_name_parts"]("GALATINAS"), ["GALATINAS"])

    def test_elegir_y_panel(self):
        ns, key = self.ns, self.ns["cta_slot_key"](self.slot())
        with sqlite3.connect(self.db) as c:
            c.execute("UPDATE cta_signups SET slot_key=?", (key,))
        spec = ns["cta_party_specs"]([self.slot()], assigned={key: 7}, choices=ns["cta_signup_choices"](1))
        self.assertIn("GALATINAS / Spiked off cd — <@7>", spec[0]["description"])
        self.assertTrue(ns["cta_set_signup_option"](1, 7, key, "Spiked off cd"))
        self.assertEqual(ns["cta_signup_choices"](1), {key: "Spiked off cd"})
        spec = ns["cta_party_specs"]([self.slot()], assigned={key: 7}, choices=ns["cta_signup_choices"](1))
        self.assertIn("**1.** Spiked off cd — <@7>", spec[0]["description"])
        self.assertFalse(ns["cta_set_signup_option"](1, 8, key, "GALATINAS"))      # otra persona / ya no anotado

    def test_solo_pregunta_con_builds_distintas(self):
        opts = self.ns["cta_choice_options"]
        # build + arma alternativa / texto: no es elección
        self.assertEqual(opts(["Hallowfall", "Placa"], ["Hallowfall"], []), ["Hallowfall"])
        # dos builds de la compo en la misma posición
        self.assertEqual(opts(["GALATINAS", "Spiked off cd"], ["GALATINAS", "Spiked off cd"], []), ["GALATINAS", "Spiked off cd"])
        # build de la compo + opción agregada con 🔀
        self.assertEqual(opts(["GALATINAS", "Spiked off cd"], ["GALATINAS"], ["Spiked off cd"]), ["GALATINAS", "Spiked off cd"])
        # compo sin builds (armada a mano) con opción agregada con 🔀
        self.assertEqual(opts(["GALATINAS", "Spiked off cd"], [], ["Spiked off cd"]), ["GALATINAS", "Spiked off cd"])
        # compo sin builds y nombre «A / B» escrito a mano: no pregunta
        self.assertEqual(opts(["Hallowfall", "Placa"], [], []), [])


if __name__ == "__main__":
    unittest.main()
