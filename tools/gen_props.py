"""Static world props: buildings, the Ministry, walls, the dictator statue,
"""
import json
import math
import os
import random

import numpy as np

from glb import Geo, euler_deg, v3, write_static

META = {}


def collide(name, *boxes):
    """Register collision boxes: (center xyz, size xyz)."""
    META[name] = {"boxes": [{"c": [round(float(x), 3) for x in c], "s": [round(float(x), 3) for x in s]}
                            for c, s in boxes]}


def windows_on_face(g: Geo, origin, right, up, normal, width, height, floors, cols, rng,
                    wall="concrete", lit_chance=0.18, ground_floor=None, frame="concrete_dark",
                    win_w=1.1, win_h=1.4, sill=0.9, dark=None):
    """Grid of inset windows on a building face. Dark panes go into dark[0] / dark[1] (separate mesh
    nodes "win_a" / "win_b") so the game can light them up when the district is liberated."""
    origin, right, up, normal = v3(origin), v3(right), v3(up), v3(normal)
    fh = height / floors
    cw = width / cols
    R = np.column_stack([right, up, normal])
    for f in range(floors):
        if ground_floor is not None and f == 0:
            continue
        for c in range(cols):
            cx = (c + 0.5) * cw
            cy = f * fh + sill + win_h / 2
            center = origin + right * cx + up * cy
            g.box(center + normal * 0.02, (win_w + 0.24, win_h + 0.24, 0.12), frame, 0, "stone", rot=R)
            lit = rng.random() < lit_chance * 0.45  # curfew: most windows are dark until liberation
            if lit:
                g.box(center + normal * 0.07, (win_w, win_h, 0.06), "glow_window", 0, "glow", rot=R)
            else:
                tgt = g if dark is None else dark[0 if rng.random() < 0.62 else 1]
                tgt.box(center + normal * 0.07, (win_w, win_h, 0.06), "window", 0, "metal", rot=R)
            g.box(center + normal * 0.11, (0.08, win_h, 0.03), frame, 0, "stone", rot=R)
            g.box(center + normal * 0.11 + up * (-win_h / 2 - 0.06), (win_w + 0.4, 0.1, 0.2), frame, 0, "stone",
                  rot=R)


def with_windows(g, dark):
    """Main mesh plus the two dark-window groups as separate nodes (skipped when empty)."""
    parts = [("mesh", g)]
    for n, geo in zip(("win_a", "win_b"), dark):
        if geo.mats:
            parts.append((n, geo))
    return parts


def faces(w, d):
    """(origin, right, normal, width) for the 4 walls of a w x d footprint centred at 0."""
    return [
        ((-w / 2, 0, d / 2), (1, 0, 0), (0, 0, 1), w),
        ((w / 2, 0, -d / 2), (-1, 0, 0), (0, 0, -1), w),
        ((w / 2, 0, d / 2), (0, 0, -1), (1, 0, 0), d),
        ((-w / 2, 0, -d / 2), (0, 0, 1), (-1, 0, 0), d),
    ]


def building_block(name, w, d, h, floors, wall, trim, seed, roof_items=True, ground_col="concrete_dark",
                   lit=0.18):
    rng = random.Random(seed)
    g = Geo()
    dark = (Geo(), Geo())
    g.box((0, h / 2, 0), (w, h, d), wall, 0, "stone")
    g.box((0, 1.75, 0), (w + 0.3, 3.5, d + 0.3), ground_col, 0, "stone")  # ground floor plinth
    g.box((0, h + 0.4, 0), (w + 0.4, 0.8, d + 0.4), trim, 0, "stone")  # parapet
    g.box((0, h + 0.75, 0), (w - 0.6, 0.2, d - 0.6), "roof_dark", 0, "stone")
    for i in range(1, floors):  # floor bands
        g.box((0, i * h / floors, 0), (w + 0.12, 0.18, d + 0.12), trim, 0, "stone")
    for o, r, n, width in faces(w, d):
        cols = max(1, int(width / 2.6))
        windows_on_face(g, o, r, (0, 1, 0), n, width, h, floors, cols, rng, lit_chance=lit, ground_floor=True,
                        frame=trim, dark=dark)
        # ground floor: doors / shutters
        o, r, n = v3(o), v3(r), v3(n)
        R = np.column_stack([r, (0, 1, 0), n])
        for c in range(max(1, int(width / 5))):
            x = (c + 0.5) * width / max(1, int(width / 5))
            col = rng.choice(["steel_dark", "rust", "wood_dark", "window"])
            g.box(o + r * x + v3(0, 1.3, 0) + n * 0.18, (2.2, 2.6, 0.1), col, 0, "metal", rot=R)
    if roof_items:
        for _ in range(rng.randint(1, 3)):
            x, z = rng.uniform(-w / 2 + 1.5, w / 2 - 1.5), rng.uniform(-d / 2 + 1.5, d / 2 - 1.5)
            g.box((x, h + 1.4, z), (1.4, 1.4, 1.4), "concrete_dark", 0, "stone")
        x, z = rng.uniform(-w / 3, w / 3), rng.uniform(-d / 3, d / 3)
        g.tube((x, h + 0.8, z), (x, h + 3.5, z), 0.04, 0.03, "steel_dark", 0, "metal")  # antenna
        g.tube((x - 0.6, h + 3.0, z), (x + 0.6, h + 3.0, z), 0.02, 0.02, "steel_dark", 0, "metal")
    write_static(os.path.join(OUT, f"{name}.glb"), with_windows(g, dark))
    collide(name, ((0, h / 2, 0), (w + 0.3, h, d + 0.3)))


