"""August Brand, "the Fire Chief": head of Kaldor's fire brigade. His body (brass helmet, long axe, the canvas hose over his
shoulder and the brass water tank on his back) and all his moves. The nozzle hangs at the side of the tank on the bone
"nozzle"; when he uses it, it is in his left hand on "weapon_L" (one of the two is hidden: "scale:" tracks). The hose
between tank and nozzle swings by itself (tools/rope_anim.py)."""
import math

import numpy as np

import gen_characters as C
import rope_anim
from fighter_parts import even, grounded, lunge, scaled_roots, spline, stride_keys, torso
from gen_characters import (LEGS_NEUTRAL, LEGS_SQUAT, LEGS_WIDE, Body, armband, breathe_overlay, collar, frame, kerchief, make_skeleton, merge, outfit, place,
                            run_overlay, sect, shoulder_boards, sweep_arm, torso_strap, weapon_origin, wrap)
from gen_recruits import HAND_PT
from gen_roster import HIDE, fix_getup2
from glb import Anim, normalize, rot_x, rot_y, rot_z, v3

S = 1.045
FACE = {"head/head-round": 0.45, "head/head-fat-incr": 0.6, "nose/nose-volume-incr": 0.7, "nose/nose-scale-horiz-incr": 0.45, "cheek/l-cheek-volume-incr": 0.7, "chin/chin-width-incr": 0.35,
        "neck/neck-double-incr": 0.5, "eyebrows/eyebrows-trans-down": 0.35, "eyes/l-eye-bag-incr": 0.75, "ears/l-ear-scale-incr": 0.35, "head/head-age-incr": 0.3}
B_, BD = "brass_helmet", "brass_helmet_dark"
NOZZLE_TIP = 0.285                          # from his fist to the mouth of the nozzle
CLIP = (0.180, 1.385, 0.036)                # where the nozzle hangs at the tank: x, height and depth (from the tank's middle) of the place his hand takes it
HOSE_R = 0.0205
LINKS = 12


def fire_axe(b):
    """The long fire axe: an ash haft with an iron cap, a red head with a broad edge (towards -Y) and a pick at the back."""
    o = weapon_origin(b)
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    Z = (0, 0, 1)
    X_, Y_ = (1, 0, 0), (0, 1, 0)
    rows = [place(o, z, sect(w, h, 2.6, 12), u=X_, v=Y_) for z, w, h in ((-0.42, 0.034, 0.050), (-0.38, 0.036, 0.054), (-0.30, 0.032, 0.042), (-0.10, 0.031, 0.040), (0.30, 0.031, 0.040),
                                                                       (0.62, 0.032, 0.044), (0.86, 0.032, 0.046))]
    b.loft(rows, "wood", "weapon", cap0=True, cap1=True, subdiv=1)
    b.loft([place(o, z, sect(w, h, 2.6, 12), u=X_, v=Y_) for z, w, h in ((-0.435, 0.036, 0.052), (-0.43, 0.041, 0.060), (-0.375, 0.041, 0.059), (-0.37, 0.036, 0.053))], "steel_dark", "weapon",
           "metal", cap0=True, cap1=True, subdiv=0)
    wrap(b, o, -0.16, 0.13, 0.024, "leather", step=0.030)
    for sx in (1, -1):                              # iron straps down the haft
        b.seg(W(0.50, sx * 0.0175, 0), W(0.74, sx * 0.0180, 0), 0.022, 0.004, "steel_dark", "weapon", out=(sx, 0, 0), mat="metal")
        for z in (0.53, 0.61, 0.69):
            b.ball(W(z, sx * 0.020, 0), (0.003, 0.006, 0.006), "steel", "weapon", "metal", rings=2, segs=6)
    # head: eye, the blade fanning out towards -Y, the pick towards +Y
    b.rbox(W(0.790, 0, 0.004), (0.052, 0.094, 0.110), "barrel_red", "weapon", "metal", bevel=0.010)
    secs = []
    for y, z0, z1, t in ((-0.036, 0.742, 0.838, 0.040), (-0.080, 0.738, 0.846, 0.030), (-0.130, 0.722, 0.866, 0.021), (-0.172, 0.700, 0.892, 0.013)):
        secs.append([W(z0, t / 2, y), W(z1, t / 2, y), W(z1, -t / 2, y), W(z0, -t / 2, y)])
    b.loft(secs, "barrel_red", "weapon", "metal", smooth=False, cap0=True, cap1=False, subdiv=0)
    edge = []
    for y, z0, z1, t in ((-0.172, 0.700, 0.892, 0.013), (-0.196, 0.690, 0.904, 0.007), (-0.214, 0.686, 0.910, 0.0010)):
        bow = 0.012 * (y < -0.18)
        edge.append([W(z0, t / 2, y + bow), W((z0 + z1) / 2, t / 2, y), W(z1, t / 2, y + bow), W(z1, -t / 2, y + bow), W((z0 + z1) / 2, -t / 2, y), W(z0, -t / 2, y + bow)])
    b.loft(edge, "steel_edge", "weapon", "metal", smooth=False, cap0=True, cap1=True, subdiv=0)
    pick = [place(W(0.790, 0, y) - W(0, 0, 0) + o, 0.0, sect(w, w * 1.25, 3.0, 10), u=X_, v=Z) for y, w in ((0.046, 0.036), (0.090, 0.028), (0.150, 0.019))]
    pick.append([W(0.768, 0, 0.225)] * 10)
    b.loft(pick, "steel_dark", "weapon", "metal", smooth=True, cap0=True, subdiv=0)
    b.revolve(W(0.845), Z, [(0.030, 0.0), (0.032, 0.006), (0.028, 0.022), (0.0, 0.026)], "steel_dark", "weapon", "metal", segs=14)


