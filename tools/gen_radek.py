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
    A = []
    S_ = STANCE
    a = Anim("idle", 4.0, S_, loop=True)
    a.overlay(breathe_overlay(4.0, amt=2.2))
    A.append(a)

    a = Anim("run", 0.56, merge(S_, LEGS_NEUTRAL, {
        "root": (0, -0.04, 0), "hips": (0, 0, 0), "spine": (14, 0, 0), "chest": (4, 0, 0), "neck": (0, 0, 0), "head": (-13, 0, 0),
        "upperarm_R": (8, 0, -20), "forearm_R": (-52, 0, 0), "upperarm_L": (-6, 0, 16), "forearm_L": (-74, 0, 0)}), loop=True)
    a.overlay(run_overlay(0.56, amp=56, knee=104, bob=0.055, arm=26, twist=7, lean=5, duty=0.23, speed=7.5))
    A.append(a)

    # --- light combo ------------------------------------------------------
    a = Anim("atk1", 0.62, S_)  # right to left, at the height of a chest
    a.key(0.11, merge(lunge(30, 38, 22, 32, turn=-44), torso(-44, 8, -22, (0, -0.10, -0.03), look=-8), {"upperarm_L": (-46, 10, 16), "forearm_L": (-60, 0, 0)}), "out")
    a.key(0.24, merge(lunge(46, 54, 26, 26, turn=6), torso(6, 12, 10, (0, -0.13, 0.08)), {"upperarm_L": (-10, 0, 40), "forearm_L": (-50, 0, 0)}), "lin")
    a.key(0.34, merge(lunge(46, 54, 26, 26, turn=30), torso(30, 12, 18, (0, -0.13, 0.08), look=12), {"upperarm_L": (16, 0, 36), "forearm_L": (-40, 0, 0)}), "out")
    a.key(0.62, S_)
    whip(a, [(0.0, -50, -60, 0.9), (0.09, -132, -14, 2.6), (0.17, -84, -3, 4.5, "lin"), (0.24, 0, 0, 5.2, "lin"), (0.30, 78, -1, 4.9, "lin"), (0.40, 138, -12, 3.0, "out"), (0.52, 150, -34, 1.3, "smooth"),
             (0.62, 120, -50, 0.9)], [(0.0, 0.0), (0.07, 1.0), (0.42, 1.0), (0.58, 0.0)])
    a.hit(0.24)
    A.append(a)

    a = Anim("atk2", 0.60, S_)  # and back
    a.key(0.10, merge(lunge(30, 38, 20, 32, turn=36, lead="R"), torso(36, 10, 20, (0, -0.10, -0.02), look=8), {"upperarm_L": (14, 0, 44), "forearm_L": (-50, 0, 0)}), "out")
    a.key(0.23, merge(lunge(46, 54, 26, 26, turn=-8, lead="R"), torso(-8, 12, -10, (0, -0.13, 0.08)), {"upperarm_L": (-30, 0, 30), "forearm_L": (-60, 0, 0)}), "lin")
    a.key(0.33, merge(lunge(46, 54, 26, 26, turn=-36, lead="R"), torso(-36, 10, -20, (0, -0.13, 0.08), look=-10), {"upperarm_L": (-50, 0, 22), "forearm_L": (-66, 0, 0)}), "out")
    a.key(0.60, S_)
    whip(a, [(0.0, 60, -50, 1.0), (0.09, 124, -10, 2.6), (0.16, 84, -2, 4.5, "lin"), (0.23, 0, 1, 5.2, "lin"), (0.29, -78, 0, 4.9, "lin"), (0.39, -138, -12, 3.0, "out"), (0.50, -146, -36, 1.3),
             (0.60, -110, -60, 0.9)], [(0.0, 0.0), (0.07, 1.0), (0.41, 1.0), (0.56, 0.0)])
    a.hit(0.23)
    A.append(a)

    a = Anim("atk3", 0.72, S_)  # over his shoulder and down
    a.key(0.12, merge(lunge(26, 34, 20, 30, turn=-20), torso(-20, 0, -10, (0, -0.07, -0.05)), {"upperarm_L": (-84, 0, 12), "forearm_L": (-22, 0, 0)}), "out")
    a.key(0.23, merge(lunge(30, 26, 12, 14, turn=-6), torso(-6, -12, -4, (0, 0.0, 0.0)), {"upperarm_L": (-70, 0, 18), "forearm_L": (-30, 0, 0)}), "smooth")
    a.key(0.32, merge(lunge(64, 70, 30, 26, turn=10), torso(10, 34, 8, (0, -0.21, 0.15)), {"upperarm_L": (18, 0, 34), "forearm_L": (-40, 0, 0)}), "snap")
    a.key(0.44, {}, "smooth")
    a.key(0.72, S_)
    whip(a, [(0.0, -16, 268, 0.9), (0.10, -16, 205, 2.4), (0.19, -14, 128, 4.2, "lin"), (0.255, -8, 58, 5.1, "lin"), (0.32, 0, -9, 5.3, "lin"), (0.42, 0, -13, 5.0, "out"), (0.55, -10, -34, 2.2), (0.72, -20, -84, 0.9)],
         [(0.0, 0.0), (0.08, 1.0), (0.50, 1.0), (0.66, 0.0)])
    a.hit(0.32)
    A.append(a)

    a = Anim("atk4", 0.92, S_)  # low round his ankles and theirs, once all the way round
    a.key(0.12, merge(lunge(48, 64, 26, 44, turn=-46), torso(-46, 22, -20, (0, -0.24, 0.0), look=-14), {"upperarm_L": (-40, 0, 24), "forearm_L": (-60, 0, 0)}), "out")
    low = {"upperarm_L": (-10, 0, 74), "forearm_L": (-24, 0, 0)}
    a.key(0.27, merge(lunge(54, 74, 26, 50), torso(24, 22, 6, (0, -0.30, 0.04), look=24), low), "in")
    a.key(0.52, merge(lunge(52, 70, 26, 48), torso(240, 20, 4, (0, -0.29, 0.03), look=240), low), "lin")
    a.key(0.68, merge(lunge(40, 50, 24, 36), torso(338, 14, 0, (0, -0.17, 0.02), look=344)), "out")
    a.key(0.92, merge(S_, {"hips": (0, 360 - 16, 0)}))
    whip(a, [(0.0, -40, -70, 0.9), (0.11, -138, -20, 2.6), (0.24, -60, -9, 5.0, "lin"), (0.36, 60, -9, 5.4, "lin"), (0.54, 240, -9, 5.4, "lin"), (0.64, 316, -13, 4.2, "out"), (0.76, 336, -34, 1.6), (0.92, 330, -70, 0.9)],
         [(0.0, 0.0), (0.09, 1.0), (0.68, 1.0), (0.84, 0.0)], lag=0.040)
    a.hit(0.36)
    A.append(a)

    a = Anim("atk5", 1.00, S_)  # a cross: from the right shoulder to the left foot, and the other way
    a.key(0.11, merge(lunge(28, 34, 20, 28, turn=-34), torso(-34, -2, -16, (0, -0.07, -0.02), look=-8), {"upperarm_L": (-60, 0, 14), "forearm_L": (-46, 0, 0)}), "out")
    a.key(0.27, merge(lunge(50, 58, 26, 26, turn=12), torso(12, 22, 12, (0, -0.15, 0.09)), {"upperarm_L": (6, 0, 40), "forearm_L": (-40, 0, 0)}), "lin")
    a.key(0.40, merge(lunge(34, 42, 22, 30, turn=34, lead="R"), torso(34, 0, 18, (0, -0.08, 0.05), look=8), {"upperarm_L": (16, 0, 44), "forearm_L": (-40, 0, 0)}), "smooth")
    a.key(0.55, merge(lunge(54, 62, 28, 26, turn=-12, lead="R"), torso(-12, 24, -12, (0, -0.17, 0.11)), {"upperarm_L": (-34, 0, 34), "forearm_L": (-60, 0, 0)}), "lin")
    a.key(0.66, merge(lunge(50, 58, 28, 26, turn=-36, lead="R"), torso(-36, 16, -18, (0, -0.15, 0.10), look=-10)), "out")
    a.key(1.00, S_)
    whip(a, [(0.0, -30, -70, 0.9), (0.11, -128, 34, 2.8), (0.19, -72, 40, 4.6, "lin"), (0.27, 0, 0, 5.2, "lin"), (0.33, 62, -14, 4.8, "lin"), (0.40, 128, 8, 3.6, "lin"), (0.47, 74, 40, 4.4, "lin"), (0.55, 0, 0, 5.2, "lin"),
             (0.61, -66, -14, 4.8, "lin"), (0.71, -134, -14, 2.8, "out"), (0.84, -146, -40, 1.2), (1.0, -110, -70, 0.9)], [(0.0, 0.0), (0.08, 1.0), (0.74, 1.0), (0.92, 0.0)])
    a.hit(0.27, 0.55)
    A.append(a)

    a = Anim("atk6", 1.06, S_)  # the padded arm into somebody's face, then the chain for those behind him
    a.key(0.10, merge(lunge(28, 36, 20, 30, turn=26), torso(26, 6, 12, (0, -0.09, -0.04)), {"upperarm_L": (26, 0, 34), "forearm_L": (-112, 0, 0)}), "out")
    a.key(0.22, merge(lunge(64, 68, 34, 22, turn=-30), torso(-30, 16, -16, (0, -0.18, 0.18)), {"upperarm_L": (-84, -34, 16), "forearm_L": (-72, 0, 0), "openL": (0, 0, 0)}), "snap")
    a.key(0.32, {}, "smooth")
    a.key(0.46, merge(lunge(38, 46, 24, 32, turn=-52), torso(-52, 8, -22, (0, -0.12, 0.04), look=-10), {"upperarm_L": (-50, 0, 26), "forearm_L": (-60, 0, 0)}), "smooth")
    a.key(0.64, merge(lunge(54, 60, 30, 26, turn=16), torso(16, 14, 14, (0, -0.16, 0.12)), {"upperarm_L": (0, 0, 50), "forearm_L": (-40, 0, 0)}), "lin")
    a.key(0.76, merge(lunge(52, 58, 30, 26, turn=42), torso(42, 12, 20, (0, -0.15, 0.11), look=14)), "out")
    a.key(1.06, S_)
    whip(a, [(0.0, -80, -80, 0.9), (0.28, -100, -70, 0.9), (0.42, -146, -12, 2.8), (0.55, -90, 4, 4.9, "lin"), (0.64, 0, 1, 5.4, "lin"), (0.71, 84, -1, 5.0, "lin"), (0.82, 144, -14, 2.8, "out"), (0.94, 150, -40, 1.2),
             (1.06, 120, -60, 0.9)], [(0.0, 0.0), (0.27, 0.0), (0.38, 1.0), (0.84, 1.0), (1.01, 0.0)])
    a.hit(0.22, 0.64)
    A.append(a)

    a = Anim("atk7", 1.36, S_)  # round over his head, then all of it down on the stones
    a.key(0.14, merge(lunge(26, 34, 20, 28, turn=-26), torso(-26, -2, -10, (0, -0.06, -0.02), look=-6), ALOFT, LEFT_OUT), "out")
    for i, (t, y) in enumerate(((0.26, -10), (0.38, 8), (0.50, -8))):
        a.key(t, merge(lunge(24, 30, 18, 26, turn=y), torso(y, -8 + 3 * (i % 2), y * 0.5, (0, -0.05, 0)), LEFT_OUT, {"upperarm_R": (-160 + 6 * (i % 2), 0, -22 + 5 * (i % 2)), "forearm_R": (-20 - 10 * (i % 2), 0, 0)}), "smooth")
    a.key(0.68, merge(lunge(30, 24, 12, 12, turn=-6), torso(-6, -20, -4, (0, 0.03, 0.0)), {"upperarm_R": (-172, 0, -14), "forearm_R": (-46, 0, 0), "upperarm_L": (-120, 0, 20), "forearm_L": (-60, 0, 0), "ikL": (0, 0.10, 0)}), "smooth")
    a.key(0.80, merge(lunge(84, 100, 28, 58, turn=8, spread=12), torso(8, 48, 6, (0, -0.36, 0.18), nod=-10), {"upperarm_R": (-74, 0, -8), "forearm_R": (-14, 0, 0), "ikL": (1, 0.10, 0)}), "snap")
    a.key(0.98, {}, "smooth")
    a.key(1.36, merge(S_, {"ikL": (0, 0.10, 0)}))
    whip(a, [(0.0, -60, -60, 0.9), (0.14, -140, 14, 2.4), (0.28, 0, 30, 3.8, "lin"), (0.46, 360, 32, 4.5, "lin"), (0.55, 540, 36, 4.8, "lin"), (0.5501, 360, 144, 4.8, "lin"), (0.66, 360, 104, 5.0, "lin"), (0.74, 360, 48, 5.2, "lin"),
             (0.80, 360, -8, 5.4, "lin"), (0.96, 360, -12, 5.1, "out"), (1.12, 350, -34, 2.2), (1.36, 340, -84, 0.9)],
         [(0.0, 0.0), (0.12, 1.0), (1.06, 1.0), (1.26, 0.0)], arm=[(0.0, 0.0), (0.64, 0.0), (0.76, 0.0), (1.36, 0.0)])
    a.hit(0.80)
    A.append(a)

    # --- charge attacks -----------------------------------------------------------------------------------
    a = Anim("charge1", 0.94, S_)  # from the ground up under their chins
    a.key(0.13, merge(lunge(60, 84, 20, 60, turn=-28), torso(-28, 32, -12, (0, -0.30, -0.02), look=-6), {"upperarm_L": (-56, 0, 22), "forearm_L": (-50, 0, 0)}), "out")
    a.key(0.24, merge(lunge(54, 70, 24, 46, turn=-6), torso(-6, 24, -4, (0, -0.25, 0.08)), {"upperarm_L": (-30, 0, 34), "forearm_L": (-50, 0, 0)}), "lin")
    a.key(0.33, merge(lunge(30, 28, 18, 14, turn=16, lead="R"), torso(16, -4, 8, (0, -0.02, 0.13)), {"upperarm_L": (16, 0, 38), "forearm_L": (-50, 0, 0)}), "lin")
    a.key(0.44, merge(lunge(22, 14, 14, 8, turn=22, lead="R"), torso(22, -20, 8, (0, 0.05, 0.14)), {"foot_L": (18, 0, 0), "foot_R": (10, 0, 0)}), "out")
    a.key(0.94, S_)
    whip(a, [(0.0, -22, -86, 0.9), (0.12, -28, -158, 2.3), (0.20, -20, -98, 1.15, "lin"), (0.26, -12, -26, 3.8, "lin"), (0.33, -4, 20, 5.3, "lin"), (0.40, 0, 66, 5.2, "lin"), (0.50, 0, 100, 4.4, "out"), (0.68, -10, 128, 2.2), (0.94, -20, 150, 1.0)],
         [(0.0, 0.0), (0.09, 1.0), (0.56, 1.0), (0.78, 0.0)])
    a.hit(0.33)
    A.append(a)

    # "Nine, hold!": the chain cracks on the stones, his arm says who
    a = Anim("charge2", 1.10, S_)
    a.key(0.14, merge(lunge(20, 24, 16, 24, turn=-24), torso(-24, -6, -10, (0, -0.04, -0.04), nod=-6), {"upperarm_L": (-30, -40, 12), "forearm_L": (-112, 0, 0), "openL": (0.6, 0, 0)}), "out")
    a.key(0.26, merge(lunge(26, 28, 16, 20, turn=-10), torso(-10, -10, -6, (0, -0.03, 0.0), nod=-8), {"upperarm_L": (-50, -30, 12), "forearm_L": (-96, 0, 0)}), "smooth")
    p = merge(lunge(54, 60, 28, 26, turn=16), torso(16, 14, 12, (0, -0.16, 0.12)), SEND)
    a.key(0.36, p, "snap")
    a.key(0.72, merge(p, {"root": (0, -0.15, 0.11)}), "smooth")
    a.key(1.10, S_)
    whip(a, [(0.0, -34, 268, 0.9), (0.12, -38, 200, 2.2), (0.22, -40, 122, 3.6, "lin"), (0.30, -36, 46, 4.2, "lin"), (0.36, -30, -14, 4.2, "lin"), (0.48, -30, -17, 3.9, "out"), (0.66, -36, -40, 1.6), (0.92, -40, -84, 0.9)],
         [(0.0, 0.0), (0.10, 1.0), (0.58, 1.0), (0.80, 0.0)])
    a.hit(0.36)
    A.append(a)

    # Chain Sweep: all of it, and three times round
    a = Anim("charge3", 1.50, S_)
    a.key(0.16, merge(lunge(40, 50, 26, 40, turn=-60), torso(-60, 12, -20, (0, -0.16, 0), look=-30), {"upperarm_L": (-50, 0, 30), "forearm_L": (-60, 0, 0)}), "out")
    a.key(0.34, merge(lunge(40, 50, 26, 34), torso(0, 6, 0, (0, -0.16, 0), look=0), LEFT_OUT), "in")
    a.key(1.00, merge(lunge(34, 42, 22, 30), torso(780, 6, 0, (0, -0.12, 0), look=780), LEFT_OUT), "lin")
    a.key(1.20, merge(lunge(40, 50, 26, 30), torso(1060, 12, 0, (0, -0.15, 0.04), look=1060), LEFT_OUT), "out")
    a.key(1.50, merge(S_, {"hips": (0, 1080 - 16, 0)}))
    whip(a, [(0.0, -60, -60, 0.9), (0.14, -140, -20, 2.8), (0.34, 0, -4, 5.2, "in"), (0.90, 720, -2, 5.4, "lin"), (1.00, 850, -2, 5.2, "lin"), (1.14, 990, -14, 3.0, "out"), (1.30, 1060, -45, 1.1),
             (1.50, 1064, -60, 0.9)], [(0.0, 0.0), (0.10, 1.0), (1.16, 1.0), (1.38, 0.0)], lag=0.040)
    a.hit(0.34, 0.62, 0.90)
    A.append(a)

    # Hailstorm: cross after cross, faster than anyone can look
    a = Anim("charge4", 1.86, S_)
    a.key(0.14, merge(lunge(30, 38, 20, 30, turn=-36), torso(-36, 0, -16, (0, -0.09, -0.02), look=-6), {"upperarm_L": (-50, 0, 24), "forearm_L": (-60, 0, 0)}), "out")
    T0, DT, N = 0.32, 0.165, 7
    path = [(0.0, -40, -70, 0.9), (0.13, -132, 30, 2.4)]
    for i in range(N):
        t, q = T0 + DT * i, 1 if i % 2 == 0 else -1
        path += [(t - 0.045, -q * 52, 38, 4.6, "lin"), (t, 0, 1 - (i % 3), 5.2, "lin"), (t + 0.035, q * 52, -15, 4.7, "lin"), (t + 0.075, q * 124, 4, 3.4, "lin")]
        a.key(t, merge(lunge(44 + i, 54, 24, 28), torso(q * 6, 14, q * 4, (0, -0.13 - 0.01 * (i % 2), 0.03 + 0.02 * i)), {"upperarm_L": (-20, 0, 46), "forearm_L": (-50, 0, 0)}), "smooth")
        a.key(t + 0.075, merge(lunge(42 + i, 52, 24, 28), torso(q * 26, 6, q * 14, (0, -0.11, 0.04 + 0.02 * i), look=q * 4)), "smooth")
    e = T0 + DT * (N - 1)
    path += [(e + 0.17, 146, -18, 2.0, "out"), (e + 0.30, 140, -48, 1.0), (1.86, 110, -70, 0.9)]
    a.key(1.86, S_)
    whip(a, path, [(0.0, 0.0), (0.10, 1.0), (e + 0.19, 1.0), (e + 0.36, 0.0)], lag=0.030)
    a.hit(*[round(T0 + DT * i, 3) for i in range(N)])
    A.append(a)

    # Fetch: a whistle, a wave of the arm, and she is gone
    a = Anim("charge5", 1.16, S_)
    w = merge(lunge(12, 14, 12, 16, turn=-14, spread=7), torso(-14, -6, -4, (0, -0.03, 0.0), nod=-4), WHISTLE)
    a.key(0.15, w, "out")
    a.key(0.34, merge(w, {"chest": (-6, -6, 0), "head": (-8, 8, 0)}), "smooth")
    p = merge(lunge(44, 48, 26, 26, turn=22), torso(22, 14, 14, (0, -0.12, 0.09)), SEND)
    a.key(0.47, p, "snap")
    a.key(0.76, merge(p, {"root": (0, -0.115, 0.085)}), "smooth")
    a.key(1.16, S_)
    a.hit(0.45)
    A.append(a)

    # Leash: the collar flies out, closes, and whoever wears it comes along
    a = Anim("charge6", 1.62, S_)
    a.key(0.15, merge(lunge(28, 36, 20, 30, turn=-44), torso(-44, -2, -18, (0, -0.08, -0.05), look=-6), {"upperarm_L": (-80, 0, 12), "forearm_L": (-20, 0, 0)}), "out")
    a.key(0.31, merge(lunge(58, 62, 32, 24, turn=14), torso(14, 18, 14, (0, -0.17, 0.15)), {"upperarm_L": (6, 0, 36), "forearm_L": (-50, 0, 0)}), "snap")
    a.key(0.42, {}, "smooth")
    pull = merge(lunge(44, 40, 40, 44, turn=-46, spread=12), torso(-46, -10, -20, (0, -0.16, -0.14)), {"upperarm_R": (46, 0, -34), "forearm_R": (-96, 0, 0), "upperarm_L": (-60, 10, 30), "forearm_L": (-60, 0, 0)})
    a.key(0.60, pull, "out")
    a.key(0.72, merge(lunge(38, 44, 24, 30, turn=20), torso(20, 0, 16, (0, -0.11, -0.05)), {"upperarm_L": (12, 0, 58), "forearm_L": (-74, 0, 0), "openL": (0, 0, 0), "upperarm_R": (20, 0, -30), "forearm_R": (-70, 0, 0)}), "smooth")
    a.key(0.86, merge(lunge(66, 70, 34, 22, turn=-36), torso(-36, 18, -18, (0, -0.19, 0.20)), {"upperarm_L": (-86, -40, 18), "forearm_L": (-52, 0, 0), "upperarm_R": (30, 0, -34), "forearm_R": (-60, 0, 0)}), "snap")
    a.key(1.04, {}, "smooth")
    a.key(1.62, S_)
    whip(a, [(0.0, -30, -70, 0.9), (0.13, -150, 16, 2.4), (0.22, -70, 14, 3.8, "lin"), (0.31, 0, 1, 5.5, "lin"), (0.42, 0, -3, 5.4, "smooth"), (0.60, -6, -8, 2.0, "in"), (0.72, -20, -30, 1.3), (1.0, -40, -60, 0.9)],
         [(0.0, 0.0), (0.10, 1.0), (0.62, 1.0), (0.80, 0.0)], arm=[(0.0, 0.0), (0.10, 1.0), (0.42, 1.0), (0.54, 0.0)])
    a.hit(0.31, 0.86)
    A.append(a)

    # Full Length: twice round at his side, a jump, and all five metres of it on the ground
    a = Anim("charge7", 1.96, S_)
    a.key(0.16, merge(lunge(30, 38, 22, 34, turn=-30), torso(-30, 6, -12, (0, -0.10, -0.03), look=-4), {"upperarm_L": (-76, 0, 14), "forearm_L": (-24, 0, 0)}), "out")
    for i in range(5):
        q = i % 2
        a.key(0.28 + 0.12 * i, merge(lunge(34 + 3 * i, 42, 24, 32, turn=-18), torso(-18, 4 + 6 * q, -8, (0, -0.10 - 0.02 * q, 0.01 * i), look=0), {"upperarm_L": (-80 + 4 * q, 0, 16), "forearm_L": (-22, 0, 0)}), "smooth")
    a.key(0.86, merge(lunge(20, 60, 10, 50, turn=-8), torso(-8, -22, -6, (0, 0.42, 0.06)), {"upperarm_R": (-174, 0, -12), "forearm_R": (-50, 0, 0), "upperarm_L": (-150, 0, 14), "forearm_L": (-50, 0, 0), "foot_L": (26, 0, 0), "foot_R": (30, 0, 0)}), "out")
    a.key(1.00, merge(lunge(96, 122, 14, 92, turn=6, spread=14), torso(6, 54, 4, (0, -0.48, 0.20), nod=-12), {"upperarm_R": (-70, 0, -8), "forearm_R": (-10, 0, 0), "ikL": (1, 0.10, 0)}), "in")
    a.key(1.30, {}, "smooth")
    a.key(1.96, S_)
    path = [(0.0, -24, -86, 0.9), (0.13, -28, -160, 2.2)]
    for i in range(2):                                    # up past his front, over him, down behind him
        t = 0.21 + 0.27 * i
        path += [(t, -26, -90 + 360 * i, 1.15, "lin"), (t + 0.065, -26, 360 * i, 4.2 + 0.4 * i, "lin"), (t + 0.135, -24, 90 + 360 * i, 4.8, "lin"), (t + 0.205, -26, 180 + 360 * i, 3.4, "lin")]
    path += [(0.75, -24, 630, 1.15, "lin"), (0.80, -18, 700, 3.4, "lin"), (0.86, -10, 800, 4.6, "lin")]
    back = [(0.8601, -10, 80, 4.6, "lin"), (0.94, -4, 44, 5.3, "lin"), (1.00, 0, -6, 5.5, "lin"), (1.26, 0, -9, 5.4, "out"), (1.50, -10, -30, 2.4), (1.80, -20, -84, 0.9)]
    whip(a, path + back, [(0.0, 0.0), (0.10, 1.0), (1.40, 1.0), (1.70, 0.0)], lag=0.036, arm=[(0.0, 0.0), (0.10, 1.0), (0.72, 1.0), (0.84, 0.0), (1.96, 0.0)])
    a.hit(1.00)
    A.append(a)

    # --- musou: The Pack - a long whistle, and they come; he stands in the middle of them and whirls the chain -----------
    a = Anim("musou", 3.20, S_)
    w = merge(lunge(10, 10, 10, 12, turn=-8, spread=9), torso(-8, -12, -2, (0, -0.02, 0.0), nod=-10), WHISTLE)
    a.key(0.16, w, "out")
    a.key(0.46, merge(w, {"chest": (-9, -2, 0), "head": (-14, 6, 0)}), "smooth")
    a.key(0.62, merge(lunge(30, 36, 22, 28, turn=-26), torso(-26, 0, -12, (0, -0.07, 0.0), look=-6), ALOFT, LEFT_OUT), "out")
    for i in range(6):
        y = 10 if i % 2 else -10
        a.key(0.80 + 0.23 * i, merge(lunge(26, 34, 20, 28, turn=y), torso(y, -8 + 4 * (i % 2), y * 0.5, (0, -0.06 - 0.01 * (i % 2), 0)), LEFT_OUT,
                                    {"upperarm_R": (-160 + 7 * (i % 2), 0, -22 + 6 * (i % 2)), "forearm_R": (-18 - 12 * (i % 2), 0, 0)}), "smooth")
    a.key(2.22, merge(lunge(20, 60, 10, 50, turn=-6), torso(-6, -24, -4, (0, 0.40, 0.04)), {"upperarm_R": (-174, 0, -12), "forearm_R": (-50, 0, 0), "upperarm_L": (-150, 0, 14), "forearm_L": (-50, 0, 0), "foot_L": (26, 0, 0), "foot_R": (30, 0, 0)}), "out")
    a.key(2.40, merge(lunge(96, 122, 14, 92, turn=6, spread=14), torso(6, 54, 4, (0, -0.48, 0.18), nod=-12), {"upperarm_R": (-70, 0, -8), "forearm_R": (-10, 0, 0), "ikL": (1, 0.10, 0)}), "in")
    a.key(2.72, {}, "smooth")
    a.key(3.20, S_)
    turn = 360 / 0.25
    path = [(0.0, -60, -70, 0.9), (0.46, -60, -70, 0.9), (0.60, -150, 6, 2.6)]
    path += [(0.72, 0, 16, 4.2, "lin"), (1.98, 0 + turn * 1.26, 20, 5.3, "lin")]
    y1 = turn * 1.26
    base = 360 * math.floor(y1 / 360)
    t1 = 1.98 + (base + 540 - y1) / turn                        # when it is behind him
    path += [(t1, base + 540, 34, 5.0, "lin"), (t1 + 0.0001, base + 360, 146, 5.0, "lin"), (2.30, base + 360, 84, 5.0, "lin"), (2.40, base + 360, -6, 5.5, "lin"), (2.68, base + 360, -9, 5.4, "out"),
             (2.88, base + 350, -34, 2.2), (3.10, base + 340, -84, 0.9)]
    whip(a, path, [(0.0, 0.0), (0.48, 0.0), (0.62, 1.0), (2.76, 1.0), (3.02, 0.0)], lag=0.036, arm=[(0.0, 0.0), (3.2, 0.0)])
    a.hit(0.80, 1.05, 1.30, 1.55, 1.80, 2.40)
    A.append(a)

    # --- movement, reactions ---------------------------------------------------------------------------
    a = Anim("dodge", 0.50, S_)  # shoulder first, behind the padded arm
    tuck = {"upperarm_L": (-76, -30, 10), "forearm_L": (-104, 0, 0), "upperarm_R": (20, 0, -26), "forearm_R": (-70, 0, 0)}
    a.key(0.10, merge(tuck, {"root": (0, -0.36, 0), "hips": (0, -20, 0), "spine": (46, 0, 0), "chest": (12, 0, 0), "head": (-30, 10, 0),
                             "thigh_L": (-75, 0, 8), "shin_L": (110, 0, 0), "foot_L": (-30, 0, 0), "thigh_R": (20, 0, -8), "shin_R": (90, 0, 0), "foot_R": (-20, 0, 0)}), "out")
    a.key(0.34, {}, "smooth")
    a.key(0.50, S_)
    A.append(a)

    # guard: the bite sleeve before his face. Dogs have hung on it for thirty years
    G = merge(S_, lunge(44, 56, 24, 38, turn=-34, spread=12), torso(-34, 12, -10, (0, -0.14, 0), nod=4), {
        "upperarm_L": (-88, -14, 22), "forearm_L": (-92, 0, 0), "openL": (0, 0, 0), "upperarm_R": (24, 0, -30), "forearm_R": (-60, 0, 0)})
    a = Anim("guard", 0.6, G, loop=True)
    a.overlay(breathe_overlay(0.6, amt=1.2, bob=0.005))
    A.append(a)
    a = Anim("guard_hit", 0.35, G)
    a.key(0.06, merge(torso(-34, -4, -8, (0, -0.19, -0.15), nod=4), {"upperarm_L": (-74, -14, 24), "forearm_L": (-112, 0, 0)}), "snap")
    a.key(0.16, torso(-34, 6, -8, (0, -0.16, -0.11), nod=4), "out")
    a.key(0.35, G, "smooth")
    A.append(a)

    a = Anim("hit", 0.45, S_)
    a.key(0.08, {"spine": (-17, 7, 0), "chest": (-11, 0, 6), "head": (-24, 0, 0), "root": (0, -0.10, -0.08), "upperarm_L": (-10, 0, 44), "upperarm_R": (4, 0, -40)}, "snap")
    a.key(0.20, {"spine": (-9, 5, 0), "chest": (-6, 0, 4), "head": (-11, 0, 0)}, "out")
    a.key(0.45, S_)
    A.append(a)

    a = Anim("knockdown", 0.7, S_)
    a.key(0.17, {"root": (0, -0.2, -0.24), "hips": (-30, 0, 0), "spine": (-10, 0, 0), "upperarm_L": (-60, 0, 60), "upperarm_R": (-60, 0, -40),
                 "thigh_L": (-40, 0, 10), "thigh_R": (-20, 0, -10), "head": (20, 0, 0)}, "out")
    a.key(0.5, {"root": (0, -0.80, -0.62), "hips": (-88, 0, 0), "spine": (-5, 0, 0), "chest": (4, 0, 0), "neck": (4, 0, 0), "head": (16, 0, 0),
                "upperarm_L": (-20, 0, 70), "forearm_L": (-30, 0, 0), "upperarm_R": (-20, 0, -58), "forearm_R": (-20, 0, 0), "weapon@aim": (-60, 80, 0),
                "thigh_L": (-10, 0, 15), "shin_L": (20, 0, 0), "thigh_R": (-30, 0, -10), "shin_R": (50, 0, 0), "foot_L": (0, 0, 0), "foot_R": (0, 0, 0)}, "in")
    a.key(0.7, {}, "smooth")
    A.append(a)

    a = Anim("getup", 0.9, S_)
    A.append(a)

    a = Anim("death", 2.3, S_)  # on his knees; his hand goes out once more to where she always walks
    a.key(0.22, {"root": (0, -0.1, -0.12), "spine": (-18, 0, 0), "head": (-26, 0, 0), "upperarm_L": (-24, 0, 38), "upperarm_R": (-30, 0, -34)}, "out")
    knees = {"root": (0, -0.5, -0.06), "hips": (8, 0, 0), "spine": (20, 0, 0), "chest": (6, 0, 0), "neck": (4, 6, 0), "head": (22, 16, 0),
             "thigh_L": (-80, 0, 10), "shin_L": (115, 0, 0), "foot_L": (-30, 0, 0), "thigh_R": (-72, 0, -10), "shin_R": (122, 0, 0), "foot_R": (-30, 0, 0),
             "upperarm_R": (-10, 0, -20), "forearm_R": (-30, 0, 0), "upperarm_L": (-44, 20, 30), "forearm_L": (-24, 0, 0), "openL": (0.8, 0, 0)}
    a.key(0.80, knees, "in")
    a.key(1.30, merge(knees, {"root": (0, -0.52, -0.03), "head": (30, 20, 0), "spine": (26, 0, 0), "upperarm_L": (-52, 24, 34)}), "smooth")
    a.key(1.74, merge(knees, {"root": (0, -0.82, 0.46), "hips": (86, 0, 0), "spine": (0, 0, 0), "chest": (0, 0, 0), "neck": (0, 0, 0), "head": (-8, 40, 0),
                              "thigh_L": (0, 0, 10), "shin_L": (10, 0, 0), "thigh_R": (0, 0, -5), "shin_R": (30, 0, 0), "upperarm_R": (-150, 0, -34), "forearm_R": (0, 0, 0),
                              "weapon@aim": (-70, 60, 0), "upperarm_L": (-140, 0, 40), "forearm_L": (-20, 0, 0), "foot_L": (40, 0, 0), "foot_R": (40, 0, 0)}), "in")
    a.key(2.3, {}, "smooth")
    A.append(a)

    # victory: down on one knee beside her, a hand on her neck
    a = Anim("victory", 3.6, S_, loop=True)
    kn = {"root": (0, -0.455, 0.0), "hips": (0, 22, 0), "spine": (12, 6, 0), "chest": (4, 8, 0), "neck": (6, 14, 0), "head": (8, 20, 0),
          "thigh_L": (-88, 0, 16), "shin_L": (92, 0, 0), "foot_L": (-4, 0, 0), "thigh_R": (6, 0, -8), "shin_R": (92, 0, 0), "foot_R": (30, 0, 0),
          "upperarm_R": (-20, 0, -24), "forearm_R": (-44, 0, 0), "upperarm_L": (-52, 18, 34), "forearm_L": (-26, 0, 0), "openL": (0.8, 0, 0)}
    a.key(0.0, kn)
    for i in range(3):
        a.key(0.55 + 1.2 * i, merge(kn, {"upperarm_L": (-40, 22, 38), "forearm_L": (-34, 0, 0)}), "smooth")
        a.key(1.05 + 1.2 * i, merge(kn, {"upperarm_L": (-56, 16, 32), "forearm_L": (-20, 0, 0)}), "smooth")
    a.key(3.6, kn, "smooth")
    a.overlay(breathe_overlay(3.6, amt=2.0))
    A.append(a)

    # how he waits in the fighter select
    a = Anim("pose", 4.0, S_, loop=True)
    P = merge(lunge(12, 8, 10, 10, turn=-14, spread=8), DOWN, {
        "root": (0, -0.03, 0), "hips": (0, -14, 0), "spine": (3, -3, 0), "chest": (-2, -4, 0), "neck": (2, 8, 0), "head": (2, 12, 0),
        "upperarm_R": (4, 0, -26), "forearm_R": (-52, 0, 0), "upperarm_L": (-32, -8, 20), "forearm_L": (-74, 0, 0), "openL": (0.3, 0, 0)})
    a.key(0.0, P)
    a.key(1.50, P, "smooth")
    a.key(1.90, {"neck": (4, 24, 0), "head": (12, 26, 0)}, "smooth")                # a look down to Nine
    a.key(2.70, {"neck": (4, 24, 0), "head": (12, 26, 0)}, "smooth")
    a.key(3.10, P, "smooth")
    a.key(4.0, P, "smooth")
    a.overlay(breathe_overlay(4.0, amt=2.0))
    A.append(a)

    # sub-weapon throw: overhand with the left
    a = Anim("throw", 0.9, S_)
    a.key(0.13, {"upperarm_L": (14, -10, 20), "forearm_L": (-66, 0, 0), "openL": (0.4, 0, 0)}, "out")
    a.key(0.30, merge(lunge(30, 36, 22, 40, turn=30), torso(30, -6, 18, (0, -0.1, -0.05)), {"upperarm_L": (-150, 30, 42), "forearm_L": (-100, 0, 0), "openL": (0.2, 0, 0)}), "out")
    a.key(0.44, merge(lunge(58, 62, 30, 28, turn=-24, lead="R"), torso(-24, 20, -10, (0, -0.15, 0.10)), {
        "upperarm_L": (-112, -10, 12), "forearm_L": (-14, 0, 0), "openL": (1, 0, 0), "upperarm_R": (30, 0, -30), "forearm_R": (-40, 0, 0)}), "snap")
    a.key(0.56, {"upperarm_L": (-40, -20, 10), "forearm_L": (-20, 0, 0)}, "out")
    a.key(0.9, S_)
    a.hit(0.44)
    A.append(a)

    fix_getup2(A, ("ikL", "openL"))
    return grounded(scaled_roots(A, S), but=("idle", "run", "dodge", "victory", "pose"))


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
