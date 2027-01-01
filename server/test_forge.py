"""python -m unittest test_forge. BD temporal."""
import os
import tempfile
import unittest
from datetime import date, timedelta

import store

store.DB = os.path.join(tempfile.mkdtemp(), "f.db")
store.init()
import forge  # noqa: E402

D = lambda n: (date.today() + timedelta(days=n)).isoformat()  # noqa: E731


class T(unittest.TestCase):
    def setUp(self):
        with store.conn() as c:
            for t in ("activities", "daily_metrics", "plan_sessions"):
                c.execute(f"CREATE TABLE IF NOT EXISTS {t}(x)")
                c.execute(f"DROP TABLE {t}")
            c.execute("DROP TABLE IF EXISTS activities"); c.execute("CREATE TABLE activities(date,activity_type,duration_seconds,distance_meters)")
            c.execute("DROP TABLE IF EXISTS daily_metrics"); c.execute("CREATE TABLE daily_metrics(date,sleep_duration_s,hrv_last_night_avg,hrv_status,resting_hr)")
            c.execute("CREATE TABLE plan_sessions(date,kind,status)")
            c.executemany("INSERT INTO plan_sessions VALUES(?,'rest','planned')", [(D(-2),), (D(-1),), (D(0),), (D(3),)])

    def f(self, c, n):
        return forge.attach(c, {"kind": "rest", "date": D(n)}, {})["forge"]

    def test_only_rest_decides(self):
        with store.conn() as c:
            c.execute("INSERT INTO daily_metrics VALUES(?,?,?,?,?)", (D(-1), 3 * 3600, 40, "LOW", 70))
            c.execute("INSERT INTO activities VALUES(?,'walking',5400,7000)", (D(-1),))
            c.execute("INSERT INTO activities VALUES(?,'running',300,900)", (D(-1),))
            f = self.f(c, -1)
            self.assertEqual(f["state"], "kept")            # noche fatal, paseo y 5 minutos sueltos: medalla igual
            self.assertFalse(any(x["lit"] for x in f["embers"]))
            c.execute("INSERT INTO activities VALUES(?,'running',3000,6240)", (D(-2),))
            f = self.f(c, -2)
            self.assertEqual((f["state"], f["broke"], f["medals"], f["of"]), ("broken", "carrera, 6,2 km", 1, 2))

    def test_open_and_missing(self):
        with store.conn() as c:
            self.assertEqual(self.f(c, 0)["state"], "open")
            self.assertIsNone(self.f(c, 0)["embers"])
            self.assertEqual(self.f(c, 3)["state"], "open")
            c.execute("INSERT INTO daily_metrics VALUES(?,?,?,?,?)", (D(0), None, None, None, 55))
            self.assertIsNone(self.f(c, 0)["embers"])
            self.assertEqual(forge.attach(c, {"kind": "easy", "date": D(0)}, {}), {})


if __name__ == "__main__":
    unittest.main()
