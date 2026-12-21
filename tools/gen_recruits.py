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
from gen_characters import (DOUBLE_EDGE, FOLD, LEGS_NEUTRAL, LEGS_SQUAT, SINGLE_EDGE, Body, armband, axis_frame,
                            bandolier, blade_sec, breathe_overlay, buckle, canteen, chin_strap, collar, collar_tabs,
                            diamond, edged, frame, gas_mask, holster, make_skeleton, mask_case, merge, outfit, periodic,
                            place, pouch, run_overlay, sect, shirt_collar, shoulder_boards, soldier_anims,
                            soldier_helmet, soldier_stance, stand_collar, stubble, sweep_arm, torso_strap, tunic_skirt,
                            weapon_origin, wrap, y_straps)
from gen_field import MG_GRIP_X, MG_GRIP_Y, MG_GRIP_Z, MG_GUNNER
from gen_roster import HIDE, fix_getup2, sweep_l
from glb import Anim, normalize, rot_x, rot_y, rot_z, v3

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


def ivo_coat_tears(b: Body, O, hem_y):
    """The worn greatcoat: ragged tongues of cloth torn out of the hem and loose threads."""
    rng = np.random.default_rng(11)
    for s, sx in (("L", 1), ("R", -1)):
        for ang in (40, 115, 160, 230, 300):
            a = math.radians(ang)
            r = 0.17
            x0, z0 = sx * (0.1 + r * 0.6 * math.cos(a)), r * math.sin(a) * (1.0 if math.sin(a) > 0 else 1.05)
            ln = 0.04 + 0.04 * rng.random()
            out = normalize(v3(x0 - sx * 0.1, 0, z0))
            p0 = v3(x0, hem_y + 0.02, z0) + out * 0.006
            b.strap([p0, p0 + v3(0, -ln * 0.6, 0) + out * 0.006, p0 + v3(0.004 * sx, -ln, 0) + out * 0.004], 0.03,
                    0.004, O("greatcoat_dark"), f"thigh_{s}", outs=[tuple(out)], widths=[0.03, 0.022, 0.004])
            for k in range(2):  # threads hanging from the tear
                q = p0 + v3(0.008 * (k - 0.5), -ln * 0.4, 0) + out * 0.008
                b.seg(q, q + v3(0.003, -0.03 - 0.02 * rng.random(), 0.002), 0.0025, 0.0015, O("greatcoat_worn"),
                      f"thigh_{s}", out=tuple(out))


def combed_back(b: Body, part=0.03, n=9):
    """Longer hair on top, combed back from the forehead over the crown with a side parting at x = part:
    broad flat locks that rise out of the cropped cap at the hairline and taper away over the crown."""
    hs = b.hs
    shades = ("hair", "hair_lo", "hair")
    for i, x in enumerate(np.linspace(-0.07, 0.074, n)):
        if abs(x - part) < 0.006:
            continue
        s = -1.0 if x < part else 1.0  # combed away from the parting
        y_top = 1.772
        while y_top < 1.818 and hs.at(y_top + 0.002)[1] > abs(x) + 0.014:
            y_top += 0.002
        fr = [(1.766, 0.0, 0.009), (1.78, 0.1, 0.017), ((1.78 + y_top) / 2, 0.35, 0.02), (y_top, 0.6, 0.02)]
        bk = [(y_top - 0.014, 0.8, 0.017), (1.762, 1.0, 0.012)]
        pts = []
        for y, f, inf in fr:
            xx = x + s * 0.012 * f
            pts.append(v3(xx, y, hs.z(xx, y, 1, inf)))
        for y, f, inf in bk:
            xx = x + s * 0.012 * f
            pts.append(v3(xx, y, hs.z(xx, y, -1, inf)))
        w = 0.036 if abs(x) < 0.05 else 0.028
        b.lock(pts, [w * 0.5, w, w * 1.05, w, w * 0.8, 0.0], 0.011, shades[i % len(shades)], sides=6)


