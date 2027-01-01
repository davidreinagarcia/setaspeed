// Boletus recorre el camino del mapa: cada nivel hecho se queda superado detras y el espera entre ese y el siguiente.
import { calm } from './anim.js';
import { idle } from './bole.js';
import { $ } from './util.js';
const PATHS = await (await fetch('js/paths.json')).json(), KEY = 'reino:paso';
/** Punto (%) del recorrido: 2.5 es a mitad de camino entre el tercer nivel y el cuarto */
export function at(map, nodes, p) {
  if (p < 0) return [nodes[0][0] + 21, nodes[0][1] + 5];
  if (p > 6) return [nodes[6][0] + (nodes[6][0] < 50 ? 21 : -21), nodes[6][1] + 5];
  const i = Math.min(Math.floor(p), 5), l = PATHS[map][i], f = (p - i) * (l.length - 1), k = Math.min(Math.floor(f), l.length - 2), r = f - k;
  return [0, 1].map(j => l[k][j] + (l[k + 1][j] - l[k][j]) * r);
}
/** Por donde va: antes del nivel de hoy, o pasado si ya esta hecho. Un descanso no hay que ganarselo: ese dia ya ha llegado y duerme nada mas pasar la cama */
export const progress = (t, done, rest) => t + (rest ? .36 : done ? .5 : -.5);
/** Huellas doradas del tramo ya andado */
export const trail = (map, nodes, p) => { let h = ''; for (let q = .25; q <= Math.min(p, 6) - .1; q += .125) if (q % 1 > .2 && q % 1 < .8) { const [x, y] = at(map, nodes, q); h += `<i class="step" data-q="${q}" style="left:${x.toFixed(1)}%;top:${y.toFixed(1)}%"></i>`; } return h; };
const read = () => { try { return JSON.parse(localStorage.getItem(KEY)); } catch { return null; } };
const save = (w, p) => { try { localStorage.setItem(KEY, JSON.stringify({ w, p })); } catch { /* sin almacenamiento: repite el paseo */ } };

/** Anda desde donde se quedo la ultima vez; al pasar por cada nivel hecho, salta y lo sella */
export function walk(box, b, { map, nodes, week, p, mood }) {
  const old = read(), from = old?.w === week ? old.p : Math.max(p - 1, -.5);
  const settle = () => { if (b.isConnected) idle(b, mood); };
  if (from >= p || calm()) { save(week, p); return settle(); }
  const W = box.clientWidth, H = box.clientHeight, goal = at(map, nodes, p), n = Math.ceil((p - from) * 12), pts = [...Array(n + 1)].map((_, i) => at(map, nodes, from + (p - from) * i / n)), px = pts.map(([x, y]) => [(x - goal[0]) / 100 * W, (y - goal[1]) / 100 * H]);
  const cum = [0]; for (let i = 1; i <= n; i++) cum.push(cum[i - 1] + Math.hypot(px[i][0] - px[i - 1][0], px[i][1] - px[i - 1][1]));
  const len = cum[n] || 1, ms = Math.min(6000, Math.max(1400, len * 9)), when = q => { const f = (q - from) / (p - from) * n, k = Math.max(0, Math.min(n - 1, Math.floor(f))); return (cum[k] + (cum[k + 1] - cum[k]) * (f - k)) / len * ms; };
  const late = [...box.querySelectorAll('.node.ok')].map(e => [e, +e.dataset.i]).filter(([, i]) => i > from && i < p); late.forEach(([e]) => e.classList.add('wait'));
  const steps = [...box.querySelectorAll('.step')].filter(e => +e.dataset.q > from); steps.forEach(e => { e.style.opacity = 0; });
  b.style.translate = `${px[0][0]}px ${px[0][1]}px`;
  const start = () => {
    if (!b.isConnected) return;
    if (!$('#victory').hidden || document.hidden || $('#sheet').open) return void setTimeout(start, 400);
    save(week, p); b.style.translate = '';
    const a = b.animate(px.map(([x, y], i) => { const dx = (px[Math.min(i + 1, n)][0] - px[Math.max(i - 1, 0)][0]); return { translate: `${x}px ${y}px`, scale: dx < -1 ? '-1 1' : '1 1', offset: cum[i] / len }; }), { duration: ms, easing: 'linear' });
    late.forEach(([e, i]) => setTimeout(() => { e.classList.remove('wait'); e.classList.add('pop'); b.firstElementChild?.parentElement.animate([{ marginTop: '0' }, { marginTop: '-26px', easing: 'ease-in' }, { marginTop: '0' }], { duration: 360, easing: 'ease-out' }); }, when(i)));
    steps.forEach(e => setTimeout(() => { e.style.opacity = ''; }, when(+e.dataset.q)));
    a.onfinish = settle;
  };
  setTimeout(start, 450);
}
