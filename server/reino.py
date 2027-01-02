"""API de Setaspeed (app movil): dificultad, estrellas, viaje, estadisticas y curvas. Solo lectura sobre training.db.

Los umbrales de pulso son los del coach (athlete.toml), no los del reloj.
"""
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from flask import Blueprint, Response, jsonify, request

import config
import garmin_ops as g
import hills
import zonas
import scenes
import store
import workout

WIDGET_JS = config.ROOT / "widget/feed.mjs"
NODE = shutil.which("node") or "node"
bp = Blueprint("reino", __name__, url_prefix="/api/entreno/reino")
STATE = str(config.DATA)
EXTRAS_F = f"{STATE}/reino_garmin.json"
STREAMS = f"{STATE}/reino_streams"
EXTRAS_TTL = 6 * 3600
EXTRAS_LOCK = threading.Lock()

EASY_S_KM = round(config.PACE_10K + 94)          # ritmo suave estimado para dibujar tramos sin objetivo
TEST_S_KM = round(config.PACE_10K - 15)          # 5K segun prediccion Garmin
LT_HR = config.LT_HR
EASY_HR_MAX = config.EASY_HI
_Z4 = round(config.LT_HR * 0.92)
ZONES = [("Suave", 0, config.EASY_LO), ("Z2", config.EASY_LO, config.EASY_HI + 1), ("Z3", config.EASY_HI + 1, _Z4), ("Z4", _Z4, LT_HR), ("Z5", LT_HR, 999)]
QUALITY = {"threshold", "vo2max", "race_pace", "test", "race"}
WEIGHT = {"vo2max": 4.5, "test": 7, "race": 7}
BOSS_FROM, FORT_FROM = 8, 6

HOME = {"alicante": (38.3452, -0.4810), "atlanta": (33.7490, -84.3880)}
CITIES = [("Elche", 38.2699, -0.7126), ("Benidorm", 38.5411, -0.1225), ("Murcia", 37.9922, -1.1307), ("Valencia", 39.4699, -0.3763),
          ("Madrid", 40.4168, -3.7038), ("Barcelona", 41.3874, 2.1686), ("Lisboa", 38.7223, -9.1393), ("París", 48.8566, 2.3522),
          ("Roma", 41.9028, 12.4964), ("Berlín", 52.52, 13.405), ("Atenas", 37.9838, 23.7275), ("Estambul", 41.0082, 28.9784),
          ("El Cairo", 30.0444, 31.2357), ("Moscú", 55.7558, 37.6173), ("Kasgar, en China", 39.4704, 75.9898), ("Pekín", 39.9042, 116.4074),
          ("Marietta", 33.9526, -84.5499), ("Athens, Georgia", 33.9519, -83.3576), ("Chattanooga", 35.0456, -85.3097),
          ("Nashville", 36.1627, -86.7816), ("Orlando", 28.5384, -81.3789), ("Nueva Orleans", 29.9511, -90.0715), ("Miami", 25.7617, -80.1918),
          ("Nueva York", 40.7128, -74.006), ("Denver", 39.7392, -104.9903), ("Los Ángeles", 34.0522, -118.2437), ("Tokio", 35.6762, 139.6503)]
EU = {"Elche", "Benidorm", "Murcia", "Valencia", "Madrid", "Barcelona", "Lisboa", "París", "Roma", "Berlín", "Atenas", "Estambul", "El Cairo", "Moscú"}
WORLDWIDE = {"Kasgar, en China", "Pekín", "Tokio"}


