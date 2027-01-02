"""Forma, fatiga y estado: el grafico de rendimiento clasico (medias exponenciales de 42 y 7 dias de la carga diaria).

La carga es TSS por pulso: una hora al pulso de umbral son 100. Con vueltas se suma vuelta a vuelta, que en series la media engaña.
No se usa la carga de Garmin porque va en otra escala y las bandas del estado (+5 fresco, -30 pasado) estan hechas para TSS.
La fuerza cuenta si se grabo con pulso (loads.py), y el umbral es el que Garmin daba en cada fecha. El estado de un dia es la forma menos la fatiga de la vispera: como llega a ese dia.
"""
import math
from bisect import bisect_right
from datetime import date, timedelta

from flask import jsonify

import loads
import reino
import store

LONG, SHORT = 42, 7
START = "2026-01-01"     # antes solo hay bici suelta
WARM = 90                # dias hasta que la forma deja de depender de que el registro empieza de cero
PER_HOUR = {"easy": 64, "aerobic": 68, "long": 70, "threshold": 82, "vo2max": 82, "race_pace": 82, "test": 84, "race": 96}
GYM = 23                 # lo que le cuesta una sesion de fuerza, media de las 16 que grabo con pulso en 2026
MIN_KM = {"threshold": 5.0, "vo2max": 5.1, "race_pace": 5.0, "test": 5.1, "race": 3.9}
ZONES = [(20, "muy descansado"), (5, "fresco"), (-10, "equilibrado"), (-30, "cargando"), (-math.inf, "muy cargado")]


def tss(sec, hr, laps=None, lt=None):
    """Carga de una actividad. None si no hay pulso."""
    part = [(x["duration"], x["averageHR"]) for x in (reino.laps_of(laps) if laps else []) if x.get("duration") and x.get("averageHR")]
    if sum(d for d, _ in part) < 0.8 * (sec or 0):
        part = [(sec, hr)] if sec and hr else []
    return sum(d / 3600 * (h / (lt or reino.LT_HR)) ** 2 * 100 for d, h in part) if part else None


def zone(v):
    return next(n for lo, n in ZONES if v >= lo)


def planned(r):
    """Carga que se espera de una sesion del plan, con lo que suele costarle cada tipo."""
    if r["kind"].startswith("gym"):
        return GYM
    if r["kind"] not in PER_HOUR:
        return 0
    mins = r["km_target"] * MIN_KM.get(r["kind"], 5.5) if r["km_target"] else r["min_target"] or 0
    return mins / 60 * PER_HOUR[r["kind"]]


def thresholds(c):
    """fecha -> pulso de umbral que Garmin daba ese dia; antes del primero, el primero."""
    rows = c.execute("SELECT date,hr FROM lt_history ORDER BY date").fetchall()
    days = [r["date"] for r in rows]
    return lambda d: rows[max(bisect_right(days, d) - 1, 0)]["hr"] if rows else reino.LT_HR


def series(c, today=None):
    """(dias hasta hoy, dias del plan por delante). Cada dia: date, tss, ctl, atl, tsb."""
    t, load, todo = today or date.today(), {}, {}
    ran, gym, known = set(), set(), set()
    loads.tables(c)
    lt = thresholds(c)
    for r in c.execute("SELECT activity_id,date,activity_type k,duration_seconds s,avg_heart_rate hr,lap_splits_json laps FROM activities WHERE date>=? AND date<=?", (START, t.isoformat())):
        d = r["date"][:10]
        load[d] = load.get(d, 0) + (tss(r["s"], r["hr"], r["laps"], lt(d)) or 0)
        known.add(str(r["activity_id"]))
        if "running" in r["k"]:
            ran.add(d)
    for r in c.execute("SELECT * FROM extra_loads WHERE date>=? AND date<=?", (START, t.isoformat())):
        if r["activity_id"] not in known:
            load[r["date"]] = load.get(r["date"], 0) + tss(r["sec"], r["hr"], None, lt(r["date"]))
            (ran if "running" in r["kind"] else gym).add(r["date"])
    # Fuerza marcada a mano, sin grabar: se le supone el coste medio
    for r in c.execute("SELECT DISTINCT date FROM plan_sessions WHERE date>=? AND date<=? AND kind LIKE 'gym%' AND status='done'", (START, t.isoformat())):
        if r["date"] not in gym:
            load[r["date"]] = load.get(r["date"], 0) + GYM
    last = t
    for r in c.execute("SELECT date,kind,km_target,min_target,status FROM plan_sessions WHERE date>=? AND status NOT IN ('skipped','done')", (t.isoformat(),)):
        if r["date"] not in (gym if r["kind"].startswith("gym") else ran):
            todo[r["date"]] = todo.get(r["date"], 0) + planned(r)
            last = max(last, date.fromisoformat(r["date"]))
    ctl = atl = 0.0
    d, past, ahead = date.fromisoformat(START), [], []
    while d <= last:
        k = d.isoformat()
        v, tsb = (load.get(k, 0) if d <= t else todo.get(k, 0)), ctl - atl
        ctl += (v - ctl) * (1 - math.exp(-1 / LONG))
        atl += (v - atl) * (1 - math.exp(-1 / SHORT))
        row = {"date": k, "tss": round(v), "ctl": round(ctl, 1), "atl": round(atl, 1), "tsb": round(tsb, 1)}
        (past if d <= t else ahead).append(row)
        if d == t and todo.get(k):  # lo de hoy aun por hacer cuenta para mañana, no para lo ya hecho
            ctl += todo[k] * (1 - math.exp(-1 / LONG))
            atl += todo[k] * (1 - math.exp(-1 / SHORT))
        d += timedelta(days=1)
    return past, ahead


def goals(c, t):
    return c.execute("SELECT date,kind,title FROM plan_sessions WHERE date>=? AND kind IN ('test','race') AND status NOT IN ('skipped','done') ORDER BY date", (t.isoformat(),)).fetchall()


def lines(c, today=None):
    """Para la ficha del coach."""
    t = today or date.today()
    past, ahead = series(c, t)
    now, ago = past[-1], past[-29] if len(past) > 28 else past[0]
    day = {r["date"]: r for r in ahead}
    out = [f"forma {now['ctl']:.0f} (hace 4 semanas {ago['ctl']:.0f}), fatiga {now['atl']:.0f}, estado de hoy {now['tsb']:+.0f}: {zone(now['tsb'])}"]
    near = [r for r in ahead if r["date"] <= (t + timedelta(days=28)).isoformat()]
    if near:
        low = min(near, key=lambda r: r["tsb"])
        out.append(f"con el plan tal cual: punto mas cargado en 4 semanas, {low['tsb']:+.0f} el {low['date']} ({zone(low['tsb'])})")
    out += [f"llegaria al {g['title']} ({g['date']}) con estado {day[g['date']]['tsb']:+.0f} ({zone(day[g['date']]['tsb'])}) y forma {day[g['date']]['ctl']:.0f}" for g in goals(c, t) if g["date"] in day]
    return out


@reino.bp.get("/pmc")
def pmc_view():
    t = date.today()
    with store.conn() as c:
        past, ahead = series(c, t)
        ev = [dict(g) for g in goals(c, t)]
    return jsonify(past=past[WARM:] or past, ahead=ahead, goals=ev, zone=zone(past[-1]["tsb"]))
