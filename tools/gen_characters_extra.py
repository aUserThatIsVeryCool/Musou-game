"""More characters of "Red Banner": the guard dog, Directorate riot police, the Iron Guard duelist
and two foundry workers (geometry + animations).

Same conventions as gen_characters.py (glTF space, characters face +Z, +X is the character's LEFT,
Y is up, Euler angles in degrees with R = Ry @ Rx @ Rz). For the dog's legs, X < 0 swings a leg
forward and X > 0 backward; the jaw opens with X > 0 and the tail lifts backwards with X > 0.
"""
import math

import numpy as np

import gen_characters as C
from gen_characters import (LEGS_NEUTRAL, LEGS_SQUAT, Body, _spow, axis_frame, blade_sec, breathe_overlay, buckle,
                            collar, flat_cap, frame, make_skeleton, merge, neckerchief, periodic, place, pouch,
                            run_overlay, shoulder_boards, soldier_stance, stand_collar, sweep_arm, torso_strap,
                            tunic_skirt, weapon_origin)
from glb import Anim, Skeleton, evaluate_pose, normalize, rot_x, v3


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def loft_c(b: Body, rings, col, joint, mat="cloth", cap0=False, cap1=False):
    """Body.loft with one colour per quad: col(band, seg, centre) -> palette name."""
    R = [[b.sc(p) for p in r] for r in rings]
    nr, ns = len(R), len(R[0])
    Cn = [sum(r) / ns for r in R]
    J = b.J(joint)
    T = [[(R[i][(j + 1) % ns] - R[i][(j - 1) % ns], R[min(i + 1, nr - 1)][j] - R[max(i - 1, 0)][j])
          for j in range(ns)] for i in range(nr)]
    sgn = 0.0
    for i in range(nr):
        A = sum((np.cross(R[i][j] - Cn[i], R[i][(j + 1) % ns] - Cn[i]) for j in range(ns)), v3(0, 0, 0))
        sgn += float(np.dot(A, Cn[min(i + 1, nr - 1)] - Cn[max(i - 1, 0)]))
    sgn = 1.0 if sgn >= 0 else -1.0
    N = []
    for i in range(nr):
        row = []
        for j in range(ns):
            ta, tb = T[i][j]
            if np.linalg.norm(ta) < 1e-7:  # pole
                n = R[i][j] - Cn[i - 1 if i > 0 else 1]
            else:
                n = np.cross(ta, tb) * sgn
            row.append(normalize(n))
        N.append(row)
    for i in range(nr - 1):
        for j in range(ns):
            k = (j + 1) % ns
            pts = [R[i][j], R[i][k], R[i + 1][k], R[i + 1][j]]
            nrm = [N[i][j], N[i][k], N[i + 1][k], N[i + 1][j]]
            c = col(i, j, sum(pts) / 4)
            if sgn < 0:
                pts, nrm = pts[::-1], nrm[::-1]
            b.g.poly(pts, c, J, mat, normals=nrm)
    if cap0:
        b.g._oriented(R[0], Cn[0] - Cn[1], col(0, 0, Cn[0]), J, mat)
    if cap1:
        b.g._oriented(R[-1], Cn[-1] - Cn[-2], col(nr - 2, 0, Cn[-1]), J, mat)


def oball(b: Body, c, radii, R, color, joint, mat="cloth", rings=4, segs=8, split=None):
    """Smooth ellipsoid rotated by R (e.g. a muscle lying along a bone). split=(f, colour2) paints
    the part beyond f * radius along the local +Y axis in colour2."""
    b.g.push(R, b.sc(c))
    fn = None
    if split:
        lim = split[0] * radii[1] * b.s
        fn = lambda q: split[1] if sum(p[1] for p in q) / len(q) > lim else color
    b.sphere((0, 0, 0), radii, color, joint, mat, rings=rings, segs=segs, smooth=True, colors_fn=fn)
    b.g.pop()


def eball(b: Body, c, radii, R, color, joint, rings=8, segs=14, split=None):
    """Ellipsoid (rotated by R) with exactly the given tessellation: a muscle mass, a paw.
    split=(f, colour2) paints the part beyond f * radius along the local +Y axis in colour2."""
    c, R = v3(c), np.asarray(R)
    rx, ry, rz = radii
    out = [[c + R @ v3(0, -ry, 0)] * segs]
    for i in range(1, rings):
        a = -math.pi / 2 + math.pi * i / rings
        y, k = ry * math.sin(a), math.cos(a)
        out.append([c + R @ v3(rx * k * math.cos(2 * math.pi * j / segs), y, rz * k * math.sin(2 * math.pi * j / segs))
                    for j in range(segs)])
    out.append([c + R @ v3(0, ry, 0)] * segs)
    cols = None
    if split:
        cols = [split[1] if math.sin(-math.pi / 2 + math.pi * (i + 0.5) / rings) > split[0] else color
                for i in range(rings)]
    b.loft(out, color, joint, colors=cols, subdiv=0)


def xring(c, u, w, ru, rw, segs, n=2.2):
    """Superellipse ring around centre c in the plane spanned by u and w."""
    c, u, w = v3(c), v3(u), v3(w)
    return [c + u * ru * _spow(math.cos(a), 2 / n) + w * rw * _spow(math.sin(a), 2 / n)
            for a in (2 * math.pi * j / segs for j in range(segs))]


def path_rings(pts, sections, segs, up=(0, 1, 0), n=2.2):
    """Rings along a polyline; sections[i] = (half width across X, half depth towards `up`)."""
    pts = [v3(p) for p in pts]
    out = []
    for i, p in enumerate(pts):
        d = normalize(pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)])
        u = normalize(np.cross(v3(up), d))  # across
        w = np.cross(d, u)  # towards `up`
        hw, hd = sections[i]
        out.append(xring(p, u, w, hw, hd, segs, n))
    return out


# ---------------------------------------------------------------------------
# Guard dog
# ---------------------------------------------------------------------------

DOG_JOINTS = [
    ("hips", None, (0, 0.60, -0.22)),
    ("spine", "hips", (0, 0.61, -0.08)),
    ("chest", "spine", (0, 0.61, 0.10)),
    ("neck", "chest", (0, 0.66, 0.29)),
    ("head", "neck", (0, 0.855, 0.425)),
    ("jaw", "head", (0, 0.822, 0.455)),
    ("tail_1", "hips", (0, 0.625, -0.375)),
    ("tail_2", "tail_1", (0, 0.505, -0.455)),
]
for _s, _x in (("L", 0.086), ("R", -0.086)):
    DOG_JOINTS += [
        (f"front_upper_{_s}", "chest", (_x, 0.545, 0.262)),
        (f"front_lower_{_s}", f"front_upper_{_s}", (_x, 0.36, 0.19)),
        (f"front_paw_{_s}", f"front_lower_{_s}", (_x, 0.088, 0.2)),
        (f"back_upper_{_s}", "hips", (_x, 0.555, -0.25)),
        (f"back_lower_{_s}", f"back_upper_{_s}", (_x, 0.36, -0.16)),
        (f"back_paw_{_s}", f"back_lower_{_s}", (_x, 0.158, -0.318)),
    ]

DOG_BONES = [j[0] for j in DOG_JOINTS]

FUR, SADDLE, TAN, MASK = "hair", "black", "wood", "black"

# body sections: (z, top y, bottom y, half width); one list per bone, overlapping
DOG_REAR = [(-0.412, 0.578, 0.578, 0.0), (-0.4, 0.616, 0.536, 0.046), (-0.375, 0.645, 0.505, 0.085),
            (-0.335, 0.66, 0.488, 0.108), (-0.27, 0.668, 0.482, 0.12), (-0.2, 0.672, 0.486, 0.117),
            (-0.135, 0.672, 0.488, 0.108), (-0.07, 0.674, 0.47, 0.107)]
DOG_MID = [(-0.15, 0.669, 0.49, 0.103), (-0.08, 0.673, 0.468, 0.108), (0.0, 0.68, 0.435, 0.117),
           (0.08, 0.69, 0.405, 0.125)]
DOG_FRONT = [(-0.02, 0.677, 0.44, 0.113), (0.06, 0.688, 0.408, 0.126), (0.14, 0.7, 0.388, 0.131),
             (0.22, 0.712, 0.382, 0.129), (0.29, 0.703, 0.396, 0.12), (0.34, 0.678, 0.43, 0.104),
             (0.375, 0.64, 0.47, 0.08), (0.395, 0.596, 0.505, 0.046), (0.402, 0.556, 0.556, 0.0)]
DOG_HEAD = [(0.362, 0.852, 0.852, 0.0), (0.382, 0.905, 0.8, 0.05), (0.41, 0.93, 0.79, 0.071),
            (0.445, 0.937, 0.792, 0.079), (0.48, 0.927, 0.8, 0.073), (0.51, 0.905, 0.807, 0.056),
            (0.545, 0.889, 0.811, 0.044), (0.59, 0.876, 0.814, 0.038), (0.63, 0.866, 0.816, 0.032),
            (0.655, 0.858, 0.819, 0.026), (0.668, 0.842, 0.842, 0.0)]
DOG_JAW = [(0.425, 0.832, 0.776, 0.058), (0.48, 0.824, 0.782, 0.048), (0.54, 0.82, 0.79, 0.038),
           (0.6, 0.819, 0.796, 0.03), (0.632, 0.818, 0.801, 0.022), (0.646, 0.81, 0.81, 0.0)]


def dog_ring(z, ytop, ybot, hw, segs=12, n=2.3):
    cy, hh = (ytop + ybot) / 2, (ytop - ybot) / 2
    return [v3(hw * _spow(math.cos(a), 2 / n), cy + hh * _spow(math.sin(a), 2 / n), z)
            for a in (2 * math.pi * j / segs for j in range(segs))]


def _seg_sin(j, segs):
    return math.sin(2 * math.pi * (j + 0.5) / segs)


def sec_at(rows, z):
    """(top, bottom, half width) of a section list at depth z."""
    for a, c in zip(rows, rows[1:]):
        if a[0] <= z <= c[0]:
            f = (z - a[0]) / (c[0] - a[0])
            return tuple(a[i] + (c[i] - a[i]) * f for i in (1, 2, 3))
    return rows[-1][1:]


def surf_x(rows, y, z, n=2.2):
    """Half width of a section stack at height y and depth z (the side surface)."""
    t, bt, hw = sec_at(rows, z)
    cy, hh = (t + bt) / 2, max((t - bt) / 2, 1e-6)
    v = min(1.0, abs(y - cy) / hh)
    return hw * (1 - v ** n) ** (1 / n)


def resample(rows, step):
    """Section list (z, top, bottom, half width) resampled every ~step along z with smooth
    monotone splines, so the lofted body has no kinks between the sections."""
    zs = [r[0] for r in rows]
    cols = [[r[i] for r in rows] for i in (1, 2, 3)]
    ms = [C.pchip_slopes(zs, c) for c in cols]
    out = []
    for a, c in zip(rows, rows[1:]):
        n = max(1, int(math.ceil((c[0] - a[0]) / step)))
        for k in range(n):
            z = a[0] + (c[0] - a[0]) * k / n
            out.append((z,) + tuple(C.pchip_at(zs, col, m, z) for col, m in zip(cols, ms)))
    out.append(rows[-1])
    return out


