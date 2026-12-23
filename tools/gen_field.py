"""Field props: the Directorate's machine-gun nest and the rebels' training yard.

    mg_nest         horseshoe of sandbags, open at the back (-Z), a low embrasure in the front middle;
                    loose bags, an ammunition crate and spent brass inside
    mg_gun          water-cooled machine gun on a low tripod behind a gun shield, the belt running into
                    its ammunition box. Origin on the ground right under the traverse pivot, firing +Z:
                    turning the node about Y traverses the gun. MG_* below give the muzzle, the grips
                    and where the gunner (tools/gen_recruits.py: mg_gunner, gun_idle / gun_fire) kneels.
    training_dummy  straw-stuffed sack on a post with crossbar arms, a dented regime helmet and a torn
                    regime armband, bound with rope, on a heavy wooden base (origin under the base)
    weapon_rack     timber rack with practice weapons leaning in it
    straw_bales     stacked bales of straw bound with twine

Built from the primitives of glb.py and the helpers of gen_props.py (collision boxes, sandbags).
"""
import math
import os
import random

import numpy as np

import gen_props as P
from gen_props import beam, bbox, collide, curve_tube, filled_sack, qbox, rivets, tessellation
from glb import Geo, euler_deg, normalize, rot_x, rot_y, rot_z, v3, write_static

# --- the machine gun (gun space: origin on the ground under the traverse pivot, firing +Z) -------------
MG_PIVOT_H = 0.5                  # top of the tripod head: the gun traverses about the vertical through it
MG_BORE_Y = 0.64                  # height of the bore
MG_MUZZLE = (0.0, MG_BORE_Y, 0.86)
MG_GRIP_X, MG_GRIP_Y, MG_GRIP_Z = 0.08, 0.6, -0.38   # the two spade grips (centres), at x = +-MG_GRIP_X
MG_GUNNER = (0.0, 0.0, -0.85)     # the kneeling gunner's origin (same heading as the gun)
# --- the nest (nest space: origin at the centre of the horseshoe, the front wall at +Z) -----------------
NEST_GUN = (0.0, 0.0, 0.42)       # where the gun's origin goes in the nest
NEST_R0, NEST_R1 = 1.07, 1.81     # inner and outer radius of the wall
NEST_OPEN = 118.0                 # the wall runs from -NEST_OPEN to +NEST_OPEN degrees (0 = +Z)
NEST_SLOT = 14.0                  # the embrasure spans +-NEST_SLOT degrees, two courses high


def _out(name):
    return os.path.join(P.OUT, name + ".glb")


# ---------------------------------------------------------------------------
# Machine-gun nest
# ---------------------------------------------------------------------------

def brass(g, rng, n, x0, x1, z0, z1, y=0.0):
    """Spent cartridge cases scattered on the ground: little brass tubes lying every which way."""
    for _ in range(n):
        p = v3(rng.uniform(x0, x1), y + 0.007, rng.uniform(z0, z1))
        a = rng.uniform(0, math.pi)
        d = v3(math.cos(a), rng.uniform(-0.1, 0.1), math.sin(a)) * 0.026
        g.tube(p - d, p + d, 0.0068, 0.006, "brass_shell", 0, "metal", sides=5, smooth=False)


def ammo_crate(g, c, yaw, rng, open_=False, w=0.56, d=0.3, h=0.3):
    """Wooden ammunition crate: planked box, dark corner battens, rope handles at the ends, a stencilled
    lot number; open ones show the belts coiled inside and the lid propped against the side."""
    R = euler_deg(0, yaw, 0)
    c = v3(c)
    g.push(R, c)
    bbox(g, (0, h / 2, 0), (w, h, d), "wood", "cloth", 0.012)
    for z in (-d / 2 - 0.004, d / 2 + 0.004):
        for y in (0.06, h - 0.05):
            qbox(g, (0, y, z), (w - 0.02, 0.012, 0.004), "wood_dark", "cloth", "zZ")
        qbox(g, (0.0, h * 0.55, z + np.sign(z) * 0.0005), (0.18, 0.06, 0.003), "black", "cloth", "zZ")
        P.sign_text(g, rng, 0.0, h * 0.55, z + np.sign(z) * 0.003, 0.15, 0.045, "cream", 3, "MG 2")
    for sx in (-1, 1):
        for sz in (-1, 1):
            g.rbox((sx * (w / 2 - 0.02), h / 2, sz * (d / 2 - 0.02)), (0.05, h + 0.006, 0.05), "wood_dark", 0, "cloth",
                   bevel=0.008)
        curve_tube(g, [(sx * (w / 2 + 0.005), h - 0.06, -0.06), (sx * (w / 2 + 0.035), h - 0.09, 0.0),
                       (sx * (w / 2 + 0.005), h - 0.06, 0.06)], 0.011, "rope", "cloth", sides=5)
    if open_:
        qbox(g, (0, h - 0.012, 0), (w - 0.04, 0.01, d - 0.04), "black", "cloth", "Y")
        for i in range(3):  # belt folds with brass rounds
            z = -d / 2 + 0.06 + i * 0.09
            g.rbox((0, h - 0.004, z), (w - 0.1, 0.018, 0.05), "army", 0, "cloth", bevel=0.006)
            for k in range(12):
                x = -w / 2 + 0.08 + k * (w - 0.16) / 11
                g.tube((x, h + 0.006, z - 0.03), (x, h + 0.006, z + 0.03), 0.0065, 0.0055, "brass_shell", 0, "metal",
                       sides=5, smooth=False)
        g.push(rot_x(math.radians(-72)), (0, 0.0, -d / 2 - 0.03))
        bbox(g, (0, h * 0.5, 0), (w, 0.03, d), "wood", "cloth", 0.008)  # lid leaning against the side
        g.pop()
    else:
        bbox(g, (0, h + 0.012, 0), (w + 0.01, 0.024, d + 0.01), "wood_dark", "cloth", 0.008)
    g.pop()


