import os, sys, unittest
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import webaccess as wa  # noqa: E402
import compoweb  # noqa: E402

KEY = "k" * 20


class WebAccessTests(unittest.TestCase):
    def test_habilitar(self):
        with mock.patch.object(compoweb, "_smogg_post", return_value={"ok": True}) as post:
            wa.enable(KEY, 123456789012345678, "staff", "  Wuju ", 42)
        post.assert_called_once_with("bot_web_access", {"p_key": KEY, "p_action": "add", "p_discord_id": "123456789012345678",
                                                        "p_role": "staff", "p_name": "Wuju", "p_actor": "42"})

    def test_rol_por_defecto_y_sin_nombre(self):
        with mock.patch.object(compoweb, "_smogg_post", return_value={}) as post:
            wa.enable(KEY, 5555555, "miembro", "", 1)
        self.assertEqual(post.call_args[0][1]["p_role"], "member")
        self.assertNotIn("p_name", post.call_args[0][1])
        with self.assertRaises(ValueError):
            wa.enable(KEY, 5555555, "admin", "", 1)

    def test_quitar_y_lista(self):
        with mock.patch.object(compoweb, "_smogg_post", return_value={"ok": False}) as post:
            self.assertEqual(wa.disable(KEY, 5555555), {"ok": False})
        post.assert_called_once_with("bot_web_access", {"p_key": KEY, "p_action": "remove", "p_discord_id": "5555555"})
        with mock.patch.object(compoweb, "_smogg_post", return_value=None):
            self.assertEqual(wa.listing(KEY), [])

    def test_sin_clave(self):
        with self.assertRaises(compoweb.WebError):
            wa.listing("")

    def test_formato(self):
        self.assertIn("Todavía no hay", wa.format_list([]))
        txt = wa.format_list([{"discord_id": "1", "role": "member", "name": "a_b"}, {"discord_id": "2", "role": "staff", "name": None}])
        self.assertLess(txt.index("Staff"), txt.index("Miembro"))
        self.assertIn("<@2>", txt); self.assertIn("(a\\_b)", txt)


class ErroresDeSupabaseTests(unittest.TestCase):
    def _http(self, status, body):
        import io, urllib.error
        return urllib.error.HTTPError("https://x/rest/v1/rpc/bot_web_access", status, "err", {}, io.BytesIO(body.encode()))

    def _run(self, status, body):
        with mock.patch.object(compoweb, "smogg_config", return_value=("https://x", "sb_publishable_x")), \
             mock.patch("urllib.request.urlopen", side_effect=self._http(status, body)):
            with self.assertRaises(compoweb.WebError) as cm:
                wa.enable(KEY, 123456789, "staff", "Ana", 987654321)
        return str(cm.exception)

    def test_falta_la_migracion(self):
        msg = self._run(404, '{"code":"PGRST202","message":"Could not find the function public.bot_web_access"}')
        self.assertIn("migracion_login_discord_v17.sql", msg); self.assertIn("HTTP 404", msg)

    def test_clave_invalida(self):
        msg = self._run(403, '{"code":"42501","message":"clave del bot inválida"}')
        self.assertIn("bot_keys", msg)

    def test_otro_error_muestra_el_motivo(self):
        msg = self._run(400, '{"code":"P0001","message":"discord_id inválido"}')
        self.assertIn("discord_id inválido", msg)


if __name__ == "__main__":
    unittest.main()
