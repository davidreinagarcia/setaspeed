"""python -m unittest test_party. BD temporal, sin agente ni Garmin."""
import json
import os
import tempfile
import time
import unittest
from datetime import date, datetime, timedelta

import store

store.DB = os.path.join(tempfile.mkdtemp(), "p.db")
store.init()
import athlete  # noqa: E402
import coach  # noqa: E402
import memo  # noqa: E402
import forge  # noqa: E402
import overload  # noqa: E402
import party  # noqa: E402
import planner  # noqa: E402
import reino  # noqa: E402

coach.init()
overload.init()
party.init()
D = lambda n: (date.today() + timedelta(days=n)).isoformat()  # noqa: E731
memo.ROOT = memo.Path(tempfile.mkdtemp())


class Noon(datetime):
    hour_now = 18

    @classmethod
    def now(cls, tz=None):
        return datetime(2030, 1, 1, cls.hour_now)


class T(unittest.TestCase):
    def setUp(self):
        self.asked = []
        Noon.hour_now = 18
        party.datetime = Noon
        planner.garmin_sync = lambda sync: []
        planner.log = lambda m: None
        coach.SEND = None
        coach.chat_prompt = lambda m, h, event=None: "P"
        athlete.refresh = lambda: None
        coach.ask = lambda p, s, *a: self.asked.append(p) or json.dumps(self.answer)
        with store.conn() as c:
            c.execute("DROP TABLE IF EXISTS activities"); c.execute("CREATE TABLE activities(activity_id,name,date,activity_type,duration_seconds,distance_meters,avg_heart_rate,max_heart_rate,training_load,lap_splits_json,analysis,analyzed_at)")
            c.execute("DROP TABLE IF EXISTS daily_metrics"); c.execute("CREATE TABLE daily_metrics(date,hrv_last_night_avg,hrv_status,sleep_score,resting_hr,readiness_score,sleep_duration_s)")
            for t in ("plan_sessions", "chat_messages", "chat_prefs", "activities", "daily_metrics", "parties", "blocked_days"):
                c.execute(f"DELETE FROM {t}")

    def put(self, *rows):
        with store.conn() as c:
            c.executemany("INSERT INTO plan_sessions(id,date,kind,title,km_target,min_target) VALUES(?,?,?,?,?,?)", [(i, D(n), k, t, km, 40) for i, n, k, t, km in rows])

    def rows(self):
        with store.conn() as c:
            return {r["id"]: dict(r) for r in c.execute("SELECT * FROM plan_sessions")}

    def live(self, n):
        return [r["title"] for r in self.rows().values() if r["date"] == D(n) and r["status"] != "skipped"]

    def read(self, t):
        with store.conn() as c:
            return party.read(c, t)

    def test_clear_phrases_cost_nothing(self):
        for t, n, lv in (("me voy de fiesta", 0, "bestia"), ("Esta noche salgo de fiesta", 0, "bestia"), ("mañana salimos de fiesta loca", 1, "bestia"), ("pasado mañana me voy de juerga", 2, "bestia"),
                         ("hoy salgo de fiesta pero tranqui", None, None), ("hoy salgo de fiesta tranqui, un par de copas", 0, "suave"), ("mañana por la noche hay fiesta", 1, "bestia"),
                         ("ayer salí de fiesta", -1, "bestia"), ("estoy de resaca", -1, "bestia"), ("vaya resaca tengo hoy", -1, "bestia"), ("esta noche salgo de fiesta, adapta el plan", 0, "bestia")):
            self.assertEqual(self.read(t), n if n is None else ("start", D(n), lv), t)
        wd = party.NAMES[(date.today() + timedelta(days=4)).weekday()]
        self.assertEqual(self.read(f"el {wd} me voy de fiesta"), ("start", D(4), "bestia"))
        self.assertEqual(self.read(f"el {int(D(9)[8:])} me voy de fiesta"), ("start", D(9), "bestia"))

    def test_the_rest_goes_to_the_coach(self):
        for t in ("¿puedo ir de fiesta mañana?", "salgo de fiesta y me duele la tibia", "hoy no salgo de fiesta, quiero correr 10k", "este finde me voy de fiesta", "voy de fiesta el 5 y el 7",
                  "la fiesta de ayer estuvo bien", "mañana hay reunión", "todos los sábados salgo de fiesta", "me voy de fiesta el sábado o el domingo", "hoy toca descanso"):
            self.assertIsNone(self.read(t), t)

    def test_after_midnight_belongs_to_the_night_before(self):
        Noon.hour_now = 2
        self.assertEqual(self.read("me voy de fiesta")[1], D(-1))
        self.assertEqual(self.read("esta noche salgo de fiesta")[1], D(-1))

    def test_wild_night_moves_the_plan(self):
        self.put((1, 1, "easy", "Suave 8 km", 8), (2, 2, "vo2max", "VO2max", 10), (3, 3, "rest", "Descanso", None), (4, 20, "easy", "Lejos", 9))
        text, ch, mood = coach.chat("esta noche me voy de fiesta", [])
        self.assertEqual((self.asked, mood, len(ch)), ([], "enfado", 2))
        self.assertEqual((self.live(1), self.live(2), self.live(3)), (["Descanso"], ["Descanso"], ["VO2max"]))
        self.assertEqual(self.live(20), ["Lejos"])
        self.assertIn("sin conducir", text)

    def test_second_day_easy_is_short(self):
        self.put((1, 2, "easy", "Suave 10 km", 10))
        coach.chat("esta noche me voy de fiesta", [])
        self.assertEqual((self.rows()[1]["km_target"], self.live(2)), (6.0, ["Suave 6 km"]))

    def test_quiet_night_touches_less(self):
        self.put((1, 1, "easy", "Suave 6 km", 6), (2, 2, "threshold", "Umbral", 10))
        self.assertEqual(coach.chat("hoy salgo de fiesta tranqui", [])[1], [])

    def test_hard_session_with_no_room_is_dropped(self):
        self.put((1, 2, "long", "Tirada", 14), *[(i, i, "easy", f"Suave {i}", 5) for i in range(3, 9)])
        coach.chat("esta noche me voy de fiesta", [])
        self.assertEqual(self.rows()[1]["status"], "skipped")

    def test_nothing_hard_lands_after_a_flight(self):
        self.put((1, 1, "long", "Progresivo 13 km", 13), (2, 2, "rest", "Vuelo a Atlanta", None))
        coach.chat("esta noche me voy de fiesta", [])
        self.assertEqual((self.rows()[1]["status"], self.live(2)), ("skipped", ["Vuelo a Atlanta"]))

    def test_done_run_and_flight_stay(self):
        self.put((1, 0, "easy", "Suave de hoy", 6), (2, 1, "rest", "Vuelo a Atlanta", None))
        with store.conn() as c:
            c.execute("INSERT INTO activities(activity_id,date,activity_type) VALUES('1',?,'running')", (D(0),))
        self.assertEqual(coach.chat("estoy de resaca", [])[1], [])
        self.assertEqual((self.live(0), self.live(1)), (["Suave de hoy"], ["Vuelo a Atlanta"]))

    def test_test_nearby_warns_then_gives_in(self):
        self.put((1, 1, "easy", "Suave 5 km", 5), (2, 2, "test", "Test 5K", 9))
        text, ch, mood = coach.chat("me voy de fiesta", [])
        self.assertIn("no es buena idea", text)
        self.assertEqual((ch, mood, self.live(1)), ([], "", ["Suave 5 km"]))
        with store.conn() as c:
            self.assertEqual(party.nights(c), {})
        text, ch, mood = coach.chat("me da igual, voy a salir", [])
        self.assertIn("tú mandas", text)
        self.assertNotIn("vuelve lo duro", text)
        self.assertEqual((mood, self.live(1), self.live(2), self.asked), ("enfado", ["Descanso"], ["Test 5K"], []))

    def test_warned_and_stays_home(self):
        self.put((2, 1, "race", "Carrera 10K", 10))
        coach.chat("me voy de fiesta", [])
        self.assertEqual(coach.chat("vale, me quedo", [])[1:], ([], ""))
        self.assertIsNone(self.read("me da igual"))

    def test_yes_means_nothing_without_a_warning(self):
        self.assertIsNone(self.read("sí"))

    def test_cancel_restores(self):
        self.put((1, 1, "easy", "Suave 8 km", 8), (2, 2, "vo2max", "VO2max", 10), (3, 3, "rest", "Descanso", None))
        coach.chat("esta noche me voy de fiesta", [])
        _, ch, _ = coach.chat("al final no salgo", [])
        self.assertEqual((self.live(1), self.live(2), self.live(3), len(ch)), (["Suave 8 km"], ["VO2max"], ["Descanso"], 2))
        with store.conn() as c:
            self.assertEqual(party.nights(c), {})

    def test_cancel_respects_later_changes(self):
        self.put((1, 1, "easy", "Suave 8 km", 8), (2, 2, "vo2max", "VO2max", 10))
        coach.chat("esta noche me voy de fiesta", [])
        with store.conn() as c:
            c.execute("UPDATE plan_sessions SET date=? WHERE id=2", (D(6),))
        coach.chat("al final no salgo", [])
        self.assertEqual((self.live(6), self.live(1)), (["VO2max"], ["Suave 8 km"]))

    def test_repeating_it_does_nothing(self):
        self.put((1, 1, "easy", "Suave 8 km", 8))
        coach.chat("esta noche me voy de fiesta", [])
        self.assertEqual(coach.chat("hoy salgo de fiesta", [])[1], [])

    def test_agent_field(self):
        self.put((1, 1, "easy", "Suave 8 km", 8), (2, 4, "easy", "Suave 9 km", 9))
        self.answer = {"reply": "Lo del examen, apuntado.", "ops": [], "party": {"date": D(0), "level": "bestia"}}
        text, ch, mood = coach.chat("salgo de fiesta y el jueves tengo examen", [])
        self.assertEqual((len(self.asked), mood, self.live(1)), (1, "enfado", ["Descanso"]))
        self.assertTrue(text.startswith("Lo del examen"))
        for bad in ({"date": "x"}, {"date": D(200)}, "si", None, {}):
            self.assertIsNone(party.from_agent(bad))

    def test_agent_cannot_skip_the_warning(self):
        self.put((2, 2, "test", "Test 5K", 9))
        self.assertIn("no es buena idea", party.from_agent({"date": D(0), "level": "bestia", "force": True})[0])

    def test_window(self):
        at = lambda n, h: int(datetime.fromisoformat(f"{D(n)}T{h:02d}:00").timestamp())  # noqa: E731
        self.put((1, 0, "easy", "Suave", 6), (2, 1, "rest", "Descanso", None))
        with store.conn() as c:
            self.assertEqual(party.window(c, D(0)), [at(0, 22), at(1, 6)])  # sin entrenar: a las 22:00
            self.assertEqual(party.window(c, D(1)), [at(1, 22), at(2, 6)])  # descanso: tambien
            c.execute("UPDATE plan_sessions SET status='done' WHERE id=1")
            self.assertEqual(party.window(c, D(0)), [at(0, 20), at(1, 6)])  # hecho: a las 20:00

    def test_window_follows_host_zone(self):
        old = os.environ.get("TZ")
        try:
            out = []
            for z in ("Europe/Madrid", "America/New_York"):
                os.environ["TZ"] = z
                time.tzset()
                with store.conn() as c:
                    out.append(party.window(c, "2027-01-20")[0])
            self.assertEqual(out[1] - out[0], 6 * 3600)
        finally:
            os.environ.pop("TZ") if old is None else os.environ.update(TZ=old)
            time.tzset()

    def test_party_night_is_not_fatigue(self):
        with store.conn() as c:
            c.executemany("INSERT INTO daily_metrics VALUES(?,?,'BALANCED',80,?,60,28000)", [(D(-i), 75 + i % 5, 52) for i in range(1, 40)])
            c.execute("INSERT INTO daily_metrics VALUES(?,40,'LOW',30,66,10,14000)", (D(0),))
            self.assertEqual((len(overload.body(c)), athlete.signals(c)[1] > 0), (2, True))
            c.execute("INSERT INTO parties VALUES(?,'bestia','on','[]','')", (D(-1),))
            self.assertEqual(overload.body(c), [])
            sig, red = athlete.signals(c)
            self.assertEqual((red, "FIESTA" in sig[0]), (0, True))
            self.assertTrue(all("no cuenta" in e["why"] for e in forge.embers(c, D(0))))
            rows = [{"date": r[0], "hrv": r[1], "sleep": r[2], "rhr": r[3]} for r in c.execute("SELECT date,hrv_last_night_avg,sleep_score,resting_hr FROM daily_metrics ORDER BY date")]
            w = reino.weather(rows, party.mornings(c))
            self.assertEqual((w["kind"], w["party"], reino.weather(rows)["kind"]), ("cloud", True, "storm"))


if __name__ == "__main__":
    unittest.main()
