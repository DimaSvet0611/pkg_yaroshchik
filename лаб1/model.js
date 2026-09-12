var WP = {
    D65: [95.047, 100.0, 108.883],
    D50: [96.422, 100.0, 82.521],
    E: [100.0, 100.0, 100.0]
};

function invert3(m) {
    var det = m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0]) + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]);
    return [
        [(m[1][1] * m[2][2] - m[1][2] * m[2][1]) / det, (m[0][2] * m[2][1] - m[0][1] * m[2][2]) / det, (m[0][1] * m[1][2] - m[0][2] * m[1][1]) / det],
        [(m[1][2] * m[2][0] - m[1][0] * m[2][2]) / det, (m[0][0] * m[2][2] - m[0][2] * m[2][0]) / det, (m[0][2] * m[1][0] - m[0][0] * m[1][2]) / det],
        [(m[1][0] * m[2][1] - m[1][1] * m[2][0]) / det, (m[0][1] * m[2][0] - m[0][0] * m[2][1]) / det, (m[0][0] * m[1][1] - m[0][1] * m[1][0]) / det]
    ];
}

function mulVec(m, v) {
    return [
        m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
        m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
        m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2]
    ];
}

function getMatrix(name) {
    var w = WP[name];
    var W = [w[0] / 100, w[1] / 100, w[2] / 100];
    var xr = 0.64, yr = 0.33, xg = 0.30, yg = 0.60, xb = 0.15, yb = 0.06;
    var P = [
        [xr / yr, xg / yg, xb / yb],
        [1, 1, 1],
        [(1 - xr - yr) / yr, (1 - xg - yg) / yg, (1 - xb - yb) / yb]
    ];
    var S = mulVec(invert3(P), W);
    var fwd = [
        [S[0] * P[0][0], S[1] * P[0][1], S[2] * P[0][2]],
        [S[0] * P[1][0], S[1] * P[1][1], S[2] * P[1][2]],
        [S[0] * P[2][0], S[1] * P[2][1], S[2] * P[2][2]]
    ];
    return { fwd: fwd, inv: invert3(fwd) };
}

function gamma(x) {
    if (x >= 0.04045) {
        return Math.pow((x + 0.055) / 1.055, 2.4);
    }
    else {
        return x / 12.92;
    }
}

function gammaInv(x) {
    if (x >= 0.0031308) {
        return 1.055 * Math.pow(x, 1 / 2.4) - 0.055;
    }
    else {
        return 12.92 * x;
    }
}

var Model = {
    rgbToXyz: function (r, g, b, illum) {
        var rn = gamma(r / 255) * 100;
        var gn = gamma(g / 255) * 100;
        var bn = gamma(b / 255) * 100;
        var m = getMatrix(illum).fwd;
        return {
            x: m[0][0] * rn + m[0][1] * gn + m[0][2] * bn,
            y: m[1][0] * rn + m[1][1] * gn + m[1][2] * bn,
            z: m[2][0] * rn + m[2][1] * gn + m[2][2] * bn
        };
    },
    xyzToRgb: function (x, y, z, illum, strategy) {
        var m = getMatrix(illum).inv;
        var r = gammaInv((m[0][0] * x + m[0][1] * y + m[0][2] * z) / 100) * 255;
        var g = gammaInv((m[1][0] * x + m[1][1] * y + m[1][2] * z) / 100) * 255;
        var b = gammaInv((m[2][0] * x + m[2][1] * y + m[2][2] * z) / 100) * 255;
        var bad = r < 0 || r > 255 || g < 0 || g > 255 || b < 0 || b > 255;
        if (bad && strategy === 'clipping') {
            r = Math.max(0, Math.min(255, r));
            g = Math.max(0, Math.min(255, g));
            b = Math.max(0, Math.min(255, b));
        }
        if (bad && strategy === 'scaling') {
            var max = Math.max(r, g, b, 255);
            var min = Math.min(r, g, b, 0);
            if (max !== min) {
                r = (r - min) / (max - min) * 255;
                g = (g - min) / (max - min) * 255;
                b = (b - min) / (max - min) * 255;
            }
        }
        return { r: Math.round(r), g: Math.round(g), b: Math.round(b), outOfBounds: bad };
    },
    rgbToHls: function (r, g, b) {
        r = r / 255; g = g / 255; b = b / 255;
        var max = Math.max(r, g, b);
        var min = Math.min(r, g, b);
        var h = 0, s = 0;
        var l = (max + min) / 2;
        if (max !== min) {
            var d = max - min;
            if (l > 0.5) {
                s = d / (2 - max - min);
            }
            else {
                s = d / (max + min);
            }
            if (max === r) {
                if (g < b) {
                    h = (g - b) / d + 6;
                }
                else {
                    h = (g - b) / d;
                }
            }
            else if (max === g) {
                h = (b - r) / d + 2;
            }
            else {
                h = (r - g) / d + 4;
            }

            h = h / 6;
        }
        return { h: Math.round(h * 360), l: Math.round(l * 100), s: Math.round(s * 100) };
    },
    hlsToRgb: function (h, l, s) {
        l = l / 100; s = s / 100;
        if (s === 0) {
            var v = Math.round(l * 255);
            return { r: v, g: v, b: v };
        }
        var m2;
        if (l < 0.5) {
            m2 = l * (1 + s);
        }
        else {
            m2 = l + s - l * s;
        }
        var m1 = 2 * l - m2;
        function calc(hue) {
            if (hue > 360) hue -= 360;
            if (hue < 0) hue += 360;
            if (hue < 60) return m1 + (m2 - m1) * hue / 60;
            if (hue < 180) return m2;
            if (hue < 240) return m1 + (m2 - m1) * (240 - hue) / 60;
            return m1;
        }
        return {
            r: Math.round(calc(h + 120) * 255),
            g: Math.round(calc(h) * 255),
            b: Math.round(calc(h - 120) * 255)
        };
    }
};