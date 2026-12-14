from concurrent.futures import ThreadPoolExecutor
import numpy as np
from jit import njit, prange
from pixelbuffer import ImageBuffer, pad2d


@njit(parallel=True, cache=True)
def _conv_rows_parallel(padded, kern_1d, out):
    K = kern_1d.shape[0]
    H, W = out.shape
    for y in prange(H):
        for x in range(W):
            s = 0.0
            for k in range(K):
                s += padded[y, x + k] * kern_1d[k]
            out[y, x] = s


@njit(parallel=True, cache=True)
def _conv_cols_parallel(tmp, kern_1d, out):
    K = kern_1d.shape[0]
    H, W = out.shape
    for y in prange(H):
        for x in range(W):
            s = 0.0
            for k in range(K):
                s += tmp[y + k, x] * kern_1d[k]
            v = int(s + 0.5)
            if v < 0:
                v = 0
            elif v > 255:
                v = 255
            out[y, x] = v


@njit(parallel=True, cache=True)
def _conv_2d_direct_parallel(padded, kern_2d, out):
    KH, KW = kern_2d.shape
    H, W = out.shape
    for y in prange(H):
        for x in range(W):
            s = 0.0
            for ky in range(KH):
                for kx in range(KW):
                    s += padded[y + ky, x + kx] * kern_2d[ky, kx]
            v = int(s + 0.5)
            if v < 0:
                v = 0
            elif v > 255:
                v = 255
            out[y, x] = v


def separable_convolution_2d(chan, kern_1d, edge='reflect'):
    H, W = chan.shape
    radius = len(kern_1d) // 2
    padded = pad2d(chan, radius, radius, edge)

    tmp = np.empty((H + 2 * radius, W), dtype=np.float64)
    _conv_rows_parallel(padded, kern_1d, tmp)

    out = np.empty((H, W), dtype=np.uint8)
    _conv_cols_parallel(tmp, kern_1d, out)
    return out


def multithreaded_convolution_image(buf, kern_1d, edge='reflect'):
    chans = buf.channels()
    if len(chans) == 1:
        return ImageBuffer(separable_convolution_2d(chans[0], kern_1d, edge))

    with ThreadPoolExecutor(max_workers=len(chans)) as executor:
        futures = [
            executor.submit(separable_convolution_2d, ch, kern_1d, edge)
            for ch in chans
        ]
        res = [f.result() for f in futures]
    return ImageBuffer.from_channels(res)