def brass_helmet(b):
    """A fireman's helmet of polished brass: a high bowl, a comb with a rolled crest, a front plate with crossed axes, a brim and a leather neck guard."""
    R = rot_x(math.radians(-5))
    base = v3(0, 1.752, -0.006)
    B, BD = "brass_helmet", "brass_helmet_dark"
    C.dome(b, base, [(0.104, -0.010), (0.1135, -0.004), (0.1185, 0.012), (0.1180, 0.042), (0.1105, 0.074), (0.090, 0.102), (0.058, 0.120), (0.026, 0.127), (0.0, 0.128)], B, R=R, segs=34)
    # brim: short at the sides, longer in front and behind
    n = 40
    rows = []
    for k, (r0, y0, t) in enumerate(((0.1150, 0.002, 0), (0.1200, -0.003, 0.30), (0.1300, -0.012, 0.75), (0.1360, -0.018, 1.0), (0.1352, -0.0215, 1.0), (0.1280, -0.0165, 0.75), (0.1140, -0.008, 0.2),
                                    (0.1050, -0.006, 0.0))):
        ring_ = []
        for j in range(n):
            a = 2 * math.pi * j / n
            f, s = math.sin(a), math.cos(a)
            ext = t * (0.024 * max(0.0, f) ** 1.5 + 0.036 * max(0.0, -f) ** 1.5)
            ring_.append(base + R @ v3(r0 * 0.94 * s, y0 - 0.30 * ext * (1.3 if f < 0 else 0.7), (r0 + ext) * (1.05 if f > 0 else 1.08) * f))
        rows.append(ring_)
    b.loft(rows, B, "head", "metal", subdiv=0, colors=[B, B, BD, BD, "black", "black", "black"])
    b.tube_path([base + R @ v3(0.1190 * 0.94 * math.cos(a), 0.006, 0.1190 * (1.05 if math.sin(a) > 0 else 1.08) * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 33)], [0.0032] * 33, BD, "head",
                "metal", sides=6)
    # the comb: a tall ridge from the brow to the nape, a rolled edge on it
    arc = []
    for a in np.radians(np.linspace(24, 168, 19)):
        c, s = math.cos(a), math.sin(a)
        arc.append((v3(0, 0.024 + 0.106 * s, 0.119 * c), normalize(v3(0, 0.106 * s, 0.119 * c)), math.sin((a - math.radians(24)) / math.radians(144) * math.pi)))
    secs = []
    for p, d, k in arc:
        h = 0.012 + 0.034 * k ** 0.7
        q0, q1 = p - d * 0.008, p + d * h
        w0, w1 = 0.011, 0.0045
        secs.append([base + R @ (q0 + v3(w0, 0, 0)), base + R @ (q1 + v3(w1, 0, 0)), base + R @ (q1 - v3(w1, 0, 0)), base + R @ (q0 - v3(w0, 0, 0))])
    b.loft(secs, B, "head", "metal", smooth=False, cap0=True, cap1=True, subdiv=0)
    b.tube_path([base + R @ (p + d * (0.014 + 0.034 * k ** 0.7)) for p, d, k in arc], [0.0065] * len(arc), BD, "head", "metal", sides=8)
    # the front plate
    pc = base + R @ v3(0, 0.052, 0.1275)
    F = frame(R @ normalize(v3(0, 0.22, 1)), (0, 1, 0))
    sh = [(-0.030, 0.030), (0.0, 0.038), (0.030, 0.030), (0.032, 0.000), (0.020, -0.026), (0.0, -0.038), (-0.020, -0.026), (-0.032, 0.000)]
    b.loft([[pc + F @ v3(x * k, y * k, z) for x, y in sh] for k, z in ((1.06, -0.010), (1.06, 0.001), (1.0, 0.004), (0.90, 0.0052))], BD, "head", "metal", smooth=False, cap1=True, subdiv=0,
           colors=[BD, BD, "barrel_red"])
    for s in (1, -1):                               # crossed axes in relief
        a0, a1 = pc + F @ v3(-s * 0.017, -0.020, 0.0066), pc + F @ v3(s * 0.017, 0.020, 0.0066)
        b.seg(a0, a1, 0.0040, 0.0030, B, "head", out=tuple(F[:, 2]), mat="metal", bevel=0.0)
        b.rbox(a1 + F @ v3(-s * 0.001, 0.0005, 0.0010), (0.0125, 0.0085, 0.0034), B, "head", "metal", bevel=0.001, rot=F @ rot_z(math.radians(-s * 45)))
    # leather curtain at the neck
    b.sheet([(1.744, 0, -0.012, 0.110, 0.118, 200, 340), (1.690, 0, -0.022, 0.116, 0.126, 202, 338), (1.620, 0, -0.030, 0.124, 0.134, 206, 334), (1.572, 0, -0.036, 0.132, 0.140, 208, 332)], "leather", "head",
            thick=0.008, segs=16, top=True)
    for sx in (1, -1):                              # chin scales
        q = [v3(sx * 0.112, 1.748, 0.018), v3(sx * (b.hs.at(1.70)[1] + 0.010), 1.700, 0.030), v3(sx * (b.hs.at(1.64)[1] + 0.012), 1.640, 0.036), v3(sx * 0.052, 1.588, 0.052)]
        for i, p in enumerate(even(spline(q, 5), 0.0135)):
            b.ball(p, (0.0072, 0.0090, 0.0105), B if i % 2 else BD, "head", "metal", rings=3, segs=8)
        b.revolve(v3(sx * 0.112, 1.756, 0.016), (sx, 0, 0.1), [(0.015, -0.002), (0.015, 0.004), (0.010, 0.008), (0.0, 0.009)], B, "head", "metal", segs=14)


def coil(b):
    """Three turns of canvas hose across his body, from the right shoulder to the left hip, with two leather ties."""
    HC, HD = "canvas_hose", "canvas_hose_dark"
    r = 0.0225
    runs = []
    for k in range(3):
        o = 0.052 * (k - 1)
        Fp = [(0.112 + o * 0.35, 1.462), (0.064 + o * 0.75, 1.375), (0.010 + o * 0.80, 1.275), (-0.048 + o * 0.80, 1.175), (-0.108 + o * 0.80, 1.085 + 0.010 * k)]
        sx = -1
        front = [b.on(sx * x, y, 1, 0.012 + r)[0] for x, y in Fp]
        back = [b.on(sx * x, y, -1, 0.012 + r)[0] for x, y in Fp]
        xt = 0.118 + o * 0.62
        crown = v3(sx * xt, b.top(sx * xt, -0.005) + 0.014 + r, -0.005)
        hip = b.ts.point(0.0, 1.030 + 0.030 * (k - 1), 0.022 + r)
        pts = [v3(q) for q in C.H_spline([hip] + front[::-1] + [crown] + back + [hip], 5)]
        runs.append(np.array(pts))
        b.tube_path(pts, [r] * len(pts), HC if k != 1 else HD, lambda p: b.J("chest") if p[1] > 1.22 * S else b.J("spine"), sides=12)
    for y in (1.365, 1.185):                        # the ties round the turns
        Q, NN = [], []
        for pts in runs:
            on = [i for i in range(len(pts) - 1) if pts[i][2] > 0 and (pts[i][1] - y) * (pts[i + 1][1] - y) <= 0]
            q = pts[on[0]]
            Q.append(q)
            NN.append(b.on(q[0], q[1], 1, 0)[1][:, 2])
        o = np.argsort([q[0] for q in Q])
        Q, NN = [Q[i] for i in o], [NN[i] for i in o]
        ac = normalize(Q[-1] - Q[0])
        w = r + 0.004
        path = [Q[0] - ac * w - NN[0] * 0.010, Q[0] - ac * w * 0.72 + NN[0] * w * 0.75] + [q + n * w for q, n in zip(Q, NN)] + [Q[-1] + ac * w * 0.72 + NN[-1] * w * 0.75, Q[-1] + ac * w - NN[-1] * 0.010]
        outs = [normalize(NN[0] - ac), normalize(NN[0] - ac * 0.4), NN[0], NN[1], NN[2], normalize(NN[-1] + ac * 0.4), normalize(NN[-1] + ac)]
        j = "chest" if y > 1.23 else "spine"
        b.strap(path, 0.030, 0.0050, "leather", j, outs=[tuple(n) for n in outs[:len(path) - 1]])
        b.rbox(Q[1] + NN[1] * (w + 0.004), (0.026, 0.030, 0.005), BD, j, "metal", bevel=0.0015, rot=frame(NN[1], (0, 1, 0)))


def nozzle(b, hand, ax, joint):
    """The brass nozzle: `hand` is the place where he holds it, `ax` the way it points."""
    ax = normalize(v3(ax))
    b0 = hand - ax * 0.17
    b.revolve(b0, ax, [(0.0, 0.0), (0.030, 0.001), (0.034, 0.006), (0.034, 0.040), (0.029, 0.045), (0.029, 0.070), (0.026, 0.076), (0.024, 0.200), (0.0215, 0.300), (0.0175, 0.420), (0.0215, 0.428),
                      (0.0225, 0.450), (0.0165, 0.455), (0.0120, 0.445), (0.0, 0.440)], B_, joint, "metal", segs=18,
              colors=[BD, BD, BD, BD, B_, B_, "leather", B_, B_, BD, BD, "black", "black", "black"])
    F = frame(ax, (0, 1, 0) if abs(ax[1]) < 0.8 else (0, 0, -1))
    for a in (0, math.pi):                          # lugs of the coupling
        u = F @ v3(math.cos(a), math.sin(a), 0)
        b.rbox(b0 + ax * 0.023 + u * 0.038, (0.016, 0.014, 0.022), BD, joint, "metal", bevel=0.003, rot=np.column_stack([u, np.cross(ax, u), ax]))
    b.tube_path([b0 + ax * 0.245 + F @ v3(0, 0.024, 0), b0 + ax * 0.235 + F @ v3(0, 0.060, 0), b0 + ax * 0.190 + F @ v3(0, 0.075, 0)], [0.0065, 0.0055, 0.0075], BD, joint, "metal", sides=8)
    return b0


