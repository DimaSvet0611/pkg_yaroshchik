import numpy as np
from PIL import Image, ImageOps
from jit import njit, prange

REFLECT = 0
CLAMP = 1


@njit(cache=True)
def edge_index(i, n, mode):
    if 0 <= i < n:
        return i
    if mode == CLAMP:
        return 0 if i < 0 else n - 1
    if n == 1:
        return 0
    period = 2 * (n - 1)
    i = i % period
    if i >= n:
        i = period - i
    return i


@njit(parallel=True, cache=True)
def _pad_kernel(src, py, px, mode, out):
    H, W = src.shape
    Hp, Wp = out.shape
    xmap = np.empty(Wp, np.int64)
    for x in range(Wp):
        xmap[x] = edge_index(x - px, W, mode)
    for y in prange(Hp):
        sy = edge_index(y - py, H, mode)
        for x in range(Wp):
            out[y, x] = src[sy, xmap[x]]


def pad2d(chan, py, px, edge='reflect'):
    mode = REFLECT if edge == 'reflect' else CLAMP
    H, W = chan.shape
    out = np.empty((H + 2 * py, W + 2 * px), dtype=chan.dtype)
    _pad_kernel(chan, py, px, mode, out)
    return out


@njit(parallel=True, cache=True)
def _rgb_to_gray(rgb, out):
    H, W, _ = rgb.shape
    for y in prange(H):
        for x in range(W):
            v = 0.299 * rgb[y, x, 0] + 0.587 * rgb[y, x, 1] + 0.114 * rgb[y, x, 2] + 0.5
            out[y, x] = int(v)


class ImageBuffer:
    def __init__(self, data):
        if data.ndim == 3 and data.shape[2] == 1:
            data = data[:, :, 0]
        self.data = np.ascontiguousarray(data, dtype=np.uint8)

    @property
    def height(self):
        return self.data.shape[0]

    @property
    def width(self):
        return self.data.shape[1]

    @property
    def channel_count(self):
        return 1 if self.data.ndim == 2 else self.data.shape[2]

    @classmethod
    def from_file(cls, path):
        img = ImageOps.exif_transpose(Image.open(path))
        if img.mode in ('L', 'LA'):
            return cls(np.array(img.convert('L')))
        return cls(np.array(img.convert('RGB')))

    def save(self, path):
        Image.fromarray(self.data).save(path)

    def gray(self):
        if self.data.ndim == 2:
            return self.data
        H, W, _ = self.data.shape
        out = np.empty((H, W), dtype=np.uint8)
        _rgb_to_gray(self.data, out)
        return out

    def channels(self):
        if self.data.ndim == 2:
            return [self.data]
        return [self.data[:, :, c] for c in range(self.data.shape[2])]

    @classmethod
    def from_channels(cls, chans):
        if len(chans) == 1:
            return cls(chans[0])
        return cls(np.stack(chans, axis=2))