"""python -m unittest test_shoes. BD temporal y Garmin simulado: no toca nada real."""
import os
import tempfile
import unittest
from unittest import mock

import store

store.DB = os.path.join(tempfile.mkdtemp(), "t.db")
store.init()
with store.conn() as _c:
    _c.execute("DROP TABLE IF EXISTS activities"); _c.execute("CREATE TABLE activities(activity_id TEXT PRIMARY KEY,date TEXT,name TEXT,activity_type TEXT,distance_meters REAL,lap_splits_json TEXT)")
import shoes  # noqa: E402
from flask import Flask  # noqa: E402

app = Flask(__name__)
app.register_blueprint(shoes.bp)
U = "/api/entreno/reino/"


class T(unittest.TestCase):
    def setUp(self):
        with store.conn() as c:
            for t in ("activity_shoes", "shoes", "activities", "plan_sessions"):
                c.execute(f"DELETE FROM {t}")
            c.executemany("INSERT INTO activities VALUES(?,?,?,'running',?,NULL)",
                          [("1", "2027-01-05", "Atlanta - VO2max 5x1000", 10000), ("2", "2027-01-06", "Atlanta Carrera", 8000), ("3", "2020-01-01", "Vieja", 5000)])
            c.executemany("INSERT INTO shoes(id,name,role,garmin_uuid,start_date) VALUES(?,?,?,?,'2027-01-01')", [(1, "Rodar", "easy", "a" * 32), (2, "Volar", "hard", "b" * 32)])
        self.c = app.test_client()
        p = mock.patch.object(shoes, "sync_later")
        p.start()
        self.addCleanup(p.stop)

    def used(self):
        return self.c.get(U + "shoes").get_json()["used"]

    def test_presets_by_type_and_idempotent(self):
        with mock.patch.object(shoes, "garmin_link") as link:
            self.assertEqual(shoes.sync(), {"assigned": 2, "synced": 2, "errors": 0})
            self.assertEqual(shoes.sync(), {"assigned": 0, "synced": 0, "errors": 0})
        self.assertEqual(self.used(), {"1": 2, "2": 1})  # la de 2020 no se toca
        self.assertEqual(link.call_count, 2)

    def test_plan_kind_wins_over_name(self):
        with store.conn() as c:
            c.execute("INSERT INTO plan_sessions(date,kind,title) VALUES('2027-01-06','threshold','Umbral')")
            shoes.assign_presets(c)
        self.assertEqual(self.used()["2"], 2)

    def test_manual_survives_presets(self):
        self.assertEqual(self.c.put(U + "activity/1/shoe", json={"shoe_id": 1}).status_code, 200)
        with mock.patch.object(shoes, "garmin_link"):
            shoes.sync()
        self.assertEqual(self.used()["1"], 1)

    def test_older_run_moves_first_use_once(self):
        self.c.put(U + "activity/3/shoe", json={"shoe_id": 1})
        with mock.patch.object(shoes, "garmin_link"), mock.patch.object(shoes, "garmin_first_use") as first:
            self.assertEqual(shoes.sync()["errors"], 0)
        first.assert_called_once_with("a" * 32, "2020-01-01")
        with store.conn() as c:
            self.assertEqual(c.execute("SELECT start_date FROM shoes WHERE id=1").fetchone()[0], "2020-01-01")

    def test_garmin_down_keeps_pending(self):
        with mock.patch.object(shoes, "garmin_link", side_effect=RuntimeError("x")), mock.patch.object(shoes.g, "reset_client"):
            self.assertEqual(shoes.sync()["errors"], 2)
        self.assertEqual(sum(s["pending"] or 0 for s in self.c.get(U + "shoes").get_json()["shoes"]), 2)

    def test_retire_frees_role_and_new_takes_it(self):
        with mock.patch.object(shoes, "garmin_status") as st:
            self.c.patch(U + "shoes/1", json={"retired": True})
            st.assert_called_once_with("a" * 32, True)
        r = self.c.post(U + "shoes", json={"name": "Nuevas", "role": "hard"}).get_json()["shoes"]
        self.assertEqual([(s["name"], s["role"]) for s in r], [("Nuevas", "hard"), ("Volar", None), ("Rodar", None)])

    def test_rejects_bad_input(self):
        self.assertEqual(self.c.post(U + "shoes", json={"name": "x"}).status_code, 400)
        self.assertEqual(self.c.post(U + "shoes", json={"name": "Bien", "role": "z"}).status_code, 400)
        self.assertEqual(self.c.put(U + "activity/9/shoe", json={"shoe_id": 1}).status_code, 404)
        self.assertEqual(self.c.put(U + "activity/1/shoe", json={"shoe_id": 99}).status_code, 404)


if __name__ == "__main__":
    unittest.main()
