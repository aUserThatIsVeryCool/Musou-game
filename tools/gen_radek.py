"""Radek Wolny, "the Houndmaster": kennel master of Blackwater Prison until the night he opened the kennels. His body (the
sheepskin coat, the trapper hat, the jute bite sleeve on his left arm), his dogs, and all his moves. His weapon is a kennel
chain, almost five metres of it with a studded collar at the end: what he does not need is wound round his fist
(tools/chain_anim.py)."""
import math

import numpy as np

import chain_anim
import gen_characters as C
import gen_characters_extra as X
import tailor
from fighter_parts import DIGITS, fleece, grounded, lunge, ring, scaled_roots, torso, wool
from gen_characters import (LEGS_NEUTRAL, LEGS_SQUAT, Body, breathe_overlay, buckle, frame, kerchief, make_skeleton, merge, outfit, run_overlay, torso_strap,
                            weapon_origin)
from gen_roster import fix_getup2, whistle
from glb import Anim, normalize, rot_x, rot_z, v3

S = 1.02
FACE = {"head/head-rectangular": 0.5, "head/head-fat-decr": 0.5, "cheek/l-cheek-bones-incr": 0.8, "cheek/l-cheek-volume-decr": 0.7,
        "nose/nose-hump-incr": 0.6, "nose/nose-volume-incr": 0.35, "nose/nose-scale-vert-incr": 0.2, "eyebrows/eyebrows-trans-down": 0.45,
        "eyes/l-eye-bag-incr": 0.7, "head/head-age-incr": 0.6, "ears/l-ear-scale-incr": 0.3, "chin/chin-width-incr": 0.2}
PIECES, PIECE, PITCH = 20, 0.24, 0.048      # the chain: 20 bones with five links each
COLLAR = 0.082                              # from its last link to the middle of the collar
HANG = 0.64                                 # how much of it hangs from his fist when he only carries it


def spiked_collar(b, c, axis, joint, R=0.066):
    """The studded collar at the end of the chain."""
    ax = normalize(v3(axis))
    F = frame(ax, (0, 1, 0) if abs(ax[1]) < 0.9 else (0, 0, 1))
    n = 22
    h, t = 0.019, 0.0055
    rows = []
    for i in range(n):
        a = 2 * math.pi * i / n
        d = F @ v3(math.cos(a), math.sin(a), 0)
        rows.append([v3(c) + d * (R + t) + ax * h, v3(c) + d * (R + t) - ax * h, v3(c) + d * R - ax * h, v3(c) + d * R + ax * h])
    b.loft(rows + [rows[0]], "leather", joint, "cloth", subdiv=0)
    for i in range(12):
        a = 2 * math.pi * i / 12
        d = F @ v3(math.cos(a), math.sin(a), 0)
        b.cone(v3(c) + d * (R + t - 0.002), v3(c) + d * (R + t + 0.030), 0.0085, "steel", joint, "metal", sides=7)


def muzzle_basket(b, c, ax, joint):
    """A wire muzzle: rings and bars."""
    ax = normalize(v3(ax))
    F = frame(ax, (0, 1, 0) if abs(ax[1]) < 0.9 else (0, 0, 1))
    for z, r in ((0.0, 0.052), (0.040, 0.049), (0.080, 0.042), (0.108, 0.026)):
        ring(b, v3(c) + ax * z, ax, r, 0.0032, "steel_dark", joint, segs=16, sides=5)
    for k in range(7):
        a = 2 * math.pi * k / 7
        q = [v3(c) + ax * z + F @ v3(math.cos(a), math.sin(a), 0) * r for z, r in ((0.0, 0.052), (0.040, 0.049), (0.080, 0.042), (0.108, 0.026), (0.116, 0.004))]
        b.tube_path(q, [0.0028] * 5, "steel_dark", joint, "metal", sides=5)


def link(b, a, c, u, joint, w=0.040, r=0.0074, color="steel_dark", n=8, sides=5):
    """One link of round wire from a to c, lying in the plane of (a -> c, u)."""
    a, c = v3(a), v3(c)
    d = normalize(c - a)
    m, h = (a + c) / 2, np.linalg.norm(c - a) * 0.5 + r * 1.9
    q = [m + d * math.cos(t) * h + u * math.copysign(abs(math.sin(t)) ** 0.75, math.sin(t)) * w / 2 for t in np.linspace(0, 2 * math.pi, n)]
    b.tube_path(q + [q[1]], [r] * (n + 1), color, joint, "metal", sides=sides)