def chain_leg(b: Body, secs, joints, color, colors=None, segs=10, ds=0.042, depth0=None, depth1=None):
    """One continuous leg through the joints of a chain: secs [(point, radius across, radius
    front-back), ...] along the leg, joints [(bone, start point)] - past each start point's plane
    (halfway between the bones' directions) the leg belongs to that bone, so it bends at the joint
    like a limb, not like stacked capsules. colors(f) colours a band at fraction f along the leg."""
    rings, rs = C.axis_rings([(v3(p), rx, rz, 0, 0, 2.1) for p, rx, rz in secs], segs, ds, cap0="round",
                             cap1="round", depth0=depth0 or secs[0][1], depth1=depth1 or secs[-1][1] * 0.8,
                             n_cap=2)
    planes = []
    for i in range(1, len(joints)):
        K = v3(joints[i][1])
        a = normalize(K - v3(joints[i - 1][1]))
        nxt = v3(joints[i + 1][1]) if i + 1 < len(joints) else v3(secs[-1][0])
        bdir = normalize(nxt - K)
        planes.append((K * b.s, normalize(a + bdir), b.J(joints[i][0])))
    j0 = b.J(joints[0][0])

    def jfn(p):
        j = j0
        for K, n, jj in planes:
            if float(np.dot(p - K, n)) >= 0.0:
                j = jj
        return j
    cols = None
    if colors:
        L = rs[-1] - rs[0] if rs[-1] != rs[0] else 1.0
        cols = [colors(((rs[i] + rs[i + 1]) / 2 - rs[0]) / L) for i in range(len(rings) - 1)]
    b.loft(rings, color, jfn, colors=cols, subdiv=0)


def dog_coat(segs, saddle=(-0.41, 0.3), chest_bib=0.3):
    """Black-and-tan colouring: black saddle on the back, dark flanks, tan underside and chest."""
    def col(i, j, c):
        s = _seg_sin(j, segs)
        if s > 0.5 and saddle[0] < c[2] < saddle[1]:
            return SADDLE
        if s < -0.35 or (c[2] > chest_bib and s < 0.2):
            return TAN
        return FUR
    return col


def tuft(b: Body, root, d, length, width, color, joint, centre, bend=(0, -1, 0), curl=0.35, sides=3):
    """Tuft of fur: a flattened, tapering lock from root along d, curling towards `bend`."""
    d, bd = normalize(v3(d)), normalize(v3(bend))
    root = v3(root)
    pts = [root, root + d * length * 0.4, root + normalize(d + bd * curl * 0.6) * length * 0.75,
           root + normalize(d + bd * curl) * length]
    b.lock(pts, [width, width * 0.9, width * 0.55, 0.0], width * 0.35, color, joint, centre=centre, sides=sides,
           span=0.05)


def dog_harness(b: Body, color="brown", fit="steel"):
    """Working harness: a girth strap behind the front legs, a padded saddle on the back with a
    carrying handle and a ring for the lead."""
    rows = resample(DOG_FRONT, 0.03)
    z0, z1 = 0.105, 0.145
    sg = 16

    def ring(z, inf):
        t, bt, hw = sec_at(DOG_FRONT, z)
        return dog_ring(z, t + inf, bt - inf, hw + inf, sg)
    b.loft([ring(z0, 0.0), ring(z0, 0.011), ring(z1, 0.011), ring(z1, 0.0)], color, "chest", subdiv=0)
    # saddle pad over the top of the back, from the girth back over the loin
    pad = []
    for z in (0.01, 0.06, 0.11, 0.16):
        rows_ = DOG_FRONT if z > 0.0 else DOG_MID
        t, bt, hw = sec_at(rows_, z)
        cy, hh = (t + bt) / 2, (t - bt) / 2
        ring_ = []
        for k in range(7):
            a = math.radians(28 + 124 * k / 6)
            ring_.append(v3((hw + 0.016) * C._spow(math.cos(a), 2 / 2.3),
                            cy + (hh + 0.016) * C._spow(math.sin(a), 2 / 2.3), z))
        pad.append(ring_)
    inner = [[v3(p[0] * 0.92, p[1] - 0.012, p[2]) for p in r] for r in pad]
    b.loft(pad, "black", "chest", subdiv=0)
    b.loft([inner[0], pad[0]], "black", "chest", subdiv=0)
    b.loft([pad[-1], inner[-1]], "black", "chest", subdiv=0)
    top = sec_at(DOG_FRONT, 0.085)[0] + 0.018
    b.tube_path([(0, top - 0.004, 0.03), (0, top + 0.05, 0.05), (0, top + 0.058, 0.085), (0, top + 0.05, 0.12),
                 (0, top - 0.004, 0.14)], [0.009] * 5, color, "chest", sides=6)  # handle
    for z in (0.03, 0.14):
        b.rbox((0, top - 0.004, z), (0.03, 0.008, 0.02), fit, "chest", "metal", bevel=0.002)
    b.lathe(v3(0, top + 0.004, -0.01), (0, 0, 1), [(0.008, -0.003), (0.014, -0.003), (0.014, 0.003), (0.008, 0.003)],
            fit, "chest", "metal", sides=8, caps=False)  # lead ring
    for sx in (1, -1):  # buckles where the girth meets the saddle
        t, bt, hw = sec_at(DOG_FRONT, 0.125)
        b.rbox((sx * (hw * 0.86 + 0.012), (t + bt) / 2 + (t - bt) * 0.3, 0.125), (0.006, 0.026, 0.03), fit, "chest",
               "metal", bevel=0.002)


