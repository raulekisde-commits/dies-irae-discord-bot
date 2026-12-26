"""/gastos: formulario, revisión del Council, pago con monto editable y rechazo con motivo."""
import os, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
from test_give_deposits import DiscordBase, run, GUILD_ID  # noqa: E402
import discord  # noqa: E402
import botsettings as bs  # noqa: E402
import economy_db as eco  # noqa: E402
import gastos as gs  # noqa: E402
import gastos_db as gdb  # noqa: E402
import guildshop  # noqa: E402
from permisos import MIEMBRO_ROLE_ID, STAFF_ROLE_ID  # noqa: E402

REVIEW_CH = 778


class Photo:
    def __init__(self, ctype="image/png", size=10):
        self.content_type, self.size = ctype, size

    async def to_file(self, filename=None):
        return discord.File(None, filename=filename)


class GastosTests(DiscordBase):
    def setUp(self):
        super().setUp()
        bs.configure(self.db)
        self.review = discord.TextChannel(REVIEW_CH, self.guild, "gastos")
        self.guild._channels[REVIEW_CH] = self.bot.channels[REVIEW_CH] = self.review
        self.stf = discord.Member(7200, "Stf", roles=[discord.Role(STAFF_ROLE_ID, "Staff", self.guild)], guild=self.guild)
        self.guild.members.append(self.stf)
        self.alice.roles.append(discord.Role(MIEMBRO_ROLE_ID, "Miembro", self.guild))
        self.dms = []
        self.closed = False

        async def dm(content=None, **kw):
            if self.closed:
                raise discord.Forbidden()
            self.dms.append(content)
        self.alice.send = dm
        self.bot.get_user = lambda uid: self.alice if uid == self.alice.id else None
        self.cog = run(gs.setup_gastos(self.bot, self.db, GUILD_ID))
        self.shop = guildshop.GuildShopCog(self.bot, self.db, GUILD_ID)

    def canal(self, who):
        i = self.inter(who); run(self.shop.canal_gastos.callback(self.shop, i, self.review)); return i

    def open(self, who):
        i = self.inter(who); run(self.cog.gastos_cmd.callback(self.cog, i)); return i

    def load(self, monto="500k", tab="Pociones", lugar="ho", foto=None):
        m = self.open(self.alice).modals[-1]
        m.monto.value, m.tab.value, m.lugar.values, m.foto.values = monto, tab, [lugar], foto if isinstance(foto, list) else [foto or Photo()]
        i = self.inter(self.alice); run(m.on_submit(i)); return i

    def press(self, who, ok):
        i = self.inter(who, self.review, self.review.sent[-1]); run(self.cog.on_button(i, ok)); return i

    def submit(self, who, modal):
        i = self.inter(who, self.review, self.review.sent[-1]); run(modal.on_submit(i)); return i

    def fields(self):
        return {f[0]: f[1] for f in self.review.sent[-1].embeds[0].fields}

    def test_canal_y_permisos(self):
        self.assertIn("/canal gastos", self.open(self.alice).text)
        self.assertIn("Council", self.canal(self.alice).text)
        self.assertEqual(bs.get("gastos"), 0)
        self.canal(self.council)
        self.assertEqual(bs.get("gastos"), REVIEW_CH)
        self.assertIn("miembros", self.open(self.outsider).text)
        self.assertEqual(len(self.open(self.alice).modals), 1)

    def test_datos_invalidos_no_publican(self):
        self.canal(self.council); n = len(self.review.sent)
        self.assertIn("❌", self.load(monto="mucho").text)
        self.assertIn("imágenes", self.load(foto=[Photo(), Photo("video/mp4")]).text)
        self.assertIn("tab", self.load(tab="  ").text)
        self.assertEqual(len(self.review.sent), n)

    def test_varias_fotos(self):
        self.canal(self.council)
        self.assertEqual(self.open(self.alice).modals[-1].foto.max_values, 10)
        files, send = [], self.review.send

        async def spy(*a, **kw):
            files.extend(kw["files"]); return await send(*a, **kw)
        self.review.send = spy
        self.assertIn("enviado", self.load(foto=[Photo(), Photo("image/jpeg"), Photo()]).text)
        self.assertEqual(gdb.by_message(self.db, self.review.sent[-1].id)["photo"], "compra1.png,compra2.jpg,compra3.png")
        self.assertEqual([f.filename for f in files], ["compra1.png", "compra2.jpg", "compra3.png"])

    def test_aprobar_con_el_monto_puesto(self):
        self.canal(self.council)
        self.assertIn("enviado", self.load().text)
        f = self.fields()
        self.assertEqual((f["Monto"], f["Lugar"], f["Tab"]), ("500,000 Wuju Coins", "HO", "Pociones"))
        for who in (self.stf, self.alice):                                   # ni el Staff
            i = self.press(who, True); self.assertIn("Solo el Council", i.text); self.assertEqual(i.modals, [])
        m = self.press(self.council, True).modals[-1]
        self.assertEqual(m.monto.default, "500,000")
        m.monto.value = m.monto.default
        self.assertIn("pagado", self.submit(self.council, m).text)
        self.assertEqual(self.bal(self.alice), 500000)
        self.assertIn("aprobado", self.dms[-1])
        self.assertIn("ya estaba aprobado", self.submit(self.council, m).text)     # dos del Council a la vez: se paga una sola vez
        self.assertIn("ya estaba aprobado", self.press(self.council, False).text)
        self.assertEqual(self.bal(self.alice), 500000)
        self.assertEqual(eco.get_history(self.db, self.alice.id)[0].label, "Gasto devuelto")

    def test_aprobar_con_otro_monto(self):
        self.canal(self.council); self.load(lugar="city")
        m = self.press(self.council, True).modals[-1]
        m.monto.value = "nada"
        self.assertIn("sigue pendiente", self.submit(self.council, m).text)
        m.monto.value = "300k"; self.submit(self.council, m)
        self.assertEqual(self.bal(self.alice), 300000)
        g = gdb.by_message(self.db, self.review.sent[-1].id)
        self.assertEqual((g["amount"], g["paid_amount"], g["place"], g["status"]), (500000, 300000, "city", "approved"))

    def test_rechazar_pide_motivo_y_lo_manda(self):
        self.canal(self.council); self.load()
        self.assertEqual(self.press(self.stf, False).modals, [])
        m = self.press(self.council, False).modals[-1]
        m.motivo.value = "  "
        self.assertIn("motivo", self.submit(self.council, m).text)
        m.motivo.value = "La foto no se ve"; self.submit(self.council, m)
        self.assertIn("La foto no se ve", self.dms[-1])
        self.assertEqual(self.bal(self.alice), 0)
        self.assertEqual(gdb.by_message(self.db, self.review.sent[-1].id)["reject_reason"], "La foto no se ve")

    def test_privados_cerrados_avisa_al_council(self):
        self.canal(self.council); self.load(); self.closed = True
        m = self.press(self.council, False).modals[-1]; m.motivo.value = "No"
        self.assertIn("privado", self.submit(self.council, m).text)


if __name__ == "__main__":
    unittest.main()
