"""Pinta lo que apunta vista.mjs"""
import json, math, pathlib, sys
from PIL import Image, ImageDraw, ImageFont
H = pathlib.Path(__file__).resolve().parent / 'resources'; Z = 2; img = lambda n: Image.open(H / f'img/{n}.png').convert('RGBA'); F = {}
def font(n):
    if n not in F: F[n] = (Image.open(H / f'fonts/{n}.png').convert('L'), {chr(int(d['id'])): {k: int(v) for k, v in d.items()} for l in (H / f'fonts/{n}.fnt').read_text().split('\n') if l.startswith('char id') for d in [dict(x.split('=') for x in l.split()[1:])]})
    return F[n]
def pinta(w, h, ops):
    o = Image.new('RGB', (w * Z, h * Z)); d = ImageDraw.Draw(o); c = (0, 0, 0); pw = 1; z = lambda *a: [v * Z for v in a]
    for op, *a in ops:
        if op == 'setColor': c = '#%06x' % a[0]
        elif op == 'setPenWidth': pw = a[0]
        elif op == 'fillRectangle': x, y, ww, hh = a; d.rectangle(z(x, y, x + ww, y + hh), fill=c)
        elif op in ('fillRoundedRectangle', 'drawRoundedRectangle'): x, y, ww, hh, r = a; d.rounded_rectangle(z(x, y, x + ww, y + hh), r * Z, **({'fill': c} if op[0] == 'f' else {'outline': c, 'width': pw * Z}))
        elif op == 'fillCircle': x, y, r = a; d.ellipse(z(x - r, y - r, x + r, y + r), fill=c)
        elif op == 'drawCircle': x, y, r = a; r += pw / 2; d.ellipse(z(x - r, y - r, x + r, y + r), outline=c, width=pw * Z)
        elif op == 'drawArc': x, y, r, _, s, e = a; r += pw / 2; d.arc(z(x - r, y - r, x + r, y + r), -s, -e, fill=c, width=pw * Z)
        elif op == 'fillPolygon': d.polygon([(x * Z, y * Z) for x, y in a[0]], fill=c)
        elif op in ('drawBitmap', 'drawBitmap2'): i = img(a[2]); k = Z * (2 if op[-1] == '2' else 1); i = i.resize((i.width * k, i.height * k), Image.NEAREST); o.paste(i, (a[0] * Z, a[1] * Z), i)
        elif op == 'drawText':
            x, y, f, t, _ = a; m, ch = font(f); x -= sum(ch[q]['xadvance'] for q in t) // 2
            for q in t: g = ch[q]; i = m.crop((g['x'], g['y'], g['x'] + g['width'], g['y'] + g['height'])); i = i.resize((i.width * Z, i.height * Z), Image.NEAREST); o.paste(Image.new('RGB', i.size, c), (int((x + g['xoffset']) * Z), int((y - g['height'] / 2) * Z)), i); x += g['xadvance']
        elif op not in ('clear', 'setAntiAlias'): raise SystemExit('no se pintar ' + op)
    return o.resize((w, h), Image.LANCZOS)
L = json.load(sys.stdin); n = 5; s = Image.new('RGB', (n * 484 + 20, math.ceil(len(L) / n) * 520 + 10), '#3c3d45'); d = ImageDraw.Draw(s); ft = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 19); m = Image.new('L', (454, 454)); ImageDraw.Draw(m).ellipse((0, 0, 453, 453), fill=255)
for k, v in enumerate(L):
    x, y = 25 + k % n * 484, 15 + k // n * 520; i = pinta(v['w'], v['h'], v['ops']); d.ellipse((x - 9, y - 9, x + 462, y + 462), fill='#0b0b0d'); s.paste(i, (x + (454 - v['w']) // 2, y + (454 - v['h']) // 2), m if v['w'] == v['h'] else None); d.text((x + 227, y + 482), v['name'], font=ft, fill='#fff', anchor='mm')
s.save(sys.argv[1]); print(len(L), 'pantallas')
