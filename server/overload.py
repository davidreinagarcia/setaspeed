"""Cuando un entreno sale mucho mas duro de lo previsto: lo detecta el codigo y el coach recorta lo justo de los dias siguientes.

Si hay un test o carrera a la vuelta de la esquina y el exceso es enorme, el coach no lo toca: deja una propuesta que ATLETA aprueba en la app.
Dos momentos: al llegar el entreno (exceso claro) y a la mañana siguiente (exceso menor, pero el cuerpo lo ha acusado). Una vez por dia y momento.
Aqui solo se puede aflojar: guard() rechaza cualquier propuesta que sume km, minutos o calidad.
"""
import json
import re
import statistics as st
import threading
from datetime import date, timedelta

from flask import Blueprint, jsonify, request

import athlete
import coach
import config
import hills
import party
import planner
import reino
import store
import workout

bp = Blueprint("overload", __name__, url_prefix="/api/entreno/reino/overload")
RATE = {"easy": 2.0, "aerobic": 2.0, "long": 1.8, "threshold": 3.5, "race_pace": 3.9, "vo2max": 4.4}  # carga Garmin por minuto, de sus entrenos de oct a dic de 2026
UNPLANNED = 60          # carga que absorbe sin mas un dia sin carrera prevista
TRIGGER, WATCH = 3, 2   # puntos: actuar ya / mirar como amanece
DAYS, MAX_TOUCHED = 8, 4
HUGE, NEAR = 5, 2       # propuesta sobre un test: puntos (o TRIGGER con el cuerpo tocado) y dias que faltan como mucho
QUIET = 21              # dias sin otra propuesta despues de una
ROOM = 10               # hasta cuantos dias despues se puede llevar el test
LOCK = threading.Lock()


def init():
    with store.conn() as c:
        c.execute("CREATE TABLE IF NOT EXISTS overloads(date TEXT, stage TEXT, score INTEGER, reasons TEXT, status TEXT, at TEXT, PRIMARY KEY(date,stage))")
        c.execute("CREATE TABLE IF NOT EXISTS proposals(id INTEGER PRIMARY KEY, day TEXT, session_id INTEGER, session_date TEXT, title TEXT, why TEXT, text TEXT, "
                  "ops TEXT, changes TEXT, status TEXT DEFAULT 'pending', at TEXT, decided_at TEXT)")


def assess(c, day):
    """(puntos, motivos) de lo corrido ese dia frente a lo previsto. Tests y carreras no cuentan: ahi se va a tope."""
    acts = c.execute("SELECT activity_id,distance_meters/1000.0 km,avg_heart_rate hr,training_load tl,lap_splits_json laps FROM activities "
                     "WHERE date=? AND activity_type LIKE '%running%' ORDER BY training_load DESC", (day,)).fetchall()
    if not acts:
        return 0, []
    plan = c.execute("SELECT * FROM plan_sessions WHERE date=? AND status!='skipped' AND kind NOT LIKE 'gym%' AND kind!='rest'", (day,)).fetchall()
    if any(p["kind"] in ("test", "race") for p in plan):
        return 0, []
    a, pts, why = acts[0], 0, []
    load, km = sum(x["tl"] or 0 for x in acts), sum(x["km"] or 0 for x in acts)
    want = sum((p["min_target"] or 40) * RATE.get(p["kind"], 2.0) for p in plan) or UNPLANNED
    over = load - want
    n = 2 if over >= 60 and load >= 1.5 * want else 1 if over >= 40 and load >= 1.3 * want else 0
    if n:
        pts += n
        why.append(f"carga {load:.0f} cuando " + (f"lo previsto rondaba {want:.0f}" if plan else "ese dia no habia carrera prevista"))
    goal_km = sum(p["km_target"] or 0 for p in plan)
    if goal_km and km >= 1.3 * goal_km and km - goal_km >= 3:
        pts += 1
        why.append(f"{km:.1f} km en vez de {goal_km:g}")
    q = next((p for p in plan if p["kind"] in workout.QUALITY), None)
    if not q:
        hr = hills.fair(a["hr"], hills.get(c, a["activity_id"]))
        if hr and hr >= reino.EASY_HR_MAX + 5:
            pts += 2 if hr >= reino.EASY_HR_MAX + 10 else 1
            why.append(f"pulso medio {hr:.0f}{' ya descontadas las cuestas' if hr < a['hr'] else ''}, y el tope de un suave es {reino.EASY_HR_MAX}")
        return pts, why
    steps = json.loads(q["steps_json"]) if q["steps_json"] else workout.infer(q["kind"], q["title"])
    goals = [s for s in reino.flat_steps(steps, q["kind"]) if s["hard"] and s["pace"]]
    reps = [x for x in reino.laps_of(a["laps"]) if x.get("intensityType") in ("ACTIVE", "INTERVAL") and (x.get("averageSpeed") or 0) > 0 and (x.get("duration") or 0) >= 60]
    if goals and len(goals) == len(reps):
        fast = [max(0, s["pace"][0] - hills.near(x, *s["pace"])) for s, x in zip(goals, reps)]
        if st.mean(fast) >= 8:
            pts += 1
            why.append(f"series de media {st.mean(fast):.0f} s/km mas rapidas que el limite pedido")
        if max(fast) >= 20:
            pts += 1
            why.append(f"una serie {max(fast):.0f} s/km por encima de lo pedido")
    cap = re.search(r"pasar de (\d{3})", q["description"] or "")
    top = max([x.get("maxHR") or 0 for x in reps], default=0)
    if (cap or q["kind"] == "threshold") and top >= (int(cap[1]) if cap else reino.LT_HR) + 12:
        pts += 1
        why.append(f"pulso hasta {top:.0f} con tope de {cap[1] if cap else reino.LT_HR}")
    return pts, why


