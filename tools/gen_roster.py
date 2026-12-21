"""Vesna Dray (third playable fighter, twin machetes) and the bosses Overseer Brask,
Warden Ilse Marr and Colonel Anton Kreutz. Same conventions as gen_characters.py.

Extra tracks used here (see glb.py):
  * "weaponL@aim": like "weapon@aim", for the left-hand weapon on the "weapon_L" bone.
  * "scale:<bone>": (s, -, -) uniform scale of an item bone, so an item can appear in a hand
    (a satchel charge, a pistol, a grenade, an ingot) only while it is being used. Every
    animation of a model keys these bones (they sit in its stance), hidden = 0.001.
"""
import math

import numpy as np

from gen_characters import (FOREARM, HAIR_SHADES, JOINTS, LEGS_NEUTRAL, LEGS_SQUAT, SINGLE_EDGE, Body, armband,
                            blade_sec, breathe_overlay, edged, outfit,
                            buckle, collar, last_pose, make_skeleton, merge, moustache, neckerchief, place, pouch,
                            prof_r, run_overlay, shirt_collar, shoulder_boards, stand_collar, sweep_arm, torso_strap,
                            stubble, tunic_skirt, wrap)
from glb import SPECIAL_TRACKS, Anim, evaluate_pose, normalize, rot_x, rot_y, rot_z, v3

HIDE = 0.001  # scale of an item bone while the item is not in use


# ---------------------------------------------------------------------------
# Shared pieces
# ---------------------------------------------------------------------------

def bare_hand(b: Body, s, glove, skin, ar=1.0):
    """Fist like Body.hand, but with a fingerless glove: leather back, bare fingers and thumb."""
    b.fist(s, glove, skin, skin, ar)


def ring_at(b: Body, joint_a, joint_b, t, r, h, color, joint, sides=8, mat="cloth"):
    """Band around the segment joint_a -> joint_b at fraction t, with rounded edges."""
    p0, p1 = b.P(joint_a) / b.s, b.P(joint_b) / b.s
    ax = p1 - p0
    e = min(0.003, h * 0.3)
    b.revolve(p0 + ax * t, ax, [(r - 0.004, -0.002), (r - 0.0005, e * 0.3), (r, e), (r, h - e), (r - 0.0005, h - e * 0.3),
                                (r - 0.004, h + 0.002)], color, joint, mat, segs=max(sides, b.res("arm")))


def bottle(b: Body, base, axis, joint, glass="dark_green", wick="cream", h=0.15, r=0.026):
    ax = normalize(v3(axis))
    b.revolve(base, ax, [(0.0, 0.0), (r * 0.85, 0.002), (r, 0.012), (r, h * 0.55), (r * 0.8, h * 0.68),
                         (r * 0.42, h * 0.8), (r * 0.42, h)], glass, joint, "metal", segs=10)
    b.revolve(base + ax * h, ax, [(r * 0.36, 0.0), (r * 0.5, 0.012), (r * 0.3, 0.028), (0.0, 0.034)], wick, joint,
              segs=8)


def pose_frames(sk, pose):
    """Global rotation and position of every bone of `sk` in a pose."""
    an = Anim("_", 1.0, pose)
    tracks = an.resolved(list(sk.names) + [t for t in SPECIAL_TRACKS if t in pose])
    local, off = evaluate_pose(sk, tracks, [], 0.0)
    G, P = {}, {}
    for n in sk.names:
        par = sk.parent[n]
        G[n] = local[n] if par is None else G[par] @ local[n]
        P[n] = sk.gpos[n] + off if par is None else P[par] + G[par] @ sk.local(n)
    return G, P


class posed:
    """Context manager: geometry modelled in the world space of `pose` (unscaled coordinates, as
    usual) is mapped back into the rest frame of `bone`, so it fits exactly in that pose."""

    def __init__(self, b: Body, pose, bone):
        G, P = pose_frames(b.sk, pose)
        self.b, self.R = b, G[bone].T
        self.t = b.sk.gpos[bone] - self.R @ P[bone]
        self.G, self.P = G, P

    def __enter__(self):
        self.b.g.push(rot=self.R, offset=self.t)
        return self

    def __exit__(self, *exc):
        self.b.g.pop()


def gauntlet(b: Body, s, color, rim, ar, t0=0.45, flare=1.25):
    """Flared work gauntlet cuff over the forearm."""
    fa, hd = b.P(f"forearm_{s}") / b.s, b.P(f"hand_{s}") / b.s
    ax = hd - fa
    L = float(np.linalg.norm(ax))
    r0 = prof_r(FOREARM, t0) * ar
    r1 = prof_r(FOREARM, 1.0) * ar
    b.revolve(fa + ax * t0, ax, [(r0 * flare + 0.002, -0.012), (r0 * flare + 0.01, -0.006),
                                 (r0 * flare + 0.012, 0.0), (r0 * 1.12 + 0.008, L * 0.12),
                                 (r0 * 1.04 + 0.006, L * 0.25), (r1 * 1.1 + 0.006, L * (1 - t0) + 0.01),
                                 (r1 * 1.0, L * (1 - t0) + 0.02)], color, f"forearm_{s}",
              segs=b.res("arm") + 2, colors=[rim, rim, color, color, color, color])


# ---------------------------------------------------------------------------
# Vesna Dray "the Wildcat": railway saboteur with two machetes
# ---------------------------------------------------------------------------

VS = 0.94  # ~1.71 m


def machete(b: Body, joint="weapon", tassel=None):
    """Broad machete: cord-wrapped grip with a steel pommel, brass bolster, blade with a straight
    spine (+Y) and a bellied edge (-Y) that sweeps up into the point. Blade from 0.085 to 0.6."""
    o = b.P(joint) / b.s
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    Z = (0, 0, 1)
    b.revolve(W(-0.098), Z, [(0.0, 0.0), (0.012, 0.002), (0.019, 0.008), (0.021, 0.018), (0.017, 0.03)],
              "steel_dark", joint, "metal", segs=10)
    wrap(b, o, -0.07, 0.062, 0.021, "leather", step=0.033, joint=joint, sides=10)
    collar(b, o, 0.064, 0.025, 0.024, "gold_dark", joint=joint, sides=10)
    st = [(0.084, -0.02, 0.016, 0.008), (0.11, -0.029, 0.02, 0.0078), (0.27, -0.04, 0.021, 0.0072),
          (0.44, -0.05, 0.021, 0.0066), (0.54, -0.055, 0.019, 0.006), (0.6, -0.045, 0.015, 0.0052)]
    rings = [place(o, t, blade_sec(e, bk, th, back_th=0.55), u=(0, 1, 0), v=(1, 0, 0)) for t, e, bk, th in st]
    rings.append([W(0.64, 0, 0.008)] * len(rings[0]))
    b.loft(rings, "steel", joint, "metal", smooth=False, cap0=True, colors=edged("steel", SINGLE_EDGE))
    for sx in (1, -1):  # darker forged flats along the spine
        b.seg(W(0.1, sx * 0.0028, 0.008), W(0.5, sx * 0.0024, 0.009), 0.009, 0.002, "steel_dark", joint,
              out=(sx, 0, 0), mat="metal")
    if tassel:  # rag knotted through the pommel
        b.ball(W(-0.1, 0, -0.012), (0.014, 0.016, 0.014), tassel, joint, rings=4, segs=8)
        b.strap([W(-0.1, 0, -0.016), W(-0.135, 0.002, -0.03), W(-0.17, 0.004, -0.05)], 0.022, 0.006, tassel, joint,
                outs=[(1, 0, 0)], widths=[0.014, 0.022, 0.02])


def satchel_charge(b: Body, c, R, joint, k=1.0):
    """Canvas-wrapped demolition charge with a carrying strap and a fuse cord (c = centre, R = frame)."""
    b.rbox(c, (0.15 * k, 0.1 * k, 0.07 * k), "khaki", joint, bevel=0.024 * k, rot=R)
    for dx in (-0.045, 0.045):  # binding straps
        b.rbox(c + R @ v3(dx * k, 0, 0), (0.016 * k, 0.104 * k, 0.074 * k), "brown_dark", joint, bevel=0.006 * k,
               rot=R)
    b.tube(c + R @ v3(0.05 * k, 0.05 * k, 0.0), c + R @ v3(0.07 * k, 0.075 * k, 0.02 * k), 0.005, 0.004, "black",
           joint, sides=6)
    b.ball(c + R @ v3(0.07 * k, 0.078 * k, 0.02 * k), 0.008, "red", joint, rings=3, segs=6)


def twisted_bun(b: Body, c, color, r=0.042):
    """Hair wound into a tight bun at the back of the head: a coil of two turns round a core,
    held by two crossed hairpins."""
    c = v3(c)
    out = normalize(v3(0, 0.25, -1))  # the bun faces back and a little up
    u = normalize(np.cross(out, v3(0, 1, 0)))
    w = np.cross(u, out)
    hi, lo = HAIR_SHADES.get(color, (color, color))
    b.ball(c + out * 0.004, (r * 0.92, r * 0.86, r * 0.7), lo, "head", rings=4, segs=10)  # core
    pts, rad = [], []
    n = 22
    for i in range(n):
        f = i / (n - 1)
        a = 2 * math.pi * 1.9 * f
        rr = r * (0.95 - 0.55 * f)
        pts.append(c + u * rr * math.cos(a) + w * rr * math.sin(a) + out * (0.012 + 0.03 * f))
        rad.append(0.018 * (1.0 - 0.45 * f))
    b.tube_path(pts, rad, color, "head", sides=7, colors=[(hi if k % 5 == 1 else color) for k in range(n - 1)])
    for sgn in (1, -1):  # hairpins
        p0 = c + out * 0.03 + u * sgn * 0.05 + w * 0.02
        p1 = c + out * 0.02 - u * sgn * 0.035 - w * 0.012
        b.seg(p0, p1, 0.004, 0.003, "steel_dark", "head", mat="metal", out=out)
        b.ball(p0, 0.0045, "steel", "head", "metal", rings=2, segs=5)


def bob_line(a, front=1.782, temple=1.748, side=1.69, back=1.635):
    """Hairline of the scalp under a bob: the forehead, the temples, round over the ears to the
    nape (the bob's clumps hang from it)."""
    d = abs((math.degrees(a) - 90.0 + 180.0) % 360.0 - 180.0)  # degrees away from the middle of the face
    if d < 40:
        return front - (front - temple) * (d / 40) ** 2
    if d < 70:
        t = (d - 40) / 30
        return temple + (side - temple) * t * t * (3 - 2 * t)
    return side + (back - side) * (d - 70) / 110


def _scalp(hs, x, z, out=0.0):
    """Point on top of the head straight above (x, z), pushed `out` away from the middle of the head."""
    lo, hi = 1.66, hs.rows[-1][0]
    for _ in range(30):
        y = (lo + hi) / 2
        _, rx, rzf, rzb, zc, nf, nb = hs.at(y)
        n = nf if z >= zc else nb
        inside = (abs(x) / rx) ** n + (abs(z - zc) / (rzf if z >= zc else rzb)) ** n <= 1.0
        lo, hi = (y, hi) if inside else (lo, y)
    p = v3(x, lo, z)
    return p + normalize(p - v3(0, 1.66, 0)) * out


def bob_hair(b: Body, part_x=0.036, seed=7):
    """Chin-length bob with a side parting: a thin layer over the scalp, and over it the hair in
    separate clumps that run from the parting over the head and hang straight to the jaw, each
    ending in its own tapered tip, a little curled under. The heavy side sweeps over one ear; on
    the parting side the hair is tucked behind the ear. A fringe swept across the forehead to the
    far temple, clear of the brows, so the face shows."""
    hs = b.hs
    rnd = np.random.default_rng(seed)
    b.hair_cap("hair", thick=0.006, puff=0.004, hairline=bob_line, ridges=0.0, jag=0.0, tuck=True)
    fall = 1.705  # below this the hair hangs straight instead of following the jaw

    def hang(a, y, out):
        q = hs.point(a, max(y, fall), out)
        q[1] = y
        return q

    def ang_of(p):
        _, rx, rzf, rzb, zc, _, _ = hs.at(min(p[1], 1.8))
        return math.atan2((p[2] - zc) / (rzf if p[2] >= zc else rzb), p[0] / rx)

    # (end angle in degrees round the head: 0 = her left, 90 = the face, 180 = her right, 270 = the back;
    #  root depth on the parting; tip height)
    clumps = []
    for a in range(150, 282, 10):  # the heavy side, over her right ear, and the back
        clumps.append((a, 0.07 - 0.135 * (a - 150) / 132, 1.6 + (0.006 if a < 180 else 0.0), -1))
    for a in (292, 303, 314, 325, 336, 347):  # the parting side, behind her left ear
        clumps.append((a, -0.065 + 0.085 * (a - 292) / 55, 1.606, 1))
    for i, (a_deg, zr, y_end, side) in enumerate(clumps):
        a_e = math.radians(a_deg)
        root = _scalp(hs, part_x + side * 0.009, zr, 0.011)
        a0 = ang_of(root)
        da = (a_e - a0 + math.pi) % (2 * math.pi) - math.pi
        y_end += float(rnd.uniform(-0.016, 0.01))
        a_t = a_e + float(rnd.uniform(-0.06, 0.06))
        pts = [root]
        for f, y, out in ((0.4, 1.792, 0.017), (0.75, 1.76, 0.024), (1.0, 1.71, 0.03), (1.0, 1.66, 0.032)):
            pts.append(hang(a0 + da * f, y, out))
        pts.append(hang(a_e, y_end + 0.018, 0.028))
        pts.append(hang(a_t, y_end, 0.016))  # the tip, curled in under
        w = 0.058 + float(rnd.uniform(-0.006, 0.008))
        col = "hair_hi" if i % 3 == 1 else "hair"
        b.lock(pts, [w * 0.95, w, w, w, w * 0.95, w * 0.6, 0.0], 0.024, col, centre=(0, 1.68, -0.01),
               sides=6)
    # the parting: a dark line of scalp between the two sides, from the forehead to the crown
    pts = [_scalp(hs, part_x, z, 0.0105) for z in (0.074, 0.04, 0.0, -0.04)]
    b.lock(pts, [0.008, 0.01, 0.01, 0.0], 0.004, "hair_lo", centre=(0, 1.68, -0.01), sides=4)
    # a loose strand left in front of her left ear
    pts = [_scalp(hs, part_x + 0.01, 0.07, 0.01), hang(math.radians(52), 1.775, 0.016),
           hang(math.radians(40), 1.73, 0.02), hang(math.radians(36), 1.68, 0.018), hang(math.radians(34), 1.635, 0.01)]
    b.lock(pts, [0.026, 0.03, 0.026, 0.016, 0.0], 0.014, "hair", centre=(0, 1.68, -0.01), sides=6)
    # the fringe: swept from the parting across the forehead to the far temple, above the brows
    for k, (pts2, w) in enumerate((([(part_x + 0.01, 1.796), (0.0, 1.786), (-0.05, 1.766), (-0.088, 1.742),
                                     (-0.1, 1.71)], 0.058),
                                   ([(part_x - 0.002, 1.79), (-0.012, 1.772), (-0.054, 1.752), (-0.082, 1.728)], 0.05),
                                   ([(part_x - 0.012, 1.784), (-0.02, 1.764), (-0.05, 1.748)], 0.04))):
        pts = []
        for j, (x, y) in enumerate(pts2):
            f = j / (len(pts2) - 1)
            pts.append(v3(x, y, hs.z(x, y) + 0.017 + 0.008 * math.sin(math.pi * f) - 0.006 * f))
        ws = [w * (0.75 + 0.25 * math.sin(math.pi * min(1.0, j / (len(pts) - 1) * 1.4))) for j in range(len(pts) - 1)]
        b.lock(pts, ws + [0.0], 0.02, "hair_hi" if k == 1 else "hair", centre=(0, 1.68, -0.01), sides=6)


