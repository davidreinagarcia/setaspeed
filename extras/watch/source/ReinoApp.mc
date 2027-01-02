import Toybox.Activity;
import Toybox.Application;
import Toybox.Background;
import Toybox.Communications;
import Toybox.Lang;
import Toybox.SensorHistory;
import Toybox.System;
import Toybox.Time;
import Toybox.Time.Gregorian;
import Toybox.WatchUi;

// Storage: p = dias del plan, g = noches de fiesta, dn = ultima fecha hecha segun el servidor, ld = [fecha, deporte] hecho segun el reloj,
//          n = [fecha, nota de sueno] por enviar, ns = fecha de la ultima noche enviada, nv = ultima nota vista,
//          q = dibujos por pedir, al = dibujos recibidos, a_<nombre> = dibujo
(:background)
class ReinoApp extends Application.AppBase {
    function initialize() {
        AppBase.initialize();
    }

    (:typecheck(disableBackgroundCheck))
    function getInitialView() as [Views] or [Views, InputDelegates] {
        Background.registerForActivityCompletedEvent();
        if (Background.getTemporalEventRegisteredTime() == null) {
            Plan.schedule();
        }
        return [new ReinoView()];
    }

    function getServiceDelegate() as [System.ServiceDelegate] {
        return [new ReinoService()];
    }

    (:typecheck(disableBackgroundCheck))
    function onBackgroundData(data as Application.PersistableType) as Void {
        if (data instanceof Dictionary) {
            Plan.receive(data as Dictionary);
            WatchUi.requestUpdate();
        }
    }
}

// Proceso de fondo: una peticion por despertar (dos si hay noche que enviar), y ninguna si el movil no esta cerca
(:background)
class ReinoService extends System.ServiceDelegate {
    const URL = "https://reino.example.com/widget/plan.json";
    const NIGHT = "https://reino.example.com/widget/noche";
    private var _sent as Number?; // fecha de la noche que acaba de aceptar el servidor

    function initialize() {
        ServiceDelegate.initialize();
    }

    function onTemporalEvent() as Void {
        if (!System.getDeviceSettings().phoneConnected) {
            Background.exit({ "retry" => true });
            return;
        }
        var n = Application.Storage.getValue("n");
        if (n instanceof Array && n[0] != Application.Storage.getValue("ns") && (n[0] as Number) == date()) {
            Communications.makeWebRequest(NIGHT, night(n[1] as Number), {
                :method => Communications.HTTP_REQUEST_METHOD_POST,
                :headers => { "Content-Type" => Communications.REQUEST_CONTENT_TYPE_JSON, "X-Clave" => Clave.RELOJ },
                :responseType => Communications.HTTP_RESPONSE_CONTENT_TYPE_JSON
            }, method(:onNight));
            return;
        }
        plan();
    }

    function date() as Number {
        var i = Gregorian.info(Time.now(), Time.FORMAT_SHORT);
        return i.year * 10000 + (i.month as Number) * 100 + i.day;
    }

    // Lo que Garmin deja leer de las ultimas 9 horas. HRV y horas de sueno no las da a las apps
    function night(score as Number) as Dictionary<Object, Object> {
        var span = { :period => new Time.Duration(32400) }, out = { "n" => score } as Dictionary<Object, Object>;
        var bat = SensorHistory.getBodyBatteryHistory(span), hr = SensorHistory.getHeartRateHistory(span), str = SensorHistory.getStressHistory(span);
        var b = bat.next(), low = bat.getMin(), h = hr.getMin(), sum = 0.0, k = 0;
        if (b != null && b.data != null) {
            out.put("b", (b.data as Numeric).toNumber());
        }
        if (low != null) {
            out.put("m", low.toNumber());
        }
        if (h != null) {
            out.put("h", h.toNumber());
        }
        for (var x = str.next(); x != null; x = str.next()) {
            if (x.data != null && (x.data as Numeric) >= 0) {
                sum += x.data as Numeric;
                k++;
            }
        }
        if (k > 0) {
            out.put("s", (sum / k).toNumber());
        }
        return out;
    }

    // Aceptada o no, sigue con el plan. Si fallo, la cara lo vuelve a pedir en diez minutos
    function onNight(code as Number, data as Dictionary or String or Null) as Void {
        if (code == 200) {
            _sent = date();
        }
        plan();
    }

    function finish(out as Dictionary) as Void {
        if (_sent != null) {
            out.put("ns", _sent);
        }
        Background.exit(out as Application.PersistableType);
    }

    function plan() as Void {
        var q = Application.Storage.getValue("q");
        var params = { "v" => "watch" };
        if (q instanceof Array && q.size() > 0) {
            params.put("art", q[0] as String);
        }
        Communications.makeWebRequest(URL, params, {
            :method => Communications.HTTP_REQUEST_METHOD_GET,
            :responseType => Communications.HTTP_RESPONSE_CONTENT_TYPE_JSON
        }, method(:onReceive));
    }

    // El propio reloj avisa al acabar una actividad: el dibujo pasa a "hecho" sin usar la red
    function onActivityCompleted(activity as { :sport as Activity.Sport, :subSport as Activity.SubSport }) as Void {
        Background.exit({ "sport" => activity[:sport] as Number });
    }

    function onReceive(code as Number, data as Dictionary or String or Null) as Void {
        if (code == 200 && data instanceof Dictionary) {
            try {
                finish(data as Dictionary);
            } catch (e instanceof Background.ExitDataSizeLimitException) {
            }
        }
        // 404: ese dibujo ya no hace falta. El resto de fallos se reintenta en una hora
        finish(code == 404 ? { "gone" => true } : { "retry" => true });
    }
}
