"""La app entera: API, ficheros de app/ y el vigilante de Garmin. Arranque: python server/server.py"""
import hmac
import json
import mimetypes
import threading
import time
from datetime import date, timedelta

from flask import Flask, jsonify, request, send_from_directory

import athlete
import coach
import config
import scheduler
import generator
import garmin_ops as g
import pact
import pmc  # noqa: F401  (registra su ruta en reino.bp)
import comida
import forge
import overload
import party
import echoes  # noqa: F401  (registra su ruta en reino.bp)
import fun
import watch
import watch_night
import planner
import reino
import shoes  # noqa: F401  (registra sus rutas en reino.bp)
import siege
import store
import zonas

app = Flask(__name__)
mimetypes.add_type("application/manifest+json", ".webmanifest")
PUBLIC = "/widget/plan.json"  # sin clave: lo minimo del plan para widget y reloj
app.before_request(time.tzset)  # sigue la zona del host (boton ATL/ALC) sin reiniciar
store.init()
generator.init()
pact.init()
siege.init()
overload.init()
party.init()
watch_night.init()
app.register_blueprint(reino.bp)
app.register_blueprint(overload.bp)
app.register_blueprint(party.bp)
app.register_blueprint(watch.bp)
app.register_blueprint(watch_night.bp)
app.register_blueprint(fun.bp)
LOCK = threading.Lock()
ZONES_AT = {"at": 0}


@app.before_request
def zones_up_to_date():
    if time.time() - ZONES_AT["at"] > 3600:
        ZONES_AT["at"] = time.time()
        athlete.zones()


@app.before_request
def guard():
    if request.method == "GET" and request.path == PUBLIC or request.path == watch_night.PATH:  # la noche lleva su propia clave
        return None
    if config.PASSWORD:
        a = request.authorization
        if not a or not hmac.compare_digest((a.password or "").encode(), config.PASSWORD.encode()):
            return "Necesita clave", 401, {"WWW-Authenticate": 'Basic realm="Setaspeed"'}
    elif request.host.rsplit(":", 1)[0] not in ("127.0.0.1", "localhost", config.PUBLIC_URL.split("//")[-1].rsplit(":", 1)[0]):
        return "Sin clave solo se entra por localhost o server.public_url", 403  # corta el DNS rebinding
    origin = request.headers.get("Origin")  # una web ajena no puede escribir con la sesion del navegador
    if request.method != "GET" and origin and origin.split("//")[-1] not in (request.host, config.PUBLIC_URL.split("//")[-1]):
        return "Origen no permitido", 403
    return None


@app.after_request
def headers(r):
    r.headers.setdefault("Cache-Control", "no-cache")
    r.headers.setdefault("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'self'")
    return r


@app.get(PUBLIC)
def widget_public():
    return reino.widget_feed()


@app.get("/")
@app.get("/<path:name>")
def static_app(name="index.html"):
    return send_from_directory(config.ROOT / "app", name)


RUN_KINDS = {"threshold", "vo2max", "race_pace", "aerobic", "easy", "long", "test", "race"}


def pace_txt(sec_per_km):
    if not sec_per_km:
        return None
    s = round(sec_per_km)
    return f"{s // 60}:{s % 60:02d}"


def activity_for(c, d):
    r = c.execute("SELECT activity_id,name,duration_seconds,distance_meters,avg_heart_rate,max_heart_rate,training_load,"
                  "training_effect_label,training_effect_aerobic FROM activities WHERE date=? AND activity_type='running' "
                  "ORDER BY distance_meters DESC LIMIT 1", (d,)).fetchone()
    if not r:
        return None
    km = (r["distance_meters"] or 0) / 1000
    return {"activity_id": r["activity_id"], "name": r["name"], "km": round(km, 2), "min": round((r["duration_seconds"] or 0) / 60),
            "pace": pace_txt(r["duration_seconds"] / km) if km else None, "hr": r["avg_heart_rate"], "max_hr": r["max_heart_rate"],
            "tl": round(r["training_load"] or 0), "te": r["training_effect_label"], "te_aerobic": r["training_effect_aerobic"]}