def build_dog():
    sk = dog_skeleton()
    b = Body(sk)
    sg = 16
    # --- body: rump, loin and rib cage on their own bones (overlapping) --------------
    for rows, joint in ((DOG_REAR, "hips"), (DOG_MID, "spine"), (DOG_FRONT, "chest")):
        rings = [dog_ring(z, t, bt, hw, sg) for z, t, bt, hw in resample(rows, 0.03)]
        loft_c(b, rings, dog_coat(sg), joint, cap0=rows[0][3] > 0, cap1=rows[-1][3] > 0)
    # --- neck with a thick ruff, the heavy collar -------------------------------------
    npts = [(0, 0.625, 0.235), (0, 0.66, 0.27), (0, 0.69, 0.3), (0, 0.725, 0.325), (0, 0.76, 0.345),
            (0, 0.795, 0.365), (0, 0.83, 0.382), (0, 0.865, 0.4)]
    nsec = [(0.092, 0.108), (0.089, 0.104), (0.085, 0.1), (0.08, 0.094), (0.074, 0.088), (0.069, 0.082),
            (0.064, 0.076), (0.05, 0.06)]
    nrings = path_rings(npts, nsec, 14, up=(0, 0.6, -0.8))

    def neck_col(i, j, c):  # nape dark, throat tan
        return TAN if _seg_sin(j, 14) < -0.3 else FUR
    loft_c(b, nrings, neck_col, "neck")
    cpts = [v3(0, 0.712, 0.316), v3(0, 0.75, 0.338)]
    d = normalize(cpts[1] - cpts[0])
    u = v3(1, 0, 0)
    w = np.cross(d, u)
    band = []
    for k, (p, inf) in enumerate(((cpts[0], 0.0), (cpts[0], 0.016), (cpts[1], 0.016), (cpts[1], 0.0))):
        band.append(xring(p, u, w, 0.082 + inf, 0.096 + inf, 16, 2.4))
    b.loft(band, "brown", "neck", subdiv=0)
    for k in range(7):  # studs
        a = math.radians(30 + 20 * k)
        p = (cpts[0] + cpts[1]) / 2 + u * 0.1 * math.cos(a) + w * 0.113 * math.sin(a)
        b.ball(p, 0.007, "steel", "neck", "metal", rings=3, segs=6)
    ring_c = (cpts[0] + cpts[1]) / 2 - w * 0.116
    b.lathe(ring_c, d, [(0.012, -0.003), (0.019, -0.003), (0.019, 0.003), (0.012, 0.003)], "steel", "neck",
            "metal", sides=8, caps=False, crease=40)  # D-ring under the throat
    b.rbox((cpts[0] + cpts[1]) / 2 + u * 0.097 - w * 0.02, (0.012, 0.048, 0.03), "steel", "neck", "metal",
           bevel=0.004, rot=np.column_stack([u, d, w]))  # buckle
    # --- head: skull and muzzle, lower jaw on its own bone ---------------------------------
    hrings = [dog_ring(z, t, bt, hw, sg, 2.2) for z, t, bt, hw in resample(DOG_HEAD, 0.022)]

    def head_col(i, j, c):
        s = _seg_sin(j, sg)
        z = c[2]
        if z > 0.505:  # black muzzle (mask), red mouth on the underside
            return "red_dark" if s < -0.75 else MASK
        if s < -0.2 or (z > 0.42 and s < 0.25):  # tan cheeks and throat
            return TAN
        return FUR
    loft_c(b, hrings, head_col, "head")
    jrings = [dog_ring(z, t, bt, hw, 12, 2.2) for z, t, bt, hw in resample(DOG_JAW, 0.03)]

    def jaw_col(i, j, c):
        s = _seg_sin(j, 12)
        if s > 0.6:
            return "red_dark"
        return MASK if c[2] > 0.5 else TAN
    loft_c(b, jrings, jaw_col, "jaw")
    b.ball((0, 0.818, 0.55), (0.024, 0.008, 0.06), "red", "jaw", rings=3, segs=8)  # tongue
    b.ball((0, 0.858, 0.66), (0.021, 0.016, 0.015), "black", "head", rings=4, segs=8)  # nose
    for sx in (1, -1):  # nostrils
        b.ball((sx * 0.008, 0.855, 0.673), (0.005, 0.004, 0.003), "rubber", "head",
               rings=2, segs=6)
    for sx in (1, -1):
        b.cone((sx * 0.023, 0.818, 0.612), (sx * 0.021, 0.797, 0.615), 0.0065, "white", "head", sides=4)  # fangs
        b.cone((sx * 0.019, 0.812, 0.596), (sx * 0.02, 0.834, 0.592), 0.006, "white", "jaw", sides=4)
        ex = surf_x(DOG_HEAD, 0.895, 0.496) - 0.003
        b.ball((sx * ex, 0.895, 0.496), (0.0105, 0.0085, 0.009), "gold_dark", "head", rings=3, segs=8)  # eyes
        b.ball((sx * (ex + 0.003), 0.895, 0.501), (0.0055, 0.0055, 0.005), "black", "head", rings=3, segs=6)
        b.ball((sx * (ex + 0.0045), 0.8985, 0.5035), (0.0018, 0.0018, 0.0012), "white", "head", rings=2,
               segs=4)  # catch light
        b.ball((sx * (ex + 0.0008), 0.9015, 0.4955), (0.0118, 0.0042, 0.0098), MASK, "head", rings=2,
               segs=8)  # heavy upper lid
        b.ball((sx * (ex - 0.0004), 0.8885, 0.4955), (0.0108, 0.0026, 0.0088), MASK, "head", rings=2,
               segs=6)  # lower rim
        bx = surf_x(DOG_HEAD, 0.912, 0.488) - 0.004
        b.ball((sx * bx, 0.912, 0.488), (0.011, 0.006, 0.01), TAN, "head", rings=3, segs=6)  # brow spots
        # erect, pointed ears: a flattened cone, the open side facing forwards
        base = v3(sx * 0.05, 0.918, 0.418)
        tip = v3(sx * 0.074, 1.045, 0.402)
        ax = normalize(tip - base)
        uu = normalize(np.cross(ax, v3(0, 0, 1)))
        ww = np.cross(uu, ax)
        if ww[2] < 0:
            ww = -ww
        rings = [xring(base, uu, ww, 0.036, 0.02, 8), xring(base + (tip - base) * 0.3, uu, ww, 0.033, 0.017, 8),
                 xring(base + (tip - base) * 0.62, uu, ww, 0.023, 0.012, 8),
                 xring(base + (tip - base) * 0.86, uu, ww, 0.011, 0.007, 8), [tip] * 8]

        def ear_col(i, j, c, ww=ww, base=base):
            return "brown_dark" if np.dot(c - base, ww) > 0.006 else FUR
        loft_c(b, rings, ear_col, "head", cap0=True)
    # --- fur: ruff round the neck, cheek tufts, the chest bib, breeches on the thighs --------
    for sx in (1, -1):
        for k, (y, z, ln) in enumerate(((0.79, 0.37, 0.05), (0.75, 0.335, 0.055), (0.71, 0.3, 0.05),
                                        (0.67, 0.27, 0.045))):
            nx = 0.085 - k * 0.0
            tuft(b, (sx * nx, y, z), (sx * 0.5, -0.55, -0.6), ln, 0.028, ("hair", "hair_hi")[k % 2], "neck",
                 centre=(0, y, z + 0.02), bend=(0, -1, -0.3))
        tuft(b, (sx * 0.068, 0.84, 0.44), (sx * 0.7, -0.5, -0.4), 0.04, 0.022, TAN, "head",
             centre=(0, 0.85, 0.45))  # cheeks
        t, bt, hw = sec_at(DOG_FRONT, 0.33)
        tuft(b, (sx * 0.05, 0.47, 0.35), (sx * 0.15, -0.55, -0.8), 0.04, 0.04, TAN, "chest",
             centre=(0, 0.56, 0.25), bend=(0, 0.3, -1), curl=0.5)  # chest bib
        for k, (y, z) in enumerate(((0.5, -0.33), (0.44, -0.32), (0.38, -0.29))):  # breeches
            tuft(b, (sx * 0.098, y, z), (sx * 0.15, -0.7, -0.7), 0.05, 0.03, ("hair", "hair_lo", TAN)[k],
                 f"back_upper_{'L' if sx > 0 else 'R'}", centre=(sx * 0.09, y + 0.02, -0.22), bend=(0, -1, 0))
        for k, (y, z) in enumerate(((0.46, 0.2), (0.41, 0.2))):  # feathering behind the front legs
            tuft(b, (sx * 0.088, y, z), (0, -0.7, -0.7), 0.04, 0.024, ("tan_hi", TAN)[k],
                 f"front_upper_{'L' if sx > 0 else 'R'}", centre=(sx * 0.088, y + 0.02, 0.24), bend=(0, -1, 0))
    tuft(b, (0, 0.45, 0.36), (0, -0.55, -0.8), 0.045, 0.046, "tan_hi", "chest", centre=(0, 0.56, 0.28),
         bend=(0, 0.3, -1), curl=0.5)
    for k, z in enumerate((0.33, 0.28, 0.23)):  # hackles on the nape
        tuft(b, (0, 0.77 - k * 0.03, z), (0, 0.35, -1), 0.05, 0.03, SADDLE if k else "hair_lo", "neck",
             centre=(0, 0.7 - k * 0.03, z + 0.03), bend=(0, -0.4, -1))
    dog_harness(b)
    b.rbox(ring_c + v3(0, -0.03, 0.006), (0.02, 0.026, 0.004), "steel_dark", "neck", "metal",
           bevel=0.003)  # plain tag hanging from the D-ring
    # --- tail: bushy, hanging in a soft curve ---------------------------------------
    b.tube_path([(0, 0.632, -0.36), (0, 0.59, -0.412), (0, 0.515, -0.452)], [0.036, 0.043, 0.047], FUR,
                "tail_1", sides=10, cap0=True)
    b.tube_path([(0, 0.53, -0.448), (0, 0.43, -0.473), (0, 0.335, -0.47), (0, 0.272, -0.45), (0, 0.248, -0.43)],
                [0.047, 0.047, 0.04, 0.026, 0.0], FUR, "tail_2", sides=10, tip=True,
                colors=[FUR, FUR, SADDLE, SADDLE])
    # --- legs --------------------------------------------------------------------
    for s, sx in (("L", 1), ("R", -1)):
        P = lambda n: sk.gpos[f"{n}_{s}"]
        x = P("front_upper")[0]
        sh, el, wr = P("front_upper"), P("front_lower"), P("front_paw")
        # shoulder and upper arm: a flat muscle mass that moves with the leg, dark above, tan below
        R = axis_frame(el - sh, (sx, 0, 0))
        eball(b, sh + (el - sh) * 0.42 + v3(sx * 0.006, 0.02, 0.004), (0.085, 0.15, 0.046), R, FUR,
              f"front_upper_{s}", split=(0.45, TAN), rings=9, segs=14)
        # the leg itself: one continuous loft from the shoulder to the toes, bending at each joint
        toe = v3(x, 0.03, 0.232)
        chain_leg(b, [(sh, 0.055, 0.058), (sh + (el - sh) * 0.5, 0.052, 0.055), (el + v3(0, 0.0, -0.012), 0.047, 0.05),
                      (el + (wr - el) * 0.25, 0.043, 0.042), (el + (wr - el) * 0.8, 0.031, 0.03),
                      (wr, 0.03, 0.03), (wr + (toe - wr) * 0.6, 0.027, 0.026), (toe, 0.026, 0.024)],
                  [(f"front_upper_{s}", sh), (f"front_lower_{s}", el), (f"front_paw_{s}", wr)], TAN,
                  colors=lambda f: FUR if f < 0.22 else TAN)
        eball(b, (x, 0.026, 0.25), (0.034, 0.026, 0.046), np.eye(3), TAN, f"front_paw_{s}", rings=6, segs=10)
        for k in (-1, 0, 1):  # toes and their claws
            b.ball((x + k * 0.014, 0.016, 0.279 - abs(k) * 0.006), (0.011, 0.014, 0.016), "brown_dark",
                   f"front_paw_{s}", rings=3, segs=6)
            b.cone((x + k * 0.015, 0.016, 0.29 - abs(k) * 0.006), (x + k * 0.016, 0.004, 0.302 - abs(k) * 0.006),
                   0.0042, "black", f"front_paw_{s}", sides=4)
        # hind leg: broad thigh merging into the rump, muscular second thigh, hock and paw
        hp, st, hk = P("back_upper"), P("back_lower"), P("back_paw")
        R = axis_frame(st - hp, (sx, 0, 0))
        eball(b, hp + (st - hp) * 0.4 + v3(sx * 0.014, 0.0, -0.05), (0.115, 0.16, 0.052), R, FUR,
              f"back_upper_{s}", split=(0.15, TAN), rings=10, segs=14)
        R = axis_frame(hk - st, (sx, 0, 0))
        eball(b, st + (hk - st) * 0.32 + v3(0, 0.004, -0.02), (0.056, 0.085, 0.042), R, TAN, f"back_lower_{s}",
              rings=7, segs=12)
        toe = v3(x, 0.03, -0.29)
        chain_leg(b, [(hp, 0.062, 0.066), (hp + (st - hp) * 0.5, 0.056, 0.06), (st, 0.05, 0.052),
                      (st + (hk - st) * 0.4, 0.04, 0.043), (hk + v3(0, 0.0, -0.008), 0.03, 0.034),
                      (hk + (toe - hk) * 0.5, 0.028, 0.027), (toe, 0.026, 0.024)],
                  [(f"back_upper_{s}", hp), (f"back_lower_{s}", st), (f"back_paw_{s}", hk)], TAN,
                  colors=lambda f: FUR if f < 0.3 else TAN)
        eball(b, (x, 0.026, -0.272), (0.033, 0.026, 0.044), np.eye(3), TAN, f"back_paw_{s}", rings=6, segs=10)
        for k in (-1, 0, 1):
            b.ball((x + k * 0.014, 0.016, -0.244 + abs(k) * 0.006), (0.011, 0.014, 0.016), "brown_dark",
                   f"back_paw_{s}", rings=3, segs=6)
            b.cone((x + k * 0.015, 0.016, -0.233 + abs(k) * 0.006), (x + k * 0.016, 0.004, -0.221 + abs(k) * 0.006),
                   0.0042, "black", f"back_paw_{s}", sides=4)
    return sk, b.g


# --- dog animations -----------------------------------------------------------------

def _legs(fu=0, fl=0, fp=0, bu=0, bl=0, bp=0, side=None, fz=0, bz=0):
    """Leg pose: front upper/lower/paw and back upper/lower/paw X angles (both sides or one)."""
    out = {}
    for s in ((side,) if side else ("L", "R")):
        out.update({f"front_upper_{s}": (fu, 0, fz), f"front_lower_{s}": (fl, 0, 0), f"front_paw_{s}": (fp, 0, 0),
                    f"back_upper_{s}": (bu, 0, bz), f"back_lower_{s}": (bl, 0, 0), f"back_paw_{s}": (bp, 0, 0)})
    return out


DOG_ZERO = merge({b: (0, 0, 0) for b in DOG_BONES}, {"root": (0, 0, 0)})
DOG_STANCE = merge(DOG_ZERO, {"neck": (8, 0, 0), "head": (-6, 0, 0), "jaw": (4, 0, 0),
                              "tail_1": (14, 0, 0), "tail_2": (-14, 0, 0)})
# lying on its right side (belly towards +X), legs stretched out, head resting on the ground
DOG_LYING = merge(DOG_ZERO, {
    "root": (-0.04, -0.455, -0.02), "hips": (0, 0, 88), "spine": (0, 0, 0), "chest": (0, 0, 2),
    "neck": (22, -14, 0), "head": (-6, -12, 0), "jaw": (10, 0, 0), "tail_1": (42, 0, -12), "tail_2": (10, 0, -8),
    **_legs(-14, -6, 8, 12, 10, -12, side="L", fz=-16, bz=-14),
    **_legs(-24, -10, 12, 22, 16, -18, side="R", fz=4, bz=4)})


def dog_skeleton():
    sk = Skeleton()
    for name, parent, pos in DOG_JOINTS:
        sk.add(name, parent, pos)
    return sk


class Grounder:
    """Measures the lowest vertex of a rigidly skinned model in a pose, to put feet / paws / a body
    lying on its side exactly on the ground."""

    def __init__(self, build):
        self.sk, geo = build()
        arrs = geo.arrays()
        self.pos = np.concatenate([a[0] for a in arrs.values()]).astype(np.float64)
        self.jnt = np.concatenate([a[3] for a in arrs.values()])

    def low(self, anim, t):
        sk = self.sk
        tracks = anim.resolved(list(sk.names))
        local, off = evaluate_pose(sk, tracks, anim.overlays, t)
        G, P, low = {}, {}, 1e9
        for ji, bn in enumerate(sk.names):
            p = sk.parent[bn]
            if p is None:
                G[bn], P[bn] = local[bn], sk.gpos[bn] + off
            else:
                G[bn] = G[p] @ local[bn]
                P[bn] = P[p] + G[p] @ sk.local(bn)
            m = self.jnt == ji
            if m.any():
                low = min(low, float(((self.pos[m] - sk.gpos[bn]) @ G[bn][1] + P[bn][1]).min()))
        return low

    def pose(self, pose, lift=0.0):
        """`pose` with its root height corrected so that the lowest point is `lift` above the ground."""
        h = self.low(Anim("_", 1.0, pose), 0.0)
        r = pose.get("root", (0, 0, 0))
        return merge(pose, {"root": (r[0], r[1] - h + lift, r[2])})

    def overlay(self, anim, lift=lambda t: 0.0, n=48, clamp=False):
        """Root height overlay keeping the lowest point on the ground (plus `lift`, e.g. flight phases);
        clamp=True only lifts the model where it would sink into the ground."""
        L = anim.length
        hs = [self.low(anim, L * i / n) for i in range(n + 1)]

        def f(bone, t):
            if bone != "root":
                return None
            x = min(n - 1e-9, max(0.0, t / L * n))
            i = int(x)
            h = -(hs[i] + (hs[i + 1] - hs[i]) * (x - i))
            return (0, max(0.0, h) if clamp else h + lift(t), 0)
        return f


