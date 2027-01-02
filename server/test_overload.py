"""python -m unittest test_overload. BD temporal, sin agente ni Garmin."""
import json
import os
import tempfile
import unittest
from datetime import date, timedelta

import store

store.DB = os.path.join(tempfile.mkdtemp(), "o.db")
store.init()
import athlete  # noqa: E402
import coach  # noqa: E402
import memo  # noqa: E402
import overload  # noqa: E402
import planner  # noqa: E402

coach.init()
overload.init()
D = lambda n: (date.today() + timedelta(days=n)).isoformat()  # noqa: E731
LAPS = lambda *p: json.dumps({"lapDTOs": [{"intensityType": "ACTIVE", "duration": x, "distance": 1000, "averageSpeed": 1000 / x, "averageHR": 178, "maxHR": hr} for x, hr in p]})  # noqa: E731
memo.ROOT = memo.Path(tempfile.mkdtemp())


class T(unittest.TestCase):
    def setUp(self):
        self.asked = []
        planner.garmin_sync = lambda sync: []
        planner.log = lambda m: None
        coach.SEND = None
        coach.chat_prompt = lambda m, h, event=None: event
        athlete.refresh = lambda: None
        with store.conn() as c:
            c.execute("DROP TABLE IF EXISTS activities"); c.execute("CREATE TABLE activities(activity_id,name,date,activity_type,duration_seconds,distance_meters,avg_heart_rate,max_heart_rate,training_load,lap_splits_json,analysis,analyzed_at)")
            c.execute("DROP TABLE IF EXISTS daily_metrics"); c.execute("CREATE TABLE daily_metrics(date,hrv_last_night_avg,sleep_score,resting_hr,readiness_score,sleep_duration_s)")
            for t in ("plan_sessions", "chat_messages", "chat_prefs", "activities", "daily_metrics", "overloads", "proposals"):
                c.execute(f"DELETE FROM {t}")
            c.executemany("INSERT INTO plan_sessions(id,date,kind,title,description,km_target,min_target) VALUES(?,?,?,?,?,?,?)", [
                (1, D(0), "easy", "Suave 6 km", "", 6, 33), (2, D(1), "easy", "Suave 8 km", "", 8, 44),
                (3, D(3), "vo2max", "VO2max 5x1000 m @ 3:40-3:46/km", "", 11, 55), (4, D(20), "easy", "Suave 9 km", "", 9, 50)])

    def act(self, day, km, hr, load, laps=None):
        with store.conn() as c:
            c.execute("INSERT INTO activities VALUES('1','x',?,'running',3000,?,?,190,?,?,NULL,NULL)", (day, km * 1000, hr, load, laps))

    def run_stage(self, stage, *answers):
        it = iter(answers)
        coach.ask = lambda p, s, *a: self.asked.append(p) or json.dumps(next(it))
        return overload.run(stage)

    def row(self, i):
        with store.conn() as c:
            return dict(c.execute("SELECT * FROM plan_sessions WHERE id=?", (i,)).fetchone())

    def nights(self, hrv, rhr):
        with store.conn() as c:
            c.executemany("INSERT INTO daily_metrics VALUES(?,?,80,?,60,28000)", [(D(-i), 75 + i % 5, 52) for i in range(1, 40)] + [(D(0), hrv, rhr)])

    def test_normal_run_is_left_alone(self):
        self.act(D(0), 6.3, 152, 75)
        self.assertIsNone(self.run_stage("entreno"))
        self.assertEqual(self.asked, [])

    def test_blowout_eases_plan_once(self):
        self.act(D(0), 12, 172, 210)
        out = self.run_stage("entreno", {"reply": "Te has **pasado**", "mood": "enfado", "ops": [{"op": "scale", "id": 2, "factor": 0.6, "title": "Suave 5 km"}]})
        self.assertIn("Te has pasado\n\nPlan actualizado", out["text"])
        with store.conn() as c:
            self.assertEqual((c.execute("SELECT analysis FROM activities").fetchone()[0], out["date"]), ("Te has pasado", D(0)))   # un solo texto para app y Telegram
        self.assertEqual((self.row(2)["km_target"], coach.history()[-1]["mood"]), (4.8, "enfado"))
        self.assertIsNone(self.run_stage("entreno"))
        self.assertEqual(len(self.asked), 1)

    def test_only_downwards_and_near(self):
        self.act(D(0), 12, 172, 210)
        up = {"reply": "a", "ops": [{"op": "scale", "id": 2, "factor": 1.3}], "override": "porque si"}
        far = {"reply": "b", "ops": [{"op": "skip", "id": 4}]}
        self.assertIsNone(self.run_stage("entreno", up, far, up))
        self.assertIn("solo se puede aflojar", self.asked[1])
        self.assertIn("queda fuera", self.asked[2])
        self.assertEqual((self.row(2)["km_target"], self.row(4)["status"], coach.history()), (8, "planned", []))

    def test_race_never_triggers(self):
        with store.conn() as c:
            c.execute("UPDATE plan_sessions SET kind='race' WHERE id=1")
        self.act(D(0), 10, 185, 300)
        self.assertIsNone(self.run_stage("entreno"))

    def test_reps_too_fast(self):
        with store.conn() as c:
            c.execute("INSERT INTO plan_sessions(id,date,kind,title,description,km_target,min_target) VALUES(9,?,'threshold','Umbral 5x1000 m @ 4:08-4:14/km','FC sin pasar de 180.',11,55)", (D(-1),))
            for laps, n in ((LAPS((246, 178), (236, 182), (243, 183), (238, 183), (211, 197)), 3), (LAPS((248, 178), (247, 179), (249, 180), (248, 181), (246, 183)), 0)):
                c.execute("DELETE FROM activities")
                c.execute("INSERT INTO activities VALUES('1','x',?,'running',3000,10000,160,197,185,?,NULL,NULL)", (D(-1), laps))
                self.assertEqual(overload.assess(c, D(-1))[0], n)

    def test_morning_needs_a_hit_body(self):
        with store.conn() as c:
            c.execute("INSERT INTO plan_sessions(id,date,kind,title,km_target,min_target) VALUES(9,?,'easy','Suave 9 km',9,50)", (D(-1),))
        self.act(D(-1), 9, 166, 125)          # 2 puntos: no basta por si solo
        self.assertIsNone(self.run_stage("entreno"))
        self.nights(76, 52)
        self.assertIsNone(self.run_stage("manana"))
        with store.conn() as c:
            c.execute("UPDATE daily_metrics SET resting_hr=60,hrv_last_night_avg=55 WHERE date=?", (D(0),))
        self.assertEqual(self.run_stage("manana", {"reply": "Hoy flojo", "mood": "enfado", "ops": [{"op": "skip", "id": 1}]})["text"].split("\n")[0], "Hoy flojo")
        self.assertEqual((self.row(1)["status"], coach.history()[-1]["mood"]), ("skipped", ""))   # con el cuerpo tocado no hay broma
        self.assertIn("pulso en reposo 60", self.asked[0])

    # propuesta sobre un test cercano
    MOVE = {"reply": "Te has pasado", "ops": [{"op": "skip", "id": 2}], "proposal": {"text": "Mejor el jueves", "ops": [{"op": "move", "id": 7, "to": D(6)}, {"op": "skip", "id": 3}]}}

    def near_test(self, kind="test", days=2, pin=True):
        if pin:
            memo.apply([f"objetivos/test | {D(days)} | FECHA FIJA {D(days)}: 5K"])
            self.addCleanup(lambda: memo.apply(["x objetivos/test"]))
        with store.conn() as c:
            c.execute("INSERT INTO plan_sessions(id,date,kind,title,km_target,min_target) VALUES(7,?,?,'Test 5K a tope',9,45)", (D(days), kind))
        self.act(D(0), 14.5, 170, 215)

    def api(self, method, path):
        from flask import Flask
        app = Flask("t")
        app.register_blueprint(overload.bp)
        return getattr(app.test_client(), method)("/api/entreno/reino/overload/proposal" + path, **({"json": {}} if method == "post" else {}))

    def test_proposal_waits_for_athlete(self):
        self.near_test()
        out = self.run_stage("entreno", self.MOVE)
        self.assertIn("Test 5K a tope, propuesta por decidir", out["text"])
        self.assertEqual((self.row(7)["date"], self.row(3)["status"], self.row(2)["status"]), (D(2), "planned", "skipped"))
        p = self.api("get", "").json["proposal"]
        self.assertEqual((p["text"], len(p["changes"]), p["activity"]), ("Mejor el jueves", 2, "1"))
        r = self.api("post", f"/{p['id']}/accept")
        self.assertEqual((r.status_code, self.row(7)["date"], self.row(3)["status"]), (200, D(6), "skipped"))
        self.assertIsNone(self.api("get", "").json["proposal"])
        self.assertEqual(self.api("post", f"/{p['id']}/accept").status_code, 409)

    def test_free_test_is_delayed_without_asking(self):
        self.near_test(pin=False)
        ops = [{"op": "skip", "id": 2}, {"op": "skip", "id": 3}]
        out = self.run_stage("entreno", {"reply": "x", "ops": ops + [{"op": "move", "id": 7, "to": D(15)}]}, {"reply": "Lo retraso", "ops": ops + [{"op": "move", "id": 7, "to": D(6)}]})
        self.assertIn("solo se puede retrasar", self.asked[1])
        self.assertEqual((self.row(7)["date"], self.api("get", "").json["proposal"]), (D(6), None))
        self.assertNotIn("por decidir", out["text"])

    def test_reject_keeps_the_test_and_stays_quiet(self):
        self.near_test()
        self.run_stage("entreno", self.MOVE)
        p = self.api("get", "").json["proposal"]
        self.api("post", f"/{p['id']}/reject")
        self.assertEqual(self.row(7)["date"], D(2))
        with store.conn() as c:
            self.assertIsNone(overload.key_event(c, 9, ["x"]))      # enfriamiento de 21 dias

    def test_proposal_is_rare(self):
        with store.conn() as c:
            self.assertIsNone(overload.key_event(c, 9, []))         # sin test cerca
        self.near_test(days=3)
        with store.conn() as c:
            self.assertIsNone(overload.key_event(c, 9, []))         # faltan tres dias
            c.execute("UPDATE plan_sessions SET date=? WHERE id=7", (D(2),))
            self.assertEqual(overload.key_event(c, 4, [])["id"], 7)     # sin fecha fija basta una paliza clara
            memo.apply([f"objetivos/test | {D(2)} | FECHA FIJA {D(2)}: 5K"])
            self.assertIsNone(overload.key_event(c, 4, []))         # con ella, exceso normal: no se molesta a ATLETA
            self.assertEqual((overload.key_event(c, 3, ["HRV"])["id"], overload.key_event(c, 5, [])["id"]), (7, 7))

    def test_bad_proposal_is_retried_and_null_is_fine(self):
        self.near_test()
        far = {**self.MOVE, "proposal": {"text": "x", "ops": [{"op": "move", "id": 7, "to": D(19)}]}}
        other = {**self.MOVE, "proposal": {"text": "x", "ops": [{"op": "skip", "id": 3}]}}
        self.assertTrue(self.run_stage("entreno", far, other, {**self.MOVE, "proposal": None})["text"])
        self.assertIn("cae despues", self.asked[1])
        self.assertIn("tiene que cambiar", self.asked[2])
        self.assertIsNone(self.api("get", "").json["proposal"])

    def test_update_cannot_leave_old_steps_on_the_watch(self):
        with store.conn() as c:
            c.execute("UPDATE plan_sessions SET steps_json='[]' WHERE id=2")
            self.assertIn("pasos del reloj", coach.judge(c, {"ops": [{"op": "update", "id": 2, "km_target": 5}]})[2][0])
            self.assertEqual(coach.judge(c, {"ops": [{"op": "update", "id": 2, "description": "Con Ana"}]})[2], [])

    def test_proposal_expires_if_plan_moves(self):
        self.near_test()
        self.run_stage("entreno", self.MOVE)
        with store.conn() as c:
            c.execute("UPDATE plan_sessions SET date=? WHERE id=7", (D(5),))
        self.assertIsNone(self.api("get", "").json["proposal"])


if __name__ == "__main__":
    unittest.main()
