"""python -m unittest test_sensors"""
import json
import os
import sqlite3
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone

import store

store.DB = os.path.join(tempfile.mkdtemp(), "s.db")
import sensors  # noqa: E402

T = date.today()


def lap(g, v=3.4, m=1000):
    return {"distance": m, "groundContactTime": g, "averageSpeed": v}


class C(unittest.TestCase):
    def setUp(self):
        self.c = sqlite3.connect(":memory:")
        self.c.row_factory = sqlite3.Row
        self.c.execute("DROP TABLE IF EXISTS activities"); self.c.execute("CREATE TABLE activities(activity_id,date,activity_type,distance_meters,duration_seconds,avg_heart_rate,training_effect_label,raw_json,lap_splits_json)")
        self.c.execute("CREATE TABLE plan_sessions(date,km_target,status)")
        self.c.execute("CREATE TABLE lt_history(date,hr)")
        self.c.execute("INSERT INTO lt_history VALUES('2026-12-24',184)")
        sensors.tables(self.c)

    def run_(self, i, hr=167, rpe=30, strap=True, label="", **s):
        raw = {"summaryDTO": {"directWorkoutRpe": rpe, "impactLoad": 10000, "startTimeGMT": "2026-12-31T06:57:52.0", **s}, "metadataDTO": {"sensors": [{"antplusDeviceType": "HEART_RATE"}] if strap else None}}
        self.c.execute("INSERT INTO activities VALUES(?,?,?,?,?,?,?,?,?)", (str(i), (T - timedelta(days=i)).isoformat(), "running", 10000, 3000, hr, label, json.dumps(raw), None))
        return self.c.execute("SELECT * FROM activities WHERE activity_id=?", (str(i),)).fetchone()

    def test_weather(self):
        r = self.run_(1)
        w = {"temp": 57, "apparentTemp": 50, "dewPoint": 41, "relativeHumidity": 55, "windSpeed": 14, "issueDate": "2026-12-31T07:00:00.000+00:00"}
        sensors.save_weather(self.c, 1, w, "2026-12-31T06:57:52.0")
        self.assertEqual({k: sensors.one(self.c, r)["weather"][k] for k in ("temp", "feels", "wind")}, {"temp": 14, "feels": 10, "wind": 23})
        sensors.save_weather(self.c, 1, w, "2026-12-31T12:00:00.0")  # observacion de otra hora: no vale
        self.assertNotIn("weather", sensors.one(self.c, r))
        sensors.save_weather(self.c, 1, {}, None)
        self.assertNotIn("weather", sensors.one(self.c, r))

    def test_effort(self):
        self.assertTrue(sensors.one(self.c, self.run_(1), 184)["effort_gap"])
        self.assertFalse(sensors.one(self.c, self.run_(2, hr=145), 184)["effort_gap"])
        self.assertFalse(sensors.one(self.c, self.run_(3, rpe=70), 184)["effort_gap"])
        self.assertNotIn("effort_gap", sensors.one(self.c, self.run_(4), None))

    def test_drift(self):
        self.assertEqual(sensors.drift([lap(240)] * 3 + [lap(250)] * 3 + [lap(264)] * 3), 10.0)
        self.assertIsNone(sensors.drift([lap(240)] * 5))
        self.assertIsNone(sensors.drift([lap(240, 3)] * 4 + [lap(210, 4.2)] * 4))  # cambio de ritmo, no cansancio
        self.assertIsNone(sensors.drift([]))

    def test_decouple(self):
        L = lambda a, b: [{"distance": 1000, "averageSpeed": 3.4, "averageHR": h} for h in [130] + [a] * 4 + [b] * 4]  # noqa: E731
        self.assertEqual(sensors.decouple(L(150, 150)), 0)
        self.assertEqual(sensors.decouple(L(150, 165)), 10.0)
        self.assertIsNone(sensors.decouple(L(150, 150)[:5]))
        series = L(150, 150)
        series[3]["averageSpeed"] = series[5]["averageSpeed"] = 4.4
        self.assertIsNone(sensors.decouple(series))

    def test_efficiency(self):
        self.assertIsNone(sensors.efficiency(self.c))
        for i in range(1, 4):
            self.run_(i, hr=163)
        self.run_(5, hr=120, strap=False)   # la muñeca no entra
        self.run_(6, hr=120, label="HIGHLY_IMPROVING_VO2_MAX_16")  # las series tampoco
        old = (T - timedelta(days=200)).replace(day=3)
        for k in range(6):
            self.run_(100 + k, hr=150)
            self.c.execute("UPDATE activities SET date=? WHERE activity_id=?", ((old + timedelta(days=k)).isoformat(), str(100 + k)))
        e = sensors.efficiency(self.c)
        self.assertEqual((e[0], e[1], e[2], e[3]), (163, 3, old.isoformat()[:7], 150))
        self.assertEqual(sensors.easy_share(self.c), 40)

    def test_day(self):
        now = datetime.now(timezone.utc)
        st = {"mostRecentTrainingLoadBalance": {"metricsTrainingLoadBalanceDTOMap": {"9": {**{f"monthlyLoad{n}{x}": v for n in ("AerobicLow", "AerobicHigh", "Anaerobic") for x, v in (("", 10.4), ("TargetMin", 5), ("TargetMax", 20))}}}}}
        d = sensors.day_data(st, [{"timestamp": now.replace(tzinfo=None).isoformat(), "recoveryTime": 600}], [{"startOfWeek": "2026-12-28", "totalImpactLoad": 5, "tolerance": 10}])
        self.assertEqual(d["focus"]["low"], [10, 5, 20])
        self.assertEqual(sensors.rest_hours(d), 10)
        self.assertEqual(sensors.rest_hours({"free_at": (now - timedelta(hours=3)).isoformat()}), 0)
        self.assertEqual(sensors.day_data(None, None, None), {})
        self.assertEqual(sensors.day_data({"mostRecentTrainingStatus": None}, [], []), {})

    def test_lines_and_forecast(self):
        self.assertEqual(sensors.lines(self.c), [])
        for i in range(1, 7):
            self.run_(i, strap=i < 4)
        m1 = T - timedelta(days=T.weekday()) + timedelta(days=7)
        self.c.execute("INSERT INTO plan_sessions VALUES(?,?,?)", (m1.isoformat(), 30, "planned"))
        self.assertEqual(sensors.forecast(self.c, 20000)[0], (m1.isoformat(), 30000, 150))
        txt = " ".join(sensors.lines(self.c))
        self.assertIn("6 de 6", txt)
        self.assertIn("mezcla", txt)

    def test_partial_garmin(self):
        class G:
            def get_training_status(self, d): raise OSError("x")
            def get_training_readiness(self, d): return []
            def get_running_tolerance(self, a, b): return [{"startOfWeek": "2026-12-28", "totalImpactLoad": 5, "tolerance": 10}]
        sensors.sync_day(self.c, G())
        self.assertEqual(sensors.today(self.c), {"impact": [5, 10, "2026-12-28"]})


if __name__ == "__main__":
    unittest.main()