def body(c):
    """Señales de que el cuerpo lo ha acusado, solo con la noche de hoy ya cerrada."""
    t = date.today()
    rows = c.execute("SELECT date,hrv_last_night_avg h,resting_hr r,sleep_duration_s s FROM daily_metrics WHERE date>=? ORDER BY date", ((t - timedelta(days=60)).isoformat(),)).fetchall()
    if not rows or rows[-1]["date"] != t.isoformat() or not rows[-1]["s"]:
        return []
    off = party.mornings(c)
    if t.isoformat() in off:  # resaca: el protocolo de fiesta ya ha aflojado estos dias
        return []
    rows = [x for x in rows if x["date"] not in off]
    now, old, out = rows[-1], rows[:-1], []
    h = [x["h"] for x in old if x["h"]]
    if now["h"] and len(h) >= 20 and now["h"] < st.mean(h) - st.stdev(h):
        out.append(f"HRV de esta noche {now['h']:.0f}, su normal {st.mean(h):.0f}")
    r = [x["r"] for x in old[-28:] if x["r"]]
    if now["r"] and len(r) >= 10 and now["r"] >= st.median(r) + 5:
        out.append(f"pulso en reposo {now['r']}, su normal {st.median(r):.0f}")
    return out


def _sum(rows, a, b):
    """(km, minutos, sesiones de calidad, minutos fuertes) activos entre dos fechas."""
    km = mins = q = hard = 0
    for r in rows:
        if r["status"] in ("skipped", "done") or r["kind"] == "rest" or not a <= r["date"] <= b:
            continue
        km, mins, q = km + (r["km_target"] or 0), mins + (r["min_target"] or 0), q + (r["kind"] in workout.QUALITY)
        if r["kind"] in workout.QUALITY:
            steps = json.loads(r["steps_json"]) if r.get("steps_json") else workout.infer(r["kind"], r["title"])
            hard += sum(s["sec"] for s in reino.flat_steps(steps, r["kind"]) if s["hard"]) / 60
    return km, mins, q, hard


