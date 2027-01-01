"""Empujar la sincronizacion del reloj y saber si ha llegado la noche.

Garmin no ofrece ninguna orden que obligue al reloj a sincronizar: quien decide es el movil. Lo mas parecido es dejar un
envio pendiente en su cola (el mismo mecanismo que mandar un entreno). Aqui se reenvia un entreno que el reloj ya tiene, como
mucho un envio propio a la vez, y se retira al acabar. Puede no surtir efecto si el movil no tiene Garmin Connect despierto.
"""
import json
import time
from datetime import date, datetime

import config
import garmin_ops as g
import store

STATE = str(config.DATA / "watch_nudge.json")
QUEUE = "/device-service/devicemessage/messages"


def _load():
    try:
        with open(STATE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save(d):
    with open(STATE, "w") as f:
        json.dump(d, f)


def device():
    d = g.client().get_device_last_used() or {}
    ms = d.get("lastUsedDeviceUploadTime")
    return d.get("userDeviceId"), datetime.fromtimestamp(ms / 1000) if ms else None


def night_in():
    with store.conn() as c:
        r = c.execute("SELECT sleep_duration_s,hrv_last_night_avg FROM daily_metrics WHERE date=?", (date.today().isoformat(),)).fetchone()
    return bool(r and r[0])


def clean():
    """Retira de la cola solo el envio que puso nudge()."""
    mid = _load().get("id")
    if mid:
        try:
            g.client().client.request("DELETE", "connectapi", f"/device-service/devicemessage/message/{mid}", api=True)
        except Exception as e:  # noqa: BLE001
            if "404" not in str(e):  # si ya no esta, se entrego
                raise
        _save({})


def nudge():
    """Pone un envio en la cola del reloj. Devuelve True si lo ha puesto."""
    dev, _ = device()
    with store.conn() as c:
        r = c.execute("SELECT title,garmin_workout_id w FROM plan_sessions WHERE date>=? AND status='sent' AND garmin_workout_id IS NOT NULL ORDER BY date LIMIT 1",
                      (date.today().isoformat(),)).fetchone()
    if not dev or not r:
        return False
    clean()
    w = int(r["w"])
    c, mine = g.client(), {"deviceId": dev, "messageUrl": f"workout-service/workout/FIT/{w}", "messageType": "workouts", "messageName": r["title"],
                           "groupName": None, "priority": 1, "fileType": "FIT", "metaDataId": w}
    old = {m["messageId"] for m in c.connectapi(QUEUE)["messages"]}
    c.client.post("connectapi", QUEUE, json=[mine], api=True)
    new = [m["messageId"] for m in c.connectapi(QUEUE)["messages"] if m["messageId"] not in old and (m.get("metaData") or {}).get("metaDataId") == w]
    if new:
        _save({"id": new[0], "at": datetime.now().isoformat(timespec="seconds")})
    return bool(new)


def sync_now(wait_s=60, step=12):
    """Empuja, espera un poco y cuenta lo que ha pasado de verdad."""
    before = device()[1]
    asked, after, end = nudge(), before, time.time() + min(max(wait_s, 0), 180)
    try:
        while after == before and time.time() < end:
            time.sleep(step)
            after = device()[1]
    finally:
        if asked:
            clean()
    return {"nudge_queued": asked, "synced": after != before, "last_upload": after.isoformat(sep=" ", timespec="seconds") if after else None,
            "note": "Han llegado datos nuevos." if after != before else "El reloj no ha subido nada nuevo. Garmin no permite forzarlo desde fuera: abre Garmin Connect en el iPhone, cerca del reloj."}
