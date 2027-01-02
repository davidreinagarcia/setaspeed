"""python -m unittest test_comida. BD temporal."""
import os
import re
import tempfile
import unittest
from datetime import date, timedelta
from itertools import product

import store

store.DB = os.path.join(tempfile.mkdtemp(), "f.db")
store.init()
import comida  # noqa: E402
import sensors  # noqa: E402

D = lambda n: (date.today() + timedelta(days=n)).isoformat()  # noqa: E731
ART = {"tostada", "platano", "cafe", "agua", "gel", "sales", "plato", "yogur", "pasta", "bocadillo", "huevos"}


class T(unittest.TestCase):
    def test_todas_las_combinaciones_son_sanas(self):
        for k, m, hot, mo, do, t in product((*comida.RUN, "gym_upper", "gym_lower"), (None, 28, 59, 60, 89, 90, 150), (0, 1), (0, 1), (0, 1), (None, *comida.DAY, *comida.HARD, "long")):
            f = comida.advise(k, m, hot, mo, do, t, n=(m or 0) + do)
            for b in ("pre", "mid", "post"):
                self.assertIn(f[b]["img"], ART)
                self.assertLess(len(f[b]["text"]), 330, (k, m, f[b]["text"]))
                self.assertFalse(re.search(r"adelgaz|caloría|déficit|peso|engord|—|–", str(f[b])))

    def test_se_adapta(self):
        a = comida.advise
        self.assertEqual(a("easy", 33)["mid"]["head"], "Nada")
        self.assertIn("30 a 60 g", a("long", 100)["mid"]["head"])
        self.assertNotIn("gel", a("long", 66)["mid"]["img"])
        self.assertIn("proteína", a("gym_lower", 60)["post"]["head"])
        self.assertIn("sáltatelo", a("threshold", 50)["pre"]["coffee"])
        self.assertNotIn("sáltatelo", a("threshold", 50, morning=True)["pre"]["coffee"])
        self.assertNotIn("coffee", a("easy", 40)["pre"])
        self.assertIn("ayunas", a("threshold", 50, morning=True)["pre"]["text"])
        self.assertIsNone(a("rest", None))
        self.assertIn("test", a("rest", None, tomorrow="test")["day"]["head"])

    def test_el_coach_solo_la_recibe_si_preguntas(self):
        import coach
        for q in ("¿qué desayuno antes del test?", "me sienta mal el gel", "qué puedo comer hoy"):
            self.assertIn("COMIDA", coach.food_note(q), q)
        for q in ("¿cómo voy?", "hoy voy como un tiro", "mañana no puedo", "", None):
            self.assertEqual(coach.food_note(q), "", q)

    def test_attach(self):
        with store.conn() as c:
            sensors.init() if hasattr(sensors, "init") else None
            c.execute("DROP TABLE IF EXISTS activities"); c.execute("CREATE TABLE activities(activity_id TEXT,date TEXT,activity_type TEXT)")
            c.execute("CREATE TABLE IF NOT EXISTS run_weather(activity_id TEXT PRIMARY KEY,temp REAL,feels REAL,dew REAL,hum REAL,wind REAL,gap_min REAL)")
            for n, k, t, m in ((-1, "easy", "Suave", 30), (0, "easy", "Suave", 30), (0, "gym_upper", "Gym", 60), (1, "threshold", "Umbral", 50), (2, "rest", "Vuelo a Atlanta", None), (4, "rest", "Descanso", None)):
                c.execute("INSERT INTO plan_sessions(date,kind,title,min_target) VALUES(?,?,?,?)", (D(n), k, t, m))
            g = [comida.attach(c, r, {}).get("food") for r in c.execute("SELECT * FROM plan_sessions ORDER BY id").fetchall()]
            self.assertIsNone(g[0])
            self.assertIn("dos sesiones", g[1]["post"]["text"])
            self.assertIn("Mañana hay series", g[1]["post"]["text"])
            self.assertIn("vuelo", g[4]["day"]["text"])
            self.assertIsNone(g[5])
            r = c.execute("SELECT * FROM plan_sessions WHERE kind='threshold'").fetchone()
            self.assertNotIn("food", comida.attach(c, r, {"party": "bestia"}))


if __name__ == "__main__":
    unittest.main()
