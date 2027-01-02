"""Modo fiesta: ATLETA avisa de que sale y el plan se recoloca solo, sin agente.

Entra por tres puertas: una frase clara en el chat (read(), cero tokens), un campo minimo que devuelve el coach cuando el mensaje trae
algo mas ("party"), o el boton del dia en la app. Las tres acaban en ask_or_start(), que siempre hace lo mismo.
Un test o carrera a WARN dias o menos: primero un aviso serio; si ATLETA insiste, se activa. El test no se toca sin que lo pida.
Criterio (skills/running-coach/references/knowledge/taper_travel_alcohol.md): el efecto va con la dosis, por eso hay dos niveles.
"""
import json
import re
from datetime import date, datetime, timedelta

from flask import Blueprint, jsonify, request

import planner
import undo
import store

bp = Blueprint("party", __name__, url_prefix="/api/entreno/reino/party")
WARN = 3                                 # dias hasta un test o carrera para ponerse serio
FREE = {"bestia": 1, "suave": 0}         # dias siguientes sin entrenar
SOFT = {"bestia": 2, "suave": 1}         # hasta aqui, nada duro: ni calidad, ni tirada, ni piernas
SHORT = {"bestia": 6, "suave": 7}        # km como mucho en un suave de esos dias
AHEAD = 60
JETLAG = 4                               # tras un vuelo no se recoloca nada duro
DAYS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
NAMES = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def init():
    with store.conn() as c:
        c.execute("CREATE TABLE IF NOT EXISTS parties(date TEXT PRIMARY KEY, level TEXT, status TEXT, undo TEXT, at TEXT)")


def iso(d, n=0):
    return (date.fromisoformat(d) + timedelta(days=n)).isoformat()


def say_day(d):
    n = (date.fromisoformat(d) - date.today()).days
    return {-1: "anoche", 0: "esta noche", 1: "mañana"}.get(n) or f"el {NAMES[date.fromisoformat(d).weekday()]} {int(d[8:])}"


def nights(c, since=None):
    """{fecha de la fiesta: nivel}. Sin tabla (pruebas de otros modulos), vacio."""
    if not c.execute("SELECT 1 FROM sqlite_master WHERE name='parties'").fetchone():
        return {}
    return {r[0]: r[1] for r in c.execute("SELECT date,level FROM parties WHERE status='on' AND date>=? ORDER BY date", (since or "2000",))}


def window(c, d):
    """[desde, hasta] en segundos: la fiesta empieza a las 20:00 si ya entreno (o al acabar, si es mas tarde), o a las 22:00 si no lo hay o sigue sin hacer, y dura hasta las 6:00.
    En la zona del host (boton ATL/ALC). La hora real del entreno no sale de aqui."""
    day = date.fromisoformat(d)
    rows = c.execute("SELECT * FROM plan_sessions WHERE date=? AND status!='skipped' AND kind!='rest'", (d,)).fetchall()
    at = lambda x, h: int(datetime(x.year, x.month, x.day, h).timestamp())  # noqa: E731
    return [at(day, 20 if any(did(c, r) for r in rows) else 22), at(day + timedelta(days=1), 6)]


def mornings(c):
    """Fechas de Garmin (dia en que te despiertas) que no hablan del entreno sino de la fiesta."""
    return {iso(d, 1) for d in nights(c)}


# ---------------- entender el mensaje ----------------
def plain(t):
    return re.sub(r"\s+", " ", t.lower().translate(str.maketrans("áéíóúüñ", "aeiouun"))).strip()


