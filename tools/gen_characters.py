"""Characters of "Red Banner": geometry, skeletons and animations.

Conventions (glTF space): characters face +Z, +X is the character's LEFT,
Y is up. Euler angles are degrees, R = Ry @ Rx @ Rz.
  * limbs: X < 0 swings an arm/leg forward, knee bend = shin X > 0,
    elbow bend = forearm X < 0; right arm sideways = Z < 0, left = Z > 0.
  * Y > 0 turns towards the character's left.
  * "weapon@aim" = (yaw, pitch, roll) of the weapon in hips space:
    yaw > 0 left, pitch < 0 up, roll spins the blade around the shaft.
  * "ikL" = (weight, distance along the weapon, -) puts the left hand on the
    weapon shaft with two-bone IK.
"""
import math

import numpy as np

from glb import Anim, Geo, Skeleton, v3

# ---------------------------------------------------------------------------
# Skeleton
# ---------------------------------------------------------------------------

JOINTS = [
    ("hips", None, (0, 0.95, 0)),
    ("spine", "hips", (0, 1.10, 0)),
    ("chest", "spine", (0, 1.27, 0)),
    ("neck", "chest", (0, 1.49, 0)),
    ("head", "neck", (0, 1.57, 0)),
    ("upperarm_L", "chest", (0.21, 1.44, 0)),
    ("forearm_L", "upperarm_L", (0.235, 1.17, 0)),
    ("hand_L", "forearm_L", (0.245, 0.93, 0)),
    ("upperarm_R", "chest", (-0.21, 1.44, 0)),
    ("forearm_R", "upperarm_R", (-0.235, 1.17, 0)),
    ("hand_R", "forearm_R", (-0.245, 0.93, 0)),
    ("weapon", "hand_R", (-0.245, 0.87, 0.0)),
    ("thigh_L", "hips", (0.10, 0.91, 0)),
    ("shin_L", "thigh_L", (0.10, 0.51, 0)),
    ("foot_L", "shin_L", (0.10, 0.10, 0)),
    ("thigh_R", "hips", (-0.10, 0.91, 0)),
    ("shin_R", "thigh_R", (-0.10, 0.51, 0)),
    ("foot_R", "shin_R", (-0.10, 0.10, 0)),
]


def make_skeleton(scale=1.0, extra=()):
    sk = Skeleton()
    for name, parent, pos in list(JOINTS) + list(extra):
        sk.add(name, parent, v3(pos) * scale)
    return sk


class Body:
    """Helper that places geometry relative to (scaled) joint positions."""

    def __init__(self, sk: Skeleton, scale=1.0):
        self.sk = sk
        self.s = scale
        self.g = Geo()

    def J(self, name):
        return self.sk.idx(name)

    def P(self, name):
        return self.sk.gpos[name]

    def sc(self, p):
        return v3(p) * self.s

    # convenience wrappers taking unscaled coordinates
    def box(self, c, size, color, joint, mat="cloth", **kw):
        self.g.box(self.sc(c), [x * self.s for x in size], color, self.J(joint), mat, **kw)

    def tube(self, a, b, r0, r1, color, joint, mat="cloth", **kw):
        self.g.tube(self.sc(a), self.sc(b), r0 * self.s, r1 * self.s, color, self.J(joint), mat, **kw)

    def sphere(self, c, radii, color, joint, mat="cloth", **kw):
        r = radii if hasattr(radii, "__len__") else (radii,) * 3
        self.g.sphere(self.sc(c), [x * self.s for x in r], color, self.J(joint), mat, **kw)

    def cone(self, a, b, r, color, joint, mat="cloth", **kw):
        self.g.cone(self.sc(a), self.sc(b), r * self.s, color, self.J(joint), mat, **kw)

    def blade(self, a, b, w, t, color, joint, mat="metal", **kw):
        if "tip_len" in kw:
            kw["tip_len"] *= self.s
        self.g.blade(self.sc(a), self.sc(b), w * self.s, t * self.s, color, self.J(joint), mat, **kw)

    # -- body parts ------------------------------------------------------------
    def limbs(self, sleeve, forearm, glove, pants, shin, boots, arm_r=1.0, leg_r=1.0,
              boot_top=0.34):
        for s, sx in (("L", 1), ("R", -1)):
            ua, fa, hd = (self.P(f"upperarm_{s}") / self.s, self.P(f"forearm_{s}") / self.s,
                          self.P(f"hand_{s}") / self.s)
            self.tube(ua + v3(0, 0.03, 0), fa, 0.068 * arm_r, 0.056 * arm_r, sleeve, f"upperarm_{s}", sides=7)
            self.tube(fa + v3(0, 0.02, 0), hd, 0.056 * arm_r, 0.045 * arm_r, forearm, f"forearm_{s}", sides=7)
            self.box(hd + v3(0, -0.055, 0.005), (0.07, 0.11, 0.085), glove, f"hand_{s}")
            self.box(hd + v3(-0.03 * sx, -0.035, 0.035), (0.03, 0.05, 0.035), glove, f"hand_{s}")  # thumb
            th, sh, ft = (self.P(f"thigh_{s}") / self.s, self.P(f"shin_{s}") / self.s,
                          self.P(f"foot_{s}") / self.s)
            self.tube(th + v3(0, 0.05, 0), sh, 0.092 * leg_r, 0.068 * leg_r, pants, f"thigh_{s}", sides=7)
            self.sphere(sh, 0.066 * leg_r, pants, f"shin_{s}", rings=3, segs=7)
            self.tube(sh, ft + v3(0, 0.02, 0), 0.066 * leg_r, 0.05 * leg_r, shin, f"shin_{s}", sides=7)
            self.tube(v3(ft[0], boot_top, 0), ft + v3(0, 0.01, 0), 0.064 * leg_r, 0.058 * leg_r, boots,
                      f"shin_{s}", sides=7)
            self.box(v3(ft[0], 0.05, 0.045), (0.115, 0.10, 0.27), boots, f"foot_{s}", taper=(0.95, 0.9))
            self.box(v3(ft[0], 0.012, 0.045), (0.12, 0.024, 0.28), "black", f"foot_{s}")

    def torso(self, chest_col, belly_col, pelvis_col, width=1.0, depth=1.0, bust=False,
              chest_colors=None):
        w, d = width, depth
        self.box((0, 0.93, 0), (0.33 * w, 0.2, 0.21 * d), pelvis_col, "hips")
        self.box((0, 1.15, 0.0), (0.30 * w, 0.26, 0.195 * d), belly_col, "spine", taper=(1.08, 1.05))
        self.box((0, 1.375, 0.0), (0.37 * w, 0.24, 0.225 * d), chest_col, "chest", taper=(1.12, 0.92),
                 colors=chest_colors)
        for sx in (1, -1):  # shoulders
            self.sphere((0.2 * sx * w, 1.45, 0), (0.08 * w, 0.07, 0.08), chest_col, "chest", rings=3, segs=7)
        if bust:
            for sx in (1, -1):
                self.sphere((0.068 * sx, 1.36, 0.095 * d), (0.068, 0.06, 0.05), chest_col, "chest", rings=3, segs=7)

    def neck_head(self, skin, eyes="black", face=True, jaw=1.0):
        self.tube((0, 1.46, 0), (0, 1.62, 0.0), 0.052, 0.048, skin, "neck", sides=7)
        self.sphere((0, 1.69, 0.005), (0.098, 0.122, 0.108), skin, "head", rings=5, segs=9)
        self.box((0, 1.615, 0.03), (0.13 * jaw, 0.06, 0.13), skin, "head", taper=(0.85, 1.0))
        if face:
            for sx in (1, -1):
                self.box((0.038 * sx, 1.695, 0.096), (0.03, 0.016, 0.012), eyes, "head")
                self.box((0.038 * sx, 1.718, 0.097), (0.038, 0.008, 0.01), "hair", "head")  # brows
                self.sphere((0.1 * sx, 1.685, 0.0), (0.014, 0.03, 0.022), skin, "head", rings=2, segs=5)  # ears
            self.box((0, 1.668, 0.108), (0.022, 0.045, 0.028), skin, "head", taper=(0.6, 0.6))
            self.box((0, 1.632, 0.097), (0.04, 0.008, 0.01), "skin_dark", "head")


# ---------------------------------------------------------------------------
# Weapons (all bound to the "weapon" joint; rest pose points along +Z)
# ---------------------------------------------------------------------------

def weapon_origin(b: Body):
    return b.P("weapon") / b.s


def glaive(b: Body):
    o = weapon_origin(b)
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    b.tube(W(-0.78), W(1.28), 0.022, 0.022, "wood_dark", "weapon", sides=6)
    for z in (-0.2, 0.25, 0.7):  # grip wraps
        b.tube(W(z - 0.06), W(z + 0.06), 0.026, 0.026, "leather", "weapon", sides=6)
    b.tube(W(-0.86), W(-0.76), 0.03, 0.026, "steel_dark", "weapon", mat="metal", sides=6)
    b.box(W(1.27), (0.05, 0.14, 0.06), "gold", "weapon", mat="metal")  # guard
    b.tube(W(1.2), W(1.3), 0.032, 0.03, "steel_dark", "weapon", mat="metal", sides=6)
    # broad glaive blade, slightly curved back edge
    b.blade(W(1.3, 0, 0.02), W(1.95, 0, 0.06), 0.13, 0.022, "steel", "weapon", width_dir=(0, 1, 0), tip_len=0.22)
    b.blade(W(1.33, 0, -0.06), W(1.55, 0, -0.13), 0.05, 0.018, "steel_dark", "weapon", width_dir=(0, 0, 1),
            tip_len=0.08)  # back spike
    # red cloth tied under the blade
    b.box(W(1.12, 0, -0.10), (0.03, 0.22, 0.05), "red", "weapon", rot=None)
    b.box(W(1.06, 0, -0.2), (0.025, 0.2, 0.045), "red_dark", "weapon")


def rifle(b: Body, cloth=None):
    o = weapon_origin(b)
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    b.box(W(-0.30, 0, -0.03), (0.045, 0.11, 0.32), "wood", "weapon", taper=(1.0, 1.0))  # stock
    b.box(W(0.05, 0, 0.0), (0.05, 0.07, 0.42), "wood", "weapon")
    b.box(W(0.08, 0, 0.035), (0.03, 0.04, 0.2), "gunmetal", "weapon", mat="metal")  # receiver
    b.tube(W(0.0, 0, 0.035), W(0.75, 0, 0.035), 0.013, 0.013, "gunmetal", "weapon", mat="metal", sides=5)
    b.box(W(-0.04, 0, -0.06), (0.02, 0.05, 0.04), "gunmetal", "weapon", mat="metal")  # trigger guard
    b.blade(W(0.70, 0, 0.0), W(1.02, 0, 0.0), 0.028, 0.01, "steel", "weapon", width_dir=(0, 1, 0), tip_len=0.08)
    if cloth:
        b.box(W(0.55, 0, -0.05), (0.06, 0.14, 0.04), cloth, "weapon")


def saber(b: Body):
    o = weapon_origin(b)
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    b.tube(W(-0.12), W(0.08), 0.02, 0.02, "black", "weapon", sides=6)
    b.box(W(0.09), (0.09, 0.03, 0.03), "gold", "weapon", mat="metal")
    b.blade(W(0.1), W(0.95, 0, 0.04), 0.04, 0.01, "steel", "weapon", width_dir=(0, 1, 0), tip_len=0.12)


def gear_mace(b: Body):
    o = weapon_origin(b)
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    b.tube(W(-0.55), W(1.05), 0.03, 0.03, "black", "weapon", sides=6)
    b.tube(W(-0.62), W(-0.52), 0.045, 0.04, "gold", "weapon", mat="metal", sides=6)
    b.tube(W(0.95), W(1.4), 0.17, 0.17, "gunmetal", "weapon", mat="metal", sides=10)  # gear head
    b.tube(W(0.98), W(1.37), 0.19, 0.19, "steel_dark", "weapon", mat="metal", sides=10, caps=False)
    for i in range(10):
        a = 2 * math.pi * (i + 0.5) / 10
        d = v3(math.cos(a), math.sin(a), 0)
        b.box(W(1.175) + d * 0.21, (0.07, 0.07, 0.4), "steel_dark", "weapon", mat="metal")
    b.cone(W(1.4), W(1.62), 0.08, "steel", "weapon", mat="metal")
    b.tube(W(1.12, 0, 0), W(1.23, 0, 0), 0.172, 0.172, "red", "weapon", sides=10)  # red band


# ---------------------------------------------------------------------------
# Character models
# ---------------------------------------------------------------------------

