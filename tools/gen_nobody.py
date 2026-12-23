"""No. 307, "the Nobody": one of the thousand soldiers of the Directorate, on the other side now. His body (the greatcoat
with its badge torn off, the gas mask with one lens knocked out), and all his moves with the rifle and its bayonet."""
import math

import numpy as np

from fighter_parts import DIGITS, grounded, lunge, scaled_roots, service_rifle, stencil, stride_keys, torso
from gen_characters import (LEGS_NEUTRAL, LEGS_SQUAT, Body, armband, breathe_overlay, buckle, canteen, chin_strap, frame, kerchief, make_skeleton, mask_case,
                            merge, outfit, pouch, run_overlay, shoulder_boards, soldier_helmet, sweep_arm, torso_strap, trooper)
from gen_recruits import HAND_PT, stick_grenade
from gen_roster import HIDE, fix_getup2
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
    service_rifle(b, cloth=RED)
    # the grenade in his left hand, shown only while he throws one ("scale:weapon_L")
    o = b.P("weapon_L") / b.s
    stick_grenade(b, o + v3(0, 0, -0.10), (0, 0, 1), "weapon_L")
    return sk, b.g




# ---------------------------------------------------------------------------
# His moves
# ---------------------------------------------------------------------------

GRIP = 0.42                                 # where the left hand holds the fore-end
BUTT = -0.30                                # and where it holds the rifle to swing it like a club
ON, OFF = {"ikL": (1, GRIP, 0)}, {"ikL": (0, GRIP, 0)}
LAST = {"scale:weapon_L": (HIDE, 0, 0)}     # no grenade in his hand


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


def at(yaw, pitch, roll=0.0, turn=0.0):
    """Where the rifle points (degrees: yaw to his left, pitch down) with the hips turned by `turn`."""
    return {"weapon@aim": (yaw - turn, pitch, roll)}


def thrust(turn=-34, pitch=2, reach=1.0, drop=0.0, z=0.24, yaw=0.0, front=70, lean=20):
    """The bayonet driven out at arm's length."""
    return merge(lunge(front, front + 6, 34, 26, turn=turn), torso(turn, lean, -14, (0, -0.2 - drop, z)), at(yaw, pitch, 0, turn), ON, {
        "upperarm_R": (-14 - 24 * reach, 0, -16), "forearm_R": (-76 + 26 * reach, 0, 0), "hand_R": (0, 0, 0)})


def drawn(turn=-46, pitch=3, z=0.0, yaw=0.0, front=34, lean=8):
    """The rifle drawn back to the hip, the point still on the enemy."""
    return merge(lunge(front, front + 10, 14, 32, turn=turn), torso(turn, lean, -16, (0, -0.1, z)), at(yaw, pitch, 0, turn), ON, {
        "upperarm_R": (38, 0, -18), "forearm_R": (-92, 0, 0), "hand_R": (0, 0, 0)})


SHOULDERED = {  # taking aim, the butt in the shoulder
    "upperarm_R": (-34, 0, -58), "forearm_R": (-102, 0, 0), "hand_R": (0, 0, 0), "ikL": (1, 0.38, 0)}

STANCE = merge(lunge(20, 24, 12, 24, turn=-14, spread=7), LAST, ON, {  # the stance of every rifleman of the Directorate
    "root": (0, -0.05, 0), "hips": (0, -14, 0), "spine": (7, -4, 0), "chest": (0, -6, 0), "neck": (0, 10, 0), "head": (0, 13, 0),
    "upperarm_R": (-12, 0, -14), "forearm_R": (-62, 0, 0), "hand_R": (0, 0, 0), "weapon@aim": (18, -24, 0),
    "upperarm_L": (-20, 0, 24), "forearm_L": (-62, 0, 0), "hand_L": (0, 0, 0)})


