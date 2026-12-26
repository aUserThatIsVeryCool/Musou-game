"""Chief Engineer Viktor Strahl, builder and master of the Kessel Dam: a gaunt man in a long rubber coat, a leather harness with two copper
coils and a glass condenser on his back, and a lineman's lance, a copper fork on an insulated pole, that a thick cable feeds from them
(tools/cable_anim.py). How he moves: tools/moves_strahl.py."""
import math

import numpy as np

import cable_anim
import gen_character_shading
import glb
import people
from fighter_parts import PAINT
from gen_characters import FOLD, WORN, Body, axis_frame, buckle, frame, goggles, make_skeleton, merge, torso_strap, weapon_origin, wrap
from gen_roster import gauntlet
from gen_skarn import gear
from glb import normalize, rot_x, rot_z, v3

S = 1.17
BUILD = (0.206, 0.100)                      # half the width between his shoulder joints and between his hips: tall and narrow
FACE = {"head/head-rectangular": 0.55, "head/head-fat-decr": 0.95, "cheek/l-cheek-volume-decr": 0.95, "cheek/l-cheek-bones-incr": 0.75, "cheek/l-cheek-inner-decr": 0.35,
        "nose/nose-hump-incr": 0.45, "nose/nose-scale-vert-incr": 0.35, "nose/nose-width2-decr": 0.35, "nose/nose-point-down": 0.35, "chin/chin-prominent-incr": 0.35,
        "chin/chin-height-incr": 0.25, "mouth/mouth-upperlip-volume-decr": 0.7, "mouth/mouth-lowerlip-volume-decr": 0.35, "mouth/mouth-angles-down": 0.30,
        "eyebrows/eyebrows-trans-down": 0.35, "eyes/l-eye-bag-incr": 0.40, "eyes/l-eye-push2-in": 0.25, "head/head-age-incr": 0.55, "forehead/forehead-scale-vert-incr": 0.25,
        "ears/l-ear-scale-incr": 0.15}
SEED = 419

# the lance along its shaft, from the hand that holds it (all lengths of a figure of 1.85 m; +Z runs to the fork, the prongs stand apart along X)
SPIKE = -0.930                              # the point of the iron spike at its foot
FOOT, HEAD = -0.770, 1.030                  # the ends of the pole
TINES = 1.130                               # here the fork parts
FORK = 1.290                                # the middle between the prongs
TIP = 1.450                                 # their points
PLUG = (0.0, -0.062, -0.672)                # where the cable comes out of the plug near its foot,
PLUG_WAY = (0.0, 0.36, 0.933)               # and the way it runs into it
CABLE_R = 0.0185


# ---------------------------------------------------------------------------
# Sparks, coils, iron
# ---------------------------------------------------------------------------

VARNISHED = ("copper", "copper_dark")       # wire and castings under a coat of varnish: they keep their colour in the shade, where bare metal goes black


class rigid_parts:
    """What is made inside the block is one stiff piece on its bone (nothing of it bends where the back does), and its copper is varnished.
    W: the weights of all of it, for something that hangs on a piece of cloth."""

    def __init__(self, b, W=None):
        self.b, self.W = b, W

    def __enter__(self):
        self.at = {m: len(q["pos"]) for m, q in self.b.g.mats.items()}
        self.warps = self.b.g.warps
        if self.W is not None:                      # (the cloth is where it is: not modelled on the mannequin)
            self.b.g.warps = {}

    def __exit__(self, *exc):
        g, n = self.b.g, len(self.b.sk.names)
        g.warps = self.warps
        dull = np.array([glb.pal_uv(c) for c in VARNISHED])
        for m, q in g.mats.items():
            o = self.at.get(m, 0)
            if len(q["pos"]) == o:
                continue
            pos, nrm, uv, jnt = (np.array(q[c][o:]) for c in ("pos", "nrm", "uv", "jnt"))
            for c in ("pos", "nrm", "uv", "jnt"):
                del q[c][o:]
            W = np.zeros((len(pos), n))
            W[np.arange(len(pos)), jnt.astype(int)] = 1.0
            if self.W is not None:
                W[:] = self.W
            on = (np.abs(uv[:, None] - dull[None]).max(2) < 1e-6).any(1)
            g.add_mesh(m, pos, nrm, uv, W, np.where(on, gen_character_shading.C["paint"], -1))
            g.chunks[m][-1]["gear"] = True

