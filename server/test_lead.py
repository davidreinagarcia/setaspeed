"""python -m unittest test_lead. BD temporal, sin agente ni Garmin."""
import json
import os
import tempfile
import unittest
from datetime import date, timedelta

import store

store.DB = os.path.join(tempfile.mkdtemp(), "l.db")
store.init()
import athlete  # noqa: E402
import coach  # noqa: E402
import memo  # noqa: E402
import lead  # noqa: E402
import overload  # noqa: E402
import planner  # noqa: E402

coach.init()
overload.init()
T0 = date.today()
D = lambda n: (T0 + timedelta(days=n)).isoformat()  # noqa: E731
M0 = T0 - timedelta(days=T0.weekday())
memo.ROOT = memo.Path(tempfile.mkdtemp())


class T(unittest.TestCase):
    def setUp(self):
        self.asked = []
        planner.garmin_sync = lambda sync: []
        planner.log = lambda m: None
        coach.SEND = None
        coach.chat_prompt = lambda m, h, event=None, whole=False: event
        athlete.refresh = lambda: None
        import watch_night
        watch_night.init()
        with store.conn() as c:
            c.execute("DROP TABLE IF EXISTS activities"); c.execute("CREATE TABLE activities(activity_id,name,date,activity_type,duration_seconds,distance_meters,avg_heart_rate,max_heart_rate,training_load,lap_splits_json,analysis,analyzed_at)")
            c.execute("DROP TABLE IF EXISTS daily_metrics"); c.execute("CREATE TABLE daily_metrics(date,hrv_last_night_avg,sleep_score,resting_hr,readiness_score,sleep_duration_s)")
            for t in ("plan_sessions", "chat_messages", "chat_prefs", "activities", "daily_metrics", "leads", "blocked_days", "plan_changelog"):
                c.execute(f"DELETE FROM {t}")
            for w in range(1, 5):  # cuatro semanas de 24 km
                for k in (0, 2, 4):
                    c.execute("INSERT INTO activities VALUES(?,'x',?,'running',2700,8000,145,160,70,NULL,NULL,NULL)", (f"{w}{k}", (M0 + timedelta(days=k - 7 * w)).isoformat()))
            c.execute("INSERT INTO activities VALUES('9','x',?,'running',2700,1000,145,160,70,NULL,NULL,NULL)", (D(-1),))
            c.execute("INSERT INTO leads VALUES(?,'','ok','')", (f"repaso {M0}",))
            self.wk = M0 + timedelta(days=14)
            c.executemany("INSERT INTO plan_sessions(id,date,kind,title,description,km_target,min_target) VALUES(?,?,?,?,'',?,50)", [
                (1, self.wk.isoformat(), "easy", "Suave 16 km", 16), (2, (self.wk + timedelta(days=2)).isoformat(), "easy", "Suave 15 km", 15),
                (3, (self.wk + timedelta(days=4)).isoformat(), "easy", "Suave 15 km", 15), (4, (self.wk + timedelta(days=7)).isoformat(), "test", "Test 5K", 9)])

    def go(self, *answers, **k):
        it = iter(answers)
        coach.ask = lambda p, s, *a: self.asked.append(p) or json.dumps(next(it))
        return lead.run(**k)

    def row(self, i):
        with store.conn() as c:
            return dict(c.execute("SELECT * FROM plan_sessions WHERE id=?", (i,)).fetchone())

    CUT = {"reply": "He **bajado** la semana", "ops": ["1 = suave 9", "2 = suave 9"]}

    def test_jump_is_fixed_without_asking_and_only_once(self):
        out = self.go(self.CUT)
        self.assertIn("He bajado la semana\n\nPlan actualizado", out)
        self.assertIn("46 km", self.asked[0])
        self.assertEqual((self.row(1)["km_target"], coach.history()[-1]["role"]), (9, "coach"))
        self.assertIsNone(self.go(self.CUT))
        self.assertEqual(len(self.asked), 1)

    def test_nothing_odd_costs_nothing(self):
        with store.conn() as c:
            c.execute("UPDATE plan_sessions SET km_target=5")
        self.assertIsNone(self.go())
        self.assertEqual(self.asked, [])

    def test_leaving_it_is_silent_and_not_repeated(self):
        self.assertIsNone(self.go({"reply": "Asi esta bien", "ops": []}))
        self.assertIsNone(self.go())
        self.assertEqual((len(self.asked), coach.history()), (1, []))

    def test_no_answer_is_retried_next_time(self):
        pin = self.row(4)["date"]
        memo.apply([f"objetivos/test | {pin} | FECHA FIJA {pin}: 5K con dorsal"])
        self.addCleanup(lambda: memo.apply(["x objetivos/test"]))
        bad = {"reply": "x", "ops": ["4 > " + D(40)]}
        self.assertIsNone(self.go(bad, bad, bad))     # con FECHA FIJA el test no se mueve sin permiso
        self.assertIn("permiso de ATLETA", self.asked[1])
        self.assertEqual(self.row(4)["status"], "planned")
        self.assertTrue(self.go(self.CUT))

    def test_free_test_moves_without_asking(self):
        self.assertIn("Test 5K", self.go({"reply": "Lo paso", "ops": ["4 > " + D(40), "1 = suave 9", "2 = suave 9"]}))
        self.assertEqual(self.row(4)["date"], D(40))

    def test_weekly_review_hears_once_what_is_left(self):
        half = {"reply": "He tocado algo", "ops": ["1 = suave 9"]}
        self.assertTrue(self.go(half, half, force=True))
        self.assertIn("sigue sin arreglar", self.asked[1])
        self.assertEqual(len(self.asked), 2)

    def test_override_is_the_coach_call(self):
        near = (self.wk + timedelta(days=5)).isoformat()
        ops = ["1 = umbral 3x2km@4:05-4:10 r90", f"+ {near} umbral 3x2km@4:05-4:10 r90"]
        self.assertIsNone(self.go(*[{"reply": "x", "ops": ops}] * 3))
        self.assertTrue(self.go({"reply": "x", "ops": ops, "override": "conviene"}, force=True))

    def test_timeline(self):
        with store.conn() as c:
            c.execute("INSERT INTO blocked_days(start_date,end_date,reason,note,status,created_at) VALUES(?,?,'gripe','','done','')", (D(-12), D(-9)))
            c.execute("INSERT INTO blocked_days(start_date,end_date,reason,note,status,created_at) VALUES(?,?,'gripe vieja','','done','')", (D(-400), D(-390)))
            c.execute("INSERT INTO plan_sessions(date,kind,title,description) VALUES(?,'rest','Vuelo a Atlanta','')", (D(3),))
            tl = "\n".join(lead.timeline(c))
        self.assertIn(f"{D(-12)} (12 dias atras): no pudo entrenar", tl)
        self.assertIn("(3 dias por delante): Vuelo a Atlanta", tl)
        self.assertNotIn("vieja", tl)


if __name__ == "__main__":
    unittest.main()
