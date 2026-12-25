"""Commodore Jorund Skarn, who commanded the cruiser Obedience: an old giant in a soaked greatcoat, one eye white, who fights
with his ship's anchor. He carries it over his shoulder and smashes with it, or swings it on its chain (tools/anchor_anim.py)."""
import io
import math

import numpy as np
from PIL import Image

import anchor_anim
import chain_anim
import faces
import gen_character_shading
import people
from fighter_parts import ring, scaled_roots, torso
from gen_characters import LEGS_NEUTRAL, Body, bill, breathe_overlay, buckle, frame, lapels, make_skeleton, merge, run_overlay, shoulder_boards
from glb import Anim, Geo, Skeleton, normalize, rot_x, rot_z, v3

S = 1.22
FACE = {"head/head-square": 0.55, "head/head-fat-incr": 0.30, "chin/chin-width-incr": 0.6, "nose/nose-hump-incr": 0.5, "nose/nose-volume-incr": 0.6,
        "nose/nose-width2-incr": 0.45, "nose/nose-scale-vert-incr": 0.2, "eyes/l-eye-bag-incr": 0.8, "eyebrows/eyebrows-trans-down": 0.8,
        "eyebrows/eyebrows-trans-forward": 0.5, "head/head-age-incr": 0.75, "cheek/l-cheek-bones-incr": 0.6, "neck/neck-scale-horiz-incr": 0.3}

# the anchor along its shank, from the hand that holds it just below the stock (all lengths of a figure of 1.85 m)
RING_Z, STOCK_Z, CROWN_Z = -0.242, -0.150, 0.800
RING_R, ARM_R = 0.070, 0.525                # of the ring, and of the arc its arms lie on
# its chain: a stud-link chain, one link every PITCH
PITCH, WIDTH, WIRE = 0.0936, 0.092, 0.0130
LONG, LONG_N = 5, 18                        # what runs out when he swings it: 18 bones with five links each
SLACK, SLACK_N = 2, 9                       # what hangs between the anchor and his arm: 9 bones with two links each


# ---------------------------------------------------------------------------
# Iron
# ---------------------------------------------------------------------------

def wire(b, q, r, color, joint, sides=5):
    """A closed loop of wire through the points q (drawn a hundred times over: no more triangles than it needs)."""
    n = len(q)
    c = sum(q) / n
    rows = []
    for i in range(n + 1):
        t = normalize(q[(i + 1) % n] - q[(i - 1) % n])
        o = q[i % n] - c
        o = normalize(o - t * float(o @ t))
        w = np.cross(t, o)
        rows.append([q[i % n] + (o * math.cos(a) + w * math.sin(a)) * r for a in np.linspace(0, 2 * math.pi, sides + 1)[:-1]])
    b.loft(rows, color, joint, "metal", subdiv=0)


def stud_link(b, a, c, u, joint, w=WIDTH, r=WIRE, color="steel_dark", n=10, sides=5):
    """One link of an anchor chain from a to c, lying in the plane of (a -> c, u), with the stud that keeps it from kinking."""
    a, c = v3(a), v3(c)
    d = normalize(c - a)
    u = normalize(v3(u) - d * float(np.dot(u, d)))
    m, h = (a + c) / 2, np.linalg.norm(c - a) * 0.5 + r * 1.95
    wire(b, [m + d * math.cos(t) * h + u * math.copysign(abs(math.sin(t)) ** 0.72, math.sin(t)) * (w / 2 - r) for t in np.linspace(0, 2 * math.pi, n + 1)[:-1]], r, color, joint, sides)
    v = np.cross(d, u)
    b.loft([[m + u * y + (d * math.cos(q) + v * math.sin(q)) * r * k for q in np.linspace(0, 2 * math.pi, 5)[:-1]] for y, k in ((-w / 2 + r, 0.95), (0.0, 0.62), (w / 2 - r, 0.95))],
           color, joint, "metal", subdiv=0)


def arm_at(q):
    """The middle of an anchor's arm q degrees from the crown: how far to the side, how far along the shank."""
    return ARM_R * math.sin(math.radians(q)), CROWN_Z + 0.030 - ARM_R * (1.0 - math.cos(math.radians(q)))


def anchor(b, o, joint, F=None):
    """An admiralty anchor: the hand at o, its shank along the +Z of F (towards the crown), its arms along X, its stock along Y.
    A ship's anchor, seen from ten metres away: the iron is as thick as his wrist, bare and bright where it has dragged over stone."""
    F = np.eye(3) if F is None else F
    W = lambda x, y, z: v3(o) + F @ v3(x, y, z)
    Z = F[:, 2]
    body, dark, bare, bright = "steel_dark", "gunmetal", "steel", "steel_edge"
    # shank: a forged bar, square with broken edges, thicker towards the crown (thin enough for his hands under the rope)
    rows = []
    for z, hx, hy in ((-0.215, 0.013, 0.012), (-0.212, 0.027, 0.021), (-0.190, 0.034, 0.025), (-0.165, 0.030, 0.025), (-0.110, 0.027, 0.024), (-0.076, 0.022, 0.021), (0.086, 0.022, 0.021), (0.115, 0.028, 0.026),
                      (0.225, 0.029, 0.027), (0.249, 0.023, 0.022), (0.421, 0.024, 0.023), (0.450, 0.033, 0.030), (0.62, 0.038, 0.034), (0.72, 0.047, 0.041), (0.79, 0.058, 0.049)):
        c = 0.45
        rows.append([W(x * hx, y * hy, z) for x, y in ((1, c), (c, 1), (-c, 1), (-1, c), (-1, -c), (-c, -1), (c, -1), (1, -c))])
    b.loft(rows, body, joint, "metal", smooth=False, cap0=True, cap1=True, colors=lambda i, j: bare if j in (0, 2, 4, 6) and i > 10 else body)
    # stock: a round bar through the shank, balls at its ends
    hw = 0.300
    b.tube_path([W(0, y, STOCK_Z) for y in (-hw, -hw * 0.5, 0, hw * 0.5, hw)], [0.0200, 0.0235, 0.0255, 0.0235, 0.0200], body, joint, "metal", sides=12)
    for sy in (1, -1):
        b.ball(W(0, sy * (hw + 0.014), STOCK_Z), (0.042, 0.042, 0.042), body, joint, "metal", rings=7, segs=16)
        b.revolve(W(0, sy * 0.036, STOCK_Z), F[:, 1] * sy, [(0.0255, -0.010), (0.038, -0.005), (0.038, 0.012), (0.0255, 0.017)], dark, joint, "metal", segs=14)
    # the ring
    ring(b, W(0, 0, RING_Z), F[:, 0], RING_R, 0.0165, body, joint, segs=28, sides=9)
    # arms: an arc on both sides of the crown, tapering, with a palm on each end; the outer edge is worn bare
    prof = np.array(((0, 0.072, 0.058), (12, 0.066, 0.053), (24, 0.057, 0.046), (36, 0.049, 0.040), (47, 0.041, 0.033), (56, 0.034, 0.027), (63, 0.024, 0.018), (67, 0.013, 0.010), (69, 0.003, 0.003)))
    palm = np.array(((36, 0.016, 0.35), (38.5, 0.112, 0.85), (43, 0.128, 1.0), (50, 0.112, 0.95), (57, 0.076, 0.80), (63, 0.036, 0.60), (66.5, 0.010, 0.35)))
    for sx in (1, -1):
        out = lambda q: F @ v3(sx * math.sin(math.radians(q)), 0, math.cos(math.radians(q)))
        at = lambda q: W(sx * arm_at(q)[0], 0, arm_at(q)[1])
        rows = []
        for q in (0, 6, 12, 18, 24, 30, 36, 41, 46, 51, 56, 60, 63, 65.5, 67.5, 69):
            hx, hy = (np.interp(q, prof[:, 0], prof[:, c]) for c in (1, 2))
            rows.append([at(q) + out(q) * hx * math.cos(k) + F[:, 1] * hy * math.sin(k) for k in np.linspace(0, 2 * math.pi, 15)[:-1]])
        b.loft(rows, body, joint, "metal", cap0=True, cap1=True, colors=lambda i, j: (bright if i > 10 else bare) if j in (0, 13) or i > 11 else body)
        # the palm: a broad pointed blade on the inner side of the arm, with a rib that gives it its barb
        rows = []
        for q in (36, 37.5, 38.5, 40.5, 43, 46.5, 50, 53.5, 57, 60, 63, 65, 66.5):
            w, k = (np.interp(q, palm[:, 0], palm[:, c]) for c in (1, 2))
            t = -out(q)                                                    # towards the middle of the arc
            c = at(q) + t * float(np.interp(q, prof[:, 0], prof[:, 1])) * 0.55
            rows.append([c + F[:, 1] * (w * y) + t * (h * k) for y, h in ((1.0, 0.004), (0.94, 0.017), (0.40, 0.046), (0.0, 0.066), (-0.40, 0.046), (-0.94, 0.017), (-1.0, 0.004), (-0.92, -0.012), (-0.4, -0.020), (0.0, -0.022), (0.4, -0.020), (0.92, -0.012))])
        b.loft(rows, body, joint, "metal", cap0=True, cap1=True, colors=lambda i, j: bright if j in (0, 5) else bare if j in (6, 11) or i > 8 else body)
        for y in (0.046, -0.046):
            t = -out(45)
            b.ball(at(45) + F[:, 1] * y + t * 0.062, (0.012, 0.012, 0.012), dark, joint, "metal", rings=3, segs=8)
    # crown: a blunt point
    b.revolve(W(0, 0, CROWN_Z - 0.020), Z, [(0.066, 0.0), (0.072, 0.030), (0.064, 0.062), (0.040, 0.096), (0.018, 0.112), (0.0, 0.116)], body, joint, "metal", segs=18,
              colors=[body, body, bare, bare, bright])
    # tarred rope where he holds it
    for z0, z1 in ((-0.075, 0.085), (0.250, 0.420)):
        n = int((z1 - z0) / 0.0125)
        prof_ = [(0.021, -0.002)] + [(0.0265 + 0.0026 * (1 if i % 2 else -1), (z1 - z0) * i / n) for i in range(n + 1)] + [(0.021, z1 - z0 + 0.002)]
        b.revolve(W(0, 0, z0), Z, prof_, "brown_dark", joint, segs=14)


def rows_of_links(b, o, count, joint, turn=0, **kw):
    """`count` links of the chain from o along +Z."""
    for j in range(count):
        u = (1, 0, 0) if (turn + j) % 2 == 0 else (0, 1, 0)
        stud_link(b, v3(o) + v3(0, 0, PITCH * j), v3(o) + v3(0, 0, PITCH * (j + 1)), u, joint, **kw)


# ---------------------------------------------------------------------------
# The man
# ---------------------------------------------------------------------------

BLIND = (0.600, 0.954, 0.033)               # where the blind eye is painted in the texture of his face, and its radius


