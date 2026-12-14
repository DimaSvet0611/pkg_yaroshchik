import math
import random
import time
from fractions import Fraction

import raster as R
from raster import Grid

results = []


class Count:
    def __init__(self):
        self.n = 0

    def set_pixel(self, x, y, v):
        self.n += 1


def cells(fn, *args):
    g = Grid(161, 161)
    fn(*args, g)
    return {(x, y): v for x, y, v in g.lit()}


def check(name, expected, got):
    results.append((name, expected, got, expected == got))


def short(v, n=230):
    s = str(v)
    return s if len(s) <= n else s[:n] + "…"


def ref_line(x0, y0, x1, y1):
    dx, dy = x1 - x0, y1 - y0
    out = []
    if dx == 0 and dy == 0:
        return [{(x0, y0)}]
    if abs(dx) >= abs(dy):
        for i in range(abs(dx) + 1):
            x = x0 + i * (1 if dx > 0 else -1)
            v = y0 + Fraction(dy * (x - x0), dx)
            lo = math.floor(v + Fraction(1, 2))
            hi = math.ceil(v - Fraction(1, 2))
            out.append({(x, lo), (x, hi)})
    else:
        for i in range(abs(dy) + 1):
            y = y0 + i * (1 if dy > 0 else -1)
            v = x0 + Fraction(dx * (y - y0), dy)
            lo = math.floor(v + Fraction(1, 2))
            hi = math.ceil(v - Fraction(1, 2))
            out.append({(lo, y), (hi, y)})
    return out


def bad_lines(fn, lines):
    bad = 0
    for l in lines:
        c = cells(fn, *l)
        r = ref_line(*l)
        if len(c) != len(r) or any(not (set(c) & allowed) for allowed in r):
            bad += 1
    return bad


