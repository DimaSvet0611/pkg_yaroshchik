import struct
import os

SIGNATURES = [
    ('bmp', b'BM'),
    ('png', b'\x89PNG\r\n\x1a\n'),
    ('gif', b'GIF87a'),
    ('gif', b'GIF89a'),
    ('jpeg', b'\xff\xd8'),
    ('tiff', b'II*\x00'),
    ('tiff', b'MM\x00*'),
]

EXT_TO_FORMAT = {
    '.jpg': 'jpeg', '.jpeg': 'jpeg', '.gif': 'gif', '.tif': 'tiff',
    '.tiff': 'tiff', '.bmp': 'bmp', '.png': 'png', '.pcx': 'pcx',
}


A4_W_IN, A4_H_IN = 210 / 25.4, 297 / 25.4

def estimate_dpi_a4(w, h):
    if w <= 0 or h <= 0:
        return 'не определено'
    sw, sh = (A4_H_IN, A4_W_IN) if w > h else (A4_W_IN, A4_H_IN)
    d = round(max(w / sw, h / sh))
    return f'{d} x {d} (расчётное, по A4)'

class CorruptedFile(Exception):
    pass


def detect_format(head: bytes):
    for fmt, sig in SIGNATURES:
        if head.startswith(sig):
            return fmt
    if len(head) >= 4 and head[0] == 0x0A and head[1] in (0, 2, 3, 4, 5) and head[2] in (0, 1):
        return 'pcx'
    return None


def parse_bmp(f, filesize):
    head = f.read(54)
    if len(head) < 54 or head[:2] != b'BM':
        raise CorruptedFile("нет сигнатуры 'BM' или заголовок обрезан")
    bf_size, = struct.unpack_from('<I', head, 2)
    w, = struct.unpack_from('<i', head, 18)
    h, = struct.unpack_from('<i', head, 22)
    bpp, = struct.unpack_from('<H', head, 28)
    compression, = struct.unpack_from('<I', head, 30)
    ppm_x, = struct.unpack_from('<i', head, 38)
    comp_map = {0: 'BI_RGB (без сжатия)', 1: 'BI_RLE8', 2: 'BI_RLE4',
                3: 'BI_BITFIELDS', 4: 'BI_JPEG', 5: 'BI_PNG'}
    dpi = round(ppm_x * 0.0254) if ppm_x > 0 else None
    if abs(bf_size - filesize) > 4:
        raise CorruptedFile(
            f"заявленный в заголовке размер файла ({bf_size}) не совпадает "
            f"с реальным ({filesize}) — файл обрезан или повреждён")
    return {
        'width': w, 'height': abs(h), 'dpi': f'{dpi} x {dpi}' if dpi else 'не задано (0)',
        'depth': f'{bpp} бит/пиксель' + (' (палитра)' if bpp <= 8 else ''),
        'compression': comp_map.get(compression, f'код {compression}'),
    }


_PNG_SIG = b'\x89PNG\r\n\x1a\n'
_IEND_TAIL = bytes.fromhex('49454e44ae426082')


def parse_png(f, filesize):
    f.seek(0)
    head = f.read(33)
    if len(head) < 33 or head[:8] != _PNG_SIG or head[12:16] != b'IHDR':
        raise CorruptedFile("нет сигнатуры PNG или чанка IHDR")
    w, h = struct.unpack_from('>II', head, 16)
    bit_depth, color_type = head[24], head[25]
    filter_method = head[27]
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(color_type, 1)
    bpp = bit_depth * channels

    dpi = None
    f.seek(8)
    buf = f.read(min(filesize, 65536))
    rel = 0
    while rel + 8 <= len(buf):
        length, ctype = struct.unpack_from('>I4s', buf, rel)
        if ctype == b'pHYs' and rel + 8 + 9 <= len(buf):
            ppu_x, _ppu_y, unit = struct.unpack_from('>IIB', buf, rel + 8)
            if unit == 1:
                dpi = round(ppu_x * 0.0254)
        if ctype == b'IEND':
            break
        rel += 8 + length + 4

    f.seek(max(0, filesize - 8))
    tail = f.read(8)
    if tail != _IEND_TAIL:
        raise CorruptedFile("отсутствует корректный завершающий чанк IEND")

    return {
        'width': w, 'height': h,
        'dpi': f'{dpi} x {dpi}' if dpi else 'не задано (нет pHYs)',
        'depth': f'{bpp} бит/пиксель ({bit_depth} на канал x{channels})',
        'compression': f'Deflate (RFC 1950, фильтр {filter_method})',
    }


