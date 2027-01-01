"""Simula ReinoView.mc con los recursos ya generados. Uso: python3 watch/preview.py salida.png"""
import base64, json, math, pathlib, sys
from PIL import Image, ImageDraw
H = pathlib.Path(__file__).resolve().parent; D = H / 'resources/img'; W = 454
CREAM, NAVY = '#FFF3D6', '#12122C'; RING = ['#FF5A4F', '#35D6F0', '#FF9A3C', '#A98BFF', '#5DB8FF', '#FFC93C', '#FF4FA3']; NEON = ['#FF4FA3', '#FFD84A', '#4FD8FF', '#7FE36A', '#B98BFF', '#FF9A3C']
im = lambda n: Image.open(D / f'{n}.png').convert('RGBA')
class Font:
    def __init__(s, n):
        s.n = n; s.im = Image.open(H / f'resources/fonts/{n}.png'); s.c = {}
        for l in (H / f'resources/fonts/{n}.fnt').read_text().split('\n'):
            if l.startswith('char id'): d = dict(x.split('=') for x in l.split()[1:]); s.c[chr(int(d['id']))] = {k: int(v) for k, v in d.items()}
    def w(s, t): return sum(s.c[c]['xadvance'] for c in t)
    def draw(s, o, x, y, t, col, o_=0, center=True):
        if o_: F[s.n + '_b'].draw(o, x, y, t, NAVY, 0, center)
        x -= s.w(t) // 2 if center else 0
        for dx, dy, k in [(0, 0, col)]:
            p = x
            for c in t: g = s.c[c]; m = s.im.crop((g['x'], g['y'], g['x'] + g['width'], g['y'] + g['height'])); o.paste(Image.new('RGBA', m.size, k), (p + g['xoffset'] + dx, y - g['height'] // 2 + dy), m); p += g['xadvance']
F = {n: Font(n) for n in ('hora', 'hora_b', 'hueca', 'mini', 'mini_b')}
def net(n):  # mismo algoritmo que NetArt.mc
    a = json.loads((H.parent / 'widget/watch_art.json').read_text())[n]; o = Image.new('RGBA', (a['w'], a['h'])); d = ImageDraw.Draw(o); x = y = 0
    for b in base64.b64decode(a['d']):
        c, r = b >> 4, (b & 15) + 1
        if c: v = a['p'][c - 1]; d.rectangle((x, y, x + r - 1, y), fill=(v >> 16, v >> 8 & 255, v & 255, 255))
        x += r
        if x >= a['w']: x = 0; y += 1
    assert (x, y) == (0, a['h']), n
    return o
def art(o, n, cx, base, bw, bh, web=False):
    i = net(n) if web else im('s_' + n); k = min(bw / i.width, bh / i.height)
    if web or i.width > bw or i.height > bh: i = i.resize((int(i.width * k), int(i.height * k)), Image.NEAREST)
    o.alpha_composite(i, (cx - i.width // 2, base - i.height)); return base - i.height
def face(pose, mate, scene, kind, castle, done, hm, sec, date, deg, ic, web=False):
    o = im('b_' + ('camino_ciudad' if castle else scene)).resize((W, W), Image.NEAREST); base, cx, bw, bh = 384, 318, 148, 150; ko = kind == 1 and done
    if castle: art(o, castle + ('_won' if done else ''), 300, 392, 215, 205, web); base, cx = 416, 322
    if ko: bw, bh, base = 185, 110, 414 if castle else 396
    elif castle: bw, bh = 120, 112
    top = 0 if kind == 6 else art(o, mate + ('_ko' if ko else ''), cx, base, bw, bh, web)
    if done and kind != 1: m = im('medal'); o.alpha_composite(m, (cx - m.width // 2, top - 2 - m.height))
    p = im('p_' + pose); o.alpha_composite(p, ((227 if kind == 6 else 158) - p.width // 2, (400 if pose == 'f_conga' else 418) - p.height))
    F['hora'].draw(o, 227, 126, hm, CREAM, 5)
    mi = F['mini']; x = 227 - (mi.w(date) + 58 + mi.w(deg)) // 2
    mi.draw(o, x, 50, date, CREAM, 3, False); o.alpha_composite(im('w_' + ic), (x + mi.w(date) + 14, 38)); mi.draw(o, x + mi.w(date) + 58, 50, deg, CREAM, 3, False)
    z = 4; r = Image.new('RGBA', (W * z, W * z)); d = ImageDraw.Draw(r); d.ellipse((0, 0, W * z - 1, W * z - 1), outline='#23264F', width=15 * z); d.arc((3 * z, 3 * z, (W - 3) * z, (W - 3) * z), -90, -90 + sec * 6, fill=RING[5 if done else kind], width=9 * z)
    for i in range(6 if kind == 6 else 0):
        if i * 10 < sec: d.arc((3 * z, 3 * z, (W - 3) * z, (W - 3) * z), i * 60 - 90, min(sec, i * 10 + 10) * 6 - 90, fill=NEON[i], width=9 * z)
    a = math.radians(sec * 6 - 90); x, y = (227 + 220 * math.cos(a)) * z, (227 + 220 * math.sin(a)) * z; d.ellipse((x - 28, y - 28, x + 28, y + 28), fill=CREAM); o.alpha_composite(r.resize((W, W), Image.LANCZOS)); return o
def asleep(hm, date, who='p_aod'):
    o = Image.new('RGBA', (W, W), 'black'); F['mini'].draw(o, 227, 106, date, '#8C8370'); F['hueca'].draw(o, 227, 190, hm, '#B9AD92'); p = im(who); o.alpha_composite(p, (227 - p.width // 2, 392 - p.height)); return o
def noche(n, hm, date):  # noche/source/Noche.mc
    o = Image.new('RGBA', (W, W), 'black'); F['mini'].draw(o, 227, 106, date, '#8C8370'); F['hueca'].draw(o, 227, 190, hm, '#B9AD92'); p = Image.open(H / f'noche/resources/img/n_{n}.png'); o.alpha_composite(p, (227 - p.width // 2, 408 - p.height)); return o
if __name__ == '__main__':
    for n in json.loads((H.parent / 'widget/watch_art.json').read_text()): net(n)
    aod = asleep('18:42', 'JUE 31'); px = list(aod.convert('RGB').getdata()); print('muneca bajada: %.1f%% de pixeles encendidos, %.2f%% de luz' % (100 * sum(max(p) > 8 for p in px) / len(px), 100 * sum(sum(p) for p in px) / 765 / len(px)))
    fs = [('Rodaje por hacer', face('run1', 'raccoon', 'camino_mar', 0, '', 0, '07:42', 38, 'JUE 31', '9°', 'part')), ('Rodaje hecho', face('win3', 'raccoon', 'camino_mar', 0, '', 1, '18:43', 11, 'JUE 31', '16°', 'sun')), ('Gimnasio hecho', face('medalla', 'otter', 'gimnasio', 2, '', 1, '19:05', 45, 'LUN 4', '15°', 'cloud')),
          ('Jefe por hacer', face('scared', 'boss_vo22', 'arena_ice', 1, '', 0, '07:30', 52, 'MAR 5', '9°', 'rain')), ('Jefe vencido', face('win', 'boss_vo22', 'arena_ice', 1, '', 1, '12:10', 20, 'MAR 5', '14°', 'cloud')), ('Descanso', face('manta', 'bed', 'sofa', 3, '', 0, '10:15', 25, 'VIE 1', '17°', 'sun')),
          ('Test 5K por hacer', face('susto', 'boss_test2', '', 1, 'castle_test', 0, '08:05', 33, 'LUN 25', '6°', 'fog')), ('Test 5K superado', face('win2', 'boss_test2', '', 1, 'castle_test', 1, '11:20', 8, 'LUN 25', '11°', 'sun')), ('Muñeca bajada', aod),
          ('Carrera por hacer', face('scared2', 'boss_test3', '', 1, 'castle_race', 0, '08:20', 40, 'DOM 14', '7°', 'sun')), ('Carrera ganada', face('win2', 'boss_test3', '', 1, 'castle_race', 1, '10:55', 17, 'DOM 14', '12°', 'sun')), ('Carrera, todo enviado por la red', face('scared2', 'boss_test3', '', 1, 'castle_race', 0, '08:20', 40, 'DOM 14', '7°', 'sun', True))]
    if len(sys.argv) > 2: fs = [('Flotador', face('f_flotador', 'f_mate', 'fiesta_playa', 6, '', 0, '22:04', 57, 'JUE 31', '11°', 'moon')), ('Encima de la mesa', face('f_mesa', 'f_mate', 'sala_fiesta', 6, '', 0, '00:37', 44, 'VIE 1', '9°', 'moon')), ('Conga', face('f_conga', 'f_mate', 'fiesta_playa', 6, '', 0, '02:15', 33, 'VIE 1', '8°', 'cloud')), ('Farola', face('f_farola', 'f_mate', 'sala_fiesta', 6, '', 0, '04:48', 52, 'VIE 1', '7°', 'moon')), ('Fiesta, muñeca bajada', asleep('03:20', 'VIE 1', 'p_aod2'))]
    if sys.argv[2:] == ['noche']: fs = [(t, noche(n, h, 'VIE 1')) for t, n, h in (('Dormido', 'sleep', '23:48'), ('Con la manta', 'manta', '03:15'), ('Fiesta: farola', 'f_farola', '04:20'), ('Fiesta: mesa', 'f_mesa', '00:37'), ('Fiesta: flotador', 'f_flotador', '22:40'), ('Fiesta: conga', 'f_conga', '02:15'))]
    from fontTools.ttLib import TTFont; from PIL import ImageFont; import tempfile
    t = TTFont(H.parent / 'app/fonts/jersey-10-400.woff2'); t.flavor = None; f = tempfile.mktemp('.ttf'); t.save(f); ft = ImageFont.truetype(f, 30)
    o = Image.new('RGB', (4 * 494 + 20, 3 * 530 + 20), '#4a4a55'); d = ImageDraw.Draw(o)
    for k, (t, i) in enumerate(fs): x, y = 30 + k % 4 * 494, 20 + k // 4 * 530; d.ellipse((x - 9, y - 9, x + W + 8, y + W + 8), fill='#0c0c0e'); m = Image.new('L', (W, W)); ImageDraw.Draw(m).ellipse((0, 0, W - 1, W - 1), fill=255); o.paste(i, (x, y), m); d.text((x + W // 2, y + W + 28), t, font=ft, fill='#fff', anchor='mm')
    o.save(sys.argv[1])
