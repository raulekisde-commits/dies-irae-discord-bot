"""/help (ayuda.py): las fichas nombran comandos que existen y cada persona ve lo que puede usar."""
import glob
import os
import re
import sys
import unittest
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

from test_give_deposits import DiscordBase  # noqa: E402,F401  (instala el stub de discord)
import ayuda  # noqa: E402
import permisos as P  # noqa: E402

CODE = {os.path.basename(f): open(f, encoding="utf-8").read() for f in glob.glob(os.path.join(ROOT, "*.py"))}
ALL = "\n".join(CODE.values())
SLASH_NAMES = set(re.findall(r'(?:command|Group|__init__)\(\s*name="([^"]+)"', ALL))
GROUPS = set(re.findall(r'Group\(\s*name="([^"]+)"', ALL)) | set(re.findall(r'super\(\)\.__init__\(name="([^"]+)"', ALL))
PREFIX_ON = set(re.search(r"PREFIX_COMMANDS_ON = \{([^}]*)\}", CODE["bot.py"]).group(1).replace('"', "").replace(" ", "").split(","))
FICHAS = [f for _, fichas in ayuda.SECCIONES for f in fichas]

GUILD = NS(owner_id=1)


def member(*roles, admin=False, manage_roles=False):
    return NS(id=50, roles=[NS(id=r) for r in roles], guild=GUILD,
              guild_permissions=NS(administrator=admin, manage_roles=manage_roles))


class FichasReales(unittest.TestCase):
    def test_cada_ficha_nombra_un_comando_que_existe(self):
        rotas = []
        for cmd, _, _ in FICHAS:
            for parte in cmd.split("·"):
                parte = parte.strip()
                if not parte or parte[0] not in "/!":
                    continue                                   # «listar» dentro de «/compo crear · listar»
                toks = parte.split()
                name = toks[0][1:]
                if parte[0] == "!" and name not in PREFIX_ON:
                    rotas.append(f"{parte} (con ! no responde)")
                elif parte[0] == "/" and name not in SLASH_NAMES:
                    rotas.append(f"{parte} (no existe)")
                elif parte[0] == "/" and name in GROUPS and len(toks) > 1 and re.fullmatch(r"[a-z0-9\-]+", toks[1]) \
                        and toks[1] not in SLASH_NAMES:
                    rotas.append(f"{parte} (no existe el subcomando)")
        self.assertEqual(rotas, [])

    def test_cada_quien_se_entiende(self):
        sin_regla = sorted({who for _, who, _ in FICHAS if not ayuda.audiencia(who)})
        self.assertEqual(sin_regla, [])


class QuienVeQue(unittest.TestCase):
    def setUp(self):
        self.cargados = {name: NS(name=name, description=f"desc {name}") for name in SLASH_NAMES}

    def visibles(self, m, cargados=None):
        return {f[0] for _, fichas in ayuda.secciones_para(m, cargados or self.cargados, PREFIX_ON) for f in fichas}

    def test_miembro_no_ve_lo_de_council(self):
        vis = self.visibles(member(P.MIEMBRO_ROLE_ID))
        self.assertIn("/help", vis)
        self.assertNotIn("/borrar", vis)
        self.assertNotIn("/panel reclutamiento", vis)

    def test_staff_ve_lo_de_staff(self):
        vis = self.visibles(member(P.STAFF_ROLE_ID, P.MIEMBRO_ROLE_ID))
        self.assertTrue(any(c.startswith("/sorteo") for c in vis))
        self.assertNotIn("/panel reclutamiento", vis)

    def test_admin_ve_todo(self):
        vis = self.visibles(member(admin=True))
        self.assertEqual({f[0] for f in FICHAS if ayuda.cargada(f[0], set(self.cargados), PREFIX_ON)} - vis, set())

    def test_ficha_de_un_comando_que_no_cargo_no_aparece(self):
        sin_cta = {k: v for k, v in self.cargados.items() if k != "cta"}
        vis = self.visibles(member(admin=True), sin_cta)
        self.assertFalse(any(c.startswith("/cta ") for c in vis))
        self.assertTrue(any(c.startswith("/cta-admin") for c in vis))

    def test_comando_sin_ficha_aparece_en_otros(self):
        cargados = {"help": NS(name="help", description=""), "nuevo": NS(name="nuevo", description="Algo nuevo")}
        secs = dict(ayuda.secciones_para(member(P.MIEMBRO_ROLE_ID), cargados, PREFIX_ON))
        self.assertEqual(secs["🧩 Otros comandos"], [("/nuevo", "", "Algo nuevo")])

    def test_embeds_no_pasan_los_limites_de_discord(self):
        secs = ayuda.secciones_para(member(admin=True), self.cargados, PREFIX_ON)
        embeds = ayuda.embeds(secs)
        self.assertTrue(all(len(e.description) <= 4096 for e in embeds))
        for grupo in ayuda.en_mensajes(embeds):
            self.assertLessEqual(len(grupo), 10)


if __name__ == "__main__":
    unittest.main()
