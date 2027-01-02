"""Motor del coach: lo que es verdad hoy y el marco de la semana, calculado por codigo y sin tokens. El modelo decide dentro de el.

- hecho(): cada sesion del plan contra lo corrido de verdad, con dos dias de margen.
- banco(): minutos reales por intensidad.
- marco(): fase, base de km, veredicto de la semana, dias ancla y que estimulo toca.
- audita(): pasa por un plan y dice, con numeros, donde hace agua. Frena las ocurrencias del modelo, nunca a ATLETA.
Umbrales contrastados con sus 20 semanas de agosto a enero de 2027. Los marcados [E] tienen evidencia; el resto es oficio.
"""
import json
import re
import statistics as st
from datetime import date, timedelta

import hills
import reino
import store
import workout

GOAL = 37 * 60 + 59         # s en 10K
GATE_KM, GATE_5K = 35, 25   # km hechos en 3 de 4 semanas, y segundos que le pueden faltar al 5K, para pasar a especifico
GROW, GROW_MAX, DOWN = 1.10, 4, 0.75
LONG_TOP = 1.10             # [E] Frandsen 2025: una sesion por encima de la mayor de 30 dias
EASY_OK = 75                # % del tiempo de los suaves bajo techo
SLACK = 3                   # ppm de cortesia sobre el techo
ZONES = ("suave", "gris", "umbral", "ritmo10k", "vo2")
DOW = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
BONUS = "Bonus: "           # sesion opcional: si no la hace, no pasa nada
D = date.fromisoformat


def monday(d):
    return d - timedelta(days=d.weekday())


def runs(c, a, b):
    return c.execute("SELECT activity_id,date,distance_meters/1000.0 km,duration_seconds s,avg_heart_rate hr,lap_splits_json laps FROM activities WHERE activity_type LIKE '%running%' "
                     "AND distance_meters>1000 AND date>=? AND date<? ORDER BY date", (a.isoformat(), (b + timedelta(days=1)).isoformat())).fetchall()


# ---------------- ancla de ritmos ----------------
def measured(c):
    """(fecha, km, segundos) del ultimo test o carrera de 5 a 10 km de los ultimos 84 dias, o None."""
    for p in c.execute("SELECT date,steps_json FROM plan_sessions WHERE kind IN ('test','race') AND status!='skipped' AND date BETWEEN ? AND ? ORDER BY date DESC",
                       ((date.today() - timedelta(days=84)).isoformat(), date.today().isoformat())).fetchall():
        km = next((s["dist_m"] / 1000 for s in json.loads(p["steps_json"] or "[]") if s.get("type") == "interval" and s.get("dist_m")), 0)
        for r in runs(c, D(p["date"]), D(p["date"])) if 5 <= km <= 10 else []:
            L = [x for x in reino.laps_of(r["laps"]) if x.get("intensityType") in ("ACTIVE", "INTERVAL") and x.get("distance")]
            m = sum(x["distance"] for x in L) / 1000
            if abs(m - km) <= 0.25:
                return p["date"], km, sum(x["duration"] for x in L) / m * km
    return None


def five(c, m):
    """(segundos en 5K, de donde salen). Lo medido manda sobre lo que predice el reloj."""
    x = measured(c)
    if x:
        return x[2] * (5 / x[1]) ** 1.06, f"medido el {x[0]}"
    p = (m.get("pred") or {}).get("5k")
    return (sum(int(v) * 60 ** i for i, v in enumerate(reversed(p.split(":")))), "prediccion del reloj, sin medir") if p else (None, "")