def tank(b, O):
    """The brass water tank on his back: riveted, with a filler cap, a gauge and the badge of the brigade. Returns (middle of
    its depth, where the hose comes out)."""
    RD = O("red_dark")
    zb = min(b.on(x, y, -1, 0.0)[0][2] for x in (-0.07, 0.0, 0.07) for y in np.linspace(1.10, 1.40, 7))
    zc = zb - 0.040 - 0.064
    X_, Z_ = (1, 0, 0), (0, 0, 1)
    ring_ = lambda y, w, d: place(v3(0, 0, zc), y, sect(w, d, 3.6, 44), u=X_, v=Z_, axis=(0, 1, 0))
    prof = ((1.078, 0.200, 0.050), (1.079, 0.236, 0.082), (1.084, 0.262, 0.106), (1.096, 0.280, 0.122), (1.115, 0.287, 0.128), (1.25, 0.292, 0.131), (1.385, 0.287, 0.128), (1.404, 0.280, 0.122),
            (1.417, 0.262, 0.106), (1.425, 0.232, 0.080), (1.427, 0.190, 0.046))
    b.loft([ring_(*p) for p in prof], B_, "chest", "metal", cap0=True, cap1=True, subdiv=0)
    for y in (1.128, 1.372):                        # riveted bands
        b.loft([ring_(y + dy, 0.289 + 2 * t, 0.129 + 2 * t) for dy, t in ((-0.0115, -0.002), (-0.011, 0.0035), (0.011, 0.0035), (0.0115, -0.002))], BD, "chest", "metal", subdiv=0)
        for p, q in zip(ring_(y, 0.296, 0.136), ring_(y, 0.302, 0.142)):
            if p[2] < zc + 0.02:
                b.ball((p + q) / 2, (0.0042, 0.0042, 0.0042), B_, "chest", "metal", rings=3, segs=6)
    zo = zc - 0.0655                                # its outer face
    # a painted field with the brigade's badge: crossed axes on a shield
    sh = [(-0.050, 0.052), (0.0, 0.066), (0.050, 0.052), (0.054, 0.004), (0.036, -0.044), (0.0, -0.066), (-0.036, -0.044), (-0.054, 0.004)]
    o = v3(0, 1.252, zo + 0.002)
    F = frame((0, 0, -1), (0, 1, 0))
    b.loft([[o + F @ v3(x * k, y * k, z) for x, y in sh] for k, z in ((1.10, -0.004), (1.10, 0.004), (1.0, 0.0065), (0.92, 0.0070))], BD, "chest", "metal", smooth=False, cap1=True, subdiv=0,
           colors=[BD, BD, RD])
    for s in (1, -1):
        a0, a1 = o + F @ v3(-s * 0.030, -0.036, 0.0095), o + F @ v3(s * 0.030, 0.036, 0.0095)
        b.seg(a0, a1, 0.0075, 0.0050, B_, "chest", out=(0, 0, -1), mat="metal", bevel=0.0)
        b.rbox(a1 + F @ v3(-s * 0.0015, 0.001, 0.0012), (0.0225, 0.0150, 0.0055), B_, "chest", "metal", bevel=0.001, rot=F @ rot_z(math.radians(-s * 45)))
    # filler cap and carrying handle on top, the gauge at the upper corner
    b.revolve(v3(-0.072, 1.424, zc), (0, 1, 0), [(0.0, 0.0), (0.030, 0.0), (0.030, 0.012), (0.034, 0.014), (0.034, 0.028), (0.028, 0.032), (0.0, 0.033)], BD, "chest", "metal", segs=20)
    b.tube_path([v3(-0.012, 1.420, zc), v3(-0.010, 1.452, zc), v3(0.030, 1.464, zc), v3(0.070, 1.452, zc), v3(0.072, 1.420, zc)], [0.0065] * 5, BD, "chest", "metal", sides=8)
    g = v3(-0.098, 1.328, zo + 0.004)
    b.revolve(g, (0, 0, -1), [(0.0, 0.0), (0.024, 0.0), (0.0255, 0.006), (0.0255, 0.013), (0.0215, 0.0145)], BD, "chest", "metal", segs=20)
    b.revolve(g, (0, 0, -1), [(0.0215, 0.0115), (0.0, 0.0120)], "paint_cream", "chest", segs=20)
    b.seg(g + v3(0.004, -0.006, -0.0128), g + v3(-0.009, 0.0125, -0.0128), 0.0028, 0.0010, RD, "chest", out=(0, 0, -1), bevel=0.0)
    # clips for the nozzle, on his left
    for y in (CLIP[1] - 0.125, CLIP[1] + 0.012):
        c = v3(CLIP[0], y, zc + CLIP[2])
        b.tube_path([v3(0.140, y, zc - 0.012), c + v3(-0.004, 0, -0.029), c + v3(0.022, 0, -0.022), c + v3(0.031, 0, 0.0), c + v3(0.022, 0, 0.022), c + v3(-0.004, 0, 0.029), v3(0.140, y, zc + 0.012)],
                    [0.0050] * 7, "steel_dark", "chest", "metal", sides=6)
    # outlet: a bend of pipe under the tank with a red hand wheel
    a = v3(0.052, 1.086, zc)
    e = a + v3(0.020, -0.052, 0.0)
    b.tube_path([a, a + v3(0.002, -0.026, 0), e], [0.0185, 0.0185, 0.0205], BD, "chest", "metal", sides=12)
    b.revolve(e, normalize(v3(0.32, -1, 0)), [(0.0, -0.006), (0.0265, -0.006), (0.0275, 0.0), (0.0275, 0.017), (0.0255, 0.022), (0.0, 0.022)], B_, "chest", "metal", segs=16)
    w = a + v3(-0.004, -0.018, -0.036)
    b.seg(a + v3(0, -0.018, -0.010), w, 0.008, 0.008, "steel_dark", "chest", out=(0, 1, 0), mat="metal")
    b.tube_path([w + v3(0.021 * math.cos(q), 0.021 * math.sin(q), 0) for q in np.linspace(0, 2 * math.pi, 15)], [0.0042] * 15, O("red"), "chest", "metal", sides=6)
    for q in (0.0, math.pi / 2):
        d = v3(0.020 * math.cos(q), 0.020 * math.sin(q), 0)
        b.seg(w - d, w + d, 0.005, 0.004, O("red"), "chest", out=(0, 0, -1), mat="metal", bevel=0.0)
    return zc, e


