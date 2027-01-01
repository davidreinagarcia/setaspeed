"""Garmin Connect -> base de datos. Noches (sueño, HRV, pulso) y entrenos con sus vueltas.

Uso: python server/sync.py [--days N]     (la primera vez, --days 120 para que el coach tenga historia)
"""
import argparse
import json
import time
from datetime import date, datetime, timedelta

import garmin_ops as g
import store

RUNNING = {"running", "treadmill_running", "track_running", "trail_running", "indoor_running", "street_running"}


def _safe(fn, *a):
    try:
        return fn(*a)
    except Exception as e:  # noqa: BLE001
        print(f"  {fn.__name__}{a}: {str(e)[:120]}", flush=True)
        return None


def extract_stats(data):
    if not data:
        return {}
    return {
        "steps": data.get("totalSteps"),
        "resting_hr": data.get("restingHeartRate"),
        "calories_total": data.get("totalKilocalories"),
        "calories_active": data.get("activeKilocalories"),
        "intensity_minutes_moderate": data.get("moderateIntensityMinutes"),
        "intensity_minutes_vigorous": data.get("vigorousIntensityMinutes"),
        "stress_avg": data.get("averageStressLevel"),
        "stress_max": data.get("maxStressLevel"),
        "body_battery_charged": data.get("bodyBatteryChargedValue"),
        "body_battery_drained": data.get("bodyBatteryDrainedValue"),
        "body_battery_high": data.get("bodyBatteryHighestValue"),
        "body_battery_low": data.get("bodyBatteryLowestValue"),
        "spo2_avg": data.get("averageSpo2"),
        "spo2_lowest": data.get("lowestSpo2"),
        "respiration_avg": data.get("avgWakingRespirationValue"),
        "stats_raw_json": json.dumps(data, ensure_ascii=False),
    }


def extract_sleep(data):
    if not data or not data.get("dailySleepDTO"):
        return {}
    dto = data["dailySleepDTO"] or {}
    overall = ((dto.get("sleepScores") or {}).get("overall") or {})
    return {
        "sleep_duration_s": dto.get("sleepTimeSeconds"),
        "deep_sleep_s": dto.get("deepSleepSeconds"),
        "light_sleep_s": dto.get("lightSleepSeconds"),
        "rem_sleep_s": dto.get("remSleepSeconds"),
        "awake_sleep_s": dto.get("awakeSleepSeconds"),
        "sleep_score": overall.get("value"),
        "sleep_avg_hr": dto.get("avgHeartRate"),
        "sleep_raw_json": json.dumps(data, ensure_ascii=False),
    }


def extract_hrv(data):
    if not data or not data.get("hrvSummary"):
        return {}
    summary = data["hrvSummary"] or {}
    return {
        "hrv_last_night_avg": summary.get("lastNightAvg"),
        "hrv_weekly_avg": summary.get("weeklyAvg"),
        "hrv_status": summary.get("status"),
        "hrv_raw_json": json.dumps(data, ensure_ascii=False),
    }


def extract_readiness(data):
    if not data:
        return {}
    entry = data[0] if isinstance(data, list) else data
    if not entry:
        return {}
    return {
        "readiness_score": entry.get("score"),
        "readiness_level": entry.get("level"),
        "readiness_feedback": entry.get("feedbackLong"),
        "readiness_sleep_factor_pct": entry.get("sleepScoreFactorPercent"),
        "readiness_hrv_factor_pct": entry.get("hrvFactorPercent"),
        "readiness_acwr_factor_pct": entry.get("acwrFactorPercent"),
        "readiness_stress_factor_pct": entry.get("stressHistoryFactorPercent"),
        "readiness_recovery_time_h": entry.get("recoveryTime"),
        "readiness_raw_json": json.dumps(data, ensure_ascii=False),
    }


def extract_training_status(data):
    if not data:
        return {}
    vo2 = data.get("mostRecentVO2Max") or {}
    generic = vo2.get("generic") or {}
    cycling = vo2.get("cycling") or {}

    status_code = None
    latest = ((data.get("mostRecentTrainingStatus") or {})
              .get("latestTrainingStatusData") or {})
    if latest:
        first_device = next(iter(latest.values()), {})
        status_code = first_device.get("trainingStatus")

    return {
        "vo2max_running": generic.get("vo2MaxValue"),
        "vo2max_cycling": cycling.get("vo2MaxValue") if cycling else None,
        "training_status_code": status_code,
        "training_status_raw_json": json.dumps(data, ensure_ascii=False),
    }


def night(client, c, d):
    fields = {}
    for fn, ex in ((client.get_stats, extract_stats), (client.get_sleep_data, extract_sleep), (client.get_hrv_data, extract_hrv),
                   (client.get_training_readiness, extract_readiness), (client.get_training_status, extract_training_status)):
        fields.update(ex(_safe(fn, d)))
    fields = {k: v for k, v in fields.items() if v is not None}
    if not fields:
        return
    cols = ",".join(fields)
    keep = ",".join(f"{k}=excluded.{k}" for k in fields)  # solo se pisa lo que ha llegado: un dato bueno nunca se borra
    c.execute(f"INSERT INTO daily_metrics(date,{cols}) VALUES(?{',?' * len(fields)}) ON CONFLICT(date) DO UPDATE SET {keep}", (d, *fields.values()))


def nights(days):
    client = g.client()
    with store.conn() as c:
        for i in range(days):
            night(client, c, (date.today() - timedelta(days=i)).isoformat())
            c.commit()


def activities(days):
    """Entrenos nuevos de los ultimos `days` dias. Devuelve sus ids."""
    client, new, start = g.client(), [], 0
    since = (date.today() - timedelta(days=days)).isoformat()
    while True:
        batch = client.get_activities(start, 50)
        for a in batch:
            d, aid = (a.get("startTimeLocal") or "")[:10], str(a.get("activityId") or "")
            if d < since:
                return new
            kind = (a.get("activityType") or {}).get("typeKey") or ""
            with store.conn() as c:
                if not aid or c.execute("SELECT 1 FROM activities WHERE activity_id=?", (aid,)).fetchone():
                    continue
                detail = _safe(client.get_activity, aid) or {}
                laps = _safe(client.get_activity_splits, aid) or {}
                s = detail.get("summaryDTO") or {}
                pick = lambda *k: next((x for x in (a.get(k[0]), s.get(k[-1])) if x is not None), None)  # noqa: E731
                c.execute("INSERT INTO activities(activity_id,date,name,activity_type,duration_seconds,distance_meters,avg_heart_rate,max_heart_rate,training_load,"
                          "training_effect_aerobic,training_effect_label,rpe,lap_splits_json,calories,raw_json) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          (aid, d, a.get("activityName") or "Entreno", "running" if kind in RUNNING else kind, pick("duration"), pick("distance"),
                           pick("averageHR"), pick("maxHR"), pick("activityTrainingLoad"), pick("aerobicTrainingEffect", "trainingEffect"),
                           a.get("trainingEffectLabel") or s.get("trainingEffectLabel"), s.get("directWorkoutRpe"), json.dumps(laps) if laps.get("lapDTOs") else None,
                           pick("calories"), json.dumps(detail)))
                new.append(aid)
            time.sleep(0.5)
        if len(batch) < 50:
            return new
        start += 50


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--days", type=int, default=14)
    n = p.parse_args().days
    store.init()
    print(f"[{datetime.now():%F %T}] entrenos nuevos: {len(activities(n))}", flush=True)
    nights(min(n, 60))
    print("listo")
