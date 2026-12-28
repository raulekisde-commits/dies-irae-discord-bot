import asyncio, json, os, sys, unittest
from datetime import datetime, timedelta, timezone
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
from test_give_deposits import DiscordBase, run, GUILD_ID  # noqa: E402
import discord  # noqa: E402
import bombs_db as bdb  # noqa: E402
import compoweb  # noqa: E402
import economy_db as eco  # noqa: E402
import regear as rg  # noqa: E402
import regear_db as rdb  # noqa: E402
from dbutil import connect  # noqa: E402
from permisos import STAFF_ROLE_ID  # noqa: E402

REVIEW_CH = 777
BUILDS = {"smogg-hoja-v2": {"name": "Hoja", "playstyle": "dps"}, "smogg-sagrado-v1": {"name": "Sagrado", "playstyle": "healer"}}
PARSED = {"title": "Castillo", "builds": BUILDS, "weapons": {}, "parties": [
    {"title": "P1", "pid": "p_uno", "ids": ["x1", "x2"], "slots": [["smogg-sagrado-v1"], ["smogg-sagrado-v1", "smogg-hoja-v2"]]},
    {"title": "P2", "pid": "p_dos", "ids": ["x3"], "slots": [["smogg-hoja-v2"]]}]}
SNAP = {"slots": [{"party_no": 1, "position_no": 1, "role_name": "Healer", "role_ids": []}, {"party_no": 1, "position_no": 2, "role_name": "Flex", "role_ids": []},
                  {"party_no": 2, "position_no": 1, "role_name": "DPS", "role_ids": []}]}
CTA_SQL = """
CREATE TABLE cta_runs(id INTEGER PRIMARY KEY, guild_id INTEGER, composition_id INTEGER, composition_name TEXT, snapshot_json TEXT, title TEXT,
  created_at TEXT, kind TEXT, final_state TEXT, final_at TEXT);
CREATE TABLE cta_signups(cta_id INTEGER, user_id INTEGER, slot_key TEXT, chosen_option TEXT);
CREATE TABLE cta_positions(cta_id INTEGER, user_id INTEGER, slot_key TEXT, role_id INTEGER, role_name TEXT, late INTEGER);
CREATE TABLE cta_bombs(cta_id INTEGER, user_id INTEGER, bomb_id INTEGER);
"""


class Photo:
    def __init__(self, ctype="image/png", size=10):
        self.content_type, self.size = ctype, size

    async def to_file(self, filename=None):
        return discord.File(None, filename=filename)


