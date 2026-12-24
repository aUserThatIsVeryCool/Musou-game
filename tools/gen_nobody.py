"""No. 307, "the Nobody": one of the thousand soldiers of the Directorate, on the other side now. His body (the greatcoat
with its badge torn off, the gas mask with one lens knocked out) and how he stands. His moves: moves_nobody.py."""
import math

import numpy as np

from fighter_parts import DIGITS, lunge, stencil
from gen_characters import (Body, armband, buckle, canteen, chin_strap, frame, kerchief, make_skeleton, mask_case, merge, outfit, pouch, rifle,
                            shoulder_boards, soldier_helmet, torso_strap, trooper)
from gen_recruits import HAND_PT, stick_grenade
from gen_roster import HIDE
from glb import Anim, normalize, rot_x, rot_z, v3

S = 1.0
MUZZLE_PT = (-0.245, 0.912, 0.815)          # the rifle's muzzle, from the hand on the wrist of the stock
FACE = {"head/head-oval": 0.4, "nose/nose-scale-horiz-decr": 0.2}


def threads(b, joint, at, n, ln, color, seed=1):
    """Loose threads where a badge was torn off: at(k) -> (point, frame)."""
    g = np.random.default_rng(seed)
    for k in range(n):
        p, R = at(k)
        a = g.uniform(0, 2 * math.pi)
        d = R[:, 0] * math.cos(a) + R[:, 1] * math.sin(a)
        b.seg(p, p + d * ln * g.uniform(0.6, 1.3) + R[:, 2] * 0.0025, 0.0022, 0.0012, color, joint, out=tuple(R[:, 2]), bevel=0.0)