def build_august():
    # (points of the figure are given before scaling, bones after it)
    sk = make_skeleton(scale=S, build="big", extra=[("weapon_L", "hand_L", HAND_PT), ("muzzle", "weapon_L", (HAND_PT[0], HAND_PT[1], HAND_PT[2] + NOZZLE_TIP))])
    sk.static.add("muzzle")
    b = Body(sk, scale=S, hi=True)
    O = outfit("august")  # his garments' colours are outfit slots (glb.OUTFITS)
    U, T, RD, RED, G_ = O("navy_dark"), O("charcoal"), O("red_dark"), O("red"), B_
    b.human(muscle=0.62, weight=0.95, ideal=0.0, age=0.66, face=FACE, arm=1.08, leg=1.05, width=1.05, depth=1.14, neck=1.10, loose=1.18, folds=("heavy", "uniform"), fingers="LR")
    sk.slide = 0.16 * S  # the upper hand slides down the haft when the axe goes up (glb._slide)
    sk.ways = (1.0,)     # both thumbs towards the head of the axe
    b.torso(U, U, "black", neckline=0.098, dip=0.02, open_neck="charcoal")
    b.limbs(U, U, "leather", T, T, "black", boot_top=0.46, boot="jack", worn=True, cuff=RD, blouse=False)
    b.belt(1.0, 1.072, 0.020, "leather")
    b.coat(U, length=0.56, flare=0.100, folds=9, depth=0.036, lining=RD, hem=U, opening=0.13, back=0.045, seed=5, thick=0.007)
    b.collar(RD, h=0.056, gap=0.012, front=0.12, thick=0.006, piping=G_)
    kerchief(b, RED, RD, top=1.545, thick=0.026, spread=0.030, dip=0.022, gap=0.020, seed=9, size=1.0, tails=False)
    for sx in (1, -1):                              # double-breasted, two rows of brass buttons
        for y, j in ((1.115, "spine"), (1.185, "spine"), (1.255, "chest"), (1.325, "chest"), (1.395, "chest")):
            b.button(sx * (0.070 + 0.10 * max(0.0, y - 1.25)), y, G_, j, 0.0125, inflate=0.004)
    shoulder_boards(b, RD, pip=G_)
    p, R = b.on(0, 1.036, 1, 0.030)                       # the wide belt's brass plate with crossed axes
    b.rbox(p, (0.078, 0.066, 0.010), G_, "spine", "metal", bevel=0.004, rot=R)
    b.rbox(p + R @ v3(0, 0, 0.0055), (0.060, 0.048, 0.004), BD, "spine", "metal", bevel=0.002, rot=R)
    for s in (1, -1):
        b.seg(p + R @ v3(-s * 0.018, -0.016, 0.008), p + R @ v3(s * 0.018, 0.016, 0.008), 0.0055, 0.003, G_, "spine", out=tuple(R[:, 2]), mat="metal", bevel=0.0)
        b.rbox(p + R @ v3(s * 0.018, 0.016, 0.009), (0.0145, 0.0095, 0.003), G_, "spine", "metal", bevel=0.001, rot=R @ rot_z(math.radians(-s * 45)))
    q = b.ts.point(math.radians(168), 0.950, 0.050)       # leather pouch with wrenches on his right
    b.rbox(q, (0.055, 0.130, 0.110), "leather", "hips", bevel=0.014, rot=rot_y(math.radians(10)))
    for dz in (-0.024, 0.006, 0.030):
        b.seg(q + v3(-0.004, 0.04, dz), q + v3(-0.006, 0.112, dz * 1.1), 0.014, 0.006, "steel", "hips", out=(-1, 0, 0), mat="metal")
    armband(b, RED)
    # head: a stout man of fifty-five, ruddy, a great moustache with turned-up ends
    b.face(dict(skin=(222, 160, 132), brows=(120, 108, 98), hair=(120, 108, 98), iris=(104, 84, 58), stubble=0.35, stubble_col=(112, 104, 98), lines=0.75, tired=0.35, dirt=0.42, brow_w=1.7,
                blush=0.95, seed=606),
           mood={"browDown": 0.20, "eyeSquint": 0.30, "mouthSmileLeft": 0.25, "mouthSmileRight": 0.25}, lash=0.5, top=1.79)
    h = b.hair("hair_grey", seed=29)
    h.cap(h=0.005, top=36)
    h.crop(count=170, length=0.024, h=0.0075, flow=lambda a, e: (0.4 if a > 0 else -0.4, -1.0), width=0.0135, lift=0.5, tip=0.3, keep=lambda a, e: e < 14 and abs(a) > 58)
    h.moustache(length=0.026, count=70, width=0.0120, h=0.0120, cols=((112, 104, 98), (158, 148, 138), (196, 188, 176)))
    f = b.face_paint
    y0 = (f.my - b.fig.J["head"][1]) / b.head_k + b.fig.J["head"][1] + 0.0125
    g = np.random.default_rng(12)
    for sx in (1, -1):
        for k in range(30):
            u, w = g.uniform(0, 1), g.uniform(-1, 1)
            xs = 0.003 + 0.020 * u                                   # where the strand starts on the lip
            ln = 0.80 + 0.25 * g.random()
            q = []
            for x, dy, dz in ((xs, 0.007 - 0.004 * u, 0.006), (xs + 0.012, 0.004, 0.0125), (0.040 * ln, -0.0035, 0.0140), (0.054 * ln, 0.0005, 0.0125), (0.066 * ln, 0.011, 0.0105), (0.0735 * ln, 0.0245 * ln, 0.0085)):
                q.append(v3(sx * x, y0 + dy + w * 0.0062 * (1 - (x / 0.080) ** 1.2), b.hs.z(sx * min(x, 0.066), y0 + dy) + dz - 0.0035 * w * w))
            h.lock([v3(p_) for p_ in spline(q, 4)], g.uniform(0.0050, 0.0080), ("hair_grey", "hair_grey_hi", "hair_grey", "hair_grey_lo")[k % 4], out=(0, 0.35, 1), thick=0.0030, soft=0.45, bulge=0.5,
                   taper=(0.5, 1.0, 0.05))
    brass_helmet(b)
    fire_axe(b)
    coil(b)
    torso_strap(b, 0.112, 1.46, 0.150, 1.05, 0.038, "leather", inflate=0.013, thick=0.006, rear=1.12)      # carries the tank
    zc, e = tank(b, O)
    # the nozzle twice: in his left hand and at the tank
    nozzle(b, v3(HAND_PT), (0, 0, 1), "weapon_L")
    clip = v3(CLIP[0], CLIP[1], zc + CLIP[2])
    sk.add("nozzle", "chest", clip * S)
    tail = nozzle(b, clip, (0, 1, 0), "nozzle")
    # the hose between them
    way = normalize(v3(0.32, -1, 0))
    s0 = e + way * 0.016
    line = spline([s0, s0 + way * 0.10 + v3(0, 0, -0.004), s0 + v3(0.052, -0.30, -0.030), v3((s0[0] + tail[0]) / 2 + 0.012, s0[1] - 0.390, zc - 0.034), tail + v3(0.004, -0.42, -0.060), tail + v3(0.0, -0.13, -0.004), tail], 12)
    d = np.r_[0, np.cumsum([np.linalg.norm(q1 - q0) for q0, q1 in zip(line, line[1:])])]
    pts = [v3(*[np.interp(d[-1] * i / LINKS, d, [q[c] for q in line]) for c in range(3)]) for i in range(LINKS + 1)]
    bones = rope_anim.chain_bones(sk, "hose_", "chest", [p_ * S for p_ in pts])
    b.sk = sk
    rope_anim.tube(b, pts, HOSE_R, "canvas_hose", bones, first="chest")
    k = S
    sk.ropes = [rope_anim.Rope(bones, pts[-1] * S, ties=[("nozzle", tail * S, (0, 1, 0)), ("weapon_L", (v3(HAND_PT) - v3(0, 0, 0.17)) * S, (0, 0, 1))], pick=_who_holds, out=way, r=HOSE_R * S, bend=1.84, damp=5.5, top=3.6,
                               solids=[("chest", (0, -0.10 * k, -0.02 * k), (0, 0.16 * k, -0.02 * k), 0.165 * k, 0.165 * k), ("spine", (0, -0.02 * k, -0.01 * k), (0, 0.10 * k, -0.01 * k), 0.185 * k, 0.180 * k),
                                       ("hips", (0.05 * k, -0.02 * k, -0.02 * k), (-0.05 * k, -0.02 * k, -0.02 * k), 0.195 * k, 0.195 * k),
                                       ("thigh_L", (0, 0, 0), (0, -0.40 * k, 0), 0.165 * k, 0.150 * k), ("thigh_R", (0, 0, 0), (0, -0.40 * k, 0), 0.165 * k, 0.150 * k)])]
    return sk, b.g


def _who_holds(scales, f):
    """Which of the two nozzles is the one to be seen in this frame: [at the tank, in his hand]."""
    s = scales.get("weapon_L")
    h = 0.0 if s is None else min(1.0, float(s[f]))
    return [1.0 - h, h]


# ---------------------------------------------------------------------------
# His moves
# ---------------------------------------------------------------------------

HAFT = -0.33                                # where the left hand holds the axe: at the end of the haft
ON, OFF = {"ikL": (1, HAFT, 0)}, {"ikL": (0, HAFT, 0)}
STOWED = {"scale:weapon_L": (HIDE, 0, 0), "scale:nozzle": (1, 0, 0)}
DRAWN = {"scale:weapon_L": (1, 0, 0), "scale:nozzle": (HIDE, 0, 0)}


def at(yaw, pitch, roll=0.0, turn=0.0):
    """Where the axe points (degrees: yaw to his left, pitch down) with the hips turned by `turn`. The blade leads downwards
    with roll 0, to his left with 90, to his right with -90, upwards with 180."""
    return {"weapon@aim": (yaw - turn, pitch, roll)}


def jet(yaw=0.0, pitch=0.0, turn=0.0, twist=0.0, bend=-26.0, lift=None):
    """The nozzle in his left hand pointing somewhere, the arm behind it; hips turned by `turn`, chest by `twist` more."""
    up = -76.0 + pitch * 0.85 if lift is None else lift
    return {"upperarm_L": (up - bend * 0.35, yaw - turn - twist, 6), "forearm_L": (bend, 0, 0), "hand_L": (0, 0, 0), "weaponL@aim": (yaw - turn, pitch, 0), "openL": (0, 0, 0)}


SHOULDER = {  # the axe resting on his right shoulder
    "upperarm_R": (-26, 0, -20), "forearm_R": (-108, 0, 0), "hand_R": (0, 0, 0), "weapon@aim": (-16, -148, 90), "ikL": (0, HAFT, 0)}
ASIDE = {  # held out of the way in his right hand while the left one works the nozzle
    "upperarm_R": (18, 0, -40), "forearm_R": (-38, 0, 0), "hand_R": (0, 0, 0), "weapon@aim": (-46, -14, 40), "ikL": (0, HAFT, 0)}
STANCE = merge(lunge(17, 24, 12, 22, turn=-12, spread=9), SHOULDER, STOWED, {
    "root": (0, -0.045, 0), "hips": (0, -12, 0), "spine": (1, -3, 0), "chest": (-3, -4, 0), "neck": (3, 8, 0), "head": (2, 10, 0),
    "upperarm_L": (10, 0, 20), "forearm_L": (-46, 0, 0), "hand_L": (0, 0, 0), "weaponL@aim": (0, 20, 0), "openL": (0.45, 0, 0)})
RAISED = {  # high over his head, both hands
    "upperarm_R": (-166, 0, -14), "forearm_R": (-30, 0, 0), "weapon@aim": (0, -128, 0), "ikL": (1, HAFT, 0),
    "spine": (-12, 0, 0), "chest": (-7, 0, 0), "head": (-6, 0, 0), "root": (0, -0.01, -0.04)}
