// Lo que el compilador no ve: cada nombre que pide el codigo o puede mandar el servidor existe en el reloj. Lo lanza build.sh
import fs from 'fs'; import { execFileSync } from 'child_process';
const R = new URL('..', import.meta.url).pathname, rd = f => fs.readFileSync(R + f, 'utf8'), assets = rd('watch/source/Assets.mc'), view = rd('watch/source/ReinoView.mc');
const keys = new Set([...assets.matchAll(/"([^"]+)" => Rez/g)].map(m => m[1])), net = JSON.parse(rd('widget/watch_art.json')), bad = new Set(), want = (k, why) => keys.has(k) || bad.add(`${k} (${why})`);
const list = n => [...assets.match(new RegExp(n + ' = (.*?) as'))[1].matchAll(/"(\w+)"/g)].map(m => m[1]);
list('POSES').forEach(p => want('p_' + p, 'pose')); list('MATES').forEach(m => want(m, 'comodin')); list('BOSSES').forEach(b => { want(b, 'comodin'); want(b + '_ko', 'comodin'); });
for (const f of view.matchAll(/Assets\.find\((.*)\);/g)) for (const m of f[1].matchAll(/"(b_\w{2,}|p_\w{2,})"/g)) want(m[1], 'codigo');
if (!/Assets\.find\("b_" \+ \(castle/.test(view) || !/Assets\.find\("p_" \+ _pose/.test(view)) bad.add('la vista no antepone b_ o p_');
want('b_camino_ciudad', 'castillo'); ['castle_test', 'castle_test_won'].forEach(c => want(c, 'comodin'));
const kinds = [['easy', 'Suave', ''], ['long', 'Tirada', 'boss'], ['threshold', 'Umbral', 'fort'], ['vo2max', 'VO2max', 'boss'], ['test', 'Test 5K', 'boss'], ['race', '10K', 'boss'], ['gym_upper', 'Gym', ''], ['gym_lower', 'Gym', ''], ['gym_upper', 'Core', ''], ['rest', 'Descanso', ''], ['rest', 'Vuelo a Atlanta', '']];
let n = 0;
for (let i = 0; i < 12; i++) { // noches de fiesta
  const date = new Date(Date.now() + i * 864e5).toISOString().slice(0, 10), [g] = JSON.parse(execFileSync(process.execPath, [R + 'widget/feed.mjs'], { input: JSON.stringify({ today: date, days: [{ date, title: 'Suave', kind: 'easy', level: 3, tier: '', gig: [1, 2], on: false }], last: null }) })).watch.g;
  want('b_' + g[3], 'fiesta');
}
for (const [kind, title, tier] of kinds) {
  const start = Date.now(), days = [...Array(400)].map((_, i) => ({ date: new Date(start + i * 864e5).toISOString().slice(0, 10), title, kind, level: 5, tier }));
  for (let i = 0; i < days.length; i += 14 * (kind === 'easy' ? 3 : 6)) {
    const w = JSON.parse(execFileSync(process.execPath, [R + 'widget/feed.mjs'], { input: JSON.stringify({ today: days[i].date, days: days.slice(i, i + 14), last: null }) })).watch;
    for (const [, s, bg, k, c] of w.p) { n++; for (const x of [s, ...(k === 1 ? [s + '_ko'] : []), ...(c ? [c, c + '_won'] : [])]) { want(x, kind); net[x] || bad.add('sin version de red: ' + x); } want('b_' + bg, kind); }
  }
}
if (bad.size) { console.error('FALLA:', [...bad].join(', ')); process.exit(1); }
console.log(`Dibujos en orden: ${keys.size} en el reloj, ${n} dias simulados`);