GO = re.compile(r"\b(me (voy|ire) de (fiesta|farra|juerga|marcha)|(salgo|saldre|voy a salir|vamos a salir|salimos|vamos|voy|tengo|hay|toca) (de |a una |una )?(fiesta|fieston|farra|juerga|marcha)|fiesta loca|modo fiesta|noche de fiesta)\b")
BEFORE = re.compile(r"\b((ayer|anoche) (sali|salimos|estuve|fui|hubo|me fui)( de| a una)? (fiesta|fieston|farra|juerga|marcha)|(estoy de|tengo|vaya|menuda|que) (una )?resaca)\b")
STOP = re.compile(r"\b((al final )?(ya )?no (salgo|voy|hay|vamos|salimos)( a salir)?( de| a la)? ?(fiesta|farra|juerga|marcha)?|cancela(da)?( la)? fiesta|me quedo en casa|(quita|apaga) (el modo|la) fiesta)\b")
INSIST = re.compile(r"^(si|que si|claro|venga|vale, (salgo|voy)|me da igual|da igual|salgo igual|voy igual|voy a salir igual|salgo|voy|lo se|ya lo se|asumo)\b(?!.*\bno (salgo|voy)\b)")
BACK = re.compile(r"^(vale|ok|tienes razon|venga)?[, ]*(me quedo|no (salgo|voy)|tienes razon|lo dejo)\b")
# Con esto el mensaje trae algo mas que la fiesta: que lo lea el coach
MORE = re.compile(r"\?|\b(duel|dolor|molest|lesi|fiebre|enferm|vomit|mare|medic|correr|corro|entren|test|carrera|10k|5k|series|umbral|gym|gimnasio|vuelo|viaj|examen|pero|ademas|finde|fin de semana|cada|todos|siempre|mover|cambia)")
SOFTER = re.compile(r"\b(tranqui|tranquil|suave|un par|una copa|una cerveza|poco rato|pronto|sin beber|no bebo)")
MONTHS = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def when(t):
    """Fecha de la fiesta, o None si no esta clara. De madrugada, 'hoy' sigue siendo la noche de ayer."""
    today = date.today()
    late = datetime.now().hour < 6
    found = set()
    if re.search(r"\bpasado manana\b", t):
        found.add(today + timedelta(days=2))
    elif re.search(r"(?<!la )(?<!por )\bmanana\b", t):
        found.add(today + timedelta(days=1))
    if re.search(r"\b(hoy|esta noche|ahora)\b", t):
        found.add(today - timedelta(days=late))
    if re.search(r"\b(nochevieja|fin de ano)\b", t):
        found.add(date(today.year, 12, 31))
    m = re.search(r"\b(?:el |dia )(?:\w+ )?(\d{1,2})(?: de (" + "|".join(MONTHS) + r"))?\b", t)
    if m:
        for k in range(3):  # el proximo dia con ese numero
            y, mo = divmod(today.month - 1 + k, 12)
            try:
                d = date(today.year + y, mo + 1, int(m[1]))
            except ValueError:
                continue
            if d >= today and (not m[2] or MONTHS[d.month - 1] == m[2]):
                found.add(d)
                break
        else:
            return None
    else:
        for i, n in enumerate(DAYS):
            if re.search(rf"\b{n}\b", t):
                found.add(today + timedelta(days=(i - today.weekday()) % 7))
    if len(re.findall(r"\b\d{1,2}\b", t)) > 1 or len(found) > 1:
        return None
    if found:
        return found.pop().isoformat()
    return (today - timedelta(days=late)).isoformat()


def read(c, message):
    """(que, fecha, nivel) si la frase es clara; None para que conteste el coach."""
    t = plain(message)
    if len(t) > 140:
        return None
    ask = c.execute("SELECT date,level FROM parties WHERE status='ask' AND at>=datetime('now','-1 day') ORDER BY at DESC LIMIT 1").fetchone()
    if ask and len(t) <= 80 and not MORE.search(t.replace("test", "").replace("carrera", "")):
        if BACK.search(t) or STOP.search(t):
            return "drop", ask["date"], ask["level"]
        if INSIST.search(t) or GO.search(t):
            return "force", ask["date"], ask["level"]
    if MORE.search(t):
        return None
    if STOP.search(t):
        on = nights(c, iso(date.today().isoformat(), -1))
        d = when(t)
        pick = d if d in on else next(iter(on)) if len(on) == 1 else None
        return ("cancel", pick, on[pick]) if pick else None
    level = "suave" if SOFTER.search(t) else "bestia"
    if re.search(r"\bno\b", t.replace("no bebo", "")):
        return None
    if BEFORE.search(t):
        return "start", (date.today() - timedelta(days=1)).isoformat(), level
    if GO.search(t):
        d = when(t)
        return ("start", d, level) if d else None
    return None


# ---------------- recolocar el plan ----------------
def event_near(c, d):
    return c.execute("SELECT * FROM plan_sessions WHERE kind IN ('test','race') AND status NOT IN ('skipped','done') AND date>? AND date<=? ORDER BY date LIMIT 1", (d, iso(d, WARN))).fetchone()


def did(c, r):
    return r["status"] == "done" or not r["kind"].startswith("gym") and r["date"] <= date.today().isoformat() and c.execute(
        "SELECT 1 FROM activities WHERE date=? AND activity_type LIKE '%running%'", (r["date"],)).fetchone()


def fits(c, ops):
    """Que esas operaciones no creen ningun choque nuevo."""
    old = planner.simulate(c, [])[2]
    return not [e for e in planner.simulate(c, ops)[2] if e not in old]


