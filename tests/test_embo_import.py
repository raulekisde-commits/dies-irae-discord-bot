import os, sys, types, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
from test_give_deposits import DiscordBase, run, GUILD_ID, STAFF_ROLE  # noqa: E402
import discord  # noqa: E402
import embo_db  # noqa: E402
import registration_db as rdb  # noqa: E402

HISTORICO = ("Fecha y hora\tJugador\tMotivo\tCantidad\tID interno\tFecha de importacion\tOrigen\tNota\n"
             "2026-11-04 16:06:09\tSraGendarme\tDeposit\t10\t7324\t2026-11-04 13:20:44\timport\t\n"
             "2026-11-04 15:59:00\tAnDre04\tWithdrawal\t-10\t7323\t2026-11-04 13:20:44\timport\t\n"
             "2026-11-04 15:25:39\tElNikitooo\tWithdrawal\t-10\t7322\t2026-11-04 13:20:44\timport\t\n"
             "2026-11-04 15:20:12\tElNikitooo\tWithdrawal\t-10\t7321\t2026-11-04 13:20:44\timport\t\n"
             "2026-11-03 14:36:45\tygolue\tWithdrawal\t-10\t7320\t2026-11-04 13:20:44\timport\t\n")
DIARIO = ('"Date"\t"Player"\t"Reason"\t"Amount"\n'
          '"2026-11-04 16:06:09"\t"SraGendarme"\t"Deposit"\t"10"\n'
          '"2026-11-04 15:59:00"\t"AnDre04"\t"Withdrawal"\t"-10"\n'
          '"2026-11-04 11:09:42"\t"Nakesito"\t"Deposit"\t"11"\n'
          '"2026-11-03 07:27:58"\t"CreddyJ"\t"Withdrawal"\t"-10"\n'
          '"2026-11-05 06:44:20"\t"Cozmiic"\t"Withdrawal"\t"-10"\n')


VACIO = '"Date"\t"Player"\t"Reason"\t"Amount"\n'                        # log de Smogged sin movimientos


def archivo(text, enc="utf-8"):
    data = text.encode(enc)

    async def read():
        return data
    return types.SimpleNamespace(size=len(data), filename="embo.csv", read=read)


class EmboParseTests(unittest.TestCase):
    def test_lee_los_dos_formatos(self):
        h = embo_db.parse_movements(HISTORICO.encode())
        self.assertEqual(len(h), 5)
        self.assertEqual((h[0].when, h[0].player, h[0].reason, h[0].amount, h[0].day),
                         ("2026-11-04 16:06:09", "SraGendarme", "Deposit", 10, "2026-11-04"))
        self.assertEqual(h[1].amount, -10)
        d = embo_db.parse_movements(DIARIO.encode("utf-16"))
        self.assertEqual([m.player for m in d], ["SraGendarme", "AnDre04", "Nakesito", "CreddyJ", "Cozmiic"])
        self.assertEqual(d[2].amount, 11)

    def test_encabezado_desconocido(self):
        with self.assertRaises(embo_db.EmboError):
            embo_db.parse_movements(b"a\tb\tc\n1\t2\t3\n")