def dog_gallop(length, amp_f=44, amp_b=40):
    """Galloping overlay: front and hind legs in antiphase (gathered / extended flight), the right
    pair slightly behind the left, the spine flexing with the stride."""
    w = periodic(length, 1)

    def f(bone, t):
        ph = w * t
        flex = math.cos(ph - math.pi)  # +1 gathered, -1 extended
        for s, lag in (("L", 0.0), ("R", 0.55)):
            pf = ph - lag
            pb = ph - math.pi - lag
            swf = max(0.0, -math.sin(pf))
            swb = max(0.0, -math.sin(pb))
            if bone == f"front_upper_{s}":
                return (-amp_f * math.cos(pf) + 10, 0, 0)
            if bone == f"front_lower_{s}":
                return (-30 * swf + 6 * max(0.0, math.cos(pf)), 0, 0)
            if bone == f"front_paw_{s}":
                return (105 * swf ** 0.7 - 16 * max(0.0, math.cos(pf)), 0, 0)
            if bone == f"back_upper_{s}":
                return (-amp_b * math.cos(pb) - 2, 0, 0)
            if bone == f"back_lower_{s}":
                return (55 * swb - 12 * max(0.0, -math.cos(pb)), 0, 0)
            if bone == f"back_paw_{s}":
                return (-65 * swb + 26 * max(0.0, -math.cos(pb)), 0, 0)
        if bone == "hips":
            return (-8 * flex, 0, 0)
        if bone == "spine":
            return (6 * flex, 0, 0)
        if bone == "chest":
            return (5 * flex, 0, 0)
        if bone == "neck":
            return (-4 * flex, 0, 0)
        if bone == "tail_1":
            return (6 * math.sin(ph), 0, 0)
        if bone == "tail_2":
            return (10 * math.sin(ph - 1.0), 0, 0)
        if bone == "jaw":
            return (4 * math.sin(2 * ph), 0, 0)
        return None
    return f


def dog_anims():
    A = []
    S = DOG_STANCE
    gr = Grounder(build_dog)
    G = lambda *poses, lift=0.0: gr.pose(merge(S, *poses), lift)
    LY = gr.pose(DOG_LYING)

    a = Anim("idle", 1.6, S, loop=True)  # alert stance, panting, slow wag
    wp = periodic(1.6, 4)
    wt = periodic(1.6, 1)

    def idle_ov(bone, t):
        if bone == "jaw":
            return (12 + 7 * math.sin(wp * t), 0, 0)
        if bone == "chest":
            return (1.2 * math.sin(wp * t), 0, 0)
        if bone == "root":
            return (0, 0.004 * math.sin(wp * t) - 0.004, 0)
        if bone == "tail_1":
            return (0, 14 * math.sin(wt * t), 0)
        if bone == "tail_2":
            return (0, 18 * math.sin(wt * t - 0.9), 0)
        if bone == "head":
            return (2 * math.sin(wp * t + 1.0), 7 * math.sin(wt * t + 0.5), 0)
        return None
    a.overlay(idle_ov)
    A.append(a)

    run = merge(S, {"root": (0, 0, 0), "neck": (24, 0, 0), "head": (-16, 0, 0), "jaw": (16, 0, 0),
                    "tail_1": (58, 0, 0), "tail_2": (8, 0, 0)})
    a = Anim("run", 0.45, run, loop=True)
    a.overlay(dog_gallop(0.45))
    wr = periodic(0.45, 2)
    a.overlay(gr.overlay(a, lambda t: 0.035 * max(0.0, math.cos(wr * t)) ** 2))  # two flight phases
    A.append(a)

    # lunge bite: crouch, leap, snap the jaw shut on the target, land and recover
    a = Anim("attack", 0.8, S)
    crouch = G({"root": (0, 0, -0.08), "hips": (4, 0, 0), "spine": (-3, 0, 0), "chest": (2, 0, 0),
                "neck": (30, 0, 0), "head": (-22, 0, 0), "jaw": (18, 0, 0), "tail_1": (40, 0, 0),
                "tail_2": (0, 0, 0)}, _legs(28, -42, 18, -22, 38, -22))
    leap = G({"root": (0, 0, 0.34), "hips": (-12, 0, 0), "spine": (4, 0, 0), "chest": (2, 0, 0),
              "neck": (14, 0, 0), "head": (-10, 0, 0), "jaw": (42, 0, 0), "tail_1": (62, 0, 0),
              "tail_2": (10, 0, 0)}, _legs(-72, 8, -14, 48, -22, 38), lift=0.1)
    bite = G(leap, {"root": (0, 0, 0.46), "hips": (-4, 0, 0), "head": (6, 0, 0), "jaw": (0, 0, 0)},
             _legs(-50, -10, 10, 30, -5, 10), lift=0.05)
    land = G({"root": (0, 0, 0.48), "hips": (5, 0, 0), "spine": (-2, 0, 0), "chest": (0, 0, 0),
              "neck": (26, 8, 0), "head": (6, 10, 0), "jaw": (0, 0, 0), "tail_1": (40, 0, 0),
              "tail_2": (-6, 0, 0)}, _legs(-8, -30, 18, -30, 42, -24))
    shake = G(land, {"neck": (18, -8, 0), "head": (2, -10, 0), "root": (0, 0, 0.4)})
    a.key(0.16, crouch, "out").key(0.3, leap, "out").key(0.35, bite, "snap").key(0.5, land, "in")
    a.key(0.62, shake, "smooth").key(0.8, S, "smooth")
    a.hit(0.35)
    a.overlay(gr.overlay(a, clamp=True))
    A.append(a)

    a = Anim("bark", 0.7, S)  # two sharp barks, front legs braced
    brace = {"root": (0, 0, -0.02), "neck": (-6, 0, 0), "tail_1": (48, 0, 0), "tail_2": (-4, 0, 0),
             **_legs(fu=-12, fl=4, fp=-6, bu=6, bl=4, bp=-4)}
    open1 = G(brace, {"neck": (-18, 0, 0), "head": (-26, 0, 0), "jaw": (42, 0, 0), "root": (0, 0, 0.045),
                      "chest": (-7, 0, 0), "spine": (-3, 0, 0)}, lift=0.012)
    shut = G(brace, {"neck": (0, 0, 0), "head": (10, 0, 0), "jaw": (2, 0, 0), "root": (0, 0, -0.025),
                     "chest": (3, 0, 0)})
    a.key(0.08, open1, "snap").key(0.2, shut, "out").key(0.32, open1, "snap").key(0.45, shut, "out")
    a.key(0.7, S, "smooth")
    A.append(a)

    a = Anim("hit", 0.35, S)  # yelp and flinch away
    a.key(0.06, G({"root": (0, 0, -0.09), "hips": (0, 8, -4), "chest": (-6, -8, 6), "neck": (-14, 16, 0),
                   "head": (-14, 18, 10), "jaw": (24, 0, 0), "tail_1": (-14, 0, 0), "tail_2": (-10, 0, 0),
                   **_legs(fu=-14, fl=0, fp=0, bu=10, bl=10, bp=-8)}), "snap")
    a.key(0.35, S, "smooth")
    A.append(a)

    a = Anim("knockdown", 0.6, S)  # thrown up and back, lands on its side
    a.key(0.14, G({"root": (0, 0, -0.14), "hips": (-18, 0, 24), "spine": (4, 0, 0), "chest": (6, 0, 4),
                   "neck": (-10, -10, 0), "head": (-16, -10, 0), "jaw": (26, 0, 0), "tail_1": (30, 0, -20),
                   **_legs(-40, -20, 30, 30, 30, -30, side="L"), **_legs(-30, -30, 40, 20, 40, -40, side="R")},
                  lift=0.08), "out")
    a.key(0.42, LY, "in")
    a.key(0.5, merge(LY, {"root": tuple(LY["root"][i] + (0, 0.025, 0)[i] for i in range(3))}), "out")
    a.key(0.6, LY, "in")
    a.overlay(gr.overlay(a, clamp=True))
    A.append(a)

    a = Anim("down", 1.6, LY, loop=True)  # lying on its side, breathing
    wd = periodic(1.6, 2)
    a.overlay(lambda bone, t: (0, 0, 1.5 * math.sin(wd * t)) if bone == "chest" else
              ((6 * math.sin(wd * t), 0, 0) if bone == "jaw" else None))
    A.append(a)

    a = Anim("getup", 0.6, LY)  # rolls onto its chest and scrambles up
    a.key(0.25, gr.pose(merge(DOG_ZERO, {"root": (0, 0, -0.02), "hips": (0, 0, 22), "chest": (0, 0, -6),
                                         "neck": (6, -6, 0), "head": (6, 0, 0), "tail_1": (30, 0, 0),
                                         **_legs(-40, -60, 60, -60, 90, -60, side="L"),
                                         **_legs(-30, -50, 50, -50, 80, -50, side="R")})), "out")
    a.key(0.42, G({"root": (0, 0, 0.02), "hips": (0, 0, 4), **_legs(-10, -20, 18, -30, 40, -20)}), "smooth")
    a.key(0.6, S, "smooth")
    a.overlay(gr.overlay(a, clamp=True))
    A.append(a)

    # launched: tumbling sideways with the legs flailing
    air = merge(DOG_ZERO, {"root": (0, 0.0, 0), "hips": (-20, 0, 50), "neck": (-6, -10, 0), "head": (-14, 0, 0),
                           "jaw": (26, 0, 0), "tail_1": (40, 0, -20), "tail_2": (12, 0, 0),
                           **_legs(-30, -20, 30, 20, 30, -30)})
    a = Anim("air", 0.6, air, loop=True)
    wa = periodic(0.6, 1)

    def air_ov(bone, t):
        ph = wa * t
        if bone == "hips":
            return (8 * math.sin(ph), 0, 26 * math.sin(ph + 0.6))
        k = {"front_upper_L": 0.0, "front_upper_R": 2.2, "back_upper_L": 3.6, "back_upper_R": 1.2}.get(bone)
        if k is not None:
            return (34 * math.sin(2 * ph + k), 0, 0)
        k = {"front_paw_L": 0.0, "front_paw_R": 2.2, "back_paw_L": 3.6, "back_paw_R": 1.2}.get(bone)
        if k is not None:
            return (26 * math.sin(2 * ph + k + 1.0) * (1 if bone.startswith("front") else -1), 0, 0)
        if bone == "tail_1":
            return (0, 20 * math.sin(2 * ph), 0)
        return None
    a.overlay(air_ov)
    A.append(a)

    a = Anim("death", 1.0, S)  # yelp, legs buckle, rolls onto its side and goes limp
    a.key(0.12, G({"root": (0, 0, -0.06), "hips": (-6, 0, 0), "neck": (-18, 0, 0), "head": (-20, 6, 0),
                   "jaw": (30, 0, 0), "tail_1": (-10, 0, 0), **_legs(fu=-16, bu=8)}), "out")
    a.key(0.45, gr.pose(merge(DOG_ZERO, {"root": (0, 0, -0.04), "hips": (6, 0, 16), "spine": (0, 0, 4),
                                         "chest": (6, 0, 6), "neck": (28, -8, 0), "head": (14, -8, 0),
                                         "jaw": (16, 0, 0), "tail_1": (20, 0, -10), "tail_2": (0, 0, 0),
                                         **_legs(30, -70, 50, -50, 90, -50)})), "in")
    dead = gr.pose(merge(DOG_LYING, {"neck": (30, -20, 0), "head": (6, -16, 0), "jaw": (14, 0, 0),
                                     "tail_1": (46, 0, -18)}))
    a.key(0.82, dead, "in")
    a.key(0.9, merge(dead, {"root": tuple(dead["root"][i] + (0, 0.02, 0)[i] for i in range(3))}), "out")
    a.key(1.0, dead, "in")
    a.overlay(gr.overlay(a, clamp=True))
    A.append(a)
    return A


