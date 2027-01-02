import { S, go, byId, today, sheet, closeSheet, fail, loadPlan, render, snapshot, diff } from './main.js';
import { api, cached } from './api.js';
import { $, esc, fix, img, num, mmss, isRun, isGym, long, gearOf, slot } from './util.js';
import { profile, flat, line, wrap } from './charts.js';
import { mates, bossInfo, easyMate } from './cast.js';
import { tip } from './tips.js';
import { missed } from './map.js';
import { pickShoe, shoeRow } from './shoes.js';
import { pactCard, bindPact } from './pact.js';
import { turns, duel } from './duel.js';
import { forgeView, bindForge } from './forge.js';
import { grump } from './anim.js';
import { askCard, bindAsk } from './ask.js';
import { siegeView, bindSiege } from './siege.js';
import { partyView, partyButton, bindParty } from './party.js';
import { senseView, hillView } from './sense.js';
import { stage, perform } from './bole.js';
import { foodView } from './food.js';
import { echoable, bindEchoes } from './echoes.js';

export function dayView(s) {
  const a = s.activity, boss = s.tier === 'boss', key = s.tier === 'fort' ? 'fortaleza' : boss ? 'jefe' : '';
  let h = '<div class="pad">' + partyView(s);
  if (boss || (s.tier && s.done)) h += `<div class="arena" style="background-image:url(${img(bossInfo(s)[2])})">${stage(!s.done ? 'scared' : !s.stars || s.stars.every(x => x.ok) ? 'win' : 'dead', 'a')}<img class="b ${s.done ? 'ko' : ''}" src="${img(bossInfo(s)[0] + (s.done ? '_ko' : ''))}" alt=""></div><p class="px" style="font-size:24px;color:#7a1fa2;margin:0 0 4px">${esc(bossInfo(s)[1])}</p>`;
  h += `<p class="soft" style="margin:0">${long(s.date)}</p><h1>${esc(fix(s.title))}</h1>`;
  if (s.level) h += `<div class="lvl ${s.tier}" aria-hidden="true">${[...Array(10)].map((_, i) => `<i class="${i < s.level ? 'on' : ''}"></i>`).join('')}</div>${tip('nivel', `Nivel ${s.level} de 10${key && ', ' + key}`, 'b')}`;
  if (a) h += `<div class="kv"><div><b>${num(a.km, 2)}</b>km</div><div><b>${a.min}</b>minutos</div><div><b>${a.pace}</b>por km</div><div><b>${a.hr ?? '·'}</b>pulso medio</div><div><b>${a.max_hr ?? '·'}</b>pulso máximo</div><div><b>${a.tl}</b>carga</div></div>${shoeRow(a.activity_id)}`;
  h += askCard(s) + siegeView(s) + (s.siege && !s.pact?.vow ? '' : pactCard(s));
  if (a) return h + `<div class="seg dseg" role="group" aria-label="Vista del entreno">${VIEWS(s).map(([k, n]) => `<button data-dsec="${k}" aria-pressed="${k === view(s)}">${n}</button>`).join('')}</div><div id="more">${more(cached('session/' + s.id), s)}</div>${view(s) === 'sum' ? foodView(s) + tail(s) : ''}</div>`;
  return h + medals(s) + `<div id="more">${planned(cached('session/' + s.id), s)}</div>` + foodView(s) + tail(s) + '</div>';
}
const VIEWS = s => [['sum', 'Resumen'], ['in', 'Por dentro'], ['cmp', echoable(s) ? 'Comparar' : 'Vueltas']];
const view = s => VIEWS(s).some(x => x[0] === S.dsec) ? S.dsec : 'sum';
const medals = s => !s.stars ? '' : `${tip('medallas', `${s.stars.filter(x => x.ok).length} de ${s.stars.length} medallas`, 'h2')}${s.stars.map(x => `<div class="star ${x.ok ? '' : 'off'}"><img src="${img('star')}" alt="${x.ok ? 'Conseguida' : 'No conseguida'}"><span><b>${esc(x.name)}</b>${esc(x.why)}</span></div>`).join('')}${s.stars.length < 3 ? '<p class="soft">No hay series registradas que comparar con el plan, así que solo se puntúa lo que se puede medir.</p>' : ''}`;
function tail(s) {
  let h = '';
  if (missed(s)) h += '<p><b>Se quedó sin hacer.</b> No pasa nada: el mapa sigue.</p>';
  if (s.extra) h += `<button class="now" style="border:3px solid var(--ink);margin-top:16px" id="extra"><img src="${img(easyMate(s.date)[0])}" alt=""><span><b>También corriste ese día</b>${num(s.extra.activity.km, 1)} km a ${s.extra.activity.pace}</span></button>`;
  h += '<div class="acts">';
  if (!isRun(s.kind) && s.kind !== 'rest' && s.date <= today()) h += `<button class="btn wide" id="done">${s.done ? 'Desmarcar' : 'Marcar como hecho'}</button>`;
  if (s.kind !== 'logged') h += `<button class="btn alt wide" id="talk">Hablarlo con el coach</button>`;
  if (s.date >= today() && !s.done && s.kind !== 'rest') h += '<button class="btn alt wide" id="cant">No puedo este día</button>';
  return h + partyButton(s) + '</div>';
}
function planned(d, s) {
  let h = ''; if (s.kind === 'rest') return (s.forge && !s.party && !s.hangover ? forgeView(s) : s.party || s.hangover ? '' : mates(s).map(mate).join('')) + `<p>${esc(fix(s.description))}</p>`;
  if (d?.steps && flat(d.steps, s.kind).some(x => x.hard)) h += `<h2>Ritmos</h2>${profile(d.steps, s.kind)}`;
  else if (s.min_target) { const hr = d?.steps && flat(d.steps, s.kind).find(x => x.hr)?.hr; h += `<div style="margin:18px 0 6px"><span class="big">${s.min_target}</span> <b>minutos</b></div>${s.km_target ? `<p>Unos ${num(s.km_target)} km${hr ? `, con el pulso entre ${hr[0]} y ${hr[1]}` : ', a sensaciones'}.</p>` : ''}`; }
  h += mates(s).map(mate).join('');
  const t = fix(s.description), list = isGym(s.kind) && t.split(/:\s|\.\s+/).find(x => x.split(', ').length > 2);
  if (list) h += `<ul class="mv">${list.split(', ').map((x, i) => `<li><label><input type="checkbox" data-mv="${i}" ${ticks(s.id).includes(i) ? 'checked' : ''}><span>${esc(x.replace(/\.$/, '').replace(/^./, c => c.toUpperCase()))}</span></label></li>`).join('')}</ul>${t.split(/(?<=\.)\s+/).filter(x => !x.includes(list.slice(0, 12))).map(x => `<p>${esc(x)}</p>`).join('')}`; else if (t) h += `<p>${esc(t)}</p>`;
  if (isRun(s.kind)) { const r = S.shoes?.shoes.find(x => x.role === (['threshold', 'vo2max', 'race_pace', 'test', 'race'].includes(s.kind) ? 'hard' : 'easy')); if (r) h += `<div class="gear">${slot(gearOf(r))}<span><small>Equipo recomendado</small><b>${esc(r.name)}</b></span></div>`; }
  return h;
}
const ticks = id => { try { return JSON.parse(localStorage.getItem('reino:hecho:' + id)) || []; } catch { return []; } };
const mate = m => `<div class="mate"><img src="${img(m[0])}" alt=""><span><b>${m[1]}</b>${m[2]}</span></div>`;
function more(d, s) {
  const v = view(s), wait = '<p class="soft dots">Cargando el detalle</p>';
  if (v === 'cmp') return (echoable(s) ? '<h2>Los Ecos</h2><div id="echo"></div>' : '') + (!d ? wait : d.laps?.length ? `<h2>Vuelta a vuelta</h2><table><tr><th>Vuelta</th><th>Metros</th><th>Ritmo</th>${d.laps.some(l => l.flat) ? '<th>En llano</th>' : ''}<th>Pulso</th></tr>${d.laps.map(l => `<tr><td>${{ WARMUP: 'Calentar', ACTIVE: 'Serie', INTERVAL: 'Vuelta', RECOVERY: 'Trote', COOLDOWN: 'Soltar' }[l.type] || 'Vuelta'} ${l.n}</td><td>${num(l.m)}</td><td>${l.pace || ''}</td>${d.laps.some(l => l.flat) ? `<td>${l.flat || ''}</td>` : ''}<td>${l.hr || ''}</td></tr>`).join('')}</table>` : '<p class="soft">Esta carrera no tiene vueltas guardadas.</p>');
  if (v === 'sum') return (!d ? wait : d.analysis ? `<h2>Lo que vio el coach</h2><div class="say"><img src="${img('owl')}" alt="">${coachText(d.analysis)}</div>` : '<button class="btn alt wide" id="ana" style="margin-top:18px">Pedir análisis al coach</button>') + medals(s) + (d && turns(d, s) ? '<button class="btn wide" id="fight" style="margin-top:18px">Ver el combate</button>' : '');
  if (!d) return wait;
  let h = ''; const goals = flat(d.steps, s.kind).filter(x => x.hard && x.pace), reps = (d.laps || []).filter(l => l.type === 'ACTIVE' && l.sec >= 60), sec = l => l.sec / l.m * 1000;
  if (goals.length && reps.length === goals.length) h += `${tip('series', 'Tus series', 'h2')}${line({ label: 'Ritmo de cada serie frente al objetivo', invert: true, dots: true, fmt: mmss, color: '#d9480f', band: goals[0].pace, points: reps.map((l, i) => ({ v: sec(l), l: (i + 1) + 'ª', tip: `Serie ${i + 1}: ${mmss(sec(l))} /km, pulso ${l.hr}, máximo ${l.max_hr}` })), hint: `Banda verde: objetivo de ${mmss(goals[0].pace[0])} a ${mmss(goals[0].pace[1])}. Más alto, más rápido.` })}`;
  return h + '<div id="curves"></div>' + hillView(d.hills) + senseView(d.sensors);
}
// El analisis repite series y cifras que ya se ven arriba: se muestran las observaciones y el resto queda plegado.
function coachText(raw) {
  const t = raw.replace(/[\u{1F300}-\u{1FAFF}]\uFE0F?\s*/gu, '').replace(/^\d+\. \d+:\d\d · .*$/gm, '').replace(/^(Las series|Series):?\s*$/gm, '').replace(/\n{3,}/g, '\n\n').trim();
  const m = t.match(/^Observaciones:?\s*$/m); if (!m) return `<div class="txt">${esc(t)}</div>`;
  const rest = t.slice(0, m.index).trim();
  return `<div><div class="txt">${esc(t.slice(m.index + m[0].length).trim())}</div>${rest ? `<details><summary>Más cifras</summary><div class="txt">${esc(rest)}</div></details>` : ''}</div>`;
}
const ZC = ['#5aa9e6', '#3fae3a', '#ffd84a', '#e8741e', '#c2255c'];
let tab = 'hr';
/** Un solo visor para las cuatro curvas: se cambia de una a otra sin perder el sitio */
function curves(r, s) {
  const mx = Math.max(...r.zones.map(z => z.sec), 1), cap = s.stars?.map(x => /pasar de (\d+) ppm/.exec(x.why)?.[1]).find(Boolean);
  const C = { hr: ['Pulso', v => v + ' ppm', { color: '#c2255c', area: true, ref: cap && { v: +cap, name: 'Tope: ' + cap } }, 'pulso'], pace: ['Ritmo', v => mmss(v) + ' /km', { invert: true, fmt: mmss, color: '#d9480f' }], stamina: ['Aguante', v => v + ' %', { color: '#1971c2', area: true }, 'aguante'], power: ['Potencia', v => v + ' W', { color: '#7048e8' }] };
  const has = Object.keys(C).filter(k => r.points.some(p => p[k] != null)); if (!has.length) return ''; if (!has.includes(tab)) tab = has[0];
  const [t, f, o, id] = C[tab], slow = tab === 'pace' && r.points.some(p => p.pace > 420);
  const pts = r.points.map(p => ({ x: p.t, v: p[tab] != null && tab === 'pace' ? Math.min(p.pace, 420) : p[tab], l: mmss(p.t), tip: `Minuto ${mmss(p.t)}, ${f(p[tab])}` }));
  return `${id ? tip(id, 'Minuto a minuto', 'h2') : '<h2>Minuto a minuto</h2>'}<div class="seg" role="group" aria-label="Curva">${has.map(k => `<button data-curve="${k}" aria-pressed="${k === tab}">${C[k][0]}</button>`).join('')}</div>${line({ label: t, points: pts, xl: 'time', h: 180, alt: r.points.filter(p => p.alt != null).map(p => ({ x: p.t, v: p.alt })), hint: 'Desliza el dedo por la curva.' + (r.points.some(p => p.alt != null) ? ' Al fondo, el perfil del terreno.' : '') + (slow ? ' Por debajo de 7:00 se dibuja plano.' : ''), ...o })}
  ${tip('zonas', 'Tiempo por zonas', 'h2')}${r.zones.map((z, i) => `<div class="zone"><span>${z.name} ${z.from ? (z.to > 900 ? z.from + '+' : z.from + '-' + (z.to - 1)) : '<' + z.to}</span><i style="width:${z.sec / mx * 100}%;background:${ZC[i]}"></i><span>${mmss(z.sec)}</span></div>`).join('')}<p class="soft">Zonas de tu coach, no las del reloj.</p>`;
}
export function bindDay(v, s) { perform(v);
  v.onclick = null; v.onchange = e => { const i = e.target.dataset?.mv; if (i == null) return; const l = new Set(ticks(s.id)); e.target.checked ? l.add(+i) : l.delete(+i); try { localStorage.setItem('reino:hecho:' + s.id, JSON.stringify([...l])); } catch { /* solo se pierde la marca */ } }; const a = s.activity, still = () => S.open === String(s.id) || S.open === s.id;
  bindParty(v, s); bindPact(v, s); bindAsk(v, s); bindSiege(v, s); bindEchoes(v, s);
  const seg = $('.dseg', v); if (seg) seg.onclick = e => { const b = e.target.closest('[data-dsec]'); if (b && b.dataset.dsec !== view(s)) { const y = scrollY; S.dsec = b.dataset.dsec; history.replaceState({ ...history.state, dsec: S.dsec }, ''); render(true); scrollTo(0, Math.min(y, document.querySelector('.dseg').offsetTop)); } };
  const wire = () => { if (s.forge && !s.party && !s.hangover) bindForge(v, s, go); const t = a && turns(cached('session/' + s.id), s), g = $('#fight', v); if (g && t) g.onclick = () => duel(t, s); if (S.duel === s.id) { if (t) { S.duel = null; duel(t, s); } }
    const b = $('#ana', v); if (b) b.onclick = async () => { b.disabled = true; b.textContent = 'Mirando tus vueltas…'; try { await api(`activity/${a.activity_id}/analysis`, { method: 'POST', timeout: 200000 }); await api('session/' + s.id); if (still()) render(true); } catch (e) { b.disabled = false; b.textContent = e.message + ' Reintentar'; } }; };
  const stream = () => { const box = $('#curves', v), p = 'reino/stream/' + a?.activity_id; if (!a || !box) return; const c = cached(p); const put = r => { const x = $('#curves', v); x.innerHTML = curves(r, s); x.onclick = e => { const b = e.target.closest('[data-curve]'); if (b) { tab = b.dataset.curve; put(r); } }; }; if (c) { put(c); return; }
    box.innerHTML = '<p class="soft dots">Trayendo las curvas de Garmin</p>'; api(p, { timeout: 60000 }).then(r => { if (still()) put(r); }).catch(e => { if (still()) $('#curves', v).innerHTML = `<p class="soft">Sin curvas: ${esc(e.message)}</p>`; }); };
  wire(); stream();
  const before = JSON.stringify(cached('session/' + s.id));
  api('session/' + s.id).then(d => { if (still() && JSON.stringify(d) !== before) { $('#more', v).innerHTML = a ? more(d, s) : planned(d, s); wire(); stream(); bindEchoes(v, s); } }).catch(e => { if (e.kind === 'auth') fail(e); else if (before === 'null' && still()) $('#more', v).innerHTML = `<p>${esc(e.message)}</p>`; });
  const on = (id, f) => { const b = $(id, v); if (b) b.onclick = f; };
  on('#shoe', () => pickShoe(a.activity_id)); on('#extra', () => go({ open: s.extra.id }));
  on('#talk', () => go({ tab: 'coach', open: null, draft: `Sobre el ${long(s.date)} (${fix(s.title)}): ` }));
  on('#done', async e => { e.target.disabled = true; try { await api(`session/${s.id}/status`, { method: 'POST', body: { status: s.done ? 'planned' : 'done' } }); await loadPlan(); render(true); } catch (err) { fail(err); e.target.disabled = false; } });
  on('#cant', () => cant(s));
}
function cant(s) {
  sheet(`<h2 style="margin-top:0">¿Qué ha pasado?</h2><p>El coach recoloca lo importante y actualiza el reloj.</p><label for="why">Motivo</label><select id="why"><option value="enfermedad">Estoy malo o fundido</option><option value="lesion">Molestia o lesión</option><option value="viaje">Viaje</option><option value="trabajo">Trabajo o clase</option><option value="otro">Otra cosa</option></select><label for="to">Hasta qué día, incluido</label><input type="date" id="to" value="${s.date}" min="${s.date}"><p class="soft" id="tl" style="margin-top:6px">${long(s.date)}</p><label for="nt">Algo que deba saber</label><input type="text" id="nt" maxlength="300" placeholder="Opcional"><div class="acts"><button class="btn wide" id="ok">Reajustar el plan</button></div><p id="om" role="status" style="margin-top:14px"></p>`, d => {
    $('#to', d).onchange = e => { $('#tl', d).textContent = e.target.value ? long(e.target.value) : ''; };
    $('#ok', d).onclick = async e => { const b = e.target, out = $('#om', d), old = snapshot(), sick = ['enfermedad', 'lesion'].includes($('#why', d).value); b.disabled = true; out.textContent = 'El coach está moviendo niveles. Suele tardar un minuto.';
      try { const { id } = await api('blocks', { method: 'POST', body: { start: s.date, end: $('#to', d).value, reason: $('#why', d).value, note: $('#nt', d).value } }); let r;
        for (let i = 0; i < 80; i++) { await new Promise(f => setTimeout(f, 3000)); r = await api('blocks/' + id); if (!['pending', 'replanning'].includes(r.status)) break; }
        await loadPlan(); if (r.status !== 'done') { out.textContent = r.agent_summary || 'No he podido reajustar el plan. Prueba a pedírselo al coach.'; b.disabled = false; return; }
        const c = diff(old, snapshot()); d.innerHTML = `<h2 style="margin-top:0">Plan reajustado</h2>${sick ? '' : '<div class="grump" role="img" aria-label="El búho, enfadado, apunta el cambio"></div>'}<p>${esc(r.agent_summary)}</p>${c.length ? `<ul class="mv">${c.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}<div class="acts"><button class="btn wide" id="ok2">Ver el mapa</button></div>`; const g = $('.grump', d); if (g) grump(g, true); $('#ok2', d).onclick = () => { closeSheet(); go({ open: null }); };
      } catch (err) { out.textContent = err.message; b.disabled = false; } }; });
}
