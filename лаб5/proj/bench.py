import os
import time
import numpy as np
import algos as al
import tests as t


def segment_tests():
    print("Тесты отрезков (окно 0 0 10 10): СТ, СБ")
    bad = 0
    for name, seg, exp, flags in t.segment_results():
        bad += flags.count(False)
        print(f"{name:34s}", *["OK" if f else "FAIL" for f in flags])
    print("Ошибок:", bad)


def polygon_tests():
    print("\nТесты многоугольников (проверка по 300 случайным точкам)")
    for name, n, bad in t.polygon_results():
        print(f"{name:42s} контуров: {n}  расхождений: {bad}")
    total, bad = t.random_check(1500)
    print(f"Случайных пар многоугольник/окно: {total}, с расхождениями: {bad}")
    total, bad = t.grid_check(30000)
    print(f"Простых многоугольников на целочисленной сетке: {total}, с расхождениями: {bad}")


def random_segments(n, size, length, seed=1):
    rng = np.random.default_rng(seed)
    p = rng.uniform(0, size, (n, 2))
    d = rng.uniform(-length, length, (n, 2))
    return np.hstack([p, p + d])


def op_statistics():
    segs = random_segments(100000, 1000, 400, 3)
    w = (300, 300, 700, 700)
    edges = al.prepare(al.rect_poly(w))
    print("\nСтатистика операций (100000 отрезков, окно 400x400)")
    ops = {"half": 0}
    vis = 0
    for s in segs[:20000].tolist():
        vis += al.midpoint(s, w, ops) is not None
    print(f"Средняя точка: делений пополам на отрезок {ops['half'] / 20000:.1f}, видимых {vis} из 20000")
    ops = {"mul": 0, "div": 0}
    vis = 0
    for s in segs.tolist():
        vis += al.cyrus_beck(s, edges, ops) is not None
    print(f"Сайрус-Бек: умножений {ops['mul']}, делений {ops['div']}, видимых {vis} из 100000")


def timing(f, repeat=1):
    t = time.perf_counter_ns()
    for _ in range(repeat):
        r = f()
    return (time.perf_counter_ns() - t) / repeat / 1e6, r


def big_data():
    out = {}
    segs = random_segments(500000, 5000, 12)
    lo, hi = al.bounds(segs)
    w = (2000, 2000, 2800, 2500)
    rect = al.rect_poly(w)
    edges = al.prepare(rect)
    print("\nБольшие данные: 500000 отрезков, окно 800x500")
    lst = segs.tolist()
    t0, r0 = timing(lambda: [al.midpoint(s, w) for s in lst])
    print(f"Python, средняя точка, перебор: {t0:.0f} мс")
    out["mid"] = t0
    t1, _ = timing(lambda: [al.cyrus_beck(s, edges) for s in lst])
    print(f"Python, Сайрус-Бек, перебор: {t1:.0f} мс")
    out["cb"] = t1
    t2, r1 = timing(lambda: al.cyrus_beck_np(segs, edges), 3)
    print(f"NumPy, Сайрус-Бек без отбраковки: {t2:.1f} мс")
    out["np"] = t2
    t3, r2 = timing(lambda: al.clip_array(segs, lo, hi, rect), 5)
    print(f"NumPy + AABB + Сайрус-Бек: {t3:.1f} мс, видимых {len(r2)}")
    out["aabb"] = t3
    t4, _ = timing(lambda: al.aabb_bits(lo, hi, w), 5)
    print(f"Только построение масок AABB: {t4:.1f} мс")
    vis_mid = sum(r is not None for r in r0)
    print("Видимых у средней точки:", vis_mid)
    return out


def hexagon(w):
    cx, cy = (w[0] + w[2]) / 2, (w[1] + w[3]) / 2
    rx, ry = (w[2] - w[0]) / 2, (w[3] - w[1]) / 2
    return [(cx - rx / 2, cy - ry), (cx + rx / 2, cy - ry), (cx + rx, cy), (cx + rx / 2, cy + ry), (cx - rx / 2, cy + ry), (cx - rx, cy)]


def density():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    os.makedirs("charts", exist_ok=True)
    rnd = np.random.default_rng(7)
    wins = []
    for _ in range(20):
        x, y = rnd.uniform(0, 4000, 2)
        wins.append((x, y, x + 800, y + 500))
    sizes = [50000, 100000, 250000, 500000, 1000000]
    full, pre = [], []
    print("\nПлотность данных (мир 5000x5000), шестиугольное окно")
    for n in sizes:
        s = random_segments(n, 5000, 12, 2)
        l, h = al.bounds(s)
        t0 = time.perf_counter_ns()
        for w in wins:
            al.cyrus_beck_np(s, al.prepare(hexagon(w)))
        full.append((time.perf_counter_ns() - t0) / len(wins) / 1e6)
        t0 = time.perf_counter_ns()
        for w in wins:
            al.clip_array(s, l, h, hexagon(w))
        pre.append((time.perf_counter_ns() - t0) / len(wins) / 1e6)
        print(f"{n:8d}: без отбраковки {full[-1]:.2f} мс, с AABB {pre[-1]:.2f} мс")
    plt.figure(figsize=(7, 4))
    plt.plot(sizes, full, "o-", label="Сайрус-Бек без отбраковки")
    plt.plot(sizes, pre, "s-", label="AABB + Сайрус-Бек")
    plt.xlabel("Число отрезков")
    plt.ylabel("Время отсечения, мс")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.savefig("charts/density.png", dpi=150)
    plt.close()


if __name__ == "__main__":
    segment_tests()
    polygon_tests()
    op_statistics()
    big_data()
    density()
