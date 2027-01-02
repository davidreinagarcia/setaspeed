"""Formato unico de sesion. El coach escribe una linea (SPEC_DOC) y de aqui sale todo lo demas, siempre igual:
titulo, descripcion, km, minutos y pasos de Garmin. El juego calcula nivel y jefe a partir de eso (reino.difficulty)."""
import re

import config
import store

EASY_S_KM = round(config.PACE_10K + 94)
QUALITY = {"threshold", "vo2max", "race_pace", "test", "race"}
RUN = QUALITY | {"easy", "aerobic", "long"}
KINDS = RUN | {"gym_upper", "gym_lower", "rest"}
NAME = {"threshold": "Umbral", "vo2max": "VO2max", "race_pace": "Ritmo 10K", "test": "Test", "race": "Carrera", "easy": "Suave", "aerobic": "Aeróbico", "long": "Tirada larga"}
SIM = "Carrera simulada"
# margen alrededor del ritmo de 10K de hoy, en s/km: fuera de esto el coach se ha equivocado
_P = round(config.PACE_10K)
PACE_OK = {k: (_P + a, _P + b) for k, (a, b) in {"threshold": (-15, 40), "vo2max": (-40, 15), "race_pace": (-25, 15), "test": (-45, 20), "race": (-45, 40), "long": (-15, 110)}.items()}

SPEC_DOC = """SESION (campo "spec"): UNA linea de texto. De ella salen solos titulo, grafica, explicacion por tramos, minutos y reloj: no los escribas.
suave 9 +6r | nota   6 rectas de 20 s al final (o +6c, 6 cuestas de 10 s). Tambien aerobico y tirada
tirada 14 fin4@4:10-4:20   los ultimos 4 km a ese ritmo
umbral 5x1km@4:05-4:10 r90 fc178   series con 90 s de trote; fc es el tope de pulso, opcional. Tambien vo2 y ritmo10k
umbral 20min@4:05-4:12   continuo
ritmo10k 3x2km@3:48-3:54 r90 + 4x400m@3:35-3:42 r60 b180   2 o 3 bloques, 180 s entre ellos
cuestas 8x90s r150   por esfuerzo, sin ritmo
test 5 · carrera 10 · simulada 5   a tope, en km. simulada (5, 8 o 10): solo cuando lo diga CARRERA SIMULADA
torso 45: Press banca 3x8, Remo 3x10, Plancha 3x40 s   fuerza, minutos y de 3 a 10 ejercicios. Tambien pierna y core
bonus suave 5   opcional: delante de un suave, torso, pierna o core. Si no la hace, no pasa nada
descanso
Ritmos rapido-lento por km, 15 s de margen como mucho. Calentar 15 min y soltar 10 ya van incluidos en las series.
Trabajo duro total: umbral hasta 45 min, vo2 y cuestas 28, ritmo10k 40.
Nota tras "|": opcional, una frase con lo que la grafica no dice, en castellano con tildes y sin guiones largos."""


def sec(p):
    m = re.fullmatch(r"(\d):([0-5]\d)", str(p).strip())
    if not m:
        raise ValueError(f"ritmo no válido: {p}")
    return int(m[1]) * 60 + int(m[2])


def _num(v, lo, hi, name):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
        raise ValueError(f"{name} debe estar entre {lo} y {hi}, no {v!r}")
    return v


def _pace(v, kind):
    if not isinstance(v, list) or len(v) != 2:
        raise ValueError("pace debe ser [rapido, lento]")
    a, b = sorted(map(sec, v))
    lo, hi = PACE_OK[kind]
    if a < lo or b > hi or b - a > 15:
        raise ValueError(f"ritmo {v} fuera de lo razonable para {kind}")
    return a, b


def _txt(s):
    return " ".join(str(s or "").replace("—", ",").replace("–", ",").split())[:300]


def _g(x):
    return f"{x:g}".replace(".", ",")


def _mm(s):
    return f"{s // 60}:{s % 60:02d}"