def build_hero():
    sk = make_skeleton(extra=[("scarf_1", "chest", (0.05, 1.47, -0.13)),
                              ("scarf_2", "scarf_1", (0.06, 1.18, -0.17))])
    b = Body(sk)
    b.limbs("olive", "olive", "leather", "brown", "brown", "black", arm_r=0.92, leg_r=0.95, boot_top=0.36)
    b.torso("olive", "olive", "brown", width=0.94, bust=True)
    # jacket details
    b.box((0, 1.0, 0.0), (0.33, 0.1, 0.215), "olive_dark", "hips")  # jacket hem
    b.box((0, 1.03, 0.0), (0.31, 0.05, 0.205), "leather", "spine")  # belt
    b.box((0, 1.03, 0.104), (0.05, 0.04, 0.01), "gold", "spine", mat="metal")
    for sx in (1, -1):
        b.box((0.11 * sx, 0.98, 0.07), (0.07, 0.08, 0.06), "leather", "hips")  # pouches
        b.box((0.07 * sx, 1.36, 0.115), (0.07, 0.07, 0.01), "olive_dark", "chest")  # pockets
    b.box((0, 1.27, 0.103), (0.015, 0.36, 0.01), "olive_dark", "chest")  # zip
    b.tube((0.215, 1.33, 0), (0.22, 1.27, 0), 0.075, 0.072, "red", "upperarm_L", sides=7)  # armband
    # scarf
    b.tube((0, 1.45, 0), (0, 1.53, 0.0), 0.09, 0.075, "red", "neck", sides=8)
    b.box((0.05, 1.33, -0.15), (0.11, 0.28, 0.025), "red", "scarf_1")
    b.box((0.06, 1.06, -0.18), (0.1, 0.25, 0.022), "red_dark", "scarf_2", taper=(0.8, 1.0))
    # head & hair
    b.neck_head("skin", jaw=0.92)
    b.sphere((0, 1.715, -0.022), (0.108, 0.118, 0.118), "hair_red", "head", rings=5, segs=9)
    b.box((0.0, 1.775, 0.07), (0.17, 0.05, 0.06), "hair_red", "head", taper=(0.9, 0.7))  # bangs
    b.box((0.085, 1.70, 0.04), (0.03, 0.12, 0.09), "hair_red", "head")
    b.box((-0.085, 1.70, 0.04), (0.03, 0.12, 0.09), "hair_red", "head")
    b.tube((0, 1.73, -0.11), (0, 1.47, -0.2), 0.045, 0.02, "hair_red", "head", sides=6)  # ponytail
    b.tube((0, 1.81, -0.02), (0, 1.82, 0.0), 0.11, 0.1, "red", "head", sides=9, caps=True)  # bandana band
    glaive(b)
    return sk, b.g


def build_soldier():
    sk = make_skeleton()
    b = Body(sk)
    b.limbs("uniform", "uniform", "black", "uniform_dark", "uniform_dark", "black", boot_top=0.42)
    b.torso("uniform", "uniform", "uniform_dark")
    for s, sx in (("L", 1), ("R", -1)):  # tunic skirt
        b.box((0.1 * sx, 0.83, 0.0), (0.17, 0.2, 0.23), "uniform", f"thigh_{s}", taper=(1.05, 1.0))
    b.box((0, 1.03, 0), (0.32, 0.06, 0.215), "black", "spine")  # belt
    b.box((0, 1.03, 0.108), (0.06, 0.045, 0.01), "steel", "spine", mat="metal")
    for sx in (1, -1):
        b.box((0.12 * sx, 1.02, 0.09), (0.07, 0.07, 0.05), "black", "spine")  # ammo pouches
    b.box((0, 1.32, 0.0), (0.05, 0.45, 0.235), "black", "chest", rot=np.array(
        [[math.cos(0.6), -math.sin(0.6), 0], [math.sin(0.6), math.cos(0.6), 0], [0, 0, 1]]))  # strap
    b.box((0, 1.3, -0.16), (0.25, 0.27, 0.1), "army", "chest")  # backpack
    b.tube((0.215, 1.33, 0), (0.22, 1.25, 0), 0.074, 0.07, "red", "upperarm_L", sides=7)  # armband
    b.tube((0.215, 1.305, 0), (0.22, 1.275, 0), 0.077, 0.077, "white", "upperarm_L", sides=7)
    # gas-masked head with helmet
    b.neck_head("rubber", face=False)
    b.sphere((0, 1.665, 0.052), (0.092, 0.098, 0.08), "rubber", "head", rings=4, segs=8)
    for sx in (1, -1):
        b.tube((0.042 * sx, 1.70, 0.09), (0.046 * sx, 1.70, 0.135), 0.033, 0.033, "steel_dark", "head",
               mat="metal", sides=8)
        b.tube((0.046 * sx, 1.70, 0.134), (0.046 * sx, 1.70, 0.142), 0.025, 0.025, "glow_red", "head",
               mat="glow", sides=8)
    b.tube((0, 1.615, 0.11), (0, 1.585, 0.2), 0.042, 0.045, "filter", "head", sides=8)
    b.tube((0, 1.583, 0.199), (0, 1.578, 0.206), 0.03, 0.03, "black", "head", sides=8)
    b.sphere((0, 1.735, -0.005), (0.132, 0.11, 0.142), "steel_dark", "head", mat="metal", rings=4, segs=10)
    b.tube((0, 1.69, -0.01), (0, 1.705, -0.01), 0.165, 0.15, "steel_dark", "head", mat="metal", sides=10)
    b.box((0, 1.77, 0.12), (0.06, 0.04, 0.02), "white", "head")  # helmet insignia
    rifle(b)
    return sk, b.g


def build_shield_trooper():
    sk = make_skeleton()
    b = Body(sk)
    b.limbs("uniform_dark", "uniform_dark", "black", "black", "black", "black", arm_r=1.08, leg_r=1.08,
            boot_top=0.42)
    b.torso("charcoal", "charcoal", "black", width=1.08, depth=1.1)
    b.box((0, 1.37, 0.03), (0.38, 0.26, 0.2), "steel_dark", "chest", mat="metal", taper=(1.1, 1.0))  # armor
    for sx in (1, -1):
        b.sphere((0.22 * sx, 1.47, 0), (0.1, 0.08, 0.1), "steel_dark", "chest", mat="metal", rings=3, segs=7)
        b.box((0.1 * sx, 0.83, 0.0), (0.17, 0.2, 0.23), "charcoal", f"thigh_{'L' if sx > 0 else 'R'}")
    b.tube((0.215, 1.33, 0), (0.22, 1.25, 0), 0.08, 0.076, "red", "upperarm_L", sides=7)
    b.neck_head("rubber", face=False)
    b.sphere((0, 1.72, 0.0), (0.135, 0.14, 0.14), "gunmetal", "head", mat="metal", rings=4, segs=10)
    b.box((0, 1.69, 0.115), (0.17, 0.05, 0.04), "glow_red", "head", mat="glow")  # visor slit
    b.box((0, 1.63, 0.12), (0.15, 0.06, 0.03), "gunmetal", "head", mat="metal")
    # riot shield strapped to the left forearm (faces +Z in the rest pose)
    fa = (b.P("forearm_L") + b.P("hand_L")) / 2
    sc = fa + v3(0.0, 0.0, 0.1)
    b.box(sc, (0.56, 0.95, 0.045), "steel_dark", "forearm_L", mat="metal")
    b.box(sc + v3(0, 0, 0.026), (0.48, 0.86, 0.012), "gunmetal", "forearm_L", mat="metal")
    b.box(sc + v3(0, 0.18, 0.034), (0.2, 0.2, 0.01), "white", "forearm_L")
    b.box(sc + v3(0, 0.18, 0.04), (0.13, 0.13, 0.01), "red", "forearm_L")
    b.box(sc + v3(0, -0.22, 0.034), (0.4, 0.05, 0.01), "yellow", "forearm_L")
    # baton
    o = weapon_origin(b)
    b.tube(o + v3(0, 0, -0.12), o + v3(0, 0, 0.62), 0.024, 0.02, "black", "weapon", sides=6)
    b.box(o + v3(0, 0, 0.05), (0.05, 0.05, 0.03), "steel", "weapon", mat="metal")
    return sk, b.g


def build_officer():
    sk = make_skeleton()
    b = Body(sk)
    b.limbs("black", "black", "black", "black", "black", "black", boot_top=0.45)
    b.torso("black", "black", "black", chest_colors=None)
    for s, sx in (("L", 1), ("R", -1)):  # long coat panels
        b.box((0.105 * sx, 0.68, 0.0), (0.19, 0.52, 0.26), "black", f"thigh_{s}", taper=(0.95, 0.95))
        b.box((0.105 * sx, 0.44, 0.0), (0.2, 0.04, 0.27), "red_dark", f"thigh_{s}")
    b.box((0, 1.03, 0), (0.32, 0.06, 0.215), "charcoal", "spine")
    b.box((0, 1.03, 0.108), (0.06, 0.045, 0.01), "gold", "spine", mat="metal")
    for i in range(4):
        b.box((0.0, 1.12 + i * 0.09, 0.105), (0.02, 0.02, 0.01), "gold", "spine" if i < 2 else "chest", mat="metal")
    b.box((0, 1.3, 0.0), (0.06, 0.5, 0.24), "red", "chest", rot=np.array(
        [[math.cos(-0.65), -math.sin(-0.65), 0], [math.sin(-0.65), math.cos(-0.65), 0], [0, 0, 1]]))  # sash
    for sx in (1, -1):
        b.box((0.2 * sx, 1.505, 0), (0.12, 0.025, 0.11), "steel", "chest", mat="metal")  # epaulettes
    b.box((0.08, 1.41, 0.11), (0.06, 0.04, 0.01), "red", "chest")  # medal ribbons
    b.box((0.08, 1.375, 0.112), (0.025, 0.025, 0.01), "gold", "chest", mat="metal")
    b.tube((0.215, 1.33, 0), (0.22, 1.25, 0), 0.074, 0.07, "red", "upperarm_L", sides=7)
    b.neck_head("skin_pale", jaw=1.05)
    b.box((0, 1.648, 0.104), (0.07, 0.018, 0.014), "hair_grey", "head")  # moustache
    b.box((-0.038, 1.695, 0.106), (0.034, 0.034, 0.004), "glow_white", "head", mat="glow")  # monocle
    # peaked cap
    b.tube((0, 1.76, 0), (0, 1.86, 0.02), 0.108, 0.135, "black", "head", sides=10)
    b.tube((0, 1.765, 0), (0, 1.8, 0.005), 0.111, 0.118, "red", "head", sides=10, caps=False)
    b.box((0, 1.765, 0.12), (0.17, 0.018, 0.1), "black", "head", mat="metal", taper=(0.8, 0.6))
    b.box((0, 1.83, 0.14), (0.05, 0.04, 0.012), "steel", "head", mat="metal")
    saber(b)
    return sk, b.g


def build_general():
    S = 1.32
    sk = make_skeleton(scale=S)
    b = Body(sk, scale=S)
    b.limbs("uniform_dark", "uniform_dark", "black", "uniform_dark", "uniform_dark", "black", arm_r=1.35,
            leg_r=1.3, boot_top=0.45)
    b.torso("uniform_dark", "uniform_dark", "uniform_dark", width=1.25, depth=1.3)
    b.box((0, 1.13, 0.04), (0.38, 0.22, 0.2), "uniform_dark", "spine")  # belly
    for s, sx in (("L", 1), ("R", -1)):  # greatcoat
        b.box((0.12 * sx, 0.62, 0.0), (0.24, 0.62, 0.32), "uniform_dark", f"thigh_{s}", taper=(0.9, 0.95))
        b.box((0.12 * sx, 0.33, 0.0), (0.25, 0.05, 0.33), "red_dark", f"thigh_{s}")
    b.box((0, 1.38, 0.115), (0.16, 0.24, 0.03), "red_dark", "chest", taper=(1.6, 1.0))  # lapels
    b.box((0, 1.03, 0), (0.4, 0.07, 0.28), "black", "spine")
    b.box((0, 1.03, 0.14), (0.09, 0.06, 0.01), "gold", "spine", mat="metal")
    for i in range(3):
        for j in range(2):
            b.box((-0.1 + j * 0.035 - 0.02, 1.38 - i * 0.05, 0.135), (0.025, 0.035, 0.012),
                  ["red", "gold", "white"][(i + j) % 3], "chest", mat="metal" if (i + j) % 3 == 1 else "cloth")
    for sx in (1, -1):  # gold epaulettes with fringe
        b.box((0.26 * sx, 1.5, 0), (0.2, 0.05, 0.18), "gold", "chest", mat="metal")
        for k in range(5):
            b.box((0.26 * sx + 0.09 * sx, 1.46, -0.07 + k * 0.035), (0.015, 0.08, 0.015), "gold_dark", "chest")
    b.box((0, 1.15, -0.17), (0.5, 0.75, 0.04), "red_dark", "chest", taper=(0.75, 1.0))  # cape
    b.box((0, 1.15, -0.155), (0.48, 0.73, 0.02), "black", "chest", taper=(0.75, 1.0))
    b.neck_head("skin_pale", jaw=1.2)
    b.box((0, 1.64, 0.1), (0.1, 0.025, 0.02), "hair_grey", "head")
    b.box((0, 1.62, 0.09), (0.08, 0.06, 0.03), "hair_grey", "head")  # beard
    b.tube((0, 1.76, 0), (0, 1.88, 0.025), 0.112, 0.145, "uniform_dark", "head", sides=10)
    b.tube((0, 1.765, 0), (0, 1.81, 0.005), 0.115, 0.122, "gold", "head", mat="metal", sides=10, caps=False)
    b.box((0, 1.77, 0.125), (0.18, 0.02, 0.1), "black", "head", mat="metal", taper=(0.8, 0.6))
    b.box((0, 1.845, 0.15), (0.07, 0.06, 0.015), "gold", "head", mat="metal")
    gear_mace(b)
    return sk, b.g


def build_rebel(variant=0):
    sk = make_skeleton()
    b = Body(sk)
    if variant == 0:
        b.limbs("cream", "skin_dark", "skin_dark", "denim", "denim", "brown_dark", boot_top=0.3)
        b.torso("brown", "cream", "denim")
        b.box((0, 1.3, 0.0), (0.33, 0.33, 0.235), "brown", "chest", taper=(1.1, 0.95))  # vest
        b.neck_head("skin_dark")
        b.sphere((0, 1.77, 0.0), (0.115, 0.05, 0.12), "charcoal", "head", rings=3, segs=9)  # flat cap
        b.box((0, 1.755, 0.11), (0.15, 0.015, 0.09), "charcoal", "head")
        b.tube((0, 1.45, 0), (0, 1.53, 0.0), 0.085, 0.072, "red", "neck", sides=8)
        rifle(b, cloth="red")
    else:
        b.limbs("khaki", "khaki", "leather", "olive_dark", "olive_dark", "black", boot_top=0.36)
        b.torso("khaki", "khaki", "olive_dark")
        b.box((0, 1.32, 0.0), (0.05, 0.45, 0.235), "leather", "chest", rot=np.array(
            [[math.cos(0.6), -math.sin(0.6), 0], [math.sin(0.6), math.cos(0.6), 0], [0, 0, 1]]))
        b.neck_head("skin")
        b.sphere((0, 1.73, -0.01), (0.112, 0.1, 0.12), "hair", "head", rings=4, segs=9)
        b.box((0, 1.78, 0.0), (0.21, 0.04, 0.23), "red", "head", taper=(0.9, 0.9))  # beret-ish band
        b.sphere((0.02, 1.82, -0.01), (0.12, 0.04, 0.12), "red", "head", rings=3, segs=9)
        b.box((0, 1.635, 0.1), (0.1, 0.05, 0.02), "red", "head")  # face scarf
        rifle(b, cloth="red_dark")
    b.tube((0.215, 1.33, 0), (0.22, 1.25, 0), 0.074, 0.07, "red", "upperarm_L", sides=7)
    b.box((0, 1.03, 0), (0.31, 0.05, 0.205), "leather", "spine")
    return sk, b.g


