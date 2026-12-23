"""1. Radek Wolny, "the Houndmaster": kennel master of Blackwater Prison, with the dog Nine."""
from base import *  # noqa: F401,F403

S = 1.02
FACE = {"head/head-rectangular": 0.5, "head/head-fat-decr": 0.5, "cheek/l-cheek-bones-incr": 0.8, "cheek/l-cheek-volume-decr": 0.7,
        "nose/nose-hump-incr": 0.6, "nose/nose-volume-incr": 0.35, "nose/nose-scale-vert-incr": 0.2, "eyebrows/eyebrows-trans-down": 0.45,
        "eyes/l-eye-bag-incr": 0.7, "head/head-age-incr": 0.6, "ears/l-ear-scale-incr": 0.3, "chin/chin-width-incr": 0.2}

LEGS = {"thigh_L": (-20, 8, 9), "shin_L": (20, 0, 0), "foot_L": (2, -8, 0), "thigh_R": (9, -12, -9), "shin_R": (16, 0, 0), "foot_R": (-24, 12, 0)}
# the fist with the chain at the hip, the padded arm held ready in front of him
HERO = merge(LEGS, {
    "root": (0, -0.035, 0), "hips": (0, -14, 0), "spine": (3, -3, 0), "chest": (-2, -4, 0), "neck": (2, 8, 0), "head": (2, 12, 0),
    "upperarm_R": (4, 0, -26), "forearm_R": (-52, 0, 0), "hand_R": (0, 0, 0), "weapon@aim": (-30, 20, 0),
    "upperarm_L": (-32, -8, 20), "forearm_L": (-74, 0, 0), "hand_L": (4, 0, 0)})
# the chain swung round over the head
SWING = merge(LEGS, {
    "root": (0, -0.12, 0.04), "hips": (0, 18, 0), "spine": (6, 6, 0), "chest": (0, 10, 0), "neck": (0, -10, 0), "head": (-2, -14, 0),
    "thigh_L": (-44, 12, 16), "shin_L": (50, 0, 0), "foot_L": (-6, -10, 0), "thigh_R": (24, -10, -16), "shin_R": (30, 0, 0), "foot_R": (-52, 10, 0),
    "upperarm_R": (-150, 0, -34), "forearm_R": (-34, 0, 0), "hand_R": (0, 0, 0), "weapon@aim": (-20, -40, 0),
    "upperarm_L": (-58, 20, 26), "forearm_L": (-52, 0, 0), "hand_L": (4, 0, 0)})
POSES = {"hero": HERO, "action": SWING}


def spiked_collar(b, c, axis, joint, R=0.066):
    """The studded collar at the end of the chain."""
    ax = normalize(v3(axis))
    F = frame(ax, (0, 1, 0) if abs(ax[1]) < 0.9 else (0, 0, 1))
    n = 26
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
        b.cone(v3(c) + d * (R + t - 0.002), v3(c) + d * (R + t + 0.030), 0.0085, "steel", joint, "metal", sides=8)


def muzzle_basket(b, c, ax, joint):
    """A wire muzzle: rings and bars."""
    ax = normalize(v3(ax))
    F = frame(ax, (0, 1, 0) if abs(ax[1]) < 0.9 else (0, 0, 1))
    for z, r in ((0.0, 0.052), (0.040, 0.049), (0.080, 0.042), (0.108, 0.026)):
        ring(b, v3(c) + ax * z, ax, r, 0.0032, "steel_dark", joint, segs=18, sides=6)
    for k in range(7):
        a = 2 * math.pi * k / 7
        q = [v3(c) + ax * z + F @ v3(math.cos(a), math.sin(a), 0) * r for z, r in ((0.0, 0.052), (0.040, 0.049), (0.080, 0.042), (0.108, 0.026), (0.116, 0.004))]
        b.tube_path(q, [0.0028] * 5, "steel_dark", joint, "metal", sides=6)


