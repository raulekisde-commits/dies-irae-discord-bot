import os, re, sys, unittest
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import focoweb  # noqa: E402

BIG = 123456789012345678


class FocoWebTests(unittest.TestCase):
    def test_prefijo_igual_que_bot(self):
        src = open(os.path.join(os.path.dirname(HERE), "bot.py"), encoding="utf-8").read()
        self.assertEqual(re.search(r'^FOCO_TOPIC_PREFIX = "([^"]+)"', src, re.M).group(1), focoweb.FOCO_TOPIC_PREFIX)

    def test_una_entrada_por_persona(self):
        chans = [
            (f"FOCO_DONOR|uid={BIG}|foco=30k|items=Broadsword, Soldier Armor|biomas=Martlock", "2026-12-11T07:05:00+00:00"),
            (f"FOCO_DONOR|uid={BIG}|foco=30k|items=Soldier Armor, Bow|biomas=Lymhurst", "2026-12-11T07:00:00+00:00"),
            ("FOCO_DONOR|uid=55555|foco=-|items=-|biomas=-", None),
            ("RECRUIT|uid=777", "2026-12-11T07:00:00+00:00"),
            ("FOCO_DONOR|uid=abc|foco=1", None),
            (None, None),
        ]
        out = focoweb.build_tickets(chans, lambda u: "Wuju" if u == BIG else None)
        self.assertEqual([t["discord_id"] for t in out], ["55555", str(BIG)])
        w = out[1]
        self.assertEqual(w["name"], "Wuju")
        self.assertEqual(w["foco"], "30k")
        self.assertEqual(w["items"], "Broadsword, Soldier Armor, Bow")
        self.assertEqual(w["biomes"], "Martlock, Lymhurst")
        self.assertEqual(w["opened_at"], "2026-12-11T07:00:00+00:00")
        self.assertEqual(out[0]["items"], "")
        self.assertEqual(out[0]["name"], "")

    def test_sin_tickets_manda_lista_vacia(self):
        self.assertEqual(focoweb.build_tickets([], lambda u: None), [])

    def test_push(self):
        import compoweb
        with mock.patch.object(compoweb, "_smogg_post", return_value={"ok": True, "open": 0}) as post:
            focoweb.push([], "x" * 20)
        post.assert_called_once_with("bot_foco_tickets_set", {"p_key": "x" * 20, "p_tickets": []})
        with self.assertRaises(compoweb.WebError):
            focoweb.push([], "")


if __name__ == "__main__":
    unittest.main()
