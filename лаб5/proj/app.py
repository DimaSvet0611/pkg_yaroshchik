import math
import os
import sys
import threading
import time
import numpy as np
import pygame
import algos as al
import tests

W, H = 1200, 760
BG = (250, 250, 250)
GRID = (230, 230, 230)
AXIS = (80, 80, 80)
WIN_C = (30, 90, 220)
ORIG = (235, 140, 30)
RES = (20, 170, 70)
TEXT = (30, 30, 30)

DEMO_SEGS = [
    [0, 0, 14, 10], [4, 4, 9, 6], [-2, 5, 0, 9], [2, 0, 2, 10], [3, 8, 10, 8], [2, 2, 2, 2],
    [12, 8, 12, 8], [13, 1, 16, 6], [5, -1, 5, 11], [0, 6, 6, 12], [1, 1, 13, 9], [-1, 3, 3, -1],
]
U = [[0, 0], [14, 0], [14, 10], [10, 10], [10, 4], [4, 4], [4, 10], [0, 10]]
PENT = [[7 + 6 * math.cos(math.radians(90 + 144 * i)), 6 + 6 * math.sin(math.radians(90 + 144 * i))] for i in range(5)]
DEMO_POLY = [
    ([U, [[1.5, 6], [3, 6], [3, 8], [1.5, 8]]], [1, 5, 13, 9]),
    ([PENT], [3, 3, 11, 9]),
    ([[[5, -1], [11, 5], [5, 11], [-1, 5]]], [2, 2, 8, 8]),
]
ALGOS = [("Средняя точка", al.midpoint)]
MODES = ["Отрезки", "Многоугольники", "Большие данные", "Тесты"]


def numbers(path):
    with open(path, encoding="utf-8") as f:
        return [float(t.replace(",", ".")) for t in f.read().split()]


def load_segments(path):
    v = numbers(path)
    n = int(v[0])
    segs = [v[1 + 4 * i: 5 + 4 * i] for i in range(n)]
    return segs, v[1 + 4 * n: 5 + 4 * n]


def load_polygons(path):
    v = numbers(path)
    r = int(v[0])
    pos = 1
    rings = []
    for _ in range(r):
        k = int(v[pos])
        pos += 1
        rings.append([[v[pos + 2 * i], v[pos + 2 * i + 1]] for i in range(k)])
        pos += 2 * k
    return rings, v[pos: pos + 4]


def hex_from(w):
    cx, cy = (w[0] + w[2]) / 2, (w[1] + w[3]) / 2
    rx, ry = (w[2] - w[0]) / 2, (w[3] - w[1]) / 2
    return [[cx - rx / 2, cy - ry], [cx + rx / 2, cy - ry], [cx + rx, cy],
            [cx + rx / 2, cy + ry], [cx - rx / 2, cy + ry], [cx - rx, cy]]


def nice_step(raw):
    p = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 5, 10):
        if m * p >= raw:
            return m * p


