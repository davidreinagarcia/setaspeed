// El Asedio: la estrategia del test o la carrera, km a km. Se decide antes y se analiza despues; no hay nada en directo.
import { S, today, sheet, closeSheet, loadPlan, render, fail } from './main.js';
import { api, cached } from './api.js';
import { $, esc, img, mmss } from './util.js';
import { play, frame } from './anim.js';
const pick = {};
const TIPS = [['Sal frenado', 'El primer kilómetro tiene que parecerte fácil. Si no, vas pasado.'], ['Coge tu sitio', 'Respira, suelta los hombros y clava el ritmo.'], ['Aguanta la línea', 'Aquí no se gana nada: solo se puede perder. Mismo ritmo, kilómetro a kilómetro.'], ['Aprieta un pelo', 'Si has cumplido el plan, ahora adelantas a gente.'], ['Todo fuera', 'Vacía el depósito. Lo que quede no sirve para mañana.']];
const phases = n => n > 5 ? [[1, 1], [2, 2], [3, n - 2], [n - 1, n - 1], [n, n]] : n > 3 ? [[1, 1], [2, 2], [3, n - 2], [n - 1, n - 1], [n, n]].filter(p => p[1] >= p[0]) : [[1, 1], [2, n - 1], [n, n]];
const tips = n => n > 3 ? TIPS : [TIPS[0], TIPS[2], TIPS[4]];
const scene = body => `<div class="siege" style="background-image:url(${img('sala')})">${body}</div>`;
function route(splits) {
  let c = 0; const cum = splits.map(s => c += s);
  return `<ol class="walls">${phases(splits.length).map(([a, b], i) => { const p = splits.slice(a - 1, b), lo = Math.min(...p), hi = Math.max(...p), [t, d] = tips(splits.length)[i]; return `<li><i class="sh" style="background-image:url(${img('escudo_plan')})">${a === b ? a : `${a}-${b}`}</i><span><b>${t}</b>${d}</span><em><b>${mmss(lo)}${hi > lo ? `-${mmss(hi).slice(-2)}` : ''}</b>paso ${mmss(cum[b - 1])}</em></li>`; }).join('')}</ol>`;
}
export function siegeView(s) {
  const g = s.siege; if (!g) return '';
  if (s.done) return `<h2>El Asedio</h2><div id="siege">${after(cached('reino/siege/' + s.id))}</div>`;
  if (s.date < today()) return '';
  if (g.plan) return `<h2>El Asedio</h2>${scene(`<i class="strat"></i><img class="flag" src="${img('bandera')}" alt="">`)}<p style="margin-top:12px">Estrategia decidida: <b>${g.km} km en ${mmss(g.plan.time_s)}</b>, a ${mmss(g.plan.time_s / g.km)} de media.</p>${route(g.plan.splits)}<button class="btn alt wide" id="replan">Cambiar la estrategia</button>`;
  if (!g.options.length) return '';
  const o = g.options.find(x => x.id === pick[s.id]) || g.options.find(x => x.id === 'nivel') || g.options[0];
  return `<h2>El Asedio</h2>${scene('<i class="strat"></i>')}<p style="margin-top:12px">${g.km} murallas, una por kilómetro. Elige cómo las tomas.</p>
  <div class="plans" role="group" aria-label="Estrategia">${g.options.map(x => `<button data-plan="${x.id}" aria-pressed="${x === o}"><span>${esc(x.name)}</span><b>${mmss(x.time_s)}</b><small>${mmss(x.time_s / g.km)} /km</small></button>`).join('')}</div><p><b>${esc(o.name)}.</b> ${esc(o.why)}</p>${route(o.splits)}<button class="btn wide" id="seal" data-plan-id="${o.id}">Izar la bandera con este plan</button><p id="sm" role="status" class="soft" style="margin-top:10px"></p>`;
}
function after(r) {
  if (!r) return '<p class="soft dots">Contando murallas</p>';
  return `${scene(`<i class="strat"></i><img class="flag" src="${img('bandera')}" alt="">`)}<p class="fn2"><b>${r.held} de ${r.walls.length}</b> murallas ${r.planned ? 'según el plan' : 'a ritmo parejo'}, en <b>${mmss(r.total_s)}</b></p>
  <div class="held">${r.walls.map(w => `<div><i class="sh" style="background-image:url(${img(w.ok ? 'escudo_oro' : 'escudo_roto')})">${w.km}</i><b>${mmss(w.s)}</b><span>${w.diff ? `${w.diff > 0 ? '+' : '−'}${Math.abs(w.diff)} s` : 'clavado'}</span>${w.hr ? `<small>${w.hr} ppm</small>` : ''}</div>`).join('')}</div>${r.say.map(x => `<p>${esc(x)}</p>`).join('')}<p class="soft">Escudo dorado: a 4 s o menos ${r.planned ? 'de tu plan' : 'de un reparto parejo; no elegiste estrategia'}. En el último, más rápido también vale.</p>`;
}
export function bindSiege(v, s) {
  const st = $('.strat', v); if (!s.siege) return;
  if (st) { frame(st, 'd_estratega', 3); setTimeout(() => st.isConnected && play(st, 'd_estratega', 2600), 350); }
  v.querySelectorAll('[data-plan]').forEach(b => { b.onclick = () => { pick[s.id] = b.dataset.plan; render(true); }; });
  const send = async (plan, b) => { b.disabled = true; try { await api('reino/siege', { method: 'POST', body: { session: s.id, plan } }); await loadPlan(); render(true); } catch (e) { b.disabled = false; const m = $('#sm', v); if (m) m.textContent = e.message; if (e.kind === 'auth' || !m) fail(e); } };
  const a = $('#seal', v), c = $('#replan', v); if (a) a.onclick = () => send(a.dataset.planId, a); if (c) c.onclick = () => send(null, c);
  if (s.done) { const p = 'reino/siege/' + s.id, had = JSON.stringify(cached(p)); api(p, { timeout: 60000 }).then(r => { const x = $('#siege', v); if (x && JSON.stringify(r) !== had) { x.innerHTML = after(r); const i = $('.strat', x); frame(i, 'd_estratega', 3); } }).catch(e => { const x = $('#siege', v); if (x && had === 'null') x.innerHTML = `<p class="soft">${esc(e.message)}</p>`; }); }
}
