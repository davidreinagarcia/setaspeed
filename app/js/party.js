// Modo fiesta: la noche en la que Boletus se desmelena y la manana de despues. El plan lo recoloca party.py; aqui solo se ve y se activa.
import { S, today, sessions, go, loadPlan, render, sheet, closeSheet, fail } from './main.js';
import { api } from './api.js';
import { $, esc, img, long } from './util.js';
import { partyPose, partyBg } from './cast.js';
import { stage } from './bole.js';
import { rich } from './coach.js';
import { grump } from './anim.js';
const CRY = ['¡Esta canción es la mía!', 'Mañana corro. Mañana. Lo juro.', '¡El calentamiento era esto!', 'Farola, tú sí que me entiendes.'];
/** La fiesta va de las 20:00 con el entreno hecho (22:00 sin hacer) a 6:00; la ventana llega del servidor, en su hora (party.window) */
const sec = () => Date.now() / 1000;
export const gigOn = s => !!s?.gig && sec() >= s.gig[0] && sec() < s.gig[1];
export const gigNow = () => sessions().find(gigOn);
export const danced = s => !!s?.party && (!s.gig || sec() >= s.gig[0]);
export const hung = s => !!s?.hangover && (!s.hang_from || sec() >= s.hang_from);
/** Cabecera del dia de fiesta o de resaca */
export function partyView(s) {
  if (s.party && !danced(s)) return `<div class="gigt"><b>Esta noche, modo fiesta</b><span>${s.kind === 'rest' ? 'Se abre la pista a las 22:00.' : s.done ? 'Entreno hecho: la pista abre a las 20:00.' : 'La pista abre a las 20:00 si has entrenado. Si te escaqueas, a las 22:00.'}</span></div>`;
  if (s.party) return `<div class="arena gig" style="background-image:url(${img(partyBg(s.date))})"><i class="lights"></i>${stage('party', 'a')}<img class="b" src="${img(partyPose(s.date))}" alt="Boletus dándolo todo"></div><div class="gigt"><b>Modo fiesta${s.party === 'suave' ? ' tranquila' : ''}</b><span>«${CRY[Number(s.date.slice(8)) % CRY.length]}»</span></div>`;
  if (hung(s)) return `<div class="arena gig" style="background-image:url(${img('c_sala_resaca')})">${stage('hang', 'a')}<img class="b still" src="${img('f_mate2')}" alt="Suero, el caracol enfermero"></div><div class="gigt"><b>Resaca, nivel uno</b><span>Suero receta agua, comida y sofá. La HRV y el pulso de anoche no cuentan.</span></div><details><summary>Cuándo deja de ser una resaca</summary><p>Si alguien está confuso, vomita sin parar, respira lento, tiene la piel fría o azulada o no despierta, no es resaca. No le dejes a solas y llama al 112 (911 en Estados Unidos).</p></details>`;
  return '';
}
export const partyButton = s => s.kind === 'logged' || s.date < today() ? '' : s.party ? '<button class="btn alt wide" id="noparty">Al final no salgo</button>' : '<button class="btn alt wide" id="party">Esa noche salgo de fiesta</button>';
const post = (d, body) => api('reino/party/' + d, { method: 'POST', body, timeout: 120000 });
const changes = l => l?.length ? `<div class="moved"><b>Plan actualizado</b><ul>${l.map(c => `<li>${esc(c)}</li>`).join('')}</ul></div>` : '';
function told(r, grumpy) {
  sheet(`<h2 style="margin-top:0">${r.on ? 'Modo fiesta' : 'Plan de vuelta'}</h2>${grumpy ? '<div class="grump" role="img" aria-label="El búho, enfadado, apunta el cambio"></div>' : ''}<div class="msg rich">${rich(r.text)}${changes(r.changes)}</div><div class="acts"><button class="btn wide" id="ok">Entendido</button></div>`, d => { const g = $('.grump', d); if (g) grump(g, true); $('#ok', d).onclick = closeSheet; });
}
async function set(s, body, say) {
  try { const r = await post(s.date, body); await loadPlan(); render(true);
    if (r.on || body.on === false) return told(r, r.on);
    sheet(`<h2 style="margin-top:0">El búho se pone serio</h2><div class="say"><img src="${img('owl')}" alt=""><div class="rich">${rich(r.text)}</div></div><div class="acts"><button class="btn wide" id="stay">Me quedo</button><button class="btn alt wide" id="force">Salgo igual</button></div><p class="soft" id="pm" role="status"></p>`, d => {
      $('#stay', d).onclick = closeSheet; $('#force', d).onclick = e => { e.target.disabled = true; $('#pm', d).textContent = 'Recolocando el plan…'; set(s, { level: 'bestia', force: true }, m => { $('#pm', d).textContent = m; e.target.disabled = false; }); }; });
  } catch (e) { if (e.kind === 'auth') { closeSheet(); fail(e); } else say(e.message); }
}
export function bindParty(v, s) {
  const on = $('#party', v), off = $('#noparty', v);
  if (off) off.onclick = () => { off.disabled = true; off.textContent = 'Devolviendo el plan…'; set(s, { on: false }, m => { off.disabled = false; off.textContent = m; }); };
  if (on) on.onclick = () => sheet(`<h2 style="margin-top:0">¿Cómo de fiesta?</h2><p>${long(s.date)}. El plan se recoloca solo.</p><div class="acts"><button class="btn wide" data-l="bestia">A lo bestia</button><button class="btn alt wide" data-l="suave">Tranquila, un par y a casa</button></div><p class="soft" id="pm" role="status"></p>`, d => { d.querySelectorAll('[data-l]').forEach(b => { b.onclick = () => { d.querySelectorAll('[data-l]').forEach(x => { x.disabled = true; }); $('#pm', d).textContent = 'Recolocando el plan…'; set(s, { level: b.dataset.l }, m => { $('#pm', d).textContent = m; d.querySelectorAll('[data-l]').forEach(x => { x.disabled = false; }); }); }; }); });
}
