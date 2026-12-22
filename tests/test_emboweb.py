"""Embotelladas desde la web (emboweb.py, migración v42 de la web): filas del recolector, tramos, cobro y foto de estado."""
import os, sys, unittest
from datetime import datetime, timedelta, timezone
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
from test_give_deposits import DiscordBase, run, GUILD_ID  # noqa: E402
import economy_db as eco  # noqa: E402
import embo_db  # noqa: E402
import emboweb  # noqa: E402
import registration_db as rdb  # noqa: E402


def ts(days_ago, hhmm="10:00"):
    return f"{(datetime.now(timezone.utc) - timedelta(days=days_ago)).date().isoformat()} {hhmm}:00"


class EmboWebTests(DiscordBase):
    def setUp(self):
        super().setUp()
        rdb.init_schema(self.db)
        rdb.admin_link(self.db, self.alice.id, "SraGendarme", self.admin.id)
        rdb.admin_link(self.db, self.bob.id, "ElNikitooo", self.admin.id)
        self.cog = emboweb.EmboWebCog(self.bot, self.db, GUILD_ID)
        embo_db.init_schema(self.db)
        self.posts = []

        async def post(fn, body):                                            # la web simulada
            self.posts.append((fn, body))
            return self.web.get(fn)
        self.cog._post = post
        self.web = {}

    def test_filas_de_la_web_se_cargan_una_vez_y_las_de_no_registrados_despues(self):
        data = {"rows": [["smogg", ts(1), "SraGendarme", "Deposit", 10, 1],
                         ["smogged", ts(1), "ElNikitooo", "Withdrawal", -4, 1],
                         ["smogged", ts(1), "Desconocido", "Deposit", 3, 1],
                         ["otra", ts(1), "SraGendarme", "Deposit", 99, 1]],
                "windows": [["smogg", ts(3, "00:00"), ts(0, "08:00"), "recolector"]]}
        run(self.cog.load_rows(data))
        run(self.cog.load_rows(data))                                        # otra vuelta: no se repite
        self.assertEqual(embo_db.get_balance(self.db, self.alice.id), 10)
        self.assertEqual(embo_db.get_balance(self.db, self.bob.id), -4)
        self.assertEqual(list(self.cog.not_found), ["Desconocido"])
        d1 = ts(1)[:10]
        self.assertIn(("", d1), embo_db.covered_days(self.db, [d1]))
        self.assertNotIn(("smogged", d1), embo_db.covered_days(self.db, [d1]))
        rdb.admin_link(self.db, self.council.id, "Desconocido", self.admin.id)  # se registra después
        run(self.cog.load_rows(data))
        self.assertEqual(embo_db.get_balance(self.db, self.council.id), 3)
        self.assertEqual(self.cog.not_found, {})

    def test_misma_fila_del_log_de_discord_no_se_duplica(self):
        d = ts(2)
        log = ('"Date"\t"Player"\t"Reason"\t"Amount"\n' f'"{d}"\t"SraGendarme"\t"Deposit"\t"5"\n').encode()
        mv = embo_db.parse_movements(log)
        for m in mv:
            m.src = "principal"
        embo_db.import_movements(self.db, mv, {"sragendarme": self.alice.id}, actor_id=1, kind="import_dia")
        run(self.cog.load_rows({"rows": [["smogg", d, "SraGendarme", "Deposit", 5, 1]]}))
        self.assertEqual(embo_db.get_balance(self.db, self.alice.id), 5)

    def test_cobro_solo_admin_y_una_vez(self):
        embo_db.apply(self.db, user_id=self.alice.id, mode="set", amount=-3, actor_id=1, request_key="x1", reason="t")
        self.fund(self.alice, 100_000)
        res, err = run(self.cog.run_pay({"id": 1, "price": 1000, "created_by": str(self.alice.id)}))
        self.assertIsNone(res); self.assertIn("administrador", err)
        self.assertEqual(embo_db.get_balance(self.db, self.alice.id), -3)
        res, err = run(self.cog.run_pay({"id": 2, "price": 1000, "created_by": str(self.admin.id)}))
        self.assertIsNone(err)
        self.assertEqual((res["people"], res["units"], res["total"]), (1, 3, 3000))
        self.assertEqual(embo_db.get_balance(self.db, self.alice.id), 0)
        self.assertEqual(eco.get_balance(self.db, self.alice.id), 97_000)
        res, _ = run(self.cog.run_pay({"id": 2, "price": 1000, "created_by": str(self.admin.id)}))  # el mismo pedido otra vez
        self.assertEqual(res["people"], 0)
        self.assertEqual(eco.get_balance(self.db, self.alice.id), 97_000)

    def test_sync_sube_estado_con_balances_y_dias(self):
        embo_db.apply(self.db, user_id=self.bob.id, mode="set", amount=-7, actor_id=1, request_key="x2", reason="t")
        d1 = ts(1)[:10]
        self.web = {"bot_embo_rows": {"rows": [], "windows": [["smogged", f"{d1} 00:00:00", ts(0, "00:00"), "manual"]]},
                    "bot_embo_pay_take": []}
        run(self.cog.sync_once("clave"))
        fn, body = self.posts[-1]
        self.assertEqual(fn, "bot_embo_state")
        st = body["p_state"]
        self.assertEqual([b["b"] for b in st["balances"]], [-7])
        self.assertEqual(st["balances"][0]["c"], ["ElNikitooo"])
        days = {(x["g"], x["d"]): x["st"] for x in st["days"]}
        self.assertEqual(days[("smogged", d1)], "ok")
        self.assertEqual(days[("smogg", d1)], "falta")
        self.assertEqual(len(st["days"]), 2 * emboweb.STATE_DAYS)


if __name__ == "__main__":
    unittest.main()