def kennel_chain(b, sk):
    """The chain in its bones. At rest it lies beside him: it is only ever seen where the animations put it."""
    o = v3(-1.10, 0.90, -PIECES * PIECE / 2)
    bones = []
    for i in range(PIECES):
        bones.append(f"chain_{i + 1}")
        sk.add(bones[-1], "hips", (o + v3(0, 0, PIECE * i)) * S)
    b.sk = sk
    m = int(round(PIECE / PITCH))
    X_, Y_ = v3(1, 0, 0), v3(0, 1, 0)
    for i, n in enumerate(bones):
        for j in range(m):
            z = PIECE * i + PITCH * j
            link(b, o + v3(0, 0, z), o + v3(0, 0, z + PITCH), X_ if (i * m + j) % 2 == 0 else Y_, n)
    e = o + v3(0, 0, PIECES * PIECE)                      # the snap hook and the collar
    ring(b, e + v3(0, 0, 0.012), (1, 0, 0), 0.0165, 0.0045, "steel", bones[-1], segs=14, sides=6)
    spiked_collar(b, e + v3(0, 0, COLLAR + 0.014), (0, 1, 0), bones[-1], R=0.062)
    sk.flat = bones
    return bones


def solids(k):
    return [("chest", (0, -0.12 * k, -0.01 * k), (0, 0.18 * k, -0.01 * k), 0.150 * k, 0.150 * k), ("spine", (0, -0.02 * k, 0), (0, 0.10 * k, 0), 0.155 * k, 0.150 * k),
            ("hips", (0.06 * k, -0.02 * k, 0), (-0.06 * k, -0.02 * k, 0), 0.175 * k, 0.175 * k), ("head", (0, 0.02 * k, 0.01 * k), (0, 0.17 * k, 0.01 * k), 0.120 * k, 0.130 * k),
            ("thigh_L", (0, 0, 0), (0, -0.44 * k, 0), 0.155 * k, 0.120 * k), ("thigh_R", (0, 0, 0), (0, -0.44 * k, 0), 0.155 * k, 0.120 * k),
            ("shin_L", (0, 0, 0), (0, -0.40 * k, 0), 0.080 * k, 0.075 * k), ("shin_R", (0, 0, 0), (0, -0.40 * k, 0), 0.080 * k, 0.075 * k)]


def H_s(x, a, b):
    return float(tailor.H.smooth(np.array([x], float), a, b)[0])


