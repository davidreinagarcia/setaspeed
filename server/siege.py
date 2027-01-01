"""El Asedio: estrategia km a km antes de un test o carrera, y analisis despues. No es una actividad en directo.

Los tiempos salen de lo que dicen los datos (prediccion de Garmin o el 5K ya hecho), no del deseo. Aguantar el plan vale mas que correr de mas.
"""
import json
import os
from datetime import date

from flask import jsonify, request

import garmin_ops as g
import reino
import config
import store

SCHEMA = "CREATE TABLE IF NOT EXISTS sieges (session_id INTEGER PRIMARY KEY, plan TEXT NOT NULL, target_s INTEGER NOT NULL, splits TEXT NOT NULL, sealed_at TEXT NOT NULL DEFAULT (datetime('now')))"
METRICS = str(config.DATA / "entreno_metrics.json")
HOLD = 4        # s/km de margen para dar una muralla por aguantada


def init():
    with store.conn() as c:
        c.execute(SCHEMA)


def secs(x):
    return sum(int(v) * 60 ** i for i, v in enumerate(reversed(str(x).split(":"))))


def mmss(s):
    s = round(s)
    return f"{s // 60}:{s % 60:02d}"


def riegel(t, a, b):
    return t * (b / a) ** 1.06


def main_part(steps):
    """(metros, ritmo medio s/km o None) del tramo de carrera."""
    for s in steps or []:
        if s.get("type") == "interval" and (s.get("dist_m") or 0) >= 3000:
            p = s.get("pace")
            return s["dist_m"], (1000 / p[0] + 1000 / p[1]) / 2 if p else None
    return None, None


def splits(total, km):
    """Reparto con salida frenada y ultimo km fuerte. Los segundos enteros suman justo el total."""
    off = [0.0] * km
    off[0], off[-1] = 3, -4
    if km > 3:
        off[1], off[-2] = 1, -1
    m, cum, out = sum(off) / km, 0.0, []
    for x in off:
        a = round(cum)
        cum += total / km + x - m
        out.append(round(cum) - a)
    return out


def test_time(c, before):
    """Segundos del ultimo 5K a tope del plan ya hecho antes de esa fecha."""
    for r in c.execute("SELECT a.lap_splits_json j FROM plan_sessions p JOIN activities a ON a.date=p.date AND a.activity_type='running' WHERE p.kind='test' "
                       "AND p.status!='skipped' AND p.date<? ORDER BY p.date DESC", (before,)):
        for lap in reino.laps_of(r["j"]):
            if abs((lap.get("distance") or 0) - 5000) < 100:
                return lap["duration"]
    return None


def predictions():
    try:
        with open(METRICS) as f:
            return json.load(f).get("pred") or {}
    except (OSError, ValueError):
        return {}


def options(m, goal_pace, pred, five):
    """Hasta tres planes, del mas prudente al mas ambicioso."""
    km = round(m / 1000)
    if five and km != 5:
        able, src = riegel(five, 5, km), f"tu 5K de {mmss(five)}"
    elif pred.get("5k") and km == 5:
        able, src = secs(pred["5k"]), "la predicción de Garmin"
    elif pred.get("10k"):
        able, src = secs(pred["10k"]) if km == 10 else riegel(secs(pred["10k"]), 10, km), "la predicción de Garmin"
    elif goal_pace:
        able, src = goal_pace * km, "el ritmo del plan"
    else:
        return []
    goal = goal_pace * km if goal_pace else None
    if goal and able - goal > 20:
        rows = [("nivel", "A tu nivel", able, f"Lo que dice {src}."), ("medio", "A medio camino", (able + goal) / 2, "Ambicioso, pero con salida de emergencia."),
                ("meta", "El objetivo", goal, f"Son {mmss(able - goal)} menos de lo que dice {src}. Solo si llegas muy fresco.")]
    else:
        base = min(able, goal) if goal else able
        rows = [("cabeza", "Con cabeza", base * 1.015, "Para llegar entero al último kilómetro."), ("nivel", "A tu nivel", base, f"Lo que dice {src}."),
                ("valiente", "Valiente", base * 0.985, "Si el día sale redondo. Si dudas en el km 2, no es el día.")]
    return [{"id": i, "name": n, "time_s": round(t), "why": w, "splits": splits(round(t), km)} for i, n, t, w in rows]