def blind_eye(b):
    """His left eye is white: it gets a place of its own in the texture."""
    cls = gen_character_shading.C["eye"]
    for c in b.g.chunks["face"]:
        if (c["cls"] == cls).all() and c["pos"][:, 0].mean() > 0:
            c["uv"] = ((c["uv"] - np.array(faces.TILE["eye"])) * (BLIND[2] / faces.TILE_R) + np.array(BLIND[:2])).astype(np.float32)
    plain = b.g.textures["face"]

    def texture():
        im = Image.open(io.BytesIO(plain()))
        A = np.asarray(im).astype(float) / 255.0
        n = A.shape[0]
        Y, X_ = np.mgrid[0:n, 0:n]
        u, v = ((X_ + 0.5) / n - BLIND[0]) / BLIND[2], (BLIND[1] - (Y + 0.5) / n) / BLIND[2]
        on = (np.abs(u) < 1.12) & (np.abs(v) < 1.12)
        u, v = u[on], v[on]
        r = np.hypot(u, v)
        sm = lambda x, a, c: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (c - a), 0, 1))
        C = np.tile(np.array((0.80, 0.76, 0.71)), (len(u), 1))
        k = (sm(np.abs(u), 0.45, 1.0) * 0.5)[:, None]
        C = C * (1 - k) + np.array((0.70, 0.46, 0.42)) * k
        i = (1 - sm(r, 0.42, 0.54))[:, None]                               # a milky iris, its rim a little darker, no pupil
        milk = np.array((0.74, 0.80, 0.83)) * (0.94 + 0.10 * np.cos(u * 5 + v * 3))[:, None] - (np.exp(-((r - 0.43) / 0.07) ** 2) * 0.22)[:, None]
        milk = milk - (np.exp(-(r / 0.16) ** 2) * 0.07)[:, None]
        C = C * (1 - i) + milk * i
        C = C * (1 - 0.40 * sm(v, 0.10, 0.62))[:, None]
        A[on] = np.concatenate([np.clip(C, 0, 1), np.where(r < 0.55, 0.12, 0.18)[:, None]], 1)
        buf = io.BytesIO()
        Image.fromarray((np.clip(A, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(buf, "PNG", optimize=True)
        return buf.getvalue()
    b.g.textures["face"] = texture


def gear(b, c, ax, up, joint, r=0.0165, color="gold_dark"):
    """The Consortium's gear wheel, as a small cast badge."""
    ax = normalize(v3(ax))
    F = frame(ax, up)
    b.revolve(c, ax, [(r * 0.42, 0.0008), (r * 0.44, 0.0040), (r * 0.76, 0.0040), (r * 0.80, 0.0), (0.0, 0.0)], color, joint, "metal", segs=20)
    b.revolve(c, ax, [(r * 0.43, 0.0002), (0.0, 0.0014)], "black", joint, "metal", segs=14)
    for i in range(10):
        a = 2 * math.pi * (i + 0.5) / 10
        d = F @ v3(math.cos(a), math.sin(a), 0)
        b.rbox(v3(c) + d * r * 0.88 + ax * 0.0018, (r * 0.36, r * 0.30, 0.0036), color, joint, "metal", bevel=0.0006, rot=np.column_stack([np.cross(d, ax), d, ax]))


def sea_cap(b):
    """His cap: the wire has long gone from its crown, so it sags over the band; a cord, a gear wheel, a cracked visor."""
    R = rot_z(math.radians(-3.5)) @ rot_x(math.radians(-5.0))
    base = v3(0.0, 1.764, -0.004)
    kx, kf, kb = 0.93, 1.02, 1.06
    r0, r1 = 0.1125, 0.1440
    prof = [(0.0, 0.014), (r0 - 0.016, 0.010), (r0 - 0.008, -0.005), (r0, -0.003), (r0 + 0.0012, 0.020), (r0 + 0.001, 0.039), (r0 + 0.0045, 0.041), (r0 + 0.0045, 0.0445), (r0 + 0.002, 0.0465),
            (0.122, 0.054), (0.134, 0.062), (0.1415, 0.070), (r1, 0.077), (r1 + 0.0015, 0.0805), (r1 - 0.001, 0.084), (0.133, 0.0885), (0.110, 0.0915), (0.080, 0.0925), (0.045, 0.0925), (0.0, 0.0925)]
    cols = ["black", "black", "navy_dark", "black", "black", "gold_dark", "gold_dark", "gold_dark", "navy", "navy", "navy", "navy", "navy_dark", "navy_dark"] + ["navy"] * 5
    segs = 40
    rows = []
    for rad, hh in prof:
        k = min(1.0, max(0.0, (hh - 0.047) / 0.030)) * min(1.0, rad / 0.10)            # how far a point belongs to the loose crown
        w = min(1.0, rad / r1)
        row = []
        for j in range(segs):
            a = 2 * math.pi * j / segs
            c, sn = math.cos(a), math.sin(a)
            droop = 0.020 * (0.5 + 0.5 * math.cos(a - math.radians(200))) ** 1.5 + 0.012 * max(0.0, -sn) ** 1.5       # hangs to his right and behind
            lift = 0.016 * max(0.0, sn) ** 1.6
            wave = 0.0035 * math.sin(3 * a + 0.8) + 0.0022 * math.sin(7 * a + 2.0)
            rr = rad * (1 + k * (0.020 * math.sin(2 * a + 0.5) + 0.014 * math.sin(5 * a)))
            dent = 0.020 * math.exp(-(((rad * c - 0.030) / 0.040) ** 2 + ((rad * sn - 0.030) / 0.055) ** 2)) if hh > 0.083 else 0.0
            y = hh + k * w * (lift - droop + wave) - dent + 0.006 * (1 - w) * (hh > 0.086)
            row.append(base + R @ v3(rr * kx * c, y, rr * (kf if sn > 0 else kb) * sn))
        rows.append(row)
    b.loft(rows, "navy", "head", colors=cols, subdiv=0)
    bill(b, base + R @ v3(0, 0.006, -0.004), R, r0 + 0.003, 0.060, "black", span=72.0, drop=0.019, thick=0.007, joint="head")
    rim = []
    for q in np.linspace(-64, 64, 21):                                  # the visor's gilt edge
        a = math.radians(q)
        rc = 0.060 * math.cos(a * 0.95) ** 0.8
        rim.append(base + R @ v3(math.sin(a) * (r0 + 0.006 + rc), 0.006 - 0.019 * rc / 0.060 - 0.0095, math.cos(a) * (r0 + 0.002 + rc)))
    b.tube_path(rim, [0.0026] * len(rim), "gold_dark", "head", "metal", sides=6)
    cord = []
    for q in np.linspace(-68, 68, 13):
        c, sn = math.sin(math.radians(q)), math.cos(math.radians(q))
        cord.append(base + R @ v3((r0 + 0.0040) * kx * c, 0.0100 - 0.004 * sn, (r0 + 0.0040) * kf * sn))
    b.tube_path(cord, [0.0042] * len(cord), "gold_dark", "head", "metal", sides=7)
    for q in (cord[0], cord[-1]):
        b.ball(q, (0.0068, 0.0068, 0.0068), "gold_dark", "head", "metal", rings=3, segs=8)
    ax = R @ normalize(v3(0, 0.10, 1))
    gear(b, base + R @ v3(0, 0.0285, (r0 + 0.0022) * kf), ax, (0, 1, 0), "head", r=0.0185)


def chain_round(b, loop, color="steel_dark", closed=True):
    """The chain laid along a strap round the trunk (Body.loop): each link follows the bone that is under it."""
    M = np.array([m for _, _, _, m in loop])
    N = np.array([o for _, _, o, _ in loop])
    M[:, 1] = [float(people.mannequin_y(y)) for y in M[:, 1]]
    if closed:
        M, N = np.concatenate([M, M[:1]]), np.concatenate([N, N[:1]])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(M, axis=0), axis=1))]
    n = int(round(s[-1] / PITCH / 2)) * 2 if closed else int(s[-1] / PITCH)
    at = lambda A, q: np.array([np.interp(q, s, A[:, k]) for k in range(3)])
    for i in range(n):
        a, c = at(M, s[-1] * i / n), at(M, s[-1] * (i + 1) / n)
        o = normalize(at(N, s[-1] * (i + 0.5) / n))
        side = np.cross(normalize(c - a), o)
        u = normalize(side + o * 0.55) if i % 2 == 0 else normalize(side - o * 0.75)
        lift = o * (0.0 if i % 2 == 0 else 0.004)
        y = (a[1] + c[1]) / 2
        stud_link(b, a + lift, c + lift, u, "hips" if y < 1.0 else "spine" if y < 1.22 else "chest", color=color)


def coil(b, turns=2.7, t0=0.06, t1=0.63, joint="coil"):
    """The chain wound round his left forearm."""
    c0 = [b.limb_sec("L", "forearm", t) for t in np.linspace(t0, t1, 24)]
    n = int(24 * turns)
    pts, out = [], []
    for i in range(n + 1):
        f = i / n                                                       # from the elbow to the wrist
        c, d, x, z, rx, rz = c0[min(int(f * 23), 23)]
        c1 = c0[min(int(f * 23) + 1, 23)]
        k = f * 23 - int(f * 23)
        c = c * (1 - k) + c1[0] * k
        a = 2 * math.pi * turns * f + 0.6
        o = x * math.cos(a) + z * math.sin(a)
        pts.append(c + x * math.cos(a) * (rx + 0.024) + z * math.sin(a) * (rz + 0.024))
        out.append(normalize(o))
    P, N = np.array(pts), np.array(out)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    m = int(s[-1] / PITCH)
    at = lambda A, q: np.array([np.interp(q, s, A[:, k]) for k in range(3)])
    for i in range(m):
        a, c = at(P, s[-1] * i / m), at(P, s[-1] * (i + 1) / m)
        o = normalize(at(N, s[-1] * (i + 0.5) / m))
        side = np.cross(normalize(c - a), o)
        stud_link(b, a, c, normalize(side + o * 0.5) if i % 2 == 0 else normalize(side - o * 0.8), joint)
    return P[-1]


def chains(b, sk):
    """The bones of the chain and of the anchor at its end. At rest they lie beside him: they are only ever seen where the
    animations put them (tools/anchor_anim.py)."""
    long_, slack = [], []
    o = v3(-1.60, 0.90, -LONG_N * LONG * PITCH / 2)
    for i in range(LONG_N):
        long_.append(f"chain_{i + 1}")
        sk.add(long_[-1], "hips", (o + v3(0, 0, PITCH * LONG * i)) * S)
    q = v3(-1.60, 1.20, -SLACK_N * SLACK * PITCH / 2)
    for i in range(SLACK_N):
        slack.append(f"slack_{i + 1}")
        sk.add(slack[-1], "hips", (q + v3(0, 0, PITCH * SLACK * i)) * S)
    a = v3(-1.60, 1.60, 0.0)
    sk.add("anchor_c", "hips", a * S)
    b.sk = sk
    for i, n in enumerate(long_):
        rows_of_links(b, o + v3(0, 0, PITCH * LONG * i), LONG, n, n=9)
    for i, n in enumerate(slack):
        rows_of_links(b, q + v3(0, 0, PITCH * SLACK * i), SLACK, n, n=9)
    anchor(b, a, "anchor_c")
    sk.flat = long_ + slack + ["anchor_c"]
    sk.held_as = {"anchor_c": "weapon"}


def tackle(sk):
    """The anchor and its chain as anchor_anim moves them."""
    k = S
    R = anchor_anim.frame_of(CARRY[0], CARRY[1], CARRY[2])
    x, up, along = CARRY[3]
    p = v3(x, sk.shoulder_top + up, -0.010) * k - R[:, 2] * along * k           # over his shoulder, held in front of it
    f = sk.flat
    return anchor_anim.Tackle(f[:LONG_N], LONG * PITCH * k, f[LONG_N:-1], SLACK * PITCH * k, "anchor_c", sk.coil_end, (R, p - sk.gpos["chest"]), k, 1.30 * k, solids(k))


