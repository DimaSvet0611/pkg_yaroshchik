import math
import random
import time
import numpy as np
import pygame
import algos as al

LW, LH = 1440, 880
EPS = 1e-9

BG = (16, 18, 28)
PANEL = (26, 30, 46)
PANEL2 = (34, 39, 60)
LINE = (58, 66, 98)
INK = (228, 230, 245)
DIM = (130, 138, 170)
ACCENT = (255, 138, 76)
MINT = (96, 232, 190)
RED = (255, 98, 110)
GREEN = (120, 220, 120)
BLUE = (96, 150, 255)
BASE = (110, 205, 240)

CEPS = 1e-7
CLIP_NAMES = ["Отсечение: выкл", "Рёбра: средняя точка", "Рёбра: Сайрус-Бек", "Грани: Уайлер-Атертон"]
LETTER_YA = [(0, 0), (15, 0), (30, 48), (46, 48), (46, 0), (60, 0), (60, 100), (8, 100), (8, 48)]
LETTER_HOLE = [(22, 62), (46, 62), (46, 86), (22, 86)]

def ident():
    return [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]

def mul(a, b):
    r = [[0.0] * 4 for _ in range(4)]
    for i in range(4):
        for j in range(4):
            s = 0.0
            for k in range(4):
                s += a[i][k] * b[k][j]
            r[i][j] = s
    return r

def apply(m, v):
    return [m[i][0] * v[0] + m[i][1] * v[1] + m[i][2] * v[2] + m[i][3] * v[3] for i in range(4)]

def move(dx, dy, dz):
    m = ident()
    m[0][3], m[1][3], m[2][3] = dx, dy, dz
    return m

def scale(sx, sy, sz):
    m = ident()
    m[0][0], m[1][1], m[2][2] = sx, sy, sz
    return m

def rot_x(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    m = ident()
    m[1][1], m[1][2], m[2][1], m[2][2] = c, -s, s, c
    return m

def rot_y(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    m = ident()
    m[0][0], m[0][2], m[2][0], m[2][2] = c, s, -s, c
    return m

def rot_z(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    m = ident()
    m[0][0], m[0][1], m[1][0], m[1][1] = c, -s, s, c
    return m

def sub(a, b):
    return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]

def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]

def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]

def length(a):
    return math.sqrt(dot(a, a))

def unit(a):
    l = length(a)
    return [a[0] / l, a[1] / l, a[2] / l] if l > EPS else [0.0, 0.0, 0.0]

def rot_axis(p1, p2, deg):
    d = sub(p2, p1)
    if length(d) < 1e-6:
        return None
    ux, uy, uz = unit(d)
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    t = 1 - c
    r = ident()
    r[0][0], r[0][1], r[0][2] = t * ux * ux + c, t * ux * uy - s * uz, t * ux * uz + s * uy
    r[1][0], r[1][1], r[1][2] = t * ux * uy + s * uz, t * uy * uy + c, t * uy * uz - s * ux
    r[2][0], r[2][1], r[2][2] = t * ux * uz - s * uy, t * uy * uz + s * ux, t * uz * uz + c
    return mul(move(*p1), mul(r, move(-p1[0], -p1[1], -p1[2])))

def det3(m):
    return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
            - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
            + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))

def look_at(eye, target, up):
    f = unit(sub(target, eye))
    r = unit(cross(f, up))
    u = cross(r, f)
    return [[r[0], r[1], r[2], -dot(r, eye)],
            [u[0], u[1], u[2], -dot(u, eye)],
            [-f[0], -f[1], -f[2], dot(f, eye)],
            [0.0, 0.0, 0.0, 1.0]]

def perspective(fov, aspect, near, far):
    f = 1.0 / math.tan(math.radians(fov) / 2)
    return [[f / aspect, 0, 0, 0],
            [0, f, 0, 0],
            [0, 0, (far + near) / (near - far), 2 * far * near / (near - far)],
            [0, 0, -1, 0]]

def seg_cross(a, b, c, d):
    def o(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return o(a, b, c) * o(a, b, d) < -EPS and o(c, d, a) * o(c, d, b) < -EPS

def in_poly(p, poly):
    inside = False
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        if (a[1] > p[1]) != (b[1] > p[1]):
            x = a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            if x > p[0]:
                inside = not inside
    return inside

def seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)

def area2(poly):
    return sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))

