"""Ficha del atleta: todo lo que el coach necesita saber, calculado por codigo y corto. Lo demas se lo pide a fetch() solo cuando le hace falta."""
import json
import re
import statistics as st
import subprocess
import sys
import threading
import time
from datetime import date, timedelta

import config
import hills
import planner
import reino
import store
import workout
import zonas

REF = config.REFERENCES
KNOW = config.KNOWLEDGE
TOPICS = {  # tema: (fichero, palabras que lo cargan solas)
    "dolor_enfermedad": (REF / "daily_triage.md", r"duel|dolor|molest|lesi|malo\b|enferm|fiebre|resfri|gripe|tos\b|mareo|fundid|agotad|cansad|reventad|no puedo m"),
    "lesiones_evidencia": (KNOW / "injury_illness.md", r"lesi|estr[eé]s|tibia|metatars|aquiles|rodilla|cadencia"),
    "carga": (KNOW / "load_and_injury.md", r"volumen|kil[oó]metros|par[oó]n|retomar|subir"),
    "intensidad": (KNOW / "intensity_and_sessions.md", r"umbral|vo2|zona|polariz|ritmo de"),
    "datos": (KNOW / "data_to_decisions.md", r"eficien|desacople|stamina|aguante|impacto|zancada|t[eé]cnica|por qu[eé] no mejor|c[oó]mo mejor|qu[eé] me falta|estancad"),
    "cuestas": (KNOW / "hills.md", r"cuesta|desnivel|subida|bajada|monta[ñn]a"),
    "periodizacion": (KNOW / "periodization_and_monitoring.md", r"bloque|periodiz|hrv|variabilidad|meses"),
    "taper_viaje_alcohol": (KNOW / "taper_travel_alcohol.md", r"taper|vuelo|viaj|jet|fiesta|alcohol|beb[ie]|copas|cerveza|resaca|nochevieja"),
    "fuerza_sin_gym": (KNOW / "strength_without_gym.md", r"fuerza|gym|gimnasio|pesas|en casa"),
    "carrera": (KNOW / "race_and_environment.md", r"carrera|compet|dorsal|calor|caf[eé]|10k|test"),
    "reloj": (KNOW / "garmin_fr970.md", r"reloj|garmin|readiness|predicci|body battery|vo2max"),
}
SYNC = {"at": 0.0}
SYNC_LOCK = threading.Lock()
SYNC_CMD = [sys.executable, str(config.ROOT / "server/sync.py"), "--days", "2"]
DOW = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]


def mm(s):
    s = round(s)
    return f"{s // 60}:{s % 60:02d}"


def day(d):
    x = date.fromisoformat(d)
    return f"{DOW[x.weekday()]} {d}"


def zones():
    """Pone al dia las zonas de pulso y ritmo. Si falla, siguen las que habia."""
    try:
        with store.conn() as c:
            said = zonas.apply(c)
        if said:
            planner.log(f"zonas: {said}")
    except Exception as e:  # noqa: BLE001
        planner.log(f"zonas error: {e!r}")


def refresh():
    """Trae de Garmin la noche de hoy si aun no esta. Como mucho cada 15 minutos, y nunca impide contestar."""
    zones()
    with store.conn() as c:
        r = c.execute("SELECT sleep_duration_s FROM daily_metrics WHERE date=?", (date.today().isoformat(),)).fetchone()
    with SYNC_LOCK:
        if (r and r[0]) or time.time() - SYNC["at"] < 900:
            return
        SYNC["at"] = time.time()
    try:
        subprocess.run(SYNC_CMD, timeout=40, capture_output=True, check=True)
    except (OSError, subprocess.SubprocessError) as e:
        planner.log(f"sync del coach: {e!r}")


def riegel(sec, a, b):
    return sec * (b / a) ** 1.06


def runs(c, days):
    return c.execute("SELECT activity_id,name,date,distance_meters/1000.0 km,duration_seconds s,avg_heart_rate hr,max_heart_rate mx,lap_splits_json laps,training_load tl FROM activities "
                     "WHERE activity_type LIKE '%running%' AND distance_meters>1000 AND date>=? ORDER BY date", ((date.today() - timedelta(days=days)).isoformat(),)).fetchall()


