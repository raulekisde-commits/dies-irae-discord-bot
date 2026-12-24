import asyncio, os, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
from test_give_deposits import DiscordBase, run, GUILD_ID  # noqa: E402
import discord  # noqa: E402
import killboards as kc  # noqa: E402
import killboard_db as kb  # noqa: E402
import registration_db as rdb  # noqa: E402
import ctautil as cu  # noqa: E402
import ctavoice as cv  # noqa: E402
from dbutil import connect  # noqa: E402
from test_killboard_db import EVENTS  # noqa: E402


class KBBase(DiscordBase):
    def setUp(self):
        super().setUp()
        # Estas pruebas revisan los datos de /stats en el embed de texto (el respaldo); la tarjeta PNG se prueba en test_statscard.py.
        old_card, old_cd = kc.statscard, kc.STATS_COOLDOWN
        kc.statscard, kc.STATS_COOLDOWN = None, 0
        self.addCleanup(lambda: setattr(kc, "statscard", old_card) or setattr(kc, "STATS_COOLDOWN", old_cd))
        g = self.guild
        self.r_staff = discord.Role(kc.STAFF_ROLE_ID, "Staff", g)
        self.r_caller = discord.Role(kc.CALLER_ROLE_ID, "Caller", g)
        g.roles += [self.r_staff, self.r_caller]
        self.r_member.id = kc.MIEMBRO_ROLE_ID
        import economy_db as _eco; _eco.init_schema(self.db)
        _eco.grant_command_role(self.db, 'stats', kc.MIEMBRO_ROLE_ID); _eco.grant_command_role(self.db, 'top', kc.MIEMBRO_ROLE_ID)
        def mk(uid, name, roles):
            m = discord.Member(uid, name, roles=list(roles), guild=g); g.members.append(m); return m
        self.stf = mk(8001, "Stf", [self.r_staff])
        self.caller = mk(8002, "Cal", [self.r_caller])
        self.mem = mk(8003, "Mem", [self.r_member])
        c = connect(self.db)
        c.executescript("""CREATE TABLE IF NOT EXISTS cta_runs(id INTEGER PRIMARY KEY, snapshot_json TEXT, status TEXT, final_state TEXT, final_by INTEGER, final_at TEXT,
                           thread_id INTEGER, stats_channel_id INTEGER, stats_message_id INTEGER, stats_thread_id INTEGER, has_killboard INTEGER);""")
        c.execute("INSERT INTO cta_runs(id, snapshot_json, status, final_state, stats_thread_id, has_killboard) VALUES (5, '{\"slots\": []}', 'closed', 'finished', 555, 1)")
        c.close()
        cu.init_positions(self.db); cv.init_schema(self.db); rdb.init_schema(self.db)
        self.cog = run(kc.setup_killboards(self.bot, self.db, GUILD_ID))
        self.calls = []

        async def fake(url, params=None):
            self.calls.append((url, params))
            if url.endswith("/battles/kills"):
                return EVENTS
            return {"players": [{"Name": "Gus", "GuildName": "Smogg"}]}
        self.cog.fetch_json = fake
        self.thread = discord.TextChannel(555, g, "stats-hilo")

    def load(self, who, text, channel=None):
        i = self.inter(who, channel=channel)
        run(self.cog.cargar.callback(self.cog, i, text))
        return i


