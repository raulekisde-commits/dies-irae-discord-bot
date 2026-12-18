"""/etiquetados (servidor Bounders): cuenta a los etiquetados de un canal por rol Miembro / Monastery."""
import asyncio, os, sys, tempfile, unittest
from types import SimpleNamespace
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import discord_stub  # noqa: E402
discord_stub.install()
import bounders_db as bdb  # noqa: E402
import bounders as bnd  # noqa: E402

MI, MO = bnd.ROLE_MIEMBRO, bnd.ROLE_MONASTERY


def msg(*ids):
    return SimpleNamespace(raw_mentions=list(ids), jump_url="https://x/1", created_at=None)


class ReglasTests(unittest.TestCase):
    def test_count_tags_cuenta_una_vez_por_mensaje(self):
        self.assertEqual(bnd.count_tags([msg(1, 2, 1), msg(1), msg()]), {1: 2, 2: 1})

    def test_tag_bucket(self):
        self.assertEqual(bnd.tag_bucket({MI, MO, 5}), "ambos")
        self.assertEqual(bnd.tag_bucket({MO}), "solo_monastery")
        self.assertEqual(bnd.tag_bucket({MI}), "solo_miembro")
        self.assertEqual(bnd.tag_bucket({5}), "ninguno")
        self.assertEqual(bnd.tag_bucket(None), "fuera")

    def test_classify_saltea_bots_y_ordena_por_veces(self):
        roles = {1: {MI, MO}, 2: {MO}, 3: {MO}, 4: False, 5: None}
        g = bnd.classify_tags({1: 1, 2: 1, 3: 4, 4: 9, 5: 2}, roles.get)
        self.assertEqual(g["ambos"], [1])
        self.assertEqual(g["solo_monastery"], [3, 2])
        self.assertEqual(g["fuera"], [5])
        self.assertNotIn(4, sum(g.values(), []))


class FakeResponse:
    def __init__(self):
        self.done = False

    def is_done(self):
        return self.done

    async def defer(self, **kw):
        self.done = True

    async def send_message(self, text, **kw):
        self.done = True
        self.out.append(text)


class FakeFollowup:
    def __init__(self, out):
        self.out = out

    async def send(self, content=None, embed=None, **kw):
        self.out.append(embed if embed is not None else content)


class Canal:
    mention = "<#9>"

    def __init__(self, msgs):
        self.msgs, self.kw = msgs, None

    async def history(self, **kw):
        self.kw = kw
        for m in self.msgs[:kw["limit"]]:
            yield m


def member(uid, roles, bot=False):
    return SimpleNamespace(id=uid, bot=bot, mention=f"<@{uid}>", roles=[SimpleNamespace(id=r) for r in roles])


class ComandoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "t.sqlite3")
        bdb.init_schema(self.db)

        class Bot:
            def get_cog(self, n): return None
            def get_guild(self, g): return None
        self.cog = bnd.BoundersCog(Bot(), self.db, 1, 2, 3)
        self.members = {1: member(1, [MI, MO]), 2: member(2, [MO]), 3: member(3, [MI]), 7: member(7, [], bot=True)}
        self.out = []

    def tearDown(self):
        self.tmp.cleanup()

    def inter(self, roles=(bnd.ROLE_OFFICER,)):
        r = FakeResponse(); r.out = self.out
        guild = SimpleNamespace(get_member=self.members.get)
        return SimpleNamespace(user=member(50, roles), response=r, followup=FakeFollowup(self.out), guild=guild, channel=None)

    def call(self, inter, canal, **kw):
        cb = getattr(bnd.BoundersCog.etiquetados, "callback", bnd.BoundersCog.etiquetados)
        asyncio.run(cb(self.cog, inter, canal=canal, **kw))

    def test_resumen_por_rol(self):
        canal = Canal([msg(1, 2), msg(2, 7), msg(2, 99), msg(3)])
        self.call(self.inter(), canal)
        d = self.out[0].description
        self.assertIn("**4** personas", d)                 # 1, 2, 3 y 99 (se fue); el bot 7 no cuenta
        self.assertIn("Miembro + Monastery: **1**", d)
        self.assertIn("Solo Monastery: **1**", d)
        self.assertIn("Solo Miembro: **1**", d)
        self.assertIn("Ya no están en el servidor: **1**", d)
        self.assertEqual(canal.kw["limit"], bnd.TAGS_DEFAULT_MSGS)

    def test_persona(self):
        canal = Canal([msg(1, 2), msg(2), msg(2, 2), msg(3)])
        self.call(self.inter(), canal, persona=self.members[2], dias=7, mensajes=50)
        d = self.out[0].description
        self.assertIn("**3** veces", d)
        self.assertIn("Solo Monastery", d)
        self.assertIn("after", canal.kw)
        self.assertEqual(canal.kw["limit"], 50)

    def test_sin_permiso(self):
        self.call(self.inter(roles=()), Canal([msg(1)]))
        self.assertIn("Solo Officer", self.out[0])


if __name__ == "__main__":
    unittest.main()
