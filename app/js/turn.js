// Pasar de un mundo a otro: los dos mapas se mueven juntos, con las flechas o siguiendo el dedo.
import { S, world } from './main.js';
import { calm } from './anim.js';
import { $, add, img } from './util.js';
import { art } from './map.js';
const EASE = 'cubic-bezier(.22,.75,.25,1)';
/** Espera (poco) a que el dibujo del mundo nuevo este listo, para que no entre en blanco */
export const ready = w => { const i = new Image(); i.src = img(art(w)); return Promise.race([i.decode().catch(() => {}), new Promise(r => setTimeout(r, 350))]); };
/** dir 1: entra por la derecha. from: pixeles que ya lo ha arrastrado el dedo */
export function turn(dir, from, change) {
  const v = $('#view'), W = v.clientWidth, y = scrollY;
  if (calm()) { change(); scrollTo(0, y); return; }
  const old = v.cloneNode(true); old.removeAttribute('id'); old.querySelectorAll('[id]').forEach(e => e.removeAttribute('id')); old.setAttribute('aria-hidden', 'true'); old.inert = true;
  old.className = 'gone-w'; old.style.top = v.offsetTop + 'px'; old.style.height = v.offsetHeight + 'px'; old.style.transform = '';
  v.style.transform = ''; turn.busy = true; change(); scrollTo(0, y); document.body.append(old);
  const o = { duration: Math.max(180, 380 * (1 - Math.abs(from) / W)), easing: EASE, fill: 'both' };
  old.animate([{ transform: `translateX(${from}px)` }, { transform: `translateX(${-dir * W}px)` }], o);
  const a = v.animate([{ transform: `translateX(${from + dir * W}px)` }, { transform: 'none' }], o);
  const end = () => { old.remove(); a.cancel(); turn.busy = false; }; a.finished.then(end, end);
}
export function drag(v) {
  const m = $('.map', v); let x0 = null, y0, dx = 0, on = false, t0, peek = null, side = 0;
  // El mundo de al lado asoma mientras se arrastra
  const show = () => { const s = dx > 0 ? -1 : 1; if (peek && s !== side) { peek.remove(); peek = null; } if (!peek && !$(s < 0 ? '#hl' : '#hr').disabled) { side = s; peek = document.createElement('div'); peek.className = 'gone-w'; peek.style.top = v.offsetTop + 'px'; peek.style.height = v.offsetHeight + 'px'; peek.innerHTML = `<div class="map"><img class="bg" src="${img(art(add(S.week, 7 * s)))}" alt=""></div>`; document.body.append(peek); } if (peek) peek.style.transform = `translateX(${dx + side * v.clientWidth}px)`; };
  const drop = () => { peek?.remove(); peek = null; };
  m.ontouchstart = e => { if (e.touches.length > 1 || turn.busy) { x0 = null; return; } x0 = e.touches[0].clientX; y0 = e.touches[0].clientY; dx = 0; on = false; t0 = Date.now(); if (x0 < 24) x0 = null; }; // el borde es del gesto de volver de iOS
  m.ontouchmove = e => { if (x0 === null) return; dx = e.touches[0].clientX - x0; const dy = e.touches[0].clientY - y0; if (!on) { if (Math.abs(dy) > 12 && Math.abs(dy) > Math.abs(dx)) { x0 = null; return; } if (Math.abs(dx) < 10) return; on = true; }
    if ($(dx > 0 ? '#hl' : '#hr').disabled) dx *= .25; if (!calm()) { v.style.transform = `translateX(${dx}px)`; show(); } };
  m.ontouchend = m.ontouchcancel = e => { if (!on || x0 === null) return; on = false; x0 = null; const dir = dx > 0 ? -1 : 1, quick = Math.abs(dx) > 30 && Date.now() - t0 < 250;
    if (e.type === 'touchend' && !$(dir < 0 ? '#hl' : '#hr').disabled && (quick || Math.abs(dx) > v.clientWidth * .28)) { const p = peek; peek = null; return void world(dir, dx).finally(() => p?.remove()); }
    v.style.transform = ''; if (!calm()) v.animate([{ transform: `translateX(${dx}px)` }, { transform: 'none' }], { duration: 220, easing: EASE }); if (peek && !calm()) { const p = peek; peek = null; p.animate([{ transform: p.style.transform }, { transform: `translateX(${side * v.clientWidth}px)` }], { duration: 220, easing: EASE }).onfinish = () => p.remove(); } else drop(); };
}