def build_vesna():
    sk = make_skeleton(scale=VS, extra=[("weapon_L", "hand_L", (0.245, 0.87, 0.0)),
                                       ("satchel", "hand_L", (0.245, 0.9, 0.0))])
    b = Body(sk, scale=VS, hi=True)
    O = outfit("vesna")  # her garments' colours are outfit slots (glb.OUTFITS)
    b.bulk = 0.85  # athletic: strong arms and legs, not heavy ones
    b.hand = lambda s, color, ar=1.0: bare_hand(b, s, "leather", "skin", ar)
    b.torso(O("charcoal"), O("charcoal"), O("denim"), width=0.9, depth=0.95, bust=True)
    b.limbs(O("charcoal"), "skin", "leather", O("denim"), O("denim"), "black", arm_r=0.93, leg_r=0.94, tread_r=0.9,
            boot_top=0.32, worn=True, boot="laced", laces="brown_dark", cuff="leather", rolled=O("charcoal"),
            thigh_r=1.04)
    for s in ("L", "R"):  # shirt sleeve showing under the rolled jacket sleeve
        ring_at(b, f"forearm_{s}", f"hand_{s}", 0.2, 0.057 * 0.93 + 0.004, 0.012, "cream", f"forearm_{s}", sides=8)
    # short work jacket: waistband, open neck over a cream shirt, placket with brass buttons, pockets
    b.band(1.035, 1.075, 0.012, O("charcoal"), "spine")
    b.applique([(-0.026, 1.39), (0.026, 1.39), (0.062, 1.5), (-0.062, 1.5)], "cream", "chest", inflate=0.001,
               thick=0.003)
    shirt_collar(b, "cream", open_=0.04, r=0.06)
    for sx in (1, -1):  # broad jacket lapels
        b.applique([(sx * 0.024, 1.375), (sx * 0.075, 1.4), (sx * 0.118, 1.47), (sx * 0.072, 1.505),
                    (sx * 0.04, 1.47)][::sx], O("charcoal"), "chest", inflate=0.004, thick=0.007)
    b.applique([(-0.004, 1.06), (0.014, 1.06), (0.014, 1.25), (-0.004, 1.25)], "black", "spine", inflate=0.002,
               thick=0.004)
    b.applique([(-0.004, 1.22), (0.014, 1.22), (0.014, 1.385), (-0.004, 1.385)], "black", "chest", inflate=0.002,
               thick=0.004)
    for y, j in ((1.1, "spine"), (1.18, "spine"), (1.26, "chest"), (1.34, "chest")):
        b.button(0.005, y, "gold_dark", j, 0.0075, inflate=0.006)
    for sx in (1, -1):
        b.pocket(sx * 0.09, 1.155, 0.07, 0.07, O("charcoal"), O("charcoal"), "spine", inflate=0.006, button="gold_dark")
    p, R = b.on(0.085, 1.42, 1, 0.006)  # enamel depot tag (a plain number plate)
    b.rbox(p, (0.042, 0.026, 0.006), "gold_dark", "chest", "metal", bevel=0.003, rot=R)
    b.rbox(p + R @ v3(0, 0, 0.003), (0.032, 0.016, 0.004), "red_dark", "chest", bevel=0.0015, rot=R)
    neckerchief(b, O("red"), knot=True, r=0.9)
    armband(b, O("red"), arm_r=0.93)
    # trousers: belt, cargo pockets on the thighs
    b.band(0.985, 1.035, 0.014, "leather", "spine")
    buckle(b, 1.01, "steel", "spine", 0.02, w=0.04, h=0.036)
    for s, sx in (("L", 1), ("R", -1)):
        # cargo pocket on the outside of the thigh: a soft bellows with a flap and a press stud
        c, d, xx, zz, rx, rz = b.limb_sec(s, "thigh", 0.55)
        n = xx * sx
        side = c + n * (rx - 0.004)
        F = np.column_stack([np.cross(-d, n), -d, n])  # x: front-back, y: up the leg, z: out of the leg
        b.rbox(side + n * 0.012, (0.085, 0.11, 0.022), O("denim"), f"thigh_{s}", bevel=0.009, rot=F)
        b.rbox(side + n * 0.023 - d * 0.046, (0.09, 0.034, 0.012), O("charcoal"), f"thigh_{s}", bevel=0.005, rot=F)
        b.ball(side + n * 0.03 - d * 0.04, (0.006, 0.006, 0.004), "steel", f"thigh_{s}", "metal", rings=3, segs=6)
        # knee patch: a pad over the front of the knee
        c, d, xx, zz, rx, rz = b.limb_sec(s, "shin", -0.02)
        F = np.column_stack([np.cross(-d, zz), -d, zz])
        b.rbox(c + zz * (rz + 0.006), (0.07, 0.085, 0.016), O("denim"), f"shin_{s}", bevel=0.007, rot=F)
    # satchel on the right hip, strap across the body from the left shoulder
    torso_strap(b, 0.115, 1.46, -0.16, 1.07, 0.036, "brown", inflate=0.013, n=4)
    c = v3(-0.175, 0.95, -0.075)
    R = rot_y(math.radians(-60))
    b.rbox(c, (0.2, 0.17, 0.07), "khaki", "hips", bevel=0.026, rot=R)
    b.rbox(c + R @ v3(0, 0.045, 0.037), (0.206, 0.09, 0.012), "brown_dark", "hips", bevel=0.006, rot=R)
    for dx in (-0.055, 0.055):
        b.rbox(c + R @ v3(dx, 0.0, 0.044), (0.018, 0.07, 0.006), "leather", "hips", bevel=0.0025, rot=R)
        b.rbox(c + R @ v3(dx, -0.02, 0.048), (0.02, 0.016, 0.005), "steel", "hips", "metal", bevel=0.002, rot=R)
    b.strap([c + R @ v3(-0.1, 0.07, 0.0), v3(-0.15, 1.07, 0.03)], 0.03, 0.006, "brown", "hips")
    # two bottles in a leather holder at the back of the belt, a satchel charge on the left hip
    for i, dx in enumerate((0.0, 0.058)):
        bottle(b, v3(0.085 + dx, 0.875, -0.15 + dx * 0.4), (0.1, 1, -0.12), "spine")
    b.rbox((0.114, 0.94, -0.13), (0.13, 0.045, 0.06), "leather", "spine", bevel=0.01, rot=rot_y(0.38))
    satchel_charge(b, v3(0.17, 0.93, 0.04), rot_y(math.radians(80)), "spine", 0.85)
    pouch(b, -0.085, 1.0, "leather", "spine", 0.022, w=0.055, h=0.058, d=0.035, flap="brown_dark")
    # item bone: the satchel charge held by its strap (shown only in charge6)
    hd = b.P("satchel") / b.s
    satchel_charge(b, hd + v3(0.0, -0.15, 0.02), rot_x(0.2), "satchel", 1.25)
    b.strap([hd + v3(0.0, 0.0, 0.0), hd + v3(0.0, -0.09, 0.02)], 0.024, 0.006, "brown", "satchel")
    # head: dark bob with a side parting and a swept fringe, small scar on the cheek
    b.neck_head("skin", eyes="iris_grey", jaw=0.9, female=True, brows="hair", lips="lip", neck_r=0.95,
                brow=(-0.0005, 0.0012, 0.85))
    hs = b.hs
    bob_hair(b)
    x = 0.05
    b.seg((x, 1.69, hs.z(x, 1.69) + 0.002), (x + 0.012, 1.655, hs.z(x + 0.012, 1.655) + 0.002), 0.004, 0.002,
          "skin_dark", "head", out=(0.4, 0, 1))
    machete(b, "weapon", tassel="red")
    machete(b, "weapon_L")
    return sk, b.g


# ---------------------------------------------------------------------------
# Vesna animations
# ---------------------------------------------------------------------------

CENTRE = ("hips", "spine", "chest", "neck", "head")


def mirror(pose):
    """Left/right mirror of a pose (also swaps the two weapons' aims)."""
    out = {}
    for k, (x, y, z) in pose.items():
        if k == "root":
            out[k] = (-x, y, z)
        elif k == "weapon@aim":
            out["weaponL@aim"] = (-x, y, -z)
        elif k == "weaponL@aim":
            out["weapon@aim"] = (-x, y, -z)
        elif k.endswith("_L") or k.endswith("_R"):
            out[k[:-1] + ("R" if k.endswith("L") else "L")] = (x, -y, -z)
        elif k in CENTRE:
            out[k] = (x, -y, -z)
        else:
            out[k] = (x, y, z)
    return out


def sweep_l(yaw, lift=-82, bend=-18):
    """Left arm held out and swept round the body (mirror of sweep_arm)."""
    return {"upperarm_L": (0, -yaw, -lift), "forearm_L": (bend, 0, 0)}


def fix_getup2(A, extra=()):
    """Like gen_characters.fix_getup, but keeps the extra tracks (second weapon, item bones)."""
    kd = next(a for a in A if a.name == "knockdown")
    gu = next(a for a in A if a.name == "getup")
    bones = [j[0] for j in JOINTS] + ["weapon@aim", "ikL"] + list(extra)
    end = last_pose(kd, bones)
    st = dict(gu.base)
    gu.base = dict(end)
    gu.keys = []
    gu.key(0.0, end)
    gu.key(gu.length * 0.42, {"root": (0, -0.55, -0.1), "hips": (-20, 0, 0), "spine": (35, 0, 0), "head": (0, 0, 0),
                              **LEGS_SQUAT, "upperarm_L": (-30, 0, 30), "upperarm_R": (-30, 0, -20)}, "smooth")
    gu.key(gu.length, st, "smooth")


V_LEGS = {"thigh_L": (-40, 8, 12), "shin_L": (56, 0, 0), "foot_L": (-14, -8, 0),
          "thigh_R": (14, -14, -12), "shin_R": (46, 0, 0), "foot_R": (-56, 12, 0)}
V_WIDE = {"thigh_L": (-46, 12, 18), "shin_L": (60, 0, 0), "foot_L": (-14, -10, 0),
          "thigh_R": (24, -12, -20), "shin_R": (44, 0, 0), "foot_R": (-62, 10, 0)}
V_LUNGE = {"thigh_L": (-80, 6, 10), "shin_L": (88, 0, 0), "foot_L": (-8, 0, 0),
           "thigh_R": (34, -6, -8), "shin_R": (30, 0, 0), "foot_R": (-56, 0, 0)}
V_TUCK = {"thigh_L": (-110, 0, 10), "shin_L": (130, 0, 0), "foot_L": (-20, 0, 0),
          "thigh_R": (-100, 0, -10), "shin_R": (135, 0, 0), "foot_R": (-20, 0, 0)}
VESNA_STANCE = merge(V_LEGS, {
    "root": (0, -0.12, 0), "hips": (0, -18, 0), "spine": (16, -4, 0), "chest": (4, -6, 0), "neck": (0, 10, 0),
    "head": (-14, 12, 0),
    "upperarm_R": (-28, 0, -18), "forearm_R": (-58, 0, 0), "hand_R": (0, 0, 0), "weapon@aim": (-18, 32, 0),
    "upperarm_L": (-18, 0, 20), "forearm_L": (-62, 0, 0), "hand_L": (0, 0, 0), "weaponL@aim": (28, 36, 0),
    "scale:satchel": (HIDE, 0, 0),
})
GUARD_R = {"upperarm_R": (-40, 0, -28), "forearm_R": (-115, 0, 0), "weapon@aim": (-10, -40, 0)}  # blade up by the face
GUARD_L = mirror(GUARD_R)
CHAMBER_R = {"upperarm_R": (15, 0, -22), "forearm_R": (-115, 0, 0), "weapon@aim": (0, 0, 90)}  # pulled back to stab
STAB_R = {"upperarm_R": (-84, 0, -6), "forearm_R": (-6, 0, 0), "weapon@aim": (4, 2, 90)}
HIGH_R = {"upperarm_R": (-150, 0, -45), "forearm_R": (-40, 0, 0), "weapon@aim": (-40, -120, 0)}  # cocked overhead
LOW_BACK_R = {"upperarm_R": (35, 0, -20), "forearm_R": (-10, 0, 0), "weapon@aim": (-20, 120, 180)}  # trailing low