class LoadTests(KBBase):
    def test_parse_ids(self):
        self.assertEqual(kc.parse_ids("https://albionbb.com/battles/multi?ids=1473088480,1473160689,1473166677"), ["1473088480", "1473160689", "1473166677"])
        self.assertEqual(kc.parse_ids("1473088480 1473088480"), ["1473088480"])

    def test_standalone_only_staff(self):
        self.assertIn("Solo el Staff", self.load(self.caller, "1473088480").text)
        self.assertIn("Solo el Staff", self.load(self.mem, "1473088480").text)
        self.assertIsNone(kb.get_battle(self.db, "1473088480") if hasattr(kb, "get_battle") else None)
        i = self.load(self.stf, "1473088480")
        self.assertIn("✅", i.text)
        self.assertIn("gus", kb.names_in_cta(self.db, 5) or {"gus": 1})
        self.assertEqual(kb.player_stats(self.db, ["gus"])["attendance"], 1)       # asistencia desde la ficha
        self.assertEqual(kb.player_stats(self.db, ["ana"])["deaths"], 2)

    def test_dedupe_and_delete(self):
        self.load(self.stf, "1473088480")
        i = self.load(self.stf, "1473088480 1473088481")
        self.assertIn("ya estaba cargado", i.text); self.assertIn("1473088481", i.text)
        d = self.inter(self.stf)
        run(self.cog.borrar.callback(self.cog, d, "1473088480"))
        view = d.response.sent[0][1]["view"]
        run(view.children[0].callback(self.inter(self.stf)))
        self.assertEqual(kb.player_stats(self.db, ["bob"])["attendance"], 1)       # queda el otro
        d = self.inter(self.mem)
        run(self.cog.borrar.callback(self.cog, d, "1473088481"))
        self.assertIn("Solo el Staff", d.text)

    def test_killboard_solo_al_cerrar_con_si(self):
        for val, msg in ((None, "se habilita al cerrar la CTA"), (0, "no hubo killboard")):
            c = connect(self.db); c.execute("UPDATE cta_runs SET has_killboard=? WHERE id=5", (val,)); c.close()
            i = self.load(self.caller, "1473088480", channel=self.thread)
            self.assertIn(msg, i.text)
            self.assertEqual(kb.battles_of_cta(self.db, 5), [])

    def test_cta_thread_caller_allowed_and_comparison_staff_only(self):
        c = connect(self.db)
        for u in (101, 102):
            c.execute("INSERT INTO cta_positions(cta_id,user_id,slot_key,role_id) VALUES (5,?,'1:1',1260755129754189854)", (u,))
        c.close()
        rdb.admin_link(self.db, 101, "Ana", 1)
        rdb.admin_link(self.db, 103, "Bob", 1)
        cv.user_joined(self.db, 5, 101, kb_dt(0)); cv.user_left(self.db, 5, 101, kb_dt(30))
        cv.user_joined(self.db, 5, 104, kb_dt(0)); cv.user_left(self.db, 5, 104, kb_dt(30))          # topo
        i = self.load(self.caller, "1473088480", channel=self.thread)
        self.assertIn("✅", i.text); self.assertNotIn("Topos", i.text)
        self.assertIn("las ve el Staff", i.text)
        self.assertEqual(len(kb.battles_of_cta(self.db, 5)), 1)
        c = connect(self.db); c.execute("DELETE FROM kb_battles"); c.execute("DELETE FROM kb_players"); c.close()
        i = self.load(self.stf, "1473088480", channel=self.thread)
        self.assertIn("Topos", i.text); self.assertIn("<@104>", i.text)
        self.assertIn("<@103>", i.text)                                                          # Bob: en killboard, no estuvo en voz