def townhouse(name, w, d, h, floors, wall, roof, seed, lit=0.2):
    rng = random.Random(seed)
    g = Geo()
    dark = (Geo(), Geo())
    g.box((0, h / 2, 0), (w, h, d), wall, 0, "stone")
    g.box((0, 0.5, 0), (w + 0.2, 1.0, d + 0.2), "concrete_dark", 0, "stone")
    g.box((0, h + 0.15, 0), (w + 0.5, 0.3, d + 0.5), "plaster_dark", 0, "stone")  # cornice
    # pitched roof (prism along x)
    rh = 2.6
    pts = lambda x: [v3(x, h + 0.3, -d / 2 - 0.3), v3(x, h + 0.3, d / 2 + 0.3), v3(x, h + 0.3 + rh, 0)]
    a, b = pts(-w / 2 - 0.3), pts(w / 2 + 0.3)
    g.poly([a[0], a[2], b[2], b[0]], roof, 0, "stone")
    g.poly([a[1], b[1], b[2], a[2]], roof, 0, "stone")
    g.poly([a[0], a[1], a[2]], wall, 0, "stone")
    g.poly([b[2], b[1], b[0]], wall, 0, "stone")
    g.box((w * 0.25, h + 0.3 + rh * 0.7, 0.6), (0.8, 2.2, 0.8), "brick_dark", 0, "stone")  # chimney
    for o, r, n, width in faces(w, d):
        cols = max(1, int(width / 2.4))
        windows_on_face(g, o, r, (0, 1, 0), n, width, h, floors, cols, rng, lit_chance=lit,
                        frame="plaster" if wall != "plaster" else "plaster_dark", win_w=1.0, win_h=1.6, dark=dark)
    # door on +z face
    g.box((0, 1.3, d / 2 + 0.06), (1.4, 2.6, 0.14), "wood_dark", 0, "cloth")
    g.box((0, 2.75, d / 2 + 0.15), (2.0, 0.2, 0.4), "plaster_dark", 0, "stone")
    # back door, drain pipe and a balcony on the back
    g.box((w * 0.2, 1.2, -d / 2 - 0.06), (1.2, 2.4, 0.14), "wood_dark", 0, "cloth")
    g.tube((-w / 2 + 0.25, 0.1, -d / 2 - 0.12), (-w / 2 + 0.25, h + 0.3, -d / 2 - 0.12), 0.07, 0.07, "steel_dark", 0,
           "metal", sides=6)
    if floors >= 3:
        y = h / floors * 2 + 0.1
        g.box((-w * 0.15, y, -d / 2 - 0.55), (2.6, 0.15, 1.0), "concrete_dark", 0, "stone")
        g.box((-w * 0.15, y + 0.5, -d / 2 - 1.02), (2.6, 0.9, 0.06), "steel_dark", 0, "metal")
    write_static(os.path.join(OUT, f"{name}.glb"), with_windows(g, dark))
    collide(name, ((0, h / 2, 0), (w + 0.3, h, d + 0.3)))


def shop(name, w, d, h, wall, awning, seed):
    rng = random.Random(seed)
    g = Geo()
    dark = (Geo(), Geo())
    g.box((0, h / 2, 0), (w, h, d), wall, 0, "stone")
    g.box((0, h + 0.2, 0), (w + 0.3, 0.4, d + 0.3), "concrete_dark", 0, "stone")
    if rng.random() < 0.5:
        g.box((0, 1.6, d / 2 + 0.05), (w - 2.0, 2.4, 0.1), "glow_window", 0, "glow")
    else:
        dark[0].box((0, 1.6, d / 2 + 0.05), (w - 2.0, 2.4, 0.1), "window", 0, "metal")
    for i in range(int(w / 1.5)):  # striped awning
        x = -w / 2 + 0.75 + i * 1.5
        g.box((x, 3.4, d / 2 + 0.9), (1.5, 0.08, 1.8), awning if i % 2 == 0 else "cream", 0, "cloth",
              rot=euler_deg(-18, 0, 0))
    g.box((0, h - 0.8, d / 2 + 0.1), (w * 0.7, 0.7, 0.12), "black", 0, "cloth")  # sign board
    # back and sides: small windows, service door, pipes and clutter so no side reads as a blank wall
    for o, r, n, width in faces(w, d)[1:]:
        windows_on_face(g, o, r, (0, 1, 0), n, width, h, 1, max(1, int(width / 3.2)), rng, lit_chance=0.3,
                        frame="plaster_dark", win_w=0.9, win_h=1.0, sill=2.3, dark=dark)
    g.box((w * 0.22, 1.15, -d / 2 - 0.06), (1.2, 2.3, 0.12), "steel_dark", 0, "metal")  # service door
    g.box((w * 0.22, 2.55, -d / 2 - 0.25), (1.6, 0.12, 0.6), "concrete_dark", 0, "stone")  # door canopy
    g.box((w * 0.22, 2.42, -d / 2 - 0.12), (0.18, 0.12, 0.12), "glow_window", 0, "glow")  # door lamp
    for sx in (-1, 1):  # drain pipes on the back corners
        g.tube((sx * (w / 2 - 0.3), 0.1, -d / 2 - 0.12), (sx * (w / 2 - 0.3), h + 0.2, -d / 2 - 0.12), 0.07, 0.07,
               "steel_dark", 0, "metal", sides=6)
    g.box((-w * 0.2, 0.55, -d / 2 - 0.5), (1.6, 1.1, 0.8), "army", 0, "metal")  # dumpster
    g.box((-w * 0.2, 1.12, -d / 2 - 0.5), (1.7, 0.06, 0.85), "steel_dark", 0, "metal")
    g.box((w / 2 + 0.3, 3.3, d * 0.15), (0.5, 0.6, 0.9), "grey", 0, "metal")  # wall vent unit
    g.box((0, h + 0.75, -d * 0.2), (1.6, 0.7, 1.2), "concrete_dark", 0, "stone")  # roof vent
    write_static(os.path.join(OUT, f"{name}.glb"), with_windows(g, dark))
    collide(name, ((0, h / 2, 0), (w + 0.3, h, d + 0.3)))