def solids(k):
    return [("chest", (0.03 * k, -0.10 * k, 0.0), (0.03 * k, 0.16 * k, 0.0), 0.205 * k, 0.190 * k), ("chest", (-0.03 * k, -0.10 * k, 0.0), (-0.03 * k, 0.16 * k, 0.0), 0.205 * k, 0.190 * k),
            ("spine", (0.02 * k, -0.02 * k, 0.01 * k), (0.02 * k, 0.12 * k, 0.01 * k), 0.215 * k, 0.210 * k), ("spine", (-0.02 * k, -0.02 * k, 0.01 * k), (-0.02 * k, 0.12 * k, 0.01 * k), 0.215 * k, 0.210 * k),
            ("hips", (0.05 * k, -0.02 * k, 0), (-0.05 * k, -0.02 * k, 0), 0.215 * k, 0.215 * k), ("head", (0, 0.04 * k, 0.01 * k), (0, 0.17 * k, 0.01 * k), 0.130 * k, 0.140 * k),
            ("thigh_L", (0, 0, 0), (0.02 * k, -0.44 * k, 0.02 * k), 0.185 * k, 0.175 * k), ("thigh_R", (0, 0, 0), (-0.02 * k, -0.44 * k, 0.02 * k), 0.185 * k, 0.175 * k),
            ("shin_L", (0, 0, 0), (0, -0.38 * k, 0), 0.105 * k, 0.090 * k), ("shin_R", (0, 0, 0), (0, -0.38 * k, 0), 0.105 * k, 0.090 * k)]


def build_skarn():
    sk = make_skeleton(scale=S, build="huge", extra=[("coil", "forearm_L", (0.24, 1.05, 0.0))])
    sk.loose = {"coat": {"shape": (34.0, 14.0), "drag": 1.2, "damp": 3.4, "flutter": 0.25, "cone": (54, 58, 0.5)}}   # wet wool is heavy
    b = Body(sk, scale=S, hi=True)
    N_, ND = "navy", "navy_dark"
    b.human(muscle=0.82, weight=1.0, ideal=0.0, age=0.86, face=FACE, arm=1.16, leg=1.12, width=1.13, depth=1.15, hand=1.24, neck=1.14, loose=1.06,
            folds=("heavy", "heavy"), fingers="LR")
    sk.slide, sk.aims = 0.16 * S, True
    b.torso(N_, N_, ND, neckline=0.098, rise=0.02)
    b.limbs(N_, N_, "brown_dark", ND, ND, "black", boot_top=0.45, boot="jack", worn=True, tread_r=1.08)
    # sleeve rings: three narrow, one broad
    for s in "LR":
        for t0, t1 in ((0.655, 0.695), (0.725, 0.765), (0.795, 0.905)):
            b.limb_band(s, "forearm", t0, t1, "gold_dark", gap=0.0045, lip=0.0035)
        b.sleeve_end(s, ND, t0=0.92, t1=1.0, gap=0.0030)
    # greatcoat to the shins, double-breasted, its collar turned up against the weather
    b.belt(0.985, 1.052, 0.015, "black")
    b.coat(N_, length=0.72, flare=0.115, folds=10, depth=0.046, lining=ND, hem=ND, opening=0.12, back=0.05, seed=21, hem_rows=1)
    b.collar("black", h=0.046, gap=0.005, under=True)                                       # a seaman's jersey
    b.collar(N_, h=0.088, gap=0.026, front=0.34, thick=0.007, lining=ND)
    lapels(b, N_, low=1.215, w=1.18, inflate=0.006, thick=0.011, edge=ND, top=1.482)
    for sx in (1, -1):
        for y, j in ((1.085, "spine"), (1.150, "spine"), (1.215, "spine")):
            b.button(sx * 0.072, y, "brass_helmet_dark", j, 0.0125, inflate=0.003)
    buckle(b, 1.018, "brass_helmet_dark", "spine", 0.021, w=0.074, h=0.060)
    shoulder_boards(b, ND, pip="gold_dark", mat="cloth", w=1.0)
    # head: a seaman of sixty; one eye white under an old scar
    b.face(dict(skin=(206, 150, 124), lips=(150, 96, 88), brows=(176, 172, 164), hair=(170, 166, 160), iris=(104, 132, 150), lines=1.0, tired=0.85, dirt=0.12,
                brow_w=2.0, blush=1.0, stubble=0.5, stubble_col=(150, 146, 140), scars=(((0.016, 0.052), (0.028, 0.026), (0.036, 0.004), (0.045, -0.030), (0.050, -0.046)),), seed=311),
           mood={"browDown": 0.62, "eyeSquint": 0.22, "noseSneer": 0.18, "mouthFrown": 0.15}, lash=0.3, top=1.79)
    blind_eye(b)
    h = b.hair("hair_grey", seed=23)
    h.short(count=190, length=0.050, h=0.010, width=0.017, below=30.0)
    h.beard(chin=0.135, cheek=0.050, moustache=0.058, count=250, width=0.0185, h=0.014, lift=0.36, weight=2.0, comb=0.75, ragged=0.24,
            cols=((128, 126, 124), (176, 174, 170), (216, 214, 208)))
    sea_cap(b)
    # the chain slung over his left shoulder and across his chest
    A, B_ = v3(0.128, float(people.figure_y(1.47)), 0.0), v3(-0.165, float(people.figure_y(1.03)), 0.0)
    d = B_ - A
    chain_round(b, b.loop((A + B_) / 2, v3(-d[1], d[0], 0.0), 0.040, 0.031, segs=72, over=b.worn()))
    sk.coil_end = np.asarray(coil(b)) * S
    sk.shoulder_top = float(people.figure_y(b.top(-0.200, -0.010)))
    chains(b, sk)
    sk.chain = tackle(sk)
    return sk, b.g


# ---------------------------------------------------------------------------
# How he moves
# ---------------------------------------------------------------------------

CARRY = (190.0, 44.0, 22.0, (-0.205, 0.046, 0.400))     # yaw, pitch and roll of the anchor on his shoulder; where it lies, and how far from his hand
FL, FR = (0.215, 0.150, 16.0), (-0.255, -0.170, -30.0)                                            # how he stands (metres)
LEFT = {"upperarm_L": (-6, 0, 15), "forearm_L": (-30, 0, 0), "openL": (0.12, 0, 0)}               # the arm with the chain round it hangs
STANCE = merge(LEGS_NEUTRAL, torso(-14, 4, 4, (0, -0.030, 0), look=-3), LEFT, {
    "upperarm_R": (-34, 0, -16), "forearm_R": (-112, 0, 0), "weapon@aim": (22, -134, 0), "ikL": (0, -0.24, 0)})
ON = (-170, 44, 0.30)                       # where the chain's end is while the anchor lies on his shoulder (an.whip)
OVER = (10, 136, 0.30)                      # the same, reached over his head
SHAFT, CHAIN = (1, 0.32, 0), (1, -0.24, 0)  # his left hand: on the shank in front of the right one, on the chain behind it
FREE = (0, -0.24, 0)
CATCH = {"upperarm_R": (-52, 0, -20), "forearm_R": (-62, 0, 0), "weapon@aim": (-2, -12, 62)}      # his hand closes on the shank of the anchor that comes flying,
LIFTED = {**LEFT, "upperarm_R": (-70, 0, -16), "forearm_R": (-96, 0, 0), "weapon@aim": (14, -116, 40), "ikL": (0, 0.40, 0)}     # and puts it on his shoulder
STILL = (anchor_anim.LIES[0], anchor_anim.LIES[1], anchor_anim.LIES[2] * S)     # an anchor that lies still: pitch, roll, how high its crown is
WHIRL = 0.85                                # seconds for one round of the anchor,
WHIRL_SPEED = 1.20                          # and how fast he walks meanwhile (metres per second)


def move(a, fps=60, **kw):
    """The anchor, the chain and the limbs of a clip (tools/anchor_anim.py). whip: its way on the chain, which his arm follows;
    path: the same, but the arm does something else."""
    a.limbs = anchor_anim.limbs
    a.fps, a.chain = fps, None
    a.feet = {"L": [FL], "R": [FR]}
    a.slack = 1.30 * S
    for n, v in kw.items():
        setattr(a, "whip" if n == "path" else n, v)
    if "whip" in kw:
        a.overlay(chain_anim.Reach(a))
    return a


def sweep_end():
    """How the first sweep ends and the second begins."""
    return merge(torso(54, 12, 24, (0, -0.16, 0.22), look=22), {"ikL": (0.3, -0.24, 0), "upperarm_L": (-10, 0, 46), "forearm_L": (-50, 0, 0)})


STEP = (0.250, 0.600, 24.0), (-0.330, -0.280, -14.0)            # his feet then


def whirl_hand(turn):
    """His right hand while the anchor flies round him: up over his head, a little ahead of it. turn: fn(t) -> degrees."""
    def at(t, w=1.0):
        q = turn(t)
        p = v3(-0.17, 2.44, 0.10) + chain_anim.direction(q + 30.0, 0.0) * 0.15
        d = normalize(v3(0, 1.45, 0) + chain_anim.direction(q, -6.0) * 2.2 * S - p)
        x = normalize(np.cross(v3(0, 1, 0), d))
        return w, p, np.column_stack([x, np.cross(d, x), d])
    return at


def whirl_sway(a, turn, w=lambda t: 1.0):
    """He leans against the pull of the anchor."""
    def fn(bone, t):
        k = {"spine": 7.0, "chest": 4.0, "hips": 3.0}.get(bone)
        if k is None:
            return None
        q = math.radians(turn(t) + 20.0)
        k *= w(t)
        return (-k * math.cos(q), 0.0, k * math.sin(q))
    a.overlay(fn)


def standing():
    """The anchor on his shoulder: he breathes under it, shifts his weight, looks along the quay, and heaves it into a better place."""
    T = 6.4
    a = Anim("idle", T, STANCE, loop=True)
    n = lambda k: 2 * math.pi * k / T
    b = lambda t, *q: anchor_anim.smooth(t, q[0], q[1]) * (1 - anchor_anim.smooth(t, q[2], q[3]))

    def fn(bone, t):
        look = 26 * b(t, 0.6, 1.2, 1.9, 2.5) - 30 * b(t, 2.2, 2.9, 3.6, 4.2)
        heave = b(t, 4.60, 4.80, 4.84, 5.05)
        dip = b(t, 4.35, 4.58, 4.64, 4.80) + 0.6 * b(t, 5.0, 5.12, 5.16, 5.5)
        if bone == "root":
            return (0.026 * math.sin(n(1) * t), 0.006 * math.sin(n(3) * t) - 0.035 * dip + 0.012 * heave, 0)
        if bone == "hips":
            return (0, 1.5 * math.sin(n(1) * t + 0.4), 1.8 * math.sin(n(1) * t))
        if bone == "spine":
            return (3.0 * dip - 3.0 * heave, 0.10 * look, -2.0 * math.sin(n(1) * t) + 3.0 * heave)
        if bone == "chest":
            return (2.2 * math.sin(n(3) * t) + 3.0 * dip - 5.0 * heave, 0.10 * look, 2.5 * heave)
        if bone == "neck":
            return (0, 0.35 * look, 0)
        if bone == "head":
            return (-1.4 * math.sin(n(3) * t) + 4.0 * dip, 0.55 * look, 0.05 * look)
        if bone == "forearm_L":
            return (1.5 * math.sin(n(3) * t + 0.6), 0, 0)
        return None
    a.overlay(fn)
    return move(a, 30, carry=[(0, 1)])


