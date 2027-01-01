// Comic del domingo: cuatro vinetas montadas con los dibujos de la app y los datos reales de la semana. Sin agente: mismos datos, mismo comic.
import { S, go, today, render, fail } from './main.js';
import { api, cached } from './api.js';
import { $, esc, fix, img, add, monday, dow, D, DOWL, short, num, isRun } from './util.js';
import { partyPose, partyBg, START, bossInfo, icon, castleInfo } from './cast.js';
import { castle } from './map.js';
const weeks = {}, day = d => `${DOWL[dow(d)]} ${D(d).getDate()}`;
export const comicReady = w => w >= START && today() >= add(w, 6);
const TOO = /demasiado r[aá]pidas|pulso medio|sin pasar|por debajo/;
const ran = s => s.done && s.activity, goal = s => ['test', 'race'].includes(s.kind);

/** Vineta: fondo, dibujos [nombre, posicion], frase del bocadillo y texto de pie */
export function panels(l, next, m) {
  const done = l.filter(ran), key = [...done].sort((a, b) => goal(b) - goal(a) || (b.level || 0) - (a.level || 0) || (b.activity.km - a.activity.km))[0], km = done.reduce((a, s) => a + (s.activity.km || 0), 0), out = [];
  const z = m?.sleep;
  out.push(z == null ? { bg: 'salida', art: [['despierta', 'l']], say: '¡Allá vamos!', cap: 'Empieza la semana. El reloj no guardó tu sueño.' }
    : z >= 70 ? { bg: 'cuarto_sol', art: [['despierta', 'l']], say: '¡Como nuevo!', cap: `Dormiste bien: ${z} de media en ${m.nights} noches.` }
    : { bg: z < 60 ? 'cuarto_tormenta' : 'cuarto_sol', art: [['ojeras', 'l']], say: 'Cinco minutitos más…', cap: `Noches flojas: ${z} de media en ${m.nights} noches. Aun así, aquí estás.` });
  if (!key) out.push({ bg: 'sofa', art: [['manta', 'l'], ['cat', 'r']], say: 'Hoy manda el sofá', cap: 'Semana sin carreras. Los mapas no se van a ningún sitio.' });
  else if (goal(key)) { const ok = !key.stars || key.stars.every(x => x.ok), end = key.kind === 'race'; out.push({ bg: end ? 'pista' : 'camino_ciudad', art: [[castle(key), 'cas'], [ok ? 'win' : 'dead', 'l'], [bossInfo(key)[0] + '_ko', 'mid']], say: end ? '¡El castillo es mío!' : ok ? '¡Abrid la puerta!' : 'He… llegado…', cap: `El ${day(key.date)} cayó ${castleInfo(key)[1]}: ${num(key.activity.km, 1)} km a ${key.activity.pace}.` }); }
  else if (key.tier) { const [b, name, arena] = bossInfo(key); out.push({ bg: arena, art: [[key.stars?.every(x => x.ok) ? 'win' : 'dead', 'l'], [b + '_ko', 'r', 1]], say: key.stars?.every(x => x.ok) ? '¡Toma ya!' : 'Uf… ¿ya está?', cap: `El ${day(key.date)} cayó ${name.split(',')[0]}: ${fix(key.title)}. ${num(key.activity.km, 1)} km.` }); }
  else out.push({ bg: 'camino_mar', art: [['run1', 'l'], [icon(key), 'r']], say: 'A este ritmo, sí', cap: `Lo más gordo, el ${day(key.date)}: ${num(key.activity.km, 1)} km.` });
  const bad = s => s.stars?.find(x => !x.ok && TOO.test(x.why)), hot = [key, ...done].find(s => s && bad(s)), good = done.find(s => s.stars?.length > 1 && s.stars.every(x => x.ok));
  const gig = l.find(s => s.party);
  if (gig) out.push({ bg: partyBg(gig.date).slice(2), art: [[partyPose(gig.date), 'l'], ['buho_facepalm', 'r']], say: '¡Otra, otra!', cap: `El ${day(gig.date)} hubo fiesta. El búho no quiere hablar del tema.` });
  else if (hot && (hot === key || !good)) out.push({ bg: 'pista', art: [['quemado', 'l'], ['buho_facepalm', 'r']], say: 'Se me fue la pierna', cap: `El ${day(hot.date)} te embalaste: ${bad(hot).why}.` });
  else if (good) out.push({ bg: 'pista', art: [['frena', 'l'], ['buho_aplaude', 'r']], say: '¡Me he contenido!', cap: `El ${day(good.date)} lo clavaste: todas las medallas.` });
  else if (done.length) out.push({ bg: 'salida', art: [['medalla', 'l'], ['buho_ceja', 'r']], say: '¡Mira, mira!', cap: `${num(km, 1)} km en ${done.length} ${done.length === 1 ? 'salida' : 'salidas'}.` });
  else out.push({ bg: 'cuarto_sol', art: [['sleep', 'l'], ['buho_ceja', 'r']], say: 'Zzz', cap: 'El búho apunta: piernas frescas.' });
  const fly = next.find(s => /^vuelo/i.test(s.title)), boss = next.filter(s => s.tier === 'boss' || goal(s)).sort((a, b) => goal(b) - goal(a) || b.level - a.level)[0], trip = fly ? ` El ${day(fly.date)}, ${fix(fly.title).toLowerCase().replace('atlanta', 'Atlanta').replace('alicante', 'Alicante')}.` : '';
  if (boss && goal(boss)) out.push({ bg: fly ? 'aeropuerto' : 'camino_ciudad', art: [[castle(boss), 'cas'], [fly ? 'maleta' : 'susto', 'l'], ['buho_catalejo', 'mid']], say: boss.kind === 'race' ? 'Ahí está. La final.' : '¿Eso es un castillo?', cap: `El ${day(boss.date)} toca asaltar ${castleInfo(boss)[1]}: ${fix(boss.title)}.${trip}` });
  else if (boss) out.push({ bg: fly ? 'aeropuerto' : 'camino_ciudad', art: [[fly ? 'maleta' : 'susto', 'l'], ['buho_catalejo', 'r']], say: 'Veo… algo grande', cap: `El ${day(boss.date)} te espera ${bossInfo(boss)[1].split(',')[0]}, nivel ${boss.level}.${trip}` });
  else out.push({ bg: fly ? 'aeropuerto' : 'camino_ciudad', art: [[fly ? 'maleta' : 'mapa', 'l'], ['buho_catalejo', 'r']], say: 'Camino despejado', cap: next.length ? `La próxima, ${num(next.reduce((a, s) => a + (isRun(s.kind) && s.km_target || 0), 0))} km y ningún jefe.${trip}` : 'La próxima semana está en blanco. Toca invocar al búho.' });
  return out;
}
const vin = p => `<figure class="vin"><div style="background-image:url(img/${/arena/.test(p.bg) ? '' : 'c_'}${p.bg}.webp)">${p.art.map(([n, side, big]) => `<img class="${side} ${big ? 'big' : ''}" src="${img(n)}" alt="">`).join('')}<q>${esc(p.say)}</q></div><figcaption>${esc(p.cap)}</figcaption></figure>`;
const rows = () => (S.comicPlan?.sessions || S.plan?.sessions || []);
const inWeek = w => rows().filter(s => s.date >= w && s.date <= add(w, 6));
export const comicTitle = w => `Del ${short(w)} al ${short(add(w, 6))}`;