def spark(b, pts, r, joint, color="ice_deep", core="glow_arc", amp=0.012, n=9, seed=1, sides=4):
    """A jagged spark along a line of points: a white thread in a blue one (everything that glows is three times as bright as its colour)."""
    g = np.random.default_rng(seed)
    P = np.array([v3(p) for p in pts], float)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    t = np.linspace(0, s[-1], n)
    line = np.stack([np.interp(t, s, P[:, c]) for c in range(3)], 1)
    line[1:-1] += g.uniform(-1, 1, (n - 2, 3)) * amp
    rad = r * (0.55 + 0.75 * np.sin(np.linspace(0.12, 0.88, n) * math.pi)) * g.uniform(0.75, 1.25, n)
    for col, k in ((color, 1.0), (core, 0.52)):
        rows, u = [], None
        off = v3(0, 0, 0)
        for i in range(n):
            d = normalize(line[min(i + 1, n - 1)] - line[max(i - 1, 0)])
            if u is None:
                u = normalize(np.cross(d, (1.0, 0, 0) if abs(d[0]) < 0.8 else (0, 1.0, 0)))
            u = normalize(u - d * float(u @ d))
            w = np.cross(d, u)
            if col == core:                         # (it lies half outside the blue one, else nobody would see it)
                off = (u * 0.6 + w * 0.6) * r * 0.62
            rows.append([line[i] + off + (u * math.cos(a) + w * math.sin(a)) * rad[i] * k for a in np.linspace(0, 2 * math.pi, sides + 1)[:-1]])
        b.loft(rows, col, joint, "glow", smooth=False, cap0=True, cap1=True, subdiv=0)


def sheds(b, o, z0, n, r, joint="weapon", pitch=0.036, core=0.027, color="insulator", axis=(0, 0, 1), segs=18):
    """A stack of porcelain insulators along an axis: `n` skirts from z0 on, each with a drip edge."""
    prof, cols = [(core * 0.96, -0.004)], []
    dark = "insulator" if color == "insulator" else "grey_light"
    for i in range(n):
        z = i * pitch
        prof += [(core * 1.10, z), (r * 0.86, z + pitch * 0.10), (r, z + pitch * 0.22), (r * 0.98, z + pitch * 0.36), (r * 0.74, z + pitch * 0.56), (core * 1.22, z + pitch * 0.80)]
        cols += [dark, color, color, color, color, color]
    prof += [(core * 0.96, n * pitch + 0.004)]
    cols += [color]
    b.revolve(v3(o) + v3(axis) * z0, axis, prof, color, joint, "metal", segs=segs, colors=cols)


def winding(b, base, axis, r, h, turns, joint, segs=20, color="copper", dark="copper_dark"):
    """A coil of thick copper wire, turn on turn."""
    prof, cols = [(r - 0.010, 0.0)], []
    p = h / turns
    for i in range(turns):
        z = i * p
        prof += [(r - 0.0045, z + p * 0.06), (r, z + p * 0.30), (r, z + p * 0.70), (r - 0.0045, z + p * 0.94)]
        cols += [dark, color, color if i % 5 else "brass_shell", color]
    prof += [(r - 0.010, h)]
    cols += [dark]
    b.revolve(base, axis, prof, color, joint, "metal", segs=segs, colors=cols)


# ---------------------------------------------------------------------------
# The lance
# ---------------------------------------------------------------------------

