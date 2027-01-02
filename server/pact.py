"""Pacto de Lacre: un voto antes de entrenar, juzgado despues con las vueltas del reloj. Ningun voto premia correr mas rapido."""
import json
import re
from datetime import date

from flask import jsonify, request

import hills
import reino
import store
import workout

SCHEMA = "CREATE TABLE IF NOT EXISTS pacts (session_id INTEGER PRIMARY KEY, vow TEXT NOT NULL, sealed_at TEXT NOT NULL DEFAULT (datetime('now')))"
MARGIN = 3        # s/km, el mismo margen que las medallas
SPREAD = 6        # s/km entre la serie mas rapida y la mas lenta
EXTRA_KM = 0.5


def init():
    with store.conn() as c:
        c.execute(SCHEMA)


def mmss(s):
    s = round(s)
    return f"{s // 60}:{s % 60:02d}"


def vows(kind, description, km_target, steps):
    """[(id, texto)] que tienen sentido para esta sesion; vacio si no hay nada medible."""
    goals = [s for s in reino.flat_steps(steps, kind) if s["hard"] and s["pace"]]
    if goals:
        out = [("techo", f"Ninguna serie por debajo de {mmss(min(g['pace'][0] for g in goals) - MARGIN)}")]
        if len(goals) > 1 and len({tuple(g["pace"]) for g in goals}) == 1:
            out.append(("iguales", f"Todas las series en {SPREAD} segundos"))
        cap = re.search(r"pasar de (\d{3})", description or "")
        if cap:
            out.append(("pulso", f"Ninguna serie pasa de {cap[1]} ppm"))
        return out
    if kind in ("easy", "long", "aerobic"):
        out = [("suave", f"Pulso medio de {reino.EASY_HR_MAX} o menos")]
        if km_target:
            out.append(("justo", f"Ni un kilómetro de más: {km_target:g} y a casa".replace(".", ",")))
        return out
    return []


def judge(vow, kind, description, km_target, steps, act, laps):
    """(cumplido o None, por que). None: el reloj no dejo datos para juzgarlo."""
    if vow == "suave":
        return (act["hr"] <= reino.EASY_HR_MAX, f"Pulso medio {act['hr']:.0f}") if act.get("hr") else (None, "El reloj no guardó el pulso")
    if vow == "justo":
        return (act["km"] <= km_target + EXTRA_KM, f"{act['km']:.1f} km de {km_target:g}".replace(".", ",")) if km_target else (None, "Ya no hay distancia prevista")
    goals = [s for s in reino.flat_steps(steps, kind) if s["hard"] and s["pace"]]
    reps = [x for x in laps if x.get("intensityType") in ("ACTIVE", "INTERVAL") and (x.get("averageSpeed") or 0) > 0 and (x.get("duration") or 0) >= 60]
    if not goals or len(reps) != len(goals):
        return None, "El reloj no marcó las series, así que no hay veredicto"
    pace = [hills.lap_pace(x) for x in reps]  # en cuesta, su equivalente en llano
    if vow == "techo":
        bad = [i for i, x in enumerate(reps, 1) if hills.near(x, min(y["pace"][0] for y in goals), 9999) < min(y["pace"][0] for y in goals) - MARGIN]
        return not bad, "Ninguna se te fue" if not bad else f"{len(bad)} de {len(reps)} se te fueron. La más rápida, a {mmss(min(1000 / reps[i - 1]["averageSpeed"] for i in bad))}"
    if vow == "iguales":
        d = round(max(pace) - min(pace))
        return d <= SPREAD, f"{d} s entre la más rápida y la más lenta"
    cap = re.search(r"pasar de (\d{3})", description or "")
    top = max((x.get("maxHR") or 0) for x in reps)
    if vow != "pulso" or not cap or not top:
        return None, "Ya no se puede juzgar: el entreno cambió"
    return top <= int(cap[1]), f"Tu máximo en las series fue {top:.0f}"


def attach(c, r, d):
    """Anade d['pact'] a una sesion del plan: votos posibles, voto sellado y veredicto."""
    row = c.execute("SELECT vow FROM pacts WHERE session_id=?", (r["id"],)).fetchone()
    if not row and (d["done"] or r["date"] < date.today().isoformat()):
        return d
    steps = json.loads(r["steps_json"]) if r["steps_json"] else workout.infer(r["kind"], r["title"])
    opts = vows(r["kind"], r["description"], r["km_target"], steps)
    if not opts and not row:
        return d
    p = {"options": [{"id": i, "text": t} for i, t in opts], "vow": row and row[0], "text": dict(opts).get(row[0], "Tu voto") if row else None}
    act = d.get("activity")
    if row and act:
        laps = reino.laps_of(c.execute("SELECT lap_splits_json FROM activities WHERE activity_id=?", (act["activity_id"],)).fetchone()[0])
        p["kept"], p["why"] = judge(row[0], r["kind"], r["description"], r["km_target"], steps, act, laps)
        p["judged"] = True
    d["pact"] = p
    return d


@reino.bp.post("/pact")
def seal():
    b = request.get_json(force=True, silent=True) or {}
    sid, vow = b.get("session"), b.get("vow")
    if not isinstance(sid, int) or isinstance(sid, bool):
        return jsonify(error="Entreno no válido"), 400
    with store.conn() as c:
        r = c.execute("SELECT * FROM plan_sessions WHERE id=? AND status NOT IN ('skipped','done')", (sid,)).fetchone()
        if not r:
            return jsonify(error="Ese entreno ya no está en el plan"), 404
        if r["date"] < date.today().isoformat() or c.execute("SELECT 1 FROM activities WHERE date=? AND activity_type='running'", (r["date"],)).fetchone():
            return jsonify(error="El pacto se sella antes de salir"), 409
        if vow is None:
            c.execute("DELETE FROM pacts WHERE session_id=?", (sid,))
            return jsonify(ok=True, vow=None)
        steps = json.loads(r["steps_json"]) if r["steps_json"] else workout.infer(r["kind"], r["title"])
        if vow not in dict(vows(r["kind"], r["description"], r["km_target"], steps)):
            return jsonify(error="Ese voto no vale para este entreno"), 400
        c.execute("INSERT INTO pacts(session_id,vow) VALUES(?,?) ON CONFLICT(session_id) DO UPDATE SET vow=excluded.vow, sealed_at=datetime('now')", (sid, vow))
    return jsonify(ok=True, vow=vow)