def parse_gif(f, filesize):
    head = f.read(13)
    if len(head) < 13 or head[:6] not in (b'GIF87a', b'GIF89a'):
        raise CorruptedFile("нет сигнатуры GIF87a/GIF89a")
    w, h = struct.unpack_from('<HH', head, 6)
    packed = head[10]
    gct_flag = (packed >> 7) & 1
    gct_bits = (packed & 0x07) + 1
    colors = (1 << gct_bits) if gct_flag else 0

    f.seek(max(0, filesize - 1))
    trailer = f.read(1)
    if trailer != b'\x3b':
        raise CorruptedFile("отсутствует GIF Trailer (0x3B) в конце файла")

    return {
        'width': w, 'height': h, 'dpi': estimate_dpi_a4(w, h),
        'depth': f'{gct_bits} бит (палитра, {colors} цветов)' if gct_flag else 'нет глобальной палитры',
        'compression': 'LZW (стандарт GIF)',
    }


def parse_pcx(f, filesize):
    head = f.read(128)
    if len(head) < 128 or head[0] != 0x0A:
        raise CorruptedFile("нет сигнатуры PCX (0x0A) или заголовок обрезан")
    encoding, bpp1 = head[2], head[3]
    xmin, ymin, xmax, ymax = struct.unpack_from('<HHHH', head, 4)
    hdpi, vdpi = struct.unpack_from('<HH', head, 12)
    nplanes = head[65]
    if xmax < xmin or ymax < ymin or nplanes == 0 or nplanes > 4 or bpp1 not in (1, 2, 4, 8):
        raise CorruptedFile("нарушена согласованность полей заголовка PCX")
    w, h = xmax - xmin + 1, ymax - ymin + 1
    dpi_str = f'{hdpi} x {vdpi}' if (hdpi > 0 and vdpi > 0) else estimate_dpi_a4(w, h)
    return {
        'width': w, 'height': h, 'dpi': dpi_str,
        'depth': f'{bpp1 * nplanes} бит/пиксель ({bpp1} x {nplanes} плоск.)',
        'compression': 'RLE' if encoding == 1 else 'без сжатия',
    }


_TIFF_TYPE_SIZE = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8}
_TIFF_COMPRESSION = {
    1: 'без сжатия', 2: 'CCITT Group 3 (1D)', 3: 'CCITT Group 3 (Fax)',
    4: 'CCITT Group 4', 5: 'LZW', 6: 'старый JPEG', 7: 'JPEG',
    8: 'Deflate (Adobe)', 32773: 'PackBits',
}


def _tiff_read_value(f, endian, tag_type, count, value_off, filesize):
    size = _TIFF_TYPE_SIZE.get(tag_type, 1)
    total = size * count
    fmt_char = {1: 'B', 2: 'c', 3: 'H', 4: 'I', 6: 'b', 7: 'B', 8: 'h', 9: 'i', 11: 'f', 12: 'd'}.get(tag_type)
    
    if total <= 4:
        data = struct.pack('<I' if endian == '<' else '>I', value_off)[:total]
    else:
        if value_off + total > filesize:
            raise CorruptedFile("смещение тега TIFF выходит за пределы файла")
        f.seek(value_off)
        data = f.read(total)
        if len(data) < total:
            raise CorruptedFile("не удалось прочитать значение тега TIFF (файл обрезан)")

    if tag_type == 5 or tag_type == 10: 
        vals = []
        for i in range(count):
            num, den = struct.unpack_from(endian + ('II' if tag_type == 5 else 'ii'), data, i * 8)
            vals.append(num / den if den else 0)
        return vals[0] if count == 1 else vals
    if tag_type == 2:
        return data[:total].split(b'\x00')[0].decode('ascii', 'replace')
    if fmt_char:
        vals = list(struct.unpack_from(endian + fmt_char * count, data, 0))
        return vals[0] if count == 1 else vals
    return data


