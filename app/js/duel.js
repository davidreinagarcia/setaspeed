// Cronica del Choque: el entreno contado como combate, un turno por serie. Clavar el ritmo pega; pasarse recalienta a Boletus.
import { $, esc, img, mmss } from './util.js';
import { flat } from './charts.js';
import { bossInfo, pose } from './cast.js';
import { calm, frame, play, load } from './anim.js';
const MARGIN = 3; // el mismo margen que las medallas

/** Un turno por serie, o null si el reloj no marco las series del plan */
export function turns(d, s) {
  const goals = flat(d?.steps, s.kind).filter(x => x.hard && x.pace), reps = (d?.laps || []).filter(l => l.type === 'ACTIVE' && l.sec >= 60);
  if (!s.tier || !goals.length || goals.length !== reps.length) return null;
  return reps.map((l, i) => { const p = l.sec / l.m * 1000, [lo, hi] = goals[i].pace, off = Math.round(p < lo - MARGIN ? p - lo : p > hi + MARGIN ? p - hi : 0);
    return { p, off, how: off < 0 ? 'fast' : off > 0 ? 'slow' : 'hit', say: off < 0 ? `Te pasas ${-off} s y te recalientas` : off > 0 ? `Te frena ${off} s` : 'Golpe limpio' }; });
}
const verdict = t => { const hit = t.filter(x => x.how === 'hit').length, fast = t.filter(x => x.how === 'fast').length;
  return { won: hit >= .8 * t.length, title: hit >= .8 * t.length ? 'Victoria limpia' : fast > t.length / 2 ? 'Ganas, pero echando humo' : 'Ganas a los puntos', text: `${hit} de ${t.length} golpes limpios.${fast ? ` ${fast === 1 ? 'Una serie' : fast + ' series'} por encima del ritmo previsto.` : ''}` }; };

let stop = null;
export async function duel(t, s) {
  stop?.(); const [boss, name, arena] = bossInfo(s), v = document.createElement('div'), short = name.split(',')[0]; let live = true, skip = false, wake = () => {};
  v.id = 'duel'; v.setAttribute('role', 'dialog'); v.setAttribute('aria-modal', 'true'); v.setAttribute('aria-label', 'Combate contra ' + short); v.tabIndex = -1;
  v.innerHTML = `<div class="dstage" style="background-image:url(${img(arena)})"><div class="dhp"><b>${esc(short)}</b><span>${t.map(() => '<i></i>').join('')}</span></div><img class="dboss" src="${img(boss)}" alt=""><i class="dbol"></i><i class="dfx dpol"></i><i class="dfx dvap"></i><i class="dfx dimp"></i><i class="dfx dorb"></i></div><div class="dbox"><p class="dturn"></p><p class="dpace"></p><p class="dsay" role="status"></p></div><button class="btn alt wide" id="dskip">Saltar al final</button>`;
  document.body.append(v); v.focus();
  const q = c => $(c, v), bol = q('.dbol'), bs = q('.dboss'), hp = [...v.querySelectorAll('.dhp i')], keys = e => { if (e.key === 'Escape') close(); };
  const close = () => { if (!live) return; live = false; wake(); v.remove(); removeEventListener('popstate', close); removeEventListener('keydown', keys); stop = null; }; stop = close;
  addEventListener('popstate', close); addEventListener('keydown', keys);
  const wait = ms => skip || !live ? Promise.resolve() : new Promise(f => { wake = f; setTimeout(f, ms); }), fx = (c, n, ms) => { if (skip || calm()) return; const e = q(c); e.style.visibility = 'visible'; play(e, n, ms).then(() => { e.style.visibility = 'hidden'; }); };
  const shake = (e, x) => !skip && !calm() && e.animate([{ transform: 'none' }, { transform: `translateX(${x}px)` }, { transform: `translateX(${-x / 2}px)` }, { transform: 'none' }], { duration: 260, easing: 'steps(4)' });
  const end = () => { if (!live) return; const r = verdict(t); hp.forEach(i => i.className = 'off'); bs.src = img(boss + '_ko'); bs.classList.add('ko'); bol.style.cssText = `background:url(${img(pose(r.won ? 'win' : 'dead', s.date))}) center bottom/contain no-repeat`; bol.classList.add('fin'); v.querySelectorAll('.dfx').forEach(e => e.style.visibility = 'hidden');
    q('.dbox').innerHTML = `<h1>${r.title}</h1><p>${r.text}</p><ol class="dlog">${t.map((x, i) => `<li class="${x.how}"><b>${i + 1}ª</b><span>${mmss(x.p)}</span><span>${x.say}</span></li>`).join('')}</ol>`;
    q('#dskip').outerHTML = `<div class="acts"><button class="btn wide" id="dout">Volver al entreno</button>${calm() ? '' : '<button class="btn alt wide" id="dre">Verlo otra vez</button>'}</div>`; q('#dout').onclick = close; if (q('#dre')) q('#dre').onclick = () => duel(t, s); q('#dout').focus(); };
  q('#dskip').onclick = () => { skip = true; wake(); };
  frame(bol, 'd_golpe'); q('.dturn').textContent = `Contra ${short}`; q('.dsay').textContent = `${t.length} series, ${t.length} asaltos`;
  if (calm()) return end();
  await Promise.race([load(['d_golpe', 'd_recalenta', 'd_recibe', 'd_impacto', 'd_vapor', 'd_contragolpe', 'd_polvo', boss + '_ko']), new Promise(f => setTimeout(f, 2500))]); await wait(900);
  const k = Math.min(1, 13 / (t.length * 2.3)); // unos 15 s aunque haya muchas series
  for (const [i, x] of t.entries()) {
    if (skip || !live) break;
    frame(bol, 'd_golpe'); q('.dturn').textContent = `Serie ${i + 1} de ${t.length}`; q('.dpace').textContent = mmss(x.p); q('.dpace').className = 'dpace ' + x.how; q('.dsay').textContent = ''; await wait(450 * k); if (skip || !live) break;
    if (x.how === 'hit') { play(bol, 'd_golpe', 640 * k); await wait(330 * k); fx('.dimp', 'd_impacto', 420 * k); shake(bs, 14); hp[i].className = 'off'; }
    else if (x.how === 'fast') { play(bol, 'd_recalenta', 1050 * k); await wait(260 * k); fx('.dvap', 'd_vapor', 640 * k); await wait(340 * k); fx('.dpol', 'd_polvo', 420 * k); hp[i].className = 'half'; }
    else { shake(bs, -10); const o = q('.dorb'); o.style.visibility = 'visible'; play(o, 'd_contragolpe', 260 * k, 2); await o.animate([{ left: '58%' }, { left: '22%' }], { duration: 460 * k }).finished.catch(() => {}); o.style.visibility = 'hidden'; if (skip || !live) break; play(bol, 'd_recibe', 480 * k); shake(bol, -10); hp[i].className = 'half'; }
    q('.dsay').textContent = x.say; await wait(1150 * k);
  }
  end();
}
