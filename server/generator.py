"""Boton "Invocar al buho": el coach redacta 1 o 2 semanas en fichas (workout.py), se validan y quedan en borrador.
Nada toca el plan ni el reloj hasta que ATLETA acepta."""
import json
import threading
from datetime import date, datetime, timedelta

from flask import jsonify, request

import athlete
import coach
import config
import planner
import reino
import store
import workout

SKILL = config.REFERENCES
KNOW = config.KNOWLEDGE
SCHEMA = """CREATE TABLE IF NOT EXISTS plan_drafts (
  id INTEGER PRIMARY KEY AUTOINCREMENT, start TEXT NOT NULL, end TEXT NOT NULL, note TEXT,
  status TEXT NOT NULL,                    -- thinking | ready | applying | applied | rejected | error
  summary TEXT, items_json TEXT, garmin TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS comic_notes (week TEXT PRIMARY KEY, note TEXT NOT NULL);"""
DOW = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
START_LOCK = threading.Lock()

RULES = """Eres el coach de running de ATLETA (""" + config.goal_line() + """). Escribe su entreno, dia a dia, para las fechas pedidas.
Parte de lo que ha hecho de verdad estas semanas, de como esta recuperando y de la base de conocimiento de abajo. Si habia un plan previo en esas fechas, mejoralo solo donde los datos lo pidan.

REGLAS DURAS (si las incumples se rechaza):
1. EXACTAMENTE una entrada por cada fecha de DIAS A ESCRIBIR, y ninguna otra. Las FIJAS no se tocan ni se repiten.
2. Dias bloqueados: kind rest.
3. Una calidad (threshold, vo2max, race_pace, test, race) por semana de lunes a domingo; una segunda solo si TOPES la permite, o como activacion 4 dias o mas antes de un test o carrera. Calidad y long separados al menos 2 dias.
4. gym_lower nunca el mismo dia ni el anterior a calidad o long.
5. Al menos un descanso por semana.
6. La tirada mas larga no pasa de LIMITE TIRADA. Los km de cada semana no pasan de LIMITE SEMANA.
7. Tras un vuelo largo, ninguna calidad en 3 dias.
8. Si CARRERA SIMULADA dice que toca, incluyela segun el metodo (es la calidad de esa semana) y cuentasela en el summary. Si no la pones, di por que en el summary. Si no toca, no la pongas.
"""
OUT = """
Responde SOLO con JSON: {"summary":"3 frases como maximo, hablando a ATLETA de tu, castellano de España, sin guiones largos: que buscan estas semanas y que vigilar",
"days":{"YYYY-MM-DD":"suave 9 +6r | nota"}}"""


def init():
    with store.conn() as c:
        c.executescript(SCHEMA)
        c.execute("UPDATE plan_drafts SET status='error',summary='Se cortó a medias. Invócalo otra vez.' WHERE status='thinking'")
        c.execute("UPDATE plan_drafts SET status='ready' WHERE status='applying'")


def monday(d):
    return d - timedelta(days=d.weekday())


def is_fixed(r):
    return r["kind"] in ("test", "race") or r["title"].startswith("Vuelo") or r["status"] == "done"


def default_start(c):
    """Primer dia sin plan si se acaba antes del lunes; si no, el lunes que viene."""
    today = date.today()
    nxt = monday(today) + timedelta(days=7)
    last = c.execute("SELECT MAX(date) FROM plan_sessions WHERE status!='skipped'").fetchone()[0]
    gap = date.fromisoformat(last) + timedelta(days=1) if last else today
    return max(gap, today) if gap < nxt else nxt


