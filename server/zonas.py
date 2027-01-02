"""Zonas de pulso y ritmo de ATLETA: varias fuentes, una cifra, y se mueven solas. Cero tokens.

Umbral (pulso): mediana de Garmin, corregida si sus propias series a ese ritmo la contradicen. Umbral (ritmo): Garmin y su ultima marca medida; la marca pesa el doble.
Techo suave: fraccion del umbral, hasta que haya latido a latido (DFA alfa 1, con banda y el registro de VFC del reloj activado), que lo mide directamente.
Nada salta: 2 ppm y 3 s/km por semana como mucho, y solo si la diferencia se sale del ruido. Cada entreno se juzga con las zonas que regian ese dia.
Ver: ../.venv/bin/python zonas.py
"""
import io
import json
import math
import statistics as st
import struct
import zipfile
from datetime import date, timedelta
from itertools import accumulate

import config
import hills

LT, PACE, EASY = config.LT_HR, round(config.PACE_10K + 9), config.EASY_HI  # de partida, hasta que haya datos
K_EASY, K_LOW, K_MID = .845, .76, .925
STEP_HR, STEP_PACE, WAIT = 2, 3, 7  # paso maximo por semana
NOISE_HR, NOISE_PACE = 2, 2
AGREE = 6                           # ppm: hasta aqui Garmin y sus series dicen lo mismo
A1, A1_MIN = .75, 3                 # DFA alfa 1 en el primer umbral, y cuantas carreras hacen falta para creerselo


def tables(c):
    c.execute("CREATE TABLE IF NOT EXISTS zonas(date TEXT PRIMARY KEY,lt_hr REAL,lt_pace REAL,easy REAL,why TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS run_rr(activity_id TEXT PRIMARY KEY,date TEXT,beats INTEGER,hr_vt1 REAL)")
    c.execute("CREATE TABLE IF NOT EXISTS lt_pace_history(date TEXT PRIMARY KEY,pace REAL)")
    c.execute("CREATE TABLE IF NOT EXISTS lt_history(date TEXT PRIMARY KEY,hr REAL)")


# ---------------- fuentes ----------------
def _laps(raw):
    try:
        return json.loads(raw or "{}").get("lapDTOs") or []
    except (ValueError, AttributeError):
        return []


def garmin(c, t, table, col, n=3, days=75):
    v = [r[0] for r in c.execute(f"SELECT {col} FROM {table} WHERE date<=? AND date>=? ORDER BY date DESC LIMIT ?", (t.isoformat(), (t - timedelta(days=days)).isoformat(), n))]
    return st.median(v) if v else None


def own_hr(c, t, pace, days=75):
    """Pulso estable de sus tramos de 3:50 o mas a ritmo de umbral, ya caliente. (ppm, cuantos). Entre la media y el maximo: el pulso tarda en subir."""
    out = []
    for r in c.execute("SELECT lap_splits_json FROM activities WHERE activity_type LIKE '%running%' AND date>? AND date<=?", ((t - timedelta(days=days)).isoformat(), t.isoformat())):
        before = 0
        for x in _laps(r[0]):
            d, m = x.get("duration") or 0, x.get("distance") or 0
            if before >= 600 and d >= 230 and m and x.get("averageHR") and x.get("maxHR") and abs(hills.lap_pace(x) - pace) <= 8:
                out.append((x["averageHR"] + x["maxHR"]) / 2)
            before += d
    return (st.median(out), len(out)) if len(out) >= 5 else (None, len(out))


def hour_pace(km, sec):
    """Ritmo que aguantaria una hora segun una marca de 5 a 21 km (Riegel): buena aproximacion del umbral."""
    return 3600 / (km * (3600 / sec) ** (1 / 1.06))


def measure(c, t=None, mark=None):
    """Lo que dicen hoy las fuentes, sin suavizar. mark: (fecha, km, segundos) medidos."""
    t = t or date.today()
    gp, gh = garmin(c, t, "lt_pace_history", "pace", 1), garmin(c, t, "lt_history", "hr")
    fresh = mark and (t - date.fromisoformat(mark[0])).days <= 84
    mp = hour_pace(mark[1], mark[2]) if fresh else None
    pace = (gp + 2 * mp) / 3 if gp and mp else mp or gp
    oh, n = own_hr(c, t, pace or PACE)
    hr = gh or oh
    if gh and oh and abs(gh - oh) > AGREE:  # sus series comprueban a Garmin; solo corrigen si se contradicen de verdad (en series cortas el pulso se queda algo corto)
        hr = (gh + oh) / 2
    v = [r[0] for r in c.execute("SELECT hr_vt1 FROM run_rr WHERE hr_vt1 IS NOT NULL AND date>? AND date<=? ORDER BY date DESC LIMIT 6", ((t - timedelta(days=60)).isoformat(), t.isoformat()))]
    vt = st.median(v) if len(v) >= A1_MIN else None
    return {"pace": pace, "hr": hr, "vt1": vt, "src": {"garmin_hr": gh, "series_hr": oh and round(oh), "series_n": n, "garmin_pace": gp and round(gp), "marca_pace": mp and round(mp), "marca": mark[0] if fresh else None, "vt1_n": len(v)}}


