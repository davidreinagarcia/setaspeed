"""python -m unittest test_watch. Sin Garmin."""
import time
import unittest
from datetime import datetime
from unittest import mock

from flask import Flask

import watch


class T(unittest.TestCase):
    def ask(self, since, up, fail=False):
        app = Flask("t")
        app.register_blueprint(watch.bp)
        self.pulls = []
        dev = mock.Mock(side_effect=RuntimeError("x")) if fail else lambda: (1, datetime.fromtimestamp(up))
        with mock.patch.object(watch.garmin_watch, "device", dev), mock.patch.object(watch.garmin_watch, "night_in", lambda: True), \
                mock.patch.object(watch, "pull", lambda: self.pulls.append(1)), mock.patch.object(watch.planner, "log", lambda m: None):
            return app.test_client().post("/api/entreno/reino/watch/pull", json={"since": since})

    def test_waits_for_a_new_upload(self):
        now = time.time()
        r = self.ask(now * 1000, now - 600)
        self.assertEqual((r.json["done"], self.pulls), (False, []))
        r = self.ask((now - 20) * 1000, now - 2)
        self.assertEqual((r.json["done"], r.json["night"], self.pulls), (True, True, [1]))

    def test_bad_input_and_garmin_down(self):
        now = time.time()
        for bad in (None, "x", True, 5, (now + 900) * 1000):
            self.assertEqual(self.ask(bad, now).status_code, 400)
        self.assertEqual(self.ask(now * 1000, now, fail=True).status_code, 502)
        self.assertFalse(watch.LOCK.locked())


if __name__ == "__main__":
    unittest.main()