def build_ivo():
    S = IS
    sk = make_skeleton(scale=S, extra=[("weapon_L", "hand_L", HAND_PT), ("muzzle", "weapon_L", MUZZLE_PT)])
    sk.static.add("muzzle")
    b = Body(sk, scale=S, hi=True)
    O = outfit("ivo")  # his garments' colours are outfit slots (glb.OUTFITS)
    b.bulk = 0.82  # lean: long arms and legs, no bulk
    C, CD = O("greatcoat"), O("greatcoat_dark")
    b.torso(C, C, O("breeches"), width=0.97, depth=0.95)
    b.limbs(C, C, "black", O("breeches"), O("breeches"), "black", arm_r=0.96, leg_r=0.93, tread_r=0.93,
            boot_top=0.5, boot="jack", cuff=CD, worn=True, blouse=False, thigh_r=1.14)
    # greatcoat to below the knees, its hem darker with wear and torn
    hem_y = 0.4
    b.skirt([(1.05, 0.078, 0.088, 0.104, 0.11), (0.94, 0.088, 0.106, 0.124, 0.132), (0.7, 0.1, 0.12, 0.14, 0.148),
             (hem_y, 0.112, 0.138, 0.158, 0.166)], C, hem=CD, hem_h=0.03)
    ivo_coat_tears(b, O, hem_y)
    # wide turned-down collar over a dark shirt, broad lapels with a double row of buttons (two torn off)
    shirt_collar(b, "charcoal", open_=0.03, r=0.062)
    b.applique([(-0.03, 1.44), (0.03, 1.44), (0.05, 1.5), (-0.05, 1.5)], "charcoal", "chest", inflate=0.001,
               thick=0.003)
    stand_collar(b, C, r=0.078, h=0.07)
    for sx in (1, -1):
        lapel = [(sx * 0.03, 1.27), (sx * 0.11, 1.35), (sx * 0.175, 1.46), (sx * 0.095, 1.515), (sx * 0.05, 1.45)]
        b.applique(lapel[::sx], C, "chest", inflate=0.004, thick=0.012)
        b.applique([(sx * 0.03, 1.27), (sx * 0.05, 1.45), (sx * 0.044, 1.45), (sx * 0.024, 1.27)][::sx], CD, "chest",
                   inflate=0.016, thick=0.004)  # the lapel's turned edge
        for i, (y, j) in enumerate(((1.1, "spine"), (1.19, "spine"), (1.28, "chest"))):
            if (sx > 0 and i == 1) or (sx < 0 and i == 2):  # torn off: a tuft of thread where it was
                p, R = b.on(sx * 0.07, y, 1, 0.006)
                for k in range(3):
                    b.seg(p, p + R @ v3(0.006 * (k - 1), -0.012 - 0.004 * k, 0.002), 0.0025, 0.0015,
                          O("greatcoat_worn"), j, out=tuple(R[:, 2]))
                continue
            b.button(sx * 0.07, y, "steel_dark", j, 0.0095, inflate=0.006)
    # where the shoulder boards were: an unfaded patch and the frayed stitching
    for sx in (1, -1):
        R = rot_z(-sx * 0.36)
        c = v3(sx * 0.176, 1.507, -0.008)
        b.rbox(c, (0.108, 0.006, 0.062), CD, "chest", bevel=0.002, rot=R)
        for k in range(4):
            q = c + R @ v3(sx * (0.05 - 0.032 * k), 0.003, 0.03 * (1 if k % 2 else -1))
            b.seg(q, q + R @ v3(sx * 0.008, 0.004, 0.012 * (1 if k % 2 else -1)), 0.003, 0.0015, O("greatcoat_worn"),
                  "chest", out=(0, 1, 0))
    for sx in (1, -1):  # ripped-off collar tabs
        a = sx * 0.62
        d = v3(math.sin(a), 0, math.cos(a))
        p = v3(0, 1.545, -0.012) + d * 0.11
        b.rbox(p, (0.034, 0.034, 0.004), CD, "chest", bevel=0.002, rot=frame(d + v3(0, 0.5, 0), (0, 1, 0)))
    # belt over the coat, cross strap from the right shoulder, holster on the left hip, cartridge pouch
    b.band(1.0, 1.058, 0.03, "leather", "spine")
    buckle(b, 1.029, "steel", "spine", 0.034, w=0.056, h=0.05)
    torso_strap(b, -0.12, 1.46, 0.15, 1.07, 0.034, "leather", inflate=0.024, n=5)
    holster(b, 0.165, "leather", "spine", y=1.02, drop=0.16)
    pouch(b, -0.12, 1.02, "leather", "spine", 0.034, w=0.06, h=0.05, d=0.035, flap="brown_dark")
    # red armband on the left arm, knotted, its ends hanging
    armband(b, O("red"), arm_r=0.96, s="L")
    c, d, xx, zz, rx, rz = b.limb_sec("L", "upperarm", 0.43)
    p = c + xx * (rx + 0.008)
    b.ball(p, (0.012, 0.016, 0.014), O("red"), "upperarm_L", rings=3, segs=8)
    for k, (dz, ln) in enumerate(((-0.008, 0.06), (0.01, 0.05))):
        q = p + v3(0, 0, dz)
        b.strap([q, q + d * ln * 0.5 + xx * 0.006, q + d * ln + xx * 0.004], 0.02, 0.004, O("red_dark"),
                "upperarm_L", outs=[tuple(xx)], widths=[0.016, 0.02, 0.018])
    # head: lean, hard face, cheek scar, stubble; short dark hair going grey at the temples
    b.neck_head("skin", eyes="iris_grey", jaw=1.06, brows="hair", lips="lip", age=1, brow=(-0.0014, 0.0004, 1.15),
                gaunt=0.32)
    hs = b.hs
    stubble(b, "stubble")
    b.hair_cap("hair", front=1.768, side=1.676, back=1.615, thick=0.004, puff=-0.005, rows=4, ridges=0.12,
               jag=0.001)  # cropped short at the back and sides
    combed_back(b, part=0.03)
    for sx in (1, -1):  # going grey at the temples: fine grey strands combed back over the ears
        ang = lambda a, sx=sx: math.radians(a) if sx > 0 else math.pi - math.radians(a)
        for k in range(6):
            a0, y0 = 30 - 5 * k, 1.735 - 0.008 * k
            pts = [hs.point(ang(a0), y0, 0.0105), hs.point(ang(a0 - 12), y0 - 0.012, 0.0115),
                   hs.point(ang(a0 - 26), y0 - 0.02, 0.0105)]
            b.lock(pts, [0.009, 0.008, 0.0], 0.003, "hair_grey" if k % 2 else "hair_grey_lo", sides=4)
    x = -0.058  # the scar: a pale welt down the right cheek to the jaw
    pts = [v3(x, 1.668, hs.z(x, 1.668) + 0.002), v3(x - 0.006, 1.64, hs.z(x - 0.006, 1.64) + 0.002),
           v3(x - 0.01, 1.608, hs.z(x - 0.01, 1.608) + 0.002)]
    b.seg(pts[0], pts[1], 0.0035, 0.0018, "lip_pale", "head", out=normalize(v3(-0.5, 0, 1)))
    b.seg(pts[1], pts[2], 0.003, 0.0016, "lip_pale", "head", out=normalize(v3(-0.6, 0, 1)))
    cavalry_sabre(b)
    revolver(b)
    return sk, b.g


# ---------------------------------------------------------------------------
# Ivo animations
# ---------------------------------------------------------------------------

# weight on the back (right) foot, the left foot light in front
I_LEGS = {"thigh_L": (-26, 6, 8), "shin_L": (22, 0, 0), "foot_L": (4, -6, 0),
          "thigh_R": (12, -14, -8), "shin_R": (34, 0, 0), "foot_R": (-46, 14, 0)}
I_WIDE = {"thigh_L": (-40, 10, 16), "shin_L": (46, 0, 0), "foot_L": (-6, -10, 0),
          "thigh_R": (22, -10, -16), "shin_R": (38, 0, 0), "foot_R": (-60, 10, 0)}
I_LUNGE = {"thigh_L": (-78, 6, 10), "shin_L": (84, 0, 0), "foot_L": (-6, 0, 0),
           "thigh_R": (36, -6, -8), "shin_R": (26, 0, 0), "foot_R": (-58, 0, 0)}
I_TUCK = {"thigh_L": (-105, 0, 10), "shin_L": (125, 0, 0), "foot_L": (-20, 0, 0),
          "thigh_R": (-95, 0, -10), "shin_R": (130, 0, 0), "foot_R": (-20, 0, 0)}
I_SIDE = {"thigh_L": (-24, 30, 20), "shin_L": (26, 0, 0), "foot_L": (-2, -20, 0),
          "thigh_R": (14, 20, -20), "shin_R": (30, 0, 0), "foot_R": (-40, 24, 0)}  # side-on, feet apart

IVO_STANCE = merge(I_LEGS, {
    "root": (0, -0.07, 0), "hips": (0, -20, 0), "spine": (2, -4, 0), "chest": (-2, -6, 0), "neck": (0, 12, 0),
    "head": (-2, 14, 0),
    # sabre low and forward, edge down
    "upperarm_R": (-22, 0, -12), "forearm_R": (-38, 0, 0), "hand_R": (0, 0, 0), "weapon@aim": (16, 32, 0),
    # revolver hanging at the left side, pointing at the ground ahead
    "upperarm_L": (-12, 0, 14), "forearm_L": (-26, 0, 0), "hand_L": (10, 0, 0), "weapon_L": (0, 0, 0),
    "scale:weapon_L": (1, 0, 0),
})


def aim_l(yaw=0.0, pitch=0.0, bend=0.0, wrist=0.0):
    """Left arm straight out with the revolver upright: yaw (degrees, > 0 outwards to the left) from
    straight ahead of the chest, pitch > 0 up."""
    return {"upperarm_L": (-86 - pitch, yaw, 4), "forearm_L": (bend, 0, 0), "hand_L": (wrist, 0, 0)}


def recoil_l(yaw=0.0, pitch=0.0, k=1.0):
    """The kick of a shot: muzzle flipped up, elbow and wrist giving."""
    return aim_l(yaw, pitch + 10 * k, bend=-26 * k, wrist=-22 * k)


def shoot(a, t, yaw, pitch=0.0, extra=None, k=1.0):
    """A shot at time t: aimed just before, the recoil right after, the arm settling back."""
    e = extra or {}
    a.key(t - 0.035, merge(aim_l(yaw, pitch), e), "out")
    a.key(t, merge(aim_l(yaw, pitch), e), "lin")
    a.key(t + 0.04, merge(recoil_l(yaw, pitch, k), e), "snap")
    a.hit(t)


