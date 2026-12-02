import ast, asyncio, json, os, unittest
from typing import Optional  # noqa: F401  (lo usa el código de bot.py)


class _E(Exception):
    pass


discord = type("discord", (), {"NotFound": type("NotFound", (_E,), {}), "Forbidden": type("Forbidden", (_E,), {}),
                               "HTTPException": _E})
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Msg:
    def __init__(self, ch, mid): self.ch, self.id = ch, mid
    async def delete(self): self.ch.deleted.append(self.id)
    async def edit(self, **kw): self.ch.edits.append((self.id, kw))


class Chan:
    def __init__(self): self.deleted, self.edits = [], []
    def get_partial_message(self, mid): return Msg(self, mid)


class Bot:
    def __init__(self, ch): self.ch = ch
    def get_channel(self, cid): return self.ch
    def get_guild(self, gid): return type("G", (), {"get_channel": lambda _s, cid: self.ch})()


class PanelMensajes(unittest.TestCase):
    """bot.py no se puede importar (arranca el bot): se ejecutan solo el borrado y la edición del panel de la CTA."""
    def setUp(self):
        tree = ast.parse((open(os.path.join(ROOT, "bot.py"), encoding="utf-8").read() + "\n" + open(os.path.join(ROOT, "cta.py"), encoding="utf-8").read()))  # la CTA vive en cta.py
        self.ch, self.sql = Chan(), []

        async def no_thread(run): return True
        ns = {"Optional": Optional, "json": json, "discord": discord, "bot": Bot(self.ch), "cta_board_sent": {},
              "cta_delete_thread": no_thread, "db_execute": lambda q, p=(): self.sql.append((q, p)),
              "CTA_EMPTY_MSG": "​", "CTA_NO_PINGS": None, "cta_board_signature": lambda *a: repr(a),
              "CTAPanelView": lambda **kw: ("view", kw)}
        for node in tree.body:
            if getattr(node, "name", None) in {"cta_delete_message", "cta_refresh_panel"}:
                exec(compile(ast.Module([node], []), "bot.py", "exec"), ns)
        self.ns = ns

    def run_(self, **over):
        run = {"id": 9, "guild_id": 1, "channel_id": 2, "message_id": 20, "panel_head_id": 10, "thread_id": None,
               "panel_extra_ids_json": "[30, 31]", "status": "open", "final_state": None}
        run.update(over)
        return run

    def test_borra_cabecera_principal_y_continuaciones(self):
        ok = asyncio.run(self.ns["cta_delete_message"](self.run_()))
        self.assertTrue(ok)
        self.assertEqual(self.ch.deleted, [10, 20, 30, 31])
        self.assertIn("panel_extra_ids_json='[]'", self.sql[-1][0])

    def test_cta_vieja_sin_cabecera(self):
        asyncio.run(self.ns["cta_delete_message"](self.run_(panel_head_id=None, panel_extra_ids_json="[30]")))
        self.assertEqual(self.ch.deleted, [20, 30])

    def test_botones_en_el_segundo_mensaje(self):
        self.ns["cta_run_get"] = lambda rid: self.run_()
        self.ns["cta_panel_groups"] = lambda run: [["A"], ["B"]]
        asyncio.run(self.ns["cta_refresh_panel"](self.ns["bot"], 9))
        by_id = dict(self.ch.edits)
        self.assertEqual(by_id[10]["embeds"], ["A"])
        self.assertNotIn("view", by_id[10])                    # el primero no tiene botones
        self.assertEqual(by_id[20]["embeds"], ["B"])
        self.assertEqual(by_id[20]["view"][0], "view")         # el segundo sí


if __name__ == "__main__":
    unittest.main()