def build_nobody():
    sk = make_skeleton(scale=S, extra=[("weapon_L", "hand_L", HAND_PT), ("muzzle", "weapon", MUZZLE_PT)])
    sk.static.add("muzzle")
    b = Body(sk, scale=S, hi=True)
    O = outfit("nobody")  # his garments' colours are outfit slots (glb.OUTFITS)
    U, UD, T, RED, RD = O("uniform"), O("uniform_dark"), O("trousers"), O("red"), O("red_dark")
    b.human(muscle=0.42, weight=-0.25, ideal=0.4, age=0.0, face=FACE, loose=1.18, folds=("heavy", "uniform"))
    b.torso(U, U, UD)
    b.limbs(U, U, "black", T, T, "black", boot_top=0.40, cuff=U, worn=True)
    b.belt(1.0, 1.055, 0.016, "black")
    b.coat(U, length=0.60, flare=0.090, folds=9, depth=0.036, lining=UD, hem=UD, opening=0.13, back=0.035, pleat=0.16, seed=7, ragged=0.034)
    b.collar(UD, h=0.052, gap=0.012, front=0.10, under=True)
    # greatcoat: two rows of buttons, one missing
    for sx in (1, -1):
        for i, (y, j) in enumerate(((1.10, "spine"), (1.18, "spine"), (1.26, "chest"), (1.34, "chest"))):
            if sx > 0 and i == 2:
                p, R = b.on(sx * 0.056, y, 1, 0.003)
                threads(b, j, lambda k, p=p, R=R: (p, R), 4, 0.012, "grey_light", seed=3)
                continue
            b.button(sx * 0.056, y, "steel", j, 0.0085, inflate=0.002)
    shoulder_boards(b, UD, pip=None)
    buckle(b, 1.028, "steel", "spine", 0.022)
    # a rebel's red cloth instead of the regime's armband; where the badge sat, a darker patch and torn thread
    kerchief(b, RED, RD, top=1.548, thick=0.040, spread=0.052, dip=0.030, gap=0.014, seed=15, size=1.2)
    armband(b, RED)
    c, d, x, z, rx, rz = b.limb_sec("L", "upperarm", 0.43)
    p = c + x * (rx + 0.008)
    b.ball(p, (0.012, 0.016, 0.014), RED, "upperarm_L", rings=4, segs=10)
    for k, (dz, ln) in enumerate(((-0.008, 0.075), (0.012, 0.055))):
        q = p + v3(0, 0, dz)
        b.strap([q, q + d * ln * 0.5 + x * 0.008, q + d * ln + x * 0.004], 0.022, 0.004, RD, "upperarm_L", outs=[tuple(x)], widths=[0.016, 0.022, 0.018])
    pch = [(-0.128, 1.335), (-0.062, 1.335), (-0.062, 1.395), (-0.128, 1.395)]
    b.applique(pch, UD, "chest", inflate=0.0015, thick=0.0012)
    g = np.random.default_rng(6)
    rim = [(-0.128 + 0.066 * u, 1.335 + 0.060 * v) for u, v in [(t, 0) for t in np.linspace(0, 1, 7)] + [(t, 1) for t in np.linspace(0, 1, 7)]
           + [(0, t) for t in np.linspace(0.1, 0.9, 5)] + [(1, t) for t in np.linspace(0.1, 0.9, 5)]]
    threads(b, "chest", lambda k: b.on(*rim[k % len(rim)], 1, 0.0032), 44, 0.010, "grey_light", seed=9)
    # his number, stencilled on the coat over the heart
    stencil(b, "307", 0.104, 1.345, 0.036, "soldier_mark", "chest", inflate=0.0016, wid=0.62)
    # straps, ammunition pouches, mask case, canteen, spade, two stick grenades, a bundle of letters
    torso_strap(b, 0.108, 1.46, -0.146, 1.05, 0.036, "black", inflate=0.012, thick=0.006)
    for x, w in ((0.105, 0.072), (-0.105, 0.072)):
        pouch(b, x, 1.0, "black", "spine", 0.022, w=w, h=0.06, d=0.038)
    mask_case(b, (-0.200, 0.89, -0.09), "hips", "army", r=0.042, h=0.19)
    canteen(b, (0.195, 0.89, -0.100), "hips", cover="army")
    for k, dx in enumerate((0.150, 0.186)):
        q = b.ts.point(math.radians(38 - 22 * k), 1.055, 0.030)
        stick_grenade(b, q + v3(0, 0.055, 0) , (0.02 + 0.06 * k, -1, 0.10), "hips")
    p, R = b.on(-0.045, 1.255, 1, 0.020)      # the letters he would not burn, tied and stuck behind the strap
    F = R @ rot_z(0.30)
    for k in range(4):
        b.rbox(p + F @ v3(0.003 * (k % 2), 0.004 * k, 0.0045 * k), (0.098, 0.066, 0.0036), ("cream", "paint_cream", "cream", "paint_cream")[k], "chest", bevel=0.0008,
               rot=F @ rot_z(0.05 * ((k * 7) % 3 - 1)))
    b.rbox(p + F @ v3(-0.018, 0.006, 0.0162), (0.0045, 0.075, 0.0030), "rope", "chest", bevel=0.0008, rot=F)       # a string round them
    b.rbox(p + F @ v3(0.034, 0.026, 0.0158), (0.015, 0.018, 0.0016), "olive_dark", "chest", bevel=0.0, rot=F)         # stamp and address
    for k, w in enumerate((0.036, 0.030, 0.022)):
        b.rbox(p + F @ v3(0.016 - (0.036 - w) / 2, 0.006 - 0.0095 * k, 0.0156), (w, 0.0018, 0.0010), "charcoal", "chest", bevel=0.0, rot=F)
    # head: the gas mask with one eyepiece knocked out and a living eye behind it
    b.neck_head(O("hood_dark"), face=False, ears=False, segs=10, top=1.772, neck_r=1.12)
    n0 = len(b.g.chunks["cloth"])
    b.face_piece("rubber_mask")
    mask = b.g.chunks["cloth"][n0]
    eyes = {}
    for sx in (1, -1):
        p, n = b.mask_point(sx * 0.034, 1.698)
        n = normalize(n * 0.6 + v3(sx * 0.16, 0.0, 1.0) * 0.4)
        eyes[sx] = (p - n * 0.004, n)
    BR = 1                                     # the broken one: his left
    o, n = eyes[BR]
    piv = v3(0, sk.gpos["head"][1], 0)
    fig = lambda q: (piv / S + (v3(q) - piv / S) * b.head_k) * S      # where a point on the head ends up
    of = fig(o)

    def hole(ch, r, deep=1.0):
        P = np.asarray(ch["pos"], float).reshape(-1, 3, 3)
        q = P.mean(1) - of
        along = q @ n
        rad = np.linalg.norm(q - along[:, None] * n, axis=1)
        keep = np.repeat(~((rad < r * b.head_k * S) & (np.abs(along) < deep)), 3)
        for k in list(ch):
            v = ch[k]
            if isinstance(v, np.ndarray) and len(v) == len(keep):
                ch[k] = v[keep]
        ch["shapes"] = {k: tuple(a[keep] for a in v) for k, v in (ch.get("shapes") or {}).items()}
    # finer triangles round the opening would be nicer; the rim covers the ragged edge
    hole(mask, 0.0262, 0.05)
    hole(b.g.chunks["cloth"][n0 - 1], 0.034, 0.08)
    # the part of his face that shows
    clothed = b._clothed
    b._clothed = lambda P: clothed(P) | (np.linalg.norm((P - of / S) - ((P - of / S) @ n)[:, None] * n, axis=1) > 0.0235 * b.head_k)
    b.face(dict(skin=(224, 176, 148), brows=(96, 66, 42), hair=(96, 66, 42), iris=(92, 138, 178), lines=0.10, tired=0.75, dirt=0.55, brow_w=1.0, blush=0.4, lash=0.9, seed=307),
           mood={"browDown": 0.18, "browInnerUp": 0.35}, lash=0.9, top=1.79)
    b._clothed = clothed
    for ch in b.g.chunks["face"]:              # a little back from the rubber
        ch["pos"] = (np.asarray(ch["pos"], float) - n * 0.0035 * S).astype(np.float32)
    # the tube of the eyepiece: open, jagged glass left round its edge
    b.revolve(o, n, [(0.0262, -0.012), (0.0272, 0.000), (0.0275, 0.004), (0.0275, 0.011), (0.0250, 0.0135), (0.0225, 0.0115), (0.0222, 0.000), (0.0228, -0.016), (0.0262, -0.012)],
              "steel_dark", "head", "metal", segs=26)
    F = frame(n, (0, 1, 0))
    for a, w, ln in ((214, 30, 0.0080), (246, 30, 0.0050), (322, 34, 0.0095), (352, 26, 0.0045), (128, 26, 0.0055)):
        q0, q1, qm = math.radians(a - w / 2), math.radians(a + w / 2), math.radians(a + 4)
        A = o + F @ v3(math.cos(q0) * 0.0226, math.sin(q0) * 0.0226, 0.0105)
        B_ = o + F @ v3(math.cos(q1) * 0.0226, math.sin(q1) * 0.0226, 0.0105)
        C_ = o + F @ v3(math.cos(qm) * (0.0226 - ln), math.sin(qm) * (0.0226 - ln), 0.0112)
        up = F[:, 2] * 0.0012
        b.loft([[A - up, B_ - up, C_ - up], [A + up, B_ + up, C_ + up]], "lens_shard", "head", "metal", smooth=False, cap0=True, cap1=True, subdiv=0)
    # the whole one: dark glass, its light gone out
    o2, n2 = eyes[-BR]
    b.revolve(o2, n2, [(0.0265, 0.0), (0.0275, 0.004), (0.0275, 0.011), (0.025, 0.0135), (0.0225, 0.0115)], "steel_dark", "head", "metal", segs=22)
    b.revolve(o2, n2, [(0.0225, 0.0105), (0.016, 0.0135), (0.008, 0.0148), (0.0, 0.0152)], "lens_dark", "head", "metal", segs=22)
    for sx in (1, -1):
        for y0, y1, a0 in ((1.728, 1.742, 76), (1.664, 1.700, 92)):
            pts = [b.hs.point(math.radians(90 - sx * a), y0 + (y1 - y0) * t, 0.0045) for a, t in ((a0, 0.0), (a0 + 23, 0.35), (145, 0.75), (178, 1.0))]
            b.strap(pts, 0.013, 0.003, "black", "head", outs=[normalize(v3(q[0], 0, q[2] + 0.01)) for q in pts[1:]])
    p, n = b.mask_point(0.0, 1.632)
    ax = normalize(v3(0, -0.36, 1))
    q = p - ax * 0.006
    b.revolve(q, ax, [(0.033, -0.004), (0.036, 0.006), (0.0335, 0.016), (0.030, 0.026)], "rubber_mask", "head", segs=22)
    c = q + ax * 0.024
    b.revolve(c, ax, [(0.025, 0.0), (0.0345, 0.003), (0.0355, 0.006), (0.0355, 0.018), (0.033, 0.021), (0.0355, 0.024), (0.0355, 0.036), (0.033, 0.039), (0.0355, 0.042),
                      (0.0355, 0.050), (0.031, 0.056), (0.012, 0.0565), (0.0, 0.0565)], "filter", "head", "metal", segs=22,
              colors=["steel_dark", "filter", "filter", "steel_dark", "steel_dark", "filter", "steel_dark", "steel_dark", "filter", "steel_dark", "black", "black"])
    # helmet: the badge scratched off, a red stripe painted over it by hand
    soldier_helmet(b, color="steel_dark", decal=None)
    R = rot_x(math.radians(-7))
    base = v3(0, 1.742, -0.008)
    prof = [(0.1185, 0.012), (0.1165, 0.036), (0.109, 0.066), (0.090, 0.090), (0.060, 0.106), (0.030, 0.1125), (0.0, 0.114)]
    hx, hr = [h for r, h in prof], [r for r, h in prof]

    def on_helmet(az, h, lift=0.0012):
        r = float(np.interp(h, hx, hr))
        a = math.radians(az)
        k = 1.06 if math.cos(a) > 0 else 1.12
        return base + R @ v3((r + lift) * 0.965 * math.sin(a), h + lift * 0.6, (r + lift) * k * math.cos(a))
    rows = []
    g = np.random.default_rng(12)
    hs = list(np.linspace(0.062, 0.108, 8))
    for i, h in enumerate(hs):                    # over the crown from front to back, slightly crooked, ragged edges
        r = float(np.interp(h, hx, hr))
        w = 0.0150
        rows.append([base + R @ v3((x + 0.0016 * g.uniform(-1, 1)) , float(h) + 0.0016, math.sqrt(max((r + 0.002) ** 2 - x ** 2 / 0.93, 1e-6)) * 1.06) for x in np.linspace(-w, w, 5)])
    top = [base + R @ v3(x, 0.1158 - 0.0004 * abs(x) / 0.01, 0.018) for x in np.linspace(-0.0150, 0.0150, 5)]
    rows.append(top)
    b.sk  # (weights: the head alone)
    W = np.zeros((len(rows), 5, len(sk.names)))
    W[..., sk.idx("head")] = 1
    RR = np.array(rows)
    RR = (RR - piv / S) * b.head_k + piv / S
    b.grid(RR, RED, thick=0.0008, W=W, out=(0, 1.74, -0.02), inner=False)
    # his number, stencilled on the front
    H_, W1 = 0.030, 0.0185
    for i, ch in enumerate("307"):
        for line in DIGITS[ch]:
            for (ax_, ay), (bx, by) in zip(line[:-1], line[1:]):
                q = [on_helmet(-math.degrees(((i - 1) * 0.0245 + (0.5 - px) * -W1) / 0.121) * -1.0, 0.018 + py * H_, 0.0016) for px, py in ((ax_, ay), (bx, by))]
                dd = normalize(q[1] - q[0]) * 0.0014
                b.seg(q[0] - dd, q[1] + dd, 0.0050, 0.0012, "soldier_mark", "head", out=tuple(normalize((q[0] + q[1]) / 2 - base)), bevel=0.0)
    # scratches where the regime's badge was
    for k in range(18):
        az, h = g.uniform(-60, -38), g.uniform(0.022, 0.058)
        a = g.uniform(0.3, 1.2) if g.random() < 0.7 else g.uniform(-1.0, -0.4)
        L = g.uniform(0.010, 0.026)
        p0, p1 = on_helmet(az - math.degrees(L * math.cos(a) / 0.12) / 2, h - L * math.sin(a) / 2), on_helmet(az + math.degrees(L * math.cos(a) / 0.12) / 2, h + L * math.sin(a) / 2)
        b.seg(p0, p1, 0.0014, 0.0008, "steel_edge", "head", out=tuple(normalize((p0 + p1) / 2 - base)), mat="metal", bevel=0.0)
    chin_strap(b, 1.735, "black", r=0.108)
    rifle(b, cloth=RED)
    # the grenade in his left hand, shown only while he throws one ("scale:weapon_L")
    o = b.P("weapon_L") / b.s
    stick_grenade(b, o + v3(0, 0, -0.10), (0, 0, 1), "weapon_L")
    return sk, b.g