def lance(b):
    """A lineman's hot stick made into a weapon: an enamelled pole on porcelain, a copper fork at its head, an iron spike at its foot."""
    o = weapon_origin(b)
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    Z, X_, Y_ = (0, 0, 1), (1, 0, 0), (0, 1, 0)
    dark, brass, cu, cd = "enamel_dark", "brass_shell", "copper", "copper_dark"
    # the pole, a little thicker in the middle; the enamel is chipped to the bare steel at its ends
    b.revolve(W(FOOT), Z, [(0.0235, 0.0), (0.0245, 0.05), (0.0262, 0.55), (0.0265, 0.95), (0.0255, HEAD - FOOT)], dark, "weapon", "metal", segs=14)
    for z0, z1 in ((-0.395, 0.150), (0.330, 0.700)):                                # tarred cord where he holds it (his right hand slides back for a blow from above)
        wrap(b, o, z0, z1, 0.0292, "canvas_jute_dark", step=0.026, sides=14)
        for z in (z0 - 0.012, z1 + 0.002):
            b.revolve(W(z), Z, [(0.026, 0.0), (0.0325, 0.002), (0.0325, 0.009), (0.026, 0.011)], "steel", "weapon", "metal", segs=14)
    for z, w in ((0.728, 0.022), (0.762, 0.012)):                                   # bands of signal paint before the live end
        b.revolve(W(z), Z, [(0.0262, 0.0), (0.0278, 0.001), (0.0278, w - 0.001), (0.0262, w)], "enamel_yellow", "weapon", "metal", segs=14)
    sheds(b, o, 0.800, 5, 0.0560, pitch=0.037)
    sheds(b, o, -0.530, 3, 0.0480, pitch=0.033, segs=16)
    # its foot: a ferrule and a square iron spike
    b.revolve(W(FOOT - 0.012), Z, [(0.0, 0.0), (0.026, 0.0), (0.0315, 0.006), (0.0315, 0.052), (0.0275, 0.060), (0.0275, 0.082), (0.0245, 0.088)], "steel_dark", "weapon", "metal", segs=14)
    rows = []
    for z, h in ((FOOT - 0.006, 0.0215), (FOOT - 0.030, 0.0225), (FOOT - 0.085, 0.0150), (SPIKE + 0.020, 0.0062), (SPIKE, 0.0008)):
        c = 0.30
        rows.append([W(z, x * h, y * h) for x, y in ((1, c), (c, 1), (-c, 1), (-1, c), (-1, -c), (-c, -1), (c, -1), (1, -c))])
    b.loft(rows, "steel_dark", "weapon", "metal", smooth=False, cap1=True, subdiv=0, colors=lambda i, j: "steel_edge" if i > 2 else "steel" if j % 2 == 0 else "steel_dark")
    # the plug of the cable
    d = -v3(PLUG_WAY)
    p = v3(PLUG)
    b.revolve(W(-0.604), Z, [(0.025, -0.030), (0.0345, -0.028), (0.0345, 0.026), (0.025, 0.028)], brass, "weapon", "metal", segs=16)
    for sx in (1, -1):
        b.ball(W(-0.604, sx * 0.034), (0.007, 0.0085, 0.0085), "steel", "weapon", "metal", rings=3, segs=8)
    a = o + p - d * 0.100
    b.revolve(a, d, [(0.0, -0.004), (0.022, 0.0), (0.0255, 0.010), (0.0255, 0.046), (0.0300, 0.050), (0.0300, 0.070), (0.0255, 0.074), (0.0235, 0.098), (0.0195, 0.108)], brass, "weapon", "metal",
              segs=16, colors=[brass, brass, cu, brass, brass, brass, "rubber", "rubber"])
    # the head: a cast hub, the yoke, two heavy prongs that lean towards each other
    b.revolve(W(HEAD - 0.045), Z, [(0.027, 0.0), (0.0385, 0.005), (0.0385, 0.030), (0.034, 0.036), (0.034, 0.066), (0.0415, 0.072), (0.0415, 0.098), (0.030, 0.110), (0.0, 0.112)], brass, "weapon", "metal",
              segs=20, colors=[brass, brass, brass, cd, brass, brass, brass, brass])
    for k in range(4):
        q = math.pi * (0.25 + 0.5 * k)
        b.ball(W(HEAD + 0.040, 0.0405 * math.cos(q), 0.0405 * math.sin(q)), (0.0085, 0.0085, 0.0085), "steel", "weapon", "metal", rings=3, segs=8)
    b.rbox(W(HEAD + 0.066), (0.150, 0.052, 0.050), cd, "weapon", "metal", bevel=0.013)
    b.rbox(W(HEAD + 0.066), (0.060, 0.062, 0.058), brass, "weapon", "metal", bevel=0.012)
    prong = ((0.056, HEAD + 0.052, 0.021, 0.020), (0.092, HEAD + 0.060, 0.0230, 0.021), (0.1140, TINES - 0.012, 0.0235, 0.0210), (0.1210, TINES + 0.045, 0.0225, 0.0200), (0.1190, TINES + 0.130, 0.0215, 0.0190),
             (0.1175, TINES + 0.200, 0.0215, 0.0190), (0.1210, TIP - 0.085, 0.0290, 0.0150), (0.1230, TIP - 0.055, 0.0230, 0.0110), (0.1260, TIP, 0.0012, 0.0012))
    for sx in (1, -1):
        P = [W(z, sx * x) for x, z, _, _ in prong]
        rows = []
        for i, (x, z, hx, hy) in enumerate(prong):
            t = normalize(P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)])
            u = normalize(np.cross(Y_, t))
            rows.append([P[i] + u * hx * math.copysign(abs(math.cos(a)) ** 0.75, math.cos(a)) + v3(Y_) * hy * math.copysign(abs(math.sin(a)) ** 0.75, math.sin(a))
                         for a in np.linspace(0, 2 * math.pi, 15)[:-1]])
        b.loft(rows, cu, "weapon", "metal", cap0=True, cap1=True, colors=[cd, cd, cu, cu, cu, cu, brass, "steel_edge"], span=0.05)
        for z in (TINES + 0.045, TINES + 0.170):                                    # rings shrunk on the prongs
            x = float(np.interp(z, [q[1] for q in prong], [q[0] for q in prong]))
            b.revolve(W(z - 0.009, sx * x), Z, [(0.018, 0.0), (0.0262, 0.003), (0.0262, 0.015), (0.018, 0.018)], brass, "weapon", "metal", segs=14)
    # what jumps between them
    for i, (z, bow, r) in enumerate(((FORK - 0.085, 0.012, 0.0048), (FORK - 0.010, -0.014, 0.0066), (FORK + 0.052, 0.026, 0.0052))):
        x = float(np.interp(z, [q[1] for q in prong], [q[0] - q[2] * 0.7 for q in prong]))
        spark(b, [W(z, -x), W(z + bow, -x * 0.3), W(z + bow * 0.8, x * 0.4), W(z, x)], r, "arc_fork", amp=0.0115, n=10, seed=31 + i)