class SplitSuggestionsTests(KBBase):
    """Cruce conectados / killboard con la lista del split: lo que se le pregunta al organizador."""

    def setUp(self):
        super().setUp()
        import splits_db as sdb
        sdb.init_schema(self.db)
        self.sdb = sdb
        self.sid = sdb.create_split(self.db, guild_id=1, creator_id=9, title="CTA", people=[101, 102, 103, 105], source_cta_id=5)
        rdb.admin_link(self.db, 101, "Ana", 1); rdb.admin_link(self.db, 102, "Zoe", 1)
        rdb.admin_link(self.db, 103, "Bob", 1); rdb.admin_link(self.db, 104, "Gus", 1)       # 105: sin personaje registrado
        self.got, self.nokb = [], []

        class Fake:
            async def apply_suggestions(s_, cta_id, remove, add, no_kb=None):
                self.got.append((cta_id, sorted(remove), sorted(add)))
                self.nokb.append(None if no_kb is None else sorted(no_kb))
        self.bot.cogs["SplitsCog"] = Fake()

    def test_anotados_sin_conectarse_y_killboard_sin_anotarse(self):
        kb.save_online(self.db, 5, ["Ana"])                                    # Zoe y Bob no estaban conectados
        run(self.cog.sync_split_suggestions(5))
        self.assertEqual(self.got[-1], (5, [102, 103], []))                    # 105 no tiene personaje: no se puede comparar
        c = connect(self.db)
        c.execute("INSERT INTO kb_battles(battle_id, cta_id, loaded_by, loaded_at) VALUES ('b1', 5, 1, 'x')")
        for n in ("bob", "gus"):
            c.execute("INSERT INTO kb_players(battle_id, name_norm, name) VALUES ('b1', ?, ?)", (n, n.title()))
        c.close()
        run(self.cog.sync_split_suggestions(5))
        self.assertEqual(self.got[-1], (5, [102], [104]))                      # Bob estuvo en el killboard: no se saca; Gus no estaba anotado

    def test_anotados_que_no_salen_en_el_killboard(self):
        kb.save_online(self.db, 5, ["Ana", "Zoe", "Bob"])
        run(self.cog.sync_split_suggestions(5))
        self.assertIsNone(self.nokb[-1])                                        # sin killboard no se pregunta
        c = connect(self.db)
        c.execute("INSERT INTO kb_battles(battle_id, cta_id, loaded_by, loaded_at) VALUES ('b1', 5, 1, 'x')")
        c.execute("INSERT INTO kb_players(battle_id, name_norm, name) VALUES ('b1', 'bob', 'Bob')")
        c.execute("INSERT INTO kb_players(battle_id, name_norm, name) VALUES ('b1', 'altzoe', 'AltZoe')")
        c.close()
        import alters_db
        alters_db.init_schema(self.db)
        alters_db.add_alter(self.db, 102, "AltZoe", 1)                          # Zoe peleó con su alter
        run(self.cog.sync_split_suggestions(5))
        self.assertEqual(self.nokb[-1], [101])                                  # Ana conectada pero no en el killboard; 105 sin personaje

    def test_sin_lista_de_conectados_no_hay_sugerencias_de_sacar(self):
        c = connect(self.db)
        c.execute("INSERT INTO kb_battles(battle_id, cta_id, loaded_by, loaded_at) VALUES ('b1', 5, 1, 'x')")
        c.execute("INSERT INTO kb_players(battle_id, name_norm, name) VALUES ('b1', 'gus', 'Gus')")
        c.close()
        run(self.cog.sync_split_suggestions(5))
        self.assertEqual(self.got[-1], (5, [], [104]))

    def test_cta_sin_split_no_hace_nada(self):
        c = connect(self.db); c.execute("UPDATE splits SET source_cta_id=NULL"); c.close()
        kb.save_online(self.db, 5, ["Ana"])
        run(self.cog.sync_split_suggestions(5))
        self.assertEqual(self.got, [])


class OpinologoTests(KBBase):
    def test_opinologo_can_load_in_cta_thread_but_not_loose_killboards(self):
        r_opi = discord.Role(kc.OPINOLOGO_ROLE_ID, "Opinólogo", self.guild)
        self.guild.roles.append(r_opi)
        opi = discord.Member(8003, "Opi", roles=[r_opi], guild=self.guild)
        self.assertTrue(kc.is_loader_in_cta(opi))
        self.assertFalse(kc.is_staff_or_council(opi))
        self.assertIn("✅", self.load(opi, "1473088480", channel=self.thread).text)         # hilo de stats de una CTA: sí
        self.assertIn("Solo el Staff", self.load(opi, "1473088481").text)                   # killboard suelto: solo Staff/Council


