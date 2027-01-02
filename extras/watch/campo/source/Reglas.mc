import Toybox.Lang;
import Toybox.Math;

// Que enseñar y cuando avisar. Sin pantalla ni sensores: lo prueba campo/prueba.mjs ejecutando este mismo fichero.
// RODAJE: por pulso. Cuenta solo el tiempo pasado en llano o bajando: subiendo, y mientras el pulso vuelve a su sitio, el reloj de la bronca se para.
// SERIE: por ritmo, un aviso por serie como mucho; cuesta arriba vale su equivalente en llano
class Reglas {
    enum { LIBRE, RODAJE, SERIE, PAUSA, RITMO, CALMA }
    const AGUANTA = 240; // segundos por encima, sin contar cuestas, antes del primer aviso en un rodaje
    const CUESTA = 0.02; // pendiente desde la que es cuesta
    const RESACA = 75; // segundos tras coronar: en 38 cuestas medidas el pulso tarda 60 a 75 en bajar la mitad
    const BASTA = 20; // ppm por encima del tope a partir de las que ni la cuesta lo explica
    const REPITE = 600; // y entre un aviso y el siguiente
    const TOPE = 3; // avisos por rodaje
    const MARGEN = 3; // s/km, el de las medallas
    var _mode = LIBRE;
    var _lo = 0; // pulso, o s/km del extremo lento
    var _hi = 0; // pulso, o s/km del extremo rapido
    var _pulso = false; // el objetivo es pulso
    var _meters = 0.0;
    var _secs = 0.0;
    var _d0 = 0.0;
    var _t0 = 0;
    var _in = 0; // segundos dentro del paso
    var _rep = 0;
    var _total = 0;
    var _hits = 0;
    var _mean = 0; // ritmo medio de la ultima serie
    var _nailed = false;
    var _top = 0; // pulso al acabar la ultima serie
    var _zona = 0; // lo que pinta la pantalla: -1 lento, 0 bien, 1 rapido
    var _zt = 0;
    var _over = 0;
    var _back = 0;
    var _next = 240;
    var _warned = 0;
    var _quiet = 0; // segundos que faltan para poder volver a avisar
    var _owed = false; // le debe un "me ha hecho caso"
    var _thanked = false; // se lo dice una sola vez
    var _out = 0;
    var _told = false; // ya ha avisado en esta serie
    var _first = true;
    var _grade = 0.0; // pendiente de los ultimos 60 m
    var _sube = false;
    var _free = 0; // segundos de resaca que quedan
    var _ring = []; // [metros, altura] de los ultimos segundos
    var _flat = 0.0; // metros de la serie pasados a su equivalente en llano
    var _last = 0.0;

    function initialize() {
    }

    // s = [intensidad, tipo de duracion, duracion, tipo de objetivo, bajo, alto, es de un bloque repetido, series del bloque o 0], o null sin entreno
    function begin(s as Array?, dist as Float, time as Number) as Void {
        var was = _first;
        _first = false;
        _d0 = dist;
        _t0 = time;
        _in = 0;
        _out = 0;
        _told = false;
        _flat = 0.0;
        _last = dist;
        _zona = 0;
        _zt = 0;
        _lo = 0;
        _hi = 0;
        _pulso = false;
        _meters = 0.0;
        _secs = 0.0;
        if (s == null) {
            _mode = LIBRE;
            return;
        }
        if (s[1] == 0 && s[2] != null) {
            _secs = s[2].toFloat();
        } else if (s[1] == 1 && s[2] != null) {
            _meters = s[2].toFloat();
        }
        var calm = s[0] == 2 || s[0] == 3, a = s[4], b = s[5];
        if (s[0] == 1 || s[0] == 4) {
            _mode = PAUSA;
            return;
        }
        if (s[3] == 1 && a != null && b != null && b > 10) { // los pulsos de Garmin pueden venir con 100 de mas
            _lo = a > 200 ? a - 100 : a;
            _hi = b > 200 ? b - 100 : b;
            _pulso = true;
            _mode = RODAJE;
        } else if (s[3] == 0 && a != null && b != null && a > 0 && b > 0) { // velocidad en m/s o en mm/s
            var k = a > 100 ? 1000000.0 : 1000.0;
            _lo = Math.round(k / (a < b ? a : b)).toNumber();
            _hi = Math.round(k / (a < b ? b : a)).toNumber();
            _mode = s[6] ? SERIE : RITMO;
        } else if (was && !calm && !s[6]) { // un suave que llego sin objetivo. Un test lleva antes su calentamiento, y ahi no se riñe
            _lo = 140;
            _hi = 155;
            _pulso = true;
            _mode = RODAJE;
        } else {
            _mode = calm ? CALMA : LIBRE;
        }
        if (_mode == SERIE) {
            _rep += 1;
            if (s[7] > 0) {
                _total = s[7];
            }
        }
    }

    // Acaba un paso. Devuelve el cartel que toca, o null
    function finish(dist as Float, time as Number, hr as Number) as String? {
        if (_mode != SERIE) {
            return null;
        }
        var d = dist - _d0, t = time - _t0;
        _top = hr;
        if (tiny() || d < 50.0) {
            _nailed = false;
            _mean = 0;
            return null;
        }
        _mean = Math.round(t * 1000.0 / d).toNumber();
        _nailed = good(_mean);
        if (!_nailed && _flat > 50.0) { // lenta por la cuesta, o rapida por la bajada: vale si en llano estaba en ritmo
            _nailed = good(Math.round(t * 1000.0 / _flat).toNumber());
        }
        if (_nailed) {
            _hits += 1;
        }
        if (_total > 0 && _rep >= _total && _hits * 2 >= _total) {
            return "ganado";
        }
        return _nailed ? "clavada" : null;
    }

