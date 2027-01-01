import Toybox.Activity;
import Toybox.Application;
import Toybox.Background;
import Toybox.Communications;
import Toybox.Lang;
import Toybox.System;
import Toybox.Time;
import Toybox.WatchUi;

// Storage: p = dias del plan, g = noches de fiesta, dn = ultima fecha hecha segun el servidor, ld = [fecha, deporte] hecho segun el reloj,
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

// Proceso de fondo: una sola peticion por despertar, y ninguna si el movil no esta cerca
(:background)
class ReinoService extends System.ServiceDelegate {
    const URL = "https://reino.example.com/widget/plan.json";

    function initialize() {
        ServiceDelegate.initialize();
    }

    function onTemporalEvent() as Void {
        if (!System.getDeviceSettings().phoneConnected) {
            Background.exit({ "retry" => true });
            return;
        }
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
                Background.exit(data as Application.PersistableType);
            } catch (e instanceof Background.ExitDataSizeLimitException) {
            }
        }
        // 404: ese dibujo ya no hace falta. El resto de fallos se reintenta en una hora
        Background.exit(code == 404 ? { "gone" => true } : { "retry" => true });
    }
}
