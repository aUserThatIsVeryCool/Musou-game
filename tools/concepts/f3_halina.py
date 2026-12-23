"""3. Halina Mur, "the Wall": a riot police sergeant with her shield."""
from base import *  # noqa: F401,F403

S = 1.075
FACE = {"head/head-square": 0.18, "head/head-oval": 0.25, "chin/chin-width-incr": 0.15, "chin/chin-prominent-incr": 0.2, "nose/nose-width2-incr": 0.35, "nose/nose-hump-incr": 0.45,
        "cheek/l-cheek-bones-incr": 0.85, "cheek/l-cheek-volume-incr": 0.25, "mouth/mouth-scale-horiz-incr": 0.2, "mouth/mouth-upperlip-volume-incr": 0.35, "mouth/mouth-lowerlip-volume-incr": 0.45,
        "eyes/l-eye-scale-incr": 0.35, "eyes/l-eye-corner2-up": 0.25, "eyebrows/eyebrows-angle-up": 0.3}
LEGS = {"thigh_L": (-34, 8, 14), "shin_L": (38, 0, 0), "foot_L": (-4, -8, 0), "thigh_R": (16, -16, -14), "shin_R": (24, 0, 0), "foot_R": (-40, 16, 0)}
# shield planted beside her, the baton on the shoulder
HERO = merge(LEGS, {
    "root": (0, -0.075, 0), "hips": (0, -16, 0), "spine": (3, -4, 0), "chest": (-2, -4, 0), "neck": (2, 10, 0), "head": (3, 14, 0),
    "upperarm_R": (-16, 0, -28), "forearm_R": (-104, 0, 0), "hand_R": (0, 0, 0), "weapon@aim": (-14, -138, 0),
    "upperarm_L": (-14, 0, 40), "forearm_L": (-50, 0, 0), "hand_L": (0, 0, 0)})
# the battering ram: shoulder behind the shield, running
RAM = merge(LEGS, {
    "root": (0, -0.24, 0.10), "hips": (0, -46, 0), "spine": (26, -10, 0), "chest": (6, -6, 0), "neck": (-12, 22, 0), "head": (-14, 30, 0),
    "thigh_L": (-86, 14, 10), "shin_L": (84, 0, 0), "foot_L": (4, 0, 0), "thigh_R": (40, -8, -8), "shin_R": (34, 0, 0), "foot_R": (-48, 6, 0),
    "upperarm_R": (46, 0, -30), "forearm_R": (-62, 0, 0), "hand_R": (0, 0, 0), "weapon@aim": (-40, 24, 0),
    "upperarm_L": (-58, -24, 20), "forearm_L": (-64, 0, 0), "hand_L": (0, 0, 0)})
POSES = {"hero": HERO, "action": RAM}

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


def shield(b, pose):
    """The big riot shield: a curved plate of steel, dented, its police paint scraped off, a red hand on it."""
    with posed(b, POSES[pose], "shield_L") as ps:
        P = {k: v / S for k, v in ps.P.items()}
        G = ps.G
        w = P["hand_L"] + G["hand_L"] @ v3(0, -0.06, 0)          # the fist
        if pose == "hero":                                      # standing on the ground, her hand on its upper edge
            hh = (w[1] - 0.030) / 2
            yaw = 14.0
            c = v3(w[0] + 0.02, 0.012 + hh, w[2] + 0.015)
            M = rot_y(math.radians(yaw)) @ rot_x(math.radians(-3))
        else:                                                   # in front of her, leaning into it
            hh = 0.58
            f = normalize(v3(0.05, 0, 1))
            c = v3(0.06, 0.98, max(w[2], P["forearm_L"][2]) + 0.115)
            M = rot_y(math.radians(4)) @ rot_x(math.radians(9))
        b.g.push(rot=M, offset=b.sc(c))
        try:
            plate_(b, hh)
        finally:
            b.g.pop()
        if pose != "hero":
            for t in (0.30, 0.70):
                q = P["forearm_L"] * (1 - t) + P["hand_L"] * t
                b.tube(q, v3(q[0], q[1], c[2] - 0.02), 0.012, 0.012, "steel_dark", "shield_L", "metal", sides=8)


