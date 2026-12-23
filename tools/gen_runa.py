"""Runa Lind, "the Owl": the Directorate's best tower sniper, until they told her to shoot the woman at the microphone. Her
body (the cloak of feathers cut from sacking, the hood with its two tufts, the long scoped rifle with 41 notches in the
stock) and all her moves. The cloak hangs from the chains cape_a1 ... cape_d3 and swings by itself (tools/cloth_anim.py);
every feather bends with the cloth it is sewn to."""
import math

import numpy as np

import faces
import gen_characters as C
import glb
import people
from fighter_parts import PAINT, grounded, lunge, ring, scaled_roots, torso
from gen_characters import (DOUBLE_EDGE, LEGS_NEUTRAL, LEGS_SQUAT, Body, breathe_overlay, buckle, diamond, edged, make_skeleton, merge, outfit, place, pouch,
                            run_overlay, sect, weapon_origin)
from gen_roster import fix_getup2
from glb import Anim, normalize, v3
from hair import direction

S = 0.95
MUZZLE_PT = (-0.245, 0.905, 1.105)          # the muzzle of her rifle, from the hand on the wrist of the stock
FACE = {"head/head-oval": 0.5, "head/head-fat-decr": 0.5, "cheek/l-cheek-bones-incr": 1.0, "cheek/l-cheek-volume-decr": 0.5, "nose/nose-scale-horiz-decr": 0.4,
        "nose/nose-scale-vert-decr": 0.15, "nose/nose-point-up": 0.2, "eyes/l-eye-scale-incr": 0.7, "eyes/l-eye-corner2-up": 0.5, "mouth/mouth-upperlip-volume-incr": 0.25,
        "chin/chin-width-decr": 0.3, "chin/chin-triangle": 0.2, "eyebrows/eyebrows-angle-up": 0.4}


def war_paint(f, C_, R):
    """A dark smear across the eyes, like an owl's mask, with streaks running down from it."""
    x, y = f.p[:, 0], f.p[:, 1]
    k = f.k
    ax = np.abs(x)
    n = faces.fbm(f.p, 60, 5) - 0.5
    e = 0.0135 + 0.010 * faces.smooth(ax / k, 0.018, 0.055)
    m = 1 - faces.smooth(np.abs((y - f.ey) / k - 0.10 * (ax / k - 0.030) - 0.001) + 0.010 * n, e - 0.004, e + 0.0035)
    m *= faces.smooth(f.p[:, 2], 0.0, 0.02) * (1 - faces.smooth(ax / k, 0.066, 0.080))
    for a, w, L in ((0.028, 0.0028, 0.030), (0.040, 0.0022, 0.021), (-0.030, 0.0026, 0.024), (-0.022, 0.0020, 0.034)):
        s = np.exp(-(((x / k - a) + 0.0016 * np.sin(y / k * 160)) / w) ** 2) * (y < f.ey) * (1 - faces.smooth((f.ey - y) / k, L * 0.55, L))
        m = np.maximum(m, s * 0.85)
    m = np.clip(m, 0, 1) * (0.80 + 0.35 * faces.noise(f.p, 420, 3))
    m = np.clip(m, 0, 0.94)[:, None]
    return C_ * (1 - m) + np.array([0.012, 0.011, 0.013]) * m, R + 0.12 * m[:, 0]


PAINT[209] = war_paint


class Plumage:
    """Collects feathers and adds them to the body as one mesh per colour. A feather is a strip of cloth cut like one: a
    rounded blade, bent a little, a ridge down its middle, a dark tip. 16 triangles, twice as many if its back shows."""

    ROWS = ((0.0, 0.58), (0.30, 0.98), (0.62, 1.0), (0.86, 0.78), (1.0, 0.14))

    def __init__(self, b, seed=4):
        self.b, self.g, self.sets, self.n = b, np.random.default_rng(seed), {}, 0

    def add(self, p, down, out, ln, w, color, tip, weights, back=False):
        """back: it stands off so that its back can be seen. weights(t) -> the share of every bone at the place t (0 root .. 1 tip) along it."""
        down, out = normalize(v3(down)), normalize(v3(out))
        side = normalize(np.cross(down, out))
        out = np.cross(side, down)
        curl = self.g.uniform(0.002, 0.020)
        twist = self.g.uniform(-0.10, 0.10)
        P, W = [], []
        for t, k in self.ROWS:
            c = v3(p) + down * ln * t + out * (0.004 + curl * t * t)
            s = normalize(side + out * twist * t)
            P.append([c - s * w * 0.5 * k, c + out * 0.0045 * k, c + s * w * 0.5 * k])
            W.append(weights(t))
        P = np.array(P)
        N = np.zeros_like(P)
        for i in range(len(P)):
            a, z = P[max(i - 1, 0)], P[min(i + 1, len(P) - 1)]
            for j in range(3):
                n = np.cross(z[j] - a[j], P[i, 2] - P[i, 0])
                n = n / max(np.linalg.norm(n), 1e-9)
                n = n if n @ out > 0 else -n
                N[i, j] = normalize(n + side * (j - 1) * 0.42)
        for face in (1, -1) if back else (1,):
            for i in range(len(P) - 1):
                pos, nrm, wgt = self.sets.setdefault(tip if i >= 2 else color, ([], [], []))
                for j in range(2):
                    q = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
                    if (np.cross(P[q[1]] - P[q[0]], P[q[2]] - P[q[0]]) @ out > 0) != (face > 0):
                        q = q[::-1]
                    for c in (0, 1, 2, 0, 2, 3):
                        pos.append(P[q[c]] - (0 if face > 0 else 0.0016) * out)
                        nrm.append(N[q[c]] * face)
                        wgt.append(W[q[c][0]])
        self.n += 1

    def done(self):
        for col, (p, n, w) in self.sets.items():
            self.b.g.add_mesh("cloth", np.array(p) * self.b.s, np.array(n), glb.pal_uv(col), np.array(w))
        self.sets = {}


