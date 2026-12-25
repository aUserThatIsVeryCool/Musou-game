"""What stands and lies about on the quays of the harbour stage: bollards, fenders and ladders on the quay wall, boxes of
fish, nets, buoys, an old anchor, the signal mast, the breakwater's boulders - and the steamers far out on the horizon.

Origin on the ground in the middle of the footprint; for what hangs on the quay wall it is the wall's face at quay level
(+z = away from the wall), for the breakwater and the steamer it is the waterline. Bollard, fender, ladder and breakwater are
one mesh each: the level draws them in long rows.
"""
import math
import random

import numpy as np

import far
import gen_ships as S
import glb
from gen_props import UP, bbox, beam, curve_tube, frame, lettering, loft, polygonal, qbox, tessellation, torus
from gen_ships import lathe, net_png, netting, oriented, rod, save, tint, worn
from glb import Geo, normalize, rot_x, rot_y, rot_z, v3


def grade(g, fn):
    """Stains everything by place: fn(x, y, z) -> a grey factor, (r, g, b) or None; on top of the stains already there."""
    for m in list(g.mats.values()) + [c for cs in g.chunks.values() for c in cs]:
        for k, p in enumerate(m["pos"]):
            f = fn(float(p[0]), float(p[1]), float(p[2]))
            if f is not None:
                f = f if isinstance(f, tuple) else (f, f, f)
                m["jnt"][k] = tint(*(a * b for a, b in zip(S.TINTS[m["jnt"][k]], f)))