# ---------------------------------------------------------------------------
# What he carries on his back
# ---------------------------------------------------------------------------

COIL_X, COIL_R, COIL_Y, COIL_H = 0.118, 0.066, 1.075, 0.430
TOP_Y = 1.668                               # the balls on the coils


def pack(b):
    """Two coils of copper wire and the glass condenser between them on a steel frame. Returns (the depth of its middle, where the cable comes
    out, the way it does)."""
    zb = min(b.on(x, y, -1, 0.0)[0][2] for x in (-0.09, 0.0, 0.09) for y in np.linspace(1.10, 1.46, 9))
    zc = zb - 0.110
    brass, cu, cd, iron, white = "brass_shell", "copper", "copper_dark", "enamel_grey", "insulator_white"
    up = v3(0, 1, 0)
    for n, p in (("condenser", (0.0, 1.295, zc - 0.074)), ("arc_coil", (0.0, TOP_Y, zc))):
        b.bone(n, "chest", v3(p[0], float(people.figure_y(p[1])), p[2]))
        b.sk.static.add(n)
    # a leather pad and the frame it is riveted to
    b.rbox((0, 1.265, zb - 0.013), (0.300, 0.400, 0.030), "apron_hide", "chest", bevel=0.012)
    for sx in (1, -1):
        x = sx * 0.152
        b.tube_path([v3(x, 0.985, zc + 0.050), v3(x, 1.060, zb - 0.034), v3(x, 1.440, zb - 0.034), v3(x * 0.96, 1.515, zc + 0.030), v3(x * 0.90, 1.532, zc - 0.010)], [0.0105] * 5, iron, "chest", "metal", sides=9, cap0=True)
    for y in (1.055, 1.545):                        # shelves that hold the coils
        rows = []
        for dy, g in ((-0.012, 0.0), (-0.010, 0.004), (0.010, 0.004), (0.012, 0.0)):
            w, d = 0.196 + g, 0.082 + g
            rows.append([v3(math.copysign(abs(math.cos(a)) ** 0.45, math.cos(a)) * w, y + dy, zc - 0.012 + math.copysign(abs(math.sin(a)) ** 0.60, math.sin(a)) * d) for a in np.linspace(0, 2 * math.pi, 33)[:-1]])
        b.loft(rows, iron, "chest", "metal", cap0=True, cap1=True, subdiv=0)
    for sx in (1, -1):
        c = v3(sx * COIL_X, COIL_Y, zc)
        b.revolve(c - up * 0.008, up, [(0.0, 0.0), (0.066, 0.0), (0.0735, 0.004), (0.0735, 0.017), (0.062, 0.022)], white, "chest", "metal", segs=20)
        winding(b, c + up * 0.014, up, COIL_R, COIL_H, 17, "chest")
        b.revolve(c + up * (COIL_H + 0.010), up, [(0.058, 0.0), (0.0735, 0.005), (0.0735, 0.018), (0.050, 0.022)], white, "chest", "metal", segs=20)
        # the bushing on top with its ball
        t = v3(sx * COIL_X, 1.557, zc)
        sheds(b, t, 0.0, 3, 0.0400, joint="chest", pitch=0.024, core=0.020, color=white, axis=(0, 1, 0), segs=16)
        b.revolve(t + up * 0.070, up, [(0.018, 0.0), (0.0225, 0.004), (0.0225, 0.012), (0.012, 0.016), (0.011, 0.026)], brass, "chest", "metal", segs=14)
        b.ball(v3(sx * COIL_X, TOP_Y, zc), (0.0310, 0.0310, 0.0310), cu, "chest", "metal", rings=8, segs=18)
        # the bar from its foot to the condenser
        b.tube_path([v3(sx * COIL_X, 1.052, zc - 0.060), v3(sx * 0.060, 1.040, zc - 0.082), v3(sx * 0.030, 1.050, zc - 0.082)], [0.0085] * 3, cu, "chest", "metal", sides=8)
    # the condenser, behind them: a glass vessel in a cage of brass; inside it (when the glass is gone: static bone "condenser") a burnt stump
    g = v3(0, 1.075, zc - 0.074)
    h, r = 0.440, 0.0490
    b.revolve(g - up * 0.012, up, [(0.0, 0.0), (0.050, 0.0), (0.0575, 0.006), (0.0575, 0.030), (0.052, 0.036), (0.046, 0.036)], brass, "chest", "metal", segs=20)
    b.revolve(g + up * (h - 0.026), up, [(0.046, 0.0), (0.052, 0.0), (0.0575, 0.006), (0.0575, 0.030), (0.046, 0.040), (0.022, 0.046), (0.018, 0.062), (0.0, 0.064)], brass, "chest", "metal", segs=20)
    b.revolve(g + up * 0.020, up, [(0.0, 0.0), (0.016, 0.0), (0.0185, 0.05), (0.014, 0.14), (0.017, 0.21), (0.010, 0.27), (0.0, 0.29)], "soot", "chest", "metal", segs=9)
    ring_ = []
    q = np.random.default_rng(12)
    top = 0.030 + q.uniform(0.0, 0.040, 14)
    a = np.linspace(0, 2 * math.pi, 15)[:-1]
    for yy, rr in ((0.020, 0.036), (None, 0.035)):
        ring_.append([g + v3(math.cos(k) * rr, 0.020 + top[i] if yy is None else yy, math.sin(k) * rr) for i, k in enumerate(a)])
    ring_.append([g + v3(math.cos(k) * 0.030, 0.018 + top[i], math.sin(k) * 0.030) for i, k in enumerate(a)])
    b.loft(ring_, "lens_shard", "chest", "metal", smooth=False, subdiv=0)
    b.revolve(g + up * 0.026, up, [(r - 0.006, 0.0), (r - 0.001, 0.010), (r, 0.040), (r, h - 0.095), (r - 0.001, h - 0.062), (r - 0.006, h - 0.052)], "iris_blue", "condenser", "glow", segs=20)
    for y in (0.120, 0.222, 0.324):                 # rings of the cage
        b.revolve(g + up * (y - 0.005), up, [(r - 0.002, 0.0), (r + 0.0065, 0.001), (r + 0.0065, 0.009), (r - 0.002, 0.010)], brass, "condenser", "metal", segs=20)
    for k in range(6):
        w = 2 * math.pi * (k + 0.5) / 6
        p = g + v3(math.cos(w) * (r + 0.006), 0.018, math.sin(w) * (r + 0.006))
        b.tube_path([p, p + up * (h - 0.045)], [0.0040] * 2, brass, "condenser", "metal", sides=6)
        w += math.pi / 6
        p = g + v3(math.cos(w) * (r - 0.0012), 0.045, math.sin(w) * (r - 0.0012))   # and the sparks that crawl up its glass
        spark(b, [p, p + up * 0.14, p + up * 0.30], 0.0062, "condenser", color="ice_deep", core="glow_arc", amp=0.0060, n=10, seed=70 + k, sides=3)
    # an arc from ball to ball behind his head
    for i, (rise, back, w) in enumerate(((0.050, -0.012, 0.0072), (0.022, 0.012, 0.0050))):
        spark(b, [v3(-COIL_X, TOP_Y + 0.020, zc), v3(-COIL_X * 0.45, TOP_Y + rise, zc + back), v3(COIL_X * 0.40, TOP_Y + rise * 1.1, zc - back), v3(COIL_X, TOP_Y + 0.020, zc)], w, "arc_coil", amp=0.017, n=13,
              seed=90 + i)
    # a dial and a knife switch on the lower shelf
    d = v3(0.118, 1.010, zc - 0.070)
    b.revolve(d, (0, 0, -1), [(0.0, -0.030), (0.034, -0.030), (0.0365, -0.004), (0.0365, 0.010), (0.031, 0.013)], brass, "chest", "metal", segs=20)
    b.revolve(d, (0, 0, -1), [(0.031, 0.0085), (0.0, 0.0090)], "paint_cream", "chest", segs=20)
    b.seg(d + v3(0.010, -0.010, -0.0105), d + v3(-0.014, 0.016, -0.0105), 0.0042, 0.0014, "red", "chest", out=(0, 0, -1), bevel=0.0)
    # the cable's bushing at the end of the upper shelf, behind his right shoulder
    out = normalize(v3(-0.80, -0.60, 0.06))
    e = v3(-0.186, 1.540, zc - 0.014)
    b.revolve(e - out * 0.004, out, [(0.0, 0.0), (0.030, 0.0), (0.033, 0.006), (0.033, 0.022), (0.026, 0.028), (0.026, 0.040), (0.0225, 0.046), (0.0205, 0.060)], brass, "chest", "metal", segs=16,
              colors=[brass, brass, brass, brass, cd, "rubber", "rubber"])
    return zc, e + out * 0.040, out