R_WIND = {"upperarm_R": (-40, -30, -70), "forearm_R": (-40, 0, 0), "weapon@aim": (-125, -8, 90)}  # cocked right
R_HIGH = {"upperarm_R": (-160, 0, -40), "forearm_R": (-40, 0, 0), "weapon@aim": (-30, -120, 0)}  # overhead
R_BACK = {"upperarm_R": (40, 0, -24), "forearm_R": (-14, 0, 0), "weapon@aim": (-20, 150, 180)}  # trailing low
R_CHAMBER = {"upperarm_R": (18, 0, -22), "forearm_R": (-112, 0, 0), "weapon@aim": (2, 2, 90)}  # drawn back to thrust
R_THRUST = {"upperarm_R": (-86, 4, -6), "forearm_R": (-4, 0, 0), "weapon@aim": (4, 4, 90)}
L_TUCK = {"upperarm_L": (14, 0, 18), "forearm_L": (-70, 0, 0), "hand_L": (0, 0, 0)}  # revolver held back at the hip


def ivo_anims():
    A = []
    S = IVO_STANCE
    hide, show = {"scale:weapon_L": (HIDE, 0, 0)}, {"scale:weapon_L": (1, 0, 0)}

    a = Anim("idle", 2.2, S, loop=True)
    a.overlay(breathe_overlay(2.2, amt=2.2, bob=0.008))
    w = 2 * math.pi / 2.2
    # the coat hem sways (the skirt halves turn with the thighs), the sabre's point drifts, the gun hand twitches
    a.overlay(lambda bone, t: (0, 2.2 * math.sin(w * t + 0.5), 0) if bone == "thigh_L" else
              ((0, -2.2 * math.sin(w * t + 1.1), 0) if bone == "thigh_R" else
               ((2 * math.sin(w * t), 3 * math.sin(w * t + 1.0), 0) if bone == "weapon@aim" else
                ((3 * math.sin(2 * w * t), 0, 0) if bone == "hand_L" else None))))
    A.append(a)

    run = merge(S, LEGS_NEUTRAL, {"root": (0, -0.05, 0), "hips": (0, 0, 0), "spine": (20, 0, 0), "chest": (4, 0, 0),
                                  "neck": (0, 0, 0), "head": (-18, 0, 0),
                                  "upperarm_R": (30, 0, -16), "forearm_R": (-16, 0, 0), "weapon@aim": (-16, 154, 180),
                                  "upperarm_L": (0, 0, 14), "forearm_L": (-80, 0, 0), "hand_L": (-10, 0, 0)})
    a = Anim("run", 0.54, run, loop=True)
    ro = run_overlay(0.54, amp=62, knee=112, bob=0.06, arm=0, twist=8, lean=6, duty=0.22, speed=7.4)
    a.overlay(ro)

    def pump(bone, t):  # the gun arm pumps against the legs, the sabre arm swings a little
        d = ro.duty
        s = math.cos(2 * math.pi * ((t / 0.54) % 1.0 - (d + (1 - d) * 0.72)))  # +1: left leg forward
        if bone == "upperarm_L":
            return (44 * s, 0, 0)
        if bone == "forearm_L":
            return (-14 * s, 0, 0)
        if bone == "upperarm_R":
            return (-16 * s, 0, 0)
        return None
    a.overlay(pump)
    A.append(a)

    # --- light combo ------------------------------------------------------------------------
    a = Anim("atk1", 0.55, S)  # horizontal cut, right to left
    a.key(0.08, merge(I_WIDE, R_WIND, L_TUCK, {"hips": (0, -44, 0), "spine": (6, -10, 0), "chest": (0, -24, 0),
                                               "head": (-6, 30, 0), "root": (0, -0.1, -0.02)}), "out")
    a.key(0.2, {"hips": (0, 26, 0), "spine": (12, 10, 0), "chest": (0, 26, 0), "head": (-8, -14, 0),
                **sweep_arm(120, lift=-78, bend=-8), "weapon@aim": (105, 6, 90), "root": (0, -0.14, 0.12)}, "snap")
    a.key(0.3, {**sweep_arm(145, lift=-70, bend=-14), "weapon@aim": (135, 12, 90)}, "out")
    a.key(0.55, S)
    a.hit(0.16)
    A.append(a)

    a = Anim("atk2", 0.55, S)  # backhand, left to right
    a.key(0.08, merge(I_WIDE, L_TUCK, {"hips": (0, 30, 0), "spine": (6, 10, 0), "chest": (0, 30, 0),
                                       "head": (-6, -20, 0), **sweep_arm(150, lift=-60, bend=-60),
                                       "weapon@aim": (130, -6, -90), "root": (0, -0.1, 0.0)}), "out")
    a.key(0.2, {"hips": (0, -42, 0), "spine": (12, -8, 0), "chest": (0, -30, 0), "head": (-8, 30, 0),
                **sweep_arm(-28, lift=-80, bend=-4), "weapon@aim": (-108, 4, -90), "root": (0, -0.14, 0.14)}, "snap")
    a.key(0.3, {**sweep_arm(-44, lift=-74, bend=-6), "weapon@aim": (-135, 10, -90)}, "out")
    a.key(0.55, S)
    a.hit(0.16)
    A.append(a)

    a = Anim("atk3", 0.6, S)  # stepping lunge, a straight thrust
    a.key(0.1, merge(I_WIDE, R_CHAMBER, {"upperarm_L": (-30, 0, 40), "forearm_L": (-30, 0, 0), "hips": (0, -30, 0),
                                         "spine": (10, -6, 0), "chest": (0, -16, 0), "head": (-10, 24, 0),
                                         "root": (0, -0.12, -0.04)}), "out")
    a.key(0.22, merge(I_LUNGE, R_THRUST, {"upperarm_L": (40, 0, 36), "forearm_L": (-20, 0, 0), "hips": (0, -10, 0),
                                          "spine": (22, -4, 0), "chest": (4, 0, 0), "head": (-22, 6, 0),
                                          "root": (0, -0.3, 0.34)}), "snap")
    a.key(0.36, {"root": (0, -0.28, 0.32)}, "smooth")
    a.key(0.6, S)
    a.hit(0.21)
    A.append(a)

    a = Anim("atk4", 0.75, S)  # full turn: a spinning cut all the way round
    a.key(0.1, merge(I_WIDE, L_TUCK, {"hips": (0, 40, 0), "chest": (0, 20, 0), "spine": (8, 0, 0),
                                      "root": (0, -0.14, 0), "upperarm_R": (-60, 80, -40), "forearm_R": (-100, 0, 0),
                                      "weapon@aim": (95, 8, -90)}), "out")
    a.key(0.34, {"hips": (0, -320, 0), "chest": (0, -8, 0), **sweep_arm(-10, lift=-80, bend=-6),
                 "weapon@aim": (-95, 4, -90), "root": (0, -0.16, 0.08)}, "lin")
    a.key(0.44, {"hips": (0, -350, 0), **sweep_arm(-24, lift=-72, bend=-10), "weapon@aim": (-118, 10, -90)}, "out")
    a.key(0.75, merge(S, {"hips": (0, -380, 0)}))
    a.hit(0.3)
    A.append(a)

    # two cuts, then the revolver at point-blank range
    a = Anim("atk5", 0.85, S)
    a.key(0.06, merge(I_WIDE, R_WIND, L_TUCK, {"hips": (0, -40, 0), "chest": (0, -20, 0), "root": (0, -0.1, 0)}),
          "out")
    a.key(0.15, {"hips": (0, 22, 0), "chest": (0, 22, 0), "spine": (10, 8, 0), **sweep_arm(125, lift=-74, bend=-10),
                 "weapon@aim": (110, 8, 90), "root": (0, -0.14, 0.08)}, "snap")
    a.key(0.24, merge({"hips": (0, 26, 0), "chest": (0, 28, 0), **sweep_arm(150, lift=-60, bend=-60),
                       "weapon@aim": (135, -4, -90)}), "out")
    a.key(0.33, {"hips": (0, -34, 0), "chest": (0, -26, 0), "spine": (10, -8, 0), **sweep_arm(-30, lift=-80, bend=-4),
                 "weapon@aim": (-110, 6, -90), "root": (0, -0.14, 0.16)}, "snap")
    # the sabre swept back out of the way, the gun hand driven forward: the shot, the kick
    gun = merge(I_LUNGE, R_BACK, {"hips": (0, -20, 0), "spine": (14, -6, 0), "chest": (0, -10, 0),
                                  "head": (-12, 16, 0), "root": (0, -0.26, 0.3)})
    a.key(0.5, merge(gun, aim_l(36, -4)), "out")
    shoot(a, 0.6, 36, -4, gun, k=1.3)
    a.key(0.7, merge(aim_l(36, 2, bend=-10)), "smooth")
    a.key(0.85, S)
    a.hit(0.15, 0.32)
    a.hits.sort()
    A.append(a)

    a = Anim("atk6", 0.9, S)  # rising diagonal, then an overhead chop
    a.key(0.1, merge(I_WIDE, L_TUCK, {"upperarm_R": (30, -20, -40), "forearm_R": (-20, 0, 0),
                                      "weapon@aim": (-60, 120, 40), "hips": (0, -40, 0), "spine": (20, -10, 0),
                                      "chest": (6, -14, 0), "root": (0, -0.2, 0)}), "out")
    a.key(0.24, {"upperarm_R": (-160, 30, -30), "forearm_R": (-20, 0, 0), "weapon@aim": (50, -110, 40),
                 "hips": (0, 24, 0), "spine": (-8, 10, 0), "chest": (-6, 16, 0), "head": (-16, -10, 0),
                 "root": (0, -0.04, 0.1)}, "snap")
    a.key(0.4, merge(R_HIGH, {"hips": (0, -10, 0), "spine": (-10, 0, 0), "chest": (-6, 0, 0), "head": (-14, 6, 0),
                              "root": (0, -0.02, 0.12)}), "smooth")
    a.key(0.54, merge(I_LUNGE, {"upperarm_R": (-58, 0, -10), "forearm_R": (-8, 0, 0), "weapon@aim": (-6, 70, 0),
                                "hips": (0, -14, 0), "spine": (34, -4, 0), "chest": (10, 0, 0), "head": (-26, 8, 0),
                                "root": (0, -0.32, 0.3)}), "snap")
    a.key(0.66, {"root": (0, -0.3, 0.28)}, "smooth")
    a.key(0.9, S)
    a.hit(0.22, 0.53)
    A.append(a)

    # Deserter's Verdict: a sweep all the way round, then three shots fanned left, centre, right
    a = Anim("atk7", 1.3, S)
    a.key(0.1, merge(I_WIDE, L_TUCK, {"hips": (0, 40, 0), "chest": (0, 20, 0), "root": (0, -0.16, 0),
                                      "upperarm_R": (-60, 80, -40), "forearm_R": (-100, 0, 0),
                                      "weapon@aim": (95, 8, -90)}), "out")
    a.key(0.36, {"hips": (0, -320, 0), "chest": (0, -8, 0), **sweep_arm(-10, lift=-80, bend=-6),
                 "weapon@aim": (-95, 4, -90), "root": (0, -0.18, 0.06)}, "lin")
    stand = merge(I_SIDE, R_BACK, {"hips": (0, -360 - 40, 0), "spine": (6, -10, 0), "chest": (0, -14, 0),
                                   "neck": (0, 20, 0), "head": (-6, 26, 0), "root": (0, -0.12, 0.1)})
    a.key(0.5, merge(stand, aim_l(84, 0)), "out")
    for t, yaw in ((0.66, 94), (0.84, 64), (1.02, 34)):  # the torso is turned 64 degrees to the right
        shoot(a, t, yaw, 0.0, stand, k=1.1)
    a.key(1.12, merge(stand, aim_l(30, 6, bend=-10)), "smooth")
    a.key(1.3, merge(S, {"hips": (0, -380, 0)}))
    a.hit(0.32)
    a.hits.sort()
    A.append(a)

    # --- charge attacks -----------------------------------------------------------------------
    up_r = {"upperarm_R": (-170, 0, -20), "forearm_R": (-12, 0, 0), "weapon@aim": (-12, -125, 180)}
    a = Anim("charge1", 0.8, S)  # Rising Cut: a crouch and a hop, the sabre ripping upwards
    a.key(0.14, merge(LEGS_SQUAT, R_BACK, L_TUCK, {"root": (0, -0.26, 0), "spine": (34, 0, 0), "hips": (0, -10, 0),
                                                   "chest": (6, 0, 0), "head": (-24, 0, 0)}), "out")
    a.key(0.3, merge(up_r, {"upperarm_L": (-20, 0, 50), "forearm_L": (-30, 0, 0), "root": (0, 0.2, 0.14),
                            "hips": (0, 10, 0), "spine": (-16, 0, 0), "chest": (-8, 0, 0), "head": (-16, 0, 0),
                            "thigh_L": (-34, 0, 5), "shin_L": (36, 0, 0), "foot_L": (20, 0, 0),
                            "thigh_R": (8, 0, -5), "shin_R": (18, 0, 0), "foot_R": (25, 0, 0)}), "snap")
    a.key(0.46, {"root": (0, 0.12, 0.14)}, "smooth")
    a.key(0.58, merge(LEGS_SQUAT, {"root": (0, -0.2, 0.12), "spine": (16, 0, 0)}), "in")
    a.key(0.8, S)
    a.hit(0.28)
    A.append(a)

    # Six Shooter: side-on, the revolver held at the hip, the sabre hand fanning the hammer for six shots
    a = Anim("charge2", 1.4, S)
    side = merge(I_SIDE, {"hips": (0, -50, 0), "spine": (4, -4, 0), "chest": (-4, 4, 0), "neck": (0, 20, 0),
                          "head": (-6, 22, 0), "root": (0, -0.12, 0)})
    hip = {"upperarm_L": (30, 45, 8), "forearm_L": (-115, 0, 0), "hand_L": (0, 0, 0)}
    kick = {"upperarm_L": (24, 45, 8), "forearm_L": (-128, 0, 0), "hand_L": (-18, 0, 0)}
    fan_up = {"upperarm_R": (-96, 96, -10), "forearm_R": (-40, 0, 0), "weapon@aim": (-108, 34, 90)}
    fan_dn = {"upperarm_R": (-70, 100, -10), "forearm_R": (-10, 0, 0), "weapon@aim": (-100, 26, 90)}
    a.key(0.18, merge(side, hip, fan_up), "out")
    hits = [0.3 + 0.1 * i for i in range(6)]
    for i, h in enumerate(hits):
        a.key(h - 0.045, merge(hip, fan_up), "out")
        a.key(h, merge(hip, fan_dn), "snap")  # the heel of the sabre hand slaps the hammer down
        a.key(h + 0.035, merge(kick, fan_dn), "snap")
        a.hit(round(h, 3))
    a.key(0.98, merge(hip, R_BACK), "smooth")
    a.key(1.4, S)
    A.append(a)

    # Cavalry Sweep: drop low, a full circle at ankle height that rises as it comes round
    a = Anim("charge3", 1.0, S)
    low = merge(LEGS_SQUAT, {"root": (0, -0.36, 0), "spine": (30, 0, 0), "chest": (8, 0, 0), "head": (-26, 0, 0)})
    a.key(0.14, merge(low, L_TUCK, {"hips": (0, 50, 0), "upperarm_R": (-40, 80, -40), "forearm_R": (-60, 0, 0),
                                    "weapon@aim": (100, 50, -90)}), "out")
    a.key(0.48, merge(low, {"hips": (0, -260, 0), **sweep_arm(-20, lift=-40, bend=-6), "weapon@aim": (-100, 46, -90),
                            "root": (0, -0.36, 0.04)}), "lin")
    a.key(0.64, merge(I_WIDE, {"hips": (0, -340, 0), **sweep_arm(-30, lift=-100, bend=-10),
                               "weapon@aim": (-110, -30, -90), "spine": (-4, 0, 0), "chest": (-4, 0, 0),
                               "head": (-10, 0, 0), "root": (0, -0.08, 0.06)}), "out")
    a.key(0.76, {"root": (0, -0.06, 0.06)}, "smooth")
    a.key(1.0, merge(S, {"hips": (0, -380, 0)}))
    a.hit(0.42)
    A.append(a)

    # Sabre Whirl: five spinning cuts, the last a leaping slam into the ground
    a = Anim("charge4", 1.5, S)
    a.chain = (0.012, 1.0)  # fast spin: keep the blade on the arm
    wide = merge(sweep_arm(-10, lift=-80, bend=-6), {"weapon@aim": (-95, 4, -90)})
    a.key(0.12, merge(I_WIDE, L_TUCK, {"hips": (0, 40, 0), "chest": (0, 16, 0), "root": (0, -0.14, 0),
                                       "upperarm_R": (-60, 80, -40), "forearm_R": (-100, 0, 0),
                                       "weapon@aim": (95, 8, -90)}), "out")
    a.key(0.2, merge(wide, {"hips": (0, -60, 0), "root": (0, -0.14, 0.02)}), "lin")
    a.key(0.86, merge(wide, {"hips": (0, -60 - 4 * 360, 0), "root": (0, -0.14, 0.1)}), "lin")
    a.key(0.94, merge(I_TUCK, R_HIGH, {"hips": (0, -1500, 0), "root": (0, 0.36, 0.2), "spine": (-12, 0, 0),
                                       "chest": (-8, 0, 0), "head": (-10, 0, 0)}), "out")
    slam = {"upperarm_R": (-56, 0, -10), "forearm_R": (-6, 0, 0), "weapon@aim": (-8, 76, 0)}
    a.key(1.04, merge(LEGS_SQUAT, slam, {"hips": (0, -1440 - 20, 0), "root": (0, -0.34, 0.3), "spine": (40, 0, 0),
                                        "chest": (12, 0, 0), "head": (-22, 0, 0)}), "in")
    a.key(1.22, {"root": (0, -0.32, 0.28)}, "smooth")
    a.key(1.5, merge(S, {"hips": (0, -1440 - 20, 0)}))
    a.hit(0.24, 0.38, 0.52, 0.66, 0.8, 1.04)
    A.append(a)

    # Lancer's Charge: a crouched dash with the sabre levelled like a lance (the game carries him
    # forward), a cut across at the end of it
    a = Anim("charge5", 0.9, S)
    lance = merge(I_LUNGE, {"upperarm_R": (-70, 10, -12), "forearm_R": (-20, 0, 0), "weapon@aim": (4, 2, 90),
                            "upperarm_L": (40, 0, 30), "forearm_L": (-30, 0, 0), "hips": (0, -16, 0),
                            "spine": (30, -4, 0), "chest": (8, 0, 0), "neck": (0, 0, 0), "head": (-30, 6, 0),
                            "root": (0, -0.3, 0.1)})
    a.key(0.1, merge(LEGS_SQUAT, R_CHAMBER, L_TUCK, {"root": (0, -0.26, -0.06), "spine": (26, 0, 0),
                                                     "head": (-20, 0, 0)}), "out")
    a.key(0.2, lance, "out")
    a.key(0.5, merge(lance, {"root": (0, -0.28, 0.16), "upperarm_R": (-74, 6, -10)}), "smooth")
    a.key(0.56, merge(I_WIDE, R_WIND, {"hips": (0, -40, 0), "chest": (0, -16, 0), "root": (0, -0.18, 0.18)}), "out")
    a.key(0.64, {"hips": (0, 26, 0), "chest": (0, 24, 0), "spine": (12, 8, 0), **sweep_arm(130, lift=-74, bend=-8),
                 "weapon@aim": (115, 8, 90), "root": (0, -0.2, 0.26)}, "snap")
    a.key(0.74, {**sweep_arm(150, lift=-66, bend=-14), "weapon@aim": (140, 12, 90)}, "out")
    a.key(0.9, S)
    a.hit(0.62)
    A.append(a)

    # Execution: a lunging thrust that pins, then the revolver jammed against the enemy and fired
    a = Anim("charge6", 1.2, S)
    a.key(0.12, merge(I_WIDE, R_CHAMBER, L_TUCK, {"hips": (0, -30, 0), "spine": (10, -6, 0), "chest": (0, -14, 0),
                                                  "root": (0, -0.14, -0.04)}), "out")
    pin = merge(I_LUNGE, R_THRUST, {"hips": (0, -10, 0), "spine": (24, -4, 0), "chest": (4, 0, 0),
                                    "head": (-22, 6, 0), "root": (0, -0.3, 0.36)})
    a.key(0.28, merge(pin, {"upperarm_L": (30, 0, 30), "forearm_L": (-30, 0, 0)}), "snap")
    jam = merge(pin, {"upperarm_R": (-70, 0, -14), "forearm_R": (-30, 0, 0), "weapon@aim": (-10, 10, 90),
                      "spine": (28, 4, 0), "chest": (6, 10, 0), "root": (0, -0.32, 0.42)})
    a.key(0.5, merge(jam, aim_l(14, -8, bend=-20)), "smooth")
    a.key(0.6, merge(jam, aim_l(10, -10, bend=-10)), "out")
    a.key(0.62, merge(jam, aim_l(10, -10, bend=-10)), "lin")
    a.key(0.67, merge(jam, recoil_l(10, -4, 1.8), {"spine": (14, 4, 0), "chest": (-6, 8, 0), "head": (-30, 0, 0),
                                                   "root": (0, -0.3, 0.32)}), "snap")
    a.key(0.86, {"root": (0, -0.24, 0.22)}, "smooth")
    a.key(1.2, S)
    a.hit(0.27, 0.62)
    A.append(a)

    # Iron Rain: a leap, spinning in the air and firing all six chambers outwards, landing on a downward cut
    a = Anim("charge7", 1.7, S)
    a.chain = (0.012, 1.0)
    a.key(0.16, merge(LEGS_SQUAT, R_BACK, L_TUCK, {"root": (0, -0.3, 0), "spine": (30, 0, 0), "hips": (0, 0, 0),
                                                   "chest": (6, 0, 0), "head": (-22, 0, 0)}), "out")
    air = merge(I_TUCK, R_HIGH, {"spine": (-6, 0, 0), "chest": (-4, 0, 0), "head": (-4, 0, 0)})
    a.key(0.36, merge(air, aim_l(60, -40), {"root": (0, 1.4, 0.1), "hips": (0, 30, 0)}), "out")
    hits = [0.42 + 0.1 * i for i in range(6)]
    for i, h in enumerate(hits):  # the body turns a full circle while the gun arm points out and down
        y = 30 - 360 * (i + 1) / 6
        a.key(h, merge(air, aim_l(62, -42), {"root": (0, 1.5 - 0.02 * i, 0.12), "hips": (0, y, 0)}), "lin")
        a.hit(round(h, 3))
    a.key(1.0, merge(air, aim_l(50, -20), {"root": (0, 1.2, 0.18), "hips": (0, -330, 0)}), "smooth")
    slam = {"upperarm_R": (-56, 0, -10), "forearm_R": (-6, 0, 0), "weapon@aim": (-8, 76, 0)}
    a.key(1.16, merge(LEGS_SQUAT, slam, L_TUCK, {"hips": (0, -360 - 10, 0), "root": (0, -0.34, 0.3),
                                                 "spine": (40, 0, 0), "chest": (12, 0, 0), "head": (-22, 0, 0)}), "in")
    a.key(1.36, {"root": (0, -0.32, 0.28)}, "smooth")
    a.key(1.7, merge(S, {"hips": (0, -380, 0)}))
    a.hit(1.16)
    A.append(a)

    # --- musou: Deserter's Fury - cuts and shots driving forward, a great spinning cut to finish ---
    a = Anim("musou", 2.4, S)
    a.key(0.15, merge(LEGS_SQUAT, R_BACK, L_TUCK, {"root": (0, -0.24, 0), "spine": (26, 0, 0), "head": (-24, 0, 0)}),
          "out")
    seq = [("cut", 0.32, 1), ("shot", 0.48, 20), ("cut", 0.62, -1), ("cut", 0.78, 1), ("shot", 0.94, -10),
           ("cut", 1.1, -1), ("shot", 1.26, 30), ("cut", 1.42, 1), ("shot", 1.58, 0)]
    z = 0.0
    for kind, h, d in seq:
        z += 0.12
        if kind == "cut" and d > 0:
            a.key(h - 0.08, merge(I_WIDE, R_WIND, {"hips": (0, -40, 0), "chest": (0, -16, 0),
                                                   "root": (0, -0.14, z - 0.06)}), "out")
            a.key(h + 0.01, merge(I_WIDE, {"hips": (0, 24, 0), "chest": (0, 22, 0), **sweep_arm(128, lift=-74, bend=-8),
                                           "weapon@aim": (112, 8, 90), "root": (0, -0.16, z)}), "snap")
        elif kind == "cut":
            a.key(h - 0.08, merge(I_WIDE, {"hips": (0, 30, 0), "chest": (0, 26, 0),
                                           **sweep_arm(150, lift=-60, bend=-60), "weapon@aim": (130, -6, -90),
                                           "root": (0, -0.14, z - 0.06)}), "out")
            a.key(h + 0.01, merge(I_WIDE, {"hips": (0, -40, 0), "chest": (0, -28, 0),
                                           **sweep_arm(-28, lift=-80, bend=-4), "weapon@aim": (-108, 4, -90),
                                           "root": (0, -0.16, z)}), "snap")
        else:
            pose = merge(I_LUNGE, R_BACK, {"hips": (0, -20, 0), "spine": (14, -6, 0), "chest": (0, -10, 0),
                                           "head": (-12, 16, 0), "root": (0, -0.26, z)})
            shoot(a, h, 30 + d, -4, pose, k=1.1)
            a.hits.pop()  # counted below
        a.hit(h)
    a.key(1.74, merge(LEGS_SQUAT, L_TUCK, {"hips": (0, 60, 0), "upperarm_R": (-60, 80, -40), "forearm_R": (-100, 0, 0),
                                           "weapon@aim": (95, 8, -90), "root": (0, -0.28, z), "spine": (24, 0, 0),
                                           "head": (-20, 0, 0)}), "out")
    a.key(2.0, merge(I_WIDE, {"hips": (0, -330, 0), **sweep_arm(-10, lift=-86, bend=-4), "weapon@aim": (-95, 0, -90),
                              "spine": (6, 0, 0), "head": (-10, 0, 0), "root": (0, -0.14, z + 0.1)}), "lin")
    a.key(2.12, {"hips": (0, -360, 0), **sweep_arm(-30, lift=-70, bend=-10), "weapon@aim": (-125, 12, -90)}, "out")
    a.key(2.4, merge(S, {"hips": (0, -380, 0)}))
    a.hit(1.95)
    A.append(a)

    # --- movement, reactions --------------------------------------------------------------------
    a = Anim("dodge", 0.5, S)  # forward roll, the sabre along the forearm, the gun hand tucked
    tuck_arms = {"upperarm_R": (-40, 0, -10), "forearm_R": (-120, 0, 0), "weapon@aim": (-10, 150, 0),
                 "upperarm_L": (-40, 0, 10), "forearm_L": (-120, 0, 0)}
    curl = {"spine": (50, 0, 0), "chest": (30, 0, 0), "neck": (35, 0, 0), "head": (30, 0, 0)}
    a.key(0.07, merge(LEGS_SQUAT, tuck_arms, curl, {"root": (0, -0.3, 0.05), "hips": (25, 0, 0)}), "out")
    a.key(0.17, merge(I_TUCK, {"root": (0, -0.42, 0.2), "hips": (110, 0, 0)}), "lin")
    a.key(0.27, {"root": (0, -0.26, 0.32), "hips": (220, 0, 0)}, "lin")
    a.key(0.37, merge(LEGS_SQUAT, {"root": (0, -0.27, 0.36), "hips": (360, 0, 0), "spine": (34, 0, 0),
                                   "chest": (10, 0, 0), "neck": (0, 0, 0), "head": (-10, 0, 0)}), "out")
    a.key(0.5, merge(S, {"hips": (360, -20, 0)}))
    A.append(a)

    # guard: the sabre held level across the body, edge out, the gun hand back at the hip
    G = merge(S, I_WIDE, {"root": (0, -0.14, 0), "hips": (0, -12, 0), "spine": (12, -2, 0), "chest": (4, -4, 0),
                          "neck": (0, 6, 0), "head": (-12, 8, 0),
                          "upperarm_R": (-48, 30, -16), "forearm_R": (-84, 0, 0), "weapon@aim": (84, -8, -90),
                          "upperarm_L": (10, 0, 24), "forearm_L": (-50, 0, 0), "hand_L": (0, 0, 0)})
    a = Anim("guard", 0.6, G, loop=True)
    a.overlay(breathe_overlay(0.6, amt=1.2, bob=0.005))
    A.append(a)

    a = Anim("guard_hit", 0.35, G)  # the blow drives the blade back towards him, he skids back
    a.key(0.06, {"root": (0, -0.18, -0.15), "spine": (-2, 2, 0), "chest": (-8, -2, 0), "head": (-22, 8, 0),
                 "upperarm_R": (-40, 26, -22), "forearm_R": (-104, 0, 0), "weapon@aim": (80, -22, -90)}, "snap")
    a.key(0.16, {"root": (0, -0.16, -0.12), "spine": (8, -2, 0), "chest": (0, -4, 0)}, "out")
    a.key(0.35, G, "smooth")
    A.append(a)

    a = Anim("hit", 0.45, S)
    a.key(0.08, {"spine": (-18, 8, 0), "chest": (-12, 0, 6), "head": (-25, 0, 0), "root": (0, -0.1, -0.08),
                 "upperarm_L": (10, 0, 40), "upperarm_R": (10, 0, -40)}, "snap")
    a.key(0.2, {"spine": (-10, 6, 0), "chest": (-6, 0, 4), "head": (-12, 0, 0)}, "out")
    a.key(0.45, S)
    A.append(a)

    a = Anim("knockdown", 0.7, S)
    a.key(0.17, {"root": (0, -0.2, -0.24), "hips": (-30, 0, 0), "spine": (-10, 0, 0),
                 "upperarm_L": (-60, 0, 60), "upperarm_R": (-60, 0, -40), "thigh_L": (-40, 0, 10),
                 "thigh_R": (-20, 0, -10), "head": (20, 0, 0)}, "out")
    a.key(0.5, {"root": (0, -0.8, -0.62), "hips": (-88, 0, 0), "spine": (-5, 0, 0), "chest": (0, 0, 0),
                "neck": (0, 0, 0), "head": (15, 0, 0), "upperarm_L": (-20, 0, 70), "forearm_L": (-30, 0, 0),
                "hand_L": (0, 0, 0), "upperarm_R": (-20, 0, -60), "forearm_R": (-20, 0, 0),
                "weapon@aim": (-40, 70, 0), "thigh_L": (-10, 0, 15), "shin_L": (20, 0, 0),
                "thigh_R": (-30, 0, -10), "shin_R": (50, 0, 0), "foot_L": (0, 0, 0), "foot_R": (0, 0, 0)}, "in")
    a.key(0.7, {}, "smooth")
    A.append(a)

    a = Anim("getup", 0.9, S)
    A.append(a)

    a = Anim("death", 2.0, S)  # staggers, drops to his knees, falls forward on his face
    a.key(0.2, {"root": (0, -0.1, -0.12), "spine": (-22, 0, 0), "head": (-30, 0, 0),
                "upperarm_L": (-30, 0, 40), "upperarm_R": (-40, 0, -30)}, "out")
    a.key(0.45, {"root": (0, -0.14, -0.2), "spine": (-6, 10, 0), "chest": (-4, 0, 0), "head": (-10, 10, 0),
                 "upperarm_R": (0, 0, -20), "forearm_R": (-20, 0, 0), "weapon@aim": (-20, 60, 0)}, "smooth")
    a.key(0.8, {"root": (0, -0.5, -0.08), "hips": (14, 0, 0), "spine": (26, 0, 0), "head": (24, 0, 0),
                "thigh_L": (-80, 0, 10), "shin_L": (115, 0, 0), "foot_L": (-30, 0, 0), "thigh_R": (-72, 0, -10),
                "shin_R": (122, 0, 0), "foot_R": (-30, 0, 0), "upperarm_R": (10, 0, -20), "weapon@aim": (-30, 80, 0),
                "upperarm_L": (10, 0, 20), "forearm_L": (-10, 0, 0), "hand_L": (0, 0, 0)}, "in")
    a.key(1.1, {"root": (0, -0.52, -0.04), "spine": (20, 0, 0), "head": (34, 0, 0)}, "smooth")
    a.key(1.5, {"root": (0, -0.84, 0.48), "hips": (88, 0, 0), "spine": (0, 0, 0), "chest": (0, 0, 0),
                "neck": (0, 0, 0), "head": (-10, 40, 0), "thigh_L": (0, 0, 10), "shin_L": (10, 0, 0),
                "thigh_R": (0, 0, -5), "shin_R": (30, 0, 0), "upperarm_L": (-150, 0, 30),
                "upperarm_R": (-160, 0, -30), "forearm_L": (0, 0, 0), "forearm_R": (0, 0, 0),
                "weapon@aim": (-70, 85, 0), "foot_L": (40, 0, 0), "foot_R": (40, 0, 0)}, "in")
    a.key(2.0, {}, "smooth")
    A.append(a)

    # victory: a sabre salute (hilt to the chin, blade upright, swept down), then a twirl of the revolver
    a = Anim("victory", 2.2, S, loop=True)
    rest = merge(LEGS_NEUTRAL, {"root": (0, -0.01, 0), "hips": (0, -6, 0), "spine": (0, 0, 0), "chest": (-2, 0, 0),
                                "neck": (0, 4, 0), "head": (-4, 4, 0), "thigh_L": (-6, 0, 6), "thigh_R": (4, 0, -6),
                                "upperarm_R": (-14, 0, -10), "forearm_R": (-24, 0, 0), "weapon@aim": (10, 40, 0),
                                "upperarm_L": (-8, 0, 12), "forearm_L": (-30, 0, 0), "hand_L": (8, 0, 0),
                                "weapon_L": (0, 0, 0)})
    salute = merge(rest, {"upperarm_R": (-38, 40, -14), "forearm_R": (-128, 0, 0), "weapon@aim": (4, -88, 0),
                          "head": (-8, 0, 0), "chest": (-6, 0, 0)})
    down = merge(rest, {"upperarm_R": (-30, -20, -28), "forearm_R": (-6, 0, 0), "weapon@aim": (-40, 60, 0)})
    a.key(0.0, rest)
    a.key(0.35, salute, "smooth")
    a.key(0.8, salute, "smooth")
    a.key(1.0, down, "snap")
    spin = merge(down, {"upperarm_L": (-40, 10, 14), "forearm_L": (-70, 0, 0), "hand_L": (0, 0, 0)})
    a.key(1.15, merge(spin, {"weapon_L": (0, 0, 0)}), "smooth")
    a.key(1.6, merge(spin, {"weapon_L": (-720, 0, 0)}), "out")
    a.key(1.8, merge(down, {"weapon_L": (-720, 0, 0)}), "smooth")
    a.key(2.2, merge(rest, {"weapon_L": (-720, 0, 0)}), "smooth")
    a.overlay(breathe_overlay(2.2, amt=2.5))
    A.append(a)

    # sub-weapon throw: overhand with the left hand, the revolver put away for it (bone scaled down)
    a = Anim("throw", 0.9, S)
    a.key(0.12, merge({"upperarm_L": (8, -20, 12), "forearm_L": (-40, 0, 0), "hand_L": (0, 0, 0),
                       "head": (-10, 6, 0)}, show), "out")  # gun hand down to the holster
    a.key(0.13, hide, "lin")
    a.key(0.3, merge(I_WIDE, {"upperarm_L": (-150, 30, 40), "forearm_L": (-110, 0, 0), "hips": (0, 28, 0),
                              "spine": (-4, 16, 0), "chest": (-6, 8, 0), "neck": (0, -6, 0), "head": (-8, -14, 0),
                              "root": (0, -0.1, -0.04), "upperarm_R": (-22, 0, -20), "forearm_R": (-62, 0, 0),
                              "weapon@aim": (-10, 60, 0)}), "out")
    a.key(0.44, merge({"upperarm_L": (-118, -10, 14), "forearm_L": (-14, 0, 0), "hips": (0, -22, 0),
                       "spine": (18, -12, 0), "chest": (6, -8, 0), "neck": (0, 12, 0), "head": (-10, 16, 0),
                       "root": (0, -0.14, 0.08)}, {k: v for k, v in I_WIDE.items()}), "snap")
    a.key(0.56, {"upperarm_L": (-40, -20, 10), "forearm_L": (-20, 0, 0)}, "out")
    a.key(0.72, merge({"upperarm_L": (8, -20, 12), "forearm_L": (-40, 0, 0), "hand_L": (0, 0, 0)}, hide), "smooth")
    a.key(0.73, show, "lin")
    a.key(0.9, S)
    a.hit(0.44)
    A.append(a)
    fix_getup2(A, ("weapon_L", "scale:weapon_L"))
    for a in A:  # he is built at IS scale: the root offsets grow with him
        a.base["root"] = tuple(x * IS for x in a.base.get("root", (0, 0, 0)))
        a.keys = [(t, {k: (tuple(x * IS for x in v) if k == "root" else v) for k, v in p.items()}, e)
                  for t, p, e in a.keys]
    return A


