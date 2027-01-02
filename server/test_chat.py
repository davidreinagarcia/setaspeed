"""python -m unittest test_chat. BD temporal, sin agente ni Garmin."""
import json
import os
import tempfile
import unittest
from datetime import date, timedelta

import store

store.DB = os.path.join(tempfile.mkdtemp(), "c.db")
store.init()
import athlete  # noqa: E402
import coach  # noqa: E402
import memo  # noqa: E402
import party  # noqa: E402
import planner  # noqa: E402

coach.init()
party.init()
D = lambda n: (date.today() + timedelta(days=n)).isoformat()  # noqa: E731
MON = 7 - date.today().weekday() + 28   # un lunes lejano
SPEC = {"kind": "easy", "km": 6, "note": "Con una amiga."}
memo.ROOT = memo.Path(tempfile.mkdtemp())


class T(unittest.TestCase):
    def setUp(self):
        self.sent, self.asked = [], []
        planner.garmin_sync = lambda sync: []
        coach.SEND = lambda a, b: self.sent.append(a) or (1, 0)
        coach.chat_prompt = lambda m, h: "P"
        athlete.refresh = lambda: None
        with store.conn() as c:
            c.execute("DROP TABLE IF EXISTS activities"); c.execute("CREATE TABLE activities(activity_id,name,date,activity_type,duration_seconds,distance_meters,avg_heart_rate,max_heart_rate,training_load,lap_splits_json,training_effect_label,raw_json,analysis,analyzed_at)")
            c.execute("DROP TABLE IF EXISTS daily_metrics"); c.execute("CREATE TABLE daily_metrics(date,hrv_last_night_avg,sleep_score,resting_hr,readiness_score)")
            for t in ("plan_sessions", "chat_messages", "chat_prefs"):
                c.execute(f"DELETE FROM {t}")
            c.executemany("INSERT INTO plan_sessions(id,date,kind,title,km_target,min_target) VALUES(?,?,?,?,?,?)", [
                (1, D(0), "gym_lower", "Fuerza", None, 40), (2, D(2), "easy", "Suave 6 km", 6, 33), (3, D(3), "rest", "Descanso", None, None),
                (4, D(MON), "vo2max", "VO2max", 10, 50), (5, D(MON + 1), "race", "Carrera", 10, 50)])   # choque previo y lejano

    def run_chat(self, *answers):
        it = iter(answers)
        coach.ask = lambda p, s, *a: self.asked.append(p) or json.dumps(next(it))
        return coach.chat("hoy corro con una amiga", [])

    def rows(self):
        with store.conn() as c:
            return {r["id"]: dict(r) for r in c.execute("SELECT * FROM plan_sessions")}

    def test_old_clash_does_not_block(self):
        text, ch, _ = self.run_chat({"reply": "Hecho", "ops": [{"op": "skip", "id": 1}, {"op": "add", "date": D(0), "spec": SPEC}]})
        self.assertEqual((text, len(self.asked), len(ch)), ("Hecho", 1, 2))
        self.assertEqual(self.rows()[1]["status"], "skipped")
        self.assertEqual(self.sent, [D(0)])

    def test_update_line_changes_everything(self):
        with store.conn() as c:
            c.execute("UPDATE plan_sessions SET steps_json=? WHERE id=2", (json.dumps(store.easy(13)),))
        _, ch, _ = self.run_chat({"reply": "Hecho", "ops": [{"op": "update", "id": 2, "spec": "tirada 7 | Suelto."}]})
        r = self.rows()[2]
        self.assertEqual((r["kind"], r["title"], r["km_target"], r["description"], json.loads(r["steps_json"])[0]["dist_m"], len(ch)), ("long", "Tirada larga 7 km", 7, "Suelto.", 7000, 1))

    def test_op_lines(self):
        r = planner.read_op
        self.assertEqual(r("35 = suave 7 | Suelto."), {"op": "update", "id": 35, "spec": "suave 7 | Suelto."})
        self.assertEqual(r("35 > 2027-01-05"), {"op": "move", "id": 35, "to": "2027-01-05"})
        self.assertEqual(r("35 x no cabe"), {"op": "skip", "id": 35, "reason": "no cabe"})
        self.assertEqual(r("+ 2027-01-14 cuestas 8x60s r120"), {"op": "add", "date": "2027-01-14", "spec": "cuestas 8x60s r120"})
        out = coach.parse('{"reply":"a","ops":["1 x","quita el jueves"],"proposal":{"text":"b","ops":["2 = descanso"]}}')
        self.assertEqual([out["ops"][0]["op"], out["proposal"]["ops"][0]["spec"]], ["skip", "descanso"])
        with store.conn() as c:
            self.assertTrue(planner.simulate(c, out["ops"])[2])    # la linea que no se entiende se rechaza, no se ignora

    def test_dates(self):
        t, wd = date.today(), date.today().weekday()
        self.assertEqual(athlete.dates_in("mañana no puedo"), {t + timedelta(days=1)})
        self.assertEqual(athlete.dates_in("pasado mañana"), {t + timedelta(days=2)})
        self.assertEqual(athlete.dates_in("el jueves por la mañana"), {t + timedelta(days=(3 - wd) % 7)})
        x = t + timedelta(days=40)
        for s in (f"{x.day}/{x.month}", f"el {x.day} de {athlete.MONTHS[x.month - 1]}"):
            self.assertEqual(athlete.dates_in(s), {x})
        self.assertEqual(athlete.dates_in("¿cómo voy? hice 10 km"), set())
        self.assertEqual(athlete.dates_in("31/2"), set())

    def test_quick(self):
        with store.conn() as c:
            c.execute("UPDATE plan_sessions SET description='Suelto.' WHERE id=2")
        self.assertIn("**Suave 6 km**, 33 min.", athlete.quick("¿Qué me toca pasado mañana?"))
        for s in ("¿qué toca mañana si estoy cansado?", "cambia lo de pasado mañana", "que tal hoy", "qué toca la semana que viene"):
            self.assertIsNone(athlete.quick(s), s)
        text, ch, _ = coach.chat("que toca pasado mañana", [])
        self.assertEqual((ch, self.asked), ([], []))
        self.assertIn("Suelto.", text)

    def test_fixed_is_stable(self):
        self.assertEqual(coach.fixed(), coach.fixed())
        self.assertNotIn(date.today().isoformat(), coach.fixed())    # una fecha aqui tiraria la cache cada dia

    def test_retries_then_override(self):
        two = [{"op": "add", "date": D(0), "spec": SPEC}]    # doblaria con la fuerza
        text, ch, _ = self.run_chat({"reply": "A", "ops": two}, {"reply": "B", "ops": two, "override": "ATLETA quiere las dos"})
        self.assertEqual((text, len(ch)), ("B", 1))
        self.assertIn("NO VALE POR", self.asked[1])

    def test_never_applies_garbage(self):
        bad = {"reply": "Hecho", "ops": [{"op": "skip", "id": 999}], "override": "porque si"}
        text, ch, _ = self.run_chat(bad, bad, bad)
        self.assertIn("no he cambiado nada", text)
        self.assertEqual((ch, self.rows()[1]["status"]), ([], "planned"))

    def test_rest_gives_way(self):
        self.run_chat({"reply": "Hecho", "ops": [{"op": "move", "id": 2, "to": D(3)}]})
        self.assertEqual((self.rows()[2]["date"], self.rows()[3]["status"]), (D(3), "skipped"))

    def test_newlines(self):
        self.assertEqual(coach.parse('{"reply":"uno\ndos"}')["reply"], "uno\ndos")

    def test_fetch_then_answer(self):
        text, _, mood = self.run_chat({"need": ["tema:carga", "plan", "../../etc/passwd"]}, {"reply": "Ya", "mood": "enfado", "ops": [{"op": "skip", "id": 1}]})
        self.assertEqual((text, mood, len(self.asked)), ("Ya", "enfado", 2))
        self.assertIn("# Carga y lesión", self.asked[1])
        self.assertIn("no esta en el catalogo", self.asked[1])
        self.assertEqual(self.run_chat({"reply": "Solo pregunto", "mood": "enfado"})[2], "")   # sin cambios no hay enfado
        self.assertIn("no he cambiado nada", self.run_chat(*[{"need": ["plan"]}] * 6)[0])      # no se queda pidiendo siempre

    def test_race_week_activation(self):
        with store.conn() as c:
            c.execute("UPDATE plan_sessions SET date=? WHERE id=5", (D(MON + 5),))
            self.assertEqual(planner.simulate(c, [])[2], [])
            c.execute("UPDATE plan_sessions SET kind='threshold' WHERE id=5")
            self.assertEqual(len(planner.simulate(c, [])[2]), 1)

    def test_recover(self):
        coach.say("user", "hola")
        coach.recover()
        coach.recover()
        self.assertEqual([m["role"] for m in coach.history()], ["user", "coach"])