# ---------------- que se hizo de verdad ----------------
def banco(c, a, b, v5=None):
    """{zona: minutos} entre dos fechas. Por ritmo en llano si va fuerte; si no, por pulso. gris = ni suave ni umbral."""
    v5 = v5 or 220
    out = dict.fromkeys(ZONES, 0.0)
    for r in runs(c, a, b):
        L = [x for x in reino.laps_of(r["laps"]) if x.get("duration") and x.get("averageHR") and x.get("averageSpeed")] or ([{"duration": r["s"], "averageHR": r["hr"], "averageSpeed": r["km"] * 1000 / r["s"]}] if r["hr"] and r["s"] else [])
        for x in L:
            p, hr = hills.lap_pace(x), x["averageHR"]
            k = "suave" if hr <= reino.EASY_HR_MAX + SLACK else "vo2" if p <= v5 + 5 else "ritmo10k" if p <= v5 + 15 else "umbral" if p <= v5 + 37 or hr >= reino.LT_HR - 8 else "gris"
            out[k] += x["duration"] / 60
    return {k: round(v) for k, v in out.items()}


def _judge(p, r, c):
    """(nota 0 a 1, veredicto) de una carrera como respuesta a una sesion."""
    if p["kind"] in ("test", "race"):
        return 1, "hecha"
    if p["kind"] in workout.QUALITY:
        steps = json.loads(p["steps_json"]) if p["steps_json"] else workout.infer(p["kind"], p["title"])
        goal = [s for s in reino.flat_steps(steps, p["kind"]) if s["hard"]]
        want = sum(s["sec"] for s in goal)
        band = [s["pace"] for s in goal if s["pace"]]
        L = [x for x in reino.laps_of(r["laps"]) if (x.get("duration") or 0) >= 40 and (x.get("averageSpeed") or 0) > 0]
        if not want:
            return 0.5, "sin datos"
        if not band:  # cuestas: por esfuerzo
            got = sum(x["duration"] for x in L if (x.get("maxHR") or 0) >= reino.LT_HR - 8)
            fast = 0
        else:
            lo, hi = min(b[0] for b in band), max(b[1] for b in band)
            good = [(x["duration"], hills.near(x, lo, hi)) for x in L]
            good = [(d, v) for d, v in good if v <= hi + 6]
            got, fast = sum(d for d, _ in good), sum(d for d, v in good if v < lo - 6)
        q = min(got / want, 1)
        return q, ("clavada" if fast < 0.3 * got else "hecha, pero mas rapida de lo pedido") if q >= 0.7 else "a medias" if q >= 0.4 else "corrio, pero otra cosa"
    q = min(r["km"] / p["km_target"], 1) if p["km_target"] else 1
    hr = hills.fair(r["hr"], hills.get(c, r["activity_id"]))
    hot = hr and hr > reino.EASY_HR_MAX + SLACK
    return q, ("a medias" if q < 0.75 else f"hecha, pasada de pulso ({hr:.0f})" if hot else "clavada")


def hecho(c, a, b):
    """[{p, run, q, say}] de las sesiones de correr entre dos fechas. Vale hasta dos dias antes o despues; cada carrera responde a una sola."""
    P = [dict(r) for r in c.execute("SELECT * FROM plan_sessions WHERE date BETWEEN ? AND ? AND status!='skipped' AND kind NOT LIKE 'gym%' AND kind!='rest' ORDER BY date", (a.isoformat(), b.isoformat()))]
    R = runs(c, a - timedelta(days=2), min(b + timedelta(days=2), date.today()))
    pairs = []
    for i, p in enumerate(P):
        for j, r in enumerate(R):
            far = abs((D(r["date"][:10]) - D(p["date"])).days)
            if far <= 2 and not (p["kind"] in ("test", "race") and far):
                q, say = _judge(p, r, c)
                pairs.append((-(q - 0.15 * far + (0.3 if p["kind"] in workout.QUALITY and q >= 0.4 else 0)), far, i, j, q, say))
    got, used = {}, set()
    for _, far, i, j, q, say in sorted(pairs):
        if i not in got and j not in used:
            got[i] = (R[j], q, say + (f" (el {DOW[D(R[j]['date'][:10]).weekday()]})" if far else ""))
            used.add(j)
    return [{"p": p, "run": got.get(i, (None,))[0], "q": got[i][1] if i in got else 0, "say": got[i][2] if i in got else "no hecha"} for i, p in enumerate(P)]