def ministry():
    """The Directorate's Ministry of Order: final objective building."""
    g = Geo()
    w, d, h = 40, 18, 18
    g.box((0, h / 2, 0), (w, h, d), "concrete_light", 0, "stone")
    g.box((0, h + 0.8, 0), (w + 1.2, 1.6, d + 1.2), "concrete", 0, "stone")
    g.box((0, h + 3.5, -2), (14, 4, 10), "concrete_light", 0, "stone")  # central tower
    g.box((0, h + 5.7, -2), (15, 0.6, 11), "concrete", 0, "stone")
    # front portico with columns
    for i in range(10):
        x = -13.5 + i * 3
        g.tube((x, 2.0, d / 2 + 3.2), (x, h - 2.0, d / 2 + 3.2), 0.75, 0.68, "marble", 0, "stone", sides=10)
        g.box((x, 1.8, d / 2 + 3.2), (1.8, 0.5, 1.8), "concrete", 0, "stone")
    g.box((0, h - 1.4, d / 2 + 3.2), (32, 1.6, 3.4), "concrete_light", 0, "stone")  # entablature
    g.box((0, h - 0.4, d / 2 + 3.2), (33, 0.5, 3.8), "concrete", 0, "stone")
    for i in range(4):  # steps
        g.box((0, 0.2 + i * 0.4, d / 2 + 3.9 + (3 - i) * 0.8 - 0.8), (34 - i * 0.6, 0.4, 1.6 + (3 - i) * 1.6),
              "concrete", 0, "stone")
    rng = random.Random(77)
    for o, r, n, width in faces(w, d):
        windows_on_face(g, o, r, (0, 1, 0), n, width, h, 5, int(width / 3.0), rng, lit_chance=0.35,
                        frame="concrete", win_w=1.2, win_h=2.0)
    # giant emblem disc over the entrance
    g.tube((0, h + 3.5, 3.0), (0, h + 3.5, 3.4), 3.0, 3.0, "white", 0, "stone", sides=16)
    g.tube((0, h + 3.5, 3.3), (0, h + 3.5, 3.6), 2.4, 2.4, "black", 0, "stone", sides=16)
    g.tube((0, h + 3.5, 3.5), (0, h + 3.5, 3.75), 1.0, 1.0, "glow_red", 0, "glow", sides=16)
    g.box((0, 2.6, d / 2 + 0.1), (5, 5.2, 0.3), "steel_dark", 0, "metal")  # great door
    write_static(os.path.join(OUT, "ministry.glb"), g)
    collide("ministry", ((0, h / 2, 0), (w, h, d)), ((0, h / 2, d / 2 + 3.2), (32, h, 2.4)))


def wall_segment():
    g = Geo()
    g.box((0, 2.5, 0), (10, 5, 1.0), "concrete", 0, "stone")
    g.box((0, 5.1, 0), (10.2, 0.2, 1.2), "concrete_dark", 0, "stone")
    for i in range(6):
        x = -5 + i * 2
        g.box((x, 2.5, 0.0), (0.3, 5.0, 1.15), "concrete_dark", 0, "stone")
        g.tube((x, 5.2, 0), (x, 6.0, 0), 0.04, 0.04, "steel_dark", 0, "metal")
    for k in range(3):  # barbed wire
        g.tube((-5, 5.4 + k * 0.22, 0), (5, 5.4 + k * 0.22, 0), 0.025, 0.025, "steel", 0, "metal", sides=4)
    write_static(os.path.join(OUT, "wall.glb"), g)
    collide("wall", ((0, 2.5, 0), (10, 5, 1.0)))


