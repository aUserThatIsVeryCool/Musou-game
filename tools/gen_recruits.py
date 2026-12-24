"""New fighters and troops of "Red Banner": geometry, skeletons and animations.

    ivo        Ivo Raszek "the Deserter": a cavalry officer gone over to the uprising. Curved cavalry
               sabre in the right hand (bone "weapon"), a heavy six-shot revolver in the left (bone
               "weapon_L", its barrel tip at bone "muzzle").
    grenadier  Directorate grenade thrower: the line soldier's uniform, carbine slung on the back, a
               short entrenching spade in the right hand (bone "weapon"), a stick grenade drawn from the
               belt into the left hand for `throw` (bone "grenade").
    mg_gunner  the crew of the machine-gun nest (tools/gen_props.py: mg_nest, mg_gun): the soldier's
               uniform with a trench knife, and `gun_idle` / `gun_fire` kneeling at the gun's grips.

Same conventions as tools/gen_characters.py (characters face +Z, +X is their left, Y up).
"""
import math

import numpy as np

import glb
from gen_characters import (DOUBLE_EDGE, SINGLE_EDGE, Body, armband, bandolier, blade_sec, buckle, canteen, collar,
                            diamond, edged, frame, holster, make_skeleton, mask_case, merge, outfit, periodic, place,
                            pouch, sect, soldier_anims, soldier_stance, stubble, torso_strap, trooper, weapon_origin)
from gen_field import MG_GRIP_X, MG_GRIP_Y, MG_GRIP_Z, MG_GUNNER
from gen_roster import HIDE
from glb import Anim, normalize, rot_x, rot_z, v3

# ---------------------------------------------------------------------------
# Ivo Raszek "the Deserter"
# ---------------------------------------------------------------------------

IS = 1.05  # ~1.9 m: tall and lean
# the revolver in the left fist: grip through the fist (the hand's Z axis, as a sword's), barrel along the
# forearm on the thumb side; in the rest pose (arm hanging) the barrel points down (-Y)
REV_UP = 0.078     # bore axis above the centre of the fist
REV_LEN = 0.205    # muzzle ahead of the centre of the fist
HAND_PT = (0.245, 0.87, 0.0)
MUZZLE_PT = (0.245, 0.87 - REV_LEN, REV_UP)


def cavalry_sabre(b: Body, joint="weapon"):
    """Heavy cavalry sabre: a long blade with a gentle curve (edge -Y, back curving up towards the
    point), a broad fuller, a three-bar steel basket hilt on the edge side, a wire-bound leather grip
    and a backstrap ending in a capped pommel. Blade from 0.1 to 0.97 along +Z."""
    o = b.P(joint) / b.s
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    Z = (0, 0, 1)
    # grip: leather bound with twisted wire, swelling in the middle, a steel backstrap along +Y
    b.lathe(W(-0.105), Z, [(0.016, 0.0), (0.019, 0.03), (0.021, 0.1), (0.019, 0.17), (0.017, 0.19)], "black",
            joint, sides=10, caps=False)
    for i in range(7):
        z = -0.095 + i * 0.026
        collar(b, o, z, 0.0215, 0.006, "steel_dark", joint=joint, sides=8)
    b.seg(W(-0.12, 0, 0.018), W(0.07, 0, 0.022), 0.016, 0.006, "steel", joint, out=(0, 1, 0), mat="metal",
          bevel=0.002)  # backstrap
    b.lathe(W(-0.16), Z, [(0.0, 0.0), (0.016, 0.004), (0.024, 0.02), (0.023, 0.034), (0.017, 0.046)], "steel",
            joint, "metal", sides=10, caps=False, crease=40)  # pommel cap
    # guard: a dished plate across the blade's root, the knuckle bow and two side bars on the edge side
    b.rbox(W(0.088, 0, -0.012), (0.05, 0.1, 0.012), "steel", joint, "metal", bevel=0.005)
    b.rbox(W(0.092, 0, -0.07), (0.03, 0.022, 0.02), "steel", joint, "metal", bevel=0.006)
    for dx, w in ((0.0, 0.016), (0.024, 0.009), (-0.024, 0.009)):
        pts = [W(0.088, dx * 0.6, -0.06), W(0.062, dx, -0.088), W(0.005, dx * 1.1, -0.1), W(-0.06, dx * 0.9, -0.094),
               W(-0.115, dx * 0.4, -0.066), W(-0.15, 0, -0.026)]
        outs = [(0, -1, 0.5), (0, -1, 0.2), (0, -1, 0), (0, -1, -0.3), (0, -0.6, -1)]
        b.strap(pts, w, 0.006, "steel", joint, outs=outs, mat="metal")
    # the blade: long, broad at the root, a gentle curve and a clipped point
    st = []
    for t, w, th in ((0.1, 0.038, 0.011), (0.3, 0.037, 0.0098), (0.55, 0.035, 0.0088), (0.78, 0.032, 0.0076),
                     (0.9, 0.028, 0.0064), (0.945, 0.02, 0.0052)):
        yc = 0.05 * ((t - 0.1) / 0.87) ** 2
        st.append((t, yc - w / 2, yc + w / 2, th))
    rings = [place(o, t, blade_sec(e, bk, th), u=(0, 1, 0), v=(1, 0, 0)) for t, e, bk, th in st]
    rings.append([W(0.975, 0, 0.052)] * len(rings[0]))
    b.loft(rings, "steel", joint, "metal", smooth=False, cap0=True, colors=edged("steel", SINGLE_EDGE))
    for sx in (1, -1):  # broad fuller along the back of the blade
        pts = [W(z, sx * 0.0036, 0.05 * ((z - 0.1) / 0.87) ** 2 + 0.0075) for z in (0.13, 0.4, 0.68)]
        b.seg(pts[0], pts[1], 0.007, 0.0016, "steel_dark", joint, out=(sx, 0, 0), mat="metal", bevel=0.0006)
        b.seg(pts[1], pts[2], 0.0062, 0.0016, "steel_dark", joint, out=(sx, 0, 0), mat="metal", bevel=0.0006)
    # sword knot: a short leather strap and tassel hanging from the knuckle bow
    b.strap([W(-0.1, 0, -0.075), W(-0.12, 0.0, -0.11), W(-0.13, 0.0, -0.15)], 0.012, 0.004, "brown_dark", joint,
            outs=[(1, 0, 0)])
    b.ball(W(-0.132, 0, -0.165), (0.012, 0.022, 0.012), "brown_dark", joint, rings=3, segs=6)


