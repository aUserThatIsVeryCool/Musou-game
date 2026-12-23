"""5. Dr. Irena Krol, "the Surgeon": the doctor of Blackwater Prison."""
from base import *  # noqa: F401,F403

S = 0.965
HP = (0.245, 0.87, 0.0)
FACE = {"head/head-oval": 0.4, "head/head-fat-decr": 0.7, "cheek/l-cheek-bones-incr": 0.8, "cheek/l-cheek-volume-decr": 0.6, "nose/nose-scale-horiz-decr": 0.35,
        "nose/nose-hump-incr": 0.25, "nose/nose-scale-vert-incr": 0.15, "chin/chin-width-decr": 0.3, "chin/chin-prominent-incr": 0.2, "eyes/l-eye-bag-incr": 0.45,
        "mouth/mouth-upperlip-volume-decr": 0.15, "eyebrows/eyebrows-angle-up": 0.3}
LEGS = {"thigh_L": (-14, 8, 6), "shin_L": (14, 0, 0), "foot_L": (0, -8, 0), "thigh_R": (8, -14, -7), "shin_R": (14, 0, 0), "foot_R": (-22, 14, 0)}
# both knives low, blades crossing the light, weight on one leg
HERO = merge(LEGS, {
    "root": (0, -0.03, 0), "hips": (0, 14, 0), "spine": (2, 2, 0), "chest": (-3, 4, 0), "neck": (4, -6, 0), "head": (5, -10, 0),
    "upperarm_R": (-14, 0, -20), "forearm_R": (-72, 0, 0), "hand_R": (0, 0, 0), "weapon@aim": (34, -34, 60),
    "upperarm_L": (12, 0, 20), "forearm_L": (-30, 0, 0), "hand_L": (0, 0, 0), "weaponL@aim": (30, 44, 14)})
SLASH = merge(LEGS, {
    "root": (0, -0.20, 0.14), "hips": (0, 26, 0), "spine": (16, 8, 0), "chest": (4, 14, 0), "neck": (-6, -14, 0), "head": (-10, -22, 0),
    "thigh_L": (30, 8, 12), "shin_L": (30, 0, 0), "foot_L": (-56, -4, 0), "thigh_R": (-66, -10, -12), "shin_R": (70, 0, 0), "foot_R": (-4, 6, 0),
    "upperarm_R": (-84, 46, -8), "forearm_R": (-12, 0, 0), "hand_R": (0, 0, 0), "weapon@aim": (52, -4, 20),
    "upperarm_L": (-30, 0, 62), "forearm_L": (-40, 0, 0), "hand_L": (0, 0, 0), "weaponL@aim": (72, -26, 10)})
POSES = {"hero": HERO, "action": SLASH}


def surgeon_knife(b, joint):
    """A long amputation knife: chequered ebony grip, steel bolster, a slim blade with a straight back and a sharp point."""
    o = b.P(joint) / b.s
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    Z = (0, 0, 1)
    b.revolve(W(-0.098), Z, [(0.0, 0.0), (0.012, 0.002), (0.0175, 0.012), (0.0160, 0.040), (0.0185, 0.085), (0.0165, 0.130), (0.0125, 0.158)], "black", joint, "metal", segs=12)
    for z in (-0.070, -0.045, -0.020, 0.005, 0.030):
        collar(b, o, z, 0.0195, 0.0035, "steel_dark", joint=joint, sides=12)
    b.revolve(W(0.058), Z, [(0.0125, 0.0), (0.0165, 0.004), (0.0165, 0.012), (0.0120, 0.026), (0.0085, 0.040)], "steel", joint, "metal", segs=12)
    st = [(0.094, -0.0095, 0.0095, 0.0070), (0.130, -0.0145, 0.0100, 0.0064), (0.260, -0.0165, 0.0100, 0.0056), (0.390, -0.0160, 0.0095, 0.0048), (0.470, -0.0120, 0.0085, 0.0040),
          (0.505, -0.0060, 0.0075, 0.0032)]
    rings = [place(o, t, blade_sec(e, bk, th, back_th=0.7), u=(0, 1, 0), v=(1, 0, 0)) for t, e, bk, th in st]
    rings.append([W(0.532, 0, 0.0060)] * len(rings[0]))
    b.loft(rings, "steel", joint, "metal", smooth=False, cap0=True, colors=edged("steel", SINGLE_EDGE))


