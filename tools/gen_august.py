"""August Brand, "the Fire Chief": head of Kaldor's fire brigade. His body (brass helmet, long axe, the canvas hose over his
shoulder and the brass water tank on his back) and the stance his moves start from (tools/moves_august.py). The nozzle hangs at
the side of the tank on the bone "nozzle"; when he uses it, it is in his left hand on "weapon_L" (one of the two is hidden:
"scale:" tracks). The hose between tank and nozzle swings by itself (tools/rope_anim.py)."""
import math

import numpy as np

import gen_characters as C
import rope_anim
from fighter_parts import even, lunge, spline
from gen_characters import (Body, armband, frame, kerchief, make_skeleton, merge, outfit, place, sect, shoulder_boards, torso_strap, weapon_origin,
                            wrap)
from gen_recruits import HAND_PT
from gen_roster import HIDE
from glb import normalize, rot_x, rot_y, rot_z, v3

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
# His moves (tools/moves_august.py) start from this stance
# ---------------------------------------------------------------------------

HAFT = -0.33                                # where the left hand holds the axe: at the end of the haft
STOWED = {"scale:weapon_L": (HIDE, 0, 0), "scale:nozzle": (1, 0, 0)}
SHOULDER = {  # the axe resting on his right shoulder
    "upperarm_R": (-26, 0, -20), "forearm_R": (-108, 0, 0), "hand_R": (0, 0, 0), "weapon@aim": (-16, -148, 90), "ikL": (0, HAFT, 0)}
STANCE = merge(lunge(17, 24, 12, 22, turn=-12, spread=9), SHOULDER, STOWED, {
    "root": (0, -0.045, 0), "hips": (0, -12, 0), "spine": (1, -3, 0), "chest": (-3, -4, 0), "neck": (3, 8, 0), "head": (2, 10, 0),
    "upperarm_L": (10, 0, 20), "forearm_L": (-46, 0, 0), "hand_L": (0, 0, 0), "weaponL@aim": (0, 20, 0), "openL": (0.45, 0, 0)})


def august_anims():
    import moves_august
    return moves_august.moves()