WORDS = {"suave": "easy", "aerobico": "aerobic", "tirada": "long", "umbral": "threshold", "vo2": "vo2max", "vo2max": "vo2max", "ritmo10k": "race_pace", "cuestas": "vo2max",
         "test": "test", "simulada": "test", "carrera": "race", "torso": "gym_upper", "core": "gym_upper", "pierna": "gym_lower", "descanso": "rest"}
N, MM = r"(\d+(?:[.,]\d+)?)", r"(\d:[0-5]\d)"


def _f(x):
    v = float(x.replace(",", "."))
    return int(v) if v == int(v) else v


def parse(line):
    """La linea del coach -> ficha. Lo que no se entiende es un error: nunca se ignora."""
    head, _, note = str(line).partition("|")
    free = re.match(r"\s*bonus:?\s+", head, re.I)
    if free:
        head = head[free.end():]
    word, _, rest = head.strip().partition(" ")
    word = word.lower().rstrip(":").translate(str.maketrans("áéíóú", "aeiou"))
    if word not in WORDS:
        raise ValueError(f"no empieza por un tipo conocido: {str(line)[:60]!r}")
    spec, rest = {"kind": WORDS[word], "note": note.strip()}, rest.strip()
    if free:
        if spec["kind"] in QUALITY | {"rest", "long"}:
            raise ValueError("bonus solo vale con suave, aerobico o fuerza: lo importante no es opcional")
        spec["bonus"] = True

    def full(rx, s, how):
        m = re.fullmatch(rx, s.strip(), re.I)
        if not m:
            raise ValueError(f"no entiendo {s.strip()!r} en {word}: escribe {how}")
        return m
    if word == "descanso":
        full("", rest, "solo descanso, y la nota tras |")
    elif spec["kind"].startswith("gym"):
        m = full(r"(\d+)\s*(?:min)?\s*:\s*(.+)", rest, "minutos: ejercicio, ejercicio, ejercicio")
        spec |= {"min": int(m[1]), "exercises": [e.strip() for e in re.split(r",\s+", m[2]) if e.strip()]} | ({"focus": "core"} if word == "core" else {})
    elif word in ("test", "carrera", "simulada"):
        spec |= {"km": _f(full(N + r"\s*(?:km|k)?", rest, "los km")[1])} | ({"sim": True} if word == "simulada" else {})
    elif spec["kind"] in ("easy", "aerobic", "long"):
        m = full(N + rf"\s*(?:km)?(?:\s*\+\s*(\d+)\s*(r(?:ectas)?|c(?:uestas)?))?(?:\s*fin\s*{N}\s*(?:km)?\s*@\s*{MM}\s*-\s*{MM})?", rest, "km, y si acaso +6r, +6c o fin4@4:10-4:20")
        spec |= {"km": _f(m[1])} | ({"strides" if m[3][0].lower() == "r" else "climbs": int(m[2])} if m[2] else {}) | ({"finish": {"km": _f(m[4]), "pace": [m[5], m[6]]}} if m[4] else {})
    else:
        for key, rx in (("hr_cap", r"\s+fc\s*(\d+)\b"), ("set_rest_s", r"\s+b\s*(\d+)\s*s?\b")):
            if m := re.search(rx, rest, re.I):
                spec[key], rest = int(m[1]), rest[:m.start()] + rest[m.end():]
        sets = []
        for b in rest.split("+"):
            m = full(rf"(?:(\d+)\s*x\s*)?{N}\s*(km|min|m|s)(?:\s*@\s*{MM}\s*-\s*{MM})?(?:\s+r\s*(\d+)\s*s?)?", b, "8x90s r150" if word == "cuestas" else "5x1km@4:05-4:10 r90")
            n, v, u = int(m[1] or 1), _f(m[2]), m[3].lower()
            if n > 1 and not m[6]:
                raise ValueError(f"falta la recuperacion en {b.strip()!r}, por ejemplo r90")
            if bool(m[4]) == (word == "cuestas"):
                raise ValueError("las cuestas van sin ritmo" if m[4] else f"falta el ritmo en {b.strip()!r}, por ejemplo @4:05-4:10")
            sets.append({"reps": n, "work": {"km": v / 1000 if u == "m" else v} if u in ("km", "m") else {"min": v / 60 if u == "s" else v}} | ({"rest_s": int(m[6])} if m[6] else {}) | ({"pace": [m[4], m[5]]} if m[4] else {}))
        spec |= {"sets": sets} | ({"hill": True} if word == "cuestas" else {})
    return spec


