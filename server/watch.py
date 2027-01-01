"""Sincronizar a demanda: la app abre Garmin Connect en el iPhone y aqui se espera la subida nueva y se traen noche y entrenos."""
import subprocess
import threading
import time

from flask import Blueprint, jsonify, request

import athlete
import garmin_ops
import garmin_watch
import planner
import scheduler
import sync

bp = Blueprint("watch", __name__, url_prefix="/api/entreno/reino/watch")
LOCK = threading.Lock()


def pull():
    """Noche al momento; los entrenos (y su analisis) siguen por detras."""
    subprocess.run(athlete.SYNC_CMD, timeout=80, capture_output=True, check=True)
    threading.Thread(target=lambda: scheduler.workouts(sync.activities(2)), daemon=True).start()


@bp.post("/pull")
def check():
    """since: momento (ms) en que ATLETA toco el boton. done cuando el reloj ha subido algo despues."""
    since = (request.get_json(silent=True) or {}).get("since")
    if not isinstance(since, (int, float)) or isinstance(since, bool) or not 0 <= time.time() - since / 1000 < 3600:
        return jsonify(error="Vuelve a tocar el botón de sincronizar"), 400
    if not LOCK.acquire(blocking=False):
        return jsonify(done=False, busy=True)
    try:
        up = garmin_watch.device()[1]
        done = bool(up and up.timestamp() >= since / 1000 - 15)
        if done:
            pull()
        return jsonify(done=done, last_upload=up and up.isoformat(timespec="seconds"), night=garmin_watch.night_in())
    except Exception as e:  # noqa: BLE001
        garmin_ops.reset_client()
        planner.log(f"sincronizar a demanda: {e!r}")
        return jsonify(error="Garmin no contesta. Prueba en un momento."), 502
    finally:
        LOCK.release()
