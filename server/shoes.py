"""Armario de zapatillas. La verdad vive en training.db; Garmin se sincroniza detras (si falla, se reintenta)."""
import re
import threading
from datetime import date

from flask import jsonify, request

import garmin_ops as g
import store
from reino import QUALITY, bp

SCHEMA = """
CREATE TABLE IF NOT EXISTS shoes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  role TEXT,                               -- easy (rodajes) | hard (calidad) | NULL
  km_known INTEGER NOT NULL DEFAULT 1,     -- 0: ya tenia kilometros que no sabemos
  garmin_uuid TEXT,
  start_date TEXT NOT NULL,
  retired_at TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_shoes_role ON shoes(role) WHERE role IS NOT NULL;
CREATE TABLE IF NOT EXISTS activity_shoes (
  activity_id TEXT PRIMARY KEY,
  shoe_id INTEGER NOT NULL REFERENCES shoes(id),
  source TEXT NOT NULL,                    -- preset | manual | garmin
  synced INTEGER NOT NULL DEFAULT 0
);
"""
API = "/gear-service/gear"
SYNC_LOCK = threading.Lock()
HARD_NAME = re.compile(r"umbral|threshold|vo2|tempo|series|fartlek|sprint|interval|test|afinado|activacion|\d+\s?x\s?\d+", re.I)


def init():
    with store.conn() as c:
        c.executescript(SCHEMA)


# ---------------- Garmin ----------------
def dashed(u):
    u = u.replace("-", "")
    return f"{u[:8]}-{u[8:12]}-{u[12:16]}-{u[16:20]}-{u[20:]}"


def garmin_create(name, first_use, default):
    brand, _, model = name.partition(" ")
    r = g.client().client.post("connectapi", f"{API}/v2", api=True, json={
        "uuid": None, "gearType": "SHOES", "brand": brand, "model": model or name, "name": name, "firstUseDate": first_use, "maxUsageDate": None,
        "maxUsageDistanceMeters": 0, "maxUsageDurationSeconds": 0, "usageType": "DISTANCE", "notes": "Creada desde Setaspeed", "associatedActivityTypes": [{"activityTypeKey": "running", "defaultGear": True, "preferredGear": False}] if default else []})
    return r["uuid"].replace("-", "")


def garmin_status(uuid, retired):
    g.client().client.put("connectapi", f"{API}/v2/{dashed(uuid)}/status/{'RETIRED' if retired else 'ACTIVE'}")


def garmin_first_use(uuid, day):
    """Garmin exige la ficha entera al editar, asi que se lee, se cambia la fecha y se devuelve."""
    path = f"{API}/v2/{dashed(uuid)}"
    c = g.client().client
    c.put("connectapi", path, json={**c.connectapi(path), "firstUseDate": day})


def garmin_link(aid, uuid):
    """Deja uuid como unico calzado de la actividad."""
    c = g.client()
    have = {x["uuid"].replace("-", "") for x in c.get_activity_gear(aid) or [] if (x.get("gearTypeName") or "Shoes") == "Shoes"}
    if uuid not in have:
        c.add_gear_to_activity(uuid, aid)
    for old in have - {uuid}:
        c.remove_gear_from_activity(old, aid)


# ---------------- reglas ----------------
def role_for(kind, name):
    if kind:
        return "hard" if kind in QUALITY else "easy"
    return "hard" if HARD_NAME.search(name or "") else "easy"


def assign_presets(c):
    """Carreras nuevas sin zapatilla: la del tipo de sesion. Nunca toca carreras anteriores a la zapatilla."""
    roles = {r["role"]: r for r in c.execute("SELECT * FROM shoes WHERE role IS NOT NULL AND retired_at IS NULL")}
    n = 0
    for a in c.execute("SELECT a.activity_id,a.date,a.name FROM activities a LEFT JOIN activity_shoes s USING(activity_id) "
                       "WHERE a.activity_type='running' AND s.activity_id IS NULL ORDER BY a.date DESC LIMIT 60").fetchall():
        k = c.execute("SELECT kind FROM plan_sessions WHERE date=? AND kind!='rest' AND kind NOT LIKE 'gym%' LIMIT 1", (a["date"],)).fetchone()
        s = roles.get(role_for(k and k["kind"], a["name"]))
        if s and a["date"] >= s["start_date"]:
            n += c.execute("INSERT OR IGNORE INTO activity_shoes VALUES(?,?,'preset',0)", (a["activity_id"], s["id"])).rowcount
    return n