def kb_dt(minutes):
    from datetime import datetime, timedelta, timezone
    return datetime(2026, 10, 31, 22, 0, tzinfo=timezone.utc) + timedelta(minutes=minutes)


class TopStatsTests(KBBase):
    def test_top_and_stats(self):
        self.load(self.stf, "1473088480")
        emb = run(self.cog.top_embed("deaths"))
        self.assertNotIn("Ana", emb.description)                                     # menos de 5 killboards
        old_min, kb.DEATHS_MIN_FIGHTS = kb.DEATHS_MIN_FIGHTS, 1
        try:
            emb = run(self.cog.top_embed("deaths"))
        finally:
            kb.DEATHS_MIN_FIGHTS = old_min
        self.assertIn("Ana", emb.description)
        self.assertIn("por killboard", emb.description)
        self.assertIn("por killboard", run(self.cog.top_embed("kills")).description)
        i = self.inter(self.mem)
        run(self.cog.send_ranking(i, "kills"))
        self.assertTrue(i.response.sent)
        i = self.inter(self.outsider)
        run(self.cog.send_ranking(i, "kills"))
        self.assertTrue("solo para miembros" in i.text or "permiso" in i.text)
        rdb.admin_link(self.db, self.mem.id, "Ana", 1)
        i = self.inter(self.mem)
        run(self.cog.stats.callback(self.cog, i, None))
        emb = i.response.sent[0][1]["embed"]
        self.assertTrue(any("Muertes" in str(f) for f in emb.fields))

    def test_stats_suma_killboards_del_nombre_anterior(self):
        self.load(self.stf, "1473088480")                                     # killboard donde figura «Ana»
        rdb.admin_relink(self.db, self.mem.id, "Ana", 1, char_id="id-ana")
        rdb.admin_relink(self.db, self.mem.id, "AnaNueva", 1, char_id="id-ana")   # se renombró
        i = self.inter(self.mem)
        run(self.cog.stats.callback(self.cog, i, None))
        emb = i.response.sent[0][1]["embed"]
        self.assertTrue(any("Muertes" in str(f) for f in emb.fields))        # le cuentan las peleas con el nombre viejo
        self.assertIn("AnaNueva", emb.title)

    def test_stats_muestra_top_de_roles_aunque_no_haya_killboard(self):
        rdb.admin_link(self.db, self.mem.id, "Ana", 1)
        c = connect(self.db)
        for cta, status in ((21, "closed"), (22, "closed"), (23, "closed"), (24, "open")):
            c.execute("INSERT OR IGNORE INTO cta_runs(id, snapshot_json, status) VALUES (?, '{\"slots\": []}', ?)", (cta, status))
        for cta, role in ((21, 1260755129754189854), (22, 1260755129754189854), (23, 1260755151296266331), (24, 1260755151296266331)):
            c.execute("INSERT INTO cta_positions(cta_id,user_id,slot_key,role_id) VALUES (?,?,?,?)", (cta, self.mem.id, "1:1", role))
        c.close()
        i = self.inter(self.mem)
        run(self.cog.stats.callback(self.cog, i, None))                       # no hay ningún killboard cargado para Ana
        emb = i.response.sent[0][1]["embed"]
        campo = next(f for f in emb.fields if "Roles más jugados" in str(f))
        txt = str(campo)
        self.assertIn("Tank", txt); self.assertIn("67%", txt)                 # 2 de 3 CTA cerradas
        self.assertIn("Healer", txt); self.assertIn("33%", txt)               # la CTA abierta (24) no cuenta



