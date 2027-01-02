"""python -m unittest test_estado. BD temporal, sin agente ni Garmin."""
import json
import os
import tempfile
import unittest
from datetime import date, timedelta

import store

store.DB = os.path.join(tempfile.mkdtemp(), "e.db")
store.init()
import coach  # noqa: E402
import estado  # noqa: E402
import memo  # noqa: E402
import overload  # noqa: E402
import workout  # noqa: E402

coach.init()
overload.init()
memo.ROOT = memo.Path(tempfile.mkdtemp())
T0 = date.today()
M0 = estado.monday(T0)
D = lambda n: (T0 + timedelta(days=n)).isoformat()  # noqa: E731


def laps(*p):
    """(segundos por km, pulso[, tipo])"""
    return json.dumps({"lapDTOs": [{"intensityType": (x + ("ACTIVE",))[2], "duration": x[0], "distance": 1000, "averageSpeed": 1000 / x[0], "averageHR": x[1], "maxHR": x[1] + 5} for x in p]})


class Base(unittest.TestCase):
    def setUp(self):
        self.c = store.conn()
        self.c.isolation_level = None
        self.addCleanup(self.c.close)
        self.c.execute("DROP TABLE IF EXISTS activities"); self.c.execute("CREATE TABLE activities(activity_id,name,date,activity_type,duration_seconds,distance_meters,avg_heart_rate,max_heart_rate,training_load,"
                       "lap_splits_json,training_effect_label,raw_json,training_effect_aerobic,rpe,analysis,analyzed_at)")
        self.c.execute("DROP TABLE IF EXISTS daily_metrics"); self.c.execute("CREATE TABLE daily_metrics(date,hrv_last_night_avg,sleep_score,resting_hr,readiness_score,sleep_duration_s)")
        for t in ("activities", "daily_metrics", "plan_sessions", "chat_messages"):
            self.c.execute(f"DELETE FROM {t}")
        import watch_night
        watch_night.init()
        self.n = 0

    def run_(self, day, km, hr=150, l=None, s=330):
        self.n += 1
        self.c.execute("INSERT INTO activities(activity_id,name,date,activity_type,duration_seconds,distance_meters,avg_heart_rate,training_load,lap_splits_json,training_effect_aerobic) VALUES(?,'x',?,'running',?,?,?,70,?,3.1)",
                       (str(self.n), day, km * s, km * 1000, hr, l))

    def plan(self, day, line):
        b = workout.build(line)
        self.c.execute("INSERT INTO plan_sessions(date,kind,title,description,km_target,min_target,steps_json) VALUES(?,?,?,?,?,?,?)",
                       (day, b["kind"], b["title"], b["description"], b["km_target"], b["min_target"], json.dumps(b["steps"])))

    def weeks(self, *kms):
        for i, km in enumerate(reversed(kms), 1):
            for k in (0, 2, 5):
                self.run_((M0 - timedelta(days=7 * i - k)).isoformat(), km / 3)


class Done(Base):
    def one(self):
        return estado.hecho(self.c, T0 - timedelta(days=9), T0)[0]

    def test_moved_session_counts(self):
        self.plan(D(-6), "umbral 4x1km@4:05-4:12 r90")
        self.run_(D(-4), 8, 165, laps((340, 150), *[(247, 176)] * 4, (350, 150)))
        x = self.one()
        self.assertTrue(x["say"].startswith("clavada (el"))

    def test_running_is_not_doing_it(self):
        self.plan(D(-6), "umbral 4x1km@4:05-4:12 r90")
        self.run_(D(-6), 7, 158, laps(*[(300, 158)] * 7))
        self.assertEqual(self.one()["say"], "corrio, pero otra cosa")

    def test_too_fast_is_said(self):
        self.plan(D(-6), "umbral 4x1km@4:05-4:12 r90")
        self.run_(D(-6), 8, 170, laps(*[(225, 185)] * 4))
        self.assertIn("mas rapida", self.one()["say"])

    def test_easy(self):
        self.plan(D(-6), "suave 8")
        self.run_(D(-6), 8, 168)
        self.assertIn("pasada de pulso (168)", self.one()["say"])

    def test_one_run_one_session(self):
        self.plan(D(-6), "suave 8")
        self.plan(D(-5), "suave 8")
        self.run_(D(-6), 8, 150)
        self.assertEqual([x["say"] for x in estado.hecho(self.c, T0 - timedelta(days=9), T0)], ["clavada", "no hecha"])

    def test_bank(self):
        self.run_(D(-3), 4, 160, laps((330, 150), (300, 165), (247, 178), (222, 188)))
        self.assertEqual(estado.banco(self.c, T0 - timedelta(days=5), T0), {"suave": 6, "gris": 5, "umbral": 4, "ritmo10k": 0, "vo2": 4})

    def test_measured_beats_watch(self):
        self.plan(D(-8), "test 5")
        self.run_(D(-8), 8, 180, laps((330, 150, "WARMUP"), *[(222, 188)] * 5, (360, 150, "COOLDOWN")))
        self.assertEqual((round(estado.five(self.c, {"pred": {"5k": "18:14"}})[0]), estado.measured(self.c)[0]), (1110, D(-8)))