# ---------------- dificultad ----------------
def flat_steps(steps, kind):
    """Desenrolla repeticiones en tramos {sec, pace:[lo,hi] s/km o None, v, type, hard}."""
    out = []

    def go(lst):
        for s in lst:
            if s.get("type") == "repeat":
                for _ in range(s["n"]):
                    go(s["steps"])
                continue
            pace = [1000 / s["pace"][1], 1000 / s["pace"][0]] if s.get("pace") else None
            free = kind in ("test", "race") and s["type"] == "interval" and not pace
            v = sum(pace) / 2 if pace else TEST_S_KM if free else EASY_S_KM
            out.append({"sec": s.get("sec") or s["dist_m"] / 1000 * v, "pace": pace, "v": v, "type": s["type"], "hr": s.get("hr"),
                        "hard": s["type"] == "interval" and (bool(pace) or free or bool(s.get("hill")))})
    go(steps or [])
    return out


def difficulty(kind, minutes, steps):
    """Nivel 0-10: minutos ponderados por intensidad."""
    if kind == "rest":
        return 0
    minutes = minutes or 40
    if kind.startswith("gym"):
        score = minutes * 0.8
    else:
        hard = sum(s["sec"] for s in flat_steps(steps, kind) if s["hard"]) / 60
        score = max(minutes - hard, 0) + hard * WEIGHT.get(kind, 3)
    return min(10, max(1, round(score / 15.5)))


def tier(level, kind=""):
    """Las series, por cortas que sean, son fortaleza: un companero de rodaje el dia de umbral confunde."""
    return "boss" if level >= BOSS_FROM else "fort" if level >= FORT_FROM or kind in ("threshold", "vo2max", "race_pace") else ""


# ---------------- estrellas ----------------
def laps_of(raw):
    try:
        return json.loads(raw or "{}").get("lapDTOs") or []
    except (ValueError, AttributeError):
        return []


def stars(kind, description, km_target, steps, act, laps, z=None):
    """Tres criterios: completar, precision y control. None si no se puede juzgar. z: las zonas que regian ese dia (zonas.at)."""
    if not act:
        return None
    lt, top = (z["lt"], z["easy"]) if z else (LT_HR, EASY_HR_MAX)
    km = act["km"]
    out = [{"name": "Completado", "ok": not km_target or km >= km_target * 0.8,
            "why": f"{km:.1f} de {km_target:g} km".replace(".", ",") if km_target else f"{km:.1f} km".replace(".", ",")}]
    reps = [x for x in laps if x.get("intensityType") in ("ACTIVE", "INTERVAL") and (x.get("averageSpeed") or 0) > 0 and (x.get("duration") or 0) >= 60]
    goals = [s for s in flat_steps(steps, kind) if s["hard"] and s["pace"]]
    if kind in QUALITY and goals and len(reps) == len(goals):
        real = [hills.near(x, *s["pace"]) for s, x in zip(goals, reps)]  # con cuesta vale el equivalente en llano
        hit = [s["pace"][0] - 3 <= p <= s["pace"][1] + 3 for s, p in zip(goals, real)]
        fast = sum(p < s["pace"][0] - 3 for s, p in zip(goals, real))
        out.append({"name": "Precisión", "ok": sum(hit) >= 0.8 * len(hit),
                    "why": f"{sum(hit)} de {len(hit)} series en ritmo, con 3 s de margen" + (f", {fast} demasiado rápidas" if fast else "")})
        cap = re.search(r"pasar de (\d{3})", description or "")
        if cap:
            ok = sum((x.get("maxHR") or 0) <= int(cap[1]) for x in reps)
            out.append({"name": "Control", "ok": ok >= 0.8 * len(reps), "why": f"{ok} de {len(reps)} series sin pasar de {cap[1]} ppm"})
        elif kind == "vo2max":
            d = hills.lap_pace(reps[0]) - hills.lap_pace(reps[-1])
            out.append({"name": "Control", "ok": abs(d) <= 6, "why": f"{abs(d):.0f} s entre la primera y la última"})
        else:
            ok = sum((x.get("averageHR") or 0) <= lt for x in reps)
            out.append({"name": "Control", "ok": ok >= 0.8 * len(reps), "why": f"{ok} de {len(reps)} series por debajo del umbral ({lt})"})
    elif kind not in QUALITY:
        if km_target:
            out.append({"name": "Precisión", "ok": abs(km - km_target) <= 0.15 * km_target, "why": "distancia prevista, ni corta ni larga"})
        if act["hr"]:
            hr = hills.fair(act["hr"], act.get("hills") or {})
            out.append({"name": "Control", "ok": hr <= top, "why": f"pulso medio {act['hr']:.0f}" + (f", {hr:.0f} sin las cuestas" if hr < act["hr"] else "") + f", tope {top}"})
    return out