# ---------------------------------------------------------------------------
# The man
# ---------------------------------------------------------------------------

def burn(f, C, R):
    """An old burn over his right cheek, from the temple down to the jaw: tight, shiny, drawn into cords, its rim a little redder."""
    import faces
    k, (x, y, z) = f.k, f.p.T
    a = np.degrees(np.arctan2(-x, z - f.zc))                                # from the middle of the face round to his right ear
    u, v = (a - 58.0) / 27.0, (y - (f.ey - 0.043 * k)) / (0.047 * k)
    u = u + 0.32 * v                                                        # it leans forward towards the jaw
    edge = np.hypot(u, v) + 0.42 * (faces.fbm(f.p, 42, 7, 4) - 0.5) + 0.20 * (faces.noise(f.p, 160, 9) - 0.5)
    m = 1.0 - faces.smooth(edge, 0.74, 1.0)
    m = m * (1.0 - f.earm) * (1.0 - np.clip(f.lp * 2.0, 0, 1)) * faces.smooth(a, 8.0, 24.0)
    keep = np.exp(-(((np.abs(x) - f.ex) / (0.021 * k)) ** 2 + ((y - f.ey) / (0.0125 * k)) ** 2))      # the eye was spared
    m = m * (1.0 - keep)
    rim = np.exp(-((edge - 0.86) / 0.11) ** 2) * (1.0 - f.earm) * (1.0 - keep) * faces.smooth(a, 8.0, 24.0)
    S_ = faces.lin(f.look["skin"])
    w = faces.fbm(f.p * np.array([1.0, 0.55, 1.0]), 120, 21, 3)             # cords of scar tissue, pale, with red skin between them
    cord = faces.smooth(np.abs(w - 0.5), 0.015, 0.075)
    pale, red = S_ * np.array([0.98, 0.72, 0.66]), S_ * np.array([0.62, 0.24, 0.21])
    new = pale * cord[:, None] + red * (1.0 - cord)[:, None]
    C = C * (1 - 0.86 * m)[:, None] + new * (0.86 * m)[:, None]
    C = C * (1 - 0.42 * rim)[:, None] + red * (0.42 * rim)[:, None]
    return C, R - 0.20 * m