def vesna_anims():
    A = []
    S = VESNA_STANCE
    M = mirror
    hide, show = {"scale:satchel": (HIDE, 0, 0)}, {"scale:satchel": (1, 0, 0)}

    a = Anim("idle", 2.0, S, loop=True)
    a.overlay(breathe_overlay(2.0, amt=2.5, bob=0.01))
    a.overlay(lambda bone, t: (0, 0, 4 * math.sin(math.pi * t)) if bone == "forearm_R" else
              ((0, 0, -4 * math.sin(math.pi * t + 1)) if bone == "forearm_L" else None))
    A.append(a)

    run = merge(S, LEGS_NEUTRAL, {"root": (0, -0.05, 0), "hips": (0, 0, 0), "spine": (24, 0, 0), "chest": (4, 0, 0),
                                  "neck": (0, 0, 0), "head": (-20, 0, 0),
                                  "upperarm_R": (10, 0, -16), "forearm_R": (-50, 0, 0), "weapon@aim": (-20, 150, 180),
                                  "upperarm_L": (10, 0, 16), "forearm_L": (-50, 0, 0), "weaponL@aim": (20, 150, 180)})
    a = Anim("run", 0.5, run, loop=True)
    a.overlay(run_overlay(0.5, amp=62, knee=115, bob=0.06, arm=0, twist=9, lean=6, duty=0.2, speed=8.3))
    w = 2 * math.pi / 0.6
    a.overlay(lambda bone, t: (-45 * math.sin(w * t), 0, 0) if bone == "upperarm_R" else
              ((45 * math.sin(w * t), 0, 0) if bone == "upperarm_L" else
               ((-25 + 20 * math.sin(w * t), 0, 0) if bone == "forearm_R" else
                ((-25 - 20 * math.sin(w * t), 0, 0) if bone == "forearm_L" else None))))
    A.append(a)

    # --- light combo -------------------------------------------------------------
    a = Anim("atk1", 0.42, S)  # quick right slash, high right to low left
    a.key(0.06, merge(V_WIDE, GUARD_L, {"hips": (0, -40, 0), "chest": (0, -20, 0), "spine": (10, -10, 0),
                                       "upperarm_R": (-120, -40, -60), "forearm_R": (-50, 0, 0),
                                       "weapon@aim": (-110, -40, 70)}), "out")
    a.key(0.15, {"hips": (0, 20, 0), "chest": (0, 22, 0), "spine": (20, 14, 0), **sweep_arm(125, lift=-45, bend=-10),
                 "weapon@aim": (95, 25, 70), "root": (0, -0.16, 0.08)}, "snap")
    a.key(0.24, {**sweep_arm(140, lift=-40, bend=-12), "weapon@aim": (120, 32, 70)}, "out")
    a.key(0.42, S)
    a.hit(0.12)
    A.append(a)

    a = Anim("atk2", 0.42, S)  # left slash, mirrored
    a.key(0.06, merge(M(V_WIDE), GUARD_R, M({"hips": (0, -40, 0), "chest": (0, -20, 0), "spine": (10, -10, 0),
                                              "upperarm_R": (-120, -40, -60), "forearm_R": (-50, 0, 0),
                                              "weapon@aim": (-110, -40, 70)})), "out")
    a.key(0.15, M({"hips": (0, 20, 0), "chest": (0, 22, 0), "spine": (20, 14, 0),
                   **sweep_arm(125, lift=-45, bend=-10), "weapon@aim": (95, 25, 70), "root": (0, -0.16, 0.08)}),
          "snap")
    a.key(0.24, M({**sweep_arm(140, lift=-40, bend=-12), "weapon@aim": (120, 32, 70)}), "out")
    a.key(0.42, S)
    a.hit(0.12)
    A.append(a)

    a = Anim("atk3", 0.52, S)  # X cross-slash: right blade, then left blade, both from high outside
    hi_r = {"upperarm_R": (-150, -20, -50), "forearm_R": (-35, 0, 0), "weapon@aim": (-60, -110, 30)}
    lo_r = {"upperarm_R": (-40, 55, -25), "forearm_R": (-15, 0, 0), "weapon@aim": (70, 60, 30)}
    a.key(0.07, merge(V_WIDE, hi_r, M(hi_r), {"root": (0, -0.06, -0.04), "spine": (-6, 0, 0), "hips": (0, -5, 0),
                                              "chest": (-6, 0, 0), "head": (-8, 5, 0)}), "out")
    a.key(0.15, merge(lo_r, {"spine": (24, 8, 0), "chest": (6, 8, 0), "root": (0, -0.18, 0.08)}), "snap")
    a.key(0.27, merge(M(lo_r), {"spine": (28, -8, 0), "chest": (8, -10, 0), "root": (0, -0.2, 0.1)}), "snap")
    a.key(0.36, {}, "smooth")
    a.key(0.52, S)
    a.hit(0.14, 0.26)
    A.append(a)

    a = Anim("atk4", 0.5, S)  # spinning backhand (clockwise spin, right blade leading through the front)
    a.key(0.06, merge(V_WIDE, GUARD_L, {"hips": (0, 40, 0), "chest": (0, 20, 0), "root": (0, -0.14, 0),
                                       "upperarm_R": (-60, 80, -40), "forearm_R": (-100, 0, 0),
                                       "weapon@aim": (90, 10, -90)}), "out")
    a.key(0.22, {"hips": (0, -330, 0), "chest": (0, -8, 0), **sweep_arm(-10, lift=-80, bend=-6),
                 "weapon@aim": (-95, 4, -90), "root": (0, -0.16, 0.06)}, "lin")
    a.key(0.32, {"hips": (0, -350, 0), **sweep_arm(-20, lift=-70, bend=-10), "weapon@aim": (-115, 10, -90)}, "out")
    a.key(0.5, merge(S, {"hips": (0, -378, 0)}))
    a.hit(0.2)
    A.append(a)

    a = Anim("atk5", 0.62, S)  # three rapid alternating stabs
    a.key(0.05, merge(V_WIDE, CHAMBER_R, M(CHAMBER_R), {"hips": (0, -10, 0), "spine": (18, 0, 0), "chest": (4, 0, 0),
                                                         "root": (0, -0.14, 0)}), "out")
    t = 0.05
    for i in range(3):
        side = (lambda p: p) if i % 2 == 0 else M
        a.key(t + 0.07, merge(side(STAB_R), side(M(CHAMBER_R)),
                              side({"chest": (0, 28, 0), "hips": (0, 10, 0), "root": (0, -0.16, 0.12)})), "snap")
        a.key(t + 0.12, side(CHAMBER_R), "smooth")
        t += 0.12
    a.key(0.62, S)
    a.hit(0.12, 0.24, 0.36)
    A.append(a)

    a = Anim("atk6", 0.65, S)  # short leap, twin downward slash
    a.key(0.08, merge(LEGS_SQUAT, {"root": (0, -0.24, 0), "spine": (26, 0, 0), "hips": (0, 0, 0), "chest": (0, 0, 0),
                                   **LOW_BACK_R, **M(LOW_BACK_R)}), "out")
    a.key(0.2, merge(V_TUCK, HIGH_R, M(HIGH_R), {"root": (0, 0.3, 0.12), "spine": (-14, 0, 0), "chest": (-8, 0, 0),
                                                 "head": (-10, 0, 0)}), "out")
    down_r = {"upperarm_R": (-50, 0, -16), "forearm_R": (-12, 0, 0), "weapon@aim": (-14, 62, 0)}
    a.key(0.27, merge(LEGS_SQUAT, down_r, M(HIGH_R), {"root": (0, -0.24, 0.25), "spine": (30, 6, 0),
                                                      "chest": (8, 6, 0)}), "snap")
    a.key(0.41, merge(M(down_r), {"spine": (36, -6, 0), "chest": (10, -6, 0), "root": (0, -0.22, 0.26)}), "snap")
    a.key(0.5, {}, "smooth")
    a.key(0.65, S)
    a.hit(0.26, 0.4)
    A.append(a)

    a = Anim("atk7", 0.9, S)  # whirling spin with both blades, wide double slash to finish
    wide = merge(sweep_arm(30, lift=-80, bend=-6), sweep_l(30, lift=-80, bend=-6))
    a.key(0.08, merge(V_WIDE, wide, {"root": (0, -0.14, 0), "hips": (0, 30, 0), "weapon@aim": (-80, 0, 90),
                                     "weaponL@aim": (100, 0, 90)}), "out")
    a.key(0.5, {"hips": (0, 30 + 540, 0), "weapon@aim": (-75, 0, 90), "weaponL@aim": (105, 0, 90)}, "lin")
    cross = merge({"upperarm_R": (-70, 50, -20), "forearm_R": (-40, 0, 0), "weapon@aim": (70, -30, -90)},
                  M({"upperarm_R": (-70, 50, -20), "forearm_R": (-40, 0, 0), "weapon@aim": (70, -30, -90)}))
    a.key(0.58, merge(cross, LEGS_SQUAT, {"hips": (0, 540 + 180, 0), "root": (0, -0.24, 0), "spine": (26, 0, 0)}),
          "out")
    a.key(0.68, merge(sweep_arm(-10, lift=-70, bend=-6), sweep_l(-10, lift=-70, bend=-6), V_WIDE,
                      {"weapon@aim": (-100, 10, -90), "weaponL@aim": (100, 10, 90), "spine": (14, 0, 0),
                       "root": (0, -0.2, 0.06), "head": (-10, 0, 0)}), "snap")
    a.key(0.76, {}, "smooth")
    a.key(0.9, merge(S, {"hips": (0, 720 - 18, 0)}))
    a.hit(0.18, 0.32, 0.46, 0.66)
    A.append(a)

    # Cross Fang: both blades together, four scissor cuts (down, up, down, up) while stepping in,
    # then a crouch and a backflip that opens with a rising double slash.
    a = Anim("atk8", 1.0, S)
    a.chain = (0.012, 1.0)  # fast flip: keep the blades on the arms
    hi_r = {"upperarm_R": (-150, -20, -50), "forearm_R": (-35, 0, 0), "weapon@aim": (-60, -110, 30)}
    lo_r = {"upperarm_R": (-58, 58, -20), "forearm_R": (-12, 0, 0), "weapon@aim": (96, 26, 40)}
    lo_l = M({"upperarm_R": (-44, 62, -22), "forearm_R": (-16, 0, 0), "weapon@aim": (92, 36, 40)})
    x_hi = merge(hi_r, M(hi_r), {"spine": (-4, 0, 0), "chest": (-6, 0, 0), "head": (-8, 0, 0)})
    x_lo = merge(lo_r, lo_l, {"spine": (26, 0, 0), "chest": (8, 0, 0), "head": (-20, 0, 0)})
    a.key(0.067, merge(V_WIDE, x_hi, {"root": (0, -0.08, -0.02), "hips": (0, -6, 0)}), "out")
    for i, (t, pose) in enumerate(((0.133, x_lo), (0.2, x_hi), (0.267, x_lo), (0.333, x_hi))):
        a.key(t, merge(pose, M(V_WIDE) if i % 2 else V_WIDE,
                       {"root": (0, -0.2 if pose is x_lo else -0.1, 0.06 * (i + 1)),
                        "hips": (0, 8 if i % 2 else -8, 0)}), "snap")
    tuck_arms = {"upperarm_R": (-40, 0, -10), "forearm_R": (-120, 0, 0), "weapon@aim": (-10, 150, 0),
                 "upperarm_L": (-40, 0, 10), "forearm_L": (-120, 0, 0), "weaponL@aim": (10, 150, 0)}
    a.key(0.4, merge(LEGS_SQUAT, x_lo, {"root": (0, -0.26, 0.2), "hips": (0, -18, 0), "spine": (30, 0, 0)}), "out")
    up_r = {"upperarm_R": (-170, 0, -20), "forearm_R": (-12, 0, 0), "weapon@aim": (-12, -125, 180)}
    a.key(0.467, merge(up_r, M(up_r), {"root": (0, 0.42, 0.12), "hips": (-62, -18, 0), "spine": (-14, 0, 0),
                                       "chest": (-8, 0, 0), "head": (-10, 0, 0), "thigh_L": (-30, 0, 5),
                                       "shin_L": (30, 0, 0), "foot_L": (20, 0, 0), "thigh_R": (8, 0, -5),
                                       "shin_R": (14, 0, 0), "foot_R": (25, 0, 0)}), "out")
    a.key(0.5, merge(V_TUCK, {"root": (0, 0.78, 0.06), "hips": (-118, -18, 0), "spine": (14, 0, 0)}), "lin")
    a.key(0.567, merge(V_TUCK, tuck_arms, {"root": (0, 1.04, -0.04), "hips": (-200, -18, 0), "spine": (30, 0, 0),
                                           "chest": (16, 0, 0), "neck": (20, 0, 0), "head": (20, 0, 0)}), "lin")
    land = merge(LEGS_SQUAT, sweep_arm(-30, lift=-50, bend=-8), sweep_l(-30, lift=-50, bend=-8),
                 {"weapon@aim": (-110, 40, -90), "weaponL@aim": (110, 40, 90), "root": (0, -0.26, -0.18),
                  "hips": (-360, -18, 0), "spine": (28, 0, 0), "chest": (6, 0, 0), "neck": (0, 0, 0),
                  "head": (-26, 0, 0)})
    a.key(0.667, land, "out")
    a.key(0.78, {"root": (0, -0.24, -0.16)}, "smooth")
    a.key(1.0, merge(S, {"hips": (-360, -18, 0)}))
    a.hit(0.12, 0.19, 0.26, 0.33, 0.46)
    A.append(a)

    # --- charge attacks ------------------------------------------------------------------
    a = Anim("charge1", 0.75, S)  # rising slash launcher
    a.key(0.14, merge(LEGS_SQUAT, LOW_BACK_R, M(LOW_BACK_R), {"root": (0, -0.25, 0), "spine": (34, 0, 0),
                                                              "hips": (0, 0, 0), "chest": (6, 0, 0)}), "out")
    up_r = {"upperarm_R": (-170, 0, -20), "forearm_R": (-12, 0, 0), "weapon@aim": (-12, -125, 180)}
    a.key(0.28, merge(up_r, M(up_r), {"root": (0, 0.16, 0.12), "spine": (-16, 0, 0), "chest": (-8, 0, 0),
                                      "head": (-16, 0, 0), "thigh_L": (-30, 0, 5), "shin_L": (30, 0, 0),
                                      "foot_L": (20, 0, 0), "thigh_R": (8, 0, -5), "shin_R": (14, 0, 0),
                                      "foot_R": (25, 0, 0)}), "snap")
    a.key(0.45, {}, "smooth")
    a.key(0.75, S)
    a.hit(0.26)
    A.append(a)

    a = Anim("charge2", 1.0, S)  # flurry of alternating slashes, stepping forward
    hits = [round(0.15 + 0.13 * i, 3) for i in range(6)]
    slash_hi = {"upperarm_R": (-130, -30, -55), "forearm_R": (-45, 0, 0), "weapon@aim": (-90, -35, 70)}
    slash_lo = {"upperarm_R": (-55, 60, -35), "forearm_R": (-14, 0, 0), "weapon@aim": (85, 30, 70)}
    a.key(0.06, merge(V_WIDE, slash_hi, GUARD_L, {"hips": (0, -30, 0), "root": (0, -0.14, 0)}), "out")
    for i, h in enumerate(hits):
        side = (lambda p: p) if i % 2 == 0 else M
        legs = V_WIDE if i % 2 == 0 else M(V_WIDE)
        a.key(h + 0.01, merge(side(slash_lo), side(M(slash_hi)), legs,
                              side({"hips": (0, 24, 0), "chest": (0, 16, 0), "spine": (20, 0, 0),
                                    "root": (0, -0.18, 0.06)})), "snap")
    a.key(0.9, {}, "smooth")
    a.key(1.0, S)
    a.hit(*hits)
    A.append(a)

    a = Anim("charge3", 0.9, S)  # leaping spin, landing slam
    a.key(0.1, merge(LEGS_SQUAT, LOW_BACK_R, M(LOW_BACK_R), {"root": (0, -0.24, 0), "spine": (30, 0, 0),
                                                             "hips": (0, 0, 0), "chest": (0, 0, 0)}), "out")
    a.key(0.38, merge(V_TUCK, sweep_arm(40, lift=-75, bend=-8), sweep_l(40, lift=-75, bend=-8),
                      {"root": (0, 0.5, 0.15), "hips": (0, 360, 0), "spine": (6, 0, 0), "weapon@aim": (-60, -10, 90),
                       "weaponL@aim": (60, -10, -90)}), "out")
    a.key(0.44, merge(HIGH_R, M(HIGH_R), {"root": (0, 0.3, 0.2), "hips": (0, 360, 0), "spine": (-12, 0, 0)}), "smooth")
    slam = {"upperarm_R": (-58, 0, -10), "forearm_R": (-8, 0, 0), "weapon@aim": (-8, 75, 0)}
    a.key(0.5, merge(LEGS_SQUAT, slam, M(slam), {"root": (0, -0.27, 0.28), "spine": (40, 0, 0), "chest": (10, 0, 0),
                                                 "head": (-20, 0, 0)}), "in")
    a.key(0.68, {}, "smooth")
    a.key(0.9, merge(S, {"hips": (0, 360 - 18, 0)}))
    a.hit(0.5)
    A.append(a)

    a = Anim("charge4", 0.8, S)  # dash-through slash: blades drawn at the left hip, cut, extended back
    draw = {"upperarm_R": (-40, 70, -20), "forearm_R": (-70, 0, 0), "weapon@aim": (120, 30, 90),
            "upperarm_L": (-10, 0, 30), "forearm_L": (-80, 0, 0), "weaponL@aim": (150, 40, 90)}
    a.key(0.1, merge(V_WIDE, draw, {"root": (0, -0.22, -0.05), "hips": (0, 30, 0), "spine": (30, 10, 0),
                                    "chest": (6, 10, 0), "head": (-20, -10, 0)}), "out")
    back = {"upperarm_R": (62, -10, -22), "forearm_R": (-4, 0, 0), "weapon@aim": (-165, 24, -90),
            "upperarm_L": (62, 10, 22), "forearm_L": (-4, 0, 0), "weaponL@aim": (165, 24, 90)}
    a.key(0.24, merge(V_LUNGE, back, {"root": (0, -0.3, 0.3), "hips": (0, -10, 0), "spine": (44, 0, 0),
                                      "chest": (10, 0, 0), "neck": (0, 0, 0), "head": (-34, 0, 0)}), "snap")
    a.key(0.52, {"root": (0, -0.29, 0.3)}, "smooth")
    a.key(0.8, S)
    a.hit(0.24)
    A.append(a)

    a = Anim("charge5", 1.1, S)  # hop into a tornado spin
    hits = [0.2, 0.36, 0.53, 0.69, 0.85]
    a.key(0.08, merge(LEGS_SQUAT, wide, {"root": (0, -0.26, 0), "spine": (20, 0, 0), "hips": (0, 0, 0),
                                         "weapon@aim": (-80, 0, 90), "weaponL@aim": (100, 0, 90)}), "out")
    a.key(0.2, merge(V_TUCK, {"root": (0, 0.3, 0.05), "hips": (0, 200, 0), "spine": (4, 0, 0)}), "out")
    a.key(0.85, {"root": (0, 0.24, 0.05), "hips": (0, 200 + 900, 0), "weapon@aim": (-75, 6, 90),
                 "weaponL@aim": (105, 6, 90)}, "lin")
    a.key(0.95, merge(LEGS_SQUAT, {"root": (0, -0.26, 0.05), "hips": (0, 1080 + 60, 0), "spine": (24, 0, 0)}), "in")
    a.key(1.1, merge(S, {"hips": (0, 1080 - 18, 0)}))
    a.hit(*hits)
    A.append(a)

    a = Anim("charge6", 0.9, S)  # satchel charge: grab from the belt, underhand lob, hop back
    grab = {"upperarm_L": (-8, -30, 12), "forearm_L": (-30, 0, 0), "weaponL@aim": (110, 70, 0)}
    a.key(0.1, merge(V_WIDE, grab, GUARD_R, hide, {"hips": (0, 20, 0), "spine": (22, 10, 0), "root": (0, -0.16, 0),
                                                   "head": (-6, -10, 0)}), "out")
    a.key(0.12, show, "lin")
    a.key(0.26, merge({"upperarm_L": (55, 0, 18), "forearm_L": (-20, 0, 0), "weaponL@aim": (150, 40, 0),
                       "hips": (0, 30, 0), "spine": (14, 14, 0), "root": (0, -0.2, -0.02)}, M(V_WIDE)), "smooth")
    a.key(0.36, merge({"upperarm_L": (-78, 0, 12), "forearm_L": (-8, 0, 0), "weaponL@aim": (20, -40, 0),
                       "hips": (0, -15, 0), "spine": (6, -14, 0), "root": (0, -0.08, 0.06)}, V_WIDE), "snap")
    a.key(0.365, hide, "lin")
    a.key(0.42, {"upperarm_L": (-115, 0, 16), "forearm_L": (-15, 0, 0), "weaponL@aim": (20, -80, 0)}, "out")
    a.key(0.5, merge(V_TUCK, {"root": (0, 0.2, -0.3), "spine": (-6, 0, 0), "upperarm_L": (-60, 0, 30),
                              "forearm_L": (-40, 0, 0), "weaponL@aim": (30, -20, 0)}), "out")
    a.key(0.62, merge(LEGS_SQUAT, {"root": (0, -0.22, -0.42), "spine": (26, 0, 0)}), "in")
    a.key(0.9, merge(S, {"root": (0, -0.12, 0)}))
    a.hit(0.36)
    A.append(a)

    # Wildcat Buzzsaw: a low coil, then she hurls herself forward curled into a ball with both arms
    # flung out, rolling three times about her line of flight like a saw blade (tipped towards the
    # camera, edges leading), and lands in a crouch with both blades swept out.
    a = Anim("charge7", 1.3, S)
    a.chain = (0.01, 1.0)  # fast roll: keep the blades on the arms
    a.key(0.133, merge(LEGS_SQUAT, LOW_BACK_R, M(LOW_BACK_R), {"root": (0, -0.26, -0.04), "hips": (0, 0, 0),
                                                               "spine": (34, 0, 0), "chest": (6, 0, 0),
                                                               "head": (-26, 0, 0)}), "out")
    saw = merge(V_TUCK, {"upperarm_R": (-10, 0, -84), "forearm_R": (-8, 0, 0), "weapon@aim": (-90, 0, 0),
                         "upperarm_L": (-10, 0, 84), "forearm_L": (-8, 0, 0), "weaponL@aim": (90, 0, 180),
                         "spine": (16, 0, 0), "chest": (6, 0, 0), "neck": (10, 0, 0), "head": (6, 0, 0)})
    a.key(0.233, merge(saw, {"root": (0, 0.7, 0.18), "hips": (24, 0, 40)}), "out")
    a.key(0.867, merge(saw, {"root": (0, 0.66, 0.2), "hips": (24, 0, 1080)}), "lin")
    fin = merge(sweep_arm(-20, lift=-55, bend=-6), sweep_l(-20, lift=-55, bend=-6), LEGS_SQUAT,
                {"weapon@aim": (-120, 40, -90), "weaponL@aim": (120, 40, 90), "spine": (30, 0, 0),
                 "root": (0, -0.28, 0.12), "head": (-30, 0, 0), "hips": (0, 0, 1080), "chest": (6, 0, 0),
                 "neck": (0, 0, 0)})
    a.key(0.967, fin, "out")
    a.key(1.08, {"root": (0, -0.26, 0.1)}, "smooth")
    a.key(1.3, merge(S, {"hips": (0, -18, 1080)}))
    a.hit(*[round(0.27 + 0.08 * i, 3) for i in range(8)], 0.97)
    A.append(a)

    # --- musou: "Rail Breaker" - a chain of blurred dash-slashes ---------------------------------
    a = Anim("musou", 2.6, S)
    cross_hi = merge(HIGH_R, M(HIGH_R))
    a.key(0.15, merge(LEGS_SQUAT, {"upperarm_R": (-60, 60, -20), "forearm_R": (-60, 0, 0),
                                   "weapon@aim": (50, -60, -90), "upperarm_L": (-60, -60, 20),
                                   "forearm_L": (-60, 0, 0), "weaponL@aim": (-50, -60, 90),
                                   "root": (0, -0.24, 0), "spine": (26, 0, 0), "head": (-24, 0, 0)}), "out")
    a.key(0.38, merge(V_WIDE, wide, {"root": (0, -0.12, 0), "spine": (-8, 0, 0), "head": (-14, 0, 0),
                                     "weapon@aim": (-80, -20, 90), "weaponL@aim": (80, -20, -90)}), "out")
    dirs = [0, 140, -100, 40, -170, 85, -45, 175, -85, 25]
    hits = [round(0.5 + 0.17 * i, 3) for i in range(10)]
    for i, (yaw, h) in enumerate(zip(dirs, hits)):
        side = (lambda p: p) if i % 2 == 0 else M
        a.key(h - 0.07, merge(side(merge(V_WIDE, slash_hi, GUARD_L)),
                              {"hips": (0, yaw - 20 * (1 if i % 2 == 0 else -1), 0), "root": (0, -0.16, -0.06)}),
              "out")
        a.key(h + 0.01, merge(side(merge(V_LUNGE, slash_lo, M(LOW_BACK_R))),
                              {"hips": (0, yaw + 25 * (1 if i % 2 == 0 else -1), 0), "spine": (30, 0, 0),
                               "root": (0, -0.25, 0.32)}), "snap")
    a.key(2.12, merge(LEGS_SQUAT, cross, {"hips": (0, 360, 0), "root": (0, -0.24, 0), "spine": (24, 0, 0),
                                          "head": (-16, 0, 0)}), "out")
    fin = merge(sweep_arm(-20, lift=-55, bend=-6), sweep_l(-20, lift=-55, bend=-6), LEGS_SQUAT,
                {"weapon@aim": (-120, 40, -90), "weaponL@aim": (120, 40, 90), "spine": (30, 0, 0),
                 "root": (0, -0.3, 0.05), "head": (-30, 0, 0), "hips": (0, 360, 0), "chest": (6, 0, 0)})
    a.key(2.31, fin, "snap")
    a.key(2.45, fin, "smooth")
    a.key(2.6, merge(S, {"hips": (0, 360 - 18, 0)}))
    a.hit(*hits, 2.3)
    A.append(a)

    # --- movement, reactions --------------------------------------------------------------------
    a = Anim("dodge", 0.42, S)  # forward roll, blades tucked along the forearms
    tuck_arms = {"upperarm_R": (-40, 0, -10), "forearm_R": (-120, 0, 0), "weapon@aim": (-10, 150, 0),
                 "upperarm_L": (-40, 0, 10), "forearm_L": (-120, 0, 0), "weaponL@aim": (10, 150, 0)}
    curl = {"spine": (50, 0, 0), "chest": (30, 0, 0), "neck": (35, 0, 0), "head": (30, 0, 0)}
    a.key(0.06, merge(LEGS_SQUAT, tuck_arms, curl, {"root": (0, -0.29, 0.05), "hips": (25, 0, 0)}), "out")
    a.key(0.14, merge(V_TUCK, {"root": (0, -0.4, 0.18), "hips": (110, 0, 0)}), "lin")
    a.key(0.22, {"root": (0, -0.25, 0.28), "hips": (220, 0, 0)}, "lin")
    a.key(0.31, merge(LEGS_SQUAT, {"root": (0, -0.26, 0.32), "hips": (360, 0, 0), "spine": (34, 0, 0),
                                   "chest": (10, 0, 0), "neck": (0, 0, 0), "head": (-10, 0, 0)}), "out")
    a.key(0.42, merge(S, {"hips": (360, -18, 0)}))
    A.append(a)

    a = Anim("hit", 0.36, S)
    a.key(0.07, {"spine": (-18, 8, 0), "chest": (-12, 0, 6), "head": (-25, 0, 0), "root": (0, -0.1, -0.06),
                 "upperarm_L": (10, 0, 40), "upperarm_R": (10, 0, -40)}, "snap")
    a.key(0.36, S)
    A.append(a)

    # guard: both machetes crossed in front of the face, edges out, low wide stance (held loop)
    G = merge(S, V_WIDE, {"root": (0, -0.16, 0), "hips": (0, -10, 0), "spine": (14, -2, 0), "chest": (4, -2, 0),
                          "neck": (0, 4, 0), "head": (-12, 6, 0),
                          "upperarm_R": (-48, 14, -20), "forearm_R": (-100, 0, 0), "weapon@aim": (62, -62, 0),
                          "upperarm_L": (-50, -12, 20), "forearm_L": (-98, 0, 0), "weaponL@aim": (-66, -60, 0)})
    a = Anim("guard", 1.0, G, loop=True)
    a.overlay(breathe_overlay(1.0, amt=1.6, bob=0.007))
    A.append(a)

    # guard_hit: the cross is knocked back towards her face and she skids back
    a = Anim("guard_hit", 0.35, G)
    a.key(0.06, {"root": (0, -0.2, -0.14), "spine": (-2, 2, 0), "chest": (-8, -2, 0), "head": (-24, 6, 0),
                 "upperarm_R": (-34, 16, -22), "forearm_R": (-116, 0, 0), "weapon@aim": (58, -72, 0),
                 "upperarm_L": (-36, -14, 22), "forearm_L": (-114, 0, 0), "weaponL@aim": (-62, -70, 0)}, "snap")
    a.key(0.16, {"root": (0, -0.18, -0.11), "spine": (8, -2, 0), "chest": (0, -2, 0)}, "out")
    a.key(0.35, G, "smooth")
    A.append(a)

    a = Anim("knockdown", 0.6, S)
    a.key(0.15, {"root": (0, -0.2, -0.2), "hips": (-30, 0, 0), "spine": (-10, 0, 0),
                 "upperarm_L": (-60, 0, 60), "upperarm_R": (-60, 0, -40), "thigh_L": (-40, 0, 10),
                 "thigh_R": (-20, 0, -10), "head": (20, 0, 0)}, "out")
    a.key(0.45, {"root": (0, -0.78, -0.55), "hips": (-88, 0, 0), "spine": (-5, 0, 0), "chest": (0, 0, 0),
                 "neck": (0, 0, 0), "head": (15, 0, 0), "upperarm_L": (-20, 0, 70), "forearm_L": (-30, 0, 0),
                 "upperarm_R": (-20, 0, -60), "forearm_R": (-20, 0, 0), "weapon@aim": (-40, 70, 0),
                 "weaponL@aim": (40, 70, 0), "thigh_L": (-10, 0, 15), "shin_L": (20, 0, 0),
                 "thigh_R": (-30, 0, -10), "shin_R": (50, 0, 0), "foot_L": (0, 0, 0), "foot_R": (0, 0, 0)}, "in")
    a.key(0.6, {}, "smooth")
    A.append(a)

    a = Anim("getup", 0.7, S)
    A.append(a)

    a = Anim("death", 1.5, S)
    a.key(0.2, {"root": (0, -0.1, -0.1), "spine": (-20, 0, 0), "head": (-30, 0, 0),
                "upperarm_L": (-30, 0, 40), "upperarm_R": (-40, 0, -30)}, "out")
    a.key(0.55, {"root": (0, -0.5, 0.0), "hips": (10, 0, 0), "spine": (30, 0, 0), "head": (20, 0, 0),
                 **LEGS_SQUAT, "thigh_L": (-80, 0, 10), "shin_L": (110, 0, 0), "thigh_R": (-70, 0, -10),
                 "shin_R": (120, 0, 0), "upperarm_R": (10, 0, -20), "weapon@aim": (-30, 60, 0),
                 "upperarm_L": (10, 0, 20), "weaponL@aim": (30, 60, 0)}, "in")
    a.key(1.0, {"root": (0, -0.82, 0.45), "hips": (88, 0, 0), "spine": (0, 0, 0), "chest": (0, 0, 0),
                "neck": (0, 0, 0), "head": (-10, 40, 0), "thigh_L": (0, 0, 10), "shin_L": (10, 0, 0),
                "thigh_R": (0, 0, -5), "shin_R": (30, 0, 0), "upperarm_L": (-150, 0, 30),
                "upperarm_R": (-160, 0, -30), "forearm_L": (0, 0, 0), "forearm_R": (0, 0, 0),
                "weapon@aim": (-70, 85, 0), "weaponL@aim": (70, 85, 0), "foot_L": (40, 0, 0), "foot_R": (40, 0, 0)},
          "in")
    a.key(1.5, {}, "smooth")
    A.append(a)

    a = Anim("victory", 2.0, S, loop=True)  # twirl the blades, then cross them in front of the chest
    low = merge(LEGS_NEUTRAL, {"root": (0, -0.02, 0), "hips": (0, 0, 0), "spine": (4, 0, 0), "chest": (0, 0, 0),
                               "neck": (0, 0, 0), "head": (-4, 0, 0), "thigh_L": (-8, 0, 8), "thigh_R": (6, 0, -8),
                               "upperarm_R": (-40, 0, -30), "forearm_R": (-70, 0, 0), "weapon@aim": (-30, 0, 90),
                               "upperarm_L": (-40, 0, 30), "forearm_L": (-70, 0, 0), "weaponL@aim": (30, 0, -90)})
    a.key(0.0, low)
    a.key(0.75, merge(low, {"weapon@aim": (-30 - 720, 0, 90), "weaponL@aim": (30 + 720, 0, -90)}), "lin")
    xpose = merge(low, {"upperarm_R": (-60, 50, -20), "forearm_R": (-95, 0, 0), "weapon@aim": (-30 - 720 + 75, -55, 90),
                        "upperarm_L": (-60, -50, 20), "forearm_L": (-95, 0, 0),
                        "weaponL@aim": (30 + 720 - 75, -55, -90), "head": (-12, 0, 0), "spine": (0, 0, 0)})
    a.key(0.95, xpose, "snap")
    a.key(1.7, xpose, "smooth")
    a.key(2.0, merge(low, {"weapon@aim": (-30 - 720, 0, 90), "weaponL@aim": (30 + 720, 0, -90)}), "smooth")
    a.overlay(breathe_overlay(2.0, amt=2.5))
    A.append(a)

    a = Anim("throw", 0.62, S)  # overhand throw with the left hand, its blade turned back along the forearm
    a.key(0.16, merge(M(V_WIDE), GUARD_R, {"upperarm_L": (-150, 30, 40), "forearm_L": (-110, 0, 0),
                                          "weaponL@aim": (150, 75, 0), "hips": (0, 30, 0), "spine": (-4, 24, 0),
                                          "chest": (-6, 10, 0), "root": (0, -0.12, -0.04), "head": (-8, -20, 0)}),
          "out")
    a.key(0.28, merge(V_WIDE, {"upperarm_L": (-115, -10, 14), "forearm_L": (-16, 0, 0), "weaponL@aim": (170, 30, 0),
                               "hips": (0, -18, 0), "spine": (20, -18, 0), "chest": (6, -10, 0),
                               "root": (0, -0.16, 0.08), "head": (-12, 16, 0)}), "snap")
    a.key(0.38, {"upperarm_L": (-40, -20, 10), "forearm_L": (-20, 0, 0), "weaponL@aim": (160, 60, 0)}, "out")
    a.key(0.62, S)
    a.hit(0.28)
    A.append(a)
    fix_getup2(A, ("weaponL@aim", "scale:satchel"))
    for a in A:  # she is built at 0.94 scale: shrink the root offsets with her
        a.base["root"] = tuple(x * VS for x in a.base.get("root", (0, 0, 0)))
        a.keys = [(t, {k: (tuple(x * VS for x in v) if k == "root" else v) for k, v in p.items()}, e)
                  for t, p, e in a.keys]
    return A


