"""Que comer antes, durante y despues de cada entreno. Solo reglas, 0 tokens: la ficha del dia las pinta tal cual.
Comida normal, sin gramos por kilo (no hay peso registrado), sin dieta ni deficit. Base y enlaces: skills/running-coach/references/knowledge/fueling.md"""
from datetime import date, timedelta

HARD = ("threshold", "vo2max", "race_pace")
DAY = ("test", "race")
RUN = ("easy", "aerobic", "long", *HARD, *DAY)
HOT = 24  # sensacion media de tus ultimas carreras


# Platos que rotan por fecha para no leer siempre lo mismo
FULL = [("plato", "arroz con pollo y verduras"), ("pasta", "pasta con atún y tomate"), ("bocadillo", "un buen bocadillo de tortilla y fruta"), ("plato", "arroz con huevo y verduras"), ("pasta", "pasta con carne picada")]
SNACK = [("yogur", "un yogur con fruta y avena"), ("tostada", "una tostada con plátano"), ("bocadillo", "medio bocadillo"), ("huevos", "unos huevos con pan")]
PROT = [("huevos", "tres huevos y un yogur"), ("plato", "un filete de pollo con arroz"), ("yogur", "un cuenco grande de yogur griego con fruta"), ("bocadillo", "un bocadillo de atún")]


def _b(img, head, text):
    return {"img": img, "head": head, "text": text}


def advise(kind, minutes, hot=False, morning=False, double=False, tomorrow=None, flight=False, n=0):
    """{scene, pre, mid, post}; en descanso solo {scene, day} y solo si hay algo que decir."""
    m = minutes or 0
    full, snack, prot = FULL[n % len(FULL)], SNACK[n % len(SNACK)], PROT[n % len(PROT)]
    eve = {"test": "Mañana hay test", "race": "Mañana compites", "long": "Mañana toca tirada"}.get(tomorrow) or ("Mañana hay series" if tomorrow in HARD else None)
    if kind == "rest":
        if flight:
            return {"scene": "cocina", "day": _b("agua", "Agua a mano y comida de verdad", "Bebe a sorbos durante el vuelo y llévate un bocadillo o fruta. Al llegar, come a la hora de allí.")}
        if not eve:
            return None
        if tomorrow in DAY:
            return {"scene": "cocina", "day": _b("pasta", eve, "Cena pronto y algo que ya conozcas: pasta, arroz o patata con algo de proteína. Sin atracón y sin estrenar nada.")}
        return {"scene": "cocina", "day": _b("pasta", eve, "Que no falten arroz, pasta, patata o pan en la cena. Con un plato normal basta.")}

    if kind in ("gym_upper", "gym_lower"):
        pre = _b("platano", "Algo ligero si tienes hambre", "Un plátano o un yogur una hora antes. Si has comido hace menos de tres o cuatro horas, vas servido.")
        mid = _b("agua", "Agua y ya", "Unos sorbos entre series.")
        post = _b(prot[0], "Una ración de proteína", f"En la siguiente comida, sin prisa. Busca entre 20 y 40 g: {prot[1]}, por ejemplo.")
    elif kind in DAY:
        pre = _b("tostada", "Lo de siempre, 2 o 3 horas antes", "Tostadas con plátano y miel, o arroz blanco. Poca fibra y poca grasa para que el estómago no dé guerra. Hoy no se estrena nada.")
        mid = _b("agua", "Nada, a correr", "En una distancia así no necesitas geles. Un sorbo antes de salir y listo.") if m <= 75 else _b("gel", "Hidratos desde el principio", "Entre 30 y 60 g por hora, con algo que ya hayas probado entrenando.")
        post = _b("plato", "Date un homenaje", "Primero agua y algo de picar. Después, un plato con hidratos y proteína. Lo has sudado.")
    elif kind in HARD:
        pre = _b("tostada", "Llega con el depósito lleno", "Comida con arroz, pasta o pan 2 o 3 horas antes, con poca fibra y poca grasa. Si han pasado más de tres, un plátano una hora antes.")
        mid = _b("agua", "Sorbos entre series", "Agua si te apetece. Para esta duración no hacen falta geles.") if m < 75 else _b("sales", "Bebida con hidratos", "Da sorbos en los descansos: pasas de la hora y cuarto y vas fuerte.")
        post = _b(full[0], "Hidratos y proteína", f"Un plato completo en las dos horas siguientes. Hoy te propongo {full[1]}.")
    elif m >= 90:
        pre = _b("tostada", "Desayuno o comida en serio", "2 o 3 horas antes: tostadas, avena o arroz, con poca fibra y poca grasa. Si sales muy temprano, al menos un plátano y una tostada.")
        mid = _b("gel", "De 30 a 60 g de hidratos por hora", "Empieza hacia la media hora. Un gel o un plátano rondan los 25 g. Lleva también agua.")
        post = _b(full[0], "Repón sin esperar demasiado", f"Hidratos y proteína en una o dos horas, por ejemplo {full[1]}. Y bebe hasta que se te pase la sed.")
    elif m >= 60:
        pre = _b("platano", "Algo de hidratos antes", "Un plátano o una tostada con miel una hora antes. Si comiste hace 2 o 3 horas, no hace falta más.")
        mid = _b("agua", "Con agua te sobra", "Para esta duración no necesitas comer. Si vas justo de energía, unos sorbos de bebida con hidratos ayudan.")
        post = _b(full[0], "Un plato completo", f"Hidratos y proteína en la siguiente comida, por ejemplo {full[1]}.")
    else:
        pre = _b("platano", "Nada especial", "Con tu comida normal te llega. Si han pasado más de cuatro horas, un plátano.")
        mid = _b("agua", "Nada", "Es un rodaje corto: ni geles ni bebidas.")
        post = _b(snack[0], "Tu siguiente comida", f"Come normal. Si falta un rato, {snack[1]} va bien." if not snack[1].startswith("unos") else f"Come normal. Si falta un rato, {snack[1]} van bien.")

    if morning:
        if kind in HARD or kind in DAY or m >= 60:
            pre = {**pre, "text": "Vas por la mañana: no salgas en ayunas. " + ("Madruga para desayunar 2 o 3 horas antes: tostadas con plátano y miel, sin estrenar nada." if kind in DAY else "Un plátano o una tostada con miel 45 a 60 minutos antes, y el desayuno de verdad al volver.")}
        elif kind in RUN:
            pre = {**pre, "text": "Vas por la mañana. Puedes salir sin desayunar si te sienta bien. Si te notas flojo, medio plátano antes."}
    if kind in HARD or kind in DAY:
        pre = {**pre, "coffee": "Un café una hora antes puede ayudar, si ya sueles tomarlo. " + ("Por la mañana no molesta." if morning else "Por la tarde, mejor sáltatelo: te puede quitar sueño.")}
    if hot and kind in RUN:
        mid = {**mid, "img": "sales" if m >= 60 else "agua", "text": mid["text"] + " Viene haciendo calor: sal bien bebido" + (" y lleva bebida con sales." if m >= 60 else ".")}
    extra = []
    if double:
        extra.append("Hoy tienes dos sesiones: come algo con hidratos entre una y otra.")
    if eve:
        extra.append(f"{eve}: que la cena lleve arroz, pasta, patata o pan." if tomorrow not in DAY else f"{eve}: cena pronto y algo conocido.")
    if extra:
        post = {**post, "text": post["text"] + " " + " ".join(extra)}
    scene = "avituallamiento" if kind in RUN and (m >= 60 or kind in HARD + DAY) else "cocina"
    return {"scene": scene, "pre": pre, "mid": mid, "post": post}