def easy_time(c, a, b):
    """% del tiempo de sus carreras suaves bajo techo, vuelta a vuelta. Las series no cuentan. None con menos de 3 carreras."""
    hard = {(x["run"]["activity_id"]) for x in hecho(c, a, b) if x["run"] and x["p"]["kind"] in workout.QUALITY and x["q"] >= 0.4}
    R = [r for r in runs(c, a, b) if r["activity_id"] not in hard and r["hr"]]
    L = [x for r in R for x in reino.laps_of(r["laps"]) if x.get("averageHR") and x.get("duration")]
    t = sum(x["duration"] for x in L)
    return round(100 * sum(x["duration"] for x in L if x["averageHR"] <= reino.EASY_HR_MAX + SLACK) / t) if len(R) >= 3 and t else None


def weeks(c, n, t=None):
    """[(lunes, km)] de las n semanas completas anteriores."""
    m0 = monday(t or date.today())
    out = {m0 - timedelta(days=7 * i): 0.0 for i in range(1, n + 1)}
    for r in runs(c, m0 - timedelta(days=7 * n), m0 - timedelta(days=1)):
        out[monday(D(r["date"][:10]))] += r["km"]
    return sorted(out.items())


def base(c, t=None):
    """Km por semana que de verdad encadena: la media de 8, sin dejar que un pico la infle ni que un paron la esconda."""
    w = [km for _, km in weeks(c, 8, t)]
    while len(w) > 4 and w[0] == 0:
        w.pop(0)
    top = 1.3 * st.median(w)
    w = [min(x, top) for x in w]
    return min(st.mean(w), 1.25 * st.mean(w[-4:]))


def anclas(c, n=3):
    """Los dias que mas corre, de los ultimos 90. Solo orientan: un horario en la libreta manda."""
    t = date.today()
    k = [0] * 7
    for d in {r["date"][:10] for r in runs(c, t - timedelta(days=90), t)}:
        k[D(d).weekday()] += 1
    return sorted(range(7), key=lambda i: -k[i])[:n], [round(x * 7 / 90 * 100) for x in k]


# ---------------- fechas que ATLETA ha fijado ----------------
def fijas():
    """Fechas comprometidas: solo las que la libreta marca con FECHA FIJA. Todo lo demas lo mueve el coach."""
    import memo
    return {d for n in memo.notes() for d in re.findall(r"FECHA FIJA:? *(\d{4}-\d\d-\d\d)", n["resumen"] + " " + n["body"])}


# ---------------- marco de la semana ----------------
def _respuesta(c):
    """(luz, texto). Pulso a 5:00/km en rodaje continuo con banda, 4 semanas contra las 8 anteriores."""
    import sensors
    t, E = date.today(), sensors.eff_runs(c, 84)
    cut = (t - timedelta(days=28)).isoformat()
    a, b = [v for d, v in E if d >= cut], [v for d, v in E if d < cut]
    if len(a) < 3 or len(b) < 3:
        return None, "sin carreras comparables suficientes"
    x = (st.median(a) / st.median(b) - 1) * 100
    return x <= 3, f"pulso a 5:00/km {x:+.0f} % frente a las 8 semanas previas"


def _cuerpo(c):
    import athlete
    import overload
    sig, red = athlete.signals(c)
    acute = overload.body(c)
    hrv = next((s for s in sig if s.startswith("HRV")), "")
    bad = len(acute) >= 2 or red >= 2 or "BAJA" in hrv
    return not bad, "; ".join(acute) if acute else f"{red} señales de freno" if red else "sin señales de freno"


