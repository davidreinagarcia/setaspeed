import Toybox.Application;
import Toybox.Graphics;
import Toybox.Lang;
import Toybox.Math;
import Toybox.System;
import Toybox.WatchUi;

// Cara de agujas para dias formales: rosa de los vientos. Sin red y sin permisos
class RosaApp extends Application.AppBase {
    function initialize() {
        AppBase.initialize();
    }

    function getInitialView() as [Views] or [Views, InputDelegates] {
        return [new RosaView()];
    }
}

class RosaView extends WatchUi.WatchFace {
    const C = 227;
    private var _dial as BitmapReference?;

    function initialize() {
        WatchFace.initialize();
    }

    function onLayout(dc as Dc) as Void {
        _dial = WatchUi.loadResource(Rez.Drawables.esfera) as BitmapReference;
    }

    function onEnterSleep() as Void {
        WatchUi.requestUpdate();
    }

    function onExitSleep() as Void {
        WatchUi.requestUpdate();
    }

    function onUpdate(dc as Dc) as Void {
        var mode = System.getDisplayMode(), t = System.getClockTime();
        if (mode == System.DISPLAY_MODE_OFF) {
            return;
        }
        var m = t.min * Math.PI / 30, h = (t.hour % 12 + t.min / 60.0) * Math.PI / 6;
        dc.setColor(Graphics.COLOR_BLACK, Graphics.COLOR_BLACK);
        dc.clear();
        dc.setAntiAlias(true);
        if (mode == System.DISPLAY_MODE_LOW_POWER) { // siempre encendida: solo el contorno de las agujas, y se mueve un poco
            var dx = (t.min % 5 - 2) * 4, dy = (t.min / 5 % 3 - 1) * 5;
            dc.setPenWidth(2);
            dc.setColor(Forma.SOMBRA, Graphics.COLOR_TRANSPARENT);
            outline(dc, Forma.HORA_D, Forma.HORA_I, h, dx, dy);
            outline(dc, Forma.MIN_D, Forma.MIN_I, m, dx, dy);
            return;
        }
        if (_dial != null) {
            dc.drawBitmap(0, 0, _dial as BitmapReference);
        }
        hand(dc, Forma.HORA_D, Forma.HORA_I, h);
        hand(dc, Forma.MIN_D, Forma.MIN_I, m);
        disc(dc, 13, Graphics.COLOR_BLACK);
        disc(dc, 11, Forma.LUZ);
        var s = turn(Forma.SEG, t.sec * Math.PI / 30, 0, 0);
        dc.setPenWidth(2);
        dc.setColor(Forma.ROJO, Graphics.COLOR_TRANSPARENT);
        dc.drawLine(s[0][0], s[0][1], s[1][0], s[1][1]);
        disc(dc, 7, Forma.ROJO);
        disc(dc, 3, Graphics.COLOR_BLACK);
    }

    // Filo negro para separarla de la esfera, y las dos caras: una a la luz y otra en sombra
    private function hand(dc as Dc, r as Array, l as Array, a as Numeric) as Void {
        dc.setPenWidth(6);
        dc.setColor(Graphics.COLOR_BLACK, Graphics.COLOR_TRANSPARENT);
        outline(dc, r, l, a, 0, 0);
        dc.setColor(Forma.LUZ, Graphics.COLOR_TRANSPARENT);
        dc.fillPolygon(turn(l, a, 0, 0));
        dc.setColor(Forma.SOMBRA, Graphics.COLOR_TRANSPARENT);
        dc.fillPolygon(turn(r, a, 0, 0));
    }

    private function outline(dc as Dc, r as Array, l as Array, a as Numeric, dx as Number, dy as Number) as Void {
        line(dc, turn(r, a, dx, dy));
        line(dc, turn(l, a, dx, dy));
    }

    private function line(dc as Dc, p as Array<Graphics.Point2D>) as Void {
        for (var i = 1; i < p.size(); i++) {
            dc.drawLine(p[i - 1][0], p[i - 1][1], p[i][0], p[i][1]);
        }
    }

    private function disc(dc as Dc, r as Number, c as Number) as Void {
        dc.setColor(c, Graphics.COLOR_TRANSPARENT);
        dc.fillCircle(C, C, r);
    }

    private function turn(l as Array, a as Numeric, dx as Number, dy as Number) as Array<Graphics.Point2D> {
        var s = Math.sin(a), c = Math.cos(a), o = [] as Array<Graphics.Point2D>;
        for (var i = 0; i < l.size(); i++) {
            var p = l[i] as Array<Numeric>;
            o.add([C + dx + p[0] * c - p[1] * s, C + dy + p[0] * s + p[1] * c]);
        }
        return o;
    }
}
