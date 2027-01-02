const DAY = 86400000;
const dayAt = (year, month, day) => Date.UTC(year, month - 1, day) / DAY;
const FORMATS = new Map(), formatOf = (locale, options) => { const key = locale + JSON.stringify(options); if (!FORMATS.has(key)) FORMATS.set(key, new Intl.DateTimeFormat(locale, options)); return FORMATS.get(key); };
const dayOf = (when, zone) => {
  if (typeof when === "string" && /^\d{4}-\d{2}-\d{2}([T ][\d:.]+)?$/.test(when)) return dayAt(+when.slice(0, 4), +when.slice(5, 7), +when.slice(8, 10));
  if (typeof when === "number" && Math.abs(when) < 1e7) return when;
  const date = new Date(typeof when === "number" && when >= 1e9 && when < 4e9 ? when * 1000 : when ?? NaN), p = {};
  if (isNaN(date)) return NaN;
  for (const { type, value } of formatOf("en-US", { timeZone: zone, year: "numeric", month: "numeric", day: "numeric" }).formatToParts(date)) p[type] = +value;
  return dayAt(p.year, p.month, p.day);
};
const sayDay = (day, locale, options) => formatOf(locale, { ...options, timeZone: "UTC" }).format(new Date(day * DAY));

const NONE = { title: "Fin del camino", detail: "Invoca al búho", kind: "rest", level: 0, name: "Setaspeed" }, WAIT = { ...NONE, title: "Abriendo mapa", detail: "" };
const planOf = ctx => (ctx.state.days || []).map(s => ({ ...s, d: dayOf(s.date) }));
const WEB = "https://reino.example.com/", ES = "es-ES", NIGHT = "#1D1637", PAPER = "#FFFAEA", SUN = "#FFD84A", SOFT = "#E4DDF5";
const FULL = { maxWidth: "infinity", maxHeight: "infinity" }, LEFT = { maxWidth: "infinity", frameAlign: "leading" };
const HUE = s => s.kind === "boss" ? "#C79BFF" : s.kind === "fort" ? "#FF9A4D" : s.kind === "rest" ? "#9DB4FF" : s.kind === "gym" ? "#FFD84A" : s.kind === "party" ? "#FF8AC4" : "#7FDB78";
const t = (s, font, weight, o = {}) => Text(String(s), { font, weight, color: PAPER, lineLimit: 1, ...o });
// Toda la escena se toca: una lamina invisible, 10 pt por dentro del borde, que abre el dia en la app
const open = (s, w, h, ...kids) => ZStack({ align: "topLeading", width: w, height: h }, kids, Link(WEB + (s.date ? "?dia=" + s.date : ""), Rectangle({ fill: "#FFFFFF02", width: w - 20, height: h - 20, label: "Abrir " + s.title }), { offset: { x: 10, y: 10 } }));
// La API monta la escena entera (decorado, Boletus y personaje) a 3x: 1 imagen por escena y 1 por tira de dias, 8 en total como mucho, contando las horas de timeline()
const PIC = "https://reino.example.com/widget/plan.json?img=";
const picture = (s, size, W, H, late) => s.scene && s.me ? Image(PIC + [size, s.scene, s.me, s.sprite, late ? 1 : 0].join("."), { mode: "fill", media: true, width: W, height: H, label: "Boletus y " + s.name }) : null;
const energy = (s, w) => HStack({ spacing: 2, width: w, height: 8 }, Array.from({ length: 10 }, (_, i) => Rectangle({ fill: i < s.level ? HUE(s) : "#FFFFFF40", height: 8, maxWidth: "infinity" })));
const sign = (s, when, bar) => VStack({ align: "leading", spacing: 4, padding: { horizontal: 8, vertical: 5 }, background: NIGHT },
  t(s.level ? (when ? when + ", nivel " : "Nivel ") + s.level : when || "Día libre", 13, "bold"), bar && s.level ? energy(s, 100) : null);
