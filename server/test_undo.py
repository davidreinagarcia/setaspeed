"""python -m unittest test_undo. BD temporal, sin agente ni Garmin."""
import json
import os
import tempfile
import unittest
from datetime import date, timedelta

import store

store.DB = os.path.join(tempfile.mkdtemp(), "u.db")
store.init()
import athlete  # noqa: E402
import coach  # noqa: E402
import memo  # noqa: E402
import party  # noqa: E402
import planner  # noqa: E402
import undo  # noqa: E402

coach.init()
party.init()
D = lambda n: (date.today() + timedelta(days=n)).isoformat()  # noqa: E731
memo.ROOT = memo.Path(tempfile.mkdtemp())


class T(unittest.TestCase):
    def setUp(self):
        self.asked, self.synced, self.sent = [], [], []
        planner.garmin_sync = lambda s: self.synced.extend(s) or []
        planner.log = lambda m: None
        coach.SEND = lambda a, b: self.sent.append(a) or (1, 0)
        coach.chat_prompt = lambda m, h, event=None, whole=False: m
        athlete.refresh = lambda: None
        with store.conn() as c:
            c.execute("DROP TABLE IF EXISTS activities"); c.execute("CREATE TABLE activities(activity_id,name,date,activity_type,duration_seconds,distance_meters,avg_heart_rate,max_heart_rate,training_load,lap_splits_json,training_effect_label,raw_json,analysis,analyzed_at)")
            c.execute("DROP TABLE IF EXISTS daily_metrics"); c.execute("CREATE TABLE daily_metrics(date,hrv_last_night_avg,sleep_score,resting_hr,readiness_score,sleep_duration_s)")
            for t in ("plan_sessions", "undos", "parties", "chat_prefs"):
                c.execute(f"DELETE FROM {t}")
            c.executemany("INSERT INTO plan_sessions(id,date,kind,title,description,km_target,min_target,steps_json,status,garmin_workout_id) VALUES(?,?,?,?,'nota',?,50,?,?,?)", [
                (1, D(2), "easy", "Suave 8 km", 8, '[{"dist_m": 8000}]', "sent", "w1"), (2, D(4), "easy", "Suave 9 km", 9, "[]", "planned", None), (3, D(6), "test", "Test 5K", 9, "[]", "planned", None)])

    def chat(self, msg, *answers):
        it = iter(answers)
        coach.ask = lambda p, s, *a: self.asked.append(p) or json.dumps(next(it))
        return coach.chat(msg, [])

    def rows(self):
        with store.conn() as c:
            return {r["id"]: (r["date"], r["title"], r["km_target"], r["steps_json"], r["status"]) for r in c.execute("SELECT * FROM plan_sessions WHERE status!='skipped' AND kind!='rest'")}

    def test_wipe_and_back_without_agent(self):
        was = self.rows()
        self.chat("borra todo", {"reply": "Hecho", "ops": ["1 x fuera", "2 x fuera", "3 x fuera"]})
        self.assertEqual(self.rows(), {})
        text, ch, _ = self.chat("¡Recupera el plan, por favor!")
        self.assertEqual((len(self.asked), len(ch)), (1, 3))
        now = self.rows()
        self.assertEqual({i: v[:4] for i, v in now.items()}, {i: v[:4] for i, v in was.items()})
        self.assertIn(D(2), self.sent)

    def test_layers_and_new_sessions(self):
        self.chat("a", {"reply": "x", "ops": ["1 = suave 5", f"+ {D(3)} suave 4"]})
        self.chat("b", {"reply": "x", "ops": ["2 = suave 6"]})
        self.assertIn("vuelve Suave 9 km", self.chat("déjalo como estaba")[1][0])
        self.assertEqual(self.rows()[1][2], 5)
        self.chat("deshaz lo último")
        self.assertEqual({i: v[1] for i, v in self.rows().items()}, {1: "Suave 8 km", 2: "Suave 9 km", 3: "Test 5K"})

    def test_later_change_is_respected(self):
        self.chat("a", {"reply": "x", "ops": ["1 = suave 5", "2 = suave 5"]})
        with store.conn() as c:
            c.execute("UPDATE plan_sessions SET status='done' WHERE id=1")
        self.chat("deshazlo")
        self.assertEqual((self.rows()[1][2], self.rows()[2][2]), (5, 9))

    def test_agent_picks_the_number(self):
        self.chat("a", {"reply": "x", "ops": ["1 = suave 5"]})
        self.chat("b", {"reply": "x", "ops": ["2 = suave 6"]})
        with store.conn() as c:
            ids = [r["id"] for r in undo.last(c, 2)]
            self.assertIn("Suave 8 km", " ".join(undo.lines(c)))
        text, ch, _ = self.chat("el cambio del suave de 8, ese no me gusta", {"reply": "Vuelve", "undo": 999, "ops": []}, {"reply": "Vuelve", "undo": ids[1], "ops": []})
        self.assertEqual((text, self.rows()[1][2], self.rows()[2][2]), ("Vuelve", 8, 6))

    def test_other_phrases_go_to_the_coach(self):
        for m in ("no lo dejes como estaba", "deja el martes como estaba", "¿como estaba el plan?", "deshaz la fiesta del sabado y pon series"):
            self.assertIsNone(undo.quick(m), m)
        self.assertIsNone(undo.quick("deshazlo"))   # nada guardado

    def test_last_thing_was_a_party(self):
        self.chat("a", {"reply": "x", "ops": ["2 = suave 6"]})
        with store.conn() as c:
            c.execute("UPDATE undos SET at='2020-01-01 00:00:00'")
        party.start(D(1), "bestia")
        self.assertIn("no hay fiesta", self.chat("déjalo como estaba")[0])
        self.assertEqual((self.rows()[1][1], self.rows()[2][2]), ("Suave 8 km", 6))

    def test_party_keeps_what_was_just_decided(self):
        with store.conn() as c:
            c.execute("DELETE FROM plan_sessions WHERE id=3")
        text, ch, mood = self.chat("con mocos, fiesta y el dia despues tirada", {"reply": "Vale", "mood": "", "ops": ["1 = tirada 7"], "party": {"date": D(1), "level": "bestia"}})
        self.assertEqual((self.rows()[1][0], self.rows()[1][1], mood), (D(2), "Tirada larga 7 km", ""))
        self.assertIn("como acabamos de hablar", text)
        self.assertNotIn("nada de entrenar", text)

    def test_party_the_night_before_the_test(self):
        text = party.ask_or_start(D(5), "bestia", True)[0]
        self.assertIn("es mañana mismo", text)
        self.assertNotIn("La víspera", text)
        self.assertNotIn("Mañana siguiente", text)


if __name__ == "__main__":
    unittest.main()