class Frugal(unittest.TestCase):
    def test_one_core_for_every_job(self):
        """Un solo sistema para todo: si alguien vuelve a hacer uno propio, se pierde la cache comun."""
        import inspect
        import generator
        for f in (coach.think, planner.replan, generator.work):
            self.assertIn("fixed()", inspect.getsource(f))
        self.assertLess(len(coach.fixed()), 20500)
        self.assertNotIn("http", generator.know())

    def test_low_effort_only_for_plain_questions(self):
        for m in ("¿Cómo me ves hoy?", "¿Por qué toca umbral el martes?"):
            self.assertTrue(coach.ASKING.match(m), m)
        for m in ("Hoy no puedo, ¿qué hago?", "cambia el jueves", "Estoy malo. ¿Corro?", "¿Me quitas el martes?"):
            self.assertFalse(coach.ASKING.match(m), m)

    def test_far_plan_goes_first_time(self):
        for m in ("los lunes tengo clase", "cada jueves salgo con el club"):
            self.assertTrue(coach.LONG.search(m), m)
        self.assertFalse(coach.LONG.search("mañana no puedo correr"))

    def test_same_data_same_summary(self):
        import os
        import tempfile
        calls, old = [], (coach.SUMMARY_F, coach.ask, coach.athlete_mini)
        try:
            coach.SUMMARY_F = os.path.join(tempfile.mkdtemp(), "s.json")
            coach.ask = lambda p, s, *a, **k: calls.append(p) or "texto"
            coach.athlete_mini = lambda: "datos"
            coach.keep_status({"estado": "del repaso"})
            self.assertEqual((coach.summary(force=True)["text"], len(calls)), ("del repaso", 0))
            coach.athlete_mini = lambda: "otros"
            self.assertEqual((coach.summary(force=True)["text"], len(calls)), ("texto", 1))
        finally:
            coach.SUMMARY_F, coach.ask, coach.athlete_mini = old


if __name__ == "__main__":
    unittest.main()
