"""Lo que Garmin sabe y el monitor de actividades descarta: fuerza con pulso, sesiones perdidas y el umbral de cada fecha.
Solo sqlite, sin Flask: lo importa activity_monitor.py desde otro venv. Lo lee pmc.py.
Relleno completo: ../.venv/bin/python loads.py 2026-01-01
"""
import sqlite3
import sys
from datetime import date


def tables(c):
    c.execute("CREATE TABLE IF NOT EXISTS extra_loads(activity_id TEXT PRIMARY KEY,date TEXT,kind TEXT,sec REAL,hr REAL)")
    c.execute("CREATE TABLE IF NOT EXISTS lt_history(date TEXT PRIMARY KEY,hr REAL)")


def save(c, acts):
    """Guarda las que traen pulso. Las que ya estan en activities se ignoran al leer."""
    tables(c)
    rows = [(str(a["activityId"]), a["startTimeLocal"][:10], (a.get("activityType") or {}).get("typeKey") or "", a["duration"], a["averageHR"])
            for a in acts if a.get("activityId") and a.get("startTimeLocal") and (a.get("duration") or 0) > 300 and a.get("averageHR")]
    c.executemany("INSERT OR REPLACE INTO extra_loads VALUES(?,?,?,?,?)", rows)


def save_lt(c, rows):
    """rows: [(fecha, pulso)]. Un valor absurdo de Garmin no entra."""
    tables(c)
    c.executemany("INSERT OR REPLACE INTO lt_history VALUES(?,?)", [(d[:10], h) for d, h in rows if d and h and 150 <= h <= 205])


def sync(c, client, acts):
    save(c, acts)
    v = (client.get_lactate_threshold(latest=True) or {}).get("speed_and_heart_rate") or {}
    save_lt(c, [(v.get("calendarDate"), v.get("heartRate"))])
    c.commit()


if __name__ == "__main__":
    import garmin_ops
    import store
    a, b, g = sys.argv[1], date.today().isoformat(), garmin_ops.client()
    acts = g.get_activities_by_date(a, b)
    lt = g.get_lactate_threshold(latest=False, start_date=a, end_date=b, aggregation="daily").get("heart_rate") or []
    with sqlite3.connect(store.DB, timeout=30) as c:
        save(c, acts)
        save_lt(c, [(x["from"], x["value"]) for x in lt])
        print(len(acts), "actividades,", c.execute("SELECT count(*) FROM lt_history").fetchone()[0], "umbrales")
