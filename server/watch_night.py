"""La noche segun el reloj: la cara de Garmin la manda al despertar, sin esperar a Garmin Connect (/widget/noche, sin la clave de la app, con la suya: server.watch_key).

Es provisional: no lleva ni HRV ni horas de sueño y nunca se escribe en daily_metrics. En cuanto llega la noche de Garmin, manda esa.
"""
import hmac
from datetime import date

from flask import Blueprint, jsonify, request

import config
import store

PATH = "/widget/noche"
# campo del reloj: (columna, minimo, maximo, obligatorio)
FIELDS = {"n": ("score", 1, 100, True), "b": ("battery", 0, 100, False), "m": ("battery_low", 0, 100, False), "h": ("hr_low", 25, 150, False), "s": ("stress", 0, 100, False)}
bp = Blueprint("watch_night", __name__)


def init():
    with store.conn() as c:
        c.execute("CREATE TABLE IF NOT EXISTS watch_nights(date TEXT PRIMARY KEY, score INTEGER NOT NULL, battery INTEGER, battery_low INTEGER, hr_low INTEGER, stress INTEGER, "
                  "told INTEGER NOT NULL DEFAULT 0, at TEXT NOT NULL DEFAULT (datetime('now')))")


def key():
    return config.WATCH_KEY


def parse(d):
    """Valores validos, o None. Nada que no sea un entero en su rango entra en la base de datos."""
    if not isinstance(d, dict) or set(d) - set(FIELDS):
        return None
    out = {}
    for k, (col, lo, hi, must) in FIELDS.items():
        v = d.get(k)
        if v is None and not must:
            out[col] = None
        elif type(v) is int and lo <= v <= hi:
            out[col] = v
        else:
            return None
    return out


@bp.post(PATH)
def receive():
    if not key() or not hmac.compare_digest(request.headers.get("X-Clave", "").encode(), key().encode()):
        return jsonify(error="No"), 403
    v = parse(request.get_json(silent=True)) if (request.content_length or 0) <= 1024 else None
    if not v:
        return jsonify(error="Datos no validos"), 400
    with store.conn() as c:  # repetir el envio solo actualiza la misma noche
        c.execute("INSERT INTO watch_nights(date,score,battery,battery_low,hr_low,stress) VALUES(:d,:score,:battery,:battery_low,:hr_low,:stress) ON CONFLICT(date) DO UPDATE SET "
                  "score=:score,battery=:battery,battery_low=:battery_low,hr_low=:hr_low,stress=:stress", {"d": date.today().isoformat(), **v})
    return jsonify(ok=True)


def today(c=None):
    if c is None:
        with store.conn() as c:
            return today(c)
    return c.execute("SELECT * FROM watch_nights WHERE date=?", (date.today().isoformat(),)).fetchone()


def claim():
    """True una sola vez por noche: quien lo recibe hace el resumen provisional."""
    with store.conn() as c:
        return c.execute("UPDATE watch_nights SET told=1 WHERE date=? AND told=0", (date.today().isoformat(),)).rowcount == 1


def line(c):
    """Una linea para el coach, o None."""
    r = today(c)
    if not r:
        return None
    n = c.execute("SELECT AVG(sleep_score) a,COUNT(sleep_score) k FROM daily_metrics WHERE date>=date(?,'-28 days') AND date<?", (r["date"], r["date"])).fetchone()
    bits = [f"nota de sueño {r['score']} de 100" + (f" (su normal {n['a']:.0f})" if n["k"] >= 7 else "")]
    for k, t in (("battery", "Body Battery al despertar {}"), ("battery_low", "minimo de la noche {}"), ("hr_low", "pulso minimo {}"), ("stress", "estres medio {}")):
        if r[k] is not None:
            bits.append(t.format(r[k]))
    return "NOCHE DE HOY, PROVISIONAL (directa del reloj): " + ", ".join(bits) + ". Faltan HRV y horas de sueño: no las inventes ni las des por malas"
