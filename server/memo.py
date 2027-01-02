"""La libreta del coach: un md por tema en carpetas, con indice. El coach escribe una linea y el codigo hace el resto.

ROOT/<carpeta>/<nombre>.md lleva cabecera (resumen, desde, hasta, dicho) y, si hace falta, detalle. En cada mensaje solo viaja el resumen de
cada tema vigente; el detalle se carga si el mensaje lo nombra, si el encargo es largo o si el coach lo pide con need.
Lo caducado, lo borrado y cada version que se reescribe van a ROOT/archivo: nada se pierde y nada viejo llega al coach.
"""
import os
import re
import threading
from pathlib import Path  # noqa: F401  (lo usan las pruebas)
from datetime import date, datetime, timedelta

import config

ROOT = config.CTX / "memoria"
FOLDERS = {"normas": "como quiere que se hagan las cosas, siempre", "horario": "semestres, clases, dias y horas buenas o malas", "vida": "viajes, gente, trabajo, rutinas",
           "salud": "molestias, lesiones, alergias, sueño", "gustos": "sesiones, rutas y ejercicios que le van o no", "equipo": "gym, material, sitios donde entrena", "objetivos": "metas y carreras que quiere", "aprendido": "lo que a el le funciona o le falla, con dato y fecha"}
HOOK, BODY, MAX = 200, 1800, 60
OLD = 150               # dias sin tocar un tema sin fecha de fin para dudar de el
STOP = {"fecha", "atleta", "puede", "quiere", "prefiere", "entrenar", "correr", "entreno", "hasta", "desde", "tiene", "semana", "siempre", "mejor", "sobre", "cuando", "porque", "todos", "horario", "normas", "gustos", "equipo", "salud"}
LOCK = threading.RLock()

DOC = """LIBRETA ("memo" en el JSON, lista de lineas de texto): tu memoria sobre ATLETA. Apunta lo que siga importando dentro de unas semanas y no salga en el plan ni en Garmin: horarios del semestre, dias buenos, costumbres, normas, molestias que se repiten, material, metas. Lo de un solo dia o de esta semana, no.
"carpeta/nombre_corto | vigencia | resumen | detalle"
- carpeta: """ + ", ".join(FOLDERS) + """. Un tema por nota; para actualizarla, mismo nombre y entera (sustituye a la anterior). Mejor actualizar que abrir otra parecida.
- vigencia: siempre | 2027-08-20 (hasta) | 2027-01-11..2027-05-06. Si es de un semestre o una temporada, ponle fin aunque sea aproximado: al pasar se archiva sola.
- resumen: una frase con lo que decide (200 letras como mucho). Es lo unico que ves siempre. detalle: opcional, solo si no cabe; listas con \\n.
"x carpeta/nombre" la borra, si pide olvidarlo o ya no vale.
Si se compromete con una carrera o un dia, el resumen empieza por "FECHA FIJA 2027-04-10: 10K de..." con esa vigencia: solo esas fechas son intocables. aprendido/ la escribes tu, con datos; en las demas, solo lo que el ha dicho, nunca lo que supones. Lo nuevo manda sobre lo viejo: si se contradicen, corrige la nota. Las marcadas (+) tienen detalle que puedes pedir con need; las "sin confirmar" quiza han cambiado: preguntalo si decide algo. Si lo apuntado afecta al plan, adaptalo en la misma respuesta."""


def flat(s):
    return s.lower().translate(str.maketrans("áéíóúüñ", "aeiouun"))


def name_ok(n):
    m = re.fullmatch(r"([a-z]+)/([a-z0-9_]{2,40})", n)
    return bool(m) and m[1] in FOLDERS and m[2] != "index"


def load(p):
    """Nota -> dict, o None si el fichero no tiene la cabecera (lo escribio otra mano)."""
    m = re.match(r"---\n(.*?)\n---\n?(.*)", p.read_text(), re.S)
    h = dict(re.findall(r"(?m)^(\w+): *(.*)$", m[1])) if m else {}
    if not h.get("resumen"):
        return None
    for k in ("desde", "hasta", "dicho"):
        try:
            h[k] = date.fromisoformat(h[k]).isoformat() if h.get(k) else ""
        except ValueError:
            h[k] = ""
    return {"name": f"{p.parent.name}/{p.stem}", "resumen": h["resumen"][:HOOK * 2], "desde": h["desde"], "hasta": h["hasta"], "dicho": h["dicho"], "body": m[2].strip()}


