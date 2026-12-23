"""Halina Mur, "the Wall": a sergeant of the riot police who carries her shield for the other side. The body, the big
steel shield with the red hand on it, and all her moves. The shield hangs on the bone "shield_L" in her left fist and is
placed by the tracks "shield@at" / "shield@aim" (glb.SPECIAL_TRACKS)."""
import math

import numpy as np

import gen_characters_extra as X
from fighter_parts import grounded, ring, scaled_roots, stride_keys
from gen_characters import (LEGS_NEUTRAL, LEGS_SQUAT, Body, armband, breathe_overlay, buckle, kerchief, make_skeleton, merge, outfit, pouch, run_overlay,
                            sweep_arm)
from gen_recruits import HAND_PT
from gen_roster import HIDE, fix_getup2
from glb import Anim, Skeleton, normalize, v3
from hair import direction

HS = 1.075  # ~1.99 m
FACE = {"head/head-square": 0.18, "head/head-oval": 0.25, "chin/chin-width-incr": 0.15, "chin/chin-prominent-incr": 0.2, "nose/nose-width2-incr": 0.35, "nose/nose-hump-incr": 0.45,
        "cheek/l-cheek-bones-incr": 0.85, "cheek/l-cheek-volume-incr": 0.25, "mouth/mouth-scale-horiz-incr": 0.2, "mouth/mouth-upperlip-volume-incr": 0.35, "mouth/mouth-lowerlip-volume-incr": 0.45,
        "eyes/l-eye-scale-incr": 0.35, "eyes/l-eye-corner2-up": 0.25, "eyebrows/eyebrows-angle-up": 0.3}

# ---------------------------------------------------------------------------
# The shield
# ---------------------------------------------------------------------------

SHIELD_HH = 0.58               # half its height
SHIELD_OFF = (0.075, -0.055, 0.070)  # its middle from the grip in her fist


def _tip(u0, v0, r0, u1, v1, r1, n=9):
    """The outline round two circles: a finger."""
    a = math.atan2(v1 - v0, u1 - u0)
    out = [(u1 + r1 * math.cos(a + q), v1 + r1 * math.sin(a + q)) for q in np.linspace(-math.pi / 2, math.pi / 2, n)]
    return out + [(u0 + r0 * math.cos(a + q), v0 + r0 * math.sin(a + q)) for q in np.linspace(math.pi / 2, 3 * math.pi / 2, n)]


HAND = [  # a hand print about 0.17 tall (u to the right, v up), fingers spread
    [(0.047 * math.cos(q) * (1.0 + 0.05 * math.sin(3 * q)) - 0.002, -0.030 + 0.044 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 25)[:-1]],
    _tip(-0.024, -0.052, 0.022, 0.022, -0.054, 0.024),
    _tip(-0.041, 0.020, 0.0085, -0.052, 0.066, 0.0080), _tip(-0.020, 0.026, 0.0095, -0.022, 0.089, 0.0085), _tip(0.004, 0.027, 0.0095, 0.010, 0.090, 0.0085),
    _tip(0.027, 0.020, 0.0090, 0.042, 0.073, 0.0080), _tip(0.040, -0.030, 0.0125, 0.082, 0.014, 0.0095)]


def decal(b, at, poly, color, joint, lift, n, cuts=0.018, mat="cloth"):
    """A flat painted shape on a curved plate: at(u, v, lift) -> point; poly: a convex outline."""
    P = np.array(poly, float)
    c = P.mean(0)
    pts = []
    for i in range(len(P)):
        a, e = P[i], P[(i + 1) % len(P)]
        k = max(1, int(math.ceil(np.linalg.norm(e - a) / cuts)))
        pts += [a + (e - a) * j / k for j in range(k)]
    J = b.J(joint)
    C0 = at(c[0], c[1], lift)
    for i in range(len(pts)):
        a, e = pts[i], pts[(i + 1) % len(pts)]
        A, E = at(a[0], a[1], lift), at(e[0], e[1], lift)
        nn = [n(c[0]), n(a[0]), n(e[0])]
        b.g._oriented([b.sc(C0), b.sc(A), b.sc(E)], nn[0], color, J, mat, normals=nn)


def shield_plate(b, hh, joint, red="red", steel="steel_dark", hand=True, seed=31, worn=1.0):
    """A curved plate of steel standing upright round the origin with its face to +Z: a rolled edge, riveted ribs, a
    sight slit, police paint scraped off, a red hand pressed on it. worn: how much of the scratches and chips to draw."""
    cr, wa = 0.62, 29.0
    ctr = v3(0, 0, -cr)
    at = lambda u, v, lift=0.0: ctr + v3(math.sin(u / cr) * (cr + lift), v, math.cos(u / cr) * (cr + lift))
    nm = lambda u: v3(math.sin(u / cr), 0, math.cos(u / cr))
    g = np.random.default_rng(seed)
    segs = 20 if worn > 0.5 else 12
    b.visor_strip(ctr, cr, -wa, wa, -hh, hh, steel, joint, thick=0.016, segs=segs)
    ua = math.radians(wa) * cr
    edge = [at(u, hh, 0.008) for u in np.linspace(-ua, ua, 17)]
    low = [at(u, -hh, 0.008) for u in np.linspace(ua, -ua, 17)]
    sr = [at(ua, v, 0.008) for v in np.linspace(hh, -hh, 9)][1:-1]
    sl = [at(-ua, v, 0.008) for v in np.linspace(-hh, hh, 9)][1:-1]
    loop = edge + sr + low + sl
    b.tube_path(loop + [loop[0], loop[1]], [0.0125] * (len(loop) + 2), "steel", joint, "metal", sides=8)       # a rolled steel edge
    for v in (hh - 0.185, -hh + 0.10):                                     # cross ribs with rivets
        b.visor_strip(ctr, cr + 0.014, -wa + 2, wa - 2, v - 0.020, v + 0.020, "gunmetal", joint, thick=0.008, segs=segs)
        for u in np.linspace(-ua * 0.86, ua * 0.86, 8):
            b.ball(at(u, v, 0.023), (0.0075, 0.0075, 0.005), "steel", joint, "metal", rings=3, segs=8)
    b.visor_strip(ctr, cr + 0.014, -15, 15, hh - 0.135, hh - 0.050, "gunmetal", joint, thick=0.006, segs=10)       # the sight slit
    b.visor_strip(ctr, cr + 0.018, -12.5, 12.5, hh - 0.117, hh - 0.068, "lens_dark", joint, thick=0.005, segs=10)
    for i in range(30):                                                       # what is left of the police paint: a pale band, chipped
        u0 = -ua * 0.96 + i * (2 * ua * 0.96 / 30)
        u1 = u0 + 2 * ua * 0.96 / 30 + 0.0005
        if g.random() < 0.15:
            continue
        lo, hi_ = -hh + 0.165 + g.uniform(-0.012, 0.020), -hh + 0.255 + g.uniform(-0.020, 0.012)
        decal(b, at, [(u0, lo), (u1, lo + g.uniform(-0.006, 0.006)), (u1, hi_ + g.uniform(-0.006, 0.006)), (u0, hi_)], "soldier_mark", joint, 0.0172, nm)
    for k in range(int(60 * worn)):                                           # scratches
        u, v, a, L = g.uniform(-ua * 0.9, ua * 0.9), g.uniform(-hh * 0.92, hh * 0.60), g.uniform(-0.9, 0.9), g.uniform(0.02, 0.10)
        if abs(u + L * math.cos(a)) < ua * 0.95 and abs(v + L * math.sin(a)) < hh * 0.92:
            b.seg(at(u, v, 0.0168), at(u + L * math.cos(a), v + L * math.sin(a), 0.0168), 0.0022, 0.0010, "steel_edge", joint, out=tuple(nm(u)), mat="metal", bevel=0.0)
    if hand:                                                                  # the red hand, dipped in paint and pressed on the steel
        k, top = 2.05, 0.055 + 0.04
        for poly in HAND:
            decal(b, at, [(u * k + 0.005, v * k + top) for u, v in poly], red, joint, 0.0186, nm, cuts=0.02)
        for u, v0, L in ((-0.062, -0.140, 0.10), (0.010, -0.148, 0.17), (0.048, -0.140, 0.065), (-0.020, -0.147, 0.05)):
            v0 += top
            decal(b, at, [(u - 0.005, v0), (u + 0.005, v0), (u + 0.0035, v0 - L), (u - 0.0035, v0 - L)], red, joint, 0.0186, nm)
            b.ball(at(u, v0 - L, 0.0175), (0.006, 0.009, 0.0016), red, joint, rings=3, segs=8)
    b.visor_strip(ctr, cr - 0.004, -wa + 3, wa - 3, -hh * 0.9, hh * 0.9, "charcoal", joint, mat="cloth", thick=0.004, segs=12)


