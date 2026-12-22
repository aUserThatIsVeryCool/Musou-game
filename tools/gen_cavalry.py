"""Directorate cavalry for "Red Banner": the police horse and the mounted policeman (geometry +
animations).

Same conventions as gen_characters.py (glTF space, characters face +Z, +X is the character's LEFT,
Y is up, Euler angles in degrees with R = Ry @ Rx @ Rz). The horse stands with its origin on the
ground under the middle of its belly. For its legs X < 0 swings a leg forward and X > 0 backward
(like the dog's); a knee or a fetlock folds with X > 0, a hock with X < 0.

mounted_police.glb is one model: the horse's bones first (the root "horse" carries the body), then
"rider_lever" and "rider", two links from the horse's centre that only move when the rider is thrown
off, then the standard human skeleton of a riot policeman sitting in the saddle (his hips hang off
"rider").
horse.glb is the same horse without its rider.
"""
import math

import numpy as np

import gen_characters as C
import people
from gen_characters import Body, _spow, axis_frame, merge, periodic, periodic_curve
from gen_characters_extra import Grounder, chain_leg, eball, loft_c, resample, sec_at, xring
from gen_roster import pose_frames
from glb import Anim, Skeleton, align, euler_deg, normalize, v3

COAT, COAT_DK, POINTS, MUZZLE, HOOF = "horse_coat", "horse_coat_dark", "horse_hair", "horse_muzzle", "horse_hoof"
TACK, TACK_FIT = "black", "steel"

# ---------------------------------------------------------------------------
# Skeleton
# ---------------------------------------------------------------------------

HORSE_K = 1.06       # the horse is modelled ~1.62 m at the withers and built this much larger (a heavy police horse)
BODY_W = 1.05        # and its barrel this much wider
LEG_X, HIND_X = 0.155, 0.158
HORSE_JOINTS = [
    ("horse", None, (0, 1.25, 0.0)),
    ("horse_hind", "horse", (0, 1.38, -0.22)),
    ("horse_neck", "horse", (0, 1.44, 0.6)),
    ("horse_head", "horse_neck", (0, 2.0, 1.05)),
    ("tail_1", "horse_hind", (0, 1.53, -0.84)),
    ("tail_2", "tail_1", (0, 1.3, -0.95)),
]
for _s, _x in (("L", 1), ("R", -1)):
    HORSE_JOINTS += [
        (f"front_upper_{_s}", "horse", (_x * LEG_X, 1.18, 0.66)),       # shoulder joint
        (f"front_lower_{_s}", f"front_upper_{_s}", (_x * LEG_X, 0.54, 0.62)),   # knee
        (f"front_pastern_{_s}", f"front_lower_{_s}", (_x * LEG_X, 0.2, 0.625)),  # fetlock
        (f"front_paw_{_s}", f"front_pastern_{_s}", (_x * LEG_X, 0.09, 0.685)),   # coffin joint: the hoof
        (f"back_upper_{_s}", "horse_hind", (_x * 0.19, 1.3, -0.55)),      # hip joint
        (f"back_lower_{_s}", f"back_upper_{_s}", (_x * HIND_X, 0.6, -0.78)),     # hock
        (f"back_pastern_{_s}", f"back_lower_{_s}", (_x * HIND_X, 0.2, -0.75)),   # fetlock
        (f"back_paw_{_s}", f"back_pastern_{_s}", (_x * HIND_X, 0.09, -0.69)),    # coffin joint
    ]
HORSE_BONES = [j[0] for j in HORSE_JOINTS]


def horse_skeleton(k=HORSE_K):
    sk = Skeleton()
    for name, parent, pos in HORSE_JOINTS:
        sk.add(name, parent, v3(pos) * k)
    return sk


# ---------------------------------------------------------------------------
# Shape helpers
# ---------------------------------------------------------------------------

def tilt_ring(top, bot, hw, segs, n=2.2, crest=0.0, across=(1, 0, 0)):
    """Superellipse ring between a top and a bottom point, hw to each side; crest narrows the top
    half (a neck is thin along its crest)."""
    top, bot, u = v3(top), v3(bot), v3(across)
    c, e = (top + bot) / 2, (top - bot) / 2
    out = []
    for j in range(segs):
        a = 2 * math.pi * j / segs
        sy = _spow(math.sin(a), 2 / n)
        out.append(c + u * hw * _spow(math.cos(a), 2 / n) * (1 - crest * max(0.0, sy)) + e * sy)
    return out


def ring_rows(rows, segs, n=2.5):
    """Body rings from (z, top, bottom, half width) rows (vertical sections)."""
    return [tilt_ring((0, t, z), (0, bt, z), hw * BODY_W, segs, n) for z, t, bt, hw in rows]


def sin_seg(j, segs):
    return math.sin(2 * math.pi * (j + 0.5) / segs)


# body sections (z, top, bottom, half width): the barrel and chest on "horse", the hindquarters on
# "horse_hind" (they overlap round the loin)
BODY_MAIN = [(-0.34, 1.567, 0.995, 0.277), (-0.18, 1.545, 0.958, 0.292), (0.02, 1.535, 0.93, 0.3),
             (0.2, 1.555, 0.914, 0.296), (0.36, 1.608, 0.905, 0.272), (0.5, 1.61, 0.928, 0.243),
             (0.62, 1.54, 0.968, 0.226), (0.72, 1.46, 1.012, 0.218), (0.79, 1.39, 1.055, 0.202),
             (0.84, 1.33, 1.095, 0.172), (0.872, 1.28, 1.13, 0.125), (0.888, 1.24, 1.165, 0.065),
             (0.893, 1.2, 1.2, 0.0)]
BODY_HIND = [(-0.1, 1.54, 0.95, 0.294), (-0.26, 1.56, 0.982, 0.284), (-0.42, 1.59, 1.03, 0.274),
             (-0.56, 1.6, 1.07, 0.264), (-0.67, 1.588, 1.1, 0.244), (-0.76, 1.556, 1.13, 0.212),
             (-0.825, 1.5, 1.145, 0.172), (-0.865, 1.425, 1.17, 0.115), (-0.884, 1.355, 1.22, 0.05),
             (-0.888, 1.3, 1.3, 0.0)]

# neck: crest (top) and throat (bottom) lines in the YZ plane, half widths
NECK_TOP = [(0.3, 1.6), (0.44, 1.66), (0.58, 1.75), (0.72, 1.86), (0.85, 1.97), (0.96, 2.05), (1.03, 2.09)]
NECK_BOT = [(0.6, 1.08), (0.76, 1.18), (0.86, 1.32), (0.94, 1.48), (1.0, 1.63), (1.05, 1.77), (1.09, 1.87)]
NECK_W = [0.215, 0.2, 0.165, 0.138, 0.122, 0.112, 0.105]

# head: rows along its axis from the poll (s, towards the face, towards the jaw, half width)
HEAD_O = v3(0, 2.06, 1.05)
HEAD_A = normalize(v3(0, -0.47, 0.45))
HEAD_N = normalize(v3(0, 0.45, 0.47))    # the face side (forehead, nose bridge)
HEAD_ROWS = [(-0.05, 0.035, 0.05, 0.05), (-0.01, 0.07, 0.11, 0.088), (0.05, 0.088, 0.175, 0.106),
             (0.12, 0.097, 0.205, 0.114), (0.19, 0.098, 0.19, 0.115), (0.26, 0.093, 0.145, 0.1),
             (0.34, 0.087, 0.1, 0.086), (0.43, 0.082, 0.08, 0.076), (0.51, 0.081, 0.077, 0.073),
             (0.575, 0.083, 0.083, 0.077), (0.62, 0.074, 0.08, 0.074), (0.65, 0.05, 0.062, 0.056),
             (0.665, 0.016, 0.03, 0.02)]


_RS = {}


def body_sec(z):
    """(top, bottom, half width) of the barrel / hindquarters at depth z (the outer of the two)."""
    if not _RS:
        _RS["m"] = resample(BODY_MAIN, 0.02)
        _RS["h"] = resample(BODY_HIND[::-1], 0.02)
    out = None
    for key, lo, hi in (("m", BODY_MAIN[0][0], BODY_MAIN[-1][0]), ("h", BODY_HIND[-1][0], BODY_HIND[0][0])):
        if lo <= z <= hi:
            t, bt, hw = sec_at(_RS[key], z)
            out = (t, bt, hw * BODY_W) if out is None else (max(out[0], t), min(out[1], bt), max(out[2], hw * BODY_W))
    return out


def body_pt(z, th, inf=0.0, n=2.5):
    """Point on the barrel's surface at depth z, angle th (radians, 0 = the left side, pi/2 = the
    spine), lifted `inf` off it."""
    t, bt, hw = body_sec(z)
    cy, hh = (t + bt) / 2, (t - bt) / 2
    return v3((hw + inf) * _spow(math.cos(th), 2 / n), cy + (hh + inf) * _spow(math.sin(th), 2 / n), z)