def archive(p):
    d = ROOT / "archivo" / p.parent.name
    d.mkdir(parents=True, exist_ok=True)
    os.replace(p, d / f"{p.stem}__{datetime.now():%Y%m%d_%H%M%S_%f}.md")


def notes():
    """Las vigentes y las que estan por empezar. De paso archiva las caducadas."""
    out, today = [], date.today().isoformat()
    with LOCK:
        for f in FOLDERS:
            for p in sorted((ROOT / f).glob("*.md")):
                if p.stem == "index":
                    continue
                try:
                    n = load(p)
                except (OSError, UnicodeDecodeError):
                    continue
                if n and n["hasta"] and n["hasta"] < today:
                    archive(p)
                    index()
                elif n:
                    out.append(n)
    return out


def line(n):
    old = not n["hasta"] and n["dicho"] and not n["name"].startswith("normas/") and n["dicho"] < (date.today() - timedelta(days=OLD)).isoformat()
    when = [f"desde {n['desde']}"] if n["desde"] > date.today().isoformat() else []
    when += [f"hasta {n['hasta']}"] if n["hasta"] else []
    when += [f"sin confirmar desde {n['dicho']}"] if old else []
    return f"{n['name']}{' (+)' if n['body'] else ''}: {n['resumen']}" + (f" [{', '.join(when)}]" if when else "")


def index():
    """ROOT/index.md, para quien abra la carpeta. Sale de las cabeceras: no se escribe a mano."""
    with LOCK:
        ROOT.mkdir(parents=True, exist_ok=True)
        L = ["# Libreta del coach", "", "Load when: horarios, costumbres, normas o preferencias de entreno de ATLETA que no salen en el plan ni en Garmin.",
             "La mantiene el coach de la app (`entreno/memo.py`): este índice se genera solo. Para cambiar algo a mano, edita la nota conservando su cabecera.", ""]
        for f, what in FOLDERS.items():
            ns = [n for n in (load(p) for p in sorted((ROOT / f).glob("*.md"))) if n]
            if ns:
                L += [f"## {f} ({what})"] + [f"- [{n['name']}]({n['name']}.md): {n['resumen']}" + (f" (hasta {n['hasta']})" if n["hasta"] else "") for n in ns] + [""]
        L += ["Lo caducado, borrado o reescrito está en `archivo/`."]
        tmp = ROOT / ".index.tmp"
        tmp.write_text("\n".join(L) + "\n")
        os.replace(tmp, ROOT / "index.md")


def related(message, ns):
    """Notas con detalle que el mensaje nombra: se adelantan para ahorrar la segunda vuelta."""
    words = {w[:6] for w in re.findall(r"[a-z0-9]{5,}", flat(message)) if w not in STOP}
    return [n for n in ns if n["body"] and words & {w[:6] for w in re.findall(r"[a-z0-9]{5,}", flat(n["name"] + " " + n["resumen"])) if w not in STOP}][:2]


def text(message="", whole=False):
    """Lo que viaja en el mensaje: un renglon por nota y el detalle de las que tocan."""
    ns = notes()
    if not ns:
        return "vacia"
    full = [n for n in ns if n["body"] and (n["name"].split("/")[0] in ("horario", "normas"))][:3] if whole else related(message, ns)
    return "\n".join("- " + line(n) for n in ns) + "".join(f"\nDETALLE {n['name']}:\n{n['body']}" for n in full)


def get(name):
    n = next((n for n in notes() if n["name"] == name), None)
    return f"DETALLE {name}:\n{n['body'] or n['resumen']}" if n else f"{name}: no esta en la libreta"