def limits(c, start):
    """Tope de tirada y de semana, con lo corrido en los 30 dias previos y lo ya planeado hasta entonces."""
    a, t = (start - timedelta(days=30)).isoformat(), date.today().isoformat()
    runs = [(r[0], r[1]) for r in c.execute("SELECT date,distance_meters/1000.0 FROM activities WHERE activity_type='running' AND date>=? AND date<?", (a, start.isoformat()))]
    runs += [(r[0], r[1]) for r in c.execute("SELECT date,km_target FROM plan_sessions WHERE km_target IS NOT NULL AND status!='skipped' AND kind NOT LIKE 'gym%' AND date>=? AND date>=? AND date<?", (t, a, start.isoformat()))
             if r[0] > t or not any(x[0] == t for x in runs)]
    weeks = {}
    for d, km in runs:
        k = monday(date.fromisoformat(d))
        weeks[k] = weeks.get(k, 0) + km
    return round(max(max((k for _, k in runs), default=0) * 1.1, 8), 1), round(max(max(weeks.values(), default=0) * 1.15, 25))


def check(c, start, end, days):
    """Valida la propuesta entera contra el plan real. Devuelve (ops, filas, errores)."""
    errs, items, seen = [], [], set()
    old = [dict(r) for r in c.execute("SELECT * FROM plan_sessions WHERE date BETWEEN ? AND ? AND status!='skipped'", (start.isoformat(), end.isoformat()))]
    fixed = {r["date"] for r in old if is_fixed(r)}
    days = [{"date": d, "spec": s} for d, s in days.items()] if isinstance(days, dict) else days
    want = {(start + timedelta(days=i)).isoformat() for i in range((end - start).days + 1)} - fixed
    for x in days if isinstance(days, list) else []:
        d = x.get("date") if isinstance(x, dict) else None
        if d not in want or d in seen:
            errs.append(f"fecha sobrante o repetida: {d}")
            continue
        seen.add(d)
        try:
            spec = workout.parse(x["spec"]) if isinstance(x.get("spec"), str) else x.get("spec")
            items.append({"date": d, "spec": spec, **workout.build(spec)})
        except (ValueError, TypeError, AttributeError) as e:
            errs.append(f"{d}: {e}")
    if want - seen:
        errs.append("faltan fechas: " + ", ".join(sorted(want - seen)))
    ops = [{"op": "skip", "id": r["id"], "reason": "sustituida por semanas nuevas"} for r in old if r["date"] not in fixed]
    ops += [{"op": "add", "date": i["date"], "spec": i["spec"]} for i in items]
    if errs:
        return ops, items, errs
    _, touched, e2 = planner.simulate(c, ops)
    _, _, before = planner.simulate(c, [])
    errs += [e for e in e2 if e not in before]  # un choque previo ajeno a estas fechas no bloquea
    top_long, top_week = limits(c, start)
    wk, rest = {}, set()
    for i in items + [r for r in old if r["date"] in fixed]:
        k = monday(date.fromisoformat(i["date"]))
        wk[k] = wk.get(k, 0) + (i["km_target"] or 0)
        rest |= {k} if i["kind"] == "rest" else set()
        if i["kind"] in ("easy", "aerobic", "long") and (i["km_target"] or 0) > top_long:
            errs.append(f"{i['date']}: {i['km_target']} km supera la tirada máxima de {top_long}")
    for k, km in wk.items():
        full = k >= start and k + timedelta(days=6) <= end
        if km > top_week:
            errs.append(f"semana del {k}: {km:g} km supera el tope de {top_week}")
        if full and k not in rest:
            errs.append(f"semana del {k}: falta un descanso")
    hits = athlete.all_out(c)
    for i in items:
        if (i["spec"] or {}).get("sim") is True:
            d = date.fromisoformat(i["date"])
            near = [h for h in hits + [date.fromisoformat(x["date"]) for x in items if x is not i and x["kind"] in ("test", "race")]
                    if abs((h - d).days) < athlete.SIM_GAP and (h.isoformat() in fixed or not start <= h <= end)]
            near += [x for x in items if x is not i and x["kind"] in ("test", "race")]
            if near:
                errs.append(f"{i['date']}: carrera simulada a menos de {athlete.SIM_GAP} dias de otro test o carrera")
    flights = [date.fromisoformat(r[0]) for r in c.execute("SELECT date FROM plan_sessions WHERE title LIKE 'Vuelo a %' AND status!='skipped'")]
    for i in items:
        if i["kind"] in workout.QUALITY and any(0 <= (date.fromisoformat(i["date"]) - f).days <= 3 for f in flights):
            errs.append(f"{i['date']}: calidad demasiado cerca del vuelo")
    return ops, items, errs


