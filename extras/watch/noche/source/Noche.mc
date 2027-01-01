import Toybox.Application;
import Toybox.Background;
import Toybox.Communications;
import Toybox.Graphics;
import Toybox.Lang;
import Toybox.Math;
import Toybox.System;
import Toybox.Time;
import Toybox.Time.Gregorian;
import Toybox.WatchUi;

// Cara oscura para el modo sueno del reloj. Storage propio: g = noches de fiesta del servidor, at = ultima consulta
(:background)
class NocheApp extends Application.AppBase {
    function initialize() {
        AppBase.initialize();
    }

    // Una consulta por noche, al entrar en el modo sueno
    (:typecheck(disableBackgroundCheck))
    function getInitialView() as [Views] or [Views, InputDelegates] {
        var at = Application.Storage.getValue("at");
        if (!(at instanceof Number) || Time.now().value() - at > 12 * 3600) {
            ask(5);
        }
        return [new NocheView()];
    }

    private function ask(secs as Number) as Void {
        try {
            Background.registerForTemporalEvent(Time.now().add(new Time.Duration(secs)));
        } catch (e instanceof Background.InvalidBackgroundTimeException) {
        }
    }

    function getServiceDelegate() as [System.ServiceDelegate] {
        return [new NocheService()];
    }

    (:typecheck(disableBackgroundCheck))
    function onBackgroundData(data as Application.PersistableType) as Void {
        if (data instanceof Array) {
            Application.Storage.setValue("g", data as Application.PropertyValueType);
            Application.Storage.setValue("at", Time.now().value());
            WatchUi.requestUpdate();
        } else {
            ask(3600); // sin movil o sin red
        }
    }
}

(:background)
class NocheService extends System.ServiceDelegate {
    function initialize() {
        ServiceDelegate.initialize();
    }

    function onTemporalEvent() as Void {
        if (!System.getDeviceSettings().phoneConnected) {
            Background.exit(false);
            return;
        }
        Communications.makeWebRequest("https://reino.example.com/widget/plan.json", { "v" => "watch" }, {
            :method => Communications.HTTP_REQUEST_METHOD_GET,
            :responseType => Communications.HTTP_RESPONSE_CONTENT_TYPE_JSON
        }, method(:onReceive));
    }

    function onReceive(code as Number, data as Dictionary or String or Null) as Void {
        if (code == 200 && data instanceof Dictionary && data["g"] instanceof Array) {
            Background.exit(data["g"] as Application.PersistableType);
        }
        Background.exit(false);
    }
}

class NocheView extends WatchUi.WatchFace {
    const DAYS = ["DOM", "LUN", "MAR", "MIÉ", "JUE", "VIE", "SÁB"] as Array<String>;
    private var _hueca as FontType?;
    private var _mini as FontType?;
    private var _pic as BitmapReference?;
    private var _n as Number = -1;
    private var _party as Boolean = false;

    function initialize() {
        WatchFace.initialize();
    }

    function onLayout(dc as Dc) as Void {
        _hueca = WatchUi.loadResource(Rez.Fonts.hueca) as FontType;
        _mini = WatchUi.loadResource(Rez.Fonts.mini) as FontType;
    }

    // Subes la muneca: otra postura
    function onExitSleep() as Void {
        _pic = null;
        WatchUi.requestUpdate();
    }

    private function party() as Boolean {
        var g = Application.Storage.getValue("g"), now = Time.now().value();
        if (g instanceof Array) {
            for (var i = 0; i < g.size(); i++) {
                var n = g[i] as Array;
                if (now >= (n[1] as Number) && now >= (n[2] as Number) - 10 * 3600 && now < (n[2] as Number)) { // nunca antes de las 20:00
                    return true;
                }
            }
        }
        return false;
    }

    // Casi todo negro y un poco movido cada minuto, para no marcar la pantalla
    function onUpdate(dc as Dc) as Void {
        var t = System.getClockTime(), dx = (t.min % 5 - 2) * 6, dy = (t.min / 5 % 3 - 1) * 8, j = Graphics.TEXT_JUSTIFY_CENTER | Graphics.TEXT_JUSTIFY_VCENTER;
        var d = Gregorian.info(Time.now(), Time.FORMAT_SHORT), p = party();
        if (_pic == null || p != _party) {
            var l = p ? [Rez.Drawables.n_f_farola, Rez.Drawables.n_f_mesa, Rez.Drawables.n_f_flotador, Rez.Drawables.n_f_conga] : [Rez.Drawables.n_sleep, Rez.Drawables.n_manta];
            _n = _n < 0 || p != _party ? Math.rand().abs() % l.size() : (_n + 1) % l.size();
            _party = p;
            _pic = WatchUi.loadResource(l[_n] as ResourceId) as BitmapReference;
        }
        dc.setColor(0x8C8370, Graphics.COLOR_BLACK);
        dc.clear();
        dc.drawText(227 + dx, 106 + dy, _mini as FontType, DAYS[(d.day_of_week as Number) - 1] + " " + d.day, j);
        dc.setColor(0xB9AD92, Graphics.COLOR_TRANSPARENT);
        dc.drawText(227 + dx, 190 + dy, _hueca as FontType, t.hour.format("%02d") + ":" + t.min.format("%02d"), j);
        var b = _pic as BitmapReference;
        dc.drawBitmap(227 + dx - b.getWidth() / 2, 408 + dy - b.getHeight(), b);
    }
}
