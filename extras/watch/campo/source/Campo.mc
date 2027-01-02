import Toybox.Activity;
import Toybox.Attention;
import Toybox.Application;
import Toybox.Graphics;
import Toybox.Lang;
import Toybox.Math;
import Toybox.System;
import Toybox.Time;
import Toybox.Time.Gregorian;
import Toybox.WatchUi;

// La pantalla de entreno. Solo mira: no graba nada ni cambia el entreno
class Campo extends WatchUi.DataField {
    const CREMA = 0xFFF3D6;
    const GRIS = 0x9C93A8;
    const VERDE = 0x6FE07A;
    const ROJO = 0xFF6A4A;
    const AZUL = 0x5DB8FF;
    const ORO = 0xFFC93C;
    const VIDA = 0xFF5A4F;
    var _r = new Reglas();
    var _arte = new Arte();
    var _img = {}; // dibujos ya cargados en esta pantalla
    var _f = null;
    var _hr = 0;
    var _pace = 0;
    var _v = 0.0;
    var _dist = 0.0;
    var _time = 0;
    var _step = true; // hay que leer el paso actual
    var _next = null; // texto de lo que viene
    var _mate = "s_raccoon";
    var _boss = "s_boss_vo22";
    var _bg = "b_camino_mar";
    var _said = 0;
    var _garmin = false; // el paso lleva objetivo de Garmin, que ya vibra por su cuenta: aqui solo el cartel

    function initialize() {
        DataField.initialize();
        _said = Math.rand().abs() % 97;
        var i = Gregorian.info(Time.now(), Time.FORMAT_SHORT);
        var t = i.year * 10000 + i.month * 100 + i.day, p = Application.Storage.getValue("p");
        _mate = "s_" + _arte.MATES[t % _arte.MATES.size()];
        _boss = "s_" + _arte.BOSSES[t % _arte.BOSSES.size()];
        if (p instanceof Array) {
            for (var k = 0; k < p.size(); k++) {
                var r = p[k] as Array;
                if (r[0] == t) {
                    var who = "s_" + r[1];
                    if (_arte.find("b_" + r[2]) != null) {
                        _bg = "b_" + r[2];
                    }
                    if (r[3] == 1 && _arte.find(who) != null) {
                        _boss = who;
                    } else if (r[3] == 0 && _arte.find(who) != null) {
                        _mate = who;
                    }
                }
            }
        }
    }

    function onWorkoutStarted() as Void {
        _r = new Reglas();
        _step = true;
    }

    function onWorkoutStepComplete() as Void {
        say(_r.finish(_dist, _time, _hr));
        _step = true;
    }

    function onTimerReset() as Void {
        _r = new Reglas();
        _step = true;
    }

    // Lo que dice Garmin de un paso, en la forma que entiende Reglas
    function read(w) as Array? {
        if (w == null || w.step == null) {
            return null;
        }
        var s = w.step, block = s instanceof Activity.WorkoutIntervalStep, n = 0, type = null, lo = null, hi = null;
        if (block) {
            s = w.intensity == 1 || w.intensity == 4 ? s.restStep : s.activeStep;
        }
        if (s == null) {
            return null;
        }
        type = s.targetType;
        lo = s.targetValueLow;
        hi = s.targetValueHigh;
        if (w.notes instanceof String) { // "4 series" o "pulso 140-155", lo pone garmin_ops.py
            var h = w.notes.find("pulso ");
            if (h != null && w.notes.length() >= h + 13) {
                var a = w.notes.substring(h + 6, h + 9).toNumber(), b = w.notes.substring(h + 10, h + 13).toNumber();
                if (a != null && b != null) {
                    type = 1;
                    lo = a;
                    hi = b;
                }
            }
            var k = w.notes.find(" series");
            if (k != null && k > 0) {
                n = w.notes.substring(0, k).toNumber();
            }
        }
        return [w.intensity, s.durationType, s.durationValue, type, lo, hi, block || (n != null && n > 0), n == null ? 0 : n, s.targetType != 2];
    }

