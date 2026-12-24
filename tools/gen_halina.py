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


HALINA_STANCE = merge(sh(-0.03, -0.31, 0.34, yaw=8, pitch=2, turn=-16), {     # on guard: the shield between her and them, the baton cocked behind it
    "root": (0, -0.085, 0), "hips": (0, -16, 0), "spine": (6, -4, 0), "chest": (0, -4, 0), "neck": (0, 8, 0), "head": (-2, 14, 0),
    "thigh_L": (-34, 8, 14), "shin_L": (42, 0, 0), "foot_L": (-8, -8, 0), "thigh_R": (16, -16, -14), "shin_R": (30, 0, 0), "foot_R": (-46, 16, 0),
    "upperarm_R": (14, 0, -34), "forearm_R": (-128, 0, 0), "hand_R": (0, 0, 0), "weapon@aim": (-8, -100, 0),
    "upperarm_L": (-30, 0, 24), "forearm_L": (-60, 0, 0), "hand_L": (0, 0, 0), "scale:shield_L": (1, 0, 0), "scale:weapon": (1, 0, 0)})


def halina_anims():
    import moves_halina
    return moves_halina.moves()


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