def guard(c, rows, touched, out, free=None):
    """Lo justo y solo hacia abajo. free: id del test que el coach si puede retrasar."""
    before = {r["id"]: dict(r) for r in c.execute("SELECT * FROM plan_sessions WHERE date>=?", (date.today().isoformat(),))}
    a, b = date.today().isoformat(), (date.today() + timedelta(days=DAYS)).isoformat()
    errs, days = [], set()
    for i in touched:
        o, n = before.get(i), rows[i]
        for r in filter(None, (o, n)):
            if r["kind"] != "rest" and i != free and not a <= r["date"] <= b:
                errs.append(f"'{r['title']}' ({r['date']}) queda fuera de los proximos {DAYS} dias: no la toques")
            if r["kind"] in ("test", "race") and i != free or r["title"].startswith("Vuelo"):
                errs.append(f"'{r['title']}' no se toca aqui")
            if r["kind"] != "rest":
                days.add(r["date"])
    if free in touched and rows[free]["status"] != "skipped" and not before[free]["date"] <= rows[free]["date"] <= (date.fromisoformat(before[free]["date"]) + timedelta(days=ROOM)).isoformat():
        errs.append(f"'{before[free]['title']}' solo se puede retrasar, y {ROOM} dias como mucho")
    if len(days) > MAX_TOUCHED + 2 * (free in touched):
        errs.append(f"tocas {len(days)} dias: cambia {MAX_TOUCHED} como mucho, solo lo imprescindible")
    if any(x.get("op") == "update" and not x.get("spec") and before.get(x.get("id"), {}).get("kind") in workout.QUALITY for x in out.get("ops") or []):
        errs.append("una sesion de calidad no se retoca con update sin spec (el reloj no se enteraria)")
    was, now = _sum(before.values(), a, b), _sum(rows.values(), a, b)
    for x, y, what in zip(was, now, ("km", "minutos", "sesiones de calidad", "minutos fuertes")):
        if y > x + 0.5:
            errs.append(f"el reajuste sube {what} de {x:.0f} a {y:.0f}: aqui solo se puede aflojar")
    return list(dict.fromkeys(errs))


EVENT = """AVISO DEL ANALIZADOR (esto no lo ha escrito ATLETA; le hablas tu primero):
{what}
Lo que ha saltado: {why}.
{laps}{body}
TU TAREA: decide si hay que reajustar los proximos dias para el estado en que se ha quedado, y hazlo con lo MINIMO.
- El estimulo de ese dia ya esta hecho y no se borra: lo que toca es absorberlo. Mira que sesion exigente viene, cuantas horas quedan hasta ella y como esta recuperando.
- Orden: primero suaviza o acorta lo de las proximas 48 h; si la siguiente calidad o tirada cae antes de que este recuperado, retrasala uno o dos dias si cabe, o hazla mas corta. Quitarla del todo, lo ultimo.
- Si el plan ya deja margen de sobra (descanso o suave corto antes de lo proximo exigente), deja ops vacio y dilo. No cambies por cambiar ni como castigo.
- Con varias palizas seguidas, retrasar la calidad un dia no basta: lo normal es que esa semana ya no lleve nada fuerte.
- Lo que digas y lo que ponga el plan tienen que ser lo mismo (el reloj solo ve el plan): si una sesion va sin rectas o mas corta, cambia su linea.
- Solo puedes aflojar: ni mas km, ni mas minutos, ni mas calidad que ahora. Solo los proximos {days} dias y {n} dias tocados como mucho. Tests, carreras y vuelos, intactos (salvo lo que ponga en ADEMAS). Sin override.
- Lo que ATLETA haya decidido hacer o este en la LIBRETA manda: no le quites un plan suyo; si te preocupa, haz esa sesion mas corta o mas suave.
RESPUESTA: entre 50 y 110 palabras. Que se paso y por que importa, con uno o dos numeros; que has cambiado y por que basta con eso; que vigilar antes de la proxima exigente. Si has cambiado algo, acaba diciendo que si lo quiere como estaba te lo diga.
Si se paso sin hacerte caso, picate al principio con tu VOZ (mood "enfado" si cambias algo); si hay dolor o señales malas del cuerpo, cero broma. No felicites por ir mas rapido de lo pedido."""


def key_event(c, score, signs):
    """El test o carrera al que afecta, o None. Con FECHA FIJA es exigente a proposito (es una propuesta a ATLETA y tiene que salir pocas veces); sin fecha, basta una paliza clara."""
    import estado
    t = date.today()
    ev = c.execute("SELECT * FROM plan_sessions WHERE kind IN ('test','race') AND status NOT IN ('skipped','done') AND date>=? AND date<=? ORDER BY date LIMIT 1",
                   (t.isoformat(), (t + timedelta(days=NEAR)).isoformat())).fetchone()
    if not ev or score < TRIGGER and not signs:
        return None
    if ev["date"] not in estado.fijas():
        return ev
    if score < HUGE and not (score >= TRIGGER and signs):
        return None
    return None if c.execute("SELECT 1 FROM proposals WHERE at>=datetime('now',?)", (f"-{QUIET} days",)).fetchone() else ev


