// Propuesta del coach sobre un test o carrera cercanos: el buho llama desde cualquier pantalla, el popup sale en el entreno que la provoco y solo el corredor decide.
import { S, go, dayOf, sheet, closeSheet, loadPlan, render, fail, notice } from './main.js';
import { api } from './api.js';
import { $, esc, fix, img, monday, dow, DOW, short } from './util.js';
let shown = null;
export const loadAsk = async () => { S.ask = (await api('reino/overload/proposal')).proposal; bell(); };
export const asking = s => S.ask && s.date === S.ask.day;
export function bell() {
  let b = $('#ask'); const on = !!S.ask && !document.body.classList.contains('still') && !(S.open && dayOf(S.ask.day) && S.open === String(dayOf(S.ask.day).id));
  if (!on) return b?.remove();
  if (b) return;
  b = document.createElement('button'); b.id = 'ask'; b.setAttribute('aria-label', 'El coach te propone un cambio. Toca para verlo'); b.innerHTML = `<img src="${img('owl_head')}" alt=""><i>!</i>`;
  b.onclick = () => { const s = dayOf(S.ask.day); shown = null; if (s) go({ tab: 'map', screen: null, week: monday(S.ask.day), open: String(s.id) }); else askSheet(); };
  document.body.append(b);
}
export const askCard = s => asking(s) ? `<button class="now askc" id="askc"><img src="${img('buho_ceja')}" alt=""><span><b>El coach te propone un cambio</b>${esc(fix(S.ask.title))}, el ${DOW[dow(S.ask.date)]} ${short(S.ask.date)}. Tú decides.</span></button>` : '';
export function bindAsk(v, s) {
  const c = $('#askc', v); if (!c) return; c.onclick = askSheet;
  if (shown !== S.ask.id && !$('#sheet').open) { shown = S.ask.id; setTimeout(() => { if (S.open === String(s.id) && S.ask && !$('#sheet').open) askSheet(); }, 450); }
}
function askSheet() {
  const p = S.ask; if (!p) return;
  sheet(`<h2 style="margin-top:0">¿Cambiamos ${esc(fix(p.title))}?</h2><div class="say"><img src="${img('buho_ceja')}" alt=""><div>${esc(p.text)}</div></div>
  <h3>Lo que cambiaría</h3><ul class="mv">${p.changes.map(x => `<li>${esc(fix(x))}</li>`).join('')}</ul>
  <details><summary>Qué lo ha hecho saltar</summary><p>${esc(p.why)}.</p></details><p id="aerr" role="alert"></p>
  <div class="acts" style="margin-top:8px"><button class="btn wide" id="ok">Aprobar el cambio</button><button class="btn alt wide" id="keep">Dejarlo como está</button></div>`, el => {
    const act = async what => {
      const bs = el.querySelectorAll('.acts button'); bs.forEach(b => { b.disabled = true; });
      try {
        const r = await api(`reino/overload/proposal/${p.id}/${what}`, { method: 'POST', body: {}, timeout: 90000 });
        S.ask = null; closeSheet(); await loadPlan(); bell(); render(true);
        notice(what === 'reject' ? 'Se queda como estaba. Mandas tú.' : r.watch_ok ? 'Plan cambiado, y el reloj también.' : 'Plan cambiado, pero el reloj no se ha enterado de todo. Vuelve a enviarlo desde el mapa.');
      } catch (e) { const o = $('#aerr', el); if (o) o.textContent = e.message; bs.forEach(b => { b.disabled = false; }); if (e.kind === 'auth') fail(e); if (e.kind === 'server') loadAsk().then(() => render(true)).catch(fail); }
    };
    $('#ok', el).onclick = () => act('accept'); $('#keep', el).onclick = () => act('reject');
  });
}