def trust(m):
    """(nivel, que falta) del pulso y del ritmo juntos."""
    s, miss = m["src"], []
    if not s["marca_pace"]:
        miss.append("una marca medida: test 5K o carrera simulada")
    if not s["series_hr"] or not s["garmin_hr"] or abs(s["series_hr"] - s["garmin_hr"]) > AGREE:
        miss.append("que Garmin y tus series coincidan en el pulso")
    if not m["vt1"]:
        miss.append("latido a latido con la banda para medir el techo suave")
    return ("alta", "media", "media", "baja")[len(miss)], miss


# ---------------- lo que rige ----------------
def _last(c, t):
    return c.execute("SELECT * FROM zonas WHERE date<=? ORDER BY date DESC LIMIT 1", (t,)).fetchone()


def at(c, day=None):
    """Las zonas que regian ese dia."""
    tables(c)
    r = _last(c, str(day or date.today())[:10])
    lt, pace, easy = (round(r[1]), round(r[2]), round(r[3])) if r else (LT, PACE, EASY)
    return {"lt": lt, "pace": pace, "easy": easy, "low": 5 * round(K_LOW * lt / 5), "mid": round(K_MID * lt)}


def bands(z):
    return [("Suave", 0, z["low"]), ("Z2", z["low"], z["easy"] + 1), ("Z3", z["easy"] + 1, z["mid"]), ("Z4", z["mid"], z["lt"]), ("Z5", z["lt"], 999)]


def _toward(old, new, step, noise):
    return old if new is None or abs(new - old) < noise else old + max(-step, min(step, new - old))


def update(c, t=None, mark=None):
    """Mueve las zonas si toca. Devuelve la frase del cambio o None."""
    tables(c)
    t = t or date.today()
    r = _last(c, t.isoformat())
    if r and (t - date.fromisoformat(r[0])).days < WAIT:
        return None
    lt, pace, easy = (r[1], r[2], r[3]) if r else (LT, PACE, EASY)
    m = measure(c, t, mark)
    n_lt = _toward(lt, m["hr"], STEP_HR, NOISE_HR)
    n_pace = _toward(pace, m["pace"], STEP_PACE, NOISE_PACE)
    goal = max(.80 * n_lt, min(.90 * n_lt, m["vt1"])) if m["vt1"] else K_EASY * n_lt
    n_easy = _toward(easy, goal, STEP_HR, NOISE_HR if m["vt1"] else 1)
    new, old = tuple(round(x) for x in (n_lt, n_pace, n_easy)), tuple(round(x) for x in (lt, pace, easy))
    if r and new == old:
        return None
    f = lambda s: f"{s // 60}:{s % 60:02d}"  # noqa: E731
    why = "; ".join(f"{n} de {g(a)} a {g(b)}" for n, a, b, g in (("umbral", old[0], new[0], lambda x: f"{x} ppm"), ("ritmo de umbral", old[1], new[1], f), ("techo suave", old[2], new[2], lambda x: f"{x} ppm")) if a != b) or "punto de partida"
    c.execute("INSERT OR REPLACE INTO zonas VALUES(?,?,?,?,?)", (t.isoformat(), *new, why))
    return None if why == "punto de partida" else why


