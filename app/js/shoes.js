import { S, go, sheet, closeSheet, render, fail } from './main.js';
import { api } from './api.js';
import { $, esc, num, gearOf, slot, img } from './util.js';
const ROLE = { easy: 'Para rodajes', hard: 'Para calidad' };
const kms = s => s.retired_at ? 'Descansan en paz' : s.km_known ? `${num(s.km, 1)} km` : s.km ? `${num(s.km, 1)} km apuntados` : 'Km de antes sin contar';
const active = () => (S.shoes?.shoes || []).filter(s => !s.retired_at);

/** Dos toques desde el entreno: abrir y elegir. */
export const shoeRow = aid => { const s = S.shoes?.shoes.find(x => x.id === S.shoes.used[aid]); return S.shoes ? `<button class="gear" id="shoe">${slot(gearOf(s))}<span><small>Equipo</small><b>${s ? esc(s.name) : '¿Con qué zapatillas?'}</b></span><em>${s ? 'Cambiar' : 'Elegir'}</em></button>` : ''; };
const item = (s, attr, extra = '') => `<button class="item" ${attr}>${slot(gearOf(s))}<b>${esc(s.name)}</b><small>${extra}${kms(s)}</small></button>`;
export function pickShoe(aid) {
  const cur = S.shoes.used[aid];
  sheet(`<h2 style="margin-top:0">Elige equipo</h2><div class="inv">${active().map(s => item(s, `data-s="${s.id}" aria-pressed="${s.id === cur}"`)).join('')}</div><button class="btn alt wide" id="cl">Abrir el armario</button><p id="sm" role="status" style="margin-top:12px"></p>`, d => {
    $('#cl', d).onclick = () => { closeSheet(); go({ tab: 'stats', sec: 'gear', open: null, screen: null }); };
    d.querySelectorAll('[data-s]').forEach(b => b.onclick = async () => { const old = S.shoes, id = +b.dataset.s; S.shoes = { ...old, used: { ...old.used, [aid]: id } }; closeSheet(); render(true);
      try { S.shoes = await api(`reino/activity/${aid}/shoe`, { method: 'PUT', body: { shoe_id: id } }); render(true); } catch (e) { S.shoes = old; render(true); fail(e); } }); });
}
export function closetView() {
  if (!S.shoes) return '<p class="loading">Abriendo el armario…</p>';
  const old = S.shoes.shoes.filter(s => s.retired_at), pend = S.shoes.shoes.reduce((a, s) => a + (s.pending || 0), 0);
  return `<div class="lock"><img src="${img('closet')}" alt=""><p>Cada carrera se apunta sola al par que toca. Si usaste otro, cámbialo en el entreno.</p></div><div class="inv">${active().map(s => item(s, `data-e="${s.id}"`, `${ROLE[s.role] || 'Sin uso fijo'}<br>`)).join('')}<button class="item add" id="new">${slot('chest')}<b>Añadir</b><small>Estrenar o rescatar un par</small></button></div>${pend ? `<p class="soft" style="margin-top:16px">${pend} cambios pendientes de subir a Garmin.</p>` : ''}${old.length ? `<h2>Jubiladas</h2><div class="inv">${old.map(s => item(s, `data-e="${s.id}"`)).join('')}</div>` : ''}`;
}
const roles = r => `<label for="ro">Se usan para</label><select id="ro">${[['easy', 'Rodajes, cortos o largos'], ['hard', 'Calidad: umbral, VO2max, tests'], ['', 'Nada fijo']].map(([v, t]) => `<option value="${v}" ${v === (r || '') ? 'selected' : ''}>${t}</option>`).join('')}</select>`;
export function bindCloset(v) {
  const save = async (d, path, method, body, b) => { b.disabled = true; try { S.shoes = await api(path, { method, body, timeout: 60000 }); closeSheet(); render(true); } catch (e) { $('#sm', d).textContent = e.message; b.disabled = false; api('reino/shoes').then(r => { S.shoes = r; }).catch(() => {}); } };
  v.onclick = e => { const g = e.target.closest('[data-sec]'); if (g) return go({ sec: g.dataset.sec }); const b = e.target.closest('[data-e]'); if (b) { const s = S.shoes.shoes.find(x => x.id === +b.dataset.e);
    sheet(s.retired_at ? `<h2 style="margin-top:0">${esc(s.name)}</h2><p>Descansan en paz. Si vuelves a usarlas, recuperan su sitio en el armario.</p><button class="btn wide" id="re">Volver a usarlas</button><p id="sm" role="status"></p>` : `<h2 style="margin-top:0">Editar zapatillas</h2><label for="nm">Nombre</label><input type="text" id="nm" maxlength="40" value="${esc(s.name)}">${roles(s.role)}<div class="acts"><button class="btn wide" id="ok">Guardar</button><button class="btn alt wide" id="re">Jubilar</button></div><p id="sm" role="status" style="margin-top:12px"></p>`, d => {
      if ($('#ok', d)) $('#ok', d).onclick = ev => save(d, 'reino/shoes/' + s.id, 'PATCH', { name: $('#nm', d).value, role: $('#ro', d).value || null }, ev.target);
      $('#re', d).onclick = ev => save(d, 'reino/shoes/' + s.id, 'PATCH', { retired: !s.retired_at }, ev.target); }); }
  else if (e.target.closest('#new')) sheet(`<h2 style="margin-top:0">Zapatillas nuevas</h2><label for="nm">Marca y modelo</label><input type="text" id="nm" maxlength="40" placeholder="ASICS Superblast">${roles('easy')}<label class="chk"><input type="checkbox" id="us"> Ya tenían kilómetros</label><div class="acts"><button class="btn wide" id="ok">Al armario</button></div><p id="sm" role="status" style="margin-top:12px"></p>`, d => { $('#ok', d).onclick = ev => save(d, 'reino/shoes', 'POST', { name: $('#nm', d).value, role: $('#ro', d).value || null, used: $('#us', d).checked }, ev.target); }); };
}