def weeks(c, n):
    """[(lunes, km, salidas, mas larga)] de la mas vieja a la actual."""
    m0 = date.today() - timedelta(days=date.today().weekday())
    out = {m0 - timedelta(days=7 * i): [] for i in range(n)}
    for r in runs(c, 7 * n):
        d = date.fromisoformat(r["date"])
        k = d - timedelta(days=d.weekday())
        if k in out:
            out[k].append(r["km"])
    return [(k, sum(v), len(v), max(v, default=0)) for k, v in sorted(out.items())]


def signals(c):
    """Recuperacion. HRV por media de 7 dias contra su propia banda, no por una noche. Devuelve (lineas, cuantas en rojo)."""
    t = date.today()
    rows = c.execute("SELECT date,hrv_last_night_avg h,resting_hr r,sleep_duration_s s FROM daily_metrics WHERE date>=? ORDER BY date", ((t - timedelta(days=60)).isoformat(),)).fetchall()
    import party
    off = party.mornings(c)  # las noches de fiesta no hablan del entreno: fuera de medias y alarmas
    drunk = t.isoformat() in off
    out, red = [], 0
    if drunk:
        out.append("ANOCHE FUE FIESTA: HRV, pulso y sueño de hoy son de eso, no de cansancio de entreno. Hoy descanso, sin alarmas ni sermon")
    rows = [x for x in rows if x["date"] not in off]
    h = [(x["date"], x["h"]) for x in rows if x["h"]]
    wk = [v for d, v in h if d > (t - timedelta(days=7)).isoformat()]
    if len(h) >= 20 and len(wk) >= 3:
        base, sd, now = st.mean(v for _, v in h), st.stdev(v for _, v in h), st.mean(wk)
        bad = now < base - sd / 2
        red += bad
        out.append(f"HRV media 7 dias {now:.0f}, su normal {base:.0f} (banda {base - sd / 2:.0f} a {base + sd / 2:.0f}): {'BAJA' if bad else 'bien'}")
    b = [x["r"] for x in rows if x["r"] and (t - timedelta(days=28)).isoformat() <= x["date"] < t.isoformat()]
    last = next((x for x in reversed(rows) if x["r"]), None)
    if last and len(b) >= 10:
        mid, prov = st.median(b), last["date"] == t.isoformat() and not last["s"]
        bad = last["r"] >= mid + 5 and not prov
        red += bad
        out.append(f"FC reposo {last['r']} ({last['date']}), normal {mid:.0f}: {'ALTA' if bad else 'provisional, el reloj aun no ha cerrado la noche' if prov else 'bien'}")
    n = [x for x in rows if x["s"]][-3:]
    if n:
        avg = st.mean(x["s"] for x in n) / 3600
        red += avg < 6.5
        out.append(f"Sueño: ultima noche registrada {n[-1]['s'] / 3600:.1f} h ({n[-1]['date']}), media de 3 noches {avg:.1f} h" + (": POCO" if avg < 6.5 else ""))
    if not drunk and (not rows or rows[-1]["date"] != t.isoformat() or not rows[-1]["s"]):
        import watch_night
        out.append(watch_night.line(c) or "OJO: la noche de hoy aun no ha llegado del reloj; no la inventes ni la des por mala")
    return out, red


def quality_done(c, r):
    """Series reales contra objetivo de una carrera con sesion de calidad."""
    p = c.execute("SELECT kind,title,steps_json FROM plan_sessions WHERE date=? AND status!='skipped' AND kind IN ('threshold','vo2max','race_pace') LIMIT 1", (r["date"],)).fetchone()
    reps = [x for x in reino.laps_of(r["laps"]) if x.get("intensityType") == "ACTIVE" and (x.get("averageSpeed") or 0) > 0 and (x.get("duration") or 0) >= 60]
    if not reps or not p and not re.search(r"\d+\s?x\s?\d", r["name"] or ""):
        return None
    goal = [s for s in reino.flat_steps(json.loads(p["steps_json"]) if p["steps_json"] else workout.infer(p["kind"], p["title"]), p["kind"]) if s["hard"] and s["pace"]] if p else []
    g = f" (objetivo {mm(goal[0]['pace'][0])}-{mm(goal[0]['pace'][1])})" if goal else ""
    return f"{day(r['date'])} {p['title'] if p else 'series'}: " + ", ".join(mm(1000 / x["averageSpeed"]) + hills.lap_note(x) for x in reps[:12]) + g + f", FC max por serie {', '.join(str(round(x.get('maxHR') or 0)) for x in reps[:12])}"