def build_radek():
    sk = make_skeleton(scale=S)
    sk.loose = {"coat": {"drag": 1.15, "flutter": 0.25}}                                     # sheepskin is heavy
    b = Body(sk, scale=S, hi=True)
    O = outfit("radek")  # his garments' colours are outfit slots (glb.OUTFITS)
    C_, CD, F, TR = O("suede_sheep"), O("suede_sheep_dark"), "fur_fleece", O("olive_dark")
    b.human(muscle=0.45, weight=-0.30, ideal=0.15, age=0.80, face=FACE, width=1.03, depth=1.02, loose=1.22, trousers=1.12, folds=("heavy", "work"))
    b.torso(C_, C_, TR, neckline=0.092, dip=0.05, open_neck="charcoal")
    b.limbs(C_, C_, "brown_dark", TR, TR, "brown_dark", boot_top=0.44, boot="jack", worn=True, blouse=True)
    # the sheepskin coat: leather outside, fleece at the collar, the cuff and the hem
    b.belt(1.0, 1.055, 0.018, "leather")
    b.coat(C_, length=0.52, flare=0.10, folds=8, depth=0.034, lining=F, hem=F, opening=0.17, overlap=0.03, back=0.045, seed=8, thick=0.010, hem_rows=1)
    b.collar("charcoal", h=0.050, gap=0.004, under=True)
    kerchief(b, O("red"), O("red_dark"), top=1.560, thick=0.036, spread=0.044, dip=0.034, gap=0.010, seed=9, size=1.15)
    # fleece: a broad collar turned down over the shoulders, both front edges
    g = np.random.default_rng(4)
    n0 = len(b.g.chunks["cloth"])
    b.collar(F, h=0.060, gap=0.026, fall=0.105, front=0.40, point=0.120, spread=1.0, thick=0.010)
    fleece(b, b.g.chunks["cloth"][n0:], "chest", r=0.0150, per=2900, seed=2, segs=6, keep=lambda q, n: n[1] > -0.25 and (n[0] * q[0] + n[2] * (q[2] + 0.02) > -0.010 or n[1] > 0.6))
    edge = []
    for sx in (1, -1):
        for y in np.arange(1.070, 1.420, 0.0145):
            for dx in (0.0, 0.0135, 0.026):
                p, R = b.on(sx * (0.026 + dx + g.uniform(-0.003, 0.003)), y + g.uniform(-0.003, 0.003), 1, 0.003)
                edge.append((p, R[:, 2]))
    wool(b, edge, 0.0115, lambda p: "chest" if p[1] > 1.24 else "spine", F, seed=3, segs=6, rings=3)
    for y, j in ((1.12, "spine"), (1.21, "spine"), (1.30, "chest")):       # horn toggles
        p, R = b.on(-0.085, y, 1, 0.010)
        b.capsule(p - R[:, 0] * 0.022, p + R[:, 0] * 0.022, 0.0075, 0.006, "gore_bone", j, "metal", sides=8, rings=2)
    # the bite sleeve on the left arm: thick jute quilted in rings, leather at the ends, straps, tooth marks
    J, JD = "canvas_jute", "canvas_jute_dark"
    segs = 26
    rows = [(-0.10, 0.012), (-0.06, 0.034), (0.02, 0.042), (0.14, 0.046), (0.30, 0.046), (0.48, 0.043), (0.66, 0.038), (0.82, 0.032), (0.94, 0.027),
            (1.00, 0.022), (1.01, 0.006)]
    b.loft([b.limb_ring("L", "forearm", t, segs, k) for t, k in rows], J, "forearm_L", "cloth", cap0=True, cap1=True, subdiv=1, colors=[JD, "leather", J, J, J, J, J, J, "leather", JD])
    rows = [(0.44, 0.006), (0.46, 0.024), (0.60, 0.032), (0.78, 0.036), (0.94, 0.036), (1.04, 0.030), (1.06, 0.010)]
    b.loft([b.limb_ring("L", "upperarm", t, segs, k) for t, k in rows], J, "upperarm_L", "cloth", cap0=True, cap1=True, subdiv=1, colors=[JD, "leather", J, J, J, JD])
    for t in (0.20, 0.52, 0.80):                             # straps with buckles
        b.limb_band("L", "forearm", t, t + 0.085, "leather", gap=0.050 - 0.016 * t, lip=0.004)
        c, d, x, z, rx, rz = b.limb_sec("L", "forearm", t + 0.042)
        b.rbox(c + x * (rx + 0.056 - 0.016 * t), (0.030, 0.026, 0.006), "steel", "forearm_L", "metal", bevel=0.002, rot=np.column_stack([-z, d, x]))
    for k in range(26):                                      # torn threads where dogs have held on
        t, a = g.uniform(0.02, 0.9), g.uniform(0, 2 * math.pi)
        c, d, x, z, rx, rz = b.limb_sec("L", "forearm", t)
        o = x * math.cos(a) + z * math.sin(a)
        q = c + o * ((rx + rz) / 2 + 0.047 - 0.018 * t)
        b.seg(q, q + d * g.uniform(0.012, 0.030) * g.choice([-1, 1]) + o * g.uniform(0.004, 0.012), 0.0045, 0.0022, JD, "forearm_L", out=tuple(o), bevel=0.0)
    # fleece cuff on the right arm
    cuff = []
    for a in np.linspace(0, 2 * math.pi, 20)[:-1]:
        for t in (0.74, 0.79, 0.84, 0.885):
            c, d, x, z, rx, rz = b.limb_sec("R", "forearm", t)
            o = x * math.cos(a) + z * math.sin(a)
            cuff.append((c + o * (math.hypot(rx * math.cos(a), rz * math.sin(a)) + 0.010), o))
    wool(b, cuff, 0.0120, "forearm_R", F, seed=5, segs=6, rings=3)
    # belt: buckle, keys of the kennels, a wire muzzle on the left hip, a leather lead
    buckle(b, 1.028, "brass_helmet_dark", "spine", 0.024, w=0.058, h=0.050)
    q = b.ts.point(math.radians(153), 1.0, 0.050)
    ring(b, q + v3(0, -0.045, 0), (1, 0, 0.5), 0.030, 0.0030, "steel", "hips", segs=18, sides=6)
    for k in range(5):
        a = math.radians(-120 + 30 * k)
        d = v3(0.35 * math.cos(a), math.sin(a), 0.6 * math.cos(a))
        c = q + v3(0, -0.045, 0) + normalize(d) * 0.030
        e = normalize(v3(0.10 * math.cos(a), -1, 0.30 * math.cos(a)))
        b.tube(c, c + e * 0.070, 0.0034, 0.0034, "steel_dark", "hips", "metal", sides=6)
        b.rbox(c + e * 0.062 + v3(0.004, 0, 0.007), (0.004, 0.018, 0.016), "steel_dark", "hips", "metal", bevel=0.001)
    q = b.ts.point(math.radians(18), 0.985, 0.075)
    muzzle_basket(b, q, (0.25, -1, 0.1), "hips")
    b.strap([b.ts.point(math.radians(18), 1.03, 0.030), q + v3(0.0, 0.004, 0.0)], 0.018, 0.004, "leather", "hips", outs=[(1, 0, 0.3)])
    torso_strap(b, -0.112, 1.46, 0.150, 1.05, 0.034, "leather", inflate=0.018, thick=0.006, over=1.50)      # the lead, slung across
    for t in (0.30, 0.62):
        x, y = -0.112 + 0.262 * t, 1.46 - 0.41 * t
        p, R = b.on(x, y, 1, 0.028)
        b.rbox(p, (0.040, 0.030, 0.006), "steel", "chest" if y > 1.24 else "spine", "metal", bevel=0.002, rot=R @ rot_z(math.radians(33)))
    # a steel whistle on a cord
    p, R = b.on(0.050, 1.290, 1, 0.026)
    b.tube_path([b.on(0.070, 1.455, 1, 0.030)[0], b.on(0.062, 1.37, 1, 0.026)[0], p + v3(0, 0.02, 0)], [0.0026] * 3, "black", "chest", sides=5)
    whistle(b, p + v3(0, 0.02, 0), v3(-0.1, -1, 0.15), "chest")
    # head: a weathered man of sixty, grey beard, a scar over the brow; a trapper hat with its flaps down
    b.face(dict(skin=(208, 154, 126), brows=(150, 146, 140), hair=(150, 146, 140), iris=(120, 150, 168), stubble=0.8, stubble_col=(120, 116, 112), lines=1.0,
                tired=0.6, dirt=0.18, brow_w=1.55, blush=0.6, scars=(((0.024, 0.040), (0.034, 0.012), (0.044, -0.022)),), seed=301),
           mood={"browDown": 0.35, "eyeSquint": 0.35, "browInnerUp": 0.10, "mouthPress": 0.10}, lash=0.5, top=1.79)
    h = b.hair("hair_grey", seed=21)
    h.cap(h=0.006, top=40)
    h.crop(count=150, length=0.036, h=0.010, flow=lambda a, e: (0.3 if a > 0 else -0.3, -1.0), width=0.016, lift=0.5, tip=0.3, keep=lambda a, e: e < 16 and abs(a) > 60)
    h.beard(chin=0.062, cheek=0.026, moustache=0.040, count=210, width=0.0145, h=0.010, lift=0.30, weight=2.6, comb=1.0, ragged=0.22,
            cols=((104, 100, 96), (150, 146, 140), (196, 192, 184)))
    base = v3(0, 1.755, -0.006)
    R = rot_x(math.radians(-5))
    C.dome(b, base, [(0.100, -0.006), (0.110, 0.002), (0.117, 0.030), (0.114, 0.060), (0.096, 0.088), (0.062, 0.104), (0.026, 0.110), (0.0, 0.111)], CD, R=R, segs=30,
           mat="cloth")
    for k in range(3):                                       # its seams
        a = math.radians(90 * k - 90)
        q = [base + R @ v3(r * 0.94 * math.cos(a), y, r * 1.06 * math.sin(a)) for r, y in ((0.1185, 0.030), (0.1155, 0.061), (0.097, 0.090), (0.063, 0.1065), (0.026, 0.1125))]
        b.tube_path(q, [0.0022] * 5, "leather", "head", sides=6)
    tuft = []
    for a in np.radians(np.linspace(-64, 64, 22)):           # the flap turned up in front
        for y, r in ((0.004, 0.1160), (0.0155, 0.1205), (0.027, 0.1230), (0.0385, 0.1235), (0.051, 0.1215)):
            tuft.append((base + R @ v3(math.sin(a) * r * 0.97, y - 0.006 * abs(a), math.cos(a) * r * 1.07), v3(math.sin(a), 0.15, math.cos(a))))
    wool(b, tuft, 0.0122, "head", F, seed=6, segs=6, rings=3)
    for sx in (1, -1):                                       # the ear flaps
        tuft = []
        for y in np.linspace(0.030, -0.098, 12):
            w = 0.052 * (1 - 0.42 * H_s(-y, 0.03, 0.10))
            for z in np.linspace(-w, w, 8):
                x = 0.1085 + 0.006 * math.cos(z * 20) + 0.014 * H_s(-y, 0.0, 0.09)
                tuft.append((base + v3(sx * x, y, -0.004 + z), v3(sx, 0.0, 0.2 * z / 0.05)))
        wool(b, tuft, 0.0122, "head", F, seed=7 + sx, segs=6, rings=3)
        q = base + v3(sx * 0.122, -0.100, 0.000)
        b.strap([q, q + v3(sx * 0.004, -0.045, 0.008), q + v3(sx * 0.001, -0.085, 0.018)], 0.010, 0.003, "leather", "head", outs=[(sx, 0, 0.2)])
    # the chain: three turns round the fist, two round the wrist, the rest on bones of its own
    o = weapon_origin(b)
    for k, z in enumerate((-0.030, 0.002, 0.034)):
        pts = [o + v3(math.cos(a) * 0.047, math.sin(a) * 0.053 - 0.004, z + 0.018 * (a - 0.4) / 6.3 - 0.009) for a in np.linspace(0.4, 0.4 + 2 * math.pi, 10)]
        for i in range(9):
            m = normalize((pts[i] + pts[i + 1]) / 2 - o - v3(0, 0, z))
            link(b, pts[i], pts[i + 1], m if i % 2 else v3(0, 0, 1), "hand_R", w=0.030, r=0.0056, n=8, sides=5)
    c, d, x, z, rx, rz = b.limb_sec("R", "forearm", 0.965)
    pts = [c + d * 0.030 * (a / 12.6 - 0.5) + (x * math.cos(a) * (rx + 0.012) + z * math.sin(a) * (rz + 0.012)) for a in np.linspace(0, 4 * math.pi, 17)]
    for i in range(16):
        m = normalize((pts[i] + pts[i + 1]) / 2 - c)
        link(b, pts[i], pts[i + 1], m if i % 2 else d, "forearm_R", w=0.028, r=0.0054, n=8, sides=5)
    bones = kennel_chain(b, sk)
    sk.chain = chain_anim.Chain(bones, PIECE * S, HANG * S, solids(S), r=0.024)
    return sk, b.g