def row_out(c, r):
    d = dict(r)
    d.pop("steps_json", None)
    d["has_steps"] = bool(r["steps_json"])
    act = activity_for(c, r["date"]) if r["kind"] in RUN_KINDS and r["date"] <= date.today().isoformat() else None
    d["activity"] = act
    d["done"] = bool(act) or r["status"] == "done"
    return comida.attach(c, r, party.attach(c, r, siege.attach(c, r, forge.attach(c, r, pact.attach(c, r, reino.decorate(c, r, d))))))


@app.get("/api/entreno/health")
def health():
    return jsonify(ok=True)


@app.get("/api/entreno/plan")
def plan():
    a = request.args.get("from") or (date.today() - timedelta(days=45)).isoformat()
    b = request.args.get("to") or (date.today() + timedelta(days=100)).isoformat()
    with store.conn() as c:
        rows = c.execute("SELECT * FROM plan_sessions WHERE date BETWEEN ? AND ? ORDER BY status='skipped',date,id", (a, b)).fetchall()
        blocks = c.execute("SELECT * FROM blocked_days WHERE status!='removed' AND end_date>=? AND start_date<=? ORDER BY start_date", (a, b)).fetchall()
        out = [row_out(c, r) for r in rows]
        have = {r["date"] for r in rows if r["kind"] in RUN_KINDS}
        for ar in c.execute("SELECT activity_id,date FROM activities WHERE activity_type='running' AND date BETWEEN ? AND ? ORDER BY date", (a, b)).fetchall():
            if ar["date"] in have:
                continue
            act = activity_for(c, ar["date"])
            out.append({"id": "a" + str(act["activity_id"]), "date": ar["date"], "kind": "logged", "title": act["name"], "description": "",
                        "km_target": None, "min_target": None, "status": "done", "has_steps": False, "activity": act, "done": True, **reino.logged_level(c, act)})
            have.add(ar["date"])
        out.sort(key=lambda x: x["date"])
        return jsonify(today=date.today().isoformat(), sessions=out, blocks=[dict(x) for x in blocks])


@app.get("/api/entreno/session/<sid>")
def session(sid):
    with store.conn() as c:
        if sid.startswith("a"):
            ar = c.execute("SELECT date FROM activities WHERE activity_id=?", (sid[1:],)).fetchone()
            if not ar:
                return jsonify(error="no existe"), 404
            act = activity_for(c, ar["date"])
            out = {"id": sid, "date": ar["date"], "kind": "logged", "title": act["name"], "description": "", "status": "done",
                   "steps": None, "activity": act, "done": True}
        else:
            r = c.execute("SELECT * FROM plan_sessions WHERE id=?", (int(sid),)).fetchone()
            if not r:
                return jsonify(error="no existe"), 404
            out = row_out(c, r)
            out["steps"] = zonas.fresh(json.loads(r["steps_json"]), zonas.at(c, min(r["date"], date.today().isoformat()))) if r["steps_json"] else None
        act = out["activity"]
        if act:
            row = c.execute("SELECT lap_splits_json,raw_json,activity_id,avg_heart_rate FROM activities WHERE activity_id=?", (act["activity_id"],)).fetchone()
            import sensors
            import hills
            out["hills"] = hills.get(c, act["activity_id"])
            out["sensors"] = sensors.one(c, row, sensors.threshold(c))
            laps = []
            try:
                for i, lp in enumerate(json.loads(row[0] or "{}").get("lapDTOs", []), 1):
                    sp = lp.get("averageSpeed") or 0
                    laps.append({"n": i, "m": round(lp.get("distance") or 0), "sec": round(lp.get("duration") or 0),
                                 "pace": pace_txt(1000 / sp) if sp else None, "hr": round(lp.get("averageHR") or 0),
                                 "max_hr": round(lp.get("maxHR") or 0), "type": lp.get("intensityType"),
                                 "flat": pace_txt(hills.lap_pace(lp)) if hills.lap_note(lp) else None, "up": round((lp.get("elevationGain") or 0) - (lp.get("elevationLoss") or 0))})
            except Exception:  # noqa: BLE001
                pass
            out["laps"] = laps
            out["analysis"] = coach.clean_analysis(c.execute("SELECT analysis FROM activities WHERE activity_id=?", (act["activity_id"],)).fetchone()[0])
        return jsonify(out)


