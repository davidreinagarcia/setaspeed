"""Las cuestas de una carrera: donde estan, cuanto cuestan y que pulso llevaba en llano. Todo por codigo: el coach solo recibe una linea, y solo si hubo cuestas.
Sin Flask: lo importa activity_monitor.py desde otro venv. Solo lectura en Garmin.
"""
import json
import statistics as st

SPAN = 50          # m por cada lado para medir la pendiente: el altimetro baila
UP = 0.02         # pendiente desde la que es cuesta
TOP = 0.15         # mas empinado que esto es un fallo del altimetro
MIN_GAIN = 7       # m de subida para contarla
LAG = 40           # s que tarda el pulso en bajar tras una cuesta
GIVE = 6           # ppm que una cuesta puede disculpar, como mucho


def tables(c):
    c.execute("CREATE TABLE IF NOT EXISTS run_hills(activity_id TEXT PRIMARY KEY,data TEXT)")


def cost(i):
    """Minetti 2002: coste de correr en pendiente frente al llano, entre -10 y +15 %."""
    i = max(-0.1, min(0.15, i))
    return (155.4 * i ** 5 - 30.4 * i ** 4 - 43.3 * i ** 3 + 46.3 * i ** 2 + 19.5 * i + 3.6) / 3.6


def points(d):
    """[(m, s, altura, pulso)] del detalle de Garmin."""
    ix = {m["key"]: m["metricsIndex"] for m in d.get("metricDescriptors") or []}
    if not {"sumDistance", "sumDuration", "directElevation", "directHeartRate"} <= set(ix):
        return []
    out = []
    for r in d.get("activityDetailMetrics") or []:
        p = [r["metrics"][ix[k]] for k in ("sumDistance", "sumDuration", "directElevation", "directHeartRate")]
        if None not in p and (not out or p[0] > out[-1][0]):
            out.append(tuple(p))
    return out


def grades(P):
    out, a, b = [], 0, 0
    for m, *_ in P:
        while P[a][0] < m - SPAN:
            a += 1
        while b < len(P) - 1 and P[b][0] < m + SPAN:
            b += 1
        dx = P[b][0] - P[a][0]
        out.append((P[b][2] - P[a][2]) / dx if dx >= SPAN else 0)
    return out


def read(P):
    """{climbs, flat, hr}. flat: pulso medio fuera de las cuestas y de los segundos en que aun las esta pagando."""
    if len(P) < 60 or P[-1][0] < 2000:
        return {}
    G, climbs, i = grades(P), [], 0
    while i < len(P):
        if G[i] < UP:
            i += 1
            continue
        j = i
        while j + 1 < len(P) and (G[j + 1] >= UP or any(g >= UP for g, p in zip(G[j + 1:j + 12], P[j + 1:j + 12]) if p[0] - P[j][0] <= 40)):
            j += 1
        a, b = P[i], P[j]
        dx, dy, dt = b[0] - a[0], b[2] - a[2], b[1] - a[1]
        if dy >= MIN_GAIN and dx >= 80 and dt > 0 and dy / dx <= TOP:
            pace, tail = dt / dx * 1000, [p[3] for p in P[j:] if p[1] <= b[1] + 15]
            climbs.append({"km": round(a[0] / 1000, 1), "m": round(dx), "up": round(dy), "grade": round(dy / dx * 100, 1), "pace": round(pace), "flat": round(pace / cost(dy / dx)),
                           "hr": [round(a[3]), round(max([b[3]] + tail))], "t": [a[1], b[1]]})
        i = j + 1
    busy = [(c["t"][0], c["t"][1] + LAG) for c in climbs]
    al, fl, w, wf = 0, 0, 0, 0
    for p, q in zip(P, P[1:]):
        dt = min(q[1] - p[1], 30)
        if p[1] < 240:
            continue  # el arranque baja la media
        al, w = al + q[3] * dt, w + dt
        if not any(x <= q[1] <= y for x, y in busy):
            fl, wf = fl + q[3] * dt, wf + dt
    for c in climbs:
        del c["t"]
    return {"climbs": climbs, "hr": round(al / w) if w else None, "flat": round(fl / wf) if wf >= 300 else None}


