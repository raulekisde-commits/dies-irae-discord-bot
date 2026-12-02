"""permisos.py: un solo lugar para los roles de la guild y las reglas de quién puede qué."""
import glob
import os
import re
import sys
import unittest
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import permisos as P  # noqa: E402

GUILD = NS(owner_id=1)


def member(uid=50, roles=(), admin=False, guild=GUILD):
    return NS(id=uid, roles=[NS(id=r) for r in roles], guild=guild, guild_permissions=NS(administrator=admin))


class Reglas(unittest.TestCase):
    def test_staff_y_council(self):
        self.assertTrue(P.is_staff(member(roles=[P.STAFF_ROLE_ID])))
        self.assertFalse(P.is_staff(member(roles=[P.COUNCIL_ROLE_ID])))
        self.assertTrue(P.is_council_or_admin(member(roles=[P.COUNCIL_ROLE_ID])))
        for m in (member(roles=[P.STAFF_ROLE_ID]), member(roles=[P.COUNCIL_ROLE_ID]), member(admin=True), member(uid=1)):
            self.assertTrue(P.is_staff_or_council(m))
        self.assertFalse(P.is_staff_or_council(member(roles=[P.MIEMBRO_ROLE_ID])))

    def test_dueño_y_admin(self):
        self.assertTrue(P.is_owner_or_admin(member(uid=1)))
        self.assertTrue(P.is_owner_or_admin(member(admin=True)))
        self.assertFalse(P.is_owner_or_admin(member()))

    def test_cta_y_logs(self):
        self.assertTrue(P.is_cta_manager(member(roles=[P.CALLER_ROLE_ID])))
        self.assertFalse(P.is_cta_manager(member(roles=[P.MIEMBRO_ROLE_ID])))
        self.assertTrue(P.can_upload_logs(member(roles=[P.LOG_UPLOADER_ROLE_ID])))
        self.assertFalse(P.can_upload_logs(member(roles=[P.CALLER_ROLE_ID])))

    def test_miembro(self):
        self.assertTrue(P.is_member(member(roles=[P.MIEMBRO_ROLE_ID])))
        self.assertTrue(P.is_member(member(roles=[P.STAFF_ROLE_ID])))
        self.assertFalse(P.is_member(member()))

    def test_usuario_sin_roles_ni_servidor(self):
        dm_user = NS(id=50)                                   # discord.User de un MD: sin roles ni guild
        for regla in (P.is_staff, P.is_staff_or_council, P.is_cta_manager, P.can_upload_logs, P.is_member):
            self.assertFalse(regla(dm_user))

    def test_variable_de_entorno_y_nombre_anterior(self):
        os.environ["CORE_MEMBER_ROLE_ID"] = "123"
        try:
            self.assertEqual(P._env_id("LEGACY_ROLE_ID", 9, "CORE_MEMBER_ROLE_ID"), 123)
        finally:
            del os.environ["CORE_MEMBER_ROLE_ID"]
        self.assertEqual(P._env_id("NO_EXISTE_ROLE_ID", 9), 9)


class UnSoloLugar(unittest.TestCase):
    def test_ningun_modulo_copia_los_ids_de_roles_compartidos(self):
        compartidos = {str(getattr(P, n)) for n in dir(P) if n.endswith("_ROLE_ID")}
        # Conceptos distintos que hoy caen en el mismo rol de Discord: se configuran aparte a propósito.
        aparte = {"TIMERS_ALERT_ROLE_ID = 1258562816512884808", '"COACH_DPS_ROLE_ID", "1566691393726980167"'}
        copias = []
        for path in glob.glob(os.path.join(ROOT, "*.py")):
            if os.path.basename(path) == "permisos.py":
                continue
            src = open(path, encoding="utf-8").read()
            for a in aparte:
                src = src.replace(a, "")
            for rid in compartidos:
                if re.search(rf"\b{rid}\b", src):
                    copias.append(f"{os.path.basename(path)}: {rid}")
        self.assertEqual(copias, [], "usá los IDs de permisos.py en lugar de copiarlos")

    def test_modulos_usan_los_mismos_ids(self):
        import guildshop, killboards, encargos, registration, ctautil  # noqa: E401
        self.assertEqual(registration.STAFF_ROLE_ID, P.STAFF_ROLE_ID)
        self.assertEqual(guildshop.COUNCIL_ROLE_ID, P.COUNCIL_ROLE_ID)
        self.assertEqual(killboards.CORE_MEMBER_ROLE_ID, P.LEGACY_ROLE_ID)
        self.assertEqual(ctautil.BOMB_ROLE_ID, P.BOMB_ROLE_ID)
        self.assertIs(guildshop.can_manage, P.is_council_or_admin)
        self.assertIs(encargos.is_staff_or_council, P.is_staff_or_council)


if __name__ == "__main__":
    unittest.main()
