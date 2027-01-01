// Reparto: que dibujo toca cada dia. Depende solo de la fecha, asi que no cambia al recargar ni entre dispositivos.
import { D, dow, monday } from './util.js';
export const START = '2026-11-30';
export const weekIdx = d => Math.round((D(monday(d)) - D(START)) / 6048e5);
const mod = (n, m) => ((n % m) + m) % m;
const daily = (l, d) => l[mod(Math.round((D(d) - D(START)) / 864e5), l.length)];
// Grupos de 3: dos sesiones del mismo tipo en una semana no coinciden. Los demas giran por semana.
const weekly = (l, d) => l[mod(l.length % 2 ? weekIdx(d) * 2 + (dow(d) > 2) : weekIdx(d), l.length)];
const VO2 = [['boss_vo2', 'Tronador, el dragón del VO2max', 'boss_arena'], ['boss_vo22', 'Ventisca, la grulla del aire helado', 'arena_ice'], ['boss_vo23', 'Sofoco, el pulpo que roba el aire', 'arena_reef']];
const THR = [['boss_threshold', 'Metrón, el gólem del umbral', 'boss_arena'], ['boss_threshold2', 'Yunque, el herrero del umbral', 'arena_forge'], ['boss_threshold3', 'Caldera, la locomotora sin freno', 'arena_forge']];
const TEST = [['boss_test', 'Sir Cronos, el guardián del test', 'boss_arena'], ['boss_test2', 'Arenisca, la esfinge del crono', 'arena_clock'], ['boss_test3', 'Su Señoría Segundero, juez del ritmo', 'arena_clock']];
const LONG = [['boss_long', 'Leviatán de la tirada larga', 'arena_reef'], ['boss_long2', 'Asfaltón, el ciempiés sin fin', 'boss_arena'], ['boss_long3', 'Don Faro, el ermitaño de la costa', 'arena_reef']];
// Segunda hornada: entra el 11/01/2027 para no cambiar el reparto de los dias anteriores. Si se anade otra, con su propia fecha.
const NEW = '2027-01-11', plus = (l, x, d) => d >= NEW ? [...l, ...x] : l;
const THR2 = [['boss_threshold4', 'Rescoldo, el toro de brasas', 'arena_forge'], ['boss_threshold5', 'Maestro Compás, el órgano implacable', 'boss_arena']];
const VO22 = [['boss_vo24', 'Borrasca, el ave de los pulmones de fuelle', 'arena_ice'], ['boss_vo25', 'Escafandra, la morsa sin aire', 'arena_reef']];
const TEST2 = [['boss_test4', 'Ocho Cronos, la araña relojera', 'arena_clock'], ['boss_test5', 'Jaque, la torre de la última hora', 'arena_clock']];
const LONG2 = [['boss_long4', 'Cordillera, la tortuga montaña', 'boss_arena'], ['boss_long5', 'Doña Métrica, la serpiente de los kilómetros', 'boss_arena']];
// Tercera hornada de jefes, desde el 18/01/2027
const NEW3 = '2027-01-18';
const THR3 = [['boss_threshold6', 'Crisol, el caldero que no enfría', 'arena_forge'], ['boss_threshold7', 'Timbalón, el elefante del compás', 'boss_arena']];
const VO23 = [['boss_vo26', 'Géiser, el hipopótamo a presión', 'arena_reef'], ['boss_vo27', 'Ventolera, la polilla molino', 'arena_ice']];
const TEST3 = [['boss_test6', 'Doña Péndola, la mantis del último segundo', 'arena_clock'], ['boss_test7', 'Clepsidra, la medusa que gotea tiempo', 'arena_reef']];
const LONG3 = [['boss_long6', 'Mojón, el jabalí de los caminos', 'boss_arena'], ['boss_long7', 'Travesía, el camello de arena', 'boss_arena']];
// Cuarta hornada (Benidorm y campus), desde el 11/01/2027
const NEW4 = '2027-01-11';
const THR4 = [['boss_threshold8', 'Premio Gordo, la tragaperras', 'boss_arena'], ['boss_threshold9', 'Frigorías, el aire acondicionado', 'arena_ice']];
const VO24 = [['boss_vo28', 'Silbatón, el pez globo socorrista', 'arena_reef'], ['boss_vo29', 'Chicharra, la cigarra gaitera', 'boss_arena']];
const TEST4 = [['boss_test8', 'Parcialón, el gólem de exámenes', 'arena_clock'], ['boss_test9', 'Doctor Espresso, la cafetera severa', 'arena_clock']];
const LONG4 = [['boss_long8', 'Exceso de Equipaje, la maleta mordedora', 'boss_arena'], ['boss_long9', 'Pensión Completa, la jirafa hotel', 'arena_reef']];
const FOURTH = new Map([[THR, THR4], [VO2, VO24], [TEST, TEST4], [LONG, LONG4]]);
const LAST = new Map([[THR, THR3], [VO2, VO23], [TEST, TEST3], [LONG, LONG3]]);
const MORE = new Map([[THR, THR2], [VO2, VO22], [TEST, TEST2], [LONG, LONG2]]);
const BOSS = { threshold: THR, race_pace: THR, vo2max: VO2, test: TEST, race: TEST };
// Las tiradas largas duras caen cada tres semanas: cambian por bloques de tres para no repetir siempre la misma.
export const bossInfo = s => { const g = BOSS[s.kind], b = g || LONG, two = plus(b, MORE.get(b), s.date), l = [...two, ...(s.date >= NEW3 ? LAST.get(b) : []), ...(s.date >= NEW4 ? FOURTH.get(b) : [])]; return g ? weekly(l, s.date) : l[mod(Math.floor(weekIdx(s.date) / 3), l.length)]; };
const EASY = [['snail', 'Zeta', 'Ritmo suave. Manda el pulso, no el reloj.'], ['gull', 'Brisa', 'Si no puedes cantar, vas rápido.'], ['sloth', 'Prisas', 'Hoy gana quien menos corre.'], ['capy', 'Remanso', 'Tranquilo. Nadie te persigue.'], ['hedgehog', 'Pincho', 'Suave por fuera y por dentro.'], ['duck', 'Tino', 'Pasos cortos y a lo tuyo.'], ['lizard', 'Solana', 'Hoy se trota, no se huye.'], ['raccoon', 'Farol', 'Guarda las piernas para el jefe.']];
const UPPER = [['crab', 'Tenazas', 'Tren superior'], ['beetle', 'Forzudo', 'Tren superior'], ['octopus', 'Ocho Remos', 'Tren superior']];
const LOWER = [['goat', 'Risca', 'Tren inferior'], ['frog', 'Muelle', 'Tren inferior'], ['ostrich', 'Zancas', 'Tren inferior']];
const CORE = [['mushroom', 'Plancho', 'Hoy hay core'], ['otter', 'Tabla', 'Hoy hay core'], ['armadillo', 'Rosca', 'Hoy hay core']];
const REST = [['bed', 'Descanso', 'Descansar también completa el nivel.'], ['cat', 'Siesta', 'Hoy se entrena durmiendo.'], ['bear', 'Manta', 'Las piernas crecen en el sofá.'], ['bat', 'Penumbra', 'A la cama antes que el móvil.']];
const EASY2 = [['fox', 'Sendero', 'Oreja fina y paso corto.'], ['penguin', 'Trekking', 'Con calma se llega igual.'], ['turtle', 'Lenta', 'La carcasa no tiene prisa.'], ['rabbit', 'Capítulo', 'Si puedes leer, vas bien.'], ['seal', 'Rodillo', 'Hoy se rueda, sin más.'], ['squirrel', 'Avío', 'Come antes de tener hambre.'], ['heron', 'Zancuda', 'Largo no es rápido.'], ['dog', 'Chubasco', 'Llueva o no, suave.']];
const UPPER2 = [['gorilla', 'Dominado', 'Tren superior'], ['mole', 'Carretilla', 'Tren superior']], LOWER2 = [['kangaroo', 'Resorte', 'Tren inferior'], ['flamingo', 'Equilibrio', 'Tren inferior']], CORE2 = [['walrus', 'Tablón', 'Hoy hay core'], ['gecko', 'Colgado', 'Hoy hay core']];
const REST2 = [['dormouse', 'Tacita', 'Cabe una siesta más.'], ['koala', 'Abrazo', 'Suéltalo todo menos la almohada.']];
const EASY3 = [['shrimp', 'Vuelta y Vuelta', 'Crema solar y ritmo suave.'], ['iguana', 'Doña Abanico', 'Sin prisa, que hay baile luego.'], ['pelican', 'Corte Helado', 'Que no se derrita: trote suave.'], ['possum', 'Insomnia', 'Hoy no hay examen. Trota.'], ['gator', 'Pantano', 'Despacio y con la boca cerrada.'], ['turkey', 'Etiqueta', 'Llegas tarde, pero con clase.']];
const UPPER3 = [['bull', 'Portero', 'Tren superior'], ['lobster', 'Sombrillas', 'Tren superior']], LOWER3 = [['cricket', 'Brinco', 'Tren inferior'], ['emu', 'Neverita', 'Tren inferior']], CORE3 = [['starfish', 'Toalla', 'Hoy hay core'], ['badger', 'Apuntes', 'Hoy hay core']];
const REST3 = [['manatee', 'Flotador', 'Hoy toca flotar.'], ['pug', 'Maratón', 'Maratón, pero de series en el sofá.']];
const all3 = (l, x, y, d) => { const r = plus(l, x, d); return d >= NEW4 ? [...r, ...y] : r; };
export const easyMate = d => daily(all3(EASY, EASY2, EASY3, d), d);
const core = s => /core/i.test(s.title);
export const mates = s => [s.kind === 'gym_upper' && !core(s) && weekly(all3(UPPER, UPPER2, UPPER3, s.date), s.date), s.kind === 'gym_lower' && weekly(all3(LOWER, LOWER2, LOWER3, s.date), s.date), core(s) && weekly(all3(CORE, CORE2, CORE3, s.date), s.date), ['easy', 'aerobic', 'long'].includes(s.kind) && !s.tier && easyMate(s.date), s.kind === 'rest' && weekly(all3(REST, REST2, REST3, s.date), s.date)].filter(Boolean);
export const bossOf = s => s.tier === 'boss' ? bossInfo(s)[0] : null;
export const icon = s => s.tier ? bossInfo(s)[0] : mates(s)[0]?.[0] || (s.kind?.startsWith('gym') ? weekly(UPPER, s.date)[0] : easyMate(s.date)[0]);
const ALC = ['alicante', 'alicante_benidorm', 'alicante_benidorm_noche', 'alicante_campello', 'alicante_benidorm_casco', 'alicante_ciudad', 'alicante_penon', 'alicante_noche', 'alicante_salinas', 'alicante_huerta', 'alicante_isla', 'alicante_almendros', 'alicante_palmeral', 'alicante_cala', 'alicante_feria'], OLD = ['atlanta', 'atlanta_campus', 'atlanta_montes'], ATL = ['atlanta_gt_torre', 'atlanta_nieve', 'atlanta_gt_laboratorio', 'atlanta_autopistas', 'atlanta_gt_casas', 'atlanta_granito', 'atlanta_aeropuerto', 'atlanta_noche', 'atlanta_senda', 'atlanta_cerezos', 'atlanta_lluvia', 'atlanta_rio', 'atlanta_estadio', 'atlanta_verano', 'atlanta_otono', 'atlanta_niebla', 'atlanta_vias', 'atlanta_jardin', 'atlanta_tormenta', 'atlanta_luciernagas', ...OLD];
/** Alicante se estrena en el mundo 5; Atlanta gasta sus cinco mapas nuevos desde el mundo 7 */
export const mapOf = (d, city) => { const w = weekIdx(d); return city === 'alicante' ? ALC[mod(w - 4, ALC.length)] : w < 6 ? OLD[mod(w, 3)] : ATL[(w - 6) % ATL.length]; };
const NAMES = { alicante_benidorm: 'Benidorm', alicante_benidorm_noche: 'Benidorm de noche', alicante_benidorm_casco: 'Casco de Benidorm', alicante_ciudad: 'Alicante ciudad', alicante_campello: 'El Campello', alicante_palmeral: 'El palmeral', alicante_penon: 'El peñón', atlanta_gt_torre: 'Georgia Tech', atlanta_gt_laboratorio: 'Tech de exámenes', atlanta_gt_casas: 'Tech en fiestas', atlanta_autopistas: 'Las autopistas', atlanta_aeropuerto: 'El aeropuerto' };
/** Nombre del sitio que pinta el mapa; si no tiene uno propio, la ciudad */
export const mapName = (d, city) => NAMES[mapOf(d, city)] || (city === 'alicante' ? 'Alicante' : 'Atlanta');
const POSE = { win: ['win', 'win2', 'win3'], dead: ['dead', 'dead2', 'dead3'], scared: ['scared', 'scared2'], sleep: ['sleep', 'sleep2'] };
export const pose = (m, d) => POSE[m] ? daily(POSE[m], d) : m;
export const party = d => daily(['victory', 'victory_beach', 'victory_night'], d);
// Castillos de test y de carrera. Los dos primeros son fijos hasta el 14/02/2027; luego cambian por bloques de 4 semanas, asi dos seguidos (a 4, 5 o 6 semanas) nunca coinciden.
const KEEP = { test: [['castle_test', 'la Fortaleza del Crono'], ['castle_test2', 'el Faro de las Mareas'], ['castle_test3', 'la Gran Relojería'], ['castle_test4', 'el Observatorio del Peñasco'], ['castle_test5', 'el Hotel Primera Línea'], ['castle_test6', 'la Biblioteca Sitiada']], race: [['castle_race', 'la Ciudadela del Alba'], ['castle_race2', 'el Anfiteatro de la Llama'], ['castle_race3', 'el Palacio de las Nubes'], ['castle_race4', 'la Gran Torre del Campus'], ['castle_race5', 'la Alcazaba de la Hoguera']] };
export const castleInfo = s => { const l = KEEP[s.kind]; return l && (s.date < '2027-02-15' ? l[0] : l[mod(Math.floor(weekIdx(s.date) / 4), l.length)]); };
// Modo fiesta (party.py): poses de Boletus y sus dos companeros de esos dias
const GIG = [['f_mesa', 'Micrófono de zapatilla'], ['f_conga', 'La conga'], ['f_flotador', 'Pato al agua'], ['f_farola', 'Amor de farola']];
const DJ = ['f_mate', 'Verbena', 'Hoy manda la pista'], NURSE = ['f_mate2', 'Suero', 'Agua, comida y sofá.'];
export const partyPose = d => daily(GIG, d)[0];
export const partyBg = d => daily(['c_sala_fiesta', 'c_fiesta_playa'], d);
export const ALBUM = [['Fiesta', [DJ, NURSE, ...GIG]], ['Jefes', [...THR, ...THR2, ...VO2, ...VO22, ...TEST, ...TEST2, ...LONG, ...LONG2, ...THR3, ...VO23, ...TEST3, ...LONG3, ...THR4, ...VO24, ...TEST4, ...LONG4]], ['Castillos', [...KEEP.test, ...KEEP.race].map(([n, t]) => [n + '_won', t[0].toUpperCase() + t.slice(1)])], ['Rodajes', [...EASY, ...EASY2, ...EASY3]], ['Fuerza', [...UPPER, ...UPPER2, ...UPPER3, ...LOWER, ...LOWER2, ...LOWER3, ...CORE, ...CORE2, ...CORE3]], ['Descanso', [...REST, ...REST2, ...REST3]]];
/** Dibujos que ya han salido en un dia superado. Un jefe de nivel fortaleza tambien cuenta. */
export const metOn = s => [s.party && DJ[0], s.party && partyPose(s.date), s.hangover && NURSE[0], castleInfo(s) && castleInfo(s)[0] + '_won', s.tier && bossInfo(s)[0], ...mates(s).map(m => m[0])].filter(Boolean);
