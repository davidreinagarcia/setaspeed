// Graficas SVG a mano. Cada marca con data-tip escribe su valor en la linea .tip que va debajo.
import { esc, mmss } from './util.js';
const W = 340, GRID = '#e5d6a5';
export const wrap = (svg, tip = '') => `<div>${svg}<div class="tip" aria-live="polite">${tip}</div></div>`;
const open = (h, label) => `<svg class="ch" viewBox="0 0 ${W} ${h}" role="img" aria-label="${esc(label)}">`;
document.addEventListener('pointerdown', tip); document.addEventListener('pointermove', tip);
function tip(e) { const t = e.target.closest?.('[data-tip]'); if (t) t.closest('svg').nextElementSibling.textContent = t.dataset.tip; }

export function columns({ data, labels, tips, label, color = '#d9480f', hint = 'Toca una barra.', ref }) {
  const H = 156, B = H - 24, top = Math.max(...data, ref?.v || 0, 1), step = [5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 5000, 10000, 20000].find(s => top / s <= 4) || top, mx = Math.ceil(top / step) * step * 1.02;
  const y = v => B - v / mx * (B - 10), w = (W - 38) / data.length; let s = open(H, label);
  for (let v = 0; v <= mx; v += step) s += `<line x1="34" x2="${W}" y1="${y(v)}" y2="${y(v)}" stroke="${GRID}"/><text x="30" y="${y(v) + 4}" text-anchor="end">${v >= 1000 ? v / 1000 + 'k' : v}</text>`;
  data.forEach((v, i) => { const x = 36 + i * w, bw = Math.min(24, w - 3);
    s += `<rect x="${x + (w - bw) / 2}" y="${y(v)}" width="${bw}" height="${Math.max(B - y(v), 0)}" fill="${Array.isArray(color) ? color[i] : color}" stroke="#1d1637" stroke-width="2" shape-rendering="crispEdges"/><rect data-tip="${esc(tips[i])}" x="${x}" y="0" width="${w}" height="${B}" fill="transparent"/>`;
    if (labels[i]) s += `<text x="${x + w / 2}" y="${H - 6}" text-anchor="middle">${labels[i]}</text>`; });
  if (ref) s += `<line x1="34" x2="${W}" y1="${y(ref.v)}" y2="${y(ref.v)}" stroke="#574f72" stroke-width="1.5" stroke-dasharray="6 4"/>`;
  return wrap(s + '</svg>', hint);
}