# ---------------------------------------------------------------------------
# Animation helpers
# ---------------------------------------------------------------------------

def periodic(length, cycles):
    return 2 * math.pi * cycles / length


def run_overlay(length, amp=42, knee=75, bob=0.045, arm=0, twist=7, lean=0, legs=True, arms_free=False):
    w = periodic(length, 1)

    def f(bone, t):
        ph = w * t
        if legs:
            if bone == "thigh_L":
                return (-amp * math.sin(ph), 0, 0)
            if bone == "thigh_R":
                return (amp * math.sin(ph), 0, 0)
            if bone == "shin_L":
                return (8 + knee * max(0.0, math.cos(ph)) ** 1.5, 0, 0)
            if bone == "shin_R":
                return (8 + knee * max(0.0, -math.cos(ph)) ** 1.5, 0, 0)
            if bone == "foot_L":
                return (-0.3 * knee * max(0.0, math.cos(ph)) + 0.2 * amp * math.sin(ph), 0, 0)
            if bone == "foot_R":
                return (-0.3 * knee * max(0.0, -math.cos(ph)) - 0.2 * amp * math.sin(ph), 0, 0)
            if bone == "root":
                return (0, -bob * 0.5 + bob * math.cos(2 * ph), 0)
            if bone == "hips":
                return (0, twist * math.sin(ph), 0)
            if bone == "spine":
                return (lean, -twist * 1.4 * math.sin(ph), 0)
        if arm:
            if bone == "upperarm_L":
                return (arm * math.sin(ph), 0, 0)
            if bone == "forearm_L":
                return (-25 - 20 * math.sin(ph), 0, 0)
            if arms_free and bone == "upperarm_R":
                return (-arm * math.sin(ph), 0, 0)
        return None
    return f


def breathe_overlay(length, amt=2.5, bob=0.008):
    w = periodic(length, 1)

    def f(bone, t):
        if bone == "chest":
            return (amt * math.sin(w * t), 0, 0)
        if bone == "root":
            return (0, bob * math.sin(w * t), 0)
        if bone == "head":
            return (-amt * 0.6 * math.sin(w * t), 0, 0)
        return None
    return f


def scarf_overlay(length, base=(12, 0, 0), amp=10, speed=2.0, loop=True):
    cycles = max(1, round(speed * length)) if loop else speed * length
    w = periodic(length, cycles)

    def f(bone, t):
        if bone == "scarf_1":
            return (base[0] + amp * math.sin(w * t), base[1], base[2] + amp * 0.6 * math.sin(w * t * 0.5))
        if bone == "scarf_2":
            return (base[0] * 0.6 + amp * 1.3 * math.sin(w * t - 1.0), 0, amp * 0.8 * math.sin(w * t - 0.5))
        return None
    return f


def merge(*poses):
    out = {}
    for p in poses:
        out.update(p)
    return out


# ---------------------------------------------------------------------------
# Hero animations (glaive)
# ---------------------------------------------------------------------------

LEGS_STANCE = {
    "thigh_L": (-28, 8, 6), "shin_L": (32, 0, 0), "foot_L": (-4, -8, 0),
    "thigh_R": (14, -12, -8), "shin_R": (24, 0, 0), "foot_R": (-38, 12, 0),
}
LEGS_WIDE = {
    "thigh_L": (-38, 10, 14), "shin_L": (48, 0, 0), "foot_L": (-10, -10, 0),
    "thigh_R": (22, -10, -16), "shin_R": (36, 0, 0), "foot_R": (-58, 10, 0),
}
LEGS_SQUAT = {
    "thigh_L": (-55, 0, 12), "shin_L": (85, 0, 0), "foot_L": (-30, 0, 0),
    "thigh_R": (-20, 0, -14), "shin_R": (70, 0, 0), "foot_R": (-50, 0, 0),
}
LEGS_NEUTRAL = {k: (0, 0, 0) for k in ("thigh_L", "shin_L", "foot_L", "thigh_R", "shin_R", "foot_R")}

HERO_STANCE = merge(LEGS_STANCE, {
    "root": (0, -0.06, 0),
    "hips": (0, -18, 0), "spine": (8, -6, 0), "chest": (2, -8, 0), "neck": (0, 12, 0), "head": (-4, 16, 0),
    "upperarm_R": (-18, 0, -18), "forearm_R": (-55, 0, 0), "hand_R": (0, 0, 0),
    "upperarm_L": (-30, 0, 20), "forearm_L": (-60, 0, 0),
    "weapon@aim": (22, -22, 0), "ikL": (1, 0.6, 0),
    "scarf_1": (0, 0, 0), "scarf_2": (0, 0, 0),
})


def sweep_arm(yaw, lift=-82, bend=-18):
    """Right arm held out horizontally, swept around the body by yaw."""
    return {"upperarm_R": (0, yaw, lift), "forearm_R": (bend, 0, 0)}


