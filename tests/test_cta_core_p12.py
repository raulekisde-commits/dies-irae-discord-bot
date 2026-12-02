import ast, os, re, unittest
from typing import Optional  # noqa: F401  (lo usa el código de bot.py)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class R:
    def __init__(self, i): self.id = i


class M:
    def __init__(self, ids): self.roles = [R(i) for i in ids]


class CoreP12(unittest.TestCase):
    """bot.py no se puede importar (arranca el bot): se ejecutan solo la regla de la Party 1 y 2 para Core y el regex de !liberar1y2."""
    def setUp(self):
        src = (open(os.path.join(ROOT, "bot.py"), encoding="utf-8").read() + "\n" + open(os.path.join(ROOT, "cta.py"), encoding="utf-8").read())  # la CTA vive en cta.py
        tree = ast.parse(src)
        ns = {"Optional": Optional, "re": re}
        want = {"CTA_CORE_ROLE_ID", "CTA_CORE_PARTIES", "CTA_FREE_CORE_RE", "cta_core_error"}
        for node in tree.body:
            names = {t.id for t in getattr(node, "targets", []) if isinstance(t, ast.Name)} | ({node.name} if hasattr(node, "name") else set())
            if names & want:
                exec(compile(ast.Module([node], []), "bot.py", "exec"), ns)
        self.ns = ns

    def test_regla(self):
        e, core = self.ns["cta_core_error"], self.ns["CTA_CORE_ROLE_ID"]
        snap, run = {"core_p12": True}, {"kind": "cta"}
        self.assertEqual(core, 1576753807914705078)
        self.assertIsNotNone(e(M([]), {"party_no": 1}, snap, run))
        self.assertIsNotNone(e(M([]), {"party_no": 2}, snap, run))
        self.assertIsNone(e(M([]), {"party_no": 3}, snap, run))
        self.assertIsNone(e(M([core]), {"party_no": 1}, snap, run))
        self.assertIsNone(e(M([]), {"party_no": 1}, {"core_p12": False}, run))     # después de !liberar1y2
        self.assertIsNone(e(M([]), {"party_no": 1}, {}, run))                       # CTA viejas
        self.assertIsNone(e(M([]), {"party_no": 1}, snap, {"kind": "content"}))

    def test_comando(self):
        rx = self.ns["CTA_FREE_CORE_RE"]
        self.assertTrue(rx.match("!liberar1y2") and rx.match("!Liberar 1 y 2"))
        self.assertIsNone(rx.match("!liberar"))
        self.assertIsNone(rx.match("!liberar1y2 algo"))


if __name__ == "__main__":
    unittest.main()