def in_tri(p, a, b, c):
    d1 = (p[0] - b[0]) * (a[1] - b[1]) - (a[0] - b[0]) * (p[1] - b[1])
    d2 = (p[0] - c[0]) * (b[1] - c[1]) - (b[0] - c[0]) * (p[1] - c[1])
    d3 = (p[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (p[1] - a[1])
    neg = d1 < -EPS or d2 < -EPS or d3 < -EPS
    pos = d1 > EPS or d2 > EPS or d3 > EPS
    return not (neg and pos)

def ear_clip(ring, pts):
    ring = list(ring)
    out = []
    guard = 0
    while len(ring) > 3 and guard < 5000:
        guard += 1
        n = len(ring)
        cut = None
        for i in range(n):
            ia, ib, ic = ring[i - 1], ring[i], ring[(i + 1) % n]
            a, b, c = pts[ia], pts[ib], pts[ic]
            if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) <= 1e-9:
                continue
            bad = False
            for k in ring:
                if k in (ia, ib, ic):
                    continue
                q = pts[k]
                if q in (a, b, c):
                    continue
                if in_tri(q, a, b, c):
                    bad = True
                    break
            if not bad:
                cut = i
                break
        if cut is None:
            cut = 0
        n = len(ring)
        out.append((ring[cut - 1], ring[cut], ring[(cut + 1) % n]))
        ring.pop(cut)
    if len(ring) == 3:
        out.append(tuple(ring))
    return out

def triangulate_cap(outer, hole):
    pts = outer + hole
    no = len(outer)
    oi = list(range(no))
    hi = list(range(no, no + len(hole)))
    best = None
    for i in oi:
        for j in hi:
            a, b = pts[i], pts[j]
            d = math.dist(a, b)
            if best and d >= best[0]:
                continue
            ok = True
            for k in range(no):
                c, e = outer[k], outer[(k + 1) % no]
                if k != i and (k + 1) % no != i and seg_cross(a, b, c, e):
                    ok = False
                    break
            if ok:
                for k in range(len(hole)):
                    c, e = hole[k], hole[(k + 1) % len(hole)]
                    if no + k != j and no + (k + 1) % len(hole) != j and seg_cross(a, b, c, e):
                        ok = False
                        break
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if ok and in_poly(mid, outer) and not in_poly(mid, hole):
                best = (d, i, j)
    _, i, j = best
    m = len(hole)
    jl = j - no
    walk = [hi[(jl - s) % m] for s in range(m)] + [hi[jl]]
    ring = oi[:i + 1] + walk + [oi[i]] + oi[i + 1:]
    return ear_clip(ring, pts)

class Mesh:
    def __init__(self, seed, kind="part"):
        self.seed = seed
        self.kind = kind
        if kind == "part":
            star, hole = self.make_part(random.Random(seed))
        else:
            star, hole = self.make_letter()
        no, m = len(star), len(hole)
        c, s = math.cos(math.radians(self.twist)), math.sin(math.radians(self.twist))
        def back(p):
            x, y = p[0] * self.taper, p[1] * self.taper
            return (x * c - y * s, x * s + y * c)
        self.verts = [[p[0], p[1], 0.0, 1.0] for p in star + hole]
        self.verts += [[back(p)[0], back(p)[1], self.h, 1.0] for p in star + hole]
        tot = no + m
        fo = lambda i: i % no
        fh = lambda k: no + k % m
        bo = lambda i: tot + i % no
        bh = lambda k: tot + no + k % m
        tris = []
        for i in range(no):
            a, b, a2, b2 = fo(i), fo(i + 1), bo(i), bo(i + 1)
            tris += [(a, b, b2), (a, b2, a2)]
        for k in range(m):
            a, b, a2, b2 = fh(k), fh(k + 1), bh(k), bh(k + 1)
            tris += [(a, b2, b), (a, a2, b2)]
        cap = triangulate_cap(star, hole)
        for t in cap:
            tris.append((t[0], t[2], t[1]))
        for t in cap:
            tris.append(tuple(i + tot for i in t))
        self.tris = tris
        self.edges = sorted({tuple(sorted(e)) for t in tris for e in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0]))})
        feat = set()
        for i in range(no):
            feat.add(tuple(sorted((fo(i), fo(i + 1)))))
            feat.add(tuple(sorted((bo(i), bo(i + 1)))))
            feat.add((fo(i), bo(i)))
        for k in range(m):
            feat.add(tuple(sorted((fh(k), fh(k + 1)))))
            feat.add(tuple(sorted((bh(k), bh(k + 1)))))
            feat.add((fh(k), bh(k)))
        self.feat = sorted(feat)
        self.caps = [(list(range(no)), list(range(no, tot))), (list(range(tot, tot + no)), list(range(tot + no, 2 * tot)))]
        use = {}
        for t in tris:
            for e in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                use[tuple(sorted(e))] = use.get(tuple(sorted(e)), 0) + 1
        self.closed = all(v == 2 for v in use.values())

    def make_part(self, rnd):
        self.n = rnd.choice([5, 6, 7, 8])
        self.m = rnd.choice([3, 4, 5, 6])
        self.rout = 100.0
        self.rin = rnd.uniform(55, 75)
        self.h = rnd.uniform(40, 80)
        self.twist = rnd.uniform(15, 45)
        self.taper = rnd.uniform(0.75, 0.95)
        n, m = self.n, self.m
        star = []
        for i in range(2 * n):
            r = self.rout if i % 2 == 0 else self.rin
            a = math.pi * i / n
            star.append((r * math.cos(a), r * math.sin(a)))
        dmin = min(seg_dist((0, 0), star[i], star[(i + 1) % (2 * n)]) for i in range(2 * n))
        self.rhole = rnd.uniform(0.25, 0.55) * self.rin
        room = max(0.0, dmin * 0.85 - self.rhole)
        off = rnd.uniform(0.2, 1.0) * room
        ang = rnd.uniform(0, 2 * math.pi)
        self.dx, self.dy = off * math.cos(ang), off * math.sin(ang)
        hole0 = rnd.uniform(0, 2 * math.pi)
        hole = [(self.dx + self.rhole * math.cos(hole0 + 2 * math.pi * k / m),
                 self.dy + self.rhole * math.sin(hole0 + 2 * math.pi * k / m)) for k in range(m)]
        return star, hole

    def make_letter(self):
        self.n = self.m = 0
        self.rout = self.rin = self.rhole = 0.0
        self.dx = self.dy = 0.0
        self.h = 50.0
        self.twist = 0.0
        self.taper = 1.0
        k = 1.3
        outer = [((x - 30) * k, (y - 50) * k) for x, y in LETTER_YA]
        hole = [((x - 30) * k, (y - 50) * k) for x, y in LETTER_HOLE]
        if area2(outer) < 0:
            outer.reverse()
        if area2(hole) < 0:
            hole.reverse()
        return outer, hole

    def euler(self):
        return len(self.verts) - len(self.edges) + len(self.tris)

def code3(p, b):
    c = 0
    for i in range(3):
        if p[i] < b[i] - CEPS:
            c |= 1 << (2 * i)
        elif p[i] > b[i + 3] + CEPS:
            c |= 2 << (2 * i)
    return c