MOVE = """
ADEMAS: '{title}' (id {id}, {day}) esta demasiado cerca y no tiene fecha comprometida. Si de verdad llegaria mal, retrasalo tu en "ops" entre 2 y {room} dias (hasta el {last}) con descanso o suave en su sitio, y cuentaselo como hecho, sin preguntarle. Si llega bien con lo ya aflojado, dejalo."""

PROPOSE = """
ADEMAS: '{title}' (id {id}, {day}) esta demasiado cerca. En "ops" no puedes tocarlo, pero puedes PROPONER un cambio que ATLETA aprueba o rechaza en la app.
- Añade al JSON "proposal": {{"text": "...", "ops": [...]}} solo si de verdad llegaria mal y el resultado no valdria. Si llega bien con lo que ya has aflojado, "proposal": null. En la duda, null.
- Lo normal es retrasarlo (move) entre 2 y {room} dias, dejando descanso o suave en su sitio y colocando lo que choque. Como mucho hasta el {last}. Vuelos y otras competiciones, intactos.
- El text: 30 a 60 palabras, que ha pasado, por que ese dia no saldria bien y que ganas con el cambio. Sin broma y sin meter prisa: decide el.
- En "reply" di en una frase que le has dejado una propuesta en la app, sin contarla como hecha."""


def check_proposal(c, ev, out):
    """(propuesta lista para guardar o None, errores). Se valida encima de lo que el coach ya aplica en la misma respuesta."""
    p = out.get("proposal")
    if not p:
        return None, []
    if not isinstance(p, dict) or not str(p.get("text") or "").strip() or not isinstance(p.get("ops"), list) or not p["ops"]:
        return None, ["proposal necesita text y ops, o null"]
    rows, touched, errs = coach.judge(c, {"ops": (out.get("ops") or []) + p["ops"]})
    alone, mine, bad = planner.simulate(c, p["ops"])
    before = {r["id"]: dict(r) for r in c.execute("SELECT * FROM plan_sessions")}
    last = (date.fromisoformat(ev["date"]) + timedelta(days=ROOM)).isoformat()
    errs = [f"proposal: {e}" for e in errs]
    if ev["id"] not in mine:
        errs.append(f"proposal: tiene que cambiar '{ev['title']}' (id {ev['id']})")
    for i in mine:
        for r in filter(None, (before.get(i), alone[i])):
            if i != ev["id"] and (r["kind"] in ("test", "race") or r["title"].startswith("Vuelo")):
                errs.append(f"proposal: '{r['title']}' no se toca")
            if r["kind"] != "rest" and r["date"] > last:
                errs.append(f"proposal: '{r['title']}' cae despues del {last}")
    a = date.today().isoformat()
    was, now = _sum(before.values(), a, last), _sum(rows.values(), a, last)
    if now[2] > was[2] or now[0] > was[0] + 0.5:
        errs.append("proposal: no puede sumar km ni sesiones de calidad")
    if errs:
        return None, list(dict.fromkeys(errs))
    return {"text": p["text"].strip(), "ops": p["ops"], "changes": coach.what_changed(before, alone, mine)}, []


def pending(c):
    """La propuesta que espera respuesta. Caduca al pasar el dia o si el plan ya ha cambiado por otro lado."""
    r = c.execute("SELECT * FROM proposals WHERE status='pending' ORDER BY id DESC LIMIT 1").fetchone()
    if not r:
        return None
    s = c.execute("SELECT * FROM plan_sessions WHERE id=?", (r["session_id"],)).fetchone()
    ok = s and s["date"] == r["session_date"] >= date.today().isoformat() and s["status"] not in ("skipped", "done")
    if not ok or coach.judge(c, {"ops": json.loads(r["ops"])})[2]:
        c.execute("UPDATE proposals SET status='expired',decided_at=datetime('now') WHERE id=?", (r["id"],))
        return None
    return r


