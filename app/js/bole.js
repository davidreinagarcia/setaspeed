// Estados de animo de Boletus: en el mapa, en la arena y en la victoria. Si lo tocas en el mapa, reacciona.
import { play, frame, load, calm } from './anim.js';
const LOOP = { run: ['d_estira', 2600], scared: ['d_tiembla', 640], sleep: ['d_duerme', 3200], party: ['d_baila', 1000], hang: ['d_resaca', 3400] };
/** Actua segun el animo; ganar y caer se hacen una vez y luego recupera el aire */
export async function act(el, mood) {
  const turn = el.turn = (el.turn || 0) + 1, on = () => el.isConnected && el.turn === turn;
  if (LOOP[mood]) return void play(el, ...LOOP[mood], Infinity);
  const [once, ms, times] = mood === 'win' ? ['d_celebra', 900, 3] : ['d_derrumbe', 1500, 1];
  if (calm()) return frame(el, once, mood === 'win' ? 5 : 4);
  await load([once, 'd_jadea']); if (!on()) return; await play(el, once, ms, times); if (!on()) return;
  await new Promise(r => setTimeout(r, mood === 'win' ? 500 : 2200)); if (on()) play(el, 'd_jadea', 1500, Infinity);
}
let n = 0;
/** Ya ha llegado a su sitio en el mapa */
export function idle(b, mood) {
  b.className = 'bole an' + (mood === 'sleep' ? ' zz' : ''); b.innerHTML = '<i></i><button aria-label="Hacer cosquillas a Boletus"></button>'; const el = b.firstElementChild; act(el, mood);
  b.lastElementChild.onclick = async e => { e.stopPropagation(); const turn = el.turn = (el.turn || 0) + 1, r = mood === 'party' ? ['d_aulla', 1900] : mood === 'hang' ? ['d_bebe', 2400] : [['d_cosquillas', 1300], ['d_bebe', 2400], ['d_derrumbe', 1800]][n++ % 3]; await load([r[0]]); if (el.turn !== turn) return;
    await play(el, ...r); await new Promise(k => setTimeout(k, 700)); if (el.isConnected && el.turn === turn) act(el, mood); };
}
export const stage = (mood, cls) => `<i class="act ${cls}" data-mood="${mood}" role="img" aria-label="Boletus ${{ win: 'celebrándolo', dead: 'por los suelos', scared: 'temblando', party: 'bailando', hang: 'con resaca' }[mood]}"></i>`;
export const perform = v => v.querySelectorAll('.act').forEach(e => act(e, e.dataset.mood));
