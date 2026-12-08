import os, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import chestaudit_db as ca  # noqa: E402
import lootviewer as lv  # noqa: E402
from test_chestaudit import L, C, loot, chest  # noqa: E402

ITEMS = "   1: UNIQUE_HIDEOUT     : Hideout\n 6377: T4_2H_BOW@1        : Adept's Bow\n  900: T5_MAIN_SWORD      : Expert's Broadsword\n"


class LootViewerTests(unittest.TestCase):
    def test_parse_items_txt(self):
        self.assertEqual(lv.parse_items_txt(ITEMS), {"UNIQUE_HIDEOUT": "1", "T4_2H_BOW@1": "6377", "T5_MAIN_SWORD": "900"})

    def test_build_doc_only_missing(self):
        ev = loot(L("00:30:00", "Ana", "T4_2H_BOW@1", "Adept's Bow", src="Pepe"),
                  L("00:30:05", "Beto", "T5_MAIN_SWORD", "Expert's Broadsword"),
                  L("00:30:06", "Ana", "T8_UNKNOWN_THING", "Unknown Thing"))
        ch = chest(C("00:50:00", "Beto", "Expert's Broadsword"))
        res = ca.audit([ev], ch)
        doc, skipped = lv.build_doc(res, "abc123", lv.parse_items_txt(ITEMS))
        self.assertEqual(doc["version"], 4)
        self.assertEqual(doc["sha"], "abc123")
        self.assertEqual(skipped, 1)                                 # ítem sin Index
        self.assertEqual(len(doc["lootLogs"]), 1)                    # Beto depositó
        f = doc["lootLogs"][0].split(";")
        self.assertEqual(len(f), 10)
        self.assertEqual((f[0], f[3], f[4], f[5], f[6], f[9]), (lv.FILENAME, "Smogg", "Ana", "6377", "1", "Pepe"))

    def test_firestore_body(self):
        body = lv.firestore_body({"version": 4, "blockSharing": True, "showPlayers": {}, "lootLogs": ["a;b"], "sha": "x"})
        fl = body["fields"]
        self.assertEqual(fl["version"], {"integerValue": "4"})
        self.assertEqual(fl["blockSharing"], {"booleanValue": True})
        self.assertEqual(fl["showPlayers"], {"mapValue": {"fields": {}}})
        self.assertEqual(fl["lootLogs"], {"arrayValue": {"values": [{"stringValue": "a;b"}]}})
        self.assertIn("writeapiKey", fl)


if __name__ == "__main__":
    unittest.main()