class EmboImportTests(DiscordBase):
    def setUp(self):
        super().setUp()
        rdb.init_schema(self.db)
        rdb.admin_link(self.db, self.alice.id, "SraGendarme", self.admin.id)
        rdb.admin_link(self.db, self.bob.id, "ElNikitooo", self.admin.id)
        rdb.admin_link(self.db, self.council.id, "Nakesito", self.admin.id)
        self.r_staff = discord.Role(STAFF_ROLE, "Staff", self.guild)
        self.guild.roles.append(self.r_staff)
        self.stf = discord.Member(7300, "Stf", roles=[self.r_staff], guild=self.guild)
        self.guild.members.append(self.stf)

    def call(self, cmd, who, *a):
        i = self.inter(who)
        run(getattr(self.ecog, cmd).callback(self.ecog, i, *a))
        return i.text

    def test_historico_solo_admin_carga_y_lista_no_encontrados(self):
        self.assertIn("administrador", self.call("embo_import_history", self.stf, archivo(HISTORICO)))
        self.assertIn("administrador", self.call("embo_import_history", self.council, archivo(HISTORICO)))
        self.assertEqual(embo_db.get_balance(self.db, self.alice.id), 0)
        text = self.call("embo_import_history", self.admin, archivo(HISTORICO))
        self.assertIn("cargados ahora: **3**", text)
        self.assertIn("Jugadores no encontrados (2)", text)
        self.assertIn("AnDre04", text); self.assertIn("ygolue", text)
        self.assertEqual(embo_db.get_balance(self.db, self.alice.id), 10)
        self.assertEqual(embo_db.get_balance(self.db, self.bob.id), -20)                 # dos retiros: queda negativo
        text = self.call("embo_import_history", self.admin, archivo(HISTORICO))         # subirlo otra vez no duplica
        self.assertIn("cargados ahora: **0**", text); self.assertIn("ya estaban cargados: **3**", text)
        self.assertEqual(embo_db.get_balance(self.db, self.bob.id), -20)

    def test_cargar_dia_solo_toma_ese_dia_y_no_duplica_con_el_historico(self):
        self.call("embo_import_history", self.admin, archivo(HISTORICO))                # ya cargó SraGendarme 16:06:09
        self.assertIn("Solo el Staff", self.call("embo_load_day", self.alice, archivo(DIARIO), archivo(VACIO), "04/11/2026"))
        text = self.call("embo_load_day", self.stf, archivo(DIARIO, "utf-16"), archivo(VACIO), "04/11/2026")
        self.assertIn("04/11/2026", text)
        self.assertIn("Movimientos de ese día: **3**", text)
        self.assertIn("cargados ahora: **1**", text)                                     # solo Nakesito es nuevo
        self.assertIn("ya estaban cargados: **1**", text)
        self.assertIn("Filas de otros días ignoradas: **2**", text)
        self.assertIn("AnDre04", text); self.assertNotIn("CreddyJ", text); self.assertNotIn("Cozmiic", text)
        self.assertEqual(embo_db.get_balance(self.db, self.alice.id), 10)
        self.assertEqual(embo_db.get_balance(self.db, self.council.id), 11)
        self.assertIn("Fecha inválida", self.call("embo_load_day", self.stf, archivo(DIARIO), archivo(VACIO), "ayer"))

    def test_cargar_sin_fecha_toma_todos_los_dias_anteriores_sin_pisar(self):
        from datetime import datetime, timedelta, timezone
        now = datetime.now(timezone.utc)
        d = lambda n: (now - timedelta(days=n)).date().isoformat()
        log = ('"Date"\t"Player"\t"Reason"\t"Amount"\n'
               f'"{d(0)} 00:10:00"\t"SraGendarme"\t"Deposit"\t"7"\n'          # hoy: se ignora
               f'"{d(1)} 10:00:00"\t"SraGendarme"\t"Deposit"\t"5"\n'
               f'"{d(2)} 10:00:00"\t"SraGendarme"\t"Deposit"\t"3"\n'
               f'"{d(2)} 11:00:00"\t"ElNikitooo"\t"Withdrawal"\t"-2"\n')
        dm = lambda n: f"{d(n)[8:10]}/{d(n)[5:7]}"
        first = '"Date"\t"Player"\t"Reason"\t"Amount"\n' + f'"{d(2)} 09:00:00"\t"SraGendarme"\t"Deposit"\t"1"\n'
        self.call("embo_load_day", self.stf, archivo(first), archivo(VACIO), None)                        # anteayer ya cargado (otro archivo)
        text = self.call("embo_load_day", self.stf, archivo(log), archivo(VACIO), None)
        self.assertIn("cargados ahora: **1**", text)                                      # solo ayer
        self.assertIn(f"Días que faltaban (cargados ahora): **{dm(1)}**", text)
        self.assertIn(f"Ya estaban cargados (salteados): **{dm(2)}**", text)
        self.assertIn("Filas de hoy ignoradas: **1**", text)
        self.assertEqual(embo_db.get_balance(self.db, self.alice.id), 6)                 # 1 + 5 (no suma 3 ni 7)
        self.assertEqual(embo_db.get_balance(self.db, self.bob.id), 0)
        text = self.call("embo_load_day", self.stf, archivo(log), archivo(VACIO), None)                  # mismo log otra vez: no carga nada
        self.assertIn("cargados ahora: **0**", text)
        self.assertIn(f"Ya estaban cargados (salteados): **{dm(2)}, {dm(1)}**", text)
        self.assertEqual(embo_db.get_balance(self.db, self.alice.id), 6)

    def test_encargo_diario_y_se_cierra_al_cargar(self):
        import encargos, encargos_db as edb
        from datetime import datetime, timedelta, timezone
        import botsettings as bs
        tasks_ch = discord.TextChannel(bs.get("tasks"), self.guild, "tareas")             # canal donde se publica el encargo
        self.guild._channels[tasks_ch.id] = tasks_ch
        self.bot.channels[tasks_ch.id] = tasks_ch
        run(encargos.setup_encargos(self.bot, self.db, GUILD_ID))
        run(self.ecog.ensure_embo_daily_task())
        run(self.ecog.ensure_embo_daily_task())                                  # no se repite
        day = (datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat()
        t = edb.find_by_source(self.db, f"embo:dia:{day}")
        self.assertIsNotNone(t)
        self.assertIn("embotelladas", t.text); self.assertIn("/eco embo cargar-dia", t.text)
        self.assertTrue(tasks_ch.sent)                                                   # se publicó con mención al Staff
        conn = __import__("dbutil").connect(self.db)
        self.assertEqual(conn.execute("SELECT COUNT(*) c FROM tasks WHERE source LIKE 'embo:dia:%'").fetchone()["c"], 1)
        conn.close()
        self.assertEqual(self.ecog._oldest_open_embo_day(), day)                         # sin fecha: toma el día del encargo
        line = f'"{day} 10:00:00"\t"SraGendarme"\t"Deposit"\t"5"\n'
        self.call("embo_load_day", self.stf, archivo('"Date"\t"Player"\t"Reason"\t"Amount"\n' + line), archivo(VACIO), None)
        self.assertEqual(embo_db.get_balance(self.db, self.alice.id), 5)
        self.assertEqual(edb.find_by_source(self.db, f"embo:dia:{day}").status, "done")


    def test_ultima_fecha_y_estado_del_encargo(self):
        import encargos
        import botsettings as bs
        tasks_ch = discord.TextChannel(bs.get("tasks"), self.guild, "tareas")
        self.guild._channels[tasks_ch.id] = tasks_ch
        self.bot.channels[tasks_ch.id] = tasks_ch
        run(encargos.setup_encargos(self.bot, self.db, GUILD_ID))
        self.assertIn("Solo el Staff", self.call("embo_last_date", self.alice))
        self.ecog.embo_daily_task.cancel()                                          # loop detenido: el comando lo rearranca
        text = self.call("embo_last_date", self.stf)
        self.assertIn("todavía no se cargó", text); self.assertIn("no existe", text); self.assertIn("detenido", text)
        self.assertTrue(self.ecog.embo_daily_task.is_running())
        self.call("embo_import_history", self.admin, archivo(HISTORICO))
        run(self.ecog.ensure_embo_daily_task())
        text = self.call("embo_last_date", self.stf)
        self.assertIn("**04/11/2026**", text); self.assertIn("16:06 UTC", text)        # el movimiento más nuevo cargado
        self.assertIn("pendiente", text); self.assertIn("activo", text)

    def test_cargar_dia_suma_el_log_de_smogged(self):
        smogg = VACIO + '"2026-11-04 10:00:00"\t"SraGendarme"\t"Deposit"\t"4"\n'
        smogged = VACIO + '"2026-11-04 10:00:00"\t"ElNikitooo"\t"Deposit"\t"6"\n'
        text = self.call("embo_load_day", self.stf, archivo(smogg), archivo(smogged, "utf-16"), "04/11/2026")
        self.assertIn("cargados ahora: **2**", text)
        self.assertEqual(embo_db.get_balance(self.db, self.alice.id), 4)
        self.assertEqual(embo_db.get_balance(self.db, self.bob.id), 6)
        self.assertIn("Log de Smogged", self.call("embo_load_day", self.stf, archivo(smogg), archivo("a\tb\n1\t2\n"), "04/11/2026"))

    def test_cargar_dia_no_duplica_si_se_sube_el_mismo_log_dos_veces(self):
        smogg = VACIO + ('"2026-11-04 10:00:00"\t"SraGendarme"\t"Withdrawal"\t"-10"\n'
                         '"2026-11-04 10:00:00"\t"SraGendarme"\t"Withdrawal"\t"-10"\n')   # dos retiros reales iguales
        self.assertIn("mismo archivo", self.call("embo_load_day", self.stf, archivo(smogg), archivo(smogg), "04/11/2026"))
        self.assertEqual(embo_db.get_balance(self.db, self.alice.id), 0)
        self.call("embo_load_day", self.stf, archivo(smogg), archivo(VACIO), "04/11/2026")
        self.assertEqual(embo_db.get_balance(self.db, self.alice.id), -20)                   # los dos retiros iguales cuentan
        text = self.call("embo_load_day", self.stf, archivo(smogg), archivo(smogg, "utf-16"), "04/11/2026")  # en los dos adjuntos
        self.assertIn("mismas filas", text)
        self.assertEqual(embo_db.get_balance(self.db, self.alice.id), -20)


class EmboIconoYTopTests(DiscordBase):
    def call(self, cmd, who, *a):
        i = self.inter(who)
        run(getattr(self.ecog, cmd).callback(self.ecog, i, *a))
        return i.text

    def test_icono_solo_admin_comun_personalizado_y_quitar(self):
        self.assertIn("solo para el propietario", self.call("embo_icono", self.council, "🧪"))
        self.assertEqual(self.ecog.embo_icon, "🍾")
        self.assertIn("actualizado: 🧪", self.call("embo_icono", self.admin, "🧪"))
        self.assertEqual(self.ecog.embo_icon, "🧪")
        self.assertIn("Tiene que ser un emoji", self.call("embo_icono", self.admin, "hola"))
        self.assertIn("No puedo usar", self.call("embo_icono", self.admin, "<:embo:123456789012345678>"))
        self.bot.emojis[123456789012345678] = discord.Emoji(123456789012345678, "embo")
        self.call("embo_icono", self.admin, "<:embo:123456789012345678>")
        self.assertEqual(self.ecog.embo_icon, "<:embo:123456789012345678>")
        emb = run(self.ecog.bal_embed(self.alice))
        self.assertIn("<:embo:123456789012345678> Balance Energías Embotelladas", [f[0] for f in emb.fields])
        self.assertIn("restablecido", self.call("embo_icono", self.admin, "quitar"))
        self.assertEqual(self.ecog.embo_icon, "🍾")
        import economy_db as eco                                                    # queda guardado (sobrevive reinicios)
        self.assertIsNone(eco.get_setting(self.db, "embo_emoji"))

    def test_top_embo_por_mayor_deuda(self):
        i = self.inter(self.alice)
        run(self.ecog.send_top_embo_debt(i))
        self.assertIn("Nadie debe embo", str(i.response.sent[-1][1]["embed"].description))
        for uid, amount, key in ((self.alice.id, 5, "a"), (self.bob.id, 30, "b"), (self.council.id, 12, "c")):
            embo_db.apply(self.db, user_id=uid, mode="remove", amount=amount, actor_id=1, request_key=key, reason="")
        embo_db.apply(self.db, user_id=self.admin.id, mode="add", amount=50, actor_id=1, request_key="d", reason="")
        self.assertEqual(embo_db.debtors(self.db), [(self.bob.id, -30), (self.council.id, -12), (self.alice.id, -5)])
        i = self.inter(self.alice)
        run(self.ecog.send_top_embo_debt(i))
        emb = i.response.sent[-1][1]["embed"]
        lines = emb.description.split("\n")
        self.assertEqual(lines[0], f"`1.` <@{self.bob.id}> — **-30** embo")
        self.assertEqual(len(lines), 3)                                             # quien tiene saldo positivo no aparece
        self.assertIn("total -47", emb.footer.text if hasattr(emb.footer, "text") else str(emb.footer))
        self.assertIn("embo", [c.value for c in self.ecog.TOP_CHOICES])

    def test_historial_embo_propio_otro_y_todos(self):
        embo_db.apply(self.db, user_id=self.alice.id, mode="add", amount=7, actor_id=1, request_key="h1", reason="Depósito A")
        embo_db.apply(self.db, user_id=self.bob.id, mode="remove", amount=3, actor_id=1, request_key="h2", reason="Retiro B")
        i = self.inter(self.alice)
        run(self.ecog.embo_historial.callback(self.ecog, i, None, False))
        emb = i.response.sent[-1][1]["embed"]
        self.assertIn("Depósito A", emb.description); self.assertNotIn("Retiro B", emb.description)
        self.assertIn("`+7`", emb.description)
        self.assertIn("Solo el staff", self.call("embo_historial", self.alice, self.bob, False))
        self.assertIn("Solo el staff", self.call("embo_historial", self.alice, None, True))
        i = self.inter(self.admin)
        run(self.ecog.embo_historial.callback(self.ecog, i, self.bob, False))
        self.assertIn("`-3`", i.response.sent[-1][1]["embed"].description)
        i = self.inter(self.admin)
        run(self.ecog.embo_historial.callback(self.ecog, i, None, True))
        desc = i.response.sent[-1][1]["embed"].description
        self.assertIn("Retiro B", desc.split("\n")[0]); self.assertIn("Depósito A", desc)
        self.assertIn("No hay movimientos", self.call("embo_historial", self.council, None, False))


if __name__ == "__main__":
    unittest.main()


class EmboDosGuildsTests(unittest.TestCase):
    """La misma fila en el log de Smogg y en el de Smogged son dos movimientos (columna Guild o adjunto de Smogged)."""
    ROW = '"2026-11-04 16:06:09"\t"SraGendarme"\t"Deposit"\t"10"'

    def setUp(self):
        import tempfile
        fd, self.db = tempfile.mkstemp(suffix=".sqlite3"); os.close(fd)
        embo_db.init_schema(self.db)

    def tearDown(self):
        os.remove(self.db)

    def load(self, text, src="principal"):
        mv = embo_db.parse_movements(text.encode())
        for m in mv:
            m.src = src
        return mv

    def test_misma_fila_en_las_dos_guilds_por_adjunto(self):
        mv = self.load(VACIO + self.ROW + "\n") + self.load(VACIO + self.ROW + "\n", "Smogged")
        res = embo_db.import_movements(self.db, mv, {"sragendarme": 5}, actor_id=1, kind="add")
        self.assertEqual((res.applied, res.duplicates), (2, 0))
        self.assertEqual(embo_db.get_balance(self.db, 5), 20)
        res = embo_db.import_movements(self.db, mv, {"sragendarme": 5}, actor_id=1, kind="add")   # subirlo de nuevo
        self.assertEqual((res.applied, res.duplicates), (0, 2))
        self.assertEqual(embo_db.loaded_days(self.db, ["2026-11-04"]), {"2026-11-04"})

    def test_columna_guild_del_recolector(self):
        head = '"Date"\t"Player"\t"Reason"\t"Amount"\t"Guild"\n'
        mv = self.load(head + self.ROW + '\t"Smogg"\n' + self.ROW + '\t"Smogged"\n')
        self.assertEqual([m.guild_tag for m in mv], ["", "smogged"])
        res = embo_db.import_movements(self.db, mv, {"sragendarme": 5}, actor_id=1, kind="add")
        self.assertEqual(res.applied, 2)

    def test_smogged_cargado_antes_del_cambio_no_se_repite(self):
        c = embo_db.connect(self.db)
        with embo_db.write_tx(c):      # como quedaba antes: fila de Smogged con la clave vieja
            embo_db.tx_apply(c, user_id=5, mode="add", amount=10, actor_id=1,
                             request_key="embomov:2026-11-04 16:06:09|sragendarme|deposit|10|1", reason="x", kind="add")
        c.close()
        res = embo_db.import_movements(self.db, self.load(VACIO + self.ROW + "\n", "Smogged"), {"sragendarme": 5}, actor_id=1, kind="add")
        self.assertEqual((res.applied, res.duplicates), (0, 1))
        self.assertEqual(embo_db.get_balance(self.db, 5), 10)