def revolver(b: Body, joint="weapon_L"):
    """Heavy six-shot service revolver held in the fist of `joint` (grip along the fist's Z axis,
    barrel along the forearm, see REV_UP / REV_LEN): blued frame and barrel, fluted cylinder,
    wooden grips with a lanyard ring, a spurred hammer, a trigger guard."""
    o = b.P(joint) / b.s
    f, u = v3(0, -1, 0), v3(0, 0, 1)  # forward (barrel), up (top strap)
    sd = np.cross(f, u)
    F = np.column_stack([sd, u, f])  # local x: side, y: up, z: forward
    G = lambda fw, up, s=0.0: o + f * fw + u * up + sd * s
    # grip: two wooden scales on a steel frame, raked back, with a rounded butt and a lanyard ring
    rk = rot_x(math.radians(-16))
    b.rbox(G(-0.012, 0.0), (0.028, 0.104, 0.036), "wood_dark", joint, bevel=0.011, rot=F @ rk, taper=(1.0, 0.92))
    b.rbox(G(-0.01, -0.002), (0.031, 0.084, 0.026), "gunmetal", joint, "metal", bevel=0.006, rot=F @ rk)
    b.revolve(G(-0.026, -0.056), sd, [(0.007, -0.002), (0.009, 0.0), (0.009, 0.004), (0.007, 0.006)], "steel",
              joint, "metal", segs=8)  # lanyard ring
    # frame round the cylinder, top strap, hammer
    b.rbox(G(0.004, REV_UP - 0.012), (0.026, 0.05, 0.074), "gunmetal", joint, "metal", bevel=0.006, rot=F)
    b.rbox(G(-0.006, REV_UP - 0.044), (0.024, 0.03, 0.05), "gunmetal", joint, "metal", bevel=0.006, rot=F @ rk)
    b.rbox(G(0.012, REV_UP + 0.017), (0.02, 0.008, 0.062), "gunmetal", joint, "metal", bevel=0.003, rot=F)
    b.rbox(G(-0.036, REV_UP + 0.008), (0.012, 0.024, 0.016), "steel_dark", joint, "metal", bevel=0.003,
           rot=F @ rot_x(math.radians(30)))  # hammer
    b.rbox(G(-0.05, REV_UP + 0.02), (0.014, 0.008, 0.016), "steel_dark", joint, "metal", bevel=0.002, rot=F)  # spur
    # cylinder: six chambers round an axis below the bore
    ca = REV_UP - 0.015
    b.lathe(G(-0.008, ca), f, [(0.0, 0.0), (0.02, 0.002), (0.022, 0.008), (0.022, 0.036), (0.02, 0.042),
                                (0.0, 0.044)], "gunmetal", joint, "metal", sides=12, caps=False, crease=40)
    for k in range(6):  # flutes between the chambers
        a = 2 * math.pi * (k + 0.5) / 6
        p = G(0.014, ca + 0.0205 * math.cos(a), 0.0205 * math.sin(a))
        b.seg(p - f * 0.012, p + f * 0.012, 0.007, 0.002, "steel_dark", joint,
              out=normalize(u * math.cos(a) + sd * math.sin(a)), mat="metal")
    # barrel with a front sight, the ejector rod housing under it
    b.lathe(G(0.036, REV_UP), f, [(0.0105, 0.0), (0.0095, 0.02), (0.0088, REV_LEN - 0.04), (0.0092, REV_LEN - 0.038),
                                  (0.0092, REV_LEN - 0.036), (0.004, REV_LEN - 0.0355)], "gunmetal", joint, "metal",
            sides=10, caps=False, crease=40)
    b.rbox(G(REV_LEN - 0.012, REV_UP + 0.011), (0.004, 0.008, 0.012), "steel_dark", joint, "metal", bevel=0.001,
           rot=F)  # front sight
    b.lathe(G(0.036, ca - 0.006), f, [(0.0055, 0.0), (0.0052, 0.1), (0.0, 0.104)], "gunmetal", joint, "metal",
            sides=8, caps=False)
    # trigger guard and trigger
    b.strap([G(0.034, 0.046), G(0.032, 0.02), G(0.006, 0.008), G(-0.018, 0.03)], 0.007, 0.004, "gunmetal", joint,
            outs=[sd], mat="metal")
    b.seg(G(0.01, 0.046), G(0.006, 0.024), 0.006, 0.004, "steel_dark", joint, out=tuple(sd), mat="metal")


