// Ejecuta Campo.mc tal cual en entrenos simulados y apunta lo que dibuja; vista.py lo pinta. Uso: node watch/campo/vista.mjs | python3 watch/campo/vista.py salida.png
import fs from 'fs'; import { mc } from './mc.mjs';
const H = new URL('.', import.meta.url).pathname, size = n => { const b = fs.readFileSync(`${H}resources/img/${n}.png`); return [b.readUInt32BE(16), b.readUInt32BE(20)]; };
const fonts = {}, font = n => fonts[n] ??= Object.fromEntries([...fs.readFileSync(`${H}resources/fonts/${n}.fnt`, 'utf8').matchAll(/char id=(\d+).*xadvance=(\d+)/g)].map(m => [String.fromCharCode(m[1]), +m[2]]));
const wide = (f, t) => [...t].reduce((s, c) => { if (font(f)[c] == null) throw Error(`la fuente ${f} no tiene "${c}" (${t})`); return s + font(f)[c]; }, 0);
const Rez = { Drawables: new Proxy({}, { get: (_, n) => 'i:' + n }), Fonts: new Proxy({}, { get: (_, n) => 'f:' + n }) };
let ops = [], alerts = [], buzz = 0, cur = null, nxt = null, store = null;
class Interval { constructor(a, r) { this.activeStep = a; this.restStep = r; } }
class DataField { showAlert(a) { alerts.push(a); } } class DataFieldAlert {}
class AffineTransform { scale() {} } class VibeProfile {}
const date = new Date(), today = date.getFullYear() * 1e4 + (date.getMonth() + 1) * 100 + date.getDate();
const env = { WatchUi: { DataField, DataFieldAlert, loadResource: id => id[0] === 'f' ? id.slice(2) : (([w, h]) => ({ n: id.slice(2), getWidth: () => w, getHeight: () => h }))(size(id.slice(2))) }, Rez,
  Graphics: { AffineTransform }, Attention: { VibeProfile, vibrate: () => buzz++ }, Activity: { WorkoutIntervalStep: Interval, TIMER_STATE_ON: 3, getCurrentWorkoutStep: () => cur, getNextWorkoutStep: () => nxt },
  Application: { Storage: { getValue: () => store } }, Time: { now: () => 0, FORMAT_SHORT: 0 }, Gregorian: { info: () => ({ year: date.getFullYear(), month: date.getMonth() + 1, day: date.getDate() }) } };