# ---------------------------------------------------------------------------
# His moves
# ---------------------------------------------------------------------------

DOWN = {"weapon@aim": (0, 78, 0)}           # the fist lets the chain hang
STANCE = merge(lunge(18, 22, 14, 22, turn=-16, spread=8), DOWN, {      # the padded arm ahead of him, the chain ready at his side
    "root": (0, -0.045, 0), "hips": (0, -16, 0), "spine": (5, -3, 0), "chest": (1, -5, 0), "neck": (0, 9, 0), "head": (-3, 14, 0),
    "upperarm_R": (10, 0, -24), "forearm_R": (-44, 0, 0), "hand_R": (0, 0, 0),
    "upperarm_L": (-34, -10, 18), "forearm_L": (-76, 0, 0), "hand_L": (4, 0, 0), "openL": (0.35, 0, 0), "ikL": (0, 0.10, 0)})
ALOFT = {"upperarm_R": (-158, 0, -22), "forearm_R": (-26, 0, 0)}                                        # his right hand over his head
LEFT_OUT = {"upperarm_L": (-24, 0, 62), "forearm_L": (-34, 0, 0), "openL": (0.7, 0, 0)}
WHISTLE = {"upperarm_L": (-58, -50, 6), "forearm_L": (-138, 0, 0), "openL": (0.25, 0, 0)}              # two fingers at his lips
SEND = {"upperarm_L": (-92, -12, 10), "forearm_L": (-6, 0, 0), "openL": (1.0, 0, 0)}                   # "Go!"


