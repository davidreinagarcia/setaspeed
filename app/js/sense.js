// Lo que cuentan los sensores de Garmin: condiciones de una carrera, reparto de la carga, impacto y horas para recuperarse.
import { num, short, mmss, MON } from './util.js';
import { tip } from './tips.js';
import { columns, line } from './charts.js';
const box = (b, t) => `<div><b>${b}</b>${t}</div>`;
export function senseView(o) {
  if (!o) return '';
  const w = o.weather, t = [];
  if (w) t.push(box(w.temp + '°', w.feels !== w.temp ? `sensación de ${w.feels}°` : 'de temperatura'), box(w.wind, 'km/h de viento'));
  if (o.stamina) t.push(box(o.stamina[1] + ' %', o.stamina[0] < 93 ? `aguante mínimo, saliste con ${o.stamina[0]}` : 'aguante mínimo'));
  if (o.rpe) t.push(box(o.rpe + '/10', 'esfuerzo que apuntaste'));
  if (o.drift != null) t.push(box(`${o.drift > 0 ? '+' : ''}${num(o.drift, 1)} %`, 'contacto con el suelo al final'));
  if (!t.length) return '';
  const say = [];
  if (w && w.temp >= 24) say.push('Hacía calor: a igual ritmo, es normal que el pulso suba.');
  if (w && w.wind >= 20) say.push('El viento era fuerte y también cuesta pulsaciones.');
  if (o.stamina && o.stamina[0] < 93) say.push('Saliste sin el depósito lleno: aún arrastrabas el entreno anterior.');
  if (o.effort_gap) say.push(`Apuntaste un ${o.rpe} de 10, pero tu pulso iba a ritmo de tempo. Te costó más de lo que notaste.`);
  if (o.drift >= 4) say.push('Al final pisabas más tiempo el suelo: la zancada se te caía por el cansancio.');
  else if (o.drift != null && o.drift <= 1) say.push('Tu zancada aguantó igual de bien al final que al principio.');
  say.push(o.strap ? 'Pulso medido con banda de pecho.' : 'Pulso medido en la muñeca, menos fiable en series.');
  return `${tip('condiciones', 'Cómo fue de verdad', 'h2')}<div class="kv sense">${t.join('')}</div><p class="soft">${say.join(' ')}</p>`;
}
/** Las cuestas que mas pesaron y si explican el pulso del dia */
export function hillView(h) {
  const C = h?.climbs || []; if (!C.length) return '';
  const top = [...C].sort((a, b) => b.up - a.up).slice(0, 3).sort((a, b) => a.km - b.km), d = h.flat && h.hr ? h.hr - h.flat : null;
  return `${tip('cuestas', C.length === 1 ? 'La cuesta del día' : `Las cuestas: ${C.length}`, 'h2')}${top.map(c => `<div class="hill"><svg viewBox="0 0 44 30" aria-hidden="true"><path d="M2 28L42 ${(28 - Math.min(c.grade, 10) * 2.6).toFixed(1)}V28Z"/></svg><span><b>Km ${num(c.km, 1)}: ${num(c.m)} m al ${num(c.grade)} %</b>A ${mmss(c.pace)}, el esfuerzo de ir a ${mmss(c.flat)} en llano.${c.hr[1] - c.hr[0] >= 4 ? ` El pulso subió de ${c.hr[0]} a ${c.hr[1]}.` : ''}</span></div>`).join('')}${d == null ? '' : `<p class="soft">${d >= 3 ? `Te subieron la media ${d} pulsaciones: fuera de ellas ibas a ${h.flat}.` : `Explican los picos, no la media: fuera de ellas ibas a ${h.flat} ppm.`}</p>`}`;
}
export const restView = o => o?.rest_h == null ? '' : `${tip('descanso', 'Para volver a apretar')}<div style="margin:6px 0 2px"><span class="big">${o.rest_h ? o.rest_h : 'Ya'}</span>${o.rest_h ? ` <b>${o.rest_h === 1 ? 'hora' : 'horas'}</b>` : ''}</div><p class="soft">${o.rest_h ? 'Hasta entonces, suave o descanso.' : 'Según Garmin, estás recuperado.'}</p>`;
export function focusView(o) {
  const f = o?.focus; if (!f) return '';
  const top = Math.max(...Object.values(f).map(x => Math.max(x[0], x[2]))) * 1.05, pc = v => (v / top * 100).toFixed(1) + '%';
  const row = ([v, a, b], n, c) => `<div class="fo2"><span><b>${n}</b>${v < a ? 'corto' : v > b ? 'pasado' : 'en su sitio'}</span><div class="track"><em style="left:${pc(a)};width:${pc(b - a)}"></em><i style="width:${pc(v)};background:${c}"></i></div></div>`;
  return `${tip('reparto', 'Reparto de la carga, 4 semanas')}${row(f.low, 'Suave', '#3fae3a')}${row(f.high, 'Fuerte', '#e8741e')}${row(f.ana, 'A tope', '#c2255c')}<p class="soft">Zona rayada: lo que recomienda Garmin.${f.high[0] > f.high[2] ? ' Te sobra intensidad media: haz los rodajes suaves de verdad.' : ''}${f.ana[0] < f.ana[1] ? ' Que falte a tope no importa para un 10K: con las rectas basta.' : ''}</p>`;
}
export function impactView(o, tol) {
  const now = o?.impact || (tol?.limit && [tol.load, tol.limit, tol.week]); if (!now) return '';
  const p = Math.round(now[0] / now[1] * 100), all = [[now[2], 0, p], ...(o?.forecast || [])], over = all.slice(1).filter(x => x[2] > 100);
  return `${tip('impacto', 'Impacto en las piernas')}${columns({ label: 'Impacto semanal, % de tu tope', color: '#1971c2', data: all.map(x => x[2]), labels: all.map(x => short(x[0])), tips: all.map((x, i) => `Semana del ${short(x[0])}: ${x[2]} %${i ? ', previsto' : ', hasta hoy'}`), hint: 'El 100 % es lo que Garmin calcula que aguantas en una semana. La primera es esta; las demás, tu plan.' })}<p class="soft">Esta semana vas al ${p} %.${p > 100 ? ' Te has pasado: no añadas kilómetros por ahora.' : ''}${all.length > 1 ? over.length ? ` En el plan se pasa ${over.length === 1 ? 'la semana del ' + short(over[0][0]) : over.length + ' semanas'}.` : ' El plan de las próximas semanas cabe.' : ''}</p>`;
}
/** Cuantos km de cuatro semanas fueron suaves de verdad */
export const easyView = o => o?.easy == null ? '' : `${tip('suaves', 'Kilómetros suaves, 4 semanas')}<div class="split" role="img" aria-label="${o.easy} % suaves"><i style="width:${o.easy}%"></i></div><p class="soft"><b>${o.easy} %</b> de tus kilómetros fueron en carreras de 155 pulsaciones de media o menos.${o.easy < 75 ? ' Lo habitual es que pasen de 75: frena en los rodajes.' : ' Así llegas entero a los días fuertes.'}</p>`;
/** Pulso llevado a 5:00/km, mes a mes: la prueba mas clara de si el motor mejora */
export function effView(e) {
  if (!e?.months?.length) return ''; const mo = m => MON[+m.slice(5) - 1], d = e.now && e.best ? e.now - e.best[1] : null;
  return `${tip('eficiencia', 'Tu pulso a 5:00 /km')}${e.months.length > 1 ? line({ label: 'Pulso a 5:00 por kilómetro', dots: true, invert: true, color: '#c2255c', fmt: Math.round, points: e.months.map(([m, v, n]) => ({ v, l: mo(m).slice(0, 3), tip: `${mo(m)} de ${m.slice(0, 4)}: ${v} ppm, ${n} carreras` })), hint: 'Más alto en la gráfica, menos pulso. Solo carreras con banda de pecho.' }) : ''}${d == null ? '' : `<p>Ahora, <b>${e.now}</b>. Tu mejor mes fue ${mo(e.best[0])} de ${e.best[0].slice(0, 4)}, con <b>${e.best[1]}</b> y ${e.best[2]} km por semana.${e.n < 6 ? ` Lo de ahora son solo ${e.n} carreras: tómalo como una pista.` : ''}</p>`}`;
}
export function decoupleView(l) {
  if (!l || l.length < 3) return ''; const v = l.slice(-5).map(x => x[1]).sort((a, b) => a - b), mid = v.length % 2 ? v[v.length >> 1] : (v[v.length / 2 - 1] + v[v.length / 2]) / 2;
  return `${tip('desacople', 'Aguante en los rodajes largos')}${columns({ label: 'Cuánto sube el pulso al final, en %', color: '#1971c2', data: l.map(x => Math.max(0, x[1])), labels: l.map((x, i) => i % 3 ? '' : short(x[0])), tips: l.map(x => `${short(x[0])}: ${num(x[1], 1)} %`), hint: 'Cuánto se te dispara el pulso en la segunda mitad. Ya están descontadas las cuestas.' })}<p class="soft">En los últimos ${v.length}, <b>${num(mid, 1)} %</b>. ${mid < 5 ? 'Por debajo de 5 es buena señal.' : 'Por encima de 5, toca rodar más suave o salir más despacio.'}</p>`;
}
/** Historial de cuestas: cuanto has subido y a que ritmo en llano equivale */
export function climbsView(C, g) {
  const last = (C || []).slice(-6).reverse(), lim = Date.now() - 28 * 864e5, mes = (C || []).filter(x => +new Date(x.date) > lim), up = mes.reduce((a, x) => a + x.up, 0);
  return `${tip('historial', 'Tus cuestas', 'h2')}<div class="verdict"><b>${up ? `${num(up)} m en cuesta` : 'Un mes muy llano'}</b>${up ? `Lo que has subido en cuestas de verdad estas cuatro semanas, en ${mes.length} ${mes.length === 1 ? 'carrera' : 'carreras'}.` : 'Ninguna carrera con cuestas de verdad en cuatro semanas.'}</div>${last.length ? `<table class="ups"><tr><th>Día</th><th>Subiste</th><th>Pendiente</th><th>En llano sería</th></tr>${last.map(x => `<tr><td>${short(x.date)}</td><td>${num(x.up)} m</td><td>${num(x.grade)} %</td><td>${mmss(x.flat)} /km</td></tr>`).join('')}</table><p class="soft">La última columna traduce tu ritmo subiendo al llano. Si baja con el mismo pulso, subes mejor.</p>` : ''}${g?.overallScore ? `<p>Garmin te da un <b>${g.overallScore}</b> de 100 en cuestas: ${g.strengthScore} en fuerza y ${g.enduranceScore} en resistencia.</p>` : ''}`;
}
export function driftView(R) {
  const l = (R || []).filter(x => x.drift != null).slice(-10); if (l.length < 3) return '';
  return `${tip('zancada', 'Si se te cae al final')}${columns({ label: 'Cambio del contacto con el suelo al final, en %', color: '#e8741e', data: l.map(x => Math.max(0, x.drift)), labels: l.map((x, i) => i % 3 ? '' : short(x.date)), tips: l.map(x => `${short(x.date)}: ${x.drift > 0 ? '+' : ''}${num(x.drift, 1)} %`), hint: 'Cuánto más tiempo pisas el suelo al final. A partir del 4 %, cansancio.' })}`;
}
