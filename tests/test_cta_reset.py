"""/reset: una CTA normal publicada en el canal donde se manda, con el panel fijado y de varios días.
bot.py no se puede importar en las pruebas: se revisa en el código fuente."""
import os, unittest
from typing import Optional

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class CTAResetFuente(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "bot.py"), encoding="utf-8") as f:
            self.src = f.read()
        self.cmd = self.src.split("async def reset_command(", 1)[1].split("\n\n\n", 1)[0]

    def test_comando(self):
        self.assertIn('@bot.tree.command(name="reset"', self.src)
        self.assertIn("is_cta_manager(interaction.user)", self.cmd)                 # mismos permisos que /cta
        self.assertIn("channel=interaction.channel", self.cmd)                       # se publica en el canal del comando
        self.assertIn("reset=True", self.cmd)
        self.assertNotIn('kind="content"', self.cmd)                                 # es una CTA: el recolector manda loot y party
        self.assertIn('reset_command.autocomplete("nombre")(cta_only_name_autocomplete)', self.src)

    def test_varios_dias_y_fijado(self):
        pub = self.src.split("async def cta_publish(", 1)[1].split("\ndef ", 1)[0]
        self.assertIn('snapshot["reset"] = True', pub)
        self.assertIn("auto_archive_duration=cta_thread_archive_minutes(run)", pub)
        self.assertIn("await cta_reset_pin(head or message, run_id)", pub)
        self.assertIn("CTA_RESET_ARCHIVE_MINUTES = 10080", self.src)
        rem = self.src.split("async def cta_remind_unclosed(", 1)[1].split("\n\n\n", 1)[0]
        self.assertIn("cta_is_reset(run)", rem)                                      # sin MD de 1 h 30
        fin = self.src.split("async def cta_finish_run(", 1)[1].split("\nasync def ", 1)[0]
        self.assertIn("await cta_reset_unpin(run)", fin)
        self.assertIn("cta_spawn(cta_post_loot_file(run))", fin)                     # al cerrar: log de loot a la web

    def test_agregarparty_en_el_hilo(self):
        self.assertIn('CTA_ADD_PARTY_RE = re.compile(r"^!(?:agregar|copiar)party', self.src)
        hilo = self.src.split("async def cta_handle_thread_message(", 1)[1].split("\nasync def ", 1)[0]
        self.assertIn("await cta_add_party(message, run, add_party.group(1))", hilo)
        cmd = self.src.split("async def cta_add_party(", 1)[1].split("\nasync def ", 1)[0]
        self.assertIn("cta_is_organizer(message.author)", cmd)
        self.assertNotIn("cta_is_reset(run)", cmd)                                   # también en /cta
        self.assertIn('run.get("kind") == "content"', cmd)                           # en /content no
        ayuda = self.src.split("def cta_commands_text(", 1)[1].split("\n\n\n", 1)[0]
        self.assertNotIn("cta_is_reset(run)", ayuda)
        self.assertIn("!agregarparty", ayuda.split('if run.get("kind") != "content":', 1)[1])
        self.assertIn("db_immediate()", cmd)
        self.assertIn("cta_request_board_refresh(rid)", cmd)
        self.assertIn("CTA_RESET_MAX_SLOTS = 300", self.src)
        self.assertIn("Range[int, 1, CTA_RESET_MAX_SLOTS]", self.src)               # /cta-admin asignar llega a las nuevas

    def _copy(self):
        code = "def cta_copy_party(" + self.src.split("\ndef cta_copy_party(", 1)[1].split("\n\n\n", 1)[0]
        ns = {"Optional": Optional, "CTA_RESET_MAX_SLOTS": 300}
        exec(code, ns)
        return ns["cta_copy_party"]

    def test_copia_al_final_sin_mover_a_nadie(self):
        copy = self._copy()
        slots = [{"party_no": p, "position_no": i, "role_name": f"R{p}{i}", "party_access": {"mode": "any"}}
                 for p in (1, 2) for i in (1, 2, 3)]
        snap = {"slots": list(slots), "party_access": {"2": {"mode": "role", "role_ids": [5]}}}
        new_no, added = copy(snap, 2)
        self.assertEqual((new_no, added), (3, 3))
        self.assertEqual(snap["slots"][:6], slots)                                   # las claves viejas siguen iguales
        self.assertEqual([(s["party_no"], s["position_no"], s["role_name"]) for s in snap["slots"][6:]],
                         [(3, 1, "R21"), (3, 2, "R22"), (3, 3, "R23")])
        self.assertEqual(snap["party_access"]["3"], {"mode": "role", "role_ids": [5]})
        self.assertEqual(copy(snap, None), (4, 3))                                   # sin número: la última

    def test_limites(self):
        copy = self._copy()
        snap = {"slots": [{"party_no": p, "position_no": i} for p in range(1, 16) for i in range(1, 21)]}   # 300
        with self.assertRaises(ValueError):
            copy(snap, 1)                                                            # 300 + 20 > 300 no
        snap = {"slots": [{"party_no": 1, "position_no": 1}]}
        with self.assertRaises(ValueError):
            copy(snap, 7)


if __name__ == "__main__":
    unittest.main()