def hero_anims():
    A = []
    S = HERO_STANCE

    a = Anim("idle", 2.0, S, loop=True)
    a.overlay(breathe_overlay(2.0)).overlay(scarf_overlay(2.0, amp=6, speed=1.0))
    A.append(a)

    a = Anim("run", 0.62, merge(S, LEGS_NEUTRAL, {
        "root": (0, -0.04, 0), "hips": (0, 0, 0), "spine": (16, 0, 0), "chest": (4, 0, 0), "neck": (0, 0, 0),
        "head": (-14, 0, 0), "upperarm_R": (20, 0, -12), "forearm_R": (-30, 0, 0),
        "weapon@aim": (-12, 8, 0), "ikL": (0, 0.6, 0), "upperarm_L": (0, 0, 10), "forearm_L": (-40, 0, 0)}),
        loop=True)
    a.overlay(run_overlay(0.62, amp=48, knee=95, bob=0.06, arm=40, twist=8))
    a.overlay(scarf_overlay(0.62, base=(70, 0, 0), amp=10, speed=3.2))
    A.append(a)

    # --- light combo ------------------------------------------------------
    a = Anim("atk1", 0.5, S)  # right-to-left horizontal slash
    a.key(0.07, merge(LEGS_WIDE, {"hips": (0, -40, 0), "chest": (0, -30, 0), "ikL": (0, 0.6, 0),
                                  **sweep_arm(-35), "weapon@aim": (-95, -5, 90)}), "out")
    a.key(0.2, {"hips": (0, 25, 0), "chest": (0, 30, 0), **sweep_arm(140), "weapon@aim": (110, 0, 90),
                "spine": (10, 15, 0)}, "snap")
    a.key(0.3, {**sweep_arm(160), "weapon@aim": (135, 3, 90)}, "out")
    a.key(0.5, S)
    a.hit(0.15)
    a.overlay(scarf_overlay(0.5, base=(30, 0, 0), amp=18, speed=3, loop=False))
    A.append(a)

    a = Anim("atk2", 0.5, S)  # backhand left-to-right
    a.key(0.07, merge(LEGS_WIDE, {"hips": (0, 30, 0), "chest": (0, 35, 0), "ikL": (0, 0.6, 0),
                                  **sweep_arm(150, bend=-50), "weapon@aim": (125, -8, -90)}), "out")
    a.key(0.2, {"hips": (0, -40, 0), "chest": (0, -35, 0), **sweep_arm(-30, bend=-5),
                "weapon@aim": (-110, 0, -90)}, "snap")
    a.key(0.3, {**sweep_arm(-45, bend=-5), "weapon@aim": (-135, 4, -90)}, "out")
    a.key(0.5, S)
    a.hit(0.15)
    a.overlay(scarf_overlay(0.5, base=(30, 0, 0), amp=18, speed=3, loop=False))
    A.append(a)

    a = Anim("atk3", 0.55, S)  # lunging thrust
    a.key(0.12, {"root": (0, -0.12, -0.12), "hips": (0, -35, 0), "chest": (0, -25, 0), "spine": (4, -10, 0),
                 "upperarm_R": (25, 0, -20), "forearm_R": (-95, 0, 0), "weapon@aim": (25, -4, 0),
                 "ikL": (1, 0.55, 0), **LEGS_WIDE}, "out")
    a.key(0.22, {"root": (0, -0.16, 0.3), "hips": (0, -10, 0), "chest": (0, -10, 0), "spine": (18, 0, 0),
                 "upperarm_R": (-75, 0, -12), "forearm_R": (-12, 0, 0), "weapon@aim": (10, 0, 0),
                 "ikL": (1, 0.45, 0), "thigh_L": (-62, 6, 8), "shin_L": (60, 0, 0), "foot_L": (0, 0, 0),
                 "thigh_R": (30, -8, -8), "shin_R": (12, 0, 0), "foot_R": (-42, 0, 0)}, "snap")
    a.key(0.36, {"root": (0, -0.14, 0.28)}, "smooth")
    a.key(0.55, S)
    a.hit(0.2)
    a.overlay(scarf_overlay(0.55, base=(40, 0, 0), amp=15, speed=3, loop=False))
    A.append(a)

    a = Anim("atk4", 0.62, S)  # spinning slash
    a.key(0.08, merge(LEGS_WIDE, {"hips": (0, -45, 0), "chest": (0, -20, 0), "ikL": (0, 0.6, 0),
                                  **sweep_arm(20), "weapon@aim": (-60, 0, 90), "root": (0, -0.12, 0)}), "out")
    a.key(0.42, {"hips": (0, 330, 0), "chest": (0, 10, 0), **sweep_arm(110), "weapon@aim": (100, 0, 90),
                 "root": (0, -0.12, 0)}, "lin")
    a.key(0.62, merge(S, {"hips": (0, 342, 0)}))
    a.hit(0.2, 0.34)
    a.overlay(scarf_overlay(0.62, base=(50, 0, 30), amp=20, speed=3, loop=False))
    A.append(a)

    a = Anim("atk5", 0.66, S)  # overhead smash
    a.key(0.17, {"root": (0, 0.02, -0.05), "hips": (0, -10, 0), "spine": (-12, 0, 0), "chest": (-8, 0, 0),
                 "upperarm_R": (-165, 0, -15), "forearm_R": (-25, 0, 0), "weapon@aim": (0, -115, 0),
                 "ikL": (1, 0.5, 0), "thigh_L": (-20, 0, 6), "shin_L": (20, 0, 0)}, "out")
    a.key(0.3, {"root": (0, -0.22, 0.15), "spine": (28, 0, 0), "chest": (10, 0, 0),
                "upperarm_R": (-62, 0, -10), "forearm_R": (-10, 0, 0), "weapon@aim": (0, 42, 0),
                **LEGS_SQUAT}, "snap")
    a.key(0.46, {}, "smooth")
    a.key(0.66, S)
    a.hit(0.29)
    a.overlay(scarf_overlay(0.66, base=(30, 0, 0), amp=25, speed=3, loop=False))
    A.append(a)

    a = Anim("atk6", 0.9, S)  # helicopter twirl + slam
    a.key(0.1, {"root": (0, 0.0, 0), "spine": (-6, 0, 0), "upperarm_R": (-155, 0, -10),
                "forearm_R": (-20, 0, 0), "weapon@aim": (0, -8, 90), "ikL": (0, 0.5, 0),
                "upperarm_L": (-20, 0, 40), "forearm_L": (-30, 0, 0), **LEGS_WIDE}, "out")
    a.key(0.55, {"weapon@aim": (720, -8, 90), "hips": (0, 70, 0)}, "lin")
    a.key(0.7, {"root": (0, -0.22, 0.15), "hips": (0, -10, 0), "spine": (28, 0, 0),
                "upperarm_R": (-62, 0, -10), "forearm_R": (-10, 0, 0), "weapon@aim": (0, 45, 0),
                "ikL": (1, 0.5, 0), **LEGS_SQUAT}, "snap")
    a.key(0.9, S)
    a.hit(0.22, 0.36, 0.5, 0.69)
    a.overlay(scarf_overlay(0.9, base=(40, 0, 20), amp=22, speed=3, loop=False))
    A.append(a)

    # --- charge attacks ---------------------------------------------------------
    a = Anim("charge1", 0.8, S)  # rising launcher
    a.key(0.16, {"root": (0, -0.24, 0), "spine": (25, -10, 0), "upperarm_R": (-20, 0, -15),
                 "forearm_R": (-15, 0, 0), "weapon@aim": (0, 55, 0), "ikL": (1, 0.5, 0), **LEGS_SQUAT}, "out")
    a.key(0.32, {"root": (0, 0.14, 0.1), "spine": (-18, 0, 0), "chest": (-8, 0, 0),
                 "upperarm_R": (-175, 0, -10), "forearm_R": (-10, 0, 0), "weapon@aim": (0, -120, 0),
                 "ikL": (1, 0.45, 0), "thigh_L": (-40, 0, 5), "shin_L": (40, 0, 0), "thigh_R": (10, 0, -5),
                 "shin_R": (20, 0, 0), "foot_L": (0, 0, 0), "foot_R": (-10, 0, 0)}, "snap")
    a.key(0.5, {}, "smooth")
    a.key(0.8, S)
    a.hit(0.28)
    a.overlay(scarf_overlay(0.8, base=(20, 0, 0), amp=30, speed=3, loop=False))
    A.append(a)

    a = Anim("charge2", 1.05, S)  # thrust flurry
    pull = {"upperarm_R": (20, 0, -20), "forearm_R": (-95, 0, 0), "root": (0, -0.12, 0.0)}
    push = {"upperarm_R": (-78, 0, -12), "forearm_R": (-10, 0, 0), "root": (0, -0.14, 0.18)}
    a.key(0.08, merge(LEGS_WIDE, {"hips": (0, -25, 0), "spine": (14, 0, 0), "weapon@aim": (15, -2, 0),
                                  "ikL": (1, 0.5, 0)}, pull), "out")
    t = 0.12
    hits = []
    for i in range(6):
        aim = (15 + (i % 3 - 1) * 14, -4 + (i % 2) * 8, 0)
        a.key(t + 0.06, merge(push, {"weapon@aim": aim}), "snap")
        hits.append(t + 0.05)
        a.key(t + 0.12, merge(pull, {"weapon@aim": aim}), "smooth")
        t += 0.12
    a.key(1.05, S)
    a.hit(*hits)
    A.append(a)

    a = Anim("charge3", 1.0, S)  # leap and ground slam (shockwave)
    a.key(0.15, {"root": (0, -0.25, 0), **LEGS_SQUAT, "spine": (20, 0, 0), "upperarm_R": (-40, 0, -20),
                 "forearm_R": (-40, 0, 0), "weapon@aim": (0, -30, 0), "ikL": (1, 0.5, 0)}, "out")
    a.key(0.38, {"root": (0, 0.65, 0.2), "spine": (-15, 0, 0), "upperarm_R": (-170, 0, -10),
                 "forearm_R": (-20, 0, 0), "weapon@aim": (0, -125, 0), "thigh_L": (-70, 0, 10),
                 "shin_L": (100, 0, 0), "thigh_R": (-30, 0, -10), "shin_R": (90, 0, 0)}, "out")
    a.key(0.52, {"root": (0, -0.28, 0.35), "spine": (35, 0, 0), "upperarm_R": (-60, 0, -10),
                 "forearm_R": (-5, 0, 0), "weapon@aim": (0, 48, 0), **LEGS_SQUAT}, "in")
    a.key(0.72, {}, "smooth")
    a.key(1.0, S)
    a.hit(0.52)
    a.overlay(scarf_overlay(1.0, base=(40, 0, 0), amp=30, speed=3, loop=False))
    A.append(a)

    a = Anim("charge4", 1.25, S)  # whirlwind (3 spins)
    a.key(0.1, merge(LEGS_WIDE, {"root": (0, -0.14, 0), "hips": (0, -40, 0), **sweep_arm(30, lift=-78),
                                 "weapon@aim": (-50, 0, 90), "ikL": (0, 0.5, 0),
                                 "upperarm_L": (0, 0, 70), "forearm_L": (-10, 0, 0)}), "out")
    a.key(1.0, {"hips": (0, 1040, 0), **sweep_arm(100, lift=-78), "weapon@aim": (95, 0, 90)}, "lin")
    a.key(1.25, merge(S, {"hips": (0, 1062, 0)}))
    a.hit(*[0.18 + 0.12 * i for i in range(7)])
    a.overlay(scarf_overlay(1.25, base=(60, 0, 40), amp=25, speed=3, loop=False))
    A.append(a)

    # --- musou: "Revolution Fury" ------------------------------------------------
    a = Anim("musou", 2.7, S)
    a.key(0.15, {"root": (0, -0.05, 0), "spine": (-10, 0, 0), "upperarm_R": (-170, 0, -8), "forearm_R": (-5, 0, 0),
                 "weapon@aim": (0, -95, 0), "ikL": (0, 0.5, 0), "upperarm_L": (-150, 0, 30),
                 "forearm_L": (-20, 0, 0), "head": (-20, 0, 0), **LEGS_WIDE}, "out")
    a.key(0.45, {}, "smooth")
    a.key(0.55, {"root": (0, -0.14, 0), "hips": (0, -40, 0), "spine": (6, 0, 0), "head": (0, 0, 0),
                 **sweep_arm(30, lift=-80), "weapon@aim": (-50, 0, 90), "upperarm_L": (0, 0, 70),
                 "forearm_L": (-10, 0, 0)}, "out")
    a.key(1.75, {"hips": (0, 1400, 0), **sweep_arm(100, lift=-80), "weapon@aim": (95, 0, 90)}, "lin")
    a.key(1.9, {"root": (0, -0.25, 0), "hips": (0, 1440, 0), **LEGS_SQUAT, "spine": (20, 0, 0),
                "upperarm_R": (-40, 0, -20), "forearm_R": (-40, 0, 0), "weapon@aim": (0, -30, 0),
                "ikL": (1, 0.5, 0)}, "out")
    a.key(2.1, {"root": (0, 0.8, 0.2), "spine": (-15, 0, 0), "upperarm_R": (-170, 0, -10),
                "forearm_R": (-20, 0, 0), "weapon@aim": (0, -130, 0), "thigh_L": (-70, 0, 10),
                "shin_L": (100, 0, 0), "thigh_R": (-30, 0, -10), "shin_R": (90, 0, 0)}, "out")
    a.key(2.25, {"root": (0, -0.3, 0.35), "spine": (38, 0, 0), "upperarm_R": (-60, 0, -10),
                 "forearm_R": (-5, 0, 0), "weapon@aim": (0, 50, 0), **LEGS_SQUAT}, "in")
    a.key(2.45, {}, "smooth")
    a.key(2.7, merge(S, {"hips": (0, 1422, 0)}))
    a.hit(*[0.62 + 0.1 * i for i in range(12)], 2.25)
    a.overlay(scarf_overlay(2.7, base=(60, 0, 30), amp=25, speed=3, loop=False))
    A.append(a)

    # --- movement & reactions --------------------------------------------------------
    a = Anim("dodge", 0.45, S)
    a.key(0.08, {"root": (0, -0.32, 0), "spine": (45, 0, 0), "chest": (10, 0, 0), "head": (-30, 0, 0),
                 "upperarm_R": (35, 0, -15), "forearm_R": (-20, 0, 0), "weapon@aim": (-10, 15, 0),
                 "ikL": (0, 0.5, 0), "upperarm_L": (40, 0, 20), "forearm_L": (-20, 0, 0),
                 "thigh_L": (-75, 0, 8), "shin_L": (110, 0, 0), "foot_L": (-30, 0, 0),
                 "thigh_R": (20, 0, -8), "shin_R": (90, 0, 0), "foot_R": (-20, 0, 0)}, "out")
    a.key(0.3, {}, "smooth")
    a.key(0.45, S)
    a.overlay(scarf_overlay(0.45, base=(80, 0, 0), amp=10, speed=4, loop=False))
    A.append(a)

    a = Anim("hit", 0.38, S)
    a.key(0.07, {"spine": (-18, 8, 0), "chest": (-12, 0, 6), "head": (-25, 0, 0), "root": (0, -0.08, -0.06),
                 "upperarm_L": (10, 0, 40)}, "snap")
    a.key(0.38, S)
    A.append(a)

    a = Anim("knockdown", 0.6, S)
    a.key(0.15, {"root": (0, -0.2, -0.2), "hips": (-30, 0, 0), "spine": (-10, 0, 0), "ikL": (0, 0.5, 0),
                 "upperarm_L": (-60, 0, 60), "upperarm_R": (-60, 0, -40), "thigh_L": (-40, 0, 10),
                 "thigh_R": (-20, 0, -10), "head": (20, 0, 0)}, "out")
    a.key(0.45, {"root": (0, -0.78, -0.55), "hips": (-88, 0, 0), "spine": (-5, 0, 0), "chest": (0, 0, 0),
                 "head": (15, 0, 0), "upperarm_L": (-20, 0, 70), "forearm_L": (-30, 0, 0),
                 "upperarm_R": (-20, 0, -40), "forearm_R": (-20, 0, 0), "weapon@aim": (-30, 70, 0),
                 "thigh_L": (-10, 0, 15), "shin_L": (20, 0, 0), "thigh_R": (-30, 0, -10),
                 "shin_R": (50, 0, 0), "foot_L": (0, 0, 0), "foot_R": (0, 0, 0)}, "in")
    a.key(0.6, {}, "smooth")
    A.append(a)

    a = Anim("getup", 0.7, S)
    A.append(a)

    a = Anim("death", 1.5, S)
    a.key(0.2, {"root": (0, -0.1, -0.1), "spine": (-20, 0, 0), "head": (-30, 0, 0), "ikL": (0, 0.5, 0),
                "upperarm_L": (-30, 0, 40), "upperarm_R": (-40, 0, -30)}, "out")
    a.key(0.55, {"root": (0, -0.5, 0.0), "hips": (10, 0, 0), "spine": (30, 0, 0), "head": (20, 0, 0),
                 **LEGS_SQUAT, "thigh_L": (-80, 0, 10), "shin_L": (110, 0, 0), "thigh_R": (-70, 0, -10),
                 "shin_R": (120, 0, 0), "upperarm_R": (10, 0, -20), "weapon@aim": (-30, 50, 0)}, "in")
    a.key(1.0, {"root": (0, -0.82, 0.45), "hips": (88, 0, 0), "spine": (0, 0, 0), "chest": (0, 0, 0),
                "head": (-10, 40, 0), "thigh_L": (0, 0, 10), "shin_L": (10, 0, 0), "thigh_R": (0, 0, -5),
                "shin_R": (30, 0, 0), "upperarm_L": (-150, 0, 20), "upperarm_R": (-160, 0, -20),
                "forearm_L": (0, 0, 0), "forearm_R": (0, 0, 0), "weapon@aim": (-60, 85, 0),
                "foot_L": (40, 0, 0), "foot_R": (40, 0, 0)}, "in")
    a.key(1.5, {}, "smooth")
    A.append(a)

    a = Anim("victory", 2.0, S, loop=True)
    pose = {"root": (0, 0.0, 0), "hips": (0, 0, 0), "spine": (-6, 0, 0), "chest": (-4, 0, 0), "head": (-12, 0, 0),
            "upperarm_R": (-178, 0, -12), "forearm_R": (-5, 0, 0), "weapon@aim": (0, -88, 0),
            "ikL": (0, 0.5, 0), "upperarm_L": (-170, 0, 28), "forearm_L": (-15, 0, 0), **LEGS_NEUTRAL,
            "thigh_L": (-6, 0, 8), "thigh_R": (4, 0, -8)}
    a.key(0.0, pose)
    a.key(2.0, pose)
    a.overlay(breathe_overlay(2.0, amt=3)).overlay(scarf_overlay(2.0, base=(40, 0, 20), amp=14, speed=2))
    A.append(a)
    fix_getup(A)
    return A


def last_pose(anim, bones):
    tr = anim.resolved(bones)
    return {b: tr[b][-1][1] for b in tr}


def fix_getup(A, stance=None):
    """Make 'getup' start where 'knockdown' ends and return to the stance."""
    kd = next(a for a in A if a.name == "knockdown")
    gu = next(a for a in A if a.name == "getup")
    bones = [j[0] for j in JOINTS] + ["scarf_1", "scarf_2", "weapon@aim", "ikL"]
    end = last_pose(kd, bones)
    st = dict(gu.base)
    gu.base = dict(end)
    gu.keys = []
    gu.key(0.0, end)
    gu.key(0.3, {"root": (0, -0.55, -0.1), "hips": (-20, 0, 0), "spine": (35, 0, 0), "head": (0, 0, 0),
                 **LEGS_SQUAT, "upperarm_L": (-30, 0, 30), "upperarm_R": (-30, 0, -20)}, "smooth")
    gu.key(gu.length, st, "smooth")


# ---------------------------------------------------------------------------
# Soldier / officer / rebel animations (rifle or saber)
# ---------------------------------------------------------------------------

def soldier_stance(style):
    legs = {"thigh_L": (-14, 4, 5), "shin_L": (18, 0, 0), "foot_L": (-4, 0, 0),
            "thigh_R": (8, -6, -5), "shin_R": (14, 0, 0), "foot_R": (-22, 6, 0)}
    if style == "rifle":
        return merge(legs, {"root": (0, -0.03, 0), "hips": (0, -12, 0), "spine": (6, -4, 0), "chest": (0, -6, 0),
                            "neck": (0, 10, 0), "head": (0, 12, 0),
                            "upperarm_R": (-12, 0, -14), "forearm_R": (-62, 0, 0),
                            "weapon@aim": (16, -26, 0), "ikL": (1, 0.42, 0)})
    if style == "shield":
        return merge(legs, {"root": (0, -0.06, 0), "hips": (0, 15, 0), "spine": (10, 0, 0), "chest": (0, 0, 0),
                            "head": (0, -15, 0),
                            "upperarm_L": (-35, 0, 15), "forearm_L": (0, 0, -95),
                            "upperarm_R": (-10, 0, -16), "forearm_R": (-70, 0, 0),
                            "weapon@aim": (-10, -50, 0)})
    # saber / one-handed
    return merge(legs, {"root": (0, -0.03, 0), "hips": (0, -10, 0), "spine": (6, 0, 0),
                        "upperarm_R": (-35, 0, -18), "forearm_R": (-45, 0, 0), "weapon@aim": (8, -40, 0),
                        "upperarm_L": (8, 0, 14), "forearm_L": (-20, 0, 0)})