export function line({ points, label, color = '#7048e8', fmt = v => Math.round(v), dots, invert, ref, band, area, hint, h = 150, xl, alt }) {
  const p = points.filter(q => q.v != null); if (p.length < 2) return '<p class="soft">Aún no hay datos suficientes.</p>';
  const all = p.map(q => q.v).concat(ref ? ref.v : [], band || []); let lo = Math.min(...all), hi = Math.max(...all); const m = (hi - lo || 2) * .1; lo -= m; hi += m;
  const B = h - 22, y = v => { const f = (v - lo) / (hi - lo); return 8 + (invert ? f : 1 - f) * (B - 12); };
  const x0 = p[0].x ?? 0, x1 = p.at(-1).x ?? p.length - 1, x = (q, i) => 42 + ((q.x ?? i) - x0) / (x1 - x0 || 1) * (W - 50);
  let s = open(h, label); if (band) s += `<rect x="42" y="${Math.min(y(band[0]), y(band[1]))}" width="${W - 42}" height="${Math.abs(y(band[0]) - y(band[1]))}" fill="#3fae3a" opacity=".3"/>`;
  if (alt?.length > 1) { const a0 = Math.min(...alt.map(q => q.v)), sp = Math.max(Math.max(...alt.map(q => q.v)) - a0, 40); // perfil del terreno, al fondo; menos de 40 m no se exagera
    s += `<path d="M42 ${B}${alt.map(q => `L${x(q).toFixed(1)} ${(B - 4 - (q.v - a0) / sp * B * .42).toFixed(1)}`).join('')}L${W - 8} ${B}Z" fill="#8a7f6a" opacity=".32"/>`; }
  const span = hi - lo, step = (fmt === mmss ? [5, 10, 15, 20, 30, 60, 120, 300, 600] : [1, 2, 5, 10, 20, 25, 50, 100, 200, 500]).find(q => span / q <= 4.5) || span / 3;
  for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) { if (ref && Math.abs(y(v) - y(ref.v)) < 11 && v !== ref.v) continue; s += `<line x1="40" x2="${W}" y1="${y(v)}" y2="${y(v)}" stroke="${GRID}"/><text x="36" y="${y(v) + 4}" text-anchor="end">${fmt(v)}</text>`; }
  const mark = ref ? `<text x="44" y="${y(ref.v) + (invert ? 15 : -5)}" style="font-weight:700;paint-order:stroke;stroke:#fffaea;stroke-width:4px">${esc(ref.name)}</text>` : '';
  if (ref) s += `<line x1="40" x2="${W}" y1="${y(ref.v)}" y2="${y(ref.v)}" stroke="#574f72" stroke-width="1.5" stroke-dasharray="6 4"/>`;
  let d = '', pen = false; points.forEach((q, i) => { if (q.v == null) { if (xl === 'time') pen = false; return; } const j = p.indexOf(q); d += (pen ? 'L' : 'M') + x(q, j).toFixed(1) + ' ' + y(q.v).toFixed(1); pen = true; });
  if (area) s += `<path d="${d}L${x(p.at(-1), p.length - 1)} ${B}L42 ${B}Z" fill="${color}" opacity=".12"/>`;
  s += `<path d="${d}" fill="none" stroke="${color}" stroke-width="3" stroke-linejoin="miter" shape-rendering="crispEdges"/>`;
  s += mark;
  const bw = Math.max((W - 50) / p.length, 3); p.forEach((q, i) => { s += `<rect data-tip="${esc(q.tip)}" x="${x(q, i) - bw / 2}" y="0" width="${bw}" height="${B}" fill="transparent"/>`; });
  if (dots) p.forEach((q, i) => { s += `<rect x="${x(q, i) - 5}" y="${y(q.v) - 5}" width="10" height="10" fill="${color}" stroke="#1d1637" stroke-width="2"/><text x="${x(q, i) - (i === p.length - 1 ? 10 : 0)}" y="${y(q.v) + (i === p.length - 1 ? 1 : y(q.v) < 24 ? 21 : -10)}" text-anchor="${i === p.length - 1 ? 'end' : i ? 'middle' : 'start'}" style="font-weight:700;fill:#1d1637;paint-order:stroke;stroke:#fffaea;stroke-width:4px">${fmt(q.v)}</text><text x="${x(q, i)}" y="${h - 4}" text-anchor="middle">${esc(q.l)}</text>`; });
  else if (xl !== 'time') s += `<rect x="${x(p.at(-1), p.length - 1) - 5}" y="${y(p.at(-1).v) - 5}" width="10" height="10" fill="${color}" stroke="#1d1637" stroke-width="2"/>`;
  if (!dots) s += `<text x="42" y="${h - 4}">${esc(p[0].l)}</text><text x="${W}" y="${h - 4}" text-anchor="end">${esc(p.at(-1).l)}</text>`;
  return wrap(s + '</svg>', hint ?? 'Último: ' + esc(p.at(-1).tip));
}

