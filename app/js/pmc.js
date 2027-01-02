// Forma, fatiga y estado (pmc.py), para leer con el pulgar: un medidor de estado y una sola grafica que se recorre arrastrando.
import { S, render } from './main.js';
import { esc, short, MON, D, fix } from './util.js';
import { tip } from './tips.js';
const W = 340, L = 26, R = 6, TOP = 44, A = 236, F = 286, H = 306, INK = '#1d1637', GRID = '#e5d6a5', FIT = '#1971c2', TIRED = '#d6336c';
const SPANS = [[42, '6 semanas'], [90, '3 meses'], [999, 'Todo']];
const ZONES = [[-40, -30, 'Muy cargado', '#a61e4d', '#fff'], [-30, -10, 'Cargando', '#e8741e', INK], [-10, 5, 'Equilibrado', '#e3cf8d', INK], [5, 25, 'Fresco', '#69c37a', INK]];
const SAY = { 'muy descansado': 'Muy descansado: si dura mucho, pierdes forma.', fresco: 'Estás fresco: buen momento para apretar.', equilibrado: 'Estás equilibrado: ni fresco ni cansado.', cargando: 'Estás acumulando carga: así se mejora, si luego descansas.', 'muy cargado': 'Vas muy cargado: toca aflojar.' };
const sign = v => (Math.round(v) > 0 ? '+' : '') + Math.round(v);
let G = null; // dias y escalas de la grafica que hay en pantalla
const zoneOf = v => { const k = ZONES.findIndex(([, hi]) => v < hi); return k < 0 ? 3 : k; };
/** Sitio de la aguja: cuatro tramos igual de anchos, aunque no midan lo mismo */
const needle = v => { const k = zoneOf(v), [lo, hi] = ZONES[k]; return (k + Math.min(Math.max((v - lo) / (hi - lo), .04), .96)) * 25; };
function chart(span) {
  const end = S.pmc.goals.at(-1)?.date, past = S.pmc.past.slice(-span), ahead = S.pmc.ahead.filter(x => end && x.date <= end), all = [...past, ...ahead], n = all.length, now = past.length - 1;
  const hi = Math.max(...all.map(q => Math.max(q.ctl, q.atl)), 20) * 1.05, lo = Math.max(0, Math.min(...all.map(q => Math.min(q.ctl, q.atl))) - 5), top = Math.max(...all.map(q => q.tss), 1);
  const x = i => L + 4 + i / (n - 1) * (W - L - R - 4), y = v => A - (v - lo) / (hi - lo) * (A - TOP), step = hi - lo > 45 ? 20 : 10, bw = Math.max((W - L - R) / n * .7, 1);
  let s = `<svg class="ch pmc" viewBox="0 0 ${W} ${H}" role="slider" tabindex="0" aria-label="Forma y fatiga por día" aria-valuemin="0" aria-valuemax="${n - 1}" aria-valuenow="${now}">`;
  if (ahead.length) s += `<rect x="${x(now)}" y="0" width="${W - x(now)}" height="${F}" fill="#ffefc2"/>`;
  for (let v = Math.ceil(lo / step) * step; v < hi; v += step) s += `<line x1="${L}" x2="${W}" y1="${y(v)}" y2="${y(v)}" stroke="${GRID}"/><text x="${L - 4}" y="${y(v) + 5}" text-anchor="end">${v}</text>`;
  // El hueco entre las dos curvas es el estado: naranja si manda la fatiga, verde si manda la forma
  const fill = [[], []], side = (k, p) => fill[k].push(`M${p.map(q => q.map(v => v.toFixed(1)).join(' ')).join('L')}Z`);
  for (let i = 1; i < n; i++) { const a = all[i - 1], b = all[i], d = a.atl - a.ctl, e = b.atl - b.ctl, xa = x(i - 1), xb = x(i), pa = [[xa, y(a.ctl)], [xa, y(a.atl)]], pb = [[xb, y(b.atl)], [xb, y(b.ctl)]];
    if (d * e >= 0) side(d + e > 0 ? 0 : 1, [...pa, ...pb]); else { const t = d / (d - e), m = [xa + (xb - xa) * t, y(a.ctl + (b.ctl - a.ctl) * t)]; side(d > 0 ? 0 : 1, [...pa, m]); side(e > 0 ? 0 : 1, [m, ...pb]); } }
  s += `<path d="${fill[0].join('')}" fill="#ffc078" opacity=".65"/><path d="${fill[1].join('')}" fill="#8ce99a" opacity=".65"/>`;
  all.forEach((q, i) => { if (q.tss) { const h = Math.max(q.tss / top * (F - A - 12), 2); s += `<rect x="${x(i) - bw / 2}" y="${F - h}" width="${bw}" height="${h}" fill="#7c70a0" opacity="${i > now ? .4 : .85}"/>`; } });
  const path = (k, a, b) => all.slice(a, b + 1).map((q, i) => (i ? 'L' : 'M') + x(a + i).toFixed(1) + ' ' + y(q[k]).toFixed(1)).join(''), thin = n > 200 ? .6 : 1;
  for (const [k, c, w] of [['atl', TIRED, 2.5], ['ctl', FIT, 4]]) { s += `<path d="${path(k, 0, now)}" fill="none" stroke="${c}" stroke-width="${w * thin}" stroke-linejoin="round"/>`; if (ahead.length) s += `<path d="${path(k, now, n - 1)}" fill="none" stroke="${c}" stroke-width="${w * .75 * thin}" stroke-dasharray="5 4"/>`; }
  s += `<line x1="${L}" x2="${W}" y1="${F}" y2="${F}" stroke="${INK}" stroke-width="1.5"/>`;
  let names = '';
  for (const g of S.pmc.goals) { const i = all.findIndex(q => q.date === g.date); if (i < 0) continue; const low = g.kind === 'race'; s += `<line x1="${x(i)}" x2="${x(i)}" y1="${low ? 36 : 18}" y2="${F}" stroke="${INK}" stroke-width="1.5" stroke-dasharray="2 3"/>`; names += `<text x="${Math.min(x(i) + 3, W)}" y="${low ? 32 : 14}" text-anchor="end" class="g">${low ? 'Carrera' : 'Test'} ${D(g.date).getDate()}/${D(g.date).getMonth() + 1}</text>`; }
  s += names;
  let m = null, lastX = -99; all.forEach((q, i) => { const k = q.date.slice(0, 7); if (k !== m && (m || q.date.endsWith('-01')) && x(i) - lastX > 36 && x(i) < W - 22) { s += `<text x="${x(i)}" y="${H - 4}">${MON[D(q.date).getMonth()].slice(0, 3)}</text>`; lastX = x(i); } m = k; });
  G = { all, now, x, y, n };
  return s + `<g class="cur"><line y1="${TOP}" y2="${F}" stroke="${INK}" stroke-width="2"/><circle r="6" fill="${TIRED}" stroke="#fff" stroke-width="2"/><circle r="6" fill="${FIT}" stroke="#fff" stroke-width="2"/></g></svg>`;
}
const head = (q, i, now) => i === now ? 'Hoy' : short(q.date) + (i > now ? ', si cumples el plan' : '');
/** Lleva el cursor a un dia: mueve la linea, la aguja y los numeros de arriba, sin repintar la pantalla */
function at(i) {
  const box = document.querySelector('.fit'); if (!box || !G) return; i = Math.max(0, Math.min(G.n - 1, i)); const q = G.all[i], svg = box.querySelector('svg.pmc'), c = svg.querySelector('.cur'), X = G.x(i); G.i = i;
  c.firstElementChild.setAttribute('x1', X); c.firstElementChild.setAttribute('x2', X);
  c.querySelectorAll('circle').forEach((o, k) => { o.setAttribute('cx', X); o.setAttribute('cy', G.y(k ? q.ctl : q.atl)); });
  const set = (k, v) => { box.querySelector(`[data-f="${k}"]`).textContent = v; }, z = ZONES[zoneOf(q.tsb)][2].toLowerCase();
  set('day', head(q, i, G.now)); set('ctl', Math.round(q.ctl)); set('atl', Math.round(q.atl)); set('tss', q.tss || 'libre'); set('tsb', `${sign(q.tsb)}, ${z}`);
  box.querySelector('.needle').style.left = needle(q.tsb) + '%'; box.querySelector('[data-home]').hidden = i === G.now;
  svg.setAttribute('aria-valuenow', i); svg.setAttribute('aria-valuetext', `${head(q, i, G.now)}: forma ${Math.round(q.ctl)}, fatiga ${Math.round(q.atl)}, estado ${sign(q.tsb)}, ${z}`);
}
const drag = e => { const s = e.target.closest?.('svg.pmc'); if (!s || !G || e.type === 'pointermove' && e.pointerType === 'mouse' && !e.buttons) return; const b = s.getBoundingClientRect(), X = (e.clientX - b.left) / b.width * W; at(Math.round((X - L - 4) / (W - L - R - 4) * (G.n - 1))); };
document.addEventListener('pointerdown', drag); document.addEventListener('pointermove', drag);
document.addEventListener('keydown', e => { const k = { ArrowLeft: -1, ArrowRight: 1 }[e.key]; if (k && e.target.matches?.('svg.pmc')) { e.preventDefault(); at(G.i + k); } });
document.addEventListener('click', e => { if (e.target.closest?.('[data-home]')) at(G.now); });
export function pmcView() {
  const p = S.pmc; if (!p?.past?.length) return '<p class="soft dots">Calculando tu forma</p>';
  const q = p.past.at(-1), was = p.past.at(-29), d = was ? Math.round(q.ctl) - Math.round(was.ctl) : 0, span = S.pspan || 42, next = p.goals[0], goal = next && p.ahead.find(x => x.date === next.date), svg = chart(span);
  requestAnimationFrame(() => at(G.now));
  return `${tip('pmc', 'Tu forma', 'h2')}<p>${SAY[p.zone]} ${d > 1 ? `Tu forma ha subido ${d} puntos en cuatro semanas.` : d < -1 ? `Tu forma ha bajado ${-d} puntos en cuatro semanas.` : 'Tu forma está igual que hace cuatro semanas.'}</p>
  <div class="fit"><div class="fday"><b data-f="day">Hoy</b><button data-home hidden>Volver a hoy</button></div>
  <div class="kv"><div style="border-top:7px solid ${FIT}"><b data-f="ctl">${Math.round(q.ctl)}</b>forma</div><div style="border-top:7px solid ${TIRED}"><b data-f="atl">${Math.round(q.atl)}</b>fatiga</div><div style="border-top:7px solid #7c70a0"><b data-f="tss">${q.tss || 'libre'}</b>carga del día</div></div>
  <p class="fst">Estado: <b data-f="tsb">${sign(q.tsb)}</b></p>
  <div class="gauge" aria-hidden="true"><i class="needle" style="left:${needle(q.tsb)}%"></i>${ZONES.map(([, , t, bg, ink]) => `<span style="background:${bg};color:${ink}">${t}</span>`).join('')}</div>
  ${svg}<p class="soft fh">Arrastra el dedo por la gráfica. Lo amarillo es tu plan.</p></div>
  <div class="seg" role="group" aria-label="Periodo">${SPANS.map(([n, t]) => `<button data-pspan="${n}" aria-pressed="${n === span}">${t}</button>`).join('')}</div>
  ${goal ? `<p class="soft">Con el plan de ahora llegas a «${esc(fix(next.title))}» con estado ${sign(goal.tsb)} y forma ${Math.round(goal.ctl)}.</p>` : ''}`;
}
/** [estado con signo, nombre de la zona] de hoy, para la ficha de Datos */
export const zoneNow = () => { const q = S.pmc?.past?.at(-1); return q && [sign(q.tsb), ZONES[zoneOf(q.tsb)][2].toLowerCase()]; };
export const pickSpan = b => { S.pspan = +b.dataset.pspan; render(true); };
