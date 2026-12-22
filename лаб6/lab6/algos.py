import math
import numpy as np

EPS = 1e-7
SHRINK = 1e-6
TOUCH = 1e-5
LEFT, RIGHT, BOTTOM, TOP = 1, 2, 4, 8


def code(x, y, w):
    c = 0
    if x < w[0] - EPS:
        c |= LEFT
    elif x > w[2] + EPS:
        c |= RIGHT
    if y < w[1] - EPS:
        c |= BOTTOM
    elif y > w[3] + EPS:
        c |= TOP
    return c


def rect_poly(w):
    return [(w[0], w[1]), (w[2], w[1]), (w[2], w[3]), (w[0], w[3])]


def area(poly):
    s = 0.0
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        s += x1 * y2 - x2 * y1
    return s / 2


def ccw(poly):
    poly = [tuple(p) for p in poly]
    return poly if area(poly) >= 0 else poly[::-1]


def prepare(poly):
    poly = ccw(poly)
    edges = []
    for i in range(len(poly)):
        ax, ay = poly[i]
        bx, by = poly[(i + 1) % len(poly)]
        l = math.hypot(bx - ax, by - ay)
        if l < EPS:
            edges.append((ax, ay, 0.0, 0.0))
        else:
            edges.append((ax, ay, (ay - by) / l, (bx - ax) / l))
    return edges


def is_convex(poly):
    n = len(poly)
    sign = 0
    for i in range(n):
        ax, ay = poly[i]
        bx, by = poly[(i + 1) % n]
        cx, cy = poly[(i + 2) % n]
        cr = (bx - ax) * (cy - by) - (by - ay) * (cx - bx)
        if abs(cr) < EPS:
            continue
        s = 1 if cr > 0 else -1
        if sign and s != sign:
            return False
        sign = s
    return True


def midpoint(s, w, ops=None):
    stack = [tuple(s)]
    found = []
    while stack:
        x1, y1, x2, y2 = stack.pop()
        c1, c2 = code(x1, y1, w), code(x2, y2, w)
        if c1 & c2:
            continue
        if not (c1 | c2):
            found.append((x1, y1, x2, y2))
            continue
        if abs(x2 - x1) < EPS and abs(y2 - y1) < EPS:
            continue
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        if ops is not None:
            ops["half"] += 2
        stack.append((mx, my, x2, y2))
        stack.append((x1, y1, mx, my))
    if not found:
        return None
    return [found[0][0], found[0][1], found[-1][2], found[-1][3]]


def cyrus_beck(s, edges, ops=None):
    x1, y1, x2, y2 = s
    dx, dy = x2 - x1, y2 - y1
    t0, t1 = 0.0, 1.0
    for ax, ay, nx, ny in edges:
        num = nx * (x1 - ax) + ny * (y1 - ay)
        den = nx * dx + ny * dy
        if ops is not None:
            ops["mul"] += 4
        if abs(den) < EPS:
            if num < -EPS:
                return None
            continue
        t = -num / den
        if ops is not None:
            ops["div"] += 1
        if den > 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
    if t0 > t1 + EPS:
        return None
    t1 = max(t0, t1)
    return [x1 + t0 * dx, y1 + t0 * dy, x1 + t1 * dx, y1 + t1 * dy]


def inside_closed(p, edges, margin=0.0):
    for ax, ay, nx, ny in edges:
        if nx * (p[0] - ax) + ny * (p[1] - ay) < margin - EPS:
            return False
    return True


def inside_rings(p, rings):
    c = False
    for ring in rings:
        n = len(ring)
        for i in range(n):
            ax, ay = ring[i]
            bx, by = ring[(i + 1) % n]
            if (ay > p[1]) != (by > p[1]):
                x = ax + (p[1] - ay) * (bx - ax) / (by - ay)
                if x > p[0]:
                    c = not c
    return c


def edge_interval(a, b, edges):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t0, t1 = 0.0, 1.0
    e0 = e1 = None
    for i, (ax, ay, nx, ny) in enumerate(edges):
        num = nx * (a[0] - ax) + ny * (a[1] - ay) - SHRINK
        den = nx * dx + ny * dy
        if abs(den) < EPS:
            if num < -EPS:
                return None
            continue
        t = -num / den
        if den > 0:
            if t > t0:
                t0, e0 = t, i
        else:
            if t < t1:
                t1, e1 = t, i
    if t0 > t1 + EPS:
        return None
    return t0, t1, e0, e1


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def probe(lst, j, d, p, edges):
    cur = p
    left = 1e-4
    for k in range(1, len(lst) + 1):
        it = lst[(j + d * k) % len(lst)]
        q = it["p"]
        seg = dist(cur, q)
        if seg < EPS:
            continue
        step = min(left, seg / 2) if it["node"] else left
        if it["node"] or seg >= left:
            t = step / seg
            return shifted((cur[0] + (q[0] - cur[0]) * t, cur[1] + (q[1] - cur[1]) * t), edges)
        left -= seg
        cur = q
    return shifted(p, edges)


def shifted(p, edges):
    best = None
    for ax, ay, nx, ny in edges:
        if nx == 0 and ny == 0:
            continue
        v = abs(nx * (p[0] - ax) + ny * (p[1] - ay))
        if best is None or v < best[0]:
            best = (v, nx, ny)
    return (p[0] + best[1] * 1e-6, p[1] + best[2] * 1e-6)


