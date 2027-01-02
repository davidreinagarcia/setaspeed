import { api, cached } from './api.js';
import { $, esc, fix, add, monday, dow, DOW, short, iso, D } from './util.js';
import { mapView, worldsView, albumView, placeName, worldNo, afterMap } from './map.js';
import { dayView, bindDay } from './day.js';
import { statsView, bindStats } from './stats.js';
import { coachView, bindCoach } from './coach.js';
import { START } from './cast.js';
import { loadOwl } from './summon.js';
import { loadAsk, bell } from './ask.js';
import { comicView, comicsView, comicTitle, bindComic, loadComic } from './comic.js';
import { victory } from './victory.js';
import { calm } from './anim.js';
import { funView, bindFun, loadFun, strip, bindStrip } from './fun.js';
import { ready, turn } from './turn.js';

const RANGE = () => { const m = monday(iso(new Date())); return `plan?from=${add(m, -35)}&to=${add(m, 90)}`; };
export const S = { tab: 'map', open: null, screen: null, week: null, plan: null, places: {}, metrics: null, stats: null, garmin: null, pmc: null, pspan: 42, shoes: null, summary: null, home: null, fspan: null, wide: false, sec: 'now', dsec: 'sum', draft: '' };

export const today = () => S.plan?.today || iso(new Date());
export const sessions = () => S.plan?.sessions || [];
export const byId = id => sessions().find(s => String(s.id) === String(id));
/** Una sesion por dia para el mapa: la del plan; lo corrido fuera de plan va en .extra */
export const dayOf = d => { const l = sessions().filter(s => s.date === d), p = l.find(s => s.kind !== 'logged' && s.kind !== 'rest') || l.find(s => s.kind !== 'logged') || l[0]; return p && { ...p, extra: l.find(s => s.kind === 'logged' && s !== p && s.id !== p.id) }; };
const depth = () => S.open ? 3 : S.screen ? 2 : 1;
/** Entrar desliza desde la derecha, volver desde la izquierda, cambiar de pestana solo aparece */
const slide = dx => { if (!calm()) $('#view').animate([{ opacity: .35, transform: `translateX(${dx}px)` }, { opacity: 1, transform: 'none' }], { duration: 170, easing: 'cubic-bezier(.2,.8,.3,1)' }); };
export const go = patch => { const d = depth(), w = S.week, tab = S.tab; history.replaceState({ ...history.state, y: scrollY }, ''); Object.assign(S, patch); if (patch.open) S.dsec = patch.dsec || 'sum'; history.pushState({ ...pick(), deep: true }, ''); render();
  slide(tab !== S.tab ? 0 : d !== depth() ? (depth() > d ? 26 : -26) : w !== S.week ? (S.week > w ? 26 : -26) : 0); };
/** Cambiar de mundo: el mapa de ahora sale por un lado mientras entra el otro, sin saltar arriba */
export const world = async (dir, from = 0) => { const w = add(S.week, 7 * dir); if (turn.busy) return; await ready(w); turn(dir, from, () => { history.replaceState({ ...history.state, y: scrollY }, ''); S.week = w; history.pushState({ ...pick(), deep: true }, ''); render('week'); }); };
const pick = () => ({ tab: S.tab, open: S.open, screen: S.screen, week: S.week, sec: S.sec, dsec: S.dsec });
addEventListener('popstate', e => { if ($('#sheet').open) $('#sheet').close(); if (e.state) { Object.assign(S, e.state); render(); if (/^comics?$/.test(S.screen || '')) loadComic(); if (S.tab === 'fun') loadFun(); if (S.tab !== 'coach') scrollTo(0, e.state.y || 0); } });
history.scrollRestoration = 'manual';

export function sheet(html, bind) { const d = $('#sheet'); d.innerHTML = `<button class="close" id="x">Cerrar</button>${html}`; if (!d.open) d.showModal(); $('#x').onclick = () => d.close(); d.onclick = e => { if (e.target === d) d.close(); }; bind?.(d); }
export const closeSheet = () => $('#sheet').close();
export function notice(msg, action) {
  const n = $('#notice'); n.hidden = !msg; if (!msg) return;
  n.innerHTML = `<span>${esc(msg)}</span><button>${action ? esc(action.label) : 'Vale'}</button>`; $('button', n).onclick = () => { n.hidden = true; action?.run(); };
}
export function fail(e) {
  if (e.kind === 'auth') notice(e.message, { label: 'Entrar', run: () => location.assign('/?entrar=1') });
  else notice(e.message, { label: 'Reintentar', run: refresh });
}

