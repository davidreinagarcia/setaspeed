// Pestana Stats: tus numeros reales comparados con cosas del mundo. Cada comparacion dice con que cuenta.
import { S, render, fail } from './main.js';
import { api } from './api.js';
import { $, esc, num, img, MON, DOW, D, iso, short, mmss } from './util.js';
import { columns } from './charts.js';
let WORLD = null;
const HOMES = { alicante: 'Alicante', atlanta: 'Atlanta' }, up = x => Math.max(0, Math.min(1, x));
export async function loadFun() { try { const [f, w] = await Promise.all([api('reino/fun'), WORLD || fetch('js/world.json').then(r => r.json())]); S.fun = f; WORLD = w; if (S.tab === 'fun') render(true); } catch (e) { fail(e.kind ? e : new Error('No se ha podido cargar el mapa.')); } }
const pol = (r, deg) => [r * Math.sin(deg * Math.PI / 180), -r * Math.cos(deg * Math.PI / 180)];
const nice = r => [100, 250, 500, 1000, 2500, 5000].find(x => r / x <= 4.5) || 5000;

/** Mapa centrado en casa: cada circulo es una distancia exacta en linea recta */
function world(f, home, wide) {
  const j = f.journey[home], n = j.next, R = wide ? 13500 : Math.min(4000, Math.max(160, Math.max(f.km * 1.3, (n?.km || 0) * 1.12))), far = R > 4000 || f.km > 3600, r = far ? 13500 : R, k = r / 180, fs = 15 * k, st = nice(r), used = [];
  const put = (x, y, w, h) => { const b = [x, y, x + w, y + h]; if (b[0] < -r * .98 || b[2] > r * .98 || b[1] < -r * .98 || b[3] > r * .98 || used.some(u => b[0] < u[2] && b[2] > u[0] && b[1] < u[3] && b[3] > u[1])) return false; used.push(b); return true; };
  used.push([-12 * k, -12 * k, 12 * k, 12 * k]);
  const list = [...j.stops].sort((a, b) => (b.city === n?.city) - (a.city === n?.city) || (b.city === j.reached?.city) - (a.city === j.reached?.city) || b.km - a.km).filter(s => s.km < r * .97);
  const cities = list.map(s => { const [x, y] = pol(s.km, s.dir), w = s.city.length * fs * .47, right = [x + 7 * k, y - fs * .5], left = [x - 7 * k - w, y - fs * .5], spot = [right, left, [x - w / 2, y - fs * 1.5], [x - w / 2, y + 7 * k]].find(p => put(p[0], p[1], w, fs));
    const c = s.city === n?.city ? 'nx' : s.done ? 'on' : ''; if (!spot && !c) return '';
    return `<circle class="ct ${c}" cx="${x}" cy="${y}" r="${(c === 'nx' ? 5.5 : 4.5) * k}"/>${spot ? `<text class="${c}" x="${spot[0]}" y="${spot[1] + fs * .82}" font-size="${fs}">${esc(s.city)}</text>` : ''}`; }).join('');
  const rings = []; for (let q = st; q < r; q += st) { const [x, y] = pol(q, 180); rings.push(`<circle class="rg" cx="0" cy="0" r="${q}"/>${put(-20 * k, y - fs * .4, 40 * k, fs * .8) ? `<text class="km" x="0" y="${y + fs * .3}" font-size="${fs * .85}" text-anchor="middle">${num(q)} km</text>` : ''}`); }
  const [bx, by] = pol(Math.min(f.km, r), n ? j.stops.find(s => s.city === n.city).dir : 90);
  return `<div class="globe"><svg viewBox="${-r} ${-r} ${2 * r} ${2 * r}" role="img" aria-label="Mapa centrado en ${HOMES[home]} con un círculo de ${num(f.km)} kilómetros"><circle class="sea" r="${r}"/><path class="land" d="${WORLD[home][far ? 'far' : 'near']}"/><circle class="gone" r="${Math.min(f.km, r)}"/>${rings.join('')}<line class="way" x1="0" y1="0" x2="${bx}" y2="${by}"/>${cities}<circle class="hm" r="${6 * k}"/></svg><div class="bole run" style="left:${50 + bx / r * 50}%;top:${50 + by / r * 50 + 2}%"><i></i></div></div>`;
}
const art = n => `<img class="fa" src="${img('f_' + n)}" alt="" loading="lazy">`;
const card = (cls, h, big, unit, pic, text, foot = '') => `<section class="fc ${cls}"><h2>${h}</h2><p class="fn"><b>${big}</b> ${unit}</p>${pic}<p>${text}</p>${foot ? `<p class="fo">${foot}</p>` : ''}</section>`;
const ring = (p, inner, laps = '') => { const L = 2 * Math.PI * 88; return `<div class="orb"><svg viewBox="-100 -100 200 200" aria-hidden="true"><circle r="88" class="o0"/><circle r="88" class="o1" stroke-dasharray="${L * up(p)} ${L}" transform="rotate(-90)"/>${[...Array(12)].map((_, i) => { const [x, y] = pol(88, i * 30); return `<circle class="o2" cx="${x}" cy="${y}" r="3"/>`; }).join('')}</svg>${inner}${laps}</div>`; };

