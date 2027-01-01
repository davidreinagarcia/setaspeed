import Toybox.Application;
import Toybox.Graphics;
import Toybox.Lang;
import Toybox.StringUtil;

// Dibujo recibido por la red. Se pinta por tandas para no pasar del tiempo que Garmin deja a cada refresco
class NetArt {
    const RUNS = 500;
    var name as String;
    var ready as Boolean = false;
    var w as Number = 1;
    var h as Number = 1;
    private var _bmp as BufferedBitmap?;
    private var _pal as Array<Number> = [];
    private var _data as ByteArray?;
    private var _i as Number = 0;
    private var _x as Number = 0;
    private var _y as Number = 0;

    function initialize(n as String) {
        name = n;
        var a = Application.Storage.getValue("a_" + n);
        if (!(a instanceof Dictionary)) {
            return;
        }
        w = a["w"] as Number;
        h = a["h"] as Number;
        _pal = a["p"] as Array<Number>;
        _data = StringUtil.convertEncodedString(a["d"] as String, {
            :fromRepresentation => StringUtil.REPRESENTATION_STRING_BASE64,
            :toRepresentation => StringUtil.REPRESENTATION_BYTE_ARRAY
        }) as ByteArray;
        _bmp = Graphics.createBufferedBitmap({ :width => w, :height => h }).get() as BufferedBitmap;
        var dc = (_bmp as BufferedBitmap).getDc();
        dc.setColor(Graphics.COLOR_TRANSPARENT, Graphics.COLOR_TRANSPARENT);
        dc.clear();
    }

    // true cuando acaba justo en esta tanda
    function step() as Boolean {
        var data = _data;
        if (data == null || _bmp == null) {
            return false;
        }
        var dc = (_bmp as BufferedBitmap).getDc(), end = _i + RUNS;
        if (end > data.size()) {
            end = data.size();
        }
        for (; _i < end; _i++) {
            var b = data[_i], c = b >> 4, n = (b & 15) + 1;
            if (c > 0) {
                dc.setColor(_pal[c - 1], Graphics.COLOR_TRANSPARENT);
                dc.fillRectangle(_x, _y, n, 1);
            }
            _x += n;
            if (_x >= w) {
                _x = 0;
                _y++;
            }
        }
        if (_i >= data.size()) {
            _data = null;
            ready = true;
        }
        return ready;
    }

    // Centrado en cx y apoyado en base, dentro de la caja
    function draw(dc as Dc, cx as Number, base as Number, bw as Number, bh as Number) as Void {
        var k = bw.toFloat() / w, k2 = bh.toFloat() / h;
        if (k2 < k) {
            k = k2;
        }
        var ww = (w * k).toNumber(), hh = (h * k).toNumber();
        dc.drawScaledBitmap(cx - ww / 2, base - hh, ww, hh, _bmp as BufferedBitmap);
    }
}
