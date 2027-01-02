// La taberna: que comer antes, durante y despues. Los textos vienen hechos del servidor (comida.py), aqui solo se pintan.
import { esc, img } from './util.js';
import { today } from './main.js';
import { tip } from './tips.js';
const row = (when, b) => `<li><img src="${img('m_' + b.img)}" alt="" loading="lazy"><div>${when ? `<small>${when}</small>` : ''}<b>${esc(b.head)}</b><p>${esc(b.text)}</p>${b.coffee ? `<p class="coffee"><img src="${img('m_cafe')}" alt="">${esc(b.coffee)}</p>` : ''}</div></li>`;
export function foodView(s) {
  const f = s.food; if (!f || (s.done && s.date !== today())) return '';
  const rows = f.day ? row('', f.day) : s.done ? row('Después', f.post) : row('Antes', f.pre) + row('Durante', f.mid) + row('Después', f.post);
  return `${tip('comida', 'La taberna', 'h2')}<div class="banner" style="background-image:url(${img('m_' + (s.done ? 'banquete' : f.scene))})"></div><ul class="food">${rows}</ul>`;
}