@tessellation(0.09, 8)
def mg_nest():
    g = Geo()
    rng = random.Random(41)
    L, W, H = 0.72, 0.38, 0.26
    cols = ["sandbag", "sandbag", "sandbag", "sandbag_dark", "sandbag_light", "khaki"]
    rc = (NEST_R0 + NEST_R1) / 2

    def put(a, rr, y, yaw_extra, length, course, tied, col=None):
        x, z = math.sin(a) * rr, math.cos(a) * rr
        R = euler_deg(rng.uniform(-3, 3), math.degrees(a) + yaw_extra + rng.uniform(-4, 4), rng.uniform(-3, 3))
        col = col or rng.choice(cols if course else ["sandbag_dark", "sandbag_dark", "sandbag", "dirt"])
        filled_sack(g, (x + rng.uniform(-0.02, 0.02), y + rng.uniform(-0.01, 0.01), z + rng.uniform(-0.02, 0.02)),
                    length, W, H, col, rng, rot=R, tied=tied, sag=0.03 if course == 3 else rng.uniform(0.0, 0.015))

    span = math.radians(NEST_OPEN)
    slot = math.radians(NEST_SLOT)
    for course in range(4):
        y = H * 0.5 + course * (H - 0.008)
        ends = math.radians(course * 3.0)  # each course a little shorter at the open ends
        if course % 2 == 0:  # stretchers: an outer and an inner row along the curve, joints staggered
            for rr, off in ((NEST_R1 - W * 0.52, 0.5 * (course // 2)), (NEST_R0 + W * 0.52, 0.25 + 0.5 * (course // 2))):
                n = max(2, int(round(2 * (span - ends) * rr / (L - 0.03))))
                step = 2 * (span - ends) / n
                for i in range(n):
                    a = -(span - ends) + step * (i + 0.5 + (off % 1.0) - 0.25)
                    if abs(a) > span - ends or (course >= 2 and abs(a) < slot + 0.1 * (course == 2)):
                        continue
                    put(a, rr, y, 0.0, L, course, 1 if i % 2 else -1)
        else:  # headers: across the wall, tied ends to the outside
            n = int(round(2 * (span - ends) * rc / (W + 0.012)))
            for i in range(n):
                a = -(span - ends) + 2 * (span - ends) * (i + 0.5) / n
                if course >= 2 and abs(a) < slot:
                    continue
                put(a, rc, y, 90.0, L * 1.03, course, -1)
    # the embrasure's cheeks: a header on end each side, its top sack draped into the gap
    for sx in (-1, 1):
        a = sx * (slot + 0.05)
        put(a, rc, H * 2.5 - 0.016, 90.0, L * 1.02, 3, -1, "sandbag_dark")
    # loose bags: two dropped inside against the wall, one fallen off the back outside, a burst one
    filled_sack(g, (-0.78, H * 0.45, -0.52), L, W, H * 0.9, "sandbag_light", rng, rot=euler_deg(0, 38, 8), tied=1)
    filled_sack(g, (0.86, H * 0.45, -0.18), L, W, H * 0.9, "sandbag", rng, rot=euler_deg(4, -64, -6), tied=-1)
    filled_sack(g, (1.62, H * 0.42, -1.5), L, W, H * 0.85, "sandbag_dark", rng, rot=euler_deg(0, 120, 5), tied=1)
    p = v3(-1.55, 0.0, -1.2)
    filled_sack(g, p + v3(0, 0.07, 0), L * 0.9, W * 1.1, H * 0.55, "sandbag_dark", rng, rot=euler_deg(0, 70, 4), tied=1)
    g.lathe(p + v3(0.2, 0.0, 0.1), (0, 1, 0), [(0.3, 0.0), (0.22, 0.04), (0.1, 0.07), (0.0, 0.075)], "sandbag", 0,
            "cloth", sides=9, caps=False, colors=["sandbag_dark", "sandbag", "sandbag_light"])
    # trodden earth floor, the ammunition: a closed crate on an open one, belts in it; brass everywhere
    g.lathe((0, 0.0, 0.0), (0, 1, 0), [(NEST_R0 + 0.05, 0.0), (NEST_R0 - 0.1, 0.012), (0.0, 0.016)], "dirt", 0,
            "stone", sides=24, caps=False)
    ammo_crate(g, (-0.66, 0.0, 0.02), 78, rng, open_=True)
    ammo_crate(g, (-0.7, 0.0, -0.4), 64, rng)
    ammo_crate(g, (-0.7, 0.31, -0.38), 58, rng, w=0.5, d=0.28, h=0.26)
    brass(g, rng, 46, -0.45, 0.45, NEST_GUN[2] - 0.55, NEST_GUN[2] + 0.2)
    brass(g, rng, 14, -0.9, 0.9, -0.9, 0.5)
    # a spare helmet dropped by the crates, lying on its side
    dented_helmet(g, (-0.28, 0.1, -0.74), tilt=(70, 30, 10), dent=(0.5, 0.8, -0.2))
    write_static(_out("mg_nest"), g)
    # collision: the wall in short straight pieces (axis-aligned boxes round the arc), the embrasure low
    boxes = []
    n = 16
    for i in range(n):
        a0 = -span + 2 * span * i / n
        a1 = a0 + 2 * span / n
        am = (a0 + a1) / 2
        pts = [(math.sin(a) * r, math.cos(a) * r) for a in (a0, a1) for r in (NEST_R0 + 0.06, NEST_R1 - 0.06)]
        xs, zs = [p_[0] for p_ in pts], [p_[1] for p_ in pts]
        cx, cz = (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2
        sx, sz = (max(xs) - min(xs)) * 0.86, (max(zs) - min(zs)) * 0.86
        if abs(am) < slot:
            continue
        boxes.append(((cx, 0.52, cz), (sx, 1.04, sz)))
    boxes.append(((0.0, 0.26, (NEST_R0 + NEST_R1) / 2), (2 * math.sin(slot) * NEST_R1 + 0.1, 0.52, NEST_R1 - NEST_R0)))
    collide("mg_nest", *boxes)


@tessellation(0.04, 16)
def mg_gun():
    g = Geo()
    rng = random.Random(42)
    by, h = MG_BORE_Y, MG_PIVOT_H
    # tripod: a heavy head on three tubular legs with spiked feet, a traversing arc between the front legs
    head = v3(0, h - 0.04, 0)
    g.lathe((0, h - 0.07, 0), (0, 1, 0), [(0.0, 0.0), (0.062, 0.0), (0.066, 0.012), (0.066, 0.05), (0.05, 0.07),
                                          (0.0, 0.07)], "gunmetal", 0, "metal", sides=12, caps=False)
    feet = [v3(0.44, 0.0, 0.4), v3(-0.44, 0.0, 0.4), v3(0.0, 0.0, -0.66)]
    for f in feet:
        top = head + normalize(f - head) * 0.05
        g.tube(top, f + v3(0, 0.03, 0), 0.024, 0.02, "gunmetal", 0, "metal", sides=8)
        g.tube(head + (f - head) * 0.5, head + (f - head) * 0.52, 0.03, 0.03, "steel_dark", 0, "metal", sides=8)
        g.rbox(f + v3(0, 0.012, 0), (0.09, 0.024, 0.11), "steel_dark", 0, "metal", bevel=0.006,
               rot=rot_y(math.atan2(f[0], f[2])))  # foot plate
        g.cone(f + v3(0, 0.005, 0), f + v3(0, -0.06, 0), 0.016, "steel_dark", 0, "metal", sides=5)
    arc = [head + (feet[1] - head) * 0.58 + v3(0, 0.02, 0)]
    for k in range(1, 6):
        a = math.radians(-40 + 80 * k / 6)
        arc.append(v3(math.sin(a) * 0.3, h * 0.42 + 0.02, 0.16 + math.cos(a) * 0.12))
    arc.append(head + (feet[0] - head) * 0.58 + v3(0, 0.02, 0))
    curve_tube(g, arc, 0.012, "steel_dark", "metal", sides=6)
    # elevating gear: a screw from the rear leg up to the back of the gun, with its handwheel
    g.tube((0, h * 0.62, -0.25), (0, by - 0.06, -0.24), 0.014, 0.014, "steel", 0, "metal", sides=8)
    g.lathe((0, h * 0.72, -0.25), (0, 1, 0), [(0.0, 0.0), (0.06, 0.0), (0.064, 0.008), (0.06, 0.016), (0.0, 0.016)],
            "steel_dark", 0, "metal", sides=12, caps=False)
    # cradle: a yoke from the head up to the trunnions on the sides of the receiver
    for sx in (-1, 1):
        g.rbox((sx * 0.078, (h + by) / 2 - 0.02, 0.0), (0.016, by - h + 0.06, 0.12), "gunmetal", 0, "metal",
               bevel=0.005)
        g.lathe((sx * 0.07, by - 0.03, 0.0), (sx, 0, 0), [(0.0, 0.0), (0.026, 0.0), (0.026, 0.024), (0.0, 0.024)],
                "steel", 0, "metal", sides=10, caps=False)
    g.rbox((0, h + 0.005, 0.0), (0.17, 0.03, 0.12), "gunmetal", 0, "metal", bevel=0.008)
    # receiver: a long box with its top cover, the crank handle on the right (-X), the feed block
    g.rbox((0, by - 0.005, -0.12), (0.13, 0.15, 0.38), "gunmetal", 0, "metal", bevel=0.014)
    g.rbox((0, by + 0.078, -0.13), (0.12, 0.02, 0.32), "steel_dark", 0, "metal", bevel=0.006)
    g.lathe((0, by + 0.09, -0.27), (1, 0, 0), [(0.012, -0.05), (0.012, 0.05)], "steel", 0, "metal", sides=8)  # hinge
    for z in (-0.25, -0.12, 0.01):
        rivets(g, [(0.066, by + 0.03, z), (0.066, by - 0.05, z), (-0.066, by + 0.03, z), (-0.066, by - 0.05, z)],
               (1, 0, 0), "steel", 0.008)
    g.push(rot_x(math.radians(-25)), (-0.082, by - 0.01, -0.16))
    g.rbox((0, 0, 0), (0.016, 0.03, 0.15), "steel", 0, "metal", bevel=0.005)  # crank handle lying back
    g.lathe((-0.012, 0.0, -0.07), (-1, 0, 0), [(0.0, 0.0), (0.014, 0.0), (0.014, 0.04), (0.0, 0.045)], "wood_dark", 0,
            "cloth", sides=8, caps=False)
    g.pop()
    g.rbox((0, by + 0.015, 0.02), (0.28, 0.06, 0.07), "gunmetal", 0, "metal", bevel=0.01)  # feed block
    g.rbox((0, by + 0.05, 0.02), (0.08, 0.02, 0.05), "steel_dark", 0, "metal", bevel=0.005)
    # spade grips and the thumb trigger at the back
    g.rbox((0, by - 0.04, -0.33), (0.2, 0.03, 0.04), "steel_dark", 0, "metal", bevel=0.008)
    for sx in (-1, 1):
        x = sx * MG_GRIP_X
        g.lathe((x, MG_GRIP_Y - 0.065, MG_GRIP_Z), (0, 1, 0),
                [(0.0, 0.0), (0.016, 0.0), (0.019, 0.02), (0.02, 0.065), (0.019, 0.11), (0.016, 0.13), (0.0, 0.13)],
                "wood_dark", 0, "cloth", sides=10, caps=False)
        g.lathe((x, MG_GRIP_Y + 0.062, MG_GRIP_Z), (0, 1, 0), [(0.0, 0.0), (0.019, 0.0), (0.019, 0.016), (0.0, 0.02)],
                "steel", 0, "metal", sides=10, caps=False)
        g.tube((x, MG_GRIP_Y - 0.07, MG_GRIP_Z), (sx * 0.05, by - 0.04, -0.33), 0.012, 0.012, "steel_dark", 0,
               "metal", sides=6)
    g.rbox((0, MG_GRIP_Y + 0.05, MG_GRIP_Z + 0.03), (0.07, 0.014, 0.05), "steel", 0, "metal", bevel=0.004)  # trigger
    # water jacket: a fluted steel tube round the barrel, its filler cap and the steam pipe
    prof = [(0.0, 0.0), (0.066, 0.0), (0.066, 0.02)]
    for k in range(13):
        z = 0.04 + k * 0.045
        prof += [(0.058, z), (0.062, z + 0.012), (0.062, z + 0.033), (0.058, z + 0.045)]
    prof += [(0.066, 0.64), (0.066, 0.66), (0.036, 0.67)]
    g.lathe((0, by, 0.06), (0, 0, 1), prof, "gunmetal", 0, "metal", sides=16, caps=False, crease=35)
    g.lathe((0, by + 0.06, 0.62), (0, 1, 0), [(0.0, 0.0), (0.018, 0.0), (0.02, 0.016), (0.0, 0.02)], "steel_dark", 0,
            "metal", sides=8, caps=False)
    g.rbox((0, by + 0.08, 0.62), (0.006, 0.03, 0.02), "steel", 0, "metal", bevel=0.002)  # front sight
    g.rbox((0, by + 0.11, -0.02), (0.05, 0.05, 0.008), "steel", 0, "metal", bevel=0.002)  # rear leaf sight
    g.rbox((0, by + 0.135, -0.02), (0.012, 0.01, 0.009), "steel_dark", 0, "metal", bevel=0.002)
    # muzzle booster and flash cone
    g.lathe((0, by, 0.73), (0, 0, 1), [(0.0, 0.0), (0.034, 0.0), (0.03, 0.03), (0.026, 0.1), (0.03, 0.12),
                                      (0.03, 0.13), (0.012, MG_MUZZLE[2] - 0.73)], "steel_dark", 0, "metal", sides=12,
            caps=False)
    g.lathe((0, by, MG_MUZZLE[2] - 0.002), (0, 0, 1), [(0.0, 0.0), (0.011, 0.0), (0.0, 0.002)], "black", 0, "metal",
            sides=8, caps=False)
    # gun shield: a steel plate round the jacket, bent back at the sides, a sighting slot and rivets
    sz, top, bot = 0.13, 0.95, 0.42
    shield = [(-0.31, 0.27, "steel_dark"), (-0.07, 0.07, "army"), (0.07, 0.31, "steel_dark")]
    for x0, x1, col in shield:
        for y0, y1 in ((bot, by - 0.075), (by + 0.075, top)) if x0 == -0.07 else ((bot, top),):
            g.rbox(((x0 + x1) / 2, (y0 + y1) / 2, sz), (x1 - x0 + 0.004, y1 - y0, 0.012), "army", 0, "metal",
                   bevel=0.004)
    for sx in (-1, 1):  # side wings bent back from the edges of the plate
        th = 0.55
        d = v3(sx * math.sin(th), 0, -math.cos(th))
        g.rbox(v3(sx * 0.305, (bot + top) / 2 - 0.015, sz) + d * 0.065, (0.13, top - bot - 0.05, 0.012), "army", 0,
               "metal", bevel=0.004, rot=rot_y(math.atan2(math.cos(th), sx * math.sin(th))))
    g.rbox((0.0, by + 0.21, sz - 0.002), (0.1, 0.022, 0.016), "black", 0, "metal", bevel=0.003)  # sighting slot
    qbox(g, (0, top - 0.005, sz), (0.62, 0.01, 0.014), "steel_dark", "metal")
    rivets(g, [(x, y, sz + 0.009) for x in (-0.26, -0.12, 0.12, 0.26) for y in (bot + 0.04, top - 0.04)], (0, 0, 1),
           "steel_dark", 0.01)
    # painted rust and chips on the shield
    for _ in range(9):
        x, y = rng.uniform(-0.28, 0.28), rng.uniform(bot + 0.03, top - 0.03)
        if abs(x) < 0.09 and abs(y - by) < 0.1:
            continue
        g.rbox((x, y, sz + 0.0075), (rng.uniform(0.02, 0.06), rng.uniform(0.01, 0.04), 0.002),
               rng.choice(["rust", "rust_dark", "steel"]), 0, "metal", bevel=0.0)
    g.rbox((0.17, 0.82, sz + 0.0075), (0.07, 0.06, 0.002), "white", 0, "metal", bevel=0.0)  # unit number plate
    g.rbox((0.17, 0.82, sz + 0.009), (0.03, 0.04, 0.002), "red", 0, "metal", bevel=0.0)
    # the belt: from its box on the right up into the feed block, the empty belt hanging out on the left
    box_c = v3(-0.4, 0.0, 0.04)
    g.push(rot_y(0.2), box_c)
    g.rbox((0, 0.12, 0), (0.16, 0.24, 0.3), "dark_green", 0, "metal", bevel=0.012)
    g.rbox((0, 0.245, 0), (0.17, 0.012, 0.31), "steel_dark", 0, "metal", bevel=0.004)
    g.rbox((0.0, 0.27, -0.12), (0.17, 0.05, 0.012), "dark_green", 0, "metal", bevel=0.004)  # lid hinged up
    g.lathe((0, 0.3, 0.0), (0, 0, 1), [(0.008, -0.05), (0.008, 0.05)], "black", 0, "cloth", sides=6)  # carry handle
    g.pop()
    path = [box_c + v3(0.0, 0.25, 0.02), box_c + v3(0.03, 0.4, 0.02), v3(-0.25, by + 0.06, 0.03),
            v3(-0.14, by + 0.02, 0.02)]
    pts = P.spline_path(path, step=0.022)
    for i in range(len(pts) - 1):
        a, b_ = v3(pts[i]), v3(pts[i + 1])
        d = normalize(b_ - a)
        side = v3(0, 0, 1)
        nrm = normalize(np.cross(d, side))
        c = (a + b_) / 2
        beam(g, a, b_, 0.05, 0.006, "army", "cloth", up=nrm, bevel=0)
        g.tube(c - side * 0.034 + nrm * 0.008, c + side * 0.034 + nrm * 0.008, 0.0062, 0.0052, "brass_shell", 0,
               "metal", sides=5, smooth=False)
    empty = [v3(0.14, by + 0.02, 0.02), v3(0.2, by - 0.02, 0.03), v3(0.23, by - 0.2, 0.06), v3(0.24, 0.18, 0.12),
             v3(0.3, 0.02, 0.2), v3(0.42, 0.006, 0.24)]
    pts = P.spline_path(empty, step=0.04)
    for i in range(len(pts) - 1):
        a, b_ = v3(pts[i]), v3(pts[i + 1])
        nrm = normalize(np.cross(normalize(b_ - a), v3(0, 0, 1)))
        beam(g, a, b_, 0.05, 0.005, "army_fold", "cloth", up=nrm, bevel=0)
    # condenser: a hose from the front of the jacket down to a water can beside the gun
    curve_tube(g, [(0.0, by - 0.06, 0.6), (0.05, by - 0.16, 0.6), (0.2, 0.25, 0.5), (0.36, 0.3, 0.32)], 0.013,
               "rubber", "cloth", sides=6)
    g.lathe((0.42, 0.0, 0.28), (0, 1, 0), [(0.0, 0.0), (0.1, 0.0), (0.105, 0.02), (0.105, 0.26), (0.08, 0.3),
                                          (0.03, 0.31), (0.03, 0.33), (0.0, 0.33)], "dark_green", 0, "metal", sides=14,
            caps=False, colors=["dark_green", "dark_green", "dark_green", "rust_dark", "steel_dark", "steel_dark",
                                "steel_dark"])
    write_static(_out("mg_gun"), g)
    collide("mg_gun", ((0.0, 0.45, 0.06), (0.74, 0.9, 1.3)))


# ---------------------------------------------------------------------------
# Training yard
# ---------------------------------------------------------------------------

def rope_ring(g, c, rx, rz, y_wob=0.0, r=0.011, axis="y", n=14, rng=None, power=2.0):
    """A loop of rope round something (a superellipse of `power`, to hug a lofted sack): a wobbly ring
    with the knot's tail."""
    pts = []
    for k in range(n + 1):
        a = 2 * math.pi * k / n
        w = y_wob * math.sin(3 * a + 0.7)
        ca, sa = math.cos(a), math.sin(a)
        ca, sa = math.copysign(abs(ca) ** (2 / power), ca), math.copysign(abs(sa) ** (2 / power), sa)
        if axis == "y":
            pts.append(v3(c) + v3(ca * rx, w, sa * rz))
        else:
            pts.append(v3(c) + v3(w, ca * rx, sa * rz))
    curve_tube(g, pts, r, "rope", "cloth", sides=5, caps=False)
    k = pts[3]
    curve_tube(g, [k, k + v3(0.01, -0.03, 0.02), k + v3(0.02, -0.07, 0.03)], r * 0.9, "rope", "cloth", sides=5)


def straw_tufts(g, rng, pts, length=0.08, spread=0.6, n=5):
    """Wisps of straw sticking out: thin three-sided spikes fanned round a direction."""
    for p, d in pts:
        d = normalize(v3(d))
        for _ in range(n):
            j = normalize(d + v3(rng.uniform(-spread, spread), rng.uniform(-spread, spread), rng.uniform(-spread, spread)))
            ln = length * rng.uniform(0.6, 1.3)
            g.cone(v3(p) + j * 0.005, v3(p) + j * ln, rng.uniform(0.004, 0.007),
                   rng.choice(["straw", "straw", "straw_dark"]), 0, "cloth", sides=3)


def dented_helmet(g, c, tilt=(0, 0, 0), dent=(0.6, 0.5, 0.6), color="steel_dark"):
    """The regime's steel helmet, tipped on the dummy's head, with a deep dent knocked into the dome
    and the badge half scraped off."""
    R = euler_deg(*tilt)
    prof = [(0.124, 0.004), (0.142, -0.012), (0.166, -0.026), (0.171, -0.02), (0.156, -0.002), (0.144, 0.024),
            (0.141, 0.062), (0.125, 0.1), (0.09, 0.128), (0.045, 0.141), (0.0, 0.144)]
    mats = g.mats["metal"]
    start = len(mats["pos"])
    g.push(R, c)
    g.lathe((0, 0, 0), (0, 1, 0), prof, color, 0, "metal", sides=20, caps=False)
    g.pop()
    dc = v3(c) + R @ (normalize(v3(dent)) * 0.15)
    dn = R @ normalize(v3(dent))
    for i in range(start, len(mats["pos"])):  # push the dome in round the dent, tilt the normals with it
        p = v3(mats["pos"][i])
        dist = float(np.linalg.norm(p - dc))
        if dist < 0.075:
            k = (1 - dist / 0.075) ** 2
            mats["pos"][i] = p - dn * 0.03 * k
            n = v3(mats["nrm"][i])
            mats["nrm"][i] = normalize(n + (p - dc) / max(dist, 1e-4) * 0.9 * k)
    n = R @ normalize(v3(0, 0.62, 1))
    F = np.column_stack([normalize(np.cross(R @ v3(0, 1, 0), n)), R @ v3(0, 1, 0), n])
    g.rbox(v3(c) + R @ v3(0, 0.076, 0.134), (0.04, 0.034, 0.006), "white", 0, "metal", bevel=0.002, rot=F)
    g.rbox(v3(c) + R @ v3(-0.006, 0.07, 0.137), (0.012, 0.016, 0.005), "red", 0, "metal", bevel=0.0015, rot=F)
    for k in range(3):  # scratches through the paint
        a = v3(c) + R @ v3(0.03 + k * 0.02, 0.09 - k * 0.012, 0.124)
        g.tube(a, a + R @ v3(0.04, -0.02, 0.01), 0.0022, 0.0018, "steel", 0, "metal", sides=3, smooth=False)


@tessellation(0.05, 14)
def training_dummy():
    g = Geo()
    rng = random.Random(51)
    # heavy base: two crossed beams with a block at the crossing, four braces up to the post, iron straps
    for yaw in (0, 90):
        R = rot_y(math.radians(yaw))
        g.rbox(R @ v3(0, 0.065, 0), (1.04, 0.13, 0.17) if yaw == 0 else (0.17, 0.13, 1.04),
               "wood_dark" if yaw else "wood", 0, "cloth", bevel=0.018)
    g.rbox((0, 0.18, 0), (0.26, 0.12, 0.26), "wood_dark", 0, "cloth", bevel=0.02)
    for a in range(4):
        d = v3(math.sin(a * math.pi / 2), 0, math.cos(a * math.pi / 2))
        beam(g, d * 0.44 + v3(0, 0.12, 0), d * 0.07 + v3(0, 0.56, 0), 0.07, 0.06, "wood", "cloth")
        rivets(g, [d * 0.44 + v3(0, 0.135, 0)], (0, 1, 0), "black", 0.016)
        g.rbox(d * 0.47 + v3(0, 0.066, 0), (0.06 if d[0] == 0 else 0.012, 0.135, 0.012 if d[0] == 0 else 0.06),
               "steel_dark", 0, "metal", bevel=0.003, rot=None)
    # the post, dark where hands have gripped it, and the crossbar arms through it
    g.rbox((0, 0.98, 0), (0.12, 1.62, 0.12), "wood", 0, "cloth", bevel=0.02)
    g.rbox((0, 0.42, 0.0), (0.126, 0.16, 0.126), "wood_dark", 0, "cloth", bevel=0.01)
    arm_y = 1.37
    g.rbox((0, arm_y, 0), (1.22, 0.075, 0.075), "wood", 0, "cloth", bevel=0.015)
    for x in (-0.06, 0.06):
        rivets(g, [(x, arm_y, 0.04)], (0, 0, 1), "black", 0.014)
    # the body: a sack stuffed with straw, bellied out round the post, bound with rope
    secs = [((0, 0.8, 0.0), 0.12, 0.11, 2.2), ((0, 0.86, 0.0), 0.2, 0.17, 2.6), ((0, 1.0, 0.01), 0.24, 0.2, 2.8),
            ((0, 1.18, 0.01), 0.235, 0.19, 2.8), ((0, 1.32, 0.0), 0.22, 0.17, 2.6), ((0, 1.45, 0.0), 0.17, 0.13, 2.4),
            ((0, 1.5, 0.0), 0.07, 0.07, 2.0)]
    g.loft(secs, "sandbag", 0, "cloth", sides=14, caps=None)
    for y, rx, rz, pw in ((0.88, 0.212, 0.18, 2.6), (1.12, 0.242, 0.198, 2.8), (1.42, 0.188, 0.144, 2.5)):
        rope_ring(g, (0, y, 0.0), rx + 0.004, rz + 0.004, 0.006, rng=rng, n=20, power=pw)
    # sabre cuts in the sacking, straw spilling out of them
    for (x, y), ang in (((0.08, 1.05), 0.6), ((-0.1, 1.26), -0.5), ((0.02, 0.95), -0.2)):
        z = 0.2 * math.sqrt(max(0.0, 1 - (x / 0.24) ** 2)) + 0.004
        d = v3(math.cos(ang), math.sin(ang), 0)
        g.tube(v3(x, y, z) - d * 0.06, v3(x, y, z) + d * 0.06, 0.007, 0.007, "black", 0, "cloth", sides=4,
               smooth=False, scale_u=0.4)
        straw_tufts(g, rng, [(v3(x, y, z) + d * t, (0, 0.2, 1)) for t in (-0.03, 0.0, 0.03)], 0.06, 0.5, 3)
    straw_tufts(g, rng, [(v3(math.cos(a) * 0.1, 0.8, math.sin(a) * 0.09), (math.cos(a), -1.2, math.sin(a)))
                         for a in np.linspace(0, 2 * math.pi, 7)[:-1]], 0.1, 0.4, 3)
    # arms: sacking wrapped round the crossbar ends and tied, straw poking out of the ends
    for sx in (-1, 1):
        x0, x1 = sx * 0.24, sx * 0.6
        g.loft([((x0, arm_y, 0), 0.05, 0.05, 2.0), ((x0 + sx * 0.04, arm_y, 0), 0.075, 0.07, 2.4),
                ((x1 - sx * 0.05, arm_y - 0.01, 0), 0.068, 0.064, 2.4), ((x1, arm_y - 0.01, 0), 0.05, 0.05, 2.0)],
               "sandbag_light" if sx > 0 else "sandbag", 0, "cloth", sides=10, side=(0, 1, 0), caps=None)
        for x in (x0 + sx * 0.06, x1 - sx * 0.07):
            rope_ring(g, (x, arm_y - 0.005, 0), 0.074, 0.07, 0.006, 0.009, axis="x")
        straw_tufts(g, rng, [(v3(x1, arm_y - 0.01, 0), (sx, -0.3, 0))], 0.09, 0.5, 7)
    # a torn regime armband on its left arm (+X): red with the white stripe, a flap hanging loose
    ax = 0.42
    g.lathe((ax, arm_y - 0.01, 0), (1, 0, 0), [(0.074, -0.035), (0.077, -0.03), (0.077, 0.03), (0.074, 0.035)], "red",
            0, "cloth", sides=12, caps=False)
    g.lathe((ax, arm_y - 0.01, 0), (1, 0, 0), [(0.0785, -0.008), (0.0785, 0.008)], "white", 0, "cloth", sides=12,
            caps=False)
    g.push(rot_z(math.radians(-8)) @ rot_x(math.radians(14)), (ax + 0.01, arm_y - 0.06, 0.055))
    g.rbox((0, -0.05, 0), (0.06, 0.1, 0.006), "red", 0, "cloth", bevel=0.002, taper=(0.7, 1.0))
    g.rbox((0, -0.05, 0.004), (0.016, 0.1, 0.004), "white", 0, "cloth", bevel=0.001)
    g.pop()
    # head: a smaller stuffed sack tied at the neck, cross-stitched eyes, the dented helmet tipped over it
    g.sphere((0, 1.66, 0.0), (0.12, 0.14, 0.115), "sandbag_light", 0, "cloth", rings=7, segs=14)
    rope_ring(g, (0, 1.535, 0), 0.07, 0.07, 0.004, 0.01)
    straw_tufts(g, rng, [(v3(0, 1.53, 0.0), (0, 0.1, 1)), (v3(0.03, 1.53, -0.05), (0.4, 0.2, -1))], 0.05, 0.6, 4)
    for sx in (-1, 1):
        c = v3(sx * 0.045, 1.67, 0.108)
        for d in (v3(1, 1, 0), v3(1, -1, 0)):
            d = normalize(d) * 0.018
            g.tube(c - d, c + d, 0.0045, 0.0045, "black", 0, "cloth", sides=4, smooth=False)
    g.tube((-0.04, 1.6, 0.112), (0.045, 1.61, 0.11), 0.004, 0.004, "red_dark", 0, "cloth", sides=4, smooth=False)
    dented_helmet(g, (0.0, 1.735, -0.005), tilt=(-6, 10, -12), dent=(-0.55, 0.7, 0.35))
    write_static(_out("training_dummy"), g)
    collide("training_dummy", ((0, 0.12, 0), (1.04, 0.24, 1.04)), ((0, 1.0, 0), (0.5, 1.6, 0.44)))


def practice_sabre(g, base, tip_dir, length=0.92, col="wood"):
    d = normalize(v3(tip_dir))
    side = normalize(np.cross(d, v3(0, 0, 1)))
    g.tube(base, base + d * 0.2, 0.017, 0.016, "leather", 0, "cloth", sides=8)
    F = np.column_stack([np.cross(side, d), side, d])
    g.rbox(base + d * 0.21, (0.022, 0.1, 0.022), "wood_dark", 0, "cloth", bevel=0.006, rot=F)  # cross guard
    g.rbox(base + d * (0.22 + (length - 0.22) / 2), (0.014, 0.04, length - 0.22), col, 0, "cloth", bevel=0.006,
           rot=F, taper=(1.0, 0.7))


@tessellation(0.05, 12)
def weapon_rack():
    g = Geo()
    rng = random.Random(52)
    W = 1.8
    # two trestle ends, a top rail with notches, a trough at the foot to stand the weapons in
    for sx in (-1, 1):
        x = sx * W / 2
        for sz in (-1, 1):
            beam(g, (x, 0.0, sz * 0.32), (x, 1.32, sz * 0.04), 0.08, 0.07, "wood", "cloth")
        beam(g, (x, 0.42, -0.24), (x, 0.42, 0.24), 0.06, 0.05, "wood_dark", "cloth")
        g.rbox((x, 1.33, 0.0), (0.1, 0.06, 0.16), "wood_dark", 0, "cloth", bevel=0.012)
    g.rbox((0, 1.25, -0.02), (W + 0.12, 0.07, 0.09), "wood", 0, "cloth", bevel=0.015)
    for k in range(9):  # notches in the rail
        x = -W / 2 + 0.2 + k * (W - 0.4) / 8
        qbox(g, (x, 1.29, 0.0), (0.045, 0.012, 0.094), "wood_dark", "cloth", "Yz")
    g.rbox((0, 0.1, 0.18), (W + 0.12, 0.08, 0.18), "wood_dark", 0, "cloth", bevel=0.015)
    qbox(g, (0, 0.142, 0.18), (W, 0.01, 0.12), "black", "cloth", "Y")
    rivets(g, [(sx * W / 2, y, 0.05) for sx in (-1, 1) for y in (1.25, 0.42)], (0, 0, 1), "black", 0.014)
    # what leans in it: practice sabres, quarterstaffs, a padded spear, an old rifle, a sledgehammer
    items = ["sabre", "staff", "sabre", "spear", "rifle", "sabre", "staff", "hammer", "sabre"]
    for k, kind in enumerate(items):
        x = -W / 2 + 0.2 + k * (W - 0.4) / 8
        foot = v3(x + rng.uniform(-0.03, 0.03), 0.15, 0.18)
        top = v3(x, 1.3, -0.01)
        d = normalize(top - foot)
        if kind == "sabre":
            practice_sabre(g, foot + v3(0, 0.02, 0), d, 1.0 + rng.uniform(-0.04, 0.04),
                           rng.choice(["wood", "wood_dark"]))
        elif kind == "staff":
            g.tube(foot, foot + d * 1.75, 0.02, 0.018, rng.choice(["wood", "brown"]), 0, "cloth", sides=8)
            for t in (0.4, 1.4):
                g.tube(foot + d * t, foot + d * (t + 0.12), 0.022, 0.022, "leather", 0, "cloth", sides=8)
        elif kind == "spear":
            g.tube(foot, foot + d * 1.8, 0.018, 0.017, "wood", 0, "cloth", sides=8)
            g.loft([(foot + d * 1.62, 0.03, 0.03), (foot + d * 1.7, 0.055, 0.05), (foot + d * 1.85, 0.05, 0.05),
                    (foot + d * 1.92, 0.02, 0.02)], "sandbag", 0, "cloth", sides=8, caps="round")
            rope_ring(g, foot + d * 1.66, 0.047, 0.047, 0.0, 0.007, n=10)
        elif kind == "rifle":
            g.rbox(foot + d * 0.16, (0.045, 0.12, 0.32), "wood_dark", 0, "cloth", bevel=0.012,
                   rot=np.column_stack([v3(1, 0, 0), np.cross(d, v3(1, 0, 0)), d]), taper=(1.0, 0.7))
            g.rbox(foot + d * 0.6, (0.04, 0.05, 0.56), "wood", 0, "cloth", bevel=0.01,
                   rot=np.column_stack([v3(1, 0, 0), np.cross(d, v3(1, 0, 0)), d]))
            g.tube(foot + d * 0.35 + np.cross(d, v3(1, 0, 0)) * -0.03, foot + d * 1.12 + np.cross(d, v3(1, 0, 0)) * -0.03,
                   0.011, 0.01, "gunmetal", 0, "metal", sides=8)
        else:  # sledgehammer standing head-down in the trough
            g.tube(foot + d * 0.08, foot + d * 0.95, 0.02, 0.018, "wood", 0, "cloth", sides=8)
            g.rbox(foot + d * 0.04, (0.2, 0.09, 0.09), "iron", 0, "metal", bevel=0.012,
                   rot=np.column_stack([v3(1, 0, 0), np.cross(d, v3(1, 0, 0)), d]))
    # a round practice shield leaning at the end, a rag hanging over the rail
    g.push(euler_deg(-16, -70, 0), (W / 2 + 0.14, 0.0, 0.2))
    g.lathe((0, 0.36, 0), (0, 0, 1), [(0.0, 0.0), (0.33, 0.0), (0.34, 0.01), (0.34, 0.04), (0.0, 0.05)], "wood", 0,
            "cloth", sides=18, caps=False)
    g.lathe((0, 0.36, 0.05), (0, 0, 1), [(0.0, 0.0), (0.07, 0.0), (0.06, 0.03), (0.0, 0.04)], "iron", 0, "metal",
            sides=12, caps=False)
    g.lathe((0, 0.36, 0.04), (0, 0, 1), [(0.3, 0.0), (0.33, 0.0), (0.33, 0.012), (0.3, 0.012)], "iron", 0, "metal",
            sides=18, caps=False)
    g.pop()
    g.rbox((-0.42, 1.16, 0.03), (0.22, 0.2, 0.012), "red_dark", 0, "cloth", bevel=0.004, taper=(1.1, 1.0))
    g.rbox((-0.42, 1.16, -0.07), (0.22, 0.2, 0.012), "red_dark", 0, "cloth", bevel=0.004)
    write_static(_out("weapon_rack"), g)
    collide("weapon_rack", ((0, 0.7, 0.04), (W + 0.2, 1.4, 0.68)))


def bale(g, c, yaw, rng, L=0.95, W=0.46, H=0.4, roll=0.0):
    """A bale of straw: a squarish block with rounded edges, its cut ends shaggy, the long sides ribbed
    by the press, two twine bindings; loose wisps standing out."""
    R = euler_deg(0, yaw, roll)
    g.push(R, c)
    col = rng.choice(["straw", "straw", "straw_dark"])
    g.rbox((0, 0, 0), (L, H, W), col, 0, "cloth", bevel=0.06)
    for k in range(int(L / 0.09)):  # press ribs across the top and sides
        x = -L / 2 + 0.06 + k * 0.09 + rng.uniform(-0.01, 0.01)
        g.rbox((x, 0.0, 0.0), (0.02, H + 0.004, W + 0.004), rng.choice(["straw_dark", "straw", "straw"]), 0,
               "cloth", bevel=0.012)
    for sx in (-1, 1):  # shaggy cut ends
        for _ in range(5):
            p = v3(sx * (L / 2 + 0.002), rng.uniform(-H / 2.6, H / 2.6), rng.uniform(-W / 2.6, W / 2.6))
            g.cone(p, p + v3(sx * rng.uniform(0.03, 0.06), rng.uniform(-0.02, 0.02), rng.uniform(-0.02, 0.02)),
                   rng.uniform(0.012, 0.022), rng.choice(["straw", "straw_dark"]), 0, "cloth", sides=4)
    for x in (-L * 0.26, L * 0.26):  # twine
        pts = [v3(x, H / 2 + 0.008, -W / 2 + 0.01), v3(x, H / 2 + 0.008, W / 2 - 0.01), v3(x, -H / 2 + 0.01, W / 2 + 0.008),
               v3(x, -H / 2 + 0.01, -W / 2 - 0.008), v3(x, H / 2 + 0.008, -W / 2 + 0.01)]
        for a, b_ in zip(pts, pts[1:]):
            g.tube(a, b_, 0.006, 0.006, "rope", 0, "cloth", sides=4, smooth=False)
    straw_tufts(g, rng, [(v3(rng.uniform(-L / 2.5, L / 2.5), H / 2, rng.uniform(-W / 3, W / 3)), (0, 1, 0))
                         for _ in range(3)], 0.07, 0.7, 3)
    g.pop()


@tessellation(0.06, 12)
def straw_bales():
    g = Geo()
    rng = random.Random(53)
    L, W, H = 0.95, 0.46, 0.4
    for i, x in enumerate((-0.5, 0.48)):  # two bales side by side, two across behind them, one on top
        bale(g, v3(x, H / 2, 0.26), rng.uniform(-3, 3), rng)
        bale(g, v3(x + 0.02, H / 2, -0.24), rng.uniform(-3, 3) + 180, rng)
    bale(g, v3(0.02, H * 1.5 + 0.01, 0.0), 88 + rng.uniform(-4, 4), rng)
    bale(g, v3(1.3, H / 2 - 0.02, 0.55), 64, rng, roll=4)  # one pulled off and dropped
    # loose straw trodden into the ground round the stack
    for _ in range(14):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(0.7, 1.4)
        p = v3(math.cos(a) * r * 1.2, 0.004, math.sin(a) * r * 0.8)
        d = v3(math.cos(a + rng.uniform(-1, 1)), 0.0, math.sin(a + rng.uniform(-1, 1)))
        g.tube(p - d * 0.06, p + d * 0.06, 0.006, 0.004, rng.choice(["straw", "straw_dark"]), 0, "cloth", sides=3,
               smooth=False)
    write_static(_out("straw_bales"), g)
    collide("straw_bales", ((0, H / 2, 0.01), (2.0, H, 0.98)), ((0.02, H * 1.5, 0.0), (0.5, H, 0.95)),
            ((1.3, H / 2, 0.55), (0.9, H, 0.8)))


def build_all():
    mg_nest()
    mg_gun()
    training_dummy()
    weapon_rack()
    straw_bales()
