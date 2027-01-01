import { S, go, dayOf, sessions, today } from './main.js';
import { calm } from './anim.js';
import { api } from './api.js';
import { $, esc, fix, img, add, dow, DOW, short, monday, D, isRun, isGym, num } from './util.js';
import { fail } from './main.js';
import { partyPose, icon, bossOf, bossInfo, weekIdx, mapOf, mapName, castleInfo, ALBUM, metOn } from './cast.js';
import { gigNow, danced, hung } from './party.js';
import { tip } from './tips.js';
import { summonCard, openOwl } from './summon.js';
import { comicCard, openComic } from './comic.js';
import { syncButton } from './sync.js';
import { at, progress, trail, walk } from './walk.js';
import { drag } from './turn.js';
const NODES = await (await fetch('js/nodes.json')).json();
export const worldNo = d => { const n = weekIdx(d) + 1; return n > 0 ? n : 'previo'; };
export const place = d => S.places[monday(d)] || 'atlanta';
export const placeName = d => mapName(d, place(d));
export const art = d => mapOf(d, place(d));
export const missed = s => s && s.date < today() && !s.done && s.kind !== 'rest' && s.kind !== 'logged';
const starRow = s => s.stars?.length ? `<div class="st">${s.stars.map(x => `<img class="${x.ok ? '' : 'off'}" src="${img('star')}" alt="">`).join('')}</div>` : s.done ? `<div class="st"><img src="${img('star')}" alt=""></div>` : '';