def clip_ring(ring, cpoly, edges):
    n, m = len(ring), len(cpoly)
    subj = []
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        subj.append({"p": a, "node": False})
        r = edge_interval(a, b, edges)
        if r is None:
            continue
        t0, t1, e0, e1 = r
        if t1 - t0 < EPS and t0 > EPS and t1 < 1 - EPS:
            continue
        if t0 > EPS:
            p = (a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0)
            subj.append({"p": p, "node": True, "in": True, "e": e0, "used": False})
        if t1 < 1 - EPS:
            p = (a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1)
            subj.append({"p": p, "node": True, "in": False, "e": e1, "used": False})

    changed = True
    while changed:
        changed = False
        idx = [i for i, it in enumerate(subj) if it["node"]]
        for k, i in enumerate(idx):
            a, b = subj[i], subj[idx[(k + 1) % len(idx)]]
            if a is not b and dist(a["p"], b["p"]) < TOUCH:
                subj = [x for x in subj if x is not a and x is not b]
                changed = True
                break

    nodes = [x for x in subj if x["node"]]
    if not nodes:
        if all(inside_closed(p, edges) for p in ring):
            return [list(ring)]
        cx = sum(p[0] for p in cpoly) / m
        cy = sum(p[1] for p in cpoly) / m
        if inside_rings((cx, cy), [ring]):
            return [list(cpoly)]
        return []

    hits = [[] for _ in range(m)]
    for nd in nodes:
        a, b = cpoly[nd["e"]], cpoly[(nd["e"] + 1) % m]
        l2 = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2
        u = ((nd["p"][0] - a[0]) * (b[0] - a[0]) + (nd["p"][1] - a[1]) * (b[1] - a[1])) / l2
        hits[nd["e"]].append((u, nd))
    clist = []
    for e in range(m):
        clist.append({"p": cpoly[e], "node": False})
        for u, nd in sorted(hits[e], key=lambda h: h[0]):
            clist.append(nd)
    for i, it in enumerate(subj):
        it["si"] = i
    for i, it in enumerate(clist):
        it["ci"] = i

    loops = []
    for start in nodes:
        if not start["in"] or start["used"]:
            continue
        loop = []
        cur = start
        ok = False
        for _ in range(len(nodes) + 2):
            cur["used"] = True
            loop.append(cur["p"])
            step = 1 if cur["in"] else -1
            i = cur["si"] + step
            while not subj[i % len(subj)]["node"]:
                loop.append(subj[i % len(subj)]["p"])
                i += step
            ex = subj[i % len(subj)]
            ex["used"] = True
            loop.append(ex["p"])
            f_in = inside_rings(probe(clist, ex["ci"], 1, ex["p"], edges), [ring])
            b_in = inside_rings(probe(clist, ex["ci"], -1, ex["p"], edges), [ring])
            if not f_in and not b_in:
                break
            d = 1 if f_in else -1
            j = ex["ci"] + d
            while not clist[j % len(clist)]["node"]:
                loop.append(clist[j % len(clist)]["p"])
                j += d
            nxt = clist[j % len(clist)]
            if nxt is start:
                ok = True
                break
            if nxt["used"]:
                break
            cur = nxt
        if ok:
            loops.append(loop)
    return loops


def clean(loop):
    out = []
    for p in loop:
        if not out or dist(p, out[-1]) > EPS:
            out.append(p)
    if len(out) > 1 and dist(out[0], out[-1]) <= EPS:
        out.pop()
    return out


def weiler_atherton(rings, clip):
    cpoly = ccw(clip)
    edges = prepare(cpoly)
    result = []
    for ring in rings:
        ring = [tuple(p) for p in ring]
        for loop in clip_ring(ring, cpoly, edges):
            loop = clean(loop)
            if len(loop) >= 3 and abs(area(loop)) > EPS:
                result.append(loop)
    return result


def aabb_bits(lo, hi, w):
    b = (hi[:, 0] < w[0] - EPS).astype(np.uint8)
    b |= (lo[:, 0] > w[2] + EPS).astype(np.uint8) << 1
    b |= (hi[:, 1] < w[1] - EPS).astype(np.uint8) << 2
    b |= (lo[:, 1] > w[3] + EPS).astype(np.uint8) << 3
    inside = (lo[:, 0] >= w[0] - EPS) & (hi[:, 0] <= w[2] + EPS) & (lo[:, 1] >= w[1] - EPS) & (hi[:, 1] <= w[3] + EPS)
    b |= inside.astype(np.uint8) << 4
    return b


def cyrus_beck_np(S, edges):
    if len(S) == 0:
        return S
    x1, y1, x2, y2 = S.T
    dx, dy = x2 - x1, y2 - y1
    t0 = np.zeros(len(S))
    t1 = np.ones(len(S))
    ok = np.ones(len(S), bool)
    for ax, ay, nx, ny in edges:
        num = nx * (x1 - ax) + ny * (y1 - ay)
        den = nx * dx + ny * dy
        par = np.abs(den) < EPS
        ok &= ~(par & (num < -EPS))
        t = -num / np.where(par, 1.0, den)
        t0 = np.where(~par & (den > 0), np.maximum(t0, t), t0)
        t1 = np.where(~par & (den < 0), np.minimum(t1, t), t1)
    ok &= t0 <= t1 + EPS
    t1 = np.maximum(t0, t1)
    x1, y1, dx, dy, t0, t1 = x1[ok], y1[ok], dx[ok], dy[ok], t0[ok], t1[ok]
    return np.stack([x1 + t0 * dx, y1 + t0 * dy, x1 + t1 * dx, y1 + t1 * dy], axis=1)


def bounds(segs):
    return np.minimum(segs[:, :2], segs[:, 2:]), np.maximum(segs[:, :2], segs[:, 2:])


def clip_array(segs, lo, hi, poly):
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    w = (min(xs), min(ys), max(xs), max(ys))
    bits = aabb_bits(lo, hi, w)
    cand = segs[(bits & 15) == 0]
    return cyrus_beck_np(cand, prepare(poly))