def paces(m, five=None, lt=None, pulse=""):
    """Ritmos de hoy. Umbral del reloj; VO2max desde el 5K previsto; 10K actual y objetivo por separado."""
    out, p = [], m.get("pred") or {}
    sec = lambda x: sum(int(v) * 60 ** i for i, v in enumerate(reversed(x.split(":"))))  # noqa: E731
    if lt or m.get("lt_pace"):
        t = lt or sec(m["lt_pace"])
        out.append(f"umbral {mm(t)}-{mm(t + 7)}/km")
    out += [pulse] if pulse else []
    if p.get("5k") and p.get("10k"):
        f, k = five[0] if five and five[0] else sec(p["5k"]), sec(p["10k"])
        out.append(f"VO2max {mm(f / 5 - 2)}-{mm(f / 5 + 4)}/km (5K en {mm(f)}, {five[1] if five else 'prediccion del reloj'})")
        out.append(f"10K hoy {mm(k / 10)}/km ({p['10k']}), objetivo {mm(config.GOAL_10K_S / 10)}/km ({mm(config.GOAL_10K_S)})")
        eq = riegel(f, 5, 10)
        out.append(f"ese 5K equivale a un 10K de {mm(eq)}; el previsto es {p['10k']}" + (": el limitante es la RESISTENCIA (volumen constante y umbral), no la velocidad" if k - eq > 40 else ": perfil equilibrado"))
    return out


def plan_lines(c, a, b, detail=False):
    """detail: True para todas las descripciones, o el conjunto de fechas que la llevan."""
    full = lambda d: detail is True or bool(detail) and d in detail  # noqa: E731
    q = c.execute("SELECT id,date,kind,title,description,km_target,min_target,status FROM plan_sessions WHERE date BETWEEN ? AND ? AND status!='skipped' ORDER BY date,id", (a.isoformat(), b.isoformat())).fetchall()
    return [f"id={r['id']} {day(r['date'])} {r['kind']} | {r['title']}" + (f" | {r['km_target']:g} km" if r["km_target"] else "") + (f" | {r['min_target']} min" if r["min_target"] else "")
            + (" | HECHA" if r["status"] == "done" else "") + (f" | {r['description']}" if full(r["date"]) and r["description"] else "") for r in q]


SIM_MIN, SIM_MAX = 28, 45  # dias entre un esfuerzo a tope y la siguiente carrera simulada
SIM_GAP = 21               # nunca mas cerca que esto de otro test o carrera


def all_out(c):
    """Fechas de tests y carreras: los hechos y los que siguen en el plan."""
    t = date.today().isoformat()
    return [date.fromisoformat(r[0]) for r in c.execute("SELECT DISTINCT date FROM plan_sessions WHERE kind IN ('test','race') AND (status='done' OR status!='skipped' AND date>=?) ORDER BY date", (t,))]


def sim_line(c, start, end):
    """Si entre esas fechas toca carrera simulada, y en que ventana. Un test o carrera de verdad cuenta como la del mes."""
    hits = all_out(c)
    inside = [h for h in hits if start <= h <= end]
    if inside:
        return f"no toca, ya hay test o carrera el {day(inside[0].isoformat())}"
    prev, nxt = max((h for h in hits if h < start), default=None), min((h for h in hits if h > end), default=None)
    a, b = (prev + timedelta(days=SIM_MIN), prev + timedelta(days=SIM_MAX)) if prev else (start, start + timedelta(days=SIM_MAX - SIM_MIN))
    if nxt and (nxt - max(a, start)).days < SIM_GAP:
        return f"no toca, el {day(nxt.isoformat())} ya hay test o carrera"
    if a > end:
        return f"todavia no, la siguiente entre el {day(a.isoformat())} y el {day(b.isoformat())}"
    late = b < start
    last = min(end, nxt - timedelta(days=SIM_GAP)) if nxt else end
    return ("TOCA" + (" YA, va con retraso" if late else "") + f": ponla entre el {day(max(a, start).isoformat())} y el {day(last.isoformat())}"
            + ("" if late or b <= last else f" o dejala para mas tarde, sin pasar del {day(b.isoformat())}, si encaja mejor con la descarga"))