IVO_FACE = {"head/head-rectangular": 0.5, "head/head-fat-decr": 0.7, "cheek/l-cheek-bones-incr": 0.7, "cheek/l-cheek-volume-decr": 0.7,
            "cheek/l-cheek-inner-decr": 0.4, "nose/nose-hump-incr": 0.6, "nose/nose-greek-incr": 0.35, "nose/nose-scale-vert-incr": 0.3,
            "nose/nose-scale-horiz-decr": 0.2, "chin/chin-prominent-incr": 0.35, "chin/chin-cleft-incr": 0.35, "chin/chin-height-incr": 0.2,
            "eyes/l-eye-bag-incr": 0.4, "eyebrows/eyebrows-trans-down": 0.45, "mouth/mouth-upperlip-volume-decr": 0.3, "head/head-age-incr": 0.2}


def build_ivo():
    S = IS
    sk = make_skeleton(scale=S, extra=[("weapon_L", "hand_L", HAND_PT), ("muzzle", "weapon_L", MUZZLE_PT)])
    sk.static.add("muzzle")
    b = Body(sk, scale=S, hi=True)
    O = outfit("ivo")  # his garments' colours are outfit slots (glb.OUTFITS)
    C, CD, CW = O("greatcoat"), O("greatcoat_dark"), O("greatcoat_worn")
    # lean: long arms and legs, no bulk
    b.human(muscle=0.45, weight=-0.45, ideal=0.45, age=0.42, face=IVO_FACE, width=1.0, depth=0.97, loose=1.15, trousers=1.05,
            folds=("heavy", "uniform"))
    b.torso(C, C, O("breeches"), neckline=0.088, dip=0.03, open_neck="charcoal")
    b.limbs(C, C, "black", O("breeches"), O("breeches"), "black", boot_top=0.5, boot="jack", cuff=CD, worn=True, blouse=False)
    # greatcoat to below the knees, its hem darker with wear and torn
    b.belt(1.0, 1.055, 0.016, "leather")
    b.coat(C, length=0.62, flare=0.095, folds=10, depth=0.042, lining=CD, hem=CD, opening=0.13, overlap=0.05, back=0.045, ragged=0.030, seed=4)
    # wide turned-down collar over a dark shirt, broad lapels with a double row of buttons (two torn off)
    b.collar("charcoal", h=0.036, gap=0.004, front=0.0, under=True)
    b.collar(C, h=0.046, gap=0.016, fall=0.060, front=0.42, point=0.092, spread=0.8, thick=0.005)
    for sx in (1, -1):
        lapel = [(sx * 0.020, 1.265), (sx * 0.105, 1.355), (sx * 0.158, 1.452), (sx * 0.112, 1.468), (sx * 0.118, 1.492), (sx * 0.070, 1.488),
                 (sx * 0.042, 1.42)]
        b.applique(lapel[::sx], C, "chest", inflate=0.005, thick=0.009)
        for i, (y, j) in enumerate(((1.1, "spine"), (1.19, "spine"), (1.28, "chest"))):
            if (sx > 0 and i == 1) or (sx < 0 and i == 2):  # torn off: a tuft of thread where it was
                p, R = b.on(sx * 0.07, y, 1, 0.006)
                for k in range(3):
                    b.seg(p, p + R @ v3(0.006 * (k - 1), -0.012 - 0.004 * k, 0.002), 0.0025, 0.0015, CW, j, out=tuple(R[:, 2]))
                continue
            b.button(sx * 0.07, y, "steel_dark", j, 0.0095, inflate=0.006)
    # belt over the coat, cross strap from the right shoulder, holster on the left hip, cartridge pouch
    buckle(b, 1.028, "steel", "spine", 0.022, w=0.054, h=0.048)
    torso_strap(b, -0.108, 1.46, 0.148, 1.05, 0.032, "leather", inflate=0.014)
    holster(b, 0.165, "leather", "spine", y=1.02, drop=0.16)
    pouch(b, -0.12, 1.01, "leather", "spine", 0.020, w=0.058, h=0.05, d=0.034, flap="brown_dark")
    # red armband on the left arm, knotted, its ends hanging
    armband(b, O("red"), s="L")
    c, d, xx, zz, rx, rz = b.limb_sec("L", "upperarm", 0.43)
    p = c + xx * (rx + 0.008)
    b.ball(p, (0.012, 0.016, 0.014), O("red"), "upperarm_L", rings=4, segs=10)
    for k, (dz, ln) in enumerate(((-0.008, 0.06), (0.01, 0.05))):
        q = p + v3(0, 0, dz)
        b.strap([q, q + d * ln * 0.5 + xx * 0.006, q + d * ln + xx * 0.004], 0.02, 0.004, O("red_dark"),
                "upperarm_L", outs=[tuple(xx)], widths=[0.016, 0.02, 0.018])
    # head: lean, hard face, cheek scar, stubble; dark hair combed back, going grey at the temples
    b.face(dict(skin=(206, 160, 134), brows=(40, 29, 24), hair=(48, 36, 30), iris=(108, 122, 130), stubble=0.62, stubble_col=(58, 48, 44), lines=0.75,
                tired=0.55, dirt=0.30, brow_w=1.25, brow_tilt=0.004, blush=0.2, scars=(((-0.040, -0.024), (-0.047, -0.050), (-0.050, -0.082)),),
                recede=0.55, seed=31),
           mood={"browDown": 0.45, "eyeSquint": 0.30, "mouthPress": 0.25}, lash=0.5)
    h = b.hair("hair", seed=14)
    grey = lambda az, el: h.rng.choice(["hair_greying", "hair_greying_hi", "hair_hi", "hair", "hair_lo"],
                                          p=[0.36, 0.14, 0.18, 0.22, 0.10]) if 48 < abs(az) < 112 and el < 30 else h.pick()
    h.cap(h=0.006)
    h.crop(count=330, length=0.022, h=0.0065, flow=lambda a, e: (0.7 if a > 0 else -0.7, -0.75), width=0.012, lift=0.5, tip=0.25,
           keep=lambda a, e: abs(a) > 42 and e < 52, colors=grey)
    h.comb_back(count=30, layers=5, spread=62.0, h=0.012, width=0.0145, to=26.0, colors=lambda a, e: grey(a, 20) if abs(a) > 50 else h.pick())
    cavalry_sabre(b)
    revolver(b)
    return sk, b.g


