"""Lo que Garmin sabe y nadie miraba: tiempo de cada carrera, stamina, tecnica, sensaciones, reparto de carga, impacto y recuperacion.
Sin Flask: lo importa activity_monitor.py desde otro venv. Solo lectura en Garmin.
El pulso y la tecnica cambian de aparato (banda de pecho o muñeca): nunca se comparan entre si.
Relleno: ../.venv/bin/python sensors.py 2026-07-01
"""
import json
import sqlite3
import statistics as st
import sys
import time
from datetime import date, datetime, timedelta, timezone

import hills

FRESH = 3 * 3600
MAX_GAP_MIN = 120  # una observacion mas lejana no cuenta como el tiempo de esa carrera
FEEL = {0: "muy mal", 25: "mal", 50: "normal", 75: "bien", 100: "muy bien"}


def tables(c):
    c.execute("CREATE TABLE IF NOT EXISTS run_weather(activity_id TEXT PRIMARY KEY,temp REAL,feels REAL,dew REAL,hum REAL,wind REAL,gap_min REAL)")
    c.execute("CREATE TABLE IF NOT EXISTS garmin_day(date TEXT PRIMARY KEY,at REAL,data TEXT)")


def _c(f):
    return None if f is None else round((f - 32) / 1.8, 1)


def _utc(s):
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def save_weather(c, aid, w, start_gmt):
    """start_gmt: hora GMT de salida. Garmin da grados Fahrenheit y millas por hora."""
    gap = None
    if w.get("issueDate") and start_gmt:
        gap = abs((_utc(w["issueDate"]) - _utc(start_gmt)).total_seconds()) / 60
    wind = w.get("windSpeed")
    c.execute("INSERT OR REPLACE INTO run_weather VALUES(?,?,?,?,?,?,?)",
              (str(aid), _c(w.get("temp")), _c(w.get("apparentTemp")), _c(w.get("dewPoint")), w.get("relativeHumidity"), None if wind is None else round(wind * 1.609), gap))


def summary(row):
    j = json.loads(row["raw_json"] or "{}")
    return j.get("summaryDTO") or {}, (j.get("metadataDTO") or {}).get("sensors") or []


def sync_runs(c, client, days=10):
    tables(c)
    for aid, raw in c.execute("SELECT activity_id,raw_json FROM activities WHERE activity_type LIKE '%running%' AND date>=? AND activity_id NOT IN (SELECT activity_id FROM run_weather)",
                              ((date.today() - timedelta(days=days)).isoformat(),)).fetchall():
        w = client.get_activity_weather(aid) or {}
        save_weather(c, aid, w, (json.loads(raw or "{}").get("summaryDTO") or {}).get("startTimeGMT"))
        c.commit()


def _first(d):
    return next(iter((d or {}).values()), {}) or {}


def day_data(status, ready, tol):
    """Lo que interesa de tres respuestas de Garmin. Lo que falte se queda fuera."""
    out = {}
    b = _first(((status or {}).get("mostRecentTrainingLoadBalance") or {}).get("metricsTrainingLoadBalanceDTOMap"))
    if b.get("monthlyLoadAerobicLow") is not None:
        out["focus"] = {k: [round(b[f"monthlyLoad{n}"]), b[f"monthlyLoad{n}TargetMin"], b[f"monthlyLoad{n}TargetMax"]]
                        for k, n in (("low", "AerobicLow"), ("high", "AerobicHigh"), ("ana", "Anaerobic"))}
    a = _first(((status or {}).get("mostRecentTrainingStatus") or {}).get("latestTrainingStatusData")).get("acuteTrainingLoadDTO") or {}
    if a.get("dailyAcuteChronicWorkloadRatio") is not None:
        out["acwr"] = a["dailyAcuteChronicWorkloadRatio"]
    heat = (((status or {}).get("mostRecentVO2Max") or {}).get("heatAltitudeAcclimation") or {}).get("heatAcclimationPercentage")
    if heat is not None:
        out["heat"] = heat
    r = max((x for x in ready or [] if x.get("recoveryTime") is not None and x.get("timestamp")), key=lambda x: x["timestamp"], default=None)
    if r:
        out["free_at"] = (_utc(r["timestamp"]) + timedelta(minutes=r["recoveryTime"])).isoformat(timespec="minutes")
    w = max(tol or [], key=lambda x: x["startOfWeek"], default=None)
    if w and w.get("tolerance"):
        out["impact"] = [w["totalImpactLoad"], w["tolerance"], w["startOfWeek"]]
    return out


