"""Esquema de la base de datos y pasos de Garmin."""
import json
import sqlite3
from datetime import date, timedelta

import config

DB = str(config.DATA / "training.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS activities (
  activity_id TEXT PRIMARY KEY, date TEXT, name TEXT, activity_type TEXT, duration_seconds REAL, distance_meters REAL, avg_heart_rate INTEGER,
  max_heart_rate INTEGER, calories INTEGER, training_load REAL, training_effect_aerobic REAL, training_effect_label TEXT, rpe INTEGER,
  splits_json TEXT, hr_zones_json TEXT, analysis TEXT, analyzed_at TEXT, raw_json TEXT, source TEXT DEFAULT 'garmin', lap_splits_json TEXT
);
CREATE TABLE IF NOT EXISTS daily_metrics (
    date TEXT PRIMARY KEY,
    steps INTEGER,
    resting_hr INTEGER,
    calories_total INTEGER,
    calories_active INTEGER,
    intensity_minutes_moderate INTEGER,
    intensity_minutes_vigorous INTEGER,
    stress_avg INTEGER,
    stress_max INTEGER,
    body_battery_charged INTEGER,
    body_battery_drained INTEGER,
    body_battery_high INTEGER,
    body_battery_low INTEGER,
    spo2_avg REAL,
    spo2_lowest REAL,
    respiration_avg REAL,
    stats_raw_json TEXT,
    sleep_duration_s INTEGER,
    deep_sleep_s INTEGER,
    light_sleep_s INTEGER,
    rem_sleep_s INTEGER,
    awake_sleep_s INTEGER,
    sleep_score INTEGER,
    sleep_avg_hr INTEGER,
    sleep_raw_json TEXT,
    hrv_last_night_avg INTEGER,
    hrv_weekly_avg INTEGER,
    hrv_status TEXT,
    hrv_raw_json TEXT,
    readiness_score INTEGER,
    readiness_level TEXT,
    readiness_feedback TEXT,
    readiness_sleep_factor_pct INTEGER,
    readiness_hrv_factor_pct INTEGER,
    readiness_acwr_factor_pct INTEGER,
    readiness_stress_factor_pct INTEGER,
    readiness_recovery_time_h REAL,
    readiness_raw_json TEXT,
    vo2max_running REAL,
    vo2max_cycling REAL,
    training_status_code INTEGER,
    training_status_raw_json TEXT,
    fetched_at TEXT
);
CREATE TABLE IF NOT EXISTS plan_sessions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  date TEXT NOT NULL,
  kind TEXT NOT NULL,
  title TEXT NOT NULL,
  description TEXT,
  km_target REAL,
  min_target INTEGER,
  steps_json TEXT,
  status TEXT NOT NULL DEFAULT 'planned',   -- planned | sent | done | skipped
  garmin_workout_id TEXT,
  garmin_schedule_id TEXT,
  sent_at TEXT,
  note TEXT,
  updated_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_plan_date ON plan_sessions(date);
CREATE TABLE IF NOT EXISTS blocked_days (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  start_date TEXT NOT NULL,
  end_date TEXT NOT NULL,
  reason TEXT NOT NULL,
  note TEXT,
  status TEXT NOT NULL DEFAULT 'pending',   -- pending | replanning | done | error
  agent_summary TEXT,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS undos (id INTEGER PRIMARY KEY, at TEXT, items TEXT, status TEXT DEFAULT 'on');
CREATE TABLE IF NOT EXISTS plan_changelog (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  at TEXT, source TEXT, summary TEXT
);
"""


def conn():
    c = sqlite3.connect(DB, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    return c


def init():
    with conn() as c:
        c.executescript(SCHEMA)


# ---------- pasos de Garmin (formato propio, ver garmin_ops.build) ----------
def pace(mmss):
    m, s = mmss.split(":")
    return 1000.0 / (int(m) * 60 + int(s))


def P(fast, slow):  # rango de ritmo "m:ss" -> m/s (lento, rapido)
    return [round(pace(slow), 4), round(pace(fast), 4)]


def easy(km, hr=(config.EASY_LO, config.EASY_HI), target=True):
    """target=False: rodaje sin objetivo de FC (los suaves van libres, ATLETA no quiere alerta de FC)."""
    st = {"type": "interval", "dist_m": km * 1000, "name": "Rodaje"}
    if target:
        st["hr"] = list(hr)
    return [st]


def easy_strides(km, n=6):
    return [{"type": "warmup", "dist_m": (km - 1.2) * 1000, "hr": [config.EASY_LO, config.EASY_HI]},
            {"type": "repeat", "n": n, "steps": [
                {"type": "interval", "sec": 20, "pace": P(config.mmss(config.PACE_10K - 26), config.mmss(config.PACE_10K - 11))},
                {"type": "recovery", "sec": 60}]},
            {"type": "cooldown", "dist_m": 300}]


def easy_hills(km, n=6):
    """Cuestas de 10 s al final de un suave: fuerza sin impacto. Por esfuerzo, y se baja andando."""
    return [{"type": "warmup", "dist_m": (km - 1.5) * 1000, "hr": [140, 155]},
            {"type": "repeat", "n": n, "steps": [
                {"type": "interval", "sec": 10, "hill": True, "name": "Cuesta corta"},
                {"type": "recovery", "sec": 90}]},
            {"type": "cooldown", "dist_m": 500}]


def quality(reps, work, rec, pace_rng, wu=900, cd=600):
    w = {"type": "interval", "pace": P(*pace_rng)}
    w.update(work)
    r = {"type": "recovery"}
    r.update(rec)
    return [{"type": "warmup", "sec": wu},
            {"type": "repeat", "n": reps, "steps": [w, r]},
            {"type": "cooldown", "sec": cd}]