    function compute(info as Activity.Info) as Void {
        _hr = info.currentHeartRate == null ? 0 : info.currentHeartRate;
        _dist = info.elapsedDistance == null ? 0.0 : info.elapsedDistance;
        _time = info.timerTime == null ? 0 : (info.timerTime / 1000).toNumber();
        var v = info.currentSpeed == null ? 0.0 : info.currentSpeed;
        _v = _v == 0.0 || v == 0.0 ? v : _v * 0.7 + v * 0.3;
        _pace = _v < 1.2 ? 0 : Math.round(1000.0 / _v).toNumber();
        if (_step) {
            _step = false;
            var now = read(Activity.getCurrentWorkoutStep()), after = read(Activity.getNextWorkoutStep());
            if (now != null && !now[6] && now[0] != 2 && now[0] != 3 && after != null && (after[0] == 1 || after[0] == 4)) { // una serie se reconoce tambien porque detras viene descanso
                now[6] = true;
            }
            _garmin = now != null && now[8];
            _r.begin(now, _dist, _time);
            _next = after == null ? null : tell(after);
            _img = {};
        }
        if (info.timerState == Activity.TIMER_STATE_ON) {
            say(_r.tick(_hr, _pace, info.elapsedDistance, info.altitude));
        }
    }

    function say(k as String?) as Void {
        if (k == null) {
            return;
        }
        _said += 1;
        var l = _arte.frases(k), r = _r, lim = span(r), top = "", sub = "", c = ROJO, soft = false;
        if (k.equals("rapido") || k.equals("rapido_otra_vez")) {
            top = r._pulso ? "PULSO A " + _hr : "VAS A " + clock(_pace);
            sub = k.equals("rapido") ? "baja a " + lim : "camina 1 minuto";
        } else if (k.equals("lento")) {
            top = "VAS A " + clock(_pace);
            sub = "sube a " + lim;
            c = AZUL;
        } else if (k.equals("obedece")) {
            top = "PULSO A " + _hr;
            sub = "sigue así";
            c = VERDE;
            soft = true;
        } else {
            top = "SERIE " + r._rep + ": " + clock(r._mean);
            sub = k.equals("ganado") ? r._hits + " de " + r._total + " clavadas" : (r._total > r._rep ? (r._total - r._rep == 1 ? "queda 1 serie" : "quedan " + (r._total - r._rep) + " series") : "sigue así");
            c = ORO;
            soft = true; // al acabar un paso Garmin ya vibra
        }
        showAlert(new Cartel(k, top, l[_said % l.size()], sub, c, r._pulso, _arte.find(_boss), _arte.find(_boss + "_ko"), r._total - r._hits, r._total));
        if (!soft && !_garmin && Attention has :vibrate) {
            Attention.vibrate([new Attention.VibeProfile(60, 250)]);
        }
    }

    function clock(s as Number) as String {
        return s <= 0 ? "-:--" : (s / 60).toNumber() + ":" + (s % 60).format("%02d");
    }

    function span(r) as String {
        return r._pulso ? r._lo + "-" + r._hi : clock(r._hi) + "-" + clock(r._lo);
    }

    // "1 km a 4:05-4:12"
    function tell(s as Array) as String {
        var q = new Reglas();
        q._first = false;
        q.begin(s, 0.0, 0);
        var t = q._meters >= 1000 ? (q._meters / 1000).format(q._meters.toNumber() % 1000 == 0 ? "%d" : "%.1f") + " km" : (q._meters > 0 ? q._meters.format("%d") + " m" : (q._secs > 0 ? clock(q._secs.toNumber()) : "a tu aire"));
        if (q._mode == 5) {
            return t + (s[0] == 3 ? " para soltar" : " suave");
        }
        return q._hi > 0 ? t + " a " + span(q) : t;
    }

    function pic(dc, id, cx as Number, base as Number) as Void {
        if (id == null) {
            return;
        }
        if (!_img.hasKey(id)) {
            _img.put(id, WatchUi.loadResource(id));
        }
        var b = _img.get(id);
        dc.drawBitmap(cx - (b.getWidth() / 2).toNumber(), base - b.getHeight(), b);
    }

    function put(dc, x as Number, y as Number, k as Number, t as String, c as Number) as Void {
        dc.setColor(c, -1);
        dc.drawText(x, y, _f[k], t, 5);
    }

    function heart(dc, x as Number, y as Number, c as Number) as Void {
        dc.setColor(c, -1);
        dc.fillCircle(x - 5, y - 3, 6);
        dc.fillCircle(x + 5, y - 3, 6);
        dc.fillPolygon([[x - 11, y], [x + 11, y], [x, y + 12]]);
    }

    function ring(dc, p as Float, c as Number) as Void {
        dc.setPenWidth(10);
        dc.setColor(0x26243A, -1);
        dc.drawCircle(227, 227, 217);
        if (p > 0.004) {
            dc.setColor(c, -1);
            if (p >= 0.998) {
                dc.drawCircle(227, 227, 217);
            } else {
                var e = 90.0 - 360.0 * p;
                dc.drawArc(227, 227, 217, 1, 90, e < 0 ? e + 360 : e);
            }
        }
    }

