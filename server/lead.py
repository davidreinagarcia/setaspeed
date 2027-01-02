"""El coach lleva el timon: el codigo ve si hay algo raro en el plan (sin tokens) y solo entonces le despierta para que lo arregle sin preguntar.

Una vez al dia, tras la revision de la mañana. Cada cosa rara se le enseña una vez (tabla leads); los lunes repasa siempre el plan entero.
Los limites los puso ATLETA: lo marcado FECHA FIJA en la libreta, los vuelos y lo que el haya pedido de forma concreta. Tests y carreras sin fecha fija los mueve el coach.
"""
import re
import threading
from datetime import date, timedelta

import athlete
import coach
import estado
import planner
import store
import workout

LOCK = threading.Lock()
BACK, AHEAD = 42, 35    # dias de historia y de plan que cuentan


def init():
    with store.conn() as c:
        c.execute("CREATE TABLE IF NOT EXISTS leads(key TEXT PRIMARY KEY, what TEXT, status TEXT, at TEXT)")


def timeline(c, past=False):
    """Lo que ha pasado en su vida y en el plan, y lo que viene, en orden. Es lo que un entrenador tendria en la cabeza."""
    import party
    t = date.today()
    a, b = (t - timedelta(days=BACK)).isoformat(), (t + timedelta(days=AHEAD)).isoformat()
    titles = set()  # vuelos, tests y carreras: la ficha ya los lleva en HITOS
    ev = [(d, f"fiesta ({v})") for d, v in party.nights(c, a).items() if d <= b]
    ev += [(r[0], f"no pudo entrenar hasta el {r[1]}: {r[2]}") for r in c.execute("SELECT start_date,end_date,reason FROM blocked_days WHERE end_date>=? AND start_date<=? AND status!='removed'", (a, b))]
    for r in c.execute("SELECT date,kind,title,status FROM plan_sessions WHERE date BETWEEN ? AND ? AND (status!='skipped' OR kind NOT IN ('rest')) ORDER BY date", (a, b)):
        if r["title"].startswith("Vuelo") or r["kind"] in ("test", "race"):
            if r["status"] != "skipped":
                ev.append((r["date"], r["title"]))
                titles.add(r["title"])
    if c.execute("SELECT 1 FROM sqlite_master WHERE name='overloads'").fetchone():
        ev += [(r[0], f"se paso: {r[1]}") for r in c.execute("SELECT date,reasons FROM overloads WHERE date>=? AND score>=3 AND stage='entreno' AND reasons NOT LIKE 'anterior%'", (a,))]
    ev += [(r[0][:10], "nota del plan: " + r[1][:170]) for r in c.execute("SELECT at,summary FROM plan_changelog WHERE at>=? AND source='coach'", (a,))]
    ev += [(r[0][:10], "ATLETA dijo: " + " ".join(r[1].split())[:120]) for r in c.execute("SELECT at,text FROM chat_messages WHERE role='user' AND at>=? AND id<=(SELECT COALESCE(MAX(id),0)-6 FROM chat_messages)", ((t - timedelta(days=21)).isoformat(),))]
    return [f"{d} ({abs(n)} dias {'atras' if n < 0 else 'por delante'}): {x}" if n else f"{d} (hoy): {x}"
            for d, x in sorted(ev) for n in [(date.fromisoformat(d) - t).days] if not (past and n > 0 and x in titles)]


def odd(c):
    """[(clave, que se ve)]. La clave identifica la rareza para no volver a contarla."""
    t = date.today()
    rows = c.execute("SELECT * FROM plan_sessions").fetchall()
    out = [(f"auditor {k} {n:.1f}", f) for k, (n, f) in estado.audita(c, rows).items()]
    out += [(f"test {r['id']}", f"acaba de hacer '{r['title']}' ({r['date']}): los ritmos ya salen de esa marca; rehaz las proximas semanas con ella y apunta en aprendido/ que bloque la trajo")
            for r in rows if r["kind"] in ("test", "race") and (m := estado.measured(c)) and m[0] == r["date"] and r["date"] >= (t - timedelta(days=7)).isoformat()]
    near = c.execute("SELECT * FROM plan_sessions WHERE date BETWEEN ? AND ? AND status NOT IN ('skipped','done') ORDER BY date", (t.isoformat(), (t + timedelta(days=AHEAD)).isoformat())).fetchall()
    hard = [r for r in near if r["kind"] in workout.QUALITY | {"long"}]
    sig, red = athlete.signals(c)
    soon = [r for r in hard if r["date"] <= (t + timedelta(days=3)).isoformat()]
    if red >= 2 and soon:
        out.append((f"freno {t - timedelta(days=t.weekday())}", f"{red} señales de freno y '{soon[0]['title']}' el {soon[0]['date']}"))
    for f in (r for r in near if r["title"].startswith("Vuelo")):
        for h in hard:
            if h["kind"] not in ("test", "race") and 0 <= (date.fromisoformat(h["date"]) - date.fromisoformat(f["date"])).days <= 2:
                out.append((f"vuelo {f['date']} {h['id']}", f"'{h['title']}' el {h['date']}, recien aterrizado de '{f['title']}' ({f['date']})"))
    lost = [r for r in c.execute("SELECT id,date,title,kind,status FROM plan_sessions WHERE date BETWEEN ? AND ? AND status NOT IN ('skipped','done')", ((t - timedelta(days=7)).isoformat(), (t - timedelta(days=1)).isoformat()))
            if r["kind"] in workout.QUALITY | {"long"} and not c.execute("SELECT 1 FROM activities WHERE date=? AND activity_type LIKE '%running%'", (r["date"],)).fetchone()]
    out += [(f"perdida {r['id']}", f"no hizo '{r['title']}' el {r['date']}") for r in lost]
    last = c.execute("SELECT MAX(date) FROM activities WHERE activity_type LIKE '%running%'").fetchone()[0]
    due = last and c.execute("SELECT 1 FROM plan_sessions WHERE date>? AND date<? AND km_target>0 AND status NOT IN ('skipped','done')", (last[:10], t.isoformat())).fetchone()
    if due and (t - date.fromisoformat(last[:10])).days >= 5:  # sin nada previsto no es un paron, es el plan
        out.append((f"paron {last[:10]}", f"no corre desde el {last[:10]}"))
    for e in planner.simulate(c, [])[2]:
        out.append((f"choque {e}"[:200], f"choque en el plan: {e}"))
    return out


