"""python -m unittest test_reino (sin red ni escritura)."""
import unittest

import reino

R = lambda v, hr=170, mx=175: {"intensityType": "ACTIVE", "averageSpeed": 1000 / v, "duration": v, "averageHR": hr, "maxHR": mx}  # noqa: E731
REPS = [{"type": "warmup", "sec": 900}, {"type": "repeat", "n": 5, "steps": [{"type": "interval", "pace": [1000 / 254, 1000 / 248], "dist_m": 1000},
        {"type": "recovery", "sec": 75}]}, {"type": "cooldown", "sec": 600}]
ACT = {"km": 10.0, "hr": 160}


class T(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(reino.difficulty("rest", None, None), 0)
        self.assertEqual(reino.tier(reino.difficulty("threshold", 55, REPS)), "fort")
        self.assertEqual([reino.tier(5, k) for k in ("threshold", "race_pace", "easy", "long", "rest")], ["fort", "fort", "", "", ""])
        self.assertEqual(reino.tier(reino.difficulty("vo2max", 55, REPS)), "boss")
        self.assertEqual(reino.tier(reino.difficulty("long", 70, [{"type": "interval", "dist_m": 13000}])), "")

    def test_too_fast_loses_precision(self):
        s = reino.stars("threshold", "FC sin pasar de 178", 11, REPS, ACT, [R(236)] * 5)
        self.assertEqual([x["ok"] for x in s], [True, False, True])
        self.assertIn("5 demasiado rápidas", s[1]["why"])

    def test_on_target(self):
        self.assertTrue(all(x["ok"] for x in reino.stars("threshold", "", 11, REPS, ACT, [R(251)] * 5)))

    def test_easy_run_hr_cap(self):
        self.assertFalse(reino.stars("easy", "", 10, None, ACT, [])[2]["ok"])

    def test_no_activity(self):
        self.assertIsNone(reino.stars("easy", "", 10, None, None, []))

    def test_journey(self):
        self.assertIsNone(reino.journey(0)["alicante"]["reached"])
        self.assertEqual(reino.journey(1443)["alicante"]["reached"]["city"], "París")
        self.assertEqual(reino.journey(1443)["atlanta"]["next"]["city"], "Denver")
        self.assertIsNone(reino.journey(99999)["alicante"]["next"])


if __name__ == "__main__":
    unittest.main()