def gate():
    """Fortified gate: two towers + doors (separate nodes so Godot can open them)."""
    tw = Geo()
    for sx in (-1, 1):
        x = sx * 7
        tw.box((x, 5, 0), (4, 10, 4), "concrete", 0, "stone")
        tw.box((x, 10.4, 0), (4.6, 0.8, 4.6), "concrete_dark", 0, "stone")
        for i in range(4):
            tw.box((x - 1.8 + i * 1.2, 11.2, 2.1), (0.7, 0.8, 0.4), "concrete_dark", 0, "stone")
        tw.box((x, 7.5, 2.05), (1.2, 0.4, 0.2), "glow_red", 0, "glow")
    tw.box((0, 9, 0), (10, 2, 3), "concrete", 0, "stone")  # lintel
    tw.box((0, 9, 1.55), (4, 1.6, 0.1), "white", 0, "stone")
    tw.tube((0, 9, 1.6), (0, 9, 1.75), 0.7, 0.7, "black", 0, "stone", sides=12)
    tw.tube((0, 9, 1.7), (0, 9, 1.85), 0.3, 0.3, "glow_red", 0, "glow", sides=12)
    dl, dr = Geo(), Geo()
    for dg, sx in ((dl, -1), (dr, 1)):
        dg.box((sx * 2.5, 4, 0), (5, 8, 0.5), "steel_dark", 0, "metal")
        for k in range(4):
            dg.box((sx * 2.5, 1 + k * 2, 0.3), (4.8, 0.25, 0.15), "gunmetal", 0, "metal")
        dg.box((sx * 2.5, 4, 0.3), (0.3, 7.6, 0.15), "gunmetal", 0, "metal")
    write_static(os.path.join(OUT, "gate.glb"), [("towers", tw), ("door_L", dl), ("door_R", dr)])
    collide("gate", ((-7, 5, 0), (4, 10, 4)), ((7, 5, 0), (4, 10, 4)))


def statue():
    """Statue of the Supreme Director. The figure is a separate node so it can topple."""
    base = Geo()
    base.box((0, 1.5, 0), (5, 3, 5), "marble", 0, "stone")
    base.box((0, 0.3, 0), (6.4, 0.6, 6.4), "concrete", 0, "stone")
    base.box((0, 3.1, 0), (5.6, 0.3, 5.6), "concrete", 0, "stone")
    base.box((0, 1.6, 2.52), (3, 1.0, 0.06), "gold", 0, "metal")
    fig = Geo()
    s = 3.0  # 3x human scale
    B = "bronze"
    y0 = 3.25
    P = lambda x, y, z: v3(x * s, y0 + y * s, z * s)
    for sx in (1, -1):  # legs & boots
        fig.tube(P(0.11 * sx, 0.92, 0), P(0.11 * sx, 0.5, 0.02), 0.1 * s, 0.075 * s, B, 0, "metal", sides=7)
        fig.tube(P(0.11 * sx, 0.5, 0.02), P(0.11 * sx, 0.08, 0), 0.075 * s, 0.065 * s, B, 0, "metal", sides=7)
        fig.box(P(0.11 * sx, 0.05, 0.05), (0.13 * s, 0.1 * s, 0.28 * s), "bronze_dark", 0, "metal")
    fig.box(P(0, 0.62, 0), (0.42 * s, 0.7 * s, 0.3 * s), B, 0, "metal", taper=(0.85, 0.9))  # greatcoat
    fig.box(P(0, 1.15, 0), (0.34 * s, 0.3 * s, 0.22 * s), B, 0, "metal")
    fig.box(P(0, 1.37, 0), (0.42 * s, 0.24 * s, 0.25 * s), B, 0, "metal", taper=(1.1, 0.95))
    fig.sphere(P(0, 1.69, 0.0), (0.1 * s, 0.125 * s, 0.11 * s), B, 0, "metal", rings=5, segs=9)
    fig.tube(P(0, 1.77, 0), P(0, 1.87, 0.02), 0.11 * s, 0.14 * s, "bronze_dark", 0, "metal", sides=10)
    fig.box(P(0, 1.77, 0.12), (0.18 * s, 0.02 * s, 0.1 * s), "bronze_dark", 0, "metal")
    # right arm raised, pointing forward-up; left arm on hip
    fig.tube(P(-0.21, 1.44, 0), P(-0.28, 1.62, 0.22), 0.07 * s, 0.06 * s, B, 0, "metal", sides=7)
    fig.tube(P(-0.28, 1.62, 0.22), P(-0.32, 1.78, 0.45), 0.06 * s, 0.05 * s, B, 0, "metal", sides=7)
    fig.box(P(-0.33, 1.82, 0.5), (0.08 * s, 0.1 * s, 0.12 * s), B, 0, "metal")
    fig.tube(P(0.21, 1.44, 0), P(0.32, 1.2, -0.05), 0.07 * s, 0.06 * s, B, 0, "metal", sides=7)
    fig.tube(P(0.32, 1.2, -0.05), P(0.18, 1.05, 0.08), 0.06 * s, 0.05 * s, B, 0, "metal", sides=7)
    fig.box(P(0, 1.2, -0.17), (0.5 * s, 0.9 * s, 0.05 * s), "bronze_dark", 0, "metal", taper=(0.7, 1.0))  # cape
    write_static(os.path.join(OUT, "statue.glb"), [("pedestal", base), ("figure", fig)])
    collide("statue", ((0, 1.5, 0), (6.4, 3, 6.4)))