def mini(c, m):
    """Lo justo para el resumen del dia: unos 600 tokens."""
    import pmc
    t = date.today()
    ev = c.execute("SELECT date,title FROM plan_sessions WHERE date>=? AND status!='skipped' AND (kind IN ('test','race') OR title LIKE 'Vuelo%') ORDER BY date LIMIT 3", (t.isoformat(),)).fetchall()
    L = [f"HOY: {day(t.isoformat())}", "RECUPERACION:"] + ["- " + x for x in signals(c)[0]] + ["FORMA Y FATIGA:"] + ["- " + x for x in pmc.lines(c)[:1]] + ["RITMOS DE HOY:"] + ["- " + x for x in paces(m, pulse=zonas.line(c))]
    L += ["SEMANAS (lunes: km, salidas, mas larga): " + "; ".join(f"{k:%d/%m}: {km:.0f}, {n}, {lg:.0f}" for k, km, n, lg in weeks(c, 5)) + " (la ultima esta en curso)",
          "ULTIMAS CARRERAS: " + "; ".join(f"{day(r['date'])} {r['km']:.1f} km a {mm(r['s'] / r['km'])}, FC {r['hr']}" for r in runs(c, 14)[-4:]),
          "HITOS: " + ("; ".join(f"{day(r['date'])} {r['title']}" for r in ev) or "ninguno"), "PLAN:"] + plan_lines(c, t, t + timedelta(days=2), {t.isoformat()})
    return "\n".join(L)


def brief(c, m, detail=()):
    """Unos 2.500 tokens con lo que decide cualquier respuesta."""
    import estado
    import lead
    import pmc
    import sensors
    import undo
    t = date.today()
    sig, red = signals(c)
    rr = runs(c, 45)
    ww = weeks(c, 9)
    qs = [x for x in (quality_done(c, r) for r in rr) if x][-2:]
    ev = c.execute("SELECT date,title FROM plan_sessions WHERE date>=? AND status!='skipped' AND (kind IN ('test','race') OR title LIKE 'Vuelo%') ORDER BY date LIMIT 4", (t.isoformat(),)).fetchall()
    blocks = [f"{b['start_date']} a {b['end_date']}: {b['reason']}" for b in planner.blocks_all(c) if b["end_date"] >= t.isoformat()]
    later = c.execute("SELECT date,kind,title,km_target FROM plan_sessions WHERE date>? AND status!='skipped' ORDER BY date", ((t + timedelta(days=14)).isoformat(),)).fetchall()
    wk = {}
    for r in later:
        d = date.fromisoformat(r["date"])
        w = wk.setdefault(d - timedelta(days=d.weekday()), [0, []])
        w[0] += r["km_target"] or 0
        if r["kind"] in workout.QUALITY | {"long"}:
            w[1].append(f"{DOW[d.weekday()]} {r['title']}")
    L = ["MARCO (calculado; es tu punto de partida, no una orden):"] + ["- " + x for x in estado.marco(c, m)]
    bad = estado.audita(c, c.execute("SELECT * FROM plan_sessions").fetchall())
    L += ["AUDITOR del plan actual: " + ("; ".join(x[1] for x in bad.values()) or "sin pegas")]
    L += ["RECUPERACION (" + ("sin señales de freno" if not red else f"{red} señal{'es' if red > 1 else ''} de freno") + "):"] + ["- " + x for x in sig]
    L += ["FORMA Y FATIGA (modelo por pulso, solo contexto): " + "; ".join(pmc.lines(c)[:1])]
    more = sensors.lines(c)
    L += ["SENSORES DEL RELOJ (contexto, no ordenes):"] + ["- " + x for x in more] if more else []
    L += ["RITMOS DE HOY:"] + ["- " + x for x in paces(m, estado.five(c, m), zonas.at(c)["pace"], zonas.line(c))]
    L += ["SEMANAS (lunes: km, salidas, mas larga): " + "; ".join(f"{k:%d/%m}: {km:.0f}, {n}, {lg:.0f}" for k, km, n, lg in ww) + " (la ultima esta en curso)",
          "ULTIMAS CARRERAS: " + "; ".join(f"{day(r['date'])} {r['km']:.1f} km a {mm(r['s'] / r['km'])}, FC {r['hr']}{hills.gain_note(reino.laps_of(r['laps']), r['km'])}" for r in rr[-7:])]
    up = hills.text(hills.get(c, rr[-1]["activity_id"])) if rr and rr[-1]["date"] >= (t - timedelta(days=3)).isoformat() else ""
    L += [f"CUESTAS de la ultima carrera: {up}"] if up else []
    L += ["ULTIMAS CALIDADES:"] + ["- " + x for x in qs] if qs else []
    L += ["HITOS: " + ("; ".join(f"{day(r['date'])} {r['title']} (en {(date.fromisoformat(r['date']) - t).days} dias)" for r in ev) or "ninguno"),
          "CARRERA SIMULADA (proximas 6 semanas): " + sim_line(c, t, t + timedelta(days=42)),
          "LINEA TEMPORAL (6 semanas atras; lo que viene, en HITOS; tras una fiesta el plan ya esta recolocado por codigo):"] + ["- " + x for x in lead.timeline(c, True) or ["nada especial"]] + [
          "DIAS BLOQUEADOS: " + ("; ".join(blocks) or "ninguno"),
          "CAMBIOS RECIENTES (del ultimo al mas viejo): " + (" || ".join(undo.lines(c)) or "ninguno"),
          "PLAN DE HOY A 14 DIAS:"] + plan_lines(c, t, t + timedelta(days=14), detail)
    L += ["DESPUES (km previstos y sesiones clave): " + "; ".join(f"sem {k:%d/%m}: {v[0]:.0f} km, {', '.join(v[1]) or 'sin calidad'}" for k, v in sorted(wk.items()) if v[0] or v[1])]
    return "\n".join(L)


