import Toybox.Graphics;
import Toybox.Lang;
import Toybox.Math;
import Toybox.System;
import Toybox.Time;
import Toybox.Time.Gregorian;
import Toybox.WatchUi;
import Toybox.Weather;

// La escena se compone una vez por minuto o por gesto en _buf; cada segundo solo se copia y se pinta el aro
class ReinoView extends WatchUi.WatchFace {
    const CREAM = 0xFFF3D6;
    const NAVY = 0x12122C;
    const RING = [0xFF5A4F, 0x35D6F0, 0xFF9A3C, 0xA98BFF, 0x5DB8FF, 0xFFC93C, 0xFF4FA3] as Array<Number>; // por tipo; dorado = hecho
    const NEON = [0xFF4FA3, 0xFFD84A, 0x4FD8FF, 0x7FE36A, 0xB98BFF, 0xFF9A3C] as Array<Number>; // fiesta: un color cada 10 segundos
    const DAYS = ["DOM", "LUN", "MAR", "MIÉ", "JUE", "VIE", "SÁB"] as Array<String>;
    private var _hora as FontType?;
    private var _hueca as FontType?;
    private var _mini as FontType?;
    private var _horaB as FontType?;
    private var _miniB as FontType?;
    private var _aod as BitmapReference?;
    private var _aod2 as BitmapReference?;
    private var _buf as BufferedBitmapReference?;
    private var _awake as Boolean = true;
    private var _shown as Boolean = false; // vuelta de una notificacion o un menu: esa pose ya es nueva
    private var _pose as String = "";
    private var _last as String = "";
    private var _x2 as AffineTransform = new Graphics.AffineTransform();
    private var _dummy as Number = 0;
    private var _stamp as Number = -1;
    private var _ring as Number = 0;
    private var _row as Array = [0, "", "", 0, ""];
    private var _done as Boolean = false;
    private var _net as Dictionary<String, NetArt> = {};

    function initialize() {
        WatchFace.initialize();
        _dummy = Math.rand().abs();
        _x2.scale(2.0, 2.0);
    }

    function onLayout(dc as Dc) as Void {
        _hora = WatchUi.loadResource(Rez.Fonts.hora) as FontType;
        _hueca = WatchUi.loadResource(Rez.Fonts.hueca) as FontType;
        _mini = WatchUi.loadResource(Rez.Fonts.mini) as FontType;
        _horaB = WatchUi.loadResource(Rez.Fonts.hora_b) as FontType;
        _miniB = WatchUi.loadResource(Rez.Fonts.mini_b) as FontType;
        _aod = WatchUi.loadResource(Rez.Drawables.p_aod) as BitmapReference;
    }

    function onShow() as Void {
        _stamp = -1;
        _pose = "";
        _shown = true;
    }

    // Subes la muneca: otra pose de Boletus y, si falta el dibujo del dia, otro jefe al azar
    function onExitSleep() as Void {
        _awake = true;
        if (!_shown) {
            _pose = "";
            _dummy = Math.rand().abs();
            _stamp = -1;
        }
        _shown = false;
        WatchUi.requestUpdate();
    }

    function onEnterSleep() as Void {
        _awake = false;
        _shown = false;
        WatchUi.requestUpdate();
    }

    function onUpdate(dc as Dc) as Void {
        var t = System.getClockTime();
        Night.look(t);
        // Garmin avisa tarde al volver de una notificacion (aun no ha llamado a onExitSleep): manda como este la pantalla de verdad.
        // La version oscura es solo para la pantalla siempre encendida; apagada no se dibuja nada
        if (!_awake) {
            var mode = System.getDisplayMode();
            if (mode != System.DISPLAY_MODE_HIGH_POWER) {
                _buf = null; // 400 KB que no hacen falta con la muneca bajada: al subirla se compone otra escena
                _shown = false;
                if (mode == System.DISPLAY_MODE_LOW_POWER) {
                    drawAsleep(dc, t);
                }
                return;
            }
        }
        var min = t.hour * 60 + t.min, bmp = _buf != null ? (_buf as BufferedBitmapReference).get() : null;
        if (stepArt() || min != _stamp || Plan.fresh || bmp == null) {
            if (min != _stamp || Plan.fresh) {
                var old = _row[0], was = _row[3];
                _row = Plan.row();
                _done = Plan.done(_row);
                _stamp = min;
                if (was != _row[3]) {
                    _pose = "";
                }
                if (Plan.fresh || old != _row[0]) {
                    _net = {};
                }
                Plan.fresh = false;
            }
            if (bmp == null) {
                try {
                    _buf = Graphics.createBufferedBitmap({ :width => dc.getWidth(), :height => dc.getHeight() });
                    bmp = (_buf as BufferedBitmapReference).get();
                } catch (e instanceof Graphics.OutOfGraphicsMemoryException) {
                    _buf = null;
                }
            }
            compose(bmp != null ? (bmp as BufferedBitmap).getDc() : dc, _row, _done, t); // sin memoria se pinta directo
        }
        if (bmp != null) {
            dc.drawBitmap(0, 0, bmp as BufferedBitmap);
        }
        drawRing(dc, t.sec);
    }

