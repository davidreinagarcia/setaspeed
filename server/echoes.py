"""Los Ecos: la carrera de hoy contra tus yos de antes, medida en latidos por kilometro a un ritmo parecido. Nunca premia la velocidad.

Solo se comparan carreras a +-12 s/km. El ciclista no compite: cuenta que hacia esa misma semana en la bici.
"""
import statistics
from datetime import date, timedelta

from flask import jsonify

import reino
import store

NEAR = 12          # s/km
MIN_KM = 3
HARD = "%VO2_MAX%"  # con series, el ritmo medio no significa nada


def beats(r):
    return r["avg_heart_rate"] * r["duration_seconds"] / 60 / (r["distance_meters"] / 1000)


def pace(r):
    return r["duration_seconds"] / r["distance_meters"] * 1000


def compare(cur, runs, rides):
    d0, p = date.fromisoformat(cur["date"]), pace(cur)
    like = [r for r in runs if r["date"] < cur["date"] and abs(pace(r) - p) <= NEAR]
    out = []

    def add(kind, rows, when):
        if rows:
            b = statistics.median(beats(r) for r in rows)
            out.append({"id": kind, "beats": round(b), "m": round(1e6 / b), "n": len(rows), "when": when})
    if runs:
        born = date.fromisoformat(min(r["date"] for r in runs))
        end = (born + timedelta(days=90)).isoformat()
        if (d0 - born).days > 150:
            add("novato", [r for r in like if r["date"] <= end], born.isoformat())
    a, b = (d0 - timedelta(days=240)).isoformat(), (d0 - timedelta(days=120)).isoformat()
    add("diesel", [r for r in like if a <= r["date"] <= b], (d0 - timedelta(days=180)).isoformat())
    if like:
        r = min(like, key=beats)
        add("record", [r], r["date"])
    bike = None
    for y in range(d0.year - 1, d0.year - 12, -1):
        try:
            m = d0.replace(year=y)
        except ValueError:
            m = d0.replace(year=y, day=28)
        lo, hi = (m - timedelta(days=3)).isoformat(), (m + timedelta(days=3)).isoformat()
        w = [r for r in rides if lo <= r["date"] <= hi]
        if w:
            bike = {"year": y, "n": len(w), "km": round(sum(r["distance_meters"] or 0 for r in w) / 1000), "h": round(sum(r["duration_seconds"] or 0 for r in w) / 3600, 1)}
            break
    b = beats(cur)
    return {"now": {"beats": round(b), "m": round(1e6 / b), "pace": round(p)}, "echoes": out, "bike": bike, "near": NEAR}


@reino.bp.get("/echoes/<int:aid>")
def echoes(aid):
    with store.conn() as c:
        q = "SELECT activity_id,date,distance_meters,duration_seconds,avg_heart_rate FROM activities WHERE "
        runs = c.execute(q + "activity_type='running' AND distance_meters>=? AND avg_heart_rate>0 AND duration_seconds>0 AND COALESCE(training_effect_label,'') NOT LIKE ? ORDER BY date",
                         (MIN_KM * 1000, HARD)).fetchall()
        rides = c.execute(q + "activity_type IN ('cycling','mountain_biking')").fetchall()
        cur = next((r for r in runs if str(r["activity_id"]) == str(aid)), None)
    if not cur:
        return jsonify(error="Esta carrera no se puede comparar"), 404
    return jsonify(compare(cur, runs, rides))