# ---------------------------------------------------------------------------
# Overseer Brask: foundry foreman-commander, chain-wrapped club and a furnace-door shield
# ---------------------------------------------------------------------------

BS = 1.2  # ~2.2 m with the helmet


def chain(b: Body, pts, joint, w=0.034, color="steel_dark"):
    """Chain of flat links through pts (alternating link orientation)."""
    for i in range(len(pts) - 1):
        a, c = v3(pts[i]), v3(pts[i + 1])
        d = c - a
        side = normalize(np.cross(d, v3(0, 0, 1) if abs(normalize(d)[2]) < 0.9 else v3(1, 0, 0)))
        out = side if i % 2 == 0 else normalize(np.cross(d, side))
        b.seg(a - normalize(d) * 0.006, c + normalize(d) * 0.006, w, 0.011, color, joint, out=out, mat="metal",
              bevel=0.0)


def chain_club(b: Body):
    """Heavy club: leather-wrapped grip, iron-banded shaft, flanged iron head wrapped in chain."""
    o = b.P("weapon") / b.s
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    Z = (0, 0, 1)
    b.lathe(W(-0.22), Z, [(0.0, 0.0), (0.036, 0.006), (0.046, 0.03), (0.036, 0.056)], "iron", "weapon", "metal",
            sides=8, caps=False, crease=40)
    wrap(b, o, -0.17, 0.15, 0.034, "leather", step=0.054, sides=8)
    b.lathe(W(0.15), Z, [(0.034, 0.0), (0.04, 0.3), (0.05, 0.47)], "wood_dark", "weapon", sides=8, caps=False)
    for z in (0.15, 0.4):
        collar(b, o, z, 0.048, 0.03, "steel_dark", sides=8)
    b.lathe(W(0.6), Z, [(0.05, 0.0), (0.098, 0.03), (0.108, 0.05), (0.108, 0.34), (0.1, 0.37), (0.065, 0.4),
                        (0.0, 0.41)], "iron", "weapon", "metal", sides=10, caps=False, crease=35)
    for i in range(6):  # forged flanges
        a = 2 * math.pi * (i + 0.5) / 6
        d = v3(math.cos(a), math.sin(a), 0)
        tg = v3(-math.sin(a), math.cos(a), 0)
        b.rbox(W(0.81) + d * 0.118, (0.03, 0.05, 0.3), "steel_dark", "weapon", "metal", bevel=0.008,
               rot=np.column_stack([-tg, d, v3(0, 0, 1)]), taper=(0.7, 1.0))
    for z in (0.64, 0.97):
        b.lathe(W(z), Z, [(0.11, 0.0), (0.116, 0.004), (0.116, 0.026), (0.11, 0.03)], "rust", "weapon", "metal",
                sides=10, caps=False, crease=40)
    pts = [W(0.66 + 0.3 * k / 14, 0.13 * math.cos(4 * math.pi * k / 14), 0.13 * math.sin(4 * math.pi * k / 14))
           for k in range(15)]
    chain(b, pts, "weapon")
    chain(b, [pts[0], W(0.62, 0.15, -0.06), W(0.56, 0.16, -0.12), W(0.5, 0.15, -0.17)], "weapon")  # loose end


