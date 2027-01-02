"""Stats divertidas (/reino/fun): numeros reales de cada año y de siempre, para que app/js/fun.js los compare con el mundo.

Cada periodo trae correr y todos los deportes. Sudor y calorias son estimaciones de Garmin.
"""
from collections import defaultdict
from datetime import date

from flask import Blueprint, jsonify

import reino
import store

bp = Blueprint("fun", __name__, url_prefix="/api/entreno/reino")
Q = """SELECT date,activity_type t,distance_meters m,duration_seconds s,calories kcal,avg_heart_rate hr,
json_extract(raw_json,'$.summaryDTO.startTimeLocal') at,json_extract(raw_json,'$.summaryDTO.elevationGain') up,
json_extract(raw_json,'$.summaryDTO.steps') steps,json_extract(raw_json,'$.summaryDTO.waterEstimated') water
FROM activities WHERE date IS NOT NULL"""


def total(rows, nights):
    o = {k: 0 for k in ("km", "n", "h", "up", "beats", "litres", "kcal", "steps")}
    hours, dow, days, sports = [0] * 24, [0] * 7, defaultdict(float), defaultdict(lambda: [0, 0])
    for r in rows:
        s, km = r["s"] or 0, (r["m"] or 0) / 1000
        o["n"] += 1
        o["km"] += km
        o["h"] += s / 3600
        o["up"] += r["up"] or 0
        o["beats"] += (r["hr"] or 0) * s / 60
        o["litres"] += (r["water"] or 0) / 1000
        o["kcal"] += r["kcal"] or 0
        o["steps"] += r["steps"] or 0
        if r["at"]:
            hours[int(r["at"][11:13])] += 1
        dow[date.fromisoformat(r["date"]).weekday()] += km
        days[r["date"]] += km
        if km:
            sports[r["t"]][0] += 1
            sports[r["t"]][1] += km
    o = {k: round(v, 1) for k, v in o.items()}
    o.update(hours=hours, dow=[round(x, 1) for x in dow], days={d: round(v, 1) for d, v in days.items()}, journey=reino.journey(o["km"]),
             longest=round(max(((r["m"] or 0) / 1000 for r in rows), default=0), 1), walked=sum(n["steps"] or 0 for n in nights),
             sports=[[t, n, round(k, 1)] for t, (n, k) in sorted(sports.items(), key=lambda x: -x[1][1])])
    sleep = [n for n in nights if n["sleep"]]
    rhr = [n["rhr"] for n in nights if n["rhr"]]
    o["sleep"] = {"nights": len(sleep), "h": round(sum(n["sleep"] for n in sleep) / 3600), "deep": round(sum(n["deep"] or 0 for n in sleep) / 3600),
                  "rem": round(sum(n["rem"] or 0 for n in sleep) / 3600)} if sleep else None
    o["rhr"] = round(sum(rhr) / len(rhr)) if rhr else None
    return o


def span(rows, nights, rhr, prefer):
    """Lo que se ve de entrada (correr, o todo si no hubo carreras) y en "alt" la otra cuenta, si es distinta."""
    runs = [r for r in rows if r["t"] == "running"]
    both = {"run": runs, "all": rows}
    first = prefer if both[prefer] else "all"
    out = {**total(both[first], nights), "sport": first, "alt": None}
    if runs and len(runs) < len(rows):
        other = "all" if first == "run" else "run"
        out["alt"] = {**total(both[other], nights), "sport": other}
    for o in (out, out["alt"]):
        if o:
            o["rhr"] = o["rhr"] or rhr  # antes de 2026 no hay pulso en reposo guardado
    return out


@bp.get("/fun")
def fun():
    """Un periodo por cada año con actividad, mas el año en curso desde el 1 de enero, y "ever"."""
    now = date.today().year
    with store.conn() as c:
        acts = c.execute(Q).fetchall()
        nights = c.execute("SELECT date,sleep_duration_s sleep,deep_sleep_s deep,rem_sleep_s rem,resting_hr rhr,steps FROM daily_metrics").fetchall()
    ever = span(acts, nights, None, "all")
    out = {}
    for y in sorted({r["date"][:4] for r in acts} | {str(now)}, reverse=True):
        out[y] = span([r for r in acts if r["date"][:4] == y], [n for n in nights if n["date"][:4] == y], ever["rhr"], "run")
    out["ever"] = ever
    return jsonify(spans=out, since=min((r["date"] for r in acts), default=str(now))[:4], today=date.today().isoformat())