def parse_tiff(f, filesize):
    f.seek(0)
    head = f.read(8)
    if len(head) < 8 or head[:2] not in (b'II', b'MM'):
        raise CorruptedFile("нет сигнатуры TIFF (II/MM)")
    endian = '<' if head[:2] == b'II' else '>'
    magic, = struct.unpack_from(endian + 'H', head, 2)
    if magic != 42:
        raise CorruptedFile("неверный magic number TIFF (ожидалось 42)")
    ifd_off, = struct.unpack_from(endian + 'I', head, 4)
    if ifd_off + 2 > filesize:
        raise CorruptedFile("смещение IFD выходит за пределы файла")

    f.seek(ifd_off)
    count_bytes = f.read(2)
    if len(count_bytes) < 2:
        raise CorruptedFile("не удалось прочитать количество записей IFD")
    count, = struct.unpack_from(endian + 'H', count_bytes, 0)

    ifd_data_size = count * 12 + 4
    if ifd_off + 2 + ifd_data_size > filesize:
        raise CorruptedFile("запись IFD выходит за пределы файла")

    ifd_buf = f.read(count * 12)
    tags = {}
    for i in range(count):
        eo = i * 12
        if eo + 12 > len(ifd_buf):
            break
        tag, ttype, tcount = struct.unpack_from(endian + 'HHI', ifd_buf, eo)
        value_off = struct.unpack_from(endian + 'I', ifd_buf, eo + 8)[0]
        try:
            tags[tag] = _tiff_read_value(f, endian, ttype, tcount, value_off, filesize)
        except (struct.error, IndexError, CorruptedFile):
            tags[tag] = None

    w, h = tags.get(256), tags.get(257)
    if not w or not h:
        raise CorruptedFile("в IFD отсутствуют теги ImageWidth/ImageLength")
    bps = tags.get(258, 1)
    bps = bps[0] if isinstance(bps, list) else bps
    spp = tags.get(277, 1)
    comp = _TIFF_COMPRESSION.get(tags.get(259), f"код {tags.get(259)}")
    xres = tags.get(282)
    yres = tags.get(283, xres)
    unit = tags.get(296, 2)
    if xres and xres > 0:
        k = 2.54 if unit == 3 else 1
        dpi_str = f'{round(xres * k)} x {round(yres * k)}'
        if unit == 3:
            dpi_str += ' (из точек/см)'
    else:
        dpi_str = estimate_dpi_a4(w, h)
    return {
        'width': w, 'height': h, 'dpi': dpi_str,
        'depth': f'{bps * spp} бит/пиксель ({bps} x {spp} канал(ов), всего тегов: {len(tags)})',
        'compression': comp,
    }

_SOF_NAMES = {
    0xC0: 'Baseline DCT', 0xC1: 'Extended sequential DCT',
    0xC2: 'Progressive DCT', 0xC3: 'Lossless (sequential)',
}


def parse_jpeg(f, filesize):
    f.seek(0)
    buf = f.read(min(filesize, 1 << 19))
    if len(buf) < 4 or buf[0:2] != b'\xff\xd8':
        raise CorruptedFile("нет маркера SOI (FFD8)")

    f.seek(max(0, filesize - 2))
    if f.read(2) != b'\xff\xd9':
        raise CorruptedFile("отсутствует маркер EOI (FFD9) в конце файла")

    off = 2
    dpi_str = 'не задано'
    while off < len(buf) - 3:
        if buf[off] != 0xFF:
            off += 1
            continue
        marker = buf[off + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            off += 2
            continue
        if marker == 0xD9:
            break
        length, = struct.unpack_from('>H', buf, off + 2)
        if marker == 0xE0 and buf[off + 4:off + 9] == b'JFIF\x00':
            units = buf[off + 11]
            xd, yd = struct.unpack_from('>HH', buf, off + 12)
            if units == 1:
                dpi_str = f'{xd} x {yd}'
            elif units == 2:
                dpi_str = f'{round(xd*2.54)} x {round(yd*2.54)} (из dots/cm)'
            else:
                dpi_str = 'не задано (только соотношение сторон)'
        if marker in _SOF_NAMES:
            precision = buf[off + 4]
            h, w = struct.unpack_from('>HH', buf, off + 5)
            nc = buf[off + 9]
            if dpi_str == 'не задано' or 'только соотношение сторон' in dpi_str:
                dpi_val = estimate_dpi_a4(w, h)
            else:
                dpi_val = dpi_str
            return {
                'width': w, 'height': h, 'dpi': dpi_val,
                'depth': f'{precision * nc} бит/пиксель ({precision} x {nc} канал(ов))',
                'compression': f'JPEG ({_SOF_NAMES[marker]})',
            }
        off += 2 + length
    raise CorruptedFile(f"маркер SOF не найден в первых {len(buf)} байтах")


PARSERS = {
    'bmp': parse_bmp, 'png': parse_png, 'gif': parse_gif,
    'pcx': parse_pcx, 'tiff': parse_tiff, 'jpeg': parse_jpeg,
}

HEAD_PROBE = 8


def read_metadata(path: str):
    ext = os.path.splitext(path)[1].lower()
    expected = EXT_TO_FORMAT.get(ext)
    try:
        filesize = os.path.getsize(path)
        with open(path, 'rb') as f:
            head = f.read(HEAD_PROBE)
            real_fmt = detect_format(head)
            if real_fmt is None:
                return {'ok': False, 'format': expected or '?',
                        'error': 'сигнатура не распознана (возможно, это не изображение)'}
            f.seek(0)
            info = PARSERS[real_fmt](f, filesize)
        mismatch = expected is not None and expected != real_fmt
        info.update({'ok': True, 'format': real_fmt,
                     'ext_mismatch': mismatch,
                     'note': (f'расширение "{ext}" не соответствует содержимому '
                              f'(реально: {real_fmt})') if mismatch else ''})
        return info
    except CorruptedFile as e:
        return {'ok': False, 'format': expected or '?', 'error': f'файл повреждён: {e}'}
    except Exception as e:
        return {'ok': False, 'format': expected or '?', 'error': f'ошибка чтения: {e}'}
