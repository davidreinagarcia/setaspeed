"""Operaciones con Garmin Connect: construir workouts desde pasos propios, enviar, retirar, vaciar."""
from datetime import date, timedelta

from garminconnect import Garmin  # noqa: E402

import config  # noqa: E402
from garminconnect.workout import (  # noqa: E402
    RunningWorkout, WorkoutSegment, ExecutableStep, RepeatGroup, ConditionType, TargetType, StepType,
)

TOKENS = config.TOKENS
_client = None


def client():
    global _client
    if _client is None:
        c = Garmin(email='', password='', return_on_mfa=False)
        c.login(TOKENS)
        _client = c
    return _client


def reset_client():
    global _client
    _client = None


NO_TARGET = {"workoutTargetTypeId": TargetType.NO_TARGET, "workoutTargetTypeKey": "no.target", "displayOrder": 1}
STEP_KEYS = {"warmup": (StepType.WARMUP, 1), "cooldown": (StepType.COOLDOWN, 2), "interval": (StepType.INTERVAL, 3),
             "recovery": (StepType.RECOVERY, 4)}


def _target(s):
    if s.get("pace"):
        lo, hi = s["pace"]
        return ({"workoutTargetTypeId": TargetType.PACE_ZONE, "workoutTargetTypeKey": "pace.zone", "displayOrder": 6}, lo, hi)
    # El pulso va como nota (_step), no como objetivo: Garmin vibraria en cada cuesta y eso no se puede apagar
    return (NO_TARGET, None, None)


def _step(s, order, child=False, n=0):
    tid, disp = STEP_KEYS[s["type"]]
    if s.get("dist_m"):
        end = {"conditionTypeId": ConditionType.DISTANCE, "conditionTypeKey": "distance", "displayOrder": 3, "displayable": True}
        val = float(s["dist_m"])
    else:
        end = {"conditionTypeId": ConditionType.TIME, "conditionTypeKey": "time", "displayOrder": 2, "displayable": True}
        val = float(s.get("sec", 600))
    tt, v1, v2 = _target(s)
    kw = dict(stepOrder=order, stepType={"stepTypeId": tid, "stepTypeKey": s["type"], "displayOrder": disp},
              endCondition=end, endConditionValue=val, targetType=tt)
    note = []
    if s.get("hr"):
        note.append("pulso {:.0f}-{:.0f}".format(*s["hr"]))  # formato fijo: lo lee el reloj (watch/campo)
    if child:
        kw["childStepId"] = order
        note.append(f"{n} series")  # lo lee la pantalla de entreno del reloj (watch/campo): el reloj no sabe cuantas hay
    if note:
        kw["description"] = ", ".join(note)
    if v1 is not None:
        kw["targetValueOne"] = v1
        kw["targetValueTwo"] = v2
    return ExecutableStep(**kw)


def build(title, desc, steps, est_sec):
    out = []
    for i, s in enumerate(steps, 1):
        if s["type"] == "repeat":
            kids = [_step(k, j, child=True, n=s["n"]) for j, k in enumerate(s["steps"], 1)]
            out.append(RepeatGroup(
                stepOrder=i, stepType={"stepTypeId": StepType.REPEAT, "stepTypeKey": "repeat", "displayOrder": 6},
                numberOfIterations=s["n"], workoutSteps=kids,
                endCondition={"conditionTypeId": ConditionType.ITERATIONS, "conditionTypeKey": "iterations", "displayOrder": 7, "displayable": False},
                endConditionValue=float(s["n"])))
        else:
            out.append(_step(s, i))
    return RunningWorkout(
        workoutName=title[:80], description=(desc or "")[:500], estimatedDurationInSecs=int(est_sec),
        workoutSegments=[WorkoutSegment(segmentOrder=1, sportType={"sportTypeId": 1, "sportTypeKey": "running", "displayOrder": 1},
                                        workoutSteps=out)])


def send_session(row, steps):
    """Sube el workout y lo programa en su fecha. Devuelve (workout_id, schedule_id)."""
    c = client()
    est = (row["min_target"] or 45) * 60
    import store
    import zonas
    with store.conn() as db:  # el reloj recibe el pulso suave de hoy, no el del dia en que se escribio el plan
        steps = zonas.fresh(steps, zonas.at(db))
    res = c.upload_running_workout(build(row["title"], row["description"], steps, est))
    wid = res.get("workoutId")
    if not wid:
        raise RuntimeError(f"Garmin no devolvio workoutId: {str(res)[:200]}")
    sch = c.schedule_workout(wid, row["date"]) or {}
    return str(wid), str(sch.get("workoutScheduleId") or sch.get("id") or "")


def unsend(workout_id, schedule_id):
    c = client()
    if schedule_id:
        try:
            c.unschedule_workout(schedule_id)
        except Exception:
            pass
    if workout_id:
        try:
            c.delete_workout(workout_id)
        except Exception:
            pass


def scheduled_items(months_back=0, months_fwd=3):
    """Entradas del calendario Garmin: lista de dicts {id, workoutId, date}."""
    c = client()
    today = date.today()
    seen, out = set(), []
    for k in range(-months_back, months_fwd + 1):
        y, m = today.year, today.month + k
        while m > 12:
            y, m = y + 1, m - 12
        while m < 1:
            y, m = y - 1, m + 12
        if (y, m) in seen:
            continue
        seen.add((y, m))
        data = c.get_scheduled_workouts(y, m)
        for it in (data.get("calendarItems") or []):
            if it.get("workoutId"):
                out.append({"id": it.get("id"), "workoutId": it.get("workoutId"), "date": it.get("date")})
    return out


def library_preview():
    """Workouts de la biblioteca Garmin que se pueden borrar: todos los que no estan programados de hoy en adelante."""
    c = client()
    today = date.today().isoformat()
    keep = {str(i["workoutId"]) for i in scheduled_items() if (i["date"] or "") >= today}
    lib = c.get_workouts(0, 500)
    dele, kept = [], []
    for w in lib:
        item = {"id": str(w["workoutId"]), "name": w.get("workoutName"), "sport": (w.get("sportType") or {}).get("sportTypeKey")}
        (kept if item["id"] in keep else dele).append(item)
    return {"delete": dele, "keep": kept}


def library_purge(ids):
    c = client()
    ok, fail = 0, []
    for i in ids:
        try:
            c.delete_workout(i)
            ok += 1
        except Exception as e:  # noqa: BLE001
            fail.append({"id": i, "error": str(e)[:120]})
    return {"deleted": ok, "failed": fail}