PAINT[SEED] = burn


def leather(b, R, n0, length=0.470, wide=57.0, rows=13, cols=31):
    """The leather apron over the front of the coat: a stiff hide that lies on its folds and moves with it (R: the coat's skirt, whose pieces of
    cloth are the chunks from n0 on)."""
    from scipy.ndimage import gaussian_filter1d, maximum_filter1d
    from scipy.spatial import cKDTree
    cs = b.g.chunks["cloth"][n0:]
    P = np.concatenate([c["pos"] for c in cs]).astype(float) / b.s
    J, W = np.concatenate([c["joints"] for c in cs]), np.concatenate([c["weights"] for c in cs]).astype(float)
    tree = cKDTree(P)
    y0 = float(R[0, :, 1].mean())
    zc = float((R[4, :, 2].max() + R[4, :, 2].min()) / 2)
    fine = np.radians(np.linspace(-80, 80, 161))
    u = np.linspace(-1, 1, cols)
    yy = R[:, :, 1].mean(1)[::-1]
    out, seat = np.zeros((rows, cols, 3)), np.zeros((rows, cols, 3))
    env = []
    for i in range(len(R)):                                                 # how far the coat stands off all round its front, row by row
        a, r = np.arctan2(R[i, :, 0], R[i, :, 2] - zc), np.hypot(R[i, :, 0], R[i, :, 2] - zc)
        half, e = R.shape[1] // 2, np.full((2, len(fine)), np.nan)
        for m, on in enumerate((slice(0, half - 6), slice(half + 6, None))):        # (its two fronts lap over each other at the waist and part further down)
            o = np.argsort(a[on])
            q, x = a[on][o], r[on][o]
            m_ = (fine >= q[0]) & (fine <= q[-1])
            e[m, m_] = np.interp(fine[m_], q, x)
        top = np.fmax(e[0], e[1])
        env.append(np.interp(fine, fine[~np.isnan(top)], top[~np.isnan(top)]))
    env = np.array(env)
    lie = gaussian_filter1d(maximum_filter1d(env, 21, axis=1, mode="nearest"), 7.0, axis=1, mode="nearest")
    lie = np.maximum(lie, env)
    at = lambda M, y, q: np.array([np.interp(v, fine, [np.interp(h, yy, M[::-1, c]) for c in range(M.shape[1])]) for h, v in zip(y, q)])
    for i in range(rows):
        s = i / (rows - 1)
        q = np.radians(u * wide * (0.90 + 0.10 * s))
        y = y0 - length * s + 0.055 * np.abs(u) ** 5 * s ** 3               # rounded corners
        r, e = at(lie, y, q), at(env, y, q)
        o = 0.0075 + 0.0060 * min(1.0, s * 5.0)
        out[i] = np.stack([np.sin(q) * (r + o), y, zc + np.cos(q) * (r + o)], 1)
        seat[i] = np.stack([np.sin(q) * e, y, zc + np.cos(q) * e], 1)
    k = tree.query(seat.reshape(-1, 3))[1]
    w = np.zeros((len(k), len(b.sk.names)))
    for c in range(J.shape[1]):
        np.add.at(w, (np.arange(len(k)), J[k, c]), W[k, c])
    w = w.reshape(rows, cols, -1)
    for _ in range(3):                                                      # it bridges the opening of the coat
        w[:, 1:-1] = (w[:, :-2] + 2 * w[:, 1:-1] + w[:, 2:]) / 4
    out[:2] = b.under_belt(out[:2], room=0.0035)
    for c in cs:                                                            # what it covers of the coat is left out: the fronts of a coat that part come through any apron
        q = c["pos"].astype(float).reshape(-1, 3, 3).mean(1) / b.s
        a = np.degrees(np.arctan2(q[:, 0], q[:, 2] - zc))
        f = np.abs(a) / wide
        end = y0 - length + 0.055 * np.minimum(f, 1.0) ** 5 + 0.018 + 0.034 * np.clip(f / 0.25, 0, 1)
        keep = np.repeat(~((f < 0.86) & (q[:, 1] < y0 - 0.045) & (q[:, 1] > end)), 3)
        for n, v in c.items():
            if isinstance(v, np.ndarray) and len(v) == len(keep):
                c[n] = v[keep]
    names, pts, ww = b.sk.cloth["coat"]                                     # the legs stay behind it as they do behind the coat (cloth_anim)
    b.sk.cloth["coat"] = names, np.concatenate([pts, out[::2, ::2].reshape(-1, 3) * b.s]), np.concatenate([ww, w[::2, ::2].reshape(-1, w.shape[-1])])
    H_, HF = "apron_hide", "apron_hide_fold"
    b.grid(out, H_, thick=0.0055, W=w, out=(0, y0 - 0.2, zc), edge=HF, rim=0.35, inner=HF,
           colors=lambda i, j: HF if j in (0, cols - 2) or i == rows - 2 else H_)
    # a pocket on his left thigh with a hem, and what an engineer carries in it: a folding rule and a pair of pliers
    c0 = v3(0, 0, zc)
    away = lambda q, d: q + d * (lambda n: n / np.linalg.norm(n, axis=-1, keepdims=True))((q - c0) * (1.0, 0.0, 1.0))
    i0, i1, j0, j1 = 3, 7, 19, 25
    b.grid(away(out[i0:i1 + 1, j0:j1 + 1], 0.0065), H_, thick=0.0045, W=w[i0:i1 + 1, j0:j1 + 1], out=(0, y0 - 0.2, zc), edge=HF, rim=0.4, inner=HF, colors=lambda i, j: HF if i == 0 else H_)
    for j, wide_, up, col, end in ((21, 0.020, 0.052, "wood", "brass_shell"), (23, 0.013, 0.066, "rubber_red", "rubber_red_fold")):
        a, e = away(out[i0 + 1, j], 0.0060), away(out[i0 - 1, j], 0.0085)
        d = normalize(e - a)
        n = normalize((a - c0) * (1.0, 0.0, 1.0))
        F = np.column_stack([normalize(np.cross(d, n)), d, normalize(np.cross(np.cross(d, n), d))])
        m = out[i0, j] + n * 0.0075
        with rigid_parts(b, w[i0, j]):
            for q, size, c in ((m + d * (up / 2 - 0.012), (wide_, up, 0.0060), col), (m + d * (up - 0.012), (wide_ + 0.002, 0.007, 0.0075), end)):
                b.rbox(q, size, c, "hips", bevel=0.0015, rot=F)
            if j == 23:                                                     # (the other leg of the pliers)
                b.rbox(m + d * (up / 2 - 0.014) + F[:, 0] * 0.016, (0.010, up * 0.92, 0.0060), col, "hips", bevel=0.0015, rot=F @ rot_z(math.radians(9)))
    return out