def sync(c, client, days=10, limit=40):
    from datetime import date, timedelta
    tables(c)
    for (aid,) in c.execute("SELECT activity_id FROM activities WHERE activity_type LIKE '%running%' AND date>=? AND activity_id NOT IN (SELECT activity_id FROM run_hills) ORDER BY date DESC LIMIT ?",
                            ((date.today() - timedelta(days=days)).isoformat(), limit)).fetchall():
        c.execute("INSERT OR REPLACE INTO run_hills VALUES(?,?)", (str(aid), json.dumps(read(points(client.get_activity_details(str(aid), maxchart=2000, maxpoly=0) or {})))))
        c.commit()


def get(c, aid):
    try:
        r = c.execute("SELECT data FROM run_hills WHERE activity_id=?", (str(aid),)).fetchone()
    except Exception:  # noqa: BLE001  base sin la tabla todavia
        return {}
    return json.loads(r[0]) if r else {}


def fair(hr, h):
    """Pulso con el que juzgar un suave: el del llano, disculpando GIVE ppm como mucho. Un suave pasado de rosca sigue saliendo pasado."""
    if not hr or not h.get("climbs") or h.get("flat") is None or not h.get("hr"):
        return hr
    return round(hr - max(0, min(GIVE, h["hr"] - h["flat"])))


def lap_pace(x):
    """Ritmo de una vuelta en s/km. Con 8 m o mas de desnivel neto por km, su equivalente en llano segun Garmin."""
    v, g, d = x.get("averageSpeed") or 0, x.get("avgGradeAdjustedSpeed") or 0, x.get("distance") or 0
    net = ((x.get("elevationGain") or 0) - (x.get("elevationLoss") or 0)) / d * 1000 if d else 0
    return 1000 / (g if g and v and abs(net) >= 8 and abs(g / v - 1) <= 0.25 else v) if v else None


def near(x, lo, hi):
    """Ritmo con el que juzgar una serie: el real o su equivalente en llano, el que mas se acerque a lo pedido. La cuesta disculpa, nunca acusa."""
    return min((1000 / x["averageSpeed"], lap_pace(x)), key=lambda p: max(lo - p, p - hi, 0))


def mm(s):
    return f"{int(s) // 60}:{int(s) % 60:02d}"


def lap_note(x):
    """' (+22 m, en llano 4:45)' si la pendiente cambia la lectura; si no, nada."""
    v, p = x.get("averageSpeed"), lap_pace(x)
    if not v or abs(p - 1000 / v) < 4:
        return ""
    return f" ({(x.get('elevationGain') or 0) - (x.get('elevationLoss') or 0):+.0f} m, en llano {mm(round(p))})"


def gain_note(laps, km):
    """', +95 m' en una carrera de cuestas; nada en una llana."""
    up = sum(x.get("elevationGain") or 0 for x in laps)
    return f", +{up:.0f} m" if km and up / km >= 6 else ""


def text(h):
    """Una linea para el coach con las tres cuestas que mas pesan. Vacia en llano."""
    C = h.get("climbs") or []
    if not C:
        return ""
    top = sorted(sorted(C, key=lambda x: -x["up"])[:3], key=lambda x: x["km"])
    s = f"{len(C)} cuesta{'s' if len(C) > 1 else ''}: " + ", ".join(f"km {x['km']} {x['m']} m al {x['grade']:.0f} % a {mm(x['pace'])} (esfuerzo de {mm(x['flat'])}) pulso {x['hr'][0]} a {x['hr'][1]}" for x in top)
    if h.get("flat") and h.get("hr"):
        s += f"; pulso fuera de cuestas {h['flat']}, total {h['hr']}"
    return s