Object.defineProperty(String.prototype, 'find', { value(x) { const i = this.indexOf(x); return i < 0 ? null : i; } }); String.prototype.toNumber = function () { const n = parseInt(this); return isNaN(n) ? null : n; };
globalThis.Lang = { Array, String };
const { Campo } = mc(['Reglas', 'Arte', 'Campo'], { ...env, Dict: class extends Map { hasKey(k) { return this.has(k); } put(k, v) { this.set(k, v); } } });
const dc = (w = 454, h = 454) => new Proxy({ getWidth: () => w, getHeight: () => h, getTextWidthInPixels: (t, f) => wide(f, t) }, { get: (o, k) => o[k] ?? ((...a) => { if (k === 'drawText') wide(a[2], a[3]); if (a.some(x => typeof x === 'number' && isNaN(x))) throw Error(`${k} con NaN`); ops.push([k, ...a.map(x => x?.n && x.getWidth ? x.n : x)]); }) });
const st = (i, dt, dv, tt, lo, hi, notes) => ({ intensity: i, notes, step: { durationType: dt, durationValue: dv, targetType: tt, targetValueLow: lo, targetValueHigh: hi } });
const EASY = st(0, 1, 7000, 2, null, null, 'pulso 140-155'), WARM = st(2, 0, 900, 2), COOL = st(3, 0, 600, 2), km = st(5, 1, 1000, 0, 3968, 4082, '4 series'), rec = st(4, 0, 90, 2, null, null, '4 series'), TEST = st(5, 1, 5000, 2), recta = st(5, 0, 20, 0, 4444, 4762, '6 series');
const block = (a, r, rest) => ({ intensity: rest ? 4 : 5, notes: a.notes, step: new Interval(a.step, r.step) });
const sim = () => { const f = new Campo(); let d = 0, t = 0, al = 50; return { f, run(s, hr, pace, on = true, g = 0) { for (let i = 0; i < s; i++) { if (on) { t++; const m = pace ? 1000 / pace : 0; d += m; al += m * g; } f.compute({ currentHeartRate: hr, elapsedDistance: d, timerTime: t * 1000, altitude: al, currentSpeed: pace ? 1000 / pace : 0, timerState: on ? 3 : 1 }); f.onUpdate(dc()); } return this; }, to(a, b) { const first = t === 0; cur = a; nxt = b; first ? f.onWorkoutStarted() : f.onWorkoutStepComplete(); return this; } }; };
const out = [], shot = (name, v, w, h) => { ops = []; v.onUpdate(dc(w, h)); out.push({ name, w: w ?? 454, h: h ?? 454, ops }); ops = []; }, last = (name, n = 1) => shot(name, alerts.at(-n));
const check = (n, a, b) => { if (a !== b) { console.error(`FALLA ${n}: ${a} en vez de ${b}`); process.exitCode = 1; } };
store = [[today, 'raccoon', 'camino_mar', 0, '']];
let s = sim().to(EASY, null).run(1500, 148, 335); shot('Rodaje, en rango', s.f);
s.run(400, 168, 340, true, .05); shot('Cuesta: la cuenta se para', s.f); s.run(40, 163, 320); shot('Recién coronada', s.f); check('carteles en la cuesta', alerts.length, 0); check('vibraciones en la cuesta', buzz, 0);
s.run(300, 168, 292); last('4 minutos pasado en llano'); check('vibraciones', buzz, 1); s.run(600, 169, 292); last('10 minutos más'); s.run(70, 149, 340); last('Por fin afloja'); check('al aflojar no vibra', buzz, 2); check('carteles del rodaje', alerts.length, 3); alerts = []; buzz = 0; sim().to(WARM, km).run(900, 170, 300); check('calentar no riñe', alerts.length, 0); sim().to(st(2, 1, 4800, 2, null, null, 'pulso 140-155'), recta).run(400, 170, 300); check('suave con rectas', alerts.length + ' ' + buzz, '1 1'); alerts = []; buzz = 0; sim().to(st(0, 1, 7000, 1, 240, 255), null).run(400, 170, 300); check('con objetivo de Garmin, cartel sin vibrar', alerts.length + ' ' + buzz, '1 0');
s = sim().to(EASY, null).run(700, 131, 380); shot('Pulso bajo', s.f);
store = [[today, 'boss_vo22', 'arena_ice', 1, '']]; alerts = []; buzz = 0;
s = sim().to(WARM, km).run(900, 140, 330); shot('Calentando', s.f);
for (const [i, p] of [248, 247].entries()) { s.to(km, rec).run(p, 172, p); s.to(rec, i < 3 ? km : COOL).run(45, 143, 420); if (i === 1) shot('Recuperación', s.f); s.run(45, 138, 420); }
check('vibraciones clavando', buzz, 0); last('Serie clavada'); s.to(km, rec).run(150, 176, 247); shot('En plena serie', s.f); s.run(60, 179, 228); last('Serie pasado de ritmo'); s.to(rec, km).run(90, 140, 420); s.to(km, rec).run(40, 170, 268); last('Serie lenta'); s.run(206, 178, 242); s.to(rec, COOL); last('Última serie'); check('en series vibra solo Garmin', buzz, 0); s.run(90, 140, 400).to(COOL, null).run(30, 135, 340); shot('A soltar', s.f);
alerts = []; s = sim().to(block(km, rec), block(km, rec, 1)).run(100, 170, 248); shot('Serie, si Garmin la manda como bloque', s.f); check('serie en bloque', s.f._r._mode, 2);
s = sim().to(WARM, TEST).run(1200, 140, 330); s.to(TEST, COOL).run(900, 188, 228); shot('Test a tope: sin broncas', s.f); check('carteles en el test', alerts.length, 0);
s = sim().to(WARM, recta).run(600, 145, 330); s.to(recta, rec).run(9, 150, 220); shot('Rectas', s.f);
cur = nxt = null; store = null; s = sim(); s.run(400, 172, 280); shot('Correr sin entreno', s.f); check('carteles sin entreno', alerts.length, 0);
s = sim(); s.run(5, null, 0); shot('Sin pulso y parado', s.f); cur = EASY; s = sim().to(EASY, null).run(4200, 149, 335); shot('Más de una hora', s.f); shot('Hueco de media pantalla', s.f, 454, 226); shot('Hueco pequeño', s.f, 225, 94);
process.stdout.write(JSON.stringify(out));
