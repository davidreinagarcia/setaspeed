"""Reajuste del plan cuando ATLETA bloquea dias. El agente propone operaciones JSON; este modulo las valida y aplica."""
import json
import re
import sqlite3
import threading
from datetime import date, datetime, timedelta

import agent
import config
import garmin_ops as g
import store
import workout

PLAN_LOCK = threading.Lock()
QUALITY = {"threshold", "vo2max", "race_pace", "test", "race"}
HARD_FOR_LEGS = QUALITY | {"long"}
RUN_KINDS = {"threshold", "vo2max", "race_pace", "aerobic", "easy", "long", "test", "race"}
ALL_KINDS = RUN_KINDS | {"gym_upper", "gym_lower", "rest"}
HORIZON_DAYS = 70

OPS_DOC = """OPS: lista de lineas de texto, una por cambio. ID es el numero del plan:
"ID = suave 7 | nota"   cambia la sesion entera por la de la linea (ver SESION)
"ID > YYYY-MM-DD"   la mueve tal cual
"ID x motivo"   la quita
"+ YYYY-MM-DD umbral 5x1km@4:05-4:10 r90 | nota"   añade una sesion
"""

RULES = """Eres el coach de running de ATLETA (""" + config.goal_line() + """).
ATLETA ha marcado dias en los que NO puede entrenar. Reajusta el plan para que quede coherente.

REGLAS DURAS (si las incumples, tu propuesta se rechaza):
1. Ninguna sesion (carrera, gym o cualquier otra) en un dia bloqueado. Los dias bloqueados de TODOS los bloqueos listados cuentan.
2. Maximo UNA sesion por dia (no dobles carrera y gym el mismo dia). 'rest' no cuenta.
3. El gym de tren inferior (gym_lower) nunca el mismo dia ni el dia anterior a una sesion de calidad (threshold, vo2max, race_pace, test, race) o long run.
4. Solo puedes tocar sesiones con fecha de hoy o posterior que no esten 'done'. Usa solo ids que aparezcan en el plan. Nuevas fechas: hoy o futuro, dentro de los proximos 70 dias.
5. No apiles: una calidad por semana de lunes a domingo (dos solo con cuatro semanas seguidas de """ + str(config.SECOND_QUALITY_KM) + """ km, o una activacion 4 dias o mas antes de competir) y nunca dos dias seguidos; calidad y long run separados al menos 2 dias; el domingo se prefiere descanso.

CRITERIOS:
- Una sesion perdida se pierde: no la recuperes comprimiendo dos sesiones en poco tiempo. Mueve solo lo clave (calidad y long run) si cabe sin romper las reglas; si no cabe, quitala.
- Prioridad si hay que elegir: 1) calidad de la semana, 2) long run, 3) rodajes, 4) gym.
- Enfermedad: no hagas calidad hasta 2 dias despues de volver; el primer dia de vuelta, rodaje suave y corto (30 a 40 min, FC """ + f"{config.EASY_LO} a {config.EASY_HI - 5}" + """). Si fueron 4 o mas dias, la semana de vuelta sin calidad y repite despues la ultima sesion de calidad en version mas suave.
- Lesion: ninguna carrera hasta que el bloqueo termine; al volver, mismo criterio que enfermedad. Sustituye gym solo si no afecta a la zona lesionada.
- Viaje: si es corto (1 a 3 dias) intenta mover la calidad a un dia libre cercano; el gym puede omitirse. Si el viaje cae justo antes de una sesion de calidad, no la hagas al volver con jet lag: dale un dia de margen.
- Trabajo, examenes u otro: aplica sentido comun con las mismas reglas.
- Si el bloqueo es de 5 dias o mas, rebaja un 15% el volumen de las rodajes de la semana de vuelta.

TONO DEL SUMMARY: si el motivo es viaje, trabajo u otro, eres un buho grunon: una frase corta y graciosa de protesta porque te descolocan el plan y despues cedes siempre y lo explicas. Con enfermedad o lesion, nada de bromas ni quejas: cercano y serio.

FORMATO DE SALIDA: responde SOLO con un objeto JSON, sin texto antes ni despues, sin markdown:
{"summary": "2 a 4 frases en castellano de España, claras, sin guiones largos, explicando que cambias y por que",
 "ops": ["...", "..."]}
""" + OPS_DOC + workout.SPEC_DOC + """
Si no hace falta ningun cambio, ops puede ser [] y lo explicas en summary.
"""


class Rule(str):
    """Regla de entreno incumplida: la voluntad expresa de ATLETA puede pasar por encima. Los demas errores son de formato y nunca pasan."""