def sync_day(c, client, force=False):
    tables(c)
    t = date.today()
    old = c.execute("SELECT at FROM garmin_day WHERE date=?", (t.isoformat(),)).fetchone()
    if old and not force and time.time() - old[0] < FRESH:
        return
    got = []
    for fn in (lambda: client.get_training_status(t.isoformat()), lambda: client.get_training_readiness(t.isoformat()),
               lambda: client.get_running_tolerance((t - timedelta(days=14)).isoformat(), t.isoformat())):
        try:
            got.append(fn())
        except Exception as e:  # noqa: BLE001
            print("sensors:", repr(e)[:160], flush=True)
            got.append(None)
    data = day_data(*got)
    if data:
        c.execute("INSERT OR REPLACE INTO garmin_day VALUES(?,?,?)", (t.isoformat(), time.time(), json.dumps(data)))
        c.commit()


def today(c):
    """Lo ultimo de Garmin, con dos dias de vida como mucho."""
    tables(c)
    r = c.execute("SELECT data FROM garmin_day WHERE date>=? ORDER BY date DESC LIMIT 1", ((date.today() - timedelta(days=1)).isoformat(),)).fetchone()
    return json.loads(r[0]) if r else {}


def rest_hours(d):
    if not d.get("free_at"):
        return None
    return max(0, round((_utc(d["free_at"]) - datetime.now(timezone.utc)).total_seconds() / 3600))


# ---------------- una carrera ----------------
def drift(laps):
    """Cuanto cambia el contacto con el suelo del primer tercio al ultimo, en %, solo entre vueltas a ritmo parecido. None si no se puede medir."""
    L = [x for x in laps if (x.get("distance") or 0) >= 700 and x.get("groundContactTime") and x.get("averageSpeed")]
    if len(L) < 6:
        return None
    mid = st.median(x["averageSpeed"] for x in L)
    L = [x for x in L if abs(x["averageSpeed"] / mid - 1) <= 0.05]
    if len(L) < 6:
        return None
    n = len(L) // 3
    a, b = (st.mean(x["groundContactTime"] for x in p) for p in (L[:n], L[-n:]))
    return round((b / a - 1) * 100, 1)


def decouple(laps):
    """Cuanto se separan pulso y ritmo entre la primera mitad y la segunda, en %. Solo rodajes continuos de 7 vueltas o mas; la primera no cuenta."""
    L = [x for x in laps if (x.get("distance") or 0) >= 700 and x.get("averageHR") and x.get("averageSpeed")]
    if len(L) < 7:
        return None
    mid = st.median(x["averageSpeed"] for x in L)
    L = L[1:]
    if sum(abs(x["averageSpeed"] / mid - 1) > 0.06 for x in L) > 1:
        return None
    h = len(L) // 2
    a, b = (st.mean(1000 / hills.lap_pace(x) for x in p) / st.mean(x["averageHR"] for x in p) for p in (L[:h], L[-h:]))
    return round((a / b - 1) * 100, 1)


def structured(row):
    """Sesion de series: dos o mas vueltas de recuperacion, o trozos con ritmos muy distintos."""
    try:
        L = json.loads(row["lap_splits_json"] or "{}").get("lapDTOs") or []
    except (ValueError, AttributeError, KeyError, IndexError):
        return False
    return sum(x.get("intensityType") in ("RECOVERY", "REST") for x in L) >= 2


