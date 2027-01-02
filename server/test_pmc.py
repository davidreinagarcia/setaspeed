"""python -m unittest test_pmc. Forma, fatiga y estado con una BD de prueba."""
import json
import math
import os
import tempfile
import unittest
from datetime import date, timedelta

import store

store.DB = os.path.join(tempfile.mkdtemp(), "p.db")
import pmc  # noqa: E402
import reino  # noqa: E402

T0 = date(2026, 9, 1)


class T(unittest.TestCase):
    def setUp(self):
        with store.conn() as c:
            c.execute("DROP TABLE IF EXISTS activities")
            for x in ("plan_sessions", "extra_loads", "lt_history"):
                c.execute(f"DROP TABLE IF EXISTS {x}")
            c.execute("DROP TABLE IF EXISTS activities"); c.execute("CREATE TABLE activities(date,activity_type,duration_seconds,avg_heart_rate,lap_splits_json,activity_id)")
            c.execute("CREATE TABLE plan_sessions(date,kind,title,km_target,min_target,status)")

    def put(self, sql, *v):
        with store.conn() as c:
            c.execute(sql, v)

    def get(self, t=T0):
        with store.conn() as c:
            return pmc.series(c, t)

    def test_hour_at_threshold_is_100(self):
        self.assertAlmostEqual(pmc.tss(3600, reino.LT_HR), 100)
        self.assertIsNone(pmc.tss(3600, None))

    def test_laps_beat_the_mean_only_if_they_cover_the_run(self):
        laps = json.dumps({"lapDTOs": [{"duration": 1800, "averageHR": reino.LT_HR}, {"duration": 1800, "averageHR": reino.LT_HR / 2}]})
        self.assertAlmostEqual(pmc.tss(3600, reino.LT_HR * .75, laps), 62.5)
        self.assertAlmostEqual(pmc.tss(7200, reino.LT_HR, laps), 200)

    def test_one_run_decays_and_state_is_the_eve(self):
        d = (T0 - timedelta(days=1)).isoformat()
        self.put("INSERT INTO activities(date,activity_type,duration_seconds,avg_heart_rate,lap_splits_json) VALUES(?,?,?,?,?)", d, "running", 3600, reino.LT_HR, None)
        past, _ = self.get()
        self.assertEqual((past[-2]["tss"], past[-2]["tsb"]), (100, 0))
        ctl, atl = 100 * (1 - math.exp(-1 / 42)), 100 * (1 - math.exp(-1 / 7))
        self.assertAlmostEqual(past[-2]["ctl"], ctl, 1)
        self.assertAlmostEqual(past[-1]["tsb"], ctl - atl, 1)
        self.assertLess(past[-1]["atl"], past[-2]["atl"])

    def test_plan_ahead_counts_once(self):
        t, m = T0.isoformat(), (T0 + timedelta(days=1)).isoformat()
        self.put("INSERT INTO plan_sessions VALUES(?,?,?,?,?,?)", t, "easy", "Suave", 10, 55, "sent")
        self.put("INSERT INTO plan_sessions VALUES(?,?,?,?,?,?)", m, "race", "10K", 10, 38, "planned")
        self.put("INSERT INTO plan_sessions VALUES(?,?,?,?,?,?)", m, "gym_upper", "Gym", None, 60, "planned")
        past, ahead = self.get()
        self.assertEqual(past[-1]["tss"], 0)
        self.assertEqual(len(ahead), 1)
        self.assertLess(ahead[0]["tsb"], 0)      # lo de hoy pendiente si cansa para mañana
        self.assertEqual(ahead[0]["tss"], round(39 / 60 * pmc.PER_HOUR["race"] + pmc.GYM))
        self.put("INSERT INTO activities(date,activity_type,duration_seconds,avg_heart_rate,lap_splits_json) VALUES(?,?,?,?,?)", t, "running", 3300, 150, None)
        past2, ahead2 = self.get()
        self.assertGreater(past2[-1]["tss"], 50)
        self.assertLess(abs(ahead2[0]["tsb"] - ahead[0]["tsb"]), 3)
        with store.conn() as c:
            self.assertIn("llegaria al 10K", "\n".join(pmc.lines(c, T0)))

    def test_garmin_extras_count_once_and_use_the_threshold_of_the_day(self):
        import loads
        t, a = T0.isoformat(), {"activityId": 7, "startTimeLocal": T0.isoformat() + " 09:30:00", "activityType": {"typeKey": "strength_training"}, "duration": 3600, "averageHR": 90}
        self.put("INSERT INTO plan_sessions VALUES(?,?,?,?,?,?)", t, "gym_upper", "Gym", None, 60, "planned")
        with store.conn() as c:
            loads.save(c, [a, a, {"activityId": 8, "startTimeLocal": t, "duration": 3600, "averageHR": None}])
            loads.save_lt(c, [("2026-08-01", 180), ("2026-09-02", 190), ("2026-09-01", 40), (None, None)])
        past, ahead = self.get()
        self.assertEqual((past[-1]["tss"], ahead), (25, []))
        self.put("INSERT INTO activities VALUES(?,?,?,?,?,?)", t, "running", 3600, 180, None, "7")  # ya esta en activities: no se suma dos veces
        self.assertEqual(self.get()[0][-1]["tss"], 100)

    def test_gym_ticked_by_hand_counts_as_average(self):
        self.put("INSERT INTO plan_sessions VALUES(?,?,?,?,?,?)", T0.isoformat(), "gym_lower", "Gym", None, 60, "done")
        self.assertEqual(self.get()[0][-1]["tss"], pmc.GYM)

    def test_zones(self):
        self.assertEqual([pmc.zone(v) for v in (25, 8, 0, -10, -11, -30, -31)], ["muy descansado", "fresco", "equilibrado", "equilibrado", "cargando", "cargando", "muy cargado"])

    def test_empty(self):
        past, ahead = self.get()
        self.assertEqual((past[-1]["ctl"], ahead), (0, []))


if __name__ == "__main__":
    unittest.main()
