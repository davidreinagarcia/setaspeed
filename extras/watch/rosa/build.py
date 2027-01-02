"""Cara de agujas "Rosa" (dias formales): rosa de los vientos sobre negro. Unica fuente de la geometria: escribe source/Forma.mc, la esfera
(un solo dibujo) y la vista previa. Uso: python3 watch/rosa/build.py [salida.png]"""
import math, pathlib, sys
from PIL import Image, ImageDraw
H = pathlib.Path(__file__).resolve().parent; W = 454; C = 227; Z = 4; T = math.pi
LUZ, SOMBRA, ROJO = '#F3E9D2', '#A3957A', '#E2472E'
HORA = [(0, -124), (5, -98), (11.5, -64), (8, -24), (5, 0)]   # lado derecho, de la punta al eje
MIN = [(0, -188), (4, -150), (8.5, -88), (6.5, -28), (4.5, 0)]
SEG = (-196, 46)

def rot(l, a): return [((C + x * math.cos(a) - y * math.sin(a)) * Z, (C + x * math.sin(a) + y * math.cos(a)) * Z) for x, y in l]
def disc(d, r, c, w=0):
    b = [(C - r) * Z] * 2 + [(C + r) * Z] * 2; d.ellipse(b, outline=c, width=int(w * Z)) if w else d.ellipse(b, fill=c)
def lados(p): e = [(0, 0)]; return p + e, [(-x, y) for x, y in p] + e

def esfera():
    o = Image.new('RGB', (W * Z, W * Z)); d = ImageDraw.Draw(o)
    for r, w, y, c1, c2, n, off in ((128, 12, 29, '#16233a', '#0c1422', 8, T / 8), (150, 18, 21, '#20385c', '#111f36', 4, T / 4), (176, 23.4, 27, '#315484', '#182b49', 4, 0)):
        for k in range(n):
            a = k * 2 * T / n + off
            d.polygon(rot([(0, 0), (0, -r), (w, -y)], a), fill=c2); d.polygon(rot([(0, 0), (0, -r), (-w, -y)], a), fill=c1)
    disc(d, 198, '#31486b', 1.2); disc(d, 214, '#31486b', 1.2)
    for k in range(60): d.line(rot([(0, -198), (0, -214)], k * T / 30), fill='#C9A45C' if k % 5 == 0 else '#3d5579', width=int((4 if k % 5 == 0 else 1.3) * Z))
    d.polygon(rot([(0, -178), (0, -215), (14, -215)], 0), fill='#A8803c'); d.polygon(rot([(0, -178), (0, -215), (-14, -215)], 0), fill='#E9C77E')
    return o

def face(h, m, s):
    o = esfera(); d = ImageDraw.Draw(o)
    for p, a in ((HORA, (h % 12 + m / 60) * T / 6), (MIN, m * T / 30)):
        r, l = lados(p); q = rot(r + l[::-1], a); d.line(q + q[:2], fill='#000', width=6 * Z, joint='curve'); d.polygon(rot(l, a), fill=LUZ); d.polygon(rot(r, a), fill=SOMBRA)
    disc(d, 13, '#000'); disc(d, 11, LUZ); d.line(rot([(0, SEG[0]), (0, SEG[1])], s * T / 30), fill=ROJO, width=int(2.4 * Z)); disc(d, 7, ROJO); disc(d, 3, '#000')
    return o.resize((W, W), Image.LANCZOS)

if __name__ == '__main__':
    R = H / 'resources'; (R / 'img').mkdir(parents=True, exist_ok=True)
    arr = lambda l: '[' + ', '.join(f'[{x}, {y}]' for x, y in l) + '] as Array<Array<Numeric>>'
    (H / 'source/Forma.mc').write_text('// Generado por build.py: no editar.\nimport Toybox.Lang;\n\nmodule Forma {\n' + ''.join(f'    const {n} = 0x{v[1:]};\n' for n, v in (('LUZ', LUZ), ('SOMBRA', SOMBRA), ('ROJO', ROJO)))
        + ''.join(f'    const {n}_{k} = {arr(l)};\n' for n, p in (('HORA', HORA), ('MIN', MIN)) for k, l in zip('DI', lados(p))) + f'    const SEG = {arr([(0, SEG[0]), (0, SEG[1])])};\n}}\n')
    esfera().resize((W, W), Image.LANCZOS).save(R / 'img/esfera.png', optimize=True); face(10, 9, 36).resize((65, 65), Image.LANCZOS).save(R / 'img/launcher.png')
    (R / 'drawables.xml').write_text('<resources>\n  <drawables>\n    <bitmap id="LauncherIcon" filename="img/launcher.png"/>\n    <bitmap id="esfera" filename="img/esfera.png" packingFormat="png" dithering="none"/>\n  </drawables>\n  <strings>\n    <string id="AppName">Rosa</string>\n  </strings>\n</resources>\n')
    if len(sys.argv) > 1:
        o = Image.new('RGB', (3 * 494 + 20, 2 * 494 + 20), '#3c3d45'); d = ImageDraw.Draw(o); k = Image.new('L', (W * 2, W * 2)); ImageDraw.Draw(k).ellipse((0, 0, W * 2 - 1, W * 2 - 1), fill=255); k = k.resize((W, W))
        for j, t in enumerate(((10, 9, 36), (18, 37, 12), (12, 0, 25), (3, 15, 50), (7, 52, 5), (21, 20, 42))):
            x, y = 30 + j % 3 * 494, 30 + j // 3 * 494; d.ellipse((x - 10, y - 10, x + W + 9, y + W + 9), fill='#0b0b0d'); o.paste(face(*t), (x, y), k)
        o.save(sys.argv[1])