def midpoint3(a, b, box):
    stack = [(a, b)]
    found = []
    while stack:
        p, q = stack.pop()
        cp, cq = code3(p, box), code3(q, box)
        if cp & cq:
            continue
        if not (cp | cq):
            found.append((p, q))
            continue
        if length(sub(p, q)) < CEPS:
            continue
        m = [(p[i] + q[i]) / 2 for i in range(3)]
        stack.append((m, q))
        stack.append((p, m))
    if not found:
        return None
    return [found[0][0], found[-1][1]]

def box_planes(b):
    return [((b[0], 0, 0), (1, 0, 0)), ((b[3], 0, 0), (-1, 0, 0)),
            ((0, b[1], 0), (0, 1, 0)), ((0, b[4], 0), (0, -1, 0)),
            ((0, 0, b[2]), (0, 0, 1)), ((0, 0, b[5]), (0, 0, -1))]

def cyrus3(a, b, planes):
    d = sub(b, a)
    t0, t1 = 0.0, 1.0
    for q, n in planes:
        num = dot(n, sub(a, q))
        den = dot(n, d)
        if abs(den) < CEPS:
            if num < -CEPS:
                return None
            continue
        t = -num / den
        if den > 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
    if t0 > t1 + CEPS:
        return None
    t1 = max(t0, t1)
    return [[a[i] + t0 * d[i] for i in range(3)], [a[i] + t1 * d[i] for i in range(3)]]

def cut_by_plane(poly, q, n):
    out = []
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        da, db = dot(n, sub(a, q)), dot(n, sub(b, q))
        if da >= 0:
            out.append(a)
        if (da >= 0) != (db >= 0):
            t = da / (da - db)
            out.append([a[k] + t * (b[k] - a[k]) for k in range(3)])
    return out

def clip_face(rings, box):
    outer = rings[0]
    n = [0, 0, 0]
    for i in range(2, len(outer)):
        n = cross(sub(outer[1], outer[0]), sub(outer[i], outer[0]))
        if length(n) > 1e-6:
            break
    o = outer[0]
    ex = unit(sub(outer[1], o))
    ey = cross(unit(n), ex)
    flat = lambda p: (dot(sub(p, o), ex), dot(sub(p, o), ey))
    back = lambda x, y: [o[k] + x * ex[k] + y * ey[k] for k in range(3)]
    sheet = [back(-3000, -3000), back(3000, -3000), back(3000, 3000), back(-3000, 3000)]
    for q, nn in box_planes(box):
        sheet = cut_by_plane(sheet, q, nn)
    if len(sheet) < 3:
        return []
    loops = al.weiler_atherton([[flat(p) for p in r] for r in rings], [flat(p) for p in sheet])
    return [[back(x, y) for x, y in loop] for loop in loops]

def mesh_stats(world, tris):
    n = len(world)
    cx = sum(v[0] for v in world) / n
    cy = sum(v[1] for v in world) / n
    cz = sum(v[2] for v in world) / n
    area = 0.0
    vol = 0.0
    for a, b, c in tris:
        pa, pb, pc = world[a], world[b], world[c]
        cr = cross(sub(pb, pa), sub(pc, pa))
        area += length(cr) / 2
        vol += dot(pa, cross(pb, pc)) / 6
    return (cx, cy, cz), area, vol

def fill_tri(buf, zb, p, z, color):
    w, h = zb.shape
    x0 = max(int(math.floor(min(p[0][0], p[1][0], p[2][0]))), 0)
    x1 = min(int(math.ceil(max(p[0][0], p[1][0], p[2][0]))) + 1, w)
    y0 = max(int(math.floor(min(p[0][1], p[1][1], p[2][1]))), 0)
    y1 = min(int(math.ceil(max(p[0][1], p[1][1], p[2][1]))) + 1, h)
    if x1 <= x0 or y1 <= y0:
        return
    (ax, ay), (bx, by), (cx, cy) = p
    d = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
    if abs(d) < 1e-9:
        return
    xs = np.arange(x0, x1)[:, None] + 0.5
    ys = np.arange(y0, y1)[None, :] + 0.5
    l1 = ((xs - ax) * (cy - ay) - (cx - ax) * (ys - ay)) / d
    l2 = ((bx - ax) * (ys - ay) - (xs - ax) * (by - ay)) / d
    l0 = 1 - l1 - l2
    inside = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6)
    depth = l0 * z[0] + l1 * z[1] + l2 * z[2]
    zs = zb[x0:x1, y0:y1]
    win = inside & (depth < zs)
    zs[win] = depth[win]
    buf[x0:x1, y0:y1][win] = color

def nice(x):
    p = 10 ** math.floor(math.log10(x))
    for k in (1, 2, 5, 10):
        if k * p >= x:
            return k * p

class Field:
    def __init__(self, x, y, w, label, text):
        self.r = (x, y, w, 26)
        self.label = label
        self.text = text

    def value(self):
        return float(self.text.replace(",", ".").strip())

class Button:
    def __init__(self, x, y, w, label, fn, h=28, hot=False):
        self.r = (x, y, w, h)
        self.label = label
        self.fn = fn
        self.hot = hot

def hit(r, pos):
    return r[0] <= pos[0] < r[0] + r[2] and r[1] <= pos[1] < r[1] + r[3]

def cut_box(r, k=6):
    x, y, w, h = r
    return [(x + k, y), (x + w, y), (x + w, y + h - k), (x + w - k, y + h), (x, y + h), (x, y + k)]