def _hot(c):
    v = [x[0] for x in c.execute("SELECT w.feels FROM run_weather w JOIN activities a ON a.activity_id=w.activity_id WHERE w.feels IS NOT NULL AND a.date>=? ORDER BY a.date DESC LIMIT 4",
                                 ((date.today() - timedelta(days=14)).isoformat(),))]
    return len(v) >= 2 and sum(v) / len(v) >= HOT


def attach(c, r, d):
    """Solo de hoy en adelante: lo que se comio ayer ya da igual. En fiesta y resaca mandan sus propios textos."""
    if r["date"] < date.today().isoformat() or r["status"] == "skipped" or d.get("party") or d.get("hangover"):
        return d
    nxt = (date.fromisoformat(r["date"]) + timedelta(days=1)).isoformat()
    rows = c.execute("SELECT id,date,kind FROM plan_sessions WHERE date IN (?,?) AND status!='skipped' AND kind!='rest'", (r["date"], nxt)).fetchall()
    tom = [x["kind"] for x in rows if x["date"] == nxt]
    order = (*DAY, *HARD, "long")
    text = f"{r['title']} {r['description'] or ''}".lower()
    f = advise(r["kind"], r["min_target"], hot=_hot(c), morning="por la ma" in text, double=any(x["date"] == r["date"] and x["id"] != r["id"] for x in rows),
               tomorrow=next((k for k in order if k in tom), None), flight=r["title"].startswith("Vuelo"), n=date.fromisoformat(r["date"]).toordinal())
    if f:
        d["food"] = f
    return d