def read(s):
    """Linea del coach -> (accion, nota). ValueError con lo que hay que corregir."""
    if not isinstance(s, str):
        raise ValueError("memo: cada elemento es una linea de texto")
    m = re.fullmatch(r"x\s+(\S+)", s.strip())
    if m:
        if not name_ok(m[1]):
            raise ValueError(f"memo: {m[1][:60]!r} no es carpeta/nombre")
        return "x", {"name": m[1]}
    p = [x.strip() for x in s.strip().split("|", 3)]
    if len(p) < 3 or not p[2]:
        raise ValueError("memo: el formato es carpeta/nombre | vigencia | resumen | detalle")
    if not name_ok(p[0]):
        raise ValueError(f"memo: {p[0][:60]!r} no vale; carpeta una de {', '.join(FOLDERS)} y nombre en minusculas, sin tildes y con _")
    v = re.fullmatch(r"siempre|(?:(\d{4}-\d\d-\d\d)\.\.)?(\d{4}-\d\d-\d\d)", p[1])
    try:
        a, b = (date.fromisoformat(x).isoformat() if x else "" for x in (v[1], v[2]))
    except (TypeError, ValueError):
        raise ValueError(f"memo: vigencia {p[1][:40]!r}; usa siempre, YYYY-MM-DD o YYYY-MM-DD..YYYY-MM-DD") from None
    if b and (b < date.today().isoformat() or a > b):
        raise ValueError(f"memo: la vigencia {p[1]} ya ha pasado o esta al reves")
    hook, body = " ".join(p[2].split()), (p[3] if len(p) > 3 else "").strip()
    if len(hook) > HOOK:
        raise ValueError(f"memo: el resumen de {p[0]} pasa de {HOOK} letras; lleva lo que sobre al detalle")
    if len(body) > BODY:
        raise ValueError(f"memo: el detalle de {p[0]} pasa de {BODY} letras; resume o parte el tema en dos notas")
    return "=", {"name": p[0], "desde": a, "hasta": b, "resumen": hook, "body": body}


def check(lines, prompt=""):
    """Errores que impiden guardar. Una nota con detalle no se reescribe a ciegas: el error ya trae lo que habia."""
    if not lines:
        return []
    if not isinstance(lines, list) or len(lines) > 8:
        return ["memo es una lista de 8 lineas como mucho"]
    errs, now = [], {n["name"]: n for n in notes()}
    for s in lines:
        try:
            do, n = read(s)
        except ValueError as e:
            errs.append(str(e))
            continue
        old = now.get(n["name"])
        if do == "x" and not old:
            errs.append(f"memo: {n['name']} no esta en la libreta")
        elif do == "=" and old and old["body"] and f"DETALLE {n['name']}:" not in prompt:
            errs.append(f"memo: {n['name']} ya tenia detalle y la ibas a pisar sin verlo. Conserva lo que siga valiendo.\nDETALLE {n['name']}:\n{old['body']}")
        elif do == "=" and not old and len(now) >= MAX:
            errs.append(f"memo: la libreta esta llena ({MAX}); junta o borra notas antes")
    return errs


def apply(lines):
    """Guarda y devuelve lo apuntado, para que ATLETA vea lo que de verdad ha quedado escrito."""
    out = []
    with LOCK:
        for s in lines or []:
            do, n = read(s)
            p = ROOT / (n["name"] + ".md")
            had = p.exists()
            if had:
                archive(p)
            if do == "x":
                out += [f"Borrado de la libreta: {n['name'].split('/')[1].replace('_', ' ')}"] if had else []
                continue
            p.parent.mkdir(parents=True, exist_ok=True)
            head = "".join(f"{k}: {n[k]}\n" for k in ("resumen", "desde", "hasta") if n[k])
            tmp = p.with_suffix(".tmp")
            tmp.write_text(f"---\n{head}dicho: {date.today().isoformat()}\n---\n" + (n["body"] + "\n" if n["body"] else ""))
            os.replace(tmp, p)
            out.append(f"{'Actualizado' if had else 'Apuntado'} en la libreta: {n['resumen']}" + (f" (hasta el {int(n['hasta'][8:])}/{int(n['hasta'][5:7])}/{n['hasta'][:4]})" if n["hasta"] else ""))
        if lines:
            index()
    return out


ASK = re.compile(r"(que (tienes|has) (apuntado|guardado)|que (recuerdas|sabes) de mi|que hay en (tu|la) libreta|ensename (tu|la) libreta|tu libreta)( de mi| sobre mi| en (tu|la) libreta)?")


def quick(message):
    """"¿Que tienes apuntado?": se lee de la libreta, sin agente."""
    if not ASK.fullmatch(flat(message).strip(" ¿?!¡.\n")):
        return None
    ns = notes()
    if not ns:
        return "La libreta está en blanco. Cuéntame tus días buenos, tus horarios o tus manías y lo apunto."
    out = ["Esto es lo que tengo en la libreta:"]
    for f in FOLDERS:
        mine = [n for n in ns if n["name"].startswith(f + "/")]
        if mine:
            out.append(f"**{f.capitalize()}**\n" + "\n".join(f"- {n['resumen']}" + (f" *(hasta el {int(n['hasta'][8:])}/{int(n['hasta'][5:7])}/{n['hasta'][:4]})*" if n["hasta"] else "") for n in mine))
    return "\n\n".join(out) + "\n\nSi algo ya no vale, dímelo y lo corrijo."
