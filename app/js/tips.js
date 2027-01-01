// El buho explica las metricas que importan. Se abre tocando su cabeza y se recoge igual.
import { esc, img } from './util.js';
const TIPS = {
  clima: ['Resumen de anoche', 'Compara tu HRV, tu sueño y tu pulso en reposo con lo que es normal en ti. Un dato flojo suelto no dice mucho. Varios a la vez, sí: ese día afloja.'],
  nivel: ['Cuánto cuesta de verdad', 'Sale de los minutos y de su intensidad: un minuto de umbral pesa como tres suaves, y uno de VO2max, como cuatro y medio. De 6 en adelante es fortaleza. De 8, jefe.'],
  medallas: ['Premian clavarlo, no correr más', 'Ir más rápido de lo previsto cansa más y cambia lo que entrenas. Por eso pasarte de ritmo también te deja sin medalla.'],
  series: ['Busca una línea plana', 'Si todas caen en la banda verde, el ritmo era el tuyo. Si la última se dispara, te sobraba gasolina. Si se hunde, saliste fuerte.'],
  pulso: ['Lo que le costó a tu corazón', 'En un rodaje debería quedarse dentro de tu banda suave. Si a igual ritmo va más alto que otros días, piensa en calor, cansancio o poco sueño.'],
  zonas: ['Lo suave, suave', 'La mayor parte de la semana va en Suave y Z2 para que puedas apretar los días duros. Demasiada Z3 cansa sin darte lo mejor de ninguno de los dos.'],
  aguante: ['Tu barra de vida', 'Es la estimación de Garmin de lo que te queda en el depósito. En series baja a escalones. Si llega casi a cero, el entreno te vació y toca recuperar en serio.'],
  pred: ['Hacia dónde vas', 'Garmin lo calcula con tus carreras, no con una prueba real. Mira la tendencia de varias semanas y no el segundo exacto. Quien decide es el test de 5K.'],
  vo2: ['El tamaño de tu motor', 'Es el oxígeno que puedes usar a tope. Se mueve despacio, y un punto arriba o abajo suele ser ruido del reloj. El 10K también depende de tu umbral.'],
  carga: ['Lo que acumula tu cuerpo', 'Suma lo que te exige cada entreno. Sube mejor poco a poco: los saltos bruscos dan problemas, y una semana baja de vez en cuando sirve para asimilar.'],
  impacto: ['Lo que aguantan tus piernas', 'Tus pulmones se adaptan antes que los huesos y los tendones. Si te acercas al 100 %, no añadas kilómetros esta semana.'],
  hrv: ['Cómo de descansado estás', 'Mide la variación entre latidos mientras duermes. Si pasa varios días por debajo de tu normal, aún no te has recuperado: puede ser por entreno, estrés, alcohol o un virus.'],
  sueno: ['Aquí es donde mejoras', 'Tu cuerpo asimila el entreno mientras duermes. Lo que más importa son las horas totales. Las fases que calcula el reloj son aproximadas.'],
  rhr: ['El aviso más simple', 'Cuando te pones en forma suele bajar. Si una mañana sale 5 o más por encima de lo normal, ve con calma: puede ser cansancio o que incubas algo.'],
  bateria: ['Con qué energía saliste', 'Es el punto más alto del día, casi siempre al despertar. Si no pasas de 60 varias mañanas seguidas, no estás recargando bien.'],
  ready: ['¿Hoy se puede apretar?', 'Garmin junta sueño, HRV, recuperación y carga en una nota. Úsala como segunda opinión: si sale baja y tú te notas mal, cambia el día duro.'],
  cadencia: ['Pasos cortos, menos golpe', 'No hay un número mágico, y al ir más rápido sube sola. Si te molestan las rodillas, subirla un poco suele descargarlas.'],
  contacto: ['Cuánto tiempo pisa cada pie', 'Con ritmos rápidos y piernas fuertes suele bajar. Compara solo carreras a ritmo parecido. Si sube al final, estás cansado.'],
};
const opened = new Set();
/** Titulo con la cabeza del buho al lado y su bocadillo plegado debajo */
export const tip = (id, title, tag = 'h3') => { const t = TIPS[id], on = opened.has(id);
  return `<div class="tiph"><${tag}>${title}</${tag}><button class="owlb" data-tipid="${id}" aria-expanded="${on}" aria-label="Por qué importa: ${esc(title.replace(/<[^>]+>/g, ''))}"><img src="${img('owl_head')}" alt=""></button></div><div class="owlt" ${on ? '' : 'hidden'}><b>${esc(t[0])}</b>${esc(t[1])}</div>`; };
document.addEventListener('click', e => { const b = e.target.closest?.('[data-tipid]'); if (!b) return; e.stopPropagation();
  const on = b.getAttribute('aria-expanded') !== 'true', id = b.dataset.tipid; b.setAttribute('aria-expanded', on); b.parentElement.nextElementSibling.hidden = !on; on ? opened.add(id) : opened.delete(id); }, true);
