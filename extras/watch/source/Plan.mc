import Toybox.Application;
import Toybox.Background;
import Toybox.Lang;
import Toybox.Math;
import Toybox.Time;
import Toybox.Time.Gregorian;

// Lo que toca cada dia. Fila del plan: [fecha 20270105, personaje, decorado, tipo, castillo o ""]
module Plan {
    enum { EASY, BOSS, GYM, REST, FLY, WON, GIG }
    const HOUR = 3600;
    const MAX_ART = 6;
    var fresh as Boolean = true; // hay datos nuevos que pintar

    // Llegan 13 dias de una vez, asi que basta con preguntar a las 8:05, tras el reajuste de las 7:50, y a las 21:50, por si esa noche hay fiesta.
    // Cada 5 minutos (el minimo de Garmin) solo mientras falten dibujos o el plan entero
    function schedule() as Void {
        var q = Application.Storage.getValue("q");
        if (rows().size() == 0 || (q instanceof Array && q.size() > 0)) {
            Background.registerForTemporalEvent(new Time.Duration(300));
            return;
        }
        var soon = Time.now().add(new Time.Duration(600)), at = Time.today().add(new Time.Duration(8 * HOUR + 300));
        if (at.lessThan(soon)) {
            at = Time.today().add(new Time.Duration(21 * HOUR + 3000));
        }
        if (at.lessThan(soon)) {
            at = Time.today().add(new Time.Duration(32 * HOUR + 300));
        }
        Background.registerForTemporalEvent(at);
    }

    function today() as Number {
        var i = Gregorian.info(Time.now(), Time.FORMAT_SHORT);
        return i.year * 10000 + (i.month as Number) * 100 + i.day;
    }

    function rows() as Array {
        var p = Application.Storage.getValue("p");
        return p instanceof Array ? p as Array : [] as Array;
    }

    // La fila de hoy; sin datos, un dia suave con un companero al azar
    function row() as Array {
        var g = gig();
        return g != null ? g : day(today());
    }

    function day(t as Number) as Array {
        var all = rows();
        for (var i = 0; i < all.size(); i++) {
            var r = all[i] as Array;
            if ((r[0] as Number) == t) {
                return r;
            }
        }
        return [t, "", "camino_mar", EASY, ""];
    }

    // Noche de fiesta: [fecha, desde, hasta, decorado], en segundos y en la hora del servidor. Empieza a las 22:00, o al guardar el entreno pero nunca antes de las 20:00 (10 h antes de acabar)
    function gig() as Array? {
        var g = Application.Storage.getValue("g"), now = Time.now().value(), t = today();
        if (!(g instanceof Array)) {
            return null;
        }
        for (var i = 0; i < g.size(); i++) {
            var n = g[i] as Array;
            if (now < (n[2] as Number) && now >= (n[2] as Number) - 10 * HOUR && (now >= (n[1] as Number) || ((n[0] as Number) == t && done(day(t))))) {
                return [n[0], "f_mate", n[3], GIG, ""];
            }
        }
        return null;
    }

    function done(r as Array) as Boolean {
        var kind = r[3] as Number, d = Application.Storage.getValue("dn"), l = Application.Storage.getValue("ld");
        if (kind == REST || kind == FLY || kind == GIG) {
            return false;
        }
        if (d instanceof Number && d == (r[0] as Number)) {
            return true;
        }
        if (l instanceof Array && (l[0] as Number) == (r[0] as Number)) {
            var run = (l[1] as Number) == 1; // SPORT_RUNNING
            return kind == GYM ? !run : run;
        }
        return false;
    }

    function receive(data as Dictionary) as Void {
        var q = Application.Storage.getValue("q");
        if (data.hasKey("ns")) {
            Application.Storage.setValue("ns", data["ns"] as Number);
        }
        if (data.hasKey("retry")) { // sin movil o sin red: otra vez en una hora, y con el movil lejos ni enciende la radio
            Background.registerForTemporalEvent(new Time.Duration(HOUR));
            return;
        }
        fresh = true;
        if (data.hasKey("sport")) { // una hora despues el coach ya ha podido reajustar los dias siguientes
            Application.Storage.setValue("ld", [today(), data["sport"] as Number]);
            Background.registerForTemporalEvent(Time.now().add(new Time.Duration(HOUR)));
            return;
        }
        if (data.hasKey("p")) {
            save("p", data["p"] as Object);
            save("g", (data.hasKey("g") ? data["g"] : []) as Object);
            Application.Storage.setValue("dn", data["dn"] as Number);
            queue(data["p"] as Array);
        } else if (q instanceof Array && q.size() > 0) { // llego (o ya no existe) el primer dibujo de la cola
            var n = q[0] as String;
            if (data.hasKey("d")) {
                var al = Application.Storage.getValue("al");
                save("a_" + n, data);
                var list = (al instanceof Array ? al : []) as Array<String>;
                if (list.indexOf(n) < 0) {
                    list.add(n);
                }
                save("al", list);
            }
            save("q", (q as Array<String>).slice(1, null));
        }
        schedule();
    }

    function got(n as String) as Boolean {
        var al = Application.Storage.getValue("al");
        return al instanceof Array && (al as Array<String>).indexOf(n) >= 0;
    }

    function save(k as String, v as Object) as Void {
        Application.Storage.setValue(k, v as Application.PropertyValueType);
    }

    // Apunta los dibujos que el reloj no lleva dentro y borra los que ya no salen en el plan
    function queue(all as Array) as Void {
        var need = [] as Array<String>, q = [] as Array<String>, keep = [] as Array<String>, al = Application.Storage.getValue("al");
        var had = (al instanceof Array ? al : []) as Array<String>;
        for (var i = 0; i < all.size(); i++) {
            var r = all[i] as Array, n = r[1] as String, c = r[4] as String;
            var l = (r[3] as Number) == BOSS ? [n, n + "_ko"] : [n];
            if (!c.equals("")) {
                l.addAll([c, c + "_won"]);
            }
            for (var j = 0; j < l.size(); j++) {
                if (Assets.find(l[j]) == null && need.indexOf(l[j]) < 0 && need.size() < MAX_ART) {
                    need.add(l[j]);
                }
            }
        }
        for (var i = 0; i < had.size(); i++) {
            if (need.indexOf(had[i]) < 0) {
                Application.Storage.deleteValue("a_" + had[i]);
            } else {
                keep.add(had[i]);
            }
        }
        for (var i = 0; i < need.size(); i++) {
            if (keep.indexOf(need[i]) < 0) {
                q.add(need[i]);
            }
        }
        save("al", keep);
        save("q", q);
    }

    function any(l as Array<String>) as String {
        return l[Math.rand().abs() % l.size()];
    }
}