def fixed():
    know = "\n\n".join(f"## {p.stem}\n{coach.read(p, 7000)}" for p in [SKILL / "coaching_method.md", SKILL / "session_library.md", *(KNOW / f"{n}.md" for n in ("load_and_injury", "periodization_and_monitoring", "taper_travel_alcohol", "strength_without_gym"))])
    return f"{RULES}\n{workout.SPEC_DOC}\n{OUT}\n\nBASE DE CONOCIMIENTO:\n{know}"


def prompt_for(c, start, end, note):
    lng, wkm = limits(c, start)
    old = c.execute("SELECT * FROM plan_sessions WHERE date BETWEEN ? AND ? AND status!='skipped' ORDER BY date", (start.isoformat(), end.isoformat())).fetchall()
    fixed = [r for r in old if is_fixed(r)]
    fd = {r["date"] for r in fixed}
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    return ("DIAS A ESCRIBIR: " + ", ".join(f"{d.isoformat()} ({DOW[d.weekday()]})" for d in days if d.isoformat() not in fd)
            + "\nFIJAS: " + ("; ".join(f"{r['date']} {r['title']}" for r in fixed) or "ninguna") + f"\nLIMITE TIRADA: {lng} km\nLIMITE SEMANA: {wkm} km\nCARRERA SIMULADA: {athlete.sim_line(c, start, end)}\n"
            + (f"PETICION DE ATLETA: {note}\n" if note else "") + f"\nNOTAS DEL COACH:\n{coach.lean(coach.read(coach.CTX + '/coach_notes.md'))}\n\n{coach.full_context()}\n\nPLAN ACTUAL DE ESAS FECHAS:\n" + "\n".join(athlete.plan_lines(c, start, end, True)))


def work(did):
    try:
        with store.conn() as c:
            d = dict(c.execute("SELECT * FROM plan_drafts WHERE id=?", (did,)).fetchone())
            a, b = date.fromisoformat(d["start"]), date.fromisoformat(d["end"])
        with store.conn() as c:
            prompt = prompt_for(c, a, b, d["note"])
        errs = []
        for _ in range(3):
            out = planner.ask_agent(prompt, fixed(), "buho")
            with store.conn() as c:
                _, items, errs = check(c, a, b, out.get("days"))
            if not errs:
                break
            planner.log(f"borrador {did} rechazado: {errs}")
            prompt += "\n\nTU PROPUESTA ANTERIOR:\n" + json.dumps(out, ensure_ascii=False) + "\nRECHAZADA POR:\n- " + "\n- ".join(errs) + "\nCorrige eso y devuelve el JSON completo."
        with store.conn() as c:
            c.execute("UPDATE plan_drafts SET status=?,summary=?,items_json=? WHERE id=? AND status='thinking'",
                      ("error", "El búho no ha dado con un plan que cumpla las reglas. Prueba otra vez o pídeselo en el chat.", None, did) if errs
                      else ("ready", " ".join(str(out.get("summary") or "").split())[:900] or "Plan listo.", json.dumps(items, ensure_ascii=False), did))
    except Exception as e:  # noqa: BLE001
        planner.log(f"borrador {did} error: {e!r}")
        with store.conn() as c:
            c.execute("UPDATE plan_drafts SET status='error',summary='El búho no ha podido venir. Prueba otra vez en un rato.' WHERE id=? AND status='thinking'", (did,))


def view(r):
    if not r:
        return None
    d = dict(r)
    items = json.loads(d.pop("items_json") or "[]")
    for i in items:
        i["level"] = reino.difficulty(i["kind"], i["min_target"], i["steps"])
        i["tier"] = reino.tier(i["level"])
        i.pop("spec", None)
    return d | {"items": items}