def pacing(name, way, T, duty=0.64):
    """Steps in any direction (x, z metres a second), the anchor on his shoulder: he sways under the weight."""
    a = Anim(name, T, STANCE, loop=True)
    w = 2 * math.pi / T
    ahead = way[1] / math.hypot(*way)

    def fn(bone, t):
        s, f, u = math.cos(w * (t - 0.32 * T)), math.sin(w * (t - 0.32 * T)), math.cos(2 * w * (t - 0.32 * T))     # +1: on the left leg; the left leg behind; a foot under him
        if bone == "root":
            return (0.040 * s, -0.045 + 0.016 * u, 0.0)
        if bone == "hips":
            return (3.0 * ahead, 5.0 * ahead * f, 2.4 * s)
        if bone == "spine":
            return (2.0 * ahead, -2.5 * ahead * f, -2.6 * s)
        if bone == "chest":
            return (0.8 * u, -2.5 * ahead * f, -1.2 * s)
        if bone == "head":
            return (-3.0 * ahead - 0.6 * u, 1.5 * ahead * f, 1.0 * s)
        if bone == "upperarm_L":
            return (9.0 * ahead * f, 0, 0)
        return None
    a.overlay(fn)

    def foot(home, phase):
        span = (way[0] * T * duty, way[1] * T * duty)

        def at(t):
            u = (t / T + phase) % 1.0
            x, z, yaw = home
            if u < duty:
                q = u / duty
                return v3(x + span[0] * (0.5 - q), z + span[1] * (0.5 - q), yaw), 0.0, 22.0 * max(0.0, ahead) * anchor_anim.smooth(q, 0.70, 1.0) + 8.0 * (1 - abs(ahead)) * anchor_anim.smooth(q, 0.75, 1.0)
            q = (u - duty) / (1.0 - duty)
            e = q * q * (3 - 2 * q) * 0.7 + q * 0.3
            toe = 22.0 * max(0.0, ahead) * (1 - anchor_anim.smooth(q, 0.0, 0.5)) - 10.0 * max(0.0, ahead) * math.sin(math.pi * anchor_anim.smooth(q, 0.4, 1.0)) + 8.0 * (1 - abs(ahead)) * (1 - anchor_anim.smooth(q, 0.0, 0.4))
            return v3(x + span[0] * (e - 0.5), z + span[1] * (e - 0.5), yaw), 0.095 * math.sin(math.pi * q ** 0.8), toe
        return at
    near = abs(ahead)
    left, right = (0.215 - 0.05 * near, 0.150 - 0.12 * near, 12.0), (-0.255 + 0.07 * near, -0.170 + 0.14 * near, -20.0)
    a.meta["ground_speed"] = round(math.hypot(*way) * S * (1 if way[1] >= 0 or way[0] else -1), 3)
    if way[0]:
        a.meta["way"] = [round(way[0] * S, 3), round(way[1] * S, 3)]
    return move(a, 30, carry=[(0, 1)], feet={"L": foot(left, 0.0), "R": foot(right, 0.5)})


