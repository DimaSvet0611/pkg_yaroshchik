
import math
import numpy as np
from jit import njit
from pixelbuffer import ImageBuffer, pad2d

NIBLACK = 0
SAUVOLA = 1
BRADLEY = 2


@njit(cache=True)
def build_sat(src, sat, sat2, with_sq):
    H, W = src.shape
    for y in range(H):
        s = 0
        s2 = 0
        for x in range(W):
            v = np.int64(src[y, x])
            s += v
            sat[y + 1, x + 1] = sat[y, x + 1] + s
            if with_sq:
                s2 += v * v
                sat2[y + 1, x + 1] = sat2[y, x + 1] + s2


@njit(cache=True)
def _threshold_kernel(gray, sat, sat2, w, method_id, k, R, t, out):
    H, W = out.shape
    area = float(w * w)
    for y in range(H):
        for x in range(W):
            s = sat[y + w, x + w] - sat[y, x + w] - sat[y + w, x] + sat[y, x]
            m = s / area

            if method_id == BRADLEY:
                T = m * (1.0 - t / 100.0)
            else:
                s2 = sat2[y + w, x + w] - sat2[y, x + w] - sat2[y + w, x] + sat2[y, x]
                var = s2 / area - m * m
                if var < 0.0:
                    var = 0.0
                sd = math.sqrt(var)

                if method_id == NIBLACK:
                    T = m + k * sd
                else:
                    T = m * (1.0 + k * (sd / R - 1.0))
            out[y, x] = 0 if gray[y, x] <= T else 255


def apply_threshold(buf, method, radius, edge, k=-0.2, R=128.0, t=15.0):
    gray = buf.gray()
    H, W = gray.shape
    w = 2 * radius + 1
    methods = {'niblack': NIBLACK, 'sauvola': SAUVOLA, 'bradley': BRADLEY}
    method_id = methods[method]
    with_sq = (method_id != BRADLEY)

    padded = pad2d(gray, radius, radius, edge)
    Hp, Wp = padded.shape

    sat = np.zeros((Hp + 1, Wp + 1), dtype=np.int64)
    sat2 = np.zeros((Hp + 1, Wp + 1) if with_sq else (1, 1), dtype=np.int64)
    build_sat(padded, sat, sat2, with_sq)

    out = np.empty((H, W), dtype=np.uint8)
    _threshold_kernel(gray, sat, sat2, w, method_id, float(k), float(R), float(t), out)
    return ImageBuffer(out)