MENU = """DATOS A PETICION: si te falta algo de verdad para decidir, responde SOLO {"need":[...]} y te lo traigo (una vez, 4 cosas como mucho). Catalogo:
"entreno:YYYY-MM-DD" (vueltas, pulso y analisis de ese dia) | "sesion:ID" (descripcion completa) | "plan" (dias 15 a 70 con ids, necesario para tocarlos) | "historial" (16 semanas) | "salud" (28 noches)
| "memo:carpeta/nombre" (detalle de la libreta) | "tema:""" + "\" | \"tema:".join(TOPICS) + '"'


def topic(k):
    f = TOPICS.get(k, (None,))[0]
    return f"## {k}\n{f.read_text()}" if f and f.exists() else f"{k}: no existe"


def auto(message):
    """Temas que el mensaje pide a gritos: se cargan ya para ahorrar la segunda vuelta."""
    return [k for k, (_, rx) in TOPICS.items() if re.search(rx, message.lower())][:3]


MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
WEEK = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]


def flat(s):
    return s.lower().translate(str.maketrans("áéíóúü", "aeiouu"))


def dates_in(message):
    """Dias futuros que nombra el mensaje (hoy, mañana, el jueves, jueves 14, 14/1, 14 de enero). Un numero sin mes es el siguiente que caiga."""
    t, s, out = date.today(), flat(message), set()

    def put(d, m=None):
        for k in range(13):
            y, mo = t.year + (t.month - 1 + k) // 12, (t.month - 1 + k) % 12 + 1
            try:
                x = date(y, mo, d)
            except ValueError:
                continue
            if x >= t and m in (None, mo):
                return out.add(x)
    for m in re.finditer(r"\b(\d{1,2})/(\d{1,2})\b", s):
        put(int(m[1]), int(m[2]))
    for m in re.finditer(r"\b(\d{1,2}) de (" + "|".join(MONTHS) + ")", s):
        put(int(m[1]), MONTHS.index(m[2]) + 1)
    for m in re.finditer(r"\b(" + "|".join(WEEK) + r")\b(?: (\d{1,2})\b(?!\s*(?:km|min|x|/|de |:|h\b)))?", s):
        if m[2]:
            put(int(m[2]))
        elif not re.match(r" \d{1,2}(?:/| de )", s[m.end():]):
            out.add(t + timedelta(days=(WEEK.index(m[1]) - t.weekday()) % 7))
    out |= {t + timedelta(days=n) for w, n in (("hoy", 0), ("mañana", 1), ("pasado mañana", 2)) if re.search(rf"(?<!la )(?<!pasado )\b{w}\b", s)}
    return out