class App:
    def __init__(self):
        pygame.init()
        info = pygame.display.Info()
        k = min(1.0, info.current_w * 0.94 / LW, info.current_h * 0.88 / LH)
        self.win = pygame.display.set_mode((int(LW * k), int(LH * k)), pygame.RESIZABLE)
        pygame.display.set_caption("Деталь по seed и буква Я - лабораторная 6")
        self.canvas = pygame.Surface((LW, LH))
        names = "segoeui,calibri,arial,dejavusans,freesans"
        self.f_s = pygame.font.SysFont(names, 14)
        self.f_m = pygame.font.SysFont(names, 16)
        self.f_b = pygame.font.SysFont(names, 22, bold=True)
        self.f_mono = pygame.font.SysFont("consolas,couriernew,dejavusansmono", 15)
        self.clock = pygame.time.Clock()
        self.cache = {}
        self.main_r = (340, 15, 665, 600)
        self.ortho_r = [(1020, 15, 405, 275), (1020, 303, 405, 275), (1020, 591, 405, 275)]
        self.yaw, self.pitch, self.dist, self.fov = 215.0, 24.0, 420.0, 50.0
        self.show_wire = False
        self.focus = None
        self.drag = False
        self.msg = ""
        self.msg_until = 0.0
        self.hist = []
        self.render_ms = 0.0
        self.drawn = 0
        self.kind = "part"
        self.clip_mode = 0
        self.clip_stale = True
        self.box = None
        self.clip_segs = []
        self.clip_loops = []
        self.clip_diff = 0.0
        self.clip_miss = 0
        self.fields = []
        self.buttons = []
        self.heads = []
        self.build_ui()
        self.generate(2026)
        self.dirty = True
        self.frame = None
        self.mouse = (0, 0)

    def say(self, s):
        self.msg = s
        self.msg_until = time.time() + 4

    def add_fields(self, y, labels, defaults, x=16, w=92):
        out = []
        for i, (l, d) in enumerate(zip(labels, defaults)):
            f = Field(x + i * (w + 6), y, w, l, d)
            self.fields.append(f)
            out.append(f)
        return out

    def build_ui(self):
        y = 62
        self.f_seed = Field(16, y, 130, "seed", "2026")
        self.fields.append(self.f_seed)
        self.buttons.append(Button(154, y - 1, 150, "Сгенерировать", self.generate_from_field, hot=True))
        y += 36
        self.buttons.append(Button(16, y, 288, "Случайный seed", self.random_seed))
        y += 36
        self.kind_btn = Button(16, y, 288, "Объект: деталь по seed", self.switch_kind)
        self.buttons.append(self.kind_btn)
        y += 46
        self.heads.append(("ПЕРЕНОС", y))
        self.f_mv = self.add_fields(y + 22, ["dx", "dy", "dz"], ["0", "0", "0"])
        self.buttons.append(Button(16, y + 54, 288, "Применить перенос", self.do_move))
        y += 100
        self.heads.append(("МАСШТАБ", y))
        self.f_sc = self.add_fields(y + 22, ["Sx", "Sy", "Sz"], ["1", "1", "1"])
        self.buttons.append(Button(16, y + 54, 288, "Применить масштаб", self.do_scale))
        y += 100
        self.heads.append(("ПОВОРОТ ВОКРУГ ОСЕЙ", y))
        self.f_ang = Field(16, y + 22, 92, "°", "30")
        self.fields.append(self.f_ang)
        for i, (n, fn) in enumerate((("Ox", rot_x), ("Oy", rot_y), ("Oz", rot_z))):
            self.buttons.append(Button(116 + i * 64, y + 21, 58, n, lambda fn=fn, n=n: self.do_rot(fn, n)))
        y += 66
        self.heads.append(("ВРАЩЕНИЕ ВОКРУГ ОСИ P1P2", y))
        self.f_p1 = self.add_fields(y + 22, ["x1", "y1", "z1"], ["60", "-40", "0"])
        self.f_p2 = self.add_fields(y + 54, ["x2", "y2", "z2"], ["-20", "80", "90"])
        self.f_axa = Field(16, y + 86, 92, "θ", "45")
        self.fields.append(self.f_axa)
        self.buttons.append(Button(116, y + 85, 188, "Вращать вокруг оси", self.do_axis))
        y += 132
        self.heads.append(("ИСТОЧНИК СВЕТА", y))
        self.f_light = self.add_fields(y + 22, ["Lx", "Ly", "Lz"], ["160", "220", "-260"])
        y += 66
        self.heads.append(("ОТСЕЧЕНИЕ ПАРАЛЛЕЛЕПИПЕДОМ", y))
        self.f_box = self.add_fields(y + 22, ["x0", "y0", "z0"], ["-50", "-50", "0"])
        self.f_box += self.add_fields(y + 54, ["x1", "y1", "z1"], ["50", "50", "40"])
        self.clip_btn = Button(16, y + 86, 288, CLIP_NAMES[0], self.next_clip)
        self.buttons.append(self.clip_btn)
        y += 132
        self.buttons.append(Button(16, y, 288, "Сброс преобразований", self.reset, hot=True))
        self.buttons.append(Button(16, y + 36, 288, "Каркас поверх тел: нет", self.toggle_wire))
        self.wire_btn = self.buttons[-1]

    def generate_from_field(self):
        try:
            seed = int(self.f_seed.text.strip())
        except ValueError:
            self.say("Seed должен быть целым числом")
            return
        self.set_kind("part")
        self.generate(seed)

    def random_seed(self):
        s = random.randint(0, 999999)
        self.f_seed.text = str(s)
        self.set_kind("part")
        self.generate(s)

    def switch_kind(self):
        self.set_kind("ya" if self.kind == "part" else "part")
        self.generate(int(self.f_seed.text) if self.f_seed.text.strip().lstrip("-").isdigit() else 2026)

    def set_kind(self, kind):
        self.kind = kind
        self.kind_btn.label = "Объект: деталь по seed" if kind == "part" else "Объект: буква Я"
        self.yaw = 215.0 if kind == "part" else 30.0

    def generate(self, seed):
        self.mesh = Mesh(seed, self.kind)
        self.M = ident()
        self.hist = []
        self.target = [0.0, 0.0, self.mesh.h / 2]
        self.refresh()

    def refresh(self):
        self.world = [apply(self.M, v) for v in self.mesh.verts]
        self.center, self.area, self.vol = mesh_stats(self.world, self.mesh.tris)
        self.dirty = True
        self.clip_stale = True

    def next_clip(self):
        self.clip_mode = (self.clip_mode + 1) % len(CLIP_NAMES)
        self.clip_btn.label = CLIP_NAMES[self.clip_mode]
        self.clip_stale = True
        self.dirty = True

    def run_clip(self):
        self.clip_stale = False
        self.clip_segs, self.clip_loops, self.box = [], [], None
        self.clip_diff, self.clip_miss = 0.0, 0
        if self.clip_mode == 0:
            return
        v = self.nums(self.f_box)
        if not v:
            return
        box = [min(v[i], v[i + 3]) for i in range(3)] + [max(v[i], v[i + 3]) for i in range(3)]
        self.box = box
        if self.clip_mode == 3:
            for outer, hole in self.mesh.caps:
                rings = [[self.world[i][:3] for i in outer], [self.world[i][:3] for i in hole]]
                self.clip_loops += clip_face(rings, box)
            return
        planes = box_planes(box)
        for a, b in self.mesh.feat:
            p, q = self.world[a][:3], self.world[b][:3]
            m, c = midpoint3(p, q, box), cyrus3(p, q, planes)
            if (m is None) != (c is None):
                self.clip_miss += 1
            elif m:
                self.clip_diff = max(self.clip_diff, max(abs(m[i][k] - c[i][k]) for i in range(2) for k in range(3)))
            res = m if self.clip_mode == 1 else c
            if res:
                self.clip_segs.append(res)

    def nums(self, fields):
        try:
            return [f.value() for f in fields]
        except ValueError:
            self.say("В полях ввода должны быть числа")
            return None

    def push(self, m, name):
        self.M = mul(m, self.M)
        self.hist.append((name, m))
        self.hist = self.hist[-2:]
        self.refresh()

    def do_move(self):
        v = self.nums(self.f_mv)
        if v:
            self.push(move(*v), "перенос")

    def do_scale(self):
        v = self.nums(self.f_sc)
        if v:
            self.push(scale(*v), "масштаб")

    def do_rot(self, fn, name):
        v = self.nums([self.f_ang])
        if v:
            self.push(fn(v[0]), "поворот " + name)

    def do_axis(self):
        a, b, t = self.nums(self.f_p1), self.nums(self.f_p2), self.nums([self.f_axa])
        if a and b and t:
            m = rot_axis(a, b, t[0])
            if m is None:
                self.say("Точки P1 и P2 совпадают - оси нет")
            else:
                self.push(m, "ось P1P2")

    def reset(self):
        self.M = ident()
        self.hist = []
        self.refresh()

    def toggle_wire(self):
        self.show_wire = not self.show_wire
        self.wire_btn.label = "Каркас поверх тел: " + ("да" if self.show_wire else "нет")
        self.dirty = True

    def eye(self):
        y, p = math.radians(self.yaw), math.radians(self.pitch)
        return [self.target[0] + self.dist * math.cos(p) * math.sin(y),
                self.target[1] + self.dist * math.sin(p),
                self.target[2] + self.dist * math.cos(p) * math.cos(y)]

    def matrices(self):
        w, h = self.main_r[2], self.main_r[3]
        v = look_at(self.eye(), self.target, [0, 1, 0])
        p = perspective(self.fov, w / h, 10.0, 3000.0)
        return v, p

    def to_screen(self, pt, vp):
        c = apply(vp, [pt[0], pt[1], pt[2], 1.0])
        if c[3] <= 1e-6:
            return None
        w, h = self.main_r[2], self.main_r[3]
        return ((c[0] / c[3] * 0.5 + 0.5) * w, (1 - (c[1] / c[3] * 0.5 + 0.5)) * h, c[2] / c[3])

    def render_main(self):
        t0 = time.perf_counter()
        if self.clip_stale:
            self.run_clip()
        w, h = self.main_r[2], self.main_r[3]
        buf = np.empty((w, h, 3), np.uint8)
        grad = np.linspace(0, 1, h)[None, :, None]
        buf[:] = (np.array([22, 26, 44]) * (1 - grad) + np.array([12, 13, 22]) * grad).astype(np.uint8)
        zb = np.full((w, h), 2.0, np.float32)
        v, p = self.matrices()
        vp = mul(p, v)
        eye = self.eye()
        scr = [self.to_screen(q, vp) for q in self.world]
        flip = -1.0 if det3(self.M) < 0 else 1.0
        light = self.light_pos()
        self.drawn = 0
        self.vis_edges = set()
        for a, b, c in self.mesh.tris:
            if scr[a] is None or scr[b] is None or scr[c] is None:
                continue
            pa, pb, pc = self.world[a], self.world[b], self.world[c]
            n = cross(sub(pb, pa), sub(pc, pa))
            n = unit([flip * n[0], flip * n[1], flip * n[2]])
            mid = [(pa[0] + pb[0] + pc[0]) / 3, (pa[1] + pb[1] + pc[1]) / 3, (pa[2] + pb[2] + pc[2]) / 3]
            if dot(n, sub(eye, mid)) <= 0:
                continue
            lam = max(0.0, dot(n, unit(sub(light, mid))))
            k = 0.16 + 0.84 * lam
            col = tuple(int(min(255, ch * k)) for ch in BASE)
            fill_tri(buf, zb, [scr[a][:2], scr[b][:2], scr[c][:2]], [scr[a][2], scr[b][2], scr[c][2]], col)
            self.drawn += 1
            for e in ((a, b), (b, c), (c, a)):
                self.vis_edges.add(tuple(sorted(e)))
        self.frame = pygame.surfarray.make_surface(buf)
        self.vp = vp
        self.render_ms = (time.perf_counter() - t0) * 1000
        self.dirty = False

    def light_pos(self):
        try:
            return [f.value() for f in self.f_light]
        except ValueError:
            return [160.0, 220.0, -260.0]

    def text(self, s, x, y, color=INK, font=None):
        font = font or self.f_m
        key = (s, color, id(font))
        img = self.cache.get(key)
        if img is None:
            if len(self.cache) > 2500:
                self.cache.clear()
            img = font.render(s, True, color)
            self.cache[key] = img
        self.canvas.blit(img, (x, y))
        return img.get_width()

    def panel(self, r, title=None):
        pygame.draw.polygon(self.canvas, PANEL, cut_box(r, 10))
        pygame.draw.polygon(self.canvas, LINE, cut_box(r, 10), 1)
        if title:
            self.text(title, r[0] + 14, r[1] + 8, ACCENT, self.f_s)

    def dashed(self, a, b, color, step=9):
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        if d < 1:
            return
        n = int(d // step)
        for i in range(0, n, 2):
            p = (a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n)
            q = (a[0] + (b[0] - a[0]) * min(i + 1, n) / n, a[1] + (b[1] - a[1]) * min(i + 1, n) / n)
            pygame.draw.line(self.canvas, color, p, q, 2)

    def draw_main(self):
        r = self.main_r
        if self.dirty:
            self.render_main()
        self.canvas.blit(self.frame, (r[0], r[1]))
        ox, oy = r[0], r[1]
        def pt(q):
            s = self.to_screen(q, self.vp)
            return None if s is None else (ox + s[0], oy + s[1])
        if self.show_wire:
            for a, b in self.vis_edges:
                pa, pb = pt(self.world[a][:3]), pt(self.world[b][:3])
                if pa and pb:
                    pygame.draw.line(self.canvas, (20, 30, 50), pa, pb, 1)
        o = pt([0, 0, 0])
        for vec, col, name in (([140, 0, 0], RED, "x"), ([0, 140, 0], GREEN, "y"), ([0, 0, 140], BLUE, "z")):
            e = pt(vec)
            if o and e:
                pygame.draw.line(self.canvas, col, o, e, 2)
                self.text(name, e[0] + 4, e[1] - 8, col, self.f_s)
        try:
            p1, p2 = [f.value() for f in self.f_p1], [f.value() for f in self.f_p2]
            d = unit(sub(p2, p1))
            if length(d) > 0:
                a = pt([p1[i] - d[i] * 160 for i in range(3)])
                b = pt([p2[i] + d[i] * 160 for i in range(3)])
                if a and b:
                    self.dashed(a, b, ACCENT)
                for q, nm in ((p1, "P1"), (p2, "P2")):
                    s = pt(q)
                    if s:
                        pygame.draw.circle(self.canvas, ACCENT, (int(s[0]), int(s[1])), 4)
                        self.text(nm, s[0] + 7, s[1] - 9, ACCENT, self.f_s)
        except ValueError:
            pass
        if self.box:
            b = self.box
            for i in range(8):
                for k in range(3):
                    if not (i >> k) & 1:
                        c1 = [b[j + 3 * ((i >> j) & 1)] for j in range(3)]
                        c2 = [b[j + 3 * (((i | (1 << k)) >> j) & 1)] for j in range(3)]
                        a1, a2 = pt(c1), pt(c2)
                        if a1 and a2:
                            pygame.draw.line(self.canvas, ACCENT, a1, a2, 1)
            for p, q in self.clip_segs:
                a1, a2 = pt(p), pt(q)
                if a1 and a2:
                    pygame.draw.line(self.canvas, MINT, a1, a2, 4)
            for loop in self.clip_loops:
                for i in range(len(loop)):
                    a1, a2 = pt(loop[i]), pt(loop[(i + 1) % len(loop)])
                    if a1 and a2:
                        pygame.draw.line(self.canvas, MINT, a1, a2, 3)
        s = pt(self.light_pos())
        if s:
            pygame.draw.circle(self.canvas, (255, 235, 120), (int(s[0]), int(s[1])), 7)
            pygame.draw.circle(self.canvas, BG, (int(s[0]), int(s[1])), 7, 1)
        pygame.draw.polygon(self.canvas, LINE, cut_box(r, 10), 2)
        self.text("ПЕРСПЕКТИВА   FOV %d°   дистанция %d" % (self.fov, self.dist), r[0] + 14, r[1] + 8, MINT, self.f_s)
        self.text("ЛКМ - облёт, колесо - приближение, [ ] - угол обзора", r[0] + 14, r[1] + r[3] - 22, DIM, self.f_s)

    def draw_ortho(self, r, title, ix, iy, hlab, vlab):
        self.panel(r, title)
        x0, y0, w, h = r
        px, py = x0 + 38, y0 + 34
        pw, ph = w - 56, h - 56
        us = [v[ix] for v in self.world] + [0.0]
        vs = [v[iy] for v in self.world] + [0.0]
        umin, umax, vmin, vmax = min(us), max(us), min(vs), max(vs)
        k = min(pw / max(umax - umin, 1e-6), ph / max(vmax - vmin, 1e-6))
        cu, cv = (umin + umax) / 2, (vmin + vmax) / 2
        tx = lambda u: px + pw / 2 + (u - cu) * k
        ty = lambda v: py + ph / 2 - (v - cv) * k
        step = nice(48 / k)
        a = math.ceil((cu - pw / 2 / k) / step)
        while a * step <= cu + pw / 2 / k:
            sx = int(tx(a * step))
            pygame.draw.line(self.canvas, PANEL2, (sx, py), (sx, py + ph))
            self.text("%g" % round(a * step, 6), sx - 8, py + ph + 3, DIM, self.f_s)
            a += 1
        a = math.ceil((cv - ph / 2 / k) / step)
        while a * step <= cv + ph / 2 / k:
            sy = int(ty(a * step))
            pygame.draw.line(self.canvas, PANEL2, (px, sy), (px + pw, sy))
            self.text("%g" % round(a * step, 6), x0 + 4, sy - 8, DIM, self.f_s)
            a += 1
        ax, ay = int(tx(0)), int(ty(0))
        pygame.draw.line(self.canvas, RED, (px, ay), (px + pw, ay), 2)
        pygame.draw.line(self.canvas, GREEN, (ax, py), (ax, py + ph), 2)
        self.text(hlab, px + pw - 12, ay - 22, RED, self.f_m)
        self.text(vlab, ax + 6, py - 4, GREEN, self.f_m)
        for a_, b_ in self.mesh.feat:
            pa, pb = self.world[a_], self.world[b_]
            pygame.draw.line(self.canvas, BASE, (tx(pa[ix]), ty(pa[iy])), (tx(pb[ix]), ty(pb[iy])), 1)
        if self.box:
            b = self.box
            corners = [(tx(b[ix]), ty(b[iy])), (tx(b[ix + 3]), ty(b[iy])), (tx(b[ix + 3]), ty(b[iy + 3])), (tx(b[ix]), ty(b[iy + 3]))]
            pygame.draw.polygon(self.canvas, ACCENT, corners, 1)
            for p, q in self.clip_segs:
                pygame.draw.line(self.canvas, MINT, (tx(p[ix]), ty(p[iy])), (tx(q[ix]), ty(q[iy])), 3)
            for loop in self.clip_loops:
                pts = [(tx(p[ix]), ty(p[iy])) for p in loop]
                pygame.draw.polygon(self.canvas, MINT, pts, 2)
        self.text("масштаб: 1 деление = %g" % step, x0 + w - 150, y0 + 8, DIM, self.f_s)

    def draw_info(self):
        r = (340, 630, 665, 236)
        self.panel(r, "МАТРИЦА МОДЕЛИ M (результирующая)")
        for i in range(4):
            row = "  ".join("%9.3f" % self.M[i][j] for j in range(4))
            self.text(row, r[0] + 14, r[1] + 32 + i * 21, INK, self.f_mono)
        d = det3(self.M)
        self.text("det M = %.4f%s" % (d, "  - зеркало, обход инвертирован" if d < 0 else ""), r[0] + 14, r[1] + 120, MINT if d >= 0 else ACCENT, self.f_s)
        if len(self.hist) == 2:
            A, B = self.hist[0][1], self.hist[1][1]
            ab, ba = mul(A, B), mul(B, A)
            dm = max(abs(ab[i][j] - ba[i][j]) for i in range(4) for j in range(4))
            self.text("max|AB - BA| = %.4f  (%s)" % (dm, "порядок важен" if dm > 1e-9 else "коммутируют"), r[0] + 14, r[1] + 140, INK, self.f_s)
            self.text("A: %s, B: %s" % (self.hist[0][0], self.hist[1][0]), r[0] + 14, r[1] + 158, DIM, self.f_s)
        else:
            self.text("Две операции подряд - проверка AB и BA", r[0] + 14, r[1] + 140, DIM, self.f_s)
        m = self.mesh
        if m.kind == "part":
            self.text("seed %d  |  N = %d  |  M = %d" % (m.seed, m.n, m.m), r[0] + 14, r[1] + 182, INK, self.f_s)
            self.text("Rout %.0f  |  Rin %.1f  |  rhole %.1f" % (m.rout, m.rin, m.rhole), r[0] + 14, r[1] + 200, DIM, self.f_s)
            self.text("H %.1f  |  twist %.1f°  |  taper %.2f" % (m.h, m.twist, m.taper), r[0] + 14, r[1] + 218, DIM, self.f_s)
        else:
            self.text("буква Я: контур из %d вершин" % len(LETTER_YA), r[0] + 14, r[1] + 182, INK, self.f_s)
            self.text("отверстие из %d вершин" % len(LETTER_HOLE), r[0] + 14, r[1] + 200, DIM, self.f_s)
            self.text("толщина H %.0f, без закрутки и сужения" % m.h, r[0] + 14, r[1] + 218, DIM, self.f_s)
        x = r[0] + 350
        V, E, F = len(m.verts), len(m.edges), len(m.tris)
        chi = m.euler()
        self.text("V = %d   E = %d   F = %d" % (V, E, F), x, r[1] + 32, INK)
        self.text("V - E + F = %d  %s" % (chi, "OK (род 1)" if chi == 0 else "ОШИБКА"), x, r[1] + 56, MINT if chi == 0 else RED)
        self.text("каждое ребро в двух гранях: %s" % ("да" if m.closed else "нет"), x, r[1] + 80, MINT if m.closed else RED, self.f_s)
        self.text("центр масс (%.2f; %.2f; %.2f)" % self.center, x, r[1] + 106, INK, self.f_s)
        self.text("площадь поверхности %.1f" % self.area, x, r[1] + 128, INK, self.f_s)
        self.text("знаковый объём %.1f" % self.vol, x, r[1] + 150, INK, self.f_s)
        if self.clip_mode in (1, 2):
            self.text("видно рёбер %d из %d" % (len(self.clip_segs), len(m.feat)), x, r[1] + 172, MINT, self.f_s)
            self.text("СТ и СБ: %d расхождений, макс. %.1e" % (self.clip_miss, self.clip_diff), x, r[1] + 190, DIM, self.f_s)
        elif self.clip_mode == 3:
            self.text("контуров после отсечения: %d" % len(self.clip_loops), x, r[1] + 172, MINT, self.f_s)
        self.text("растеризация %.1f мс, %d FPS" % (self.render_ms, self.clock.get_fps()), x, r[1] + 210, DIM, self.f_s)

    def draw_side(self):
        self.canvas.fill(BG)
        pygame.draw.polygon(self.canvas, PANEL, cut_box((8, 8, 316, 864), 14))
        pygame.draw.polygon(self.canvas, LINE, cut_box((8, 8, 316, 864), 14), 1)
        pygame.draw.rect(self.canvas, ACCENT, (16, 14, 6, 34))
        self.text("ДЕТАЛЬ", 30, 12, INK, self.f_b)
        self.text("по зерну генерации и буква Я", 30, 34, DIM, self.f_s)
        for t, y in self.heads:
            self.text(t, 16, y, ACCENT, self.f_s)
            pygame.draw.line(self.canvas, LINE, (16, y + 17), (304, y + 17))
        for f in self.fields:
            on = f is self.focus
            pygame.draw.polygon(self.canvas, PANEL2 if on else BG, cut_box(f.r, 5))
            pygame.draw.polygon(self.canvas, ACCENT if on else LINE, cut_box(f.r, 5), 1)
            self.text(f.label, f.r[0] + 7, f.r[1] + 4, DIM, self.f_s)
            lw = 24 if len(f.label) > 1 else 18
            shown = f.text + ("|" if on and int(time.time() * 2) % 2 == 0 else "")
            self.text(shown, f.r[0] + lw + 6, f.r[1] + 3, INK)
        mouse = self.mouse
        for b in self.buttons:
            over = hit(b.r, mouse)
            col = ACCENT if b.hot else PANEL2
            if over:
                col = (255, 168, 112) if b.hot else (52, 60, 92)
            pygame.draw.polygon(self.canvas, col, cut_box(b.r, 6))
            pygame.draw.polygon(self.canvas, LINE, cut_box(b.r, 6), 1)
            tw = self.f_m.size(b.label)[0]
            self.text(b.label, b.r[0] + (b.r[2] - tw) // 2, b.r[1] + (b.r[3] - 18) // 2, BG if b.hot else INK)

    def draw(self):
        self.mouse = self.to_logical(pygame.mouse.get_pos())
        self.draw_side()
        self.draw_main()
        self.draw_ortho(self.ortho_r[0], "СПЕРЕДИ   Oxy", 0, 1, "x", "y")
        self.draw_ortho(self.ortho_r[1], "СВЕРХУ   Oxz", 0, 2, "x", "z")
        self.draw_ortho(self.ortho_r[2], "СБОКУ   Oyz", 1, 2, "y", "z")
        self.draw_info()
        if time.time() < self.msg_until:
            self.text(self.msg, 20, LH - 30, RED)
        self.win = pygame.display.get_surface()
        ww, wh = self.win.get_size()
        k = min(ww / LW, wh / LH)
        size = (max(1, int(LW * k)), max(1, int(LH * k)))
        self.win.fill(BG)
        self.win.blit(pygame.transform.smoothscale(self.canvas, size), ((ww - size[0]) // 2, (wh - size[1]) // 2))
        pygame.display.flip()

    def to_logical(self, pos):
        ww, wh = self.win.get_size()
        k = min(ww / LW, wh / LH)
        return ((pos[0] - (ww - LW * k) / 2) / k, (pos[1] - (wh - LH * k) / 2) / k)

    def key(self, e):
        if self.focus is None:
            if e.unicode == "[":
                self.fov = max(20, self.fov - 5)
                self.dirty = True
            elif e.unicode == "]":
                self.fov = min(100, self.fov + 5)
                self.dirty = True
            return
        f = self.focus
        if e.key == pygame.K_BACKSPACE:
            f.text = f.text[:-1]
        elif e.key in (pygame.K_RETURN, pygame.K_ESCAPE):
            self.focus = None
        elif e.key == pygame.K_TAB:
            i = self.fields.index(f)
            self.focus = self.fields[(i + 1) % len(self.fields)]
        elif e.unicode and e.unicode in "0123456789-+.,eE" and len(f.text) < (f.r[2] - (24 if len(f.label) > 1 else 18) - 12) // 8:
            f.text += e.unicode
        self.dirty = True
        self.clip_stale = True

    def click(self, pos):
        for b in self.buttons:
            if hit(b.r, pos):
                self.focus = None
                b.fn()
                return
        for f in self.fields:
            if hit(f.r, pos):
                self.focus = f
                return
        self.focus = None
        if hit(self.main_r, pos):
            self.drag = True

    def handle(self, e):
        if e.type == pygame.KEYDOWN:
            self.key(e)
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            self.click(self.to_logical(e.pos))
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            self.drag = False
        elif e.type == pygame.MOUSEMOTION and self.drag:
            ww, wh = self.win.get_size()
            k = min(ww / LW, wh / LH)
            self.yaw = (self.yaw - e.rel[0] / k * 0.45) % 360
            self.pitch = max(-85, min(85, self.pitch + e.rel[1] / k * 0.45))
            self.dirty = True
        elif e.type == pygame.MOUSEWHEEL and hit(self.main_r, self.mouse):
            self.dist = max(120, min(1500, self.dist * 0.9 ** e.y))
            self.dirty = True

    def run(self):
        running = True
        while running:
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    running = False
                else:
                    self.handle(e)
            self.draw()
            self.clock.tick(60)
        pygame.quit()

if __name__ == "__main__":
    App().run()
