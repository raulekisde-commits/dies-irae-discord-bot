"""/miembros (guildcheck.py): última conexión desde el export, asistencia a CTA, lista para expulsar y avisos de salida de la guild."""
import os
import sys
import time
import types
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

from test_give_deposits import DiscordBase, run, GUILD_ID  # noqa: E402
import discord  # noqa: E402
import coaching_db as cdb  # noqa: E402
import guildcheck as gc  # noqa: E402
import guildcheck_db as gdb  # noqa: E402
import registration as rg  # noqa: E402
import registration_db as rdb  # noqa: E402
from dbutil import connect  # noqa: E402

NOW = datetime(2026, 11, 15, 13, 30, tzinfo=timezone.utc)
EXPORT = ('"Character Name"\t"Last Seen"\t"Roles"\n'
          '"Daitza"\t"Online"\t"Officer;Council"\n'
          '"zabonin"\t"11/15/2026 13:24:04"\t""\n'
          '"Kingnian"\t"10/21/2026 22:57:57"\t""\n'
          '"Andresra"\t"10/20/2026 05:02:02"\t"Siphoned"\n')


def export_reciente():
    """EXPORT con zabonin conectado hace 1 hora: las pruebas que comparan contra la hora real no vencen con el tiempo."""
    hace_un_rato = datetime.now(timezone.utc) - timedelta(hours=1)
    return EXPORT.replace("11/15/2026 13:24:04", hace_un_rato.strftime("%m/%d/%Y %H:%M:%S"))


class ParseTests(unittest.TestCase):
    def test_parse_last_seen_utf8_y_utf16(self):
        for raw in (EXPORT.encode("utf-8"), EXPORT.encode("utf-16")):
            rows = gdb.parse_last_seen(raw, NOW)
            self.assertEqual([r[0] for r in rows], ["Daitza", "zabonin", "Kingnian", "Andresra"])
            self.assertEqual(rows[0][1:], (NOW, True))                                 # Online = hora del archivo
            self.assertEqual(rows[2][1], datetime(2026, 10, 21, 22, 57, 57, tzinfo=timezone.utc))

    def test_attendance_since(self):
        ctas = [(NOW - timedelta(days=d), {1} if d % 2 else set()) for d in range(28, 0, -1)]
        self.assertEqual(gdb.attendance_since(ctas, 1, NOW - timedelta(days=60), NOW), (14, 28, 28))   # desde el 1er killboard
        self.assertEqual(gdb.attendance_since(ctas, 1, NOW - timedelta(days=7), NOW), (4, 7, 7))       # entró hace 1 semana
        self.assertIsNone(gdb.attendance_since(ctas, 1, NOW - timedelta(hours=10), NOW))              # recién entró
        self.assertIsNone(gdb.attendance_since([], 1, NOW - timedelta(days=7), NOW))

    def test_week_bounds(self):
        s, e = gdb.week_bounds(-1, NOW)                      # domingo 15/11 → semana anterior lun 2/11 a lun 9/11
        self.assertEqual((s.day, e.day, s.weekday()), (2, 9, 0))


