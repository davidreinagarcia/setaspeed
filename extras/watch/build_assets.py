"""Recursos de la cara del reloj (FR970, 454x454): dibujos a su tamano final, fuentes y Assets.mc. Tras anadir arte: python3 watch/build_assets.py"""
import math, pathlib, random, shutil, sys, uuid
from collections import deque
from PIL import Image, ImageChops, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
H = pathlib.Path(__file__).resolve().parent; R = H.parent; I = R / 'app/img'; OUT = H / 'resources'; D = OUT / 'img'; W = 454
sys.path.insert(0, str(R / 'widget')); from watch_art import cast  # noqa: E402
CREAM, NAVY = '#FFF3D6', '#12122C'
# Poses de Boletus por tipo de dia. sleep2 no: la mano atraviesa la zapatilla.
POSES = {'easy': ['run1', 'run3', 'frena', 'despierta', 'ojeras'], 'boss': ['scared', 'scared2', 'susto'], 'gym': ['pesas', 'ojeras', 'susto'], 'rest': ['sleep', 'manta'], 'fly': ['maleta'], 'won': ['win', 'win2', 'win3', 'medalla'], 'gig': ['f_flotador', 'f_mesa', 'f_conga', 'f_farola']}
GIG = ['c_sala_fiesta', 'c_fiesta_playa']  # ya son de noche
DAY, INSIDE = ['c_camino_mar', 'c_camino_ciudad', 'c_nieve', 'c_pista', 'c_salida'], ['c_gimnasio', 'c_sofa', 'c_cuarto_sol', 'c_aeropuerto']
SEED = {'c_gimnasio': [(460, 450), (460, 600), (460, 390)], 'c_salida': [(380, 440)], 'c_camino_ciudad': [(130, 470), (110, 500)]}
PANE = {'c_gimnasio': (99, 319, 205, 445), 'c_sofa': (530, 315, 684, 494), 'c_cuarto_sol': (532, 315, 684, 494), 'c_aeropuerto': (90, 325, 672, 525)}
LAMP = {'c_sofa': (118, 390, 170), 'c_cuarto_sol': (135, 430, 150), 'c_camino_ciudad': (665, 430, 120), 'c_salida': (62, 460, 110)}