export function comicView() {
  const m = weeks[S.week] || cached('reino/comic?week=' + S.week); if (!m || !S.comicPlan) return '<p class="loading dots">Entintando las viñetas</p>';
  return `<div class="pad">${panels(inWeek(S.week), inWeek(add(S.week, 7)).filter(s => s.kind !== 'logged'), m).map(p => vin(p)).join('')}
  <form id="cn"><label for="cnote">Tu frase para la semana</label><input class="cnote" id="cnote" maxlength="140" autocomplete="off" placeholder="La semana en la que…" value="${esc(m.note || '')}"><button class="btn wide" style="margin-top:12px">Guardar la frase</button><p class="soft" id="cmsg" role="status" style="margin-top:10px"></p></form></div>`;
}
export function comicsView() {
  let h = ''; for (let w = monday(today()); w >= START; w = add(w, -7)) { const ok = comicReady(w), n = rows().length ? inWeek(w).filter(ran) : [];
    h += `<button class="wk" ${ok ? `data-comic="${w}"` : 'disabled'}><img src="img/${ok ? 'c_portada' + (Math.round((D(w) - D(START)) / 6048e5) % 3) : 'c_camino_mar'}.webp" alt=""><span><b>${comicTitle(w)}</b>${ok ? `${num(n.reduce((a, s) => a + (s.activity.km || 0), 0), 1)} km en ${n.length} ${n.length === 1 ? 'salida' : 'salidas'}` : 'Se dibuja el domingo'}</span></button>`; }
  return `<div class="pad"><p>Un cómic por semana, con lo que pasó de verdad.</p>${h}</div>`;
}
export const openComic = w => { go({ screen: 'comic', from: S.screen, week: w, open: null }); loadComic(); };
export function loadComic() {
  const w = S.week, p = `plan?from=${START}&to=${add(monday(today()), 13)}`; S.comicPlan ||= cached(p);
  const one = S.screen === 'comic' ? api('reino/comic?week=' + w).then(r => { weeks[w] = r; }) : null;
  Promise.all([api(p).then(r => { S.comicPlan = r; }), one]).then(() => { if (/^comics?$/.test(S.screen) && document.activeElement?.id !== 'cnote') render(true); }).catch(fail);
}
export function bindComic(v) {
  v.onclick = e => { const b = e.target.closest('[data-comic]'); if (b) openComic(b.dataset.comic); };
  const f = $('#cn', v); if (!f) return;
  f.onsubmit = async e => { e.preventDefault(); const w = S.week, note = $('#cnote', f).value, out = $('#cmsg', f); out.textContent = 'Guardando…';
    try { weeks[w] = await api('reino/comic', { method: 'POST', body: { week: w, note } }); out.textContent = 'Guardada.'; } catch (err) { out.textContent = err.message; if (err.kind === 'auth') fail(err); } };
}
export const comicCard = w => comicReady(w) ? `<button class="now comic" data-comic="${w}"><img src="${img('buho_aplaude')}" alt=""><span><b>Cómic de la semana</b>Cuatro viñetas de lo que pasó</span></button>` : '';