def whip(a, path, led=None, lag=0.045, sag=0.03, arm=None, coil=None):
    """The chain goes the way `path` (see chain_anim), and his arm with it."""
    a.whip, a.lag, a.sag = path, lag, sag
    if led is not None:
        a.led = led
    if arm is not None:
        a.arm = arm
    if coil is not None:
        a.coil = coil
    a.fps, a.chain = 60, None
    a.overlay(chain_anim.Reach(a))
    return a


def radek_anims():
    import moves_radek
    return moves_radek.moves()


# ---------------------------------------------------------------------------
# Nine, and the dogs of the pack
# ---------------------------------------------------------------------------

def _bandana(b, f):
    """A red cloth round the neck, its point on the chest."""
    an = X.animals
    RED = "red"
    d = normalize(v3(0, 0.72, 0.69))
    Xx = v3(1, 0, 0)
    w = np.cross(d, Xx)
    c = v3(0, 0.690, 0.300)
    ks = (-0.026, -0.008, 0.010, 0.026)
    rs = [an.taut(f, c + d * k, Xx, w, 36) for k in ks]
    for i, r in enumerate(rs):
        o = r - (c + d * ks[i])
        o /= np.linalg.norm(o, axis=1, keepdims=True)
        r += o * (0.006, 0.017, 0.017, 0.006)[i] + o * 0.003 * np.sin(np.arange(36) * 1.3 + i)[:, None]
    R = np.array(rs)
    W = f.weights(R.reshape(-1, 3)).reshape(R.shape[0], R.shape[1], -1)
    R2, W2 = np.concatenate([R, R[:, :1]], 1), np.concatenate([W, W[:, :1]], 1)
    an.sheet(b.g, R2, W2, RED, cls="cloth", out=c)
    th = c - w * 0.105 + d * -0.002
    tri = np.array([[th + Xx * x * (1 - t) * 0.070 + v3(0, -0.105 * t, 0.030 + 0.030 * math.sin(t * 2.2)) + v3(0, 0, -0.02 * abs(x) * (1 - t)) for x in np.linspace(-1, 1, 7)]
                    for t in np.linspace(0, 1, 6)])
    Wt = np.zeros(tri.shape[:2] + (W.shape[2],))
    Wt[..., b.sk.idx("chest")] = 1
    an.sheet(b.g, tri, Wt, RED, cls="cloth", out=v3(0, 0, 1))