const medals = (list, font) => HStack({ spacing: 2 }, list.map(ok => Icon("medal", { font, style: "fill", color: ok ? SUN : "#FFFFFF59", label: ok ? "Medalla ganada" : "Medalla perdida" })));
const wonSign = (s, when) => HStack({ spacing: 6, padding: { horizontal: 8, vertical: 5 }, background: NIGHT }, t(when, 13, "bold"), s.medals.length ? medals(s.medals, 13) : null);
const scene = (s, W, H, size, late, when, bar) => ZStack({ align: "topLeading", width: W, height: H, background: NIGHT }, picture(s, size, W, H, late),
  ZStack({ align: "topLeading", padding: { top: 14, leading: 12 } }, s.medals ? wonSign(s, when) : sign(s, when, bar)));
const words = (s, o) => VStack({ align: "leading", spacing: 7, padding: { horizontal: 20, bottom: 14 }, maxWidth: "infinity", frameAlign: "leading", background: NIGHT, ...o }, t(s.title, 17, "bold", LEFT), t(s.medals ? s.sub : s.says && !s.detail ? s.says : [["boss", "fort"].includes(s.kind) ? "Contra " + s.name : s.date && s.name !== s.title ? "Con " + s.name : "", s.detail.replace(/^a (?=\d)/, "")].filter(Boolean).join(" · ") || "Boletus ronca, no molestar", 15, "regular", { color: SOFT, ...LEFT }));
// Los personajes van juntos en una sola imagen (tira): el iPhone baja 8 por carga y de una en una se quedaban dias en gris
const coming = (list, w) => { const all = w * list.length + 6 * (list.length - 1), row = kids => HStack({ spacing: 6, width: all, height: 90 }, kids); return !list.length ? null : ZStack({ align: "topLeading", height: 90, padding: { horizontal: 16 } },
  row(list.map(() => Rectangle({ fill: "#33285C", width: w, height: 90 }))),
  Image(PIC + ["tira", Math.round(all), ...list.map(s => s.gig ? "f_mate" : s.sprite)].join("."), { mode: "fill", media: true, width: all, height: 36, offset: { x: 0, y: 27 }, label: "Personajes de los próximos días" }),
  row(list.map(s => Link(WEB + "?dia=" + s.date, VStack({ spacing: 0, width: w, height: 90, padding: { vertical: 7 }, background: "#FFFFFF02", border: { color: HUE(s), width: 2 } },
    t(sayDay(s.d, ES, { weekday: "short" }), 13, "semibold", { height: 18 }), Spacer({ minLength: 0 }), t(s.level || "–", 15, "bold", { color: HUE(s), height: 19, label: s.level ? "Nivel " + s.level : s.party ? "Fiesta" : "Descanso" })))))); };