def skarn_anims():
    A = []
    S_ = STANCE
    A += [standing(), pacing("walk", (0.0, 1.75), 1.04), pacing("side_l", (1.35, 0.0), 0.90), pacing("side_r", (-1.35, 0.0), 0.90), pacing("backstep", (0.0, -1.35), 0.92)]

    a = Anim("run", 0.80, merge(S_, {"root": (0, -0.045, 0), "hips": (0, 0, 0), "spine": (13, 0, 0), "chest": (4, 0, 0), "neck": (0, 0, 0), "head": (-12, 0, 0),
                                     "upperarm_L": (-8, 0, 20), "forearm_L": (-58, 0, 0)}), loop=True)
    a.overlay(run_overlay(0.80, amp=43, knee=84, bob=0.055, arm=16, twist=7, lean=4, duty=0.33, speed=4.0, arms_free=False))
    A.append(move(a, 30, carry=[(0, 1)], feet={}))

    # a broad sweep from right to left: the anchor comes off his shoulder and drags behind him first
    a = Anim("attack", 1.60, S_)
    a.key(0.26, merge(torso(-52, 8, -22, (0, -0.10, -0.06), look=-20), {"upperarm_L": (-44, 0, 20), "forearm_L": (-62, 0, 0), "ikL": (0.4, -0.24, 0)}), "smooth")
    a.key(0.52, merge(torso(-66, 14, -30, (0, -0.15, -0.10), look=-24), {"ikL": CHAIN}), "smooth")
    a.key(0.78, merge(torso(4, 10, 6, (0, -0.15, 0.20)), {"ikL": CHAIN}), "in")
    a.key(1.00, sweep_end(), "out")
    a.key(1.24, merge(torso(30, 0, 10, (0, -0.08, 0.10), look=10), {"ikL": FREE}), "smooth")
    a.key(1.60, S_)
    move(a, carry=[(0, 1), (0.05, 1), (0.22, 0), (1.36, 0), (1.52, 1)],
         feet={"L": [FL, (0.46, 0.70, *STEP[0]), (1.14, 1.44, *FL)], "R": [FR, (0.06, 0.30, -0.350, -0.300, -58), (0.74, 0.92, *STEP[1], 0.0), (1.22, 1.50, *FR)]},
         heel={"R": [(0, 0), (0.70, 0), (0.86, 34), (1.10, 30), (1.24, 0)]},
         whip=[(0.0, *ON), (0.20, -156, 14, 0.32), (0.36, -140, -20, 0.80), (0.54, -116, -21, 1.70), (0.66, -76, -8, 2.10, "lin"), (0.78, 0, -4, 2.25, "lin"), (0.88, 66, -2, 2.15, "lin"),
               (1.00, 126, 2, 1.55, "out"), (1.16, 112, 34, 0.80), (1.30, 60, 84, 0.42), (1.44, 14, 130, 0.30), (1.60, *OVER)],
         led=[(0.0, 0.0), (0.16, 1.0), (1.02, 1.0), (1.42, 0.0)], out=[(0.0, 0.0), (0.16, 0.0), (0.26, 1.0), (1.36, 1.0), (1.48, 0.0)], roll=[(0.0, 22), (0.30, 80), (1.1, 80), (1.5, 22)], slack=1.25 * S)
    a.hit(0.78)
    A.append(a)

    # and back again, from left to right
    a = Anim("attack2", 1.45, sweep_end())
    a.key(0.26, merge(torso(70, 14, 34, (0, -0.18, 0.10), look=34), {"ikL": (0.0, -0.24, 0), "upperarm_L": (-6, 0, 40), "forearm_L": (-40, 0, 0)}), "smooth")
    a.key(0.58, merge(torso(2, 12, 0, (0, -0.17, 0.24)), {"ikL": FREE, "upperarm_L": (-20, 0, 52), "forearm_L": (-48, 0, 0)}), "in")
    a.key(0.80, merge(torso(-52, 8, -24, (0, -0.15, 0.18), look=-20), {"ikL": FREE, "upperarm_L": (-34, 0, 40), "forearm_L": (-70, 0, 0)}), "out")
    a.key(1.06, merge(torso(-40, 4, -12, (0, -0.08, 0.06), look=-12), LEFT), "smooth")
    a.key(1.45, S_)
    move(a, carry=[(0, 0), (1.14, 0), (1.36, 1)],
         feet={"L": [STEP[0], (0.90, 1.16, *FL)], "R": [STEP[1], (0.24, 0.50, 0.020 - 0.36, 0.060, -40), (1.10, 1.36, *FR)]},
         heel={"R": [(0, 32), (0.24, 26), (0.40, 0)]},
         whip=[(0.0, 126, 2, 1.55), (0.14, 140, -8, 1.62), (0.30, 136, -13, 1.80), (0.44, 92, -10, 2.10, "in"), (0.58, 4, -5, 2.25, "lin"), (0.69, -66, -2, 2.10, "lin"), (0.82, -128, 4, 1.45, "out"),
               (0.98, -158, 16, 0.80), (1.14, -168, 34, 0.42), (1.30, *ON)],
         led=[(0.0, 1.0), (1.16, 1.0), (1.34, 0.0)], out=[(0.0, 1.0), (1.18, 1.0), (1.32, 0.0)], roll=[(0.0, 80), (0.20, 100), (0.9, 100), (1.3, 22)], slack=1.25 * S)
    a.hit(0.58)
    A.append(a)

    # both hands on the shank, over his head and down: it bites into the ground and he has to tear it loose
    high = merge(torso(0, -20, 0, (0, 0.0, -0.13), nod=6), {"upperarm_R": (-172, 0, -10), "forearm_R": (-22, 0, 0), "weapon@aim": (0, -122, 90), "ikL": SHAFT})
    a = Anim("attack3", 2.55, S_)
    a.key(0.26, merge(torso(-10, -4, 0, (0, -0.07, -0.05)), {"upperarm_R": (-100, 0, -18), "forearm_R": (-74, 0, 0), "weapon@aim": (6, -122, 60), "ikL": (0.7, 0.40, 0)}), "smooth")
    a.key(0.54, merge(high, torso(0, -14, 0, (0, -0.02, -0.10), nod=4), {"weapon@aim": (0, -112, 90)}), "smooth")
    a.key(0.80, high, "smooth")
    a.key(0.95, merge(torso(0, 60, 0, (0, -0.40, 0.30), nod=6), {"upperarm_R": (-72, 0, -8), "forearm_R": (-10, 0, 0), "weapon@aim": (0, 34, 90), "ikL": SHAFT}), "in")
    a.key(1.10, merge(torso(0, 64, 0, (0, -0.44, 0.32), nod=4), {}), "out")
    a.key(1.34, merge(torso(0, 50, 0, (0, -0.36, 0.20)), {}), "smooth")
    a.key(1.52, merge(torso(-4, 40, 0, (0, -0.40, 0.02), nod=-6), {}), "smooth")
    a.key(1.68, merge(torso(0, 54, 0, (0, -0.38, 0.20)), {}), "smooth")
    a.key(1.92, merge(torso(-6, 42, 0, (0, -0.42, 0.07), nod=-10), {}), "in")
    a.key(2.08, merge(torso(-16, -4, -6, (0, -0.16, -0.12)), {"upperarm_R": (-96, 0, -14), "forearm_R": (-60, 0, 0), "weapon@aim": (4, -40, 70), "ikL": (0.8, 0.40, 0)}), "out")
    a.key(2.30, merge(torso(-18, -4, 0, (0, -0.08, -0.05)), LEFT, {"upperarm_R": (-70, 0, -16), "forearm_R": (-96, 0, 0), "weapon@aim": (14, -116, 40), "ikL": (0, 0.40, 0)}), "smooth")
    a.key(2.55, S_)
    move(a, carry=[(0, 1), (0.04, 1), (0.24, 0), (2.24, 0), (2.46, 1)], stuck=(0.0, 0.08, 1.88, 0, -32, 90), pin=[(0, 0), (0.86, 0), (0.95, 1, "in"), (1.93, 1), (2.03, 0)], dig=[(0, 0), (0.90, 0), (0.95, 0.29), (1.93, 0.29), (2.0, 0)],
         up=[(0, 0, -0.10, 0.35, 0.40), (0.10, 0, -0.10, 0.35, 0.40), (0.34, 1, -0.08, 0.42, 0.44), (0.54, 1, -0.03, 0.54, 0.42), (0.82, 1, -0.02, 0.60, 0.36), (0.92, 0, -0.02, 0.40, 0.50)],
         feet={"L": [FL, (0.62, 0.86, 0.250, 0.620, 12), (2.06, 2.34, *FL)], "R": [FR, (0.30, 0.52, -0.270, -0.330, -28), (2.20, 2.46, *FR)]},
         heel={"R": [(0, 0), (0.80, 0), (0.95, 40), (1.20, 36), (1.50, 0)]})
    a.hit(0.95)
    A.append(a)

    # straight up at arms' length, and down with all his weight: the ground jumps and the sea runs out ahead of him
    top = merge(torso(0, -16, 0, (0, 0.035, -0.06), nod=-14), {"upperarm_R": (-176, 0, -8), "forearm_R": (-10, 0, 0), "weapon@aim": (0, -94, 0), "ikL": SHAFT})
    a = Anim("wave", 2.40, S_)
    a.key(0.28, merge(torso(-8, 4, 0, (0, -0.12, -0.02)), {"upperarm_R": (-90, 0, -18), "forearm_R": (-84, 0, 0), "weapon@aim": (6, -112, 14), "ikL": (0.8, 0.40, 0)}), "smooth")
    a.key(0.62, merge(top, {"weapon@aim": (0, -90, 0)}), "smooth")
    a.key(1.00, top, "smooth")
    a.key(1.16, merge(torso(0, 52, 0, (0, -0.52, 0.22), nod=-10), {"upperarm_R": (-70, 0, -8), "forearm_R": (-12, 0, 0), "weapon@aim": (0, 36, 0), "ikL": SHAFT}), "in")
    a.key(1.36, merge(torso(0, 56, 0, (0, -0.55, 0.22), nod=-18), {}), "out")
    a.key(1.72, merge(torso(0, 50, 0, (0, -0.52, 0.18), nod=-24), {}), "smooth")
    a.key(1.98, merge(torso(-10, 14, 0, (0, -0.22, 0.04)), {"upperarm_R": (-90, 0, -16), "forearm_R": (-70, 0, 0), "weapon@aim": (6, -60, 14), "ikL": (0.6, 0.40, 0)}), "smooth")
    a.key(2.18, merge(torso(-16, 2, 0, (0, -0.08, 0)), LEFT, {"upperarm_R": (-66, 0, -16), "forearm_R": (-100, 0, 0), "weapon@aim": (16, -120, 18), "ikL": (0, 0.40, 0)}), "smooth")
    a.key(2.40, S_)
    move(a, carry=[(0, 1), (0.04, 1), (0.24, 0), (2.10, 0), (2.32, 1)], stuck=(0.0, 0.03, 1.88, 0, -37, 0), pin=[(0, 0), (1.06, 0), (1.16, 1, "in"), (1.76, 1), (1.88, 0)], dig=[(0, 0), (1.10, 0), (1.16, 0.075), (1.78, 0.075), (1.86, 0)],
         up=[(0, 0, -0.10, 0.30, 0.42), (0.10, 0, -0.10, 0.30, 0.42), (0.34, 1, -0.06, 0.36, 0.48), (0.64, 1, -0.02, 0.58, 0.42), (1.00, 1, -0.02, 0.62, 0.38), (1.13, 0, -0.02, 0.40, 0.50)],
         feet={"L": [FL, (0.96, 1.12, 0.260, 0.560, 10), (1.86, 2.16, *FL)], "R": [FR, (0.96, 1.14, -0.240, -0.560, -8, 0.05), (1.80, 2.06, *FR)]},
         heel={"L": [(0, 0), (0.45, 0), (0.70, 16), (0.94, 16), (1.0, 0)], "R": [(0, 0), (0.45, 0), (0.70, 16), (0.94, 20), (1.16, 66), (1.70, 66), (1.90, 0)]})
    a.hit(1.16)
    A.append(a)

    # somebody too close: the arm with the chain round it
    a = Anim("bash", 0.86, S_)
    a.key(0.22, merge(torso(34, -2, 16, (0, -0.09, -0.12), look=4), {"upperarm_L": (-18, 0, 58), "forearm_L": (-112, 0, 0)}), "smooth")
    a.key(0.34, merge(torso(-40, 16, -14, (0, -0.15, 0.30), look=-4), {"upperarm_L": (-82, 0, 2), "forearm_L": (-86, 0, 0)}), "in")
    a.key(0.46, merge(torso(-44, 14, -16, (0, -0.15, 0.32), look=-4), {"upperarm_L": (-78, 0, 6), "forearm_L": (-80, 0, 0)}), "out")
    a.key(0.86, S_)
    move(a, carry=[(0, 1)], feet={"L": [FL, (0.14, 0.32, 0.200, 0.660, 4), (0.54, 0.78, *FL)], "R": [FR]}, heel={"R": [(0, 0), (0.22, 0), (0.36, 30), (0.50, 26), (0.66, 0)]})
    a.hit(0.34)
    A.append(a)

    # cast on the long chain, straight ahead: it digs in, and he leans on the chain
    pull = merge(torso(-24, -13, -8, (0, -0.25, -0.12), nod=8), {"ikL": (1, 0.34, 0)})
    hooked = (0.0, 0.34, CAST, 0, 8, 90)
    a = Anim("throw", 2.45, S_)
    a.key(0.28, merge(torso(-38, -4, -14, (0, -0.08, -0.08), look=-6), {"upperarm_L": (-66, 0, 26), "forearm_L": (-34, 0, 0)}), "smooth")
    a.key(0.58, merge(torso(-60, -12, -24, (0, -0.13, -0.18), look=-10), {"upperarm_L": (-84, 0, 18), "forearm_L": (-14, 0, 0)}), "smooth")
    a.key(0.78, merge(torso(-8, 4, 2, (0, -0.10, 0.12)), {"upperarm_L": (-50, 0, 40), "forearm_L": (-40, 0, 0)}), "in")
    a.key(0.90, merge(torso(32, 28, 18, (0, -0.19, 0.34)), {"upperarm_L": (10, 0, 40), "forearm_L": (-46, 0, 0)}), "lin")
    a.key(1.12, merge(torso(38, 34, 20, (0, -0.22, 0.36)), {}), "out")
    a.key(1.42, merge(torso(0, 10, 0, (0, -0.17, 0.14)), {"ikL": (1, 0.34, 0)}), "smooth")
    a.key(1.70, pull, "smooth")
    a.key(1.90, merge(torso(-8, 4, 0, (0, -0.18, 0.05)), {}), "smooth")
    a.key(2.16, merge(pull, torso(-26, -17, -9, (0, -0.27, -0.16), nod=10)), "smooth")
    a.key(2.45, pull, "smooth")
    move(a, carry=[(0, 1), (0.04, 1), (0.24, 0)], feet={"L": [FL, (0.56, 0.82, *CAST_L)], "R": [FR, (0.10, 0.32, -0.320, -0.320, -62), (0.88, 1.06, *CAST_R, 0.03)]},
         heel={"R": [(0, 0), (0.80, 0), (0.92, 30), (1.02, 36), (1.36, 0)]},
         whip=[(0.0, *OVER), (0.20, 9, 150, 0.34), (0.42, 6, 184, 0.80), (0.60, 4, 194, 0.95), (0.70, 2, 168, 1.10, "in"), (0.80, 0, 100, 1.50, "lin"), (0.88, 0, 34, 2.30, "lin"), (0.98, 0, 6, 3.2, "lin"), (1.20, 0, 0, 3.4), (1.42, 0, -10, 3.4), (2.45, 0, -10, 3.4)],
         way=[(0.86, 0, 3.10, 3.20, 0, 30, 60), (0.96, 0, 2.05, 6.30, 0, -4, 74, "lin"), (1.05, 0, 1.30, 8.90, 0, -16, 84, "lin"), (1.12, 0, 0.36, CAST + 0.25, 0, -24, 90, "lin"), (1.20, 0, 0.42, CAST + 0.20, 0, -4, 90, "out"), (1.34, *hooked)],
         fly=[(0, 0), (0.84, 0), (0.95, 1)], led=[(0.0, 0.0), (0.18, 1.0)], out=[(0.0, 0.0), (0.12, 0.0), (0.24, 1.0)], roll=[(0.0, 22), (0.4, 60)],
         sag=[(0, 0.04), (0.88, 0.05), (1.02, 0.45), (1.20, 1.5), (1.42, 1.7), (1.62, 0.30), (1.72, 0.16), (1.90, 0.9), (2.10, 0.14), (2.45, 0.16)], dig=[(0, 0), (1.05, 0), (1.12, 0.32), (2.45, 0.32)], slack=1.25 * S)
    a.hit(0.92, 1.12)
    a.meta["reach"] = CAST
    A.append(a)

    # and tears it back along the same line
    a = Anim("haul", 1.70, pull)
    a.key(0.14, merge(torso(-14, 2, -2, (0, -0.22, 0.02)), {}), "smooth")
    a.key(0.34, merge(torso(-52, -14, -22, (0, -0.24, -0.26), look=-14, nod=8), {"ikL": (1, 0.34, 0)}), "in")
    a.key(0.62, merge(torso(-60, -8, -26, (0, -0.20, -0.24), look=-16), {"ikL": (0.7, 0.34, 0)}), "out")
    a.key(0.94, merge(torso(-32, 14, -10, (0, -0.18, -0.06), look=-8), {"ikL": (0, 0.34, 0), "upperarm_L": (-60, 0, 36), "forearm_L": (-30, 0, 0)}, CATCH), "smooth")
    a.key(1.16, merge(torso(-22, 4, -6, (0, -0.12, -0.06), look=-4), LEFT, CATCH, {"weapon@aim": (-4, -34, 62)}), "smooth")
    a.key(1.42, merge(torso(-18, -4, 0, (0, -0.07, -0.05)), LIFTED), "smooth")
    a.key(1.70, S_)
    move(a, carry=[(0, 0), (1.38, 0), (1.60, 1)], feet={"L": [CAST_L, (1.10, 1.40, *FL)], "R": [CAST_R, (0.12, 0.34, -0.400, -0.560, -60, 0.05), (1.28, 1.56, *FR)]},
         whip=[(0.0, 0, -10, 3.4), (0.34, -4, -8, 3.4), (0.94, -8, -14, 0.80), (1.70, -8, -14, 0.80)],
         way=[(0.0, *hooked), (0.26, *hooked), (0.38, 0, 0.62, CAST - 1.3, 0, 4, 70, "in"), (0.50, 0, 0.30, CAST - 3.4, 4, 2, 40, "lin"), (0.62, 0, 0.55, CAST - 5.5, -3, 0, 64, "lin"), (0.74, 0, 0.32, CAST - 7.1, 2, -4, 40, "lin"), (0.86, -0.10, 0.62, CAST - 8.0, 0, -8, 60, "lin"), (1.00, -0.26, 0.98, CAST - 8.5, -2, 6, 62, "out")],
         fly=[(0, 1)], led=[(0.0, 1.0), (0.74, 1.0), (0.98, 0.0)], out=[(0.0, 1.0), (0.88, 1.0), (1.06, 0.0)],
         sag=[(0, 0.16), (0.14, 0.60), (0.26, 0.05), (0.40, 0.10), (0.62, 0.25), (1.0, 0.05)], dig=[(0, 0.32), (0.28, 0.32), (0.34, 0.0)], slack=1.25 * S)
    a.hit(0.36, 0.86)
    A.append(a)

    # round and round over his head
    turn = lambda t: -120.0 + 360.0 * t / WHIRL
    arms = {"upperarm_L": (-24, 0, 62), "forearm_L": (-46, 0, 0), "upperarm_R": (-170, 0, -14), "forearm_R": (-30, 0, 0), "weapon@aim": (0, -20, 0)}
    body = merge(torso(0, 8, 0, (0, -0.10, 0.0), nod=4), arms)
    steps = {s: anchor_anim.walker(p, WHIRL_SPEED, WHIRL * 1.0, ph) for s, p, ph in (("L", (0.235, 0.06, 10), 0.0), ("R", (-0.235, 0.06, -12), 0.5))}
    here = {s: tuple(f(0.0)[0]) for s, f in steps.items()}
    heels = {s: f(0.0)[2] for s, f in steps.items()}
    low = lambda t: -5.0 + 4.0 * math.cos(math.radians(turn(t) - 200.0))
    L0 = 1.10
    a = Anim("whirl_in", L0, S_)
    a.key(0.24, merge(torso(-40, 8, -18, (0, -0.12, -0.05), look=-14), {"upperarm_L": (-40, 0, 40), "forearm_L": (-50, 0, 0), "upperarm_R": (-90, 0, -30), "forearm_R": (-60, 0, 0)}), "smooth")
    a.key(0.52, merge(torso(4, 8, 4, (0, -0.12, 0.02)), arms), "smooth")
    a.key(L0, body, "smooth")
    hand = whirl_hand(lambda t: turn(t - L0))
    whirl_sway(a, lambda t: turn(t - L0), lambda t: anchor_anim.smooth(t, 0.4, L0))
    move(a, carry=[(0, 1), (0.04, 1), (0.20, 0)], feet={"L": [FL, (0.46, 0.72, *here["L"])], "R": [FR, (0.76, 1.02, *here["R"])]}, heel={"R": [(0, 0), (1.0, 0), (L0, heels["R"])]},
         hand_R=lambda t: hand(t, anchor_anim.smooth(t, 0.12, 0.46)),
         path=[(0.0, *ON), (0.12, -156, 14, 0.36), (0.23, -122, -12, 0.80), (0.36, -68, -14, 1.35), (0.50, -12, -9, 1.75), (0.65, turn(0.65 - L0) + 360, low(0.65 - L0), 2.0), (0.80, turn(0.80 - L0) + 360, low(0.80 - L0), 2.15), (0.95, turn(0.95 - L0) + 360, low(0.95 - L0), 2.2),
               (L0, turn(0) + 360, low(0), 2.2)], out=[(0.0, 0.0), (0.10, 0.0), (0.22, 1.0)], roll=[(0.0, 22), (0.3, 70), (L0, 70)], slack=1.30 * S)
    A.append(a)
    a = Anim("whirl", WHIRL, body, loop=True)
    whirl_sway(a, turn)
    a.overlay(lambda bone, t: (0.0, 0.022 * math.cos(4 * math.pi * (t / WHIRL - 0.31)) - 0.015, 0.0) if bone == "root" else None)
    hand2 = whirl_hand(turn)
    move(a, feet=steps, hand_R=hand2, path=lambda t: (turn(t), low(t), 2.2), out=[(0, 1)], roll=[(0, 70)], slack=1.30 * S)
    a.meta["speed"], a.meta["round"] = WHIRL_SPEED, WHIRL
    A.append(a)
    # his arm gives way: it crashes down, and he does not know where he is
    a = Anim("whirl_out", 2.75, body)
    a.key(0.40, merge(torso(34, 16, 16, (0, -0.17, 0.10), look=20), {"upperarm_R": (-80, 0, -8), "forearm_R": (-20, 0, 0), "upperarm_L": (-10, 0, 56)}), "smooth")
    a.key(0.70, merge(torso(52, 22, 20, (0.02, -0.22, 0.10), look=24, nod=8), {"upperarm_R": (-58, 0, -4), "forearm_R": (-16, 0, 0), "upperarm_L": (-26, 0, 40), "forearm_L": (-70, 0, 0)}), "out")
    a.key(1.02, merge(torso(14, 32, -6, (-0.13, -0.21, 0.0), look=-14, nod=20), {"upperarm_R": (-44, 0, -8), "upperarm_L": (-60, 0, 10), "forearm_L": (-118, 0, 0)}), "smooth")
    a.key(1.40, merge(torso(34, 14, 14, (0.12, -0.17, -0.05), look=48, nod=-6), {"upperarm_R": (-40, 0, -14), "upperarm_L": (-62, 0, 12), "forearm_L": (-120, 0, 0)}), "smooth")
    a.key(1.76, merge(torso(4, 34, -6, (-0.08, -0.21, 0.03), look=-22, nod=16), {"upperarm_R": (-44, 0, -8), "upperarm_L": (-30, 0, 24), "forearm_L": (-70, 0, 0)}), "smooth")
    a.key(2.04, merge(torso(30, 12, 8, (0, -0.15, 0.03), look=4), LEFT, {"upperarm_R": (-50, 0, -14), "forearm_R": (-50, 0, 0)}), "smooth")
    a.key(2.26, merge(torso(-18, 6, -6, (0, -0.12, -0.05), look=-4), LEFT, CATCH, {"weapon@aim": (6, -22, 62)}), "smooth")
    a.key(2.48, merge(torso(-18, -4, 0, (0, -0.07, -0.05)), LIFTED), "smooth")
    a.key(2.75, S_)
    whirl_sway(a, turn, lambda t: 1.0 - anchor_anim.smooth(t, 0.1, 0.5))
    lies = (3.45, STILL[2], 0.95, 74, *STILL[:2])
    move(a, carry=[(0, 0), (2.44, 0), (2.66, 1)], hand_R=lambda t: hand2(t, 1.0 - anchor_anim.smooth(t, 0.06, 0.34)),
         feet={"L": [here["L"], (0.36, 0.60, 0.340, 0.330, 30), (0.98, 1.20, 0.250, 0.060, 14), (2.28, 2.52, *FL)], "R": [here["R"], (0.10, 0.34, -0.250, 0.060, -10), (0.70, 0.96, -0.330, -0.130, -26), (1.44, 1.68, -0.250, -0.120, -20), (2.44, 2.68, *FR)]},
         heel={"R": [(0, heels["R"]), (0.1, 24), (0.34, 0)]},
         whip=[(0.0, -120, low(0), 2.2), (0.15, turn(0.15), low(0.15) - 1, 2.2, "lin"), (0.30, turn(0.30) - 2, -14, 2.1, "lin"), (0.44, 52, -25, 2.0, "lin"), (0.62, 74, -24, 1.95, "out"), (2.02, 72, -26, 1.9), (2.18, 40, -8, 0.90), (2.75, 40, -8, 0.90)],
         led=[(0, 0), (0.10, 0), (0.36, 0.9), (0.9, 0.55), (1.9, 0.55), (2.02, 0.8), (2.16, 0)], way=[(0, *lies), (1.96, *lies), (2.08, 2.30, 0.70, 1.55, 58, -4, 50, "in"), (2.20, 0.75, 1.10, 1.85, 26, 4, 56, "lin"), (2.30, -0.05, 1.25, 1.75, 6, 10, 60, "out")],
         fly=[(0, 0), (0.44, 0), (0.66, 1)], out=[(0, 1), (2.12, 1), (2.28, 0)], roll=[(0, 70), (0.44, 60)], sag=[(0, 0.04), (0.44, 0.10), (0.8, 0.8), (1.95, 0.8), (2.12, 0.05)], dig=[(0, 0), (0.40, 0), (0.46, 0.10), (0.7, 0.02)], slack=1.30 * S)
    a.hit(0.45)
    A.append(a)

    # the anchor stamped down beside him, and a voice that carries over a gale
    a = Anim("roar", 2.10, S_)
    a.key(0.24, merge(torso(-6, -6, 0, (0, 0.0, -0.04)), {"upperarm_R": (-70, 0, -26), "forearm_R": (-90, 0, 0), "weapon@aim": (-12, 10, 0)}), "smooth")
    a.key(0.42, merge(torso(-10, 14, 0, (0, -0.12, 0.02)), {"upperarm_R": (-22, 0, -26), "forearm_R": (-50, 0, 0), "weapon@aim": (0, 88, 0), "upperarm_L": (-30, 0, 30), "forearm_L": (-90, 0, 0)}), "in")
    a.key(0.72, merge(torso(-6, -16, 0, (0, -0.06, 0.0), nod=-20), {"upperarm_L": (-24, 0, 74), "forearm_L": (-66, 0, 0), "openL": (0.8, 0, 0)}), "smooth")
    a.key(1.30, merge(torso(-4, -20, 0, (0, -0.05, 0.0), nod=-24), {"upperarm_L": (-20, 0, 80), "forearm_L": (-58, 0, 0)}), "smooth")
    a.key(1.62, merge(torso(-10, 4, 0, (0, -0.09, 0.0)), LEFT, {"upperarm_R": (-26, 0, -26), "forearm_R": (-60, 0, 0)}), "smooth")
    a.key(1.82, merge(torso(-14, 0, 0, (0, -0.05, 0.0)), {"upperarm_R": (-76, 0, -22), "forearm_R": (-96, 0, 0), "weapon@aim": (6, -60, 0)}), "smooth")
    a.key(2.10, S_)
    a.overlay(lambda bone, t: (1.6 * math.sin(t * 47.0) * anchor_anim.smooth(t, 0.6, 0.75) * (1 - anchor_anim.smooth(t, 1.25, 1.4)), 0, 0) if bone in ("chest", "head") else None)
    move(a, carry=[(0, 1), (0.03, 1), (0.18, 0), (1.84, 0), (2.03, 1)], stuck=(-0.72, 0.07, 0.26, 0, -86, 20), pin=[(0, 0), (0.30, 0), (0.42, 1, "in"), (1.62, 1), (1.74, 0)], dig=[(0, 0), (0.36, 0), (0.42, 0.06), (1.62, 0.06), (1.72, 0)],
         feet={"L": [FL], "R": [FR]})
    a.hit(0.42)
    A.append(a)

    # out of breath: he hangs on the anchor
    lean = merge(torso(-4, 40, 0, (0, -0.17, -0.08), nod=22), {"upperarm_R": (-60, 0, -12), "forearm_R": (-50, 0, 0), "weapon@aim": (0, 80, 0), "ikL": (1, -0.20, 0)})
    a = Anim("dazed", 2.4, lean, loop=True)
    a.overlay(breathe_overlay(1.2, amt=5.0, bob=0.020))
    a.overlay(lambda bone, t: {"hips": (0, 3.0 * math.sin(2 * math.pi * t / 2.4), 1.5 * math.sin(2 * math.pi * t / 2.4)), "head": (4 * math.sin(2 * math.pi * t / 2.4 + 1), 5 * math.sin(2 * math.pi * t / 2.4), 0)}.get(bone))
    move(a, 30, stuck=(-0.02, 0.07, 0.80, 0, -80, 0), pin=[(0, 1)], dig=[(0, 0.06)], feet={"L": [(0.300, 0.080, 22)], "R": [(-0.300, -0.120, -26)]})
    A.append(a)
    reactions(A)
    entrance(A)
    scaled_roots(A, S)
    return A