def attach(c, r, d):
    if r["kind"] not in ("test", "race"):
        return d
    m, pace = main_part(json.loads(r["steps_json"]) if r["steps_json"] else None)
    if not m:
        return d
    row = c.execute("SELECT plan,target_s,splits FROM sieges WHERE session_id=?", (r["id"],)).fetchone()
    d["siege"] = {"km": round(m / 1000), "options": [] if d.get("done") else options(m, pace, predictions(), test_time(c, r["date"])),
                  "plan": {"id": row["plan"], "time_s": row["target_s"], "splits": json.loads(row["splits"])} if row else None}
    return d


def fastest(points, dist):
    """Tramo mas rapido de esa distancia: [(segundos, pulso medio)] por km. points: (segundos, metros, pulso) crecientes."""
    ps = [p for i, p in enumerate(points) if i == 0 or p[1] > points[i - 1][1]]
    if not ps or ps[-1][1] - ps[0][1] < dist:
        return None

    def at(x, i):
        while i + 1 < len(ps) - 1 and ps[i + 1][1] < x:
            i += 1
        a, b = ps[i], ps[i + 1]
        return a[0] + (b[0] - a[0]) * (x - a[1]) / (b[1] - a[1]), i
    best, j = None, 0
    for t, x, _ in ps:
        if x + dist > ps[-1][1]:
            break
        e, j = at(x + dist, j)
        if best is None or e - t < best[0]:
            best = (e - t, t, x)
    _, t0, x0 = best
    out, i, prev = [], 0, t0
    for k in range(1, round(dist / 1000) + 1):
        t, i = at(x0 + 1000 * k, i)
        hr = [p[2] for p in ps if prev <= p[0] <= t and p[2]]
        out.append((t - prev, round(sum(hr) / len(hr)) if hr else None))
        prev = t
    return out