# ---------------------------------------------------------------------------
# Ivo animations
# ---------------------------------------------------------------------------

# weight on the back (right) foot, the left foot light in front. The finisher films begin with this (tools/gen_finishers.py); how he
# stands in the game is in moves_ivo.py
I_LEGS = {"thigh_L": (-26, 6, 8), "shin_L": (22, 0, 0), "foot_L": (4, -6, 0),
          "thigh_R": (12, -14, -8), "shin_R": (34, 0, 0), "foot_R": (-46, 14, 0)}
IVO_STANCE = merge(I_LEGS, {
    "root": (0, -0.07, 0), "hips": (0, -20, 0), "spine": (2, -4, 0), "chest": (-2, -6, 0), "neck": (0, 12, 0),
    "head": (-2, 14, 0),
    # sabre low and forward, edge down
    "upperarm_R": (-22, 0, -12), "forearm_R": (-38, 0, 0), "hand_R": (0, 0, 0), "weapon@aim": (16, 32, 0),
    # revolver hanging at the left side, pointing at the ground ahead
    "upperarm_L": (-12, 0, 14), "forearm_L": (-26, 0, 0), "hand_L": (10, 0, 0), "weapon_L": (0, 0, 0),
    "scale:weapon_L": (1, 0, 0),
})


def ivo_anims():
    import moves_ivo
    return moves_ivo.moves()


# ---------------------------------------------------------------------------
# Directorate troops: the grenadier and the machine gunner
# ---------------------------------------------------------------------------

