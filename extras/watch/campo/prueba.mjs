// Ejecuta Reglas.mc tal cual (quitandole los tipos) con carreras simuladas. Uso: node watch/campo/prueba.mjs
import { mc } from './mc.mjs';
const { Reglas } = mc(['Reglas']); let bad = 0;
const ok = (n, a, b) => { const x = JSON.stringify(a), y = JSON.stringify(b); if (x !== y) { bad++; console.error(`FALLA ${n}: ${x} en vez de ${y}`); } else console.log(`bien  ${n}: ${x}`); };
const EASY = [0, 1, 7000, 1, 240, 255, false, 0], OPEN = [5, 1, 6000, 2, null, null, false, 0], WARM = [2, 0, 1200, 2, null, null, false, 0], KM = n => [5, 1, 1000, 0, 3968, 4082, true, n], REST = [4, 0, 90, 2, null, null, true, 0], RECTA = [5, 0, 20, 0, 4444, 4762, true, 6];
const run = (r, l) => { const out = []; let t = 0; for (const [s, hr, pace = 330] of l) for (let i = 0; i < s; i++) { t++; const e = r.tick(hr, pace); if (e) out.push([e, t]); } return out; };
const easy = (l, s = EASY) => { const r = new Reglas(); r.begin(s, 0, 0); return run(r, l); };
ok('rodaje en rango', easy([[3000, 148]]), []);
ok('cuesta de 200 m', easy([[600, 148], [90, 168], [900, 148]]), []);
ok('diez cuestas de 2 min', easy(Array(10).fill([[120, 170], [60, 150]]).flat()), []);
ok('3:59 por encima en llano', easy([[239, 160], [600, 150]]), []);
ok('4 min por encima y afloja', easy([[300, 150], [240, 160], [600, 150]]), [['rapido', 540], ['obedece', 600]]);
ok('baja 10 s y sigue', easy([[200, 160], [10, 154], [170, 160]]), [['rapido', 250]]);
ok('una hora pasado: 3 como mucho', easy([[3600, 168]]), [['rapido', 240], ['rapido_otra_vez', 840], ['rapido_otra_vez', 1440]]);
ok('pulso bajo no avisa', easy([[3000, 125]]), []);
ok('sin pulsometro', easy([[3000, 0]]), []);
ok('suave sin objetivo, 140 a 155', easy([[400, 165]], OPEN), [['rapido', 240]]);
{ const r = new Reglas(); r.begin(WARM, 0, 0); const a = run(r, [[1200, 150]]); r.finish(3000, 1200, 150); r.begin(OPEN, 3000, 1200); ok('test a tope, ni una bronca', [...a, ...run(r, [[1150, 188, 230]])], []); }
const reps = (ps, n, s = KM) => { const r = new Reglas(), out = []; let d = 2500, t = 900; r.begin(WARM, 0, 0); for (const p of ps) { r.begin(s(n), d, t); const secs = n === 6 ? 20 : Math.round(p); out.push(...run(r, [[secs, 172, p]]).map(x => x[0])); d += n === 6 ? 85 : 1000; t += secs; const e = r.finish(d, t, 176); if (e) out.push('fin ' + e); r.begin(REST, d, t); out.push(...run(r, [[90, 150, 400]])); d += 200; t += 90; } return [out, r._rep, r._hits]; };
ok('4 series clavadas', reps([248, 247, 249, 246], 4), [['fin clavada', 'fin clavada', 'fin clavada', 'fin ganado'], 4, 4]);
ok('una rapida y una lenta', reps([235, 248, 262, 249], 4), [['rapido', 'fin clavada', 'lento', 'fin ganado'], 4, 2]);
ok('sin saber cuantas son', reps([248, 248], 0), [['fin clavada', 'fin clavada'], 2, 2]);
ok('6 rectas', reps([200, 200, 200, 200, 200, 200], 6, () => RECTA), [[], 6, 0]);
{ const r = new Reglas(); r.begin(KM(4), 0, 0); ok('ritmo objetivo', [r._lo, r._hi], [252, 245]); ok('aguja', [r.needle(0, 248.5), r.needle(0, 200), r.needle(0, 300)], [0.5, 0.97, 0.03]); }
// Con altura: cada tramo es [segundos, pulso, pendiente], a 3,3 m/s
const hill = l => { const r = new Reglas(), out = []; r.begin(EASY, 0, 0); let t = 0, d = 0, al = 50; for (const [s, hr, g] of l) for (let i = 0; i < s; i++) { t++; d += 3.3; al += 3.3 * g; const e = r.tick(hr, 303, d, al); if (e) out.push([e, t]); } return out; };
ok('subida de 8 min al 4 % a 168', hill([[600, 148, 0], [480, 168, .04], [60, 160, 0], [600, 148, 0]]), []);
ok('diez cuestas seguidas', hill(Array(10).fill([[120, 168, .05], [70, 160, -.05], [60, 150, 0]]).flat()), []);
ok('tras la cuesta no afloja: 75 s de margen y 4 min', hill([[600, 148, 0], [120, 168, .05], [500, 165, 0]]).map(x => [x[0], x[1] > 720 + 75 + 235 && x[1] < 720 + 75 + 270]), [['rapido', true]]);
{ const a = hill([[600, 148, 0], [600, 182, .04], [120, 182, 0]]); ok('a tope cuesta arriba: avisa al coronar, no subiendo', a.map(x => [x[0], x[1] > 1200]), [['rapido', true]]); }
ok('llano: 4 min', hill([[300, 148, 0], [300, 162, 0]]), [['rapido', 540]]);
ok('bajando pasado de pulso si cuenta', hill([[300, 148, 0], [300, 162, -.03]]), [['rapido', 540]]);
const serie = (p, g) => { const r = new Reglas(), out = []; r.begin(WARM, 0, 0); r.tick(140, 330, 0, 50); r.begin(KM(4), 0, 0); let d = 0, al = 50, t = 0; while (d < 1000) { t++; d += 1000 / p; al += 1000 / p * g; const e = r.tick(172, p, d, al); if (e) out.push(e); } const e = r.finish(d, t, 176); if (e) out.push('fin ' + e); return out; };
ok('serie lenta por la cuesta: vale', serie(282, .025), ['fin clavada']);
ok('serie en ritmo cuesta arriba: no es ir rapido', serie(249, .02), ['fin clavada']);
ok('serie lenta en llano: avisa', serie(282, 0), ['lento']);
{ const r = new Reglas(); r.begin(EASY, 0, 0); const out = []; let d = 0; for (let i = 0; i < 300; i++) { d += 3.3; const e = r.tick(150, 303, d, i === 150 ? 90 : 50); if (e) out.push(e); } ok('salto del altimetro', [out, r._sube], [[], false]); }
if (bad) process.exit(1);