@bp.get("/proposal")
def proposal():
    with store.conn() as c:
        r = pending(c)
        act = r and c.execute("SELECT activity_id FROM activities WHERE date=? AND activity_type LIKE '%running%' ORDER BY training_load DESC", (r["day"],)).fetchone()
    return jsonify(proposal=r and {"id": r["id"], "day": r["day"], "date": r["session_date"], "title": r["title"], "why": r["why"], "text": r["text"],
                                   "changes": json.loads(r["changes"]), "activity": act and str(act[0])})


@bp.post("/proposal/<int:pid>/<what>")
def decide(pid, what):
    if what not in ("accept", "reject"):
        return jsonify(error="No existe"), 404
    if not request.is_json:
        return jsonify(error="Falta el JSON"), 415
    with planner.PLAN_LOCK:
        with store.conn() as c:
            r = pending(c)
            if not r or r["id"] != pid:
                return jsonify(error="Esta propuesta ya no vale: el plan ha cambiado. Háblalo con el coach."), 409
            changes, sync, days = [], [], []
            if what == "accept":
                before = {x["id"]: dict(x) for x in c.execute("SELECT * FROM plan_sessions")}
                rows, touched, _ = coach.judge(c, {"ops": json.loads(r["ops"])})
                changes = coach.what_changed(before, rows, touched)
                sync = planner.apply(c, rows, touched)
                days = sorted({rows[i]["date"] for i in touched if rows[i]["status"] != "skipped"})
                c.execute("INSERT INTO plan_changelog(at,source,summary) VALUES(datetime('now'),'propuesta',?)", (f"{r['title']}: aprobado por ATLETA. ops={r['ops']}"[:1500],))
            c.execute("UPDATE proposals SET status=?,decided_at=datetime('now') WHERE id=?", ("accepted" if changes else "rejected", pid))
        bad = len(planner.garmin_sync(sync))
        for d in days:
            bad += coach.SEND(d, d)[1] if coach.SEND else 0
    if bad:
        changes.append("El reloj no se ha enterado de todo. Vuelve a enviarlo más tarde.")
    coach.say("coach", f"Aprobado: **{r['title']}** cambia. Si te arrepientes, dímelo y lo dejo como estaba." if changes else
              f"Entendido, **{r['title']}** se queda como está. Mandas tú: duerme bien y calienta largo.", changes)
    return jsonify(ok=True, changes=changes, watch_ok=not bad)