def plan(c, d, level, keep=()):
    """Operaciones para absorber la noche. Lo que no cabe se pierde: nunca se suma carga ni se mete a presion."""
    today, ops = date.today().isoformat(), []
    rows = [r for r in c.execute("SELECT * FROM plan_sessions WHERE date>? AND date<=? AND status!='skipped' AND kind!='rest' ORDER BY date,id", (d, iso(d, SOFT[level])))
            if r["date"] >= today and r["kind"] not in ("test", "race") and not r["title"].startswith("Vuelo") and not did(c, r) and r["date"] not in keep]
    hard = [r for r in rows if r["kind"] in planner.HARD_FOR_LEGS]
    for r in [x for x in rows if x not in hard]:
        n = (date.fromisoformat(r["date"]) - date.fromisoformat(d)).days
        if n <= FREE[level] or r["kind"] == "gym_lower":
            ops.append({"op": "skip", "id": r["id"], "reason": "dia despues de fiesta"})
        elif (r["km_target"] or 0) > SHORT[level]:
            ops.append({"op": "scale", "id": r["id"], "factor": max(0.3, round(SHORT[level] / r["km_target"], 2)), "title": f"Suave {SHORT[level]} km"})
    for r in hard:
        for n in range(SOFT[level] + 1, SOFT[level] + 5):  # a un hueco de los dias siguientes, si cabe sin apretar
            to = iso(d, n)
            free = not c.execute("SELECT 1 FROM plan_sessions WHERE date=? AND status!='skipped' AND (kind!='rest' OR title LIKE 'Vuelo%')", (to,)).fetchone()
            tired = any(iso(to, -k) in nights(c) for k in range(SOFT["suave"] + 1)) or c.execute("SELECT 1 FROM plan_sessions WHERE title LIKE 'Vuelo%' AND status!='skipped' AND date<=? AND date>=?", (to, iso(to, -JETLAG))).fetchone()
            if free and not tired and fits(c, ops + [{"op": "move", "id": r["id"], "to": to}]):
                ops.append({"op": "move", "id": r["id"], "to": to})
                break
        else:
            ops.append({"op": "skip", "id": r["id"], "reason": "no cabe tras la fiesta"})
    # el dia vaciado queda como descanso, no como un hueco en el mapa
    for x in sorted({r["date"] for r in rows}):
        kept = planner.simulate(c, ops)[0].values()
        if not any(r["date"] == x and r["status"] != "skipped" for r in kept):
            ops.append({"op": "add", "date": x, "kind": "rest", "title": "Descanso", "description": "Agua, comida de verdad y siesta. Si te apetece, un paseo. Mañana será otro día."})
    return ops


def _send(days):
    import coach
    return sum(coach.SEND(x, x)[1] for x in sorted(days)) if coach.SEND else 0


def start(d, level, keep=()):
    """Activa la noche y recoloca. Devuelve los cambios contados."""
    import coach
    with planner.PLAN_LOCK:
        with store.conn() as c:
            before = {r["id"]: dict(r) for r in c.execute("SELECT * FROM plan_sessions")}
            top = max(before, default=0)
            ops = plan(c, d, level, keep)
            rows, touched, _ = planner.simulate(c, ops)
            sync = planner.apply(c, rows, touched, keep=False) if touched else []
            now = {r["id"]: dict(r) for r in c.execute("SELECT * FROM plan_sessions")}
            items = undo.diff(before, now, [i for i in now if i > top or i in touched])
            old = c.execute("SELECT undo FROM parties WHERE date=? AND status='on'", (d,)).fetchone()
            c.execute("INSERT OR REPLACE INTO parties VALUES(?,?,'on',?,datetime('now'))", (d, level, json.dumps((json.loads(old[0] or "[]") if old else []) + items)))
            c.execute("INSERT INTO plan_changelog(at,source,summary) VALUES(datetime('now'),'fiesta',?)", (f"{d} {level} ops={json.dumps(ops, ensure_ascii=False)}"[:1500],))
        changes = [x for x in coach.what_changed(before, rows, touched) if not x.endswith(": Descanso")]
        bad = len(planner.garmin_sync(sync)) + _send({rows[i]["date"] for i in touched if rows[i]["status"] != "skipped"})
    return changes + (["El reloj no se ha enterado de todo. Vuelve a enviarlo más tarde."] if bad else [])