# ---------------------------------------------------------------------------
# Directorate riot police
# ---------------------------------------------------------------------------

def long_baton(b: Body):
    """Long riot baton: knob pommel with a wrist strap, rubber grip, guard ring, steel-capped shaft."""
    o = C.weapon_origin(b)
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    Z = (0, 0, 1)
    b.revolve(W(-0.16), Z, [(0.0, 0.0), (0.02, 0.003), (0.027, 0.01), (0.029, 0.024), (0.02, 0.034)], "black",
              "weapon", segs=12)
    b.revolve(W(-0.13), Z, [(0.021, 0.0), (0.026, 0.02), (0.026, 0.22), (0.021, 0.24)], "black", "weapon",
              segs=10)  # rubber grip
    collar(b, o, 0.112, 0.036, 0.02, "steel_dark", sides=12)
    b.revolve(W(0.128), Z, [(0.027, 0.0), (0.025, 0.6), (0.028, 0.606), (0.028, 0.636), (0.015, 0.65), (0.0, 0.652)],
              "charcoal", "weapon", segs=10, colors=["charcoal", "steel", "steel", "steel", "steel"])
    b.strap([W(-0.16), W(-0.19, 0.004, -0.045), W(-0.16, 0.006, -0.085)], 0.012, 0.004, "leather", "weapon",
            outs=[(1, 0, 0)] * 2)


def gas_canister(b: Body, c, axis, joint, r=0.022, h=0.1):
    """Olive gas canister with a yellow band, a steel cap and the striker lever."""
    ax = normalize(v3(axis))
    base = v3(c) - ax * h / 2
    b.revolve(base, ax, [(0.0, 0.0), (r * 0.8, 0.0015), (r, 0.006), (r, h * 0.55), (r * 1.03, h * 0.58),
                         (r * 1.03, h * 0.72), (r * 0.7, h * 0.8), (0.0, h)], "army", joint, segs=8,
              colors=["army", "army", "army", "yellow", "yellow", "steel_dark", "steel_dark"])


def riot_visor(b: Body, base, r, a0, a1, y0, y1, flare, color, joint, segs=8, thick=0.007):
    """Face shield: part of a cone around the vertical axis through base, wider at the bottom."""
    rings = []
    for i in range(segs + 1):
        a = math.radians(a0 + (a1 - a0) * i / segs)
        d = v3(math.sin(a), 0, math.cos(a))
        rt, rb = r, r + flare
        rings.append([base + d * (rt + thick) + v3(0, y1, 0), base + d * (rb + thick) + v3(0, y0, 0),
                      base + d * rb + v3(0, y0, 0), base + d * rt + v3(0, y1, 0)])
    b.loft(rings, color, joint, "metal", cap0=True, cap1=True, subdiv=0)


def armour_ring(b: Body, s, part, t, k, h, color, sides=8, gap=0.004):
    """Rigid armour band round a limb from fraction t, h long: it follows the limb's section with
    its edges turned in to meet the limb, so it reads as solid even end-on."""
    c0, c1 = b.limb_sec(s, part, 0.0, k)[0], b.limb_sec(s, part, 1.0, k)[0]
    L = float(np.linalg.norm(c1 - c0))
    b.limb_band(s, part, t, t + h / L, color, k, gap=gap, lip=min(gap, 0.008), mat="metal")


def build_riot_police(weapon=None):
    """weapon: fn(body) drawing the weapon on bone "weapon" (default the long baton)."""
    sk = make_skeleton()
    b = Body(sk)
    U, V, A = "denim", "uniform", "charcoal"  # padded uniform, quilted vest, armour plates
    b.torso(V, V, U, width=1.18, depth=1.18)
    b.limbs(U, U, "black", U, U, "black", arm_r=1.18, leg_r=1.14, tread_r=1.12, boot_top=0.34, boot="laced", cuff=A,
            thigh_r=1.06)
    tunic_skirt(b, U, length=0.85, w=1.16, d=1.16)
    # quilted vest: raised seams across the front and the back
    for y, j in ((1.12, "spine"), (1.25, "chest"), (1.37, "chest")):
        b.band(y - 0.01, y + 0.01, 0.01, "uniform_dark", j, segs=14)
    # moulded chest and back protectors strapped over the vest
    plate = [(-0.14, 1.2), (0.14, 1.2), (0.17, 1.3), (0.165, 1.42), (0.09, 1.47), (-0.09, 1.47), (-0.165, 1.42),
             (-0.17, 1.3)]
    b.applique(plate, A, "chest", inflate=0.018, thick=0.03, mat="metal")
    b.applique(plate, A, "chest", inflate=0.018, thick=0.026, side=-1, mat="metal")
    stand_collar(b, V, r=0.082, h=0.07, y=1.47)  # padded throat guard
    # belt, buckle, pouches and the gas-grenade satchel on the left hip
    b.band(0.99, 1.045, 0.016, "black", "spine")
    buckle(b, 1.017, "steel_dark", "spine", 0.02, w=0.05, h=0.042)
    pouch(b, -0.13, 0.99, "black", "spine", 0.02, w=0.07, h=0.06, d=0.04)
    b.rbox((0.232, 0.93, 0.02), (0.07, 0.16, 0.2), "army", "hips", bevel=0.018)
    b.box((0.27, 0.975, 0.02), (0.012, 0.075, 0.21), "olive_dark", "hips")
    gas_canister(b, (0.236, 1.03, 0.05), (0, 1, 0), "hips", r=0.022, h=0.07)
    # bandolier from the right shoulder to the left hip, carrying three canisters
    torso_strap(b, -0.12, 1.46, 0.15, 1.07, 0.04, "olive_dark", inflate=0.014, n=3)
    for t in (0.22, 0.45, 0.68):
        x, y = -0.12 + 0.27 * t, 1.46 - 0.39 * t
        p, R = b.on(x, y, 1, 0.034)
        gas_canister(b, p + R[:, 2] * 0.006, R @ normalize(v3(-0.25, 1, 0)), "chest" if y > 1.22 else "spine")
    # armour: layered shoulder plates, elbow cops, forearm guards, knee cups and long shin guards
    for s, sx in (("L", 1), ("R", -1)):
        ua = b.P(f"upperarm_{s}") / b.s
        ax = normalize(v3(sx * 0.5, 1, 0))
        for k, col, dy in ((1.0, A, 0.0), (0.88, "gunmetal", -0.066)):  # big shoulder plate over a lower lame
            b.revolve(ua + v3(sx * 0.008, -0.006 + dy, 0), ax,
                      [(0.112 * k, -0.09), (0.122 * k, -0.08), (0.126 * k, -0.054), (0.122 * k, -0.01),
                       (0.102 * k, 0.034), (0.07 * k, 0.062), (0.035 * k, 0.076), (0.0, 0.079)], col,
                      f"upperarm_{s}", "metal", segs=14)
        armour_ring(b, s, "upperarm", 0.27, 1.18, 0.09, "gunmetal", sides=8, gap=0.016)
        fa, hd = b.P(f"forearm_{s}") / b.s, b.P(f"hand_{s}") / b.s
        b.ball(fa + v3(0, 0.0, -0.034), (0.058, 0.058, 0.046), A, f"forearm_{s}", "metal", rings=3, segs=7)
        armour_ring(b, s, "forearm", 0.18, 1.18, 0.15, A, sides=7, gap=0.014)
        sh = b.P(f"shin_{s}") / b.s
        b.ball(sh + v3(0, 0.004, 0.056), (0.074, 0.084, 0.044), A, f"shin_{s}", "metal", rings=3, segs=8)
        b.visor_strip(v3(sh[0], 0, 0.004), 0.09, -64, 64, 0.15, 0.44, A, f"shin_{s}", thick=0.014, segs=8,
                      smooth=True)
    # gas-masked head: steel helmet with a dark face shield, padded neck curtain
    b.neck_head("rubber", face=False, ears=False, segs=10, top=1.772, neck_r=1.12)
    hs = b.hs
    fb = v3(0, 1.598, hs.z(0, 1.598) - 0.008)
    fax = normalize(v3(0, -0.75, 1))
    b.revolve(fb, fax, [(0.03, 0.0), (0.036, 0.012), (0.034, 0.03)], "rubber", "head", segs=12)
    b.revolve(fb + fax * 0.026, fax, [(0.036, 0.0), (0.04, 0.004), (0.04, 0.042), (0.036, 0.046), (0.0, 0.05)],
              "filter", "head", "metal", segs=12, colors=["steel_dark", "filter", "steel_dark", "black"])
    base = v3(0, 1.7, -0.012)
    b.revolve(base, (0, 1, 0), [(0.128, -0.076), (0.136, -0.072), (0.143, -0.05), (0.145, 0.02), (0.135, 0.08),
                                (0.106, 0.13), (0.056, 0.157), (0.0, 0.163)], "steel", "head", "metal", segs=20)
    b.revolve(base, (0, 1, 0), [(0.143, -0.022), (0.148, -0.018), (0.148, -0.002), (0.143, 0.002)], "red", "head",
              segs=20)  # red band
    b.rbox(base + v3(0, 0.145, -0.03), (0.026, 0.03, 0.17), "steel_dark", "head", "metal", bevel=0.01,
           rot=rot_x(-0.32))  # crest ridge
    riot_visor(b, base, 0.153, -72, 72, -0.088, 0.05, 0.02, "window", "head", segs=12)
    b.visor_strip(base, 0.153, -74, 74, 0.046, 0.062, "black", "head", mat="cloth", thick=0.01, segs=12, smooth=True)
    for sx in (1, -1):  # visor pivots
        b.lathe(base + v3(sx * 0.146, 0.02, -0.004), (sx, 0, 0), [(0.02, 0.0), (0.02, 0.012), (0.0, 0.016)],
                "steel_dark", "head", "metal", sides=6, caps=False, crease=40)
    b.sheet([(1.64, 0, -0.012, 0.136, 0.136, 196, 344), (1.53, 0, -0.03, 0.138, 0.13, 200, 340)], U, "head",
            thick=0.012, segs=6, top=True)
    gauntlets(b, "black", r=0.06, length=0.08)
    (weapon or long_baton)(b)
    return sk, b.g