def soldier_anims(style="rifle"):
    A = []
    S = soldier_stance(style)
    has_ik = style == "rifle"
    ik_off = {"ikL": (0, 0.42, 0)} if has_ik else {}
    ik_on = {"ikL": (1, 0.42, 0)} if has_ik else {}

    a = Anim("idle", 2.2, S, loop=True)
    a.overlay(breathe_overlay(2.2, amt=2))
    A.append(a)

    run_base = merge(S, LEGS_NEUTRAL, {"root": (0, -0.03, 0), "hips": (0, 0, 0), "spine": (14, 0, 0),
                                       "chest": (0, 0, 0), "neck": (0, 0, 0), "head": (-10, 0, 0)})
    if style == "rifle":
        run_base.update({"upperarm_R": (-5, 0, -14), "forearm_R": (-75, 0, 0), "weapon@aim": (40, -30, 0)})
    elif style == "shield":
        run_base.update({"hips": (0, 10, 0)})
    else:
        run_base.update({"upperarm_R": (-15, 0, -14), "forearm_R": (-60, 0, 0), "weapon@aim": (10, -55, 0)})
    a = Anim("run", 0.7, run_base, loop=True)
    a.overlay(run_overlay(0.7, amp=40, knee=80, bob=0.05, arm=0 if style != "saber" else 35, twist=6))
    A.append(a)

    # melee attack (telegraphed: long windup, quick strike)
    a = Anim("attack", 1.0, S)
    if style == "rifle":  # bayonet thrust
        a.key(0.42, {"root": (0, -0.08, -0.12), "hips": (0, -30, 0), "chest": (0, -20, 0),
                     "upperarm_R": (30, 0, -20), "forearm_R": (-100, 0, 0), "weapon@aim": (28, -6, 0),
                     "thigh_L": (-25, 0, 5), "shin_L": (30, 0, 0)}, "smooth")
        a.key(0.56, {"root": (0, -0.12, 0.28), "hips": (0, -8, 0), "chest": (0, -8, 0), "spine": (18, 0, 0),
                     "upperarm_R": (-70, 0, -12), "forearm_R": (-15, 0, 0), "weapon@aim": (8, 2, 0),
                     "thigh_L": (-55, 0, 6), "shin_L": (55, 0, 0), "thigh_R": (25, 0, -6), "shin_R": (10, 0, 0)},
              "snap")
        a.key(0.75, {}, "smooth")
    elif style == "shield":  # shield bash + baton
        a.key(0.4, {"root": (0, -0.06, -0.1), "upperarm_R": (-150, 0, -30), "forearm_R": (-40, 0, 0),
                    "weapon@aim": (0, -100, 0)}, "smooth")
        a.key(0.55, {"root": (0, -0.1, 0.25), "spine": (20, 0, 0), "upperarm_R": (-60, 0, -10),
                     "forearm_R": (-10, 0, 0), "weapon@aim": (5, 40, 0), "thigh_L": (-50, 0, 6),
                     "shin_L": (50, 0, 0)}, "snap")
        a.key(0.75, {}, "smooth")
    else:  # saber diagonal slash
        a.key(0.4, {"root": (0, -0.04, -0.05), "hips": (0, -35, 0), "chest": (0, -20, 0),
                    "upperarm_R": (-150, -30, -40), "forearm_R": (-40, 0, 0), "weapon@aim": (-40, -120, 30)},
              "smooth")
        a.key(0.55, {"root": (0, -0.12, 0.2), "hips": (0, 20, 0), "chest": (0, 25, 0), "spine": (18, 0, 0),
                     "upperarm_R": (-50, 60, -40), "forearm_R": (-10, 0, 0), "weapon@aim": (70, 35, 30),
                     "thigh_L": (-50, 0, 6), "shin_L": (55, 0, 0)}, "snap")
        a.key(0.75, {}, "smooth")
    a.key(1.0, S)
    a.hit(0.53)
    A.append(a)

    # second melee (officers / variety): horizontal sweep
    a = Anim("attack2", 1.0, S)
    a.key(0.42, merge(ik_off, {"hips": (0, -45, 0), "chest": (0, -25, 0), **sweep_arm(-30),
                               "weapon@aim": (-100, 0, 90)}), "smooth")
    a.key(0.56, {"hips": (0, 25, 0), "chest": (0, 25, 0), **sweep_arm(140), "weapon@aim": (110, 5, 90),
                 "root": (0, -0.08, 0.15)}, "snap")
    a.key(0.75, {}, "smooth")
    a.key(1.0, S)
    a.hit(0.5)
    A.append(a)

    a = Anim("shoot", 1.4, S)
    if style == "rifle":
        aim_pose = {"root": (0, -0.02, 0), "hips": (0, -30, 0), "spine": (0, 0, 0), "chest": (0, -10, 0),
                    "neck": (0, 20, 0), "head": (0, 20, 0),
                    "upperarm_R": (-30, 0, -60), "forearm_R": (-100, 0, 0), "weapon@aim": (30, 0, 0),
                    "ikL": (1, 0.38, 0)}
        a.key(0.35, aim_pose, "smooth")
        a.key(0.8, aim_pose, "smooth")
        a.key(0.85, {"weapon@aim": (30, -14, 0), "root": (0, -0.02, -0.05), "chest": (-6, -10, 0)}, "snap")
        a.key(1.0, aim_pose, "smooth")
        a.key(1.4, S)
    else:
        a.key(0.4, {"upperarm_R": (-170, 0, -20), "weapon@aim": (0, -90, 0), "upperarm_L": (-80, 0, 30)}, "smooth")
        a.key(1.0, {}, "smooth")
        a.key(1.4, S)
    a.hit(0.82)
    A.append(a)

    a = Anim("hit", 0.4, S)
    a.key(0.07, {"spine": (-20, 10, 0), "chest": (-14, 0, 8), "head": (-30, 0, 0), "root": (0, -0.06, -0.08),
                 **ik_off, "upperarm_L": (20, 0, 35)}, "snap")
    a.key(0.4, S)
    A.append(a)

    a = Anim("hit2", 0.4, S)
    a.key(0.07, {"spine": (-10, -15, 0), "chest": (-10, 0, -10), "head": (-20, -20, 0), "root": (0, -0.08, -0.06),
                 **ik_off, "upperarm_L": (-20, 0, 50)}, "snap")
    a.key(0.4, S)
    A.append(a)

    lying = {"root": (0, -0.8, -0.5), "hips": (-88, 0, 0), "spine": (-5, 0, 0), "chest": (0, 0, 0),
             "neck": (0, 0, 0), "head": (15, 0, 0), **ik_off,
             "upperarm_L": (-30, 0, 70), "forearm_L": (-30, 0, 0), "upperarm_R": (-30, 0, -60),
             "forearm_R": (-20, 0, 0), "weapon@aim": (-40, 70, 0),
             "thigh_L": (-12, 0, 14), "shin_L": (20, 0, 0), "thigh_R": (-30, 0, -10), "shin_R": (55, 0, 0),
             "foot_L": (0, 0, 0), "foot_R": (0, 0, 0)}
    a = Anim("knockdown", 0.6, S)
    a.key(0.15, {"root": (0, -0.15, -0.2), "hips": (-30, 0, 0), **ik_off, "upperarm_L": (-60, 0, 60),
                 "upperarm_R": (-60, 0, -40), "thigh_L": (-40, 0, 10), "thigh_R": (-20, 0, -10)}, "out")
    a.key(0.45, lying, "in")
    a.key(0.6, {}, "smooth")
    A.append(a)

    a = Anim("down", 1.0, lying, loop=True)
    A.append(a)

    a = Anim("air", 0.6, merge(S, {"root": (0, 0, 0), "hips": (-40, 0, 0), "spine": (-20, 0, 0), "head": (-20, 0, 0),
                                   **ik_off, "upperarm_L": (-120, 0, 60), "upperarm_R": (-110, 0, -60),
                                   "forearm_L": (-20, 0, 0), "forearm_R": (-20, 0, 0),
                                   "thigh_L": (-50, 0, 15), "shin_L": (70, 0, 0), "thigh_R": (-10, 0, -15),
                                   "shin_R": (80, 0, 0)}), loop=True)
    a.overlay(lambda bone, t: (12 * math.sin(2 * math.pi * t / 0.6), 0, 0) if bone in ("thigh_L", "upperarm_R")
              else ((-12 * math.sin(2 * math.pi * t / 0.6), 0, 0) if bone in ("thigh_R", "upperarm_L") else None))
    A.append(a)

    a = Anim("getup", 0.8, lying)
    a.key(0.35, {"root": (0, -0.55, -0.1), "hips": (-20, 0, 0), "spine": (35, 0, 0), "head": (0, 0, 0),
                 **LEGS_SQUAT, "upperarm_L": (-30, 0, 30), "upperarm_R": (-30, 0, -20)}, "smooth")
    a.key(0.8, S, "smooth")
    A.append(a)

    a = Anim("death", 1.1, S)
    a.key(0.15, {"root": (0, -0.05, -0.05), "spine": (-25, 0, 0), "head": (-35, 0, 0), **ik_off,
                 "upperarm_L": (-40, 0, 50), "upperarm_R": (-50, 0, -40)}, "out")
    a.key(0.6, merge(lying, {"head": (30, 30, 0), "upperarm_L": (-90, 0, 80), "upperarm_R": (-80, 0, -80)}), "in")
    a.key(1.1, {}, "smooth")
    A.append(a)

    a = Anim("guard", 0.5, S)
    if style == "rifle":
        g = {"upperarm_R": (-40, 0, -40), "forearm_R": (-80, 0, 0), "weapon@aim": (95, -10, 0),
             "ikL": (1, 0.6, 0), "root": (0, -0.1, 0), "spine": (10, 0, 0)}
    elif style == "shield":
        g = {"upperarm_L": (-50, 0, 10), "forearm_L": (0, 0, -100), "root": (0, -0.12, 0), "spine": (14, 0, 0),
             "hips": (0, 5, 0)}
    else:
        g = {"upperarm_R": (-80, 0, -20), "forearm_R": (-60, 0, 0), "weapon@aim": (80, -30, 0),
             "root": (0, -0.1, 0), "spine": (10, 0, 0)}
    a.key(0.12, g, "out")
    a.key(0.5, g, "smooth")
    A.append(a)

    a = Anim("cheer", 1.2, S, loop=True)
    up = {"upperarm_R": (-170, 0, -15), "forearm_R": (-10, 0, 0), "weapon@aim": (0, -80, 0), **ik_off,
          "upperarm_L": (-150, 0, 35), "forearm_L": (-20, 0, 0), "spine": (-8, 0, 0), "head": (-20, 0, 0),
          "root": (0, 0.02, 0)}
    mid = merge(up, {"upperarm_R": (-150, 0, -15), "upperarm_L": (-120, 0, 35), "root": (0, -0.04, 0)})
    a.key(0.0, up).key(0.6, mid).key(1.2, up)
    A.append(a)
    return A


# ---------------------------------------------------------------------------
# Boss animations (giant gear mace)
# ---------------------------------------------------------------------------

def boss_anims():
    A = []
    S = merge(LEGS_STANCE, {"root": (0, -0.08, 0), "hips": (0, -10, 0), "spine": (10, 0, 0), "chest": (0, -10, 0),
                            "head": (0, 15, 0), "upperarm_R": (-20, 0, -25), "forearm_R": (-50, 0, 0),
                            "weapon@aim": (28, -40, 0), "ikL": (1, 0.5, 0)})
    a = Anim("idle", 2.4, S, loop=True)
    a.overlay(breathe_overlay(2.4, amt=3, bob=0.015))
    A.append(a)
    a = Anim("run", 0.85, merge(S, LEGS_NEUTRAL, {"hips": (0, 0, 0), "spine": (14, 0, 0), "head": (-8, 0, 0),
                                                 "weapon@aim": (40, -50, 0)}), loop=True)
    a.overlay(run_overlay(0.85, amp=34, knee=70, bob=0.07, twist=6))
    A.append(a)

    a = Anim("attack", 1.3, S)  # wide sweep
    a.key(0.6, merge(LEGS_WIDE, {"hips": (0, -50, 0), "chest": (0, -30, 0), "ikL": (0, 0.5, 0),
                                 **sweep_arm(-40), "weapon@aim": (-110, -10, 90), "root": (0, -0.14, 0)}), "smooth")
    a.key(0.78, {"hips": (0, 35, 0), "chest": (0, 30, 0), **sweep_arm(150), "weapon@aim": (120, 5, 90)}, "snap")
    a.key(1.0, {}, "smooth")
    a.key(1.3, S)
    a.hit(0.72)
    A.append(a)

    a = Anim("attack2", 1.5, S)  # overhead slam (shockwave)
    a.key(0.7, {"root": (0, 0.0, -0.1), "spine": (-14, 0, 0), "upperarm_R": (-165, 0, -15),
                "forearm_R": (-30, 0, 0), "weapon@aim": (0, -120, 0), "ikL": (1, 0.5, 0)}, "smooth")
    a.key(0.86, {"root": (0, -0.3, 0.2), "spine": (30, 0, 0), "upperarm_R": (-60, 0, -10),
                 "forearm_R": (-10, 0, 0), "weapon@aim": (0, 45, 0), **LEGS_SQUAT}, "snap")
    a.key(1.15, {}, "smooth")
    a.key(1.5, S)
    a.hit(0.86)
    A.append(a)

    a = Anim("attack3", 1.6, S)  # spinning
    a.key(0.45, merge(LEGS_WIDE, {"hips": (0, -60, 0), **sweep_arm(20), "weapon@aim": (-60, 0, 90),
                                  "ikL": (0, 0.5, 0), "root": (0, -0.15, 0)}), "smooth")
    a.key(1.25, {"hips": (0, 660, 0), **sweep_arm(100), "weapon@aim": (100, 0, 90)}, "lin")
    a.key(1.6, merge(S, {"hips": (0, 710, 0)}))
    a.hit(0.62, 0.82, 1.02, 1.2)
    A.append(a)

    a = Anim("roar", 1.6, S)
    a.key(0.3, {"spine": (-15, 0, 0), "chest": (-10, 0, 0), "head": (-30, 0, 0), "upperarm_L": (-60, 0, 70),
                "forearm_L": (-30, 0, 0), "ikL": (0, 0.5, 0), "upperarm_R": (-100, 0, -60),
                "weapon@aim": (0, -80, 0), **LEGS_WIDE, "root": (0, -0.12, 0)}, "out")
    a.key(1.2, {}, "smooth")
    a.key(1.6, S)
    a.overlay(lambda bone, t: (0, 0, 3 * math.sin(t * 60)) if bone == "chest" and 0.3 < t < 1.2 else None)
    A.append(a)

    a = Anim("hit", 0.45, S)
    a.key(0.08, {"spine": (-10, 6, 0), "head": (-15, 0, 0), "root": (0, -0.1, -0.05)}, "snap")
    a.key(0.45, S)
    A.append(a)

    a = Anim("death", 2.2, S)
    a.key(0.3, {"root": (0, -0.1, 0), "spine": (-20, 0, 0), "head": (-40, 0, 0), "ikL": (0, 0.5, 0),
                "upperarm_L": (-60, 0, 50), "upperarm_R": (-70, 0, -50), "weapon@aim": (-40, -20, 0)}, "out")
    a.key(1.0, {"root": (0, -0.55, 0.1), "spine": (30, 0, 0), "head": (20, 0, 0), **LEGS_SQUAT,
                "thigh_L": (-90, 0, 10), "shin_L": (120, 0, 0), "thigh_R": (-80, 0, -10), "shin_R": (125, 0, 0),
                "upperarm_L": (-20, 0, 20), "upperarm_R": (-10, 0, -30), "weapon@aim": (-40, 60, 0)}, "in")
    a.key(1.7, {"root": (0, -1.05, 0.6), "hips": (88, 0, 0), "spine": (0, 0, 0), "chest": (0, 0, 0),
                "head": (-10, 40, 0), "thigh_L": (0, 0, 10), "shin_L": (10, 0, 0), "thigh_R": (0, 0, -5),
                "shin_R": (30, 0, 0), "upperarm_L": (-160, 0, 20), "upperarm_R": (-150, 0, -20),
                "forearm_L": (0, 0, 0), "forearm_R": (0, 0, 0), "weapon@aim": (-70, 85, 0),
                "foot_L": (40, 0, 0), "foot_R": (40, 0, 0)}, "in")
    a.key(2.2, {}, "smooth")
    A.append(a)
    return A