def carried_shield(b, joint="shield_L", red="red", hh=SHIELD_HH, off=SHIELD_OFF, **kw):
    """The plate with its upright grip and forearm pad, on the bone in the fist."""
    o = b.P(joint) / b.s
    c = o + v3(*off)
    b.g.push(offset=b.sc(c))
    try:
        shield_plate(b, hh, joint, red=red, **kw)
    finally:
        b.g.pop()
    z = off[2] - 0.012                                                         # the grip: a bar on two brackets
    b.tube_path([o + v3(0, -0.085, z), o + v3(0, -0.080, 0.012), o + v3(0, -0.066, 0.0), o + v3(0, 0.066, 0.0), o + v3(0, 0.080, 0.012), o + v3(0, 0.085, z)],
                [0.010, 0.010, 0.0135, 0.0135, 0.010, 0.010], "leather", joint, sides=10)
    b.rbox(o + v3(0.150, -0.005, z - 0.030), (0.150, 0.100, 0.020), "leather", joint, bevel=0.008)      # where the forearm rests


# ---------------------------------------------------------------------------
# Halina
# ---------------------------------------------------------------------------

def build_halina():
    S = HS
    sk = make_skeleton(scale=S, build="big", extra=[("shield_L", "hand_L", HAND_PT)])
    b = Body(sk, scale=S, hi=True)
    O = outfit("halina")  # her garments' colours are outfit slots (glb.OUTFITS)
    U, UD, A, AE, RED, RD = O("navy"), O("navy_dark"), O("charcoal"), O("gunmetal"), O("red"), O("red_dark")
    b.human(sex="female", muscle=0.90, weight=0.35, ideal=0.45, age=0.42, face=FACE, arm=1.08, leg=1.05, width=0.98, depth=1.03, neck=1.02, loose=1.15, folds=("uniform", "uniform"))
    b.torso(U, U, UD, neckline=0.092, dip=0.02, open_neck="charcoal")
    b.limbs(U, "skin", "black", UD, UD, "black", boot_top=0.40, boot="laced", laces="charcoal", worn=True, rolled=U, tread_r=1.03)
    b.belt(0.995, 1.052, 0.016, "black")
    b.tunic(U, length=0.18, flare=0.025, seed=6)
    buckle(b, 1.022, "steel", "spine", 0.022, w=0.056, h=0.046)
    # half of the armour is gone: the breastplate, the left shoulder, the shins stay
    plate = [(-0.124, 1.165), (0.124, 1.165), (0.156, 1.275), (0.150, 1.400), (0.082, 1.462), (-0.082, 1.462), (-0.150, 1.400), (-0.156, 1.275)]
    b.applique(plate, A, "chest", inflate=0.012, thick=0.024, mat="metal")
    b.applique(plate, A, "chest", inflate=0.010, thick=0.022, side=-1, mat="metal")
    for sx in (1, -1):
        b.applique([(sx * 0.030, 1.200), (sx * 0.050, 1.200), (sx * 0.060, 1.430), (sx * 0.040, 1.430)][::sx], AE, "chest", inflate=0.035, thick=0.005, mat="metal")
    b.applique([(-0.122, 1.098), (0.122, 1.098), (0.128, 1.158), (-0.128, 1.158)], AE, "spine", inflate=0.010, thick=0.018, mat="metal")
    g = np.random.default_rng(8)
    for k in range(22):                                    # scratched
        x, y, a, L = g.uniform(-0.12, 0.12), g.uniform(1.20, 1.43), g.uniform(-1.2, 1.2), g.uniform(0.012, 0.045)
        p0, F0 = b.on(x, y, 1, 0.0366)
        p1, F1 = b.on(x + L * math.cos(a), y + L * math.sin(a), 1, 0.0366)
        if abs(x + L * math.cos(a)) < 0.125 and 1.19 < y + L * math.sin(a) < 1.44:
            b.seg(p0, p1, 0.0018, 0.0010, "steel", "chest", out=tuple(F0[:, 2]), mat="metal", bevel=0.0)
    b.collar(U, h=0.046, gap=0.016, thick=0.008, front=0.20)
    kerchief(b, RED, RD, top=1.566, thick=0.034, spread=0.046, dip=0.028, gap=0.012, seed=23, size=1.15, tails=False)
    b.shoulder_cup("L", A, lame=AE, edge="steel_dark", rise=0.014)
    for s in ("L", "R"):
        b.leg_guard(s, A, edge=AE)
        b.knee_cup(s, A, edge=AE)
    # right arm bare below the rolled sleeve, wrapped wrist; red cloth on the upper arm
    armband(b, RED, s="R")
    b.limb_band("R", "forearm", 0.66, 0.97, "cream", gap=0.0035, lip=0.003)
    for t in (0.71, 0.80, 0.89):
        b.limb_band("R", "forearm", t, t + 0.018, "paint_cream", gap=0.0055, lip=0.002)
    # belt: pouches and handcuffs
    pouch(b, -0.125, 0.99, "black", "spine", 0.022, w=0.07, h=0.062, d=0.042)
    q = b.ts.point(math.radians(152), 0.995, 0.045)
    for k in (0, 1):
        ring(b, q + v3(-0.004 * k, -0.035 - 0.050 * k, 0.012 * k), (0.8, 0.1, 0.5 - 0.7 * k), 0.029, 0.0042, "steel", "hips", segs=22)
    # head: a broken nose, a scar through the lip, cropped fair hair shaved at the sides
    b.face(dict(skin=(222, 172, 144), lips=(178, 92, 84), lip_k=1.0, brows=(136, 104, 66), hair=(164, 126, 78), iris=(92, 124, 112), brow_w=0.95, blush=0.65, lash=0.85, lines=0.30, tired=0.30,
                dirt=0.22, freckles=46, seed=404, scars=(((0.014, -0.052), (0.017, -0.066), (0.021, -0.082)), ((-0.030, 0.026), (-0.036, 0.012), (-0.041, -0.010)))),
           mood={"browDown": 0.36, "eyeSquint": 0.22, "mouthPress": 0.12, "mouthSmileRight": 0.14}, lash=0.9)
    h = b.hair("hair_blonde", seed=61)
    h.cap(h=0.006)
    tie = (180.0, 26.0)
    h.gather(tie, 46, h=(0.0005, 0.010, 0.012))
    h.gather(tie, 26, h=(0.0005, 0.013, 0.015), start=(2.0, 14.0), fill=0.8)
    # a thick braid laid round the head
    lines = []
    n = 150
    for k in range(3):
        ph = 2 * math.pi * k / 3
        pts = []
        for i in range(n + 1):
            az = -172 + 344 * i / n
            el = 47 - 13 * abs(az / 172) ** 1.5
            w = 2 * math.pi * 11 * i / n + ph
            pts.append(h.skull.at(direction(az, el + 5.2 * math.sin(w)), 0.0215 + 0.0085 * math.sin(2 * w + 0.6))[0])
        lines.append(pts)
    for k, pts in enumerate(lines):
        b.tube_path([v3(q) for q in pts], [0.0125 * (0.75 if i < 6 or i > n - 6 else 1.0) for i in range(n + 1)], ("hair_blonde", "hair_blonde_hi", "hair_blonde")[k], "head", sides=9)
    for sx, a, L in ((1, 48, 0.085), (-1, 50, 0.100), (1, 58, 0.120), (-1, 60, 0.090)):          # loose strands
        p0 = h.skull.at(direction(sx * a, float(h.line(a)) + 3), 0.004)[0]
        h.lock(h.fall(p0, (sx * 0.7, 0.0, 0.5), L, n=9, weight=4.5, clear=0.006, wave=0.010, phase=a), 0.0085, thick=0.0025, soft=0.4, taper=(0.6, 1.0, 0.05))
    X.long_baton(b)
    carried_shield(b, red=RED)
    return sk, b.g