export function stacked({ rows, keys, label, hint }) {
  const H = 150, B = H - 22, mx = Math.max(...rows.map(r => keys.reduce((a, k) => a + (r[k.k] || 0), 0)), 1), w = (W - 34) / rows.length; let s = open(H, label);
  for (let v = 0; v <= mx; v += 3 * 3600) { const y = B - v / mx * (B - 8); s += `<line x1="30" x2="${W}" y1="${y}" y2="${y}" stroke="${GRID}"/><text x="26" y="${y + 4}" text-anchor="end">${v / 3600}h</text>`; }
  rows.forEach((r, i) => { let y = B; const bw = Math.min(20, w - 3), x = 34 + i * w + (w - bw) / 2;
    keys.forEach(k => { const hh = (r[k.k] || 0) / mx * (B - 8); if (hh > 0) { s += `<rect x="${x}" y="${y - hh}" width="${bw}" height="${hh}" fill="${k.c}" stroke="#1d1637" stroke-width="1.5" shape-rendering="crispEdges"/>`; y -= hh; } });
    s += `<rect data-tip="${esc(r.tip)}" x="${34 + i * w}" y="0" width="${w}" height="${B}" fill="transparent"/>`; if (r.l) s += `<text x="${x + bw / 2}" y="${H - 5}" text-anchor="middle">${r.l}</text>`; });
  return `<div class="key">${keys.map(k => `<span><i style="background:${k.c}"></i>${k.n}</span>`).join('')}</div>` + wrap(s + '</svg>', hint);
}

