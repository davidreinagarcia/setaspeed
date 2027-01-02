"""python -m unittest test_memo"""
import json
import os
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

import store

store.DB = os.path.join(tempfile.mkdtemp(), "m.db")
import athlete  # noqa: E402
import coach  # noqa: E402
import memo  # noqa: E402
import party  # noqa: E402
import planner  # noqa: E402

store.init()
coach.init()
party.init()
with store.conn() as _c:
    _c.execute("DROP TABLE IF EXISTS activities"); _c.execute("CREATE TABLE activities(date,activity_type,name,distance_meters,avg_heart_rate,training_load)")
    _c.execute("DROP TABLE IF EXISTS daily_metrics"); _c.execute("CREATE TABLE daily_metrics(date,hrv_last_night_avg,sleep_score,resting_hr,readiness_score)")
D = lambda n: (date.today() + timedelta(days=n)).isoformat()  # noqa: E731


class T(unittest.TestCase):
    def setUp(self):
        memo.ROOT = Path(tempfile.mkdtemp())
        self.asked = []
        planner.garmin_sync, coach.SEND, athlete.refresh = lambda s: [], None, lambda: None
        self.real, coach.chat_prompt = coach.chat_prompt, lambda m, h: "P\n" + memo.text(m)

    def tearDown(self):
        coach.chat_prompt = self.real

    def chat(self, msg, *answers):
        it = iter(answers)
        coach.ask = lambda p, s, *a: self.asked.append(p) or json.dumps(next(it))
        return coach.chat(msg, [])[0]

    def test_write_update_forget(self):
        t = self.chat("este semestre rindo mejor martes y jueves", {"reply": "Hecho", "memo": [f"horario/semestre | {D(0)}..{D(120)} | Rinde mejor martes y jueves | - Lunes: clase hasta tarde"]})
        self.assertIn("Apuntado en la libreta: Rinde mejor martes y jueves", t)
        self.assertIn("horario/semestre (+): Rinde mejor", memo.text())
        self.assertNotIn("clase hasta tarde", memo.text("hola"))                     # el detalle no viaja si no toca
        self.assertIn("clase hasta tarde", memo.text("cambia lo del semestre"))
        self.assertIn("clase hasta tarde", memo.text(whole=True))
        self.assertIn("semestre.md", (memo.ROOT / "index.md").read_text())
        self.assertIn("Actualizado", self.chat("el semestre cambia", {"reply": "Ok", "memo": ["horario/semestre | siempre | Rinde mejor miercoles"]}))
        self.assertEqual(len(list((memo.ROOT / "archivo/horario").glob("*.md"))), 1)
        self.chat("olvida eso", {"reply": "Ok", "memo": ["x horario/semestre"]})
        self.assertEqual(memo.text(), "vacia")
        self.assertEqual(len(list((memo.ROOT / "archivo/horario").glob("*.md"))), 2)

    def test_detail_is_never_overwritten_blind(self):
        memo.apply(["equipo/gym | siempre | Va al CRC | Cierra a las 23"])
        self.chat("otra cosa", {"reply": "a", "memo": ["equipo/gym | siempre | Va a otro"]}, {"reply": "b", "memo": ["equipo/gym | siempre | Va a otro | Cierra a las 23"]})
        self.assertEqual(len(self.asked), 2)
        self.assertIn("Cierra a las 23", self.asked[1])
        self.assertIn("Cierra a las 23", memo.get("equipo/gym"))

    def test_expired_goes_to_archive(self):
        memo.apply(["vida/viaje | siempre | En Madrid"])
        p = memo.ROOT / "vida/viaje.md"
        p.write_text(p.read_text().replace("dicho:", f"hasta: {D(-1)}\ndicho:"))
        self.assertEqual(memo.text(), "vacia")
        self.assertFalse(p.exists())
        self.assertNotIn("Madrid", (memo.ROOT / "index.md").read_text())
        memo.apply(["vida/gato | siempre | Tiene un gato"])
        p = memo.ROOT / "vida/gato.md"
        p.write_text(p.read_text().replace(D(0), D(-200)))
        self.assertIn("sin confirmar desde", memo.text())

    def test_bad_lines_are_refused(self):
        for s in ("../../etc/x | siempre | a", "horario/../x | siempre | a", "otra/x | siempre | a", "horario/x | mañana | a", f"horario/x | {D(-3)} | a", "horario/x | siempre | ",
                  "horario/x | siempre | " + "a" * 300, "x horario/noexiste", 7, "horario/y | 2027-13-40 | a", "horario/index | siempre | a"):
            self.assertTrue(memo.check([s]), s)
        self.assertEqual(list(memo.ROOT.rglob("*.md")), [])
        memo.ROOT.joinpath("vida").mkdir()
        memo.ROOT.joinpath("vida/suelto.md").write_text("sin cabecera")               # lo escribio otra mano: no rompe nada
        self.assertEqual(memo.text(), "vacia")
        memo.index()

    def test_listing_is_free(self):
        self.assertIn("en blanco", self.chat("¿Qué tienes apuntado?"))
        memo.apply(["normas/plan | siempre | Manda él"])
        self.assertIn("Manda él", self.chat("qué sabes de mí"))
        self.assertEqual(self.asked, [])

    def test_disk_failure_is_told(self):
        memo.apply(["normas/plan | siempre | Manda él"])
        old, memo.apply = memo.apply, lambda x: (_ for _ in ()).throw(OSError("lleno"))
        try:
            self.assertIn("No he podido escribirlo", self.chat("recuerda X", {"reply": "Hecho", "memo": ["normas/nueva | siempre | X"]}))
        finally:
            memo.apply = old


if __name__ == "__main__":
    unittest.main()