def run():
    results.clear()
    rnd = random.Random(7)
    A, B = (-8, -3), (11, 7)

    exact = [(-8, -3), (-7, -2), (-6, -2), (-5, -1), (-4, -1), (-3, 0), (-2, 0), (-1, 1), (0, 1), (1, 2),
             (2, 2), (3, 3), (4, 3), (5, 4), (6, 4), (7, 5), (8, 5), (9, 6), (10, 6), (11, 7)]
    for name, fn in (("Пошаговый", R.step_line), ("ЦДА", R.dda_line), ("Брезенхем", R.bresenham_line)):
        check(f"{name}: A(-8,-3)-B(11,7)", exact, sorted(cells(fn, *A, *B)))
        check(f"{name}: (0,0)-(5,2)", [(0, 0), (1, 0), (2, 1), (3, 1), (4, 2), (5, 2)], sorted(cells(fn, 0, 0, 5, 2)))
        check(f"{name}: горизонталь (2,4)-(7,4)", [(x, 4) for x in range(2, 8)], sorted(cells(fn, 2, 4, 7, 4)))
        check(f"{name}: вертикаль (3,3)-(3,-1)", [(3, y) for y in range(-1, 4)], sorted(cells(fn, 3, 3, 3, -1)))
        check(f"{name}: диагональ (0,0)-(4,-4)", [(i, -i) for i in range(4, -1, -1)][::-1], sorted(cells(fn, 0, 0, 4, -4)))
        check(f"{name}: точка (2,2)-(2,2)", [(2, 2)], sorted(cells(fn, 2, 2, 2, 2)))

    dirs = [(10, 3), (3, 10), (-3, 10), (-10, 3), (-10, -3), (-3, -10), (3, -10), (10, -3)]
    for name, fn in (("Пошаговый", R.step_line), ("ЦДА", R.dda_line), ("Брезенхем", R.bresenham_line)):
        check(f"{name}: 8 октантов, отклонений от точного эталона", 0,
              bad_lines(fn, [(0, 0, dx, dy) for dx, dy in dirs] + [(dx, dy, 0, 0) for dx, dy in dirs]))
        lines = [tuple(rnd.randint(-50, 50) for _ in range(4)) for _ in range(3000)]
        check(f"{name}: 3000 случайных отрезков, отклонений от эталона", 0, bad_lines(fn, lines))

    check("Ву: (0,0)-(4,1)", {(0, 0): 1.0, (1, 0): 0.75, (1, 1): 0.25, (2, 0): 0.5, (2, 1): 0.5,
                              (3, 0): 0.25, (3, 1): 0.75, (4, 1): 1.0},
          {k: round(v, 9) for k, v in cells(R.wu_line, 0, 0, 4, 1).items()})
    check("Ву: крутой (0,0)-(1,4)", {(0, 0): 1.0, (0, 1): 0.75, (1, 1): 0.25, (0, 2): 0.5, (1, 2): 0.5,
                                    (0, 3): 0.25, (1, 3): 0.75, (1, 4): 1.0},
          {k: round(v, 9) for k, v in cells(R.wu_line, 0, 0, 1, 4).items()})
    check("Ву: горизонталь без размытия", {(x, 2): 1.0 for x in range(-5, 6)},
          {k: round(v, 9) for k, v in cells(R.wu_line, -5, 2, 5, 2).items()})

    check("Окружность R=0", [(0, 0)], sorted(cells(R.bresenham_circle, 0, 0, 0)))
    check("Окружность R=1", [(-1, 0), (0, -1), (0, 1), (1, 0)], sorted(cells(R.bresenham_circle, 0, 0, 1)))
    c3 = {(0, 3), (1, 3), (2, 2), (3, 1), (3, 0)}
    exp3 = sorted({(sx * x, sy * y) for x, y in c3 | {(y, x) for x, y in c3} for sx in (1, -1) for sy in (1, -1)})
    check("Окружность R=3 (16 клеток)", exp3, sorted(cells(R.bresenham_circle, 0, 0, 3)))
    c10 = cells(R.bresenham_circle, 0, 0, 10)
    check("Окружность R=10: октант 0 <= x <= y",
          [(0, 10), (1, 10), (2, 10), (3, 10), (4, 9), (5, 9), (6, 8), (7, 7)],
          sorted(p for p in c10 if 0 <= p[0] <= p[1]))
    check("Окружность R=10: всего клеток", 56, len(c10))
    check("Окружность со смещённым центром (5,-3), R=2", sorted((5 + x, -3 + y) for x, y in cells(R.bresenham_circle, 0, 0, 2)),
          sorted(cells(R.bresenham_circle, 5, -3, 2)))

    check("cp_word(5,2)", "ssdsd", R.cp_word(5, 2))
    check("cp_word(19,10)", "sd" * 9 + "d", R.cp_word(19, 10))
    check("cp_word(4,0)", "ssss", R.cp_word(4, 0))
    check("cp_word(4,4)", "dddd", R.cp_word(4, 4))
    check("cp_word(1,1)", "d", R.cp_word(1, 1))

    check("Кастл-Питвей: (0,0)-(5,2)", [(0, 0), (1, 0), (2, 0), (3, 1), (4, 1), (5, 2)], sorted(cells(R.cp_line, 0, 0, 5, 2)))
    check("Кастл-Питвей: A(-8,-3)-B(11,7)",
          [(-8, -3), (-7, -3), (-6, -2), (-5, -2), (-4, -1), (-3, -1), (-2, 0), (-1, 0), (0, 1), (1, 1),
           (2, 2), (3, 2), (4, 3), (5, 3), (6, 4), (7, 4), (8, 5), (9, 5), (10, 6), (11, 7)],
          sorted(cells(R.cp_line, *A, *B)))

    e32 = {(0, 2), (1, 2), (2, 1), (3, 0)}
    check("Эллипс a=3, b=2 (12 клеток)",
          sorted({(sx * x, sy * y) for x, y in e32 for sx in (1, -1) for sy in (1, -1)}),
          sorted(cells(R.cp_ellipse, 0, 0, 3, 2)))
    check("Эллипс a=14, b=8: первый квадрант",
          [(0, 8), (1, 8), (2, 8), (3, 8), (4, 8), (5, 7), (6, 7), (7, 7), (8, 7), (9, 6), (10, 6), (11, 5),
           (12, 4), (13, 3), (14, 0), (14, 1), (14, 2)],
          sorted(p for p in cells(R.cp_ellipse, 0, 0, 14, 8) if p[0] >= 0 and p[1] >= 0))
    lines = []
    passed = 0
    for name, expected, got, ok_item in results:
        status = "OK" if ok_item else "FAIL"
        lines.append(f"[{status}] {name}")
        if ok_item:
            passed += 1
        else:
            lines.append(f"  ожидалось: {short(expected)}")
            lines.append(f"  получено:  {short(got)}")

    ok = passed == len(results)
    lines.append(f"\nИтого: {passed}/{len(results)} пройдено")
    return "\n".join(lines), ok

if __name__ == "__main__":
    text, ok = run()
    print(text)
    raise SystemExit(0 if ok else 1)