# ---------------------------------------------------------------------------
# Halina's moves
# ---------------------------------------------------------------------------

def sh(x, y, z, yaw=0.0, pitch=0.0, roll=0.0, turn=0.0, pole=None):
    """The shield: its grip measured from the left shoulder (left, up, forward) and where its face looks, seen from where
    she faces. turn: the yaw of her hips in that key (the tracks themselves are relative to the hips)."""
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    out = {"shield@at": (x * c - z * s, y, x * s + z * c), "shield@aim": (yaw - turn, pitch, roll)}
    if pole:
        out["shield@pole"] = pole
    return out


H_LEGS = {"thigh_L": (-34, 8, 14), "shin_L": (42, 0, 0), "foot_L": (-8, -8, 0),
          "thigh_R": (16, -16, -14), "shin_R": (30, 0, 0), "foot_R": (-46, 16, 0)}
H_WIDE = {"thigh_L": (-46, 12, 18), "shin_L": (58, 0, 0), "foot_L": (-12, -10, 0),
          "thigh_R": (24, -12, -20), "shin_R": (42, 0, 0), "foot_R": (-62, 10, 0)}
H_LUNGE = {"thigh_L": (-78, 6, 10), "shin_L": (84, 0, 0), "foot_L": (-6, 0, 0),
           "thigh_R": (32, -6, -8), "shin_R": (30, 0, 0), "foot_R": (-54, 0, 0)}
H_BRACE = {"thigh_L": (-62, 14, 16), "shin_L": (78, 0, 0), "foot_L": (-16, -10, 0),
           "thigh_R": (30, -14, -18), "shin_R": (40, 0, 0), "foot_R": (-62, 12, 0)}
BATON_UP = {"upperarm_R": (-12, 0, -24), "forearm_R": (-72, 0, 0), "hand_R": (0, 0, 0), "weapon@aim": (12, -50, 0)}
BATON_BACK = {"upperarm_R": (26, 0, -26), "forearm_R": (-40, 0, 0), "hand_R": (0, 0, 0), "weapon@aim": (-24, 60, 0)}   # held back and low
BATON_HIGH = {"upperarm_R": (-160, 0, -34), "forearm_R": (-56, 0, 0), "weapon@aim": (-20, -146, 0)}
BATON_DOWN = {"upperarm_R": (-60, 6, -10), "forearm_R": (-10, 0, 0), "weapon@aim": (2, 44, 0)}
HALINA_STANCE = merge(H_LEGS, BATON_UP, sh(0.03, -0.33, 0.30, yaw=12, pitch=2, turn=-16), {
    "root": (0, -0.075, 0), "hips": (0, -16, 0), "spine": (6, -4, 0), "chest": (0, -4, 0), "neck": (0, 8, 0), "head": (-2, 14, 0),
    "upperarm_L": (-30, 0, 24), "forearm_L": (-60, 0, 0), "hand_L": (0, 0, 0), "scale:shield_L": (1, 0, 0)})