    private function drawRing(dc as Dc, sec as Number) as Void {
        var c = dc.getWidth() / 2, r = c - 7, a = Math.toRadians(sec * 6 - 90);
        dc.setAntiAlias(true);
        dc.setColor(_ring, Graphics.COLOR_TRANSPARENT);
        dc.setPenWidth(9);
        if (_row[3] == Plan.GIG) {
            for (var i = 0; i * 10 < sec; i++) {
                var end = sec < i * 10 + 10 ? sec : i * 10 + 10;
                dc.setColor(NEON[i], Graphics.COLOR_TRANSPARENT);
                dc.drawArc(c, c, r, Graphics.ARC_CLOCKWISE, (450 - i * 60) % 360, (450 - end * 6) % 360);
            }
        } else if (sec > 0) {
            dc.drawArc(c, c, r, Graphics.ARC_CLOCKWISE, 90, (450 - sec * 6) % 360);
        }
        dc.setColor(CREAM, Graphics.COLOR_TRANSPARENT);
        dc.fillCircle(c + r * Math.cos(a), c + r * Math.sin(a), 7);
    }

    private function compose(dc as Dc, row as Array, done as Boolean, t as System.ClockTime) as Void {
        var kind = row[3] as Number, mate = row[1] as String, castle = row[4] as String, bg = Assets.find("b_" + (castle.equals("") ? row[2] as String : "camino_ciudad"));
        var boss = kind == Plan.BOSS, base = 384, cx = 318, bw = 148, bh = 150;
        _ring = RING[done ? Plan.WON : kind];
        if (_pose.equals("") || done != (Assets.POSES[Plan.WON].indexOf(_pose) >= 0)) {
            _pose = pick(Assets.POSES[done ? Plan.WON : kind]);
        }
        if (bg == null) {
            bg = Assets.find(boss ? "b_boss_arena" : "b_camino_mar");
        }
        dc.drawBitmap2(0, 0, WatchUi.loadResource(bg as ResourceId) as BitmapReference, { :transform => _x2, :filterMode => Graphics.FILTER_MODE_POINT });
        if (!castle.equals("")) {
            art(dc, castle + (done ? "_won" : ""), "castle_test" + (done ? "_won" : ""), 300, 392, 215, 205);
            base = 416;
            cx = 322;
        }
        if (boss && done) {
            bw = 185;
            bh = 110;
            base = castle.equals("") ? 396 : 414;
        } else if (!castle.equals("")) {
            bw = 120;
            bh = 112;
        }
        var all = boss ? Assets.BOSSES : Assets.MATES, dummy = all[_dummy % all.size()] + (boss && done ? "_ko" : "");
        var gig = kind == Plan.GIG, top = gig || mate.equals("") ? 0 : art(dc, mate + (boss && done ? "_ko" : ""), dummy, cx, base, bw, bh);
        if (done && !boss && top != 0) { // sin plan todavia, Boletus solo: mejor nadie que un companero inventado
            put(dc, Rez.Drawables.medal, cx, top - 2);
        }
        // De fiesta, Boletus solo y centrado; la conga, algo mas arriba porque es ancha y el aro la cortaria
        put(dc, Assets.find("p_" + _pose) as ResourceId, gig ? 227 : 158, _pose.equals("f_conga") ? 400 : 418);
        dc.setAntiAlias(true);
        dc.setColor(0x23264F, Graphics.COLOR_TRANSPARENT);
        dc.setPenWidth(15);
        dc.drawCircle(227, 227, 220);
        header(dc, t);
    }

    private function header(dc as Dc, t as System.ClockTime) as Void {
        var d = Gregorian.info(Time.now(), Time.FORMAT_SHORT), mini = _mini as FontType, edge = _miniB as FontType;
        var date = DAYS[(d.day_of_week as Number) - 1] + " " + d.day, w = Weather.getCurrentConditions(), wide = dc.getTextWidthInPixels(date, mini);
        text(dc, 227, 126, _hora as FontType, _horaB as FontType, t.hour.format("%02d") + ":" + t.min.format("%02d"), Graphics.TEXT_JUSTIFY_CENTER);
        if (w == null || w.temperature == null) {
            text(dc, 227, 50, mini, edge, date, Graphics.TEXT_JUSTIFY_CENTER);
            return;
        }
        var deg = (w.temperature as Numeric).format("%d") + "°", x = 227 - (wide + 58 + dc.getTextWidthInPixels(deg, mini)) / 2;
        text(dc, x, 50, mini, edge, date, Graphics.TEXT_JUSTIFY_LEFT);
        dc.drawBitmap(x + wide + 14, 38, WatchUi.loadResource(icon(w.condition, t.hour)) as BitmapReference);
        text(dc, x + wide + 58, 50, mini, edge, deg, Graphics.TEXT_JUSTIFY_LEFT);
    }