    function gauge(dc, y as Number, x0 as Number, x1 as Number) as Void {
        var w = x1 - x0, a = x0 + (w * 0.36).toNumber(), b = x0 + (w * 0.64).toNumber(), x = x0 + (w * _r.needle(_hr, _pace)).toNumber();
        dc.setColor(0x24506F, -1);
        dc.fillRectangle(x0, y, a - 4 - x0, 13);
        dc.setColor(VERDE, -1);
        dc.fillRectangle(a, y, b - a, 13);
        dc.setColor(0x8A3526, -1);
        dc.fillRectangle(b + 4, y, x1 - b - 4, 13);
        put(dc, a, y + 28, 5, _r._pulso ? _r._lo + "" : clock(_r._lo), GRIS);
        put(dc, b, y + 28, 5, _r._pulso ? _r._hi + "" : clock(_r._hi), GRIS);
        dc.setColor(CREMA, -1);
        dc.fillPolygon([[x - 7, y - 6], [x + 7, y - 6], [x, y + 5]]);
        pic(dc, Rez.Drawables.gorro, x, y - 5);
    }

    function life(dc, cx as Number, y as Number, w as Number) as Void {
        var n = _r._total, x = cx - ((n * (w + 4) - 4) / 2).toNumber();
        for (var k = 0; k < n; k++) {
            dc.setColor(k < n - _r._hits ? VIDA : 0x3A2A38, -1);
            dc.fillRectangle(x + k * (w + 4), y, w, 10);
        }
    }

    function onUpdate(dc as Dc) as Void {
        if (_f == null) {
            _f = [WatchUi.loadResource(Rez.Fonts.num), WatchUi.loadResource(Rez.Fonts.med), WatchUi.loadResource(Rez.Fonts.dat), WatchUi.loadResource(Rez.Fonts.gri), WatchUi.loadResource(Rez.Fonts.txt), WatchUi.loadResource(Rez.Fonts.min)];
        }
        dc.setColor(CREMA, 0);
        dc.clear();
        dc.setAntiAlias(true);
        if (dc.getHeight() < 400) { // si la ponen en un hueco pequeño
            small(dc);
            return;
        }
        var m = _r._mode;
        if (m == 2) {
            rep(dc);
        } else if (m == 3) {
            rest(dc);
        } else {
            run(dc, m);
        }
    }

    function small(dc) as Void {
        var w = dc.getWidth(), h = dc.getHeight(), x = (w / 2).toNumber(), y = (h / 2).toNumber(), z = _r._zona, c = z == 1 ? ROJO : (z == -1 ? AZUL : CREMA);
        put(dc, x, h > 150 && _r._hi > 0 ? y - 44 : y, h > 90 ? 1 : 2, _r._mode == 2 || _r._mode == 4 ? clock(_pace) : (_hr > 0 ? _hr + "" : "--"), c);
        if (h > 150 && w > 300 && _r._hi > 0) {
            gauge(dc, y + 32, x - 110, x + 110);
        }
    }

