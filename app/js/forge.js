// Fragua Nocturna: el dia de descanso. La medalla la da el servidor (forge.py) solo por descansar; las brasas cuentan la noche y no premian ni castigan.
import { S, today } from './main.js';
import { $, esc, img, long } from './util.js';
import { frame, play } from './anim.js';
import { bossInfo } from './cast.js';
const TXT = {
  open: ['La fragua está encendida', 'No hagas nada: es justo lo que toca. Si llegas a mañana sin entrenar, medalla. Pasear vale.'],
  kept: ['Descanso cumplido', 'Medalla para ti. Descansar también es entrenar.'],
};
export function forgeView(s) {
  const f = s.forge, bad = f.state === 'broken', [t, p] = bad ? ['Manta se ha ofendido', `Aquí tocaba descansar y hubo ${f.broke}. Te ha apagado el fuego y te da la espalda. Mañana se le pasa.`] : s.date > today() ? ['La fragua te espera', 'Ese día no se entrena: se deja el fuego encendido y se descansa. Pasear vale.'] : TXT[f.state];
  let h = `<div class="forge" style="background-image:url(${img('campamento')})">${bad ? `<img class="cold" src="${img('fragua_apagada')}" alt="">` : '<i class="fire"></i>'}<i class="bear"></i>${f.state === 'kept' ? `<img class="medal" src="${img('medalla_descanso')}" alt="Medalla de descanso">` : ''}</div><h2 style="margin-top:14px">${t}</h2><p>${esc(p)}</p>`;
  if (f.embers) h += `<h2>Brasas de la noche</h2><div class="embers">${f.embers.map(e => `<div class="${e.lit ? '' : 'dim'}"><img src="${img('brasa_' + e.id)}" alt=""><b>${e.name}</b><span>${esc(e.why)}</span><small>${e.lit ? 'Encendida' : 'Apagada'}</small></div>`).join('')}</div><p class="soft">Te cuentan cómo llegas. La medalla no depende de ellas: nadie duerme mejor por miedo a perder un premio.</p>`;
  else if (s.date === today()) h += '<p class="soft">Las brasas de esta noche saldrán cuando el reloj sincronice el sueño.</p>';
  const b = S.plan.sessions.filter(x => x.tier && !x.done && x.date > s.date && x.date >= today()).sort((a, z) => a.date < z.date ? -1 : 1)[0];
  if (b && s.date >= today()) h += `<button class="now" id="foe" data-foe="${esc(b.id)}" style="border:3px solid var(--ink);margin:14px 0"><img src="${img(bossInfo(b)[0])}" alt=""><span><b>Descansas para ${esc(bossInfo(b)[1].split(',')[0])}</b>${long(b.date)}</span></button>`;
  return h + (f.of ? `<p><b>${f.medals} de ${f.of}</b> descansos cumplidos en este plan.</p>` : '');
}
export function bindForge(v, s, go) {
  const fire = $('.fire', v), bear = $('.bear', v); if (!bear) return;
  if (fire) play(fire, 'd_fuego', 750, Infinity);
  if (s.forge.state === 'broken') setTimeout(() => play(bear, 'd_ofendido', 1900), 500); frame(bear, 'd_ofendido', 0);
  const b = $('#foe', v); if (b) b.onclick = () => go({ open: Number(b.dataset.foe) || b.dataset.foe });
}