def furnace_door(b: Body, c, F):
    """Riveted iron furnace door used as a shield: c = centre of the front face, F = frame (x right, y up,
    z out). Everything on the "shield" bone."""
    J = "shield"
    X, Y, Zf = F[:, 0], F[:, 1], F[:, 2]
    w, h, th = 0.56, 0.78, 0.045
    b.rbox(c - Zf * th / 2, (w, h, th), "iron", J, "metal", bevel=0.012, rot=F)
    for sy in (1, -1):  # riveted frame
        b.rbox(c + Y * sy * (h / 2 - 0.03) + Zf * 0.008, (w - 0.01, 0.05, 0.018), "steel_dark", J, "metal",
               bevel=0.005, rot=F)
    for sx in (1, -1):
        b.rbox(c + X * sx * (w / 2 - 0.03) + Zf * 0.008, (0.05, h - 0.1, 0.018), "steel_dark", J, "metal",
               bevel=0.005, rot=F)
    for i in range(5):
        for sy in (1, -1):
            b.ball(c + X * (-0.2 + 0.1 * i) + Y * sy * (h / 2 - 0.03) + Zf * 0.019, (0.011, 0.011, 0.007), "steel", J,
                   "metal", rings=2, segs=5)
    for i in range(6):
        for sx in (1, -1):
            b.ball(c + X * sx * (w / 2 - 0.03) + Y * (-0.27 + 0.108 * i) + Zf * 0.019, (0.011, 0.011, 0.007),
                   "steel", J, "metal", rings=2, segs=5)
    # glowing grate (vent) and a heavy latch bar
    b.rbox(c + Y * 0.19 + Zf * 0.004, (0.26, 0.11, 0.012), "black", J, "metal", bevel=0.0, rot=F)
    for k in range(4):
        b.rbox(c + Y * 0.19 + X * (-0.093 + 0.062 * k) + Zf * 0.008, (0.03, 0.085, 0.006), "glow_orange", J, "glow",
               bevel=0.0, rot=F)
    b.rbox(c - Y * 0.02 + Zf * 0.03, (w * 0.86, 0.05, 0.03), "rust", J, "metal", bevel=0.008, rot=F)
    for sx in (1, -1):
        b.rbox(c - Y * 0.02 + X * sx * 0.2 + Zf * 0.03, (0.04, 0.07, 0.045), "steel_dark", J, "metal", bevel=0.006,
               rot=F)
    # regime stencil (red diamond, black bar) and hinge knuckles on the right edge
    p = c - Y * 0.2 + Zf * 0.002
    b.rbox(p, (0.13, 0.13, 0.004), "red", J, bevel=0.0, rot=F @ rot_z(math.pi / 4))
    b.box(p + Zf * 0.003, (0.15, 0.028, 0.004), "black", J, rot=F)
    for sy in (0.24, -0.24):
        b.lathe(c - X * (w / 2 + 0.012) + Y * (sy - 0.06) - Zf * th / 2, Y, [(0.022, 0.0), (0.022, 0.12)],
                "steel_dark", J, "metal", sides=6, caps=True)


def build_brask():
    S = BS
    sk = make_skeleton(scale=S, extra=[("shield", "forearm_L", (0.24, 1.05, 0.0)),
                                      ("ingot", "hand_R", (-0.245, 0.9, 0.0))])
    sk.static.add("shield")
    b = Body(sk, scale=S, hi=True)
    b.bulk = 0.75  # built huge already (arm_r 1.6): a share of the extra mass keeps the pauldrons off his face
    b.torso("uniform_dark", "uniform_dark", "charcoal", width=1.46, depth=1.36, belly=0.06)
    b.limbs("uniform_dark", "uniform_dark", "black", "charcoal", "charcoal", "black", arm_r=1.6, leg_r=1.42,
            tread_r=1.38, boot_top=0.44, boot="jack", thigh_r=1.08)
    ts = b.ts
    for s, sx in (("L", 1), ("R", -1)):
        gauntlet(b, s, "leather", "black", 1.6)
        hd = b.P(f"hand_{s}") / S
        b.rbox(hd + v3(sx * 0.0, -0.075, 0.0) + v3(-sx * 0.026, 0, 0), (0.016, 0.03, 0.1), "steel_dark",
               f"hand_{s}", "metal", bevel=0.004)  # knuckle plate
    stand_collar(b, "black", r=0.085, h=0.05, piping="red")
    # heavy leather apron: bib with a riveted iron plate, skirt to the knees, straps
    b.panel([(1.06, -0.17, 0.17), (1.155, -0.17, 0.17), (1.25, -0.168, 0.168)], "leather", "spine", 0.008, 0.016,
            nx=4)
    b.panel([(1.22, -0.168, 0.168), (1.33, -0.158, 0.158), (1.45, -0.14, 0.14)], "leather", "chest", 0.008, 0.016,
            nx=4)
    b.panel([(1.27, -0.11, 0.11), (1.35, -0.115, 0.115), (1.43, -0.1, 0.1)], "iron", "chest", 0.024, 0.014, nx=3,
            mat="metal")
    for x, y in ((-0.09, 1.29), (0.09, 1.29), (-0.095, 1.415), (0.095, 1.415), (0.0, 1.29), (0.0, 1.42)):
        b.button(x, y, "steel", "chest", 0.009, inflate=0.038)
    w0, d0 = ts.at(1.04)[1], ts.at(1.04)[2]
    b.sheet([(1.06, 0, 0.0, w0 + 0.014, d0 + 0.014, 24, 156), (0.8, 0, 0.0, w0 + 0.024, d0 + 0.06, 28, 152),
             (0.5, 0, 0.0, w0 + 0.026, d0 + 0.085, 32, 148)], "leather", "hips", thick=0.018, segs=6)
    for sx in (1, -1):
        b.strap([b.on(sx * 0.14, 1.44, 1, 0.02)[0], v3(sx * 0.12, 1.545, 0.02), v3(sx * 0.11, 1.55, -0.06),
                 b.on(sx * 0.11, 1.43, -1, 0.006)[0]], 0.045, 0.01, "leather", "chest",
                outs=[(0, 0.5, 1), (0, 1, 0), (0, 0.4, -1)])
    b.band(0.99, 1.07, 0.03, "black", "spine")
    buckle(b, 1.03, "steel", "spine", 0.036, w=0.08, h=0.06)
    pouch(b, -0.2, 1.0, "leather", "spine", 0.034, w=0.09, h=0.08, d=0.05, flap="brown_dark")
    armband(b, "red", "white", arm_r=1.6 * 1.04, s="R")
    # a heavy layered shoulder guard on the club arm
    ua = b.P("upperarm_R") / S
    b.lathe(ua + v3(-0.012, 0.004, 0), normalize(v3(-0.55, 1, 0)), [(0.15, -0.1), (0.16, -0.094), (0.166, -0.05),
                                                                   (0.154, 0.008), (0.11, 0.06), (0.0, 0.084)],
            "steel_dark", "upperarm_R", "metal", sides=12, caps=False, crease=40)
    b.lathe(ua + v3(-0.03, -0.07, 0), normalize(v3(-0.75, 1, 0)), [(0.15, -0.05), (0.158, -0.044), (0.16, -0.01),
                                                                  (0.15, 0.012)], "iron", "upperarm_R", "metal",
            sides=12, caps=False, crease=40)
    # head: brutal jaw, broken nose, thick moustache, scar; foundry helmet with goggles pushed up
    b.neck_head("skin", jaw=1.38, brows="hair", eyes="iris_brown", lips=None, neck_r=1.5, nose=1.35, top=1.79,
                age=1, brow=(-0.0024, 0.0004, 1.5), eye_size=1.0)
    stubble(b, "stubble_dark", inflate=0.0022)
    hs = b.hs
    for sx in (1, -1):  # heavy brow ridge
        b.capsule((sx * 0.012, 1.728, hs.z(0.012, 1.728) - 0.006), (sx * 0.06, 1.724, hs.z(0.06, 1.724) - 0.008),
                  0.012, 0.01, "skin", "head", sides=6, rings=1)
    moustache(b, "hair", 1.5, 0.03)
    b.seg((-0.045, 1.72, hs.z(-0.045, 1.72) + 0.004), (-0.03, 1.64, hs.z(-0.03, 1.64) + 0.004), 0.006, 0.003,
          "skin_dark", "head", out=(-0.3, 0, 1))
    R = rot_x(math.radians(-4))
    base = v3(0, 1.75, -0.006)
    b.lathe(base, R @ v3(0, 1, 0), [(0.11, 0.0), (0.2, -0.02), (0.205, -0.01), (0.132, 0.006), (0.13, 0.05),
                                    (0.112, 0.096), (0.064, 0.128), (0.0, 0.137)], "steel_dark", "head", "metal",
            sides=16, caps=True, crease=45)
    b.lathe(base, R @ v3(0, 1, 0), [(0.127, 0.022), (0.131, 0.024), (0.131, 0.05), (0.127, 0.052)], "black", "head",
            sides=14, caps=False)  # goggle strap
    for sx in (1, -1):
        p = base + R @ v3(sx * 0.05, 0.04, 0.122)
        b.lathe(p, R @ normalize(v3(sx * 0.3, 0.1, 1)), [(0.026, 0.0), (0.031, 0.012), (0.027, 0.026)], "steel_dark",
                "head", "metal", sides=8, caps=False, crease=40)
        b.lathe(p, R @ normalize(v3(sx * 0.3, 0.1, 1)), [(0.024, 0.022), (0.0, 0.026)], "glow_orange", "head", "glow",
                sides=8, caps=False)
    b.box(base + R @ v3(0, 0.1, 0.098), (0.04, 0.03, 0.008), "red", "head", rot=R @ rot_x(-0.6))
    b.sheet([(1.745, 0, -0.01, 0.132, 0.132, 200, 340), (1.6, 0, -0.02, 0.16, 0.16, 205, 335),
             (1.56, 0, -0.024, 0.17, 0.168, 207, 333)], "leather", "head", thick=0.012, segs=6, folds=4,
            fold_amp=0.014)  # neck curtain
    chain_club(b)
    # the furnace door, modelled where it sits in the guard pose
    with posed(b, BRASK_GUARD_POSE, "shield") as ps:
        G, P = ps.G, ps.P
        fwd = G["chest"][:, 2] * v3(1, 0, 1)
        fwd = normalize(fwd)
        F = np.column_stack([np.cross(v3(0, 1, 0), fwd), v3(0, 1, 0), fwd])
        mid = (P["forearm_L"] + P["hand_L"]) / 2 / S
        c = mid + fwd * 0.115 + v3(0, -0.07, 0) + F[:, 0] * 0.07
        furnace_door(b, c, F)
        for t in (0.3, 0.7):  # arm straps behind the door
            q = (P["forearm_L"] + (P["hand_L"] - P["forearm_L"]) * t) / S
            b.rbox(q + fwd * 0.03, (0.05, 0.16, 0.13), "black", "shield", bevel=0.01, rot=F)
    # glowing slag ingot held in both hands while it is thrown
    with posed(b, BRASK_HOLD_POSE, "ingot") as ps:
        G, P = ps.G, ps.P
        c = (P["hand_R"] + P["hand_L"]) / 2 / S + v3(0, -0.07, 0) + normalize(G["hips"][:, 2]) * 0.04
        Fh = G["hips"]
        b.rbox(c, (0.36, 0.17, 0.2), "glow_orange", "ingot", "glow", bevel=0.03, rot=Fh, taper=(0.85, 0.85))
        b.rbox(c + Fh @ v3(0, -0.035, 0), (0.37, 0.11, 0.21), "rust", "ingot", "metal", bevel=0.025, rot=Fh)
    return sk, b.g


# Brask poses
B_LEGS = {"thigh_L": (-26, 10, 12), "shin_L": (30, 0, 0), "foot_L": (-4, -10, 0),
          "thigh_R": (14, -12, -12), "shin_R": (24, 0, 0), "foot_R": (-38, 12, 0)}
B_WIDE = {"thigh_L": (-36, 12, 18), "shin_L": (44, 0, 0), "foot_L": (-8, -12, 0),
          "thigh_R": (22, -12, -20), "shin_R": (34, 0, 0), "foot_R": (-56, 12, 0)}
SHIELD_GUARD = {"upperarm_L": (-62, 0, 18), "forearm_L": (0, 0, -100), "hand_L": (0, 0, 0)}
SHIELD_LOW = {"upperarm_L": (-40, 0, 24), "forearm_L": (0, 0, -96), "hand_L": (0, 0, 0)}
BRASK_STANCE = merge(B_LEGS, SHIELD_LOW, {
    "root": (0, -0.07, 0), "hips": (0, -8, 0), "spine": (14, -2, 0), "chest": (4, -4, 0), "neck": (-6, 4, 0),
    "head": (2, 8, 0), "upperarm_R": (-14, 0, -26), "forearm_R": (-48, 0, 0), "hand_R": (0, 0, 0),
    "weapon@aim": (-24, 36, 0), "scale:ingot": (HIDE, 0, 0),
})
BRASK_GUARD_POSE = merge(BRASK_STANCE, SHIELD_GUARD, {"root": (0, -0.12, 0), "spine": (16, 0, 0), "hips": (0, 0, 0),
                                                       "chest": (4, 0, 0)})
BRASK_HOLD_POSE = merge(BRASK_STANCE, {"upperarm_R": (-30, 30, -10), "forearm_R": (-30, 0, 0),
                                       "upperarm_L": (-30, -30, 10), "forearm_L": (-30, 0, 0)})


def scale_roots(A, k):
    """Models built at scale k move their root k times as far."""
    for a in A:
        a.base["root"] = tuple(x * k for x in a.base.get("root", (0, 0, 0)))
        a.keys = [(t, {n: (tuple(x * k for x in v) if n == "root" else v) for n, v in p.items()}, e)
                  for t, p, e in a.keys]
    return A