# ---------------------------------------------------------------------------
# Animated flag (pole + cloth on a bone chain)
# ---------------------------------------------------------------------------

def build_flag(tex_name):
    sk = Skeleton()
    sk.add("pole", None, (0, 0, 0))
    n = 5
    for i in range(n):
        sk.add(f"cloth_{i}", "pole" if i == 0 else f"cloth_{i - 1}", (0.06 + i * 0.32, 6.2, 0))
    g = Geo()
    g.tube((0, 0, 0), (0, 7.0, 0), 0.07, 0.05, "steel_dark", 0, "metal", sides=8)
    g.sphere((0, 7.05, 0), 0.1, "gold", 0, "metal", rings=3, segs=6)
    g.tube((0, 0, 0), (0, 0.35, 0), 0.35, 0.3, "concrete", 0, "stone", sides=8)
    W, H = 0.32 * n, 1.25
    # cloth grid: columns follow the bone chain
    for i in range(n):
        x0, x1 = 0.06 + i * 0.32, 0.06 + (i + 1) * 0.32
        u0, u1 = i / n, (i + 1) / n
        j0 = sk.idx(f"cloth_{i}")
        j1 = sk.idx(f"cloth_{min(i + 1, n - 1)}")
        for k in range(2):
            y0, y1 = 6.2 - k * H / 2, 6.2 - (k + 1) * H / 2
            v0, v1 = k / 2, (k + 1) / 2
            quad = [v3(x0, y1, 0), v3(x1, y1, 0), v3(x1, y0, 0), v3(x0, y0, 0)]
            uvs = [(u0, v1), (u1, v1), (u1, v0), (u0, v0)]
            joints = [j0, j1, j1, j0]
            for ti in ((0, 1, 2), (0, 2, 3)):
                for order in (ti, ti[::-1]):  # double sided
                    g.tri(*[quad[t] for t in order], None, [joints[t] for t in order], "flag",
                          uvs=[uvs[t] for t in order])
    a = Anim("wave", 2.0, {}, loop=True)

    def wave(bone, t):
        if bone.startswith("cloth_"):
            i = int(bone.split("_")[1])
            ph = 2 * math.pi * t / 2.0
            return (0, 14 * math.sin(ph * 2 - i * 0.9) + (6 if i == 0 else 0), 4 * math.sin(ph - i * 0.5))
        return None
    a.overlay(wave)
    return sk, g, [a]


# ---------------------------------------------------------------------------
# Tomas Varga "the Anvil": second playable character (sledgehammer)
# ---------------------------------------------------------------------------

def sledgehammer(b: Body):
    o = weapon_origin(b)
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    b.tube(W(-0.45), W(1.16), 0.03, 0.027, "wood_dark", "weapon", sides=6)  # long handle
    for z in (-0.3, 0.3):  # grip wraps
        b.tube(W(z - 0.09), W(z + 0.09), 0.035, 0.035, "leather", "weapon", sides=6)
    b.tube(W(-0.52), W(-0.43), 0.04, 0.032, "iron", "weapon", mat="metal", sides=6)
    # forged head: striking faces point along +-Y of the weapon (the swing direction)
    b.box(W(1.24), (0.22, 0.5, 0.26), "iron", "weapon", mat="metal")
    for sy in (1, -1):
        b.box(W(1.24, 0, sy * 0.265), (0.25, 0.05, 0.29), "steel", "weapon", mat="metal")
    b.box(W(1.24), (0.235, 0.12, 0.275), "red", "weapon")  # painted band
    b.box(W(1.24, 0.12, 0), (0.01, 0.07, 0.07), "glow_orange", "weapon", mat="glow")  # rebel mark (hot rivet)
    b.tube(W(1.08), W(1.4), 0.045, 0.045, "steel_dark", "weapon", mat="metal", sides=6)


def build_tomas():
    S = 1.1
    sk = make_skeleton(scale=S)
    b = Body(sk, scale=S)
    b.limbs("cream", "skin", "leather", "brown_dark", "brown_dark", "black", arm_r=1.4, leg_r=1.25,
            boot_top=0.38)
    b.torso("cream", "cream", "brown_dark", width=1.3, depth=1.25)
    b.box((0, 1.14, 0.03), (0.37, 0.24, 0.2), "cream", "spine")  # broad belly
    # blacksmith's leather apron
    b.box((0, 1.17, 0.13), (0.34, 0.42, 0.03), "leather", "spine", taper=(1.0, 1.1))
    b.box((0, 0.8, 0.145), (0.36, 0.42, 0.03), "leather", "hips", taper=(1.1, 1.0))
    for sx in (1, -1):
        b.box((0.1 * sx, 1.42, 0.13), (0.045, 0.2, 0.02), "leather", "chest")  # apron straps
        b.box((0.1 * sx, 1.32, -0.13), (0.045, 0.36, 0.02), "leather", "chest")  # braces
    b.box((0, 1.03, 0), (0.39, 0.06, 0.27), "black", "spine")  # belt
    b.box((0.15, 0.98, 0.12), (0.05, 0.16, 0.04), "steel_dark", "hips", mat="metal")  # tongs
    b.box((-0.16, 1.0, 0.1), (0.09, 0.09, 0.06), "leather", "hips")  # pouch
    b.tube((0.215, 1.33, 0), (0.22, 1.25, 0), 0.095, 0.09, "red", "upperarm_L", sides=7)  # armband
    # head: bald, heavy beard, goggles on the brow, red neckerchief
    b.tube((0, 1.44, 0), (0, 1.53, 0.0), 0.105, 0.09, "red", "neck", sides=8)
    b.neck_head("skin", jaw=1.25)
    b.box((0, 1.6, 0.07), (0.17, 0.15, 0.09), "hair", "head", taper=(0.75, 1.0))  # beard
    b.box((0, 1.645, 0.112), (0.11, 0.025, 0.03), "hair", "head")  # moustache
    b.sphere((0, 1.67, -0.03), (0.1, 0.09, 0.1), "hair", "head", rings=3, segs=8)  # fringe at the back
    b.box((0, 1.755, 0.07), (0.2, 0.035, 0.07), "leather", "head")  # goggle strap
    for sx in (1, -1):
        b.tube((0.045 * sx, 1.765, 0.09), (0.045 * sx, 1.765, 0.125), 0.032, 0.032, "steel_dark", "head",
               mat="metal", sides=8)
        b.tube((0.045 * sx, 1.765, 0.124), (0.045 * sx, 1.765, 0.13), 0.024, 0.024, "glow_orange", "head",
               mat="glow", sides=8)
    sledgehammer(b)
    return sk, b.g


SHOULDER = {  # hammer resting on the right shoulder
    "upperarm_R": (-30, 0, -16), "forearm_R": (-105, 0, 0), "hand_R": (0, 0, 0),
    "weapon@aim": (-12, -150, 90), "ikL": (0, 0.5, 0),
    "upperarm_L": (6, 0, 16), "forearm_L": (-22, 0, 0),
}
TOMAS_STANCE = merge(LEGS_STANCE, SHOULDER, {
    "root": (0, -0.05, 0), "hips": (0, -12, 0), "spine": (8, -4, 0), "chest": (0, -6, 0), "neck": (0, 8, 0),
    "head": (-2, 10, 0),
})
GUARD = {  # two-handed guard, head of the hammer low in front
    "upperarm_R": (-20, 0, -14), "forearm_R": (-60, 0, 0), "weapon@aim": (25, 18, 90), "ikL": (1, 0.55, 0),
}
RAISED = {  # hammer held high overhead, both hands
    "upperarm_R": (-168, 0, -14), "forearm_R": (-25, 0, 0), "weapon@aim": (0, -118, 0), "ikL": (1, 0.55, 0),
    "spine": (-12, 0, 0), "chest": (-6, 0, 0), "root": (0, 0.0, -0.04),
}
SLAMMED = {  # hammer driven into the ground in front
    "root": (0, -0.26, 0.16), "spine": (30, 0, 0), "chest": (12, 0, 0), "upperarm_R": (-58, 0, -10),
    "forearm_R": (-8, 0, 0), "weapon@aim": (0, 52, 0), "ikL": (1, 0.55, 0), **LEGS_SQUAT,
}