def adjust(day, stage, score, why, signs):
    with store.conn() as c:
        rows = c.execute("SELECT activity_id,name,date,distance_meters/1000.0 km,duration_seconds s,avg_heart_rate hr,max_heart_rate mx,training_load tl,lap_splits_json laps FROM activities "
                         "WHERE date=? AND activity_type LIKE '%running%' ORDER BY training_load DESC", (day,)).fetchall()
        plan = [f"{r['title']}" + (f", {r['km_target']:g} km" if r["km_target"] else "") for r in c.execute("SELECT * FROM plan_sessions WHERE date=? AND status!='skipped'", (day,))]
        q = athlete.quality_done(c, rows[0])
        ev = key_event(c, score, signs)
        ev = ev and dict(ev)
    when = "hoy" if day == date.today().isoformat() else "ayer"
    what = f"El entreno de {when} ({athlete.day(day)}) ha salido mucho mas duro de lo previsto. Previsto: {'; '.join(plan) or 'nada'}. Hecho: " + "; ".join(
        f"{r['km']:.1f} km en {(r['s'] or 0) / 60:.0f} min, pulso medio {r['hr']} y maximo {r['mx']}, carga {r['tl'] or 0:.0f}" for r in rows)
    event = EVENT.format(what=what, why="; ".join(why), laps=f"Series: {q}\n" if q else "", days=DAYS, n=MAX_TOUCHED,
                         body="Como ha amanecido: " + "; ".join(signs) + ".\n" if signs else "")
    with store.conn() as c:  # una paliza suelta no es lo mismo que la tercera de la semana
        prev = [(d.isoformat(), assess(c, d.isoformat())) for d in (date.fromisoformat(day) - timedelta(days=n) for n in range(1, 7))]
    prev = [f"{athlete.day(d)} ({'; '.join(w)})" for d, (n, w) in prev if n >= WATCH]
    if prev:
        event += f"\nY NO ES LA PRIMERA: en los 6 dias anteriores tambien se paso: {' | '.join(prev)}. Cuenta la fatiga sumada, no solo la de {when}."
    import estado
    last, got, pinned = {}, {}, bool(ev and ev["date"] in estado.fijas())
    if ev:
        event += (PROPOSE if pinned else MOVE).format(title=ev["title"], id=ev["id"], day=athlete.day(ev["date"]), room=ROOM, last=(date.fromisoformat(ev["date"]) + timedelta(days=ROOM)).isoformat())

    def limits(c, rows, touched, out):
        last["p"], errs = check_proposal(c, ev, out) if pinned else (None, [])
        return guard(c, rows, touched, out, ev["id"] if ev and not pinned else None) + errs
    text, changes, mood = coach.think(coach.chat_prompt("", coach.history(6), event + (coach.STATUS if stage == "manana" else "")), limits, got, "reajuste")
    coach.keep_status(got)
    if not text:
        return None
    if last.get("p"):
        with store.conn() as c:
            c.execute("INSERT INTO proposals(day,session_id,session_date,title,why,text,ops,changes,at) VALUES(?,?,?,?,?,?,?,?,datetime('now'))",
                      (day, ev["id"], ev["date"], ev["title"], "; ".join(why + signs), last["p"]["text"], json.dumps(last["p"]["ops"]), json.dumps(last["p"]["changes"], ensure_ascii=False)))
    coach.say("coach", text, changes, "" if signs else mood)
    plain = re.sub(r"\*+", "", text)
    if stage == "entreno":  # este texto es tambien el analisis del entreno: no se genera otro
        with store.conn() as c:
            c.execute("UPDATE activities SET analysis=?,analyzed_at=datetime('now') WHERE activity_id=? AND analysis IS NULL", (plain, rows[0]["activity_id"]))
    return plain + ("\n\nPlan actualizado:\n" + "\n".join("- " + x for x in changes) if changes else "") + (f"\n\n{ev['title']}, propuesta por decidir: {config.PUBLIC_URL}" if last.get("p") else "")


def run(stage):
    """stage 'entreno' (acaba de llegar) o 'manana'. Devuelve {text, date} con lo que se ha escrito en el chat, o None si no hacia falta nada."""
    t = date.today()
    with LOCK:
        if stage == "manana":
            athlete.refresh()
        for day in ([t] if stage == "entreno" else []) + [t - timedelta(days=1)]:
            d = day.isoformat()
            with store.conn() as c:
                done = {r["stage"]: r["status"] for r in c.execute("SELECT stage,status FROM overloads WHERE date=?", (d,))}
                score, why = assess(c, d)
                signs = body(c) if stage == "manana" else []
            missed = score >= TRIGGER and done.get("entreno") != "ok"
            if done.get(stage) or not (missed or stage == "manana" and score >= WATCH and signs):
                continue
            planner.log(f"exceso {d} ({stage}): {score} puntos, {why} {signs}")
            text = None
            try:
                text = adjust(d, stage, score, why, signs)
            except Exception as e:  # noqa: BLE001
                planner.log(f"exceso {d} error: {e!r}")
            with store.conn() as c:
                c.execute("INSERT OR REPLACE INTO overloads VALUES(?,?,?,?,?,datetime('now'))", (d, stage, score, "; ".join(why + signs), "ok" if text else "error"))
            return {"text": text, "date": d} if text else None
    return None


@bp.post("/<stage>")
def check(stage):
    if stage not in ("entreno", "manana", "repaso"):
        return jsonify(error="No existe"), 404
    out = run(stage) if stage != "repaso" else None
    if not out and stage != "entreno":  # un solo mensaje por mañana: si ya ha reajustado, el repaso espera a mañana
        import lead
        text = lead.run(force=stage == "repaso")
        out = text and {"text": text, "date": date.today().isoformat()}
    return jsonify(out or {"text": None, "date": None})