@app.post("/api/entreno/session/<int:sid>/status")
def set_status(sid):
    body = request.get_json(force=True, silent=True) or {}
    st = body.get("status")
    if st not in ("planned", "done", "skipped"):
        return jsonify(error="estado no valido"), 400
    with store.conn() as c:
        r = c.execute("SELECT status FROM plan_sessions WHERE id=?", (sid,)).fetchone()
        if not r:
            return jsonify(error="no existe"), 404
        # si ya esta enviada a Garmin y se vuelve a "planned", se conserva "sent"
        if st == "planned" and r["status"] == "sent":
            st = "sent"
        c.execute("UPDATE plan_sessions SET status=?, note=COALESCE(?,note), updated_at=datetime('now') WHERE id=?",
                  (st, body.get("note"), sid))
    return jsonify(ok=True)


def _send_rows(rows):
    sent, errors = [], []
    for r in rows:
        try:
            wid, sch = g.send_session(r, json.loads(r["steps_json"]))
            with store.conn() as c:
                c.execute("UPDATE plan_sessions SET status='sent',garmin_workout_id=?,garmin_schedule_id=?,sent_at=datetime('now'),"
                          "updated_at=datetime('now') WHERE id=?", (wid, sch, r["id"]))
            sent.append({"id": r["id"], "date": r["date"], "title": r["title"]})
        except Exception as e:  # noqa: BLE001
            g.reset_client()
            errors.append({"id": r["id"], "date": r["date"], "error": str(e)[:200]})
    return sent, errors


def _send_range(a, b):
    """Carreras planificadas de [a, b] que caen en los proximos 14 dias."""
    b = min(b, (date.today() + timedelta(days=13)).isoformat())
    with LOCK:
        with store.conn() as c:
            rows = c.execute("SELECT * FROM plan_sessions WHERE date BETWEEN ? AND ? AND status='planned' AND steps_json IS NOT NULL AND kind NOT LIKE 'gym%' ORDER BY date", (a, b)).fetchall()
        sent, errors = _send_rows(rows)
    return len(sent), len(errors)


generator.SEND = coach.SEND = _send_range


@app.post("/api/entreno/garmin/send")
def garmin_send():
    body = request.get_json(force=True, silent=True) or {}
    days = max(1, min(int(body.get("days", 14)), 30))
    a, b = date.today().isoformat(), (date.today() + timedelta(days=days - 1)).isoformat()
    with LOCK, store.conn() as c:
        rows = c.execute("SELECT * FROM plan_sessions WHERE date BETWEEN ? AND ? AND status='planned' AND steps_json IS NOT NULL "
                         "AND kind NOT LIKE 'gym%' ORDER BY date", (a, b)).fetchall()
        blocked = c.execute("SELECT start_date,end_date FROM blocked_days WHERE status!='removed'").fetchall()
    rows = [r for r in rows if not any(x["start_date"] <= r["date"] <= x["end_date"] for x in blocked)]
    with LOCK:
        sent, errors = _send_rows(rows)
    return jsonify(range=[a, b], sent=sent, errors=errors, skipped_already_sent=0)


@app.post("/api/entreno/garmin/unsend/<int:sid>")
def garmin_unsend(sid):
    with LOCK, store.conn() as c:
        r = c.execute("SELECT * FROM plan_sessions WHERE id=?", (sid,)).fetchone()
        if not r:
            return jsonify(error="no existe"), 404
        g.unsend(r["garmin_workout_id"], r["garmin_schedule_id"])
        c.execute("UPDATE plan_sessions SET status='planned',garmin_workout_id=NULL,garmin_schedule_id=NULL,sent_at=NULL,"
                  "updated_at=datetime('now') WHERE id=?", (sid,))
    return jsonify(ok=True)


@app.post("/api/entreno/blocks")
def block_add():
    body = request.get_json(force=True, silent=True) or {}
    try:
        a, b = date.fromisoformat(body["start"]), date.fromisoformat(body["end"])
    except Exception:  # noqa: BLE001
        return jsonify(error="fechas no validas"), 400
    reason = (body.get("reason") or "").strip()
    if b < a or b < date.today() or (b - a).days > 60 or reason not in ("viaje", "enfermedad", "lesion", "trabajo", "otro"):
        return jsonify(error="datos no validos"), 400
    with store.conn() as c:
        if c.execute("SELECT 1 FROM blocked_days WHERE status IN ('pending','replanning')").fetchone():
            return jsonify(error="Hay un reajuste en curso, espera a que termine"), 409
        cur = c.execute("INSERT INTO blocked_days(start_date,end_date,reason,note,status,created_at) VALUES(?,?,?,?, 'pending', datetime('now'))",
                        (a.isoformat(), b.isoformat(), reason, (body.get("note") or "")[:300]))
        bid = cur.lastrowid
    planner.start(bid)
    return jsonify(id=bid, status="pending")