function moon(f) {
  const lap = 10921, n = f.km / lap, p = n % 1, [x, y] = pol(44, p * 360);
  return card('fc-moon', 'Vuelta a la Luna', n >= 1 ? num(n, 2) : num(n * 100) + ' %', n >= 1 ? 'vueltas a la Luna' : 'de una vuelta a la Luna', ring(p, art('luna'), `<div class="bole run" style="left:${50 + x}%;top:${50 + y + 5}%"><i></i></div>`),
    n >= 1 ? `Te faltan <b>${num(lap * (Math.floor(n) + 1) - f.km)} km</b> para completar otra.` : `Te faltan <b>${num(lap - f.km)} km</b> para completarla.`, `Una vuelta a la Luna son 10.921 km. Está a 384.400 km de aquí: has recorrido el ${num(f.km / 3844, 1)} % del camino.`);
}
const PEAKS = [['Montgó', 753], ['Mulhacén', 3479], ['Teide', 3715], ['Everest', 8849], ['Vuelo a Atlanta', 11000], ['Capa de ozono', 25000], ['El espacio', 100000], ['Estación Espacial', 408000]];
function climb(f) {
  const next = PEAKS.find(p => p[1] > f.up), top = (next?.[1] || f.up) * 1.08, pc = v => v / top * 100, last = PEAKS.filter(p => p[1] <= f.up).at(-1); let low = -99;
  const marks = PEAKS.filter(p => p[1] <= top).filter(p => { const y = pc(p[1]); if (y - low < 9 && p !== next) return false; low = y; return true; });
  const ev = f.up / 8849;
  return card('fc-climb', 'La gran cuesta', num(f.up), 'metros de desnivel', `<div class="wall"><div class="col" style="height:${pc(f.up)}%"></div>${marks.map(([n, v]) => `<div class="mk ${v <= f.up ? 'on' : ''}" style="bottom:${pc(v)}%"><span>${n}</span><i>${num(v)} m</i></div>`).join('')}<img class="fa" src="${img('f_cumbre')}" alt="" style="bottom:${Math.min(pc(f.up), 72)}%"></div>`,
    ev >= 1 ? `Como subir <b>${num(ev, 1)} veces el Everest</b> desde el nivel del mar.` : last ? `Ya has subido más que el ${last[0]}.` : 'Esto acaba de empezar.', next ? `Próxima altura: ${{ 'Vuelo a Atlanta': 'la de tu vuelo a Atlanta', 'Capa de ozono': 'la capa de ozono', 'El espacio': 'el espacio', 'Estación Espacial': 'la Estación Espacial' }[next[0]] || 'el ' + next[0]}. Te faltan ${num(next[1] - f.up)} m.` : '');
}
/** Sangre bombeada entrenando: 100 ml por latido (a esfuerzo va de 80 a 150 segun la forma), 5 litros en el cuerpo y cisternas de 30.000 */
function heart(f) {
  const l = f.beats * .1, tk = l / 30000, n = Math.min(24, Math.ceil(tk)), r = l >= 1e4 ? 1000 : 100, full = Math.round(tk * 10) / 10, laps = Math.round(l / 5 / 100) * 100;
  return card('fc-heart', 'Tu corazón, a toda máquina', num(Math.round(l / r) * r), 'litros de sangre bombeados', `<div class="duo">${art('corazon')}<div class="tks" style="--c:${n > 12 ? 4 : n > 6 ? 3 : n > 1 ? 2 : 1}">${[...Array(n)].map((_, i) => `<i style="--p:${up(tk - i) * 100}%"><img src="${img('f_camion')}" alt=""><img src="${img('f_camion')}" alt=""></i>`).join('')}</div></div>`,
    `Con eso llenarías ${tk >= 1 ? `<b>${num(full, full % 1 ? 1 : 0)} ${full === 1 ? 'camión' : 'camiones'} cisterna</b>` : `el <b>${num(tk * 100)} %</b> de un camión cisterna`}.${laps ? ` Toda tu sangre ha dado <b>${num(laps)} vueltas</b> a tu cuerpo.` : ''}`,
    `Solo entrenando. Cálculo aproximado: 100 ml por latido, 5 litros de sangre en el cuerpo y camiones de 30.000 litros.${tk > 24 ? ` Se ven 24 camiones de ${num(tk)}.` : ''}`);
}
function bath(f) {
  const n = f.litres / 150, p = n >= 1 && n % 1 === 0 ? 1 : n % 1;
  return card('fc-bath', 'La bañera de sudor', num(f.litres), 'litros de sudor', `<div class="tub">${art('banera')}<i class="wt" style="width:${50 + 34 * p}%;height:${9 + 15 * p}%;top:${26 - 13 * p}%"></i></div><div class="drops">${[...Array(10)].map((_, i) => `<i style="--p:${up(p * 10 - i) * 100}%"></i>`).join('')}</div>`, n >= 1 ? `Suficiente para llenar <b>${num(Math.floor(n))} ${Math.floor(n) === 1 ? 'bañera' : 'bañeras'}</b>${Math.round(p * 100) && p < 1 ? ` y el ${num(p * 100)} % de otra` : ''}.` : `Suficiente para llenar el <b>${num(p * 100)} %</b> de una bañera.`, `Estimación de Garmin, con bañeras de 150 litros.${S.fspan === 'ever' ? ' Casi no hay datos anteriores a 2026.' : ''}`);
}
function paella(f) {
  const pl = f.kcal / 650, pans = pl / 10, n = Math.min(36, Math.ceil(pans));
  return card('fc-pan', 'Paellas quemadas', num(pl), 'platos de paella', `<div class="pans" style="--c:${n > 16 ? 6 : n > 9 ? 5 : 3}">${[...Array(n)].map((_, i) => `<i style="--p:${up(pans - i) * 100}%"><img src="${img('f_paella')}" alt=""></i>`).join('')}</div>`, `Has quemado ${num(f.kcal)} kcal entrenando, lo mismo que tienen <b>${num(pans)} ${Math.round(pans) === 1 ? 'paella' : 'paellas'}</b> para diez personas.`, `Contando unas 650 kcal por plato.${pans > 36 ? ` Se ven 36 paellas de ${num(pans)}.` : ''}`);
}
function clock(f) {
  const m = Math.max(...f.hours, 1), best = f.hours.indexOf(Math.max(...f.hours)), arc = i => { const r = 46 + 50 * f.hours[i] / m, a = pol(46, i * 15), b = pol(r, i * 15), c = pol(r, i * 15 + 13.5), d = pol(46, i * 15 + 13.5); return f.hours[i] ? `<path class="${i === best ? 'mx' : ''}" d="M${a}L${b}A${r} ${r} 0 0 1 ${c}L${d}A46 46 0 0 0 ${a}Z"/>` : ''; };
  return card('fc-clock', 'Tu hora favorita', best + ':00', 'es cuando más entrenas', `<div class="orb"><svg viewBox="-112 -112 224 224" role="img" aria-label="Salidas por hora del día"><circle r="98" class="o0"/>${[...Array(24)].map((_, i) => arc(i)).join('')}${[0, 6, 12, 18].map(h => { const [x, y] = pol(105, h * 15); return `<text x="${x}" y="${y + 5}" text-anchor="middle">${h}</text>`; }).join('')}</svg>${art('sol_luna')}</div>`, `<b>${f.hours[best]} de tus ${num(f.n)}</b> entrenos empezaron entre las ${best}:00 y las ${(best + 1) % 24}:00.`, 'En la hora local de cada sitio.');
}
function week(f) {
  const m = Math.max(...f.dow, 1), b = f.dow.indexOf(Math.max(...f.dow)), DAY = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo'];
  return card('fc-wkd', 'Tu día fuerte', DAY[b][0].toUpperCase() + DAY[b].slice(1), `${num(f.dow[b])} km`, `<div class="bub">${f.dow.map((v, i) => `<div><i class="${i === b ? 'mx' : ''}" style="width:${Math.max(6, Math.sqrt(v / m) * 100)}%"></i><b>${num(v)}</b><span>${DOW[i]}</span></div>`).join('')}</div>`, `Es el día que más kilómetros acumula. El que menos, el ${DAY[f.dow.indexOf(Math.min(...f.dow))]}${Math.round(Math.min(...f.dow)) ? `: ${num(Math.min(...f.dow))} km` : ', sin ninguno'}.`, 'Cuanto más grande el círculo, más kilómetros.');
}
function sky(f, y) {
  const m = Math.max(...Object.values(f.days), 1), top = Object.entries(f.days).sort((a, b) => b[1] - a[1])[0], cells = MON.map((n, mo) => { const c = new Date(y, mo + 1, 0).getDate(); return [...Array(c)].map((_, i) => { const d = iso(new Date(y, mo, i + 1, 12)), v = f.days[d]; return `<circle cx="${32 + i * 9.3}" cy="${mo * 15 + 9}" r="${v ? 1.6 + 5 * Math.sqrt(v / m) : .8}" class="${v ? d === top?.[0] ? 'mx' : 'on' : ''}"/>`; }).join('') + `<text x="0" y="${mo * 15 + 13}">${n.slice(0, 3)}</text>`; }).join('');
  return card('fc-sky', 'La constelación de ' + y, num(Object.keys(f.days).length), 'días con entreno', `<svg class="cal" viewBox="0 0 320 184" role="img" aria-label="Un punto por día, más grande cuantos más kilómetros">${cells}</svg>`, top ? `Tu día más largo fue el <b>${D(top[0]).getDate()} de ${MON[D(top[0]).getMonth()]}</b>, con ${num(top[1], 1)} km.` : 'Aún no hay ningún entreno.', 'Cada estrella es un día. Cuanto más grande, más kilómetros.');
}
function dreams(f) {
  const s = f.sleep; if (!s) return '';
  return card('fc-sleep', 'Tus noches', num(s.h / 24), 'días enteros durmiendo', ring(s.rem / s.h, art('cama')), `Duermes <b>${num(Math.floor(s.h / s.nights))} h ${Math.round(s.h / s.nights % 1 * 60)} min</b> de media. El ${num(s.rem / s.h * 100)} % es sueño REM y el ${num(s.deep / s.h * 100)} %, profundo.`, `${num(s.nights)} noches y ${num(s.h)} horas registradas. El anillo dorado es la parte de sueño REM.`);
}
/** Una pestana por año, con su barra de km: la tira va dentro de la cabecera fija, asi no puede separarse de ella */
function years(F, ys, k) {
  const m = Math.max(...ys.map(y => (F.spans[y].alt?.sport === 'all' ? F.spans[y].alt : F.spans[y]).km), 1);
  return `<div class="yrs" role="group" aria-label="Periodo"><button data-span="ever" aria-pressed="${k === 'ever'}"><b>Siempre</b><i style="--w:100%"></i></button>${ys.map(y => { const s = F.spans[y], a = s.alt?.sport === 'all' ? s.alt : s; return `<button data-span="${y}" aria-pressed="${y === k}" aria-label="${y}, ${num(a.km)} kilómetros"><b>${y}</b><i style="--w:${a.km / m * 100}%"></i></button>`; }).join('')}</div>`;
}
const spans = F => { const now = +F.today.slice(0, 4), ys = Object.keys(F.spans).filter(x => x !== 'ever').sort((a, b) => b - a); return [now, ys, F.spans[S.fspan] ? S.fspan : F.spans[now].n > 0 ? String(now) : ys.find(x => F.spans[x].n) || 'ever']; };
export const strip = () => { if (!S.fun || !WORLD) return ''; const [, ys, k] = spans(S.fun); return years(S.fun, ys, k); };
export function bindStrip(v) { const r = $('.yrs', v), on = $('[aria-pressed=true]', r); r.scrollLeft = on.offsetLeft - (r.clientWidth - on.offsetWidth) / 2;
  r.onclick = e => { const b = e.target.closest('[data-span]'); if (b) { S.fspan = b.dataset.span; render(true); } }; }