class GuildCheckTests(DiscordBase):
    def setUp(self):
        super().setUp()
        self.reg = run(rg.setup_registration(self.bot, self.db, GUILD_ID, required_guild="Smogg", albion_guild_id="GID",
                                             member_role_id=self.r_member.id))
        self.cog = run(gc.setup_guildcheck(self.bot, self.db, GUILD_ID))
        self.p = mock.patch.object(gc, "MIEMBRO_ROLE_ID", self.r_member.id)
        self.p.start()
        self.staff = discord.Member(777, "Staffer", roles=[discord.Role(rg.STAFF_ROLE_ID, "Staff", self.guild)], guild=self.guild)
        self.guild.members.append(self.staff)
        rdb.admin_link(self.db, self.alice.id, "Kingnian", 1, char_id="id-k")
        rdb.admin_link(self.db, self.bob.id, "zabonin", 1, char_id="id-z")

    def tearDown(self):
        self.p.stop()
        super().tearDown()

    def test_permisos(self):
        i = self.inter(self.alice)
        run(self.cog.do_inactivos(i))
        self.assertIn("🔒", i.text)
        i = self.inter(self.alice)
        run(self.cog.do_kick_lista(i))
        self.assertIn("🔒", i.text)

    def test_inactivos_con_archivo_y_dueño(self):
        async def read():
            return export_reciente().encode("utf-16")
        archivo = types.SimpleNamespace(size=100, read=read)
        i = self.inter(self.staff)
        run(self.cog.do_inactivos(i, 7, archivo))
        out = i.text
        self.assertIn("**2** de 4", out)
        self.assertIn(f"**Kingnian** → <@{self.alice.id}>", out)
        self.assertIn("**Andresra** → sin Discord", out)
        self.assertNotIn("zabonin", out)

    def _cta(self, cta_id, closes_at, signed, voice=(), kb=(), minutes=30):
        conn = connect(self.db)
        try:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS cta_runs (id INTEGER PRIMARY KEY, guild_id INTEGER, status TEXT, closes_at TEXT, kind TEXT DEFAULT 'cta');
                CREATE TABLE IF NOT EXISTS cta_positions (cta_id INTEGER, user_id INTEGER, slot_key TEXT, PRIMARY KEY (cta_id, user_id));
                CREATE TABLE IF NOT EXISTS cta_voice_sessions (id INTEGER PRIMARY KEY AUTOINCREMENT, cta_id INTEGER, user_id INTEGER, joined_at TEXT, left_at TEXT);
                CREATE TABLE IF NOT EXISTS kb_battles (battle_id TEXT PRIMARY KEY, cta_id INTEGER);
                CREATE TABLE IF NOT EXISTS kb_players (battle_id TEXT, name_norm TEXT, name TEXT);""")
            conn.execute("INSERT INTO cta_runs(id, guild_id, status, closes_at) VALUES (?,?,?,?)", (cta_id, GUILD_ID, "closed", closes_at.isoformat()))
            for u in signed:
                conn.execute("INSERT INTO cta_positions(cta_id, user_id, slot_key) VALUES (?,?,?)", (cta_id, u, "p1"))
            for u in voice:
                conn.execute("INSERT INTO cta_voice_sessions(cta_id, user_id, joined_at, left_at) VALUES (?,?,?,?)",
                             (cta_id, u, closes_at.isoformat(), (closes_at + timedelta(minutes=minutes)).isoformat()))
            conn.execute("INSERT OR IGNORE INTO kb_battles VALUES (?,?)", (f"b{cta_id}", cta_id))
            for n in kb:
                conn.execute("INSERT INTO kb_players VALUES (?,?,?)", (f"b{cta_id}", gdb.norm(n), n))
        finally:
            conn.close()

    def test_asistencia_anotados_sin_killboard_y_killboard_saca_a_los_que_no_aparecen(self):
        start, end = gdb.week_bounds(-1)
        a, b = self.alice.id, self.bob.id
        self._cta(1, start + timedelta(hours=20), [a, b], voice=[a])               # sin killboard: cuentan los dos anotados
        self._cta(2, start + timedelta(days=1), [b], kb=["zabonin"])               # Bob: anotado+killboard ✔
        self._cta(3, start + timedelta(days=2), [], voice=[a])                     # en voz sin anotarse: no cuenta
        n, att = gdb.cta_attendance(self.db, GUILD_ID, start, end, gdb.chars_by_user(self.db))
        self.assertEqual(n, 3)
        self.assertEqual(att, {a: 1, b: 2})
        self._cta(4, start + timedelta(days=3), [a, b], voice=[a], kb=["zabonin"])  # anotada y en voz, pero no aparece en el killboard: no cuenta
        self._cta(5, start + timedelta(days=4), [], kb=["Kingnian"])               # killboard sin anotarse: cuenta
        n, att = gdb.cta_attendance(self.db, GUILD_ID, start, end, gdb.chars_by_user(self.db))
        self.assertEqual((n, att), (5, {a: 2, b: 3}))
        self.assertEqual(gdb.cta_attendance(self.db, GUILD_ID, None, None, gdb.chars_by_user(self.db), user_id=a)[1], {a: 2})
        self._cta(6, start + timedelta(days=5), [a, b])
        conn = connect(self.db)
        try:
            conn.execute("UPDATE cta_runs SET status='cancelled' WHERE id=6")       # cancelada: no cuenta para nadie
            conn.commit()
        finally:
            conn.close()
        self.assertEqual(gdb.cta_attendance(self.db, GUILD_ID, start, end, gdb.chars_by_user(self.db)), (5, {a: 2, b: 3}))
        pres = gdb.cta_presence(self.db, GUILD_ID, gdb.chars_by_user(self.db))      # misma regla en /miembros poca-asistencia
        self.assertEqual([p for _w, p in pres], [{a, b}, {b}, {b}, {a}])            # la 3 no tiene anotados ni killboard: no se evalúa

    def test_poca_asistencia_con_killboard_cta_y_vods(self):
        now = datetime.now(timezone.utc)
        conn = connect(self.db)
        try:
            conn.execute("UPDATE albion_links SET registered_at=?", ((now - timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ"),))
            conn.commit()
        finally:
            conn.close()
        a, b = self.alice.id, self.bob.id
        for n in range(10):                                                         # 10 CTA con killboard en los últimos 20 días
            self._cta(100 + n, now - timedelta(days=20 - 2 * n), [a] + ([b] if n < 3 else []),
                      kb=["Kingnian"] + (["zabonin"] if n < 2 else []))
        cdb.init_schema(self.db)
        cdb.add_vods(self.db, message_id=1, thread_id=1, user_id=b, is_obs=True, vods=[("k", "https://youtu.be/k")],
                     created_at=now - timedelta(days=3))
        i = self.inter(self.staff)
        run(self.cog.do_poca_asistencia(i))
        out = i.text
        self.assertIn(f"<@{b}>", out)
        self.assertIn("killboard **2/10** (20%)", out)
        self.assertIn("anotado a /cta **3/10** (30%)", out)
        self.assertIn("🎥 1 VOD", out)
        self.assertNotIn(f"<@{a}>", out)                                            # Alice fue a todas: no está abajo

    def test_poca_asistencia_lista_primero_smogg_y_despues_smogged(self):
        now = datetime.now(timezone.utc)
        conn = connect(self.db)
        try:
            conn.execute("UPDATE albion_links SET registered_at=?", ((now - timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ"),))
            conn.commit()
        finally:
            conn.close()
        rdb.set_guild(self.db, self.alice.id, "Smogged", 1)                         # Alice en Smogged, Bob en Smogg
        for n in range(10):
            self._cta(100 + n, now - timedelta(days=20 - 2 * n), [], kb=["Otro"])  # nadie fue: los dos abajo
        cdb.init_schema(self.db)
        i = self.inter(self.staff)
        run(self.cog.do_poca_asistencia(i))
        out = i.text
        self.assertLess(out.index("🏰 Smogg (1)"), out.index(f"<@{self.bob.id}>"))
        self.assertLess(out.index(f"<@{self.bob.id}>"), out.index("🏰 Smogged (1)"))
        self.assertLess(out.index("🏰 Smogged (1)"), out.index(f"<@{self.alice.id}>"))

    def test_comando_asistencias(self):
        start, _ = gdb.week_bounds(0)
        self._cta(1, start + timedelta(minutes=1), [self.alice.id], voice=[self.alice.id])
        i = self.inter(self.alice)
        run(self.cog.do_asistencias(i))
        self.assertIn("🔒", i.text)
        i = self.inter(self.staff)
        run(self.cog.do_asistencias(i, "actual"))
        self.assertIn(f"<@{self.alice.id}> · **1/7** ⚠️", i.text)           # el mínimo es 7 aunque haya habido 1 CTA
        self.assertIn(f"<@{self.bob.id}> · **0/7** ⚠️", i.text)
        self.assertIn("Debajo de 7", i.text)
        i = self.inter(self.staff)
        run(self.cog.do_asistencias(i, "actual", self.alice))
        self.assertIn("Esta semana: **1/7** (1 CTA hechas)", i.text)
        self.assertIn("Total: **1**", i.text)

    def test_kick_lista_por_motivo_y_ausencia(self):
        gdb.save_from_export(self.db, export_reciente().encode(), datetime.now(timezone.utc))
        start, end = gdb.week_bounds(-1)
        self._cta(1, start + timedelta(hours=5), [self.bob.id], voice=[self.bob.id])
        import ausencias
        ausencias.init_schema(self.db)
        ausencias.add_ausencia(self.db, GUILD_ID, self.alice.id, "viaje", 10)
        cdb.init_schema(self.db)
        obs = discord.Role(gc.OBSERVACION_ROLE_ID, "Observación", self.guild)
        self.guild.roles.append(obs)
        self.bob.roles.append(obs)
        i = self.inter(self.staff)
        run(self.cog.do_kick_lista(i, "anterior"))
        out = i.text
        inact = out.split("💤")[1].split("⚔️")[0]
        self.assertIn(f"<@{self.alice.id}> (**Kingnian**)", inact)
        self.assertIn("Tiene /ausencia", inact)
        self.assertNotIn(str(self.bob.id), inact)
        cta = out.split("⚔️")[1].split("🎥")[0]
        self.assertIn("menos de 1 de 1", cta)                                       # 1 sola CTA en la semana → se exige 1
        self.assertIn(f"<@{self.alice.id}> · **0/1**", cta)
        self.assertNotIn(f"<@{self.bob.id}>", cta)
        vods = out.split("🎥")[1]
        self.assertIn(f"<@{self.bob.id}> · **0/3**", vods)
        self.assertNotIn(str(self.alice.id), vods)                                  # no es de Observación
        self.assertNotIn(str(self.staff.id), out)                                   # el Staff no se evalúa

    def _leave_setup(self, roster_names, current_guild="OtraGuild"):
        self.alerts = discord.TextChannel(5555, self.guild, "avisos")
        self.guild._channels[self.alerts.id] = self.alerts
        gdb.set_setting(self.db, gdb.CHANNEL_KEY, str(self.alerts.id))

        async def fake(url, params=None):
            if "/guilds/GID/members" in url:
                return [{"Id": f"id-{n[0].lower()}", "Name": n, "GuildName": "Smogg"} for n in roster_names]
            if "/players/" in url:
                return {"Id": url.rsplit("/", 1)[1], "Name": "x", "GuildName": current_guild}
            raise RuntimeError("HTTP 503")
        self.reg.fetch_json = fake

    def test_salida_saca_los_roles_una_vez_y_queda_registrada(self):
        extra = discord.Role(4242, "Tank", self.guild)
        self.bob.roles.append(extra)
        self._leave_setup(["Kingnian"])                                             # Bob (zabonin) ya no figura
        self.assertEqual(run(self.cog.check_leavers()), 1)
        self.assertEqual(self.bob.roles, [])                                        # sin roles, y sin Public (no existe)
        self.assertEqual(run(self.cog.check_leavers()), 0)                          # no se repite
        msg = self.alerts.sent[-1]
        self.assertIn("zabonin", msg.embeds[0].description)
        self.assertIn("OtraGuild", msg.embeds[0].description)
        self.assertIsNone(msg.view)                                                 # ya no hay botón de expulsar
        self.assertIn("2** rol", msg.embeds[0].fields[0][1])
        self.assertEqual(gdb.get_alert(self.db, self.bob.id)["status"], "roles_removed")

    def test_salida_no_toca_staff_ni_pases_de_guild(self):
        rdb.admin_link(self.db, self.staff.id, "Jefazo", 1, char_id="id-jefe")
        self._leave_setup(["Kingnian"])
        rdb.set_guild(self.db, self.bob.id, "Smogged", 1)                           # se está pasando a Smogged
        self.assertEqual(run(self.cog.check_leavers()), 0)
        self.assertIn(self.r_member, self.bob.roles)
        self.assertTrue(self.staff.roles)

    def test_salida_no_toca_reclutas_pendientes(self):
        self._leave_setup(["Kingnian"], current_guild="")                           # recién aceptado: la API todavía no lo ve en Smogg
        rdb.add_pending_recruit(self.db, self.bob.id, "zabonin", None, self.r_member.id, "Miembro", 1)
        self.assertEqual(run(self.cog.check_leavers()), 0)
        self.assertIn(self.r_member, self.bob.roles)

    def test_cambiar_guild(self):
        self.reg.extra_guilds = [("Smogged", "SGID")]
        created = []

        async def create_role(name=None, **kw):
            r = discord.Role(9100 + len(created), name, self.guild)
            self.guild.roles.append(r)
            created.append(r)
            return r
        self.guild.create_role = create_role
        i = self.inter(self.alice)
        run(self.cog.do_cambiar_guild(i, self.bob, "Smogged"))
        self.assertIn("🔒", i.text)
        i = self.inter(self.staff)
        run(self.cog.do_cambiar_guild(i, self.bob, "Smogged"))
        self.assertIn("Smogged", i.text)
        self.assertEqual(rdb.get_registration(self.db, self.bob.id).guild_name, "Smogged")
        self.assertIn(created[0], self.bob.roles)
        self.assertEqual(rdb.active_transfers(self.db), {self.bob.id: "Smogged"})
        i = self.inter(self.staff)
        run(self.cog.do_cambiar_guild(i, self.bob, "Smogg"))                         # vuelta a Smogg: se saca el rol
        self.assertNotIn(created[0], self.bob.roles)
        self.assertEqual(rdb.get_registration(self.db, self.bob.id).guild_name, "Smogg")
        i = self.inter(self.staff)
        run(self.cog.do_cambiar_guild(i, self.outsider, "Smogged"))                  # sin registro
        self.assertIn("no tiene personaje registrado", i.text)

    def test_actualizar_miembros_con_los_dos_export(self):
        self.reg.extra_guilds = [("Smogged", "SGID")]
        role = discord.Role(9200, "Smogged", self.guild)
        self.guild.roles.append(role)
        rdb.set_flag(self.db, "registro:rol_guild:smogged", str(role.id))
        self.bob.roles.append(role)                                                  # tiene el rol pero sigue en Smogg
        rdb.admin_link(self.db, self.outsider.id, "Perdido", 1, char_id="id-p")
        self.outsider.roles.append(self.r_member)
        rdb.admin_link(self.db, self.staff.id, "Jefazo", 1, char_id="id-j")         # Staff fuera de las guilds: no se toca

        def f(text):
            async def read():
                return text.encode("utf-16")
            return types.SimpleNamespace(size=100, read=read)
        smogg = '"Character Name"\t"Last Seen"\t"Roles"\n"zabonin"\t"Online"\t"Member"\n'
        smogged = '"Character Name"\t"Last Seen"\t"Roles"\n"Kingnian"\t"Online"\t"Member"\n'
        i = self.inter(self.alice)
        run(self.cog.do_actualizar(i, {"Smogg": f(smogg), "Smogged": f(smogged)}))
        self.assertIn("🔒", i.text)
        i = self.inter(self.staff)
        run(self.cog.do_actualizar(i, {"Smogg": f(smogg), "Smogged": f(smogged)}))
        text, kw = i.response.sent[0]
        self.assertIn("Cambian de guild: **1**", text)
        self.assertIn(f"<@{self.alice.id}> (Kingnian): Smogg → **Smogged**", text)
        self.assertIn("solo corregir rol: **1**", text)
        self.assertIn("se les sacan los roles: **1**", text)
        self.assertIn("Jefazo) · Staff/Council/admin", text)
        self.assertIn(f"<@{self.outsider.id}> (Perdido)", text)
        self.assertEqual(rdb.get_registration(self.db, self.alice.id).guild_name, None)   # sin confirmar no cambia nada
        self.assertIn(self.r_member, self.outsider.roles)
        j = self.inter(self.staff)
        run(kw["view"]._yes(j))
        self.assertEqual(rdb.get_registration(self.db, self.alice.id).guild_name, "Smogged")
        self.assertIn(role, self.alice.roles)
        self.assertNotIn(role, self.bob.roles)
        self.assertEqual(rdb.active_transfers(self.db), {})                         # no queda como pase pendiente
        self.assertIsNone(rdb.get_registration(self.db, self.outsider.id).guild_name)
        self.assertEqual(self.outsider.roles, [])                                   # sin roles, pero sigue registrado
        self.assertIsNotNone(rdb.get_registration(self.db, self.outsider.id))
        self.assertEqual(gdb.get_alert(self.db, self.outsider.id)["status"], "roles_removed")
        self.assertTrue(self.staff.roles)

    def test_fuera_guild_saca_roles_menos_a_invitados(self):
        roster = [{"Id": "id-k", "Name": "Kingnian", "GuildName": "Smogg"}]
        guilds = {"id-z": "OtraGuild", "id-p": "OtraGuild", "id-x": "Smogg", "id-j": "OtraGuild"}

        async def fake(url, params=None):
            if "/guilds/GID/members" in url and "ams" not in url and "sgp" not in url:
                return roster
            for cid, g in guilds.items():
                if url.endswith(f"/players/{cid}"):
                    return {"Id": cid, "Name": "x", "GuildName": g}
            raise RuntimeError("HTTP 503")
        self.reg.fetch_json = fake
        self.reg.roster = {}
        self.reg.member_role_id = self.r_member.id
        self.bob.roles.append(self.r_member)                                          # zabonin: fuera → pierde roles
        rdb.admin_link(self.db, self.outsider.id, "Perdido", 1, char_id="id-p")       # invitado premium: no se toca
        self.outsider.roles.append(self.r_member)
        import invitados
        invitados.ensure_schema(self.db)
        invitados.add_guest(self.db, GUILD_ID, self.outsider.id, 1, "amigo", kind="premium")
        rdb.admin_link(self.db, self.staff.id, "Jefazo", 1, char_id="id-j")           # Staff: no se toca

        def f(text):
            async def read():
                return text.encode("utf-16")
            return types.SimpleNamespace(size=100, read=read)
        i = self.inter(self.alice)
        run(self.cog.do_fuera_guild(i))
        self.assertIn("🔒", i.text)
        i = self.inter(self.staff)
        run(self.cog.do_fuera_guild(i, [f('"Character Name"\t"Last Seen"\t"Roles"\n"Otro"\t"Online"\t"Member"\n'), None]))
        msg, kw = [x for x in i.response.sent if "Sacar roles" in str(getattr(x[1].get("view"), "children", ""))
                   or "todos los roles" in (x[0] or "")][-1]
        self.assertIn("**1** no tienen ningún personaje", msg)
        self.assertIn(f"<@{self.bob.id}> (zabonin)", msg)
        self.assertNotIn(str(self.outsider.id), msg); self.assertNotIn(str(self.staff.id), msg)
        self.assertIn(self.r_member, self.bob.roles)                                  # sin confirmar no se saca nada
        run(kw["view"]._yes(self.inter(self.staff)))
        self.assertEqual(self.bob.roles, [])
        self.assertIn(self.r_member, self.outsider.roles)
        self.assertIn(self.r_member, self.alice.roles)                                # Kingnian sigue en la guild
        self.assertTrue(self.staff.roles)
        self.assertIsNotNone(rdb.get_registration(self.db, self.bob.id))
        self.assertEqual(gdb.get_alert(self.db, self.bob.id)["status"], "roles_removed")

    def test_sin_aviso_si_la_api_dice_que_sigue_en_la_guild_o_si_es_invitado(self):
        self._leave_setup(["Kingnian"], current_guild="Smogg")
        self.assertEqual(run(self.cog.check_leavers()), 0)
        self._leave_setup(["Kingnian"])
        import invitados
        invitados.ensure_schema(self.db)
        invitados.add_guest(self.db, GUILD_ID, self.bob.id, 1, "amigo", kind="premium")
        self.assertEqual(run(self.cog.check_leavers()), 0)

    def test_la_ronda_avanza_si_los_primeros_siguen_en_la_guild_segun_la_api(self):
        self._leave_setup(["Kingnian"])
        ghosts = []
        for n in range(gc.LEAVE_CONFIRM_PER_ROUND):                                 # registrados antes que Bob: la API dice que siguen en Smogg
            m = discord.Member(9000 + n, f"g{n}", roles=[self.r_member], guild=self.guild)
            self.guild.members.append(m)
            rdb.admin_link(self.db, m.id, f"Ghost{n}", 1, char_id=f"id-ghost{n}")
            ghosts.append(m)
        conn = connect(self.db)
        try:
            conn.execute("UPDATE albion_links SET id = id + 1000 WHERE discord_id IN (?, ?)", (self.alice.id, self.bob.id))
            conn.commit()
        finally:
            conn.close()
        base = self.reg.fetch_json

        async def fake(url, params=None):
            if "/players/id-ghost" in url:
                return {"Id": url.rsplit("/", 1)[1], "Name": "x", "GuildName": "Smogg"}
            return await base(url, params)
        self.reg.fetch_json = fake
        self.assertEqual(run(self.cog.check_leavers()), 0)                          # la primera ronda se gasta en los 10 primeros
        self.assertIn(self.r_member, self.bob.roles)
        self.assertEqual(run(self.cog.check_leavers()), 1)                          # la siguiente ya llega a Bob
        self.assertEqual(self.bob.roles, [])
        self.assertTrue(all(self.r_member in m.roles for m in ghosts))

    def test_roles_por_encima_del_bot_se_avisan_y_se_reintentan(self):
        self._leave_setup(["Kingnian"])
        self.r_member.position = 5
        low = discord.Role(4243, "Tank", self.guild); low.position = 1
        self.bob.roles.append(low)
        self.guild.me = types.SimpleNamespace(top_role=types.SimpleNamespace(position=3))
        self.assertEqual(run(self.cog.check_leavers()), 1)
        self.assertEqual(self.bob.roles, [self.r_member])                           # solo se pudo sacar el de abajo
        field = self.alerts.sent[-1].embeds[0].fields[0][1]
        self.assertIn(f"<@&{self.r_member.id}>", field)
        self.assertIn("por encima", field)
        self.assertEqual(gdb.get_alert(self.db, self.bob.id)["status"], "strip_failed")
        self.guild.me = types.SimpleNamespace(top_role=types.SimpleNamespace(position=10))   # le suben el rol al bot
        n_msgs = len(self.alerts.sent)
        self.assertEqual(run(self.cog.check_leavers()), 0)
        self.assertEqual(self.bob.roles, [])
        self.assertEqual(len(self.alerts.sent), n_msgs)                             # no se repite el aviso
        self.assertEqual(gdb.get_alert(self.db, self.bob.id)["status"], "roles_removed")

    def test_si_discord_rechaza_el_cambio_se_reintenta(self):
        self._leave_setup(["Kingnian"])
        real = self.bob.remove_roles

        async def denied(*roles, reason=None):
            raise discord.Forbidden("no")
        self.bob.remove_roles = denied
        self.assertEqual(run(self.cog.check_leavers()), 1)
        self.assertIn(self.r_member, self.bob.roles)
        self.assertEqual(gdb.get_alert(self.db, self.bob.id)["status"], "strip_failed")
        self.bob.remove_roles = real
        run(self.cog.check_leavers())
        self.assertEqual(self.bob.roles, [])
        self.assertEqual(gdb.get_alert(self.db, self.bob.id)["status"], "roles_removed")

    def test_si_vuelve_a_la_guild_se_borra_el_aviso(self):
        self._leave_setup(["Kingnian"])
        run(self.cog.check_leavers())
        self.assertIn(self.bob.id, gdb.all_alert_ids(self.db))
        self._leave_setup(["Kingnian", "zabonin"])
        self.reg.roster_at = 0
        run(self.cog.check_leavers())
        self.assertNotIn(self.bob.id, gdb.all_alert_ids(self.db))

    def test_caida_brusca_de_la_lista_no_avisa(self):
        gdb.set_setting(self.db, "last_roster_size", "100")
        self._leave_setup(["Kingnian"])
        self.assertEqual(run(self.cog.check_leavers()), 0)

    def test_canal_avisos_solo_council(self):
        i = self.inter(self.staff)
        run(self.cog.do_canal_avisos(i, self.panelch))
        self.assertIn("🔒", i.text)
        i = self.inter(self.council)
        run(self.cog.do_canal_avisos(i, self.panelch))
        self.assertEqual(gdb.get_setting(self.db, gdb.CHANNEL_KEY), str(self.panelch.id))

    def test_panel_privado_y_solo_para_quien_lo_abrio(self):
        i = self.inter(self.staff)
        run(self.cog.panel.callback(self.cog, i))
        content, kw = i.response.sent[-1]
        self.assertTrue(kw.get("ephemeral"))
        view = kw["view"]
        self.assertEqual(view.timeout, gc.PANEL_TIMEOUT)
        self.assertFalse(run(view.interaction_check(self.inter(self.council))))
        self.assertTrue(run(view.interaction_check(self.inter(self.staff))))

    def test_limpiar_registros_sin_rol_miembro(self):
        rdb.admin_link(self.db, self.outsider.id, "Fantasma", 1, char_id="id-f")        # sin rol Miembro: se libera
        obs = discord.Role(gc.OBSERVACION_ROLE_ID, "Observación", self.guild)
        self.council.roles.append(obs)
        rdb.admin_link(self.db, self.council.id, "Obsi", 1, char_id="id-o")             # Observación: exceptuado
        rdb.admin_link(self.db, self.staff.id, "Jefe", 1, char_id="id-j")               # Staff: exceptuado
        i = self.inter(self.alice)
        run(self.cog.do_limpiar_registros(i))
        self.assertIn("🔒", i.text)
        i = self.inter(self.staff)
        run(self.cog.do_limpiar_registros(i))
        self.assertIn("Fantasma", i.text)
        self.assertNotIn("Obsi", i.text)
        self.assertNotIn("Jefe", i.text)
        self.assertNotIn("Kingnian", i.text)                                            # tiene rol Miembro
        view = i.response.sent[0][1]["view"]
        j = self.inter(self.staff)
        run(view.children[0].callback(j))
        self.assertIsNone(rdb.get_registration(self.db, self.outsider.id))
        self.assertIsNotNone(rdb.get_registration(self.db, self.council.id))
        self.assertIsNotNone(rdb.get_registration(self.db, self.alice.id))
        self.assertIn("Liberé el registro de **1**", j.text)

    def test_kick_saca_roles_y_desvincula(self):
        otro = discord.Role(5555, "Tank", self.guild)
        self.alice.roles.append(otro)
        i = self.inter(self.alice)
        run(self.cog.do_kick(i, self.bob))
        self.assertIn("🔒", i.text)                                                     # solo Staff/Council/admin
        i = self.inter(self.staff)
        run(self.cog.do_kick(i, self.council))
        self.assertIn("Solo un administrador", i.text)                                  # al Council no
        i = self.inter(self.staff)
        run(self.cog.do_kick(i, self.alice, "se fue"))
        self.assertIsNotNone(rdb.get_registration(self.db, self.alice.id))              # todavía no confirmó
        view = i.response.sent[0][1]["view"]
        j = self.inter(self.staff)
        run(view.children[0].callback(j))
        self.assertIsNone(rdb.get_registration(self.db, self.alice.id))
        self.assertEqual(self.alice.roles, [])
        self.assertIn("Kingnian", j.text)
        self.assertEqual(rdb.guild_seconds(self.db, self.alice.id), {})                 # desvinculado: no suma
        conn = connect(self.db)
        try:                                                                            # pero el tiempo del personaje queda guardado
            self.assertIsNotNone(conn.execute("SELECT end_at FROM guild_periods WHERE lower(char_name)='kingnian'").fetchone()["end_at"])
        finally:
            conn.close()
        i = self.inter(self.staff)
        run(self.cog.do_kick(i, self.alice))
        self.assertIn("no tiene roles", i.text)

    def test_grupo_y_comandos_viejos_fuera(self):
        names = set(gc.GuildCheckCog.miembros_g.commands)
        self.assertEqual(names, {"panel", "sin-vincular", "fuera-discord", "inactivos", "kick-lista", "fuera-guild", "canal-avisos", "asistencias", "poca-asistencia", "antiguedad", "limpiar-registros", "cambiar-guild", "actualizar", "historial", "kick"})
        self.assertFalse(hasattr(self.reg.sin_albion, "callback"))


if __name__ == "__main__":
    unittest.main()
