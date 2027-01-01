// Tiras de fotogramas: una imagen con n fotogramas en fila, movida con Web Animations. Sin movimiento si el iPhone lo pide.
import { img } from './util.js';
export const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
export const N = { d_golpe: 6, d_recalenta: 6, d_recibe: 3, d_impacto: 5, d_vapor: 5, d_contragolpe: 4, d_polvo: 4, d_lacrar: 5, d_romper: 4, d_sobre: 4, d_fuego: 5, d_ofendido: 4, d_enfado: 4, d_cede: 4, d_estratega: 4, d_eco_novato: 4, d_eco_diesel: 4, d_eco_ciclista: 4, d_eco_record: 4, d_celebra: 6, d_jadea: 4, d_duerme: 4, d_tiembla: 4, d_bebe: 5, d_cosquillas: 4, d_derrumbe: 5, d_estira: 4, d_baila: 6, d_aulla: 6, d_resaca: 4 };
/** Deja el elemento en el fotograma f */
export function frame(el, name, f = 0) { el.getAnimations().filter(a => a.id === 'tira').forEach(a => a.cancel()); el.style.backgroundImage = `url(${img(name)})`; el.style.backgroundSize = N[name] * 100 + '% 100%'; el.style.backgroundPosition = f / (N[name] - 1) * 100 + '% 0'; }
/** Reproduce la tira y se queda en el ultimo fotograma */
export function play(el, name, ms, loops = 1) {
  const n = N[name]; frame(el, name, loops === Infinity ? 2 : n - 1); if (calm()) return Promise.resolve();
  const a = el.animate([...Array(n)].map((_, i) => ({ backgroundPosition: i / (n - 1) * 100 + '% 0', offset: i / n, easing: 'step-end' })).concat({ backgroundPosition: '100% 0', offset: 1 }), { duration: ms, iterations: loops, id: 'tira' });
  return a.finished.catch(() => {});
}
/** El buho protesta y acaba cediendo. Sin animar se queda escribiendo de mala gana. */
export async function grump(el, live) {
  frame(el, 'd_cede', 3); if (!live || calm()) return;
  await load(['d_enfado', 'd_cede']); if (!el.isConnected) return;
  await play(el, 'd_enfado', 900, 3); if (el.isConnected) await play(el, 'd_cede', 2000);
}
export const load = names => Promise.all(names.map(n => { const i = new Image(); i.src = img(n); return i.decode().catch(() => {}); }));