def report(real, plan):
    """Murallas y veredicto. Sin plan sellado se compara con el mismo reparto para el tiempo que hizo."""
    total = sum(s for s, _ in real)
    goal = plan["splits"] if plan else splits(round(total), len(real))
    walls = []
    for i, ((s, hr), p) in enumerate(zip(real, goal)):
        d = round(s - p)
        ok = abs(d) <= HOLD or (i == len(real) - 1 and d < 0)
        walls.append({"km": i + 1, "s": round(s), "plan": p, "diff": d, "hr": hr, "ok": ok})
    third = max(1, len(real) // 3)
    first, last = (sum(s for s, _ in x) / third for x in (real[:third], real[-third:]))
    say = []
    if walls[0]["diff"] < -HOLD:
        say.append(f"Saliste {-walls[0]['diff']} s más rápido {'de lo previsto' if plan else 'que con un reparto parejo'} en el primer kilómetro.")
    if last - first > 5:
        say.append(f"El final se te hizo largo: el último tercio fue {last - first:.0f} s por kilómetro más lento que el primero." + (" La cuenta de la salida se pagó ahí." if say else ""))
    elif first - last > 3:
        say.append(f"Acabaste más rápido de lo que saliste, {first - last:.0f} s por kilómetro. Así se toma un castillo.")
    else:
        say.append("Ritmo muy parejo de principio a fin.")
    if plan:
        d = round(total - plan["time_s"])
        say.append("Clavaste el tiempo del plan." if abs(d) <= 5 else f"Terminaste {mmss(abs(d))} {'por encima' if d > 0 else 'por debajo'} del plan.")
    worst = max(walls, key=lambda w: w["diff"])
    if worst["diff"] > HOLD:
        say.append(f"La muralla más dura fue el kilómetro {worst['km']}.")
    return {"total_s": round(total), "walls": walls, "held": sum(w["ok"] for w in walls), "say": say, "planned": bool(plan)}


def series(aid):
    f = f"{reino.STREAMS}/siege_{aid}.json"
    if os.path.exists(f):
        with open(f) as h:
            return json.load(h)
    d = g.client().get_activity_details(str(aid), maxchart=4000, maxpoly=0)
    ix = {m["key"]: m["metricsIndex"] for m in d.get("metricDescriptors") or []}
    if not {"sumDuration", "sumDistance"} <= set(ix):
        return []
    rows = [m["metrics"] for m in d.get("activityDetailMetrics") or []]
    hr = ix.get("directHeartRate")
    out = [(r[ix["sumDuration"]], r[ix["sumDistance"]], r[hr] if hr is not None else None) for r in rows if r[ix["sumDuration"]] is not None and r[ix["sumDistance"]] is not None]
    os.makedirs(reino.STREAMS, exist_ok=True)
    reino._write(f, out)
    return out


@reino.bp.get("/siege/<int:sid>")
def siege_result(sid):
    with store.conn() as c:
        r = c.execute("SELECT * FROM plan_sessions WHERE id=? AND kind IN ('test','race')", (sid,)).fetchone()
        a = r and c.execute("SELECT activity_id FROM activities WHERE date=? AND activity_type='running' ORDER BY distance_meters DESC LIMIT 1", (r["date"],)).fetchone()
        row = c.execute("SELECT target_s,splits FROM sieges WHERE session_id=?", (sid,)).fetchone()
    m, _ = main_part(json.loads(r["steps_json"]) if r and r["steps_json"] else None)
    if not a or not m:
        return jsonify(error="Todavía no hay carrera que analizar"), 404
    try:
        real = fastest(series(a["activity_id"]), m)
    except Exception as e:  # noqa: BLE001
        print("reino asedio:", e, flush=True)
        g.reset_client()
        return jsonify(error="Garmin no responde ahora mismo"), 502
    if not real:
        return jsonify(error=f"La actividad no llega a {m / 1000:g} km seguidos"), 404
    return jsonify(report(real, {"time_s": row["target_s"], "splits": json.loads(row["splits"])} if row else None))


@reino.bp.post("/siege")
def siege_seal():
    b = request.get_json(force=True, silent=True) or {}
    sid, plan = b.get("session"), b.get("plan")
    if not isinstance(sid, int) or isinstance(sid, bool):
        return jsonify(error="Entreno no válido"), 400
    with store.conn() as c:
        r = c.execute("SELECT * FROM plan_sessions WHERE id=? AND kind IN ('test','race') AND status NOT IN ('skipped','done')", (sid,)).fetchone()
        if not r:
            return jsonify(error="Esa carrera ya no está en el plan"), 404
        if r["date"] < date.today().isoformat() or c.execute("SELECT 1 FROM activities WHERE date=? AND activity_type='running'", (r["date"],)).fetchone():
            return jsonify(error="La estrategia se decide antes de salir"), 409
        if plan is None:
            c.execute("DELETE FROM sieges WHERE session_id=?", (sid,))
            return jsonify(ok=True)
        m, pace = main_part(json.loads(r["steps_json"]) if r["steps_json"] else None)
        o = next((x for x in (options(m, pace, predictions(), test_time(c, r["date"])) if m else []) if x["id"] == plan), None)
        if not o:
            return jsonify(error="Ese plan ya no vale. Recarga y elige otra vez"), 400
        c.execute("INSERT INTO sieges(session_id,plan,target_s,splits) VALUES(?,?,?,?) ON CONFLICT(session_id) DO UPDATE SET plan=excluded.plan,target_s=excluded.target_s,"
                  "splits=excluded.splits,sealed_at=datetime('now')", (sid, plan, o["time_s"], json.dumps(o["splits"])))
    return jsonify(ok=True)
