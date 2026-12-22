import asyncio, os, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import discord_stub  # noqa: E402
discord_stub.install()
import economy_db as eco  # noqa: E402
import lootweb_db as lw  # noqa: E402
import lootweb  # noqa: E402

lootweb.chestcard = None                       # sin imágenes (no baja íconos)
U, STAFF = 10, 99
NOTICE = {"id": 7, "guild_id": "1", "run_id": 517, "title": "CTA ZvZ #517", "player": "Mortadela4", "discord_id": str(U),
          "items": [{"id": "T6_2H_HOLYSTAFF", "name": "Master's Great Holy Staff", "ench": 0, "qty": 1, "est": 100000},
                    {"id": "T7_POTION_REVIVE@1", "name": "Major Gigantify Potion", "ench": 1, "qty": 3, "est": None},
                    {"id": "bad id!", "name": "x", "qty": 1}, {"id": "T5_2H_BOW@1", "name": "Expert's Bow", "ench": 1, "qty": 0}]}


class Resp:
    def __init__(self):
        self.sent, self.edited, self.modal, self.done = [], [], None, False

    async def send_message(self, content=None, **kw):
        self.sent.append((content, kw)); self.done = True

    async def edit_message(self, **kw):
        self.edited.append(kw); self.done = True

    async def send_modal(self, m):
        self.modal = m

    async def defer(self, **kw):
        self.done = True


class Inter:
    def __init__(self, uid=STAFF):
        self.user = type("U", (), {"id": uid})()
        self.response = Resp()
        self.guild = None
        self.message = None


class Bot:
    def __init__(self, ch):
        self.ch = ch

    def get_channel(self, cid):
        return self.ch

    def add_view(self, v):
        pass


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "t.sqlite3")
        eco.init_schema(self.db)
        lw.init_schema(self.db)

    def tearDown(self):
        self.tmp.cleanup()


class DbTests(Base):
    def test_clean_items_and_prices(self):
        items = lw.clean_items(NOTICE["items"])
        self.assertEqual([m["id"] for m in items], ["T6_2H_HOLYSTAFF", "T7_POTION_REVIVE@1"])
        lines, total = lw.charge_lines(items)
        self.assertEqual(lines[0], ("Master's Great Holy Staff", 1, 120000))       # estimado +20%
        self.assertEqual(lines[1], ("Major Gigantify Potion .1", 3, None))           # sin estimado: no suma
        self.assertEqual(total, 120000)

    def test_tag_lifecycle(self):
        tid = lw.add_tag(self.db, NOTICE, 1, 5, 500, U, lw.clean_items(NOTICE["items"]))
        self.assertEqual(lw.by_message(self.db, 500)["id"], tid)
        self.assertEqual(lw.by_notice(self.db, 7)["message_id"], 500)
        self.assertTrue(lw.resolve(self.db, tid, STAFF))
        self.assertFalse(lw.resolve(self.db, tid, STAFF))                            # doble clic


class CogTests(Base):
    def setUp(self):
        super().setUp()
        self.guild = discord_stub.sys.modules["discord"].Guild(1) if hasattr(discord_stub.sys.modules["discord"], "Guild") else None
        self.ch = discord_stub.TextChannel(5, self.guild)
        self.cog = lootweb.LootWebCog(Bot(self.ch), self.db, 1)

    def test_post_notice_once_with_thread(self):
        mid = asyncio.run(self.cog.post_notice(NOTICE))
        msg = self.ch.sent[0]
        self.assertEqual(msg.id, mid)
        self.assertIn(f"<@{U}>", msg.content)
        self.assertIn("Se detectó loot que no figura como depositado", msg.content)
        self.assertIsNotNone(msg.thread)
        self.assertIn(f"<@{U}>", msg.thread.sent[0].content)                      # en el hilo también se lo taguea
        self.assertEqual(asyncio.run(self.cog.post_notice(NOTICE)), mid)          # repetido: no publica dos veces
        self.assertEqual(len(self.ch.sent), 1)

    def test_poll_marks_done(self):
        import compoweb, ctaweb
        calls = []

        def fake(fn, body, timeout=20):
            calls.append((fn, body))
            return [NOTICE] if fn == "bot_loot_notices_take" else None
        old_post, old_key = compoweb._smogg_post, ctaweb.bot_key
        compoweb._smogg_post, ctaweb.bot_key = fake, (lambda db: "k" * 20)
        try:
            asyncio.run(self.cog.poll.fn(self.cog))
        finally:
            compoweb._smogg_post, ctaweb.bot_key = old_post, old_key
        self.assertEqual(calls[1][0], "bot_loot_notice_done")
        self.assertEqual(calls[1][1]["p_message"], str(self.ch.sent[0].id))
        self.assertEqual(calls[1][1]["p_error"], "")

    def test_charge_can_leave_negative_and_not_twice(self):
        asyncio.run(self.cog.post_notice(NOTICE))
        tag = lw.by_notice(self.db, 7)
        it = Inter()
        text = asyncio.run(self.cog.apply_charge(it, tag["id"], 120000))
        self.assertIn("120,000", text)
        self.assertEqual(eco.get_balance(self.db, U), -120000)
        text2 = asyncio.run(self.cog.apply_charge(Inter(), tag["id"], 120000))
        self.assertIn("no se repitió", text2)
        self.assertEqual(eco.get_balance(self.db, U), -120000)
        self.assertIsNone(asyncio.run(self.cog.apply_charge(Inter(), tag["id"], 0)))   # total 0: hay que modificarlo

    def test_un_aviso_se_cobra_una_sola_vez_aunque_cambie_el_total(self):
        asyncio.run(self.cog.post_notice(NOTICE))
        tag = lw.by_notice(self.db, 7)
        asyncio.run(self.cog.apply_charge(Inter(), tag["id"], 120000))
        text = asyncio.run(self.cog.apply_charge(Inter(), tag["id"], 50000))
        self.assertIn("no se repitió", text)
        self.assertEqual(eco.get_balance(self.db, U), -120000)

    def test_charge_text_modified(self):
        asyncio.run(self.cog.post_notice(NOTICE))
        tag = lw.by_notice(self.db, 7)
        t = lootweb.charge_text(tag, 50000)
        self.assertIn("Master's Great Holy Staff: **$120,000**", t)
        self.assertIn("sin valor estimado", t)
        self.assertIn("Total modificado: $50,000", t)


if __name__ == "__main__":
    unittest.main()