def build_strahl():
    at = lambda z: (-0.245, 0.87, z)                                        # (a place on the lance, as further bones are given)
    sk = make_skeleton(scale=S, build=BUILD, extra=[("fork", "weapon", at(FORK)), ("spike", "weapon", at(SPIKE)), ("arc_fork", "weapon", at(FORK))])
    sk.static |= {"fork", "spike", "arc_fork"}
    sk.loose = {"coat": {"shape": (52.0, 22.0), "drag": 1.0, "damp": 4.4, "flutter": 0.22, "cone": (54, 50, 0.5), "clear": 0.026}}      # rubber and hide are heavy
    b = Body(sk, scale=S, hi=True)
    N, NF, NW, H_, HF, RED, RF = "rubber_coat", "rubber_coat_fold", "rubber_coat_worn", "apron_hide", "apron_hide_fold", "rubber_red", "rubber_red_fold"
    b.human(muscle=0.30, weight=-0.42, ideal=0.35, age=0.74, face=FACE, arm=1.02, leg=1.0, width=1.0, depth=0.98, hand=1.22, neck=1.0, loose=1.16, sleeves=1.10,
            folds=("heavy", "heavy"), fingers="LR")
    sk.slide, sk.ways = 0.16 * S, (1.0,)                                    # his left hand slides on the shaft; both thumbs point to the fork
    b.torso(N, N, NF, neckline=0.094, rise=0.01)
    b.limbs(N, N, RED, "trousers", "trousers", "rubber", boot_top=0.42, boot="jack", worn=True, sole=RF, tread_r=1.08)
    # a broad belt; the coat to the calves; over it the leather apron
    b.belt(0.985, 1.070, 0.017, H_)
    n0 = len(b.g.chunks["cloth"])
    R = b.coat(N, length=0.775, flare=0.120, folds=10, depth=0.044, lining=NF, hem=NW, opening=0.12, back=0.05, seed=17, hem_rows=1, thick=0.006)
    leather(b, R, n0)
    # buttoned to the neck, two rows of buttons; a high stiff collar over a grey jersey
    b.collar("grey", h=0.048, gap=0.005, under=True)
    b.collar(N, h=0.088, gap=0.020, front=0.30, thick=0.0075, lining=NW, slope=0.017, piping=NW)
    for sx in (1, -1):
        for y, j in ((1.105, "spine"), (1.180, "spine"), (1.255, "chest"), (1.405, "chest")):
            b.button(sx * 0.052, y, "brass_shell", j, 0.0120, inflate=0.003)
    # the harness that carries the coils: over both shoulders down to the belt, and a strap across
    for sx in (1, -1):
        torso_strap(b, sx * 0.122, 1.47, sx * 0.098, 1.055, 0.046, H_, inflate=0.0125, thick=0.0070)
        p, F = b.on(sx * 0.1085, 1.255, 1, 0.0205)
        b.rbox(p, (0.058, 0.044, 0.0065), "brass_shell", "chest", "metal", bevel=0.0025, rot=F)
        b.rbox(p + F @ v3(0, 0, 0.0025), (0.040, 0.026, 0.0065), HF, "chest", bevel=0.002, rot=F)
        b.rbox(p + F @ v3(0, 0, 0.0050), (0.0055, 0.036, 0.0050), "brass_shell", "chest", "metal", bevel=0.0015, rot=F)
    q = [b.on(x, 1.335, 1, 0.0165)[0] for x in np.linspace(-0.112, 0.112, 9)]
    b.strap(q, 0.040, 0.0065, H_, "chest", outs=[b.on((a[0] + c[0]) / 2, 1.335, 1, 0.0)[1][:, 2] for a, c in zip(q, q[1:])])
    p, F = b.on(0.0, 1.335, 1, 0.0215)
    b.revolve(p, F[:, 2], [(0.0305, -0.002), (0.0315, 0.002), (0.029, 0.0055), (0.0, 0.0060)], HF, "chest", segs=24)
    gear(b, p + F[:, 2] * 0.0055, F[:, 2], F[:, 1], "chest", r=0.0235, color="brass_shell")
    buckle(b, 1.028, "brass_shell", "spine", 0.0245, w=0.088, h=0.070)
    for s in "LR":                                                          # gauntlets to the elbow
        gauntlet(b, s, RED, RF, t0=0.20, flare=1.42)
        b.limb_band(s, "forearm", 0.80, 0.90, "brown_dark", gap=0.0085, lip=0.003)
    with rigid_parts(b):
        zc, e, out = pack(b)
    # his head: shaven, grey, the goggles pushed up on his brow, the burn on his right cheek
    b.face(dict(skin=(206, 164, 142), lips=(146, 98, 88), brows=(150, 146, 141), hair=(158, 156, 152), iris=(146, 168, 184), lines=0.95, tired=0.62, brow_w=1.05, brow_tilt=0.003,
                blush=0.22, stubble=0.22, stubble_col=(150, 146, 142), recede=0.85, dirt=0.05, seed=SEED),
           mood={"browDown": 0.42, "eyeSquint": 0.18, "mouthPress": 0.42, "noseSneer": 0.10}, lash=0.35)
    h = b.hair("hair_grey", hi="hair_grey", lo="hair_grey_lo", seed=41)       # iron grey, combed back flat
    line = h.belt(0.060, -0.034)
    h.under(line, 0.026, 0.003, over=0.014)
    h.cap(h=0.0050, color="hair_grey_lo")
    h.crop(count=300, length=0.021, h=0.0058, flow=lambda a, e: (0.8 if a > 0 else -0.8, -0.62), width=0.0112, lift=0.45, tip=0.25, keep=lambda a, e: abs(a) > 52 or e < 24,
           colors=lambda a, e: "hair_grey" if h.rng.random() < 0.5 else "hair_grey_lo")
    h.comb_back(count=30, layers=5, spread=62.0, h=0.0095, width=0.0135, to=22.0, colors=lambda a, e: ("hair_grey", "hair_grey_lo", "hair_grey_hi")[int(h.rng.choice(3, p=(0.5, 0.38, 0.12)))])
    goggles(b, h, line, color="black", rim="brass_shell", lens="lens_blue", x=0.0365, r=0.0295, up=0.34)
    with rigid_parts(b):
        lance(b)
    cable_anim.fit_cable(b, sk, e, out, PLUG, PLUG_WAY, CABLE_R)
    # the corners of the coils, seen from the chest (figure of 1.85 m): on them he lies when he lies on his back (finisher_rig)
    sk.hump = "chest", [(x, y, z) for x in (-0.184, 0.184) for y, z in ((-0.270, -0.330), (-0.200, -0.376), (0.220, -0.376), (0.290, -0.330))]
    return sk, b.g


def strahl_anims():
    import moves_strahl
    return moves_strahl.clips()