def stick_grenade(b: Body, base, axis, joint, side=None):
    """Stick grenade: a wooden handle with a steel end cap (the pull cord inside), the painted steel
    head with a stencilled band and its screw collar at the far end."""
    ax = normalize(v3(axis))
    o = v3(base)
    b.lathe(o, ax, [(0.0, 0.0), (0.014, 0.0), (0.016, 0.004), (0.016, 0.024), (0.0, 0.026)], "steel", joint, "metal",
            sides=8, caps=False)  # end cap
    b.lathe(o + ax * 0.024, ax, [(0.0135, 0.0), (0.0135, 0.19), (0.016, 0.2)], "wood", joint, sides=8, caps=False)
    b.lathe(o + ax * 0.2, ax, [(0.0, 0.0), (0.02, 0.0), (0.02, 0.012), (0.034, 0.016), (0.036, 0.024),
                               (0.036, 0.1), (0.032, 0.11), (0.0, 0.112)], "dark_green", joint, "metal", sides=10,
            caps=False, crease=40)
    b.lathe(o + ax * 0.25, ax, [(0.0368, 0.0), (0.0368, 0.018)], "white", joint, "metal", sides=10, caps=False)


def carbine_on_back(b: Body, joint="chest"):
    """Short cavalry carbine slung across the back, muzzle up over the right shoulder, butt at the left
    hip: stock, wrist and fore-end in wood, the receiver with its bolt handle, barrel bands, sights."""
    p0, R0 = b.on(0.13, 0.9, -1, 0.0)
    p1, R1 = b.on(-0.1, 1.38, -1, 0.0)
    n = normalize(R0[:, 2] + R1[:, 2])
    p0, p1 = p0 + R0[:, 2] * 0.034, p1 + R1[:, 2] * 0.05
    f = normalize(p1 - p0)
    u = normalize(np.cross(n, f))
    n = np.cross(f, u)
    F = np.column_stack([n, u, f])
    G = lambda t, h=0.0, s_=0.0: p0 + f * t + u * h + n * s_
    b.rbox(G(0.11, -0.01), (0.04, 0.105, 0.24), "wood", joint, bevel=0.014, rot=F)  # butt
    b.rbox(G(-0.006, -0.01), (0.042, 0.11, 0.014), "gunmetal", joint, "metal", bevel=0.004, rot=F)  # butt plate
    b.rbox(G(0.27, 0.012), (0.034, 0.052, 0.14), "wood", joint, bevel=0.012, rot=F)  # wrist
    b.rbox(G(0.53, 0.016), (0.036, 0.046, 0.4), "wood", joint, bevel=0.012, rot=F)  # fore-end
    b.lathe(G(0.3, 0.04), f, [(0.0, 0.0), (0.014, 0.0), (0.015, 0.006), (0.015, 0.15), (0.0, 0.152)], "gunmetal",
            joint, "metal", sides=8, caps=False)  # receiver
    b.ball(G(0.36, 0.034, 0.03), 0.011, "steel", joint, "metal", rings=3, segs=6)  # bolt knob
    b.seg(G(0.36, 0.04, 0.006), G(0.36, 0.034, 0.028), 0.006, 0.006, "steel", joint, out=tuple(u), mat="metal")
    b.lathe(G(0.45, 0.04), f, [(0.0, 0.0), (0.0105, 0.0), (0.009, 0.5), (0.0, 0.502)], "gunmetal", joint, "metal",
            sides=8, caps=False)  # barrel
    for t in (0.5, 0.7):
        b.lathe(G(t, 0.022), f, [(0.03, -0.008), (0.031, 0.0), (0.03, 0.008)], "steel", joint, "metal", sides=8,
                caps=False)
    b.rbox(G(0.93, 0.056), (0.004, 0.014, 0.01), "steel", joint, "metal", bevel=0.001, rot=F)  # front sight
    b.strap([G(0.25, -0.03), G(0.27, -0.06), G(0.31, -0.045), G(0.31, -0.02)], 0.008, 0.004, "gunmetal", joint,
            outs=[tuple(n)] * 3, mat="metal")  # trigger guard


def spade(b: Body):
    """Short entrenching spade: an ash handle with a knob, the steel socket riveted round it and a
    square blade with sharpened sides (it fights edge-on, like a sabre: the edge at -Y)."""
    o = weapon_origin(b)
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    Z = (0, 0, 1)
    b.lathe(W(-0.14), Z, [(0.0, 0.0), (0.02, 0.004), (0.026, 0.018), (0.022, 0.034), (0.016, 0.04)], "wood_dark",
            "weapon", sides=8, caps=False)  # knob
    b.lathe(W(-0.1), Z, [(0.016, 0.0), (0.018, 0.1), (0.0175, 0.36), (0.02, 0.4)], "wood", "weapon", sides=8,
            caps=False)
    b.lathe(W(0.27), Z, [(0.0, 0.0), (0.019, 0.0), (0.021, 0.02), (0.022, 0.1), (0.016, 0.12)], "steel_dark",
            "weapon", "metal", sides=8, caps=False)  # socket
    for y in (-0.022, 0.022):
        b.ball(W(0.32, 0.0, y), (0.006, 0.004, 0.006), "steel", "weapon", "metal", rings=2, segs=5)
    X, Y = (1, 0, 0), (0, 1, 0)
    rings = [place(o, z, sect(t, w, 6.0, 12), u=X, v=Y) for z, w, t in ((0.37, 0.11, 0.012), (0.4, 0.15, 0.009),
                                                                        (0.56, 0.15, 0.008), (0.6, 0.12, 0.007))]
    rings.append([W(0.625)] * len(rings[0]))
    b.loft(rings, "steel", "weapon", "metal", smooth=False, cap0=True)
    for sy in (-1, 1):  # bright ground edges down the sides
        b.seg(W(0.41, 0.0, sy * 0.073), W(0.56, 0.0, sy * 0.073), 0.006, 0.0094, "steel_edge", "weapon",
              out=(0, sy, 0), mat="metal")