def _cumple(c, t):
    """Lo que hizo la ultima semana completa. El bonus no cuenta."""
    a = monday(t) - timedelta(days=7)
    X = [x for x in hecho(c, a, a + timedelta(days=6)) if not x["p"]["title"].startswith(BONUS)]
    if not X:
        return None, "sin plan esa semana"
    key = [x for x in X if x["p"]["kind"] in workout.QUALITY]
    want = sum(x["p"]["km_target"] or 0 for x in X)
    got = sum(r["km"] for r in runs(c, a, a + timedelta(days=6)))
    ok = all(x["q"] >= 0.4 for x in key) and got >= 0.8 * want
    return ok, f"{got:.0f} de {want:.0f} km; clave: " + ("; ".join(x["say"] for x in key) or "no habia")


def fase(c, m):
    """(nombre, que le falta). Sin fecha fija, por compuertas; con fecha, contando hacia atras."""
    t = date.today()
    fixed = sorted(d for d in fijas() if d >= t.isoformat())
    if fixed:
        n = (D(fixed[0]) - t).days
        return "AFINADO" if n <= 14 else "ESPECIFICO" if n <= 49 else "CONSTRUCCION", f"fecha fija el {fixed[0]}, faltan {n} dias"
    w = [km for _, km in weeks(c, 4)]
    v, src = five(c, m)
    need = GOAL / 2 ** 1.06 + GATE_5K
    enough, quick = sum(x >= GATE_KM for x in w) >= 3, bool(v and v <= need and src.startswith("medido"))
    if enough and quick:
        return "ESPECIFICO", "cuatro o cinco semanas con ritmo 10K y luego el intento, cuando el veredicto lo permita. Sin fecha: la pones tu"
    miss = [] if enough else [f"3 de 4 semanas de {GATE_KM} km o mas (lleva {sum(x >= GATE_KM for x in w)})"]
    miss += [] if quick else [f"un 5K medido en {reino_mm(need)} o menos" + (f" (ahora {reino_mm(v)}, {src})" if v else "")]
    return "CONSTRUCCION", "para pasar a especifico le falta " + " y ".join(miss)


def reino_mm(s):
    s = round(s)
    return f"{s // 60}:{s % 60:02d}"


def growing(c, t):
    """Semanas seguidas creciendo de verdad, sin contar la que esta en curso."""
    w, n = [km for _, km in weeks(c, 6, t)], 0
    while n < 5 and w[-1 - n] > 1.03 * w[-2 - n]:
        n += 1
    return n


def veredicto(c, t=None):
    """{go, km, luces, why}. Dos verdes y ninguna roja: sube. El suave sucio no frena los km: frena la calidad."""
    t = t or date.today()
    b = base(c, t)
    L = {"cuerpo": _cuerpo(c), "cumplimiento": _cumple(c, t), "respuesta": _respuesta(c)}
    red = [k for k, (v, _) in L.items() if v is False]
    green = sum(v is True for v, _ in L.values())
    last = weeks(c, 1, t)[0][1]
    spike = last > 1.3 * b
    if len(red) >= 2 or growing(c, t) >= 3:
        go, km, why = "BAJA", b * DOWN, "dos luces rojas" if len(red) >= 2 else "tres semanas seguidas subiendo: toca descarga"
    elif spike:
        go, km, why = "MANTEN", b, f"la ultima fue de {last:.0f} km, muy por encima de lo que encadena: absorberla es el entreno"
    elif red or green < 2:
        go, km, why = "MANTEN", b, f"{red[0]} en rojo" if red else "faltan señales para subir"
    else:
        go, km, why = "PROGRESA", min(b * GROW, b + GROW_MAX), "sube UNA cosa: o los km o la calidad"
    a = t - timedelta(days=28)
    now, old = easy_time(c, a, t), easy_time(c, a - timedelta(days=28), a - timedelta(days=1))
    dirty = now is not None and now < EASY_OK and not (old is not None and now >= old + 5)
    return {"go": go, "km": round(km), "base": b, "luces": L, "why": why, "easy": now, "easy_old": old, "dirty": dirty, "cuerpo_rojo": "cuerpo" in red}