def halina_anims():
    A = []
    S = HALINA_STANCE
    gone, back = {"scale:shield_L": (HIDE, 0, 0)}, {"scale:shield_L": (1, 0, 0)}

    a = Anim("idle", 2.4, S, loop=True)
    a.overlay(breathe_overlay(2.4, amt=2.0, bob=0.008))
    w = 2 * math.pi / 2.4
    # the baton taps the air, the shield settles with her breath
    a.overlay(lambda bone, t: (0, 4 * math.sin(w * t + 0.8), 0) if bone == "weapon@aim" else
              ((0, 0.008 * math.sin(w * t + 0.4), 0) if bone == "shield@at" else
               ((1.4 * math.sin(w * t + 1.0), 0, 0) if bone == "shield@aim" else None)))
    A.append(a)

    run = merge(S, LEGS_NEUTRAL, sh(0.03, -0.27, 0.27, yaw=30, pitch=4), {
        "root": (0, -0.06, 0), "hips": (0, 0, 0), "spine": (16, 0, 0), "chest": (4, 0, 0), "neck": (0, 0, 0), "head": (-16, 0, 0),
        "upperarm_R": (4, 0, -18), "forearm_R": (-74, 0, 0), "weapon@aim": (8, -52, 0)})
    a = Anim("run", 0.58, run, loop=True)
    ro = run_overlay(0.58, amp=54, knee=100, bob=0.05, arm=0, twist=7, lean=5, duty=0.25, speed=6.3)
    a.overlay(ro)

    def carry(bone, t):  # the baton arm pumps, the shield gives a little with every step
        d = ro.duty
        s = math.cos(2 * math.pi * ((t / 0.58) % 1.0 - (d + (1 - d) * 0.72)))  # +1: left leg forward
        if bone == "upperarm_R":
            return (-32 * s, 0, 0)
        if bone == "forearm_R":
            return (-12 * s, 0, 0)
        if bone == "shield@at":
            return (0.0, -0.014 * math.cos(4 * math.pi * t / 0.58), 0.018 * s)
        if bone == "shield@aim":
            return (3.0 * s, 0, 0)
        return None
    a.overlay(carry)
    A.append(a)

    # --- light combo -----------------------------------------------------------------------------
    a = Anim("atk1", 0.56, S)  # the shield punched straight forward
    a.key(0.09, merge(H_WIDE, sh(0.02, -0.26, 0.17, yaw=6, turn=26), BATON_BACK, {
        "hips": (0, 26, 0), "spine": (6, 6, 0), "chest": (0, 10, 0), "head": (-4, -30, 0), "root": (0, -0.12, -0.05)}), "out")
    a.key(0.19, merge(H_LUNGE, sh(-0.04, -0.12, 0.52, yaw=0, pitch=-5, turn=-32), BATON_BACK, {
        "hips": (0, -32, 0), "spine": (16, -8, 0), "chest": (4, -10, 0), "head": (-12, 36, 0), "root": (0, -0.22, 0.24)}), "snap")
    a.key(0.30, {**sh(-0.03, -0.14, 0.47, yaw=0, pitch=-2, turn=-32), "root": (0, -0.21, 0.22)}, "smooth")
    a.key(0.56, S)
    a.hit(0.17)
    A.append(a)

    a = Anim("atk2", 0.60, S)  # baton forehand, right to left, past the shield
    a.key(0.11, merge(H_WIDE, sh(0.06, -0.28, 0.30, yaw=34, turn=-40), {
        "hips": (0, -40, 0), "spine": (4, -8, 0), "chest": (0, -20, 0), "head": (-6, 34, 0), "root": (0, -0.12, -0.02),
        "upperarm_R": (-40, -34, -72), "forearm_R": (-52, 0, 0), "weapon@aim": (-122, -16, 90)}), "out")
    a.key(0.24, {"hips": (0, 24, 0), "spine": (14, 8, 0), "chest": (0, 24, 0), "head": (-8, -14, 0), "root": (0, -0.16, 0.14),
                 **sh(0.22, -0.34, -0.14, yaw=118, turn=24), **sweep_arm(116, lift=-74, bend=-10), "weapon@aim": (104, 10, 90)}, "snap")
    a.key(0.34, {**sweep_arm(134, lift=-66, bend=-18), "weapon@aim": (128, 16, 90)}, "out")
    a.key(0.60, S)
    a.hit(0.21)
    A.append(a)

    a = Anim("atk3", 0.62, S)  # backhand with the shield: its rim sweeps from right to left
    a.key(0.12, merge(H_WIDE, sh(-0.36, -0.18, 0.26, yaw=-34, turn=-34, pole=(0.6, -0.5, 0.6)), BATON_BACK, {
        "hips": (0, -34, 0), "spine": (8, -8, 0), "chest": (0, -22, 0), "head": (-6, 34, 0), "root": (0, -0.14, 0.0)}), "out")
    a.key(0.20, {**sh(0.06, -0.10, 0.54, yaw=34, turn=0), "hips": (0, 0, 0), "chest": (0, 4, 0), "spine": (10, 0, 0), "root": (0, -0.16, 0.10)}, "in")
    a.key(0.27, {**sh(0.42, -0.10, 0.20, yaw=112, turn=32), "hips": (0, 32, 0), "chest": (0, 18, 0), "spine": (8, 8, 0), "head": (-8, -18, 0),
                 "root": (0, -0.16, 0.16)}, "out")
    a.key(0.36, {**sh(0.40, -0.14, 0.10, yaw=128, turn=36), "hips": (0, 36, 0)}, "out")
    a.key(0.62, S)
    a.hit(0.21)
    A.append(a)

    a = Anim("atk4", 0.72, S)  # overhead baton, the whole weight behind it
    a.key(0.18, merge(H_WIDE, BATON_HIGH, sh(0.02, -0.22, 0.34, yaw=16, turn=-22), {
        "hips": (0, -22, 0), "spine": (-8, -4, 0), "chest": (-6, -12, 0), "head": (-8, 22, 0), "root": (0, -0.05, -0.03)}), "out")
    a.key(0.31, merge(H_LUNGE, BATON_DOWN, sh(0.16, -0.30, 0.12, yaw=62, turn=12), {
        "hips": (0, 12, 0), "spine": (28, 4, 0), "chest": (10, 8, 0), "head": (-24, -10, 0), "root": (0, -0.26, 0.26)}), "snap")
    a.key(0.44, {"root": (0, -0.25, 0.24)}, "smooth")
    a.key(0.72, S)
    a.hit(0.28)
    A.append(a)

    # a short charge, shoulder behind the shield, and a heave at the end of it
    behind = merge(sh(-0.05, -0.18, 0.27, yaw=2, pitch=8, turn=-38), BATON_BACK, {
        "hips": (0, -38, 0), "spine": (24, -8, 0), "chest": (6, -6, 0), "neck": (-8, 18, 0), "head": (-14, 26, 0)})
    a = Anim("atk5", 0.86, S)
    a.key(0.10, merge(H_BRACE, sh(0.00, -0.26, 0.20, yaw=6, pitch=4, turn=-20), BATON_BACK, {
        "hips": (0, -20, 0), "spine": (20, -4, 0), "head": (-14, 18, 0), "root": (0, -0.24, -0.04)}), "out")
    stride_keys(a, 0.18, 0.42, behind, turn=-38, z=(0.06, 0.16))
    a.key(0.52, merge(H_LUNGE, sh(-0.02, -0.06, 0.53, yaw=0, pitch=-16, turn=-28), BATON_BACK, {
        "hips": (0, -28, 0), "spine": (12, -6, 0), "chest": (-2, -8, 0), "head": (-14, 30, 0), "root": (0, -0.22, 0.30)}), "snap")
    a.key(0.62, {"root": (0, -0.21, 0.28)}, "smooth")
    a.key(0.86, S)
    a.hit(0.24, 0.50)
    A.append(a)

    a = Anim("atk6", 0.98, S)  # two quick blows with the baton, then the shield driven up under the chin
    a.key(0.08, merge(H_WIDE, sh(0.08, -0.28, 0.28, yaw=40, turn=-34), {
        "hips": (0, -34, 0), "chest": (0, -16, 0), "head": (-6, 28, 0), "root": (0, -0.12, 0.0),
        "upperarm_R": (-44, -30, -72), "forearm_R": (-52, 0, 0), "weapon@aim": (-120, -14, 90)}), "out")
    a.key(0.18, {"hips": (0, 20, 0), "chest": (0, 22, 0), "spine": (10, 8, 0), "head": (-8, -12, 0), "root": (0, -0.14, 0.08),
                 **sh(0.22, -0.34, -0.14, yaw=118, turn=20), **sweep_arm(120, lift=-72, bend=-14), "weapon@aim": (112, 10, 90)}, "snap")
    a.key(0.26, {**sweep_arm(142, lift=-62, bend=-50), "weapon@aim": (132, -4, -90)}, "out")
    a.key(0.37, {"hips": (0, -36, 0), "chest": (0, -26, 0), "spine": (10, -8, 0), "head": (-8, 30, 0), "root": (0, -0.15, 0.14),
                 **sweep_arm(-26, lift=-80, bend=-6), "weapon@aim": (-106, 6, -90), **sh(0.06, -0.38, 0.22, yaw=30, turn=-36)}, "snap")
    a.key(0.50, merge(LEGS_SQUAT, sh(0.02, -0.50, 0.26, yaw=4, pitch=-22, turn=8), BATON_BACK, {
        "hips": (0, 8, 0), "spine": (30, 4, 0), "chest": (8, 6, 0), "head": (-26, -8, 0), "root": (0, -0.30, 0.10)}), "out")
    a.key(0.63, merge(H_LEGS, sh(-0.04, 0.24, 0.44, yaw=0, pitch=-42, turn=-26), BATON_BACK, {
        "hips": (0, -26, 0), "spine": (-10, -6, 0), "chest": (-8, -8, 0), "head": (-14, 26, 0), "root": (0, -0.02, 0.24)}), "snap")
    a.key(0.74, {**sh(-0.03, 0.18, 0.42, yaw=0, pitch=-34, turn=-26), "root": (0, -0.04, 0.22)}, "smooth")
    a.key(0.98, S)
    a.hit(0.15, 0.34, 0.60)
    A.append(a)

    # Gate Breaker: the shield swung up over her head and rammed into the ground on its edge
    planted = merge(H_BRACE, sh(-0.06, -0.33, 0.40, yaw=2, pitch=0, turn=-14), {
        "hips": (0, -14, 0), "spine": (26, -4, 0), "chest": (8, -2, 0), "neck": (-4, 6, 0), "head": (-20, 12, 0), "root": (0, -0.44, 0.26),
        "upperarm_R": (20, 0, -40), "forearm_R": (-30, 0, 0), "weapon@aim": (-50, 24, 0)})
    a = Anim("atk7", 1.25, S)
    a.key(0.16, merge(LEGS_SQUAT, sh(0.02, -0.42, 0.28, yaw=8, pitch=6, turn=-4), BATON_BACK, {
        "hips": (0, -4, 0), "spine": (26, 0, 0), "chest": (6, 0, 0), "head": (-18, 4, 0), "root": (0, -0.26, 0.0)}), "out")
    a.key(0.40, merge(H_LEGS, sh(-0.10, 0.50, 0.20, yaw=0, pitch=-24, turn=-6, pole=(1.0, -0.3, 0.4)), {
        "hips": (0, -6, 0), "spine": (-14, 0, 0), "chest": (-10, 0, 0), "head": (-14, 6, 0), "root": (0, 0.0, 0.02),
        "upperarm_R": (-20, 0, -50), "forearm_R": (-40, 0, 0), "weapon@aim": (-40, -10, 0)}), "out")
    a.key(0.50, {"root": (0, 0.03, 0.05)}, "smooth")
    a.key(0.62, planted, "in")
    a.key(0.90, {"root": (0, -0.43, 0.25)}, "smooth")
    a.key(1.25, S)
    a.hit(0.62)
    A.append(a)

    # --- charge attacks -----------------------------------------------------------------------------
    a = Anim("charge1", 0.88, S)  # Heave: down behind the shield, then everything up
    a.key(0.15, merge(LEGS_SQUAT, sh(0.00, -0.52, 0.27, yaw=4, pitch=-20, turn=10), BATON_BACK, {
        "hips": (0, 10, 0), "spine": (34, 4, 0), "chest": (8, 4, 0), "head": (-28, -8, 0), "root": (0, -0.34, -0.02)}), "out")
    a.key(0.31, merge(H_LEGS, sh(-0.05, 0.32, 0.42, yaw=0, pitch=-50, turn=-26), {
        "hips": (0, -26, 0), "spine": (-14, -4, 0), "chest": (-12, -6, 0), "head": (-14, 24, 0), "root": (0, 0.03, 0.20),
        "upperarm_R": (34, 0, -34), "forearm_R": (-30, 0, 0), "weapon@aim": (-30, 64, 0),
        "thigh_L": (-24, 8, 10), "shin_L": (24, 0, 0), "foot_L": (0, -8, 0)}), "snap")
    a.key(0.48, {**sh(-0.04, 0.26, 0.40, yaw=0, pitch=-42, turn=-26), "root": (0, 0.0, 0.18)}, "smooth")
    a.key(0.88, S)
    a.hit(0.28)
    A.append(a)

    # Battering Ram: a run behind the shield that takes everyone along, and a heave that throws the lot off
    a = Anim("charge2", 1.60, S)
    a.key(0.16, merge(H_BRACE, sh(0.02, -0.26, 0.18, yaw=6, pitch=4, turn=-24), BATON_BACK, {
        "hips": (0, -24, 0), "spine": (26, -4, 0), "chest": (6, 0, 0), "head": (-18, 20, 0), "root": (0, -0.28, -0.08)}), "out")
    ram = merge(behind, {"spine": (30, -8, 0), "neck": (-10, 18, 0), "head": (-18, 26, 0)})
    stride_keys(a, 0.26, 1.10, ram, turn=-38, z=(0.04, 0.10))
    a.key(1.18, merge(H_BRACE, sh(0.02, -0.34, 0.20, yaw=4, pitch=0, turn=-12), BATON_BACK, {
        "hips": (0, -12, 0), "spine": (24, 0, 0), "chest": (6, 0, 0), "head": (-18, 12, 0), "root": (0, -0.30, 0.10)}), "out")
    a.key(1.30, merge(H_LUNGE, sh(-0.04, 0.06, 0.52, yaw=0, pitch=-26, turn=-30), BATON_BACK, {
        "hips": (0, -30, 0), "spine": (6, -6, 0), "chest": (-6, -8, 0), "head": (-12, 30, 0), "root": (0, -0.16, 0.32)}), "snap")
    a.key(1.40, {"root": (0, -0.16, 0.30)}, "smooth")
    a.key(1.60, S)
    a.hit(0.34, 0.52, 0.70, 0.88, 1.06, 1.28)
    A.append(a)

    # Stamp: a jump, and the flat of the shield slapped on the ground: whoever stands near falls over
    a = Anim("charge3", 1.05, S)
    a.key(0.14, merge(LEGS_SQUAT, sh(0.04, -0.36, 0.26, yaw=10, pitch=10, turn=-4), BATON_BACK, {
        "hips": (0, -4, 0), "spine": (26, 0, 0), "chest": (6, 0, 0), "head": (-18, 4, 0), "root": (0, -0.28, 0.0)}), "out")
    a.key(0.32, merge(sh(-0.02, 0.40, 0.30, yaw=0, pitch=-10, turn=0, pole=(1.0, -0.3, 0.4)), {
        "hips": (0, 0, 0), "spine": (-10, 0, 0), "chest": (-8, 0, 0), "head": (-6, 0, 0), "root": (0, 0.52, 0.06),
        "upperarm_R": (-30, 0, -60), "forearm_R": (-40, 0, 0), "weapon@aim": (-40, -20, 0),
        "thigh_L": (-70, 6, 12), "shin_L": (96, 0, 0), "foot_L": (10, 0, 0), "thigh_R": (-26, -6, -12), "shin_R": (90, 0, 0), "foot_R": (16, 0, 0)}), "out")
    a.key(0.50, merge(sh(-0.10, -0.52, 0.40, yaw=0, pitch=84, turn=0, pole=(1.0, 0.3, -0.4)), {
        "hips": (0, 0, 0), "spine": (46, 0, 0), "chest": (18, 0, 0), "neck": (-10, 0, 0), "head": (-28, 0, 0), "root": (0, -0.52, 0.10),
        "upperarm_R": (30, 0, -56), "forearm_R": (-20, 0, 0), "weapon@aim": (-60, 10, 0),
        "thigh_L": (-104, 10, 14), "shin_L": (112, 0, 0), "foot_L": (-10, 0, 0), "thigh_R": (-20, -8, -16), "shin_R": (112, 0, 0), "foot_R": (-50, 0, 0)}), "in")
    a.key(0.72, {"root": (0, -0.50, 0.10)}, "smooth")
    a.key(1.05, S)
    a.hit(0.50)
    A.append(a)

    # Shield Throw: a turn on the spot like a hammer thrower, the shield leaves her hand and comes back to it
    a = Anim("charge4", 1.50, S)
    a.key(0.14, merge(H_WIDE, sh(0.34, -0.18, 0.06, yaw=100, pitch=0, roll=70, turn=46), BATON_BACK, {
        "hips": (0, 46, 0), "spine": (12, 8, 0), "chest": (0, 22, 0), "head": (-8, -40, 0), "root": (0, -0.18, -0.04)}), "out")
    a.key(0.40, merge(H_LUNGE, sh(0.02, -0.02, 0.56, yaw=0, pitch=60, roll=0, turn=-40), {
        "hips": (0, -40, 0), "spine": (14, -8, 0), "chest": (4, -22, 0), "head": (-12, 48, 0), "root": (0, -0.22, 0.22),
        "upperarm_R": (30, 0, -44), "forearm_R": (-30, 0, 0), "weapon@aim": (-40, 40, 0)}), "snap")
    a.key(0.401, gone, "lin")
    a.key(0.58, {**sh(-0.18, -0.06, 0.52, yaw=-20, pitch=30, turn=-44), "hips": (0, -44, 0)}, "out")
    a.key(0.94, merge(H_WIDE, sh(0.02, 0.00, 0.50, yaw=0, turn=-20), BATON_UP, {
        "hips": (0, -20, 0), "spine": (4, -4, 0), "chest": (0, -8, 0), "head": (-6, 24, 0), "root": (0, -0.12, 0.10), "openL": (1, 0, 0)}), "smooth")
    a.key(1.199, {}, "smooth")
    a.key(1.20, back, "lin")
    a.key(1.28, merge(sh(0.06, -0.12, 0.18, yaw=10, turn=14), {  # the catch drives her arm back
        "hips": (0, 14, 0), "chest": (-4, 10, 0), "spine": (-6, 4, 0), "head": (-6, -12, 0), "root": (0, -0.14, -0.06), "openL": (0, 0, 0)}), "out")
    a.key(1.50, S)
    a.hit(0.39, 1.20)
    A.append(a)

    # Whirlwind: three turns with shield and baton out, and a slam to stop
    a = Anim("charge5", 1.52, S)
    a.chain = (0.012, 1.0)
    out_ = merge(sweep_arm(-14, lift=-78, bend=-8), {"weapon@aim": (-96, 6, -90)}, sh(0.36, -0.12, 0.24, yaw=70))
    a.key(0.14, merge(H_WIDE, sh(0.02, -0.26, 0.30, yaw=30), {"hips": (0, 40, 0), "chest": (0, 14, 0), "root": (0, -0.16, 0),
                                                            "upperarm_R": (-60, 70, -44), "forearm_R": (-90, 0, 0), "weapon@aim": (96, 8, -90)}), "out")
    a.key(0.24, merge(out_, {"hips": (0, -50, 0), "chest": (0, 0, 0), "spine": (6, 0, 0), "head": (-6, 0, 0), "root": (0, -0.16, 0.02)}), "lin")
    a.key(0.84, merge(out_, {"hips": (0, -50 - 3 * 360, 0), "root": (0, -0.16, 0.08)}), "lin")
    a.key(1.02, merge(H_LEGS, sh(-0.06, 0.40, 0.24, yaw=0, pitch=-20, pole=(1.0, -0.3, 0.4)), {
        "hips": (0, -1440, 0), "spine": (-12, 0, 0), "chest": (-8, 0, 0), "head": (-10, 0, 0), "root": (0, 0.02, 0.10),
        "upperarm_R": (-20, 0, -50), "forearm_R": (-40, 0, 0), "weapon@aim": (-40, -10, 0)}), "out")
    a.key(1.14, merge(planted, {"hips": (0, -1440 - 14, 0)}), "in")
    a.key(1.28, {"root": (0, -0.43, 0.25)}, "smooth")
    a.key(1.52, merge(S, {"hips": (0, -1440 - 16, 0)}))
    a.hit(0.28, 0.46, 0.64, 0.82, 1.14)
    A.append(a)

    # Make Way: two beats of the baton on the shield, then a shove that clears the street
    a = Anim("charge6", 1.30, S)
    hold = merge(H_WIDE, sh(0.02, -0.26, 0.20, yaw=14, turn=-6), {
        "hips": (0, -6, 0), "spine": (4, 0, 0), "chest": (-2, 0, 0), "neck": (0, 4, 0), "head": (-6, 4, 0), "root": (0, -0.12, 0.0)})
    off = {"upperarm_R": (-64, -16, -34), "forearm_R": (-40, 0, 0), "weapon@aim": (26, -44, 0)}
    on = {"upperarm_R": (-80, -4, -24), "forearm_R": (-12, 0, 0), "weapon@aim": (107, -8, 0)}
    a.key(0.10, merge(hold, off), "out")
    a.key(0.18, on, "snap")
    a.key(0.27, off, "out")
    a.key(0.36, on, "snap")
    a.key(0.54, merge(H_BRACE, sh(0.05, -0.26, 0.12, yaw=8, pitch=2, turn=18), BATON_BACK, {
        "hips": (0, 18, 0), "spine": (18, 4, 0), "chest": (4, 8, 0), "head": (-14, -20, 0), "root": (0, -0.28, -0.12)}), "out")
    a.key(0.68, merge(H_LUNGE, sh(-0.04, -0.06, 0.56, yaw=0, pitch=-8, turn=-34), {
        "hips": (0, -34, 0), "spine": (16, -8, 0), "chest": (2, -10, 0), "head": (-14, 36, 0), "root": (0, -0.24, 0.36),
        "upperarm_R": (44, 0, -36), "forearm_R": (-14, 0, 0), "weapon@aim": (-30, 70, 0)}), "snap")
    a.key(0.90, {"root": (0, -0.23, 0.34)}, "smooth")
    a.key(1.30, S)
    a.hit(0.18, 0.36, 0.66)
    A.append(a)

    # The Wall Falls: a run-up in the air, she comes down with the whole shield under her
    a = Anim("charge7", 1.75, S)
    a.key(0.18, merge(LEGS_SQUAT, sh(0.02, -0.42, 0.24, yaw=8, pitch=0, turn=-4), BATON_BACK, {
        "hips": (0, -4, 0), "spine": (34, 0, 0), "chest": (8, 0, 0), "head": (-24, 4, 0), "root": (0, -0.38, -0.06)}), "out")
    a.key(0.50, merge(sh(-0.10, 0.44, 0.26, yaw=0, pitch=-30, turn=0, pole=(1.0, -0.3, 0.4)), {
        "hips": (0, 0, 0), "spine": (-16, 0, 0), "chest": (-12, 0, 0), "head": (0, 0, 0), "root": (0, 1.45, 0.10),
        "upperarm_R": (-140, 0, -50), "forearm_R": (-30, 0, 0), "weapon@aim": (-20, -110, 0),
        "thigh_L": (-60, 6, 12), "shin_L": (100, 0, 0), "foot_L": (20, 0, 0), "thigh_R": (-10, -6, -12), "shin_R": (96, 0, 0), "foot_R": (24, 0, 0)}), "out")
    a.key(0.78, {"root": (0, 1.55, 0.16)}, "smooth")
    a.key(1.00, merge(planted, {"root": (0, -0.50, 0.30), "spine": (34, -4, 0), "head": (-26, 10, 0), "upperarm_R": (40, 0, -60)}), "in")
    a.key(1.32, {"root": (0, -0.48, 0.29)}, "smooth")
    a.key(1.75, S)
    a.hit(1.00)
    A.append(a)

    # --- musou: Shield Wall - she beats the call, the others line up, then all go forward together ----
    a = Anim("musou", 2.60, S)
    t = 0.14
    a.key(t, merge(hold, off), "out")
    for h in (0.24, 0.46, 0.68):
        a.key(h, on, "snap")
        a.key(h + 0.11, off, "out")
    call = merge(H_LEGS, sh(-0.02, -0.26, 0.34, yaw=10, turn=-6), {
        "hips": (0, -6, 0), "spine": (-8, 0, 0), "chest": (-10, 0, 0), "neck": (0, 4, 0), "head": (-18, 4, 0), "root": (0, -0.05, 0.02),
        "upperarm_R": (-168, 0, -18), "forearm_R": (-8, 0, 0), "weapon@aim": (0, -88, 0)})
    a.key(0.96, call, "out")
    a.key(1.10, call, "smooth")
    z = 0.06
    for i, h in enumerate((1.36, 1.64, 1.92)):      # shove, step, shove
        z += 0.10
        a.key(h - 0.13, merge(H_WIDE, sh(0.03, -0.26, 0.18, yaw=6, turn=16), BATON_BACK, {
            "hips": (0, 16, 0), "spine": (14, 4, 0), "chest": (2, 6, 0), "neck": (0, 0, 0), "head": (-12, -16, 0), "root": (0, -0.18, z - 0.06)}), "out")
        a.key(h, merge(H_LUNGE, sh(-0.04, -0.12, 0.52, yaw=0, pitch=-4, turn=-30), BATON_BACK, {
            "hips": (0, -30, 0), "spine": (18, -8, 0), "chest": (4, -8, 0), "head": (-14, 34, 0), "root": (0, -0.22, z)}), "snap")
    a.key(2.10, merge(H_LEGS, sh(-0.08, 0.46, 0.22, yaw=0, pitch=-24, turn=-6, pole=(1.0, -0.3, 0.4)), {
        "hips": (0, -6, 0), "spine": (-14, 0, 0), "chest": (-10, 0, 0), "head": (-14, 6, 0), "root": (0, 0.02, z),
        "upperarm_R": (-30, 0, -56), "forearm_R": (-40, 0, 0), "weapon@aim": (-40, -10, 0)}), "out")
    a.key(2.24, merge(planted, {"root": (0, -0.44, z + 0.10)}), "in")
    a.key(2.36, {"root": (0, -0.43, z + 0.10)}, "smooth")
    a.key(2.60, S)
    a.hit(0.24, 0.46, 0.68, 1.36, 1.64, 1.92, 2.24)
    A.append(a)

    # --- movement, reactions ---------------------------------------------------------------------------
    a = Anim("dodge", 0.50, S)  # no roll with that thing on her arm: a low, hard slide behind the shield
    a.key(0.08, merge(H_BRACE, sh(0.00, -0.22, 0.24, yaw=16, pitch=8, turn=-40), BATON_BACK, {
        "hips": (0, -40, 0), "spine": (30, -6, 0), "chest": (8, 0, 0), "head": (-20, 34, 0), "root": (0, -0.30, 0.06)}), "out")
    a.key(0.20, merge(sh(-0.02, -0.16, 0.26, yaw=8, pitch=14, turn=-52), {
        "hips": (0, -52, 0), "spine": (36, -8, 0), "root": (0, -0.44, 0.20),
        "thigh_L": (-96, 30, 14), "shin_L": (104, 0, 0), "foot_L": (-8, 0, 0), "thigh_R": (26, 20, -30), "shin_R": (30, 0, 0), "foot_R": (-40, 0, 0)}), "out")
    a.key(0.34, {"root": (0, -0.40, 0.18)}, "smooth")
    a.key(0.50, S)
    A.append(a)

    G = merge(S, H_BRACE, sh(-0.09, -0.20, 0.36, yaw=6, pitch=2, turn=-20), {
        "root": (0, -0.24, 0.02), "hips": (0, -20, 0), "spine": (18, -4, 0), "chest": (4, -4, 0), "neck": (-2, 10, 0), "head": (-12, 16, 0),
        "upperarm_R": (22, 0, -28), "forearm_R": (-84, 0, 0), "weapon@aim": (-4, -36, 0)})
    a = Anim("guard", 0.6, G, loop=True)
    a.overlay(breathe_overlay(0.6, amt=1.0, bob=0.004))
    A.append(a)

    a = Anim("guard_hit", 0.35, G)  # the blow goes through the steel into her shoulder
    a.key(0.06, {**sh(-0.07, -0.20, 0.25, yaw=10, pitch=-6, turn=-20), "root": (0, -0.28, -0.12), "spine": (10, -2, 0), "head": (-6, 16, 0)}, "snap")
    a.key(0.16, {**sh(-0.08, -0.20, 0.30, yaw=8, pitch=0, turn=-20), "root": (0, -0.26, -0.09)}, "out")
    a.key(0.35, G, "smooth")
    A.append(a)

    a = Anim("parry", 0.42, G)  # Perfect Block: met at the right moment and thrown back
    a.key(0.09, merge(H_LUNGE, sh(-0.03, -0.02, 0.54, yaw=0, pitch=-18, turn=-34), {
        "root": (0, -0.20, 0.18), "hips": (0, -34, 0), "spine": (10, -8, 0), "chest": (-4, -8, 0), "head": (-12, 32, 0),
        "upperarm_R": (38, 0, -40)}), "snap")
    a.key(0.20, {"root": (0, -0.20, 0.16)}, "smooth")
    a.key(0.42, G, "smooth")
    A.append(a)

    a = Anim("hit", 0.45, S)
    a.key(0.08, {"spine": (-16, 8, 0), "chest": (-10, 0, 6), "head": (-22, 0, 0), "root": (0, -0.10, -0.08),
                 **sh(0.20, -0.30, 0.16, yaw=44, pitch=-10, turn=-16), "upperarm_R": (10, 0, -44)}, "snap")
    a.key(0.2, {"spine": (-8, 6, 0), "chest": (-6, 0, 4), "head": (-10, 0, 0)}, "out")
    a.key(0.45, S)
    A.append(a)

    a = Anim("knockdown", 0.7, S)
    a.key(0.17, {"root": (0, -0.2, -0.24), "hips": (-30, 0, 0), "spine": (-10, 0, 0), **sh(0.24, 0.02, 0.36, yaw=40, pitch=-10),
                 "upperarm_R": (-60, 0, -40), "thigh_L": (-40, 0, 10), "thigh_R": (-20, 0, -10), "head": (20, 0, 0)}, "out")
    a.key(0.5, {"root": (0, -0.78, -0.62), "hips": (-88, 0, 0), "spine": (-5, 0, 0), "chest": (0, 0, 0), "neck": (0, 0, 0), "head": (15, 0, 0),
                **sh(0.20, -0.36, 0.20, yaw=30, pitch=6), "upperarm_R": (-20, 0, -60), "forearm_R": (-20, 0, 0), "weapon@aim": (-40, 70, 0),
                "thigh_L": (-10, 0, 15), "shin_L": (20, 0, 0), "thigh_R": (-30, 0, -10), "shin_R": (50, 0, 0), "foot_L": (0, 0, 0), "foot_R": (0, 0, 0)}, "in")
    a.key(0.7, {}, "smooth")
    A.append(a)

    a = Anim("getup", 0.9, S)
    A.append(a)

    a = Anim("death", 2.2, S)  # leans on the shield as long as she can, sinks to her knees behind it, goes over with it
    a.key(0.25, merge(H_BRACE, {"root": (0, -0.20, -0.08), "spine": (-14, 0, 0), "head": (-22, 0, 0), "upperarm_R": (-10, 0, -40)}), "out")
    prop = sh(-0.04, -0.40, 0.42, yaw=4, pitch=-6)
    a.key(0.70, merge(prop, {"root": (0, -0.46, -0.02), "hips": (6, 0, 0), "spine": (26, 0, 0), "chest": (8, 0, 0), "neck": (0, 0, 0), "head": (20, 0, 0),
                             "thigh_L": (-78, 6, 12), "shin_L": (110, 0, 0), "foot_L": (-30, 0, 0), "thigh_R": (-66, -6, -12), "shin_R": (118, 0, 0), "foot_R": (-34, 0, 0),
                             "upperarm_R": (8, 0, -24), "forearm_R": (-20, 0, 0), "weapon@aim": (-24, 74, 0)}), "smooth")
    a.key(1.15, merge(prop, {"root": (0, -0.50, 0.02), "spine": (32, 0, 0), "head": (32, 0, 0)}), "smooth")
    a.key(1.65, {"root": (0, -0.80, 0.52), "hips": (86, 0, 0), "spine": (0, 0, 0), "chest": (0, 0, 0), "head": (-10, -36, 0),
                 **sh(0.16, -0.10, 0.12, yaw=12, pitch=2, pole=(1.0, 0.2, 0.3)), "thigh_L": (0, 0, 10), "shin_L": (4, 0, 0), "thigh_R": (0, 0, -5), "shin_R": (14, 0, 0),
                 "upperarm_R": (-150, 0, -34), "forearm_R": (0, 0, 0), "weapon@aim": (-70, 85, 0), "foot_L": (40, 0, 0), "foot_R": (40, 0, 0)}, "in")
    a.key(2.2, {}, "smooth")
    A.append(a)

    # victory: the shield planted in front of her, the baton raised, then laid across her shoulder
    a = Anim("victory", 2.6, S, loop=True)
    stand = merge(LEGS_NEUTRAL, sh(-0.02, -0.49, 0.36, yaw=10, pitch=-3), {
        "root": (0, -0.01, 0), "hips": (0, 0, 0), "spine": (0, 0, 0), "chest": (-3, 0, 0), "neck": (0, 0, 0), "head": (-4, 0, 0),
        "thigh_L": (-4, 6, 9), "thigh_R": (2, -8, -9), "foot_L": (4, 0, 0), "foot_R": (-2, 0, 0),
        "upperarm_R": (-18, 0, -26), "forearm_R": (-110, 0, 0), "weapon@aim": (-14, -140, 0)})
    raised = merge(stand, {"upperarm_R": (-166, 0, -20), "forearm_R": (-10, 0, 0), "weapon@aim": (0, -86, 0), "head": (-14, 0, 0), "chest": (-10, 0, 0)})
    a.key(0.0, stand)
    a.key(0.40, raised, "smooth")
    a.key(0.95, raised, "smooth")
    a.key(1.45, stand, "smooth")
    a.key(2.6, stand, "smooth")
    a.overlay(breathe_overlay(2.6, amt=2.0))
    A.append(a)

    # throws with the right hand, the baton hung on her belt for it
    off_, on_ = {"scale:weapon": (HIDE, 0, 0)}, {"scale:weapon": (1, 0, 0)}
    S2 = merge(S, on_)
    a = Anim("throw", 0.9, S2)
    a.key(0.12, {"upperarm_R": (8, 0, -14), "forearm_R": (-30, 0, 0), "head": (-10, 6, 0)}, "out")
    a.key(0.13, off_, "lin")
    a.key(0.30, merge(H_WIDE, sh(0.02, -0.18, 0.38, yaw=10, turn=-34), {
        "upperarm_R": (-150, -20, -44), "forearm_R": (-104, 0, 0), "hips": (0, -34, 0), "spine": (-4, -10, 0), "chest": (-6, -12, 0),
        "neck": (0, 10, 0), "head": (-8, 30, 0), "root": (0, -0.1, -0.04)}), "out")
    a.key(0.44, merge(H_LUNGE, sh(0.16, -0.30, 0.10, yaw=60, turn=18), {
        "upperarm_R": (-112, 10, -14), "forearm_R": (-14, 0, 0), "hips": (0, 18, 0), "spine": (18, 8, 0), "chest": (6, 10, 0),
        "neck": (0, -8, 0), "head": (-12, -14, 0), "root": (0, -0.2, 0.14)}), "snap")
    a.key(0.56, {"upperarm_R": (-40, 24, -8), "forearm_R": (-24, 0, 0)}, "out")
    a.key(0.72, {"upperarm_R": (8, 0, -14), "forearm_R": (-30, 0, 0)}, "smooth")
    a.key(0.73, on_, "lin")
    a.key(0.9, S2)
    a.hit(0.44)
    A.append(a)

    fix_getup2(A, ("shield@at", "shield@aim", "scale:shield_L"))
    return grounded(scaled_roots(A, HS))


