#!/usr/bin/env python3
"""La ficha que ve el coach: recuperacion, ritmos, volumen, topes y plan a 14 dias. Solo lectura. Uso: python3 skills/running-coach/scripts/snapshot.py"""
import pathlib
import sys

root = next(p for p in pathlib.Path(__file__).resolve().parents if (p / "server" / "athlete.py").exists())
sys.path.insert(0, str(root / "server"))
import athlete  # noqa: E402
import coach  # noqa: E402
import config  # noqa: E402
import store  # noqa: E402

store.init()
for module in ("overload", "party", "lead"):
    __import__(module).init()
with store.conn() as c:
    print(config.personalize(athlete.brief(c, coach.cached_metrics())))
