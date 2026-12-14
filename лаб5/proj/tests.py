import math
import random
import algos as al

W = (0, 0, 10, 10)

CASES = [
    ("Внутри окна", (2, 3, 8, 7), (2, 3, 8, 7)),
    ("Целиком снаружи", (-5, 2, -1, 9), None),
    ("Пересекает окно", (-5, 5, 15, 5), (0, 5, 10, 5)),
    ("На левой границе (выступает)", (0, -5, 0, 15), (0, 0, 0, 10)),
    ("На верхней границе (выступает)", (-3, 10, 13, 10), (0, 10, 10, 10)),
    ("На границе целиком", (0, 2, 0, 8), (0, 2, 0, 8)),
    ("Точка в вершине (0, 0)", (0, 0, 0, 0), (0, 0, 0, 0)),
    ("Точка в вершине (10, 10)", (10, 10, 10, 10), (10, 10, 10, 10)),
    ("Точка снаружи у вершины", (-1, -1, -1, -1), None),
    ("Касание вершины", (-5, 5, 5, -5), (0, 0, 0, 0)),
    ("Диагональ через две вершины", (-5, -5, 15, 15), (0, 0, 10, 10)),
    ("Параллельно границе снаружи", (-2, 11, 12, 11), None),
    ("Вертикальный отрезок", (5, -5, 5, 15), (5, 0, 5, 10)),
    ("Выход за границу на ε/2", (-5e-8, 5, 5, 5), (0, 5, 5, 5)),
    ("Из вершины наружу", (10, 10, 15, 15), (10, 10, 10, 10)),
]

U = [(0, 0), (14, 0), (14, 10), (10, 10), (10, 4), (4, 4), (4, 10), (0, 10)]
HOLE = [(1.5, 6), (3, 6), (3, 8), (1.5, 8)]
PENT = [(7 + 6 * math.cos(math.radians(90 + 144 * i)), 6 + 6 * math.sin(math.radians(90 + 144 * i))) for i in range(5)]
DIAMOND = [(5, -1), (11, 5), (5, 11), (-1, 5)]
WIN = [(2, 2), (8, 2), (8, 8), (2, 8)]
POLY_CASES = [
    ("Вогнутая U-фигура, распад на 2 части", [U], [(1, 5), (13, 5), (13, 9), (1, 9)]),
    ("U-фигура с дырой внутри окна", [U, HOLE], [(1, 5), (13, 5), (13, 9), (1, 9)]),
    ("Окно целиком внутри дыры", [[(0, 0), (20, 0), (20, 20), (0, 20)], [(2, 2), (18, 2), (18, 18), (2, 18)]], [(5, 5), (9, 5), (9, 9), (5, 9)]),
    ("Самопересекающаяся звезда", [PENT], [(3, 3), (11, 3), (11, 9), (3, 9)]),
    ("Рёбра проходят через вершины окна", [DIAMOND], WIN),
    ("Многоугольник целиком внутри окна", [[(3, 3), (6, 3), (5, 6)]], WIN),
    ("Окно целиком внутри многоугольника", [[(-5, -5), (15, -5), (15, 15), (-5, 15)]], WIN),
    ("Вершина многоугольника на ребре окна", [[(2, 5), (5, 0), (8, 5), (5, 10)]], WIN),
    ("Окно – выпуклый шестиугольник", [U], [(4, 1), (10, 1), (14, 5), (10, 9), (4, 9), (0, 5)]),
]


def same(a, b, tol=1e-5):
    if a is None or b is None:
        return a is None and b is None
    return all(abs(x - y) < tol for x, y in zip(a, b))


def show(s):
    if s is None:
        return "пусто"
    f = lambda v: f"{v:g}"
    if abs(s[0] - s[2]) < 1e-6 and abs(s[1] - s[3]) < 1e-6:
        return f"точка ({f(round(s[0], 6))}; {f(round(s[1], 6))})"
    return f"({f(round(s[0], 6))}; {f(round(s[1], 6))})–({f(round(s[2], 6))}; {f(round(s[3], 6))})"