def at_five(row):
    """Pulso llevado a 5:00/km. Solo carreras continuas entre 4:40 y 5:45, donde la regla de tres aguanta."""
    if not row["avg_heart_rate"] or not row["distance_meters"] or "VO2" in (row["training_effect_label"] or ""):
        return None
    if structured(row):
        return None
    p = row["duration_seconds"] / row["distance_meters"] * 1000
    s = summary(row)[0]
    if s.get("avgGradeAdjustedSpeed") and s.get("averageSpeed"):  # en terreno de cuestas, el ritmo equivalente en llano
        p *= max(0.95, min(1.05, s["averageSpeed"] / s["avgGradeAdjustedSpeed"]))
    return row["avg_heart_rate"] * p / 300 if 280 <= p <= 345 else None


def one(c, row, lt=None):
    """Lo que no se ve en la tabla de vueltas de una carrera."""
    tables(c)
    s, sens = summary(row)
    out = {"strap": any(x.get("antplusDeviceType") == "HEART_RATE" for x in sens)}
    w = c.execute("SELECT temp,feels,dew,hum,wind,gap_min FROM run_weather WHERE activity_id=?", (str(row["activity_id"]),)).fetchone()
    if w and w[0] is not None and w[5] is not None and w[5] <= MAX_GAP_MIN:
        out["weather"] = {"temp": round(w[0]), "feels": round(w[1] if w[1] is not None else w[0]), "dew": w[2], "hum": w[3], "wind": round(w[4] or 0)}
    if s.get("beginPotentialStamina") is not None and s.get("minAvailableStamina") is not None:
        out["stamina"] = [round(s["beginPotentialStamina"]), round(s["minAvailableStamina"])]
    if s.get("directWorkoutRpe"):
        out["rpe"] = round(s["directWorkoutRpe"] / 10)
    if s.get("directWorkoutFeel") is not None:
        out["feel"] = FEEL.get(s["directWorkoutFeel"])
    try:
        d = drift(json.loads(row["lap_splits_json"] or "{}").get("lapDTOs") or [])
    except ValueError:
        d = None
    if d is not None:
        out["drift"] = d
    try:
        dec = decouple(json.loads(row["lap_splits_json"] or "{}").get("lapDTOs") or [])
    except ValueError:
        dec = None
    if dec is not None:
        out["decouple"] = dec
    if s.get("avgGradeAdjustedSpeed") and s.get("averageSpeed"):
        out["gap"] = round(1000 / s["avgGradeAdjustedSpeed"])
    if s.get("impactLoad"):
        out["impact"] = round(s["impactLoad"])
    if out.get("rpe") and lt and row["avg_heart_rate"]:
        out["effort_gap"] = out["rpe"] <= 4 and row["avg_heart_rate"] >= 0.89 * lt  # dice facil, el pulso dice tempo
    return out


def text(o):
    """Una linea para el analisis del coach."""
    p = []
    w = o.get("weather")
    if w:
        p.append(f"{w['temp']} grados (sensacion {w['feels']}), viento {w['wind'] or 0:.0f} km/h" + (", bochorno" if (w["dew"] or 0) >= 18 else ""))
    if "stamina" in o:
        p.append(f"stamina: salio con {o['stamina'][0]} y bajo hasta {o['stamina'][1]}")
    if "rpe" in o:
        p.append(f"esfuerzo que apunto {o['rpe']}/10" + (f", sensacion {o['feel']}" if o.get("feel") else "") + (" (PERO el pulso era de ritmo tempo)" if o.get("effort_gap") else ""))
    if "drift" in o:
        p.append(f"contacto con el suelo del primer al ultimo tercio {o['drift']:+.1f} %" + (": la zancada se le cae al cansarse" if o["drift"] >= 4 else ""))
    if "decouple" in o:
        p.append(f"desacople pulso/ritmo {o['decouple']:+.1f} %" + (": aguante flojo o salida rapida" if o["decouple"] >= 5 else ": estable" if abs(o["decouple"]) < 5 else ""))
    p.append("pulso de " + ("banda de pecho" if o["strap"] else "muñeca, menos fiable en series"))
    return "; ".join(p)