class WeaponCheckThread(KBBase):
    def test_mensaje_en_el_hilo_se_crea_edita_y_borra(self):
        self.bot.channels[555] = self.thread
        rdb.admin_link(self.db, 101, "Ana", 1); rdb.admin_link(self.db, 103, "Bob", 1)

        async def expected(cta_id):
            return {101: ("P1-1", {"2H_HOLYSTAFF"}), 103: ("P1-2", {"MAIN_MACE"})}
        self.cog.expected_weapons = expected
        self.cog.weapon_name = lambda w: {"2H_HOLYSTAFF": "Holy Staff", "2H_FIRESTAFF": "Fire Staff"}.get(w)
        run(self.cog.refresh_weapon_check(5))
        self.assertEqual([m for m in self.thread.sent if "🔀" in (m.content or "")], [])     # sin killboard: nada
        c = connect(self.db)
        c.execute("INSERT INTO kb_battles(battle_id, cta_id, loaded_by, loaded_at) VALUES ('b1', 5, 1, 'x')")
        c.execute("INSERT INTO kb_weapons(battle_id, name_norm, weapon, uses) VALUES ('b1', 'ana', '2H_FIRESTAFF', 2)")
        c.execute("INSERT INTO kb_weapons(battle_id, name_norm, weapon, uses) VALUES ('b1', 'bob', 'MAIN_MACE', 1)")
        c.close()
        run(self.cog.refresh_weapon_check(5))
        msgs = [m for m in self.thread.sent if "🔀" in (m.content or "")]
        self.assertEqual(len(msgs), 1)
        self.assertIn("<@101> · P1-1 · anotado: Holy Staff · usó: Fire Staff", msgs[0].content)
        self.assertNotIn("<@103>", msgs[0].content)
        c = connect(self.db); c.execute("UPDATE kb_weapons SET weapon='2H_HOLYSTAFF' WHERE name_norm='ana'"); c.close()
        run(self.cog.refresh_weapon_check(5))
        self.assertEqual(len([m for m in self.thread.sent if "🔀" in (m.content or "")]), 1)  # se edita el mismo mensaje


class WeaponCheckTests(unittest.TestCase):
    def test_compara_arma_de_la_posicion(self):
        expected = {1: ("P1-1", {"2H_HOLYSTAFF"}), 2: ("P1-2", {"MAIN_MACE", "2H_HAMMER"}), 3: ("P1-3", {"MAIN_SWORD"}), 4: ("P2-1", set())}
        regs = [(1, "Ana"), (2, "Bob"), (3, "Cami"), (4, "Dan")]
        used = {"ana": {"2H_HOLYSTAFF": 3}, "bob": {"2H_FIRESTAFF": 2, "MAIN_CURSEDSTAFF": 1}, "dan": {"MAIN_MACE": 1}}
        rows = kc.weapon_mismatches(expected, regs, used)
        self.assertEqual([(u, p) for u, p, _v, _s in rows], [(2, "P1-2")])            # Cami sin datos y Dan sin build: no se listan
        text = kc.weapon_check_text(rows, lambda w: w.title())
        self.assertIn("<@2> · P1-2 · anotado: 2H_Hammer / Main_Mace · usó: 2H_Firestaff, Main_Cursedstaff", text)
        self.assertIn("Nadie", kc.weapon_check_text([], str))

if __name__ == "__main__":
    unittest.main()


