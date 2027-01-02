"""Todo lo personal sale de athlete.toml (ver athlete.example.toml). Nada del atleta va escrito en el codigo."""
import os
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILE = Path(os.environ.get("REINO_CONFIG", ROOT / "athlete.toml"))
if not FILE.exists():  # pruebas y primer arranque
    FILE = ROOT / "athlete.example.toml"
_C = tomllib.loads(FILE.read_text())


def _get(section, key):
    return _C[section][key]


def secs(txt):
    """'39:30' -> 2370."""
    out = 0
    for part in str(txt).split(":"):
        out = out * 60 + int(part)
    return out


def mmss(sec):
    sec = int(round(sec))
    return f"{sec // 60}:{sec % 60:02d}"


NAME = _get("athlete", "name")
ABOUT = _get("athlete", "about")
GOAL_10K_S = secs(_get("goal", "target_10k"))
PACE_10K = secs(_get("goal", "current_10k")) / 10  # s/km
REF_DATE = str(_get("goal", "reference_date"))
TEST_DATE = str(_get("goal", "test_date"))
HR_MAX = _get("heart", "max")
LT_HR = _get("heart", "threshold")
EASY_LO = _get("heart", "easy_low")
EASY_HI = _get("heart", "easy_high")
SECOND_QUALITY_KM = _get("load", "second_quality_km")

DATA = Path(os.environ.get("REINO_DATA", ROOT / _get("paths", "data"))).expanduser()
LOGS = DATA / "logs"
CTX = DATA / "notes"  # profile.md y coach_notes.md: lo que el coach sabe del atleta
TOKENS = str(Path(_get("garmin", "tokens")).expanduser())
SKILL = Path(_get("paths", "skill")).expanduser()
if not SKILL.is_absolute():
    SKILL = ROOT / SKILL
REFERENCES = SKILL / "references"
KNOWLEDGE = REFERENCES / "knowledge"

AGENT_PRESET = _get("agent", "preset")
AGENT_COMMAND = _get("agent", "command")
AGENT_MODEL = _get("agent", "model")

HOST = _get("server", "host")
PORT = _get("server", "port")
PASSWORD = _get("server", "password")
WATCH_KEY = _C["server"].get("watch_key", "")  # vacia: el reloj no puede mandar la noche
PUBLIC_URL = _get("server", "public_url").rstrip("/") or f"http://localhost:{PORT}"
MORNING = _get("schedule", "morning_hour")
EVERY_MIN = _get("schedule", "check_every_min")
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT = os.environ.get("TELEGRAM_CHAT_ID", "")

for d in (DATA, LOGS, CTX):
    d.mkdir(parents=True, exist_ok=True)


def goal_line():
    return f"objetivo 10K en {mmss(GOAL_10K_S)} o menos (referencia {REF_DATE})"


def personalize(text):
    """La unica sustitucion de cara al modelo: los prompts dicen ATLETA."""
    return text.replace("ATLETA", NAME)