class Week(Base):
    def test_base_ignores_spikes_and_stops(self):
        self.weeks(28, 28, 28, 28, 28, 28, 28, 60)
        self.assertLess(estado.base(self.c), 30)
        self.c.execute("DELETE FROM activities")
        self.weeks(45, 45, 45, 45, 10, 10, 10, 10)
        self.assertLessEqual(estado.base(self.c), 12.6)     # tras un paron no se vuelve donde se estaba

    def verdict(self, body=True, done=True, answer=None):
        old = estado._cuerpo, estado._cumple, estado._respuesta
        estado._cuerpo, estado._cumple, estado._respuesta = lambda c: (body, ""), lambda c, t: (done, ""), lambda c: (answer, "")
        try:
            return estado.veredicto(self.c)
        finally:
            estado._cuerpo, estado._cumple, estado._respuesta = old

    def test_verdict(self):
        self.weeks(*[30] * 8)
        self.assertEqual([self.verdict(*a)["go"] for a in ((True, True, None), (True, False, True), (False, False, True), (True, None, None), (False, True, True))],
                         ["PROGRESA", "MANTEN", "BAJA", "MANTEN", "MANTEN"])
        self.assertEqual(self.verdict()["km"], 33)
        self.assertIn("nada fuerte", estado.estimulo("CONSTRUCCION", self.verdict(False)))

    def test_deload_after_three_growing_weeks_and_spike(self):
        self.weeks(30, 30, 30, 30, 30, 32, 34, 36)
        self.assertEqual(self.verdict()["go"], "BAJA")
        self.c.execute("DELETE FROM activities")
        self.weeks(28, 28, 28, 28, 28, 28, 28, 45)
        self.assertEqual(self.verdict()["go"], "MANTEN")

    def test_phase(self):
        m = {"pred": {"5k": "18:14"}}
        self.weeks(*[36] * 8)
        self.assertEqual(estado.fase(self.c, m)[0], "CONSTRUCCION")     # el reloj no abre la puerta: hace falta medirlo
        self.plan(D(-8), "test 5")
        self.run_(D(-8), 5, 188, laps(*[(222, 188)] * 5))
        self.assertEqual(estado.fase(self.c, m)[0], "ESPECIFICO")
        memo.apply([f"objetivos/diez | {D(10)} | FECHA FIJA {D(10)}: 10K con dorsal"])
        self.addCleanup(lambda: memo.apply(["x objetivos/diez"]))
        self.assertEqual((estado.fase(self.c, m)[0], estado.fijas()), ("AFINADO", {D(10)}))


class Audit(Base):
    def bad(self):
        return estado.audita(self.c, self.c.execute("SELECT * FROM plan_sessions").fetchall())

    def test_clean_plan(self):
        self.weeks(*[30] * 8)
        for w in range(1, 4):
            for k, x in ((0, "umbral 4x1km@4:05-4:12 r90"), (2, "suave 8"), (5, "tirada 11")):
                self.plan((M0 + timedelta(days=7 * w + k)).isoformat(), x)
        self.assertEqual(self.bad(), {})

    def test_moving_window_sees_what_the_calendar_week_hides(self):
        self.weeks(*[28] * 8)
        for k, km in ((3, 10), (5, 10), (6, 10), (7, 10), (9, 10)):
            self.plan((M0 + timedelta(days=7 + k)).isoformat(), f"suave {km}")
        self.assertIn("movil", self.bad())

    def test_long_and_fresh(self):
        self.weeks(*[30] * 8)
        self.plan(D(9), "tirada 16")
        self.plan(D(13), "test 5")
        self.assertEqual({k.split()[0] for k in self.bad()}, {"tirada", "tirada_antes"})

    def test_judge_returns_it_and_override_passes(self):
        self.weeks(*[30] * 8)
        ops = [{"op": "add", "date": D(4), "spec": "tirada 20"}]
        self.assertTrue(any("auditor" in e for e in coach.judge(self.c, {"ops": ops})[2]))
        self.assertEqual(coach.judge(self.c, {"ops": ops, "override": "lo quiere ATLETA"})[2], [])


class Small(Base):
    def test_bonus(self):
        b = workout.build("bonus suave 5 | Solo si apetece")
        self.assertEqual((b["title"], b["kind"], b["km_target"]), ("Bonus: Suave 5 km", "easy", 5))
        for x in ("bonus umbral 4x1km@4:05-4:12 r90", "bonus tirada 12", "bonus descanso"):
            with self.assertRaises(ValueError):
                workout.build(x)

    def test_routine_run_costs_nothing_and_hot_run_does(self):
        self.plan(D(0), "suave 8")
        self.run_(D(0), 8, 149)
        self.c.commit()
        calls = []
        old, coach.ask = coach.ask, lambda *a, **k: calls.append(1) or "del agente"
        try:
            self.assertIn("Calidad:", coach.analyze_activity("1"))
            self.assertEqual(calls, [])
            self.c.execute("UPDATE activities SET analysis=NULL,avg_heart_rate=168")
            self.c.commit()
            self.assertEqual((coach.analyze_activity("1"), len(calls)), ("del agente", 1))
        finally:
            coach.ask = old


if __name__ == "__main__":
    unittest.main()
