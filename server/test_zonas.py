"""python -m unittest test_zonas. BD en memoria, sin Garmin."""
import json
import random
import sqlite3
import struct
import unittest
from datetime import date, timedelta

import zonas as z

T = date(2027, 1, 30)
D = lambda n: (T + timedelta(days=n)).isoformat()  # noqa: E731


class Z(unittest.TestCase):
    def setUp(self):
        self.c = sqlite3.connect(":memory:")
        self.c.execute("DROP TABLE IF EXISTS activities"); self.c.execute("CREATE TABLE activities(activity_id,date,activity_type,lap_splits_json)")
        z.tables(self.c)

    def lt(self, *hr, pace=245):
        self.c.executemany("INSERT OR REPLACE INTO lt_history VALUES(?,?)", [(D(-5 * i), h) for i, h in enumerate(hr)])
        self.c.execute("INSERT OR REPLACE INTO lt_pace_history VALUES(?,?)", (D(0), pace))

    def reps(self, avg, mx, n=6):
        L = [{"duration": 900, "distance": 2700, "averageHR": 140, "maxHR": 150, "averageSpeed": 3}] + [{"duration": 245, "distance": 1000, "averageSpeed": 1000 / 245, "averageHR": avg, "maxHR": mx}] * n
        self.c.execute("INSERT INTO activities VALUES(1,?,'running',?)", (D(-3), json.dumps({"lapDTOs": L})))

    def test_no_data_keeps_what_was(self):
        z.update(self.c, T)
        self.assertEqual(z.at(self.c, T), {"lt": 184, "pace": 245, "easy": 155, "low": 140, "mid": 170})

    def test_one_odd_reading_moves_nothing(self):
        self.lt(199, 184, 184)
        z.update(self.c, T)
        self.assertEqual(z.at(self.c, T)["lt"], 184)

    def test_moves_slowly_and_old_days_keep_theirs(self):
        self.lt(174, 174, 174)
        self.assertIn("184 ppm a 182", z.update(self.c, T))
        self.assertIsNone(z.update(self.c, T + timedelta(days=3)))
        z.update(self.c, T + timedelta(days=7))
        self.assertEqual([z.at(self.c, D(n))["lt"] for n in (-1, 0, 7)], [184, 182, 180])
        self.assertLess(z.at(self.c, D(7))["easy"], 155)

    def test_own_reps_balance_garmin(self):
        self.lt(190, 190, 190)
        self.reps(172, 180)
        m = z.measure(self.c, T)
        self.assertEqual((m["hr"], m["src"]["series_n"]), (183, 6))
        self.assertIn("coincidan", " ".join(z.trust(m)[1]))

    def test_measured_mark_weighs_double(self):
        self.lt(184, pace=245)
        m = z.measure(self.c, T, (D(-1), 5, 18 * 60))
        self.assertLess(m["src"]["marca_pace"], 240)
        self.assertAlmostEqual(m["pace"], (245 + 2 * z.hour_pace(5, 1080)) / 3)
        self.assertIsNone(z.measure(self.c, T, (D(-120), 5, 1080))["src"]["marca"])

    def test_hour_pace(self):
        self.assertAlmostEqual(z.hour_pace(15, 3600), 240)

    def test_beat_to_beat_sets_the_easy_cap_within_reason(self):
        self.lt(184, 184, 184)
        for i, h in enumerate((161, 162, 163)):
            self.c.execute("INSERT INTO run_rr VALUES(?,?,3000,?)", (str(i), D(-i), h))
        z.update(self.c, T)
        self.assertEqual(z.at(self.c, T)["easy"], 157)
        self.c.execute("UPDATE run_rr SET hr_vt1=190")
        for k in range(1, 12):
            z.update(self.c, T + timedelta(days=7 * k))
        self.assertLessEqual(z.at(self.c, D(77))["easy"], .9 * 184)

    def test_alpha1_on_known_noise(self):
        r = random.Random(4)
        white = [.4 + r.gauss(0, .01) for _ in range(4000)]
        w, brown = 0, []
        for _ in range(4000):
            w += r.gauss(0, .001)
            brown.append(.4 + w)
        self.assertAlmostEqual(z.alpha1(white), .5, delta=.12)
        self.assertAlmostEqual(z.alpha1(brown), 1.5, delta=.12)

    def test_vt1_needs_a_clear_answer(self):
        r = random.Random(1)
        self.assertIsNone(z.vt1([.4 + r.gauss(0, .004) for _ in range(7000)]))
        self.assertIsNone(z.vt1([]))

    def test_vt1_found_when_noise_changes_with_pulse(self):
        r, rr, w, t = random.Random(3), [], 0, 0
        while t < 2700:
            hr = 130 + 40 * t / 2700
            mix = max(0, min(1, (165 - hr) / 35))  # de correlado a ruido blanco segun sube el pulso
            w = .97 * w + r.gauss(0, .0025)
            x = 60 / hr + mix * w + (1 - mix) * r.gauss(0, .004) + r.gauss(0, .001)
            rr.append(x)
            t += x
        self.assertTrue(135 < (z.vt1(rr) or 0) < 170, z.vt1(rr))

    def test_fit_reader(self):
        d = bytes([0x40, 0, 0]) + struct.pack("<H", 78) + bytes([1, 0, 10, 0x84])
        d += bytes([0]) + struct.pack("<5H", 400, 410, 65535, 65535, 65535)
        self.assertEqual(z.fit_rr(bytes([14, 0, 0, 0]) + struct.pack("<I", len(d)) + b".FIT\0\0" + d), [.4, .41])


if __name__ == "__main__":
    unittest.main()