def sandbags():
    g = Geo()
    rng = random.Random(3)
    for row in range(3):
        n = 6 - (row % 2)
        for i in range(n):
            a = math.radians(-35 + 70 * (i + 0.5 * (row % 2)) / 5)
            r = 3.0
            x, z = math.sin(a) * r, math.cos(a) * r - r
            col = "sandbag" if rng.random() < 0.6 else "sandbag_dark"
            g.box((x, 0.18 + row * 0.33, z), (1.05, 0.34, 0.55), col, 0, "cloth", rot=euler_deg(0, math.degrees(a), 0),
                  taper=(0.9, 0.85))
    write_static(os.path.join(OUT, "sandbags.glb"), g)
    collide("sandbags", ((0, 0.5, -0.4), (3.4, 1.0, 1.2)))


def barricade():
    g = Geo()
    for sx in (-1, 1):
        g.box((sx * 1.6, 0.6, 0), (0.15, 1.2, 1.3), "wood", 0, "cloth", rot=euler_deg(0, 0, 0))
        g.box((sx * 1.6, 0.6, 0), (0.15, 1.4, 0.15), "wood_dark", 0, "cloth", rot=euler_deg(30, 0, 0))
        g.box((sx * 1.6, 0.6, 0), (0.15, 1.4, 0.15), "wood_dark", 0, "cloth", rot=euler_deg(-30, 0, 0))
    for k, y in enumerate((0.45, 0.85)):
        g.box((0, y, 0.05), (3.6, 0.22, 0.08), "white" if k == 0 else "red", 0, "cloth")
    for i in range(8):
        g.box((-1.75 + i * 0.5, 0.45, 0.1), (0.22, 0.22, 0.02), "red" if i % 2 else "white", 0, "cloth",
              rot=euler_deg(0, 0, 45))
    g.tube((-1.8, 1.25, 0), (1.8, 1.25, 0), 0.02, 0.02, "steel", 0, "metal", sides=4)
    write_static(os.path.join(OUT, "barricade.glb"), g)
    collide("barricade", ((0, 0.6, 0), (3.6, 1.2, 0.6)))


def hedgehog():
    g = Geo()
    for rot in ((0, 0, 55), (0, 90, 55), (90, 0, 0)):
        g.box((0, 0.7, 0), (0.18, 2.0, 0.12), "rust", 0, "metal", rot=euler_deg(*rot))
    write_static(os.path.join(OUT, "hedgehog.glb"), g)
    collide("hedgehog", ((0, 0.6, 0), (1.2, 1.2, 1.2)))


def crate():
    g = Geo()
    g.box((0, 0.5, 0), (1, 1, 1), "wood", 0, "cloth")
    for sx in (-1, 1):
        for axis in ("x", "z"):
            off = (sx * 0.51, 0.5, 0) if axis == "x" else (0, 0.5, sx * 0.51)
            size = (0.04, 0.95, 0.15) if axis == "x" else (0.15, 0.95, 0.04)
            g.box(off, size, "wood_dark", 0, "cloth", rot=euler_deg(45, 0, 0) if axis == "x" else euler_deg(0, 0, 45))
    g.box((0, 0.5, 0.51), (0.4, 0.25, 0.02), "black", 0, "cloth")
    write_static(os.path.join(OUT, "crate.glb"), g)
    collide("crate", ((0, 0.5, 0), (1, 1, 1)))


def barrel():
    g = Geo()
    g.tube((0, 0, 0), (0, 1.1, 0), 0.38, 0.38, "barrel_red", 0, "metal", sides=10)
    for y in (0.3, 0.8):
        g.tube((0, y, 0), (0, y + 0.06, 0), 0.395, 0.395, "steel_dark", 0, "metal", sides=10, caps=False)
    g.box((0, 0.6, 0.38), (0.3, 0.3, 0.02), "yellow", 0, "cloth", rot=euler_deg(0, 0, 45))
    g.box((0, 0.6, 0.395), (0.08, 0.16, 0.01), "black", 0, "cloth")
    write_static(os.path.join(OUT, "barrel.glb"), g)
    collide("barrel", ((0, 0.55, 0), (0.76, 1.1, 0.76)))


def lamp():
    g = Geo()
    g.tube((0, 0, 0), (0, 0.4, 0), 0.18, 0.14, "black", 0, "metal", sides=8)
    g.tube((0, 0.4, 0), (0, 5.2, 0), 0.08, 0.06, "black", 0, "metal", sides=8)
    g.tube((0, 5.1, 0), (0, 5.3, 0.9), 0.05, 0.05, "black", 0, "metal", sides=6)
    g.box((0, 5.2, 1.0), (0.5, 0.2, 0.6), "black", 0, "metal", taper=(0.6, 0.6))
    g.box((0, 5.07, 1.0), (0.36, 0.06, 0.42), "glow_window", 0, "glow")
    write_static(os.path.join(OUT, "lamp.glb"), g)
    collide("lamp", ((0, 2.5, 0), (0.3, 5, 0.3)))