# ---------------- el conjunto ----------------
def rows(c, days):
    return c.execute("SELECT activity_id,date,distance_meters,duration_seconds,avg_heart_rate,training_effect_label,raw_json,lap_splits_json FROM activities "
                     "WHERE activity_type LIKE '%running%' AND distance_meters>=3000 AND date>=? ORDER BY date", ((date.today() - timedelta(days=days)).isoformat(),)).fetchall()


def threshold(c):
    try:
        r = c.execute("SELECT hr FROM lt_history ORDER BY date DESC LIMIT 1").fetchone()
    except sqlite3.OperationalError:
        r = None
    return r[0] if r else None


def eff_runs(c, days=400):
    """[(fecha, pulso a 5:00/km)] de las carreras con banda de pecho que se pueden comparar."""
    out = []
    for r in rows(c, days):
        v = at_five(r)
        if v is not None and any(x.get("antplusDeviceType") == "HEART_RATE" for x in summary(r)[1]):
            out.append((r["date"], v))
    return out


def climbs(c):
    """Carreras con cuestas de los ultimos 120 dias: cuantas, metros subidos, ritmo equivalente en llano y cuanto subieron el pulso medio."""
    hills.tables(c)
    out = []
    for r in rows(c, 120):
        h = hills.get(c, r["activity_id"]) or {}
        C = [x for x in h.get("climbs") or [] if x["flat"] >= 200]  # mas rapido que 3:20 en llano es un fallo del altimetro
        up = sum(x["up"] for x in C)
        if up < 15:
            continue
        m = sum(x["m"] for x in C)
        out.append({"date": r["date"], "n": len(C), "up": round(up), "grade": round(sum(x["grade"] * x["m"] for x in C) / m, 1),
                    "flat": round(sum(x["flat"] * x["m"] for x in C) / m), "extra": max(0, round(h["hr"] - h["flat"])) if h.get("hr") and h.get("flat") else None})
    return out


def efficiency(c):
    """(pulso a 5:00/km de las ultimas 4 semanas, n, su mejor mes del ultimo año, ese pulso, km por semana de ese mes), todo con banda. None si faltan datos."""
    t, months, now = date.today(), {}, []
    for d, v in eff_runs(c):
        months.setdefault(d[:7], []).append(v)
        if d >= (t - timedelta(days=28)).isoformat():
            now.append(v)
    best = min(((st.median(v), k) for k, v in months.items() if len(v) >= 5), default=None)
    if len(now) < 3 or not best:
        return None
    a = date.fromisoformat(best[1] + "-01")
    b = (a + timedelta(days=32)).replace(day=1)
    km = c.execute("SELECT SUM(distance_meters)/1000 FROM activities WHERE activity_type LIKE '%running%' AND date>=? AND date<?", (a.isoformat(), b.isoformat())).fetchone()[0] or 0
    return round(st.median(now)), len(now), best[1], round(best[0]), round(km / ((b - a).days / 7))


def easy_share(c, top=None):
    """% de los km de 4 semanas hechos a pulso medio suave."""
    import zonas
    top = top or zonas.at(c)["easy"]
    R = [r for r in rows(c, 28) if r["avg_heart_rate"]]
    z = sum(r["distance_meters"] for r in R)
    return round(sum(r["distance_meters"] for r in R if r["avg_heart_rate"] <= top) / z * 100) if len(R) >= 4 else None


def forecast(c, limit):
    """Impacto previsto de las 4 semanas siguientes con el impacto por km de sus propias carreras. [(lunes, impacto, % del tope)]"""
    per = [(summary(r)[0].get("impactLoad") or 0) / (r["distance_meters"] / 1000) for r in rows(c, 60)]
    per = [x for x in per if x]
    if not limit or len(per) < 5:
        return []
    k, t, out = st.median(per), date.today(), []
    m0 = t - timedelta(days=t.weekday())
    for i in range(1, 5):
        a = m0 + timedelta(days=7 * i)
        km = c.execute("SELECT COALESCE(SUM(km_target),0) FROM plan_sessions WHERE date BETWEEN ? AND ? AND status!='skipped'", (a.isoformat(), (a + timedelta(days=6)).isoformat())).fetchone()[0]
        out.append((a.isoformat(), round(km * k), round(km * k / limit * 100)))
    return out