EVENT = """REPASO DEL PLAN (esto no lo ha escrito ATLETA; llevas tu el timon y le hablas tu primero):
{what}
{week}
- Lo que no te convenza, cambialo ya con ops. No preguntes ni propongas: hazlo y cuentalo. Lo de arriba lo ha visto un programa: si tiene explicacion o ya esta bien, dejalo. Si lo dejarias como esta, ops vacio.
- Respeta lo que ATLETA haya pedido de forma concreta, los vuelos y las FECHAS FIJAS. Tests y carreras sin fecha fija son tuyos.
- Repasa la LIBRETA: lo que se contradiga o se repita, al dia con memo. Si esta bien, ni la menciones.
RESPUESTA: entre 40 y 110 palabras. Que has visto y por que importa, con uno o dos numeros; que has cambiado y que gana con ello. Acaba diciendo que si queria algo como estaba te lo diga. Con tu VOZ pero sin enfado: esta vez el cambio es idea tuya (mood vacio)."""
WEEK = """Es tu momento de la semana: deja las proximas DOS semanas como las firmarias con el MARCO delante (limitante, km del veredicto, clave y tirada en sus dias buenos, lo prescindible como bonus) y comprueba que las siguientes apuntan al mismo sitio (un test o carrera sin fecha fija solo sigue ahi si tiene sentido para la FASE). Si ya estan asi, no las toques."""
SPOT = """Arregla lo que ha saltado y lo que dependa de ello; el resto del plan no lo muevas."""


def guard(c, rows, touched, out):
    before, pinned = {r["id"]: dict(r) for r in c.execute("SELECT * FROM plan_sessions")}, estado.fijas()
    errs = []
    for i in touched:
        for r in filter(None, (before.get(i), rows[i])):
            if r["date"] in pinned and r["kind"] in ("test", "race") or r["title"].startswith("Vuelo"):
                errs.append(f"'{r['title']}' solo se mueve con permiso de ATLETA")
    return list(dict.fromkeys(errs))


def weekly():
    """El guard del repaso semanal: ademas señala UNA vez lo que el auditor aun ve mal, para que no firme un plan a medio arreglar."""
    told = []

    def check(c, rows, touched, out):
        errs = guard(c, rows, touched, out)
        if not told and not out.get("override"):
            told.append(1)
            plan = {r["id"]: dict(r) for r in c.execute("SELECT * FROM plan_sessions")} | rows
            errs += [planner.Rule("sigue sin arreglar: " + f) for _, f in estado.audita(c, plan.values()).values()]
        return errs
    check.free = True
    return check


guard.free = True  # aqui el override es criterio del coach


def run(force=False):
    """Texto ya escrito en el chat, o None si no habia nada que cambiar."""
    with LOCK:
        t = date.today()
        with store.conn() as c:
            seen = {r[0] for r in c.execute("SELECT key FROM leads WHERE status='ok'")}
            new = [x for x in odd(c) if x[0] not in seen]
            week = f"repaso {t - timedelta(days=t.weekday())}"
            if t.weekday() == 0 and week not in seen:
                new.append((week, "toca el repaso de los lunes"))
        if not new and not force:
            return None
        planner.log(f"repaso: {[x[1] for x in new]}")
        text, changes, got = None, [], {}
        try:
            what = "Lo que ha saltado:\n" + "\n".join(f"- {x[1]}" for x in new) if new else "Repaso pedido a mano."
            whole = force or any(k == week for k, _ in new)
            text, changes, _ = coach.think(coach.chat_prompt("", coach.history(6), EVENT.format(what=what, week=WEEK if whole else SPOT) + coach.STATUS, whole=True), weekly() if whole else guard, got, "repaso")
            coach.keep_status(got)
        except Exception as e:  # noqa: BLE001
            planner.log(f"repaso error: {e!r}")
        with store.conn() as c:
            c.executemany("INSERT OR REPLACE INTO leads VALUES(?,?,?,datetime('now'))", [(k, w, "ok" if text else "error") for k, w in new])
            if text:  # el plan tal como lo deja ya lo ha firmado: que no le despierte su propio arreglo
                c.executemany("INSERT OR REPLACE INTO leads VALUES(?,?,'ok',datetime('now'))", odd(c))
        if not text or not changes:
            planner.log(f"repaso sin cambios: {(text or 'sin respuesta')[:300]}")
            return None
        coach.say("coach", text, changes, "")
        return re.sub(r"\*+", "", text) + "\n\nPlan actualizado:\n" + "\n".join("- " + x for x in changes)


init()
