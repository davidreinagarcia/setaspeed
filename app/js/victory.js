import { $, esc, img, num, add, fix } from './util.js';
import { party } from './cast.js';
import { stage, perform } from './bole.js';
import { go } from './main.js';
import { pactCard, pactReveal } from './pact.js';
/** Una sola vez por actividad, y solo si es de hoy o de ayer. */
export function victory(S) {
  const t = S.plan.today, s = S.plan.sessions.filter(x => x.activity && x.date <= t && x.date >= add(t, -1)).at(-1); if (!s) return;
  let seen; try { seen = localStorage.getItem('reino:victoria'); localStorage.setItem('reino:victoria', s.activity.activity_id); } catch { return; }
  if (seen === String(s.activity.activity_id)) return;
  const n = s.stars?.filter(x => x.ok).length ?? 1, all = !s.stars || n === s.stars.length, v = $('#victory');
  v.style.backgroundImage = `url(${img(party(s.date))})`;
  v.innerHTML = `${[...Array(24)].map((_, i) => `<i class="cf" style="left:${i * 4.2}%;background:${['#ffd84a', '#d9480f', '#4b2a86', '#fff'][i % 4]};animation-duration:${2.4 + i % 5 * .5}s;animation-delay:${-i % 7 * .4}s"></i>`).join('')}${stage(all ? 'win' : 'dead', 'hero')}<div class="bx"><h1>${s.tier === 'boss' ? 'Jefe derrotado' : 'Nivel completado'}</h1><p style="margin-top:6px">${esc(fix(s.title))}</p><div class="kv"><div><b>${num(s.activity.km, 1)}</b>km</div><div><b>${s.activity.pace}</b>por km</div><div><b>${s.activity.tl}</b>carga</div></div>${(s.stars || []).map(x => `<div class="star ${x.ok ? '' : 'off'}"><img src="${img('star')}" alt="${x.ok ? 'Conseguida' : 'No conseguida'}"><span><b>${esc(x.name)}</b>${esc(x.why)}</span></div>`).join('')}${pactCard(s)}<div class="acts"><button class="btn wide" id="vd">${s.tier ? 'Ver el combate' : 'Ver el detalle'}</button><button class="btn alt wide" id="vc">Al mapa</button></div></div>`;
  v.hidden = false; v.tabIndex = -1; v.focus(); perform(v); pactReveal(v, s); $('#vd').onclick = () => { v.hidden = true; S.duel = s.tier ? s.id : null; go({ open: s.id, screen: null, tab: 'map' }); }; $('#vc').onclick = () => { v.hidden = true; };
}