class App:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((W, H))
        pygame.display.set_caption("Алгоритмы отсечения отрезков и многоугольников")
        self.font = pygame.font.SysFont("segoeui,arial,dejavusans,freesans", 15)
        self.small = pygame.font.SysFont("segoeui,arial,dejavusans,freesans", 14)
        self.clock = pygame.time.Clock()
        self.mode = 0
        self.shape = 0
        self.algo = 0
        self.demo = 0
        self.segs = [list(map(float, s)) for s in DEMO_SEGS]
        self.rings = []
        self.wins = [[2.0, 2.0, 12.0, 8.0], [1.0, 5.0, 13.0, 9.0], [2000.0, 2000.0, 2800.0, 2500.0]]
        self.hexas = [hex_from(self.wins[0]), None, None]
        self.set_demo()
        self.auto = False
        self.show_orig = True
        self.drag = None
        self.pan = False
        self.message = ""
        self.message_until = 0
        self.dirty = True
        self.poly_cache = ([], None)
        self.timing = (0, 0, 0)
        self.seg_rows = None
        self.fit()

    @property
    def win(self):
        return self.wins[self.mode]

    @property
    def hexa(self):
        return self.hexas[self.mode]

    def set_demo(self):
        rings, win = DEMO_POLY[self.demo]
        self.rings = [[list(map(float, p)) for p in r] for r in rings]
        self.wins[1] = list(map(float, win))
        self.hexas[1] = hex_from(self.wins[1])

    def say(self, text):
        self.message = text
        self.message_until = time.time() + 4

    def fit(self):
        if self.mode == 2:
            pts = [(0, 0), (5000, 5000)]
        else:
            pts = [(self.win[0], self.win[1]), (self.win[2], self.win[3])]
            if self.mode == 0:
                for s in self.segs:
                    pts += [(s[0], s[1]), (s[2], s[3])]
            else:
                for r in self.rings:
                    pts += [tuple(p) for p in r]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        w = max(max(xs) - min(xs), 1e-6)
        h = max(max(ys) - min(ys), 1e-6)
        self.scale = min((W - 140) / w, (H - 280) / h)
        self.ox = W / 2 - (min(xs) + max(xs)) / 2 * self.scale
        self.oy = H / 2 + 80 + (min(ys) + max(ys)) / 2 * self.scale

    def tx(self, x):
        return self.ox + x * self.scale

    def ty(self, y):
        return self.oy - y * self.scale

    def world(self, sx, sy):
        return (sx - self.ox) / self.scale, (self.oy - sy) / self.scale

    def text(self, s, x, y, color=TEXT):
        self.screen.blit(self.font.render(s, True, color), (x, y))

    def draw_grid(self):
        step = nice_step(70 / self.scale)
        x0, y1 = self.world(0, 0)
        x1, y0 = self.world(W, H)
        k = math.ceil(x0 / step)
        while k * step <= x1:
            v = round(k * step, 10)
            sx = int(self.tx(v))
            pygame.draw.line(self.screen, GRID, (sx, 0), (sx, H))
            ly = min(max(int(self.ty(0)) + 3, 4), H - 20)
            self.text(f"{v:g}", sx + 2, ly)
            k += 1
        k = math.ceil(y0 / step)
        while k * step <= y1:
            v = round(k * step, 10)
            sy = int(self.ty(v))
            pygame.draw.line(self.screen, GRID, (0, sy), (W, sy))
            lx = min(max(int(self.tx(0)) + 4, 4), W - 50)
            self.text(f"{v:g}", lx, sy + 2)
            k += 1
        pygame.draw.line(self.screen, AXIS, (0, int(self.ty(0))), (W, int(self.ty(0))), 2)
        pygame.draw.line(self.screen, AXIS, (int(self.tx(0)), 0), (int(self.tx(0)), H), 2)

    def pt(self, p):
        return (int(self.tx(p[0])), int(self.ty(p[1])))

    def clipper_points(self):
        w = self.win
        if self.mode == 2 or self.shape == 0:
            return [list(p) for p in al.rect_poly(w)]
        return self.hexa

    def draw_clipper(self):
        pts = [self.pt(p) for p in self.clipper_points()]
        pygame.draw.polygon(self.screen, WIN_C, pts, 2)
        for p in pts:
            pygame.draw.circle(self.screen, WIN_C, p, 5)

    def draw_seg(self, s, color, width):
        a, b = self.pt(s[:2]), self.pt(s[2:])
        if a == b:
            pygame.draw.circle(self.screen, color, a, max(width, 3))
        else:
            pygame.draw.line(self.screen, color, a, b, width)

    def segments_mode(self):
        for s in self.segs:
            self.draw_seg(s, ORIG, 1)
            pygame.draw.circle(self.screen, ORIG, self.pt(s[:2]), 4)
            pygame.draw.circle(self.screen, ORIG, self.pt(s[2:]), 4)
        self.draw_clipper()
        res = []
        stats = []
        if self.shape == 0:
            res = [r for r in (al.midpoint(s, self.win) for s in self.segs) if r]
            ops = {"half": 0}
            for s in self.segs:
                al.midpoint(s, self.win, ops)
            stats.append(f"Средняя точка: делений пополам {ops['half']}")
            name = "Средняя точка (прямоугольное окно)"
        else:
            edges = al.prepare(self.hexa)
            ops = {"mul": 0, "div": 0}
            res = [r for r in (al.cyrus_beck(s, edges, ops) for s in self.segs) if r]
            stats.append(f"Сайрус-Бек: умн. {ops['mul']}, дел. {ops['div']}")
            name = "Сайрус-Бек (выпуклый многоугольник)"
        for r in res:
            self.draw_seg(r, RES, 4)
        return [f"Алгоритм: {name}", f"Видимых частей: {len(res)} из {len(self.segs)}"] + stats

    def update_polygons(self):
        clip = [tuple(p) for p in self.clipper_points()]
        t = time.perf_counter_ns()
        loops = al.weiler_atherton(self.rings, clip)
        ms = (time.perf_counter_ns() - t) / 1e6
        acc = None
        for loop in loops:
            surf = pygame.Surface((W, H))
            pygame.draw.polygon(surf, (255, 255, 255), [self.pt(p) for p in loop])
            arr = pygame.surfarray.array2d(surf) != 0
            acc = arr if acc is None else acc ^ arr
        overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        if acc is not None:
            rgb = pygame.surfarray.pixels3d(overlay)
            rgb[acc] = RES
            del rgb
            al_ch = pygame.surfarray.pixels_alpha(overlay)
            al_ch[acc] = 110
            del al_ch
        self.poly_cache = (loops, overlay, ms)
        self.dirty = False

    def polygons_mode(self):
        if self.dirty or self.poly_cache[1] is None:
            self.update_polygons()
        loops, overlay, ms = self.poly_cache
        self.screen.blit(overlay, (0, 0))
        for ring in self.rings:
            pts = [self.pt(p) for p in ring]
            pygame.draw.polygon(self.screen, ORIG, pts, 1)
            for p in pts:
                pygame.draw.circle(self.screen, ORIG, p, 4)
        self.draw_clipper()
        for loop in loops:
            pygame.draw.polygon(self.screen, RES, [self.pt(p) for p in loop], 3)
        return [f"Уайлер-Атертон, демо {self.demo + 1}/{len(DEMO_POLY)} (N - следующее)",
                f"Контуров результата: {len(loops)}, время: {ms:.2f} мс"]

    def make_big(self):
        self.screen.fill(BG)
        self.text("Генерация 500000 отрезков...", 20, 20)
        pygame.display.flip()
        rng = np.random.default_rng(1)
        p = rng.uniform(0, 5000, (500000, 2))
        d = rng.uniform(-12, 12, (500000, 2))
        self.bsegs = np.hstack([p, p + d])
        self.blo, self.bhi = al.bounds(self.bsegs)

    def run_clip(self, w):
        return al.clip_array(self.bsegs, self.blo, self.bhi, al.rect_poly(w))

    def raster(self, segs, color):
        if len(segs) == 0:
            return
        sx = self.ox + segs[:, [0, 2]] * self.scale
        sy = self.oy - segs[:, [1, 3]] * self.scale
        n = np.minimum(np.maximum(np.abs(sx[:, 1] - sx[:, 0]), np.abs(sy[:, 1] - sy[:, 0])).astype(int) + 1, 3000)
        k = np.repeat(np.arange(len(n)), n)
        first = np.cumsum(n) - n
        t = (np.arange(len(k)) - first[k]) / np.maximum(n[k] - 1, 1)
        x = (sx[k, 0] + (sx[k, 1] - sx[k, 0]) * t).astype(int)
        y = (sy[k, 0] + (sy[k, 1] - sy[k, 0]) * t).astype(int)
        keep = (x >= 0) & (x < W) & (y >= 0) & (y < H)
        pix = pygame.surfarray.pixels3d(self.screen)
        pix[x[keep], y[keep]] = color
        del pix

    def big_mode(self):
        if not hasattr(self, "bsegs"):
            self.make_big()
            self.fit()
        w = self.win
        if self.auto:
            t = time.time()
            cx, cy = 2500 + 1500 * math.sin(t * 0.6), 2500 + 1500 * math.cos(t * 0.45)
            hw, hh = (w[2] - w[0]) / 2, (w[3] - w[1]) / 2
            w[:] = [cx - hw, cy - hh, cx + hw, cy + hh]
        t0 = time.perf_counter_ns()
        res = self.run_clip(tuple(w))
        t1 = time.perf_counter_ns()
        if self.show_orig:
            mx, my = (w[2] - w[0]) * 0.3, (w[3] - w[1]) * 0.3
            around = self.run_clip((w[0] - mx, w[1] - my, w[2] + mx, w[3] + my))
            self.raster(around, ORIG)
        self.raster(res, RES)
        t2 = time.perf_counter_ns()
        self.draw_clipper()
        self.timing = ((t1 - t0) / 1e6, (t2 - t1) / 1e6, len(res))
        return ["Метод: AABB-отбраковка (битовые маски) + Сайрус-Бек, NumPy",
                f"Отсечение: {self.timing[0]:.2f} мс, отрисовка: {self.timing[1]:.1f} мс, видимых отрезков: {self.timing[2]}",
                f"Отрезков в базе: {len(self.bsegs)}",
                "SPACE - автодвижение окна, O - исходные отрезки"]

    def run_tests(self):
        t = time.perf_counter_ns()
        self.seg_rows = tests.segment_results()
        self.poly_rows = tests.polygon_results()
        self.test_ms = (time.perf_counter_ns() - t) / 1e6
        self.extra = {"rand": None, "grid": None}

        def work(extra):
            extra["rand"] = tests.random_check(1500)
            extra["grid"] = tests.grid_check(6000)

        threading.Thread(target=work, args=(self.extra,), daemon=True).start()

    def put(self, s, x, y, color=TEXT):
        self.screen.blit(self.small.render(s, True, color), (x, y))

    def tests_mode(self):
        if self.seg_rows is None:
            self.run_tests()
        ok, bad = (0, 0)
        for r in self.seg_rows:
            ok += r[3].count(True)
            bad += r[3].count(False)
        y = 130
        self.put("Отрезки, окно (0, 0, 10, 10)", 10, y, WIN_C)
        y += 24
        for x, h in ((300, "Ожидается"), (560, "СТ"), (610, "СБ")):
            self.put(h, x, y, WIN_C)
        y += 22
        for name, seg, exp, flags in self.seg_rows:
            self.put(name, 10, y)
            self.put(exp, 300, y)
            for x, f in zip((560, 610), flags):
                self.put("OK" if f else "ОШИБКА", x, y, (20, 150, 60) if f else (210, 30, 30))
            y += 21
        pok = sum(1 for r in self.poly_rows if r[2] == 0)
        y = 130
        self.put("Многоугольники (Уайлер-Атертон), 300 точек на случай", 760, y, WIN_C)
        y += 24
        self.put("Контуров", 1040, y, WIN_C)
        self.put("Расхождений", 1110, y, WIN_C)
        y += 22
        for name, n, b in self.poly_rows:
            self.put(name, 760, y)
            self.put(str(n), 1065, y)
            self.put(str(b), 1140, y, (20, 150, 60) if b == 0 else (210, 30, 30))
            y += 21
        y += 14
        for title, key in (("Случайные фигуры и окна", "rand"), ("Простые фигуры на сетке", "grid")):
            res = self.extra[key]
            if res is None:
                self.put(f"{title}: выполняется...", 760, y)
            else:
                self.put(f"{title}: {res[0]} проверок, расхождений {res[1]}", 760, y, (20, 150, 60) if res[1] == 0 else (210, 30, 30))
            y += 22
        return [f"Отрезки: верных результатов {ok} из {ok + bad}, многоугольников без расхождений {pok} из {len(self.poly_rows)}",
                f"Время основных тестов: {self.test_ms:.1f} мс, R - перезапустить"]

    def draw(self):
        self.screen.fill(BG)
        if self.mode < 3:
            self.draw_grid()
        if self.mode == 0:
            info = self.segments_mode()
        elif self.mode == 1:
            info = self.polygons_mode()
        elif self.mode == 2:
            info = self.big_mode()
        else:
            info = self.tests_mode()
        head = [f"Режим: {MODES[self.mode]}  |  FPS: {self.clock.get_fps():.0f}",
                "1/2/3/4 - режим, K - форма окна (прямоугольник / многоугольник), F - вписать, ЛКМ - тянуть точки и окно, колесо - масштаб, ПКМ - сдвиг",
                "Перетащите txt-файл в окно, чтобы загрузить данные"]
        box = pygame.Surface((W, 22 * (len(head) + len(info)) + 8), pygame.SRCALPHA)
        box.fill((255, 255, 255, 215))
        self.screen.blit(box, (0, 0))
        for i, line in enumerate(head + info):
            self.text(line, 8, 4 + 22 * i)
        if time.time() < self.message_until:
            self.text(self.message, 8, H - 26, (200, 30, 30))
        pygame.display.flip()

    def handles(self):
        h = []
        if self.mode == 3:
            return h
        if self.mode == 0:
            for i, s in enumerate(self.segs):
                h.append((s[0], s[1], ("s", i, 0)))
                h.append((s[2], s[3], ("s", i, 1)))
        if self.mode == 1:
            for r, ring in enumerate(self.rings):
                for i, p in enumerate(ring):
                    h.append((p[0], p[1], ("r", r, i)))
        w = self.win
        if self.mode == 2 or self.shape == 0:
            for i, (x, y) in enumerate(al.rect_poly(w)):
                h.append((x, y, ("c", i)))
        else:
            for i, p in enumerate(self.hexa):
                h.append((p[0], p[1], ("h", i)))
        return h

    def pick(self, mx, my):
        best, bd = None, 10
        for x, y, tag in self.handles():
            d = math.hypot(self.tx(x) - mx, self.ty(y) - my)
            if d < bd:
                best, bd = tag, d
        return best

    def inside_clipper(self, x, y):
        return al.inside_closed((x, y), al.prepare(self.clipper_points()))

    def move(self, tag, x, y):
        if tag[0] == "s":
            self.segs[tag[1]][tag[2] * 2: tag[2] * 2 + 2] = [x, y]
        elif tag[0] == "r":
            self.rings[tag[1]][tag[2]] = [x, y]
        elif tag[0] == "c":
            w = self.win
            if tag[1] in (0, 3):
                w[0] = min(x, w[2] - 0.01)
            else:
                w[2] = max(x, w[0] + 0.01)
            if tag[1] in (0, 1):
                w[1] = min(y, w[3] - 0.01)
            else:
                w[3] = max(y, w[1] + 0.01)
        elif tag[0] == "h":
            new = [list(p) for p in self.hexa]
            new[tag[1]] = [x, y]
            if al.is_convex(new):
                self.hexas[self.mode] = new
            else:
                self.say("Окно должно оставаться выпуклым")

    def shift_clipper(self, dx, dy):
        w = self.win
        w[0] += dx
        w[2] += dx
        w[1] += dy
        w[3] += dy
        if self.hexa:
            self.hexas[self.mode] = [[p[0] + dx, p[1] + dy] for p in self.hexa]

    def load(self, path):
        try:
            if self.mode == 0:
                self.segs, win = load_segments(path)
                self.wins[0] = win
                self.hexas[0] = hex_from(win)
            elif self.mode == 1:
                self.rings, win = load_polygons(path)
                self.wins[1] = win
                self.hexas[1] = hex_from(win)
            else:
                self.say("В этом режиме загрузка файлов не нужна")
                return
            self.fit()
            self.dirty = True
        except Exception:
            self.say("Не удалось прочитать файл: " + os.path.basename(path))

    def key(self, k):
        if k in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
            self.mode = k - pygame.K_1
            if self.mode == 1 and self.hexas[1] is None:
                self.hexas[1] = hex_from(self.wins[1])
            if self.mode < 3:
                self.fit()
        elif k == pygame.K_r and self.mode == 3:
            self.run_tests()
        elif k == pygame.K_a:
            self.algo = (self.algo + 1) % len(ALGOS)
        elif k == pygame.K_k:
            self.shape = 1 - self.shape
        elif k == pygame.K_f:
            self.fit()
        elif k == pygame.K_n and self.mode == 1:
            self.demo = (self.demo + 1) % len(DEMO_POLY)
            self.set_demo()
            self.fit()
        elif k == pygame.K_SPACE:
            self.auto = not self.auto
        elif k == pygame.K_o:
            self.show_orig = not self.show_orig
        self.dirty = True

    def run(self):
        while True:
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    return
                if e.type == pygame.KEYDOWN:
                    self.key(e.key)
                elif e.type == pygame.DROPFILE:
                    self.load(e.file)
                elif e.type == pygame.MOUSEBUTTONDOWN:
                    if e.button == 1 and self.mode < 3:
                        tag = self.pick(*e.pos)
                        if tag:
                            self.drag = tag
                        else:
                            x, y = self.world(*e.pos)
                            if self.inside_clipper(x, y):
                                self.drag = ("body", x, y)
                    elif e.button in (2, 3):
                        self.pan = True
                elif e.type == pygame.MOUSEBUTTONUP:
                    self.drag = None
                    self.pan = False
                elif e.type == pygame.MOUSEMOTION:
                    if self.pan:
                        self.ox += e.rel[0]
                        self.oy += e.rel[1]
                        self.dirty = True
                    elif self.drag:
                        x, y = self.world(*e.pos)
                        if self.drag[0] == "body":
                            self.shift_clipper(x - self.drag[1], y - self.drag[2])
                            self.drag = ("body", x, y)
                        else:
                            self.move(self.drag, x, y)
                        self.dirty = True
                elif e.type == pygame.MOUSEWHEEL:
                    mx, my = pygame.mouse.get_pos()
                    x, y = self.world(mx, my)
                    self.scale *= 1.15 ** e.y
                    self.ox = mx - x * self.scale
                    self.oy = my + y * self.scale
                    self.dirty = True
            self.draw()
            self.clock.tick(60)


if __name__ == "__main__":
    App().run()