WIDGET, WIDGET_LOCK = {"key": None, "body": None, "watch": None}, threading.Lock()
WATCH_ART = {"m": None, "art": {}}


def last_done(c):
    """Ultima sesion del plan ya hecha (4 dias atras como mucho), con lo justo para el widget publico."""
    a, b = (date.today() - timedelta(days=4)).isoformat(), date.today().isoformat()
    for r in c.execute("SELECT * FROM plan_sessions WHERE date BETWEEN ? AND ? AND status!='skipped' AND kind!='rest' ORDER BY date DESC,id", (a, b)).fetchall():
        act = None if r["kind"].startswith("gym") else c.execute(
            "SELECT activity_id,duration_seconds,distance_meters,avg_heart_rate,lap_splits_json FROM activities WHERE date=? AND activity_type='running' ORDER BY distance_meters DESC LIMIT 1", (r["date"],)).fetchone()
        if not act and r["status"] != "done":
            continue
        steps = json.loads(r["steps_json"]) if r["steps_json"] else workout.infer(r["kind"], r["title"])
        lv = difficulty(r["kind"], r["min_target"], steps)
        out = {"date": r["date"], "title": r["title"], "kind": r["kind"], "level": lv or 0, "tier": tier(lv or 0, r["kind"]), "km": "", "time": "", "pace": "", "medals": []}
        if act and act["distance_meters"] and act["duration_seconds"]:
            km, sec = act["distance_meters"] / 1000, round(act["duration_seconds"])
            p = round(act["duration_seconds"] / km)
            out |= {"km": f"{km:.1f}".removesuffix(".0").replace(".", ","), "pace": f"{p // 60}:{p % 60:02d}",
                    "time": (f"{sec // 3600}:{sec // 60 % 60:02d}" if sec >= 3600 else str(sec // 60)) + f":{sec % 60:02d}",
                    "medals": [bool(x["ok"]) for x in stars(r["kind"], r["description"], r["km_target"], steps, {"km": km, "hr": act["avg_heart_rate"], "hills": hills.get(c, act["activity_id"])}, laps_of(act["lap_splits_json"]), zonas.at(c, r["date"]))]}
        return out
    return None


@bp.get("/widget")
def widget_feed():
    """PUBLICO sin login (/widget/plan.json). ATLETA autorizo titulo, nivel, personaje y si hay fiesta de cada dia y, del ultimo entreno hecho, km, tiempo, ritmo y medallas. Nada mas: ni pulso ni hora ni lugar."""
    a, b = (date.today() - timedelta(days=1)).isoformat(), (date.today() + timedelta(days=21)).isoformat()
    with store.conn() as c:
        rows = c.execute("SELECT * FROM plan_sessions WHERE date BETWEEN ? AND ? AND status!='skipped' ORDER BY date,kind='rest',id", (a, b)).fetchall()
        import party
        wild = {d: party.window(c, d) for d in party.nights(c, a)}
    with store.conn() as c:
        last = last_done(c)
    days = {}
    for r in rows:
        lv = difficulty(r["kind"], r["min_target"], json.loads(r["steps_json"]) if r["steps_json"] else workout.infer(r["kind"], r["title"]))
        days.setdefault(r["date"], {"date": r["date"], "title": r["title"], "kind": r["kind"], "level": lv or 0, "tier": tier(lv or 0, r["kind"])})
    for d in days.values():
        if d["date"] in wild:
            d["gig"] = wild[d["date"]]
            d["on"] = d["gig"][0] <= time.time() < d["gig"][1]
    # "today" va un dia atras: Atlanta puede seguir en ayer
    feed = json.dumps({"today": a, "days": list(days.values()), "last": last})
    key = feed + str(os.path.getmtime(WIDGET_JS.parent / "art.json"))
    with WIDGET_LOCK:
        if WIDGET["key"] != key:
            try:
                p = subprocess.run([NODE, str(WIDGET_JS)], input=feed, capture_output=True, text=True, timeout=10, check=True)
                body = json.loads(p.stdout)
                WIDGET.update(key=key, watch=body.pop("watch"), body=body)
            except (OSError, ValueError, subprocess.SubprocessError) as e:
                print("widget:", getattr(e, "stderr", None) or repr(e), flush=True)
                return jsonify(error="Sin datos ahora"), 503
        w, body = WIDGET["watch"], WIDGET["body"]
    v, img = request.args.get("v"), request.args.get("img")
    if img is not None:
        out = scenes.serve(img, body["days"] + [d["gig"] for d in body["days"] if d.get("gig")] + ([body["last"]] if body["last"] else []))
        return Response(out[0], mimetype=out[1]) if out else (jsonify(error="No existe"), 404)
    if v == "img":  # el widget que carga imagenes no necesita los dibujos en pixeles
        return jsonify({"days": body["days"], "last": body["last"]})
    if v != "watch":
        return jsonify(body)
    n = request.args.get("art")
    if n is None:
        return jsonify(w)
    # Un dibujo para el reloj: solo los de los dias que ya salen en el plan publico
    ok = {x for r in w["p"] for s in (r[1], r[4]) if s for x in (s, s + "_ko", s + "_won")}
    art = watch_art().get(n) if n in ok else None
    return jsonify(art) if art else (jsonify(error="No existe"), 404)


def watch_art():
    """Dibujos de widget/watch_art.py, leidos una sola vez por version del fichero."""
    f = WIDGET_JS.parent / "watch_art.json"
    try:
        m = os.path.getmtime(f)
        if WATCH_ART["m"] != m:
            WATCH_ART.update(m=m, art=json.loads(f.read_text()))
    except (OSError, ValueError) as e:
        print("watch_art:", repr(e), flush=True)
    return WATCH_ART["art"]


@bp.get("/comic")
def comic_get():
    """Lo que el comic no sabe por el plan: sueno medio de la semana y la frase de ATLETA."""
    try:
        w = date.fromisoformat(request.args.get("week", ""))
    except ValueError:
        return jsonify(error="Semana no válida"), 400
    with store.conn() as c:
        return jsonify(_comic(c, w))


def _comic(c, w):
    r = c.execute("SELECT AVG(sleep_score),COUNT(sleep_score) FROM daily_metrics WHERE date BETWEEN ? AND ?", (w.isoformat(), (w + timedelta(days=6)).isoformat())).fetchone()
    n = c.execute("SELECT note FROM comic_notes WHERE week=?", (w.isoformat(),)).fetchone()
    return {"week": w.isoformat(), "sleep": round(r[0]) if r[1] else None, "nights": r[1], "note": n[0] if n else ""}


@bp.post("/comic")
def comic_note():
    b = request.get_json(force=True, silent=True) or {}
    try:
        w = date.fromisoformat(b.get("week"))
    except (ValueError, TypeError):
        return jsonify(error="Semana no válida"), 400
    if w.weekday() or not isinstance(b.get("note"), str):
        return jsonify(error="Semana no válida"), 400
    with store.conn() as c:
        c.execute("INSERT INTO comic_notes(week,note) VALUES(?,?) ON CONFLICT(week) DO UPDATE SET note=excluded.note", (w.isoformat(), b["note"].strip()[:140]))
        return jsonify(_comic(c, w))


def logged_level(c, act):
    """Carrera fuera del plan: el nivel sale de lo que marco el pulso en cada vuelta."""
    row = c.execute("SELECT lap_splits_json FROM activities WHERE activity_id=?", (act["activity_id"],)).fetchone()
    hard = sum(x.get("duration") or 0 for x in laps_of(row[0]) if (x.get("averageHR") or 0) >= ZONES[3][1]) / 60
    lv = min(10, max(1, round((max(act["min"] - hard, 0) + hard * 3) / 15.5)))
    return {"level": lv, "tier": tier(lv)}


def decorate(c, r, d):
    """Anade a una sesion del plan nivel, tipo y estrellas. Lo llama server.row_out."""
    steps = json.loads(r["steps_json"]) if r["steps_json"] else workout.infer(r["kind"], r["title"])
    d["level"] = difficulty(r["kind"], r["min_target"], steps)
    d["tier"] = tier(d["level"] or 0, r["kind"])
    act = d.get("activity")
    if act:
        row = c.execute("SELECT lap_splits_json FROM activities WHERE activity_id=?", (act["activity_id"],)).fetchone()
        d["stars"] = stars(r["kind"], r["description"], r["km_target"], steps, {**act, "hills": hills.get(c, act["activity_id"])}, laps_of(row[0]), zonas.at(c, r["date"]))
    return d


# ---------------- mundos ----------------
def places(c, a, b):
    """Donde esta ATLETA cada dia: nombre de la actividad en el pasado, vuelos del plan en el futuro."""
    ev = []
    for r in c.execute("SELECT date,name FROM activities WHERE activity_type='running' AND date<=? ORDER BY date", (b,)):
        n = (r["name"] or "").lower()
        if n.startswith("atlanta"):
            ev.append((r["date"], "atlanta"))
        elif re.match(r"(el campello|alicante|alacant|mutxamel|san juan|sant joan)", n):
            ev.append((r["date"], "alicante"))
    for r in c.execute("SELECT date,title FROM plan_sessions WHERE date<=? AND title LIKE 'Vuelo a %'", (b,)):
        for city in HOME:
            if city in r["title"].lower():
                ev.append(((date.fromisoformat(r["date"]) + timedelta(days=1)).isoformat(), city))
    ev.sort()
    out, cur, i, d = {}, "atlanta", 0, date.fromisoformat(a)
    while d.isoformat() <= b:
        while i < len(ev) and ev[i][0] <= d.isoformat():
            cur, i = ev[i][1], i + 1
        out[d.isoformat()] = cur
        d += timedelta(days=1)
    return out


@bp.get("/places")
def places_get():
    today = date.today()
    with store.conn() as c:
        return jsonify(places(c, (today - timedelta(days=60)).isoformat(), (today + timedelta(days=110)).isoformat()))


# ---------------- viaje ----------------
def bearing(a, b):
    """Rumbo de salida en grados desde el norte: con la distancia situa cada ciudad en el mapa centrado en casa."""
    p = math.pi / 180
    la, lb, d = a[0] * p, b[0] * p, (b[1] - a[1]) * p
    return round(math.degrees(math.atan2(math.sin(d) * math.cos(lb), math.cos(la) * math.sin(lb) - math.sin(la) * math.cos(lb) * math.cos(d))) % 360, 1)



def haversine(a, b):
    p = math.pi / 180
    x = math.sin((b[0] - a[0]) * p / 2) ** 2 + math.cos(a[0] * p) * math.cos(b[0] * p) * math.sin((b[1] - a[1]) * p / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(x))


def journey(km):
    """Por cada casa, ultima ciudad alcanzada y la siguiente, en linea recta."""
    out = {}
    for home, pos in HOME.items():
        other = "atlanta" if home == "alicante" else "alicante"
        near = [(n, haversine(pos, (la, lo)), bearing(pos, (la, lo))) for n, la, lo in CITIES if n in WORLDWIDE or (n in EU) == (home == "alicante")]
        near.append((other.capitalize(), haversine(pos, HOME[other]), bearing(pos, HOME[other])))
        near.sort(key=lambda x: x[1])
        done = [x for x in near if x[1] <= km]
        nxt = next((x for x in near if x[1] > km), None)
        out[home] = {"reached": {"city": done[-1][0], "km": round(done[-1][1])} if done else None,
                     "next": {"city": nxt[0], "km": round(nxt[1]), "left": round(nxt[1] - km)} if nxt else None,
                     "stops": [{"city": n, "km": round(d), "done": d <= km, "dir": b} for n, d, b in near]}
    return out


# ---------------- estadisticas ----------------
@bp.get("/stats")
def stats():
    today = date.today()
    try:
        year = int(request.args.get("year", today.year))
    except ValueError:
        return jsonify(error="año no válido"), 400
    like = f"{year:04d}-%"
    with store.conn() as c:
        run = c.execute("SELECT COUNT(*) n,COALESCE(SUM(distance_meters),0)/1000 km,COALESCE(SUM(duration_seconds),0)/3600 h,COALESCE(SUM(calories),0) kcal,"
                        "COALESCE(MAX(distance_meters),0)/1000 longest FROM activities WHERE activity_type='running' AND date LIKE ?", (like,)).fetchone()
        years = [int(r[0]) for r in c.execute("SELECT DISTINCT substr(date,1,4) FROM activities WHERE date IS NOT NULL ORDER BY 1 DESC")]
        month = dict(c.execute("SELECT CAST(substr(date,6,2) AS INT),ROUND(SUM(distance_meters)/1000,1) FROM activities "
                               "WHERE activity_type='running' AND date LIKE ? GROUP BY 1", (like,)).fetchall())
        sports = [dict(r) for r in c.execute("SELECT activity_type type,COUNT(*) n,ROUND(SUM(distance_meters)/1000,1) km FROM activities "
                                             "WHERE date LIKE ? AND distance_meters>0 GROUP BY 1 ORDER BY 3 DESC", (like,))]
        ever = c.execute("SELECT COALESCE(SUM(distance_meters),0)/1000,MIN(date) FROM activities").fetchone()
        steps = c.execute("SELECT COALESCE(SUM(steps),0) FROM daily_metrics WHERE date LIKE ?", (like,)).fetchone()[0]
        monday = today - timedelta(days=today.weekday())
        weeks = []
        for i in range(11, -1, -1):
            a = monday - timedelta(days=7 * i)
            r = c.execute("SELECT ROUND(COALESCE(SUM(CASE WHEN activity_type='running' THEN distance_meters END),0)/1000,1),ROUND(COALESCE(SUM(training_load),0)) "
                          "FROM activities WHERE date BETWEEN ? AND ?", (a.isoformat(), (a + timedelta(days=6)).isoformat())).fetchone()
            weeks.append({"week": a.isoformat(), "km": r[0], "load": r[1]})
        daily = [dict(r) for r in c.execute(
            "SELECT date,hrv_last_night_avg hrv,sleep_score sleep,sleep_duration_s sleep_s,deep_sleep_s deep,rem_sleep_s rem,light_sleep_s light,"
            "awake_sleep_s awake,resting_hr rhr,readiness_score ready,body_battery_high bb,stress_avg stress,steps FROM daily_metrics "
            "WHERE date>=? ORDER BY date", ((today - timedelta(days=60)).isoformat(),))]
        import party
        off = party.mornings(c)
        vo2 = [dict(r) for r in c.execute("SELECT date,vo2max_running v FROM daily_metrics WHERE vo2max_running IS NOT NULL ORDER BY date")]
        import sensors
        sens = sensors.view(c)
        dyn = []
        for r in c.execute("SELECT date,json_extract(raw_json,'$.summaryDTO') s,json_extract(raw_json,'$.metadataDTO.sensors') sens FROM activities WHERE activity_type='running' AND distance_meters>3000 "
                           "ORDER BY date DESC LIMIT 20"):
            s = json.loads(r["s"] or "{}")
            dyn.append({"date": r["date"], "strap": '"HEART_RATE"' in (r["sens"] or ""), "cadence": s.get("averageRunCadence"), "gct": s.get("groundContactTime"), "vo": s.get("verticalOscillation"),
                        "stride": s.get("strideLength"), "power": s.get("averagePower")})
    return jsonify(year=year, years=years, run={k: round(run[k], 1) for k in run.keys()}, months=[month.get(i, 0) for i in range(1, 13)], sports=sports,
                   ever={"km": round(ever[0]), "since": (ever[1] or "")[:4]}, steps=steps, weeks=weeks, daily=daily, vo2=vo2, dynamics=dyn[::-1], sensors=sens,
                   journey=journey(run["km"]), journey_ever=journey(ever[0]), weather=weather(daily, off), coach=frame(), zones=zone_card())


def weather(daily, off=()):
    """Clima del cuerpo: compara la ultima noche con tus 28 dias anteriores. Contexto, no una orden."""
    rows = [d for d in daily if d["hrv"]]
    party = bool(rows) and rows[-1]["date"] in off
    rows = [d for d in rows[:-1] if d["date"] not in off] + rows[-1:]
    if len(rows) < 8:
        return None
    last, base = rows[-1], [d["hrv"] for d in rows[-29:-1]]
    if (date.today() - date.fromisoformat(last["date"])).days > 2:
        return None
    mean, sd = statistics.mean(base), statistics.pstdev(base) or 1
    rhr = [d["rhr"] for d in rows[-29:-1] if d["rhr"]]
    bad = (last["hrv"] < mean - sd) + (last["hrv"] < mean - 2 * sd) + ((last["sleep"] or 100) < 60) + bool(rhr and last["rhr"] and last["rhr"] >= statistics.mean(rhr) + 5)
    return {"party": party, "kind": "cloud" if party else "sun" if bad == 0 else "cloud" if bad == 1 else "storm", "date": last["date"], "hrv": last["hrv"], "hrv_base": round(mean),
            "sleep": last["sleep"], "rhr": last["rhr"], "rhr_base": round(statistics.mean(rhr)) if rhr else None}


# ---------------- extras de Garmin (cache 6 h) ----------------
PR_TYPES = {1: "1 km", 2: "1 milla", 3: "5 km", 4: "10 km", 5: "Media maratón", 6: "Maratón", 7: "Más larga"}


def _extras():
    c, today = g.client(), date.today()
    out, errors = {"generated_at": datetime.now().isoformat(timespec="seconds")}, {}

    def grab(key, fn):
        try:
            out[key] = fn()
        except Exception as e:  # noqa: BLE001
            errors[key] = str(e)[:120]

    grab("records", lambda: [{"name": PR_TYPES[r["typeId"]], "type": r["typeId"], "value": r["value"], "date": (r.get("actStartDateTimeInGMTFormatted") or "")[:10]}
                             for r in c.get_personal_record() if r.get("typeId") in PR_TYPES])
    grab("predictions", lambda: [{"date": p["calendarDate"], "k5": p["time5K"], "k10": p["time10K"], "half": p["timeHalfMarathon"]}
                                 for p in c.get_race_predictions((today - timedelta(days=120)).isoformat(), today.isoformat(), "daily") if p.get("time10K")])
    grab("hill", lambda: {k: c.get_hill_score(today.isoformat()).get(k) for k in ("overallScore", "strengthScore", "enduranceScore")})
    grab("tolerance", lambda: [{"week": t["startOfWeek"], "load": t["totalImpactLoad"], "limit": t["tolerance"]}
                               for t in c.get_running_tolerance((today - timedelta(days=56)).isoformat(), today.isoformat())])

    if errors:
        print("reino extras:", errors, flush=True)
        g.reset_client()
        out["missing"] = sorted(errors)
    return out


@bp.get("/garmin")
def garmin_extras():
    with EXTRAS_LOCK:
        old = json.load(open(EXTRAS_F)) if os.path.exists(EXTRAS_F) else None
        ttl = 600 if old and old.get("missing") else EXTRAS_TTL
        if old and time.time() - os.path.getmtime(EXTRAS_F) < ttl:
            return jsonify(old)
        try:
            new = _extras()
        except Exception as e:  # noqa: BLE001
            print("reino extras:", e, flush=True)
            g.reset_client()
            return (jsonify(old | {"stale": True}) if old else (jsonify(error="Garmin no responde ahora mismo"), 502))
        new = {**(old or {}), "missing": [], **new}  # lo que falle hoy conserva el ultimo valor bueno
        _write(EXTRAS_F, new)
        return jsonify(new)


def _write(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f)
    os.replace(tmp, path)


# ---------------- curvas de una actividad ----------------
@bp.get("/stream/<int:aid>")
def stream(aid):
    with store.conn() as c:
        if not c.execute("SELECT 1 FROM activities WHERE activity_id=?", (str(aid),)).fetchone():
            return jsonify(error="no existe"), 404
    os.makedirs(STREAMS, exist_ok=True)
    f = f"{STREAMS}/{aid}.json"
    if os.path.exists(f):
        old = json.load(open(f))
        if "alt" in (old.get("points") or [{}])[0]:  # las guardadas antes no traian la altura
            return jsonify(old)
    try:
        d = g.client().get_activity_details(str(aid), maxchart=2000, maxpoly=0)
    except Exception as e:  # noqa: BLE001
        print("reino stream:", aid, e, flush=True)
        g.reset_client()
        return jsonify(error="Garmin no responde ahora mismo"), 502
    ix = {m["key"]: m["metricsIndex"] for m in d.get("metricDescriptors") or []}
    rows = [m["metrics"] for m in d.get("activityDetailMetrics") or []]
    if not rows or "sumDuration" not in ix:
        return jsonify(error="esta actividad no tiene curvas"), 404

    def col(r, k):
        return r[ix[k]] if k in ix else None
    zones, prev = [0] * len(ZONES), 0
    for r in rows:
        t, hr = col(r, "sumDuration") or prev, col(r, "directHeartRate")
        if hr:
            zones[next(i for i, z in enumerate(ZONES) if hr < z[2])] += max(0, min(t - prev, 30))
        prev = t
    n, pts = max(1, len(rows) // 180), []
    for i in range(0, len(rows), n):
        chunk = rows[i:i + n]

        def avg(k):
            v = [x for x in (col(r, k) for r in chunk) if x is not None]
            return sum(v) / len(v) if v else None
        sp = avg("directSpeed")
        pts.append({"t": round(col(chunk[0], "sumDuration") or 0), "hr": round(avg("directHeartRate") or 0) or None,
                    "pace": round(1000 / sp) if sp and sp > 1.6 else None, "power": round(avg("directPower") or 0) or None, "alt": round(avg("directElevation"), 1) if avg("directElevation") is not None else None,
                    "stamina": round(avg("directAvailableStamina")) if avg("directAvailableStamina") is not None else None})
    out = {"points": pts, "zones": [{"name": z[0], "from": z[1], "to": z[2], "sec": round(s)} for z, s in zip(ZONES, zones)]}
    _write(f, out)
    return jsonify(out)


def frame():
    """Fase y veredicto de la semana para Datos > Forma. Si falla, la pestaña sale igual."""
    import coach
    import estado
    try:
        with store.conn() as c:
            return estado.view(c, coach.metrics())
    except Exception as e:  # noqa: BLE001
        print("frame", repr(e), flush=True)
        return None


def zone_card():
    """Zonas de hoy, de donde salen y que les falta, para Datos > Correr."""
    try:
        with store.conn() as c:
            return zonas.view(c)
    except Exception as e:  # noqa: BLE001
        print("zonas", repr(e), flush=True)
        return None