def boss_reactions(A, S, lying_extra=None, hit_len=0.45, kd_len=0.7, gu_len=0.9, death_len=2.2, extra=()):
    """hit / knockdown / getup / death in the style of gen_characters.boss_anims."""
    a = Anim("hit", hit_len, S)
    a.key(0.08, {"spine": (-12, 8, 0), "chest": (-6, 0, 6), "head": (-18, 0, 0), "root": (0, -0.08, -0.06)}, "snap")
    a.key(hit_len, S)
    A.append(a)
    lying = merge({"root": (0, -0.72, -0.55), "hips": (-88, 0, 0), "spine": (-5, 0, 0), "chest": (0, 0, 0),
                   "neck": (0, 0, 0), "head": (15, 0, 0), "upperarm_L": (-20, 0, 70), "forearm_L": (-30, 0, 0),
                   "upperarm_R": (-20, 0, -50), "forearm_R": (-20, 0, 0), "weapon@aim": (-30, 70, 0),
                   "thigh_L": (-10, 0, 15), "shin_L": (20, 0, 0), "thigh_R": (-30, 0, -10), "shin_R": (50, 0, 0),
                   "foot_L": (0, 0, 0), "foot_R": (0, 0, 0)}, lying_extra or {})
    a = Anim("knockdown", kd_len, S)
    a.key(kd_len * 0.22, {"root": (0, -0.18, -0.2), "hips": (-28, 0, 0), "spine": (-10, 0, 0),
                          "upperarm_L": (-60, 0, 50), "upperarm_R": (-60, 0, -40), "thigh_L": (-40, 0, 10),
                          "thigh_R": (-20, 0, -10), "head": (20, 0, 0)}, "out")
    a.key(kd_len * 0.7, lying, "in")
    a.key(kd_len, {}, "smooth")
    A.append(a)
    A.append(Anim("getup", gu_len, S))
    fix_getup2(A, extra)
    a = Anim("death", death_len, S)
    k = death_len / 2.2
    a.key(0.3 * k, {"root": (0, -0.1, 0), "spine": (-20, 0, 0), "head": (-40, 0, 0), "upperarm_L": (-60, 0, 50),
                    "upperarm_R": (-70, 0, -50), "weapon@aim": (-40, -20, 0)}, "out")
    a.key(1.0 * k, {"root": (0, -0.55, 0.1), "spine": (30, 0, 0), "head": (20, 0, 0), **LEGS_SQUAT,
                    "thigh_L": (-90, 0, 10), "shin_L": (120, 0, 0), "thigh_R": (-80, 0, -10), "shin_R": (125, 0, 0),
                    "upperarm_L": (-20, 0, 20), "upperarm_R": (-10, 0, -30), "weapon@aim": (-40, 60, 0)}, "in")
    a.key(1.7 * k, merge({"root": (0, -0.88, 0.6), "hips": (88, 0, 0), "spine": (0, 0, 0), "chest": (0, 0, 0),
                          "neck": (0, 0, 0), "head": (-10, 40, 0), "thigh_L": (0, 0, 10), "shin_L": (10, 0, 0),
                          "thigh_R": (0, 0, -5), "shin_R": (30, 0, 0), "upperarm_L": (-160, 0, 20),
                          "upperarm_R": (-150, 0, -20), "forearm_L": (0, 0, 0), "forearm_R": (0, 0, 0),
                          "weapon@aim": (-70, 85, 0), "foot_L": (40, 0, 0), "foot_R": (40, 0, 0)},
                         lying_extra or {}), "in")
    a.key(death_len, {}, "smooth")
    A.append(a)


def brask_anims():
    A = []
    S = BRASK_STANCE
    hide, show = {"scale:ingot": (HIDE, 0, 0)}, {"scale:ingot": (1, 0, 0)}
    a = Anim("idle", 2.4, S, loop=True)
    a.overlay(breathe_overlay(2.4, amt=3, bob=0.015))
    A.append(a)

    a = Anim("run", 0.72, merge(S, LEGS_NEUTRAL, {"hips": (0, 0, 0), "spine": (18, 0, 0), "chest": (4, 0, 0),
                                                "head": (-8, 0, 0), "root": (0, -0.05, 0),
                                                "upperarm_R": (-10, 0, -22), "forearm_R": (-60, 0, 0),
                                                "weapon@aim": (-20, 40, 0)}), loop=True)
    a.overlay(run_overlay(0.72, amp=42, knee=85, bob=0.07, twist=6, duty=0.32, speed=4.3))
    A.append(a)

    a = Anim("attack", 1.2, S)  # wide club sweep, right to left
    a.key(0.55, merge(B_WIDE, {"hips": (0, -50, 0), "chest": (0, -24, 0), "spine": (10, -10, 0),
                               **sweep_arm(-40), "weapon@aim": (-112, -12, 90), "root": (0, -0.12, 0)}), "smooth")
    a.key(0.72, {"hips": (0, 35, 0), "chest": (0, 28, 0), "spine": (20, 10, 0), **sweep_arm(150),
                 "weapon@aim": (122, 6, 90), "root": (0, -0.16, 0.14)}, "snap")
    a.key(0.92, {}, "smooth")
    a.key(1.2, S)
    a.hit(0.66)
    A.append(a)

    a = Anim("attack2", 0.8, S)  # shield bash
    a.key(0.3, merge(B_WIDE, SHIELD_GUARD, {"hips": (0, 30, 0), "spine": (6, 12, 0), "chest": (0, 8, 0),
                                            "root": (0, -0.12, -0.08), "upperarm_R": (10, 0, -30)}), "smooth")
    a.key(0.42, merge(SHIELD_GUARD, {"hips": (0, -22, 0), "spine": (26, -6, 0), "chest": (6, -6, 0),
                                     "upperarm_L": (-72, 0, 14), "root": (0, -0.16, 0.38), "thigh_L": (-60, 6, 8),
                                     "shin_L": (60, 0, 0), "foot_L": (0, 0, 0), "thigh_R": (30, -6, -8),
                                     "shin_R": (14, 0, 0), "foot_R": (-44, 0, 0)}), "snap")
    a.key(0.58, {}, "smooth")
    a.key(0.8, S)
    a.hit(0.4)
    A.append(a)

    raised = {"upperarm_R": (-165, 0, -14), "forearm_R": (-28, 0, 0), "weapon@aim": (0, -118, 0), "ikL": (1, 0.3, 0),
              "spine": (-14, 0, 0), "chest": (-8, 0, 0), "root": (0, 0.0, -0.08), "hips": (0, 0, 0)}
    slammed = {"root": (0, -0.26, 0.2), "spine": (32, 0, 0), "chest": (10, 0, 0), "upperarm_R": (-60, 0, -10),
               "forearm_R": (-10, 0, 0), "weapon@aim": (0, 40, 0), "ikL": (1, 0.3, 0), **LEGS_SQUAT}
    a = Anim("attack3", 1.5, S)  # overhead two-handed slam
    a.key(0.7, merge(raised, {"thigh_L": (-20, 0, 8), "shin_L": (20, 0, 0)}), "smooth")
    a.key(0.86, slammed, "snap")
    a.key(1.15, {}, "smooth")
    a.key(1.5, S)
    a.hit(0.86)
    A.append(a)

    a = Anim("guard", 0.6, S)  # furnace door raised in front, holdable (ends in the guard pose)
    a.key(0.16, BRASK_GUARD_POSE, "out")
    a.key(0.6, BRASK_GUARD_POSE)
    A.append(a)

    rush = merge(S, LEGS_NEUTRAL, SHIELD_GUARD, {"root": (0, -0.07, 0), "hips": (0, 12, 0), "spine": (32, -4, 0),
                                                "chest": (8, -6, 0), "neck": (-14, 0, 0), "head": (-6, -10, 0),
                                                "upperarm_L": (-66, 0, 16), "upperarm_R": (10, 0, -24),
                                                "forearm_R": (-50, 0, 0), "weapon@aim": (-30, 40, 0)})
    a = Anim("charge", 0.56, rush, loop=True)  # bull rush behind the door
    a.overlay(run_overlay(0.56, amp=50, knee=95, bob=0.07, twist=4, duty=0.2, speed=10.0))
    A.append(a)

    a = Anim("throw", 1.1, S)  # scoops a slag ingot with both hands, underhand hurl
    low = merge(BRASK_HOLD_POSE, LEGS_SQUAT, {"root": (0, -0.24, 0), "spine": (40, 0, 0), "chest": (10, 0, 0),
                                              "hips": (0, 0, 0), "head": (-26, 0, 0), "weapon@aim": (-80, 10, 0)})
    a.key(0.25, merge(low, hide), "smooth")
    a.key(0.27, show, "lin")
    back = merge(low, {"upperarm_R": (30, 20, -14), "forearm_R": (-20, 0, 0), "upperarm_L": (30, -20, 14),
                       "forearm_L": (-20, 0, 0), "spine": (46, 0, 0), "root": (0, -0.26, -0.04)})
    a.key(0.45, back, "smooth")
    rel = merge(B_WIDE, {"upperarm_R": (-100, 25, -10), "forearm_R": (-12, 0, 0), "upperarm_L": (-100, -25, 10),
                         "forearm_L": (-12, 0, 0), "spine": (-8, 0, 0), "chest": (-6, 0, 0), "head": (-12, 0, 0),
                         "root": (0, -0.02, 0.12), "weapon@aim": (-10, -40, 0)})
    a.key(0.62, rel, "snap")
    a.key(0.625, hide, "lin")
    a.key(0.8, {}, "smooth")
    a.key(1.1, S)
    a.hit(0.62)
    A.append(a)

    a = Anim("roar", 1.6, S)  # beats the club on the door twice, then roars
    bang_up = merge(SHIELD_GUARD, {"upperarm_R": (-140, 40, -40), "forearm_R": (-60, 0, 0),
                                   "weapon@aim": (40, -110, 0), "spine": (0, 8, 0), "head": (-6, 0, 0)})
    bang = merge(SHIELD_GUARD, {"upperarm_R": (-70, 40, -20), "forearm_R": (-50, 0, 0), "weapon@aim": (60, 20, 0),
                                "spine": (14, -6, 0)})
    a.key(0.14, bang_up, "out").key(0.26, bang, "snap").key(0.38, bang_up, "out").key(0.5, bang, "snap")
    a.key(0.72, merge(B_WIDE, {"spine": (-16, 0, 0), "chest": (-12, 0, 0), "neck": (-10, 0, 0), "head": (-26, 0, 0),
                               "upperarm_L": (-50, 0, 60), "forearm_L": (-40, 0, 0),
                               "upperarm_R": (-90, 0, -70), "forearm_R": (-30, 0, 0), "weapon@aim": (-60, -70, 0),
                               "root": (0, -0.14, 0)}), "out")
    a.key(1.3, {}, "smooth")
    a.key(1.6, S)
    a.overlay(lambda bone, t: (0, 0, 3 * math.sin(t * 60)) if bone == "chest" and 0.72 < t < 1.3 else None)
    A.append(a)

    boss_reactions(A, S, kd_len=0.7, gu_len=0.9, death_len=2.2, extra=("scale:ingot",))
    return scale_roots(A, BS)


# ---------------------------------------------------------------------------
# Warden Ilse Marr: camp warden in a leather greatcoat, steel-capped baton, pistol, whistle
# ---------------------------------------------------------------------------

WS = 1.15  # ~2.05 m with the cap


def baton(b: Body):
    o = b.P("weapon") / b.s
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    Z = (0, 0, 1)
    b.lathe(W(-0.135), Z, [(0.0, 0.0), (0.02, 0.006), (0.025, 0.018), (0.021, 0.03), (0.016, 0.036)], "steel",
            "weapon", "metal", sides=8, caps=False, crease=40)  # pommel knob
    wrap(b, o, -0.1, 0.075, 0.0195, "black", step=0.025)  # leather grip
    collar(b, o, 0.072, 0.026, 0.03, "steel", sides=8)  # ferrule
    b.lathe(W(0.1), Z, [(0.02, 0.0), (0.021, 0.25), (0.024, 0.46)], "black", "weapon", sides=8, caps=False)
    b.lathe(W(0.55), Z, [(0.024, 0.0), (0.031, 0.012), (0.032, 0.06), (0.026, 0.08), (0.0, 0.09)], "steel",
            "weapon", "metal", sides=8, caps=False, crease=40)  # steel cap
    b.tube_path([W(-0.13, 0, -0.012), W(-0.17, 0, -0.05), W(-0.15, 0, -0.1), W(-0.12, 0, -0.04)], [0.004] * 4,
                "black", "weapon", sides=4)  # wrist loop


def pistol(b: Body, pose):
    """Service pistol on the "pistol" item bone, modelled in the left fist as it is in `pose`."""
    with posed(b, pose, "pistol") as ps:
        G, P = ps.G, ps.P
        hd, fa = P["hand_L"] / b.s, P["forearm_L"] / b.s
        d = normalize(hd - fa)  # along the arm: the barrel
        u = G["hand_L"][:, 2]  # fist axis: the grip
        u = normalize(u - d * float(u @ d))
        if u[1] < 0:
            u = -u
        F = np.column_stack([np.cross(u, d), u, d])
        c = hd + d * 0.062  # centre of the fist
        b.rbox(c + F @ v3(0, -0.004, -0.012), (0.026, 0.12, 0.042), "brown_dark", "pistol", bevel=0.006,
               rot=F @ rot_x(0.22))  # grip
        b.rbox(c + F @ v3(0, 0.068, 0.045), (0.027, 0.034, 0.21), "gunmetal", "pistol", "metal", bevel=0.005,
               rot=F)  # slide
        b.tube(c + F @ v3(0, 0.074, 0.15), c + F @ v3(0, 0.074, 0.168), 0.008, 0.008, "black", "pistol", "metal",
               sides=6)  # muzzle
        b.strap([c + F @ v3(0, 0.05, 0.0), c + F @ v3(0, 0.01, 0.05), c + F @ v3(0, 0.05, 0.07)], 0.008, 0.005,
                "gunmetal", "pistol", outs=[(0, 0, 1), (0, -1, 0)], mat="metal")  # trigger guard


def gas_grenade(b: Body, joint):
    """Gas grenade held in the fist (grip axis Z): olive canister, yellow band, fuse and spoon."""
    o = b.P(joint) / b.s
    Z = v3(0, 0, 1)
    b.lathe(o - Z * 0.075, Z, [(0.0, 0.0), (0.03, 0.003), (0.036, 0.012), (0.036, 0.14), (0.031, 0.15),
                               (0.0, 0.152)], "dark_green", joint, "metal", sides=8, caps=False, crease=40)
    b.lathe(o + Z * 0.02, Z, [(0.037, 0.0), (0.039, 0.003), (0.039, 0.022), (0.037, 0.025)], "yellow", joint,
            sides=8, caps=False, crease=40)
    b.lathe(o + Z * 0.075, Z, [(0.013, 0.0), (0.015, 0.02), (0.0, 0.026)], "steel", joint, "metal", sides=6,
            caps=False)
    b.seg(o + v3(0.017, 0, 0.088), o + v3(0.04, 0, -0.02), 0.012, 0.004, "steel", joint, out=(1, 0, 0),
          mat="metal")  # spoon
    b.tube_path([o + v3(-0.012, 0, 0.09), o + v3(-0.03, 0.0, 0.1), o + v3(-0.03, 0, 0.08)], [0.004] * 3, "steel",
                joint, "metal", sides=4)  # pull ring


def whistle(b: Body, mouth, ax, joint):
    """Police whistle: mouthpiece at `mouth`, barrel along `ax`."""
    ax = normalize(ax)
    b.lathe(mouth, ax, [(0.0, 0.0), (0.008, 0.002), (0.009, 0.022), (0.016, 0.026), (0.017, 0.06), (0.012, 0.066),
                        (0.0, 0.068)], "steel", joint, "metal", sides=7, caps=False, crease=40)
    up = np.cross(ax, v3(0, 1, 0)) if abs(ax[1]) < 0.9 else v3(1, 0, 0)
    side = normalize(np.cross(up, ax))
    b.rbox(mouth + ax * 0.044 + side * 0.016, (0.012, 0.006, 0.014), "black", joint, bevel=0.0,
           rot=np.column_stack([normalize(up), side, ax]))  # air slot