def build(pose="hero"):
    sk = make_skeleton(scale=S)
    b = Body(sk, scale=S, hi=True)
    C_, CD, F = "suede_sheep", "suede_sheep_dark", "fur_fleece"
    b.human(muscle=0.45, weight=-0.30, ideal=0.15, age=0.80, face=FACE, width=1.03, depth=1.02, loose=1.22, trousers=1.12, folds=("heavy", "work"))
    b.torso(C_, C_, "olive_dark", neckline=0.092, dip=0.05, open_neck="charcoal")
    b.limbs(C_, C_, "brown_dark", "olive_dark", "olive_dark", "brown_dark", boot_top=0.44, boot="jack", worn=True, blouse=True)
    # the sheepskin coat: leather outside, fleece at the collar, the cuff and the hem
    b.belt(1.0, 1.055, 0.018, "leather")
    b.coat(C_, length=0.52, flare=0.10, folds=8, depth=0.034, lining=F, hem=F, opening=0.17, overlap=0.03, back=0.045, seed=8, thick=0.010, hem_rows=1)
    hem = b.g.chunks["cloth"][-1]
    b.collar("charcoal", h=0.050, gap=0.004, under=True)
    kerchief(b, "red", "red_dark", top=1.560, thick=0.036, spread=0.044, dip=0.034, gap=0.010, seed=9, size=1.15)
    # fleece: a broad collar turned down over the shoulders, both front edges
    g = np.random.default_rng(4)
    n0 = len(b.g.chunks["cloth"])
    b.collar(F, h=0.060, gap=0.026, fall=0.105, front=0.40, point=0.120, spread=1.0, thick=0.010)
    fleece(b, b.g.chunks["cloth"][n0:], "chest", r=0.0088, per=13500, seed=2, keep=lambda q, n: n[1] > -0.25)
    edge = []
    for sx in (1, -1):
        for y in np.arange(1.070, 1.420, 0.0105):
            for dx in (0.0, 0.0115, 0.023):
                p, R = b.on(sx * (0.026 + dx + g.uniform(-0.003, 0.003)), y + g.uniform(-0.003, 0.003), 1, 0.003)
                edge.append((p, R[:, 2]))
    wool(b, edge, 0.0092, lambda p: "chest" if p[1] > 1.24 else "spine", F, seed=3)
    for y, j in ((1.12, "spine"), (1.21, "spine"), (1.30, "chest")):       # horn toggles
        p, R = b.on(-0.085, y, 1, 0.010)
        b.capsule(p - R[:, 0] * 0.022, p + R[:, 0] * 0.022, 0.0075, 0.006, "gore_bone", j, "metal", sides=8, rings=2)
    # the bite sleeve on the left arm: thick jute quilted in rings, leather at the ends, straps, tooth marks
    J, JD = "canvas_jute", "canvas_jute_dark"
    segs = 30
    rows = [(-0.10, 0.012), (-0.06, 0.034), (0.02, 0.042), (0.14, 0.046), (0.30, 0.046), (0.48, 0.043), (0.66, 0.038), (0.82, 0.032), (0.94, 0.027),
            (1.00, 0.022), (1.01, 0.006)]
    rings = []
    for t, k in rows:
        rings.append(b.limb_ring("L", "forearm", t, segs, k))
    b.loft(rings, J, "forearm_L", "cloth", cap0=True, cap1=True, subdiv=1, colors=[JD, "leather", J, J, J, J, J, J, "leather", JD])
    rows = [(0.44, 0.006), (0.46, 0.024), (0.60, 0.032), (0.78, 0.036), (0.94, 0.036), (1.04, 0.030), (1.06, 0.010)]
    b.loft([b.limb_ring("L", "upperarm", t, segs, k) for t, k in rows], J, "upperarm_L", "cloth", cap0=True, cap1=True, subdiv=1,
           colors=[JD, "leather", J, J, J, JD])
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
    for a in np.linspace(0, 2 * math.pi, 23)[:-1]:
        for t in (0.74, 0.785, 0.83, 0.875):
            c, d, x, z, rx, rz = b.limb_sec("R", "forearm", t)
            o = x * math.cos(a) + z * math.sin(a)
            cuff.append((c + o * (math.hypot(rx * math.cos(a), rz * math.sin(a)) + 0.010), o))
    wool(b, cuff, 0.0105, "forearm_R", F, seed=5)
    # belt: buckle, keys of the kennels, a wire muzzle on the left hip, a leather lead
    buckle(b, 1.028, "brass_helmet_dark", "spine", 0.024, w=0.058, h=0.050)
    q = b.ts.point(math.radians(153), 1.0, 0.050)
    ring(b, q + v3(0, -0.045, 0), (1, 0, 0.5), 0.030, 0.0030, "steel", "hips")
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
    h.crop(count=170, length=0.036, h=0.010, flow=lambda a, e: (0.3 if a > 0 else -0.3, -1.0), width=0.015, lift=0.5, tip=0.3, keep=lambda a, e: e < 16 and abs(a) > 60)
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
    for a in np.radians(np.linspace(-64, 64, 25)):           # the flap turned up in front
        for y, r in ((0.004, 0.1160), (0.014, 0.1200), (0.024, 0.1225), (0.034, 0.1235), (0.044, 0.1230), (0.054, 0.1210)):
            tuft.append((base + R @ v3(math.sin(a) * r * 0.97, y - 0.006 * abs(a), math.cos(a) * r * 1.07), v3(math.sin(a), 0.15, math.cos(a))))
    wool(b, tuft, 0.0110, "head", F, seed=6)
    for sx in (1, -1):                                       # the ear flaps
        tuft = []
        for y in np.linspace(0.030, -0.098, 14):
            w = 0.052 * (1 - 0.42 * H_s(-y, 0.03, 0.10))
            for z in np.linspace(-w, w, 10):
                x = 0.1085 + 0.006 * math.cos(z * 20) + 0.014 * H_s(-y, 0.0, 0.09)
                tuft.append((base + v3(sx * x, y, -0.004 + z), v3(sx, 0.0, 0.2 * z / 0.05)))
        wool(b, tuft, 0.0105, "head", F, seed=7 + sx)
        q = base + v3(sx * 0.122, -0.100, 0.000)
        b.strap([q, q + v3(sx * 0.004, -0.045, 0.008), q + v3(sx * 0.001, -0.085, 0.018)], 0.010, 0.003, "leather", "head", outs=[(sx, 0, 0.2)])
    # the chain
    with posed(b, POSES[pose], "weapon") as ps:
        P = {k: v / S for k, v in ps.P.items()}
        G = ps.G
        hand = P["weapon"]
        f = G["weapon"] @ v3(0, 0, 1)
        e = P["forearm_R"]
        w = normalize(P["hand_R"] - e)
        if pose == "hero":
            # wound twice round the fist, then hanging to the ground and trailing off with the collar at its end
            lead = [hand + f * 0.055, hand + f * 0.095 + v3(-0.010, -0.06, 0.005), hand + v3(-0.055, -0.33, 0.105), hand + v3(-0.075, -0.62, 0.115)]
            y0 = 0.020
            end = [v3(hand[0] - 0.080, y0 + 0.10, hand[2] + 0.125), v3(hand[0] - 0.100, y0, hand[2] + 0.185), v3(hand[0] - 0.180, y0, hand[2] + 0.250),
                   v3(hand[0] - 0.260, y0, hand[2] + 0.190), v3(hand[0] - 0.220, y0, hand[2] + 0.090), v3(hand[0] - 0.300, y0, hand[2] + 0.060),
                   v3(hand[0] - 0.400, y0, hand[2] + 0.150)]
            links(b, lead + end, "weapon", step=0.042, w=0.036, r=0.0062)
            spiked_collar(b, v3(hand[0] - 0.465, 0.024, hand[2] + 0.185), (0.05, 1, 0.05), "weapon")
            back = [hand - f * 0.055, hand - f * 0.080 + v3(-0.012, -0.10, -0.03), hand - f * 0.050 + v3(-0.02, -0.26, 0.0), hand + f * 0.02 + v3(-0.030, -0.20, 0.055),
                    hand + f * 0.070 + v3(-0.012, -0.03, 0.02)]
            links(b, back, "weapon", step=0.042, w=0.036, r=0.0062)
        else:
            # a big circle round him, sagging a little, the collar flying at its end
            c0 = v3(0, hand[1] + 0.02, 0)
            r0 = math.hypot(hand[0], hand[2])
            a0 = math.atan2(hand[0], hand[2])
            pts = []
            for i in range(24):
                t = i / 23
                a = a0 - math.radians(215) * t ** 0.9
                r = r0 + (1.62 - r0) * (1 - (1 - t) ** 2.2)
                pts.append(c0 + v3(math.sin(a) * r, -0.02 - 0.34 * t + 0.05 * math.sin(t * 6), math.cos(a) * r))
            links(b, [hand] + pts, "weapon", step=0.044, w=0.038, r=0.0066, smooth=4)
            d = normalize(pts[-1] - pts[-2])
            spiked_collar(b, pts[-1] + d * 0.085, np.cross(d, v3(0, 1, 0)) + v3(0, 0.5, 0), "weapon", R=0.070)
    # chain wound round the fist
    o = weapon_origin(b)
    for k, z in enumerate((-0.022, 0.012)):
        pts = [o + v3(math.cos(a) * 0.046, math.sin(a) * 0.052 - 0.004, z + 0.010 * a / 6.3) for a in np.linspace(0.4, 0.4 + 2 * math.pi, 13)]
        links(b, pts, "hand_R", step=0.034, w=0.026, r=0.0050, smooth=0)
    return sk, b