    function run(dc, m as Number) as Void {
        var z = _r._zona, aim = _r._hi > 0, c = z == 1 ? ROJO : (z == -1 ? AZUL : VERDE), up = _r._pulso && z == 1 && _r.excused(_hr), s = up ? (_r._sube ? "CUESTA: CORTITO" : "YA BAJA, CALMA") : z == 1 ? "¡AFLOJA!" : (z == -1 ? "¿PASEANDO?" : (m == 1 ? "RODAJE SUAVE" : (m == 4 ? "A RITMO" : (m == 5 ? (_r._rep > 0 ? "A SOLTAR" : "CALENTANDO") : "A CORRER")))), big = m == 4;
        if (up) {
            c = ORO;
            z = 0;
        }
        var id = _arte.find(_bg);
        if (id != null) {
            if (!_img.hasKey(id)) {
                _img.put(id, WatchUi.loadResource(id));
            }
            var t = new Graphics.AffineTransform();
            t.scale(2.0, 2.0);
            dc.drawBitmap2(0, 292, _img.get(id), { :transform => t, :filterMode => 0 });
        }
        ring(dc, _r.part(_dist, _time), c);
        put(dc, 227, 42, 4, s, c);
        if (big) {
            put(dc, 166, 104, 0, clock(_pace), z == 0 ? CREMA : c);
            heart(dc, 338, 72, VIDA);
            put(dc, 338, 118, 1, _hr > 0 ? _hr + "" : "--", CREMA);
        } else {
            heart(dc, 92, 102, z == 1 ? ROJO : VIDA);
            put(dc, 188, 104, 0, _hr > 0 ? _hr + "" : "--", z == 0 ? CREMA : c);
            put(dc, 338, 74, 5, "min/km", GRIS);
            put(dc, 338, 116, 1, clock(_pace), CREMA);
        }
        if (aim) {
            gauge(dc, 192, 88, 366);
        } else if (_next != null) {
            put(dc, 227, 186, 5, "luego", GRIS);
            put(dc, 227, 212, 4, _next, ORO);
        }
        put(dc, 92, 246, 5, "km", GRIS);
        put(dc, 227, 246, 5, "tiempo", GRIS);
        put(dc, 362, 246, 5, "media", GRIS);
        put(dc, 92, 274, 2, (_dist / 1000.0).format("%.2f"), CREMA);
        put(dc, 227, 274, 2, _time >= 3600 ? (_time / 3600).toNumber() + ":" + ((_time % 3600) / 60).toNumber().format("%02d") + ":" + (_time % 60).format("%02d") : clock(_time), CREMA);
        put(dc, 362, 274, 2, clock(_dist > 50 ? Math.round(_time * 1000.0 / _dist).toNumber() : 0), CREMA);
        if (z == 1) {
            pic(dc, Rez.Drawables.m_enfado, 156, 422);
            pic(dc, Rez.Drawables.m_jadea, 292, 424);
        } else if (z == -1) {
            pic(dc, Rez.Drawables.m_ceja, 160, 420);
            pic(dc, Rez.Drawables.m_cafe, 284, 424);
        } else {
            pic(dc, _time % 2 == 0 ? Rez.Drawables.m_run1 : Rez.Drawables.m_run3, 186, 424);
            pic(dc, _arte.find(_mate), 290, 418);
        }
    }

    function rep(dc) as Void {
        var z = _r._zona, tiny = _r.tiny(), c = z == 1 ? ROJO : (z == -1 ? AZUL : CREMA);
        ring(dc, _r.part(_dist, _time), VIDA);
        put(dc, 227, 42, 4, (tiny ? "RECTA " : "SERIE ") + _r._rep + (_r._total >= _r._rep ? " DE " + _r._total : ""), ORO);
        put(dc, 166, 104, 0, clock(_pace), c);
        heart(dc, 338, 72, VIDA);
        put(dc, 338, 118, 1, _hr > 0 ? _hr + "" : "--", CREMA);
        if (_r._hi > 0) {
            gauge(dc, 192, 88, 366);
        }
        left(dc, 140, 290);
        pic(dc, _arte.find(_boss), 300, 410);
        if (!tiny) {
            life(dc, 300, 262, _r._total > 6 ? 10 : 18);
        }
    }

    // Lo que queda del paso
    function left(dc, x as Number, y as Number) as Void {
        if (_r._meters > 0) {
            var d = (_r._meters - _dist + _r._d0).toNumber();
            put(dc, x, y, 1, (d < 0 ? 0 : d) + "", CREMA);
            put(dc, x, y + 44, 4, "metros", GRIS);
        } else if (_r._secs > 0) {
            var t = (_r._secs - _time + _r._t0).toNumber();
            put(dc, x, y, 1, t <= 0 ? "0:00" : clock(t), CREMA);
            put(dc, x, y + 44, 4, "quedan", GRIS);
        }
    }

    function rest(dc) as Void {
        var t = (_r._secs - _time + _r._t0).toNumber(), drop = _r._top - _hr;
        ring(dc, _r._secs > 0 || _r._meters > 0 ? 1.0 - _r.part(_dist, _time) : 0.0, AZUL);
        put(dc, 227, 42, 4, "RECUPERA", AZUL);
        put(dc, 160, 106, 0, _r._secs > 0 ? (t <= 0 ? "0:00" : clock(t)) : clock(_time - _r._t0), CREMA);
        heart(dc, drop > 0 && _hr > 0 ? 304 : 338, 72, VERDE);
        if (drop > 0 && _hr > 0) {
            put(dc, 348, 72, 4, "-" + drop, VERDE);
        }
        put(dc, 338, 118, 1, _hr > 0 ? _hr + "" : "--", CREMA);
        if (_next != null) {
            dc.setColor(0x1D1A30, -1);
            dc.fillRoundedRectangle(72, 168, 310, 70, 10);
            put(dc, 227, 186, 5, "luego", GRIS);
            put(dc, 227, 215, 4, _next, ORO);
        }
        if (_r._mean > 0) {
            put(dc, 227, 262, 5, "serie " + _r._rep + " en " + clock(_r._mean) + (_r._nailed ? ", clavada" : ""), _r._nailed ? VERDE : CREMA);
        }
        pic(dc, Rez.Drawables.m_cafe, 158, 420);
        pic(dc, _arte.find(_boss), 288, 420);
        life(dc, 288, 282, _r._total > 6 ? 9 : 14);
    }
}