# ---------------------------------------------------------------------------
# The duelist: an Iron Guard fencing officer
# ---------------------------------------------------------------------------

def fencing_saber(b: Body):
    """Straight, slim fencing saber with a steel bell guard and knuckle bow (edge towards -Y)."""
    o = weapon_origin(b)
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    Z = (0, 0, 1)
    b.revolve(W(-0.1), Z, [(0.013, 0.0), (0.017, 0.02), (0.0175, 0.1), (0.015, 0.17)], "black", "weapon", segs=10)
    for z in (-0.045, 0.02):
        collar(b, o, z, 0.019, 0.005, "steel")
    b.revolve(W(-0.137), Z, [(0.0, 0.0), (0.012, 0.006), (0.017, 0.02), (0.013, 0.037)], "steel", "weapon",
              "metal", segs=10)
    # bell guard: a shallow cup opening towards the hand, offset towards the knuckles
    b.lathe(W(0.106, 0, -0.012), (0, 0, -1), [(0.0, -0.002), (0.026, 0.004), (0.045, 0.017), (0.052, 0.034),
                                             (0.047, 0.036), (0.04, 0.02), (0.022, 0.009), (0.0, 0.004)],
            "steel", "weapon", "metal", sides=10, caps=False, crease=60)
    pts = [W(0.074, 0, -0.06), W(0.03, 0, -0.068), W(-0.04, 0, -0.064), W(-0.1, 0, -0.046), W(-0.128, 0, -0.018)]
    outs = [(0, -1, 0.3), (0, -1, 0), (0, -1, -0.3), (0, -0.6, -1)]
    b.strap(pts, 0.011, 0.005, "steel", "weapon", outs=outs, mat="metal")
    # slim straight blade
    st = [(0.1, 0.027, 0.0075), (0.4, 0.024, 0.007), (0.75, 0.018, 0.006), (0.93, 0.012, 0.0045)]
    rings = [place(o, t, blade_sec(-w / 2, w / 2, th, back_th=0.6), u=(0, 1, 0), v=(1, 0, 0)) for t, w, th in st]
    rings.append([W(0.99, 0, 0.001)] * len(rings[0]))
    b.loft(rings, "steel", "weapon", "metal", smooth=False, cap0=True)


def build_duelist():
    S = 1.03
    sk = make_skeleton(scale=S)
    b = Body(sk, scale=S)
    COAT, FACING = "charcoal", "black"
    b.torso(COAT, COAT, COAT, width=0.95, depth=0.96)
    b.limbs(COAT, COAT, "white", "black", "black", "black", arm_r=0.95, leg_r=0.94, boot_top=0.47, cuff=FACING)
    # long coat to below the knees, flaring wide, with a black hem
    b.skirt([(1.05, 0.076, 0.086, 0.1, 0.106), (0.94, 0.086, 0.104, 0.122, 0.13), (0.7, 0.098, 0.118, 0.136, 0.144),
             (0.4, 0.108, 0.134, 0.154, 0.162)], COAT, hem=FACING, hem_h=0.036)
    stand_collar(b, FACING, h=0.054)
    for sx in (1, -1):
        # black lapels, a double row of silver buttons
        lapel = [(sx * 0.02, 1.26), (sx * 0.09, 1.36), (sx * 0.135, 1.47), (sx * 0.062, 1.5), (sx * 0.036, 1.46)]
        b.applique(lapel[::sx], FACING, "chest", inflate=0.003, thick=0.013)
        for y, j in ((1.1, "spine"), (1.19, "spine"), (1.28, "chest")):
            b.button(sx * 0.058, y, "steel", j, 0.0085)
        # red-and-black collar tabs with a silver pip
        a = sx * 0.62
        d = v3(math.sin(a), 0, math.cos(a))
        F = frame(d + v3(0, 0.38, 0), (0, 1, 0))
        p = v3(0, 1.526, -0.012) + d * 0.094
        b.rbox(p, (0.036, 0.036, 0.006), "red", "chest", bevel=0.002, rot=F)
        b.box(p + F @ v3(0, 0, 0.003), (0.01, 0.032, 0.004), "black", "chest", rot=F)
        b.ball(p + F @ v3(sx * 0.011, 0.006, 0.004), (0.005, 0.005, 0.003), "steel", "chest", "metal", rings=2, segs=6)
    shoulder_boards(b, "steel", pip="red", mat="metal", w=0.95)
    # red silk sash round the waist, knotted on the left hip, tails hanging over the coat
    b.band(0.985, 1.075, 0.02, "red", "spine")
    p, R = b.on(0.12, 1.02, 1, 0.03)
    b.ball(p, (0.03, 0.03, 0.022), "red", "spine", rings=4, segs=8)
    for dx, l in ((-0.012, 0.2), (0.02, 0.16)):
        q, Rq = b.on(0.12 + dx, 0.99, 1, 0.032)
        b.strap([q, q + v3(dx * 0.3, -l * 0.5, 0.008), q + v3(dx * 0.6, -l, 0.01)], 0.04, 0.007, "red", "thigh_L",
                outs=[Rq[:, 2]], widths=[0.032, 0.04, 0.042])
    # silver aiguillette from the right shoulder to the lapel
    for pts in (((-0.15, 1.475), (-0.142, 1.39), (-0.112, 1.34), (-0.072, 1.37)),
                ((-0.156, 1.465), (-0.152, 1.35), (-0.118, 1.29), (-0.072, 1.35))):
        cord = [b.on(x, y, 1, 0.014)[0] for x, y in pts]
        b.tube_path(cord, [0.0045] * len(cord), "steel", "chest", "metal", sides=6)
    q = b.on(-0.07, 1.35, 1, 0.016)[0]
    b.capsule(q, q + v3(0.004, -0.06, 0.004), 0.005, 0.006, "steel", "chest", "metal", sides=5, rings=1)
    # breast badge
    p, R = b.on(0.09, 1.38, 1, 0.012)
    b.ball(p, (0.017, 0.017, 0.006), "steel", "chest", "metal", rings=2, segs=8)
    b.ball(p + R @ v3(0, 0, 0.004), (0.008, 0.008, 0.004), "red", "chest", rings=2, segs=6)
    # head: young, clean-shaven, slicked dark hair, a duelling scar, white-topped peaked cap
    b.neck_head("skin", jaw=0.97, brows="hair", eyes="iris_blue", lips="skin_dark", brow=(-0.0012, 0.0012, 0.95))
    b.hair_cap("hair", front=1.772, side=1.685, back=1.62, thick=0.007, rows=3, ridges=0.35, jag=0.002,
               twist=-0.1)
    hs = b.hs
    a0, a1 = v3(0.05, 1.69, hs.z(0.05, 1.69) + 0.001), v3(0.058, 1.648, hs.z(0.058, 1.648) + 0.001)
    b.seg(a0, a1, 0.004, 0.002, "skin_dark", "head", out=normalize(v3(0.5, 0, 1)))
    b.peaked_cap("white", "black", "black", "steel", piping="red", top_r=0.142, h=0.118)
    fencing_saber(b)
    return sk, b.g


# ---------------------------------------------------------------------------
# Foundry workers (civilian skeleton and animation set)
# ---------------------------------------------------------------------------

def gauntlets(b: Body, color, r=0.056, length=0.075):
    """Flared leather glove cuffs over the wrists, following the forearm and opening towards the elbow."""
    for s in ("L", "R"):
        c0, c1 = b.limb_sec(s, "forearm", 0.0)[0], b.limb_sec(s, "forearm", 1.0)[0]
        L = float(np.linalg.norm(c1 - c0))
        rx = b.limb_sec(s, "forearm", 0.95)[4]
        b.limb_band(s, "forearm", 1.03 - length / L, 1.05, color, gap=0.004, lip=0.004,
                    grow0=max(0.008, r - rx - 0.004), grow=0.003)


def boot_cuffs(b: Body, color, top, r=0.071):
    """Turned-down cuffs round the tops of the boots."""
    for s in ("L", "R"):
        x = b.P(f"foot_{s}")[0] / b.s
        b.revolve((x, top - 0.035, -0.01), (0, 1, 0), [(r * 0.9, -0.002), (r * 0.98, 0.004), (r * 1.02, 0.028),
                                                         (r * 0.97, 0.036), (r * 0.88, 0.037)],
                  color, f"shin_{s}", segs=b.res("leg"))


