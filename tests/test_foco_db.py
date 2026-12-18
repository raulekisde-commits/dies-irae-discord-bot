import os, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import foco_db as fdb  # noqa: E402


class FocoDbTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".sqlite3"); os.close(fd)

    def tearDown(self):
        os.remove(self.db)

    def test_parse(self):
        for txt, val in (("30000", 30000), ("30.000", 30000), ("30,000", 30000), ("30k", 30000), ("1.5k", 1500),
                         ("1,2m", 1200000), (" 45 K ", 45000), ("0", 0)):
            self.assertEqual(fdb.parse_amount(txt), val, txt)
        for txt in ("", "mucho", "30000 foco", None):
            self.assertIsNone(fdb.parse_amount(txt), txt)

    def test_formato_corto(self):
        for n, txt in ((0, "0"), (950, "950"), (1000, "1k"), (150000, "150k"), (1500, "1.5k"), (1_500_000, "1.5m"),
                       (2_000_000_000, "2b"), (1_250_000_000, "1.2b")):
            self.assertEqual(fdb.fmt_short(n), txt, n)

    def test_acumula_y_no_duplica_ticket(self):
        self.assertEqual(fdb.user_total(self.db, 1), (0, 0))
        self.assertTrue(fdb.record(self.db, 1, 30000, 100, 9))
        self.assertTrue(fdb.record(self.db, 1, 20000, 101, 9))
        self.assertFalse(fdb.record(self.db, 1, 20000, 101, 9))        # mismo ticket
        self.assertTrue(fdb.record(self.db, 2, 5000, 102, 9))
        self.assertEqual(fdb.user_total(self.db, 1), (50000, 2))
        self.assertEqual(fdb.top(self.db), [(1, 50000, 2), (2, 5000, 1)])


class FocoSpecsTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".sqlite3"); os.close(fd)

    def tearDown(self):
        os.remove(self.db)

    def test_eleccion_anterior(self):
        self.assertEqual(fdb.last_choice(self.db, 1), [])
        fdb.save_choice(self.db, 1, ["Sword", "Bow"])
        fdb.save_choice(self.db, 1, ["Sword", "Bow", "Axe"])
        self.assertEqual(fdb.last_choice(self.db, 1), ["Sword", "Bow", "Axe"])

    def test_specs(self):
        fdb.set_specs(self.db, 1, {"MAIN_SWORD": 80, "2H_BOW": 10})
        fdb.set_specs(self.db, 1, {"MAIN_SWORD": 100})
        self.assertEqual(fdb.get_specs(self.db, 1), {"MAIN_SWORD": 100, "2H_BOW": 10})
        self.assertEqual(fdb.get_specs(self.db, 2), {})

    def test_linea_de_crafteo(self):
        txt = fdb.tree_text("Sword", {"2H_CLAYMORE": 80})
        self.assertTrue(txt.startswith("Broadsword: 0\n"))
        self.assertIn("Claymore: 80", txt)
        self.assertEqual(len(fdb.tree_of("Plate Armor")), 9)
        got = fdb.parse_tree_text("Sword", "Broadsword: 100\nclaymore : 45\n\nOtra cosa: 3\nDual Swords: 0")
        self.assertEqual(got, {"MAIN_SWORD": 100, "2H_CLAYMORE": 45, "2H_DUALSWORD": 0})
        for bad in ("Broadsword: 101", "Broadsword: ", "Claymore: mucho"):
            with self.assertRaises(ValueError):
                fdb.parse_tree_text("Sword", bad)
        for item, (main, _b) in fdb.SPEC_ITEMS.items():
            self.assertEqual(fdb.tree_of(item)[0][0], main, item)
            self.assertLessEqual(len(fdb.tree_text(item, {k: 100 for k, _n in fdb.tree_of(item)})), 1000, item)

    def test_config(self):
        self.assertIsNone(fdb.get_config(self.db, "specs_key"))
        fdb.set_config(self.db, "specs_key", "a" * 16, 9)
        fdb.set_config(self.db, "specs_key", "b" * 16, 9)
        self.assertEqual(fdb.get_config(self.db, "specs_key"), "b" * 16)

    def test_nivel_y_armas(self):
        self.assertEqual(fdb.parse_level(" 75 "), 75)
        self.assertEqual(fdb.parse_level("100"), 100)
        self.assertIsNone(fdb.parse_level(""))
        for bad in ("101", "-1", "abc", "7.5"):
            with self.assertRaises(ValueError):
                fdb.parse_level(bad)
        self.assertEqual(fdb.weapons_of(["Sword", "Leather Hood", "Food", "Bow"]), ["Sword", "Leather Hood", "Bow"])
        self.assertEqual(len(set(k for k, _b in fdb.SPEC_ITEMS.values())), 32)
        self.assertEqual(fdb.weapons_of(["Metal Bar", "Food"]), ["Metal Bar"])
        self.assertEqual([k for k, _n in fdb.tree_of("Metal Bar")], [f"T{t}_METALBAR" for t in range(4, 9)])
        self.assertEqual(fdb.parse_tree_text("Planks", "T4 Planks: 100\nT8 Planks: 40"), {"T4_PLANKS": 100, "T8_PLANKS": 40})
        self.assertEqual(len(fdb.tree_of("Off-hands")), 18)


if __name__ == "__main__":
    unittest.main()
