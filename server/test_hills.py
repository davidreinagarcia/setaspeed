"""python -m unittest test_hills"""
import sqlite3
import unittest

import hills


def run(shape, hr=lambda m: 150, pace=300):
    """Puntos cada 10 m con la altura de shape(m)."""
    return [(m, m * pace / 1000, shape(m), hr(m)) for m in range(0, 6001, 10)]


RAMP = lambda m: min(max(m - 3000, 0), 400) * 0.05  # noqa: E731  400 m al 5 %
V = lambda p, g, up=0, dn=0: {"averageSpeed": 1000 / p, "avgGradeAdjustedSpeed": 1000 / g, "distance": 1000, "elevationGain": up, "elevationLoss": dn}  # noqa: E731


class T(unittest.TestCase):
    def test_llano_no_dice_nada(self):
        h = hills.read(run(lambda m: 10 + (m // 10 % 2) * 0.4))
        self.assertEqual(h["climbs"], [])
        self.assertEqual(hills.text(h), "")

    def test_una_cuesta(self):
        h = hills.read(run(RAMP, lambda m: 170 if 3050 < m < 3450 else 150))
        self.assertEqual(len(h["climbs"]), 1)
        x = h["climbs"][0]
        self.assertAlmostEqual(x["up"], 20, delta=2)
        self.assertLess(x["flat"], x["pace"] - 40)
        self.assertEqual(x["hr"][1], 170)
        self.assertEqual(h["flat"], 150)
        self.assertGreater(h["hr"], 150)

    def test_fallo_del_altimetro(self):
        self.assertEqual(hills.read(run(lambda m: 0 if m < 3000 else 30))["climbs"], [])

    def test_disculpa_con_tope(self):
        c = [{"up": 20}]
        self.assertEqual(hills.fair(158, {"climbs": c, "hr": 158, "flat": 154}), 154)
        self.assertEqual(hills.fair(175, {"climbs": c, "hr": 175, "flat": 150}), 169)
        self.assertEqual(hills.fair(158, {"climbs": [], "hr": 158, "flat": 150}), 158)
        self.assertEqual(hills.fair(158, {}), 158)
        self.assertIsNone(hills.fair(None, {}))

    def test_ritmo_en_llano(self):
        self.assertEqual(round(hills.lap_pace(V(292, 282, 17, 2))), 282)
        self.assertEqual(round(hills.lap_pace(V(300, 290, 7, 5))), 300)     # casi llano: el real
        self.assertEqual(round(hills.lap_pace(V(300, 200, 40))), 300)       # ajuste absurdo: el real
        self.assertEqual(hills.lap_note(V(300, 300)), "")
        self.assertIn("+22 m, en llano 4:45", hills.lap_note(V(298, 285, 22)))

    def test_la_cuesta_disculpa_nunca_acusa(self):
        self.assertEqual(round(hills.near(V(262, 247, 15), 244, 250)), 247)  # lenta por la cuesta: vale
        self.assertEqual(round(hills.near(V(247, 230, 15), 244, 250)), 247)  # en ritmo cuesta arriba: no es ir rapido
        self.assertEqual(round(hills.near(V(235, 246, 0, 15), 244, 250)), 246)  # bajando

    def test_base_sin_tabla(self):
        self.assertEqual(hills.get(sqlite3.connect(":memory:"), 1), {})


if __name__ == "__main__":
    unittest.main()
