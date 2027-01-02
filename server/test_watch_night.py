"""python -m unittest test_watch_night. Sin red, sin Garmin y sin agente."""
import os
import tempfile
import unittest
from datetime import date, datetime
from unittest import mock

import store

D = tempfile.mkdtemp()
store.DB = os.path.join(D, "n.db")
store.init()
from flask import Flask  # noqa: E402

import config  # noqa: E402
import scheduler as m  # noqa: E402
import watch_night as w  # noqa: E402

config.WATCH_KEY = "abc123"
app = Flask(__name__)
app.register_blueprint(w.bp)
OK = {"n": 78, "b": 65, "m": 20, "h": 44, "s": 18}


class T(unittest.TestCase):
    def setUp(self):
        with store.conn() as c:
            c.execute("DROP TABLE IF EXISTS watch_nights")
            c.execute("DROP TABLE IF EXISTS daily_metrics"); c.execute("CREATE TABLE daily_metrics(date,hrv_last_night_avg,sleep_duration_s,sleep_score,resting_hr)")
            c.execute("DELETE FROM daily_metrics")
        w.init()

    def post(self, body, key="abc123"):
        return app.test_client().post(w.PATH, json=body, headers={"X-Clave": key} if key else {}).status_code

    def test_key(self):
        self.assertEqual([self.post(OK, k) for k in ("mala", "", None, "ñ")], [403] * 4)
        self.assertIsNone(w.today())

    def test_only_valid_numbers(self):
        bad = [{}, [], "x", {"n": None}, {"n": 0}, {"n": 101}, {"n": "78"}, {"n": True}, {"n": 78.5}, {**OK, "h": 5}, {**OK, "x": 1}]
        self.assertEqual([self.post(b) for b in bad], [400] * len(bad))
        self.assertIsNone(w.today())

    def test_repeat_updates_same_night(self):
        self.assertEqual([self.post(OK), self.post({"n": 80, "b": None})], [200, 200])
        with store.conn() as c:
            self.assertEqual([tuple(r) for r in c.execute("SELECT date,score,battery FROM watch_nights")], [(date.today().isoformat(), 80, None)])

    def test_coach_line(self):
        with store.conn() as c:
            self.assertIsNone(w.line(c))
        self.post(OK)
        with store.conn() as c:
            t = w.line(c)
        self.assertIn("nota de sueño 78 de 100, Body Battery al despertar 65", t)
        self.assertIn("no las inventes", t)

    def tick(self, garmin=False):
        said = []
        with mock.patch.object(m.garmin_watch, "night_in", lambda: garmin), mock.patch.object(m.coach, "metrics", lambda force: {}), \
                mock.patch.object(m.coach, "summary", lambda force=False: said.append(1)):
            m.provisional()
        return len(said)

    def test_one_summary_per_night(self):
        self.assertEqual(self.tick(), 0)
        self.post(OK)
        self.assertEqual([self.tick(), self.tick()], [1, 0])
        self.post(OK)
        self.assertEqual(self.tick(), 0)

    def test_garmin_wins(self):
        self.post(OK)
        self.assertEqual(self.tick(garmin=True), 0)

    def test_without_key_nobody_writes(self):
        with mock.patch.object(config, "WATCH_KEY", ""):
            self.assertEqual(self.post(OK, ""), 403)


if __name__ == "__main__":
    unittest.main()