def sync():
    """Asigna presets y empuja a Garmin lo pendiente. Repetible sin duplicar."""
    with SYNC_LOCK:
        with store.conn() as c:
            new = assign_presets(c)
            c.commit()  # no retener la escritura mientras se habla con Garmin
            for s in c.execute("SELECT * FROM shoes WHERE garmin_uuid IS NULL AND retired_at IS NULL").fetchall():
                try:
                    c.execute("UPDATE shoes SET garmin_uuid=? WHERE id=?", (garmin_create(s["name"], s["start_date"], s["role"] == "easy"), s["id"]))
                    c.commit()
                except Exception as e:  # noqa: BLE001
                    print("zapatillas crear:", s["name"], e, flush=True)
                    g.reset_client()
            todo = c.execute("SELECT x.activity_id a,s.id,s.garmin_uuid u,a.date d,s.start_date FROM activity_shoes x JOIN shoes s ON s.id=x.shoe_id "
                             "JOIN activities a ON a.activity_id=x.activity_id WHERE x.synced=0 AND s.garmin_uuid IS NOT NULL ORDER BY a.date").fetchall()
        errors, moved = 0, set()
        for t in todo:
            try:
                if t["d"] < t["start_date"] and t["id"] not in moved:  # Garmin rechaza carreras anteriores al estreno; la primera es la mas antigua
                    garmin_first_use(t["u"], t["d"])
                    with store.conn() as c:
                        c.execute("UPDATE shoes SET start_date=? WHERE id=?", (t["d"], t["id"]))
                    moved.add(t["id"])
                garmin_link(t["a"], t["u"])
                with store.conn() as c:  # solo si no ha cambiado mientras tanto
                    c.execute("UPDATE activity_shoes SET synced=1 WHERE activity_id=? AND shoe_id=?", (t["a"], t["id"]))
            except Exception as e:  # noqa: BLE001
                errors += 1
                print("zapatillas enlazar:", t["a"], e, flush=True)
                g.reset_client()
        return {"assigned": new, "synced": len(todo) - errors, "errors": errors}


def sync_later():
    threading.Thread(target=sync, daemon=True).start()


# ---------------- API ----------------
def listing(c):
    return [dict(r) | {"km_known": bool(r["km_known"])} for r in c.execute(
        "SELECT s.id,s.name,s.role,s.km_known,s.start_date,s.retired_at,COUNT(a.activity_id) runs,ROUND(COALESCE(SUM(a.distance_meters),0)/1000,1) km,"
        "SUM(x.synced=0) pending FROM shoes s LEFT JOIN activity_shoes x ON x.shoe_id=s.id LEFT JOIN activities a ON a.activity_id=x.activity_id "
        "GROUP BY s.id ORDER BY s.retired_at IS NOT NULL, s.role IS NULL, s.id")]


@bp.get("/shoes")
def shoes_get():
    with store.conn() as c:
        return jsonify(shoes=listing(c), used={r[0]: r[1] for r in c.execute("SELECT activity_id,shoe_id FROM activity_shoes")})


def _role(v):
    if v not in ("easy", "hard", None):
        raise ValueError("uso no válido")
    return v


def _name(v):
    v = " ".join(str(v or "").split())
    if not 2 <= len(v) <= 40:
        raise ValueError("El nombre debe tener entre 2 y 40 letras")
    return v


@bp.post("/shoes")
def shoes_add():
    b = request.get_json(force=True, silent=True) or {}
    try:
        name, role = _name(b.get("name")), _role(b.get("role"))
    except ValueError as e:
        return jsonify(error=str(e)), 400
    with store.conn() as c:
        if role:
            c.execute("UPDATE shoes SET role=NULL WHERE role=?", (role,))
        c.execute("INSERT INTO shoes(name,role,km_known,start_date) VALUES(?,?,?,?)", (name, role, 0 if b.get("used") else 1, date.today().isoformat()))
    sync_later()
    return shoes_get()


@bp.patch("/shoes/<int:sid>")
def shoes_edit(sid):
    b = request.get_json(force=True, silent=True) or {}
    with store.conn() as c:
        s = c.execute("SELECT * FROM shoes WHERE id=?", (sid,)).fetchone()
        if not s:
            return jsonify(error="no existe"), 404
        try:
            if "name" in b:
                c.execute("UPDATE shoes SET name=? WHERE id=?", (_name(b["name"]), sid))
            if "role" in b:
                role = _role(b["role"])
                if role and s["retired_at"]:
                    return jsonify(error="Está jubilada"), 400
                if role:
                    c.execute("UPDATE shoes SET role=NULL WHERE role=?", (role,))
                c.execute("UPDATE shoes SET role=? WHERE id=?", (role, sid))
        except ValueError as e:
            return jsonify(error=str(e)), 400
        if "retired" in b:
            if b["retired"]:
                c.execute("UPDATE shoes SET retired_at=?,role=NULL WHERE id=?", (date.today().isoformat(), sid))
            else:
                c.execute("UPDATE shoes SET retired_at=NULL WHERE id=?", (sid,))
    if "retired" in b and s["garmin_uuid"]:
        try:
            garmin_status(s["garmin_uuid"], bool(b["retired"]))
        except Exception as e:  # noqa: BLE001
            print("zapatillas estado:", s["name"], e, flush=True)
            g.reset_client()
            return jsonify(error="Guardado aquí, pero Garmin no ha aceptado el cambio"), 502
    return shoes_get()


@bp.put("/activity/<int:aid>/shoe")
def shoe_set(aid):
    sid = (request.get_json(force=True, silent=True) or {}).get("shoe_id")
    with store.conn() as c:
        if not c.execute("SELECT 1 FROM activities WHERE activity_id=? AND activity_type='running'", (str(aid),)).fetchone() \
                or not isinstance(sid, int) or not c.execute("SELECT 1 FROM shoes WHERE id=?", (sid,)).fetchone():
            return jsonify(error="no existe"), 404
        c.execute("INSERT INTO activity_shoes VALUES(?,?,'manual',0) ON CONFLICT(activity_id) DO UPDATE SET shoe_id=excluded.shoe_id,source='manual',synced=0",
                  (str(aid), sid))
    sync_later()
    return shoes_get()


@bp.post("/shoes/sync")
def shoes_sync():
    return jsonify(sync())


init()