/** Los dias de test y de carrera hay un castillo en el mapa; al superarlo se abre y se ilumina */
export const castle = s => ['test', 'race'].includes(s.kind) && castleInfo(s)[0] + (s.done ? '_won' : '');
function mood() {
  if (gigNow()) return 'party'; const s = dayOf(today()); if (!s) return 'run'; if (hung(s) && !s.done) return 'hang';
  if (s.done && s.kind !== 'rest') return s.stars?.every(x => x.ok) || !s.stars ? 'win' : 'dead';
  return s.kind === 'rest' ? 'sleep' : s.tier === 'boss' ? 'scared' : 'run';
}
/** Superado: hecho, o un descanso que ya paso */
const beaten = s => !!s && (s.kind === 'rest' ? s.date < today() : !!s.done);
const CHECK = '<svg class="ck" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 13l5 5 9-11"/></svg>';
const step = t => { const s = dayOf(today()); return progress(t, beaten(s), s?.kind === 'rest'); };
export function mapView() {
  const days = [...Array(7)].map((_, i) => add(S.week, i)), a = art(S.week), N = NODES[a], t = days.indexOf(today()), w = S.stats?.weather;
  const nodes = days.map((d, i) => { const s = dayOf(d), keep = s && castle(s), ic = keep || s && (danced(s) ? partyPose(d) : hung(s) && s.kind === 'rest' ? 'f_mate2' : icon(s)), miss = missed(s);
    const cls = !s ? 'empty' : [s.tier, s.kind === 'rest' && 'rest', s.party && 'gig', keep && 'keep', keep && s.kind === 'race' && 'final', keep && s.done && 'won', miss && 'miss', beaten(s) && 'ok', d === today() && 'today'].filter(Boolean).join(' ');
    const km = s && (s.activity?.km || (isRun(s.kind) && s.km_target)), tag = `${DOW[i]} ${D(d).getDate()}` + (km ? ` · ${num(km)} km` : s && isGym(s.kind) && s.min_target ? ` · ${s.min_target} min` : '');
    return `<button class="node ${cls}" data-i="${i}" style="left:${keep ? Math.min(Math.max(N[i][0], 17), 83) : N[i][0]}%;top:${N[i][1]}%" ${s ? `data-id="${esc(s.id)}"` : 'disabled'} aria-label="${DOW[i]} ${D(d).getDate()}: ${s ? esc(fix(s.title)) + (s.level ? ', nivel ' + s.level : '') + (s.party ? ', noche de fiesta' : '') + (s.done ? ', hecho' : miss ? ', sin hacer' : '') : 'sin entreno'}"><span class="dot">${ic ? `<img src="${img(ic)}" alt="">` : s?.level ?? (s ? '✓' : '')}${s ? starRow(s) : ''}${ic && s.level ? `<u>${s.level}</u>` : ''}${beaten(s) ? CHECK : ''}</span><span class="lb">${tag}</span></button>`; }).join('');
  let me = '';
  if (t >= 0) { const [x, y] = at(a, N, step(t)); me = `<div class="bole run" id="bole" data-t="${t}" data-m="${mood()}" style="left:${x.toFixed(1)}%;top:${(y + 1.5).toFixed(1)}%"><i></i></div>`; }
  const s = dayOf(t >= 0 ? today() : S.week), boss = sessions().find(x => x.tier === 'boss' && x.date >= today() && !x.done);
  const sky = t >= 0 && w && w.kind !== 'sun' ? `<div class="sky ${w.kind}"></div>` : '';
  const gig = t >= 0 && gigNow();
  return `<div class="map${gig ? ' gig' : ''}"><img class="bg" src="${img(a)}" alt="">${gig ? '<i class="lights"></i>' : sky}${trail(a, N, t >= 0 ? step(t) : days[6] < today() ? 6 : -1)}${nodes}${me}</div>
  ${s ? card(s, t >= 0) : ''}
  ${comicCard(S.week)}${summonCard()}
  <div class="pad">${t >= 0 ? body(w) : weekSum(days)}
  ${t >= 0 && boss && boss.id !== s?.id ? `<h2>Próximo jefe</h2><button class="now" style="border:3px solid var(--ink)" data-id="${boss.id}"><img src="${img(bossOf(boss))}" alt=""><span><b>${esc(bossInfo(boss)[1])}</b>${DOW[dow(boss.date)]} ${short(boss.date)}, nivel ${boss.level}. ${esc(fix(boss.title))}</span></button>` : ''}
  ${t >= 0 && S.summary?.text ? `${dayOf(today())?.done && S.summary.date === today() ? '<details><summary>Parte de esta mañana, antes de entrenar</summary>' : '<details open><summary>Parte del coach</summary>'}<div class="say"><img src="${img('owl')}" alt=""><div>${esc(S.summary.text)}${S.summary.date !== today() ? `<br><span class="soft">Del ${short(S.summary.date)}</span>` : ''}</div></div></details>` : ''}
  <div class="acts"><button class="btn wide" id="send">Mandar 14 días al reloj</button>${syncButton()}</div><p class="soft" id="sendmsg" role="status" style="margin-top:14px"></p></div>`;
}
function card(s, now) {
  const gig = now && gigNow(); if (gig) return `<button class="now gig" data-id="${esc(gig.id)}"><img src="${img(partyPose(gig.date))}" alt=""><span><b>Modo fiesta</b>${gig.done ? 'Entreno hecho, barra libre. De agua.' : gig.kind === 'rest' ? 'Descanso, dice el plan. Ya.' : 'El entreno, para otro día. El búho lo sabe.'}</span></button>`;
  const pic = hung(s) && s.kind === 'rest' ? 'f_mate2' : icon(s), n = s.stars?.filter(x => x.ok).length;
  const st = s.kind === 'rest' ? 'Hoy toca descansar' : s.done ? `Nivel completado${s.stars ? `: ${n} de ${s.stars.length} medallas` : ''}` : `Hoy, nivel ${s.level}${s.tier === 'boss' ? ', jefe' : s.tier ? ', fortaleza' : ''}`;
  return `<button class="now" data-id="${esc(s.id)}"><img src="${img(pic)}" alt=""><span><b>${now && hung(s) && s.kind === 'rest' ? 'Hoy toca resucitar' : now ? st : `Empieza el ${DOW[dow(s.date)]} ${short(s.date)}`}</b>${esc(fix(s.title))}${s.done || s.kind === 'rest' || !s.min_target ? '' : `, ${s.min_target} min`}${now && s.party ? '. Luego, modo fiesta' : ''}</span></button>`;
}
function body(w) {
  if (!w) return '<h2>Clima del cuerpo</h2><p class="soft">Todavía no ha llegado tu noche.</p>' + syncButton(true);
  const T = { sun: ['Despejado', 'Has recuperado bien. Vía libre para lo que toque.'], cloud: ['Nublado', 'Una señal por debajo de lo tuyo. Empieza suave y decide en el calentamiento.'], storm: ['Tormenta', 'Varias señales flojas a la vez. Si toca nivel duro, háblalo con el coach.'] }[w.kind];
  if (w.party) T.splice(0, 2, 'Resacoso', 'Anoche hubo fiesta, así que estos números no hablan de tu entreno. No cuentan para nada.');
  return `${tip('clima', 'Clima del cuerpo: ' + T[0].toLowerCase(), 'h2')}<p>${T[1]}</p><div class="wx"><div><b>${w.hrv}</b>HRV, sueles ${w.hrv_base}</div><div><b>${w.sleep ?? '·'}</b>sueño</div><div><b>${w.rhr ?? '·'}</b>reposo, sueles ${w.rhr_base ?? '·'}</div></div><p class="soft">Medido el ${short(w.date)}</p>`;
}
const weekSum = days => { const l = days.map(dayOf).filter(Boolean), km = l.reduce((a, s) => a + (s.activity?.km ?? (s.done ? 0 : s.km_target) ?? 0), 0);
  return `<div class="kv"><div><b>${num(km)}</b>km ${days[6] < today() ? 'hechos o previstos' : 'previstos'}</div><div><b>${l.filter(s => isGym(s.kind)).length}</b>días de fuerza</div><div><b>${l.filter(s => s.tier === 'boss').length}</b>jefes</div></div>`; };
