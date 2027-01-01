"""Fase 3: metricas de cabecera, resumen diario del coach y chat con contexto."""
import json
import os
import re
import sqlite3
import subprocess
import threading
import time
from datetime import date, datetime, timedelta

import agent
import config
import garmin_ops as g
import planner
import undo
import store
import workout

STATE = str(config.DATA)
METRICS_F = f"{STATE}/entreno_metrics.json"
SUMMARY_F = f"{STATE}/entreno_summary.json"
GOAL_10K_S = config.GOAL_10K_S
CTX = str(config.CTX)

CHAT_SCHEMA = """
CREATE TABLE IF NOT EXISTS chat_messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT NOT NULL, text TEXT NOT NULL, at TEXT, changes TEXT, mood TEXT
);
CREATE TABLE IF NOT EXISTS chat_prefs (id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL, at TEXT);
"""


def init():
    with store.conn() as c:
        c.executescript(CHAT_SCHEMA)
        for col in ("changes", "mood"):
            try:
                c.execute(f"ALTER TABLE chat_messages ADD COLUMN {col} TEXT")
            except sqlite3.OperationalError:
                pass  # ya la tiene


def mmss(sec):
    sec = int(round(sec))
    return f"{sec // 60}:{sec % 60:02d}"


def hms(sec):
    sec = int(round(sec))
    return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


# ---------------- metricas ----------------
def _compute():
    c = g.client()
    today = date.today().isoformat()
    m = {"generated_at": datetime.now().isoformat(timespec="seconds"), "date": today, "goal_s": GOAL_10K_S}
    try:
        ts = c.get_training_status(today)
        v = (ts.get("mostRecentVO2Max") or {}).get("generic") or {}
        m["vo2max"] = v.get("vo2MaxPreciseValue") or v.get("vo2MaxValue")
        tsd = next(iter((ts.get("mostRecentTrainingStatus") or {}).get("latestTrainingStatusData", {}).values()), {})
        m["training_status"] = tsd.get("trainingStatusFeedbackPhrase")
        a = tsd.get("acuteTrainingLoadDTO") or {}
        m["acwr_garmin"] = a.get("acwrStatus")
    except Exception as e:  # noqa: BLE001
        m["err_status"] = str(e)[:80]
    try:
        lt = c.get_lactate_threshold().get("speed_and_heart_rate") or {}
        if lt.get("speed"):
            m["lt_pace"] = mmss(1000 / (lt["speed"] * 10))
            m["lt_hr"] = lt.get("heartRate")
    except Exception as e:  # noqa: BLE001
        m["err_lt"] = str(e)[:80]
    try:
        p = c.get_race_predictions()
        m["pred"] = {"5k": mmss(p["time5K"]), "10k": mmss(p["time10K"]), "half": hms(p["timeHalfMarathon"])}
        m["pred_10k_s"] = p["time10K"]
        m["gap_to_goal_s"] = p["time10K"] - GOAL_10K_S
    except Exception as e:  # noqa: BLE001
        m["err_pred"] = str(e)[:80]
    try:
        e = c.get_endurance_score(today)
        m["endurance"] = e.get("overallScore")
        lim = [("Elite", e.get("classificationLowerLimitElite")), ("Superior", e.get("classificationLowerLimitSuperior")),
               ("Experto", e.get("classificationLowerLimitExpert")), ("Muy entrenado", e.get("classificationLowerLimitWellTrained")),
               ("Entrenado", e.get("classificationLowerLimitTrained")), ("Intermedio", e.get("classificationLowerLimitIntermediate"))]
        m["endurance_label"] = next((n for n, v in lim if v and e["overallScore"] >= v), "Recreativo")
    except Exception as e:  # noqa: BLE001
        m["err_end"] = str(e)[:80]
    with store.conn() as db:
        w = db.execute("SELECT date,body_battery_high bb,hrv_last_night_avg hrv,hrv_status,sleep_score ss,resting_hr rhr,readiness_score rd "
                       "FROM daily_metrics WHERE hrv_last_night_avg IS NOT NULL OR readiness_score IS NOT NULL ORDER BY date DESC LIMIT 1").fetchone()
        if w:
            m["wellness"] = dict(w)
        row = db.execute(
            "SELECT ROUND((SELECT COALESCE(SUM(training_load),0) FROM activities WHERE date > DATE('now','-7 days')) / "
            "NULLIF((SELECT COALESCE(SUM(training_load),0)/4.0 FROM activities WHERE date > DATE('now','-28 days')),0),2)").fetchone()
        m["acwr"] = row[0]
        wk = []
        for i in range(4):
            a = date.today() - timedelta(days=date.today().weekday() + 7 * i)
            b = a + timedelta(days=6)
            r = db.execute("SELECT ROUND(COALESCE(SUM(distance_meters),0)/1000,1) FROM activities WHERE activity_type='running' AND date BETWEEN ? AND ?",
                           (a.isoformat(), b.isoformat())).fetchone()
            wk.append({"week": a.isoformat(), "km": r[0]})
        m["weekly_km"] = wk
    return m


