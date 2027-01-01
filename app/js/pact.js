// Pacto de Lacre: un voto antes de salir. El veredicto lo pone el servidor (pact.py) con las vueltas del reloj.
import { $, esc, img } from './util.js';
import { sheet, closeSheet, loadPlan, render, fail } from './main.js';
import { api } from './api.js';
import { calm, frame, play, load } from './anim.js';
export function pactCard(s) {
  const p = s.pact; if (!p) return '';
  if (!p.vow) return `<button class="pact" id="pact"><i class="env" aria-hidden="true"></i><span><b>Pacto de Lacre</b>Promete algo antes de salir y séllalo.</span></button>`;
  const st = !p.judged ? ['violeta', 'Pacto sellado', p.text] : p.kept ? ['dorado', 'Pacto cumplido', `${p.text}. ${p.why}.`] : p.kept === false ? ['roto', 'Pacto roto', `${p.text}. ${p.why}.`] : ['violeta', 'Pacto sin veredicto', `${p.why}.`];
  const body = `<img src="${img('sello_' + st[0])}" alt=""><span><b>${st[1]}</b>${esc(st[2])}</span>`;
  return p.judged || s.done ? `<div class="pact ${st[0]}">${body}</div>` : `<button class="pact" id="pact" aria-label="Cambiar el pacto: ${esc(p.text)}">${body}</button>`;
}
export function bindPact(v, s) { const b = $('#pact', v); if (!b) return; const e = $('.env', b); if (e) frame(e, 'd_sobre'); b.onclick = () => choose(s); }
function choose(s) {
  const p = s.pact; load(['d_lacrar']);
  sheet(`<h2 style="margin-top:0">Pacto de Lacre</h2><p>Elige un voto. Cuando llegue el entreno, el sello se vuelve dorado o se parte.</p><form id="pf"><fieldset class="vows"><legend class="sr">Tu voto</legend>${p.options.map((o, i) => `<label><input type="radio" name="v" value="${o.id}" ${p.vow === o.id || (!p.vow && !i) ? 'checked' : ''}><span>${esc(o.text)}</span></label>`).join('')}</fieldset><div class="acts"><button class="btn wide">${p.vow ? 'Cambiar el voto' : 'Sellar el pacto'}</button>${p.vow ? '<button type="button" class="btn alt wide" id="pno">Retirar el pacto</button>' : ''}</div><p id="pm" role="status" style="margin-top:12px"></p></form>`, d => {
    const send = async vow => { const bs = d.querySelectorAll('#pf button'); bs.forEach(b => b.disabled = true); $('#pm', d).textContent = '';
      try { await api('reino/pact', { method: 'POST', body: { session: s.id, vow } });
        if (vow && d.open) { d.insertAdjacentHTML('beforeend', '<div class="wax"><i></i></div>'); $('#pf', d).style.visibility = 'hidden'; const w = $('.wax i', d); await play(w, 'd_lacrar', 1100); await new Promise(f => setTimeout(f, calm() ? 0 : 450)); }
        if (d.open) closeSheet(); await loadPlan(); render(true);
      } catch (e) { bs.forEach(b => b.disabled = false); $('#pm', d).textContent = e.message; if (e.kind === 'auth') { closeSheet(); fail(e); } } };
    $('#pf', d).onsubmit = e => { e.preventDefault(); send(new FormData(e.target).get('v')); }; const n = $('#pno', d); if (n) n.onclick = () => send(null);
  });
}
/** Al llegar el entreno: el sello se parte o reluce */
export function pactReveal(box, s) { const p = s.pact; if (!p?.judged || p.kept == null || calm()) return; const i = $('.pact img', box); if (!i) return;
  if (p.kept) { i.animate([{ transform: 'scale(.4)', opacity: 0 }, { transform: 'scale(1.25)', opacity: 1, offset: .6 }, { transform: 'none' }], { duration: 600, delay: 500, easing: 'steps(6)', fill: 'backwards' }); return; }
  const e = document.createElement('i'); e.className = 'env brk'; frame(e, 'd_romper'); i.replaceWith(e); setTimeout(() => play(e, 'd_romper', 700), 600); }