export function worldsView() {
  const first = sessions()[0]?.date, lastD = sessions().at(-1)?.date; if (!first) return '<p class="loading">No hay plan cargado.</p>';
  let h = '<div class="pad"><button class="btn wide" id="album" style="margin-bottom:14px">Álbum de personajes</button><button class="btn alt wide" id="comics" style="margin-bottom:16px">Cómics de la semana</button><p class="soft">Cada barra es el nivel de un día, de lunes a domingo. Naranja: fortaleza. Morada: jefe. Las apagadas están por jugar.</p>';
  for (let w = monday(first); w <= lastD; w = add(w, 7)) {
    const l = [...Array(7)].map((_, i) => dayOf(add(w, i))), run = l.filter(s => s && (isRun(s.kind) || s.activity)), done = run.reduce((a, s) => a + (s.activity?.km || s.extra?.activity.km || 0), 0) + l.filter(s => s && !isRun(s.kind) && s.extra).reduce((a, s) => a + s.extra.activity.km, 0), plan = l.reduce((a, s) => a + (s?.km_target || 0), 0);
    const got = l.flatMap(s => s?.stars || []).filter(x => x.ok).length, cur = w === monday(today());
    h += `<button class="wk ${cur ? 'cur' : ''}" data-w="${w}"><img src="${img(art(w))}" alt=""><span><b>${worldNo(w) === 'previo' ? 'Antes del plan' : 'Mundo ' + worldNo(w)}: ${placeName(w)}</b>${short(w)} al ${short(add(w, 6))}. ${w > today() ? `${num(plan)} km previstos` : `${num(done, 1)}${plan ? ` de ${num(plan)}` : ''} km`}${got ? `, ${got} medallas` : ''}${l.filter(s => ['test', 'race'].includes(s?.kind)).map(s => `<em class="goal">${s.kind === 'race' ? 'Jefe final' : 'Test'}: ${DOW[dow(s.date)]} ${short(s.date)}</em>`).join('')}<span class="wbar" aria-hidden="true">${l.map(s => `<i class="${s?.tier || ''} ${s && !s.done && s.date >= today() ? 'todo' : ''}" style="height:${(s?.level || 0) * 10}%"></i>`).join('')}</span></span></button>`;
  }
  return h + '</div>';
}
export function albumView() {
  if (!S.album) return '<p class="loading dots">Abriendo el álbum</p>';
  const met = new Map(); S.album.sessions.filter(s => s.date <= today() && s.kind !== 'logged' && (s.done || s.kind === 'rest')).forEach(s => metOn(s).forEach(n => met.set(n, (met.get(n) || 0) + 1)));
  const all = ALBUM.flatMap(g => g[1]);
  return `<div class="pad"><p><b>${all.filter(c => met.has(c[0])).length} de ${all.length}</b> encontrados. Se destapan al completar el día en el que salen.</p>${ALBUM.map(([t, l]) => `<h2>${t}</h2><div class="inv alb">${l.map(([n, name]) => { const k = met.get(n); return `<div class="item ${k ? '' : 'no'}"><i class="slot"><img src="${img(n)}" alt="" loading="lazy"></i><b>${k ? esc(name) : '???'}</b><small>${k ? k === 1 ? '1 vez' : k + ' veces' : 'Por encontrar'}</small></div>`; }).join('')}</div>`).join('')}</div>`;
}
export function afterMap(v) {
  v.onclick = e => { if (e.target.closest('#summon')) return openOwl(); const k = e.target.closest('[data-comic]'); if (k) return openComic(k.dataset.comic); const b = e.target.closest('[data-id]'); if (b) go({ open: b.dataset.id }); };
  const b = $('#bole', v);
  // Los mapas de al lado se decodifican ya, para que cambiar de semana no de un tiron
  setTimeout(() => [7, -7].forEach(n => { const i = new Image(); i.src = img(art(add(S.week, n))); i.decode().catch(() => {}); }), 700);
  if (b) { const a = art(S.week), m = b.dataset.m; walk(b.parentElement, b, { map: a, nodes: NODES[a], week: S.week, p: step(+b.dataset.t), mood: m }); }
  drag(v);
  $('#send', v).onclick = async e => { const q = e.target, out = $('#sendmsg', v); q.disabled = true; out.textContent = 'Hablando con Garmin…';
    try { const r = await api('garmin/send', { method: 'POST', body: { days: 14 }, timeout: 120000 }); out.textContent = r.errors.length ? `Enviados ${r.sent.length}, con ${r.errors.length} fallos. Prueba otra vez.` : r.sent.length ? `Listo: ${r.sent.length} entrenos nuevos en el reloj.` : 'El reloj ya lo tenía todo.'; }
    catch (err) { out.textContent = err.message; if (err.kind === 'auth') fail(err); } q.disabled = false; };
}