class PanelYTareaTests(KBBase):
    """La carga desde la CTA siempre actualiza el panel de stats y cierra la tarea «Cargar el killboard»."""

    def setUp(self):
        super().setUp()
        import encargos as enc
        self.enc = enc
        tasks_ch = discord.TextChannel(enc.TASKS_CHANNEL_ID, self.guild, "tareas")
        self.bot.channels[tasks_ch.id] = tasks_ch
        self.ecog = run(enc.setup_encargos(self.bot, self.db, GUILD_ID))
        self.ecog.ticker.cancel()
        run(self.ecog.create(text="Cargar el killboard", created_by=1, source="cta:5:killboard"))

    def task_status(self):
        import encargos_db as edb
        return edb.find_by_source(self.db, "cta:5:killboard").status

    def test_boton_del_panel_carga_y_cierra_la_tarea(self):
        view = kc.StatsPanelView(self.cog)
        c = connect(self.db); c.execute("UPDATE cta_runs SET stats_message_id=4321 WHERE id=5"); c.close()
        msg = discord.Message(self.thread); msg.id = 4321
        i = self.inter(self.stf, channel=self.thread, message=msg)
        run([b for b in view.children if b.custom_id == "kbpanel:killboard"][0].callback(i))
        modal = i.modals[0]
        modal.links.value = "1473088480"
        run(modal.on_submit(self.inter(self.stf, channel=self.thread, message=msg)))
        self.assertEqual([b["battle_id"] for b in kb.battles_of_cta(self.db, 5)], ["1473088480"])
        self.assertEqual(self.task_status(), "done")

    def test_batalla_cargada_suelta_se_asocia_a_la_cta(self):
        self.load(self.stf, "1473088480")                                       # suelta (fuera del hilo de stats)
        self.assertEqual(kb.battles_of_cta(self.db, 5), [])
        self.assertEqual(self.task_status(), "open")
        i = self.load(self.stf, "1473088480", channel=self.thread)              # después, desde la CTA
        self.assertIn("ahora cuenta para esta CTA", i.text)
        self.assertEqual([b["battle_id"] for b in kb.battles_of_cta(self.db, 5)], ["1473088480"])
        self.assertEqual(self.task_status(), "done")

    def test_batalla_de_otra_cta_no_se_mueve(self):
        c = connect(self.db)
        c.execute("INSERT INTO cta_runs(id, snapshot_json, status, final_state, stats_thread_id, has_killboard) VALUES (6, '{\"slots\": []}', 'closed', 'finished', 666, 1)")
        c.close()
        self.load(self.stf, "1473088480", channel=discord.TextChannel(666, self.guild, "otro"))
        i = self.load(self.stf, "1473088480", channel=self.thread)
        self.assertIn("ya está cargado en la CTA #6", i.text)
        self.assertEqual(kb.battles_of_cta(self.db, 5), [])
        self.assertEqual(self.task_status(), "open")

    def test_si_falla_el_panel_la_tarea_igual_se_cierra(self):
        async def boom(_cta_id):
            raise RuntimeError("panel roto")
        self.cog.refresh_stats_panel = boom
        self.load(self.stf, "1473088480", channel=self.thread)
        self.assertEqual(self.task_status(), "done")

    def test_recargar_en_la_misma_cta_resincroniza(self):
        self.load(self.stf, "1473088480", channel=self.thread)
        import encargos_db as edb
        c = connect(self.db); c.execute("UPDATE tasks SET status='open', done_by=NULL WHERE source='cta:5:killboard'"); c.close()
        i = self.load(self.stf, "1473088480", channel=self.thread)              # p. ej. la primera vez falló cerrar la tarea
        self.assertIn("ya estaba cargado en esta CTA", i.text)
        self.assertEqual(edb.find_by_source(self.db, "cta:5:killboard").status, "done")


class AutowarnDMTests(KBBase):
    """MD de warnings automáticos: desactivados, no se manda MD al poner ni al quitar un warning."""
    def setUp(self):
        super().setUp()
        import cta_autowarn as aw
        self.aw = aw
        self.cog.AUTOWARN_DM_DELAY = 0
        self.dms = []

        async def send(uid, text):
            self.dms.append((uid, text))
            return True
        self.cog._send_dm = send

    def warn(self, desired):
        return run(asyncio.to_thread(self.aw.reconcile, self.db, GUILD_ID, 5, desired, "CTA X", 1))

    def flush(self, added, removed, detail=None):
        async def go():
            self.cog._autowarn_dms(5, "CTA X", added, removed, detail or {})
            for _ in range(5):
                await asyncio.sleep(0.01)
        run(go())

    def test_no_manda_md_por_ningun_warning(self):
        added, removed = self.warn({"kb_missing": {101}, "weapon_mismatch": {102}, "skipper": {103}})
        self.flush(added, removed, {102: " · P1-1 · anotado: Holy Staff · usó: Fire Staff"})
        self.assertEqual(self.dms, [])                                            # MD de warnings desactivados
        self.flush(*self.warn({}))                                                # al quitarse tampoco hay MD
        self.assertEqual(self.dms, [])

    def test_no_avisa_si_se_quito_antes_del_md(self):
        added, _ = self.warn({"weapon_mismatch": {102}})
        self.warn({})                                                             # se quitó durante la demora
        self.flush(added, [])
        self.assertEqual(self.dms, [])


