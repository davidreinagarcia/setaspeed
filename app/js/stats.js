import { S, go, render, fail } from './main.js';
import { api } from './api.js';
import { $, esc, num, mmss, MON, short, DOW, dow, img } from './util.js';
import { closetView, bindCloset } from './shoes.js';
import { tip } from './tips.js';
import { columns, line, stacked } from './charts.js';
const years = () => { const y = new Date().getFullYear(); return [...new Set([y, ...S.stats.years])].slice(0, 3); };
const yearSeg = () => `<div class="seg" role="group" aria-label="Año">${years().map(y => `<button data-y="${y}" aria-pressed="${y === S.stats.year}">${y}</button>`).join('')}</div>`;
export function statsView() {
  const d = S.stats, g = S.garmin, m = S.metrics; if (!d) return '<p class="loading dots">Contando kilómetros</p>';
  const r = d.run, day = d.daily.slice(-30), ser = (k, u, src = day) => src.map(x => ({ v: x[k], l: short(x.date), tip: `${short(x.date)}, ${x[k]} ${u}` })), L = (t, k, u, o) => `${o.tip ? tip(o.tip, t) : `<h3>${t}</h3>`}${line({ label: t, points: ser(k, u), ...o })}`;
  const lastN = d.daily.filter(x => x.sleep_s).slice(-14), rec = g?.records || [], pred = g?.predictions || [], tol = g?.tolerance?.at(-1);
  const sec = S.sec, w = d.weather, cut = {
  gear: closetView,
  year: () => `${yearSeg()}
  <div class="kv"><div><b>${num(r.km)}</b>km</div><div><b>${r.n}</b>carreras</div><div><b>${num(r.h)} h</b>corriendo</div><div><b>${num(r.longest, 1)}</b>km la más larga</div><div><b>${num(d.steps / 1e6, 1)}</b>millones de pasos</div><div><b>${num(r.kcal)}</b>kcal</div></div>
  <h3>Kilómetros por mes</h3>${columns({ label: 'Kilómetros por mes', data: d.months, labels: MON.map(x => x[0].toUpperCase()), tips: d.months.map((v, i) => `${MON[i]}: ${num(v, 1)} km`), hint: 'Toca un mes.' })}
  ${d.sports.length > 1 ? `<h3>Todos los deportes</h3><table>${d.sports.map(s => `<tr><td>${{ running: 'Correr', cycling: 'Bici', mountain_biking: 'Bici de montaña', hiking: 'Montaña', swimming: 'Natación', walking: 'Caminar' }[s.type] || esc(s.type)}</td><td>${s.n} ${s.n === 1 ? 'vez' : 'veces'}</td><td>${num(s.km, 1)} km</td></tr>`).join('')}</table>` : ''}
`,
  form: () => `${tip('pred', 'Camino a tu objetivo', 'h2')}${m?.pred ? `<div class="kv"><div><b>${m.pred['10k']}</b>10K previsto</div><div><b>${m.pred['5k']}</b>5K previsto</div><div><b>${m.lt_pace || '·'}</b>ritmo umbral</div></div>` : ''}
  ${pred.length ? line({ label: 'Predicción de 10K', invert: true, fmt: mmss, color: '#d9480f', ref: { v: m.goal_s, name: 'Meta ' + mmss(m.goal_s) }, points: pred.map(p => ({ v: p.k10, l: short(p.date), tip: `${short(p.date)}: ${mmss(p.k10)}` })), hint: 'Estimación de Garmin. El test de 5K dirá dónde estás de verdad.' }) : '<p class="soft dots">Preguntando a Garmin</p>'}
  ${tip('vo2', 'VO2max')}${line({ label: 'VO2max', color: '#1971c2', fmt: v => Math.round(v), points: d.vo2.map(x => ({ v: x.v, l: short(x.date), tip: `${short(x.date)}, ${x.v}` })) })}
  <h2>Carga</h2><h3>Kilómetros por semana</h3>${columns({ label: 'Kilómetros por semana', data: d.weeks.map(w => w.km), labels: d.weeks.map((w, i) => i % 3 ? '' : short(w.week)), tips: d.weeks.map((w, i) => `Semana del ${short(w.week)}: ${num(w.km, 1)} km${i === 11 ? ', en curso' : ''}`), hint: 'Últimas 12 semanas. La última aún no ha terminado.' })}
  ${tip('carga', 'Carga de entreno por semana')}${columns({ label: 'Carga por semana', color: '#7048e8', data: d.weeks.map(w => w.load), labels: d.weeks.map((w, i) => i % 3 ? '' : short(w.week)), tips: d.weeks.map(w => `Semana del ${short(w.week)}: carga ${num(w.load)}`), hint: 'Incluye todos los deportes.' })}
  ${tol?.limit ? `${tip('impacto', 'Impacto en las piernas')}<div class="track"><i style="width:${Math.min(100, tol.load / tol.limit * 100)}%"></i></div><p class="soft">Estás al ${Math.round(tol.load / tol.limit * 100)} % de lo que Garmin calcula que aguantas en una semana.${tol.load > tol.limit ? ' Te has pasado: no añadas kilómetros por ahora.' : ''}</p>` : ''}
`,
  body: () => `<h2>Recuperación</h2>${L('HRV nocturna', 'hrv', 'ms', { tip: 'hrv', ref: w?.hrv_base && { v: w.hrv_base, name: 'Tu normal: ' + w.hrv_base }, color: '#7048e8', fmt: Math.round })}
  ${tip('sueno', 'Sueño, 14 noches')}${stacked({ label: 'Fases del sueño', keys: [{ k: 'deep', n: 'Profundo', c: '#3b2a86' }, { k: 'rem', n: 'REM', c: '#8a4fd8' }, { k: 'light', n: 'Ligero', c: '#5aa9e6' }], rows: lastN.map((x, i) => ({ ...x, l: i % 2 ? '' : DOW[dow(x.date)][0].toUpperCase(), tip: `${short(x.date)}: ${mmss(x.sleep_s / 60)} h, nota ${x.sleep ?? '·'}` })), hint: 'Toca una noche.' })}
  ${L('Pulso en reposo', 'rhr', 'ppm', { tip: 'rhr', ref: w?.rhr_base && { v: w.rhr_base, name: 'Tu normal: ' + w.rhr_base }, color: '#c2255c', fmt: Math.round })}${L('Body Battery, máximo del día', 'bb', '', { tip: 'bateria', color: '#1971c2', fmt: Math.round })}${L('Preparación para entrenar', 'ready', 'de 100', { tip: 'ready', color: '#2b8a3e', fmt: Math.round })}${L('Estrés medio', 'stress', '', { color: '#e8741e', fmt: Math.round })}
`,
  tech: () => `<h2>Técnica, últimas carreras</h2>${tech(d.dynamics)}
  <h2>Récords de Garmin</h2>${rec.length ? `<table>${rec.map(x => `<tr><td>${esc(x.name)}</td><td><b>${x.type === 7 ? num(x.value / 1000, 1) + ' km' : mmss(x.value)}</b></td><td>${x.date ? short(x.date) + '/' + x.date.slice(2, 4) : ''}</td></tr>`).join('')}</table>` : '<p class="soft">Ahora mismo no se pueden cargar tus récords.</p>'}
  ${g?.hill?.overallScore ? `<p style="margin-top:12px">Puntuación en cuestas: <b>${g.hill.overallScore}</b> de 100. Fuerza, ${g.hill.strengthScore}. Resistencia, ${g.hill.enduranceScore}.</p>` : ''}
` };
  return `<div class="pad"><div class="seg" role="group" aria-label="Sección">${[['form', 'Forma'], ['body', 'Cuerpo'], ['tech', 'Técnica'], ['year', 'Año'], ['gear', 'Equipo']].map(([k, n]) => `<button data-sec="${k}" aria-pressed="${k === sec}">${n}</button>`).join('')}</div>${cut[sec]()}</div>`;
}
const tech = dy => { const v = k => dy.map(x => ({ v: x[k] == null ? null : Math.round(x[k] * 10) / 10, l: short(x.date), tip: `${short(x.date)}, ${num(x[k], 1)}` }));
  return [['Cadencia, pasos por minuto', 'cadence', '#d9480f', 'cadencia'], ['Contacto con el suelo, ms', 'gct', '#1971c2', 'contacto'], ['Potencia media, W', 'power', '#7048e8']].map(([t, k, c, i]) => `${i ? tip(i, t) : `<h3>${t}</h3>`}${line({ label: t, points: v(k), color: c, h: 120, fmt: Math.round })}`).join(''); };
export function bindStats(v) {
  if (S.tab === 'stats' && S.sec === 'gear') return bindCloset(v);
  v.onclick = async e => { const b = e.target.closest('button'); if (!b) return; if (b.dataset.sec) return go({ sec: b.dataset.sec });
    if (b.dataset.y) { b.disabled = true; try { S.year = +b.dataset.y; S.stats = await api('reino/stats?year=' + S.year); render(true); } catch (err) { b.disabled = false; fail(err); } } };
}
