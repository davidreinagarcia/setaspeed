// Pestana Datos: cada seccion contesta una pregunta y empieza por la respuesta. Lo del año y los records vive en Stats (fun.js).
import { S, go, today } from './main.js';
import { num, mmss, short, DOW, dow, img } from './util.js';
import { closetView, bindCloset } from './shoes.js';
import { tip } from './tips.js';
import { pmcView, pickSpan, zoneNow } from './pmc.js';
import { columns, line, stacked } from './charts.js';
import { restView, focusView, impactView, easyView, effView, decoupleView, climbsView, driftView } from './sense.js';
const SEC = [['now', 'Hoy'], ['form', 'Forma'], ['load', 'Carga'], ['run', 'Correr'], ['gear', 'Equipo']];
const say = (b, t) => `<div class="verdict"><b>${b}</b>${t}</div>`;
/** Como has amanecido: cuantas señales de la noche se salen de lo tuyo */
function morning(d) {
  const w = d.weather, n = d.daily.at(-1); if (!n || n.date < today() || n.hrv == null) return ['Aún no ha llegado tu noche', 'Abre Garmin Connect para que el reloj la suba.'];
  if (w?.party) return ['Mañana de resaca', 'Los números de esta noche no cuentan. Agua, comida y sofá.'];
  const bad = [w?.hrv_base && n.hrv < w.hrv_base * .88 && 'la HRV está baja', w?.rhr_base && n.rhr >= w.rhr_base + 5 && 'el pulso en reposo está alto', n.sleep_s && n.sleep_s < 21600 && 'has dormido poco'].filter(Boolean);
  const list = bad.join(' y ').replace(' y ', bad.length > 2 ? ', ' : ' y ');
  return bad.length > 1 ? ['Hoy, con calma', `Esta mañana ${list}.`] : bad.length ? ['Casi todo en orden', `Solo un aviso: ${list}.`] : ['Has amanecido bien', 'HRV, pulso en reposo y sueño están en lo normal para ti.'];
}
/** Zonas que usa el coach, de donde salen y que falta para afinarlas */
function zonesView(z) {
  if (!z) return '';
  const s = z.src, row = (c, n, r, t) => `<tr><td><i style="background:${c}"></i>${n}</td><td><b>${r}</b></td><td>${t}</td></tr>`, pace = `${mmss(z.pace)} a ${mmss(z.pace + 7)} /km`;
  const from = [s.garmin_hr && `Garmin pone tu umbral en ${Math.round(s.garmin_hr)} ppm`, s.series_hr && `en tus series a ese ritmo vas a unas ${s.series_hr}`].filter(Boolean).join(' y ');
  return `<h2>Tus zonas</h2><table class="zt"><tbody>${row('#2b8a3e', 'Suave', `${z.low} a ${z.easy} ppm`, 'Manda el pulso')}${row('#e8a200', 'Entre medias', `${z.easy + 1} a ${z.mid - 1} ppm`, 'Cansa y aporta poco')}${row('#d9480f', 'Umbral', `${z.mid} a ${z.lt} ppm`, pace)}${row('#a61e4d', 'Muy fuerte', `más de ${z.lt} ppm`, 'Solo en series')}</tbody></table>
  ${say('Fiabilidad ' + z.trust, `${from ? from + '. ' : ''}${z.miss.length ? 'Para afinar más falta ' + z.miss.join(', y ') + '.' : 'Todas las fuentes coinciden.'}`)}<p class="soft">Se recalculan solas cada semana y se mueven poco a poco, 2 ppm y 3 segundos como mucho.</p>`;
}
/** Como ve el coach la temporada: fase, veredicto de la semana y las tres luces */
function coachView(f) {
  if (!f) return '';
  const P = { CONSTRUCCION: ['Construyendo la base', 'Semanas seguidas, suaves de verdad y un umbral. El ritmo de 10K viene después.'], ESPECIFICO: ['Afilando el 10K', 'Ya hay base: ahora toca correr a ritmo de carrera.'], AFINADO: ['Afinando', 'Poco volumen y toques rápidos para llegar fresco.'] }[f.phase];
  const G = { PROGRESA: 'Subes un peldaño', MANTEN: 'Mantienes', BAJA: 'Aflojas' }[f.go];
  const N = { cuerpo: 'Cuerpo', cumplimiento: 'Plan cumplido', respuesta: 'Mejora' }, V = v => v === true ? ['ok', 'Bien'] : v === false ? ['no', 'Flojo'] : ['na', 'Sin datos'];
  return `<h2>El plan del coach</h2>${say(P[0], P[1])}<div class="kv luces">${Object.entries(f.lights).map(([k, [v]]) => `<div class="${V(v)[0]}"><b>${V(v)[1]}</b>${N[k]}</div>`).join('')}</div>
  <p class="soft">${G}: unos ${f.km} km esta semana. Lo que encadenas de verdad son ${f.base}.${f.easy == null ? '' : ` Con el pulso bajo control llevas el ${f.easy} % del tiempo de tus suaves.`}</p>`;
}
export function statsView() {
  const d = S.stats, g = S.garmin, m = S.metrics; if (!d) return '<p class="loading dots">Contando kilómetros</p>';
  const o = d.sensors || {}, w = d.weather, day = d.daily.slice(-30), tol = g?.tolerance?.at(-1), pred = g?.predictions || [], wk = d.weeks, sec = SEC.some(x => x[0] === S.sec) ? S.sec : 'now';
  const L = (t, k, u, c) => `${c.tip ? tip(c.tip, t) : `<h3>${t}</h3>`}${line({ label: t, points: day.map(x => ({ v: x[k], l: short(x.date), tip: `${short(x.date)}, ${x[k]} ${u}` })), ...c })}`;
  const lastN = d.daily.filter(x => x.sleep_s).slice(-14), bars = (t, k, c, u, hint) => columns({ label: t, color: c, data: wk.map(x => x[k]), labels: wk.map((x, i) => i % 3 ? '' : short(x.week)), tips: wk.map((x, i) => `Semana del ${short(x.week)}: ${num(x[k], k === 'km' ? 1 : 0)} ${u}${i === wk.length - 1 ? ', en curso' : ''}`), hint });
  const impact = o.impact ? Math.round(o.impact[0] / o.impact[1] * 100) : null, avg = wk.slice(-5, -1).reduce((a, x) => a + x.km, 0) / 4, z = zoneNow();
  const tile = (to, big, name, note) => big == null ? '' : `<button data-sec="${to}"><small>${name}</small><b>${big}</b><span>${note}</span></button>`;
  const cut = {
    gear: closetView,
    now: () => `${say(...morning(d))}
  <div class="tiles">${tile('form', z && z[0], 'Estado', z && z[1])}${tile('form', m?.pred?.['10k'], '10K previsto', m?.goal_s ? 'meta, ' + mmss(m.goal_s) : '')}${tile('load', impact == null ? null : impact + ' %', 'Impacto semanal', impact > 100 ? 'por encima del tope' : 'dentro del tope')}${tile('load', o.easy == null ? null : o.easy + ' %', 'Km suaves', o.easy >= 75 ? 'bien repartido' : 'pocos: frena los rodajes')}</div>
  <h2>Recuperación</h2>${restView(o)}${L('HRV nocturna', 'hrv', 'ms', { tip: 'hrv', ref: w?.hrv_base && { v: w.hrv_base, name: 'Tu normal: ' + w.hrv_base }, color: '#7048e8', fmt: Math.round })}
  ${tip('sueno', 'Sueño, 14 noches')}${stacked({ label: 'Fases del sueño', keys: [{ k: 'deep', n: 'Profundo', c: '#3b2a86' }, { k: 'rem', n: 'REM', c: '#8a4fd8' }, { k: 'light', n: 'Ligero', c: '#5aa9e6' }], rows: lastN.map((x, i) => ({ ...x, l: i % 2 ? '' : DOW[dow(x.date)][0].toUpperCase(), tip: `${short(x.date)}: ${mmss(x.sleep_s / 60)} h, nota ${x.sleep ?? '·'}` })), hint: 'Toca una noche.' })}
  ${L('Pulso en reposo', 'rhr', 'ppm', { tip: 'rhr', ref: w?.rhr_base && { v: w.rhr_base, name: 'Tu normal: ' + w.rhr_base }, color: '#c2255c', fmt: Math.round })}
  <details class="extra"><summary>Energía, preparación y estrés</summary>${L('Body Battery, máximo del día', 'bb', '', { tip: 'bateria', color: '#1971c2', fmt: Math.round })}${L('Preparación para entrenar', 'ready', 'de 100', { tip: 'ready', color: '#2b8a3e', fmt: Math.round })}${L('Estrés medio', 'stress', '', { color: '#e8741e', fmt: Math.round })}</details>`,
    form: () => `${coachView(d.coach)}${pmcView()}
  ${tip('pred', 'Camino a tu objetivo', 'h2')}${m?.pred ? `<div class="kv"><div><b>${m.pred['10k']}</b>10K previsto</div><div><b>${m.pred['5k']}</b>5K previsto</div><div><b>${m.lt_pace || '·'}</b>ritmo umbral</div></div>` : ''}
  ${pred.length ? line({ label: 'Predicción de 10K', invert: true, fmt: mmss, color: '#d9480f', ref: { v: m.goal_s, name: 'Meta ' + mmss(m.goal_s) }, points: pred.map(p => ({ v: p.k10, l: short(p.date), tip: `${short(p.date)}: ${mmss(p.k10)}` })), hint: 'Estimación de Garmin. El test de 5K dirá dónde estás de verdad.' }) : '<p class="soft dots">Preguntando a Garmin</p>'}
  <h2>Tu motor</h2>${effView(o.eff)}${decoupleView(o.decouple)}${tip('vo2', 'VO2max')}${line({ label: 'VO2max', color: '#1971c2', fmt: v => Math.round(v), points: d.vo2.map(x => ({ v: x.v, l: short(x.date), tip: `${short(x.date)}, ${x.v}` })) })}`,
    load: () => `${say(impact > 100 ? 'No añadas kilómetros por ahora' : wk.at(-1).km > avg * 1.3 && avg > 5 ? 'Vas por encima de lo habitual' : 'Tu carga está controlada', `Esta semana llevas ${num(wk.at(-1).km, 1)} km. Tu media de las cuatro anteriores es ${num(avg, 1)}.`)}
  <h2>Cuánto</h2><h3>Kilómetros por semana</h3>${bars('Kilómetros por semana', 'km', undefined, 'km', 'Últimas 12 semanas. La última aún no ha terminado.')}${impactView(o, tol)}
  <h2>Cómo de fuerte</h2>${easyView(o)}${focusView(o)}${tip('carga', 'Carga por semana')}${bars('Carga por semana', 'load', '#7048e8', 'de carga', 'Incluye todos los deportes.')}`,
    run: () => `${zonesView(d.zones)}${climbsView(o.climbs, g?.hill)}<h2>Tu zancada</h2>${driftView(o.runs)}${tech(d.dynamics)}`,
  };
  return `<div class="pad datos"><div class="seg" role="group" aria-label="Sección">${SEC.map(([k, n]) => `<button data-sec="${k}" aria-pressed="${k === sec}">${n}</button>`).join('')}</div><div class="banner" style="background-image:url(${img('d_' + sec)})"></div>${cut[sec]()}</div>`;
}
const tech = all => { const strap = !!all.at(-1)?.strap, dy = all.filter(x => !!x.strap === strap), v = k => dy.map(x => ({ v: x[k] == null ? null : Math.round(x[k] * 10) / 10, l: short(x.date), tip: `${short(x.date)}, ${num(x[k], 1)}` }));
  return `<p class="soft">${strap ? 'Solo carreras con banda de pecho' : 'Solo carreras con el sensor de la muñeca'}: los dos sensores miden distinto y mezclarlos engaña.</p>` + [['Cadencia, pasos por minuto', 'cadence', '#d9480f', 'cadencia'], ['Contacto con el suelo, ms', 'gct', '#1971c2', 'contacto'], ['Potencia media, W', 'power', '#7048e8']].map(([t, k, c, i]) => `${i ? tip(i, t) : `<h3>${t}</h3>`}${line({ label: t, points: v(k), color: c, h: 120, fmt: Math.round })}`).join(''); };
export function bindStats(v) {
  if (S.sec === 'gear') return bindCloset(v);
  v.onclick = e => { const b = e.target.closest('button'); if (!b) return; if (b.dataset.pspan) return pickSpan(b); if (b.dataset.sec) go({ sec: b.dataset.sec }); };
}