def loudspeaker():
    """Propaganda loudspeaker pole: two horn speakers, a junction box and the regime's plate."""
    g = Geo()
    g.tube((0, 0, 0), (0, 0.35, 0), 0.2, 0.16, "steel_dark", 0, "metal", sides=8)
    g.tube((0, 0.35, 0), (0, 6.4, 0), 0.09, 0.07, "steel_dark", 0, "metal", sides=8)
    g.box((0, 5.9, 0), (0.9, 0.12, 0.12), "steel_dark", 0, "metal")  # cross arm
    for sx in (-1, 1):
        x = sx * 0.42
        g.tube((x, 5.95, -0.15), (x, 5.95, 0.15), 0.08, 0.08, "gunmetal", 0, "metal", sides=8)  # driver
        g.tube((x, 5.95, 0.15), (x + sx * 0.08, 5.98, 0.95), 0.09, 0.34, "army", 0, "metal", sides=10)  # horn
        g.tube((x + sx * 0.08, 5.98, 0.94), (x + sx * 0.08, 5.98, 0.97), 0.3, 0.3, "black", 0, "metal", sides=10)
    g.box((0, 2.2, 0.12), (0.34, 0.46, 0.16), "army", 0, "metal")  # junction box
    g.box((0, 2.2, 0.205), (0.2, 0.06, 0.01), "black", 0, "metal")
    g.box((0, 4.6, 0.1), (0.6, 0.6, 0.04), "red", 0, "metal")  # regime plate
    g.box((0, 4.6, 0.125), (0.36, 0.36, 0.01), "black", 0, "metal")
    g.tube((0.02, 2.45, 0.12), (0.08, 5.85, 0.05), 0.015, 0.015, "black", 0, "cloth", sides=4)  # cable
    write_static(os.path.join(OUT, "loudspeaker.glb"), g)
    collide("loudspeaker", ((0, 3.0, 0), (0.3, 6, 0.3)))


def watchtower():
    g = Geo()
    for sx in (-1, 1):
        for sz in (-1, 1):
            g.tube((sx * 1.6, 0, sz * 1.6), (sx * 1.2, 7, sz * 1.2), 0.12, 0.1, "wood_dark", 0, "cloth", sides=6)
    for y in (2.5, 5):
        for a in range(4):
            r = euler_deg(0, a * 90, 0)
            g.box(r @ v3(0, y, 1.45 - (y - 2.5) * 0.08), (3.0, 0.12, 0.12), "wood", 0, "cloth", rot=r)
    g.box((0, 7.1, 0), (3.6, 0.25, 3.6), "wood", 0, "cloth")
    # a low parapet and a high roof, so the sniper on the platform stays visible from the street
    for a in range(4):
        r = euler_deg(0, a * 90, 0)
        g.box(r @ v3(0, 7.55, 1.75), (3.6, 0.65, 0.1), "wood_dark", 0, "cloth", rot=r)
    for sx in (-1, 1):
        for sz in (-1, 1):
            g.tube((sx * 1.7, 7.2, sz * 1.7), (sx * 1.7, 9.8, sz * 1.7), 0.06, 0.06, "wood_dark", 0, "cloth")
    g.box((0, 9.9, 0), (4.2, 0.2, 4.2), "roof_dark", 0, "stone", taper=(0.5, 0.5))
    g.tube((1.2, 9.75, 1.2), (1.3, 9.45, 1.45), 0.22, 0.26, "gunmetal", 0, "metal", sides=8)  # searchlight
    g.tube((1.3, 9.45, 1.45), (1.32, 9.41, 1.5), 0.24, 0.24, "glow_white", 0, "glow", sides=8)
    write_static(os.path.join(OUT, "watchtower.glb"), g)
    collide("watchtower", ((0, 3.5, 0), (3.0, 7, 3.0)))


def booth():
    g = Geo()
    g.box((0, 1.3, 0), (2.2, 2.6, 2.2), "white", 0, "stone")
    g.box((0, 0.6, 0), (2.25, 0.2, 2.25), "red", 0, "stone")
    g.box((0, 1.0, 0), (2.25, 0.2, 2.25), "red", 0, "stone")
    for o, r, n, width in faces(2.2, 2.2):
        o, r, n = v3(o), v3(r), v3(n)
        R = np.column_stack([r, (0, 1, 0), n])
        g.box(o + r * 1.1 + v3(0, 1.8, 0) + n * 0.03, (1.6, 0.8, 0.05), "window", 0, "metal", rot=R)
    g.box((0, 2.75, 0), (2.8, 0.3, 2.8), "black", 0, "stone")
    # boom barrier
    g.box((1.4, 0.5, 1.5), (0.3, 1.0, 0.3), "black", 0, "metal")
    for i in range(6):
        g.box((2.0 + i * 0.6 + 0.3, 1.0, 1.5), (0.6, 0.12, 0.12), "red" if i % 2 == 0 else "white", 0, "cloth")
    write_static(os.path.join(OUT, "booth.glb"), g)
    collide("booth", ((0, 1.3, 0), (2.3, 2.6, 2.3)))