def build_warden():
    S = WS
    hand_pt = (0.245, 0.87, 0.0)
    sk = make_skeleton(scale=S, extra=[("pistol", "hand_L", hand_pt), ("grenade", "hand_L", hand_pt),
                                      ("whistle_h", "hand_L", hand_pt), ("whistle", "chest", (0.09, 1.3, 0.13))])
    b = Body(sk, scale=S, hi=True)
    b.bulk = 1.0  # the full extra mass of the troops
    b.torso("charcoal", "charcoal", "charcoal", width=1.0, depth=1.0, bust=True)
    b.limbs("charcoal", "charcoal", "black", "uniform_dark", "black", "black", arm_r=1.02, leg_r=0.98, boot_top=0.5,
            boot="jack", cuff="grey", thigh_r=1.1)
    # ankle-length leather greatcoat, belted, with a grey turned-up collar
    b.skirt([(1.06, 0.078, 0.092, 0.108, 0.116), (0.95, 0.09, 0.112, 0.128, 0.136), (0.72, 0.1, 0.122, 0.14, 0.148),
             (0.4, 0.11, 0.134, 0.152, 0.162)], "charcoal", hem="black", hem_h=0.025, segs=10)
    stand_collar(b, "grey", r=0.074, h=0.078)
    for sx in (1, -1):  # broad lapels, double row of steel buttons
        b.applique([(sx * 0.02, 1.22), (sx * 0.115, 1.33), (sx * 0.172, 1.47), (sx * 0.08, 1.512),
                    (sx * 0.042, 1.47)][::sx], "black", "chest", inflate=0.003, thick=0.009)
        for y, j in ((1.1, "spine"), (1.19, "spine"), (1.28, "chest")):
            b.button(sx * 0.066, y, "steel", j, 0.009, inflate=0.004)
    for sx in (1, -1):  # coat pockets with flaps on the skirt
        b.rbox((sx * 0.15, 0.86, 0.11), (0.1, 0.03, 0.02), "charcoal", f"thigh_{'L' if sx > 0 else 'R'}", bevel=0.006,
               rot=rot_y(sx * 0.45))
    b.band(0.995, 1.065, 0.02, "black", "spine")
    buckle(b, 1.03, "steel", "spine", 0.026, w=0.06, h=0.05)
    torso_strap(b, -0.115, 1.465, 0.14, 1.07, 0.034, "black", inflate=0.022, n=5)
    shoulder_boards(b, "grey", pip="steel", mat="cloth")
    for sx in (1, -1):  # collar tabs
        b.rbox((sx * 0.082, 1.556, 0.062), (0.034, 0.034, 0.008), "steel", "chest", "metal", bevel=0.003,
               rot=rot_y(sx * 0.6) @ rot_x(-0.15))
    armband(b, "red", "white", arm_r=1.06)
    # closed-flap holster on the left hip, butt to the rear
    c, R = v3(0.215, 0.92, 0.0), rot_z(0.08) @ rot_x(0.25)
    b.rbox(c, (0.052, 0.17, 0.11), "brown_dark", "hips", bevel=0.014, rot=R, taper=(0.9, 1.0))
    b.rbox(c + R @ v3(0.002, 0.06, 0.0), (0.058, 0.06, 0.118), "brown_dark", "hips", bevel=0.01, rot=R)
    b.ball(c + R @ v3(0.03, 0.04, 0.0), (0.006, 0.01, 0.01), "steel", "hips", "metal", rings=2, segs=5)
    b.strap([v3(0.2, 1.0, 0.0), c + R @ v3(0.0, 0.085, 0.0)], 0.03, 0.006, "brown_dark", "hips")
    # whistle on a chain from the left shoulder strap (item bone, hidden while it is blown)
    chain = [b.on(0.155, 1.468, 1, 0.012)[0], b.on(0.13, 1.39, 1, 0.026)[0], b.on(0.1, 1.33, 1, 0.022)[0]]
    b.tube_path(chain, [0.003] * 3, "steel", "whistle", "metal", sides=4)
    p, R = b.on(0.09, 1.3, 1, 0.024)
    whistle(b, p + v3(0, 0.03, 0), v3(-0.1, -1, 0.15), "whistle")
    # head: pale, severe, silver hair in a tight bun, dark lips; tall peaked cap
    b.neck_head("skin_pale", eyes="iris_grey", jaw=0.98, female=True, brows="hair_grey", lips="red_dark", age=1,
                brow=(-0.0015, 0.0015, 0.8), gaunt=0.2)
    b.hair_cap("hair_grey", front=1.775, side=1.69, back=1.625, thick=0.008, ridges=0.35, twist=-0.25, jag=0.002)
    twisted_bun(b, v3(0, 1.668, -0.1), "hair_grey")
    b.peaked_cap("black", "grey", "black", "steel", r=0.106, top_r=0.152, h=0.132, piping="red")
    baton(b)
    pistol(b, WARDEN_AIM)
    gas_grenade(b, "grenade")
    with posed(b, WARDEN_WHISTLE, "whistle_h") as ps:  # the same whistle, at her lips
        G, P = ps.G, ps.P
        hs = b.hs
        lips = b.head_warp(v3(0, 1.632, hs.z(0, 1.632) - 0.004))  # on the head as it is drawn (larger)
        mouth = P["head"] / S + G["head"] @ (lips - v3(0, 1.57, 0))
        whistle(b, mouth, G["head"] @ v3(0.15, -0.25, 1), "whistle_h")
    return sk, b.g


# Warden poses
W_LEGS = {"thigh_L": (-8, 6, 8), "shin_L": (10, 0, 0), "foot_L": (-2, -6, 0),
          "thigh_R": (8, -8, -8), "shin_R": (12, 0, 0), "foot_R": (-18, 8, 0)}
W_WIDE = {"thigh_L": (-30, 10, 14), "shin_L": (38, 0, 0), "foot_L": (-8, -10, 0),
          "thigh_R": (18, -10, -16), "shin_R": (30, 0, 0), "foot_R": (-48, 10, 0)}
WARDEN_ITEMS = {"scale:pistol": (HIDE, 0, 0), "scale:grenade": (HIDE, 0, 0), "scale:whistle_h": (HIDE, 0, 0),
                "scale:whistle": (1, 0, 0)}
WARDEN_STANCE = merge(W_LEGS, WARDEN_ITEMS, {
    "root": (0, -0.02, 0), "hips": (0, -10, 0), "spine": (2, -2, 0), "chest": (-4, -4, 0), "neck": (-4, 6, 0),
    "head": (-6, 8, 0), "upperarm_R": (-24, 0, -12), "forearm_R": (-62, 0, 0), "hand_R": (0, 0, 0),
    "upperarm_L": (-20, 0, 14), "forearm_L": (-60, 0, 0), "hand_L": (0, 0, 0),
    "weapon@aim": (62, 14, 0), "ikL": (1, 0.52, 0),
})
BATON_LOW = {"upperarm_R": (-8, 0, -16), "forearm_R": (-34, 0, 0), "weapon@aim": (-24, 58, 0), "ikL": (0, 0.5, 0)}
WARDEN_AIM = merge(WARDEN_STANCE, W_WIDE, BATON_LOW, {
    "hips": (0, -30, 0), "spine": (0, -6, 0), "chest": (-4, -8, 0), "neck": (0, 14, 0), "head": (-4, 26, 0),
    "upperarm_L": (-86, 38, 4), "forearm_L": (-4, 0, 0), "hand_L": (0, 0, 0)})
WARDEN_WHISTLE = merge(WARDEN_STANCE, W_WIDE, {
    "spine": (-6, 0, 0), "chest": (-8, 0, 0), "neck": (-6, 0, 0), "head": (-10, 0, 0), "hips": (0, 0, 0),
    "upperarm_R": (-168, 0, -24), "forearm_R": (-12, 0, 0), "weapon@aim": (0, -100, 0), "ikL": (0, 0.5, 0),
    "upperarm_L": (-66, -64, -2), "forearm_L": (-114, 0, 0), "hand_L": (0, 0, 0)})  # fist at the lips


def warden_anims():
    A = []
    S = WARDEN_STANCE
    items = lambda **kw: {f"scale:{k}": (v, 0, 0) for k, v in kw.items()}
    a = Anim("idle", 2.4, S, loop=True)  # stands tall, taps the baton into her palm
    tap_up = {"forearm_R": (-74, 0, 0), "weapon@aim": (62, 4, 0)}
    tap = {"forearm_R": (-62, 0, 0), "weapon@aim": (62, 14, 0)}
    a.key(0.5, tap, "smooth").key(0.7, tap_up, "out").key(0.82, tap, "in")
    a.key(1.6, tap, "smooth").key(1.8, tap_up, "out").key(1.92, tap, "in")
    a.overlay(breathe_overlay(2.4, amt=2, bob=0.01))
    A.append(a)

    a = Anim("run", 0.64, merge(S, LEGS_NEUTRAL, {"hips": (0, 0, 0), "spine": (12, 0, 0), "chest": (0, 0, 0),
                                                 "neck": (0, 0, 0), "head": (-6, 0, 0),
                                                 "upperarm_R": (0, 0, -14), "forearm_R": (-50, 0, 0),
                                                 "weapon@aim": (0, 24, 0), "ikL": (0, 0.5, 0),
                                                 "upperarm_L": (-6, 0, 12), "forearm_L": (-40, 0, 0)}), loop=True)
    a.overlay(run_overlay(0.64, amp=46, knee=90, bob=0.06, arm=30, twist=7, duty=0.28, speed=5.0))
    A.append(a)

    a = Anim("attack", 1.1, S)  # forehand, then backhand
    a.key(0.2, merge(W_WIDE, {"hips": (0, -28, 0), "spine": (4, -10, 0), "chest": (-4, -12, 0),
                              "upperarm_R": (-130, 0, -40), "forearm_R": (-80, 0, 0), "weapon@aim": (-40, -110, 0),
                              "ikL": (0, 0.5, 0), "upperarm_L": (-40, 0, 20), "forearm_L": (-40, 0, 0),
                              "root": (0, -0.06, 0)}), "smooth")
    a.key(0.34, {"hips": (0, 8, 0), "spine": (14, 6, 0), "chest": (6, 4, 0), **sweep_arm(82, lift=-64),
                 "weapon@aim": (-10, 22, 90), "root": (0, -0.1, 0.12), "upperarm_L": (-20, 0, 30)}, "snap")
    a.key(0.42, {"hips": (0, 24, 0), "spine": (16, 10, 0), "chest": (6, 10, 0), **sweep_arm(130, lift=-55),
                 "weapon@aim": (60, 45, 90)}, "out")
    a.key(0.52, {"hips": (0, 30, 0), "spine": (6, 14, 0), "chest": (0, 12, 0), **sweep_arm(150, lift=-70, bend=-50),
                 "weapon@aim": (120, -10, 0)}, "smooth")
    a.key(0.66, {"hips": (0, -8, 0), "spine": (12, -8, 0), "chest": (4, -8, 0), **sweep_arm(100, lift=-80),
                 "weapon@aim": (20, 6, -90), "root": (0, -0.1, 0.2)}, "snap")
    a.key(0.76, {"hips": (0, -28, 0), "spine": (10, -14, 0), "chest": (4, -14, 0), **sweep_arm(66, lift=-76),
                 "weapon@aim": (-30, 12, -90)}, "out")
    a.key(0.9, {}, "smooth")
    a.key(1.1, S)
    a.hit(0.34, 0.66)
    A.append(a)

    a = Anim("attack2", 1.1, S)  # overhead strike
    a.key(0.4, merge(W_WIDE, {"spine": (-12, 0, 0), "chest": (-8, 0, 0), "hips": (0, -10, 0),
                              "upperarm_R": (-172, 0, -12), "forearm_R": (-50, 0, 0), "weapon@aim": (0, -130, 0),
                              "ikL": (0, 0.5, 0), "upperarm_L": (-50, 0, 24), "forearm_L": (-30, 0, 0),
                              "root": (0, -0.02, -0.06)}), "smooth")
    a.key(0.56, {"spine": (28, 0, 0), "chest": (8, 0, 0), "upperarm_R": (-70, 0, -8), "forearm_R": (-8, 0, 0),
                 "weapon@aim": (0, 30, 0), "upperarm_L": (10, 0, 24), "root": (0, -0.12, 0.2),
                 "thigh_L": (-40, 6, 12), "shin_L": (46, 0, 0), "foot_L": (-6, 0, 0)}, "snap")
    a.key(0.78, {}, "smooth")
    a.key(1.1, S)
    a.hit(0.56)
    A.append(a)

    a = Anim("attack3", 1.2, S)  # spinning backhand
    a.key(0.26, merge(W_WIDE, {"hips": (0, 40, 0), "spine": (6, 16, 0), "chest": (0, 14, 0),
                               **sweep_arm(140, lift=-60, bend=-70), "weapon@aim": (110, 10, 0),
                               "ikL": (0, 0.5, 0), "upperarm_L": (-30, 0, 40), "root": (0, -0.1, 0)}), "smooth")
    a.key(0.62, {"hips": (0, -300, 0), "spine": (14, -12, 0), "chest": (4, -10, 0), **sweep_arm(70, lift=-82),
                 "weapon@aim": (-40, 4, -90), "root": (0, -0.12, 0.1)}, "in")
    a.key(0.8, {"hips": (0, -345, 0), **sweep_arm(20, lift=-70), "weapon@aim": (-80, 20, -90)}, "out")
    a.key(1.2, merge(S, {"hips": (0, -370, 0)}), "smooth")
    a.hit(0.62)
    A.append(a)

    a = Anim("shoot", 1.3, S)  # draws the pistol left-handed: three rounds
    draw = merge(BATON_LOW, {"upperarm_L": (14, 0, 12), "forearm_L": (-40, 0, 0), "hips": (0, -14, 0),
                             "chest": (0, -6, 0), "head": (6, 0, 0)})
    a.key(0.2, draw, "smooth")
    a.key(0.22, items(pistol=1), "lin")
    aim = {k: v for k, v in WARDEN_AIM.items() if not k.startswith("scale:")}
    a.key(0.44, aim, "out")
    recoil = {"forearm_L": (-14, 0, 0), "hand_L": (-8, 0, 0), "upperarm_L": (-90, 38, 4), "chest": (-6, -8, 0)}
    steady = {"forearm_L": (-4, 0, 0), "hand_L": (0, 0, 0), "upperarm_L": (-86, 38, 4), "chest": (-4, -8, 0)}
    for t in (0.5, 0.68, 0.86):
        a.key(t, steady, "smooth")
        a.key(t + 0.04, recoil, "snap")
    a.key(1.0, steady, "smooth")
    a.key(1.14, draw, "smooth")
    a.key(1.16, items(pistol=HIDE), "lin")
    a.key(1.3, S, "smooth")
    a.hit(0.54, 0.72, 0.9)
    A.append(a)

    a = Anim("throw", 0.9, S)  # gas grenade from the belt, lobbed overhand with the left hand
    a.key(0.16, merge(BATON_LOW, {"upperarm_L": (6, 0, 14), "forearm_L": (-60, 0, 0), "hips": (0, 10, 0)}),
          "smooth")
    a.key(0.18, items(grenade=1), "lin")
    a.key(0.38, merge(W_WIDE, {"upperarm_L": (-150, 30, 40), "forearm_L": (-110, 0, 0), "hips": (0, 30, 0),
                               "spine": (-8, 8, 0), "chest": (-6, 6, 0), "root": (0, -0.08, -0.04)}), "smooth")
    a.key(0.5, {"upperarm_L": (-125, -10, 14), "forearm_L": (-18, 0, 0), "hips": (0, -20, 0), "spine": (14, -6, 0),
                "chest": (4, -4, 0), "root": (0, -0.1, 0.08)}, "snap")
    a.key(0.505, items(grenade=HIDE), "lin")
    a.key(0.62, {"upperarm_L": (-70, -20, 14), "forearm_L": (-30, 0, 0)}, "smooth")
    a.key(0.9, S, "smooth")
    a.hit(0.5)
    A.append(a)

    a = Anim("roar", 1.5, S)  # baton raised high, blows the whistle
    a.key(0.2, merge(WARDEN_WHISTLE, items(whistle=1, whistle_h=HIDE)), "out")
    a.key(0.22, items(whistle=HIDE, whistle_h=1), "lin")
    hold = {k: v for k, v in WARDEN_WHISTLE.items() if not k.startswith("scale:")}
    a.key(1.1, hold)
    a.key(1.2, {"upperarm_L": (-30, 0, 20), "forearm_L": (-70, 0, 0)}, "smooth")
    a.key(1.22, items(whistle=1, whistle_h=HIDE), "lin")
    a.key(1.5, S, "smooth")
    a.overlay(lambda bone, t: ((0, 0, 4 * math.sin(t * 70)) if bone == "forearm_R" and 0.3 < t < 1.1 else
                               (-3 * math.sin(t * 40), 0, 0) if bone == "chest" and 0.3 < t < 1.1 else None))
    A.append(a)

    boss_reactions(A, S, lying_extra={"ikL": (0, 0.5, 0)}, hit_len=0.42, kd_len=0.7, gu_len=0.9, death_len=2.0,
                   extra=tuple(WARDEN_ITEMS))
    return scale_roots(A, WS)


# ---------------------------------------------------------------------------
# Colonel Anton Kreutz: duellist in a dark dress uniform, short cape over the left shoulder,
# white gloves, long fencing saber
# ---------------------------------------------------------------------------

KS = 1.17  # ~2.1 m with the cap


