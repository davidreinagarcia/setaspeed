"""python -m unittest test_fun. Numeros de la pestana Stats con una BD de prueba."""
import json
import os
import tempfile
import unittest
from datetime import date
from unittest import mock

import store

store.DB = os.path.join(tempfile.mkdtemp(), "f.db")
import fun  # noqa: E402
import reino  # noqa: E402
from flask import Flask  # noqa: E402

app = Flask(__name__)
app.register_blueprint(fun.bp)
Y = date.today().year


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with store.conn() as c:
            c.execute("DROP TABLE IF EXISTS activities"); c.execute("CREATE TABLE activities(date,activity_type,distance_meters,duration_seconds,calories,avg_heart_rate,raw_json)")
            c.execute("DROP TABLE IF EXISTS daily_metrics"); c.execute("CREATE TABLE daily_metrics(date,sleep_duration_s,deep_sleep_s,rem_sleep_s,resting_hr,steps)")
            raw = json.dumps({"summaryDTO": {"startTimeLocal": f"{Y}-01-04T18:30:00.0", "elevationGain": 50, "steps": 9000, "waterEstimated": 900}})
            c.executemany("INSERT INTO activities VALUES(?,?,?,?,?,?,?)", [(f"{Y}-01-04", "running", 10000, 3000, 700, 150, raw), (f"{Y}-01-05", "cycling", 40000, 5400, 900, None, None), (f"{Y - 2}-01-05", "core", None, None, None, None, None)])
            c.execute("INSERT INTO daily_metrics VALUES(?,?,?,?,?,?)", (f"{Y}-01-04", 28800, 3600, 7200, 50, 9000))

    def test_totals(self):
        j = app.test_client().get("/api/entreno/reino/fun").get_json()
        y, e = j["spans"][str(Y)], j["spans"]["ever"]
        self.assertEqual((y["km"], y["n"], y["up"], y["beats"], y["litres"], y["hours"][18]), (10, 1, 50, 7500, .9, 1))
        self.assertEqual((e["km"], e["n"], y["sleep"]["h"], y["rhr"], j["since"]), (50, 3, 8, 50, str(Y - 2)))
        self.assertNotIn(str(Y - 1), j["spans"])
        self.assertEqual((y["sport"], y["alt"]["km"], e["sport"], e["alt"]["km"]), ("run", 50, "all", 10))
        self.assertEqual((j["spans"][str(Y - 2)]["sport"], j["spans"][str(Y - 2)]["alt"]), ("all", None))

    def test_new_year_gets_its_tab_and_old_ones_stay(self):
        class Later(date):
            @classmethod
            def today(cls):
                return cls(Y + 3, 1, 1)
        with mock.patch.object(fun, "date", Later):
            j = app.test_client().get("/api/entreno/reino/fun").get_json()["spans"]
        self.assertEqual(set(j), {str(Y + 3), str(Y), str(Y - 2), "ever"})
        self.assertEqual((j[str(Y + 3)]["n"], j[str(Y + 3)]["sleep"]), (0, None))

    def test_bearing(self):
        self.assertAlmostEqual(reino.bearing((0, 0), (0, 10)), 90)
        self.assertAlmostEqual(reino.bearing((0, 0), (10, 0)), 0)
        self.assertTrue(350 < reino.bearing(reino.HOME["alicante"], (39.4699, -0.3763)) or reino.bearing(reino.HOME["alicante"], (39.4699, -0.3763)) < 10)


if __name__ == "__main__":
    unittest.main()