def trench_knife(b: Body):
    """Trench knife with a knuckle-duster guard: a ribbed wooden grip, a steel bow with studs over the
    fingers (at -Y, the knuckles) and a short double-edged blade."""
    o = weapon_origin(b)
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    Z = (0, 0, 1)
    b.lathe(W(-0.075), Z, [(0.0, 0.0), (0.016, 0.002), (0.019, 0.014), (0.019, 0.13), (0.016, 0.14)], "wood_dark",
            "weapon", sides=8, caps=False)
    for z in (-0.04, 0.0, 0.04):
        collar(b, o, z, 0.0195, 0.005, "brown_dark")
    b.lathe(W(-0.09), Z, [(0.0, 0.0), (0.016, 0.004), (0.02, 0.016), (0.0, 0.02)], "steel_dark", "weapon", "metal",
            sides=8, caps=False)  # pommel
    b.rbox(W(0.07, 0.0, -0.012), (0.022, 0.07, 0.012), "steel_dark", "weapon", "metal", bevel=0.004)  # cross guard
    pts = [W(0.07, 0, -0.044), W(0.04, 0, -0.062), W(-0.02, 0, -0.066), W(-0.07, 0, -0.054), W(-0.085, 0, -0.016)]
    b.strap(pts, 0.024, 0.006, "steel_dark", "weapon", outs=[(0, -1, 0.3), (0, -1, 0), (0, -1, -0.2), (0, -0.6, -1)],
            mat="metal")
    for z in (0.03, -0.01, -0.05):  # studs on the bow
        b.cone(W(z, 0, -0.064), W(z, 0, -0.082), 0.007, "steel", "weapon", "metal", sides=4)
    rings = [place(o, z, diamond(w, th), u=(0, 1, 0), v=(1, 0, 0)) for z, w, th in ((0.078, 0.03, 0.008),
                                                                                   (0.22, 0.026, 0.007))]
    rings.append([W(0.29)] * len(rings[0]))
    b.loft(rings, "steel", "weapon", "metal", smooth=False, cap0=True, colors=edged("steel", DOUBLE_EDGE))