def tomas_anims():
    A = []
    S = TOMAS_STANCE

    a = Anim("idle", 2.4, S, loop=True)
    a.overlay(breathe_overlay(2.4, amt=3.0, bob=0.012))
    A.append(a)

    a = Anim("run", 0.72, merge(S, LEGS_NEUTRAL, {"root": (0, -0.04, 0), "hips": (0, 0, 0), "spine": (14, 0, 0),
                                                  "chest": (2, 0, 0), "neck": (0, 0, 0), "head": (-10, 0, 0)}),
             loop=True)
    a.overlay(run_overlay(0.72, amp=40, knee=80, bob=0.07, arm=38, twist=7))
    A.append(a)

    # --- light combo (5 heavy blows) -------------------------------------------------
    a = Anim("atk1", 0.62, S)  # diagonal forehand from the shoulder
    a.key(0.12, merge(LEGS_WIDE, {"hips": (0, -38, 0), "chest": (0, -25, 0), "ikL": (1, 0.55, 0),
                                  "upperarm_R": (-130, -20, -40), "forearm_R": (-45, 0, 0),
                                  "weapon@aim": (-70, -95, 90), "root": (0, -0.08, 0)}), "out")
    a.key(0.26, {"hips": (0, 28, 0), "chest": (0, 30, 0), "spine": (16, 12, 0), **sweep_arm(120, lift=-55),
                 "weapon@aim": (105, 28, 90), "root": (0, -0.14, 0.12)}, "snap")
    a.key(0.38, {**sweep_arm(135, lift=-50), "weapon@aim": (125, 32, 90)}, "out")
    a.key(0.62, S)
    a.hit(0.22)
    A.append(a)

    a = Anim("atk2", 0.6, S)  # backhand sweep
    a.key(0.1, merge(LEGS_WIDE, {"hips": (0, 32, 0), "chest": (0, 32, 0), "ikL": (1, 0.55, 0),
                                 **sweep_arm(145, bend=-50), "weapon@aim": (120, -5, -90)}), "out")
    a.key(0.26, {"hips": (0, -42, 0), "chest": (0, -35, 0), **sweep_arm(-30, bend=-5),
                 "weapon@aim": (-112, 2, -90), "root": (0, -0.1, 0.1)}, "snap")
    a.key(0.36, {**sweep_arm(-45, bend=-5), "weapon@aim": (-135, 6, -90)}, "out")
    a.key(0.6, S)
    a.hit(0.22)
    A.append(a)

    a = Anim("atk3", 0.75, S)  # overhead slam (small quake)
    a.key(0.22, merge(RAISED, {"thigh_L": (-20, 0, 6), "shin_L": (20, 0, 0)}), "out")
    a.key(0.38, SLAMMED, "snap")
    a.key(0.55, {}, "smooth")
    a.key(0.75, S)
    a.hit(0.36)
    A.append(a)

    a = Anim("atk4", 0.72, S)  # rising uppercut (launcher)
    a.key(0.16, merge(SLAMMED, {"weapon@aim": (-10, 60, 0), "hips": (0, -20, 0)}), "out")
    a.key(0.32, {"root": (0, 0.1, 0.1), "spine": (-16, 0, 0), "chest": (-8, 0, 0), "hips": (0, 10, 0),
                 "upperarm_R": (-172, 0, -10), "forearm_R": (-12, 0, 0), "weapon@aim": (0, -122, 0),
                 "ikL": (1, 0.5, 0), "thigh_L": (-40, 0, 5), "shin_L": (40, 0, 0), "thigh_R": (10, 0, -5),
                 "shin_R": (20, 0, 0), "foot_L": (0, 0, 0), "foot_R": (-10, 0, 0)}, "snap")
    a.key(0.5, {}, "smooth")
    a.key(0.72, S)
    a.hit(0.3)
    A.append(a)

    a = Anim("atk5", 0.95, S)  # 1.5 heavy spins, ends with the hammer back on the shoulder
    a.key(0.1, merge(LEGS_WIDE, {"hips": (0, -45, 0), "chest": (0, -20, 0), "ikL": (1, 0.45, 0),
                                 **sweep_arm(20, lift=-72), "weapon@aim": (-60, 8, 90), "root": (0, -0.14, 0)}),
          "out")
    a.key(0.66, {"hips": (0, 500, 0), "chest": (0, 10, 0), **sweep_arm(110, lift=-72), "weapon@aim": (100, 8, 90),
                 "root": (0, -0.14, 0)}, "lin")
    a.key(0.95, merge(S, {"hips": (0, 528, 0)}))
    a.hit(0.32, 0.58)
    A.append(a)

    # --- charge attacks ------------------------------------------------------------------
    a = Anim("charge1", 0.9, S)  # anvil launcher
    a.key(0.2, merge(SLAMMED, {"weapon@aim": (0, 62, 0), "root": (0, -0.3, 0)}), "out")
    a.key(0.38, {"root": (0, 0.18, 0.12), "spine": (-20, 0, 0), "chest": (-10, 0, 0),
                 "upperarm_R": (-176, 0, -10), "forearm_R": (-8, 0, 0), "weapon@aim": (0, -126, 0),
                 "ikL": (1, 0.5, 0), "thigh_L": (-40, 0, 5), "shin_L": (40, 0, 0), "thigh_R": (10, 0, -5),
                 "shin_R": (20, 0, 0), "foot_L": (0, 0, 0), "foot_R": (-10, 0, 0)}, "snap")
    a.key(0.6, {}, "smooth")
    a.key(0.9, S)
    a.hit(0.36)
    A.append(a)

    a = Anim("charge2", 1.25, S)  # hammer storm: three advancing pounds
    a.key(0.12, merge(RAISED, LEGS_WIDE), "out")
    hits = []
    t = 0.12
    for i in range(3):
        a.key(t + 0.14, merge(SLAMMED, {"hips": (0, (-1) ** i * 18, 0)}), "snap")
        hits.append(t + 0.13)
        a.key(t + 0.32, merge(RAISED, LEGS_WIDE, {"hips": (0, 0, 0)}), "out")
        t += 0.32
    a.key(1.25, S)
    a.hit(*hits)
    A.append(a)

    a = Anim("charge3", 1.15, S)  # earthquake: leap and slam
    a.key(0.18, merge(GUARD, LEGS_SQUAT, {"root": (0, -0.3, 0), "spine": (24, 0, 0)}), "out")
    a.key(0.42, merge(RAISED, {"root": (0, 0.75, 0.25), "thigh_L": (-70, 0, 10), "shin_L": (100, 0, 0),
                               "thigh_R": (-30, 0, -10), "shin_R": (90, 0, 0)}), "out")
    a.key(0.6, merge(SLAMMED, {"root": (0, -0.32, 0.45), "spine": (38, 0, 0)}), "in")
    a.key(0.85, {}, "smooth")
    a.key(1.15, S)
    a.hit(0.6)
    A.append(a)

    a = Anim("charge4", 1.4, S)  # cyclone: hammer at arm's length, 3 spins
    a.key(0.12, merge(LEGS_WIDE, {"root": (0, -0.16, 0), "hips": (0, -40, 0), **sweep_arm(30, lift=-74),
                                  "weapon@aim": (-50, 4, 90), "ikL": (1, 0.4, 0)}), "out")
    a.key(1.15, {"hips": (0, 1040, 0), **sweep_arm(100, lift=-74), "weapon@aim": (95, 4, 90)}, "lin")
    a.key(1.4, merge(S, {"hips": (0, 1062, 0)}))
    a.hit(*[0.22 + 0.15 * i for i in range(6)])
    A.append(a)

    a = Anim("charge5", 1.35, S)  # forge breaker: long wind-up, huge eruption
    a.key(0.3, merge(RAISED, LEGS_WIDE, {"spine": (-20, 0, 0), "chest": (-10, 0, 0), "head": (-20, 0, 0),
                                         "root": (0, -0.05, -0.08)}), "out")
    a.key(0.66, merge(RAISED, LEGS_WIDE, {"spine": (-24, 0, 0), "chest": (-12, 0, 0), "head": (-24, 0, 0),
                                          "upperarm_R": (-176, 0, -12), "weapon@aim": (0, -135, 0)}), "smooth")
    a.key(0.8, merge(SLAMMED, {"root": (0, -0.34, 0.3), "spine": (40, 0, 0)}), "snap")
    a.key(1.05, {}, "smooth")
    a.key(1.35, S)
    a.hit(0.8)
    A.append(a)

    # --- musou: "Iron Tempest" ------------------------------------------------------------------
    a = Anim("musou", 2.9, S)
    a.key(0.15, merge(RAISED, LEGS_WIDE, {"head": (-25, 0, 0), "upperarm_L": (-140, 0, 40), "ikL": (0, 0.5, 0)}),
          "out")
    a.key(0.5, {}, "smooth")
    t = 0.5
    for i, yaw in enumerate((-40, 40, 0)):  # three slams: right, left, centre
        a.key(t + 0.08, merge(RAISED, LEGS_WIDE, {"hips": (0, yaw, 0), "ikL": (1, 0.55, 0)}), "out")
        a.key(t + 0.2, merge(SLAMMED, {"hips": (0, yaw, 0)}), "snap")
        t += 0.34
    a.key(1.6, merge(LEGS_WIDE, {"root": (0, -0.16, 0), "hips": (0, -40, 0), **sweep_arm(30, lift=-74),
                                 "weapon@aim": (-50, 4, 90), "ikL": (1, 0.4, 0)}), "out")
    a.key(2.1, {"hips": (0, 680, 0), **sweep_arm(100, lift=-74), "weapon@aim": (95, 4, 90)}, "lin")
    a.key(2.3, merge(RAISED, {"hips": (0, 720, 0), "root": (0, 0.9, 0.2), "thigh_L": (-70, 0, 10),
                              "shin_L": (100, 0, 0), "thigh_R": (-30, 0, -10), "shin_R": (90, 0, 0)}), "out")
    a.key(2.45, merge(SLAMMED, {"hips": (0, 720, 0), "root": (0, -0.35, 0.4), "spine": (40, 0, 0)}), "in")
    a.key(2.65, {}, "smooth")
    a.key(2.9, merge(S, {"hips": (0, 708, 0)}))
    a.hit(0.69, 1.03, 1.37, 1.72, 1.86, 2.0, 2.45)
    A.append(a)

    # --- movement & reactions --------------------------------------------------------------------
    a = Anim("dodge", 0.5, S)  # shoulder dive
    a.key(0.1, merge(GUARD, {"root": (0, -0.36, 0), "spine": (48, 0, 0), "chest": (12, 0, 0), "head": (-30, 0, 0),
                             "thigh_L": (-75, 0, 8), "shin_L": (110, 0, 0), "foot_L": (-30, 0, 0),
                             "thigh_R": (20, 0, -8), "shin_R": (90, 0, 0), "foot_R": (-20, 0, 0)}), "out")
    a.key(0.34, {}, "smooth")
    a.key(0.5, S)
    A.append(a)

    a = Anim("hit", 0.4, S)
    a.key(0.07, {"spine": (-14, 6, 0), "chest": (-10, 0, 6), "head": (-22, 0, 0), "root": (0, -0.08, -0.06)}, "snap")
    a.key(0.4, S)
    A.append(a)

    a = Anim("knockdown", 0.65, S)
    a.key(0.15, {"root": (0, -0.2, -0.2), "hips": (-30, 0, 0), "spine": (-10, 0, 0), "upperarm_L": (-60, 0, 60),
                 "upperarm_R": (-60, 0, -40), "thigh_L": (-40, 0, 10), "thigh_R": (-20, 0, -10),
                 "head": (20, 0, 0)}, "out")
    a.key(0.48, {"root": (0, -0.8, -0.55), "hips": (-88, 0, 0), "spine": (-5, 0, 0), "chest": (0, 0, 0),
                 "head": (15, 0, 0), "upperarm_L": (-20, 0, 70), "forearm_L": (-30, 0, 0),
                 "upperarm_R": (-20, 0, -40), "forearm_R": (-20, 0, 0), "weapon@aim": (-30, 70, 0),
                 "thigh_L": (-10, 0, 15), "shin_L": (20, 0, 0), "thigh_R": (-30, 0, -10),
                 "shin_R": (50, 0, 0), "foot_L": (0, 0, 0), "foot_R": (0, 0, 0)}, "in")
    a.key(0.65, {}, "smooth")
    A.append(a)

    a = Anim("getup", 0.75, S)
    A.append(a)

    a = Anim("death", 1.6, S)
    a.key(0.2, {"root": (0, -0.1, -0.1), "spine": (-20, 0, 0), "head": (-30, 0, 0), "upperarm_L": (-30, 0, 40),
                "upperarm_R": (-40, 0, -30)}, "out")
    a.key(0.6, {"root": (0, -0.5, 0.0), "hips": (10, 0, 0), "spine": (30, 0, 0), "head": (20, 0, 0),
                "thigh_L": (-80, 0, 10), "shin_L": (110, 0, 0), "thigh_R": (-70, 0, -10), "shin_R": (120, 0, 0),
                "foot_L": (-30, 0, 0), "foot_R": (-50, 0, 0), "upperarm_R": (10, 0, -20),
                "weapon@aim": (-30, 50, 0)}, "in")
    a.key(1.1, {"root": (0, -0.85, 0.45), "hips": (88, 0, 0), "spine": (0, 0, 0), "chest": (0, 0, 0),
                "head": (-10, 40, 0), "thigh_L": (0, 0, 10), "shin_L": (10, 0, 0), "thigh_R": (0, 0, -5),
                "shin_R": (30, 0, 0), "upperarm_L": (-150, 0, 20), "upperarm_R": (-160, 0, -20),
                "forearm_L": (0, 0, 0), "forearm_R": (0, 0, 0), "weapon@aim": (-60, 85, 0),
                "foot_L": (40, 0, 0), "foot_R": (40, 0, 0)}, "in")
    a.key(1.6, {}, "smooth")
    A.append(a)

    a = Anim("victory", 2.0, S, loop=True)
    pose = merge(RAISED, LEGS_NEUTRAL, {"hips": (0, 0, 0), "head": (-14, 0, 0), "thigh_L": (-6, 0, 10),
                                        "thigh_R": (4, 0, -10)})
    a.key(0.0, pose).key(2.0, pose)
    a.overlay(breathe_overlay(2.0, amt=3))
    A.append(a)
    fix_getup(A)
    return A


# ---------------------------------------------------------------------------
# New Directorate troops: flamethrower and sniper; prisoners for the convoy
# ---------------------------------------------------------------------------

def flame_wand(b: Body):
    o = weapon_origin(b)
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    b.box(W(0.0, 0, -0.03), (0.06, 0.12, 0.2), "gunmetal", "weapon", mat="metal")  # grip housing
    b.tube(W(-0.12), W(0.68), 0.032, 0.028, "steel_dark", "weapon", mat="metal", sides=6)
    b.tube(W(0.14, 0, -0.07), W(0.52, 0, -0.07), 0.048, 0.048, "yellow", "weapon", sides=8)  # igniter fuel
    b.tube(W(0.66), W(0.8), 0.045, 0.058, "black", "weapon", mat="metal", sides=8)  # nozzle
    b.tube(W(0.8), W(0.83), 0.032, 0.032, "glow_orange", "weapon", mat="glow", sides=8)  # pilot flame
    b.box(W(-0.16, 0, -0.04), (0.05, 0.1, 0.1), "black", "weapon")


def build_flamer():
    sk = make_skeleton()
    b = Body(sk)
    b.limbs("asbestos", "asbestos", "black", "asbestos_dark", "asbestos_dark", "black", arm_r=1.15, leg_r=1.15,
            boot_top=0.44)
    b.torso("asbestos", "asbestos", "asbestos_dark", width=1.12, depth=1.12)
    for s, sx in (("L", 1), ("R", -1)):
        b.box((0.1 * sx, 0.8, 0.0), (0.19, 0.26, 0.25), "asbestos", f"thigh_{s}")  # heavy suit skirt
    b.box((0, 1.03, 0), (0.36, 0.07, 0.24), "black", "spine")
    b.box((0, 1.36, 0.115), (0.2, 0.16, 0.02), "black", "chest")  # chest plate
    b.box((0, 1.36, 0.128), (0.08, 0.08, 0.01), "yellow", "chest")  # hazard mark
    # twin fuel tanks
    for sx in (1, -1):
        b.tube((0.09 * sx, 1.0, -0.19), (0.09 * sx, 1.52, -0.19), 0.085, 0.085, "barrel_red", "chest",
               mat="metal", sides=10)
        b.tube((0.09 * sx, 1.18, -0.19), (0.09 * sx, 1.23, -0.19), 0.088, 0.088, "yellow", "chest", sides=10)
        b.sphere((0.09 * sx, 1.53, -0.19), 0.085, "barrel_red", "chest", mat="metal", rings=3, segs=8)
    b.tube((0, 1.5, -0.19), (0, 1.58, -0.19), 0.02, 0.02, "steel", "chest", mat="metal", sides=5)
    b.tube((-0.09, 1.02, -0.2), (-0.2, 0.95, -0.05), 0.022, 0.022, "black", "chest", sides=6)  # hose
    b.tube((0.215, 1.33, 0), (0.22, 1.25, 0), 0.084, 0.08, "red", "upperarm_L", sides=7)
    # hooded mask with big round goggles
    b.neck_head("rubber", face=False)
    b.sphere((0, 1.71, -0.01), (0.13, 0.14, 0.135), "asbestos_dark", "head", rings=4, segs=9)  # hood
    for sx in (1, -1):
        b.tube((0.05 * sx, 1.705, 0.09), (0.054 * sx, 1.705, 0.135), 0.042, 0.042, "steel_dark", "head",
               mat="metal", sides=8)
        b.tube((0.054 * sx, 1.705, 0.134), (0.054 * sx, 1.705, 0.142), 0.032, 0.032, "glow_orange", "head",
               mat="glow", sides=8)
    b.tube((0, 1.61, 0.11), (0, 1.58, 0.19), 0.05, 0.052, "filter", "head", sides=8)
    flame_wand(b)
    return sk, b.g


