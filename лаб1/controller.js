document.addEventListener('DOMContentLoaded', function () {
    function getVal(id) {
        var val = parseFloat(document.getElementById(id).value);
        if (isNaN(val)) {
            return 0;
        }
        else {
            return val;
        }
    }
    function clampInput(el) {
        var v = parseFloat(el.value);
        if (isNaN(v)) v = 0;
        var min = parseFloat(el.min);
        var max = parseFloat(el.max);
        if (!isNaN(min) && v < min) v = min;
        if (!isNaN(max) && v > max) v = max;
        el.value = v;
        return v;
    }

    function setVal(id, val, skipId) {
        var v;
        if (typeof val === 'number' && !Number.isInteger(val)) {
            v = val.toFixed(1);
        }
        else {
            v = Math.round(val);
        }
        if (id !== skipId) {
            document.getElementById(id).value = v;
        }
        var numId = 'num-' + id.split('-')[1];
        if (numId !== skipId) {
            document.getElementById(numId).value = v;
        }
    }

    var illum = document.getElementById('illuminant');
    var strategy = document.getElementById('strategy');
    var picker = document.getElementById('color-picker');
    var warning = document.getElementById('warning');
    var busy = false;

    function toHex(r, g, b) {
        var rHex = r.toString(16).padStart(2, '0');
        var gHex = g.toString(16).padStart(2, '0');
        var bHex = b.toString(16).padStart(2, '0');
        return "#" + rHex + gHex + bHex;
    }
    function fromHex(hex) {
        var r = parseInt(hex.slice(1, 3), 16);
        var g = parseInt(hex.slice(3, 5), 16);
        var b = parseInt(hex.slice(5, 7), 16);
        return { r: r, g: g, b: b };
    }

    function update(r, g, b, skip, outOfBounds) {
        if (busy) return;
        busy = true;
        setVal('rgb-r', r, skip);
        setVal('rgb-g', g, skip);
        setVal('rgb-b', b, skip);

        if (skip !== 'color-picker') picker.value = toHex(r, g, b);

        var isXyz = skip === 'xyz-x' || skip === 'xyz-y' || skip === 'xyz-z' || skip === 'num-x' || skip === 'num-y' || skip === 'num-z';

        if (!isXyz) {
            var xyz = Model.rgbToXyz(r, g, b, illum.value);
            setVal('xyz-x', xyz.x, skip);
            setVal('xyz-y', xyz.y, skip);
            setVal('xyz-z', xyz.z, skip);
        }

        if (outOfBounds) {
            warning.classList.remove('hidden');
        } else {
            warning.classList.add('hidden');
        }

        var isHls = skip === 'hls-h' || skip === 'hls-l' || skip === 'hls-s' || skip === 'num-h' || skip === 'num-l' || skip === 'num-s';

        if (!isHls) {
            var hls = Model.rgbToHls(r, g, b);
            setVal('hls-h', hls.h, skip);
            setVal('hls-l', hls.l, skip);
            setVal('hls-s', hls.s, skip);
        }

        document.getElementById('rgb-r').style.background = 'linear-gradient(to right, rgb(0,' + g + ',' + b + '), rgb(255,' + g + ',' + b + '))';
        document.getElementById('rgb-g').style.background = 'linear-gradient(to right, rgb(' + r + ',0,' + b + '), rgb(' + r + ',255,' + b + '))';
        document.getElementById('rgb-b').style.background = 'linear-gradient(to right, rgb(' + r + ',' + g + ',0), rgb(' + r + ',' + g + ',255))';

        busy = false;
    }

    ['rgb-r', 'rgb-g', 'rgb-b'].forEach(function (id) {
        var el = document.getElementById(id);
        var num = document.getElementById('num-' + id.split('-')[1]);
        function handle(e) { update(getVal('rgb-r'), getVal('rgb-g'), getVal('rgb-b'), e.target.id); }
        el.addEventListener('input', function (e) { num.value = el.value; handle(e); });
        num.addEventListener('input', function (e) { el.value = clampInput(num); handle(e); });
    });

    ['xyz-x', 'xyz-y', 'xyz-z'].forEach(function (id) {
        var el = document.getElementById(id);
        var num = document.getElementById('num-' + id.split('-')[1]);
        function handle(e) {
            var rgb = Model.xyzToRgb(getVal('xyz-x'), getVal('xyz-y'), getVal('xyz-z'), illum.value, strategy.value);
            update(rgb.r, rgb.g, rgb.b, e.target.id, rgb.outOfBounds);
        }
        el.addEventListener('input', function (e) { num.value = el.value; handle(e); });
        num.addEventListener('input', function (e) { el.value = clampInput(num); handle(e); });
    });

    ['hls-h', 'hls-l', 'hls-s'].forEach(function (id) {
        var el = document.getElementById(id);
        var num = document.getElementById('num-' + id.split('-')[1]);
        function handle(e) {
            var rgb = Model.hlsToRgb(getVal('hls-h'), getVal('hls-l'), getVal('hls-s'));
            update(rgb.r, rgb.g, rgb.b, e.target.id);
        }
        el.addEventListener('input', function (e) { num.value = el.value; handle(e); });
        num.addEventListener('input', function (e) { el.value = clampInput(num); handle(e); });
    });

    [illum, strategy].forEach(function (el) {
        el.addEventListener('change', function () { update(getVal('rgb-r'), getVal('rgb-g'), getVal('rgb-b')); });
    });

    picker.addEventListener('input', function (e) {
        var c = fromHex(e.target.value);
        update(c.r, c.g, c.b, 'color-picker');
    });

    update(255, 0, 0);
});