@reino.bp.get("/draft")
def draft_get():
    with store.conn() as c:
        r = c.execute("SELECT * FROM plan_drafts WHERE status IN ('thinking','ready','applying','error') ORDER BY id DESC LIMIT 1").fetchone()
        newer = r and c.execute("SELECT 1 FROM plan_drafts WHERE id>?", (r["id"],)).fetchone()
        last = c.execute("SELECT MAX(date) FROM plan_sessions WHERE status!='skipped'").fetchone()[0]
        return jsonify(draft=None if newer else view(r), next_start=default_start(c).isoformat(), plan_until=last)


@reino.bp.post("/draft")
def draft_new():
    b = request.get_json(force=True, silent=True) or {}
    weeks = b.get("weeks", 1)
    if weeks not in (1, 2):
        return jsonify(error="Elige una o dos semanas"), 400
    with START_LOCK, store.conn() as c:
        if c.execute("SELECT 1 FROM plan_drafts WHERE status IN ('thinking','applying')").fetchone():
            return jsonify(error="El búho ya está en ello"), 409
        try:
            a = date.fromisoformat(b["start"]) if b.get("start") else default_start(c)
        except (ValueError, TypeError):
            return jsonify(error="Fecha no válida"), 400
        z = monday(a) + timedelta(days=7 * weeks - 1)
        if a < date.today() or (z - date.today()).days > planner.HORIZON_DAYS:
            return jsonify(error="El búho solo ve hasta diez semanas por delante"), 400
        c.execute("UPDATE plan_drafts SET status='rejected' WHERE status IN ('ready','error')")
        did = c.execute("INSERT INTO plan_drafts(start,end,note,status,created_at) VALUES(?,?,?,'thinking',?)",
                        (a.isoformat(), z.isoformat(), workout._txt(b.get("note")), datetime.now().isoformat(timespec="seconds"))).lastrowid
    threading.Thread(target=work, args=(did,), daemon=True).start()
    return jsonify(id=did, status="thinking")


@reino.bp.post("/draft/<int:did>/reject")
def draft_reject(did):
    with store.conn() as c:
        n = c.execute("UPDATE plan_drafts SET status='rejected' WHERE id=? AND status IN ('ready','error')", (did,)).rowcount
    return jsonify(ok=True) if n else (jsonify(error="Ese borrador ya no está"), 404)


@reino.bp.post("/draft/<int:did>/accept")
def draft_accept(did):
    """Vuelve a validar (el plan pudo cambiar), escribe y manda al reloj lo de los proximos 14 dias."""
    if not planner.PLAN_LOCK.acquire(timeout=5):
        return jsonify(error="Hay otro cambio del plan en marcha. Prueba en un minuto."), 409
    try:
        with store.conn() as c:
            r = c.execute("SELECT * FROM plan_drafts WHERE id=? AND status='ready'", (did,)).fetchone()
            if not r:
                return jsonify(error="Ese borrador ya no está"), 404
            ops, _, errs = check(c, date.fromisoformat(r["start"]), date.fromisoformat(r["end"]), json.loads(r["items_json"]))
            if errs:
                return jsonify(error="El plan ha cambiado desde que lo escribió. Invócalo otra vez."), 409
            rows, touched, _ = planner.simulate(c, ops)
            sync = planner.apply(c, rows, touched)
            c.execute("UPDATE plan_drafts SET status='applied' WHERE id=?", (did,))
            c.execute("INSERT INTO plan_changelog(at,source,summary) VALUES(datetime('now'),?,?)", (f"borrador {did}", r["summary"]))
    finally:
        planner.PLAN_LOCK.release()

    def push():
        notes = planner.garmin_sync(sync)
        sent, errors = SEND(r["start"], r["end"])
        with store.conn() as c:
            c.execute("UPDATE plan_drafts SET garmin=? WHERE id=?", (f"{sent} enviados" + (f", {errors + len(notes)} con error" if errors or notes else ""), did))
    threading.Thread(target=push, daemon=True).start()
    return jsonify(ok=True)


SEND = None  # lo pone server.py: (desde, hasta) -> (enviados, errores)