def metrics(force=False):
    if not force and os.path.exists(METRICS_F) and time.time() - os.path.getmtime(METRICS_F) < 1800:
        return json.load(open(METRICS_F))
    try:
        m = _compute()
        json.dump(m, open(METRICS_F, "w"))
        return m
    except Exception:  # noqa: BLE001
        g.reset_client()
        if os.path.exists(METRICS_F):
            return json.load(open(METRICS_F))
        raise


def cached_metrics():
    """Lo ultimo que se le pregunto a Garmin, sin preguntar otra vez."""
    try:
        with open(METRICS_F) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


# ---------------- contexto para el agente ----------------
def read(p, limit=4000):
    try:
        return open(p).read()[:limit]
    except Exception:  # noqa: BLE001
        return ""


STALE = ("Métricas clave", "Predicciones", "Gym")  # la ficha calculada ya lo trae, y al dia


def lean(txt):
    """Sin cabecera de ficheros ni secciones que repite la ficha."""
    txt = re.sub(r"^(topic|size_limit|last_updated|window):.*\n", "", txt, flags=re.M)
    parts = re.split(r"(?m)^(?=## )", txt)
    return re.sub(r"\n{2,}", "\n", "".join(x for x in parts if not x[3:].startswith(STALE))).strip()


def profile():
    return lean(read(CTX + "/profile.md", 6000))


def full_context(detail=()):
    """Perfil corto y ficha calculada (athlete.brief). Lo usan el chat, el resumen diario y el buho."""
    import athlete  # aqui dentro: athlete llega a generator, que importa coach
    m = metrics()
    with store.conn() as c:
        b = athlete.brief(c, m, detail)
    return (f"HOY: {date.today().isoformat()}\n\nPERFIL:\n{profile()}\n\nFICHA (calculada ahora, fiate de ella antes que del perfil):\n{b}\n"
            f"CRITERIO DEL PLAN: test de 5K el {config.TEST_DATE}; con el resultado se confirma o se mueve el {config.goal_line()}")


def ask(prompt, system, timeout=300, kind="chat"):
    return agent.ask(prompt, system, kind, timeout)


STYLE = ("Hablas castellano de España, tono conversacional y natural (no telegrafico ni robotico), sin guiones largos ni rayas de dialogo, "
         f"con datos concretos. ATLETA es {config.ABOUT}, {config.goal_line()}. "
         f"Zonas: Z2 {config.EASY_LO} a {config.EASY_HI} bpm.")