def reactions(A):
    S_ = STANCE
    a = Anim("hit", 0.46, S_)
    a.key(0.08, merge(torso(-24, -12, -10, (-0.01, -0.07, -0.07), look=-2, nod=-12), {"upperarm_L": (-22, 0, 34), "forearm_L": (-58, 0, 0)}), "snap")
    a.key(0.18, merge(torso(-20, -6, -8, (-0.01, -0.08, -0.06), look=-2, nod=-2), {}), "smooth")
    a.key(0.46, S_)
    A.append(move(a, carry=[(0, 1)]))
    a = Anim("hit2", 0.46, S_)
    a.key(0.08, merge(torso(8, 16, 14, (0.03, -0.10, 0.03), look=18, nod=12), {"upperarm_L": (-34, 0, 22), "forearm_L": (-76, 0, 0)}), "snap")
    a.key(0.18, merge(torso(4, 14, 10, (0.02, -0.10, 0.02), look=10, nod=6), {}), "smooth")
    a.key(0.46, S_)
    A.append(move(a, carry=[(0, 1)]))

    for n, blow, after in (("hit_b", torso(-10, 24, -2, (0, -0.09, 0.08), look=-2, nod=-24), torso(-12, 14, -1, (0, -0.09, 0.06), look=-2, nod=-8)),
                           ("hit_l", torso(-20, 4, -10, (-0.07, -0.08, 0.0), look=6, nod=2), torso(-17, 4, -6, (-0.05, -0.08, 0.0), look=2, nod=2)),
                           ("hit_r", torso(-4, 6, 16, (0.07, -0.09, 0.0), look=-10, nod=4), torso(-8, 5, 10, (0.05, -0.09, 0.0), look=-4, nod=3))):
        a = Anim(n, 0.46, S_)
        a.key(0.08, merge(blow, {"upperarm_L": (-30, 0, 32), "forearm_L": (-64, 0, 0)}), "snap").key(0.19, merge(after, {}), "smooth").key(0.46, S_)
        A.append(move(a, carry=[(0, 1)]))

    lying = {"root": (0, -0.775, -0.55), "hips": (-86, 0, 0), "spine": (-4, 0, 0), "chest": (0, 0, 0), "neck": (4, 6, 0), "head": (12, 14, 0),
             "upperarm_L": (-16, 0, 64), "forearm_L": (-34, 0, 0), "upperarm_R": (-20, 0, -58), "forearm_R": (-26, 0, 0), "weapon@aim": (-60, 20, 0),
             "thigh_L": (-12, 0, 14), "shin_L": (22, 0, 0), "foot_L": (0, 0, 0), "thigh_R": (-32, 0, -12), "shin_R": (54, 0, 0), "foot_R": (-4, 0, 0)}
    beside = (-1.55, STILL[2], -1.50, -164, *STILL[:2])                                    # where the anchor comes down
    a = Anim("knockdown", 0.90, S_)
    a.key(0.16, merge(torso(-10, -26, -6, (0, -0.16, -0.18), nod=14), {"upperarm_L": (-64, 0, 50), "forearm_L": (-30, 0, 0), "upperarm_R": (-70, 0, -46), "forearm_R": (-40, 0, 0)}), "out")
    a.key(0.52, lying, "in")
    a.key(0.62, {"root": (0, -0.745, -0.56), "head": (4, 14, 0)}, "out")
    a.key(0.76, {"root": (0, -0.775, -0.56), "head": (12, 14, 0)}, "in")
    a.key(0.90, {}, "smooth")
    move(a, carry=[(0, 1), (0.06, 1), (0.18, 0)], way=[(0.0, -0.42, 2.55, -0.55, -165, 50, 22), (0.20, -0.80, 2.30, -0.75, -140, 40, 30), (0.48, *beside[:3], -156, -30, 60, "in"), (0.60, -1.60, 0.24, -1.55, -164, -8, 30, "out"), (0.74, *beside, "in")],
         out=[(0, 0), (0.04, 0), (0.18, 1)], fist=[(0, 0), (0.2, 0), (0.5, 1)], sag=[(0, 0.1), (0.5, 1.0)], feet_w=[(0, 1), (0.34, 1), (0.52, 0)], heel={"L": [(0, 0), (0.12, 0), (0.40, -24)], "R": [(0, 0), (0.12, 0), (0.40, -20)]}, slack=1.45 * S)
    A.append(a)
    a = Anim("getup", 1.35, lying)
    a.key(0.44, merge(torso(-26, 36, -8, (0.03, -0.60, -0.16), nod=6), {"upperarm_L": (-34, 0, 34), "forearm_L": (-20, 0, 0), "upperarm_R": (-40, 0, -30), "forearm_R": (-30, 0, 0), "weapon@aim": (-60, 20, 0),
                      "thigh_L": (-100, 0, 14), "shin_L": (120, 0, 0), "foot_L": (-20, 0, 0), "thigh_R": (-64, 0, -14), "shin_R": (120, 0, 0), "foot_R": (-40, 0, 0)}), "smooth")
    a.key(0.80, merge(torso(-34, 22, -12, (0, -0.24, -0.04), look=-10), {"upperarm_L": (-30, 0, 24), "forearm_L": (-60, 0, 0), "upperarm_R": (-40, 0, -20), "forearm_R": (-60, 0, 0), "weapon@aim": (22, -90, 0)}), "smooth")
    a.key(1.05, merge(torso(-24, 4, -4, (0, -0.10, -0.02), look=-6), LEFT, {"upperarm_R": (-50, 0, -16), "forearm_R": (-100, 0, 0), "weapon@aim": (22, -134, 0)}), "smooth")
    a.key(1.35, S_)
    move(a, carry=[(0, 0), (1.04, 0), (1.24, 1)], whip=[(0.0, -140, -24, 1.0), (0.50, -140, -22, 0.90), (0.72, -146, -10, 0.62), (0.90, -160, 24, 0.40), (1.06, *ON)], led=[(0, 0), (0.42, 0), (0.66, 1), (1.06, 1), (1.22, 0)],
         way=[(0, *beside)], fly=[(0, 1), (0.52, 1), (0.76, 0)], out=[(0, 1), (1.04, 1), (1.18, 0)], fist=[(0, 1), (0.95, 1), (1.18, 0)], sag=[(0, 1.0), (0.45, 0.8), (0.66, 0.05)], roll=[(0, 10), (0.7, 50), (1.06, 22)],
         feet_w=[(0, 0), (0.02, 0), (0.18, 1)], heel={"L": [(0, -46), (0.20, 0)], "R": [(0, -46), (0.12, -40), (0.30, 0)]},      # (he draws his feet in)
         feet={"L": [(0.250, 0.420, 14), (0.06, 0.26, 0.250, 0.060, 14, 0.05), (0.78, 1.0, *FL)], "R": [(-0.270, 0.360, -26), (0.14, 0.36, -0.270, -0.120, -26, 0.05), (1.02, 1.24, *FR)]}, slack=1.45 * S)
    A.append(a)

    # the anchor slides off his shoulder, his knees give, and he goes down like his ship
    down = (-1.22, STILL[2], 1.32, -20, *STILL[:2])
    a = Anim("death", 3.00, S_)
    a.key(0.16, merge(torso(-18, -18, -8, (0, -0.06, -0.08), nod=-16), {"upperarm_L": (-40, 0, 44), "forearm_L": (-40, 0, 0), "upperarm_R": (-50, 0, -34), "forearm_R": (-60, 0, 0)}), "snap")
    a.key(0.62, merge(torso(6, 12, 8, (0.04, -0.14, -0.04), look=16, nod=6), {"upperarm_L": (-46, 0, 14), "forearm_L": (-96, 0, 0), "upperarm_R": (-14, 0, -18), "forearm_R": (-22, 0, 0), "weapon@aim": (-20, 60, 0)}), "smooth")
    a.key(1.18, merge(torso(0, 20, 0, (0, -0.585, 0.02), nod=12), {"upperarm_L": (-34, 0, 16), "forearm_L": (-70, 0, 0), "upperarm_R": (-8, 0, -14), "forearm_R": (-16, 0, 0), "weapon@aim": (-14, 70, 0)}), "in")
    a.key(1.30, merge(torso(0, 28, 0, (0, -0.600, 0.03), nod=16), {}), "out")
    a.key(1.85, merge(torso(0, 6, 0, (0, -0.590, 0.0), nod=-22), {"upperarm_L": (-10, 0, 20), "forearm_L": (-26, 0, 0), "upperarm_R": (-4, 0, -16), "forearm_R": (-14, 0, 0)}), "smooth")
    flat = {"root": (0.03, -0.790, 0.46), "hips": (84, 10, 0), "spine": (4, 0, 0), "chest": (-4, 0, 0), "neck": (-6, 20, 0), "head": (-14, 34, 0), "thigh_L": (2, 0, 10), "shin_L": (14, 0, 0), "foot_L": (40, 0, 0),
            "thigh_R": (-4, 0, -12), "shin_R": (22, 0, 0), "foot_R": (40, 0, 0), "upperarm_L": (-128, 0, 34), "forearm_L": (-40, 0, 0), "upperarm_R": (-10, 0, -34), "forearm_R": (-20, 0, 0), "weapon@aim": (-60, 80, 0)}
    a.key(2.36, flat, "in")
    a.key(2.48, {"root": (0.03, -0.765, 0.47)}, "out")
    a.key(2.62, {"root": (0.03, -0.790, 0.47)}, "in")
    a.key(3.00, {}, "smooth")
    move(a, carry=[(0, 1), (0.10, 1), (0.28, 0)], way=[(0.0, -0.42, 2.50, -0.50, -170, 48, 22), (0.26, -0.72, 2.45, -0.10, -110, 40, 30), (0.58, *down[:3], -34, -30, 60, "in"), (0.70, -1.24, 0.26, 1.38, -20, -8, 30, "out"), (0.84, *down, "in")],
         out=[(0, 0), (0.10, 0), (0.26, 1)], fist=[(0, 0), (0.3, 0), (0.6, 1)], sag=[(0, 0.1), (0.5, 0.9)], feet={"L": [(0.215, 0.150, 16.0), (0.24, 0.42, 0.230, -0.020, 16), (0.94, 1.12, 0.200, -0.480, 6, 0.03)], "R": [FR, (0.66, 0.84, -0.220, -0.460, -8)]},
         heel={"L": [(0, 0), (0.94, 0), (1.14, 66), (2.00, 66), (2.36, 84)], "R": [(0, 0), (0.86, 0), (1.14, 66), (2.00, 66), (2.36, 80)]}, knees=[(0, 0.15), (1.95, 0.15), (2.20, -1.2)], slack=1.50 * S)
    a.hit(0.58)
    A.append(a)


