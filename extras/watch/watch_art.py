"""Personajes en pixeles para la cara del reloj Garmin (los que el reloj aun no lleva dentro). Escribe widget/watch_art.json; repetir al anadir dibujos.
Formato: w, h, p = 15 colores, d = base64 de bytes (color << 4 | largo - 1), color 0 transparente, corrido por filas. Background.exit admite unos 8 KB."""
import base64, json, pathlib
from PIL import Image
R = pathlib.Path(__file__).parent; I = R.parent / 'app/img'; LIMIT = 6500
SKIP = ('boss_arena',)
def cast():
    t = (R.parent / 'widget_art.py').read_text().split("CAST = '")[1].split("'")[0].split()
    return t + [f.stem for f in sorted(I.glob('boss_*_ko.webp'))] + ['castle_test', 'castle_test_won', 'castle_race', 'castle_race_won']
def pack(n, px=96):
    i = Image.open(I / f'{n}.webp').convert('RGBA'); i = i.crop(i.split()[3].point(lambda a: 255 * (a > 60)).getbbox())
    while True:
        k = px / max(i.size); s = i.resize((max(1, round(i.width * k)), max(1, round(i.height * k))), Image.BOX); al = s.split()[3].load()
        q = s.convert('RGB').quantize(15, dither=Image.Dither.NONE); pal = (q.getpalette() + [0] * 45)[:45]; v = q.load(); out = bytearray()
        for y in range(s.height):
            row = [0 if al[x, y] < 110 else v[x, y] + 1 for x in range(s.width)]; x = 0
            while x < s.width:
                r = 1
                while x + r < s.width and r < 16 and row[x + r] == row[x]: r += 1
                out.append(row[x] << 4 | r - 1); x += r
        d = {'n': n, 'w': s.width, 'h': s.height, 'p': [int('%02X%02X%02X' % tuple(pal[j:j + 3]), 16) for j in range(0, 45, 3)], 'd': base64.b64encode(out).decode()}
        size = len(json.dumps(d, separators=(',', ':')))
        if size <= LIMIT: return d, px, size, len(out)
        px -= 4
if __name__ == '__main__':
    res = {n: pack(n) for n in dict.fromkeys(cast()) if n not in SKIP}
    (R / 'watch_art.json').write_text(json.dumps({n: r[0] for n, r in res.items()}, separators=(',', ':')))
    for g, f in (('castillos', lambda n: n[:6] == 'castle'), ('jefes', lambda n: n[:4] == 'boss'), ('resto', lambda n: n[:4] not in ('boss', 'cast'))):
        z = [(r[2], n, r[1], r[3]) for n, r in res.items() if f(n)]; print(g, len(z), 'peso', min(z), 'a', max(z), '| lado minimo', min(x[2] for x in z), '| tramos max', max(x[3] for x in z))
    print(sum(r[2] for r in res.values()) // 1024, 'KB en total')