def _number(b):
    """Her number on both sides of the saddle."""
    for sx in (1, -1):
        ctr = v3(sx * 0.098, 0.668, 0.090)
        F = np.column_stack([v3(0, 0, -sx), normalize(v3(-sx * 0.72, 0.62, 0)), normalize(v3(sx * 0.62, 0.72, 0))])
        hh = 0.066
        for line in DIGITS["9"]:
            for (ax, ay), (bx, by) in zip(line[:-1], line[1:]):
                p0 = ctr + F @ v3((ax - 0.5) * hh * 0.62, (ay - 0.5) * hh, 0)
                p1 = ctr + F @ v3((bx - 0.5) * hh * 0.62, (by - 0.5) * hh, 0)
                e = normalize(p1 - p0) * 0.0035
                b.seg(p0 - e, p1 + e, 0.0115, 0.004, "white", "chest", out=tuple(F[:, 2]), bevel=0.0)


def _dressed(number):
    old = X.dog_harness

    def harness(b, f, *a, **k):
        old(b, f, *a, **k)
        _bandana(b, f)
        if number:
            _number(b)
    X.dog_harness = harness
    try:
        return X.build_dog()
    finally:
        X.dog_harness = old


def build_nine():
    return _dressed(True)


def build_pack_dog():
    return _dressed(False)