def H_s(x, a, b):
    return float(tailor.H.smooth(np.array([x], float), a, b)[0])


# ---------------------------------------------------------------------------------------------------------------------
# Nine
# ---------------------------------------------------------------------------------------------------------------------
def nine(pose="stand"):
    keep = {}
    old = X.dog_harness

    def harness(b, f, color="leather", fit="steel"):
        old(b, f, color, fit)
        keep["b"], keep["f"] = b, f
        an = X.animals
        # a red bandana round the neck
        d = normalize(v3(0, 0.72, 0.69))
        Xx = v3(1, 0, 0)
        w = np.cross(d, Xx)
        c = v3(0, 0.690, 0.300)
        rs = [an.taut(f, c + d * k, Xx, w, 36) for k in (-0.026, -0.008, 0.010, 0.026)]
        for i, r in enumerate(rs):
            o = r - (c + d * (-0.026, -0.008, 0.010, 0.026)[i])
            o /= np.linalg.norm(o, axis=1, keepdims=True)
            r += o * (0.006, 0.017, 0.017, 0.006)[i] + o * 0.003 * np.sin(np.arange(36) * 1.3 + i)[:, None]
        R = np.array(rs)
        W = f.weights(R.reshape(-1, 3)).reshape(R.shape[0], R.shape[1], -1)
        R2, W2 = np.concatenate([R, R[:, :1]], 1), np.concatenate([W, W[:, :1]], 1)
        an.sheet(b.g, R2, W2, "red", cls="cloth", out=c)
        # its point on the chest
        th = c - w * 0.105 + d * -0.002
        tri = np.array([[th + Xx * x * (1 - t) * 0.070 + v3(0, -0.105 * t, 0.030 + 0.030 * math.sin(t * 2.2)) + v3(0, 0, -0.02 * abs(x) * (1 - t)) for x in np.linspace(-1, 1, 7)]
                        for t in np.linspace(0, 1, 6)])
        Wt = np.zeros(tri.shape[:2] + (W.shape[2],))
        Wt[..., b.sk.idx("chest")] = 1
        an.sheet(b.g, tri, Wt, "red", cls="cloth", out=v3(0, 0, 1))
        # the number on both sides of the saddle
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
    X.dog_harness = harness
    try:
        sk, g = X.build_dog()
    finally:
        X.dog_harness = old
    write_character(os.path.join(OUT, "glb", "nine.glb"), sk, g, X.dog_anims())
    print("nine", flush=True)


if __name__ == "__main__":
    if "nine" in sys.argv[1:] or len(sys.argv) == 1:
        nine()
    if sys.argv[1:] != ["nine"]:
        main("radek", build, POSES)