def build_grenadier():
    hand_pt = (0.245, 0.87, 0.0)
    sk = make_skeleton(extra=[("grenade", "hand_L", hand_pt)])
    b = Body(sk)
    b.human(muscle=0.55, weight=0.05, arm=1.03, loose=1.15, folds=("uniform", "uniform"))
    trooper(b, stripe="yellow", straps=False, pouches=())
    # canvas bandolier of grenade pouches over the left shoulder, the carbine's sling over the right
    torso_strap(b, 0.110, 1.46, -0.135, 1.06, 0.056, "army", inflate=0.016, thick=0.007, n=5)
    for i, t in enumerate((0.3, 0.52, 0.74)):
        x, y = 0.110 + (-0.135 - 0.110) * t, 1.46 + (1.06 - 1.46) * t
        p, R = b.on(x, y, 1, 0.022)
        j = "chest" if y > 1.22 else "spine"
        Rl = R @ rot_z(-0.55)
        b.rbox(p + R[:, 2] * 0.018, (0.07, 0.08, 0.042), "army", j, bevel=0.012, rot=Rl)
        b.rbox(p + R[:, 2] * 0.03 + Rl @ v3(0, 0.026, 0.004), (0.074, 0.036, 0.034), "army_fold", j, bevel=0.008,
               rot=Rl)  # flap
        b.ball(p + R[:, 2] * 0.047 + Rl @ v3(0, 0.014, 0), (0.007, 0.007, 0.004), "steel", j, "metal", rings=2, segs=6)
    torso_strap(b, -0.110, 1.46, 0.135, 1.06, 0.028, "leather", inflate=0.008, thick=0.005, n=4)
    carbine_on_back(b)
    # stick grenades tucked behind the belt on the right, heads up
    for x, tilt in ((-0.07, 0.1), (-0.13, 0.2)):
        p, R = b.on(x, 1.0, 1, 0.026)
        ax = normalize(v3(-tilt * 0.6, 1, 0.12))
        stick_grenade(b, p - ax * 0.12, ax, "spine")
    # the grenade bag on the left hip: a canvas haversack, the handles of more grenades out of its mouth
    c = v3(0.175, 0.9, -0.035)
    F = frame(normalize(v3(0.9, 0, 0.25)), (0, 1, 0))
    b.rbox(c, (0.17, 0.18, 0.09), "army", "hips", bevel=0.03, rot=F, taper=(1.0, 0.9))
    b.rbox(c + F @ v3(0, 0.07, 0.028), (0.175, 0.07, 0.05), "army_fold", "hips", bevel=0.014, rot=F)
    for dx, lean in ((-0.045, -0.15), (0.0, 0.05), (0.045, 0.2)):
        ax = F @ normalize(v3(lean, 1, -0.2))
        base = c + F @ v3(dx, 0.02, -0.012)
        b.lathe(base, ax, [(0.0135, 0.0), (0.0135, 0.15), (0.016, 0.152)], "wood", "hips", sides=8, caps=False)
        b.lathe(base + ax * 0.15, ax, [(0.0, 0.0), (0.014, 0.0), (0.016, 0.004), (0.016, 0.022), (0.0, 0.024)],
                "steel", "hips", "metal", sides=8, caps=False)
    b.strap([b.on(0.15, 1.02, 1, 0.014)[0], c + F @ v3(-0.06, 0.09, 0.0)], 0.02, 0.005, "leather", "hips",
            outs=[(1, 0, 0.3)])
    mask_case(b, (-0.17, 0.89, -0.1), "hips", "army", r=0.04, h=0.19)
    canteen(b, (0.04, 0.9, -0.15), "hips", cover="army")
    # grenadier's badge on the left sleeve: a brass grenade with its flame
    c, d, x, z, rx, rz = b.limb_sec("L", "upperarm", 0.22)
    out = x
    b.ball(c + out * (rx + 0.004), (0.012, 0.012, 0.006), "gold", "upperarm_L", "metal", rings=3, segs=8)
    b.cone(c + out * (rx + 0.004) + v3(0, 0.01, 0), c + out * (rx + 0.004) + v3(0, 0.032, 0), 0.007, "gold",
           "upperarm_L", "metal", sides=4)
    spade(b)
    # the grenade in the left fist (shown only while it is thrown): handle through the fist, head forward
    o = b.P("grenade") / b.s
    stick_grenade(b, o - v3(0, 0, 0.05), (0, 0, 1), "grenade")
    return sk, b.g


def build_mg_gunner():
    sk = make_skeleton()
    b = Body(sk)
    b.human(muscle=0.60, weight=0.35, arm=1.04, loose=1.15, folds=("uniform", "uniform"))
    trooper(b, straps=False, pouches=())
    # a belt of machine-gun rounds over the left shoulder, a gunner's tool pouch, leather knee pads
    bandolier(b, 0.110, 1.46, -0.140, 1.05, color="army", loops="brass_shell", tips="bronze", n=14, width=0.05,
              t0=0.10, t1=0.94, inflate=0.010)
    pouch(b, -0.11, 1.0, "leather", "spine", 0.016, w=0.08, h=0.07, d=0.04)
    holster(b, 0.15, "black", "spine")
    mask_case(b, (-0.17, 0.89, -0.1), "hips", "army", r=0.04, h=0.19)
    canteen(b, (0.165, 0.9, -0.085), "hips", cover="army")
    for s in ("L", "R"):
        b.knee_cup(s, "leather", w=0.058, h=0.070, rise=0.018, edge="black", mat="cloth")
        b.knee_strap(s, "black", 0.12, 0.17)
    # small pack: the tool roll and the spare-barrel case
    p, R = b.on(0, 1.3, -1, 0.0)
    b.rbox(p + R @ v3(0, 0, 0.06), (0.26, 0.22, 0.1), "army", "chest", bevel=0.035, rot=R, taper=(0.95, 0.9))
    b.rbox(p + R @ v3(0, 0.06, 0.112), (0.25, 0.1, 0.02), "army_fold", "chest", bevel=0.01, rot=R)
    case = p + R @ v3(0.0, -0.1, 0.1)
    b.lathe(case + R @ v3(-0.15, 0, 0), R @ v3(1, 0, 0), [(0.0, 0.0), (0.034, 0.002), (0.036, 0.02), (0.036, 0.28),
                                                          (0.032, 0.3), (0.0, 0.302)], "leather", "chest", sides=10,
            caps=False)
    for dx in (-0.08, 0.08):  # its straps
        b.lathe(case + R @ v3(dx, 0, 0), R @ v3(1, 0, 0), [(0.037, -0.01), (0.039, -0.008), (0.039, 0.008),
                                                         (0.037, 0.01)], "black", "chest", sides=10, caps=False)
    trench_knife(b)
    return sk, b.g


# --- animations ------------------------------------------------------------

