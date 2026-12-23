"""Pickups that fallen regime soldiers drop (scripts/world/pickup.gd). Each one has to read at a glance
from the game camera, eight metres away and in the middle of a fight, so every model has one clear
silhouette and one strong colour - and real parts when you look closer.

    pickup_ration   heals: a canvas medic satchel with a green-cross patch on its flap, a crusty rye
                    loaf strapped on top, a rolled bandage with its loose end hanging and a felt-covered
                    canteen on the side
    pickup_supply   refills the sub-weapon pouch: an open wooden ammunition box on straw, three Molotov
                    bottles with rag wicks, a bundle of dynamite with a fuse and a red signal flare
    pickup_banner   fills the Fury gauge: a hand-held rebel banner - spear-tipped pole, crossbar with
                    brass knobs, a swallow-tailed red cloth with the three arrows, gold fringe and cords

Origin at the bottom centre of each model; pickup.gd floats and turns them. Built from the primitives of
glb.py and the helpers of gen_props.py.
"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw

import gen_props as P
import gen_textures as T
from gen_props import bbox, curve_tube, qbox, sign_text
from glb import Geo, normalize, rot_x, rot_y, rot_z, v3, write_static


def _out(name):
    return os.path.join(P.OUT, name + ".glb")


# --- the medic satchel (heal) ---------------------------------------------------------------------------

def _loaf(g, c, rx, ry, rz, rng):
    """Rye loaf: a domed oval with a darker base, three slashes across the crust and a dusting of flour."""
    g.sphere(c, (rx, ry, rz), "tan_hi", mat="cloth", rings=6, segs=14)
    g.sphere(v3(c) + v3(0, -ry * 0.35, 0), (rx * 0.98, ry * 0.7, rz * 0.98), "brown", mat="cloth", rings=5, segs=14)
    for k in (-1, 0, 1):  # slashes, following the dome
        x = c[0] + k * rx * 0.48
        h = ry * math.sqrt(max(0.0, 1.0 - (k * 0.48) ** 2))
        qbox(g, (x, c[1] + h - 0.004, c[2]), (0.014, 0.012, rz * 1.15), "brown_dark", "cloth",
             rot=rot_y(math.radians(28)) @ rot_z(-k * 0.42))
    for _ in range(14):  # flour
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(0.0, 0.8)
        x, z = math.cos(a) * r, math.sin(a) * r
        y = ry * math.sqrt(max(0.0, 1.0 - x * x - z * z))
        qbox(g, (c[0] + x * rx, c[1] + y + 0.001, c[2] + z * rz), (0.012, 0.004, 0.012), "cream", "cloth", "Y")


def satchel():
    g = Geo()
    rng = random.Random(11)
    W, H, D = 0.46, 0.3, 0.19
    # canvas body, slightly narrower at the top, with a leather-bound bottom and side gussets
    g.rbox((0, H / 2, 0), (W, H, D), "khaki", 0, "cloth", bevel=0.045, taper=(0.95, 0.9))
    g.rbox((0, 0.02, 0), (W * 0.98, 0.04, D * 0.97), "leather", 0, "cloth", bevel=0.015)
    for sx in (-1, 1):
        qbox(g, (sx * (W / 2 + 0.001), H * 0.48, 0), (0.004, H * 0.8, 0.012), "khaki_fold", "cloth", "xX")
    # the flap: over the top and two thirds down the front, its lower edge rounded off, leather piping
    g.rbox((0, H + 0.006, 0.004), (W * 0.97, 0.022, D + 0.02), "olive", 0, "cloth", bevel=0.01)
    zf = D / 2 + 0.013
    g.rbox((0, H - 0.085, zf), (W * 0.97, 0.19, 0.02), "olive", 0, "cloth", bevel=0.012)
    g.rbox((0, H - 0.19, zf), (W * 0.72, 0.04, 0.02), "olive", 0, "cloth", bevel=0.014)
    curve_tube(g, [(-W * 0.485, H + 0.004, zf + 0.008), (-W * 0.485, H - 0.17, zf + 0.008),
                   (-W * 0.36, H - 0.205, zf + 0.008), (W * 0.36, H - 0.205, zf + 0.008),
                   (W * 0.485, H - 0.17, zf + 0.008), (W * 0.485, H + 0.004, zf + 0.008)],
               0.006, "leather", "cloth", sides=6)
    # the patch: a white disc with a green cross, stitched on
    py = H - 0.075
    g.tube((0, py, zf + 0.009), (0, py, zf + 0.016), 0.068, 0.068, "white", 0, "cloth", sides=20)
    qbox(g, (0, py, zf + 0.019), (0.092, 0.03, 0.006), "green", "cloth")
    qbox(g, (0, py, zf + 0.019), (0.03, 0.092, 0.006), "green", "cloth")
    # two straps from the flap down to brass buckles on the body
    for sx in (-1, 1):
        x = sx * 0.155
        qbox(g, (x, H - 0.16, zf + 0.012), (0.036, 0.15, 0.006), "leather", "cloth")
        qbox(g, (x, 0.12, D / 2 + 0.004), (0.036, 0.13, 0.006), "leather", "cloth")
        y = 0.19
        for dx, dy, w, h in ((-0.026, 0, 0.008, 0.05), (0.026, 0, 0.008, 0.05), (0, 0.021, 0.06, 0.008),
                             (0, -0.021, 0.06, 0.008), (0, 0, 0.006, 0.05)):
            qbox(g, (x + dx, y + dy, D / 2 + 0.012), (w, h, 0.008), "gold", "metal")
    # the shoulder strap: up from rings on both sides, over the top
    for sx in (-1, 1):
        g.tube((sx * (W / 2 + 0.006), H * 0.78, -0.012), (sx * (W / 2 + 0.006), H * 0.78, 0.012), 0.016, 0.016,
               "gold", 0, "metal", sides=10)
    curve_tube(g, [(-W / 2 - 0.006, H * 0.8, 0), (-W / 2 - 0.02, H + 0.08, 0), (-0.14, H + 0.2, -0.02),
                   (0.0, H + 0.23, -0.03), (0.14, H + 0.2, -0.02), (W / 2 + 0.02, H + 0.08, 0),
                   (W / 2 + 0.006, H * 0.8, 0)], 0.011, "olive_dark", "cloth", sides=6)
    # the loaf, strapped on top
    _loaf(g, (-0.06, H + 0.07, -0.005), 0.15, 0.062, 0.085, rng)
    curve_tube(g, [(-0.02, H + 0.015, D / 2 + 0.012), (-0.02, H + 0.11, 0.05), (-0.02, H + 0.135, 0.0),
                   (-0.02, H + 0.11, -0.05), (-0.02, H + 0.015, -D / 2 - 0.012)], 0.007, "leather", "cloth", sides=6)
    # the bandage roll beside it, its loose end hanging down the back
    bx, by = 0.15, H + 0.05
    g.tube((bx, by, -0.06), (bx, by, 0.06), 0.042, 0.042, "white", 0, "cloth", sides=16)
    for z in (-0.061, 0.061):
        g.tube((bx, by, z), (bx, by, z + (0.001 if z > 0 else -0.001)), 0.03, 0.03, "cream", 0, "cloth", sides=14,
               caps=True)
        g.tube((bx, by, z), (bx, by, z + (0.002 if z > 0 else -0.002)), 0.012, 0.012, "khaki", 0, "cloth",
               sides=10)
    curve_tube(g, [(bx + 0.035, by + 0.02, -0.0), (bx + 0.05, by - 0.03, -0.02), (bx + 0.06, by - 0.12, -0.04),
                   (bx + 0.065, by - 0.2, -0.05)], 0.008, "white", "cloth", sides=4)
    # the canteen hanging on the right side: felt cover, steel neck and cap on a chain
    cx = W / 2 + 0.06
    g.rbox((W / 2 + 0.012, H * 0.62, 0), (0.024, 0.05, 0.05), "olive_dark", 0, "cloth", bevel=0.008)
    g.sphere((cx, 0.15, 0.0), (0.05, 0.1, 0.075), "army", mat="cloth", rings=6, segs=14)
    g.tube((cx, 0.24, 0.0), (cx, 0.275, 0.0), 0.017, 0.015, "steel_dark", 0, "metal", sides=10)
    g.tube((cx, 0.275, 0.0), (cx, 0.295, 0.0), 0.021, 0.021, "steel", 0, "metal", sides=10)
    curve_tube(g, [(cx, 0.29, 0.018), (cx - 0.02, 0.27, 0.05), (cx - 0.04, 0.21, 0.06)], 0.003, "steel", "metal")
    qbox(g, (cx, 0.15, 0.0), (0.104, 0.012, 0.154), "olive_dark", "cloth")   # the cover's seam
    write_static(_out("pickup_ration"), g)


# --- the supply box (sub-weapons) ----------------------------------------------------------------------

def _bottle(g, base, col, rng, lean=(0.0, 0.0)):
    """A Molotov: a squat glass bottle, a rag stuffed in its neck and a strip of it tied round the shoulder."""
    prof = [(0.0, 0.0), (0.038, 0.0), (0.042, 0.008), (0.042, 0.13), (0.037, 0.155), (0.017, 0.185),
            (0.014, 0.235), (0.017, 0.24), (0.017, 0.25), (0.0, 0.25)]
    R = rot_x(lean[0]) @ rot_z(lean[1])
    g.push(R, base)
    g.lathe((0, 0, 0), (0, 1, 0), prof, col, 0, "glass", sides=14)
    g.lathe((0, 0.002, 0), (0, 1, 0), [(0.0, 0.0), (0.04, 0.0), (0.04, 0.09), (0.0, 0.09)], "brown_dark", 0,
            "glass", sides=12)   # what is in it
    g.tube((0, 0.236, 0), (0, 0.29, 0), 0.016, 0.012, "cream", 0, "cloth", sides=8)
    rag = rng.choice(["red_dark", "cream", "khaki"])
    curve_tube(g, [(0.0, 0.285, 0.0), (0.02, 0.29, 0.01), (0.035, 0.25, 0.02), (0.04, 0.2, 0.025)], 0.008,
               rag, "cloth", sides=4)
    g.tube((0, 0.16, 0), (0, 0.175, 0), 0.034, 0.03, rag, 0, "cloth", sides=12)
    g.pop()


def supply_box():
    g = Geo()
    rng = random.Random(23)
    W, H, D, t = 0.58, 0.24, 0.38, 0.024
    qbox(g, (0, H / 2, 0), (W - 0.01, H - 0.01, D - 0.01), "brown_dark", "cloth")   # shows in the plank gaps
    # front and back walls, two planks each; side walls; corner posts
    for sz in (-1, 1):
        for k, y in enumerate((0.06, 0.18)):
            col = rng.choice(["wood", "wood", "wood_dark"])
            bbox(g, (0, y, sz * (D / 2 - t / 2)), (W - 0.05, 0.114, t), col, "cloth", 0.006)
    for sx in (-1, 1):
        for y in (0.06, 0.18):
            bbox(g, (sx * (W / 2 - t / 2), y, 0), (t, 0.114, D - 0.05), rng.choice(["wood", "wood_dark"]), "cloth",
                 0.006)
        for sz in (-1, 1):
            g.rbox((sx * (W / 2 - 0.022), H / 2, sz * (D / 2 - 0.022)), (0.046, H + 0.004, 0.046), "wood_dark",
                   0, "cloth", bevel=0.008)
        # rope handle through two cleats
        for z in (-0.08, 0.08):
            g.rbox((sx * (W / 2 + 0.008), 0.17, z), (0.02, 0.04, 0.04), "wood_dark", 0, "cloth", bevel=0.006)
        curve_tube(g, [(sx * (W / 2 + 0.02), 0.17, -0.08), (sx * (W / 2 + 0.05), 0.13, -0.04),
                       (sx * (W / 2 + 0.055), 0.12, 0.0), (sx * (W / 2 + 0.05), 0.13, 0.04),
                       (sx * (W / 2 + 0.02), 0.17, 0.08)], 0.009, "rope", "cloth", sides=6)
    # two steel bands round the box
    for x in (-0.17, 0.17):
        for sz in (-1, 1):
            qbox(g, (x, H / 2, sz * (D / 2 + 0.002)), (0.03, H, 0.004), "steel_dark", "metal", "zZ")
    # stencils on the front: a lot number and a red band
    qbox(g, (0, 0.05, D / 2 + 0.002), (W - 0.06, 0.03, 0.002), "red_dark", "cloth", "Z")
    sign_text(g, rng, -0.06, 0.15, D / 2 - 0.002, 0.3, 0.07, "black", 5, "SUPPLY")
    sign_text(g, rng, 0.18, 0.15, D / 2 - 0.002, 0.1, 0.05, "black", 2, "24")
    # the lid, thrown open on its hinges and leaning back
    g.push(rot_x(-1.95), (0, H + 0.01, -D / 2 - 0.01))   # turned ~112 degrees about the hinge line
    for k in range(3):
        bbox(g, (-W / 2 + 0.025 + (k + 0.5) * (W - 0.05) / 3, 0.012, D / 2), ((W - 0.05) / 3 - 0.006, 0.024, D),
             rng.choice(["wood", "wood_dark", "wood"]), "cloth", 0.006)
    for z in (0.06, D - 0.06):
        g.rbox((0, -0.008, z), (W - 0.04, 0.02, 0.05), "wood_dark", 0, "cloth", bevel=0.006)
    qbox(g, (0, -0.02, D / 2), (0.05, 0.002, 0.2), "black", "cloth", "y")   # painted arrow inside the lid
    g.tri(v3(-0.07, -0.0205, D / 2 + 0.08), v3(0.07, -0.0205, D / 2 + 0.08), v3(0, -0.0205, D / 2 + 0.17),
          "black", 0, "cloth")
    g.pop()
    for sx in (-1, 1):  # hinges
        g.tube((sx * 0.18 - 0.03, H + 0.005, -D / 2 - 0.006), (sx * 0.18 + 0.03, H + 0.005, -D / 2 - 0.006), 0.009,
               0.009, "steel_dark", 0, "metal", sides=8)
    # straw bedding, poking up between the things
    qbox(g, (0, H - 0.05, 0), (W - 0.05, 0.02, D - 0.05), "straw_dark", "cloth", "Y")
    for _ in range(70):
        x, z = rng.uniform(-W / 2 + 0.04, W / 2 - 0.04), rng.uniform(-D / 2 + 0.04, D / 2 - 0.04)
        qbox(g, (x, H - 0.04 + rng.uniform(0, 0.025), z), (0.006, 0.006, rng.uniform(0.05, 0.11)),
             rng.choice(["straw", "straw", "straw_dark"]), "cloth", "xXyY",
             rot=rot_y(rng.uniform(0, math.pi)) @ rot_x(rng.uniform(-0.6, 0.6)))
    # three Molotovs standing in the back half
    for (x, z), col in zip(((-0.16, -0.08), (-0.06, -0.1), (0.05, -0.07)), ("dark_green", "brown_dark", "water")):
        _bottle(g, (x, 0.05, z), col, rng, lean=(rng.uniform(-0.12, 0.04), rng.uniform(-0.1, 0.1)))
    # a bundle of four sticks of dynamite across the front, tied with twine, the fuse curling out
    g.push(rot_y(0.18) @ rot_z(0.05), (-0.02, H - 0.005, 0.07))
    for dy in (-0.021, 0.021):
        for dz in (-0.021, 0.021):
            g.capsule((-0.11, dy, dz), (0.11, dy, dz), 0.02, 0.02, "barrel_red", 0, "cloth", sides=10, rings=2)
            g.tube((0.112, dy, dz), (0.118, dy, dz), 0.012, 0.012, "sandbag_light", 0, "cloth", sides=8)
    for x in (-0.06, 0.06):
        g.tube((x - 0.01, 0, 0), (x + 0.01, 0, 0), 0.046, 0.046, "rope", 0, "cloth", sides=12)
    curve_tube(g, [(0.118, 0.021, 0.021), (0.15, 0.04, 0.03), (0.17, 0.08, 0.0), (0.15, 0.1, -0.04),
                   (0.12, 0.09, -0.06)], 0.005, "black", "cloth", sides=6)
    g.pop()
    # a red signal flare lying on the straw at the right, cap and striker end
    g.push(rot_y(-0.5), (0.17, H - 0.01, -0.03))
    g.tube((0, 0, -0.11), (0, 0, 0.11), 0.02, 0.02, "red_bright", 0, "cloth", sides=12)
    g.tube((0, 0, 0.11), (0, 0, 0.14), 0.022, 0.022, "black", 0, "cloth", sides=12)
    g.tube((0, 0, -0.06), (0, 0, -0.02), 0.0205, 0.0205, "white", 0, "cloth", sides=12, caps=False)
    g.pop()
    write_static(_out("pickup_supply"), g)


# --- the rebel banner (Fury) ---------------------------------------------------------------------------

def banner_texture(w=256, h=384):
    img = Image.new("RGBA", (w, h), T.REBEL_RED + (255,))
    d = ImageDraw.Draw(img)
    gold = (214, 170, 70, 255)
    d.rectangle([0, 0, w, 26], fill=(130, 16, 20, 255))          # the sleeve round the crossbar
    for inset, wd in ((14, 5), (24, 2)):                          # gold borders
        d.rectangle([inset, 34 + inset - 14, w - inset, h + 40], outline=gold, width=wd)
    T.draw_three_arrows(d, w * 0.5, h * 0.4, w * 0.62)
    return T.grunge(img, 0.2, 9)


def banner():
    g = Geo()
    rng = random.Random(31)
    top, x0, x1 = 1.2, -0.3, 0.3
    # the pole: brass ferrule at the foot, a collar under the crossbar, the spear point and ball on top
    g.tube((0, 0.0, 0), (0, 1.36, 0), 0.02, 0.017, "wood_dark", 0, "cloth", sides=10)
    g.tube((0, 0.0, 0), (0, 0.07, 0), 0.024, 0.022, "gold", 0, "metal", sides=10)
    g.tube((0, top - 0.03, 0), (0, top + 0.03, 0), 0.022, 0.022, "gold", 0, "metal", sides=10)
    g.sphere((0, 1.385, 0), 0.032, "gold", mat="metal", rings=5, segs=12)
    g.blade((0, 1.41, 0), (0, 1.56, 0), 0.07, 0.014, "gold", 0, "metal", width_dir=(1, 0, 0), tip_len=0.09)
    qbox(g, (0, 1.425, 0), (0.08, 0.016, 0.02), "gold", "metal")
    # the crossbar in front of the pole, brass knobs at its ends; the cloth's sleeve wraps it
    zb = 0.03
    g.tube((x0 - 0.03, top, zb), (x1 + 0.03, top, zb), 0.011, 0.011, "wood_dark", 0, "cloth", sides=8)
    for x in (x0 - 0.04, x1 + 0.04):
        g.sphere((x, top, zb), 0.021, "gold", mat="metal", rings=4, segs=10)
    g.tube((x0, top, zb), (x1, top, zb), 0.019, 0.019, "red_dark", 0, "cloth", sides=10)
    # the cloth: hangs from the sleeve with a soft ripple, cut to a swallow tail at the bottom
    nu, nv = 10, 14
    bottom = lambda u: 0.5 + 0.11 * (1.0 - abs(2.0 * u - 1.0))
    def pos(u, v):
        x = x0 + (x1 - x0) * u
        y = top - 0.012 - v * (top - 0.012 - bottom(u))
        z = zb + 0.006 + (0.022 * math.sin(u * math.pi * 2.6 + v * 1.4) + 0.012 * math.sin(v * math.pi * 1.7 + 0.5)) \
            * (0.25 + 0.75 * v)
        return v3(x, y, z)
    grid = [[pos(i / nu, j / nv) for i in range(nu + 1)] for j in range(nv + 1)]
    def nrm(i, j):
        du = grid[j][min(i + 1, nu)] - grid[j][max(i - 1, 0)]
        dv = grid[min(j + 1, nv)][i] - grid[max(j - 1, 0)][i]
        return normalize(np.cross(du, dv) * -1.0)
    norms = [[nrm(i, j) for i in range(nu + 1)] for j in range(nv + 1)]
    for j in range(nv):
        for i in range(nu):
            q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            pts = [grid[b][a] for a, b in q]
            uvs = [(a / nu, 0.07 + 0.93 * b / nv) for a, b in q]
            g.poly(list(reversed(pts)), None, 0, "flag", uvs=list(reversed(uvs)),
                   normals=[norms[b][a] for a, b in reversed(q)])
    # gold fringe along the swallow tail, a tassel on each point
    for side in (0, 1):
        for k in range(7):
            u = (k + 0.5) / 7 * 0.5 + side * 0.5
            p = pos(u, 1.0)
            qbox(g, (p[0], p[1] - 0.022, p[2]), (0.012, 0.044, 0.005), "gold", "cloth")
    for u in (0.0, 1.0):
        p = pos(u, 1.0)
        g.cone((p[0], p[1] - 0.01, p[2]), (p[0], p[1] - 0.09, p[2]), 0.02, "gold", 0, "cloth", sides=8)
    # gold cords from the crossbar ends, tasselled
    for sx in (-1, 1):
        a = v3(sx * (x1 + 0.025), top - 0.01, zb)
        curve_tube(g, [a, a + v3(sx * 0.01, -0.12, 0.01), a + v3(sx * 0.02, -0.26, 0.02)], 0.005, "gold", "cloth",
                   sides=5)
        g.sphere(a + v3(sx * 0.02, -0.27, 0.02), 0.012, "gold", mat="cloth", rings=3, segs=8)
        g.cone(a + v3(sx * 0.02, -0.275, 0.02), a + v3(sx * 0.02, -0.34, 0.02), 0.016, "gold", 0, "cloth", sides=8)
    write_static(_out("pickup_banner"), g, textures={"flag": T.png_bytes(banner_texture())})


def build_all():
    satchel()
    supply_box()
    banner()


if __name__ == "__main__":
    import sys
    P.OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "assets", "models")
    build_all()
    print("pickups written")
