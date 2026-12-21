"""Characters of "Red Banner": geometry, skeletons and animations.

Conventions (glTF space): characters face +Z, +X is the character's LEFT,
Y is up. Euler angles are degrees, R = Ry @ Rx @ Rz.
  * limbs: X < 0 swings an arm/leg forward, knee bend = shin X > 0,
    elbow bend = forearm X < 0; right arm sideways = Z < 0, left = Z > 0.
  * Y > 0 turns towards the character's left.
  * "weapon@aim" = (yaw, pitch, roll) of the weapon in hips space:
    yaw > 0 left, pitch < 0 up, roll spins the blade around the shaft.
  * "ikL" = (weight, distance along the weapon, -) puts the left hand on the
    weapon shaft with two-bone IK.
"""
import math
from contextlib import contextmanager

import numpy as np

import glb
from glb import Anim, Geo, Skeleton, Track, normalize, rot_x, rot_y, rot_z, v3

# ---------------------------------------------------------------------------
# Skeleton
# ---------------------------------------------------------------------------

JOINTS = [
    ("hips", None, (0, 0.95, 0)),
    ("spine", "hips", (0, 1.10, 0)),
    ("chest", "spine", (0, 1.27, 0)),
    ("neck", "chest", (0, 1.49, 0)),
    ("head", "neck", (0, 1.57, 0)),
    ("upperarm_L", "chest", (0.21, 1.44, 0)),
    ("forearm_L", "upperarm_L", (0.235, 1.17, 0)),
    ("hand_L", "forearm_L", (0.245, 0.93, 0)),
    ("upperarm_R", "chest", (-0.21, 1.44, 0)),
    ("forearm_R", "upperarm_R", (-0.235, 1.17, 0)),
    ("hand_R", "forearm_R", (-0.245, 0.93, 0)),
    ("weapon", "hand_R", (-0.245, 0.87, 0.0)),
    ("thigh_L", "hips", (0.10, 0.91, 0)),
    ("shin_L", "thigh_L", (0.10, 0.51, 0)),
    ("foot_L", "shin_L", (0.10, 0.10, 0)),
    ("thigh_R", "hips", (-0.10, 0.91, 0)),
    ("shin_R", "thigh_R", (-0.10, 0.51, 0)),
    ("foot_R", "shin_R", (-0.10, 0.10, 0)),
]


def make_skeleton(scale=1.0, extra=()):
    sk = Skeleton()
    for name, parent, pos in list(JOINTS) + list(extra):
        sk.add(name, parent, v3(pos) * scale)
    return sk


# ---------------------------------------------------------------------------
# Shape helpers
# ---------------------------------------------------------------------------

def _spow(v, e):
    return math.copysign(abs(v) ** e, v)


def _bump(y, c, w):
    return math.exp(-((y - c) / w) ** 2)


def sect(w, h, n=3.0, segs=8, cu=0.0, cv=0.0, phase=0.0):
    """Superellipse cross-section: list of 2D (u, v) points, w x h, centred on (cu, cv)."""
    out = []
    for j in range(segs):
        a = phase + 2 * math.pi * j / segs
        out.append((cu + w / 2 * _spow(math.cos(a), 2 / n), cv + h / 2 * _spow(math.sin(a), 2 / n)))
    return out


def stock(b, o, rows, color, butt=None, n=2.4, segs=10, butt_t=0.016):
    """Rifle stock lofted through rows (z, width, bottom, top) along the weapon axis: rounded
    sections, smoothly curving from the butt through the wrist to the fore-end; butt: colour
    of a butt plate / recoil pad behind the first row."""
    X, Y = (1, 0, 0), (0, 1, 0)
    rings = [place(o, z, sect(w, t - bt, n, segs, cv=(t + bt) / 2, phase=math.pi / segs), u=X, v=Y)
             for z, w, bt, t in rows]
    b.loft(rings, color, "weapon", cap0=butt is None, cap1=True, span=0.09)
    if butt:
        z, w, bt, t = rows[0]
        b.loft([place(o, z - dz, sect(w + g, t - bt + g, n + 0.4, segs, cv=(t + bt) / 2, phase=math.pi / segs),
                      u=X, v=Y) for dz, g in ((-0.003, 0.002), (0.0, 0.003), (butt_t * 0.8, 0.003), (butt_t, -0.004))],
               butt, "weapon", cap1=True, subdiv=0)


def place(o, t, sec, u=(0, 1, 0), v=(1, 0, 0), axis=(0, 0, 1)):
    """A 2D section placed at distance t along `axis` from o; (u, v) span the section plane."""
    o, u, v, ax = v3(o), v3(u), v3(v), v3(axis)
    return [o + ax * t + u * a + v * b for a, b in sec]


def frame(n, up=(0, 1, 0)):
    """Rotation whose local +Z is `n` and whose local +Y is as close to `up` as possible."""
    n = normalize(v3(n))
    u = v3(up) - n * float(np.dot(v3(up), n))
    if np.linalg.norm(u) < 1e-6:
        u = v3(0, 0, 1) - n * n[2]
    u = normalize(u)
    return np.column_stack([np.cross(u, n), u, n])


def axis_frame(d, out):
    """Rotation whose local +Y runs along d and whose local +Z faces `out`."""
    d = normalize(v3(d))
    n = normalize(v3(out) - d * float(np.dot(v3(out), d)))
    return np.column_stack([np.cross(d, n), d, n])


def ering(cx, y, cz, rx, rzf, rzb=None, n=2.0, segs=10):
    """Horizontal (super)ellipse ring; rzf towards +Z, rzb towards -Z."""
    rzb = rzf if rzb is None else rzb
    pts = []
    for j in range(segs):
        a = 2 * math.pi * j / segs
        c, s = math.cos(a), math.sin(a)
        pts.append(v3(cx + rx * _spow(c, 2 / n), y, cz + (rzf if s >= 0 else rzb) * _spow(s, 2 / n)))
    return pts


def pchip_slopes(xs, ys):
    """Fritsch-Carlson slopes for a monotone cubic through (xs, ys): smooth, never overshoots."""
    n = len(xs)
    if n < 2:
        return [0.0] * n
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]
    d = [(ys[i + 1] - ys[i]) / h[i] if h[i] > 1e-12 else 0.0 for i in range(n - 1)]
    m = [0.0] * n
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, n - 1):
        if d[i - 1] * d[i] <= 0:
            m[i] = 0.0
        else:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    return m


def pchip_at(xs, ys, ms, x):
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    i = 0
    while x > xs[i + 1]:
        i += 1
    h = xs[i + 1] - xs[i]
    t = (x - xs[i]) / h
    t2, t3 = t * t, t * t * t
    return ((2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * h * ms[i] + (-2 * t3 + 3 * t2) * ys[i + 1]
            + (t3 - t2) * h * ms[i + 1])


class Shape:
    """Stack of horizontal superellipse sections around a vertical axis, one row per height:
    (y, rx, rz_front, rz_back, z_centre, n_front, n_back). n=2 is an ellipse, larger is boxier.
    Between rows the values follow a smooth monotone spline, so the surface has no creases."""

    def __init__(self, rows, bumps=None):
        self.rows = sorted(rows, key=lambda r: r[0])
        # soft mounds on the front surface: (x, y, width, height above, height below, depth), mirrored in x
        self.bumps = bumps or []
        self._ys = [r[0] for r in self.rows]
        self._cols = [[r[i] for r in self.rows] for i in range(1, 7)]
        self._m = [pchip_slopes(self._ys, c) for c in self._cols]

    def at(self, y):
        R = self.rows
        if y <= R[0][0]:
            return R[0]
        if y >= R[-1][0]:
            return R[-1]
        return (y,) + tuple(pchip_at(self._ys, c, m, y) for c, m in zip(self._cols, self._m))

    def front_bump(self, x, y, inflate=0.0):
        """Extra depth of the front surface at (x, y) from the mounds (a bust). Layers worn over it
        (inflate > 0) drape a little wider and softer, like cloth stretched over the shape."""
        d = 0.0
        g = 1.0 + 3.0 * inflate
        for bx, by, wx, wu, wd, h in self.bumps:
            wy = (wu if y > by else wd) * g
            d += h * math.exp(-((abs(x) - bx) / (wx * g)) ** 2 - ((y - by) / wy) ** 2)
        return d

    def point(self, ang, y, inflate=0.0):
        _, rx, rzf, rzb, zc, nf, nb = self.at(y)
        c, s = math.cos(ang), math.sin(ang)
        e = 2.0 / (nf if s >= 0 else nb)
        rz = rzf if s >= 0 else rzb
        x = (rx + inflate) * _spow(c, e)
        z = zc + (rz + inflate) * _spow(s, e)
        if self.bumps and s > 0:
            z += self.front_bump(x, y, inflate) * min(1.0, 1.5 * _spow(s, e))
        return v3(x, y, z)

    def ring(self, y, segs=12, inflate=0.0):
        return [self.point(2 * math.pi * j / segs, y, inflate) for j in range(segs)]

    def z(self, x, y, side=1, inflate=0.0):
        """Depth of the front (side=1) or back (side=-1) surface at (x, y)."""
        _, rx, rzf, rzb, zc, nf, nb = self.at(y)
        n = nf if side > 0 else nb
        u = min(1.0, abs(x) / (rx + inflate))
        base = (1 - u ** n) ** (1 / n)
        z = zc + side * ((rzf if side > 0 else rzb) + inflate) * base
        if self.bumps and side > 0:
            z += self.front_bump(x, y, inflate) * min(1.0, 1.5 * base)
        return z

    def surf(self, x, y, side=1, inflate=0.0):
        """Point on the front/back surface and a rotation whose +Z faces out of it."""
        h = 0.004
        z = self.z(x, y, side, inflate)
        zx = (self.z(x + h, y, side, inflate) - self.z(x - h, y, side, inflate)) / (2 * h)
        zy = (self.z(x, y + h, side, inflate) - self.z(x, y - h, side, inflate)) / (2 * h)
        n = v3(-zx, -zy, 1) if side > 0 else v3(zx, zy, -1)
        return v3(x, y, z), frame(n)


TORSO = [  # y, rx, rz front, rz back, z centre, n front, n back
    # a heroic trunk: broad, deep chest and back over a defined waist, solid hips, the trapezius
    # rising in a slope to the neck (clothing is part of this surface, so it is sized for cloth)
    (0.835, 0.104, 0.06, 0.086, -0.004, 2.2, 2.4),
    (0.860, 0.146, 0.084, 0.108, 0.000, 2.4, 2.5),
    (0.890, 0.170, 0.096, 0.120, 0.000, 2.6, 2.5),
    (0.950, 0.176, 0.106, 0.124, 0.000, 2.6, 2.5),
    (1.020, 0.163, 0.106, 0.112, 0.000, 2.6, 2.6),
    (1.090, 0.150, 0.102, 0.104, 0.002, 2.6, 2.6),
    (1.170, 0.164, 0.114, 0.110, 0.004, 2.6, 2.6),
    (1.250, 0.186, 0.128, 0.120, 0.006, 2.7, 2.6),
    (1.330, 0.202, 0.136, 0.128, 0.006, 2.8, 2.7),
    (1.400, 0.212, 0.132, 0.128, 0.002, 2.9, 2.7),
    (1.452, 0.228, 0.118, 0.118, -0.004, 2.9, 2.7),
    (1.484, 0.214, 0.102, 0.104, -0.008, 2.7, 2.6),
    (1.505, 0.168, 0.084, 0.090, -0.010, 2.5, 2.5),
    (1.518, 0.100, 0.066, 0.070, -0.010, 2.2, 2.2),
]

HEAD = [  # y, rx, rz front, rz back, z centre, n front, n back
    # strong planes that hold up at a distance: a square chin, a defined jaw line turning a corner
    # under the ears, broad cheekbones, a flat forehead, a full skull behind
    (1.576, 0.030, 0.014, 0.016, 0.074, 2.6, 2.0),
    (1.590, 0.052, 0.036, 0.030, 0.054, 3.0, 2.2),
    (1.610, 0.068, 0.064, 0.050, 0.030, 3.0, 2.2),
    (1.640, 0.076, 0.084, 0.076, 0.016, 2.7, 2.0),
    (1.672, 0.084, 0.094, 0.096, 0.008, 2.8, 2.0),
    (1.705, 0.086, 0.098, 0.106, 0.004, 2.8, 2.0),
    (1.738, 0.087, 0.096, 0.108, 0.000, 2.7, 2.0),
    (1.772, 0.081, 0.086, 0.101, -0.004, 2.4, 2.0),
    (1.800, 0.062, 0.062, 0.078, -0.008, 2.1, 2.0),
    (1.815, 0.031, 0.028, 0.037, -0.010, 2.0, 2.0),
    (1.820, 0.002, 0.002, 0.002, -0.010, 2.0, 2.0),
]


def torso_shape(width=1.0, depth=1.0, female=False, belly=0.0, bust=0.0):
    rows = []
    for y, rx, rzf, rzb, zc, nf, nb in TORSO:
        if female:
            rx += 0.012 * _bump(y, 0.93, 0.07) - 0.016 * _bump(y, 1.11, 0.07) - 0.014 * _bump(y, 1.46, 0.04)
        rzf += belly * _bump(y, 1.13, 0.1)
        rows.append((y, rx * width, rzf * depth, rzb * depth, zc * depth, nf, nb))
    # a natural bust: two rounded mounds that rise gently from the upper chest and curve back in
    # underneath, set slightly apart and a little to the sides
    bumps = [(0.082 * width, 1.33, 0.052 * width, 0.09, 0.04, bust * depth)] if bust > 0 else None
    return Shape(rows, bumps)


def head_shape(jaw=1.0, female=False):
    rows = []
    for y, rx, rzf, rzb, zc, nf, nb in HEAD:
        k = min(1.0, max(0.0, (1.672 - y) / 0.062))  # 1 at the jaw, 0 from the cheekbones up
        rx *= 1 + (jaw - 1) * k
        zc += (jaw - 1) * 0.02 * k
        if female:
            rx *= 1 - 0.07 * k
            rzf *= 1 - 0.03 * k
        rows.append((y, rx, rzf, rzb, zc, nf, nb))
    return Shape(rows)


def refine_rings(R, colors, span, max_sub=4):
    """Inserts spline-interpolated rings between consecutive rings that are more than `span` apart.
    Each column of points follows a cubic through its neighbours, with tangents scaled by the
    lengths of the neighbouring spans, so uneven spacing never overshoots."""
    n = len(R)
    ns = len(R[0])
    out, oc = [], []
    for i in range(n - 1):
        dist = max(float(np.linalg.norm(R[i + 1][j] - R[i][j])) for j in range(ns))
        m = int(np.clip(math.ceil(dist / span) - 1, 0, max_sub)) if span > 0 else 0
        out.append(R[i])
        if colors:
            oc.append(colors[min(i, len(colors) - 1)])
        if m == 0:
            continue
        tans = []
        for j in range(ns):
            p1, p2 = R[i][j], R[i + 1][j]
            h1 = float(np.linalg.norm(p2 - p1))
            if i > 0:
                p0 = R[i - 1][j]
                h0 = float(np.linalg.norm(p1 - p0))
                m1 = (p2 - p0) * (h1 / max(h0 + h1, 1e-9))
            else:
                m1 = p2 - p1
            if i + 2 < n:
                p3 = R[i + 2][j]
                h2 = float(np.linalg.norm(p3 - p2))
                m2 = (p3 - p1) * (h1 / max(h1 + h2, 1e-9))
            else:
                m2 = p2 - p1
            tans.append((p1, p2, m1, m2))
        for k in range(1, m + 1):
            t = k / (m + 1)
            t2, t3 = t * t, t * t * t
            a, b, c, d = 2 * t3 - 3 * t2 + 1, t3 - 2 * t2 + t, -2 * t3 + 3 * t2, t3 - t2
            out.append([a * p1 + b * m1 + c * p2 + d * m2 for p1, p2, m1, m2 in tans])
            if colors:
                oc.append(colors[min(i, len(colors) - 1)])
    out.append(R[-1])
    return out, (oc if colors else None)


def _hermite_path(P, S, s):
    """Point at arc parameter s on a smooth curve through P (parameters S)."""
    n = len(P)
    if s <= S[0]:
        return P[0]
    if s >= S[-1]:
        return P[-1]
    i = 0
    while s > S[i + 1]:
        i += 1

    def tan(k):
        a, b = max(k - 1, 0), min(k + 1, n - 1)
        return (P[b] - P[a]) / max(S[b] - S[a], 1e-9)
    h = S[i + 1] - S[i]
    t = (s - S[i]) / h
    t2, t3 = t * t, t * t * t
    return ((2 * t3 - 3 * t2 + 1) * P[i] + (t3 - 2 * t2 + t) * h * tan(i) + (-2 * t3 + 3 * t2) * P[i + 1]
            + (t3 - t2) * h * tan(i + 1))


def axis_rings(secs, segs, ds, side=(1, 0, 0), cap0=None, cap1=None, depth0=None, depth1=None, n_cap=3,
               phase=0.0, breaks=()):
    """Rings of an organic tube along a path, resampled every ~ds.

    secs: [(p, rx, rz, ox, oz[, n]), ...]: p on the path (e.g. a bone axis), rx across `side`, rz
    across both, (ox, oz) shift the section off the path (a calf behind the shin bone, a kneecap in
    front), n = superellipse power. Path, radii and offsets are smooth splines through the sections.
    cap0/cap1: "round" adds domed rings (to a pole) beyond that end.
    Returns (rings, s_values) - s is the arc parameter of each ring (caps lie beyond 0 / the end)."""
    P = [v3(q[0]) for q in secs]
    vals = [[float(x) for x in q[1:5]] + [float(q[5]) if len(q) > 5 else 2.0] for q in secs]
    S = [0.0]
    for i in range(1, len(P)):
        S.append(S[-1] + max(float(np.linalg.norm(P[i] - P[i - 1])), 1e-6))
    L = S[-1]
    cols = [[v[k] for v in vals] for k in range(5)]
    ms = [pchip_slopes(S, c) for c in cols]
    N = max(1, int(math.ceil(L / ds)))
    svals = [L * k / N for k in range(N + 1)]
    for b in breaks:  # put a ring exactly on each break (a colour boundary, say)
        if 0.0 < b < L:
            k = min(range(len(svals)), key=lambda q: abs(svals[q] - b))
            if 0 < k < len(svals) - 1 and abs(svals[k] - b) < ds * 0.5:
                svals[k] = b
            else:
                svals.append(b)
    svals = sorted(set(svals))
    pts = [_hermite_path(P, S, s) for s in svals]
    sd = v3(side)

    def frame_at(i):
        d = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
        t = normalize(d)
        x = sd - t * float(np.dot(sd, t))
        if np.linalg.norm(x) < 1e-6:
            alt = v3(0, 0, 1) if abs(t[2]) < 0.9 else v3(1, 0, 0)
            x = alt - t * float(np.dot(alt, t))
        x = normalize(x)
        return t, x, np.cross(t, x)

    def ring(c, x, z, rx, rz, pw):
        e = 2.0 / pw
        out = []
        for j in range(segs):
            a = phase + 2 * math.pi * j / segs
            ca, sa = math.cos(a), math.sin(a)
            out.append(c + x * rx * _spow(ca, e) + z * rz * _spow(sa, e))
        return out

    rings, rs = [], []
    ends = []
    for i, s in enumerate(svals):
        rx, rz, ox, oz, pw = [pchip_at(S, c, m, s) for c, m in zip(cols, ms)]
        t, x, z = frame_at(i)
        c = pts[i] + x * ox + z * oz
        rings.append(ring(c, x, z, max(rx, 1e-5), max(rz, 1e-5), pw))
        rs.append(s)
        ends.append((c, t, x, z, rx, rz, pw))
    for end, cap, depth in ((0, cap0, depth0), (1, cap1, depth1)):
        if cap != "round":
            continue
        c, t, x, z, rx, rz, pw = ends[0] if end == 0 else ends[-1]
        dirn = -t if end == 0 else t
        dp = depth if depth is not None else min(rx, rz) * 0.9
        extra, es = [], []
        for m in range(1, n_cap):
            ph = math.pi / 2 * m / n_cap
            extra.append(ring(c + dirn * dp * math.sin(ph), x, z, rx * math.cos(ph), rz * math.cos(ph), pw))
            es.append((-1 if end == 0 else 1) * dp * math.sin(ph) + (0.0 if end == 0 else L))
        extra.append([c + dirn * dp] * segs)
        es.append((-dp if end == 0 else L + dp))
        if end == 0:
            rings = extra[::-1] + rings
            rs = es[::-1] + rs
        else:
            rings = rings + extra
            rs = rs + es
    return rings, rs


def dring(cx, y0, z, hw, h, segs, n_top=2.4, under=0.01, ox=0.0):
    """D-shaped section across a foot / shoe at depth z: arched top above y0, a flat underside
    (most of the points go to the arch, the underside is hidden in the sole)."""
    nt = segs - 3
    pts = []
    for j in range(nt + 1):
        a = math.pi * j / nt
        c, s = math.cos(a), math.sin(a)
        pts.append(v3(cx + ox + hw * _spow(c, 2 / n_top), y0 + h * _spow(s, 2 / n_top), z))
    for f in (-0.55, 0.55):
        pts.append(v3(cx + ox + hw * f, y0 - under, z))
    return pts


class Prof:
    """Smooth cross-section profile of a limb: rows (u, rx, rz, ox, oz), u = segment index + t."""

    def __init__(self, rows):
        self.rows = rows
        self.u = [r[0] for r in rows]
        self.cols = [[r[k] for r in rows] for k in range(1, 5)]
        self.m = [pchip_slopes(self.u, c) for c in self.cols]

    def at(self, u):
        return [pchip_at(self.u, c, m, u) for c, m in zip(self.cols, self.m)]

    def extent(self, u):
        rx, rz, ox, oz = self.at(u)
        return max(rx + abs(ox), rz + abs(oz))


# Limb cross-sections (before arm_r / leg_r scaling). u = 0..1 upper arm (shoulder -> elbow),
# 1..2 forearm (elbow -> wrist); for the leg 0..1 thigh, 1..2 shin. rx is the width across the
# body, rz the depth, (ox, oz) shift the section outwards / forwards (ox is mirrored per side).
ARM = Prof([
    (-0.06, 0.046, 0.056, -0.012, 0.000),  # top of the shoulder, rounding into the trapezius
    (0.04, 0.066, 0.072, 0.008, 0.002),    # deltoid cap, standing out past the shoulder line
    (0.20, 0.074, 0.075, 0.016, 0.004),
    (0.42, 0.062, 0.067, 0.008, 0.006),    # biceps / triceps
    (0.66, 0.058, 0.064, 0.004, 0.006),
    (0.88, 0.052, 0.056, 0.002, 0.001),
    (1.00, 0.050, 0.052, 0.000, -0.004),   # elbow
    (1.14, 0.056, 0.057, 0.000, -0.002),
    (1.32, 0.058, 0.057, 0.002, 0.000),    # forearm muscles
    (1.60, 0.048, 0.051, 0.000, 0.000),
    (1.88, 0.038, 0.044, 0.000, 0.000),
    (2.00, 0.035, 0.041, 0.000, 0.000),    # wrist (flatter than deep)
    (2.08, 0.034, 0.040, 0.000, 0.000),
])
LEG = Prof([
    (-0.11, 0.076, 0.082, 0.004, 0.000),
    (0.00, 0.098, 0.098, 0.010, 0.004),    # hip / greater trochanter
    (0.22, 0.100, 0.100, 0.006, 0.006),
    (0.46, 0.092, 0.094, 0.002, 0.008),    # quadriceps
    (0.70, 0.080, 0.083, 0.000, 0.008),
    (0.90, 0.071, 0.073, 0.000, 0.006),
    (1.00, 0.068, 0.071, 0.000, 0.008),    # knee (kneecap in front)
    (1.12, 0.066, 0.068, 0.000, 0.000),
    (1.30, 0.069, 0.077, 0.000, -0.012),   # calf
    (1.55, 0.061, 0.066, 0.000, -0.008),
    (1.80, 0.054, 0.057, 0.000, -0.002),
    (2.00, 0.050, 0.052, 0.000, 0.000),    # ankle: the trouser leg, not the bone
])

# A jacket sleeve: the same arm with cloth standing off it - it bridges the elbow instead of
# following its dip, hangs loose over the forearm and gathers into the cuff at the wrist.
SLEEVE = Prof([
    (-0.06, 0.046, 0.056, -0.012, 0.000),
    (0.04, 0.066, 0.072, 0.008, 0.002),
    (0.20, 0.074, 0.076, 0.016, 0.004),
    (0.42, 0.066, 0.070, 0.010, 0.006),
    (0.66, 0.063, 0.067, 0.006, 0.006),
    (0.88, 0.061, 0.063, 0.004, 0.002),    # bridging the elbow
    (1.00, 0.060, 0.061, 0.002, -0.002),
    (1.14, 0.061, 0.062, 0.002, -0.002),
    (1.32, 0.061, 0.061, 0.002, 0.000),
    (1.58, 0.057, 0.059, 0.000, 0.000),    # loose over the forearm
    (1.78, 0.052, 0.055, 0.000, 0.000),
    (1.90, 0.042, 0.047, 0.000, 0.000),    # gathered into the cuff
    (2.00, 0.037, 0.043, 0.000, 0.000),
    (2.08, 0.036, 0.042, 0.000, 0.000),
])

# Body mass. Every limb and the trunk are drawn heavier than life about their own bones, the way
# heads are drawn larger (CharGeo warps): everything bound to a bone - the limb, its sleeve, cuffs,
# armour, pads and holsters - grows with it, so layers keep their order. Per part: (across, depth)
# scale near the root and at the far end of the bone, and how much of the growth goes outwards
# (away from the body: the inside of an arm or thigh keeps its clearance from the trunk or the
# other leg). Items standing off the surface move out with it instead of being stretched.
LIMB_BULK = {
    "upperarm": ((1.35, 1.35), (1.35, 1.35), 0.8),
    "forearm": ((1.35, 1.35), (1.14, 1.14), 0.8),
    "thigh": ((1.26, 1.3), (1.26, 1.3), 0.5),
    "shin": ((1.3, 1.3), (1.08, 1.08), 0.3),
}
# trunk: (y, across, depth) - a deeper chest and back, broader ribs and waist; nothing at the
# base of the neck, where collars and scarves meet the unchanged neck
TRUNK_BULK = [(0.80, 1.08, 1.12), (0.95, 1.08, 1.12), (1.05, 1.1, 1.13), (1.20, 1.12, 1.14), (1.30, 1.15, 1.15),
              (1.42, 1.15, 1.14), (1.465, 1.09, 1.08), (1.505, 1.0, 1.0)]


def _sat(u):
    """Growth taken by a point at normalised distance u from a bone (1 = the limb's surface):
    proportional inside the limb, levelling off past it."""
    if u <= 0.85:
        return u
    return 0.85 + 0.35 * (1.0 - math.exp(-(u - 0.85) / 0.35))


def _smooth(x, a, b):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


# the old radius tables, now the outer extent of the profiles (bands and armour use them)
UPPERARM = [(t, ARM.extent(t)) for t in (0.0, 0.25, 0.5, 0.75, 1.0)]
FOREARM = [(t, ARM.extent(1.0 + t)) for t in (0.0, 0.15, 0.3, 0.5, 0.75, 1.0)]
THIGH = [(t, LEG.extent(t)) for t in (0.0, 0.25, 0.5, 0.75, 1.0)]
SHIN = [(t, LEG.extent(1.0 + t)) for t in (0.0, 0.15, 0.3, 0.5, 0.75, 1.0)]


def prof_r(prof, t):
    for (t0, r0), (t1, r1) in zip(prof, prof[1:]):
        if t <= t1:
            return r0 + (r1 - r0) * max(0.0, t - t0) / (t1 - t0)
    return prof[-1][1]


def thigh_flare(t, thigh_r):
    """Extra width of breeches / baggy trousers over the upper thigh (t along the thigh)."""
    if t > 1.0:
        return 1.0
    return 1.0 + (thigh_r - 1.0) * math.exp(-((t - 0.38) / 0.3) ** 2)


# Boot upper: sections along the foot (z, half width, height of the arch above the sole). Chunky
# work / service boots: a broad, high toe box and a solid heel. The length must not change (the
# exporter measures the ground speed of a run from the soles).
BOOT = [(-0.103, 0.032, 0.056), (-0.094, 0.050, 0.100), (-0.07, 0.058, 0.146), (-0.035, 0.060, 0.168),
        (0.0, 0.060, 0.172), (0.035, 0.062, 0.150), (0.075, 0.066, 0.112), (0.118, 0.065, 0.088),
        (0.158, 0.058, 0.074), (0.183, 0.046, 0.062), (0.197, 0.028, 0.048)]
# Sole: (z, half width, thickness) - the heel block is thicker. This is the tread the feet stand on
# (the exporter grounds the runs and measures their speed from it), so it keeps its shape.
SOLE_SECS = [(-0.107, 0.026, 0.04), (-0.098, 0.041, 0.042), (-0.072, 0.047, 0.042), (-0.042, 0.046, 0.041),
             (-0.024, 0.044, 0.027), (0.02, 0.046, 0.022), (0.08, 0.056, 0.022), (0.13, 0.054, 0.022),
             (0.17, 0.047, 0.021), (0.192, 0.035, 0.02), (0.204, 0.018, 0.018)]
# Welt: a thick sole standing out round the upper, seated WELT_Y above the tread (so it never
# touches the floor first, however the foot rolls in a stride): what makes the boots read chunky
WELT_Y = 0.014
WELT_SECS = [(-0.107, 0.036, 0.044), (-0.098, 0.054, 0.046), (-0.072, 0.062, 0.046), (-0.042, 0.061, 0.045),
             (-0.024, 0.058, 0.026), (0.02, 0.060, 0.02), (0.08, 0.071, 0.02), (0.13, 0.070, 0.02),
             (0.17, 0.062, 0.019), (0.192, 0.048, 0.017), (0.204, 0.026, 0.014)]


HAND_K = 1.18  # hands drawn bigger than life, so they read at a distance

RIBBON = [(1.0, 0.0), (0.8, 1.0), (-0.8, 1.0), (-1.0, 0.0), (-0.8, -1.0), (0.8, -1.0)]  # strap section

# per skin tone: the shade of its creases (lid folds, ear hollows, lines), lips and stubble
SKIN_TONES = {
    "skin": {"crease": "skin_crease", "lip": "lip", "stubble": "stubble"},
    "skin_dark": {"crease": "skin_dark_crease", "lip": "lip_dark", "stubble": "stubble_dark"},
    "skin_pale": {"crease": "skin_pale_crease", "lip": "lip_pale", "stubble": "stubble_pale"},
}
# eye colours named after the hair / old dot colours they replace
IRIS = {"black": "iris_brown", "hair": "iris_brown", "hair_grey": "iris_grey", "steel_dark": "iris_grey"}
# the shade a garment's folds, seams and creases take (no entry: the garment gets none)
FOLD = {c: c + "_fold" for c in ("olive", "brown", "cream", "denim", "khaki", "grey", "charcoal", "uniform",
                                  "uniform_dark", "red", "red_dark", "asbestos", "camo", "stripe_grey",
                                  "stripe_white", "leather", "army", "olive_dark", "brown_dark")}
FOLD["black"] = "black_sheen"
FOLD["camo_dark"] = "olive_dark_fold"
FOLD["asbestos_dark"] = "asbestos_fold"
# hair: a lighter shade for the raised locks, a darker one for the roots
HAIR_SHADES = {"hair": ("hair_hi", "hair_lo"), "hair_red": ("hair_red_hi", "hair_red_lo"),
               "hair_grey": ("hair_grey_hi", "hair_grey_lo")}
# cloth rubbed pale where it wears through (the knees of work trousers)
WORN = {"denim": "denim_worn", "khaki": "khaki_worn", "leather": "leather_worn", "brown": "leather_worn"}
FOLD["greatcoat"] = "greatcoat_fold"
FOLD["breeches"] = "breeches_fold"
# the fighters' outfit colours (glb.OUTFITS) fold, seam and wear like the colours they start as
for _fid in glb.OUTFITS:
    _oc = glb.outfit_colors(_fid)
    for _src, _new in _oc.items():
        if _src in FOLD:
            FOLD[_new] = _oc.get(FOLD[_src], FOLD[_src])
        if _src in WORN:
            WORN[_new] = _oc.get(WORN[_src], WORN[_src])


def outfit(fid):
    """Colour lookup for a fighter's garments: outfit("mara")("olive") -> "mara_main" (any colour that is
    not one of the fighter's outfit colours is returned as it is)."""
    oc = glb.outfit_colors(fid)
    return lambda c: oc.get(c, c)


def skirt_ring(sx, cx, y, rx, rzf, rzb, segs):
    """Section of one half of a coat skirt: rounded on the outside, squarer on the inside so the
    two halves meet flat down the middle like the panels of a coat, not like trouser legs."""
    pts = []
    for j in range(segs):
        a = 2 * math.pi * j / segs
        c, s = math.cos(a), math.sin(a)
        n = 3.6 if c * sx < 0 else 2.4
        pts.append(v3(sx * cx + rx * _spow(c, 2 / n), y, (rzf if s >= 0 else rzb) * _spow(s, 2 / n)))
    return pts


def skirt_point(rows, sx, y, ang, out=0.0):
    """Point on a skirt half (rows as in Body.skirt) at height y and angle ang (degrees, 90 = front)."""
    ys = [r[0] for r in rows]
    if ys[0] > ys[-1]:
        rows = rows[::-1]
        ys = ys[::-1]
    vals = [float(np.interp(y, ys, [r[k] for r in rows])) for k in range(1, 5)]
    cx, rx, rzf, rzb = vals
    a = math.radians(ang)
    c, s = math.cos(a), math.sin(a)
    n = 3.6 if c * sx < 0 else 2.4
    return v3(sx * cx + (rx + out) * _spow(c, 2 / n), y, ((rzf if s >= 0 else rzb) + out) * _spow(s, 2 / n))


class CharGeo(Geo):
    """Geo that warps the vertices bound to some joints as they are added: warps[joint index] =
    fn(position) -> position. Used to draw every head (hair, hats and masks included) a little
    larger than life about the head joint, so faces and headgear read at a distance."""

    def __init__(self):
        super().__init__()
        self.warps = {}
        self.pin = None  # while set (a point): warped bones carry their geometry rigidly (Body.rigid)

    def tri(self, a, b, c, color, joint=0, mat="cloth", uvs=None, normals=None):
        if not self.warps:
            return super().tri(a, b, c, color, joint, mat, uvs, normals)
        R = self.xf_stack[-1][0]
        a, b, c = self._xf(a), self._xf(b), self._xf(c)
        joints = joint if isinstance(joint, (list, tuple)) else (joint, joint, joint)
        js = tuple(jt(p) if callable(jt) else jt for p, jt in zip((a, b, c), joints))
        if self.pin is not None:
            pts = [p + (self.warps[j](self.pin) - self.pin) if j in self.warps else p for p, j in zip((a, b, c), js)]
        else:
            pts = [self.warps[j](p) if j in self.warps else p for p, j in zip((a, b, c), js)]
        if normals is not None:
            normals = tuple(R @ v3(x) for x in normals)
        self.xf_stack.append((np.eye(3), np.zeros(3)))
        try:
            super().tri(pts[0], pts[1], pts[2], color, js, mat, uvs, normals)
        finally:
            self.xf_stack.pop()


HEAD_K = 1.1  # heads (and everything worn on them) a tenth larger than life


class Body:
    """Helper that places geometry relative to (scaled) joint positions."""

    def __init__(self, sk: Skeleton, scale=1.0, hi=False, head_k=None):
        self.sk = sk
        self.s = scale
        self.hi = hi  # heroes and bosses get rounder silhouettes (more segments)
        self.g = CharGeo()
        self.head_k = HEAD_K if head_k is None else head_k
        if "head" in sk.gpos and "upperarm_L" in sk.gpos and self.head_k != 1.0:
            pivot = v3(0.0, float(sk.gpos["head"][1]), 0.0)
            k = self.head_k
            self.g.warps[sk.idx("head")] = lambda p, c=pivot, k=k: c + (p - c) * k
        self.ts = torso_shape()
        self.hs = head_shape()
        self.arm_r = self.leg_r = self.thigh_r = 1.0
        self._bumps = []
        self.bulk = 1.0  # how much of the extra body mass this figure takes (athletic < 1 < heavy)
        self.limb_bulk = {}  # per limb bone ("forearm_L"): a share of that, blended in at the joint
        self.sleeved = False  # cloth sleeves to the wrist (limbs() sets it)
        if all(f"{q}_L" in sk.gpos for q in ("upperarm", "forearm", "hand", "thigh", "shin", "foot")):
            for side in ("L", "R"):
                for part in ("upperarm", "forearm", "thigh", "shin"):
                    self.g.warps[sk.idx(f"{part}_{side}")] = (lambda p, side=side, part=part:
                                                              self._limb_warp(p, side, part))
            trunk, std = {"hips", "spine", "chest"}, {j[0] for j in JOINTS}
            for name in sk.names:  # the trunk and anything hanging off it (scarf tails)
                q = name
                while q not in trunk and q not in std and sk.parent[q] is not None:
                    q = sk.parent[q]
                if q in trunk:
                    self.g.warps[sk.idx(name)] = self._trunk_warp

    def J(self, name):
        return self.sk.idx(name)

    @contextmanager
    def rigid(self, anchor):
        """Geometry made inside the block keeps its shape: a bone drawn heavier (or the larger
        head) carries it along by the displacement of `anchor` - a point on the surface it is
        strapped to - instead of reshaping it (a shield on a forearm)."""
        old = self.g.pin
        self.g.pin = self.sc(anchor)
        try:
            yield
        finally:
            self.g.pin = old

    def arm_prof(self):
        return SLEEVE if self.sleeved else ARM

    def _limb_warp(self, p, side, part):
        """Where a point bound to a limb bone ends up once the limb is drawn heavier (LIMB_BULK)."""
        a, b = {"upperarm": ("upperarm", "forearm"), "forearm": ("forearm", "hand"), "thigh": ("thigh", "shin"),
                "shin": ("shin", "foot")}[part]
        sc = self.s
        A, B = self.P(f"{a}_{side}") / sc, self.P(f"{b}_{side}") / sc
        q0 = v3(p) / sc
        sx = 1 if side == "L" else -1
        L = float(np.linalg.norm(B - A))
        d = (B - A) / L
        x = normalize(v3(1, 0, 0) - d * d[0])
        z = np.cross(d, x)
        q = q0 - A
        t = float(np.dot(q, d)) / L
        arm = part in ("upperarm", "forearm")
        prof = self.arm_prof() if arm else LEG
        k = self.arm_r if arm else self.leg_r
        u = (0.0 if part in ("upperarm", "thigh") else 1.0) + min(1.05, max(-0.1, t))
        rx, rz, ox, oz = prof.at(u)
        if part == "thigh":
            f = thigh_flare(min(1.0, max(0.0, t)), self.thigh_r)
            rx, rz = rx * f, rz * f
        rx, rz, cx, cz = rx * k, rz * k, sx * ox * k, oz * k
        (kx0, kz0), (kx1, kz1), out = LIMB_BULK[part]
        w = _smooth(t, 0.55, 0.92) if part in ("forearm", "shin") else 0.0
        bulk = self.limb_bulk.get(f"{part}_{side}", 1.0)
        child = {"upperarm": "forearm", "thigh": "shin"}.get(part)
        if child:  # the upper bone tapers to the lower one's share at the joint
            bulk += (self.limb_bulk.get(f"{child}_{side}", 1.0) - bulk) * _smooth(t, 0.5, 1.0)
        bulk *= self.bulk
        kx = 1.0 + (kx0 + (kx1 - kx0) * w - 1.0) * bulk
        kz = 1.0 + (kz0 + (kz1 - kz0) * w - 1.0) * bulk
        qx, qz = float(np.dot(q, x)) - cx, float(np.dot(q, z)) - cz
        un = math.hypot(qx / rx, qz / rz)
        g = _sat(un) / un if un > 1e-6 else 1.0
        # the outward part of the growth: fades out towards the hand / foot, which stay put
        fade = {"upperarm": 1.0, "forearm": 1.0 - _smooth(t, 0.2, 0.85), "thigh": 1.0,
                "shin": 1.0 - _smooth(t, 0.2, 0.8)}[part]
        shift = sx * out * (kx - 1.0) * rx * fade
        q1 = q0 + x * (qx * (kx - 1.0) * g + shift) + z * (qz * (kz - 1.0) * g)
        if part == "thigh":  # round the hips, blend into the trunk's growth so skirts stay whole
            wt = _smooth(q0[1], 0.80, 0.90)
            if wt > 0.0:
                q1 = q1 * (1.0 - wt) + self._trunk_warp(p) / sc * wt
        return q1 * sc

    def _trunk_warp(self, p):
        """Where a point bound to the trunk ends up once the chest, waist and hips are drawn
        heavier (TRUNK_BULK)."""
        sc = self.s
        q = v3(p) / sc
        ys = [r[0] for r in TRUNK_BULK]
        kx = 1.0 + (float(np.interp(q[1], ys, [r[1] for r in TRUNK_BULK])) - 1.0) * self.bulk
        kz = 1.0 + (float(np.interp(q[1], ys, [r[2] for r in TRUNK_BULK])) - 1.0) * self.bulk
        if kx == 1.0 and kz == 1.0:
            return v3(p)
        _, rx, rzf, rzb, zc, _, _ = self.ts.at(min(max(q[1], 0.84), 1.5))
        qx, qz = q[0], q[2] - zc
        un = math.hypot(qx / rx, qz / (rzf if qz >= 0 else rzb))
        g = _sat(un) / un if un > 1e-6 else 1.0
        return v3(qx * (1.0 + (kx - 1.0) * g), q[1], zc + qz * (1.0 + (kz - 1.0) * g)) * sc

    def head_warp(self, p):
        """Where a point modelled on the head (unscaled coordinates) ends up once the head is
        drawn larger: for items on other bones that must meet the face (a whistle at the lips)."""
        fn = self.g.warps.get(self.J("head")) if "head" in self.sk.gpos else None
        return fn(self.sc(p)) / self.s if fn else v3(p)

    def P(self, name):
        return self.sk.gpos[name]

    def sc(self, p):
        return v3(p) * self.s

    # convenience wrappers taking unscaled coordinates
    def _round(self, fn, *a, **kw):
        """Calls a round Geo primitive with the edge length that suits this body: the automatic
        tessellation of round parts is a little coarser for the rank and file than for heroes."""
        old = dict(glb.DETAIL)
        glb.DETAIL.update({"edge": 0.026, "max_sides": 32} if self.hi else {"edge": 0.032, "max_sides": 24})
        try:
            return fn(*a, **kw)
        finally:
            glb.DETAIL.update(old)

    def box(self, c, size, color, joint, mat="cloth", **kw):
        """Small box with softly bevelled edges (nothing on a character is cut razor-sharp)."""
        self.rbox(c, size, color, joint, mat, bevel=min(min(size) * 0.3, 0.005), **kw)

    def tube(self, a, b, r0, r1, color, joint, mat="cloth", **kw):
        self._round(self.g.tube, self.sc(a), self.sc(b), r0 * self.s, r1 * self.s, color, self.J(joint), mat, **kw)

    def sphere(self, c, radii, color, joint, mat="cloth", **kw):
        r = radii if hasattr(radii, "__len__") else (radii,) * 3
        self._round(self.g.sphere, self.sc(c), [x * self.s for x in r], color, self.J(joint), mat, **kw)

    def cone(self, a, b, r, color, joint, mat="cloth", **kw):
        self._round(self.g.cone, self.sc(a), self.sc(b), r * self.s, color, self.J(joint), mat, **kw)

    def blade(self, a, b, w, t, color, joint, mat="metal", **kw):
        if "tip_len" in kw:
            kw["tip_len"] *= self.s
        self.g.blade(self.sc(a), self.sc(b), w * self.s, t * self.s, color, self.J(joint), mat, **kw)

    def rbox(self, c, size, color, joint, mat="cloth", bevel=0.02, **kw):
        self.g.rbox(self.sc(c), [x * self.s for x in size], color, self.J(joint), mat, bevel=bevel * self.s, **kw)

    def lathe(self, base, axis, prof, color, joint, mat="cloth", **kw):
        """profile (radius, height) pairs, walked with the outside on the right (bottom to top)."""
        self._round(self.g.lathe, self.sc(base), v3(axis), [(r * self.s, h * self.s) for r, h in prof], color,
                    self.J(joint), mat, **kw)

    def capsule(self, a, b, r0, r1, color, joint, mat="cloth", **kw):
        self._round(self.g.capsule, self.sc(a), self.sc(b), r0 * self.s, r1 * self.s, color, self.J(joint), mat,
                    **kw)

    def revolve(self, base, axis, prof, color, joint, mat="cloth", segs=16, colors=None, phase=0.0):
        """Surface of revolution with exactly `segs` sides (a lathe whose tessellation is chosen
        here, not from its size): prof [(radius, height), ...]; radius 0 closes it in a pole."""
        base, ax = v3(base), normalize(v3(axis))
        h = v3(1, 0, 0) if abs(ax[0]) < 0.9 else v3(0, 0, 1)
        u = normalize(h - ax * float(np.dot(h, ax)))
        w = np.cross(ax, u)
        dirs = [u * math.cos(phase + 2 * math.pi * j / segs) + w * math.sin(phase + 2 * math.pi * j / segs)
                for j in range(segs)]
        rings = [[base + ax * hh + d * r for d in dirs] for r, hh in prof]
        self.loft(rings, color, joint, mat, colors=colors, subdiv=0)

    def ball(self, c, radii, color, joint, mat="cloth", rings=4, segs=8):
        self.sphere(c, radii, color, joint, mat, rings=rings, segs=segs, smooth=True)

    def loft(self, rings, color, joint, mat="cloth", smooth=True, cap0=False, cap1=False, colors=None,
             subdiv="auto", span=0.03):
        """Skin through closed rings of points (all the same length). Smooth normals from the grid;
        a ring collapsed to one point closes the surface like a pole. colors: one per band.
        Smooth lofts get spline-interpolated rings wherever two rings are more than `span` apart
        (subdiv: "auto" = up to 4 extra rings per span, an int = at most that many, 0 = none).
        joint: a bone name, or a callable(scaled position) -> bone index."""
        R = [[self.sc(p) for p in r] for r in rings]
        if smooth and subdiv and len(R) > 2 and not callable(colors):
            R, colors = refine_rings(R, colors, span * self.s, 4 if subdiv == "auto" else int(subdiv))
        nr, ns = len(R), len(R[0])
        C = [sum(r) / ns for r in R]
        J = joint if callable(joint) else self.J(joint)
        T = [[(R[i][(j + 1) % ns] - R[i][(j - 1) % ns], R[min(i + 1, nr - 1)][j] - R[max(i - 1, 0)][j])
              for j in range(ns)] for i in range(nr)]
        # winding: compare each ring's vector area with the direction the rings advance in
        sgn = 0.0
        for i in range(nr):
            A = sum((np.cross(R[i][j] - C[i], R[i][(j + 1) % ns] - C[i]) for j in range(ns)), v3(0, 0, 0))
            sgn += float(np.dot(A, C[min(i + 1, nr - 1)] - C[max(i - 1, 0)]))
        sgn = 1.0 if sgn >= 0 else -1.0
        N = []
        for i in range(nr):
            row = []
            for j in range(ns):
                ta, tb = T[i][j]
                if np.linalg.norm(ta) < 1e-7:  # pole
                    n = R[i][j] - C[i - 1 if i > 0 else 1]
                else:
                    n = np.cross(ta, tb) * sgn
                row.append(normalize(n))
            N.append(row)
        for i in range(nr - 1):
            col = colors[i] if colors and not callable(colors) else color
            for j in range(ns):
                k = (j + 1) % ns
                pts = [R[i][j], R[i][k], R[i + 1][k], R[i + 1][j]]
                nrm = [N[i][j], N[i][k], N[i + 1][k], N[i + 1][j]]
                if sgn < 0:
                    pts, nrm = pts[::-1], nrm[::-1]
                self.g.poly(pts, colors(i, j) if callable(colors) else col, J, mat, normals=nrm if smooth else None)
        cl = colors if colors and not callable(colors) else None
        if cap0:
            self.g._oriented(R[0], C[0] - C[1], cl[0] if cl else color, J, mat)
        if cap1:
            self.g._oriented(R[-1], C[-1] - C[-2], cl[-1] if cl else color, J, mat)

    def limb(self, p0, p1, prof, color, joint, mat="cloth", sides=8, cap0=2, cap1=2, colors=None, phase=0.0):
        """Smooth limb from p0 to p1. prof: [(t, radius), ...] with t = 0..1 along the segment;
        both ends get rounded caps centred on p0/p1 (so they pivot cleanly in the joints)."""
        p0, p1 = v3(p0), v3(p1)
        L = float(np.linalg.norm(p1 - p0))
        r0, r1 = prof[0][1], prof[-1][1]
        pr = [(r0 * math.sin(math.pi / 2 * i / cap0), -r0 * math.cos(math.pi / 2 * i / cap0)) for i in range(cap0)]
        pr += [(r, t * L) for t, r in prof]
        pr += [(r1 * math.cos(math.pi / 2 * i / cap1), L + r1 * math.sin(math.pi / 2 * i / cap1))
               for i in range(1, cap1 + 1)]
        cols = None
        if colors:
            cols = [colors((pr[i][1] + pr[i + 1][1]) / 2 / L) for i in range(len(pr) - 1)]
        self.lathe(p0, p1 - p0, pr, color, joint, mat, sides=sides, smooth=True, caps=False, crease=80,
                   colors=cols, phase=phase)

    def tube_path(self, pts, radii, color, joint, mat="cloth", sides=8, cap0=False, tip=False, colors=None):
        """Smooth tube along a polyline (ponytails, hoses, tails); tip=True closes it in a point."""
        pts = [v3(p) for p in pts]
        n = len(pts)
        rings, u = [], None
        for i in range(n):
            t = normalize(pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)])
            if u is None:
                h = v3(1, 0, 0) if abs(t[0]) < 0.9 else v3(0, 1, 0)
                u = normalize(np.cross(t, h))
            else:
                u = normalize(u - t * float(np.dot(u, t)))
            w = np.cross(t, u)
            if tip and i == n - 1:
                rings.append([pts[i]] * sides)
            else:
                rings.append([pts[i] + (u * math.cos(2 * math.pi * k / sides) + w * math.sin(2 * math.pi * k / sides))
                              * radii[i] for k in range(sides)])
        self.loft(rings, color, joint, mat, cap0=cap0, cap1=not tip, colors=colors)

    def sheet(self, rows, color, joint, thick=0.012, segs=8, mat="cloth", hem=True, top=False, span=None,
              folds=0, fold_amp=0.0):
        """Curved cloth panel (apron, cape): rows of elliptical arcs (y, cx, cz, rx, rz, a0, a1),
        angles in degrees with 90 = +Z (front), 270 = back. Smooth, with soft edges.
        folds: how many deep vertical folds the cloth falls in across its width, fold_amp their depth
        at the bottom row (they open out from nothing at the top)."""
        arc = max(math.radians(abs(a1 - a0)) * max(rx, rz) for _, _, _, rx, rz, a0, a1 in rows)
        segs = max(segs, int(math.ceil(arc / 0.045)), folds * 4)
        rings = []
        y_top, y_bot = rows[0][0], rows[-1][0]
        for y, cx, cz, rx, rz, a0, a1 in rows:
            outer, inner = [], []
            f = min(1.0, max(0.0, (y_top - y) / max(abs(y_top - y_bot), 1e-6))) ** 1.1
            for k in range(segs + 1):
                a = math.radians(a0 + (a1 - a0) * k / segs)
                c, s = math.cos(a), math.sin(a)
                w = fold_amp * f * (0.5 - 0.5 * math.cos(2 * math.pi * folds * k / segs)) if folds else 0.0
                outer.append(v3(cx + (rx + thick + w) * c, y, cz + (rz + thick + w) * s))
                inner.append(v3(cx + (rx + w) * c, y, cz + (rz + w) * s))
            rings.append(outer + inner[::-1])
        self.loft(rings, color, joint, mat, span=span or (0.06 if self.hi else 0.08))
        self._ends(rings, segs, color, joint, mat, top, hem)

    def _ends(self, rings, segs, color, joint, mat, first=True, last=True):
        """Close the first/last ring of a thick strip (outer row + reversed inner row) with quads."""
        J = joint if callable(joint) else self.J(joint)
        for i, want in ((len(rings) - 1, last), (0, first)):
            if not want:
                continue
            r = rings[i]
            d = v3(rings[i][0]) - v3(rings[1 if i == 0 else i - 1][0])
            for k in range(segs):
                self.g._oriented([self.sc(p) for p in (r[k], r[k + 1], r[-2 - k], r[-1 - k])], d, color, J, mat)

    def panel(self, rows, color, joint, inflate=0.0, thick=0.01, nx=4, side=1, mat="cloth", shape=None, bump=None):
        """Thick panel that follows the torso (or `shape`) surface; rows: (y, x left, x right).
        bump(x, y): extra offset (e.g. over a nose)."""
        ts = shape or self.ts
        nx = max(nx, int(math.ceil(max(abs(x1 - x0) for _, x0, x1 in rows) / 0.03)))
        rings = []
        for y, x0, x1 in rows:
            xs = [x0 + (x1 - x0) * k / nx for k in range(nx + 1)]
            bp = [bump(x, y) if bump else 0.0 for x in xs]
            outer = [v3(x, y, ts.z(x, y, side, inflate + thick) + side * d) for x, d in zip(xs, bp)]
            inner = [v3(x, y, ts.z(x, y, side, inflate) + side * d) for x, d in zip(xs, bp)]
            rings.append(outer + inner[::-1])
        self.loft(rings, color, joint, mat, span=0.06)
        self._ends(rings, nx, color, joint, mat)

    def seg(self, a, b, width, thick, color, joint, out=(0, 0, 1), mat="cloth", bevel=None, taper=(1.0, 1.0)):
        """Flat strip from a to b, `width` across and `thick` along `out` (soft rounded edges)."""
        a, b = v3(a), v3(b)
        if bevel is None:
            bevel = min(thick * 0.45, width * 0.25)
        self.rbox((a + b) / 2, (width, float(np.linalg.norm(b - a)), thick), color, joint, mat, bevel=bevel,
                  rot=axis_frame(b - a, out), taper=taper)

    def strap(self, pts, width, thick, color, joint, outs=None, mat="cloth", widths=None):
        """Strap through pts: one smooth ribbon with rounded edges, curving through the points.
        joint (and outs, the direction the strap's face looks) may be lists, one per stretch;
        widths: a width per point (a tapering scarf tail, a cloth tie)."""
        pts = [v3(p) for p in pts]
        n = len(pts)
        widths = list(widths) if widths else [width] * n
        if n < 2:
            return
        outs = [normalize(v3(o)) for o in outs] if outs else [v3(0, 0, 1)] * (n - 1)
        outs = list(outs) + [outs[-1]] * (n - 1 - len(outs))
        rings = []
        for i in range(n):
            t = normalize(pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)])
            o = outs[max(i - 1, 0)] + outs[min(i, n - 2)]
            o = o - t * float(np.dot(o, t))
            o = normalize(o) if np.linalg.norm(o) > 1e-6 else normalize(np.cross(t, v3(1, 0, 0)))
            sd = np.cross(o, t)
            rings.append([pts[i] + sd * (widths[i] / 2) * cx + o * (thick / 2) * cz for cx, cz in RIBBON])
        if isinstance(joint, (list, tuple)):
            segs_ = [(self.sc(pts[i]), self.sc(pts[i + 1]), self.J(joint[min(i, len(joint) - 1)])) for i in range(n - 1)]

            def jfn(p):
                best, bj = 1e9, segs_[0][2]
                for a, b, j in segs_:
                    d = b - a
                    t = float(np.clip(np.dot(p - a, d) / max(float(np.dot(d, d)), 1e-12), 0.0, 1.0))
                    dist = float(np.linalg.norm(p - (a + d * t)))
                    if dist < best:
                        best, bj = dist, j
                return bj
            jt = jfn
        else:
            jt = joint
        self.loft(rings, color, jt, mat, cap0=True, cap1=True, span=0.065)

    # -- clothing on the torso -----------------------------------------------------
    def on(self, x, y, side=1, inflate=0.0, shape=None):
        return (shape or self.ts).surf(x, y, side, inflate)

    def band(self, y0, y1, inflate, color, joint, segs=None, mat="cloth", flare=0.0, shape=None):
        """Band round the torso (belt, waistband, stripe) with rounded edges."""
        segs = segs or self.res("torso")
        ts = shape or self.ts
        e = min(0.004, (y1 - y0) * 0.25)
        rows = [(y0, inflate + flare - e * 0.8), (y0 + e, inflate + flare), (y1 - e, inflate), (y1, inflate - e * 0.8)]
        self.loft([ts.ring(y, segs, d) for y, d in rows], color, joint, mat, cap0=True, cap1=True, subdiv=0)

    def patch(self, x, y, w, h, color, joint, inflate=0.0, thick=0.008, side=1, mat="cloth", bevel=None,
              shape=None, tilt=0.0):
        p, R = self.on(x, y, side, inflate + thick / 2, shape)
        if tilt:
            R = R @ rot_z(tilt)
        if bevel is None:
            bevel = min(thick * 0.45, w * 0.2, h * 0.2)
        self.rbox(p, (w, h, thick), color, joint, mat, bevel=bevel, rot=R)

    def button(self, x, y, color, joint, r=0.008, inflate=0.0, side=1, mat="metal", shape=None):
        p, R = self.on(x, y, side, inflate, shape)
        self.ball(p, (r, r, r * 0.6), color, joint, mat, rings=3, segs=6)

    def applique(self, outline, color, joint, inflate=0.0, thick=0.008, side=1, mat="cloth", shape=None):
        """Thin panel hugging the torso (lapel, mask, patch) with a softly rounded edge; outline:
        convex list of (x, y). Long edges are split so the panel follows the curved surface."""
        ts = shape or self.ts
        pts = []
        for i in range(len(outline)):
            (x0, y0), (x1, y1) = outline[i], outline[(i + 1) % len(outline)]
            k = max(1, int(math.ceil(math.hypot(x1 - x0, y1 - y0) / 0.025)))
            pts += [(x0 + (x1 - x0) * j / k, y0 + (y1 - y0) * j / k) for j in range(k)]
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        e = min(thick * 0.6, 0.004)

        def shrink(x, y):
            L = math.hypot(x - cx, y - cy)
            f = max(0.0, 1.0 - e / max(L, 1e-9))
            return cx + (x - cx) * f, cy + (y - cy) * f
        inner = [v3(x, y, ts.z(x, y, side, inflate)) for x, y in pts]
        mid = [v3(x, y, ts.z(x, y, side, inflate + thick - e * 0.7)) for x, y in pts]
        top = [v3(x, y, ts.z(x, y, side, inflate + thick)) for x, y in (shrink(x, y) for x, y in pts)]
        self.loft([inner, mid, top], color, joint, mat, cap0=True, subdiv=0)
        # the face of the panel: smooth, following the surface it lies on
        J = joint if callable(joint) else self.J(joint)
        c = v3(cx, cy, ts.z(cx, cy, side, inflate + thick))
        nrm = lambda x, y: ts.surf(x, y, side, inflate + thick)[1][:, 2]
        ring = [(p, nrm(p[0], p[1])) for p in top]
        for i in range(len(ring)):
            (p0, n0), (p1, n1) = ring[i], ring[(i + 1) % len(ring)]
            self.g._oriented([self.sc(c), self.sc(p0), self.sc(p1)], nrm(cx, cy), color, J, mat,
                             normals=[nrm(cx, cy), n0, n1])

    def pocket(self, x, y, w, h, color, flap, joint, inflate=0.0, button="steel", side=1):
        self.patch(x, y, w, h, color, joint, inflate, 0.008, side)
        self.patch(x, y + h * 0.34, w * 1.08, h * 0.34, flap, joint, inflate + 0.005, 0.009, side)
        if button:
            self.button(x, y + h * 0.3, button, joint, 0.0065, inflate + 0.014, side)

    def _clear_torso(self, ring, gap=0.007):
        """Push the points of a ring hanging round the hips out of the torso surface, so the
        coarse corners of a skirt section never let the trousers show through."""
        ts = self.ts
        lo_y = ts.rows[0][0] + 0.02
        out = []
        for q in ring:
            q = v3(q)
            if q[1] > lo_y and abs(q[0]) < ts.at(q[1])[1]:
                side = 1 if q[2] >= ts.at(q[1])[4] else -1
                zs = ts.z(q[0], q[1], side, gap)
                if side * q[2] < side * zs:
                    q[2] = zs
            out.append(q)
        return out

    def fit_skirt(self, rows, s, margin=0.016):
        """Widen the rows of one skirt half (side s) so it stands clear of the trunk and the thigh it
        swings with, by `margin` at least: cloth with some air under it, never a thigh poking through."""
        hip_y = self.P(f"thigh_{s}")[1] / self.s
        knee_y = self.P(f"shin_{s}")[1] / self.s
        ts = self.ts
        out = []
        for y, cx, rx, rzf, rzb in rows:
            if y > hip_y - 0.06:  # round the hips and the seat
                _, trx, trf, trb, tzc, _, _ = ts.at(y)
                rx = max(rx, trx + margin * 0.6 - cx)
                rzf = max(rzf, tzc + trf + margin * 0.6)
                rzb = max(rzb, trb - tzc + margin * 0.6)
            if y < hip_y + 0.02:  # round the thigh
                t = min(1.0, max(0.0, (hip_y - y) / (hip_y - knee_y)))
                c, d, x, z, lrx, lrz = self.limb_sec(s, "thigh", t)
                rx = max(rx, abs(c[0]) + lrx + margin - cx)
                rzf = max(rzf, c[2] + lrz + margin)
                rzb = max(rzb, lrz - c[2] + margin)
            out.append((y, cx, rx, rzf, rzb))
        return out

    def skirt(self, rows, color, segs=10, hem=None, hem_h=0.03, mat="cloth", folds=True, pleats=1.0):
        """Coat/tunic skirt in two halves round the thighs, overlapping at the front and back like
        the vents of a coat. rows: (y, centre x, rx, rz front, rz back), top to bottom. The waist
        stays with the hips; below the hip joint each half swings with its thigh. Each half is fitted
        round its thigh (fit_skirt) and falls in deep pleats that open towards the hem (pleats: their
        depth, 0 for none); the hem is a thick rolled band."""
        segs = max(segs, 20 if self.hi else 14)
        hip_y = self.P("thigh_L")[1] / self.s
        y_top, y_bot = rows[0][0], rows[-1][0]
        cyc = max(3, segs // 4)
        for s, sx in (("L", 1), ("R", -1)):
            jh, jt = self.J("hips"), self.J(f"thigh_{s}")
            cut = (hip_y + 0.035) * self.s
            jfn = lambda p, jh=jh, jt=jt, cut=cut: jh if p[1] > cut else jt
            fr = self.fit_skirt(rows, s)

            def pleated(y, cx, rx, rzf, rzb, g=0.0, sx=sx):
                f = min(1.0, max(0.0, (y_top - y) / max(y_top - y_bot, 1e-6))) ** 1.2
                amp = 0.022 * pleats * f
                ring = skirt_ring(sx, cx, y, rx + g, rzf + g, rzb + g, segs)
                out = []
                for j, q in enumerate(ring):
                    a = 2 * math.pi * j / segs
                    c = math.cos(a)
                    w = 1.0 if c * sx >= -0.2 else max(0.0, 1.0 + (c * sx + 0.2) * 2.5)  # none on the inner side
                    dr = amp * w * (0.5 + 0.5 * math.cos(cyc * a + (0.6 if sx > 0 else 2.2)))
                    rad = v3(q[0] - sx * cx, 0.0, q[2])
                    rad = rad / max(float(np.linalg.norm(rad)), 1e-9)
                    out.append(q + rad * dr)
                return out
            rings = [self._clear_torso(pleated(*r)) for r in fr]
            self.loft(rings, color, jfn, mat, span=0.055 if self.hi else 0.065)
            y, cx, rx, rzf, rzb = fr[-1]
            if hem:
                hr = [(y + hem_h, 0.0035), (y + hem_h - 0.004, 0.0075), (y + 0.003, 0.0085), (y - 0.003, 0.004)]
                self.loft([pleated(yy, cx, rx, rzf, rzb, g) for yy, g in hr], hem, jfn, mat, subdiv=0)
                edge = pleated(y - 0.003, cx, rx, rzf, rzb, 0.004)
            else:
                edge = rings[-1]
            self._lining(fr, pleated, edge, hem or color, jfn, mat, sx)
            fc = FOLD.get(color) if folds else None
            if fc and len(rows) > 1 and sx > 0:  # the edge of the front panel lapping over the other half
                y1 = fr[-1][0] + (hem_h if hem else 0.0) + 0.01
                pts = [skirt_point(fr, sx, fr[0][0] + (y1 - fr[0][0]) * f, 92 + 2 * f, 0.004)
                       for f in (0.0, 0.5, 1.0)]
                cm = v3(0, (pts[0][1] + pts[-1][1]) / 2, -0.05)
                self.lock(pts, [0.008, 0.008, 0.008], 0.004, fc, jfn, centre=cm, sides=4, tip=False, span=0.12)

    def _lining(self, fr, pleated, edge, color, jfn, mat, sx, inset=0.006):
        """Inside of a skirt half: the hem turns in under the edge ring and a lining runs back up
        inside the cloth, facing inwards - what shows when a body lies on the ground with its legs
        towards the camera (instead of a flat lid across the opening, or a hole)."""
        cx = fr[-1][1]
        lin = [self._clear_torso(pleated(r[0], r[1], r[2], r[3], r[4], -inset), gap=0.002) for r in fr[::-1]]
        lin[0] = [v3(q) + v3(0, 0.004, 0) for q in lin[0]]
        n = len(edge)
        S = self.sc
        for j in range(n):  # the turned edge, facing down
            k = (j + 1) % n
            self.g._oriented([S(edge[j]), S(edge[k]), S(lin[0][k]), S(lin[0][j])], v3(0, -1, 0), color, jfn, mat)
        for a, b in zip(lin, lin[1:]):  # the lining, facing the leg inside
            for j in range(n):
                k = (j + 1) % n
                quad = [a[j], a[k], b[k], b[j]]
                c = sum(quad) / 4
                inward = v3(sx * cx, c[1], 0.0) - c
                inward[1] = 0.0
                self.g._oriented([S(q) for q in quad], inward, color, jfn, mat)

    def neck_loft(self, rows, r_top, color, joint, base_y=1.512, inflate=0.006, z_top=-0.008, segs=None,
                  mat="cloth"):
        """Collar / scarf round the base of the neck, seated on the shoulders: each row (y, f, out) is
        a ring blended from the torso's own section at base_y (f = 0) to a circle of radius r_top
        round the neck (f = 1), pushed `out` further. Following the torso's section where it meets
        it keeps the seam clean all the way round."""
        segs = segs or self.res("torso")
        ts = self.ts
        rings = []
        for y, f, out in rows:
            ring = []
            for j in range(segs):
                a = 2 * math.pi * j / segs
                c, sn = math.cos(a), math.sin(a)
                p0 = ts.point(a, base_y, inflate)
                p1 = v3(r_top * c, 0.0, z_top + r_top * sn)
                q = p0 * (1 - f) + p1 * f
                ring.append(v3(q[0] + out * c, y, q[2] + out * sn))
            rings.append(ring)
        if isinstance(joint, (list, tuple)):  # (lower joint, upper joint, height of the split)
            ja, jb, ys = self.J(joint[0]), self.J(joint[1]), joint[2] * self.s
            joint = lambda p, ja=ja, jb=jb, ys=ys: ja if p[1] < ys else jb
        self.loft(rings, color, joint, mat, subdiv=0)

    # -- body parts ------------------------------------------------------------
    def res(self, key):
        """Tessellation of the body parts: heroes and bosses are rounder than the rank and file."""
        hi = {"arm": 14, "leg": 14, "torso": 28, "head": 28, "hand": 12, "foot": 12, "ds": 0.04, "dy": 0.024,
              "hy": 0.0095}
        lo = {"arm": 10, "leg": 12, "torso": 18, "head": 18, "hand": 8, "foot": 10, "ds": 0.05, "dy": 0.035,
              "hy": 0.0145}
        return (hi if self.hi else lo)[key]

    def limb_sec(self, s, part, t, k=None):
        """Cross-section of a limb at fraction t along `part` (unscaled coordinates):
        (centre, axis direction, x axis, z axis, rx, rz)."""
        sx = 1 if s == "L" else -1
        AP = self.arm_prof()
        prof, u0, a, b = {"upperarm": (AP, 0.0, "upperarm", "forearm"), "forearm": (AP, 1.0, "forearm", "hand"),
                          "thigh": (LEG, 0.0, "thigh", "shin"), "shin": (LEG, 1.0, "shin", "foot")}[part]
        if k is None:
            k = self.arm_r if prof is AP else self.leg_r
        p0, p1 = self.P(f"{a}_{s}") / self.s, self.P(f"{b}_{s}") / self.s
        rx, rz, ox, oz = prof.at(u0 + t)
        if part == "thigh":
            f = thigh_flare(t, self.thigh_r)
            rx, rz = rx * f, rz * f
        d = normalize(p1 - p0)
        x = normalize(v3(1, 0, 0) - d * d[0])
        z = np.cross(d, x)
        return p0 + (p1 - p0) * t + x * sx * ox * k + z * oz * k, d, x, z, rx * k, rz * k

    def limb_band(self, s, part, t0, t1, color, k=None, gap=0.004, lip=0.003, mat="cloth", joint=None, segs=None,
                  grow=0.0, grow0=0.0):
        """A band hugging a limb between t0 and t1 along `part` (sleeve cuff, armband, stripe,
        rolled sleeve, armour ring): it follows the limb's own cross-section, `gap` outside it, with
        rounded edges turning in by `lip`; grow widens the far end (a flared cuff)."""
        segs = segs or self.res("arm" if part in ("upperarm", "forearm") else "leg")
        L = float(np.linalg.norm(self.limb_sec(s, part, 1.0, k)[0] - self.limb_sec(s, part, 0.0, k)[0]))
        rings = []
        for t, g in ((t0 - lip * 0.6 / L, gap + grow0 - lip), (t0, gap + grow0), ((t0 + t1) / 2, gap + (grow + grow0) * 0.3),
                     (t1, gap + grow), (t1 + lip * 0.6 / L, gap + grow - lip)):
            c, d, x, z, rx, rz = self.limb_sec(s, part, min(max(t, -0.2), 1.2), k)
            rings.append([c + x * (rx + g) * math.cos(2 * math.pi * j / segs) + z * (rz + g) * math.sin(2 * math.pi * j / segs)
                          for j in range(segs)])
        self.loft(rings, color, joint or f"{part}_{s}", mat, cap0=True, cap1=True, subdiv=0)

    def _plane_joint(self, a, b, s):
        """Joint function for a two-bone limb: points past the middle joint go to the lower bone."""
        A, B = self.P(f"{a}_{s}"), self.P(f"{b}_{s}")
        n = normalize(B - A)
        ja, jb = self.J(f"{a}_{s}"), self.J(f"{b}_{s}")
        return lambda p: ja if float(np.dot(p - B, n)) < 0.0 else jb

    def arm(self, s, sleeve, forearm, ar=1.0, colour_at=1.0):
        """One continuous arm from the shoulder cap to inside the fist: deltoid, biceps, a narrower
        elbow, forearm muscles and a flat wrist. Shared between the bones near the elbow, so it bends
        in a curve. colour_at: where (u, 1 = elbow) the forearm colour takes over."""
        sx = 1 if s == "L" else -1
        S, E, W = [self.P(f"{q}_{s}") / self.s for q in ("upperarm", "forearm", "hand")]
        secs, arc = [], [0.0]
        AP = self.arm_prof()
        for u, rx, rz, ox, oz in AP.rows:
            a, b, t = (S, E, u) if u < 1.0 else (E, W, u - 1.0)
            p = a + (b - a) * t
            if secs:
                arc.append(arc[-1] + float(np.linalg.norm(p - secs[-1][0])))
            secs.append((p, rx * ar, rz * ar, sx * ox * ar, oz * ar, 2.2))
        us = [r[0] for r in AP.rows]
        sb = float(np.interp(colour_at, us, arc))
        rings, rs = axis_rings(secs, self.res("arm"), self.res("ds"), cap0="round", depth0=0.012 * ar, breaks=(sb,))
        cols = [sleeve if (rs[i] + rs[i + 1]) / 2 < sb else forearm for i in range(len(rings) - 1)]
        self.loft(rings, sleeve, self._plane_joint("upperarm", "forearm", s), colors=cols, subdiv=0, cap1=True)

    def leg(self, s, pants, shin, lr=1.0, thigh_r=1.0, end_y=None, blouse=None):
        """One continuous leg from inside the pelvis to the ankle: hip, quadriceps, kneecap, calf.
        end_y: stop there (hidden inside a tall boot shaft). blouse: height of a boot top the
        trouser leg bunches over (it balloons out just above it)."""
        sx = 1 if s == "L" else -1
        H, K, F = [self.P(f"{q}_{s}") / self.s for q in ("thigh", "shin", "foot")]
        us = sorted(set([r[0] for r in LEG.rows] + ([0.15, 0.3, 0.45, 0.6] if thigh_r != 1.0 else [])))
        uy = lambda y: 1.0 + (K[1] - y) / (K[1] - F[1])  # u of the shin at rest height y
        if blouse is not None:
            extra = [uy(blouse + dy) for dy in (0.0, 0.03, 0.06, 0.1, 0.15)]
            us = sorted(set(us + [u for u in extra if 1.0 < u < 2.0]))
        if end_y is not None:
            ue = 1.0 + min(1.0, max(0.2, (K[1] - end_y) / (K[1] - F[1])))
            us = [u for u in us if u < ue - 0.04] + [ue]
        secs, arc = [], [0.0]
        for u in us:
            rx, rz, ox, oz = LEG.at(u)
            f = thigh_flare(u, thigh_r) if u < 1.0 else 1.0
            if blouse is not None and u > 1.0:
                y = K[1] - (u - 1.0) * (K[1] - F[1])
                f *= 1.0 + 0.2 * math.exp(-((y - blouse - 0.05) / 0.045) ** 2)
            a, b, t = (H, K, u) if u < 1.0 else (K, F, u - 1.0)
            p = a + (b - a) * t
            if secs:
                arc.append(arc[-1] + float(np.linalg.norm(p - secs[-1][0])))
            secs.append((p, rx * lr * f, rz * lr * f, sx * ox * lr, oz * lr, 2.2))
        sb = float(np.interp(1.0, us, arc))
        rings, rs = axis_rings(secs, self.res("leg"), self.res("ds"), cap0="round", depth0=0.06 * lr, breaks=(sb,))
        cols = [pants if (rs[i] + rs[i + 1]) / 2 < sb else shin for i in range(len(rings) - 1)]
        self.loft(rings, pants, self._plane_joint("thigh", "shin", s), colors=cols, subdiv=0, cap1=True)

    def fist(self, s, back, fingers=None, thumb=None, ar=1.0):
        """A mitten-shaped fist closed round the weapon grip (the grip runs along Z 6 cm below the
        wrist): rounded palm and curled fingers in one piece, the ball of the thumb and the thumb
        wrapped over the front of the grip. fingers / thumb: colours of the bare part of a
        fingerless glove (default: the glove colour)."""
        sx = 1 if s == "L" else -1
        hd = self.P(f"hand_{s}") / self.s
        J = f"hand_{s}"
        k = (0.82 + 0.18 * ar) * HAND_K
        g0 = hd + v3(0.0, -0.058, 0.002)  # the grip the fist closes round: the hand grows about it
        H = lambda x, y, z: g0 + v3(sx * x * k, (y + 0.058) * k, (z - 0.002) * k)
        fingers, thumb = fingers or back, thumb or fingers or back
        secs = [(H(0.0, 0.014, 0.0), 0.026 * k, 0.033 * k, 0, 0, 2.2),
                (H(0.001, -0.01, 0.002), 0.029 * k, 0.039 * k, 0, 0, 2.4),
                (H(-0.001, -0.034, 0.003), 0.031 * k, 0.045 * k, 0, 0, 2.6),
                (H(-0.003, -0.058, 0.002), 0.033 * k, 0.048 * k, 0, 0, 2.8),
                (H(-0.006, -0.08, 0.0), 0.027 * k, 0.044 * k, 0, 0, 2.8)]
        rings, rs = axis_rings(secs, self.res("hand"), 0.025 * k, cap1="round", depth1=0.014 * k, n_cap=2)
        knuck = 0.068 * k
        cols = [back if (rs[i] + rs[i + 1]) / 2 < knuck else fingers for i in range(len(rings) - 1)]
        self.loft(rings, back, J, colors=cols, cap0=True, subdiv=0)
        # four fingers curled round the grip: knuckles on the back of the hand, the first joints
        # under the grip and the tips tucked into the palm
        sd = 7 if self.hi else 4
        for zf, r, dy in ((0.031, 0.0102, 0.0), (0.0105, 0.0108, -0.001), (-0.0095, 0.0102, 0.0),
                          (-0.0275, 0.0088, 0.005)):
            pts = [H(0.024, -0.054 + dy, zf), H(0.027, -0.077 + dy, zf), H(0.013, -0.094 + dy, zf),
                   H(-0.009, -0.097 + dy, zf), H(-0.025, -0.085 + dy, zf)]
            self.tube_path(pts, [r * k, r * 0.98 * k, r * 0.94 * k, r * 0.88 * k, r * 0.8 * k], fingers, J, sides=sd,
                           cap0=True)
            if self.hi:
                self.ball(H(0.029, -0.053 + dy, zf), (0.0075 * k, 0.0085 * k, r * 0.95 * k), back, J, rings=3,
                          segs=6)  # knuckle
        # ball of the thumb and the thumb itself, curled over the grip
        self.ball(H(-0.02, -0.03, 0.021), (0.012 * k, 0.021 * k, 0.016 * k), back, J, rings=3, segs=6)
        tsecs = [(H(-0.02, -0.016, 0.024), 0.0135 * k, 0.0135 * k, 0, 0), (H(-0.03, -0.036, 0.04), 0.0128 * k,
                                                                         0.0125 * k, 0, 0),
                 (H(-0.025, -0.056, 0.05), 0.0108 * k, 0.0105 * k, 0, 0)]
        rings, _ = axis_rings(tsecs, 6, 0.02 * k, cap0="round", cap1="round", n_cap=1)
        self.loft(rings, thumb, J, subdiv=0)

    def hand(self, s, color, ar=1.0):
        self.fist(s, color, ar=ar)

    def boot(self, s, color, top, style="jack", lr=1.0, laces=None, sole="black", worn=False, tread_r=None):
        """Boot (or shoe) on the foot bone: a lofted upper with a rounded toe cap, a firm heel and
        the ankle, a sole with a raised heel block; a shaft up the shin for tall boots."""
        x = self.P(f"foot_{s}")[0] / self.s
        J = f"foot_{s}"
        k = 0.9 + 0.1 * lr
        segs = self.res("foot")
        y0 = 0.02
        rings = [[v3(x, 0.05, -0.109 * k)] * segs]
        rings += [dring(x, y0, z * k, hw * k, h, segs) for z, hw, h in BOOT]
        rings.append([v3(x, 0.042, 0.203 * k)] * segs)
        self.loft(rings, color, J, subdiv=0)
        # sole: heel block and the forefoot, rounded all round
        kt = k if tread_r is None else 0.9 + 0.1 * tread_r
        for secs, lift, kk in ((SOLE_SECS, 0.0, kt), (WELT_SECS, WELT_Y, k)):
            ssecs = [((x, lift + t / 2, z * kk), hw * kk, t / 2, 0, 0, 5.0) for z, hw, t in secs]
            rings, _ = axis_rings(ssecs, 8, 0.07, cap0="round", cap1="round", depth0=0.006, depth1=0.006,
                                  n_cap=1, breaks=(0.065 * kk, 0.083 * kk))
            self.loft(rings, sole, J, subdiv=0)
        hz = lambda z: float(np.interp(z, [b[0] * k for b in BOOT], [b[2] for b in BOOT]))
        hwz = lambda z: float(np.interp(z, [b[0] * k for b in BOOT], [b[1] * k for b in BOOT]))
        seam = FOLD.get(color, "black_sheen")

        def arch(z, a0, a1, n=5, out=0.0016):  # points over the upper across the foot at depth z
            pts = []
            for i in range(n):
                a = math.radians(a0 + (a1 - a0) * i / (n - 1))
                c, sn = math.cos(a), math.sin(a)
                pts.append(v3(x + (hwz(z) + out) * _spow(c, 2 / 2.4), y0 + (hz(z) + out) * _spow(sn, 2 / 2.4), z))
            return pts
        sd = 4 if self.hi else 3
        # toe cap seam, the heel counter and a welt stitched round above the sole
        self.lock(arch(0.112 * k, 12, 168), [0.003] * 5, 0.002, seam, J, centre=(x, 0.0, 0.112 * k), sides=sd,
                  tip=False)
        self.lock([v3(x, y0 + 0.006, -0.104 * k), v3(x, y0 + 0.04, -0.1 * k), v3(x, y0 + 0.075, -0.09 * k)],
                  [0.004] * 3, 0.002, seam, J, centre=(x, 0.06, 0.0), sides=sd, tip=False)
        if self.hi:
            for sx_ in (1, -1):
                pts = [v3(x + sx_ * (hwz(z * k) + 0.0012), y0 + 0.007, z * k) for z in (-0.09, -0.04, 0.02, 0.08, 0.14,
                                                                                         0.18)]
                self.lock(pts, [0.0035] * len(pts), 0.0022, seam, J, centre=(x, y0 + 0.007, 0.03), sides=3, tip=False)
        if worn:  # a scuffed toe cap and dried mud along the welt
            self.lock(arch(0.15 * k, 40, 140, n=4, out=0.0012), [0.004, 0.009, 0.009, 0.004], 0.0016, "boot_scuff",
                      J, centre=(x, 0.0, 0.15 * k), sides=3, tip=False, span=0.05)
            for sx_ in (1, -1):
                zs = (-0.08, -0.01, 0.07, 0.15) if sx_ > 0 else (-0.05, 0.03, 0.12)
                pts = [v3(x + sx_ * (hwz(z * k) + 0.0016), y0 + 0.011 + 0.004 * math.sin(7 * z), z * k) for z in zs]
                self.lock(pts, [0.006] + [0.011] * (len(pts) - 2) + [0.006], 0.0025, "mud", J,
                          centre=(x, y0 + 0.011, 0.03), sides=3, tip=False, span=0.08)
        if laces:  # laced instep
            for z in (-0.012, 0.014, 0.04):
                y = y0 + hz(z * k) + 0.0015
                self.tube((x - 0.019 * k, y, z * k), (x + 0.019 * k, y, z * k + 0.004), 0.0032, 0.0032, laces, J,
                          sides=4, phase=math.pi / 4)
        if top > 0.16:  # shaft round the trouser leg, moving with the shin
            shin_y, foot_y = self.P(f"shin_{s}")[1] / self.s, self.P(f"foot_{s}")[1] / self.s
            gap = 0.008
            flare = {"jack": 1.1, "laced": 1.03}.get(style, 1.04)
            ys = [0.085, 0.12] + [0.12 + (top - 0.14) * f for f in ((0.33, 0.66) if self.hi else (0.5,))] + [top - 0.016, top]
            rings = []
            for i, y in enumerate(ys):
                t = min(1.0, max(0.0, (shin_y - y) / (shin_y - foot_y)))
                c, d, xx, zz, rx, rz = self.limb_sec(s, "shin", t, lr)
                c = c + d * ((shin_y - y) / (shin_y - foot_y) - t) * (shin_y - foot_y)
                g = gap + (0.004 if i >= len(ys) - 2 else 0.0)
                f = 1.0 + (flare - 1.0) * max(0.0, (y - 0.2) / max(top - 0.2, 0.01))
                if i == len(ys) - 1:
                    f -= 0.012
                rings.append([v3(c[0], y, c[2]) + xx * (rx * f + g) * math.cos(2 * math.pi * j / segs)
                              + zz * (rz * f + g) * math.sin(2 * math.pi * j / segs) for j in range(segs)])
            self.loft(rings, color, f"shin_{s}", cap1=True, span=0.1)
            if style == "jack":  # the concertina wrinkles of a riding boot round the ankle, the back seam
                for i, (yy, a0, a1) in enumerate(((0.15, 30, 160), (0.185, 10, 150), (0.22, 40, 170))):
                    pts = []
                    for f in np.linspace(0.0, 1.0, 5):
                        t = (shin_y - (yy + 0.012 * math.sin(math.pi * f))) / (shin_y - foot_y)
                        c, d, xx, zz, rx, rz = self.limb_sec(s, "shin", min(t, 1.0), lr)
                        a = math.radians(a0 + (a1 - a0) * f)
                        g = gap + 0.002
                        fl = 1.0 + (flare - 1.0) * max(0.0, (yy - 0.2) / max(top - 0.2, 0.01))
                        pts.append(v3(c[0], yy + 0.012 * math.sin(math.pi * f), c[2]) + xx * (rx * fl + g) * math.cos(a)
                                   + zz * (rz * fl + g) * math.sin(a))
                    cm = v3(x, yy, self.limb_sec(s, "shin", 0.8, lr)[0][2])
                    self.lock(pts, [0.002, 0.006, 0.007, 0.006, 0.002], 0.0035, seam, f"shin_{s}", centre=cm,
                              sides=sd, tip=False)
            if laces and style == "laced":  # lacing up the front of the shaft
                y = 0.16
                while y < top - 0.035:
                    t = (shin_y - y) / (shin_y - foot_y)
                    c, d, xx, zz, rx, rz = self.limb_sec(s, "shin", min(t, 1.0), lr)
                    zf = c[2] + rz + gap + 0.001
                    self.tube((c[0] - 0.017, y, zf - 0.004), (c[0] + 0.017, y + 0.006, zf - 0.004), 0.003, 0.003,
                              laces, f"shin_{s}", sides=4, phase=math.pi / 4)
                    y += 0.04

    def crease(self, s, part, t0, t1, a0, a1, color, k=None, w=0.0055, th=0.0026, gap=0.0025, n=5, big=1.7):
        """A fold in the cloth of a limb: a short, soft ridge in the fold's darker shade round part of
        the limb, from angle a0 to a1 (degrees round the limb: 90 = front, 270 = back, 0 = the outside),
        drifting from t0 to t1 along it."""
        sx = 1 if s == "L" else -1
        if not self.hi:  # crowd models: fewer points along the fold
            n = 4 if n <= 5 else 5
        pts = []
        for i in range(n):
            f = i / (n - 1)
            a = math.radians(a0 + (a1 - a0) * f)
            c, d, x, z, rx, rz = self.limb_sec(s, part, t0 + (t1 - t0) * f, k)
            pts.append(c + x * sx * (rx + gap) * math.cos(a) + z * (rz + gap) * math.sin(a))
        cm = self.limb_sec(s, part, (t0 + t1) / 2, k)[0]
        w, th = w * big, th * big  # folds big enough to catch the light
        wd = [w * 0.35] + [w * (0.8 + 0.2 * math.sin(math.pi * i / (n - 1))) for i in range(1, n - 1)] + [w * 0.35]
        self.lock(pts, wd, th, color, f"{part}_{s}", centre=cm, sides=5 if self.hi else 3, tip=False,
                  span=0.025 if self.hi else 0.042)

    def limb_folds(self, s, sleeve, forearm, pants, shin, arm_r, leg_r, boot_top, rolled=None, cuff=None,
                   boot_folds=True):
        """Where cloth bunches when a limb bends: the inside of the elbow, the front of the hip, the
        back of the knee, the trouser leg above the boot; the seam round the top of the sleeve."""
        fs, ff, fp, fh = FOLD.get(sleeve), FOLD.get(forearm), FOLD.get(pants), FOLD.get(shin)
        if fs:
            if self.hi:
                self.limb_band(s, "upperarm", 0.055, 0.07, fs, arm_r, gap=0.0008, lip=0.0008)  # sleeve seam
            self.crease(s, "upperarm", 0.88, 0.93, 48, 132, fs, arm_r)
            self.crease(s, "upperarm", 0.62, 0.7, 200, 250, fs, arm_r, w=0.0045)
        if ff and not rolled and forearm == sleeve:
            self.crease(s, "forearm", 0.05, 0.1, 28, 118, ff, arm_r)
            self.crease(s, "forearm", 0.16, 0.12, 70, 150, ff, arm_r, w=0.0048)
            if not cuff:
                self.crease(s, "forearm", 0.9, 0.86, 0, 200, ff, arm_r, w=0.0045, n=7)
        if fp:
            self.crease(s, "thigh", 0.08, 0.16, 62, 142, fp, leg_r, w=0.006)
            self.crease(s, "thigh", 0.9, 0.94, 228, 312, fp, leg_r)
        if fh and boot_top < 0.44 and boot_folds:
            self.crease(s, "shin", 0.05, 0.09, 222, 300, fh, leg_r)
            shin_y, foot_y = self.P(f"shin_{s}")[1] / self.s, self.P(f"foot_{s}")[1] / self.s
            for dy, (a0, a1), wob in ((0.014, (-30, 210), 0.035), (0.042, (20, 250), -0.03)):
                t = (shin_y - (boot_top + dy)) / (shin_y - foot_y)
                if 0.15 < t < 0.97:
                    self.crease(s, "shin", t - wob, t + wob, a0, a1, fh, leg_r, w=0.0065, th=0.003, gap=0.004, n=7)

    def limbs(self, sleeve, forearm, glove, pants, shin, boots, arm_r=1.0, leg_r=1.0, boot_top=0.34,
              boot="jack", cuff=None, rolled=None, laces=None, sole="black", thigh_r=1.0, sides=8, folds=True,
              worn=False, blouse=True, tread_r=None):
        """worn: a hard-used outfit (rebels, workers): knees rubbed pale, scuffed toe caps, mud on the boots.
        blouse: the trouser legs bunch over the boot tops (False for breeches in riding boots).
        tread_r: the leg size the tread of the soles is cut for (default leg_r). The exporter grounds
        the runs on the treads and measures their speed from them, so a character whose legs were
        made heavier keeps the tread it had."""
        self.arm_r, self.leg_r, self.thigh_r = arm_r, leg_r, thigh_r
        self.sleeved = not rolled and not forearm.startswith("skin")
        for s in ("L", "R"):
            self.arm(s, sleeve, forearm, arm_r, colour_at=1.08 if rolled else 1.0)
            if cuff:  # sleeve gathered into a deep cuff at the wrist
                self.limb_band(s, "forearm", 0.7, 0.98, cuff, arm_r, gap=0.006, lip=0.006, grow=0.007)
                fc = FOLD.get(cuff)
                if fc:  # its seam and a button
                    self.limb_band(s, "forearm", 0.695, 0.715, fc, arm_r, gap=0.0075, lip=0.0015)
            if rolled:  # sleeve rolled up round the elbow: a soft, thick roll
                self.limb_band(s, "forearm", -0.08, 0.13, rolled, arm_r, gap=0.006, lip=0.006, grow=0.003)
                fr = FOLD.get(rolled)
                if fr:  # the turn of the cloth along the middle of the roll
                    self.limb_band(s, "forearm", 0.02, 0.035, fr, arm_r, gap=0.0105, lip=0.002, grow=0.003)
            self.hand(s, glove, arm_r)
            self.leg(s, pants, shin, leg_r, thigh_r, end_y=boot_top - 0.045 if boot_top > 0.16 else None,
                     blouse=boot_top if blouse else None)
            self.boot(s, boots, boot_top, style=boot, lr=leg_r, laces=laces, sole=sole, worn=worn,
                      tread_r=tread_r)
            if worn and WORN.get(shin):  # knee rubbed pale
                self.crease(s, "shin", -0.04, 0.06, 54, 126, WORN[shin], leg_r, w=0.05, th=0.0016, gap=0.0014,
                            n=4, big=1.15)
            if folds:
                self.limb_folds(s, sleeve, forearm, pants, shin, arm_r, leg_r, boot_top, rolled, cuff,
                                boot_folds=not blouse)

    def torso(self, chest_col, belly_col, pelvis_col, width=1.0, depth=1.0, bust=False, chest_colors=None,
              female=None, belly=0.0, segs=None):
        """One smooth trunk from the crotch to the base of the neck (hips below the waist, the spine
        up to the lower ribs, the chest above), shared between the bones where they meet."""
        female = bool(bust) if female is None else female
        depth_b = (0.04 if bust is True else float(bust)) if bust else 0.0
        segs = self.res("torso")
        ts = self.ts = torso_shape(width, depth, female, belly, depth_b)
        step = self.res("dy")
        n = int(round((1.518 - 0.835) / step))
        ys = [0.835 + (1.518 - 0.835) * i / n for i in range(n + 1)]
        for b in (1.0, 1.03, 1.22, 1.24, 1.495, 1.51):  # joint / colour boundaries and the shoulder line
            k = min(range(1, n), key=lambda q: abs(ys[q] - b))
            if abs(ys[k] - b) < step * 0.45 and ys[k] not in (1.0, 1.03, 1.22, 1.24):
                ys[k] = b
            else:
                ys.append(b)
        ys = sorted(set(ys))
        if depth_b:  # finer rings and more sides round the bust so it stays round
            segs = 40 if self.hi else 32
            ys = sorted(set([y for y in ys if not 1.225 < y < 1.475] + [1.24 + 0.012 * i for i in range(20)]))
        rings = [ts.ring(y, segs) for y in ys]
        c0 = v3(0, 0.835, ts.at(0.835)[4])
        rings = [[v3(0, 0.8, c0[2])] * segs, [c0 + (p - c0) * 0.62 + v3(0, -0.022, 0) for p in rings[0]]] + rings
        rings.append([v3(0, 1.528, ts.at(1.518)[4])] * segs)
        mids = [0.79] + [(a + b) / 2 for a, b in zip(ys, ys[1:])] + [1.52]
        cols = [pelvis_col if y < 1.03 else belly_col if y < 1.24 else chest_col for y in [0.8] + mids]
        jh, js, jc = self.J("hips"), self.J("spine"), self.J("chest")
        sc = self.s
        self.loft(rings, chest_col, lambda p: jh if p[1] < 1.0 * sc else js if p[1] < 1.22 * sc else jc,
                  colors=cols[:len(rings) - 1], subdiv=0)

    # -- head ------------------------------------------------------------------
    def _face_bumps(self, female, jaw, gaunt=0.0):
        f = 0.7 if female else 1.0
        m = 0.0 if female else 1.0
        return [  # x, y, size x, size y, height (mirrored for x != 0)
            (0.032, 1.723, 0.024, 0.0095, 0.0085 * f),  # brow ridge: a ledge over the eyes
            (0.0, 1.716, 0.012, 0.011, 0.004),          # between the brows (the top of the bridge)
            (0.034, 1.701, 0.017, 0.0115, -0.0115),     # eye sockets, deep in its shadow
            (0.058, 1.674, 0.018, 0.012, 0.0095 - 0.002 * (1 - f)),   # cheekbones
            (0.05, 1.643, 0.016, 0.014, -0.0035 * f - 0.005 * gaunt),  # hollows under the cheekbones
            (0.0, 1.637, 0.024, 0.014, 0.004),          # muzzle round the mouth
            (0.0, 1.598, 0.018, 0.011, 0.0075 * f * jaw),  # chin
            (0.064, 1.612, 0.013, 0.014, 0.0065 * m * jaw),  # angle of the jaw
            (0.074, 1.73, 0.014, 0.02, -0.004),         # temples
        ]

    def _bump(self, x, y):
        d = 0.0
        for bx, by, wx, wy, h in self._bumps:
            for xx in ((bx, -bx) if bx else (bx,)):
                d += h * math.exp(-((x - xx) / wx) ** 2 - ((y - by) / wy) ** 2)
        return d

    def head_point(self, ang, y, inflate=0.0):
        """Point on the sculpted head (face features pushed out / in along the surface)."""
        hs = self.hs
        p = hs.point(ang, y, inflate)
        sn = math.sin(ang)
        if self._bumps and sn > 0.0:
            w = min(1.0, sn / 0.6)
            n = v3(p[0], 0.0, p[2] - hs.at(y)[4])
            n = n / max(float(np.linalg.norm(n)), 1e-9)
            p = p + n * self._bump(p[0], y) * w * w
        return p

    def fz(self, x, y):
        """Depth of the sculpted face at (x, y)."""
        hs = self.hs
        u = min(1.0, abs(x) / max(hs.at(y)[1], 1e-6))
        w = min(1.0, (1 - u * u) ** 0.5 / 0.6)
        return hs.z(x, y) + self._bump(x, y) * w * w

    def neck_head(self, skin, eyes="black", face=True, jaw=1.0, female=False, brows="hair", lips="skin_dark",
                  neck_r=1.0, ears=True, nose=1.0, segs=None, top=None, mouth=True, age=0, brow=(0.0, 0.0, 1.0),
                  gaunt=0.0, eye_size=1.12):
        """top: cut the skull off at this height (hidden under a helmet). eyes: colour of the iris (an
        "iris_*" entry; hair / black mean brown eyes). age: 0 young, 1 lines round the eyes and mouth,
        2 old (forehead lines too). brow: (tilt, arch, weight) - tilt < 0 draws the inner ends down
        (a stern look). gaunt: hollow cheeks."""
        hs = self.hs = head_shape(jaw, female)
        self._bumps = self._face_bumps(female, jaw, gaunt) if face else []
        nr = neck_r * (1.0 if female else 1.12)  # a clear, strong neck
        # neck: leaning a little forward, wider at the base, with the throat in front
        nsecs = [((0, 1.43, -0.016), 0.072 * nr, 0.066 * nr, 0, 0), ((0, 1.5, -0.01), 0.056 * nr, 0.058 * nr, 0, 0),
                 ((0, 1.57, -0.002), 0.05 * nr, 0.054 * nr, 0, 0), ((0, 1.645, 0.0), 0.048 * nr, 0.052 * nr, 0, 0)]
        rings, _ = axis_rings(nsecs, 16 if self.hi else 14, 0.04)
        self.loft(rings, skin, "neck", subdiv=0)
        if face:  # more columns over the face than round the back of the skull
            segs = 30 if self.hi else 20
            warp = 0.5
        else:
            segs = 18 if self.hi else 16
            warp = 0.0
        y0, y1 = hs.rows[0][0], hs.rows[-1][0] if top is None else top
        if face:  # rows closer together over the features, wider over the crown
            fine = 0.0085 if self.hi else 0.0125
            ys, y = [y0], y0
            while y < y1 - 1e-6:
                k = 1.0 + 1.3 * (1.0 - _bump(y, 1.668, 0.06))
                y = min(y1, y + fine * k)
                ys.append(y)
            if len(ys) > 2 and ys[-1] - ys[-2] < fine * 0.5:
                ys.pop(-2)
        else:
            dy = self.res("hy") * 1.5
            n = max(6, int(math.ceil((y1 - y0) / dy)))
            ys = [y0 + (y1 - y0) * (i / n) ** 0.9 for i in range(n + 1)]
        angs = [2 * math.pi * j / segs for j in range(segs)]
        angs = [a + warp * math.cos(a) for a in angs]
        rings = [[self.head_point(a, y) for a in angs] for y in ys]
        if top is None:
            rings.append([v3(0, y1 + 0.001, hs.at(y1)[4])] * segs)
        self.loft(rings, skin, "head", cap0=True, cap1=top is not None, subdiv=0)
        tone = SKIN_TONES.get(skin, SKIN_TONES["skin"])
        if ears:
            for sx in (1, -1):
                self.ear(sx, skin, tone["crease"])
        if face:
            if lips is None or lips == skin or lips == "skin_dark":
                lips = tone["lip"]
            iris = IRIS.get(eyes, eyes if eyes in glb.PALETTE else "iris_brown")
            self.face(skin, iris, brows, lips, female, nose, mouth, tone, age, brow, eye_size)

    def ear(self, sx, skin, crease="skin_crease"):
        """Ear with form: the shell against the head, a rolled rim (helix) round its top and back,
        the lobe, a dark hollow (concha) and the tragus in front of it."""
        hs = self.hs
        y, z = 1.688, -0.012
        rx = hs.at(y)[1]
        secs = [((sx * (rx - 0.006), y, z), 0.024, 0.015, 0, 0), ((sx * (rx + 0.003), y + 0.002, z - 0.003), 0.027,
                                                                   0.017, 0, 0),
                ((sx * (rx + 0.008), y + 0.002, z - 0.006), 0.025, 0.0155, 0, 0)]
        rings, _ = axis_rings(secs, 10 if self.hi else 8, 0.006, side=(0, 1, 0))
        self.loft(rings, skin, "head", subdiv=0, cap1=True)
        cv, cu = y + 0.002, z - 0.006  # centre of the ear (height, depth)
        rim = []
        for ph, d in ((-58, 0.0045), (-20, 0.006), (25, 0.0075), (70, 0.0086), (112, 0.0086), (150, 0.0078),
                      (176, 0.007)):
            a = math.radians(ph)
            rim.append(v3(sx * (rx + d), cv + 0.0232 * math.cos(a), cu - 0.015 * math.sin(a)))
        self.tube_path(rim, [0.0022, 0.003, 0.0032, 0.0033, 0.0032, 0.003, 0.0], skin, "head",
                       sides=7 if self.hi else 4, tip=True)
        self.ball((sx * (rx + 0.0085), cv - 0.0215, cu + 0.0005), (0.0042, 0.0062, 0.0058), skin, "head", rings=3,
                  segs=8)  # lobe
        self.ball((sx * (rx + 0.0066), cv - 0.002, cu + 0.0012), (0.0034, 0.0098, 0.0068), crease, "head", rings=3,
                  segs=8)  # concha
        if self.hi:
            self.ball((sx * (rx + 0.0075), cv - 0.006, cu + 0.0098), (0.003, 0.0045, 0.0032), skin, "head", rings=2,
                      segs=6)  # tragus

    def face(self, skin, iris="iris_brown", brows="hair", lips="lip", female=False, nose=1.0, mouth=True, tone=None,
             age=0, brow=(0.0, 0.0, 1.0), eye_size=1.0):
        tone = tone or SKIN_TONES["skin"]
        tilt, arch, weight = brow
        for sx in (1, -1):
            self.eye(sx, skin, iris, female, eye_size)
            # brow: a flat, tapering strand along the brow ridge, thick at the inner end
            k = 0.75 if female else 1.0
            pts = []
            for xx, yy in ((0.0105, 1.7172 + tilt), (0.02, 1.7215 + tilt * 0.5), (0.033, 1.7248 + arch),
                           (0.0445, 1.7238 + arch * 0.6), (0.0545, 1.7192)):
                if female:
                    yy += 0.0012 * (xx > 0.025)
                pts.append(v3(sx * xx, yy, self.fz(sx * xx, yy) + 0.0012))
            wd = [x * weight * k for x in (0.0084, 0.009, 0.008, 0.006, 0.0022)]
            self.lock(pts, wd, 0.0048 * weight, brows, centre=(0, 1.7, -0.02), sides=6 if self.hi else 5)
        self.nose_mesh(skin, nose * (0.85 if female else 1.0))
        if age > 0:
            self.age_lines(tone["crease"], age, female)
        if not mouth:
            return
        self.mouth(skin, lips, female, tone)

    def eye(self, sx, skin, iris, female=False, size=1.0):
        """Almond eye: the white, a coloured iris with its pupil and a catch light, both lids and a
        dark lash line along the upper lid, so it reads at a distance."""
        ey, ex = 1.699, 0.033
        x = ex * sx
        z = self.fz(x, ey)
        w, h, d = 0.0128 * size, (0.0092 if female else 0.0085) * size, 0.0088
        zc = z - 0.0042
        self.ball((x, ey, zc), (w, h, d), "eye_white", "head", rings=4 if self.hi else 3, segs=10 if self.hi else 8)

        def front(dx, dy, out=0.0):
            q = max(0.0, 1.0 - (dx / w) ** 2 - (dy / h) ** 2)
            return zc + d * q ** 0.5 + out
        ri = 0.0058 * size
        self.ball((x, ey - 0.0004, front(0, 0) - 0.0012), (ri, ri * 1.04, 0.0019), iris, "head", rings=3,
                  segs=10 if self.hi else 8)
        self.ball((x, ey - 0.0004, front(0, 0) + 0.0004), (ri * 0.45, ri * 0.48, 0.0009), "pupil", "head", rings=2,
                  segs=6)
        self.ball((x + 0.0019, ey + 0.0015, front(0.0019, 0.0015) + 0.0009), (0.0011, 0.0011, 0.0005), "white",
                  "head", rings=2, segs=5)  # catch light
        # eyelids: the upper one shades the eye, the lower one closes the almond shape
        self.ball((x, ey + 0.0095 * size, z - 0.0032), (0.0142 * size, 0.0058, 0.0092), skin, "head", rings=3,
                  segs=8)
        self.ball((x, ey - 0.0084 * size, z - 0.0042), (0.0128 * size, 0.0034, 0.0082), skin, "head", rings=3,
                  segs=8)
        # lash line along the edge of the upper lid, flicking out at the outer corner
        pts, rad = [], []
        for f, r in ((-1.0, 0.0007), (-0.6, 0.0012), (-0.1, 0.0015), (0.45, 0.0016), (0.88, 0.0014),
                     (1.08, 0.0)):
            dx = f * 0.0128 * size
            yl = ey + 0.0095 * size - 0.0058 * max(0.0, 1.0 - (min(abs(f), 1.0) * 0.9) ** 2) ** 0.5 + 0.0005
            if f > 1.0:
                yl += 0.0018
            zl = front(min(abs(dx), w * 0.97) * (1 if dx >= 0 else -1), min(yl - ey, h * 0.9), 0.0006)
            pts.append(v3(x + sx * dx, yl, zl))
            rad.append(r * (1.25 if female else 1.0))
        self.tube_path(pts, rad, "lash", "head", sides=5 if self.hi else 4, tip=True)

    def age_lines(self, crease, age, female=False):
        """Lines of age: crow's feet, the folds from the nose to the mouth, forehead lines (age 2)."""
        fz = self.fz
        c = (0, 1.68, -0.03)
        sd = 5 if self.hi else 3

        def line(pts, w):
            pts = [v3(x, y, fz(x, y) + 0.0006) for x, y in pts]
            self.lock(pts, [w * 0.4, w, w, w * 0.4], 0.0012, crease, centre=c, sides=sd, tip=False)
        crow = (-0.002, 0.003) if age < 2 or not self.hi else (-0.003, 0.0015, 0.006)
        for sx in (1, -1):
            line([(sx * 0.0175, 1.666), (sx * 0.0215, 1.654), (sx * 0.0255, 1.642), (sx * 0.028, 1.631)], 0.0024)
            for dy in crow:
                line([(sx * 0.0465, 1.699 + dy), (sx * 0.0505, 1.6995 + dy * 1.3), (sx * 0.0545, 1.7 + dy * 1.7),
                      (sx * 0.0575, 1.7 + dy * 2.0)], 0.0016)
            line([(sx * 0.024, 1.6875), (sx * 0.031, 1.6855), (sx * 0.038, 1.6865), (sx * 0.044, 1.6895)], 0.0016)
        if age >= 2:
            for y in ((1.742, 1.754) if self.hi else (1.748,)):
                line([(-0.034, y - 0.002), (-0.012, y), (0.012, y), (0.034, y - 0.002)], 0.0016)

    def mouth(self, skin, lips=None, female=False, tone=None):
        """Upper and lower lip (a little fuller below) with a dark line between them and small
        creases at the corners."""
        tone = tone or SKIN_TONES["skin"]
        y = 1.634
        col = lips or skin
        w = 0.019 if female else 0.021
        for dy, h, d in ((0.0042, 0.0034, 0.0042), (-0.0046, 0.0044 if female else 0.0038, 0.0048)):
            secs = []
            for f in (-1.0, -0.6, 0.0, 0.6, 1.0):
                xx = f * w
                yy = y + dy * (1 - 0.3 * f * f) + (0.0008 if dy > 0 and abs(f) < 0.3 else 0.0)
                hh = h * (1 - 0.85 * f ** 4)
                secs.append(((xx, yy, self.fz(xx, yy) - 0.0016), hh, d * (1 - 0.7 * f ** 4), 0, 0))
            rings, _ = axis_rings(secs, 6, 0.011 if self.hi else 0.016, side=(0, 1, 0), cap0="round", cap1="round",
                                  n_cap=2 if self.hi else 1)
            self.loft(rings, col, "head", subdiv=0)
        secs = [((f * w * 1.05, y + 0.0004, self.fz(f * w, y) - 0.0002 + 0.0012 * (1 - f * f)), 0.0011, 0.0018, 0, 0)
                for f in (-1.0, 0.0, 1.0)]
        rings, _ = axis_rings(secs, 6 if self.hi else 4, 0.01 if self.hi else 0.02, side=(0, 1, 0), cap0="round",
                              cap1="round", n_cap=1)
        self.loft(rings, "nostril", "head", subdiv=0)
        for sx in (1, -1):  # corners of the mouth
            xx = sx * w * 1.08
            self.ball((xx, y + 0.0002, self.fz(xx, y) - 0.0004), (0.0022, 0.0026, 0.0016), tone["crease"], "head",
                      rings=2, segs=6)
        # the dip under the nose (philtrum) and the cleft under the lower lip
        for xx in (-0.0034, 0.0034):
            p0 = v3(xx, 1.652, self.fz(xx, 1.652) + 0.0004)
            p1 = v3(xx * 1.25, 1.6405, self.fz(xx, 1.6405) + 0.0005)
            self.capsule(p0, p1, 0.0011, 0.0013, skin, "head", sides=5, rings=1)

    def nose_mesh(self, skin, k=1.0):
        """Bridge running down from between the brows, a broad rounded tip and nostril wings with
        dark nostrils underneath: a nose that casts its own shadow."""
        fz = self.fz
        path = [(0.0, 1.713, -0.0055), (0.0, 1.697, 0.0006 * k), (0.0, 1.681, 0.0062 * k), (0.0, 1.6675, 0.0128 * k),
                (0.0, 1.6585, 0.0122 * k), (0.0, 1.6525, 0.0046 * k)]
        rad = [(0.0085, 0.0085), (0.0098, 0.0128), (0.0108, 0.0145), (0.0108 * k, 0.0124 * k),
               (0.0094 * k, 0.0086 * k), (0.0056 * k, 0.0038 * k)]
        pw = (1.55, 1.55, 1.7, 2.2, 2.3, 2.3)  # a ridge with sloping sides down the bridge, a round tip
        secs = [((x, y, fz(x, y) + dz), rx, rz, 0, 0, n) for (x, y, dz), (rx, rz), n in zip(path, rad, pw)]
        rings, _ = axis_rings(secs, 10 if self.hi else 8, 0.006 if self.hi else 0.009)
        self.loft(rings, skin, "head", subdiv=0, cap1=True)
        for sx in (1, -1):  # nostril wings and the nostrils under them
            self.ball((sx * 0.0118 * k, 1.6592, fz(0.0118 * k, 1.6592) + 0.0042 * k), (0.0074 * k, 0.0066, 0.0078 * k),
                      skin, "head", rings=3, segs=8)
            self.ball((sx * 0.0064 * k, 1.6548, fz(0.0064 * k, 1.6548) + 0.0102 * k), (0.0036 * k, 0.0017, 0.0048 * k),
                      "nostril", "head", rings=2, segs=6)

    def hair_cap(self, color, front=1.765, side=1.67, back=1.63, thick=0.012, puff=0.0, rows=4, segs=None,
                 joint="head", mat="cloth", shape=None, tuck=True, ridges=None, jag=None, twist=0.0, clumps=None,
                 flare=0.0, fall=None, hairline=None):
        """Hair (or a hood / cap) as a shell over the skull down to a hairline that runs from
        `front` (forehead) over `side` (temples) to `back` (nape).
        Hair (a colour with HAIR_SHADES) is combed into clumps running from the crown to the hairline:
        ridges = their height (a share of the thickness), jag = how far their tips hang below the
        hairline, twist = how far (radians) the clumps sweep round on the way down, clumps = how many.
        flare: extra volume towards the ends (a bob); fall: below this height the hair falls straight
        down instead of following the jaw and neck; hairline(a): the height of the hairline round
        the head (a in radians, pi/2 = the middle of the forehead) instead of front/side/back."""

        def hp(a, y, inf):
            if fall is not None and y < fall:
                q = hs.point(a, fall, inf)
                q[1] = y
                return q
            return hs.point(a, y, inf)
        hs = shape or self.hs
        top = hs.rows[-1][0]
        shades = HAIR_SHADES.get(color)
        ridges = (0.6 if shades else 0.0) if ridges is None else ridges
        jag = (0.006 if shades else 0.0) if jag is None else jag
        if shades:  # real hair: a thick mass with volume over the crown and big, readable clumps
            thick = thick * 1.45 + 0.005
            puff += 0.007
            ridges = min(1.1, ridges * 1.5 + 0.1)
            jag = jag * 1.6 + 0.003
        segs = max(segs or 0, self.res("head") - (0 if (shape is None or shape is self.hs) else 4))
        if ridges:
            clumps = clumps or (12 if self.hi else 9)
            segs = clumps * 4
        thick = max(thick, 0.009)
        rows = max(rows * 2, 7)

        def hl(a):
            if hairline is not None:
                return hairline(a)
            s = math.sin(a)
            return side + (front - side) * max(s, 0.0) ** 1.5 + (back - side) * max(-s, 0.0) ** 1.2

        rnd = np.random.default_rng(int(abs(front * 1000 + side * 100 + back * 10)) + segs)
        amp = rnd.uniform(0.55, 1.25, max(clumps or 1, 1))
        jit = rnd.uniform(-0.35, 0.35, max(clumps or 1, 1))

        def wave(j, f):  # -1..1 across a clump, uneven from clump to clump
            if not ridges:
                return 0.0
            c = (j // 4) % clumps
            return math.sin(2 * math.pi * j / 4 + twist * f * clumps) * amp[c]
        angs = [2 * math.pi * (j + (jit[(j // 4) % clumps] if ridges and j % 4 == 0 else 0.0)) / segs
                for j in range(segs)]
        rings = [[v3(0, top + (thick + puff) * 0.7, hs.at(top)[4])] * segs]
        for r in range(1, rows + 1):
            f = 1 - math.cos(math.pi / 2 * r / rows)
            ring = []
            for j, a in enumerate(angs):
                wv = wave(j, f)
                inf = thick * (1 + ridges * wv * (0.25 + 0.75 * f)) + puff * (1 - f) ** 1.5 + flare * f * f
                y = top - (top - hl(a)) * f - (jag * (0.5 + 0.5 * wv) if r == rows else 0.0)
                ring.append(hp(a, y, inf))
            rings.append(ring)
        if tuck:
            rings.append([hp(a, hl(a) - 0.004 - (jag * (0.5 + 0.5 * wave(j, 1.0))), 0.001 + flare * 0.7)
                          for j, a in enumerate(angs)])
        cols = None
        if shades:
            hi, lo = shades
            nr = len(rings) - 1

            def cols(i, j):
                f = i / nr
                w = (wave(j, f) + wave(j + 1, f)) / 2
                if w < -0.75:
                    return lo
                if w > 0.95 and 0.25 < f < 0.8:
                    return hi
                return color
        self.loft(rings, color, joint, mat, subdiv=0, colors=cols)

    def lock(self, pts, widths, thick, color, joint="head", centre=(0, 1.68, -0.01), sides=8, mat="cloth",
             tip=True, span=0.025):
        """Lock of hair: a flattened, tapering strand through pts lying on the head (its flat side
        faces away from `centre`), ending in a point."""
        pts = [v3(p) for p in pts]
        n = len(pts)
        c = v3(centre)
        rings = []
        for i in range(n):
            t = normalize(pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)])
            o = pts[i] - c
            o = normalize(o - t * float(np.dot(o, t)))
            sd = np.cross(o, t)
            if tip and i == n - 1:
                rings.append([pts[i]] * sides)
                continue
            w, th = widths[i] / 2, thick * (widths[i] / max(widths[0], 1e-6)) ** 0.5 / 2
            rings.append([pts[i] + sd * w * math.cos(2 * math.pi * k / sides) + o * th * math.sin(2 * math.pi * k / sides)
                          for k in range(sides)])
        self.loft(rings, color, joint, mat, cap0=True, cap1=not tip, span=span)

    def eyepiece(self, x, y, color, lens, r=0.028, depth=0.016, out=None, lens_mat="glow", joint="head", lift=0.0):
        """Round goggle / gas-mask eyepiece on the face: a rolled metal rim round a (glowing) lens.
        lift: how far the surface it sits on stands off the face (a mask, a hood)."""
        z = self.hs.z(x, y) + lift
        ax = normalize(v3(x * 3.0, 0.0, 1.0) if out is None else v3(out))
        base = v3(x, y, z - 0.006)
        self.revolve(base, ax, [(r * 0.9, 0.0), (r * 1.06, depth * 0.55), (r * 1.04, depth + 0.001),
                                (r * 0.9, depth + 0.003), (r * 0.82, depth)], color, joint, "metal", segs=12)
        self.revolve(base, ax, [(r * 0.83, depth - 0.002), (r * 0.5, depth + 0.001), (0.0, depth + 0.0016)], lens,
                     joint, lens_mat, segs=12)

    def shell(self, rows, color, joint, thick=0.008, segs=None, shape=None, mat="cloth"):
        """Shell moulded over the head (or `shape`): rows (y, a0, a1, inflate), the arc from angle a0
        to a1 in degrees (90 = front, 0 = the left side). Only its outside is built: the edges roll
        round and tuck into the head, so there is no inner surface to pay for."""
        hs = shape or self.hs
        if segs is None:
            arc = max(math.radians(abs(a1 - a0)) * max(hs.at(y)[1], hs.at(y)[2]) for y, a0, a1, _ in rows)
            segs = max(8, int(math.ceil(arc / (0.02 if self.hi else 0.026))))
        tuck = 0.003

        def ring(y, a0, a1, inf, t):
            d = 4.0 if a1 > a0 else -4.0
            angs = [math.radians(a0 + (a1 - a0) * k / segs) for k in range(segs + 1)]
            out = [hs.point(math.radians(a0 - d), y, -tuck)]
            out += [hs.point(a, y, inf + t) for a in angs]
            out += [hs.point(math.radians(a1 + d), y, -tuck), hs.point(math.radians(a1), y, -0.012),
                    hs.point(math.radians((a0 + a1) / 2), y, -0.02), hs.point(math.radians(a0), y, -0.012)]
            return out
        (y0, *r0), (y1, *r1) = rows[0], rows[-1]
        dy0 = -0.005 if y0 < rows[1][0] else 0.005
        rings = [ring(y0 + dy0, r0[0], r0[1], r0[2], -tuck - r0[2])]
        rings += [ring(y, a0, a1, inf, thick) for y, a0, a1, inf in rows]
        rings.append(ring(y1 - dy0, r1[0], r1[1], r1[2], -tuck - r1[2]))
        self.loft(rings, color, joint, mat, cap0=True, cap1=True, span=0.03)

    def peaked_cap(self, crown, band, visor="black", badge="steel", base_y=1.768, r=0.104, top_r=0.138,
                   h=0.112, tilt=-3.0, piping=None, joint="head", saddle=0.0):
        """Peaked service cap: band, wide crown, visor and badge. saddle: how far the front of the
        crown is swept up above the back (a tall parade cap). It sits high on the head, the band
        above the brows and the visor short and nearly level, so the eyes show under it even from
        the game camera above."""
        r, top_r, h = r + 0.017, top_r + 0.021, h * 1.12  # sized over the fuller hair, a crown that reads
        R = rot_x(math.radians(tilt))
        ax = R @ v3(0, 1, 0)
        base = v3(0, base_y, -0.006)
        prof = [(r - 0.008, 0.0), (r, 0.002), (r + 0.003, 0.046), (r + 0.004, 0.05), (top_r - 0.012, h * 0.74),
                (top_r, h * 0.86), (top_r - 0.006, h * 0.97), (top_r - 0.03, h), (0.0, h + 0.002)]
        cols = [band, band, piping or band, crown, crown, crown, crown, crown]
        segs = 22 if self.hi else 18
        if saddle:
            rings = []
            for rad, hh in prof:
                k = min(1.0, max(0.0, (hh - 0.05) / (h * 0.86 - 0.05)))
                ring = []
                for j in range(segs):
                    a = 2 * math.pi * j / segs
                    lift = max(0.0, math.sin(a)) ** 1.5  # sin(a) = 1 at the front
                    q = v3(rad * math.cos(a) * (1 + 0.04 * lift * k), hh + saddle * lift * k,
                           rad * math.sin(a) + 0.35 * saddle * lift * k)
                    ring.append(base + R @ q)
                rings.append(ring)
            self.loft(rings, crown, joint, colors=cols, subdiv=0)
        else:
            self.revolve(base, ax, prof, crown, joint, segs=segs, colors=cols)
        # visor: a stiff curved peak over the eyes
        bill(self, base + R @ v3(0, 0.01, 0), R, r + 0.001, 0.068, visor, span=72.0, drop=0.012, thick=0.009,
             joint=joint, mat="metal")
        if badge:
            p = base + R @ v3(0, 0.068 + saddle * 0.4, r + 0.017 + saddle * 0.12)
            self.rbox(p, (0.034, 0.03, 0.008), badge, joint, "metal", bevel=0.003, rot=R @ rot_x(-0.45))

    def visor_strip(self, base, r, a0, a1, y0, y1, color, joint, mat="metal", segs=8, thick=0.008, axis_r=None,
                    smooth=False):
        """Curved plate (part of a cylinder of radius r around the vertical axis through base)."""
        rings = []
        for i in range(segs + 1):
            a = math.radians(a0 + (a1 - a0) * i / segs)
            d = v3(math.sin(a), 0, math.cos(a))
            rings.append([base + d * (r + thick) + v3(0, y1, 0), base + d * (r + thick) + v3(0, y0, 0),
                          base + d * r + v3(0, y0, 0), base + d * r + v3(0, y1, 0)])
        if smooth:  # rounded edges: the outer face shades smoothly round the curve
            e = min(thick * 0.4, abs(y1 - y0) * 0.2)
            rings = [[base + d * (r + thick) + v3(0, y1 - e, 0), base + d * (r + thick) + v3(0, y0 + e, 0),
                      base + d * (r + thick * 0.4) + v3(0, y0, 0), base + d * r + v3(0, y0 + e * 0.5, 0),
                      base + d * r + v3(0, y1 - e * 0.5, 0), base + d * (r + thick * 0.4) + v3(0, y1, 0)]
                     for d in (v3(math.sin(math.radians(a0 + (a1 - a0) * i / segs)), 0,
                                  math.cos(math.radians(a0 + (a1 - a0) * i / segs))) for i in range(segs + 1))]
        self.loft(rings, color, joint, mat, smooth=smooth, cap0=True, cap1=True, subdiv=0)


# ---------------------------------------------------------------------------
# Weapons (all bound to the "weapon" joint; rest pose points along +Z)
# ---------------------------------------------------------------------------

def weapon_origin(b: Body):
    return b.P("weapon") / b.s


def blade_sec(edge, back, th, back_th=0.4, ridge=0.42):
    """Single-edged blade section (u across, v thickness): sharp edge at u=edge with its own
    narrow bevel, the main grind up to the ridge, flat to the spine at u=back."""
    rid = back + ridge * (edge - back)
    bev = edge + 0.14 * (back - edge)
    return [(edge, 0.0), (bev, th * 0.3), (rid, th / 2), (back, th * back_th / 2), (back, -th * back_th / 2),
            (rid, -th / 2), (bev, -th * 0.3)]


def edged(base, quads, edge="steel_edge"):
    """Per-quad colours for a blade loft: the honed bevels (quads between the section points
    listed) bright, the rest of the blade its base colour."""
    return lambda i, j: edge if j in quads else base


SINGLE_EDGE = (0, 6)  # bevel quads of a blade_sec section
DOUBLE_EDGE = (0, 2, 3, 5)  # of a diamond section


def diamond(w, th, cu=0.0):
    """Double-edged section with flats along the middle and bevelled edges."""
    return [(cu + w / 2, 0.0), (cu + w * 0.18, th / 2), (cu - w * 0.18, th / 2), (cu - w / 2, 0.0),
            (cu - w * 0.18, -th / 2), (cu + w * 0.18, -th / 2)]


def wrap(b, o, z0, z1, r, color, step=0.04, joint="weapon", sides=6, axis=(0, 0, 1)):
    """Leather/cord wrapping: a ribbed sleeve from z0 to z1 along the weapon axis."""
    n = max(2, int(round((z1 - z0) / step)))
    L = z1 - z0
    prof = [(r * 0.86, -0.004)] + [(r * (1.0 if i % 2 == 0 else 1.07), L * i / n) for i in range(n + 1)]
    prof += [(r * 0.86, L + 0.004)]
    b.revolve(v3(o) + v3(axis) * z0, axis, prof, color, joint, segs=max(sides, 10))


def collar(b, o, z, r, h, color, mat="metal", joint="weapon", sides=6, axis=(0, 0, 1)):
    b.revolve(v3(o) + v3(axis) * z, axis, [(r * 0.8, 0.0), (r, h * 0.25), (r, h * 0.75), (r * 0.8, h)], color, joint,
              mat, segs=max(sides, 8 if r < 0.025 else 10))


def glaive(b: Body):
    o = weapon_origin(b)
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    Z = (0, 0, 1)
    # ash haft, very slightly swelling in the middle
    b.lathe(W(-0.79), Z, [(0.025, 0.0), (0.0275, 0.9), (0.0265, 1.6), (0.025, 1.9)], "wood_dark", "weapon",
            sides=10, caps=False)
    for z0, z1 in ((-0.13, 0.13), (0.42, 0.74)):  # leather grips where the hands hold it
        wrap(b, o, z0, z1, 0.029, "leather", sides=10, step=0.05)
        collar(b, o, z1 + 0.004, 0.031, 0.016, "steel_dark", sides=10)
    # butt spike
    b.lathe(W(-0.96), Z, [(0.0, 0.0), (0.024, 0.1), (0.029, 0.112), (0.029, 0.125), (0.022, 0.185)], "steel_dark",
            "weapon", "metal", sides=10, caps=False, crease=35)
    # forged socket with a raised ring
    b.lathe(W(1.08), Z, [(0.021, 0.0), (0.027, 0.05), (0.032, 0.058), (0.032, 0.07), (0.026, 0.078), (0.028, 0.17),
                         (0.031, 0.19), (0.0, 0.2)], "steel_dark", "weapon", "metal", sides=10, caps=False, crease=35)
    # gilded guard bar with ball finials
    b.capsule(W(1.268, 0, -0.07), W(1.268, 0, 0.07), 0.021, 0.021, "gold", "weapon", "metal", sides=10, rings=2)
    b.rbox(W(1.268), (0.05, 0.05, 0.052), "gold", "weapon", "metal", bevel=0.016)
    for sy in (1, -1):
        b.ball(W(1.268, 0, sy * 0.082), 0.024, "gold", "weapon", "metal", rings=4, segs=8)
    # broad single-edged blade: straight back, bellied edge sweeping up into the point
    st = [(1.285, 0.044, -0.036, 0.024), (1.40, 0.08, -0.042, 0.025), (1.56, 0.118, -0.041, 0.023),
          (1.74, 0.124, -0.026, 0.019), (1.88, 0.1, 0.006, 0.014), (1.98, 0.07, 0.036, 0.009)]
    rings = [place(o, t, blade_sec(e, bk, th), u=(0, 1, 0), v=(1, 0, 0)) for t, e, bk, th in st]
    rings.append([W(2.04, 0, 0.058)] * len(rings[0]))
    b.loft(rings, "steel", "weapon", "metal", smooth=False, cap0=True, colors=edged("steel", SINGLE_EDGE))
    # langets: steel straps from the socket down the haft, riveted through
    for sx in (1, -1):
        b.rbox(W(1.02, sx * 0.0215), (0.006, 0.016, 0.16), "steel_dark", "weapon", "metal", bevel=0.002,
               taper=(1.0, 0.7))
        for z in (0.97, 1.06, 1.15):
            b.ball(W(z, sx * (0.0255 if z < 1.1 else 0.032)), (0.004, 0.0055, 0.0055), "steel", "weapon", "metal",
                   rings=2, segs=6)
    # fuller (blood groove) on both faces
    for sx in (1, -1):
        b.seg(W(1.33, sx * 0.0105, -0.008), W(1.72, sx * 0.009, 0.0), 0.016, 0.004, "steel_dark", "weapon",
              out=(sx, 0, 0), mat="metal", bevel=0.001)
    # back spike
    ax = normalize(v3(0, -0.11, 0.17))
    u = normalize(np.cross(v3(1, 0, 0), ax))
    base = W(1.33, 0, -0.024)
    rings = [place(base, t, diamond(w, th), u=u, v=(1, 0, 0), axis=ax) for t, w, th in ((0.0, 0.05, 0.016),
                                                                                      (0.07, 0.03, 0.012))]
    rings.append([base + ax * 0.165] * len(rings[0]))
    b.loft(rings, "steel_dark", "weapon", "metal", smooth=False, cap0=True)
    # red cloth tied under the blade
    b.ball(W(1.115, 0, -0.024), (0.03, 0.024, 0.03), "red", "weapon", rings=4, segs=8)
    b.strap([W(1.115, 0, -0.03), W(1.1, 0.004, -0.12), W(1.07, 0.006, -0.22)], 0.045, 0.01, "red", "weapon",
            outs=[(1, 0, 0)], widths=[0.034, 0.045, 0.04])
    b.seg(W(1.125, 0, -0.03), W(1.16, -0.008, -0.18), 0.04, 0.009, "red_dark", "weapon", out=(1, 0, 0.2),
          taper=(0.7, 1))


def rifle(b: Body, cloth=None, sling="leather"):
    """Bolt-action service rifle with a knife bayonet; the right hand holds the wrist of the stock."""
    o = weapon_origin(b)
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    Z = (0, 0, 1)
    X, Y = (1, 0, 0), (0, 1, 0)
    stock(b, o, [  # z, width, bottom, top: butt, comb, the wrist, the fore-end (chunky, to read at a distance)
        (-0.395, 0.05, -0.136, 0.026), (-0.33, 0.054, -0.128, 0.028), (-0.24, 0.054, -0.108, 0.027),
        (-0.15, 0.049, -0.084, 0.024), (-0.09, 0.042, -0.062, 0.02), (-0.03, 0.04, -0.054, 0.019),
        (0.02, 0.05, -0.05, 0.03), (0.22, 0.052, -0.046, 0.033), (0.5, 0.045, -0.034, 0.032),
        (0.62, 0.038, -0.024, 0.029)], "wood", butt="gunmetal", butt_t=0.02)
    # upper hand guard over the barrel
    b.lathe(W(0.24, 0, 0.046), Z, [(0.013, 0.0), (0.0185, 0.01), (0.019, 0.13), (0.0185, 0.25), (0.013, 0.262)],
            "wood", "weapon", sides=10, caps=True, crease=60)
    # receiver, bolt and bolt handle (on the right side = -X)
    b.lathe(W(-0.06, 0, 0.042), Z, [(0.0, -0.004), (0.011, 0.0), (0.012, 0.006), (0.012, 0.06), (0.016, 0.066),
                                    (0.016, 0.26)], "gunmetal", "weapon", "metal", sides=10, caps=True, crease=60)
    b.tube(W(0.02, -0.01, 0.046), W(0.03, -0.046, 0.026), 0.0045, 0.0045, "steel", "weapon", "metal", sides=6)
    b.ball(W(0.03, -0.05, 0.024), 0.011, "steel", "weapon", "metal", rings=4, segs=8)
    # barrel, muzzle and sights
    b.lathe(W(0.2, 0, 0.042), Z, [(0.0135, 0.0), (0.012, 0.58), (0.014, 0.585), (0.014, 0.605), (0.007, 0.606)],
            "gunmetal", "weapon", "metal", sides=10, caps=True)
    b.rbox(W(0.785, 0, 0.058), (0.006, 0.018, 0.012), "gunmetal", "weapon", "metal", bevel=0.0025)
    b.rbox(W(0.21, 0, 0.058), (0.024, 0.012, 0.03), "gunmetal", "weapon", "metal", bevel=0.004)
    # barrel band
    b.loft([place(o, 0.52 + dz, sect(0.046 + g, 0.09 + g, 2.6, 12, cv=0.015), u=X, v=Y)
            for dz, g in ((-0.009, -0.002), (-0.007, 0.002), (0.007, 0.002), (0.009, -0.002))], "steel", "weapon",
           "metal", subdiv=0)
    # trigger guard, trigger and magazine floor plate
    b.strap([W(0.075, 0, -0.044), W(0.05, 0, -0.08), W(-0.012, 0, -0.056)], 0.008, 0.004, "gunmetal", "weapon",
            outs=[(0, -1, 0)] * 2, mat="metal")
    b.rbox(W(0.04, 0, -0.06), (0.004, 0.024, 0.006), "steel", "weapon", "metal", bevel=0.0015)
    b.rbox(W(0.13, 0, -0.046), (0.03, 0.01, 0.08), "gunmetal", "weapon", "metal", bevel=0.004)
    # sling from the front band to the butt
    if sling:
        b.strap([W(0.51, 0, -0.03), W(0.15, 0, -0.1), W(-0.28, 0, -0.112)], 0.024, 0.005, sling, "weapon",
                outs=[(0, -1, 0)] * 2)
    # knife bayonet under the muzzle: handle, cross guard and a bevelled blade
    b.rbox(W(0.77, 0, 0.012), (0.02, 0.022, 0.062), "steel_dark", "weapon", "metal", bevel=0.006)
    b.rbox(W(0.80, 0, 0.026), (0.012, 0.05, 0.01), "steel_dark", "weapon", "metal", bevel=0.004)
    rings = [place(o, z, diamond(w, th, cu=0.012), u=Y, v=X) for z, w, th in ((0.805, 0.032, 0.008),
                                                                            (0.96, 0.027, 0.007))]
    rings.append([W(1.04, 0, 0.012)] * len(rings[0]))
    b.loft(rings, "steel", "weapon", "metal", smooth=False, cap0=True, colors=edged("steel", DOUBLE_EDGE))
    # rear sight leaf on the receiver ring, the sling swivels
    b.rbox(W(0.235, 0, 0.074), (0.018, 0.006, 0.02), "steel", "weapon", "metal", bevel=0.002)
    for z, y in ((0.51, -0.036), (-0.27, -0.118)):
        b.lathe(W(z, 0, y - 0.006), X, [(0.007, -0.002), (0.011, -0.002), (0.011, 0.002), (0.007, 0.002)], "steel",
                "weapon", "metal", sides=6, caps=False)
    if cloth:  # rag knotted around the fore-end
        b.loft([place(o, z, sect(w, h, 2.4, 10, cv=0.002), u=X, v=Y)
                for z, w, h in ((0.465, 0.04, 0.06), (0.47, 0.05, 0.07), (0.515, 0.05, 0.07), (0.52, 0.04, 0.06))],
               cloth, "weapon", cap0=True, cap1=True, subdiv=0)
        b.strap([W(0.5, 0, -0.03), W(0.49, 0.006, -0.09), W(0.47, 0.01, -0.15)], 0.04, 0.008, cloth, "weapon",
                outs=[X], widths=[0.03, 0.04, 0.034])


def saber(b: Body):
    o = weapon_origin(b)
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    Z = (0, 0, 1)
    # leather grip with gilt wire, pommel cap
    b.lathe(W(-0.115), Z, [(0.016, 0.0), (0.02, 0.02), (0.022, 0.1), (0.0195, 0.18), (0.018, 0.19)], "black",
            "weapon", sides=8, caps=False)
    for z in (-0.07, -0.02, 0.03):
        collar(b, o, z, 0.023, 0.007, "gold")
    b.lathe(W(-0.16), Z, [(0.0, 0.0), (0.019, 0.006), (0.026, 0.024), (0.022, 0.04), (0.016, 0.047)], "gold",
            "weapon", "metal", sides=8, caps=False)
    # guard plate and knuckle bow (on the edge side, -Y)
    b.rbox(W(0.083, 0, -0.018), (0.042, 0.096, 0.015), "gold", "weapon", "metal", bevel=0.005)
    pts = [W(0.083, 0, -0.05), W(0.06, 0, -0.078), W(0.01, 0, -0.09), W(-0.05, 0, -0.086), W(-0.105, 0, -0.06),
           W(-0.135, 0, -0.022)]
    outs = [(0, -1, 0.5), (0, -1, 0.2), (0, -1, 0), (0, -1, -0.3), (0, -0.6, -1)]
    b.strap(pts, 0.015, 0.006, "gold", "weapon", outs=outs, mat="metal")
    # curved single-edged blade (edge towards -Y, the back curving up): broad, to read at a distance
    st = []
    for t, w, th in ((0.09, 0.044, 0.011), (0.3, 0.043, 0.01), (0.6, 0.04, 0.009), (0.84, 0.035, 0.0075),
                     (0.925, 0.027, 0.006)):
        yc = 0.045 * ((t - 0.09) / 0.88) ** 2
        st.append((t, yc - w / 2, yc + w / 2, th))
    rings = [place(o, t, blade_sec(e, bk, th), u=(0, 1, 0), v=(1, 0, 0)) for t, e, bk, th in st]
    rings.append([W(0.985, 0, 0.052)] * len(rings[0]))
    b.loft(rings, "steel", "weapon", "metal", smooth=False, cap0=True, colors=edged("steel", SINGLE_EDGE))
    for sx in (1, -1):  # fuller along the back of the blade
        b.seg(W(0.12, sx * 0.0032, 0.0062), W(0.55, sx * 0.0028, 0.0145), 0.006, 0.0016, "steel_dark", "weapon",
              out=(sx, 0, 0), mat="metal", bevel=0.0006)


def gear_mace(b: Body):
    o = weapon_origin(b)
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    Z = (0, 0, 1)
    # lacquered steel shaft with gilt collars and two grips
    b.lathe(W(-0.56), Z, [(0.028, 0.0), (0.03, 0.8), (0.032, 1.5)], "black", "weapon", "metal", sides=8, caps=False)
    wrap(b, o, -0.14, 0.14, 0.033, "leather", step=0.05)
    wrap(b, o, 0.38, 0.62, 0.034, "leather", step=0.05)
    for z in (-0.17, 0.155, 0.35, 0.635, 0.8):
        collar(b, o, z, 0.04, 0.022, "gold")
    b.lathe(W(-0.66), Z, [(0.0, 0.0), (0.024, 0.01), (0.046, 0.04), (0.046, 0.07), (0.036, 0.1), (0.03, 0.11)],
            "gold", "weapon", "metal", sides=8, caps=False, crease=35)  # pommel
    # head: chamfered hub, gear teeth running along the shaft, gilt bolts and a crown spike
    b.revolve(W(0.82), Z, [(0.0, -0.002), (0.03, 0.0), (0.05, 0.03), (0.12, 0.1), (0.15, 0.13), (0.155, 0.16),
                           (0.155, 0.56), (0.15, 0.59), (0.1, 0.61), (0.05, 0.615), (0.0, 0.617)], "gunmetal",
              "weapon", "metal", segs=20)
    b.revolve(W(1.135), Z, [(0.158, 0.0), (0.163, 0.01), (0.163, 0.08), (0.158, 0.09)], "red", "weapon", segs=20)
    for i in range(10):
        a = 2 * math.pi * (i + 0.5) / 10
        d = v3(math.cos(a), math.sin(a), 0)
        tg = v3(-math.sin(a), math.cos(a), 0)
        b.rbox(W(1.175) + d * 0.178, (0.064, 0.06, 0.38), "steel_dark", "weapon", "metal", bevel=0.01,
               rot=np.column_stack([-tg, d, v3(0, 0, 1)]), taper=(0.62, 0.9))
    for i in range(6):
        a = 2 * math.pi * i / 6
        b.ball(W(1.432, 0.11 * math.cos(a), 0.11 * math.sin(a)), (0.016, 0.016, 0.01), "gold", "weapon", "metal",
               rings=3, segs=8)
    b.lathe(W(1.43), Z, [(0.085, 0.0), (0.075, 0.035), (0.032, 0.14), (0.0, 0.23)], "steel", "weapon", "metal",
            sides=8, smooth=False, caps=False)


# ---------------------------------------------------------------------------
# Shared clothing / gear pieces
# ---------------------------------------------------------------------------

def armband(b: Body, color, stripe=None, arm_r=1.0, s="L"):
    """Armband around the upper arm (between 30 % and 56 % of the way to the elbow)."""
    b.limb_band(s, "upperarm", 0.3, 0.56, color, arm_r, gap=0.005, lip=0.004)
    if stripe:
        b.limb_band(s, "upperarm", 0.395, 0.47, stripe, arm_r, gap=0.0075, lip=0.002)


def buckle(b: Body, y, color, joint, inflate, w=0.05, h=0.042, x=0.0):
    """Belt buckle: a rounded frame with the prong across it."""
    p, R = b.on(x, y, 1, inflate)
    b.rbox(p + R @ v3(0, 0, 0.002), (w, h, 0.008), color, joint, "metal", bevel=0.003, rot=R)
    b.rbox(p + R @ v3(0, 0, 0.0055), (w * 0.62, h * 0.5, 0.004), "black", joint, bevel=0.0015, rot=R)
    b.rbox(p + R @ v3(0, 0, 0.0075), (w * 0.72, 0.005, 0.004), color, joint, "metal", bevel=0.0015, rot=R)


def pouch(b: Body, x, y, color, joint, inflate, w=0.06, h=0.065, d=0.04, flap=None, side=1):
    """Belt pouch: a soft-cornered box, a rounded lid over the top and a press stud."""
    w, h, d = w * 1.25, h * 1.2, d * 1.35  # bulky enough to read at a distance
    p, R = b.on(x, y, side, inflate)
    b.rbox(p + R @ v3(0, -0.003, d / 2), (w, h - 0.006, d), color, joint, bevel=min(w, h, d) * 0.24, rot=R,
           taper=(1.0, 0.94))
    b.rbox(p + R @ v3(0, h * 0.3, d / 2 + 0.003), (w + 0.006, h * 0.42, d + 0.007), flap or color, joint,
           bevel=min(h * 0.16, 0.008), rot=R)
    b.ball(p + R @ v3(0, h * 0.2, d + 0.007), (0.006, 0.006, 0.003), "steel_dark", joint, "metal", rings=3, segs=6)


def shoulder_boards(b: Body, color, pip=None, mat="cloth", w=1.0):
    for sx in (1, -1):
        R = rot_z(-sx * 0.36)
        b.rbox((sx * 0.176 * w, 1.512, -0.008), (0.11 * w, 0.018, 0.066), color, "chest", mat, bevel=0.007, rot=R)
        if pip:
            b.ball((sx * 0.19 * w, 1.513, -0.008), (0.011, 0.008, 0.011), pip, "chest", "metal", rings=3, segs=8)


def stand_collar(b: Body, color, r=0.066, h=0.05, y=1.498, piping=None):
    """Stand-up collar seated on the shoulders, closing round the neck (radius r at its top,
    y + h), with a rolled upper edge; piping: colour of a cord along the top edge."""
    base = 1.512
    r = r * 1.12 + 0.006  # standing off the (thicker) neck, with air inside it
    h = h * 1.2
    top = max(y + h, base + 0.022)
    H = top - base
    b.neck_loft([(base - 0.014, 0.0, -0.01), (base, 0.0, 0.0), (base + 0.35 * H, 0.6, 0.007),
                 (base + 0.8 * H, 0.97, 0.006), (top, 1.0, 0.0), (top - 0.005, 1.0, -0.01),
                 (top - 0.018, 1.0, -0.014)], r, color, "chest")
    if piping:
        b.neck_loft([(top - 0.008, 1.0, 0.0), (top - 0.006, 1.0, 0.0045), (top + 0.0008, 1.0, 0.004),
                     (top + 0.0015, 1.0, -0.005)], r, piping, "chest")


def shirt_collar(b: Body, color, open_=0.03, r=0.064):
    """Fold-down shirt collar: a band round the neck and two pointed flaps on the chest."""
    stand_collar(b, color, r=r, h=0.04, y=1.494)
    for sx in (1, -1):
        b.applique([(sx * open_ * 0.3, 1.5), (sx * 0.08 * r / 0.064, 1.51), (sx * 0.066 * r / 0.064, 1.462),
                    (sx * 0.022, 1.44)][::sx],
                   color, "chest", inflate=0.002, thick=0.006)


def torso_strap(b: Body, x0, y0, x1, y1, width, color, inflate=0.01, thick=0.006, back=True, n=4):
    """Diagonal strap from (x0, y0) on the front over the shoulder to (x1, y1) on the back...
    passes the front from the shoulder (x0, y0) down to (x1, y1); joints follow the height."""
    pts, outs, js = [], [], []
    for i in range(n + 1):
        t = i / n
        p, R = b.on(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, 1, inflate)
        pts.append(p)
        outs.append(R[:, 2])
    js = ["chest" if (pts[i][1] + pts[i + 1][1]) / 2 > 1.22 else "spine" for i in range(n)]
    b.strap(pts, width, thick, color, js, outs=outs[:-1])
    if back:
        pts, outs = [], []
        for i in range(n + 1):
            t = i / n
            p, R = b.on(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, -1, inflate)
            pts.append(p)
            outs.append(R[:, 2])
        js = ["chest" if (pts[i][1] + pts[i + 1][1]) / 2 > 1.22 else "spine" for i in range(n)]
        b.strap(pts, width, thick, color, js, outs=outs[:-1])
        # over the shoulder
        f, _ = b.on(x0, y0, 1, inflate)
        bk, _ = b.on(x0, y0, -1, inflate)
        top = v3(x0 * 1.02, 1.512 + inflate + 0.004, -0.01)
        b.strap([f, top, bk], width, thick, color, "chest", outs=[(0, 1, 0.5), (0, 1, -0.5)])


def bandolier(b: Body, x0, y0, x1, y1, color="leather", loops="brown_dark", tips="bronze", n=7, inflate=0.014,
              width=0.05, t0=0.2, t1=0.8):
    """Cartridge bandolier across the chest: a broad strap over the shoulder with a row of fat
    leather loops along the front, the brass noses of the rounds showing above them."""
    torso_strap(b, x0, y0, x1, y1, width, color, inflate=inflate, thick=0.008, n=4)
    ang = math.atan2(y1 - y0, x1 - x0) + math.pi / 2  # loops stand across the strap
    for i in range(n):
        t = t0 + (t1 - t0) * i / max(1, n - 1)
        x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        p, R = b.on(x, y, 1, inflate + 0.008)
        j = "chest" if y > 1.22 else "spine"
        Rl = R @ rot_z(ang - math.pi / 2 if ang > 0 else ang + math.pi / 2)
        b.rbox(p + R[:, 2] * 0.004, (0.019, 0.042, 0.016), loops, j, bevel=0.004, rot=Rl)
        b.ball(p + R[:, 2] * 0.006 + Rl @ v3(0, 0.026, 0), (0.0075, 0.012, 0.0075), tips, j, "metal", rings=2,
               segs=5)


def y_straps(b: Body, color, inflate=0.008, back=True):
    for sx in (1, -1):
        torso_strap(b, sx * 0.115, 1.46, sx * 0.09, 1.06, 0.03, color, inflate, back=False, n=3)
        if back:
            pts, outs = [], []
            for y in (1.46, 1.3, 1.14):
                p, R = b.on(sx * 0.11, y, -1, inflate)
                pts.append(p)
                outs.append(R[:, 2])
            b.strap(pts, 0.03, 0.006, color, "chest", outs=outs[:-1])
        f, _ = b.on(sx * 0.115, 1.46, 1, inflate)
        bk, _ = b.on(sx * 0.11, 1.46, -1, inflate)
        b.strap([f, v3(sx * 0.118, 1.505, -0.012), bk], 0.03, 0.006, color, "chest", outs=[(0, 1, 0.5), (0, 1, -0.5)])


def tunic_skirt(b: Body, color, length=0.82, w=1.0, d=1.0, hem=None, flare=0.0):
    """Tunic / coat skirt below the belt, flaring a little towards the hem."""
    yb = length
    flare += 0.01  # every skirt flares out from the waist
    rows = [(1.05, 0.08 * w, 0.09 * w, 0.106 * d, 0.11 * d),
            (0.96, 0.088 * w, 0.108 * w, 0.124 * d, 0.13 * d)]
    if yb < 0.8:
        rows.append((0.78, 0.096 * w, 0.114 * w + flare * 0.5, 0.132 * d + flare * 0.5, 0.138 * d + flare * 0.5))
    rows.append((yb, 0.1 * w, 0.116 * w + flare, 0.134 * d + flare, 0.14 * d + flare))
    b.skirt(rows, color, hem=hem)


def gas_mask(b: Body, lens="glow_red", body="black", canister="filter"):
    """Rubber face piece moulded over the face, two round eyepieces, the snout and a ribbed filter."""
    hs = b.hs
    b.shell([(1.588, 40, 140, 0.004), (1.605, 22, 158, 0.007), (1.635, 8, 172, 0.009), (1.67, 2, 178, 0.009),
             (1.705, 6, 174, 0.009), (1.73, 22, 158, 0.007), (1.746, 44, 136, 0.003)], body, "head", thick=0.006)
    for sx in (1, -1):
        b.eyepiece(sx * 0.037, 1.698, "steel_dark", lens, r=0.029, depth=0.02, lift=0.012)
    ax = normalize(v3(0, -0.42, 1))
    base = v3(0, 1.628, hs.z(0, 1.628) + 0.004)
    b.revolve(base, ax, [(0.04, -0.006), (0.047, 0.012), (0.042, 0.036), (0.036, 0.05)], body, "head", segs=12)
    c = base + ax * 0.046
    b.revolve(c, ax, [(0.03, 0.0), (0.043, 0.005), (0.043, 0.027), (0.038, 0.032), (0.043, 0.037), (0.043, 0.062),
                      (0.032, 0.07), (0.0, 0.072)], canister, "head", "metal", segs=12,
              colors=["steel_dark", canister, "steel_dark", "steel_dark", canister, "steel_dark", "black"])


def mask_case(b: Body, c, joint, color="army", r=0.044, h=0.2, tilt=0.35):
    """Fluted steel gas-mask case hanging at the hip: ribbed can, a hinged lid with its catch and
    the strap lugs."""
    ax = normalize(v3(0, math.cos(tilt), -math.sin(tilt)))
    base = v3(c) - ax * h / 2
    prof = [(0.0, 0.0), (r * 0.85, 0.002), (r, 0.01)]
    for i in range(3):  # flutes round the can
        y = 0.04 + i * (h - 0.09) / 2
        prof += [(r, y - 0.012), (r * 1.06, y), (r, y + 0.012)]
    prof += [(r, h - 0.03), (r * 1.08, h - 0.026), (r * 1.08, h - 0.008), (r * 0.8, h), (0.0, h + 0.002)]
    cols = [color] * (len(prof) - 1)
    cols[-3:] = [FOLD.get(color, color)] * 3
    b.revolve(base, ax, prof, color, joint, "metal", segs=10, colors=cols)
    side = normalize(np.cross(ax, v3(0, 0, 1)))
    b.rbox(base + ax * (h - 0.018) + v3(0, 0, r * 0.95), (0.016, 0.024, 0.008), "steel_dark", joint, "metal",
           bevel=0.002, rot=axis_frame(ax, (0, 0, 1)))  # lid catch
    for sg in (1, -1):
        b.rbox(base + ax * (h - 0.04) + side * sg * r * 0.98, (0.006, 0.02, 0.012), "steel_dark", joint, "metal",
               bevel=0.002, rot=axis_frame(ax, side * sg))


def canteen(b: Body, c, joint, cover="army", cup="steel_dark", tilt=0.1):
    """Water bottle in a felt cover with a cup strapped over its neck."""
    R = rot_x(tilt)
    cc = v3(c)
    b.rbox(cc, (0.075, 0.13, 0.05), cover, joint, bevel=0.022, rot=R)
    b.rbox(cc + R @ v3(0, 0.0, 0.0), (0.079, 0.014, 0.054), FOLD.get(cover, cover), joint, bevel=0.005, rot=R)
    b.revolve(cc + R @ v3(0, 0.06, 0.0), R @ v3(0, 1, 0), [(0.03, 0.0), (0.034, 0.008), (0.034, 0.04),
                                                          (0.03, 0.044), (0.0, 0.045)], cup, joint, "metal", segs=8)
    b.rbox(cc + R @ v3(0, 0.09, 0.0), (0.012, 0.03, 0.058), "black", joint, bevel=0.003, rot=R)  # the strap over it


def bayonet_frog(b: Body, c, joint, color="black", tilt=0.3):
    """Empty bayonet scabbard in its leather frog, hanging from the belt."""
    ax = normalize(v3(0, -math.cos(tilt), -math.sin(tilt)))
    top = v3(c)
    b.revolve(top, ax, [(0.0, -0.002), (0.014, 0.0), (0.016, 0.03), (0.013, 0.2), (0.009, 0.25), (0.0, 0.262)],
              "steel_dark", joint, "metal", segs=8)
    F = axis_frame(ax, (0, 0, 1))
    b.rbox(top + ax * 0.03, (0.034, 0.07, 0.036), color, joint, bevel=0.006, rot=F)


def collar_tabs(b: Body, color, pip="steel", stripe=None, y=1.53, ang=0.62, dist=0.077):
    """Rank tabs on both sides of a stand collar, with a metal pip (and an optional stripe)."""
    for sx in (1, -1):
        a = sx * ang
        d = v3(math.sin(a), 0, math.cos(a))
        F = frame(d + v3(0, 0.38, 0), (0, 1, 0))
        p = v3(0, y + 0.006, -0.012) + d * (dist * 1.12 + 0.01)
        b.rbox(p, (0.034, 0.03, 0.006), color, "chest", bevel=0.002, rot=F)
        if stripe:
            b.box(p + F @ v3(0, 0, 0.003), (0.008, 0.028, 0.004), stripe, "chest", rot=F)
        if pip:
            b.ball(p + F @ v3(-sx * 0.009, 0.004, 0.004), (0.0045, 0.0045, 0.003), pip, "chest", "metal", rings=2,
                   segs=6)


def holster(b: Body, x, color, joint, y=1.0, drop=0.13):
    """Pistol holster hanging from the belt on a short tab: the body with its welted edge, the
    closed flap and the stud that holds it."""
    p, R = b.on(x, y, 1, 0.012)
    R = R @ rot_x(-0.12)
    side = np.sign(x)
    d = normalize(v3(side * 0.9, 0, 0.45))
    F = frame(d, (0, 1, 0))
    c = v3(side * (abs(p[0]) + 0.03), y - drop * 0.55, p[2] - 0.02)
    b.rbox(p + R @ v3(0, -0.02, 0.004), (0.03, 0.05, 0.008), color, joint, bevel=0.003, rot=R)  # belt tab
    b.rbox(c, (0.07, drop, 0.034), color, "hips", bevel=0.012, rot=F @ rot_z(side * 0.18), taper=(1.0, 0.72))
    b.rbox(c + F @ v3(0, drop * 0.3, 0.012), (0.074, drop * 0.42, 0.03), FOLD.get(color, color), "hips",
           bevel=0.01, rot=F @ rot_z(side * 0.18))  # flap
    b.ball(c + F @ v3(side * 0.004, drop * 0.14, 0.03), (0.007, 0.007, 0.004), "steel", "hips", "metal", rings=2,
           segs=6)


def chin_strap(b: Body, y_top, color="black", joint="head", r=0.1, z=-0.01):
    """Leather chin strap of a helmet: from the rim over the cheeks to under the chin."""
    hs = b.hs
    for sx in (1, -1):
        pts = [v3(sx * r, y_top, z), v3(sx * (hs.at(1.66)[1] + 0.006), 1.66, 0.01),
               v3(sx * (hs.at(1.6)[1] + 0.006), 1.6, 0.03), v3(sx * 0.02, 1.575, 0.055)]
        b.strap(pts, 0.014, 0.004, color, joint, outs=[(sx, 0, 0.2)] * 3)


def soldier_helmet(b: Body, color="steel_dark", decal="white", base_y=1.738, tilt=-9.0):
    """Pressed-steel helmet: a smooth dome flaring into a short brim with a rolled edge."""
    R = rot_x(math.radians(tilt))
    base = v3(0, base_y, -0.01)
    prof = [(0.124, 0.004), (0.142, -0.012), (0.166, -0.026), (0.171, -0.02), (0.156, -0.002), (0.144, 0.024),
            (0.141, 0.062), (0.125, 0.1), (0.09, 0.128), (0.045, 0.141), (0.0, 0.144)]
    b.revolve(base, R @ v3(0, 1, 0), prof, color, "head", "metal", segs=24 if b.hi else 20)
    if decal:  # unit badge
        n = R @ normalize(v3(0, 0.62, 1))
        F = frame(n, R @ v3(0, 1, 0))
        b.rbox(base + R @ v3(0, 0.076, 0.134), (0.04, 0.034, 0.006), decal, "head", bevel=0.002, rot=F)
        b.rbox(base + R @ v3(0, 0.076, 0.137), (0.016, 0.022, 0.005), "red", "head", bevel=0.0015, rot=F)


def flat_cap(b: Body, color, base_y=1.765, tilt=10.0):
    """Worker's flat cap: a soft crown pulled forward and a short stiff bill."""
    R = rot_x(math.radians(tilt))
    base = v3(0, base_y, -0.002)
    b.revolve(base, R @ v3(0, 1, 0), [(0.104, -0.014), (0.11, -0.006), (0.123, 0.008), (0.135, 0.024),
                                      (0.138, 0.036), (0.129, 0.05), (0.102, 0.062), (0.056, 0.069), (0.0, 0.07)],
              color, "head", segs=22 if b.hi else 18)
    bill(b, base, R, 0.106, 0.07, color, drop=0.024, thick=0.008)
    b.ball(base + R @ v3(0, 0.069, 0.0), (0.014, 0.007, 0.014), color, "head", rings=3, segs=8)  # button


def bill(b: Body, base, R, r, reach, color, span=62.0, n=6, drop=0.02, thick=0.006, joint="head", mat="cloth"):
    """Stiff curved bill / brim in front of a cap or hood (inner edge on a circle of radius r):
    a gently domed top, a rounded front edge."""
    n = max(n, 14)
    rings = []
    for i in range(n + 1):
        a = math.radians(-span + 2 * span * i / n)
        d = v3(math.sin(a), 0, math.cos(a))
        rc = reach * math.cos(a * 0.95) ** 0.8
        inner = base + R @ (d * r + v3(0, -0.006, 0))
        outer = base + R @ (d * (r + 0.002 + rc) + v3(0, -drop * rc / reach - 0.008, 0))
        mid = (inner + outer) / 2 + R @ v3(0, 0.0015, 0)
        dn = R @ v3(0, thick, 0)
        rings.append([inner, mid, outer, outer - dn * 0.5 + (outer - inner) * 0.02, outer - dn, mid - dn,
                      inner - dn])
    b.loft(rings, color, joint, mat, cap0=True, cap1=True, subdiv=0)


def neckerchief(b: Body, color, knot=True, r=1.0):
    """Kerchief wound round the neck: a soft roll on the shoulders, knotted at the front."""
    b.neck_loft([(1.498, 0.0, -0.01), (1.51, 0.0, 0.009), (1.526, 0.45, 0.026 * r), (1.546, 0.85, 0.024 * r),
                 (1.562, 1.0, 0.008), (1.564, 1.0, -0.008)], 0.066 * r, color, ("chest", "neck", 1.535))
    if knot:
        p, _ = b.on(0.0, 1.47, 1, 0.02)
        b.ball(p, (0.036, 0.03, 0.026), color, "chest", rings=4, segs=8)
        for dx, ln, w in ((-0.016, 0.1, 0.062), (0.024, 0.085, 0.056)):  # two tails hanging from the knot
            q, R2 = b.on(dx, 1.47 - ln, 1, 0.012)
            m, _ = b.on(dx * 0.6, 1.47 - ln * 0.5, 1, 0.018)
            b.strap([p, m, q], w, 0.01, color, "chest", outs=[R2[:, 2]], widths=[0.03, w, w * 0.9])


def moustache(b: Body, color, w=1.0, droop=0.012, thick=1.0):
    """Moustache: on each side a full strand following the upper lip, combed out from the middle and
    tapering to a point, with a finer, darker strand under it for texture."""
    shades = HAIR_SHADES.get(color, (color, color))
    for sx in (1, -1):
        for dy, k, col, dz in ((0.0, 1.0, color, 0.0), (-0.0028, 0.6, shades[1], -0.0012)):
            pts = []
            for f in (0.0, 0.33, 0.68, 1.0):
                x = sx * (0.0025 + 0.03 * w * f)
                y = 1.6425 + dy - droop * f ** 1.5 + 0.0015 * (1 - f)
                pts.append(v3(x, y, b.fz(x, y) + 0.0035 * (1 - f) + 0.0022 + dz))
            wd = [x * thick * k for x in (0.0135, 0.0152, 0.0115, 0.0)]
            b.lock(pts, wd, 0.0082 * thick * k, col, centre=(0, 1.645, -0.06), sides=6 if b.hi else 5)


def beard(b: Body, color, y0=1.562, inflate=0.012, segs=12, jut=0.0, chin=0.0):
    """Full beard over the jaw: the front half follows the face, the back closes inside the head.
    Combed into clumps that end in a ragged lower edge, darker between the clumps. jut: how far the
    beard juts forward below the chin; chin: extra fullness over the chin (a beard with mass, not a
    film over the jaw)."""
    hs = b.hs
    segs = 30 if b.hi else 18
    ys = [y0, 1.572, 1.585, 1.6, 1.625, 1.648, 1.668]
    if y0 < 1.56:  # a long beard: more rows on the way down to the rounded end
        ys = [y0, y0 + (1.572 - y0) * 0.35, y0 + (1.572 - y0) * 0.7] + ys[1:]
    c = v3(0, 1.6, 0.03)
    nf = segs - 2

    def wave(j):
        return math.sin(2 * math.pi * j / 4 + 0.6)
    rings = []
    for i, y in enumerate(ys):
        inf = 0.002 if i == len(ys) - 1 else inflate
        ring = []
        for j in range(nf):
            a = math.radians(-14 + 208 * j / (nf - 1))
            front = max(0.0, math.sin(a))
            wv = wave(j) if 0 < j < nf - 1 else -1.0
            yy = y - (0.012 * (0.5 + 0.5 * wv) * math.sin(math.pi * j / (nf - 1)) if i == 0 else 0.0)
            ii = inf * (1 + 0.35 * wv * (1.0 if i < len(ys) - 2 else 0.3))
            if i < len(ys) - 2:
                ii += chin * front ** 2 * min(1.0, (1.65 - y) / 0.05)
            if yy < 1.6:
                q = (yy - y0) / (1.6 - y0)
                k = 0.4 + 0.6 * min(1.0, max(0.0, q)) ** 0.55  # a rounded end, not a wedge
                p = c + (hs.point(a, 1.6, ii) - c) * k
                p[1] = yy
                p[2] += jut * (1.0 - min(1.0, max(0.0, q))) * front
            else:
                p = hs.point(a, yy, ii)
            ring.append(p)
        yb = max(y, 1.6)
        ring.append(v3(-0.03, yb, -0.02))
        ring.append(v3(0.03, yb, -0.02))
        rings.append(ring)
    lo = HAIR_SHADES.get(color, (color, color))[1]

    def cols(i, j):
        if j >= nf - 1:
            return color
        return lo if (wave(j) + wave(j + 1)) < -1.55 else color
    b.loft(rings, color, "head", cap0=True, colors=cols)


def ponytail_strands(b: Body, path, radii, colours, n=3, twist=1.1):
    """Strands twisting round a ponytail (or a braid): each a thinner tube wound along the path, so
    the tail reads as hair, not as a sausage."""
    path = [v3(p) for p in path]
    m = len(path)
    for k in range(n):
        pts, rr = [], []
        u = None
        for i in range(m):
            t = normalize(path[min(i + 1, m - 1)] - path[max(i - 1, 0)])
            if u is None:
                u = normalize(np.cross(t, v3(1, 0, 0)))
            else:
                u = normalize(u - t * float(np.dot(u, t)))
            w = np.cross(t, u)
            a = 2 * math.pi * k / n + twist * i / (m - 1) * math.pi
            off = radii[i] * 0.55
            pts.append(path[i] + (u * math.cos(a) + w * math.sin(a)) * off)
            rr.append(radii[i] * 0.62)
        rr[-1] = 0.0
        b.tube_path(pts, rr, colours[k % len(colours)], "head", sides=7 if b.hi else 5, tip=True)


def stubble(b: Body, color, y0=1.585, top=None, inflate=0.0016):
    """Unshaven jaw: a thin film of stubble over the chin, the jaw and the upper lip, up to a beard
    line that runs from the upper lip past the corners of the mouth over the cheeks to the
    sideburns (the lips stay bare)."""
    segs = 26 if b.hi else 18

    def line(d):  # height of the beard line, d degrees away from the middle of the face
        pts = ((0, 1.652), (9, 1.651), (19, 1.633), (34, 1.638), (52, 1.656), (68, 1.692), (80, 1.7), (92, 1.64),
               (100, 1.6))
        return float(np.interp(d, [q[0] for q in pts], [q[1] for q in pts])) + (top or 0.0)
    angs = [math.radians(-10 + 200 * j / (segs - 1)) for j in range(segs)]
    rings = []
    for f, inf in ((0.0, inflate), (0.3, inflate), (0.6, inflate), (0.85, inflate), (1.0, inflate * 0.35)):
        ring = []
        for a in angs:
            d = abs(math.degrees(a) - 90.0)
            y = y0 + (line(d) - y0) * f
            p = b.head_point(a, y, inf)
            if 1.624 < y < 1.646 and abs(p[0]) < 0.023:  # leave the lips bare
                p = b.head_point(a, y, -0.004)
            ring.append(p)
        ring += [v3(-0.03, ring[-1][1], -0.03), v3(0.03, ring[0][1], -0.03)]
        rings.append(ring)
    b.loft(rings, color, "head", cap0=True, subdiv=0)


def face_decal(b: Body, outline, color, lift=0.0007):
    """A smudge (soot, dirt, a bruise) lying on the face: a thin film over the face's own surface
    inside the outline [(x, y), ...], its edge tucked into the skin."""
    fz = b.fz
    cx = sum(p[0] for p in outline) / len(outline)
    cy = sum(p[1] for p in outline) / len(outline)
    rings = [[v3(cx, cy, fz(cx, cy) + lift)] * len(outline)]
    for f, d in ((0.5, lift), (1.0, lift), (1.0, -0.0012)):
        ring = []
        for x, y in outline:
            px, py = cx + (x - cx) * f, cy + (y - cy) * f
            ring.append(v3(px, py, fz(px, py) + d))
        rings.append(ring)
    b.loft(rings[::-1] if _ccw(outline) else rings, color, "head", subdiv=0)


def _ccw(outline):
    a = 0.0
    for (x0, y0), (x1, y1) in zip(outline, outline[1:] + outline[:1]):
        a += x0 * y1 - x1 * y0
    return a > 0


def freckles(b: Body, color, n=14, seed=3):
    """A dusting of freckles over the nose and the cheeks."""
    rnd = np.random.default_rng(seed)
    for _ in range(n):
        x = rnd.uniform(0.017, 0.05) * rnd.choice((-1, 1))
        y = rnd.uniform(1.662, 1.684) - 0.004 * (abs(x) > 0.035)
        b.ball((x, y, b.fz(x, y) + 0.0004), (0.0016, 0.0014, 0.0006), color,
               "head", rings=2, segs=4)


# ---------------------------------------------------------------------------
# Character models
# ---------------------------------------------------------------------------

def build_hero():
    sk = make_skeleton(extra=[("scarf_1", "chest", (0.05, 1.47, -0.13)),
                              ("scarf_2", "scarf_1", (0.06, 1.18, -0.17))])
    b = Body(sk, hi=True)
    O = outfit("mara")  # her garments' colours are outfit slots (glb.OUTFITS)
    b.bulk = 0.85  # athletic: strong arms and legs, not heavy ones
    b.torso(O("olive"), O("olive"), O("brown"), width=0.95, bust=True)
    b.limbs(O("olive"), O("olive"), "leather", O("brown"), O("brown"), "black", arm_r=0.96, leg_r=0.98, tread_r=0.95,
            boot_top=0.36, worn=True, boot="laced", laces="brown_dark", cuff=O("olive_dark"))
    # field jacket: a hem that flares over the hips, zip, chest pockets, a turned-up collar, belt
    b.loft([b.ts.ring(y, b.res("torso"), d) for y, d in ((0.918, 0.03), (0.932, 0.036), (0.96, 0.03), (1.0, 0.02),
                                                         (1.07, 0.01))], O("olive"), "hips", cap0=True)
    b.loft([b.ts.ring(y, b.res("torso"), d) for y, d in ((0.912, 0.028), (0.916, 0.04), (0.94, 0.042),
                                                         (0.944, 0.03))], O("olive_dark"), "hips")
    b.applique([(-0.008, 1.07), (0.008, 1.07), (0.008, 1.25), (-0.008, 1.25)], O("olive_dark"), "spine", thick=0.005)
    b.applique([(-0.008, 1.22), (0.008, 1.22), (0.008, 1.47), (-0.008, 1.47)], O("olive_dark"), "chest", thick=0.005)
    for sx in (1, -1):
        b.pocket(sx * 0.086, 1.385, 0.074, 0.084, O("olive"), O("olive_dark"), "chest", inflate=0.016, button=None)
    stand_collar(b, O("olive_dark"), r=0.07, h=0.06)
    b.band(1.0, 1.05, 0.018, "leather", "spine")
    for y0, y1 in ((0.976, 1.0), (1.05, 1.072)):  # the jacket bunching above and below the belt
        b.loft([b.ts.ring(y, b.res("torso"), d) for y, d in ((y0, 0.0), ((y0 + y1) / 2, 0.012), (y1, 0.0))],
               O("olive"), "spine", subdiv=0)
    buckle(b, 1.026, "gold", "spine", 0.022, w=0.048, h=0.04)
    for sx in (1, -1):
        pouch(b, sx * 0.118, 1.0, "leather", "spine", 0.022, w=0.058, h=0.062, d=0.04, flap="brown_dark")
    armband(b, O("red"), arm_r=0.96)
    # scarf: a fat wrap round the neck, a knot at the back and two long, wide tails on the scarf bones
    b.neck_loft([(1.498, 0.0, -0.01), (1.51, 0.0, 0.008), (1.522, 0.35, 0.03), (1.544, 0.75, 0.036),
                 (1.566, 1.0, 0.026), (1.582, 1.0, 0.008), (1.576, 1.0, -0.01)], 0.068, O("red"),
                ("chest", "neck", 1.535))
    b.ball((0.046, 1.47, -0.104), (0.044, 0.04, 0.034), O("red"), "chest", rings=5, segs=10)  # the knot at the back
    b.strap([(0.05, 1.475, -0.118), (0.054, 1.33, -0.146), (0.058, 1.19, -0.168)], 0.13, 0.024, O("red"), "scarf_1",
            outs=[(0, 0.1, -1)], widths=[0.08, 0.13, 0.125])
    b.strap([(0.058, 1.21, -0.17), (0.062, 1.03, -0.184), (0.066, 0.84, -0.196)], 0.12, 0.02, O("red_dark"),
            "scarf_2", outs=[(0, 0.05, -1)], widths=[0.12, 0.112, 0.1])
    for i in range(4):  # frayed ends
        b.strap([(0.026 + i * 0.026, 0.855, -0.196), (0.024 + i * 0.028, 0.79, -0.198)], 0.022, 0.012, O("red_dark"),
                "scarf_2", outs=[(0, 0, -1)], widths=[0.024, 0.01])
    # head: freckled young woman, a big mass of red hair in a ponytail, a red headband over it
    b.neck_head("skin", eyes="iris_green", jaw=0.94, female=True, brows="hair_red", lips="lip",
                brow=(-0.0008, 0.0012, 0.95))
    freckles(b, "skin_crease", n=16)
    hs = b.hs
    b.hair_cap("hair_red", front=1.772, side=1.66, back=1.62, thick=0.014, puff=0.016, twist=0.08, ridges=0.4)
    for x0, x1, y1, w in ((0.04, -0.045, 1.744, 0.046), (0.0, -0.072, 1.734, 0.042), (0.055, 0.08, 1.734, 0.042),
                          (-0.03, -0.088, 1.72, 0.036)):
        pts = []
        for f in (0.0, 0.35, 0.7, 1.0):  # fringe: thick locks sweeping from under the headband over the brow
            x = x0 + (x1 - x0) * f
            y = 1.795 + (y1 - 1.795) * f
            pts.append(v3(x, y, hs.z(x, y) + 0.026 - 0.008 * f))
        b.lock(pts, [w, w * 0.95, w * 0.7, 0.0], 0.022, "hair_red")
    for sx in (1, -1):  # heavy locks framing the face, down past the jaw
        b.lock([(sx * 0.082, 1.765, 0.02), (sx * 0.094, 1.71, 0.034), (sx * 0.096, 1.65, 0.04),
                (sx * 0.088, 1.585, 0.042)], [0.046, 0.044, 0.034, 0.0], 0.024, "hair_red")
    tail = [v3(0, 1.77, -0.09), v3(0, 1.74, -0.13), v3(0, 1.67, -0.168), v3(0, 1.57, -0.19), v3(0, 1.47, -0.188),
            v3(0.008, 1.38, -0.17)]
    rad = [0.046, 0.056, 0.062, 0.054, 0.036, 0.0]
    b.tube_path(tail, rad, "hair_red", "head", sides=12, tip=True)  # ponytail
    ponytail_strands(b, tail, rad, ("hair_red", "hair_red_hi", "hair_red_lo"))
    b.lathe(v3(0, 1.745, -0.122), normalize(v3(0, -0.55, -0.83)), [(0.05, -0.002), (0.06, 0.004), (0.062, 0.016),
                                                                  (0.06, 0.028), (0.05, 0.034)], O("red"), "head",
            sides=12, caps=False)
    # headband: a broad band with rolled edges standing proud of the hair, its knot and tails at the back
    rows = []
    for dy, inf in ((-0.003, 0.03), (0.003, 0.046), (0.034, 0.046), (0.04, 0.03)):
        rows.append([hs.point(2 * math.pi * j / 24, 1.742 + dy + 0.03 * max(0.0, math.sin(2 * math.pi * j / 24)),
                              inf) for j in range(24)])
    b.loft(rows, O("red"), "head", subdiv=0)
    b.ball(v3(0.0, 1.762, -0.15), (0.03, 0.026, 0.02), O("red"), "head", rings=4, segs=8)
    for sx in (1, -1):
        b.strap([(sx * 0.01, 1.755, -0.155), (sx * 0.036, 1.7, -0.166), (sx * 0.06, 1.63, -0.16)], 0.042, 0.009,
                O("red"), "head", outs=[(sx * 0.3, 0, -1)], widths=[0.036, 0.042, 0.032])
    glaive(b)
    return sk, b.g


def build_soldier():
    sk = make_skeleton()
    b = Body(sk)
    b.torso("uniform", "uniform", "uniform_dark")
    b.limbs("uniform", "uniform", "black", "uniform_dark", "uniform_dark", "black", boot_top=0.42)
    tunic_skirt(b, "uniform")
    stand_collar(b, "uniform_dark")
    shoulder_boards(b, "uniform_dark", pip="steel")
    for sx in (1, -1):
        b.pocket(sx * 0.082, 1.37, 0.07, 0.075, "uniform", "uniform", "chest", inflate=0.0, button="steel")
    for y, j in ((1.13, "spine"), (1.22, "spine"), (1.31, "chest")):
        b.button(0, y, "steel", j, 0.007)
    y_straps(b, "black", back=False)
    b.band(1.0, 1.055, 0.012, "black", "spine")
    buckle(b, 1.028, "steel", "spine", 0.016)
    for sx in (1, -1):
        pouch(b, sx * 0.1, 1.0, "black", "spine", 0.016, w=0.075, h=0.06, d=0.038)
    # field pack: a deep canvas rucksack riding high on the back, a fat blanket roll strapped over
    # its top and a mess tin on the flap - the hump that makes the trooper's silhouette
    p, R = b.on(0, 1.29, -1, 0.0)
    b.rbox(p + R @ v3(0, 0, 0.082), (0.31, 0.3, 0.17), "army", "chest", bevel=0.045, rot=R, taper=(0.94, 0.9))
    b.rbox(p + R @ v3(0, 0.08, 0.158), (0.3, 0.15, 0.03), "army_fold", "chest", bevel=0.012, rot=R)  # lid
    for sx in (1, -1):
        b.rbox(p + R @ v3(sx * 0.17, -0.04, 0.075), (0.06, 0.15, 0.11), "army", "chest", bevel=0.02, rot=R)
        b.box(p + R @ v3(sx * 0.07, -0.01, 0.17), (0.026, 0.24, 0.008), "black", "chest", rot=R)
        b.box(p + R @ v3(sx * 0.07, -0.085, 0.176), (0.034, 0.026, 0.008), "steel_dark", "chest", rot=R)
    roll = p + R @ v3(-0.21, 0.2, 0.07)
    b.lathe(roll, R @ v3(1, 0, 0), [(0.0, 0.0), (0.05, 0.004), (0.066, 0.03), (0.068, 0.21), (0.066, 0.39),
                                    (0.05, 0.416), (0.0, 0.42)], "grey", "chest", sides=10, caps=False)
    for dx in (0.11, 0.31):  # straps round the blanket roll
        b.lathe(roll + R @ v3(dx, 0, 0), R @ v3(1, 0, 0), [(0.0685, 0.0), (0.0705, 0.004), (0.0705, 0.018),
                                                          (0.0685, 0.022)], "black", "chest", sides=10, caps=False)
    b.revolve(p + R @ v3(0, -0.05, 0.172), R @ v3(0, 0, 1), [(0.0, 0.0), (0.07, 0.0), (0.072, 0.006),
                                                             (0.07, 0.03), (0.0, 0.032)], "steel_dark", "chest",
              "metal", segs=10)  # mess tin
    # field kit on the belt: fluted gas-mask case, canteen, the empty bayonet scabbard
    mask_case(b, (-0.17, 0.89, -0.1), "hips", "army", r=0.04, h=0.19)
    canteen(b, (0.165, 0.9, -0.085), "hips", cover="army")
    bayonet_frog(b, (0.15, 0.99, 0.04), "hips")
    collar_tabs(b, "uniform_dark", pip="steel", stripe="red_dark")
    b.applique([(-0.006, 1.07), (0.006, 1.07), (0.006, 1.47), (-0.006, 1.47)], "uniform_fold", "chest",
               inflate=0.0, thick=0.003)  # placket
    armband(b, "red", "white")
    # gas-masked head under a steel helmet
    b.neck_head("rubber", face=False, ears=False, segs=10, top=1.772, neck_r=1.12)
    gas_mask(b)
    soldier_helmet(b)
    chin_strap(b, 1.735, "black", r=0.128)
    rifle(b)
    return sk, b.g


def build_shield_trooper():
    sk = make_skeleton()
    b = Body(sk)
    # the left forearm, hidden behind the shield, keeps its old size: a heavier one would widen the
    # exporter's soft blend at the elbow until it reached the shield and bent it
    b.limb_bulk = {"forearm_L": 0.0}
    b.torso("charcoal", "charcoal", "black", width=1.16, depth=1.16)
    b.limbs("uniform_dark", "uniform_dark", "black", "black", "black", "black", arm_r=1.14, leg_r=1.12,
            tread_r=1.08, boot_top=0.42, boot="laced", laces="charcoal")
    tunic_skirt(b, "charcoal", w=1.14, d=1.14)
    # body armour: thick moulded chest and back plates, a segmented belly guard, a gorget, layered
    # pauldrons, tassets over the thighs and big knee guards - a walking wall of steel
    plate = [(-0.16, 1.21), (0.16, 1.21), (0.19, 1.31), (0.185, 1.44), (0.11, 1.51), (-0.11, 1.51), (-0.185, 1.44),
             (-0.19, 1.31)]
    b.applique(plate, "steel_dark", "chest", inflate=0.008, thick=0.04, mat="metal")
    b.applique(plate, "steel_dark", "chest", inflate=0.008, thick=0.034, side=-1, mat="metal")
    b.applique([(-0.03, 1.24), (0.03, 1.24), (0.03, 1.48), (-0.03, 1.48)], "gunmetal", "chest", inflate=0.046,
               thick=0.008, mat="metal")  # raised keel down the breastplate
    for y0, y1 in ((1.15, 1.215), (1.08, 1.145), (1.01, 1.075)):
        b.applique([(-0.145, y0), (0.145, y0), (0.155, y1), (-0.155, y1)], "gunmetal", "spine", inflate=0.01,
                   thick=0.026, mat="metal")
    b.applique([(-0.05, 1.33), (0.05, 1.33), (0.05, 1.41), (-0.05, 1.41)], "white", "chest", inflate=0.054,
               thick=0.004)
    b.applique([(-0.032, 1.35), (0.032, 1.35), (0.032, 1.39), (-0.032, 1.39)], "red", "chest", inflate=0.058,
               thick=0.004)
    # gorget: a steel collar standing round the neck over the top of the plates
    b.neck_loft([(1.47, 0.0, 0.044), (1.5, 0.15, 0.05), (1.535, 0.6, 0.032), (1.56, 0.9, 0.018),
                 (1.566, 0.95, 0.008)], 0.07, "gunmetal", "chest", inflate=0.01, mat="metal")
    b.band(0.985, 1.045, 0.024, "black", "spine")
    buckle(b, 1.015, "steel_dark", "spine", 0.03)
    for sx in (1, -1):
        pouch(b, sx * 0.13, 0.99, "black", "spine", 0.03, w=0.06, h=0.065, d=0.045)
        side = "L" if sx > 0 else "R"
        ua = b.P("upperarm_" + side) / b.s
        ax = normalize(v3(sx * 0.55, 1, 0))
        for k, col, dy in ((1.0, "steel_dark", 0.0), (0.86, "gunmetal", -0.07)):  # pauldron and its lower lame
            b.revolve(ua + v3(sx * 0.01, -0.005 + dy, 0), ax,
                      [(0.104 * k, -0.084), (0.116 * k, -0.078), (0.122 * k, -0.04), (0.114 * k, 0.01),
                       (0.084 * k, 0.054), (0.042 * k, 0.074), (0.0, 0.078)], col, "upperarm_" + side, "metal",
                      segs=16)
        # tassets: two hinged plates hanging from the belt over the front of each thigh
        for i, t in enumerate((0.05, 0.2)):
            c, d, x, z, rx, rz = b.limb_sec(side, "thigh", t)
            b.rbox(c + z * (rz + 0.018 + i * 0.006), (rx * 1.9, 0.1, 0.018), "gunmetal" if i else "steel_dark",
                   "thigh_" + side, "metal", bevel=0.007, rot=np.column_stack([x, -d, z]) @ rot_x(0.18))
        c, d, x, z, rx, rz = b.limb_sec(side, "shin", 0.02)
        b.ball(c + z * (rz + 0.012), (0.072, 0.084, 0.04), "gunmetal", "shin_" + side, "metal", rings=5, segs=10)
        c, d, x, z, rx, rz = b.limb_sec(side, "shin", 0.36)
        b.visor_strip(c + v3(0, 0, 0.004), rz + 0.02, -58, 58, -0.1, 0.11, "steel_dark", "shin_" + side,
                      thick=0.014, segs=6, smooth=True)  # greave curving round the front of the boot
    armband(b, "red", arm_r=1.14 * 1.16)
    mask_case(b, (0.18, 0.89, -0.1), "hips", "steel_dark", r=0.04, h=0.18)
    # riot helmet with a glowing visor slit and a neck guard
    b.neck_head("rubber", face=False, ears=False, neck_r=1.12)
    base = v3(0, 1.632, -0.01)
    b.revolve(base, (0, 1, 0), [(0.13, -0.082), (0.148, -0.078), (0.156, -0.066), (0.158, -0.03), (0.156, 0.05),
                                (0.146, 0.112), (0.112, 0.164), (0.058, 0.194), (0.0, 0.202)], "gunmetal", "head",
              "metal", segs=20)
    b.visor_strip(base, 0.16, -64, 64, -0.05, 0.104, "steel_dark", "head", thick=0.012)
    b.visor_strip(base, 0.171, -50, 50, 0.048, 0.07, "glow_red", "head", mat="glow", thick=0.004)
    for i in range(3):
        b.visor_strip(base, 0.171, -22, 22, -0.03 + i * 0.017, -0.022 + i * 0.017, "black", "head", thick=0.003,
                      segs=4)
    for sx in (1, -1):
        b.ball(base + v3(sx * 0.161, 0.03, -0.01), (0.012, 0.018, 0.018), "steel", "head", "metal", rings=2, segs=6)
    b.rbox(base + v3(0, 0.165, -0.02), (0.03, 0.04, 0.2), "steel_dark", "head", "metal", bevel=0.01,
           rot=rot_x(-0.25))
    # curved riot shield strapped to the left forearm (faces +Z in the rest pose): one rigid piece,
    # carried by the forearm without being reshaped by its body-mass warp
    fa = (b.P("forearm_L") + b.P("hand_L")) / 2
    sc = fa + v3(0.0, 0.0, 0.1)
    cr = 0.75
    centre = sc - v3(0, 0, cr)
    c, d, x, z, rx, rz = b.limb_sec("L", "forearm", 0.5)
    with b.rigid(c + z * rz):
        b.visor_strip(centre, cr, -21, 21, -0.475, 0.475, "steel_dark", "forearm_L", thick=0.04, segs=6)
        b.visor_strip(centre, cr + 0.04, -18.5, 18.5, -0.43, 0.43, "gunmetal", "forearm_L", thick=0.006, segs=6)
        b.rbox(sc + v3(0, 0.3, 0.05), (0.26, 0.09, 0.012), "steel", "forearm_L", "metal", bevel=0.006)
        b.rbox(sc + v3(0, 0.3, 0.055), (0.22, 0.055, 0.01), "window", "forearm_L", "metal", bevel=0.003)
        # emblem painted on the curve of the shield (thin and light, so that the soft blend at the
        # elbow stays on the arm and its straps and never bends the rigid shield)
        b.visor_strip(centre, cr + 0.046, -7.2, 7.2, -0.02, 0.18, "white", "forearm_L", "cloth", thick=0.004, segs=2)
        b.visor_strip(centre, cr + 0.05, -4.7, 4.7, 0.015, 0.145, "red", "forearm_L", "cloth", thick=0.003, segs=2)
        b.visor_strip(centre, cr + 0.045, -17, 17, -0.33, -0.29, "yellow", "forearm_L", thick=0.004, segs=6)
        for sy in (-0.35, 0.35):
            for sx in (-0.2, 0.2):
                b.ball(sc + v3(sx, sy, 0.035), 0.011, "steel", "forearm_L", "metal", rings=2, segs=6)
    for t in (0.2, 0.7):  # arm straps behind the shield, buckled on the outside of the arm
        b.limb_band("L", "forearm", t - 0.07, t + 0.07, "black", gap=0.004, lip=0.003)
        c, d, x, z, rx, rz = b.limb_sec("L", "forearm", t)
        b.rbox(c + x * (rx + 0.008), (0.008, 0.03, 0.026), "steel", "forearm_L", "metal", bevel=0.003)
    # riot baton
    o = weapon_origin(b)
    Z = (0, 0, 1)
    b.lathe(o + v3(0, 0, -0.15), Z, [(0.0, 0.0), (0.02, 0.003), (0.027, 0.012), (0.027, 0.024), (0.02, 0.032)],
            "black", "weapon", sides=8, caps=False)
    wrap(b, o, -0.12, 0.1, 0.022, "black", step=0.018)
    b.lathe(o + v3(0, 0, 0.1), Z, [(0.0, 0.0), (0.046, 0.0), (0.046, 0.009), (0.026, 0.013), (0.025, 0.45),
                                   (0.023, 0.5), (0.0, 0.52)], "charcoal", "weapon", "metal", sides=8, caps=False,
            crease=40, colors=["steel", "steel", "steel", "charcoal", "charcoal", "steel"])
    return sk, b.g


def build_officer():
    sk = make_skeleton()
    b = Body(sk)
    b.torso("black", "black", "black")
    b.limbs("black", "black", "black", "black", "black", "black", boot_top=0.45, cuff="red_dark")
    # long black leather coat down to the knees, red hem
    b.skirt([(1.05, 0.08, 0.09, 0.106, 0.112), (0.94, 0.09, 0.11, 0.128, 0.134), (0.7, 0.1, 0.124, 0.142, 0.148),
             (0.4, 0.112, 0.142, 0.162, 0.168)], "black", hem="red_dark", hem_h=0.036)
    stand_collar(b, "black", h=0.056, piping="red_dark")
    for sx in (1, -1):  # broad lapels with red piping, double row of gilt buttons
        lapel = [(sx * 0.02, 1.27), (sx * 0.095, 1.36), (sx * 0.15, 1.47), (sx * 0.07, 1.51), (sx * 0.04, 1.46)]
        b.applique(lapel[::sx], "black", "chest", inflate=0.003, thick=0.014)
        for y, j in ((1.12, "spine"), (1.21, "spine"), (1.31, "chest")):
            b.button(sx * 0.055, y, "gold", j, 0.008)
    b.band(1.0, 1.05, 0.012, "charcoal", "spine")
    buckle(b, 1.025, "gold", "spine", 0.016)
    torso_strap(b, 0.12, 1.46, -0.15, 1.07, 0.06, "red", inflate=0.02, n=5)
    shoulder_boards(b, "steel", pip="gold", mat="metal")
    p, R = b.on(0.09, 1.405, 1, 0.012)
    b.rbox(p, (0.06, 0.02, 0.008), "red", "chest", bevel=0.003, rot=R)
    b.rbox(p + R @ v3(-0.01, -0.012, 0.004), (0.02, 0.026, 0.006), "red_dark", "chest", bevel=0.002, rot=R)
    b.ball(p + R @ v3(-0.01, -0.032, 0.008), (0.014, 0.014, 0.005), "gold", "chest", "metal", rings=2, segs=8)
    armband(b, "red")
    holster(b, 0.15, "black", "spine")
    collar_tabs(b, "red_dark", pip="gold", y=1.535, dist=0.08)
    # head: pale, grey moustache, monocle, peaked cap
    b.neck_head("skin_pale", jaw=1.05, brows="hair_grey", eyes="iris_grey", lips=None, age=2,
                brow=(-0.0018, 0.0006, 1.05), gaunt=0.35)
    b.hair_cap("hair_grey", front=1.75, side=1.69, back=1.635, thick=0.006, rows=4, jag=0.003)
    moustache(b, "hair_grey", 1.1, 0.008)
    b.eyepiece(-0.034, 1.7, "gold", "glow_white", r=0.018, depth=0.006, out=(-0.15, 0, 1))
    b.seg((-0.05, 1.69, b.hs.z(-0.05, 1.69) + 0.004), (-0.07, 1.56, 0.07), 0.003, 0.003, "gold", "head",
          mat="metal", bevel=0.001, out=(-1, 0, 0.3))
    b.peaked_cap("black", "red", "black", "steel", h=0.13, top_r=0.146, saddle=0.04)
    saber(b)
    return sk, b.g


def build_general():
    S = 1.32
    sk = make_skeleton(scale=S)
    b = Body(sk, scale=S, hi=True)
    b.bulk = 1.15  # bosses carry more mass than the rank and file
    b.torso("uniform_dark", "uniform_dark", "uniform_dark", width=1.22, depth=1.3, belly=0.035)
    b.limbs("uniform_dark", "uniform_dark", "black", "uniform_dark", "uniform_dark", "black", arm_r=1.35,
            leg_r=1.3, boot_top=0.45, cuff="red_dark")
    # greatcoat to the shins with a red hem
    b.skirt([(1.05, 0.08, 0.1, 0.122, 0.13), (0.94, 0.09, 0.12, 0.148, 0.156), (0.66, 0.1, 0.126, 0.158, 0.166),
             (0.34, 0.108, 0.132, 0.166, 0.174)], "uniform_dark", hem="red_dark", hem_h=0.04)
    stand_collar(b, "red_dark", r=0.075, h=0.05)
    for sx in (1, -1):  # broad red lapels, double row of gilt buttons
        lapel = [(sx * 0.03, 1.22), (sx * 0.13, 1.33), (sx * 0.19, 1.46), (sx * 0.09, 1.51), (sx * 0.05, 1.47)]
        b.applique(lapel[::sx], "red_dark", "chest", inflate=0.003, thick=0.016)
        for y, j in ((1.08, "spine"), (1.17, "spine"), (1.26, "chest")):
            b.button(sx * 0.07, y, "gold", j, 0.01)
    b.band(0.99, 1.06, 0.016, "black", "spine")
    buckle(b, 1.025, "gold", "spine", 0.022, w=0.07, h=0.055)
    # medals
    for i in range(3):
        for j in range(2):
            p, R = b.on(-0.07 - j * 0.04, 1.4 - i * 0.034, 1, 0.012)
            b.rbox(p, (0.036, 0.026, 0.008), ["red", "white", "red_dark"][(i + j) % 3], "chest", bevel=0.003, rot=R)
            if i == 2:
                b.ball(p + R @ v3(0, -0.036, 0.006), (0.014, 0.014, 0.005), "gold", "chest", "metal", rings=2, segs=8)
    # gold epaulettes with bullion fringe
    for sx in (1, -1):  # massive bullion epaulettes that square off the shoulders
        c = v3(sx * 0.222, 1.522, -0.004)
        ax = normalize(v3(sx * 0.32, 1, 0))
        b.revolve(c - ax * 0.014, ax, [(0.0, 0.0), (0.075, 0.001), (0.106, 0.01), (0.114, 0.02), (0.1, 0.034),
                                       (0.058, 0.042), (0.0, 0.045)], "gold", "chest", "metal", segs=18)
        for k in range(8):
            a = math.radians(-80 + 160 * k / 7)
            p = c + v3(sx * 0.1 * math.cos(a), -0.008, 0.09 * math.sin(a))
            b.capsule(p, p + v3(sx * 0.018, -0.1, 0), 0.012, 0.011, "gold_dark", "chest", "metal", sides=5, rings=1)
    # cape hanging from behind the shoulders (under the epaulettes), held by a gold cord across the chest
    b.sheet([(1.515, 0, -0.004, 0.19, 0.126, 206, 334), (1.45, 0, -0.01, 0.32, 0.17, 202, 338),
             (1.3, 0, -0.01, 0.316, 0.19, 205, 335), (1.0, 0, -0.012, 0.33, 0.226, 209, 331),
             (0.66, 0, -0.014, 0.35, 0.26, 213, 327)], "red_dark", "chest", thick=0.018, segs=8, top=True, span=0.1,
            folds=6, fold_amp=0.04)
    cord = [b.on(x, y, 1, 0.03)[0] for x, y in ((0.15, 1.488), (0.08, 1.468), (0.0, 1.46))]
    cord = [v3(0.17, 1.515, -0.08)] + cord + [v3(-p[0], p[1], p[2]) for p in cord[-2::-1]] + [v3(-0.17, 1.515, -0.08)]
    b.tube_path(cord, [0.009] * len(cord), "gold_dark", "chest", "metal", sides=5)
    b.ball(cord[3], (0.026, 0.026, 0.013), "gold", "chest", "metal", rings=2, segs=8)  # clasp
    # head: heavy jaw, grey beard, peaked cap with a gold band
    b.neck_head("skin_pale", jaw=1.2, brows="hair_grey", eyes="iris_grey", lips=None, age=2,
                brow=(-0.0016, 0.0005, 1.35))
    b.hair_cap("hair_grey", front=1.75, side=1.665, back=1.63, thick=0.006, rows=4, jag=0.003)
    beard(b, "hair_grey", y0=1.548, inflate=0.018, jut=0.014, chin=0.01)
    moustache(b, "hair_grey", 1.4, 0.016, thick=1.1)
    b.peaked_cap("uniform_dark", "gold", "black", "gold", r=0.108, top_r=0.146, h=0.118)
    gear_mace(b)
    return sk, b.g


def build_rebel(variant=0):
    sk = make_skeleton()
    b = Body(sk)
    if variant == 0:  # Ilya: shirt with rolled sleeves, waistcoat, flat cap, red neckerchief
        b.torso("cream", "cream", "denim")
        b.limbs("cream", "skin_dark", "skin_dark", "denim", "denim", "brown_dark", boot_top=0.3, boot="laced",
                worn=True, laces="black", rolled="cream", sole="brown_dark")
        sg = b.res("torso")
        b.loft([b.ts.ring(y, sg, d) for y, d in ((1.04, 0.026), (1.06, 0.022), (1.11, 0.018), (1.16, 0.016),
                                                  (1.21, 0.016), (1.27, 0.016))], "brown", "spine", cap0=True,
               subdiv=0)
        b.loft([b.ts.ring(y, sg, d) for y, d in ((1.22, 0.018), (1.27, 0.017), (1.31, 0.016), (1.35, 0.016),
                                                  (1.385, 0.016), (1.415, 0.016), (1.44, 0.016), (1.465, 0.015),
                                                  (1.488, 0.013))], "brown", "chest", cap1=True, subdiv=0)
        b.applique([(-0.024, 1.05), (0.024, 1.05), (0.06, 1.49), (-0.06, 1.49)], "cream", "chest", inflate=0.018,
                   thick=0.003)
        for y, j in ((1.1, "spine"), (1.17, "spine"), (1.24, "chest"), (1.31, "chest")):
            b.button(0.032 if y > 1.2 else 0.028, y, "brown_dark", j, 0.0085, inflate=0.02)
        for sx in (1, -1):
            b.patch(sx * 0.085, 1.14, 0.06, 0.014, "brown_dark", "spine", inflate=0.02, thick=0.007)
        b.band(1.0, 1.045, 0.026, "leather", "spine")
        buckle(b, 1.022, "steel", "spine", 0.03, w=0.044, h=0.036)
        bandolier(b, -0.12, 1.46, 0.15, 1.07, inflate=0.026, n=7)
        neckerchief(b, "red")
        b.neck_head("skin_dark", eyes="iris_brown", lips=None, brow=(0.0, 0.0012, 1.1))
        stubble(b, "stubble_dark")
        b.hair_cap("hair", front=1.76, side=1.67, back=1.62, thick=0.008, ridges=0.2)
        flat_cap(b, "charcoal")
        rifle(b, cloth="red")
    else:  # Dana: khaki shirt, bandolier, beret, face scarf
        b.torso("khaki", "khaki", "olive_dark")
        b.limbs("khaki", "khaki", "leather", "olive_dark", "olive_dark", "black", boot_top=0.36, boot="laced",
                worn=True, laces="brown_dark", cuff="khaki")
        for sx in (1, -1):
            b.pocket(sx * 0.08, 1.37, 0.06, 0.07, "khaki", "khaki", "chest", button="brown_dark")
        bandolier(b, 0.12, 1.46, -0.15, 1.07, inflate=0.012, n=6, t0=0.16, t1=0.42)
        bandolier(b, -0.12, 1.46, 0.15, 1.07, inflate=0.024, n=6, t0=0.58, t1=0.84)
        b.band(1.0, 1.045, 0.012, "leather", "spine")
        buckle(b, 1.022, "steel", "spine", 0.016, w=0.04, h=0.034)
        pouch(b, -0.12, 1.0, "leather", "spine", 0.016, flap="brown_dark")
        b.neck_head("skin", eyes="iris_green", lips=None, mouth=False, brow=(-0.0004, 0.0014, 0.8))
        hs = b.hs
        b.hair_cap("hair", front=1.76, side=1.66, back=1.6, thick=0.01, puff=0.0)
        # red scarf pulled up over nose and mouth, wrapped round the neck
        nose = lambda x, y: 0.024 * max(0.0, 1 - (x / 0.034) ** 2) * min(1.0, max(0.0, (y - 1.6) / 0.06))
        b.panel([(1.552, -0.036, 0.036), (1.588, -0.05, 0.05), (1.615, -0.076, 0.076), (1.642, -0.086, 0.086), (1.672, -0.09, 0.09)], "red",
                "head", 0.006, 0.008, nx=4, shape=hs, bump=nose)
        b.neck_loft([(1.498, 0.0, -0.006), (1.51, 0.0, 0.016), (1.524, 0.45, 0.032), (1.55, 0.9, 0.026),
                     (1.575, 1.0, 0.012), (1.58, 1.0, -0.004)], 0.068, "red", ("chest", "neck", 1.535))
        # big floppy beret pulled down to the side
        R = rot_z(math.radians(16)) @ rot_x(math.radians(-6))
        base = v3(0.0, 1.766, -0.01)
        b.lathe(base, R @ v3(0, 1, 0), [(0.1, -0.006), (0.108, 0.0), (0.114, 0.014), (0.148, 0.036), (0.156, 0.05),
                                        (0.136, 0.068), (0.064, 0.082), (0.0, 0.085)], "red", "head", sides=14,
                caps=True, crease=50, colors=["red_dark", "red_dark", "red", "red", "red", "red", "red"])
        b.ball(base + R @ v3(-0.082, 0.042, 0.094), (0.015, 0.015, 0.007), "gold", "head", "metal", rings=2, segs=6)
        b.capsule(base + R @ v3(0, 0.083, 0), base + R @ v3(0.004, 0.1, 0.0), 0.006, 0.004, "red_dark", "head",
                  sides=5, rings=1)  # stalk on the crown
        rifle(b, cloth="red_dark")
    armband(b, "red")
    return sk, b.g


# ---------------------------------------------------------------------------
# Animation helpers
# ---------------------------------------------------------------------------

def periodic(length, cycles):
    return 2 * math.pi * cycles / length


def periodic_curve(points):
    """Smooth periodic curve through (u, value) points, u in [0, 1): f(u) for any u."""
    pts = sorted(points)
    u0 = pts[0][0]
    tr = Track([(u, (v, 0.0, 0.0), "smooth") for u, v in pts] + [(u0 + 1.0, (pts[0][1], 0.0, 0.0), "smooth")])
    tr.loop = True

    def f(u):
        return float(Anim.sample(tr, (u - u0) % 1.0 + u0)[0])
    return f


def _leg_ik(l1, l2, dz, dy):
    """Sagittal two-bone IK from the hip to an ankle at (dz forward, dy up): (thigh forward angle,
    knee flexion) in degrees; the knee bends forwards."""
    d = min(math.hypot(dz, dy), (l1 + l2) * 0.9995)
    phi = math.acos(max(-1.0, min(1.0, (d * d - l1 * l1 - l2 * l2) / (2 * l1 * l2))))
    alpha = math.atan2(dz, -dy)
    beta = math.asin(max(-1.0, min(1.0, l2 * math.sin(phi) / d)))
    return math.degrees(alpha + beta), math.degrees(phi)


class run_overlay:
    """Locomotion cycle layered on a pose (a run, or a walk with gait="walk").

    While a foot is on the ground its leg is solved with IK, so the foot stays planted while the
    body passes over it at `speed` m/s (the speed the game matches with the playback rate): the
    knee takes the weight, the heel peels off and the toes push. In the air the leg follows a swing
    curve (heel up to the seat, thigh driving forwards up to `amp` degrees, knee bent up to `knee`).
    The pelvis turns, rolls and sways with the stride, the shoulders counter-rotate, the arms swing
    and the head stays steady. The exporter grounds the cycle (glb.ground_frames): planted feet sit
    on the floor and a run floats in its flight phase.
    duty: share of the stride a foot spends on the ground (sprint ~0.2, jog ~0.35, walk ~0.6)."""

    def __init__(self, length, amp=42, knee=75, bob=0.045, arm=0, twist=7, lean=0, legs=True, arms_free=False,
                 gait="run", duty=None, speed=4.0):
        self.length, self.amp, self.knee, self.bob, self.arm, self.twist = length, amp, knee, bob, arm, twist
        self.lean, self.legs, self.arms_free, self.gait = lean, legs, arms_free, gait
        self.walk = gait == "walk"
        self.duty_pref = duty or (0.6 if self.walk else 0.3)
        self.speed = speed
        self.sway = 0.02 if self.walk else 0.012
        self.roll = 0.5 * twist
        self._curves = None
        self.bind(None)

    # -- the stride, solved for a skeleton ------------------------------------------------------
    def bind(self, skel):
        sc = 1.0
        if skel is not None and "thigh_L" in skel.gpos:
            sc = float(skel.gpos["thigh_L"][1]) / 0.91
        self.sc = sc
        l1, l2 = 0.40 * sc, 0.41 * sc
        ah, bz = 0.10 * sc, 0.18 * sc  # ankle height, ankle to the tip of the toes (the pivot of the roll)
        L = self.length
        D = self.speed * self.duty_pref * L
        cap = (l1 + l2) * (1.05 if self.walk else 0.92)
        duty = self.duty_pref
        if D > cap:  # the legs cannot sweep that far: shorter stance, the game speeds the cycle up
            D = cap
            duty = max(0.17, D / (self.speed * L))
        self.duty, self.D = duty, D
        p_off = 30.0 if self.walk else 40.0
        p_land = -14.0 if self.walk else -3.0
        k_land, k_off = (6, 8) if self.walk else (16, 12)
        f_front = 0.5

        def pitch(s):
            if s < 0.15:
                return p_land * (1 - s / 0.15)
            return p_off * max(0.0, (s - 0.45) / 0.55) ** 1.6

        def ankle(s):  # ankle (z, y) relative to the hip's foot-print, foot rolling over the ball
            ball = f_front * D + bz - D * s
            p = math.radians(pitch(s))
            return ball - bz * math.cos(p) + ah * math.sin(p), ah * math.cos(p) + bz * math.sin(p)

        def hip_h(s, knee_deg):
            z, y = ankle(s)
            d = math.sqrt(l1 * l1 + l2 * l2 + 2 * l1 * l2 * math.cos(math.radians(knee_deg)))
            return y + math.sqrt(max(1e-4, d * d - z * z))

        # split the stance between in front of and behind the hip so that the landing and the
        # push-off leg reach the ground from the same height
        lo, hi = 0.05, 0.8
        for _ in range(30):
            f_front = 0.5 * (lo + hi)
            if hip_h(0.0, k_land) > hip_h(1.0, k_off):
                lo = f_front
            else:
                hi = f_front
        h_edge = min(hip_h(0.0, k_land), hip_h(1.0, k_off))
        h_mid = hip_h(0.5, 6) if self.walk else hip_h(0.5, 36)
        bump = (min(h_mid, hip_h(0.5, 4)) - h_edge) if self.walk else -(h_edge - h_mid)

        thigh, knee, foot = [], [], []
        n = 8
        for i in range(n + 1):
            s = i / n
            z, y = ankle(s)
            H = h_edge + bump * math.sin(math.pi * s)
            th, kn = _leg_ik(l1, l2, z, y - H)
            u = s * duty
            thigh.append((u, -th))
            knee.append((u, kn))
            foot.append((u, pitch(s)))
        th_c, kn_c = -thigh[0][1], knee[0][1]
        th_o, kn_o, p_o = -thigh[-1][1], knee[-1][1], foot[-1][1]
        th_max = max(self.amp, th_c + (3 if self.walk else 8))
        K = max(self.knee, kn_o + 10)

        def sw(s):
            return duty + (1 - duty) * s
        if self.walk:
            thigh += [(sw(0.45), -0.4 * th_max), (sw(0.85), -th_max)]
            knee += [(sw(0.3), K), (sw(0.7), 0.35 * K + 0.65 * kn_c)]
            foot += [(sw(0.25), p_o * 0.4), (sw(0.6), 4.0), (sw(0.9), p_land * 0.6)]
        else:
            thigh += [(sw(0.35), -0.1 * th_max), (sw(0.72), -th_max), (sw(0.9), -0.5 * (th_max + th_c))]
            knee += [(sw(0.3), K), (sw(0.62), 0.55 * K), (sw(0.88), kn_c + 6)]
            foot += [(sw(0.15), p_o + 18), (sw(0.5), 18.0), (sw(0.85), -6.0)]
        self._curves = (periodic_curve(thigh), periodic_curve(knee), periodic_curve(foot))
        return self

    def leg(self, u):
        th_c, kn_c, ft_c = self._curves
        th, kn, ft = th_c(u), kn_c(u), ft_c(u)
        return th, kn, ft - th - kn

    # -- the overlay -----------------------------------------------------------------------------
    def __call__(self, bone, t):
        u = (t / self.length) % 1.0
        d = self.duty
        twist = self.twist
        s_leg = math.cos(2 * math.pi * (u - (d + (1 - d) * 0.72)))  # +1: left leg forward, right arm forward
        side = math.cos(2 * math.pi * (u - 0.5 * d))  # +1: weight on the left foot
        hips_y = -twist * s_leg
        hips_z = self.roll * side
        dx = self.sway * side
        chest_rel = 2.3 * twist * s_leg  # shoulders turn against the pelvis
        if self.legs:
            if bone in ("thigh_L", "shin_L", "foot_L", "thigh_R", "shin_R", "foot_R"):
                th, kn, ft = self.leg(u if bone.endswith("L") else u + 0.5)
                if bone.startswith("thigh"):
                    return (th, -hips_y, -hips_z - math.degrees(dx / (0.82 * self.sc)))
                return (kn, 0, 0) if bone.startswith("shin") else (ft, 0, 0)
            if bone == "root":
                return (dx, 0, 0)
            if bone == "hips":
                return (0, hips_y, hips_z)
            bounce = math.cos(4 * math.pi * (u - 0.5 * d))
            if bone == "spine":
                return (self.lean + 1.5 * bounce, 0.5 * chest_rel, -0.6 * hips_z)
            if bone == "chest":
                return (0, 0.5 * chest_rel, -0.3 * hips_z)
            if bone == "neck":
                return (0, -0.5 * (hips_y + chest_rel), 0)
            if bone == "head":
                return (-1.2 * bounce, -0.5 * (hips_y + chest_rel), -0.1 * hips_z)
            if bone in ("weapon@aim", "weaponL@aim"):  # weapons ride with the shoulders, not the pelvis
                return (chest_rel, 0, 0)
        if self.arm:
            arm = self.arm
            if bone == "upperarm_L":
                return (arm * s_leg, 0, 0)
            if bone == "forearm_L":
                return (-22 - 22 * (0.5 - 0.5 * s_leg), 0, 0)
            if self.arms_free and bone == "upperarm_R":
                return (-arm * s_leg, 0, 0)
            if self.arms_free and bone == "forearm_R":
                return (-22 - 22 * (0.5 + 0.5 * s_leg), 0, 0)
        return None

    # -- ground contact for the exporter -------------------------------------------------------
    def stance(self, t):
        """The feet on the ground at time t."""
        if not self.legs:
            return None
        u = (t / self.length) % 1.0
        out = []
        if u < self.duty + 1e-6:
            out.append("foot_L")
        if (u - 0.5) % 1.0 < self.duty + 1e-6:
            out.append("foot_R")
        return out

    def lift(self, t):
        """Extra height of the body in the flight phase of a run (an arc between toe-off and landing)."""
        if self.walk:
            return 0.0
        v = (t / self.length) % 0.5
        d = self.duty
        return self.bob * 0.5 * math.sin(math.pi * (v - d) / (0.5 - d)) if v > d else 0.0


class reverse_loco:
    """A locomotion overlay played backwards: a walk cycle turned into stepping back (the planted foot
    slides forwards under the body, so the body really travels backwards)."""

    def __init__(self, inner):
        self.inner = inner
        self.length = inner.length

    def bind(self, skel):
        self.inner.bind(skel)

    def __call__(self, bone, t):
        return self.inner(bone, self.length - t)

    def stance(self, t):
        return self.inner.stance(self.length - t)

    def lift(self, t):
        return self.inner.lift(self.length - t)


def breathe_overlay(length, amt=2.5, bob=0.008):
    """Idle life: breathing in the chest and shoulders, a slow shift of weight from foot to foot
    (pelvis sways and rolls, the spine balances it) and a head that drifts a little."""
    w = periodic(length, 1)

    def f(bone, t):
        b = math.sin(w * t)
        shift = math.sin(w * t + 1.3)
        dx = 0.01 * shift
        if bone == "chest":
            return (amt * b, 0, 0.6 * shift)
        if bone == "root":
            return (dx, bob * b, 0)
        if bone == "hips":
            return (0, 1.2 * math.sin(w * t + 2.2), 1.4 * shift)
        if bone == "spine":
            return (0, 0, -1.6 * shift)
        if bone in ("thigh_L", "thigh_R"):
            return (0, -1.2 * math.sin(w * t + 2.2), -1.4 * shift - math.degrees(dx / 0.82))
        if bone == "neck":
            return (0, 2.0 * math.sin(w * t + 0.4), -0.4 * shift)
        if bone == "head":
            return (-amt * 0.6 * b, 1.5 * math.sin(w * t + 0.9), 0)
        if bone in ("upperarm_L", "upperarm_R"):
            return (0, 0, (0.8 if bone.endswith("L") else -0.8) * (b + 1))
        return None
    return f


def scarf_overlay(length, base=(12, 0, 0), amp=10, speed=2.0, loop=True):
    cycles = max(1, round(speed * length)) if loop else speed * length
    w = periodic(length, cycles)

    def f(bone, t):
        if bone == "scarf_1":
            return (base[0] + amp * math.sin(w * t), base[1], base[2] + amp * 0.6 * math.sin(w * t * 0.5))
        if bone == "scarf_2":
            return (base[0] * 0.6 + amp * 1.3 * math.sin(w * t - 1.0), 0, amp * 0.8 * math.sin(w * t - 0.5))
        return None
    return f


def merge(*poses):
    out = {}
    for p in poses:
        out.update(p)
    return out


# ---------------------------------------------------------------------------
# Hero animations (glaive)
# ---------------------------------------------------------------------------

LEGS_STANCE = {
    "thigh_L": (-28, 8, 6), "shin_L": (32, 0, 0), "foot_L": (-4, -8, 0),
    "thigh_R": (14, -12, -8), "shin_R": (24, 0, 0), "foot_R": (-38, 12, 0),
}
LEGS_WIDE = {
    "thigh_L": (-38, 10, 14), "shin_L": (48, 0, 0), "foot_L": (-10, -10, 0),
    "thigh_R": (22, -10, -16), "shin_R": (36, 0, 0), "foot_R": (-58, 10, 0),
}
LEGS_SQUAT = {
    "thigh_L": (-55, 0, 12), "shin_L": (85, 0, 0), "foot_L": (-30, 0, 0),
    "thigh_R": (-20, 0, -14), "shin_R": (70, 0, 0), "foot_R": (-50, 0, 0),
}
LEGS_NEUTRAL = {k: (0, 0, 0) for k in ("thigh_L", "shin_L", "foot_L", "thigh_R", "shin_R", "foot_R")}

HERO_STANCE = merge(LEGS_STANCE, {
    "root": (0, -0.06, 0),
    "hips": (0, -18, 0), "spine": (8, -6, 0), "chest": (2, -8, 0), "neck": (0, 12, 0), "head": (-4, 16, 0),
    "upperarm_R": (-18, 0, -18), "forearm_R": (-55, 0, 0), "hand_R": (0, 0, 0),
    "upperarm_L": (-30, 0, 20), "forearm_L": (-60, 0, 0),
    "weapon@aim": (22, -22, 0), "ikL": (1, 0.6, 0),
    "scarf_1": (0, 0, 0), "scarf_2": (0, 0, 0),
})


def sweep_arm(yaw, lift=-82, bend=-18):
    """Right arm held out horizontally, swept around the body by yaw."""
    return {"upperarm_R": (0, yaw, lift), "forearm_R": (bend, 0, 0)}


def hero_anims():
    A = []
    S = HERO_STANCE

    a = Anim("idle", 2.0, S, loop=True)
    a.overlay(breathe_overlay(2.0)).overlay(scarf_overlay(2.0, amp=6, speed=1.0))
    A.append(a)

    a = Anim("run", 0.52, merge(S, LEGS_NEUTRAL, {
        "root": (0, -0.04, 0), "hips": (0, 0, 0), "spine": (16, 0, 0), "chest": (4, 0, 0), "neck": (0, 0, 0),
        "head": (-14, 0, 0), "upperarm_R": (20, 0, -12), "forearm_R": (-30, 0, 0),
        "weapon@aim": (-12, 8, 0), "ikL": (0, 0.6, 0), "upperarm_L": (0, 0, 10), "forearm_L": (-40, 0, 0)}),
        loop=True)
    a.overlay(run_overlay(0.52, amp=60, knee=110, bob=0.06, arm=40, twist=8, lean=6, duty=0.22, speed=7.6))
    a.overlay(scarf_overlay(0.52, base=(70, 0, 0), amp=10, speed=3.8))
    A.append(a)

    # --- light combo ------------------------------------------------------
    a = Anim("atk1", 0.5, S)  # right-to-left horizontal slash
    a.key(0.07, merge(LEGS_WIDE, {"hips": (0, -40, 0), "chest": (0, -30, 0), "ikL": (0, 0.6, 0),
                                  **sweep_arm(-35), "weapon@aim": (-95, -5, 90)}), "out")
    a.key(0.2, {"hips": (0, 25, 0), "chest": (0, 30, 0), **sweep_arm(140), "weapon@aim": (110, 0, 90),
                "spine": (10, 15, 0)}, "snap")
    a.key(0.3, {**sweep_arm(160), "weapon@aim": (135, 3, 90)}, "out")
    a.key(0.5, S)
    a.hit(0.15)
    a.overlay(scarf_overlay(0.5, base=(30, 0, 0), amp=18, speed=3, loop=False))
    A.append(a)

    a = Anim("atk2", 0.5, S)  # backhand left-to-right
    a.key(0.07, merge(LEGS_WIDE, {"hips": (0, 30, 0), "chest": (0, 35, 0), "ikL": (0, 0.6, 0),
                                  **sweep_arm(150, bend=-50), "weapon@aim": (125, -8, -90)}), "out")
    a.key(0.2, {"hips": (0, -40, 0), "chest": (0, -35, 0), **sweep_arm(-30, bend=-5),
                "weapon@aim": (-110, 0, -90)}, "snap")
    a.key(0.3, {**sweep_arm(-45, bend=-5), "weapon@aim": (-135, 4, -90)}, "out")
    a.key(0.5, S)
    a.hit(0.15)
    a.overlay(scarf_overlay(0.5, base=(30, 0, 0), amp=18, speed=3, loop=False))
    A.append(a)

    a = Anim("atk3", 0.55, S)  # lunging thrust
    a.key(0.12, {"root": (0, -0.12, -0.12), "hips": (0, -35, 0), "chest": (0, -25, 0), "spine": (4, -10, 0),
                 "upperarm_R": (25, 0, -20), "forearm_R": (-95, 0, 0), "weapon@aim": (25, -4, 0),
                 "ikL": (1, 0.55, 0), **LEGS_WIDE}, "out")
    a.key(0.22, {"root": (0, -0.16, 0.3), "hips": (0, -10, 0), "chest": (0, -10, 0), "spine": (18, 0, 0),
                 "upperarm_R": (-75, 0, -12), "forearm_R": (-12, 0, 0), "weapon@aim": (10, 0, 0),
                 "ikL": (1, 0.45, 0), "thigh_L": (-62, 6, 8), "shin_L": (60, 0, 0), "foot_L": (0, 0, 0),
                 "thigh_R": (30, -8, -8), "shin_R": (12, 0, 0), "foot_R": (-42, 0, 0)}, "snap")
    a.key(0.36, {"root": (0, -0.14, 0.28)}, "smooth")
    a.key(0.55, S)
    a.hit(0.2)
    a.overlay(scarf_overlay(0.55, base=(40, 0, 0), amp=15, speed=3, loop=False))
    A.append(a)

    a = Anim("atk4", 0.62, S)  # spinning slash
    a.key(0.08, merge(LEGS_WIDE, {"hips": (0, -45, 0), "chest": (0, -20, 0), "ikL": (0, 0.6, 0),
                                  **sweep_arm(20), "weapon@aim": (-60, 0, 90), "root": (0, -0.12, 0)}), "out")
    a.key(0.42, {"hips": (0, 330, 0), "chest": (0, 10, 0), **sweep_arm(110), "weapon@aim": (100, 0, 90),
                 "root": (0, -0.12, 0)}, "lin")
    a.key(0.62, merge(S, {"hips": (0, 342, 0)}))
    a.hit(0.2, 0.34)
    a.overlay(scarf_overlay(0.62, base=(50, 0, 30), amp=20, speed=3, loop=False))
    A.append(a)

    a = Anim("atk5", 0.66, S)  # overhead smash
    a.key(0.17, {"root": (0, 0.02, -0.05), "hips": (0, -10, 0), "spine": (-12, 0, 0), "chest": (-8, 0, 0),
                 "upperarm_R": (-165, 0, -15), "forearm_R": (-25, 0, 0), "weapon@aim": (0, -115, 0),
                 "ikL": (1, 0.5, 0), "thigh_L": (-20, 0, 6), "shin_L": (20, 0, 0)}, "out")
    a.key(0.3, {"root": (0, -0.22, 0.15), "spine": (28, 0, 0), "chest": (10, 0, 0),
                "upperarm_R": (-62, 0, -10), "forearm_R": (-10, 0, 0), "weapon@aim": (0, 42, 0),
                **LEGS_SQUAT}, "snap")
    a.key(0.46, {}, "smooth")
    a.key(0.66, S)
    a.hit(0.29)
    a.overlay(scarf_overlay(0.66, base=(30, 0, 0), amp=25, speed=3, loop=False))
    A.append(a)

    a = Anim("atk6", 0.9, S)  # helicopter twirl + slam
    a.key(0.1, {"root": (0, 0.0, 0), "spine": (-6, 0, 0), "upperarm_R": (-155, 0, -10),
                "forearm_R": (-20, 0, 0), "weapon@aim": (0, -8, 90), "ikL": (0, 0.5, 0),
                "upperarm_L": (-20, 0, 40), "forearm_L": (-30, 0, 0), **LEGS_WIDE}, "out")
    a.key(0.55, {"weapon@aim": (720, -8, 90), "hips": (0, 70, 0)}, "lin")
    a.key(0.7, {"root": (0, -0.22, 0.15), "hips": (0, -10, 0), "spine": (28, 0, 0),
                "upperarm_R": (-62, 0, -10), "forearm_R": (-10, 0, 0), "weapon@aim": (0, 45, 0),
                "ikL": (1, 0.5, 0), **LEGS_SQUAT}, "snap")
    a.key(0.9, S)
    a.hit(0.22, 0.36, 0.5, 0.69)
    a.overlay(scarf_overlay(0.9, base=(40, 0, 20), amp=22, speed=3, loop=False))
    A.append(a)

    # Banner Breaker: gathers out of the atk6 slam, leaps with the glaive drawn far behind her head
    # (body arched like a bow), chops it down edge-first into a kneeling lunge and holds while the
    # shockwave runs forward along the ground (one hit per step of the line), then rips the blade out.
    a = Anim("atk7", 1.1, S)
    a.key(0.133, {"root": (0, -0.25, 0.02), **LEGS_SQUAT, "hips": (0, -8, 0), "spine": (30, 0, 0), "chest": (8, 0, 0),
                  "neck": (0, 4, 0), "head": (-22, 6, 0), "upperarm_R": (-34, 0, -18), "forearm_R": (-34, 0, 0),
                  "weapon@aim": (0, 26, 0), "ikL": (1, 0.55, 0)}, "out")
    a.key(0.233, {"root": (0, 0.4, 0.14), "hips": (-8, -4, 0), "spine": (-8, 0, 0), "chest": (-6, 0, 0),
                  "head": (-6, 4, 0), "upperarm_R": (-152, 0, -12), "forearm_R": (-40, 0, 0),
                  "weapon@aim": (10, -100, 100), "thigh_L": (-34, 0, 8), "shin_L": (40, 0, 0), "foot_L": (25, 0, 0),
                  "thigh_R": (18, 0, -6), "shin_R": (52, 0, 0), "foot_R": (30, 0, 0)}, "out")
    a.key(0.333, {"root": (0, 0.8, 0.3), "hips": (-26, -4, 0), "spine": (-28, 0, 0), "chest": (-14, 0, 0),
                  "neck": (8, 0, 0), "head": (20, 4, 0), "upperarm_R": (-166, 0, -14), "forearm_R": (-72, 0, 0),
                  "weapon@aim": (24, -212, 180), "thigh_L": (30, 0, 8), "shin_L": (96, 0, 0), "foot_L": (30, 0, 0),
                  "thigh_R": (44, 0, -6), "shin_R": (110, 0, 0), "foot_R": (35, 0, 0)}, "smooth")
    chop = {"root": (0, -0.3, 0.36), "hips": (10, -6, 0), "spine": (26, 0, 0), "chest": (10, 0, 0), "neck": (0, 4, 0),
            "head": (-26, 4, 0), "upperarm_R": (-74, 0, -10), "forearm_R": (-6, 0, 0), "weapon@aim": (-14, 18, 180),
            "thigh_L": (-84, 6, 8), "shin_L": (96, 0, 0), "foot_L": (-14, 0, 0),
            "thigh_R": (30, -8, -8), "shin_R": (62, 0, 0), "foot_R": (-34, 0, 0)}
    a.key(0.433, chop, "in")
    a.key(0.64, {"root": (0, -0.33, 0.34), "spine": (29, 0, 0), "head": (-22, 4, 0)}, "smooth")
    a.key(0.84, {"root": (0, -0.14, 0.12), "hips": (4, -14, 0), "spine": (12, -4, 0), "chest": (4, -6, 0),
                 "neck": (0, 8, 0), "head": (-8, 12, 0), "upperarm_R": (-40, 0, -18), "forearm_R": (-62, 0, 0),
                 "weapon@aim": (18, -40, 290), **LEGS_WIDE}, "smooth")
    a.key(1.1, merge(S, {"weapon@aim": (22, -22, 360)}))
    a.hit(0.44, 0.5, 0.56, 0.62)
    a.overlay(scarf_overlay(1.1, base=(45, 0, 10), amp=24, speed=3, loop=False))
    A.append(a)

    # --- charge attacks ---------------------------------------------------------
    a = Anim("charge1", 0.8, S)  # rising launcher
    a.key(0.16, {"root": (0, -0.24, 0), "spine": (25, -10, 0), "upperarm_R": (-20, 0, -15),
                 "forearm_R": (-15, 0, 0), "weapon@aim": (0, 55, 0), "ikL": (1, 0.5, 0), **LEGS_SQUAT}, "out")
    a.key(0.32, {"root": (0, 0.14, 0.1), "spine": (-18, 0, 0), "chest": (-8, 0, 0),
                 "upperarm_R": (-175, 0, -10), "forearm_R": (-10, 0, 0), "weapon@aim": (0, -120, 0),
                 "ikL": (1, 0.45, 0), "thigh_L": (-40, 0, 5), "shin_L": (40, 0, 0), "thigh_R": (10, 0, -5),
                 "shin_R": (20, 0, 0), "foot_L": (0, 0, 0), "foot_R": (-10, 0, 0)}, "snap")
    a.key(0.5, {}, "smooth")
    a.key(0.8, S)
    a.hit(0.28)
    a.overlay(scarf_overlay(0.8, base=(20, 0, 0), amp=30, speed=3, loop=False))
    A.append(a)

    a = Anim("charge2", 1.05, S)  # thrust flurry
    pull = {"upperarm_R": (20, 0, -20), "forearm_R": (-95, 0, 0), "root": (0, -0.12, 0.0)}
    push = {"upperarm_R": (-78, 0, -12), "forearm_R": (-10, 0, 0), "root": (0, -0.14, 0.18)}
    a.key(0.08, merge(LEGS_WIDE, {"hips": (0, -25, 0), "spine": (14, 0, 0), "weapon@aim": (15, -2, 0),
                                  "ikL": (1, 0.5, 0)}, pull), "out")
    t = 0.12
    hits = []
    for i in range(6):
        aim = (15 + (i % 3 - 1) * 14, -4 + (i % 2) * 8, 0)
        a.key(t + 0.06, merge(push, {"weapon@aim": aim}), "snap")
        hits.append(t + 0.05)
        a.key(t + 0.12, merge(pull, {"weapon@aim": aim}), "smooth")
        t += 0.12
    a.key(1.05, S)
    a.hit(*hits)
    A.append(a)

    a = Anim("charge3", 1.0, S)  # leap and ground slam (shockwave)
    a.key(0.15, {"root": (0, -0.25, 0), **LEGS_SQUAT, "spine": (20, 0, 0), "upperarm_R": (-40, 0, -20),
                 "forearm_R": (-40, 0, 0), "weapon@aim": (0, -30, 0), "ikL": (1, 0.5, 0)}, "out")
    a.key(0.38, {"root": (0, 0.65, 0.2), "spine": (-15, 0, 0), "upperarm_R": (-170, 0, -10),
                 "forearm_R": (-20, 0, 0), "weapon@aim": (0, -125, 0), "thigh_L": (-70, 0, 10),
                 "shin_L": (100, 0, 0), "thigh_R": (-30, 0, -10), "shin_R": (90, 0, 0)}, "out")
    a.key(0.52, {"root": (0, -0.28, 0.35), "spine": (35, 0, 0), "upperarm_R": (-60, 0, -10),
                 "forearm_R": (-5, 0, 0), "weapon@aim": (0, 48, 0), **LEGS_SQUAT}, "in")
    a.key(0.72, {}, "smooth")
    a.key(1.0, S)
    a.hit(0.52)
    a.overlay(scarf_overlay(1.0, base=(40, 0, 0), amp=30, speed=3, loop=False))
    A.append(a)

    a = Anim("charge4", 1.25, S)  # whirlwind (3 spins)
    a.key(0.1, merge(LEGS_WIDE, {"root": (0, -0.14, 0), "hips": (0, -40, 0), **sweep_arm(30, lift=-78),
                                 "weapon@aim": (-50, 0, 90), "ikL": (0, 0.5, 0),
                                 "upperarm_L": (0, 0, 70), "forearm_L": (-10, 0, 0)}), "out")
    a.key(1.0, {"hips": (0, 1040, 0), **sweep_arm(100, lift=-78), "weapon@aim": (95, 0, 90)}, "lin")
    a.key(1.25, merge(S, {"hips": (0, 1062, 0)}))
    a.hit(*[0.18 + 0.12 * i for i in range(7)])
    a.overlay(scarf_overlay(1.25, base=(60, 0, 40), amp=25, speed=3, loop=False))
    A.append(a)

    # Banner Storm: two and a half turns that climb into the air, the glaive tilting further up on
    # every turn (a rising spiral that carries the crowd up with it), a hang with the blade raised,
    # then a dive into an edge-first slam.
    a = Anim("charge5", 1.6, S)
    a.chain = (0.012, 1.0)  # fast spin: keep the glaive on the arm
    a.key(0.12, merge(LEGS_WIDE, {"root": (0, -0.2, 0), "hips": (0, -50, 0), "spine": (14, 0, 0), "chest": (4, 0, 0),
                                  **sweep_arm(28, lift=-76), "weapon@aim": (-52, 4, 90), "ikL": (0, 0.5, 0),
                                  "upperarm_L": (-10, 0, 62), "forearm_L": (-20, 0, 0)}), "out")
    a.key(0.5, {"root": (0, 0.45, 0.04), "hips": (0, -50 + 440, 0), "spine": (4, 0, 0), **sweep_arm(70, lift=-96),
                "weapon@aim": (-20, -14, 90), "thigh_L": (-50, 0, 8), "shin_L": (70, 0, 0), "foot_L": (20, 0, 0),
                "thigh_R": (-14, 0, -8), "shin_R": (80, 0, 0), "foot_R": (25, 0, 0)}, "lin")
    a.key(0.84, {"root": (0, 0.95, 0.08), "hips": (0, -50 + 900, 0), "spine": (-4, 0, 0), **sweep_arm(100, lift=-112),
                 "weapon@aim": (10, -32, 90), "thigh_L": (-80, 0, 10), "shin_L": (110, 0, 0),
                 "thigh_R": (-46, 0, -10), "shin_R": (112, 0, 0)}, "lin")
    a.key(0.967, {"root": (0, 1.02, 0.12), "hips": (-8, 1062, 0), "spine": (-18, 0, 0), "chest": (-10, 0, 0),
                 "head": (-6, 0, 0), "upperarm_R": (-172, 0, -10), "forearm_R": (-26, 0, 0),
                 "weapon@aim": (0, -130, 180), "ikL": (1, 0.5, 0), "upperarm_L": (-30, 0, 20),
                 "forearm_L": (-60, 0, 0)}, "smooth")
    a.key(1.133, {"root": (0, -0.3, 0.38), "hips": (6, 1062, 0), "spine": (36, 0, 0), "chest": (12, 0, 0),
                 "head": (-28, 0, 0), "upperarm_R": (-60, 0, -10), "forearm_R": (-6, 0, 0),
                 "weapon@aim": (0, 46, 180), **LEGS_SQUAT}, "in")
    a.key(1.32, {"root": (0, -0.3, 0.36)}, "smooth")
    a.key(1.6, merge(S, {"hips": (0, 1062, 0), "weapon@aim": (22, -22, 360)}))
    a.hit(0.22, 0.34, 0.46, 0.58, 0.7, 0.82, 1.14)
    a.overlay(scarf_overlay(1.6, base=(60, 0, 40), amp=25, speed=3, loop=False))
    A.append(a)

    # --- musou: "Revolution Fury" ------------------------------------------------
    a = Anim("musou", 2.7, S)
    a.key(0.15, {"root": (0, -0.05, 0), "spine": (-10, 0, 0), "upperarm_R": (-170, 0, -8), "forearm_R": (-5, 0, 0),
                 "weapon@aim": (0, -95, 0), "ikL": (0, 0.5, 0), "upperarm_L": (-150, 0, 30),
                 "forearm_L": (-20, 0, 0), "head": (-20, 0, 0), **LEGS_WIDE}, "out")
    a.key(0.45, {}, "smooth")
    a.key(0.55, {"root": (0, -0.14, 0), "hips": (0, -40, 0), "spine": (6, 0, 0), "head": (0, 0, 0),
                 **sweep_arm(30, lift=-80), "weapon@aim": (-50, 0, 90), "upperarm_L": (0, 0, 70),
                 "forearm_L": (-10, 0, 0)}, "out")
    a.key(1.75, {"hips": (0, 1400, 0), **sweep_arm(100, lift=-80), "weapon@aim": (95, 0, 90)}, "lin")
    a.key(1.9, {"root": (0, -0.25, 0), "hips": (0, 1440, 0), **LEGS_SQUAT, "spine": (20, 0, 0),
                "upperarm_R": (-40, 0, -20), "forearm_R": (-40, 0, 0), "weapon@aim": (0, -30, 0),
                "ikL": (1, 0.5, 0)}, "out")
    a.key(2.1, {"root": (0, 0.8, 0.2), "spine": (-15, 0, 0), "upperarm_R": (-170, 0, -10),
                "forearm_R": (-20, 0, 0), "weapon@aim": (0, -130, 0), "thigh_L": (-70, 0, 10),
                "shin_L": (100, 0, 0), "thigh_R": (-30, 0, -10), "shin_R": (90, 0, 0)}, "out")
    a.key(2.25, {"root": (0, -0.3, 0.35), "spine": (38, 0, 0), "upperarm_R": (-60, 0, -10),
                 "forearm_R": (-5, 0, 0), "weapon@aim": (0, 50, 0), **LEGS_SQUAT}, "in")
    a.key(2.45, {}, "smooth")
    a.key(2.7, merge(S, {"hips": (0, 1422, 0)}))
    a.hit(*[0.62 + 0.1 * i for i in range(12)], 2.25)
    a.overlay(scarf_overlay(2.7, base=(60, 0, 30), amp=25, speed=3, loop=False))
    A.append(a)

    # --- movement & reactions --------------------------------------------------------
    a = Anim("dodge", 0.45, S)
    a.key(0.08, {"root": (0, -0.32, 0), "spine": (45, 0, 0), "chest": (10, 0, 0), "head": (-30, 0, 0),
                 "upperarm_R": (35, 0, -15), "forearm_R": (-20, 0, 0), "weapon@aim": (-10, 15, 0),
                 "ikL": (0, 0.5, 0), "upperarm_L": (40, 0, 20), "forearm_L": (-20, 0, 0),
                 "thigh_L": (-75, 0, 8), "shin_L": (110, 0, 0), "foot_L": (-30, 0, 0),
                 "thigh_R": (20, 0, -8), "shin_R": (90, 0, 0), "foot_R": (-20, 0, 0)}, "out")
    a.key(0.3, {}, "smooth")
    a.key(0.45, S)
    a.overlay(scarf_overlay(0.45, base=(80, 0, 0), amp=10, speed=4, loop=False))
    A.append(a)

    a = Anim("hit", 0.38, S)
    a.key(0.07, {"spine": (-18, 8, 0), "chest": (-12, 0, 6), "head": (-25, 0, 0), "root": (0, -0.08, -0.06),
                 "upperarm_L": (10, 0, 40)}, "snap")
    a.key(0.38, S)
    A.append(a)

    # guard: the glaive held level across the chest in both hands, feet planted, knees soft (held loop)
    G = merge(S, LEGS_WIDE, {"root": (0, -0.12, 0), "hips": (0, -14, 0), "spine": (12, -2, 0), "chest": (4, -4, 0),
                             "neck": (0, 8, 0), "head": (-12, 10, 0), "upperarm_R": (-42, 0, -28),
                             "forearm_R": (-92, 0, 0), "weapon@aim": (90, -10, 0), "ikL": (1, 0.72, 0)})
    a = Anim("guard", 1.0, G, loop=True)
    a.overlay(breathe_overlay(1.0, amt=1.6, bob=0.006)).overlay(scarf_overlay(1.0, base=(14, 0, 0), amp=5, speed=1.0))
    A.append(a)

    # guard_hit: a blow lands on the shaft: it is shoved back against the chest and she slides back
    a = Anim("guard_hit", 0.35, G)
    a.key(0.06, {"root": (0, -0.17, -0.13), "spine": (-4, 2, 0), "chest": (-8, -2, 0), "head": (-22, 8, 0),
                 "upperarm_R": (-26, 0, -30), "forearm_R": (-108, 0, 0), "weapon@aim": (84, -14, 0)}, "snap")
    a.key(0.16, {"root": (0, -0.15, -0.1), "spine": (6, -2, 0), "chest": (0, -4, 0)}, "out")
    a.key(0.35, G, "smooth")
    a.overlay(scarf_overlay(0.35, base=(20, 0, 0), amp=14, speed=3, loop=False))
    A.append(a)

    a = Anim("knockdown", 0.6, S)
    a.key(0.15, {"root": (0, -0.2, -0.2), "hips": (-30, 0, 0), "spine": (-10, 0, 0), "ikL": (0, 0.5, 0),
                 "upperarm_L": (-60, 0, 60), "upperarm_R": (-60, 0, -40), "thigh_L": (-40, 0, 10),
                 "thigh_R": (-20, 0, -10), "head": (20, 0, 0)}, "out")
    a.key(0.45, {"root": (0, -0.78, -0.55), "hips": (-88, 0, 0), "spine": (-5, 0, 0), "chest": (0, 0, 0),
                 "head": (15, 0, 0), "upperarm_L": (-20, 0, 70), "forearm_L": (-30, 0, 0),
                 "upperarm_R": (-20, 0, -40), "forearm_R": (-20, 0, 0), "weapon@aim": (-30, 70, 0),
                 "thigh_L": (-10, 0, 15), "shin_L": (20, 0, 0), "thigh_R": (-30, 0, -10),
                 "shin_R": (50, 0, 0), "foot_L": (0, 0, 0), "foot_R": (0, 0, 0)}, "in")
    a.key(0.6, {}, "smooth")
    A.append(a)

    a = Anim("getup", 0.7, S)
    A.append(a)

    a = Anim("death", 1.5, S)
    a.key(0.2, {"root": (0, -0.1, -0.1), "spine": (-20, 0, 0), "head": (-30, 0, 0), "ikL": (0, 0.5, 0),
                "upperarm_L": (-30, 0, 40), "upperarm_R": (-40, 0, -30)}, "out")
    a.key(0.55, {"root": (0, -0.5, 0.0), "hips": (10, 0, 0), "spine": (30, 0, 0), "head": (20, 0, 0),
                 **LEGS_SQUAT, "thigh_L": (-80, 0, 10), "shin_L": (110, 0, 0), "thigh_R": (-70, 0, -10),
                 "shin_R": (120, 0, 0), "upperarm_R": (10, 0, -20), "weapon@aim": (-30, 50, 0)}, "in")
    a.key(1.0, {"root": (0, -0.82, 0.45), "hips": (88, 0, 0), "spine": (0, 0, 0), "chest": (0, 0, 0),
                "head": (-10, 40, 0), "thigh_L": (0, 0, 10), "shin_L": (10, 0, 0), "thigh_R": (0, 0, -5),
                "shin_R": (30, 0, 0), "upperarm_L": (-150, 0, 20), "upperarm_R": (-160, 0, -20),
                "forearm_L": (0, 0, 0), "forearm_R": (0, 0, 0), "weapon@aim": (-60, 85, 0),
                "foot_L": (40, 0, 0), "foot_R": (40, 0, 0)}, "in")
    a.key(1.5, {}, "smooth")
    A.append(a)

    a = Anim("victory", 2.0, S, loop=True)
    pose = {"root": (0, 0.0, 0), "hips": (0, 0, 0), "spine": (-6, 0, 0), "chest": (-4, 0, 0), "head": (-12, 0, 0),
            "upperarm_R": (-178, 0, -12), "forearm_R": (-5, 0, 0), "weapon@aim": (0, -88, 0),
            "ikL": (0, 0.5, 0), "upperarm_L": (-170, 0, 28), "forearm_L": (-15, 0, 0), **LEGS_NEUTRAL,
            "thigh_L": (-6, 0, 8), "thigh_R": (4, 0, -8)}
    a.key(0.0, pose)
    a.key(2.0, pose)
    a.overlay(breathe_overlay(2.0, amt=3)).overlay(scarf_overlay(2.0, base=(40, 0, 20), amp=14, speed=2))
    A.append(a)

    # sub-weapon throw: overhand with the left hand, the glaive held upright in the right
    a = Anim("throw", 0.62, S)
    hold = {"upperarm_R": (-22, 0, -20), "forearm_R": (-62, 0, 0), "weapon@aim": (-10, -76, 0), "ikL": (0, 0.6, 0)}
    a.key(0.16, merge(hold, {"upperarm_L": (-150, 30, 40), "forearm_L": (-110, 0, 0), "hips": (0, 28, 0),
                             "spine": (-4, 16, 0), "chest": (-6, 8, 0), "neck": (0, -6, 0), "head": (-8, -14, 0),
                             "root": (0, -0.08, -0.04), "thigh_L": (-20, 8, 6), "shin_L": (22, 0, 0)}), "out")
    a.key(0.28, merge(LEGS_WIDE, {"upperarm_L": (-115, -10, 14), "forearm_L": (-16, 0, 0), "hips": (0, -20, 0),
                                  "spine": (18, -12, 0), "chest": (6, -8, 0), "neck": (0, 12, 0), "head": (-10, 16, 0),
                                  "root": (0, -0.12, 0.08)}), "snap")
    a.key(0.38, {"upperarm_L": (-40, -20, 10), "forearm_L": (-20, 0, 0)}, "out")
    a.key(0.62, S)
    a.hit(0.28)
    a.overlay(scarf_overlay(0.62, base=(30, 0, 0), amp=18, speed=3, loop=False))
    A.append(a)
    fix_getup(A)
    return A


def last_pose(anim, bones):
    tr = anim.resolved(bones)
    return {b: tr[b][-1][1] for b in tr}


def fix_getup(A, stance=None):
    """Make 'getup' start where 'knockdown' ends and return to the stance."""
    kd = next(a for a in A if a.name == "knockdown")
    gu = next(a for a in A if a.name == "getup")
    bones = [j[0] for j in JOINTS] + ["scarf_1", "scarf_2", "weapon@aim", "ikL"]
    end = last_pose(kd, bones)
    st = dict(gu.base)
    gu.base = dict(end)
    gu.keys = []
    gu.key(0.0, end)
    gu.key(0.3, {"root": (0, -0.55, -0.1), "hips": (-20, 0, 0), "spine": (35, 0, 0), "head": (0, 0, 0),
                 **LEGS_SQUAT, "upperarm_L": (-30, 0, 30), "upperarm_R": (-30, 0, -20)}, "smooth")
    gu.key(gu.length, st, "smooth")


# ---------------------------------------------------------------------------
# Soldier / officer / rebel animations (rifle or saber)
# ---------------------------------------------------------------------------

def soldier_stance(style):
    legs = {"thigh_L": (-14, 4, 5), "shin_L": (18, 0, 0), "foot_L": (-4, 0, 0),
            "thigh_R": (8, -6, -5), "shin_R": (14, 0, 0), "foot_R": (-22, 6, 0)}
    if style == "rifle":
        return merge(legs, {"root": (0, -0.03, 0), "hips": (0, -12, 0), "spine": (6, -4, 0), "chest": (0, -6, 0),
                            "neck": (0, 10, 0), "head": (0, 12, 0),
                            "upperarm_R": (-12, 0, -14), "forearm_R": (-62, 0, 0),
                            "weapon@aim": (16, -26, 0), "ikL": (1, 0.42, 0)})
    if style == "shield":
        return merge(legs, {"root": (0, -0.06, 0), "hips": (0, 15, 0), "spine": (10, 0, 0), "chest": (0, 0, 0),
                            "head": (0, -15, 0),
                            "upperarm_L": (-35, 0, 15), "forearm_L": (0, 0, -95),
                            "upperarm_R": (-10, 0, -16), "forearm_R": (-70, 0, 0),
                            "weapon@aim": (-10, -50, 0)})
    # saber / one-handed
    return merge(legs, {"root": (0, -0.03, 0), "hips": (0, -10, 0), "spine": (6, 0, 0),
                        "upperarm_R": (-35, 0, -18), "forearm_R": (-45, 0, 0), "weapon@aim": (8, -40, 0),
                        "upperarm_L": (8, 0, 14), "forearm_L": (-20, 0, 0)})


def soldier_anims(style="rifle"):
    A = []
    S = soldier_stance(style)
    has_ik = style == "rifle"
    ik_off = {"ikL": (0, 0.42, 0)} if has_ik else {}
    ik_on = {"ikL": (1, 0.42, 0)} if has_ik else {}

    a = Anim("idle", 2.2, S, loop=True)
    a.overlay(breathe_overlay(2.2, amt=2))
    A.append(a)

    run_base = merge(S, LEGS_NEUTRAL, {"root": (0, -0.03, 0), "hips": (0, 0, 0), "spine": (14, 0, 0),
                                       "chest": (0, 0, 0), "neck": (0, 0, 0), "head": (-10, 0, 0)})
    if style == "rifle":
        run_base.update({"upperarm_R": (-5, 0, -14), "forearm_R": (-75, 0, 0), "weapon@aim": (40, -30, 0)})
    elif style == "shield":
        run_base.update({"hips": (0, 10, 0)})
    else:
        run_base.update({"upperarm_R": (-15, 0, -14), "forearm_R": (-60, 0, 0), "weapon@aim": (10, -55, 0)})
    a = Anim("run", 0.62, run_base, loop=True)
    a.overlay(run_overlay(0.62, amp=50, knee=95, bob=0.05, arm=0 if style != "saber" else 35, twist=6, duty=0.28,
                          speed=4.8))
    A.append(a)

    # melee attack (telegraphed: long windup, quick strike)
    a = Anim("attack", 1.0, S)
    if style == "rifle":  # bayonet thrust
        a.key(0.42, {"root": (0, -0.08, -0.12), "hips": (0, -30, 0), "chest": (0, -20, 0),
                     "upperarm_R": (30, 0, -20), "forearm_R": (-100, 0, 0), "weapon@aim": (28, -6, 0),
                     "thigh_L": (-25, 0, 5), "shin_L": (30, 0, 0)}, "smooth")
        a.key(0.56, {"root": (0, -0.12, 0.28), "hips": (0, -8, 0), "chest": (0, -8, 0), "spine": (18, 0, 0),
                     "upperarm_R": (-70, 0, -12), "forearm_R": (-15, 0, 0), "weapon@aim": (8, 2, 0),
                     "thigh_L": (-55, 0, 6), "shin_L": (55, 0, 0), "thigh_R": (25, 0, -6), "shin_R": (10, 0, 0)},
              "snap")
        a.key(0.75, {}, "smooth")
    elif style == "shield":  # shield bash + baton
        a.key(0.4, {"root": (0, -0.06, -0.1), "upperarm_R": (-150, 0, -30), "forearm_R": (-40, 0, 0),
                    "weapon@aim": (0, -100, 0)}, "smooth")
        a.key(0.55, {"root": (0, -0.1, 0.25), "spine": (20, 0, 0), "upperarm_R": (-60, 0, -10),
                     "forearm_R": (-10, 0, 0), "weapon@aim": (5, 40, 0), "thigh_L": (-50, 0, 6),
                     "shin_L": (50, 0, 0)}, "snap")
        a.key(0.75, {}, "smooth")
    else:  # saber diagonal slash
        a.key(0.4, {"root": (0, -0.04, -0.05), "hips": (0, -35, 0), "chest": (0, -20, 0),
                    "upperarm_R": (-150, -30, -40), "forearm_R": (-40, 0, 0), "weapon@aim": (-40, -120, 30)},
              "smooth")
        a.key(0.55, {"root": (0, -0.12, 0.2), "hips": (0, 20, 0), "chest": (0, 25, 0), "spine": (18, 0, 0),
                     "upperarm_R": (-50, 60, -40), "forearm_R": (-10, 0, 0), "weapon@aim": (70, 35, 30),
                     "thigh_L": (-50, 0, 6), "shin_L": (55, 0, 0)}, "snap")
        a.key(0.75, {}, "smooth")
    a.key(1.0, S)
    a.hit(0.53)
    A.append(a)

    # second melee (officers / variety): horizontal sweep
    a = Anim("attack2", 1.0, S)
    a.key(0.42, merge(ik_off, {"hips": (0, -45, 0), "chest": (0, -25, 0), **sweep_arm(-30),
                               "weapon@aim": (-100, 0, 90)}), "smooth")
    a.key(0.56, {"hips": (0, 25, 0), "chest": (0, 25, 0), **sweep_arm(140), "weapon@aim": (110, 5, 90),
                 "root": (0, -0.08, 0.15)}, "snap")
    a.key(0.75, {}, "smooth")
    a.key(1.0, S)
    a.hit(0.5)
    A.append(a)

    a = Anim("shoot", 1.4, S)
    if style == "rifle":
        aim_pose = {"root": (0, -0.02, 0), "hips": (0, -30, 0), "spine": (0, 0, 0), "chest": (0, -10, 0),
                    "neck": (0, 20, 0), "head": (0, 20, 0),
                    "upperarm_R": (-30, 0, -60), "forearm_R": (-100, 0, 0), "weapon@aim": (30, 0, 0),
                    "ikL": (1, 0.38, 0)}
        a.key(0.35, aim_pose, "smooth")
        a.key(0.8, aim_pose, "smooth")
        a.key(0.85, {"weapon@aim": (30, -14, 0), "root": (0, -0.02, -0.05), "chest": (-6, -10, 0)}, "snap")
        a.key(1.0, aim_pose, "smooth")
        a.key(1.4, S)
    else:
        a.key(0.4, {"upperarm_R": (-170, 0, -20), "weapon@aim": (0, -90, 0), "upperarm_L": (-80, 0, 30)}, "smooth")
        a.key(1.0, {}, "smooth")
        a.key(1.4, S)
    a.hit(0.82)
    A.append(a)

    a = Anim("hit", 0.4, S)
    a.key(0.07, {"spine": (-20, 10, 0), "chest": (-14, 0, 8), "head": (-30, 0, 0), "root": (0, -0.06, -0.08),
                 **ik_off, "upperarm_L": (20, 0, 35)}, "snap")
    a.key(0.4, S)
    A.append(a)

    a = Anim("hit2", 0.4, S)
    a.key(0.07, {"spine": (-10, -15, 0), "chest": (-10, 0, -10), "head": (-20, -20, 0), "root": (0, -0.08, -0.06),
                 **ik_off, "upperarm_L": (-20, 0, 50)}, "snap")
    a.key(0.4, S)
    A.append(a)

    lying = {"root": (0, -0.8, -0.5), "hips": (-88, 0, 0), "spine": (-5, 0, 0), "chest": (0, 0, 0),
             "neck": (0, 0, 0), "head": (15, 0, 0), **ik_off,
             "upperarm_L": (-30, 0, 70), "forearm_L": (-30, 0, 0), "upperarm_R": (-30, 0, -60),
             "forearm_R": (-20, 0, 0), "weapon@aim": (-40, 70, 0),
             "thigh_L": (-12, 0, 14), "shin_L": (20, 0, 0), "thigh_R": (-30, 0, -10), "shin_R": (55, 0, 0),
             "foot_L": (0, 0, 0), "foot_R": (0, 0, 0)}
    a = Anim("knockdown", 0.6, S)
    a.key(0.15, {"root": (0, -0.15, -0.2), "hips": (-30, 0, 0), **ik_off, "upperarm_L": (-60, 0, 60),
                 "upperarm_R": (-60, 0, -40), "thigh_L": (-40, 0, 10), "thigh_R": (-20, 0, -10)}, "out")
    a.key(0.45, lying, "in")
    a.key(0.6, {}, "smooth")
    A.append(a)

    a = Anim("down", 1.0, lying, loop=True)
    A.append(a)

    a = Anim("air", 0.6, merge(S, {"root": (0, 0, 0), "hips": (-40, 0, 0), "spine": (-20, 0, 0), "head": (-20, 0, 0),
                                   **ik_off, "upperarm_L": (-120, 0, 60), "upperarm_R": (-110, 0, -60),
                                   "forearm_L": (-20, 0, 0), "forearm_R": (-20, 0, 0),
                                   "thigh_L": (-50, 0, 15), "shin_L": (70, 0, 0), "thigh_R": (-10, 0, -15),
                                   "shin_R": (80, 0, 0)}), loop=True)
    a.overlay(lambda bone, t: (12 * math.sin(2 * math.pi * t / 0.6), 0, 0) if bone in ("thigh_L", "upperarm_R")
              else ((-12 * math.sin(2 * math.pi * t / 0.6), 0, 0) if bone in ("thigh_R", "upperarm_L") else None))
    A.append(a)

    a = Anim("getup", 0.8, lying)
    a.key(0.35, {"root": (0, -0.55, -0.1), "hips": (-20, 0, 0), "spine": (35, 0, 0), "head": (0, 0, 0),
                 **LEGS_SQUAT, "upperarm_L": (-30, 0, 30), "upperarm_R": (-30, 0, -20)}, "smooth")
    a.key(0.8, S, "smooth")
    A.append(a)

    a = Anim("death", 1.1, S)
    a.key(0.15, {"root": (0, -0.05, -0.05), "spine": (-25, 0, 0), "head": (-35, 0, 0), **ik_off,
                 "upperarm_L": (-40, 0, 50), "upperarm_R": (-50, 0, -40)}, "out")
    a.key(0.6, merge(lying, {"head": (30, 30, 0), "upperarm_L": (-90, 0, 80), "upperarm_R": (-80, 0, -80)}), "in")
    a.key(1.1, {}, "smooth")
    A.append(a)

    a = Anim("guard", 0.5, S)
    if style == "rifle":
        g = {"upperarm_R": (-40, 0, -40), "forearm_R": (-80, 0, 0), "weapon@aim": (95, -10, 0),
             "ikL": (1, 0.6, 0), "root": (0, -0.1, 0), "spine": (10, 0, 0)}
    elif style == "shield":
        g = {"upperarm_L": (-50, 0, 10), "forearm_L": (0, 0, -100), "root": (0, -0.12, 0), "spine": (14, 0, 0),
             "hips": (0, 5, 0)}
    else:
        g = {"upperarm_R": (-80, 0, -20), "forearm_R": (-60, 0, 0), "weapon@aim": (80, -30, 0),
             "root": (0, -0.1, 0), "spine": (10, 0, 0)}
    a.key(0.12, g, "out")
    a.key(0.5, g, "smooth")
    A.append(a)

    a = Anim("cheer", 1.2, S, loop=True)
    up = {"upperarm_R": (-170, 0, -15), "forearm_R": (-10, 0, 0), "weapon@aim": (0, -80, 0), **ik_off,
          "upperarm_L": (-150, 0, 35), "forearm_L": (-20, 0, 0), "spine": (-8, 0, 0), "head": (-20, 0, 0),
          "root": (0, 0.02, 0)}
    mid = merge(up, {"upperarm_R": (-150, 0, -15), "upperarm_L": (-120, 0, 35), "root": (0, -0.04, 0)})
    a.key(0.0, up).key(0.6, mid).key(1.2, up)
    A.append(a)

    # --- fear and caution (the AI's "step back" and "cower") ---------------------------------
    # stepping back with the weapon held out in front, eyes on the threat
    wary = merge(S, {"root": (0, -0.08, 0), "spine": (2, 0, 0), "chest": (-4, 0, 0), "head": (6, 0, 0)})
    if style == "rifle":
        wary.update({"upperarm_R": (-28, 0, -22), "forearm_R": (-70, 0, 0), "weapon@aim": (70, -8, 0),
                     "ikL": (1, 0.5, 0)})
    elif style == "shield":
        wary.update({"upperarm_L": (-45, 0, 12), "forearm_L": (0, 0, -98), "hips": (0, 8, 0)})
    else:
        wary.update({"upperarm_R": (-60, 0, -22), "forearm_R": (-55, 0, 0), "weapon@aim": (60, -30, 0),
                     "upperarm_L": (-30, 0, 30), "forearm_L": (-40, 0, 0)})
    a = Anim("backstep", 0.9, merge(wary, LEGS_NEUTRAL), loop=True)
    a.overlay(reverse_loco(run_overlay(0.9, amp=26, knee=40, bob=0.02, twist=4, gait="walk", duty=0.62,
                                       speed=1.6)))
    A.append(a)

    # cowering: knees bent, head pulled in, the weapon (or the free arm) raised before the face; trembling
    cower = merge(S, {"root": (0, -0.3, -0.04), "hips": (0, 0, 0), "spine": (32, 0, 0), "chest": (18, 0, 0),
                      "neck": (20, 0, 0), "head": (16, -18, 0),
                      "thigh_L": (-62, 6, 10), "shin_L": (104, 0, 0), "foot_L": (-36, 0, 0),
                      "thigh_R": (-40, -6, -10), "shin_R": (92, 0, 0), "foot_R": (-48, 0, 0)})
    if style == "rifle":
        cower.update({"upperarm_R": (-70, 0, -30), "forearm_R": (-95, 0, 0), "weapon@aim": (100, -60, 0),
                      "ikL": (1, 0.55, 0)})
    elif style == "shield":
        cower.update({"upperarm_L": (-80, 0, 6), "forearm_L": (0, 0, -105), "upperarm_R": (-20, 0, -20),
                      "forearm_R": (-110, 0, 0)})
    else:
        cower.update({"upperarm_L": (-150, 0, 40), "forearm_L": (-100, 0, 0), "upperarm_R": (-20, 0, -18),
                      "forearm_R": (-70, 0, 0), "weapon@aim": (10, -70, 0)})
    a = Anim("cower", 1.2, cower, loop=True)
    ws = periodic(1.2, 12)
    wb = periodic(1.2, 1)
    a.overlay(lambda bone, t: (1.4 * math.sin(wb * t), 0, 1.5 * math.sin(ws * t)) if bone == "chest" else
              ((0, -2 * math.sin(wb * t), 2.2 * math.sin(ws * t + 1.0)) if bone == "head" else
               ((0.003 * math.sin(ws * t), 0.005 * math.sin(wb * t), 0) if bone == "root" else None)))
    A.append(a)
    return A


# ---------------------------------------------------------------------------
# Boss animations (giant gear mace)
# ---------------------------------------------------------------------------

def boss_anims():
    A = []
    S = merge(LEGS_STANCE, {"root": (0, -0.08, 0), "hips": (0, -10, 0), "spine": (10, 0, 0), "chest": (0, -10, 0),
                            "head": (0, 15, 0), "upperarm_R": (-20, 0, -25), "forearm_R": (-50, 0, 0),
                            "weapon@aim": (28, -40, 0), "ikL": (1, 0.5, 0)})
    a = Anim("idle", 2.4, S, loop=True)
    a.overlay(breathe_overlay(2.4, amt=3, bob=0.015))
    A.append(a)
    a = Anim("run", 0.72, merge(S, LEGS_NEUTRAL, {"hips": (0, 0, 0), "spine": (14, 0, 0), "head": (-8, 0, 0),
                                                 "weapon@aim": (40, -50, 0)}), loop=True)
    a.overlay(run_overlay(0.72, amp=46, knee=90, bob=0.06, twist=6, duty=0.3, speed=4.8))
    A.append(a)

    a = Anim("attack", 1.3, S)  # wide sweep
    a.key(0.6, merge(LEGS_WIDE, {"hips": (0, -50, 0), "chest": (0, -30, 0), "ikL": (0, 0.5, 0),
                                 **sweep_arm(-40), "weapon@aim": (-110, -10, 90), "root": (0, -0.14, 0)}), "smooth")
    a.key(0.78, {"hips": (0, 35, 0), "chest": (0, 30, 0), **sweep_arm(150), "weapon@aim": (120, 5, 90)}, "snap")
    a.key(1.0, {}, "smooth")
    a.key(1.3, S)
    a.hit(0.72)
    A.append(a)

    a = Anim("attack2", 1.5, S)  # overhead slam (shockwave)
    a.key(0.7, {"root": (0, 0.0, -0.1), "spine": (-14, 0, 0), "upperarm_R": (-165, 0, -15),
                "forearm_R": (-30, 0, 0), "weapon@aim": (0, -120, 0), "ikL": (1, 0.5, 0)}, "smooth")
    a.key(0.86, {"root": (0, -0.3, 0.2), "spine": (30, 0, 0), "upperarm_R": (-60, 0, -10),
                 "forearm_R": (-10, 0, 0), "weapon@aim": (0, 45, 0), **LEGS_SQUAT}, "snap")
    a.key(1.15, {}, "smooth")
    a.key(1.5, S)
    a.hit(0.86)
    A.append(a)

    a = Anim("attack3", 1.6, S)  # spinning
    a.key(0.45, merge(LEGS_WIDE, {"hips": (0, -60, 0), **sweep_arm(20), "weapon@aim": (-60, 0, 90),
                                  "ikL": (0, 0.5, 0), "root": (0, -0.15, 0)}), "smooth")
    a.key(1.25, {"hips": (0, 660, 0), **sweep_arm(100), "weapon@aim": (100, 0, 90)}, "lin")
    a.key(1.6, merge(S, {"hips": (0, 710, 0)}))
    a.hit(0.62, 0.82, 1.02, 1.2)
    A.append(a)

    a = Anim("roar", 1.6, S)
    a.key(0.3, {"spine": (-15, 0, 0), "chest": (-10, 0, 0), "head": (-30, 0, 0), "upperarm_L": (-60, 0, 70),
                "forearm_L": (-30, 0, 0), "ikL": (0, 0.5, 0), "upperarm_R": (-100, 0, -60),
                "weapon@aim": (0, -80, 0), **LEGS_WIDE, "root": (0, -0.12, 0)}, "out")
    a.key(1.2, {}, "smooth")
    a.key(1.6, S)
    a.overlay(lambda bone, t: (0, 0, 3 * math.sin(t * 60)) if bone == "chest" and 0.3 < t < 1.2 else None)
    A.append(a)

    a = Anim("hit", 0.45, S)
    a.key(0.08, {"spine": (-10, 6, 0), "head": (-15, 0, 0), "root": (0, -0.1, -0.05)}, "snap")
    a.key(0.45, S)
    A.append(a)

    a = Anim("death", 2.2, S)
    a.key(0.3, {"root": (0, -0.1, 0), "spine": (-20, 0, 0), "head": (-40, 0, 0), "ikL": (0, 0.5, 0),
                "upperarm_L": (-60, 0, 50), "upperarm_R": (-70, 0, -50), "weapon@aim": (-40, -20, 0)}, "out")
    a.key(1.0, {"root": (0, -0.55, 0.1), "spine": (30, 0, 0), "head": (20, 0, 0), **LEGS_SQUAT,
                "thigh_L": (-90, 0, 10), "shin_L": (120, 0, 0), "thigh_R": (-80, 0, -10), "shin_R": (125, 0, 0),
                "upperarm_L": (-20, 0, 20), "upperarm_R": (-10, 0, -30), "weapon@aim": (-40, 60, 0)}, "in")
    a.key(1.7, {"root": (0, -1.05, 0.6), "hips": (88, 0, 0), "spine": (0, 0, 0), "chest": (0, 0, 0),
                "head": (-10, 40, 0), "thigh_L": (0, 0, 10), "shin_L": (10, 0, 0), "thigh_R": (0, 0, -5),
                "shin_R": (30, 0, 0), "upperarm_L": (-160, 0, 20), "upperarm_R": (-150, 0, -20),
                "forearm_L": (0, 0, 0), "forearm_R": (0, 0, 0), "weapon@aim": (-70, 85, 0),
                "foot_L": (40, 0, 0), "foot_R": (40, 0, 0)}, "in")
    a.key(2.2, {}, "smooth")
    A.append(a)
    return A


# ---------------------------------------------------------------------------
# Animated flag (pole + cloth on a bone chain)
# ---------------------------------------------------------------------------

def build_flag(tex_name):
    sk = Skeleton()
    sk.add("pole", None, (0, 0, 0))
    n = 5
    for i in range(n):
        sk.add(f"cloth_{i}", "pole" if i == 0 else f"cloth_{i - 1}", (0.06 + i * 0.32, 6.2, 0))
    g = Geo()
    g.tube((0, 0, 0), (0, 7.0, 0), 0.07, 0.05, "steel_dark", 0, "metal", sides=8)
    g.sphere((0, 7.05, 0), 0.1, "gold", 0, "metal", rings=3, segs=6)
    g.tube((0, 0, 0), (0, 0.35, 0), 0.35, 0.3, "concrete", 0, "stone", sides=8)
    W, H = 0.32 * n, 1.25
    # cloth grid: columns follow the bone chain
    for i in range(n):
        x0, x1 = 0.06 + i * 0.32, 0.06 + (i + 1) * 0.32
        u0, u1 = i / n, (i + 1) / n
        j0 = sk.idx(f"cloth_{i}")
        j1 = sk.idx(f"cloth_{min(i + 1, n - 1)}")
        for k in range(2):
            y0, y1 = 6.2 - k * H / 2, 6.2 - (k + 1) * H / 2
            v0, v1 = k / 2, (k + 1) / 2
            quad = [v3(x0, y1, 0), v3(x1, y1, 0), v3(x1, y0, 0), v3(x0, y0, 0)]
            uvs = [(u0, v1), (u1, v1), (u1, v0), (u0, v0)]
            joints = [j0, j1, j1, j0]
            for ti in ((0, 1, 2), (0, 2, 3)):
                for order in (ti, ti[::-1]):  # double sided
                    g.tri(*[quad[t] for t in order], None, [joints[t] for t in order], "flag",
                          uvs=[uvs[t] for t in order])
    a = Anim("wave", 2.0, {}, loop=True)

    def wave(bone, t):
        if bone.startswith("cloth_"):
            i = int(bone.split("_")[1])
            ph = 2 * math.pi * t / 2.0
            return (0, 14 * math.sin(ph * 2 - i * 0.9) + (6 if i == 0 else 0), 4 * math.sin(ph - i * 0.5))
        return None
    a.overlay(wave)
    return sk, g, [a]


# ---------------------------------------------------------------------------
# Tomas Varga "the Anvil": second playable character (sledgehammer)
# ---------------------------------------------------------------------------

def sledgehammer(b: Body):
    o = weapon_origin(b)
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    Z = (0, 0, 1)
    # hickory haft: knob at the end, slim neck under the head
    b.lathe(W(-0.52), Z, [(0.0, 0.0), (0.032, 0.004), (0.042, 0.022), (0.041, 0.05), (0.034, 0.1), (0.033, 0.7),
                          (0.03, 1.3), (0.032, 1.66)], "wood_dark", "weapon", sides=8, caps=False)
    wrap(b, o, -0.12, 0.12, 0.037, "leather", step=0.05, sides=8)
    wrap(b, o, 0.42, 0.66, 0.035, "leather", step=0.05, sides=8)
    collar(b, o, 1.02, 0.042, 0.08, "steel_dark", sides=8)  # overstrike collar
    # forged double-faced head: striking faces point along +-Y of the weapon (the swing direction)
    h = W(1.25)
    b.rbox(h, (0.23, 0.32, 0.27), "iron", "weapon", "metal", bevel=0.034)
    for sy in (1, -1):
        b.lathe(h + v3(0, sy * 0.14, 0), (0, sy, 0), [(0.12, 0.0), (0.145, 0.09), (0.14, 0.16), (0.122, 0.184),
                                                      (0.0, 0.19)], "iron", "weapon", "metal", sides=8,
                phase=math.pi / 8, smooth=False, caps=False, colors=["iron", "iron", "steel", "steel"])
    b.rbox(h, (0.238, 0.12, 0.278), "red", "weapon", bevel=0.032)  # painted band
    b.lathe(h + v3(0.119, 0, 0), (1, 0, 0), [(0.0, 0.0), (0.036, 0.0), (0.036, 0.007), (0.0, 0.01)], "glow_orange",
            "weapon", "glow", sides=8, caps=False)  # rebel mark (hot rivet)
    # haft end and wedge showing through the eye
    b.box(W(1.387), (0.06, 0.085, 0.01), "wood_dark", "weapon")
    b.box(W(1.391), (0.014, 0.08, 0.008), "steel", "weapon", "metal")


def build_tomas():
    S = 1.1
    sk = make_skeleton(scale=S)
    b = Body(sk, scale=S, hi=True)
    O = outfit("tomas")  # his garments' colours are outfit slots (glb.OUTFITS)
    b.torso(O("cream"), O("cream"), O("brown_dark"), width=1.37, depth=1.3, belly=0.03)  # a smith's barrel chest
    b.limbs(O("cream"), "skin", "leather", O("brown_dark"), O("brown_dark"), "black", arm_r=1.5, leg_r=1.3,
            tread_r=1.25, boot_top=0.38, worn=True, boot="laced", laces="brown_dark", rolled=O("cream"))
    ts = b.ts
    shirt_collar(b, O("cream"), open_=0.05, r=0.08)
    # blacksmith's leather apron: bib on the chest, skirt hanging from the waist to the knees
    b.panel([(1.06, -0.155, 0.155), (1.155, -0.155, 0.155), (1.25, -0.152, 0.152)], "leather", "spine", 0.006,
            0.012, nx=4)
    b.panel([(1.22, -0.152, 0.152), (1.33, -0.142, 0.142), (1.44, -0.13, 0.13)], "leather", "chest", 0.006, 0.012,
            nx=4)
    w0, d0 = ts.at(1.04)[1], ts.at(1.04)[2]
    b.sheet([(1.06, 0, 0.0, w0 + 0.012, d0 + 0.012, 28, 152), (0.8, 0, 0.0, w0 + 0.02, d0 + 0.05, 32, 148),
             (0.56, 0, 0.0, w0 + 0.02, d0 + 0.07, 36, 144)], "leather", "hips", thick=0.014, segs=6)
    for sx in (1, -1):
        p0, _ = b.on(sx * 0.125, 1.43, 1, 0.012)
        b.strap([p0, v3(sx * 0.085, 1.53, 0.03), v3(sx * 0.07, 1.545, -0.04)], 0.035, 0.008, "leather", "chest",
                outs=[(0, 0.5, 1), (0, 1, 0)])  # neck strap
        pts, outs = [], []
        for y in (1.06, 1.25, 1.42):
            p, R = b.on(sx * 0.1, y, -1, 0.006)
            pts.append(p)
            outs.append(R[:, 2])
        b.strap(pts, 0.04, 0.008, "leather", ["spine", "chest"], outs=outs[:-1])  # braces
        b.strap([pts[-1], v3(sx * 0.13, 1.52, -0.01), b.on(sx * 0.11, 1.43, 1, 0.01)[0]], 0.04, 0.008, "leather",
                "chest", outs=[(0, 1, -0.5), (0, 1, 0.5)])
    for i in range(3):  # rivets on the bib
        b.button(-0.09 + i * 0.09, 1.4, "steel", "chest", 0.007, inflate=0.02)
    b.band(1.0, 1.06, 0.03, "black", "spine")
    buckle(b, 1.03, "steel", "spine", 0.036)
    # smithing tongs and a pouch on the belt
    for dz in (-0.012, 0.012):
        b.seg((0.25, 1.03, 0.03 + dz), (0.265, 0.8, 0.045 + dz * 1.6), 0.016, 0.01, "steel_dark", "hips",
              out=(1, 0, 0), mat="metal")
    b.ball((0.251, 1.035, 0.03), (0.016, 0.02, 0.022), "steel_dark", "hips", "metal", rings=2, segs=6)
    pouch(b, -0.17, 1.0, "leather", "spine", 0.034, w=0.08, h=0.08, d=0.05, flap="brown_dark")
    armband(b, O("red"), arm_r=1.5)
    neckerchief(b, O("red"), r=1.26)
    # head: bald crown, horseshoe of hair, full beard, goggles up on the brow
    b.neck_head("skin", jaw=1.22, brows="hair", eyes="iris_brown", lips=None, neck_r=1.2, age=1,
                brow=(-0.0008, 0.0008, 1.4))
    hs = b.hs
    rings = []
    for y, inf in ((1.63, 0.002), (1.66, 0.016), (1.715, 0.02), (1.752, 0.003)):
        ring = [hs.point(math.radians(a), y, inf) for a in range(196, 345, 12)]
        ring += [v3(0.03, y, -0.03), v3(-0.03, y, -0.03)]
        rings.append(ring)
    b.loft(rings, "hair", "head")
    beard(b, "hair", y0=1.5, inflate=0.022, jut=0.026, chin=0.012)
    moustache(b, "hair", 1.45, 0.02, thick=1.15)
    ring = lambda y, inf: [hs.point(2 * math.pi * j / 14, y + 0.03 * max(0.0, math.sin(2 * math.pi * j / 14)), inf)
                           for j in range(14)]
    b.loft([ring(1.722, 0.0), ring(1.722, 0.007), ring(1.748, 0.007), ring(1.748, 0.0)], "leather", "head")
    for sx in (1, -1):
        p = v3(sx * 0.042, 1.768, hs.z(sx * 0.042, 1.768) + 0.004)
        b.lathe(p, (sx * 0.2, 0.5, 1), [(0.028, 0.0), (0.033, 0.012), (0.03, 0.026), (0.024, 0.028)], "steel_dark",
                "head", "metal", sides=8, caps=False, crease=40)
        b.lathe(p, (sx * 0.2, 0.5, 1), [(0.025, 0.022), (0.0, 0.026)], "glow_orange", "head", "glow", sides=8,
                caps=False)
    b.seg((0.018, 1.775, hs.z(0.0, 1.775) + 0.008), (-0.018, 1.775, hs.z(0.0, 1.775) + 0.008), 0.01, 0.008,
          "steel_dark", "head", mat="metal")
    sledgehammer(b)
    return sk, b.g


SHOULDER = {  # hammer resting on the right shoulder
    "upperarm_R": (-30, 0, -16), "forearm_R": (-105, 0, 0), "hand_R": (0, 0, 0),
    "weapon@aim": (-12, -150, 90), "ikL": (0, 0.5, 0),
    "upperarm_L": (6, 0, 16), "forearm_L": (-22, 0, 0),
}
TOMAS_STANCE = merge(LEGS_STANCE, SHOULDER, {
    "root": (0, -0.05, 0), "hips": (0, -12, 0), "spine": (8, -4, 0), "chest": (0, -6, 0), "neck": (0, 8, 0),
    "head": (-2, 10, 0),
})
GUARD = {  # two-handed guard, head of the hammer low in front
    "upperarm_R": (-20, 0, -14), "forearm_R": (-60, 0, 0), "weapon@aim": (25, 18, 90), "ikL": (1, 0.55, 0),
}
RAISED = {  # hammer held high overhead, both hands
    "upperarm_R": (-168, 0, -14), "forearm_R": (-25, 0, 0), "weapon@aim": (0, -118, 0), "ikL": (1, 0.55, 0),
    "spine": (-12, 0, 0), "chest": (-6, 0, 0), "root": (0, 0.0, -0.04),
}
SLAMMED = {  # hammer driven into the ground in front
    "root": (0, -0.26, 0.16), "spine": (30, 0, 0), "chest": (12, 0, 0), "upperarm_R": (-58, 0, -10),
    "forearm_R": (-8, 0, 0), "weapon@aim": (0, 52, 0), "ikL": (1, 0.55, 0), **LEGS_SQUAT,
}


def tomas_anims():
    A = []
    S = TOMAS_STANCE

    a = Anim("idle", 2.4, S, loop=True)
    a.overlay(breathe_overlay(2.4, amt=3.0, bob=0.012))
    A.append(a)

    a = Anim("run", 0.56, merge(S, LEGS_NEUTRAL, {"root": (0, -0.04, 0), "hips": (0, 0, 0), "spine": (14, 0, 0),
                                                  "chest": (2, 0, 0), "neck": (0, 0, 0), "head": (-10, 0, 0)}),
             loop=True)
    a.overlay(run_overlay(0.56, amp=56, knee=100, bob=0.06, arm=38, twist=7, lean=5, duty=0.24, speed=6.9))
    A.append(a)

    # --- light combo (5 heavy blows) -------------------------------------------------
    a = Anim("atk1", 0.62, S)  # diagonal forehand from the shoulder
    a.key(0.12, merge(LEGS_WIDE, {"hips": (0, -38, 0), "chest": (0, -25, 0), "ikL": (1, 0.55, 0),
                                  "upperarm_R": (-130, -20, -40), "forearm_R": (-45, 0, 0),
                                  "weapon@aim": (-70, -95, 90), "root": (0, -0.08, 0)}), "out")
    a.key(0.26, {"hips": (0, 28, 0), "chest": (0, 30, 0), "spine": (16, 12, 0), **sweep_arm(120, lift=-55),
                 "weapon@aim": (105, 28, 90), "root": (0, -0.14, 0.12)}, "snap")
    a.key(0.38, {**sweep_arm(135, lift=-50), "weapon@aim": (125, 32, 90)}, "out")
    a.key(0.62, S)
    a.hit(0.22)
    A.append(a)

    a = Anim("atk2", 0.6, S)  # backhand sweep
    a.key(0.1, merge(LEGS_WIDE, {"hips": (0, 32, 0), "chest": (0, 32, 0), "ikL": (1, 0.55, 0),
                                 **sweep_arm(145, bend=-50), "weapon@aim": (120, -5, -90)}), "out")
    a.key(0.26, {"hips": (0, -42, 0), "chest": (0, -35, 0), **sweep_arm(-30, bend=-5),
                 "weapon@aim": (-112, 2, -90), "root": (0, -0.1, 0.1)}, "snap")
    a.key(0.36, {**sweep_arm(-45, bend=-5), "weapon@aim": (-135, 6, -90)}, "out")
    a.key(0.6, S)
    a.hit(0.22)
    A.append(a)

    a = Anim("atk3", 0.75, S)  # overhead slam (small quake)
    a.key(0.22, merge(RAISED, {"thigh_L": (-20, 0, 6), "shin_L": (20, 0, 0)}), "out")
    a.key(0.38, SLAMMED, "snap")
    a.key(0.55, {}, "smooth")
    a.key(0.75, S)
    a.hit(0.36)
    A.append(a)

    a = Anim("atk4", 0.72, S)  # rising uppercut (launcher)
    a.key(0.16, merge(SLAMMED, {"weapon@aim": (-10, 60, 0), "hips": (0, -20, 0)}), "out")
    a.key(0.32, {"root": (0, 0.1, 0.1), "spine": (-16, 0, 0), "chest": (-8, 0, 0), "hips": (0, 10, 0),
                 "upperarm_R": (-172, 0, -10), "forearm_R": (-12, 0, 0), "weapon@aim": (0, -122, 0),
                 "ikL": (1, 0.5, 0), "thigh_L": (-40, 0, 5), "shin_L": (40, 0, 0), "thigh_R": (10, 0, -5),
                 "shin_R": (20, 0, 0), "foot_L": (0, 0, 0), "foot_R": (-10, 0, 0)}, "snap")
    a.key(0.5, {}, "smooth")
    a.key(0.72, S)
    a.hit(0.3)
    A.append(a)

    a = Anim("atk5", 0.95, S)  # two heavy spins, ends facing forward with the hammer back on the shoulder
    a.key(0.1, merge(LEGS_WIDE, {"hips": (0, -45, 0), "chest": (0, -20, 0), "ikL": (1, 0.45, 0),
                                 **sweep_arm(20, lift=-72), "weapon@aim": (-60, 8, 90), "root": (0, -0.14, 0)}),
          "out")
    a.key(0.66, {"hips": (0, 500, 0), "chest": (0, 10, 0), **sweep_arm(110, lift=-72), "weapon@aim": (100, 8, 90),
                 "root": (0, -0.14, 0)}, "lin")
    a.key(0.95, merge(S, {"hips": (0, 708, 0)}))
    a.hit(0.32, 0.58)
    A.append(a)

    # Home Run: a long coiled backswing with the hammer high over the right shoulder, then a
    # golfer's downswing that skims the ground in front, carries on round a full turn and finishes
    # high over the left shoulder, rear heel up.
    a = Anim("atk6", 1.3, S)
    a.key(0.0, {"weapon@aim": (-12, -150, 90)})
    top = {"root": (0, -0.1, -0.05), "hips": (0, -58, 0), "spine": (6, -18, 0), "chest": (-4, -22, 0),
           "neck": (0, 34, 0), "head": (-12, 40, 0), "upperarm_R": (-128, 0, -52), "forearm_R": (-88, 0, 0),
           "weapon@aim": (-86, -36, 0), "ikL": (1, 0.42, 0),
           "thigh_L": (-26, 14, 16), "shin_L": (36, 0, 0), "foot_L": (-10, -14, 0),
           "thigh_R": (16, -4, -14), "shin_R": (30, 0, 0), "foot_R": (-46, 6, 0)}
    a.key(0.3, top, "out")
    a.key(0.4, {"hips": (0, -64, 0), "chest": (-4, -26, 0), "weapon@aim": (-90, -40, 0)}, "smooth")
    low = {"root": (0, -0.16, 0.1), "hips": (0, 8, 0), "spine": (24, 4, 0), "chest": (6, 4, 0), "neck": (0, 0, 0),
           "head": (-22, 0, 0), "upperarm_R": (-58, 0, -12), "forearm_R": (-8, 0, 0), "weapon@aim": (4, 28, 0),
           **LEGS_WIDE}
    a.key(0.533, low, "in")
    a.key(0.8, {"root": (0, -0.16, 0.08), "hips": (0, 8 + 280, 0), "spine": (16, 0, 0), "chest": (2, 0, 0),
                "head": (-14, 0, 0), "upperarm_R": (-82, 0, -14), "weapon@aim": (2, 4, 0)}, "lin")
    fin = {"root": (0, -0.04, 0.06), "hips": (0, 395, 0), "spine": (-8, 14, 0), "chest": (-8, 18, 0),
           "neck": (0, -10, 0), "head": (-8, -20, 0), "upperarm_R": (-152, 30, -24), "forearm_R": (-58, 0, 0),
           "weapon@aim": (62, -128, 0), "ikL": (1, 0.42, 0),
           "thigh_L": (-6, 10, 10), "shin_L": (10, 0, 0), "foot_L": (-4, -8, 0),
           "thigh_R": (14, -20, -8), "shin_R": (54, 0, 0), "foot_R": (-10, 10, 0)}
    a.key(0.967, fin, "out")
    a.key(1.07, {"hips": (0, 392, 0)}, "smooth")
    a.key(1.3, merge(S, {"hips": (0, 348, 0), "weapon@aim": (-12, 210, 90)}))
    a.hit(0.54, 0.72)
    A.append(a)

    # --- charge attacks ------------------------------------------------------------------
    a = Anim("charge1", 0.9, S)  # anvil launcher
    a.key(0.2, merge(SLAMMED, {"weapon@aim": (0, 62, 0), "root": (0, -0.3, 0)}), "out")
    a.key(0.38, {"root": (0, 0.18, 0.12), "spine": (-20, 0, 0), "chest": (-10, 0, 0),
                 "upperarm_R": (-176, 0, -10), "forearm_R": (-8, 0, 0), "weapon@aim": (0, -126, 0),
                 "ikL": (1, 0.5, 0), "thigh_L": (-40, 0, 5), "shin_L": (40, 0, 0), "thigh_R": (10, 0, -5),
                 "shin_R": (20, 0, 0), "foot_L": (0, 0, 0), "foot_R": (-10, 0, 0)}, "snap")
    a.key(0.6, {}, "smooth")
    a.key(0.9, S)
    a.hit(0.36)
    A.append(a)

    a = Anim("charge2", 1.25, S)  # hammer storm: three advancing pounds
    a.key(0.12, merge(RAISED, LEGS_WIDE), "out")
    hits = []
    t = 0.12
    for i in range(3):
        a.key(t + 0.14, merge(SLAMMED, {"hips": (0, (-1) ** i * 18, 0)}), "snap")
        hits.append(t + 0.13)
        a.key(t + 0.32, merge(RAISED, LEGS_WIDE, {"hips": (0, 0, 0)}), "out")
        t += 0.32
    a.key(1.25, S)
    a.hit(*hits)
    A.append(a)

    a = Anim("charge3", 1.15, S)  # earthquake: leap and slam
    a.key(0.18, merge(GUARD, LEGS_SQUAT, {"root": (0, -0.3, 0), "spine": (24, 0, 0)}), "out")
    a.key(0.42, merge(RAISED, {"root": (0, 0.75, 0.25), "thigh_L": (-70, 0, 10), "shin_L": (100, 0, 0),
                               "thigh_R": (-30, 0, -10), "shin_R": (90, 0, 0)}), "out")
    a.key(0.6, merge(SLAMMED, {"root": (0, -0.32, 0.45), "spine": (38, 0, 0)}), "in")
    a.key(0.85, {}, "smooth")
    a.key(1.15, S)
    a.hit(0.6)
    A.append(a)

    a = Anim("charge4", 1.4, S)  # cyclone: hammer at arm's length, 3 spins
    a.key(0.12, merge(LEGS_WIDE, {"root": (0, -0.16, 0), "hips": (0, -40, 0), **sweep_arm(30, lift=-74),
                                  "weapon@aim": (-50, 4, 90), "ikL": (1, 0.4, 0)}), "out")
    a.key(1.15, {"hips": (0, 1040, 0), **sweep_arm(100, lift=-74), "weapon@aim": (95, 4, 90)}, "lin")
    a.key(1.4, merge(S, {"hips": (0, 1062, 0)}))
    a.hit(*[0.22 + 0.15 * i for i in range(6)])
    A.append(a)

    a = Anim("charge5", 1.35, S)  # forge breaker: long wind-up, huge eruption
    a.key(0.3, merge(RAISED, LEGS_WIDE, {"spine": (-20, 0, 0), "chest": (-10, 0, 0), "head": (-20, 0, 0),
                                         "root": (0, -0.05, -0.08)}), "out")
    a.key(0.66, merge(RAISED, LEGS_WIDE, {"spine": (-24, 0, 0), "chest": (-12, 0, 0), "head": (-24, 0, 0),
                                          "upperarm_R": (-176, 0, -12), "weapon@aim": (0, -135, 0)}), "smooth")
    a.key(0.8, merge(SLAMMED, {"root": (0, -0.34, 0.3), "spine": (40, 0, 0)}), "snap")
    a.key(1.05, {}, "smooth")
    a.key(1.35, S)
    a.hit(0.8)
    A.append(a)

    # Anvil Drop: the hammer slides off the shoulder to hang low behind him, he heaves it up over
    # his back as he springs high into the air, hangs at the top with it cocked behind his head, then
    # drops and drives it into the ground with both hands: a quake, then an aftershock.
    a = Anim("charge6", 1.7, S)
    a.key(0.0, {"weapon@aim": (-12, 210, 90)})
    a.key(0.267, {"root": (0, -0.34, -0.06), **LEGS_SQUAT, "hips": (0, -6, 0), "spine": (40, 0, 0), "chest": (10, 0, 0),
                  "neck": (0, 0, 0), "head": (-32, 0, 0), "upperarm_R": (38, 0, -16), "forearm_R": (-10, 0, 0),
                  "weapon@aim": (0, 162, 0), "ikL": (1, 0.45, 0)}, "out")
    a.key(0.433, {"root": (0, 0.72, 0.16), "hips": (-4, -6, 0), "spine": (-2, 0, 0), "chest": (-4, 0, 0),
                  "head": (-10, 0, 0), "upperarm_R": (-150, 0, -12), "forearm_R": (-32, 0, 0),
                  "weapon@aim": (0, 222, 0), "thigh_L": (-12, 0, 6), "shin_L": (24, 0, 0), "foot_L": (24, 0, 0),
                  "thigh_R": (18, 0, -6), "shin_R": (34, 0, 0), "foot_R": (30, 0, 0)}, "out")
    a.key(0.633, {"root": (0, 1.42, 0.3), "hips": (-12, -6, 0), "spine": (-20, 0, 0), "chest": (-10, 0, 0),
                  "neck": (4, 0, 0), "head": (12, 0, 0), "upperarm_R": (-174, 0, -10), "forearm_R": (-58, 0, 0),
                  "weapon@aim": (0, 238, 0), "thigh_L": (-72, 0, 10), "shin_L": (112, 0, 0), "foot_L": (10, 0, 0),
                  "thigh_R": (-40, 0, -10), "shin_R": (108, 0, 0), "foot_R": (10, 0, 0)}, "out")
    a.key(0.767, {"root": (0, 1.5, 0.34), "hips": (-16, -6, 0), "spine": (-24, 0, 0), "weapon@aim": (0, 234, 0)},
          "smooth")
    a.key(0.9, merge(SLAMMED, {"root": (0, -0.36, 0.46), "hips": (4, -6, 0), "spine": (32, 0, 0), "chest": (12, 0, 0),
                               "neck": (0, 0, 0), "head": (-28, 0, 0), "upperarm_R": (-70, 0, -10),
                               "weapon@aim": (0, 378, 0),
                               "thigh_L": (-74, 0, 14), "shin_L": (100, 0, 0), "foot_L": (-26, 0, 0),
                               "thigh_R": (-6, 0, -16), "shin_R": (92, 0, 0), "foot_R": (-60, 0, 0)}), "in")
    a.key(1.17, {"root": (0, -0.38, 0.44), "spine": (35, 0, 0)}, "smooth")
    a.key(1.42, {"root": (0, -0.14, 0.2), "hips": (0, -10, 0), "spine": (16, -2, 0), "chest": (2, -4, 0),
                 "head": (-6, 6, 0), "upperarm_R": (-90, 0, -16), "forearm_R": (-70, 0, 0),
                 "weapon@aim": (-8, 300, 50), **LEGS_WIDE}, "smooth")
    a.key(1.7, merge(S, {"weapon@aim": (-12, 210, 90)}))
    a.hit(0.9, 1.04)
    A.append(a)

    # --- musou: "Iron Tempest" ------------------------------------------------------------------
    a = Anim("musou", 2.9, S)
    a.key(0.15, merge(RAISED, LEGS_WIDE, {"head": (-25, 0, 0), "upperarm_L": (-140, 0, 40), "ikL": (0, 0.5, 0)}),
          "out")
    a.key(0.5, {}, "smooth")
    t = 0.5
    for i, yaw in enumerate((-40, 40, 0)):  # three slams: right, left, centre
        a.key(t + 0.08, merge(RAISED, LEGS_WIDE, {"hips": (0, yaw, 0), "ikL": (1, 0.55, 0)}), "out")
        a.key(t + 0.2, merge(SLAMMED, {"hips": (0, yaw, 0)}), "snap")
        t += 0.34
    a.key(1.6, merge(LEGS_WIDE, {"root": (0, -0.16, 0), "hips": (0, -40, 0), **sweep_arm(30, lift=-74),
                                 "weapon@aim": (-50, 4, 90), "ikL": (1, 0.4, 0)}), "out")
    a.key(2.1, {"hips": (0, 680, 0), **sweep_arm(100, lift=-74), "weapon@aim": (95, 4, 90)}, "lin")
    a.key(2.3, merge(RAISED, {"hips": (0, 720, 0), "root": (0, 0.9, 0.2), "thigh_L": (-70, 0, 10),
                              "shin_L": (100, 0, 0), "thigh_R": (-30, 0, -10), "shin_R": (90, 0, 0)}), "out")
    a.key(2.45, merge(SLAMMED, {"hips": (0, 720, 0), "root": (0, -0.35, 0.4), "spine": (40, 0, 0)}), "in")
    a.key(2.65, {}, "smooth")
    a.key(2.9, merge(S, {"hips": (0, 708, 0)}))
    a.hit(0.69, 1.03, 1.37, 1.72, 1.86, 2.0, 2.45)
    A.append(a)

    # --- movement & reactions --------------------------------------------------------------------
    a = Anim("dodge", 0.5, S)  # shoulder dive
    a.key(0.1, merge(GUARD, {"root": (0, -0.36, 0), "spine": (48, 0, 0), "chest": (12, 0, 0), "head": (-30, 0, 0),
                             "thigh_L": (-75, 0, 8), "shin_L": (110, 0, 0), "foot_L": (-30, 0, 0),
                             "thigh_R": (20, 0, -8), "shin_R": (90, 0, 0), "foot_R": (-20, 0, 0)}), "out")
    a.key(0.34, {}, "smooth")
    a.key(0.5, S)
    A.append(a)

    a = Anim("hit", 0.4, S)
    a.key(0.07, {"spine": (-14, 6, 0), "chest": (-10, 0, 6), "head": (-22, 0, 0), "root": (0, -0.08, -0.06)}, "snap")
    a.key(0.4, S)
    A.append(a)

    # guard: the haft raised level in front of the chest in both fists, feet planted wide (held loop)
    G = merge(S, LEGS_WIDE, {"root": (0, -0.12, 0), "hips": (0, -10, 0), "spine": (12, -2, 0), "chest": (4, -4, 0),
                             "neck": (0, 6, 0), "head": (-10, 8, 0), "upperarm_R": (-40, 0, -30),
                             "forearm_R": (-96, 0, 0), "weapon@aim": (88, -8, 90), "ikL": (1, 0.68, 0)})
    a = Anim("guard", 1.0, G, loop=True)
    a.overlay(breathe_overlay(1.0, amt=1.8, bob=0.007))
    A.append(a)

    # guard_hit: the blow drives the haft back against his chest and his boots skid back
    a = Anim("guard_hit", 0.35, G)
    a.key(0.06, {"root": (0, -0.17, -0.12), "spine": (-2, 2, 0), "chest": (-8, -2, 0), "head": (-20, 6, 0),
                 "upperarm_R": (-24, 0, -32), "forearm_R": (-110, 0, 0), "weapon@aim": (84, -12, 90)}, "snap")
    a.key(0.16, {"root": (0, -0.15, -0.1), "spine": (6, -2, 0), "chest": (0, -4, 0)}, "out")
    a.key(0.35, G, "smooth")
    A.append(a)

    a = Anim("knockdown", 0.65, S)
    a.key(0.15, {"root": (0, -0.2, -0.2), "hips": (-30, 0, 0), "spine": (-10, 0, 0), "upperarm_L": (-60, 0, 60),
                 "upperarm_R": (-60, 0, -40), "thigh_L": (-40, 0, 10), "thigh_R": (-20, 0, -10),
                 "head": (20, 0, 0)}, "out")
    a.key(0.48, {"root": (0, -0.8, -0.55), "hips": (-88, 0, 0), "spine": (-5, 0, 0), "chest": (0, 0, 0),
                 "head": (15, 0, 0), "upperarm_L": (-20, 0, 70), "forearm_L": (-30, 0, 0),
                 "upperarm_R": (-20, 0, -40), "forearm_R": (-20, 0, 0), "weapon@aim": (-30, 70, 0),
                 "thigh_L": (-10, 0, 15), "shin_L": (20, 0, 0), "thigh_R": (-30, 0, -10),
                 "shin_R": (50, 0, 0), "foot_L": (0, 0, 0), "foot_R": (0, 0, 0)}, "in")
    a.key(0.65, {}, "smooth")
    A.append(a)

    a = Anim("getup", 0.75, S)
    A.append(a)

    a = Anim("death", 1.6, S)
    a.key(0.2, {"root": (0, -0.1, -0.1), "spine": (-20, 0, 0), "head": (-30, 0, 0), "upperarm_L": (-30, 0, 40),
                "upperarm_R": (-40, 0, -30)}, "out")
    a.key(0.6, {"root": (0, -0.5, 0.0), "hips": (10, 0, 0), "spine": (30, 0, 0), "head": (20, 0, 0),
                "thigh_L": (-80, 0, 10), "shin_L": (110, 0, 0), "thigh_R": (-70, 0, -10), "shin_R": (120, 0, 0),
                "foot_L": (-30, 0, 0), "foot_R": (-50, 0, 0), "upperarm_R": (10, 0, -20),
                "weapon@aim": (-30, 50, 0)}, "in")
    a.key(1.1, {"root": (0, -0.85, 0.45), "hips": (88, 0, 0), "spine": (0, 0, 0), "chest": (0, 0, 0),
                "head": (-10, 40, 0), "thigh_L": (0, 0, 10), "shin_L": (10, 0, 0), "thigh_R": (0, 0, -5),
                "shin_R": (30, 0, 0), "upperarm_L": (-150, 0, 20), "upperarm_R": (-160, 0, -20),
                "forearm_L": (0, 0, 0), "forearm_R": (0, 0, 0), "weapon@aim": (-60, 85, 0),
                "foot_L": (40, 0, 0), "foot_R": (40, 0, 0)}, "in")
    a.key(1.6, {}, "smooth")
    A.append(a)

    a = Anim("victory", 2.0, S, loop=True)
    pose = merge(RAISED, LEGS_NEUTRAL, {"hips": (0, 0, 0), "head": (-14, 0, 0), "thigh_L": (-6, 0, 10),
                                        "thigh_R": (4, 0, -10)})
    a.key(0.0, pose).key(2.0, pose)
    a.overlay(breathe_overlay(2.0, amt=3))
    A.append(a)

    # sub-weapon throw: overhand with the left hand, the hammer stays on the right shoulder
    a = Anim("throw", 0.62, S)
    a.key(0.16, {"upperarm_L": (-150, 30, 40), "forearm_L": (-110, 0, 0), "hips": (0, 22, 0), "spine": (-2, 2, 0),
                 "chest": (-6, -2, 0), "neck": (0, -4, 0), "head": (-6, -10, 0), "root": (0, -0.08, -0.04),
                 "thigh_L": (-20, 8, 6), "shin_L": (22, 0, 0)}, "out")
    a.key(0.28, merge(LEGS_WIDE, {"upperarm_L": (-112, -10, 14), "forearm_L": (-16, 0, 0), "hips": (0, -24, 0),
                                  "spine": (16, -4, 0), "chest": (4, -6, 0), "neck": (0, 12, 0), "head": (-8, 16, 0),
                                  "root": (0, -0.12, 0.08)}), "snap")
    a.key(0.38, {"upperarm_L": (-40, -20, 10), "forearm_L": (-20, 0, 0)}, "out")
    a.key(0.62, S)
    a.hit(0.28)
    A.append(a)
    fix_getup(A)
    return A


# ---------------------------------------------------------------------------
# New Directorate troops: flamethrower and sniper; prisoners for the convoy
# ---------------------------------------------------------------------------

def flame_wand(b: Body):
    """Flame projector: fuel pipe with a heat shroud, pistol grip, igniter cartridge, valve wheel and nozzle."""
    o = weapon_origin(b)
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    Z = (0, 0, 1)
    # rear valve body with the hose coupling, the pipe and the right-hand grip housing
    b.lathe(W(-0.2), Z, [(0.0, 0.0), (0.033, 0.008), (0.034, 0.08), (0.026, 0.09)], "gunmetal",
            "weapon", "metal", sides=8, caps=False, crease=40)
    b.lathe(W(-0.11), Z, [(0.022, 0.0), (0.022, 0.75), (0.02, 0.8)], "steel_dark", "weapon", "metal", sides=7,
            caps=False)
    b.rbox(W(0.0, 0, -0.03), (0.05, 0.075, 0.17), "gunmetal", "weapon", "metal", bevel=0.0, taper=(0.9, 0.9))
    b.strap([W(0.1, 0, -0.06), W(0.08, 0, -0.1), W(0.02, 0, -0.088)], 0.008, 0.005, "gunmetal", "weapon",
            outs=[(0, -1, 0)] * 2, mat="metal")  # trigger guard
    # yellow igniter cartridge under the pipe, held by two clamps
    b.lathe(W(0.12, 0, -0.06), Z, [(0.0, 0.0), (0.034, 0.012), (0.036, 0.2), (0.03, 0.225), (0.0, 0.23)],
            "yellow", "weapon", sides=7, caps=False)
    for z in (0.17, 0.3):
        b.rbox(W(z, 0, -0.03), (0.08, 0.07, 0.016), "steel_dark", "weapon", "metal", bevel=0.0)
    # valve wheel on top
    b.lathe(W(0.1, 0, 0.022), (0, 1, 0), [(0.006, 0.0), (0.006, 0.02), (0.034, 0.024), (0.0, 0.034)], "red",
            "weapon", "metal", sides=8, caps=False, crease=40)
    # front heat shroud (the left hand grips the bare pipe in front of the cartridge)
    b.lathe(W(0.46), Z, [(0.024, 0.0), (0.034, 0.01), (0.034, 0.2), (0.026, 0.215)], "gunmetal", "weapon", "metal",
            sides=8, caps=False, crease=40)
    b.lathe(W(0.545), Z, [(0.035, 0.0), (0.037, 0.004), (0.037, 0.024), (0.035, 0.028)], "steel_dark", "weapon",
            "metal", sides=8, caps=False, crease=40)
    # flared nozzle and the pilot flame
    b.lathe(W(0.66), Z, [(0.024, 0.0), (0.03, 0.03), (0.04, 0.11), (0.05, 0.15), (0.044, 0.155)], "black",
            "weapon", "metal", sides=8, caps=False, crease=40)
    b.lathe(W(0.78), Z, [(0.0, 0.0), (0.04, 0.02), (0.0, 0.028)], "glow_orange", "weapon", "glow", sides=8,
            caps=False)
    b.lathe(W(0.74, 0, -0.046), Z, [(0.0, 0.0), (0.012, 0.002), (0.012, 0.07), (0.0, 0.072)], "steel_dark",
            "weapon", "metal", sides=5, caps=False)
    b.lathe(W(0.81, 0, -0.046), Z, [(0.0, 0.0), (0.016, 0.01), (0.0, 0.05)], "glow_orange", "weapon", "glow",
            sides=6, caps=False)


HOOD = [  # asbestos hood: wraps the skull and falls onto the shoulders at the back
    (1.44, 0.13, 0.115, 0.135, -0.02, 2.4, 2.2),
    (1.5, 0.095, 0.085, 0.1, -0.012, 2.4, 2.0),
    (1.56, 0.088, 0.08, 0.094, 0.0, 2.2, 2.0),
    (1.62, 0.088, 0.09, 0.094, 0.012, 2.4, 2.0),
]


def build_flamer():
    sk = make_skeleton()
    b = Body(sk)
    b.torso("asbestos", "asbestos", "asbestos_dark", width=1.12, depth=1.12)
    b.limbs("asbestos", "asbestos", "black", "asbestos_dark", "asbestos_dark", "black", arm_r=1.15, leg_r=1.15,
            boot_top=0.44, cuff="black")
    ts = b.ts
    tunic_skirt(b, "asbestos", length=0.7, w=1.1, d=1.12, flare=0.006)
    b.band(1.0, 1.06, 0.016, "black", "spine")
    buckle(b, 1.03, "steel", "spine", 0.02, w=0.056, h=0.048)
    # heavy chest plate with a hazard mark
    b.panel([(1.27, -0.1, 0.1), (1.36, -0.105, 0.105), (1.44, -0.095, 0.095)], "black", "chest", 0.004, 0.016,
            nx=3, mat="metal")
    p, R = b.on(0.0, 1.355, 1, 0.022)
    tri = [R @ v3(0.0, 0.034, 0), R @ v3(0.034, -0.024, 0), R @ v3(-0.034, -0.024, 0)]
    b.loft([[p + t for t in tri], [p + t + R[:, 2] * 0.004 for t in tri]], "yellow", "chest", smooth=False,
           cap0=True, cap1=True)
    b.box(p + R @ v3(0, 0.0, 0.005), (0.008, 0.026, 0.004), "black", "chest", rot=R)
    y_straps(b, "black", inflate=0.008, back=False)
    # back pack: two big fuel tanks standing proud of the back, a pressure cylinder between them, a
    # frame and a fat armoured hose looping round the hip to the wand
    TZ = -0.258
    for sx in (1, -1):
        base = v3(0.112 * sx, 0.96, TZ)
        b.lathe(base, (0, 1, 0), [(0.0, 0.0), (0.07, 0.012), (0.097, 0.056), (0.099, 0.2), (0.099, 0.26),
                                 (0.099, 0.52), (0.072, 0.566), (0.0, 0.58)], "barrel_red", "chest", "metal", sides=12,
                caps=False, colors=["barrel_red"] * 3 + ["yellow"] + ["barrel_red"] * 3)
        b.lathe(base + v3(0, 0.57, 0), (0, 1, 0), [(0.015, 0.0), (0.015, 0.04), (0.032, 0.046), (0.0, 0.056)],
                "steel", "chest", "metal", sides=6, caps=False)
    b.lathe(v3(0, 1.06, TZ - 0.088), (0, 1, 0), [(0.0, 0.0), (0.04, 0.012), (0.047, 0.04), (0.047, 0.32),
                                                 (0.028, 0.35), (0.013, 0.39), (0.0, 0.392)], "grey", "chest", "metal",
            sides=8, caps=False)
    for y in (1.04, 1.44):  # frame bands around the tanks
        b.rbox((0, y, TZ), (0.446, 0.03, 0.214), "black", "chest", bevel=0.004)
    b.rbox((0, 1.24, TZ + 0.104), (0.3, 0.5, 0.026), "black", "chest", bevel=0.008)  # back plate of the frame
    hose = [v3(-0.112, 0.97, TZ), v3(-0.16, 0.905, TZ + 0.01), v3(-0.25, 0.89, -0.14), v3(-0.27, 0.93, -0.02),
            v3(-0.245, 0.99, 0.075)]
    b.tube_path(hose, [0.026] * len(hose), "black", "chest", sides=8)
    for t in (0.3, 0.5, 0.7):  # armoured rings along the hose
        k = t * (len(hose) - 1)
        i = int(k)
        q = hose[i] + (hose[i + 1] - hose[i]) * (k - i)
        d = normalize(hose[i + 1] - hose[i])
        b.lathe(q - d * 0.012, d, [(0.03, 0.0), (0.031, 0.006), (0.031, 0.018), (0.03, 0.024)], "steel_dark",
                "chest", "metal", sides=8, caps=False)
    for i in (0, -1):  # crimped hose fittings
        d = normalize(hose[i + 1] - hose[i] if i == 0 else hose[i] - hose[i - 1])
        b.lathe(hose[i] + d * (0.01 if i == 0 else -0.04), d, [(0.032, 0.0), (0.032, 0.034)], "steel", "chest",
                "metal", sides=8, caps=False)
    # pressure gauge on top of the cylinder: bezel, white dial and needle
    gax = normalize(v3(0, 0.45, -1))
    gc = v3(0, 1.42, TZ - 0.135)
    b.revolve(gc, gax, [(0.0, -0.01), (0.036, -0.008), (0.038, 0.014), (0.031, 0.018)], "steel", "chest", "metal",
              segs=10)
    b.revolve(gc + gax * 0.015, gax, [(0.031, 0.0), (0.0, 0.0015)], "white", "chest", segs=10)
    G = axis_frame(gax, (0, 1, 0))
    b.box(gc + gax * 0.018 + G @ v3(0.007, 0.007, 0), (0.0035, 0.022, 0.002), "black", "chest", rot=G @ rot_z(-0.8))
    armband(b, "red", arm_r=1.15)
    # rubber mask under an asbestos hood, big round goggles and a filter
    b.neck_head("rubber", face=False, ears=False, segs=14, neck_r=1.1, top=1.772)
    hood = Shape(HOOD + [r for r in b.hs.rows if r[0] > 1.62])
    b.hair_cap("asbestos_dark", front=1.758, side=1.5, back=1.445, thick=0.022, puff=0.022, rows=7, segs=16,
               shape=hood, tuck=False)
    # the hood's fireproof cape spreading over the shoulders
    b.neck_loft([(1.43, 0.0, 0.034), (1.47, 0.12, 0.04), (1.51, 0.42, 0.034), (1.54, 0.72, 0.02),
                 (1.555, 0.86, 0.008)], 0.082, "asbestos_dark", "chest", inflate=0.012)
    for sx in (1, -1):
        b.eyepiece(sx * 0.044, 1.703, "steel_dark", "glow_orange", r=0.036, depth=0.03)
    hs = b.hs
    ax = normalize(v3(0, -0.3, 1))
    base = v3(0, 1.625, hs.z(0, 1.625) - 0.008)
    b.revolve(base, ax, [(0.042, -0.004), (0.05, 0.018), (0.046, 0.042)], "rubber", "head", segs=14)
    c = base + ax * 0.038
    b.revolve(c, ax, [(0.044, 0.0), (0.052, 0.006), (0.052, 0.05), (0.046, 0.056), (0.026, 0.06), (0.0, 0.061)],
              "filter", "head", "metal", segs=14,
              colors=["steel_dark", "filter", "steel_dark", "steel_dark", "black"])
    flame_wand(b)
    return sk, b.g


def flamer_anims():
    A = [a for a in soldier_anims("rifle") if a.name != "shoot"]
    S = soldier_stance("rifle")
    aim = {"root": (0, -0.06, 0), "hips": (0, -25, 0), "spine": (6, 0, 0), "chest": (0, -10, 0),
           "neck": (0, 18, 0), "head": (0, 18, 0), "upperarm_R": (-20, 0, -45), "forearm_R": (-95, 0, 0),
           "weapon@aim": (25, 4, 0), "ikL": (1, 0.38, 0), **LEGS_WIDE}
    a = Anim("flame", 2.4, S)  # wind-up, then a sweeping 1.6 s spray
    a.key(0.45, aim, "smooth")
    a.key(1.25, merge(aim, {"hips": (0, -45, 0), "weapon@aim": (40, 6, 0)}), "smooth")
    a.key(2.05, merge(aim, {"hips": (0, -5, 0), "weapon@aim": (10, 6, 0)}), "smooth")
    a.key(2.4, S)
    A.append(a)
    return A


def sniper_rifle(b: Body):
    """Scoped bolt-action marksman rifle: heavy barrel with a muzzle brake, cheek riser and folded bipod."""
    o = weapon_origin(b)
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    Z = (0, 0, 1)
    X, Y = (1, 0, 0), (0, 1, 0)
    stock(b, o, [  # z, width, bottom, top: butt, a raised cheek piece, the wrist, the fore-end
        (-0.42, 0.049, -0.138, 0.028), (-0.35, 0.053, -0.128, 0.048), (-0.27, 0.054, -0.11, 0.052),
        (-0.19, 0.049, -0.088, 0.044), (-0.11, 0.042, -0.066, 0.033), (-0.03, 0.04, -0.054, 0.019),
        (0.02, 0.048, -0.05, 0.028), (0.22, 0.054, -0.05, 0.032), (0.5, 0.042, -0.034, 0.028)],
          "wood_dark", butt="black", butt_t=0.024)
    # receiver, bolt and magazine
    b.lathe(W(-0.07, 0, 0.035), Z, [(0.0, -0.004), (0.014, 0.0), (0.016, 0.01), (0.016, 0.27)], "gunmetal", "weapon",
            "metal", sides=10, caps=True, crease=60)
    b.tube(W(0.0, -0.012, 0.04), W(0.01, -0.05, 0.022), 0.0045, 0.0045, "steel", "weapon", "metal", sides=6)
    b.ball(W(0.01, -0.054, 0.02), 0.012, "steel", "weapon", "metal", rings=4, segs=8)
    b.rbox(W(0.09, 0, -0.06), (0.034, 0.05, 0.075), "gunmetal", "weapon", "metal", bevel=0.006, taper=(1.0, 0.9))
    b.strap([W(0.03, 0, -0.044), W(0.0, 0, -0.08), W(-0.05, 0, -0.056)], 0.008, 0.004, "gunmetal", "weapon",
            outs=[(0, -1, 0)] * 2, mat="metal")
    # heavy free-floating barrel and muzzle brake
    b.lathe(W(0.2, 0, 0.035), Z, [(0.014, 0.0), (0.0125, 0.3), (0.011, 0.8)], "gunmetal", "weapon", "metal",
            sides=10, caps=False)
    b.lathe(W(0.99, 0, 0.035), Z, [(0.0, 0.0), (0.019, 0.004), (0.019, 0.04), (0.016, 0.045), (0.019, 0.05),
                                   (0.019, 0.1), (0.008, 0.104)], "black", "weapon", "metal", sides=10, caps=False,
            crease=40, colors=["black", "black", "gunmetal", "gunmetal", "black", "black"])
    # telescopic sight on two rings
    sc = W(-0.08, 0, 0.1)
    b.lathe(sc, Z, [(0.0, -0.002), (0.022, 0.0), (0.024, 0.05), (0.016, 0.08), (0.016, 0.26), (0.027, 0.32),
                    (0.027, 0.38), (0.022, 0.385)], "black", "weapon", "metal", sides=12, caps=False, crease=40)
    b.lathe(sc + v3(0, 0, 0.383), Z, [(0.022, 0.0), (0.0, 0.004)], "glow_red", "weapon", "glow", sides=12, caps=False)
    b.lathe(sc + v3(0, 0.014, 0.17), (0, 1, 0), [(0.012, 0.0), (0.012, 0.022), (0.0, 0.024)], "black", "weapon",
            "metal", sides=8, caps=False)  # elevation turret
    b.lathe(sc + v3(-0.014, 0, 0.17), (-1, 0, 0), [(0.011, 0.0), (0.011, 0.018), (0.0, 0.02)], "black", "weapon",
            "metal", sides=8, caps=False)  # windage turret
    for z in (0.02, 0.16):
        b.rbox(W(z, 0, 0.068), (0.036, 0.05, 0.018), "gunmetal", "weapon", "metal", bevel=0.005)
    # folded bipod under the fore-end and the sling
    for sx in (1, -1):
        b.tube(W(0.46, sx * 0.012, -0.034), W(0.76, sx * 0.014, -0.03), 0.006, 0.006, "steel_dark", "weapon",
               "metal", sides=6)
    b.rbox(W(0.46, 0, -0.03), (0.04, 0.02, 0.03), "steel_dark", "weapon", "metal", bevel=0.005)
    b.strap([W(0.42, 0, -0.03), W(0.1, 0, -0.11), W(-0.3, 0, -0.118)], 0.024, 0.005, "camo_dark", "weapon",
            outs=[(0, -1, 0)] * 2)


def build_sniper():
    sk = make_skeleton()
    b = Body(sk)
    b.torso("camo", "camo", "camo_dark")
    b.limbs("camo", "camo", "black", "camo_dark", "camo_dark", "black", boot_top=0.42, laces="black")
    # long ghillie smock, belt, bandolier and pouches
    tunic_skirt(b, "camo_dark", length=0.46, w=1.02, d=1.0, flare=0.012)
    b.band(1.0, 1.055, 0.014, "black", "spine")
    buckle(b, 1.028, "steel", "spine", 0.018)
    torso_strap(b, 0.12, 1.46, -0.15, 1.07, 0.04, "black", inflate=0.012, n=4)
    for sx in (1, -1):
        pouch(b, sx * 0.1, 1.0, "camo_dark", "spine", 0.018, w=0.07, h=0.06, d=0.036, flap="olive_dark")
    # rag strips (ghillie) hanging from the shoulders and the hem
    for i, (x, y, z, ln) in enumerate(((0.16, 1.49, -0.03, 0.14), (0.1, 1.5, -0.07, 0.17), (0.02, 1.49, -0.09, 0.15),
                                       (-0.07, 1.5, -0.08, 0.18), (-0.15, 1.49, -0.04, 0.13), (0.14, 1.48, 0.05, 0.1),
                                       (-0.13, 1.48, 0.05, 0.11))):
        p, R = b.on(x, y - 0.03, -1 if z < 0 else 1, 0.01)
        col = ("camo_dark", "olive_dark", "camo")[i % 3]
        b.seg(v3(x, y, z), p + v3(0, -ln, 0) + R[:, 2] * 0.012, 0.045, 0.006, col, "chest", out=R[:, 2],
              taper=(0.5, 1.0))
    for s, sx in (("L", 1), ("R", -1)):
        for k, (dx, ln) in enumerate(((0.06, 0.1), (-0.02, 0.13), (0.1, 0.08))):
            x = sx * 0.1 + dx * sx
            z = 0.12 if k != 1 else -0.13
            b.seg((x, 0.47, z), (x + 0.01 * sx, 0.47 - ln, z * 1.05), 0.04, 0.006,
                  ("olive_dark", "camo", "camo_dark")[k], f"thigh_{s}", out=(0, 0, 1 if z > 0 else -1), taper=(1, 0.5))
    canteen(b, (-0.15, 0.9, -0.09), "hips", cover="olive_dark")
    armband(b, "red")
    # ghillie cape: a shaggy mantle hanging from the shoulders down the back, its hem torn into rags
    rows = [(1.52, 0, -0.004, 0.18, 0.12, 206, 334), (1.45, 0, -0.01, 0.285, 0.162, 203, 337),
            (1.3, 0, -0.012, 0.28, 0.18, 205, 335), (1.0, 0, -0.014, 0.292, 0.21, 209, 331)]
    b.sheet(rows, "camo_dark", "chest", thick=0.016, segs=8, top=True, folds=5, fold_amp=0.03)
    for i in range(11):
        a = math.radians(214 + 112 * i / 10)
        c, sn = math.cos(a), math.sin(a)
        y = 1.03 + 0.012 * math.sin(i * 2.3)
        p = v3(0.292 * 1.02 * c, y, -0.014 + 0.226 * sn)
        ln = 0.1 + 0.05 * ((i * 7) % 3) / 2
        out = normalize(v3(c, 0, sn))
        b.seg(p, p + v3(0.01 * c, -ln, 0.012 * sn), 0.05, 0.006, ("olive_dark", "camo", "camo_dark")[i % 3], "chest",
              out=out, taper=(1.0, 0.45))
    for i, (a, y, ln) in enumerate(((228, 1.34, 0.12), (262, 1.38, 0.14), (292, 1.33, 0.13), (318, 1.36, 0.1),
                                    (246, 1.2, 0.12), (300, 1.19, 0.12))):  # rags tied along the cape
        a = math.radians(a)
        c, sn = math.cos(a), math.sin(a)
        rr = float(np.interp(-y, [-1.45, -1.3, -1.0], [0.285, 0.28, 0.292])) + 0.03
        rz = float(np.interp(-y, [-1.45, -1.3, -1.0], [0.162, 0.18, 0.21])) + 0.03
        p = v3(rr * c, y, -0.012 + rz * sn)
        b.seg(p, p + v3(0, -ln, 0) + normalize(v3(c, 0, sn)) * 0.012, 0.045, 0.006, ("camo", "olive_dark")[i % 2],
              "chest", out=normalize(v3(c, 0, sn)), taper=(0.5, 1.0))
    # rubber face mask with one glowing sighting lens under a ghillie hood
    b.neck_head("rubber", face=False, ears=False, segs=14, top=1.772)
    hs = b.hs
    b.shell([(1.592, 50, 130, 0.003), (1.61, 34, 146, 0.006), (1.64, 22, 158, 0.008), (1.7, 20, 160, 0.008),
             (1.725, 30, 150, 0.006), (1.738, 44, 136, 0.002)], "black", "head", thick=0.006)
    b.eyepiece(0.0, 1.702, "steel_dark", "glow_red", r=0.032, depth=0.04, out=(0, 0, 1), lift=0.012)
    ax = normalize(v3(0, -0.4, 1))
    base = v3(0, 1.632, hs.z(0, 1.632) + 0.006)
    b.revolve(base, ax, [(0.03, 0.0), (0.034, 0.014), (0.03, 0.03), (0.016, 0.034), (0.0, 0.035)], "black", "head",
              segs=12)
    hood = Shape(HOOD + [r for r in hs.rows if r[0] > 1.62])
    b.hair_cap("camo_dark", front=1.77, side=1.5, back=1.445, thick=0.024, puff=0.016, rows=6, segs=16,
               shape=hood, tuck=False)
    bill(b, v3(0, 1.8, -0.004), rot_x(math.radians(12)), 0.106, 0.06, "camo_dark", span=62, n=5)
    for i, (a, ln) in enumerate(((200, 0.12), (225, 0.1), (250, 0.15), (290, 0.14), (315, 0.11),
                                 (340, 0.1))):  # rags on the hood
        p = hood.point(math.radians(a), 1.72, 0.034)
        b.seg(p, p + v3(0, -ln, 0) + normalize(v3(p[0], 0, p[2])) * 0.03, 0.04, 0.006,
              ("olive_dark", "camo")[i % 2], "head", out=normalize(v3(p[0], 0, p[2])), taper=(0.5, 1.0))
    sniper_rifle(b)
    return sk, b.g


def limb_ring(b: Body, s, part, t, k, h, color, sides=8, gap=0.004):
    """Band around an arm or leg segment from fraction t, h long, hugging the limb (k = arm_r / leg_r)."""
    c0 = b.limb_sec(s, part, 0.0, k)[0]
    c1 = b.limb_sec(s, part, 1.0, k)[0]
    L = float(np.linalg.norm(c1 - c0))
    b.limb_band(s, part, t, t + h / L, color, k, gap=gap + 0.001, lip=min(0.003, h * 0.2))


def build_prisoner(variant=0):
    sk = make_skeleton()
    b = Body(sk)
    skin = "skin" if variant == 0 else "skin_dark"
    b.torso("stripe_white", "stripe_white", "stripe_grey", width=0.92)
    b.limbs("stripe_grey", skin, skin, "stripe_grey", "stripe_grey", "brown_dark", arm_r=0.92, leg_r=0.92, worn=True,
            boot_top=0.12, boot="low", rolled="stripe_grey")
    # prison stripes round the body, the sleeves and the trouser legs
    for y in (1.06, 1.17, 1.28, 1.39):
        b.band(y - 0.026, y + 0.026, 0.009, "stripe_grey", "spine" if y < 1.22 else "chest")
    for s in ("L", "R"):
        limb_ring(b, s, "upperarm", 0.35, 0.92, 0.05, "stripe_white", sides=7)
        for t in (0.22, 0.62):
            limb_ring(b, s, "thigh", t, 0.92, 0.05, "stripe_white")
        limb_ring(b, s, "shin", 0.3, 0.92, 0.05, "stripe_white")
    shirt_collar(b, "stripe_grey", open_=0.04)
    b.band(1.0, 1.035, 0.008, "rope", "spine")  # rope belt
    p, R = b.on(-0.075, 1.36, 1, 0.006)
    b.rbox(p, (0.075, 0.048, 0.006), "white", "chest", bevel=0.0, rot=R)  # number patch
    for k in range(3):
        b.box(p + R @ v3(-0.022 + k * 0.022, 0, 0.004), (0.01, 0.026, 0.004), "black", "chest", rot=R)
    # cropped hair, tired face
    b.neck_head(skin, eyes="iris_grey" if variant == 0 else "iris_brown", jaw=1.05, lips=None, neck_r=0.95,
                age=2 if variant == 0 else 1, brow=(0.0012, 0.0008, 0.9) if variant == 0 else (0.0008, 0.001, 1.1),
                gaunt=0.7)
    stubble(b, "stubble_pale" if variant == 0 else "stubble_dark")
    b.hair_cap("hair_grey" if variant == 0 else "hair", front=1.772, side=1.69, back=1.64, thick=0.005, rows=3,
               jag=0.005, ridges=0.35)
    if variant == 0:
        moustache(b, "hair_grey", 1.1, 0.016)
    # wrists bound with rope (rings round both wrists, the knot between the hands)
    for s in ("L", "R"):
        limb_ring(b, s, "forearm", 0.84, 0.92, 0.03, "rope", sides=6, gap=0.006)
    for sx in (1, -1):  # the rope between the wrists, knotted in the middle
        b.capsule((sx * 0.225, 0.945, 0.0), (sx * 0.11, 0.945, 0.0), 0.012, 0.011, "rope", f"hand_{'L' if sx > 0 else 'R'}",
                  sides=5, rings=1)
    b.ball((-0.11, 0.945, 0.0), (0.022, 0.02, 0.02), "rope", "hand_R", rings=2, segs=6)
    return sk, b.g


def prisoner_anims():
    S = merge(LEGS_NEUTRAL, {"root": (0, -0.03, 0), "spine": (12, 0, 0), "chest": (4, 0, 0), "head": (24, 0, 0),
                             "upperarm_R": (-22, 0, 8), "forearm_R": (-75, 0, 0),
                             "upperarm_L": (-22, 0, -8), "forearm_L": (-75, 0, 0),
                             "thigh_L": (-4, 0, 3), "thigh_R": (2, 0, -3)})
    A = []
    a = Anim("idle", 2.6, S, loop=True)
    a.overlay(breathe_overlay(2.6, amt=2))
    A.append(a)
    a = Anim("run", 0.74, S, loop=True)  # weary jog
    a.overlay(run_overlay(0.74, amp=36, knee=70, bob=0.02, arm=22, twist=4, duty=0.4, speed=2.7))
    A.append(a)
    a = Anim("cheer", 1.2, S, loop=True)
    up = {"upperarm_R": (-170, 0, -15), "forearm_R": (-10, 0, 0), "upperarm_L": (-150, 0, 35),
          "forearm_L": (-20, 0, 0), "spine": (-8, 0, 0), "head": (-20, 0, 0)}
    a.key(0.0, up).key(0.6, merge(up, {"upperarm_R": (-150, 0, -15), "upperarm_L": (-120, 0, 35)})).key(1.2, up)
    A.append(a)
    a = Anim("hit", 0.4, S)
    a.key(0.07, {"spine": (-10, 10, 0), "head": (-10, 0, 0), "root": (0, -0.05, -0.06)}, "snap")
    a.key(0.4, S)
    A.append(a)
    return A


# ---------------------------------------------------------------------------
# Civilians (the crowd of the ending) and the rope-pulling animation
# ---------------------------------------------------------------------------

def build_civilian(variant=0):
    """0: worker in a grey coat and flat cap, 1: woman in a long red coat with a headscarf,
    2: older man in a brown jacket."""
    sk = make_skeleton()
    b = Body(sk)
    if variant == 0:
        b.torso("grey", "grey", "grey")
        b.limbs("grey", "grey", "skin", "charcoal", "charcoal", "brown_dark", boot_top=0.3, boot="laced",
                laces="black", cuff="grey")
        tunic_skirt(b, "grey", length=0.74, flare=0.008)  # work coat to mid-thigh
        for sx in (1, -1):  # lapels and patch pockets
            b.applique([(sx * 0.012, 1.3), (sx * 0.075, 1.36), (sx * 0.12, 1.47), (sx * 0.05, 1.5), (sx * 0.03, 1.45)][::sx],
                       "grey", "chest", inflate=0.002, thick=0.008)
            b.pocket(sx * 0.095, 1.08, 0.07, 0.07, "grey", "grey", "spine", inflate=0.002, button=None)
        for y, j in ((1.08, "spine"), (1.18, "spine"), (1.27, "chest")):
            b.button(0.012, y, "black", j, 0.008, inflate=0.002)
        b.neck_head("skin", jaw=1.08, eyes="iris_grey", age=1, brow=(-0.0006, 0.001, 1.1))
        b.hair_cap("hair", front=1.762, side=1.68, back=1.63, thick=0.006, rows=3, jag=0.002, ridges=0.2)
        flat_cap(b, "brown_dark")
        neckerchief(b, "red_dark", knot=False)
        p, R = b.on(0.05, 1.45, 1, 0.01)
        q, _ = b.on(0.057, 1.385, 1, 0.014)
        e, _ = b.on(0.063, 1.322, 1, 0.017)
        b.strap([p, q, e], 0.042, 0.008, "red_dark", "chest", outs=[R[:, 2]], widths=[0.03, 0.04, 0.036])
        # canvas shoulder bag on a strap across the chest, riding on the back of the left hip
        torso_strap(b, -0.12, 1.46, 0.15, 1.07, 0.036, "brown_dark", inflate=0.014, n=4)
        Rb = rot_y(0.55)
        b.rbox((0.17, 0.93, -0.1), (0.07, 0.17, 0.22), "army", "hips", bevel=0.022, rot=Rb, taper=(0.92, 0.9))
        b.rbox(v3(0.17, 0.965, -0.1) + Rb @ v3(-0.036, 0.0, 0.0), (0.012, 0.1, 0.226), "army_fold", "hips",
               bevel=0.006, rot=Rb)  # flap
        b.strap([(0.21, 1.07, -0.05), (0.205, 1.0, -0.06)], 0.03, 0.006, "brown_dark", "hips")
    elif variant == 1:
        b.bulk = 0.85
        b.torso("red_dark", "red_dark", "red_dark", width=0.9, bust=True)
        b.limbs("red_dark", "red_dark", "skin_pale", "charcoal", "charcoal", "black", arm_r=0.9, leg_r=0.86,
                boot_top=0.28, cuff="red_dark")
        tunic_skirt(b, "red_dark", length=0.5, w=0.96, d=0.98, flare=0.018)  # long coat
        shirt_collar(b, "red_dark", open_=0.03)
        b.band(1.02, 1.07, 0.01, "red_dark", "spine")  # belt of the coat
        buckle(b, 1.045, "black", "spine", 0.014, w=0.04, h=0.04)
        for y, j in ((1.13, "spine"), (1.22, "spine"), (1.31, "chest"), (1.4, "chest")):
            for sx in (1, -1):
                b.button(sx * 0.045, y, "black", j, 0.008, inflate=0.002)
        b.neck_head("skin_pale", jaw=0.9, female=True, lips="red_dark", brows="hair", eyes="iris_brown",
                    brow=(0.0012, 0.0014, 0.75))
        # headscarf tied at the nape, a little hair showing at the forehead
        b.hair_cap("hair", front=1.762, side=1.69, back=1.64, thick=0.004, rows=3, ridges=0.1)
        b.hair_cap("cream", front=1.774, side=1.62, back=1.575, thick=0.028, puff=0.02, rows=4)
        b.ball((0.0, 1.628, -0.1), (0.04, 0.032, 0.03), "cream", "head", rings=4, segs=8)
        for sx in (1, -1):
            b.strap([(sx * 0.012, 1.622, -0.118), (sx * 0.03, 1.57, -0.122), (sx * 0.046, 1.5, -0.11)], 0.05,
                     0.008, "cream", "head", outs=[(sx * 0.2, 0, -1)], widths=[0.05, 0.046, 0.036])
    else:
        b.torso("brown", "brown", "brown")
        b.limbs("brown", "brown", "skin_dark", "olive_dark", "olive_dark", "brown_dark", boot_top=0.3,
                boot="laced", laces="black")
        tunic_skirt(b, "brown", length=0.82)  # jacket
        # open jacket over a cream shirt and a dark waistcoat
        b.panel([(1.22, -0.064, 0.064), (1.36, -0.082, 0.082), (1.49, -0.1, 0.1)], "olive_dark", "chest", 0.003,
                0.004, nx=2)
        b.panel([(1.0, -0.06, 0.06), (1.12, -0.06, 0.06), (1.25, -0.064, 0.064)], "olive_dark", "spine", 0.003,
                0.004, nx=2)
        b.applique([(-0.016, 1.34), (0.016, 1.34), (0.045, 1.49), (-0.045, 1.49)], "cream", "chest", inflate=0.008,
                   thick=0.004)
        for y, j in ((1.06, "spine"), (1.14, "spine"), (1.22, "spine"), (1.3, "chest")):
            b.button(0.0, y, "brown_dark", j, 0.007, inflate=0.008)
        for sx in (1, -1):
            b.pocket(sx * 0.12, 1.08, 0.07, 0.07, "brown", "brown", "spine", inflate=0.002, button=None)
        b.neck_head("skin_dark", jaw=1.05, brows="hair_grey", eyes="iris_blue", age=2, gaunt=0.25,
                    brow=(0.0006, 0.0012, 1.2))
        b.hair_cap("hair_grey", front=1.795, side=1.69, back=1.63, thick=0.007, rows=3, twist=0.12, ridges=0.3)
        moustache(b, "hair_grey", 1.2, 0.016)
        # an old felt hat: a pinched crown and a broad brim turned up at the edge
        R = rot_x(math.radians(-4))
        base = v3(0, 1.742, -0.006)
        b.revolve(base, R @ v3(0, 1, 0), [(0.12, -0.012), (0.128, 0.0), (0.13, 0.05), (0.121, 0.096),
                                          (0.092, 0.116), (0.04, 0.108), (0.0, 0.114)], "charcoal", "head", segs=18,
                  colors=["black", "charcoal", "charcoal", "charcoal", "charcoal", "charcoal"])
        b.revolve(base, R @ v3(0, 1, 0), [(0.124, -0.004), (0.176, -0.01), (0.192, -0.002), (0.194, 0.01),
                                          (0.178, 0.004), (0.124, 0.006)], "charcoal", "head", segs=18)
    return sk, b.g


PULL = {"root": (0, -0.1, 0.06), "hips": (-14, 0, 0), "spine": (-12, 0, 0), "chest": (-6, 0, 0),
        "head": (14, 0, 0),
        "upperarm_R": (-36, 0, 10), "forearm_R": (-10, 0, 0), "upperarm_L": (-33, 0, -10), "forearm_L": (-12, 0, 0),
        "thigh_L": (-38, 0, 4), "shin_L": (22, 0, 0), "foot_L": (12, 0, 0),
        "thigh_R": (18, 0, -4), "shin_R": (30, 0, 0), "foot_R": (-20, 0, 0)}


def pull_anim():
    """Hauling on a rope: lean back, heave, recover (loops)."""
    a = Anim("pull", 1.3, PULL, loop=True)
    heave = merge(PULL, {"root": (0, -0.14, -0.08), "hips": (-24, 0, 0), "spine": (-20, 0, 0), "chest": (-10, 0, 0),
                         "head": (22, 0, 0), "upperarm_R": (-18, 0, 14), "forearm_R": (-42, 0, 0),
                         "upperarm_L": (-15, 0, -14), "forearm_L": (-45, 0, 0),
                         "thigh_L": (-44, 0, 4), "shin_L": (30, 0, 0), "thigh_R": (26, 0, -4), "shin_R": (38, 0, 0)})
    a.key(0.0, PULL).key(0.55, heave, "out").key(0.85, heave).key(1.3, PULL)
    return a


def civilian_anims():
    S = merge(LEGS_NEUTRAL, {"root": (0, -0.01, 0), "spine": (3, 0, 0), "head": (4, 0, 0),
                             "upperarm_R": (-6, 0, 10), "forearm_R": (-18, 0, 0),
                             "upperarm_L": (-6, 0, -10), "forearm_L": (-18, 0, 0),
                             "thigh_L": (-3, 0, 3), "thigh_R": (2, 0, -3)})
    A = []
    a = Anim("idle", 2.8, S, loop=True)
    a.overlay(breathe_overlay(2.8, amt=2))
    A.append(a)
    a = Anim("run", 0.66, S, loop=True)
    a.overlay(run_overlay(0.66, amp=44, knee=80, bob=0.04, arm=32, arms_free=True, twist=6, duty=0.32, speed=3.5))
    A.append(a)
    a = Anim("walk", 1.05, S, loop=True)
    a.overlay(run_overlay(1.05, gait="walk", amp=24, knee=55, arm=16, arms_free=True, twist=4, duty=0.6, speed=1.3))
    A.append(a)
    a = Anim("cheer", 1.1, S, loop=True)
    up = {"upperarm_R": (-168, 0, -15), "forearm_R": (-12, 0, 0), "upperarm_L": (-150, 0, 30),
          "forearm_L": (-25, 0, 0), "spine": (-8, 0, 0), "head": (-18, 0, 0), "root": (0, 0.0, 0)}
    a.key(0.0, up).key(0.55, merge(up, {"upperarm_R": (-140, 0, -15), "upperarm_L": (-120, 0, 30),
                                        "root": (0, 0.06, 0)})).key(1.1, up)
    A.append(a)
    A.append(pull_anim())

    # cowering: down on the knees, curled forward, forearms crossed over the head, shivering
    cower = merge(S, {"root": (0, -0.49, -0.12), "hips": (22, 0, 0), "spine": (28, 0, 0), "chest": (18, 0, 0),
                      "neck": (6, 0, 0), "head": (16, 0, 0),
                      "upperarm_R": (-100, -10, 30), "forearm_R": (-132, 0, 0),
                      "upperarm_L": (-96, 10, -32), "forearm_L": (-130, 0, 0),
                      "thigh_L": (-68, 0, 10), "shin_L": (132, 0, 0), "foot_L": (40, 0, 0),
                      "thigh_R": (-58, 0, -10), "shin_R": (126, 0, 0), "foot_R": (40, 0, 0)})
    a = Anim("cower", 1.2, cower, loop=True)
    ws = periodic(1.2, 12)
    wb = periodic(1.2, 1)
    a.overlay(lambda bone, t: (1.5 * math.sin(wb * t), 0, 1.6 * math.sin(ws * t)) if bone == "chest" else
              ((0, -2 * math.sin(wb * t), 2.5 * math.sin(ws * t + 1.0)) if bone == "head" else
               ((0.003 * math.sin(ws * t), 0.006 * math.sin(wb * t), 0) if bone == "root" else None)))
    A.append(a)

    # overhand stone throw with the right hand (release at 0.3)
    a = Anim("throw", 0.7, S)
    a.key(0.2, {"root": (0, -0.04, -0.06), "hips": (0, -42, 0), "spine": (-10, -12, 0), "chest": (-8, -22, 0),
                "head": (0, 44, 0), "upperarm_R": (-138, -20, -46), "forearm_R": (-118, 0, 0),
                "upperarm_L": (-80, 0, 12), "forearm_L": (-20, 0, 0),
                "thigh_L": (-32, 0, 6), "shin_L": (14, 0, 0), "foot_L": (10, 0, 0),
                "thigh_R": (12, 0, -6), "shin_R": (26, 0, 0), "foot_R": (-14, 0, 0)}, "out")
    a.key(0.3, {"root": (0, -0.07, 0.1), "hips": (0, 12, 0), "spine": (16, 6, 0), "chest": (6, 16, 0),
                "head": (-6, -10, 0), "upperarm_R": (-146, 14, -14), "forearm_R": (-12, 0, 0),
                "upperarm_L": (-24, 0, 24), "forearm_L": (-70, 0, 0),
                "thigh_L": (-38, 0, 6), "shin_L": (34, 0, 0), "foot_L": (4, 0, 0),
                "thigh_R": (24, 0, -6), "shin_R": (34, 0, 0), "foot_R": (-26, 0, 0)}, "snap")
    a.key(0.42, {"root": (0, -0.09, 0.12), "hips": (0, 20, 0), "spine": (26, 8, 0), "chest": (6, 20, 0),
                 "head": (-14, -14, 0), "upperarm_R": (-34, 30, 14), "forearm_R": (-24, 0, 0),
                 "upperarm_L": (-6, 0, 28), "forearm_L": (-60, 0, 0)}, "out")
    a.key(0.7, S, "smooth")
    a.hit(0.3)
    A.append(a)

    # waving one raised arm (loop)
    wave = merge(S, {"spine": (-2, 0, 0), "head": (-8, 0, 0), "upperarm_R": (-160, 0, -26),
                     "forearm_R": (-28, 0, 0)})
    a = Anim("wave", 1.0, wave, loop=True)
    ww = periodic(1.0, 2)
    a.overlay(lambda bone, t: (0, 0, 12 * math.sin(ww * t)) if bone == "upperarm_R" else
              ((0, 0, 28 * math.sin(ww * t - 0.6)) if bone == "forearm_R" else
               ((0, 0, 1.5 * math.sin(ww * t / 2)) if bone == "spine" else None)))
    A.append(a)
    return A
