import math
import numpy as np
from jit import njit


@njit(cache=True)
def calc_histogram(gray):
    h = np.zeros(256, dtype=np.int64)
    H, W = gray.shape
    for y in range(H):
        for x in range(W):
            h[gray[y, x]] += 1
    return h


def calc_stats(hist):
    n = 0
    s = 0.0
    for i in range(256):
        c = int(hist[i])
        n += c
        s += i * c
    if n == 0:
        return 0.0, 0.0, 0, 0
    mean = s / n
    var = 0.0
    lo, hi = 255, 0
    for i in range(256):
        c = int(hist[i])
        if c:
            var += c * (i - mean) ** 2
            lo = min(lo, i)
            hi = max(hi, i)
    return mean, math.sqrt(var / n), lo, hi