    // El borde es otra fuente ya engordada: dos trazos en vez de nueve
    private function text(dc as Dc, x as Number, y as Number, f as FontType, edge as FontType, s as String, j as Number) as Void {
        dc.setColor(NAVY, Graphics.COLOR_TRANSPARENT);
        dc.drawText(x, y, edge, s, j | Graphics.TEXT_JUSTIFY_VCENTER);
        dc.setColor(CREAM, Graphics.COLOR_TRANSPARENT);
        dc.drawText(x, y, f, s, j | Graphics.TEXT_JUSTIFY_VCENTER);
    }

    // Dibuja el de dentro del reloj, el recibido por la red o, mientras llega, el comodin. Devuelve su borde de arriba
    private function art(dc as Dc, n as String, dummy as String, cx as Number, base as Number, bw as Number, bh as Number) as Number {
        var id = Assets.find(n), net = _net[n];
        if (id == null && !n.equals("")) {
            if (net == null && Plan.got(n)) {
                net = new NetArt(n);
                _net.put(n, net);
            }
            if (net != null && net.ready) {
                net.draw(dc, cx, base, bw, bh);
                return base - bh;
            }
        }
        if (id == null) {
            id = Assets.find(dummy);
        }
        var b = WatchUi.loadResource(id as ResourceId) as BitmapReference, w = b.getWidth(), h = b.getHeight();
        if (w > bw || h > bh) { // solo el jefe delante de un castillo
            var k = bw.toFloat() / w, k2 = bh.toFloat() / h;
            k = k2 < k ? k2 : k;
            w = (w * k).toNumber();
            h = (h * k).toNumber();
            dc.drawScaledBitmap(cx - w / 2, base - h, w, h, b);
        } else {
            dc.drawBitmap(cx - w / 2, base - h, b);
        }
        return base - h;
    }

    private function put(dc as Dc, id as ResourceId, cx as Number, base as Number) as Void {
        var b = WatchUi.loadResource(id) as BitmapReference;
        dc.drawBitmap(cx - b.getWidth() / 2, base - b.getHeight(), b);
    }

    private function stepArt() as Boolean {
        var l = _net.values() as Array<NetArt>;
        for (var i = 0; i < l.size(); i++) {
            if (!l[i].ready && l[i].step()) {
                return true;
            }
        }
        return false;
    }

    // Al azar, pero nunca la misma pose dos veces seguidas
    private function pick(l as Array<String>) as String {
        var p = Plan.any(l);
        if (p.equals(_last)) {
            p = l[(l.indexOf(p) + 1) % l.size()];
        }
        _last = p;
        return p;
    }

    // Una letra por cada Weather.CONDITION_* (0 a 53)
    private const SKY = "SPCRNSTNFFNRTRRRNNNNCNPSRRRRTFFRTFNFTFFFSTTNNRNNNRNNPC";

    private function icon(c as Number?, hour as Number) as ResourceId {
        var k = c != null && c >= 0 && c < SKY.length() ? SKY.substring(c, c + 1) as String : "C";
        if ((hour < 7 || hour >= 20) && (k.equals("S") || k.equals("P"))) {
            return Rez.Drawables.w_moon;
        }
        return { "S" => Rez.Drawables.w_sun, "P" => Rez.Drawables.w_part, "T" => Rez.Drawables.w_storm, "R" => Rez.Drawables.w_rain,
            "N" => Rez.Drawables.w_snow, "F" => Rez.Drawables.w_fog, "C" => Rez.Drawables.w_cloud }[k] as ResourceId;
    }

    // Muneca bajada: casi todo negro y un poco movido cada minuto, para no marcar la pantalla
    private function drawAsleep(dc as Dc, t as System.ClockTime) as Void {
        var dx = (t.min % 5 - 2) * 6, dy = (t.min / 5 % 3 - 1) * 8, d = Gregorian.info(Time.now(), Time.FORMAT_SHORT), j = Graphics.TEXT_JUSTIFY_CENTER | Graphics.TEXT_JUSTIFY_VCENTER;
        dc.setColor(0x8C8370, Graphics.COLOR_BLACK);
        dc.clear();
        dc.drawText(227 + dx, 106 + dy, _mini as FontType, DAYS[(d.day_of_week as Number) - 1] + " " + d.day, j);
        dc.setColor(0xB9AD92, Graphics.COLOR_TRANSPARENT);
        dc.drawText(227 + dx, 190 + dy, _hueca as FontType, t.hour.format("%02d") + ":" + t.min.format("%02d"), j);
        if (_row[3] == Plan.GIG && _aod2 == null) {
            _aod2 = WatchUi.loadResource(Rez.Drawables.p_aod2) as BitmapReference;
        }
        var b = (_row[3] == Plan.GIG ? _aod2 : _aod) as BitmapReference;
        dc.drawBitmap(227 + dx - b.getWidth() / 2, 392 + dy - b.getHeight(), b);
    }
}