    function good(p as Number) as Boolean {
        return p <= _lo + MARGEN && p >= _hi - MARGEN;
    }

    // Pendiente con el altimetro: compara con la altura de hace unos 60 m. Mas de un 20 % es un fallo de lectura
    function slope(dist, alt) as Void {
        if (dist == null || alt == null) {
            _grade = 0.0;
            _ring = [];
        } else {
            if (_ring.size() > 0 && dist < _ring[_ring.size() - 1][0]) {
                _ring = [];
            }
            _ring.add([dist, alt]);
            while (_ring.size() > 2 && dist - _ring[1][0] >= 60.0) {
                _ring = _ring.slice(1, null);
            }
            if (_ring.size() > 90) { // parado: no se guarda mas
                _ring = _ring.slice(1, null);
            }
            var dx = dist - _ring[0][0];
            _grade = dx < 40.0 ? 0.0 : (alt - _ring[0][1]) / dx;
            if (_grade > 0.2 || _grade < -0.2) {
                _grade = 0.0;
            }
        }
        if (_grade >= CUESTA) {
            _sube = true;
            _free = RESACA;
        } else if (_grade < CUESTA / 2) {
            _sube = false;
        }
        if (!_sube && _free > 0) {
            _free -= 1;
        }
    }

    // Lo que cuesta correr en esta pendiente frente al llano (Minetti 2002), entre -10 y +15 %
    function cost() as Float {
        var i = _grade > 0.15 ? 0.15 : (_grade < -0.1 ? -0.1 : _grade);
        return 1.0 + i * (5.42 + i * (12.86 + i * (-12.03 + i * (-8.44 + i * 43.17))));
    }

    // Las rectas y las series muy cortas no dan tiempo a corregir nada
    function tiny() as Boolean {
        return (_secs > 0 && _secs < 100) || (_meters > 0 && _meters < 400);
    }

    // Una vez por segundo con el crono en marcha. pace en s/km, 0 si esta parado. Devuelve el cartel que toca, o null
    function tick(hr as Number, pace as Number, dist, alt) as String? {
        _in += 1;
        slope(dist, alt);
        if (dist != null) {
            _flat += (dist - _last) * cost();
            _last = dist;
        }
        if (_hi == 0) {
            return null;
        }
        var side = 0;
        if (_pulso) {
            side = hr <= 0 ? 0 : (hr > _hi ? 1 : (hr < _lo ? -1 : 0));
        } else if (pace > 0) {
            side = face(pace);
            if (side != 0 && (_sube || _grade <= -CUESTA)) { // la cuesta disculpa, nunca acusa
                var s = face(Math.round(pace / cost()).toNumber());
                side = s == side ? side : 0;
            }
        }
        if (side == _zona) {
            _zt = 0;
        } else {
            _zt += 1;
            if (_zt >= (side == 0 || !_pulso ? 5 : 20)) {
                _zona = side;
                _zt = 0;
            }
        }
        return _pulso ? easy(side, hr) : hard(side);
    }

    function face(pace as Number) as Number {
        return pace < _hi - MARGEN ? 1 : (pace > _lo + MARGEN ? -1 : 0);
    }

    // El pulso alto de ahora es de la cuesta
    function excused(hr as Number) as Boolean {
        return (_sube || _free > 0) && hr <= _hi + BASTA;
    }

    // Solo por encima: ir bajo de pulso en un suave no es un problema y lo cuenta la pantalla
    function easy(side as Number, hr as Number) as String? {
        if (_quiet > 0) {
            _quiet -= 1;
        }
        if (side == 1 && excused(hr)) { // la cuenta se para, ni suma ni se borra
            return null;
        }
        if (side == 1) {
            _over += 1;
            _back = 0;
        } else {
            _back += 1;
            if (_back == 30) { // medio minuto en su sitio: la cuenta vuelve a cero
                _over = 0;
                _next = AGUANTA;
            }
            if (_back == 60 && _owed) {
                _owed = false;
                _thanked = true;
                return "obedece";
            }
        }
        if (side == 1 && !_sube && _quiet == 0 && _over >= _next && _warned < TOPE) { // en plena cuesta, nunca
            _next = _over + REPITE;
            _quiet = REPITE;
            _warned += 1;
            _owed = !_thanked;
            return _warned == 1 ? "rapido" : "rapido_otra_vez";
        }
        return null;
    }

    function hard(side as Number) as String? {
        if (_mode != SERIE || tiny() || _told || _in < 20) {
            return null;
        }
        _out = side == 0 ? 0 : _out + 1;
        if (_out < 15) {
            return null;
        }
        _told = true;
        return side == 1 ? "rapido" : "lento";
    }

    // Parte hecha del paso, de 0 a 1
    function part(dist as Float, time as Number) as Float {
        var p = _meters > 0 ? (dist - _d0) / _meters : (_secs > 0 ? (time - _t0) / _secs : 0.0);
        return p > 1.0 ? 1.0 : (p < 0.0 ? 0.0 : p);
    }

    // Sitio de la aguja, de 0 (lento) a 1 (rapido); lo bueno va de .36 a .64
    function needle(hr as Number, pace as Number) as Float {
        var x = _pulso ? hr : pace, w = (_hi - _lo).toFloat();
        if (x <= 0 || w == 0) {
            return 0.5;
        }
        var p = 0.5 + 0.28 * (x - (_hi + _lo) / 2.0) / w;
        return p > 0.97 ? 0.97 : (p < 0.03 ? 0.03 : p);
    }
}