// Cartel de unos segundos. Garmin lo quita solo
class Cartel extends WatchUi.DataFieldAlert {
    var _a;

    function initialize(k, top, big, sub, c, hr, boss, ko, hp, n) {
        DataFieldAlert.initialize();
        _a = [k, top, big, sub, c, hr, boss, ko, hp, n];
    }

    function pic(dc, id, cx as Number, base as Number) as Void {
        if (id != null) {
            var b = WatchUi.loadResource(id);
            dc.drawBitmap(cx - (b.getWidth() / 2).toNumber(), base - b.getHeight(), b);
        }
    }

    function onUpdate(dc as Dc) as Void {
        var k = _a[0], c = _a[4], dark = c == 0x5DB8FF ? 0x10263A : (c == 0x6FE07A ? 0x10301A : (c == 0xFFC93C ? 0x3A2C08 : 0x3A140E));
        var txt = WatchUi.loadResource(Rez.Fonts.txt);
        dc.setColor(c, 0);
        dc.clear();
        dc.setAntiAlias(true);
        dc.setColor(dark, -1);
        for (var i = 0; i < 24; i++) {
            var p = Math.toRadians(i * 15), q = Math.toRadians(i * 15 + 7.5);
            dc.fillPolygon([[227, 260], [227 + 420 * Math.cos(p), 260 + 420 * Math.sin(p)], [227 + 420 * Math.cos(q), 260 + 420 * Math.sin(q)]]);
        }
        dc.setColor(c, -1);
        dc.setPenWidth(10);
        dc.drawCircle(227, 227, 217);
        dc.drawText(227, 104, WatchUi.loadResource(Rez.Fonts.gri), _a[2], 5);
        dc.setColor(0xFFF3D6, -1);
        dc.drawText(227, 54, txt, _a[1], 5);
        if (k.equals("clavada")) {
            pic(dc, Rez.Drawables.g_win, 150, 336);
            pic(dc, _a[6], 304, 330);
            for (var i = 0; i < _a[9]; i++) {
                dc.setColor(i < _a[8] ? 0xFF5A4F : 0x3A2A38, -1);
                dc.fillRectangle(304 - _a[9] * 8 + i * 16, 184, 13, 10);
            }
        } else if (k.equals("ganado")) {
            pic(dc, Rez.Drawables.g_copa, 190, 336);
            pic(dc, _a[7], 318, 336);
            pic(dc, Rez.Drawables.medal, 332, 262);
        } else if (k.equals("obedece")) {
            pic(dc, Rez.Drawables.g_aplaude, 150, 336);
            pic(dc, Rez.Drawables.g_win, 312, 336);
        } else if (k.equals("lento")) {
            pic(dc, Rez.Drawables.g_ceja, 150, 336);
            pic(dc, Rez.Drawables.g_cafe, 312, 336);
        } else if (k.equals("rapido_otra_vez")) {
            pic(dc, Rez.Drawables.g_palma, 150, 336);
            pic(dc, Rez.Drawables.g_jadea, 312, 336);
        } else if (_a[5]) {
            pic(dc, Rez.Drawables.g_enfado, 150, 336);
            pic(dc, Rez.Drawables.g_jadea, 312, 336);
        } else {
            pic(dc, Rez.Drawables.g_patada, 150, 336);
            pic(dc, Rez.Drawables.g_rojo, 312, 336);
        }
        var w = dc.getTextWidthInPixels(_a[3], txt) + 32;
        dc.setColor(0, -1);
        dc.fillRoundedRectangle(227 - (w / 2).toNumber(), 346, w, 40, 12);
        dc.setColor(c, -1);
        dc.setPenWidth(2);
        dc.drawRoundedRectangle(227 - (w / 2).toNumber(), 346, w, 40, 12);
        dc.setColor(0xFFF3D6, -1);
        dc.drawText(227, 366, txt, _a[3], 5);
    }
}