def build_red_cloth():
    """What soldiers put on who come over to him (Helper "mutineer"): a red cloth round the neck and one round the arm,
    on the soldiers' own skeleton, so that it can be laid over any of their models."""
    sk = make_skeleton()
    b = Body(sk)
    b.human(muscle=0.45, weight=0.1, loose=1.15, folds=("uniform", "uniform"))
    trooper(b)
    g = b.g
    had, chunks = {m: len(d["pos"]) for m, d in g.mats.items()}, {m: len(c) for m, c in g.chunks.items()}
    kerchief(b, "red", "red_dark", top=1.560, thick=0.046, spread=0.064, dip=0.036, gap=0.022, seed=15, size=1.5)
    for side in "LR":
        c, d, x, z, rx, rz = b.limb_sec(side, "upperarm", 0.42)
        b.lathe(c - d * 0.045, d, [(rx + 0.014, 0.0), (rx + 0.020, 0.006), (rx + 0.019, 0.084), (rx + 0.013, 0.092)], "red", f"upperarm_{side}", sides=14, caps=False)
    for m, d in g.mats.items():          # the soldier underneath goes again
        for k in d:
            del d[k][:had.get(m, 0)]
    for m in list(g.chunks):
        del g.chunks[m][:chunks.get(m, 0)]
    for m in [m for m, d in g.mats.items() if not d["pos"]]:
        del g.mats[m]
    if hasattr(g, "host"):
        del g.host
    return sk, g


def red_cloth_anims():
    return [Anim("idle", 1.0, {}, loop=True)]


STANCE = merge(lunge(20, 24, 12, 24, turn=-14, spread=7), {  # the stance of every rifleman of the Directorate
    "root": (0, -0.05, 0), "hips": (0, -14, 0), "spine": (7, -4, 0), "chest": (0, -6, 0), "neck": (0, 10, 0), "head": (0, 13, 0),
    "upperarm_R": (-12, 0, -14), "forearm_R": (-62, 0, 0), "hand_R": (0, 0, 0), "weapon@aim": (18, -24, 0),
    "upperarm_L": (-20, 0, 24), "forearm_L": (-62, 0, 0), "hand_L": (0, 0, 0),
    "ikL": (1, 0.42, 0), "scale:weapon_L": (HIDE, 0, 0)})        # the left hand on the fore-end, no grenade in it


def nobody_anims():
    import moves_nobody
    return moves_nobody.moves()