def prefs(c):
    try:
        return [dict(r) for r in c.execute("SELECT id,text,at FROM chat_prefs ORDER BY id")]
    except sqlite3.OperationalError:
        return []


def two_quality(c):
    """Una segunda calidad semanal solo con base: cuatro semanas completas seguidas de 35 km o mas."""
    m0 = date.today() - timedelta(days=date.today().weekday())
    try:
        w = [c.execute("SELECT COALESCE(SUM(distance_meters),0)/1000.0 FROM activities WHERE activity_type LIKE '%running%' AND date>=? AND date<?",
                       ((m0 - timedelta(days=7 * i)).isoformat(), (m0 - timedelta(days=7 * i - 7)).isoformat())).fetchone()[0] for i in range(1, 5)]
    except sqlite3.OperationalError:
        return False
    return min(w) >= config.SECOND_QUALITY_KM


def log(m):
    with open(config.LOGS / "entreno.log", "a") as f:
        f.write(f"[{datetime.now().isoformat(timespec='seconds')}] planner: {m}\n")


def blocks_all(c):
    return [dict(r) for r in c.execute("SELECT * FROM blocked_days WHERE status!='removed' ORDER BY start_date")]


def in_block(d, blocks):
    return any(b["start_date"] <= d <= b["end_date"] for b in blocks)


def context(c, block, removed=False):
    today = date.today()
    end = (today + timedelta(days=HORIZON_DAYS)).isoformat()
    sess = c.execute("SELECT id,date,kind,title,km_target,min_target,status FROM plan_sessions WHERE date BETWEEN ? AND ? ORDER BY date,id",
                     (today.isoformat(), end)).fetchall()
    plan = "\n".join(f"id={r['id']} {r['date']} ({['lun','mar','mie','jue','vie','sab','dom'][date.fromisoformat(r['date']).weekday()]}) "
                     f"{r['kind']} | {r['title']} | km={r['km_target']} min={r['min_target']} | {r['status']}" for r in sess)
    bl = "\n".join(f"- {b['start_date']} a {b['end_date']}: {b['reason']}" + (f" ({b['note']})" if b['note'] else "") for b in blocks_all(c))
    acts = c.execute("SELECT date,name,distance_meters,avg_heart_rate,training_load FROM activities WHERE date>=? ORDER BY date",
                     ((today - timedelta(days=14)).isoformat(),)).fetchall()
    rec = "\n".join(f"{a['date']} {a['name']} {round((a['distance_meters'] or 0)/1000,1)} km FC {a['avg_heart_rate']} carga {round(a['training_load'] or 0)}" for a in acts)
    well = c.execute("SELECT date,hrv_last_night_avg h,sleep_score s,resting_hr r,readiness_score q FROM daily_metrics WHERE date>=? ORDER BY date",
                     ((today - timedelta(days=7)).isoformat(),)).fetchall()
    wl = "\n".join(f"{w['date']} HRV {w['h']} sueno {w['s']} FCrep {w['r']} readiness {w['q']}" for w in well)
    if removed:
        head = (f"ATLETA ha QUITADO el bloqueo del {block['start_date']} al {block['end_date']} ({block['reason']}). "
                "Ese rango vuelve a estar libre. Revisa las sesiones omitidas por ese bloqueo y recupera solo las que tengan sentido segun las reglas "
                "(normalmente: devolver calidad y long run a su dia si sigue libre, con > o +; las omitidas no se mueven, se crean con +).")
    else:
        head = (f"Nuevo bloqueo: del {block['start_date']} al {block['end_date']}. Motivo: {block['reason']}."
                + (f" Nota de ATLETA: {block['note']}." if block.get('note') else ""))
    return (f"HOY: {today.isoformat()} ({['lunes','martes','miercoles','jueves','viernes','sabado','domingo'][today.weekday()]})\n\n{head}\n\n"
            f"BLOQUEOS ACTIVOS (incluido el nuevo):\n{bl}\n\nLO QUE ATLETA HA PEDIDO RECORDAR (manda sobre el resto):\n{chr(10).join('- [%s] %s' % (p['id'], p['text']) for p in prefs(c)) or 'nada'}\n\nPLAN ACTUAL (proximos {HORIZON_DAYS} dias):\n{plan}\n\n"
            f"ULTIMOS 14 DIAS:\n{rec}\n\nBIENESTAR ULTIMOS 7 DIAS:\n{wl}\n")