def build_worker(variant=0, armed=False):
    """0: foundry hand in a blue boiler suit and flat cap, sleeves rolled up, sooty face;
    1: furnace man in a heavy leather apron with welding goggles pushed up and a scarf.
    armed: the same man as district militia, with what came to hand (a pipe wrench / a furnace bar)."""
    sk = make_skeleton()
    b = Body(sk)
    if variant == 0:
        SUIT = "denim"
        b.torso(SUIT, SUIT, SUIT, width=1.04)
        b.limbs(SUIT, "skin", "leather", SUIT, SUIT, "brown_dark", arm_r=1.06, leg_r=1.04, boot_top=0.26, worn=True,
                boot="laced", rolled=SUIT, thigh_r=1.04)
        gauntlets(b, "leather")
        C.shirt_collar(b, SUIT, open_=0.04)
        # button placket, chest pocket, belt, knee patches of the overall
        b.patch(0.0, 1.135, 0.034, 0.25, SUIT, "spine", inflate=0.0, thick=0.006)
        b.patch(0.0, 1.35, 0.034, 0.2, SUIT, "chest", inflate=0.0, thick=0.006)
        for y, j in ((1.13, "spine"), (1.24, "spine"), (1.34, "chest"), (1.43, "chest")):
            b.button(0.0, y, "steel", j, 0.0075, inflate=0.006)
        b.pocket(0.085, 1.37, 0.075, 0.08, SUIT, SUIT, "chest", inflate=0.0, button=None)
        b.band(1.0, 1.045, 0.012, "black", "spine")
        buckle(b, 1.022, "steel", "spine", 0.016, w=0.044, h=0.036)
        # a red rag in the back pocket
        p, R = b.on(0.08, 0.96, -1, 0.012)
        b.strap([p, p + v3(0.004, -0.07, -0.012), p + v3(0.014, -0.14, -0.01)], 0.05, 0.008, "red_dark", "hips",
                outs=[R[:, 2]], widths=[0.036, 0.05, 0.044])
        b.neck_head("skin", jaw=1.1, brows="hair", eyes="iris_blue", brow=(0.0, 0.001, 1.15))
        C.stubble(b, "stubble")
        b.hair_cap("hair", front=1.77, side=1.68, back=1.62, thick=0.007, rows=3, ridges=0.2)
        hs = b.hs
        # soot: irregular smudges on the cheeks, chin and brow, a darker smear where a glove wiped the forehead
        smudges = (([(0.036, 1.662), (0.05, 1.676), (0.068, 1.672), (0.074, 1.654), (0.06, 1.642), (0.042, 1.648)],
                    "skin_dark"),
                   ([(-0.034, 1.67), (-0.046, 1.68), (-0.064, 1.672), (-0.07, 1.656), (-0.05, 1.652)], "skin_dark"),
                   ([(0.0, 1.61), (0.016, 1.622), (0.04, 1.616), (0.044, 1.6), (0.02, 1.596)], "skin_dark"),
                   ([(-0.05, 1.738), (-0.02, 1.752), (0.03, 1.754), (0.046, 1.742), (0.0, 1.736)], "skin_dark"),
                   ([(-0.03, 1.744), (0.0, 1.75), (0.03, 1.749), (0.0, 1.742)], "charcoal"),
                   ([(0.046, 1.664), (0.06, 1.668), (0.068, 1.66), (0.054, 1.656)], "charcoal"))
        for outline, c in smudges:
            C.face_decal(b, outline, "skin_dark_crease" if c == "charcoal" else "skin_crease")
        flat_cap(b, "charcoal")
    else:
        b.torso("grey", "grey", "charcoal", width=1.08, depth=1.06)
        b.limbs("grey", "grey", "leather", "charcoal", "charcoal", "black", arm_r=1.1, leg_r=1.06, boot_top=0.3,
                worn=True, boot="laced")
        gauntlets(b, "leather", r=0.064, length=0.1)
        boot_cuffs(b, "brown_dark", 0.3)
        ts = b.ts
        # heavy leather apron: bib, waist, and a long skirt in two halves that follow the thighs
        A = "brown"
        b.panel([(1.06, -0.15, 0.15), (1.155, -0.15, 0.15), (1.25, -0.146, 0.146)], A, "spine", 0.006, 0.012, nx=4)
        b.panel([(1.22, -0.146, 0.146), (1.33, -0.136, 0.136), (1.44, -0.124, 0.124)], A, "chest", 0.006, 0.012,
                nx=4)
        w0, d0 = ts.at(1.04)[1], ts.at(1.04)[2]
        b.sheet([(1.07, 0, 0.0, w0 + 0.014, d0 + 0.014, 24, 156), (0.9, 0, 0.0, w0 + 0.024, d0 + 0.04, 26, 154)],
                A, "hips", thick=0.014, segs=6, hem=False)
        for s, (a0, a1) in (("L", (26, 91)), ("R", (89, 154))):
            b.sheet([(0.905, 0, 0.0, w0 + 0.024, d0 + 0.04, a0, a1), (0.66, 0, 0.0, w0 + 0.03, d0 + 0.06, a0, a1),
                     (0.44, 0, 0.0, w0 + 0.03, d0 + 0.07, a0, a1)], A, f"thigh_{s}", thick=0.014, segs=3)
        for sx in (1, -1):
            p0, _ = b.on(sx * 0.115, 1.43, 1, 0.012)
            b.strap([p0, v3(sx * 0.08, 1.53, 0.03), v3(sx * 0.065, 1.545, -0.04)], 0.032, 0.008, "brown_dark",
                    "chest", outs=[(0, 0.5, 1), (0, 1, 0)])  # neck strap
        b.band(1.03, 1.065, 0.014, "brown_dark", "spine")  # apron ties round the back
        for x, y, w, h, t, j in ((0.06, 1.3, 0.06, 0.04, 0.5, "chest"), (-0.08, 1.12, 0.05, 0.05, -0.3, "spine")):
            b.patch(x, y, w, h, "brown_dark", j, inflate=0.018, thick=0.003, tilt=t)  # scorch marks
        for x in (-0.09, 0.09):  # rivets on the bib corners
            b.button(x, 1.41, "steel", "chest", 0.007, inflate=0.02)
        # head: dark hair and a heavy moustache, cotton scarf, welding goggles pushed up on the forehead
        b.neck_head("skin", jaw=1.12, brows="hair", eyes="iris_brown", lips=None, age=1,
                    brow=(-0.002, 0.0008, 1.25))
        b.hair_cap("hair", front=1.775, side=1.68, back=1.62, thick=0.009, rows=3)
        C.moustache(b, "hair", 1.2, 0.016)
        neckerchief(b, "cream", knot=True)
        hs = b.hs
        ring = lambda y, inf: [hs.point(2 * math.pi * j / 12, y + 0.026 * max(0.0, math.sin(2 * math.pi * j / 12)), inf)
                               for j in range(12)]
        b.loft([ring(1.724, 0.009), ring(1.724, 0.016), ring(1.748, 0.016), ring(1.748, 0.009)], "black", "head")
        for sx in (1, -1):
            p = v3(sx * 0.04, 1.772, hs.z(sx * 0.04, 1.772) + 0.012)
            b.lathe(p, (sx * 0.2, 0.55, 1), [(0.026, 0.0), (0.031, 0.012), (0.028, 0.024), (0.022, 0.026)],
                    "steel_dark", "head", "metal", sides=8, caps=False, crease=40)
            b.lathe(p, (sx * 0.2, 0.55, 1), [(0.023, 0.02), (0.0, 0.024)], "dark_green", "head", "metal", sides=8,
                    caps=False)
        z = hs.z(0.0, 1.776) + 0.016
        b.seg((0.016, 1.776, z), (-0.016, 1.776, z), 0.01, 0.008, "steel_dark", "head", mat="metal")
    if armed:
        (pipe_wrench if variant == 0 else furnace_bar)(b)
    return sk, b.g


def pipe_wrench(b: Body):
    """Big Stillson wrench: red-painted I-beam handle with a hanging hole, steel housing with a knurled
    nut, hook and heel jaws (the jaws stick out along +Y of the weapon, the side it strikes with)."""
    o = weapon_origin(b)
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    Z = (0, 0, 1)
    b.rbox(W(0.14), (0.026, 0.05, 0.58), "steel_dark", "weapon", "metal", bevel=0.009)  # handle, -0.15..0.43
    b.rbox(W(0.02), (0.03, 0.054, 0.32), "red_dark", "weapon", bevel=0.011)  # chipped paint on the grip
    b.lathe(W(-0.118, 0, 0), (1, 0, 0), [(0.0, -0.016), (0.012, -0.016), (0.012, 0.016), (0.0, 0.016)], "black",
            "weapon", sides=8, caps=False)  # hanging hole
    b.rbox(W(0.43, 0, -0.004), (0.054, 0.064, 0.11), "steel", "weapon", "metal", bevel=0.012)  # housing
    b.rbox(W(0.5, 0, -0.01), (0.036, 0.034, 0.16), "steel", "weapon", "metal", bevel=0.008)  # hook-jaw shank
    b.revolve(W(0.485, 0, -0.01), Z, [(0.026, 0.0), (0.031, 0.004), (0.031, 0.03), (0.026, 0.034)], "steel_dark",
              "weapon", "metal", segs=12)  # knurled adjusting nut
    for z, l, h in ((0.565, 0.135, 0.042), (0.448, 0.1, 0.036)):  # hook jaw (top) and heel jaw
        b.rbox(W(z, 0, 0.05 + l / 2 - 0.06), (0.046, l, h), "steel", "weapon", "metal", bevel=0.01, rot=None)
        for k in range(4):  # teeth on the inside face
            b.box(W(z + (-1 if z > 0.5 else 1) * (h / 2 + 0.003), 0, 0.012 + k * 0.022), (0.044, 0.008, 0.008),
                  "steel_dark", "weapon", mat="metal")


def furnace_bar(b: Body):
    """Furnace slice bar: a long hexagonal iron bar with a rag-wrapped grip and a bent, heat-darkened hook
    (the hook bends towards +Y of the weapon)."""
    o = weapon_origin(b)
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    Z = (0, 0, 1)
    b.lathe(W(-0.2), Z, [(0.0, 0.0), (0.016, 0.004), (0.019, 0.02), (0.019, 0.8), (0.018, 0.95)], "iron",
            "weapon", "metal", sides=6, caps=False)
    C.wrap(b, o, -0.14, 0.13, 0.024, "cream", step=0.045, sides=8)  # rag wound round the grip
    b.capsule(W(0.95), W(1.01, 0, 0.05), 0.018, 0.017, "iron", "weapon", "metal", sides=6, rings=2)
    b.capsule(W(1.01, 0, 0.05), W(0.985, 0, 0.12), 0.017, 0.012, "soot", "weapon", "metal", sides=6, rings=2)
    for z in (0.62, 0.8):  # scale and soot towards the hot end
        b.revolve(W(z), Z, [(0.0195, 0.0), (0.021, 0.02), (0.0195, 0.07)], "rust", "weapon", "metal", segs=6)


# ---------------------------------------------------------------------------
# Animations: one-handed baton (riot police) and the duelist's fencing saber.
# A variant of gen_characters.soldier_anims with its own stances and strikes.
# ---------------------------------------------------------------------------

DUEL_LEGS = {"thigh_L": (6, 0, 7), "shin_L": (10, 0, 0), "foot_L": (-14, 22, 0),
             "thigh_R": (-16, 0, -5), "shin_R": (16, 0, 0), "foot_R": (-4, 0, 0)}
HAND_BEHIND = {"upperarm_L": (34, 0, 6), "forearm_L": (0, 0, -108), "hand_L": (0, 0, 0)}


def guard_stance(style):
    if style == "baton":
        return merge(soldier_stance("saber"), {
            "root": (0, -0.035, 0), "hips": (0, -12, 0), "spine": (7, 0, 0), "chest": (0, -4, 0),
            "neck": (0, 6, 0), "head": (-2, 8, 0),
            "upperarm_R": (-26, 0, -16), "forearm_R": (-74, 0, 0), "weapon@aim": (18, -52, 0),
            "upperarm_L": (-28, 0, 16), "forearm_L": (-58, 0, 0)})
    # duelist: upright, chin up, saber low towards the enemy, left hand on the small of the back
    return merge(DUEL_LEGS, HAND_BEHIND, {
        "root": (0, -0.02, 0), "hips": (0, 22, 0), "spine": (-3, 0, 0), "chest": (-4, 6, 0),
        "neck": (0, -10, 0), "head": (-7, -16, 0),
        "upperarm_R": (-34, -24, -8), "forearm_R": (-30, 0, 0), "hand_R": (0, 0, 0), "weapon@aim": (-26, 12, 0)})