def syringe(b, p, d, joint, liquid="glass_serum", k=1.0):
    """A steel and glass syringe, needle first along d."""
    d = normalize(v3(d))
    b.revolve(p, d, [(0.0, 0.0), (0.0070 * k, 0.001), (0.0088 * k, 0.004 * k), (0.0088 * k, 0.052 * k), (0.0050 * k, 0.057 * k), (0.0036 * k, 0.066 * k), (0.0, 0.067 * k)], liquid,
              joint, "metal", segs=12)
    for z in (0.002, 0.050):
        b.revolve(v3(p) + d * z * k, d, [(0.0086 * k, 0.0), (0.0102 * k, 0.001), (0.0102 * k, 0.006 * k), (0.0086 * k, 0.007 * k)], "steel", joint, "metal", segs=12)
    b.tube(v3(p) + d * 0.064 * k, v3(p) + d * 0.108 * k, 0.0011 * k, 0.0007 * k, "steel", joint, "metal", sides=5)
    b.tube(v3(p) - d * 0.030 * k, v3(p), 0.0028 * k, 0.0028 * k, "steel", joint, "metal", sides=6)
    b.revolve(v3(p) - d * 0.034 * k, d, [(0.0, 0.0), (0.0092 * k, 0.0005), (0.0092 * k, 0.004 * k), (0.0, 0.0045 * k)], "steel", joint, "metal", segs=12)


def glasses(b, x=0.0325, y=1.6985, r=0.0215):
    """Round steel spectacles."""
    hs = b.hs
    pts = {}
    for sx in (1, -1):
        z = max(hs.z(sx * x + dx, y + dy) for dx in (-0.012, 0, 0.012) for dy in (-0.012, 0.012))
        c = v3(sx * x, y, z + 0.0085)
        n = normalize(v3(sx * 0.10, -0.06, 1))
        ring(b, c, n, r, 0.00155, "steel", "head", segs=30, sides=8)
        F = frame(n, (0, 1, 0))
        pts[sx] = (c, F)
        q = [c + F @ v3(sx * r * 0.97, 0.004, 0), c + F @ v3(sx * (r + 0.012), 0.005, -0.006)]
        e = v3(sx * 0.0800, y + 0.004, 0.010)
        b.tube_path([q[0], q[1], (q[1] + e) / 2 + v3(sx * 0.0075, 0, 0.010), e, e + v3(-sx * 0.001, -0.012, -0.020)], [0.0013] * 5, "steel", "head", "metal", sides=6)
    a, c = pts[1][0] + pts[1][1] @ v3(-r * 0.98, 0.004, 0), pts[-1][0] + pts[-1][1] @ v3(r * 0.98, 0.004, 0)
    b.tube_path([a, (a + c) / 2 + v3(0, 0.0045, 0.0035), c], [0.0015] * 3, "steel", "head", "metal", sides=8)