def fencing_saber(b: Body):
    o = b.P("weapon") / b.s
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    Z = (0, 0, 1)
    b.lathe(W(-0.118), Z, [(0.013, 0.0), (0.017, 0.02), (0.0185, 0.1), (0.016, 0.19)], "black", "weapon", sides=8,
            caps=False)  # grip
    for z in (-0.08, -0.04, 0.0, 0.04):
        collar(b, o, z, 0.0195, 0.005, "gold")  # gilt wire
    b.lathe(W(-0.16), Z, [(0.0, 0.0), (0.015, 0.006), (0.021, 0.022), (0.018, 0.036), (0.013, 0.042)], "gold",
            "weapon", "metal", sides=8, caps=False)  # pommel
    # bell guard and knuckle bow (on the edge side, -Y)
    b.lathe(W(0.072), Z, [(0.012, 0.0), (0.05, 0.004), (0.058, 0.014), (0.05, 0.024), (0.016, 0.026)], "steel",
            "weapon", "metal", sides=10, caps=False, crease=50)
    pts = [W(0.08, 0, -0.05), W(0.05, 0, -0.07), W(0.0, 0, -0.078), W(-0.06, 0, -0.07), W(-0.115, 0, -0.045),
           W(-0.14, 0, -0.018)]
    outs = [(0, -1, 0.5), (0, -1, 0.2), (0, -1, 0), (0, -1, -0.3), (0, -0.6, -1)]
    b.strap(pts, 0.011, 0.005, "steel", "weapon", outs=outs, mat="metal")
    # long slender blade, slight curve (edge towards -Y)
    st = []
    for t, w, th in ((0.1, 0.039, 0.0095), (0.4, 0.036, 0.0085), (0.75, 0.031, 0.007), (0.98, 0.024, 0.006),
                     (1.04, 0.016, 0.0045)):
        yc = 0.03 * ((t - 0.1) / 0.98) ** 2
        st.append((t, yc - w / 2, yc + w / 2, th))
    rings = [place(o, t, blade_sec(e, bk, th), u=(0, 1, 0), v=(1, 0, 0)) for t, e, bk, th in st]
    rings.append([W(1.09, 0, 0.03)] * len(rings[0]))
    b.loft(rings, "steel", "weapon", "metal", smooth=False, cap0=True)


def build_kreutz():
    S = KS
    sk = make_skeleton(scale=S)
    b = Body(sk, scale=S, hi=True)
    b.bulk = 1.1  # a fencer: heavier than the troops, lighter than the other bosses
    b.torso("uniform_dark", "uniform_dark", "uniform_dark", width=0.92, depth=0.92)
    b.limbs("uniform_dark", "uniform_dark", "white", "uniform_dark", "black", "black", arm_r=0.92, leg_r=0.92,
            boot_top=0.5, boot="jack", cuff="red_dark", thigh_r=1.14)
    tunic_skirt(b, "uniform_dark", length=0.8, w=0.94, d=0.94, hem="red_dark")
    for s, sx in (("L", 1), ("R", -1)):  # red stripe down the outside of the breeches
        b.seg((sx * 0.172, 0.86, 0.0), (sx * 0.13, 0.52, 0.0), 0.02, 0.008, "red", f"thigh_{s}", out=(sx, 0, 0))
    stand_collar(b, "uniform_dark", r=0.064, h=0.056, piping="gold")  # gilt piping on the collar
    for sx in (1, -1):  # gold collar patches
        b.rbox((sx * 0.07, 1.54, 0.054), (0.034, 0.03, 0.008), "gold", "chest", "metal", bevel=0.003,
               rot=rot_y(sx * 0.7) @ rot_x(-0.12))
    # single-breasted tunic with red piping and gilt buttons
    b.applique([(-0.009, 1.06), (0.009, 1.06), (0.009, 1.5), (-0.009, 1.5)], "red_dark", "spine", inflate=0.001,
               thick=0.004)
    for y, j in ((1.1, "spine"), (1.18, "spine"), (1.26, "chest"), (1.34, "chest"), (1.42, "chest")):
        b.button(0.0, y, "gold", j, 0.0075, inflate=0.005)
    for sx in (1, -1):
        b.pocket(sx * 0.085, 1.37, 0.062, 0.06, "uniform_dark", "uniform_dark", "chest", inflate=0.002,
                 button="gold")
    b.band(0.995, 1.05, 0.012, "black", "spine")
    buckle(b, 1.022, "gold", "spine", 0.016, w=0.05, h=0.04)
    shoulder_boards(b, "gold", pip="red", mat="metal", w=0.95)
    # gilt aiguillette from the right shoulder to the chest
    for dy in (0.0, 0.03):
        cord = [b.on(x, y - dy, 1, 0.012)[0] for x, y in ((-0.16, 1.45), (-0.15, 1.37), (-0.12, 1.32), (-0.07, 1.33),
                                                          (-0.02, 1.37))]
        b.tube_path(cord, [0.0055] * len(cord), "gold_dark", "chest", "metal", sides=5)
    b.capsule(b.on(-0.02, 1.37, 1, 0.014)[0], b.on(-0.035, 1.31, 1, 0.02)[0], 0.007, 0.005, "gold", "chest", "metal",
              sides=5, rings=1)
    p, R = b.on(0.085, 1.29, 1, 0.012)  # order: gilt star with a red centre
    b.lathe(p, R[:, 2], [(0.0, 0.0), (0.03, 0.002), (0.026, 0.008), (0.0, 0.01)], "gold", "chest", "metal", sides=8,
            caps=False)
    b.lathe(p + R[:, 2] * 0.008, R[:, 2], [(0.012, 0.0), (0.0, 0.004)], "red", "chest", sides=6, caps=False)
    # empty scabbard on the left hip
    b.tube((0.17, 0.98, 0.07), (0.215, 0.3, -0.33), 0.022, 0.018, "black", "hips", sides=6)
    b.tube((0.17, 0.98, 0.07), (0.172, 0.94, 0.05), 0.026, 0.026, "gold", "hips", "metal", sides=6)
    b.tube((0.212, 0.34, -0.31), (0.215, 0.29, -0.335), 0.021, 0.012, "gold", "hips", "metal", sides=6)
    b.strap([(0.15, 1.02, 0.04), (0.17, 0.95, 0.065)], 0.02, 0.005, "black", "hips")
    # short cape slung over the left shoulder (black, red lining), gilt chain across the chest
    rows = [(1.545, 0.085, -0.006, 0.105, 0.09, -100, 70), (1.48, 0.07, -0.012, 0.222, 0.13, -112, 74),
            (1.34, 0.055, -0.014, 0.27, 0.144, -124, 76), (1.18, 0.045, -0.016, 0.296, 0.16, -134, 76),
            (0.98, 0.04, -0.018, 0.326, 0.19, -142, 74)]
    b.sheet(rows, "black", "chest", thick=0.016, segs=8, top=True, folds=4, fold_amp=0.026)
    b.sheet([(y - 0.004, cx, cz, rx - 0.007, rz - 0.007, a0 + 2, a1 - 2) for y, cx, cz, rx, rz, a0, a1 in rows[1:]],
            "red_dark", "chest", thick=0.004, segs=8, folds=4, fold_amp=0.026)
    y, cx, cz, rx, rz, a0, a1 = rows[1]
    edge = v3(cx + (rx + 0.01) * math.cos(math.radians(a1)), y, cz + (rz + 0.01) * math.sin(math.radians(a1)))
    chain = [edge, b.on(0.03, 1.42, 1, 0.02)[0], b.on(-0.06, 1.43, 1, 0.016)[0], b.on(-0.12, 1.45, 1, 0.012)[0]]
    b.tube_path(chain, [0.0045] * 4, "gold", "chest", "metal", sides=4)
    b.ball(edge, (0.016, 0.016, 0.01), "gold", "chest", "metal", rings=2, segs=8)
    # head: lean face, slicked dark hair, pencil moustache, duelling scar; peaked cap
    b.neck_head("skin_pale", jaw=0.94, brows="hair", eyes="iris_grey", lips=None, nose=1.1, age=1,
                brow=(-0.0018, 0.0008, 1.0), gaunt=0.4)
    hs = b.hs
    b.hair_cap("hair", front=1.77, side=1.68, back=1.625, thick=0.004, rows=4, ridges=0.12, twist=-0.2, jag=0.001)
    moustache(b, "hair", 1.1, 0.005, thick=0.42)  # a thin line along the whole lip, combed out to the corners
    x = 0.052
    b.seg((x, 1.715, hs.z(x, 1.715) + 0.002), (x + 0.008, 1.645, hs.z(x + 0.008, 1.645) + 0.002), 0.005, 0.0025,
          "skin_dark", "head", out=(0.5, 0, 1))
    b.seg((x - 0.012, 1.69, hs.z(x - 0.012, 1.69) + 0.002), (x + 0.022, 1.682, hs.z(x + 0.022, 1.682) + 0.002),
          0.004, 0.002, "skin_dark", "head", out=(0.5, 0, 1))
    b.peaked_cap("uniform_dark", "red_dark", "black", "gold", r=0.104, top_r=0.146, h=0.122, piping="gold")
    fencing_saber(b)
    return sk, b.g


# Kreutz poses: bladed en-garde, right foot leading, left hand on the hip under the cape
K_LEGS = {"thigh_R": (-34, -38, -4), "shin_R": (40, 0, 0), "foot_R": (-6, 0, 0),
          "thigh_L": (16, 6, 14), "shin_L": (36, 0, 0), "foot_L": (-22, -10, 0)}
K_HIP_HAND = {"upperarm_L": (14, 0, 16), "forearm_L": (-84, 0, 0), "hand_L": (0, 0, 0)}
KREUTZ_STANCE = merge(K_LEGS, K_HIP_HAND, {
    "root": (0, -0.08, 0), "hips": (0, 34, 0), "spine": (6, 6, 0), "chest": (0, 4, 0), "neck": (0, -18, 0),
    "head": (-4, -22, 0), "upperarm_R": (-52, 40, -12), "forearm_R": (-30, 0, 0), "hand_R": (0, 0, 0),
    "weapon@aim": (-40, -6, 90),
})
K_LUNGE = {"thigh_R": (-78, -38, 0), "shin_R": (78, 0, 0), "foot_R": (-4, 0, 0),
           "thigh_L": (44, 8, 16), "shin_L": (6, 0, 0), "foot_L": (-40, -10, 0)}


def kreutz_anims():
    A = []
    S = KREUTZ_STANCE
    a = Anim("idle", 1.6, S, loop=True)  # en garde: light bounce, the tip drawing small circles
    for t, aim in ((0.4, (-36, -10, 90)), (0.8, (-44, -4, 90)), (1.2, (-40, 0, 90))):
        a.key(t, {"weapon@aim": aim}, "smooth")
    a.key(1.6, {"weapon@aim": S["weapon@aim"]}, "smooth")
    a.overlay(lambda bone, t: (0, 0.012 * math.sin(t * 2 * math.pi / 0.8), 0) if bone == "root" else
              (2 * math.sin(t * 2 * math.pi / 0.8), 0, 0) if bone in ("shin_R", "shin_L") else None)
    A.append(a)

    a = Anim("run", 0.58, merge(S, LEGS_NEUTRAL, {"hips": (0, 0, 0), "spine": (14, 0, 0), "chest": (0, 0, 0),
                                                "neck": (0, 0, 0), "head": (-8, 0, 0), "root": (0, -0.03, 0),
                                                "upperarm_R": (14, 0, -14), "forearm_R": (-24, 0, 0),
                                                "weapon@aim": (-14, 150, 0)}), loop=True)
    a.overlay(run_overlay(0.58, amp=52, knee=100, bob=0.06, twist=7, lean=4, duty=0.25, speed=6.0))
    A.append(a)

    high_r = {"upperarm_R": (-150, 20, -40), "forearm_R": (-50, 0, 0), "weapon@aim": (-60, -110, 0)}
    a = Anim("attack", 0.95, S)  # fast three-hit combination: cut, cut, thrust
    a.key(0.08, merge(high_r, {"hips": (0, 20, 0)}), "out")
    a.key(0.16, {"hips": (0, 40, 0), "spine": (12, 8, 0), **sweep_arm(84, lift=-62), "weapon@aim": (-30, 30, 50),
                 "root": (0, -0.1, 0.1)}, "snap")
    a.key(0.25, {"hips": (0, 46, 0), **sweep_arm(150, lift=-80, bend=-60), "weapon@aim": (40, -40, 0)}, "smooth")
    a.key(0.34, {"hips": (0, 26, 0), "spine": (12, 0, 0), **sweep_arm(80, lift=-70), "weapon@aim": (-50, 24, -60),
                 "root": (0, -0.1, 0.14)}, "snap")
    a.key(0.46, {"upperarm_R": (20, 40, -20), "forearm_R": (-110, 0, 0), "weapon@aim": (-34, 0, 90),
                 "hips": (0, 40, 0), "root": (0, -0.1, -0.02)}, "smooth")
    a.key(0.58, merge(K_LUNGE, {"upperarm_R": (-88, 40, -6), "forearm_R": (-4, 0, 0), "weapon@aim": (-40, 2, 90),
                                "hips": (0, 40, 0), "spine": (10, 0, 0), "root": (0, -0.18, 0.32)}), "snap")
    a.key(0.75, {}, "smooth")
    a.key(0.95, S, "smooth")
    a.hit(0.16, 0.34, 0.58)
    A.append(a)

    a = Anim("attack2", 0.9, S)  # long lunge
    a.key(0.24, {"upperarm_R": (-30, 40, -20), "forearm_R": (-70, 0, 0), "weapon@aim": (-38, -4, 90),
                 "root": (0, -0.12, -0.06), "spine": (-4, 6, 0), "thigh_R": (-46, -38, -4), "shin_R": (30, 0, 0)},
          "smooth")
    a.key(0.42, merge(K_LUNGE, {"upperarm_R": (-90, 40, -4), "forearm_R": (0, 0, 0), "weapon@aim": (-40, 0, 90),
                                "hips": (0, 40, 0), "spine": (14, 0, 0), "chest": (4, 0, 0), "head": (-10, -24, 0),
                                "root": (0, -0.3, 0.62)}), "snap")
    a.key(0.6, {}, "smooth")
    a.key(0.9, S, "smooth")
    a.hit(0.42)
    A.append(a)

    a = Anim("attack3", 1.1, S)  # spinning cut, a full turn to the right
    a.key(0.26, {"hips": (0, 70, 0), "spine": (8, 14, 0), "chest": (0, 10, 0), **sweep_arm(150, lift=-60, bend=-60),
                 "weapon@aim": (110, 0, 90), "root": (0, -0.12, 0)}, "smooth")
    a.key(0.6, {"hips": (0, -290, 0), "spine": (12, -10, 0), "chest": (4, -8, 0), **sweep_arm(78, lift=-84),
                "weapon@aim": (-44, 4, -90), "root": (0, -0.14, 0.12)}, "in")
    a.key(0.78, {"hips": (0, -330, 0), **sweep_arm(24, lift=-76), "weapon@aim": (-90, 14, -90)}, "out")
    a.key(1.1, merge(S, {"hips": (0, 34 - 360, 0)}), "smooth")
    a.hit(0.6)
    A.append(a)

    a = Anim("dash", 0.4, S)  # quick advance: lean in, long glide step, back on guard
    a.key(0.12, {"root": (0, -0.14, 0.04), "spine": (18, 6, 0), "thigh_R": (-60, -38, 0), "shin_R": (60, 0, 0),
                 "thigh_L": (30, 6, 14), "shin_L": (20, 0, 0), "upperarm_R": (-64, 40, -10)}, "out")
    a.key(0.26, {"root": (0, -0.12, 0.08), "spine": (14, 6, 0), "thigh_R": (-40, -38, 0), "shin_R": (30, 0, 0),
                 "thigh_L": (4, 6, 14), "shin_L": (50, 0, 0)}, "smooth")
    a.key(0.4, S, "smooth")
    A.append(a)

    parry = {"upperarm_R": (-150, 24, -34), "forearm_R": (-44, 0, 0), "weapon@aim": (64, -8, 0),
             "hips": (0, 26, 0), "spine": (-4, 6, 0), "head": (-2, -20, 0), "root": (0, -0.12, -0.03)}
    a = Anim("guard", 0.5, S)  # high parry, blade across above the head (holdable)
    a.key(0.14, parry, "out")
    a.key(0.5, parry)
    A.append(a)

    a = Anim("roar", 1.6, S)  # saber salute: hilt to the chin, then the blade swept down
    up = merge(LEGS_NEUTRAL, {"hips": (0, 0, 0), "spine": (-2, 0, 0), "chest": (-4, 0, 0), "neck": (0, 0, 0),
                              "head": (-8, 0, 0), "root": (0, -0.02, 0), "upperarm_R": (-24, 34, -6),
                              "forearm_R": (-128, 0, 0), "weapon@aim": (0, -92, 0)})
    a.key(0.36, up, "smooth")
    a.key(0.8, up)
    down = merge(up, {"upperarm_R": (-34, 0, -26), "forearm_R": (-8, 0, 0), "weapon@aim": (-34, 56, 0),
                      "head": (-12, 0, 0)})
    a.key(1.0, down, "out")
    a.key(1.3, down)
    a.key(1.6, S, "smooth")
    A.append(a)

    boss_reactions(A, S, hit_len=0.42, kd_len=0.7, gu_len=0.9, death_len=2.0)
    return scale_roots(A, KS)
