import Toybox.Application;
import Toybox.Background;
import Toybox.Complications;
import Toybox.Lang;
import Toybox.System;
import Toybox.Time;

// Detecta que el reloj ha cerrado la noche: aparece una nota de sueno nueva. Entonces despierta al proceso de fondo, que la manda a el servidor
module Night {
    var _min as Number = -1;
    var _asked as Number = 0;

    function look(t as System.ClockTime) as Void {
        if (t.min == _min) { // una vez por minuto
            return;
        }
        _min = t.min;
        var day = Plan.today(), ns = Application.Storage.getValue("ns");
        if (ns instanceof Number && ns == day) {
            return;
        }
        var n = Application.Storage.getValue("n");
        if (!(n instanceof Array) || (n[0] as Number) != day) {
            var s = score(), old = Application.Storage.getValue("nv");
            if (s != old) { // null incluido: el reloj la borra al empezar otra noche
                Application.Storage.setValue("nv", s);
            }
            // De madrugada y por la tarde solo toma nota: lo que marque entonces es de la noche anterior
            if (s == null || s == old || t.hour < 4 || t.hour >= 14) {
                return;
            }
            Application.Storage.setValue("n", [day, s]);
        }
        if (t.hour >= 14) {
            return;
        }
        var now = Time.now().value();
        if (now - _asked < 600) {
            return;
        }
        _asked = now;
        var last = Background.getLastTemporalEventTime(), at = now + 5;
        if (last != null && last.value() + 305 > at) { // Garmin exige 5 minutos entre dos despertares
            at = last.value() + 305;
        }
        try {
            Background.registerForTemporalEvent(new Time.Moment(at));
        } catch (e instanceof Background.InvalidBackgroundTimeException) {
            _asked = now - 540; // otra vez en un minuto
        }
    }

    function score() as Number? {
        try {
            var v = Complications.getComplication(new Complications.Id(Complications.COMPLICATION_TYPE_SLEEP_SCORE)).value;
            return v instanceof Number && v > 0 && v <= 100 ? v : null;
        } catch (e) { // sin ese dato la cara sigue igual y se espera a Garmin Connect
            return null;
        }
    }
}
