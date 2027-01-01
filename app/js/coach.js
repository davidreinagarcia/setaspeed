import { S, loadPlan, fail, today, dayOf } from './main.js';
import { api, cached } from './api.js';
import { $, esc, fix, img } from './util.js';
import { grump } from './anim.js';
let msgs = cached('chat')?.messages || null, waiting = !!cached('chat')?.pending, timer = 0;
const QS = () => { const s = dayOf(today()); if (msgs?.at(-1)?.role === 'coach' && /lo monto sin rechistar/.test(msgs.at(-1).text)) return ['Me da igual, salgo', 'Vale, me quedo']; return [s?.done && s.kind !== 'rest' ? '¿Qué tal el entreno de hoy?' : '¿Cómo enfoco lo de hoy?', '¿Cómo voy para mi objetivo?', 'Estoy fundido, ¿qué cambio?', '¿Qué semana me espera?', s?.party ? 'Al final no salgo de fiesta' : 'Esta noche salgo de fiesta']; };
const inline = t => esc(t).replace(/\*\*(?=\S)(.+?)\*\*/g, '<strong>$1</strong>').replace(/(^|[^\w*])\*(?=\S)([^*\n]+?)\*(?![\w*])/g, '$1<em>$2</em>');
/** Lo justo de markdown: negrita, cursiva, listas y parrafos. Todo pasa antes por esc(). */
export function rich(t) {
  const out = []; let list = null;
  for (const l of String(t).replace(/\r/g, '').split('\n')) {
    const m = /^\s*(?:([-•*])|(\d+)[.)])\s+(.+)$/.exec(l), tag = m && (m[1] ? 'ul' : 'ol');
    if (m) { if (list?.tag !== tag) out.push(list = { tag, li: [] }); list.li.push(inline(m[3])); continue; }
    list = null; const s = l.trim(); if (!s) out.push(null); else if (typeof out.at(-1) === 'string') out[out.length - 1] += '<br>' + inline(s); else out.push(inline(s.replace(/^#+\s+(.+)$/, '**$1**')));
  }
  return out.filter(Boolean).map(b => typeof b === 'string' ? `<p>${b}</p>` : `<${b.tag}>${b.li.map(x => `<li>${x}</li>`).join('')}</${b.tag}>`).join('');
}
const bubble = m => m.role === 'user' ? `<div class="msg me">${esc(m.text)}</div>` : `${m.mood === 'enfado' ? '<div class="grump" role="img" aria-label="El búho, enfadado, apunta el cambio"></div>' : ''}<div class="msg rich">${rich(m.text)}${m.changes?.length ? `<div class="moved"><b>Plan actualizado</b><ul>${m.changes.map(c => `<li>${esc(fix(c))}</li>`).join('')}</ul></div>` : ''}</div>`;
const list = () => (!msgs ? '<p class="soft dots">Buscando al búho</p>' : msgs.length ? '' : `<div class="say" style="margin-bottom:16px"><img src="${img('owl')}" alt=""><div>Tengo delante tu plan, tus carreras y cómo has dormido. Cuéntame qué pasa y adapto el plan a ti.</div></div>`) + (msgs || []).map(bubble).join('') + (waiting ? '<div class="msg think"><img src="' + img('owl_head') + '" alt=""><span class="dots">El búho está mirando tu plan</span></div>' : '');
const ARROW = '<svg viewBox="0 0 12 12" width="22" height="22" aria-hidden="true" shape-rendering="crispEdges"><path fill="currentColor" d="M5 1h2v1h1v1h1v1h1v1h1v2H9V6H8V5H7v6H5V5H4v1H3v1H1V5h1V4h1V3h1V2h1z"/></svg>';
export const coachView = () => `<div class="chat"><div class="msgs" id="msgs" aria-live="polite">${list()}</div><div class="qs ${msgs?.length ? '' : 'all'}">${QS().map(q => `<button>${esc(q)}</button>`).join('')}</div><form class="ask"><div class="box"><textarea id="q" rows="1" aria-label="Mensaje para el coach" placeholder="Escribe al coach" maxlength="4000" autocapitalize="sentences">${esc(S.draft)}</textarea><button id="snd" aria-label="Enviar">${ARROW}</button></div></form></div>`;
const paint = down => { const b = $('#msgs'); if (!b) return; const near = b.scrollHeight - b.scrollTop - b.clientHeight < 80; b.innerHTML = list(); b.querySelectorAll('.grump').forEach(x => grump(x)); const qs = $('.qs'); if (qs) { qs.classList.toggle('all', !msgs?.length); qs.innerHTML = QS().map(q => `<button>${esc(q)}</button>`).join(''); } if (down || near) b.scrollTop = b.scrollHeight; ready(); };
/** Una respuesta larga se lee desde su principio */
const toReply = () => { const b = $('#msgs'), l = b && [...b.querySelectorAll('.msg')].at(-1); if (!l) return; const g = l.previousElementSibling?.matches('.grump') && l.previousElementSibling; b.scrollTop = Math.min(b.scrollHeight, (g || l).offsetTop - b.offsetTop - 12); if (g) grump(g, true); };
const ready = () => { const b = $('#snd'); if (b) b.disabled = waiting || !$('#q').value.trim(); };
/** La caja crece con el texto hasta seis lineas; a partir de ahi se desplaza por dentro */
function grow() {
  const q = $('#q'), b = $('#msgs'); if (!q) return; const near = b.scrollHeight - b.scrollTop - b.clientHeight < 80, max = 24 * 6 + 20;
  q.style.height = 'auto'; const h = q.scrollHeight; q.style.height = Math.min(h, max) + 'px'; q.style.overflowY = h > max ? 'auto' : 'hidden';
  if (h > max && q.selectionEnd === q.value.length) q.scrollTop = h; if (near) b.scrollTop = b.scrollHeight; ready();
}
const set = t => { S.draft = t; const q = $('#q'); if (q) { q.value = t; grow(); } };
/** El servidor piensa aparte: se pregunta hasta que conteste, tambien al volver a abrir la app */
function poll(ms = 2500) { clearTimeout(timer); timer = setTimeout(async () => {
  if (document.hidden) return poll(ms);
  try { const n = msgs?.length, r = await api('chat'); msgs = r.messages; waiting = r.pending; if (waiting) { paint(); return poll(); } const more = n !== msgs.length; paint(more); if (more) toReply(); if (msgs.at(-1)?.changes?.length) await loadPlan(); } catch (e) { if (e.kind === 'auth') { waiting = false; paint(); fail(e); } else poll(6000); }
}, ms); }
async function send(text) {
  text = text.trim(); if (!text || waiting) return; msgs = [...(msgs || []), { role: 'user', text }]; waiting = true; set(''); paint(true);
  try { await api('chat', { method: 'POST', body: { message: text } }); poll(); }
  catch (e) { msgs.pop(); waiting = false; set(text); paint(); fail(e); }
}
export function bindCoach(v) {
  v.onclick = e => { const b = e.target.closest('.qs button'); if (b) send(b.textContent); };
  const q = $('#q'); $('form', v).onsubmit = e => { e.preventDefault(); send(q.value); };
  $('#snd').onpointerdown = e => e.preventDefault(); // que el teclado no se cierre al enviar
  q.oninput = () => { S.draft = q.value; grow(); }; q.onkeydown = e => { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); send(q.value); } };
  paint(true); grow(); document.fonts?.ready.then(grow); if (S.draft) { q.focus(); q.selectionStart = q.selectionEnd = q.value.length; }
  if (!waiting || !timer) api('chat').then(r => { if (timer && waiting) return; msgs = r.messages; waiting = r.pending; paint(true); if (waiting) poll(); }).catch(e => { msgs ||= []; if (waiting) poll(6000); paint(); fail(e); });
}
