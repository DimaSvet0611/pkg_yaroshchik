# Растровые алгоритмы, виртуальный растр и бенчмарк (ЛР 4)
import gc
import math
import random
import time


class Grid:
    """Виртуальный растр: массив интенсивностей 0..1.
    Центр массива - точка (0, 0), ось Y направлена вверх."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.ox, self.oy = w // 2, h // 2
        self.data = [0.0] * (w * h)
        self.count = 0  # сколько раз set_pixel попал в растр

    def set_pixel(self, x, y, v):
        i, j = x + self.ox, y + self.oy
        if 0 <= i < self.w and 0 <= j < self.h:
            self.count += 1
            k = j * self.w + i
            if v > self.data[k]:
                self.data[k] = v

    def clear(self):
        self.data = [0.0] * (self.w * self.h)
        self.count = 0

    def get(self, x, y):
        i, j = x + self.ox, y + self.oy
        if 0 <= i < self.w and 0 <= j < self.h:
            return self.data[j * self.w + i]
        return 0.0

    def lit(self):
        """Список закрашенных ячеек (x, y, интенсивность)."""
        return [(k % self.w - self.ox, k // self.w - self.oy, v)
                for k, v in enumerate(self.data) if v > 0]


class Null:
    """Приёмник, который ничего не делает (для замера самого алгоритма)."""
    count = 0

    def set_pixel(self, x, y, v):
        pass

    def clear(self):
        pass


def rnd(v):
    return math.floor(v + 0.5)


# ---------- отрезки ----------

def step_line(x0, y0, x1, y1, g):
    dx, dy = x1 - x0, y1 - y0
    if dx == 0 and dy == 0:
        g.set_pixel(x0, y0, 1)
    elif abs(dx) >= abs(dy):
        k = dy / dx
        b = y0 - k * x0
        s = 1 if dx > 0 else -1
        for x in range(x0, x1 + s, s):
            g.set_pixel(x, rnd(k * x + b), 1)
    else:
        k = dx / dy
        b = x0 - k * y0
        s = 1 if dy > 0 else -1
        for y in range(y0, y1 + s, s):
            g.set_pixel(rnd(k * y + b), y, 1)


def dda_line(x0, y0, x1, y1, g):
    dx, dy = x1 - x0, y1 - y0
    n = max(abs(dx), abs(dy))
    if n == 0:
        g.set_pixel(x0, y0, 1)
        return
    sx, sy = dx / n, dy / n
    x, y = x0, y0
    for _ in range(n + 1):
        g.set_pixel(rnd(x), rnd(y), 1)
        x += sx
        y += sy


def bresenham_line(x0, y0, x1, y1, g):
    # работает во всех октантах: ведущая ось - та, где отрезок длиннее
    dx, dy = abs(x1 - x0), abs(y1 - y0)
    sx = 1 if x1 >= x0 else -1
    sy = 1 if y1 >= y0 else -1
    x, y = x0, y0
    if dx >= dy:
        e = 2 * dy - dx
        for _ in range(dx + 1):
            g.set_pixel(x, y, 1)
            if e > 0:
                y += sy
                e -= 2 * dx
            e += 2 * dy
            x += sx
    else:
        e = 2 * dx - dy
        for _ in range(dy + 1):
            g.set_pixel(x, y, 1)
            if e > 0:
                x += sx
                e -= 2 * dy
            e += 2 * dx
            y += sy


def wu_line(x0, y0, x1, y1, g):
    steep = abs(y1 - y0) > abs(x1 - x0)
    if steep:
        x0, y0, x1, y1 = y0, x0, y1, x1
    if x0 > x1:
        x0, x1, y0, y1 = x1, x0, y1, y0
    grad = (y1 - y0) / (x1 - x0) if x1 != x0 else 0

    def put(a, b, v):
        if steep:
            g.set_pixel(b, a, v)
        else:
            g.set_pixel(a, b, v)

    for x in range(x0, x1 + 1):
        y = y0 + grad * (x - x0)
        iy = math.floor(y + 1e-9)
        f = max(0.0, y - iy)          # дробная часть = прозрачность второго пикселя
        put(x, iy, 1 - f)
        if f > 1e-9:
            put(x, iy + 1, f)


def cp_word(m, n):
    """Слово Кастла-Питвея: m шагов по ведущей оси, n из них диагональные.
    s - шаг по ведущей оси, d - диагональный шаг."""
    a, b = "s", "d"
    ma, mb = m - n, n
    if ma == 0:
        return b * mb
    if mb == 0:
        return a * ma
    while ma != mb:
        if ma > mb:
            b = a + b
            ma -= mb
        else:
            a = a + b
            mb -= ma
    return (a + b) * ma


def cp_line(x0, y0, x1, y1, g):
    dx, dy = x1 - x0, y1 - y0
    sx = 1 if dx >= 0 else -1
    sy = 1 if dy >= 0 else -1
    xlead = abs(dx) >= abs(dy)
    m, n = max(abs(dx), abs(dy)), min(abs(dx), abs(dy))
    x, y = x0, y0
    g.set_pixel(x, y, 1)
    for c in cp_word(m, n):
        if xlead:
            x += sx
            if c == "d":
                y += sy
        else:
            y += sy
            if c == "d":
                x += sx
        g.set_pixel(x, y, 1)


# ---------- кривые ----------

def bresenham_circle(cx, cy, r, g):
    x, y = 0, r
    d = 3 - 2 * r
    while x <= y:
        nx, ny = -x, -y
        for px, py in ((x, y), (y, x), (nx, y), (ny, x), (x, ny), (y, nx), (nx, ny), (ny, nx)):
            g.set_pixel(cx + px, cy + py, 1)
        if d < 0:
            d += 4 * x + 6
        else:
            d += 4 * (x - y) + 10
            y -= 1
        x += 1


def cp_ellipse(cx, cy, a, b, g):
    """Эллипс x^2/a^2 + y^2/b^2 = 1, только целые числа.
    Шаг s - прямой, d - диагональный; выбор по знаку D (умножено на 4)."""
    a2, b2 = a * a, b * b

    def put(x, y):
        g.set_pixel(cx + x, cy + y, 1)
        g.set_pixel(cx - x, cy + y, 1)
        g.set_pixel(cx + x, cy - y, 1)
        g.set_pixel(cx - x, cy - y, 1)

    x, y = 0, b
    D = 4 * b2 + a2 * (1 - 4 * b)
    put(x, y)
    while 2 * b2 * (x + 1) < a2 * (2 * y - 1):      # область 1: ведущая ось X
        inc = 4 * b2 * (2 * x + 3)
        if D >= 0:                                  # шаг d
            D += inc + 8 * a2 * (1 - y)
            y -= 1
        else:                                       # шаг s
            D += inc
        x += 1
        put(x, y)
    D = b2 * (2 * x + 1) ** 2 + 4 * a2 * (y - 1) ** 2 - 4 * a2 * b2
    while y > 0:                                    # область 2: ведущая ось Y
        inc = 4 * a2 * (3 - 2 * y)
        if D < 0:                                   # шаг d
            D += inc + 8 * b2 * (x + 1)
            x += 1
        else:                                       # шаг s
            D += inc
        y -= 1
        put(x, y)


LINES = {"Пошаговый": step_line, "ЦДА": dda_line, "Брезенхем": bresenham_line,
         "Ву": wu_line, "Кастл-Питвей": cp_line}
CIRCLES = {"Брезенхем (окружность)": bresenham_circle,
           "Кастл-Питвей (эллипс a=b)": lambda cx, cy, r, g: cp_ellipse(cx, cy, r, r, g)}


# ---------- бенчмарк (time.perf_counter_ns) ----------

def make_lines(n, lmin, lmax, seed=1):
    """'Солнце': отрезки из центра в случайных направлениях (все октанты)."""
    r = random.Random(seed)
    res = []
    for _ in range(n):
        a = r.random() * 2 * math.pi
        l = r.uniform(lmin, lmax)
        x, y = round(l * math.cos(a)), round(l * math.sin(a))
        res.append((0, 0, x, y) if r.random() < 0.5 else (x, y, 0, 0))
    return res


def octants(lines):
    h = [0] * 8
    for x0, y0, x1, y1 in lines:
        if (x0, y0) != (x1, y1):
            h[int((math.atan2(y1 - y0, x1 - x0) % (2 * math.pi)) // (math.pi / 4)) % 8] += 1
    return h


def measure(fn, items, g, repeats=1):
    """Время заполнения растра в наносекундах (time.perf_counter_ns) и число вызовов set_pixel.
    Из repeats прогонов берётся минимальное время."""
    best = None
    for _ in range(repeats):
        g.clear()
        gc.disable()
        t0 = time.perf_counter_ns()
        for it in items:
            fn(*it, g)
        dt = time.perf_counter_ns() - t0
        gc.enable()
        if best is None or dt < best:
            best = dt
    return best, g.count


def run_benchmark(n_lines=100000, n_circles=50000, progress=None, points=6, repeats=1):
    """Замеряется только заполнение виртуального растра (без интерфейса).
    Строка summary: [имя, примитив, N, время в нс, вызовов set_pixel]."""
    lines = make_lines(n_lines, 5, 100)
    circles = [(0, 0, r) for r in random.Random(2).choices(range(1, 101), k=n_circles)]
    circ = {"Брезенхем (окружность)": bresenham_circle,
            "Кастл-Питвей (эллипс a=b)": lambda cx, cy, r, gr: cp_ellipse(cx, cy, r, r, gr)}
    res = {"summary": [], "series": {}, "octants": octants(lines)}
    g = Grid(205, 205)
    total = 5 + 2 + 5 + points * 4 + 2 * 2
    done = [0]

    def say(text):
        done[0] += 1
        if progress:
            progress(text, done[0] / total)

    for name, fn in LINES.items():
        say(name)
        ns, px = measure(fn, lines, g, repeats)
        res["summary"].append([name, "отрезки", n_lines, ns, px])
    for name, fn in circ.items():
        say(name)
        ns, px = measure(fn, circles, g, repeats)
        res["summary"].append([name, "окружности", n_circles, ns, px])
    res["series"]["overhead"] = {}          # то же, но set_pixel ничего не делает
    for name, fn in LINES.items():
        say("пустой приёмник: " + name)
        res["series"]["overhead"][name] = [[n_lines, measure(fn, lines, Null(), repeats)[0]]]

    cnt_l = [n_lines * (i + 1) // points for i in range(points)]
    cnt_c = [n_circles * (i + 1) // points for i in range(points)]
    lens = [100 * (i + 1) // points for i in range(points)]
    m = min(n_circles, 10000)
    sweeps = {L: make_lines(min(n_lines, 20000), L, L, 7) for L in lens}
    ser = res["series"]
    ser["lines_vs_count"] = {n: [[c, measure(f, lines[:c], g, repeats)[0]] for c in cnt_l] for n, f in LINES.items()}
    ser["lines_vs_length"] = {n: [[L, measure(f, sweeps[L], g, repeats)[0]] for L in lens] for n, f in LINES.items()}
    for i in range(points * 2):
        say("отрезки: зависимость времени")
    ser["circles_vs_count"], ser["circles_vs_radius"] = {}, {}
    for n, f in circ.items():
        say("окружности: " + n)
        ser["circles_vs_count"][n] = [[c, measure(f, circles[:c], g, repeats)[0]] for c in cnt_c]
        ser["circles_vs_radius"][n] = [[r, measure(f, [(0, 0, r)] * m, g, repeats)[0]] for r in lens]
    say("готово")
    return res