widget = {
  layout: 2,
  initialState: { days: null, last: null }, refreshMinutes: 30,
  async load(ctx) {
    const r = await fetch("https://reino.example.com/widget/plan.json?v=img");
    if (!r.ok) throw new Error("HTTP " + r.status + " for plan");
    const j = await r.json(); if (!Array.isArray(j.days)) throw new Error("bad plan");
ctx.state.days = j.days.filter(x => x && x.title && !isNaN(dayOf(x.date))).slice(0, 12).map(x => ({ date: x.date, kind: String(x.kind), level: +x.level || 0, title: String(x.title).slice(0, 40), detail: String(x.detail || "").slice(0, 40), sprite: String(x.sprite), name: String(x.name || "").slice(0, 20), scene: String(x.scene), me: String(x.me), says: String(x.says || "").slice(0, 34), party: !!x.party, gig: x.gig ? { scene: String(x.gig.scene), from: +x.gig.from * 1000, until: +x.gig.until * 1000 } : null }));
    const l = j.last, cut = (v, n) => String(v || "").slice(0, n);
    ctx.state.last = l && l.title && !isNaN(dayOf(l.date)) ? { date: l.date, kind: String(l.kind), level: +l.level || 0, title: cut(l.title, 40), sprite: String(l.sprite), name: cut(l.name, 20), scene: String(l.scene), me: String(l.me), km: cut(l.km, 5), time: cut(l.time, 8), pace: cut(l.pace, 6), medals: (Array.isArray(l.medals) ? l.medals : []).slice(0, 3).map(Boolean) } : null;
    delete ctx.state.art;   // los dibujos en pixeles de la version anterior
  },
  // A las 21:00 cae la noche y se asoma el nivel de manana; a medianoche ya es hoy
  timeline(ctx) { const d = new Date(ctx.now), at = (n, h) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n, h).getTime() + 1000; return [at(0, 6), at(0, 21), at(1, 0), at(1, 6), at(1, 21), at(2, 0), swapAt(ctx) + 1000, ...planOf(ctx).filter(x => x.gig).flatMap(x => [x.gig.from, ...[6, 4, 2, 0].map(h => x.gig.until - h * 3600000)].map(m => m + 1000))].filter((x, i, l) => x > ctx.now && l.indexOf(x) === i).sort((a, b) => a - b).slice(0, /^extra/.test(ctx.family) ? 1 : 2).map(x => ({ at: x, state: {} })); },
  render(ctx) {
    const f = ctx.family, W = ctx.width, H = ctx.height, gig = partyOf(ctx), won = gig ? null : result(ctx), late = !won && !gig && new Date(ctx.now).getHours() >= 21 && !planOf(ctx).some(x => x.gig && ctx.now < x.gig.from && x.gig.from - ctx.now < 7200000), day = dayOf(ctx.now, ctx.timeZone) + (late ? 1 : 0), plan = planOf(ctx), s = won || gig || plan.find(x => x.d === day) || (ctx.state.days ? NONE : WAIT);
    const root = { fullBleed: true, padding: 0, align: "topLeading", spacing: 0, containerBackground: { linear: [NIGHT, NIGHT] }, tint: SUN, color: PAPER, ...FULL }, when = won ? won.when : gig ? "La pista arde" : late ? "Mañana" : "Hoy", ahead = plan.filter(x => won ? x.d > won.d && x.d >= day : x.d > day), next = ahead.slice(0, 6), boss = ahead.find(x => x.kind === "boss");
const block = (w, h, low, size) => open(s, w, h, VStack({ spacing: 0, width: w, height: h }, scene(s, w, h - low, size, late, when, true), words(s, { height: low })));
    if (f === "small") return VStack(root, open(s, W, H, VStack({ spacing: 0, width: W, height: H }, scene(s, W, H - 48, "s", late, won ? won.when : gig ? "Fiesta" : late ? "Mañana" : "", false), VStack({ align: "leading", padding: { horizontal: 20 }, height: 48, background: NIGHT, ...LEFT }, Spacer({ minLength: 0 }), t(won ? won.brief : s.title, 15, "bold", { minScale: 0.87, ...LEFT }), Spacer({ minLength: 0 })))));
    if (f === "medium") return VStack(root, block(W, H, 66, "m"));
    if (f === "large") return VStack(root, block(W, H - 118, 66, "l"), Spacer({ minLength: 0 }), coming(next, (W - 62) / 6), Spacer({ minLength: 0 }));
    const half = f === "extraWide" ? W / 2 : W, foe = boss && open(boss, half, 140, scene(boss, half, 140, "f", false, sayDay(boss.d, ES, { weekday: "short", day: "numeric" }), true));
    if (f === "extraWide") return HStack({ ...root, align: "top" }, block(W / 2, H, 64, "w"), VStack({ spacing: 0, width: W / 2, height: H }, Spacer({ minLength: 0 }), t("Lo que viene", 17, "semibold"), Spacer({ minLength: 0 }), coming(next, (W / 2 - 62) / 6), Spacer({ minLength: 0 }), foe));
    return VStack(root, block(W, H - 118 - (boss ? 140 : 0), 64, boss ? "x" : "y"), Spacer({ minLength: 0 }), coming(next, (W - 62) / 6), Spacer({ minLength: 0 }), foe);
  },
  extraWide: ctx => widget.render(ctx),
  lockScreen: {
    circular: ctx => { const s = now(ctx); if (s.medals) return s.km ? VStack({ spacing: 0, ...FULL, frameAlign: "center" }, Text(s.km, { font: 20, weight: "bold", lineLimit: 1, minScale: 0.6 }), Text("km", { font: 13, lineLimit: 1 })) : Icon("check", { font: 28, weight: "bold", label: s.title + ", hecho" }); return s.level ? Gauge({ value: s.level, max: 10, valueLabel: String(s.level), label: "Nivel", style: "circularCapacity" }) : Icon(s.party ? "confetti" : s.d ? "bed" : "flag", { font: 28, style: "fill", label: s.title }); },
    rectangular: ctx => { const s = now(ctx); if (s.medals) return VStack({ align: "center", spacing: 0, ...FULL, frameAlign: "center" }, HStack({ spacing: 5 }, Text(s.when, { font: 15, weight: "semibold", lineLimit: 1 }), s.medals.length ? Text(s.medals.filter(Boolean).length + "/" + s.medals.length, { font: 15, lineLimit: 1, label: s.medals.filter(Boolean).length + " de " + s.medals.length + " medallas" }) : null, s.medals.length ? Icon("medal", { font: 14, style: "fill" }) : null), Text(s.head, { font: 15, lineLimit: 1, textAlign: "center", minScale: 0.8 }), Text(s.pace ? "a " + s.pace + "/km" : "Hecho", { font: 15, color: "secondary", lineLimit: 1, textAlign: "center" })); return VStack({ align: "center", spacing: 0, ...FULL, frameAlign: "center" }, Text(s.level ? "Nivel " + s.level + (s.kind === "boss" ? ", jefe" : "") : "Setaspeed", { font: 15, weight: "semibold", lineLimit: 1, textAlign: "center" }), Text(s.title, { font: 15, lineLimit: 1, textAlign: "center", minScale: 0.8 }), Text(["boss", "fort"].includes(s.kind) ? "Contra " + s.name : s.name === s.title ? "Boletus ronca" : "Con " + s.name, { font: 15, color: "secondary", lineLimit: 1, textAlign: "center", minScale: 0.8 })); },
    inline: ctx => { const s = now(ctx); return Text(s.medals ? (s.km ? "Hecho: " + s.km + " km a " + s.pace : "Hecho: " + s.title) : s.level ? "Nivel " + s.level + ", " + s.name : s.title, { lineLimit: 1 }); },
  },
};
// Resultado del ultimo entreno: se ve el dia en que se hace y cede el sitio a las 8:00 del siguiente dia del plan, sea entreno o descanso (a medianoche si dice "por la mañana").
const swapAt = ctx => { const l = ctx.state.last; if (!l) return 0; const n = planOf(ctx).find(x => x.d > dayOf(l.date)); if (!n) return ctx.now + 2 * DAY; const [y, m, d] = n.date.split("-").map(Number); return new Date(y, m - 1, d, /por la ma[nñ]ana/i.test(n.detail + n.title) ? 0 : 8).getTime(); };
const result = ctx => { const l = ctx.state.last; if (!l || ctx.now >= swapAt(ctx)) return null; const d = dayOf(l.date), ago = dayOf(ctx.now, ctx.timeZone) - d;
  return { ...l, d, detail: "", when: ago <= 0 ? "Hecho" : ago === 1 ? "Ayer" : sayDay(d, ES, { weekday: "long" }).replace(/^./, c => c.toUpperCase()), brief: l.km ? l.km + " km a " + l.pace : l.title, head: l.km ? l.km + " km en " + l.time : l.title, title: l.km ? l.km + " km en " + l.time : l.title, sub: l.pace ? l.pace + "/km · " + l.title : "Hecho, con " + l.name }; };
// La fiesta manda sobre todo lo demas mientras dura: de 20:00 con el entreno hecho, o 22:00, a 6:00, ventana del servidor (party.window). Segun avanza la noche, Boletus empeora
const ACTS = [["bo_fiesta", "Hoy manda la pista"], ["bo_mesa", "¡El calentamiento era esto!"], ["bo_conga", "Conga: 4 min/km sostenidos"], ["bo_farola", "Farola, tú sí que me entiendes"]];
const partyOf = ctx => { const s = planOf(ctx).find(x => x.gig && ctx.now >= x.gig.from && ctx.now < x.gig.until); if (!s) return; const h = (s.gig.until - ctx.now) / 3600000, [me, says] = ACTS[h > 6 ? 0 : h > 4 ? 1 : h > 2 ? 2 : 3];
  return { ...s, kind: "party", party: true, level: 0, title: "Modo fiesta", detail: "", sprite: "f_mate", name: "Verbena", scene: s.gig.scene, me, says }; };
const now = ctx => partyOf(ctx) || result(ctx) || planOf(ctx).find(x => x.d === dayOf(ctx.now, ctx.timeZone)) || (ctx.state.days ? NONE : WAIT);
