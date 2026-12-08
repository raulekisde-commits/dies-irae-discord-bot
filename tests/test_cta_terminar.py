"""/cta: preguntas al terminar (killboard / loot), compos de content fuera de /cta, hilo huérfano y anotarse eligiendo opción/bomb.
bot.py no se puede importar en las pruebas: se revisa en el código fuente."""
import os, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class CTATerminarFuente(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "bot.py"), encoding="utf-8") as f:
            self.src = f.read()
        with open(os.path.join(ROOT, "killboards.py"), encoding="utf-8") as f:
            self.kb = f.read()

    def test_columnas(self):
        self.assertIn('db_ensure_column(conn, "cta_runs", "has_killboard", "INTEGER")', self.src)
        self.assertIn('db_ensure_column(conn, "cta_runs", "has_loot", "INTEGER")', self.src)

    def test_split_solo_con_loot(self):
        self.assertIn("AND has_loot=1", self.src)                         # CTA y /content: split solo si hay loot
        close = self.src.split("async def cta_close_run(", 1)[1].split("\nasync def ", 1)[0]
        self.assertNotIn("cta_create_combatlog_task", close)            # el combatlog se crea al terminar, si hay loot

    def test_preguntas_al_terminar(self):
        self.assertIn("class CTAFinishQuestionsView", self.src)
        self.assertIn("class CTALootModal", self.src)
        self.assertIn('cancel_by_prefix(f"cta:{run_id}:killboard"', self.src)
        self.assertIn("has_killboard: Optional[bool] = None, loot: Optional[tuple] = None", self.src)

    def test_respuesta_rapida(self):
        fin = self.src.split("async def cta_finish_run(", 1)[1].split("\nasync def ", 1)[0]
        self.assertIn("cta_spawn(cta_move_voice_after_close(run))", fin)          # mover el voice no frena la respuesta
        ans = self.src.split("async def cta_apply_finish_answers(", 1)[1].split("\nasync def ", 1)[0]
        self.assertIn("cta_spawn(cta_apply_finish_answers_bg(", ans)             # split/combatlog/tareas en segundo plano
        self.assertNotIn("await cta_create_track_split", ans)
        self.assertIn("super().__init__(timeout=840)", self.src)
        self.assertIn("async def on_timeout(self):", self.src.split("class CTAFinishQuestionsView", 1)[1].split("\nclass ", 1)[0])

    def test_killboard_bloqueado(self):
        self.assertIn("def _kb_answer(", self.kb)
        self.assertIn('kb_block_reason(cta.get("has_killboard"))', self.kb)
        self.assertIn("StatsPanelView(kb_cog, kb_enabled=False)", self.src)          # panel nuevo: killboard deshabilitado
        self.assertIn("StatsPanelView(self, kb_enabled=answer == 1)", self.kb)       # al cerrar con «sí» se habilita

    def test_cta_sin_compos_de_content(self):
        self.assertIn('if comp.get("content"):\n        return await interaction.response.send_message(f"**{comp[\'name\']}** es una composición de content', self.src)
        self.assertIn('cta_command.autocomplete("nombre")(cta_only_name_autocomplete)', self.src)

    def test_hilo_huerfano(self):
        pub = self.src.split("async def cta_publish(", 1)[1].split("\ndef ", 1)[0]
        self.assertIn("await thread.delete()", pub)

    def test_anotarse_eligiendo(self):
        self.assertIn("No quedás anotado hasta que elijas.", self.src)
        self.assertIn("async def cta_bomb_join_first_ask(", self.src)
        self.assertIn("signup={\"message\": message", self.src)


    def test_panel_bomb_por_rol(self):
        f = self.src.split("def cta_bomb_group_specs(", 1)[1].split("\ndef ", 1)[0]
        self.assertIn('g.get("role_id") in roles_of.get(u, set())', f)       # con el rol de la bomb no va a «Sin bomb»


if __name__ == "__main__":
    unittest.main()