def flamer_anims():
    A = [a for a in soldier_anims("rifle") if a.name != "shoot"]
    S = soldier_stance("rifle")
    aim = {"root": (0, -0.06, 0), "hips": (0, -25, 0), "spine": (6, 0, 0), "chest": (0, -10, 0),
           "neck": (0, 18, 0), "head": (0, 18, 0), "upperarm_R": (-20, 0, -45), "forearm_R": (-95, 0, 0),
           "weapon@aim": (25, 4, 0), "ikL": (1, 0.38, 0), **LEGS_WIDE}
    a = Anim("flame", 2.4, S)  # wind-up, then a sweeping 1.6 s spray
    a.key(0.45, aim, "smooth")
    a.key(1.25, merge(aim, {"hips": (0, -45, 0), "weapon@aim": (40, 6, 0)}), "smooth")
    a.key(2.05, merge(aim, {"hips": (0, -5, 0), "weapon@aim": (10, 6, 0)}), "smooth")
    a.key(2.4, S)
    A.append(a)
    return A


def sniper_rifle(b: Body):
    o = weapon_origin(b)
    W = lambda z, x=0.0, y=0.0: o + v3(x, y, z)
    b.box(W(-0.3, 0, -0.03), (0.045, 0.12, 0.34), "wood_dark", "weapon")  # stock
    b.box(W(0.08, 0, 0.0), (0.05, 0.07, 0.5), "wood_dark", "weapon")
    b.box(W(0.08, 0, 0.035), (0.03, 0.04, 0.22), "gunmetal", "weapon", mat="metal")
    b.tube(W(0.0, 0, 0.035), W(1.05, 0, 0.035), 0.012, 0.012, "gunmetal", "weapon", mat="metal", sides=5)
    b.tube(W(1.0, 0, 0.035), W(1.1, 0, 0.035), 0.02, 0.02, "black", "weapon", mat="metal", sides=6)  # muzzle brake
    b.tube(W(-0.02, 0, 0.1), W(0.3, 0, 0.1), 0.026, 0.026, "black", "weapon", mat="metal", sides=8)  # scope
    b.tube(W(0.29, 0, 0.1), W(0.31, 0, 0.1), 0.02, 0.02, "glow_red", "weapon", mat="glow", sides=8)
    b.box(W(-0.04, 0, -0.06), (0.02, 0.05, 0.04), "gunmetal", "weapon", mat="metal")


def build_sniper():
    sk = make_skeleton()
    b = Body(sk)
    b.limbs("camo", "camo", "black", "camo_dark", "camo_dark", "black", boot_top=0.42)
    b.torso("camo", "camo", "camo_dark")
    for s, sx in (("L", 1), ("R", -1)):  # long ghillie coat
        b.box((0.105 * sx, 0.68, 0.0), (0.2, 0.5, 0.26), "camo_dark", f"thigh_{s}", taper=(0.9, 0.95))
    b.box((0, 1.03, 0), (0.32, 0.06, 0.215), "black", "spine")
    b.box((0, 1.32, 0.0), (0.05, 0.45, 0.235), "black", "chest", rot=np.array(
        [[math.cos(0.6), -math.sin(0.6), 0], [math.sin(0.6), math.cos(0.6), 0], [0, 0, 1]]))
    for i in range(5):  # rag strips on the shoulders
        b.box((-0.16 + i * 0.08, 1.47, -0.06), (0.05, 0.12, 0.12), "camo_dark" if i % 2 else "olive_dark", "chest")
    b.tube((0.215, 1.33, 0), (0.22, 1.25, 0), 0.074, 0.07, "red", "upperarm_L", sides=7)
    b.neck_head("rubber", face=False)
    b.sphere((0, 1.67, 0.05), (0.09, 0.096, 0.08), "rubber", "head", rings=4, segs=8)
    b.tube((0.0, 1.70, 0.09), (0.0, 1.70, 0.14), 0.036, 0.036, "steel_dark", "head", mat="metal", sides=8)
    b.tube((0.0, 1.70, 0.139), (0.0, 1.70, 0.146), 0.028, 0.028, "glow_red", "head", mat="glow", sides=8)
    b.sphere((0, 1.73, -0.02), (0.13, 0.12, 0.14), "camo_dark", "head", rings=4, segs=9)  # hood
    b.box((0, 1.79, 0.1), (0.2, 0.02, 0.1), "camo_dark", "head")  # hood brim
    sniper_rifle(b)
    return sk, b.g


def build_prisoner(variant=0):
    sk = make_skeleton()
    b = Body(sk)
    b.limbs("stripe_grey", "skin" if variant == 0 else "skin_dark", "skin" if variant == 0 else "skin_dark",
            "stripe_grey", "stripe_grey", "brown_dark", arm_r=0.92, leg_r=0.92, boot_top=0.22)
    b.torso("stripe_white", "stripe_white", "stripe_grey", width=0.92)
    for i, y in enumerate((1.05, 1.17, 1.29, 1.41)):  # prison stripes
        b.box((0, y, 0), (0.34 if y < 1.25 else 0.37, 0.05, 0.23), "stripe_grey", "spine" if y < 1.25 else "chest")
    b.box((0, 1.36, 0.118), (0.08, 0.05, 0.005), "white", "chest")  # number patch
    b.box((0, 1.36, 0.12), (0.06, 0.02, 0.005), "black", "chest")
    b.neck_head("skin" if variant == 0 else "skin_dark")
    b.sphere((0, 1.72, -0.01), (0.1, 0.1, 0.11), "hair" if variant else "hair_grey", "head", rings=3, segs=8)
    b.box((0.0, 0.93, 0.07), (0.08, 0.04, 0.05), "rope", "hand_R")  # rope around the wrists
    return sk, b.g


def prisoner_anims():
    S = merge(LEGS_NEUTRAL, {"root": (0, -0.03, 0), "spine": (12, 0, 0), "chest": (4, 0, 0), "head": (24, 0, 0),
                             "upperarm_R": (-22, 0, 8), "forearm_R": (-75, 0, 0),
                             "upperarm_L": (-22, 0, -8), "forearm_L": (-75, 0, 0),
                             "thigh_L": (-4, 0, 3), "thigh_R": (2, 0, -3)})
    A = []
    a = Anim("idle", 2.6, S, loop=True)
    a.overlay(breathe_overlay(2.6, amt=2))
    A.append(a)
    a = Anim("run", 1.1, S, loop=True)  # slow, shuffling march
    a.overlay(run_overlay(1.1, amp=24, knee=40, bob=0.025, twist=4))
    A.append(a)
    a = Anim("cheer", 1.2, S, loop=True)
    up = {"upperarm_R": (-170, 0, -15), "forearm_R": (-10, 0, 0), "upperarm_L": (-150, 0, 35),
          "forearm_L": (-20, 0, 0), "spine": (-8, 0, 0), "head": (-20, 0, 0)}
    a.key(0.0, up).key(0.6, merge(up, {"upperarm_R": (-150, 0, -15), "upperarm_L": (-120, 0, 35)})).key(1.2, up)
    A.append(a)
    a = Anim("hit", 0.4, S)
    a.key(0.07, {"spine": (-10, 10, 0), "head": (-10, 0, 0), "root": (0, -0.05, -0.06)}, "snap")
    a.key(0.4, S)
    A.append(a)
    return A


# ---------------------------------------------------------------------------
# Civilians (the crowd of the ending) and the rope-pulling animation
# ---------------------------------------------------------------------------

def build_civilian(variant=0):
    """0: worker in a grey coat and flat cap, 1: woman in a long red coat with a headscarf,
    2: older man in a brown jacket."""
    sk = make_skeleton()
    b = Body(sk)
    if variant == 0:
        b.limbs("grey", "grey", "skin", "charcoal", "charcoal", "brown_dark", boot_top=0.3)
        b.torso("grey", "grey", "charcoal")
        b.box((0, 1.12, 0.0), (0.33, 0.42, 0.215), "grey", "spine", taper=(1.05, 1.0))  # coat skirt
        b.neck_head("skin")
        b.sphere((0, 1.77, 0.0), (0.115, 0.05, 0.12), "brown_dark", "head", rings=3, segs=9)  # flat cap
        b.box((0, 1.755, 0.11), (0.15, 0.015, 0.09), "brown_dark", "head")
        b.tube((0, 1.45, 0), (0, 1.53, 0.0), 0.085, 0.072, "red_dark", "neck", sides=8)  # scarf
    elif variant == 1:
        b.limbs("red_dark", "red_dark", "skin_pale", "charcoal", "charcoal", "black", arm_r=0.9, leg_r=0.86,
                boot_top=0.28)
        b.torso("red_dark", "red_dark", "red_dark", width=0.9, bust=True)
        b.box((0, 0.78, 0.0), (0.36, 0.5, 0.24), "red_dark", "hips", taper=(1.2, 1.1))  # long coat
        b.box((0, 1.02, 0.12), (0.05, 0.35, 0.01), "black", "spine")  # buttons strip
        b.neck_head("skin_pale", jaw=0.9)
        b.sphere((0, 1.72, -0.01), (0.112, 0.115, 0.122), "cream", "head", rings=4, segs=9)  # headscarf
        b.box((0, 1.6, -0.06), (0.08, 0.1, 0.06), "cream", "head")
    else:
        b.limbs("brown", "brown", "skin_dark", "olive_dark", "olive_dark", "brown_dark", boot_top=0.3)
        b.torso("brown", "cream", "olive_dark")
        b.box((0, 1.3, 0.0), (0.34, 0.34, 0.235), "brown", "chest", taper=(1.1, 0.95))  # jacket
        b.neck_head("skin_dark")
        b.sphere((0, 1.73, -0.01), (0.112, 0.1, 0.12), "hair_grey", "head", rings=4, segs=9)
        b.box((0, 1.62, 0.1), (0.12, 0.035, 0.03), "hair_grey", "head")  # moustache
    return sk, b.g


PULL = {"root": (0, -0.1, 0.06), "hips": (-14, 0, 0), "spine": (-12, 0, 0), "chest": (-6, 0, 0),
        "head": (14, 0, 0),
        "upperarm_R": (-36, 0, 10), "forearm_R": (-10, 0, 0), "upperarm_L": (-33, 0, -10), "forearm_L": (-12, 0, 0),
        "thigh_L": (-38, 0, 4), "shin_L": (22, 0, 0), "foot_L": (12, 0, 0),
        "thigh_R": (18, 0, -4), "shin_R": (30, 0, 0), "foot_R": (-20, 0, 0)}


def pull_anim():
    """Hauling on a rope: lean back, heave, recover (loops)."""
    a = Anim("pull", 1.3, PULL, loop=True)
    heave = merge(PULL, {"root": (0, -0.14, -0.08), "hips": (-24, 0, 0), "spine": (-20, 0, 0), "chest": (-10, 0, 0),
                         "head": (22, 0, 0), "upperarm_R": (-18, 0, 14), "forearm_R": (-42, 0, 0),
                         "upperarm_L": (-15, 0, -14), "forearm_L": (-45, 0, 0),
                         "thigh_L": (-44, 0, 4), "shin_L": (30, 0, 0), "thigh_R": (26, 0, -4), "shin_R": (38, 0, 0)})
    a.key(0.0, PULL).key(0.55, heave, "out").key(0.85, heave).key(1.3, PULL)
    return a


def civilian_anims():
    S = merge(LEGS_NEUTRAL, {"root": (0, -0.01, 0), "spine": (3, 0, 0), "head": (4, 0, 0),
                             "upperarm_R": (-6, 0, 10), "forearm_R": (-18, 0, 0),
                             "upperarm_L": (-6, 0, -10), "forearm_L": (-18, 0, 0),
                             "thigh_L": (-3, 0, 3), "thigh_R": (2, 0, -3)})
    A = []
    a = Anim("idle", 2.8, S, loop=True)
    a.overlay(breathe_overlay(2.8, amt=2))
    A.append(a)
    a = Anim("run", 0.8, S, loop=True)
    a.overlay(run_overlay(0.8, amp=34, knee=60, bob=0.035, twist=6))
    A.append(a)
    a = Anim("cheer", 1.1, S, loop=True)
    up = {"upperarm_R": (-168, 0, -15), "forearm_R": (-12, 0, 0), "upperarm_L": (-150, 0, 30),
          "forearm_L": (-25, 0, 0), "spine": (-8, 0, 0), "head": (-18, 0, 0), "root": (0, 0.0, 0)}
    a.key(0.0, up).key(0.55, merge(up, {"upperarm_R": (-140, 0, -15), "upperarm_L": (-120, 0, 30),
                                        "root": (0, 0.06, 0)})).key(1.1, up)
    A.append(a)
    A.append(pull_anim())
    return A
