"""Volver atras de verdad: cada cambio del plan guarda como estaba cada sesion, y se devuelve sin agente si ATLETA lo pide con una frase clara."""
import json
import re
from datetime import date, datetime, timedelta

import planner
import store

FIELDS = ("date", "kind", "title", "description", "km_target", "min_target", "steps_json", "status")
DOW = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
SAY = re.compile(r"(por favor )?((deshaz|deshacer|deshazlo|revierte|revertir)( (eso|todo|lo ultimo|el ultimo cambio|los ultimos cambios|el cambio|los cambios|lo que has (hecho|cambiado)))?"
                 r"|(dejalo|dejamelo|ponlo|vuelve|vuelvelo|devuelvelo|deja el plan|devuelve el plan|vuelve a poner el plan|pon el plan|quiero el plan)( todo)?( a)? como estaba( antes)?"
                 r"|(recupera|recuperame|devuelveme|restaura)( todo)? el plan)( por favor)?")


def diff(before, now, ids):
    """Lo necesario para devolver esas sesiones. was=None: no existia."""
    return [{"id": i, "was": {k: before[i][k] for k in FIELDS} if i in before else None, "now": {k: now[i][k] for k in ("date", "title", "status")}} for i in sorted(ids)]


def save(c, before, touched):
    now = {r["id"]: dict(r) for r in c.execute("SELECT * FROM plan_sessions")}
    ids = {i for i in now if i not in before} | {i for i in touched if i in before and any(now[i][k] != before[i][k] for k in FIELDS)}
    if ids:
        c.execute("INSERT INTO undos(at,items) VALUES(?,?)", (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), json.dumps(diff(before, now, ids), ensure_ascii=False)))


def revert(c, items):
    """Devuelve lo que siga igual que se dejo y no haya pasado. (lo que hay que quitar de Garmin, ids devueltos)"""
    today, gone, back = date.today().isoformat(), [], []
    for u in reversed(items):
        r, w = c.execute("SELECT * FROM plan_sessions WHERE id=?", (u["id"],)).fetchone(), u["was"]
        same = r and r["date"] == u["now"]["date"] and r["title"] == u["now"]["title"] and (r["status"] == "skipped") == (u["now"]["status"] == "skipped") and r["status"] != "done"
        if not same or (w or r)["date"] < today:
            continue
        if r["garmin_workout_id"] or r["garmin_schedule_id"]:
            gone.append((r["id"], r["garmin_workout_id"], r["garmin_schedule_id"], False))
        if w is None:
            c.execute("UPDATE plan_sessions SET status='skipped',garmin_workout_id=NULL,garmin_schedule_id=NULL WHERE id=?", (r["id"],))
            continue
        c.execute("UPDATE plan_sessions SET " + ",".join(k + "=?" for k in FIELDS) + ",garmin_workout_id=NULL,garmin_schedule_id=NULL,sent_at=NULL,updated_at=datetime('now') WHERE id=?",
                  (*[("planned" if k == "status" and w[k] == "sent" else w[k]) for k in FIELDS], r["id"]))
        back.append(r["id"])
    return gone, back


def told(now, back):
    return [f"{DOW[date.fromisoformat(now[i]['date']).weekday()]} {int(now[i]['date'][8:])}/{int(now[i]['date'][5:7])}: vuelve {now[i]['title']}" for i in sorted(back, key=lambda i: now[i]["date"])
            if now[i]["kind"] != "rest" and now[i]["status"] != "skipped"]


def last(c, n=1):
    return c.execute("SELECT * FROM undos WHERE status='on' ORDER BY id DESC LIMIT ?", (n,)).fetchall()


def lines(c):
    """Para la ficha: que cambio y como estaba, de los ultimos 14 dias."""
    since, out = (date.today() - timedelta(days=14)).isoformat(), []
    for r in last(c, 4):
        if r["at"][:10] >= since:
            was = [f"{u['was']['date'][5:]} {u['was']['title']}" + (f" ({u['was']['km_target']:g} km)" if u["was"]["km_target"] else "") for u in json.loads(r["items"]) if u["was"] and u["was"]["kind"] != "rest" and u["was"]["status"] != "skipped"]
            out.append(f"[{r['id']}] {r['at'][:16]}, antes habia: " + "; ".join(was[:12]) + (f" y {len(was) - 12} mas" if len(was) > 12 else ""))
    return out


def run(uid=None):
    """Deshace ese cambio, o el ultimo. Con PLAN_LOCK cogido por quien llama. Devuelve los cambios contados, o None si no hay nada que deshacer."""
    import coach
    with store.conn() as c:
        r = c.execute("SELECT * FROM undos WHERE id=? AND status='on'", (uid,)).fetchone() if uid else next(iter(last(c)), None)
        if not r:
            return None
        gone, back = revert(c, json.loads(r["items"]))
        c.execute("UPDATE undos SET status='off' WHERE id=?", (r["id"],))
        c.execute("INSERT INTO plan_changelog(at,source,summary) VALUES(datetime('now'),'deshacer',?)", (f"deshecho el cambio {r['id']}: sesiones {back}"[:1500],))
        now = {x["id"]: dict(x) for x in c.execute("SELECT * FROM plan_sessions")}
    bad = len(planner.garmin_sync(gone))
    for d in sorted({now[i]["date"] for i in back if now[i]["status"] != "skipped"}):
        bad += coach.SEND(d, d)[1] if coach.SEND else 0
    return told(now, back) + (["El reloj no se ha enterado de todo. Vuelve a enviarlo más tarde."] if bad else [])


def quick(message):
    """(respuesta, cambios, humor) si pide volver atras con una frase clara; None si trae algo mas."""
    import party
    if not SAY.fullmatch(re.sub(r"[¡!.,¿?]", "", party.plain(message)).strip()):
        return None
    with store.conn() as c:
        u = next(iter(last(c)), None)
        f = c.execute("SELECT date,datetime(at,'localtime') at FROM parties WHERE status='on' ORDER BY at DESC LIMIT 1").fetchone()
    if f and f["date"] >= date.today().isoformat() and (not u or f["at"] > u["at"]):  # lo ultimo fue apuntar una fiesta
        return party.stop(f["date"])
    with planner.PLAN_LOCK:
        out = run()
    if out is None:
        return None  # nada guardado: que lo hable con el coach
    return ("Hecho, **el plan vuelve a como estaba** antes del último cambio." if out else "He mirado y no queda nada que devolver: esos días ya han pasado o los has cambiado después."), out, ""

