"""2. Runa Lind, "the Owl": the Directorate's best tower sniper."""
from base import *  # noqa: F401,F403

S = 0.95
FACE = {"head/head-oval": 0.5, "head/head-fat-decr": 0.5, "cheek/l-cheek-bones-incr": 1.0, "cheek/l-cheek-volume-decr": 0.5, "nose/nose-scale-horiz-decr": 0.4, "nose/nose-scale-vert-decr": 0.15,
        "nose/nose-point-up": 0.2, "eyes/l-eye-scale-incr": 0.7, "eyes/l-eye-corner2-up": 0.5, "mouth/mouth-upperlip-volume-incr": 0.25, "chin/chin-width-decr": 0.3, "chin/chin-triangle": 0.2,
        "eyebrows/eyebrows-angle-up": 0.4}
LEGS = {"thigh_L": (-24, 10, 8), "shin_L": (24, 0, 0), "foot_L": (0, -10, 0), "thigh_R": (12, -16, -8), "shin_R": (20, 0, 0), "foot_R": (-32, 16, 0)}
# the long rifle upright at her side, its muzzle over her head
HERO = merge(LEGS, {
    "root": (0, -0.045, 0), "hips": (0, -20, 0), "spine": (3, -2, 0), "chest": (-1, 0, 0), "neck": (4, 10, 0), "head": (5, 12, 0),
    "upperarm_R": (-12, 0, -24), "forearm_R": (-84, 0, 0), "hand_R": (0, 0, 0), "weapon@aim": (-6, -74, 0), "ikL": (0, 0.4, 0),
    "upperarm_L": (-6, -30, 12), "forearm_L": (-116, 0, 0), "hand_L": (0, 0, 0)})
AIM = merge(LEGS, {
    "root": (0, -0.42, 0.02), "hips": (0, -52, 0), "spine": (10, 6, 0), "chest": (2, 10, 0), "neck": (4, 16, 6), "head": (6, 20, 10),
    "thigh_L": (-92, 14, 6), "shin_L": (92, 0, 0), "foot_L": (0, 0, 0), "thigh_R": (4, -8, -12), "shin_R": (92, 0, 0), "foot_R": (-96, 6, 0),
    "upperarm_R": (-52, 0, -44), "forearm_R": (-104, 0, 0), "hand_R": (0, 0, 0), "weapon@aim": (52, -4, 0), "ikL": (1, 0.40, 0),
    "upperarm_L": (-70, 0, 10), "forearm_L": (-40, 0, 0), "hand_L": (0, 0, 0)})
POSES = {"hero": HERO, "action": AIM}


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


