"""Escenas ya montadas para el widget del iPhone: decorado, Boletus y el personaje del dia en una sola imagen a 3x."""
import io
import re
from functools import lru_cache

from PIL import Image

import config

IMG = config.ROOT / "app/img"
NIGHT = (29, 22, 55)
ME = {"bo_run": "run1", "bo_scared": "scared", "bo_sleep": "sleep", "bo_win": "win", "bo_pesas": "pesas", "bo_maleta": "maleta", "bo_fiesta": "f_flotador",
      "bo_mesa": "f_mesa", "bo_conga": "f_conga", "bo_farola": "f_farola"}
GIG = ("bo_fiesta", "bo_mesa", "bo_conga", "bo_farola")  # la noche avanza y Boletus con ella: cualquiera vale si hay fiesta
# En puntos: ancho, alto, altura del suelo, caja del personaje, caja de Boletus. Las mismas medidas que widget.js
SIZES = {"s": (162, 114, 110, 74, 54), "m": (342, 96, 90, 80, 66), "l": (342, 174, 168, 126, 88), "x": (342, 232, 226, 136, 92),
         "y": (342, 372, 366, 136, 92), "w": (371, 294, 288, 180, 120), "f": (356, 140, 132, 104, 64)}
K = 3


def figure(name, box):
    i = Image.open(IMG / f"{name}.webp").convert("RGBA")
    i = i.crop(i.split()[3].point(lambda a: 255 * (a > 60)).getbbox())
    k = box * K / max(i.size)
    return i.resize((max(1, round(i.width * k)), max(1, round(i.height * k))), Image.LANCZOS)


def stage(name, w, h, feet):
    p = IMG / f"c_{name}.webp"
    i = Image.open(p if p.exists() else IMG / f"{name}.webp").convert("RGB")
    n = min(i.size)
    i = i.crop(((i.width - n) // 2, i.height - n, (i.width - n) // 2 + n, i.height))
    side = max(w, h, 268)  # el cuadro pequeno ensena un trozo, no el decorado entero encogido
    top = max(0, min(side - h, round(side * (67 if "arena" in name else 75) / 84) - feet))
    k = n / side
    x = (side - w) / 2
    return i.resize((w * K, h * K), Image.LANCZOS, box=(x * k, top * k, (x + w) * k, (top + h) * k))


@lru_cache(maxsize=48)
def scene(size, bg, me, who, late):
    w, h, feet, big, small = SIZES[size]
    o = stage(bg, w, h, feet)
    if late:
        o = Image.blend(o, Image.new("RGB", o.size, NIGHT), 0.5)
    a, b = figure(ME[me], small), figure(who, big)
    o.paste(a, (round(w * K * (0.4 if h < 110 else 0.07)), feet * K - a.height), a)
    o.paste(b, (round(w * K * 0.94) - b.width, feet * K - b.height), b)
    f = io.BytesIO()
    o.save(f, "JPEG", quality=88, subsampling=0, optimize=True)
    return f.getvalue()


@lru_cache(maxsize=48)
def mini(who):
    f = io.BytesIO()
    figure(who, 36).quantize(128, method=Image.Quantize.FASTOCTREE).save(f, "PNG", optimize=True)
    return f.getvalue()


@lru_cache(maxsize=32)
def strip(w, who):
    """Los personajes de los dias que vienen en una sola imagen: el iPhone baja 8 por carga como mucho. Celdas a 6 pt, como coming() en widget.js."""
    o = Image.new("RGBA", (w * K, 36 * K))
    cell = (w - 6 * (len(who) - 1)) / len(who)
    for i, n in enumerate(who):
        a = figure(n, 36)
        o.paste(a, (round((i * (cell + 6) + cell / 2) * K - a.width / 2), 36 * K - a.height), a)
    f = io.BytesIO()
    o.quantize(200, method=Image.Quantize.FASTOCTREE).save(f, "PNG", optimize=True)
    return f.getvalue()


def serve(name, rows):
    """name: 'l.camino_mar.bo_run.raccoon.0', 'mini.raccoon' o 'tira.310.raccoon.otter'. Solo lo que ya sale en el plan publico. Devuelve (bytes, tipo) o None."""
    p = name.split(".")
    if len(p) == 2 and p[0] == "mini" and p[1] in {r["sprite"] for r in rows}:
        return mini(p[1]), "image/png"
    if p[0] == "tira" and 3 <= len(p) <= 8 and re.fullmatch(r"[1-4]\d\d", p[1]) and set(p[2:]) <= {r["sprite"] for r in rows}:
        return strip(int(p[1]), tuple(p[2:])), "image/png"
    if len(p) == 5 and p[0] in SIZES and p[4] in ("0", "1") and p[2] in ME and any((r["scene"], r["sprite"]) == (p[1], p[3]) and (p[2] == r["me"] or p[2] in GIG and r["me"] in GIG) for r in rows):
        return scene(p[0], p[1], p[2], p[3], p[4] == "1"), "image/jpeg"
    return None
