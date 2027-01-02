"""Recursos del campo de datos para entrenar: dibujos a su tamano, fuentes, Arte.mc y Frases.mc (de ../buho.json). Uso: python3 watch/campo/build.py"""
import json, pathlib, shutil, sys
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
H = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(H.parent)); import build_assets as B  # noqa: E402
I = B.I; O = H / 'resources'; D = O / 'img'
def tira(n, w, k): i = Image.open(I / f'{n}.webp').convert('RGBA'); return i.crop((k * w, 0, k * w + w, i.height))
def fit(src, w, h):
    t = O / 't.png'
    if isinstance(src, Image.Image): src.save(t); src = t
    i = B.fit(src, w, h); t.unlink(missing_ok=True); return i
def paisaje(n):
    """Franja de abajo de la pantalla, a la mitad (el reloj la amplia x2) y ya fundida a negro por arriba."""
    i = Image.open(B.D / f'b_{n}.png').convert('RGB').crop((0, 75, 227, 156)); m = Image.new('L', i.size, 255); d = ImageDraw.Draw(m)
    for k in range(13): d.line((0, k, 227, k), fill=255 * k // 13)
    return Image.composite(i, Image.new('RGB', i.size), m)
def main():
    shutil.rmtree(O, ignore_errors=True); D.mkdir(parents=True); names = []
    def save(n, i): i.save(D / f'{n}.png', optimize=True); names.append(n)
    enf, pat, jad, rec = tira('d_enfado', 200, 2), tira('d_enfado', 200, 3), tira('d_jadea', 300, 2), tira('d_recalenta', 360, 2)
    for n, s, h in (('m_enfado', enf, 124), ('m_jadea', jad, 116), ('m_ceja', I / 'buho_ceja.webp', 112), ('m_run1', B.pose_file('run1'), 122), ('m_run3', B.pose_file('run3'), 122), ('m_cafe', B.pose_file('ojeras'), 122),
                    ('g_enfado', enf, 196), ('g_patada', pat, 196), ('g_palma', I / 'buho_facepalm.webp', 188), ('g_aplaude', I / 'buho_aplaude.webp', 188), ('g_ceja', I / 'buho_ceja.webp', 188),
                    ('g_jadea', jad, 168), ('g_rojo', rec, 186), ('g_cafe', B.pose_file('ojeras'), 168), ('g_win', B.pose_file('win'), 192), ('g_copa', B.pose_file('win2'), 192)): save(n, fit(s, 240, h))
    c = fit(B.pose_file('run1'), 151, 232); save('gorro', c.crop((0, 0, c.width, round(c.height * .362))).resize((58, 32), Image.LANCZOS))
    save('medal', fit(I / 'star.webp', 60, 62)); Image.open(B.D / 'launcher.png').save(D / 'launcher.png')
    cast = B.cast(); mates = [n for n in cast if n[:4] not in ('boss', 'cast') and n != 'bed']; bosses = [n for n in cast if n.startswith('boss') and not n.endswith('_ko')]
    for n in mates: save('s_' + n, fit(I / f'{n}.webp', 90, 72))
    for n in bosses: save('s_' + n, fit(I / f'{n}.webp', 136, 126)); save(f's_{n}_ko', fit(I / f'{n}_ko.webp', 132, 60))
    sc = [p.stem[2:] for p in sorted(B.D.glob('b_*.png')) if 'fiesta' not in p.stem]
    for n in sc: save('b_' + n, paisaje(n))
    t = TTFont(B.R / 'app/fonts/jersey-10-400.woff2'); t.flavor = None; ttf = O / 'j.ttf'; t.save(ttf); B.OUT = O
    let = ''.join(chr(c) for c in range(32, 91)) + 'abcdefghijklmnopqrstuvwxyzáéíóúñÁÉÍÓÚÑ¡¿'
    F = (('num', 122, '0123456789:-'), ('med', 70, '0123456789:-'), ('dat', 44, '0123456789:,.-'), ('gri', 45, let), ('txt', 30, let), ('min', 25, let))
    for n, z, c in F: B.font(n, ttf, z, c)
    frases = json.loads((H.parent / 'buho.json').read_text()); g = ImageFont.truetype(str(ttf), 45)
    for l in frases.values():
        for x in l: assert g.getlength(x) <= 306, (x, g.getlength(x))
    ttf.unlink()
    (O / 'drawables.xml').write_text('<resources>\n  <drawables>\n    <bitmap id="LauncherIcon" filename="img/launcher.png"/>\n' + ''.join(f'    <bitmap id="{n}" filename="img/{n}.png" packingFormat="png" dithering="none"/>\n' for n in names) + '  </drawables>\n  <fonts>\n' + ''.join(f'    <font id="{n}" filename="fonts/{n}.fnt" antialias="false"/>\n' for n, _, _ in F) + '  </fonts>\n  <strings>\n    <string id="AppName">Setaspeed</string>\n  </strings>\n</resources>\n')
    q = lambda l: '[' + ', '.join(json.dumps(x, ensure_ascii=False) for x in l) + ']'
    (H / 'source/Arte.mc').write_text('// Generado por build.py: no editar.\nimport Toybox.Lang;\n\nclass Arte {\n    const MATES = ' + q(mates) + ';\n    const BOSSES = ' + q(bosses) + ';\n\n    function initialize() {\n    }\n\n    // Dibujo que el reloj lleva dentro, o null si no lo conoce\n    function find(n as String) as ResourceId? {\n        switch (n) {\n'
        + ''.join(f'            case "{n}": return Rez.Drawables.{n};\n' for n in names if n[:2] in ('s_', 'b_')) + '        }\n        return null;\n    }\n\n    function frases(k as String) as Array<String> {\n        switch (k) {\n' + ''.join(f'            case "{k}": return {q(l)};\n' for k, l in frases.items()) + '        }\n        return ["¡VENGA!"];\n    }\n}\n')
    print(len(names), 'dibujos', sum(f.stat().st_size for f in D.glob('*')) // 1024, 'KB')
if __name__ == '__main__': main()