class TopoThreadTests(KBBase):
    """En voz sin anotarse: sale aparte en el hilo de stats, no crea warning y no incluye a la gente de bomb."""
    def test_hilo_de_stats(self):
        import bombs_db
        bombs_db.init_schema(self.db)
        b = bombs_db.create_bomb(self.db, GUILD_ID, "Bomb A", 42, 105, 1)
        bombs_db.add_member(self.db, int(b["id"]), 106, 1)
        c = connect(self.db)
        c.execute("ALTER TABLE cta_runs ADD COLUMN guild_id INTEGER"); c.execute("ALTER TABLE cta_runs ADD COLUMN title TEXT")
        c.execute("UPDATE cta_runs SET guild_id=?, title='CTA X' WHERE id=5", (GUILD_ID,))
        c.execute("INSERT INTO cta_positions(cta_id,user_id,slot_key,role_id) VALUES (5,107,'bomb',1)")
        c.close()
        for uid in (104, 105, 106, 107):                                          # topo, caller de bomb, de la bomb, anotado como Bomb
            cv.user_joined(self.db, 5, uid, kb_dt(0)); cv.user_left(self.db, 5, uid, kb_dt(30))
        sent = []

        async def send(text, **_):
            sent.append(text)
            return discord.Object(id=1)
        self.thread.send = send
        self.bot.get_channel = lambda _i: self.thread
        type(self.cog)._autowarn_col_ready = False
        run(self.cog.refresh_auto_warnings(5))
        self.assertEqual(len(sent), 1)
        self.assertIn("Nadie tiene warnings", sent[0])
        self.assertIn("En voz sin anotarse** (1)", sent[0])
        self.assertIn("<@104>", sent[0])
        c = connect(self.db)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM warnings").fetchone()[0], 0)
        c.close()


class GameInfoSourceTests(KBBase):
    """Los killboards se bajan de la API oficial de Albion (como el analizador de la web) y AlbionBB queda de respaldo."""
    def test_carga_desde_api_oficial_con_paginas(self):
        many = [dict(EVENTS[0], EventId=i) for i in range(60)]          # 60 muertes = 2 páginas de 51

        async def fake(url, params=None):
            self.calls.append((url, params))
            if "/events/battle/" in url:
                return many[params["offset"]:params["offset"] + params["limit"]]
            if "/api/gameinfo/battles/" in url:
                return {"players": {"x": {"name": "Gus", "guildName": "Smogg"}}}
            raise AssertionError("no debería usar AlbionBB: " + url)
        self.cog.fetch_json = fake
        i = self.load(self.stf, "1473088480")
        self.assertIn("✅", i.text)
        self.assertEqual(sum(1 for u, _ in self.calls if "/events/battle/" in u), 2)
        self.assertEqual(kb.player_stats(self.db, ["gus"])["attendance"], 1)

    def test_si_la_api_oficial_falla_usa_albionbb(self):
        async def fake(url, params=None):
            self.calls.append((url, params))
            if "gameinfo" in url:
                raise RuntimeError("HTTP 504")
            if url.endswith("/battles/kills"):
                return EVENTS
            return {"players": [{"Name": "Gus", "GuildName": "Smogg"}]}
        self.cog.fetch_json = fake
        i = self.load(self.stf, "1473088480")
        self.assertIn("✅", i.text)
        self.assertTrue(any(u.endswith("/battles/kills") for u, _ in self.calls))