def estimulo(f, v):
    if v["cuerpo_rojo"]:
        return "nada fuerte hasta que el cuerpo vuelva a verde"
    if f == "AFINADO":
        return "toques cortos a ritmo de carrera, la mitad de volumen"
    one = "ritmo10k (4x1600, 4x2000, 3x3000), y umbral corto cada dos semanas" if f == "ESPECIFICO" else "umbral; cada tercera, cuestas o VO2max corto"
    return "1 calidad: " + one + ("; sin crecer, que los suaves se le van de pulso" if v["dirty"] else "")


def long_top(c, d=None):
    d = d or date.today()
    R = [r["km"] for r in runs(c, d - timedelta(days=30), min(d, date.today()))]
    return max(max(R, default=0) * LONG_TOP, 8)


def marco(c, m):
    """Lineas de la ficha: lo unico que hace falta para saber que toca."""
    t = date.today()
    f, gap = fase(c, m)
    v = veredicto(c, t)
    d, pct = anclas(c)
    bank = banco(c, t - timedelta(days=27), t, (five(c, m)[0] or 0) / 5 or None)
    tot = sum(bank.values()) or 1
    light = {True: "verde", False: "ROJA", None: "sin datos"}
    X = [x for x in hecho(c, t - timedelta(days=21), t - timedelta(days=1)) if not x["p"]["title"].startswith(BONUS)]
    odd = [f"{DOW[D(x['p']['date']).weekday()]} {x['p']['date'][5:]} {x['p']['title']}: {x['say']}" for x in X if x["say"] != "clavada"][-7:]
    fx = sorted(x for x in fijas() if x >= t.isoformat())
    out = [f"FASE: {f}. {gap[0].upper() + gap[1:]}",
           f"VEREDICTO DE LA SEMANA: {v['go']}, unos {v['km']} km ({v['why']}). De verdad encadena {v['base']:.0f} km por semana",
           "Luces: " + "; ".join(f"{k} {light[a]} ({b})" for k, (a, b) in v["luces"].items()),
           f"Estimulo que toca: {estimulo(f, v)}",
           f"Dias que de verdad corre: {', '.join(f'{DOW[i]} {pct[i]} %' for i in sorted(d))}; los demas, {', '.join(f'{DOW[i]} {pct[i]} %' for i in range(7) if i not in d)}. Pon ahi las {len(d)} sesiones que importan y el resto como bonus (un horario en la LIBRETA manda)",
           f"Tirada hasta {long_top(c):.1f} km",
           "Ultimos 28 dias en minutos: " + ", ".join(f"{k} {bank[k]}" for k in ZONES) + f" (gris: ni suave ni util, {100 * bank['gris'] / tot:.0f} %)"]
    if v["easy"] is not None:
        out.append(f"Tiempo bajo techo en sus suaves: {v['easy']} %" + (f", antes {v['easy_old']} %" if v["easy_old"] is not None else "") + (": FOCO DE LA SEMANA, frenar los suaves" if v["dirty"] else ": bien"))
    out.append(f"Previsto contra hecho, 3 semanas: {len(X) - len(odd)} de {len(X)} clavadas" + ("; lo demas: " + " | ".join(odd) if odd else ""))
    out.append("Fechas fijas: " + (", ".join(fx) or "NINGUNA. Tests y carreras los pones, mueves o quitas tu cuando convenga"))
    return out