# ---------------- latido a latido ----------------
def fit_rr(b):
    """Intervalos RR en segundos del mensaje 78 de un FIT. Vacio si el reloj no los guarda."""
    i, end, D, out = b[0], b[0] + struct.unpack("<I", b[4:8])[0], {}, []
    while i < end:
        h = b[i]
        i += 1
        if h & 0x80:
            i += D[(h >> 5) & 3][1]
        elif h & 0x40:
            e, n = ">" if b[i + 1] else "<", b[i + 4]
            num = struct.unpack(e + "H", b[i + 2:i + 4])[0]
            i += 5
            size = sum(b[i + 3 * k + 1] for k in range(n))
            i += 3 * n
            if h & 0x20:
                k = b[i]
                i += 1
                size += sum(b[i + 3 * q + 1] for q in range(k))
                i += 3 * k
            D[h & 15] = (num, size, e)
        else:
            num, size, e = D[h & 15]
            if num == 78:
                out += [v / 1000 for v in struct.unpack(f"{e}{size // 2}H", b[i:i + size // 2 * 2]) if 0 < v < 65535]
            i += size
    return out


def alpha1(rr):
    """DFA alfa 1 (ventanas de 4 a 16 latidos) de un tramo de RR."""
    m, y, s = st.fmean(rr), [], 0
    for x in rr:
        s += x - m
        y.append(s)
    P = []
    for n in range(4, 17):
        tot, k, xm = 0, 0, (n - 1) / 2
        xx = sum((j - xm) ** 2 for j in range(n))
        for a in range(0, len(y) - n + 1, n):
            w = y[a:a + n]
            ym = sum(w) / n
            b = sum((j - xm) * (v - ym) for j, v in enumerate(w)) / xx
            tot += sum((v - ym - b * (j - xm)) ** 2 for j, v in enumerate(w))
            k += n
        P.append((math.log(n), math.log(max(tot / k, 1e-18)) / 2))
    xm, ym = st.fmean(p[0] for p in P), st.fmean(p[1] for p in P)
    return sum((a - xm) * (b - ym) for a, b in P) / sum((a - xm) ** 2 for a, _ in P)


def vt1(rr):
    """Pulso al que alfa 1 cruza 0,75. Solo de 5 a 45 min (con fatiga deja de valer) y con pocos latidos raros. None si la carrera no lo enseña."""
    P, (lo, hi) = [], (300, 2700)
    buf = [(s, x) for s, x in zip(accumulate(rr), rr) if lo <= s <= hi]
    a = lo
    while a + 120 <= hi and buf:
        seg = [x for s, x in buf if a <= s < a + 120]
        a += 60
        if len(seg) < 200:
            continue
        ok = [seg[0]]
        for x in seg[1:]:
            if abs(x - st.median(ok[-5:])) <= .1 * ok[-1]:
                ok.append(x)
        if len(ok) < .95 * len(seg):
            continue
        P.append((60 / st.fmean(ok), alpha1(ok)))
    P = [p for p in P if .4 <= p[1] <= 1.2]
    if len(P) < 8 or max(p[0] for p in P) - min(p[0] for p in P) < 12:
        return None
    xm, ym = st.fmean(p[0] for p in P), st.fmean(p[1] for p in P)
    sxx, sxy, syy = sum((h - xm) ** 2 for h, _ in P), sum((h - xm) * (v - ym) for h, v in P), sum((v - ym) ** 2 for _, v in P)
    if not syy or sxy >= 0 or sxy * sxy / (sxx * syy) < .5:
        return None
    h = xm + (A1 - ym) * sxx / sxy
    return round(h, 1) if min(p[0] for p in P) - 3 <= h <= max(p[0] for p in P) + 3 else None


def sync(c, client, days=3):
    """Umbral de Garmin (pulso y ritmo) y latido a latido de las carreras nuevas. Lo llama activity_monitor.py."""
    tables(c)
    v = (client.get_lactate_threshold(latest=True) or {}).get("speed_and_heart_rate") or {}
    if v.get("calendarDate") and .25 <= (v.get("speed") or 0) <= .6:
        c.execute("INSERT OR REPLACE INTO lt_pace_history VALUES(?,?)", (v["calendarDate"][:10], 100 / v["speed"]))
    for aid, d in c.execute("SELECT activity_id,date FROM activities WHERE activity_type LIKE '%running%' AND date>=? AND CAST(activity_id AS TEXT) NOT IN (SELECT activity_id FROM run_rr)", ((date.today() - timedelta(days=days)).isoformat(),)).fetchall():
        z = zipfile.ZipFile(io.BytesIO(client.download_activity(aid, dl_fmt=client.ActivityDownloadFormat.ORIGINAL)))
        rr = fit_rr(z.read(next(n for n in z.namelist() if n.lower().endswith(".fit"))))
        c.execute("INSERT OR REPLACE INTO run_rr VALUES(?,?,?,?)", (str(aid), d, len(rr), vt1(rr) if len(rr) > 2000 else None))
    c.commit()


# ---------------- para el resto del sistema ----------------
def apply(c):
    """Pone las zonas de hoy donde las lee todo el sistema."""
    import estado
    import reino
    said = update(c, mark=estado.measured(c))
    z = at(c)
    reino.LT_HR, reino.EASY_HR_MAX, reino.ZONES = z["lt"], z["easy"], bands(z)
    return said


def fresh(steps, z):
    """Copia de los pasos con el pulso suave de hoy: un plan escrito hace semanas no arrastra zonas viejas."""
    return [{**s, **({"hr": [z["low"], z["easy"]]} if s.get("hr") else {}), **({"steps": fresh(s["steps"], z)} if isinstance(s.get("steps"), list) else {})} for s in steps or []]


def line(c):
    """Una linea para la ficha del coach."""
    import estado
    z, (lv, miss) = at(c), trust(measure(c, mark=estado.measured(c)))
    return f"pulso: suave {z['low']} a {z['easy']}, umbral hasta {z['lt']} (fiabilidad {lv}" + (f"; falta {miss[0]})" if miss else ")")


def view(c):
    """Para Datos > Correr."""
    import estado
    m = measure(c, mark=estado.measured(c))
    lv, miss = trust(m)
    r = _last(c, date.today().isoformat())
    return {**at(c), "trust": lv, "miss": miss, "src": m["src"], "since": r and r[0], "why": r and r[4]}


if __name__ == "__main__":
    import store
    with store.conn() as c:
        tables(c)
        print(json.dumps(view(c), ensure_ascii=False, indent=1))
