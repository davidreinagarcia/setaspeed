"""python -m unittest test_generator. BD temporal, sin agente ni Garmin."""
import json
import os
import tempfile
import time
import unittest
from datetime import date, timedelta
from unittest import mock

import store

store.DB = os.path.join(tempfile.mkdtemp(), "g.db")
store.init()
with store.conn() as _c:
    _c.execute("DROP TABLE IF EXISTS activities"); _c.execute("CREATE TABLE activities(activity_id TEXT PRIMARY KEY,date TEXT,name TEXT,activity_type TEXT,distance_meters REAL,lap_splits_json TEXT,duration_seconds REAL,avg_heart_rate REAL)")
import generator  # noqa: E402
import planner  # noqa: E402
import reino  # noqa: E402
import workout  # noqa: E402
from flask import Flask  # noqa: E402

app = Flask(__name__)
app.register_blueprint(reino.bp)
U = "/api/entreno/reino/"
Q = {"kind": "vo2max", "reps": 5, "work": {"km": 1}, "rest_s": 120, "pace": ["3:40", "3:46"], "hr_cap": 190}
GYM = {"kind": "gym_upper", "min": 45, "exercises": ["Press 3x8", "Remo 3x10", "Jalones 3x10"]}
WEEK = [{"kind": "easy", "km": 8}, Q, {"kind": "easy", "km": 8, "strides": 6}, GYM, {"kind": "long", "km": 13}, {"kind": "easy", "km": 5}, {"kind": "rest"}]