def build(pose="hero"):
    sk = make_skeleton(scale=S, build="woman", extra=[("weapon_L", "hand_L", HP)])
    b = Body(sk, scale=S, hi=True)
    W_, WD = "coat_white", "coat_white_dark"
    b.human(sex="female", muscle=0.42, weight=-0.35, ideal=0.45, age=0.52, face=FACE, width=1.0, loose=1.12, folds=("heavy", "uniform"))
    b.torso(W_, W_, "charcoal", neckline=0.088, dip=0.060, open_neck="cream")
    b.limbs(W_, W_, "rubber_red", "charcoal", "charcoal", "black", boot_top=0.42, boot="laced", laces="brown_dark", cuff=W_, worn=True, blouse=False)
    # white coat to below the knee over a dark waistcoat, blouse and tie
    b.belt(1.0, 1.040, 0.010, W_)
    b.coat(W_, length=0.60, flare=0.090, folds=9, depth=0.034, lining=WD, hem=W_, opening=0.16, overlap=0.0, back=0.04, seed=17)
    jw = lambda p: b.J("chest") if p[1] > 1.24 * S else b.J("spine")
    b.applique([(-0.050, 1.040), (0.050, 1.040), (0.054, 1.262), (-0.054, 1.262)], "charcoal", jw, inflate=0.0015, thick=0.003)
    b.applique([(-0.062, 1.262), (0.062, 1.262), (0.090, 1.470), (-0.090, 1.470)], "cream", jw, inflate=0.0002, thick=0.002)
    b.collar("cream", h=0.036, gap=0.004, fall=0.030, front=0.10, point=0.050, spread=0.55)
    b.collar(W_, h=0.040, gap=0.018, fall=0.052, front=0.46, point=0.070, spread=0.8, thick=0.005)
    lapels(b, W_, low=1.235, w=0.96, inflate=0.005, thick=0.008, top=1.482, x0=0.030)
    for y, j in ((1.085, "spine"), (1.140, "spine"), (1.195, "spine")):
        b.button(0.0, y, "steel", j, 0.0055, inflate=0.0045)
    # tie
    p, R = b.on(0, 1.482, 1, 0.010)
    b.rbox(p, (0.026, 0.028, 0.016), "red_dark", "chest", bevel=0.006, rot=R)
    b.strap([b.on(0, y, 1, 0.009)[0] for y in (1.476, 1.40, 1.30, 1.215)], 0.036, 0.005, "red_dark", "chest", outs=[(0, 0, 1)] * 3, widths=[0.022, 0.032, 0.044, 0.036])
    # breast pocket with a thermometer and scissors; big side pockets on the coat
    b.pocket(0.100, 1.352, 0.070, 0.074, W_, W_, "chest", inflate=0.002, button=None)
    q, R = b.on(0.088, 1.396, 1, 0.010)
    b.tube(q - v3(0, 0.02, 0), q + v3(0, 0.026, 0.002), 0.0036, 0.0036, "glass_clear", "chest", "metal", sides=8)
    for dx in (0.018, 0.034):
        ring(b, q + v3(dx, 0.024 - 0.2 * (dx - 0.018), 0.002), R[:, 2], 0.0085, 0.0018, "steel", "chest", segs=16, sides=6)
    b.tube(q + v3(0.022, -0.02, 0.0), q + v3(0.026, 0.016, 0.002), 0.003, 0.002, "steel", "chest", "metal", sides=6)
    # harness: a leather belt over the coat, a strap of syringes and vials from shoulder to hip
    b.belt(1.036, 1.074, 0.020, "leather")
    buckle(b, 1.055, "steel", "spine", 0.026, w=0.044, h=0.042)
    x0, y0, x1, y1 = -0.106, 1.462, 0.142, 1.075
    torso_strap(b, x0, y0, x1, y1, 0.050, "leather", inflate=0.013, thick=0.007)
    ang = math.atan2(y1 - y0, x1 - x0) + math.pi / 2
    for i, t in enumerate(np.linspace(0.20, 0.86, 7)):
        x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        p, R = b.on(x, y, 1, 0.026)
        j = "chest" if y > 1.24 else "spine"
        F = R @ rot_z(ang + (0.0 if ang > -1.0 else math.pi))
        up = F[:, 1] if F[1, 1] > 0 else -F[:, 1]
        b.rbox(p - up * 0.004, (0.020, 0.028, 0.012), "brown_dark", j, bevel=0.003, rot=F)
        if i % 3 == 2:
            b.revolve(p - up * 0.018, up, [(0.0, 0.0), (0.0090, 0.001), (0.0095, 0.004), (0.0095, 0.034), (0.0055, 0.040), (0.0060, 0.050), (0.0, 0.051)], "glass_clear", j, "metal", segs=12,
                      colors=["glass_clear"] * 4 + ["steel", "steel"])
        else:
            syringe(b, p - up * 0.020, up, j, "glass_serum" if i % 3 == 0 else "lens_amber", k=0.80)
    # the doctor's bag on the right hip, a green cross on its side
    q = b.ts.point(math.radians(160), 0.880, 0.080)
    F = rot_y(math.radians(-52))
    b.rbox(q, (0.230, 0.140, 0.110), "leather", "hips", bevel=0.026, rot=F, taper=(0.92, 0.62))
    b.rbox(q + v3(0, 0.074, 0), (0.214, 0.014, 0.040), "steel_dark", "hips", "metal", bevel=0.004, rot=F)
    for dx in (-0.045, 0.045):
        b.ball(q + v3(0, 0.086, 0) + F @ v3(dx, 0, 0), 0.008, "gold", "hips", "metal", rings=4, segs=8)
    h = [q + F @ v3(dx, dy, 0) for dx, dy in ((-0.050, 0.078), (-0.044, 0.112), (0.0, 0.124), (0.044, 0.112), (0.050, 0.078))]
    b.tube_path(h, [0.0065] * 5, "brown_dark", "hips", sides=8)
    fr = F[:, 2] if (F[:, 2] @ v3(q[0], 0, 0)) > 0 else -F[:, 2]
    for w, hh in ((0.046, 0.015), (0.015, 0.046)):
        b.rbox(q + fr * 0.0525 + v3(0, -0.012, 0), (w, hh, 0.006), "army", "hips", bevel=0.001, rot=F)
    b.revolve(q + fr * 0.0475 + v3(0, -0.012, 0), fr, [(0.036, 0.0), (0.036, 0.004), (0.0, 0.0045)], "cream", "hips", segs=22)
    torso_strap(b, 0.110, 1.46, -0.160, 1.06, 0.026, "brown_dark", inflate=0.010, thick=0.005)
    # red ribbon on the arm
    armband(b, "red", s="R")
    # head: a tired, exact woman of forty-five; tight bun with a grey streak, round glasses
    b.face(dict(skin=(226, 184, 160), lips=(146, 74, 70), lip_k=1.0, brows=(48, 36, 30), hair=(46, 36, 32), iris=(74, 92, 70), brow_w=0.80, brow_tilt=0.004, blush=0.20, lash=0.8,
                liner=0.35, lines=0.45, tired=0.75, seed=505),
           mood={"browDown": 0.22, "eyeSquint": 0.20, "mouthPress": 0.22, "browOuterUp": 0.12}, lash=0.8)
    h = b.hair("hair", seed=43)
    grey = lambda a, e: h.rng.choice(["hair_grey", "hair_grey_hi", "hair_grey_lo"], p=[0.6, 0.2, 0.2])
    h.cap(h=0.006)
    tie = (180.0, 12.0)
    streak = lambda i_a: None
    h.gather(tie, 46, h=(0.0005, 0.010, 0.013))
    h.gather(tie, 26, h=(0.0005, 0.014, 0.016), start=(2.0, 14.0), fill=0.8)
    # the grey streak, combed back from the brow over her right eye: grey strands between the dark ones
    for k, a in enumerate(np.linspace(-37, -11, 17)):
        d0 = direction(a, float(h.line(a)) + 1.0 + 1.5 * (k % 3))
        d1 = direction(-174 + 2 * k, 20 + 1.6 * k)
        h.lock(h.path(d0, d1, 11, (0.0015, 0.0160 + 0.0008 * (k % 3), 0.0175), 0.01, k), 0.0052 + 0.0014 * (k % 3), ("hair_grey_lo", "hair_greying_hi", "hair_grey", "hair_grey_lo", "hair_greying")[k % 5],
               soft=0.55, bulge=0.20, taper=(0.55, 1.0, 0.5))
    c = h.skull.at(direction(*tie), 0.030)[0]
    twisted_bun(b, c, "hair", r=0.044)
    for sx, a in ((1, 52), (-1, 56), (1, 60)):          # strands that came loose
        p0 = h.skull.at(direction(sx * a, float(h.line(a)) + 3), 0.004)[0]
        h.lock(h.fall(p0, (sx * 0.6, 0.0, 0.5), 0.105 + 0.012 * (a % 5), n=9, weight=4.5, clear=0.006, wave=0.012, phase=a), 0.0075, thick=0.0025, soft=0.4, taper=(0.6, 1.0, 0.05))
    glasses(b)
    # a surgeon's mask pulled down under the chin
    surgeon_knife(b, "weapon")
    surgeon_knife(b, "weapon_L")
    return sk, b


if __name__ == "__main__":
    main("irena", build, POSES)