def guard_anims(style="baton"):
    """idle, run, attack, attack2, guard, hit, hit2, knockdown, down, getup, air, death, cheer."""
    A = []
    S = guard_stance(style)
    duel = style == "duel"

    a = Anim("idle", 2.2, S, loop=True)
    a.overlay(breathe_overlay(2.2, amt=1.6 if duel else 2))
    A.append(a)

    run_base = merge(S, LEGS_NEUTRAL, {"root": (0, -0.03, 0), "hips": (0, 0, 0), "spine": (14, 0, 0),
                                       "chest": (0, 0, 0), "neck": (0, 0, 0), "head": (-10, 0, 0),
                                       "upperarm_R": (-15, 0, -14), "forearm_R": (-62, 0, 0)})
    run_base["weapon@aim"] = (14, -60, 0) if not duel else (10, -40, 0)
    if duel:  # runs with the free hand swinging, saber held low
        run_base.update({"upperarm_L": (0, 0, 10), "forearm_L": (-40, 0, 0), "spine": (10, 0, 0)})
    a = Anim("run", 0.62, run_base, loop=True)
    a.overlay(run_overlay(0.62, amp=50, knee=95, bob=0.05, arm=35, twist=6, duty=0.28,
                          speed=5.6 if duel else 4.0))
    A.append(a)

    a = Anim("attack", 1.0, S)
    if duel:  # rising feint, then a diagonal cut with a lunge
        a.key(0.4, {"root": (0, -0.03, -0.06), "hips": (0, -20, 0), "chest": (-4, -20, 0), "spine": (-4, 0, 0),
                    "upperarm_R": (-150, -30, -40), "forearm_R": (-40, 0, 0), "weapon@aim": (-40, -120, 30)},
              "smooth")
        a.key(0.55, {"root": (0, -0.13, 0.28), "hips": (0, 30, 0), "chest": (0, 25, 0), "spine": (16, 0, 0),
                     "upperarm_R": (-50, 60, -40), "forearm_R": (-10, 0, 0), "weapon@aim": (70, 35, 30),
                     "thigh_R": (-48, 0, -6), "shin_R": (46, 0, 0), "foot_R": (4, 0, 0),
                     "thigh_L": (28, 0, 8), "shin_L": (14, 0, 0), "foot_L": (-30, 20, 0)}, "snap")
    else:  # overhead baton blow
        a.key(0.4, {"root": (0, -0.02, -0.06), "hips": (0, -22, 0), "chest": (0, -14, 0), "spine": (-6, 0, 0),
                    "upperarm_R": (-168, 0, -26), "forearm_R": (-58, 0, 0), "weapon@aim": (-14, -150, 0),
                    "upperarm_L": (-62, 0, 22), "forearm_L": (-40, 0, 0)}, "smooth")
        a.key(0.55, {"root": (0, -0.12, 0.2), "hips": (0, 10, 0), "chest": (0, 8, 0), "spine": (22, 0, 0),
                     "upperarm_R": (-62, 8, -10), "forearm_R": (-12, 0, 0), "weapon@aim": (4, 38, 0),
                     "upperarm_L": (-6, 0, 26), "forearm_L": (-46, 0, 0),
                     "thigh_L": (-48, 0, 6), "shin_L": (52, 0, 0)}, "snap")
    a.key(0.75, {}, "smooth")
    a.key(1.0, S)
    a.hit(0.53)
    A.append(a)

    a = Anim("attack2", 1.0, S)  # horizontal sweep
    a.key(0.42, {"hips": (0, -45, 0), "chest": (0, -25, 0), **sweep_arm(-30), "weapon@aim": (-100, 0, 90)},
          "smooth")
    a.key(0.56, {"hips": (0, 25, 0), "chest": (0, 25, 0), **sweep_arm(140), "weapon@aim": (110, 5, 90),
                 "root": (0, -0.08, 0.15)}, "snap")
    a.key(0.75, {}, "smooth")
    a.key(1.0, S)
    a.hit(0.5)
    A.append(a)

    a = Anim("hit", 0.4, S)
    a.key(0.07, {"spine": (-20, 10, 0), "chest": (-14, 0, 8), "head": (-30, 0, 0), "root": (0, -0.06, -0.08),
                 "upperarm_L": (20, 0, 35), "forearm_L": (-30, 0, 0)}, "snap")
    a.key(0.4, S)
    A.append(a)

    a = Anim("hit2", 0.4, S)
    a.key(0.07, {"spine": (-10, -15, 0), "chest": (-10, 0, -10), "head": (-20, -20, 0), "root": (0, -0.08, -0.06),
                 "upperarm_L": (-20, 0, 50), "forearm_L": (-30, 0, 0)}, "snap")
    a.key(0.4, S)
    A.append(a)

    lying = {"root": (0, -0.83 if duel else -0.8, -0.5), "hips": (-88, 0, 0), "spine": (-5, 0, 0), "chest": (0, 0, 0),
             "neck": (0, 0, 0), "head": (15, 0, 0),
             "upperarm_L": (-30, 0, 70), "forearm_L": (-30, 0, 0), "hand_L": (0, 0, 0),
             "upperarm_R": (-30, 0, -60), "forearm_R": (-20, 0, 0), "weapon@aim": (-40, 70, 0),
             "thigh_L": (-12, 0, 14), "shin_L": (20, 0, 0), "thigh_R": (-30, 0, -10), "shin_R": (55, 0, 0),
             "foot_L": (0, 0, 0), "foot_R": (0, 0, 0)}
    a = Anim("knockdown", 0.6, S)
    a.key(0.15, {"root": (0, -0.15, -0.2), "hips": (-30, 0, 0), "upperarm_L": (-60, 0, 60), "forearm_L": (-20, 0, 0),
                 "upperarm_R": (-60, 0, -40), "thigh_L": (-40, 0, 10), "thigh_R": (-20, 0, -10)}, "out")
    a.key(0.45, lying, "in")
    a.key(0.6, {}, "smooth")
    A.append(a)

    a = Anim("down", 1.0, lying, loop=True)
    A.append(a)

    a = Anim("air", 0.6, merge(S, {"root": (0, 0, 0), "hips": (-40, 0, 0), "spine": (-20, 0, 0), "head": (-20, 0, 0),
                                   "upperarm_L": (-120, 0, 60), "upperarm_R": (-110, 0, -60),
                                   "forearm_L": (-20, 0, 0), "forearm_R": (-20, 0, 0),
                                   "thigh_L": (-50, 0, 15), "shin_L": (70, 0, 0), "thigh_R": (-10, 0, -15),
                                   "shin_R": (80, 0, 0), "foot_L": (0, 0, 0), "foot_R": (0, 0, 0)}), loop=True)
    a.overlay(lambda bone, t: (12 * math.sin(2 * math.pi * t / 0.6), 0, 0) if bone in ("thigh_L", "upperarm_R")
              else ((-12 * math.sin(2 * math.pi * t / 0.6), 0, 0) if bone in ("thigh_R", "upperarm_L") else None))
    A.append(a)

    a = Anim("getup", 0.8, lying)
    a.key(0.35, {"root": (0, -0.55, -0.1), "hips": (-20, 0, 0), "spine": (35, 0, 0), "head": (0, 0, 0),
                 **LEGS_SQUAT, "upperarm_L": (-30, 0, 30), "upperarm_R": (-30, 0, -20)}, "smooth")
    a.key(0.8, S, "smooth")
    A.append(a)

    a = Anim("death", 1.1, S)
    a.key(0.15, {"root": (0, -0.05, -0.05), "spine": (-25, 0, 0), "head": (-35, 0, 0),
                 "upperarm_L": (-40, 0, 50), "forearm_L": (-20, 0, 0), "upperarm_R": (-50, 0, -40)}, "out")
    a.key(0.6, merge(lying, {"head": (30, 30, 0), "upperarm_L": (-90, 0, 80), "upperarm_R": (-80, 0, -80)}), "in")
    a.key(1.1, {}, "smooth")
    A.append(a)

    a = Anim("guard", 0.5, S)
    if duel:  # parry: blade held high across, point up and forward
        g = {"upperarm_R": (-96, -30, -30), "forearm_R": (-50, 0, 0), "weapon@aim": (40, -55, 0),
             "root": (0, -0.08, -0.03), "spine": (4, 0, 0), "chest": (0, 10, 0)}
    else:  # baton held two-handed across the face
        g = {"upperarm_R": (-96, 0, -38), "forearm_R": (-58, 0, 0), "weapon@aim": (88, -24, 0), "ikL": (1, 0.46, 0),
             "root": (0, -0.1, 0), "spine": (10, 0, 0), "head": (6, 0, 0)}
    a.key(0.12, g, "out")
    a.key(0.5, g, "smooth")
    A.append(a)

    a = Anim("cheer", 1.2, S, loop=True)
    up = {"upperarm_R": (-170, 0, -15), "forearm_R": (-10, 0, 0), "weapon@aim": (0, -80, 0),
          "upperarm_L": (-150, 0, 35), "forearm_L": (-20, 0, 0), "spine": (-8, 0, 0), "head": (-20, 0, 0),
          "root": (0, 0.02, 0)}
    if duel:  # salutes with the saber raised, the other hand stays behind the back
        up = merge(up, HAND_BEHIND)
    mid = merge(up, {"upperarm_R": (-150, 0, -15), "root": (0, -0.04, 0)},
                {} if duel else {"upperarm_L": (-120, 0, 35)})
    a.key(0.0, up).key(0.6, mid).key(1.2, up)
    A.append(a)
    if not duel:
        a.base["ikL"] = (0, 0.46, 0)
    return A


def riot_anims():
    A = guard_anims("baton")
    S = guard_stance("baton")
    # lobs a gas canister overhand with the LEFT hand (release at 0.35)
    a = Anim("throw", 0.8, S)
    a.key(0.24, {"root": (0, -0.05, -0.07), "hips": (0, 34, 0), "spine": (-10, 8, 0), "chest": (-8, 22, 0),
                 "neck": (0, -14, 0), "head": (0, -26, 0),
                 "upperarm_L": (-140, 18, 46), "forearm_L": (-120, 0, 0),
                 "upperarm_R": (-40, 0, -30), "forearm_R": (-60, 0, 0), "weapon@aim": (30, -30, 0),
                 "thigh_R": (-30, 0, -6), "shin_R": (14, 0, 0), "foot_R": (8, 0, 0),
                 "thigh_L": (12, 0, 6), "shin_L": (26, 0, 0), "foot_L": (-14, 0, 0)}, "out")
    a.key(0.35, {"root": (0, -0.08, 0.1), "hips": (0, -12, 0), "spine": (16, -6, 0), "chest": (6, -16, 0),
                 "neck": (0, 4, 0), "head": (-6, 12, 0),
                 "upperarm_L": (-146, -14, 14), "forearm_L": (-12, 0, 0),
                 "upperarm_R": (-10, 0, -20), "forearm_R": (-70, 0, 0), "weapon@aim": (40, -10, 0),
                 "thigh_R": (-38, 0, -6), "shin_R": (34, 0, 0), "foot_R": (4, 0, 0),
                 "thigh_L": (24, 0, 6), "shin_L": (34, 0, 0), "foot_L": (-26, 0, 0)}, "snap")
    a.key(0.5, {"root": (0, -0.1, 0.12), "hips": (0, -20, 0), "spine": (26, -8, 0), "chest": (6, -20, 0),
                "head": (-14, 14, 0), "upperarm_L": (-34, -30, -14), "forearm_L": (-24, 0, 0)}, "out")
    a.key(0.8, S, "smooth")
    a.hit(0.35)
    A.append(a)
    return A


def duelist_anims():
    A = guard_anims("duel")
    S = guard_stance("duel")
    # points the saber at the enemy, then beckons "come here" with the free hand
    a = Anim("taunt", 1.4, S)
    point = {"root": (0, 0.0, 0.0), "spine": (-5, 0, 0), "chest": (-4, 4, 0), "head": (-10, -12, 0),
             "upperarm_R": (-86, -30, -4), "forearm_R": (-4, 0, 0), "weapon@aim": (-24, 0, 0)}
    a.key(0.25, point, "out").key(0.62, merge(point, {"head": (-12, -10, 4)}), "smooth")
    low = {"upperarm_R": (-22, -10, -14), "forearm_R": (-20, 0, 0), "weapon@aim": (-30, 52, 0),
           "head": (-8, -14, 0), "hips": (0, 14, 0)}
    beck_out = {"upperarm_L": (-62, -18, 8), "forearm_L": (-22, 0, 0), "hand_L": (0, 0, 0)}
    beck_in = {"upperarm_L": (-62, -18, 8), "forearm_L": (-100, 0, 0), "hand_L": (-35, 0, 0)}
    a.key(0.8, merge(low, beck_out), "smooth")
    a.key(0.92, beck_in, "smooth").key(1.03, beck_out, "smooth").key(1.14, beck_in, "smooth")
    a.key(1.24, beck_out, "smooth")
    a.key(1.4, S, "smooth")
    A.append(a)
    return A
