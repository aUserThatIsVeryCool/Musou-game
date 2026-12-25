"""The village, the railway, the cableway, the gravel works and the camp of the dam stage: what is built of timber, stone and
snow. The dam itself and its machines: tools/gen_dam.py. The same palette and parts as tools/gen_props.py.

Fronts look along +z; the origin is on the ground in the middle of the footprint unless a model says otherwise. The game's
shader whitens whatever looks up; the snow modelled here is what is thick enough to have a shape: blankets on roofs, rolls
on rails and ledges, drifts at the foot of walls. The shader also drifts snow against everything lower than half a metre
above the origin of its mesh: what hangs or rolls (gondola, log) therefore has its mesh in a node far below itself.
"""
import json
import math
import os
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager

import numpy as np

import far
import gen_docks as D
import gen_props as P
import gen_ships as S
import glb
from gen_props import (UP, bbox, beam, curve_tube, frame, ibeam, ladder, lettering, loft, polygonal, qbox, quad, rivets, sbox, sweep,
                       tessellation, torus)
from gen_quay import ramp
from gen_ships import lathe, oriented, rod, save, tint
from glb import Geo, normalize, rot_x, rot_y, rot_z, v3


# The game's snow lies on everything that looks up, whether there is a roof over it or not. For the tops of what stands dry (and
# of what is warm) there are the palette's plain colours, which the shader leaves alone.
BARE = {"wood": "hair_blonde_lo", "wood_new": "hair_blonde", "wood_dark": "hair_hi", "stone": "hair_grey_lo", "soot": "hair_greying", "straw": "hair_blonde",
        "hay": "hair_blonde_hi", "dark": "hair", "iron": "hair_lo"}


# ---------------------------------------------------------------------------
# colour by place
# ---------------------------------------------------------------------------

def lump(x, y, seed=0.0):
    """Soft bumps, 0..1: always the same at the same place."""
    a = math.sin(x * 1.31 + seed * 2.1 + 1.7 * math.sin(y * 0.83 + seed)) + math.sin(y * 1.73 - seed * 1.3 + 1.2 * math.sin(x * 0.71 - seed * 0.7))
    return 0.5 + 0.25 * a


@contextmanager
def dyed(g, *f):
    """What is added inside gets these factors (a grey, or r, g, b) on top of its other stains."""
    f = f if len(f) == 3 else (f[0],) * 3
    mark = {m: len(d["pos"]) for m, d in g.mats.items()}
    yield
    for m, d in g.mats.items():
        for k in range(mark.get(m, 0), len(d["pos"])):
            d["jnt"][k] = tint(*(a * b for a, b in zip(S.TINTS[d["jnt"][k]], f)))


def toned(g, pts, out, col, mat, tones, normals=None):
    """A flat piece with a stain of its own at every corner: tones, one factor or (r, g, b) per point."""
    oriented(g, pts, out, col, mat, normals=normals)
    d = g.mats[mat]
    at = [g._xf(p) for p in pts]
    ids = [tint(*(t if isinstance(t, tuple) else (t, t, t))) for t in tones]
    for k in range(len(d["pos"]) - 3 * (len(pts) - 2), len(d["pos"])):
        p = d["pos"][k]
        d["jnt"][k] = ids[min(range(len(at)), key=lambda i: abs(p[0] - at[i][0]) + abs(p[1] - at[i][1]) + abs(p[2] - at[i][2]))]


def aged(rng, lo=0.7, hi=1.0, grey=0.25):
    """Factors of one weathered board or log: darker or lighter, browner or greyer than the next one."""
    k, q = rng.uniform(lo, hi), rng.uniform(0.0, grey)
    return (k, k * (1 - 0.05 * q), k * (1 - 0.0 * q)) if rng.random() < 0.4 else (k, k * (1 - 0.22 * q), k * (1 - 0.45 * q))


def graded(g, fn):
    """Stains everything by place, on top of the stains already there: fn(x, y, z) -> a grey factor, (r, g, b) or None."""
    for m in g.mats.values():
        for k, p in enumerate(m["pos"]):
            f = fn(float(p[0]), float(p[1]), float(p[2]))
            if f is not None:
                f = f if isinstance(f, tuple) else (f, f, f)
                m["jnt"][k] = tint(*(a * b for a, b in zip(S.TINTS[m["jnt"][k]], f)))


# ---------------------------------------------------------------------------
# snow and ice
# ---------------------------------------------------------------------------

ROUND = ((0.0, 0.0), (0.12, 0.5), (0.45, 0.88), (1.0, 1.0))        # how a blanket of snow rounds off: way in from its edge, height


def _steps(L, free0, free1, r, step, marks=()):
    """Places along a side of a blanket: [(way, 0..1 how much of the overhang, height 0..1)], close together at a free edge,
    one of them at every mark (a ridge)."""
    a = [(r * d, 1 - d, h) for d, h in ROUND] if free0 else [(0.0, 0.0, 1.0)]
    b = [(L - r * d, d - 1, h) for d, h in ROUND][::-1] if free1 else [(L, 0.0, 1.0)]
    knots = [a[-1][0]] + [m for m in marks if a[-1][0] < m < b[0][0]] + [b[0][0]]
    inner = []
    for x0, x1 in zip(knots, knots[1:]):
        n = max(1, int(round((x1 - x0) / step)))
        inner += [(x0 + (x1 - x0) * k / n, 0.0, 1.0) for k in range(1, n + 1)]
    return a + inner[:-1] + b


def snow_sheet(g, at, U, V, t=0.3, over=0.12, free="lrtb", seed=0.0, du=1.3, dv=1.0, melt=(), sag=0.06, col="snow", lip=True):
    """A thick, uneven blanket of snow on a roof. at(u, v): the place on the roof u metres along it (0..U) and v metres across
    (0..V), a little outside as well. At its free edges (l: u = 0, r: u = U, t: v = 0, b: v = V) it is rounded off and hangs
    over by `over`. melt: [(u, v, r)] round which it has sunk (warm chimneys)."""
    r = t * 1.25
    us, vs = _steps(U, "l" in free, "r" in free, r, du), _steps(V, "t" in free, "b" in free, r, dv, getattr(at, "marks", ()))
    rows, base = [], []
    for u, ou, hu in us:
        row, low = [], []
        for v, ov, hv in vs:
            wob = 0.55 + 0.9 * lump(u * 1.1, v * 1.1, seed + 3.0)
            uu, vv = u - ou * over * wob, v - ov * over * wob
            h = t * (0.72 + 0.56 * lump(u * 0.9, v * 0.9, seed)) * hu * hv
            for mu, mv, mr in melt:
                h *= 0.25 + 0.75 * ramp(math.hypot(uu - mu, vv - mv), mr * 0.7, mr * 1.9)
            p = v3(at(uu, vv))
            row.append(p + v3(0, h - sag * max(abs(ou), abs(ov)), 0))
            low.append(v3(at(min(max(uu, 0.0), U), min(max(vv, 0.0), V))))
        rows.append(row)
        base.append(low)
    loft(g, rows, col, "stone", smooth=True, close=False, crease=80, flip=not S._faces_up(rows))
    if glb.FAR or not lip:
        return
    n, m = len(rows), len(rows[0])
    rim = ([[(i, 0) for i in range(n)]] if "t" in free else []) + ([[(i, m - 1) for i in range(n)]] if "b" in free else []) + \
          ([[(0, j) for j in range(m)]] if "l" in free else []) + ([[(n - 1, j) for j in range(m)]] if "r" in free else [])
    for line in rim:                                                                # the underside of what hangs over
        for (i, j), (k, l) in zip(line, line[1:]):
            q = [rows[i][j], rows[k][l], base[k][l], base[i][j]]
            if np.linalg.norm(np.cross(q[2] - q[0], q[3] - q[1])) > 1e-6:
                oriented(g, q, (0, -1, 0), "snow_shade", "stone")


def gabled(a, b, el, er, r=0.3):
    """The surface of a gabled roof for snow_sheet: the ridge runs from a to b, el and er lead from it down to the eaves.
    Returns (at, U, V)."""
    a, b, el, er = v3(a), v3(b), v3(el), v3(er)
    U, L0, L1 = (float(np.linalg.norm(q)) for q in (b - a, el, er))
    d = (b - a) / U

    def at(u, v):
        s = v - L0
        e, L = (el, L0) if s < 0 else (er, L1)
        k = abs(s) / L
        fall = math.hypot(s, r) - 0.8 * r * math.exp(-(s / (4 * r)) ** 2)              # rounded over the ridge
        return a + d * u + v3(e[0] * k, e[1] * fall / L, e[2] * k)
    at.marks = (L0,)
    return at, U, L0 + L1


def slope(a, b, down):
    """One pitch of a roof for snow_sheet: its upper edge from a to b, `down` leads to the lower one."""
    a, b, down = v3(a), v3(b), v3(down)
    U, V = float(np.linalg.norm(b - a)), float(np.linalg.norm(down))
    return (lambda u, v: a + (b - a) * (u / U) + down * (v / V)), U, V


def snow_bar(g, p0, p1, w, t, seed=0.0, step=1.2, col="snow"):
    """A roll of snow on a rail, a beam or a wall from p0 to p1 (the middle of its top), w wide."""
    p0, p1 = v3(p0), v3(p1)
    if glb.FAR and t < glb.FAR * 1.5:
        return
    L = float(np.linalg.norm(p1 - p0))
    s = normalize(np.cross(p1 - p0, UP))
    n = max(2, int(round(L / step)))
    rows = []
    for i in range(n + 1):
        q = i / n
        k = (0.55 if i in (0, n) else 1.0) * (0.65 + 0.7 * lump(q * L * 1.7, seed, seed + 1.0))
        c = p0 + (p1 - p0) * q
        ww = w * (0.94 + 0.16 * lump(q * L * 2.3, 1.0, seed))
        rows.append([c + s * ww * a + v3(0, t * k * h, 0) for a, h in ((-0.5, 0.0), (-0.52, 0.42), (-0.27, 0.95), (0.27, 0.95), (0.52, 0.42), (0.5, 0.0))])
    loft(g, rows, col, "stone", smooth=True, close=False, crease=80, flip=not S._faces_up([r[1:5] for r in rows]))
    for r, d in ((rows[0], p0 - p1), (rows[-1], p1 - p0)):
        oriented(g, r, d, col, "stone")


def snow_cap(g, c, w, d, t, seed=0.0, n=8, over=0.03, square=4.0, lean=0.0):
    """A cushion of snow on a post, a chimney, a box: c the middle of its top, w x d wide."""
    c = v3(c)
    if glb.FAR and max(w, d) < glb.FAR * 3:
        return
    rows = []
    for k, y in ((1.0, 0.0), (1.05, 0.34), (0.84, 0.8), (0.42, 1.0), (0.0, 1.05)):
        ring = P.sring(c + v3(lean * y * w, y * t, 0), (w / 2 + over) * k, (d / 2 + over) * k, n, square if k > 0.8 else 2.4, math.pi / n)
        rows.append([p + v3(0, t * 0.22 * (lump(p[0] * 3, p[2] * 3, seed) - 0.5) * (1 if 0 < y else 0), 0) for p in ring])
    loft(g, rows, "snow", "stone", smooth=True, crease=85)


def drift(g, a, b, out, h=0.45, d=0.9, seed=0.0, step=0.8, soft=1.3):
    """Snow blown against the foot of a wall from a to b; out: away from the wall; at most h high and d deep, running out over
    `soft` metres at both ends."""
    a, b, out = v3(a), v3(b), normalize(v3(out))
    L = float(np.linalg.norm(b - a))
    n = max(6, int(round(L / step)))
    soft = min(soft, L * 0.45)
    rows = []
    for i in range(n + 1):
        q = i / n
        end = math.sin(min(min(q, 1 - q) * L / soft, 1.0) * math.pi / 2)
        k = (0.42 + 0.7 * lump(q * L * 0.9, 2.0, seed)) * end + 0.02
        e = (0.62 + 0.5 * lump(q * L * 0.7, 5.0, seed + 2.0)) * (0.35 + 0.65 * end)
        c = a + (b - a) * q
        rows.append([c + out * (d * e * x) + v3(0, h * k * y - (0.03 if x > 0.9 else 0.0), 0) for x, y in ((-0.03, 1.0), (0.16, 0.9), (0.4, 0.52), (0.68, 0.17), (1.0, 0.0))])
    loft(g, rows, "snow", "stone", smooth=True, close=False, crease=85, flip=not S._faces_up(rows))


def icicles(g, rng, a, b, lo=0.12, hi=0.55, per_m=4.5, seed=0.0, r=0.034):
    """A row of icicles under an edge from a to b, in clusters."""
    a, b = v3(a), v3(b)
    L = float(np.linalg.norm(b - a))
    n = int(L * per_m)
    for i in range(n):
        q = (i + rng.uniform(0.1, 0.9)) / n
        k = lump(q * L * 1.9, 0.3, seed)
        ln = (lo + (hi - lo) * max(k - 0.25, 0.0) ** 1.4 * 1.5) * rng.uniform(0.55, 1.15)
        skip = rng.random() > 0.45 + 0.6 * k
        w = r * (0.55 + 0.9 * ln / hi)
        if glb.FAR or skip:
            continue
        p, tip = a + (b - a) * q + v3(0, 0.02, 0), a + (b - a) * q - v3(rng.uniform(-0.02, 0.02), ln, 0)
        ring = [v3(math.cos(t), 0.0, math.sin(t)) for t in (0.4, 1.97, 3.54, 5.11)]
        for j in range(4):
            u, v = ring[j], ring[(j + 1) % 4]
            oriented(g, [p + u * w, p + v * w, tip], u + v, "ice", "stone", normals=[u, v, normalize(u + v)])


# ---------------------------------------------------------------------------
# walls (in a wall frame: x right, y up, z out of the wall)
# ---------------------------------------------------------------------------

def _clip(poly, a, b, c):
    """A convex polygon [(x, y)] cut off where a x + b y > c."""
    out = []
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]
        fp, fq = a * p[0] + b * p[1] - c, a * q[0] + b * q[1] - c
        if fp <= 1e-9:
            out.append(p)
        if (fp < -1e-9 and fq > 1e-9) or (fp > 1e-9 and fq < -1e-9):
            t = fp / (fp - fq)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def wall(g, x0, x1, y0, y1, col, holes=(), mat="stone", z=0.0, step=1.5, cut=()):
    """A flat wall with rectangular holes [(x0, y0, x1, y1)], in panels small enough for the baked shade to fall off softly.
    cut: lines (a, b, c): nothing stands where a x + b y > c (the slopes of a gable)."""
    holes = [h for h in holes if h[2] - h[0] > 0.01]

    def lines(a, b, marks):
        s = sorted({a, b} | {m for m in marks if a < m < b})
        out = [s[0]]
        for p, q in zip(s, s[1:]):
            n = max(1, int(math.ceil((q - p) / step - 0.3))) if not glb.FAR else 1
            out += [p + (q - p) * k / n for k in range(1, n + 1)]
        return out
    xs, ys = lines(x0, x1, [v for h in holes for v in (h[0], h[2])]), lines(y0, y1, [v for h in holes for v in (h[1], h[3])])
    for ya, yb in zip(ys, ys[1:]):
        run = None
        for xa, xb in zip(xs, xs[1:]):
            mx, my = (xa + xb) / 2, (ya + yb) / 2
            open_ = any(h[0] < mx < h[2] and h[1] < my < h[3] for h in holes)
            if glb.FAR and not cut:                                                    # (from afar: long strips)
                if open_:
                    if run is not None:
                        oriented(g, [(run, ya, z), (xa, ya, z), (xa, yb, z), (run, yb, z)], (0, 0, 1), col, mat)
                    run = None
                elif run is None:
                    run = xa
                continue
            if open_:
                continue
            q = [(xa, ya), (xb, ya), (xb, yb), (xa, yb)]
            for c in cut:
                q = _clip(q, *c) if q else q
            if len(q) > 2:
                oriented(g, [(p[0], p[1], z) for p in q], (0, 0, 1), col, mat)
        if run is not None:
            oriented(g, [(run, ya, z), (xs[-1], ya, z), (xs[-1], yb, z), (run, yb, z)], (0, 0, 1), col, mat)


def spans(x0, x1, ya, yb, holes):
    """The stretches of x0..x1 that no hole takes out of a course between ya and yb."""
    out, cur = [], x0
    for a, c in sorted((h[0], h[2]) for h in holes if h[1] < (ya + yb) / 2 < h[3]):
        if a > cur + 0.02:
            out.append((cur, min(a, x1)))
        cur = max(cur, c)
    if x1 > cur + 0.02:
        out.append((cur, x1))
    return out


def log_wall(g, rng, x0, x1, y0, y1, h=0.27, holes=(), col="wood_dark_x", out=0.085, cut=(), lo=0.62, hi=1.0, z=0.0):
    """A wall of round logs lying on each other; from afar just the wall."""
    n = max(1, int(round((y1 - y0) / h)))
    h = (y1 - y0) / n
    tones = [aged(rng, lo, hi) for _ in range(n)]
    if glb.FAR:
        wall(g, x0, x1, y0, y1, col, holes, "cloth", z + out * 0.6, cut=cut)
        return
    wall(g, x0, x1, y0, y1, "soot", [(a + 0.02, b + 0.02, c - 0.02, d - 0.02) for a, b, c, d in holes], "cloth", z - 0.05, 99.0, cut)     # (no light through the chinks)
    prof = [(0.0, 0.0), (0.24, 0.86), (0.76, 0.86), (1.0, 0.0)]
    nrm = [normalize(v3(0, b, a)) for a, b in ((0.5, -1.0), (1.0, -0.35), (1.0, 0.16), (1.0, 0.24))]    # (steeper, and the game's snow would lie on every log)
    dark = (0.42, 0.9, 1.0, 0.62)
    for k in range(n):
        ya, yb = y0 + k * h, y0 + (k + 1) * h
        a, b = x0, x1
        for ca, cb, cc in cut:                                                         # (a log ends where its middle meets the slope)
            lim = (cc - cb * (ya + yb) / 2) / ca
            a, b = (a, min(b, lim)) if ca > 0 else (max(a, lim), b)
        if b - a < 0.05:
            continue
        t = [tuple(c * d for c in tones[k]) for d in dark]
        for p, q in spans(a, b, ya, yb, holes):
            for i in range(3):
                (s0, o0), (s1, o1) = prof[i], prof[i + 1]
                toned(g, [(p, ya + s0 * h, z + o0 * out), (q, ya + s0 * h, z + o0 * out), (q, ya + s1 * h, z + o1 * out), (p, ya + s1 * h, z + o1 * out)],
                      nrm[i] + nrm[i + 1], col, "cloth", (t[i], t[i], t[i + 1], t[i + 1]), normals=[nrm[i], nrm[i], nrm[i + 1], nrm[i + 1]])


def log_stub(g, p, d, ln, r, col="wood_dark_x", n=5, end="log_end", tone=(1.0, 1.0, 1.0)):
    """The end of a log that sticks out of a wall at p along d."""
    p, d = v3(p), normalize(v3(d))
    u = normalize(np.cross(UP, d)) if abs(d[1]) < 0.9 else v3(1, 0, 0)
    w = np.cross(d, u)
    ring = [u * math.cos(2 * math.pi * k / n + math.pi / n) + w * math.sin(2 * math.pi * k / n + math.pi / n) for k in range(n)]
    with dyed(g, *tone):
        for k in range(n):
            a, b = ring[k], ring[(k + 1) % n]
            na, nb = (normalize(q * v3(1, 0.24 if q[1] > 0 else 1, 1) + v3(0, 0, 0)) if abs(d[1]) < 0.5 else q for q in (a, b))
            oriented(g, [p + a * r, p + b * r, p + b * r + d * ln, p + a * r + d * ln], a + b, col, "cloth", normals=[na, nb, nb, na])
        oriented(g, [p + a * r + d * ln for a in ring], d, end, "cloth")


def log_corners(g, rng, hx, hz, y0, y1, h=0.27, ln=0.24, r=0.125, col="wood_dark_x", sides=5):
    """The notched corners of a log house: the ends of the courses cross and stick out."""
    n = max(1, int(round((y1 - y0) / h)))
    h = (y1 - y0) / n
    for sx in (-1, 1):
        for sz in (-1, 1):
            if glb.FAR:
                if glb.FAR < far.FLAT:
                    qbox(g, (sx * (hx + 0.06), (y0 + y1) / 2, sz * (hz + 0.06)), (0.3, y1 - y0, 0.3), col, "cloth", "xXzZ")
                rng.random()
                continue
            rr = random.Random(rng.random())
            for k in range(n):
                log_stub(g, (sx * (hx - 0.02), y0 + (k + 0.5) * h, sz * (hz - 0.02)), (sx, 0, 0), ln * rr.uniform(0.8, 1.15), r, col, sides, tone=aged(rr, 0.62, 1.0))
                if k < n - 1:
                    log_stub(g, (sx * (hx - 0.02), y0 + (k + 1.0) * h, sz * (hz - 0.02)), (0, 0, sz), ln * rr.uniform(0.8, 1.15), r, col, sides, tone=aged(rr, 0.62, 1.0))


def boarded(g, rng, x0, x1, y0, y1, col="wood_dark", holes=(), w=0.32, batten=0.05, cut=(), z=0.0, lo=0.62, hi=1.0, step=2.2):
    """A wall of upright boards of all shades with battens over the joints."""
    n = max(1, int(round((x1 - x0) / w)))
    w = (x1 - x0) / n
    tones = [aged(rng, lo, hi) for _ in range(n)]
    if glb.FAR:
        wall(g, x0, x1, y0, y1, col, holes, "cloth", z, cut=cut)
        return
    for k in range(n):
        a, b = x0 + k * w, x0 + (k + 1) * w
        with dyed(g, *tones[k]):
            wall(g, a, b, y0, y1, col, [h for h in holes if h[0] < b and h[2] > a], "cloth", z, step, cut)
        if batten and k:
            top = y1
            for ca, cb, cc in cut:
                top = min(top, (cc - ca * a) / cb - 0.02)
            if top < y0 + 0.1:
                continue
            for p, q in spans(y0, top, a - 0.01, a + 0.01, [(h[1], h[0] - batten / 2, h[3], h[2] + batten / 2) for h in holes]):
                with dyed(g, *tones[k - 1]):
                    qbox(g, (a, (p + q) / 2, z + 0.014), (batten, q - p, 0.028), col, "cloth", "ZxX")


def reveal(g, x, yb, w, h, depth, col, mat="stone"):
    """The four sides of a hole in a wall."""
    if glb.FAR >= far.FLAT and depth < 0.4:
        return
    a, b, c, d = x - w / 2, x + w / 2, yb, yb + h
    oriented(g, [(a, c, 0), (a, d, 0), (a, d, -depth), (a, c, -depth)], (1, 0, 0), col, mat)
    oriented(g, [(b, c, 0), (b, d, 0), (b, d, -depth), (b, c, -depth)], (-1, 0, 0), col, mat)
    oriented(g, [(a, d, 0), (b, d, 0), (b, d, -depth), (a, d, -depth)], (0, -1, 0), col, mat)
    oriented(g, [(a, c, 0), (b, c, 0), (b, c, -depth), (a, c, -depth)], (0, 1, 0), col, mat)


def shutter(g, x, yb, w, h, col, mark="wood_white", z=0.05, kind="diamond"):
    """A shutter folded back against the wall: boards on two ledges, with a painted figure."""
    f = z + 0.018
    qbox(g, (x, yb + h / 2, z), (w, h, 0.036), col, "cloth", "ZxXyY")
    if glb.FAR >= far.FLAT:
        return
    for y in (0.16, 0.84):
        qbox(g, (x, yb + h * y, f + 0.008), (w - 0.03, 0.07, 0.016), col, "cloth", "ZyY")
    if kind == "diamond":
        for k, c in ((1.0, mark), (0.45, col)):
            oriented(g, [(x - w * 0.3 * k, yb + h / 2, f + 0.004 / k), (x, yb + h / 2 - w * 0.5 * k, f + 0.004 / k), (x + w * 0.3 * k, yb + h / 2, f + 0.004 / k), (x, yb + h / 2 + w * 0.5 * k, f + 0.004 / k)], (0, 0, 1), c, "cloth")
    elif kind == "chevron":
        a, b, y0, y1 = x - w / 2 + 0.02, x + w / 2 - 0.02, yb + h * 0.22, yb + h * 0.78
        ym = (y0 + y1) / 2
        oriented(g, [(a, y0, f + 0.004), (b, ym, f + 0.004), (a, y1, f + 0.004)], (0, 0, 1), mark, "cloth")
    elif kind == "heart":
        y = yb + h * 0.56
        s = w * 0.26
        oriented(g, [(x, y - s * 1.1, f + 0.003), (x + s, y + s * 0.15, f + 0.003), (x + s * 0.55, y + s * 0.75, f + 0.003), (x, y + s * 0.3, f + 0.003)], (0, 0, 1), "black", "cloth")
        oriented(g, [(x, y - s * 1.1, f + 0.003), (x - s, y + s * 0.15, f + 0.003), (x - s * 0.55, y + s * 0.75, f + 0.003), (x, y + s * 0.3, f + 0.003)], (0, 0, 1), "black", "cloth")


def small_window(g, dark, rng, x, yb, w, h, lit=0.25, deep=0.15, reveal_col="wood_dark", reveal_mat="cloth", sash="wood_white", sur="wood", sw=0.11, out=0.11,
                 leaves=None, mark="wood_white", kind="diamond", head=None, bars=2, snow=True, base=0.0, sill=True):
    """A small mountain window: panes set back into the wall, a white sash with glazing bars, boards round it, a sill with
    snow on it, painted shutters. head: None, "gable" or "arch" (a sawn board over it). Returns the hole it needs in the wall."""
    tgt, col, mat = P.pane_target(g, dark, rng, lit)
    seed = rng.uniform(0, 20)
    hole = (x - w / 2, yb, x + w / 2, yb + h)
    if glb.FAR >= far.FLAT:
        if sur:
            quad(g, [(x - w / 2 - sw, yb - sw, out), (x + w / 2 + sw, yb - sw, out), (x + w / 2 + sw, yb + h + sw, out), (x - w / 2 - sw, yb + h + sw, out)], sur, "cloth")
        quad(g, [(x - w / 2, yb, out + 0.03), (x + w / 2, yb, out + 0.03), (x + w / 2, yb + h, out + 0.03), (x - w / 2, yb + h, out + 0.03)], sash, "cloth")
        quad(tgt, [(x - w / 2 + 0.07, yb + 0.07, out + 0.06), (x + w / 2 - 0.07, yb + 0.07, out + 0.06), (x + w / 2 - 0.07, yb + h - 0.07, out + 0.06), (x - w / 2 + 0.07, yb + h - 0.07, out + 0.06)], col, mat)
        hole = (x, yb, x, yb)                                                            # (painted on the wall)
    else:
        reveal(g, x, yb, w, h, deep, reveal_col, reveal_mat)
        quad(tgt, [(x - w / 2, yb, -deep + 0.004), (x + w / 2, yb, -deep + 0.004), (x + w / 2, yb + h, -deep + 0.004), (x - w / 2, yb + h, -deep + 0.004)], col, mat)
        zz = -deep + 0.03
        for s in (-1, 1):
            qbox(g, (x + s * (w / 2 - 0.035), yb + h / 2, zz), (0.07, h, 0.05), sash, "cloth", "Z")
            qbox(g, (x, yb + h / 2 + s * (h / 2 - 0.035), zz), (w - 0.14, 0.07, 0.05), sash, "cloth", "Z")
        qbox(g, (x, yb + h / 2, zz + 0.004), (0.055, h - 0.14, 0.045), sash, "cloth", "Z")
        for k in range(1, bars + 1):
            qbox(g, (x, yb + h * k / (bars + 1), zz), (w - 0.14, 0.032, 0.03), sash, "cloth", "Z")
        if sur:
            t = out + base
            for s in (-1, 1):
                qbox(g, (x + s * (w / 2 + sw / 2), yb + h / 2, t / 2), (sw, h, t), sur, "cloth", "ZxX")
            qbox(g, (x, yb + h + sw / 2, t / 2 + 0.01), (w + 2 * sw + 0.08, sw, t + 0.02), sur, "cloth", "ZxXyY")
            if head:
                y = yb + h + sw
                pts = {"gable": [(-0.5, 0.0), (0.5, 0.0), (0.5, 0.05), (0.0, 0.24), (-0.5, 0.05)],
                       "arch": [(-0.5, 0.0), (0.5, 0.0), (0.5, 0.04), (0.28, 0.07), (0.15, 0.17), (0.0, 0.21), (-0.15, 0.17), (-0.28, 0.07), (-0.5, 0.04)]}[head]
                ww = w + 2 * sw + 0.02
                oriented(g, [(x + a * ww, y + b * ww, t * 0.8) for a, b in pts], (0, 0, 1), sur, "cloth")
                for (a, b), (c, d) in zip(pts[2:], pts[3:]):
                    oriented(g, [(x + a * ww, y + b * ww, 0.0), (x + a * ww, y + b * ww, t * 0.8), (x + c * ww, y + d * ww, t * 0.8), (x + c * ww, y + d * ww, 0.0)], (0, 1, 0), sur, "cloth")
        if sill:
            qbox(g, (x, yb - 0.04, (out + 0.07 - deep) / 2), (w + 2 * sw + 0.12, 0.08, out + 0.07 + deep), sur or sash, "cloth", "ZxXyY")
            if snow:
                snow_bar(g, (x - w / 2 - sw * 0.6, yb - 0.005, out - 0.03), (x + w / 2 + sw * 0.6, yb - 0.005, out - 0.03), 0.17, 0.1, seed, 0.5)
    if leaves:
        lw = w / 2 + 0.02
        for s in (-1, 1):
            shutter(g, x + s * (w / 2 + (sw if sur else 0.0) + lw / 2 + 0.02), yb, lw, h, leaves, mark, out - 0.02 + base, kind if s > 0 or kind != "chevron" else "chevron")
    return hole


def heavy_door(g, rng, x, w, h, y0=0.0, col="wood", post="wood_dark", deep=0.14, pw=0.17, out=0.06, star=True, light=None):
    """A plank door between heavy timbers: boards laid as a star, iron strap hinges, a ring. Returns the hole it needs."""
    quads = [((-0.5, 0.0), (0.0, 0.5), (-0.5, 0.5)), ((-0.5, 0.0), (0.0, 0.0), (0.0, 0.5)), ((0.0, 0.0), (0.5, 0.0), (0.0, 0.5)), ((0.5, 0.0), (0.5, 0.5), (0.0, 0.5)),
             ((-0.5, 0.5), (0.0, 0.5), (-0.5, 1.0)), ((0.0, 0.5), (0.0, 1.0), (-0.5, 1.0)), ((0.0, 0.5), (0.5, 1.0), (0.0, 1.0)), ((0.0, 0.5), (0.5, 0.5), (0.5, 1.0))]
    tones = [aged(rng, 0.72, 1.0, 0.15) for _ in quads]
    if glb.FAR >= far.FLAT:                                                              # (from afar: painted on the wall)
        quad(g, [(x - w / 2 - pw, y0, out), (x + w / 2 + pw, y0, out), (x + w / 2 + pw, y0 + h + pw, out), (x - w / 2 - pw, y0 + h + pw, out)], post, "cloth")
        quad(g, [(x - w / 2, y0, out + 0.03), (x + w / 2, y0, out + 0.03), (x + w / 2, y0 + h, out + 0.03), (x - w / 2, y0 + h, out + 0.03)], col, "cloth")
        return x, y0, x, y0
    z = -deep + 0.03
    if glb.FAR or not star:
        quad(g, [(x - w / 2, y0, z), (x + w / 2, y0, z), (x + w / 2, y0 + h, z), (x - w / 2, y0 + h, z)], col, "cloth")
    else:
        for k, (pts, f) in enumerate(zip(quads, tones)):
            with dyed(g, *f):
                oriented(g, [(x + a * w, y0 + b * h, z) for a, b in pts], (0, 0, 1), col if k % 2 else col + "_x", "cloth")
        for a, b in (((-0.5, 0.0), (0.0, 0.5)), ((0.5, 0.0), (0.0, 0.5)), ((-0.5, 1.0), (0.0, 0.5)), ((0.5, 1.0), (0.0, 0.5))):
            beam(g, (x + a[0] * w, y0 + a[1] * h, z + 0.012), (x + b[0] * w, y0 + b[1] * h, z + 0.012), 0.05, 0.024, col, "cloth", up=(0, 0, 1), bevel=0, faces="xXzZ")
    if not glb.FAR:
        for y in (0.2, 0.8):
            qbox(g, (x - w * 0.12, y0 + h * y, z + 0.03), (w * 0.74, 0.055, 0.014), "iron", "metal", "ZyYX")
        torus(g, (x + w * 0.38, y0 + h * 0.47, z + 0.05), (0, 0.3, 1), 0.055, 0.011, "iron", seg=8, sides=3)
    if light:                                                                          # a small pane in the door
        quad(g, [(x - 0.12, y0 + h * 0.7, z + 0.034), (x + 0.12, y0 + h * 0.7, z + 0.034), (x + 0.12, y0 + h * 0.7 + 0.24, z + 0.034), (x - 0.12, y0 + h * 0.7 + 0.24, z + 0.034)], light, "glow" if light.startswith("glow") else "metal")
        for a, b, c, d in ((0.0, 0.0, 0.3, 0.03), (0.0, 0.24, 0.3, 0.03), (-0.135, 0.12, 0.03, 0.24), (0.135, 0.12, 0.03, 0.24), (0.0, 0.12, 0.02, 0.24)):
            qbox(g, (x + a, y0 + h * 0.7 + b, z + 0.04), (c, d, 0.02), post, "cloth", "Z")
    for s in (-1, 1):
        qbox(g, (x + s * (w / 2 + pw / 2), y0 + h / 2, (out - deep) / 2), (pw, h, out + deep), post, "cloth", "ZxX")
    bbox(g, (x, y0 + h + pw * 0.55, (out - deep) / 2 + 0.02), (w + 2 * pw + 0.16, pw * 1.1, out + deep + 0.04), post + "_x", "cloth", 0.02, "ZxXyY")
    return x - w / 2 - pw, y0, x + w / 2 + pw, y0 + h + pw


# ---------------------------------------------------------------------------
# timber
# ---------------------------------------------------------------------------

FRET = {                                                                                 # half widths of a sawn board by height (0..1)
    "vase": ((0.0, 0.46), (0.13, 0.46), (0.25, 0.2), (0.46, 0.44), (0.66, 0.2), (0.86, 0.46), (1.0, 0.46)),
    "wave": ((0.0, 0.46), (0.12, 0.46), (0.3, 0.22), (0.5, 0.46), (0.7, 0.22), (0.88, 0.46), (1.0, 0.46)),
    "plain": ((0.0, 0.42), (0.2, 0.42), (0.32, 0.24), (0.68, 0.24), (0.8, 0.42), (1.0, 0.42)),
}


def fretwork(g, rng, a, b, y0, y1, out, kind="vase", pitch=0.21, col="wood", t=0.014, lo=0.7, hi=1.0, back=True):
    """The sawn boards of a balcony's railing from a to b (x, z on the ground plan) between two heights; out: away from the house."""
    a, b, out = v3(a[0], 0, a[1]), v3(b[0], 0, b[1]), v3(out)
    L = float(np.linalg.norm(b - a))
    d = (b - a) / L
    n = max(1, int(round(L / pitch)))
    p = L / n
    prof = FRET[kind]
    for k in range(n):
        f = aged(rng, lo, hi)
        c = a + d * (k + 0.5) * p
        if glb.FAR:
            continue
        with dyed(g, *f):
            for s in (1, -1) if back else (1,):
                for (ya, wa), (yb, wb) in zip(prof, prof[1:]):
                    q = [c + d * x * p + v3(0, y0 + (y1 - y0) * y, 0) + out * s * t / 2 for x, y in ((-wa, ya), (wa, ya), (wb, yb), (-wb, yb))]
                    oriented(g, q, out * s, col, "cloth")
    if glb.FAR:                                                                          # a panel, darker for what shows through it
        with dyed(g, 0.72):
            for s in (1, -1):
                oriented(g, [a + v3(0, y0, 0), b + v3(0, y0, 0), b + v3(0, y1, 0), a + v3(0, y1, 0)], out * s, col, "cloth")


def bracket(g, p, out, ln, w=0.2, h=0.22, n=3, col="wood_dark_x", tone=1.0):
    """The head of a purlin on carved brackets: beams one under the other, each shorter than the one above, with rounded
    noses. p: where the top of the purlin meets the wall."""
    p, out = v3(p), normalize(v3(out))
    s = np.cross(UP, out)
    for k in range(n):
        L = ln * (1.0, 0.62, 0.34, 0.18)[k]
        if glb.FAR and k > (1 if glb.FAR < far.FLAT else 0):
            break
        y1, y0 = -k * h, -(k + 1) * h
        prof = [(0.0, y1), (L, y1), (L, y0 + h * 0.62), (L - h * 0.3, y0 + h * 0.16), (L - h * 0.75, y0), (0.0, y0)] if not glb.FAR else [(0.0, y1), (L, y1), (L, y0), (0.0, y0)]
        with dyed(g, tone * (1.0, 0.92, 0.85, 0.8)[k]):
            for q in (-1, 1):
                oriented(g, [p + out * a + v3(0, b, 0) + s * q * w / 2 for a, b in prof], s * q, col, "cloth")
            for (a, b), (c, d) in zip(prof[1:], prof[2:]):
                e = out * (b - d) + v3(0, c - a, 0) * 1.0
                oriented(g, [p + out * a + v3(0, b, 0) - s * w / 2, p + out * a + v3(0, b, 0) + s * w / 2, p + out * c + v3(0, d, 0) + s * w / 2, p + out * c + v3(0, d, 0) - s * w / 2], out + v3(0, -1.0 if abs(a - c) > 1e-6 else 0.0, 0) if k < 9 else e, "log_end" if a == c else col, "cloth")


def barge(g, a, b, out, w=0.3, teeth=12, col="wood", kind="scallop", t=0.024):
    """A barge board along a verge from a (at the eave) to b (at the ridge), its lower edge sawn; out: away from the gable."""
    a, b, out = v3(a), v3(b), v3(out)
    L = float(np.linalg.norm(b - a))
    d = (b - a) / L
    dn = normalize(v3(0, -1, 0) - d * float(np.dot(v3(0, -1, 0), d)))
    for s in (1, -1):
        o = out * (t if s > 0 else 0.0)
        cut = w * (0.62 if kind and not glb.FAR else 1.0)
        n = max(1, int(round(L / 1.6)))
        for k in range(n):
            p, q = a + d * L * k / n + o, a + d * L * (k + 1) / n + o
            oriented(g, [p, q, q + dn * cut, p + dn * cut], out * s, col, "cloth")
        if kind and not glb.FAR:
            for k in range(teeth):
                p, q = a + d * L * k / teeth + o + dn * cut, a + d * L * (k + 1) / teeth + o + dn * cut
                m = (p + q) / 2 + dn * (w - cut)
                e = (q - p)
                pts = [p, q, q - e * 0.12 + dn * (w - cut) * 0.72, m, p + e * 0.12 + dn * (w - cut) * 0.72] if kind == "scallop" else [p, q, m]
                oriented(g, pts, out * s, col, "cloth")
    if not glb.FAR:
        oriented(g, [a, b, b + out * t, a + out * t], -dn, col, "cloth")
        oriented(g, [a, a + out * t, a + out * t + dn * w * 0.62, a + dn * w * 0.62], -d, col, "cloth")


class Roof:
    """A gabled mountain roof with its ridge along z: hx half the width of the house, ye the height of the wall's outer edge
    under the roof, m the slope; ex how far the eaves stand out, z0 / z1 the ends of the ridge, t the thickness."""

    def __init__(self, hx, ye, m, ex, z0, z1, t=0.17):
        self.hx, self.ye, self.m, self.ex, self.z0, self.z1, self.t = hx, ye, m, ex, z0, z1, t
        self.top = ye + hx * m
        self.X = hx + ex
        self.lift = t * math.hypot(1.0, m)

    def under(self, x):
        return self.top - abs(x) * self.m

    def build(self, g, rng, wall_z, cover="shingle", soffit="wood_dark", board="wood", teeth=13, kind="scallop", rafters=0.9, snow=0.3, seed=1.0, melt=(), ice=0.5, over=0.14, barge_w=0.3, du=1.3, dv=1.0, verges=(1, -1)):
        """wall_z: (back, front) of the walls: the rafters show outside them. verges: which gables have a barge board (1: at z1, -1: at z0)."""
        X, z0, z1, m, t = self.X, self.z0, self.z1, self.m, self.lift
        nx, nz = (4, max(3, int((z1 - z0) / 1.8))) if not glb.FAR else (1, 1)
        for s in (-1, 1):
            oriented(g, [(0, self.top + t, z0), (0, self.top + t, z1), (s * X, self.under(X) + t, z1), (s * X, self.under(X) + t, z0)], (s * m, 1, 0), cover, "stone")
            for i in range(nx):                                                          # the boards seen from below
                for j in range(nz):
                    xa, xb, za, zb = X * i / nx, X * (i + 1) / nx, z0 + (z1 - z0) * j / nz, z0 + (z1 - z0) * (j + 1) / nz
                    oriented(g, [(s * xa, self.under(xa), za), (s * xb, self.under(xb), za), (s * xb, self.under(xb), zb), (s * xa, self.under(xa), zb)], (-s * m, -1, 0), soffit, "cloth")
            y = self.under(X)
            for k in range(3 if not glb.FAR else 1):                                      # the edge of the eaves, a course of shingles over a board
                zz = [z0 + (z1 - z0) * q / (3 if not glb.FAR else 1) for q in (k, k + 1)]
                oriented(g, [(s * X, y - 0.02, zz[0]), (s * X, y - 0.02, zz[1]), (s * X, y + t, zz[1]), (s * X, y + t, zz[0])], (s, 0, 0), soffit + "_x", "cloth")
            for z, q in ((z1, 1), (z0, -1)):
                if q not in verges:
                    continue
                barge(g, (s * (X + 0.04), self.under(X + 0.04) + t + 0.01, z), (0, self.top + t + 0.01, z), (0, 0, q), barge_w, teeth, board, kind)
            n = max(2, int(round((z1 - z0 - 0.3) / rafters)))                                 # rafter ends under the eaves
            for k in range(n + 1):
                z = z0 + 0.15 + (z1 - z0 - 0.3) * k / n
                inner = self.hx - 0.05 if wall_z[0] < z < wall_z[1] else 0.12
                f = rng.uniform(0.75, 1.0)
                if glb.FAR and (glb.FAR >= far.FLAT or not wall_z[0] < z < wall_z[1]):
                    continue
                with dyed(g, f):
                    beam(g, (s * inner, self.under(inner) - 0.07, z), (s * (X - 0.05), self.under(X - 0.05) - 0.07, z), 0.12, 0.15, soffit + "_x", "cloth", up=UP, bevel=0, faces="xXzZY")
        if snow:
            at, U, V = gabled((0, self.top + t, z0), (0, self.top + t, z1), (-X, -X * m, 0), (X, -X * m, 0))
            c = X * math.hypot(1.0, m)
            snow_sheet(g, at, U, V, snow, over, "lrtb", seed, du, dv, melt=[(z - z0, c + x * math.hypot(1.0, m), r) for x, z, r in melt])
            if ice:
                for s in (-1, 1):
                    icicles(g, rng, (s * (X + 0.05), self.under(X) - 0.0, z0 + 0.1), (s * (X + 0.05), self.under(X) - 0.0, z1 - 0.1), 0.1, ice, 4.0, seed + s)


def stone_chimney(g, x, z, y0, y1, w=0.85, d=0.65, col="masonry", seed=0.0, roof=True, snow=False):
    """A stack of rubble stone; the smoke goes out at the sides under a slab on four stones. Warm: no snow lies on it."""
    n = max(1, int(round((y1 - y0) / 1.0)))
    for k in range(n):
        ya, yb = y0 + (y1 - y0) * k / n, y0 + (y1 - y0) * (k + 1) / n
        bbox(g, (x, (ya + yb) / 2, z), (w, yb - ya, d), col, "stone", 0.05, "xXzZ")
    bbox(g, (x, y1 + 0.05, z), (w + 0.16, 0.1, d + 0.16), "granite", "stone", 0.03, "xXzZyY")
    if roof:
        qbox(g, (x, y1 + 0.2, z), (w - 0.24, 0.22, d - 0.24), "soot", "cloth", "xXzZ")
        for sx in (-1, 1):
            for sz in (-1, 1):
                qbox(g, (x + sx * (w / 2 - 0.07), y1 + 0.2, z + sz * (d / 2 - 0.07)), (0.15, 0.2, 0.15), "granite", "stone", "xXzZ")
        bbox(g, (x, y1 + 0.35, z), (w + 0.2, 0.09, d + 0.2), "granite", "stone", 0.03)
        for s in (-1, 1):
            oriented(g, [(x - w / 2 - 0.06, y1 + 0.4, z + s * (d / 2 + 0.06)), (x + w / 2 + 0.06, y1 + 0.4, z + s * (d / 2 + 0.06)), (x + w / 2 + 0.06, y1 + 0.62, z), (x - w / 2 - 0.06, y1 + 0.62, z)], (0, 1, s), BARE["soot"], "stone")
            oriented(g, [(x + s * (w / 2 + 0.06), y1 + 0.4, z - d / 2 - 0.06), (x + s * (w / 2 + 0.06), y1 + 0.4, z + d / 2 + 0.06), (x + s * (w / 2 + 0.06), y1 + 0.62, z)], (s, 0, 0), "granite", "stone")


def cells(rng, w, h, r, gap=0.012, split=0.75):
    """The ends of split firewood packed into w x h: polygons [(x, y), ...] that nearly touch, with their middles."""
    nx, ny = max(1, int(round(w / (r * 1.85)))), max(1, int(round(h / (r * 1.65))))
    pts = [((i + 0.5 + 0.25 * (-1) ** j + rng.uniform(-0.24, 0.24)) * w / nx, (j + 0.5 + rng.uniform(-0.22, 0.22)) * h / ny) for j in range(ny) for i in range(nx)]
    out = []
    for i, (x, y) in enumerate(pts):
        poly = [(max(x - r * 1.5, 0.0), max(y - r * 1.5, 0.0)), (min(x + r * 1.5, w), max(y - r * 1.5, 0.0)), (min(x + r * 1.5, w), min(y + r * 1.5, h)), (max(x - r * 1.5, 0.0), min(y + r * 1.5, h))]
        for k, (a, b) in enumerate(pts):
            dx, dy = a - x, b - y
            q = math.hypot(dx, dy)
            if k == i or q > r * 4.5 or q < 1e-6:
                continue
            poly = _clip(poly, dx / q, dy / q, (dx * (x + a) / 2 + dy * (y + b) / 2) / q - gap)
            if len(poly) < 3:
                break
        if len(poly) > 2:
            out.append(((x, y), poly))
    return out


def firewood(g, rng, x0, x1, y0, y1, z=0.0, deep=0.45, r=0.085, back=True, snow=0.1, ends=True):
    """A stack of split firewood in a wall frame, its ends towards +z."""
    w, h = x1 - x0, y1 - y0
    logs = [(c, p, rng.uniform(-0.05, 0.04), aged(rng, 0.46, 1.0, 0.6), rng.random()) for c, p in cells(rng, w, h, r)]
    seed = rng.uniform(0, 9)
    if glb.FAR >= 0.05:
        with dyed(g, 0.62):
            quad(g, [(x0, y0, z + deep), (x1, y0, z + deep), (x1, y1, z + deep), (x0, y1, z + deep)], "log_end", "cloth")
    else:
        quad(g, [(x0, y0, z + deep - 0.12), (x1, y0, z + deep - 0.12), (x1, y1, z + deep - 0.12), (x0, y1, z + deep - 0.12)], "soot", "cloth")
        for (cx, cy), poly, dz, f, q in logs:
            zf = z + deep + dz
            if q > 0.62:                                                                    # a round one, with its bark and its heart
                with dyed(g, 0.8):
                    oriented(g, [(x0 + a, y0 + b, zf) for a, b in poly], (0, 0, 1), "bark", "cloth")
                poly2 = [(cx + (a - cx) * 0.84, cy + (b - cy) * 0.84) for a, b in poly]
                with dyed(g, *f):
                    oriented(g, [(x0 + a, y0 + b, zf + 0.003) for a, b in poly2], (0, 0, 1), "log_end", "cloth")
                with dyed(g, f[0] * 0.62, f[1] * 0.56, f[2] * 0.48):
                    oriented(g, [(x0 + cx + (a - cx) * 0.3, y0 + cy + (b - cy) * 0.3, zf + 0.006) for a, b in poly[::2]], (0, 0, 1), "log_end", "cloth")
            else:
                with dyed(g, *f):
                    oriented(g, [(x0 + a, y0 + b, zf) for a, b in poly], (0, 0, 1), "log_end" if q < 0.45 else "wood_deck", "cloth")
            with dyed(g, *f):
                if dz > 0.018:                                                            # only those that stand out show their sides
                    for (a, b), (c, d) in zip(poly, poly[1:] + poly[:1]):
                        m = ((a + c) / 2 - cx, (b + d) / 2 - cy)
                        oriented(g, [(x0 + a, y0 + b, zf), (x0 + c, y0 + d, zf), (x0 + c, y0 + d, zf - 0.09), (x0 + a, y0 + b, zf - 0.09)], (m[0], m[1], 0), "bark" if q < 0.6 else "wood", "cloth")
    if back:
        quad(g, [(x1, y0, z), (x0, y0, z), (x0, y1, z), (x1, y1, z)], "bark", "cloth")
    if ends:
        for s, x in ((-1, x0), (1, x1)):
            quad(g, [(x, y0, z), (x, y0, z + deep - 0.02), (x, y1, z + deep - 0.02), (x, y1, z)] if s < 0 else [(x, y0, z + deep - 0.02), (x, y0, z), (x, y1, z), (x, y1, z + deep - 0.02)], "bark", "cloth")
    n = max(2, int(w / 0.8))
    top = [[(x0 + w * i / n, y1 + rng.uniform(-0.03, 0.03), z), (x0 + w * i / n, y1 + rng.uniform(-0.03, 0.03), z + deep - 0.01)] for i in range(n + 1)]
    for a, b in zip(top, top[1:]):
        oriented(g, [a[0], b[0], b[1], a[1]], UP, "bark", "cloth")
    if snow:
        snow_bar(g, (x0 + 0.05, y1 - 0.02, z + deep * 0.55), (x1 - 0.05, y1 - 0.02, z + deep * 0.55), deep * 0.95, snow, seed, 0.7)


# ---------------------------------------------------------------------------
# the village
# ---------------------------------------------------------------------------

def house(name, g, dark, *boxes, shade=None):
    """Saves a house with its two groups of dark windows, which the game lights."""
    save(name, [("mesh", g, (0, 0, 0), [])] + [(n, d, (0, 0, 0), []) for n, d in zip(("win_a", "win_b"), dark) if d.arrays()], *boxes,
         shade=dict(dict(voxel=0.13, reach=2.6, floor=0.4, strength=0.95, mottle=0.08), **(shade or {})))


@tessellation(0.13, 12)
def bld_chalet_a():
    """A mountain farmer's house with its gable to the street: a ground floor of rubble stone, dark logs above it, a balcony
    of fretwork across the front under the deep roof, painted shutters, firewood stacked along one side."""
    rng = random.Random(3101)
    g, dark = Geo(), (Geo(), Geo())
    hx, hz, Y1, YE = 5.5, 4.5, 2.85, 5.3
    R = Roof(hx, YE, math.tan(math.radians(25)), 1.15, -hz - 0.95, hz + 1.6)
    LOG, GR = (YE - Y1 - 0.2) / 8, "wood_green"
    up = lambda k: Y1 + 0.2 + k * LOG                                                          # the courses of logs: windows fill whole ones
    slopes = [(R.m, 1.0, R.top + hx * R.m), (-R.m, 1.0, R.top - hx * R.m)]                   # in the frame of a gable wall
    for fi, (o, r, n, w) in enumerate(P.faces(2 * hx, 2 * hz)):
        with frame([g, dark[0], dark[1]], o, r, n):
            low, high = [], []
            gab = fi < 2
            c = w / 2
            if fi == 0:
                low.append(heavy_door(g, rng, c - 1.3, 1.15, 2.1, 0.22, light="glow_window"))
                for x in (1.75, c + 1.35, c + 3.85):
                    low.append(small_window(g, dark, rng, x, 1.05, 0.8, 0.95, 0.35, 0.26, "masonry", "stone", sur="wood", out=0.05, leaves=GR))
                for x in (c - 3.75, c + 3.75):
                    high.append(small_window(g, dark, rng, x, up(3), 0.82, 4 * LOG, 0.3, leaves=GR, head="arch"))
                high.append(small_window(g, dark, rng, c + 1.2, up(3), 0.82, 4 * LOG, 0.3, leaves=GR, head="arch"))
                high.append(heavy_door(g, rng, c - 1.35, 0.85, 1.95, Y1 + 0.12, "wood", "wood", 0.1, 0.11, 0.1, False, "window"))
                for x in (c - 0.72, c + 0.72):
                    high.append(small_window(g, dark, rng, x, YE + 0.55, 0.62, 0.72, 0.2, leaves=None, bars=1))
            elif fi == 1:
                for x in (2.2, 5.5, 8.8):
                    low.append(small_window(g, dark, rng, x, 1.15, 0.7, 0.75, 0.2, 0.26, "masonry", "stone", sur="wood", out=0.05, bars=1, snow=False))
                for x in (2.4, 5.5, 8.6):
                    high.append(small_window(g, dark, rng, x, up(3), 0.8, 4 * LOG, 0.25, leaves=GR if x != 5.5 else None, snow=False))
                high.append(small_window(g, dark, rng, c, YE + 0.6, 0.62, 0.7, 0.2, bars=1, snow=False))
            else:
                for x in ((1.6, 4.4, 7.4) if fi == 2 else (7.6,)):
                    low.append(small_window(g, dark, rng, x, 1.05, 0.8, 0.95, 0.3, 0.26, "masonry", "stone", sur="wood", out=0.05, leaves=GR if fi == 2 else None))
                for x in (2.0, 5.0, 7.6):
                    high.append(small_window(g, dark, rng, x, up(3), 0.8, 4 * LOG, 0.3, leaves=GR))
            wall(g, 0, w, 0.0, Y1 + 0.02, "masonry", low, step=1.4)
            bbox(g, (w / 2, 0.16, 0.05), (w + 0.12, 0.32, 0.12), "granite", "stone", 0.04, "ZYxX") if fi else None
            log_wall(g, rng, -0.02, w + 0.02, Y1 + 0.2, YE, LOG, high)
            if gab:
                boarded(g, rng, 0.0, w, YE, R.top, "wood_dark", high, 0.3, 0.05, slopes, 0.03, 0.55, 0.9)
                for k in range(26 if not glb.FAR else 0):                                          # the boards' sawn ends over the logs
                    x = 0.2 + (w - 0.4) * k / 25
                    oriented(g, [(x - 0.19, YE + 0.12, 0.1), (x + 0.19, YE + 0.12, 0.1), (x + 0.19, YE - 0.02, 0.1), (x, YE - 0.16, 0.1), (x - 0.19, YE - 0.02, 0.1)], (0, 0, 1), "wood", "cloth")
                qbox(g, (c, YE + 0.14, 0.06), (w + 0.1, 0.07, 0.14), "wood_x", "cloth", "ZyY")
            qbox(g, (w / 2, Y1 + 0.1, 0.06), (w + 0.24, 0.24, 0.26), "wood_dark_x", "cloth", "ZyYxX")         # the sill beam
            # corner stones of the ground floor
            for k in range(6 if glb.FAR < far.FLAT else 0):
                for s, x in ((1, 0.0), (-1, w)):
                    ln = 0.62 if (k + fi // 2) % 2 else 0.36
                    qbox(g, (x + s * (ln / 2 - 0.05), 0.52 + k * 0.41, 0.0), (ln, 0.37, 0.1), "granite", "stone", "ZxXyY")
    log_corners(g, rng, hx, hz, Y1 + 0.2, YE, LOG)
    # the purlins on their brackets, posts and rails of the balcony
    for x in (0.0, -2.75, 2.75, -5.5, 5.5):
        y = R.under(x) - 0.02 if abs(x) < 5 else YE
        bracket(g, (x, y, hz), (0, 0, 1), 1.45, 0.2, 0.22, 3 if abs(x) != 2.75 else 1)
        bracket(g, (x, y, -hz), (0, 0, -1), 0.85, 0.2, 0.22, 2)
    zb, yb = hz + 1.12, Y1 + 0.06
    for k in range(11):                                                                          # joists, floor, handrail
        x = -5.3 + k * 1.06
        f = rng.uniform(0.7, 1.0)
        if glb.FAR < far.FLAT:
            with dyed(g, f):
                qbox(g, (x, yb - 0.16, hz + 0.56), (0.15, 0.2, 1.14), "wood_dark_x", "cloth", "xXyZ")
    qbox(g, (0, yb - 0.03, hz + 0.58), (11.1, 0.06, 1.2), "wood_dark_x", "cloth", "yYZxX")
    for x in (-5.45, -2.75, 2.75, 5.45):
        beam(g, (x, yb, zb), (x, (R.under(x) if abs(x) < 5 else YE) - 0.22, zb), 0.13, 0.13, "wood", "cloth", up=(0, 0, 1), bevel=0.012)
        for s in (-1, 1):
            if abs(x + s * 0.5) < 5.6 and glb.FAR < far.FLAT:
                top = (R.under(x) if abs(x) < 5 else YE) - 0.26
                beam(g, (x, top - 0.62, zb), (x + s * 0.5, top - 0.02 - (0.2 if s * x > 0 else 0.0), zb), 0.09, 0.09, "wood", "cloth", up=(0, 0, 1), bevel=0)
    for y, h in ((yb + 0.12, 0.09), (yb + 1.0, 0.08)):
        qbox(g, (0, y, zb), (11.0, h, 0.11), "wood_x", "cloth", "xXyYzZ")
        for s in (-1, 1):
            qbox(g, (s * 5.45, y, hz + 0.56), (0.11, h, 1.1), "wood", "cloth", "xXyY")
    fretwork(g, rng, (-5.38, zb), (5.38, zb), yb + 0.15, yb + 0.97, (0, 0, 1), "vase", 0.215, back=False)
    for s in (-1, 1):
        fretwork(g, rng, (s * 5.45, hz + 0.12), (s * 5.45, zb - 0.06), yb + 0.15, yb + 0.97, (s, 0, 0), "vase", 0.215)
        snow_bar(g, (s * 2.6, yb + 1.04, zb), (s * 0.05, yb + 1.04, zb), 0.14, 0.12, 2.0 + s, 0.8)
        snow_bar(g, (s * 5.3, yb + 1.04, zb), (s * 2.9, yb + 1.04, zb), 0.14, 0.12, 5.0 + s, 0.8)
    icicles(g, rng, (-5.4, yb - 0.06, hz + 1.17), (5.4, yb - 0.06, hz + 1.17), 0.06, 0.3, 2.6, 4.2, 0.024)
    R.build(g, rng, (-hz, hz), seed=1.7, melt=[(2.3, -1.4, 0.85)], teeth=14, du=1.55, dv=1.2)
    stone_chimney(g, 2.3, -1.4, 6.2, 8.6)
    # door steps, a bench, skis against the wall, firewood under the eaves, a ladder, drifts
    dx = -1.3
    for k in range(2):
        bbox(g, (dx, 0.055 + k * 0.11, hz + 0.44 - k * 0.17), (1.9 - k * 0.2, 0.11 + k * 0.0, 0.88 - k * 0.34), "granite", "stone", 0.02, "ZYxX")
    with frame(g, (2.7, 0, hz + 0.02), (1, 0, 0), (0, 0, 1)):
        bbox(g, (-0.0, 0.46, 0.3), (1.7, 0.07, 0.4), "wood_x", "cloth", 0.015)
        for s in (-1, 1):
            qbox(g, (s * 0.65, 0.22, 0.3), (0.09, 0.44, 0.34), "wood_dark", "cloth", "xXzZ")
        snow_bar(g, (-0.8, 0.495, 0.28), (0.2, 0.495, 0.28), 0.36, 0.13, 7.7, 0.5)
    for k, x in enumerate((-2.62, -2.5)):                                                          # skis and their sticks
        beam(g, (x, 0.05, hz + 0.42), (x + 0.1 - 0.1 * k, 2.05, hz + 0.1), 0.085, 0.022, "wood_ox", "cloth", up=(0, 0, 1), bevel=0)
        beam(g, (x + 0.1 - 0.1 * k, 2.05, hz + 0.1), (x + 0.1 - 0.1 * k, 2.26, hz + 0.16), 0.07, 0.02, "wood_ox", "cloth", up=(0, 0, 1), bevel=0)
        rod(g, (x - 0.3 + 0.5 * k, 0.04, hz + 0.3), (x - 0.24 + 0.44 * k, 1.35, hz + 0.09), 0.014, "wood", "cloth", sides=4)
    with frame(g, (-hx, 0, -hz), (0, 0, 1), (-1, 0, 0)):
        firewood(g, rng, 0.7, 5.9, 0.1, 1.95, 0.02, 0.5, 0.14)
        for x in (0.62, 3.3, 5.98):
            beam(g, (x, 0.0, 0.56), (x, 2.2, 0.56), 0.1, 0.1, "wood_dark", "cloth", up=(0, 0, 1), bevel=0)
    with frame(g, (hx, 0, hz), (0, 0, -1), (1, 0, 0)):
        for y in (2.32, 2.68):
            rod(g, (2.2, y, 0.2), (7.0, y, 0.2), 0.035, "wood", "cloth", sides=5)
        for k in range(12):
            rod(g, (2.5 + k * 0.38, 2.32, 0.2), (2.5 + k * 0.38, 2.68, 0.2), 0.02, "wood", "cloth", sides=4)
        for x in (3.0, 6.2):
            qbox(g, (x, 2.24, 0.12), (0.06, 0.06, 0.26), "iron", "metal", "xXyYZ")
        drift(g, (0.3, 0, 0), (8.9, 0, 0), (0, 0, 1), 0.55, 1.0, 3.3)
    drift(g, (5.4, 0, -hz), (-5.4, 0, -hz), (0, 0, -1), 0.6, 1.1, 8.1)
    drift(g, (3.8, 0, hz), (5.6, 0, hz), (0, 0, 1), 0.4, 0.8, 1.1, 0.6)
    drift(g, (-5.6, 0, hz), (-3.1, 0, hz), (0, 0, 1), 0.36, 0.7, 5.1, 0.6)
    house("bld_chalet_a", g, dark, ((0, 4.0, 0), (11.2, 8.0, 9.2)), ((-5.85, 1.0, -1.2), (0.7, 2.0, 5.4)))


def painted(g, x, yb, w, h, col="stucco_ochre", line="brick_dark", b=0.15, top=True, z=0.007):
    """A frame painted on the render round a window: a band with a dark line, a curved pediment, drops at its feet."""
    x0, x1, y0, y1 = x - w / 2, x + w / 2, yb - 0.1, yb + h
    for a, c, d, e in ((x0 - b, x0, y0 - b * 0.7, y1 + b), (x1, x1 + b, y0 - b * 0.7, y1 + b), (x0, x1, y1, y1 + b), (x0, x1, y0 - b * 0.7, y0)):
        quad(g, [(a, d, z), (c, d, z), (c, e, z), (a, e, z)], col, "stone")
    if glb.FAR >= far.FLAT:
        return
    if top:
        ww = w / 2 + b
        pts = [(-ww - 0.06, 0.0), (ww + 0.06, 0.0), (ww + 0.02, 0.07), (ww * 0.62, 0.12), (ww * 0.34, 0.27), (0.0, 0.33), (-ww * 0.34, 0.27), (-ww * 0.62, 0.12), (-ww - 0.02, 0.07)]
        for (a, c), (d, e) in zip(pts[1:], pts[2:]):
            oriented(g, [(x, y1 + b, z), (x + a, y1 + b + c, z), (x + d, y1 + b + e, z)], (0, 0, 1), col, "stone")
        oriented(g, [(x, y1 + b + 0.07, z + 0.003), (x + 0.07, y1 + b + 0.15, z + 0.003), (x, y1 + b + 0.24, z + 0.003), (x - 0.07, y1 + b + 0.15, z + 0.003)], (0, 0, 1), line, "stone")
    for s in (-1, 1):
        q = x + s * (w / 2 + b * 0.5)
        oriented(g, [(q - b / 2, y0 - b * 0.7, z), (q + b / 2, y0 - b * 0.7, z), (q, y0 - b * 0.7 - 0.2, z)], (0, 0, 1), col, "stone")
        qbox(g, (q + s * b * 0.36, (y0 + y1) / 2, z + 0.002), (0.022, y1 - y0 + b, 0.004), line, "stone", "Z")


def sundial(g, x, y, r=0.55):
    """A sundial painted on a wall: a half disc with its hour lines, the iron rod that throws the shadow."""
    pts = [(math.cos(a) * r, math.sin(a) * r) for a in np.linspace(math.pi * 1.0, 2 * math.pi, 9)]
    rim = [(a * 1.16, b * 1.16) for a, b in pts]
    for (a, b), (c, d), (e, f), (h, k) in zip(pts, pts[1:], rim, rim[1:]):
        oriented(g, [(x, y, 0.008), (x + a, y + b, 0.008), (x + c, y + d, 0.008)], (0, 0, 1), "paint_cream", "stone")
        oriented(g, [(x + a, y + b, 0.006), (x + c, y + d, 0.006), (x + h, y + k, 0.006), (x + e, y + f, 0.006)], (0, 0, 1), "stucco_ochre", "stone")
        if not glb.FAR:
            beam(g, (x + a * 0.35, y + b * 0.35, 0.011), (x + a * 0.96, y + b * 0.96, 0.011), 0.016, 0.004, "brick_dark", "stone", up=(0, 0, 1), bevel=0, faces="Z")
    quad(g, [(x - r * 1.16, y, 0.007), (x + r * 1.16, y, 0.007), (x + r * 1.16, y + 0.12, 0.007), (x - r * 1.16, y + 0.12, 0.007)], "stucco_ochre", "stone")
    rod(g, (x, y + 0.02, 0.0), (x, y - 0.2, 0.34), 0.012, "iron", "metal", sides=4)
    rod(g, (x, y - 0.4, 0.0), (x, y - 0.2, 0.34), 0.008, "iron", "metal", sides=4)


def hay(g, rng, c, rx, ry, rz, rows=7, teeth=32):
    """A heap of dry hay under a roof, seen from +z: wisps lying over each other like thatch; the lowest hang down."""
    c = v3(c)
    at = lambda a, e, k=1.0: c + v3(math.sin(a) * math.cos(e) * rx, math.sin(e) * ry, math.cos(a) * math.cos(e) * rz) * k
    out = lambda a, e: normalize(v3(math.sin(a) * math.cos(e) / rx, math.sin(e) / ry, math.cos(a) * math.cos(e) / rz))
    lumps = rng.uniform(0, 9)
    with dyed(g, 0.5, 0.44, 0.32):
        loft(g, [[at(a, e, 0.96 * (0.9 + 0.25 * lump(a * 2.4, e * 3.0, lumps))) for a in np.linspace(1.9, -1.9, 11)] for e in (-0.15, 0.3, 0.75, 1.15, 1.55)], BARE["hay"], "cloth", smooth=True, close=False,
             flip=True)
    for i in range(rows):
        n = max(6, int(teeth * math.cos(min(1.4 * i / rows, 1.4)) + 3))
        for k in range(n):
            a, e1 = -1.9 + 3.8 * (k + rng.uniform(0.0, 1.0)) / n, -0.05 + 1.5 * (i + rng.uniform(0.9, 1.7)) / rows
            w, f, j, d = 1.9 / n * rng.uniform(0.35, 1.0), rng.uniform(0.42, 1.0), rng.uniform(-0.3, 0.3), rng.uniform(0.25, 0.55)
            q = 0.9 + 0.25 * lump(a * 2.4, e1 * 3.0, lumps) + rng.uniform(0.0, 0.05)
            if glb.FAR >= 0.05 and (k % 2 or glb.FAR >= far.FLAT):
                continue
            e1 = min(e1, 1.5)
            nn = [out(a, e1)] * 2 + [out(a + j, e1 - d)]
            with dyed(g, f, f * 0.93, f * 0.76):
                oriented(g, [at(a - w, e1, q), at(a + w, e1, q), at(a + j, e1 - d, q + 0.05)], nn[0] + nn[2], BARE["hay"], "cloth", normals=nn)


def pulley(g, p, out, ln=1.1, drop=1.3, col="wood_dark_x"):
    """A hoist over a hay door: a beam out of the wall at p, a wheel, a rope with a hook."""
    p, out = v3(p), normalize(v3(out))
    beam(g, p - out * 0.1, p + out * ln, 0.15, 0.2, col, "cloth", up=UP, bevel=0)
    beam(g, p + v3(0, -0.75, 0), p + out * (ln * 0.7) + v3(0, -0.08, 0), 0.1, 0.1, col, "cloth", up=UP, bevel=0)
    q = p + out * (ln - 0.14) - v3(0, 0.24, 0)
    s = np.cross(UP, out)
    lathe(g, q, [(0.0, -0.04), (0.13, -0.04), (0.09, 0.0), (0.13, 0.04), (0.0, 0.04)], "iron", "metal", sides=9, axis=s)
    rod(g, q + out * 0.1, q + out * 0.1 - v3(0, drop, 0), 0.014, "rope", "cloth", sides=4)
    rod(g, q - out * 0.1, q - out * 0.1 - v3(0, drop * 0.8, 0), 0.014, "rope", "cloth", sides=4)
    e = q + out * 0.1 - v3(0, drop, 0)
    curve_tube(g, [e, e + v3(0, -0.1, 0) + out * 0.06, e + v3(0, -0.2, 0), e + v3(0, -0.13, 0) - out * 0.07], 0.018, "iron", "metal", sides=5)


def cart_wheel(g, c, axis, r=0.55, spokes=10, col="wood_dark"):
    """A wooden wheel with an iron tyre."""
    c, a = v3(c), normalize(v3(axis))
    lathe(g, c, [(r - 0.075, -0.035), (r - 0.012, -0.035), (r - 0.012, 0.035), (r - 0.075, 0.035), (r - 0.075, -0.035)], col, "cloth", sides=16, axis=a, crease=30)
    lathe(g, c, [(r - 0.012, -0.04), (r, -0.04), (r, 0.04), (r - 0.012, 0.04)], "iron", "metal", sides=16, axis=a, crease=30)
    lathe(g, c, [(0.0, -0.13), (0.06, -0.13), (0.09, -0.06), (0.09, 0.06), (0.06, 0.13), (0.0, 0.13)], col, "cloth", sides=8, axis=a, crease=40)
    u = normalize(np.cross(a, UP if abs(a[1]) < 0.9 else v3(1, 0, 0)))
    w = np.cross(a, u)
    for k in range(spokes):
        t = 2 * math.pi * k / spokes
        d = u * math.cos(t) + w * math.sin(t)
        beam(g, c + d * 0.07, c + d * (r - 0.06), 0.045, 0.05, col, "cloth", up=a, bevel=0, faces="xXzZ")


@tessellation(0.13, 12)
def bld_chalet_b():
    """A farmhouse with its eaves to the street: whitewashed below with painted frames round the windows and a sundial, brown
    boards above with a gallery; on the right the stable and over it the hay loft with its door open under a pulley, on the
    left a lean-to for wood and carts."""
    rng = random.Random(3102)
    g, dark = Geo(), (Geo(), Geo())
    X0, X1, hz, Y1, YE = -5.0, 7.2, 5.0, 3.0, 6.0
    xm, hw = (X0 + X1) / 2, (X1 - X0) / 2
    BR, SH, WH = "brown", "wood_ox", "stucco_cream"
    R = Roof(hz, YE, math.tan(math.radians(26)), 1.25, -hw - 0.9, hw + 0.95)
    sl = [(R.m, 1.0, R.top + hz * R.m), (-R.m, 1.0, R.top - hz * R.m)]
    for fi, (o, r, n, w) in enumerate(P.faces(2 * hw, 2 * hz)):
        with frame([g, dark[0], dark[1]], v3(o) + v3(xm, 0, 0), r, n):
            low, high = [], []

            def win(x, y=1.05, ww=0.86, hh=1.1, lit=0.35):
                low.append(small_window(g, dark, rng, x, y, ww, hh, lit, 0.2, WH, "stone", sur=None, out=0.03, bars=2))
                painted(g, x, y, ww, hh)
            top = R.top if fi > 1 else YE
            if fi == 0:
                for x in (1.15, 3.0, 6.95):
                    win(x)
                low.append(heavy_door(g, rng, 4.95, 1.2, 2.15, 0.22, light="glow_window"))
                painted(g, 4.95, 0.35, 1.62, 2.24, b=0.13)
                # the stable: a door in two halves, a barred hole for air
                low.append((8.55, 0.0, 10.35, 2.3))
                reveal(g, 9.45, 0.0, 1.8, 2.3, 0.2, WH)
                quad(g, [(8.55, 0, -0.19), (10.35, 0, -0.19), (10.35, 2.3, -0.19), (8.55, 2.3, -0.19)], "black", "cloth")
                D.boards(g, 9.45, 0.04, 1.74, 1.18, "wood", z=-0.12, brace=1)
                D.boards(g, 9.45, 1.27, 1.74, 0.98, "wood", z=-0.12, brace=1)
                bbox(g, (9.45, 2.42, 0.0), (2.3, 0.24, 0.2), "wood_dark_x", "cloth", 0.02, "ZxXyY")
                low.append((11.05, 1.5, 11.75, 1.95))
                quad(g, [(11.05, 1.5, -0.1), (11.75, 1.5, -0.1), (11.75, 1.95, -0.1), (11.05, 1.95, -0.1)], "black", "cloth")
                reveal(g, 11.4, 1.5, 0.7, 0.45, 0.1, WH)
                for k in range(4):
                    qbox(g, (11.12 + k * 0.187, 1.72, -0.04), (0.03, 0.45, 0.03), "iron", "metal", "ZxX")
                # above: the gallery's door and windows, the hay door
                for x in (1.2, 4.2, 5.95):
                    high.append(small_window(g, dark, rng, x, Y1 + 0.98, 0.82, 1.05, 0.3, leaves=SH, kind="chevron"))
                high.append(heavy_door(g, rng, 2.7, 0.85, 1.95, Y1 + 0.1, "wood", "wood", 0.1, 0.1, 0.05, False, "window"))
                a, b, c, d = 8.5, 10.6, Y1 + 0.35, Y1 + 2.35
                high.append((a, c, b, d))
                quad(g, [(a, c, -0.9), (b, c, -0.9), (b, d, -0.9), (a, d, -0.9)], "black", "cloth")
                reveal(g, (a + b) / 2, c, b - a, d - c, 0.9, "wood_tar")
                for s, x in ((-1, a), (1, b)):
                    qbox(g, (x + s * 0.08, (c + d) / 2, 0.06), (0.16, d - c + 0.3, 0.14), "wood_dark", "cloth", "ZxXyY")
                bbox(g, ((a + b) / 2, d + 0.1, 0.06), (b - a + 0.5, 0.2, 0.16), "wood_dark_x", "cloth", 0.02, "ZxXyY")
                qbox(g, ((a + b) / 2, c - 0.06, 0.16), (b - a + 0.4, 0.12, 0.42), "wood_dark_x", "cloth", "ZxXyY")
                for s, x, ang in ((-1, a, -1.75), (1, b, 1.95)):                                       # its leaves, thrown open
                    g.push(rot_y(ang), v3(x, 0, 0.1))
                    D.boards(g, -s * 0.52, c, 1.0, d - c, "wood", z=0.0, brace=s)
                    qbox(g, (-s * 0.52, (c + d) / 2, -0.02), (1.0, d - c, 0.022), "wood", "cloth", "z")
                    g.pop()
                hay(g, rng, (9.6, c + 0.02, -0.15), 0.9, 0.85, 0.5)
                pulley(g, (9.55, YE - 0.12, 0.0), (0, 0, 1), 1.0, 1.0)
            elif fi == 1:
                for x in (2.2, 4.4):
                    low.append(small_window(g, dark, rng, x, 1.5, 0.7, 0.5, 0.1, 0.2, WH, "stone", sur=None, out=0.03, bars=1))
                for x in (6.6, 8.7, 10.9):
                    win(x)
                for x in (6.0, 8.4, 10.8):
                    high.append(small_window(g, dark, rng, x, Y1 + 0.98, 0.8, 1.0, 0.3, leaves=SH if x != 8.4 else None, kind="chevron"))
                low.append(heavy_door(g, rng, 0.0 + 0.95, 0.95, 2.0, 0.1, light=None))
            else:
                s = 1 if fi == 2 else -1
                for x in (2.1, 5.0, 7.9) if fi == 2 else (8.6,):
                    if fi == 2:
                        low.append(small_window(g, dark, rng, x, 1.5, 0.75, 0.55, 0.1, 0.2, WH, "stone", sur=None, out=0.03, bars=1))
                    else:
                        win(x)
                for x in (2.4, 5.0, 7.6):
                    high.append(small_window(g, dark, rng, x, Y1 + 0.98, 0.8, 1.05, 0.3, leaves=SH, kind="chevron"))
                high.append(small_window(g, dark, rng, 5.0, YE + 0.42, 0.7, 0.85, 0.3, head="gable", bars=1))
                for a in (-1, 1):                                                                     # holes for the pigeons, sawn hearts
                    for b in range(3):
                        qbox(g, (5.0 + a * (1.25 + b * 0.24), YE + 0.75 - b * 0.05, 0.036), (0.1, 0.13, 0.004), "black", "cloth", "Z")
            wall(g, 0, w, 0.0, Y1 + 0.02, WH, low, step=1.3)
            qbox(g, (w / 2, 0.2, 0.03), (w + 0.06, 0.4, 0.06), "masonry", "stone", "ZxXY") if fi != 0 else None
            if fi == 0:
                for a, b in ((0, 4.18), (5.72, 8.5), (10.4, w)):
                    qbox(g, ((a + b) / 2, 0.2, 0.03), (b - a, 0.4, 0.06), "masonry", "stone", "ZxXY")
            boarded(g, rng, 0.0, w, Y1 + 0.2, top, BR, high, 0.37, 0.055, sl if fi > 1 else (), 0.0, 0.62, 1.0)
            qbox(g, (w / 2, Y1 + 0.1, 0.06), (w + 0.2, 0.24, 0.2), "wood_dark_x", "cloth", "ZyYxX")
            if fi > 1:                                                                                  # a sawn frieze at the foot of the gable
                n = 24 if not glb.FAR else 0
                for k in range(n):
                    x = 0.2 + (w - 0.4) * (k + 0.5) / n
                    b = (w - 0.4) / n / 2 - 0.008
                    oriented(g, [(x - b, YE + 0.14, 0.05), (x + b, YE + 0.14, 0.05), (x + b, YE - 0.02, 0.05), (x, YE - 0.16, 0.05), (x - b, YE - 0.02, 0.05)], (0, 0, 1), "wood", "cloth")
                qbox(g, (w / 2, YE + 0.16, 0.04), (w, 0.06, 0.09), "wood_x", "cloth", "ZyY")
            for k in range(7 if glb.FAR < far.FLAT else 0):                                                   # corner stones, painted
                for s_, x in ((1, 0.0), (-1, w)):
                    ln = 0.55 if (k + fi // 2) % 2 else 0.34
                    quad(g, [(x + min(0, s_ * ln), 0.42 + k * 0.37, 0.005), (x + max(0, s_ * ln), 0.42 + k * 0.37, 0.005), (x + max(0, s_ * ln), 0.76 + k * 0.37, 0.005), (x + min(0, s_ * ln), 0.76 + k * 0.37, 0.005)], "stucco_ochre", "stone")
    # purlins on brackets at both gables
    for s, x in ((-1, X0), (1, X1)):
        for z in (0.0, -2.5, 2.5, -hz, hz):
            bracket(g, (x, (R.under(z) if abs(z) < 4.9 else YE) - 0.02, z), (s, 0, 0), 0.85, 0.2, 0.22, 2 if z else 3)
    # the gallery in front of the rooms
    ga, gb, yg, zg = X0 + 0.05, X0 + 7.35, Y1 + 0.12, hz + 0.95
    for k in range(8 if glb.FAR < far.FLAT else 0):
        with dyed(g, rng.uniform(0.75, 1.0)):
            qbox(g, (ga + 0.1 + (gb - ga - 0.2) * k / 7, yg - 0.15, hz + 0.45), (0.14, 0.18, 0.96), "wood_dark_x", "cloth", "xXyZ")
    qbox(g, ((ga + gb) / 2, yg - 0.03, hz + 0.49), (gb - ga, 0.06, 1.0), "wood_dark_x", "cloth", "yYZxX")
    for x in (ga + 0.06, ga + 2.45, ga + 4.85, gb - 0.06):
        beam(g, (x, yg, zg), (x, R.under(zg) - 0.1, zg), 0.12, 0.12, "wood", "cloth", up=(0, 0, 1), bevel=0.01)
        for s in (-1, 1):
            if ga < x + s * 0.4 < gb and glb.FAR < far.FLAT:
                beam(g, (x, R.under(zg) - 0.72, zg), (x + s * 0.45, R.under(zg) - 0.16, zg), 0.08, 0.08, "wood", "cloth", up=(0, 0, 1), bevel=0)
    beam(g, (ga, R.under(zg) - 0.14, zg), (gb, R.under(zg) - 0.14, zg), 0.12, 0.14, "wood_x", "cloth", up=UP, bevel=0)
    for y, h in ((yg + 0.12, 0.08), (yg + 0.98, 0.08)):
        qbox(g, ((ga + gb) / 2, y, zg), (gb - ga, h, 0.1), "wood_x", "cloth", "xXyYzZ")
        for x in (ga + 0.05, gb - 0.05):
            qbox(g, (x, y, hz + 0.47), (0.1, h, 0.94), "wood", "cloth", "xXyY")
    fretwork(g, rng, (ga + 0.12, zg), (gb - 0.12, zg), yg + 0.15, yg + 0.95, (0, 0, 1), "wave", 0.2, back=False)
    fretwork(g, rng, (gb - 0.05, hz + 0.1), (gb - 0.05, zg - 0.05), yg + 0.15, yg + 0.95, (1, 0, 0), "wave", 0.2)
    fretwork(g, rng, (ga + 0.05, hz + 0.1), (ga + 0.05, zg - 0.05), yg + 0.15, yg + 0.95, (-1, 0, 0), "wave", 0.2)
    snow_bar(g, (ga + 0.1, yg + 1.02, zg), (ga + 2.3, yg + 1.02, zg), 0.13, 0.11, 3.0, 0.8)
    snow_bar(g, (ga + 2.6, yg + 1.02, zg), (gb - 0.1, yg + 1.02, zg), 0.13, 0.12, 9.0, 0.9)
    icicles(g, rng, (ga, yg - 0.06, zg + 0.04), (gb, yg - 0.06, zg + 0.04), 0.06, 0.28, 2.4, 1.2, 0.024)
    g.push(rot_y(math.pi / 2), v3(xm, 0, 0))
    R.build(g, rng, (-hw, hw), seed=4.1, melt=[(0.9, -2.2, 0.85)], teeth=14, snow=0.32, ice=0.6, du=1.6, dv=1.2)
    g.pop()
    stone_chimney(g, xm - 2.2, -0.9, 7.6, 9.75, 0.95, 0.7, WH)
    # the lean-to
    xa, y0, y1 = X0 - 2.25, 2.95, 2.1
    za, zb = -4.0, 3.2
    at, U, V = slope((X0, y0 + 0.1, za - 0.25), (X0, y0 + 0.1, zb + 0.3), (xa - 0.35 - X0, y1 - y0 - 0.12, 0))
    q = [at(0, 0), at(U, 0), at(U, V), at(0, V)]
    oriented(g, q, UP, "shingle", "stone")
    oriented(g, [p - v3(0, 0.12, 0) for p in q], (0, -1, 0), "wood_dark", "cloth")
    oriented(g, [q[2], q[3], q[3] - v3(0, 0.12, 0), q[2] - v3(0, 0.12, 0)], (-1, 0, 0), "wood_dark_x", "cloth")
    for a, b, s in ((q[1], q[2], 1), (q[0], q[3], -1)):
        barge(g, b + v3(0, 0.03, 0), a + v3(0, 0.03, 0), (0, 0, s), 0.2, 6, "wood", None)
    snow_sheet(g, at, U, V, 0.26, 0.12, "lrb", 6.6)
    icicles(g, rng, q[2] - v3(0, 0.1, 0.1), q[3] - v3(0, 0.1, -0.1), 0.08, 0.4, 3.5, 2.2)
    for z in (za + 0.08, (za + zb) / 2, zb - 0.08):
        beam(g, (xa, 0.0, z), (xa, y1 + 0.02, z), 0.15, 0.15, "wood_dark", "cloth", up=(0, 0, 1), bevel=0)
        beam(g, (xa, y1 - 0.02, z), (X0, y0 - 0.1, z), 0.12, 0.14, "wood_dark_x", "cloth", up=UP, bevel=0, faces="xXzZ")
    with frame(g, (xa, 0, za), (0, 0, 1), (-1, 0, 0)):
        boarded(g, rng, 0.0, 4.0, 0.0, y1, "wood_dark", (), 0.3, 0.04)
        beam(g, (4.0, 1.0, -0.05), (zb - za, 1.0, -0.05), 0.08, 0.14, "wood_dark_x", "cloth", up=UP, bevel=0)
        cart_wheel(g, (5.6, 0.56, 0.16), (0.0, 0.16, 1.0), 0.56)
    with frame(g, (X0, 0, za), (-1, 0, 0), (0, 0, -1)):
        boarded(g, rng, 0.0, 2.25, 0.0, y0, "wood_dark", (), 0.32, 0.04, [(0.4, 1.0, y0 + 0.02)])
    with frame(g, (xa, 0, zb - 1.0), (1, 0, 0), (0, 0, 1)):
        firewood(g, rng, 0.1, 2.2, 0.0, 1.55, 0.0, 0.5, 0.13, snow=0.0)
        quad(g, [(0.0, 1.5, -0.3), (2.25, 1.5, -0.3), (2.25, 2.9, -0.3), (0.0, 2.05, -0.3)], "soot", "cloth")
    # steps, bench, a rain butt, drifts
    for k in range(2):
        bbox(g, (X0 + 4.95, 0.055 + k * 0.11, hz + 0.44 - k * 0.17), (2.0 - k * 0.2, 0.11, 0.88 - k * 0.34), "granite", "stone", 0.02, "ZYxX")
    with frame(g, (X0 + 3.0, 0, hz + 0.02), (1, 0, 0), (0, 0, 1)):
        bbox(g, (0, 0.46, 0.3), (1.6, 0.07, 0.4), "wood_x", "cloth", 0.015)
        for s in (-1, 1):
            qbox(g, (s * 0.6, 0.22, 0.3), (0.09, 0.44, 0.34), "wood_dark", "cloth", "xXzZ")
        snow_bar(g, (-0.7, 0.495, 0.28), (0.7, 0.495, 0.28), 0.36, 0.14, 1.7, 0.5)
    lathe(g, (X0 + 7.75, 0.0, hz + 0.42), [(0.0, 0.0), (0.27, 0.0), (0.33, 0.42), (0.28, 0.86), (0.25, 0.86), (0.25, 0.8), (0.0, 0.8)], "wood_dark", "cloth", sides=12, crease=40, colors=["wood_dark"] * 5 + ["ice"])
    for y in (0.14, 0.42, 0.72):
        torus(g, (X0 + 7.75, y, hz + 0.42), UP, 0.29 + 0.04 * (1 - abs(y - 0.42) / 0.42), 0.014, "iron", seg=12, sides=3)
    drift(g, (X1, 0, 4.9), (X1, 0, -4.9), (1, 0, 0), 0.6, 1.1, 2.3)
    drift(g, (X1 - 1.7, 0, -hz), (X0 + 0.2, 0, -hz), (0, 0, -1), 0.6, 1.1, 5.1)
    drift(g, (xa, 0, za + 0.1), (xa, 0, za + 4.6), (-1, 0, 0), 0.5, 0.9, 7.1)
    house("bld_chalet_b", g, dark, ((xm, 4.3, 0), (2 * hw + 0.2, 8.6, 2 * hz + 0.2)), ((X0 - 1.15, 1.4, -0.4), (2.3, 2.8, 7.2)))


@tessellation(0.13, 12)
def bld_chalet_c():
    """A small log house on a stone cellar: steps up to a veranda under the deep gable, firewood under it, stones on the roof
    that hold the shingles down."""
    rng = random.Random(3103)
    g, dark = Geo(), (Geo(), Geo())
    hx, hz, Y0, YE, TE = 3.55, 3.3, 1.15, 3.9, "wood_teal"
    N = 10
    LOG = (YE - Y0) / N
    up = lambda k: Y0 + k * LOG
    zc = -0.35                                                                                    # the body stands a little back, for the veranda
    R = Roof(hx, YE, math.tan(math.radians(27)), 0.95, zc - hz - 0.75, zc + hz + 1.75)
    slopes = [(R.m, 1.0, R.top + hx * R.m), (-R.m, 1.0, R.top - hx * R.m)]
    for fi, (o, r, n, w) in enumerate(P.faces(2 * hx, 2 * hz)):
        with frame([g, dark[0], dark[1]], v3(o) + v3(0, 0, zc), r, n):
            high, low = [], []
            c = w / 2
            if fi == 0:
                high.append(heavy_door(g, rng, c - 0.95, 0.95, 1.98, Y0 + 0.04, "wood", "wood", 0.12, 0.13, 0.11, True, "glow_window"))
                high.append(small_window(g, dark, rng, c + 1.35, up(3), 0.95, 4 * LOG, 0.5, leaves=TE, kind="heart", head="arch"))
                high.append(small_window(g, dark, rng, c, YE + 0.42, 0.62, 0.75, 0.3, bars=1, leaves=TE, kind="heart"))
            elif fi == 1:
                for x in (1.7, 5.2):
                    high.append(small_window(g, dark, rng, x, up(3), 0.8, 4 * LOG, 0.3, leaves=TE, kind="heart"))
                low.append(heavy_door(g, rng, 3.5, 0.95, 0.98, 0.0, "wood_dark", "wood_dark", 0.1, 0.12, 0.17, False))
            else:
                for x in (1.75, 4.8):
                    high.append(small_window(g, dark, rng, x, up(3), 0.8, 4 * LOG, 0.3, leaves=TE, kind="heart"))
                low.append((w - 1.5, 0.45, w - 0.9, 0.8))
                with frame(g, (0, 0, 0.12), (1, 0, 0), (0, 0, 1)):
                    quad(g, [(w - 1.5, 0.45, -0.22), (w - 0.9, 0.45, -0.22), (w - 0.9, 0.8, -0.22), (w - 1.5, 0.8, -0.22)], "black", "cloth")
                    reveal(g, w - 1.2, 0.45, 0.6, 0.35, 0.22, "masonry")
                for k in range(3):
                    qbox(g, (w - 1.37 + k * 0.17, 0.62, -0.04), (0.03, 0.35, 0.03), "iron", "metal", "ZxX")
            wall(g, -0.12, w + 0.12, 0.0, Y0, "masonry", low, z=0.12, step=1.3)
            quad(g, [(-0.12, Y0, 0.12), (w + 0.12, Y0, 0.12), (w, Y0 + 0.05, 0.0), (0, Y0 + 0.05, 0.0)], "masonry", "stone")
            log_wall(g, rng, -0.02, w + 0.02, Y0 + 0.02, YE, LOG, high)
            if fi < 2:
                log_wall(g, rng, 0.0, w, YE, R.top, LOG * 1.02, high, cut=slopes)
    g.push(None, (0, 0, zc))
    log_corners(g, rng, hx, hz, Y0 + 0.02, YE, LOG, 0.26, sides=6)
    for x in (0.0, -hx, hx):
        y = R.under(x) - 0.02 if x == 0 else YE
        bracket(g, (x, y, hz), (0, 0, 1), 1.6, 0.2, 0.22, 3)
        bracket(g, (x, y, -hz), (0, 0, -1), 0.65, 0.2, 0.22, 2)
    g.pop()
    # the veranda on posts, its steps at the left, firewood under it
    zf, zv = zc + hz, zc + hz + 1.35
    yv = Y0 + 0.02
    for k in range(9):
        with dyed(g, rng.uniform(0.7, 1.0)):
            qbox(g, (0.0, yv - 0.03, zf + 0.2 + k * 0.148), (7.1, 0.055, 0.14), "wood_x", "cloth", "yYzZxX")
    for x in (-3.45, -1.15, 1.15, 3.45):
        beam(g, (x, 0.0, zv - 0.08), (x, yv - 0.06, zv - 0.08), 0.16, 0.16, "wood_dark", "cloth", up=(0, 0, 1), bevel=0)
        if x != -1.15:
            beam(g, (x, yv, zv - 0.06), (x, (YE if abs(x) > 3 else R.under(x)) - 0.22, zv - 0.06), 0.12, 0.12, "wood", "cloth", up=(0, 0, 1), bevel=0.01)
    qbox(g, (0, yv - 0.15, zv - 0.04), (7.1, 0.18, 0.12), "wood_dark_x", "cloth", "zZyxX")
    for a, b in ((-1.15, 3.45),):
        for y, h in ((yv + 0.12, 0.08), (yv + 0.93, 0.08)):
            qbox(g, ((a + b) / 2, y, zv - 0.06), (b - a, h, 0.1), "wood_x", "cloth", "xXyYzZ")
        fretwork(g, rng, (a + 0.08, zv - 0.06), (b - 0.08, zv - 0.06), yv + 0.15, yv + 0.9, (0, 0, 1), "vase", 0.2)
        snow_bar(g, (a, yv + 0.97, zv - 0.06), (b, yv + 0.97, zv - 0.06), 0.13, 0.12, 2.5, 0.9)
    beam(g, (-1.15, yv, zv - 0.06), (-1.15, yv + 1.05, zv - 0.06), 0.12, 0.12, "wood", "cloth", up=(0, 0, 1), bevel=0.01)
    for s in (-1, 1):
        for y, h in ((yv + 0.12, 0.08), (yv + 0.93, 0.08)):
            qbox(g, (s * 3.45, y, zf + 0.65), (0.1, h, 1.2), "wood", "cloth", "xXyY")
        fretwork(g, rng, (s * 3.45, zf + 0.12), (s * 3.45, zv - 0.12), yv + 0.15, yv + 0.9, (s, 0, 0), "vase", 0.2)
    ns = 6
    for k in range(ns):                                                                             # the steps, open between the strings
        y, z = yv - (k + 1) * yv / (ns + 0.3), zv + 0.06 + k * 0.27
        bbox(g, (-2.3, y, z + 0.1), (1.9, 0.06, 0.32), "wood_x", "cloth", 0.012)
        snow_bar(g, (-3.15, y + 0.03, z + 0.12), (-1.45, y + 0.03, z + 0.12), 0.24, 0.07, 1.3 * k, 0.6) if k % 2 == 0 else None
    for x in (-3.28, -1.32):
        beam(g, (x, yv - 0.02, zv), (x, 0.0, zv + 1.75), 0.07, 0.26, "wood_dark_x", "cloth", up=UP, bevel=0)
        beam(g, (x, yv + 0.95, zv - 0.06), (x, 0.95, zv + 1.66), 0.07, 0.07, "wood_x", "cloth", up=UP, bevel=0)
        beam(g, (x, 0.0, zv + 1.66), (x, 1.02, zv + 1.66), 0.1, 0.1, "wood", "cloth", up=(0, 0, 1), bevel=0)
        snow_cap(g, (x, 1.02, zv + 1.66), 0.1, 0.1, 0.09, x)
    with frame(g, (-1.0, 0, zv - 0.7), (1, 0, 0), (0, 0, 1)):
        firewood(g, rng, 0.05, 4.35, 0.0, 0.86, 0.0, 0.5, 0.105, snow=0.0)
    # antlers over the door, a lantern
    with frame(g, (-0.95, Y0 + 2.42, zf + 0.12), (1, 0, 0), (0, 0, 1)):
        bbox(g, (0, 0.0, 0.02), (0.2, 0.26, 0.05), "wood_dark", "cloth", 0.012)
        for s in (-1, 1):
            curve_tube(g, [(s * 0.03, 0.05, 0.05), (s * 0.16, 0.14, 0.14), (s * 0.27, 0.3, 0.12), (s * 0.24, 0.46, 0.08)], 0.017, "gore_bone", "cloth", sides=5, r_end=0.006)
            for a, b in (((0.12, 0.11, 0.12), (0.1, 0.25, 0.2)), ((0.25, 0.26, 0.12), (0.36, 0.36, 0.16))):
                rod(g, (s * a[0], a[1], a[2]), (s * b[0], b[1], b[2]), 0.012, "gore_bone", "cloth", sides=4, r1=0.004)
    R.build(g, rng, (zc - hz, zc + hz), seed=9.3, melt=[(-1.55, zc - 1.0, 0.75)], teeth=11, snow=0.32, ice=0.6)
    stone_chimney(g, -1.55, zc - 1.0, 4.9, 6.75, 0.75, 0.62)
    for s in (-1, 1):                                                                               # the stones on their pole near the eaves
        x = s * (R.X - 0.62)
        for k in range(4):
            z = zc - 2.9 + k * 1.95 + rng.uniform(-0.3, 0.3)
            c = v3(x, R.under(x) + R.lift + 0.2, z)
            P.stone(g, c, rng.uniform(0.24, 0.32), "rock", rng, flat=0.85, segs=7, rings=4)
    drift(g, (hx + 0.12, 0, zf), (hx + 0.12, 0, zc - hz), (1, 0, 0), 0.55, 1.0, 4.4)
    drift(g, (hx, 0, zc - hz - 0.12), (0.8, 0, zc - hz - 0.12), (0, 0, -1), 0.5, 1.0, 6.4)
    drift(g, (-1.3, 0, zc - hz - 0.12), (-hx, 0, zc - hz - 0.12), (0, 0, -1), 0.45, 0.9, 3.4)
    house("bld_chalet_c", g, dark, ((0, 3.0, zc), (2 * hx + 0.5, 6.0, 2 * hz + 0.5)), ((0, 1.1, zf + 0.75), (7.1, 2.2, 1.4)), ((-2.3, 0.45, zv + 0.8), (2.0, 0.9, 1.7)))


# ---------------------------------------------------------------------------
# chapel
# ---------------------------------------------------------------------------

def arched(g, dark, rng, x, yb, w, h, rise, deep=0.3, wall_col="stucco_cream", lit=0.2, sur="ashlar", sw=0.18, bar="wood_dark", nx=2, ny=4, sill=True, fill=None):
    """A tall window (or, with fill, a louvred or blind opening) under a round or pointed arch, set deep into a thick wall. Returns the
    hole it needs; the corners over the arch it closes itself."""
    out = P.opening(x, yb, w, h, rise, 6)
    tgt, col, mat = P.pane_target(g, dark, rng, lit)
    if fill:
        tgt, col, mat = g, fill, "cloth"
    seed = rng.uniform(0, 9)
    if glb.FAR >= far.FLAT:
        tgt.poly([v3(q[0], q[1], 0.05) for q in P.opening(x, yb, w, h, rise, 3)], col, 0, mat)
        return x, yb, x, yb
    tgt.poly([v3(q[0], q[1], -deep + 0.01) for q in out], col, 0, mat)
    arc = out[1:-1]
    for a, b in zip(arc, arc[1:]):
        c = v3(x + (w / 2 if (a[0] + b[0]) / 2 > x else -w / 2), yb + h, 0)
        oriented(g, [c, a, b], (0, 0, 1), wall_col, "stone")
    mid = arc[len(arc) // 2]
    oriented(g, [(x - w / 2, yb + h, 0), (x + w / 2, yb + h, 0), mid], (0, 0, 1), wall_col, "stone") if mid[1] < yb + h - 0.01 else None
    for a, b in zip(out, out[1:]):                                                          # the reveal
        m = (a + b) / 2
        oriented(g, [a, b, b - v3(0, 0, deep), a - v3(0, 0, deep)], v3(x, yb + h * 0.5, 0) - v3(m[0], m[1], 0), wall_col, "stone")
    if sur:
        sweep(g, out, [(sw, 0.0), (sw, 0.05), (0.0, 0.05), (0.0, 0.0)], sur, "stone", axis=(0, 0, 1), closed=False, caps=True, crease=30)
    if not fill:
        z = -deep + 0.03
        top = lambda xx: yb + h - rise + rise * math.sqrt(max(0.0, 1 - ((xx - x) / (w / 2)) ** 2))
        for k in range(1, nx):
            xx = x - w / 2 + w * k / nx
            qbox(g, (xx, (yb + top(xx)) / 2, z), (0.045, top(xx) - yb, 0.03), bar, "cloth", "ZxX")
        for k in range(1, ny):
            yy = yb + (h - rise * 0.3) * k / ny
            ww = w if yy < yb + h - rise else w * math.sqrt(max(0.0, 1 - ((yy - yb - h + rise) / rise) ** 2))
            qbox(g, (x, yy, z), (ww, 0.035, 0.03), bar, "cloth", "Z")
    if sill:
        oriented(g, [(x - w / 2 - 0.1, yb - 0.02, 0.14), (x + w / 2 + 0.1, yb - 0.02, 0.14), (x + w / 2 + 0.1, yb + 0.12, -deep), (x - w / 2 - 0.1, yb + 0.12, -deep)], (0, 1, 0.3), sur or wall_col, "stone")
        qbox(g, (x, yb - 0.08, 0.07), (w + 0.2, 0.13, 0.14), sur or wall_col, "stone", "ZxXy")
        snow_bar(g, (x - w / 2 + 0.03, yb + 0.03, -deep * 0.35), (x + w / 2 - 0.03, yb + 0.03, -deep * 0.35), deep + 0.2, 0.12, seed, 0.6)
    return x - w / 2, yb, x + w / 2, yb + h


def louvres(g, x, y0, y1, w, rise, z=-0.12, n=9, col="wood_dark"):
    """Sloping boards in an arched sound hole, w wide at the foot."""
    for k in range(n):
        y = y0 + (y1 - y0) * (k + 0.6) / n
        ys = y1 - rise
        ww = w / 2 if y < ys else w / 2 * math.sqrt(max(0.0, 1 - ((y - ys) / rise) ** 2))
        if ww < 0.08:
            continue
        oriented(g, [(x - ww, y + 0.07, z), (x + ww, y + 0.07, z), (x + ww, y - 0.07, z + 0.12), (x - ww, y - 0.07, z + 0.12)], (0, 0.5, 1), col, "cloth",
                 normals=[(0, 0.2, 1)] * 4)


def weathercock(g, c, h=1.1, yaw=0.5, col="gold"):
    """A cock of sheet metal over the points of the compass, h: how high the rod is."""
    c = v3(c)
    rod(g, c, c + v3(0, h, 0), 0.03, "iron", "metal", sides=6, r1=0.016)
    lathe(g, c + v3(0, h * 0.24, 0), [(0.0, -0.13)] + [(0.13 * math.sin(t), -0.13 * math.cos(t)) for t in (0.6, 1.1, 1.57, 2.04, 2.5)] + [(0.0, 0.13)], col, "metal", sides=10, crease=80)
    for a in (0, 1):
        d = v3(1, 0, 0) if a else v3(0, 0, 1)
        beam(g, c + v3(0, h * 0.52, 0) - d * 0.3, c + v3(0, h * 0.52, 0) + d * 0.3, 0.02, 0.02, "iron", "metal", up=UP, bevel=0)
    g.push(rot_y(yaw), c + v3(0, h, 0))
    cock = [[(-0.2, 0.14), (0.0, 0.02), (0.2, 0.08), (0.26, 0.26), (0.08, 0.3), (-0.14, 0.27)], [(0.08, 0.28), (0.24, 0.2), (0.3, 0.42), (0.24, 0.56), (0.16, 0.5)],
            [(0.28, 0.48), (0.4, 0.44), (0.29, 0.42)], [(0.17, 0.53), (0.27, 0.55), (0.24, 0.66), (0.16, 0.63)], [(0.27, 0.42), (0.32, 0.4), (0.29, 0.32)],
            [(-0.12, 0.27), (-0.2, 0.14), (-0.34, 0.3), (-0.34, 0.46)], [(-0.2, 0.14), (-0.46, 0.2), (-0.5, 0.4), (-0.34, 0.3)], [(-0.2, 0.14), (-0.5, 0.06), (-0.58, 0.22), (-0.46, 0.2)],
            [(-0.02, 0.03), (0.02, 0.03), (0.02, -0.1), (-0.02, -0.1)]]
    for s in (-1, 1):
        for q in cock:
            oriented(g, [(a * 0.95, b * 0.95, s * 0.012) for a, b in q], (0, 0, s), col, "metal")
    g.pop()


@tessellation(0.13, 14)
def chapel():
    """The village chapel: a whitewashed nave under a steep roof, a round apse behind it, in front a slender tower with a
    sundial, clock, bells behind louvres and a tall shingled spire with a weathercock."""
    rng = random.Random(3104)
    g, dark = Geo(), (Geo(), Geo())
    W, ST, hx, z0, z1, EV = "stucco_cream", "ashlar", 3.3, -4.3, 3.9, 4.3
    m = math.tan(math.radians(47))
    R = Roof(hx, EV, m, 0.45, z0 - 0.35, z1 + 0.4, 0.15)
    slopes = [(R.m, 1.0, R.top + hx * R.m), (-R.m, 1.0, R.top - hx * R.m)]
    for fi, (o, r, n, w) in enumerate(P.faces(2 * hx, z1 - z0)):
        with frame([g, dark[0], dark[1]], v3(o) + v3(0, 0, (z0 + z1) / 2), r, n):
            holes = []
            if fi > 1:
                for x in (1.55, 4.1, 6.65):
                    holes.append(arched(g, dark, rng, x, 1.5, 0.85, 2.25, 0.425, 0.32, W, 0.35))
                for x in (0.25, 2.82, 5.38, w - 0.25):                                      # buttresses with sloping caps
                    d = 0.55
                    bbox(g, (x, 1.35, d / 2), (0.5, 2.7, d), W, "stone", 0.03, "ZxX")
                    bbox(g, (x, 0.3, d / 2 + 0.05), (0.62, 0.6, d + 0.1), "granite", "stone", 0.03, "ZxXY")
                    oriented(g, [(x - 0.3, 2.68, d + 0.06), (x + 0.3, 2.68, d + 0.06), (x + 0.3, 3.35, 0.0), (x - 0.3, 3.35, 0.0)], (0, 1, 1), ST, "stone")
                    qbox(g, (x, 2.62, d / 2 + 0.03), (0.6, 0.13, d + 0.06), ST, "stone", "ZxX")
                    for s in (-1, 1):
                        oriented(g, [(x + s * 0.3, 2.68, 0.0), (x + s * 0.3, 2.68, d + 0.06), (x + s * 0.3, 3.35, 0.0)], (s, 0, 0), ST, "stone")
                    snow_cap(g, (x, 2.86, d * 0.62), 0.5, 0.42, 0.2, x + fi, 7, 0.02)
            wall(g, 0, w, 0.0, R.top if fi < 2 else EV, W, holes, step=1.3, cut=slopes if fi < 2 else ())
            bbox(g, (w / 2, 0.32, 0.05), (w + 0.1, 0.64, 0.12), "granite", "stone", 0.03, "ZYxX")
            if fi > 1:
                sweep(g, [v3(0, EV - 0.3, 0), v3(w, EV - 0.3, 0)], P.prof_cove(0.26, 0.3), ST, "stone", axis=(0, 1, 0))
            else:
                for s, x in ((1, 0.0), (-1, w)):
                    for k in range(8 if glb.FAR < far.FLAT else 0):
                        ln = 0.52 if k % 2 else 0.34
                        qbox(g, (x + s * ln / 2, 0.88 + k * 0.45, 0.012), (ln, 0.42, 0.03), ST, "stone", "ZxXyY")
    R.build(g, rng, (z0, z1), soffit="wood_dark", board="wood_dark", kind=None, rafters=1.0, snow=0.24, seed=5.0, ice=0.45, over=0.1, barge_w=0.22)
    # the apse: five sides of an octagon under a half cone
    ra, ha, zz = 2.55, 3.7, z0 + 0.1
    pts = [v3(math.cos(a) * ra, 0, zz - math.sin(a) * ra * 0.82) for a in np.linspace(0, math.pi, 6)]
    tip = v3(0, 6.35, z0 + 0.02)
    for k, (a, b) in enumerate(zip(pts, pts[1:])):
        mid = (a + b) / 2 - v3(0, 0, zz)
        n = normalize(v3(b[2] - a[2], 0, a[0] - b[0]))
        n = n if n @ mid > 0 else -n
        t = np.cross(UP, n)
        L = float(np.linalg.norm(b - a))
        o = a if (b - a) @ t > 0 else b
        with frame([g, dark[0], dark[1]], o, t, n):
            holes = [arched(g, dark, rng, L / 2, 1.6, 0.6, 1.5, 0.3, 0.28, W, 0.2, sw=0.14, ny=3)] if k in (1, 3) else []
            wall(g, 0, L, 0, ha, W, holes, step=1.4)
            qbox(g, (L / 2, 0.32, 0.04), (L + 0.06, 0.64, 0.08), "granite", "stone", "ZY")
        ea, eb = a + normalize(a - v3(0, 0, zz)) * 0.4 + v3(0, ha - 0.05, 0), b + normalize(b - v3(0, 0, zz)) * 0.4 + v3(0, ha - 0.05, 0)
        oriented(g, [ea, eb, tip], n + v3(0, 1, 0), "shingle", "stone")
        oriented(g, [ea, eb, b + v3(0, ha, 0), a + v3(0, ha, 0)], (0, -1, 0), "wood_dark", "cloth")
        oriented(g, [ea, eb, eb + v3(0, 0.1, 0), ea + v3(0, 0.1, 0)], n, "wood_dark_x", "cloth")
        at = lambda u, v, ea=ea, eb=eb: (ea + (eb - ea) * u) * (1 - v) + tip * v + v3(0, 0.08, 0)
        rows = [[at(u, v) + v3(0, h * (0.8 + 0.4 * lump(u * 3 + k, v * 4, 2.0)), 0) + n * (0.08 if v == 0 else 0) for u in (0.0, 0.33, 0.67, 1.0)] for v, h in ((0.0, 0.0), (0.03, 0.17), (0.12, 0.24), (0.45, 0.17), (0.8, 0.06))]
        loft(g, rows, "snow", "stone", smooth=True, close=False, crease=80, flip=not S._faces_up(rows))
        icicles(g, rng, ea, eb, 0.08, 0.35, 4.0, k * 1.7)
    # --- the tower
    T, zt, YT = 1.5, 4.6, 10.3
    tw = [((-T, 0, zt + T), (1, 0, 0), (0, 0, 1)), ((T, 0, zt - T), (-1, 0, 0), (0, 0, -1)), ((T, 0, zt + T), (0, 0, -1), (1, 0, 0)), ((-T, 0, zt - T), (0, 0, 1), (-1, 0, 0))]
    for fi, (o, r, n) in enumerate(tw):
        with frame([g, dark[0], dark[1]], o, r, n):
            holes = []
            yb = 0.0 if fi != 1 else 5.6
            if fi == 0:                                                                       # the portal
                holes.append(arched(g, dark, rng, T, 0.0, 1.5, 2.75, 0.75, 0.42, W, sur=ST, sw=0.24, sill=False, fill="black"))
                if glb.FAR >= far.FLAT:
                    g.poly([v3(q[0], q[1], 0.07) for q in P.opening(T, 0.3, 1.5, 2.45, 0.75, 3)], "wood", 0, "cloth")
                else:
                    for s in (-1, 1):
                        x = T + s * 0.375
                        D.boards(g, x, 0.36, 0.73, 1.64, "wood", z=-0.34, n=4)
                        for y in (0.62, 1.72):
                            qbox(g, (x + s * 0.06, y, -0.285), (0.58, 0.06, 0.016), "iron", "metal", "ZyYxX")
                        arc = [q for q in P.opening(T, 0.0, 1.5, 2.75, 0.75, 6)[1:-1] if s * (q[0] - T) > -1e-6]
                        g._oriented([v3(T, 2.0, -0.32)] + [v3(q[0], q[1], -0.32) for q in (arc if s > 0 else arc[::-1])], v3(0, 0, 1), "wood", 0, "cloth")
                    qbox(g, (T, 1.18, -0.29), (0.07, 1.64, 0.03), "wood_dark", "cloth", "ZxX")
                    qbox(g, (T, 2.02, -0.29), (1.5, 0.09, 0.05), "wood_dark_x", "cloth", "ZyY")
                    torus(g, (T + 0.13, 1.2, -0.27), (0, 0.3, 1), 0.05, 0.01, "iron", seg=8, sides=3)
                for k in range(3):
                    bbox(g, (T, 0.06 + k * 0.12, 0.62 - k * 0.27), (2.9 - k * 0.45, 0.12, 1.5 - k * 0.42), "granite", "stone", 0.02, "ZYxX")
                sundial(g, T, 5.42, 0.56)
                curve_tube(g, [(T, 3.28, 0.02), (T, 3.52, 0.22), (T, 3.42, 0.5)], 0.02, "iron", "metal", sides=5)
                with polygonal():
                    lathe(g, (T, 3.05, 0.5), [(0.0, 0.0), (0.07, 0.02), (0.11, 0.24)], "glow_yellow", "glow", sides=6)
                    lathe(g, (T, 3.29, 0.5), [(0.14, 0.0), (0.05, 0.1), (0.0, 0.13)], "iron", "metal", sides=6)
            elif fi > 1:
                holes.append(arched(g, dark, rng, T, 3.9 if fi == 3 else 5.2, 0.5, 1.1, 0.25, 0.3, W, 0.3, sw=0.12, ny=2))
            holes.append(arched(g, dark, rng, T, 8.0, 1.15, 1.75, 0.575, 0.22, W, sur=ST, sw=0.16, fill="soot"))
            if glb.FAR < far.FLAT:
                louvres(g, T, 8.1, 9.75, 1.15, 0.575)
            wall(g, 0, 2 * T, yb, YT, W, holes, step=1.6)
            for y in (4.35, 7.4) if fi != 1 else (7.4,):
                if y > 4.4 or fi < 1:
                    sweep(g, [v3(-0.05, y, 0), v3(2 * T + 0.05, y, 0)], P.prof_band(0.09, 0.18), ST, "stone", axis=(0, 1, 0))
            for s, x in ((1, 0.0), (-1, 2 * T)):
                for k in range(20 if glb.FAR < far.FLAT else 0):
                    ln = 0.46 if (k + fi // 2) % 2 else 0.3
                    y = 0.9 + k * 0.47
                    if y < yb or 7.3 < y < 7.7 or 4.2 < y < 4.65:
                        continue
                    qbox(g, (x + s * ln / 2, y, 0.012), (ln, 0.44, 0.03), ST, "stone", "ZxXyY")
            if fi != 1:
                P.tower_clock(g, (T, 6.72), 0.52) if fi == 0 else None
                bbox(g, (T, 0.36, 0.05), (2 * T + 0.1, 0.72, 0.12), "granite", "stone", 0.03, "ZYxX") if fi > 1 else None
            if fi == 0:
                for s in (-1, 1):
                    bbox(g, (T + s * 1.24, 0.36, 0.05), (0.62, 0.72, 0.12), "granite", "stone", 0.03, "ZYxX")
    ring = [v3(-T, YT, zt + T), v3(T, YT, zt + T), v3(T, YT, zt - T), v3(-T, YT, zt - T)]
    sweep(g, ring, P.prof_cornice(0.26, 0.32), ST, "stone", closed=True)
    # --- the spire: square at its foot, eight-sided further up
    def ring8(y, h, k):
        a = h * k
        p_ = [(-a, h), (a, h), (h, a), (h, -a), (a, -h), (-a, -h), (-h, -a), (-h, a)]
        return [v3(x, y, zt + z) for x, z in p_]
    levels = [(10.56, 1.86, 1.0), (10.9, 1.52, 0.9), (11.5, 1.2, 0.68), (12.4, 0.98, 0.45), (14.4, 0.66, 0.414), (16.4, 0.33, 0.414), (18.15, 0.05, 0.414)]
    rings = [ring8(*l) for l in levels]
    for i, (a, b) in enumerate(zip(rings, rings[1:])):                                         # courses of shingles, each a little darker or lighter
        n = max(1, int(round((levels[i + 1][0] - levels[i][0]) / 0.7))) if not glb.FAR else 1
        for j in range(n):
            lo = [p_ + (q_ - p_) * j / n for p_, q_ in zip(a, b)]
            hi = [p_ + (q_ - p_) * (j + 1) / n for p_, q_ in zip(a, b)]
            with dyed(g, rng.uniform(0.72, 1.0)):
                loft(g, [lo, hi], "shingle", "stone", smooth=False)
    oriented(g, rings[0], (0, -1, 0), "wood_dark", "cloth")
    for s in range(4):                                                                          # snow holds on the flat foot of the spire only
        a, b = rings[0][2 * s], rings[0][2 * s + 1]
        c, d = rings[1][2 * s], rings[1][2 * s + 1]
        n = normalize(((a + b) / 2 - v3(0, a[1], zt)) * v3(1, 0, 1))
        snow_bar(g, (a * 0.62 + c * 0.38) + (b - a) * 0.03, (b * 0.62 + d * 0.38) - (b - a) * 0.03, 0.42, 0.2, s * 2.3, 0.7)
        icicles(g, rng, a + v3(0, 0, 0) - n * 0.03, b - n * 0.03, 0.08, 0.4, 4.0, s * 1.1)
    for k, (s, y, h) in enumerate(((0, 13.1, 0.86), (2, 13.1, 0.86))):                            # two dormers for the wind
        z = zt + (h if s == 0 else -h)
        q = 1 if s == 0 else -1
        for x in (-1, 1):
            oriented(g, [(x * 0.2, y, z + q * 0.02), (x * 0.2, y + 0.42, z + q * 0.02), (x * 0.2, y + 0.42, z - q * 0.12)], (x, 0, 0), "wood_dark", "cloth")
            oriented(g, [(0, y + 0.72, z + q * 0.1), (x * 0.3, y + 0.36, z + q * 0.1), (x * 0.3, y + 0.36, z - q * 0.12), (0, y + 0.72, z - q * 0.18)], (x, 1, 0), "shingle", "stone")
        oriented(g, [(-0.2, y, z + q * 0.02), (0.2, y, z + q * 0.02), (0.2, y + 0.42, z + q * 0.02), (0, y + 0.64, z + q * 0.02), (-0.2, y + 0.42, z + q * 0.02)], (0, 0, q), "soot", "cloth")
    weathercock(g, (0, 18.05, zt), 0.72, 0.6)
    # paths, drifts
    drift(g, (hx, 0, z1), (hx, 0, z0), (1, 0, 0), 0.7, 1.4, 1.3)
    drift(g, (-hx, 0, z0), (-hx, 0, z1), (-1, 0, 0), 0.5, 1.1, 6.1)
    drift(g, (hx, 0, z1), (T + 0.1, 0, z1), (0, 0, 1), 0.6, 1.0, 4.0)
    drift(g, (-T - 0.1, 0, z1), (-hx, 0, z1), (0, 0, 1), 0.5, 0.9, 9.0)
    house("chapel", g, dark, ((0, 2.6, (z0 + z1) / 2), (2 * hx + 0.2, 5.2, z1 - z0)), ((0, 2.0, z0 - 1.0), (4.6, 4.0, 2.2)), ((0, 5.2, zt), (2 * T + 0.2, 10.4, 2 * T + 0.2)), shade=dict(voxel=0.14, reach=3.0))


# ---------------------------------------------------------------------------
# the railway station
# ---------------------------------------------------------------------------

def framing(g, rng, x0, x1, y0, y1, posts=(), rails=(), braces=(), holes=(), cut=(), infill="stucco_cream", col="wood_dark", w=0.2, z=0.0, step=1.5):
    """Timber framing in a wall frame: plastered panels, the beams a little proud of them. posts: where uprights stand, rails: heights
    of level beams, braces: [(xa, ya, xb, yb)]."""
    wall(g, x0, x1, y0, y1, infill, holes, step=step, cut=cut, z=z)
    top = lambda x: min([y1] + [(c - a * x) / b for a, b, c in cut if b > 0])
    f = z + 0.02
    t = 0.04
    if glb.FAR >= far.FLAT:
        for y in (y0 + w / 2,) + (() if cut else (y1 - w / 2,)):
            quad(g, [(x0, y - w / 2, f), (x1, y - w / 2, f), (x1, y + w / 2, f), (x0, y + w / 2, f)], col + "_x", "cloth")
        for x in posts:
            quad(g, [(x - w / 2, y0, f), (x + w / 2, y0, f), (x + w / 2, top(x), f), (x - w / 2, top(x), f)], col, "cloth")
        return
    for y in [y0 + w / 2] + list(rails) + [y1 - w / 2]:
        for a, b in spans(x0, x1, y - 0.02, y + 0.02, holes):
            for ca, cb, cc in cut:
                lim = (cc - cb * y) / ca
                a, b = (a, min(b, lim)) if ca > 0 else (max(a, lim), b)
            if b > a:
                with dyed(g, rng.uniform(0.72, 1.0)):
                    qbox(g, ((a + b) / 2, y, f), (b - a, w, t), col + "_x", "cloth", "ZyY")
    for x in posts:
        hy = [(h[1], h[0], h[3], h[2]) for h in holes]
        for a, b in spans(y0 + w, top(x) - 0.02, x - 0.02, x + 0.02, hy):
            with dyed(g, rng.uniform(0.72, 1.0)):
                qbox(g, (x, (a + b) / 2, f + 0.002), (w, b - a, t), col, "cloth", "ZxX")
    for a, b, c, d in braces:
        with dyed(g, rng.uniform(0.72, 1.0)):
            beam(g, (a, b, f - 0.004), (c, d, f - 0.004), w * 0.8, t, col, "cloth", up=(0, 0, 1), bevel=0, faces="xXZ")


def bench(g, x, z, L=1.8, face=1, back=True, col="wood", snow=0.0):
    """A slatted bench on iron feet; face: +1 looks along +z."""
    for k in range(3):
        qbox(g, (x, 0.45, z + face * (0.1 + 0.14 * k)), (L, 0.035, 0.11), col + "_x", "cloth", "xXyYzZ")
    if back:
        for k in range(2):
            qbox(g, (x, 0.64 + 0.17 * k, z - face * (0.02 + 0.03 * k)), (L, 0.12, 0.035), col + "_x", "cloth", "xXyYzZ")
    for s in (-1, 1):
        q = x + s * (L / 2 - 0.22)
        beam(g, (q, 0.0, z + face * 0.44), (q, 0.44, z + face * 0.4), 0.05, 0.05, "iron", "metal", up=(0, 0, 1), bevel=0)
        beam(g, (q, 0.0, z - face * 0.02), (q, 0.9 if back else 0.44, z - face * (0.08 if back else 0.0)), 0.05, 0.05, "iron", "metal", up=(0, 0, 1), bevel=0)
        qbox(g, (q, 0.42, z + face * 0.2), (0.05, 0.04, 0.46), "iron", "metal", "xXyY")


def churn(g, c, h=0.62, col="zinc", yaw=0.0):
    """A milk churn."""
    r = h * 0.27
    with polygonal():
        lathe(g, c, [(r, 0.0), (r, h * 0.62), (r * 0.62, h * 0.79), (r * 0.6, h * 0.89), (r * 0.74, h * 0.92), (r * 0.74, h * 0.98), (0.0, h * 1.03)], col, "metal", sides=9, crease=45)
        for s in (-1, 1):
            o = v3(math.cos(yaw) * s, 0, -math.sin(yaw) * s)
            q = v3(c) + o * r * 0.86 + v3(0, h * 0.68, 0)
            for a, b in ((q, q + o * 0.05 + v3(0, 0.05, 0)), (q + o * 0.05 + v3(0, 0.05, 0), q + v3(0, 0.11, 0) - o * 0.03)):
                g.tube(a, b, 0.011, 0.011, "steel_dark", 0, "metal", sides=3, caps=False)


def suitcase(g, c, s, yaw=0.0, col="leather", tilt=0.0):
    """A trunk or a suitcase with straps and a handle."""
    g.push(rot_y(yaw) @ rot_z(tilt), v3(c))
    bbox(g, (0, s[1] / 2, 0), s, col, "cloth", 0.02, "xXYzZ")
    for x in (-0.28, 0.28):
        qbox(g, (x * s[0], s[1] / 2, 0), (0.045, s[1] + 0.012, s[2] + 0.012), "brown_dark", "cloth", "YzZ")
    qbox(g, (0, s[1] + 0.035, 0), (0.14, 0.018, 0.024), "brown_dark", "cloth", "xXYzZ")
    g.pop()


def spoked(g, c, axis, r, w=0.05, spokes=5, col="iron"):
    """A small iron wheel."""
    c, a = v3(c), normalize(v3(axis))
    k = r * 0.17
    with polygonal():
        lathe(g, c, [(r - k, -w / 2), (r, -w / 2), (r, w / 2), (r - k, w / 2)], col, "metal", sides=12, axis=a, crease=30)
        lathe(g, c, [(0.0, -w * 0.8), (r * 0.2, -w * 0.8), (r * 0.2, w * 0.8), (0.0, w * 0.8)], col, "metal", sides=6, axis=a, crease=30)
    u = normalize(np.cross(a, UP if abs(a[1]) < 0.9 else v3(1, 0, 0)))
    v = np.cross(a, u)
    for i in range(spokes):
        t = 2 * math.pi * i / spokes
        beam(g, c, c + (u * math.cos(t) + v * math.sin(t)) * (r - k * 0.5), w * 0.5, w * 0.7, col, "metal", up=a, bevel=0, faces="xXzZ")


def hanging_clock(g, c, r=0.3):
    """A clock with a face on either side, hung from a beam: c its middle, the faces look along +x and -x."""
    c = v3(c)
    rod(g, c + v3(0, r, 0), c + v3(0, r + 0.32, 0), 0.02, "iron", "metal", sides=5)
    with polygonal():
        lathe(g, c, [(r - 0.04, -0.085), (r, -0.1), (r + 0.03, -0.08), (r + 0.03, 0.08), (r, 0.1), (r - 0.04, 0.085)], "enamel_dark", "metal", sides=16, axis=(1, 0, 0), crease=40)
    for s in (-1, 1):
        with frame(g, c + v3(s * 0.09, 0, 0), (0, 0, -s), (s, 0, 0)):
            with polygonal():
                lathe(g, (0, 0, -0.004), [(r - 0.035, 0.0), (0.0, 0.0)], "paint_cream", "cloth", sides=16, axis=(0, 0, 1))
            for k in range(12):
                a = k * math.pi / 6
                qbox(g, (math.sin(a) * (r - 0.075), math.cos(a) * (r - 0.075), 0.004), (0.022 if k % 3 else 0.034, 0.05, 0.002), "black", "cloth", "Z", rot=P.rot_y_z(a))
            for a, L, t in ((-0.85, r * 0.5, 0.034), (2.0, r * 0.76, 0.022)):
                qbox(g, (math.sin(a) * L / 2, math.cos(a) * L / 2, 0.007), (t, L, 0.002), "black", "cloth", "Z", rot=P.rot_y_z(a))


@tessellation(0.12, 14)
def mountain_station():
    """The station of the valley line: a house with its gable to the rails between two lower wings, stone below and timber framing
    above; along the whole front a canopy on carved posts with benches, luggage, a clock, and over it the name."""
    rng = random.Random(3105)
    g, dark = Geo(), (Geo(), Geo())
    hx, hz, YE, YB = 4.2, 3.5, 5.75, 1.05
    WX, wz, WE = 9.0, 3.0, 3.55
    R = Roof(hx, YE, 0.53, 0.62, -hz - 0.7, hz + 1.0, 0.16)
    slopes = [(R.m, 1.0, R.top + hx * R.m), (-R.m, 1.0, R.top - hx * R.m)]
    INF, TB, GR = "stucco_cream", "wood_dark", "wood_ox"

    def win(x, y, w, h, lit=0.4, leaves=None, **k):
        return small_window(g, dark, rng, x, y, w, h, lit, 0.14, INF, "stone", sur="wood_dark", sw=0.1, out=0.06, leaves=leaves, bars=k.pop("bars", 3), **k)

    def pdoor(x, w, h, glass=True, col="wood_ox", double=True):
        """Double door with panes, a light over it."""
        if glb.FAR >= far.FLAT:
            quad(g, [(x - w / 2, 0.05, 0.06), (x + w / 2, 0.05, 0.06), (x + w / 2, h, 0.06), (x - w / 2, h, 0.06)], col, "cloth")
            return x, 0, x, 0
        with frame(g, (0, 0.12, -0.16), (1, 0, 0), (0, 0, 1)):
            P.door(g, x, w, h - 0.62, col=col, sur=0.0, glass="window" if glass else None, double=double, transom_h=0.5)
        reveal(g, x, 0.0, w, h, 0.18, TB, "cloth")
        for s in (-1, 1):
            qbox(g, (x + s * (w / 2 + 0.08), h / 2, 0.03), (0.16, h, 0.07), TB, "cloth", "ZxX")
        qbox(g, (x, h + 0.09, 0.04), (w + 0.5, 0.18, 0.1), TB + "_x", "cloth", "ZxXyY")
        bbox(g, (x, 0.06, 0.02), (w + 0.1, 0.12, 0.5), "granite", "stone", 0.02, "ZYxX")
        return x - w / 2, 0.0, x + w / 2, h
    # --- the house in the middle
    for fi, (o, r, n, w) in enumerate(P.faces(2 * hx, 2 * hz)):
        with frame([g, dark[0], dark[1]], o, r, n):
            holes, c = [], w / 2
            if fi == 0:
                holes.append(pdoor(c, 1.7, 2.75))
                for x in (1.35, w - 1.35):
                    holes.append(win(x, 1.12, 1.0, 1.5, 0.6))
                for x in (c - 1.25, c + 1.25):
                    holes.append(win(x, 5.05, 0.9, 1.15, 0.4, GR, kind="chevron", mark="wood_white"))
            elif fi == 1:
                holes.append(pdoor(c, 1.25, 2.5, False, "wood_green"))
                for x in (1.4, w - 1.4):
                    holes.append(win(x, 1.15, 0.95, 1.4, 0.3))
                for x in (1.4, c, w - 1.4):
                    holes.append(win(x, 4.05, 0.9, 1.15, 0.3, GR, kind="chevron"))
                holes.append(win(c, 6.15, 0.8, 0.8, 0.2, bars=1))
            else:
                for x in (0.75, w - 0.75):
                    holes.append(win(x, 4.1, 0.7, 1.0, 0.3, bars=2))
            wall(g, -0.05, w + 0.05, 0.0, YB, "masonry", holes, step=1.4, z=0.05)
            qbox(g, (w / 2, YB + 0.03, 0.05), (w + 0.1, 0.1, 0.14), "granite", "stone", "ZYxXy") if fi == 1 else None
            top = R.top if fi < 2 else YE
            ps = [0.1, 0.72, 1.98, c - 0.98, c + 0.98, w - 1.98, w - 0.72, w - 0.1] if fi < 2 else [0.1, 1.25, c, w - 1.25, w - 0.1]
            br = [(2.05, 3.0, c - 1.05, 3.9), (w - 2.05, 3.0, c + 1.05, 3.9)] if fi == 0 else [(2.05, 1.2, c - 1.05, 2.7), (w - 2.05, 1.2, c + 1.05, 2.7)] if fi == 1 else [(1.35, 4.0, c - 0.1, 5.5), (w - 1.35, 4.0, c + 0.1, 5.5)]
            if fi < 2:                                                                       # crossed timbers in the gable
                br += [(0.9, YE + 0.15, 2.3, 6.65), (w - 0.9, YE + 0.15, w - 2.3, 6.65)]
            framing(g, rng, 0.0, w, YB, top, ps, [3.0, 3.85 if fi else 3.75, YE - 0.02] if fi < 2 else [3.0, 3.95, 5.25], br, holes, slopes if fi < 2 else (), INF, TB)
    for x in (0.0, -2.1, 2.1, -hx, hx):
        bracket(g, (x, (R.under(x) if abs(x) < 4 else YE) - 0.02, hz), (0, 0, 1), 0.92, 0.18, 0.2, 2)
        bracket(g, (x, (R.under(x) if abs(x) < 4 else YE) - 0.02, -hz), (0, 0, -1), 0.62, 0.18, 0.2, 2)
    R.build(g, rng, (-hz, hz), seed=2.9, melt=[(-1.9, -0.8, 0.8)], teeth=11, snow=0.3, ice=0.5, du=1.6, dv=1.1)
    stone_chimney(g, -1.9, -0.8, 6.6, 8.75, 0.8, 0.62, "brick_dark")
    with frame(g, (0, 0, hz), (1, 0, 0), (0, 0, 1)):
        P.tower_clock(g, (0.0, 7.05), 0.4)
        bbox(g, (0, 4.36, 0.12), (5.7, 0.9, 0.08), "enamel_dark", "cloth", 0.015, "ZxXyY")             # the name
        for y in (3.98, 4.74):
            qbox(g, (0, y, 0.163), (5.5, 0.03, 0.006), "paint_cream", "cloth", "Z")
        lettering(g, "KESSELBACH", 0.0, 4.36, 0.16, 5.2, 0.52, "paint_cream", "cloth", raised=0.03)
        for x in (-2.4, 2.4):
            qbox(g, (x, 4.36, 0.05), (0.12, 1.1, 0.08), TB, "cloth", "xXyY")
        snow_bar(g, (-2.8, 4.81, 0.12), (2.8, 4.81, 0.12), 0.13, 0.13, 3.3, 0.9)
    # --- the wings
    for s in (-1, 1):
        cx, hw = s * (hx + WX) / 2, (WX - hx) / 2
        Q = Roof(wz, WE, 0.45, 0.35, -hw, hw + 0.55, 0.14)
        sl = [(Q.m, 1.0, Q.top + wz * Q.m), (-Q.m, 1.0, Q.top - wz * Q.m)]
        for fi, (o, r, n, w) in enumerate(P.faces(2 * hw, 2 * wz)):
            if fi == (3 if s > 0 else 2):                                                   # stands against the house
                continue
            with frame([g, dark[0], dark[1]], v3(o) + v3(cx, 0, 0), r, n):
                holes, c = [], w / 2
                if s < 0:                                                                    # the waiting room
                    if fi == 0:
                        holes += [pdoor(3.55, 1.1, 2.6, double=False), win(1.0, 1.12, 0.95, 1.45, 0.7), win(2.3, 1.12, 0.95, 1.45, 0.7)]
                    elif fi == 1:
                        holes += [win(x, 1.15, 0.95, 1.4, 0.4) for x in (1.2, c, w - 1.2)]
                    else:
                        holes += [win(x, 1.15, 0.95, 1.4, 0.4) for x in (1.5, w - 1.5)]
                else:                                                                          # the goods shed
                    if fi != 1:
                        x = c if fi else 2.5
                        a, b, d = x - 1.15, x + 1.15, 2.75
                        holes.append((a, 0.0, b, d))
                        quad(g, [(a, 0, -0.1), (b, 0, -0.1), (b, d, -0.1), (a, d, -0.1)], "soot", "cloth")
                        D.sliding_doors(g, x, 0.05, 2.3, 2.6, "wood", 0.0)
                    else:
                        holes += [win(x, 1.7, 0.8, 0.8, 0.1, bars=1) for x in (1.3, w - 1.3)]
                wall(g, -0.05, w + 0.05, 0.0, YB, "masonry", holes, step=1.4, z=0.05)
                qbox(g, (w / 2, YB + 0.03, 0.05), (w + 0.1, 0.1, 0.14), "granite", "stone", "ZYxXy") if fi == 1 else None
                if s < 0:
                    ps = [0.1, 1.72, 2.92, w - 0.1] if fi == 0 else [0.1, c - 0.75, c + 0.75, w - 0.1] if fi == 1 else [0.1, 2.2, w - 2.2, w - 0.1]
                    framing(g, rng, 0, w, YB, Q.top if fi > 1 else WE, ps, [2.8] + ([WE - 0.05] if fi > 1 else []), [(2.3, 1.2, w / 2, 2.7), (w - 2.3, 1.2, w / 2, 2.7), (1.6, 3.6, w / 2 - 0.1, 4.5), (w - 1.6, 3.6, w / 2 + 0.1, 4.5)] if fi > 1 else [], holes,
                            sl if fi > 1 else (), INF, TB)
                else:
                    boarded(g, rng, 0.0, w, YB, Q.top if fi > 1 else WE, "brown", holes, 0.3, 0.05, sl if fi > 1 else ())
        g.push(rot_y(s * math.pi / 2), v3(cx, 0, 0))
        for x in (0.0, -wz, wz):
            bracket(g, (x, (Q.under(x) if not x else WE) - 0.02, hw), (0, 0, 1), 0.5, 0.16, 0.18, 1)
        Q.build(g, rng, (-hw, hw), seed=7.0 + s, teeth=9, snow=0.28, ice=0.35, barge_w=0.26, du=1.6, dv=1.2, verges=(1,))
        g.pop()
    stone_chimney(g, -7.2, -0.7, 4.2, 5.9, 0.62, 0.55, "brick_dark")
    # --- the canopy
    X, za, zb, ya, yb = 8.75, wz + 0.02, 6.1, 3.36, 2.98
    at, U, V = slope((-X, ya, za), (X, ya, za), (0, yb - ya, zb - za))
    q = [at(0, 0), at(U, 0), at(U, V), at(0, V)]
    oriented(g, q, UP, "shingle", "stone")
    n = 12 if not glb.FAR else 1
    for k in range(n):
        a, b = U * k / n, U * (k + 1) / n
        for v0, v1 in ((0.0, V / 2), (V / 2, V)) if not glb.FAR else ((0.0, V),):
            oriented(g, [at(a, v0) - v3(0, 0.07, 0), at(b, v0) - v3(0, 0.07, 0), at(b, v1) - v3(0, 0.07, 0), at(a, v1) - v3(0, 0.07, 0)], (0, -1, 0), "wood", "cloth")
    for k in range(16):                                                                        # rafters
        p_, q_ = at(U * (k + 0.5) / 16, 0.0), at(U * (k + 0.5) / 16, V - 0.03)
        if glb.FAR < far.FLAT:
            beam(g, p_ - v3(0, 0.13, 0), q_ - v3(0, 0.13, 0), 0.09, 0.13, "wood_dark", "cloth", up=UP, bevel=0, faces="xXz")
    xs = (-8.3, -5.1, -1.75, 1.75, 5.1, 8.3)
    zp, yp = zb - 0.42, yb - 0.2
    qbox(g, (0, yp - 0.03, zp), (2 * X - 0.1, 0.2, 0.16), "wood_dark_x", "cloth", "xXyzZ")
    for x in xs:
        bbox(g, (x, 0.16, zp), (0.32, 0.32, 0.32), "granite", "stone", 0.03, "xXYzZ")
        with polygonal():
            lathe(g, (x, 0.32, zp), [(0.115, 0.0), (0.115, 0.34), (0.08, 0.42), (0.08, 1.45), (0.12, 1.52), (0.085, 1.6), (0.1, yp - 0.45)], "wood_dark", "cloth", sides=8, crease=30)
        for sx in (-1, 1):
            if abs(x + sx * 0.7) < X and glb.FAR < far.FLAT:
                pts = [v3(x + sx * 0.05, yp - 0.85, zp), v3(x + sx * 0.32, yp - 0.6, zp), v3(x + sx * 0.72, yp - 0.12, zp)]
                for a, b in zip(pts, pts[1:]):
                    beam(g, a, b, 0.09, 0.1, "wood_dark", "cloth", up=(0, 0, 1), bevel=0, faces="xXzZ")
        if glb.FAR < far.FLAT:
            beam(g, (x, yp - 0.75, zp - 0.05), (x, yp + 0.05, zp - 0.8), 0.09, 0.09, "wood_dark", "cloth", up=(1, 0, 0), bevel=0, faces="xXzZ")
        beam(g, (x, yp + 0.02, zp), (x, ya - 0.2, za), 0.14, 0.16, "wood_dark_x", "cloth", up=UP, bevel=0, faces="xXz")
    m = 58 if not glb.FAR else 0                                                               # the sawn valance
    qbox(g, (0, yb - 0.05, zb + 0.015), (2 * X + 0.06, 0.16, 0.03), "wood_ox", "cloth", "ZzyxX")
    for k in range(m):
        x0, x1 = -X + 2 * X * k / m + 0.012, -X + 2 * X * (k + 1) / m - 0.012
        xm = (x0 + x1) / 2
        for s in (-1, 1):
            oriented(g, [(x0, yb - 0.12, zb + 0.015 + s * 0.012), (x1, yb - 0.12, zb + 0.015 + s * 0.012), (x1, yb - 0.25, zb + 0.015 + s * 0.012), (xm, yb - 0.36, zb + 0.015 + s * 0.012), (x0, yb - 0.25, zb + 0.015 + s * 0.012)], (0, 0, s), "wood_ox", "cloth")
    for s in (-1, 1):
        beam(g, at(U if s > 0 else 0, 0.0) + v3(s * 0.02, -0.07, 0), at(U if s > 0 else 0, V) + v3(s * 0.02, -0.07, 0), 0.04, 0.2, "wood_ox", "cloth", up=UP, bevel=0)
    snow_sheet(g, at, U, V, 0.3, 0.14, "lrb", 3.7, du=2.0, dv=1.0)
    icicles(g, rng, (-X, yb + 0.0, zb + 0.09), (X, yb + 0.0, zb + 0.09), 0.08, 0.42, 2.2, 8.8)
    # --- on the platform
    bench(g, -6.6, 3.32, 1.9)
    bench(g, -2.85, 3.78, 1.5)
    hanging_clock(g, (0.0, 2.42, 5.0), 0.3)
    for x in (-5.0, 3.4, 7.0):
        D.pendant(g, x, 3.0, 2.55, 4.6, x < 0)
    with frame(g, (0, 0, hz + 0.06), (1, 0, 0), (0, 0, 1)):                                     # timetables behind glass, a post box, the bell
        for x in (-1.55, 1.55):
            bbox(g, (x, 1.72, 0.03), (0.62, 0.86, 0.06), "wood_dark", "cloth", 0.012, "ZxXyY")
            qbox(g, (x, 1.72, 0.062), (0.5, 0.74, 0.004), "paint_cream", "cloth", "Z")
            for k in range(9):
                qbox(g, (x, 1.98 - k * 0.066, 0.066), (0.42, 0.012, 0.002), "charcoal" if k else "red_dark", "cloth", "Z")
            for k in (-1, 1):
                qbox(g, (x + k * 0.07, 1.7, 0.066), (0.008, 0.6, 0.002), "charcoal", "cloth", "Z")
    g.push(None, (5.55, 0, 4.0))                                                                 # the luggage cart
    for z in (-0.36, 0.36):
        qbox(g, (0, 0.5, z), (1.5, 0.07, 0.06), "wood_dark_x", "cloth")
    for k in range(6):
        qbox(g, (-0.65 + k * 0.26, 0.55, 0), (0.22, 0.03, 0.8), "wood", "cloth", "yYxXzZ")
    for x in (-0.42, 0.42):
        for z in (-0.44, 0.44):
            spoked(g, (x, 0.24, z), (0, 0, 1), 0.24)
        rod(g, (x, 0.24, -0.44), (x, 0.24, 0.44), 0.02, "iron", "metal", sides=5)
        qbox(g, (x, 0.38, 0), (0.08, 0.22, 0.6), "iron", "metal", "xXzZ")
    curve_tube(g, [(0.72, 0.52, 0.25), (1.05, 0.95, 0.25), (1.05, 0.95, -0.25), (0.72, 0.52, -0.25)], 0.018, "iron", "metal", sides=5, smooth=False)
    suitcase(g, (-0.32, 0.57, 0.02), (0.78, 0.42, 0.46), 0.08, "brown")
    suitcase(g, (-0.3, 0.99, 0.0), (0.58, 0.2, 0.38), -0.2, "leather")
    suitcase(g, (0.4, 0.57, -0.05), (0.5, 0.34, 0.2), 0.15, "khaki")
    churn(g, (0.42, 0.57, 0.24), 0.5)
    g.pop()
    for x, z in ((8.2, 3.45), (7.72, 3.4), (8.0, 3.85)):
        churn(g, (x, 0.0, z), 0.62, "zinc", x * 3)
    S.crate_box(g, (3.15, 0.0, 4.0), (0.8, 0.62, 0.6), "wood", 0.12, rng)
    drift(g, (WX - 0.2, 0, -wz), (hx, 0, -wz), (0, 0, -1), 0.6, 1.1, 3.0)
    drift(g, (-hx - 0.1, 0, -wz), (-WX + 0.2, 0, -wz), (0, 0, -1), 0.5, 1.0, 5.0)
    drift(g, (-WX, 0, -wz + 0.2), (-WX, 0, wz - 0.2), (-1, 0, 0), 0.55, 1.0, 7.0)
    house("mountain_station", g, dark, ((0, 2.9, 0), (2 * hx + 0.2, 5.8, 2 * hz + 0.2)), ((-6.6, 1.8, 0), (4.8, 3.6, 2 * wz + 0.2)), ((6.6, 1.8, 0), (4.8, 3.6, 2 * wz + 0.2)),
          ((5.6, 0.6, 4.0), (1.7, 1.2, 1.0)), ((-6.6, 0.45, 3.5), (1.9, 0.9, 0.6)), *[((x, 1.4, zp), (0.3, 2.8, 0.3)) for x in xs], shade=dict(voxel=0.14, reach=2.6))


# ---------------------------------------------------------------------------
# the cableway
# ---------------------------------------------------------------------------

def planks(g, rng, x0, x1, z0, z1, y, col=None, w=0.3, along="x", t=0.05, lo=0.6, hi=1.0, edge=True):
    """A plank floor under a roof: boards of all shades, running along x or z."""
    col = col or BARE["wood"]
    a, b = (z0, z1) if along == "x" else (x0, x1)
    n = max(1, int(round((b - a) / w)))
    for k in range(n):
        p, q = a + (b - a) * k / n + 0.006, a + (b - a) * (k + 1) / n - 0.006
        f = aged(rng, lo, hi, 0.4)
        if glb.FAR:
            continue
        with dyed(g, *f):
            c, s = (((x0 + x1) / 2, y - t / 2, (p + q) / 2), (x1 - x0, t, q - p)) if along == "x" else (((p + q) / 2, y - t / 2, (z0 + z1) / 2), (q - p, t, z1 - z0))
            qbox(g, c, s, col, "cloth", "Y")
    with dyed(g, 0.3):                                                                    # (what one sees through the joints)
        qbox(g, ((x0 + x1) / 2, y - t * 1.5, (z0 + z1) / 2), (x1 - x0, t, z1 - z0), col, "cloth", "Y")
    if glb.FAR:
        with dyed(g, (lo + hi) / 2):
            qbox(g, ((x0 + x1) / 2, y - t / 2, (z0 + z1) / 2), (x1 - x0, t, z1 - z0), col, "cloth", "Y")
    if edge:
        qbox(g, ((x0 + x1) / 2, y - t, (z0 + z1) / 2), (x1 - x0, t * 2, z1 - z0), "wood_dark_x", "cloth", "xXzZ")


def rope_wheel(g, c, R, axis=UP, w=0.24, spokes=8, col="steel_ship_lt"):
    """A big rope wheel: a grooved rim, spokes of angle iron, a bolted hub."""
    c, a = v3(c), normalize(v3(axis))
    lathe(g, c, [(R - 0.2, -w * 0.5), (R + 0.05, -w * 0.5), (R + 0.05, -w * 0.32), (R - 0.05, 0.0), (R + 0.05, w * 0.32), (R + 0.05, w * 0.5), (R - 0.2, w * 0.5), (R - 0.2, -w * 0.5)], col, "metal", sides=36, axis=a, crease=30,
          colors=[col, "yellow" if R > 1.5 else col, "steel", "steel", "yellow" if R > 1.5 else col, col, col])
    lathe(g, c, [(0.0, -w * 1.3), (R * 0.1, -w * 1.3), (R * 0.12, -w * 0.7), (R * 0.2, -w * 0.6), (R * 0.2, w * 0.6), (R * 0.12, w * 0.7), (R * 0.1, w * 1.3), (0.0, w * 1.3)], "steel_dark", "metal", sides=14, axis=a, crease=30)
    u = normalize(np.cross(a, UP if abs(a[1]) < 0.9 else v3(1, 0, 0)))
    v = np.cross(a, u)
    for k in range(spokes):
        t = 2 * math.pi * k / spokes
        d = u * math.cos(t) + v * math.sin(t)
        ibeam(g, c + d * R * 0.16, c + d * (R - 0.15), w * 0.72, 0.12, 0.022, 0.022, col, a, "metal")


def teeth(g, c, axis, r, n, size, col="iron"):
    """The teeth of a gear wheel, size: (along the axis, height, width)."""
    c, a = v3(c), normalize(v3(axis))
    u = normalize(np.cross(a, UP if abs(a[1]) < 0.9 else v3(1, 0, 0)))
    v = np.cross(a, u)
    for k in range(n if glb.FAR < 0.05 else 0):
        t = 2 * math.pi * k / n
        d = u * math.cos(t) + v * math.sin(t)
        qbox(g, c + d * (r + size[1] / 2), (size[2], size[1], size[0]), col, "metal", "xXYzZ", rot=np.column_stack([np.cross(d, a), d, a]))


def roller_battery(g, c, n=4, r=0.15, gap=0.36, along=(0, 0, 1), col="enamel_green", tilt=0.0, up=1):
    """Rollers in rocking beams under (up = 1) or over (up = -1) a rope that runs through c along `along`."""
    c, a = v3(c), normalize(v3(along))
    s = np.cross(UP, a)
    y = -up * (r + 0.035)
    for k in range(n):
        q = c + a * (k - (n - 1) / 2) * gap + v3(0, y, 0)
        with polygonal():
            lathe(g, q, [(0.0, -0.045), (r, -0.045), (r * 0.8, 0.0), (r, 0.045), (0.0, 0.045)], "steel_dark", "metal", sides=9, axis=s, crease=30, colors=["steel_dark", "steel", "steel", "steel_dark"])
    L = (n - 1) * gap / 2 + r * 0.7
    for q in (-1, 1):
        o = c + s * q * 0.085 + v3(0, y - up * 0.02, 0)
        pts = [o - a * L + v3(0, 0.05, 0), o + a * L + v3(0, 0.05, 0), o + a * L - v3(0, up * 0.05, 0), o + a * L * 0.25 - v3(0, up * 0.2, 0), o - a * L * 0.25 - v3(0, up * 0.2, 0), o - a * L - v3(0, up * 0.05, 0)]
        if up < 0:
            pts = [p_ - v3(0, 0.1, 0) if i < 2 else p_ for i, p_ in enumerate(pts)]
        for e in (1, -1):
            oriented(g, [p_ + s * e * 0.012 for p_ in pts], s * e, col, "cloth")
        for p_, q_ in zip(pts, pts[1:] + pts[:1]):
            m = (p_ + q_) / 2 - sum(pts) / 6
            oriented(g, [p_ - s * 0.012, p_ + s * 0.012, q_ + s * 0.012, q_ - s * 0.012], m, col, "cloth")
    return c + v3(0, y - up * 0.2, 0)


@tessellation(0.13, 18)
def cable_station():
    """The upper station of the cableway: a boarded hall on a concrete foot, its front (-z) open from the ground to the rope. Two
    platforms stand either side of the bay in which the cabins come in; behind it the return wheel on its shaft with gears,
    motor, brake and the driver's stand. A ramp leads up to the goods door at the back (+z)."""
    rng = random.Random(3106)
    g, dark = Geo(), (Geo(), Geo())
    X, Z, YB, YE, BX, TOPO = 7.0, 6.0, 2.0, 8.35, 3.5, 8.1
    C, BR, TB, IR = "concrete", "brown", "wood_dark", "enamel_green"
    R = Roof(X, YE, 0.345, 0.85, -Z - 1.0, Z + 0.7, 0.17)
    slopes = [(R.m, 1.0, R.top + X * R.m), (-R.m, 1.0, R.top - X * R.m)]
    for fi, (o, r, n, w) in enumerate(P.faces(2 * X, 2 * Z)):
        with frame([g, dark[0], dark[1]], o, r, n):
            holes, low, c = [], [], w / 2
            if fi == 1:                                                                         # the open front
                low = [(X - BX, 0.0, X + BX, YB + 0.1)]
                holes = [(X - BX, YB - 0.1, X + BX, TOPO)]
                for x in (1.7, w - 1.7):
                    holes.append(small_window(g, dark, rng, x, 4.4, 1.1, 1.5, 0.3, 0.12, TB, "cloth", sash="wood_dark", sur="wood_dark", sw=0.12, out=0.06, bars=3))
            elif fi == 0:
                holes.append((c - 1.05, YB - 0.1, c + 1.05, 4.6))
                D.boards(g, c - 0.5, YB + 0.02, 0.98, 2.5, "wood_green", z=-0.05, brace=1)
                D.boards(g, c + 0.5, YB + 0.02, 0.98, 2.5, "wood_green", z=-0.05, brace=-1)
                for s in (-1, 1):
                    qbox(g, (c + s * 1.14, YB + 1.3, 0.03), (0.2, 2.7, 0.16), TB, "cloth", "ZxX")
                bbox(g, (c, 4.7, 0.05), (2.9, 0.22, 0.2), TB + "_x", "cloth", 0.02, "ZxXyY")
                for x in (2.6, w - 2.6):
                    holes.append(small_window(g, dark, rng, x, 3.6, 1.2, 1.6, 0.4, 0.12, TB, "cloth", sash="wood_dark", sur="wood_dark", sw=0.12, out=0.06, bars=3))
                holes.append(small_window(g, dark, rng, c, 8.55, 1.0, 0.95, 0.2, 0.12, TB, "cloth", sash="wood_dark", sur="wood_dark", sw=0.12, out=0.06, bars=1))
            else:
                for x in (2.2, 6.0, 9.8):
                    holes.append(small_window(g, dark, rng, x, 4.3, 1.5, 1.7, 0.25, 0.12, TB, "cloth", sash="wood_dark", sur="wood_dark", sw=0.12, out=0.06, bars=3))
            wall(g, -0.12, w + 0.12, 0.0, YB, C, low, z=0.12, step=1.6)
            oriented(g, [(-0.12, YB, 0.12), (w + 0.12, YB, 0.12), (w, YB + 0.1, 0.0), (0, YB + 0.1, 0.0)], (0, 1, 0.5), C, "stone") if fi != 1 else None
            if fi == 1:
                for a, b in ((-0.12, X - BX), (X + BX, w + 0.12)):
                    oriented(g, [(a, YB, 0.12), (b, YB, 0.12), (b, YB + 0.1, 0.0), (a, YB + 0.1, 0.0)], (0, 1, 0.5), C, "stone")
            boarded(g, rng, 0.0, w, YB + 0.02, R.top if fi < 2 else YE, BR, holes, 0.47 if fi != 1 else 0.42, 0.06, slopes if fi < 2 else (), 0.0, 0.6, 1.0, 3.2)
            for x in ((0.12, w - 0.12) if fi < 2 else (0.12, 4.1, 7.9, w - 0.12)):                     # posts and ties that show outside
                qbox(g, (x, (YB + YE) / 2, 0.05), (0.24, YE - YB, 0.1), TB, "cloth", "ZxX")
            for y in (YB + 0.2, YE - 0.05) if fi != 1 else (YE + 0.02,):
                qbox(g, (c, y, 0.055), (w, 0.22, 0.1), TB + "_x", "cloth", "ZyY")
            if fi > 1:                                                                           # concrete buttresses
                for x in (0.4, 4.1, 7.9, w - 0.4):
                    oriented(g, [(x - 0.25, 0, 0.75), (x + 0.25, 0, 0.75), (x + 0.25, YB - 0.15, 0.13), (x - 0.25, YB - 0.15, 0.13)], (0, 0.4, 1), C, "stone")
                    for s in (-1, 1):
                        oriented(g, [(x + s * 0.25, 0, 0.1), (x + s * 0.25, 0, 0.75), (x + s * 0.25, YB - 0.15, 0.13)], (s, 0, 0), C, "stone")
    for x in (0.0, -3.5, 3.5, -X, X):
        for s in (-1, 1):
            bracket(g, (x, (R.under(x) if abs(x) < 6 else YE) - 0.02, s * Z), (0, 0, s), 0.95 if s < 0 else 0.65, 0.22, 0.24, 2)
    R.build(g, rng, (-Z, Z), seed=6.2, teeth=14, snow=0.34, ice=0.6, kind=None, barge_w=0.3, board="wood_dark", rafters=1.15, du=1.6, dv=1.3)
    # frame of the opening: posts, a riveted girder, braces
    for s in (-1, 1):
        bbox(g, (s * (BX + 0.02), TOPO / 2, -Z + 0.0), (0.34, TOPO, 0.42), "steel_ship", "cloth", 0.02, "xXzZ")
        rivets(g, [(s * (BX - 0.08) + q * 0.18, 0.5 + 0.55 * k, -Z - 0.21) for k in range(14) for q in (0, s)], (0, 0, -1), "steel_dark", 0.028, "cloth")
        beam(g, (s * (BX - 0.05), 6.9, -Z), (s * (BX - 1.2), TOPO + 0.02, -Z), 0.16, 0.2, "steel_ship", "cloth", up=(0, 0, 1), bevel=0)
        for k in range(7):                                                                         # warning stripes at the foot
            qbox(g, (s * (BX + 0.02), 0.15 + k * 0.28, -Z), (0.36, 0.28, 0.44), "yellow" if k % 2 else "black", "cloth", "xXz")
    ibeam(g, (-BX - 0.2, TOPO + 0.16, -Z), (BX + 0.2, TOPO + 0.16, -Z), 0.36, 0.34, 0.035, 0.03, "steel_ship", UP, "cloth")
    # --- inside: the walls seen from within, the bay and the platforms
    xi, zi, zm = X - 0.25, Z - 0.25, 1.5
    for s in (-1, 1):
        o, r = ((xi, 0, -zi), (0, 0, 1)) if s > 0 else ((-xi, 0, zi), (0, 0, -1))
        with frame(g, o, r, (-s, 0, 0)):
            hh = [(zi + z - 0.75, 4.3, zi + z + 0.75, 6.0) for z in (-3.8, 0.0, 3.8)]
            with dyed(g, 0.86):
                wall(g, 0, 2 * zi, YB, R.under(xi) + 0.05, "wood_deck", (), "cloth", step=2.0)
            for a, b, c_, d in hh:
                quad(g, [(a, b, 0.012), (c_, b, 0.012), (c_, d, 0.012), (a, d, 0.012)], "window", "metal")
                for q in (a, (a + c_) / 2, c_):
                    qbox(g, (q, (b + d) / 2, 0.03), (0.09, d - b + 0.1, 0.05), TB, "cloth", "ZxX")
                for q in (b, d):
                    qbox(g, ((a + c_) / 2, q, 0.03), (c_ - a, 0.09, 0.05), TB, "cloth", "ZyY")
            for x in (0.1, zi - 1.9, zi + 1.9, 2 * zi - 0.1):
                qbox(g, (x, (YB + YE) / 2, 0.08), (0.22, YE - YB, 0.16), TB, "cloth", "ZxX")
    with frame(g, (xi, 0, zi), (-1, 0, 0), (0, 0, -1)):
        with dyed(g, 0.86):
            wall(g, 0, 2 * xi, YB, R.top, "wood_deck", [(xi - 1.05, YB, xi + 1.05, 4.6)], "cloth", step=2.0, cut=[(R.m, 1.0, R.top + xi * R.m), (-R.m, 1.0, R.top - xi * R.m)])
        quad(g, [(xi - 1.05, YB, 0.02), (xi + 1.05, YB, 0.02), (xi + 1.05, 4.6, 0.02), (xi - 1.05, 4.6, 0.02)], "wood_green", "cloth")
    for s in (-1, 1):                                                                              # the front's inner side
        with frame(g, (s * (BX if s < 0 else xi), 0, -zi), (1, 0, 0), (0, 0, 1)):
            x0, x1 = (-(xi - BX), 0.0)
            with dyed(g, 0.86):
                wall(g, x0, x1, YB, R.under(BX) + 0.1, "wood_deck", (), "cloth", step=2.0, cut=[(-R.m, 1.0, R.top - BX * R.m)] if s < 0 else [(R.m, 1.0, R.top - xi * R.m)])
    for i in range(4):                                                                                  # the bay's floor
        for j in range(4):
            a, b, c_, d = -BX + 2 * BX * i / 4, -BX + 2 * BX * (i + 1) / 4, -Z + 1.6 + (zm + Z - 1.6) * j / 4, -Z + 1.6 + (zm + Z - 1.6) * (j + 1) / 4
            with dyed(g, 0.62 + 0.2 * lump(i * 1.7, j * 1.3, 2.0)):
                oriented(g, [(a, 0.03, c_), (b, 0.03, c_), (b, 0.03, d), (a, 0.03, d)], UP, BARE["stone"], "stone")
    drift(g, (-BX + 0.15, 0, -3.0), (BX - 0.15, 0, -3.0), (0, 0, -1), 0.14, 2.6, 1.9, 0.9, 0.3)              # what the wind has carried in
    with dyed(g, 0.86):
        for s in (-1, 1):
            with frame(g, (s * BX, 0, -Z if s > 0 else zm), (0, 0, 1) if s > 0 else (0, 0, -1), (-s, 0, 0)):
                wall(g, 0, Z + zm, 0.0, YB - 0.1, C, step=1.7)
        with frame(g, (BX, 0, zm), (-1, 0, 0), (0, 0, -1)):
            wall(g, 0, 2 * BX, 0.0, YB - 0.1, C, step=1.7)
    for s in (-1, 1):
        planks(g, rng, min(s * BX, s * xi), max(s * BX, s * xi), -zi, zm, YB, along="z")
        qbox(g, (s * BX, YB - 0.1, (zm - zi) / 2), (0.16, 0.24, zm + zi), "wood_tar_x", "cloth", "xXYz")               # fender along the edge
        for k in range(16 if glb.FAR < far.FLAT else 1):
            z0_, z1_ = -zi + (zm + zi) * k / 16, -zi + (zm + zi) * (k + 1) / 16
            quad(g, [(s * (BX + 0.1), YB + 0.012, z1_), (s * (BX + 0.34), YB + 0.012, z1_), (s * (BX + 0.34), YB + 0.012, z0_), (s * (BX + 0.1), YB + 0.012, z0_)] if s > 0 else
                 [(s * (BX + 0.34), YB + 0.012, z1_), (s * (BX + 0.1), YB + 0.012, z1_), (s * (BX + 0.1), YB + 0.012, z0_), (s * (BX + 0.34), YB + 0.012, z0_)], BARE["hay"] if k % 2 else BARE["dark"], "cloth")
    planks(g, rng, -xi, xi, zm, zi, YB, along="x")
    qbox(g, (0, YB - 0.1, zm), (2 * BX, 0.24, 0.16), "wood_tar_x", "cloth", "zY")
    ladder(g, -2.4, zm, 0.1, YB + 0.05, (0, 0, -1), 0.5, "steel_dark", standoff=0.1)
    # --- the wheel on its shaft, girders under it, the drive below
    wc = v3(0, 7.5, 1.75)
    RW = 2.0
    rope_wheel(g, wc, RW)
    rod(g, wc - v3(0, 4.0, 0), wc + v3(0, 0.75, 0), 0.11, "steel", "metal", sides=10, caps=True)
    for z in (wc[2] - 0.42, wc[2] + 0.42):
        ibeam(g, (-xi, 6.85, z), (xi, 6.85, z), 0.4, 0.2, 0.03, 0.025, IR, UP, "cloth")
        for s in (-1, 1):
            beam(g, (s * xi, 5.6, z), (s * (xi - 1.2), 6.66, z), 0.14, 0.14, IR, "cloth", up=(0, 0, 1), bevel=0)
    bbox(g, wc - v3(0, 0.5, 0), (0.6, 0.36, 1.1), IR, "cloth", 0.03)
    # crown wheel and pinion on a concrete block, motor, brake drum
    bbox(g, (0, YB + 0.2, 2.9), (2.6, 0.42, 3.4), BARE["stone"], "stone", 0.05, "xXYzZ")
    cy = 3.55
    for s in (-1, 1):
        beam(g, (s * 0.55, YB + 0.4, wc[2]), (s * 0.22, cy - 0.3, wc[2]), 0.3, 0.16, IR, "cloth", up=(0, 0, 1), bevel=0)
    bbox(g, (0, cy - 0.34, wc[2]), (0.7, 0.24, 0.5), IR, "cloth", 0.03)
    lathe(g, (0, cy, wc[2]), [(0.62, -0.06), (0.98, -0.06), (0.98, 0.03), (0.9, 0.1), (0.62, 0.04), (0.62, -0.06)], "iron", "metal", sides=30, crease=30)
    teeth(g, (0, cy + 0.03, wc[2]), UP, 0.86, 36, (0.1, 0.1, 0.07))
    for k in range(6):
        a = math.pi * k / 3
        beam(g, (0.1 * math.cos(a), cy, wc[2] + 0.1 * math.sin(a)), (0.7 * math.cos(a), cy, wc[2] + 0.7 * math.sin(a)), 0.1, 0.07, "iron", "metal", up=UP, bevel=0)
    py = cy + 0.3
    lathe(g, (0, py, wc[2] + 0.98), [(0.0, 0.0), (0.26, 0.0), (0.32, 0.24), (0.0, 0.24)], "steel_dark", "metal", sides=16, axis=(0, 0, 1), crease=30)
    teeth(g, (0, py, wc[2] + 1.1), (0, 0, 1), 0.28, 14, (0.2, 0.07, 0.07), "steel_dark")
    rod(g, (0, py, wc[2] + 1.2), (0, py, 4.55), 0.07, "steel", "metal", sides=8)
    for z in (3.15, 4.4):
        bbox(g, (0, (py + YB + 0.4) / 2, z), (0.34, py - YB - 0.4 + 0.2, 0.2), IR, "cloth", 0.03, "xXYzZ")
    lathe(g, (0, py, 3.62), [(0.1, 0.0), (0.44, 0.0), (0.44, 0.22), (0.38, 0.24), (0.38, 0.12), (0.1, 0.12)], "steel_red", "cloth", sides=20, axis=(0, 0, 1), crease=30)                      # brake drum with its band
    for s in (-1, 1):
        curve_tube(g, [(s * 0.14, YB + 0.42, 3.73), (s * 0.5, py - 0.3, 3.73), (s * 0.49, py + 0.15, 3.73), (s * 0.2, py + 0.44, 3.73)], 0.035, "iron", "metal", sides=5, smooth=False)
    lathe(g, (1.15, YB + 0.95, 3.0), [(0.0, 0.0), (0.4, 0.0), (0.46, 0.06), (0.46, 0.86), (0.4, 0.92), (0.16, 0.94), (0.16, 1.2), (0.0, 1.2)], "enamel_grey", "metal", sides=18, axis=(0, 0, 1), crease=35)   # the motor, belted to the shaft
    for k in range(10):
        a = 2 * math.pi * k / 10
        qbox(g, v3(1.15, YB + 0.95, 3.47) + v3(math.cos(a), math.sin(a), 0) * 0.47, (0.05, 0.05, 0.7), "enamel_grey", "metal", "xXyYzZ", rot=rot_z(a))
    qbox(g, (1.15, YB + 0.5, 3.45), (0.9, 0.14, 0.8), "enamel_dark", "metal", "xXYzZ")
    for r_, c_ in ((0.17, (1.15, YB + 0.95, 4.12)), (0.4, (0.0, py, 4.12))):
        lathe(g, c_, [(0.0, -0.09), (r_, -0.09), (r_ + 0.012, 0.0), (r_, 0.09), (0.0, 0.09)], "steel_dark", "metal", sides=16, axis=(0, 0, 1), crease=30)
    d = v3(0.0, py, 4.12) - v3(1.15, YB + 0.95, 4.12)
    e = normalize(np.cross(d, (0, 0, 1)))
    for s in (-1, 1):
        a, b = v3(1.15, YB + 0.95, 4.12) + e * s * 0.18, v3(0.0, py, 4.12) + e * s * 0.41
        beam(g, a, b, 0.14, 0.014, "leather", "cloth", up=e, bevel=0)
    # the driver's stand: levers, a dial, a hand wheel, a stool, a bell
    bbox(g, (-2.6, YB + 0.5, 2.3), (0.9, 1.0, 0.5), "enamel_dark", "cloth", 0.03, "xXYzZ")
    for k in range(4):
        x = -2.9 + k * 0.2
        rod(g, (x, YB + 1.0, 2.3), (x, YB + 1.45, 2.3 - 0.1 * (k % 2) + 0.05), 0.014, "steel", "metal", sides=4)
        lathe(g, (x, YB + 1.45, 2.35 - 0.1 * (k % 2)), [(0.0, -0.02), (0.03, 0.02), (0.0, 0.07)], "red" if k == 0 else "black", "cloth", sides=6)
    lathe(g, (-2.35, YB + 1.55, 2.32), [(0.0, -0.05), (0.2, -0.05), (0.22, 0.0), (0.2, 0.05), (0.18, 0.05), (0.0, 0.045)], "gold_dark", "metal", sides=14, axis=(0, 0, -1), colors=["gold_dark"] * 4 + ["paint_cream"])
    rod(g, (-2.35, YB + 1.0, 2.32), (-2.35, YB + 1.4, 2.32), 0.03, "steel_dark", "metal", sides=6)
    P.handwheel(g, (-1.75, YB + 1.05, 2.55), (0, 1, 0), 0.28, "red_dark", 4)
    rod(g, (-1.75, YB, 2.55), (-1.75, YB + 1.05, 2.55), 0.035, "steel_dark", "metal", sides=6)
    # ropes, the batteries over which they leave (hung from the roof on the inner side: the hangers pass outside), trusses, lamps
    zq = -4.6
    for s in (-1, 1):
        rod(g, (s * RW, 7.5, wc[2]), (s * RW, 7.5, -Z), 0.032, "steel_dark", "metal", sides=6)
        q = roller_battery(g, (s * RW, 7.5 - 0.03, zq), 4, 0.15, 0.36, (0, 0, 1), IR)
        ibeam(g, (0.0, q[1] - 0.06, zq), (s * (RW + 0.06), q[1] - 0.06, zq), 0.2, 0.16, 0.022, 0.018, IR, UP, "cloth")
        beam(g, (s * 0.85, q[1], zq), (s * 0.85, YE + 0.1, zq), 0.14, 0.14, IR, "cloth", up=(0, 0, 1), bevel=0, faces="xXzZ")
        beam(g, (s * 0.85, YE - 0.1, zq), (s * 1.72, q[1] + 0.02, zq), 0.09, 0.09, IR, "cloth", up=(0, 0, 1), bevel=0, faces="xXzZ")
    curve_tube(g, [wc + v3(math.cos(a) * (RW - 0.02), 0, math.sin(a) * (RW - 0.02)) for a in np.linspace(0, math.pi, 17)], 0.032, "steel_dark", "metal", sides=6, caps=False, smooth=False)
    for z in (-4.6, -0.8, 4.2):
        beam(g, (-xi, YE - 0.02, z), (xi, YE - 0.02, z), 0.2, 0.26, "wood_dark_x", "cloth", up=UP, bevel=0, faces="xXzZ")
        beam(g, (0, YE, z), (0, R.top - 0.05, z), 0.2, 0.2, "wood_dark", "cloth", up=(0, 0, 1), bevel=0, faces="xXzZ")
        for s in (-1, 1):
            beam(g, (0, YE + 0.2, z), (s * 3.4, R.under(3.4) - 0.1, z), 0.16, 0.16, "wood_dark_x", "cloth", up=(0, 0, 1), bevel=0, faces="xXzZ")
            beam(g, (s * xi, YE + 0.02, z), (0, R.top - 0.12, z), 0.16, 0.2, "wood_dark_x", "cloth", up=(0, 0, 1), bevel=0, faces="xXzZ")
    for x, z in ((-5.0, -2.2), (5.0, -2.2), (-4.0, 3.2), (3.2, 4.6)):
        D.pendant(g, x, YE - 0.1, 5.6, z, True)
    # goods on the platforms
    for x, y, z, q, col, yaw in ((5.6, YB, -4.6, (1.1, 0.85, 0.8), "wood", 0.05), (5.7, YB + 0.85, -4.6, (0.8, 0.6, 0.6), "wood_dark", -0.15), (5.8, YB, -3.4, (0.9, 0.7, 0.9), "wood_deck", 0.1), (-5.8, YB, 0.4, (1.0, 0.8, 0.9), "wood", -0.08), (4.9, YB, 4.9, (1.0, 0.9, 0.9), "wood_dark", 0.1)):
        S.crate_box(g, (x, y, z), q, col, yaw, rng)
    for k, (x, z) in enumerate(((-6.0, -3.6), (-5.4, -3.8), (-5.75, -3.1))):
        g.rbox((x, YB + 0.2, z), (0.62, 0.36, 0.42), "canvas_jute_dark", 0, "cloth", bevel=0.13, rot=rot_y(0.5 * k))
    for x, z in ((-6.1, -1.7), (-5.6, -1.3)):
        churn(g, (x, YB, z), 0.62)
    for s in (-1, 1):                                                                                # rails where nobody boards
        S.rails(g, [(s * (BX + 0.15), YB, zm - 0.1), (s * (BX + 0.15), YB, -0.9)], 1.0, 1.2, "yellow", 1, 0.026)
    S.rails(g, [(-BX, YB, zm + 0.1), (-1.5, YB, zm + 0.1)], 1.0, 1.0, "yellow", 1, 0.026)
    S.rails(g, [(1.5, YB, zm + 0.1), (BX, YB, zm + 0.1)], 1.0, 1.0, "yellow", 1, 0.026)
    # --- the ramp at the back, the landing before the goods door, steps on the other side
    za, zb, xr, xl0, xl1 = Z + 0.12, Z + 2.0, -6.7, -1.3, 2.0
    for a, b, ya, yb_ in ((xr, xl0, 0.0, YB), (xl0, xl1, YB, YB)):
        oriented(g, [(a, ya, za), (b, yb_, za), (b, yb_, zb), (a, ya, zb)], UP, C, "stone")
        m = 4
        for k in range(m):
            p_, q_ = a + (b - a) * k / m, a + (b - a) * (k + 1) / m
            yp_, yq_ = ya + (yb_ - ya) * k / m, ya + (yb_ - ya) * (k + 1) / m
            oriented(g, [(p_, 0, zb), (q_, 0, zb), (q_, yq_, zb), (p_, yp_, zb)], (0, 0, 1), C, "stone")
    ns = 8
    for k in range(ns):
        sbox(g, (xl1 + 0.15 + 0.3 * k, (YB - YB / ns * (k + 1)) / 2 + 0.0, (za + zb) / 2), (0.3, max(YB - YB / ns * (k + 1), 0.02), zb - za), C, "stone", "XYZ")
    for k in range(9):                                                                                # battens so that nobody slips
        t = (k + 0.5) / 9
        qbox(g, (xr + (xl0 - xr) * t, YB * t + 0.03, (za + zb) / 2), (0.08, 0.05, zb - za - 0.3), "wood_dark", "cloth", "xXYZ")
    pts = [(xr + 0.2, 0.05, zb - 0.1), (xl0, YB, zb - 0.1), (xl1, YB, zb - 0.1), (xl1 + 0.3 * ns, 0.0, zb - 0.1)]
    for a, b in zip(pts, pts[1:]):
        a, b = v3(a), v3(b)
        n = max(2, int(round(np.linalg.norm(b - a) / 1.7)))
        for k in range(n + (1 if b[0] > 3 else 0)):
            q = a + (b - a) * k / n
            beam(g, q, q + v3(0, 1.0, 0), 0.1, 0.1, "wood", "cloth", up=(0, 0, 1), bevel=0, faces="xXzZY")
        for h in (0.98, 0.52):
            beam(g, a + v3(0, h, 0), b + v3(0, h, 0), 0.06, 0.1, "wood_x", "cloth", up=UP, bevel=0)
    snow_bar(g, v3(pts[1]) + v3(0.1, 1.03, 0), v3(pts[2]) + v3(-0.1, 1.03, 0), 0.12, 0.1, 4.0, 0.8)
    with frame(g, (0, 0, Z + 0.02), (1, 0, 0), (0, 0, 1)):
        P.wall_lamp(g, 1.75, 4.6, 0.6)
    pulley(g, (-0.05, 6.9, Z), (0, 0, 1), 1.35, 1.7)
    S.crate_box(g, (-0.75, YB, Z + 1.45), (0.9, 0.7, 0.7), "wood", 0.12, rng)
    S.crate_box(g, (-0.7, YB + 0.7, Z + 1.45), (0.6, 0.45, 0.5), "wood_dark", -0.2, rng)
    churn(g, (1.55, YB, Z + 1.55), 0.62)
    # current for the motor: insulators at the corner
    for k in range(3):
        q = v3(-X - 0.1, 7.6 - 0.34 * k, 4.6)
        qbox(g, q + v3(-0.12, 0, 0), (0.3, 0.05, 0.06), "iron", "metal")
        lathe(g, q + v3(-0.26, 0.02, 0), [(0.02, 0.0), (0.05, 0.04), (0.075, 0.08), (0.05, 0.1), (0.07, 0.14), (0.045, 0.2), (0.0, 0.21)], "insulator_white", "cloth", sides=8, crease=50)
    drift(g, (X + 0.12, 0, 5.8), (X + 0.12, 0, -5.8), (1, 0, 0), 0.7, 1.5, 3.1)
    drift(g, (-X - 0.12, 0, -5.8), (-X - 0.12, 0, 5.8), (-1, 0, 0), 0.6, 1.4, 8.1)
    drift(g, (4.6, 0, Z + 0.12), (6.9, 0, Z + 0.12), (0, 0, 1), 0.5, 1.0, 2.1)
    save("cable_station", [("mesh", g, (0, 0, 0), [])] + [(n, d, (0, 0, 0), []) for n, d in zip(("win_a", "win_b"), dark) if d.arrays()] +
         [("rope_in", None, (-2.0, 7.5, -6.0), []), ("rope_out", None, (2.0, 7.5, -6.0), [])],
         ((-5.25, 4.2, 0), (3.5, 8.4, 12.2)), ((5.25, 4.2, 0), (3.5, 8.4, 12.2)), ((0, 4.2, 3.8), (7.0, 8.4, 4.6)), ((-4.0, 0.5, Z + 1.05), (5.4, 1.0, 1.9)), ((0.35, 1.0, Z + 1.05), (3.3, 2.0, 1.9)), ((3.2, 0.5, Z + 1.05), (2.4, 1.0, 1.9)),
         shade=dict(voxel=0.16, reach=2.8, floor=0.5, strength=0.85, mottle=0.08))


def spar(g, pts, w, t, col, mat="cloth", side=(0, 0, 1), caps=True):
    """A flat iron bar bent along a line of points: w wide in the plane it is bent in, t thick along `side`."""
    pts = [v3(q) for q in pts]
    if glb.FAR:
        pts = [pts[i] for i in glb.far_line(pts, glb.FAR)]
    s = normalize(v3(side))
    rings = []
    for i, q in enumerate(pts):
        d = normalize(pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)])
        u = normalize(np.cross(s, d))
        rings.append([q + u * w / 2 + s * t / 2, q - u * w / 2 + s * t / 2, q - u * w / 2 - s * t / 2, q + u * w / 2 - s * t / 2])
    loft(g, rings, col, mat, smooth=True, crease=40, cap0=caps, cap1=caps)


@tessellation(0.06, 16)
def gondola():
    """A cabin of the cableway for eight people or as many crates: boards in a frame of painted steel, windows all round, a sliding
    door on the right (+x), skis in a rack; on the bent hanger over it the carriage with its rollers. Origin on the rope, which
    runs along z. The mesh lies in a node 7 m below, or the game's shader would drift snow all over it."""
    rng = random.Random(3107)
    low = v3(0, -7.0, 0)
    g = P.local_geo(low)
    FR, PN = "enamel_green", "wood_ox"
    X, Z, y0, y1 = 1.05, 1.25, -5.36, -3.12
    # --- cabin: floor frame, corner posts, boards below, panes above
    bbox(g, (0, y0 + 0.02, 0), (2 * X + 0.06, 0.16, 2 * Z + 0.06), "steel_ship_dk", "cloth", 0.03)
    sides = [((-X, y0, Z), (1, 0, 0), (0, 0, 1), 2 * X), ((X, y0, -Z), (-1, 0, 0), (0, 0, -1), 2 * X), ((X, y0, Z), (0, 0, -1), (1, 0, 0), 2 * Z), ((-X, y0, -Z), (0, 0, 1), (-1, 0, 0), 2 * Z)]
    H_ = y1 - y0
    for fi, (o, r, n, w) in enumerate(sides):
        with frame(g, o, r, n):
            n_ = int(round(w / 0.175))
            for k in range(n_):                                                                 # upright boards
                a, b = w * k / n_, w * (k + 1) / n_
                with dyed(g, *aged(rng, 0.72, 1.0, 0.2)):
                    quad(g, [(a, 0.1, 0.0), (b, 0.1, 0.0), (b, 1.05, 0.0), (a, 1.05, 0.0)], PN, "cloth")
            quad(g, [(0, 1.05, -0.02), (w, 1.05, -0.02), (w, H_ - 0.12, -0.02), (0, H_ - 0.12, -0.02)], "window", "metal")
            quad(g, [(0, H_ - 0.14, 0.0), (w, H_ - 0.14, 0.0), (w, H_, 0.0), (0, H_, 0.0)], PN, "cloth")
            xs = [w * k / 3 for k in range(4)] if fi < 2 else [w * k / 4 for k in range(5)]
            for k, x in enumerate(xs):
                e = 0.05 if k in (0, len(xs) - 1) else 0.032
                x = min(max(x, 0.045), w - 0.045)
                qbox(g, (x, H_ / 2 + 0.05, 0.022), (2 * e, H_ - 0.1, 0.06), FR, "metal", "ZxX")
            for y, h in ((0.12, 0.1), (1.05, 0.09), (H_ - 0.13, 0.08)):
                qbox(g, (w / 2, y, 0.03), (w, h, 0.07), FR, "metal", "ZyY")
            for a, b in zip(xs, xs[1:]):                                                        # rounded corners of the panes
                for sx, x in ((1, max(a, 0.045) + (0.05 if a < 0.01 else 0.032)), (-1, min(b, w - 0.045) - (0.05 if b > w - 0.01 else 0.032))):
                    for sy, y in ((1, 1.095), (-1, H_ - 0.17)):
                        oriented(g, [(x, y, 0.024), (x + sx * 0.09, y, 0.024), (x + sx * 0.026, y + sy * 0.026, 0.024), (x, y + sy * 0.09, 0.024)], (0, 0, 1), FR, "metal")
            rivets(g, [(x, y, 0.066) for y in (0.12, 1.05) for x in np.linspace(0.12, w - 0.12, 7)], (0, 0, 1), "steel_dark", 0.013, "cloth")
            if fi == 0:                                                                        # lamp, a handle, the number's oval without a number
                lathe(g, (w / 2, 0.62, 0.04), [(0.13, 0.0), (0.15, 0.1), (0.13, 0.12), (0.11, 0.1)], "steel_dark", "metal", sides=12, axis=(0, 0, 1))
                lathe(g, (w / 2, 0.62, 0.04), [(0.12, 0.09), (0.0, 0.1)], "glow_yellow", "glow", sides=12, axis=(0, 0, 1))
            if fi == 2:                                                                        # the sliding door on its rail
                x = w * 0.5
                for s in (-1, 1):
                    qbox(g, (x + s * 0.44, H_ / 2, 0.075), (0.08, H_ - 0.14, 0.05), FR, "metal", "ZxXyY")
                for y, h in ((0.16, 0.1), (1.05, 0.08), (H_ - 0.16, 0.08)):
                    qbox(g, (x, y, 0.075), (0.82, h, 0.045), FR, "metal", "ZyY")
                for a, b in ((-0.4, 0.4), (0.4, -0.4)):
                    beam(g, (x + a, 0.2, 0.062), (x + b, 1.0, 0.062), 0.05, 0.02, FR, "metal", up=(0, 0, 1), bevel=0, faces="xXzZ")
                qbox(g, (w * 0.62, H_ - 0.03, 0.09), (1.7, 0.06, 0.06), "steel_dark", "metal", "ZyYxX")
                for s in (-1, 1):
                    lathe(g, (x + s * 0.32, H_ - 0.05, 0.1), [(0.0, -0.02), (0.05, -0.02), (0.05, 0.02), (0.0, 0.02)], "steel", "metal", sides=8, axis=(0, 0, 1))
                qbox(g, (x - 0.34, 0.98, 0.12), (0.03, 0.22, 0.05), "gold_dark", "metal")
                bbox(g, (x, -0.02, 0.13), (1.0, 0.045, 0.2), "wood_dark_x", "cloth", 0.01)
                for s in (-1, 1):
                    rod(g, (x + s * 0.55, 0.3, 0.09), (x + s * 0.55, 1.0, 0.09), 0.016, "gold_dark", "metal", sides=5)
            if fi == 1:                                                                        # the rack with skis, clear of the supports
                for y in (0.34, 1.02):
                    qbox(g, (w / 2, y, 0.14), (1.5, 0.05, 0.03), FR, "metal")
                    for x in (w / 2 - 0.7, w / 2 + 0.7):
                        qbox(g, (x, y, 0.08), (0.03, 0.05, 0.14), FR, "metal")
                for k, x in enumerate((0.6, 0.7, 1.3, 1.4)):
                    beam(g, (x, 0.1, 0.1), (x + 0.04, 1.92, 0.1), 0.075, 0.018, ("wood_new", "wood_new", "wood_ox", "wood_ox")[k], "cloth", up=(0, 0, 1), bevel=0)
                    beam(g, (x + 0.04, 1.92, 0.1), (x + 0.04, 2.1, 0.17), 0.065, 0.016, ("wood_new", "wood_new", "wood_ox", "wood_ox")[k], "cloth", up=(0, 0, 1), bevel=0)
    # roof: a shallow barrel with rounded ends, ventilators, snow
    prof = [(-X - 0.09, 0.0), (-X - 0.08, 0.07), (-X * 0.72, 0.17), (-X * 0.36, 0.235), (0.0, 0.255), (X * 0.36, 0.235), (X * 0.72, 0.17), (X + 0.08, 0.07), (X + 0.09, 0.0)]
    rows = [[v3(a * k, y1 - 0.02 + b * q, z) for a, b in prof] for z, k, q in ((-Z - 0.09, 1.0, 0.0), (-Z - 0.08, 0.99, 0.55), (-Z + 0.12, 1.0, 1.0), (Z - 0.12, 1.0, 1.0), (Z + 0.08, 0.99, 0.55), (Z + 0.09, 1.0, 0.0))]
    loft(g, rows, "steel_ship_dk", "metal", smooth=True, close=False, crease=60, flip=not S._faces_up(rows))
    oriented(g, [(-X - 0.09, y1 - 0.02, -Z - 0.09), (X + 0.09, y1 - 0.02, -Z - 0.09), (X + 0.09, y1 - 0.02, Z + 0.09), (-X - 0.09, y1 - 0.02, Z + 0.09)], (0, -1, 0), "steel_ship_dk", "metal")
    at = lambda u, v: v3(-X + v, y1 - 0.02 + 0.255 * (1 - ((v - X) / (X * 1.12)) ** 2) + 0.0, -Z + u)
    snow_sheet(g, at, 2 * Z, 2 * X, 0.15, 0.05, "lrtb", 2.2, 0.7, 0.55, melt=[(Z, X, 0.22)], sag=0.03)
    icicles(g, rng, (X + 0.1, y1 - 0.02, -Z), (X + 0.1, y1 - 0.02, Z), 0.05, 0.2, 6.0, 1.0, 0.016)
    icicles(g, rng, (-X, y0 - 0.06, Z + 0.02), (X, y0 - 0.06, Z + 0.02), 0.06, 0.28, 6.0, 4.0, 0.018)
    # --- hanger: a pin through a bracket on the roof, a bent arm that keeps clear of the supports on the outer side
    bbox(g, (0, y1 + 0.28, 0), (0.5, 0.12, 1.7), FR, "metal", 0.02)
    for z in (-0.72, 0.72):
        beam(g, (0, y1 + 0.3, z), (0, y1 + 0.98, 0.0 + z * 0.12), 0.1, 0.06, FR, "metal", up=(1, 0, 0), bevel=0)
    lathe(g, (0, y1 + 1.0, 0), [(0.0, -0.2), (0.09, -0.2), (0.09, 0.2), (0.0, 0.2)], "steel_dark", "metal", sides=10, axis=(0, 0, 1), crease=30)
    path = [(0.0, y1 + 1.0, 0), (0.02, -1.62, 0), (0.12, -1.3, 0), (0.3, -1.02, 0), (0.42, -0.76, 0), (0.45, -0.48, 0), (0.4, -0.23, 0), (0.26, -0.07, 0), (0.12, -0.02, 0)]
    spar(g, path, 0.2, 0.09, FR, "metal")
    for s in (-1, 1):
        spar(g, [v3(q) + v3(0, 0, s * 0.055) for q in path], 0.24, 0.02, "steel_ship", "metal")
    for q in path[1:-1:2]:
        rivets(g, [v3(q) + v3(0, 0, 0.068)], (0, 0, 1), "steel_dark", 0.022, "cloth")
    # --- the carriage: side plates, four rollers on the rope, the grip with its lever
    pl = [(-0.72, -0.13), (0.72, -0.13), (0.82, 0.02), (0.74, 0.17), (0.3, 0.24), (-0.3, 0.24), (-0.74, 0.17), (-0.82, 0.02)]
    for sx in (-1, 1):
        x = sx * 0.085
        for e in (-1, 1):
            oriented(g, [(x + e * 0.014, b, a) for a, b in pl], (e, 0, 0), "enamel_yellow", "metal")
        for (a, b), (c, d) in zip(pl, pl[1:] + pl[:1]):
            m = v3(0, (b + d) / 2 - 0.05, (a + c) / 2)
            oriented(g, [(x - 0.014, b, a), (x + 0.014, b, a), (x + 0.014, d, c), (x - 0.014, d, c)], m, "enamel_yellow", "metal")
        rivets(g, [(x + sx * 0.016, 0.115, z) for z in (-0.6, -0.2, 0.2, 0.6)], (sx, 0, 0), "steel_dark", 0.034, "cloth")
    for z in (-0.6, -0.2, 0.2, 0.6):
        lathe(g, (0, 0.115, z), [(0.0, -0.055), (0.13, -0.055), (0.13, -0.045), (0.1, 0.0), (0.13, 0.045), (0.13, 0.055), (0.0, 0.055)], "steel", "metal", sides=14, axis=(1, 0, 0), crease=35)
    bbox(g, (0.05, -0.1, 0), (0.22, 0.14, 0.34), "steel_ship_dk", "metal", 0.02)
    beam(g, (0.16, -0.08, 0.12), (0.3, 0.32, 0.3), 0.035, 0.05, "steel_red", "metal", up=(0, 0, 1), bevel=0)
    lathe(g, (0.3, 0.32, 0.3), [(0.0, -0.05), (0.05, 0.0), (0.0, 0.05)], "black", "cloth", sides=8)
    save("gondola", [("mesh", g, low, [])], shade=dict(voxel=0.06, reach=1.0, floor=0.45, strength=0.9, mottle=0.08))


def lattice(g, a0, a1, w0, w1, n, col, leg=0.14, lace=0.08, cross=True):
    """A square lattice mast, w0 / w1 wide at foot and head: angle-iron legs, struts, diagonals, gusset plates."""
    a0, a1 = v3(a0), v3(a1)

    def corner(t, sx, sz):
        w = (w0 + (w1 - w0) * t) / 2
        return a0 + (a1 - a0) * t + v3(sx * w, 0, sz * w)
    cs = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for sx, sz in cs:
        p, q = corner(0, sx, sz), corner(1, sx, sz)
        beam(g, p + v3(-sx * leg / 2, 0, -sz * 0.012), q + v3(-sx * leg / 2, 0, -sz * 0.012), leg, 0.024, col, "cloth", up=(0, 0, 1), bevel=0, faces="xXzZ")
        beam(g, p + v3(-sx * 0.012, 0, -sz * leg / 2), q + v3(-sx * 0.012, 0, -sz * leg / 2), 0.024, leg, col, "cloth", up=(0, 0, 1), bevel=0, faces="xXzZ")
    ts = [1 - (1 - k / n) ** 1.0 for k in range(n + 1)]
    for i in range(4):
        s0, s1 = cs[i], cs[(i + 1) % 4]
        out = v3((s0[0] + s1[0]) / 2, 0, (s0[1] + s1[1]) / 2)
        for k in range(n):
            p0, p1, q0, q1 = corner(ts[k], *s0), corner(ts[k + 1], *s0), corner(ts[k], *s1), corner(ts[k + 1], *s1)
            beam(g, p1, q1, 0.024, lace * 1.2, col, "cloth", up=UP, bevel=0, faces="xXzZ")
            if cross or k % 2:
                beam(g, p0 - out * 0.02, q1 - out * 0.02, 0.018, lace, col, "cloth", up=UP, bevel=0, faces="xXzZ")
            if cross or not k % 2:
                beam(g, q0 - out * 0.045, p1 - out * 0.045, 0.018, lace, col, "cloth", up=UP, bevel=0, faces="xXzZ")
            u = normalize(q1 - p1)
            for e, sg in ((p1, 1), (q1, -1)):
                for f in (1, -1):
                    oriented(g, [e + out * 0.004 * f + u * sg * a + v3(0, b, 0) for a, b in ((0.0, -0.22), (0.22, -0.02), (0.16, 0.12), (0.0, 0.16))], out * f, col, "cloth")
    return corner


@tessellation(0.1, 14)
def cable_tower():
    """A steel support of the cableway: a lattice mast on four concrete feet, a crossarm with a battery of rollers under either
    rope, catwalks, a ladder and a gallows for lifting the rope."""
    rng = random.Random(3108)
    g = Geo()
    C = "enamel_grey"
    B = 1.42
    for sx in (-1, 1):
        for sz in (-1, 1):
            c = (sx * B, 0, sz * B)
            with dyed(g, rng.uniform(0.85, 1.0)):
                bbox(g, (c[0], 0.28, c[2]), (1.15, 0.56, 1.15), "concrete", "stone", 0.05, "xXYzZ")
                bbox(g, (c[0] * 0.98, 0.7, c[2] * 0.98), (0.7, 0.4, 0.7), "concrete", "stone", 0.05, "xXYzZ")
            qbox(g, (c[0] * 0.97, 0.92, c[2] * 0.97), (0.44, 0.05, 0.44), "steel_dark", "cloth", "xXYzZ")
            for k in range(4):
                a = math.pi / 4 + k * math.pi / 2
                with polygonal():
                    lathe(g, (c[0] * 0.97 + math.cos(a) * 0.24, 0.94, c[2] * 0.97 + math.sin(a) * 0.24), [(0.035, 0.0), (0.03, 0.07), (0.0, 0.08)], "rust_dark", "metal", sides=6)
            snow_cap(g, (c[0] + sx * 0.12, 0.55, c[2] + sz * 0.12), 0.95, 0.95, 0.2, sx + 2 * sz, 9)
    YT = 11.75
    lattice(g, (0, 0.92, 0), (0, YT, 0), 2.72, 0.84, 7, C, 0.15, 0.085)
    for s in (-1, 1):                                                                    # the ladder follows the leaning face
        a, b = v3(0.0 + s * 0.21, 1.2, 1.36), v3(0.0 + s * 0.21, YT + 0.1, 0.5)
        beam(g, a, b, 0.045, 0.02, "steel_dark", "cloth", up=(1, 0, 0), bevel=0, faces="xXzZ")
    for k in range(34 if glb.FAR < 0.05 else 0):
        t = (k + 0.5) / 34
        y, z = 1.2 + (YT + 0.1 - 1.2) * t, 1.36 + (0.5 - 1.36) * t
        rod(g, (-0.21, y, z), (0.21, y, z), 0.013, "steel_dark", "cloth", sides=3)
    # the crossarm: two channels with lacing
    yc = 11.95
    for z in (-0.42, 0.42):
        ibeam(g, (-2.15, yc, z), (2.15, yc, z), 0.36, 0.16, 0.025, 0.02, C, UP, "cloth")
        for s in (-1, 1):
            beam(g, (s * 0.4, 10.7, z), (s * 1.7, yc - 0.16, z), 0.1, 0.1, C, "cloth", up=(0, 0, 1), bevel=0)
    for k in range(9):
        x = -2.05 + 4.1 * k / 8
        beam(g, (x, yc + 0.16, -0.42), (x + (0.0 if k == 8 else 0.51), yc + 0.16, 0.42), 0.07, 0.03, C, "cloth", up=UP, bevel=0, faces="xXzZ")
    for s in (-1, 1):
        x = s * 2.0
        q = roller_battery(g, (x, 12.6 - 0.03, 0), 6, 0.15, 0.38, (0, 0, 1), "enamel_green")
        bbox(g, (x, (q[1] + yc + 0.18) / 2, 0), (0.2, q[1] - yc - 0.1, 0.5), C, "cloth", 0.02, "xXzZ")
        # a guard that catches the rope if it jumps, on the inner side
        spar(g, [(x - s * 0.13, 12.35, 0.95), (x - s * 0.16, 12.6, 0.95), (x - s * 0.1, 12.82, 0.95)], 0.03, 0.05, "steel_dark")
        spar(g, [(x - s * 0.13, 12.35, -0.95), (x - s * 0.16, 12.6, -0.95), (x - s * 0.1, 12.82, -0.95)], 0.03, 0.05, "steel_dark")
        # catwalk on the inner side of the battery
        w0, w1 = x - s * 0.95, x - s * 0.3
        for k in range(8 if not glb.FAR else 1):
            z0, z1 = -1.5 + 3.0 * k / (8 if not glb.FAR else 1), -1.5 + 3.0 * (k + 1) / (8 if not glb.FAR else 1)
            with dyed(g, rng.uniform(0.7, 1.0)):
                qbox(g, ((w0 + w1) / 2, yc + 0.23, (z0 + z1) / 2), (0.65, 0.04, z1 - z0 - 0.03), "wood_dark", "cloth", "xXyYzZ")
        for z in (-1.0, 1.0):
            beam(g, (w0, yc + 0.17, z), (w1 + s * 0.05, yc + 0.17, z), 0.06, 0.08, C, "cloth", up=UP, bevel=0)
            beam(g, (x - s * 0.62, yc + 0.17, z), (x - s * 0.62, yc - 0.12, math.copysign(0.42, z)), 0.05, 0.06, C, "cloth", up=(1, 0, 0), bevel=0)
        S.rails(g, [(w0, yc + 0.25, -1.48), (w0, yc + 0.25, 1.48)], 1.0, 0.98, "enamel_yellow", 1, 0.022)
        for z in (-1.48, 1.48):
            S.rails(g, [(w0, yc + 0.25, z), (w1, yc + 0.25, z)], 1.0, 0.7, "enamel_yellow", 1, 0.022)
        snow_bar(g, (x - s * 0.62, yc + 0.25, -1.4), (x - s * 0.62, yc + 0.25, 1.4), 0.6, 0.15, 3 + s, 0.8)
        icicles(g, rng, (w0, yc + 0.2, -1.4), (w0, yc + 0.2, 1.4), 0.08, 0.45, 4.0, s + 5.0, 0.028)
    for z in (-0.42, 0.42):
        snow_bar(g, (-0.9, yc + 0.18, z), (0.9, yc + 0.18, z), 0.2, 0.13, 6 + z, 0.8)
        icicles(g, rng, (-0.95, yc - 0.18, z), (0.95, yc - 0.18, z), 0.1, 0.5, 4.0, z + 8.0, 0.028)
    # the gallows over the ropes
    for s in (-1, 1):
        beam(g, (s * 0.42, yc + 0.18, 0), (s * 0.42, 13.5, 0), 0.12, 0.12, C, "cloth", up=(0, 0, 1), bevel=0)
        beam(g, (s * 0.42, 12.85, 0), (s * 1.3, 13.44, 0), 0.08, 0.08, C, "cloth", up=(0, 0, 1), bevel=0)
        rod(g, (s * 2.0, 13.42, 0), (s * 2.0, 13.12, 0), 0.02, "steel_dark", "metal", sides=4)
        curve_tube(g, [(s * 2.0, 13.12, 0), (s * 2.0 + 0.06, 13.02, 0), (s * 2.0, 12.95, 0), (s * 2.0 - 0.06, 13.0, 0)], 0.018, "iron", "metal", sides=4, smooth=False)
    ibeam(g, (-2.3, 13.5, 0), (2.3, 13.5, 0), 0.2, 0.14, 0.02, 0.016, C, UP, "cloth")
    snow_bar(g, (-2.2, 13.6, 0), (2.2, 13.6, 0), 0.16, 0.12, 9.0, 1.0)
    for x, z, c_ in ((0, 1.36, "enamel_yellow"),):                                         # a warning triangle without words
        oriented(g, [(-0.24, 2.0, 1.4), (0.24, 2.0, 1.4), (0.0, 2.42, 1.36)], (0, 0, 1), c_, "cloth")
        oriented(g, [(-0.03, 2.08, 1.41), (0.05, 2.18, 1.41), (0.0, 2.2, 1.41), (0.04, 2.32, 1.4), (-0.05, 2.2, 1.41), (0.0, 2.18, 1.41)][:3], (0, 0, 1), "black", "cloth")
        oriented(g, [(-0.05, 2.18, 1.41), (0.03, 2.2, 1.41), (0.02, 2.33, 1.4)], (0, 0, 1), "black", "cloth")
    graded(g, lambda x, y, z: (0.92, 0.74, 0.6) if y > 1.0 and math.sin(x * 11 + y * 3.1 + z * 9) > 0.86 else None)
    save("cable_tower", g, *[((sx * B, 0.75, sz * B), (1.15, 1.5, 1.15)) for sx in (-1, 1) for sz in (-1, 1)], shade=dict(voxel=0.09, reach=1.3, floor=0.45, strength=0.85, mottle=0.1))


# ---------------------------------------------------------------------------
# the gravel works
# ---------------------------------------------------------------------------

def bared(g, mat, first, y=0.3, toward=None):
    """Lays the normals of what was added since row `first` over so far that the game's snow does not settle there: gravel that has
    just been tipped, sawdust in a shed. toward: where to, if they look straight up."""
    d = g.mats[mat]
    t = v3(toward or (0.5, 0, 0.86))
    for k in range(first, len(d["nrm"])):
        n = d["nrm"][k]
        if n[1] > y:
            h = v3(n[0], 0, n[2]) + t * max(0.0, n[1] - 0.8) * 0.8
            q = float(np.linalg.norm(h))
            h = h / q if q > 1e-6 else t
            d["nrm"][k] = h * math.sqrt(1 - y * y) + v3(0, y, 0)


def grain(p, seed=0.0):
    """A number from -1 to 1 that belongs to a place."""
    q = math.sin(p[0] * 127.1 + p[1] * 311.7 + p[2] * 74.7 + seed * 17.3) * 43758.5453
    return 2.0 * (q - math.floor(q)) - 1.0


def heap(g, rng, c, rx, rz, h, col="gravel_grey", rings=8, segs=22, bare=lambda a, k: True, seed=0.0, rough=0.07, mat="stone", y=0.3, blunt=0.11):
    """A tipped heap: a cone with a rounded top, run out at the foot, its slopes fluted. bare(angle, 0 foot .. 1 top): where no
    snow lies."""
    c = v3(c)
    first = len(g.mats[mat]["pos"])
    rows = []
    for i in range(rings + 1):
        r = 1 - i / rings
        yy = h * (1 - (math.hypot(r, blunt) - blunt) / (math.hypot(1.0, blunt) - blunt)) * (1 - 0.35 * r ** 5)
        row = []
        for j in range(segs):
            a = 2 * math.pi * j / segs
            q = 1 + rough * 1.8 * (lump(math.cos(a) * 3.1, math.sin(a) * 3.1 + r * 1.2, seed) - 0.5) + rng.uniform(-rough, rough) * 0.45 * (1 if 0 < i < rings else 0) + 0.07 * r ** 6
            row.append(c + v3(math.cos(a) * rx * r * q, yy * (1.0 - 0.1 * lump(math.cos(a) * 3, math.sin(a) * 3, seed + 4) * min(1.0, r * 4)) - (0.05 if i == 0 else 0), math.sin(a) * rz * r * q))
        rows.append(row)
    loft(g, rows, col, mat, smooth=True, center=c + v3(0, h * 0.2, 0), crease=80)
    d = g.mats[mat]
    w = g.xf_stack[-1]
    for k in range(first, len(d["pos"])):
        p, n = d["pos"][k], d["nrm"][k]
        q = w[0].T @ (p - w[1]) - c
        a, t = math.atan2(q[2] / rz, q[0] / rx), min(max(q[1] / h, 0.0), 1.0)
        f = 0.74 + 0.18 * lump(q[0] * 1.9, q[2] * 1.9 + q[1] * 2.3, seed + 7) + 0.08 * grain(q)
        d["jnt"][k] = tint(f, f * 0.985, f * 0.95)
        if n[1] > y and bare(a, t):
            r_ = v3(q[0], 0, q[2])
            r_ = normalize(r_) if np.linalg.norm(r_) > 1e-3 else v3(0.3, 0, 0.95)
            d["nrm"][k] = normalize(r_ * math.sqrt(1 - y * y) + v3(0.22 * grain(q, 1.0), y, 0.22 * grain(q, 2.0)))


def pebbles(g, rng, spots, r0, r1, col="gravel_grey", mat="stone", bare=True):
    """Single stones: spots = [(x, y, z)]."""
    first = len(g.mats[mat]["pos"])
    for x, y, z in spots:
        r = rng.uniform(r0, r1)
        f = rng.uniform(0.6, 1.0)
        sub = random.Random(rng.random())
        if glb.FAR and r < glb.FAR * 1.5:
            continue
        with dyed(g, f, f * 0.98, f * 0.94):
            P.rock(g, (x, y + r * 0.25, z), r, col, sub, mat, flat=0.7, segs=5, rings=3)
    if bare and mat in g.mats:
        bared(g, mat, first, 0.35)


def flight(g, a, b, w, col="enamel_dark", rail="enamel_yellow", side=(1, -1), n=None):
    """A steel stair from a (foot) to b (head), w wide: strings, open treads, hand rails on the given sides (1: right going up)."""
    a, b = v3(a), v3(b)
    d = (b - a) * v3(1, 0, 1)
    f = normalize(d)
    s = np.cross(f, UP)
    n = n or max(2, int(round((b[1] - a[1]) / 0.24)))
    for q in (-1, 1):
        beam(g, a + s * q * w / 2 + v3(0, 0.06, 0), b + s * q * w / 2 + v3(0, 0.0, 0), 0.05, 0.22, col, "cloth", up=UP, bevel=0)
    for k in range(n if not glb.FAR else 0):
        c = a + (b - a) * ((k + 0.7) / n)
        R = np.column_stack([s, v3(0, 1, 0), np.cross(s, v3(0, 1, 0))])
        qbox(g, c, (w, 0.035, 0.25), col, "cloth", "YyzZ", rot=R)
    if glb.FAR:
        q = [a - s * w / 2, a + s * w / 2, b + s * w / 2, b - s * w / 2]
        oriented(g, q, UP, col, "cloth")
        oriented(g, q, (0, -1, 0), col, "cloth")
    for q in side:
        o = s * q * w / 2
        S.rails(g, [a + o, b + o], 0.98, 1.4, rail, 1, 0.022)


def chute(g, p, out, w=0.8, ln=1.5, drop=0.9, col="steel_ship_dk", gate="rust"):
    """A steel chute out of a bunker's wall at p (the middle of its sill): sides, lip, a gate with its lever."""
    p, out = v3(p), normalize(v3(out))
    s = np.cross(UP, out)
    a, b = p, p + out * ln - v3(0, drop, 0)
    for q in (1, -1):
        oriented(g, [a - s * w / 2, a + s * w / 2, b + s * w * 0.4, b - s * w * 0.4], v3(0, q, 0) + out * 0.3 * q, col, "metal")
    for q in (-1, 1):
        r = [a + s * q * w / 2, b + s * q * w * 0.4, b + s * q * w * 0.4 + v3(0, 0.26, 0), a + s * q * w / 2 + v3(0, 0.5, 0)]
        for e in (1, -1):
            oriented(g, [k + s * e * 0.012 for k in r], s * e, col, "metal")
    with frame(g, p, s, out):
        qbox(g, (0, 0.42, 0.06), (w + 0.1, 0.62, 0.05), gate, "metal", "ZxXyY")
        for q in (-1, 1):
            qbox(g, (q * (w / 2 + 0.06), 0.55, 0.06), (0.09, 1.3, 0.1), "steel_ship_dk", "cloth", "ZxXyY")
        qbox(g, (0, 1.2, 0.06), (w + 0.3, 0.12, 0.12), "steel_ship_dk", "cloth", "ZxXyY")
        rod(g, (0.0, 0.7, 0.1), (0.0, 1.45, 0.1), 0.02, "steel", "metal", sides=5)
        P.handwheel(g, (0.0, 1.45, 0.12), (0, 0.2, 1), 0.16, "red_dark", 3)
    first = len(g.mats["stone"]["pos"])                                                     # what is left lying in it
    with dyed(g, 0.8):
        oriented(g, [a - s * w * 0.42 + v3(0, 0.05, 0), a + s * w * 0.42 + v3(0, 0.05, 0), a + (b - a) * 0.6 + s * w * 0.3 + v3(0, 0.05, 0), a + (b - a) * 0.6 - s * w * 0.3 + v3(0, 0.05, 0)], UP, "gravel_grey", "stone")
    bared(g, "stone", first, 0.3, tuple(out))
    icicles(g, random.Random(p[0] * 7 + p[2]), b - s * w * 0.38, b + s * w * 0.38, 0.1, 0.45, 9.0, p[0], 0.024)


def sheets(g, rng, x0, x1, y0, y1, holes=(), cut=(), cols=("asbestos", "asbestos", "asbestos_dark"), w=1.6, z=0.0, h=2.3):
    """A wall of corrugated iron: sheets of all ages, lapped, some patched."""
    n, m = max(1, int(round((x1 - x0) / w))), max(1, int(round((y1 - y0) / h)))
    for j in range(m):
        for i in range(n):
            a, b, c, d = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n, y0 + (y1 - y0) * j / m, y0 + (y1 - y0) * (j + 1) / m
            col, f = rng.choice(cols), rng.uniform(0.72, 1.0)
            if glb.FAR >= far.FLAT:
                continue
            with dyed(g, f, f * 0.98, f * 0.95):
                wall(g, a, b, c, d, col, [q for q in holes if q[0] < b and q[2] > a and q[1] < d and q[3] > c], "metal", z + 0.006 * ((i + j) % 2), 9.0, cut)
    if glb.FAR >= far.FLAT:
        wall(g, x0, x1, y0, y1, cols[0], holes, "metal", z, cut=cut)
    elif not glb.FAR:
        wall(g, x0, x1, y0, y1, "soot", holes, "cloth", z - 0.02, 99.0, cut)                       # (no light between the sheets)


@tessellation(0.13, 14)
def gravel_tower():
    """The crushing and loading tower of the gravel works: four concrete blocks with a way through for carts, on them bunkers of
    heavy planks with chutes, over these the crusher house of corrugated iron, a cyclone for the dust, stairs up the back. The belt
    comes in through the hood on the left (-x), its middle at y = 12."""
    rng = random.Random(3109)
    g, dark = Geo(), (Geo(), Geo())
    X, Z, Y1, Y2, Y3, Y4 = 4.5, 4.0, 4.1, 4.85, 9.6, 13.7
    C, TB, IR = "concrete", "wood_dark", "steel_ship_dk"
    # --- the four blocks and the slab
    for sx in (-1, 1):
        for sz in (-1, 1):
            c = v3(sx * 3.25, Y1 / 2, sz * 2.75)
            n = 3 if not glb.FAR else 1
            with dyed(g, rng.uniform(0.86, 1.0)):
                for k in range(n):
                    bbox(g, (c[0], Y1 * (k + 0.5) / n, c[2]), (2.5, Y1 / n - 0.02, 2.5), C, "stone", 0.05, "xXzZ")
                if n > 1:
                    qbox(g, c, (2.46, Y1, 2.46), "concrete_dark", "stone", "xXzZ")             # (behind the joints)
            for k in range(6):                                                                 # guard irons and stripes along the way through
                qbox(g, (sx * 2.06, 0.15 + 0.3 * k, sz * 3.86), (0.17, 0.3, 0.34), "yellow" if k % 2 else "black", "cloth", ("X" if sx < 0 else "x") + ("Z" if sz > 0 else "z"))
            drift(g, (sx * 4.5, 0, sz * (4.0 if sx * sz > 0 else 1.5)), (sx * 4.5, 0, sz * (1.5 if sx * sz > 0 else 4.0)), (sx, 0, 0), 0.5, 1.0, sx + 2.0 * sz)
    bbox(g, (0, (Y1 + Y2) / 2, 0), (2 * X + 0.3, Y2 - Y1, 2 * Z + 0.3), C, "stone", 0.06, "xXzZY")
    for i in range(4):                                                                          # its underside, with beams
        for j in range(3):
            oriented(g, [(-X + 2 * X * a / 4, Y1, -Z + 2 * Z * b / 3) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))], (0, -1, 0), C, "stone")
    for z in (-2.7, 0.0, 2.7):
        qbox(g, (0, Y1 - 0.12, z), (4.0, 0.26, 0.4), C, "stone", "zZy")
    # hoppers over the way through
    for z in (-1.35, 1.35):
        with polygonal():
            loft(g, [[v3(x * a, y, z + q * a) for x, q in ((-1, -0.62), (1, -0.62), (1, 0.62), (-1, 0.62))] for a, y in ((1.05, Y1 + 0.05), (0.52, Y1 - 0.5))], IR, "metal", smooth=False)
        qbox(g, (0, Y1 - 0.54, z), (1.3, 0.07, 0.8), "rust", "metal")
        beam(g, (0.6, Y1 - 0.52, z), (1.75, Y1 - 0.75, z), 0.05, 0.05, "steel_red", "metal", up=UP, bevel=0)
    # --- bunkers: planks between posts, walings
    bx, bz = X - 0.2, Z - 0.2
    for fi, (o, r, n, w) in enumerate(P.faces(2 * bx, 2 * bz)):
        with frame([g, dark[0], dark[1]], o, r, n):
            m = 13
            for k in range(m):
                a, b = Y2 + (Y3 - Y2) * k / m, Y2 + (Y3 - Y2) * (k + 1) / m
                f = aged(rng, 0.55, 1.0, 0.6)
                if glb.FAR:
                    continue
                with dyed(g, *f):
                    wall(g, 0, w, a + 0.012, b, "wood_dark_x", (), "cloth", 0.0, 2.2)
            wall(g, 0, w, Y2, Y3, "wood_tar_x", (), "cloth", -0.03 if not glb.FAR else 0.0, 9.0)
            np_ = 6 if fi < 2 else 5
            for k in range(np_ + 1):
                x = min(max(w * k / np_, 0.13), w - 0.13)
                with dyed(g, rng.uniform(0.7, 1.0)):
                    qbox(g, (x, (Y2 + Y3) / 2, 0.13), (0.26, Y3 - Y2, 0.26), TB, "cloth", "ZxX")
                if glb.FAR < far.FLAT:
                    oriented(g, [(x - 0.1, Y2 - 0.02, 0.62), (x + 0.1, Y2 - 0.02, 0.62), (x + 0.1, Y2 + 1.1, 0.26), (x - 0.1, Y2 + 1.1, 0.26)], (0, 0.3, 1), TB, "cloth")
                    for s in (-1, 1):
                        oriented(g, [(x + s * 0.1, Y2 - 0.02, 0.26), (x + s * 0.1, Y2 - 0.02, 0.62), (x + s * 0.1, Y2 + 1.1, 0.26)], (s, 0, 0), TB, "cloth")
            for y in (6.6, 8.6):
                with dyed(g, rng.uniform(0.75, 1.0)):
                    qbox(g, (w / 2, y, 0.33), (w + 0.7, 0.24, 0.15), TB + "_x", "cloth", "ZyYxX")
                if glb.FAR < 0.05:
                    rivets(g, [(min(max(w * k / np_, 0.13), w - 0.13), y, 0.405) for k in range(np_ + 1)], (0, 0, 1), "iron", 0.05, "cloth")
                snow_bar(g, (0.1, y + 0.12, 0.33), (w - 0.1, y + 0.12, 0.33), 0.16, 0.1, fi * 2.1 + y, 1.6)
    for z in (-2.0, 1.1):
        chute(g, (bx, 6.0, z), (1, 0, 0), 0.9, 1.55, 0.95)
    # --- the crusher house
    hx, hz = 4.05, 3.65
    bbox(g, (0, Y3 + 0.1, 0), (2 * X + 0.5, 0.2, 2 * Z + 0.5), "wood_dark_x", "cloth", 0.03, "xXzZYy")
    m_ = (15.85 - Y4) / hz
    top = Y4 + hz * m_
    cut = [(m_, 1.0, top + hz * m_), (-m_, 1.0, top - hz * m_)]
    hood = (hz - 1.15, 10.9, hz + 1.15, 13.45)
    for fi, (o, r, n, w) in enumerate(P.faces(2 * hx, 2 * hz)):
        with frame([g, dark[0], dark[1]], o, r, n):
            holes = [hood] if fi == 3 else []
            sheets(g, rng, 0, w, Y3 + 0.2, top if fi > 1 else Y4, holes, cut if fi > 1 else ())
            if fi == 0:
                for x in (1.5, 4.05, 6.6):
                    P.steel_window(g, dark, rng, x, 11.0, 1.7, 1.5, 0.3, lintel=False, bar="steel_ship_dk")
            elif fi == 1:
                for x in (3.1, 6.2):
                    P.steel_window(g, dark, rng, x, 11.4, 1.5, 1.1, 0.2, lintel=False, bar="steel_ship_dk")
                bbox(g, (0.75, Y3 + 1.22, 0.04), (0.95, 2.0, 0.06), "rust", "metal", 0.015, "ZxXyY")
            elif fi == 2:
                P.steel_window(g, dark, rng, 1.6, 11.2, 1.5, 1.2, 0.2, lintel=False, bar="steel_ship_dk")
            if fi > 1:
                P.steel_window(g, dark, rng, w / 2, 14.1, 0.9, 0.8, 0.2, lintel=False, bar="steel_ship_dk") if fi == 2 else None
            for x in (0.05, w - 0.05):
                qbox(g, (x, (Y3 + Y4) / 2, 0.05), (0.2, Y4 - Y3, 0.1), "wood_dark", "cloth", "ZxX")
            if fi == 3:                                                                          # the hood where the belt comes in
                a, b, c, d = hood
                quad(g, [(a, b, -0.5), (c, b, -0.5), (c, d, -0.5), (a, d, -0.5)], "black", "cloth")
                reveal(g, (a + c) / 2, b, c - a, d - b, 0.5, "asbestos_dark", "metal")
                for s, x in ((-1, a), (1, c)):
                    for e in (1, -1):
                        oriented(g, [(x + e * 0.015, b, 0.0), (x + e * 0.015, b - 0.5, 1.2), (x + e * 0.015, d - 0.45, 1.2), (x + e * 0.015, d, 0.0)], (e, 0, 0), "asbestos_dark", "metal")
                for e in (1, -1):
                    oriented(g, [(a - 0.1, d + e * 0.02, 0.0), (c + 0.1, d + e * 0.02, 0.0), (c + 0.1, d - 0.45 + e * 0.02, 1.3), (a - 0.1, d - 0.45 + e * 0.02, 1.3)], (0, e, 0.3 * e), "asbestos", "metal")
                at_, U_, V_ = slope((a - 0.1, d + 0.03, 0.0), (c + 0.1, d + 0.03, 0.0), (0, -0.45, 1.3))
                snow_sheet(g, at_, U_, V_, 0.18, 0.05, "lrb", 4.4, 0.9, 0.6, lip=False)
    # roof
    ex, ez = hx + 0.35, hz + 0.45
    drop = ez * m_
    for s in (-1, 1):
        P.sheet_rows(g, (-ex, top + 0.06, 0), (ex, top + 0.06, 0), (-ex, top + 0.06 - drop, s * ez), 2, ["asbestos", "asbestos_dark"], rng, lift=0.03, patch_cols=("rust",), patches=2)
        oriented(g, [(-ex, top, 0), (ex, top, 0), (ex, top - drop, s * ez), (-ex, top - drop, s * ez)], (0, -1, 0), "wood_dark", "cloth")
        for x in (-ex, ex):
            beam(g, (x, top + 0.02, 0), (x, top - drop + 0.02, s * ez), 0.05, 0.2, "wood_dark", "cloth", up=UP, bevel=0)
        icicles(g, rng, (-ex, top - drop, s * (ez + 0.02)), (ex, top - drop, s * (ez + 0.02)), 0.15, 0.8, 3.0, s * 2.0, 0.045)
    at, U, V = gabled((-ex, top + 0.08, 0), (ex, top + 0.08, 0), (0, -drop, -ez), (0, -drop, ez))
    snow_sheet(g, at, U, V, 0.32, 0.12, "lrtb", 3.6, 1.6, 1.3, melt=[(U * 0.72, V / 2 - 1.2, 0.5)])
    # the cyclone on its bracket, its pipe into the roof
    c = v3(X + 0.55, 0, 2.4)
    lathe(g, c, [(0.12, 9.1), (0.2, 9.3), (0.78, 11.4), (0.8, 11.45), (0.8, 13.1), (0.72, 13.2), (0.34, 13.25), (0.34, 13.9), (0.5, 13.95), (0.3, 14.25), (0.0, 14.35)], "steel_ship", "metal", sides=16, crease=35)
    for y in (11.42, 12.4, 13.08):
        torus(g, c + v3(0, y, 0), UP, 0.8, 0.03, "steel_ship_dk", "metal", seg=16, sides=3)
    qbox(g, (X - 0.1, 12.75, 2.75), (1.5, 0.5, 0.36), "steel_ship", "metal", "yYzZ")
    for z in (-0.7, 0.7):
        beam(g, (hx, 11.2, c[2] + z), (c[0] + 0.7, 11.2, c[2] + z), 0.12, 0.12, IR, "cloth", up=UP, bevel=0)
        beam(g, (hx, 10.0, c[2] + z), (c[0] + 0.5, 11.12, c[2] + z), 0.1, 0.1, IR, "cloth", up=(0, 0, 1), bevel=0)
    # --- stairs up the back, clear of the way through: two steep flights before the left block, two along the bunkers
    zs, zt = -Z - 0.75, -Z - 1.75
    flight(g, (-2.0, 0.0, zt), (-4.3, 2.42, zt), 0.85, side=(1, -1))
    flight(g, (-4.3, 2.42, zs), (-2.0, Y2, zs), 0.85, side=(1, -1))
    flight(g, (-1.0, Y2 + 0.02, zs), (1.45, 7.2, zs), 0.85, side=(-1, 1))
    flight(g, (1.95, 7.2, zs), (3.55, Y3 + 0.18, zs), 0.85, side=(1,))
    for x0, x1, y, z0 in ((-5.15, -4.25, 2.42, zt - 0.45), (-2.05, -0.95, Y2, zs - 0.45), (1.4, 2.0, 7.2, zs - 0.45), (3.5, 4.55, Y3 + 0.18, zs - 0.45)):
        z1 = -Z + 0.2 if y > 3 else zs + 0.45
        qbox(g, ((x0 + x1) / 2, y - 0.03, (z0 + z1) / 2), (x1 - x0, 0.06, z1 - z0), "enamel_dark", "cloth")
        S.rails(g, [(x0, y, z0), (x1, y, z0)], 0.98, 1.0, "enamel_yellow", 1, 0.022)
        if y < 3 or y > 9:
            S.rails(g, [(x0 if y < 3 else x1, y, z0), (x0 if y < 3 else x1, y, z1)], 0.98, 1.0, "enamel_yellow", 1, 0.022)
        for x in (x0 + 0.08, x1 - 0.08):
            if y < 3:
                for z in (z0 + 0.06, z1 - 0.06):
                    beam(g, (x, 0.0, z), (x, y - 0.05, z), 0.08, 0.08, IR, "cloth", up=(1, 0, 0), bevel=0, faces="xXzZ")
            else:
                beam(g, (x, y - 0.06, z0 + 0.06), (x, y - 1.0, z1 - 0.1), 0.08, 0.08, IR, "cloth", up=(1, 0, 0), bevel=0)
        snow_bar(g, (x0 + 0.05, y, (z0 + z1) / 2), (x1 - 0.05, y, (z0 + z1) / 2), (z1 - z0) * 0.8, 0.1, y, 0.5)
    # lamps, spilled gravel, snow on the slab's edge
    for x, z, s in ((-2.9, Z + 0.17, 1), (2.9, Z + 0.17, 1)):
        with frame(g, (x, 0, z), (1, 0, 0), (0, 0, 1)):
            P.wall_lamp(g, 0.0, 4.5, 0.6)
    snow_bar(g, (-X, Y2 + 0.0, Z + 0.0), (X, Y2 + 0.0, Z + 0.0), 0.34, 0.16, 2.2, 1.3)
    snow_bar(g, (X, Y2 + 0.0, Z), (X, Y2 + 0.0, -Z), 0.34, 0.16, 5.2, 1.3)
    snow_bar(g, (-X, Y2 + 0.0, -Z), (-X, Y2 + 0.0, Z), 0.34, 0.16, 7.2, 1.3)
    icicles(g, rng, (-X, Y1 + 0.02, Z + 0.13), (X, Y1 + 0.02, Z + 0.13), 0.1, 0.6, 2.2, 6.6, 0.04)
    heap(g, rng, (X + 1.15, 0, -2.0), 1.25, 1.2, 0.75, rings=5, segs=13, seed=3.0)
    heap(g, rng, (X + 1.15, 0, 1.1), 1.05, 1.1, 0.6, rings=5, segs=13, seed=5.0)
    pebbles(g, rng, [(rng.uniform(-1.7, 1.7), 0.0, rng.uniform(-3.6, 3.6)) for _ in range(14)], 0.05, 0.13)
    graded(g, lambda x, y, z: (0.98, 0.96, 0.92) if 4.9 < y < 9.6 and lump(x * 1.3 + z, y * 0.7, 3.0) > 0.7 else None)
    save("gravel_tower", [("mesh", g, (0, 0, 0), [])] + [(n, d, (0, 0, 0), []) for n, d in zip(("win_a", "win_b"), dark) if d.arrays()],
         *[((sx * 3.25, 2.05, sz * 2.75), (2.5, 4.1, 2.5)) for sx in (-1, 1) for sz in (-1, 1)], ((-3.6, 1.2, -5.25), (3.1, 2.4, 1.9)), shade=dict(voxel=0.16, reach=2.8, floor=0.4, strength=0.95, mottle=0.1))


@tessellation(0.13, 12)
def conveyor():
    """An inclined belt conveyor, from its tail at (-13, 0.8) up to its head at (13, 12): two light lattice girders on trestles, the
    troughed belt full of gravel on rollers, a hood of bent corrugated iron over the upper part, a plank walk along one side."""
    rng = random.Random(3110)
    g = Geo()
    A, B = v3(-13, 0.8, 0), v3(13, 12.0, 0)
    L = float(np.linalg.norm(B - A))
    u = (B - A) / L
    nn = v3(-u[1], u[0], 0)                                                                   # square to the belt, up
    at = lambda t, n=0.0, z=0.0: A + u * t + nn * n + v3(0, 0, z)
    C, HW, D_ = "steel_ship", 0.78, 0.95
    m = 16
    # girders: booms, posts, diagonals
    for s in (-1, 1):
        for n in (-0.12, -D_):
            beam(g, at(0.5, n, s * HW), at(L - 0.3, n, s * HW), 0.09, 0.11, C, "cloth", up=nn, bevel=0, faces="xXzZ")
        for k in range(m + 1):
            t = 0.6 + (L - 1.0) * k / m
            beam(g, at(t, -0.12, s * HW), at(t, -D_, s * HW), 0.05, 0.07, C, "cloth", up=u, bevel=0, faces="xXzZ")
            if k < m:
                t1 = 0.6 + (L - 1.0) * (k + 1) / m
                a, b = (-0.12, -D_) if (k % 2) else (-D_, -0.12)
                beam(g, at(t, a, s * HW), at(t1, b, s * HW), 0.045, 0.06, C, "cloth", up=v3(0, 0, 1), bevel=0, faces="xXzZ")
    for k in range(m + 1):
        t = 0.6 + (L - 1.0) * k / m
        if glb.FAR < far.FLAT:
            beam(g, at(t, -D_, -HW), at(t, -D_, HW), 0.05, 0.08, C, "cloth", up=nn, bevel=0, faces="xXzZ")
        # troughing rollers
        if glb.FAR < 0.05:
            for (z0, n0), (z1, n1) in (((-0.62, 0.1), (-0.24, -0.02)), ((-0.24, -0.02), (0.24, -0.02)), ((0.24, -0.02), (0.62, 0.1))):
                with polygonal():
                    g.tube(at(t, n0 - 0.06, z0), at(t, n1 - 0.06, z1), 0.05, 0.05, "steel_dark", 0, "metal", sides=6, smooth=True)
    # the belt: a trough on top, flat underneath, round its drums at both ends
    prof = [(-0.66, 0.115), (-0.26, -0.005), (0.26, -0.005), (0.66, 0.115)]
    n_ = 10 if not glb.FAR else 1
    for k in range(n_):
        t0, t1 = 0.5 + (L - 0.8) * k / n_, 0.5 + (L - 0.8) * (k + 1) / n_
        for (z0, a), (z1, b) in zip(prof, prof[1:]):
            oriented(g, [at(t0, a, z0), at(t1, a, z0), at(t1, b, z1), at(t0, b, z1)], nn, BARE["dark"], "cloth")
            oriented(g, [at(t0, a - 0.015, z0), at(t1, a - 0.015, z0), at(t1, b - 0.015, z1), at(t0, b - 0.015, z1)], -nn, "rubber", "cloth")
        for q in (1, -1):
            oriented(g, [at(t0, -0.52, -0.62), at(t1, -0.52, -0.62), at(t1, -0.52, 0.62), at(t0, -0.52, 0.62)], nn * q, "rubber", "cloth")
    for t, r in ((0.5, 0.27), (L - 0.3, 0.3)):
        c = at(t, -0.26)
        with polygonal():
            lathe(g, c, [(0.0, -0.7), (r - 0.015, -0.7), (r - 0.015, -0.66), (r, -0.66), (r, 0.66), (r - 0.015, 0.66), (r - 0.015, 0.7), (0.0, 0.7)], "steel_dark", "metal", sides=14, axis=(0, 0, 1), crease=40, colors=["steel_dark"] * 3 + ["rubber"] + ["steel_dark"] * 3)
            lathe(g, c, [(0.0, -0.95), (0.06, -0.95), (0.06, 0.95), (0.0, 0.95)], "steel", "metal", sides=8, axis=(0, 0, 1), crease=30)
        for s in (-1, 1):
            bbox(g, c + v3(0, 0, s * 0.84), (0.3, 0.24, 0.16), "steel_ship_dk", "cloth", 0.03)
    # gravel on it, as far as one sees in
    first = len(g.mats["stone"]["pos"]) if "stone" in g.mats else 0
    rows = []
    for i in range(41):
        t = 0.9 + 11.6 * i / 34 if i < 35 else 12.5 + (L - 13.2) * (i - 34) / 6
        w = 0.42 + 0.1 * lump(t * 2.7, 4.0, 1.0)
        hh = [0.0] + [(0.13 + 0.11 * lump(t * 1.9, j * 0.7, 3.0)) * (1 - 0.62 * abs(j - 3) / 3 * abs(j - 3) / 3) * (1 + 0.28 * grain((i, j, 1))) for j in range(1, 6)] + [0.0]
        rows.append([at(t, 0.04 + hh[j], -w + 2 * w * j / 6) for j in range(7)])
    loft(g, rows, BARE["stone"], "stone", smooth=True, close=False, crease=85, flip=not S._faces_up(rows))
    d = g.mats["stone"]
    for k in range(first, len(d["pos"])):
        f = 0.82 + 0.18 * grain(d["pos"][k])
        d["jnt"][k] = tint(f, f * 0.98, f * 0.93)
    pebbles(g, rng, [tuple(at(rng.uniform(2.6, 11.4), 0.13, rng.uniform(-0.36, 0.36))) for _ in range(34)], 0.05, 0.11)
    # the hood from t = 11 on: half rounds of corrugated iron on hoops
    t0, t1 = 11.2, L + 0.1
    R_ = HW + 0.16
    arc = [(math.cos(a) * R_, math.sin(a) * R_ * 0.98) for a in np.linspace(0, math.pi, 9 if glb.FAR < far.FLAT else 5)]
    n_ = 9 if glb.FAR < far.FLAT else 1
    for k in range(n_):
        a, b = t0 + (t1 - t0) * k / n_, t0 + (t1 - t0) * (k + 1) / n_
        lift = 0.012 * (k % 2)
        col, f = rng.choice(("asbestos", "asbestos", "asbestos_dark")), rng.uniform(0.75, 1.0)
        with dyed(g, f):
            for q, e in ((1, 0.0), (-1, -0.02)):
                nr = lambda x, y: normalize(v3(0, 0, x) + nn * y) * q
                for (x0, y0), (x1, y1) in zip(arc, arc[1:]):
                    oriented(g, [at(a, y0 * (1 + e) + lift - 0.1, x0 * (1 + e)), at(b, y0 * (1 + e) + lift - 0.1, x0 * (1 + e)), at(b, y1 * (1 + e) + lift - 0.1, x1 * (1 + e)), at(a, y1 * (1 + e) + lift - 0.1, x1 * (1 + e))],
                             nr((x0 + x1) / 2, (y0 + y1) / 2), col, "metal", normals=[nr(x0, y0), nr(x0, y0), nr(x1, y1), nr(x1, y1)])
        if glb.FAR < 0.05:
            pts = [at(a, y * 1.02 - 0.1, x * 1.02) for x, y in arc]
            for p_, q_ in zip(pts, pts[1:]):
                beam(g, p_, q_, 0.06, 0.03, "steel_ship_dk", "cloth", up=u, bevel=0, faces="xXzZ")
    top = lambda uu, vv: at(t0 + 0.05 + uu, math.sqrt(max(R_ ** 2 - (vv - 0.62) ** 2, 0.0)) * 0.98 - 0.09, vv - 0.62)
    snow_sheet(g, top, t1 - t0 - 0.1, 1.24, 0.2, 0.05, "lrtb", 8.8, 1.7, 0.4, sag=0.02)
    # snow blown over the open part of the belt's edge, the walk, its rail
    zw = HW + 0.5
    n_ = 26 if not glb.FAR else 1
    for k in range(n_):
        a, b = 1.2 + (L - 1.8) * k / n_, 1.2 + (L - 1.8) * (k + 1) / n_
        with dyed(g, rng.uniform(0.65, 1.0)):
            c = (at(a, -0.36, zw) + at(b, -0.36, zw)) / 2
            qbox(g, c, (b - a - 0.03, 0.045, 0.62), "wood_dark", "cloth", "xXyYzZ", rot=np.column_stack([u, nn, v3(0, 0, 1)]))
    for k in range(0, m + 1, 2):
        t = 0.6 + (L - 1.0) * k / m
        beam(g, at(t, -0.42, HW), at(t, -0.42, zw + 0.34), 0.06, 0.08, C, "cloth", up=nn, bevel=0, faces="xXzZy")
        if glb.FAR < far.FLAT:
            beam(g, at(t, -D_ + 0.05, HW + 0.02), at(t, -0.45, zw + 0.2), 0.045, 0.045, C, "cloth", up=u, bevel=0, faces="xXzZ")
    S.rails(g, [at(1.2, -0.34, zw + 0.3), at(L - 0.6, -0.34, zw + 0.3)], 1.0, 2.3, "enamel_yellow", 1, 0.024)
    # trestles
    xs = (-8.3, -2.3, 3.7, 9.7)
    boxes = []
    for i, x in enumerate(xs):
        t = (x - A[0]) / u[0]
        yb = at(t, -D_)[1] - 0.05
        w = 0.9 + 0.09 * yb
        for s in (-1, 1):
            foot, head = v3(x, 0.0, s * w), v3(x, yb, s * HW)
            for dx in (-0.22, 0.22):
                a, b = foot + v3(dx * (1 + yb * 0.16), 0.3, 0), head + v3(dx, 0, 0)
                beam(g, a, b, 0.16, 0.16, "wood_dark", "cloth", up=(0, 0, 1), bevel=0, faces="xXzZ")
            bbox(g, foot + v3(0, 0.17, 0), (1.05 + yb * 0.07, 0.42, 0.5), "concrete", "stone", 0.04, "xXYzZ")
            snow_cap(g, foot + v3(0, 0.38, s * 0.08), 0.95 + yb * 0.07, 0.42, 0.13, i + s * 0.5, 7)
        n = max(1, int(round(yb / 2.4)))
        for k in range(n):
            ya, yc = 0.35 + (yb - 0.45) * k / n, 0.35 + (yb - 0.45) * (k + 1) / n
            wa, wc = w + (HW - w) * ya / yb, w + (HW - w) * yc / yb
            for dx in (-0.3, 0.3):
                beam(g, (x + dx, ya, -wa), (x + dx, yc, wc), 0.05, 0.14, "wood_dark", "cloth", up=(1, 0, 0), bevel=0, faces="xXzZ")
                beam(g, (x + dx * 1.2, ya, wa), (x + dx * 1.2, yc, -wc), 0.05, 0.14, "wood_dark", "cloth", up=(1, 0, 0), bevel=0, faces="xXzZ")
            beam(g, (x, yc, -wc - 0.2), (x, yc, wc + 0.2), 0.62, 0.14, "wood_dark_x", "cloth", up=UP, bevel=0, faces="xXzZyY")
        if i < 2:
            boxes.append(((x, min(yb, 2.4) / 2, 0), (1.1, min(yb, 2.4), 2 * w + 0.4)))
        else:                                                                                  # (one can walk between the legs of the high ones)
            boxes += [((x, 1.2, s * (w - 0.1)), (1.2, 2.4, 0.5)) for s in (-1, 1)]
    # the tail: a feed hopper with gravel, the motor at the head
    c = at(1.6, 0.0)
    h0, h1 = c[1] + 0.12, 2.15
    hop = [(1.05, 1.0), (0.42, 0.42)]
    for (sx, sz) in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        for q in (1, -1):
            o = 0.015 * q
            a = [(sx * hop[0][0] if sx else e * hop[0][0], h1, sz * hop[0][1] if sz else e * hop[0][1]) for e in (-1, 1)]
            b = [(sx * hop[1][0] if sx else e * hop[1][0], h0, sz * hop[1][1] if sz else e * hop[1][1]) for e in (1, -1)]
            oriented(g, [v3(c[0], 0, 0) + v3(*p_) + v3(sx * o, 0, sz * o) for p_ in a + b], v3(sx, -0.6, sz) * q, "rust", "metal")
    for sx in (-1, 1):
        for sz in (-1, 1):
            beam(g, (c[0] + sx * 1.05, 0.0, sz * 1.0), (c[0] + sx * 1.05, h1 + 0.04, sz * 1.0), 0.1, 0.1, C, "cloth", up=(0, 0, 1), bevel=0)
    for s in (-1, 1):
        beam(g, (c[0] - 1.1, h1, s * 1.02), (c[0] + 1.1, h1, s * 1.02), 0.08, 0.12, C, "cloth", up=UP, bevel=0)
        beam(g, (c[0] + s * 1.07, h1, -1.0), (c[0] + s * 1.07, h1, 1.0), 0.08, 0.12, C, "cloth", up=UP, bevel=0)
    heap(g, rng, (c[0], h1 - 0.3, 0), 0.8, 0.76, 0.6, rings=4, segs=12, seed=2.0, col=BARE["stone"])
    pebbles(g, rng, [(c[0] + rng.uniform(-0.5, 0.5), h1 - 0.05, rng.uniform(-0.5, 0.5)) for _ in range(9)] + [(rng.uniform(-13.6, -10.2), 0.0, rng.uniform(-1.6, 1.6)) for _ in range(12)], 0.06, 0.13)
    c = at(L - 1.6, -0.45, -HW - 0.45)
    bbox(g, c, (0.9, 0.08, 0.8), "steel_ship_dk", "cloth", 0.015, rot=np.column_stack([u, nn, v3(0, 0, 1)]))
    lathe(g, c + nn * 0.33, [(0.0, -0.36), (0.24, -0.36), (0.27, -0.3), (0.27, 0.24), (0.2, 0.3), (0.0, 0.32)], "enamel_green", "metal", sides=12, axis=(0, 0, 1), crease=35)
    boxes.append(((at(1.6)[0], 1.1, 0), (2.3, 2.2, 2.1)))
    save("conveyor", g, *boxes, shade=dict(voxel=0.12, reach=1.6, floor=0.42, strength=0.9, mottle=0.1))


@tessellation(0.2, 12)
def gravel_heap():
    """A heap of gravel as the belt left it; on its weather side (-x, -z) the snow lies."""
    rng = random.Random(3111)
    g = Geo()
    side = lambda a: math.cos(a - math.radians(-128))                                        # 1: right in the weather
    heap(g, rng, (0, 0, 0), 4.5, 4.4, 3.4, rings=11, segs=30, seed=6.0, rough=0.09, bare=lambda a, t: side(a) + 0.35 * math.sin(a * 5 + t * 7) < 0.25)
    # tongues of snow in the lee
    rows = []
    for i in range(8):
        t = i / 7
        row = []
        for j in range(9):
            a = math.radians(-128) + (j / 8 - 0.5) * 2.1 * (1 - 0.55 * t)
            r = (1 - t * 0.9)
            y = 3.4 * (t * 0.9) ** 1.25
            e = math.sin(math.pi * j / 8) * math.sin(math.pi * min(1.0, (i + 0.35) / 4) / 2) * (1 if i < 7 else 0.1)
            q = 1 + 0.112 * (lump(math.cos(a) * 2.6, math.sin(a) * 2.6 + t * 1.08, 6.0) - 0.5) * 1.3
            row.append(v3(math.cos(a) * 4.5 * r * q, y + (0.3 * (0.6 + 0.7 * lump(j * 0.9, i * 0.8, 2.0))) * e - 0.04, math.sin(a) * 4.4 * r * q))
        rows.append(row)
    loft(g, rows, "snow", "stone", smooth=True, close=False, crease=85, flip=not S._faces_up(rows))
    spots = []
    for _ in range(46):
        a = rng.uniform(0, 2 * math.pi)
        if side(a) > 0.55:
            continue
        t = rng.choice((-0.06, -0.02, 0.02, 0.05, rng.uniform(0.1, 0.8)))
        spots.append((math.cos(a) * 4.5 * (1 - t), 3.4 * max(t, 0) ** 1.25, math.sin(a) * 4.4 * (1 - t)))
    pebbles(g, rng, spots, 0.08, 0.2)
    save("gravel_heap", g, ((0, 1.0, 0), (6.0, 2.0, 6.0)), shade=dict(voxel=0.16, reach=1.6, floor=0.5, strength=0.8, mottle=0.16))


@tessellation(0.06, 14)
def mine_cart():
    """A tipping wagon of the gravel works on its two axles, heaped with gravel: a riveted V-shaped skip that hangs in cradles, a
    frame with buffers, a brake."""
    rng = random.Random(3112)
    g = Geo()
    SK, FR = "rust_light", "steel_ship_dk"
    # frame along x, wheels for a narrow track
    for s in (-1, 1):
        beam(g, (-0.92, 0.42, s * 0.3), (0.92, 0.42, s * 0.3), 0.07, 0.13, FR, "cloth", up=UP, bevel=0)
        for x in (-0.42, 0.42):
            lathe(g, (x, 0.21, s * 0.36), [(0.0, -0.035), (0.19, -0.035), (0.21, -0.02), (0.21, 0.03), (0.245, 0.034), (0.245, 0.05), (0.0, 0.05)] if s < 0 else [(0.0, -0.05), (0.245, -0.05), (0.245, -0.034), (0.21, -0.03), (0.21, 0.02), (0.19, 0.035), (0.0, 0.035)],
                  "iron", "metal", sides=14, axis=(0, 0, 1), crease=35)
            lathe(g, (x, 0.21, s * 0.41), [(0.0, 0.0), (0.07, 0.0), (0.06, 0.05), (0.0, 0.06)], "steel_dark", "metal", sides=8, axis=(0, 0, s))
            qbox(g, (x, 0.3, s * 0.3), (0.2, 0.16, 0.1), FR, "cloth", "xXzZy")
    for x in (-0.42, 0.42):
        rod(g, (x, 0.21, -0.36), (x, 0.21, 0.36), 0.035, "steel_dark", "metal", sides=6)
    for s in (-1, 1):
        qbox(g, (s * 0.93, 0.42, 0), (0.07, 0.15, 0.78), FR, "cloth")
        lathe(g, (s * 0.96, 0.42, 0), [(0.05, 0.0), (0.05, 0.1), (0.13, 0.11), (0.13, 0.14), (0.0, 0.16)], "iron", "metal", sides=10, axis=(s, 0, 0))
        # cradle: a curved iron at each end of the skip
        with frame(g, (s * 0.72, 0, 0), (0, 0, -1) if s > 0 else (0, 0, 1), (s, 0, 0)):
            pts = [(-0.34, 0.5), (0.34, 0.5), (0.2, 0.78), (-0.2, 0.78)]
            for e in (1, -1):
                oriented(g, [(a, b, 0.03 * e) for a, b in pts], (0, 0, e), FR, "cloth")
            for q in (-1, 1):
                oriented(g, [(q * 0.34, 0.5, 0.03), (q * 0.34, 0.5, -0.03), (q * 0.2, 0.78, -0.03), (q * 0.2, 0.78, 0.03)], (q, 0.5, 0), FR, "cloth")
        lathe(g, (s * 0.74, 0.86, 0), [(0.0, 0.0), (0.09, 0.0), (0.09, 0.1), (0.0, 0.12)], "steel_dark", "metal", sides=10, axis=(s, 0, 0))
    # the skip: a V with a rounded bottom, double walls so that one can look in
    sec = [(-0.64, 1.28), (-0.6, 1.1), (-0.3, 0.66), (-0.14, 0.56), (0.14, 0.56), (0.3, 0.66), (0.6, 1.1), (0.64, 1.28)]
    LX = 0.7
    first = len(g.mats["metal"]["pos"])
    for q, e in ((1, 0.0), (-1, 0.022)):
        for (z0, y0), (z1, y1) in zip(sec, sec[1:]):
            m = v3(0, (y0 + y1) / 2 - 1.05, (z0 + z1) / 2)
            c = [(z0 * (1 - e * 1.5), y0 + e), (z1 * (1 - e * 1.5), y1 + e)]
            oriented(g, [(-LX, c[0][1], c[0][0]), (LX, c[0][1], c[0][0]), (LX, c[1][1], c[1][0]), (-LX, c[1][1], c[1][0])], m * q, SK, "metal")
        for s in (-1, 1):
            x = s * (LX - e)
            for (a, b), (c, d) in zip(sec, sec[1:]):
                oriented(g, [(x, 1.28, 0), (x, b, a), (x, d, c)], (s * q, 0, 0), SK, "metal")
    for s in (-1, 1):                                                                        # rim, stiffeners, rivets
        beam(g, (-LX - 0.03, 1.27, s * 0.65), (LX + 0.03, 1.27, s * 0.65), 0.05, 0.05, SK, "metal", up=UP, bevel=0)
        beam(g, (s * (LX + 0.01), 1.27, -0.65), (s * (LX + 0.01), 1.27, 0.65), 0.05, 0.05, SK, "metal", up=UP, bevel=0)
        for x in (-0.35, 0.0, 0.35):
            a, b = v3(x, 1.12, s * 0.615), v3(x, 0.68, s * 0.32)
            beam(g, a, b, 0.05, 0.025, SK, "metal", up=(0, 0.4, s), bevel=0)
        rivets(g, [v3(x, 1.18, s * 0.625) for x in np.linspace(-0.62, 0.62, 9)], (0, 0, s), "steel_dark", 0.018, "cloth")
        rivets(g, [(s * (LX + 0.002), 1.16 - 0.5 * k / 4, q * (0.5 - 0.3 * k / 4)) for k in range(5) for q in (-1, 1)], (s, 0, 0), "steel_dark", 0.018, "cloth")
    f0 = len(g.mats["metal"]["pos"])
    for k in range(first, f0):                                                               # paint scraped off towards the rim
        q = g.mats["metal"]["pos"][k]
        f = 0.6 + 0.4 * lump(q[0] * 4, q[1] * 5 + q[2] * 3, 1.0)
        g.mats["metal"]["jnt"][k] = tint(f, f * 0.95, f * 0.9)
    # the load
    rows = []
    for i in range(9):
        x = -LX + 0.03 + (2 * LX - 0.06) * i / 8
        k = math.sin(math.pi * (i + 0.3) / 8.6)
        rows.append([v3(x, 1.2 + (0.27 * k * (1 - (2 * j / 8 - 1) ** 2) if 0 < j < 8 else 0.0) * (0.75 + 0.5 * lump(i * 0.9, j * 0.9, 5.0)), -0.6 + 1.2 * j / 8) for j in range(9)])
    first = len(g.mats["stone"]["pos"]) if "stone" in g.mats else 0
    loft(g, rows, BARE["stone"], "stone", smooth=True, close=False, crease=85, flip=not S._faces_up(rows))
    d = g.mats["stone"]
    for k in range(first, len(d["pos"])):
        q = d["pos"][k]
        f = 0.42 + 0.42 * lump(q[0] * 9.0, q[2] * 9.0, 2.0)
        d["jnt"][k] = tint(f, f * 0.98, f * 0.93)
    top = lambda x, z: 1.17 + 0.27 * max(0.0, 1 - (z / 0.6) ** 2) * math.sin(math.pi * (x / (2 * LX) + 0.5))
    spots = []
    for _ in range(34):
        x, z = rng.uniform(-0.6, 0.6), rng.uniform(-0.52, 0.52)
        spots.append((x, top(x, z), z))
    pebbles(g, rng, spots, 0.045, 0.1)
    snow_bar(g, (-0.55, 1.3, -0.62), (0.3, 1.3, -0.62), 0.12, 0.07, 1.0, 0.4)
    # the brake
    beam(g, (0.86, 0.5, 0.36), (0.98, 1.12, 0.42), 0.035, 0.035, "steel_dark", "metal", up=(0, 0, 1), bevel=0)
    lathe(g, (0.985, 1.14, 0.42), [(0.0, -0.05), (0.03, 0.0), (0.0, 0.06)], "black", "cloth", sides=6)
    save("mine_cart", g, ((0, 0.7, 0), (2.0, 1.4, 1.3)), shade=dict(voxel=0.05, reach=0.7, floor=0.42, strength=0.9, mottle=0.12))


# ---------------------------------------------------------------------------
# timber
# ---------------------------------------------------------------------------

def trunk(g, rng, a, b, r0, r1, col="wood_tar_x", end="log_end", sides=10, segs=4, bow=0.03, tone=(1.0, 1.0, 1.0), knots=0, ends=(True, True), rough=0.05, bark=0.02):   # (bark = 0: no rim)
    """A felled log from a to b: a little crooked, thinner towards b, its sawn ends pale with a dark heart and a rim of bark."""
    a, b = v3(a), v3(b)
    L = float(np.linalg.norm(b - a))
    d = (b - a) / L
    u = normalize(np.cross(UP, d)) if abs(d[1]) < 0.9 else v3(1, 0, 0)
    w = np.cross(d, u)
    ph, sd = rng.uniform(0, 6.28), rng.uniform(0, 9)
    if glb.FAR:
        sides, segs = (6, 1) if glb.FAR < far.FLAT else (4, 1)
    rows = []
    for i in range(segs + 1):
        t = i / segs
        c = a + d * L * t + (u * math.cos(ph) + w * math.sin(ph)) * bow * L * 0.12 * math.sin(math.pi * t) * 1.6
        r = r0 + (r1 - r0) * t
        rows.append([c + (u * math.cos(2 * math.pi * k / sides) + w * math.sin(2 * math.pi * k / sides)) * r * (1 + rough * (2 * lump(math.cos(6.283 * k / sides) * 2.2 + sd, math.sin(6.283 * k / sides) * 2.2 + t * 4.0, sd) - 1)) for k in range(sides)])
    with dyed(g, *tone):
        loft(g, rows, col, "cloth", smooth=True, crease=80)
        for row, s, on in ((rows[0], -1, ends[0]), (rows[-1], 1, ends[1])):
            if not on:
                continue
            c = sum(row) / sides
            if glb.FAR:
                oriented(g, row, d * s, end, "cloth")
                continue
            ring = [c + (p_ - c) * (1 - bark / max(r0, 0.05)) for p_ in row] if bark else row
            heart = [c + (p_ - c) * 0.36 + d * s * 0.004 for p_ in row]
            for k in range(sides):
                j = (k + 1) % sides
                if bark:
                    oriented(g, [row[k], row[j], ring[j], ring[k]], d * s, "bark", "cloth")
                oriented(g, [ring[k], ring[j], heart[j], heart[k]], d * s, end, "cloth")
            with dyed(g, 0.7, 0.62, 0.52):
                oriented(g, heart, d * s, end, "cloth")
    for k in range(knots):                                                                 # stumps of sawn branches
        t, an = rng.uniform(0.15, 0.9), rng.uniform(0, 6.28)
        q = u * math.cos(an) + w * math.sin(an)
        r = r0 + (r1 - r0) * t
        if glb.FAR:
            continue
        with dyed(g, *tone):
            with dyed(g, 0.7):
                log_stub(g, a + d * L * t + q * r * 0.8, normalize(q + d * 0.35), 0.09 + 0.1 * r, r * rng.uniform(0.18, 0.28), col, 5)
    return rows


def woody(rng):
    """Colour and stain of a log: with its bark, partly or wholly peeled, fresh or grey from the weather."""
    k = rng.random()
    if k < 0.45:
        f = rng.uniform(0.75, 1.0)
        return "wood_tar_x", (f, f * 0.94, f * 0.88)
    if k < 0.65:
        f = rng.uniform(0.8, 1.0)
        return "wood_dark_x", (f, f * 0.97, f * 0.95)
    f = rng.uniform(0.62, 0.95)
    return ("wood_deck_x", (f, f * 0.95, f * 0.88)) if k < 0.85 else ("wood_new_x", (f, f * 0.93, f * 0.85))


@tessellation(0.12, 12)
def log_stack():
    """Twenty pine logs, some peeled, some in their bark, stacked between stakes on two sleepers; snow on the ones that see the sky."""
    rng = random.Random(3113)
    g = Geo()
    L, r = 8.0, 0.215
    for x in (-2.7, 2.7):
        with dyed(g, rng.uniform(0.7, 0.9)):
            bbox(g, (x, 0.08, 0), (0.24, 0.16, 2.9), "wood_tar", "cloth", 0.02, "xXYzZ")
    y0 = 0.16
    for i, n in enumerate((6, 5, 4, 3, 2)):
        for k in range(n):
            z = (k - (n - 1) / 2) * 2 * r * 1.005 + rng.uniform(-0.01, 0.01)
            y = y0 + r + i * r * 1.74
            q = r * rng.uniform(0.92, 1.0)
            x = rng.uniform(-0.16, 0.16)
            col, tone = woody(rng)
            flip = rng.random() < 0.5
            a, b = (-L / 2 + x, y, z), (L / 2 + x, y, z)
            trunk(g, rng, *((b, a) if flip else (a, b)), q, q * 0.88, col, tone=tone, segs=2, bow=0.015, sides=8, bark=0.0)
            top = i == 4 or k in (0, n - 1)
            if top:
                e = (0.0 if i == 4 else (0.09 if k else -0.09))
                seed = i * 1.7 + k * 0.9
                m = 2 if i < 4 else 1
                for j in range(m):                                                           # broken here and there
                    x0, x1 = -L / 2 + 0.15 + (L - 0.3) * j / m + rng.uniform(0, 0.5), -L / 2 + 0.15 + (L - 0.3) * (j + 1) / m - rng.uniform(0.0, 0.5)
                    snow_bar(g, (x0 + x, y + q * 0.9, z + e), (x1 + x, y + q * 0.86, z + e), 0.34 if i == 4 else 0.24, 0.2 if i == 4 else 0.12, seed + j, 1.3)
    for x in (-2.5, 2.5):                                                                     # stakes and the wire that ties them
        for s in (-1, 1):
            rod(g, (x, 0.0, s * 1.42), (x + rng.uniform(-0.04, 0.04), 2.35 - rng.uniform(0, 0.15), s * 1.36), 0.055, "wood_dark", "cloth", sides=7, caps=True, r1=0.045)
        rod(g, (x, 2.12, -1.38), (x, 2.08, 1.38), 0.012, "iron", "metal", sides=3)
    pebbles(g, rng, [(rng.uniform(-3.8, 3.8), 0.0, rng.choice((-1, 1)) * rng.uniform(1.4, 1.75)) for _ in range(10)], 0.04, 0.09, "bark", "cloth", False)
    drift(g, (3.8, 0, -1.3), (-3.8, 0, -1.3), (0, 0, -1), 0.4, 0.8, 2.2, 1.1)
    save("log_stack", g, ((0, 1.1, 0), (8.0, 2.2, 2.7)), shade=dict(voxel=0.08, reach=1.0, floor=0.38, strength=1.0, mottle=0.1))


@tessellation(0.1, 14)
def log():
    """A single trunk in its bark, 8 m along x, sawn off at both ends. Origin in its axis: it rolls. Its mesh lies in a node 1 m below,
    or the game's shader would drift snow all over its lower half."""
    rng = random.Random(3114)
    low = v3(0, -1.0, 0)
    g = P.local_geo(low)
    trunk(g, rng, (-4.0, 0, 0), (4.0, 0, 0), 0.265, 0.235, "wood_tar_x", tone=(0.95, 0.88, 0.8), sides=12, segs=8, bow=0.0, rough=0.07, bark=0.028)
    m = g.mats["cloth"]                                                                       # strips where the bark has come off
    for k in range(len(m["pos"])):
        x, y, z = m["pos"][k]
        if m["uv"][k] == glb.pal_uv("wood_tar_x"):
            f = 0.72 + 0.28 * lump(x * 2.0, math.atan2(y - 1.0, z) * 2.2, 4.0)
            m["jnt"][k] = tint(f, f * 0.92, f * 0.84)
    save("log", [("mesh", g, low, [])], shade=dict(voxel=0.05, reach=0.4, floor=0.6, strength=0.6, mottle=0.14))


def board_pile(g, rng, c, L, W, H, t=0.055, gap=0.032, bw=0.26, spacers=4, col="wood_new_x", lo=0.6, hi=1.0, bare=False, snow=0.0, yaw=0.0):
    """Sawn boards along x, stacked in layers with laths between them; bare: under a roof (its top layer keeps no snow)."""
    g.push(rot_y(yaw), v3(c))
    n, m = max(1, int(round(H / (t + gap)))), max(1, int(round(W / bw)))
    bw = W / m
    if glb.FAR:
        with dyed(g, (lo + hi) / 2 * 0.9):
            qbox(g, (0, H / 2, 0), (L, H, W), col, "cloth", "xXzZY")
        g.pop()
        return
    qbox(g, (0, H / 2, 0), (L - 0.24, H - 0.06, W - 0.1), "soot", "cloth", "xXzZ")
    for i in range(n):
        y = i * (t + gap) + gap
        for x in np.linspace(-L / 2 + 0.25, L / 2 - 0.25, spacers):                             # the laths
            with dyed(g, rng.uniform(0.5, 0.8)):
                qbox(g, (x, y - gap / 2, 0), (0.06, gap, W + 0.02), col.removesuffix("_x"), "cloth", "xXzZ")
        for k in range(m):
            z = -W / 2 + (k + 0.5) * bw
            e0, e1 = rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05)
            face = "xX" + ("z" if k == 0 else "") + ("Z" if k == m - 1 else "") + ("Y" if i == n - 1 else "")
            f = aged(rng, lo, hi, 0.4)
            with dyed(g, *f):
                qbox(g, ((e0 + e1) / 2, y + t / 2, z), (L + e1 - e0, t, bw - 0.012), col, "cloth", face.replace("Y", "") if bare else face)
                if bare and i == n - 1:
                    qbox(g, ((e0 + e1) / 2, y + t / 2, z), (L + e1 - e0, t, bw - 0.012), BARE["wood_new"], "cloth", "Y")
    if snow:
        top = n * (t + gap)
        at = lambda u, v: v3(-L / 2 + u, top, -W / 2 + v)
        snow_sheet(g, at, L, W, snow, 0.04, "lrtb", rng.uniform(0, 9), 1.0, 0.7, sag=0.02)
    g.pop()


@tessellation(0.1, 10)
def board_stack():
    """Sawn boards drying in the air: layers with laths between them on two bearers, a cushion of snow on top."""
    rng = random.Random(3115)
    g = Geo()
    for x in (-1.7, 0.0, 1.7):
        with dyed(g, 0.8):
            qbox(g, (x, 0.07, 0), (0.18, 0.14, 1.6), "wood_tar", "cloth", "xXzZY")
    board_pile(g, rng, (0, 0.12, 0), 4.95, 1.45, 1.22, snow=0.24)
    for k, (z, a) in enumerate(((0.86, 0.36), (0.9, 0.3))):                                      # two boards leaning against it
        with dyed(g, *aged(rng, 0.7, 1.0)):
            beam(g, (0.9 + k * 0.34, 0.0, z + a), (1.0 + k * 0.3, 1.36, z - 0.09), 0.24, 0.045, "wood_new", "cloth", up=(0, 0, 1), bevel=0)
    drift(g, (2.4, 0, -0.75), (-2.4, 0, -0.75), (0, 0, -1), 0.3, 0.6, 3.0, 0.8, 0.8)
    save("board_stack", g, ((0, 0.72, 0), (5.0, 1.45, 1.5)), shade=dict(voxel=0.06, reach=0.8, floor=0.42, strength=0.95, mottle=0.1))


@tessellation(0.1, 10)
def woodpile():
    """Firewood stacked between two posts under a little shingled roof."""
    rng = random.Random(3116)
    g = Geo()
    X = 1.42
    for s in (-1, 1):
        for z in (-1, 1):
            beam(g, (s * X, 0.0, z * 0.34), (s * X, 1.62 if z > 0 else 1.46, z * 0.34), 0.12, 0.12, "wood_dark", "cloth", up=(0, 0, 1), bevel=0)
        beam(g, (s * X, 1.62, 0.42), (s * X, 1.42, -0.46), 0.1, 0.12, "wood_dark_x", "cloth", up=UP, bevel=0)
        beam(g, (s * X, 0.25, 0.34), (s * X, 1.3, -0.34), 0.05, 0.1, "wood_dark", "cloth", up=(1, 0, 0), bevel=0)
    for z in (-0.25, 0.25):
        qbox(g, (0, 0.09, z), (2.8, 0.1, 0.1), "wood_tar_x", "cloth", "zZyxX")
    with frame(g, (0, 0, -0.32), (1, 0, 0), (0, 0, 1)):
        firewood(g, rng, -X + 0.07, X - 0.07, 0.13, 1.3, 0.3, 0.36, 0.092, snow=0.0, ends=False)
    with frame(g, (0, 0, 0.32), (-1, 0, 0), (0, 0, -1)):
        firewood(g, rng, -X + 0.07, X - 0.07, 0.13, 1.22, 0.3, 0.36, 0.13, snow=0.0, ends=False)
    q = [(-1.62, 1.76, 0.56), (1.62, 1.76, 0.56), (1.62, 1.47, -0.58), (-1.62, 1.47, -0.58)]
    for k in range(4):                                                                         # shingles in courses, boards below
        a, b = v3(q[3]) + (v3(q[0]) - v3(q[3])) * k / 4, v3(q[3]) + (v3(q[0]) - v3(q[3])) * (k + 1.12) / 4
        w = v3(3.24, 0, 0)
        up = normalize(v3(0, 1, -0.25))
        for j in range(2 if not glb.FAR else 1):
            m = 2 if not glb.FAR else 1
            with dyed(g, rng.uniform(0.7, 1.0)):
                oriented(g, [a + w * j / m + up * 0.035, a + w * (j + 1) / m + up * 0.035, b + w * (j + 1) / m, b + w * j / m], up, "shingle", "stone")
                oriented(g, [a + w * j / m, a + w * (j + 1) / m, a + w * (j + 1) / m + up * 0.035, a + w * j / m + up * 0.035], (0, 0, -1), "shingle", "stone")
    oriented(g, [v3(p_) - v3(0, 0.03, 0) for p_ in q], (0, -1, 0), "wood_dark_x", "cloth")
    qbox(g, (0, 1.735, 0.575), (3.26, 0.13, 0.035), "wood_dark_x", "cloth", "xXyYzZ")
    for s in (-1, 1):
        beam(g, (s * 1.625, 1.74, 0.56), (s * 1.625, 1.45, -0.58), 0.035, 0.12, "wood_dark", "cloth", up=UP, bevel=0)
    at, U, V = slope(v3(q[0]) + v3(0, 0.03, 0), v3(q[1]) + v3(0, 0.03, 0), v3(q[3]) - v3(q[0]))
    snow_sheet(g, at, U, V, 0.2, 0.06, "lrtb", 4.4, 0.8, 0.55, sag=0.03)
    icicles(g, rng, (-1.55, 1.44, -0.62), (1.55, 1.44, -0.62), 0.05, 0.25, 6.0, 2.0, 0.018)
    # the block with its axe
    lathe(g, (1.05, 0.0, 0.95), [(0.24, 0.0), (0.21, 0.08), (0.2, 0.42), (0.0, 0.42)], "wood_dark", "cloth", sides=10, crease=40, colors=["wood_dark", "wood_dark", "log_end"])
    beam(g, (1.05, 0.5, 0.95), (0.62, 0.86, 0.82), 0.032, 0.045, "wood", "cloth", up=UP, bevel=0)
    oriented_ = [(1.0, 0.36, 0.93), (1.1, 0.4, 0.97), (1.14, 0.56, 0.98), (1.02, 0.57, 0.945)]
    for e in (1, -1):
        oriented(g, [v3(a) + v3(-0.3, 0, 0.95) * 0.014 * e for a in oriented_], (-0.3 * e, 0, 0.95 * e), "steel", "metal")
    save("woodpile", g, ((0, 0.9, 0), (3.0, 1.8, 0.85)), shade=dict(voxel=0.05, reach=0.8, floor=0.4, strength=0.95, mottle=0.1))


@tessellation(0.1, 24)
def saw_shed():
    """An open sawmill: ten posts with braces under a wide shingled roof heavy with snow; along the middle the track with the log
    carriage, a trunk half sawn through, the great circular saw in its bench with belt and motor, boards, slabs, sawdust."""
    rng = random.Random(3117)
    g = Geo()
    X, Z, YE = 9.7, 4.6, 4.25
    xs = (-9.4, -4.7, 0.0, 4.7, 9.4)
    R = Roof(Z, YE, 0.5, 0.75, -X - 0.35, X + 0.35, 0.16)
    # --- the ground under the roof: trodden sawdust
    nx, nz = (12, 6) if not glb.FAR else (1, 1)
    P_ = lambda i, j: v3((-9.9 + 19.8 * i / nx) + 0.25 * math.sin(j * 2.1 + i), 0.03 + 0.05 * lump(i * 1.3, j * 1.7, 1.0) * (1 if 0 < i < nx and 0 < j < nz else -0.6), (-4.9 + 9.8 * j / nz) + 0.3 * math.sin(i * 1.7 + j))
    for i in range(nx):
        for j in range(nz):
            q = [P_(i, j), P_(i + 1, j), P_(i + 1, j + 1), P_(i, j + 1)]
            tone = [0.44 + 0.26 * lump(a[0] * 0.9, a[2] * 1.1, 3.0) + 0.12 * grain(a) + 0.24 * math.exp(-((a[0] - 1.6) / 3.0) ** 2 - ((a[2] - 1.8) / 2.2) ** 2) for a in q]
            toned(g, q, UP, BARE["straw"], "cloth", [(f * 0.92, f * 0.95, f * 0.98) for f in tone], normals=[UP] * 4)
    for a, b, o, sd in (((9.6, 0, 4.9), (-9.6, 0, 4.9), (0, 0, -1), 1.0), ((-9.6, 0, -4.9), (9.6, 0, -4.9), (0, 0, 1), 4.0), ((-9.9, 0, 4.6), (-9.9, 0, -4.6), (1, 0, 0), 7.0), ((9.9, 0, -4.6), (9.9, 0, 4.6), (-1, 0, 0), 9.0)):
        drift(g, v3(a) - v3(o) * 0.75, v3(b) - v3(o) * 0.75, o, 0.16, 1.7, sd, 1.6, 0.8)                     # the snow that blows in from the sides
        drift(g, v3(b) - v3(o) * 0.8, v3(a) - v3(o) * 0.8, -v3(o), 0.16, 0.9, sd, 1.9, 0.8)
    # --- posts, plates, trusses, roof
    for x in xs:
        for s in (-1, 1):
            z = s * (Z - 0.12)
            bbox(g, (x, 0.2, z), (0.55, 0.4, 0.55), "granite", "stone", 0.04, "xXYzZ")
            beam(g, (x, 0.4, z), (x, YE + 0.05, z), 0.28, 0.28, "wood_dark", "cloth", up=(0, 0, 1), bevel=0.02)
            for sx in (-1, 1):
                if abs(x + sx) < X:
                    beam(g, (x, YE - 1.25, z), (x + sx * 1.15, YE - 0.05, z), 0.15, 0.17, "wood_dark", "cloth", up=(0, 0, 1), bevel=0, faces="xXzZ")
            beam(g, (x, YE - 1.25, z), (x, YE + 0.12, z - s * 1.2), 0.15, 0.17, "wood_dark", "cloth", up=(1, 0, 0), bevel=0, faces="xXzZ")
        beam(g, (x, YE + 0.18, -Z - 0.3), (x, YE + 0.18, Z + 0.3), 0.24, 0.28, "wood_dark", "cloth", up=UP, bevel=0)
        beam(g, (x, YE + 0.3, 0), (x, R.top - 0.12, 0), 0.22, 0.22, "wood_dark", "cloth", up=(0, 0, 1), bevel=0, faces="xXzZ")
        for s in (-1, 1):
            beam(g, (x, YE + 0.45, 0), (x, R.under(2.5) - 0.14, s * 2.5), 0.15, 0.17, "wood_dark", "cloth", up=(1, 0, 0), bevel=0, faces="xXzZ")
            beam(g, (x, YE + 0.12, s * (Z + 0.35)), (x, R.top - 0.1, 0), 0.18, 0.2, "wood_dark", "cloth", up=(1, 0, 0), bevel=0, faces="xXzZ")
    for z, y in ((-Z + 0.12, YE - 0.02), (Z - 0.12, YE - 0.02), (0, R.top - 0.18), (-2.4, R.under(2.4) - 0.16), (2.4, R.under(2.4) - 0.16)):
        qbox(g, (0, y, z), (2 * X + 0.5, 0.24, 0.24), "wood_dark_x", "cloth", "zZyxX")
    g.push(rot_y(math.pi / 2), (0, 0, 0))
    R.build(g, rng, (-X, X), seed=8.3, teeth=15, snow=0.42, ice=0.8, kind=None, board="wood_dark", rafters=1.25, du=1.9, dv=1.15, over=0.18)
    g.pop()
    for s in (-1, 1):                                                                              # the gables boarded, open below
        with frame(g, (s * (X - 0.3), 0, s * Z), (0, 0, -s), (s, 0, 0)):
            boarded(g, rng, 0, 2 * Z, YE + 0.3, R.top, "wood_dark", (), 0.42, 0.05, [(R.m, 1.0, R.top + Z * R.m), (-R.m, 1.0, R.top - Z * R.m)])
        with frame(g, (s * (X - 0.36), 0, -s * Z), (0, 0, s), (-s, 0, 0)):
            wall(g, 0, 2 * Z, YE + 0.3, R.top, "wood_dark", (), "cloth", cut=[(R.m, 1.0, R.top + Z * R.m), (-R.m, 1.0, R.top - Z * R.m)])
    # --- the track and the carriage, the trunk on it half sawn
    zt = 0.35
    for z in (zt - 0.42, zt + 0.42):
        qbox(g, (-1.0, 0.24, z), (15.0, 0.12, 0.07), "iron", "metal", "zZ")
        qbox(g, (-1.0, 0.24, z), (15.0, 0.12, 0.07), BARE["iron"], "metal", "Y")
    for k in range(13 if glb.FAR < far.FLAT else 0):
        x = -8.2 + k * 1.2
        with dyed(g, rng.uniform(0.6, 0.9)):
            qbox(g, (x, 0.11, zt), (0.24, 0.16, 1.5), "wood_tar", "cloth", "xXzZ")
            qbox(g, (x, 0.11, zt), (0.24, 0.16, 1.5), BARE["dark"], "cloth", "Y")
    cx = -3.4
    for x in (cx - 2.3, cx, cx + 2.3):
        qbox(g, (x, 0.62, zt), (0.24, 0.2, 1.3), "wood", "cloth", "xXzZy")
        qbox(g, (x, 0.62, zt), (0.24, 0.2, 1.3), BARE["wood"], "cloth", "Y")
        for z in (zt - 0.42, zt + 0.42):
            lathe(g, (x, 0.42, z), [(0.0, -0.05), (0.14, -0.05), (0.14, 0.04), (0.17, 0.045), (0.17, 0.065), (0.0, 0.065)], "iron", "metal", sides=12, axis=(0, 0, 1), crease=30)
        beam(g, (x, 0.7, zt - 0.52), (x, 1.32, zt - 0.52), 0.1, 0.12, "steel_ship_dk", "cloth", up=(0, 0, 1), bevel=0)                 # dogs that hold the trunk
        beam(g, (x, 1.3, zt - 0.56), (x, 1.22, zt - 0.12), 0.05, 0.06, "iron", "metal", up=UP, bevel=0)
    for z in (zt - 0.36, zt + 0.36):
        qbox(g, (cx, 0.5, z), (5.6, 0.18, 0.12), "steel_red", "cloth", "xXyzZ")
        qbox(g, (cx, 0.5, z), (5.6, 0.18, 0.12), BARE["dark"], "cloth", "Y")
    first = len(g.mats["cloth"]["nrm"])
    trunk(g, rng, (cx - 3.2, 1.03, zt - 0.08), (cx + 3.2, 1.03, zt - 0.08), 0.34, 0.31, "wood_tar_x", tone=(0.95, 0.88, 0.8), sides=12, segs=4, bow=0.0)
    bared(g, "cloth", first, 0.22, (0, 0, 1))
    quad(g, [(cx + 0.4, 0.84, zt + 0.17), (cx + 3.22, 0.84, zt + 0.17), (cx + 3.22, 1.22, zt + 0.17), (cx + 0.4, 1.22, zt + 0.17)], "wood_new_x", "cloth")   # the sawn face
    # --- the saw: bench of heavy timber, blade, guard, shaft, belt, motor
    bx, bz = 1.4, zt + 0.2
    for sx in (-1, 1):
        for sz in (0.0, 1.15):
            beam(g, (bx + sx * 1.15, 0.0, bz + sz), (bx + sx * 1.15, 0.9, bz + sz), 0.2, 0.2, "wood_dark", "cloth", up=(0, 0, 1), bevel=0)
        beam(g, (bx + sx * 1.15, 0.35, bz), (bx + sx * 1.15, 0.35, bz + 1.15), 0.12, 0.16, "wood_dark", "cloth", up=UP, bevel=0)
    for z in (bz - 0.02, bz + 1.17):
        qbox(g, (bx, 0.82, z), (2.6, 0.22, 0.12), "wood_dark_x", "cloth", "xXyzZ")
    planks(g, rng, bx - 1.35, bx + 1.35, bz + 0.1, bz + 1.24, 0.96, BARE["wood_new"], 0.19, "x", 0.06, 0.6, 0.95)
    planks(g, rng, bx - 1.35, bx + 1.35, bz - 0.12, bz + 0.02, 0.96, BARE["wood_new"], 0.14, "x", 0.06, 0.6, 0.95)
    c = v3(bx - 0.2, 0.86, bz + 0.06)
    RB = 0.72
    n = 40 if not glb.FAR else 12
    for q in (1, -1):                                                                                # blade with its teeth
        for k in range(n):
            a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
            p0, p1 = (v3(math.cos(a), math.sin(a), 0) for a in (a0, a1))
            oriented(g, [c + v3(0, 0, q * 0.004), c + p0 * (RB - 0.07) + v3(0, 0, q * 0.004), c + p1 * (RB - 0.07) + v3(0, 0, q * 0.004)], (0, 0, q), "steel", "metal")
            oriented(g, [c + p0 * (RB - 0.07) + v3(0, 0, q * 0.004), c + p1 * (RB - 0.07) + v3(0, 0, q * 0.004), c + p0 * RB + p1 * 0.012 + v3(0, 0, q * 0.004)], (0, 0, q), "steel_edge", "metal")
    lathe(g, c, [(0.0, -0.05), (0.14, -0.05), (0.15, 0.0), (0.14, 0.05), (0.0, 0.05)], "steel_dark", "metal", sides=12, axis=(0, 0, 1), crease=40)
    spar(g, [c + v3(-0.95, 0.1, 0), c + v3(-0.8, 0.62, 0), c + v3(-0.35, 0.88, 0), c + v3(0.1, 0.9, 0)], 0.16, 0.05, "steel_red", "metal")                     # riving knife and guard
    beam(g, c + v3(-0.95, 0.1, 0), c + v3(-0.95, 0.1, 0.4), 0.06, 0.06, "steel_red", "metal", up=UP, bevel=0)
    rod(g, c, c + v3(0, 0, 1.75), 0.05, "steel", "metal", sides=8, caps=True)
    for r_, q in ((0.24, c + v3(0, 0, 1.62)), (0.42, c + v3(2.6, -0.3, 1.62))):
        lathe(g, q, [(0.0, -0.1), (r_, -0.1), (r_ + 0.012, 0.0), (r_, 0.1), (0.0, 0.1)], "iron", "metal", sides=18, axis=(0, 0, 1), crease=30)
    a, b = c + v3(0, 0, 1.62), c + v3(2.6, -0.3, 1.62)
    e = normalize(np.cross(b - a, (0, 0, 1)))
    for q in (-1, 1):
        beam(g, a + e * q * 0.25, b + e * q * 0.43, 0.15, 0.014, "leather", "cloth", up=e, bevel=0)
    mx = b + v3(0, 0, 0.62)
    lathe(g, mx, [(0.0, -0.44), (0.12, -0.44), (0.12, -0.3), (0.32, -0.28), (0.36, -0.22), (0.36, 0.34), (0.3, 0.4), (0.0, 0.42)], "enamel_green", "metal", sides=16, axis=(0, 0, 1), crease=35)
    qbox(g, mx - v3(0, 0.42, 0), (0.9, 0.16, 0.8), "enamel_dark", "metal", "xXzZ")
    qbox(g, mx - v3(0, 0.42, 0), (0.9, 0.16, 0.8), BARE["dark"], "metal", "Y")
    # --- sawdust, boards, slabs, trunks that wait, tools
    for q, rx, rz, h in ((c + v3(0.6, -c[1], 2.55), 1.7, 1.15, 0.85), (c + v3(-1.6, -c[1], 1.0), 0.8, 0.6, 0.3)):
        heap(g, rng, q, rx, rz, h, BARE["hay"], 7, 18, seed=q[0], rough=0.09, mat="cloth", y=0.5, blunt=0.3)
    board_pile(g, rng, (6.6, 0.05, -2.9), 4.2, 1.3, 1.2, bare=True)
    board_pile(g, rng, (6.9, 0.05, 2.6), 3.8, 1.1, 0.62, bare=True, yaw=0.04)
    for k in range(11):                                                                                # slabs with their bark, thrown in a heap
        a = v3(rng.uniform(-8.6, -7.4), 0.1 + 0.07 * (k // 3), -3.1 + rng.uniform(-0.6, 0.6))
        with dyed(g, *aged(rng, 0.6, 1.0)):
            d = v3(rng.uniform(2.6, 3.4), rng.uniform(-0.03, 0.05), rng.uniform(-0.4, 0.4))
            beam(g, a, a + d, 0.2, 0.05, "wood_tar_x", "cloth", up=(0, 1, 0.1), bevel=0, faces="xXyYz")
            beam(g, a + v3(0, 0.002, 0), a + d + v3(0, 0.002, 0), 0.2, 0.05, BARE["wood_new"] if k % 2 else BARE["dark"], "cloth", up=(0, 1, 0.1), bevel=0, faces="Z")
    for k, (y, z) in enumerate(((0.36, 2.2), (0.36, 2.86), (0.36, 3.5), (0.93, 2.54))):
        first = len(g.mats["cloth"]["nrm"])
        col, tone = woody(rng)
        trunk(g, rng, (-9.0 + 0.15 * k, y, z), (-3.4 + 0.1 * k, y, z), 0.33, 0.29, col, tone=tone, sides=10, segs=2, bow=0.01)
        bared(g, "cloth", first, 0.22, (0, 0, 1))
    for x in (-8.0, -4.6):
        qbox(g, (x, 0.05, 2.9), (0.2, 0.1, 2.2), "wood_tar", "cloth", "xXzZ")
    for x, z in ((-2.0, -4.36), (-1.8, -4.36)):                                                             # hooks for turning trunks, leaning on a post
        rod(g, (x, 0.0, -4.0), (x * 0.4 - 0.1, 1.7, z), 0.022, "wood", "cloth", sides=5)
    for x, y in ((-5.2, 3.3), (2.2, 3.3)):
        D.pendant(g, x, YE + 0.05, y, 0.6, x > 0)
    save("saw_shed", g, *[((x, 2.1, s * (Z - 0.12)), (0.5, 4.2, 0.5)) for x in xs for s in (-1, 1)], ((bx + 0.6, 0.6, bz + 0.9), (4.4, 1.2, 2.2)), ((cx, 0.7, zt), (6.4, 1.4, 1.2)), ((-6.2, 0.6, 2.85), (5.8, 1.2, 2.0)), ((6.6, 0.65, -2.9), (4.2, 1.3, 1.3)),
         ((6.9, 0.35, 2.6), (3.8, 0.7, 1.2)), shade=dict(voxel=0.12, reach=2.4, floor=0.45, strength=0.9, mottle=0.08))


# ---------------------------------------------------------------------------
# the camp
# ---------------------------------------------------------------------------

@tessellation(0.1, 12)
def barrack_hut():
    """A barrack of the labour camp: tarred boards on brick piers, six small barred windows, a door in the middle of the long side
    and one at the right end (+x), two steps to each, a felt roof under thin snow, the pipe of the one stove."""
    rng = random.Random(3118)
    g, dark = Geo(), (Geo(), Geo())
    X, Z, YF, YE = 8.0, 3.5, 0.46, 3.0
    BD, TB = "wood_tar", "wood_dark"
    R = Roof(Z, YE, 0.42, 0.42, -X - 0.4, X + 0.4, 0.1)
    slopes = [(R.m, 1.0, R.top + Z * R.m), (-R.m, 1.0, R.top - Z * R.m)]
    # piers, sill beams, the dark under the floor
    for x in np.linspace(-X + 0.25, X - 0.25, 7):
        for z in (-Z + 0.22, 0.0, Z - 0.22):
            if glb.FAR >= far.FLAT and abs(z) < 1:
                continue
            with dyed(g, rng.uniform(0.8, 1.0)):
                qbox(g, (x, YF / 2 - 0.05, z), (0.5, YF - 0.1, 0.42), "brick_dark", "stone", "xXzZ")
    qbox(g, (0, YF - 0.06, 0), (2 * X, 0.16, 2 * Z), TB + "_x", "cloth", "xXzZy")
    oriented(g, [(-X + 0.6, 0.0, 0.3), (X - 0.6, 0.0, 0.3), (X - 0.6, YF, 0.3), (-X + 0.6, YF, 0.3)], (0, 0, 1), "black", "cloth")
    oriented(g, [(-X + 0.6, 0.0, -0.3), (X - 0.6, 0.0, -0.3), (X - 0.6, YF, -0.3), (-X + 0.6, YF, -0.3)], (0, 0, -1), "black", "cloth")

    def bars(x, y, w, h):
        for k in range(4):
            qbox(g, (x - w / 2 + w * (k + 0.5) / 4, y + h / 2, 0.075), (0.03, h + 0.12, 0.03), "iron", "metal", "ZxX")
        for yy in (y + 0.02, y + h - 0.02):
            qbox(g, (x, yy, 0.095), (w + 0.16, 0.05, 0.014), "iron", "metal", "ZyYxX")

    def way_in(x):
        """A plank door with ledges, bolt and padlock, a board over it, two steps."""
        a, b, y = x - 0.5, x + 0.5, YF + 0.02
        for s in (-1, 1):
            qbox(g, (x + s * 0.57, y + 1.02, 0.04), (0.14, 2.1, 0.12), TB, "cloth", "ZxX")
        qbox(g, (x, y + 2.12, 0.05), (1.42, 0.14, 0.14), TB + "_x", "cloth", "ZxXyY")
        oriented(g, [(x - 0.85, y + 2.36, 0.0), (x + 0.85, y + 2.36, 0.0), (x + 0.85, y + 2.18, 0.5), (x - 0.85, y + 2.18, 0.5)], (0, 1, 0.3), "asphalt", "stone")
        oriented(g, [(x - 0.85, y + 2.33, 0.0), (x + 0.85, y + 2.33, 0.0), (x + 0.85, y + 2.15, 0.5), (x - 0.85, y + 2.15, 0.5)], (0, -1, 0), TB, "cloth")
        snow_bar(g, (x - 0.8, y + 2.28, 0.25), (x + 0.8, y + 2.28, 0.25), 0.46, 0.12, x, 0.5)
        if glb.FAR >= far.FLAT:
            quad(g, [(a, y, 0.07), (b, y, 0.07), (b, y + 2.04, 0.07), (a, y + 2.04, 0.07)], "wood_dark", "cloth")
        else:
            D.boards(g, x, y, 0.98, 2.04, "wood_dark", z=0.0, brace=1, n=5)
            qbox(g, (x + 0.2, y + 1.08, 0.06), (0.5, 0.06, 0.03), "iron", "metal", "ZyYxX")
            qbox(g, (x + 0.43, y + 0.98, 0.08), (0.08, 0.11, 0.035), "gold_dark", "metal", "ZyYxX")
        for k in range(2):
            h = YF - 0.03 - 0.2 * (k + 1)
            with dyed(g, rng.uniform(0.7, 0.95)):
                qbox(g, (x, h + 0.02, 0.24 + 0.3 * k), (1.3, 0.05, 0.31), "wood_dark_x", "cloth", "xXyYzZ")
            for s in (-1, 1):
                qbox(g, (x + s * 0.55, h / 2, 0.24 + 0.3 * k), (0.06, h, 0.24), "wood_dark", "cloth", "xXzZ")
    for fi, (o, r, n, w) in enumerate(P.faces(2 * X, 2 * Z)):
        with frame([g, dark[0], dark[1]], o, r, n):
            holes = []
            if fi == 0:
                way_in(X)
                wx = (2.6, 5.4, 10.6, 13.4)
            elif fi == 1:
                wx = (4.6, 11.4)
            else:
                wx = ()
            if fi == 2:
                way_in(Z)
            for x in wx:
                holes.append(small_window(g, dark, rng, x, 1.75, 0.8, 0.6, 0.12, 0.08, TB, "cloth", sash="wood_dark", sur=TB, sw=0.1, out=0.05, bars=1))
                if glb.FAR < far.FLAT:
                    bars(x, 1.75, 0.8, 0.6)
            boarded(g, rng, 0.0, w, YF - 0.02, R.top if fi > 1 else YE + 0.05, BD, holes, 0.4, 0.06, slopes if fi > 1 else (), 0.0, 0.6, 1.0, 3.0)
            for x in (0.07, w - 0.07):
                qbox(g, (x, (YF + YE) / 2, 0.03), (0.18, YE - YF, 0.07), TB, "cloth", "ZxX")
            if fi > 1:
                quad(g, [(Z - 0.3, YE + 0.45, 0.035), (Z + 0.3, YE + 0.45, 0.035), (Z + 0.3, YE + 0.85, 0.035), (Z - 0.3, YE + 0.85, 0.035)], "black", "cloth")
                for k in range(4):
                    oriented(g, [(Z - 0.3, YE + 0.55 + k * 0.1, 0.04), (Z + 0.3, YE + 0.55 + k * 0.1, 0.04), (Z + 0.3, YE + 0.46 + k * 0.1, 0.1), (Z - 0.3, YE + 0.46 + k * 0.1, 0.1)], (0, 0.3, 1), TB, "cloth", normals=[(0, 0.2, 1)] * 4)
    # some boards nailed over a leak
    for x, y, a in ((5.9, 1.2, 0.1), (6.1, 1.62, -0.06), (-6.9, 1.0, 0.03)):
        with dyed(g, rng.uniform(0.7, 1.0)):
            qbox(g, (x, y, Z + 0.035), (1.1, 0.17, 0.03), "wood_x", "cloth", "ZxXyY", rot=rot_z(a))
    g.push(rot_y(math.pi / 2), (0, 0, 0))
    R.build(g, rng, (-X, X), cover="asphalt", soffit="wood_dark", board="wood_tar", kind=None, rafters=1.3, snow=0.17, seed=2.4, melt=[(1.2, -2.6, 0.55)], ice=0.4, over=0.05, barge_w=0.2, du=1.7, dv=1.0)
    g.pop()
    # the stovepipe through its tin plate, wired down
    c = v3(-2.6, 0, -1.2)
    y0 = R.under(1.2)
    lathe(g, c + v3(0, y0, 0), [(0.1, -0.1), (0.1, 1.35), (0.115, 1.36), (0.115, 1.42), (0.1, 1.43), (0.1, 1.7)], "rust_dark", "metal", sides=9, crease=40)
    lathe(g, c + v3(0, y0 + 1.7, 0), [(0.09, 0.0), (0.0, -0.05)], "black", "cloth", sides=9)
    for k in range(3):
        a = 2 * math.pi * k / 3 + 0.4
        rod(g, c + v3(math.cos(a) * 0.09, y0 + 1.66, math.sin(a) * 0.09), c + v3(math.cos(a) * 0.09, y0 + 1.86, math.sin(a) * 0.09), 0.01, "iron", "metal", sides=3)
        e = c + v3(math.cos(a) * 1.1, 0, math.sin(a) * 1.1)
        rod(g, c + v3(0, y0 + 1.4, 0), (e[0], R.under(e[2]) + 0.1, e[2]), 0.007, "iron", "metal", sides=3)
    with polygonal():
        lathe(g, c + v3(0, y0 + 1.86, 0), [(0.2, 0.0), (0.0, 0.12)], BARE["soot"], "metal", sides=9)
        lathe(g, c + v3(0, y0 + 1.86, 0), [(0.0, 0.1), (0.2, -0.004)], "soot", "metal", sides=9)
    bbox(g, c + v3(0, y0 + 0.12, 0), (0.55, 0.14, 0.6), "rust", "metal", 0.02)
    # a bucket, a broom, the cleared snow either side of the door
    lathe(g, (-0.95, 0.0, Z + 0.45), [(0.0, 0.01), (0.12, 0.01), (0.16, 0.29), (0.15, 0.29), (0.14, 0.24), (0.0, 0.24)], "zinc", "metal", sides=10, crease=40, colors=["zinc"] * 4 + ["ice"])
    rod(g, (1.05, 0.05, Z + 0.4), (0.9, 1.55, Z + 0.07), 0.016, "wood", "cloth", sides=5)
    lathe(g, (1.05, 0.05, Z + 0.4), [(0.09, 0.0), (0.05, 0.3), (0.02, 0.36)], "bark", "cloth", sides=7, axis=(-0.1, 1, -0.22))
    drift(g, (-1.0, 0, Z), (-X, 0, Z), (0, 0, 1), 0.5, 1.0, 3.1)
    drift(g, (X, 0, Z), (1.0, 0, Z), (0, 0, 1), 0.5, 1.0, 1.7)
    drift(g, (X, 0, -Z), (-X, 0, -Z), (0, 0, -1), 0.7, 1.3, 6.1)
    drift(g, (-X, 0, -Z), (-X, 0, Z), (-1, 0, 0), 0.6, 1.1, 8.1)
    house("barrack_hut", g, dark, ((0, 2.2, 0), (2 * X + 0.1, 4.4, 2 * Z + 0.1)), shade=dict(voxel=0.11, reach=2.0, floor=0.42))


# ---------------------------------------------------------------------------
# rocks and snow
# ---------------------------------------------------------------------------

def plumb(tris, x, z):
    """Height at which a plumb line at (x, z) first meets a surface (None: it misses it)."""
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    det = (b[:, 2] - c[:, 2]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 2] - c[:, 2])
    ok = np.abs(det) > 1e-9
    det = np.where(ok, det, 1.0)
    l0 = ((b[:, 2] - c[:, 2]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (z - c[:, 2])) / det
    l1 = ((c[:, 2] - a[:, 2]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (z - c[:, 2])) / det
    l2 = 1.0 - l0 - l1
    hit = ok & (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6)
    return float((l0 * a[:, 1] + l1 * b[:, 1] + l2 * c[:, 1])[hit].max()) if hit.any() else None


def snow_back(g, first, cap, seed=0.0, na=18, nr=5, steep=0.95, reach=1.0, c=(0.0, 0.0), mat="stone"):
    """A thick cap of snow on the back of a rock (what was added since row `first`): out from the middle c (x, z) as far as the
    rock is not too steep."""
    tris = np.array(g.mats[mat]["pos"][first:], float).reshape(-1, 3, 3)
    size = float(max(np.ptp(tris[:, :, 0]), np.ptp(tris[:, :, 2])))
    lims, dirs = [], []
    for j in range(na):
        a = -2 * math.pi * j / na
        d = (math.cos(a), math.sin(a))
        step, r, y = size / 40, 0.0, plumb(tris, *c)
        while r < size * reach:
            y1 = plumb(tris, c[0] + d[0] * (r + step), c[1] + d[1] * (r + step))
            if y1 is None or y - y1 > step * steep * 1.35:
                break
            r, y = r + step, y1
        lims.append(max(r - step * 0.6, size * 0.06))
        dirs.append(d)
    soft = [(lims[j - 1] + 2 * lims[j] + lims[(j + 1) % na]) / 4 for j in range(na)]              # no spikes
    lims = [min(p_, q) for p_, q in zip(lims, soft)]
    rows = []
    for i in range(nr + 1):
        t = i / nr
        row = []
        for j in range(na):
            r = lims[j] * (1 - t ** 1.25)
            x, z = c[0] + dirs[j][0] * r, c[1] + dirs[j][1] * r
            y = plumb(tris, x, z)
            k = math.sqrt(max(0.0, 1 - (1 - min(t * 2.1, 1.0)) ** 2))
            h = cap * k * (0.7 + 0.55 * lump(x * 1.5, z * 1.5, seed + 5)) * min(1.0, 0.45 + lims[j] / (size * 0.3))
            o = 0.03 if i == 0 else 0.055 * (1 - t) if i == 1 else 0.0
            row.append(v3(x + dirs[j][0] * o, y + (h if i else -0.05), z + dirs[j][1] * o))
        rows.append(row)
    rows[-1] = [sum(rows[-1]) / na] * na
    loft(g, rows, "snow", "stone", smooth=True, center=v3(c[0], float(tris[:, :, 1].min()), c[1]), crease=88)


def crag(name, seed, size, cuts, cap, segs=16, rings=9, layers=0.05, middle=(0.0, 0.0)):
    """A weathered boulder: a lump with faces broken off on all sides and layers that weather at different rates, half sunk in the
    snow, a thick cap of snow on its back. size: (x, y, z) across; cap: how thick the snow lies."""
    rng = random.Random(seed)
    g = Geo()
    sx, sy, sz = (q / 2 for q in size)
    faces = [(normalize(v3(rng.gauss(0, 1), rng.gauss(0.1, 0.6), rng.gauss(0, 1))), rng.uniform(0.6, 0.92)) for _ in range(cuts)]
    faces.append((normalize(v3(rng.uniform(-0.25, 0.25), 1.0, rng.uniform(-0.2, 0.3))), 0.78))                     # a flat back for the snow
    ph = rng.uniform(0, 6.28)

    def at(a, e):
        d = v3(math.cos(e) * math.cos(a), math.sin(e), math.cos(e) * math.sin(a))
        r = min([1.1] + [k / float(d @ n) for n, k in faces if d @ n > 1e-3])
        r *= 1.0 + 0.06 * (lump(a * 2.0 + ph, e * 3.0, ph) - 0.5) + layers * math.sin(e * 10.0 + 1.5 * math.sin(a * 2 + ph)) * math.cos(e)
        return v3(d[0] * sx * r, d[1] * sy * 1.25 * r + sy * 0.6, d[2] * sz * r)
    n, m = (segs, rings) if not glb.FAR else (7, 4)
    rows = []
    for i in range(m + 1):
        e = math.pi / 2 - (math.pi / 2 + 0.66) * i / m
        rows.append([at(2 * math.pi * (j + 0.5 * (i % 2)) / n + 0.07 * grain((i, j, seed)), e + 0.05 * grain((j, i, seed + 1)) * (1 if i < m else 0)) for j in range(n)] if i else [at(0, math.pi / 2)] * n)
    loft(g, rows, "rock", "stone", smooth=True, center=v3(0, sy * 0.4, 0), crease=30)
    d = g.mats["stone"]
    last = len(d["pos"])
    for k in range(last):                                                                       # stained in bands, dark where water runs
        q = d["pos"][k]
        f = 0.68 + 0.32 * lump(q[0] * 1.1 + q[2] * 0.9, q[1] * 2.6, ph)
        f *= 0.8 if lump(math.atan2(q[2], q[0]) * 3.0, 0.4, ph + 2) > 0.72 else 1.0
        d["jnt"][k] = tint(f * 0.93, f * 0.96, f)
    snow_back(g, 0, cap, ph, c=middle)
    for a0, a1, h, dd in ((3.6, 5.8, 0.5, 0.9), (0.6, 1.9, 0.3, 0.6)):                               # snow blown round its foot
        pts = [v3(math.cos(a) * sx * 0.86, 0, math.sin(a) * sz * 0.86) for a in np.linspace(a0, a1, 7)]
        rows = []
        for i, p_ in enumerate(pts):
            o = normalize(p_ * v3(1 / sx, 0, 1 / sz))
            k = math.sin(math.pi * (i + 0.02) / 6.04) * (0.75 + 0.5 * lump(i * 1.1, 1.0, ph))
            rows.append([p_ + o * (dd * sz * 0.7 * x * (0.35 + 0.65 * k)) + v3(0, sy * h * y * k - (0.04 if x == 1 else 0), 0) for x, y in ((-0.15, 1.0), (0.12, 0.92), (0.4, 0.5), (0.7, 0.16), (1.0, 0.0))])
        loft(g, rows, "snow", "stone", smooth=True, close=False, crease=85, flip=not S._faces_up(rows))
    save(name, g, ((0, sy * 0.72, 0), (2 * sx * 0.8, sy * 1.44, 2 * sz * 0.8)), shade=dict(voxel=0.05 * (sx + sz) / 2, reach=0.9 * sx, floor=0.45, strength=0.9, mottle=0.14))


@tessellation(0.2, 14)
def boulder_a():
    """A weathered rock, 3.2 m across."""
    crag("boulder_a", 3119, (3.2, 2.4, 2.7), 10, 0.3)


@tessellation(0.2, 14)
def boulder_b():
    """A smaller, flatter one, 2.2 m across."""
    crag("boulder_b", 3127, (2.3, 1.5, 1.9), 8, 0.24, 13, 8)


@tessellation(0.2, 14)
def boulder_c():
    """A big one, 4.5 m across, split by the frost."""
    crag("boulder_c", 3133, (4.6, 3.2, 3.5), 12, 0.38, 18, 10)


def snow_pile(name, seed, L, W, H, n, lumps, shovel=None, lean=0.0):
    """Snow shovelled off a road: a ridge of lumps, clods in front of it."""
    rng = random.Random(seed)
    g = Geo()
    m = 7
    rows = []
    sd = rng.uniform(0, 9)
    for i in range(n + 1):
        u = i / n
        end = math.sin(math.pi * min(max(u, 0.0), 1.0)) ** 0.55
        x = -L / 2 + L * u
        w = W * (0.35 + 0.65 * end) * (0.85 + 0.25 * lump(x * 1.3, 0.0, sd))
        row = []
        for j in range(m + 1):
            v = j / m
            h = H * end * math.sin(math.pi * v) ** 0.85 * (0.62 + 0.5 * lump(x * 1.7, v * 3.0, sd) + 0.1 * grain((i, j, seed)))
            row.append(v3(x + 0.06 * grain((j, i, 3)), h - (0.05 if j in (0, m) or i in (0, n) else 0.0), (v - 0.5) * w + lean * h))
        rows.append(row)
    loft(g, rows, "snow", "stone", smooth=True, close=False, crease=62, flip=not S._faces_up(rows))
    for k in range(lumps):                                                                       # clods that kept the shape of the shovel
        x, z = rng.uniform(-L * 0.46, L * 0.46), rng.choice((-1, 1)) * rng.uniform(0.3, 0.56) * W
        q = rng.uniform(0.1, 0.24)
        rr = [[v3(x, q * 0.35, z) + v3(math.cos(a) * math.cos(e), math.sin(e) * 0.8, math.sin(a) * math.cos(e)) * q * rng.uniform(0.82, 1.15) for a in (0.3, 1.5, 2.8, 4.1, 5.3)] for e in (-0.5, 0.35, 1.0)]
        loft(g, rr, "snow", "stone", smooth=True, crease=70, cap1=True)
    d = g.mats["stone"]
    for k in range(len(d["pos"])):                                                               # grey from the road further down
        q = d["pos"][k]
        f = 0.8 + 0.2 * ramp(q[1] + 0.15 * lump(q[0] * 2.1, q[2] * 2.0, sd), 0.05, H * 0.55)
        d["jnt"][k] = tint(f, f * 0.99, f * 0.98)
    if shovel:
        a, b = v3(shovel[0]), v3(shovel[1])
        ax = normalize(b - a)
        s = normalize(np.cross(ax, (0, 0, 1)))
        nn = np.cross(s, ax)
        rod(g, a, b, 0.019, "wood", "cloth", sides=5)
        rod(g, b - s * 0.09, b + s * 0.09, 0.018, "wood", "cloth", sides=5, caps=True)
        c = [(-0.17, -0.42, 0.03), (-0.17, -0.02, 0.0), (-0.06, 0.06, 0.0), (0.06, 0.06, 0.0), (0.17, -0.02, 0.0), (0.17, -0.42, 0.03)]
        for e in (1, -1):
            oriented(g, [a + s * x + ax * y + nn * (z + e * 0.009) for x, y, z in c], nn * e, "wood_dark", "cloth")
        for (x0, y0, z0), (x1, y1, z1) in zip(c, c[1:]):
            p_, q_ = a + s * x0 + ax * y0 + nn * z0, a + s * x1 + ax * y1 + nn * z1
            oriented(g, [p_ - nn * 0.009, p_ + nn * 0.009, q_ + nn * 0.009, q_ - nn * 0.009], (p_ + q_) / 2 - a + ax * 0.2, "wood_dark", "cloth")
        beam(g, a - s * 0.17 - ax * 0.4 + nn * 0.03, a + s * 0.17 - ax * 0.4 + nn * 0.03, 0.03, 0.05, "zinc", "metal", up=nn, bevel=0)
    save(name, g, shade=dict(voxel=0.07, reach=0.7, floor=0.62, strength=0.7, mottle=0.06))


def snow_pile_a():
    """A heap of shovelled snow beside a road, a wooden shovel left in it."""
    snow_pile("snow_pile_a", 3120, 3.4, 1.6, 1.15, 9, 7, ((0.75, 0.98, 0.18), (1.05, 2.0, 0.38)))


def snow_pile_b():
    """A longer, lower one."""
    snow_pile("snow_pile_b", 3121, 5.0, 2.0, 0.95, 12, 9)


@tessellation(0.07, 14)
def snowman():
    """What the children of the village make of the Marshal: a fat snowman with a peaked cap, eyes of coal, an enormous moustache of
    twigs and a chest full of bottle caps."""
    rng = random.Random(3122)
    g = Geo()

    def ball(c, r, sq=1.0, seed=0.0, cut=None):
        c = v3(c)
        rows = []
        for i in range(9):
            e = -math.pi / 2 + math.pi * i / 8
            row = []
            for j in range(12):
                a = 2 * math.pi * (j + 0.5 * (i % 2)) / 12
                q = r * (1 + 0.09 * (lump(math.cos(a) * 2 + seed, math.sin(a) * 2 + e * 1.4, seed) - 0.5))
                row.append(c + v3(math.cos(a) * math.cos(e) * q, math.sin(e) * q * sq, math.sin(a) * math.cos(e) * q))
            rows.append(row if 0 < i < 8 else [c + v3(0, math.sin(e) * r * sq, 0)] * 12)
        loft(g, rows, "snow", "stone", smooth=True, center=c, crease=88)
    ball((0, 0.4, 0), 0.5, 0.92, 1.0)
    ball((0, 1.02, 0.02), 0.37, 0.95, 3.0)
    ball((0, 1.5, 0.04), 0.25, 1.0, 5.0)
    graded(g, lambda x, y, z: 0.78 + 0.22 * ramp(y, 0.0, 0.4) if y < 0.4 else 0.86 if 0.72 < y < 0.8 or 1.28 < y < 1.34 else None)
    drift(g, (-0.45, 0, 0.36), (0.45, 0, 0.36), (0, 0, 1), 0.12, 0.35, 1.0, 0.25, 0.3)
    drift(g, (0.45, 0, -0.36), (-0.45, 0, -0.36), (0, 0, -1), 0.14, 0.35, 2.0, 0.25, 0.3)
    # face: coals for eyes under brows of bark, a carrot, the moustache
    for s in (-1, 1):
        P.rock(g, (s * 0.09, 1.55, 0.265), 0.034, "black", rng, "cloth", flat=0.9, segs=5, rings=3)
        beam(g, (s * 0.03, 1.605, 0.278), (s * 0.15, 1.632, 0.235), 0.03, 0.022, "bark", "cloth", up=(0, 0, 1), bevel=0)
    d = normalize(v3(0.08, -0.06, 1))
    g.lathe(v3(0, 1.49, 0.27), d, [(0.036, 0.0), (0.032, 0.05), (0.02, 0.13), (0.0, 0.21)], "hair_red_hi", 0, "cloth", sides=7, caps=False)
    for s in (-1, 1):
        for k in range(9):
            t = k / 8
            a = v3(s * (0.01 + 0.012 * k), 1.435 - 0.012 * (k % 3), 0.285 - 0.004 * k)
            m = a + v3(s * (0.13 + 0.03 * (k % 3)), -0.05 + 0.035 * t, 0.02 + 0.012 * (k % 2))
            e = m + v3(s * rng.uniform(0.1, 0.17), 0.05 + 0.1 * t + rng.uniform(-0.02, 0.03), -0.03)
            col = "bark" if k % 3 else "brown_dark"
            g.tube(a, m, 0.0115, 0.0095, col, 0, "cloth", sides=3, caps=False)
            g.tube(m, e, 0.0095, 0.004, col, 0, "cloth", sides=3, caps=False)
    for k in range(7):                                                                          # a grim mouth of small coals
        x = (k - 3) * 0.032
        P.rock(g, (x, 1.37 - 0.012 * (3 - abs(k - 3)) + 0.012, 0.248 - 0.05 * (x / 0.1) ** 2), 0.013, "black", rng, "cloth", flat=0.9, segs=4, rings=2)
    # the cap, a size too small
    g.push(rot_z(-0.1) @ rot_x(-0.08), v3(0.02, 1.68, 0.02))
    lathe(g, (0, 0, 0), [(0.2, -0.02), (0.205, 0.0), (0.205, 0.075), (0.21, 0.08)], "red_dark", "cloth", sides=16, crease=40)
    rows = [[v3(math.cos(a) * r, y + (0.0 if r == 0.208 else 0.05 * max(0.0, math.sin(a)) if r > 0.1 else 0.03), math.sin(a) * r) for a in np.linspace(0, 2 * math.pi, 17)[:-1]] for r, y in ((0.208, 0.08), (0.285, 0.135), (0.28, 0.165), (0.12, 0.185), (0.0, 0.185))]
    loft(g, rows, "uniform_dark", "cloth", smooth=True, crease=50)
    pk = [v3(math.cos(a) * 0.205, -0.005, math.sin(a) * 0.205) for a in np.linspace(0.42, math.pi - 0.42, 8)]
    pf = [v3(math.cos(a) * 0.235, -0.055 - 0.02 * math.sin(a), 0.06 + math.sin(a) * 0.29) for a in np.linspace(0.42, math.pi - 0.42, 8)]
    for a, b, c, e in zip(pk, pk[1:], pf[1:], pf):
        oriented(g, [a, b, c, e], (0, 1, 0.3), "black", "metal")
        oriented(g, [q - v3(0, 0.008, 0) for q in (a, b, c, e)], (0, -1, 0), "black", "cloth")
    with polygonal():                                                                           # the badge: a cog from a clock
        lathe(g, (0, 0.05, 0.205), [(0.0, 0.0), (0.045, 0.0), (0.045, 0.012), (0.018, 0.014), (0.0, 0.02)], "gold", "metal", sides=12, axis=(0, 0, 1), crease=30)
    for k in range(8):
        a = 2 * math.pi * k / 8
        qbox(g, (math.cos(a) * 0.05, 0.05 + math.sin(a) * 0.05, 0.211), (0.018, 0.018, 0.011), "gold", "metal", "xXyYZ", rot=rot_z(a))
    snow_cap(g, (0, 0.18, -0.03), 0.4, 0.4, 0.06, 1.0, 9, 0.0, 2.2)
    g.pop()
    # medals: bottle caps on rags, buttons of coal, epaulettes of fir
    for k, (x, y) in enumerate(((-0.2, 1.17), (-0.115, 1.19), (-0.03, 1.195), (0.055, 1.19), (0.14, 1.175), (-0.17, 1.03), (-0.08, 1.045), (0.02, 1.05))):
        z = 0.02 + math.sqrt(max(0.37 ** 2 - x * x - ((y - 1.02) / 0.95) ** 2, 0.0))
        n = normalize(v3(x, (y - 1.02) * 0.6, z))
        col = ("red", "yellow", "navy", "red_dark", "olive", "yellow", "red", "navy")[k]
        with frame(g, v3(x, y, z) + n * 0.012, normalize(np.cross(UP, n)), n, up=np.cross(n, normalize(np.cross(UP, n)))):
            quad(g, [(-0.022, -0.01, 0.0), (0.022, -0.01, 0.0), (0.024, 0.07, 0.0), (-0.024, 0.07, 0.0)], col, "cloth")
            with polygonal():
                lathe(g, (0, -0.03, 0.0), [(0.034, 0.0), (0.03, 0.014), (0.024, 0.018), (0.0, 0.016)], ("gold", "steel", "gold", "copper", "steel", "steel", "gold", "copper")[k], "metal", sides=9, axis=(0, 0, 1), crease=30)
    for y in (0.86, 0.62, 0.42):
        z = math.sqrt(max((0.37 if y > 0.75 else 0.5) ** 2 - (y - (1.02 if y > 0.75 else 0.4)) ** 2, 0.0)) + 0.012
        P.rock(g, (0.0, y, z), 0.036, "black", rng, "cloth", flat=0.9, segs=5, rings=3)
    for s in (-1, 1):
        for k in range(8):
            a = v3(s * (0.24 + 0.012 * k), 1.235 - 0.007 * k, 0.05 + 0.02 * (k % 3 - 1))
            g.tube(a, a + v3(s * 0.1, -0.05 - 0.01 * (k % 3), 0.05 * (k % 3 - 1)), 0.014, 0.003, "leaf_dark", 0, "cloth", sides=3, caps=False)
    # arms: one on the hip, one with a baton of birch
    curve_tube(g, [(-0.33, 1.1, 0.04), (-0.56, 0.98, 0.1), (-0.4, 0.78, 0.24)], 0.021, "bark", "cloth", sides=5, r_end=0.013, smooth=False)
    curve_tube(g, [(0.33, 1.1, 0.04), (0.52, 0.94, 0.14), (0.56, 0.86, 0.34)], 0.021, "bark", "cloth", sides=5, r_end=0.014, smooth=False)
    for a, b in (((0.56, 0.86, 0.34), (0.62, 0.92, 0.42)), ((0.56, 0.86, 0.34), (0.53, 0.8, 0.42)), ((-0.5, 0.93, 0.13), (-0.62, 0.86, 0.12))):
        rod(g, a, b, 0.009, "bark", "cloth", sides=3)
    rod(g, (0.47, 0.8, 0.42), (0.68, 1.02, 0.34), 0.028, "bark_light", "cloth", sides=7, caps=True)
    for t in (0.0, 1.0):
        a, b = v3(0.47, 0.8, 0.42), v3(0.68, 1.02, 0.34)
        lathe(g, a + (b - a) * t, [(0.03, -0.02), (0.033, 0.0), (0.03, 0.02)], "gold", "metal", sides=7, axis=b - a)
    save("snowman", g, ((0, 0.9, 0), (0.9, 1.8, 0.9)), shade=dict(voxel=0.035, reach=0.5, floor=0.55, strength=0.75, mottle=0.05))


@tessellation(0.06, 12)
def sledge():
    """A farmer's hand sledge on its way to the station: runners of ash that curl up in front (+z), a slatted deck, three milk churns
    lashed on, a bundle of firewood, the rope to pull it by."""
    rng = random.Random(3123)
    g = Geo()
    X = 0.36
    for s in (-1, 1):
        path = [(s * X, 0.035, -1.12), (s * X, 0.035, 0.55), (s * X, 0.07, 0.84), (s * X, 0.2, 1.06), (s * X, 0.42, 1.17), (s * X, 0.62, 1.14)]
        spar(g, [(p_[0], p_[1], p_[2]) for p_ in path], 0.075, 0.05, "wood", "cloth", (1, 0, 0))
        spar(g, [(p_[0], p_[1] - 0.041, p_[2]) for p_ in path[:3]] + [(s * X, 0.165, 1.085)], 0.012, 0.045, "iron", "metal", (1, 0, 0))
        for z in (-0.85, -0.15, 0.5):
            beam(g, (s * X, 0.06, z), (s * (X - 0.03), 0.36, z), 0.055, 0.06, "wood_dark", "cloth", up=(0, 0, 1), bevel=0)
        beam(g, (s * (X - 0.03), 0.38, -1.08), (s * (X - 0.03), 0.38, 0.72), 0.05, 0.05, "wood_dark", "cloth", up=UP, bevel=0)
        beam(g, (s * (X - 0.03), 0.38, 0.7), (s * X, 0.52, 1.16), 0.045, 0.045, "wood_dark", "cloth", up=UP, bevel=0)
    for z in (-0.85, -0.15, 0.5):
        beam(g, (-0.45, 0.345, z), (0.45, 0.345, z), 0.06, 0.05, "wood_dark_x", "cloth", up=UP, bevel=0)
    beam(g, (-X - 0.04, 0.56, 1.15), (X + 0.04, 0.56, 1.15), 0.045, 0.045, "wood_dark_x", "cloth", up=UP, bevel=0)
    for k in range(5):
        x = -0.32 + 0.16 * k
        with dyed(g, *aged(rng, 0.7, 1.0)):
            qbox(g, (x, 0.42, -0.18), (0.13, 0.03, 1.86), "wood", "cloth", "xXyYzZ")
    for k, (x, z) in enumerate(((-0.19, 0.42), (0.19, 0.4), (0.0, 0.05))):
        churn(g, (x, 0.435, z), 0.6 if k < 2 else 0.64, "zinc", k * 1.3)
        snow_cap(g, (x, 0.435 + (0.6 if k < 2 else 0.64) * 1.0, z), 0.17, 0.17, 0.05, k * 1.0, 6, 0.0, 2.0)
    # firewood at the back, tied
    logs = [(-0.27, 0.0), (-0.09, 0.0), (0.09, 0.0), (0.27, 0.0), (-0.18, 0.155), (0.0, 0.16), (0.18, 0.15), (-0.09, 0.31), (0.1, 0.31)]
    for x, y in logs:
        r = rng.uniform(0.072, 0.088)
        c = v3(x + rng.uniform(-0.01, 0.01), 0.435 + r + y, -0.66 + rng.uniform(-0.05, 0.05))
        with dyed(g, *aged(rng, 0.7, 1.0)):
            trunk(g, rng, c - v3(0, 0, 0.36), c + v3(0, 0, 0.36), r, r * 0.95, "bark", sides=7, segs=1, bow=0.0, bark=0.0)
    for z in (-0.86, -0.46):
        curve_tube(g, [(-0.38, 0.36, z), (-0.375, 0.56, z), (-0.2, 0.86, z), (0.02, 0.93, z), (0.22, 0.85, z), (0.375, 0.55, z), (0.38, 0.36, z)], 0.011, "rope", "cloth", sides=4, smooth=False, caps=False)
    snow_bar(g, (-0.08, 0.905, -0.95), (-0.02, 0.905, -0.4), 0.26, 0.07, 1.0, 0.3)
    curve_tube(g, [(-0.42, 0.4, 0.3), (-0.4, 0.78, 0.36), (0.0, 0.8, 0.62), (0.4, 0.78, 0.36), (0.42, 0.4, 0.3)], 0.011, "rope", "cloth", sides=4, smooth=False, caps=False)
    curve_tube(g, [(-0.34, 0.56, 1.15), (-0.2, 0.3, 1.36), (-0.02, 0.1, 1.5), (0.08, 0.03, 1.42), (0.16, 0.05, 1.3), (0.34, 0.56, 1.16)], 0.012, "rope", "cloth", sides=4, caps=False)
    save("sledge", g, ((0, 0.5, 0), (0.9, 1.0, 2.3)), shade=dict(voxel=0.04, reach=0.6, floor=0.42, strength=0.9, mottle=0.08))


MODELS = [bld_chalet_a, bld_chalet_b, bld_chalet_c, chapel, mountain_station, cable_station, gondola, cable_tower, gravel_tower, conveyor,
          gravel_heap, saw_shed, log_stack, log, board_stack, barrack_hut, sledge, snow_pile_a, snow_pile_b, snowman, boulder_a, boulder_b,
          boulder_c, woodpile, mine_cart]

# what stands about in numbers or at the far end of the view: with simple versions of itself (tools/far.py)
FROM_AFAR = ("bld_chalet_a", "bld_chalet_b", "bld_chalet_c", "chapel", "mountain_station", "cable_station", "cable_tower", "gravel_tower", "conveyor", "saw_shed", "barrack_hut")


def _build(job):
    """One model in a process of its own: (what to print, its collision boxes)."""
    out, name = job
    boxes = []
    S.OUT, S._collide = out, lambda n, *b: boxes.append((n, b))
    S.TRIS.clear()
    build = next(f for f in MODELS if f.__name__ == name)
    if name in FROM_AFAR:
        far.build(build, save=S.write)
    else:
        build()
    return ", ".join(f"{n}: {t} tris" for n, t in S.TRIS.items()), boxes


def build_all(out, collide, only=None):
    """Every model of this file, several at a time. collide(name, *boxes) takes their collision boxes."""
    names = [f.__name__ for f in MODELS if only is None or f.__name__ in only]
    with ProcessPoolExecutor(max_workers=min(os.cpu_count() or 2, len(names))) as pool:
        for line, boxes in pool.map(_build, [(out, n) for n in names]):
            print(line, flush=True)
            for n, b in boxes:
                collide(n, *b)


if __name__ == "__main__":
    folder, wanted = sys.argv[1], sys.argv[2:]
    os.makedirs(folder, exist_ok=True)
    note = os.path.join(folder, "boxes.json")
    for name_ in [f.__name__ for f in MODELS if not wanted or f.__name__ in wanted]:
        line_, found = _build((folder, name_))
        print(line_, flush=True)
        P.META.clear()
        for n_, b_ in found:
            P.collide(n_, *b_)
        table = json.load(open(note)) if os.path.exists(note) else {}
        table.update(P.META)
        with open(note, "w") as f_:
            json.dump(table, f_, indent=1)