# ---------------------------------------------------------------------------
# Directorate troops: the grenadier and the machine gunner
# ---------------------------------------------------------------------------

def trooper(b: Body, stripe="red_dark"):
    """The line soldier's uniform (as tools/gen_characters.py build_soldier, without the pack and the
    rifle): field tunic, belt, gas-masked head under the steel helmet."""
    b.torso("uniform", "uniform", "uniform_dark")
    b.limbs("uniform", "uniform", "black", "uniform_dark", "uniform_dark", "black", boot_top=0.42)
    tunic_skirt(b, "uniform")
    stand_collar(b, "uniform_dark")
    shoulder_boards(b, "uniform_dark", pip="steel")
    for sx in (1, -1):
        b.pocket(sx * 0.082, 1.37, 0.07, 0.075, "uniform", "uniform", "chest", inflate=0.0, button="steel")
    for y, j in ((1.13, "spine"), (1.22, "spine"), (1.31, "chest")):
        b.button(0, y, "steel", j, 0.007)
    b.band(1.0, 1.055, 0.012, "black", "spine")
    buckle(b, 1.028, "steel", "spine", 0.016)
    collar_tabs(b, "uniform_dark", pip="steel", stripe=stripe)
    b.applique([(-0.006, 1.07), (0.006, 1.07), (0.006, 1.47), (-0.006, 1.47)], "uniform_fold", "chest",
               inflate=0.0, thick=0.003)  # placket
    armband(b, "red", "white")
    b.neck_head("rubber", face=False, ears=False, segs=10, top=1.772, neck_r=1.12)
    gas_mask(b)
    soldier_helmet(b)
    chin_strap(b, 1.735, "black", r=0.128)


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
    trooper(b, stripe="yellow")
    # canvas bandolier of grenade pouches over the left shoulder, the carbine's sling over the right
    torso_strap(b, 0.118, 1.46, -0.13, 1.06, 0.056, "army", inflate=0.02, thick=0.007, n=5)
    for i, t in enumerate((0.3, 0.52, 0.74)):
        x, y = 0.118 + (-0.13 - 0.118) * t, 1.46 + (1.06 - 1.46) * t
        p, R = b.on(x, y, 1, 0.03)
        j = "chest" if y > 1.22 else "spine"
        Rl = R @ rot_z(-0.55)
        b.rbox(p + R[:, 2] * 0.018, (0.07, 0.08, 0.042), "army", j, bevel=0.012, rot=Rl)
        b.rbox(p + R[:, 2] * 0.03 + Rl @ v3(0, 0.026, 0.004), (0.074, 0.036, 0.034), "army_fold", j, bevel=0.008,
               rot=Rl)  # flap
        b.ball(p + R[:, 2] * 0.047 + Rl @ v3(0, 0.014, 0), (0.007, 0.007, 0.004), "steel", j, "metal", rings=2, segs=6)
    torso_strap(b, -0.112, 1.46, 0.13, 1.06, 0.028, "leather", inflate=0.012, thick=0.005, n=4)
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
    trooper(b)
    # a belt of machine-gun rounds over the left shoulder, a gunner's tool pouch, leather knee pads
    bandolier(b, 0.118, 1.46, -0.13, 1.05, color="army", loops="brass_shell", tips="bronze", n=14, width=0.05,
              t0=0.06, t1=0.94)
    y_straps(b, "black", back=True)
    pouch(b, -0.11, 1.0, "leather", "spine", 0.016, w=0.08, h=0.07, d=0.04)
    holster(b, 0.15, "black", "spine")
    mask_case(b, (-0.17, 0.89, -0.1), "hips", "army", r=0.04, h=0.19)
    canteen(b, (0.165, 0.9, -0.085), "hips", cover="army")
    for s in ("L", "R"):
        c, d, x, z, rx, rz = b.limb_sec(s, "shin", 0.03)
        b.ball(c + z * (rz + 0.012), (0.06, 0.072, 0.034), "leather", "shin_" + s, rings=4, segs=10)
        b.limb_band(s, "shin", 0.12, 0.16, "black", gap=0.003, lip=0.002)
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
    """The line soldier's set with the spade (saber style) and the overhand grenade throw with the left
    hand: drawn from the bag, a long wind-up to telegraph it, released at 1.0 s."""
    A = soldier_anims("saber")
    hide, show = {"scale:grenade": (HIDE, 0, 0)}, {"scale:grenade": (1, 0, 0)}
    for a in A:
        a.base.update(hide)
    S = merge(soldier_stance("saber"), hide)
    legs = {"thigh_R": (-22, -4, -6), "shin_R": (24, 0, 0), "foot_R": (-4, 0, 0),
            "thigh_L": (14, 8, 8), "shin_L": (18, 0, 0), "foot_L": (-26, 6, 0)}
    a = Anim("throw", 1.4, S)
    a.key(0.2, {"upperarm_L": (16, -6, 26), "forearm_L": (-36, 0, 0), "hips": (0, 12, 0), "spine": (12, 6, 0),
                "head": (14, 22, 0), "root": (0, -0.06, 0)}, "out")  # hand into the grenade bag
    a.key(0.24, show, "lin")
    a.key(0.46, merge(legs, {"upperarm_L": (-50, -30, 16), "forearm_L": (-118, 0, 0), "hips": (0, 6, 0),
                             "spine": (4, 0, 0), "head": (0, 0, 0), "upperarm_R": (-50, 30, -14),
                             "forearm_R": (-90, 0, 0), "root": (0, -0.04, 0)}), "smooth")  # pulls the cord
    windup = merge(legs, {"upperarm_L": (-150, 30, 40), "forearm_L": (-112, 0, 0), "hips": (0, 36, 0),
                          "spine": (-8, 12, 0), "chest": (-8, 10, 0), "neck": (0, -10, 0), "head": (-6, -28, 0),
                          "upperarm_R": (-72, -24, -10), "forearm_R": (-24, 0, 0), "weapon@aim": (10, 20, 0),
                          "root": (0, -0.08, -0.08), "thigh_L": (8, 8, 8), "shin_L": (26, 0, 0)})
    a.key(0.78, windup, "out")
    a.key(0.9, merge(windup, {"upperarm_L": (-156, 34, 42), "hips": (0, 40, 0), "spine": (-12, 12, 0),
                              "root": (0, -0.09, -0.1)}), "smooth")
    a.key(1.0, merge(legs, {"upperarm_L": (-116, -12, 14), "forearm_L": (-12, 0, 0), "hips": (0, -26, 0),
                            "spine": (18, -12, 0), "chest": (6, -8, 0), "neck": (0, 10, 0), "head": (-10, 20, 0),
                            "upperarm_R": (10, 0, -22), "forearm_R": (-40, 0, 0), "weapon@aim": (8, -40, 0),
                            "thigh_R": (-36, -4, -6), "shin_R": (34, 0, 0), "thigh_L": (24, 8, 8),
                            "shin_L": (12, 0, 0), "root": (0, -0.12, 0.12)}), "snap")
    a.key(1.005, hide, "lin")
    a.key(1.14, {"upperarm_L": (-54, -24, 10), "forearm_L": (-22, 0, 0), "hips": (0, -18, 0), "spine": (14, -8, 0),
                 "root": (0, -0.1, 0.1)}, "out")
    a.key(1.4, S, "smooth")
    a.hit(1.0)
    A.append(a)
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
    wb = periodic(2.0, 1)
    a.overlay(lambda bone, t: (1.2 * math.sin(wb * t), 0, 0) if bone == "chest" else
              ((-1.0 * math.sin(wb * t), 0, 0) if bone in ("upperarm_L", "upperarm_R") else
               ((0, 3 * math.sin(wb * t * 0.5 + 0.4), 0) if bone == "head" else None)))
    A.append(a)
    a = Anim("gun_fire", 0.4, G, loop=True)
    a.chain = None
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