def plate_(b, hh, joint="shield_L"):
    cr, wa = 0.62, 29.0
    ctr = v3(0, 0, -cr)
    at = lambda u, v, lift=0.0: ctr + v3(math.sin(u / cr) * (cr + lift), v, math.cos(u / cr) * (cr + lift))
    nm = lambda u: v3(math.sin(u / cr), 0, math.cos(u / cr))
    g = np.random.default_rng(31)
    b.visor_strip(ctr, cr, -wa, wa, -hh, hh, "steel_dark", joint, thick=0.016, segs=20)
    ua = math.radians(wa) * cr
    edge = [at(u, hh, 0.008) for u in np.linspace(-ua, ua, 17)]
    low = [at(u, -hh, 0.008) for u in np.linspace(ua, -ua, 17)]
    sr = [at(ua, v, 0.008) for v in np.linspace(hh, -hh, 9)][1:-1]
    sl = [at(-ua, v, 0.008) for v in np.linspace(-hh, hh, 9)][1:-1]
    loop = edge + sr + low + sl
    b.tube_path(loop + [loop[0], loop[1]], [0.0125] * (len(loop) + 2), "steel", joint, "metal", sides=8)       # a rolled steel edge
    for v in (hh - 0.185, -hh + 0.10):                                     # cross ribs with rivets
        b.visor_strip(ctr, cr + 0.014, -wa + 2, wa - 2, v - 0.020, v + 0.020, "gunmetal", joint, thick=0.008, segs=20)
        for u in np.linspace(-ua * 0.86, ua * 0.86, 8):
            b.ball(at(u, v, 0.023), (0.0075, 0.0075, 0.005), "steel", joint, "metal", rings=3, segs=8)
    b.visor_strip(ctr, cr + 0.014, -15, 15, hh - 0.135, hh - 0.050, "gunmetal", joint, thick=0.006, segs=10)       # the sight slit
    b.visor_strip(ctr, cr + 0.018, -12.5, 12.5, hh - 0.117, hh - 0.068, "lens_dark", joint, thick=0.005, segs=10)
    top = 0.055 + 0.04                                                        # the middle of the hand
    for i in range(30):                                                       # what is left of the police paint: a pale band, chipped
        u0 = -ua * 0.96 + i * (2 * ua * 0.96 / 30)
        u1 = u0 + 2 * ua * 0.96 / 30 + 0.0005
        if g.random() < 0.15:
            continue
        lo, hi_ = -hh + 0.165 + g.uniform(-0.012, 0.020), -hh + 0.255 + g.uniform(-0.020, 0.012)
        decal(b, at, [(u0, lo), (u1, lo + g.uniform(-0.006, 0.006)), (u1, hi_ + g.uniform(-0.006, 0.006)), (u0, hi_)], "soldier_mark", joint, 0.0172, nm)
    for k in range(60):                                                       # scratches
        u, v, a, L = g.uniform(-ua * 0.9, ua * 0.9), g.uniform(-hh * 0.92, hh * 0.60), g.uniform(-0.9, 0.9), g.uniform(0.02, 0.10)
        if abs(u + L * math.cos(a)) < ua * 0.95 and abs(v + L * math.sin(a)) < hh * 0.92:
            b.seg(at(u, v, 0.0168), at(u + L * math.cos(a), v + L * math.sin(a), 0.0168), 0.0022, 0.0010, "steel_edge", joint, out=tuple(nm(u)), mat="metal", bevel=0.0)
    k = 2.05                                                                  # the red hand, dipped in paint and pressed on the steel
    for poly in HAND:
        decal(b, at, [(u * k + 0.005, v * k + top) for u, v in poly], "red", joint, 0.0186, nm, cuts=0.02)
    for u, v0, L in ((-0.062, -0.140, 0.10), (0.010, -0.148, 0.17), (0.048, -0.140, 0.065), (-0.020, -0.147, 0.05)):
        v0 += top
        decal(b, at, [(u - 0.005, v0), (u + 0.005, v0), (u + 0.0035, v0 - L), (u - 0.0035, v0 - L)], "red", joint, 0.0186, nm)
        b.ball(at(u, v0 - L, 0.0175), (0.006, 0.009, 0.0016), "red", joint, rings=3, segs=8)
    b.visor_strip(ctr, cr - 0.004, -wa + 3, wa - 3, -hh * 0.9, hh * 0.9, "charcoal", joint, mat="cloth", thick=0.004, segs=12)
    # behind: the grip
    b.tube_path([at(-0.09, 0.0, -0.004), at(-0.07, 0, -0.055), at(0.07, 0, -0.055), at(0.09, 0, -0.004)], [0.011] * 4, "leather", joint, sides=8)


def build(pose="hero"):
    sk = make_skeleton(scale=S, build="big", extra=[("shield_L", "forearm_L", (0.245, 1.0, 0.0))])
    b = Body(sk, scale=S, hi=True)
    U, UD, A = "navy", "navy_dark", "charcoal"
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
        b.applique([(sx * 0.030, 1.200), (sx * 0.050, 1.200), (sx * 0.060, 1.430), (sx * 0.040, 1.430)][::sx], "gunmetal", "chest", inflate=0.035, thick=0.005, mat="metal")
    for y0, y1 in ((1.098, 1.158),):
        b.applique([(-0.122, y0), (0.122, y0), (0.128, y1), (-0.128, y1)], "gunmetal", "spine", inflate=0.010, thick=0.018, mat="metal")
    g = np.random.default_rng(8)
    for k in range(22):                                    # scratched
        x, y, a, L = g.uniform(-0.12, 0.12), g.uniform(1.20, 1.43), g.uniform(-1.2, 1.2), g.uniform(0.012, 0.045)
        p0, F0 = b.on(x, y, 1, 0.0366)
        p1, F1 = b.on(x + L * math.cos(a), y + L * math.sin(a), 1, 0.0366)
        if abs(x + L * math.cos(a)) < 0.125 and 1.19 < y + L * math.sin(a) < 1.44:
            b.seg(p0, p1, 0.0018, 0.0010, "steel", "chest", out=tuple(F0[:, 2]), mat="metal", bevel=0.0)
    b.collar(U, h=0.046, gap=0.016, thick=0.008, front=0.20)
    kerchief(b, "red", "red_dark", top=1.566, thick=0.034, spread=0.046, dip=0.028, gap=0.012, seed=23, size=1.15, tails=False)
    b.shoulder_cup("L", A, lame="gunmetal", edge="steel_dark", rise=0.014)
    for s in ("L", "R"):
        b.leg_guard(s, A, edge="gunmetal")
        b.knee_cup(s, A, edge="gunmetal")
    # right arm bare below the rolled sleeve, wrapped wrist; red cloth on the upper arm
    armband(b, "red", s="R")
    b.limb_band("R", "forearm", 0.66, 0.97, "cream", gap=0.0035, lip=0.003)
    for t in (0.71, 0.80, 0.89):
        b.limb_band("R", "forearm", t, t + 0.018, "paint_cream", gap=0.0055, lip=0.002)
    # belt: pouches, handcuffs, and a loaf of bread in a cloth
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
    shield(b, pose)
    return sk, b


def unit3(x, y, z):
    return normalize(v3(x, y, z))


if __name__ == "__main__":
    main("halina", build, POSES, clear=False)
