// Invocar al buho: pide 1 o 2 semanas al coach, espera (el estado vive en el servidor) y ensena el borrador antes de tocar el plan.
import { S, sheet, closeSheet, loadPlan, render, fail, notice, go } from './main.js';
import { api } from './api.js';
import { $, esc, fix, img, add, monday, dow, DOW, short, num, isRun } from './util.js';
import { icon } from './cast.js';
let timer = null, sending = false;
const SAY = ['Mirando tus últimas carreras', 'Contando lo que has dormido', 'Repasando el libro de entrenos', 'Colocando a los jefes', 'Comprobando que no te pases de kilómetros'];
const draft = () => S.owl?.draft;

export function summonCard() {
  const d = draft(), st = d?.status, [t, x, b] =
    st === 'thinking' ? ['El búho está escribiendo', `Del ${short(d.start)} al ${short(d.end)}. Puedes cerrar la app, él sigue.`, 'Ver']
    : st === 'ready' || st === 'applying' ? ['¡Plan nuevo listo!', `Del ${short(d.start)} al ${short(d.end)}. Míralo antes de aceptarlo.`, 'Abrir']
    : st === 'error' ? ['El búho se ha perdido', 'Toca para volver a llamarlo.', 'Llamar']
    : ['Invocar al búho', `Te escribe la próxima semana o las dos próximas.${S.owl ? ` Hay plan hasta el ${short(S.owl.plan_until || S.owl.next_start)}.` : ''}`, 'Llamar'];
  return `<button class="summon ${st || ''}" id="summon"><i class="moon"></i><img src="${img('owl')}" alt=""><span><b>${t}</b>${x}</span><em>${b}</em></button>`;
}
export const loadOwl = async () => { S.owl = await api('reino/draft'); watch(); };
function watch() {
  clearTimeout(timer);
  if (draft()?.status !== 'thinking') return;
  timer = setTimeout(async () => {
    if (document.hidden) return watch();
    try { await loadOwl(); } catch { return watch(); }
    if (draft()?.status === 'thinking') return;
    if ($('#sheet').open && $('#owlwait')) openOwl(); else if (!$('#sheet').open && S.tab === 'map' && !S.open && !S.screen) render(true);
  }, 5000);
}
export function openOwl() { const s = draft()?.status; (s === 'thinking' ? waitView : s === 'ready' || s === 'applying' ? preview : ask)(); }