export function render(keep) {
  const v = $('#view'), top = scrollY, m = S.week, end = add(m, 6), s = S.open && byId(S.open);
  const title = S.screen === 'comic' ? ['Cómic de la semana', comicTitle(m)] : S.screen === 'comics' ? ['Cómics', 'Tus semanas en viñetas'] : S.screen === 'album' ? ['Álbum', 'Todos los personajes'] : S.screen === 'worlds' ? ['Mundos', 'Todas tus semanas'] : s ? [`${DOW[dow(s.date)]} ${short(s.date)}`, 'Mundo ' + worldNo(s.date)] :
    { map: [`Mundo ${worldNo(m)}: ${placeName(m)}`, `${short(m)} al ${short(end)}. Todos los mundos ▾`], stats: ['Datos', 'Lo que dice tu Garmin'], fun: ['Stats', 'Tus números contra el mundo'], coach: ['Coach Búho', 'Conoce tu plan y tus datos'] }[S.tab];
  const isMap = S.tab === 'map' && !s && !S.screen;
  const hud = `<button class="ar" id="hl" aria-label="${isMap ? 'Semana anterior' : 'Volver'}" ${isMap || s || S.screen ? '' : 'style="visibility:hidden"'}>&lt;</button><button class="ti" id="ht" ${isMap ? '' : 'disabled'}><b>${esc(title[0])}</b><small>${esc(title[1])}</small></button><button class="ar" id="hr" aria-label="Semana siguiente" ${isMap ? '' : 'style="visibility:hidden"'}>&gt;</button>`;
  if (hud !== was.hud) $('#bar').innerHTML = was.hud = hud;
  const st = S.tab === 'fun' && !s && !S.screen ? strip() : ''; document.body.classList.toggle('strip', !!st); if (st !== was.strip) { $('#strip').innerHTML = was.strip = st; if (st) bindStrip($('#strip')); }
  document.body.classList.toggle('still', S.tab === 'coach' && !s && !S.screen); bell();
  $('#hl').onclick = () => isMap ? world(-1) : back(); $('#hr').onclick = () => world(1); $('#ht').onclick = () => go({ screen: 'worlds' });
  if (isMap) { $('#hl').disabled = !sessions().some(x => x.date < m); $('#hr').disabled = !sessions().some(x => x.date > end); }
  document.querySelectorAll('#tabs button').forEach(b => b.dataset.t === S.tab ? b.setAttribute('aria-current', 'page') : b.removeAttribute('aria-current'));
  if (!S.plan) { v.innerHTML = '<p class="loading">Boletus se está atando las zapatillas…</p>'; return; }
  if (keep === true && S.tab === 'coach' && !s && !S.screen && $('#msgs')) return;
  // Al refrescar datos solo se repinta si algo ha cambiado: repintar igual da tirones y corta las animaciones
  const put = html => { if (keep && html === was.html && was.at === where()) return false; was.html = html; was.at = where(); v.onclick = null; v.innerHTML = html; return true; };
  if (S.screen === 'comic' || S.screen === 'comics') { if (put(S.screen === 'comic' ? comicView() : comicsView())) bindComic(v); }
  else if (S.screen === 'album') put(albumView());
  else if (S.screen === 'worlds') { if (!put(worldsView())) return; v.onclick = e => { if (e.target.id === 'album') { go({ screen: 'album' }); openAlbum(); return; } if (e.target.id === 'comics') { go({ screen: 'comics' }); loadComic(); return; } const b = e.target.closest('[data-w]'); if (b) go({ screen: null, open: null, tab: 'map', week: b.dataset.w }); }; $('.cur', v)?.scrollIntoView({ block: 'center' }); return; }
  else if (s) { if (put(dayView(s))) bindDay(v, s); }
  else if (S.tab === 'stats') { if (put(statsView())) bindStats(v); }
  else if (S.tab === 'fun') { if (put(funView())) bindFun(v); }
  else if (S.tab === 'coach') { was.html = null; scrollTo(0, 0); v.onclick = null; v.innerHTML = coachView(); bindCoach(v); return; }
  else if (put(mapView())) afterMap(v);
  if (!keep) scrollTo(0, 0); else if (scrollY !== top) scrollTo(0, top);
}
const was = {}, where = () => [S.tab, S.screen, S.open, S.week].join();
const openAlbum = () => { const p = `plan?from=${START}&to=${today()}`; S.album = cached(p); render(); api(p).then(r => { S.album = r; if (S.screen === 'album') render(true); }).catch(fail); };
const back = () => { if (history.state?.deep) history.back(); else { go({ open: null, screen: S.screen === 'comic' && S.from === 'comics' ? 'comics' : S.screen === 'comics' ? 'worlds' : null }); if (S.screen === 'comics') loadComic(); } };

export async function loadPlan() { [S.plan, S.places] = await Promise.all([api(RANGE()), api('reino/places')]); }
let busy = false;
export async function refresh() {
  if (busy) return; busy = true;
  try {
    await Promise.all([loadPlan(), loadOwl(), loadAsk()]); $('#notice').hidden = true; openLink(); render(true); victory(S, render);
    const rest = [['metrics', 'metrics'], ['stats', 'reino/stats'], ['shoes', 'reino/shoes'], ['summary', 'summary'], ['garmin', 'reino/garmin'], ['pmc', 'reino/pmc']];
    const res = await Promise.allSettled(rest.map(async ([k, p]) => { S[k] = await api(p, { timeout: 60000 }); }));
    const bad = res.find(r => r.status === 'rejected'); if (bad) fail(bad.reason);
    if (S.tab !== 'coach' && !$('#sheet').open) render(true);
  } catch (e) { fail(e); } finally { busy = false; }
}