ASK_DAY = re.compile(r"(?:(?:oye|hola|buenas|coach|y|entonces|dime)[ ,]+)*(?:que|cual)(?: entreno)? (?:me )?(?:toca|tengo|hay)(?: que (?:hacer|correr|entrenar))?(?: de entreno)?"
                     r" (?:para )?(hoy|mañana|pasado mañana|(?:el |este )?(?:" + "|".join(WEEK) + r")(?: que viene)?(?: \d{1,2})?)")


def quick(message):
    """Pregunta literal por lo que toca un dia: se contesta del plan, sin agente. None si hay cualquier cosa mas, o si el cuerpo da señales de freno."""
    s = flat(message).strip(" ¿?!¡.\n")
    m = ASK_DAY.fullmatch(s)
    if not m or "que viene" in s:
        return None
    ds = sorted(dates_in(m[1]))
    if len(ds) != 1:
        return None
    with store.conn() as c:
        if ds[0] == date.today() and signals(c)[1]:
            return None
        q = c.execute("SELECT kind,title,description,km_target,min_target,status FROM plan_sessions WHERE date=? AND status!='skipped' ORDER BY id", (ds[0].isoformat(),)).fetchall()
        import party
        if ds[0].isoformat() in party.nights(c):
            return None
    if not q:
        return None
    part = lambda r: (f"**{r['title']}**" + (f", {r['min_target']} min" if r["min_target"] else "") + "." + (" Ya está hecha." if r["status"] == "done" else "") + (f"\n\n{r['description']}" if r["description"] else ""))  # noqa: E731
    return f"El {DOW[ds[0].weekday()]} {ds[0].day}/{ds[0].month}: " + "\n\n".join(part(r) for r in q)


def fetch(c, needs):
    t, out = date.today(), []
    for n in [str(x) for x in needs if isinstance(x, str)][:4]:
        k, _, v = n.partition(":")
        if k == "tema":
            out.append(topic(v))
        elif k == "memo":
            import memo
            out.append(memo.get(v))
        elif k == "plan":
            out.append("PLAN DIAS 15 A 70:\n" + "\n".join(plan_lines(c, t + timedelta(days=15), t + timedelta(days=planner.HORIZON_DAYS))))
        elif k == "sesion" and v.isdigit():
            r = c.execute("SELECT date,title,description FROM plan_sessions WHERE id=?", (int(v),)).fetchone()
            out.append(f"SESION {v}: {tuple(r) if r else 'no existe'}")
        elif k == "historial":
            out.append("16 SEMANAS (lunes: km, salidas, mas larga): " + "; ".join(f"{a:%d/%m}: {b:.0f}, {n}, {d:.0f}" for a, b, n, d in weeks(c, 16)))
        elif k == "salud":
            out.append("28 NOCHES (HRV, FC reposo, horas): " + "; ".join(f"{r[0][5:]}: {r[1] or '-'}, {r[2] or '-'}, {(r[3] or 0) / 3600:.1f}" for r in c.execute(
                "SELECT date,hrv_last_night_avg,resting_hr,sleep_duration_s FROM daily_metrics WHERE date>=? ORDER BY date", ((t - timedelta(days=28)).isoformat(),))))
        elif k == "entreno":
            for r in c.execute("SELECT activity_id,name,distance_meters/1000.0 km,duration_seconds s,avg_heart_rate hr,lap_splits_json laps,analysis FROM activities WHERE date=?", (v,)).fetchall():
                laps = "; ".join(f"{x.get('intensityType')} {round(x.get('distance') or 0)} m a {mm(1000 / x['averageSpeed'])}{hills.lap_note(x)} FC {round(x.get('averageHR') or 0)}/{round(x.get('maxHR') or 0)}" for x in reino.laps_of(r["laps"]) if x.get("averageSpeed"))
                out.append(f"ENTRENO {v} {r['name']}: {r['km'] or 0:.1f} km, {(r['s'] or 0) / 60:.0f} min, FC {r['hr']}. {hills.text(hills.get(c, r['activity_id']))} Vueltas: {laps[:2500]}\nAnalisis: {(r['analysis'] or 'sin analizar')[:900]}")
        else:
            out.append(f"{n}: no esta en el catalogo")
    return "\n\n".join(out) or "sin datos"