def segment_results():
    edges = al.prepare(al.rect_poly(W))
    algos = [
        lambda s: al.midpoint(s, W),
        lambda s: al.cyrus_beck(s, edges),
    ]
    rows = []
    for name, s, exp in CASES:
        rows.append((name, show(s), show(exp), [same(f(s), exp) for f in algos]))
    return rows


def star(cx, cy, n, r1, r2, rnd):
    return [(cx + rnd.uniform(r1, r2) * math.cos(2 * math.pi * i / n), cy + rnd.uniform(r1, r2) * math.sin(2 * math.pi * i / n)) for i in range(n)]


def check_polygon(rings, clip, rnd, count=300):
    res = al.weiler_atherton(rings, clip)
    edges = al.prepare(clip)
    xs = [p[0] for p in clip]
    ys = [p[1] for p in clip]
    bad = 0
    for _ in range(count):
        p = (rnd.uniform(min(xs), max(xs)), rnd.uniform(min(ys), max(ys)))
        want = al.inside_rings(p, rings) and al.inside_closed(p, edges)
        got = sum(al.inside_rings(p, [l]) for l in res) % 2 == 1
        bad += want != got
    return bad, res


def polygon_results():
    rnd = random.Random(5)
    rows = []
    for name, rings, clip in POLY_CASES:
        bad, res = check_polygon(rings, clip, rnd)
        rows.append((name, len(res), bad))
    return rows


def random_check(trials, progress=None):
    rnd = random.Random(11)
    total = bad_total = 0
    for i in range(trials):
        rings = [star(rnd.uniform(3, 9), rnd.uniform(3, 9), rnd.randint(5, 14), 1, 9, rnd)]
        if rnd.random() < 0.3:
            rings.append(star(6, 6, rnd.randint(3, 6), 0.5, 2.5, rnd))
        x0, y0 = rnd.uniform(0, 6), rnd.uniform(0, 6)
        clip = [(x0, y0), (x0 + rnd.uniform(2, 8), y0), (x0 + rnd.uniform(2, 8), y0 + rnd.uniform(2, 8)), (x0, y0 + rnd.uniform(2, 8))]
        if al.is_convex(clip):
            bad, _ = check_polygon(rings, clip, rnd, 60)
            total += 1
            bad_total += bad > 0
        if progress:
            progress(i + 1, total, bad_total)
    return total, bad_total


def crosses(a, b, c, d):
    def o(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    def on(p, q, r):
        return o(p, q, r) == 0 and min(p[0], q[0]) <= r[0] <= max(p[0], q[0]) and min(p[1], q[1]) <= r[1] <= max(p[1], q[1])

    if o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0:
        return True
    return on(a, b, c) or on(a, b, d) or on(c, d, a) or on(c, d, b)


def is_simple(ring):
    n = len(ring)
    if len(set(ring)) < n:
        return False
    for i in range(n):
        for j in range(i + 1, n):
            if j == i + 1 or (i == 0 and j == n - 1):
                continue
            if crosses(ring[i], ring[(i + 1) % n], ring[j], ring[(j + 1) % n]):
                return False
    return True


GRID_CLIPS = [[(2, 2), (7, 2), (7, 6), (2, 6)], [(3, 1), (7, 3), (6, 7), (2, 5)], [(1, 4), (4, 1), (8, 4), (4, 8)]]


def grid_check(trials):
    rnd = random.Random(99)
    total = bad_total = 0
    for it in range(trials):
        ring = [(rnd.randint(0, 8), rnd.randint(0, 8)) for _ in range(rnd.randint(3, 8))]
        if al.area(ring) == 0 or not is_simple(ring):
            continue
        bad, _ = check_polygon([ring], GRID_CLIPS[it % 3], rnd, 40)
        total += 1
        bad_total += bad > 0
    return total, bad_total