def feather(b, p, down, out, ln, w, color, tip, joint, seed=0):
    """A strip of cloth cut like a feather: a rounded blade with a dark tip and a quill."""
    down, out = normalize(v3(down)), normalize(v3(out))
    side = normalize(np.cross(down, out))
    out = np.cross(side, down)
    g = np.random.default_rng(seed)
    curl = g.uniform(0.0, 0.020)
    pts = [v3(p) + down * ln * t + out * (0.004 + curl * t * t) for t in (0.0, 0.30, 0.62, 0.86, 1.0)]
    b.strap(pts[:4], w, 0.0028, color, joint, outs=[tuple(out)] * 3, widths=[w * 0.60, w * 0.98, w * 1.0, w * 0.80])
    b.strap(pts[2:], w, 0.0034, tip, joint, outs=[tuple(out)] * 2, widths=[w * 1.02, w * 0.82, w * 0.16])
    b.seg(pts[0] + out * 0.0020, pts[3] + out * 0.0024, 0.0030, 0.0016, tip, joint, out=tuple(out), bevel=0.0)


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
    for z, col, k in ((0.60, "canvas_owl", 0), (0.66, "canvas_owl_dark", 1), (0.72, "red", 2)):
        b.loft([place(o, z + dz, sect(w, h, 2.4, 10, cv=0.034), u=X, v=Y) for dz, w, h in ((-0.026, 0.026, 0.028), (-0.022, 0.036, 0.040), (0.020, 0.036, 0.039), (0.026, 0.026, 0.028))], col,
               "weapon", cap0=True, cap1=True, subdiv=0)
        b.strap([W(z, 0, 0.018), W(z - 0.006, 0.006, -0.040), W(z - 0.020, 0.010, -0.090 - 0.02 * k)], 0.030, 0.004, col, "weapon", outs=[X], widths=[0.022, 0.030, 0.020])
    for z in np.linspace(-0.30, -0.13, 9):                                       # cord round the wrist of the stock
        pass
    # tally marks on both sides of the butt: groups of five, most of them scratched out
    for sx in (1, -1):
        for i in range(12):
            z = -0.355 + 0.0115 * i + 0.006 * (i // 4)
            b.seg(W(z, sx * 0.0272, -0.010), W(z + 0.002, sx * 0.0272, -0.052), 0.0026, 0.0016, "paint_cream", "weapon", out=(sx, 0, 0), bevel=0.0)
        for k in range(3):
            z = -0.355 + (0.0115 * 4 + 0.006) * k
            b.seg(W(z - 0.006, sx * 0.0276, -0.046), W(z + 0.040, sx * 0.0276, -0.016), 0.0032, 0.0016, "red", "weapon", out=(sx, 0, 0), bevel=0.0)


def build(pose="hero"):
    sk = make_skeleton(scale=S, build="woman")
    b = Body(sk, scale=S, hi=True)
    O, OD, OL = "canvas_owl", "canvas_owl_dark", "canvas_owl_light"
    b.human(sex="female", muscle=0.45, weight=-0.45, ideal=0.55, age=0.18, face=FACE, loose=1.15, folds=("work", "work"))
    b.torso("brown_dark", "brown_dark", "brown_dark", neckline=0.084)
    b.limbs("canvas_owl_dark", "canvas_owl_dark", "leather", "charcoal", "charcoal", "brown_dark", boot_top=0.42, boot="laced", laces="black", worn=True, cuff="brown_dark")
    b.belt(1.0, 1.050, 0.012, "leather")
    b.tunic("brown_dark", length=0.15, flare=0.02, folds=7, seed=5)
    buckle(b, 1.025, "steel", "spine", 0.018)
    for sx in (1, -1):
        pouch(b, sx * 0.112, 1.0, "leather", "spine", 0.016, w=0.060, h=0.060, d=0.034, flap="brown_dark")
    for s in ("L", "R"):
        b.knee_patch(s, "leather")
        b.limb_band(s, "forearm", 0.34, 0.95, "brown_dark", gap=0.005, lip=0.004)
        for t in (0.42, 0.58, 0.74, 0.88):
            b.limb_band(s, "forearm", t, t + 0.022, "leather", gap=0.0085, lip=0.002)
    for y, j in ((1.10, "spine"), (1.17, "spine"), (1.24, "chest"), (1.31, "chest"), (1.38, "chest")):       # the jerkin is laced
        for sx in (1, -1):
            p, R = b.on(sx * 0.018, y, 1, 0.003)
            b.ball(p, (0.0045, 0.0045, 0.002), "steel", j, "metal", rings=2, segs=8)
        p0, R0 = b.on(-0.018, y, 1, 0.0045)
        p1, R1 = b.on(0.018, y + 0.034, 1, 0.0045)
        b.seg(p0, p1, 0.005, 0.0025, "canvas_owl_light", j, out=(0, 0, 1), bevel=0.0)
        p0, R0 = b.on(0.018, y, 1, 0.0055)
        p1, R1 = b.on(-0.018, y + 0.034, 1, 0.0055)
        b.seg(p0, p1, 0.005, 0.0025, "canvas_owl_light", j, out=(0, 0, 1), bevel=0.0)
    C.bandolier(b, 0.108, 1.46, -0.140, 1.06, color="leather", loops="brown_dark", tips="bronze", n=8, inflate=0.012, t0=0.16, t1=0.86)
    # snares and a coil of trip wire on the belt
    q = b.ts.point(math.radians(20), 0.955, 0.050)
    for k in range(4):
        ring(b, q + v3(0.003 * k, -0.02 - 0.004 * k, 0.004 * (k % 2)), (1, 0.05 * k, 0.25), 0.052 + 0.003 * (k % 3), 0.0024, "steel", "hips", segs=26, sides=6)
    b.strap([q + v3(0.004, 0.045, 0), q + v3(0.012, 0.02, 0.0), q + v3(0.004, -0.004, 0)], 0.020, 0.006, "leather", "hips", outs=[(1, 0, 0.2)] * 2)
    # a red scarf, and over the shoulders the cloak of feathers cut from sacking
    b.scarf("red", top=1.552, dark="red_dark", thick=0.032, spread=0.046, dip=0.022, gap=0.008, folds=3, amount=0.006, seed=7)
    cols = (O, OD, OL)
    Cp = b.cape(OD, length=0.98, spread=104.0, flare=0.085, folds=8, depth=0.030, lining="black", seed=13, over=0.150, start=0.010, ragged=0.030)
    nr, nc = Cp.shape[:2]
    g = np.random.default_rng(4)
    import people
    fig = lambda q: v3(q[0], float(people.mannequin_y(q[1])), q[2])
    count = 0
    for r in range(nr - 3, 0, -1):                       # rows of feathers from the hem up, so that they overlap
        step = 2
        for j in range((r % 2), nc, step):
            q = Cp[r, j]
            up = Cp[max(r - 1, 0), j]
            dn = Cp[min(r + 1, nr - 1), j]
            tan = Cp[r, min(j + 1, nc - 1)] - Cp[r, max(j - 1, 0)]
            d = normalize(dn - up)
            nn = np.cross(tan, d)
            nn = normalize(nn if nn @ v3(q[0], 0.3, q[2]) > 0 else -nn)
            u = 2 * j / (nc - 1) - 1
            k = min(3, int(4 * j / nc))
            if r < 6:
                jn = "chest"
            else:
                t = (r - 6) / max(nr - 7, 1)
                jn = f"cape_{'abcd'[k]}{1 if t < 0.33 else 2 if t < 0.66 else 3}"
            L = (0.088 if r < 6 else 0.125) * g.uniform(0.88, 1.15)
            w = float(np.linalg.norm(tan)) * 1.30
            w = min(max(w, 0.026), 0.062)
            c = [O, OL, O, OD][(j // step + r * 3 + int(g.integers(0, 2))) % 4]
            tip = OD if c != OD else "charcoal"
            if r in (4, 5) and (j // 2) % 3 == 0:
                c, tip = OL, "charcoal"
            q2 = fig(q) if jn == "chest" else q
            feather(b, q2 + nn * 0.004, d, nn, L, w, c, tip, jn, seed=r * 100 + j)
            count += 1
    # head: thirty, sharp cheekbones, amber eyes in a smear of soot, a fair fringe and a braid under the hood
    b.face(dict(skin=(232, 188, 162), lips=(178, 104, 96), lip_k=0.9, brows=(150, 128, 96), hair=(196, 178, 146), iris=(206, 142, 40), brow_w=0.85, brow_tilt=0.006, blush=0.4, lash=1.0, liner=0.6,
                lines=0.05, tired=0.2, dirt=0.18, freckles=24, seed=209),
           mood={"browDown": 0.36, "eyeSquint": 0.12, "mouthPress": 0.10}, lash=1.0)
    h = b.hair("hair_fair", seed=17)
    h.cap(h=0.005)
    for i, a in enumerate(np.linspace(-36, 40, 19)):       # fringe
        p0 = h.skull.at(direction(a, float(h.line(a)) + 9 + 2 * (i % 2)), 0.004)[0]
        s = 1 if a > -6 else -1
        h.lock(h.fall(p0, normalize(v3(s * 0.6, 0.35, 0.6)), 0.070 + 0.0009 * abs(a) + g.uniform(-0.006, 0.008), n=9, weight=4.6, clear=0.0040 + 0.0016 * (i % 3)), g.uniform(0.012, 0.017), thick=0.003,
               soft=0.45, taper=(0.6, 1.0, 0.08))
    for sx in (1, -1):                                       # long locks in front of the ears, down over the scarf
        for a, L, w in ((46, 0.190, 0.017), (52, 0.215, 0.019), (58, 0.200, 0.018)):
            p0 = h.skull.at(direction(sx * a, float(h.line(a)) + 6), 0.004)[0]
            h.lock(h.fall(p0, (sx * 0.7, 0.0, 0.5), L, n=12, weight=5.0, clear=0.006, wave=0.006, phase=a + sx), w, thick=0.004, soft=0.4, taper=(0.5, 1.0, 0.05))
    Hd = C.hood(b, OD, [(1.50, 20), (1.56, 28), (1.60, 40), (1.65, 54), (1.70, 57), (1.735, 52), (1.757, 42), (1.766, 32), (1.7705, 16), (1.790, 0)], gap=0.026, thick=0.008, folds=0.007,
                peak=0.040, seed=6, lining="black", flare=0.030)
    n = Hd.shape[1] - 1
    top = Hd.shape[0] - 1
    k = 0
    for r in range(0, top - 1):                             # feathers on the hood
        for j in range(r % 2, n, 2):
            p = Hd[r, j]
            q = Hd[min(r + 1, top), j] - Hd[max(r - 1, 0), j]
            if np.linalg.norm(q) < 1e-6:
                continue
            dn = -normalize(q) if q[1] > 0 else normalize(q)
            o = np.cross(Hd[r, j + 1] - Hd[r, j - 1 if j else j], q)
            if np.linalg.norm(o) < 1e-9:
                continue
            o = normalize(o if o @ (p - v3(0, 1.66, -0.02)) > 0 else -o)
            c = [O, OL, O, OD][(j // 2 + r * 3) % 4]
            feather(b, p + o * 0.003, dn, o, 0.062 * g.uniform(0.85, 1.2), 0.031, c, OD if c != OD else "charcoal", "head", seed=5000 + k)
            k += 1
    for sx in (1, -1):                                       # the two tufts of an eagle owl
        base = v3(sx * 0.080, 1.842, 0.040)
        for i in range(7):
            d = normalize(v3(sx * (0.62 + 0.10 * (i % 3)), 0.85 - 0.06 * i, -0.30 - 0.10 * (i % 4)))
            feather(b, base + v3(sx * 0.004 * (i % 3), -0.010 - 0.004 * i, -0.012 * (i - 3)), d, normalize(v3(sx * 0.3, 0.35, 0.9)), 0.090 + 0.008 * (i % 3), 0.026, (O, OL, OD)[i % 3], "charcoal", "head",
                    seed=7000 + i)
    print("feathers", count + k)
    owl_rifle(b)
    return sk, b


if __name__ == "__main__":
    main("runa", build, POSES)
