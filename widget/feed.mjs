// Entrada: filas minimas del plan por stdin. Salida: lo que dibuja el widget, con el reparto de la app (cast.js) y solo los dibujos de estos dias.
import fs from 'fs';
import { bossInfo, mates, easyMate, icon, partyBg } from '../app/js/cast.js';
import { fix, isGym, dow } from '../app/js/util.js';
const { today, days, last } = JSON.parse(fs.readFileSync(0)), art = JSON.parse(fs.readFileSync(new URL('./art.json', import.meta.url)));
const FLY = '2027-01-09', n = d => Math.round(Date.parse(d) / 864e5), pick = (l, d) => l[n(d) % l.length];
const draw = s => {
  // Noche de fiesta (pedido por el corredor el 2026-12-31): de 20:00 con el entreno hecho, o 22:00, a 6:00, lo calcula party.window(). Hasta entonces el dia es el entreno y la fiesta va en `gig`. La resaca, nunca.
  if (s.gig) { const { gig: [from, until], on, ...plain } = s, g = { date: s.date, says: 'Hoy manda la pista', kind: 'party', party: true, level: 0, title: 'Modo fiesta', detail: '', sprite: 'f_mate', name: 'Verbena', scene: partyBg(s.date).slice(2), me: 'bo_fiesta', from, until }; return { ...(on ? g : draw(plain)), gig: g }; }
  const m = fix(s.title).replace(/\u00a0/g, ' ').replace('Long run', 'Tirada').match(/^(.*?)(?: \((.*)\)| (a\s\d:.*))?$/), mate = mates(s)[0] || (isGym(s.kind) ? [icon(s), ''] : easyMate(s.date));
  const [sprite, name, scene] = s.tier ? bossInfo(s) : [mate[0], mate[1], /^vuelo/i.test(s.title) ? 'aeropuerto' : s.kind === 'rest' ? (mate[0] === 'bed' ? 'sofa' : pick(['sofa', 'cuarto_sol'], s.date)) : isGym(s.kind) ? 'gimnasio' : pick(s.date < FLY ? ['camino_mar', 'salida'] : ['camino_ciudad', 'nieve', 'pista'], s.date)];
  const says = !s.tier && !isGym(s.kind) && mate[2]?.length < 34 ? mate[2] : '';
  return { date: s.date, says, kind: s.tier || (isGym(s.kind) ? 'gym' : s.kind === 'rest' ? 'rest' : 'easy'), level: s.level, title: m[1].length < 17 ? m[1] : m[1].replace(/x(\d)000 m/, 'x$1 km').replace(/^Gym: tren /, 'Tren '),
    detail: (m[2] || m[3] || '').replace(/^últimos .* a /, 'final a '), sprite, name: name.split(',')[0], scene, me: s.tier ? 'bo_scared' : /^vuelo/i.test(s.title) ? 'bo_maleta' : isGym(s.kind) ? 'bo_pesas' : s.kind === 'rest' ? 'bo_sleep' : 'bo_run' };
};
const out = days.map(draw);
// Ultimo entreno hecho: mismo personaje y decorado que ese dia, con Boletus celebrando y el resultado
const won = last && { ...draw(last), ...(last.tier && { sprite: draw(last).sprite + '_ko' }), says: '', detail: '', me: 'bo_win', km: last.km, time: last.time, pace: last.pace, medals: last.medals };
const near = out.filter(s => s.date >= today).slice(0, 3), boss = out.find(s => s.date > near[0]?.date && s.kind === 'boss'), full = [...(won ? [won] : []), ...near, ...(boss ? [boss] : [])];
const keep = (set, ids) => Object.fromEntries([...new Set(ids)].filter(i => set[i]).map(i => [i, set[i]]));
// Cara del reloj Garmin: filas minimas [fecha, personaje, decorado, tipo, castillo]; la API la separa y la sirve en ?v=watch
const KIND = { easy: 0, fort: 1, boss: 1, gym: 2, rest: 3 }, num = d => +d.replaceAll('-', '');
const watch = { g: days.filter(s => s.gig).map(s => [num(s.date), ...s.gig, partyBg(s.date).slice(2)]).slice(0, 3), p: days.map(s => draw({ ...s, gig: null })).map((s, i) => { const k = days[i].kind, goal = k === 'test' || k === 'race'; return [num(s.date), goal ? bossInfo(days[i])[0] : s.sprite, s.scene, goal ? 1 : s.me === 'bo_maleta' ? 4 : KIND[s.kind], goal ? 'castle_' + k : '']; }).slice(0, 14), dn: last ? num(last.date) : 0 };
console.log(JSON.stringify({ watch, last: won || null, days: out.filter(s => s.date >= today).slice(0, 10).concat(boss && !out.filter(s => s.date >= today).slice(0, 10).includes(boss) ? [boss] : []),
  sprites: keep(art.sprites, full.flatMap(s => [s.sprite, s.me])), minis: keep(art.minis, out.filter(s => s.date >= today).slice(1, 10).map(s => s.sprite)), scenes: keep(art.scenes, full.map(s => s.scene)) }));