@app.get("/api/entreno/blocks/<int:bid>")
def block_get(bid):
    with store.conn() as c:
        r = c.execute("SELECT * FROM blocked_days WHERE id=?", (bid,)).fetchone()
    return (jsonify(dict(r)) if r else (jsonify(error="no existe"), 404))


@app.delete("/api/entreno/blocks/<int:bid>")
def block_del(bid):
    with store.conn() as c:
        r = c.execute("SELECT * FROM blocked_days WHERE id=?", (bid,)).fetchone()
        if not r:
            return jsonify(error="no existe"), 404
        if r["status"] in ("pending", "replanning"):
            return jsonify(error="Hay un reajuste en curso, espera a que termine"), 409
        c.execute("UPDATE blocked_days SET status='removed',agent_summary=NULL WHERE id=?", (bid,))
    planner.start(bid, removed=True)
    return jsonify(ok=True)


@app.get("/api/entreno/metrics")
def metrics_get():
    try:
        return jsonify(coach.metrics(force=request.args.get("refresh") == "1"))
    except Exception as e:  # noqa: BLE001
        return jsonify(error=str(e)[:200]), 502


@app.get("/api/entreno/summary")
def summary_get():
    return jsonify(coach.cached_summary() or {})


@app.post("/api/entreno/summary")
def summary_refresh():
    try:
        return jsonify(coach.summary(force=True))
    except Exception as e:  # noqa: BLE001
        return jsonify(error=str(e)[:200]), 502


@app.get("/api/entreno/chat")
def chat_get():
    return jsonify(messages=coach.history(), pending=coach.BUSY["on"])


@app.post("/api/entreno/chat")
def chat_post():
    body = request.get_json(force=True, silent=True) or {}
    try:
        ok = coach.post(body.get("message", ""))
    except ValueError as e:
        return jsonify(error=str(e)), 400
    return (jsonify(pending=True), 202) if ok else (jsonify(error="El búho sigue con tu mensaje anterior"), 409)


@app.delete("/api/entreno/chat")
def chat_clear():
    coach.clear()
    return jsonify(ok=True)


@app.post("/api/entreno/activity/<aid>/analysis")
def activity_analysis(aid):
    try:
        return jsonify(analysis=coach.analyze_activity(aid))
    except ValueError as e:
        return jsonify(error=str(e)), 404
    except Exception as e:  # noqa: BLE001
        return jsonify(error="No he podido analizarlo: " + str(e)[:100]), 502


@app.get("/api/entreno/garmin/library")
def library():
    try:
        return jsonify(g.library_preview())
    except Exception as e:  # noqa: BLE001
        g.reset_client()
        return jsonify(error=str(e)[:200]), 502


@app.post("/api/entreno/garmin/library/purge")
def purge():
    # Recalcula la lista en el servidor: solo se borra lo que NO esta programado de hoy en adelante.
    with LOCK:
        prev = g.library_preview()
        ids = [w["id"] for w in prev["delete"]]
        res = g.library_purge(ids)
        with store.conn() as c:
            # sesiones pasadas que apuntaban a workouts borrados: limpiar el enlace
            for i in ids:
                c.execute("UPDATE plan_sessions SET garmin_workout_id=NULL,garmin_schedule_id=NULL "
                          "WHERE garmin_workout_id=? AND date<?", (i, date.today().isoformat()))
    return jsonify(res | {"kept": len(prev["keep"])})


if __name__ == "__main__":
    if config.HOST not in ("127.0.0.1", "localhost") and not config.PASSWORD:
        raise SystemExit("Pon server.password en athlete.toml antes de abrir la app a la red.")
    coach.recover()
    scheduler.start()
    print(f"Setaspeed en http://{config.HOST}:{config.PORT}", flush=True)
    app.run(host=config.HOST, port=config.PORT, threaded=True)