const SPORT = { running: 'Correr', cycling: 'Bici', road_biking: 'Bici de carretera', mountain_biking: 'Bici de montaña', hiking: 'Montaña', swimming: 'Natación', lap_swimming: 'Natación', walking: 'Caminar' };
/** El periodo en numeros: totales, km por mes (o por año) y deportes */
function totals(f, F, k) {
  const ever = k === 'ever', ys = Object.keys(F.spans).filter(x => x !== 'ever').sort(), key = ever ? ys : MON, v = ever ? ys.map(y => (F.spans[y].alt?.sport === f.sport ? F.spans[y].alt : F.spans[y].sport === f.sport ? F.spans[y] : { km: 0 }).km) : MON.map((_, i) => Object.entries(f.days).reduce((a, [d, km]) => a + (+d.slice(5, 7) === i + 1 ? km : 0), 0));
  return `<section class="fc fc-year"><h2>${ever ? 'Todos tus años' : 'Tu ' + k + ' en números'}</h2><div class="kv"><div><b>${num(f.km)}</b>km</div><div><b>${num(f.n)}</b>${f.sport === 'run' ? 'carreras' : 'entrenos'}</div><div><b>${num(f.h)} h</b>en marcha</div><div><b>${num(f.longest, 1)}</b>km, lo más largo</div><div><b>${num(f.kcal)}</b>kcal</div>${f.walked ? `<div><b>${num(f.walked / 1e6, 1)}</b>millones de pasos</div>` : ''}</div>
  <h3>Kilómetros por ${ever ? 'año' : 'mes'}</h3>${columns({ label: 'Kilómetros', data: v.map(x => Math.round(x)), labels: key.map(x => ever ? x.slice(2) : x[0].toUpperCase()), tips: key.map((x, i) => `${x}: ${num(v[i], 1)} km`), hint: ever ? 'Toca un año.' : 'Toca un mes.' })}
  ${f.sports.length > 1 ? `<table>${f.sports.map(([t, n, km]) => `<tr><td>${SPORT[t] || esc(t.replace(/_/g, ' '))}</td><td>${num(n)} ${n === 1 ? 'vez' : 'veces'}</td><td>${num(km)} km</td></tr>`).join('')}</table>` : ''}</section>`;
}
const records = () => { const r = S.garmin?.records || []; return r.length ? `<section class="fc fc-rec"><h2>Tus récords</h2><table>${r.map(x => `<tr><td>${esc(x.name)}</td><td><b>${x.type === 7 ? num(x.value / 1000, 1) + ' km' : mmss(x.value)}</b></td><td>${x.date ? `${short(x.date)}/${x.date.slice(2, 4)}` : ''}</td></tr>`).join('')}</table><p class="fo">Los que tiene guardados Garmin, de cualquier año.</p></section>` : ''; };
export function funView() {
  const F = S.fun; if (!F || !WORLD) return '<p class="loading dots">Desplegando el mapa</p>';
  const [now,, k] = spans(F), base = F.spans[k], f = base.alt && base.alt.sport === S.fsport ? base.alt : base, all = f.sport === 'all' || (!f.sport && k === 'ever'), ever = k === 'ever', home = S.home || S.places[S.plan.today] || 'alicante', j = f.journey[home], r = j.reached, n = j.next, H = HOMES[home];
  const say = r ? `${ever ? 'Con todo lo que llevas' : all ? `Con todo lo de ${k}` : +k === now ? `Con lo corrido en ${k}` : `Con lo que corriste en ${k}`} habrías llegado de ${H} a ${r.city}` : f.km ? `Acabas de salir de ${H}` : `Tu viaje de ${k} empieza en ${H}`;
  const seg = (l, a, d) => `<div class="seg" role="group" aria-label="${l}">${a.map(([v, t]) => `<button data-${d}="${v}" aria-pressed="${v === (d === 'sport' ? f.sport : d === 'home' ? home : S.wide ? '1' : '0')}">${t}</button>`).join('')}</div>`;
  return `<div class="pad fun">${base.alt ? seg('Deporte', [['run', 'Corriendo'], ['all', 'Todos los deportes']], 'sport') : ''}
  <section class="fc fc-trip"><div class="hd">${art('globo')}<h1>${esc(say)}</h1></div>${seg('Salida', Object.entries(HOMES).map(([v, t]) => [v, 'Desde ' + t]), 'home')}${world(f, home, S.wide)}${f.km > 3600 ? '' : seg('Zoom', [['0', 'De cerca'], ['1', 'El mundo']], 'wide')}
  <p><b>${num(f.km)} km</b> ${all ? 'sumando todos los deportes' : 'corriendo'}.${n ? ` Próxima ciudad: <b>${esc(n.city)}</b>. Te faltan ${num(n.left)} km.` : ' Ya has pasado por todas las ciudades.'}</p><p class="fo">En línea recta. El círculo naranja marca hasta dónde habrías llegado.</p></section>
  ${f.n ? totals(f, F, k) + moon(f) + climb(f) + (ever ? '' : sky(f, +k)) + heart(f) + (f.litres >= 1 ? bath(f) : '') + paella(f) + clock(f) + week(f) + dreams(f) + records() : `<p>Aún no hay entrenos en ${k}. Tus estadísticas aparecerán aquí cuando hagas el primero.</p>`}</div>`;
}
export function bindFun(v) {
  v.onclick = e => { const b = e.target.closest('button'); if (!b) return; const d = b.dataset; if (d.sport) S.fsport = d.sport; else if (d.home) S.home = d.home; else if (d.wide) S.wide = d.wide === '1'; else return; render(true); }; }
