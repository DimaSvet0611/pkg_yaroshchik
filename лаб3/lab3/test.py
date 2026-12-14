from filters import smooth_image
from histogram import calc_histogram, calc_stats
from pixelbuffer import ImageBuffer
from thresholding import apply_threshold

# Загрузка
buf = ImageBuffer.from_file('изображение.png')

# 1. Grayscale
gray = buf.gray()
ImageBuffer(gray).save('res_gray.png')

# 2. Фильтрация
box_smooth = smooth_image(buf, kind='box', radius=2, sigma=1.0, edge='reflect')
box_smooth.save('res_box.png')

gauss_smooth = smooth_image(
    buf, kind='gauss', radius=2, sigma=1.2, edge='reflect'
)
gauss_smooth.save('res_gauss.png')

# 3. Статистика гистограммы
h = calc_histogram(gray)
mean, std, lo, hi = calc_stats(h)
print(f'Статистика: Mean={mean:.2f}, Std={std:.2f}, Min={lo}, Max={hi}')

# 4. Бинаризация
apply_threshold(buf, method='niblack', radius=15, edge='reflect').save(
    'res_niblack.png'
)
apply_threshold(buf, method='sauvola', radius=15, edge='reflect').save(
    'res_sauvola.png'
)
apply_threshold(buf, method='bradley', radius=15, edge='reflect').save(
    'res_bradley.png'
)