def nobody_anims():
    A = []
    S_ = STANCE

    a = Anim("idle", 2.2, S_, loop=True)
    a.overlay(breathe_overlay(2.2, amt=2))
    A.append(a)

    ro = run_overlay(0.54, amp=60, knee=108, bob=0.055, arm=0, twist=7, lean=5, duty=0.23, speed=7.2)
    a = Anim("run", 0.54, merge(S_, LEGS_NEUTRAL, {
        "root": (0, -0.04, 0), "hips": (0, 0, 0), "spine": (18, 0, 0), "chest": (3, 0, 0), "neck": (0, 0, 0), "head": (-15, 0, 0),
        "upperarm_R": (8, 0, -14), "forearm_R": (-78, 0, 0), "weapon@aim": (38, -20, 0)}), loop=True)
    a.overlay(ro)
    a.overlay(lambda bone, t: (0, 4 * math.sin(4 * math.pi * t / 0.54), 0) if bone == "weapon@aim" else None)
    A.append(a)

    # hidden: exactly like the others, only that his head hangs a little; and the slow march nobody looks at
    a = Anim("hide", 2.6, merge(S_, {"head": (9, 13, 0), "spine": (5, -4, 0), "root": (0, -0.04, 0)}), loop=True)
    a.overlay(breathe_overlay(2.6, amt=1.5))
    A.append(a)
    a = Anim("march", 0.96, merge(S_, LEGS_NEUTRAL, {
        "root": (0, -0.03, 0), "hips": (0, 0, 0), "spine": (6, 0, 0), "chest": (0, 0, 0), "neck": (0, 0, 0), "head": (6, 0, 0),
        "upperarm_R": (-8, 0, -14), "forearm_R": (-66, 0, 0), "weapon@aim": (30, -26, 0)}), loop=True)
    a.overlay(run_overlay(0.96, amp=30, knee=44, bob=0.018, arm=0, twist=4, lean=0, gait="walk", duty=0.60, speed=2.4))
    A.append(a)

    # --- light combo: straight lines, over quickly ---------------------------------------------------------
    a = Anim("atk1", 0.50, S_)  # a thrust
    a.key(0.09, drawn(), "out")
    a.key(0.17, thrust(), "snap")
    a.key(0.25, thrust(reach=0.94), "smooth")
    a.key(0.50, S_)
    a.hit(0.16)
    A.append(a)

    a = Anim("atk2", 0.52, S_)  # the point comes round: a slash from right to left
    a.key(0.10, merge(lunge(40, 48, 20, 34, turn=-40), torso(-40, 8, -30, (0, -0.12, 0.0)), at(-96, -6, 40, -40), ON, {
        "upperarm_R": (14, 0, -36), "forearm_R": (-72, 0, 0)}), "out")
    a.key(0.20, merge(lunge(58, 64, 28, 28, turn=22), torso(22, 14, 30, (0, -0.17, 0.12)), at(66, 4, 60, 22), ON, {
        "upperarm_R": (-58, 40, -20), "forearm_R": (-40, 0, 0)}), "snap")
    a.key(0.29, merge(torso(28, 12, 32, (0, -0.16, 0.12)), at(86, 6, 60, 28)), "out")
    a.key(0.52, S_)
    a.hit(0.18)
    A.append(a)

    a = Anim("atk3", 0.54, S_)  # the butt: rolled over the point and into the jaw
    a.key(0.10, merge(lunge(36, 44, 18, 32, turn=28), torso(28, 6, 10, (0, -0.11, 0.0)), at(26, -58, 0, 28), ON, {
        "upperarm_R": (22, 0, -20), "forearm_R": (-54, 0, 0)}), "out")
    a.key(0.21, merge(lunge(20, 28, 48, 30, turn=34, lead="R"), torso(34, 14, 22, (0, -0.16, 0.16)), at(120, -40, 0, 34), ON, {
        "upperarm_R": (-78, 14, -16), "forearm_R": (-44, 0, 0)}), "snap")
    a.key(0.30, merge(at(134, -34, 0, 34)), "out")
    a.key(0.54, S_)
    a.hit(0.19)
    A.append(a)

    a = Anim("atk4", 0.62, S_)  # back the other way and down: a chop with the bayonet
    a.key(0.13, merge(lunge(30, 38, 20, 30, turn=20), torso(20, -6, 8, (0, -0.05, -0.02)), at(14, -112, 0, 20), ON, {
        "upperarm_R": (-128, 0, -18), "forearm_R": (-56, 0, 0)}), "out")
    a.key(0.25, merge(lunge(72, 80, 34, 26, turn=-22), torso(-22, 32, -10, (0, -0.24, 0.20)), at(-6, 34, 0, -22), ON, {
        "upperarm_R": (-46, 0, -14), "forearm_R": (-24, 0, 0)}), "snap")
    a.key(0.36, {"root": (0, -0.24, 0.20)}, "smooth")
    a.key(0.62, S_)
    a.hit(0.24)
    A.append(a)

    a = Anim("atk5", 0.80, S_)  # low, then high
    a.key(0.08, drawn(front=50, pitch=16, lean=16), "out")
    a.key(0.16, thrust(pitch=18, reach=0.9, drop=0.10, z=0.18, front=84, lean=28), "snap")
    a.key(0.30, drawn(pitch=-6, z=0.10), "out")
    a.key(0.40, thrust(pitch=-8, reach=1.1, z=0.36, front=76, lean=18), "snap")
    a.key(0.52, {"root": (0, -0.22, 0.35)}, "smooth")
    a.key(0.80, S_)
    a.hit(0.15, 0.39)
    A.append(a)

    a = Anim("atk6", 0.92, S_)  # the rifle held by the butt and swung all the way round, once and a half
    a.chain = (0.012, 1.0)
    club = merge(sweep_arm(-6, lift=-80, bend=-12), {"weapon@aim": (-86, 4, -90), "ikL": (1, BUTT, 0)})
    a.key(0.11, merge(lunge(40, 50, 22, 36, turn=30), torso(30, 8, 26, (0, -0.14, 0)), {
        "upperarm_R": (-52, 70, -30), "forearm_R": (-96, 0, 0), "weapon@aim": (98, 2, -90), "ikL": (0, 0.0, 0)}), "out")
    a.key(0.20, merge(lunge(46, 56, 24, 38), torso(-60, 8, 0, (0, -0.16, 0.02), look=-60), club), "lin")
    a.key(0.58, merge(lunge(46, 56, 24, 38), torso(-60 - 540, 8, 0, (0, -0.16, 0.14), look=-600), club), "lin")
    a.key(0.68, merge(sweep_arm(-26, lift=-72, bend=-16), {"hips": (0, -632, 0), "weapon@aim": (-108, 8, -90)}), "out")
    a.key(0.92, merge(S_, {"hips": (0, -734, 0)}))
    a.hit(0.24, 0.38, 0.52)
    A.append(a)

    # Last Round: a thrust to the hilt - and a shot to get the blade out again
    a = Anim("atk7", 1.16, S_)
    a.key(0.10, drawn(turn=-54, lean=4), "out")
    a.key(0.20, thrust(reach=1.15, z=0.40, front=84, lean=24), "snap")
    stuck = merge(thrust(reach=0.62, z=0.42, front=72, lean=18, pitch=-6), {"forearm_R": (-58, 0, 0)})
    a.key(0.42, stuck, "smooth")
    a.key(0.52, merge(stuck, {"spine": (16, -6, 0)}), "smooth")
    a.key(0.56, merge(thrust(reach=0.10, z=0.22, front=56, lean=2, pitch=-20), {"head": (-12, 24, 0)}), "snap")       # the kick
    a.key(0.72, merge(drawn(z=0.12, pitch=-14), {}), "out")
    a.key(1.16, S_)
    a.hit(0.19, 0.53)
    A.append(a)

    # --- charge attacks -----------------------------------------------------------------------------------
    a = Anim("charge1", 0.86, S_)  # Butt Stroke: from the ground up, under the chin
    a.key(0.15, merge(lunge(62, 86, 20, 62, turn=-30), torso(-30, 30, -10, (0, -0.30, -0.02)), at(4, -34, 0, -30), ON, {
        "upperarm_R": (40, 0, -20), "forearm_R": (-26, 0, 0)}), "out")
    a.key(0.31, merge(lunge(24, 18, 14, 12, turn=16, lead="R"), torso(16, -14, 8, (0, 0.12, 0.16)), at(14, -166, 0, 16), ON, {
        "upperarm_R": (-132, 0, -12), "forearm_R": (-40, 0, 0), "foot_L": (24, 0, 0), "foot_R": (14, 0, 0)}), "snap")
    a.key(0.44, {"root": (0, 0.06, 0.18)}, "smooth")
    a.key(0.56, merge(LEGS_SQUAT, torso(4, 14, 0, (0, -0.16, 0.12)), at(20, -96, 0, 4), {"upperarm_R": (-60, 0, -16), "forearm_R": (-70, 0, 0)}), "in")
    a.key(0.86, S_)
    a.hit(0.29)
    A.append(a)

    # Bayonet Drill: in, out, in, out - high, low, left, right - and one with everything he has
    a = Anim("charge2", 1.46, S_)
    a.key(0.12, drawn(turn=-50, lean=10), "out")
    t, hits = 0.12, []
    for i, (yaw, pitch) in enumerate(((0, 4), (13, -7), (-13, 5), (9, 13), (-9, -8), (2, 2))):
        a.key(t + 0.055, thrust(pitch=pitch, yaw=yaw, reach=0.92, z=0.10 + 0.035 * i, front=64, lean=16), "snap")
        hits.append(round(t + 0.05, 3))
        a.key(t + 0.135, merge(drawn(turn=-44, pitch=pitch * 0.4, yaw=yaw * 0.4, z=0.07 + 0.035 * i, front=48, lean=12), {
            "upperarm_R": (18, 0, -18), "forearm_R": (-86, 0, 0)}), "out")
        t += 0.135
    a.key(t + 0.07, drawn(turn=-58, lean=2, z=0.16), "out")
    a.key(t + 0.16, thrust(turn=-30, reach=1.25, z=0.62, front=88, lean=26, drop=0.05), "snap")
    a.key(t + 0.30, {"root": (0, -0.26, 0.60)}, "smooth")
    a.key(1.46, S_)
    a.hit(*hits, round(t + 0.155, 3))
    A.append(a)

    # Stick Grenade: out of the belt, the cord with the teeth he does not have in that mask - with the thumb, then - and over
    a = Anim("charge3", 1.12, S_)
    trail = {"upperarm_R": (14, 0, -16), "forearm_R": (-34, 0, 0), "weapon@aim": (-8, -30, 0)}      # the rifle in his right hand alone
    belt = {"upperarm_L": (14, -10, 14), "forearm_L": (-66, 0, 0), "openL": (0.4, 0, 0)}
    a.key(0.12, merge(trail, belt, OFF, LAST, {"head": (12, -6, 0)}), "out")
    a.key(0.121, {"scale:weapon_L": (1, 0, 0), "weaponL@aim": (0, -70, 0), "openL": (0, 0, 0)}, "lin")
    a.key(0.24, merge(trail, {"upperarm_L": (-44, -24, 14), "forearm_L": (-98, 0, 0), "weaponL@aim": (-20, -80, 0), "head": (10, -4, 0)}), "smooth")   # the cord
    a.key(0.34, merge(lunge(30, 36, 26, 44, turn=36), torso(36, -10, 20, (0, -0.12, -0.10)), trail, {
        "upperarm_L": (-150, 34, 44), "forearm_L": (-92, 0, 0), "weaponL@aim": (170, -34, 0)}), "out")
    over = merge(lunge(66, 70, 34, 30, turn=-26, lead="R"), torso(-26, 24, -12, (0, -0.18, 0.16)), {
        "upperarm_L": (-104, -10, 12), "forearm_L": (-12, 0, 0), "weaponL@aim": (20, 20, 0), "upperarm_R": (34, 0, -26), "forearm_R": (-40, 0, 0), "weapon@aim": (0, -10, 0)})
    a.key(0.50, over, "snap")
    a.key(0.501, merge(LAST, {"openL": (1, 0, 0)}), "lin")
    a.key(0.62, {"upperarm_L": (-46, -24, 8), "forearm_L": (-20, 0, 0)}, "out")
    a.key(0.80, merge(over, {"upperarm_L": (-24, 0, 20), "forearm_L": (-60, 0, 0), "openL": (0.4, 0, 0)}), "smooth")
    a.key(1.12, merge(S_, {"openL": (0, 0, 0)}))
    a.hit(0.49)
    A.append(a)

    # Trench Sweep: four turns with the rifle held by the butt, low to high, and a chop to stop
    a = Anim("charge4", 1.44, S_)
    a.chain = (0.012, 1.0)
    a.key(0.13, merge(lunge(44, 56, 24, 40, turn=36), torso(36, 12, 26, (0, -0.20, 0)), {
        "upperarm_R": (-48, 74, -30), "forearm_R": (-98, 0, 0), "weapon@aim": (98, 10, -90), "ikL": (0, 0.0, 0)}), "out")
    low = merge(lunge(50, 64, 24, 44), torso(-50, 16, 0, (0, -0.26, 0.02), look=-50), sweep_arm(-6, lift=-52, bend=-10), {"weapon@aim": (-88, 24, -90), "ikL": (1, BUTT, 0)})
    high = merge(lunge(42, 50, 24, 36), torso(-50 - 4 * 360, 4, 0, (0, -0.14, 0.12), look=-50 - 4 * 360), sweep_arm(-6, lift=-86, bend=-10), {"weapon@aim": (-88, 0, -90)})
    a.key(0.22, low, "lin")
    a.key(0.94, high, "lin")
    a.key(1.04, merge(lunge(30, 38, 20, 30), torso(-1440 - 8, -8, 0, (0, -0.04, 0.12), look=-1440), at(8, -118, 0, 0), {
        "upperarm_R": (-136, 0, -18), "forearm_R": (-50, 0, 0), "ikL": (1, 0.0, 0)}), "out")
    a.key(1.14, merge(lunge(76, 86, 34, 28, turn=-14), torso(-1440 - 14, 36, 0, (0, -0.30, 0.30), look=-1440), at(0, 38, 0, 0), {
        "upperarm_R": (-48, 0, -14), "forearm_R": (-20, 0, 0), "ikL": (1, GRIP, 0)}), "snap")
    a.key(1.26, {"root": (0, -0.30, 0.29)}, "smooth")
    a.key(1.44, merge(S_, {"hips": (0, -1440 - 14, 0)}))
    a.hit(0.28, 0.46, 0.64, 0.82, 1.13)
    A.append(a)

    # Five Rounds: on one knee's height, shot, bolt, shot, bolt ...
    a = Anim("charge5", 1.62, S_)
    aim = merge(lunge(38, 48, 26, 40, turn=-34), torso(-34, 6, -14, (0, -0.16, 0.02)), SHOULDERED, at(0, 0, 0, -34), {"head": (2, 32, -10), "neck": (4, 18, 0)})
    a.key(0.20, aim, "out")
    hits = [round(0.30 + 0.24 * i, 3) for i in range(5)]
    for i, h in enumerate(hits):
        a.key(h - 0.02, aim, "smooth")
        a.key(h + 0.03, merge(aim, torso(-34, -2, -18, (0, -0.15, -0.05)), at(-2, -11, 0, -34), {"forearm_R": (-112, 0, 0), "head": (-2, 34, -6)}), "snap")
        if i < 4:
            a.key(h + 0.10, merge(aim, at(-8, -4, -34, -34), {"upperarm_R": (-26, 0, -50), "forearm_R": (-116, 0, 0)}), "out")      # the bolt back
            a.key(h + 0.16, merge(aim, at(-3, 1, -20, -34), {"upperarm_R": (-32, 0, -54)}), "smooth")                          # and home
    a.key(1.38, merge(aim, {"spine": (4, -6, 0)}), "smooth")
    a.key(1.62, S_)
    a.hit(*hits)
    A.append(a)

    # Over the Top: out of the trench and across no man's land behind the point of the bayonet
    a = Anim("charge6", 1.10, S_)
    level = merge(torso(-30, 26, -8), at(0, 3, 0, -30), ON, {"upperarm_R": (-26, 0, -16), "forearm_R": (-64, 0, 0), "hand_R": (0, 0, 0)})
    a.key(0.12, merge(LEGS_SQUAT, torso(-30, 34, -8, (0, -0.30, -0.06)), at(0, 6, 0, -30), {"upperarm_R": (34, 0, -18), "forearm_R": (-88, 0, 0)}), "out")
    stride_keys(a, 0.20, 0.68, level, cycle=0.36, turn=-30, z=(0.04, 0.20), drop=0.02)
    a.key(0.76, thrust(turn=-32, reach=1.25, z=0.44, front=88, lean=28, drop=0.06), "snap")
    a.key(0.88, {"root": (0, -0.27, 0.42)}, "smooth")
    a.key(1.10, S_)
    a.hit(0.24, 0.75)
    A.append(a)

    # Bundle Charge: six heads wired round one stick. Both hands, a full turn, and down behind whatever is left
    a = Anim("charge7", 1.60, S_)
    a.key(0.14, merge(trail, belt, OFF, LAST, {"head": (12, -6, 0)}), "out")
    a.key(0.141, {"scale:weapon_L": (1.5, 0, 0), "weaponL@aim": (0, -70, 0), "openL": (0, 0, 0)}, "lin")
    a.key(0.34, merge(trail, {"upperarm_L": (-44, -24, 14), "forearm_L": (-98, 0, 0), "weaponL@aim": (-20, -80, 0), "head": (10, -4, 0)}), "smooth")
    a.key(0.52, merge(lunge(40, 48, 26, 40, turn=60), torso(60, 4, 16, (0, -0.18, -0.06)), trail, {
        "upperarm_L": (26, 30, 40), "forearm_L": (-14, 0, 0), "weaponL@aim": (150, 20, 0)}), "out")
    a.key(0.86, merge(lunge(66, 70, 34, 30, turn=-30, lead="R"), torso(-360 - 30, 20, -10, (0, -0.16, 0.20), look=-360), {
        "upperarm_L": (-112, -10, 16), "forearm_L": (-8, 0, 0), "weaponL@aim": (20, 0, 0), "upperarm_R": (34, 0, -26), "forearm_R": (-40, 0, 0), "weapon@aim": (0, -10, 0)}), "lin")
    a.key(0.861, merge(LAST, {"openL": (1, 0, 0)}), "lin")
    duck = merge(LEGS_SQUAT, torso(-360 - 20, 44, 0, (0, -0.44, 0.10), look=-360, nod=30), ON, at(30, -40, 0, 0), {"openL": (0, 0, 0), "upperarm_R": (-60, 0, -20), "forearm_R": (-96, 0, 0)})
    a.key(1.10, duck, "smooth")
    a.key(1.30, duck, "smooth")
    a.key(1.60, merge(S_, {"hips": (0, -374, 0)}))
    a.hit(0.85)
    A.append(a)

    # --- musou: Mutiny - the red rag on the rifle goes up, and up again; then they all take aim ---------------
    a = Anim("musou", 2.70, S_)
    up = merge(lunge(14, 14, 8, 10, spread=9), torso(0, -8, 0, (0, 0.0, 0.0), nod=-14), OFF, {
        "upperarm_R": (-172, 0, -14), "forearm_R": (-6, 0, 0), "weapon@aim": (0, -82, 0),
        "upperarm_L": (-96, 40, 40), "forearm_L": (-26, 0, 0), "openL": (0.8, 0, 0)})
    down = merge(up, {"upperarm_R": (-128, 0, -20), "forearm_R": (-76, 0, 0), "weapon@aim": (0, -74, 0), "root": (0, -0.10, 0), "upperarm_L": (-60, 30, 40), "forearm_L": (-70, 0, 0)})
    a.key(0.16, down, "out")
    for h in (0.28, 0.58, 0.88):
        a.key(h, up, "snap")
        a.key(h + 0.17, down, "smooth")
    volley = merge(aim, {"openL": (0, 0, 0)})
    a.key(1.26, volley, "out")
    for h in (1.40, 1.82):
        a.key(h - 0.01, volley, "smooth")
        a.key(h + 0.04, merge(volley, torso(-34, -2, -18, (0, -0.15, -0.06)), at(-2, -12, 0, -34), {"forearm_R": (-112, 0, 0)}), "snap")
        a.key(h + 0.14, merge(volley, at(-8, -4, -34, -34), {"upperarm_R": (-26, 0, -50), "forearm_R": (-116, 0, 0)}), "out")
        a.key(h + 0.24, volley, "smooth")
    a.key(2.14, drawn(turn=-56, lean=6, z=0.0), "out")
    a.key(2.28, thrust(turn=-30, reach=1.25, z=0.55, front=88, lean=28, drop=0.06), "snap")
    a.key(2.42, {"root": (0, -0.27, 0.53)}, "smooth")
    a.key(2.70, S_)
    a.hit(0.28, 0.58, 0.88, 1.40, 1.82, 2.27)
    A.append(a)

    # --- movement, reactions ---------------------------------------------------------------------------
    a = Anim("dodge", 0.50, S_)  # a roll over the shoulder, the rifle held along the body
    hug = merge(OFF, {"upperarm_R": (-46, 0, -8), "forearm_R": (-118, 0, 0), "weapon@aim": (0, -64, 0), "upperarm_L": (-50, 0, 6), "forearm_L": (-112, 0, 0)})
    curl = {"spine": (50, 0, 0), "chest": (30, 0, 0), "neck": (35, 0, 0), "head": (30, 0, 0)}
    tuck = {"thigh_L": (-105, 0, 10), "shin_L": (125, 0, 0), "foot_L": (-20, 0, 0), "thigh_R": (-95, 0, -10), "shin_R": (130, 0, 0), "foot_R": (-20, 0, 0)}
    a.key(0.07, merge(LEGS_SQUAT, hug, curl, {"root": (0, -0.3, 0.05), "hips": (25, 0, 0)}), "out")
    a.key(0.17, merge(tuck, {"root": (0, -0.42, 0.2), "hips": (110, 0, 0)}), "lin")
    a.key(0.27, {"root": (0, -0.26, 0.32), "hips": (220, 0, 0)}, "lin")
    a.key(0.37, merge(LEGS_SQUAT, {"root": (0, -0.27, 0.36), "hips": (360, 0, 0), "spine": (34, 0, 0), "chest": (10, 0, 0), "neck": (0, 0, 0), "head": (-10, 0, 0)}), "out")
    a.key(0.50, merge(S_, {"hips": (360, -14, 0)}))
    A.append(a)

    # guard: the rifle slantwise before the body, wood and steel towards the blow
    G = merge(S_, lunge(46, 58, 24, 38, turn=-10, spread=13), torso(-10, 14, -4, (0, -0.15, 0)), at(66, -40, 0, -10), {
        "upperarm_R": (-34, 18, -20), "forearm_R": (-84, 0, 0), "ikL": (1, 0.46, 0)})
    a = Anim("guard", 0.6, G, loop=True)
    a.overlay(breathe_overlay(0.6, amt=1.2, bob=0.005))
    A.append(a)
    a = Anim("guard_hit", 0.35, G)
    a.key(0.06, merge(torso(-10, -2, 0, (0, -0.19, -0.15)), at(60, -46, 0, -10), {"upperarm_R": (-20, 18, -24), "forearm_R": (-108, 0, 0)}), "snap")
    a.key(0.16, merge(torso(-10, 8, -2, (0, -0.17, -0.11))), "out")
    a.key(0.35, G, "smooth")
    A.append(a)

    a = Anim("hit", 0.45, S_)
    a.key(0.08, merge(OFF, {"spine": (-18, 8, 0), "chest": (-12, 0, 6), "head": (-25, 0, 0), "root": (0, -0.1, -0.08), "upperarm_L": (10, 0, 40), "upperarm_R": (6, 0, -36)}), "snap")
    a.key(0.2, {"spine": (-10, 6, 0), "chest": (-6, 0, 4), "head": (-12, 0, 0)}, "out")
    a.key(0.45, S_)
    A.append(a)

    a = Anim("knockdown", 0.7, S_)
    a.key(0.17, merge(OFF, {"root": (0, -0.2, -0.24), "hips": (-30, 0, 0), "spine": (-10, 0, 0), "upperarm_L": (-60, 0, 60), "upperarm_R": (-60, 0, -40),
                            "thigh_L": (-40, 0, 10), "thigh_R": (-20, 0, -10), "head": (20, 0, 0)}), "out")
    a.key(0.5, {"root": (0, -0.8, -0.62), "hips": (-88, 0, 0), "spine": (-5, 0, 0), "chest": (0, 0, 0), "neck": (0, 0, 0), "head": (15, 0, 0),
                "upperarm_L": (-20, 0, 70), "forearm_L": (-30, 0, 0), "upperarm_R": (-20, 0, -60), "forearm_R": (-20, 0, 0), "weapon@aim": (-40, 70, 0),
                "thigh_L": (-10, 0, 15), "shin_L": (20, 0, 0), "thigh_R": (-30, 0, -10), "shin_R": (50, 0, 0), "foot_L": (0, 0, 0), "foot_R": (0, 0, 0)}, "in")
    a.key(0.7, {}, "smooth")
    A.append(a)

    a = Anim("getup", 0.9, S_)
    A.append(a)

    a = Anim("death", 2.3, S_)  # down on his knees, one hand on the letters, and over on his side
    a.key(0.22, merge(OFF, {"root": (0, -0.1, -0.12), "spine": (-20, 0, 0), "head": (-26, 0, 0), "upperarm_L": (-20, 0, 34), "upperarm_R": (-36, 0, -28)}), "out")
    knees = {"root": (0, -0.5, -0.06), "hips": (8, 0, 0), "spine": (22, 0, 0), "chest": (6, 0, 0), "neck": (4, 0, 0), "head": (26, 0, 0),
             "thigh_L": (-80, 0, 10), "shin_L": (115, 0, 0), "foot_L": (-30, 0, 0), "thigh_R": (-72, 0, -10), "shin_R": (122, 0, 0), "foot_R": (-30, 0, 0),
             "upperarm_R": (10, 0, -22), "forearm_R": (-16, 0, 0), "weapon@aim": (-26, 76, 0), "upperarm_L": (-34, -44, 8), "forearm_L": (-112, 0, 0), "openL": (0.3, 0, 0)}
    a.key(0.80, knees, "in")
    a.key(1.30, merge(knees, {"root": (0, -0.52, -0.03), "head": (36, 0, 0), "spine": (26, 0, 0)}), "smooth")
    a.key(1.72, merge(knees, {"root": (0, -0.82, 0.46), "hips": (86, 0, 0), "spine": (0, 0, 0), "chest": (0, 0, 0), "neck": (0, 0, 0), "head": (-8, 42, 0),
                              "thigh_L": (0, 0, 10), "shin_L": (10, 0, 0), "thigh_R": (0, 0, -5), "shin_R": (30, 0, 0), "upperarm_R": (-150, 0, -34), "forearm_R": (0, 0, 0),
                              "weapon@aim": (-70, 85, 0), "upperarm_L": (-24, -40, 10), "forearm_L": (-104, 0, 0), "foot_L": (40, 0, 0), "foot_R": (40, 0, 0)}), "in")
    a.key(2.3, {}, "smooth")
    A.append(a)

    # victory: the rifle grounded; he looks at the letters, puts them back, and shoulders arms with the rest
    a = Anim("victory", 3.0, S_, loop=True)
    ease = merge(LEGS_NEUTRAL, OFF, {"root": (0, -0.01, 0), "hips": (0, 0, 0), "spine": (0, 0, 0), "chest": (-2, 0, 0), "neck": (0, 0, 0), "head": (0, 0, 0),
                                     "thigh_L": (-3, 6, 8), "thigh_R": (2, -8, -8), "upperarm_R": (-20, 0, -26), "forearm_R": (-34, 0, 0), "weapon@aim": (-6, -88, 0),
                                     "upperarm_L": (4, 0, 10), "forearm_L": (-14, 0, 0), "openL": (0.5, 0, 0)})
    letters = merge(ease, {"upperarm_L": (-30, -46, 8), "forearm_L": (-112, 0, 0), "head": (20, 4, 0), "neck": (6, 2, 0), "openL": (0.2, 0, 0)})
    wave = merge(ease, {"upperarm_R": (-168, 0, -16), "forearm_R": (-8, 0, 0), "weapon@aim": (0, -84, 0), "head": (-14, 0, 0), "chest": (-8, 0, 0)})
    a.key(0.0, ease)
    a.key(0.45, letters, "smooth")
    a.key(1.20, letters, "smooth")
    a.key(1.60, ease, "smooth")
    a.key(1.95, wave, "smooth")
    a.key(2.45, wave, "smooth")
    a.key(3.0, ease, "smooth")
    a.overlay(breathe_overlay(3.0, amt=2.0))
    A.append(a)

    # sub-weapon throw: overhand with the left, the rifle in his right hand
    a = Anim("throw", 0.9, S_)
    a.key(0.13, merge(trail, belt, OFF), "out")
    a.key(0.30, merge(lunge(30, 36, 22, 40, turn=30), torso(30, -6, 18, (0, -0.1, -0.05)), trail, {"upperarm_L": (-150, 30, 42), "forearm_L": (-106, 0, 0), "openL": (0.2, 0, 0)}), "out")
    a.key(0.44, merge(lunge(58, 62, 30, 28, turn=-24, lead="R"), torso(-24, 20, -10, (0, -0.15, 0.10)), {
        "upperarm_L": (-112, -10, 12), "forearm_L": (-14, 0, 0), "openL": (1, 0, 0), "upperarm_R": (30, 0, -24), "forearm_R": (-40, 0, 0), "weapon@aim": (0, -10, 0)}), "snap")
    a.key(0.56, {"upperarm_L": (-40, -20, 10), "forearm_L": (-20, 0, 0)}, "out")
    a.key(0.9, merge(S_, {"openL": (0, 0, 0)}))
    a.hit(0.44)
    A.append(a)

    fix_getup2(A, ("scale:weapon_L", "ikL"))
    return grounded(scaled_roots(A, S), but=("idle", "run", "march", "hide", "dodge"))