function ask() {
  const nx = S.owl?.next_start || add(monday(S.plan.today), 7), after = S.owl?.plan_until ? add(S.owl.plan_until, 1) : nx;
  const st = { weeks: 1, start: nx }, two = after > nx;
  sheet(`<div class="night"><i class="moon"></i><img src="${img('owl')}" alt=""></div><h2 style="margin-top:14px">Invocar al búho</h2>
  <p>Mira tus carreras, tu descanso y tus notas, y escribe los niveles. Nada cambia hasta que tú lo aceptes.</p>
  <label id="lw">¿Cuánto?</label><div class="seg" id="weeks" role="group" aria-labelledby="lw"><button data-v="1" aria-pressed="true">Una semana</button><button data-v="2" aria-pressed="false">Dos semanas</button></div>
  ${two ? `<label id="ls">¿Desde cuándo?</label><div class="seg" id="start" role="group" aria-labelledby="ls"><button data-v="${nx}" aria-pressed="true">El ${short(nx)}, revisando lo que hay</button><button data-v="${after}" aria-pressed="false">El ${short(after)}, al acabar el plan</button></div>` : `<p class="soft">Empieza el ${DOW[dow(nx)]} ${short(nx)}.</p>`}
  <label for="wish">¿Algo que deba saber?</label><input type="text" id="wish" maxlength="280" placeholder="El jueves tengo examen" autocomplete="off">
  <p class="soft" id="oerr" role="alert"></p><button class="btn wide" id="call">Tocar el cuerno</button>`, d => {
    for (const k of ['weeks', 'start']) { const g = $('#' + k, d); if (g) g.onclick = e => { const b = e.target.closest('button'); if (!b) return; st[k] = k === 'weeks' ? +b.dataset.v : b.dataset.v; g.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x === b)); }; }
    $('#call', d).onclick = async e => {
      e.target.disabled = true; $('#oerr', d).textContent = '';
      try { await api('reino/draft', { method: 'POST', body: { ...st, note: $('#wish', d).value } }); await loadOwl(); render(true); openOwl(); }
      catch (err) { $('#oerr', d).textContent = err.message; e.target.disabled = false; if (err.kind === 'auth') fail(err); }
    };
  });
}
function waitView() {
  const d = draft();
  sheet(`<div class="night fly" id="owlwait"><i class="moon"></i><img src="${img('owl')}" alt=""></div><h2 style="margin-top:14px">El búho está escribiendo</h2><p class="dots" id="osay" role="status">${SAY[0]}</p><p class="soft">Del ${short(d.start)} al ${short(d.end)}. Suele tardar unos minutos. Puedes cerrar esto y volver luego.</p>`);
  let i = 0; const t = setInterval(() => { const e = $('#osay'); if (!e) return clearInterval(t); e.textContent = SAY[++i % SAY.length]; }, 4000);
}
function preview() {
  const d = draft(), runs = d.items.filter(i => isRun(i.kind)), boss = d.items.filter(i => i.tier === 'boss').length, rest = d.items.filter(i => i.kind === 'rest').length, weeks = [...new Set(d.items.map(i => monday(i.date)))];
  sheet(`<h2 style="margin-top:0">Plan del ${short(d.start)} al ${short(d.end)}</h2><div class="say"><img src="${img('owl')}" alt=""><div>${esc(d.summary)}</div></div>
  <div class="kv"><div><b>${num(runs.reduce((a, i) => a + (i.km_target || 0), 0))}</b>km previstos</div><div><b>${boss}</b>${boss === 1 ? 'jefe' : 'jefes'}</div><div><b>${rest}</b>${rest === 1 ? 'descanso' : 'descansos'}</div></div>
  ${weeks.map(w => `<h3 style="margin-top:14px">Semana del ${short(w)}</h3><ul class="mv lv">${d.items.filter(i => monday(i.date) === w).map(i => `<li class="${i.tier || ''}"><img src="${img(icon(i))}" alt=""><span><b>${DOW[dow(i.date)]} ${short(i.date)}</b>${esc(fix(i.title))}</span>${i.level ? `<u aria-label="nivel ${i.level}">${i.level}</u>` : ''}</li>`).join('')}</ul>`).join('')}
  <p class="soft">Al aceptar, sustituye lo que hubiera esos días. Los tests, la carrera y los vuelos no se tocan. Lo de los próximos 14 días va al reloj.</p><p id="oerr" role="alert"></p>
  <div class="acts" style="margin-top:8px"><button class="btn wide" id="yes">Aceptar el plan</button><button class="btn alt wide" id="again">Que lo repita</button><button class="btn alt wide" id="no">Descartar</button></div>`, el => {
    const act = async (what, then) => {
      if (sending) return; sending = true; el.querySelectorAll('.acts button').forEach(b => { b.disabled = true; });
      try { await api(`reino/draft/${d.id}/${what}`, { method: 'POST', timeout: 60000 }); await loadOwl(); await then(); }
      catch (e) { const o = $('#oerr', el); if (o) o.textContent = e.message; el.querySelectorAll('.acts button').forEach(b => { b.disabled = false; }); if (e.kind === 'auth') fail(e); }
      sending = false;
    };
    $('#yes', el).onclick = () => act('accept', async () => { closeSheet(); await loadPlan(); go({ tab: 'map', open: null, screen: null, week: monday(d.start) }); notice('Plan aceptado. Los niveles ya están en el mapa.'); });
    $('#no', el).onclick = () => act('reject', () => { closeSheet(); render(true); });
    $('#again', el).onclick = () => act('reject', () => { render(true); ask(); });
  });
}
