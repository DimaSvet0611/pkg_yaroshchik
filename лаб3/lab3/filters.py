import math
import numpy as np
from pixelbuffer import ImageBuffer
from convolution import separable_convolution_2d, multithreaded_convolution_image


def auto_sigma(size):
    return 0.3 * ((size - 1) * 0.5 - 1) + 0.8


def kernel_1d(kind, size, sigma=0.0):
    r = size // 2
    w = []
    k_type = kind.lower()
    for i in range(-r, r + 1):
        if k_type == 'box':
            v = 1.0
        elif k_type in ('gauss', 'gaussian'):
            v = math.exp(-(i * i) / (2.0 * sigma * sigma))
        else:
            raise ValueError(f"Неизвестный тип фильтра: {kind}")
        w.append(v)
    total = sum(w)
    return np.array([v / total for v in w], dtype=np.float64)


def smooth_channel(chan, kind, radius, sigma, edge):
    size = 2 * radius + 1
    k1 = kernel_1d(kind, size, sigma)
    return separable_convolution_2d(chan, k1, edge)


def smooth_image(buf, kind, radius, sigma, edge):
    size = 2 * radius + 1
    k1 = kernel_1d(kind, size, sigma)
    return multithreaded_convolution_image(buf, k1, edge)