"""python -m unittest test_pact. BD temporal."""
import json
import os
import tempfile
import unittest
from datetime import date, timedelta

import store

store.DB = os.path.join(tempfile.mkdtemp(), "p.db")
store.init()
import pact  # noqa: E402
import reino  # noqa: E402
from flask import Flask  # noqa: E402

app = Flask(__name__)
app.register_blueprint(reino.bp)
STEPS = [{"type": "repeat", "n": 3, "steps": [{"type": "interval", "dist_m": 1000, "pace": [1000 / 254, 1000 / 248]}, {"type": "recovery", "sec": 75}]}]
DESC = "FC sin pasar de 178."


def laps(paces, hr=170):
    return [{"intensityType": "ACTIVE", "averageSpeed": 1000 / p, "duration": p, "maxHR": hr} for p in paces]


class T(unittest.TestCase):
    def j(self, vow, paces, hr=170):
        return pact.judge(vow, "threshold", DESC, 11, STEPS, {"km": 11, "hr": 160}, laps(paces, hr))[0]

    def test_options(self):
        self.assertEqual(pact.vows("threshold", DESC, 11, STEPS), [("techo", "Ninguna serie por debajo de 4:05"), ("iguales", "Todas las series en 6 segundos"), ("pulso", "Ninguna serie pasa de 178 ppm")])
        self.assertEqual([i for i, _ in pact.vows("easy", "", 8, None)], ["suave", "justo"])
        self.assertEqual(pact.vows("gym_upper", "", None, None), [])

    def test_judge(self):
        self.assertTrue(self.j("techo", [250, 246, 262]))     # ir mas lento nunca rompe este voto
        self.assertFalse(self.j("techo", [250, 240, 250]))
        self.assertTrue(self.j("iguales", [250, 252, 255]))
        self.assertFalse(self.j("iguales", [245, 250, 255]))
        self.assertFalse(self.j("pulso", [250] * 3, 181))
        self.assertIsNone(self.j("techo", [250, 250]))
        self.assertFalse(pact.judge("justo", "easy", "", 8, None, {"km": 9.2, "hr": 140}, [])[0])
        self.assertIsNone(pact.judge("suave", "easy", "", 8, None, {"km": 8, "hr": None}, [])[0])

    def test_seal(self):
        pact.init()
        with store.conn() as c:
            c.execute("DROP TABLE IF EXISTS activities"); c.execute("CREATE TABLE activities(activity_id TEXT, date TEXT, activity_type TEXT, lap_splits_json TEXT)")
            ids = [c.execute("INSERT INTO plan_sessions(date,kind,title,description,km_target,steps_json) VALUES(?,'threshold','U',?,11,?)", (d.isoformat(), DESC, json.dumps(STEPS))).lastrowid
                   for d in (date.today(), date.today() - timedelta(days=1))]
        cl = app.test_client()
        post = lambda **b: cl.post("/api/entreno/reino/pact", json=b).status_code  # noqa: E731
        self.assertEqual(post(session=ids[0], vow="techo"), 200)
        self.assertEqual(post(session=ids[0], vow="volar"), 400)
        self.assertEqual(post(session="x", vow="techo"), 400)
        self.assertEqual(post(session=ids[1], vow="techo"), 409)
        self.assertEqual(post(session=999, vow="techo"), 404)
        with store.conn() as c:
            c.execute("INSERT INTO activities VALUES('9',?,'running',?)", (date.today().isoformat(), json.dumps({"lapDTOs": laps([250, 240, 250])})))
            r = c.execute("SELECT * FROM plan_sessions WHERE id=?", (ids[0],)).fetchone()
            p = pact.attach(c, r, {"done": True, "activity": {"activity_id": "9", "km": 11, "hr": 160}})["pact"]
        self.assertIs(p["kept"], False)
        self.assertEqual(post(session=ids[0], vow=None), 409)   # ya no se puede retirar


if __name__ == "__main__":
    unittest.main()
