"""python -m unittest test_siege. Asedio y Ecos con datos de prueba, sin Garmin."""
import json
import os
import tempfile
import unittest
from datetime import date, timedelta
from unittest import mock

import store

D = tempfile.mkdtemp()
store.DB = os.path.join(D, "s.db")
store.init()
import echoes  # noqa: E402
import forge  # noqa: E402, F401
import pact  # noqa: E402, F401
import reino  # noqa: E402
import siege  # noqa: E402
from flask import Flask  # noqa: E402

siege.init()
app = Flask(__name__)
app.register_blueprint(reino.bp)
PRED = {"5k": "18:13", "10k": "39:24"}
STEPS = json.dumps([{"type": "warmup", "sec": 900}, {"type": "interval", "dist_m": 5000}, {"type": "cooldown", "sec": 600}])


def run(d, sec_km, hr, km=8, i=[0]):
    i[0] += 1
    return {"activity_id": i[0], "date": d, "distance_meters": km * 1000, "duration_seconds": sec_km * km, "avg_heart_rate": hr}


class Siege(unittest.TestCase):
    def test_splits_add_up_and_start_slower(self):
        for t, km in ((1093, 5), (2280, 10), (2364, 10)):
            s = siege.splits(t, km)
            self.assertEqual((sum(s), len(s)), (t, km))
            self.assertGreater(s[0], s[km // 2])
            self.assertLess(s[-1], s[km // 2])

    def test_race_options_follow_the_data_not_the_wish(self):
        o = siege.options(10000, 228, PRED, None)
        self.assertEqual([x["id"] for x in o], ["nivel", "medio", "meta"])
        self.assertEqual((o[0]["time_s"], o[2]["time_s"]), (2364, 2280))
        fast = siege.options(10000, 228, PRED, 1080)     # con un 5K de 18:00, el 10K equivalente ya baja del objetivo
        self.assertEqual([x["id"] for x in fast], ["cabeza", "nivel", "valiente"])
        self.assertEqual(siege.options(5000, None, PRED, 1200)[1]["time_s"], 1093)   # un test no se predice con otro igual
        self.assertEqual(siege.options(5000, None, {}, None), [])

    def test_fastest_finds_the_race_inside_the_warmup(self):
        pts, t, x = [], 0, 0
        for sec_km, metres, hr in ((330, 3000, 140), (220, 5000, 180), (340, 1500, 150)):
            for _ in range(metres // 10):
                pts.append((t, x, hr))
                t += sec_km / 100
                x += 10
        real = siege.fastest(pts, 5000)
        self.assertEqual(len(real), 5)
        self.assertAlmostEqual(sum(s for s, _ in real), 1100, delta=2)
        self.assertEqual(real[2][1], 180)
        self.assertIsNone(siege.fastest(pts, 20000))

    def test_report(self):
        plan = {"time_s": 1100, "splits": siege.splits(1100, 5)}
        bad = siege.report([(205, 170), (215, 178), (222, 182), (232, 184), (236, 185)], plan)
        self.assertLess(bad["held"], 5)
        self.assertTrue(any("Saliste" in x for x in bad["say"]) and any("se pagó" in x for x in bad["say"]))
        good = siege.report([(s, 175) for s in plan["splits"]], plan)
        self.assertEqual((good["held"], good["planned"]), (5, True))
        self.assertEqual(siege.report([(220, None)] * 5, None)["planned"], False)

    def test_seal_and_rules(self):
        c = app.test_client()
        soon, past = (date.today() + timedelta(days=5)).isoformat(), (date.today() - timedelta(days=5)).isoformat()
        with store.conn() as k:
            k.execute("DROP TABLE IF EXISTS activities"); k.execute("CREATE TABLE activities(activity_id,date,activity_type,distance_meters,duration_seconds,avg_heart_rate,training_effect_label,lap_splits_json)")
            a = k.execute("INSERT INTO plan_sessions(date,kind,title,steps_json,status) VALUES(?,'test','T',?,'planned')", (soon, STEPS)).lastrowid
            b = k.execute("INSERT INTO plan_sessions(date,kind,title,steps_json,status) VALUES(?,'test','T',?,'planned')", (past, STEPS)).lastrowid
        with mock.patch.object(siege, "predictions", lambda: PRED):
            post = lambda s, p: c.post("/api/entreno/reino/siege", json={"session": s, "plan": p}).status_code  # noqa: E731
            self.assertEqual([post(a, "nivel"), post(a, "volar"), post(b, "nivel"), post("x", "nivel"), post(999, "nivel")], [200, 400, 409, 400, 404])
            with store.conn() as k:
                r = k.execute("SELECT * FROM plan_sessions WHERE id=?", (a,)).fetchone()
                d = siege.attach(k, r, {"done": False})["siege"]
            self.assertEqual((d["km"], d["plan"]["id"], sum(d["plan"]["splits"])), (5, "nivel", 1093))
            self.assertEqual(c.get(f"/api/entreno/reino/siege/{a}").status_code, 404)
            self.assertEqual(post(a, None), 200)


class Whole(unittest.TestCase):
    def test_no_two_modules_share_an_endpoint(self):
        """Todos los modulos juntos, como en server.py: dos vistas con el mismo nombre tumban la API al arrancar."""
        rules = [r.endpoint for r in app.url_map.iter_rules() if "/siege" in r.rule or "/echoes" in r.rule]
        self.assertEqual(sorted(rules), ["reino.echoes", "reino.siege_result", "reino.siege_seal"])


class Echoes(unittest.TestCase):
    def test_only_similar_paces_count(self):
        old, mid = run("2026-01-10", 300, 165), run("2026-07-01", 305, 158)
        fast, cur = run("2026-06-20", 250, 150), run("2026-12-31", 302, 150)
        j = echoes.compare(cur, [old, fast, mid, cur], [run("2019-12-30", 120, 140, 40)])
        e = {x["id"]: x for x in j["echoes"]}
        self.assertEqual(set(e), {"novato", "diesel", "record"})
        self.assertEqual(e["record"]["when"], "2026-07-01")   # la rapida de junio no entra
        self.assertGreater(j["now"]["m"], e["novato"]["m"])
        self.assertEqual((j["bike"]["year"], j["bike"]["km"]), (2019, 40))

    def test_nothing_to_compare(self):
        cur = run("2026-01-10", 300, 165)
        self.assertEqual(echoes.compare(cur, [cur], []), {"now": mock.ANY, "echoes": [], "bike": None, "near": 12})


if __name__ == "__main__":
    unittest.main()
