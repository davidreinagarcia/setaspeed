import Toybox.Application;
import Toybox.Background;
import Toybox.Communications;
import Toybox.Lang;
import Toybox.System;
import Toybox.Time;
import Toybox.WatchUi;

// Storage: p = dias del plan (personaje y paisaje), de la misma ruta que la cara. Sin el, companero y jefe al azar y el camino del mar
(:background)
class CampoApp extends Application.AppBase {
    function initialize() {
        AppBase.initialize();
    }

    (:typecheck(disableBackgroundCheck))
    function getInitialView() as [Views] or [Views, InputDelegates] {
        if (Background.getTemporalEventRegisteredTime() == null) {
            Background.registerForTemporalEvent(new Time.Duration(300));
        }
        return [new Campo()];
    }

    function getServiceDelegate() as [System.ServiceDelegate] {
        return [new CampoService()];
    }

    (:typecheck(disableBackgroundCheck))
    function onBackgroundData(data as Application.PersistableType) as Void {
        if (data instanceof Array) { // ya hay plan: dos veces al dia basta. Lo nuevo se ve en el siguiente entreno
            Application.Storage.setValue("p", data as Application.PropertyValueType);
            Background.registerForTemporalEvent(new Time.Duration(43200));
        } else {
            Background.registerForTemporalEvent(new Time.Duration(3600));
        }
    }
}

(:background)
class CampoService extends System.ServiceDelegate {
    function initialize() {
        ServiceDelegate.initialize();
    }

    function onTemporalEvent() as Void {
        if (!System.getDeviceSettings().phoneConnected) {
            Background.exit(0);
            return;
        }
        Communications.makeWebRequest("https://reino.example.com/widget/plan.json", { "v" => "watch" }, {
            :method => Communications.HTTP_REQUEST_METHOD_GET,
            :responseType => Communications.HTTP_RESPONSE_CONTENT_TYPE_JSON
        }, method(:onReceive));
    }

    function onReceive(code as Number, data as Dictionary or String or Null) as Void {
        if (code == 200 && data instanceof Dictionary && data.hasKey("p")) {
            Background.exit(data["p"] as Application.PersistableType);
        }
        Background.exit(0);
    }
}