def read_op(o):
    """Linea del agente -> operacion. Lo que no se entiende queda como operacion desconocida y simulate lo rechaza."""
    if not isinstance(o, str):
        return o if isinstance(o, dict) else {"op": repr(o)[:80]}
    s = o.strip()
    if m := re.fullmatch(r"\+\s*(\d{4}-\d\d-\d\d)\s+(.+)", s, re.S):
        return {"op": "add", "date": m[1], "spec": m[2]}
    if m := re.fullmatch(r"(?:id\s*=?\s*)?(\d+)\s*(=|>|x\b)\s*(.*)", s, re.S | re.I):
        i, k, v = int(m[1]), m[2].lower(), m[3].strip()
        if k == "x":
            return {"op": "skip", "id": i, "reason": v}
        if v:
            return {"op": "update", "id": i, "spec": v} if k == "=" else {"op": "move", "id": i, "to": v}
    return {"op": s[:120]}


def ask_agent(prompt, system="", kind="bloqueo"):
    txt = agent.ask(prompt, "Eres un coach de running. Respondes solo con JSON valido.\n\n" + system, kind, 420)
    a, b = txt.find("{"), txt.rfind("}")
    if a < 0 or b < 0:
        raise ValueError("el agente no devolvio JSON: " + txt[:200])
    out = json.loads(txt[a:b + 1])
    if isinstance(out.get("ops"), list):
        out["ops"] = [read_op(o) for o in out["ops"]]
    return out


def simulate(c, ops):
    """Aplica las operaciones sobre una copia en memoria. Devuelve (estado, errores)."""
    today = date.today().isoformat()
    horizon = (date.today() + timedelta(days=HORIZON_DAYS)).isoformat()
    rows = {r["id"]: dict(r) for r in c.execute("SELECT * FROM plan_sessions WHERE date>=? AND date<=?", (today, horizon))}
    errs, touched = [], set()
    nxt = -1
    for op in ops:
        t = op.get("op")
        try:
            if t in ("skip", "move", "update", "scale"):
                r = rows.get(op.get("id"))
                if not r:
                    errs.append(f"id {op.get('id')} no existe en la ventana de planificacion")
                    continue
                if r["status"] == "done":
                    errs.append(f"id {r['id']} ya esta hecho")
                    continue
                touched.add(r["id"])
                if t == "skip":
                    r["status"], r["_skip"] = "skipped", op.get("reason") or ""
                elif t == "move":
                    to = op.get("to", "")
                    date.fromisoformat(to)
                    if not (today <= to <= horizon):
                        errs.append(f"fecha {to} fuera de rango")
                    r["date"] = to
                elif t == "update" and op.get("spec"):  # la linea nueva sustituye a la sesion entera: titulo y pasos no pueden descuadrar
                    b = workout.build(op["spec"])
                    r.update({k: b[k] for k in ("kind", "title", "description", "km_target", "min_target")}, steps_json=json.dumps(b["steps"]) if b["steps"] else None)
                elif t == "update":
                    for k in ("title", "description", "km_target", "min_target"):
                        if k in op:
                            r[k] = op[k]
                else:  # scale
                    f = float(op.get("factor", 1))
                    if not 0.3 <= f <= 1.3 or r["kind"] in QUALITY:
                        errs.append(f"scale no valido para id {r['id']}")
                        continue
                    r["_scale"] = f
                    if r.get("km_target"):
                        r["km_target"] = round(r["km_target"] * f, 1)
                    if r.get("min_target"):
                        r["min_target"] = round(r["min_target"] * f)
                    if op.get("title"):
                        r["title"] = op["title"]
            elif t == "add":
                d = op.get("date", "")
                date.fromisoformat(d)
                built = None
                if op.get("spec"):  # ficha de workout.py: titulo, minutos y pasos salen de ella
                    built = workout.build(op["spec"])
                    op = {**op, **built}
                elif op.get("kind") in QUALITY:
                    errs.append(f"{d}: una sesion de calidad nueva necesita 'spec'")
                    continue
                if op.get("kind") not in ALL_KINDS or not (today <= d <= horizon):
                    errs.append(f"add no valido: {op}")
                    continue
                rows[nxt] = {"id": nxt, "date": d, "kind": op["kind"], "title": op.get("title", "Sesion"), "description": op.get("description", ""),
                             "km_target": op.get("km_target"), "min_target": op.get("min_target"), "status": "planned", "steps_json": json.dumps(built["steps"]) if built and built["steps"] else None,
                             "_new": True}
                touched.add(nxt)
                nxt -= 1
            else:
                errs.append(f"operacion desconocida: {t}")
        except Exception as e:  # noqa: BLE001
            errs.append(f"operacion {op} invalida: {e}")
    busy = {rows[i]["date"] for i in touched if rows[i]["status"] != "skipped" and rows[i]["kind"] != "rest"}
    for r in rows.values():  # un dia con sesion deja de ser descanso (los vuelos se quedan)
        if r["kind"] == "rest" and r["date"] in busy and r["status"] != "skipped" and not r["title"].startswith("Vuelo"):
            r["status"], r["_skip"] = "skipped", "ese dia ya tiene sesion"
            touched.add(r["id"])
    blocks = blocks_all(c)
    active = [r for r in rows.values() if r["status"] != "skipped" and r["kind"] != "rest"]
    by = {}
    for r in active:
        if in_block(r["date"], blocks):
            errs.append(Rule(f"'{r['title']}' cae en dia bloqueado {r['date']}"))
        by.setdefault(r["date"], []).append(r)
    for d, lst in by.items():
        if len(lst) > 1:
            errs.append(Rule(f"{d} tiene {len(lst)} sesiones: " + ", ".join(x["title"] for x in lst)))
    for r in active:
        if r["kind"] == "gym_lower":
            d = date.fromisoformat(r["date"])
            for off in (0, 1):
                nd = (d + timedelta(days=off)).isoformat()
                if any(x["kind"] in HARD_FOR_LEGS for x in by.get(nd, []) if x is not r):
                    errs.append(Rule(f"gym de tren inferior {r['date']} pegado a calidad o long run ({nd})"))
    # calidad: una por semana y no pegada; calidad y long separados 2 dias
    qs = sorted([date.fromisoformat(r["date"]) for r in active if r["kind"] in QUALITY])
    goal = {date.fromisoformat(r["date"]) for r in active if r["kind"] in ("test", "race")}
    base = two_quality(c)
    for i, (a, b) in enumerate(zip(qs, qs[1:])):
        same = a.isocalendar()[:2] == b.isocalendar()[:2]
        spaced = (b - a).days >= 4 and b in goal or base and (b - a).days >= 2 and not (i and qs[i - 1].isocalendar()[:2] == a.isocalendar()[:2])  # activacion antes de competir, o segunda calidad con base
        if (b - a).days < 2 or same and not spaced:
            errs.append(Rule(f"dos sesiones de calidad en la misma semana o pegadas: {a} y {b}"))
    longs = [date.fromisoformat(r["date"]) for r in active if r["kind"] == "long"]
    for q in qs:
        for lg in longs:
            if abs((q - lg).days) < 2:
                errs.append(Rule(f"calidad {q} y long run {lg} a menos de 2 dias"))
    return rows, touched, errs