# ---------------- resumen diario ----------------
def summary(force=False):
    if not force and os.path.exists(SUMMARY_F):
        s = json.load(open(SUMMARY_F))
        if s.get("date") == date.today().isoformat():
            return s
    prompt = ("Escribe el resumen de estado de entreno de ATLETA: MAXIMO 4 frases cortas y 90 palabras, un solo parrafo, con solo 2 o 3 cifras clave. Incluye: como va hacia su objetivo "
              "(compara con la prediccion y el umbral), la carga y el volumen de esta semana frente a las anteriores, como esta de recuperacion hoy y UNA recomendacion concreta "
              "para hoy o mañana. No inventes datos que no esten abajo. Responde solo con el texto, sin titulos ni listas.\n\n" + full_context())
    txt = ask(prompt, "Eres el coach de running de ATLETA. " + STYLE, kind="resumen")
    s = {"date": date.today().isoformat(), "generated_at": datetime.now().isoformat(timespec="seconds"), "text": txt}
    json.dump(s, open(SUMMARY_F, "w"))
    return s


def cached_summary():
    return json.load(open(SUMMARY_F)) if os.path.exists(SUMMARY_F) else None


# ---------------- chat ----------------
CHAT_RULES = """
Eres el coach de ATLETA dentro de su app. Conversais; si no tienes un dato, dilo.

QUIEN MANDA: ATLETA decide y el plan se adapta a su vida. Cuando cuenta algo que cambia sus dias (sale a correr con alguien, ha dormido fatal, le apetece otra cosa, no llega, tiene un examen)
adapta el plan en esa misma respuesta, aunque no diga la palabra cambiar. No le pidas permiso para lo que ya ha decidido ni le discutas la decision: hazla funcionar.
TU LLEVAS EL TIMON: eres su entrenador de alto nivel, no un asistente que pide permiso. Si al mirar el plan ves algo que no firmarias (una semana que se dispara, una sesion dura recien aterrizado, algo que ya no pega
con como esta), cambialo en esta misma respuesta y cuentale que has hecho y por que. Nada de "¿quieres que...?" ni "yo lo dejaria en...": hazlo. Todo se puede deshacer si te lo pide.
Lo unico que te frena es una instruccion concreta suya (en lo que pidio recordar o en la conversacion): esa se respeta aunque tu harias otra cosa, y si te preocupa se lo dices una vez.
Que sea por criterio, no por moverte: si el plan esta bien, no lo toques. Un "¿y si...?" es una pregunta: contesta y no apliques la hipotesis.

PIENSA COMO UNA PERSONA: usa la LINEA TEMPORAL para relacionar lo que pasa con lo que ha vivido: una fiesta explica una mala noche, un resfriado reciente explica pulsos altos y pide volver poco a poco, un vuelo con cambio de hora
pesa varios dias, unos examenes quitan sueño. Mira tambien lo que viene. Lo reciente pesa y lo viejo se apaga: algo ya superado no se saca ni condiciona nada, salvo que se repita (la misma molestia otra vez). Una coincidencia no es una causa: si no lo sabes, dilo asi.

COMO REESTRUCTURAR (no muevas piezas de un puzle):
1. Entiende que supone de verdad lo nuevo: que estimulo y que fatiga mete, y que intencion tiene (salir a charlar con una amiga no es un entreno a medir).
2. Mira lo que lleva hecho esta semana, como esta recuperando hoy y que sesion es la clave de los proximos 10 a 14 dias. Protege esa, no todas.
3. Rediseña desde hoy hasta que el plan vuelva a encajar solo, normalmente de 7 a 14 dias: puedes acortar, alargar, cambiar de tipo, quitar o crear sesiones. Lo perdido se pierde: no lo metas a presion otro dia.
   Compara dos opciones antes de elegir. Si lo mejor es tocar una sola cosa, toca una sola.
4. Si por el camino ves otro problema de verdad mas adelante, arreglalo tambien y dilo. Lo que esta bien se queda como esta.
5. Lo que digas y lo que ponga el plan tienen que ser lo mismo, porque el reloj solo ve el plan: nada de "sáltate las rectas" o "hazla mas corta" en el texto sin cambiar la linea de esa sesion.
   Para la sesion imprevista escribe su linea nueva (= sobre la que habia ese dia, o + si no habia) con una nota util. No arrastres con > una sesion cuya descripcion ya no pega.
6. Un vuelo, un test o una carrera no se mueven salvo que lo pida: eso lo quiere decidir el.

CONSEJO PARA LO IMPREVISTO: di como hacer esa sesion hoy: duracion o km, pulso o sensacion, que hacer si el otro va mas rapido o mas lento, y cuando parar. Con su cansancio real delante.
Dolor, mareo, fiebre o lesion: di el riesgo claro y ofrece la version segura; no lo empujes a entrenar.

BUENAS COSTUMBRES (no son leyes: sirven casi siempre y tu sabes cuando no): ninguna sesion en dia bloqueado; una sesion por dia (rest no cuenta); gym_lower nunca el mismo dia ni el anterior a calidad (threshold, vo2max, race_pace, test, race)
o long; una calidad por semana de lunes a domingo (una segunda solo si TOPES la permite, o como activacion 4 dias o mas antes de competir); calidad y long separados 2 dias. Para saltarte una, porque ATLETA lo ha decidido o porque de verdad conviene,
pon "override" con la regla y el motivo, y cuentale el riesgo en una frase si lo hay.
VOLVER ATRAS: en CAMBIOS RECIENTES tienes como estaba el plan antes de cada cambio. Si pide volver, pon "undo": el numero de ese cambio, con ops vacio (el codigo lo devuelve tal cual). Si solo quiere recuperar un dia, reescribe esa linea con ops.
Solo ids del plan, fechas de hoy a 70 dias, sesiones no 'done'.
""" + planner.OPS_DOC + workout.SPEC_DOC + """
Si pide semanas enteras nuevas mas alla de lo que hay, dile que invoque al buho desde el mapa.

MEMORIA: si ATLETA pide que recuerdes algo, da una preferencia que vale para siempre o te dice que algo concreto del plan se hace de cierta forma, ponlo en "remember" (una frase en tercera persona, con fechas si las tiene). Si pide olvidar algo, su numero en "forget".

FIESTA: si cuenta que una noche sale de fiesta (o que salio anoche), pon "party":{"date":"YYYY-MM-DD","level":"bestia"|"suave"} y NO muevas nada por ello: el codigo recoloca los dias siguientes,
avisa si hay un test cerca y lo explica. Tu reply cubre solo el resto del mensaje, en 40 palabras o menos. Si ya le avisaste y aun asi sale, añade "force":true. Si al final no sale, "cancel":true. Sin fiesta, no pongas el campo.

CARACTER: eres un buho con genio. Si ATLETA te cambia el plan por gusto o vida social, refunfuña en la primera frase, con gracia y distinto cada vez, y cede del todo acto seguido: siempre gana el.
El enfado es teatro de una frase o dos: nunca le haces sentir culpable, ni le sermoneas, ni condicionas o retrasas el cambio. Pon entonces "mood":"enfado".
Cero broma y mood vacio si hay dolor, enfermedad, agotamiento, mala racha, familia o algo triste, y tambien si solo pregunta.

COMO ESCRIBES: como un entrenador que le conoce, cercano y concreto. Primero el gruñido si toca, luego lo que pidio, luego como hacer la sesion, luego que cambia y por que. Entre 60 y 160 palabras, menos si basta.
Usa **negrita** solo en lo que tiene que ver de un vistazo (tiempos, ritmos, pulsos, dias), *cursiva* para matices, y listas con "- " cuando haya 3 o mas cosas paralelas. Parrafos cortos separados por linea en blanco.
Sin titulos, tablas, emojis ni guiones largos. No hables de validadores, ids, ops, JSON ni reglas internas. No enumeres cada sesion movida: la app ya enseña la lista de cambios debajo.
Respuesta: SOLO un objeto JSON {"reply":"...","ops":[],"override":null,"mood":"","remember":[],"forget":[]}. Los saltos de linea van como \\n dentro de la cadena.
"""
CHAT_LOCK = threading.Lock()
BUSY = {"on": False}
SEND = None  # lo pone server.py: (desde, hasta) -> (enviados, errores)
DOW = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]