def owl_rifle(b):
    """Her rifle: the regime's scoped rifle with a bayonet, rags round the barrel, tally marks cut in the stock."""
    lathe = b.lathe

    def dim(base, ax, prof, color, joint, mat="cloth", **kw):
        if color == "glow_red":
            color, mat = "lens_amber", "metal"
        lathe(base, ax, prof, color, joint, mat, **kw)
    b.lathe = dim
    try:
        C.sniper_rifle(b)
    finally:
        b.lathe = lathe
    o = weapon_origin(b)
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    X, Y = (1, 0, 0), (0, 1, 0)
    b.rbox(W(0.93, 0, 0.004), (0.022, 0.026, 0.070), "steel_dark", "weapon", "metal", bevel=0.006)         # bayonet
    b.rbox(W(0.972, 0, 0.016), (0.013, 0.060, 0.011), "steel_dark", "weapon", "metal", bevel=0.004)
    rings = [place(o, z, diamond(w, th, cu=0.002), u=Y, v=X) for z, w, th in ((0.978, 0.034, 0.0085), (1.19, 0.028, 0.0070))]
    rings.append([W(1.29, 0, 0.002)] * len(rings[0]))
    b.loft(rings, "steel", "weapon", "metal", smooth=False, cap0=True, colors=edged("steel", DOUBLE_EDGE))
    O = outfit("runa")
    for z, col, k in ((0.60, O("canvas_owl"), 0), (0.66, O("canvas_owl_dark"), 1), (0.72, O("red"), 2)):
        b.loft([place(o, z + dz, sect(w, h, 2.4, 10, cv=0.034), u=X, v=Y) for dz, w, h in ((-0.026, 0.026, 0.028), (-0.022, 0.036, 0.040), (0.020, 0.036, 0.039), (0.026, 0.026, 0.028))], col,
               "weapon", cap0=True, cap1=True, subdiv=0)
        b.strap([W(z, 0, 0.018), W(z - 0.006, 0.006, -0.040), W(z - 0.020, 0.010, -0.090 - 0.02 * k)], 0.030, 0.004, col, "weapon", outs=[X], widths=[0.022, 0.030, 0.020])
    # tally marks on both sides of the butt: groups of five, some of them scratched out
    for sx in (1, -1):
        for i in range(12):
            z = -0.355 + 0.0115 * i + 0.006 * (i // 4)
            b.seg(W(z, sx * 0.0272, -0.010), W(z + 0.002, sx * 0.0272, -0.052), 0.0026, 0.0016, "paint_cream", "weapon", out=(sx, 0, 0), bevel=0.0)
        for k in range(3):
            z = -0.355 + (0.0115 * 4 + 0.006) * k
            b.seg(W(z - 0.006, sx * 0.0276, -0.046), W(z + 0.040, sx * 0.0276, -0.016), 0.0032, 0.0016, "red", "weapon", out=(sx, 0, 0), bevel=0.0)


def build_runa():
    sk = make_skeleton(scale=S, extra=[("muzzle", "weapon", MUZZLE_PT)], build="woman")
    sk.static.add("muzzle")
    sk.aims = True                          # what she looks at through the scope is what she hits
    sk.loose = {"cape": {"drag": 1.05, "flutter": 0.30, "shape": (34.0, 14.0, 8.0)}}      # sacking and feathers weigh something
    b = Body(sk, scale=S, hi=True)
    K = outfit("runa")
    O, OD, OL, B2, RED, RD = K("canvas_owl"), K("canvas_owl_dark"), K("canvas_owl_light"), K("brown_dark"), K("red"), K("red_dark")
    b.human(sex="female", muscle=0.45, weight=-0.45, ideal=0.55, age=0.18, face=FACE, loose=1.15, folds=("work", "work"))
    b.torso(B2, B2, B2, neckline=0.084)
    b.limbs(OD, OD, "leather", "charcoal", "charcoal", "brown_dark", boot_top=0.42, boot="laced", laces="black", worn=True, cuff=B2)
    b.belt(1.0, 1.050, 0.012, "leather")
    b.tunic(B2, length=0.15, flare=0.02, folds=7, seed=5)
    buckle(b, 1.025, "steel", "spine", 0.018)
    for sx in (1, -1):
        pouch(b, sx * 0.112, 1.0, "leather", "spine", 0.016, w=0.060, h=0.060, d=0.034, flap="brown_dark")
    for s in ("L", "R"):
        b.knee_patch(s, "leather")
        b.limb_band(s, "forearm", 0.34, 0.95, B2, gap=0.005, lip=0.004)
        for t in (0.42, 0.58, 0.74, 0.88):
            b.limb_band(s, "forearm", t, t + 0.022, "leather", gap=0.0085, lip=0.002)
    for y, j in ((1.10, "spine"), (1.17, "spine"), (1.24, "chest"), (1.31, "chest"), (1.38, "chest")):       # the jerkin is laced
        for sx in (1, -1):
            p, R = b.on(sx * 0.018, y, 1, 0.003)
            b.ball(p, (0.0045, 0.0045, 0.002), "steel", j, "metal", rings=2, segs=6)
        p0, R0 = b.on(-0.018, y, 1, 0.0045)
        p1, R1 = b.on(0.018, y + 0.034, 1, 0.0045)
        b.seg(p0, p1, 0.005, 0.0025, OL, j, out=(0, 0, 1), bevel=0.0)
        p0, R0 = b.on(0.018, y, 1, 0.0055)
        p1, R1 = b.on(-0.018, y + 0.034, 1, 0.0055)
        b.seg(p0, p1, 0.005, 0.0025, OL, j, out=(0, 0, 1), bevel=0.0)
    C.bandolier(b, 0.108, 1.46, -0.140, 1.06, color="leather", loops="brown_dark", tips="bronze", n=8, inflate=0.012, t0=0.16, t1=0.86)
    # snares and a coil of trip wire on the belt
    q = b.ts.point(math.radians(20), 0.955, 0.050)
    for k in range(4):
        ring(b, q + v3(0.003 * k, -0.02 - 0.004 * k, 0.004 * (k % 2)), (1, 0.05 * k, 0.25), 0.052 + 0.003 * (k % 3), 0.0024, "steel", "hips", segs=20, sides=5)
    b.strap([q + v3(0.004, 0.045, 0), q + v3(0.012, 0.02, 0.0), q + v3(0.004, -0.004, 0)], 0.020, 0.006, "leather", "hips", outs=[(1, 0, 0.2)] * 2)
    # a red scarf, and over the shoulders the cloak of feathers cut from sacking
    b.scarf(RED, top=1.552, dark=RD, thick=0.032, spread=0.046, dip=0.022, gap=0.008, folds=3, amount=0.006, seed=7)
    cols = (O, OD, OL)
    Cp = b.cape(OD, length=0.94, spread=104.0, flare=0.085, folds=8, depth=0.030, lining="black", seed=13, over=0.150, start=0.010, ragged=0.030)
    CW = b.cape_weights
    nr, nc = Cp.shape[:2]
    g = np.random.default_rng(4)
    F = Plumage(b)
    names = sk.names
    solid = {}

    def fixed(joint):
        if joint not in solid:
            w = np.zeros(len(names))
            w[names.index(joint)] = 1
            solid[joint] = lambda t: w
        return solid[joint]
    fig = lambda q: v3(q[0], float(people.mannequin_y(q[1])), q[2])
    for r in range(nr - 3, 0, -1):                       # rows of feathers from the hem up, so that they overlap
        step = 3
        for j in range((r * 2) % 3, nc, step):
            q = Cp[r, j]
            up = Cp[max(r - 1, 0), j]
            dn = Cp[min(r + 1, nr - 1), j]
            tan = Cp[r, min(j + 1, nc - 1)] - Cp[r, max(j - 1, 0)]
            d = normalize(dn - up)
            nn = np.cross(tan, d)
            nn = normalize(nn if nn @ v3(q[0], 0.3, q[2]) > 0 else -nn)
            L = (0.096 if r < 6 else 0.140) * g.uniform(0.88, 1.15)
            w = min(max(float(np.linalg.norm(tan)) * 1.85, 0.034), 0.086)
            c = [O, OL, O, OD][(j // step + r * 3 + int(g.integers(0, 2))) % 4]
            tip = OD if c != OD else "charcoal"
            if r in (4, 5) and (j // 2) % 3 == 0:
                c, tip = OL, "charcoal"
            drop = max(float(np.linalg.norm(dn - up)) * 0.5, 0.02)          # from one row of the cloth to the next

            def along(t, r=r, j=j, L=L, drop=drop):
                x = min(r + t * L / drop, nr - 1.0)
                i = int(x)
                f = x - i
                return CW[i, j] * (1 - f) + CW[min(i + 1, nr - 1), j] * f
            F.add(q + nn * 0.004, d, nn, L, w, c, tip, along, back=r >= nr - 5 or j < 3 or j >= nc - 3)
    # head: thirty, sharp cheekbones, amber eyes in a smear of soot, a fair fringe under the hood
    b.face(dict(skin=(232, 188, 162), lips=(178, 104, 96), lip_k=0.9, brows=(150, 128, 96), hair=(196, 178, 146), iris=(206, 142, 40), brow_w=0.85, brow_tilt=0.006, blush=0.4, lash=1.0, liner=0.6,
                lines=0.05, tired=0.2, dirt=0.18, freckles=24, seed=209),
           mood={"browDown": 0.36, "eyeSquint": 0.12, "mouthPress": 0.10}, lash=1.0)
    h = b.hair("hair_fair", seed=17)
    h.cap(h=0.005)
    for i, a in enumerate(np.linspace(-36, 40, 15)):       # fringe
        p0 = h.skull.at(direction(a, float(h.line(a)) + 9 + 2 * (i % 2)), 0.004)[0]
        s = 1 if a > -6 else -1
        h.lock(h.fall(p0, normalize(v3(s * 0.6, 0.35, 0.6)), 0.070 + 0.0009 * abs(a) + g.uniform(-0.006, 0.008), n=8, weight=4.6, clear=0.0040 + 0.0016 * (i % 3)), g.uniform(0.015, 0.020), thick=0.003,
               soft=0.45, taper=(0.6, 1.0, 0.08))
    for sx in (1, -1):                                       # long locks in front of the ears, down over the scarf
        for a, L, w in ((46, 0.190, 0.019), (55, 0.215, 0.021)):
            p0 = h.skull.at(direction(sx * a, float(h.line(a)) + 6), 0.004)[0]
            h.lock(h.fall(p0, (sx * 0.7, 0.0, 0.5), L, n=10, weight=5.0, clear=0.006, wave=0.006, phase=a + sx), w, thick=0.004, soft=0.4, taper=(0.5, 1.0, 0.05))
    Hd = C.hood(b, OD, [(1.50, 20), (1.56, 28), (1.60, 40), (1.65, 54), (1.70, 57), (1.735, 52), (1.757, 42), (1.766, 32), (1.7705, 16), (1.790, 0)], gap=0.026, thick=0.008, folds=0.007,
                peak=0.040, seed=6, lining="black", flare=0.030)
    n = Hd.shape[1] - 1
    top = Hd.shape[0] - 1
    piv = v3(0, float(people.mannequin_y(sk.gpos["head"][1] / S)), 0)
    head = fixed("head")
    k = 0
    for r in range(0, top - 1):                             # feathers on the hood
        for j in range((r * 2) % 3, n, 3):
            p = Hd[r, j]
            q = Hd[min(r + 1, top), j] - Hd[max(r - 1, 0), j]
            if np.linalg.norm(q) < 1e-6:
                continue
            dn = -normalize(q) if q[1] > 0 else normalize(q)
            o = np.cross(Hd[r, j + 1] - Hd[r, j - 1 if j else j], q)
            if np.linalg.norm(o) < 1e-9:
                continue
            o = normalize(o if o @ (p - v3(0, 1.66, -0.02)) > 0 else -o)
            c = [O, OL, O, OD][(j // 3 + r * 3) % 4]
            F.add(p + o * 0.003, dn, o, 0.070 * g.uniform(0.85, 1.2), 0.045, c, OD if c != OD else "charcoal", head, back=r < 2 or j < 2 or j >= n - 2)
            k += 1
    for sx in (1, -1):                                       # the two tufts of an eagle owl
        base = v3(sx * 0.080, 1.842, 0.040)
        for i in range(7):
            d = normalize(v3(sx * (0.62 + 0.10 * (i % 3)), 0.85 - 0.06 * i, -0.30 - 0.10 * (i % 4)))
            F.add(base + v3(sx * 0.004 * (i % 3), -0.010 - 0.004 * i, -0.012 * (i - 3)), d, normalize(v3(sx * 0.3, 0.35, 0.9)), 0.090 + 0.008 * (i % 3), 0.028, (O, OL, OD)[i % 3], "charcoal", head, back=True)
    print("feathers", F.n)
    F.done()
    owl_rifle(b)
    return sk, b.g


# ---------------------------------------------------------------------------
# Her moves
# ---------------------------------------------------------------------------

GRIP = 0.40                                 # where the left hand holds the fore-end
ON, OFF = {"ikL": (1, GRIP, 0)}, {"ikL": (0, GRIP, 0)}


def at(yaw, pitch, roll=0.0, turn=0.0):
    """Where the rifle points (degrees: yaw to her left, pitch down) with the hips turned by `turn`."""
    return {"weapon@aim": (yaw - turn, pitch, roll)}


def tilted(turn, tilt, roll=0.0):
    """Angles of hips that are turned by `turn` about the body's own axis and then tilt forward as a whole."""
    R = glb.rot_x(math.radians(tilt)) @ glb.rot_z(math.radians(roll)) @ glb.rot_y(math.radians(turn))
    x = math.asin(max(-1.0, min(1.0, -R[1, 2])))
    return tuple(math.degrees(a) for a in (x, math.atan2(R[0, 2], R[2, 2]), math.atan2(R[1, 0], R[1, 1])))


TURN = -46                                  # how far she turns her side to whoever she aims at
SHOULDERED = {                              # the eye 5 cm behind the scope, the butt in the shoulder (solved once from the skeleton)
    "spine": (4.7, -9.3, 0), "chest": (1.6, -11.3, 0), "neck": (26, 34, 7), "head": (-16, 38, 9),
    "upperarm_R": (-49, 92, -44), "forearm_R": (-82, 0, 0), "hand_R": (0, 0, 0), "ikL": (1, 0.40, 0)}


def aim(yaw=0.0, pitch=0.0, front=36, knee=44, back=26, kback=32, drop=0.12, z=0.0):
    """Taking aim, standing."""
    return merge(lunge(front, knee, back, kback, turn=TURN), SHOULDERED, at(yaw, pitch, 0, TURN), {"root": (0, -drop, z), "hips": (0, TURN, 0)})


def kneel(yaw=0.0, pitch=0.0, z=0.0):
    """Taking aim on one knee."""
    return merge(aim(yaw, pitch), lunge(86, 88, 2, 92, turn=TURN, spread=7), {"root": (0, -0.42, z)})


def kick(pose, k=1.0, yaw=0.0, pitch=0.0):
    """The rifle kicks: pose with the shoulder thrown back and the muzzle up."""
    r = pose["root"]
    return merge(pose, at(yaw - 3 * k, pitch - 10 * k, 0, TURN), {"root": (r[0], r[1] + 0.01, r[2] - 0.05 * k), "spine": (4.7 - 9 * k, -9.3 - 5 * k, 0),
                                                                     "forearm_R": (-82 - 13 * k, 0, 0), "head": (-16 - 4 * k, 38, 9), "neck": (26 - 5 * k, 34, 7)})


def bolt(pose, yaw=0.0, pitch=0.0):
    """Working the bolt: the rifle tips over a little, the hand comes off the grip."""
    return merge(pose, at(yaw - 6, pitch - 3, -26, TURN), {"upperarm_R": (-40, 84, -46), "forearm_R": (-94, 0, 0), "head": (-10, 36, 5), "neck": (22, 33, 5)})


def shot(a, h, pose, k=1.0, yaw=0.0, pitch=0.0, reload=True, settle=0.24):
    """Keys of a shot at the time h out of `pose` (which has to be reached by then)."""
    a.key(h - 0.015, pose, "smooth")
    a.key(h + 0.035, kick(pose, k, yaw, pitch), "snap")
    if reload:
        a.key(h + 0.035 + settle * 0.42, bolt(pose, yaw, pitch), "out")
        a.key(h + 0.035 + settle, pose, "smooth")


STANCE = merge(lunge(20, 24, 14, 26, turn=-24, spread=7), ON, {      # low ready: the muzzle a little down, eyes over the scope
    "root": (0, -0.05, 0), "hips": (0, -24, 0), "spine": (8, -2, 0), "chest": (0, 0, 0), "neck": (2, 12, 0), "head": (2, 14, 0),
    "upperarm_R": (-8, 0, -26), "forearm_R": (-78, 0, 0), "hand_R": (0, 0, 0), "weapon@aim": (28, 16, 0),
    "upperarm_L": (-30, 0, 20), "forearm_L": (-50, 0, 0), "hand_L": (0, 0, 0), "openL": (0, 0, 0)})
CARRY = merge(OFF, {"upperarm_R": (16, 0, -18), "forearm_R": (-36, 0, 0), "weapon@aim": (-6, -26, 0)})       # the rifle in her right hand alone


def runa_anims():
    A = []
    S_ = STANCE

    # every now and then her head snaps round and rests there, like an owl's
    a = Anim("idle", 5.2, S_, loop=True)
    look = {"neck": (0, 34, 0), "head": (-2, 34, 4)}
    a.key(0.0, S_)
    a.key(1.90, S_, "smooth")
    a.key(2.06, look, "snap")
    a.key(3.10, look, "smooth")
    a.key(3.24, {"neck": (2, -8, 0), "head": (0, -10, -5)}, "snap")
    a.key(4.10, {"neck": (2, -8, 0), "head": (0, -10, -5)}, "smooth")
    a.key(4.30, S_, "snap")
    a.key(5.2, S_, "smooth")
    a.overlay(breathe_overlay(2.6, amt=1.6))
    A.append(a)

    ro = run_overlay(0.55, amp=61, knee=108, bob=0.05, arm=0, twist=7, lean=5, duty=0.23, speed=7.2)
    a = Anim("run", 0.55, merge(S_, LEGS_NEUTRAL, {
        "root": (0, -0.05, 0), "hips": (0, 0, 0), "spine": (20, 0, 0), "chest": (4, 0, 0), "neck": (0, 0, 0), "head": (-18, 0, 0),
        "upperarm_R": (12, 10, -18), "forearm_R": (-80, 0, 0), "weapon@aim": (36, -8, 0)}), loop=True)
    a.overlay(ro)
    a.overlay(lambda bone, t: (0, 3.5 * math.sin(4 * math.pi * t / 0.55), 0) if bone == "weapon@aim" else None)
    A.append(a)

    # --- light combo ----------------------------------------------------------------------------------------
    a = Anim("atk1", 0.60, S_)  # up to the shoulder, and a shot
    a.key(0.12, aim(), "out")
    shot(a, 0.15, aim())
    a.key(0.60, S_)
    a.hit(0.15)
    A.append(a)

    a = Anim("atk2", 0.66, S_)  # a long step, lower, and the next one
    low = aim(front=60, knee=68, back=32, kback=30, drop=0.20, z=0.06)
    a.key(0.13, merge(low, at(4, 8, 0, TURN)), "out")
    shot(a, 0.19, low)
    a.key(0.66, S_)
    a.hit(0.19)
    A.append(a)

    a = Anim("atk3", 0.62, S_)  # too close: the bayonet from right to left
    a.key(0.11, merge(lunge(40, 48, 20, 34, turn=-44), torso(-44, 8, -30, (0, -0.12, 0.0)), at(-98, 0, 40, -44), ON, {
        "upperarm_R": (14, 0, -38), "forearm_R": (-74, 0, 0)}), "out")
    a.key(0.165, merge(torso(-10, 11, 0, (0, -0.15, 0.06)), at(-18, 2, 50, -10), {"upperarm_R": (-26, 20, -30), "forearm_R": (-58, 0, 0)}), "lin")
    a.key(0.22, merge(lunge(58, 64, 28, 28, turn=22), torso(22, 14, 30, (0, -0.17, 0.12)), at(66, 4, 60, 22), {
        "upperarm_R": (-58, 40, -20), "forearm_R": (-40, 0, 0)}), "lin")
    a.key(0.32, merge(torso(28, 12, 32, (0, -0.16, 0.10)), at(88, 6, 60, 28)), "out")
    a.key(0.46, merge(lunge(38, 44, 20, 28, turn=0), torso(0, 9, 10, (0, -0.10, 0.05)), at(40, 4, 26, 0), {"upperarm_R": (-34, 20, -26), "forearm_R": (-62, 0, 0)}), "smooth")
    a.key(0.62, S_)
    a.hit(0.19)
    A.append(a)

    a = Anim("atk4", 0.80, S_)  # down on one knee: a shot from below that takes them off their feet
    up = kneel(pitch=-9)
    a.key(0.17, up, "out")
    shot(a, 0.24, up, 1.2, pitch=-9)
    a.key(0.80, S_)
    a.hit(0.24)
    A.append(a)

    a = Anim("atk5", 0.86, S_)  # off with both feet, backwards, and a shot out of the air
    a.key(0.09, merge(LEGS_SQUAT, torso(-30, 26, -8, (0, -0.26, 0.04)), at(0, 10, 0, -30), {"upperarm_R": (-10, 20, -28), "forearm_R": (-88, 0, 0)}), "out")
    air = merge(aim(pitch=10), {"root": (0, 0.42, -0.10), "hips": tilted(TURN, -14), "thigh_L": (-74, 40, 8), "shin_L": (70, 0, 0), "foot_L": (24, 0, 0),
                                "thigh_R": (-30, 26, -8), "shin_R": (76, 0, 0), "foot_R": (30, 0, 0)}, at(0, 14, 0, TURN))
    a.key(0.24, air, "out")
    a.key(0.275, merge(kick(air, 1.2, 0, 14), {"hips": tilted(TURN, -24)}), "snap")
    a.key(0.36, merge(air, {"root": (0, 0.26, -0.16)}), "smooth")
    a.key(0.48, merge(aim(front=58, knee=78, back=22, kback=52, drop=0.30, z=-0.12), at(0, 6, 0, TURN)), "in")
    a.key(0.60, merge(aim(front=50, knee=64, back=24, kback=44, drop=0.24, z=-0.08), at(0, 4, 0, TURN)), "smooth")
    a.key(0.86, S_)
    a.hit(0.25)
    A.append(a)

    a = Anim("atk6", 1.02, S_)  # one to the left, one to the right
    left, right = aim(front=30, knee=36, back=30, kback=30, drop=0.10), aim(front=62, knee=72, back=30, kback=36, drop=0.24, z=0.04)
    a.key(0.12, left, "out")
    shot(a, 0.17, left, 1.0, settle=0.20)
    a.key(0.46, right, "out")
    shot(a, 0.52, right, 1.1)
    a.key(1.02, S_)
    a.hit(0.17, 0.52)
    A.append(a)

    # Longwatch: she stands quite still - and then the big one
    a = Anim("atk7", 1.26, S_)
    big = aim(front=46, knee=54, back=36, kback=22, drop=0.17)
    a.key(0.14, big, "out")
    a.key(0.38, merge(big, at(0, 0.6, 0, TURN), {"spine": (6, -9.3, 0)}), "smooth")
    a.key(0.425, big, "smooth")
    a.key(0.475, merge(kick(big, 2.0), {"root": (0, -0.14, -0.16), "foot_L": (-16, 0, 0)}), "snap")
    a.key(0.66, merge(kick(big, 1.0), {"root": (0, -0.17, -0.13)}), "smooth")
    a.key(0.82, bolt(big), "smooth")
    a.key(1.26, S_)
    a.hit(0.44)
    A.append(a)

    # --- charge attacks -----------------------------------------------------------------------------------
    a = Anim("charge1", 0.88, S_)  # Talon: the bayonet from the ground up
    a.key(0.15, merge(lunge(62, 86, 20, 62, turn=26), torso(26, 30, 16, (0, -0.30, -0.02)), at(62, 46, 0, 26), ON, {
        "upperarm_R": (-34, 34, -14), "forearm_R": (-70, 0, 0)}), "out")
    a.key(0.24, merge(lunge(44, 52, 24, 34, turn=-4), torso(-4, 10, 4, (0, -0.12, 0.10)), at(20, 4, 0, -4), {
        "upperarm_R": (-62, 16, -14), "forearm_R": (-44, 0, 0)}), "lin")
    a.key(0.32, merge(lunge(24, 18, 14, 12, turn=-24, lead="R"), torso(-24, -14, -10, (0, 0.13, 0.16)), at(-12, -84, 0, -24), {
        "upperarm_R": (-116, 0, -16), "forearm_R": (-50, 0, 0), "foot_L": (24, 0, 0), "foot_R": (14, 0, 0)}), "lin")
    a.key(0.45, merge(at(-24, -104, 0, -24), {"root": (0, 0.06, 0.18)}), "out")
    a.key(0.88, S_)
    a.hit(0.27)
    A.append(a)

    # Through and Through: on one knee, half a breath out, and through all of them
    a = Anim("charge2", 1.46, S_)
    k = kneel()
    a.key(0.20, k, "out")
    a.key(0.42, merge(k, at(0.5, 1.2, 0, TURN), {"chest": (4, -11.3, 0)}), "smooth")
    a.key(0.575, merge(k, at(0, 0, 0, TURN)), "smooth")
    a.key(0.625, merge(kick(k, 1.9), {"root": (0, -0.40, -0.10)}), "snap")
    a.key(0.80, merge(kick(k, 0.8), {"root": (0, -0.42, -0.07)}), "smooth")
    a.key(0.98, bolt(k), "smooth")
    a.key(1.12, merge(k, {}), "smooth")
    a.key(1.46, S_)
    a.hit(0.59)
    A.append(a)

    # Tripwire: down, two stakes and a wire in a moment, and away from it
    a = Anim("charge3", 1.24, S_)
    a.key(0.11, merge(LEGS_SQUAT, torso(10, 34, 6, (0, -0.30, 0.0), nod=-10), CARRY, {"upperarm_L": (16, -10, 14), "forearm_L": (-62, 0, 0), "openL": (0.3, 0, 0)}), "out")
    down = merge(lunge(92, 118, 0, 104, turn=18, spread=12), torso(18, 58, 6, (0, -0.50, 0.10), nod=-14), CARRY, {
        "upperarm_L": (-74, 18, 12), "forearm_L": (-16, 0, 0), "openL": (0.6, 0, 0), "upperarm_R": (30, 0, -30), "forearm_R": (-30, 0, 0), "weapon@aim": (-20, -8, 0)})
    a.key(0.24, down, "out")
    a.key(0.36, merge(down, {"upperarm_L": (-74, -34, 4), "forearm_L": (-20, 0, 0), "openL": (0, 0, 0)}), "smooth")       # the wire from one stake to the other
    a.key(0.44, merge(LEGS_SQUAT, torso(-10, 26, -4, (0, -0.30, 0.0)), at(10, 0, 0, -10), {"upperarm_L": (-40, 0, 16), "forearm_L": (-50, 0, 0)}), "out")
    hop = merge(STANCE, torso(-24, 4, -6, (0, 0.46, -0.10)), ON, at(8, 14, 0, -24), {"thigh_L": (-66, 20, 8), "shin_L": (76, 0, 0), "foot_L": (24, 0, 0), "thigh_R": (-26, 14, -8), "shin_R": (72, 0, 0),
                                                                                     "foot_R": (30, 0, 0), "hips": tilted(-24, -12), "upperarm_R": (-20, 20, -34), "forearm_R": (-86, 0, 0)})
    a.key(0.58, hop, "out")
    a.key(0.76, merge(aim(front=60, knee=80, back=22, kback=54, drop=0.32, z=-0.10), at(0, 8, 0, TURN)), "in")
    a.key(0.90, aim(front=44, knee=54, back=24, kback=40, drop=0.18, z=-0.06), "smooth")
    a.key(1.24, S_)
    a.hit(0.36)
    A.append(a)

    # Marked: the first shot is hers. Then the call of an owl - and all the others know whom she means
    a = Anim("charge4", 1.52, S_)
    p = aim(front=40, knee=48)
    a.key(0.15, p, "out")
    a.key(0.225, p, "smooth")
    a.key(0.275, kick(p, 1.2), "snap")
    a.key(0.42, merge(STANCE, CARRY, {"upperarm_L": (-60, -30, 10), "forearm_L": (-104, 0, 0)}), "out")
    call = merge(lunge(14, 16, 12, 16, turn=-14, spread=7), torso(-14, -6, -6, (0, -0.03, 0.0), nod=-10), CARRY, {
        "upperarm_L": (-72, -42, 4), "forearm_L": (-128, 0, 0), "openL": (0.2, 0, 0), "weapon@aim": (8, -34, 0)})
    a.key(0.56, call, "smooth")
    a.key(0.74, merge(call, {"head": (-12, 9, 0), "chest": (-4, -3.3, 0)}), "smooth")
    point = merge(lunge(52, 58, 28, 26, turn=20), torso(20, 12, 14, (0, -0.15, 0.10)), CARRY, {
        "upperarm_L": (-92, -16, 8), "forearm_L": (-4, 0, 0), "openL": (0.0, 0, 0), "upperarm_R": (24, 0, -30), "forearm_R": (-44, 0, 0), "weapon@aim": (-30, -20, 0)})
    a.key(0.88, point, "snap")
    a.key(1.14, merge(point, {"root": (0, -0.15, 0.09)}), "smooth")
    a.key(1.52, S_)
    a.hit(0.24, 0.87)
    A.append(a)

    # Silent Wings: up, over them all without a sound, and down on whoever looks up
    a = Anim("charge5", 1.52, S_)
    a.meta["wind"] = 4.0
    a.key(0.14, merge(LEGS_SQUAT, torso(-20, 30, -6, (0, -0.34, 0.0)), at(6, 6, 0, -20), {"upperarm_R": (-6, 20, -30), "forearm_R": (-84, 0, 0)}), "out")
    fly = lambda y, t, pitch, z=0.0: merge(aim(), {"root": (0, y, z), "hips": tilted(TURN, t), "neck": (22, 34, 7), "thigh_L": (16, 30, 10), "shin_L": (28, 0, 0), "foot_L": (44, 0, 0),
                                                   "thigh_R": (30, 26, -12), "shin_R": (40, 0, 0), "foot_R": (46, 0, 0)}, at(0, pitch, 0, TURN))
    a.key(0.34, merge(fly(1.20, 24, 6), {"thigh_L": (-50, 30, 10), "shin_L": (84, 0, 0)}), "out")
    a.key(0.485, fly(1.72, 46, 8), "smooth")
    for h, y, t in ((0.50, 1.76, 50), (0.68, 1.84, 56), (0.86, 1.62, 50)):
        a.key(h - 0.010, fly(y, t, 8), "lin")
        a.key(h + 0.035, merge(fly(y + 0.04, t - 5, -2), {"forearm_R": (-94, 0, 0)}), "snap")
        a.key(h + 0.105, merge(fly(y, t, 4), {"upperarm_R": (-40, 84, -46), "forearm_R": (-94, 0, 0)}), "smooth")
    a.key(1.10, merge(lunge(74, 104, 10, 84, turn=-20, spread=12), torso(-20, 34, -8, (0, -0.44, 0.06)), at(10, 6, 0, -20), ON, {"upperarm_R": (-10, 20, -34), "forearm_R": (-84, 0, 0)}), "in")
    a.key(1.22, {"root": (0, -0.40, 0.06)}, "smooth")
    a.key(1.52, S_)
    a.hit(0.50, 0.68, 0.86)
    A.append(a)

    # Feather Storm: the blade and the cloak go round three times; whoever is left at the end gets the shot
    a = Anim("charge6", 1.52, S_)
    a.chain = (0.012, 1.0)
    a.key(0.13, merge(lunge(44, 56, 24, 40, turn=-50), torso(-50, 14, -26, (0, -0.20, 0), look=-20), at(-120, 6, 40, -50), ON, {"upperarm_R": (20, 0, -40), "forearm_R": (-70, 0, 0)}), "out")
    reach = {"upperarm_R": (-20, -30, -66), "forearm_R": (-22, 0, 0), "weapon@aim": (-74, 5, 50), "ikL": (1, 0.24, 0)}
    a.key(0.22, merge(lunge(48, 60, 24, 40), torso(0, 14, 0, (0, -0.22, 0.02), look=0), reach), "lin")
    a.key(0.80, merge(lunge(40, 46, 24, 32), torso(1080 - 60, 4, 0, (0, -0.12, 0.08), look=1080 - 60), reach, {"weapon@aim": (-74, -3, 50)}), "lin")
    a.key(0.92, merge(aim(front=44, knee=54, back=26, kback=38, drop=0.18), {"hips": (0, 1080 + TURN, 0)}, at(-14, 4, 0, TURN)), "out")
    r = merge(aim(front=48, knee=56, back=30, kback=34, drop=0.19), {"hips": (0, 1080 + TURN, 0)})
    a.key(1.03, r, "smooth")
    a.key(1.09, merge(kick(r, 1.5), {"hips": (0, 1080 + TURN, 0)}), "snap")
    a.key(1.24, merge(kick(r, 0.5), {"hips": (0, 1080 + TURN, 0)}), "smooth")
    a.key(1.52, merge(S_, {"hips": (0, 1080 - 24, 0)}))
    a.hit(0.29, 0.48, 0.67, 1.045)
    A.append(a)

    # From Helmet to Helmet: one cartridge out of the bandolier, a breath on it, into the chamber. She only needs the one
    a = Anim("charge7", 1.66, S_)
    stand = merge(lunge(16, 18, 12, 18, turn=-20, spread=7), torso(-20, 0, -4, (0, -0.03, 0)), CARRY, {"weapon@aim": (20, -24, 0), "upperarm_R": (-6, 10, -26), "forearm_R": (-66, 0, 0)})
    a.key(0.13, merge(stand, {"upperarm_L": (-30, -48, 6), "forearm_L": (-110, 0, 0), "openL": (0.3, 0, 0), "head": (14, 6, 0)}), "out")          # the bandolier
    a.key(0.30, merge(stand, {"upperarm_L": (-70, -46, 4), "forearm_L": (-130, 0, 0), "openL": (0.15, 0, 0), "head": (6, 8, 0)}), "smooth")       # her lips
    a.key(0.42, merge(stand, {"upperarm_L": (-68, -46, 4), "forearm_L": (-128, 0, 0), "head": (2, 8, 0)}), "smooth")
    a.key(0.56, merge(stand, {"upperarm_L": (-24, -30, 10), "forearm_L": (-88, 0, 0), "openL": (0.0, 0, 0), "head": (16, 4, 0), "weapon@aim": (26, -14, -20)}), "smooth")  # home
    one = aim(front=32, knee=38, back=28, kback=28, drop=0.10)
    a.key(0.74, one, "out")
    a.key(0.905, merge(one, at(0, 0, 0, TURN)), "smooth")
    a.key(0.955, kick(one, 1.7), "snap")
    a.key(1.16, merge(kick(one, 0.4), {"neck": (18, 34, 3), "head": (-10, 34, 2)}), "smooth")
    a.key(1.30, merge(one, {"neck": (14, 26, 0), "head": (-10, 26, -10)}), "smooth")                                                              # and looks over the scope
    a.key(1.66, S_)
    a.hit(0.92)
    A.append(a)

    # --- musou: Forty-One. 0.50 is the pose she waits in, 0.50 - 0.76 is one shot (RunaKit plays it over and over while time
    # stands almost still); from 0.80 on the last one -------------------------------------------------------
    a = Anim("musou", 2.50, S_)
    sweep = merge(lunge(26, 30, 18, 24, turn=-10, spread=10), torso(-10, -8, 6, (0, -0.07, 0.0), nod=-6), CARRY, {
        "upperarm_L": (-76, 30, 60), "forearm_L": (-20, 0, 0), "openL": (0.8, 0, 0), "weapon@aim": (-10, -40, 0)})
    a.key(0.12, merge(sweep, {"upperarm_L": (-60, -50, 10), "forearm_L": (-100, 0, 0)}), "out")
    a.key(0.27, sweep, "out")                                                  # the cloak thrown back
    base = aim(front=44, knee=52, back=30, kback=32, drop=0.17)
    a.key(0.46, merge(base, {"openL": (0, 0, 0)}), "out")
    a.key(0.50, base, "smooth")
    a.key(0.535, kick(base, 1.0), "snap")
    a.key(0.63, bolt(base), "out")
    a.key(0.76, base, "smooth")
    a.key(0.80, base, "smooth")
    kn = kneel()
    a.key(1.02, kn, "smooth")
    a.key(1.28, merge(kn, at(0, 0.6, 0, TURN), {"chest": (4, -11.3, 0)}), "smooth")
    a.key(1.345, kn, "smooth")
    a.key(1.40, merge(kick(kn, 2.3), {"root": (0, -0.38, -0.16)}), "snap")
    a.key(1.62, merge(kick(kn, 1.0), {"root": (0, -0.42, -0.12)}), "smooth")
    a.key(1.95, merge(kn, {"neck": (12, 26, 0), "head": (-10, 26, -4)}, at(0, 8, 0, TURN)), "smooth")
    a.key(2.50, S_)
    a.hit(1.36)
    A.append(a)

    # --- movement, reactions ---------------------------------------------------------------------------
    a = Anim("dodge", 0.50, S_)  # low, once round, and the cloak goes with her
    tuck = merge(ON, {"upperarm_R": (-30, 20, -24), "forearm_R": (-104, 0, 0), "weapon@aim": (30, -58, 0)})
    a.key(0.07, merge(LEGS_SQUAT, torso(0, 40, 0, (0, -0.34, 0.04)), tuck, {"hips": (6, 40, 0)}), "out")
    a.key(0.20, merge(lunge(70, 100, 8, 84, spread=12), torso(0, 44, 0, (0, -0.42, 0.10)), tuck, {"hips": (6, 170, 0)}), "lin")
    a.key(0.33, merge(lunge(60, 84, 18, 66, spread=12, lead="R"), torso(0, 34, 0, (0, -0.34, 0.10)), tuck, {"hips": (6, 300, 0)}), "lin")
    a.key(0.50, merge(S_, {"hips": (0, 336, 0)}))
    A.append(a)

    G = merge(S_, lunge(46, 58, 24, 38, turn=-10, spread=13), torso(-10, 14, -4, (0, -0.15, 0)), at(66, -38, 0, -10), {
        "upperarm_R": (-34, 18, -20), "forearm_R": (-84, 0, 0), "ikL": (1, 0.40, 0)})
    a = Anim("guard", 0.6, G, loop=True)
    a.overlay(breathe_overlay(0.6, amt=1.2, bob=0.005))
    A.append(a)
    a = Anim("guard_hit", 0.35, G)
    a.key(0.06, merge(torso(-10, -2, 0, (0, -0.19, -0.18)), at(60, -44, 0, -10), {"upperarm_R": (-20, 18, -24), "forearm_R": (-108, 0, 0)}), "snap")
    a.key(0.16, merge(torso(-10, 8, -2, (0, -0.17, -0.13))), "out")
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

    a = Anim("death", 2.3, S_)  # down on her knees, leaning on the rifle; then the cloak closes over her
    a.key(0.22, merge(OFF, {"root": (0, -0.1, -0.12), "spine": (-20, 0, 0), "head": (-26, 0, 0), "upperarm_L": (-20, 0, 34), "upperarm_R": (-36, 0, -28)}), "out")
    knees = {"root": (0, -0.5, -0.06), "hips": (8, 0, 0), "spine": (22, 0, 0), "chest": (6, 0, 0), "neck": (4, 0, 0), "head": (24, 0, 0),
             "thigh_L": (-80, 0, 10), "shin_L": (115, 0, 0), "foot_L": (-30, 0, 0), "thigh_R": (-72, 0, -10), "shin_R": (122, 0, 0), "foot_R": (-30, 0, 0),
             "upperarm_R": (-52, 0, -14), "forearm_R": (-50, 0, 0), "weapon@aim": (0, -84, 0), "upperarm_L": (-14, -20, 12), "forearm_L": (-60, 0, 0), "openL": (0.4, 0, 0)}
    a.key(0.80, knees, "in")
    a.key(1.30, merge(knees, {"root": (0, -0.52, -0.03), "head": (36, 0, 0), "spine": (28, 0, 0)}), "smooth")
    a.key(1.72, merge(knees, {"root": (0, -0.82, 0.46), "hips": (86, 0, 0), "spine": (0, 0, 0), "chest": (0, 0, 0), "neck": (0, 0, 0), "head": (-8, 42, 0),
                              "thigh_L": (0, 0, 10), "shin_L": (10, 0, 0), "thigh_R": (0, 0, -5), "shin_R": (30, 0, 0), "upperarm_R": (-150, 0, -34), "forearm_R": (0, 0, 0),
                              "weapon@aim": (-70, 85, 0), "upperarm_L": (-24, -40, 10), "forearm_L": (-104, 0, 0), "foot_L": (40, 0, 0), "foot_R": (40, 0, 0)}), "in")
    a.key(2.3, {}, "smooth")
    A.append(a)

    # victory: the rifle across her chest; two strokes through a notch in the stock, and a look over her shoulder
    a = Anim("victory", 3.6, S_, loop=True)
    hold = merge(LEGS_NEUTRAL, OFF, {"root": (0, -0.015, 0), "hips": (0, -14, 0), "spine": (2, -2, 0), "chest": (0, -2, 0), "neck": (6, 6, 0), "head": (14, 8, 0),
                                     "thigh_L": (-6, 10, 7), "shin_L": (6, 0, 0), "thigh_R": (4, -6, -7), "shin_R": (4, 0, 0), "foot_R": (-6, 0, 0),
                                     "upperarm_R": (-26, 34, -20), "forearm_R": (-96, 0, 0), "weapon@aim": (62, -44, 0),
                                     "upperarm_L": (-22, -56, 8), "forearm_L": (-96, 0, 0), "openL": (0.1, 0, 0)})
    owl = merge(hold, {"neck": (0, 38, 0), "head": (-6, 42, 6)})
    a.key(0.0, hold)
    for i, t in enumerate((0.50, 1.00)):
        a.key(t, merge(hold, {"upperarm_L": (-26, -50, 8), "forearm_L": (-102, 0, 0)}), "smooth")
        a.key(t + 0.13, merge(hold, {"upperarm_L": (-14, -66, 8), "forearm_L": (-88, 0, 0), "head": (16, 8, 0)}), "snap")
    a.key(1.60, hold, "smooth")
    a.key(1.86, owl, "snap")
    a.key(2.70, owl, "smooth")
    a.key(2.90, merge(hold, {"neck": (0, -10, 0), "head": (-4, -14, -8)}), "snap")
    a.key(3.30, merge(hold, {"neck": (0, -10, 0), "head": (-4, -14, -8)}), "smooth")
    a.key(3.6, hold, "smooth")
    a.overlay(breathe_overlay(3.6, amt=1.8))
    A.append(a)

    # how she waits in the fighter select: the rifle upright in the crook of her arm
    a = Anim("pose", 4.0, S_, loop=True)
    P = merge(lunge(10, 8, 12, 10, turn=-20, spread=7), OFF, {
        "root": (0, -0.03, 0), "hips": (0, -20, 0), "spine": (3, -2, 0), "chest": (-1, 0, 0), "neck": (4, 10, 0), "head": (5, 12, 0),
        "upperarm_R": (-12, 0, -24), "forearm_R": (-84, 0, 0), "hand_R": (0, 0, 0), "weapon@aim": (-6, -74, 0),
        "upperarm_L": (-6, -30, 12), "forearm_L": (-116, 0, 0), "hand_L": (0, 0, 0), "openL": (0.2, 0, 0)})
    a.key(0.0, P)
    a.key(1.70, P, "smooth")
    a.key(1.86, {"neck": (2, 32, 0), "head": (0, 36, 5)}, "snap")
    a.key(2.80, {"neck": (2, 32, 0), "head": (0, 36, 5)}, "smooth")
    a.key(2.96, {"neck": (4, 10, 0), "head": (5, 12, 0)}, "snap")
    a.key(4.0, P, "smooth")
    a.overlay(breathe_overlay(4.0, amt=1.8))
    A.append(a)

    # sub-weapon throw: overhand with the left, the rifle in her right hand
    a = Anim("throw", 0.9, S_)
    a.key(0.13, merge(CARRY, {"upperarm_L": (14, -10, 14), "forearm_L": (-66, 0, 0), "openL": (0.4, 0, 0)}), "out")
    a.key(0.30, merge(lunge(30, 36, 22, 40, turn=30), torso(30, -6, 18, (0, -0.1, -0.05)), CARRY, {"upperarm_L": (-150, 30, 42), "forearm_L": (-106, 0, 0), "openL": (0.2, 0, 0)}), "out")
    a.key(0.44, merge(lunge(58, 62, 30, 28, turn=-24, lead="R"), torso(-24, 20, -10, (0, -0.15, 0.10)), {
        "upperarm_L": (-112, -10, 12), "forearm_L": (-14, 0, 0), "openL": (1, 0, 0), "upperarm_R": (30, 0, -24), "forearm_R": (-40, 0, 0), "weapon@aim": (0, -10, 0)}), "snap")
    a.key(0.56, {"upperarm_L": (-40, -20, 10), "forearm_L": (-20, 0, 0)}, "out")
    a.key(0.9, merge(S_, {"openL": (0, 0, 0)}))
    a.hit(0.44)
    A.append(a)

    fix_getup2(A, ("ikL",))
    return grounded(scaled_roots(A, S), but=("idle", "run", "dodge", "victory", "pose"))