def _planted(pose, front, back, up=0.0, toes=0.0, tilt=0.0, apart=0.025):
    """`pose` with all four legs bent so that the paws stand where they should: the front ones at z = `front` and `up` above
    the ground, the hind ones at z = `back`; `toes` / `tilt`: the front / hind paws turned by that many degrees; the right ones `apart` further on."""
    J = {n: np.array([p[1], p[2]]) for n, _, p in X.DOG_JOINTS}
    ang = lambda b: math.radians(pose.get(b, (0, 0, 0))[0])

    def turn(v, a):                                                       # about X, in the plane of height and length
        return np.array([v[0] * math.cos(a) - v[1] * math.sin(a), v[0] * math.sin(a) + v[1] * math.cos(a)])
    root = pose.get("root", (0, 0, 0))
    h = J["hips"] + np.array([root[1], root[2]])
    ah = ang("hips")
    sp = h + turn(J["spine"] - J["hips"], ah)
    a_s = ah + ang("spine")
    ch = sp + turn(J["chest"] - J["spine"], a_s)
    ac = a_s + ang("chest")
    out = {}
    for kind, P, base, z, lift, w in (("front", ch + turn(J["front_upper_L"] - J["chest"], ac), ac, front, up, toes),
                                      ("back", h + turn(J["back_upper_L"] - J["hips"], ah), ah, back, 0.0, tilt)):
        A, B, C = (J[f"{kind}_{k}_L"] for k in ("upper", "lower", "paw"))
        s1, s2 = B - A, C - B
        l1, l2 = np.linalg.norm(s1), np.linalg.norm(s2)
        for side, dz in (("L", 0.0), ("R", apart)):
            T = np.array([C[0] + lift, z + dz])
            d = T - P
            n = min(np.linalg.norm(d), (l1 + l2) * 0.998)
            d = d / np.linalg.norm(d)
            k = math.acos(max(-1.0, min(1.0, (l1 * l1 + n * n - l2 * l2) / (2 * l1 * n))))
            q = math.copysign(1.0, s1[0] * s2[1] - s1[1] * s2[0])          # it bends the way it does when she stands
            e1 = turn(d, -q * k)
            e2 = (P + d * n - (P + e1 * l1)) / l2
            to = lambda a, b: math.atan2(a[0] * b[1] - a[1] * b[0], float(a @ b))
            u, l = to(s1 / l1, e1), to(s2 / l2, e2)
            wrap = lambda x: math.degrees((x + math.pi) % (2 * math.pi) - math.pi)
            out[f"{kind}_upper_{side}"] = (wrap(u - base), 0, 0)
            out[f"{kind}_lower_{side}"] = (wrap(l - u), 0, 0)
            out[f"{kind}_paw_{side}"] = (wrap(math.radians(w) - l), 0, 0)
    return merge(pose, out)