EDGE = -1.0                                                         # the quay's edge behind him when he has climbed out (metres)
HOOKED = (0.0, 0.34, 2.75, 0, 8, 90)                                # and where his anchor holds: its crown, as an.stuck


def entrance(A):
    """He climbs out of the harbour on the chain of his own anchor: "rise_in" (it comes flying over the edge and digs in; he is
    not to be seen yet), then "rise". He stands at the origin in the end; the quay's edge is at z = EDGE behind him."""
    r = lambda x, y, z: (x / S, y / S, z / S)
    palm = np.column_stack([v3(0, 1, 0), v3(0, 0, -1), v3(-1, 0, 0)])                     # his left palm flat on the stones
    fist = anchor_anim.frame_of(0, 4, 0)
    hang = merge(torso(0, 4, 0, r(0, -2.36, -1.42), nod=-18), {"upperarm_L": (-172, 0, 6), "forearm_L": (-10, 0, 0), "upperarm_R": (-172, 0, -6), "forearm_R": (-10, 0, 0), "openL": (0.55, 0, 0), "weapon@aim": (0, 0, 0)})
    hl, hr = v3(0.33, 0.015, EDGE + 0.10), v3(-0.17, 0.060, EDGE + 0.07)
    feet0 = {"L": [(0.0, 0.20, -2.36, -1.40, 8, 42)], "R": [(0.0, -0.20, -2.40, -1.38, -8, 46)]}

    def over_edge(t, a, b):
        """The chain from his fist up to the edge and over it."""
        if a[2] >= EDGE or b[2] <= EDGE:
            return np.array([a, b])
        q = (EDGE + 0.02 - a[2]) / (b[2] - a[2])
        c = a + (b - a) * q
        return np.array([a, v3(c[0], max(c[1], 0.035), EDGE + 0.02), b])

    def flying(t, a, b):
        """The same behind the flying anchor: it trails in a bow, drops on the stones in bends and is then pulled straight."""
        y = over_edge(t, a, b)
        c, L, q = y[-2], float(np.linalg.norm(b - y[-2])), np.linspace(0, 1, 17)[1:-1, None]
        loose = 1.0 - anchor_anim.smooth(t, 1.08, 1.30)
        bow = 0.62 * q * (1 - q) * L * (1.0 - 2.4 * anchor_anim.smooth(t, 0.62, 0.98)) * loose
        bend = np.sin(np.pi * q) * np.sin(2 * math.pi * (1.9 * q - 1.3 * min(t, 0.98))) * 0.07 * L * loose
        m = c + (b - c) * q + bow * v3(0, 1, 0) + bend * v3(1, 0.35 * (1 - anchor_anim.smooth(t, 0.7, 0.95)), 0)
        if b[2] > EDGE:
            m[:, 1] = np.maximum(m[:, 1], 0.035)
        return np.vstack([y[:-1], m, b[None]])

    a = Anim("rise_in", 1.50, merge(hang, torso(0, 4, 0, r(0, -2.60, -1.55), nod=-10)))
    a.key(1.00, {}, "smooth")
    a.key(1.50, hang, "smooth")
    up = lambda t0, t1: (lambda t: anchor_anim.smooth(t, t0, t1))
    wl, wr = up(1.02, 1.24), up(1.16, 1.40)
    move(a, feet={s: anchor_anim.steered([(0.0, k[0][1], k[0][2] - 0.20, k[0][3] - 0.12, k[0][4], k[0][5]), (1.0, k[0][1], k[0][2] - 0.20, k[0][3] - 0.12, k[0][4], k[0][5]), (1.5, *k[0][1:])]) for s, k in feet0.items()},
         hand_L=lambda t: (1.0, hl + v3(0, 0.34, -0.10) * (1 - wl(t)) * (t > 0.9) + v3(0, -0.75, -0.42) * (1 - up(0.80, 1.04)(t)), palm),
         hand_R=lambda t: (1.0, hr + v3(0, 0.26, -0.08) * (1 - wr(t)) * (t > 0.9) + v3(0, -0.80, -0.44) * (1 - up(0.92, 1.18)(t)), fist),
         way=[(0.0, 0, -2.60, -2.30, 0, 66, 60), (0.22, 0, 0.60, -1.95, 0, 74, 66), (0.42, 0, 2.55, -0.95, 0, 48, 74), (0.58, 0, 3.05, 0.40, 0, 14, 80), (0.74, 0, 2.05, 2.05, 0, -26, 86), (0.86, 0, 0.36, 3.15, 0, -30, 90, "lin"),
              (0.96, 0, 0.50, 3.20, 0, -2, 90, "out"), (1.06, 0, 0.36, 3.15, 0, 4, 90, "in"), (1.30, *HOOKED), (1.50, *HOOKED)],
         out=[(0, 1)], sag=[(0, 0.0)], route=flying, dig=[(0, 9), (0.70, 9), (0.80, 0.32), (1.5, 0.32)], floor=[(0, -9)], edge=EDGE, slack=1.60 * S)
    a.hit(0.86, 1.30)
    A.append(a)

    a = Anim("rise", 4.20, hang)
    a.key(0.30, merge(hang, torso(0, 6, 0, r(0, -2.42, -1.42), nod=-20)), "smooth")
    a.key(0.95, merge(hang, torso(0, 16, 0, r(0, -1.42, -1.37), nod=-10)), "smooth")
    a.key(1.40, merge(hang, torso(0, 44, 0, r(0, -1.00, -1.27), nod=-16)), "smooth")
    a.key(1.84, merge(hang, torso(4, 58, 0, r(0.02, -0.80, -1.06), nod=-8)), "smooth")
    low = {"upperarm_L": (-34, 0, 14), "forearm_L": (-78, 0, 0), "upperarm_R": (-22, 0, -14), "forearm_R": (-52, 0, 0), "openL": (0.25, 0, 0)}
    a.key(2.24, merge(torso(2, 44, 0, r(0.02, -0.66, -0.62), nod=14), low, {"weapon@aim": (0, 20, 0)}), "smooth")
    a.key(2.56, merge(torso(0, 30, 0, r(0.0, -0.70, -0.52), nod=22), low), "smooth")
    a.key(2.78, merge(torso(-4, 18, 0, r(0.0, -0.68, -0.50), nod=-10), low), "smooth")
    a.key(3.12, merge(torso(-14, 12, -6, r(0.0, -0.16, -0.16), nod=-2), {"upperarm_L": (-40, 0, 18), "forearm_L": (-60, 0, 0), "ikL": (0.9, 0.34, 0), "openL": (0, 0, 0)}), "smooth")
    a.key(3.34, merge(torso(-48, -12, -20, r(0, -0.17, -0.16), look=-10, nod=4), {"ikL": (1, 0.34, 0)}), "in")
    a.key(3.52, merge(torso(-34, 6, -10, r(0, -0.16, -0.08), look=-8), {"ikL": (0, 0.34, 0), "upperarm_L": (-50, 0, 34), "forearm_L": (-36, 0, 0)}, CATCH), "out")
    a.key(3.66, merge(torso(-26, 4, -6, r(0, -0.14, -0.07), look=-6), LEFT, CATCH, {"weapon@aim": (-4, -34, 62)}), "smooth")
    a.key(3.92, merge(torso(-18, -4, 0, r(0, -0.08, -0.05)), LIFTED), "smooth")
    a.key(4.20, STANCE)
    end = up(1.90, 2.14)
    move(a, carry=[(0, 0), (3.88, 0), (4.10, 1)],
         feet={"L": anchor_anim.steered([*feet0["L"], (0.30, 0.20, -2.40, -1.40, 8, 44), (0.95, 0.20, -1.16, -1.22, 8, -6), (1.38, 0.24, -0.86, -1.26, 10, 6), (1.60, 0.36, 0.02, -1.22, 14, 24), (1.72, 0.36, 0.16, -0.92, 14, 10), (1.90, 0.32, 0.0, -0.46, 14, 0),
                                         (3.20, 0.32, 0.0, -0.46, 14, 0), (3.33, 0.27, 0.10, -0.14, 15, 6), (3.46, FL[0], 0.0, FL[1], FL[2], 0), (4.2, FL[0], 0.0, FL[1], FL[2], 0)]),
               "R": anchor_anim.steered([*feet0["R"], (0.30, -0.20, -2.42, -1.38, -8, 46), (0.95, -0.20, -1.36, -1.22, -8, -4), (1.38, -0.22, -1.02, -1.24, -8, 14), (1.84, -0.25, -0.62, -1.34, -8, 40), (2.02, -0.29, 0.08, -1.30, -10, 50), (2.12, -0.28, 0.16, -1.10, -10, 56),
                                         (2.28, -0.25, 0.0, -0.93, -8, 66), (2.80, -0.25, 0.0, -0.93, -8, 66), (2.95, -0.26, 0.10, -0.60, -20, 30), (3.10, FR[0], 0.0, FR[1] - 0.10, -40, 0), (3.70, FR[0], 0.0, FR[1] - 0.10, -40, 0), (3.80, FR[0], 0.05, FR[1] - 0.05, -36, 6), (3.92, FR[0], 0.0, FR[1], FR[2], 0), (4.2, FR[0], 0.0, FR[1], FR[2], 0)])},
         hand_L=lambda t: (1.0 - end(t), hl, palm), hand_R=lambda t: (1.0 - up(1.96, 2.20)(t), hr, fist),
         whip=[(0.0, 0, -12, 3.0), (3.30, 0, -12, 3.0), (3.60, -6, -8, 0.70), (4.2, -6, -8, 0.70)], led=[(0, 0), (2.80, 0), (3.06, 1), (3.30, 1), (3.50, 0)],
         way=[(0.0, *HOOKED), (3.24, *HOOKED), (3.36, -0.06, 0.70, 2.35, 0, 8, 78, "in"), (3.50, -0.22, 1.02, 1.95, -2, 8, 64, "lin"), (3.60, -0.28, 1.20, 1.85, -4, 16, 62, "out")], fly=[(0, 1)], out=[(0, 1), (3.40, 1), (3.58, 0)],
         sag=[(0, 0.0), (1.95, 0.0), (2.4, 0.7), (2.85, 0.9), (3.22, 0.02), (3.4, 0.1), (3.6, 0.04)], dig=[(0, 0.32), (3.26, 0.32), (3.32, 0.0)], floor=[(0, -9), (1.3, -1.5), (1.84, -0.5), (2.2, 0.0), (4.2, 0.0)], slack=1.60 * S)
    a.hit(3.30)
    A.append(a)