const TYPE = { warmup: 'Calentar', cooldown: 'Soltar', recovery: 'Trote', interval: 'Serie' };
export function flat(steps, kind) { // mismo desenrollado que reino.flat_steps, solo para dibujar
  const o = []; const go = l => l.forEach(s => { if (s.type === 'repeat') { for (let i = 0; i < s.n; i++) go(s.steps); return; }
    const pace = s.pace && [1000 / s.pace[1], 1000 / s.pace[0]], free = ['test', 'race'].includes(kind) && s.type === 'interval' && !pace, v = pace ? (pace[0] + pace[1]) / 2 : free ? 221 : s.hill ? 240 : 330;
    o.push({ sec: s.sec || s.dist_m / 1000 * v, dist: s.dist_m, pace, hr: s.hr, v, type: s.type, hill: !!s.hill, hard: s.type === 'interval' && !!(pace || free || s.hill) }); }); go(steps || []); return o;
}
const RECTA = s => s.type === 'interval' && s.sec <= 30 && !s.hill;
const long = s => s.dist_m ? (s.dist_m >= 2000 ? String(+(s.dist_m / 1000).toFixed(1)).replace('.', ',') + ' km' : Math.round(s.dist_m) + ' m') : s.sec < 60 ? s.sec + ' s' : s.sec % 60 ? mmss(s.sec) + ' min' : s.sec / 60 + ' min';
const how = s => { if (!s.pace) return s.hill ? 'cuesta arriba, por esfuerzo' : s.hr ? `suave, pulso de ${s.hr[0]} a ${s.hr[1]}` : 'suave, que puedas hablar'; const a = mmss(1000 / s.pace[1]), b = mmss(1000 / s.pace[0]); return a === b ? `a ${a}/km` : `de ${a} a ${b}/km`; };
/** El entreno por escrito, paso a paso: [color, titulo, detalle] */
export function phases(steps, kind) {
  const T = flat(steps, kind).reduce((a, s) => a + s.sec, 0), free = s => ['test', 'race'].includes(kind) && s.type === 'interval' && !s.pace;
  return (steps || []).map(s => {
    if (s.type === 'repeat') { const w = s.steps.find(x => x.type === 'interval') || s.steps[0], rest = s.steps.find(x => x.type === 'recovery'), jog = rest ? ` Entre una y otra, ${long(rest)} de trote.` : '';
      return RECTA(w) ? [1, `${s.n} rectas de ${long(w)}`, `Aceleraciones cortas, ${how(w)}.${jog} No son series: corre rápido pero suelto, sin esprintar. Sirven para soltar la zancada.`]
        : w.hill && w.sec <= 20 ? [1, `${s.n} cuestas cortas de ${long(w)}`, `Potentes y sueltas, sin llegar a reventar. Entre una y otra, ${mmss(rest?.sec || 90)} min bajando andando.`]
        : [1, w.hill ? `${s.n} cuestas de ${long(w)}` : `${s.n} series de ${long(w)}`, `${w.hill ? 'Fuerte, por esfuerzo' : 'Cada una ' + how(w)}.${jog}`]; }
    if (s.type === 'recovery') return [0, `Trote de ${long(s)}`, 'Descanso entre bloques.'];
    if (s.type === 'cooldown') return [0, `Soltar ${long(s)}`, 'Muy suave, para acabar.'];
    if (s.pace || s.hill || free(s)) return [1, `${['test', 'race'].includes(kind) ? 'La carrera' : 'Tramo rápido'}: ${long(s)}`, free(s) ? 'A tope.' : how(s).replace(/^./, c => c.toUpperCase()) + (['test', 'race'].includes(kind) ? '.' : ', seguido.')];
    const main = flat([s], kind)[0].sec > T / 2; return [0, `${main ? 'Rodaje' : 'Calentar'}: ${long(s)}`, how(s).replace(/^./, c => c.toUpperCase()) + '.'];
  });
}
const listed = (steps, kind) => `<ol class="phases">${phases(steps, kind).map(([hard, a, b]) => `<li class="${hard ? 'hard' : ''}"><b>${esc(a)}</b><span>${esc(b)}</span></li>`).join('')}</ol>`;
export function profile(steps, kind) {
  const f = flat(steps, kind), T = f.reduce((a, s) => a + s.sec, 0), H = 176, B = H - 24, y = v => 14 + (v - 200) / 170 * (B - 22); let x = 38, s = open(H, 'Ritmo previsto por tramos');
  for (const v of [210, 240, 270, 300, 330]) s += `<line x1="36" x2="${W}" y1="${y(v)}" y2="${y(v)}" stroke="${GRID}"/><text x="32" y="${y(v) + 4}" text-anchor="end">${mmss(v)}</text>`;
  // El tramo suave que ocupa mas de media sesion es el rodaje, no el calentamiento. Sin bordes negros: en tramos cortos o seguidos se juntan y tapan el color. Las rectas van ensanchadas.
  const name = q => !q.hard && q.sec > T / 2 ? 'Rodaje suave' : RECTA({ type: q.type, sec: q.dist ? 999 : q.sec, hill: q.hill }) ? 'Recta' : TYPE[q.type], ws = f.map(q => Math.max(q.sec / T * (W - 40), 5)), k = (W - 40) / ws.reduce((a, b) => a + b, 0);
  f.forEach((q, i) => { const w = ws[i] * k, thin = w < 8; s += `<rect data-tip="${name(q)}: ${q.dist ? (q.dist >= 2000 ? String(+(q.dist / 1000).toFixed(1)).replace('.', ',') + ' km' : Math.round(q.dist) + ' m') : mmss(q.sec) + ' min'}, ${q.pace ? `de ${mmss(q.pace[0])} a ${mmss(q.pace[1])} /km` : q.hill ? 'cuesta, por esfuerzo' : q.hard ? 'a tope' : q.hr ? `pulso de ${q.hr[0]} a ${q.hr[1]}` : 'suave, a sensaciones'}" x="${x}" y="${y(q.v)}" width="${thin ? w : w - 1.5}" height="${B - y(q.v)}" fill="${q.hard ? '#d9480f' : '#3fae3a'}" shape-rendering="crispEdges"/>`; x += w; });
  s += `<line x1="38" x2="${W - 2}" y1="${B}" y2="${B}" stroke="#1d1637" stroke-width="2"/>`;
  return `<div class="key"><span><i style="background:#d9480f"></i>Fuerte</span><span><i style="background:#3fae3a"></i>Suave</span></div>` + wrap(s + `<text x="38" y="${H - 6}">0</text><text x="${W}" y="${H - 6}" text-anchor="end">${Math.round(T / 60)} min</text></svg>`, 'Más alto, más rápido. Toca un tramo.') + listed(steps, kind);
}
