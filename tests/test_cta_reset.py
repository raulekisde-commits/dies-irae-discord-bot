"""/reset: una CTA normal publicada en el canal donde se manda, con el panel fijado y de varios días.
bot.py no se puede importar en las pruebas: se revisa en el código fuente."""
import os, unittest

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


if __name__ == "__main__":
    unittest.main()