CHOPPED = {  # the edge in the ground in front of him
    "root": (0, -0.30, 0.18), "spine": (38, 0, 0), "chest": (13, 0, 0), "head": (-26, 0, 0), "upperarm_R": (-50, 0, -12),
    "forearm_R": (-10, 0, 0), "weapon@aim": (0, 30, 0), "ikL": (1, HAFT, 0)}


AT_TANK = {"upperarm_L": (-204, 28, 42), "forearm_L": (-128, 0, 0), "hand_L": (0, 0, 0), "openL": (0.5, 0, 0), "weaponL@aim": (0, -88, 0)}   # his hand on the nozzle over his shoulder


def draw(a, t, body):
    """Over his shoulder for the nozzle at the tank: the hand is there at `t`, then it holds the nozzle."""
    a.key(t, merge(body, OFF, STOWED, AT_TANK), "out")
    a.key(t + 0.001, merge(DRAWN, {"openL": (0, 0, 0)}), "lin")


def stow(a, t, body):
    """And back into its clips: there at `t`."""
    a.key(t, merge(body, AT_TANK, {"openL": (0, 0, 0)}), "smooth")
    a.key(t + 0.001, merge(STOWED, {"openL": (0.6, 0, 0)}), "lin")


def august_anims():
    A = []
    S_ = STANCE

    a = Anim("idle", 2.8, S_, loop=True)
    a.overlay(breathe_overlay(2.8, amt=3.2, bob=0.011))
    A.append(a)

    # the fighter select: the axe on his shoulder, the nozzle ready in his left hand
    P_ = merge(S_, lunge(20, 20, 8, 14, turn=-12, spread=12), DRAWN, {
        "root": (0, -0.035, 0), "hips": (0, -12, 0), "spine": (-2, -3, 0), "chest": (-4, -4, 0), "neck": (4, 6, 0), "head": (6, 10, 0),
        "upperarm_R": (-26, 0, -24), "forearm_R": (-104, 0, 0), "weapon@aim": (-24, -146, 90),
        "upperarm_L": (-14, 0, 20), "forearm_L": (-58, 0, 0), "openL": (0, 0, 0), "weaponL@aim": (18, 22, 0)})
    a = Anim("pose", 3.2, P_, loop=True)
    a.overlay(breathe_overlay(3.2, amt=3.0, bob=0.009))
    A.append(a)

    a = Anim("run", 0.60, merge(S_, LEGS_NEUTRAL, {
        "root": (0, -0.035, 0), "hips": (0, 0, 0), "spine": (11, 0, 0), "chest": (2, 0, 0), "neck": (0, 0, 0), "head": (-9, 0, 0),
        "upperarm_L": (8, 0, 16), "forearm_L": (-76, 0, 0), "openL": (0.1, 0, 0)}), loop=True)
    a.overlay(run_overlay(0.60, amp=54, knee=98, bob=0.058, arm=40, twist=7, lean=5, duty=0.25, speed=6.5))
    A.append(a)

    # --- light combo: axe work -----------------------------------------------------------------------------
    a = Anim("atk1", 0.66, S_)  # from the right shoulder down across to the left
    a.key(0.14, merge(lunge(30, 40, 20, 36, turn=-40), torso(-40, 2, -26, (0, -0.08, -0.03)), at(-104, -88, 62, -40), ON, {
        "upperarm_R": (-128, -18, -44), "forearm_R": (-58, 0, 0)}), "out")
    a.key(0.28, merge(lunge(66, 72, 32, 28, turn=26), torso(26, 24, 24, (0, -0.20, 0.13)), at(82, 32, 52, 26), ON, {
        "upperarm_R": (-52, 36, -14), "forearm_R": (-14, 0, 0)}), "snap")
    a.key(0.40, merge(torso(32, 24, 26, (0, -0.20, 0.13)), at(112, 38, 56, 32)), "out")
    a.key(0.66, S_)
    a.hit(0.24)
    A.append(a)

    a = Anim("atk2", 0.64, S_)  # and flat back again
    a.key(0.13, merge(lunge(36, 46, 22, 36, turn=34), torso(34, 10, 30, (0, -0.12, 0.0)), at(138, 4, -84, 34), ON, {
        "upperarm_R": (-58, 62, -18), "forearm_R": (-74, 0, 0)}), "out")
    a.key(0.28, merge(lunge(34, 42, 40, 30, turn=-40, lead="R"), torso(-40, 14, -28, (0, -0.15, 0.12)), at(-92, 6, -92, -40), ON, {
        "upperarm_R": (-70, -18, -18), "forearm_R": (-12, 0, 0)}), "snap")
    a.key(0.39, merge(at(-122, 4, -92, -40), {"upperarm_R": (-64, -34, -24)}), "out")
    a.key(0.64, S_)
    a.hit(0.24)
    A.append(a)

    a = Anim("atk3", 0.82, S_)  # the woodcutter: up, and down into the ground
    a.key(0.22, merge(lunge(22, 26, 10, 18, turn=0, spread=12), RAISED), "out")
    a.key(0.38, merge(LEGS_SQUAT, CHOPPED), "snap")
    a.key(0.54, {}, "smooth")
    a.key(0.82, S_)
    a.hit(0.37)
    A.append(a)

    a = Anim("atk4", 0.78, S_)  # the pick, from below: hooks them up
    a.key(0.17, merge(lunge(44, 62, 24, 48, turn=30), torso(30, 34, 16, (0, -0.27, 0.0)), at(56, 62, 8, 30), ON, {
        "upperarm_R": (-42, 34, -8), "forearm_R": (-20, 0, 0)}), "out")
    a.key(0.33, merge(lunge(24, 22, 20, 16, turn=-24, lead="R"), torso(-24, -12, -16, (0, 0.03, 0.13)), at(-30, -112, 14, -24), ON, {
        "upperarm_R": (-158, 0, -18), "forearm_R": (-20, 0, 0)}), "snap")
    a.key(0.48, {"root": (0, 0.0, 0.13)}, "smooth")
    a.key(0.78, S_)
    a.hit(0.30)
    A.append(a)

    a = Anim("atk5", 1.00, S_)  # twice round at arm's length
    a.chain = (0.016, 1.0)
    wide = merge(lunge(46, 58, 24, 40), {"ikL": (1, HAFT, 0)}, sweep_arm(14, lift=-74, bend=-10))
    a.key(0.12, merge(lunge(38, 48, 22, 38, turn=-46), torso(-46, 10, -24, (0, -0.15, 0)), at(-122, 4, 90, -46), ON, sweep_arm(-20, lift=-66, bend=-34)), "out")
    a.key(0.22, merge(wide, torso(-20, 12, 0, (0, -0.17, 0.02), look=-20), {"weapon@aim": (42, 6, 90)}), "lin")
    a.key(0.68, merge(wide, torso(-20 + 540, 12, 0, (0, -0.17, 0.12), look=520), {"weapon@aim": (72, 6, 90)}), "lin")
    a.key(0.78, merge(sweep_arm(70, lift=-62, bend=-16), {"hips": (0, 566, 0), "weapon@aim": (112, 14, 90)}), "out")
    a.key(1.00, merge(S_, {"hips": (0, 708, 0)}))
    a.hit(0.32, 0.58)
    A.append(a)

    # Break the Door: the boot first, then the axe
    a = Anim("atk6", 1.12, S_)
    port = merge(ON, {"upperarm_R": (-38, 0, -30), "forearm_R": (-98, 0, 0), "weapon@aim": (62, -28, 90)})
    a.key(0.12, merge(port, torso(0, -4, 0, (0, -0.02, -0.02)), {
        "thigh_L": (-96, 0, 4), "shin_L": (104, 0, 0), "foot_L": (-14, 0, 0), "thigh_R": (4, 0, -8), "shin_R": (14, 0, 0), "foot_R": (-18, 0, 0)}), "out")
    a.key(0.23, merge(port, torso(0, -22, 0, (0, -0.03, 0.10)), {
        "thigh_L": (-94, 0, 2), "shin_L": (6, 0, 0), "foot_L": (-24, 0, 0), "thigh_R": (16, 0, -8), "shin_R": (10, 0, 0), "foot_R": (-26, 0, 0), "head": (14, 0, 0)}), "snap")
    a.key(0.31, {}, "smooth")
    a.key(0.52, merge(lunge(34, 34, 18, 22, turn=0, spread=12), RAISED, {"root": (0, -0.02, 0.10)}), "out")
    a.key(0.68, merge(LEGS_SQUAT, CHOPPED, {"root": (0, -0.33, 0.34), "spine": (42, 0, 0)}), "snap")
    a.key(0.84, {}, "smooth")
    a.key(1.12, S_)
    a.hit(0.22, 0.67)
    A.append(a)

    # Through the Roof: a run-up, a leap, and all of him behind the blade
    a = Anim("atk7", 1.34, S_)
    a.key(0.16, merge(LEGS_SQUAT, torso(0, 34, 0, (0, -0.32, -0.04)), at(-20, 150, 180, 0), ON, {"upperarm_R": (34, 0, -18), "forearm_R": (-14, 0, 0)}), "out")
    a.key(0.44, merge(RAISED, {"root": (0, 0.82, 0.24), "spine": (-20, 0, 0), "chest": (-10, 0, 0), "head": (8, 0, 0), "upperarm_R": (-172, 0, -12), "forearm_R": (-50, 0, 0), "weapon@aim": (0, 206, 0),
                               "thigh_L": (-74, 0, 10), "shin_L": (104, 0, 0), "foot_L": (10, 0, 0), "thigh_R": (-22, 0, -10), "shin_R": (92, 0, 0), "foot_R": (20, 0, 0)}), "out")
    a.key(0.58, {"root": (0, 0.90, 0.32), "spine": (-24, 0, 0)}, "smooth")
    a.key(0.74, merge(LEGS_SQUAT, CHOPPED, {"root": (0, -0.38, 0.50), "spine": (44, 0, 0), "weapon@aim": (0, 392, 0)}), "in")
    a.key(1.00, {}, "smooth")
    a.key(1.34, merge(S_, {"weapon@aim": (-16, 212, 90)}))
    a.hit(0.74)
    A.append(a)

    # --- charge attacks -----------------------------------------------------------------------------------
    # Fire Axe: wound up behind him, dragged through the dirt and up through whatever they hold in front of them
    a = Anim("charge1", 1.14, S_)
    a.key(0.0, {"weapon@aim": (-16, 212, 90)})
    a.key(0.28, merge(lunge(56, 76, 20, 54, turn=-34), torso(-34, 34, -20, (0, -0.30, -0.08), look=-6), at(-14, 146, 180, -34), ON, {
        "upperarm_R": (44, 0, -24), "forearm_R": (-18, 0, 0)}), "out")
    a.key(0.36, {"root": (0, -0.32, -0.10), "weapon@aim": (20, 150, 180)}, "smooth")
    a.key(0.43, merge(lunge(66, 80, 24, 42, turn=-16), torso(-16, 32, -10, (0, -0.30, 0.0), look=-2), at(-4, 122, 180, -16), {"upperarm_R": (12, 0, -14), "forearm_R": (-10, 0, 0)}), "lin")
    a.key(0.49, merge(lunge(64, 74, 26, 34, turn=-4), torso(-4, 26, -4, (0, -0.26, 0.08), look=0), at(0, 60, 180, -4), {"upperarm_R": (-40, 0, -10), "forearm_R": (-8, 0, 0)}), "lin")
    a.key(0.55, merge(lunge(40, 40, 24, 22, turn=8), torso(8, 6, 4, (0, -0.06, 0.16), look=0), at(4, -18, 180, 8), {"upperarm_R": (-96, 0, -10), "forearm_R": (-8, 0, 0)}), "lin")
    a.key(0.61, merge(lunge(24, 16, 18, 12, turn=16), torso(16, -14, 8, (0, 0.12, 0.20), look=0), at(6, -88, 180, 16), {"upperarm_R": (-150, 0, -12), "forearm_R": (-10, 0, 0), "foot_L": (20, 0, 0), "foot_R": (10, 0, 0)}), "lin")
    a.key(0.69, merge(torso(16, -20, 8, (0, 0.14, 0.20), look=0), at(6, -120, 180, 16), {"upperarm_R": (-174, 0, -12)}), "out")
    a.key(0.80, {"root": (0, 0.06, 0.20)}, "smooth")
    a.key(1.14, merge(S_, {"weapon@aim": (-16, -148, 90)}))
    a.hit(0.52)
    A.append(a)

    # Water Cannon: the nozzle from the tank, and across the whole front from right to left
    a = Anim("charge2", 1.62, S_)
    brace = lambda turn: merge(lunge(58, 68, 34, 30, turn=turn, spread=13), ASIDE)
    draw(a, 0.14, merge(lunge(28, 36, 16, 26, turn=-10), ASIDE, torso(-10, -4, -8, (0, -0.06, -0.02))))
    a.key(0.32, merge(brace(-26), torso(-26, 4, -14, (0, -0.15, 0.02), look=-40), jet(-58, 5, -26, -14)), "out")
    a.key(0.40, merge(torso(-28, 0, -16, (0, -0.15, -0.03), look=-44), jet(-62, 4, -28, -16)), "snap")            # the push of the water
    a.key(0.76, merge(brace(8), torso(8, 3, 2, (0, -0.16, -0.01), look=0), jet(4, 5, 8, 2)), "smooth")
    a.key(1.14, merge(brace(38), torso(38, 2, 14, (0, -0.15, -0.02), look=44), jet(64, 4, 38, 14)), "smooth")
    a.key(1.26, merge(torso(38, 6, 12, (0, -0.13, 0.0), look=36), jet(58, 24, 38, 12, bend=-40)), "out")
    stow(a, 1.45, merge(lunge(24, 30, 14, 24, turn=4), torso(4, 0, 4, (0, -0.06, 0.0)), ASIDE))
    a.key(1.62, S_)
    a.hit(0.42, 0.56, 0.70, 0.84, 0.98, 1.12)
    A.append(a)

    # Wet Powder: the nozzle opened to a fan and up into the air, once all the way round - it rains on everybody
    a = Anim("charge3", 1.58, S_)
    a.chain = (0.014, 1.0)
    draw(a, 0.14, merge(lunge(28, 36, 16, 26, turn=-10), ASIDE, torso(-10, -4, -8, (0, -0.06, -0.02))))
    rain = merge(lunge(34, 42, 22, 30, spread=13), ASIDE)
    a.key(0.34, merge(rain, torso(-30, -8, 0, (0, -0.11, 0.0), look=-30, nod=-10), jet(-30, -34, -30, 0, bend=-18)), "out")
    a.key(1.14, merge(rain, torso(-30 + 360, -8, 0, (0, -0.11, 0.0), look=330, nod=-10), jet(330, -34, 330, 0, bend=-18)), "lin")
    a.key(1.24, merge(torso(342, -4, 0, (0, -0.09, 0.0), look=350), jet(350, -20, 342, 0, bend=-40)), "out")
    stow(a, 1.42, merge(lunge(24, 30, 14, 24, turn=-10), torso(350, 0, 0, (0, -0.06, 0.0), look=360), ASIDE))
    a.key(1.58, merge(S_, {"hips": (0, 348, 0)}))
    a.hit(0.40, 0.55, 0.70, 0.85, 1.00, 1.14)
    A.append(a)

    # Clear the Way: three and a half turns, and a chop to end it
    a = Anim("charge4", 1.56, S_)
    a.chain = (0.016, 1.0)
    a.key(0.14, merge(lunge(42, 54, 24, 42, turn=-48), torso(-48, 14, -24, (0, -0.19, 0)), at(-126, 10, 90, -48), ON, sweep_arm(-22, lift=-62, bend=-36)), "out")
    a.key(0.24, merge(wide, torso(-24, 16, 0, (0, -0.22, 0.02), look=-24), sweep_arm(14, lift=-66, bend=-10), {"weapon@aim": (40, 14, 90)}), "lin")
    a.key(1.02, merge(wide, torso(-24 + 1080, 8, 0, (0, -0.14, 0.12), look=1056), sweep_arm(20, lift=-84, bend=-10), {"weapon@aim": (66, -2, 90)}), "lin")
    a.key(1.14, merge(lunge(26, 32, 18, 26), RAISED, {"hips": (0, 1080 - 8, 0), "root": (0, -0.02, 0.10)}), "out")
    a.key(1.26, merge(LEGS_SQUAT, CHOPPED, {"hips": (0, 1080, 0), "root": (0, -0.32, 0.30)}), "snap")
    a.key(1.38, {}, "smooth")
    a.key(1.56, merge(S_, {"hips": (0, 1068, 0)}))
    a.hit(0.32, 0.45, 0.58, 0.71, 0.84, 0.97, 1.25)
    A.append(a)

    # Burst Main: the pick turned down and driven through the cobbles into the pipe under the street
    a = Anim("charge5", 1.62, S_)
    a.key(0.20, merge(lunge(24, 28, 12, 20, spread=12), RAISED, {"weapon@aim": (0, -120, 90)}), "out")
    a.key(0.46, merge(lunge(16, 14, 8, 10, spread=12), RAISED, {"spine": (-20, 0, 0), "chest": (-11, 0, 0), "head": (-14, 0, 0), "upperarm_R": (-174, 0, -12), "weapon@aim": (0, -142, 180), "root": (0, 0.04, -0.06),
                                                               "foot_L": (22, 0, 0), "foot_R": (18, 0, 0)}), "smooth")
    a.key(0.62, merge(LEGS_SQUAT, CHOPPED, {"root": (0, -0.36, 0.24), "spine": (44, 0, 0), "weapon@aim": (0, 34, 180)}), "snap")
    lever = merge(LEGS_SQUAT, CHOPPED, {"root": (0, -0.30, 0.10), "spine": (20, -10, 0), "chest": (6, -8, 0), "upperarm_R": (-34, 0, -16), "forearm_R": (-46, 0, 0), "weapon@aim": (0, 58, 180)})
    a.key(0.84, lever, "smooth")                      # and pulled back: it bursts
    a.key(1.20, merge(lever, {"head": (-20, 0, 0)}), "smooth")
    a.key(1.62, S_)
    a.hit(0.61, 0.74, 0.86, 0.98, 1.10)
    A.append(a)

    # Water Lift: the nozzle at the ground carries him over them, the axe brings him down again
    a = Anim("charge6", 1.86, S_)
    draw(a, 0.13, merge(LEGS_SQUAT, ASIDE, torso(0, 14, 0, (0, -0.24, 0.0))))
    down = {"upperarm_L": (-26, 0, 12), "forearm_L": (-30, 0, 0), "weaponL@aim": (0, 84, 0), "openL": (0, 0, 0)}
    a.key(0.28, merge(LEGS_SQUAT, ASIDE, torso(0, 22, 0, (0, -0.30, 0.0)), down), "out")
    a.key(0.44, merge(ASIDE, torso(0, 6, 0, (0, 0.80, 0.02)), down, {"upperarm_R": (-20, 0, -64), "thigh_L": (-30, 0, 8), "shin_L": (46, 0, 0), "foot_L": (30, 0, 0), "thigh_R": (6, 0, -8), "shin_R": (40, 0, 0), "foot_R": (34, 0, 0)}), "out")
    a.key(0.74, merge(torso(0, 2, 0, (0, 2.10, 0.10)), down), "out")
    stow(a, 0.88, merge(torso(0, -8, 0, (0, 2.30, 0.14)), {"upperarm_R": (-110, 0, -30), "forearm_R": (-70, 0, 0), "weapon@aim": (-10, -110, 20)}))
    a.key(1.00, merge(RAISED, {"root": (0, 2.24, 0.24), "spine": (-22, 0, 0), "chest": (-10, 0, 0), "head": (14, 0, 0), "upperarm_R": (-172, 0, -12), "forearm_R": (-46, 0, 0), "weapon@aim": (0, -152, 0),
                               "thigh_L": (-72, 0, 10), "shin_L": (106, 0, 0), "foot_L": (10, 0, 0), "thigh_R": (-34, 0, -10), "shin_R": (100, 0, 0), "foot_R": (14, 0, 0)}), "smooth")
    a.key(1.18, merge(LEGS_SQUAT, CHOPPED, {"root": (0, -0.40, 0.42), "spine": (44, 0, 0)}), "in")
    a.key(1.46, {}, "smooth")
    a.key(1.86, S_)
    a.hit(0.30, 0.46, 1.21, 1.34)
    A.append(a)

    # Full Pressure: feet planted, both ends of the valve open, and everything in front of him goes
    a = Anim("charge7", 2.10, S_)
    draw(a, 0.14, merge(lunge(28, 36, 16, 26, turn=-10), ASIDE, torso(-10, -4, -8, (0, -0.06, -0.02))))
    # the axe set into the ground behind him as a prop
    hold_ = merge(lunge(74, 84, 46, 22, turn=26, spread=13), ASIDE, {"upperarm_R": (40, 0, -30), "forearm_R": (-22, 0, 0), "weapon@aim": (-168, 30, 0)})
    a.key(0.34, merge(hold_, torso(26, 24, 6, (0, -0.28, 0.08)), jet(0, 3, 26, 6, bend=-26)), "out")
    a.key(0.42, merge(hold_, torso(26, 17, 6, (0, -0.27, 0.0)), jet(0, 1, 26, 6, bend=-44)), "snap")
    for i in range(6):                                # it shakes him
        s = 1 if i % 2 else -1
        a.key(0.56 + 0.16 * i, merge(hold_, torso(26 + s * 2, 19 + s, 6, (0, -0.275 + 0.008 * s, 0.012 * i)), jet(3 * s, 2 + s, 26 + s * 2, 6, bend=-40 + 3 * s)), "smooth")
    a.key(1.50, merge(hold_, torso(26, 28, 8, (0, -0.30, 0.18)), jet(0, 3, 26, 8, bend=-10)), "snap")
    a.key(1.66, {}, "smooth")
    stow(a, 1.90, merge(lunge(24, 30, 14, 24, turn=4), torso(4, 0, 4, (0, -0.06, 0.04)), ASIDE))
    a.key(2.10, S_)
    a.hit(*[round(0.44 + 0.13 * i, 3) for i in range(8)], 1.50)
    A.append(a)

    # --- musou: Hydrant - he splits the main under the street, pumps it open and rips the axe out again ---------
    a = Anim("musou", 2.90, S_)
    a.key(0.20, merge(lunge(20, 22, 10, 16, spread=13), RAISED, {"spine": (-18, 0, 0), "head": (-14, 0, 0)}), "out")
    a.key(0.30, {}, "smooth")
    a.key(0.44, merge(LEGS_SQUAT, CHOPPED, {"root": (0, -0.36, 0.20), "spine": (44, 0, 0)}), "snap")
    a.key(0.60, {}, "smooth")
    foot = {"thigh_L": (-84, 0, 8), "shin_L": (78, 0, 0), "foot_L": (6, 0, 0), "thigh_R": (14, 0, -12), "shin_R": (30, 0, 0), "foot_R": (-44, 0, 0)}
    for i, h in enumerate((0.84, 1.16, 1.48, 1.80)):  # up and down with the haft, one boot on the head of the axe
        a.key(h - 0.12, merge(foot, CHOPPED, {"root": (0, -0.22, 0.06), "spine": (24, 0, 0), "chest": (8, 0, 0), "head": (-22, 0, 0), "upperarm_R": (-64, 0, -14), "forearm_R": (-44, 0, 0), "weapon@aim": (0, 24, 0)}), "smooth")
        a.key(h, merge(foot, CHOPPED, {"root": (0, -0.26, 0.02), "spine": (10, 0, 0), "chest": (2, 0, 0), "head": (-14, 0, 0), "upperarm_R": (-14, 0, -20), "forearm_R": (-62, 0, 0), "weapon@aim": (0, 50, 0)}), "snap")
    a.key(2.10, merge(LEGS_SQUAT, CHOPPED, {"root": (0, -0.38, 0.10), "spine": (34, 0, 0), "weapon@aim": (0, 40, 180)}), "smooth")
    a.key(2.36, merge(lunge(14, 10, 6, 8, spread=14), torso(0, -16, 0, (0, 0.10, 0.04), nod=-16), at(0, -112, 180, 0), {
        "upperarm_R": (-176, 0, -10), "forearm_R": (-8, 0, 0), "ikL": (1, HAFT, 0), "foot_L": (16, 0, 0), "foot_R": (14, 0, 0)}), "snap")
    a.key(2.60, {"root": (0, 0.02, 0.04), "foot_L": (0, 0, 0), "foot_R": (-10, 0, 0)}, "smooth")
    a.key(2.90, S_)
    a.hit(0.44, 0.84, 1.16, 1.48, 1.80, 2.34)
    A.append(a)

    # --- movement, reactions ---------------------------------------------------------------------------
    a = Anim("dodge", 0.50, S_)  # shoulder first, the axe held to his chest
    tucked = merge(port, {"upperarm_R": (-16, 0, -30), "forearm_R": (-92, 0, 0), "weapon@aim": (70, 26, 90)})
    a.key(0.10, merge(tucked, {"root": (0, -0.36, 0), "spine": (48, 0, 0), "chest": (12, 0, 0), "head": (-30, 0, 0),
                             "thigh_L": (-75, 0, 8), "shin_L": (110, 0, 0), "foot_L": (-30, 0, 0), "thigh_R": (20, 0, -8), "shin_R": (90, 0, 0), "foot_R": (-20, 0, 0)}), "out")
    a.key(0.34, {}, "smooth")
    a.key(0.50, S_)
    A.append(a)

    # guard: the haft level before his chest, the head of the axe to his left
    Gd = merge(S_, lunge(40, 52, 24, 38, turn=-10, spread=13), torso(-10, 13, -4, (0, -0.13, 0)), {
        "upperarm_R": (-40, 0, -30), "forearm_R": (-94, 0, 0), "weapon@aim": (86, -10, 96), "ikL": (1, 0.30, 0)})
    a = Anim("guard", 0.6, Gd, loop=True)
    a.overlay(breathe_overlay(0.6, amt=1.2, bob=0.005))
    A.append(a)
    a = Anim("guard_hit", 0.35, Gd)
    a.key(0.06, merge(torso(-10, -2, 0, (0, -0.18, -0.13)), {"upperarm_R": (-24, 0, -32), "forearm_R": (-112, 0, 0), "weapon@aim": (82, -14, 96)}), "snap")
    a.key(0.16, torso(-10, 7, -2, (0, -0.16, -0.10)), "out")
    a.key(0.35, Gd, "smooth")
    A.append(a)

    a = Anim("hit", 0.45, S_)
    a.key(0.08, {"spine": (-15, 6, 0), "chest": (-10, 0, 6), "head": (-22, 0, 0), "root": (0, -0.09, -0.07), "upperarm_L": (-10, 0, 46)}, "snap")
    a.key(0.20, {"spine": (-8, 5, 0), "chest": (-5, 0, 4), "head": (-10, 0, 0)}, "out")
    a.key(0.45, S_)
    A.append(a)

    a = Anim("knockdown", 0.7, S_)
    a.key(0.17, {"root": (0, -0.2, -0.22), "hips": (-30, 0, 0), "spine": (-10, 0, 0), "upperarm_L": (-60, 0, 60), "upperarm_R": (-60, 0, -40),
                 "thigh_L": (-40, 0, 10), "thigh_R": (-20, 0, -10), "head": (20, 0, 0)}, "out")
    a.key(0.5, {"root": (0, -0.72, -0.60), "hips": (-88, 0, 0), "spine": (-5, 0, 0), "chest": (6, 0, 0), "neck": (8, 0, 0), "head": (22, 0, 0),
                "upperarm_L": (-20, 0, 70), "forearm_L": (-30, 0, 0), "upperarm_R": (-20, 0, -58), "forearm_R": (-20, 0, 0), "weapon@aim": (-44, 84, 0),
                "thigh_L": (-10, 0, 15), "shin_L": (20, 0, 0), "thigh_R": (-30, 0, -10), "shin_R": (50, 0, 0), "foot_L": (0, 0, 0), "foot_R": (0, 0, 0)}, "in")
    a.key(0.7, {}, "smooth")
    A.append(a)

    a = Anim("getup", 0.9, S_)
    A.append(a)

    a = Anim("death", 2.3, S_)  # he props himself on the axe once more, then goes down over it
    a.key(0.22, {"root": (0, -0.1, -0.1), "spine": (-18, 0, 0), "head": (-26, 0, 0), "upperarm_L": (-30, 0, 40), "upperarm_R": (-40, 0, -30)}, "out")
    knees = {"root": (0, -0.5, -0.04), "hips": (8, 0, 0), "spine": (22, 0, 0), "chest": (6, 0, 0), "neck": (4, 0, 0), "head": (24, 0, 0),
             "thigh_L": (-80, 0, 10), "shin_L": (115, 0, 0), "foot_L": (-30, 0, 0), "thigh_R": (-72, 0, -10), "shin_R": (122, 0, 0), "foot_R": (-30, 0, 0),
             "upperarm_R": (-58, 0, -14), "forearm_R": (-38, 0, 0), "weapon@aim": (0, -78, 0), "upperarm_L": (-30, 0, 14), "forearm_L": (-40, 0, 0), "openL": (0.5, 0, 0)}
    a.key(0.80, knees, "in")
    a.key(1.30, merge(knees, {"root": (0, -0.52, -0.02), "head": (34, 0, 0), "spine": (28, 0, 0)}), "smooth")
    a.key(1.74, merge(knees, {"root": (0, -0.80, 0.46), "hips": (86, 0, 0), "spine": (0, 0, 0), "chest": (0, 0, 0), "neck": (0, 0, 0), "head": (-8, 40, 0),
                              "thigh_L": (0, 0, 10), "shin_L": (10, 0, 0), "thigh_R": (0, 0, -5), "shin_R": (30, 0, 0), "upperarm_R": (-150, 0, -34), "forearm_R": (0, 0, 0),
                              "weapon@aim": (-70, 85, 0), "upperarm_L": (-120, 0, 40), "forearm_L": (-40, 0, 0), "foot_L": (40, 0, 0), "foot_R": (40, 0, 0)}), "in")
    a.key(2.3, {}, "smooth")
    A.append(a)

    # victory: the axe grounded, both hands on it; he wipes his brow, tips the helmet back and gives them a wave
    a = Anim("victory", 3.2, S_, loop=True)
    ease = merge(LEGS_NEUTRAL, OFF, STOWED, {"root": (0, -0.01, 0), "hips": (0, 0, 0), "spine": (-2, 0, 0), "chest": (-3, 0, 0), "neck": (2, 0, 0), "head": (2, 0, 0),
                                             "thigh_L": (-3, 6, 9), "thigh_R": (2, -8, -9), "upperarm_R": (-34, 0, -22), "forearm_R": (-52, 0, 0), "weapon@aim": (-8, 88, 0),
                                             "upperarm_L": (6, 0, 18), "forearm_L": (-30, 0, 0), "openL": (0.4, 0, 0)})
    brow = merge(ease, {"upperarm_L": (-96, -24, 26), "forearm_L": (-126, 0, 0), "head": (10, 6, 0), "neck": (6, 2, 0)})
    wave = merge(ease, {"upperarm_L": (-162, 0, 24), "forearm_L": (-20, 0, 0), "openL": (0.9, 0, 0), "head": (-8, 8, 0), "chest": (-7, 0, 0)})
    a.key(0.0, ease)
    a.key(0.50, brow, "smooth")
    a.key(1.00, merge(brow, {"forearm_L": (-112, 0, 0), "upperarm_L": (-104, -4, 34)}), "smooth")
    a.key(1.50, wave, "smooth")
    for i in range(3):
        a.key(1.70 + 0.24 * i, merge(wave, {"forearm_L": (-20, 0, 26 if i % 2 == 0 else -14)}), "smooth")
    a.key(2.60, ease, "smooth")
    a.key(3.2, ease, "smooth")
    a.overlay(breathe_overlay(3.2, amt=2.4))
    A.append(a)

    # sub-weapon throw: overhand with the left, the axe in his right hand
    a = Anim("throw", 0.9, S_)
    a.key(0.13, merge(ASIDE, {"upperarm_L": (14, -10, 14), "forearm_L": (-66, 0, 0), "openL": (0.4, 0, 0)}), "out")
    a.key(0.30, merge(lunge(30, 36, 22, 40, turn=30), torso(30, -6, 18, (0, -0.1, -0.05)), ASIDE, {"upperarm_L": (-150, 30, 42), "forearm_L": (-106, 0, 0), "openL": (0.2, 0, 0)}), "out")
    a.key(0.44, merge(lunge(58, 62, 30, 28, turn=-24, lead="R"), torso(-24, 20, -10, (0, -0.15, 0.10)), {
        "upperarm_L": (-112, -10, 12), "forearm_L": (-14, 0, 0), "openL": (1, 0, 0), "upperarm_R": (30, 0, -30), "forearm_R": (-40, 0, 0), "weapon@aim": (-20, -10, 30)}), "snap")
    a.key(0.56, {"upperarm_L": (-40, -20, 10), "forearm_L": (-20, 0, 0)}, "out")
    a.key(0.9, merge(S_, {"openL": (0.45, 0, 0)}))
    a.hit(0.44)
    A.append(a)

    fix_getup2(A, ("scale:weapon_L", "scale:nozzle", "ikL"))
    return grounded(scaled_roots(A, S), but=("idle", "pose", "run", "dodge"))