def sky(im, seeds):
    p, (w, h) = im.load(), im.size; m = Image.new('L', im.size); q = m.load(); r = p[w // 2, 2]; dq = deque([(x, 0) for x in range(w)] + list(seeds))
    for s in dq: q[s] = 255
    while dq:
        x, y = dq.popleft()
        for a, b in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= a < w and 0 <= b < h and not q[a, b] and sum(abs(p[a, b][i] - r[i]) for i in range(3)) < 54: q[a, b] = 255; dq.append((a, b))
    return m

def night(n):
    im = Image.open(I / f'{n}.webp').convert('RGB').resize((760, 760)); m = sky(im, SEED.get(n, ())); ins = n in INSIDE
    g = Image.merge('RGB', [c.point(lambda v, f=f: round(v * f)) for c, f in zip(im.split(), (.42, .40, .66) if ins else (.34, .42, .72))])
    a, b = ((30, 26, 62), (52, 42, 88)) if ins else ((9, 12, 38), (44, 52, 112)); bg = Image.new('RGB', (760, 760)); d = ImageDraw.Draw(bg); random.seed(n)
    for y in range(760):
        t = min(8, y * 9 // 760) / 8; d.line((0, y, 760, y), fill=tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3)))
    for _ in range(0 if ins else 85):
        x, y = random.randrange(190) * 4, random.randrange(110) * 4; d.rectangle((x, y, x + 3, y + 3), fill=random.choice(['#fff3d6', '#9fb4ff', '#6f7fc8']))
    g.paste(bg, (0, 0), m)
    if n in LAMP:
        x, y, r = LAMP[n]; l = Image.new('L', (760, 760)); ld = ImageDraw.Draw(l)
        for i in range(6): q = r * (6 - i) / 6; ld.ellipse((x - q, y - q, x + q, y + q), fill=24 + i * 26)
        warm = Image.merge('RGB', [c.point(lambda v, f=f: round(v * f)) for c, f in zip(im.split(), (.75, .55, .22))]); g = Image.composite(ImageChops.screen(g, warm), g, l)
    if n in PANE:
        x0, y0, x1, y1 = PANE[n]; a, b = im.load(), g.load(); plane = n == 'c_aeropuerto'
        for y in range(y0, y1):
            for x in range(x0, x1):
                r, gg, bl = a[x, y]; l = (r + gg + bl) / 3
                if bl > 95 or (r > 200 and gg > 130): b[x, y] = (255, 243, 214) if not plane and l > 205 and gg > 205 and y > y0 + (y1 - y0) * .4 else (round(14 + l * .10), round(18 + l * .13), round(48 + l * .26)) if not plane else (round(l * .34), round(l * .38), round(30 + l * .52))
    return g

def scene(n):
    p = I / f'c_{n}.webp'; im = night('c_' + n) if p.exists() and 'c_' + n not in GIG else Image.open(p if p.exists() else I / f'{n}.webp').convert('RGB')
    if 'c_' + n in GIG:  # atenuado (lo eligio el corredor): el color de la noche lo ponen Boletus y el aro
        im = Image.blend(Image.blend(im, im.convert('L').convert('RGB'), .35).point(lambda v: int(v * .42)), Image.new('RGB', im.size, '#150F2E'), .35)
    k = W / min(im.size); im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS); x = (im.width - W) // 2; im = im.crop((x, im.height - W, x + W, im.height))
    m = Image.new('L', (W, W)); ImageDraw.Draw(m).ellipse((0, 0, W - 1, W - 1), fill=255); o = Image.new('RGB', (W, W)); o.paste(im, (0, 0), m)
    return o.resize((W // 2, W // 2), Image.BOX).quantize(48, dither=Image.Dither.NONE).convert('RGB')  # a la mitad: el reloj la amplia x2 y ocupa un cuarto

def fit(f, w, h):
    i = Image.open(f).convert('RGBA'); i = i.crop(i.split()[3].point(lambda a: 255 * (a > 60)).getbbox()); k = min(w / i.width, h / i.height)
    i = i.resize((round(i.width * k), round(i.height * k)), Image.LANCZOS); a = i.split()[3].point(lambda v: 255 if v > 110 else 0)  # borde duro: es pixel art y comprime mejor
    q = i.convert('RGB').quantize(128, dither=Image.Dither.NONE).convert('RGB'); o = Image.new('RGBA', i.size); o.paste(q, (0, 0), a); return o

def pose_file(n): return next(p for p in (R / f'art/avatar/{n}.png', R / f'art/comic/{n}.png', I / f'{n}.webp') if p.exists())

def font(name, ttf, size, chars, stroke=0, outline=False):
    f = ImageFont.truetype(ttf, size); boxes = {c: f.getbbox(c, stroke_width=stroke) for c in chars}; top = min(b[1] for b in boxes.values()); hh = max(b[3] for b in boxes.values()) - top
    x = y = 0; rows = []; img = Image.new('L', (512, 1024)); d = ImageDraw.Draw(img)
    for c, b in boxes.items():
        w = b[2] - b[0]
        if x + w + 2 > 512: x, y = 0, y + hh + 2
        if outline: d.text((x - b[0], y - top), c, font=f, fill=255, stroke_width=stroke, stroke_fill=255); d.text((x - b[0], y - top), c, font=f, fill=0)
        else: d.text((x - b[0], y - top), c, font=f, fill=255, stroke_width=stroke, stroke_fill=255)
        rows.append(f'char id={ord(c)} x={x} y={y} width={w} height={hh} xoffset={b[0]} yoffset=0 xadvance={round(f.getlength(c))} page=0 chnl=15'); x += w + 2
    img = img.crop((0, 0, 512, y + hh)).point(lambda v: 255 if v > 127 else 0); (OUT / 'fonts').mkdir(exist_ok=True); img.save(OUT / f'fonts/{name}.png')
    (OUT / f'fonts/{name}.fnt').write_text(f'info face="{name}" size={hh} bold=0 italic=0 charset="" unicode=1 stretchH=100 smooth=1 aa=1 padding=0,0,0,0 spacing=1,1 outline=0\ncommon lineHeight={hh} base={hh} scaleW=512 scaleH={img.height} pages=1 packed=0 alphaChnl=1 redChnl=0 greenChnl=0 blueChnl=0\npage id=0 file="{name}.png"\nchars count={len(rows)}\n' + '\n'.join(rows) + '\n')
    return hh

def weather():
    def base(): i = Image.new('RGBA', (152, 128)); return i, ImageDraw.Draw(i)  # x4
    def sun(d, x=76, y=60, r=26):
        for a in range(0, 360, 45): q = math.radians(a); d.line((x + 1.35 * r * math.cos(q), y + 1.35 * r * math.sin(q), x + 1.9 * r * math.cos(q), y + 1.9 * r * math.sin(q)), fill='#FFB627', width=10)
        d.ellipse((x - r, y - r, x + r, y + r), fill='#FFB627')
    def cloud(d, c='#DFE8F5', dy=0):
        for b in ((18, 44, 74, 100), (44, 20, 108, 84), (78, 44, 134, 100)): d.ellipse((b[0], b[1] + dy, b[2], b[3] + dy), fill=c)
        d.rectangle((46, 60 + dy, 106, 100 + dy), fill=c)
    def moon(i, d): d.ellipse((40, 24, 112, 96), fill='#FFE9A8'); d.ellipse((66, 12, 130, 76), fill=(0, 0, 0, 0))
    def drops(d, c, w, h):
        for x in (44, 76, 108): d.line((x, 90, x - w, 90 + h), fill=c, width=9)
    r = {}
    i, d = base(); sun(d); r['sun'] = i
    i, d = base(); moon(i, d); r['moon'] = i
    i, d = base(); sun(d, 104, 42, 22); cloud(d, dy=12); r['part'] = i
    i, d = base(); cloud(d); r['cloud'] = i
    i, d = base(); cloud(d, dy=-18); drops(d, '#5DB8FF', 12, 32); r['rain'] = i
    i, d = base(); cloud(d, '#B9C2D8', -18); d.polygon([(82, 66), (54, 102), (74, 102), (62, 128), (100, 90), (80, 90), (94, 66)], fill='#FFD23C'); r['storm'] = i
    i, d = base(); cloud(d, dy=-18)
    for x in (44, 76, 108): d.ellipse((x - 8, 98, x + 8, 114), fill='#FFFFFF')
    r['snow'] = i
    i, d = base()
    for k, y in enumerate((30, 56, 82)): d.rounded_rectangle((24 + 10 * (k % 2), y, 118 + 10 * (k % 2), y + 13), 6, fill='#C5CCE0')
    r['fog'] = i
    return {k: v.resize((38, 32), Image.LANCZOS) for k, v in r.items()}

NOCHE = ['sleep', 'manta', 'f_farola', 'f_mesa', 'f_flotador', 'f_conga']

def noche():
    """Recursos de la segunda cara (noche/), para el modo sueno: fondo negro, hora hueca y Boletus en penumbra."""
    o = H / 'noche/resources'; shutil.rmtree(o, ignore_errors=True); (o / 'img').mkdir(parents=True); (o / 'fonts').mkdir()
    for n in NOCHE:
        i = fit(pose_file(n), 165, 150); a = i.split()[3]; Image.merge('RGBA', [c.point(lambda v: int(v * .42)) for c in i.split()[:3]] + [a]).save(o / f'img/n_{n}.png', optimize=True)
    shutil.copy(D / 'launcher.png', o / 'img')
    for f in ('hueca', 'mini'): [shutil.copy(OUT / f'fonts/{f}.{e}', o / 'fonts') for e in ('fnt', 'png')]
    (o / 'drawables.xml').write_text('<resources>\n  <drawables>\n    <bitmap id="LauncherIcon" filename="img/launcher.png"/>\n' + ''.join(f'    <bitmap id="n_{n}" filename="img/n_{n}.png" packingFormat="png" dithering="none"/>\n' for n in NOCHE) + '  </drawables>\n  <fonts>\n' + ''.join(f'    <font id="{n}" filename="fonts/{n}.fnt" antialias="false"/>\n' for n in ('hueca', 'mini')) + '  </fonts>\n  <strings>\n    <string id="AppName">Reino 10K Noche</string>\n  </strings>\n</resources>\n')

def main():
    shutil.rmtree(OUT, ignore_errors=True); D.mkdir(parents=True); px = {}
    def save(n, im): im.save(D / f'{n}.png', optimize=True); px[n] = im.size
    ps = sorted({p for l in POSES.values() for p in l}); names = cast()
    for n in ps: save('p_' + n, fit(pose_file(n), *((290, 220) if n in POSES['gig'] else (235, 232))))
    dim = fit(pose_file('sleep'), 110, 118); a = dim.split()[3]; dim = Image.merge('RGBA', [c.point(lambda v: int(v * .34)) for c in dim.split()[:3]] + [a]); save('p_aod', dim)
    dim = fit(pose_file('f_farola'), 120, 140); a = dim.split()[3]; dim = Image.merge('RGBA', [c.point(lambda v: int(v * .34)) for c in dim.split()[:3]] + [a]); save('p_aod2', dim)
    for n in names: save('s_' + n, fit(I / f'{n}.webp', *((215, 205) if n.startswith('castle') else (185, 110) if n.endswith('_ko') else (148, 150))))
    sc = [p.stem[2:] for p in sorted(I.glob('c_*.webp')) if p.stem in DAY + INSIDE + GIG] + ['boss_arena'] + sorted(p.stem for p in I.glob('arena_*.webp'))
    for n in sc: save('b_' + n, scene(n))
    for n, i in weather().items(): save('w_' + n, i)
    save('medal', fit(I / 'star.webp', 40, 42)); Image.open(I / 'icon-192.png').convert('RGB').resize((65, 65), Image.LANCZOS).save(D / 'launcher.png')
    t = TTFont(R / 'app/fonts/jersey-10-400.woff2'); t.flavor = None; ttf = OUT / 'j.ttf'; t.save(ttf)
    font('hora', ttf, 150, '0123456789:'); font('hora_b', ttf, 150, '0123456789:', 5); font('hueca', ttf, 150, '0123456789:', 2, True); [font(n, ttf, 36, 'ABDEGIJLMNORSUVÁÉ0123456789-° ', k) for n, k in (('mini', 0), ('mini_b', 3))]; ttf.unlink()
    (OUT / 'drawables.xml').write_text('<resources>\n  <drawables>\n    <bitmap id="LauncherIcon" filename="img/launcher.png"/>\n' + ''.join(f'    <bitmap id="{n}" filename="img/{n}.png" packingFormat="png" dithering="none"/>\n' for n in px) + '  </drawables>\n  <fonts>\n' + ''.join(f'    <font id="{n}" filename="fonts/{n}.fnt" antialias="false"/>\n' for n in ('hora', 'hora_b', 'hueca', 'mini', 'mini_b')) + '  </fonts>\n  <strings>\n    <string id="AppName">Reino 10K</string>\n  </strings>\n</resources>\n')
    mates = [n for n in names if n[:4] not in ('boss', 'cast')]; bosses = [n for n in names if n.startswith('boss') and not n.endswith('_ko')]
    q = lambda l: '[' + ', '.join(f'"{x}"' for x in l) + ']'
    rows = lambda l, p: ',\n'.join(f'            "{n}" => Rez.Drawables.{p}{n}' for n in l)
    (H / 'source/Assets.mc').write_text(f'''// Generado por build_assets.py: no editar.
import Toybox.Lang;

module Assets {{
    const BOSSES = {q(bosses)} as Array<String>;
    const MATES = {q([m for m in mates if m != 'bed'])} as Array<String>;
    const POSES = [{', '.join(q(POSES[k]) for k in ('easy', 'boss', 'gym', 'rest', 'fly', 'won', 'gig'))}] as Array<Array<String>>;
    var map as Dictionary<String, ResourceId>? = null;

    // Dibujo que el reloj lleva dentro, o null si todavia no lo conoce
    function find(n as String) as ResourceId? {{
        if (map == null) {{
            map = {{
{rows(names, 's_')},
{',{0}'.format(chr(10)).join(f'            "p_{n}" => Rez.Drawables.p_{n}' for n in ps)},
{',{0}'.format(chr(10)).join(f'            "b_{n}" => Rez.Drawables.b_{n}' for n in sc)}
            }} as Dictionary<String, ResourceId>;
        }}
        return map[n];
    }}
}}
''')
    noche()
    kb = lambda g: sum(f.stat().st_size for f in D.glob(g)) // 1024
    print(len(px), 'dibujos; KB: poses', kb('p_*'), 'personajes', kb('s_*'), 'fondos', kb('b_*'), 'total', kb('*'))
if __name__ == '__main__': main()
