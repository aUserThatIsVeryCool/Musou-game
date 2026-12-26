"""The Kessel Dam in winter: the wall with its spillways, the power house at its foot, pipes and bridges, the gate, towers and railings of the
crest, the steel and porcelain of the switchyard. The same palette and parts as tools/gen_props.py and tools/gen_harbour.py;
village, railway, mountains and trees of the stage: tools/gen_alpine.py.

Fronts look along +z; the origin is on the ground in the middle of the footprint unless a model says otherwise. What reaches down below its
origin (the wall, the bridges, the towers in the lake) hangs in a node whose own origin is its foot: the game's shader lets snow drift and moss
grow at height 0 of a mesh. The shader also whitens whatever looks up; modelled here is only the snow that is thick enough to have a shape,
and the ice.
"""
import json
import math
import os
import random
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import far
import gen_docks as K
import gen_props as P
import gen_ships as S
import glb
from gen_props import UP, bbox, beam, curve_tube, fillet_poly, frame, local_geo, loft, plank, polygonal, qbox, quad, sweep, tessellation, torus
from gen_ships import lathe, oriented, rod, save, tint, worn
from glb import Geo, normalize, v3

C, PALE, SMOOTH, DARK = "concrete", "concrete_pale", "concrete_light", "concrete_dark"
STEEL, IRON = "steel_ship_dk", "steel_dark"
SOOT, SEEP = (52, 50, 45), (70, 66, 52)          # what runs down old concrete


# ---------------------------------------------------------------------------
# parts
# ---------------------------------------------------------------------------

def store(name, g, *boxes, dark=(), foot=(0, 0, 0), more=(), **shade):
    """Writes a model of one mesh, its two groups of dark window panes (win_a, win_b: the game lights them) and `more` nodes. foot: the origin
    of the meshes, for models that reach down below their own origin (g and dark are local_geo(foot) then)."""
    nodes = [("mesh", g, foot, [])] + [(n, d, foot, []) for n, d in zip(("win_a", "win_b"), dark) if d.arrays()] + list(more)
    save(name, nodes, *boxes, shade=dict(dict(voxel=0.1, reach=2.0, floor=0.45, strength=0.9, mottle=0.14), **shade))


def here(g, mat):
    """Where the next triangle of a material goes: to stain what is added from here on."""
    return len(g.mats[mat]["pos"])


def dye(g, mat, first, rgb):
    """Stains everything added to a material since row `first` by linear factors (r, g, b), on top of what is there."""
    m = g.mats[mat]
    for k in range(first, len(m["pos"])):
        m["jnt"][k] = tint(*(a * b for a, b in zip(S.TINTS[m["jnt"][k]], rgb)))


def fan(g, pts, out, col, mat="stone"):
    """A star-shaped plane outline, fanned from its middle."""
    pts = [v3(p) for p in pts]
    c = sum(pts) / len(pts)
    for a, b in zip(pts, pts[1:] + pts[:1]):
        if np.linalg.norm(np.cross(a - c, b - c)) > 1e-7:
            oriented(g, [c, a, b], out, col, mat)


def skin(g, rows, out, col, mat="stone", crease=60, **k):
    """An open strip of rows of points, turned so that it faces `out`."""
    A = np.array([[v3(p) for p in r] for r in rows])
    n = np.cross(A[1:, 1:] - A[:-1, :-1], A[1:, :-1] - A[:-1, 1:]).reshape(-1, 3).sum(0)
    loft(g, rows, col, mat, smooth=True, close=False, crease=crease, flip=bool(n @ v3(out) < 0), **k)


def along(outline, step):
    """A closed outline [(x, z), ...] with points at most `step` apart."""
    out = []
    for a, b in zip(outline, outline[1:] + outline[:1]):
        n = max(1, int(math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / step)))
        out += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
    return out


def rect(x0, x1, z0, z1, r=0.0, n=2):
    pts = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
    return [tuple(p) for p in fillet_poly(pts, r, n)] if r else pts


def level():
    """What is being built: 0 the model itself, 1 and 2 its simple versions for far away (tools/far.py). Snow and ice draw one number from the
    builder's row of chance however simple they are, so everything else stands where it stood."""
    return 0 if glb.FAR <= 0.0 else 1 if glb.FAR < 0.1 else 2


def settle(g, first, pts, rgb=(0.56, 0.6, 0.67)):
    """The shadow where snow lies on: stains the given points of what was added to the stone since row `first`, so that it does not seem to float."""
    m, at = g.mats["stone"], {tuple(np.round(g._xf(p), 3)) for p in pts}
    t = tint(*rgb)
    for k in range(first, len(m["pos"])):
        if tuple(np.round(m["pos"][k], 3)) in at:
            m["jnt"][k] = t


def snow_ridge(g, a, b, w, t, rng, over=0.06, step=1.3, ends=True):
    """Thick snow on a wall, a beam or a ledge, from a to b (the middle of its top), w wide: a soft ridge about t high whose edges hang over a
    little, nowhere quite the same."""
    rng, lv = random.Random(rng.random()), level()
    a, b = v3(a), v3(b)
    L = float(np.linalg.norm(b - a))
    d = (b - a) / L
    s = normalize(np.cross(d, UP))
    up = np.cross(s, d)
    n = max(2, int(round(L / step))) if not lv else max(1, int(round(L / step / (2 if lv == 1 else 5))))
    ph = rng.uniform(0, 6.28)
    rows = []
    for k in range(n + 1):
        e = 0.45 if ends and k in (0, n) and not lv else 1.0
        h = t * e * (0.9 + 0.14 * math.sin(ph + k * step * 0.9) + rng.uniform(-0.1, 0.1))
        o0, o1 = over * rng.uniform(0.3, 1.4), over * rng.uniform(0.3, 1.4)
        sh = rng.uniform(-0.05, 0.05) * w
        c = a + d * (L * k / n)
        prof = ((-w / 2 + 0.01, -0.015), (-w / 2 - o0 * 0.7, h * 0.13), (-w / 2 - o0 * 0.8, h * 0.42), (sh - w * 0.27, h * 0.95), (sh + w * 0.27, h), (w / 2 + o1 * 0.8, h * 0.44), (w / 2 + o1 * 0.7, h * 0.13), (w / 2 - 0.01, -0.015))
        rows.append([c + s * u + up * y for u, y in (prof if not lv else ((-w / 2, 0.0), (-w * 0.33, h * 0.92), (w * 0.33, h * 0.95), (w / 2, 0.0)))])
    i = here(g, "stone")
    skin(g, rows, up, "snow", crease=85)
    if ends:
        for r, o in ((rows[0], -d), (rows[-1], d)):
            oriented(g, r, o, "snow", "stone")
    settle(g, i, [r[k] for r in rows for k in (0, -1)])


def snow_shelf(g, a, b, out, w, t, rng, step=2.0):
    """Snow on a ledge w deep, banked up t high against the wall whose foot runs from a to b, rounded off over the edge. out: away from the wall."""
    rng, lv = random.Random(rng.random()), level()
    a, b, out = v3(a), v3(b), normalize(v3(out))
    L = float(np.linalg.norm(b - a))
    n = max(1, int(round(L / step / (1, 2, 6)[lv])))
    rows = []
    for k in range(n + 1):
        h = t * rng.uniform(0.75, 1.15) * (0.7 if k in (0, n) and n > 1 else 1.0)
        c = a + (b - a) * k / n
        o = rng.uniform(0.02, 0.08)
        rows.append([c + out * u + v3(0, y, 0) for u, y in ((-0.02, h), (w * 0.55, h * 0.87), (w + o, h * 0.42), (w + o * 0.8, h * 0.12), (w - 0.01, -0.02))][::1 if lv < 2 else 4])
    i = here(g, "stone")
    skin(g, rows, v3(0, 1, 0) + out * 0.6, "snow", crease=85)
    for r, e in ((rows[0], a - b), (rows[-1], b - a)):
        oriented(g, r + [v3(r[0][0], a[1] - 0.02, r[0][2])], e, "snow", "stone")
    settle(g, i, [r[-1] for r in rows])


def snow_bank(g, x0, x1, y, z0, z1, t, rng, step=2.0):
    """The same along x, from a wall at z0 to the edge at z1."""
    snow_shelf(g, (x0, y, z0), (x1, y, z0), (0, 0, z1 - z0), abs(z1 - z0), t, rng, step)


def snow_skin(g, rows, c, y, size):
    """Skins a cover of snow from its foot (rows[0]) to its middle: the first two strips are its edge and look out, all others look up."""
    i = here(g, "stone")
    if level():
        loft(g, rows, "snow", "stone", smooth=True, crease=85, center=(c[0], y - 3 * size - 2, c[1]))
    else:
        loft(g, rows[:3], "snow", "stone", smooth=True, center=(c[0], float(np.mean([p[1] for p in rows[1]])), c[1]))
        loft(g, rows[2:], "snow", "stone", smooth=True, crease=85, center=(c[0], y - 3 * size - 2, c[1]))
    settle(g, i, rows[0])


def snow_bed(g, outline, y, t, rng, over=0.08, step=1.2, soft=0.3, top=True):
    """A bed of snow about t thick on a flat top with the convex outline [(x, z), ...]: rounded off all round, its edge hanging over a little."""
    rng, lv = random.Random(rng.random()), level()
    a = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(outline, outline[1:] + outline[:1]))
    pts = along(outline if a > 0 else outline[::-1], step * (1, 4, 99)[lv])
    if lv:
        pts = [pts[k] for k in glb.far_line([(x, 0, z) for x, z in pts], glb.FAR, closed=True)[:-1 if len(pts) > 3 else None]] if len(pts) > 6 else pts
    c = np.mean(np.array(pts), axis=0)
    m = [np.array(q) - np.array(p) for p, q in zip(pts, S.grow(pts, 1.0))]
    size = min(np.ptp(np.array(pts), axis=0))
    soft = min(soft, size * 0.3)
    n = len(pts)
    wob = [rng.uniform(0.3, 1.4) for _ in range(n)]
    hgt = [t * rng.uniform(0.86, 1.12) for _ in range(n)]
    ring = lambda f, h: [v3(pts[k][0] + m[k][0] * f(k), y + h(k), pts[k][1] + m[k][1] * f(k)) for k in range(n)]
    if lv:
        rows = [ring(lambda k: 0.0, lambda k: 0.0), ring(lambda k: -soft * 0.6, lambda k: t * 0.95)]
    else:
        rows = [ring(lambda k: -0.01, lambda k: -0.015)] + [ring(lambda k: over * o * wob[k], lambda k: hgt[k] * h) for o, h in ((0.6, 0.12), (0.7, 0.42))] + \
               [ring(lambda k: -soft * o, lambda k: hgt[k] * h) for o, h in ((0.35, 0.87), (1.0, 1.0))]
    if top:
        rows.append([v3(c[0], y + t * 1.05, c[1])] * n)
    snow_skin(g, rows, c, y, size)


def snow_hip(g, w, d, y, ridge, rise, rng, t=0.3, over=0.05, step=1.5):
    """Thick snow on a low hipped roof w x d with its eaves at height y, up to a ridge along x (`ridge`: half its length) `rise` higher."""
    rng, lv = random.Random(rng.random()), level()
    pts = along(rect(-w / 2, w / 2, -d / 2, d / 2, 0.14 if not lv else 0.0, 1), step if not lv else 99)
    m = [np.array(q) - np.array(p) for p, q in zip(pts, S.grow(pts, 1.0))]
    top = [(min(max(p[0], -ridge), ridge), 0.0) for p in pts]
    rows = []
    prof = ((-0.01, 0.0, -0.02, 0), (over * 0.8, 0.0, t * 0.14, 0), (over, 0.0, t * 0.5, 1), (-0.1, 0.05, t, 1), (0.0, 0.38, t + rise * 0.4, 1),
            (0.0, 0.76, t + rise * 0.76, 1), (0.0, 1.0, t + rise * 0.88, 0))
    for o, f, h, j in prof if not lv else ((0.0, 0.0, 0.0, 0), (0.0, 0.05, t, 0), (0.0, 1.0, t + rise * 0.88, 0)):
        rows.append([v3((p[0] + e[0] * o) * (1 - f) + q[0] * f, y + h + j * rng.uniform(-0.05, 0.05), (p[1] + e[1] * o) * (1 - f) + q[1] * f) for p, e, q in zip(pts, m, top)])
    snow_skin(g, rows, (0, 0), y, max(w, d))


def snow_cap(g, c, r, t, rng, sides=8):
    """A round cap of snow on a post or a lamp."""
    q = random.Random(rng.random()).uniform(0.9, 1.1)
    lathe(g, c, [(r * 0.96, -0.012), (r * 1.1, t * 0.32), (r * 0.86, t * 0.78), (r * 0.4, t * q), (0.0, t * 1.03 * q)], "snow", "stone", sides=sides, crease=85)


def icicles(g, a, b, n, rng, lo=0.12, hi=0.7, r=0.035, col="ice"):
    """A row of icicles under an edge from a to b, a few long ones among short ones."""
    rng, lv = random.Random(rng.random()), level()
    a, b = v3(a), v3(b)
    for k in range(n):
        L = lo + (hi - lo) * rng.random() ** 2.4
        q = r * (0.45 + 0.75 * math.sqrt(L / hi)) * rng.uniform(0.85, 1.15)
        p = a + (b - a) * (k + rng.uniform(0.1, 0.9)) / n
        t = p - v3(rng.uniform(-0.03, 0.03) * L, L, rng.uniform(-0.03, 0.03) * L)
        if lv and (2 * q < glb.FAR or L < glb.FAR * 4 or k % 2 or lv == 2):
            continue
        m = 4 if not lv else 3
        ring = [v3(math.cos(2 * math.pi * j / m + 0.6), 0, math.sin(2 * math.pi * j / m + 0.6)) for j in range(m)]
        for u, v in zip(ring, ring[1:] + ring[:1]):
            oriented(g, [p + u * q, p + v * q, t], u + v, col, "stone", normals=[u, v, normalize(u + v)])