def ramp(y, a, b):
    """0 at height a, 1 at height b, soft in between."""
    t = min(max((y - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def tide(y, sea=-1.5, top=0.62):
    """What the water does to things that stand in it: wet and dark up to `top` above the sea, weed in the middle of that."""
    dry = ramp(y, sea + top - 0.3, sea + top)
    weed = ramp(y, sea - 0.5, sea) * (1 - ramp(y, sea + 0.1, sea + top - 0.1))
    k = 0.42 + 0.58 * dry
    return (k * (1 - 0.3 * weed), k, k * (1 - 0.45 * weed))


def chain(g, pts, link=0.085, r=0.013, col="iron"):
    """A chain along a line of points: links turned a quarter against each other."""
    pts = [v3(p) for p in pts]
    cum = [0.0]
    for a, b in zip(pts, pts[1:]):
        cum.append(cum[-1] + float(np.linalg.norm(b - a)))
    n = max(2, int(cum[-1] / link))
    at = lambda s: next(pts[k] + (pts[k + 1] - pts[k]) * ((s - cum[k]) / max(cum[k + 1] - cum[k], 1e-9)) for k in range(len(pts) - 1) if s <= cum[k + 1] + 1e-9)
    with polygonal():
        for i in range(n):
            a, b = at(cum[-1] * i / n), at(cum[-1] * (i + 1) / n)
            d = normalize(b - a)
            u = normalize(np.cross(d, UP if abs(d[1]) < 0.9 else (1, 0, 0)))
            w = u if i % 2 else np.cross(d, u)
            c, h = (a + b) / 2, link * 0.72
            q = [c + d * h * 0.62 + w * link * 0.3, c + d * h, c + d * h * 0.62 - w * link * 0.3, c - d * h * 0.62 - w * link * 0.3, c - d * h, c - d * h * 0.62 + w * link * 0.3]
            for p0, p1 in zip(q, q[1:] + q[:1]):
                g.tube(p0, p1, r, r, col, 0, "metal", sides=3, caps=False)


def cork(g, p, d, r=0.05, h=0.1, col="wood_deck"):
    with polygonal():
        lathe(g, p, [(0.0, -h / 2), (r, -h * 0.42), (r, h * 0.42), (0.0, h / 2)], col, "cloth", sides=6, axis=d, crease=50)


# ---------------------------------------------------------------------------
# on the quay wall
# ---------------------------------------------------------------------------

def bollard():
    """A cast-iron quay bollard: flanged foot with six bolts, the head drawn out to the land side so that no hawser slips
    off, its top painted white against the dark."""
    g = Geo()
    n = 14
    ring = lambda y, rx, rz, cz: [v3(rx * math.cos(2 * math.pi * k / n), y, cz + rz * math.sin(2 * math.pi * k / n)) for k in range(n)]
    foot = [(0.0, 0.25, 0.25, 0.0), (0.04, 0.25, 0.25, 0.0), (0.055, 0.235, 0.235, 0.0), (0.065, 0.185, 0.185, 0.0)]
    loft(g, [ring(*r) for r in foot], "iron", "metal", smooth=True, crease=40)
    first = len(g.mats["metal"]["pos"])
    stem = [(0.06, 0.185, 0.185, 0.0), (0.1, 0.15, 0.155, 0.0), (0.19, 0.126, 0.13, 0.0), (0.38, 0.12, 0.126, -0.012), (0.475, 0.134, 0.15, -0.03), (0.535, 0.172, 0.205, -0.055)]
    loft(g, [ring(*r) for r in stem], "steel_dark", "metal", smooth=True, crease=60)
    worn(g, "metal", first, 0.52)
    head = [(0.535, 0.172, 0.205, -0.055), (0.58, 0.196, 0.236, -0.066), (0.625, 0.192, 0.23, -0.066), (0.665, 0.155, 0.19, -0.062), (0.69, 0.09, 0.115, -0.058), (0.698, 0.012, 0.015, -0.055)]
    first = len(g.mats["cloth"]["pos"]) if "cloth" in g.mats else 0
    loft(g, [ring(*r) for r in head], "white", "cloth", smooth=True, crease=60, cap1=True)
    worn(g, "cloth", first, 0.74)
    with polygonal():
        for k in range(6):
            a = 2 * math.pi * (k + 0.5) / 6
            lathe(g, (0.212 * math.cos(a), 0.05, 0.212 * math.sin(a)), [(0.026, 0.0), (0.024, 0.026), (0.0, 0.03)], "iron", "metal", sides=6)
    # rust runs down from under the paint, the hawsers keep the neck bright on the land side
    grade(g, lambda x, y, z: (0.5, 0.32, 0.2) if 0.53 < y < 0.545 else ((1.0, 0.82, 0.7) if y < 0.12 else ((0.8, 0.66, 0.52) if y > 0.68 or (0.57 < y < 0.59 and math.sin(x * 23 + z * 11) > 0.1) else None)))
    save("bollard", g, ((0, 0.36, -0.02), (0.44, 0.72, 0.5)), shade=dict(voxel=0.03, reach=0.5, floor=0.42, strength=0.9, mottle=0.1))


@tessellation(0.09, 9)
def quay_fender():
    """Three tarred piles with two walings against the quay wall, a tyre hung between them."""
    g = Geo()
    rng = random.Random(61)
    for y, h in ((-0.34, 0.19), (-1.24, 0.17)):
        bbox(g, (0, y, 0.06), (2.4, h, 0.13), "wood_tar_x", "cloth", 0.02, "xXyYZ")
    for i, x in enumerate((-0.93, 0.02, 0.95)):
        r = 0.135 + rng.uniform(-0.008, 0.01)
        top = 0.35 - rng.uniform(0.0, 0.07)
        lean = rng.uniform(-0.03, 0.03)
        zc = 0.255
        rows = []
        for y in (-3.0, -2.1, -1.6, -1.25, -0.95, -0.5, 0.0, top - 0.05, top):
            q = r * (1.0 - 0.04 * (y + 3) / 3.3) * (0.86 if y == top else 1.0)
            ph = i * 1.3
            rows.append([v3(x + lean * (y + 3) / 3.3 + q * (1 + 0.05 * math.sin(3 * a + ph)) * math.cos(a), y, zc + q * (1 + 0.05 * math.sin(2 * a + ph)) * math.sin(a))
                         for a in (2 * math.pi * k / 9 for k in range(9))])
        first = len(g.mats["cloth"]["pos"])
        loft(g, rows, "wood_tar", "cloth", smooth=True, crease=55, cap1=True)
        worn(g, "cloth", first, rng.uniform(0.85, 1.0))
        xt = x + lean * 0.95
        lathe(g, (xt, top - 0.17, zc), [(r * 1.0, -0.035), (r * 1.07, -0.035), (r * 1.07, 0.035), (r * 1.0, 0.035)], "iron", "metal", sides=9)
        for y in (-0.34, -1.24):                                                   # the bolts through pile and waling
            with polygonal():
                lathe(g, (x + lean * (y + 3) / 3.3, y, zc + r - 0.005), [(0.034, 0.0), (0.03, 0.03), (0.0, 0.035)], "iron", "metal", sides=6, axis=(0, 0, 1))
    S.tyre(g, (-0.46, -0.72, 0.24), (0.08, 0.0, 1.0), 0.32, 0.12, (-0.46, 0.12, 0.05))
    curve_tube(g, [(-0.93, 0.13, 0.4), (-0.7, 0.06, 0.24), (-0.46, 0.1, 0.13), (-0.2, 0.05, 0.24), (0.02, 0.12, 0.4)], 0.02, "rope", "cloth", sides=4, caps=False)
    grade(g, lambda x, y, z: tide(y))
    save("quay_fender", g, shade=dict(voxel=0.05, reach=0.9, floor=0.42, strength=0.9, mottle=0.12))


@tessellation(0.09, 6)
def quay_ladder():
    """An iron ladder let into the quay wall, its hand rails bent back over the edge."""
    g = Geo()
    X, Z = 0.21, 0.17
    for s in (-1, 1):
        ys = (-3.0, -2.0, -1.6, -1.25, -0.95, -0.4, 0.3)
        curve_tube(g, [(s * X, y, Z) for y in ys] + [(s * X, 0.72, Z - 0.03), (s * X, 0.88, Z - 0.16), (s * X, 0.9, Z - 0.34), (s * X, 0.82, Z - 0.52), (s * X, 0.55, Z - 0.6), (s * X, 0.0, Z - 0.61)],
                   0.024, "iron", "metal", sides=6, caps=False, smooth=False)
        for y in (-2.7, -1.75, -0.85, -0.12):
            bbox(g, (s * X, y, Z / 2 - 0.03), (0.05, 0.03, Z + 0.06), "iron", "metal", 0.0)
            bbox(g, (s * X, y, -0.045), (0.12, 0.13, 0.03), "iron", "metal", 0.0)
        lathe(g, (s * X, 0.0, Z - 0.61), [(0.075, 0.0), (0.075, 0.02), (0.03, 0.028)], "iron", "metal", sides=8)
    for k in range(10):
        y = -2.86 + k * 0.3
        rod(g, (-X, y, Z), (X, y, Z), 0.016, "steel_dark" if y > -1.2 else "iron", "metal", sides=5)
    grade(g, lambda x, y, z: tide(y))
    save("quay_ladder", g, shade=dict(voxel=0.03, reach=0.4, floor=0.5, strength=0.8, mottle=0.14))


# ---------------------------------------------------------------------------
# fishermen's things
# ---------------------------------------------------------------------------

@tessellation(0.06, 10)
def fish_crates():
    """Stacks of fish boxes, the top ones full of the night's catch on ice; an empty one leaning against them, a basket of
    small fry."""
    g = Geo()
    rng = random.Random(62)
    s = (0.8, 0.2, 0.54)
    stacks = (((-0.47, -0.27), 5, 1), ((0.4, -0.28), 4, 1), ((-0.44, 0.3), 3, 1), ((0.43, 0.31), 2, 0))
    for (x, z), n, full in stacks:
        for k in range(n):
            S.fish_box(g, (x + rng.uniform(-0.03, 0.03), k * 0.205, z + rng.uniform(-0.02, 0.02)), rng.uniform(-0.05, 0.05), bool(full) and k == n - 1, rng, s)
    # one box on end against the stacks
    g.push(rot_z(math.radians(72)), (1.0, 0.03, 0.1))
    S.fish_box(g, (0.4, 0.0, 0.0), 0.0, False, rng, s)
    g.pop()
    # a wicker basket of small fry on the low stack
    first = len(g.mats["cloth"]["pos"])
    lathe(g, (0.4, 0.42, 0.3), [(0.13, 0.0), (0.17, 0.02), (0.205, 0.14), (0.215, 0.23), (0.2, 0.235), (0.185, 0.16), (0.0, 0.17)], "canvas_jute_dark", "cloth", sides=12, crease=60)
    for y, r in ((0.03, 0.172), (0.075, 0.187), (0.12, 0.2), (0.165, 0.209), (0.2, 0.213)):
        torus(g, (0.4, 0.42 + y, 0.3), UP, r, 0.011, "canvas_jute_dark", "cloth", seg=12, sides=3)
    worn(g, "cloth", first, 0.72)
    torus(g, (0.4, 0.655, 0.3), UP, 0.211, 0.017, "canvas_jute_dark", "cloth", seg=14, sides=5)
    with frame(g, (0.4, 0.42, 0.3), (1, 0, 0), (0, 0, 1)):
        curve_tube(g, [(-0.21, 0.22, 0), (-0.14, 0.4, 0), (0, 0.46, 0), (0.14, 0.4, 0), (0.21, 0.22, 0)], 0.013, "canvas_jute_dark", "cloth", sides=5)
    for k in range(11):
        a, q = rng.uniform(0, 6.28), rng.uniform(0.0, 0.12)
        p = v3(0.4 + math.cos(a) * q, 0.605, 0.3 + math.sin(a) * q)
        d = v3(math.cos(a * 2.3), 0.12, math.sin(a * 2.3)) * 0.1
        with polygonal():
            g.lathe(p - d, d, [(0.0, 0.0), (0.02, 0.05), (0.016, 0.13), (0.004, 0.19)], "steel" if k % 3 else "zinc", 0, "metal", sides=5, caps=False)
    save("fish_crates", g, ((0, 0.5, 0), (1.72, 1.0, 1.14)), shade=dict(voxel=0.05, reach=0.9, floor=0.4, strength=1.0, mottle=0.1))


@tessellation(0.07, 9)
def net_rack():
    """Nets hung up to dry over a rack of poles, with corks and lead lines."""
    g = Geo()
    rng = random.Random(63)
    xs = (-2.3, 0.05, 2.3)
    top = 2.22
    for x in xs:                                                                   # three trestles
        for s in (-1, 1):
            first = len(g.mats["cloth"]["pos"]) if "cloth" in g.mats else 0
            rod(g, (x, 0.0, s * 0.38), (x + rng.uniform(-0.02, 0.02), top + 0.17, -s * 0.05), 0.05, "wood_dark", "cloth", sides=7, caps=True, r1=0.042)
            worn(g, "cloth", first, rng.uniform(0.8, 1.0))
        rod(g, (x + 0.05, 0.72, -0.33), (x + 0.05, 0.72, 0.33), 0.033, "wood_dark", "cloth", sides=6, caps=True)
        for k in range(3):
            torus(g, (x, top - 0.03 + 0.035 * k, 0), UP, 0.085, 0.014, "rope", "cloth", seg=8, sides=3)
    for y, z, r in ((top + 0.05, 0.0, 0.045), (1.32, 0.215, 0.035), (1.32, -0.215, 0.035)):
        rod(g, (-2.52, y, z), (2.52, y + 0.03, z), r, "wood_dark_x", "cloth", sides=7, caps=True)
    pole = lambda x: top + 0.05 + 0.03 * (x + 2.52) / 5.04 + 0.05

    def drape(x0, x1, front, back, seed, mat, shade, gather=0.0):
        """One net hung over the top pole: folds along x, `front` and `back` how low it hangs on either side."""
        n = int((x1 - x0) / 0.085)
        rows = []
        for t in np.linspace(-1, 1, 15):
            row = []
            for j in range(n + 1):
                u = j / n
                x = x0 + (x1 - x0) * u
                f = math.sin(u * n * 0.62 + seed) + 0.5 * math.sin(u * n * 0.27 + seed * 2.0)
                k = abs(t)
                low = (front if t > 0 else back) + 0.1 * math.sin(u * 9 + seed) + 0.06 * f
                y = pole(x) - (pole(x) - low) * max(k - 0.06, 0) / 0.94
                z = (0.05 + 0.31 * ramp(k, 0.0, 0.62) + 0.055 * f * ramp(k, 0.02, 0.5)) * (1 if t > 0 else -1) if k > 0.02 else 0.0
                xx = x + gather * math.sin((u - 0.5) * math.pi) * -k * 0.3
                row.append(v3(xx, y, z))
            rows.append(row)
        netting(g, rows, 0.62, mat, shade)
        for row, step in ((rows[0], 4), (rows[-1], 4)):                            # head line with corks, foot line with leads
            curve_tube(g, row[::2], 0.014, "rope", "cloth", sides=4, caps=False)
            for q in range(2, len(row) - 1, step):
                cork(g, row[q], row[q + 1] - row[q - 1], 0.045, 0.085, "wood_deck" if row is rows[0] else "steel_dark")
    drape(-2.2, 0.1, 0.38, 0.62, 0.7, "net", 1.0)
    drape(0.3, 1.5, 0.95, 0.5, 2.1, "net2", 0.95, 0.5)
    drape(1.55, 2.2, 0.3, 0.42, 3.9, "net", 0.8, 0.2)
    # the rest of it lies bunched up on the ground; a string of floats over the end of the pole
    S.net_heap(g, (0.95, 0.0, 0.1), 1.1, 0.62, 0.24, "canvas_jute_dark", rng, net="net2")
    for k in range(6):
        a = v3(2.44, 1.95 - 0.17 * k, 0.05 + 0.05 * math.sin(k * 1.7))
        lathe(g, a, [(0.0, -0.075), (0.052, -0.05), (0.066, 0.0), (0.052, 0.05), (0.0, 0.075)], ("red", "steel_white", "wood_deck")[k % 3], "cloth", sides=8, axis=(0.1, 1, 0.2 * math.sin(k)))
    curve_tube(g, [(2.4, top + 0.08, 0.0), (2.45, 2.1, 0.05), (2.44, 1.0, 0.05), (2.42, 0.85, 0.02)], 0.012, "rope", "cloth", sides=4, caps=False)
    save("net_rack", [("mesh", g, (0, 0, 0), [], {"net": net_png(4, (84, 62, 40)), "net2": net_png(5, (56, 70, 74))})],
         ((0, 1.15, 0), (4.9, 2.3, 0.6)), shade=dict(voxel=0.07, reach=1.0, floor=0.45, strength=0.8, mottle=0.12))


@tessellation(0.05, 10)
def lobster_pots():
    """Five lobster pots in a heap: lath floors, bent hoops, tarred netting; a line, floats and a marker flag."""
    g = Geo()
    rng = random.Random(64)
    L, W, HH = 0.84, 0.56, 0.44

    def pot(c, yaw, tilt=0.0):
        g.push(rot_y(yaw) @ rot_z(tilt), v3(*c))
        first = len(g.mats["cloth"]["pos"]) if "cloth" in g.mats else 0
        for z in (-0.2, 0.0, 0.2):
            qbox(g, (0, 0.03, z * W / 0.56), (L, 0.02, 0.07), "wood_deck_x", "cloth")
        for x in (-1, 0, 1):
            qbox(g, (x * (L / 2 - 0.03), 0.012, 0), (0.05, 0.025, W), "wood_deck", "cloth")
        for z in (-1, 1):
            qbox(g, (0, 0.05, z * (W / 2 - 0.02)), (L, 0.045, 0.03), "wood_deck_x", "cloth")
        worn(g, "cloth", first, rng.uniform(0.55, 0.85))
        prof = lambda a: (math.cos(a) * W / 2, 0.05 + (HH - 0.05) * math.sin(a) ** 0.8)
        an = np.linspace(0, math.pi, 8)
        with polygonal():
            for x in (-L / 2 + 0.03, 0.0, L / 2 - 0.03):                            # hoops
                pts = [v3(x, prof(a)[1], prof(a)[0]) for a in an]
                for p, q in zip(pts, pts[1:]):
                    g.tube(p, q, 0.014, 0.014, "wood_dark", 0, "cloth", sides=4, caps=False)
            for a in (0.55, 1.2, 1.94, 2.6):                                         # laths along the back
                z, y = prof(a)
                rod(g, (-L / 2, y + 0.01, z), (L / 2, y + 0.01, z), 0.011, "wood_dark_x", "cloth", sides=4)
        netting(g, [[v3(x, prof(a)[1] - 0.004, prof(a)[0]) for a in an] for x in (-L / 2 + 0.03, 0.0, L / 2 - 0.03)], 0.7)
        for x in (-L / 2 + 0.035, L / 2 - 0.035):                                   # the ends, with the way in
            c0 = v3(x * 0.72, 0.2, 0)
            ring = [v3(x, prof(a)[1], prof(a)[0]) for a in an] + [v3(x, 0.05, W / 2)]
            netting(g, [ring, [c0 + (p - v3(x, 0.2, 0)) * v3(0, 0.36, 0.3) for p in ring]], 0.7, shade=0.8)
            torus(g, c0, (1, 0, 0), 0.075, 0.009, "wood_dark", "cloth", seg=9, sides=3)
        g.pop()
    pot((-0.52, 0.0, -0.04), 1.45)
    pot((0.1, 0.0, 0.03), 1.62)
    pot((0.68, 0.0, -0.06), 1.38, 0.0)
    pot((-0.2, 0.45, 0.02), 1.2)
    pot((0.42, 0.44, -0.03), 1.75, -0.03)
    # line, floats, marker
    curve_tube(g, [v3(-0.18 + math.cos(t) * (0.17 + 0.028 * math.sin(t * 0.77)), 0.905 + 0.013 * (t / 6.283) + 0.008 * math.sin(t * 2.3), 0.04 + math.sin(t) * (0.15 + 0.03 * math.cos(t * 0.61))) for t in np.linspace(0, 6.283 * 5, 46)],
               0.0125, "rope", "cloth", sides=4, caps=False, smooth=False)
    for p, col in (((0.36, 0.94, 0.1), "red"), ((0.52, 0.93, -0.1), "steel_white"), ((-0.78, 0.09, 0.5), "red")):
        g.sphere(p, 0.088, col, mat="cloth", rings=6, segs=10)
        torus(g, p, (0.3, 1, 0.2), 0.089, 0.008, "rope", "cloth", seg=10, sides=3)
    curve_tube(g, [(-0.78, 0.02, 0.5), (-0.6, 0.02, 0.56), (-0.4, 0.02, 0.5), (-0.25, 0.02, 0.58), (0.0, 0.02, 0.53)], 0.014, "rope", "cloth", sides=4, caps=False)
    rod(g, (0.9, 0.0, 0.42), (0.52, 1.72, 0.1), 0.016, "wood_deck", "cloth", sides=5, caps=True)
    lathe(g, (0.79, 0.5, 0.327), [(0.0, -0.12), (0.075, -0.1), (0.085, 0.0), (0.075, 0.1), (0.0, 0.12)], "wood_deck", "cloth", sides=9, axis=(-0.22, 1, -0.18))
    a, b = v3(0.553, 1.57, 0.128), v3(0.527, 1.69, 0.107)
    d = v3(0.36, -0.1, 0.1)
    for s in (1, -1):
        g.poly([p + v3(0, 0, 0.003 * s) for p in ([a - v3(-0.02, 0.16, 0), a + d * 0.8, b + d * 0.95, b][::s])], "black", 0, "cloth")
    save("lobster_pots", [("mesh", g, (0, 0, 0), [], {"net": net_png(6, (52, 50, 44))})], ((0, 0.45, 0), (1.75, 0.9, 0.95)), shade=dict(voxel=0.05, reach=0.7, floor=0.42, strength=0.9, mottle=0.12))


# ---------------------------------------------------------------------------
# the harbour board's things
# ---------------------------------------------------------------------------

@tessellation(0.07, 22)
def cable_drum():
    """A wooden drum of armoured cable standing on its rims, chocked."""
    g = Geo()
    rng = random.Random(65)
    R, w = 0.7, 0.4
    c = v3(0, R, 0)
    for s in (-1, 1):
        ax = (s, 0, 0)
        # the flange: inner boards, an iron hoop round the rim, planks across the outside
        lathe(g, c, [(0.0, w - 0.075), (R - 0.02, w - 0.075)], "wood_dark", "cloth", sides=22, axis=ax)
        lathe(g, c, [(R - 0.02, w - 0.075), (R, w - 0.07), (R, w - 0.006), (R - 0.014, w)], "wood_dark", "cloth", sides=22, axis=ax, crease=30)
        n = 9
        for k in range(n):
            z0, z1 = -R + 2 * R * k / n + 0.004, -R + 2 * R * (k + 1) / n - 0.004
            pts = [(z, math.sqrt(max((R - 0.01) ** 2 - z * z, 0.0))) for z in np.linspace(z0, z1, 4)]
            first = len(g.mats["cloth"]["pos"])
            for (za, ha), (zb, hb) in zip(pts, pts[1:]):
                oriented(g, [(s * w, R + ha, za), (s * w, R + hb, zb), (s * w, R - hb, zb), (s * w, R - ha, za)], (s, 0, 0), "wood", "cloth")
            worn(g, "cloth", first, rng.uniform(0.6, 1.0))
        for z in (-0.33, 0.33):                                                     # battens over the planks
            h = math.sqrt((R - 0.05) ** 2 - z * z) * 0.98
            bbox(g, (s * (w + 0.018), R, z), (0.036, h * 2, 0.1), "wood_dark", "cloth", 0.008)
        lathe(g, c, [(0.17, w), (0.17, w + 0.014), (0.075, w + 0.014), (0.06, w - 0.05)], "iron", "metal", sides=14, axis=ax, crease=30)
        lathe(g, c, [(0.066, w - 0.03), (0.0, w - 0.03)], "soot", "cloth", sides=10, axis=ax)
        with polygonal():
            for k in range(8):
                a = 2 * math.pi * (k + 0.5) / 8
                for r, h in ((0.125, w + 0.012), (0.56, w)):
                    lathe(g, c + v3(s * h, math.sin(a) * r, math.cos(a) * r), [(0.022, 0.0), (0.019, 0.016), (0.0, 0.02)], "iron", "metal", sides=6, axis=ax)
    # the cable: close turns, the loose end down to the ground and tied
    turns = 10
    x0, x1, rc, rr = -w + 0.075, w - 0.075, 0.52, 0.034
    prof = [(rc, x0)]
    for k in range(turns):
        x = x0 + (x1 - x0) * (k + 0.5) / turns
        prof += [(rc + rr * 0.8, x - rr * 0.6), (rc + rr, x), (rc + rr * 0.8, x + rr * 0.6), (rc, x0 + (x1 - x0) * (k + 1) / turns)]
    lathe(g, c, prof, "charcoal", "cloth", sides=18, axis=(1, 0, 0), crease=50)
    end = [c + v3(-0.12 + 0.05 * t, math.cos(0.5 + t) * (rc + 0.062), math.sin(0.5 + t) * (rc + 0.062)) for t in np.linspace(0, 1.5, 7)]
    curve_tube(g, end + [c + v3(0.02, -0.33, 0.62), c + v3(0.1, -0.62, 0.72), c + v3(0.14, -0.665, 0.86)], 0.033, "charcoal", "cloth", sides=7)
    torus(g, end[2], (0.05, -math.sin(1.0), math.cos(1.0)), 0.04, 0.012, "rope", "cloth", seg=8, sides=4)
    for s in (-1, 1):                                                               # chocks
        for z in (-1, 1):
            x = s * (w - 0.035)
            q = [v3(0, y, z * zz) for zz, y in ((0.2, 0.0), (0.52, 0.0), (0.52, 0.16), (0.44, 0.13))]
            loft(g, [[p + v3(x - 0.055, 0, 0) for p in q], [p + v3(x + 0.055, 0, 0) for p in q]], "wood_deck", "cloth", smooth=False, cap0=True, cap1=True)
    save("cable_drum", g, ((0, 0.7, 0), (0.86, 1.4, 1.3)), shade=dict(voxel=0.05, reach=0.8, floor=0.4, strength=1.0, mottle=0.1))


@tessellation(0.08, 18)
def buoys():
    """Three navigation buoys ashore for new paint: a red cone, a yellow one with cage and lantern, a green can on its side."""
    g = Geo()
    def shade_from(first, fn):
        m = g.mats["cloth"]
        for k in range(first, len(m["pos"])):
            f = fn(m["pos"][k])
            m["jnt"][k] = tint(*(a * b for a, b in zip(S.TINTS[m["jnt"][k]], f)))
    slime = lambda t: (0.42 + 0.58 * t, 0.42 + 0.58 * t, 0.36 + 0.64 * t)
    Y = "steel_buff"

    def yellow(mats):
        """Takes the blue out of the buff paint added since `mats`."""
        m = g.mats["cloth"]
        for k in range(mats, len(m["pos"])):
            m["jnt"][k] = tint(*(a * b for a, b in zip(S.TINTS[m["jnt"][k]], (1.0, 0.86, 0.16))))

    # --- the cone
    c = v3(-1.02, 0.16, -0.05)
    first = len(g.mats["cloth"]["pos"]) if "cloth" in g.mats else 0
    lathe(g, c, [(0.0, 0.0), (0.4, 0.02), (0.6, 0.12), (0.68, 0.3), (0.68, 0.52), (0.68, 0.74), (0.655, 0.8), (0.62, 0.84)], "steel_red", "cloth", sides=20, crease=50)
    lathe(g, c, [(0.62, 0.84), (0.36, 1.42), (0.13, 1.93), (0.07, 2.0), (0.0, 2.02)], "steel_red", "cloth", sides=18, crease=50)
    shade_from(first, lambda p: slime(ramp(p[1] - 0.12 * math.sin(p[0] * 7 + p[2] * 5), 0.45, 0.78)))
    for y, r in ((0.52, 0.688), (0.8, 0.672)):
        lathe(g, c + v3(0, y, 0), [(r - 0.02, -0.03), (r, -0.03), (r, 0.03), (r - 0.02, 0.03)], "steel_red", "cloth", sides=20)
    torus(g, c + v3(0, 2.07, 0), (1, 0, 0), 0.06, 0.017, "iron", seg=10, sides=5)
    with frame(g, c + v3(0, 1.14, 0.482), (1, 0, 0), normalize(v3(0, 0.41, 0.91)), normalize(v3(0, 0.91, -0.41))):
        lettering(g, "3", 0, 0, 0.012, 0.5, 0.44, "steel_white", "cloth", depth=0.004)
    # --- the lantern buoy
    c = v3(0.28, 0.16, -0.28)
    first = len(g.mats["cloth"]["pos"])
    lathe(g, c, [(0.0, 0.0), (0.35, 0.02), (0.53, 0.1), (0.6, 0.24), (0.6, 0.42), (0.6, 0.6), (0.55, 0.7), (0.3, 0.76), (0.0, 0.77)], Y, "cloth", sides=20, crease=45)
    shade_from(first, lambda p: slime(ramp(p[1] - 0.1 * math.sin(p[0] * 8 + p[2] * 6), 0.42, 0.7)))
    top = [v3(c[0] + 0.17 * math.cos(a), c[1] + 1.86, c[2] + 0.17 * math.sin(a)) for a in (0.785 + k * math.pi / 2 for k in range(4))]
    foot = [v3(c[0] + 0.42 * math.cos(a), c[1] + 0.73, c[2] + 0.42 * math.sin(a)) for a in (0.785 + k * math.pi / 2 for k in range(4))]
    for k in range(4):
        beam(g, foot[k], top[k], 0.05, 0.05, Y, "cloth", bevel=0)
        for t0, t1 in ((0.0, 0.42), (0.42, 0.78)):
            k2 = (k + 1) % 4
            a0, b0 = foot[k] + (top[k] - foot[k]) * t0, foot[k2] + (top[k2] - foot[k2]) * t1
            rod(g, a0, b0, 0.014, Y, "cloth", sides=4)
            a1, b1 = foot[k] + (top[k] - foot[k]) * t1, foot[k2] + (top[k2] - foot[k2]) * t1
            rod(g, a1, b1, 0.018, Y, "cloth", sides=4)
    yellow(first)
    lathe(g, c + v3(0, 1.86, 0), [(0.0, -0.02), (0.25, -0.02), (0.25, 0.02), (0.0, 0.02)], "steel_ship_dk", "cloth", sides=14, crease=30)
    lathe(g, c + v3(0, 1.88, 0), [(0.12, 0.0), (0.12, 0.05), (0.105, 0.06)], "bronze", "metal", sides=12)
    lathe(g, c + v3(0, 1.94, 0), [(0.105, 0.0), (0.115, 0.1), (0.105, 0.2)], "red_dark", "metal", sides=12)
    lathe(g, c + v3(0, 2.14, 0), [(0.13, 0.0), (0.12, 0.04), (0.05, 0.1), (0.0, 0.11)], "bronze", "metal", sides=12)
    for k in range(4):
        a = k * math.pi / 2
        rod(g, c + v3(0.14 * math.cos(a), 1.88, 0.14 * math.sin(a)), c + v3(0.14 * math.cos(a), 2.15, 0.14 * math.sin(a)), 0.01, "bronze", "metal", sides=4)
    lathe(g, c + v3(0, 1.3, 0), [(0.16, -0.05), (0.15, 0.0), (0.1, 0.13), (0.0, 0.17)], "bronze", "metal", sides=12)       # its bell
    # --- the can, on its side
    c = v3(1.2, 0.62, 0.05)
    ax = normalize(v3(0.24, 0.05, 1.0))
    first = len(g.mats["cloth"]["pos"])
    lathe(g, c, [(0.0, -0.76), (0.4, -0.74), (0.47, -0.68), (0.5, -0.5), (0.5, -0.12), (0.5, 0.2), (0.5, 0.52), (0.5, 0.64), (0.47, 0.7), (0.0, 0.7)], "steel_green", "cloth", sides=18, axis=ax, crease=40)
    shade_from(first, lambda p: slime(ramp(float((v3(p) - c) @ ax) + 0.08 * math.sin(p[1] * 9 + p[0] * 5), -0.2, 0.18)))
    for t in (-0.12, 0.52):
        lathe(g, c + ax * t, [(0.49, -0.028), (0.512, -0.028), (0.512, 0.028), (0.49, 0.028)], "steel_green", "cloth", sides=18, axis=ax)
    for t, r in ((0.71, 0.07), (-0.8, 0.08)):
        torus(g, c + ax * t, (1, 0, 0), r, 0.018, "iron", seg=10, sides=5)
    side = normalize(np.cross(UP, ax))
    with frame(g, c + (side * -0.62 + v3(0, 0.78, 0)) * 0.503 + ax * 0.22, ax, normalize(side * -0.62 + v3(0, 0.78, 0)), up=normalize(np.cross(normalize(side * -0.62 + v3(0, 0.78, 0)), ax))):
        lettering(g, "8", 0, 0, 0.008, 0.4, 0.38, "steel_white", "cloth", depth=0.004)
    # timber bearers, the moorings' chain in heaps
    for x0, x1, z in ((-1.7, 0.95, -0.42), (-1.7, 0.95, 0.24)):
        bbox(g, ((x0 + x1) / 2, 0.08, z), (x1 - x0, 0.16, 0.2), "wood_tar_x", "cloth", 0.015)
    for t in (-0.42, 0.42):
        p = c + ax * t
        for s in (-1, 1):
            g.push(rot_y(math.atan2(ax[0], ax[2])), (p[0] + s * 0.33, 0.09, p[2]))
            bbox(g, (0, 0, 0), (0.22, 0.2, 0.2), "wood_tar", "cloth", 0.015, rot=rot_z(s * 0.45))
            g.pop()
    pts = [v3(-0.35 + 0.16 * math.cos(t) * (1 + 0.25 * math.sin(t * 0.7)), 0.03 + 0.055 * (t / 6.3), 0.62 + 0.13 * math.sin(t) * (1 + 0.2 * math.cos(t * 0.9))) for t in np.linspace(0, 13, 26)]
    chain(g, [v3(-0.98, 0.17, 0.62), v3(-0.8, 0.03, 0.7)] + pts, 0.1, 0.014)
    save("buoys", g, ((-1.02, 1.05, -0.05), (1.3, 2.1, 1.3)), ((0.28, 1.15, -0.28), (1.15, 2.3, 1.15)), ((1.2, 0.56, 0.05), (1.05, 1.12, 1.5)),
         shade=dict(voxel=0.06, reach=1.1, floor=0.42, strength=0.95, mottle=0.14))


@tessellation(0.08, 12)
def anchor_old():
    """An Admiralty anchor from the days of sail, set up on a granite block: wooden stock with iron hoops, a length of its chain."""
    g = Geo()
    # the block
    bbox(g, (0, 0.18, 0), (1.5, 0.36, 0.86), "granite", "stone", 0.05, "xXYzZ")
    bbox(g, (0, 0.05, 0), (1.66, 0.1, 1.0), "concrete_dark", "stone", 0.03, "xXYzZ")
    base = 0.36
    # arms: a crescent that tapers to the bills, with palms
    R, cy = 1.26, base + 1.24
    ang = np.linspace(-1.02, 1.02, 15)

    def sect(p, up, w, t):
        """A rounded section w high (along up), t thick (z)."""
        z = v3(0, 0, 1)
        out = []
        for a, b in ((-0.5, -0.32), (-0.32, -0.5), (0.32, -0.5), (0.5, -0.32), (0.5, 0.32), (0.32, 0.5), (-0.32, 0.5), (-0.5, 0.32)):
            out.append(p + up * w * a + z * t * b)
        return out
    rows = []
    for a in ang:
        k = abs(a) / 1.02
        up = v3(-math.sin(a), math.cos(a), 0)
        p = v3(0, cy, 0) - up * R
        w = 0.27 * (1 - k) + 0.1 * k
        t = 0.2 * (1 - k) + 0.07 * k
        rows.append(sect(p, up, w, t))
    loft(g, rows, "iron", "metal", smooth=True, crease=40, cap0=True, cap1=True)
    foot = [sect(v3(0, base + y, 0), v3(1, 0, 0), w, t) for y, w, t in ((-0.0, 0.1, 0.1), (0.1, 0.34, 0.22), (0.25, 0.3, 0.215), (0.42, 0.22, 0.19))]
    loft(g, foot, "iron", "metal", smooth=True, crease=40, cap0=True)
    for s in (-1, 1):                                                                # palms: heart-shaped plates facing the shank
        a = s * 0.84
        up = v3(-math.sin(a), math.cos(a), 0)
        d = v3(math.cos(a), math.sin(a), 0) * s
        p = v3(0, cy, 0) - up * (R - 0.09)
        out = [(-0.3, 0.0), (-0.24, 0.17), (-0.06, 0.26), (0.12, 0.19), (0.27, 0.07), (0.34, 0.0)]
        pl = [p + d * x + v3(0, 0, z) for x, z in out] + [p + d * x - v3(0, 0, z) for x, z in out[-2:0:-1]]
        lift = [q + up * 0.035 for q in pl]
        n = len(pl)
        cm, cl = sum(pl) / n, sum(lift) / n
        for k in range(n):
            oriented(g, [cl, lift[k], lift[(k + 1) % n]], up, "iron", "metal")
            oriented(g, [cm, pl[k], pl[(k + 1) % n]], -up, "iron", "metal")
            m = (pl[k] + pl[(k + 1) % n]) / 2 - cm
            oriented(g, [pl[k], pl[(k + 1) % n], lift[(k + 1) % n], lift[k]], m, "iron", "metal")
    # shank, square and tapering, with the eye and its shackle
    H0, H1 = base + 0.36, 2.52
    loft(g, [sect(v3(0, y, 0), v3(1, 0, 0), w, t) for y, w, t in ((H0, 0.23, 0.19), (1.4, 0.19, 0.17), (2.1, 0.165, 0.15), (2.18, 0.2, 0.19), (2.42, 0.2, 0.19), (2.47, 0.15, 0.14), (H1, 0.1, 0.1))],
         "iron", "metal", smooth=True, crease=40, cap1=True)
    torus(g, (0, 2.62, 0), (0, 0, 1), 0.13, 0.028, "iron", seg=16, sides=7)
    # the stock: two halves of oak hooped together, thickest in the middle
    first = len(g.mats["cloth"]["pos"]) if "cloth" in g.mats else 0
    zz = np.linspace(-0.98, 0.98, 9)
    rows = []
    for z in zz:
        q = 0.085 + 0.055 * (1 - abs(z) / 0.98)
        rows.append([v3(x * q, 2.3 + y * q, z) for x, y in ((1, -0.72), (1, 0.72), (0.72, 1), (-0.72, 1), (-1, 0.72), (-1, -0.72), (-0.72, -1), (0.72, -1))])
    loft(g, rows, "wood_dark_x", "cloth", smooth=True, crease=35, cap0=True, cap1=True)
    worn(g, "cloth", first, 0.72)
    for z in (-0.86, -0.56, -0.2, 0.2, 0.56, 0.86):
        q = 0.085 + 0.055 * (1 - abs(z) / 0.98) + 0.008
        ring = [(1, -0.72), (1, 0.72), (0.72, 1), (-0.72, 1), (-1, 0.72), (-1, -0.72), (-0.72, -1), (0.72, -1)]
        loft(g, [[v3(x * q, 2.3 + y * q, z + dz) for x, y in ring] for dz in (-0.03, 0.03)], "iron", "metal", smooth=True, crease=35)
    # clamps on the block, the chain down over the arm to the ground
    for x in (-0.34, 0.34):
        a = math.asin(x / R)
        y = cy - R * math.cos(a)
        curve_tube(g, [(x, base, -0.17), (x, y + 0.13, -0.15), (x, y + 0.2, 0.0), (x, y + 0.13, 0.15), (x, base, 0.17)], 0.022, "steel_dark", "metal", sides=6, smooth=False, caps=False)
    pts = [v3(0.0, 2.5, 0.06), v3(0.06, 2.3, 0.2), v3(0.1, 1.6, 0.18), v3(0.2, 1.05, 0.2), v3(0.42, 0.86, 0.2), v3(0.56, 0.6, 0.3), v3(0.6, 0.42, 0.4), v3(0.62, 0.3, 0.48), v3(0.62, 0.05, 0.53)]
    pts += [v3(0.62 - 0.16 * t, 0.05 + 0.01 * math.sin(t * 5), 0.6 + 0.07 * math.sin(t * 2.6)) for t in np.linspace(0.3, 6.5, 12)]
    chain(g, pts, 0.13, 0.019)
    grade(g, lambda x, y, z: (0.8, 0.72, 0.66) if y > 0.4 and math.sin(x * 9 + y * 7 + z * 5) > 0.35 else None)
    save("anchor_old", g, ((0, 0.4, 0), (1.66, 0.8, 1.0)), ((0, 1.4, 0), (0.5, 2.0, 0.4)), shade=dict(voxel=0.05, reach=1.0, floor=0.42, strength=0.95, mottle=0.14))


def pennant(g, head, foot, d, L, pattern, n=8, m=4, folds=0.09, seed=0.0):
    """A signal flag on its halyard from `head` to `foot`, blown out along d; pattern(i, j) -> colour of a field of n x m."""
    head, foot, d = v3(head), v3(foot), normalize(v3(d))
    down = foot - head
    out = normalize(np.cross(d, down))
    at = lambda u, v: head + d * L * (u - 0.06 * u * u) + down * (v + 0.13 * u * u) + out * (math.sin(u * 6.6 + v * 1.4 + seed) * folds * u ** 0.6)
    for i in range(n):
        for j in range(m):
            q = [at(i / n, j / m), at((i + 1) / n, j / m), at((i + 1) / n, (j + 1) / m), at(i / n, (j + 1) / m)]
            f = normalize(np.cross(q[1] - q[0], q[3] - q[0]))
            for s in (1, -1):
                g._oriented([p + f * 0.004 * s for p in q], f * s, pattern(i, j), 0, "cloth")


@tessellation(0.09, 12)
def signal_mast():
    """The harbour master's signal mast: lower mast and topmast, a yard with halyards, storm balls and a cone on one side, a
    hoist of flags on the other, lamps at the yard arms."""
    g = Geo()
    rng = random.Random(68)
    W = "steel_white"
    # plinth with a cleat rail, the mast in its iron shoe
    bbox(g, (0, 0.14, 0), (1.7, 0.28, 1.7), "granite", "stone", 0.05, "xXYzZ")
    bbox(g, (0, 0.38, 0), (1.1, 0.22, 1.1), "concrete", "stone", 0.05, "xXYzZ")
    lathe(g, (0, 0.48, 0), [(0.3, 0.0), (0.3, 0.05), (0.2, 0.07), (0.19, 0.5), (0.165, 0.52)], "steel_ship_dk", "cloth", sides=14, crease=40)
    lathe(g, (0, 0.5, 0), [(0.15, 0.0), (0.15, 0.4), (0.145, 1.2), (0.12, 8.6), (0.1, 9.0), (0.0, 9.0)], W, "cloth", sides=12, crease=40)
    lathe(g, (0, 1.0, 0), [(0.152, 0.0), (0.15, 0.75)], "steel_boot", "cloth", sides=12)
    lathe(g, (0.0, 7.6, -0.2), [(0.0, 0.0), (0.075, 0.02), (0.072, 1.4), (0.045, 6.1), (0.03, 6.2), (0.0, 6.2)], W, "cloth", sides=10, crease=40)      # topmast, fidded abaft
    for y in (7.75, 9.2):
        bbox(g, (0, y, -0.1), (0.32, 0.1, 0.46), "steel_ship_dk", "cloth", 0.02)
    lathe(g, (0.0, 13.8, -0.2), [(0.0, 0.0), (0.1, 0.03), (0.1, 0.07), (0.0, 0.1)], "gold", "metal", sides=10)
    # crosstrees and a little platform for the lamp man
    for s in (-1, 1):
        beam(g, (s * 0.12, 8.95, 0.0), (s * 0.95, 9.05, 0.0), 0.07, 0.07, W, "cloth", bevel=0.01)
        rod(g, (s * 0.92, 9.04, 0.0), (0, 13.0, -0.2), 0.009, "steel_dark", "cloth", sides=3)                                   # topmast shrouds
        rod(g, (s * 0.92, 9.04, 0.0), (s * 0.13, 6.4, 0.0), 0.009, "steel_dark", "cloth", sides=3)
    for sx, sz in ((1, 1), (1, -1), (-1, 1), (-1, -1)):                                                                          # stays, set up with bottle screws
        a, b = v3(sx * 0.76, 0.3, sz * 0.76), v3(sx * 0.1, 8.5, sz * 0.1)
        rod(g, a, b, 0.012, "steel_dark", "cloth", sides=3)
        d = normalize(b - a)
        rod(g, a + d * 0.15, a + d * 0.55, 0.028, "steel_ship_dk", "cloth", sides=6, caps=True)
        lathe(g, (sx * 0.76, 0.28, sz * 0.76), [(0.08, 0.0), (0.08, 0.02), (0.03, 0.06), (0.0, 0.08)], "iron", "metal", sides=8)
    # rungs up the lower mast
    for k in range(20):
        y = 1.9 + k * 0.34
        rod(g, (-0.27, y, 0.02), (0.27, y, 0.02), 0.013, "steel_ship_dk", "cloth", sides=4)
    # the yard
    Y, YZ = 10.1, -0.05
    for s in (-1, 1):
        rod(g, (0, Y, YZ), (s * 2.7, Y + 0.02, YZ), 0.065, W, "cloth", sides=9, caps=True, r1=0.035)
        rod(g, (s * 2.45, Y + 0.04, YZ), (0, 12.6, -0.16), 0.01, "steel_dark", "cloth", sides=3)                               # lifts
        for x in (1.0, 1.72, 2.4):                                                                                              # blocks
            lathe(g, (s * x, Y - 0.12, YZ), [(0.0, -0.04), (0.045, -0.03), (0.045, 0.03), (0.0, 0.04)], "wood_dark", "cloth", sides=8, axis=(0, 0, 1))
        # lamps under the yard arms
        lathe(g, (s * 2.62, Y - 0.24, YZ), [(0.06, 0.12), (0.08, 0.13), (0.075, 0.16), (0.0, 0.2)], "bronze", "metal", sides=9)
        lathe(g, (s * 2.62, Y - 0.24, YZ), [(0.055, -0.04), (0.062, 0.04), (0.055, 0.12)], "glow_red" if s < 0 else "glow_white", "glow", sides=9)
        lathe(g, (s * 2.62, Y - 0.24, YZ), [(0.0, -0.08), (0.05, -0.07), (0.065, -0.04)], "bronze", "metal", sides=9)
    bbox(g, (0, Y, -0.07), (0.3, 0.24, 0.2), "steel_ship_dk", "cloth", 0.02)
    rail = 1.18
    for s in (-1, 1):                                                                                                            # cleat rail
        beam(g, (s * 0.62, 0.48, 0.3), (s * 0.62, rail + 0.05, 0.3), 0.07, 0.07, "wood_dark", "cloth", bevel=0.01)
    beam(g, (-0.78, rail, 0.3), (0.78, rail, 0.3), 0.06, 0.12, "wood_dark_x", "cloth", bevel=0.01)
    lines = []
    for s in (-1, 1):
        for i, x in enumerate((1.0, 1.72, 2.4)):
            for dx in (-0.05, 0.05):
                lines.append(((s * x + dx, Y - 0.12, YZ), (s * (0.22 + 0.2 * i) + dx * 0.6, rail, 0.36)))
    for a, b in lines:
        rod(g, a, b, 0.007, "rope", "cloth", sides=3)
    for s in (-1, 1):
        for i in range(3):
            lathe(g, (s * (0.22 + 0.2 * i), rail, 0.36), [(0.0, -0.09), (0.018, -0.07), (0.012, 0.0), (0.018, 0.07), (0.0, 0.09)], "bronze", "metal", sides=6)
            curve_tube(g, [v3(s * (0.22 + 0.2 * i) + 0.05 * math.sin(t), rail - 0.12 - 0.13 * (1 - math.cos(t)) / 2, 0.38 + 0.012 * t) for t in np.linspace(0, 12.6, 14)], 0.011, "rope", "cloth", sides=3, caps=False, smooth=False)

    def on(line, t):
        a, b = v3(lines[line][0]), v3(lines[line][1])
        return a + (b - a) * t
    # storm signals: ball, cone, ball
    for line, t, kind in ((4, 0.16, "ball"), (4, 0.33, "cone"), (2, 0.24, "ball")):
        p = on(line, t)
        if kind == "ball":
            for ax in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
                torus(g, p, ax, 0.3, 0.012, "black", "cloth", seg=16, sides=3)
            g.sphere(p, 0.292, "black", mat="cloth", rings=8, segs=14)
        else:
            lathe(g, p, [(0.31, -0.3), (0.32, -0.27), (0.02, 0.32), (0.0, 0.33)], "black", "cloth", sides=14, crease=50)
            lathe(g, p, [(0.31, -0.3), (0.0, -0.28)], "black", "cloth", sides=14)
    # the flag hoist: patterns of the code, none of them a country's
    wind = v3(0.86, 0.0, 0.5)
    chequer = lambda i, j: "steel_white" if (i // 2 + j) % 2 else "navy"
    quarters = lambda i, j: "yellow" if (i < 4) == (j < 2) else "black"
    square = lambda i, j: "navy" if 2 <= i < 6 and j in (1, 2) else "steel_white"
    ball = lambda i, j: "black" if 3 <= i < 5 and j in (1, 2) else "yellow"
    for (line, t0), pat, sd in (((10, 0.05), quarters, 0.3), ((10, 0.155), square, 1.7), ((10, 0.26), ball, 2.9), ((8, 0.06), chequer, 4.4)):
        a, b = on(line, t0), on(line, t0 + 0.083)
        pennant(g, a, b, wind, 1.05, pat, seed=sd)
    # flag locker at the foot
    g.push(rot_y(math.pi), v3(0, 0, -0.98))
    bbox(g, (0, 0.55, 0), (1.05, 0.95, 0.36), "wood_green", "cloth", 0.015, "xXyYz")
    bbox(g, (0, 1.05, 0.02), (1.15, 0.05, 0.46), "wood_dark_x", "cloth", 0.012, rot=rot_x(0.08))
    for i in range(6):
        qbox(g, (-0.525 + i * 0.21, 0.55, 0.165), (0.025, 0.95, 0.05), "wood_green", "cloth")
    for j in range(5):
        qbox(g, (0, 0.085 + j * 0.2325, 0.165), (1.05, 0.025, 0.05), "wood_green", "cloth")
    qbox(g, (0, 0.55, 0.1), (1.03, 0.93, 0.01), "soot", "cloth", "Z")
    for i in range(5):
        for j in range(4):
            if rng.random() < 0.78:
                bbox(g, (-0.42 + i * 0.21, 0.165 + j * 0.2325, 0.13), (0.13 + rng.uniform(-0.02, 0.03), 0.09 + rng.uniform(-0.02, 0.03), 0.07), rng.choice(("red", "yellow", "navy", "steel_white", "black", "cream")), "cloth", 0.02, "xXyYZ")
    g.pop()
    save("signal_mast", g, ((0, 0.25, 0), (1.7, 0.5, 1.7)), ((0, 2.5, 0), (0.5, 5.0, 0.5)), ((0, 0.8, -0.98), (1.1, 1.1, 0.4)),
         shade=dict(voxel=0.07, reach=1.0, floor=0.5, strength=0.8, mottle=0.1))


# ---------------------------------------------------------------------------
# out in the water
# ---------------------------------------------------------------------------

def boulder(g, p, r, rng, segs=8, rings=5, cuts=11):
    """A block of quarried rock: a lump with flat faces broken off it on all sides."""
    faces = [(normalize(v3(rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))), rng.uniform(0.5, 0.86)) for _ in range(cuts)]
    sc = v3(rng.uniform(0.95, 1.4), rng.uniform(0.68, 0.95), rng.uniform(0.85, 1.15)) * r
    R = rot_y(rng.uniform(0, 6.28)) @ rot_x(rng.uniform(-0.45, 0.45)) @ rot_z(rng.uniform(-0.45, 0.45))
    if glb.FAR:                                                                     # (from afar: a few big faces)
        segs, rings = (6, 4) if glb.FAR < far.FLAT else (5, 3)
    rows = []
    for i in range(rings + 1):
        phi = math.pi * i / rings
        row = []
        for j in range(1 if i in (0, rings) else segs):
            th = 2 * math.pi * (j + 0.5 * (i % 2)) / segs
            d = v3(math.sin(phi) * math.cos(th), math.cos(phi), math.sin(phi) * math.sin(th))
            row.append(p + R @ (d * min([1.0] + [k / float(d @ n) for n, k in faces if d @ n > 1e-3]) * sc))
        rows.append(row * segs if len(row) == 1 else row)
    loft(g, rows, "rock", "stone", smooth=True, center=p, crease=24)


def breakwater():
    """Twelve metres of breakwater: quarry stones and cast blocks tipped over a core, weed up to where the tide stands. Its
    ends are ragged and it looks alike from both sides, so that pieces in a row, every other one turned about, close up."""
    g = Geo()
    rng = random.Random(69)
    crest = lambda z: 2.35 * max(1 - (abs(z) / 4.1) ** 1.7, 0.0) - 2.3 * max(abs(z) - 2.6, 0.0)
    core = []
    for x in np.linspace(-5.9, 5.9, 9):                                             # the core one never quite sees
        end = max(abs(x) - 4.2, 0.0)
        core.append([v3(x, max(crest(z) - 0.75 - 0.9 * end * end, -2.3) + 0.15 * math.sin(x * 2 + z * 3), z) for z in np.linspace(-3.9, 3.9, 9)])
    loft(g, core, "rock", "stone", smooth=True, close=False, crease=60, flip=not S._faces_up(core))
    worn(g, "stone", 0, 0.35)
    placed = []
    for x, y, z in ((-6.0, 0.9, -0.6), (6.1, 0.8, 0.5), (-5.7, 0.1, 1.3), (5.8, 0.2, -1.4)):                                                     # the ends
        first = len(g.mats["stone"]["pos"])
        boulder(g, v3(x, y, z), 1.25, rng)
        worn(g, "stone", first, rng.uniform(0.72, 0.92))
        placed.append((v3(x, y, z), 1.05))
    blocks = [(-3.4, 1.35, -1.0, 0.5, 0.22, -0.2), (1.2, 1.9, 0.55, -0.4, -0.18, 0.12), (4.6, 0.55, -1.75, 1.0, 0.3, 0.3), (-1.0, 0.3, 2.35, 0.2, -0.36, 0.1), (3.6, 0.75, 1.8, -0.9, 0.12, -0.3)]
    for x, y, z, ya, rx, rz in blocks:
        first = len(g.mats["stone"]["pos"])
        s = (1.85, 1.15, 1.2)
        g.push(rot_y(ya) @ rot_x(rx) @ rot_z(rz), (x, y, z))
        bbox(g, (0, 0, 0), s, "concrete", "stone", 0.07)
        for sx in (-0.45, 0.45):                                                    # lifting eyes
            with polygonal():
                torus(g, (sx, s[1] / 2, 0), (0, 0, 1), 0.1, 0.022, "iron", seg=7, sides=3)
        g.pop()
        worn(g, "stone", first, rng.uniform(0.78, 0.95))
        placed.append((v3(x, y, z), 0.95))
    tries = 0
    for r0, n in ((1.12, 15), (0.86, 22), (0.6, 17)):
        k = 0
        while k < n and tries < 6000:
            tries += 1
            r = r0 * rng.uniform(0.86, 1.18)
            x, z = rng.uniform(-6.1, 6.1), rng.uniform(-3.5, 3.5)
            p = v3(x, crest(z) - 0.12 * r + rng.uniform(-0.12, 0.2), z)
            if p[1] < -1.9 or any(np.linalg.norm((p - q) * v3(1, 0.8, 1)) < (r + b) * 0.7 for q, b in placed):
                continue
            first = len(g.mats["stone"]["pos"])
            boulder(g, p, r * 1.16, rng, *((8, 5) if r > 0.95 else (7, 5) if r > 0.68 else (6, 4)))
            t = rng.uniform(0.62, 1.0)                                              # grey stone, some of it browner
            t = tint(t * 0.86, t * 0.92, t) if rng.random() < 0.7 else tint(t, t * 0.95, t * 0.88)
            m = g.mats["stone"]
            for q in range(first, len(m["pos"])):
                m["jnt"][q] = t
            placed.append((p, r))
            k += 1
    grade(g, lambda x, y, z: tide(y + 0.16 * math.sin(x * 2.1 + z * 1.7), 0.0, 0.85))
    save("breakwater", g, shade=dict(voxel=0.16, reach=2.2, floor=0.34, strength=1.1, mottle=0.2))


@tessellation(0.5, 8)
def far_ship():
    """A steamer on the horizon: silhouette and colours, no more."""
    g = Geo()
    deck = lambda x: 3.4 + 1.9 * max((x - 8) / 27, 0) ** 1.7 + 1.0 * max((-x - 14) / 21, 0) ** 1.8
    h = S.Hull(beam=10.4, depth=2.0, x0=17.0, x1=-17.0, stem=lambda y: 33.6 + 0.24 * y, stern=lambda y: -33.0 - 0.42 * max(y, -1.0), deck=deck, bow=(1.3, 1.9), aft=(1.6, 2.6), flare_y=5.0)
    st = h.stations(6, 4, 4)
    levels = [-2.0, -0.9, 0.35, lambda x: deck(x) - 0.9, lambda x: deck(x), lambda x: deck(x) + 0.9]
    h.skin(g, st, levels, lambda x, y, i, j: ("steel_boot", "steel_boot", "steel_hull", "steel_hull", "steel_buff" if -14 < x < 12 else "steel_hull")[j],
           stains=lambda p, side, i, j, c: tint(0.55, 0.6, 0.55) if p[1] < 0.2 else tint(0.9, 0.86, 0.82) if (i * 7 + j * 3) % 5 == 0 else 0)
    h.floor(g, st, lambda x: deck(x) + 0.05, "wood_deck_x", cols=(-1, 0, 1), edge=None, camber=0.0)
    B, D = "steel_buff", "steel_ship_dk"
    for side in (-1, 1):                                                                        # the bulwark's inner side
        e0, e1 = h.edge(st, deck, side), h.edge(st, lambda x: deck(x) + 0.9, side)
        for k in range(len(e0) - 1):
            m = (e0[k] + e0[k + 1]) / 2
            if np.linalg.norm(np.cross(e0[k + 1] - e0[k], e1[k] - e0[k])) > 1e-9:
                oriented(g, [e0[k], e0[k + 1], e1[k + 1], e1[k]], (-0.2 * m[0], 0, -m[2]), D)
    box = lambda x0, x1, y0, y1, w, col, top="wood_deck_x": S.slab(g, S.rounded(x0, x1, 2 * w, 2 * w, 0.5, 0.5, 1), y0, y1, col, "cloth", top=top)   # w: half the width
    box(-7.0, 7.5, 3.4, 6.2, 4.4, "steel_white")
    box(-4.5, 6.2, 6.2, 8.5, 3.6, "steel_white")
    box(1.6, 5.8, 8.5, 10.8, 3.2, B)
    S.slab(g, S.rounded(1.2, 6.4, 7.2, 7.2, 0.5, 0.5, 1), 10.8, 11.0, "steel_white", "cloth", top=D)
    box(-31.0, -25.5, 4.3, 6.8, 3.0, "steel_white")
    for x0, x1, y0, y1, w in ((1.62, 5.78, 9.3, 10.2, 3.24), (-4.6, 6.24, 7.0, 7.6, 3.64), (-7.1, 7.54, 4.5, 5.1, 4.44)):               # rows of windows and ports
        for s in (-1, 1):
            n = int((x1 - x0) / 1.4)
            for k in range(n):
                x = x0 + 0.5 + (x1 - x0 - 1.0) * (k + 0.5) / n
                qbox(g, (x, (y0 + y1) / 2, s * w), (0.7, y1 - y0, 0.04), "window", "cloth", "Z" if s > 0 else "z")
    qbox(g, (5.82, 9.75, 0), (0.04, 0.9, 5.4), "window", "cloth", "X")
    lathe(g, (-1.2, 8.4, 0), [(1.35, 0.0), (1.3, 4.6)], B, "cloth", sides=10, axis=(-0.05, 1, 0))
    lathe(g, (-1.43, 13.0, 0), [(1.3, 0.0), (1.29, 1.1)], "steel_red", "cloth", sides=10, axis=(-0.05, 1, 0))
    lathe(g, (-1.485, 14.1, 0), [(1.29, 0.0), (1.28, 1.2), (1.1, 1.2), (1.1, 0.4), (0.0, 0.4)], "black", "cloth", sides=10, axis=(-0.05, 1, 0))
    with polygonal():
        for x, top in ((17.5, 19.0), (-17.5, 18.0)):
            rod(g, (x, deck(x), 0), (x, top, 0), 0.26, B, "cloth", sides=6, caps=True, r1=0.1)
            beam(g, (x, top - 5.5, -1.5), (x, top - 5.5, 1.5), 0.24, 0.24, B, "cloth", bevel=0)
            for q in (-1, 1):
                rod(g, (x + q * 0.4, deck(x) + 1.6, 0), (x + q * 7.6, deck(x) + 7.0, q * 0.8), 0.15, B, "cloth", sides=4)
                rod(g, (x, top - 5.4, 0), (x + q * 7.6, deck(x) + 7.0, q * 0.8), 0.04, D, "cloth", sides=3)
                rod(g, (x, top - 5.2, 0), (x + 0.4, deck(x), q * 4.6), 0.04, D, "cloth", sides=3)
            for q in (-5.2, 5.2):
                bbox(g, (x + q, deck(x) + 0.75, 0), (5.4, 1.5, 4.8), D, "cloth", 0.0, "xXYzZ")
                bbox(g, (x + q, deck(x) + 1.6, 0), (5.2, 0.25, 4.6), "canvas_tarp", "cloth", 0.0, "xXYzZ")
        rod(g, (17.5, 18.8, 0), (33.6, 6.6, 0), 0.03, D, "cloth", sides=3)
        rod(g, (17.5, 18.8, 0), (-17.5, 17.8, 0), 0.03, D, "cloth", sides=3)
        rod(g, (-17.5, 17.8, 0), (-34.0, 6.0, 0), 0.03, D, "cloth", sides=3)
    for x in (-3.4, 0.6):                                                                                                                  # boats
        for s in (-1, 1):
            loft(g, [[v3(x + dx, 9.3 + dy, s * 3.5 + dz * w) for dy, dz in ((0.5, -1), (-0.1, -0.7), (-0.35, 0), (-0.1, 0.7), (0.5, 1), (0.62, 0))] for dx, w in ((-1.7, 0.1), (-0.9, 0.62), (0.9, 0.62), (1.7, 0.1))], "steel_white", "cloth", smooth=True)
    save("far_ship", g, shade=dict(voxel=0.45, reach=6.0, floor=0.42, strength=1.0, mottle=0.12))


MODELS = [bollard, quay_fender, quay_ladder, fish_crates, net_rack, cable_drum, buoys, anchor_old, signal_mast, breakwater, lobster_pots, far_ship]