def grenadier_anims():
    """The line soldier's set with the spade (saber style) and the overhand grenade throw with the left hand, released at 1.0 s."""
    import moves_soldiers
    hide = {"scale:grenade": (HIDE, 0, 0)}
    A = soldier_anims("saber")
    for a in A:
        a.base.update(hide)
        if getattr(a, "items", None) is not None:
            a.show("grenade", (0.0, False))
    A.append(moves_soldiers.grenade(merge(soldier_stance("saber"), hide)))
    return A


# the kneeling gunner at the gun's grips (gun space: MG_GUNNER is his origin; solved so that the centres
# of his fists sit on the grips, MG_GRIP_*, grip axis up)
GUN_BODY = {"root": (0, -0.45, 0), "hips": (14, 0, 0), "spine": (6, 0, 0), "chest": (4, 0, 0), "neck": (-10, 0, 0),
            "head": (-14, 0, 0),
            "thigh_L": (-14, 0, 4), "shin_L": (104, 0, 0), "foot_L": (40, 0, 0),
            "thigh_R": (-14, 0, -4), "shin_R": (104, 0, 0), "foot_R": (40, 0, 0)}


def gun_arms():
    """Arm angles that put the fists' centres on the gun's grips with the grips upright (numerically
    solved on the standard skeleton, a few hundredths of a degree is plenty)."""
    from gen_roster import pose_frames
    sk = make_skeleton()
    out = {}
    for s, sx in (("L", 1), ("R", -1)):
        tgt = v3(sx * MG_GRIP_X, MG_GRIP_Y, MG_GRIP_Z - MG_GUNNER[2])

        def err(x):
            pose = merge(GUN_BODY, {f"upperarm_{s}": (x[0], x[1], x[2]), f"forearm_{s}": (x[3], 0, 0),
                                    f"hand_{s}": (x[4], 0, 0)})
            G, P = pose_frames(sk, pose)
            h = "hand_" + s
            p = P[h] + G[h] @ v3(0, -0.06, 0)
            ax = G[h] @ v3(0, 0, 1)
            return float(400 * np.sum((p - tgt) ** 2) + 2 * (1 - ax[1]) + 1e-5 * (x[1] ** 2 + x[4] ** 2))
        x = np.array([-30.0, -sx * 36.0, sx * 16.0, -56.0, -22.0])
        step = 8.0
        best = err(x)
        while step > 0.02:  # coordinate descent
            moved = False
            for i in range(5):
                for d in (step, -step):
                    y = x.copy()
                    y[i] += d
                    e = err(y)
                    if e < best:
                        x, best, moved = y, e, True
            if not moved:
                step /= 2
        out.update({f"upperarm_{s}": tuple(round(float(v), 2) for v in x[:3]),
                    f"forearm_{s}": (round(float(x[3]), 2), 0, 0), f"hand_{s}": (round(float(x[4]), 2), 0, 0)})
    return out


def mg_gunner_anims():
    """The line soldier's set with the trench knife (saber style) plus the two loops at the gun: gun_idle
    (kneeling, hands on the grips, eyes down the sights) and gun_fire (0.4 s: four recoil kicks shaking
    him, the knife put away for both)."""
    A = soldier_anims("saber")
    G = merge(GUN_BODY, gun_arms(), {"scale:weapon": (HIDE, 0, 0)})
    a = Anim("gun_idle", 2.0, G, loop=True)
    a.springs = True
    a.footwork = False                      # (he kneels)
    wb = periodic(2.0, 1)
    a.overlay(lambda bone, t: (1.2 * math.sin(wb * t), 0, 0) if bone == "chest" else
              ((-1.0 * math.sin(wb * t), 0, 0) if bone in ("upperarm_L", "upperarm_R") else
               ((0.8 * math.sin(wb * t + 1.0), 4 * math.sin(wb * t + 0.4) - 1.5, 0) if bone == "head" else None)))
    A.append(a)
    a = Anim("gun_fire", 0.4, G, loop=True)
    a.chain, a.footwork = None, False
    k4 = periodic(0.4, 4)

    def kick(bone, t):
        r = max(0.0, math.sin(k4 * t)) ** 2  # a sharp shove back each shot, eased out
        if bone == "root":
            return (0.0, -0.005 * r, -0.016 * r)
        if bone == "chest":
            return (-3.0 * r, 0.8 * math.sin(k4 * t * 0.5), 0)
        if bone in ("upperarm_L", "upperarm_R"):
            return (3.0 * r, 0, 0)
        if bone in ("forearm_L", "forearm_R"):
            return (-4.0 * r, 0, 0)
        if bone == "head":
            return (-1.6 * r, 1.2 * math.sin(k4 * t * 0.5 + 1), 0.8 * math.sin(k4 * t * 0.75))
        return None
    a.overlay(kick)
    A.append(a)
    return A