def apc():
    """Armoured personnel carrier of the Directorate (cover / wreck)."""
    g = Geo()
    g.box((0, 1.4, 0), (2.8, 1.4, 6.0), "army", 0, "metal", taper=(0.85, 0.9))
    g.box((0, 2.3, -0.4), (2.2, 0.5, 3.6), "army", 0, "metal", taper=(0.8, 0.85))
    g.box((0, 1.6, 3.1), (2.4, 0.8, 0.6), "army", 0, "metal", rot=euler_deg(35, 0, 0))
    for sx in (-1, 1):
        for i in range(4):
            z = -2.2 + i * 1.45
            g.tube((sx * 1.15, 0.55, z), (sx * 1.55, 0.55, z), 0.55, 0.55, "tire", 0, "cloth", sides=10)
            g.tube((sx * 1.5, 0.55, z), (sx * 1.58, 0.55, z), 0.25, 0.25, "gunmetal", 0, "metal", sides=8)
    g.box((1.42, 1.6, 0), (0.03, 0.8, 0.8), "white", 0, "cloth")
    g.tube((-1.43, 1.6, 0), (-1.45, 1.6, 0), 0.25, 0.25, "black", 0, "cloth", sides=10)
    g.box((0, 1.9, 2.75), (1.6, 0.25, 0.05), "glow_red", 0, "glow")
    for sx in (-1, 1):  # headlights
        g.tube((sx * 0.9, 1.45, 3.0), (sx * 0.9, 1.45, 3.12), 0.14, 0.14, "glow_white", 0, "glow", sides=8)
    # turret: separate node centred on x = z = 0 so the game can rotate it
    t = Geo()
    t.tube((0, 2.55, 0.0), (0, 3.15, 0.0), 0.75, 0.62, "army", 0, "metal", sides=8)
    t.tube((0, 3.15, -0.2), (0, 3.3, -0.2), 0.32, 0.3, "steel_dark", 0, "metal", sides=8)  # hatch
    t.box((0, 2.95, 0.75), (1.1, 0.6, 0.12), "army", 0, "metal", rot=euler_deg(-12, 0, 0))  # gun shield
    for sx in (-0.12, 0.12):
        t.tube((sx, 2.95, 0.4), (sx, 2.95, 2.3), 0.07, 0.06, "gunmetal", 0, "metal", sides=6)
        t.tube((sx, 2.95, 2.2), (sx, 2.95, 2.4), 0.09, 0.09, "black", 0, "metal", sides=6)
    t.box((0, 3.05, -0.6), (0.06, 0.5, 0.06), "steel_dark", 0, "metal")  # antenna base
    t.tube((0.3, 3.1, -0.5), (0.3, 4.6, -0.6), 0.015, 0.01, "steel_dark", 0, "metal", sides=4)
    write_static(os.path.join(OUT, "apc.glb"), [("body", g), ("turret", t)])
    collide("apc", ((0, 1.4, 0), (3.2, 2.8, 6.2)))


def car_wreck():
    g = Geo()
    g.box((0, 0.65, 0), (1.8, 0.7, 4.2), "rust", 0, "metal")
    g.box((0, 1.25, -0.3), (1.6, 0.6, 2.0), "rust", 0, "metal", taper=(0.8, 0.8))
    g.box((0, 1.25, -0.3), (1.5, 0.45, 1.6), "window", 0, "metal", taper=(0.82, 0.85))
    for sx in (-1, 1):
        for z in (-1.3, 1.3):
            g.tube((sx * 0.8, 0.35, z), (sx * 0.95, 0.35, z), 0.35, 0.35, "tire", 0, "cloth", sides=8)
    write_static(os.path.join(OUT, "car_wreck.glb"), g)
    collide("car_wreck", ((0, 0.8, 0), (1.9, 1.6, 4.3)))


def rubble():
    g = Geo()
    rng = random.Random(5)
    for i in range(14):
        x, z = rng.uniform(-1.6, 1.6), rng.uniform(-1.2, 1.2)
        s = rng.uniform(0.3, 0.9)
        g.box((x, s * 0.35, z), (s, s * 0.7, s * 0.8), rng.choice(["concrete", "concrete_dark", "brick"]), 0, "stone",
              rot=euler_deg(rng.uniform(-20, 20), rng.uniform(0, 90), rng.uniform(-20, 20)))
    for i in range(3):
        g.tube((rng.uniform(-1, 1), 0.2, rng.uniform(-1, 1)), (rng.uniform(-2, 2), rng.uniform(0.2, 1.0),
                                                              rng.uniform(-2, 2)), 0.03, 0.03, "rust", 0, "metal",
               sides=4)
    write_static(os.path.join(OUT, "rubble.glb"), g)
    collide("rubble", ((0, 0.35, 0), (3.0, 0.7, 2.4)))


def tent():
    g = Geo()
    w, d, h = 3.2, 4.0, 2.2
    a = [v3(-w / 2, 0, -d / 2), v3(-w / 2, 0, d / 2), v3(0, h, d / 2), v3(0, h, -d / 2)]
    b = [v3(w / 2, 0, -d / 2), v3(w / 2, 0, d / 2), v3(0, h, d / 2), v3(0, h, -d / 2)]
    for quad, col in ((a, "olive"), (b, "olive_dark")):
        g.poly(quad, col, 0, "cloth")
        g.poly(quad[::-1], col, 0, "cloth")
    g.poly([v3(-w / 2, 0, -d / 2), v3(0, h, -d / 2), v3(w / 2, 0, -d / 2)], "olive_dark", 0, "cloth")
    g.poly([v3(w / 2, 0, -d / 2), v3(0, h, -d / 2), v3(-w / 2, 0, -d / 2)], "olive_dark", 0, "cloth")
    g.tube((0, 0, d / 2 + 0.1), (0, h + 0.3, d / 2 + 0.1), 0.04, 0.04, "wood_dark", 0, "cloth")
    write_static(os.path.join(OUT, "tent.glb"), g)
    collide("tent", ((0, 1.0, 0), (w, 2.0, d)))


