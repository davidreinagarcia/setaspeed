"""Lo que pasa solo, sin cron: entreno nuevo -> se baja, se juzga y se analiza; primera noche del dia -> revision de la mañana."""
import json
import threading
import time
import urllib.request
from datetime import date, datetime

import coach
import config
import garmin_ops
import garmin_watch
import store
import lead
import overload
import planner
import sync
import watch_night

STATE = config.DATA / "scheduler.json"


def notify(text):
    """Opcional: copia por Telegram. El mensaje ya esta en el chat de la app."""
    if not (text and config.TELEGRAM_TOKEN and config.TELEGRAM_CHAT):
        return
    try:
        data = json.dumps({"chat_id": config.TELEGRAM_CHAT, "text": text[:4000]}).encode()
        urllib.request.urlopen(urllib.request.Request(f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}/sendMessage", data=data,
                                                      headers={"Content-Type": "application/json"}), timeout=20).read()
    except OSError as e:
        planner.log(f"telegram: {type(e).__name__}")


def load():
    try:
        return json.loads(STATE.read_text())
    except (OSError, ValueError):
        return {}


def extras():
    """Fuerza, tiempo, cuestas, sensores y zonas. Si algo falla, lo demas sigue."""
    import hills
    import loads
    import sensors
    import zonas
    try:
        client = garmin_ops.client()
    except Exception as e:  # noqa: BLE001
        planner.log(f"extras: {e!r}")
        return
    for name, run in (("fuerza", lambda c: loads.sync(c, client, client.get_activities(0, 20))), ("sensores", lambda c: sensors.sync_day(c, client)),
                      ("tiempo", lambda c: sensors.sync_runs(c, client, 3)), ("cuestas", lambda c: hills.sync(c, client, 3)), ("zonas", lambda c: zonas.sync(c, client, 3))):
        try:
            with store.conn() as c:
                run(c)
        except Exception as e:  # noqa: BLE001
            planner.log(f"{name}: {e!r}")


def provisional():
    """Resumen con la noche que manda la cara del reloj, sin tocar el plan: el reajuste espera a la de Garmin."""
    if garmin_watch.night_in() or not watch_night.claim():
        return
    coach.metrics(force=True)
    coach.summary(force=True)


def workouts(new):
    """Primero el exceso (su mensaje hace de analisis); si no lo hay, analisis normal."""
    out = overload.run("entreno")
    if out:
        notify(out["text"])
    for aid in new:
        try:
            notify(coach.analyze_activity(aid))
        except Exception as e:  # noqa: BLE001
            planner.log(f"analisis {aid}: {e!r}")


def morning():
    out = overload.run("manana")
    if not out:  # un solo mensaje por mañana
        text = lead.run()
        out = text and {"text": text}
    if out:
        notify(out["text"])
    coach.metrics(force=True)
    coach.summary()


def tick():
    provisional()
    st = load()
    up = garmin_watch.device()[1]
    key = up and up.isoformat(timespec="seconds")
    if key and key != st.get("upload"):
        first = "upload" not in st
        new = sync.activities(2)
        sync.nights(2)
        extras()
        if not first:
            workouts(new)
        st["upload"] = key
        STATE.write_text(json.dumps(st))
    today = date.today().isoformat()
    if datetime.now().hour >= config.MORNING and st.get("morning") != today and garmin_watch.night_in():
        st["morning"] = today  # antes de pensar: si algo falla no se repite en bucle
        STATE.write_text(json.dumps(st))
        morning()


def loop():
    while True:
        try:
            tick()
        except Exception as e:  # noqa: BLE001
            planner.log(f"vigilante: {e!r}")
        time.sleep(config.EVERY_MIN * 60)


def start():
    threading.Thread(target=loop, daemon=True).start()