def build(spec):
    """La sesion de _build, con su etiqueta si es opcional."""
    if isinstance(spec, str):
        spec = parse(spec)
    row = _build(spec)
    return row | {"title": "Bonus: " + row["title"]} if spec.get("bonus") else row


def _build(spec):
    """Linea (o ficha ya leida) -> fila de plan_sessions (sin fecha). Lanza ValueError con un motivo que el agente pueda corregir."""
    if isinstance(spec, str):
        spec = parse(spec)
    if not isinstance(spec, dict) or spec.get("kind") not in KINDS:
        raise ValueError(f"kind no válido: {spec.get('kind') if isinstance(spec, dict) else spec!r}")
    k, note = spec["kind"], _txt(spec.get("note"))
    row = {"kind": k, "description": note, "km_target": None, "min_target": None, "steps": None}
    if k == "rest":
        return row | {"title": "Descanso", "description": note or "Descanso."}
    if k.startswith("gym"):
        ex = [_txt(e).replace(",", " y") for e in spec.get("exercises") or []]
        if not 3 <= len(ex) <= 10:
            raise ValueError("fuerza necesita de 3 a 10 ejercicios")
        t = "Core y torso" if spec.get("focus") == "core" else "Gym: tren " + ("superior" if k == "gym_upper" else "inferior")
        return row | {"title": t, "min_target": round(_num(spec.get("min"), 15, 90, "min")), "description": f"{t.split(': ')[-1].capitalize()}: {', '.join(ex)}." + (f" {note}" if note else "")}
    if k in ("easy", "aerobic", "long"):
        km, n, fin = _num(spec.get("km"), 3, 24, "km"), int(_num(spec.get("strides") or 0, 0, 10, "strides")), spec.get("finish")
        up = int(_num(spec.get("climbs") or 0, 0, 10, "climbs"))
        if bool(fin) + bool(n) + bool(up) > 1:
            raise ValueError("elige final rápido, rectas o cuestas cortas, solo una cosa")
        mins, title = km * EASY_S_KM / 60, f"{NAME[k]} {_g(km)} km"
        if fin:
            f, (a, b) = _num(fin.get("km"), 1, km - 3, "finish.km"), _pace(fin.get("pace"), "long")
            steps = [{"type": "warmup", "dist_m": round((km - f) * 1000), "hr": [config.EASY_LO, config.EASY_HI]}, {"type": "interval", "dist_m": round(f * 1000), "pace": store.P(_mm(a), _mm(b)), "name": "Final rápido"}]
            mins, title = (km - f) * EASY_S_KM / 60 + f * (a + b) / 120, f"{title} (últimos {_g(f)} a {_mm(a)}-{_mm(b)})"
        elif n:
            steps, title = store.easy_strides(km, n), f"{title} + {n} rectas"
        elif up:
            steps, title = store.easy_hills(km, up), f"{title} + {up} cuestas cortas"
        else:
            steps = store.easy(km, target=k != "easy")
        return row | {"title": title, "km_target": km, "min_target": round(mins), "steps": steps}
    if k in ("test", "race"):
        km, sim = _num(spec.get("km"), 1, 21.1, "km"), spec.get("sim") is True
        if sim and (k != "test" or km not in (5, 8, 10)):
            raise ValueError("una carrera simulada es kind test y de 5, 8 o 10 km")
        steps = [{"type": "warmup", "sec": 1200 if k == "test" else 900}, {"type": "interval", "dist_m": round(km * 1000), "name": f"{_g(km)}K a tope"}, {"type": "cooldown", "sec": 600}]
        return row | {"title": f"{SIM if sim else NAME[k]} {_g(km)}K a tope", "km_target": round(km + 5, 1), "min_target": round((steps[0]["sec"] + 600 + km * 225) / 60), "steps": steps}
    hill, sets = bool(spec.get("hill")), spec.get("sets") or [{f: spec.get(f) for f in ("reps", "work", "rest_s", "pace")}]
    if not isinstance(sets, list) or not 1 <= len(sets) <= 3 or not all(isinstance(s, dict) for s in sets):
        raise ValueError("sets debe tener de 1 a 3 bloques")
    if hill and k != "vo2max":
        raise ValueError("hill solo vale con kind vo2max")
    between = int(_num(spec.get("set_rest_s") or 180, 60, 360, "set_rest_s"))
    steps, names, hard, km, total = [{"type": "warmup", "sec": 900}], [], 0, 0, 0
    for i, s in enumerate(sets):
        reps, w = int(_num(s.get("reps"), 1, 20, "reps")), s.get("work") or {}
        rest = int(_num(s.get("rest_s") if reps > 1 else s.get("rest_s") or 60, 20, 240, "rest_s"))
        if hill:
            a, b = 285, 285  # solo para estimar distancia: en cuesta se va por esfuerzo
        else:
            a, b = _pace(s.get("pace"), k)
        if "km" in w and not hill:
            d = _num(w["km"], 0.2, 6, "work.km")
            work, each, label = {"dist_m": round(d * 1000)}, d * (a + b) / 2, f"{round(d * 1000)} m"
        else:
            d = _num(w.get("min"), 0.5, 30, "work.min")
            work, each, label = {"sec": round(d * 60)}, d * 60, f"{_g(d)} min" if d >= 1 else f"{round(d * 60)} s"
        run = {"type": "interval", **work, **({"hill": True, "name": "Cuesta"} if hill else {"pace": store.P(_mm(a), _mm(b))})}
        steps += [{"type": "repeat", "n": reps, "steps": [run, {"type": "recovery", "sec": rest}]}] if reps > 1 else [run]
        if i < len(sets) - 1:
            steps.append({"type": "recovery", "sec": between})
        jog = reps * rest * (reps > 1) + between * (i < len(sets) - 1)
        hard, km, total = hard + reps * each / 60, km + reps * each / ((a + b) / 2) + jog / EASY_S_KM, total + reps * each + jog
        names.append((f"{reps}x{label}" if reps > 1 else f"{label} seguidos") + (" en cuesta" if hill else f" @ {_mm(a)}-{_mm(b)}/km") + "|" + (_mm(rest) if reps > 1 else ""))
    top = {"threshold": 45, "vo2max": 28, "race_pace": 40}[k]
    if hard > top:
        raise ValueError(f"{hard:.0f} min de trabajo duro es demasiado para {k} (tope {top})")
    steps.append({"type": "cooldown", "sec": 600})
    cap = f" FC sin pasar de {int(_num(spec['hr_cap'], config.EASY_HI, config.HR_MAX + 5, 'hr_cap'))}." if spec.get("hr_cap") else ""
    rests = [x.split("|")[1] for x in names if x.split("|")[1]]
    how = (f"{' y '.join(dict.fromkeys(rests))} de {'bajada al trote' if hill else 'trote'} entre series." if rests else "") + (f" {_mm(between)} entre bloques." if len(sets) > 1 else "")
    return row | {"title": f"{NAME[k]} " + " + ".join(x.split("|")[0] for x in names), "km_target": round(km + 1500 / EASY_S_KM), "min_target": round((1500 + total) / 60),
                  "description": f"{how}{cap}".strip() + (f" {note}" if note else ""), "steps": steps}


def infer(kind, title):
    """Pasos de una sesion de calidad escrita a mano, a partir de su titulo (5x1000 m @ 3:40-3:46/km). None si no se entiende."""
    m = re.search(r"(\d+)\s?x\s?(\d+(?:[.,]\d+)?)\s?(m|min|km)\b.*?(\d:\d\d)(?:\s?(?:-|a)\s?(\d:\d\d))?", title or "")
    if kind not in QUALITY or not m:
        return None
    n, q, u, a, b = int(m[1]), float(m[2].replace(",", ".")), m[3], m[4], m[5] or m[4]
    return store.quality(n, {"sec": round(q * 60)} if u == "min" else {"dist_m": round(q * (1000 if u == "km" else 1))}, {"sec": 120}, (a, b))