class T(unittest.TestCase):
    def setUp(self):
        generator.init()
        self.mon = generator.monday(date.today()) + timedelta(days=7)
        with store.conn() as c:
            for t in ("activities", "plan_sessions", "plan_drafts", "blocked_days"):
                c.execute(f"DELETE FROM {t}")
            for i in range(1, 64):
                c.execute("INSERT INTO activities(activity_id,date,name,activity_type,distance_meters) VALUES(?,?,'x','running',?)", (str(i), (date.today() - timedelta(days=i)).isoformat(), 14000 if i == 5 else 7000 if i < 29 else 6000))
        self.c = app.test_client()

    def days(self, week=WEEK):
        return [{"date": (self.mon + timedelta(days=i)).isoformat(), "spec": s} for i, s in enumerate(week)]

    def errs(self, week):
        with store.conn() as c:
            return generator.check(c, self.mon, self.mon + timedelta(days=6), self.days(week))[2]

    def draft(self, answers):
        with mock.patch.object(planner, "ask_agent", side_effect=answers) as ask, mock.patch.object(generator, "prompt_for", return_value="p"), \
                mock.patch.object(generator.threading, "Thread", side_effect=lambda target, args=(), daemon=None: mock.Mock(start=lambda: target(*args))):
            r = self.c.post(U + "draft", json={"weeks": 1})
        self.assertEqual(r.status_code, 200)
        return self.c.get(U + "draft").get_json()["draft"], ask

    def test_spec_builds_levels(self):
        b = workout.build(Q)
        self.assertEqual(b["title"], "VO2max 5x1000 m @ 3:40-3:46/km")
        self.assertEqual(reino.tier(reino.difficulty("vo2max", b["min_target"], b["steps"])), "boss")
        self.assertIn("pasar de 190", b["description"])
        self.assertEqual(workout.infer("vo2max", b["title"]), b["steps"])

    def test_bad_specs(self):
        for s in (None, {"kind": "x"}, {**Q, "pace": ["2:40", "2:46"]}, {**Q, "reps": 40}, {"kind": "easy", "km": 60}, {"kind": "easy", "km": True}, {**Q, "work": {"km": 5}, "reps": 5}):
            with self.assertRaises(ValueError):
                workout.build(s)

    def test_check_rules(self):
        self.assertEqual(self.errs(WEEK), [])
        self.assertTrue(any("tirada" in e for e in self.errs(WEEK[:4] + [{"kind": "long", "km": 20}] + WEEK[5:])))
        self.assertTrue(any("descanso" in e for e in self.errs(WEEK[:6] + [{"kind": "easy", "km": 4}])))
        self.assertTrue(any("faltan" in e for e in self.errs(WEEK[:6])))
        self.assertTrue(any("inferior" in e for e in self.errs([{**GYM, "kind": "gym_lower"}] + WEEK[1:])))

    def test_retry_then_accept_replaces_and_keeps_race(self):
        sun = (self.mon + timedelta(days=6)).isoformat()
        with store.conn() as c:
            c.execute("INSERT INTO plan_sessions(date,kind,title) VALUES(?,'easy','Vieja')", (self.mon.isoformat(),))
            c.execute("INSERT INTO plan_sessions(date,kind,title) VALUES(?,'rest','Vuelo a Atlanta')", (sun,))
        d, ask = self.draft([{"days": []}, {"summary": "Va", "days": self.days(WEEK[:6])}])
        self.assertEqual((d["status"], ask.call_count, len(d["items"])), ("ready", 2, 6))
        self.assertEqual(d["items"][1]["tier"], "boss")
        with store.conn() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM plan_sessions").fetchone()[0], 2)  # el borrador no toca nada
        with mock.patch.object(generator, "SEND", return_value=(5, 0)):
            self.assertEqual(self.c.post(U + f"draft/{d['id']}/accept").status_code, 200)
        self.assertEqual(self.c.post(U + f"draft/{d['id']}/accept").status_code, 404)  # doble toque
        with store.conn() as c:
            got = [tuple(r) for r in c.execute("SELECT date,title FROM plan_sessions WHERE status!='skipped' ORDER BY date")]
            self.assertTrue(json.loads(c.execute("SELECT steps_json FROM plan_sessions WHERE kind='vo2max'").fetchone()[0]))
        self.assertEqual((len(got), got[0][1], got[-1][1]), (7, "Suave 8 km", "Vuelo a Atlanta"))

    def test_agent_never_valid(self):
        d, ask = self.draft([{"days": []}] * 3)
        self.assertEqual((d["status"], ask.call_count), ("error", 3))

    def test_agent_down_and_bad_input(self):
        self.assertEqual(self.draft([RuntimeError("x")])[0]["status"], "error")
        self.assertEqual(self.c.post(U + "draft", json={"weeks": 9}).status_code, 400)
        self.assertEqual(self.c.post(U + "draft", json={"start": "ayer"}).status_code, 400)
        self.assertEqual(self.c.post(U + "draft", json={"start": "2020-01-06"}).status_code, 400)

    def test_comic_note(self):
        with store.conn() as c:
            c.execute("DROP TABLE IF EXISTS daily_metrics"); c.execute("CREATE TABLE daily_metrics(date TEXT, sleep_score INTEGER)")
            c.execute("INSERT INTO daily_metrics VALUES('2026-12-22',70),('2026-12-23',81)")
        r = self.c.post(U + "comic", json={"week": "2026-12-21", "note": " hola "}).get_json()
        self.assertEqual((r["note"], r["sleep"], r["nights"]), ("hola", 76, 2))
        self.assertEqual(self.c.get(U + "comic?week=2026-12-14").get_json()["sleep"], None)
        for w in ("x", None, "2026-12-22"):
            self.assertEqual(self.c.post(U + "comic", json={"week": w, "note": "a"}).status_code, 400)

    def test_simulated_race_window(self):
        import athlete
        t, D = date.today(), lambda n: date.today() + timedelta(days=n)
        def put(c, n, status):
            c.execute("DELETE FROM plan_sessions WHERE kind='test'")
            c.execute("INSERT INTO plan_sessions(date,kind,title,description,status) VALUES(?,'test','Test','',?)", (D(n).isoformat(), status))
        with store.conn() as c:
            line = lambda a, b: athlete.sim_line(c, D(a), D(b))  # noqa: E731
            self.assertTrue(line(0, 13).startswith("TOCA"))
            put(c, -10, "done")
            self.assertTrue(line(0, 13).startswith("todavia no"))
            self.assertTrue(line(14, 27).startswith("TOCA:"))
            self.assertIn("con retraso", line(40, 53))
            put(c, -10, "planned")  # no se hizo: no cuenta
            self.assertEqual(athlete.all_out(c), [])
            put(c, 5, "planned")
            self.assertTrue(line(0, 13).startswith("no toca, ya hay"))
            put(c, 20, "planned")
            self.assertTrue(line(0, 13).startswith("no toca, el"))

    def test_simulated_race_spacing(self):
        sim = [{"kind": "easy", "km": 6}, GYM, {"kind": "easy", "km": 6}, {"kind": "rest"}, {"kind": "easy", "km": 4}, {"kind": "test", "sim": True, "km": 5}, {"kind": "rest"}]
        self.assertEqual(self.errs(sim), [])
        with store.conn() as c:
            c.execute("INSERT INTO plan_sessions(date,kind,title,description) VALUES(?,'race','10K','')", ((self.mon + timedelta(days=20)).isoformat(),))
        self.assertTrue(any("simulada" in e for e in self.errs(sim)))

    def test_widget_feed_is_minimal(self):
        with store.conn() as c:
            c.execute("INSERT INTO plan_sessions(date,kind,title,description,min_target,note) VALUES(?,'easy','Suave','privado',40,'privado')", (date.today().isoformat(),))
        r = self.c.get(U + "widget")
        self.assertEqual(set(r.get_json()["days"][0]), {"date", "title", "detail", "kind", "level", "sprite", "name", "scene", "me", "says"})
        self.assertNotIn("privado", r.get_data(as_text=True))
        self.assertIsNone(r.get_json()["last"])
        with store.conn() as c:
            c.execute("INSERT INTO activities(activity_id,date,activity_type,duration_seconds,distance_meters,avg_heart_rate) VALUES('hoy',?,'running',2996,10010,171.5)", (date.today().isoformat(),))
        w = self.c.get(U + "widget").get_json()["last"]
        self.assertEqual(set(w), {"date", "title", "detail", "kind", "level", "sprite", "name", "scene", "me", "says", "km", "time", "pace", "medals"})
        self.assertEqual((w["km"], w["time"], w["pace"], w["medals"]), ("10", "49:56", "4:59", [True, False]))
        self.assertNotIn("171", json.dumps(w))

    def test_watch_feed(self):
        with store.conn() as c:
            c.execute("INSERT INTO plan_sessions(date,kind,title,description,min_target,note) VALUES(?,'test','Test 5K','privado',30,'privado')", (date.today().isoformat(),))
        r = self.c.get(U + "widget?v=watch")
        w = r.get_json()
        self.assertEqual(set(w), {"p", "g", "dn"})
        self.assertLess(len(r.get_data()), 2000)
        self.assertNotIn("privado", r.get_data(as_text=True))
        row = next(x for x in w["p"] if x[0] == int(date.today().strftime("%Y%m%d")))
        self.assertEqual((row[3], row[4]), (1, "castle_test"))
        for n in (row[1], row[1] + "_ko", "castle_test", "castle_test_won"):
            a = self.c.get(U + "widget?v=watch&art=" + n)
            self.assertEqual((a.status_code, a.get_json()["n"]), (200, n))
            self.assertLess(len(a.get_data()), 7500)  # Background.exit admite unos 8 KB
        self.assertEqual(self.c.get(U + "widget?v=watch&art=castle_race").status_code, 404)
        self.assertNotIn("watch", self.c.get(U + "widget").get_json())

    def test_widget_images(self):
        with store.conn() as c:
            c.execute("INSERT INTO plan_sessions(date,kind,title,description,min_target,note) VALUES(?,'easy','Suave','privado',40,'privado')", (date.today().isoformat(),))
        r = self.c.get(U + "widget?v=img")
        self.assertEqual(set(r.get_json()), {"days", "last"})
        self.assertNotIn("privado", r.get_data(as_text=True))
        d = r.get_json()["days"][0]
        for z in "smlxywf":
            for late in "01":
                a = self.c.get(U + f"widget?img={z}.{d['scene']}.{d['me']}.{d['sprite']}.{late}")
                self.assertEqual((a.status_code, a.mimetype), (200, "image/jpeg"))
        self.assertEqual(self.c.get(U + "widget?img=mini." + d["sprite"]).mimetype, "image/png")
        self.assertEqual(self.c.get(U + f"widget?img=tira.310.{d['sprite']}.{d['sprite']}").mimetype, "image/png")
        for bad in ("tira.310", "tira.9999." + d["sprite"], "tira.310.boss_arena", "tira.310." + ".".join([d["sprite"]] * 7)):
            self.assertEqual(self.c.get(U + "widget?img=" + bad).status_code, 404)
        # Noche de fiesta: antes de empezar manda el entreno; despues, la fiesta, con cualquiera de sus poses
        import party
        party.init()
        t = date.today().isoformat()
        with store.conn() as c:
            c.execute("INSERT OR REPLACE INTO parties VALUES(?,'bestia','on','[]','')", (t,))
        real, now = party.window, int(time.time())
        try:
            for win, on in (([now + 600, now + 999], False), ([now - 600, now + 999], True)):
                party.window = lambda c, d, w=win: w
                d = next(x for x in self.c.get(U + "widget?v=img").get_json()["days"] if x["date"] == t)
                self.assertEqual((bool(d.get("party")), d["gig"]["from"], d["gig"]["until"]), (on, *win))
                g = d["gig"]
                self.assertEqual(self.c.get(U + f"widget?img=s.{g['scene']}.bo_farola.{g['sprite']}.0").status_code, 200)
                self.assertEqual(self.c.get(U + "widget?v=watch").get_json()["g"][0][1:3], win)
        finally:
            party.window = real
            with store.conn() as c:
                c.execute("DELETE FROM parties")
        for bad in ("mini.boss_test5", "mini.../../x", "l.x.y", f"q.{d['scene']}.{d['me']}.{d['sprite']}.0", ""):
            self.assertEqual(self.c.get(U + "widget?img=" + bad).status_code, 404)


if __name__ == "__main__":
    unittest.main()