def anchor_prop():
    """skarn_anchor.glb: his anchor as it holds in the quay in the first moment of "rise" (same place, seen from where he will
    stand), its chain running back to the edge and down into the water."""
    sk = Skeleton()
    sk.add("root", None, (0, 0, 0))
    b = Body(sk, scale=S)
    R = anchor_anim.frame_of(*HOOKED[3:])
    o = (v3(HOOKED[:3]) - R[:, 2] * CROWN_Z * S) / S
    anchor(b, o, "root", R)
    ring_ = o + R[:, 2] * anchor_anim.RING_END
    top, out_ = v3(-0.17, 0.042, EDGE + 0.05) / S, v3(-0.17, -0.045, EDGE - 0.035) / S
    line = anchor_anim.along(np.array([ring_, ring_ * 0.5 + top * 0.5 - v3(0, 0.012, 0), top, (top + out_) / 2 + v3(0, 0.018, -0.008), out_, out_ - v3(0, 5.0 / S - np.linalg.norm(ring_ - top) - 0.1, 0)]), 200)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    at = lambda q: np.array([np.interp(q, s, line[:, c]) for c in range(3)])
    n = int(s[-1] / PITCH)
    for i in range(n):
        a, c = at(i * PITCH), at((i + 1) * PITCH)
        d = normalize(c - a)
        side = v3(1, 0, 0)
        stud_link(b, a, c, side if i % 2 == 0 else np.cross(d, side), "root")
    return b.g


CAST = 10.4                                                         # how far the anchor's crown lies from him after a throw (metres)
CAST_L, CAST_R = (0.250, 0.700, 14.0), (-0.290, -0.330, -44.0)      # and his feet
chain_of = tackle           # (scratch previews)