/** Cambios del plan contados como movimientos de niveles */
export const snapshot = () => new Map(sessions().filter(s => s.kind !== 'logged').map(s => [String(s.id), { date: s.date, title: fix(s.title), km: s.km_target, status: s.status }]));
export function diff(a, b) {
  const d = x => `${DOW[dow(x)]} ${short(x)}`, o = [];
  for (const [id, n] of b) { const p = a.get(id); if (!p) o.push(`Nuevo el ${d(n.date)}: ${n.title}`); else if (p.date !== n.date) o.push(`${n.title}: del ${d(p.date)} al ${d(n.date)}`); else if (p.status !== n.status && n.status === 'skipped') o.push(`Quitado el ${d(n.date)}: ${n.title}`); else if (p.title !== n.title || p.km !== n.km) o.push(`${d(n.date)}: ahora ${n.title}`); }
  for (const [id, p] of a) if (!b.has(id)) o.push(`Quitado el ${d(p.date)}: ${p.title}`);
  return o;
}

$('#tabs').onclick = e => { const b = e.target.closest('button'); if (b) go({ tab: b.dataset.t, open: null, screen: null, ...(b.dataset.t === 'map' && { week: monday(today()) }) }); if (b?.dataset.t === 'fun') loadFun(); };
for (const [k, p] of [['plan', RANGE()], ['places', 'reino/places'], ['metrics', 'metrics'], ['stats', 'reino/stats'], ['garmin', 'reino/garmin'], ['pmc', 'reino/pmc'], ['shoes', 'reino/shoes'], ['summary', 'summary'], ['fun', 'reino/fun'], ['owl', 'reino/draft']]) S[k] = cached(p) || S[k];
// Enlace del widget: ?dia=2027-01-05 abre ese dia en cuanto hay plan
let link = new URLSearchParams(location.search).get('dia'); if (!/^\d{4}-\d\d-\d\d$/.test(link || '') || isNaN(D(link))) link = null;
const openLink = () => { const s = link && dayOf(link); if (s) { S.week = monday(link); S.open = String(s.id); link = null; history.replaceState(pick(), '', '/'); } };
if (location.search.includes('entrar')) history.replaceState(null, '', '/');
S.week = monday(link || iso(new Date())); openLink(); history.replaceState(pick(), ''); render(); refresh();
// iOS 26/27 con el icono antiguo (barra transparente): la pagina acaba antes del borde de abajo, asi que ahi sobra el margen inferior
const fitBottom = () => { const r = document.documentElement; r.style.removeProperty('--bot'); if (navigator.standalone && innerHeight > innerWidth && screen.height - innerHeight > 40 && parseFloat(getComputedStyle($('#bar')).paddingTop) > 20) r.style.setProperty('--bot', '0px'); };
fitBottom(); addEventListener('resize', fitBottom);
// El teclado de iOS no encoge la pagina: la app se ajusta a lo que queda visible y esconde las pestanas mientras se escribe
const vv = window.visualViewport;
const keyboard = () => { const el = document.activeElement, on = !!el?.matches?.('textarea') && innerHeight - vv.height > 120, b = document.body, was = b.classList.contains('kb'), m = $('#msgs'), end = m && m.scrollHeight - m.scrollTop - m.clientHeight < 80;
  if (!on && !was) return; b.classList.toggle('kb', on); b.style.height = on ? vv.height + 'px' : ''; if (on) scrollTo(0, 0); b.style.position = on ? 'relative' : ''; b.style.setProperty('--vt', on ? vv.offsetTop + 'px' : '0px'); b.style.top = on ? vv.offsetTop + 'px' : ''; if (end) m.scrollTop = m.scrollHeight; };
if (vv) { vv.addEventListener('resize', keyboard); vv.addEventListener('scroll', keyboard); addEventListener('focusout', () => setTimeout(keyboard, 60)); }
let last = Date.now();
document.addEventListener('visibilitychange', () => { if (!document.hidden && Date.now() - last > 60000) { last = Date.now(); if (S.plan && today() !== iso(new Date())) S.week = monday(iso(new Date())); refresh(); } });
setInterval(() => { if (!document.hidden && S.tab === 'map' && !S.open) refresh(); }, 180000); // recoge el entreno recien sincronizado
// El service worker abre al instante con lo guardado y avisa si habia version nueva: se carga en cuanto no moleste
let fresh = false, used = false; const t0 = Date.now(); addEventListener('pointerdown', () => { used = true; }, { once: true });
const swap = () => { if (fresh && !S.draft && !$('#sheet').open) location.reload(); };
navigator.serviceWorker?.addEventListener('message', e => { if (e.data !== 'nuevo') return; fresh = true; if (!used && Date.now() - t0 < 5000) swap(); });
document.addEventListener('visibilitychange', () => { if (!document.hidden) swap(); });
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(e => console.warn('Sin modo offline:', e.message));
