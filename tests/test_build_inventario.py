"""«Swap / llevar en inventario»: la web de Smogg manda draft.inventory; el bot lo guarda con la build y lo muestra en «Ver mi build»."""
import io
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

from test_give_deposits import DiscordBase  # noqa: E402,F401  (instala el stub de discord)
import compoweb as cw  # noqa: E402
import buildcard as bc  # noqa: E402

INV = [{"itemId": "2H_HOLYSTAFF", "itemName": "Great Holy Staff", "tier": "T8", "enchantment": 2, "slot": "mainHand", "quantity": 1},
       {"itemId": "POTION_HEAL", "itemName": "Healing Potion", "tier": "T6", "slot": "potion", "quantity": 5}]


def build(inv=None):
    draft = {"name": "Hallowfall", "playstyle": "healer", "mainHand": {"itemId": "MAIN_HOLYSTAFF_AVALON", "itemName": "Hallowfall", "tier": "T8"}}
    if inv is not None:
        draft["inventory"] = inv
    return {"build": {"source": "smogg", "name": "Hallowfall", "version": 3, "draft": draft}}


class InventarioTexto(unittest.TestCase):
    def test_texto(self):
        self.assertEqual(cw.inventory_text(build(INV)), "Great Holy Staff (T8.2), 5× Healing Potion (T6)")

    def test_builds_viejas_sin_inventario(self):
        self.assertEqual(cw.build_inventory(build()), [])
        self.assertEqual(cw.inventory_text(build()), "")
        self.assertEqual(cw.inventory_text({}), "")
        self.assertEqual(cw.inventory_text(build("roto")), "")

    def test_caption(self):
        cap = cw.build_caption("ZvZ", "Hallowfall", "Usada en: P1-2", "Seguí al caller", inventory=cw.inventory_text(build(INV)))
        self.assertIn("🎒 Llevar en el inventario: Great Holy Staff (T8.2), 5× Healing Potion (T6)", cap)
        self.assertLess(cap.index("🎒"), cap.index("📝"))
        self.assertNotIn("🎒", cw.build_caption("ZvZ", "Hallowfall", "Usada en: P1-2", ""))

    def test_se_guarda_con_la_build(self):
        data = {"title": "ZvZ", "parties": [{"title": "P1", "slots": [["smogg-b1-v3"]], "labels": [""]}],
                "builds": {"smogg-b1-v3": {"name": "Hallowfall", "playstyle": "healer", "weapon": "MAIN_HOLYSTAFF_AVALON", "data": build(INV)}}}
        _, builds = cw.parse_smogg(data)
        db = os.path.join(tempfile.mkdtemp(), "t.db")
        cw.init_schema(db)
        cw.save_builds(db, builds)
        self.assertEqual(cw.build_inventory(cw.cached_build(db, "smogg-b1-v3")), INV)


class InventarioImagen(unittest.TestCase):
    def setUp(self):
        self._old = (os.environ.get("BUILDCARD_CACHE"), bc._dir_ok, bc.item_icon, bc.spell_icon)
        os.environ["BUILDCARD_CACHE"] = tempfile.mkdtemp()
        bc._dir_ok = None
        bc.item_icon = lambda t: None          # sin red: cuadros vacíos en lugar de íconos
        bc.spell_icon = lambda s: None

    def tearDown(self):
        if self._old[0] is None:
            os.environ.pop("BUILDCARD_CACHE", None)
        else:
            os.environ["BUILDCARD_CACHE"] = self._old[0]
        bc._dir_ok, bc.item_icon, bc.spell_icon = self._old[1], self._old[2], self._old[3]

    def test_la_imagen_crece_con_el_inventario(self):
        from PIL import Image
        sin = Image.open(io.BytesIO(bc._render(build())))
        con = Image.open(io.BytesIO(bc._render(build(INV * 8))))
        self.assertEqual(sin.width, con.width)
        self.assertGreater(con.height, sin.height + 150)


if __name__ == "__main__":
    unittest.main()