def scale_steps(steps, f):
    if not steps:
        return steps
    out = []
    for s in steps:
        s = dict(s)
        if s.get("type") == "repeat":
            s["steps"] = scale_steps(s["steps"], f)
        elif s.get("dist_m") and not s.get("pace"):
            s["dist_m"] = round(s["dist_m"] * f / 100) * 100
        out.append(s)
    return out


def apply(c, rows, touched, keep=True):
    """Escribe los cambios en BD y devuelve lo que hay que sincronizar con Garmin."""
    orig = {r["id"]: dict(r) for r in c.execute("SELECT * FROM plan_sessions")}
    sync = []  # (id, accion)
    for i in touched:
        r = rows[i]
        if r.get("_new"):
            st = r["steps_json"] or (json.dumps(store.easy(r["km_target"], target=r["kind"] != "easy")) if r["kind"] in ("aerobic", "easy", "long") and r["km_target"] else None)
            c.execute("INSERT INTO plan_sessions(date,kind,title,description,km_target,min_target,steps_json,updated_at) VALUES(?,?,?,?,?,?,?,datetime('now'))",
                      (r["date"], r["kind"], r["title"], r["description"], r["km_target"], r["min_target"], st))
            continue
        o = orig[i]
        steps = r.get("steps_json")
        if r.get("_scale"):
            steps = json.dumps(scale_steps(json.loads(steps), r["_scale"])) if steps else steps
        changed = any(r[k] != o[k] for k in ("date", "kind", "title", "km_target", "min_target", "description")) or steps != o["steps_json"] or r["status"] != o["status"]
        if not changed:
            continue
        was_sent = o["status"] == "sent"
        status = r["status"]
        if status != "skipped" and was_sent:
            status = "planned"  # se retirara de Garmin y, si procede, se reenviara
        if status == "skipped" and r.get("_skip"):
            note = (o["note"] + " | " if o["note"] else "") + r["_skip"]
        else:
            note = o["note"]
        c.execute("UPDATE plan_sessions SET date=?,kind=?,title=?,description=?,km_target=?,min_target=?,steps_json=?,status=?,note=?,"
                  "garmin_workout_id=CASE WHEN ? THEN NULL ELSE garmin_workout_id END,garmin_schedule_id=CASE WHEN ? THEN NULL ELSE garmin_schedule_id END,"
                  "sent_at=CASE WHEN ? THEN NULL ELSE sent_at END,updated_at=datetime('now') WHERE id=?",
                  (r["date"], r["kind"], r["title"], r["description"], r["km_target"], r["min_target"], steps, status, note, was_sent, was_sent, was_sent, i))
        if was_sent:
            sync.append((i, o["garmin_workout_id"], o["garmin_schedule_id"], status == "planned"))
    if keep:  # la fiesta guarda su propia marcha atras
        import undo
        undo.save(c, orig, touched)
    return sync


