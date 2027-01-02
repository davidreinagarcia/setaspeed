"""python -m unittest test_workout. Fichas de sesion -> fila del plan."""
import unittest

import reino
import workout as w

U = {"kind": "threshold", "reps": 5, "work": {"km": 1}, "rest_s": 90, "pace": ["4:05", "4:10"], "hr_cap": 178}


class T(unittest.TestCase):
    def test_single(self):
        r = w.build(U)
        self.assertEqual((r["title"], len(r["steps"])), ("Umbral 5x1000 m @ 4:05-4:10/km", 3))
        self.assertIn("sin pasar de 178", r["description"])

    def test_continuous(self):
        r = w.build({"kind": "threshold", "reps": 1, "work": {"min": 20}, "pace": ["4:05", "4:12"]})
        self.assertEqual((r["title"], [s["type"] for s in r["steps"]], r["min_target"]), ("Umbral 20 min seguidos @ 4:05-4:12/km", ["warmup", "interval", "cooldown"], 45))

    def test_mixed(self):
        r = w.build({"kind": "race_pace", "sets": [{"reps": 3, "work": {"km": 2}, "rest_s": 90, "pace": ["3:48", "3:54"]}, {"reps": 4, "work": {"km": 0.4}, "rest_s": 60, "pace": ["3:35", "3:42"]}]})
        self.assertEqual(r["title"], "Ritmo 10K 3x2000 m @ 3:48-3:54/km + 4x400 m @ 3:35-3:42/km")
        self.assertEqual(len([s for s in reino.flat_steps(r["steps"], "race_pace") if s["hard"]]), 7)

    def test_hills(self):
        r = w.build({"kind": "vo2max", "hill": True, "reps": 8, "work": {"min": 1.5}, "rest_s": 150})
        self.assertEqual(r["title"], "VO2max 8x1,5 min en cuesta")
        self.assertNotIn("pace", r["steps"][1]["steps"][0])
        self.assertGreaterEqual(reino.difficulty("vo2max", r["min_target"], r["steps"]), 5)

    def test_short_hills(self):
        r = w.build("suave 7 +6c | Potente y suelto.")
        self.assertEqual((r["kind"], r["title"], r["km_target"]), ("easy", "Suave 7 km + 6 cuestas cortas", 7))
        hard = [s for s in reino.flat_steps(r["steps"], "easy") if s["hard"]]
        self.assertEqual((len(hard), hard[0]["sec"], hard[0]["pace"]), (6, 10, None))
        self.assertEqual(reino.tier(reino.difficulty("easy", r["min_target"], r["steps"]), "easy"), "")
        st = reino.stars("easy", r["description"], 7, r["steps"], {"km": 7.1, "hr": 149, "hills": {}}, [])
        self.assertTrue(all(x["ok"] for x in st))
        with self.assertRaises(ValueError):
            w.build("suave 9 +6c fin2@4:10-4:20")

    def test_simulated_race(self):
        r = w.build({"kind": "test", "sim": True, "km": 5})
        self.assertEqual((r["kind"], r["title"]), ("test", "Carrera simulada 5K a tope"))
        self.assertEqual(w.build({"kind": "test", "km": 5})["title"], "Test 5K a tope")
        for km in (5, 8, 10):
            b = w.build({"kind": "test", "sim": True, "km": km})
            self.assertEqual(reino.tier(reino.difficulty("test", b["min_target"], b["steps"])), "boss")
        for bad in ({"kind": "test", "sim": True, "km": 3}, {"kind": "race", "sim": True, "km": 5}):
            with self.assertRaises(ValueError):
                w.build(bad)

    def test_line(self):
        t = lambda s: w.build(s)["title"]
        self.assertEqual(w.build("umbral 5x1km@4:05-4:10 r90 fc178"), w.build(U))
        self.assertEqual(t("Aeróbico 10 + 6r | Suelto."), "Aeróbico 10 km + 6 rectas")
        self.assertEqual(t("tirada 14 fin4@4:10-4:20"), "Tirada larga 14 km (últimos 4 a 4:10-4:20)")
        self.assertEqual(t("umbral 20min@4:05-4:12"), "Umbral 20 min seguidos @ 4:05-4:12/km")
        m = w.build("ritmo10k 3x2km@3:48-3:54 r90 + 4x400m@3:35-3:42 r60 b200")
        self.assertEqual(m["title"], "Ritmo 10K 3x2000 m @ 3:48-3:54/km + 4x400 m @ 3:35-3:42/km")
        self.assertIn("3:20 entre bloques", m["description"])
        self.assertEqual(w.build("cuestas 8x90s r150"), w.build({"kind": "vo2max", "hill": True, "reps": 8, "work": {"min": 1.5}, "rest_s": 150}))
        self.assertEqual((t("test 5"), t("simulada 8"), t("carrera 10")), ("Test 5K a tope", "Carrera simulada 8K a tope", "Carrera 10K a tope"))
        g = w.build("torso 45: Press banca 3x8, Remo 3x10, Curl 12,5 kg 3x10 | Sin ir al fallo.")
        self.assertEqual((g["kind"], g["min_target"]), ("gym_upper", 45))
        self.assertIn("Sin ir al fallo.", g["description"])
        self.assertEqual((t("core 20: Plancha 3x40 s, Bicho muerto 3x10, Puente 3x12"), t("descanso | Paseo.")), ("Core y torso", "Descanso"))
        for bad in ("umbral 5x1km r90", "umbral 5x1km@4:05-4:10", "suave", "suave 9 mucho", "cuestas 8x90s@3:40-3:50 r90", "fartlek 8", "descanso total", "suave 14 +6r fin4@4:10-4:20", "torso 45: Remo 3x8", ""):
            with self.assertRaises(ValueError, msg=bad):
                w.build(bad)

    def test_rejects(self):
        for bad in ({**U, "reps": 12, "work": {"min": 8}}, {**U, "pace": ["3:00", "3:05"]}, {**U, "hill": True}, {"kind": "vo2max", "sets": [{}] * 4}, {**U, "work": {}}):
            with self.assertRaises(ValueError):
                w.build(bad)


if __name__ == "__main__":
    unittest.main()