# ---------------- auditor ----------------
def audita(c, rows, days=35):
    """{clave: (gravedad, frase)} de un plan, dado como filas. Lo que no sale aqui esta bien."""
    t = date.today()
    end = (t + timedelta(days=days)).isoformat()
    P = sorted((r for r in rows if r["status"] != "skipped" and r["kind"] != "rest" and r["date"] <= end and r["date"] >= t.isoformat()), key=lambda r: r["date"])
    out, b = {}, max(base(c), 10)  # sin historial, diez km: que no divida entre cero ni prohiba empezar
    past = runs(c, t - timedelta(days=30), t)
    ran = {r["date"][:10] for r in past}
    km = {}
    for r in past:
        km[r["date"][:10]] = km.get(r["date"][:10], 0) + r["km"]
    for r in P:
        if r["km_target"] and not (r["date"] == t.isoformat() and r["date"] in ran):
            km[r["date"]] = km.get(r["date"], 0) + r["km_target"]
    worst = None
    for i in range(1, days + 1):  # siete dias seguidos, no de lunes a domingo; solo ventanas enteras por delante
        d = t + timedelta(days=i + 6)
        s = sum(km.get((d - timedelta(days=j)).isoformat(), 0) for j in range(7))
        top = max(min(1.15 * b, b + 6) * (1 + 0.08 * (i // 7)), 20)
        if s > top + 1 and (not worst or s / top > worst[0]):
            worst = (s / top, s, top, d)
    if worst:
        out["movil"] = (worst[0], f"{worst[1]:.0f} km en los 7 dias que acaban el {worst[3]}, y su techo razonable es {worst[2]:.0f}")
    for r in P:  # [E] la tirada contra la mayor de los 30 dias previos, hecha o prevista
        if past and r["kind"] in ("long", "easy", "aerobic") and r["km_target"]:
            a = (D(r["date"]) - timedelta(days=30)).isoformat()
            big = max([k for d, k in km.items() if a <= d < r["date"]], default=0)
            if r["km_target"] > max(big * LONG_TOP, 8) + 0.5:
                out[f"tirada {r['id']}"] = (r["km_target"] / max(big, 1), f"{r['km_target']:g} km el {r['date']} es mas de un 10 % que su mayor carrera de los 30 dias previos ({big:.0f})")
    for g in (r for r in P if past and r["kind"] in ("test", "race")):  # llegar descansado
        d = D(g["date"])
        wk = sum(km.get((d - timedelta(days=j)).isoformat(), 0) for j in range(1, 8))
        if wk > 0.8 * b:
            out[f"fresco {g['id']}"] = (wk / b, f"{wk:.0f} km en los 7 dias antes de '{g['title']}' ({g['date']}): para llegar fresco, {0.7 * b:.0f} o menos")
        big = [r for r in P if r["kind"] == "long" and 0 < (d - D(r["date"])).days < 7]
        if big:
            out[f"tirada_antes {g['id']}"] = (1, f"tirada el {big[0]['date']}, a menos de 7 dias de '{g['title']}'")
    return out


def repasa(c, antes, ahora):
    """Avisos que un cambio introduce o empeora. Si el auditor falla se apunta y se sigue: nunca deja a ATLETA sin respuesta."""
    try:
        antes, ahora = list(antes), list(ahora)
        was = {r["id"]: (r["date"], r["km_target"], r["kind"]) for r in antes}
        same = {f"tirada {r['id']}" for r in ahora if was.get(r["id"]) == (r["date"], r["km_target"], r["kind"])}  # acortar una carrera no convierte en pecado la siguiente
        return nuevos(audita(c, antes), {k: v for k, v in audita(c, ahora).items() if k not in same})
    except Exception as e:  # noqa: BLE001
        import planner
        planner.log(f"auditor: {e!r}")
        return []


def nuevos(antes, ahora):
    """Avisos que el cambio introduce o empeora."""
    return [f for k, (n, f) in ahora.items() if k not in antes or n > antes[k][0] + 0.05]


def view(c, m):
    """Para la app."""
    f, gap = fase(c, m)
    v = veredicto(c)
    return {"phase": f, "gap": gap, "go": v["go"], "km": v["km"], "base": round(v["base"]), "why": v["why"], "easy": v["easy"],
            "lights": {k: [a, b] for k, (a, b) in v["luces"].items()}}


if __name__ == "__main__":
    import coach
    with store.conn() as c:
        print("\n".join(marco(c, coach.metrics())))
        print("\nAUDITOR:", *[x[1] for x in audita(c, c.execute("SELECT * FROM plan_sessions").fetchall()).values()], sep="\n- ")
