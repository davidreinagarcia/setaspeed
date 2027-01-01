"""El coach lleva el timon: el codigo ve si hay algo raro en el plan (sin tokens) y solo entonces le despierta para que lo arregle sin preguntar.

Una vez al dia, tras la revision de la mañana. Cada cosa rara se le enseña una vez (tabla leads); los lunes repasa siempre el plan entero.
Los limites son dos y los puso ATLETA: tests y carreras solo se mueven con su permiso, y lo que el haya pedido de forma concreta se respeta.
"""
import re
import statistics as st
import threading
from datetime import date, timedelta

import athlete
import coach
import planner
import store
import workout

LOCK = threading.Lock()
BACK, AHEAD = 42, 35    # dias de historia y de plan que cuentan


def init():
    with store.conn() as c:
        c.execute("CREATE TABLE IF NOT EXISTS leads(key TEXT PRIMARY KEY, what TEXT, status TEXT, at TEXT)")


def jumps(c):
    """[(lunes, km, base)] de semanas del plan muy por encima de lo que de verdad viene encadenando."""
    t = date.today()
    m0 = t - timedelta(days=t.weekday())
    full = [w[1] for w in athlete.weeks(c, 5)[:-1]]
    base, out = max(st.mean(full), full[-1]), []
    for i in range(1, 11):
        k = m0 + timedelta(days=7 * i)
        km = c.execute("SELECT COALESCE(SUM(km_target),0) FROM plan_sessions WHERE date BETWEEN ? AND ? AND status!='skipped'",
                       (k.isoformat(), (k + timedelta(days=6)).isoformat())).fetchone()[0]
        if km > 1.35 * base and km > 30:
            out.append((k, km, base))
        base = max(base, (base + km) / 2)
    return out


def timeline(c):
    """Lo que ha pasado en su vida y en el plan, y lo que viene, en orden. Es lo que un entrenador tendria en la cabeza."""
    import party
    t = date.today()
    a, b = (t - timedelta(days=BACK)).isoformat(), (t + timedelta(days=AHEAD)).isoformat()
    ev = [(d, f"fiesta ({v})") for d, v in party.nights(c, a).items() if d <= b]
    ev += [(r[0], f"no pudo entrenar hasta el {r[1]}: {r[2]}") for r in c.execute("SELECT start_date,end_date,reason FROM blocked_days WHERE end_date>=? AND start_date<=? AND status!='removed'", (a, b))]
    for r in c.execute("SELECT date,kind,title,status FROM plan_sessions WHERE date BETWEEN ? AND ? AND (status!='skipped' OR kind NOT IN ('rest')) ORDER BY date", (a, b)):
        if r["title"].startswith("Vuelo") or r["kind"] in ("test", "race"):
            if r["status"] != "skipped":
                ev.append((r["date"], r["title"]))
        elif r["date"] < t.isoformat() and r["kind"] in workout.QUALITY | {"long"} and r["status"] not in ("done", "skipped") \
                and not c.execute("SELECT 1 FROM activities WHERE date=? AND activity_type LIKE '%running%'", (r["date"],)).fetchone():
            ev.append((r["date"], f"no hizo: {r['title']}"))
    if c.execute("SELECT 1 FROM sqlite_master WHERE name='overloads'").fetchone():
        ev += [(r[0], f"se paso: {r[1]}") for r in c.execute("SELECT date,reasons FROM overloads WHERE date>=? AND score>=3 AND stage='entreno' AND reasons NOT LIKE 'anterior%'", (a,))]
    ev += [(r[0][:10], "nota del plan: " + r[1][:170]) for r in c.execute("SELECT at,summary FROM plan_changelog WHERE at>=? AND source='coach'", (a,))]
    ev += [(r[0][:10], "ATLETA dijo: " + " ".join(r[1].split())[:180]) for r in c.execute("SELECT at,text FROM chat_messages WHERE role='user' AND at>=?", ((t - timedelta(days=21)).isoformat(),))]
    return [f"{d} ({abs(n)} dias {'atras' if n < 0 else 'por delante'}): {x}" if n else f"{d} (hoy): {x}"
            for d, x in sorted(ev) for n in [(date.fromisoformat(d) - t).days]]


def odd(c):
    """[(clave, que se ve)]. La clave identifica la rareza para no volver a contarla."""
    t = date.today()
    out = [(f"salto {k} {km:.0f} {base // 10:.0f}", f"la semana del {k:%d/%m} tiene {km:.0f} km y viene de encadenar unos {base:.0f}") for k, km, base in jumps(c)]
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
Mira el plan entero con la linea temporal delante, como en tu cuaderno de entrenador, y deja las proximas semanas como tu las firmarias.
- Si algo no te convence, cambialo ya con ops. No preguntes ni propongas: hazlo y cuentalo. Lo de arriba lo ha visto un programa que no sabe de contexto: si tiene explicacion o ya esta bien, dejalo.
- Cambia lo que haga falta y nada mas. Si lo dejarias como esta, ops vacio.
- Respeta lo que ATLETA haya pedido de forma concreta. Tests, carreras y vuelos no se mueven aqui: prepara lo de alrededor.
- Si una regla de entreno choca con lo que de verdad conviene, usa override con el motivo.
RESPUESTA: entre 40 y 110 palabras. Que has visto y por que importa, con uno o dos numeros; que has cambiado y que gana con ello. Acaba diciendo que si queria algo como estaba te lo diga. Sin gruñido: esta vez el cambio es idea tuya (mood vacio)."""


def guard(c, rows, touched, out):
    before = {r["id"]: dict(r) for r in c.execute("SELECT * FROM plan_sessions")}
    errs = []
    for i in touched:
        for r in filter(None, (before.get(i), rows[i])):
            if r["kind"] in ("test", "race") or r["title"].startswith("Vuelo"):
                errs.append(f"'{r['title']}' solo se mueve con permiso de ATLETA")
    return list(dict.fromkeys(errs))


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
        text, changes = None, []
        try:
            what = "Lo que ha saltado:\n" + "\n".join(f"- {x[1]}" for x in new) if new else "Repaso pedido a mano."
            text, changes, _ = coach.think(coach.chat_prompt("", coach.history(6), EVENT.format(what=what), whole=True), guard)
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