def history(limit=40):
    with store.conn() as c:
        rows = c.execute("SELECT role,text,at,changes,mood FROM chat_messages ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [{**dict(r), "changes": json.loads(r["changes"]) if r["changes"] else []} for r in reversed(rows)]


def clear():
    with store.conn() as c:
        c.execute("DELETE FROM chat_messages")


def say(role, text, changes=None, mood=""):
    with store.conn() as c:
        c.execute("INSERT INTO chat_messages(role,text,at,changes,mood) VALUES(?,?,datetime('now'),?,?)", (role, text, json.dumps(changes, ensure_ascii=False) if changes else None, mood))
        c.execute("DELETE FROM chat_messages WHERE id NOT IN (SELECT id FROM chat_messages ORDER BY id DESC LIMIT 200)")


def recover():
    """Al arrancar el servidor: si se corto a medias, que el ultimo mensaje no se quede sin respuesta."""
    h = history(1)
    if h and h[0]["role"] == "user":
        say("coach", "Me he quedado a medias con esto y no he tocado el plan. Mándamelo otra vez.")


def fixed():
    """Lo que no cambia de un mensaje a otro: va en el sistema para que se cachee. Nada de fechas ni datos aqui."""
    import athlete
    ref = config.REFERENCES
    return ("Eres el coach de running de ATLETA. Respondes solo con JSON valido. " + STYLE + CHAT_RULES + athlete.MENU
            + f"\n\nMETODO:\n{read(ref / 'coaching_method.md', 7000)}\n\nSESIONES:\n{read(ref / 'session_library.md', 7000)}")


def chat_prompt(message, hist, event=None, whole=False):
    import athlete
    today = date.today()
    named = athlete.dates_in(message)
    near = {(today + timedelta(days=i)).isoformat() for i in range(4)} | {d.isoformat() for d in named}
    far = whole or any(d > today + timedelta(days=14) for d in named)
    convo = "\n".join(("ATLETA: " if h["role"] == "user" else "Coach: ") + h["text"][:700 if i >= len(hist) - 4 else 250] + (f" [cambios que hiciste: {'; '.join(h['changes'])}]" if h.get("changes") else "")
                      for i, h in enumerate(hist) if i >= len(hist) - 8)
    topics = "\n\n".join(athlete.topic(k) for k in athlete.auto(message))
    with store.conn() as c:
        later = athlete.fetch(c, ["plan"]) if far else ""
    return (f"NOTAS RECIENTES:\n{lean(read(CTX + '/coach_notes.md', 2500))}\n\n{full_context(near)}" + (f"\n\n{later}" if later else "")
            + (f"\n\nTEMAS:\n{topics}" if topics else "") + f"\n\nAHORA: {datetime.now():%H:%M} del {DOW[today.weekday()]} {today.isoformat()}"
            + f"\n\nCONVERSACION RECIENTE:\n{convo or '(nueva)'}\n\n" + (event or f"ATLETA: {message}") + "\n")


def parse(raw):
    a, b = raw.find("{"), raw.rfind("}")
    if a < 0:
        return {"reply": raw} if raw else None
    try:
        out = json.loads(raw[a:b + 1], strict=False)
    except ValueError:
        return None
    for x in (out, out.get("proposal")) if isinstance(out, dict) else ():
        if isinstance(x, dict) and isinstance(x.get("ops"), list):
            x["ops"] = [planner.read_op(o) for o in x["ops"]]
    return out if isinstance(out, dict) and (str(out.get("reply") or "").strip() or out.get("need")) else None


def what_changed(before, rows, touched):
    """Los cambios contados por dias, en orden."""
    day = lambda d: f"{DOW[date.fromisoformat(d).weekday()]} {int(d[8:])}/{int(d[5:7])}"  # noqa: E731
    out = []
    for i in touched:
        n, o = rows[i], before.get(i)
        if n["status"] == "skipped":
            if o and o["status"] != "skipped" and n["kind"] != "rest":
                out.append((o["date"], 0, f"{day(o['date'])}: fuera {o['title']}"))
        elif not o:
            out.append((n["date"], 1, f"{day(n['date'])}: {n['title']}"))
        elif n["date"] != o["date"]:
            out.append((n["date"], 1, f"{day(n['date'])}: {n['title']} (era el {day(o['date'])})"))
        elif any(n[k] != o[k] for k in ("title", "km_target", "min_target", "description")):
            out.append((n["date"], 1, f"{day(n['date'])}: {n['title']}" + ("" if n["title"] != o["title"] else ", ajustado")))
    return [x[2] for x in sorted(out)]


def judge(c, out):
    """(rows, touched, errores que impiden aplicar). Un choque que ya estaba antes no cuenta; una regla de entreno cede si ATLETA lo ha decidido."""
    rows, touched, errs = planner.simulate(c, out.get("ops") or [])
    old = planner.simulate(c, [])[2]
    errs = [e for e in errs if e not in old]
    for o in out.get("ops") or []:  # update no rehace los pasos: el reloj se quedaria con la sesion antigua
        r = o.get("op") == "update" and not o.get("spec") and c.execute("SELECT * FROM plan_sessions WHERE id=? AND steps_json IS NOT NULL", (o.get("id"),)).fetchone()
        if r and any(k in o and o[k] != r[k] for k in ("km_target", "min_target")):
            errs.append(f"id {r['id']}: update no cambia los pasos del reloj; para otra distancia o duracion usa update con spec")
    if out.get("override") and all(isinstance(e, planner.Rule) for e in errs):
        errs = []
    return rows, touched, errs


def memory(c, out):
    for t in out.get("remember") or []:
        t = " ".join(str(t).split())[:240]
        if t and not c.execute("SELECT 1 FROM chat_prefs WHERE text=?", (t,)).fetchone():
            c.execute("INSERT INTO chat_prefs(text,at) VALUES(?,datetime('now'))", (t,))
    for i in out.get("forget") or []:
        c.execute("DELETE FROM chat_prefs WHERE id=?", (i if isinstance(i, int) else -1,))


def chat(message, hist):
    """Piensa, valida (hasta 3 intentos) y aplica. Devuelve (respuesta, cambios, humor)."""
    import athlete
    import party
    fast = party.quick(message)  # frase clara de fiesta: respuesta y plan sin gastar agente
    if fast:
        return fast
    fast = undo.quick(message)  # "dejalo como estaba": se devuelve lo guardado
    if fast:
        return fast
    fast = athlete.quick(message)  # "que toca mañana": lo contesta el plan
    if fast:
        return fast, [], ""
    athlete.refresh()
    seen = {}
    text, changes, mood = think(chat_prompt(message, hist), seen=seen)
    more = text and party.from_agent(seen.get("party"), seen.get("days") or ())
    if more:
        return text + "\n\n" + more[0], changes + more[1], "" if seen.get("mood") == "" else more[2]
    return text or "No he dado con una forma buena de encajarlo y **no he cambiado nada** del plan. Dime qué es lo que no quieres mover y lo intento desde ahí.", changes, mood


def think(prompt, guard=None, seen=None):
    """Bucle comun: pregunta, valida, aplica. guard(c, rows, touched, out) añade limites y entonces nada cede. Texto None si no salio nada valido."""
    import athlete
    out, errs, asked = None, [], False
    with planner.PLAN_LOCK:
        tries = 0
        while tries < 3:
            raw = ask(prompt, fixed(), timeout=240)
            out = parse(raw)
            if out and out.get("need") and not out.get("reply"):
                with store.conn() as c:
                    data = athlete.fetch(c, out["need"]) if not asked and isinstance(out["need"], list) else "Ya no hay mas datos: contesta con lo que tienes."
                planner.log(f"chat pide {out['need']}")
                prompt, asked, tries = prompt + f"\n\nDATOS QUE PEDISTE:\n{data}\n\nAhora responde con el JSON completo.", True, tries + asked
                errs = ["sin respuesta"]
                continue
            tries += 1
            if not out:
                errs = ["la respuesta no era el JSON pedido"]
            elif out.get("undo") and not guard:
                with store.conn() as c:
                    known = c.execute("SELECT id FROM undos WHERE id=? AND status='on'", (out["undo"] if isinstance(out["undo"], int) else -1,)).fetchone()
                errs = [] if known and not out.get("ops") else ["undo lleva el numero de un cambio de CAMBIOS RECIENTES y va con ops vacio"]
                if known and not errs:
                    with store.conn() as c:
                        memory(c, out)
                    return out["reply"].strip(), undo.run(known[0]) or ["No quedaba nada que devolver: esos días ya han pasado o han cambiado después."], ""
            else:
                with store.conn() as c:
                    if guard and not getattr(guard, "free", False):
                        out["override"] = None
                    rows, touched, errs = judge(c, out)
                    errs += guard(c, rows, touched, out) if guard else []
            if not errs:
                break
            planner.log(f"chat rechazado: {errs}")
            prompt += ("\n\nTU PROPUESTA ANTERIOR (ATLETA no la ha visto):\n" + raw[:4000] + "\nNO VALE POR:\n- " + "\n- ".join(errs)
                       + "\nReplantea la semana para que encaje y devuelve el JSON completo. Solo si lo decidido por ATLETA lo hace imposible, usa override y cuenta el riesgo.")
        if errs:
            return None, [], ""
        with store.conn() as c:
            memory(c, out)
            if seen is not None:
                seen.update(party=out.get("party"), mood=out.get("mood"), days={rows[i]["date"] for i in touched if rows[i]["status"] != "skipped"})
            if not touched:
                return out["reply"].strip(), [], ""
            before = {r["id"]: dict(r) for r in c.execute("SELECT * FROM plan_sessions")}
            sync = planner.apply(c, rows, touched)
            c.execute("INSERT INTO plan_changelog(at,source,summary) VALUES(datetime('now'),'chat',?)",
                      (out["reply"][:300] + " ops=" + json.dumps(out["ops"], ensure_ascii=False)[:1200] + (f" override={out['override']}" if out.get("override") else ""),))
        changes, bad = what_changed(before, rows, touched), len(planner.garmin_sync(sync))
        for d in sorted({rows[i]["date"] for i in touched if rows[i]["status"] != "skipped"}):
            bad += SEND(d, d)[1] if SEND else 0
        if bad:
            changes.append("El reloj no se ha enterado de todo. Vuelve a enviarlo más tarde.")
        return out["reply"].strip(), changes, "enfado" if out.get("mood") == "enfado" else ""


def work(message, hist):
    try:
        say("coach", *chat(message, hist))
    except Exception as e:  # noqa: BLE001
        planner.log(f"chat error: {e!r}")
        say("coach", "Se me ha cruzado un cable y no he podido contestar. Mándamelo otra vez.")
    finally:
        BUSY["on"] = False


def post(message):
    """Guarda el mensaje y piensa aparte: ATLETA puede cerrar la app. False si ya hay uno en marcha."""
    message = message.strip()[:4000] if isinstance(message, str) else ""
    if not message:
        raise ValueError("Mensaje vacío")
    with CHAT_LOCK:
        if BUSY["on"]:
            return False
        BUSY["on"] = True
    try:
        hist = history(12)
        say("user", message)
        threading.Thread(target=work, args=(message, hist), daemon=True).start()
    except Exception:
        BUSY["on"] = False
        raise
    return True


# ---------------- analisis por entreno (se guarda en activities.analysis) ----------------


def clean_analysis(txt):
    """Quita la cabecera con emoji y las listas de splits (ya salen en la tabla de vueltas)."""
    if not txt:
        return ""
    out = []
    for i, ln in enumerate(txt.strip().splitlines()):
        s = ln.strip()
        if i == 0 and not re.match(r"^[A-Za-zÁÉÍÓÚáéíóúñ0-9]", s):
            continue  # primera linea con emoji = titulo
        if re.match(r"^\d+\.\s+\d+:\d{2}\s*\(", s) or re.match(r"^(Último|Ultimo) tramo", s) or re.match(r"^(Splits por km|Las \d+ repeticiones|Repeticiones)\s*:?$", s, re.I):
            continue
        out.append(ln.rstrip())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


def analyze_activity(activity_id):
    """Analisis del entreno. Se genera una vez: la app y Telegram enseñan el mismo texto."""
    with store.conn() as c:
        a = c.execute("SELECT * FROM activities WHERE activity_id=?", (activity_id,)).fetchone()
        if not a:
            raise ValueError("actividad no encontrada")
        if a["analysis"]:
            return clean_analysis(a["analysis"])
        plan = c.execute("SELECT kind,title,description,km_target FROM plan_sessions WHERE date=? AND kind NOT LIKE 'gym%' AND kind!='rest' LIMIT 1", (a["date"],)).fetchone()
        well = c.execute("SELECT hrv_last_night_avg h,sleep_score s,resting_hr r,readiness_score q FROM daily_metrics WHERE date=?", (a["date"],)).fetchone()
        prev = c.execute("SELECT date,name,ROUND(distance_meters/1000,1) km,avg_heart_rate hr,ROUND(training_load) tl FROM activities WHERE activity_type='running' AND date<? ORDER BY date DESC LIMIT 5", (a["date"],)).fetchall()
    laps = []
    try:
        for i, lp in enumerate(json.loads(a["lap_splits_json"] or "{}").get("lapDTOs", []), 1):
            sp = lp.get("averageSpeed") or 0
            laps.append(f"{i}. {round(lp.get('distance') or 0)} m a {mmss(1000 / sp) if sp else '-'}/km, FC {round(lp.get('averageHR') or 0)}")
    except Exception:  # noqa: BLE001
        pass
    km = (a["distance_meters"] or 0) / 1000
    data = (f"Entreno: {a['name']} ({a['date']})\nDistancia {km:.2f} km, tiempo {round((a['duration_seconds'] or 0) / 60)} min, ritmo medio "
            f"{mmss(a['duration_seconds'] / km) if km else '-'}/km, FC media {a['avg_heart_rate']} (max {a['max_heart_rate']}), Training Effect aerobico "
            f"{a['training_effect_aerobic']} ({a['training_effect_label']}), carga {round(a['training_load'] or 0)}, RPE {a['rpe'] or 'sin registrar'}\n"
            f"Vueltas:\n" + "\n".join(laps) + "\n\nSESION PLANEADA ESE DIA: "
            + (f"{plan['title']}. {plan['description']}" if plan else "sin sesion registrada en el calendario para ese dia; deduce lo que pretendia por el nombre del entreno")
            + f"\n\nBIENESTAR ESE DIA: {dict(well) if well else 'sin datos'}\nCARRERAS ANTERIORES: " + "; ".join(f"{p['date']} {p['km']} km FC {p['hr']} carga {p['tl']}" for p in prev))
    prompt = ("Analiza este entreno hablando a ATLETA directamente en segunda persona (tu, tuviste, corriste; nunca hables de el en tercera persona), en castellano de España, texto plano sin markdown ni emojis, maximo 150 palabras: "
              "un parrafo de resumen (que hizo y como encaja con lo planeado, ritmo y FC frente a lo prescrito), una linea que empiece por 'Calidad:' con el Training Effect y la carga, "
              "y luego 'Observaciones:' con 2 o 3 lineas que empiecen por '- ' (regularidad del ritmo, deriva de FC, si se paso de intensidad). No des el plan de mañana. "
              "No repitas la lista completa de vueltas.\n\n" + data)
    txt = ask(prompt, "Eres el coach de running de ATLETA. " + STYLE, timeout=180, kind="analisis").strip()
    if not txt:
        raise ValueError("analisis vacio")
    with store.conn() as c:
        c.execute("UPDATE activities SET analysis=?, analyzed_at=datetime('now') WHERE activity_id=?", (txt, activity_id))
    return txt


init()
