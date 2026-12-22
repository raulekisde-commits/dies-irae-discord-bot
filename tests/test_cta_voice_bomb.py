"""«!voice» en el hilo de la CTA: la gente de bomb sin anotarse no aparece en «En voz y no anotados».
bot.py no se puede importar en las pruebas: se ejecuta la función sacada del código fuente."""
import ast, asyncio, os, sys, unittest
from types import SimpleNamespace as NS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tests"), ROOT]
import discord_stub  # noqa: E402,F401  (ctavoice importa discord)
discord_stub.install()
BOMB = 500


def load(env):
    with open(os.path.join(ROOT, "bot.py"), encoding="utf-8") as f:
        src = f.read()
    node = next(n for n in ast.parse(src).body if isinstance(n, ast.AsyncFunctionDef) and n.name == "cta_voice_check")
    code = "from __future__ import annotations\n" + ast.get_source_segment(src, node)
    exec(compile(code, "bot.py", "exec"), env)
    return env["cta_voice_check"]


def person(uid, *roles, bot=False):
    return NS(id=uid, bot=bot, roles=[NS(id=r) for r in roles])


class VoiceBombTests(unittest.TestCase):
    def run_check(self, members, signed=(), bombs_signed=(), in_bomb=(), organizer=True):
        sent, short = [], []

        async def send(text, **_):
            sent.append(text)

        async def reply_short(_msg, text, _secs):
            short.append(text)

        voice = NS(name="CTA", members=members)
        env = {
            "cu": NS(CTA_VOICE_ID=1, bomb_list=lambda *_: list(bombs_signed), cl_list=lambda *_: []),
            "discord": NS(HTTPException=RuntimeError), "DB_PATH": "x", "BOMB_ROLE_ID": BOMB, "CTA_NO_PINGS": None,
            "cta_is_organizer": lambda _m: organizer, "cta_reply_short": reply_short,
            "cta_get_signups": lambda _rid: [{"user_id": u} for u in signed],
            "cta_member_bombs": lambda m, _g: [{"id": 1}] if m.id in in_bomb else [],
        }
        msg = NS(author=NS(), guild=NS(get_channel=lambda _i: voice), channel=NS(send=send))
        asyncio.run(load(env)(msg, {"id": 7, "guild_id": 9, "kind": "cta"}))
        self.short = short
        return "\n".join(sent)

    def test_bomb_sin_anotarse_no_aparece(self):
        out = self.run_check([person(10), person(11), person(12, BOMB), person(13), person(14, bot=True)],
                             signed=[10, 20], in_bomb=[13])
        self.assertIn("no** anotados (**1**):\n• <@11>\n", out)
        for uid in (12, 13, 14):                                  # rol Bomb, integrante de una bomb y bot
            self.assertNotIn(f"<@{uid}>", out)
        self.assertIn("Sin contar a 2 de bomb", out)
        self.assertIn("en voz (**1**):\n• <@20>", out)

    def test_bomb_anotado_no_se_cuenta_aparte(self):
        out = self.run_check([person(12, BOMB)], bombs_signed=[12])
        self.assertIn("no** anotados (**0**):\n• nadie", out)
        self.assertNotIn("Sin contar", out)

    def test_solo_organizadores(self):
        self.assertEqual(self.run_check([person(11)], organizer=False), "")
        self.assertEqual(len(self.short), 1)


if __name__ == "__main__":
    unittest.main()