def honest(c):
    """(carreras con pulso de tempo que apunto como faciles, carreras con pulso de tempo), ultimos 60 dias."""
    lt, n, k = threshold(c), 0, 0
    for r in rows(c, 60) if lt else []:
        if (r["avg_heart_rate"] or 0) >= 0.89 * lt:
            rpe = summary(r)[0].get("directWorkoutRpe")
            if rpe:
                n += 1
                k += rpe <= 40
    return k, n


def lines(c):
    """Para el coach: cuatro lineas."""
    d, out = today(c), []
    h = rest_hours(d)
    if h:
        out.append(f"Garmin calcula {h} h mas para recuperarse del todo (orientativo, no prohibe rodar suave)")
    if d.get("impact"):
        a, lim, _ = d["impact"]
        fc = forecast(c, lim)
        out.append(f"Impacto en piernas esta semana {a / lim:.0%} de su tope" + ("; previsto con el plan: " + ", ".join(f"sem {date.fromisoformat(k):%d/%m} {p} %" for k, _, p in fc) if fc else ""))
    e = efficiency(c)
    if e:
        out.append(f"EFICIENCIA, pulso a 5:00/km con banda: {e[0]} en 4 semanas ({e[1]} carreras); su mejor mes, {e[2]}, {e[3]} con {e[4]} km/semana")
    dec = [d for d in (one(c, r).get("decouple") for r in rows(c, 45)) if d is not None][-5:]
    if len(dec) >= 3:
        out.append(f"AGUANTE, desacople pulso/ritmo en los ultimos {len(dec)} rodajes largos: mediana {st.median(dec):+.1f} % (menos de 5 es bueno)")
    k, n = honest(c)
    if n >= 4 and k / n >= 0.6:
        out.append(f"Su RPE engaña: {k} de {n} carreras con pulso de tempo las apunto como 4/10 o menos. Fiate del pulso")
    last = rows(c, 30)
    if last and len({one(c, r)["strap"] for r in last}) > 1:
        out.append("Ojo: el ultimo mes mezcla pulso y tecnica de muñeca y de banda de pecho; no compares carreras sueltas por unos pocos ppm (EFICIENCIA ya es solo con banda)")
    return out


def view(c):
    """Para la app."""
    d, lt = today(c), threshold(c)
    k, n = honest(c)
    runs, dec = [], []
    for r in rows(c, 120):
        o = one(c, r, lt)
        runs.append({"date": r["date"], "strap": o["strap"], "drift": o.get("drift")})
        if o.get("decouple") is not None:
            dec.append([r["date"], o["decouple"]])
    months, e = {}, efficiency(c)
    for day, v in eff_runs(c):
        months.setdefault(day[:7], []).append(v)
    return {"rest_h": rest_hours(d), "focus": d.get("focus"), "impact": d.get("impact"), "forecast": forecast(c, (d.get("impact") or [0, 0])[1]),
            "honest": [k, n], "runs": runs[-20:], "decouple": dec[-10:], "easy": easy_share(c), "climbs": climbs(c),
            "eff": {"months": [[m, round(st.median(v)), len(v)] for m, v in sorted(months.items()) if len(v) >= 2], "now": e and e[0], "n": e and e[1], "best": e and [e[2], e[3], e[4]]}}


def sync(c, client, days=10):
    sync_runs(c, client, days)
    hills.sync(c, client, days)
    sync_day(c, client)


if __name__ == "__main__":
    import garmin_ops
    import store
    with sqlite3.connect(store.DB, timeout=30) as db:
        sync_runs(db, garmin_ops.client(), (date.today() - date.fromisoformat(sys.argv[1])).days)
        sync_day(db, garmin_ops.client(), True)
        print(db.execute("SELECT count(*),sum(gap_min<=?) FROM run_weather", (MAX_GAP_MIN,)).fetchone(), today(db))