def campfire():
    g = Geo()
    for i in range(8):
        a = 2 * math.pi * i / 8
        g.box((math.cos(a) * 0.55, 0.1, math.sin(a) * 0.55), (0.25, 0.2, 0.25), "concrete_dark", 0, "stone",
              rot=euler_deg(0, math.degrees(a), 0))
    for i in range(4):
        a = math.pi * i / 4
        g.box((0, 0.15, 0), (0.12, 0.12, 0.9), "wood_dark", 0, "cloth", rot=euler_deg(10, math.degrees(a), 0))
    g.cone((0, 0.1, 0), (0, 0.75, 0), 0.3, "glow_orange", 0, "glow", sides=6)
    write_static(os.path.join(OUT, "campfire.glb"), g)
    collide("campfire", ((0, 0.2, 0), (1.3, 0.4, 1.3)))


def tree_dead():
    g = Geo()
    rng = random.Random(8)
    g.tube((0, 0, 0), (0.1, 3.0, 0), 0.22, 0.13, "wood_dark", 0, "cloth", sides=6)
    for i in range(5):
        y = rng.uniform(1.6, 2.9)
        a = rng.uniform(0, 2 * math.pi)
        L = rng.uniform(0.8, 1.6)
        g.tube((0.05, y, 0), (math.cos(a) * L, y + L * 0.7, math.sin(a) * L), 0.07, 0.02, "wood_dark", 0, "cloth",
               sides=5)
    write_static(os.path.join(OUT, "tree_dead.glb"), g)
    collide("tree_dead", ((0, 1.5, 0), (0.5, 3, 0.5)))


def fountain():
    g = Geo()
    g.tube((0, 0, 0), (0, 0.7, 0), 5.0, 5.0, "concrete_dark", 0, "stone", sides=16)
    for i in range(16):  # rim stones (a ring, so the water stays visible)
        a = (i + 0.5) / 16 * math.tau
        g.box((math.sin(a) * 4.78, 0.78, math.cos(a) * 4.78), (2.0, 0.18, 0.55), "concrete", 0, "stone",
              rot=euler_deg(0, math.degrees(a), 0))
    g.tube((0, 0.55, 0), (0, 0.74, 0), 4.55, 4.55, "dark_green", 0, "metal", sides=16)  # stagnant water
    g.tube((0, 0.6, 0), (0, 2.2, 0), 0.6, 0.5, "concrete", 0, "stone", sides=10)
    g.tube((0, 2.2, 0), (0, 2.5, 0), 1.8, 1.6, "concrete_dark", 0, "stone", sides=12)
    g.tube((0, 2.45, 0), (0, 2.52, 0), 1.5, 1.5, "dark_green", 0, "metal", sides=12)
    g.tube((0, 2.5, 0), (0, 3.1, 0), 0.25, 0.18, "bronze_dark", 0, "metal", sides=8)  # spout
    write_static(os.path.join(OUT, "fountain.glb"), g)
    collide("fountain", ((0, 0.7, 0), (9.0, 1.4, 9.0)))


def bench():
    g = Geo()
    g.box((0, 0.45, 0), (1.8, 0.08, 0.5), "wood", 0, "cloth")
    g.box((0, 0.8, -0.24), (1.8, 0.35, 0.06), "wood", 0, "cloth")
    for sx in (-1, 1):
        g.box((sx * 0.8, 0.22, 0), (0.08, 0.45, 0.5), "black", 0, "metal")
    write_static(os.path.join(OUT, "bench.glb"), g)
    collide("bench", ((0, 0.4, 0), (1.8, 0.8, 0.6)))


def build_all(out_dir):
    global OUT
    OUT = out_dir
    building_block("bld_block_a", 14, 10, 15, 5, "concrete", "concrete_dark", 1)
    building_block("bld_block_b", 10, 10, 21, 7, "concrete_light", "concrete", 2, lit=0.25)
    building_block("bld_block_c", 15, 9, 12, 4, "plaster_dark", "concrete_dark", 3, ground_col="brick_dark")
    townhouse("bld_house_a", 8, 8, 9, 3, "brick", "roof", 4)
    townhouse("bld_house_b", 9, 7, 11, 3, "plaster", "roof_dark", 5)
    townhouse("bld_house_c", 7, 9, 8, 2, "brick_dark", "roof", 6)
    shop("bld_shop", 10, 8, 5, "plaster", "red", 7)
    ministry()
    wall_segment()
    gate()
    statue()
    sandbags()
    barricade()
    hedgehog()
    crate()
    barrel()
    lamp()
    loudspeaker()
    watchtower()
    booth()
    apc()
    car_wreck()
    rubble()
    tent()
    campfire()
    tree_dead()
    fountain()
    bench()
    print(f"props: {len(META)} written")