def cancel(d):
    """Quita la noche y devuelve lo que se movio por ella, salvo lo que se haya tocado despues o ya haya pasado."""
    today = date.today().isoformat()
    with planner.PLAN_LOCK:
        with store.conn() as c:
            p = c.execute("SELECT * FROM parties WHERE date=? AND status='on'", (d,)).fetchone()
            if not p:
                return None
            c.execute("UPDATE parties SET status='off' WHERE date=?", (d,))
            gone, back = undo.revert(c, json.loads(p["undo"] or "[]"))
            now = {r["id"]: dict(r) for r in c.execute("SELECT * FROM plan_sessions")}
        out = undo.told(now, back)
        bad = len(planner.garmin_sync(gone)) + _send({now[i]["date"] for i in back if now[i]["status"] != "skipped"})
    return out + (["El reloj no se ha enterado de todo. Vuelve a enviarlo más tarde."] if bad else [])


# ---------------- lo que contesta el buho ----------------
GRUNT = ["¿De fiesta? ¿Con el plan de orfebre que te había hecho, manín? Venga. Va. Apunto la bola de luces con lágrimas en los ojos.",
         "Illo, yo puliendo tus semanas como un relojero y tú con la corbata en la cabeza. Muy bien. Perfecto. *Lo apunto.*",
         "Chacho, se me ha caído una pluma del disgusto. UNA PLUMA. En fin: la noche es tuya y el plan se aparta.",
         "Otra vez Boletus encima de una mesa. No digo nada. Digo que **ya está arreglado**."]
AFTER = {"bestia": "- **Mañana siguiente:** nada de entrenar. Agua, comida de verdad y siesta; un paseo si te apetece.\n- **Segundo día:** solo suave y corto, y si el pulso en reposo ya ha bajado.\n- **Tercer día:** vuelve lo duro.",
         "suave": "- **Mañana siguiente:** suave y corto si te levantas bien. Si no, descansa.\n- **Segundo día:** todo vuelve a su sitio."}
CARE = "Come antes, intercala agua y vuelve a casa sin conducir."


def pick(l, d):
    return l[date.fromisoformat(d).toordinal() % len(l)]


def reply(d, level, changes, forced=None, head=True, kept=False):
    past = d < date.today().isoformat()
    first = "" if not head else (f"Vale, tú mandas. Ya sabes lo que hay con **{forced['title']}** y no te lo repito. Lo dejo donde está; si prefieres moverlo, dímelo y lo cambio." if forced
            else "Se nota desde aquí. Hoy no te exijo nada, que bastante tienes." if past else pick(GRUNT, d))
    after = ("- **Mañana siguiente:** nada de entrenar. Agua, comida de verdad y siesta.\n- **La víspera:** a la cama pronto y bien hidratado.\n"
             f"- **{forced['title']}:** calienta largo. Si te levantas mal o con el pulso alto, no lo fuerces: lo movemos.") if forced else AFTER[level]
    if forced and forced["date"] == iso(d, 1):
        after = (f"- **{forced['title']} es mañana mismo:** si lo haces, por la tarde, habiendo dormido y comido, y calentando largo.\n"
                 "- **Si sigues con alcohol en el cuerpo, mareo o el pulso disparado:** no se corre a tope. Me lo dices y lo movemos.")
    elif kept:
        after = "- **Los días siguientes** quedan como acabamos de hablar.\n- **Si te levantas mal:** ese día descansas y no se recupera. Agua, comida de verdad y siesta."
    return ((first + "\n\n" if first else "") + f"**Modo fiesta {say_day(d)}**" + (", versión tranquila" if level == "suave" else "") + ":\n" + after + "\n\n"
            + ("Tu HRV y tu pulso de " + ("hoy" if past else "esa noche") + " saldrán por los suelos. Ya lo sé y no cuentan: ni alarmas ni recortes por eso."
               + ("" if changes or kept else " No toco nada del plan." if forced else " El plan ya dejaba sitio, así que **no cambio nada**.")) + ("" if past else " " + CARE))


def warn(ev, d, level):
    n = (date.fromisoformat(ev["date"]) - date.fromisoformat(d)).days
    return (f"Ahora en serio, sin bromas: **no es buena idea**. Tienes **{ev['title']}** {'al día siguiente' if n == 1 else f'{n} días después'} y es de lo más importante de este bloque.\n\n"
            "- Beber y dormir poco te sube el pulso y te hunde la HRV esa noche, y cuanto más bebas, más.\n"
            + ("- Con un día de margen no te da tiempo a recuperar: el resultado no diría cómo estás de verdad.\n" if n == 1 else "- Llegarías justo de sueño y de líquido, y a tope eso se paga.\n")
            + "- Si sales sin beber o vuelves pronto, el daño es mucho menor.\n\nPuedes dejarlo para después, o decirme que mueva el día. Si aun así quieres salir, dímelo y **lo monto sin rechistar**.")