def grid_surf(b: Body, G, col, joint, mat="cloth", inside=None):
    """Smooth surface through a grid of points (rows of columns), facing away from inside(p)."""
    G = [[v3(p) for p in row] for row in G]
    nr, nc = len(G), len(G[0])
    N = [[normalize(np.cross(G[i][min(j + 1, nc - 1)] - G[i][max(j - 1, 0)],
                             G[min(i + 1, nr - 1)][j] - G[max(i - 1, 0)][j])) for j in range(nc)] for i in range(nr)]
    mid = G[nr // 2][nc // 2]
    ref = (inside(mid) if inside else v3(0, mid[1] - 0.3, mid[2]))
    sgn = 1.0 if float(np.dot(N[nr // 2][nc // 2], mid - ref)) >= 0 else -1.0
    J = joint if callable(joint) else b.J(joint)
    for i in range(nr - 1):
        for j in range(nc - 1):
            pts = [G[i][j], G[i][j + 1], G[i + 1][j + 1], G[i + 1][j]]
            nrm = [N[i][j] * sgn, N[i][j + 1] * sgn, N[i + 1][j + 1] * sgn, N[i + 1][j] * sgn]
            c = col(i, j, sum(pts) / 4)
            if sgn < 0:
                pts, nrm = pts[::-1], nrm[::-1]
            b.g.poly([b.sc(p) for p in pts], c, J, mat, normals=nrm)


def head_pt(s, f=0.0, x=0.0):
    """Point on the head's frame: s along the axis from the poll, f towards the face."""
    return HEAD_O + HEAD_A * s + HEAD_N * f + v3(x, 0, 0)


def head_sec(s):
    rows = HEAD_ROWS
    for a, c in zip(rows, rows[1:]):
        if a[0] <= s <= c[0]:
            k = (s - a[0]) / (c[0] - a[0])
            return tuple(a[i] + (c[i] - a[i]) * k for i in (1, 2, 3))
    return rows[-1][1:]


def head_surf_x(s, f, n=2.5):
    """Half width of the head at s, at height f along the face direction."""
    fa, ja, hw = head_sec(s)
    c, h = (fa - ja) / 2, (fa + ja) / 2
    v = min(1.0, abs(f - c) / max(h, 1e-6))
    return hw * (1 - v ** n) ** (1 / n)


# ---------------------------------------------------------------------------
# The horse
# ---------------------------------------------------------------------------

def horse_body(b: Body):
    sg = 20
    for rows, joint in ((BODY_MAIN, "horse"), (BODY_HIND, "horse_hind")):
        rr = rows if rows[0][0] < rows[-1][0] else rows[::-1]
        rings = ring_rows(resample(rr, 0.035), sg)

        def col(i, j, c):
            s = sin_seg(j, sg)
            return COAT_DK if s < -0.82 else COAT
        loft_c(b, rings, col, joint, cap0=rr[0][3] > 0, cap1=rr[-1][3] > 0)



def horse_neck(b: Body):
    sg = 18
    tops = _spline_pts([(0, y, z) for z, y in NECK_TOP], 3)
    bots = _spline_pts([(0, y, z) for z, y in NECK_BOT], 3)
    ws = np.interp(np.linspace(0, 1, len(tops)), np.linspace(0, 1, len(NECK_W)), NECK_W)
    rings = [tilt_ring(t, bt, w, sg, 2.2, crest=0.38) for t, bt, w in zip(tops, bots, ws)]

    def col(i, j, c):
        return COAT_DK if sin_seg(j, sg) < -0.9 else COAT
    loft_c(b, rings, col, "horse_neck")


def _spline_pts(pts, k):
    """Catmull-Rom through pts with k points per span."""
    P = [v3(p) for p in pts]
    out = []
    for i in range(len(P) - 1):
        p0, p1, p2, p3 = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
        for j in range(k):
            t = j / k
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t +
                              (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-1])
    return out


def horse_head(b: Body):
    sg = 18
    rings = []
    S = []
    for s, fa, ja, hw in HEAD_ROWS:
        c = head_pt(s, (fa - ja) / 2)
        e = HEAD_N * (fa + ja) / 2
        ring = []
        for j in range(sg):
            a = 2 * math.pi * j / sg
            sy = _spow(math.sin(a), 2 / 2.5)
            # the cheeks flare at the jaw's bottom, the forehead is broad and flat
            w = hw * (1.0 + 0.08 * max(0.0, -sy) * (1 if s < 0.3 else 0))
            ring.append(c + v3(w * _spow(math.cos(a), 2 / 2.5), 0, 0) + e * sy)
        rings.append(ring)
        S.append(s)

    def col(i, j, c):
        s = (S[i] + S[min(i + 1, len(S) - 1)]) / 2
        sy = sin_seg(j, sg)
        if s > 0.53:
            return MUZZLE
        if s > 0.47:
            return COAT_DK
        if 0.1 < s < 0.15 and sy > 0.9:  # a white star on the forehead
            return "white"
        return COAT
    loft_c(b, rings, col, "horse_head", cap0=True, cap1=True)
    hj = "horse_head"
    # the cheek bone ridge and the round jowl
    for sx in (1, -1):
        R = axis_frame(HEAD_A, (sx, 0, 0))
        f = -0.085
        eball(b, head_pt(0.12, f, sx * (head_surf_x(0.12, f) - 0.012)), (0.07, 0.085, 0.022), R, COAT, hj, rings=6,
              segs=10)
        f = 0.0
        eball(b, head_pt(0.3, f, sx * (head_surf_x(0.3, f) - 0.008)), (0.025, 0.1, 0.014), R, COAT, hj, rings=5,
              segs=8)
    # eyes: big, dark and glossy under a bony brow
    for sx in (1, -1):
        s, f = 0.165, 0.045
        ex = head_surf_x(s, f) - 0.006
        p = head_pt(s, f, sx * ex)
        out = normalize(v3(sx, 0, 0) + HEAD_A * 0.25 + HEAD_N * 0.1)
        R = axis_frame(HEAD_A, out)
        eball(b, p, (0.018, 0.028, 0.02), R, "black", hj, rings=5, segs=10)
        b.ball(p + out * 0.016 + HEAD_N * 0.008 - HEAD_A * 0.006, (0.004, 0.004, 0.003), "white", hj, rings=2,
               segs=4)
        eball(b, p + HEAD_N * 0.016 + out * 0.004, (0.022, 0.034, 0.012), R, COAT, hj, rings=4, segs=10)  # brow
        b.ball(p - HEAD_N * 0.017 + out * 0.002, (0.016, 0.028, 0.008), COAT_DK, hj, rings=3, segs=8)
    # ears: pricked, the hollow facing forwards and out
    for sx in (1, -1):
        base = head_pt(0.0, 0.06, sx * 0.058)
        tip = base + normalize(HEAD_N * 0.55 + v3(0, 0.75, -0.08) + v3(sx * 0.22, 0, 0)) * 0.15
        ax = normalize(tip - base)
        uu = normalize(np.cross(ax, v3(0, 0, 1)))
        ww = normalize(np.cross(uu, ax))
        if ww[2] < 0:
            ww = -ww
        ww = normalize(ww + v3(sx * 0.4, 0, 0))
        uu = normalize(np.cross(ax, ww))
        rings = [xring(base, uu, ww, 0.034, 0.024, 8), xring(base + (tip - base) * 0.35, uu, ww, 0.036, 0.022, 8),
                 xring(base + (tip - base) * 0.7, uu, ww, 0.025, 0.014, 8),
                 xring(base + (tip - base) * 0.9, uu, ww, 0.011, 0.007, 8), [tip] * 8]

        def ear_col(i, j, c, ww=ww, base=base):
            return POINTS if np.dot(c - base, ww) > 0.008 else COAT
        loft_c(b, rings, ear_col, hj, cap0=True)
    # nostrils, the mouth's line and the chin
    for sx in (1, -1):
        p = head_pt(0.6, 0.035, sx * 0.05)
        R = axis_frame(normalize(HEAD_A * 0.5 + HEAD_N), (sx, 0, 0.3))
        eball(b, p, (0.012, 0.024, 0.012), R, "black", hj, rings=4, segs=8)
        eball(b, p + v3(sx * 0.006, 0, 0) - HEAD_A * 0.006, (0.014, 0.03, 0.016), R, MUZZLE, hj, rings=4, segs=8)
    b.tube_path([head_pt(0.548, -0.045, sx * 0.045) for sx in (1, 0.6, 0.0)] +
                [head_pt(0.548, -0.045, -sx * 0.045) for sx in (0.6, 1.0)],
                [0.005] * 5, "black", hj, sides=4)  # mouth
    eball(b, head_pt(0.56, -0.07), (0.05, 0.028, 0.04), axis_frame(HEAD_A, HEAD_N), MUZZLE, hj, rings=5, segs=10)


def horse_mane(b: Body):
    """Short black mane lying to the right of the crest, and the forelock between the ears."""
    tops = _spline_pts([(0, y, z) for z, y in NECK_TOP], 4)
    n = len(tops)
    ridge = [p + v3(-0.012, -0.004, 0) for p in tops if p[2] > 0.36]
    b.tube_path(ridge, [0.03] * len(ridge), POINTS, "horse_neck", sides=8)
    for k in range(2, n - 1):
        p = tops[k]
        f = k / (n - 1)
        if p[2] < 0.38:
            continue
        nxt = tops[min(k + 1, n - 1)] - tops[max(k - 1, 0)]
        back = -normalize(nxt)
        ln = 0.13 + 0.05 * math.sin(math.pi * f)
        root = p + v3(0.012, -0.012, 0)
        side = v3(-1, 0, 0)
        pts = [root, root + side * 0.035 + v3(0, 0.012, 0) + back * 0.01,
               root + side * 0.08 + v3(0, -0.012, 0) + back * 0.025,
               root + side * 0.105 + v3(0, -ln * 0.55, 0) + back * 0.04,
               root + side * 0.115 + v3(0, -ln, 0) + back * 0.05]
        w = 0.068
        b.lock(pts, [w, w * 1.05, w * 0.95, w * 0.7, 0.0], 0.024, (POINTS, "black")[k % 2], "horse_neck",
               centre=(0.05, p[1] - 0.07, p[2]), sides=5, span=0.06)
    # forelock
    root = head_pt(0.0, 0.085)
    pts = [root, root + HEAD_A * 0.06 + HEAD_N * 0.03, root + HEAD_A * 0.13 + HEAD_N * 0.025,
           root + HEAD_A * 0.19 + HEAD_N * 0.012 + v3(0.01, 0, 0)]
    b.lock(pts, [0.05, 0.055, 0.04, 0.0], 0.02, POINTS, "horse_head", centre=head_pt(0.1, -0.02), sides=5,
           span=0.05)


def horse_tail(b: Body):
    b.tube_path([(0, 1.565, -0.8), (0, 1.53, -0.86), (0, 1.43, -0.92), (0, 1.32, -0.955)],
                [0.05, 0.055, 0.05, 0.045], POINTS, "tail_1", sides=10, cap0=True)
    # long hair: a bundle of locks from the dock, falling to the hocks
    for k, (dx, dz, ln, w) in enumerate(((0.0, 0.0, 0.84, 0.09), (0.035, -0.01, 0.76, 0.075),
                                         (-0.035, -0.012, 0.78, 0.075), (0.02, 0.025, 0.66, 0.07),
                                         (-0.02, 0.025, 0.7, 0.07), (0.0, -0.03, 0.72, 0.07))):
        root = v3(dx * 0.6, 1.34, -0.955 + dz * 0.5)
        pts = [root + v3(0, 0.06, 0.012), root + v3(dx * 0.6, -0.12, -0.04 + dz),
               root + v3(dx * 1.4, -ln * 0.45, -0.07 + dz * 1.5), root + v3(dx * 1.8, -ln * 0.8, -0.06 + dz * 2),
               root + v3(dx * 1.6, -ln, -0.04 + dz * 2)]
        b.lock(pts, [w * 0.8, w, w * 0.95, w * 0.7, 0.0], w * 0.45, (POINTS, "black")[k % 2], "tail_2",
               centre=root + v3(0, -0.3, 0.12), sides=6, span=0.06)


def front_leg(b: Body, s):
    sx = 1 if s == "L" else -1
    P = lambda n: b.sk.gpos[f"{n}_{s}"]
    S, K, F, Cj = P("front_upper"), P("front_lower"), P("front_pastern"), P("front_paw")
    x = K[0]
    secs = [(S + v3(-sx * 0.02, 0.0, -0.03), 0.06, 0.11), (v3(x * 0.96, 1.06, 0.6), 0.066, 0.115),
            (v3(x, 0.96, 0.6), 0.074, 0.11), (v3(x, 0.85, 0.608), 0.07, 0.092),
            (v3(x, 0.72, 0.614), 0.058, 0.072), (v3(x, 0.61, 0.618), 0.05, 0.06), (K + v3(0, 0, 0.003), 0.053, 0.063),
            (v3(x, 0.47, 0.62), 0.042, 0.052), (v3(x, 0.35, 0.618), 0.036, 0.05), (v3(x, 0.25, 0.618), 0.04, 0.054),
            (F + v3(0, -0.005, 0), 0.047, 0.06), (v3(x, 0.145, 0.65), 0.037, 0.042), (Cj + v3(0, 0.008, 0), 0.048, 0.052)]
    knee_f = frac_at(secs, 6) - 0.01
    chain_leg(b, [(p, rx, rz) for p, rx, rz in secs],
              [(f"front_upper_{s}", S), (f"front_lower_{s}", K), (f"front_pastern_{s}", F)],
              COAT, colors=lambda f: COAT if f < knee_f else POINTS, segs=12, ds=0.04)
    # chestnut (the horny patch inside the forearm)
    b.ball(v3(x - sx * 0.05, 0.66, 0.61), (0.01, 0.022, 0.016), "horse_hoof", f"front_upper_{s}", rings=3, segs=6)
    hoof(b, Cj, f"front_paw_{s}", 0.022)


def back_leg(b: Body, s):
    sx = 1 if s == "L" else -1
    P = lambda n: b.sk.gpos[f"{n}_{s}"]
    Hp, Hk, F, Cj = P("back_upper"), P("back_lower"), P("back_pastern"), P("back_paw")
    x = Hk[0]
    secs = [(Hp + v3(0, 0.04, -0.02), 0.11, 0.22), (v3(sx * 0.2, 1.16, -0.575), 0.125, 0.27),
            (v3(sx * 0.19, 1.02, -0.6), 0.108, 0.22), (v3(sx * 0.177, 0.9, -0.66), 0.08, 0.15),
            (v3(sx * 0.167, 0.78, -0.72), 0.062, 0.11), (v3(x, 0.68, -0.76), 0.052, 0.09),
            (Hk + v3(0, 0, -0.01), 0.05, 0.08), (v3(x, 0.5, -0.775), 0.041, 0.056), (v3(x, 0.36, -0.765), 0.036, 0.051),
            (v3(x, 0.255, -0.758), 0.04, 0.054), (F + v3(0, -0.005, 0), 0.047, 0.06),
            (v3(x, 0.145, -0.722), 0.037, 0.042), (Cj + v3(0, 0.008, 0), 0.048, 0.052)]
    hock_f = frac_at(secs, 6) - 0.03
    chain_leg(b, secs,
              [(f"back_upper_{s}", Hp), (f"back_lower_{s}", Hk), (f"back_pastern_{s}", F)],
              COAT, colors=lambda f: COAT if f < hock_f else POINTS, segs=12, ds=0.04)
    # the gaskin's muscle, the hock's point and the stifle
    R = axis_frame(Hk - v3(sx * 0.18, 1.0, -0.5), (sx, 0, 0))
    eball(b, v3(sx * 0.185, 0.86, -0.65), (0.1, 0.14, 0.035), R, COAT, f"back_upper_{s}", rings=6, segs=10)
    b.ball(v3(x, 0.635, -0.855), (0.028, 0.045, 0.03), POINTS, f"back_upper_{s}", rings=4, segs=8)  # hock's point
    eball(b, v3(sx * 0.2, 1.0, -0.4), (0.07, 0.08, 0.06), np.eye(3), COAT, f"back_upper_{s}", rings=5, segs=10)
    b.ball(v3(x - sx * 0.045, 0.52, -0.77), (0.009, 0.018, 0.013), "horse_hoof", f"back_lower_{s}", rings=3, segs=6)
    hoof(b, Cj, f"back_paw_{s}", 0.022)


def frac_at(secs, i):
    """Fraction of a leg's length (through the sections' points) at section i."""
    P = [v3(q[0]) for q in secs]
    d = [float(np.linalg.norm(b - a)) for a, b in zip(P, P[1:])]
    return sum(d[:i]) / sum(d)


def hoof(b: Body, Cj, joint, toe):
    """Hoof below the coffin joint: the wall slopes forward to the toe, shod with a steel shoe."""
    x, z = Cj[0], Cj[2]
    rows = [(0.098, 0.0, 0.05, 0.05, 0.046), (0.08, 0.006, 0.055, 0.058, 0.05), (0.04, 0.014, 0.06, 0.066, 0.053),
            (0.012, 0.02, 0.064, 0.071, 0.055)]
    rings = []
    for y, dz, rx, rzf, rzb in rows:
        rings.append([v3(x + rx * math.cos(a), y, z + dz + (rzf if math.sin(a) > 0 else rzb) * math.sin(a))
                      for a in (2 * math.pi * j / 14 for j in range(14))])
    b.loft(rings, HOOF, joint, cap1=True, subdiv=0)
    y, dz, rx, rzf, rzb = rows[-1]
    shoe = []
    for y0, k in ((0.012, 1.02), (0.0, 1.02), (0.0, 0.7), (0.012, 0.7)):
        shoe.append([v3(x + rx * k * math.cos(a), y0, z + dz + (rzf if math.sin(a) > 0 else rzb) * k * math.sin(a))
                     for a in (2 * math.pi * j / 14 for j in range(14))])
    b.loft(shoe, "steel_dark", joint, "metal", subdiv=0)
    # the coronet band: a soft ridge of hair over the hoof's top
    b.loft([[v3(x + r * math.cos(a), yy, z + 0.002 + r * 1.06 * math.sin(a)) for a in
             (2 * math.pi * j / 14 for j in range(14))] for r, yy in ((0.05, 0.088), (0.056, 0.1), (0.05, 0.114))],
           POINTS, joint, subdiv=0)


# ---------------------------------------------------------------------------
# Tack: saddle cloth, saddle, girth and breastplate, bridle, riot visor, leg wraps
# ---------------------------------------------------------------------------

def edge_vals(a, b, n, tuck=(0.0, 0.012, 0.035)):
    """Values from a to b, dense at both ends (a rolled edge), n in between."""
    out = [a + (b - a) * t for t in tuck]
    out += [a + (b - a) * t for t in np.linspace(tuck[-1] + 0.03, 1 - tuck[-1] - 0.03, n)]
    out += [a + (b - a) * (1 - t) for t in tuck[::-1]]
    return out


def drape(b: Body, z0, z1, th_lo, th_hi, inf, col, joint="horse", nz=10, nt=18, lift=None, edge_inf=0.004,
          mat="cloth"):
    """A cloth or leather panel lying on the barrel between depths z0..z1 and angles th_lo(z)..th_hi(z),
    `inf` off the coat, its edges rolled down onto the coat. lift(z, u) adds height (a saddle's seat).
    col(i, j, n_rows, n_cols) -> colour."""
    zs = edge_vals(z0, z1, nz)
    us = edge_vals(0.0, 1.0, nt)
    nr, nc = len(zs), len(us)
    G = []
    for i, z in enumerate(zs):
        row = []
        a0, a1 = th_lo(z), th_hi(z)
        for j, u in enumerate(us):
            edge = i in (0, nr - 1) or j in (0, nc - 1)
            h = edge_inf if edge else inf + (lift(z, u) if lift else 0.0)
            row.append(body_pt(z, a0 + (a1 - a0) * u, h))
        G.append(row)
    grid_surf(b, G, lambda i, j, c: col(i, j, nr, nc), joint, mat=mat)
    return zs, us


SADDLE_Z = (-0.25, 0.24)    # cantle .. pommel
SEAT_TH = (0.62, math.pi - 0.62)


def saddle_lift(z, u):
    """Height of the seat over its panels: low in the middle, rising to the cantle and the pommel,
    and highest along the spine."""
    z0, z1 = SADDLE_Z
    f = (z - z0) / (z1 - z0)
    along = 0.02 + 0.13 * max(0.0, 1 - f / 0.28) ** 2 + 0.1 * max(0.0, (f - 0.72) / 0.28) ** 2
    across = math.sin(math.pi * u) ** 0.6
    return along * (0.35 + 0.65 * across)


def saddle_cloth(b: Body):
    """Shabraque: a dark blue cloth with a red border, square in front, rounded behind, with the
    Directorate's badge in the rear corners."""
    def lo(z):
        k = max(0.0, (-0.3 - z) / 0.12)
        return -0.52 + 0.55 * k ** 2

    def col(i, j, nr, nc):
        return "red" if i < 2 or i >= nr - 3 or j < 2 or j >= nc - 3 else "uniform"
    drape(b, -0.42, 0.3, lo, lambda z: math.pi - lo(z), 0.014, col, nz=14, nt=24)
    for sx in (1, -1):  # badge: a brass rim round a red disc with a brass star
        th = 0.02 if sx > 0 else math.pi - 0.02
        p = body_pt(-0.31, th, 0.016)
        out = normalize(v3(sx, 0.05, 0))
        R = axis_frame(out, (0, 1, 0))
        b.lathe(p, out, [(0.0, 0.0), (0.055, 0.0), (0.058, 0.006), (0.0, 0.008)], "gold", "horse", "metal",
                sides=14, caps=False)
        b.lathe(p + out * 0.006, out, [(0.0, 0.0), (0.044, 0.0), (0.0, 0.004)], "red", "horse", sides=14,
                caps=False)
        star = [p + out * 0.011 + (R @ v3(math.cos(a), 0, math.sin(a))) * (0.03 if k % 2 == 0 else 0.013)
                for k, a in enumerate(math.pi / 2 + math.pi * kk / 5 for kk in range(10))]
        for k in range(10):
            b.g.tri(b.sc(p + out * 0.012), b.sc(star[k]), b.sc(star[(k + 1) % 10]), "gold", b.J("horse"), "metal")


def saddle(b: Body):
    """Military saddle: a deep seat between a high cantle and the pommel, leather flaps over the
    cloth, the stirrup bars under the seat's front edge."""
    def col(i, j, nr, nc):
        return "brown_dark" if i < 1 or i >= nr - 2 or j < 1 or j >= nc - 2 else "leather"
    drape(b, SADDLE_Z[0], SADDLE_Z[1], lambda z: SEAT_TH[0], lambda z: SEAT_TH[1], 0.032, col, nz=12, nt=12,
          lift=saddle_lift, edge_inf=0.016)
    for sx in (1, -1):  # flaps, under the seat, over the cloth
        a = (lambda z: -0.16) if sx > 0 else (lambda z: math.pi - 0.72)
        c = (lambda z: 0.72) if sx > 0 else (lambda z: math.pi + 0.16)

        def fcol(i, j, nr, nc):
            return "brown_dark" if i < 1 or i >= nr - 2 or j < 1 or j >= nc - 2 else "leather"
        drape(b, -0.1, 0.26, a, c, 0.03, fcol, nz=6, nt=8, edge_inf=0.018)
        # the stirrup bar's buckle under the seat's front edge
        th = 0.66 if sx > 0 else math.pi - 0.66
        b.rbox(body_pt(0.14, th, 0.05), (0.03, 0.04, 0.04), "steel", "horse", "metal", bevel=0.008)
    # a roll of cloak strapped behind the cantle
    z = -0.34
    t = body_sec(z)[0]
    b.capsule(v3(0.2, t + 0.06, z), v3(-0.2, t + 0.06, z), 0.055, 0.055, "uniform_dark", "horse", sides=10)
    for x in (0.1, -0.1):
        ring = [v3(x, t + 0.06, z) + v3(0, 0.061 * math.sin(a), 0.061 * math.cos(a)) for a in
                (2 * math.pi * k / 10 for k in range(11))]
        b.strap(ring, 0.022, 0.005, TACK, "horse", outs=[normalize(p - v3(x, t + 0.06, z)) for p in ring[:-1]])


def stirrup(b: Body, foot, sx):
    """Stirrup leather from under the seat to a steel iron round the ball of the rider's foot."""
    x, y, z = foot
    top = v3(x, y + 0.14, z)
    bar = body_pt(0.14, 0.66 if sx > 0 else math.pi - 0.66, 0.05)
    flap = body_pt(0.1, 0.1 if sx > 0 else math.pi - 0.1, 0.06)
    mid = v3(max(abs(flap[0]), abs(x) - 0.02) * sx, (bar[1] + top[1]) / 2, (bar[2] + top[2]) / 2)
    b.strap([bar, mid, top + v3(0, 0.03, 0)], 0.032, 0.006, TACK, "horse", outs=[(sx, 0.2, 0)] * 2)
    pts = [v3(x - 0.055, y, z), v3(x - 0.062, y + 0.07, z), v3(x - 0.034, y + 0.122, z), top,
           v3(x + 0.034, y + 0.122, z), v3(x + 0.062, y + 0.07, z), v3(x + 0.055, y, z)]
    b.strap(pts, 0.022, 0.01, "steel", "horse", outs=[(0, 0, 1)] * 6, mat="metal")
    b.rbox(v3(x, y - 0.004, z), (0.124, 0.012, 0.05), "steel_dark", "horse", "metal", bevel=0.004)


def girth_breastplate(b: Body):
    def col(i, j, nr, nc):
        return TACK
    drape(b, 0.29, 0.37, lambda z: -0.1, lambda z: -math.pi + 0.1, 0.012, col, nz=2, nt=16, edge_inf=0.006)
    b.rbox(body_pt(0.33, -0.12, 0.016), (0.014, 0.06, 0.07), "steel", "horse", "metal", bevel=0.004)
    pts, outs = [], []
    for z, th, inf in ((0.24, 0.5, 0.032), (0.42, 0.28, 0.02), (0.6, 0.12, 0.016), (0.76, 0.04, 0.016)):
        pts.append(body_pt(z, th, inf))
    t, bt, hw = body_sec(0.868)
    front = [v3(0.1, 1.27, 0.878), v3(0.0, 1.265, 0.912)]
    left = pts + front
    path = left + [v3(-p[0], p[1], p[2]) for p in left[::-1]][1:]
    outs = [normalize(v3(p[0], 0, 0) + v3(0, 0, 0.25 if p[2] > 0.6 else 0)) for p in path]
    b.strap(path, 0.05, 0.008, TACK, "horse", outs=outs[:-1])
    # the centre ring with a brass boss, and the strap down between the forelegs to the girth
    c = v3(0, 1.26, 0.925)
    b.lathe(c, (0, 0, 1), [(0.0, -0.01), (0.04, -0.01), (0.043, 0.0), (0.03, 0.012), (0.0, 0.016)], "gold",
            "horse", "metal", sides=12, caps=False)
    b.strap([v3(0, 1.22, 0.9), v3(0, 1.1, 0.86), v3(0, 0.99, 0.75), v3(0, 0.93, 0.55), v3(0, 0.9, 0.35)], 0.045,
            0.008, TACK, "horse", outs=[(0, 0.2, 1), (0, -0.4, 1), (0, -1, 0.4), (0, -1, 0.1)])


def head_ring_pt(s, a, inf=0.0, n=2.5):
    """Point on the head's surface at s, angle a (radians: 0 = the left side, pi/2 = the face)."""
    fa, ja, hw = head_sec(s)
    c, h = (fa - ja) / 2, (fa + ja) / 2
    return head_pt(s, c + (h + inf) * _spow(math.sin(a), 2 / n), (hw + inf) * _spow(math.cos(a), 2 / n))


def bridle(b: Body):
    hj = "horse_head"
    W, T = 0.026, 0.006
    # crownpiece behind the ears and the cheek pieces down to the bit; the throatlatch under the jowl
    for sx in (1, -1):
        a_side = 0.0 if sx > 0 else math.pi
        pts = [head_ring_pt(-0.015, math.pi / 2, 0.008)]
        pts += [head_ring_pt(-0.015, math.pi / 2 - sx * 0.7, 0.008), head_ring_pt(-0.01, a_side, 0.008)]
        pts += [head_ring_pt(s_, a_side - sx * 0.15, 0.008) for s_ in (0.08, 0.2, 0.33, 0.45, 0.54)]
        outs = [normalize(p - head_pt(0.2 if q < 3 else 0.3)) for q, p in enumerate(pts)]
        b.strap(pts, W, T, TACK, hj, outs=outs[:-1])
        tl = [head_ring_pt(-0.01, a_side, 0.008), head_ring_pt(0.03, a_side - sx * 0.6, 0.01),
              head_ring_pt(0.06, -math.pi / 2 + sx * 0.6, 0.012), head_ring_pt(0.07, -math.pi / 2, 0.012)]
        b.strap(tl, 0.02, T, TACK, hj, outs=[normalize(p - head_pt(0.1)) for p in tl[:-1]])
    # browband: red with steel studs, in front of the ears
    bb = [head_ring_pt(0.035, a, 0.01) for a in np.linspace(-0.15, math.pi + 0.15, 9)]
    b.strap(bb, 0.028, 0.007, "red", hj, outs=[normalize(p - head_pt(0.1)) for p in bb[:-1]])
    for a in np.linspace(0.35, math.pi - 0.35, 4):
        b.ball(head_ring_pt(0.035, a, 0.018), 0.007, "steel", hj, "metal", rings=3, segs=6)
    # noseband: a full loop round the nose
    nb = [head_ring_pt(0.405, a, 0.008) for a in np.linspace(0, 2 * math.pi, 15)]
    b.strap(nb, 0.032, T, TACK, hj, outs=[normalize(p - head_pt(0.405)) for p in nb[:-1]])
    # the bit's rings at the corners of the mouth
    for sx in (1, -1):
        p = head_ring_pt(0.555, 0.0 if sx > 0 else math.pi, 0.016)
        b.lathe(p, (sx, 0, 0), [(0.022, -0.004), (0.03, -0.004), (0.03, 0.004), (0.022, 0.004)], "steel", hj,
                "metal", sides=10, caps=False)


def bit_point(sx):
    return head_ring_pt(0.555, 0.0 if sx > 0 else math.pi, 0.02)


def reins(b: Body, end, hand=None):
    """Straight reins from the bit's rings to `end` (where the rider's left fist holds them); each is
    one stretch of two rings, the near end on the head and the far end on `hand` (default the horse),
    so they stay taut however the head moves."""
    hj, ej = b.J("horse_head"), b.J(hand or "horse")
    for sx in (1, -1):
        p0 = bit_point(sx)
        p1 = v3(end) + v3(sx * 0.012, 0, 0)
        d = normalize(p1 - p0)
        u = normalize(np.cross(d, v3(0, 1, 0)))
        w = np.cross(u, d)
        r0 = [p0 + (u * math.cos(a) + w * math.sin(a)) * 0.007 for a in (2 * math.pi * k / 5 for k in range(5))]
        r1 = [p1 + (u * math.cos(a) + w * math.sin(a)) * 0.007 for a in (2 * math.pi * k / 5 for k in range(5))]
        mid0 = [p0 + (p1 - p0) * 0.02 + q - p0 for q in r0]
        b.loft([r0, mid0, r1], TACK, lambda p, q0=b.sc(p0): hj if np.linalg.norm(p - q0) < 0.1 else ej,
               subdiv=0, cap0=True, cap1=True)


def riot_visor_horse(b: Body):
    """Clear face shield over the eyes, in a black frame clipped to the browband and cheek pieces."""
    hj = "horse_head"
    s0, s1 = 0.075, 0.27
    a0, a1 = -0.12, math.pi + 0.12
    rows = np.linspace(s0, s1, 7)
    cols = np.linspace(a0, a1, 13)

    def inf(s_):
        return 0.024 + 0.014 * (s_ - s0) / (s1 - s0)
    for k, sgn in ((0.0, 1), (-0.008, -1)):
        G = [[head_ring_pt(s_, a, inf(s_) + k) for a in cols] for s_ in rows]
        grid_surf(b, G, lambda i, j, c: "window", hj, mat="metal",
                  inside=(lambda p: head_pt(0.2)) if sgn > 0 else (lambda p: p + (p - head_pt(0.2))))
    rim = ([head_ring_pt(s0, a, inf(s0) - 0.004) for a in cols] + [head_ring_pt(s_, a1, inf(s_) - 0.004) for s_ in rows[1:]] +
           [head_ring_pt(s1, a, inf(s1) - 0.004) for a in cols[::-1][1:]] +
           [head_ring_pt(s_, a0, inf(s_) - 0.004) for s_ in rows[::-1][1:]])
    b.tube_path(rim, [0.009] * len(rim), TACK, hj, sides=6)


def leg_wraps(b: Body, color="grey_light"):
    """Bandages round the cannons, from under the knee / hock down over the fetlock."""
    for s in ("L", "R"):
        for front in (True, False):
            pre = "front" if front else "back"
            P = lambda n: b.sk.gpos[f"{pre}_{n}_{s}"] / b.s
            top, fet = P("lower"), P("pastern")
            y0 = top[1] - (0.06 if front else 0.12)
            rings = []
            for y, rx, rz in ((y0, 0.047, 0.059), (y0 - 0.03, 0.045, 0.058), ((y0 + 0.2) / 2, 0.044, 0.059),
                              (0.27, 0.047, 0.063), (0.215, 0.054, 0.068), (0.19, 0.054, 0.066)):
                f = (top[1] - y) / (top[1] - fet[1])
                c = top + (fet - top) * f
                rings.append([v3(c[0] + rx * _spow(math.cos(a), 2 / 2.4), y, c[2] + 0.004 + rz * _spow(math.sin(a), 2 / 2.4))
                              for a in (2 * math.pi * k / 12 for k in range(12))])
            b.loft(rings, color, f"{pre}_lower_{s}", subdiv=0, cap0=True, cap1=True,
                   colors=["uniform", color, color, color, "uniform"])


def scabbard(b: Body):
    """The sabre's empty steel scabbard hanging on the saddle's left side."""
    top, bot = v3(0.34, 1.4, 0.02), v3(0.38, 0.84, -0.62)
    d = normalize(bot - top)
    R = axis_frame(d, (1, 0, 0))
    rings = []
    for t, w, th in ((0.0, 0.03, 0.016), (0.05, 0.028, 0.014), (0.7, 0.025, 0.012), (0.97, 0.016, 0.01), (1.0, 0.0, 0.0)):
        c = top + (bot - top) * t
        rings.append([c + R @ v3(th * _spow(math.cos(a), 2 / 3), 0, w * _spow(math.sin(a), 2 / 3)) for a in
                      (2 * math.pi * k / 8 for k in range(8))])
    b.loft(rings, "steel_dark", "horse", "metal", subdiv=0, cap0=True)
    for t in (0.0, 0.12):
        c = top + (bot - top) * t
        b.lathe(c - d * 0.012, d, [(0.034, 0.0), (0.036, 0.008), (0.036, 0.022), (0.034, 0.03)], "gold", "horse",
                "metal", sides=8, caps=False)
    b.strap([v3(0.3, 1.5, 0.08), v3(0.335, 1.44, 0.04), top + R @ v3(0.02, 0.0, 0)], 0.02, 0.005, TACK, "horse",
            outs=[(1, 0, 0)] * 2)


HANG_FEET = (0.0, 1.06, 0.13)   # a riderless saddle's stirrups (x from the barrel)


def build_horse_geo(b: Body, feet=None, rein_end=None):
    """The horse with its tack. feet: the rider's stirrup positions (L, R), else the irons hang down;
    rein_end: where the reins meet (the rider's left fist), else in front of the pommel."""
    horse_body(b)
    horse_neck(b)
    horse_head(b)
    horse_mane(b)
    horse_tail(b)
    for s in ("L", "R"):
        front_leg(b, s)
        back_leg(b, s)
    saddle_cloth(b)
    saddle(b)
    girth_breastplate(b)
    if feet is None:
        hw = body_sec(HANG_FEET[2])[2]
        feet = [v3(sx * (hw + 0.06), HANG_FEET[1], HANG_FEET[2]) for sx in (1, -1)]
    for f, sx in zip(feet, (1, -1)):
        stirrup(b, f, sx)
    bridle(b)
    riot_visor_horse(b)
    reins(b, rein_end if rein_end is not None else v3(0, body_sec(0.3)[0] + 0.07, 0.34))
    leg_wraps(b)
    scabbard(b)


def horse_geo(feet=None, rein_end=None):
    """The horse's geometry, modelled at 1:1 and built HORSE_K larger (feet / rein_end in model units)."""
    b = Body(horse_skeleton(1.0))
    build_horse_geo(b, feet, rein_end)
    g = b.g
    for m in g.mats.values():
        m["pos"] = [v3(p) * HORSE_K for p in m["pos"]]
    return g


def build_horse():
    return horse_skeleton(), horse_geo()


# ---------------------------------------------------------------------------
# The mounted policeman
# ---------------------------------------------------------------------------

RIDER_BUILD = "big"
RIDER_OFF = v3(0, 0.79, -0.02)       # the rider's (standing) rest skeleton, moved up so his hips sit in the saddle
# The rider is thrown off by two links: "rider_lever" turns about the horse's centre and "rider" about
# its far end (beside the horse's right flank), so together they can carry his hips anywhere from
# 0.2 m to 2.2 m from the horse's centre.
RIDER_A = v3(0, 1.25, 0) * HORSE_K
RIDER_B = v3(-0.97, 1.08, 0.0)


def mounted_skeleton():
    sk = horse_skeleton()
    sk.add("rider_lever", "horse", RIDER_A)
    sk.add("rider", "rider_lever", RIDER_B)
    man = C.make_skeleton(build=RIDER_BUILD)
    for name in man.names:
        sk.add(name, man.parent[name] or "rider", v3(man.gpos[name]) + RIDER_OFF)
    return sk


HORSE_ZERO = {b: (0, 0, 0) for b in HORSE_BONES}
# the seat: thighs forward and round the barrel, heels down in the stirrups, back upright
RIDE = merge(HORSE_ZERO, {
    "rider_lever": (0, 0, 0), "rider": (0, 0, 0), "hips": (4, 0, 0), "spine": (0, 0, 0), "chest": (-2, 0, 0), "neck": (2, 0, 0), "head": (-2, 0, 0),
    "thigh_L": (-46, 0, 33), "shin_L": (62, 0, -19), "foot_L": (-16, 0, 4),
    "thigh_R": (-46, 0, -33), "shin_R": (62, 0, 19), "foot_R": (-16, 0, -4),
})


def graft(dst, src_geo, src_sk, sk, offset):
    """Append another model (built on its own skeleton) to `dst`, moved by offset and re-bound to the
    same-named bones of `sk`."""
    remap = np.array([sk.idx(n) for n in src_sk.names], np.int64)
    if hasattr(src_geo, "host"):
        people.settle(src_geo, src_sk)
        P, W = src_geo.host
        W2 = np.zeros((len(W), len(sk.names)))
        W2[:, remap] = W
        dst.host = (P + offset, W2)
    for mat, m in src_geo.mats.items():
        d = dst.mats[mat]
        d["pos"].extend(v3(p) + offset for p in m["pos"])
        d["nrm"].extend(m["nrm"])
        d["uv"].extend(m["uv"])
        d["jnt"].extend(int(remap[j]) for j in m["jnt"])
    for mat, cs in src_geo.chunks.items():
        for c in cs:
            dst.chunks[mat].append(dict(c, pos=(c["pos"] + offset).astype(np.float32), jnt=remap[c["jnt"]].astype(np.int32),
                                        joints=remap[c["joints"]].astype(np.uint8)))
    dst.textures.update(src_geo.textures)


REIN_END = v3(0.055, 1.79, 0.31)   # where the reins meet in the rider's left fist (horse model units)


def rider_feet(sk, pose):
    """Balls of the rider's feet in a pose (where the stirrups' treads go)."""
    G, P = pose_frames(sk, pose)
    return [P[f"foot_{s}"] + G[f"foot_{s}"] @ v3(0, -0.082, 0.06) for s in ("L", "R")]


def mat_euler(R):
    """Euler angles (x, y, z) in degrees of a rotation matrix, R = Ry @ Rx @ Rz (euler_deg's order)."""
    x = math.degrees(math.asin(max(-1.0, min(1.0, -R[1, 2]))))
    return (x, math.degrees(math.atan2(R[0, 2], R[2, 2])), math.degrees(math.atan2(R[1, 0], R[1, 1])))


def _frame(a, c):
    """Orthonormal frame (columns) with its first axis along a and its second towards c."""
    e1 = normalize(a)
    e2 = normalize(c - e1 * float(np.dot(e1, c)))
    return np.column_stack([e1, e2, np.cross(e1, e2)])


def arm_ik(sk, pose, side, target, pole, grip=0.06):
    """Upper arm and elbow angles that put the middle of the fist (`grip` beyond the wrist, along the
    forearm) on the world point `target` in `pose`, the elbow bending towards `pole` (a world direction)
    as a hinge."""
    G, P = pose_frames(sk, pose)
    ua, fa, hd = (f"{n}_{side}" for n in ("upperarm", "forearm", "hand"))
    u = sk.gpos[fa] - sk.gpos[ua]
    f = sk.gpos[hd] - sk.gpos[fa]
    f = f + normalize(f) * grip
    D = v3(target) - P[ua]
    d = float(np.linalg.norm(D))
    bends = np.linspace(0.0, -150.0, 601)
    b = float(bends[int(np.argmin([abs(np.linalg.norm(u + euler_deg(x) @ f) - d) for x in bends]))])
    Q = u + euler_deg(b) @ f
    Rg = _frame(D, v3(pole)) @ _frame(Q, u).T
    return {ua: mat_euler(G[sk.parent[ua]].T @ Rg), fa: (b, 0.0, 0.0), hd: (0.0, 0.0, 0.0)}


def aim_of(sk, pose, R):
    """The "weapon@aim" value giving the sabre the world rotation R in `pose`."""
    G, _ = pose_frames(sk, pose)
    x, y, z = mat_euler(G["horse"].T @ R)
    return (y, x, z)


LEVERS = ("rider_lever", "rider", "hips")


def lever_ik(sk, pose, F, H):
    """`pose` with the rider's levers and hips turned so that his hips are at the world point F with
    the world rotation H (the horse as posed in `pose`)."""
    G, P = pose_frames(sk, merge(pose, {n: (0, 0, 0) for n in LEVERS}))
    T = sk.gpos["horse"] + G["horse"].T @ (v3(F) - P["horse"])     # in the horse's rest frame
    A, B, H0 = (sk.gpos[n] for n in LEVERS)
    a, b = float(np.linalg.norm(B - A)), float(np.linalg.norm(H0 - B))
    D = T - A
    d = min(max(float(np.linalg.norm(D)), abs(a - b) + 1e-4), a + b - 1e-4)
    n = normalize(D)
    p = (a * a - b * b + d * d) / (2 * d)
    pole = B - A
    E = A + n * p + normalize(pole - n * float(np.dot(n, pole))) * math.sqrt(max(0.0, a * a - p * p))
    R1 = _frame(E - A, T - A) @ _frame(B - A, H0 - A).T
    R2 = align(H0 - B, R1.T @ (T - E))
    Lh = (G["horse"] @ R1 @ R2).T @ H
    return merge(pose, {"rider_lever": mat_euler(R1), "rider": mat_euler(R2), "hips": mat_euler(Lh)})


def build_mounted_police():
    from gen_characters_extra import build_riot_police
    from gen_recruits import cavalry_sabre
    sk = mounted_skeleton()
    g = horse_geo([f / HORSE_K for f in rider_feet(sk, RIDE)], REIN_END)
    rsk, rgeo = build_riot_police(weapon=cavalry_sabre)
    graft(g, rgeo, rsk, sk, RIDER_OFF)
    return sk, g


# ---------------------------------------------------------------------------
# Gaits
# ---------------------------------------------------------------------------

LEGS = [(f"{e}_{s}", e, s) for e in ("front", "back") for s in ("L", "R")]


def _ang(v):
    """Angle of a vector in the YZ plane, as an X rotation (degrees) turns it: atan2(z, y)."""
    return math.degrees(math.atan2(v[2], v[1]))


def _rx(v, deg):
    a = math.radians(deg)
    return v3(v[0], v[1] * math.cos(a) - v[2] * math.sin(a), v[1] * math.sin(a) + v[2] * math.cos(a))


def _wrap(a):
    return (a + 180.0) % 360.0 - 180.0


def leg_names(leg):
    end, s = leg.split("_")
    return [f"{end}_{k}_{s}" for k in ("upper", "lower", "pastern", "paw")]


class LegGeo:
    """A leg's rest geometry: pivot S, knee / hock K, fetlock F, coffin joint C and the sole."""

    def __init__(self, sk, leg):
        self.names = leg_names(leg)
        self.front = leg.startswith("front")
        self.S, self.K, self.F, self.C = (sk.gpos[n] for n in self.names)
        self.sole = v3(self.C[0], 0.0, self.C[2] + 0.02 * HORSE_K)
        self.v1, self.v2 = self.K - self.S, self.F - self.K
        self.v3, self.v4 = self.C - self.F, self.sole - self.C
        self.l1, self.l2 = float(np.linalg.norm(self.v1[1:])), float(np.linalg.norm(self.v2[1:]))

    def ik(self, Ft):
        """Upper / lower angles (the parent's frame) putting the fetlock at Ft: the knee bends forward of
        the line from the shoulder, the hock behind the line from the hip. Unreachable: stretched."""
        l1, l2 = self.l1, self.l2
        d_vec = Ft - self.S
        d = float(np.linalg.norm(d_vec[1:]))
        d = min(max(d, abs(l1 - l2) + 1e-3), l1 + l2 - 1e-4)
        al = math.degrees(math.acos(max(-1.0, min(1.0, (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)))))
        line = _ang(d_vec)
        g1 = _wrap((line - al if self.front else line + al) - _ang(self.v1))
        Kp = self.S + _rx(self.v1, g1)
        g2 = g1 + _wrap(_ang(Ft - Kp) - _ang(self.v2) - g1)
        return g1, g2

    def stand(self, T, g4, g3):
        """Local angles with the sole at T (the parent's rest frame) and the hoof at angle g4; the
        pastern at g3, or for g3=None (front legs) whatever angle keeps the knee straight."""
        Ct = T - _rx(self.v4, g4)
        if g3 is None:
            best = None
            for c3 in np.linspace(-75.0, 30.0, 211):
                dd = float(np.linalg.norm((Ct - _rx(self.v3, c3) - self.S)[1:]))
                err = abs(dd - (self.l1 + self.l2) * 0.9995)
                if best is None or err < best[0]:
                    best = (err, c3)
            g3 = best[1]
        Ft = Ct - _rx(self.v3, g3)
        g1, g2 = self.ik(Ft)
        return (g1, g2 - g1, _wrap(g3 - g2), _wrap(g4 - g3)), Ft

    def fetlock(self, g1, g2):
        return self.S + _rx(self.v1, g1) + _rx(self.v2, g2)


def plant(sk, pose, legs, sink=0.0):
    """`pose` with the legs in `legs` ({leg: world point of the sole, or None for its rest print})
    standing flat on the ground there; the hind fetlocks sink by `sink` degrees."""
    out = dict(pose)
    G, P = pose_frames(sk, pose)
    for leg, tgt in legs.items():
        L = LegGeo(sk, leg)
        tgt = L.sole if tgt is None else v3(tgt)
        par = sk.parent[L.names[0]]
        T = sk.gpos[par] + G[par].T @ (tgt - P[par])
        yax = G[par][:, 1]
        p = math.degrees(math.atan2(yax[2], yax[1]))
        a, _ = L.stand(T, -p, None if L.front else -sink - p)
        out.update({n: (float(x), 0, 0) for n, x in zip(L.names, a)})
    return out


def root_at(sk, pose, anchor, world):
    """`pose` with the root moved so that the rest-space point `anchor` (on the horse's body) is at `world`."""
    R = euler_deg(*pose.get("horse", (0, 0, 0)))
    root = sk.gpos["horse"]
    off = v3(world) - root - R @ (v3(anchor) - root)
    return merge(pose, {"root": tuple(float(x) for x in off)})


class HorseGait:
    """Locomotion cycle of the horse (gait "walk" or "gallop").

    Every leg spends `duty` of the cycle on the ground, starting at its phase offset. While it is down
    its hoof stays flat and planted while the body passes over it at `speed` m/s: the leg is solved
    with IK (shoulder-knee-fetlock in front, hip-hock-fetlock behind; the knee gives forwards, the hock
    folds back) with the fetlock sinking under the load. In the air the leg folds and reaches forward
    along authored curves. The body pitches, the neck nods and the tail swings with the stride; the
    exporter grounds the cycle on the planted hooves (glb.ground_frames) and measures the speed."""

    WALK = dict(phases={"back_L": 0.0, "front_L": 0.25, "back_R": 0.5, "front_R": 0.75}, duty=0.62, crouch=0.035,
                sink=10.0, fetlock=62.0, lift_f=0.2, lift_h=0.15, pitch=0.8, nod=(4.0, 3.0), flight=0.0,
                hind_fwd=0.1)
    GALLOP = dict(phases={"back_L": 0.0, "back_R": 0.11, "front_L": 0.33, "front_R": 0.45}, duty=0.23,
                  crouch=0.08, sink=24.0, fetlock=100.0, lift_f=0.46, lift_h=0.36, pitch=3.0,
                  nod=(10.0, 7.0), flight=0.07, hind_fwd=0.12)

    def __init__(self, length, gait="gallop", speed=8.0, **kw):
        self.length, self.gait, self.speed = length, gait, speed
        self.p = dict(self.WALK if gait == "walk" else self.GALLOP, **kw)
        self.curves = None
        self.bind(None)

    # -- body motion (cycle fraction u) ------------------------------------------------------------
    def pitch(self, u):
        """Nose-down pitch of the body (deg, X > 0): the forehand drops as the front legs land."""
        P = self.p
        if self.gait == "walk":
            return P["pitch"] * math.sin(4 * math.pi * (u - 0.3))
        return P["pitch"] * math.sin(2 * math.pi * (u - 0.32))

    def flex(self, u):
        """Flex of the loin (horse_hind X): the hindquarters reach under in the gallop's gathered phase."""
        if self.gait == "walk":
            return 0.0
        return -2.5 * math.cos(2 * math.pi * (u - 0.85))

    # -- the stride, solved for the skeleton -----------------------------------------------------
    def bind(self, skel):
        sk = skel or horse_skeleton()
        P = self.p
        D = self.speed * P["duty"] * self.length
        self.D = D
        root = sk.gpos["horse"]
        hind_piv = sk.gpos["horse_hind"]
        duty = P["duty"]
        self.curves = {}
        for leg, end, s in LEGS:
            L = LegGeo(sk, leg)
            front = L.front
            off = P["phases"][leg]

            def frame(u):
                """Body pitch + loin flex at cycle time u, and the maps ground <-> the leg's parent frame."""
                pitch = self.pitch(u)
                flex = 0.0 if front else self.flex(u)

                def to_par(q):
                    q = _rx(q - root, -pitch) + root
                    return q if front else _rx(q - hind_piv, -flex) + hind_piv

                def to_ground(q):
                    q = q if front else _rx(q - hind_piv, flex) + hind_piv
                    return _rx(q - root, pitch) + root
                return pitch + flex, to_par, to_ground

            samples, F_ground = [], {}
            n = 7
            for i in range(n):  # stance: the hoof flat and planted, the body passing over it
                f = i / (n - 1)
                u = (off + f * duty) % 1.0
                par, to_par, to_ground = frame(u)
                T = to_par(v3(L.sole[0], P["crouch"], L.sole[2] + D * (0.5 - f) + (-0.03 if front else P["hind_fwd"])))
                g3 = None if front else -P["sink"] * math.sin(math.pi * f) ** 0.8 - par
                a, Ft = L.stand(T, -par, g3)
                if i in (0, n - 1):  # where the fetlock really is (the IK stretches for an unreachable target)
                    F_ground[i] = to_ground(L.fetlock(a[0], a[0] + a[1]))
                samples.append((f * duty, a))
            a_on, a_off = samples[0][1], samples[-1][1]
            F_on, F_off = F_ground[0], F_ground[n - 1]
            # swing: the fetlock travels forward on an arc while the fetlock and the hoof fold back
            H = P["lift_f"] if front else P["lift_h"]
            curl3, curl4 = P["fetlock"], 24.0
            m = 9
            for i in range(1, m):
                w = i / m
                u = (off + duty + w * (1 - duty)) % 1.0
                par, to_par, to_ground = frame(u)
                k = 0.5 - 0.5 * math.cos(math.pi * w)
                Fg = F_off + (F_on - F_off) * k + v3(0, H * math.sin(math.pi * w) ** 0.9 * (1.15 - 0.3 * w), 0)
                g1, g2 = L.ik(to_par(Fg))
                bell = math.sin(math.pi * min(1.0, w / 0.85)) ** 0.8
                a3 = (a_off[2] * (1 - k) + a_on[2] * k) * (1 - bell) + curl3 * bell
                a4 = (a_off[3] * (1 - k) + a_on[3] * k) * (1 - bell) + curl4 * bell
                samples.append((duty + w * (1 - duty), (g1, g2 - g1, a3, a4)))
            self.curves[leg] = [periodic_curve([(t, float(a[j])) for t, a in samples]) for j in range(4)]
        return self

    def leg_phase(self, leg, t):
        return ((t / self.length) - self.p["phases"][leg]) % 1.0

    # -- the overlay -----------------------------------------------------------------------------
    def __call__(self, bone, t):
        u = (t / self.length) % 1.0
        for leg, end, s in LEGS:
            if bone.endswith(s) and bone.startswith(end):
                names = leg_names(leg)
                if bone in names:
                    w = self.leg_phase(leg, t)
                    return (self.curves[leg][names.index(bone)](w), 0, 0)
        P = self.p
        nod_n, nod_h = P["nod"]
        if self.gait == "walk":
            ph = 4 * math.pi * (u - 0.05)
            sway = math.sin(2 * math.pi * (u - 0.1))
            if bone == "horse":
                return (self.pitch(u), 1.2 * sway, -1.3 * sway)
            if bone == "horse_hind":
                return (0, -1.5 * sway, 1.0 * sway)
            if bone == "horse_neck":
                return (nod_n * math.sin(ph), -2.0 * sway, 0)
            if bone == "horse_head":
                return (-nod_h * math.sin(ph - 0.6), 1.0 * sway, 0)
            if bone == "tail_1":
                return (0, 7 * math.sin(2 * math.pi * (u - 0.3)), 0)
            if bone == "tail_2":
                return (0, 9 * math.sin(2 * math.pi * (u - 0.45)), 0)
            return None
        ph = 2 * math.pi * u
        if bone == "horse":
            return (self.pitch(u), 0, 1.2 * math.sin(ph - 0.6))
        if bone == "horse_hind":
            return (self.flex(u), 0, 0)
        if bone == "horse_neck":
            return (nod_n * math.sin(ph - 1.9), 0, 0)
        if bone == "horse_head":
            return (-nod_h * math.sin(ph - 2.5), 0, 0)
        if bone == "tail_1":
            return (6 * math.sin(ph - 0.5), 0, 0)
        if bone == "tail_2":
            return (8 * math.sin(ph - 1.2), 0, 0)
        return None

    # -- ground contact for the exporter ---------------------------------------------------------
    def stance(self, t):
        out = []
        for leg, end, s in LEGS:
            if self.leg_phase(leg, t) < self.p["duty"] + 1e-6:
                out.append(f"{end}_paw_{s}")
        return out

    def lift(self, t):
        """Height of the body in the gallop's flight (no hoof down): an arc between the last front lift
        off and the next hind landing."""
        fl = self.p["flight"]
        if not fl:
            return 0.0
        u = (t / self.length) % 1.0
        P = self.p
        u0 = (P["phases"]["front_R"] + P["duty"]) % 1.0
        u1 = 1.0 + P["phases"]["back_L"]
        x = (u - u0) % 1.0
        span = (u1 - u0) % 1.0 or 1.0
        return fl * math.sin(math.pi * x / span) if x < span else 0.0


# ---------------------------------------------------------------------------
# Animations
# ---------------------------------------------------------------------------

WALK_LEN, WALK_SPEED = 1.1, 1.5
GALLOP_LEN, GALLOP_SPEED = 0.6, 8.0


def hleg(leg, upper=0.0, lower=0.0, pastern=0.0, paw=0.0):
    """Pose of one leg ("front_L", "back_R", ...): the four joints' X angles."""
    return dict(zip(leg_names(leg), ((upper, 0, 0), (lower, 0, 0), (pastern, 0, 0), (paw, 0, 0))))


HSTAND = merge(HORSE_ZERO, {"root": (0, 0, 0), "horse_neck": (-4, 0, 0), "horse_head": (6, 0, 0),
                            "tail_1": (6, 0, 0), "tail_2": (-4, 0, 0)})


def horse_idle_overlay(length):
    """Standing: breathing, a slow swish of the tail, the head turning to look about, weight resting
    on one hind leg (the other cocked on its toe)."""
    w1, w2 = periodic(length, 1), periodic(length, 2)

    def f(bone, t):
        if bone == "horse":
            return (0.4 * math.sin(w2 * t), 0, 0)
        if bone == "horse_neck":
            return (2.0 * math.sin(w1 * t + 0.4), 4.0 * math.sin(w1 * t), 0)
        if bone == "horse_head":
            return (-2.0 * math.sin(w1 * t + 1.2), 5.0 * math.sin(w1 * t - 0.5), 2.0 * math.sin(w1 * t))
        if bone == "tail_1":
            return (0, 10 * math.sin(w1 * t), 0)
        if bone == "tail_2":
            return (0, 16 * math.sin(w1 * t - 1.0), 0)
        return None
    return f


def horse_base_anims(S=HSTAND, gallop=None):
    """idle, walk and gallop on a base pose S (the riderless horse's stance, or with its rider);
    gallop: more of the base pose for the gallop (the rider's charge)."""
    A = []
    rest = merge(S, hleg("back_R", -4, -10, 20, -6))  # resting the right hind on its toe
    a = Anim("idle", 2.4, rest, loop=True)
    a.overlay(horse_idle_overlay(2.4))
    A.append(a)
    a = Anim("walk", WALK_LEN, S, loop=True)
    a.overlay(HorseGait(WALK_LEN, "walk", WALK_SPEED))
    A.append(a)
    a = Anim("gallop", GALLOP_LEN, merge(S, {"horse_neck": (6, 0, 0), "horse_head": (-6, 0, 0), "tail_1": (34, 0, 0),
                                             "tail_2": (12, 0, 0)}, gallop or {}), loop=True)
    a.overlay(HorseGait(GALLOP_LEN, "gallop", GALLOP_SPEED))
    A.append(a)
    return A


HIP = v3(0, 1.3, -0.55) * HORSE_K        # between the hip joints (a rest-space anchor for the root)
WITHERS = v3(0, 1.4, 0.55) * HORSE_K


def fold(leg, upper, lower, pastern, paw=12.0):
    return hleg(leg, upper, lower, pastern, paw)


def rear_poses(sk, S):
    """Key poses of rearing up on the hind legs, pawing with the forelegs, and coming down."""
    up = merge(S, {"horse": (-40, 0, 0), "horse_hind": (10, 0, 0), "horse_neck": (20, 0, 0), "horse_head": (-16, 0, 0),
                   "tail_1": (-14, 0, 0), "tail_2": (-6, 0, 0)},
               fold("front_L", -72, 96, 52), fold("front_R", -56, 112, 62))
    up = root_at(sk, up, HIP, HIP + v3(0, -0.16, 0.12))
    up = plant(sk, up, {"back_L": v3(0.17, 0, -0.66), "back_R": v3(-0.17, 0, -0.62)}, sink=14)
    paw = merge(up, {"horse": (-44, 0, 2), "horse_head": (-10, 6, 0), "horse_neck": (16, -4, 0)},
                fold("front_L", -50, 112, 60), fold("front_R", -78, 90, 48))
    paw = plant(sk, root_at(sk, paw, HIP, HIP + v3(0, -0.17, 0.12)),
                {"back_L": v3(0.17, 0, -0.66), "back_R": v3(-0.17, 0, -0.62)}, sink=16)
    paw2 = merge(paw, {"horse": (-41, 0, -2), "horse_head": (-16, -6, 0), "horse_neck": (20, 4, 0)},
                 fold("front_L", -76, 92, 50), fold("front_R", -52, 110, 58))
    paw2 = plant(sk, root_at(sk, paw2, HIP, HIP + v3(0, -0.165, 0.12)),
                 {"back_L": v3(0.17, 0, -0.66), "back_R": v3(-0.17, 0, -0.62)}, sink=15)
    gather = plant(sk, root_at(sk, merge(S, {"horse": (5, 0, 0), "horse_neck": (-10, 0, 0), "horse_head": (12, 0, 0)}),
                                HIP, HIP + v3(0, -0.07, 0.03)),
                   {"back_L": None, "back_R": None, "front_L": None, "front_R": None}, sink=8)
    land = merge(S, {"horse": (4, 0, 0), "horse_neck": (6, 0, 0), "horse_head": (6, 0, 0), "tail_1": (10, 0, 0)})
    land = plant(sk, root_at(sk, land, HIP, HIP + v3(0, -0.05, 0.1)),
                 {"back_L": v3(0.17, 0, -0.66), "back_R": v3(-0.17, 0, -0.62), "front_L": v3(0.165, 0, 0.98),
                  "front_R": v3(-0.165, 0, 0.92)}, sink=10)
    return gather, up, paw, paw2, land


def lying_horse(sk, S, gr):
    """Lying on its left side (+X down), legs out, the head on the ground."""
    pose = merge(S, {"horse": (0, 0, -86), "horse_hind": (0, 0, -3), "horse_neck": (-6, 0, -30),
                     "horse_head": (8, 0, -20), "tail_1": (30, 0, -20), "tail_2": (10, 0, -10)},
                 fold("front_L", -18, 34, 18, 6), fold("front_R", -36, 20, 10, 6),
                 fold("back_L", 14, -26, 16, 6), fold("back_R", 30, -14, 8, 4))
    return gr.pose(pose)


def death_keys(sk, S, gr):
    """Shot down: rears back from the blow, the forelegs buckle onto the knees, then the horse rolls
    onto its left side, kicks once and lies still."""
    jolt = merge(S, {"horse": (-9, 0, 0), "horse_neck": (-14, 8, 0), "horse_head": (-12, 10, 0), "tail_1": (-6, 0, 0)},
                 fold("front_L", -24, 40, 30), fold("front_R", -12, 24, 22))
    jolt = plant(sk, root_at(sk, jolt, HIP, HIP + v3(0, -0.04, -0.06)), {"back_L": None, "back_R": None}, sink=8)
    kneel = merge(S, {"horse": (16, 0, -6), "horse_neck": (6, -6, 0), "horse_head": (14, -10, 0), "tail_1": (-4, 0, 0)},
                  fold("front_L", 34, 108, 20, 8), fold("front_R", 30, 112, 24, 8))
    kneel = plant(sk, root_at(sk, kneel, HIP, HIP + v3(0, -0.06, 0.0)), {"back_L": None, "back_R": None}, sink=10)
    kneel = gr.pose(kneel)
    tip = merge(kneel, {"horse": (10, 0, -44), "horse_hind": (0, 0, -6), "horse_neck": (-4, 0, -22),
                        "horse_head": (10, 0, -12)},
                fold("front_L", 10, 70, 30, 8), fold("front_R", -6, 60, 20, 8),
                fold("back_L", 20, -40, 20, 8), fold("back_R", 6, -30, 20, 8))
    tip = gr.pose(tip)
    dead = lying_horse(sk, S, gr)
    kick = merge(dead, fold("front_R", -60, 30, 20, 6), fold("back_R", 46, -8, 10, 4))
    kick = gr.pose(kick)
    return jolt, kneel, tip, dead, kick


def horse_rear_death(sk, S, gr, A):
    gather, up, paw, paw2, land = rear_poses(sk, S)
    a = Anim("rear", 0.8, S)
    a.key(0.1, gather, "smooth").key(0.32, up, "out").key(0.44, paw, "smooth").key(0.54, paw2, "smooth")
    a.key(0.7, land, "in").key(0.8, S, "smooth")
    A.append(a)
    jolt, kneel, tip, dead, kick = death_keys(sk, S, gr)
    a = Anim("death", 2.0, S)
    a.key(0.16, jolt, "out").key(0.55, kneel, "in").key(0.62, gr.pose(merge(kneel, {"horse_head": (24, -10, 0)})),
                                                         "out")
    a.key(1.0, tip, "in").key(1.28, dead, "in").key(1.4, kick, "out").key(1.62, dead, "smooth").key(2.0, dead)
    a.overlay(gr.overlay(a, clamp=True))
    A.append(a)
    return A


def horse_anims():
    sk = horse_skeleton()
    gr = Grounder(build_horse)
    A = horse_base_anims()
    return horse_rear_death(sk, HSTAND, gr, A)


# ---------------------------------------------------------------------------
# The mounted policeman's animations
# ---------------------------------------------------------------------------

REIN_FIST = REIN_END * HORSE_K
RIDER_SEAT = {k: v for k, v in RIDE.items() if k not in HORSE_BONES}
L_POLE = (0.75, -0.35, -0.55)     # the elbows (chest frame): the rein arm's out, down and back
R_POLE = (-0.75, -0.4, -0.5)
# the sabre: fist (chest frame) and blade rotation (chest frame)
SLOPE = dict(fist=(-0.16, -0.04, 0.2), blade=(-118, 12, 0))      # sloped on the right shoulder
CHARGE = dict(fist=(-0.2, 0.1, 0.47), blade=(6, -3, 0))          # pointed ahead at the charge
HIGH = dict(fist=(-0.2, 0.6, 0.12), blade=(-100, 8, 0))          # brandished overhead
LEAN = {"hips": (12, 0, 0), "spine": (10, 0, 0), "chest": (6, 0, 0), "neck": (-10, 0, 0), "head": (-12, 0, 0)}
# lying on his back, as guard_anims' "down" (a riot policeman's knockdown), and dead
LYING_BODY = {"spine": (-5, 0, 0), "chest": (0, 0, 0), "neck": (0, 0, 0), "head": (15, 0, 0),
              "upperarm_L": (-30, 0, 70), "forearm_L": (-30, 0, 0), "hand_L": (0, 0, 0),
              "upperarm_R": (-30, 0, -60), "forearm_R": (-20, 0, 0), "hand_R": (0, 0, 0),
              "thigh_L": (-12, 0, 14), "shin_L": (20, 0, 0), "thigh_R": (-30, 0, -10), "shin_R": (55, 0, 0),
              "foot_L": (0, 0, 0), "foot_R": (0, 0, 0)}
LYING_ROOT, LYING_HIPS, LYING_AIM = v3(0, -0.8, -0.5), (-88, 0, 0), (-40, 70, 0)
DEAD_BODY = merge(LYING_BODY, {"head": (30, 30, 0), "upperarm_L": (-90, 0, 80), "upperarm_R": (-80, 0, -80)})
# Where the rider ends up: a riot policeman in that pose, standing at ORIGIN (the horse's frame) and
# turned HEADING degrees about Y, lies exactly where the thrown rider lies.
FALL_ORIGIN, FALL_HEADING = v3(1.15, 0.0, -0.35), -90.0
DEATH_ORIGIN, DEATH_HEADING = v3(1.55, 0.0, 0.35), -115.0


def on_horse(sk, pose, p):
    """World position in `pose` of the point p (rest space) of the horse's body."""
    G, P = pose_frames(sk, pose)
    return P["horse"] + G["horse"] @ (v3(p) - sk.gpos["horse"])


def blade_rot(d, edge):
    """Rotation of the sabre with its blade along d and its edge towards `edge`."""
    z = normalize(v3(d))
    y = normalize(-v3(edge) + z * float(np.dot(z, v3(edge))))
    return np.column_stack([np.cross(y, z), y, z])


def ride(sk, pose, body=None, fist=SLOPE["fist"], blade=SLOPE["blade"], reins=True, wfist=None, wblade=None):
    """The horse's `pose` with the rider sitting in it: his torso as in `body` (over the seat; the
    thighs keep the legs in the stirrups when the hips tip), the left fist on the reins and the right
    fist at `fist` (chest frame) holding the sabre at the rotation `blade` (chest frame); or the fist
    at `wfist` (the horse's rest frame) with the blade as `wblade` = (direction, edge) there."""
    body = dict(body or {})
    q = merge(pose, RIDER_SEAT, body)
    dh = q["hips"][0] - RIDER_SEAT["hips"][0]
    for s in ("L", "R"):
        if f"thigh_{s}" not in body:
            x, y, z = RIDER_SEAT[f"thigh_{s}"]
            q[f"thigh_{s}"] = (x - dh, y, z)
    G, P = pose_frames(sk, q)
    Gc = G["chest"]
    if reins:
        q.update(arm_ik(sk, q, "L", on_horse(sk, q, REIN_FIST), Gc @ v3(L_POLE)))
    if wfist is None:
        q.update(arm_ik(sk, q, "R", P["chest"] + Gc @ v3(fist), Gc @ v3(R_POLE)))
        q["weapon@aim"] = aim_of(sk, q, Gc @ euler_deg(*blade))
    else:
        q.update(arm_ik(sk, q, "R", on_horse(sk, q, wfist), Gc @ v3(R_POLE)))
        q["weapon@aim"] = aim_of(sk, q, G["horse"] @ blade_rot(*wblade))
    return q


def near_euler(e, ref):
    """The Euler triple (x, y, z) equivalent to e that is nearest to ref (for smooth interpolation)."""
    x, y, z = e
    best = None
    for c in ((x, y, z), (180 - x, y + 180, z + 180)):
        c = tuple(ci + 360 * round((ri - ci) / 360) for ci, ri in zip(c, ref))
        dd = sum((ci - ri) ** 2 for ci, ri in zip(c, ref))
        if best is None or dd < best[0]:
            best = (dd, c)
    return best[1]


def unwrap(a, sk):
    """Re-express every rotation key of `a` as the Euler triple nearest the channel's previous key."""
    prev = {}
    for b in list(sk.names) + ["weapon@aim"]:
        if b in a.base:
            prev[b] = tuple(a.base[b])
    for t, pose, e in sorted(a.keys, key=lambda k: k[0]):
        for b, v in list(pose.items()):
            if b == "root" or b.startswith("scale:") or b not in prev and b not in sk.names and b != "weapon@aim":
                continue
            ref = prev.get(b, (0.0, 0.0, 0.0))
            if b == "weapon@aim":   # stored (y, x, z)
                c = near_euler((v[1], v[0], v[2]), (ref[1], ref[0], ref[2]))
                pose[b] = (c[1], c[0], c[2])
            else:
                pose[b] = near_euler(v, ref)
            prev[b] = pose[b]
    return a


def rider_only(pose):
    return {k: v for k, v in pose.items() if k not in HORSE_BONES and k != "root"}


def horse_only(pose):
    return {k: v for k, v in pose.items() if k in HORSE_BONES or k == "root"}


def sabre_local(sk, pose):
    """The sabre's rotation in the fist ("weapon" channel) that `pose`'s "weapon@aim" amounts to."""
    G, _ = pose_frames(sk, pose)
    return mat_euler(G["hand_R"].T @ G["weapon"])


def lying_at(sk, horse_pose, origin, heading, body):
    """The rider's channels lying on the ground like a riot policeman in `body` (one of guard_anims'
    lying poses) placed at `origin`, turned `heading` (the horse posed in `horse_pose`); returns
    (channels, hips position, hips rotation)."""
    Ry = euler_deg(0, heading, 0)
    F = v3(origin) + Ry @ (v3(C.JOINTS[0][2]) + LYING_ROOT)
    H = Ry @ euler_deg(*LYING_HIPS)
    q = lever_ik(sk, merge(horse_pose, RIDER_SEAT, body), F, H)
    G, _ = pose_frames(sk, q)
    y, x, z = LYING_AIM
    q["weapon"] = mat_euler(G["hand_R"].T @ H @ euler_deg(x, y, z))
    return rider_only(q), F, H


def quat_slerp(A, B, u):
    from glb import mat_to_quat, quat_to_mat, slerp
    return quat_to_mat(slerp(mat_to_quat(A), mat_to_quat(B), u))


class Thrown:
    """Overlay throwing the rider off: from t0 his hips leave the saddle, fly on an arc and land at t1
    at the world point F1 with the world rotation H1, where they stay however the horse moves after
    (the levers "rider_lever", "rider" and the hips are solved every frame). Add it last."""

    def __init__(self, sk, anim, t0, t1, F1, H1, apex=0.3):
        self.sk, self.t0, self.t1, self.F1, self.H1, self.apex = sk, t0, t1, v3(F1), H1, apex
        names = list(sk.names) + ["root"]
        self.tracks = anim.resolved(names)
        self.others = list(anim.overlays)
        self.cache = {}
        G, P = pose_frames(sk, self.pose(t0))
        self.F0, self.H0 = P["hips"], G["hips"]

    def pose(self, t):
        out = {}
        for b, tr in self.tracks.items():
            v = Anim.sample(tr, t)
            for fn in self.others:
                d = fn(b, t)
                if d is not None:
                    v = v + np.array(d)
            out[b] = tuple(float(x) for x in v)
        return out

    def solve(self, t):
        q = self.pose(t)
        u = min(1.0, (t - self.t0) / (self.t1 - self.t0))
        F = self.F0 + (self.F1 - self.F0) * u + v3(0, 4 * self.apex * u * (1 - u), 0)
        H = quat_slerp(self.H0, self.H1, u * u * (3 - 2 * u))
        s = lever_ik(self.sk, q, F, H)
        return {b: np.array(s[b]) - np.array(q.get(b, (0, 0, 0))) for b in LEVERS}

    def __call__(self, bone, t):
        if bone not in LEVERS or t <= self.t0:
            return None
        k = round(t, 5)
        if k not in self.cache:
            self.cache[k] = self.solve(t)
        return tuple(self.cache[k][bone])


def rider_overlay(length, kind):
    """The rider's small motions over the horse's: breathing and looking about (idle), the seat
    following the stride (walk, gallop). The thighs undo the hips so the feet stay in the stirrups."""
    w = periodic(length, 1)
    amp = {"idle": 0.0, "walk": 2.5, "gallop": 5.0}[kind]
    n = 2 if kind == "walk" else 1

    def f(bone, t):
        hx = amp * math.sin(n * w * t)
        if bone == "hips":
            return (hx, 0, 0)
        if bone in ("thigh_L", "thigh_R"):
            return (-hx, 0, 0)
        if bone == "spine":
            return (-0.6 * amp * math.sin(n * w * t + 0.6), 0, (1.2 if kind == "walk" else 0) * math.sin(w * t))
        if bone == "chest":
            return (1.2 * math.sin(2 * w * t) if kind == "idle" else -0.4 * amp * math.sin(n * w * t + 1.0), 0, 0)
        if bone == "head":
            if kind == "idle":
                return (2 * math.sin(w * t + 1.3), 8 * math.sin(w * t + 0.6), 0)
            return (-0.8 * amp * math.sin(n * w * t + 1.2), 0, 0)
        if bone == "neck" and kind == "idle":
            return (0, 4 * math.sin(w * t + 0.3), 0)
        return None
    return f


def planted(sk, pose):
    """`pose` with all four hooves back on their rest prints."""
    return plant(sk, pose, {leg: None for leg, _, _ in LEGS}, sink=10)


def mounted_anims():
    sk = mounted_skeleton()
    grh = Grounder(build_horse)
    S = ride(sk, HSTAND)
    gal = ride(sk, merge(HSTAND, {"horse_neck": (6, 0, 0), "horse_head": (-6, 0, 0)}), LEAN, **CHARGE)
    A = horse_base_anims(S, gallop=rider_only(gal))
    for a, kind in zip(A, ("idle", "walk", "gallop")):
        a.overlay(rider_overlay(a.length, kind))

    # rear: the rider leans into it and brandishes the sabre
    gather, up, paw, paw2, land = rear_poses(sk, HSTAND)
    UP = {"hips": (16, 0, 0), "spine": (16, 0, 0), "chest": (10, 0, 0), "neck": (-8, 0, 0), "head": (-18, 0, 0)}
    a = Anim("rear", 0.8, S)
    a.key(0.1, ride(sk, gather, {"spine": (6, 0, 0)}), "smooth")
    a.key(0.32, ride(sk, up, UP, **HIGH), "out")
    a.key(0.44, ride(sk, paw, UP, fist=(-0.22, 0.64, 0.02), blade=(-112, 14, 0)), "smooth")
    a.key(0.54, ride(sk, paw2, UP, fist=(-0.2, 0.6, 0.16), blade=(-88, 4, 0)), "smooth")
    a.key(0.7, ride(sk, land, {"hips": (-2, 0, 0), "spine": (-6, 0, 0), "head": (6, 0, 0)}), "in")
    a.key(0.8, S, "smooth")
    A.append(a)

    # attack: rises in the saddle, the sabre cocked high, and cuts down on the horse's right
    a = Anim("attack", 1.0, S)
    wind = planted(sk, merge(HSTAND, {"horse": (-2, 0, 0), "horse_neck": (-6, 8, 0), "horse_head": (-4, 6, 0)}))
    a.key(0.3, ride(sk, wind, {"hips": (2, 0, 0), "spine": (-4, -10, -4), "chest": (-6, -16, 0), "head": (-4, 14, 0)},
                    wfist=(-0.3, 2.62, -0.18), wblade=((-0.25, 0.25, -0.93), (0, 1, 0))), "smooth")
    strike = planted(sk, merge(HSTAND, {"horse": (3, 0, -2), "horse_neck": (4, 10, 0), "horse_head": (4, 6, 0)}))
    a.key(0.55, ride(sk, strike, {"hips": (6, 0, 0), "spine": (10, 6, 8), "chest": (4, 8, 4), "neck": (0, 0, -4),
                                  "head": (8, -12, -6)},
                     wfist=(-0.62, 1.84, 0.42), wblade=((-0.42, -0.5, 0.76), (0, -1, 0.3))), "snap")
    a.key(0.72, ride(sk, strike, {"hips": (6, 0, 0), "spine": (12, 10, 10), "chest": (4, 10, 4), "head": (8, -8, -6)},
                     wfist=(-0.52, 1.62, -0.02), wblade=((-0.25, -0.85, -0.46), (0, -0.4, -1))), "out")
    a.key(1.0, S, "smooth")
    a.hit(0.55)
    A.append(a)

    # attack2: rears and brings both forehooves down on whoever is in front, cutting down with them
    stomp = merge(HSTAND, {"horse": (6, 0, 0), "horse_neck": (10, 0, 0), "horse_head": (8, 0, 0), "tail_1": (14, 0, 0)})
    stomp = plant(sk, root_at(sk, stomp, HIP, HIP + v3(0, -0.06, 0.12)),
                  {"back_L": v3(0.17, 0, -0.66), "back_R": v3(-0.17, 0, -0.62), "front_L": v3(0.165, 0, 1.02),
                   "front_R": v3(-0.165, 0, 0.98)}, sink=12)
    a = Anim("attack2", 1.3, S)
    a.key(0.12, ride(sk, gather, {"spine": (6, 0, 0)}), "smooth")
    a.key(0.42, ride(sk, up, UP, **HIGH), "out")
    a.key(0.56, ride(sk, paw, UP, fist=(-0.22, 0.64, 0.02), blade=(-112, 14, 0)), "smooth")
    a.key(0.72, ride(sk, paw2, UP, fist=(-0.26, 0.56, -0.08), blade=(-150, 16, 0)), "smooth")
    a.key(0.95, ride(sk, stomp, merge(LEAN, {"spine": (16, 0, 0)}), fist=(-0.3, -0.15, 0.45), blade=(38, -12, 0)), "in")
    a.key(1.3, S, "smooth")
    a.hit(0.95)
    A.append(a)

    # hit: the horse flinches and tosses its head, the rider is jolted back
    a = Anim("hit", 0.45, S)
    flinch = planted(sk, merge(HSTAND, {"horse": (-4, 0, 3), "horse_neck": (-8, 12, 0), "horse_head": (-14, 8, 0)}))
    a.key(0.08, ride(sk, flinch, {"spine": (-14, 0, 6), "chest": (-8, 0, 0), "head": (-20, 0, 0)},
                     fist=(-0.24, 0.12, 0.1), blade=(-95, 20, 0)), "snap")
    a.key(0.45, S, "smooth")
    A.append(a)

    # fall: the horse shies (a half rear, twisting away to the right) and throws the rider off to the
    # left; he lands on his back and lies there (a riot policeman's "down"), the horse calms down
    w_seat = sabre_local(sk, S)
    S0 = merge({k: v for k, v in S.items() if k != "weapon@aim"}, {"weapon": w_seat})
    a = Anim("fall", 1.6, S0)
    a.sparse = True
    shy = merge(HSTAND, {"horse": (-26, -14, 4), "horse_hind": (6, 0, 0), "horse_neck": (14, -14, 0),
                         "horse_head": (-18, -10, 0), "tail_1": (-10, 0, 0)},
                fold("front_L", -62, 100, 50), fold("front_R", -40, 104, 56))
    shy = root_at(sk, shy, HIP, HIP + v3(-0.05, -0.12, 0.08))
    shy = plant(sk, shy, {"back_L": v3(0.15, 0, -0.68), "back_R": v3(-0.2, 0, -0.6)}, sink=12)
    down = merge(HSTAND, {"horse": (3, -8, 0), "horse_neck": (-10, -12, 0), "horse_head": (-6, -14, 0),
                          "tail_1": (14, 0, 0)})
    down = plant(sk, root_at(sk, down, HIP, HIP + v3(-0.04, -0.04, 0.04)),
                 {"back_L": v3(0.15, 0, -0.68), "back_R": v3(-0.2, 0, -0.6), "front_L": v3(0.05, 0, 0.78),
                  "front_R": v3(-0.3, 0, 0.72)}, sink=10)
    snort = merge(HSTAND, {"horse_neck": (-16, 10, 0), "horse_head": (-10, 16, 4), "tail_1": (20, 0, 0)})
    for t, p, e in ((0.12, horse_only(gather), "smooth"), (0.36, horse_only(shy), "out"),
                    (0.62, horse_only(down), "in"), (0.95, horse_only(planted(sk, merge(snort, {"root": (0, 0, 0)}))), "smooth"),
                    (1.6, horse_only(merge(HSTAND, {"root": (0, 0, 0)})), "smooth")):
        a.key(t, p, e)
    lie, F1, H1 = lying_at(sk, HSTAND, FALL_ORIGIN, FALL_HEADING, LYING_BODY)
    tumble = {"spine": (-18, 0, -10), "chest": (-10, 0, 0), "neck": (-10, 0, 0), "head": (-16, 0, 0),
              "upperarm_L": (-150, 0, 40), "forearm_L": (-30, 0, 0), "upperarm_R": (-120, 0, -50),
              "forearm_R": (-20, 0, 0), "thigh_L": (-60, 0, 30), "shin_L": (50, 0, 0), "thigh_R": (-20, 0, -30),
              "shin_R": (70, 0, 0), "foot_L": (-10, 0, 0), "foot_R": (-10, 0, 0)}
    a.key(0.2, {"spine": (-12, 0, -6), "chest": (-6, 0, 0), "head": (-14, 0, 0), "upperarm_L": (-60, 0, 30),
                "forearm_L": (-50, 0, 0), "hand_L": (0, 0, 0), "upperarm_R": (-70, 0, -30), "forearm_R": (-40, 0, 0),
                "hand_R": (0, 0, 0), "weapon": w_seat}, "smooth")
    a.key(0.42, merge(RIDER_SEAT, {"spine": (-16, 0, -12), "chest": (-8, 0, -6), "head": (-10, 0, 10),
                                   "upperarm_L": (-110, 0, 50), "upperarm_R": (-100, 0, -40),
                                   "thigh_L": (-40, 0, 40), "thigh_R": (-46, 0, -20)}), "smooth")
    a.key(0.66, tumble, "smooth")
    a.key(0.95, merge(lie, {"head": (-10, 0, 0), "thigh_L": (-50, 0, 14), "shin_L": (60, 0, 0),
                            "thigh_R": (-60, 0, -10), "shin_R": (80, 0, 0), "upperarm_L": (-60, 0, 80),
                            "upperarm_R": (-60, 0, -80)}), "in")
    a.key(1.15, merge(lie, {"head": (20, 0, 0), "thigh_L": (-30, 0, 14), "shin_L": (40, 0, 0)}), "out")
    a.key(1.6, lie, "smooth")
    a.overlay(Thrown(sk, a, 0.4, 0.95, F1, H1, apex=0.35))
    A.append(a)

    # death: the horse is shot down and rolls onto its left side; the rider is flung clear first and
    # lies dead beside it
    jolt, kneel, tip, dead, kick = death_keys(sk, HSTAND, grh)
    a = Anim("death", 2.0, S0)
    a.sparse = True
    for t, p, e in ((0.16, jolt, "out"), (0.55, kneel, "in"), (0.62, grh.pose(merge(kneel, {"horse_head": (24, -10, 0)})), "out"),
                    (1.0, tip, "in"), (1.28, dead, "in"), (1.4, kick, "out"), (1.62, dead, "smooth"), (2.0, dead, "smooth")):
        a.key(t, horse_only(p), e)
    lie, F1, H1 = lying_at(sk, dead, DEATH_ORIGIN, DEATH_HEADING, DEAD_BODY)
    a.key(0.16, {"spine": (-16, 0, 0), "chest": (-8, 0, 0), "head": (-24, 0, 0), "upperarm_L": (-40, 0, 40),
                 "forearm_L": (-60, 0, 0), "hand_L": (0, 0, 0), "upperarm_R": (-60, 0, -40),
                 "forearm_R": (-50, 0, 0), "hand_R": (0, 0, 0), "weapon": w_seat}, "out")
    a.key(0.5, merge(RIDER_SEAT, {"spine": (26, 0, 0), "chest": (14, 0, 0), "head": (-20, 0, 0),
                                  "upperarm_L": (-80, 0, 30), "upperarm_R": (-80, 0, -30),
                                  "thigh_L": (-30, 0, 40), "thigh_R": (-40, 0, -20)}), "smooth")
    a.key(0.75, tumble, "smooth")
    a.key(1.0, merge(lie, {"head": (-10, 0, 0), "thigh_L": (-50, 0, 14), "shin_L": (60, 0, 0),
                           "upperarm_L": (-100, 0, 80)}), "in")
    a.key(1.2, merge(lie, {"head": (40, 20, 0)}), "out")
    a.key(2.0, lie, "smooth")
    a.overlay(grh.overlay(a, clamp=True))
    a.overlay(Thrown(sk, a, 0.5, 1.0, F1, H1, apex=0.25))
    A.append(a)
    return [unwrap(a, sk) for a in A]