# ---------------------------------------------------------------------------
# What belongs to her: the shield in flight, and the comrades of her Shield Wall
# ---------------------------------------------------------------------------

def build_thrown_shield():
    """The shield on its way out and back (scripts/fx/flying_shield.gd): upright round the origin, face to +Z."""
    full = make_skeleton(scale=HS, build="big")
    b = Body(full, scale=HS)
    first = next(iter(full.parent))
    shield_plate(b, SHIELD_HH, first, red=outfit("halina")("red"))
    sk = Skeleton()
    sk.add(first, None, v3(0, 0, 0))
    return sk, b.g


def thrown_shield_anims():
    return [Anim("idle", 1.0, {}, loop=True)]


def build_shield_rebel(variant=0):
    """A comrade with a captured riot shield and baton (Helper "rebel_shield"): the foundry hand or the furnace man of
    the districts, the red hand on their shield too."""
    def arms(b):
        carried_shield(b, worn=0.25, seed=41 + variant)
        X.long_baton(b)
        armband(b, "red")
    return X.build_worker(variant, armed=arms, extra=[("shield_L", "hand_L", HAND_PT)])


def shield_rebel_anims():
    """Halina's own way of moving, as far as they have learned it."""
    names = {"idle": "idle", "run": "run", "guard": "guard", "guard_hit": "guard_hit", "hit": "hit", "knockdown": "knockdown", "getup": "getup",
             "death": "death", "victory": "cheer", "atk2": "attack", "atk1": "attack2"}
    out = []
    for a in halina_anims():
        if a.name in names:
            a.name = names[a.name]
            out.append(a)
    return out