def ask_or_start(d, level, force=False, head=True, keep=()):
    """(texto, cambios, humor, hecho). El unico camino para activar una fiesta."""
    level = level if level in FREE else "bestia"
    with store.conn() as c:
        ev = event_near(c, d)
        on = nights(c).get(d)
        if ev and not force and not on:
            c.execute("INSERT OR REPLACE INTO parties VALUES(?,?,'ask','[]',datetime('now'))", (d, level))
            return warn(ev, d, level), [], "", False
        ev = dict(ev) if ev and force else None
    if on == level:
        return f"Ya lo tengo apuntado: **fiesta {say_day(d)}**. El plan está colocado y no toco nada más.", [], "", True
    changes = start(d, level, keep)
    return reply(d, level, changes, ev, head, any(iso(d, n) in keep for n in range(1, SOFT[level] + 1))), changes, "enfado", True


def stop(d):
    back = cancel(d)
    if back is None:
        return None
    return "¿Que no hay fiesta? No estoy llorando, es que me se ha metío una pluma en el ojo. " + ("He devuelto el plan a como estaba." if back else "El plan se queda igual, que ya estaba bien."), back, ""


def quick(message):
    """Respuesta completa sin agente, o None si el mensaje no es una frase clara de fiesta."""
    if not GO.search(plain(message)) and not BEFORE.search(plain(message)) and len(message) > 80:
        return None
    with store.conn() as c:
        got = read(c, message)
    if not got:
        return None
    what, d, level = got
    if what == "drop":
        with store.conn() as c:
            c.execute("UPDATE parties SET status='off' WHERE date=? AND status='ask'", (d,))
        return "Gran decisión, y sé que cuesta. **El plan sigue igual.** Cuando pase lo gordo, sal y celébralo como toca.", [], ""
    if what == "cancel":
        return stop(d)
    return ask_or_start(d, level, what == "force")[:3]


def from_agent(p, keep=()):
    """Campo "party" del coach: {"date","level","force","cancel"}. keep: dias que el coach acaba de decidir en el mismo mensaje, que no se recolocan. Devuelve (texto, cambios, humor) o None si no vale."""
    if not isinstance(p, dict):
        return None
    try:
        n = (date.fromisoformat(str(p.get("date"))) - date.today()).days
    except ValueError:
        return None
    if not -1 <= n <= AHEAD:
        return None
    if p.get("cancel"):
        return stop(p["date"])
    with store.conn() as c:
        asked = c.execute("SELECT 1 FROM parties WHERE date=? AND status='ask'", (p["date"],)).fetchone()
    return ask_or_start(p["date"], p.get("level"), bool(p.get("force") and asked), head=False, keep=keep)[:3]


# ---------------- app ----------------
def attach(c, r, d):
    n = nights(c)
    if r["date"] in n:
        d["party"], d["gig"] = n[r["date"]], window(c, r["date"])
    elif iso(r["date"], -1) in n:
        d["hangover"], d["hang_from"] = n[iso(r["date"], -1)], window(c, iso(r["date"], -1))[1]
    return d


def lines(c):
    """Una linea para la ficha del coach."""
    n = nights(c, iso(date.today().isoformat(), -7))
    return "; ".join(f"{d} ({v})" for d, v in n.items())


@bp.post("/<d>")
def party_set(d):
    if not request.is_json:
        return jsonify(error="Falta el JSON"), 415
    b = request.get_json(silent=True)
    try:
        n = (date.fromisoformat(d) - date.today()).days
    except ValueError:
        return jsonify(error="Fecha no válida"), 400
    if not isinstance(b, dict) or b.get("level", "bestia") not in FREE or not -1 <= n <= AHEAD:
        return jsonify(error="Esa noche no la puedo apuntar"), 400
    import coach
    if b.get("on") is False:
        out = stop(d)
        if not out:
            return jsonify(error="Esa noche no había fiesta"), 409
        coach.say("coach", *out)
        return jsonify(on=False, text=out[0], changes=out[1])
    text, changes, mood, on = ask_or_start(d, b.get("level", "bestia"), b.get("force") is True)
    coach.say("coach", text, changes, mood)
    return jsonify(on=on, text=text, changes=changes)
