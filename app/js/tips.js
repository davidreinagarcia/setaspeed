// El buho explica las metricas que importan. Se abre tocando su cabeza y se recoge igual.
import { esc, img } from './util.js';
const TIPS = {
  clima: ['Resumen de anoche', 'Compara tu HRV, tu sueño y tu pulso en reposo con lo que es normal en ti. Un dato flojo suelto no dice mucho. Varios a la vez, sí: ese día afloja.'],
  nivel: ['Cuánto cuesta de verdad', 'Sale de los minutos y de su intensidad: un minuto de umbral pesa como tres suaves, y uno de VO2max, como cuatro y medio. De 6 en adelante es fortaleza. De 8, jefe.'],
  medallas: ['Premian clavarlo, no correr más', 'Ir más rápido de lo previsto cansa más y cambia lo que entrenas. Por eso pasarte de ritmo también te deja sin medalla.'],
  comida: ['Gasolina, no dieta', 'Los hidratos son lo que quemas cuando aprietas, y la proteína repara el músculo. En un rodaje corto casi da igual. Cuanto más largo o más fuerte, más se nota. Son consejos generales: si algo te sienta mal, hazle caso a tu estómago.'],
  series: ['Busca una línea plana', 'Si todas caen en la banda verde, el ritmo era el tuyo. Si la última se dispara, te sobraba gasolina. Si se hunde, saliste fuerte.'],
  pulso: ['Lo que le costó a tu corazón', 'En un rodaje debería quedarse por debajo de tu techo suave, que está en Datos > Correr. Si a igual ritmo va más alto que otros días, piensa en calor, cansancio o poco sueño.'],
  zonas: ['Lo suave, suave', 'La mayor parte de la semana va en Suave y Z2 para que puedas apretar los días duros. Demasiada Z3 cansa sin darte lo mejor de ninguno de los dos.'],
  aguante: ['Tu barra de vida', 'Es la estimación de Garmin de lo que te queda en el depósito. En series baja a escalones. Si llega casi a cero, el entreno te vació y toca recuperar en serio.'],
  pmc: ['El equilibrio entre mejorar y descansar', 'La forma es lo que has entrenado en unas seis semanas. La fatiga, en la última. El estado es la diferencia al empezar el día: en negativo estás cargando y en positivo estás fresco, que es como conviene llegar a una carrera. Sale de tu pulso, de los minutos y del umbral que Garmin te da en cada fecha. La fuerza cuenta mejor si la grabas con el reloj; si solo la marcas como hecha, pongo una media.'],
  pred: ['Hacia dónde vas', 'Garmin lo calcula con tus carreras, no con una prueba real. Mira la tendencia de varias semanas y no el segundo exacto. Quien decide es el test de 5K.'],
  vo2: ['El tamaño de tu motor', 'Es el oxígeno que puedes usar a tope. Se mueve despacio, y un punto arriba o abajo suele ser ruido del reloj. El 10K también depende de tu umbral.'],
  carga: ['Lo que acumula tu cuerpo', 'Suma lo que te exige cada entreno. Sube mejor poco a poco: los saltos bruscos dan problemas, y una semana baja de vez en cuando sirve para asimilar.'],
  cuestas: ['Subir cuesta más de lo que parece', 'En una cuesta, el mismo ritmo pide mucho más esfuerzo y el pulso tarda un rato en bajar después. Por eso aquí lo traduzco a ritmo en llano.'],
  condiciones: ['Lo que no dice el ritmo', 'El calor, el viento o salir ya cansado suben el pulso al mismo ritmo. Mira esto antes de pensar que has empeorado.'],
  reparto: ['Suave, fuerte y a tope', 'Garmin reparte tu carga de cuatro semanas en tres tipos. La zona rayada es lo que te recomienda. Si la barra fuerte se sale, tus rodajes suaves no están siendo suaves.'],
  descanso: ['Cuándo estarás al cien por cien', 'Es una estimación de Garmin para volver a apretar. Puedes rodar suave antes de que llegue a cero.'],
  impacto: ['Lo que aguantan tus piernas', 'Tus pulmones se adaptan antes que los huesos y los tendones. Si te acercas al 100 %, no añadas kilómetros esta semana.'],
  suaves: ['Lo fácil, fácil', 'Los kilómetros suaves dan el aguante y dejan las piernas enteras para las series. Si casi todo va a medio gas, te cansas igual y mejoras menos.'],
  eficiencia: ['Mismo ritmo, menos pulso', 'Es la señal más clara de que mejoras. Mira varios meses, no una carrera: el calor, el sueño y el cansancio mueven unas cuantas pulsaciones.'],
  desacople: ['Si aguantas hasta el final', 'Compara pulso y ritmo de la primera mitad con la segunda. Si el pulso se escapa, te falta base o saliste fuerte. El corte del 5 % es orientativo.'],
  historial: ['Fuerza con menos golpe', 'Subir da fuerza y corazón con menos impacto que ir rápido en llano. Lo que rompe las piernas es bajar fuerte: baja suave o andando.'],
  zancada: ['Cuando mandan las piernas', 'Si al final pisas más tiempo el suelo al mismo ritmo, las piernas se cansan antes que el corazón. La fuerza de pierna ayuda.'],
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