class RegearTests(DiscordBase):
    def setUp(self):
        super().setUp()
        self.review = discord.TextChannel(REVIEW_CH, self.guild, "revision")
        self.guild._channels[REVIEW_CH] = self.bot.channels[REVIEW_CH] = self.review
        staff = discord.Role(STAFF_ROLE_ID, "Staff", self.guild)
        self.stf = discord.Member(7200, "Stf", roles=[staff], guild=self.guild)
        self.guild.members.append(self.stf)
        conn = connect(self.db); conn.executescript(CTA_SQL); conn.close()
        compoweb.init_schema(self.db); bdb.init_schema(self.db); rdb.init_schema(self.db)
        compoweb.save_link(self.db, 5, "smogg:TOKENTOKENTOKENTOKEN", "x"); compoweb.save_parsed(self.db, 5, PARSED)
        self.web = {"rules": [], "builds": [{"id": "hoja", "name": "Hoja"}, {"id": "sagrado", "name": "Sagrado"}],
                    "comps": [{"id": "c1", "name": "Castillo", "token": "TOKENTOKENTOKENTOKEN",
                               "parties": [{"id": "p_uno", "name": "P1", "slots": ["x1", "x2"]}, {"id": "p_dos", "name": "P2", "slots": ["x3"]}]}]}
        self.posts = []
        for p in (mock.patch.object(compoweb, "_smogg_post", self.post), mock.patch.object(rg.ctaweb, "bot_key", lambda db: "clave"),
                  mock.patch.object(compoweb, "fetch_build_any_age", lambda db, bid: {}), mock.patch.dict(sys.modules, {"buildcard": mock.Mock(render_async=self.render)})):
            p.start(); self.addCleanup(p.stop)
        self.cog = run(rg.setup_regear(self.bot, self.db, GUILD_ID))

    async def render(self, data, title):
        return b"png"

    def post(self, fn, body):
        self.posts.append((fn, body))
        if fn == "bot_regear_get":
            return json.loads(json.dumps(self.web))
        self.web["rules"] = [r for r in self.web["rules"] if (r["kind"], r["ref"]) != (body["p_kind"], body["p_ref"])]
        if body["p_amount"]:
            self.web["rules"].append({"kind": body["p_kind"], "ref": body["p_ref"], "amount": body["p_amount"]})
        return {"ok": True}

    def rule(self, kind, ref, amount):
        self.web["rules"].append({"kind": kind, "ref": ref, "amount": amount})

    def sql(self, q, *a):
        conn = connect(self.db); conn.execute(q, a); conn.close()

    def cta(self, cid=1, title="CTA 20 UTC", state="finished", kind="cta", signups=(), bombs=()):
        self.sql("INSERT INTO cta_runs VALUES (?,?,5,'Castillo',?,?,'2026-12-26T20:00:00+00:00',?,?,?)", cid, GUILD_ID, json.dumps(SNAP), title, kind, state, f"2026-12-25T21:0{cid}:00")
        for who, key, opt in signups:
            self.sql("INSERT INTO cta_signups VALUES (?,?,?,?)", cid, who.id, key, opt)
            self.sql("INSERT INTO cta_positions VALUES (?,?,?,NULL,'x',0)", cid, who.id, key)
        for who, bid in bombs:
            self.sql("INSERT INTO cta_bombs VALUES (?,?,?)", cid, who.id, bid)

    def publish(self):
        """Elige los canales y cierra las CTA cargadas."""
        i = self.inter(self.council); run(self.cog.configure(i, self.review))
        for cid in range(1, 10):
            run(self.cog.load_cta(cid))
        return i

    def expire(self, cta_id, minutes=1):
        self.sql("UPDATE regear_panels SET expires_at=? WHERE cta_id=?", (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat(), cta_id)

    def panel(self, n=-1):
        e = self.panelch.sent[n].embeds[0]
        return "\n".join([e.title or ""] + [f"{f[0]}\n{f[1]}" for f in e.fields])

    def ask(self, who, n=-1, wait=True):
        if wait:
            self.cog._cooldown.clear(); self.cog._web_check = -1e9            # como si hubiera pasado la espera
        i = self.inter(who, self.panelch, self.panelch.sent[n]); run(self.cog.on_ask(i)); return i

    def photo(self, who, cta_id=1, ph=None, build=None):
        i = self.inter(who); run(self.cog.on_photo(i, cta_id, [ph or Photo()], build)); return i

    def decide(self, who, ok, msg=None, monto=None, razon="No se ve la muerte"):
        i = self.inter(who, self.review, msg or self.review.sent[-1])
        run(self.cog.on_review(i, ok))
        if not i.modals:
            return i
        modal = i.modals[-1]
        if ok:
            modal.monto.value = modal.monto.default if monto is None else monto     # el monto viene puesto
        else:
            modal.razon.value = razon
        i = self.inter(who, self.review, i.message); run(modal.on_submit(i)); return i

    # ---------- panel ----------
    def test_un_panel_por_cta_cerrada(self):
        self.rule("build", "hoja", 500000)
        self.cta(1); self.cta(2, "Cancelada", state="cancelled"); self.cta(3, "Content", kind="content"); self.cta(4, "Abierta", state=None)
        i = self.inter(self.alice); run(self.cog.configure(i, self.review)); self.assertIn("Council", i.text)
        self.publish()
        self.assertEqual(len(self.panelch.sent), 1)
        t = self.panel()
        self.assertIn("CTA 20 UTC", t); self.assertIn("<t:1798315200:f>", t)
        self.assertIn("Hoja (P1-2): **500,000**", t); self.assertIn("Hoja (P2-1): **500,000**", t); self.assertNotIn("Sagrado", t)
        self.cta(5, "CTA nueva"); run(self.cog.load_cta(5)); run(self.cog.load_cta(5))
        self.assertEqual(len(self.panelch.sent), 2)                           # otro abajo, y uno solo por CTA
        self.assertIn("CTA nueva", self.panel()); self.assertIn("CTA 20 UTC", self.panel(0))
        self.call("cmd_build", self.stf, "hoja", "7")
        self.assertIn("**7**", self.panel(0)); self.assertIn("**7**", self.panel(1))     # la lista se actualiza en los dos

    def test_el_panel_dura_una_hora(self):
        self.rule("slot", "x3", 5); self.cta(1, signups=[(self.alice, "2:1", None), (self.bob, "2:1", None)]); self.cta(2, "Otra"); self.publish()
        left = datetime.fromisoformat(rdb.panel_of(self.db, 1)["expires_at"]) - datetime.now(timezone.utc)
        self.assertTrue(timedelta(minutes=59) < left <= timedelta(hours=1))
        run(self.cog.close_expired()); self.assertFalse(self.panelch.sent[0].deleted)
        self.expire(1)
        self.assertIn("ya cerró", self.ask(self.alice, 0).text)
        run(self.cog.close_expired())
        self.assertEqual([m.deleted for m in self.panelch.sent], [True, False])
        self.assertIn("Pedido enviado", self.photo(self.alice).text)          # ya tenía el formulario abierto
        self.expire(1, 11)
        self.assertIn("ya cerró", self.photo(self.bob).text)
        self.assertNotIn("volver", self.decide(self.stf, False).text)         # rechazado con el panel cerrado
        run(self.cog.load_cta(1)); self.assertEqual(len(self.panelch.sent), 2)

    def test_se_va_el_panel_fijo_de_antes(self):
        old = run(self.panelch.send("panel fijo"))
        self.sql("INSERT INTO regear_config VALUES (?,?,?,?)", GUILD_ID, self.panelch.id, old.id, REVIEW_CH)
        run(self.cog.close_expired()); self.assertTrue(old.deleted)
        self.assertIsNone(rdb.get_config(self.db, GUILD_ID)["panel_message_id"])
        self.cta(1); run(self.cog.load_cta(1)); self.assertEqual(len(self.panelch.sent), 2)     # sigue en el mismo canal sin reconfigurar

    def test_configurar_recien_cerrada(self):
        self.cta(1); now = datetime.now(timezone.utc)
        self.sql("UPDATE cta_runs SET final_at=?", (now - timedelta(minutes=90)).isoformat())
        run(self.cog.configure(self.inter(self.council), self.review)); self.assertEqual(len(self.panelch.sent), 0)
        self.sql("UPDATE cta_runs SET final_at=?", (now - timedelta(minutes=5)).isoformat())
        run(self.cog.configure(self.inter(self.council), self.review)); self.assertEqual(len(self.panelch.sent), 1)

    def test_spam_del_boton(self):
        self.rule("slot", "x3", 5); self.cta(signups=[(self.alice, "2:1", None), (self.bob, "1:1", None)]); self.publish()
        for who in (self.outsider, self.bob):
            self.assertIn("❌", self.ask(who).text)
            posts = len(self.posts)
            with mock.patch.object(self.cog, "run", side_effect=AssertionError("consultó la base")):
                for _ in range(50):
                    i = self.ask(who, wait=False)
                    self.assertTrue(i.response.done); self.assertEqual(i.text, "")
            self.assertEqual(len(self.posts), posts)
        self.assertEqual(len(self.ask(self.alice, wait=False).modals), 1)     # a los demás no les afecta
        self.cog._cooldown.clear(); posts = len(self.posts)
        self.assertIn("no tiene regear", self.ask(self.bob, wait=False).text)
        self.assertEqual(len(self.posts), posts)                              # la web se relee una vez cada COOLDOWN entre todos

        async def juntos():
            its = [self.inter(self.bob, self.panelch, self.panelch.sent[-1]) for _ in range(20)]
            await asyncio.gather(*(self.cog.on_ask(i) for i in its)); return its
        self.cog._cooldown.clear()
        self.assertEqual(sum(bool(i.text) for i in run(juntos())), 1)

    def test_precedencia_y_opcion_elegida(self):
        cta = {"token": "T", "slots": rdb.cta_slots(SNAP, PARSED)}
        amt = lambda rules, key, opt=None: (rdb.resolve_slot({"rules": [{"kind": k, "ref": r, "amount": a} for k, r, a in rules]}, cta, key, opt) or {}).get("amount")
        all_ = [("build", "hoja", 1), ("party", "p_uno", 2), ("slot", "x2", 3)]
        self.assertEqual([amt(all_, k) for k in ("1:1", "1:2", "2:1")], [2, 3, 1])
        self.assertEqual(amt(all_[:1], "1:2"), 1)                             # segunda opción del puesto
        self.assertEqual(amt(all_[:1], "1:2", "Hoja"), 1)
        self.assertIsNone(amt(all_[:1], "1:2", "Sagrado"))                    # eligió la que no está aprobada
        self.assertIsNone(amt(all_[:1], "9:9"))

    def test_compo_compartida_antes_sin_ids(self):
        old = json.loads(json.dumps(PARSED))
        for p in old["parties"]:
            p.pop("pid"); p.pop("ids")
        cta = {"token": "TOKENTOKENTOKENTOKEN", "slots": rdb.cta_slots(SNAP, old)}
        self.rule("slot", "x3", 7); self.rule("party", "p_uno", 8)
        self.assertEqual([rdb.resolve_slot(self.web, cta, k)["amount"] for k in ("1:2", "2:1")], [8, 7])

    # ---------- pedido ----------
    def test_flujo_completo(self):
        self.rule("build", "hoja", 500000)
        self.cta(signups=[(self.alice, "2:1", None), (self.bob, "1:1", None)]); self.publish()
        self.assertIn("No estabas anotado", self.ask(self.outsider).text)
        self.assertIn("no tiene regear aprobado", self.ask(self.bob).text)
        self.assertEqual(len(self.ask(self.alice).modals), 1)
        self.assertIn("imagen", self.photo(self.alice, ph=Photo("video/mp4")).text)
        self.assertIn("Pedido enviado", self.photo(self.alice).text)
        msg = self.review.sent[-1]
        self.assertEqual(len(msg.embeds), 2)                                  # la muerte y la build
        self.assertIn("ya pediste", self.ask(self.alice).text.lower())
        self.assertIn("Ya pediste", self.photo(self.alice).text)
        self.assertEqual(len(self.review.sent), 1)
        self.assertIn("Solo el Staff", self.decide(self.alice, True).text)
        self.assertEqual(self.bal(self.alice), 0)
        self.assertIn("pagado", self.decide(self.stf, True).text)
        self.assertEqual(self.bal(self.alice), 500000)
        self.assertIn(f"Aprobado por <@{self.stf.id}>", msg.embeds[0].description); self.assertIsNone(msg.view)
        self.assertIn("ya estaba aprobado", self.decide(self.stf, True, msg).text)
        self.assertEqual(self.bal(self.alice), 500000)                        # no paga dos veces
        self.assertEqual(eco.get_history(self.db, self.alice.id)[0].label, "Regear")
        self.assertIn("ya fue aprobado", self.ask(self.alice).text)

    def test_rechazado_puede_pedir_de_nuevo(self):
        self.rule("party", "p_dos", 10); self.cta(signups=[(self.alice, "2:1", None)]); self.publish()
        self.photo(self.alice)
        dms = []
        async def dm(text): dms.append(text)
        self.alice.send = dm; self.cog.bot.get_user = lambda uid: self.alice
        self.assertIn("Solo el Staff", self.decide(self.alice, False).text)
        self.assertIn("sigue pendiente", self.decide(self.stf, False, razon="  ").text)
        self.assertEqual(dms, [])
        self.assertNotIn("No pude avisarle", self.decide(self.stf, False).text)
        self.assertIn("No se ve la muerte", dms[0])
        e = self.review.sent[-1].embeds[0]
        self.assertIn("Rechazado por", e.description)
        self.assertEqual(dict((f[0], f[1]) for f in e.fields)["Razón"], "No se ve la muerte")
        self.assertEqual(self.bal(self.alice), 0)
        self.assertEqual(len(self.ask(self.alice).modals), 1)
        self.photo(self.alice); self.decide(self.stf, True)
        self.assertEqual(self.bal(self.alice), 10)

    def test_staff_cambia_el_monto(self):
        self.rule("slot", "x3", 500000); self.cta(signups=[(self.alice, "2:1", None)]); self.publish(); self.photo(self.alice)
        msg = self.review.sent[-1]
        self.assertIn("sigue pendiente", self.decide(self.stf, True, monto="nada").text)
        self.assertEqual(self.bal(self.alice), 0)
        self.assertIn("300,000", self.decide(self.stf, True, monto="300k").text)
        self.assertEqual(self.bal(self.alice), 300000)
        monto = dict((f[0], f[1]) for f in msg.embeds[0].fields)["Monto"]
        self.assertIn("300,000", monto); self.assertIn("en la lista: 500,000", monto)
        self.assertEqual(self.web["rules"][0]["amount"], 500000)              # la lista no cambia

    def test_bomb_sin_build(self):
        b = bdb.create_bomb(self.db, GUILD_ID, "Norte", 9101, self.bob.id, 1); bdb.add_member(self.db, b["id"], self.alice.id, 1)
        self.rule("bomb", str(b["id"]), 700); self.cta(bombs=[(self.alice, None), (self.bob, None)]); self.publish()
        self.assertIn("Norte: **700**", self.panel())
        self.assertIn("bomb no tiene regear", self.ask(self.bob).text)
        self.photo(self.alice)
        self.assertEqual(len(self.review.sent[-1].embeds), 1)
        self.decide(self.stf, True); self.assertEqual(self.bal(self.alice), 700)

    def test_bomb_elige_build(self):
        b = bdb.create_bomb(self.db, GUILD_ID, "Norte", 9101, self.bob.id, 1); bdb.add_member(self.db, b["id"], self.alice.id, 1)
        self.web["bomb_builds"] = [{"id": f"b{n}", "name": f"Bomba {n}", "data": {"build": {"n": n}}} for n in range(30)]
        self.rule("bomb", str(b["id"]), 700); self.rule("slot", "x3", 5)
        self.cta(signups=[(self.stf, "2:1", None)], bombs=[(self.alice, None)]); self.publish()
        self.assertIsNone(self.ask(self.stf).modals[0].build)                 # los slots de la compo no eligen
        modal = self.ask(self.alice).modals[0]
        self.assertEqual(len(modal.build.options), 25)
        self.assertIn("Elegí la build", self.photo(self.alice).text); self.assertIn("Elegí la build", self.photo(self.alice, build="otra").text)
        drawn = []
        async def render(data, title): drawn.append((data, title)); return b"png"
        with mock.patch.dict(sys.modules, {"buildcard": mock.Mock(render_async=render)}):
            modal.build.values, modal.upload.values = ["b3"], [Photo()]
            i = self.inter(self.alice); run(modal.on_submit(i)); self.assertIn("Bomb Norte · Bomba 3", i.text)
        self.assertEqual(drawn, [({"build": {"n": 3}}, "Bomba 3")])
        self.assertEqual(len(self.review.sent[-1].embeds), 2)
        self.assertEqual(rdb.totals(self.db), {})                             # pendiente: todavía no cuenta
        self.decide(self.stf, True, monto="650"); self.assertEqual(rdb.totals(self.db), {self.alice.id: (1, 650)})

    def test_aprobado_recien_en_la_web(self):
        self.cta(signups=[(self.alice, "2:1", None)]); self.publish()
        self.rule("slot", "x3", 5)
        self.assertIn("de nuevo", self.ask(self.alice).text)
        self.assertEqual(len(self.ask(self.alice).modals), 1)

    def test_falla_al_publicar_libera_el_pedido(self):
        self.rule("slot", "x3", 5); self.cta(signups=[(self.alice, "2:1", None)]); self.publish()
        self.review.fail_send = True
        self.assertIn("No pude mandar", self.photo(self.alice).text)
        self.review.fail_send = False
        self.assertIn("Pedido enviado", self.photo(self.alice).text)

    def test_dos_cta_seguidas(self):
        self.rule("slot", "x3", 5)
        self.cta(1, signups=[(self.alice, "2:1", None)]); self.cta(2, "Otra", signups=[(self.bob, "2:1", None)]); self.publish()
        self.assertIn("No estabas anotado", self.ask(self.alice, 1).text)
        self.assertEqual(self.ask(self.alice, 0).modals[0].cta_id, 1)
        self.assertEqual(self.ask(self.bob, 1).modals[0].cta_id, 2)
        self.assertIn("Pedido enviado", self.photo(self.alice, 1).text)
        self.assertIn("Pedido enviado", self.photo(self.bob, 2).text)

    # ---------- comandos ----------
    def call(self, cmd, who, *a):
        i = self.inter(who); run(getattr(self.cog, cmd).callback(self.cog, i, *a)); return i

    def test_comandos(self):
        self.publish()
        self.assertIn("Solo el Staff", self.call("cmd_build", self.alice, "hoja", "1").text)
        self.assertIn("500,000", self.call("cmd_build", self.stf, "Hoja", "500k").text)
        self.assertIn("P2", self.call("cmd_party", self.stf, "c1", 2, "1.5m").text)
        self.assertIn("P1-2", self.call("cmd_slot", self.stf, "castillo", 1, 2, "100").text)
        self.assertIn("no tiene la posición", self.call("cmd_slot", self.stf, "c1", 1, 9, "100").text)
        self.assertIn("❌", self.call("cmd_build", self.stf, "hoja", "nada").text)
        self.assertEqual({(r["kind"], r["ref"], r["amount"]) for r in self.web["rules"]}, {("build", "hoja", 500000), ("party", "p_dos", 1500000), ("slot", "x2", 100)})
        i = self.call("cmd_lista", self.stf)
        self.assertEqual([f[0] for f in i.response.sent[-1][1]["embed"].fields], ["Builds", "Parties", "Slots"])
        self.call("cmd_quitar", self.stf, "build:hoja")
        self.assertNotIn("build", {r["kind"] for r in self.web["rules"]})

    def test_falta_la_migracion(self):
        exc = compoweb.WebError("x"); exc.status, exc.code, exc.detail = 404, "PGRST202", ""
        with mock.patch.object(compoweb, "_smogg_post", side_effect=exc):
            self.assertIn("migracion_regear_v46", self.call("cmd_lista", self.stf).text)
            self.assertIn("migracion_regear_v46", self.publish().text)


if __name__ == "__main__":
    unittest.main()
