// Los Ecos: tu pulso de esta carrera contra el que llevabas antes al mismo ritmo. Cuanto mas bajo, mas adelante va.
import { cached, api } from './api.js';
import { $, img, num, mmss, D, MON } from './util.js';
import { play, frame, calm } from './anim.js';
const month = d => `${MON[D(d).getMonth()]} de ${D(d).getFullYear()}`, runs = n => n === 1 ? '1 carrera' : `${n} carreras`;
const WHO = { novato: ['Tus primeros meses', 'en tus primeros meses', e => `Desde ${month(e.when)} · ${runs(e.n)}`], diesel: ['Seis meses antes', 'seis meses antes', e => `Hacia ${month(e.when)} · ${runs(e.n)}`], record: ['Tu mejor día', 'en tu mejor día', e => `${D(e.when).getDate()} de ${month(e.when)}`] };
export const echoable = s => !!s.activity && !['threshold', 'vo2max', 'race_pace', 'test', 'race'].includes(s.kind);
export function echoBox(r) {
  if (!r) return '<p class="soft dots">Llamando a los ecos</p>';
  const at = mmss(r.now.pace), ppm = x => Math.round(x.beats * 60 / r.now.pace);
  const bike = r.bike ? `<div class="mate echo-bike"><i class="gh" data-g="ciclista"></i><span><b>Esta semana, en ${r.bike.year}</b>${num(r.bike.km)} km en bici · ${r.bike.n} ${r.bike.n === 1 ? 'salida' : 'salidas'} · ${num(r.bike.h, 1)} h</span></div>` : '';
  if (!r.echoes.length) return `<p class="soft">Aún no tienes otras carreras a un ritmo parecido a ${at} /km. Cuando las tengas, aquí verás si tu pulso baja.</p>${bike}`;
  const all = [...r.echoes.map(e => ({ ...e, name: WHO[e.id][0], sub: WHO[e.id][2](e) })), { id: 'hoy', name: 'Esta carrera', sub: `A ${at} /km`, ...r.now }].map(x => ({ ...x, ppm: ppm(x) }));
  const me = ppm(r.now), v = all.map(x => x.ppm), lo = Math.min(...v), hi = Math.max(...v), pos = x => hi === lo ? 50 : 14 + (hi - x) / (hi - lo) * 66;
  const n = r.echoes.find(e => e.id === 'novato') || r.echoes.find(e => e.id === 'diesel') || r.echoes[0], d = me - ppm(n), k = Math.abs(d), when = WHO[n.id][1];
  const [big, why] = k < 2 ? [`El mismo pulso que ${when}`, 'A este ritmo, tu corazón trabaja igual que entonces.'] : d < 0 ? [`${k} pulsaciones menos que ${when}`, 'El mismo ritmo te ha costado menos. Buena señal.'] : [`${k} pulsaciones más que ${when}`, 'Un día suelto no dice mucho: el calor, las cuestas, el cansancio o dormir poco suben el pulso.'];
  return `<p>Tu pulso a ${at} /km, comparado con el de antes. Va delante quien lo tiene más bajo.</p><div class="hall" style="background-image:url(${img('salon')})">${all.map(x => `<div class="lane ${x.id}"><i class="gh ${x.id === 'hoy' ? 'bole run' : ''}" data-g="${x.id}" data-to="${pos(x.ppm)}" style="left:${pos(x.ppm)}%">${x.id === 'hoy' ? '<i></i>' : ''}</i></div>`).join('')}</div>
  <p class="eh"><b>${big}</b>${why}</p><table class="ech">${all.sort((a, b) => a.ppm - b.ppm).map(x => `<tr class="${x.id}"><td><b>${x.name}</b>${x.sub}</td><td><b>${x.ppm}</b>ppm</td></tr>`).join('')}</table>
  <p class="soft">Comparado con rodajes a ${r.near} s/km o menos de este ritmo. El pulso de antes está ajustado a ${at} /km.</p>${bike}`;
}
export function bindEchoes(v, s) {
  const box = $('#echo', v); if (!box || !echoable(s)) return;
  const wake = () => box.querySelectorAll('.gh').forEach(g => { if (g.dataset.g !== 'hoy') { frame(g, 'd_eco_' + g.dataset.g); play(g, 'd_eco_' + g.dataset.g, 560, Infinity); } if (g.dataset.to && !calm()) g.animate([{ left: '-12%' }, { left: g.dataset.to + '%' }], { duration: 1500, easing: 'cubic-bezier(.3,.6,.3,1)' }); });
  const p = 'reino/echoes/' + s.activity.activity_id, old = cached(p), put = r => { box.innerHTML = echoBox(r);
    const h = $('.hall', box); if (!h) return wake(); const o = new IntersectionObserver(e => { if (e.some(x => x.isIntersecting)) { o.disconnect(); wake(); } }, { threshold: .4 }); o.observe(h); box.querySelectorAll('.gh').forEach(g => g.dataset.g !== 'hoy' && frame(g, 'd_eco_' + g.dataset.g)); };
  if (old) put(old);
  api(p).then(r => { if (box.isConnected && JSON.stringify(r) !== JSON.stringify(old)) put(r); }).catch(e => { if (!old && box.isConnected) box.innerHTML = `<p class="soft">${e.message}</p>`; });
}
