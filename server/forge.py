"""Fragua Nocturna: los dias de descanso. La medalla depende SOLO de haber descansado; la noche se cuenta, nunca se premia ni se castiga."""
import statistics
from datetime import date, timedelta

QUIET = {"walking", "casual_walking", "yoga", "breathwork", "stretching", "meditation"}  # moverse asi tambien es descansar
MIN_MIN = 10
SLEEP_H = 7
NAMES = {"running": "carrera", "cycling": "bici", "mountain_biking": "bici", "swimming": "natación", "hiking": "monte", "strength_training": "fuerza", "core": "core"}


def broke(c, day):
    """La actividad que se cargo el descanso, o None."""
    for r in c.execute("SELECT activity_type,duration_seconds,distance_meters FROM activities WHERE date=? ORDER BY duration_seconds DESC", (day,)):
        t = (r[0] or "").lower()
        if t not in QUIET and (r[1] or 0) >= MIN_MIN * 60:
            km = (r[2] or 0) / 1000
            return f"{NAMES.get(t, 'actividad')}, " + (f"{km:.1f} km".replace(".", ",") if km >= 1 else f"{r[1] / 60:.0f} min")
    return None


def embers(c, day):
    """Lo que dejo la noche anterior a `day`. None si el reloj no la ha contado."""
    r = c.execute("SELECT sleep_duration_s,hrv_last_night_avg,hrv_status,resting_hr FROM daily_metrics WHERE date=?", (day,)).fetchone()
    if not r or not r[0]:
        return None
    import party
    wild = day in party.mornings(c)
    h, m = divmod(round(r[0] / 60), 60)
    out = [{"id": "zancada", "name": "Sueño", "lit": r[0] >= SLEEP_H * 3600, "why": f"{h} h {m:02d} min"}]
    if r[1] and r[2]:
        ok = r[2] == "BALANCED"
        out.insert(0, {"id": "calma", "name": "Variabilidad", "lit": ok, "why": f"{r[1]} ms, {'en tu rango' if ok else 'fuera de tu rango'}"})
    a = (date.fromisoformat(day) - timedelta(days=28)).isoformat()
    base = [x[0] for x in c.execute("SELECT resting_hr FROM daily_metrics WHERE date>=? AND date<? AND resting_hr>0", (a, day))]
    if r[3] and len(base) >= 10:
        mid = round(statistics.median(base))
        out.append({"id": "polvora", "name": "Pulso en reposo", "lit": r[3] <= mid + 2, "why": f"{r[3]} ppm, lo normal es {mid}"})
    if wild:
        for x in out:
            x["why"] += ". Fue la fiesta, no cuenta"
    return out


def attach(c, r, d):
    if r["kind"] != "rest":
        return d
    today, b = date.today().isoformat(), broke(c, r["date"])
    past = [x[0] for x in c.execute("SELECT DISTINCT date FROM plan_sessions WHERE kind='rest' AND status!='skipped' AND date<?", (today,))]
    d["forge"] = {"state": "broken" if b else "kept" if r["date"] < today else "open", "broke": b,
                  "medals": sum(not broke(c, x) for x in past), "of": len(past), "embers": embers(c, r["date"]) if r["date"] <= today else None}
    return d