def garmin_sync(sync):
    notes = []
    today = date.today()
    for sid, wid, sch, resend in sync:
        try:
            g.unsend(wid, sch)
            if resend:
                with store.conn() as c:
                    r = c.execute("SELECT * FROM plan_sessions WHERE id=?", (sid,)).fetchone()
                if r and r["steps_json"] and today <= date.fromisoformat(r["date"]) <= today + timedelta(days=13):
                    nw, ns = g.send_session(r, json.loads(r["steps_json"]))
                    with store.conn() as c:
                        c.execute("UPDATE plan_sessions SET status='sent',garmin_workout_id=?,garmin_schedule_id=?,sent_at=datetime('now') WHERE id=?", (nw, ns, sid))
        except Exception as e:  # noqa: BLE001
            g.reset_client()
            notes.append(f"Garmin id {sid}: {str(e)[:100]}")
    return notes


def replan(block_id, removed=False):
    """Hilo de trabajo: pide la propuesta al agente, valida (1 reintento), aplica y sincroniza Garmin."""
    with PLAN_LOCK:
        try:
            with store.conn() as c:
                if not removed:
                    c.execute("UPDATE blocked_days SET status='replanning' WHERE id=?", (block_id,))
                block = dict(c.execute("SELECT * FROM blocked_days WHERE id=?", (block_id,)).fetchone())
                prompt = context(c, block, removed)
            proposal, rows, touched, errs = None, None, None, ["sin intentar"]
            for attempt in range(2):
                proposal = ask_agent(prompt, RULES)
                with store.conn() as c:
                    rows, touched, errs = simulate(c, proposal.get("ops", []))
                    if not removed:
                        old = [e for e in simulate(c, [])[2] if "bloqueado" not in e]
                        errs = [e for e in errs if e not in old]
                if not errs:
                    break
                log(f"bloqueo {block_id} intento {attempt + 1} rechazado: {errs}")
                prompt += "\n\nTU PROPUESTA ANTERIOR FUE RECHAZADA POR ESTOS ERRORES:\n- " + "\n- ".join(errs) + "\nCorrigela y devuelve el JSON completo de nuevo."
            if errs:
                with store.conn() as c:
                    c.execute("UPDATE blocked_days SET status=CASE WHEN ? THEN status ELSE 'error' END,agent_summary=? WHERE id=?",
                              (removed, "No he podido reajustar el plan automaticamente: " + "; ".join(errs[:3]) + ". Dime como lo quieres y lo cambio a mano.", block_id))
                return
            with store.conn() as c:
                sync = apply(c, rows, touched)
                summary = proposal.get("summary", "Plan reajustado.")
            notes = garmin_sync(sync)
            if notes:
                summary += " (Aviso Garmin: " + "; ".join(notes) + ")"
            with store.conn() as c:
                c.execute("UPDATE blocked_days SET status=?,agent_summary=? WHERE id=?", ("removed" if removed else "done", summary, block_id))
                c.execute("INSERT INTO plan_changelog(at,source,summary) VALUES(datetime('now'),?,?)",
                          (f"bloqueo {block_id}", summary + " ops=" + json.dumps(proposal.get("ops", []))[:1500]))
            log(f"bloqueo {block_id} aplicado: {len(touched)} sesiones tocadas")
        except Exception as e:  # noqa: BLE001
            log(f"bloqueo {block_id} error: {e!r}")
            with store.conn() as c:
                c.execute("UPDATE blocked_days SET status=CASE WHEN ? THEN status ELSE 'error' END,agent_summary=? WHERE id=?",
                          (removed, f"Error al reajustar el plan: {str(e)[:160]}. Reintenta o dime que cambiar.", block_id))


def start(block_id, removed=False):
    threading.Thread(target=replan, args=(block_id, removed), daemon=True).start()