def ice_curtain(g, at, x0, x1, y0, L, t, rng, step=0.5, rows=None, col="ice"):
    """Ice where water seeps out of a joint between x0 and x1 and freezes on its way down the wall, up to L metres long: a sheet drawn into ribs
    that end in ragged points. at(x, y): the wall's point and normal."""
    rng, lv = random.Random(rng.random()), level()
    n = max(4, int(round((x1 - x0) / step / 2)) * 2)
    m = rows or max(4, int(L / 1.6) + 1)
    long_ = [L * (0.35 + 0.65 * math.sin(math.pi * (i + 0.5) / (n + 1)) ** 0.8) * rng.uniform(0.5, 1.1) for i in range(n + 1)]
    for i in range(0, n + 1, 2):                                              # the hollows between the ribs end higher up
        long_[i] = 0.62 * min(long_[max(i - 1, 1)], long_[min(i + 1, n - 1)]) * (0.6 if i in (0, n) else 1.0)
    out = [t * (rng.uniform(0.75, 1.25) if i % 2 else 0.3) for i in range(n + 1)]
    ph, shade = rng.uniform(0, 6.28), rng.uniform(0.9, 1.0)
    cols = list(range(n + 1)) if lv < 2 else sorted({0, max(range(1, n), key=lambda i: long_[i]), n})
    m = m if not lv else max(2, m // 2) if lv == 1 else 1
    grid = []
    for j in range(m + 1):
        f, row = j / m, []
        for i in cols:
            y = y0 - long_[i] * f
            x = x0 + (x1 - x0) * i / n + 0.1 * step * math.sin(ph + i * 2.3 + f * 5)
            p, nn = at(x, y)
            edge = 0.0 if i in (0, n) else 1.0
            row.append(p + nn * (0.02 + 0.03 * lv + out[i] * edge * (0.65 + 0.35 * math.sin(math.pi * f)) * min(1.0, (1.02 - f) * 3.2)))
        grid.append(row)
    i = here(g, "stone")
    skin(g, grid, at((x0 + x1) / 2, y0 - L / 3)[1], col, crease=80)
    dye(g, "stone", i, (shade,) * 3)


def studs(g, pts, n, r=0.03, col=IRON, mat="cloth"):
    """Rivet heads, bolts and the like where the camera comes close: four-sided, without an underside, and none at all from afar."""
    if level():
        return
    n = normalize(v3(n))
    u = normalize(np.cross(n, UP if abs(n[1]) < 0.9 else (1, 0, 0)))
    w = np.cross(n, u)
    for p in pts:
        p = v3(p)
        q = [p + (u * a + w * b) * r for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for a, b in zip(q, q[1:] + q[:1]):
            oriented(g, [a, b, p + n * r * 0.75], (a + b) / 2 - p + n * r, col, mat)


def plate_on(g, outline, h0, h1, col, mat="cloth"):
    """A flat piece lying on something: the outline [(x, z), ...] (round its middle) from height h0 to h1, without its underside."""
    fan(g, [(x, h1, z) for x, z in outline], UP, col, mat)
    area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(outline, outline[1:] + outline[:1]))
    for a, b in zip(outline, outline[1:] + outline[:1]):
        e = v3(b[1] - a[1], 0, a[0] - b[0])
        oriented(g, [(a[0], h0, a[1]), (b[0], h0, b[1]), (b[0], h1, b[1]), (a[0], h1, a[1])], e if area > 0 else -e, col, mat)


def cog(g, r, h0, h1, col, mat="cloth", teeth=12, inner=0.68, outer=0.82):
    """The regime's cog wheel as a plate from height h0 to h1 (local x and z in its plane, y out of it): a frame of the emblem."""
    pts = []
    for i in range(teeth * 4):
        a = 2 * math.pi * (i + 0.5) / (teeth * 4)
        q = outer if i % 4 in (0, 1) else inner
        pts.append((math.cos(a) * q * r, math.sin(a) * q * r))
    plate_on(g, pts, h0, h1, col, mat)


def emblem_relief(g, c, n, up, r, depth=0.4, disc=SMOOTH, gear="black", field=SMOOTH, iris="red", mat="cloth", lit=False):
    """The Directorate's emblem as a relief on a wall: a stone disc, the cog wheel, in it the open eye. c: its middle on the wall, n: out of the
    wall, up: the wall's way up."""
    n, up = normalize(v3(n)), normalize(v3(up))
    d = depth
    with frame(g, c, np.cross(up, n), -up, up=n):
        lathe(g, (0, 0, 0), [(r, 0.0), (r, d * 0.62), (r * 0.955, d * 0.8), (r * 0.9, d * 0.8), (r * 0.885, d * 0.6), (0.0, d * 0.6)], disc, "stone", sides=28, crease=35)
        cog(g, r, d * 0.6, d * 1.7, gear, mat)
        lathe(g, (0, d * 1.7, 0), [(r * 0.52, -d * 0.5), (r * 0.52, d * 0.14), (r * 0.49, d * 0.24), (0.0, d * 0.24)], field, "stone", sides=22, crease=35)
        eye = [(-0.44 + 0.88 * i / 8, -0.25 * math.sin(math.pi * i / 8)) for i in range(8)] + [(0.44 - 0.88 * i / 8, 0.25 * math.sin(math.pi * i / 8)) for i in range(8)]
        plate_on(g, [(x * r, z * r) for x, z in eye], d * 1.9, d * 2.2, gear, mat)
        lathe(g, (0, d * 2.2, 0), [(r * 0.215, 0.0), (r * 0.2, d * 0.3), (r * 0.13, d * 0.4), (0.0, d * 0.42)], "glow_red" if lit else iris, "glow" if lit else mat, sides=16, crease=50)
        lathe(g, (0, d * 2.6, 0), [(r * 0.09, -d * 0.1), (r * 0.085, d * 0.12), (0.0, d * 0.14)], "black", mat, sides=10, crease=35)


# ---------------------------------------------------------------------------
# the dam
# ---------------------------------------------------------------------------

SL = 0.55                                   # how far the valley face runs out for every metre down
FALL = normalize(v3(0, SL, 1))              # out of the sloping face
RISE = normalize(v3(0, 1, -SL))             # up it
LIFT = 53.0 / 16                            # height of one pour of concrete
STEP = 0.6                                  # each stands this far forward of the one above it: a ledge where snow lies
STEEP = SL - STEP / LIFT                    # so the pours themselves are steeper than the face
OUT = normalize(v3(0, STEEP, 1))
FOOT = -56.0
STRIPS = (27.0, 41.0, 48.0, 55.0)           # the buttresses of either wing
BLOCK, BLOCK_Z, WING_Z, HALF = 20.0, 15.0, 9.0, 60.0


def face_z(y, z0=WING_Z):
    """How far out the valley face stands at height y (the edges of its ledges); z0: at the crest."""
    return z0 + SL * max(-3.0 - y, 0.0)


def face_y(z, z0):
    """At what height the valley face stands at z."""
    return -3.0 - (z - z0) / SL


def joint(k):
    """Height of the upper edge of pour k."""
    return -3.0 - k * LIFT


class Face:
    """The sloping valley face, built up in pours: every bay of every pour has a grey of its own, and what runs down it takes that up."""

    def __init__(self, g, rng, joints):
        self.g, self.rng, self.joints = g, rng, sorted(joints)
        self.greys = {}

    def grey(self, x, k):
        key = (sum(j < x for j in self.joints), k)
        if key not in self.greys:
            r = random.Random(key[0] * 97 + k * 13 + 5)
            f = r.uniform(0.82, 1.0) * (1 - 0.1 * k / 15)
            w = r.uniform(-0.02, 0.02)
            self.greys[key] = (f * (0.95 + w), f * 0.98, f * (1 - w))
        return self.greys[key]

    @staticmethod
    def pour_at(y):
        return min(max(int((-3.0 - y) / LIFT + 1e-6), 0), 15)

    def z(self, y, z0, off=0.0):
        """How far out the pour itself stands at height y."""
        t = joint(self.pour_at(y))
        return face_z(t, z0) + STEEP * max(t - y, 0.0) + off

    def at(self, z0, off=0.0):
        return lambda x, y: (v3(x, y, self.z(y, z0, off)), OUT)

    def pour(self, x0, x1, k, z0, holes=(), step=3.6, col=C, ledge=True, shade=1.0):
        """Pour k between x0 and x1, holes [(x0, y0, x1, y1), ...] left open, with the ledge at its foot."""
        g, t, b = self.g, joint(k), joint(k + 1)
        z = lambda y: face_z(t, z0) + STEEP * (t - y)
        i = here(g, "stone")
        ys = sorted({b, t} | {q for h in holes for q in (h[1], h[3])})
        for ya, yb in zip(ys, ys[1:]):
            cur, spans = x0, []
            for h in sorted(holes):
                if h[1] < (ya + yb) / 2 < h[3]:
                    spans.append((cur, h[0]))
                    cur = h[2]
            for a, c in spans + [(cur, x1)]:
                n = max(1, int(round((c - a) / step)))
                for j in range(n):
                    p, q = a + (c - a) * j / n, a + (c - a) * (j + 1) / n
                    oriented(g, [(p, ya, z(ya)), (q, ya, z(ya)), (q, yb, z(yb)), (p, yb, z(yb))], OUT, col, "stone")
        if ledge and k < 15:
            oriented(g, [(x0, b, z(b)), (x1, b, z(b)), (x1, b, z(b) + STEP), (x0, b, z(b) + STEP)], UP, col, "stone")
        dye(g, "stone", i, [f * shade for f in self.grey((x0 + x1) / 2, k)])

    def run(self, x, y0, y1, w, a, z0, target=SOOT, col=C):
        """Something dark that has run down the face from y0 to y1: strongest above, lost in the grey of the concrete to both sides and below."""
        base = [min(t / max(q, 1e-4), 1.0) for q, t in zip(S._lin(glb.PALETTE[col]), S._lin(target))]
        ph, y = self.rng.uniform(0, 6), y0
        if level() == 2:
            return
        while y > y1 + 0.05:
            k = self.pour_at(y - 1e-4)
            low = max(y1, joint(k + 1))
            rows = []
            for yy in (y, low):
                t = (y0 - yy) / (y0 - y1)
                ww, s = w * (1 - 0.5 * t), a * (1 - t) ** 0.8
                xc, zz = x + 0.12 * w * math.sin(ph + t * 5), face_z(joint(k), z0) + STEEP * (joint(k) - yy) + 0.035
                q = self.grey(x, k)
                rows.append([(v3(xc + u * ww / 2, yy, zz), OUT, tint(*(c * (1 + (f - 1) * (0.0 if u else s)) for c, f in zip(q, base)))) for u in (-1, 0, 1)])
            S.stained(self.g, rows, col, "stone")
            y = low


def buttress(g, x, w, z0, rng):
    """An upright strip on the sloping face that steps back over every second joint, snow on its shoulders, a stepped head under the cornice."""
    top, first = 1.5, True
    for k in range(0, 16, 2):
        t, b = (-1.35 if first else joint(k)), joint(k + 2)
        zt, zb = face_z(joint(k), z0) + (0.62 if first else top), face_z(joint(k), z0) + top + STEEP * 2 * LIFT
        i = here(g, "stone")
        pts = [(t, zt), (-3.0, zt), (b, zt + STEEP * 2 * LIFT)] if first else [(t, zt), ((t + b) / 2, (zt + zb) / 2), (b, zb)]
        for (ya, za), (yb, zc) in zip(pts, pts[1:]):
            n = v3(0, STEEP if ya <= -3.0 else 0, 1)
            oriented(g, [(x - w / 2, ya, za), (x + w / 2, ya, za), (x + w / 2, yb, zc), (x - w / 2, yb, zc)], n, C, "stone")
            for s in (-1, 1):
                oriented(g, [(x + s * w / 2, ya, za), (x + s * w / 2, yb, zc), (x + s * w / 2, yb, zc - 2.4), (x + s * w / 2, ya, za - 2.4)], (s, 0, 0), C, "stone")
        dye(g, "stone", i, (rng.uniform(0.86, 0.97),) * 3)
        if k < 14:                                                       # the shoulder of the next piece
            zn = face_z(b, z0) + top
            oriented(g, [(x - w / 2, b, pts[-1][1]), (x + w / 2, b, pts[-1][1]), (x + w / 2, b, zn), (x - w / 2, b, zn)], UP, C, "stone")
            snow_bank(g, x - w / 2 - 0.05, x + w / 2 + 0.05, b, pts[-1][1], zn + 0.04, 0.55 if k < 9 else 0.4, rng, w)
        first = False
    for y, ww, d in ((-1.62, w + 0.6, 1.0), (-2.05, w + 0.3, 0.84)):
        bbox(g, (x, y, z0 + d / 2), (ww, 0.44, d), PALE, "stone", 0.04, "ZxXy")


def gallery_window(g, dark, rng, F, x, yb, w, h, z0, lit=0.3):
    """A small window of the galleries inside the dam: an upright pane deep in the sloping face between a stone hood and a sill."""
    zt, zb = F.z(yb + h, z0), F.z(yb, z0)
    zg = zt - 0.35
    tgt, col, mat = P.pane_target(g, dark, rng, lit)
    if level() == 2:                                                              # from afar: the pane, the hood
        oriented(tgt, [(x - w / 2, yb, zb), (x + w / 2, yb, zb), (x + w / 2, yb + h, zt), (x - w / 2, yb + h, zt)], OUT, col, mat)
        qbox(g, (x, yb + h + 0.2, zt + 0.1), (w + 0.7, 0.4, 0.75), PALE, "stone", "ZY")
        return
    i = here(g, "stone")
    for s in (-1, 1):
        oriented(g, [(x + s * w / 2, yb, zg), (x + s * w / 2, yb, zb), (x + s * w / 2, yb + h, zt), (x + s * w / 2, yb + h, zg)], (-s, 0, 0), C, "stone")
    oriented(g, [(x - w / 2, yb + h, zg), (x + w / 2, yb + h, zg), (x + w / 2, yb + h, zt), (x - w / 2, yb + h, zt)], (0, -1, 0), C, "stone")
    dye(g, "stone", i, (0.6, 0.6, 0.6))
    oriented(g, [(x - w / 2, yb, zg), (x + w / 2, yb, zg), (x + w / 2, yb, zb), (x - w / 2, yb, zb)], UP, C, "stone")
    oriented(tgt, [(x - w / 2, yb, zg), (x + w / 2, yb, zg), (x + w / 2, yb + h, zg), (x - w / 2, yb + h, zg)], (0, 0, 1), col, mat)
    qbox(g, (x, yb + h / 2, zg + 0.03), (0.07, h, 0.05), STEEL, "cloth", "Z")
    qbox(g, (x, yb + h * 0.55, zg + 0.03), (w, 0.07, 0.05), STEEL, "cloth", "Z")
    qbox(g, (x, yb + h + 0.2, zt + 0.1), (w + 0.7, 0.4, 0.75), PALE, "stone", "ZxXyY")
    qbox(g, (x, yb - 0.11, zb + 0.08), (w + 0.5, 0.22, 0.5), PALE, "stone", "ZxXY")


def face_balcony(g, x, y, z0, rng, w=5.0, door=1.5):
    """A way out of the galleries: a steel door in a little stone house on the slope, a slab on brackets, iron railings, a lamp."""
    zh = face_z(y, z0) + 0.3
    hh, hw = 3.0, door + 1.5
    bbox(g, (x, y + hh / 2, zh - 1.3), (hw, hh, 2.6), PALE, "stone", 0.05, "ZxX")
    bbox(g, (x, y + hh + 0.16, zh - 1.15), (hw + 0.6, 0.34, 3.0), PALE, "stone", 0.05, "ZxXyY")
    snow_bed(g, rect(x - hw / 2 - 0.26, x + hw / 2 + 0.26, zh - 2.3, zh + 0.32), y + hh + 0.33, 0.4, rng, 0.1, 1.4)
    icicles(g, (x - hw / 2 - 0.25, y + hh, zh + 0.3), (x + hw / 2 + 0.25, y + hh, zh + 0.3), 9, rng, 0.2, 0.9, 0.06)
    for s in (-1, 1):
        qbox(g, (x + s * (door / 2 + 0.16), y + 1.2, zh + 0.05), (0.32, 2.4, 0.1), SMOOTH, "stone", "ZxXY")
        qbox(g, (x + s * door / 4, y + 1.12, zh + 0.03), (door / 2 - 0.03, 2.24, 0.06), "enamel_green", "cloth", "ZxX")
        qbox(g, (x + s * 0.12, y + 1.1, zh + 0.08), (0.05, 0.4, 0.05), IRON, "cloth", "Z")
    qbox(g, (x, y + 2.4, zh + 0.07), (door + 0.64, 0.3, 0.14), SMOOTH, "stone", "ZxXyY")
    lathe(g, (x, y + 2.78, zh + 0.3), [(0.28, 0.0), (0.0, 0.14)], STEEL, "cloth", sides=6)
    lathe(g, (x, y + 2.68, zh + 0.3), [(0.0, -0.14), (0.12, -0.05), (0.1, 0.06)], "glow_yellow", "glow", sides=6)
    d = 1.7
    bbox(g, (x, y - 0.17, zh + d / 2 - 0.1), (w, 0.34, d + 0.2), PALE, "stone", 0.05, "ZxXyY")
    for s in (-1, 1):                                                     # brackets
        q = [(y - 0.34, zh - 0.5), (y - 0.34, zh + d - 0.25), (y - 0.95, zh + d - 0.35), (y - 2.6, zh + 0.75)]
        for e in (-1, 1):
            oriented(g, [(x + s * w * 0.3 + e * 0.25, a, b) for a, b in q], (e, 0, 0), C, "stone")
        for (a, b), (c, e) in zip(q[1:], q[2:]):
            oriented(g, [(x + s * w * 0.3 - 0.25, a, b), (x + s * w * 0.3 + 0.25, a, b), (x + s * w * 0.3 + 0.25, c, e), (x + s * w * 0.3 - 0.25, c, e)], (0, -0.4, 1), C, "stone")
    e, f = w / 2 - 0.08, zh + d - 0.1
    S.rails(g, [(x - e, y, zh - 0.1), (x - e, y, f), (x + e, y, f), (x + e, y, zh - 0.1)], 1.1, 1.25, IRON, 1, 0.045)
    snow_ridge(g, (x - e, y, f - 0.14), (x + e, y, f - 0.14), 0.3, 0.18, rng, 0.02, 1.6)
    icicles(g, (x - e, y - 0.34, f + 0.05), (x + e, y - 0.34, f + 0.05), 12, rng, 0.15, 1.0, 0.06)


def big_emblem(g, x, y, r, rng):
    """The regime's emblem on a stone drum that leans out of the slope, so that it looks across the gorge; snow on its shoulder."""
    n = normalize(v3(0, 0.26, 1))
    up = normalize(v3(0, 1, -0.26))
    c = v3(x, y, face_z(y - r * up[1]) + 0.4 + r * up[2])                       # its lowest point just clears the ledges
    lathe(g, c, [(r * 1.1, -4.2), (r * 1.1, -0.45), (r * 1.06, -0.3), (r * 0.99, -0.3)], C, "stone", sides=32, axis=n, crease=30, colors=[C, PALE, PALE])
    emblem_relief(g, c, n, up, r, 0.42)
    rows = []
    for k in range(11):
        a = math.radians(28 + 124 * k / 10)
        d = v3(math.cos(a), 0, 0) + up * math.sin(a)
        h = 0.5 * math.sin(math.pi * (k + 0.35) / 10.7) ** 0.7 * rng.uniform(0.85, 1.1)
        q = c + d * r * 1.1
        rows.append([q + n * 0.02 - n * 0.52 - d * 0.02, q + d * h * 0.35 - n * 0.42, q + d * h - n * 0.8, q + d * h * 0.95 - n * 1.9, q - n * 3.6])
    skin(g, rows, up, "snow", crease=85)


def _wing(g, dark, rng, F, s):
    """One wing of the valley face, s: -1 or 1."""
    big = 34.0                                                                 # the wide bay with the emblem and the balconies
    bays = [(BLOCK, STRIPS[0], (-1.6, 1.6)), (STRIPS[0], STRIPS[1], (-4.4, -2.2, 0.0, 2.2, 4.4)), (STRIPS[1], STRIPS[2], (-1.6, 1.6)), (STRIPS[2], STRIPS[3], (-1.6, 1.6)), (STRIPS[3], HALF, (0.0,))]
    W, HH = 1.05, 1.55
    for x0, x1, dxs in bays:
        wide = x1 - x0 > 9
        xm = (x0 + x1) / 2 + (0.45 if x1 == HALF else (-0.45 if x0 == BLOCK else 0.0))
        for k in range(16):
            row = ({4: dxs, 9: (-4.6, 4.6)} if wide else {1: dxs, 5: dxs, 9: dxs, 12: dxs}).get(k, ())
            wins = [(s * (xm + d), joint(k + 1) + 0.85) for d in row]
            F.pour(*sorted((s * x0, s * x1)), k, WING_Z, [(x - W / 2, y, x + W / 2, y + HH) for x, y in wins], shade=0.84 if wide and k <= 3 else 1.0)
            for x, y in wins:
                gallery_window(g, dark, rng, F, x, y, W, HH, WING_Z, 0.45)
                F.run(x + rng.choice((-0.62, 0.0, 0.62)), y - 0.22, y - rng.uniform(4, 9), rng.uniform(0.6, 1.3), rng.uniform(0.35, 0.7), WING_Z)
    for x in STRIPS:
        buttress(g, s * x, 1.7, WING_Z, rng)
    y, h, d = joint(4), 0.85, 0.8                                                    # high up, so that one sees it over the parapet of the bridge; a beam below it
    big_emblem(g, s * big, -8.75, 4.5, rng)
    bbox(g, (s * big, y + 0.1, face_z(y) + d / 2 - 0.45), (12.4, h, d + 0.9), PALE, "stone", 0.06, "ZyY")
    snow_bank(g, s * big - 6.1, s * big + 6.1, y + 0.1 + h / 2, face_z(y) - 0.55, face_z(y) + d - 0.02, 0.34, rng, 2.4)
    face_balcony(g, s * big, joint(7), WING_Z, rng, 6.4, 1.9)
    face_balcony(g, s * big, joint(12), WING_Z, rng, 4.4, 1.2)
    y0, y1, xl = joint(7) - 2.3, joint(12) + 0.5, s * 36.6                          # a ladder from one to the other
    for q in (-0.28, 0.28):
        beam(g, (xl + q, y0, face_z(y0) + 0.3), (xl + q, y1, face_z(y1) + 0.3), 0.07, 0.09, IRON, "cloth", up=FALL, bevel=0, faces="xXZ")
    for k in range(24):
        y = y0 + (y1 - y0) * (k + 0.5) / 24
        qbox(g, (xl, y, face_z(y) + 0.3), (0.56, 0.06, 0.06), IRON, "cloth", "ZY")
    for x, k in ((23.2, 11), (44.5, 14), (51.5, 11), (30.8, 11)):                   # drains and what comes out of them
        y = joint(k) - 1.1
        p = v3(s * x, y, F.z(y, WING_Z))
        lathe(g, p, [(0.42, -0.4), (0.42, 0.95), (0.3, 0.95), (0.0, 0.5)], "rust_dark", "cloth", sides=8, axis=(0, 0, 1), crease=30, colors=["rust_dark", "rust_dark", "black"])
        F.run(s * x, y - 0.35, max(y - 9.0, FOOT + 0.5), 1.9, 0.85, WING_Z, SEEP)
        ice_curtain(g, F.at(WING_Z), s * x - 0.9, s * x + 0.9, y - 0.3, min(rng.uniform(5, 8), y - FOOT - 1.0), 0.42, rng, 0.45)
        icicles(g, p + v3(-0.25, -0.38, 0.9), p + v3(0.25, -0.38, 0.9), 4, rng, 0.4, 1.5, 0.09)
    a, b = sorted((s * BLOCK, s * HALF))                                             # the plinth at the foot
    zt = face_z(-52.7) + 1.7
    i = here(g, "stone")
    for k in range(8):
        p, q = a + (b - a) * k / 8, a + (b - a) * (k + 1) / 8
        oriented(g, [(p, FOOT, zt), (q, FOOT, zt), (q, -52.7, zt), (p, -52.7, zt)], (0, 0, 1), C, "stone")
    dye(g, "stone", i, (0.78, 0.78, 0.76))
    snow_bank(g, a, b, -52.7, face_z(-52.7) - 0.6, zt + 0.05, 0.7, rng, 3.0)
    oriented(g, [(a, -52.7, face_z(-52.7) - 0.7), (b, -52.7, face_z(-52.7) - 0.7), (b, -52.7, zt), (a, -52.7, zt)], UP, C, "stone")


SPILL = (-10.0, 0.0, 10.0)                  # the middles of the three spillways, each 6 m wide
PIERS = (-15.0, -5.0, 5.0, 15.0)            # and of the piers beside them, 4 m thick
CHUTE = 1.7                                 # how deep the chutes lie in the face
TEETH = (38.78, -46.06, 46.9, -48.6)        # the walls between the buckets: (z, y) of their upper and lower end


def chute_line():
    """(z, y) down a chute: the sill, over its rounded edge, down the slope, round the bucket to its lip."""
    line = [(12.4, -9.0), (14.2, -9.0), (15.4, -9.12), (16.4, -9.5), (17.2, -10.2), (18.2, -11.7)]
    line += [(BLOCK_Z - CHUTE + SL * (-3.0 - y), y) for y in [joint(k) for k in range(3, 14)] + [-47.6]]
    z, y = line[-1]
    n, R = (math.sin(math.atan(1 / SL)), math.cos(math.atan(1 / SL))), 6.0
    a0, a1 = math.atan2(n[0], n[1]), math.radians(-22)
    for k in range(1, 7):
        a = a0 + (a1 - a0) * k / 6
        line.append((z + R * n[0] - R * math.sin(a), y + R * n[1] - R * math.cos(a)))
    return line


def _spillways(g, dark, rng, F):
    """The block in the middle: three mouths between piers with round noses, the chutes, the buckets at their foot."""
    Z0, TOP = BLOCK_Z, -3.2
    line = chute_line()
    floor = lambda z: float(np.interp(z, [p[0] for p in line], [p[1] for p in line]))
    wall = lambda z: float(np.interp(z, TEETH[::2], TEETH[1::2]))
    zf = face_z(-5.5, Z0)
    for s in (-1, 1):
        for k in range(16):
            F.pour(*sorted((s * 17.0, s * BLOCK)), k, Z0)
            if k >= 1:
                F.pour(*sorted((s * 13.0, s * 17.0)), k, Z0, ledge=k < 13)
                w = [(s * 5.0 - 0.45, joint(k + 1) + 0.8, s * 5.0 + 0.45, joint(k + 1) + 2.4)] if k in (4, 7, 10) else []
                F.pour(*sorted((s * 3.0, s * 7.0)), k, Z0, w, ledge=k < 13)
                for x0, y0, x1, y1 in w:
                    gallery_window(g, dark, rng, F, (x0 + x1) / 2, y0, x1 - x0, y1 - y0, Z0, 0.7)
                    F.run((x0 + x1) / 2, y0 - 0.25, y0 - 8, 1.0, 0.55, Z0)
            t, b = joint(k), joint(k + 1)
            i = here(g, "stone")
            oriented(g, [(s * BLOCK, t, face_z(t, Z0)), (s * BLOCK, b, face_z(b, Z0) - STEP), (s * BLOCK, b, face_z(b, Z0) - 7), (s * BLOCK, t, face_z(t, Z0) - 7)], (s, 0, 0), C, "stone")
            dye(g, "stone", i, F.grey(s * 18.0, k))
        buttress(g, s * 18.5, 1.7, Z0, rng)
        fan(g, [(s * 17.0, TOP, 15.0), (s * 17.0, TOP, 18.2), (s * 17.0, face_y(18.2, Z0) - 0.8, 18.2), (s * 17.0, face_y(18.2, Z0) - 0.8, 17.0)], (s, 0, 0), C)
    for x in SPILL:
        for m, ((za, ya), (zb, yb)) in enumerate(zip(line, line[1:])):                # the floor, three strips wide, glazed with ice
            nn = normalize(v3(0, zb - za, ya - yb))
            for j, f in enumerate((0.92, 0.74, 0.92)):
                i = here(g, "stone")
                a, b = x + (-3.0, -1.9, 1.9)[j], x + (-1.9, 1.9, 3.0)[j]
                oriented(g, [(a, ya, za), (b, ya, za), (b, yb, zb), (a, yb, zb)], nn, "ice" if m > 1 else DARK, "stone")
                dye(g, "stone", i, (f * 0.86, f * 0.94, f) if m > 1 else (0.3, 0.3, 0.3))
        zl, yl = line[-1]
        oriented(g, [(x - 3, yl, zl), (x + 3, yl, zl), (x + 3, FOOT, zl), (x - 3, FOOT, zl)], (0, 0, 1), C, "stone")
        icicles(g, (x - 2.9, yl, zl + 0.05), (x + 2.9, yl, zl + 0.05), 14, rng, 0.4, 2.6, 0.13)
        # inside the mouth: the dark, the ceiling, the lower edge of the gate drawn up into its slot
        quad(g, [(x - 3, -9.0, 12.4), (x + 3, -9.0, 12.4), (x + 3, -5.5, 12.4), (x - 3, -5.5, 12.4)], "black", "cloth")
        oriented(g, [(x - 3, -5.5, 12.4), (x + 3, -5.5, 12.4), (x + 3, -5.5, zf), (x - 3, -5.5, zf)], (0, -1, 0), DARK, "stone")
        bbox(g, (x, -6.1, 14.9), (6.0, 1.4, 0.24), "steel_boot", "cloth", 0.02, "Zy")
        for y in (-5.75, -6.25, -6.75):
            qbox(g, (x, y, 15.1), (6.0, 0.12, 0.2), "rust_dark", "cloth", "ZyY")
        for q in range(-2, 3):
            qbox(g, (x + q * 1.2, -6.1, 15.08), (0.12, 1.3, 0.14), "rust_dark", "cloth", "ZxX")
        # the wall above it with its architrave
        oriented(g, [(x - 3, -3.0, Z0), (x + 3, -3.0, Z0), (x + 3, -5.5, zf), (x - 3, -5.5, zf)], FALL, C, "stone")
        bbox(g, (x, -5.15, zf + 0.1), (6.0, 0.7, 0.9), PALE, "stone", 0.06, "ZyY")
        snow_bank(g, x - 3.0, x + 3.0, -4.8, zf - 0.38, zf + 0.55, 0.4, rng, 1.5)
        icicles(g, (x - 2.9, -5.5, zf + 0.5), (x + 2.9, -5.5, zf + 0.5), 18, rng, 0.25, 1.8, 0.1)
        for s in (-1, 1):                                                              # cheeks of mouth and chute
            xx, out = x + s * 3.0, (-s, 0, 0)
            i = here(g, "stone")
            for a, b in ((12.4, 14.2), (14.2, 15.4), (15.4, zf)):
                oriented(g, [(xx, floor(a), a), (xx, floor(b), b), (xx, -5.5, b), (xx, -5.5, a)], out, DARK, "stone")
            dye(g, "stone", i, (0.5, 0.5, 0.5))
            oriented(g, [(xx, TOP, 15.05), (xx, TOP, zf), (xx, -5.5, zf)], out, C, "stone")
            i = here(g, "stone")
            for a, b in ((zf, 17.2), (17.2, 18.2)):
                oriented(g, [(xx, floor(a), a), (xx, floor(b), b), (xx, TOP, b), (xx, TOP, a)], out, C, "stone")
            z1, z2 = face_z(joint(2), Z0) - STEP, face_z(joint(3), Z0) - STEP
            ys = joint(1) - (18.2 - face_z(joint(1), Z0)) / STEEP
            fan(g, [(xx, floor(18.2), 18.2), (xx, ys, 18.2), (xx, joint(2), z1), (xx, joint(2), z1 + STEP), (xx, joint(3), z2), (xx, joint(3), line[6][0])], out, C)
            for k in range(3, 13):
                t, b = joint(k), joint(k + 1)
                oriented(g, [(xx, t, face_z(t, Z0)), (xx, b, face_z(b, Z0) - STEP), (xx, b, face_z(b, Z0) - CHUTE), (xx, t, face_z(t, Z0) - CHUTE)], out, C, "stone")
            dye(g, "stone", i, (0.72, 0.72, 0.7))
            i = here(g, "stone")                                                          # round the bucket: up to the top of the wall beside it
            m = next(k for k, p in enumerate(line) if p[1] < joint(13) + 0.01)
            for (za, ya), (zb, yb) in zip(line[m:], line[m + 1:]):
                a, b = max(za, TEETH[0]), max(zb, TEETH[0])
                oriented(g, [(xx, ya, za), (xx, yb, zb), (xx, wall(b), b), (xx, wall(a), a)], out, C, "stone")
            oriented(g, [(xx, wall(46.9), 46.9), (xx, wall(zl), zl), (xx, FOOT, zl), (xx, FOOT, 46.9)], out, C, "stone")
            dye(g, "stone", i, (0.66, 0.66, 0.64))
            for y0, L in ((-12.5, 12.0), (-22.0, 14.0), (-33.0, 13.0)):                      # ice along both edges
                e = xx - s * rng.uniform(1.2, 1.9)
                ice_curtain(g, lambda u, y: (v3(u, y, face_z(y, Z0) - CHUTE), FALL), min(xx - s * 0.05, e), max(xx - s * 0.05, e), y0, L, 0.5, rng, 0.42, rows=6)
    n = 12
    nrm = [v3(math.cos(math.pi * k / n), 0, math.sin(math.pi * k / n)) for k in range(n + 1)]
    for x in PIERS:
        # the pier: a round nose that dies into the slope, a stepped cap with snow and a lantern
        arc = [(x + 2.0 * q[0], 18.2 + 2.0 * q[2]) for q in nrm]
        i = here(g, "stone")
        for k in range(n):
            (xa, za), (xb, zb) = arc[k], arc[k + 1]
            ya, yb = face_y(za, Z0) - 1.0, face_y(zb, Z0) - 1.0
            for u in range(3):
                q = [(xa, TOP + (ya - TOP) * u / 3, za), (xb, TOP + (yb - TOP) * u / 3, zb), (xb, TOP + (yb - TOP) * (u + 1) / 3, zb), (xa, TOP + (ya - TOP) * (u + 1) / 3, za)]
                oriented(g, q, nrm[k] + nrm[k + 1], C, "stone", normals=[nrm[k], nrm[k + 1], nrm[k + 1], nrm[k]])
        dye(g, "stone", i, (0.93, 0.95, 0.96))
        outline = [(x - 2.0, 14.9), (x + 2.0, 14.9)] + arc
        for o, y0, y1 in ((0.24, TOP, TOP + 0.42), (0.12, TOP - 0.8, TOP - 0.5), (0.12, TOP - 1.3, TOP - 1.1)):
            S.slab(g, S.grow(outline, o), y0, y1, PALE, "stone", top=PALE, bottom=True, crease=30)
        snow_bed(g, S.grow(outline, 0.14), TOP + 0.42, 0.45, rng, 0.1, 1.1, 0.5)
        lantern(g, (x, TOP + 0.75, 18.5), 1.5, rng)
        for k in range(10) if abs(x) < 10 else ():                                          # a level gauge on the middle piers
            qbox(g, (x, -5.0 - k * 0.55, 20.2), (0.66, 0.55, 0.14), "white" if k % 2 else "black", "cloth", "ZxX")
        for q in (-0.75, 0.0, 0.75) if abs(x) > 10 else ():                                  # ribs on the outer ones
            bbox(g, (x + q, -7.6, 18.2 + math.sqrt(4 - q * q)), (0.3, 5.2, 0.4), PALE, "stone", 0.04, "ZxXY")
        # its wall runs on between the buckets and ends in a nose too
        z0, y0, z1, y1 = TEETH
        i = here(g, "stone")
        for k in range(n):
            q = [(x + 2.0 * nrm[j][0], y, z1 + 2.0 * nrm[j][2]) for j, y in ((k, y1), (k + 1, y1), (k + 1, FOOT), (k, FOOT))]
            oriented(g, q, nrm[k] + nrm[k + 1], C, "stone", normals=[nrm[k], nrm[k + 1], nrm[k + 1], nrm[k]])
        oriented(g, [(x - 2, y0, z0), (x + 2, y0, z0), (x + 2, y1, z1), (x - 2, y1, z1)], UP, C, "stone")
        dye(g, "stone", i, (0.8, 0.82, 0.82))
        snow_bed(g, S.grow([(x - 2.0, z1 - 0.1), (x + 2.0, z1 - 0.1)] + [(x + 2.0 * q[0], z1 + 2.0 * q[2]) for q in nrm[::2]], -0.05), y1, 0.6, rng, 0.12, 1.6, 0.6)
        snow_ridge(g, (x, y0, z0 + 0.2), (x, y1, z1), 3.8, 0.45, rng, 0.08, 2.4)
        if abs(x) > 10:
            s = 1 if x > 0 else -1
            fan(g, [(s * 17.0, y0, z0), (s * 17.0, y1, z1), (s * 17.0, FOOT, z1), (s * 17.0, FOOT, 43.0)], (s, 0, 0), C)
    for x in SPILL:                                                                          # the keeper's footbridge from pier to pier
        y = TOP + 0.5
        for z in (16.6, 17.8):
            beam(g, (x - 3.2, y - 0.1, z), (x + 3.2, y - 0.1, z), 0.14, 0.26, STEEL, "cloth", up=UP, bevel=0, faces="xXzZ")
            S.rails(g, [(x - 3.1, y + 0.08, z), (x + 3.1, y + 0.08, z)], 1.05, 1.55, IRON, 1, 0.045)
        qbox(g, (x, y + 0.06, 17.2), (6.4, 0.07, 1.3), IRON, "cloth", "yY")


def lantern(g, p, h, rng, col=IRON, lit="glow_yellow"):
    """A squat glazed lantern on a stone foot, h high in all."""
    p = v3(p)
    r = h * 0.2
    with polygonal():
        lathe(g, p, [(r * 1.7, 0.0), (r * 1.7, h * 0.16), (r * 1.25, h * 0.22)], PALE, "stone", sides=8, crease=25)
        lathe(g, p, [(r * 1.1, h * 0.2), (r * 1.25, h * 0.68)], lit, "glow", sides=6, crease=25)
        lathe(g, p, [(r * 1.55, h * 0.68), (r * 1.55, h * 0.73), (r * 0.8, h * 0.88), (r * 0.3, h * 0.92), (r * 0.3, h), (0.0, h * 1.03)], col, "cloth", sides=6, crease=25)
        for k in range(6):
            a = 2 * math.pi * k / 6
            u = v3(math.cos(a), 0, math.sin(a))
            beam(g, p + u * r * 1.14 + v3(0, h * 0.2, 0), p + u * r * 1.28 + v3(0, h * 0.7, 0), r * 0.16, r * 0.16, col, "cloth", up=u, bevel=0, faces="xXzZ")
    snow_cap(g, p + v3(0, h * 0.75, 0), r * 1.35, h * 0.2, rng, 6)


def _crest(g, rng):
    """The upper edge: a cornice on corbels round the valley side, a plain band towards the lake, the top itself."""
    X, B, Z0 = HALF, BLOCK, BLOCK_Z
    valley = [v3(-X, 0, WING_Z), v3(-B, 0, WING_Z), v3(-B, 0, Z0), v3(B, 0, Z0), v3(B, 0, WING_Z), v3(X, 0, WING_Z)]
    sweep(g, valley, [(0.0, -1.35), (0.78, -1.35), (0.92, -1.2), (0.92, -0.66), (0.8, -0.5), (0.0, -0.4)], PALE, "stone", axis=UP, caps=False, crease=30)
    sweep(g, valley, [(0.0, -3.1), (0.16, -3.05), (0.16, -2.75), (0.0, -2.66)], PALE, "stone", axis=UP, caps=False, crease=30)
    for a, b in zip(valley, valley[1:]):
        L = float(np.linalg.norm(b - a))
        t = (b - a) / L
        out = np.cross(t, UP)
        n = max(1, int(round(L / 3.4)))
        i = here(g, "stone")
        for k in range(n):
            p, q = a + t * L * k / n, a + t * L * (k + 1) / n
            for y0, y1 in ((-0.03, -1.35), (-1.35, -3.0)):
                oriented(g, [p + v3(0, y0, 0), q + v3(0, y0, 0), q + v3(0, y1, 0), p + v3(0, y1, 0)], out, C, "stone")
        dye(g, "stone", i, (0.84, 0.86, 0.87))
        m = int(round(L / 1.75))
        for k in range(m):                                                       # corbels
            c = a + t * L * (k + 0.5) / m
            if any(abs(abs(c[0]) - x) < 1.5 for x in STRIPS + (18.5,)) and abs(t[0]) > 0.5:
                continue
            w = t * 0.28
            pr = [(0.0, -1.35), (0.72, -1.35), (0.72, -1.62), (0.3, -2.3), (0.0, -2.3)]
            for e in (-1, 1):
                oriented(g, [c + w * e + out * o + v3(0, y, 0) for o, y in pr], t * e, PALE, "stone")
            for (o0, y0), (o1, y1) in zip(pr[1:], pr[2:-1]):
                oriented(g, [c - w + out * o0 + v3(0, y0, 0), c + w + out * o0 + v3(0, y0, 0), c + w + out * o1 + v3(0, y1, 0), c - w + out * o1 + v3(0, y1, 0)], out + v3(0, -0.6, 0), PALE, "stone")
        e = out * 0.44 + v3(0, -0.47, 0)
        ea, eb = [t * 0.44 * (1 if abs(p[0]) == B and p[2] == Z0 else -1 if abs(p[0]) == B else 0) for p in (a, b)]       # round the corners
        snow_ridge(g, a + e - ea, b + e + eb, 0.84, 0.36, rng, 0.07, 2.3)
        for _ in range(int(L / 6)):
            c = a + t * rng.uniform(0.5, L - 2.5) + out * 0.86
            icicles(g, c + v3(0, -1.35, 0), c + t * rng.uniform(1.0, 2.4) + v3(0, -1.35, 0), rng.randint(5, 9), rng, 0.2, 1.3, 0.07)
    lake = [v3(X, 0, -9.0), v3(B, 0, -9.0), v3(B, 0, -21.0), v3(-B, 0, -21.0), v3(-B, 0, -9.0), v3(-X, 0, -9.0)]
    sweep(g, lake, [(0.0, -0.95), (0.3, -0.85), (0.3, -0.32), (0.0, -0.22)], PALE, "stone", axis=UP, caps=False, crease=30)
    for a, b in zip(lake, lake[1:]):
        out = np.cross(normalize(b - a), UP)
        L = float(np.linalg.norm(b - a))
        n = max(1, int(round(L / 6)))
        for k in range(n):
            p, q = a + (b - a) * k / n, a + (b - a) * (k + 1) / n
            for y0, y1, f in ((-0.03, -1.0, 0.85), (-1.0, -2.6, 0.55), (-2.6, -9.0, 0.4)):          # wet and dark towards the water
                i = here(g, "stone")
                oriented(g, [p + v3(0, y0, 0), q + v3(0, y0, 0), q + v3(0, y1, 0), p + v3(0, y1, 0)], out, C, "stone")
                dye(g, "stone", i, (f * 0.96, f, f))
        icicles(g, a + out * 0.26 + v3(0, -0.9, 0), b + out * 0.26 + v3(0, -0.9, 0), int(L / 1.6), rng, 0.1, 0.5, 0.05)
    for x0, x1, z0, z1 in ((-X, -B, -9.0, WING_Z), (B, X, -9.0, WING_Z), (-B, B, -21.0, Z0)):
        for k in range(4):
            a, b = x0 + (x1 - x0) * k / 4, x0 + (x1 - x0) * (k + 1) / 4
            oriented(g, [(a, -0.03, z0), (b, -0.03, z0), (b, -0.03, z1), (a, -0.03, z1)], UP, C, "stone")
    for s in (-1, 1):                                                              # the ends, buried in the rock
        fan(g, [(s * X, -0.03, -9.0), (s * X, -0.03, WING_Z), (s * X, -3.0, WING_Z), (s * X, joint(1), face_z(joint(1)) - STEP), (s * X, FOOT, face_z(FOOT) - STEP), (s * X, FOOT, -9.0)], (s, 0, 0), C)


@tessellation(0.5, 24)
def dam_wall():
    """The wall of the Kessel Dam, 120 m long and 56 m high: vertical towards the lake, sloping towards the valley in pours of concrete between
    stepped buttresses, the spillway block in its middle with three chutes between rounded piers, a corbelled cornice, the regime's emblem on
    either wing, windows, doors and balconies of the galleries, ice where the joints leak. Origin: the middle of the crest."""
    rng = random.Random(1901)
    foot = (0, FOOT, 0)
    g = local_geo(foot)
    dark = (local_geo(foot), local_geo(foot))
    F = Face(g, rng, [s * x for x in STRIPS + (BLOCK,) for s in (-1, 1)] + list(SPILL))
    for s in (-1, 1):
        _wing(g, dark, rng, F, s)
    _spillways(g, dark, rng, F)
    _crest(g, rng)
    clear = lambda x0, x1: not any(x0 < s * q + 0.9 and x1 > s * q - 0.9 for q in STRIPS + (BLOCK,) for s in (-1, 1)) and max(abs(x0), abs(x1)) < HALF
    for _ in range(40):                                                            # what the winters have done to it
        x = rng.choice((-1, 1)) * rng.uniform(21, 59)
        k = rng.choice((0, 0, 0, 2, 3, 4, 6, 7, 8, 10, 11, 13))
        y = joint(k) - 0.05
        L = min(rng.uniform(4, 15), y - FOOT - 1)
        if clear(x - 0.6, x + 0.6) and not (27 < abs(x) < 41 and k <= 4):
            F.run(x, y, y - L, rng.uniform(0.5, 1.8), rng.uniform(0.3, 0.75), WING_Z, rng.choice((SOOT, SOOT, SEEP)))
    for x, k, L, w in ((-23.0, 4, 11, 3.0), (-44.9, 3, 8, 3.4), (-52.0, 7, 12, 4.0), (-38.0, 6, 6, 2.6), (-30.2, 10, 10, 3.4), (-57.7, 4, 9, 2.6),
                       (23.8, 7, 11, 3.4), (43.6, 5, 9, 2.4), (51.9, 3, 13, 4.2), (38.4, 10, 9, 2.8), (29.8, 6, 5, 1.9), (57.6, 6, 8, 2.8)):
        y = joint(k) - 0.03
        F.run(x, y, max(y - L * 1.3, FOOT + 1), w * 1.25, 0.75, WING_Z, SEEP)
        ice_curtain(g, F.at(WING_Z), x - w / 2, x + w / 2, y, L, 0.5, rng, 0.62)
    for _ in range(60):                                                             # snow that stayed on the joints
        k, L = rng.randint(0, 14), rng.uniform(2.0, 6.0)
        x0 = rng.choice((-1, 1)) * rng.uniform(20.5, 59)
        if clear(x0, x0 + L) and not (27 < abs(x0) < 41 and k <= 4):
            snow_bank(g, x0, x0 + L, joint(k + 1), face_z(joint(k + 1)) - STEP, face_z(joint(k + 1)) + 0.03, 0.45, rng, 2.2)
    store("dam_wall", g, dark=dark, foot=foot, voxel=0.4, reach=6.0, floor=0.4, strength=1.0, mottle=0.16)


# ---------------------------------------------------------------------------
# at the foot of the dam
# ---------------------------------------------------------------------------

def flat_roof(g, x0, x1, z0, z1, y, rng, wall=0.55, h=0.8, t=0.42, col=SMOOTH):
    """A flat roof behind a parapet, everything under thick snow. y: the roof; the parapet stands h above it, `wall` thick."""
    oriented(g, [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], UP, "asphalt", "stone")
    for a, b, c, d in ((x0, x1, z1 - wall, z1), (x0, x1, z0, z0 + wall), (x0, x0 + wall, z0 + wall, z1 - wall), (x1 - wall, x1, z0 + wall, z1 - wall)):
        qbox(g, ((a + b) / 2, y + h / 2, (c + d) / 2), (b - a, h, d - c), col, "stone", "xXzZY")
    snow_bed(g, rect(x0 + wall - 0.03, x1 - wall + 0.03, z0 + wall - 0.03, z1 - wall + 0.03), y, t, rng, 0.0, 2.6, 0.7)
    for a, b in (((x0, z1 - wall / 2), (x1, z1 - wall / 2)), ((x1, z0 + wall / 2), (x0, z0 + wall / 2)), ((x0 + wall / 2, z0 + wall), (x0 + wall / 2, z1 - wall)), ((x1 - wall / 2, z1 - wall), (x1 - wall / 2, z0 + wall))):
        snow_ridge(g, (a[0], y + h, a[1]), (b[0], y + h, b[1]), wall, 0.3, rng, 0.06, 2.0)


@tessellation(0.18, 18)
def power_house():
    """The power house at the foot of the dam, 36 x 14 m: the machine hall of brick between concrete piers with five tall arched windows and the
    tail-race arches under them, the higher crane bay with its gable, gate and emblem, the lower switch annex with the lines going out through
    porcelain; flat roofs with a glazed monitor, ventilators and thick snow."""
    rng = random.Random(1920)
    g, dark = Geo(), (Geo(), Geo())
    BR, ST = "brick", SMOOTH
    ZF, ZB = 7.0, -7.0

    def side(x0, x1, z, n, y0, y1, rows=2, col=BR):
        """A stretch of wall facing +z or -z."""
        for k in range(rows):
            a, b = y0 + (y1 - y0) * k / rows, y0 + (y1 - y0) * (k + 1) / rows
            oriented(g, [(x0, a, z), (x1, a, z), (x1, b, z), (x0, b, z)], (0, 0, n), col, "stone")
    # --- the machine hall, x -9 .. 10
    X0, X1, H1 = -9.0, 10.0, 12.2
    bw = (X1 - X0) / 5
    side(X0, X1, ZB, -1, 0.0, H1, 3)
    for k in range(5):
        side(X0 + bw * k, X0 + bw * (k + 1), ZF, 1, 1.4, H1, 3)
    with frame([g, dark[0], dark[1]], (X0, 0, ZF), (1, 0, 0), (0, 0, 1)):
        w = X1 - X0
        bbox(g, (w / 2, 0.75, 0.12), (w, 1.5, 0.3), "granite", "stone", 0.05, "ZY")
        for k in range(5):
            c = bw * (k + 0.5)
            K.arch_window(g, dark, rng, c, 2.5, 2.3, 7.6, 0.75, 1.15, 5, 8, sur=ST, sw=0.26, key=ST, bar=STEEL)
            snow_shelf(g, (c - 1.4, 2.53, 0.02), (c + 1.4, 2.53, 0.02), (0, 0, 1), 0.24, 0.22, rng, 1.4)
            g.poly([v3(q[0], q[1], 0.285) for q in P.opening(c, 0.0, 2.0, 1.15, 0.5, 6)], "black", 0, "cloth")          # the tail race
            sweep(g, P.opening(c, 0.0, 2.0, 1.15, 0.5, 6), [(0.22, 0.27), (0.22, 0.4), (0.0, 0.4), (0.0, 0.28)], ST, "stone", axis=(0, 0, 1), caps=False, crease=30)
            icicles(g, (c - 0.8, 1.05, 0.4), (c + 0.8, 1.05, 0.4), 6, rng, 0.1, 0.6, 0.05)
        for k in range(6):
            x = min(max(bw * k, 0.45), w - 0.45)
            bbox(g, (x, (1.5 + H1) / 2, 0.16), (0.9, H1 - 1.5, 0.32), ST, "stone", 0.04, "ZxX")
            bbox(g, (x, H1 - 0.75, 0.24), (1.15, 0.5, 0.48), ST, "stone", 0.04, "ZxXy")
        sweep(g, [v3(0, H1 - 0.55, 0), v3(w, H1 - 0.55, 0)], [(0.0, 0.0), (0.3, 0.06), (0.3, 0.4), (0.48, 0.52), (0.48, 0.75), (0.0, 0.86)], ST, "stone", axis=UP, caps=True, crease=30)
        snow_shelf(g, (0, H1 + 0.22, 0.0), (w, H1 + 0.22, 0.0), (0, 0, 1), 0.46, 0.3, rng, 1.8)
        for k in range(5):
            icicles(g, (bw * k + 0.6, H1 - 0.15, 0.4), (bw * (k + 1) - 0.6, H1 - 0.15, 0.4), 7, rng, 0.15, 1.0, 0.06)
    for k in range(3):                                                               # its end, over the roof of the annex
        a, b = H1 * k / 3, H1 * (k + 1) / 3
        for z0, z1 in ((ZB, 0.0), (0.0, ZF)):
            oriented(g, [(X1, a, z0), (X1, a, z1), (X1, b, z1), (X1, b, z0)], (1, 0, 0), BR, "stone")
    with frame([g, dark[0], dark[1]], (X1, 0, ZF), (0, 0, -1), (1, 0, 0)):
        for x in (0.45, 4.8, 9.2, 13.55):
            bbox(g, (x, H1 / 2, 0.14), (0.9, H1, 0.28), ST, "stone", 0.04, "ZxX")
        for x in (2.6, 7.0, 11.4):
            tall_window(g, dark, rng, x, 9.35, 11.0, 2.2, 0.5, step=0.8)
        sweep(g, [v3(0, H1 - 0.55, 0), v3(14.0, H1 - 0.55, 0)], [(0.0, 0.0), (0.3, 0.06), (0.3, 0.4), (0.48, 0.52), (0.48, 0.75), (0.0, 0.86)], ST, "stone", axis=UP, caps=True, crease=30)
        snow_shelf(g, (0, H1 + 0.22, 0.0), (14.0, H1 + 0.22, 0.0), (0, 0, 1), 0.46, 0.3, rng, 2.2)
    for k in range(6):                                                               # the back towards the dam
        x = min(max(X0 + bw * k, X0 + 0.45), X1 - 0.45)
        qbox(g, (x, H1 / 2, ZB - 0.14), (0.9, H1, 0.28), ST, "stone", "zxX")
    flat_roof(g, X0, X1, ZB, ZF, H1 + 0.1, rng)
    # the monitor on its roof, glazed on both slopes, and the ventilators
    mx0, mx1, y0 = -6.0, 7.2, H1 + 0.1
    for q in (-1, 1):
        oriented(g, [(mx0, y0, q * 2.1), (mx1, y0, q * 2.1), (mx1, y0 + 0.85, q * 2.1), (mx0, y0 + 0.85, q * 2.1)], (0, 0, q), ST, "stone")
        n = 8
        a, b = v3(0, y0 + 0.85, q * 2.1), v3(0, y0 + 2.0, q * 0.75)
        for k in range(n):
            u0, u1 = mx0 + (mx1 - mx0) * k / n, mx0 + (mx1 - mx0) * (k + 1) / n
            tgt, col, mat = P.pane_target(g, dark, rng, 0.7)
            oriented(tgt, [a + v3(u0, 0, 0), a + v3(u1, 0, 0), b + v3(u1, 0, 0), b + v3(u0, 0, 0)], (0, 1, q), col, mat)
        for k in range(2 * n + 1):
            u = mx0 + (mx1 - mx0) * k / (2 * n)
            beam(g, a + v3(u, 0.02, q * 0.02), b + v3(u, 0.02, q * 0.02), 0.09 if k % 2 == 0 else 0.05, 0.07, STEEL, "cloth", up=(0, 1, q), bevel=0, faces="xXZ")
        beam(g, a + v3(mx0 - 0.05, 0, q * 0.03), a + v3(mx1 + 0.05, 0, q * 0.03), 0.16, 0.14, STEEL, "cloth", up=UP, bevel=0, faces="xXzZ")
    qbox(g, ((mx0 + mx1) / 2, y0 + 2.04, 0), (mx1 - mx0 + 0.3, 0.12, 1.75), STEEL, "cloth")
    snow_bed(g, rect(mx0 - 0.12, mx1 + 0.12, -0.85, 0.85, 0.1), y0 + 2.1, 0.42, rng, 0.08, 1.8, 0.4)
    for x in (mx0, mx1):
        fan(g, [(x, y0, -2.1), (x, y0, 2.1), (x, y0 + 0.85, 2.1), (x, y0 + 2.0, 0.75), (x, y0 + 2.0, -0.75), (x, y0 + 0.85, -2.1)], (1 if x > 0 else -1, 0, 0), ST)
    for x, z in ((-7.6, 3.6), (-2.6, 4.4), (2.4, 4.4), (8.2, 3.6), (0.0, -4.4), (5.2, -4.4)):
        lathe(g, (x, y0 + 0.2, z), [(0.34, 0.0), (0.34, 0.95), (0.62, 1.05), (0.62, 1.25), (0.3, 1.5), (0.0, 1.55)], "zinc", "cloth", sides=10, crease=35)
        snow_cap(g, (x, y0 + 1.42, z), 0.56, 0.36, rng, 9)
    # --- the crane bay, x -18 .. -9: higher, its gable to the river
    X0, X1, H2 = -18.0, -9.0, 12.9
    xm, RG = (X0 + X1) / 2, 15.0
    for q, z in ((1, ZF + 0.6), (-1, ZB)):
        for k in range(3):
            a, b = H2 * k / 3, H2 * (k + 1) / 3
            oriented(g, [(X0, a, z), (X1, a, z), (X1, b, z), (X0, b, z)], (0, 0, q), BR, "stone")
        oriented(g, [(X0, H2, z), (X1, H2, z), (xm, RG, z)], (0, 0, q), BR, "stone")
    for x, q in ((X0, -1), (X1, 1)):
        for k in range(3):
            a, b = H2 * k / 3, H2 * (k + 1) / 3
            for z0, z1 in ((ZB, 0.0), (0.0, ZF + 0.6)):
                oriented(g, [(x, a, z0), (x, a, z1), (x, b, z1), (x, b, z0)], (q, 0, 0), BR, "stone")
    L = X1 - X0
    with frame([g, dark[0], dark[1]], (X0, 0, ZF + 0.6), (1, 0, 0), (0, 0, 1)):
        m = L / 2
        for q in (-1, 1):
            bbox(g, (m + q * (m + 2.75) / 2, 0.75, 0.1), (m - 2.7, 1.5, 0.26), "granite", "stone", 0.05, "ZYxX")
        for x in (0.5, L - 0.5):
            bbox(g, (x, (1.5 + H2) / 2, 0.16), (1.0, H2 - 1.5, 0.32), ST, "stone", 0.04, "ZxX")
            bbox(g, (x, H2 - 0.1, 0.05), (1.3, 0.7, 1.0), ST, "stone", 0.05)
            snow_bed(g, rect(x - 0.65, x + 0.65, -0.45, 0.55), H2 + 0.25, 0.35, rng, 0.06, 0.8)
        for q in (-1, 1):                                                           # coping up the gable
            K.coping(g, (m + q * (m + 0.05), H2 + 0.02, -0.1), (m, RG + 0.12, -0.1), 0.8, 0.24)
        bbox(g, (m, RG + 0.25, -0.1), (0.9, 0.6, 0.9), ST, "stone", 0.05)
        snow_bed(g, rect(m - 0.45, m + 0.45, -0.55, 0.35), RG + 0.55, 0.3, rng, 0.06, 0.8)
        out = P.opening(m, 0.0, 4.6, 6.4, 1.1, 8)                                      # the gate for the machines
        sweep(g, out, [(0.5, 0.0), (0.5, 0.34), (0.0, 0.34), (0.0, 0.1)], ST, "stone", axis=(0, 0, 1), caps=True, crease=30)
        g.poly([v3(q[0], q[1], 0.13) for q in out], "enamel_green", 0, "cloth")
        for q in (-1, 1):
            for x in (0.12, 2.16):
                qbox(g, (m + q * x, 2.8, 0.17), (0.18, 5.2, 0.08), STEEL, "cloth", "ZxX")
            for y in (0.3, 2.0, 3.7, 5.3):
                qbox(g, (m + q * 1.15, y, 0.165), (2.1, 0.18, 0.07), STEEL, "cloth", "ZyY")
        g.poly([v3(q[0], q[1], 0.15) for q in P.opening(m, 5.45, 3.4, 0.72, 0.5, 6)], "glow_window", 0, "glow")
        emblem_relief(g, (m, 9.6, 0.02), (0, 0, 1), (0, 1, 0), 1.5, 0.24)
        for q in (-1, 1):
            tall_window(g, dark, rng, m + q * 2.7, 7.6, 11.6, 0.8, 0.5)
        lathe(g, (m, 13.2, 0.0), [(0.62, 0.0), (0.62, 0.12), (0.46, 0.14), (0.46, 0.02)], ST, "stone", sides=14, axis=(0, 0, 1), crease=30)       # a round light
        lathe(g, (m, 13.2, 0.03), [(0.46, 0.0), (0.0, 0.0)], "glow_window", "glow", sides=14, axis=(0, 0, 1))
        for q in (-1, 1):
            wall_lantern(g, m + q * 3.15, 3.7, 1.0, 0.6)
    for q in (-1, 1):                                                                # its roof: thick snow on two slopes
        a, b = [(xm, RG + 0.02, z) for z in (ZF + 0.35, ZB)], [(xm + q * L / 2, H2 + 0.02, z) for z in (ZB, ZF + 0.35)]
        oriented(g, [*a, *b], (q, 2, 0), "slate", "stone")
        n = normalize(v3(q * (RG - H2), L / 2, 0))
        rows = []
        hs = random.Random(rng.random())
        for f, h in ((-0.03, 0.42), (0.35, 0.46), (0.72, 0.44), (0.98, 0.3), (1.02, 0.0)):
            rows.append([v3(xm + q * L / 2 * f, RG + (H2 - RG) * f, z) + n * (h * (hs.uniform(0.9, 1.1) if h else 1.0)) for z in np.linspace(ZB + 0.1, ZF + 0.12, 2 if level() == 2 else 6)])
        skin(g, rows, n, "snow", crease=80)
        for e in (0, -1):
            r = [w[e] for w in rows]
            fan(g, r + [v3(xm + q * L / 2, H2 - 0.05, r[0][2]), v3(xm, RG - 0.1, r[0][2])], (0, 0, 1 if e else -1), "snow")
    with frame([g, dark[0], dark[1]], (X0, 0, ZB), (0, 0, 1), (-1, 0, 0)):             # its outer side
        for z in (3.0, 7.3, 11.6):
            K.arch_window(g, dark, rng, z, 3.2, 1.7, 6.6, 0.45, 0.85, 4, 7, sur=ST, sw=0.22, bar=STEEL)
        bbox(g, (7.3, 0.75, 0.1), (14.7, 1.5, 0.26), "granite", "stone", 0.05, "ZY")
        sweep(g, [v3(0, H2 - 0.5, 0), v3(14.6, H2 - 0.5, 0)], [(0.0, 0.0), (0.26, 0.06), (0.26, 0.36), (0.42, 0.48), (0.0, 0.56)], ST, "stone", axis=UP, caps=True, crease=30)
    # --- the switch annex, x 10 .. 18
    X0, X1, H3, zf, zb = 10.0, 18.0, 8.2, 5.4, -6.0
    side(X0, X1, zf, 1, 0.0, H3, 2)
    side(X0, X1, zb, -1, 0.0, H3, 2)
    for k in range(2):
        a, b = H3 * k / 2, H3 * (k + 1) / 2
        for z0, z1 in ((zb, 0.0), (0.0, zf)):
            oriented(g, [(X1, a, z0), (X1, a, z1), (X1, b, z1), (X1, b, z0)], (1, 0, 0), BR, "stone")
    for o, r, n, w in (((X0, 0, zf), (1, 0, 0), (0, 0, 1), X1 - X0), ((X1, 0, zf), (0, 0, -1), (1, 0, 0), zf - zb)):
        with frame([g, dark[0], dark[1]], o, r, n):
            bbox(g, (w / 2, 0.6, 0.08), (w + 0.1, 1.2, 0.22), "granite", "stone", 0.05, "ZYxX")
            m = 3 if w < 9 else 4
            for k in range(m + 1):
                x = min(max(w * k / m, 0.35), w - 0.35)
                bbox(g, (x, (1.2 + H3) / 2, 0.1), (0.6, H3 - 1.2, 0.2), ST, "stone", 0.03, "ZxX")
            sweep(g, [v3(0, H3 - 0.5, 0), v3(w, H3 - 0.5, 0)], [(0.0, 0.0), (0.2, 0.05), (0.2, 0.32), (0.34, 0.42), (0.34, 0.6), (0.0, 0.66)], ST, "stone", axis=UP, caps=True, crease=30)
            for k in range(m):
                x = w * (k + 0.5) / m
                if w < 9 and k == 1:
                    with frame(g, (0, 0, 0.18), (1, 0, 0), (0, 0, 1)):
                        bbox(g, (x, 1.4, 0.0), (1.9, 2.8, 0.2), ST, "stone", 0.03, "ZxXY")
                        with frame(g, (0, 0.05, 0.11), (1, 0, 0), (0, 0, 1)):
                            steel_gate(g, x, 1.4, 2.3)
                else:
                    tall_window(g, dark, rng, x, 1.7, 3.7, 1.3, 0.4, spandrels=())
                if w < 9:                                                              # the lines go out through the wall
                    lathe(g, (x, 6.2, 0.0), [(0.46, 0.0), (0.46, 0.1), (0.3, 0.12), (0.0, 0.12)], ST, "stone", sides=12, axis=(0, 0, 1), crease=30)
                    porcelain(g, (x, 6.2, 0.1), (0, 0.28, 1), 1.25, 0.2, 6, "insulator", 0.5, 8, taper=0.25)
                    rod(g, v3(x, 6.2, 0.1) + normalize(v3(0, 0.28, 1)) * 1.24, v3(x, 6.2, 0.1) + normalize(v3(0, 0.28, 1)) * 1.45, 0.035, "copper", "metal", sides=6, caps=True)
                else:
                    tall_window(g, dark, rng, x, 4.7, 6.7, 1.3, 0.4)
            if w < 9:
                bbox(g, (w / 2, 7.15, 0.75), (w - 0.8, 0.16, 1.5), ST, "stone", 0.04, "ZyYxX")
                snow_shelf(g, (0.45, 7.23, 0.02), (w - 0.45, 7.23, 0.02), (0, 0, 1), 1.46, 0.42, rng, 1.6)
                icicles(g, (0.5, 7.07, 1.46), (w - 0.5, 7.07, 1.46), 16, rng, 0.12, 0.8, 0.05)
    flat_roof(g, X0, X1, zb, zf, H3 + 0.05, rng, 0.45, 0.65, 0.4)
    bbox(g, (15.6, H3 + 1.1, -2.6), (2.2, 2.0, 2.4), BR, "stone", 0.03, "xXzZ")          # the head of the stairs, a warm chimney
    bbox(g, (15.6, H3 + 2.18, -2.6), (2.6, 0.2, 2.8), ST, "stone", 0.04)
    snow_bed(g, rect(14.35, 16.85, -3.95, -1.25), H3 + 2.28, 0.4, rng, 0.08, 1.4)
    P.chimney(g, 11.4, H3 + 0.2, -4.4, 1.0, 1.0, 3.6, "brick_dark", 2)
    for x, z in ((12.4, 2.6), (15.4, 2.6)):
        lathe(g, (x, H3 + 0.2, z), [(0.28, 0.0), (0.28, 0.7), (0.5, 0.78), (0.5, 0.95), (0.0, 1.15)], "zinc", "cloth", sides=9, crease=35)
        snow_cap(g, (x, H3 + 1.08, z), 0.45, 0.3, rng, 8)
    store("power_house", g, dark=dark, voxel=0.2, reach=3.0, floor=0.4, strength=1.0, mottle=0.14)


@tessellation(0.36, 18)
def penstock():
    """A pressure pipe down the valley face, 2.2 m thick: out of the wall in a concrete head, down the slope on saddles, two expansion joints, riveted
    rings, a flight of iron steps beside it, a bend at the foot and 5 m of level pipe. Its middle line runs from (0, -14, 0) to (0, -52, 20.9)."""
    foot = (0, -57, 0)
    g = local_geo(foot)
    rng = random.Random(1921)
    A, R = "steel_lead", 1.1
    a, b = v3(0, -14, 0), v3(0, -52, 20.9)
    d = normalize(b - a)
    n = normalize(v3(0, 0.55, 1))                                                      # away from the wall
    L = float(np.linalg.norm(b - a))

    def bend(p, u, w, r, m):
        """Points of a pipe that turns at p from direction u to w."""
        u, w = normalize(u), normalize(w)
        t = r * math.tan(math.acos(float(np.clip(u @ w, -1, 1))) / 2)
        q0, q1 = p - u * t, p + w * t
        return [(1 - s_) ** 2 * q0 + 2 * s_ * (1 - s_) * p + s_ * s_ * q1 for s_ in np.linspace(0, 1, m)]
    path = [v3(0, -14, -4.0)] + bend(a, v3(0, 0, 1), d, 2.4, 5)
    m = 15
    path += [a + d * (L * k / m) for k in range(1, m)]
    path = [p for p in path if (p - a) @ d < L - 2.4] + bend(b, d, v3(0, 0, 1), 3.2, 5) + [v3(0, -52, 25.9)]
    i = here(g, "cloth")
    curve_tube(g, path, R, A, "cloth", sides=16, smooth=True, max_turn=40, caps=True)
    dye(g, "cloth", i, (0.92, 0.9, 0.88))
    for t in np.arange(3.2, L - 2.5, 2.55):                                             # riveted rings
        lathe(g, a + d * t, [(R - 0.02, -0.1), (R + 0.075, -0.1), (R + 0.075, 0.1), (R - 0.02, 0.1)], A, "cloth", sides=16, axis=d, crease=30)
    for z in (22.9, 25.75):
        lathe(g, (0, -52, z), [(R - 0.02, -0.12), (R + 0.16, -0.12), (R + 0.16, 0.12), (R - 0.02, 0.12)], IRON, "cloth", sides=16, axis=(0, 0, 1), crease=30)
    for t in (12.6, 30.5):                                                              # expansion joints: a sleeve between two flanges, tie bolts
        c = a + d * t
        lathe(g, c, [(R, -0.75), (R + 0.24, -0.75), (R + 0.24, -0.6), (R + 0.13, -0.58), (R + 0.13, 0.58), (R + 0.24, 0.6), (R + 0.24, 0.75), (R, 0.75)], IRON, "cloth", sides=16, axis=d, crease=30)
        for k in range(8):
            q = math.pi * (k + 0.5) / 4
            o = (v3(1, 0, 0) * math.cos(q) + n * math.sin(q)) * (R + 0.2)
            rod(g, c + o - d * 0.85, c + o + d * 0.85, 0.045, "rust", "cloth", sides=4)
    # the head where it leaves the wall, saddles, the block round the bend
    bbox(g, (0, -14, -2.1), (3.7, 3.6, 3.0), C, "stone", 0.08, "xXyYZ")
    bbox(g, (0, -12.06, -2.0), (4.2, 0.3, 3.4), PALE, "stone", 0.06, "xXyYZ")
    snow_bed(g, rect(-2.05, 2.05, -3.6, -0.33), -11.91, 0.5, rng, 0.08, 1.2)
    icicles(g, (-1.9, -12.2, -0.34), (1.9, -12.2, -0.34), 9, rng, 0.2, 1.1, 0.07)
    turn_ = np.column_stack([v3(1, 0, 0), -d, np.cross(v3(1, 0, 0), -d)])
    for t in (6.4, 12.0 + 6.2, 24.4, 36.6):
        c = a + d * t
        i = here(g, "stone")
        bbox(g, c - n * 1.5, (3.2, 1.1, 2.6), C, "stone", 0.08, "xXyYzZ", rot=turn_)
        dye(g, "stone", i, (0.88, 0.89, 0.9))
        for s in (-1, 1):
            bbox(g, c - n * 0.1 + v3(s * 1.28, 0, 0), (0.5, 1.1, 0.9), C, "stone", 0.06, "xXyYZ", rot=turn_)
        pts = [c + (v3(1, 0, 0) * math.cos(q) + n * math.sin(q)) * (R + 0.06) for q in np.linspace(-0.1, math.pi + 0.1, 9)]          # the strap that holds it down
        for p, q in zip(pts, pts[1:]):
            beam(g, p, q, 0.3, 0.05, IRON, "cloth", up=(p + q) / 2 - c, bevel=0, faces="xXZ")
        up_ = c - d * 0.62
        snow_ridge(g, up_ + n * 0.3 + v3(-1.45, 0, 0), up_ + n * 0.3 + v3(1.45, 0, 0), 0.7, 0.45, rng, 0.06, 0.9)
    bbox(g, (0, -54.0, 20.6), (3.6, 4.4, 4.0), C, "stone", 0.1, "xXzZY")
    snow_bed(g, rect(-1.75, 1.75, 18.7, 22.5), -51.8, 0.4, rng, 0.08, 1.3)
    # steps along it
    x = 1.95
    o = -n * 0.75
    for q in (-0.36, 0.36):
        beam(g, a + d * 2.0 + o + v3(x + q, 0, 0), a + d * (L - 2.6) + o + v3(x + q, 0, 0), 0.06, 0.16, IRON, "cloth", up=n, bevel=0, faces="xXZ")
    m = 58
    for k in range(m):
        c = a + d * (2.3 + (L - 5.2) * k / (m - 1)) + o + n * 0.02 + v3(x, 0, 0)
        qbox(g, c, (0.72, 0.05, 0.26), IRON, "cloth", "YZ")
    for k in range(12):
        c = a + d * (2.6 + (L - 5.8) * k / 11) + o + v3(x + 0.36, 0, 0)
        rod(g, c, c + v3(0, 1.0, 0.25), 0.035, "steel_ship_lt", "cloth", sides=4)
    rod(g, a + d * 2.6 + o + v3(x + 0.36, 1.0, 0.25), a + d * (L - 3.2) + o + v3(x + 0.36, 1.0, 0.25), 0.04, "steel_ship_lt", "cloth", sides=5, caps=True)
    # rust and frost
    for t in np.arange(4.4, L - 4, 2.55):
        for q in (0.5, 1.4, 2.4):
            if rng.random() < 0.6:
                r = v3(1, 0, 0) * math.cos(q) + n * math.sin(q)
                S.soft_streak(g, a + d * t + r * R, np.cross(d, r), r, rng.uniform(0.3, 0.7), rng.uniform(0.8, 1.9), A, rng.uniform(0.4, 0.8), target=(60, 34, 24), lift=0.03, around=0.9)
    store("penstock", g, foot=foot, voxel=0.2, reach=2.4, floor=0.42, strength=0.95, mottle=0.14)


# ---------------------------------------------------------------------------
# bridges
# ---------------------------------------------------------------------------

def bar(g, a, b, w, t, col, up=UP, mat="cloth", faces="xXzZ"):
    """A flat or square steel bar with sharp edges (see gen_props.beam)."""
    beam(g, a, b, w, t, col, mat, up=up, bevel=0, faces=faces)


def arm_lamp(g, p, h, d, reach, rng, col=IRON, shade="enamel_green", lit="glow_yellow"):
    """A slender iron post h high with a swan's neck towards d and a shaded lamp hanging from it, snow on the shade."""
    p, d = v3(p), normalize(v3(d))
    lathe(g, p, [(0.17, 0.0), (0.17, 0.05), (0.11, 0.09), (0.095, 0.42), (0.12, 0.45), (0.12, 0.49), (0.066, 0.56), (0.045, h - 0.45)], col, "cloth", sides=8, crease=35)
    t = p + v3(0, h - 0.45, 0)
    curve_tube(g, [t, t + v3(0, 0.2, 0) + d * 0.02, t + v3(0, 0.4, 0) + d * reach * 0.3, t + v3(0, 0.45, 0) + d * reach * 0.72, t + v3(0, 0.3, 0) + d * reach], 0.035, col, "cloth", sides=6, max_turn=30)
    lathe(g, t + v3(0, 0.02, 0), [(0.045, -0.05), (0.085, -0.03), (0.085, 0.03), (0.045, 0.05)], col, "cloth", sides=8)
    c = t + v3(0, 0.3, 0) + d * reach
    lathe(g, c, [(0.285, -0.24), (0.27, -0.2), (0.08, -0.06), (0.06, 0.05), (0.0, 0.06)], shade, "cloth", sides=10, crease=40)
    lathe(g, c, [(0.07, -0.07), (0.27, -0.225), (0.285, -0.24)], "white", "cloth", sides=10)
    lathe(g, c, [(0.0, -0.3), (0.075, -0.25), (0.09, -0.17), (0.04, -0.08)], lit, "glow", sides=8)
    snow_cap(g, c + v3(0, -0.12, 0), 0.19, 0.2, rng, 8)


ARCH_X, ARCH_Y, CROWN, PANEL = 33.0, -25.0, -3.0, 5.5


def arch(x):
    """Height of the middle line of the bridge's ribs."""
    return CROWN + (ARCH_Y - CROWN) * (x / ARCH_X) ** 2


def arch_normal(x):
    return normalize(v3(-2 * (ARCH_Y - CROWN) * x / ARCH_X ** 2, 1, 0))


def _arch_rib(g, z, col, rng):
    """One riveted rib: two webs between broad flanges, a stiffener and a splice at every panel; snow lies on its back where it is flat enough."""
    half = lambda x: 0.56 + 0.3 * (x / ARCH_X) ** 2                                   # half its depth
    n = 24
    xs = [-ARCH_X + 2 * ARCH_X * k / n for k in range(n + 1)]
    P0 = lambda x, u, w: v3(x, arch(x), z) + arch_normal(x) * u + v3(0, 0, w)
    for a, b in zip(xs, xs[1:]):
        for w0, w1, u0, u1, o in ((0.17, 0.17, -1, 1, (0, 0, 1)), (-0.17, -0.17, -1, 1, (0, 0, -1))):
            oriented(g, [P0(a, u0 * half(a), w0), P0(b, u0 * half(b), w0), P0(b, u1 * half(b), w1), P0(a, u1 * half(a), w1)], o, col)
        for s in (-1, 1):
            t = 0.05
            nn = arch_normal((a + b) / 2) * s
            for q, f in ((0, -1), (t, 1)):
                oriented(g, [P0(a, s * (half(a) + q), -0.33), P0(b, s * (half(b) + q), -0.33), P0(b, s * (half(b) + q), 0.33), P0(a, s * (half(a) + q), 0.33)], nn * f, col)
            for w in (-1, 1):
                oriented(g, [P0(a, s * half(a), w * 0.33), P0(b, s * half(b), w * 0.33), P0(b, s * (half(b) + t), w * 0.33), P0(a, s * (half(a) + t), w * 0.33)], (0, 0, w), col)
    for k, x in enumerate(xs):
        for w in (-1, 1):
            nn = arch_normal(x)
            if k % 2 == 0:                                                              # splice plates with their rivets
                R = np.column_stack([np.cross(nn, v3(0, 0, 1)), nn, v3(0, 0, 1)])
                qbox(g, P0(min(max(x, -32.4), 32.4), 0, w * 0.18), (0.95, 1.55 * half(x), 0.03), "steel_ship_dk", "cloth", "xXyYzZ", rot=R)
            else:
                bar(g, P0(x, -half(x), w * 0.25), P0(x, half(x), w * 0.25), 0.05, 0.16, col, up=(0, 0, 1))
    for x0, x1 in ((-26.0, -0.1), (0.1, 26.0)):
        m = 11
        pts = [P0(x0 + (x1 - x0) * k / m, half(x0 + (x1 - x0) * k / m) + 0.05, 0) for k in range(m + 1)]
        q = random.Random(rng.random())
        rows = []
        for k, p in enumerate(pts):
            h = 0.3 * q.uniform(0.7, 1.15) * (0.5 if k in (0, m) else 1.0)
            rows.append([p + v3(0, y, w) for w, y in ((-0.32, -0.02), (-0.4, h * 0.34), (-0.18, h), (0.18, h * 0.96), (0.4, h * 0.36), (0.32, -0.02))][::1 if not level() else 2] + ([] if not level() else [p + v3(0, -0.02, 0.32)]))
        skin(g, rows, UP, "snow", crease=85)


@tessellation(0.09, 14)
def arch_bridge():
    """The steel bridge across the gorge, 66 m: two riveted arch ribs with braced posts under a deck of planks and steel plates, low lattice
    parapets (one sees over them) with four lamps outside, a service pipe under the deck, snow and icicles. Deck level at y = 0."""
    rng = random.Random(1902)
    foot = (0, -29, 0)
    g = local_geo(foot)
    A, D = "steel_green", STEEL
    lv = level()
    for z in (-4.0, 4.0):
        _arch_rib(g, z, A, rng)
    # bracing between the ribs, crossed in every second panel
    xs = [PANEL * k for k in range(-6, 7)]
    for a, b in zip(xs, xs[1:]):
        p, q = v3(a, arch(a), 0), v3(b, arch(b), 0)
        nn = arch_normal((a + b) / 2)
        for s in (-1, 1):
            bar(g, p + v3(0, 0, -3.8 * s), q + v3(0, 0, 3.8 * s), 0.2, 0.1, A, up=nn)
    for x in xs:
        nn = arch_normal(x)
        for u in (-0.3, 0.3):
            bar(g, v3(x, arch(x), -3.8) + nn * u, v3(x, arch(x), 3.8) + nn * u, 0.16, 0.14, A, up=nn)
    # posts from the ribs to the deck, two channels laced together; crossed bracing between the pairs
    for x in xs:
        y0, y1 = arch(x) + 0.5, -0.96
        h = y1 - y0
        for z in (-4.0, 4.0):
            if lv:                                                                   # from afar one solid post
                qbox(g, (x, (y0 + y1) / 2, z), (0.42, h, 0.34), A, "cloth", "xXzZ")
            for q in (-1, 1) if not lv else ():
                bar(g, (x + q * 0.17, y0, z), (x + q * 0.17, y1, z), 0.08, 0.34, A, up=(0, 0, 1))
            m = max(1, int(h / 1.25)) if not lv else 0
            for k in range(m):
                a, b = y0 + h * k / m, y0 + h * (k + 1) / m
                for w in (-1, 1):
                    q, zz = 0.15 if k % 2 else -0.15, z + w * 0.17
                    oriented(g, [(x - q, a, zz), (x - q, a + 0.13, zz), (x + q, b, zz), (x + q, b - 0.13, zz)], (0, 0, w), A)
            qbox(g, (x, y1 - 0.1, z), (0.75, 0.2, 0.62), D, "cloth", "xXzZy")
            qbox(g, (x, y0 + 0.05, z), (0.8, 0.22, 0.62), D, "cloth", "xXzZY")
        m = int(round(h / 4.6))
        for k in range(m):
            a, b = y0 + 0.3 + (h - 0.6) * k / m, y0 + 0.3 + (h - 0.6) * (k + 1) / m
            for s in (-1, 1):
                bar(g, (x, a, -3.85 * s), (x, b, 3.85 * s), 0.12, 0.12, A, up=(1, 0, 0))
            bar(g, (x, b, -3.85), (x, b, 3.85), 0.14, 0.14, A, up=(1, 0, 0))
    # the deck: cross girders, stringers, edge girders with their stiffeners
    for x in xs:
        qbox(g, (x, -0.66, 0), (0.04, 0.6, 9.6), A, "cloth", "xX")
        for y in (-0.38, -0.94):
            qbox(g, (x, y, 0), (0.3, 0.04, 9.6), A, "cloth", "xXyY")
        for s in (-1, 1):
            for e in (-1, 1):                                                         # brackets under the overhang
                oriented(g, [(x + e * 0.02, -0.96, s * 4.2), (x + e * 0.02, -0.96, s * 4.8), (x + e * 0.02, -1.5, s * 4.2)], (e, 0, 0), A)
    for z in (-3.0, -1.0, 1.0, 3.0):
        for a, b in zip(xs[::2], xs[2::2]):
            bar(g, (a, -0.25, z), (b, -0.25, z), 0.16, 0.24, "wood_tar", faces="xXz")
    for s in (-1, 1):
        for a, b in zip(xs, xs[1:]):
            qbox(g, ((a + b) / 2, -0.42, s * 4.85), (b - a, 0.94, 0.05), A, "cloth", "Z" if s > 0 else "z")
            qbox(g, ((a + b) / 2, -0.42, s * 4.83), (b - a, 0.94, 0.05), D, "cloth", "z" if s > 0 else "Z")
            qbox(g, ((a + b) / 2, -0.91, s * 4.88), (b - a, 0.05, 0.36), A, "cloth", "yYzZ")
        for k in range(49):
            x = -ARCH_X + 1.375 * k
            bar(g, (min(max(x, -32.95), 32.95), -0.88, s * 4.91), (min(max(x, -32.95), 32.95), 0.02, s * 4.91), 0.05, 0.12, A, up=(0, 0, 1), faces="xXZ" if s > 0 else "xXz")
    qbox(g, (0, -0.13, 0), (66.0, 0.02, 9.5), "wood_tar_x", "cloth", "yY")
    n = 165 if not lv else 1
    wood = random.Random(rng.random())
    for k in range(n):                                                                # planks: no two alike, dark gaps between them
        x0, x1 = -ARCH_X + 66.0 * k / n + 0.014, -ARCH_X + 66.0 * (k + 1) / n - 0.014
        i, e, y = here(g, "cloth"), wood.uniform(-0.04, 0.04), wood.uniform(-0.012, 0.0)
        oriented(g, [(x0, y, -3.6 + e), (x1, y + wood.uniform(-0.004, 0.004), -3.6 + e), (x1, y, 3.6 + e), (x0, y, 3.6 + e)], UP, "wood_deck_x")
        worn(g, "cloth", i, wood.uniform(0.5, 0.9))
    for s in (-1, 1):                                                                 # steel plates along the edges
        for a, b in zip(xs, xs[1:]):
            qbox(g, ((a + b) / 2, -0.004, s * 4.16), (b - a - 0.03, 0.03, 1.02), D, "cloth", "Yz" if s > 0 else "YZ")
    # lattice parapets
    for s in (-1, 1):
        z = s * 4.85
        m = 48
        for y, w, t in ((0.09, 0.26, 0.1), (1.14, 0.3, 0.12)):
            for a, b in zip(xs[::2], xs[2::2]):
                bar(g, (a, y, z), (b, y, z), w, t, A)
        for k in range(m + 1):
            x = min(max(-ARCH_X + 66.0 * k / m, -32.9), 32.9)
            bar(g, (x, 0.12, z), (x, 1.1, z), 0.09, 0.14, A, up=(0, 0, 1))
            if k == m:
                break
            x2 = -ARCH_X + 66.0 * (k + 1) / m
            for q, (ya, yb) in enumerate(((0.14, 1.08), (1.08, 0.14))):
                o = 0.03 if q else -0.03
                bar(g, (x, ya, z + o), (x2, yb, z + o), 0.09, 0.016, A, up=(0, 0, 1), faces="zZ")
            if lv < 2:
                for w in (-1, 1):
                    c = v3((x + x2) / 2, 0.61, z + w * 0.05)
                    oriented(g, [c + v3(dx, dy, 0) for dx, dy in ((-0.13, 0), (0, -0.13), (0.13, 0), (0, 0.13))], (0, 0, w), D)
            studs(g, [((x + x2) / 2, 0.61, z - s * 0.052)], (0, 0, -s), 0.04)
            studs(g, [(x, y, z - s * 0.072) for y in (0.24, 0.98)], (0, 0, -s), 0.03)
        snow_ridge(g, (-32.7, 1.2, z), (32.7, 1.2, z), 0.32, 0.26, rng, 0.05, 1.0)
        for a, b in zip(xs[::2], xs[2::2]):
            snow_shelf(g, (a, 0.01, s * 4.78), (b, 0.01, s * 4.78), (0, 0, -s), rng.uniform(0.3, 0.55), rng.uniform(0.12, 0.24), rng, 1.8)     # swept aside
        for sx in (-1, 1):                                                             # end posts
            bbox(g, (sx * 32.85, 0.55, z), (0.3, 1.5, 0.44), D, "cloth", 0.03, "xXzZY")
            snow_bed(g, rect(sx * 32.85 - 0.15, sx * 32.85 + 0.15, z - 0.22, z + 0.22), 1.3, 0.24, rng, 0.05, 1.0, 0.1)
            # the lamps stand on brackets outside
            x = sx * 13.75
            bbox(g, (x, -0.12, s * 5.12), (0.44, 0.1, 0.62), D, "cloth", 0.02, "xXyYZz")
            for e in (-0.16, 0.16):
                oriented(g, [(x + e, -0.17, s * 4.9), (x + e, -0.17, s * 5.36), (x + e, -0.75, s * 4.9)], (1, 0, 0), D)
                oriented(g, [(x + e, -0.17, s * 4.9), (x + e, -0.17, s * 5.36), (x + e, -0.75, s * 4.9)], (-1, 0, 0), D)
            arm_lamp(g, (x, -0.07, s * 5.2), 4.07, (0, 0, -s), 0.85, rng)
        for k in range(12):                                                             # icicles under the edge
            x = -30.25 + 5.5 * k
            icicles(g, (x - 2.5, -0.93, s * 5.02), (x + 2.5, -0.93, s * 5.02), 8, rng, 0.15, 1.1, 0.05)
    # the pipe and the cables under the deck
    for a, b in zip(xs, xs[1:]):
        rod(g, (a, -1.35, 2.1), (b, -1.35, 2.1), 0.26, "steel_lead", "cloth", sides=10)
        for x in (a + 0.9,):
            lathe(g, (x, -1.35, 2.1), [(0.26, -0.07), (0.36, -0.07), (0.36, 0.07), (0.26, 0.07)], IRON, "cloth", sides=8, axis=(1, 0, 0), crease=30)
        for x in (a + 2.75,):
            curve_tube(g, [(x, -0.4, 1.8), (x, -1.35, 1.8), (x, -1.66, 2.1), (x, -1.35, 2.4), (x, -0.4, 2.4)], 0.03, IRON, "cloth", sides=4, smooth=False, caps=False)
    snow_ridge(g, (-32.0, -1.1, 2.1), (32.0, -1.1, 2.1), 0.3, 0.12, rng, 0.03, 3.0)
    for z in (-2.3, -2.12):
        rod(g, (-33, -1.05, z), (33, -1.05, z), 0.05, "black", "cloth", sides=5)
    # bearings: the ribs' heels on pins in cast shoes, on blocks of granite
    for sx in (-1, 1):
        d = normalize(v3(sx * 1.0, -2 * (ARCH_Y - CROWN) / ARCH_X * -1, 0))
        for s in (-1, 1):
            c = v3(sx * 33.0, ARCH_Y, s * 4.0)
            u = np.cross(v3(0, 0, 1), d)
            R = np.column_stack([u, d, np.cross(u, d)])
            bbox(g, c + d * 0.42, (1.7, 0.5, 1.2), D, "cloth", 0.05, rot=R)
            lathe(g, c + d * 0.08 - v3(0, 0, 0.62), [(0.0, 0.0), (0.3, 0.0), (0.3, 1.24), (0.0, 1.24)], IRON, "cloth", sides=12, axis=(0, 0, 1), crease=30)
            bbox(g, c + d * 1.6, (3.4, 2.0, 3.0), "granite", "stone", 0.1, rot=R)
    for x in np.arange(-31, 32, 1.37):                                                    # rust and dirt under the rivets of the edge girders
        for s in (-1, 1):
            if rng.random() < 0.55 and lv < 2:
                S.soft_streak(g, (x, rng.choice((0.02, -0.2)), s * 4.88), (1, 0, 0), (0, 0, s), rng.uniform(0.12, 0.35), rng.uniform(0.4, 0.8), A, rng.uniform(0.4, 0.85), lift=0.012)
    store("arch_bridge", g, ((0, 0.6, 4.85), (66.0, 1.2, 0.35)), ((0, 0.6, -4.85), (66.0, 1.2, 0.35)), foot=foot, voxel=0.22, reach=2.6, floor=0.42, strength=0.9, mottle=0.12)


def old_lantern(g, p, h, rng):
    """An old street lantern on a short iron foot, h high: four sloping panes, a hood with a knob, snow on it."""
    p = v3(p)
    r = h * 0.19
    lathe(g, p, [(r * 0.9, 0.0), (r * 0.9, h * 0.03), (r * 0.35, h * 0.08), (r * 0.3, h * 0.2), (r * 0.5, h * 0.23), (r * 0.3, h * 0.27)], "iron", "metal", sides=8, crease=35)
    with polygonal():
        ph = math.pi / 4
        g.lathe(p, (0, 1, 0), [(r * 0.72, h * 0.27), (r * 0.8, h * 0.3), (r * 0.8, h * 0.32)], "iron", 0, "metal", sides=4, caps=True, phase=ph, smooth=False)
        g.lathe(p, (0, 1, 0), [(r * 0.74, h * 0.32), (r * 1.22, h * 0.72)], "glow_yellow", 0, "glow", sides=4, caps=False, phase=ph, smooth=False)
        g.lathe(p, (0, 1, 0), [(r * 1.5, h * 0.71), (r * 1.55, h * 0.74), (r * 0.62, h * 0.87), (r * 0.62, h * 0.92), (0.0, h * 0.95)], "iron", 0, "metal", sides=4, caps=True, phase=ph, smooth=False)
        for k in range(4):
            u = v3(math.cos(math.pi / 4 + k * math.pi / 2), 0, math.sin(math.pi / 4 + k * math.pi / 2))
            beam(g, p + u * r * 0.78 + v3(0, h * 0.31, 0), p + u * r * 1.27 + v3(0, h * 0.73, 0), r * 0.16, r * 0.16, "iron", "metal", up=u, bevel=0, faces="xXzZ")
    lathe(g, p + v3(0, h * 0.94, 0), [(r * 0.16, 0.0), (r * 0.3, h * 0.03), (0.0, h * 0.075)], "iron", "metal", sides=6)
    snow_cap(g, p + v3(0, h * 0.79, 0), r * 0.95, h * 0.2, rng, 8)


@tessellation(0.3, 20)
def stone_bridge():
    """The old bridge at the mouth of the gorge, 26 m along z and 12 m wide: two round arches on one slender pier 56 m high with cutwaters and
    set-offs, voussoirs, a string course, parapets with coping, posts with old lanterns; dark with moss, snow on every ledge."""
    rng = random.Random(1907)
    foot = (0, FOOT, 0)
    g = local_geo(foot)
    X, Z = 6.0, 13.0
    MA, AS = "masonry", "ashlar"
    P0, R = 1.5, 5.2                                            # half the pier, radius of the arches
    zc, ys = P0 + R, -7.0                                          # their middles and springing

    def wall(pts, out, col=MA, f=None, r=0.1):
        i = here(g, "stone")
        oriented(g, pts, out, col, "stone")
        k = rng.uniform(1 - r, 1.0)
        dye(g, "stone", i, tuple(k * q for q in (f or (0.94, 0.97, 0.9))))
    # the deck
    for k in range(8):
        a, b = -Z + 2 * Z * k / 8, -Z + 2 * Z * (k + 1) / 8
        for x0, x1 in ((-X, 0), (0, X)):
            oriented(g, [(x0, 0, a), (x1, 0, a), (x1, 0, b), (x0, 0, b)], UP, AS, "stone")
    # arches: the vault, the spandrels, a ring of dressed stones on either face
    n = 14
    for e in (-1, 1):
        arc = [(e * zc + R * math.cos(math.pi * k / n), ys + R * math.sin(math.pi * k / n)) for k in range(n + 1)]
        for k in range(n):
            (za, ya), (zb, yb) = arc[k], arc[k + 1]
            c = v3(0, ys - (ya + yb) / 2, e * zc - (za + zb) / 2)
            for x0, x1 in ((-X, -2), (-2, 2), (2, X)):
                wall([(x0, ya, za), (x1, ya, za), (x1, yb, zb), (x0, yb, zb)], c, f=(0.6, 0.64, 0.58))
            for s in (-1, 1):
                ym = min(ya, yb) * 0.5 - 0.3
                for y0, y1, y2, y3 in ((ya, yb, ym, ym), (ym, ym, -0.62, -0.62)):
                    wall([(s * X, y0, za), (s * X, y1, zb), (s * X, y3, zb), (s * X, y2, za)], (s, 0, 0), r=0.06)
        m = 19
        for k in range(m):                                                        # voussoirs, every other one longer, the keystone longest
            a0, a1 = math.pi * k / m + 0.008, math.pi * (k + 1) / m - 0.008
            L = 1.15 if k == m // 2 else (0.86 if k % 2 == 0 else 0.68)
            q = [(e * zc + rr * math.cos(a), ys + rr * math.sin(a)) for rr, a in ((R - 0.02, a0), (R + L, a0), (R + L, a1), (R - 0.02, a1))]
            d = 0.2 if k == m // 2 else 0.1
            for s in (-1, 1):
                i = here(g, "stone")
                oriented(g, [(s * (X + d), y, z) for z, y in q], (s, 0, 0), AS, "stone")
                mid = np.mean(np.array(q), axis=0)
                for u, v in zip(q, q[1:] + q[:1]):
                    o = v3(0, (u[1] + v[1]) / 2 - mid[1], (u[0] + v[0]) / 2 - mid[0])
                    oriented(g, [(s * X, u[1], u[0]), (s * X, v[1], v[0]), (s * (X + d), v[1], v[0]), (s * (X + d), u[1], u[0])], o, AS, "stone")
                f = rng.uniform(0.8, 1.05)
                dye(g, "stone", i, (f * 0.93, f * 0.96, f * 0.9))
        # the abutment, stepping back into the rock as it goes down
        zi = e * (zc + R)
        for y0, y1, back in ((ys, -13.0, 0.0), (-13.0, -20.0, 0.45)):
            z0 = zi + e * back
            for x0, x1 in ((-X, 0), (0, X)):
                wall([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], (0, 0, -e))
            for s in (-1, 1):
                wall([(s * X, y0, z0), (s * X, y1, z0), (s * X, y1, e * Z), (s * X, y0, e * Z)], (s, 0, 0))
        for s in (-1, 1):
            wall([(s * X, 0, zi), (s * X, ys, zi), (s * X, ys, e * Z), (s * X, 0, e * Z)], (s, 0, 0))
        for y0, y1 in ((0.0, -9.0), (-9.0, -20.0)):                                          # the end against the rock
            wall([(-X, y0, e * Z), (X, y0, e * Z), (X, y1, e * Z), (-X, y1, e * Z)], (0, 0, e))
        wall([(-X, -13.0, zi), (X, -13.0, zi), (X, -13.0, zi + e * 0.45), (-X, -13.0, zi + e * 0.45)], UP)
        bbox(g, (0, ys - 0.16, zi + e * 0.02), (2 * X + 0.16, 0.36, 0.34), AS, "stone", 0.04, ("z" if e > 0 else "Z") + "xXyY")          # imposts
        bbox(g, (0, ys - 0.16, e * (P0 - 0.02)), (2 * X + 0.16, 0.36, 0.34), AS, "stone", 0.04, ("Z" if e > 0 else "z") + "xXyY")
        snow_shelf(g, (-X, ys + 0.02, e * (P0 - 0.02)), (X, ys + 0.02, e * (P0 - 0.02)), (0, 0, e), 0.17, 0.14, rng, 3.0)
    # the pier: three tiers with sloping set-offs between them, cutwaters up to different heights
    tiers = [(ys, -20.0, P0, X), (-20.0, -38.0, 1.95, X + 0.35), (-38.0, FOOT, 2.5, X + 0.8)]
    for t, (y0, y1, hz, hx) in enumerate(tiers):
        rows = max(2, int((y0 - y1) / 4.5))
        for k in range(rows):
            a, b = y0 + (y1 - y0) * k / rows, y0 + (y1 - y0) * (k + 1) / rows
            f = tuple(q * (1 - 0.3 * (ys - a) / 49) for q in (0.94, 0.97, 0.89))
            for e in (-1, 1):
                for x0, x1 in ((-hx, -hx / 3), (-hx / 3, hx / 3), (hx / 3, hx)):
                    wall([(x0, a, e * hz), (x1, a, e * hz), (x1, b, e * hz), (x0, b, e * hz)], (0, 0, e), f=f)
                wall([(e * hx, a, -hz), (e * hx, a, hz), (e * hx, b, hz), (e * hx, b, -hz)], (e, 0, 0), f=f)
        if t:
            _, _, uz, ux = tiers[t - 1]
            h = 0.75
            for e in (-1, 1):
                wall([(-hx, y0, e * hz), (hx, y0, e * hz), (ux, y0 + h, e * uz), (-ux, y0 + h, e * uz)], (0, 0.6, e), AS)
                wall([(e * hx, y0, -hz), (e * hx, y0, hz), (e * ux, y0 + h, uz), (e * ux, y0 + h, -uz)], (e, 0.6, 0), AS)
                snow_shelf(g, (-ux + 0.1, y0 + h * 0.36, e * (uz + 0.12)), (ux - 0.1, y0 + h * 0.36, e * (uz + 0.12)), (0, 0, e), hz - uz - 0.06, 0.62, rng, 2.4)
            ring_ = [v3(-hx, y0 - 0.5, hz), v3(hx, y0 - 0.5, hz), v3(hx, y0 - 0.5, -hz), v3(-hx, y0 - 0.5, -hz)]
            sweep(g, ring_, [(0.0, 0.0), (0.12, 0.05), (0.12, 0.42), (0.0, 0.5)], AS, "stone", axis=UP, closed=True, crease=30)
    for s in (-1, 1):
        for y0, y1, hz, x0, reach in ((-17.5, -20.6, 1.05, X, 1.5), (-20.6, -34.0, 1.3, X, 1.9), (-34.0, FOOT, 1.9, X + 0.35, 3.0)):
            rows = max(1, int((y0 - y1) / 5))
            for k in range(rows):
                a, b = y0 + (y1 - y0) * k / rows, y0 + (y1 - y0) * (k + 1) / rows
                for e in (-1, 1):
                    f = tuple(q * (1 - 0.3 * (ys - a) / 49) for q in (0.9, 0.94, 0.84))
                    wall([(s * x0, a, e * hz), (s * (x0 + reach), a, 0), (s * (x0 + reach), b, 0), (s * x0, b, e * hz)], (s * hz, 0, e * reach), AS, f=f)
            if y0 in (-17.5, -34.0):                                                  # its pointed cap
                h = 2.0 if y0 > -20 else 2.8
                top, nose = v3(s * (x0 - 0.1), y0 + h, 0), v3(s * (x0 + reach + 0.1), y0 - 0.05, 0)
                side = [v3(s * (x0 - 0.1), y0 - 0.05, e * (hz + 0.1)) for e in (-1, 1)]
                for e, c in zip((-1, 1), side):
                    wall([top, nose, c], (s * 0.5, 0.8, e), AS)
                rows = []                                                              # snow along its ridge
                for t, k in ((0.0, 0.8), (0.3, 1.0), (0.65, 0.95), (0.97, 0.4)):
                    q, (l, r) = top + (nose - top) * t, [c + (nose - c) * t for c in side]
                    rows.append([l + v3(0, 0.04, 0), (l + q) / 2 + v3(0, 0.34 * k, -0.08), q + v3(0, 0.36 * k, 0), (r + q) / 2 + v3(0, 0.34 * k, 0.08), r + v3(0, 0.04, 0)])
                skin(g, rows, (s * 0.4, 1, 0), "snow", crease=85)
    # over the pier: the wall between the arches, a buttress up to the string course on either face
    for s in (-1, 1):
        for a, b in ((-0.62, -3.8), (-3.8, ys)):
            wall([(s * X, a, -P0), (s * X, a, P0), (s * X, b, P0), (s * X, b, -P0)], (s, 0, 0))
        for y0, y1, hz, d in ((-16.0, -17.4, 1.25, 0.62), (-1.35, -16.0, 1.05, 0.5)):
            rows = max(1, int((y0 - y1) / 4))
            for k in range(rows):
                a, b = y0 + (y1 - y0) * k / rows, y0 + (y1 - y0) * (k + 1) / rows
                wall([(s * (X + d), a, -hz), (s * (X + d), a, hz), (s * (X + d), b, hz), (s * (X + d), b, -hz)], (s, 0, 0), AS)
                for e in (-1, 1):
                    wall([(s * X, a, e * hz), (s * (X + d), a, e * hz), (s * (X + d), b, e * hz), (s * X, b, e * hz)], (0, 0, e), AS)
        wall([(s * (X + 0.62), -16.0, -1.25), (s * (X + 0.62), -16.0, 1.25), (s * X, -15.4, 1.05), (s * X, -15.4, -1.05)], (s, 1, 0), AS)
        wall([(s * (X + 0.5), -1.35, -1.05), (s * (X + 0.5), -1.35, 1.05), (s * X, -0.6, 1.05), (s * X, -0.6, -1.05)], (s, 1, 0), AS)
        for e in (-1, 1):
            wall([(s * (X + 0.5), -1.35, e * 1.05), (s * X, -1.35, e * 1.05), (s * X, -0.6, e * 1.05)], (0, 0, e), AS)
        snow_shelf(g, (s * (X + 0.05), -1.28, -1.0), (s * (X + 0.05), -1.28, 1.0), (s, 0, 0), 0.47, 0.6, rng, 1.0)
        a, b = (v3(s * X, -0.62, Z * s), v3(s * X, -0.62, -Z * s))                         # string course
        sweep(g, [a, b], [(0.0, 0.0), (0.1, 0.02), (0.24, 0.16), (0.24, 0.34), (0.0, 0.44)], AS, "stone", axis=UP, caps=False, crease=30)
        snow_shelf(g, (s * X, -0.24, -Z), (s * X, -0.24, Z), (s, 0, 0), 0.25, 0.16, rng, 1.8)
        for k in range(6):
            z = -10.8 + 4.3 * k
            icicles(g, (s * (X + 0.2), -0.46, z - 1.8), (s * (X + 0.2), -0.46, z + 1.8), 8, rng, 0.15, 1.1, 0.05)
        for e in (-1, 1):
            icicles(g, (s * (X + 0.06), ys + R - 0.05, e * zc - 2.0), (s * (X + 0.06), ys + R - 0.05, e * zc + 2.0), 9, rng, 0.2, 1.6, 0.06)
        # parapet: courses of stone, a coping under snow
        x = s * 5.75
        m = 13
        for k in range(m):
            z0, z1 = -Z + 2 * Z * k / m, -Z + 2 * Z * (k + 1) / m
            i = here(g, "stone")
            qbox(g, (x, 0.42, (z0 + z1) / 2), (0.5, 0.84, z1 - z0), MA, "stone", "xX")
            f = rng.uniform(0.8, 1.0)
            dye(g, "stone", i, (f * 0.95, f, f * 0.92))
            i = here(g, "stone")
            bbox(g, (x, 0.91, (z0 + z1) / 2), (0.68, 0.18, z1 - z0 - 0.025), "granite", "stone", 0.035, "xXyYzZ")
            f = rng.uniform(0.82, 1.05)
            dye(g, "stone", i, (f * 0.95, f, f * 0.96))
        wall([(s * X, -0.2, -Z), (s * X, -0.2, Z), (s * X, 0.0, Z), (s * X, 0.0, -Z)], (s, 0, 0))
        snow_ridge(g, (x, 1.0, -Z + 0.85), (x, 1.0, Z - 0.85), 0.6, 0.3, rng, 0.05, 1.0)
        snow_shelf(g, (s * 5.5, 0.0, -Z + 0.5), (s * 5.5, 0.0, Z - 0.5), (-s, 0, 0), 0.5, 0.24, rng, 1.6)
        for e in (-1, 1):                                                                  # end posts with their lanterns
            z = e * (Z - 0.45)
            bbox(g, (x, 0.14, z), (1.02, 0.28, 1.02), "granite", "stone", 0.04, "xXzZY")
            bbox(g, (x, 0.85, z), (0.84, 1.2, 0.84), AS, "stone", 0.04, "xXzZ")
            bbox(g, (x, 1.52, z), (1.04, 0.2, 1.04), "granite", "stone", 0.05, "xXzZyY")
            bbox(g, (x, 1.69, z), (0.7, 0.16, 0.7), AS, "stone", 0.04, "xXzZY")
            snow_bed(g, rect(x - 0.5, x + 0.5, z - 0.5, z + 0.5, 0.08), 1.62, 0.22, rng, 0.05, 0.6, 0.18)
            old_lantern(g, (x, 1.76, z), 1.15, rng)
        for _ in range(26):                                                                 # damp and moss down the walls
            z = rng.uniform(-12.5, 12.5)
            if abs(abs(z) - zc) > R + 0.9 or rng.random() < 0.5:
                top = -0.66
                L = min(rng.uniform(1.0, 4.5), max(0.5, top - (ys + math.sqrt(max((R + 0.9) ** 2 - (abs(z) - zc) ** 2, 0)))) if abs(abs(z) - zc) < R + 0.9 else 6.0)
                w, a, moss = rng.uniform(0.4, 1.2), rng.uniform(0.4, 0.8), rng.choice(((44, 50, 34), (40, 40, 36)))
                if level() < 2:
                    S.soft_streak(g, (s * X, top, z), (0, 0, -s), (s, 0, 0), w, L, MA, a, target=moss, lift=0.02, around=0.86, mat="stone")
    for e in (-1, 1):
        for x, y, L, w in ((-3.4, -20.6, 9, 2.0), (2.6, -20.6, 13, 2.8), (4.6, -38.6, 8, 1.8), (-1.4, -38.6, 11, 2.6)):
            hz = 1.95 if y > -30 else 2.5
            ice_curtain(g, lambda u, v: (v3(u, v, e * hz), v3(0, 0, e)), x - w / 2, x + w / 2, y, L, 0.34, rng, 0.62)
    store("stone_bridge", g, ((5.75, 0.5, 0), (0.5, 1.0, 26.0)), ((-5.75, 0.5, 0), (0.5, 1.0, 26.0)), foot=foot, voxel=0.24, reach=3.2, floor=0.4, strength=1.0, mottle=0.18)


# ---------------------------------------------------------------------------
# the towers and the gate on the crest
# ---------------------------------------------------------------------------

def walls(w, d, y=0.0, cx=0.0, cz=0.0):
    """The four walls of a w x d block as (origin, right, normal, width): front, back, right, left."""
    return [(v3(o) + v3(cx, y, cz), r, n, width) for o, r, n, width in P.faces(w, d)]


def notched(w, d, n, steps=1):
    """Outline of a w x d block whose corners step back by n, once or twice."""
    q = []
    for sx, sz in ((-1, 1), (1, 1), (1, -1), (-1, -1)):
        c = [(sx * (w / 2 - n * (steps - k)), sz * (d / 2 - n * k)) for k in range(steps + 1)]
        i = [(sx * (w / 2 - n * (steps - k)), sz * (d / 2 - n * (k + 1))) for k in range(steps)]
        run = [c[0]]
        for k in range(steps):
            run += [i[k], c[k + 1]]
        q += run if sx * sz > 0 else run[::-1]
    return q


def shaft(g, outline, y0, y1, col, rows=1, cx=0.0, cz=0.0, taper=0.0):
    """Upright walls over an outline [(x, z), ...], in `rows` courses (so that the occlusion has somewhere to go)."""
    c = np.mean(np.array(outline), axis=0)
    for k in range(rows):
        a, b = y0 + (y1 - y0) * k / rows, y0 + (y1 - y0) * (k + 1) / rows
        f = lambda y: 1 - taper * (y - y0)
        for p, q in zip(outline, outline[1:] + outline[:1]):
            e = v3(q[1] - p[1], 0, p[0] - q[0])
            area = sum(u[0] * v[1] - v[0] * u[1] for u, v in zip(outline, outline[1:] + outline[:1]))
            pts = [v3(cx + c[0] + (u[0] - c[0]) * f(y), y, cz + c[1] + (u[1] - c[1]) * f(y)) for u, y in ((p, a), (q, a), (q, b), (p, b))]
            oriented(g, pts, e if area > 0 else -e, col, "stone")


def lake_foot(w, d, rng, deep=-8.0, water=-1.5):
    """What a tower stands on: a block from the crest's level down into the lake, dark and wet towards the water, a collar of ice where it freezes to
    it. A Geo of its own (node "base"), its origin at the bottom."""
    b = local_geo((0, deep, 0))
    ring = lambda y, e: [v3(x, y, z) for x, z in rect(-w / 2 - e, w / 2 + e, -d / 2 - e, d / 2 + e)]
    rows = ((0.0, 0.0, 0.84), (-0.55, 0.0, 0.84), (water + 0.35, 0.0, 0.62), (water, 0.06, 0.4), (water - 0.6, 0.08, 0.36), (deep, 0.14, 0.3))
    for (y0, e0, f0), (y1, e1, f1) in zip(rows, rows[1:]):
        i = here(b, "stone")
        loft(b, [ring(y0, e0), ring(y1, e1)], C, "stone", smooth=False)
        f = (f0 + f1) / 2
        dye(b, "stone", i, (f * 0.96, f, f))
    fan(b, ring(0.0, 0.0), UP, C)
    ring_ = [v3(-w / 2, -0.55, d / 2), v3(w / 2, -0.55, d / 2), v3(w / 2, -0.55, -d / 2), v3(-w / 2, -0.55, -d / 2)]
    sweep(b, ring_, [(0.0, 0.0), (0.12, 0.04), (0.12, 0.3), (0.0, 0.38)], SMOOTH, "stone", axis=UP, closed=True, crease=30)
    q = random.Random(rng.random())
    pts = along(rect(-w / 2 - 0.06, w / 2 + 0.06, -d / 2 - 0.06, d / 2 + 0.06, 0.2, 1), 1.3 if not level() else 9.0)
    m = [np.array(u) - np.array(p) for p, u in zip(pts, S.grow(pts, 1.0))]
    wob = [q.uniform(0.6, 1.4) for _ in pts]
    rows = [[v3(p[0] + e[0] * o * k, water + y * k, p[1] + e[1] * o * k) for p, e, k in zip(pts, m, wob)] for o, y in ((-0.02, 0.3), (0.16, 0.16), (0.34, 0.0), (0.2, -0.3))]
    loft(b, rows, "ice", "stone", smooth=True, crease=80)
    return b


def fin(g, x, w, d, y0, y1, col=SMOOTH, head=1.6):
    """An upright rib on a wall frame that steps in and back towards its top."""
    for a, b, f, e in ((y0, y1 - head, 1.0, 1.0), (y1 - head, y1 - head * 0.45, 0.74, 0.74), (y1 - head * 0.45, y1, 0.46, 0.5)):
        qbox(g, (x, (a + b) / 2, d * e / 2), (w * f, b - a, d * e), col, "stone", "zZxXY")


def tall_window(g, dark, rng, x, y0, y1, w, lit=0.3, bar_=STEEL, jamb=SMOOTH, depth=0.16, step=1.05, spandrels=(), snow=True):
    """A tall window strip in a wall frame: panes behind steel bars between stone jambs, enamelled panels at the floors, a sill with snow."""
    tgt, col, mat = P.pane_target(g, dark, rng, lit)
    quad(tgt, [(x - w / 2, y0, 0.012), (x + w / 2, y0, 0.012), (x + w / 2, y1, 0.012), (x - w / 2, y1, 0.012)], col, mat)
    for s in (-1, 1):
        qbox(g, (x + s * (w / 2 + 0.08), (y0 + y1) / 2, depth / 2), (0.16, y1 - y0, depth), jamb, "stone", "ZxX")
    qbox(g, (x, y1 + 0.09, depth / 2 + 0.02), (w + 0.44, 0.18, depth + 0.04), jamb, "stone", "ZyYxX")
    qbox(g, (x, y0 - 0.07, depth / 2 + 0.05), (w + 0.44, 0.14, depth + 0.1), jamb, "stone", "ZYyxX")
    if snow:
        snow_shelf(g, (x - w / 2 - 0.02, y0, 0.03), (x + w / 2 + 0.02, y0, 0.03), (0, 0, 1), depth + 0.04, 0.13, rng, 3.0)
    n = max(1, int(round(w / 0.6)))
    for k in range(1, n):
        qbox(g, (x - w / 2 + w * k / n, (y0 + y1) / 2, 0.035), (0.05, y1 - y0, 0.05), bar_, "cloth", "ZxX")
    m = max(1, int(round((y1 - y0) / step)))
    for k in range(1, m):
        y = y0 + (y1 - y0) * k / m
        if all(abs(y - f) > 0.45 for f in spandrels):
            qbox(g, (x, y, 0.03), (w, 0.045, 0.04), bar_, "cloth", "ZyY")
    for f in spandrels:
        qbox(g, (x, f, 0.04), (w, 0.62, 0.05), "copper_dark", "cloth", "ZyY")


def steel_gate(g, x, w, h, z=0.0, col="enamel_green", studs_=True, leaves=2, plate_="steel_ship_dk", stripes=False):
    """A riveted steel door in a wall frame, its foot at y = 0: framed leaves with cross bars, hinges, handles; stripes: a warning at its foot."""
    lw = w / leaves
    for i in range(leaves):
        c = x - w / 2 + lw * (i + 0.5)
        s = -1 if i == 0 and leaves == 2 else 1                                # the hinge side
        bbox(g, (c, h / 2, z + 0.03), (lw - 0.03, h - 0.02, 0.06), col, "cloth", 0.012, "ZxXY")
        f = z + 0.06
        for y, t in ((0.1, 0.2), (h * 0.36, 0.14), (h * 0.68, 0.14), (h - 0.09, 0.16)):
            qbox(g, (c, y, f + 0.012), (lw - 0.06, t, 0.024), plate_, "cloth", "ZyY")
        for q in (-1, 1):
            qbox(g, (c + q * (lw / 2 - 0.1), h / 2, f + 0.01), (0.14, h - 0.04, 0.02), plate_, "cloth", "ZxX")
        if studs_:
            m = max(3, int(h / 0.3))
            studs(g, [(c + q * (lw / 2 - 0.1), 0.12 + (h - 0.24) * k / m, f + 0.02) for q in (-1, 1) for k in range(m + 1)], (0, 0, 1), 0.024)
        for y in (0.45, h * 0.52, h - 0.5):
            qbox(g, (c + s * (lw / 2 - 0.2), y, f + 0.035), (0.42, 0.1, 0.03), IRON, "cloth", "ZyYxX")
            rod(g, (c + s * (lw / 2), y - 0.1, f + 0.02), (c + s * (lw / 2), y + 0.1, f + 0.02), 0.035, IRON, "cloth", sides=6)
        rod(g, (c - s * (lw / 2 - 0.22), 0.95, f + 0.07), (c - s * (lw / 2 - 0.22), 1.35, f + 0.07), 0.02, "steel", "metal", sides=6)
        for y in (0.95, 1.35):
            rod(g, (c - s * (lw / 2 - 0.22), y, f), (c - s * (lw / 2 - 0.22), y, f + 0.08), 0.018, "steel", "metal", sides=5)
        if stripes:
            n = max(3, int(round(lw / 0.32)))
            for k in range(n):
                u0, u1 = c - lw / 2 + 0.03 + (lw - 0.06) * k / n, c - lw / 2 + 0.03 + (lw - 0.06) * (k + 1) / n
                e = 0.18
                lo, hi = c - lw / 2 + 0.03, c + lw / 2 - 0.03
                q = [(min(max(a, lo), hi), y, f + 0.028) for a, y in ((u0 - e, 0.02), (u1 - e, 0.02), (u1 + e, 0.42), (u0 + e, 0.42))]
                oriented(g, q, (0, 0, 1), "yellow" if k % 2 else "black", "cloth")


def bolt(g, x, y, h, z0, z1, col="gold", mat="metal"):
    """A stroke of lightning in relief on a wall frame."""
    p = {k: (x + a * h, y + b * h) for k, (a, b) in dict(A=(0.13, 0.5), B=(-0.2, -0.05), C=(0.02, -0.05), D=(-0.13, -0.5), E=(0.2, 0.08), F=(-0.01, 0.08)).items()}
    for f in ("ABF", "BCEF", "CDE"):
        oriented(g, [(*p[k], z1) for k in f], (0, 0, 1), col, mat)
    for a, b in zip("ABCDEF", "BCDEFA"):
        a, b = p[a], p[b]
        oriented(g, [(*a, z0), (*b, z0), (*b, z1), (*a, z1)], (b[1] - a[1], a[0] - b[0], 0), col, mat)


def turbine(g, x, y, r, z0, d, col=SMOOTH, hub="gold", blades=9):
    """The runner of a water turbine in relief on a wall frame: a ring, curved blades, a hub."""
    lathe(g, (x, y, z0), [(r, 0.0), (r, d), (r * 0.86, d), (r * 0.86, 0.0)], col, "stone", sides=20, axis=(0, 0, 1), crease=30)
    for k in range(blades):
        a = 2 * math.pi * k / blades
        q = [(r * 0.2, a), (r * 0.55, a + 0.12), (r * 0.88, a + 0.5), (r * 0.88, a + 0.86), (r * 0.5, a + 0.5), (r * 0.2, a + 0.45)]
        pts = [(x + rr * math.cos(t), y + rr * math.sin(t)) for rr, t in q]
        hz = [d * 0.9, d * 0.8, d * 0.75, d * 0.25, d * 0.2, d * 0.3]
        P3 = [v3(px, py, z0 + h) for (px, py), h in zip(pts, hz)]
        oriented(g, [P3[0], P3[1], P3[4], P3[5]], (0, 0, 1), col, "stone")
        oriented(g, [P3[1], P3[2], P3[3], P3[4]], (0, 0, 1), col, "stone")
        for i, j in ((0, 1), (1, 2)):
            e = v3(P3[j][1] - P3[i][1], P3[i][0] - P3[j][0], 0)
            oriented(g, [P3[i] - v3(0, 0, hz[i]), P3[j] - v3(0, 0, hz[j]), P3[j], P3[i]], e if e @ (P3[0] - P3[5]) > 0 else -e, col, "stone")
    lathe(g, (x, y, z0), [(r * 0.27, 0.0), (r * 0.27, d * 1.1), (r * 0.16, d * 1.7), (0.0, d * 1.9)], hub, "metal", sides=12, axis=(0, 0, 1), crease=40)


def wall_lantern(g, x, y, h=0.62, reach=0.3, lit="glow_yellow", col=IRON):
    """An angular lantern on a wall frame: a bracket, four panes in an iron frame, a stepped lid."""
    r = h * 0.2
    c = v3(x, y, reach)
    qbox(g, (x, y + h * 0.1, 0.02), (r * 1.3, h * 0.7, 0.04), col, "cloth", "ZxXyY")
    beam(g, (x, y + h * 0.42, 0.0), (x, y + h * 0.42, reach + 0.02), 0.045, 0.045, col, "cloth", up=UP, bevel=0, faces="xXzZ")
    qbox(g, c, (r * 1.7, h * 0.56, r * 1.7), lit, "glow", "xXzZ")
    for sx in (-1, 1):
        for sz in (-1, 1):
            qbox(g, c + v3(sx * r * 0.88, 0, sz * r * 0.88), (0.03, h * 0.6, 0.03), col, "cloth", "xXzZ")
    for yy, w, t in ((h * 0.31, 2.5, 0.05), (h * 0.36, 1.8, 0.05), (h * 0.42, 1.0, 0.06), (-h * 0.3, 2.1, 0.05), (-h * 0.35, 1.2, 0.05)):
        qbox(g, c + v3(0, yy, 0), (r * w, t, r * w), col, "cloth")


@tessellation(0.16, 24)
def intake_tower():
    """The intake tower on the middle of the crest, 24 m: three stepped stages of concrete with upright fins, a frieze of turbine runners and
    lightning, clocks on four sides, the lit lamp room, a flagpole (node "flag" at its head); a steel door up two steps. Its base goes down
    into the lake."""
    rng = random.Random(1903)
    g, dark = Geo(), (Geo(), Geo())
    W1, D1, W2, D2, W3, D3 = 8.3, 6.3, 6.5, 4.9, 4.9, 3.7
    Y1, Y2, Y3 = 11.0, 18.0, 19.6
    base = lake_foot(9.4, 7.4, rng)
    i = here(g, "stone")
    shaft(g, notched(9.0, 7.0, 0.3), 0.0, 1.25, "granite")
    dye(g, "stone", i, (0.86, 0.88, 0.9))
    ring_ = lambda w, d, y: [v3(-w / 2, y, d / 2), v3(w / 2, y, d / 2), v3(w / 2, y, -d / 2), v3(-w / 2, y, -d / 2)]
    sweep(g, ring_(8.6, 6.6, 1.25), [(0.2, 0.0), (0.24, 0.05), (0.2, 0.14), (-0.15, 0.3)], SMOOTH, "stone", axis=UP, closed=True, crease=30)
    # --- first stage: door, frieze, tall windows between fins
    shaft(g, notched(W1, D1, 0.32, 2), 1.25, Y1, PALE, 3)
    for fi, (o, r, n, w) in enumerate(walls(W1, D1)):
        with frame([g, dark[0], dark[1]], o, r, n):
            m = w / 2
            for y, h, dd in ((7.75, 0.22, 0.2), (9.75, 0.26, 0.24)):                       # the frieze between two bands
                bbox(g, (m, y, dd / 2), (w - 1.28, h, dd), SMOOTH, "stone", 0.03, "ZyYxX")
            k0 = here(g, "stone")
            quad(g, [(0.66, 7.8, 0.02), (w - 0.66, 7.8, 0.02), (w - 0.66, 9.7, 0.02), (0.66, 9.7, 0.02)], DARK, "stone")
            dye(g, "stone", k0, (0.5, 0.53, 0.56))
            turbine(g, m, 8.75, 0.82, 0.02, 0.18)
            for s in (-1, 1):
                for dx in ((1.35, 2.75) if fi < 2 else (1.35,)):
                    bolt(g, m + s * dx, 8.75, 1.5, 0.02, 0.16)
            for s in (-1, 1):
                fin(g, m + s * (2.05 if fi < 2 else 1.95), 0.62, 0.5, 1.5, Y1 + 1.5)
                fin(g, m + s * (w / 2 - 0.98 if fi < 2 else w / 2 - 0.9), 0.42, 0.34, 1.5, Y1 + 0.7)
            if fi == 0:
                with frame(g, (0, 0, 0.37), (1, 0, 0), (0, 0, 1)):                            # the porch stands out over the plinth
                    bbox(g, (m, 2.32, -0.18), (3.9, 4.64, 0.36), PALE, "stone", 0.03, "ZxXY")
                    for s in (-1, 1):
                        for dx, ww, dd, h in ((1.45, 0.3, 0.42, 4.55), (1.72, 0.24, 0.24, 4.2)):
                            bbox(g, (m + s * dx, h / 2, dd / 2), (ww, h, dd), SMOOTH, "stone", 0.03, "ZxXY")
                    bbox(g, (m, 4.12, 0.2), (2.62, 0.62, 0.4), SMOOTH, "stone", 0.03, "ZyY")
                    bbox(g, (m, 4.78, 0.24), (4.2, 0.3, 1.2), SMOOTH, "stone", 0.05, "ZyYxX")
                    snow_shelf(g, (m - 2.05, 4.93, -0.33), (m + 2.05, 4.93, -0.33), (0, 0, 1), 1.16, 0.42, rng, 0.9)
                    icicles(g, (m - 2.0, 4.63, 0.8), (m + 2.0, 4.63, 0.8), 13, rng, 0.1, 0.6, 0.035)
                    with frame(g, (0, 0.34, 0.01), (1, 0, 0), (0, 0, 1)):
                        steel_gate(g, m, 2.58, 3.46, plate_=STEEL)
                with frame(g, (0, 0, 0.5), (1, 0, 0), (0, 0, 1)):
                    for s in (-1, 1):
                        wall_lantern(g, m + s * 2.16, 2.95, 0.78, 0.36)
                emblem_relief(g, (m, 6.5, 0.02), (0, 0, 1), (0, 1, 0), 1.06, 0.17)
                for s in (-1, 1):
                    tall_window(g, dark, rng, m + s * 2.72, 2.4, 7.1, 0.52, 0.35)
            else:
                for dx in ((-0.9, 0.9) if fi == 1 else (-0.85, 0.85)):
                    tall_window(g, dark, rng, m + dx, 2.5, 7.0, 0.92, 0.45, spandrels=(4.75,))
                if fi == 1:
                    for s in (-1, 1):
                        tall_window(g, dark, rng, m + s * 2.72, 2.4, 7.1, 0.52, 0.3)
    for k, (w, d) in enumerate(((4.0, 1.15), (3.2, 0.7))):                                     # two steps
        bbox(g, (0, 0.085 + 0.17 * k, 3.5 + d / 2), (w, 0.17, d), "granite", "stone", 0.02, "ZxXY")
    sweep(g, ring_(W1 - 0.64, D1 - 0.64, Y1 - 0.62), [(0.3, 0.0), (0.42, 0.1), (0.42, 0.4), (0.5, 0.46), (0.5, 0.62), (-0.8, 0.66)], SMOOTH, "stone", axis=UP, closed=True, crease=30)
    # --- second stage: clocks and slender windows
    shaft(g, notched(W2, D2, 0.26, 2), Y1, Y2, PALE, 2)
    for fi, (o, r, n, w) in enumerate(walls(W2, D2)):
        with frame([g, dark[0], dark[1]], o, r, n):
            m = w / 2
            P.tower_clock(g, (m, 15.55), 1.18)
            lathe(g, (m, 15.55, 0.0), [(1.72, 0.0), (1.72, 0.1), (1.6, 0.16), (1.38, 0.16), (1.36, 0.0)], SMOOTH, "stone", sides=24, axis=(0, 0, 1), crease=30)
            for s in (-1, 1):
                fin(g, m + s * (1.98 if fi < 2 else 1.92), 0.46, 0.42, Y1 + 0.1, Y2 + 1.3)
                tall_window(g, dark, rng, m + s * 0.42, 11.9, 13.5, 0.5, 0.35, snow=False)
            if fi < 2:
                for s in (-1, 1):
                    fin(g, m + s * 2.66, 0.32, 0.26, Y1 + 0.1, Y2 + 0.6)
        snow_shelf(g, o + v3(r) * (-1.02 if fi < 2 else 0.0) + v3(0, Y1 + 0.03, 0), o + v3(r) * (w + (1.02 if fi < 2 else 0.0)) + v3(0, Y1 + 0.03, 0), n, 0.9 if fi < 2 else 1.1, 0.42, rng, 1.6)
        q = v3(n) * 0.5 + v3(0, Y1 - 0.02, 0)
        w1 = W1 if fi < 2 else D1
        c = v3(n) * ((D1 if fi < 2 else W1) / 2 - 0.32)
        icicles(g, c + q - v3(r) * w1 * 0.4 - v3(0, 0.2, 0), c + q + v3(r) * w1 * 0.4 - v3(0, 0.2, 0), 13, rng, 0.12, 0.8, 0.04)
    sweep(g, ring_(W2 - 0.52, D2 - 0.52, Y2 - 0.5), [(0.24, 0.0), (0.34, 0.08), (0.34, 0.32), (0.42, 0.37), (0.42, 0.5), (-0.6, 0.54)], SMOOTH, "stone", axis=UP, closed=True, crease=30)
    # --- third stage, the lamp room, the crown
    shaft(g, notched(W3, D3, 0.24), Y2, Y3, PALE)
    sweep(g, ring_(W3 - 0.2, D3 - 0.2, Y3 - 0.3), [(0.1, 0.0), (0.24, 0.06), (0.24, 0.3), (-0.5, 0.33)], SMOOTH, "stone", axis=UP, closed=True, crease=30)
    for fi, (o, r, n, w) in enumerate(walls(W3, D3, Y2)):
        snow_shelf(g, o + v3(r) * (-0.5 if fi < 2 else 0.0) + v3(0, 0.04, 0), o + v3(r) * (w + (0.5 if fi < 2 else 0.0)) + v3(0, 0.04, 0), n, 0.74 if fi < 2 else 0.96, 0.34, rng, 1.5)
        with frame(g, o, r, n):
            for s in (-1, 0, 1):
                bbox(g, (w / 2 + s * w * 0.27, 0.72, 0.04), (w * 0.2, 0.8, 0.1), SMOOTH, "stone", 0.02, "ZyYxX")
    LW, LD, Y4 = 3.9, 2.8, 22.2
    for fi, (o, r, n, w) in enumerate(walls(LW, LD, Y3)):
        with frame(g, o, r, n):
            h = Y4 - Y3
            qbox(g, (w / 2, 0.24, -0.02), (w, 0.48, 0.1), SMOOTH, "stone", "ZY")
            quad(g, [(0.0, 0.45, -0.03), (w, 0.45, -0.03), (w, h, -0.03), (0.0, h, -0.03)], "glow_orange", "glow")
            k = 5 if fi < 2 else 4
            for q in range(k + 1):
                x = w * q / k
                bbox(g, (min(max(x, 0.08), w - 0.08), h / 2, 0.05), (0.18, h, 0.26), SMOOTH, "stone", 0.02, "ZxX")
                if q < k:
                    qbox(g, (x + w / k / 2, h / 2 + 0.2, 0.0), (0.05, h - 0.45, 0.05), STEEL, "cloth", "ZxX")
            for y in (1.05, 1.7, 2.2):
                qbox(g, (w / 2, y, 0.0), (w, 0.05, 0.05), STEEL, "cloth", "ZyY")
        snow_shelf(g, o + v3(r) * (-0.45 if fi < 2 else 0.0) + v3(0, 0.02, 0), o + v3(r) * (w + (0.45 if fi < 2 else 0.0)) + v3(0, 0.02, 0), n, 0.52, 0.2, rng, 1.4)
    top = lambda w, d: [(-w / 2, d / 2), (w / 2, d / 2), (w / 2, -d / 2), (-w / 2, -d / 2)]
    y = Y4
    for w, d, h in ((4.9, 3.8, 0.42), (3.9, 2.9, 0.5), (2.8, 2.0, 0.5), (1.6, 1.2, 0.42)):
        shaft(g, notched(w, d, 0.16) if w > 2 else top(w, d), y, y + h, SMOOTH)
        fan(g, [(x, y + h, z) for x, z in top(w, d)], UP, SMOOTH)
        if w > 4:
            fan(g, [(x, y, z) for x, z in top(w, d)], (0, -1, 0), SMOOTH)
            icicles(g, (-w / 2 + 0.1, y, d / 2 - 0.04), (w / 2 - 0.1, y, d / 2 - 0.04), 12, rng, 0.1, 0.55, 0.035)
            icicles(g, (-w / 2 + 0.1, y, -d / 2 + 0.04), (w / 2 - 0.1, y, -d / 2 + 0.04), 12, rng, 0.1, 0.55, 0.035)
        y += h
    y = Y4 + 0.42
    for w, d, wi, di, h in ((4.9, 3.8, 3.9, 2.9, 0.5), (3.9, 2.9, 2.8, 2.0, 0.5), (2.8, 2.0, 1.6, 1.2, 0.42)):
        for fi, (o, r, n, ww) in enumerate(walls(wi, di, y)):
            e = (w - wi) / 2
            snow_shelf(g, o + v3(r) * (-e if fi < 2 else 0.0), o + v3(r) * (ww + (e if fi < 2 else 0.0)), n, (d - di) / 2 if fi < 2 else e, h * 0.72, rng, 1.6)
        y += h
    snow_bed(g, top(1.6, 1.2), 24.04, 0.24, rng, 0.05, 0.6, 0.3)
    # --- the flagpole
    lathe(g, (0, 24.0, 0), [(0.2, 0.0), (0.2, 0.35), (0.11, 0.42), (0.06, 1.2), (0.035, 5.4), (0.0, 5.42)], "steel_white", "cloth", sides=8, crease=35)
    lathe(g, (0, 29.4, 0), [(0.0, 0.0), (0.07, 0.03), (0.1, 0.1), (0.07, 0.17), (0.0, 0.2)], "gold", "metal", sides=10)
    rod(g, (0.1, 24.9, 0), (0.05, 29.3, 0), 0.008, "rope", "cloth", sides=3)
    boxes = ((0, 12.0, 0), (9.0, 24.0, 7.0))
    store("intake_tower", g, boxes, dark=dark, more=[("base", base, (0, -8, 0), []), ("flag", None, (0.0, 29.35, 0.0), [])], voxel=0.14, reach=2.4, floor=0.42, strength=0.95, mottle=0.12)


def gauge(g, x, y, r, z=0.0):
    """A big dial on a wall frame that shows how high the lake stands: a bronze ring, a white face with its scale, a red needle."""
    lathe(g, (x, y, z), [(r + 0.16, 0.0), (r + 0.16, 0.12), (r + 0.06, 0.18), (r, 0.13)], "bronze", "metal", sides=24, axis=(0, 0, 1), crease=40)
    lathe(g, (x, y, z + 0.12), [(r, 0.0), (0.0, 0.0)], "white", "cloth", sides=24, axis=(0, 0, 1))
    for k in range(19):
        a = math.radians(225 - 15 * k)
        d = v3(math.cos(a), math.sin(a), 0)
        L, t = (0.2 * r, 0.05 * r) if k % 3 == 0 else (0.11 * r, 0.028 * r)
        n = v3(-d[1], d[0], 0) * t
        c0, c1 = v3(x, y, z + 0.13) + d * (r * 0.9 - L), v3(x, y, z + 0.13) + d * r * 0.9
        oriented(g, [c0 - n, c0 + n, c1 + n, c1 - n], (0, 0, 1), "black" if k < 14 else "red", "cloth")
    a = math.radians(225 - 15 * 14.6)
    d, n = v3(math.cos(a), math.sin(a), 0), v3(-math.sin(a), math.cos(a), 0)
    c = v3(x, y, z + 0.16)
    oriented(g, [c - d * r * 0.22 - n * r * 0.05, c - d * r * 0.22 + n * r * 0.05, c + d * r * 0.78], (0, 0, 1), "red", "cloth")
    lathe(g, (x, y, z + 0.12), [(r * 0.09, 0.0), (r * 0.09, 0.07), (0.0, 0.09)], "black", "cloth", sides=8, axis=(0, 0, 1), crease=40)


def louvre(g, x, y, w, h, col=STEEL, n=6):
    """A louvred opening on a wall frame: slats in an iron frame before the dark."""
    quad(g, [(x - w / 2, y - h / 2, 0.012), (x + w / 2, y - h / 2, 0.012), (x + w / 2, y + h / 2, 0.012), (x - w / 2, y + h / 2, 0.012)], "black", "cloth")
    for s in (-1, 1):
        qbox(g, (x + s * (w / 2 + 0.04), y, 0.07), (0.1, h + 0.18, 0.14), col, "cloth", "ZxX")
        qbox(g, (x, y + s * (h / 2 + 0.04), 0.07), (w, 0.1, 0.14), col, "cloth", "ZyY")
    for k in range(n):
        yy = y - h / 2 + h * (k + 0.72) / n
        oriented(g, [(x - w / 2, yy, 0.02), (x + w / 2, yy, 0.02), (x + w / 2, yy - h / n * 0.9, 0.08), (x - w / 2, yy - h / n * 0.9, 0.08)], (0, 0.5, 1), col, "cloth")


@tessellation(0.14, 24)
def valve_house():
    """The house of the sluice valves on the lake side of the crest, 8 x 6 m and 13 m high: concrete between corner piers, tall window strips, a
    dial that shows the level of the lake, a steel door; a steep copper roof gone green with snow on its flat top; at the back the hoist of
    the sluice gate over the water."""
    rng = random.Random(1906)
    g, dark = Geo(), (Geo(), Geo())
    W, D, E = 7.6, 5.6, 9.0
    base = lake_foot(8.2, 6.2, rng)
    i = here(g, "stone")
    shaft(g, rect(-4.0, 4.0, -3.0, 3.0), 0.0, 0.95, "granite")
    dye(g, "stone", i, (0.86, 0.88, 0.9))
    rg = lambda w, d, y: [v3(-w / 2, y, d / 2), v3(w / 2, y, d / 2), v3(w / 2, y, -d / 2), v3(-w / 2, y, -d / 2)]
    sweep(g, rg(W, D, 0.95), [(0.2, 0.0), (0.24, 0.05), (0.2, 0.13), (-0.12, 0.27)], SMOOTH, "stone", axis=UP, closed=True, crease=30)
    shaft(g, notched(W, D, 0.3, 2), 0.95, E, PALE, 3)
    for fi, (o, r, n, w) in enumerate(walls(W, D)):
        with frame([g, dark[0], dark[1]], o, r, n):
            m = w / 2
            for s in (-1, 1):
                fin(g, m + s * (w / 2 - 0.86), 0.5, 0.4, 1.15, E - 0.1, head=1.0)
            if fi == 0:
                for s in (-1, 1):
                    fin(g, m + s * 1.32, 0.42, 0.34, 1.15, E - 0.1, head=1.3)
                    tall_window(g, dark, rng, m + s * 2.12, 2.1, 7.9, 0.62, 0.45, spandrels=(4.7,))
                with frame(g, (0, 0, 0.24), (1, 0, 0), (0, 0, 1)):                              # the porch
                    bbox(g, (m, 1.5, -0.1), (2.36, 3.0, 0.24), PALE, "stone", 0.02, "ZxXY")
                    for s in (-1, 1):
                        bbox(g, (m + s * 0.97, 1.42, 0.12), (0.3, 2.84, 0.26), SMOOTH, "stone", 0.03, "ZxXY")
                    bbox(g, (m, 2.7, 0.12), (1.64, 0.32, 0.26), SMOOTH, "stone", 0.03, "ZyY")
                    bbox(g, (m, 3.06, 0.26), (2.8, 0.24, 1.0), SMOOTH, "stone", 0.05, "ZyYxX")
                    snow_shelf(g, (m - 1.36, 3.18, -0.22), (m + 1.36, 3.18, -0.22), (0, 0, 1), 0.96, 0.36, rng, 0.8)
                    icicles(g, (m - 1.3, 2.94, 0.72), (m + 1.3, 2.94, 0.72), 9, rng, 0.08, 0.5, 0.03)
                    bbox(g, (m, 0.06, 0.4), (2.3, 0.12, 0.75), "granite", "stone", 0.02, "ZxXY")
                    with frame(g, (0, 0.12, 0.02), (1, 0, 0), (0, 0, 1)):
                        steel_gate(g, m, 1.6, 2.4, plate_=STEEL)
                gauge(g, m, 5.05, 0.92)
                P.wall_lamp(g, m, 7.1, 0.7)
                louvre(g, m, 8.05, 1.3, 0.8, n=5)
            elif fi == 1:                                                                        # over the water: the hoist of the gate
                for s in (-1, 1):
                    tall_window(g, dark, rng, m + s * 2.0, 2.1, 7.9, 0.7, 0.35, spandrels=(4.7,))
                    fin(g, m + s * 1.2, 0.42, 0.34, 1.15, E - 0.1, head=1.3)
                    beam(g, (m + s * 0.5, 4.2, 0.0), (m + s * 0.5, 4.2, 1.5), 0.2, 0.34, STEEL, "cloth", up=UP, bevel=0)
                    beam(g, (m + s * 0.5, 3.1, 0.02), (m + s * 0.5, 4.05, 1.2), 0.14, 0.14, STEEL, "cloth", up=(1, 0, 0), bevel=0)
                    rod(g, (m + s * 0.28, 4.3, 1.25), (m + s * 0.28, -1.0, 1.25), 0.035, IRON, "cloth", sides=5)
                lathe(g, (m, 4.55, 1.05), [(0.0, -0.72), (0.12, -0.72), (0.12, -0.5), (0.3, -0.5), (0.3, -0.42), (0.2, -0.42), (0.2, 0.42), (0.3, 0.42), (0.3, 0.5), (0.12, 0.5), (0.12, 0.72), (0.0, 0.72)], IRON, "cloth", sides=12, axis=(1, 0, 0), crease=30)
                quad(g, [(m - 0.62, 2.9, 0.014), (m + 0.62, 2.9, 0.014), (m + 0.62, 5.2, 0.014), (m - 0.62, 5.2, 0.014)], "black", "cloth")
                bbox(g, (m, 5.34, 0.5), (1.9, 0.2, 1.7), SMOOTH, "stone", 0.04, "ZyYxX")
                snow_shelf(g, (m - 0.92, 5.44, 0.02), (m + 0.92, 5.44, 0.02), (0, 0, 1), 1.3, 0.34, rng, 0.9)
                louvre(g, m, 7.2, 1.3, 1.3)
            else:
                tall_window(g, dark, rng, m - 0.92, 2.1, 7.9, 0.7, 0.35, spandrels=(4.7,))
                tall_window(g, dark, rng, m + 0.92, 2.1, 7.9, 0.7, 0.35, spandrels=(4.7,))
                fin(g, m, 0.42, 0.34, 1.15, E - 0.1, head=1.3)
                louvre(g, m - 0.92, 1.5, 0.7, 0.42, n=3) if fi == 2 else None
    # cornice, the green roof: steep sides with standing seams, a curb, a flat top under snow, a finial
    sweep(g, rg(W - 0.6, D - 0.6, E - 0.35), [(0.28, 0.0), (0.4, 0.06), (0.4, 0.3), (0.52, 0.4), (0.62, 0.42), (0.62, 0.72), (-0.4, 0.78)], SMOOTH, "stone", axis=UP, closed=True, crease=30)
    y0, y1, inset = E + 0.4, 11.35, 0.92
    e, t = rg(W + 0.5, D + 0.5, y0), rg(W + 0.5 - 2 * inset, D + 0.5 - 2 * inset, y1)
    for k in range(4):
        a, b, c, d = e[k], e[(k + 1) % 4], t[(k + 1) % 4], t[k]
        n = normalize(np.cross(b - a, d - a))
        n = n if n[1] > 0 else -n
        m = int(round(float(np.linalg.norm(b - a)) / 0.62))
        for j in range(m):                                                       # each sheet a green of its own
            f0, f1 = j / m, (j + 1) / m
            i = here(g, "cloth")
            oriented(g, [a + (b - a) * f0, a + (b - a) * f1, d + (c - d) * f1, d + (c - d) * f0], n, "verdigris", "cloth")
            worn(g, "cloth", i, rng.uniform(0.78, 1.0))
            if j:
                beam(g, a + (b - a) * f0 + n * 0.03, d + (c - d) * f0 + n * 0.03, 0.045, 0.07, "verdigris", "cloth", up=n, bevel=0, faces="xXZ")
        beam(g, a + n * 0.02, d + n * 0.02, 0.14, 0.12, "verdigris", "cloth", up=UP, bevel=0, faces="xXzZ")
        qbox(g, (a + b) / 2 + v3(0, 0.03, 0), (abs(b[0] - a[0]) + 0.16, 0.12, abs(b[2] - a[2]) + 0.16), "copper_dark", "metal", "xXzZyY")
    w2, d2 = W + 0.5 - 2 * inset, D + 0.5 - 2 * inset
    sweep(g, rg(w2, d2, y1 - 0.08), [(0.0, 0.0), (0.14, 0.02), (0.16, 0.2), (0.05, 0.28), (-0.3, 0.3)], "verdigris", "cloth", axis=UP, closed=True, crease=40)
    q = [v3(-0.9, 12.2, 0), v3(0.9, 12.2, 0)]
    rt = rg(w2 - 0.3, d2 - 0.3, y1 + 0.2)
    for pts, n in (([rt[0], rt[1], q[1], q[0]], (0, 1, 1)), ([rt[2], rt[3], q[0], q[1]], (0, 1, -1)), ([rt[1], rt[2], q[1]], (1, 1, 0)), ([rt[3], rt[0], q[0]], (-1, 1, 0))):
        oriented(g, pts, n, "verdigris", "cloth")
    snow_hip(g, w2, d2, y1 + 0.17, 0.9, 1.05, rng)
    lathe(g, (0, 12.35, 0), [(0.2, 0.0), (0.2, 0.2), (0.09, 0.3), (0.13, 0.42), (0.05, 0.62), (0.0, 0.9)], "copper_dark", "metal", sides=8, crease=40)
    for s in (-1, 1):                                                               # copper downpipes, icicles along the eaves
        with frame(g, (0, 0, D / 2), (1, 0, 0), (0, 0, 1)):
            P.drainpipe(g, s * (W / 2 - 0.3), 0.08, 1.15, E - 0.3, "copper_dark")
        icicles(g, (-W / 2 - 0.1, E + 0.05, s * (D / 2 + 0.28)), (W / 2 + 0.1, E + 0.05, s * (D / 2 + 0.28)), 20, rng, 0.1, 0.9, 0.04)
        icicles(g, (s * (W / 2 + 0.28), E + 0.05, -D / 2), (s * (W / 2 + 0.28), E + 0.05, D / 2), 14, rng, 0.1, 0.8, 0.04)
    for s in (-1, 1):                                                                # guides of the gate, the gate itself, half in the water
        qbox(base, (s * 1.35, -3.6, -3.28), (0.3, 7.2, 0.36), STEEL, "cloth", "xXzY")
    bbox(base, (0, -1.9, -3.26), (2.4, 1.9, 0.18), "steel_boot", "cloth", 0.02, "zyY")
    for y in (-1.2, -1.75, -2.3):
        qbox(base, (0, y, -3.4), (2.4, 0.14, 0.16), "rust_dark", "cloth", "zyY")
    store("valve_house", g, ((0, 6.5, 0), (8.0, 13.0, 6.0)), dark=dark, more=[("base", base, (0, -8, 0), [])], voxel=0.12, reach=2.2, floor=0.42, strength=0.95, mottle=0.12)


def gate_leaf(s, rng):
    """One leaf of the crest's gate, 4 x 5.5 m, its hinge in the origin; s: +1 if it lies to the right of the hinge. Both faces are finished."""
    g = Geo()
    W, H_, T = 3.985, 5.42, 0.09
    A, B = "steel_ship", STEEL
    x = lambda u: s * u
    bbox(g, (x((W + 0.03) / 2), H_ / 2 + 0.04, 0), (W - 0.03, H_, T), A, "cloth", 0.01)
    for q in (-1, 1):
        f, n = q * T / 2, (0, 0, q)
        face = "ZxXyY" if q > 0 else "zxXyY"
        for u, w in ((0.17, 0.28), (W - 0.14, 0.26), (W / 2, 0.16)):                          # frame and cross bars
            qbox(g, (x(u), H_ / 2 + 0.04, f + q * 0.025), (w, H_ - 0.02, 0.05), B, "cloth", face)
        for y, h in ((0.72, 0.16), (2.35, 0.2), (3.95, 0.2), (H_ - 0.1, 0.24)):
            qbox(g, (x(W / 2 + 0.01), y, f + q * 0.03), (W - 0.1, h, 0.06), B, "cloth", face)
        for y0, y1, u0, u1 in ((0.85, 2.25, 0.35, 1.9), (0.85, 2.25, 3.65, 2.1), (4.05, 5.2, 0.35, 1.9), (4.05, 5.2, 3.65, 2.1)):
            beam(g, (x(u0), y0, f + q * 0.012), (x(u1), y1, f + q * 0.012), 0.11, 0.024, B, "cloth", up=(0, 0, 1), bevel=0, faces="xXZ" if q > 0 else "xXz")
        studs(g, [(x(u), 0.9 + 0.36 * k, f + q * 0.05) for u in (0.08, 0.26, W - 0.05, W - 0.22) for k in range(13)], n, 0.028)
        studs(g, [(x(0.5 + 0.38 * k), y, f + q * 0.06) for y in (2.35, 3.95, H_ - 0.1) for k in range(9)], n, 0.028)
        m = 10                                                                              # stripes at the foot
        lo, hi = 0.03, W
        for k in range(-1, m):
            a, b, e = lo + (hi - lo) * k / m, lo + (hi - lo) * (k + 1) / m, 0.4
            q4 = [(min(max(u, lo), hi), y) for u, y in ((a, 0.05), (b, 0.05), (b + e, 0.62), (a + e, 0.62))]
            if len({round(u, 3) for u, _ in q4}) > 1:
                oriented(g, [(x(u), y, f + q * 0.056) for u, y in q4], n, "yellow" if k % 2 else "black", "cloth")
        for y in (0.55, 2.35, 4.6):                                                        # straps of the hinges
            qbox(g, (x(0.62), y + (0.24 if y != 2.35 else 0.0), f + q * 0.075), (1.2, 0.16, 0.05), IRON, "cloth", face)
            studs(g, [(x(u), y + (0.24 if y != 2.35 else 0.0), f + q * 0.1) for u in (0.3, 0.65, 1.05)], n, 0.035)
        rod(g, (x(W - 0.42), 1.15, f + q * 0.16), (x(W - 0.42), 1.75, f + q * 0.16), 0.028, "steel", "metal", sides=6, caps=True)
        for y in (1.2, 1.7):
            rod(g, (x(W - 0.42), y, f), (x(W - 0.42), y, f + q * 0.16), 0.022, "steel", "metal", sides=5)
        # the peephole: a box with a slit, its slide pushed up
        c = v3(x(2.75), 1.72, f)
        qbox(g, c + v3(0, 0, q * 0.05), (0.42, 0.3, 0.1), IRON, "cloth", face)
        qbox(g, c + v3(0, -0.02, q * 0.102), (0.3, 0.09, 0.006), "black", "cloth", "Z" if q > 0 else "z")
        qbox(g, c + v3(0, 0.1, q * 0.115), (0.36, 0.1, 0.02), B, "cloth", face)
    for y in (0.79, 2.35, 4.84):
        lathe(g, (0, y, 0), [(0.0, -0.2), (0.085, -0.2), (0.085, 0.2), (0.0, 0.2)], IRON, "cloth", sides=8, crease=30)
    rod(g, (x(W - 0.1), 0.0, -0.13), (x(W - 0.1), 1.1, -0.13), 0.03, "steel", "metal", sides=6, caps=True)        # the bolt that goes into the ground
    qbox(g, (x(W - 0.3), 1.45, -0.12), (0.34, 0.3, 0.14), IRON, "cloth", "zxXyY")
    snow_ridge(g, (min(x(0.05), x(W)), H_ + 0.04, 0), (max(x(0.05), x(W)), H_ + 0.04, 0), 0.12, 0.05, rng, 0.02, 1.2)
    return g


@tessellation(0.12, 20)
def crest_gate():
    """The gatehouse at the crest's end, 18 m wide: two stepped pylons, a lintel with the regime's emblem on both sides, lanterns, narrow
    windows, and the double steel door (nodes "door_l", "door_r", hinges at x = -4 and +4). Outside = +z."""
    rng = random.Random(1904)
    g, dark = Geo(), (Geo(), Geo())
    X0, X1 = 4.0, 9.0
    for s in (-1, 1):
        cx = s * (X0 + X1) / 2
        # the pylon: granite foot, shaft with stepped corners, crown
        out = lambda w, d, n, k=1: [(cx + x, z) for x, z in notched(w, d, n, k)]
        i = here(g, "stone")
        shaft(g, rect(cx - 2.5, cx + 2.5, -1.5, 1.5), 0.0, 1.1, "granite")
        dye(g, "stone", i, (0.86, 0.88, 0.9))
        rg = lambda w, d, y: [v3(cx - w / 2, y, d / 2), v3(cx + w / 2, y, d / 2), v3(cx + w / 2, y, -d / 2), v3(cx - w / 2, y, -d / 2)]
        sweep(g, rg(4.7, 2.7, 1.1), [(0.15, 0.0), (0.18, 0.05), (0.14, 0.12), (-0.2, 0.26)], SMOOTH, "stone", axis=UP, closed=True, crease=30)
        shaft(g, out(4.64, 2.64, 0.2, 2), 1.1, 8.2, PALE, 3)
        sweep(g, rg(4.3, 2.3, 7.9), [(0.17, 0.0), (0.27, 0.08), (0.27, 0.36), (0.35, 0.42), (0.35, 0.62), (-0.4, 0.66)], SMOOTH, "stone", axis=UP, closed=True, crease=30)
        shaft(g, out(3.9, 1.9, 0.2), 8.5, 9.1, SMOOTH)
        fan(g, [(x, 9.1, z) for x, z in rect(cx - 1.95, cx + 1.95, -0.95, 0.95)], UP, SMOOTH)
        shaft(g, rect(cx - 1.4, cx + 1.4, -0.6, 0.6), 9.1, 9.5, SMOOTH)
        fan(g, [(x, 9.5, z) for x, z in rect(cx - 1.4, cx + 1.4, -0.6, 0.6)], UP, SMOOTH)
        snow_bed(g, rect(cx - 1.4, cx + 1.4, -0.6, 0.6, 0.1), 9.5, 0.36, rng, 0.08, 0.8)
        for fi, (o, r, n, w) in enumerate(walls(3.9, 1.9, 8.55, cx)):
            snow_shelf(g, o + v3(r) * (-0.52 if fi < 2 else 0.0), o + v3(r) * (w + (0.52 if fi < 2 else 0.0)), n, 0.52, 0.3, rng, 1.2)
        for fi, (o, r, n, w) in enumerate(walls(2.8, 1.2, 9.1, cx)):
            snow_shelf(g, o + v3(r) * (-0.5 if fi < 2 else 0.0), o + v3(r) * (w + (0.5 if fi < 2 else 0.0)), n, 0.36 if fi < 2 else 0.5, 0.28, rng, 1.2)
        for fi, (o, r, n, w) in enumerate(walls(4.64, 2.64, 0.0, cx)):
            side = fi > 1 and v3(n)[0] * s < 0                                         # the wall towards the passage
            snow_shelf(g, o + v3(0, 1.24, 0) + v3(r) * 0.2, o + v3(0, 1.24, 0) + v3(r) * (w - 0.2), n, 0.16, 0.1, rng, 1.4) if not side else None
            with frame([g, dark[0], dark[1]], o, r, n):
                m = w / 2
                if side:
                    for x in (0.36, w - 0.36):                                             # stops the open leaves come to rest between
                        qbox(g, (x, 2.75, 0.08), (0.4, 5.5, 0.16), SMOOTH, "stone", "ZxX")
                    continue
                if fi < 2:
                    for q in (-1, 1):
                        fin(g, m + q * 0.86, 0.42, 0.34, 1.3, 9.0, head=1.3)
                        fin(g, m + q * 1.6, 0.3, 0.22, 1.3, 8.15, head=1.0)
                    if fi == 1 and s > 0:                                                  # the guard's own door on the inside
                        with frame(g, (0, 0, 0.02), (1, 0, 0), (0, 0, 1)):
                            bbox(g, (m, 1.32, 0.02), (1.24, 2.64, 0.42), SMOOTH, "stone", 0.03, "ZxXY")
                            with frame(g, (0, 0.02, 0.24), (1, 0, 0), (0, 0, 1)):
                                steel_gate(g, m, 0.92, 2.2, leaves=1)
                        tall_window(g, dark, rng, m, 3.4, 7.2, 0.62, 0.3)
                    else:
                        tall_window(g, dark, rng, m, 2.3, 7.2, 0.62, 0.55 if fi == 0 else 0.35)
                        for q in range(5):                                                 # bars
                            rod(g, (m - 0.24 + q * 0.12, 2.32, 0.14), (m - 0.24 + q * 0.12, 7.18, 0.14), 0.016, IRON, "cloth", sides=4)
                else:
                    for q in (-1, 1):
                        fin(g, m + q * 0.62, 0.34, 0.26, 1.3, 8.6, head=1.2)
                    tall_window(g, dark, rng, m, 3.0, 7.0, 0.5, 0.3)
        with frame(g, (s * 4.52, 3.35, 1.32), (1, 0, 0), (0, 0, 1)):
            wall_lantern(g, 0, 0, 0.8, 0.34)
        with frame(g, (s * 4.52, 3.35, -1.32), (-1, 0, 0), (0, 0, -1)):
            wall_lantern(g, 0, 0, 0.8, 0.34)
        for y in (0.79, 2.35, 4.84):                                                        # pintles in the jambs
            qbox(g, (s * 4.16, y - 0.26, 0), (0.44, 0.1, 0.26), IRON, "cloth")
        qbox(g, (s * 4.2, 2.75, 0), (0.38, 5.5, 0.5), SMOOTH, "stone", "xXzZ")
    # the lintel between them: soffit, two faces with emblem and lightning, a stepped top
    ZL = 1.12
    fan(g, [(x, 5.5, z) for x, z in rect(-4.3, 4.3, -ZL, ZL)], (0, -1, 0), SMOOTH)
    for q in (-1, 1):
        with frame(g, (0, 0, q * ZL), (q, 0, 0), (0, 0, q)):
            for x0, x1 in ((-4.3, 0), (0, 4.3)):
                for y0, y1 in ((5.5, 6.6), (6.6, 8.0)):
                    quad(g, [(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0)], PALE, "stone")
            bbox(g, (0, 5.66, 0.09), (8.4, 0.34, 0.18), SMOOTH, "stone", 0.03, "ZyY")
            bbox(g, (0, 7.95, 0.09), (8.4, 0.26, 0.18), SMOOTH, "stone", 0.03, "ZyY")
            for e in (-1, 1):
                k0 = here(g, "stone")
                quad(g, [(e * 2.75 - 1.05, 6.05, 0.012), (e * 2.75 + 1.05, 6.05, 0.012), (e * 2.75 + 1.05, 7.6, 0.012), (e * 2.75 - 1.05, 7.6, 0.012)], DARK, "stone")
                dye(g, "stone", k0, (0.5, 0.53, 0.56))
                for dx in (-0.55, 0.0, 0.55):
                    bolt(g, e * 2.75 + dx, 6.82, 1.2, 0.012, 0.1)
                bbox(g, (e * 1.52, 6.82, 0.08), (0.2, 1.9, 0.16), SMOOTH, "stone", 0.02, "ZxXyY")
                bbox(g, (e * 3.95, 6.82, 0.08), (0.2, 1.9, 0.16), SMOOTH, "stone", 0.02, "ZxXyY")
            emblem_relief(g, (0, 6.95, 0.02), (0, 0, 1), (0, 1, 0), 1.28, 0.2)
            icicles(g, (-3.8, 5.5, -0.06), (3.8, 5.5, -0.06), 17, rng, 0.08, 0.55, 0.035)
    for q in (-1, 1):
        a, b = (v3(-4.3, 8.08, ZL), v3(4.3, 8.08, ZL)) if q > 0 else (v3(4.3, 8.08, -ZL), v3(-4.3, 8.08, -ZL))
        sweep(g, [a, b], [(0.0, 0.0), (0.22, 0.05), (0.22, 0.26), (-0.3, 0.32)], SMOOTH, "stone", axis=UP, caps=False, crease=30)
        qbox(g, (0, 8.55, q * 0.7), (2.6, 0.5, 0.24), SMOOTH, "stone")
    fan(g, [(x, 8.36, z) for x, z in rect(-4.3, 4.3, -1.0, 1.0)], UP, SMOOTH)
    shaft(g, rect(-1.6, 1.6, -0.82, 0.82), 8.3, 9.0, SMOOTH)
    fan(g, [(x, 9.0, z) for x, z in rect(-1.6, 1.6, -0.82, 0.82)], UP, SMOOTH)
    snow_bed(g, rect(-1.6, 1.6, -0.82, 0.82, 0.1), 9.0, 0.34, rng, 0.08, 0.9)
    for e in (-1, 1):
        snow_bed(g, rect(min(e * 1.55, e * 4.35), max(e * 1.55, e * 4.35), -1.26, 1.26), 8.36, 0.38, rng, 0.08, 1.1)
    leaves = [(n, gate_leaf(s, random.Random(1905 + s)), (-s * 4.0, 0.0, 0.0), []) for n, s in (("door_l", 1), ("door_r", -1))]
    store("crest_gate", g, ((-6.5, 4.75, 0), (5.0, 9.5, 3.0)), ((6.5, 4.75, 0), (5.0, 9.5, 3.0)), dark=dark, more=leaves, voxel=0.11, reach=2.0, floor=0.42, strength=0.95, mottle=0.12)


# ---------------------------------------------------------------------------
# the switchyard
# ---------------------------------------------------------------------------

GLAZE = "cloth"                                                    # what porcelain is made of, as far as the game's materials go


def porcelain(g, p, d, L, r, n, col="insulator", core=0.45, sides=8, cap=IRON, taper=0.0, fine=True):
    """A ribbed insulator from p along d, L long: n sheds of radius r (less by `taper` at its end) round a core, iron fittings at both ends."""
    p, d = v3(p), normalize(v3(d))
    e = min(0.12 * L, 0.09)
    prof = [(r * core, e)]
    for k in range(n):
        q = r * (1 - taper * (k + 0.5) / n)
        a, b = e + (L - 2 * e) * k / n, e + (L - 2 * e) * (k + 1) / n
        prof += [(q, a + (b - a) * 0.3), (q * 0.97, a + (b - a) * 0.42), (q * core, b)] if fine and not level() else [(q, a + (b - a) * 0.4), (q * core, b)]
    with polygonal():
        if level() < 2:
            lathe(g, p, prof, col, GLAZE, sides=sides if not level() else 6, axis=d, crease=65)
        else:
            lathe(g, p, [(r * 0.8, 0.0), (r * 0.8 * (1 - taper), L)], col, GLAZE, sides=5, axis=d)
        if level() < 2:
            lathe(g, p, [(r * 0.62, 0.0), (r * 0.62, e)], cap, "cloth", sides=6, axis=d, crease=30)
            lathe(g, p + d * (L - e), [(r * 0.62, 0.0), (r * 0.62, e), (0.0, e)], cap, "cloth", sides=6, axis=d, crease=30)


def tap(g, c, axis, r, col="red"):
    """A small hand wheel on a valve."""
    c, a = v3(c), normalize(v3(axis))
    u = normalize(np.cross(a, UP if abs(a[1]) < 0.9 else (1, 0, 0)))
    w = np.cross(a, u)
    with polygonal():
        torus(g, c, a, r, r * 0.13, col, "cloth", seg=9, sides=3)
    for d in (u, w):
        beam(g, c - d * r, c + d * r, r * 0.2, r * 0.12, col, "cloth", up=a, bevel=0, faces="zZ")


def chain_insulator(g, top, L, r, n, col="insulator", d=(0, -1, 0), sides=8):
    """A string of cap-and-pin insulators hanging from `top`, L long with its clamp. Returns where the wire lies."""
    top, d = v3(top), normalize(v3(d))
    a = 0.12 * L
    rod(g, top, top + d * a, 0.022, IRON, "cloth", sides=4)
    step = (L - 2 * a) / n
    for k in range(n):
        c = top + d * (a + step * k)
        with polygonal():
            if level() == 0:
                lathe(g, c, [(0.045, 0.0), (r, step * 0.6), (r * 0.94, step * 0.76), (0.04, step * 0.9)], col, GLAZE, sides=sides, axis=d, crease=60)
            elif level() == 1:
                lathe(g, c, [(0.045, step * 0.2), (r, step * 0.65), (0.04, step * 0.8)], col, GLAZE, sides=6, axis=d, crease=60)
    if level() == 2:
        with polygonal():
            lathe(g, top, [(r * 0.75, a), (r * 0.75, L - a)], col, GLAZE, sides=4, axis=d)
    q = top + d * L
    rod(g, q - d * a, q, 0.022, IRON, "cloth", sides=4)
    bbox(g, q, (0.07, 0.09, 0.3), IRON, "cloth", 0.015)
    return q


def stout(w):
    """The width of a bar, or from afar what is still drawn of one: a mast without its bracing would be four sticks."""
    return w if level() < 2 else max(w, glb.FAR * 0.85)


def leg_bar(g, a, b, w, col, up=(0, 0, 1)):
    """A square bar with its four sides, however far away (gen_props.beam leaves only two of a thin one)."""
    a, b = v3(a), v3(b)
    d = normalize(b - a)
    s = normalize(np.cross(up, d)) * w / 2
    t = normalize(np.cross(d, s)) * w / 2
    q = (s + t, t - s, -s - t, s - t)
    for u, v in zip(q, q[1:] + q[:1]):
        oriented(g, [a + u, a + v, b + v, b + u], u + v, col)


def mast(g, a0, a1, w0, w1, levels, col, leg=0.1, lace=0.06, cross=True):
    """A square lattice of angle iron from a0 to a1, w0 / w1: (x, z) widths at foot and head; levels: heights (0..1) of its panels, each side crossed (or
    laced in a zigzag)."""
    leg, lace, cross = stout(leg), stout(lace), cross and level() < 2
    a0, a1, w0, w1 = v3(a0), v3(a1), np.array(w0, float) / 2, np.array(w1, float) / 2
    d = normalize(a1 - a0)
    ux = v3(1, 0, 0) if abs(d[0]) < 0.9 else v3(0, 1, 0)                             # the section's two directions
    uz = v3(0, 0, 1)

    def at(t, c):
        w = w0 + (w1 - w0) * t
        return a0 + (a1 - a0) * t + ux * c[0] * w[0] + uz * c[1] * w[1]
    cs = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    for c in cs:
        for t0, t1 in zip(levels[::2], list(levels[2::2]) + ([levels[-1]] if len(levels) % 2 == 0 else [])):
            leg_bar(g, at(t0, c), at(t1, c), leg, col, uz)
    for i in range(4):
        p, q = cs[i], cs[(i + 1) % 4]
        out = ux * (p[0] + q[0]) + uz * (p[1] + q[1])
        f = "zZ"
        for k, (t0, t1) in enumerate(zip(levels, levels[1:])):
            beam(g, at(t1, p), at(t1, q), lace * 1.2, 0.02, col, "cloth", up=out, bevel=0, faces=f)
            if cross or k % 2 == 0:
                beam(g, at(t0, p) + out * 0.004, at(t1, q) + out * 0.004, lace, 0.016, col, "cloth", up=out, bevel=0, faces=f)
            if cross or k % 2:
                beam(g, at(t0, q) - out * 0.006, at(t1, p) - out * 0.006, lace, 0.016, col, "cloth", up=out, bevel=0, faces=f)
    return at


def red_lens(g, p, r, h, sides=10):
    """The glass of a red lamp: a band of light between red glass (all of it alight looks white in the sun)."""
    lathe(g, p, [(r * 0.9, 0.0), (r * 1.05, h * 0.36)], "red_bright", "cloth", sides=sides)
    lathe(g, p, [(r * 1.05, h * 0.36), (r, h * 0.62)], "glow_red", "glow", sides=sides)
    lathe(g, p, [(r, h * 0.62), (r * 0.72, h * 0.87), (0.0, h)], "red_bright", "cloth", sides=sides, crease=70)


def danger_plate(g, p, n, w=0.42, h=0.5, up=UP):
    """An enamelled plate, yellow with a black edge and a black stroke of lightning."""
    n = normalize(v3(n))
    with frame(g, p, np.cross(v3(up), n), n, up=up):
        qbox(g, (0, 0, 0.0), (w, h, 0.02), "black", "cloth")
        qbox(g, (0, 0, 0.012), (w * 0.88, h * 0.89, 0.008), "yellow", "cloth", "Z")
        bolt(g, 0, 0, h * 0.72, 0.012, 0.02, "black", "cloth")


@tessellation(0.08, 12)
def transformer():
    """A big oil transformer, 3.6 x 2.4 m and 4.2 m high: a ribbed tank on wheels and rails, radiators at both sides, the conservator on its
    brackets, three tall bushings of brown porcelain and three small white ones, valves, a control box, a plate; oil has run down it."""
    g = Geo()
    rng = random.Random(1911)
    T, DK = "enamel_grey", "enamel_dark"
    for z in (-0.55, 0.55):                                                               # sleepers, rails, wheels
        qbox(g, (0, 0.17, z), (3.5, 0.1, 0.08), "rust_dark", "cloth")
        qbox(g, (0, 0.24, z), (3.5, 0.05, 0.13), "steel", "metal", "xXYyzZ")
        qbox(g, (0, 0.11, z), (3.5, 0.03, 0.2), "rust_dark", "cloth", "xXYzZ")
        for x in (-0.95, 0.95):
            lathe(g, (x, 0.45, z), [(0.2, -0.09), (0.2, 0.02), (0.235, 0.03), (0.235, 0.06), (0.0, 0.06)], IRON, "cloth", sides=9, axis=(0, 0, 1 if z > 0 else -1), crease=30)
    for x in (-1.5, -0.5, 0.5, 1.5):
        bbox(g, (x, 0.05, 0), (0.24, 0.1, 1.7), "wood_tar", "cloth", 0.02, "xXYzZ")
    # tank with its frame, ribs and bolted lid
    X, Z, Y0, Y1 = 1.12, 0.62, 0.62, 2.62
    qbox(g, (0, 0.56, 0), (2.5, 0.14, 1.34), DK, "cloth")
    bbox(g, (0, (Y0 + Y1) / 2, 0), (2 * X, Y1 - Y0, 2 * Z), T, "cloth", 0.05, "xXzZ")
    for y, h, e in ((Y1, 0.05, 0.1), (Y1 + 0.055, 0.05, 0.1)):
        bbox(g, (0, y, 0), (2 * (X + e), h, 2 * (Z + e)), T if y == Y1 else DK, "cloth", 0.012, "xXzZyY")
    studs(g, [(x, Y1 + 0.08, s * (Z + 0.055)) for s in (-1, 1) for x in np.linspace(-1.05, 1.05, 11)], UP, 0.024)
    studs(g, [(s * (X + 0.055), Y1 + 0.08, z) for s in (-1, 1) for z in np.linspace(-0.45, 0.45, 5)], UP, 0.024)
    for s in (-1, 1):
        for y in (0.95, 2.3):
            qbox(g, (0, y, s * (Z + 0.03)), (2 * X, 0.08, 0.06), T, "cloth", ("Z" if s > 0 else "z") + "yY")
        for z in (-0.3, 0.3):
            qbox(g, (s * (X + 0.04), 1.62, z), (0.08, 1.9, 0.07), T, "cloth", ("X" if s > 0 else "x") + "zZ")
        for x in (-0.95, 0.95):                                                            # lifting lugs
            lathe(g, (x, Y1 + 0.2, s * 0.5), [(0.05, -0.02), (0.1, -0.02), (0.1, 0.02), (0.05, 0.02), (0.05, -0.02)], DK, "cloth", sides=6, axis=(1, 0, 0), crease=30)
    # radiators: fins between two headers, on stubs with valves
    for s in (-1, 1):
        z0, z1 = Z + 0.16, 1.17
        for gx in (-0.56, 0.56):
            for y in (0.92, 2.36):
                rod(g, (gx, y, s * Z), (gx, y, s * (z1 - 0.03)), 0.055, DK, "cloth", sides=8, caps=True)
            for k in range(8):
                x = gx - 0.42 + k * 0.12
                i = here(g, "cloth")
                qbox(g, (x, 1.64, s * (z0 + z1) / 2), (0.05, 1.68, z1 - z0), T, "cloth")
                worn(g, "cloth", i, rng.uniform(0.8, 0.95))
            tap(g, (gx + 0.5, 2.36, s * 0.86), (1, 0, 0), 0.09)
            rod(g, (gx, 2.36, s * 0.86), (gx + 0.5, 2.36, s * 0.86), 0.016, "steel", "metal", sides=5)
            snow_ridge(g, (gx - 0.44, 2.48, s * (z0 + z1) / 2), (gx + 0.44, 2.48, s * (z0 + z1) / 2), 0.4, 0.13, rng, 0.03, 0.45)
    # the conservator on its brackets, gauge, breather, pipe to the lid
    cx, cy = -1.32, 3.32
    for z in (-0.5, 0.5):
        beam(g, (-0.95, Y1 + 0.06, z), (cx, cy - 0.3, z), 0.08, 0.08, DK, "cloth", up=(0, 0, 1), bevel=0)
        beam(g, (-1.17, 1.6, z), (cx, cy - 0.3, z), 0.08, 0.08, DK, "cloth", up=(0, 0, 1), bevel=0)
        lathe(g, (cx, cy, z), [(0.3, -0.03), (0.325, -0.03), (0.325, 0.03), (0.3, 0.03)], IRON, "cloth", sides=12, axis=(0, 0, 1), crease=30)
    lathe(g, (cx, cy, 0), [(0.0, -1.02), (0.18, -0.99), (0.3, -0.86), (0.3, 0.86), (0.18, 0.99), (0.0, 1.02)], T, "cloth", sides=16, axis=(0, 0, 1), crease=40)
    lathe(g, (cx, cy, 0.99), [(0.13, 0.0), (0.13, 0.06), (0.1, 0.07), (0.0, 0.065)], "bronze", "metal", sides=12, axis=(0, 0, 1), crease=40, colors=["bronze", "bronze", "white"])
    beam(g, (cx, cy, 1.063), (cx + 0.05, cy + 0.075, 1.063), 0.014, 0.004, "black", "cloth", up=(0, 0, 1), bevel=0)
    curve_tube(g, [(cx + 0.02, cy - 0.28, 0.0), (cx + 0.05, cy - 0.45, 0), (cx + 0.3, cy - 0.5, 0), (-0.7, 2.95, 0), (-0.62, Y1 + 0.08, 0)], 0.045, DK, "cloth", sides=8)
    curve_tube(g, [(cx, cy + 0.25, -0.7), (cx - 0.02, cy + 0.42, -0.7), (cx - 0.3, cy + 0.4, -0.7), (cx - 0.38, cy, -0.7), (cx - 0.38, 1.9, -0.7)], 0.022, DK, "cloth", sides=6)
    lathe(g, (cx - 0.38, 1.6, -0.7), [(0.0, 0.0), (0.06, 0.02), (0.07, 0.08), (0.07, 0.26), (0.03, 0.32)], "bronze", "metal", sides=8)
    snow_ridge(g, (cx, cy + 0.27, -0.9), (cx, cy + 0.27, 0.86), 0.36, 0.17, rng, 0.03, 0.45)
    # bushings: tall brown ones on turrets, small white ones behind
    for k, x in enumerate((-0.55, 0.2, 0.95)):
        lathe(g, (x, Y1 + 0.08, 0.14), [(0.23, 0.0), (0.23, 0.04), (0.18, 0.05), (0.18, 0.2), (0.21, 0.21), (0.21, 0.25), (0.08, 0.26)], DK, "cloth", sides=10, crease=30)
        d = normalize(v3((k - 1) * 0.12, 1, 0.05))
        p = v3(x, Y1 + 0.32, 0.14)
        porcelain(g, p, d, 1.1, 0.155, 7, "insulator", 0.55, 9, taper=0.3)
        rod(g, p + d * 1.09, p + d * 1.25, 0.022, "copper", "metal", sides=6, caps=True)
        g.sphere(p + d * 1.2, 0.05, "copper", 0, "metal", rings=3, segs=6)
        porcelain(g, (x, Y1 + 0.08, -0.4), (0, 1, 0), 0.36, 0.075, 3, "insulator_white", 0.55, 7, fine=False)
        rod(g, (x, Y1 + 0.42, -0.4), (x, Y1 + 0.52, -0.4), 0.014, "copper", "metal", sides=5, caps=True)
    # control box, thermometer, plate, drain cock
    bbox(g, (1.45, 1.35, -0.18), (0.42, 0.85, 0.6), DK, "cloth", 0.03)
    bbox(g, (1.47, 1.8, -0.18), (0.52, 0.05, 0.7), DK, "cloth", 0.015)
    qbox(g, (1.662, 1.35, -0.18), (0.012, 0.74, 0.5), T, "cloth", "XyYzZ")
    qbox(g, (1.68, 1.38, 0.02), (0.03, 0.12, 0.03), "steel", "metal", "XyYzZ")
    danger_plate(g, (1.672, 1.52, -0.2), (1, 0, 0), 0.24, 0.28)
    for k in range(3):
        rod(g, (1.32 + 0.12 * k, 0.94, -0.18), (1.32 + 0.12 * k, 0.1, -0.18), 0.026, IRON, "cloth", sides=6)
    snow_bed(g, rect(1.23, 1.71, -0.5, 0.14), 1.825, 0.14, rng, 0.03, 0.4, 0.12)
    qbox(g, (0.0, 1.62, Z + 0.012), (0.34, 0.24, 0.02), "bronze", "metal", "xXyYZ")
    for k in range(4):
        qbox(g, (0.0, 1.7 - 0.05 * k, Z + 0.025), (0.26 - 0.04 * (k % 2), 0.014, 0.002), "black", "cloth", "Z")
    rod(g, (-1.12, 0.78, 0.35), (-1.42, 0.78, 0.35), 0.045, "bronze", "metal", sides=8, caps=True)
    tap(g, (-1.3, 0.98, 0.35), (0, 1, 0), 0.1)
    rod(g, (-1.3, 0.78, 0.35), (-1.3, 0.98, 0.35), 0.016, "steel", "metal", sides=5)
    # oil
    OIL = (24, 20, 15)
    for x, y, z, r, n, w, L in ((-0.98, Y1 - 0.03, Z + 0.006, (1, 0, 0), (0, 0, 1), 0.16, 1.5), (0.03, Y1 - 0.03, Z + 0.006, (1, 0, 0), (0, 0, 1), 0.12, 0.8), (0.94, Y1 - 0.03, Z + 0.006, (1, 0, 0), (0, 0, 1), 0.2, 1.8),
                                (-0.1, Y1 - 0.03, -Z - 0.006, (-1, 0, 0), (0, 0, -1), 0.22, 1.7), (-X - 0.006, Y1 - 0.03, 0.1, (0, 0, 1), (-1, 0, 0), 0.24, 1.9), (X + 0.006, Y1 - 0.03, 0.47, (0, 0, -1), (1, 0, 0), 0.14, 1.4)):
        S.soft_streak(g, (x, y, z), r, n, w, L, T, 0.85, target=OIL, lift=0.006, around=0.9)
    for z, w in ((-0.3, 0.2), (0.35, 0.26)):
        S.soft_streak(g, (cx + 0.302, cy - 0.02, z), (0, 0, -1), (1, -0.1, 0), w, 0.22, T, 0.6, target=OIL, lift=0.004, around=0.9)
    store("transformer", g, ((0, 1.6, 0), (3.6, 3.2, 2.4)), voxel=0.05, reach=1.1, floor=0.4, strength=0.95, mottle=0.12)


@tessellation(0.06, 12)
def switch_gantry():
    """A portal of the switchyard: two lattice legs 14 m apart, a lattice beam 9 m up, three strings of insulators with a bus bar each (they run
    along z; the empty nodes wire_0 .. wire_2 are their middles), an earthing switch with its rod on the right leg."""
    g = Geo()
    rng = random.Random(1912)
    A, X, H9 = "steel_ship", 7.0, 9.0
    for s in (-1, 1):
        bbox(g, (s * X, 0.14, 0), (1.15, 0.28, 1.15), C, "stone", 0.05, "xXzZY")
        snow_bed(g, rect(s * X - 0.52, s * X + 0.52, -0.52, 0.52, 0.1), 0.28, 0.16, rng, 0.03, 0.6, 0.2)
        mast(g, (s * X, 0.26, 0), (s * X, H9 - 0.05, 0), (0.86, 0.86), (0.6, 0.6), [0, 0.13, 0.26, 0.39, 0.52, 0.65, 0.78, 0.91, 1.0], A, 0.09, 0.065, cross=False)
        for dx in (-1, 1):
            for dz in (-1, 1):
                bbox(g, (s * X + dx * 0.41, 0.31, dz * 0.41), (0.24, 0.06, 0.24), IRON, "cloth", 0.012, "xXzZY")
        snow_bed(g, rect(s * X - 0.36, s * X + 0.36, -0.36, 0.36, 0.08), H9 - 0.01, 0.2, rng, 0.04, 0.6, 0.15)
        beam(g, (s * (X - 0.36), 6.9, 0), (s * (X - 1.5), 8.2, 0), 0.09, 0.09, A, "cloth", up=(0, 0, 1), bevel=0)
    mast(g, (-X + 0.3, 8.6, 0), (X - 0.3, 8.6, 0), (0.62, 0.56), (0.62, 0.56), [k / 14 for k in range(15)], A, 0.08, 0.055, cross=False)
    for z in (-0.28, 0.28):
        snow_ridge(g, (-X + 0.6, 8.95, z), (X - 0.6, 8.95, z), 0.1, 0.08, rng, 0.025, 1.6)
    hang = []
    for k, x in enumerate((-4.0, 0.0, 4.0)):
        qbox(g, (x, 8.26, 0), (0.16, 0.06, 0.7), IRON, "cloth")
        q = chain_insulator(g, (x, 8.24, 0), 1.6, 0.16, 7)
        for s in (-1, 1):                                                                       # the bus bar, its end caps
            rod(g, (x, q[1] - 0.05, 0), (x, q[1] - 0.05, s * 1.7), 0.045, "copper", "metal", sides=8, caps=True)
            lathe(g, (x, q[1] - 0.05, s * 1.68), [(0.045, 0.0), (0.08, 0.02), (0.075, 0.1), (0.0, 0.15)], "copper", "metal", sides=7, axis=(0, 0, s))
        snow_ridge(g, (x, q[1] - 0.012, -1.6), (x, q[1] - 0.012, 1.6), 0.07, 0.05, rng, 0.01, 1.2)
        hang.append((f"wire_{k}", None, (x, q[1] - 0.05, 0.0), []))
    # the earthing switch: post insulator, blade, a rod down to the hand lever
    x = X - 0.42
    qbox(g, (x - 0.35, 5.0, 0), (0.95, 0.1, 0.24), IRON, "cloth")
    porcelain(g, (x - 0.62, 5.05, 0), (0, 1, 0), 0.62, 0.11, 5, "insulator", 0.55, 8)
    beam(g, (x - 0.62, 5.7, 0), (x - 0.62, 5.78, 0), 0.16, 0.1, "copper", "metal", up=(0, 0, 1), bevel=0)
    beam(g, (x - 0.12, 5.1, 0), (x - 0.02, 6.2, 0), 0.035, 0.07, "copper", "metal", up=(0, 0, 1), bevel=0)
    curve_tube(g, [(x - 0.62, 5.78, 0), (x - 0.9, 6.0, 0), (4.4, 6.35, 0.0), (4.03, 6.52, 0.0)], 0.02, "copper", "metal", sides=5)
    rod(g, (x - 0.1, 5.05, 0.12), (x - 0.1, 1.2, 0.12), 0.024, "steel", "metal", sides=6)
    bbox(g, (x - 0.1, 1.15, 0.12), (0.26, 0.34, 0.22), "enamel_grey", "cloth", 0.025)
    beam(g, (x - 0.24, 1.15, 0.2), (x - 0.5, 1.5, 0.2), 0.03, 0.05, IRON, "cloth", up=(0, 0, 1), bevel=0)
    rod(g, (x - 0.5, 1.48, 0.12), (x - 0.5, 1.48, 0.3), 0.025, "red", "cloth", sides=6, caps=True)
    for s in (-1, 1):
        danger_plate(g, (s * X, 2.0, 0.44), (0, 0, 1), 0.4, 0.48)
    store("switch_gantry", g, ((-X, 1.5, 0), (0.9, 3.0, 0.9)), ((X, 1.5, 0), (0.9, 3.0, 0.9)), more=hang, voxel=0.09, reach=1.0, floor=0.5, strength=0.8, mottle=0.1)


@tessellation(0.08, 12)
def pylon():
    """A pylon of the high-voltage line, 26 m: a lattice of four legs that draws in to a waist, three pairs of arms with six strings of insulators; the
    empty nodes wire_0 .. wire_5 are where the wires hang (left and right, from the lowest arm up). The line runs along z."""
    g = Geo()
    rng = random.Random(1913)
    A = "steel_ship"
    for sx in (-1, 1):
        for sz in (-1, 1):
            bbox(g, (sx * 2.2, 0.32, sz * 2.2), (0.72, 0.64, 0.72), C, "stone", 0.05, "xXzZY")
            snow_bed(g, rect(sx * 2.2 - 0.33, sx * 2.2 + 0.33, sz * 2.2 - 0.33, sz * 2.2 + 0.33, 0.08), 0.64, 0.2, rng, 0.04, 0.5, 0.18)
    y1, y2 = 15.6, 24.6
    mast(g, (0, 0.6, 0), (0, y1, 0), (4.4, 4.4), (1.5, 1.5), [0, 0.27, 0.5, 0.7, 0.86, 1.0], A, 0.17, 0.1)
    mast(g, (0, y1, 0), (0, y2, 0), (1.5, 1.5), (0.8, 0.8), [k / 7 for k in range(8)], A, 0.12, 0.07)
    for c in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        leg_bar(g, (c[0] * 0.4, y2, c[1] * 0.4), (0, 26.0, 0), stout(0.08), A)
    lathe(g, (0, 25.9, 0), [(0.05, 0.0), (0.07, 0.1), (0.03, 0.18), (0.0, 0.5)], IRON, "cloth", sides=6)
    ends = []
    for y, L in ((16.4, 4.3), (19.6, 3.6), (22.8, 2.9)):
        w = 0.75 - 0.35 * (y - y1) / (y2 - y1)
        for s in (-1, 1):
            tip = v3(s * L, y + 0.12, 0)
            for z in (-1, 1):
                a, b = v3(s * w, y, z * w), v3(s * w * 0.96, y + 1.25, z * w * 0.96)
                leg_bar(g, a, tip, stout(0.09), A, UP)
                leg_bar(g, b, tip, stout(0.08), A, UP)
                for t0, t1 in ((0.0, 0.3), (0.3, 0.6)):                                            # lacing of the arm's sides
                    p0, p1 = a + (tip - a) * t1, b + (tip - b) * t0
                    beam(g, p0, p1, stout(0.055), 0.02, A, "cloth", up=(0, 0, 1), bevel=0, faces="zZ")
                    beam(g, p0, b + (tip - b) * t1, stout(0.055), 0.02, A, "cloth", up=(0, 0, 1), bevel=0, faces="zZ")
            for t in (0.3, 0.6):
                p = v3(s * (w + (L - w) * t), y + 0.12 * t, w * (1 - t))
                beam(g, p, p * v3(1, 1, -1), stout(0.05), stout(0.05), A, "cloth", up=UP, bevel=0, faces="xXzZ")
            bbox(g, tip, (0.22, 0.2, 0.16), IRON, "cloth", 0.02)
            ends.append(chain_insulator(g, tip - v3(0, 0.08, 0), 1.55, 0.17, 6, sides=7))
    for k in range(22):                                                                          # climbing irons up one leg
        t = (2.6 + 0.62 * k - 0.6) / (y1 - 0.6)
        h = 2.2 + (0.75 - 2.2) * t
        p = v3(h, 0.6 + (y1 - 0.6) * t, h)
        rod(g, p, p + v3(0.26, 0.02, 0.0) if k % 2 else p + v3(0.0, 0.02, 0.26), 0.02, IRON, "cloth", sides=4, caps=False)
    danger_plate(g, (0, 2.85, 2.03), normalize(v3(0, 0.1, 1)), 0.62, 0.74, up=normalize(v3(0, 1, -0.1)))
    beam(g, (-1.95, 2.85, 1.99), (1.95, 2.85, 1.99), 0.08, 0.05, A, "cloth", up=UP, bevel=0)
    danger_plate(g, (0, 2.85, -2.03), normalize(v3(0, 0.1, -1)), 0.62, 0.74, up=normalize(v3(0, 1, 0.1)))
    beam(g, (-1.95, 2.85, -1.99), (1.95, 2.85, -1.99), 0.08, 0.05, A, "cloth", up=UP, bevel=0)
    store("pylon", g, *[((sx * 2.2, 1.2, sz * 2.2), (0.7, 2.4, 0.7)) for sx in (-1, 1) for sz in (-1, 1)],
          more=[(f"wire_{k}", None, p - v3(0, 0.05, 0), []) for k, p in enumerate(ends)], voxel=0.14, reach=1.2, floor=0.55, strength=0.7, mottle=0.1)


def electric_fence():
    """Eight metres of the camp's electric fence: concrete posts every 4 m that curve over (+z) at the top, nine wires on white insulators, a yellow
    plate with a stroke of lightning, a red lamp on the middle post. The posts at both ends are halves: with the next piece they make one."""
    g = Geo()
    rng = random.Random(1914)
    line = [(0.0, 0.0), (0.0, 1.98), (0.05, 2.26), (0.22, 2.5), (0.52, 2.66)]                      # (z, y) up the middle of a post
    wires = [(0.09, y) for y in (0.22, 0.5, 0.78, 1.06, 1.34, 1.62, 1.9)]
    with polygonal():
        for x0, x1 in ((-4.0, -3.89), (-0.11, 0.11), (3.89, 4.0)):
            i = here(g, "stone")
            rows = []
            for k, (z, y) in enumerate(line):
                a, b = line[max(k - 1, 0)], line[min(k + 1, len(line) - 1)]
                d = normalize(v3(0, b[1] - a[1], b[0] - a[0]))
                n = v3(0, d[2], -d[1]) * (0.1, 0.09, 0.08, 0.07, 0.055)[k]                        # towards the back
                e = 0.0 if x1 - x0 < 0.15 else 0.008 * k
                c = v3(0, y, z)
                rows.append([c + n + v3(x0 + e, 0, 0), c + n + v3(x1 - e, 0, 0), c - n + v3(x1 - e, 0, 0), c - n + v3(x0 + e, 0, 0)])
            loft(g, rows, C, "stone", smooth=True, crease=30, cap1=True)
            dye(g, "stone", i, (0.94, 0.96, 0.98))
            qbox(g, ((x0 + x1) / 2, 0.05, 0), (x1 - x0 + (0.14 if x1 - x0 > 0.15 else 0.0), 0.1, 0.36), DARK, "stone", "xXzZY")
            xm = (x0 + x1) / 2
            for z, y, d in [(z, y, v3(0, 0, 1)) for z, y in wires] + [(0.2, 2.27, v3(0, -0.5, 0.86)), (0.44, 2.5, v3(0, -0.9, 0.44))]:
                lathe(g, (xm, y, z), [(0.02, 0.0), (0.045, 0.03), (0.045, 0.07), (0.0, 0.095)], "insulator_white", GLAZE, sides=5, axis=d, crease=50)
            snow_ridge(g, (xm, 2.5 + 0.075, 0.2), (xm, 2.66 + 0.055, 0.5), (x1 - x0) * 0.9, 0.09, rng, 0.02, 0.3)
        for k, (z, y) in enumerate([(z + 0.055, y) for z, y in wires] + [(0.26, 2.2), (0.47, 2.43)]):       # the wires, a little slack
            for x in (-4.0, 0.0):
                m = v3(x + 2.0, y - 0.03 - 0.008 * (k % 3), z)
                for a, b in ((v3(x, y, z), m), (m, v3(x + 4.0, y, z))):
                    g.tube(a, b, 0.008, 0.008, "steel", 0, "metal", sides=3, caps=False, smooth=False)
    for s in (-1, 1):
        danger_plate(g, (2.0, 1.36, 0.145 + s * 0.014), (0, 0, s), 0.42, 0.5)
    with polygonal():
        qbox(g, (0, 2.12, -0.15), (0.05, 0.03, 0.16), IRON, "cloth")
        lathe(g, (0, 2.135, -0.2), [(0.065, 0.0), (0.065, 0.04), (0.05, 0.05)], IRON, "cloth", sides=8, crease=30)
        red_lens(g, (0, 2.185, -0.2), 0.052, 0.14, 8)
        snow_cap(g, (0, 2.31, -0.2), 0.045, 0.05, rng, 6)
    store("electric_fence", g, ((0, 1.35, 0.03), (8.0, 2.7, 0.25)), voxel=0.05, reach=0.6, floor=0.55, strength=0.7, mottle=0.0)


# ---------------------------------------------------------------------------
# small things
# ---------------------------------------------------------------------------

def cart_wheel(g, c, axis, r, w, spokes=6, col="iron", mat="metal"):
    """A cast wheel with a flat tyre, a flange-like rim, spokes and a hub."""
    c, a = v3(c), normalize(v3(axis))
    lathe(g, c, [(r * 0.8, -w * 0.4), (r, -w / 2), (r, w / 2), (r * 0.8, w * 0.4), (r * 0.8, -w * 0.4)], col, mat, sides=16, axis=a, crease=30)
    lathe(g, c, [(0.0, -w * 0.85), (r * 0.2, -w * 0.75), (r * 0.24, 0.0), (r * 0.2, w * 0.75), (0.0, w * 0.85)], col, mat, sides=10, axis=a, crease=40)
    u = normalize(np.cross(a, UP if abs(a[1]) < 0.9 else (1, 0, 0)))
    v = np.cross(a, u)
    for k in range(spokes):
        t = 2 * math.pi * (k + 0.25) / spokes
        d = u * math.cos(t) + v * math.sin(t)
        beam(g, c + d * r * 0.15, c + d * r * 0.86, r * 0.17, w * 0.4, col, mat, up=a, bevel=0, faces="xXzZ")


def drum(g, c, r, h, col="barrel_red", band=None, rng=None):
    """A steel drum with rolled hoops, a lid with its bung."""
    i = here(g, "metal")
    q = r * 0.965
    lathe(g, c, [(r * 0.98, 0.0), (r, 0.03), (q, 0.05), (q, h * 0.3), (r, h * 0.325), (q, h * 0.35), (q, h * 0.65), (r, h * 0.675), (q, h * 0.7), (q, h - 0.05), (r, h - 0.02), (r * 0.97, h), (r * 0.92, h - 0.02), (0.0, h - 0.02)],
          col, "metal", sides=16, crease=40, colors=[col] * 5 + [band or col] + [col] * 7)
    if rng:
        worn(g, "metal", i, rng.uniform(0.8, 1.0), rng.uniform(0.0, 0.25))
    lathe(g, v3(c) + v3(r * 0.55, h - 0.02, 0), [(0.045, 0.0), (0.045, 0.02), (0.0, 0.024)], IRON, "metal", sides=8, crease=30)


def dynamite(g, p, d, L, r, n, up=(0, 1, 0)):
    """A bundle of n sticks lying side by side in two layers along d, tied in the middle, a fuse in every end."""
    p, d = v3(p), normalize(v3(d))
    s = normalize(np.cross(d, up))
    u = np.cross(s, d)
    low = (n + 1) // 2
    for k in range(n):
        o = s * ((k - (low - 1) / 2) * 2 * r) + u * r if k < low else s * ((k - low - (n - low - 1) / 2) * 2 * r) + u * r * 2.75
        with polygonal():
            g.tube(p + o - d * L / 2, p + o + d * L / 2, r * 0.97, r * 0.97, "red_dark" if k % 3 else "rust", 0, "cloth", sides=8, smooth=True)
    for t in (-0.22, 0.22):
        w, h = low * r + 0.006, r * 3.85
        c = p + d * L * t
        for a, b, n_ in (((-w, 0), (-w * 0.8, h), -s), ((-w * 0.8, h), (w * 0.8, h), u), ((w * 0.8, h), (w, 0), s)):
            q = [c + s * a[0] + u * a[1] - d * 0.014, c + s * b[0] + u * b[1] - d * 0.014, c + s * b[0] + u * b[1] + d * 0.014, c + s * a[0] + u * a[1] + d * 0.014]
            oriented(g, q, n_, "black", "cloth")


@tessellation(0.07, 16)
def charge_trolley():
    """The charge for the dam on a works trolley, pushed by hand towards +z: four roped drums, boxes with sticks of dynamite, a clockwork fuse with
    bells and a dial, its wires, a battery and a red lamp."""
    g = Geo()
    rng = random.Random(1916)
    F = STEEL
    YD = 0.5                                                                                      # top of the deck
    for s in (-1, 1):
        beam(g, (s * 0.42, YD - 0.13, -0.98), (s * 0.42, YD - 0.13, 1.2), 0.07, 0.12, F, "cloth", up=UP, bevel=0.012)
        for z in (-0.62, 0.84):
            cart_wheel(g, (s * 0.55, 0.21, z), (1, 0, 0), 0.21, 0.08)
            bbox(g, (s * 0.42, 0.27, z), (0.09, 0.2, 0.16), F, "cloth", 0.015)
    for z in (-0.62, 0.84):
        rod(g, (-0.62, 0.21, z), (0.62, 0.21, z), 0.026, "steel", "metal", sides=8, caps=True)
    for z in (-0.96, 1.18):
        beam(g, (-0.6, YD - 0.12, z), (0.6, YD - 0.12, z), 0.07, 0.14, F, "cloth", up=UP, bevel=0.012)
    n = 9
    for k in range(n):
        z = -0.88 + 1.98 * k / (n - 1)
        i, e = here(g, "cloth"), rng.uniform(-0.015, 0.015)
        plank(g, (-0.62 + e, YD - 0.022, z), (0.62 + e, YD - 0.022, z), 0.235, 0.045, "wood_deck_x", up=UP)
        worn(g, "cloth", i, rng.uniform(0.62, 1.0))
        studs(g, [(s * 0.42, YD, z) for s in (-1, 1)], UP, 0.016)
    for s in (-1, 1):                                                                               # stakes and a rail at the front and the sides
        for z in (0.0, 1.16):
            beam(g, (s * 0.6, YD - 0.1, z), (s * 0.6, YD + 0.42, z), 0.04, 0.05, F, "cloth", up=(0, 0, 1), bevel=0)
        beam(g, (s * 0.6, YD + 0.36, -0.02), (s * 0.6, YD + 0.36, 1.2), 0.03, 0.05, F, "cloth", up=UP, bevel=0)
    beam(g, (-0.62, YD + 0.36, 1.18), (0.62, YD + 0.36, 1.18), 0.03, 0.05, F, "cloth", up=UP, bevel=0)
    # the push bar, the brake
    for s in (-1, 1):
        curve_tube(g, [(s * 0.46, YD - 0.12, -0.92), (s * 0.46, YD + 0.1, -1.0), (s * 0.45, YD + 0.42, -1.1), (s * 0.43, YD + 0.55, -1.17)], 0.024, F, "cloth", sides=7, max_turn=25)
    rod(g, (-0.5, YD + 0.555, -1.17), (0.5, YD + 0.555, -1.17), 0.024, F, "cloth", sides=8, caps=True)
    for s in (-1, 1):
        rod(g, (s * 0.1, YD + 0.555, -1.17), (s * 0.38, YD + 0.555, -1.17), 0.032, "wood_dark", "cloth", sides=8, caps=True)
    beam(g, (0.66, 0.24, -0.35), (0.68, 0.78, -0.62), 0.03, 0.05, IRON, "cloth", up=(1, 0, 0), bevel=0)
    rod(g, (0.68, 0.76, -0.61), (0.685, 0.9, -0.68), 0.022, "red", "cloth", sides=7, caps=True)
    bbox(g, (0.62, 0.24, -0.34), (0.08, 0.16, 0.1), "wood_tar", "cloth", 0.015)
    # four drums, roped together
    R, H_ = 0.262, 0.66
    at = [(-0.275, 0.35), (0.28, 0.33), (-0.28, 0.885), (0.275, 0.89)]
    for k, (x, z) in enumerate(at):
        drum(g, (x, YD, z), R, H_, "barrel_red", rng=rng)
        q = 0.0 if x > 0 else math.pi                                                                    # a yellow diamond with a black flash
        for a in (q, math.pi / 2 if z > 0.6 else None):
            if a is None:
                continue
            u, t = v3(math.cos(a), 0, math.sin(a)), v3(-math.sin(a), 0, math.cos(a))
            c = v3(x, YD + H_ * 0.5, z) + u * (R * 0.965 + 0.008)
            with frame(g, c, np.cross(UP, u), u):
                oriented(g, [(-0.11, 0, 0), (0, -0.11, 0.0), (0.11, 0, 0), (0, 0.11, 0)], (0, 0, 1), "yellow", "cloth")
                bolt(g, 0, 0, 0.13, 0.0, 0.004, "black", "cloth")
    for y, o in ((YD + 0.13, 0.012), (YD + 0.52, 0.012)):
        pts = []
        for x, z, a0 in ((0.28, 0.33, -90), (0.275, 0.89, 0), (-0.28, 0.885, 90), (-0.275, 0.35, 180)):
            for k in range(4):
                a = math.radians(a0 + 30 * k)
                pts.append((x + (R + o) * math.cos(a), y + 0.012 * math.sin(k * 2.1 + x * 9), z + (R + o) * math.sin(a)))
        curve_tube(g, pts + [pts[0]], 0.014, "rope", "cloth", sides=5, smooth=False, caps=False)
    for a, b in (((-0.275, 0.35), (0.275, 0.89)), ((0.28, 0.33), (-0.28, 0.885))):                             # crossed over the lids
        a, b = v3(a[0], 0, a[1]), v3(b[0], 0, b[1])
        d = normalize(b - a)
        e = d * (R + 0.011)
        line = [a - e + v3(0, YD + 0.5, 0), a - e + v3(0, YD + H_ + 0.005, 0), (a + b) / 2 + v3(0, YD + H_ + 0.02, 0), b + e + v3(0, YD + H_ + 0.005, 0), b + e + v3(0, YD + 0.5, 0)]
        curve_tube(g, line, 0.014, "rope", "cloth", sides=5, smooth=False, caps=False)
    torus(g, (0, YD + H_ + 0.035, 0.61), UP, 0.035, 0.016, "rope", "cloth", seg=8, sides=4)
    # the boxes behind them; the upper one is open
    S.crate_box(g, (0.0, YD, -0.44), (1.08, 0.36, 0.56), "wood_new", 0.0, rng)
    for x in (-0.32, 0.32):
        with frame(g, (x, YD + 0.18, -0.728), (-1, 0, 0), (0, 0, -1)):
            oriented(g, [(-0.11, 0, 0), (0, -0.11, 0), (0.11, 0, 0), (0, 0.11, 0)], (0, 0, 1), "yellow", "cloth")
            bolt(g, 0, 0, 0.13, 0.0, 0.004, "black", "cloth")
    top = YD + 0.36
    c, w, d, h = v3(-0.27, top, -0.44), 0.46, 0.42, 0.2                                                    # an open box with dynamite in straw
    for s in (-1, 1):
        qbox(g, c + v3(s * (w / 2 - 0.012), h / 2, 0), (0.024, h, d), "wood_new_x", "cloth")
        qbox(g, c + v3(0, h / 2, s * (d / 2 - 0.012)), (w - 0.04, h, 0.024), "wood_new_x", "cloth")
    qbox(g, c + v3(0, 0.07, 0), (w - 0.04, 0.02, d - 0.04), "straw", "cloth", "Y")
    dynamite(g, c + v3(-0.02, 0.075, -0.07), (1, 0, 0.06), 0.36, 0.021, 6)
    dynamite(g, c + v3(0.01, 0.075, 0.1), (1, 0, -0.05), 0.36, 0.021, 5)
    # the fuse: a clock in a brass case with two bells on a wooden base, leaning back towards whoever pushes
    b = v3(0.27, top, -0.5)
    bbox(g, b + v3(0, 0.035, 0), (0.44, 0.07, 0.36), "wood_dark_x", "cloth", 0.012)
    n = normalize(v3(0, 0.34, -1))
    m = b + v3(0.05, 0.255, -0.02)
    lathe(g, m, [(0.0, -0.1), (0.13, -0.1), (0.15, -0.085), (0.15, 0.05), (0.165, 0.055), (0.165, 0.075), (0.14, 0.08)], "brass_shell", "metal", sides=18, axis=n, crease=40)
    lathe(g, m + n * 0.066, [(0.142, 0.0), (0.0, 0.0)], "white", "cloth", sides=18, axis=n)
    ex, ey = normalize(np.cross(UP, n)), normalize(np.cross(n, normalize(np.cross(UP, n))))
    with frame(g, m + n * 0.068, ex, n, up=ey):
        for k in range(12):
            a = math.pi * k / 6
            L, t = (0.034, 0.009) if k % 3 == 0 else (0.02, 0.006)
            qbox(g, (math.sin(a) * (0.128 - L / 2), math.cos(a) * (0.128 - L / 2), 0.002), (t, L, 0.002), "black", "cloth", "Z", rot=P.rot_y_z(a))
        for a, L, t, c_ in ((-0.75, 0.066, 0.013, "black"), (0.1, 0.1, 0.009, "black"), (0.52, 0.112, 0.005, "red")):
            qbox(g, (math.sin(a) * L / 2, math.cos(a) * L / 2, 0.005), (t, L, 0.002), c_, "cloth", "Z", rot=P.rot_y_z(a))
        lathe(g, (0, 0, 0), [(0.012, 0.0), (0.012, 0.012), (0.0, 0.014)], "brass_shell", "metal", sides=8, axis=(0, 0, 1))
    for s in (-1, 1):                                                                                      # bells, feet, the hammer between them
        q = m + ey * 0.165 + ex * s * 0.075 - n * 0.02
        dd = normalize(ey + ex * s * 0.45)
        lathe(g, q, [(0.056, 0.0), (0.052, 0.022), (0.03, 0.042), (0.0, 0.05)], "brass_shell", "metal", sides=12, axis=dd, crease=60)
        lathe(g, q, [(0.054, 0.002), (0.0, 0.03)], IRON, "metal", sides=12, axis=dd)
        rod(g, m - ey * 0.13 + ex * s * 0.09, m - ey * 0.21 + ex * s * 0.12 - n * 0.03, 0.014, "brass_shell", "metal", sides=6, caps=True)
    rod(g, m + ey * 0.15 - n * 0.02, m + ey * 0.225 - n * 0.02, 0.006, IRON, "metal", sides=4)
    g.sphere(m + ey * 0.23 - n * 0.02, 0.017, IRON, 0, "metal", rings=3, segs=6)
    # battery and lamp
    k = b + v3(-0.14, 0.07, 0.07)
    bbox(g, k + v3(0, 0.08, 0), (0.12, 0.16, 0.16), "black", "cloth", 0.012)
    for s in (-1, 1):
        lathe(g, k + v3(0, 0.16, s * 0.045), [(0.016, 0.0), (0.016, 0.025), (0.0, 0.028)], "brass_shell", "metal", sides=8)
    lp = b + v3(0.165, 0.07, 0.12)
    rod(g, lp, lp + v3(0, 0.38, 0), 0.016, IRON, "cloth", sides=6)
    lathe(g, lp + v3(0, 0.38, 0), [(0.0, 0.0), (0.05, 0.0), (0.055, 0.02), (0.045, 0.03)], IRON, "cloth", sides=10, crease=30)
    red_lens(g, lp + v3(0, 0.41, 0), 0.046, 0.105)
    for a in range(3):
        t = 2 * math.pi * a / 3
        curve_tube(g, [lp + v3(math.cos(t) * r, 0.38 + y, math.sin(t) * r) for r, y in ((0.052, 0.02), (0.062, 0.08), (0.042, 0.145), (0.0, 0.16))], 0.005, IRON, "cloth", sides=3, smooth=False, caps=False)
    # wires from the clock over the battery to every drum and into the dynamite
    src = k + v3(0, 0.185, 0.045)
    for j, (x, z) in enumerate(at):
        e = v3(x + R * 0.55, YD + H_ + 0.0, z)
        col = ("red", "black", "enamel_yellow", "black")[j]
        mid = (src + e) / 2 + v3(0.05 * (j - 1.5), 0.1 + 0.03 * j, 0)
        curve_tube(g, [src, src + v3(0, 0.05, 0.03), mid, e + v3(-0.02, 0.09, -0.02), e], 0.0085, col, "cloth", sides=4, smooth=True, max_turn=22, caps=False)
        lathe(g, e - v3(0, 0.005, 0), [(0.022, 0.0), (0.022, 0.03), (0.008, 0.05)], "brass_shell", "metal", sides=7)
    curve_tube(g, [k + v3(0, 0.185, -0.045), k + v3(-0.03, 0.24, -0.05), c + v3(0.16, 0.24, -0.04), c + v3(0.1, 0.14, -0.05)], 0.0085, "red", "cloth", sides=4, max_turn=22, caps=False)
    curve_tube(g, [k + v3(0.0, 0.185, -0.045), k + v3(0.06, 0.24, -0.1), m + ex * -0.12 + v3(0, 0.02, 0.06), m - n * 0.09], 0.0085, "black", "cloth", sides=4, max_turn=22, caps=False)
    store("charge_trolley", g, ((0, 0.72, 0.0), (1.3, 1.44, 2.4)), voxel=0.03, reach=0.6, floor=0.4, strength=0.95, mottle=0.08)


@tessellation(0.06, 20)
def sluice_wheel():
    """The hand gear of a sluice: a cast-iron pedestal with its gear box, the threaded spindle coming out of the top, a brass scale with a pointer that
    shows how far the gate is open, and the big hand wheel (node "wheel", turns about its z; its mesh is the node below it)."""
    g = Geo()
    rng = random.Random(1922)
    A = "enamel_green"
    bbox(g, (0, 0.03, 0), (0.78, 0.06, 0.62), "iron", "metal", 0.015, "xXYzZ")
    for sx in (-1, 1):
        for sz in (-1, 1):
            with polygonal():
                lathe(g, (sx * 0.31, 0.06, sz * 0.23), [(0.04, 0.0), (0.04, 0.035), (0.016, 0.04), (0.016, 0.075), (0.0, 0.075)], "rust_dark", "cloth", sides=6, crease=30)
    # the column: a square foot that turns into a ribbed shaft
    rows = []
    for y, w, d, r in ((0.06, 0.5, 0.42, 0.05), (0.12, 0.46, 0.38, 0.06), (0.2, 0.31, 0.27, 0.08), (0.34, 0.255, 0.225, 0.09), (0.66, 0.235, 0.21, 0.09), (0.74, 0.31, 0.27, 0.07), (0.78, 0.36, 0.31, 0.06)):
        rows.append([v3(x, y, z) for x, z in fillet_poly([(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)], r, 2)])
    loft(g, rows, A, "cloth", smooth=True, crease=50, cap1=True)
    for s in (-1, 1):
        for ax in (0, 1):
            q = v3(s * 0.12, 0.43, 0) if ax == 0 else v3(0, 0.43, s * 0.108)
            bbox(g, q, (0.045, 0.5, 0.05) if ax == 0 else (0.05, 0.5, 0.045), A, "cloth", 0.012, "xXzZ")
    # gear box with its cover, bolts, grease nipples and the shaft of the wheel
    bbox(g, (0, 0.98, -0.02), (0.46, 0.4, 0.36), A, "cloth", 0.05)
    bbox(g, (0, 1.19, -0.02), (0.5, 0.045, 0.4), A, "cloth", 0.012)
    studs(g, [(sx * 0.215, 1.213, -0.02 + sz * 0.165) for sx in (-1, 0, 1) for sz in (-1, 1)], UP, 0.018, "rust_dark")
    lathe(g, (0, 0.98, 0.16), [(0.17, 0.0), (0.17, 0.03), (0.11, 0.045), (0.085, 0.1), (0.03, 0.11)], A, "cloth", sides=16, axis=(0, 0, 1), crease=35)
    for k in range(6):
        t = math.pi * k / 3 + 0.3
        studs(g, [(0.14 * math.cos(t), 0.98 + 0.14 * math.sin(t), 0.19)], (0, 0, 1), 0.017, "rust_dark")
    rod(g, (0, 0.98, 0.2), (0, 0.98, 0.44), 0.032, "steel", "metal", sides=10)
    for s in (-1, 1):
        lathe(g, (s * 0.23, 0.98, -0.02), [(0.1, 0.0), (0.1, 0.025), (0.05, 0.04), (0.0, 0.045)], A, "cloth", sides=12, axis=(s, 0, 0), crease=35)
    # yoke, nut and the rusty spindle
    lathe(g, (0, 1.21, -0.02), [(0.12, 0.0), (0.12, 0.04), (0.075, 0.06), (0.07, 0.13), (0.085, 0.14), (0.085, 0.18), (0.045, 0.19)], "bronze", "metal", sides=12, crease=35)
    prof = [(0.034, 0.0)]
    for k in range(11):
        prof += [(0.04, 0.012 + 0.027 * k), (0.031, 0.026 + 0.027 * k)]
    lathe(g, (0, 1.39, -0.02), prof + [(0.034, 0.31), (0.0, 0.315)], "rust", "cloth", sides=9, crease=70)
    # position indicator: a slotted brass scale on two brackets, its pointer on the spindle
    x = 0.2
    for y in (1.25, 1.62):
        qbox(g, (x, y, -0.02), (0.05, 0.02, 0.05), IRON, "cloth")
    rod(g, (x + 0.05, 1.2, -0.05), (x + 0.05, 1.66, -0.05), 0.012, IRON, "cloth", sides=5)
    bbox(g, (x, 1.43, 0.01), (0.1, 0.44, 0.014), "brass_shell", "metal", 0.005)
    for k in range(9):
        qbox(g, (x + (0.022 if k % 2 else 0.012), 1.25 + 0.045 * k, 0.019), (0.035 if k % 2 else 0.055, 0.006, 0.002), "black" if k < 7 else "red", "cloth", "Z")
    beam(g, (0.03, 1.47, 0.0), (x - 0.02, 1.47, 0.024), 0.02, 0.012, "red", "cloth", up=(0, 0, 1), bevel=0)
    # snow, oil
    snow_bed(g, rect(-0.24, 0.24, -0.215, 0.175, 0.05), 1.212, 0.06, rng, 0.02, 0.2, 0.1, top=False)
    snow_shelf(g, (-0.3, 0.06, -0.19), (0.3, 0.06, -0.19), (0, 0, -1), 0.1, 0.1, rng, 0.3)
    S.soft_streak(g, (0.05, 0.79, 0.182), (1, 0, 0), (0, 0, 1), 0.08, 0.16, A, 0.8, target=(20, 17, 12), lift=0.004, around=0.95)
    # the wheel: rim, bent spokes, hub, a turning handle
    c = v3(0, 0.98, 0.42)
    low = c - v3(0, 3, 0)                                 # its mesh has its origin below: at the height 0 of a mesh the shader lets snow drift
    w = local_geo(low)
    RW = 0.5
    torus(w, c, (0, 0, 1), RW, 0.026, "steel_red", "cloth", seg=28, sides=8)
    for k in range(6):
        t = math.pi * k / 3 + 0.26
        u, v = v3(math.cos(t), math.sin(t), 0), v3(-math.sin(t), math.cos(t), 0)
        pts = [c + u * r + v * o + v3(0, 0, z) for r, o, z in ((0.05, 0.0, -0.03), (0.17, 0.018, -0.025), (0.33, 0.012, -0.008), (RW, 0.0, 0.0))]
        curve_tube(w, pts, 0.021, "steel_red", "cloth", sides=6, r_end=0.017, max_turn=40, caps=False)
    lathe(w, c, [(0.0, -0.05), (0.075, -0.05), (0.075, 0.03), (0.05, 0.045), (0.0, 0.045)], "steel_red", "cloth", sides=14, axis=(0, 0, 1), crease=35)
    with polygonal():
        lathe(w, c + v3(0, 0, 0.045), [(0.042, 0.0), (0.042, 0.028), (0.0, 0.032)], "steel", "metal", sides=6, axis=(0, 0, 1), crease=30)
    q = c + v3(math.cos(0.9), math.sin(0.9), 0) * RW
    lathe(w, q, [(0.012, 0.0), (0.024, 0.03), (0.028, 0.09), (0.02, 0.15), (0.0, 0.16)], "wood_dark", "cloth", sides=9, axis=(0, 0, 1), crease=60)
    store("sluice_wheel", g, ((0, 0.85, 0.12), (0.9, 1.7, 0.8)), more=[("wheel", None, c, [("wheel_rim", w, low, [])])], voxel=0.025, reach=0.45, floor=0.42, strength=0.9, mottle=0.08)


def crest_rail():
    """Six metres of the crest's parapet: a low concrete plinth with sunk panels and a rounded coping, steel posts with two rails, a bulkhead lamp,
    snow on the plinth. Laid end to end by the dozen: both ends are alike."""
    g = Geo()
    rng = random.Random(1923)
    D, H_ = 0.35, 0.45
    prof = [(0.5, 0.0), (0.5, 0.09), (0.43, 0.13), (0.43, 0.32), (0.5, 0.355), (0.5, 0.415), (0.44, H_)]
    for s in (-1, 1):
        rows = [[v3(-3 + 1.5 * k, y, s * z * D) for z, y in prof] for k in range(5)]
        skin(g, rows, (0, 0, s), C, crease=25)
        for k in range(3):                                                        # raised strips between the panels
            qbox(g, (-2.0 + 2.0 * k, 0.225, s * (0.43 * D + 0.008)), (0.2, 0.19, 0.022), C, "stone", "xX" + ("Z" if s > 0 else "z"))
        fan(g, [(s * 3, y, z * D) for z, y in prof] + [(s * 3, y, -z * D) for z, y in reversed(prof)], (s, 0, 0), C)
    oriented(g, [(-3, H_, -0.154), (3, H_, -0.154), (3, H_, 0.154), (-3, H_, 0.154)], UP, C, "stone")
    rows, n = [], 12                                                               # snow, alike at both ends so that the pieces run on
    for k in range(n + 1):
        x, e = -3 + 6 * k / n, k in (0, n)
        h = 0.135 if e else 0.135 + 0.05 * math.sin(k * 1.35) + rng.uniform(-0.02, 0.03)
        o, q = (0.012, 0.0) if e else (rng.uniform(0.0, 0.035), rng.uniform(-0.02, 0.02))
        rows.append([v3(x, H_ + y, z) for z, y in ((-0.15, -0.008), (-0.168 - o, h * 0.14), (-0.17 - o, h * 0.42), (-0.09 + q, h * 0.96), (0.08 + q, h), (0.17 + o, h * 0.45), (0.168 + o, h * 0.14), (0.15, -0.008))])
    i = here(g, "stone")
    skin(g, rows, UP, "snow", crease=85)
    settle(g, i, [r[k] for r in rows for k in (0, -1)])
    for r, s in ((rows[0], -1), (rows[-1], 1)):
        fan(g, r, (s, 0, 0), "snow")
    A = "steel_ship"
    with polygonal():
        for x in (-2.0, 0.0, 2.0):
            beam(g, (x, H_, 0), (x, 1.0, 0), 0.05, 0.065, A, "cloth", up=(0, 0, 1), bevel=0, faces="xXzZ")
            g.sphere((x, 1.02, 0), 0.055, A, 0, "cloth", rings=3, segs=6)
        for y, r in ((1.02, 0.03), (0.78, 0.024)):
            g.tube((-3, y, 0), (3, y, 0), r, r, A, 0, "cloth", sides=6, caps=True, smooth=True)
        lathe(g, (1.0, 0.225, 0.43 * D), [(0.08, 0.0), (0.08, 0.03), (0.058, 0.04)], IRON, "cloth", sides=8, axis=(0, 0, 1), crease=30)
        lathe(g, (1.0, 0.225, 0.43 * D), [(0.058, 0.03), (0.048, 0.065), (0.0, 0.08)], "glow_yellow", "glow", sides=8, axis=(0, 0, 1), crease=60)
    qbox(g, (1.0, 0.31, 0.43 * D + 0.05), (0.2, 0.018, 0.11), IRON, "cloth", "yYZxX")
    store("crest_rail", g, voxel=0.05, reach=0.7, floor=0.5, strength=0.8, mottle=0.0)


@tessellation(0.07, 14)
def breaker():
    """An oil circuit breaker of the switchyard: a steel tank on angle-iron legs, three porcelain bushings, the box of its drive with a long hand
    lever, a level glass, a plate."""
    g = Geo()
    rng = random.Random(1924)
    A, DK = "enamel_grey", "enamel_dark"
    bbox(g, (0, 0.05, 0), (1.5, 0.1, 1.2), C, "stone", 0.03, "xXYzZ")
    for sx in (-1, 1):
        for sz in (-1, 1):
            beam(g, (sx * 0.56, 0.1, sz * 0.36), (sx * 0.56, 0.56, sz * 0.36), 0.09, 0.09, DK, "cloth", up=(0, 0, 1), bevel=0)
            qbox(g, (sx * 0.56, 0.115, sz * 0.36), (0.18, 0.03, 0.18), DK, "cloth", "xXYzZ")
    pts = fillet_poly([(-0.64, -0.42), (0.64, -0.42), (0.64, 0.42), (-0.64, 0.42)], 0.16, 3)                        # the tank, its belly riveted on
    rows = [[v3(x * k, y, z * k) for x, z in pts] for y, k in ((0.42, 0.7), (0.5, 0.93), (0.6, 1.0), (1.3, 1.0))]
    loft(g, rows, A, "cloth", smooth=True, crease=40, cap0=True)
    for y in (0.72, 1.3, 1.36):
        rows = [[v3(x * k, yy, z * k) for x, z in pts] for yy, k in ((y - 0.03, 1.0), (y - 0.02, 1.06), (y + 0.02, 1.06), (y + 0.03, 0.99))]
        loft(g, rows, DK if y != 1.3 else A, "cloth", smooth=True, crease=30)
    rows = [[v3(x * k, y, z * k) for x, z in pts] for y, k in ((1.36, 1.0), (1.42, 0.97), (1.47, 0.86))]
    loft(g, rows, A, "cloth", smooth=True, crease=50, cap1=True)
    studs(g, [(x * 1.03, 1.383, z * 1.03) for x, z in S.grow(pts, 0.0)[::2]], UP, 0.022)
    for k, x in enumerate((-0.4, 0.0, 0.4)):
        lathe(g, (x, 1.46, 0), [(0.15, 0.0), (0.15, 0.05), (0.115, 0.06), (0.115, 0.13), (0.04, 0.135)], DK, "cloth", sides=12, crease=30)
        d = normalize(v3((k - 1) * 0.14, 1, 0))
        porcelain(g, (x, 1.57, 0), d, 0.86, 0.13, 6, "insulator", 0.55, 9, taper=0.25)
        q = v3(x, 1.57, 0) + d * 0.85
        rod(g, q, q + d * 0.13, 0.02, "copper", "metal", sides=6, caps=True)
        bbox(g, q + d * 0.1, (0.09, 0.05, 0.05), "copper", "metal", 0.01)
    # the drive: a box in front, the lever, a rod up to the lid
    bbox(g, (0.3, 0.98, 0.5), (0.46, 0.56, 0.16), DK, "cloth", 0.025)
    qbox(g, (0.3, 1.0, 0.585), (0.36, 0.42, 0.012), A, "cloth", "ZxXyY")
    lathe(g, (0.3, 1.08, 0.59), [(0.075, 0.0), (0.075, 0.03), (0.06, 0.035), (0.0, 0.03)], "bronze", "metal", sides=14, axis=(0, 0, 1), crease=40, colors=["bronze", "bronze", "white"])
    beam(g, (0.29, 1.07, 0.624), (0.33, 1.12, 0.624), 0.012, 0.004, "red", "cloth", up=(0, 0, 1), bevel=0)
    lathe(g, (0.62, 0.92, 0.47), [(0.0, -0.1), (0.07, -0.1), (0.07, 0.08), (0.0, 0.08)], IRON, "metal", sides=12, axis=(1, 0, 0), crease=30)
    curve_tube(g, [(0.68, 0.92, 0.47), (0.68, 1.02, 0.52), (0.68, 1.3, 0.66), (0.68, 1.44, 0.73)], 0.022, "steel", "metal", sides=7, max_turn=30)
    rod(g, (0.68, 1.4, 0.712), (0.68, 1.58, 0.8), 0.032, "red", "cloth", sides=9, caps=True)
    for k in range(4):                                                                                               # its quadrant
        t0, t1 = 0.25 + 0.3 * k, 0.55 + 0.3 * k
        beam(g, (0.645, 0.92 + 0.27 * math.cos(t0), 0.47 + 0.27 * math.sin(t0)), (0.645, 0.92 + 0.27 * math.cos(t1), 0.47 + 0.27 * math.sin(t1)), 0.045, 0.012, IRON, "cloth", up=(1, 0, 0), bevel=0)
    danger_plate(g, (-0.32, 1.0, 0.43), (0, 0, 1), 0.3, 0.36)
    rod(g, (-0.655, 0.8, 0.12), (-0.655, 1.2, 0.12), 0.022, "ice_deep", "cloth", sides=7)                                      # the level glass
    for y in (0.78, 1.22):
        bbox(g, (-0.65, y, 0.12), (0.07, 0.05, 0.07), "bronze", "metal", 0.01)
    rod(g, (0.0, 0.44, 0.0), (0.0, 0.3, 0.0), 0.04, "bronze", "metal", sides=8, caps=True)
    curve_tube(g, [(0.3, 0.7, 0.5), (0.3, 0.35, 0.5), (0.3, 0.12, 0.47)], 0.028, IRON, "cloth", sides=6)
    snow_bed(g, [(x * 0.84, z * 0.84) for x, z in pts], 1.468, 0.1, rng, 0.02, 0.4, 0.14)
    snow_ridge(g, (0.09, 1.26, 0.5), (0.51, 1.26, 0.5), 0.15, 0.07, rng, 0.015, 0.25)
    for x, z, r, w, L in ((-0.1, 0.424, (1, 0, 0), 0.14, 0.5), (0.02, -0.424, (-1, 0, 0), 0.2, 0.55)):
        S.soft_streak(g, (x, 1.27, z), r, (0, 0, 1 if z > 0 else -1), w, L, A, 0.8, target=(24, 20, 15), lift=0.005, around=0.92)
    store("breaker", g, ((0, 1.3, 0), (1.5, 2.6, 1.2)), voxel=0.04, reach=0.8, floor=0.42, strength=0.95, mottle=0.1)


MODELS = [dam_wall, power_house, penstock, arch_bridge, stone_bridge, crest_gate, valve_house, intake_tower, sluice_wheel, crest_rail, transformer, switch_gantry,
          pylon, breaker, electric_fence, charge_trolley]

# what is seen across the gorge: with simple versions of itself for far away (tools/far.py)
FROM_AFAR = ("dam_wall", "power_house", "arch_bridge", "stone_bridge", "intake_tower", "valve_house", "pylon")


def _build(job):
    """One model in a process of its own: (what to print, its collision boxes). job: (folder, name[, False: without the simple versions])."""
    out, name = job[:2]
    boxes = []
    S.OUT, S._collide = out, lambda n, *b: boxes.append((n, b))
    S.TRIS.clear()
    build = next(f for f in MODELS if f.__name__ == name)
    if name in FROM_AFAR and (len(job) < 3 or job[2]):
        far.build(build, save=S.write)
    else:
        build()
    return ", ".join(f"{n}: {t} tris" for n, t in S.TRIS.items()), boxes


def build_all(out, collide, only=None):
    """All models of the dam, several at a time. collide(name, *boxes) takes their collision boxes."""
    names = [f.__name__ for f in MODELS if only is None or f.__name__ in only]
    with ProcessPoolExecutor(max_workers=min(os.cpu_count() or 2, len(names))) as pool:
        for line, boxes in pool.map(_build, [(out, n) for n in names]):
            print(line, flush=True)
            for n, b in boxes:
                collide(n, *b)


if __name__ == "__main__":                        # gen_dam.py <folder> [model ...] [--near]: without the simple versions for far away
    folder, wanted = sys.argv[1], [a for a in sys.argv[2:] if not a.startswith("--")]
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "boxes.json")
    for name in wanted or [f.__name__ for f in MODELS]:
        line, found = _build((folder, name, "--near" not in sys.argv))
        print(line, flush=True)
        meta = json.load(open(path)) if os.path.exists(path) else {}
        meta.pop(name, None)
        for n, b in found:
            meta[n] = {"boxes": [{"c": [round(float(x), 3) for x in c], "s": [round(float(x), 3) for x in s]} for c, s in b]}
        json.dump(meta, open(path, "w"), indent=1)