def nine_anims():
    """A guard dog's moves, and what only his dogs do: trot at heel, sit, howl, and hold somebody down."""
    A = X.dog_anims()
    S_ = X.DOG_STANCE
    gr = X.Grounder(X.build_dog)
    G = lambda *poses, lift=0.0: gr.pose(merge(S_, *poses), lift)
    legs = X._legs

    # diagonal pairs of legs, the back almost still
    a = Anim("trot", 0.50, merge(S_, {"neck": (4, 0, 0), "head": (-2, 0, 0), "jaw": (12, 0, 0), "tail_1": (30, 0, 0), "tail_2": (-4, 0, 0)}), loop=True)
    w = X.periodic(0.50, 1)

    def trot(bone, t):
        ph = w * t
        for s, k in (("L", 0.0), ("R", math.pi)):
            pf, pb = ph + k, ph + k + math.pi
            sf, sb = max(0.0, -math.sin(pf)), max(0.0, -math.sin(pb))
            if bone == f"front_upper_{s}":
                return (-25 * math.cos(pf) + 3, 0, 0)
            if bone == f"front_lower_{s}":
                return (-34 * sf, 0, 0)
            if bone == f"front_paw_{s}":
                return (70 * sf ** 0.8 - 8 * max(0.0, math.cos(pf)), 0, 0)
            if bone == f"back_upper_{s}":
                return (-24 * math.cos(pb) - 2, 0, 0)
            if bone == f"back_lower_{s}":
                return (38 * sb, 0, 0)
            if bone == f"back_paw_{s}":
                return (-40 * sb + 12 * max(0.0, -math.cos(pb)), 0, 0)
        if bone == "hips":
            return (0, 0, 1.6 * math.sin(ph))
        if bone == "chest":
            return (0, 0, -2.2 * math.sin(ph))
        if bone == "neck":
            return (1.6 * math.cos(2 * ph), 0, 0)
        if bone == "tail_1":
            return (0, 9 * math.sin(ph), 0)
        if bone == "tail_2":
            return (0, 12 * math.sin(ph - 0.9), 0)
        if bone == "jaw":
            return (4 * math.sin(2 * ph), 0, 0)
        return None
    a.overlay(trot)
    a.overlay(gr.overlay(a, lambda t: 0.018 * abs(math.cos(w * t))))
    A.append(a)

    # sitting at heel, looking up at him
    sit = _planted(merge(S_, {"root": (0, -0.350, 0.0), "hips": (-46, 0, 0), "spine": (2, 0, 0), "chest": (4, 0, 0), "neck": (14, 0, 0), "head": (16, 0, 0), "jaw": (10, 0, 0),
                              "tail_1": (90, 0, 0), "tail_2": (28, 0, 0)}), 0.150, -0.245, apart=0.0)
    a = Anim("sit", 3.2, sit, loop=True)
    wp, wt, wh = X.periodic(3.2, 7), X.periodic(3.2, 5), X.periodic(3.2, 1)

    def pant(bone, t):
        if bone == "jaw":
            return (10 + 6 * math.sin(wp * t), 0, 0)
        if bone == "chest":
            return (1.0 * math.sin(wp * t), 0, 0)
        if bone == "tail_1":
            return (0, 22 * math.sin(wt * t), 0)
        if bone == "tail_2":
            return (0, 20 * math.sin(wt * t - 0.8), 0)
        if bone == "head":
            return (2.5 * math.sin(wh * t), 9 * math.sin(wh * t + 0.6), 3 * math.sin(wh * t))
        return None
    a.overlay(pant)
    A.append(a)

    # one long howl
    a = Anim("howl", 1.9, S_)
    up = _planted(merge(S_, {"root": (0, -0.035, -0.02), "hips": (-6, 0, 0), "chest": (-4, 0, 0), "neck": (-14, 0, 0), "head": (-26, 0, 0), "jaw": (24, 0, 0), "tail_1": (34, 0, 0), "tail_2": (0, 0, 0)}), 0.20, -0.315)
    a.key(0.20, G({"neck": (24, 0, 0), "head": (6, 0, 0), "jaw": (2, 0, 0)}), "out")
    a.key(0.46, up, "out")
    a.key(1.40, merge(up, {"neck": (-17, 0, 0), "head": (-22, 0, 0), "jaw": (18, 0, 0)}), "smooth")
    a.key(1.9, S_, "smooth")
    a.overlay(lambda bone, t: (1.6 * math.sin(t * 40) * (0.4 < t < 1.4), 0, 0) if bone == "head" else None)
    A.append(a)

    # teeth in a sleeve, all four feet braced, pulling and shaking
    hold = _planted(merge(S_, {"root": (0, -0.115, -0.12), "hips": (-3, 0, 0), "spine": (0, 0, 0), "chest": (10, 0, 0), "neck": (30, 0, 0), "head": (-2, 0, 0), "jaw": (9, 0, 0),
                               "tail_1": (50, 0, 0), "tail_2": (0, 0, 0)}), 0.33, -0.22)
    a = Anim("tug", 0.9, hold, loop=True)
    w1, w2 = X.periodic(0.9, 1), X.periodic(0.9, 4)

    def shake(bone, t):
        jerk = max(0.0, math.sin(w1 * t))
        if bone == "head":
            return (0, 15 * math.sin(w2 * t) * (0.3 + jerk), 10 * math.sin(w2 * t + 0.6) * (0.3 + jerk))
        if bone == "neck":
            return (-5 * jerk, 7 * math.sin(w2 * t - 0.5) * (0.3 + jerk), 0)
        if bone == "chest":
            return (0, 3 * math.sin(w2 * t - 1.0) * jerk, 0)
        if bone == "root":
            return (0, 0, -0.05 * jerk)
        if bone == "tail_1":
            return (0, 8 * math.sin(w1 * t), 0)
        return None
    a.overlay(shake)
    a.overlay(gr.overlay(a, clamp=True))
    A.append(a)

    # over a man on the ground: her front paws on his chest, her teeth at his collar
    over = _planted(merge(S_, {"root": (0, -0.02, 0.0), "hips": (-3, 0, 0), "spine": (0, 0, 0), "chest": (8, 0, 0), "neck": (48, 0, 0), "head": (8, 0, 0), "jaw": (14, 0, 0),
                               "tail_1": (48, 0, 0), "tail_2": (4, 0, 0)}), 0.30, -0.30, up=0.20)
    a = Anim("pin", 1.2, over, loop=True)
    w3, w4 = X.periodic(1.2, 1), X.periodic(1.2, 6)

    def growl(bone, t):
        jerk = max(0.0, math.sin(w3 * t)) ** 2
        if bone == "head":
            return (3 * jerk, 9 * math.sin(w4 * t) * (0.25 + jerk), 7 * math.sin(w4 * t + 0.6) * (0.25 + jerk))
        if bone == "neck":
            return (5 * jerk, 5 * math.sin(w4 * t - 0.5) * (0.2 + jerk), 0)
        if bone == "jaw":
            return (8 * jerk, 0, 0)
        if bone == "tail_1":
            return (0, 7 * math.sin(w3 * t), 0)
        return None
    a.overlay(growl)
    A.append(a)
    return A
