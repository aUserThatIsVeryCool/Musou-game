"""What stands about in the streets and yards of the maps: parked cars and lorries, handcarts, bicycles, poster columns,
telegraph poles, tram masts, scaffolding, washing lines, bins, sacks and a few big set pieces per stage. The same palette
and parts as tools/gen_props.py; scripts/world/street_life.gd puts them where they are not in the way.

Every model stands on y = 0 with its front towards +z (vehicles drive towards +z).
"""
import math
import os
import random

import numpy as np

import gen_props as P
from gen_props import (UP, barbed, bbox, beam, broken_slab, curve_tube, cyl_patch, fillet_poly, filled_sack, flange, frame, handwheel,
                       ibeam, ladder, loft, pipe_run, polygonal, qbox, quad, railing, round_corners, sbox, sign_text, sweep, tessellation, torus,
                       wheel, wire)
from glb import Geo, euler_deg, normalize, v3, write_static

OUT = ""
_collide = None


def save(name, g, *boxes):
    write_static(os.path.join(OUT, name + ".glb"), g)
    if boxes:
        _collide(name, *boxes)


def lathe(g, c, prof, color, mat="metal", sides=10, crease=50, axis=UP, **k):
    g.lathe(c, axis, prof, color, 0, mat, sides=sides, caps=False, crease=crease, **k)


def rod(g, a, b, r, color, mat="metal", sides=5):
    g.tube(a, b, r, r, color, 0, mat, sides=sides, caps=False)


# ---------------------------------------------------------------------------
# vehicles
# ---------------------------------------------------------------------------

def body_ring(z, yb, w, ys, wt, yt, top=None):
    """Half-round cross-section of a car body at z: floor yb, widest (w) up to the shoulder ys, top (wt, yt)."""
    half = [(w * 0.86, yb), (w, yb + 0.1), (w, ys - 0.05), (wt, yt - 0.03), (wt * 0.55, yt)]
    pts = half + [(0.0, (top or yt) + 0.012)] + [(-x, y) for x, y in reversed(half)]
    r = [0.03, 0.05, 0.05, 0.06, 0.0]
    return fillet_poly([v3(x, y, z) for x, y in pts], r + [0.0] + r[::-1], 2)


def fender(g, x, zc, r, w, color, front, tail=0.0):
    """A wing over a wheel: a rounded skin swept over the arch, drawn out into the running board."""
    path = []
    for k in range(11):
        a = math.radians(-14 + 176 * k / 10)
        zz, yy = math.cos(a) * (r + 0.07) * (1 if front else -1), math.sin(a) * (r + 0.09)
        path.append((zz, yy))
    zz, yy = path[-1]
    path.append((zz + (-1 if front else 1) * (0.12 + tail), max(-0.02, yy - 0.12)))
    rows = []
    for zz, yy in path:
        d = normalize(v3(0, yy, zz)) if abs(yy) + abs(zz) > 0.01 else v3(0, 1, 0)
        row = []
        for u, lift in ((-1.0, -0.05), (-0.8, 0.012), (-0.35, 0.036), (0.2, 0.04), (0.62, 0.025), (0.88, -0.01), (1.0, -0.075)):
            row.append(v3(x * (1 + 0.0), 0.36, zc) + v3(math.copysign(1, x) * u * w / 2, 0, 0) + v3(0, yy, zz) + d * lift)
        rows.append(row)
    loft(g, rows, color, "metal", smooth=True, close=False, crease=60)
    loft(g, rows, color, "metal", smooth=True, close=False, crease=60, flip=True)


def headlamp(g, p, r=0.13, post=None, lit=False, col="steel"):
    p = v3(p)
    lathe(g, p, [(0.0, -r * 1.25), (r * 0.5, -r * 1.1), (r * 0.88, -r * 0.55), (r, 0.0), (r * 1.06, 0.02), (r * 0.96, 0.045)], col, axis=(0, 0, 1))
    lathe(g, p, [(r * 0.94, 0.035), (r * 0.5, 0.05), (0.0, 0.055)], "glow_white" if lit else "cream", "glow" if lit else "metal", axis=(0, 0, 1))
    if post:
        rod(g, p + v3(0, -r * 0.7, -r * 0.3), v3(post), 0.022, "black")


def emblem(g, c, scale, zs, lit):
    """The gear emblem on the front (zs = 1) or the back (zs = -1)."""
    g.push(euler_deg(0, 0 if zs > 0 else 180, 0), (0, 0, 0))
    P.emblem(g, (c[0] * zs, c[1], abs(c[2])), scale, (0, 0, 1), lit)
    g.pop()


def plate(g, c, zs, w=0.42):
    with frame(g, c, (zs, 0, 0), (0, 0, zs)):
        qbox(g, (0, 0, 0), (w, 0.12, 0.014), "cream", "metal", "ZxXyY")
        for k in range(5):
            qbox(g, (-w * 0.34 + k * w * 0.17, 0, 0.009), (0.035, 0.07, 0.004), "black", "metal", "Z")


@tessellation(0.05, 20)
def saloon(name, body, wings, seed, burnt=False):
    """A parked saloon of the 1930s: long bonnet with louvres, separate wings and running boards, headlamps between grille
    and wings, a sloping tail with the spare wheel, chromed bumpers and handles. Burnt: rusted through, the glass gone, the
    bonnet sprung, down on its rims with a wheel lying beside it."""
    g = Geo()
    rng = random.Random(seed)
    glass, trim, black = ("black", "rust_dark", "soot") if burnt else ("window", "steel", "black")
    if burnt:
        g.push(euler_deg(1.2, 0, -3.4), (0, -0.06, 0))
    # body: tail - cabin - scuttle - bonnet
    rings = [body_ring(-2.02, 0.5, 0.42, 0.7, 0.36, 0.78), body_ring(-1.93, 0.42, 0.6, 0.82, 0.5, 0.92),
             body_ring(-1.6, 0.36, 0.7, 0.92, 0.62, 1.02), body_ring(-1.1, 0.34, 0.75, 0.96, 0.7, 1.04),
             body_ring(0.4, 0.34, 0.75, 0.97, 0.7, 1.05), body_ring(0.72, 0.36, 0.68, 0.98, 0.58, 1.07),
             body_ring(1.55, 0.42, 0.42, 0.93, 0.3, 1.02), body_ring(1.9, 0.44, 0.36, 0.88, 0.25, 0.98)]
    loft(g, rings, body, "metal", smooth=True, cap0=True, cap1=True, crease=48)
    # cabin: pillars and roof in one skin, glass in the openings
    cab = []
    for z, yt, wb, wt in ((-1.72, 1.04, 0.62, 0.56), (-1.42, 1.36, 0.68, 0.55), (-1.05, 1.52, 0.7, 0.56), (-0.4, 1.58, 0.71, 0.58), (0.18, 1.53, 0.7, 0.57), (0.52, 1.06, 0.68, 0.6)):
        pts = [v3(wb, 1.0, z), v3(wt + 0.03, yt - 0.1, z), v3(wt * 0.8, yt - 0.015, z), v3(0, yt + 0.012, z), v3(-wt * 0.8, yt - 0.015, z), v3(-wt - 0.03, yt - 0.1, z), v3(-wb, 1.0, z)]
        cab.append(pts)
    loft(g, cab, "rust" if burnt else body, "metal", smooth=True, close=False, crease=60)
    for sx in (-1, 1):
        for za, zb, ta, tb in ((-1.28, -0.5, 0.18, 0.02), (-0.42, 0.26, 0.02, 0.2)):
            x0, x1 = 0.725, 0.64
            pts = [v3(sx * x0, 1.09, za + 0.02), v3(sx * x0, 1.09, zb), v3(sx * x1, 1.42, zb - tb), v3(sx * x1, 1.42, za + ta)]
            quad(g, pts if sx > 0 else pts[::-1], "charcoal", "metal", double=True)
            inner = [p * 1.0 for p in pts]
            c = sum(inner) / 4
            inner = [c + (p - c) * 0.88 + v3(sx * 0.008, 0, 0) for p in inner]
            quad(g, inner if sx > 0 else inner[::-1], glass, "metal", double=True)
            if burnt:                                    # teeth of glass left in the frame
                for k in range(4):
                    z = rng.uniform(za + 0.12, zb - 0.1)
                    h, wd = rng.uniform(0.05, 0.17), rng.uniform(0.03, 0.07)
                    x = lambda y: sx * (0.725 - 0.085 * (y - 1.09) / 0.33 + 0.014)
                    g._oriented([v3(x(1.12), 1.12, z - wd), v3(x(1.12), 1.12, z + wd), v3(x(1.12 + h), 1.12 + h, z + rng.uniform(-wd, wd))], v3(sx, 0.3, 0), "window" if k % 2 else "steel_dark", 0, "metal")
        curve_tube(g, [(sx * 0.766, 1.0, 0.5), (sx * 0.774, 0.99, -0.6), (sx * 0.72, 0.96, -1.6)], 0.011, trim, sides=4, caps=False)
        for z in (0.42, -0.46, -1.24):                  # door gaps and handles
            curve_tube(g, [(sx * 0.752, 0.44, z), (sx * 0.752, 0.9, z), (sx * 0.728, 1.04, z)], 0.006, "black", sides=3, smooth=False, caps=False)
        for z in (-0.32, -1.08):
            rod(g, (sx * 0.772, 0.9, z), (sx * 0.772, 0.9, z - 0.11), 0.013, trim)
        for k in range(9):                               # bonnet louvres
            z = 0.86 + k * 0.066
            w = 0.655 - (z - 0.72) * 0.31
            qbox(g, (sx * (w + 0.002), 0.78, z), (0.012, 0.2, 0.02), "black", "metal", "xXZ")
        fender(g, sx * 0.72, 1.32, 0.36, 0.34, wings, True, 0.3)
        fender(g, sx * 0.72, -1.3, 0.36, 0.34, wings, False, 0.1)
        bbox(g, (sx * 0.74, 0.31, -0.02), (0.26, 0.035, 1.7), "black", "metal", 0.012)
        for z in (1.32, -1.3):
            if burnt:
                if not (sx < 0 and z > 0):               # the tyres are ash: only rims with shreds of rubber
                    wheel(g, (sx * 0.72, 0.27, z), sx, r=0.29, w=0.15, tyre="soot", hub="rust", rim_r=0.21, sides=12, flat=True, nuts=5)
                continue
            wheel(g, (sx * 0.72, 0.36, z), sx, r=0.36, w=0.17, hub="cream" if body != "lacquer_black" else "steel", rim_r=0.2, sides=14, nuts=5)
        if not (burnt and sx > 0):
            headlamp(g, (sx * 0.5, 0.86, 1.72), 0.125, (sx * 0.34, 0.7, 1.66), col="rust_light" if burnt else "steel")
        rod(g, (sx * 0.6, 0.6, -1.98), (sx * 0.6, 0.6, -2.04), 0.035, "red_dark")
    # windscreen and rear window
    quad(g, [(-0.55, 1.1, 0.478), (0.55, 1.1, 0.478), (0.5, 1.45, 0.255), (-0.5, 1.45, 0.255)], glass, "metal")
    qbox(g, (0, 1.275, 0.375), (0.022, 0.4, 0.02), body, "metal", "ZxX", rot=euler_deg(-32, 0, 0))
    quad(g, [(0.3, 1.14, -1.652), (-0.3, 1.14, -1.652), (-0.26, 1.32, -1.482), (0.26, 1.32, -1.482)], glass, "metal")
    for sx in () if burnt else (-0.22, 0.28):
        rod(g, (sx, 1.09, 0.492), (sx + 0.2, 1.3, 0.36), 0.006, "black", sides=3)
    # grille with a rounded shell, badge, bumpers, plates, spare wheel, exhaust
    pts = fillet_poly([v3(-0.24, 0.46, 1.93), v3(0.24, 0.46, 1.93), v3(0.27, 0.86, 1.93), v3(0.0, 1.02, 1.93), v3(-0.27, 0.86, 1.93)], [0.05, 0.05, 0.1, 0.05, 0.1], 3)
    sweep(g, pts, [(-0.018, -0.03), (0.022, -0.03), (0.022, 0.03), (-0.018, 0.03)], trim, "metal", axis=(0, 0, 1), closed=True, caps=False)
    g.poly([p + v3(0, 0, 0.004) for p in pts], "black", 0, "metal")
    for k in range(9):
        x = -0.2 + k * 0.05
        qbox(g, (x, 0.71 - abs(x) * 0.12, 1.945), (0.012, 0.48 - abs(x) * 0.3, 0.02), "steel_dark" if burnt else "steel", "metal", "ZxX")
    lathe(g, (0, 1.035, 1.9), [(0.03, 0), (0.03, 0.025), (0.012, 0.03), (0.012, 0.06), (0.0, 0.09)], "steel", sides=8)
    for zs, z0 in ((1, 2.06), (-1, -2.16)):
        curve_tube(g, [(-0.72, 0.42, z0 - zs * 0.12), (-0.45, 0.42, z0), (0.45, 0.42, z0), (0.72, 0.42 - (0.12 if burnt and zs > 0 else 0.0), z0 - zs * 0.12)], 0.032, "steel_dark" if burnt else "steel", sides=6)
        for sx in (-0.34, 0.34):
            rod(g, (sx, 0.42, z0), (sx, 0.45, z0 - zs * 0.3), 0.02, "black")
    if not burnt:
        plate(g, (0, 0.42, 2.105), 1)
        lathe(g, (0, 0.76, -2.03), [(0.15, 0.13), (0.09, 0.17), (0.0, 0.18)], "steel", sides=12, axis=normalize(v3(0, 0.3, -1)))
    plate(g, (0.42, 0.62, -2.07), -1, 0.36)
    lathe(g, (0, 0.76, -2.03), [(0.14, 0.0), (0.24, 0.0), (0.31, 0.03), (0.33, 0.09), (0.31, 0.15), (0.24, 0.17), (0.14, 0.15)], "soot" if burnt else "tire", "cloth", sides=16, axis=normalize(v3(0, 0.3, -1)))
    curve_tube(g, [(0.42, 0.28, -1.2), (0.44, 0.27, -1.9), (0.44, 0.26, -2.12)], 0.024, "rust", sides=6)
    qbox(g, (0, 0.36, 0), (1.0, 0.1, 3.4), "black", "metal", "yxX")      # chassis, dark under the car
    if not burnt:
        save(name, g, ((0, 0.55, 0.0), (1.7, 1.1, 4.1)), ((0, 1.25, -0.6), (1.35, 0.6, 2.0)))
        return
    # the bonnet has sprung open and shows the engine; rust and bullet holes in the doors
    loft(g, [[v3(-0.36, 1.16, 1.86), v3(0, 1.19, 1.88), v3(0.36, 1.16, 1.86)], [v3(-0.6, 1.1, 0.8), v3(0, 1.13, 0.8), v3(0.6, 1.1, 0.8)]], "rust_dark", "metal", smooth=True, close=False)
    loft(g, [[v3(-0.36, 1.14, 1.86), v3(0, 1.17, 1.88), v3(0.36, 1.14, 1.86)], [v3(-0.6, 1.08, 0.8), v3(0, 1.11, 0.8), v3(0.6, 1.08, 0.8)]], "soot", "metal", smooth=True, close=False, flip=True)
    bbox(g, (0, 1.03, 1.25), (0.34, 0.12, 0.8), "soot", "metal", 0.03)
    for sx in (-1, 1):
        for k in range(7):
            z, y = rng.uniform(-1.0, 0.6), rng.uniform(0.5, 0.92)
            P.blob(g, (sx * 0.752, y, z), (sx, 0, 0), rng.uniform(0.07, 0.17), rng.choice(["rust_dark", "rust_light", "soot"]), rng, mat="metal", k=9, off=0.004)
        for k in range(6 if sx < 0 else 3):
            c = (sx * 0.757, 0.6 + 0.04 * k + rng.uniform(-0.05, 0.05), 0.3 - k * 0.2 + rng.uniform(-0.05, 0.05))
            lathe(g, c, [(0.03, 0.0), (0.016, 0.004), (0.0, 0.006)], "steel_dark", sides=6, axis=(sx, 0, 0))
            lathe(g, c, [(0.013, 0.0062), (0.0, 0.0064)], "black", sides=5, axis=(sx, 0, 0))
    g.pop()
    # beside it: the lost wheel, crumbs of glass, a door mirror's rim
    g.push(euler_deg(-84, 25, 0), (-1.3, 0.1, 1.45))
    torus(g, (0, 0, 0), (0, 0, 1), 0.25, 0.055, "soot", "cloth", seg=16, sides=6)
    lathe(g, (0, 0, -0.03), [(0.2, 0.0), (0.19, 0.05), (0.08, 0.02), (0.0, 0.03)], "rust", sides=14, axis=(0, 0, 1))
    g.pop()
    for k in range(22):
        p = v3(rng.choice((-1, 1)) * rng.uniform(0.85, 1.45), 0.006, rng.uniform(-1.4, 1.2))
        a, r = rng.uniform(0, 6.28), rng.uniform(0.015, 0.045)
        g._oriented([p + v3(math.cos(a + j * 2.1) * r, 0, math.sin(a + j * 2.1) * r) for j in range(3)], v3(0, 1, 0), rng.choice(["grey_light", "window", "steel"]), 0, "metal")
    save(name, g, ((0, 0.8, 0), (1.9, 1.6, 4.3)))


def canvas_top(g, rng, z0, z1, w, y0, y1, color, dark):
    """Tarpaulin over steel bows: sags between them, laced down along the sides, open at the back."""
    n = 9
    rows = []
    for k in range(n):
        t = k / (n - 1)
        sag = 0.05 * (1 - abs(math.cos(math.pi * t * (n - 1) / 2)))
        row = []
        for x, y in ((w, 0.0), (w + 0.02, 0.45), (w * 0.98, 0.8), (w * 0.84, 0.95), (w * 0.45, 1.0), (0.0, 1.015)):
            row.append((x, y0 + (y1 - y0) * y - sag * (0.4 + 0.6 * y) - rng.uniform(0, 0.012)))
        pts = [v3(x, y, z0 + (z1 - z0) * t) for x, y in row] + [v3(-x, y, z0 + (z1 - z0) * t) for x, y in reversed(row[:-1])]
        rows.append(pts)
    loft(g, rows, color, "cloth", smooth=True, close=False, crease=70)
    inner = [[p * v3(0.985, 1.0, 1.0) - v3(0, 0.015, 0) for p in r] for r in rows]
    loft(g, inner, dark, "cloth", smooth=True, close=False, crease=70, flip=True)
    front = rows[-1]
    g._oriented(front, v3(0, 0, 1), color, 0, "cloth")
    for k in range(6):
        z = z0 + (z1 - z0) * (k + 0.5) / 6
        for sx in (-1, 1):
            rod(g, (sx * (w + 0.02), y0 + 0.04, z), (sx * (w + 0.035), y0 - 0.13, z), 0.009, "rope", "cloth", sides=3)


@tessellation(0.055, 20)
def lorry(name, paint, canvas, seed, load):
    """A two-axle lorry of the 1930s: bonnet with side louvres, a tall radiator, an upright cab with a visor, planked bed with
    stakes; with a canvas cover, or open with a load on it."""
    g = Geo()
    rng = random.Random(seed)
    open_ = load == "sacks"
    dark = "charcoal" if open_ else "camo_dark"
    for sx in (-1, 1):
        ibeam(g, (sx * 0.42, 0.72, -2.9), (sx * 0.42, 0.72, 2.5), 0.18, 0.08, 0.02, 0.02, "black", (0, 1, 0))
    # bonnet, radiator, cab
    loft(g, [body_ring(0.95, 0.74, 0.66, 1.32, 0.56, 1.46), body_ring(2.1, 0.76, 0.5, 1.26, 0.4, 1.4)], paint, "metal", smooth=True, cap1=True, crease=48)
    for sx in (-1, 1):
        for k in range(10):
            z = 1.12 + k * 0.085
            qbox(g, (sx * (0.664 - (z - 0.95) * 0.139), 1.08, z), (0.014, 0.26, 0.025), "black", "metal", "xXZ")
    bbox(g, (0, 1.08, 2.14), (0.78, 0.74, 0.1), "steel_dark", "metal", 0.04)
    qbox(g, (0, 1.07, 2.196), (0.62, 0.58, 0.01), "black", "metal", "Z")
    for k in range(11):
        qbox(g, (-0.28 + k * 0.056, 1.07, 2.205), (0.014, 0.58, 0.012), "steel_dark", "metal", "ZxX")
    lathe(g, (0, 1.45, 2.14), [(0.06, 0), (0.06, 0.03), (0.035, 0.05), (0.0, 0.055)], "steel", sides=8)
    cab = [[v3(x, y, z) for x, y in ((0.86, 0.82), (0.9, 1.4), (0.86, 2.05), (0.66, 2.2), (0.0, 2.24), (-0.66, 2.2), (-0.86, 2.05), (-0.9, 1.4), (-0.86, 0.82))]
           for z in (-0.55, 0.95)]
    loft(g, cab, paint, "metal", smooth=True, close=True, cap0=True, cap1=True, crease=35)
    with frame(g, (0, 0, 0.95), (1, 0, 0), (0, 0, 1)):
        for sx in (-1, 1):
            qbox(g, (sx * 0.41, 1.72, 0.008), (0.72, 0.5, 0.02), "black", "metal", "ZxXyY")
            qbox(g, (sx * 0.41, 1.72, 0.022), (0.64, 0.42, 0.01), "window", "metal", "Z")
            rod(g, (sx * 0.2, 1.96, 0.04), (sx * 0.42, 1.62, 0.04), 0.008, "black", sides=3)
        bbox(g, (0, 2.06, 0.12), (1.66, 0.03, 0.26), dark, "metal", 0.01, rot=euler_deg(14, 0, 0))      # sun visor
    for sx in (-1, 1):
        with frame(g, (sx * 0.892, 0, 0.2), (0, 0, -sx), (sx, 0, 0)):
            qbox(g, (0.0, 1.7, 0.0), (0.86, 0.52, 0.05), "black", "metal", "ZxXyY")
            qbox(g, (0.0, 1.7, 0.022), (0.76, 0.42, 0.02), "window", "metal", "Z")
            for x in (-0.5, 0.52):
                qbox(g, (x, 1.34, 0.012), (0.012, 1.02, 0.02), "black", "metal", "Z")
            rod(g, (0.32, 1.3, 0.05), (0.44, 1.3, 0.05), 0.014, "steel")
        rod(g, (sx * 0.9, 1.85, 0.93), (sx * 1.12, 1.9, 1.0), 0.01, "black", sides=4)
        lathe(g, (sx * 1.12, 1.9, 0.99), [(0.0, 0.0), (0.085, 0.004), (0.085, 0.02), (0.0, 0.026)], "steel", sides=10, axis=(0, 0, -1))
        fender(g, sx * 0.84, 1.62, 0.46, 0.36, dark, True, 0.34)
        bbox(g, (sx * 0.9, 0.5, 0.35), (0.34, 0.04, 1.0), "black", "metal", 0.012)
        wheel(g, (sx * 0.84, 0.46, 1.62), sx, r=0.46, w=0.2, hub="lacquer_red" if open_ else paint, rim_r=0.26, sides=16)
        for dx in (0.0, 0.24):
            wheel(g, (sx * (0.66 + dx), 0.46, -1.85), sx, r=0.46, w=0.2, hub="lacquer_red" if open_ else paint, rim_r=0.26, sides=16)
        headlamp(g, (sx * 0.62, 1.12, 2.14), 0.14, (sx * 0.62, 0.82, 1.98))
        bbox(g, (sx * 0.9, 1.02, -1.85), (0.36, 0.03, 1.15), "black", "metal", 0.01)      # mudguard under the bed
    bbox(g, (0, 0.62, 2.4), (1.75, 0.16, 0.1), dark, "metal", 0.03)
    plate(g, (0, 0.62, 2.455), 1)
    # bed: planks, drop sides with stakes
    zb0, zb1, wb = -3.0, -0.72, 1.06
    for k in range(9):
        x = -wb + (k + 0.5) * 2 * wb / 9
        qbox(g, (x, 1.12, (zb0 + zb1) / 2), (2 * wb / 9 - 0.015, 0.06, zb1 - zb0), rng.choice(["wood", "wood_dark", "sandbag_dark"]), "cloth", "yYzZ")
    for z in (-2.7, -1.85, -1.0):
        qbox(g, (0, 1.03, z), (2 * wb, 0.1, 0.1), "wood_dark", "cloth")
    for sx in (-1, 1):
        for k in range(3):
            bbox(g, (sx * wb, 1.26 + k * 0.17, (zb0 + zb1) / 2), (0.04, 0.155, zb1 - zb0), rng.choice(["wood", "wood_dark", "wood"]) if open_ else paint, "cloth", 0.012)
        for z in (-2.9, -2.14, -1.4, -0.8):
            qbox(g, (sx * (wb + 0.035), 1.4, z), (0.03, 0.62, 0.08), "black", "metal")
    for k in range(3):
        bbox(g, (0, 1.26 + k * 0.17, zb1), (2 * wb, 0.155, 0.04), "wood_dark", "cloth", 0.012)
    if load != "sacks":
        for k in range(3):
            bbox(g, (0, 1.26 + k * 0.17, zb0), (2 * wb, 0.155, 0.04), "wood" if open_ else paint, "cloth", 0.012)
    plate(g, (0.7, 0.95, zb0 - 0.05), -1, 0.4)
    if canvas:
        canvas_top(g, rng, zb0, zb1, wb + 0.03, 1.66, 2.72, canvas, dark)
        for z in (zb0 + 0.02, -1.85, zb1 - 0.03):
            curve_tube(g, [(wb, 1.6, z), (wb, 2.45, z), (wb * 0.75, 2.62, z), (0, 2.68, z), (-wb * 0.75, 2.62, z), (-wb, 2.45, z), (-wb, 1.6, z)], 0.02, "black", sides=5)
        for x, y, z in ((-0.5, 1.42, -1.2), (0.45, 1.42, -1.25), (0.0, 1.42, -2.0)):
            box_crate(g, (x, y - 0.27, z), 0.55, rng)
    elif load == "sacks":
        for c in ((-0.55, 1.33, -1.1), (0.15, 1.33, -1.15), (0.75, 1.33, -1.2), (-0.45, 1.33, -1.75), (0.4, 1.33, -1.8), (-0.1, 1.33, -2.5), (0.7, 1.33, -2.45), (-0.2, 1.6, -1.35), (0.45, 1.6, -1.4), (-0.35, 1.6, -1.95)):
            filled_sack(g, c, 0.8, 0.5, 0.34, rng.choice(["sandbag", "sandbag_dark", "sandbag_light"]), rng, rot=euler_deg(rng.uniform(-4, 4), rng.uniform(60, 120), rng.uniform(-6, 6)))
        beam(g, (-1.0, 1.05, zb0), (-1.0, 0.45, zb0 - 0.06), 0.1, 0.03, "wood", "cloth")
        for k in range(3):                              # the tailboard hangs down
            bbox(g, (0, 0.98 - k * 0.17, zb0 - 0.05), (2 * wb, 0.155, 0.04), "wood", "cloth", 0.012)
    save(name, g, ((0, 0.9, 0.85), (1.95, 1.8, 3.1)), ((0, 1.35, -1.85), (2.2, 2.7, 2.35)))


def box_crate(g, c, s, rng, turn=0.0, h=None):
    """A plain packing case: boards, battens round the edges."""
    h = h or s
    R = euler_deg(0, turn, 0)
    c = v3(c)
    bbox(g, c + v3(0, h / 2, 0), (s * 0.95, h * 0.96, s * 0.95), rng.choice(["wood", "sandbag_dark"]), "cloth", 0.01, rot=R)
    for sx in (-1, 1):
        for sz in (-1, 1):
            bbox(g, c + R @ v3(sx * s * 0.46, h / 2, sz * s * 0.46), (s * 0.12, h, s * 0.12), "wood_dark", "cloth", 0.008, rot=R)
    for sy in (0.07, 0.93):
        for sz in (-1, 1):
            qbox(g, c + R @ v3(0, h * sy, sz * s * 0.475), (s * 0.84, h * 0.13, s * 0.05), "wood_dark", "cloth", "ZzyY", rot=R)
            qbox(g, c + R @ v3(sz * s * 0.475, h * sy, 0), (s * 0.05, h * 0.13, s * 0.84), "wood_dark", "cloth", "xXyY", rot=R)
    qbox(g, c + R @ v3(0, h / 2, s * 0.482), (s * 0.36, h * 0.2, 0.004), "black" if rng.random() < 0.5 else "red_dark", "cloth", "Z", rot=R)


@tessellation(0.045, 18)
def handcart():
    """A two-wheeled handcart, set down on its shafts, with sacks, a milk churn and a suitcase."""
    g = Geo()
    rng = random.Random(31)
    g.push(euler_deg(9, 0, 0), (0, 0.0, 0))
    for sx in (-1, 1):
        c = v3(sx * 0.62, 0.47, 0)
        torus(g, c, (1, 0, 0), 0.43, 0.035, "wood_dark", "cloth", seg=20, sides=6)
        torus(g, c, (1, 0, 0), 0.462, 0.013, "rust_dark", seg=20, sides=4)
        lathe(g, c - v3(0.09, 0, 0), [(0.05, 0), (0.085, 0.03), (0.085, 0.15), (0.05, 0.18)], "wood_dark", "cloth", sides=8, axis=(1, 0, 0))
        for k in range(10):
            a = 2 * math.pi * k / 10
            d = v3(0, math.sin(a), math.cos(a))
            beam(g, c + d * 0.07, c + d * 0.42, 0.035, 0.022, "wood", "cloth", up=(1, 0, 0), faces="xXzZ")
        beam(g, (sx * 0.42, 0.62, -0.95), (sx * 0.42, 0.62, 1.95), 0.06, 0.07, "wood", "cloth")
        for z in (-0.8, 0.0, 0.8):
            beam(g, (sx * 0.47, 0.6, z), (sx * 0.52, 0.98, z), 0.05, 0.035, "wood_dark", "cloth")
        for k in range(2):
            bbox(g, (sx * (0.5 + k * 0.012), 0.76 + k * 0.15, 0), (0.025, 0.13, 1.8), rng.choice(["wood", "wood_dark"]), "cloth", 0.008)
    rod(g, (-0.7, 0.47, 0), (0.7, 0.47, 0), 0.03, "rust_dark", sides=6)
    rod(g, (-0.46, 0.63, 1.9), (0.46, 0.63, 1.9), 0.022, "wood_dark", "cloth", sides=6)
    for k in range(6):
        bbox(g, (-0.42 + (k + 0.5) * 0.14, 0.68, 0), (0.13, 0.03, 1.85), rng.choice(["wood", "wood_dark", "sandbag_dark"]), "cloth", 0.008)
    for zs in (-1, 1):
        bbox(g, (0, 0.8, zs * 0.92), (0.92, 0.2, 0.03), "wood_dark", "cloth", 0.01)
    filled_sack(g, (-0.18, 0.86, -0.45), 0.72, 0.42, 0.34, "sandbag", rng, rot=euler_deg(0, 80, 4))
    filled_sack(g, (0.2, 0.87, -0.3), 0.72, 0.42, 0.34, "sandbag_light", rng, rot=euler_deg(4, 95, -5))
    filled_sack(g, (0.0, 1.11, -0.4), 0.7, 0.42, 0.32, "sandbag_dark", rng, rot=euler_deg(-4, 20, 3))
    lathe(g, (0.22, 0.7, 0.55), [(0.14, 0.0), (0.15, 0.03), (0.15, 0.36), (0.09, 0.46), (0.09, 0.52), (0.115, 0.53), (0.11, 0.58), (0.0, 0.6)], "steel", sides=12)
    bbox(g, (-0.2, 0.83, 0.5), (0.24, 0.3, 0.62), "leather", "cloth", 0.035)
    for z in (0.34, 0.66):
        bbox(g, (-0.2, 0.83, z), (0.25, 0.31, 0.03), "brown_dark", "cloth", 0.01)
    g.pop()
    save("handcart", g, ((0, 0.55, 0.1), (1.35, 1.1, 2.2)))


@tessellation(0.03, 18)
def bicycle():
    """A black roadster leaning to one side (against a wall at x = -0.35), a crate with bottles on the carrier."""
    g = Geo()
    g.push(euler_deg(0, 0, 13), (0.08, 0, 0))
    C = "black"
    R = 0.33
    for z in (-0.53, 0.55):
        c = v3(0, R + 0.02, z)
        torus(g, c, (1, 0, 0), R, 0.02, "tire", "cloth", seg=22, sides=5)
        torus(g, c, (1, 0, 0), R - 0.03, 0.011, "steel", seg=22, sides=4)
        rod(g, c - v3(0.06, 0, 0), c + v3(0.06, 0, 0), 0.02, "steel_dark")
        for k in range(12):
            a = 2 * math.pi * k / 12
            rod(g, c + v3(0.02 * (-1) ** k, 0, 0), c + v3(0, math.sin(a), math.cos(a)) * (R - 0.03), 0.0032, "steel", sides=3)
        arc = [c + v3(0, math.sin(a) * (R + 0.045), math.cos(a) * (R + 0.045)) for a in np.linspace(math.radians(5 if z < 0 else 30), math.radians(150 if z < 0 else 165), 9)]
        rows = [[p + v3(-0.03, -0.006, 0), p, p + v3(0.03, -0.006, 0)] for p in arc]
        loft(g, rows, C, "metal", smooth=True, close=False)
        loft(g, rows, C, "metal", smooth=True, close=False, flip=True)
    hub_r, hub_f, crank = v3(0, 0.35, -0.53), v3(0, 0.35, 0.55), v3(0, 0.3, -0.08)
    seat, head0, head1 = v3(0, 0.82, -0.25), v3(0, 0.66, 0.38), v3(0, 0.88, 0.32)
    for a, b, r in ((crank, seat, 0.016), (crank, head0, 0.017), (seat - v3(0, 0.04, 0), head1 - v3(0, 0.05, 0), 0.016), (head0, head1 + v3(0, 0.1, -0.03), 0.018)):
        rod(g, a, b, r, C, sides=7)
    for sx in (-0.035, 0.035):
        rod(g, hub_r + v3(sx, 0, 0), crank + v3(sx, 0, 0), 0.01, C)
        rod(g, hub_r + v3(sx, 0, 0), seat - v3(-sx * 0.4, 0.05, 0), 0.009, C)
        curve_tube(g, [hub_f + v3(sx, 0, 0), hub_f + v3(sx, 0.18, -0.07), head0 + v3(sx * 0.6, 0.0, 0)], 0.011, C, sides=5)
    curve_tube(g, [(-0.28, 0.99, 0.12), (-0.24, 1.02, 0.26), (-0.08, 1.0, 0.32), (0.08, 1.0, 0.32), (0.24, 1.02, 0.26), (0.28, 0.99, 0.12)], 0.011, "steel", sides=6)
    for sx in (-1, 1):
        rod(g, (sx * 0.28, 0.99, 0.13), (sx * 0.29, 0.985, 0.02), 0.017, "brown_dark", "cloth", sides=6)
    g.rbox(seat + v3(0, 0.1, -0.03), (0.15, 0.05, 0.25), "leather", 0, "cloth", bevel=0.022)
    rod(g, seat, seat + v3(0, 0.09, 0), 0.013, "steel")
    torus(g, crank + v3(0.045, 0, 0), (1, 0, 0), 0.09, 0.008, "steel_dark", seg=16, sides=4)
    rod(g, crank + v3(0.06, 0, 0), crank + v3(0.06, -0.14, 0.08), 0.009, "steel")
    rod(g, crank - v3(0.06, 0, 0), crank + v3(-0.06, 0.14, -0.08), 0.009, "steel")
    for d in ((0.1, -0.14, 0.08), (-0.1, 0.14, -0.08)):
        qbox(g, crank + v3(*d), (0.09, 0.02, 0.06), "black", "metal")
    headlamp(g, (0, 0.94, 0.42), 0.045)
    for x in (-0.06, 0.0, 0.06):                          # carrier with a crate
        rod(g, (x, 0.76, -0.3), (x, 0.76, -0.76), 0.007, C, sides=4)
    for sx in (-1, 1):
        rod(g, (sx * 0.06, 0.76, -0.72), (sx * 0.05, 0.36, -0.55), 0.007, C, sides=4)
    for k in range(4):
        dx, dz, wx, wz = ((0, 0.16, 0.3, 0.02), (0, -0.16, 0.3, 0.02), (0.15, 0, 0.02, 0.32), (-0.15, 0, 0.02, 0.32))[k]
        qbox(g, (dx, 0.85, -0.55 + dz), (wx, 0.16, wz), "wood", "cloth")
    qbox(g, (0, 0.78, -0.55), (0.3, 0.02, 0.32), "wood_dark", "cloth", "yY")
    for x, z in ((-0.07, -0.62), (0.05, -0.6), (-0.04, -0.49), (0.08, -0.48)):
        lathe(g, (x, 0.79, z), [(0.036, 0), (0.036, 0.14), (0.014, 0.2), (0.014, 0.26), (0.0, 0.262)], "dark_green", "metal", sides=7)
    g.pop()
    save("bicycle", g)


# ---------------------------------------------------------------------------
# street furniture
# ---------------------------------------------------------------------------

def poster(g, rng, w, h):
    """A bill in a wall frame (x right, y up, 0..w, 0..h): paper, a picture of flat shapes and lines of print."""
    paper = rng.choice(["cream", "cream", "grey_light", "straw", "red_dark", "olive"])
    ink = "black" if paper not in ("red_dark", "olive") else "cream"
    accent = rng.choice(["red_dark", "red", "dark_green", "denim", "black"]) if paper != "red_dark" else "cream"
    pieces = [(0, 0, w, h, paper, 0.0)]
    kind = rng.randrange(4)
    if kind == 0:                                       # a big disc and rays
        pieces += [(w * 0.12, h * 0.4, w * 0.76, h * 0.46, accent, 0.002), (w * 0.3, h * 0.5, w * 0.4, h * 0.27, paper, 0.004)]
    elif kind == 1:                                     # a bold bar across
        pieces += [(0, h * 0.62, w, h * 0.22, accent, 0.002), (w * 0.1, h * 0.69, w * 0.8, h * 0.08, paper, 0.004)]
    elif kind == 2:                                     # a skyline
        for k in range(5):
            pieces.append((w * (0.08 + k * 0.17), h * 0.42, w * 0.13, h * rng.uniform(0.16, 0.42), accent, 0.002))
    else:
        pieces += [(w * 0.1, h * 0.76, w * 0.8, h * 0.12, ink, 0.002), (w * 0.28, h * 0.42, w * 0.44, h * 0.28, accent, 0.002)]
    y = h * 0.34
    while y > h * 0.08:
        pieces.append((w * 0.12, y, w * rng.uniform(0.45, 0.76), h * 0.028, ink, 0.002))
        y -= h * 0.062
    return pieces


@tessellation(0.09, 26)
def ad_column():
    """An advertising column: a stone foot, bills pasted over bills all round, a sheet-metal canopy with a small dome."""
    g = Geo()
    rng = random.Random(77)
    r = 0.7
    lathe(g, (0, 0, 0), [(r + 0.12, 0.0), (r + 0.12, 0.22), (r + 0.06, 0.28), (r + 0.06, 0.42), (r, 0.46)], "granite", "stone", sides=26, crease=40)
    lathe(g, (0, 0, 0), [(r, 0.44), (r, 2.9)], "plaster_dark", "stone", sides=26)
    lathe(g, (0, 0, 0), [(r, 2.86), (r + 0.05, 2.9), (r + 0.05, 2.98), (r + 0.2, 3.04), (r + 0.22, 3.1), (r + 0.16, 3.15), (0.42, 3.3), (0.3, 3.36), (0.3, 3.5), (0.33, 3.52)], "dark_green", sides=26, crease=35)
    lathe(g, (0, 3.52, 0), [(0.33, 0.0), (0.31, 0.12), (0.22, 0.24), (0.06, 0.31), (0.05, 0.4), (0.075, 0.44), (0.0, 0.52)], "verdigris", sides=20)
    a = 0.1
    layer = 0
    while a < 2 * math.pi - 0.05:                       # two rows of bills, some of them over the edge of another
        w = rng.uniform(0.62, 0.95)
        for y0, hh in ((0.62, rng.uniform(0.95, 1.1)), (1.72, rng.uniform(0.95, 1.12))):
            off = 0.004 + 0.003 * (layer % 3)
            layer += 1
            for px, py, pw, ph, col, up in poster(g, rng, w, hh):
                n = max(1, int(math.ceil(pw / 0.17)))
                pa = a + px / r + rng.uniform(-0.0, 0.0)
                rows = []
                for k in range(n + 1):
                    t = pa + pw / r * k / n
                    d = v3(math.sin(t), 0, math.cos(t))
                    rows.append([d * (r + off + up) + v3(0, y0 + py, 0), d * (r + off + up) + v3(0, y0 + py + ph, 0)])
                loft(g, rows, col, "cloth", smooth=True, close=False, flip=True)
        a += w / r + rng.uniform(-0.01, 0.05)
    save("ad_column", g, ((0, 1.5, 0), (1.5, 3.0, 1.5)))


@tessellation(0.05, 12)
def wire_pole():
    """A timber telegraph pole: two cross-arms with porcelain insulators, climbing irons, a junction box and tar at the foot.
    The wires hang from the arms at x = +-0.32 / +-0.72, y = 6.98 and 6.38 (scripts/world/street_life.gd)."""
    g = Geo()
    lathe(g, (0, 0, 0), [(0.15, 0.0), (0.145, 0.6)], "soot", "cloth", sides=10)
    lathe(g, (0, 0, 0), [(0.145, 0.6), (0.105, 7.4), (0.0, 7.5)], "wood_dark", "cloth", sides=10)
    for y in (6.85, 6.25):
        bbox(g, (0, y, 0.13), (1.75, 0.12, 0.09), "wood", "cloth", 0.012)
        for sx in (-1, 1):
            beam(g, (sx * 0.5, y - 0.05, 0.13), (0, y - 0.42, 0.1), 0.035, 0.01, "rust_dark", "metal")
            for x in (0.32, 0.72):
                lathe(g, (sx * x, y + 0.06, 0.13), [(0.012, 0.0), (0.012, 0.05), (0.045, 0.06), (0.05, 0.09), (0.028, 0.11), (0.04, 0.13), (0.03, 0.17), (0.0, 0.18)], "white", "cloth", sides=8)
    for k in range(9):
        y = 2.6 + k * 0.42
        sx = 1 if k % 2 else -1
        rod(g, (sx * 0.1, y, 0), (sx * 0.27, y + 0.02, 0), 0.012, "rust")
    bbox(g, (0, 2.05, 0.18), (0.3, 0.42, 0.14), "grey", "metal", 0.02)
    curve_tube(g, [(0.08, 2.26, 0.14), (0.12, 3.5, 0.1), (0.1, 6.2, 0.1)], 0.014, "black", "cloth", sides=4)
    quad(g, [(-0.08, 1.5, 0.147), (0.08, 1.5, 0.147), (0.08, 1.74, 0.146), (-0.08, 1.74, 0.146)], "cream", "cloth")
    save("wire_pole", g, ((0, 1.5, 0), (0.34, 3, 0.34)))


@tessellation(0.06, 14)
def tram_mast(name, arms):
    """A steel mast for the tram's overhead line: fluted foot, a bracket arm of 3.4 m (one or both sides) with stays and a
    scroll; the wire hangs at x = 3.4, y = 5.35."""
    g = Geo()
    C = "dark_green"
    lathe(g, (0, 0, 0), [(0.24, 0.0), (0.24, 0.1), (0.19, 0.16), (0.17, 0.7), (0.2, 0.76), (0.14, 0.86), (0.12, 1.4)], C, sides=12)
    lathe(g, (0, 0, 0), [(0.12, 1.4), (0.085, 6.7), (0.12, 6.74), (0.12, 6.8), (0.05, 6.86), (0.075, 6.95), (0.0, 7.05)], C, sides=12)
    for band in (2.6, 5.2):
        lathe(g, (0, band, 0), [(0.1, 0), (0.135, 0.03), (0.135, 0.07), (0.1, 0.1)], C, sides=12)
    lathe(g, (0, 1.05, 0), [(0.134, 0.0), (0.129, 0.28)], "cream", sides=12)
    lathe(g, (0, 1.33, 0), [(0.129, 0.0), (0.126, 0.14)], "red_dark", sides=12)
    for s in ((1,) if arms == 1 else (1, -1)):
        rod(g, (0, 5.75, 0), (s * 3.55, 5.75, 0), 0.034, C, sides=8)
        rod(g, (0, 6.62, 0), (s * 2.6, 5.78, 0), 0.012, "steel_dark")
        rod(g, (0, 6.62, 0), (s * 1.2, 5.78, 0), 0.012, "steel_dark")
        pts = []
        for i in range(12):
            t = i / 11
            a = math.pi * 1.5 * t
            rr = 0.32 * (1 - 0.62 * t)
            pts.append((s * (0.14 + 0.5 * t + math.sin(a) * rr), 5.38 + 0.12 * t + (1 - math.cos(a)) * rr * 0.4, 0))
        curve_tube(g, pts, 0.014, C, sides=4)
        rod(g, (s * 3.4, 5.75, 0), (s * 3.4, 5.36, 0), 0.012, "steel_dark")
        lathe(g, (s * 3.4, 5.5, 0), [(0.02, 0), (0.05, 0.03), (0.05, 0.09), (0.02, 0.12)], "brown_dark", "cloth", sides=8)
    save(name, g, ((0, 1.5, 0), (0.42, 3, 0.42)))


@tessellation(0.035, 14)
def street_pump():
    """A cast-iron street pump with a long lever, a lion's spout and a stone basin with a bucket."""
    g = Geo()
    C = "dark_green"
    lathe(g, (0, 0, 0), [(0.26, 0.0), (0.26, 0.08), (0.2, 0.14), (0.18, 0.5), (0.21, 0.55), (0.15, 0.64), (0.14, 1.36), (0.19, 1.42), (0.19, 1.5), (0.14, 1.56), (0.16, 1.68), (0.1, 1.82), (0.035, 1.88), (0.05, 1.95), (0.0, 2.02)], C, sides=14)
    curve_tube(g, [(0, 1.18, 0.12), (0, 1.2, 0.3), (0, 1.14, 0.42), (0, 1.02, 0.44)], 0.035, C, sides=8, r_end=0.045)
    curve_tube(g, [(0.13, 1.44, 0), (0.3, 1.52, 0), (0.42, 1.36, 0), (0.46, 0.9, 0), (0.5, 0.66, 0)], 0.018, C, sides=6)
    g.sphere((0.5, 0.63, 0), (0.035, 0.05, 0.035), C, 0, "metal", rings=4, segs=8)
    ring = lambda w, d, y: [v3(-w, y, 0.18), v3(w, y, 0.18), v3(w, y, 0.18 + d), v3(-w, y, 0.18 + d)]
    pts = fillet_poly(ring(0.36, 0.72, 0.0), [0.06] * 4, 3)
    loft(g, [pts, [p + v3(0, 0.34, 0) for p in pts]], "granite", "stone", smooth=True, crease=40)
    inner = fillet_poly([v3(-0.28, 0.34, 0.26), v3(0.28, 0.34, 0.26), v3(0.28, 0.34, 0.82), v3(-0.28, 0.34, 0.82)], [0.04] * 4, 3)
    loft(g, [[p + v3(0, 0.34, 0) for p in pts], inner], "granite", "stone", smooth=False)
    loft(g, [inner, [p - v3(0, 0.14, 0) for p in inner]], "concrete_dark", "stone", smooth=True)
    g.poly([p - v3(0, 0.06, 0) for p in inner], "water_light", 0, "metal")
    lathe(g, (0.52, 0.0, 0.55), [(0.11, 0.0), (0.15, 0.26), (0.158, 0.27), (0.14, 0.26), (0.105, 0.04), (0.0, 0.04)], "steel", sides=14)
    curve_tube(g, [(0.37, 0.26, 0.55), (0.4, 0.14, 0.7), (0.52, 0.09, 0.74), (0.64, 0.14, 0.7), (0.67, 0.26, 0.55)], 0.006, "steel_dark", sides=4)
    save("street_pump", g, ((0, 0.9, 0.0), (0.5, 1.8, 0.5)), ((0, 0.2, 0.55), (0.8, 0.4, 0.8)))


@tessellation(0.03, 14)
def post_box():
    """A letter box on a post: rounded lid, flap, a plate with the times and a post horn."""
    g = Geo()
    C = "gold_dark"
    lathe(g, (0, 0, 0), [(0.17, 0.0), (0.17, 0.05), (0.06, 0.1), (0.05, 0.75)], "black", sides=10)
    sec = lambda y, k: fillet_poly([v3(-0.23 * k, y, -0.16 * k), v3(0.23 * k, y, -0.16 * k), v3(0.23 * k, y, 0.16 * k), v3(-0.23 * k, y, 0.16 * k)], [0.04 * k] * 4, 3)
    loft(g, [sec(0.72, 0.9), sec(0.76, 1.0), sec(1.36, 1.0), sec(1.37, 1.07), sec(1.41, 1.07), sec(1.47, 0.85), sec(1.5, 0.4)], C, "metal", smooth=True, cap0=True, cap1=True, crease=40)
    bbox(g, (0, 1.26, 0.17), (0.34, 0.06, 0.03), "bronze_dark", "metal", 0.01)
    qbox(g, (0, 1.23, 0.165), (0.3, 0.03, 0.01), "black", "metal", "Z")
    qbox(g, (0, 0.95, 0.163), (0.2, 0.16, 0.008), "white", "metal", "ZxXyY")
    for k in range(4):
        qbox(g, (-0.01, 1.0 - k * 0.032, 0.169), (0.14, 0.01, 0.002), "black", "metal", "Z")
    torus(g, (0, 1.12, 0.168), (0, 0, 1), 0.045, 0.009, "black", seg=14, sides=4)
    curve_tube(g, [(0.045, 1.12, 0.17), (0.06, 1.16, 0.17), (0.1, 1.18, 0.17)], 0.008, "black", sides=4, r_end=0.02)
    save("post_box", g, ((0, 0.75, 0), (0.46, 1.5, 0.34)))


@tessellation(0.045, 16)
def bins():
    """Two zinc dustbins and a tipped one, with refuse, a broken chair and bundled papers."""
    g = Geo()
    rng = random.Random(41)

    def bin_(c, R, lid=True, open_=False):
        g.push(R, c)
        prof = [(0.22, 0.0), (0.225, 0.04), (0.25, 0.07)]
        for k in (0, 2, 4):
            y = 0.12 + k * 0.12
            prof += [(0.252 + k * 0.006, y), (0.262 + k * 0.006, y + 0.03), (0.254 + k * 0.006, y + 0.06)]
        prof += [(0.285, 0.74), (0.295, 0.76), (0.285, 0.78)]
        lathe(g, (0, 0, 0), prof, "steel_dark", sides=13, crease=60)
        lathe(g, (0, 0, 0), [(0.28, 0.78), (0.26, 0.5), (0.0, 0.45)], "charcoal", sides=13)
        if lid:
            lathe(g, (0.02, 0.76, 0.0), [(0.31, 0.0), (0.315, 0.03), (0.29, 0.06), (0.1, 0.11), (0.0, 0.115)], "steel_dark", sides=13)
            curve_tube(g, [(-0.05, 0.86, 0), (-0.04, 0.92, 0), (0.08, 0.92, 0), (0.09, 0.86, 0)], 0.01, "steel_dark", sides=4)
        for sx in (-1, 1):
            curve_tube(g, [(sx * 0.27, 0.5, -0.06), (sx * 0.33, 0.52, -0.04), (sx * 0.33, 0.52, 0.04), (sx * 0.27, 0.5, 0.06)], 0.01, "steel_dark", sides=4)
        g.pop()
    bin_((-0.55, 0, 0.0), np.eye(3))
    bin_((0.12, 0, 0.06), euler_deg(0, 40, 2), lid=False)
    bin_((0.75, 0.27, 0.35), euler_deg(0, 30, 92), lid=False)
    for k in range(9):
        c = (0.12 + rng.uniform(-0.12, 0.12), 0.74 + rng.uniform(0, 0.1), 0.06 + rng.uniform(-0.12, 0.12)) if k < 5 else (0.35 + rng.uniform(-0.3, 0.35), 0.05, 0.6 + rng.uniform(-0.15, 0.25))
        g.box(c, (rng.uniform(0.08, 0.2), 0.03, rng.uniform(0.08, 0.2)), rng.choice(["cream", "sandbag_dark", "brown", "grey_light"]), 0, "cloth", rot=euler_deg(rng.uniform(-50, 50), rng.uniform(0, 180), rng.uniform(-50, 50)))
    for k in range(4):
        bbox(g, (-1.05 + rng.uniform(-0.02, 0.02), 0.05 + k * 0.085, 0.05), (0.3, 0.08, 0.4), rng.choice(["cream", "grey_light", "plaster"]), "cloth", 0.01, rot=euler_deg(0, rng.uniform(-8, 8), 0))
    rod(g, (-1.05, 0.37, -0.16), (-1.05, 0.37, 0.26), 0.006, "rope", "cloth")
    save("bins", g, ((-0.25, 0.42, 0.02), (1.3, 0.84, 0.6)))


@tessellation(0.06, 14)
def coal_sacks():
    """Coal sacks thrown on a heap, one burst open, a shovel stuck in the coal."""
    g = Geo()
    rng = random.Random(43)
    for c, r in (((-0.65, 0.17, 0.1), (0, 85, 0)), ((-0.1, 0.17, 0.0), (0, 100, 3)), ((0.5, 0.17, 0.08), (0, 80, 0)), ((-0.4, 0.45, 0.05), (4, 95, 0)), ((0.2, 0.45, 0.0), (-4, 78, 0)), ((-0.1, 0.72, 0.03), (0, 30, 4)), ((1.15, 0.2, 0.25), (0, 20, 8))):
        filled_sack(g, c, 0.85, 0.52, 0.34, rng.choice(["leather_fold", "sandbag_dark", "charcoal"]), rng, rot=euler_deg(*r))
    for k in range(26):
        a, d = rng.uniform(0, 2 * math.pi), abs(rng.gauss(0, 0.32))
        P.stone(g, (1.5 + math.cos(a) * d, 0.04 + max(0, 0.18 - d * 0.35), 0.62 + math.sin(a) * d), rng.uniform(0.05, 0.11), "soot" if k % 3 else "black", rng, "stone", 0.8, 6, 4)
    beam(g, (1.55, 0.12, 0.6), (1.25, 1.15, 0.25), 0.035, 0.035, "wood", "cloth")
    g.box((1.6, 0.1, 0.66), (0.24, 0.02, 0.28), "steel_dark", 0, "metal", rot=euler_deg(62, 40, 0))
    save("coal_sacks", g, ((-0.05, 0.4, 0.05), (1.75, 0.8, 0.9)))


@tessellation(0.06, 14)
def crate_stack():
    """Packing cases under a tarpaulin, a barrel and coils of rope beside them."""
    g = Geo()
    rng = random.Random(47)
    for c, s, t in (((-0.7, 0, 0), 0.95, 3), ((0.35, 0, -0.03), 0.9, -5), ((-0.55, 0.95, 0.02), 0.75, 12), ((1.2, 0, 0.12), 0.62, 20), ((0.32, 0.9, 0.0), 0.6, -14)):
        box_crate(g, c, s, rng, t)
    top = []
    for k in range(6):                                  # the tarpaulin, thrown over the left stack
        z = -0.6 + k * 0.24
        row = []
        for x, y in ((-1.32, 0.52), (-1.22, 1.0), (-1.0, 1.7), (-0.6, 1.76), (-0.15, 1.72), (-0.08, 1.3)):
            row.append(v3(x + rng.uniform(-0.03, 0.03), y + (0.0 if 0 < k < 5 else -0.24) + rng.uniform(-0.03, 0.02), z))
        top.append(row)
    loft(g, top, "olive_dark", "cloth", smooth=True, close=False, crease=80)
    loft(g, top, "olive_dark", "cloth", smooth=True, close=False, crease=80, flip=True)
    curve_tube(g, [(-1.31, 0.62, 0.12), (-1.22, 1.02, 0.12), (-1.01, 1.71, 0.12), (-0.6, 1.775, 0.12), (-0.15, 1.73, 0.12), (-0.07, 1.3, 0.12)], 0.014, "rope", "cloth", sides=5)
    for k in range(4):
        torus(g, (0.95, 0.05 + k * 0.05, 0.62), UP, 0.2 + 0.015 * (k % 2), 0.026, "rope", "cloth", seg=16, sides=5)
    save("crate_stack", g, ((-0.3, 0.85, 0), (2.1, 1.7, 1.1)), ((1.15, 0.35, 0.1), (0.8, 0.7, 0.8)))


@tessellation(0.09, 10)
def scaffold():
    """Timber scaffolding in front of a house (its back at z = 0): poles lashed with rope, three plank floors with bricks and
    buckets, a ladder and torn sacking hung from the top."""
    g = Geo()
    rng = random.Random(53)
    W, D, H = 6.4, 1.15, 7.4
    for x in (-W / 2, 0, W / 2):
        for z in (0.18, D):
            beam(g, (x + rng.uniform(-0.03, 0.03), 0, z), (x + rng.uniform(-0.05, 0.05), H + rng.uniform(-0.2, 0.5), z + rng.uniform(-0.03, 0.03)), 0.12, 0.12, rng.choice(["wood", "wood_dark"]), "cloth", bevel=0.035)
    for fl, y in enumerate((2.3, 4.45, 6.6)):
        for z in (0.18, D):
            beam(g, (-W / 2 - 0.3, y - 0.08, z + 0.09), (W / 2 + 0.3, y - 0.08 + rng.uniform(-0.03, 0.03), z + 0.09), 0.1, 0.1, "wood_dark", "cloth", bevel=0.03)
        for x in (-W / 2, -W / 4, 0, W / 4, W / 2):
            beam(g, (x, y, 0.05), (x, y, D + 0.25), 0.09, 0.09, "wood_dark", "cloth", bevel=0.025)
        for k in range(4):
            z = 0.2 + k * 0.27
            x0 = -W / 2 - rng.uniform(0.0, 0.3)
            xm = rng.uniform(-0.6, 0.6)
            for xa, xb in ((x0, xm), (xm + 0.02, W / 2 + rng.uniform(0.0, 0.3))):
                if fl == 1 and k == 3 and xa > 0:
                    continue
                qbox(g, ((xa + xb) / 2, y + 0.07 + rng.uniform(-0.006, 0.006), z), (xb - xa, 0.045, 0.25), rng.choice(["wood", "wood_dark", "sandbag_dark", "wood"]), "cloth")
        beam(g, (-W / 2 - 0.2, y + 1.0, D + 0.07), (W / 2 + 0.2, y + 1.0, D + 0.07), 0.07, 0.07, "wood", "cloth", bevel=0.02)
        for x in (-W / 2, 0, W / 2):
            for z in (0.18, D):
                lathe(g, (x, y - 0.17, z), [(0.09, 0), (0.1, 0.03), (0.09, 0.06), (0.1, 0.09), (0.09, 0.12)], "rope", "cloth", sides=8)
    for a, b in (((-W / 2, 0.2, D + 0.1), (0, 4.4, D + 0.1)), ((W / 2, 2.4, D + 0.1), (0, 6.6, D + 0.1))):
        beam(g, a, b, 0.08, 0.08, "wood_dark", "cloth", bevel=0.02)
    for a, b in (((1.35, 0, D + 0.75), (1.6, 3.2, D - 0.1)), ((-1.6, 2.36, D - 0.25), (-1.9, 5.4, 0.45))):
        a, b = v3(a), v3(b)
        for sx in (-0.21, 0.21):
            beam(g, a + v3(sx, 0, 0), b + v3(sx, 0, 0), 0.055, 0.04, "wood", "cloth")
        for k in range(1, 10):
            p = a + (b - a) * k / 10
            rod(g, p - v3(0.21, 0, 0), p + v3(0.21, 0, 0), 0.016, "wood_dark", "cloth")
    for k in range(5):                                  # bricks, a mortar tub, buckets
        bbox(g, (-2.2 + k * 0.03, 4.56 + k * 0.075, 0.55), (0.75, 0.07, 0.24), "brick" if k % 2 else "brick_dark", "stone", 0.008, rot=euler_deg(0, k * 4, 0))
    for x, y, z in ((1.0, 4.55, 0.4), (2.3, 2.39, 0.75), (-0.9, 6.69, 0.5)):
        lathe(g, (x, y, z), [(0.1, 0.0), (0.14, 0.26), (0.13, 0.26), (0.1, 0.05), (0.0, 0.05)], "steel_dark", sides=10)
    ragged = [rng.uniform(-0.28, 0.12) + 0.22 * math.sin(k * 0.8) for k in range(33)]

    def cloth(u, t, off=0.0):                           # sacking against the dust: tied up every 0.85 m, sagging, blown a little outwards
        x = -W / 2 - 0.06 + 3.5 * u
        tie = abs(math.sin(math.pi * u * 4.0))
        fold = math.sin(x * 11 + 0.8 * math.sin(x * 3.1)) * 0.6 + math.sin(x * 23 + 1.3) * 0.25
        low = 4.66 + ragged[min(32, int(u * 32))]
        y = 6.66 - 0.13 * tie * (1 - 0.6 * t) + (low - 6.66) * t
        z = D + 0.17 + off + 0.05 * fold * (0.35 + 0.65 * t) + 0.16 * math.sin(math.pi * min(1.0, 0.15 + 0.8 * t)) * (0.6 + 0.4 * math.sin(u * 5 + 1))
        return v3(x + 0.03 * math.sin(t * 6 + x * 2), y, z)

    rows = [[cloth(a / 32, b / 9) for b in range(10)] for a in range(33)]
    loft(g, rows, "sandbag_dark", "cloth", smooth=True, close=False)
    loft(g, rows, "sandbag_dark", "cloth", smooth=True, close=False, flip=True)
    for u0, u1, y0, y1, col in ((0.09, 0.25, 6.1, 5.5, "khaki"), (0.55, 0.66, 6.45, 6.0, "sandbag"), (0.7, 0.88, 5.75, 5.2, "olive_dark")):   # patches
        rows = []
        for a in range(6):
            u = u0 + (u1 - u0) * a / 5
            low = 4.66 + ragged[int(u * 32)]
            rows.append([cloth(u, (6.66 - (y0 + (y1 - y0) * b / 4)) / (6.66 - low), 0.014) for b in range(5)])
        loft(g, rows, col, "cloth", smooth=True, close=False)
    for k in range(5):                                  # the cords it hangs by
        a = cloth(k / 4, 0.0)
        lathe(g, tuple(a + v3(0, -0.02, -0.03)), [(0.03, 0), (0.05, 0.05), (0.03, 0.1)], "rope", "cloth", sides=6)
    save("scaffold", g, *[((x, 1.2, z), (0.2, 2.4, 0.2)) for x in (-W / 2, 0, W / 2) for z in (0.18, D)])


def garment(g, kind, x, y, w, rng):
    """One piece of washing on the line (pegged at y): (rows of points, colour)."""
    col = rng.choice(["white", "cream", "grey_light", "white"])
    if kind == "sheet":
        L, prof = rng.uniform(1.15, 1.4), [(0.0, 1.0), (0.5, 1.0), (1.0, 1.0)]
    elif kind == "towel":
        L, prof, col = 0.75, [(0.0, 1.0), (1.0, 1.0)], rng.choice(["denim_worn", "cream", "brick"])
    else:
        L, prof = 0.8, [(0.0, 1.0), (1.0, 1.0)]
    nx = max(2, int(w / 0.22))
    if kind in ("sheet", "towel"):
        rows = []
        for i in range(nx + 1):
            t = i / nx
            rows.append([v3(x - w / 2 + w * t, y - 0.03 * math.sin(math.pi * t) - L * v, 0.05 * math.sin(i * 1.9 + v * 2) * v) for v, _ in prof])
        parts = [rows]
    elif kind == "shirt":                               # hung by the hem, sleeves down
        col = rng.choice(["white", "denim_worn", "cream", "grey_light", "olive"])
        body = [[v3(x + sx * 0.27, y, 0), v3(x + sx * 0.25, y - 0.4, 0.03), v3(x + sx * 0.29, y - 0.72, 0.0)] for sx in (-1, 0, 1)]
        parts = [body]
        for sx in (-1, 1):
            parts.append([[v3(x + sx * 0.28, y - 0.52, 0.0), v3(x + sx * 0.33, y - 1.1, 0.04)], [v3(x + sx * 0.29, y - 0.74, 0.0), v3(x + sx * 0.46, y - 1.12, 0.05)]])
    else:                                               # trousers by the waist
        col = rng.choice(["denim", "brown_fold", "charcoal", "khaki"])
        parts = [[[v3(x + sx * 0.02, y, 0), v3(x + sx * 0.03, y - 0.3, 0.02), v3(x + sx * 0.06, y - 1.02, 0.03)], [v3(x + sx * 0.22, y, 0), v3(x + sx * 0.24, y - 0.4, 0.02), v3(x + sx * 0.25, y - 1.04, 0.0)]] for sx in (-1, 1)]
    for rows in parts:
        loft(g, rows, col, "wash", smooth=True, close=False)
    k = nx if kind == "sheet" else 1
    for i in range(k + 1):
        px = x - w / 2 * 0.9 + w * 0.9 * i / k
        qbox(g, (px, y + 0.01, 0), (0.018, 0.07, 0.03), "wood", "cloth")


def laundry(name, seed, items):
    """Washing on a line of 6 m at y = 0 (hung between two houses by scripts/world/street_life.gd). Its cloth is a material
    of its own ("wash") that moves in the wind: the further from the line, the more."""
    g = Geo()
    rng = random.Random(seed)
    x = -2.7
    for kind in items:
        w = {"sheet": rng.uniform(1.1, 1.5), "towel": 0.5, "shirt": 0.62, "trousers": 0.5}[kind]
        if x + w > 2.8:
            break
        garment(g, kind, x + w / 2, -0.02 - 0.14 * (1 - ((x + w / 2) / 3.0) ** 2), w, rng)
        x += w + rng.uniform(0.08, 0.3)
    save(name, g)


@tessellation(0.05, 10)
def iron_fence():
    """4 m of park railing on a low stone base: spear-headed bars, two posts with urns."""
    g = Geo()
    C = "black"
    bbox(g, (0, 0.16, 0), (4.0, 0.32, 0.34), "granite", "stone", 0.03)
    for y in (0.46, 1.22):
        qbox(g, (0, y, 0), (4.0, 0.045, 0.03), C, "metal")
    for k in range(25):
        x = -1.92 + k * 0.16
        if abs(abs(x) - 1.92) < 0.05:
            continue
        rod(g, (x, 0.32, 0), (x, 1.36, 0), 0.011, C, sides=4)
        g.cone((x, 1.36, 0), (x, 1.5, 0), 0.024, C, 0, "metal", sides=4)
    for sx in (-1, 1):
        bbox(g, (sx * 1.93, 0.86, 0), (0.09, 1.12, 0.09), C, "metal", 0.012)
        lathe(g, (sx * 1.93, 1.42, 0), [(0.07, 0), (0.07, 0.03), (0.03, 0.05), (0.06, 0.12), (0.05, 0.17), (0.0, 0.21)], C, sides=10)
    save("iron_fence", g, ((0, 0.75, 0), (4.0, 1.5, 0.3)))


@tessellation(0.06, 18)
def planter():
    """A round stone tub with festoons; scripts/world/street_life.gd plants a box bush in it."""
    g = Geo()
    lathe(g, (0, 0, 0), [(0.34, 0.0), (0.34, 0.06), (0.4, 0.1), (0.52, 0.36), (0.55, 0.52), (0.6, 0.55), (0.6, 0.63), (0.54, 0.65), (0.5, 0.6), (0.0, 0.6)], "concrete", "stone", sides=20,
          colors=["concrete_dark", "concrete", "concrete", "concrete", "concrete_light", "concrete_light", "concrete_light", "concrete", "soot"])
    for k in range(10):
        a = 2 * math.pi * k / 10
        d = v3(math.cos(a), 0, math.sin(a))
        g.sphere(d * 0.525 + v3(0, 0.42, 0), (0.045, 0.045, 0.045), "concrete_light", 0, "stone", rings=6, segs=10)
    save("planter", g, ((0, 0.5, 0), (1.1, 1.0, 1.1)))


@tessellation(0.035, 16)
def cafe_table():
    """A bistro table with a cloth and cups, two bentwood chairs, one of them knocked over."""
    g = Geo()
    lathe(g, (0, 0, 0), [(0.24, 0.0), (0.24, 0.02), (0.06, 0.06), (0.028, 0.12), (0.028, 0.68), (0.1, 0.72)], "black", sides=12)
    lathe(g, (0, 0.72, 0), [(0.0, 0.03), (0.34, 0.03), (0.35, 0.015), (0.34, 0.0), (0.0, 0.0)][::-1], "marble", "stone", sides=20)
    for x, z in ((0.14, 0.05), (-0.12, -0.1)):
        lathe(g, (x, 0.752, z), [(0.0, 0.0), (0.06, 0.004), (0.065, 0.012)], "white", "cloth", sides=10)
        lathe(g, (x, 0.76, z), [(0.02, 0.0), (0.035, 0.05), (0.03, 0.05), (0.0, 0.012)], "white", "cloth", sides=10)

    def chair(c, R):
        g.push(R, c)
        lathe(g, (0, 0.45, 0), [(0.0, 0.0), (0.19, 0.0), (0.2, 0.012), (0.19, 0.028), (0.0, 0.03)], "wood", "cloth", sides=14)
        for sx in (-1, 1):
            curve_tube(g, [(sx * 0.17, 0.0, 0.17), (sx * 0.15, 0.25, 0.15), (sx * 0.13, 0.45, 0.13)], 0.014, "brown_dark", "cloth", sides=5)
            curve_tube(g, [(sx * 0.18, 0.0, -0.2), (sx * 0.15, 0.3, -0.16), (sx * 0.15, 0.47, -0.16), (sx * 0.17, 0.72, -0.2), (sx * 0.1, 0.9, -0.235), (0, 0.94, -0.24)], 0.014, "brown_dark", "cloth", sides=5)
        curve_tube(g, [(-0.08, 0.47, -0.17), (-0.07, 0.7, -0.2), (0, 0.8, -0.22), (0.07, 0.7, -0.2), (0.08, 0.47, -0.17)], 0.01, "brown_dark", "cloth", sides=5)
        torus(g, (0, 0.25, 0), UP, 0.17, 0.009, "brown_dark", "cloth", seg=14, sides=4)
        g.pop()
    chair((-0.62, 0, 0.1), euler_deg(0, 82, 0))
    chair((0.75, 0.2, 0.25), euler_deg(-86, 40, 0))
    save("cafe_table", g, ((0, 0.4, 0), (0.7, 0.8, 0.7)))


# ---------------------------------------------------------------------------
# set pieces
# ---------------------------------------------------------------------------

@tessellation(0.06, 20)
def street_clock():
    """A cast-iron post clock with two lit faces, 4.6 m: where people meet."""
    g = Geo()
    C = "dark_green"
    lathe(g, (0, 0, 0), [(0.4, 0.0), (0.4, 0.14), (0.3, 0.2), (0.26, 0.62), (0.3, 0.7), (0.2, 0.82), (0.15, 1.0), (0.17, 1.06), (0.12, 1.14)], C, sides=16)
    P.fluted_shaft(g, (0, 1.14, 0), 1.9, 0.11, 0.09, C, flutes=10, mat="metal")
    lathe(g, (0, 3.04, 0), [(0.09, 0.0), (0.15, 0.05), (0.15, 0.1), (0.09, 0.16), (0.09, 0.3)], C, sides=14)
    c = v3(0, 3.85, 0)
    lathe(g, c, [(0.5, -0.17), (0.6, -0.17), (0.62, -0.1), (0.62, 0.1), (0.6, 0.17), (0.5, 0.17)], C, sides=28, axis=(0, 0, 1))
    for zs in (-1, 1):
        lathe(g, c, [(0.0, 0.15), (0.52, 0.15)][::-1], "glow_white", "glow", sides=28, axis=(0, 0, zs))
        with frame(g, c, (zs, 0, 0), (0, 0, zs)):
            for k in range(12):
                a = 2 * math.pi * k / 12
                L = 0.1 if k % 3 == 0 else 0.055
                qbox(g, (math.sin(a) * 0.43, math.cos(a) * 0.43, 0.158), (0.026, L, 0.006), "black", "metal", "Z", rot=euler_deg(0, 0, -math.degrees(a)))
            for ang, L, w in ((-34, 0.27, 0.04), (152, 0.38, 0.026)):
                a = math.radians(ang)
                qbox(g, (math.sin(a) * L / 2, math.cos(a) * L / 2, 0.166), (w, L + 0.06, 0.006), "black", "metal", "Z", rot=euler_deg(0, 0, -ang))
    lathe(g, (0, 4.46, 0), [(0.13, 0.0), (0.1, 0.06), (0.04, 0.1), (0.055, 0.17), (0.0, 0.3)], "gold_dark", sides=12)
    for sx in (-1, 1):
        pts = []
        for i in range(12):
            t = i / 11
            a = math.pi * 1.6 * t
            rr = 0.26 * (1 - 0.6 * t)
            pts.append((sx * (0.12 + 0.25 * t + math.sin(a) * rr * 0.7), 3.1 + 0.3 * t - (1 - math.cos(a)) * rr * 0.35, 0))
        curve_tube(g, pts, 0.016, C, sides=5)
    save("street_clock", g, ((0, 1.6, 0), (0.7, 3.2, 0.7)))


@tessellation(0.08, 20)
def metro_entrance():
    """The way down to the underground, shut for the curfew: a stone balustrade round the stairs, an arched iron and glass
    canopy on slender columns, lamps, a sign and a scissor gate."""
    g = Geo()
    rng = random.Random(59)
    W, D = 3.6, 5.4
    x1, z0, z1 = W / 2, -D / 2, D / 2
    for sx in (-1, 1):                                   # side walls with piers and a coping
        bbox(g, (sx * x1, 0.55, 0), (0.3, 1.1, D), "granite", "stone", 0.02)
        bbox(g, (sx * x1, 1.14, 0), (0.42, 0.12, D + 0.1), "concrete_light", "stone", 0.03)
        for z in (z0, 0, z1):
            bbox(g, (sx * x1, 0.7, z), (0.46, 1.4, 0.46), "concrete", "stone", 0.03)
            bbox(g, (sx * x1, 1.44, z), (0.56, 0.1, 0.56), "concrete_light", "stone", 0.03)
        for z in (z0 + 0.1, 0, z1 - 0.1):
            lathe(g, (sx * x1, 1.48, z), [(0.11, 0.0), (0.06, 0.08), (0.05, 0.2), (0.045, 1.5), (0.08, 1.56), (0.05, 1.62)], "dark_green", sides=10)
    bbox(g, (0, 0.55, z0), (W, 1.1, 0.3), "granite", "stone", 0.02)
    bbox(g, (0, 1.14, z0), (W, 0.12, 0.42), "concrete_light", "stone", 0.03)
    # stairs into the dark: three treads, then black
    for k in range(4):
        qbox(g, (0, 0.05 - k * 0.012, z1 - 0.4 - k * 0.42), (W - 0.3, 0.06, 0.4), ["concrete", "concrete_dark", "charcoal", "black"][k], "stone", "Yz")
    qbox(g, (0, 0.03, -0.75), (W - 0.3, 0.02, 3.6), "black", "stone", "Y")
    for sx in (-1, 1):
        qbox(g, (sx * (x1 - 0.16), 0.55, -0.6), (0.02, 1.05, 3.9), "black", "stone", "xX")
    # canopy: ribs and panes on a barrel vault
    zs = np.linspace(z0 - 0.15, z1 + 0.55, 8)
    arc = [(math.cos(a) * (x1 + 0.35), 3.02 + math.sin(a) * 0.95) for a in np.linspace(0, math.pi, 13)]
    for i, z in enumerate(zs):
        curve_tube(g, [(x, y, z) for x, y in arc], 0.035 if i in (0, 7) else 0.022, "dark_green", sides=5)
    rows = [[v3(x, y - 0.01, z) for x, y in arc] for z in (zs[0], zs[-1])]
    loft(g, rows, "water_light", "metal", smooth=True, close=False)
    loft(g, rows, "water_light", "metal", smooth=True, close=False, flip=True)
    for j in (0, 3, 6, 9, 12):
        rod(g, (arc[j][0], arc[j][1], zs[0]), (arc[j][0], arc[j][1], zs[-1]), 0.028, "dark_green")
    for sx in (-1, 1):
        bbox(g, (sx * (x1 + 0.35), 2.98, (zs[0] + zs[-1]) / 2), (0.1, 0.14, zs[-1] - zs[0]), "dark_green", "metal", 0.02)
    fan = [v3(x, y, zs[-1] + 0.01) for x, y in arc]     # the front gable with the sign
    for k in range(1, 6):
        a = math.pi * k / 6
        rod(g, (0, 3.02, zs[-1]), (math.cos(a) * (x1 + 0.33), 3.02 + math.sin(a) * 0.94, zs[-1]), 0.016, "dark_green")
    bbox(g, (0, 2.9, zs[-1]), (W + 0.7, 0.42, 0.1), "denim_fold", "metal", 0.02)
    sign_text(g, rng, 0, 2.9, zs[-1] + 0.055, 2.2, 0.2, "white", 7, "UNITY SQUARE")
    for sx in (-1, 1):                                   # lamps at the head of the stairs
        lathe(g, (sx * x1, 1.48, z1), [(0.09, 0.0), (0.05, 0.1), (0.04, 0.9), (0.09, 0.95)], "dark_green", sides=10)
        g.sphere((sx * x1, 2.58, z1), (0.17, 0.17, 0.17), "glow_yellow", 0, "glow", rings=8, segs=14)
    for k in range(17):                                  # the scissor gate, pulled shut and chained
        x = -x1 + 0.22 + k * (W - 0.44) / 16
        rod(g, (x, 0.05, z1 - 0.05), (x, 2.1, z1 - 0.05), 0.013, "steel_dark", sides=4)
    for k in range(8):
        x = -x1 + 0.22 + k * (W - 0.44) / 8
        for y in (0.15, 0.78, 1.41):
            for d in ((0, 0.63), (0.63, 0)):
                beam(g, (x, y + d[0], z1 - 0.05), (x + (W - 0.44) / 8, y + d[1], z1 - 0.05), 0.018, 0.006, "steel_dark", "metal", faces="xXzZ")
    curve_tube(g, [(-0.12, 1.2, z1 + 0.0), (-0.05, 1.05, z1 + 0.03), (0.06, 1.04, z1 + 0.03), (0.12, 1.2, z1)], 0.018, "steel", sides=5)
    bbox(g, (0, 1.05, z1 + 0.03), (0.1, 0.12, 0.05), "gold_dark", "metal", 0.012)
    qbox(g, (0.85, 1.35, z1 + 0.0), (0.7, 0.45, 0.02), "cream", "cloth", "ZzxXyY", rot=euler_deg(0, 0, -4))
    sign_text(g, rng, 0.85, 1.42, z1 + 0.014, 0.5, 0.1, "red_dark", 6, "METRO")
    sign_text(g, rng, 0.85, 1.28, z1 + 0.014, 0.54, 0.05, "black", 9, "LINES 1 AND 2")
    save("metro_entrance", g, ((0, 1.1, 0), (W + 0.5, 2.2, D + 0.4)))


@tessellation(0.09, 22)
def triumph_arch():
    """The regime's arch across an avenue: timber and plaster made to look like stone, 17.6 m clear between two pylons, a
    beam with the gear emblem, long banners and a row of floodlights. Its back shows the props that hold it up."""
    g = Geo()
    rng = random.Random(67)
    X, H = 10.0, 9.2
    for sx in (-1, 1):
        x = sx * X
        bbox(g, (x, 0.45, 0), (2.7, 0.9, 2.7), "concrete_dark", "stone", 0.05)
        bbox(g, (x, 1.0, 0), (2.45, 0.24, 2.45), "concrete", "stone", 0.05)
        bbox(g, (x, 4.7, 0), (2.1, 7.3, 2.1), "concrete", "stone", 0.05)
        for k in (-1, 0, 1):                             # flutes
            for zs in (-1, 1):
                qbox(g, (x + k * 0.58, 4.7, zs * 1.055), (0.2, 6.7, 0.02), "concrete_dark", "stone", "Zz")
        for y in (2.9, 5.0, 7.1):                        # joints of the plaster panels
            qbox(g, (x, y, 0), (2.12, 0.03, 2.12), "concrete_dark", "stone", "xXzZ")
        for zs in (-1, 1):                               # a banner on either face
            rows = []
            for i in range(9):
                y = 8.0 - i * 0.62
                rows.append([v3(x - 0.62, y, zs * (1.12 + 0.03 * math.sin(i * 1.7))), v3(x, y, zs * (1.17 + 0.04 * math.sin(i * 1.7 + 1))), v3(x + 0.62, y, zs * (1.12 + 0.03 * math.sin(i * 1.7 + 2)))])
            rows[-1][1] = rows[-1][1] + v3(0, 0.35, 0)
            loft(g, rows, "red", "cloth", smooth=True, close=False, flip=zs < 0)
            loft(g, rows, "red_dark", "cloth", smooth=True, close=False, flip=zs > 0)
            rod(g, (x - 0.75, 8.03, zs * 1.14), (x + 0.75, 8.03, zs * 1.14), 0.035, "gold_dark", sides=6)
            emblem(g, (x, 6.2, zs * 1.22), 0.42, zs, False)
    bbox(g, (0, H + 0.35, 0), (2 * X + 3.4, 1.9, 1.9), "concrete", "stone", 0.05)
    bbox(g, (0, H - 0.72, 0), (2 * X + 3.7, 0.26, 2.2), "concrete_light", "stone", 0.05)
    bbox(g, (0, H + 1.42, 0), (2 * X + 3.8, 0.3, 2.3), "concrete_light", "stone", 0.05)
    bbox(g, (0, H + 2.0, 0), (6.4, 0.9, 1.5), "concrete", "stone", 0.05)
    for zs in (-1, 1):
        emblem(g, (0, H + 1.1, zs * 1.2), 1.15, zs, True)
        with frame(g, (0, 0, zs * 0.955), (zs, 0, 0), (0, 0, zs)):
            for sx in (-1, 1):
                qbox(g, (sx * 5.6, H + 0.35, 0.02), (6.0, 1.15, 0.05), "red_dark", "metal", "ZxXyY")
                sign_text(g, rng, sx * 5.6, H + 0.35, 0.05, 5.0, 0.62, "cream", 11, "LABOR" if sx < 0 else "LOYALTY")
        for x in np.linspace(-X + 0.6, X - 0.6, 7):      # floodlights along the cornice
            rod(g, (x, H + 1.5, zs * 1.1), (x, H + 1.62, zs * 1.35), 0.03, "black")
            lathe(g, (x, H + 1.66, zs * 1.42), [(0.05, 0.0), (0.13, 0.06), (0.16, 0.22)], "black", sides=10, axis=(0, -0.7, -zs * 0.5))
            lathe(g, (x, H + 1.66, zs * 1.42), [(0.15, 0.19), (0.0, 0.2)], "glow_white", "glow", sides=10, axis=(0, -0.7, -zs * 0.5))
    for sx in (-1, 1):                                   # props of raw timber beside the pylons, sandbags on their feet
        beam(g, (sx * (X + 2.9), 0.1, 0.5), (sx * (X + 1.06), 6.2, 0.5), 0.16, 0.16, "wood", "cloth", bevel=0.03)
        beam(g, (sx * (X + 2.9), 0.1, -0.5), (sx * (X + 1.06), 6.2, -0.5), 0.16, 0.16, "wood_dark", "cloth", bevel=0.03)
        beam(g, (sx * (X + 2.0), 3.1, 0.6), (sx * (X + 2.0), 3.1, -0.6), 0.12, 0.12, "wood_dark", "cloth", bevel=0.03)
        for k in range(3):
            filled_sack(g, (sx * (X + 2.9), 0.14, -0.6 + k * 0.6), 0.7, 0.42, 0.26, "sandbag", rng, rot=euler_deg(0, 85 + k * 7, 0))
    save("triumph_arch", g, *[((sx * X, 4.5, 0), (2.7, 9.0, 2.7)) for sx in (-1, 1)], *[((sx * (X + 2.4), 1.0, 0), (1.3, 2.0, 1.4)) for sx in (-1, 1)])


@tessellation(0.09, 24)
def monument_voice():
    """'The Voice of the Directorate': three stone fins carry a bronze globe girdled by broadcasting rings, a red beacon on
    top; 11 m, on a stepped round base with wreaths."""
    g = Geo()
    for k, (r, y0, y1) in enumerate(((3.4, 0.0, 0.22), (2.9, 0.22, 0.44), (2.4, 0.44, 0.9))):
        lathe(g, (0, 0, 0), [(r, y0), (r, y1 - 0.03), (r - 0.04, y1), (max(0.0, r - 0.6) if k < 2 else 0.0, y1)], "granite" if k < 2 else "concrete", "stone", sides=40, crease=30)
    for k in range(3):
        a = 2 * math.pi * k / 3 + math.pi / 6
        d, s = v3(math.sin(a), 0, math.cos(a)), v3(math.cos(a), 0, -math.sin(a))
        out = [(2.1, 0.9), (1.75, 3.2), (1.5, 5.2), (1.62, 6.6), (1.9, 7.6), (1.55, 7.6), (1.12, 6.4), (0.75, 5.0), (0.62, 3.0), (0.6, 0.9)]
        ring = [d * r + v3(0, y, 0) for r, y in out]
        ring = fillet_poly(ring, [0.0, 0.4, 0.5, 0.5, 0.04, 0.04, 0.5, 0.5, 0.5, 0.0], 3)
        loft(g, [[p - s * 0.24 for p in ring], [p + s * 0.24 for p in ring]], "concrete_light", "stone", smooth=True, cap0=True, cap1=True, crease=35)
        qc = d * 2.42 + v3(0, 1.0, 0)
        torus(g, qc + v3(0, 0.12, 0), normalize(d + v3(0, 0.9, 0)), 0.42, 0.1, "leaf_dark", "cloth", seg=16, sides=7)
        qbox(g, qc + d * 0.12 + v3(0, 0.0, 0), (0.5, 0.012, 0.12), "red_dark", "cloth", "yY", rot=euler_deg(0, math.degrees(a), 0))
    c = v3(0, 8.1, 0)
    lathe(g, (0, 0, 0), [(0.35, 0.9), (0.3, 4.0), (0.42, 6.2), (0.8, 6.75)], "bronze_dark", sides=18)
    g.sphere(c, (1.45, 1.45, 1.45), "bronze", 0, "metal", rings=16, segs=30)
    for tilt, r, t in ((0, 1.98, 0.05), (24, 2.3, 0.04), (-24, 2.3, 0.04)):
        ax = normalize(v3(math.sin(math.radians(tilt)), math.cos(math.radians(tilt)), 0.0))
        torus(g, c, ax, r, t, "gold_dark", seg=44, sides=6)
    for k in range(8):                                   # meridians
        a = math.pi * k / 8
        torus(g, c, (math.cos(a), 0, math.sin(a)), 1.462, 0.014, "bronze_dark", seg=30, sides=4)
    for y in (-0.8, 0.0, 0.8):
        torus(g, c + v3(0, y, 0), UP, math.sqrt(1.462 ** 2 - y * y), 0.014, "bronze_dark", seg=30, sides=4)
    lathe(g, (0, 9.5, 0), [(0.2, 0.0), (0.09, 0.14), (0.05, 0.9), (0.12, 0.96), (0.12, 1.0)], "bronze_dark", sides=12)
    g.sphere((0, 10.62, 0), (0.16, 0.2, 0.16), "glow_red", 0, "glow", rings=6, segs=12)
    emblem(g, (0, 1.9, 1.02), 0.5, 1, False)
    save("monument_voice", g, ((0, 0.5, 0), (4.8, 1.0, 4.8)), ((0, 2.0, 0), (3.2, 4.0, 3.2)))


@tessellation(0.09, 12)
def portal_crane():
    """A gantry crane that stands astride a yard: two riveted legs on rails, a lattice bridge of 15 m with a trolley, a
    hook with a steel ladle hanging from chains, a driver's cabin."""
    g = Geo()
    rng = random.Random(71)
    C, X, H = "steel_dark", 7.5, 7.6
    for sx in (-1, 1):
        for sz in (-1, 1):
            ibeam(g, (sx * X, 0.55, sz * 1.9), (sx * X, H, sz * 0.75), 0.34, 0.26, 0.04, 0.03, C, (sx, 0, 0))
            lathe(g, (sx * X, 0.3, sz * 1.9), [(0.3, -0.09), (0.3, 0.06), (0.36, 0.07), (0.36, 0.1), (0.0, 0.11)], "rust_dark", sides=16, axis=(1, 0, 0))
        bbox(g, (sx * X, 0.55, 0), (0.42, 0.34, 4.5), C, "metal", 0.03)
        for y, z in ((2.4, 1.52), (4.6, 1.2)):
            ibeam(g, (sx * X, y, -z), (sx * X, y, z), 0.18, 0.14, 0.025, 0.02, C, (0, 1, 0))
        for a, b in (((0.8, -1.75), (2.4, 1.5)), ((0.8, 1.75), (2.4, -1.5)), ((2.5, -1.5), (4.5, 1.2)), ((2.5, 1.5), (4.5, -1.2))):
            beam(g, (sx * X, a[0], a[1]), (sx * X, b[0], b[1]), 0.09, 0.03, C, "metal", up=(1, 0, 0))
        for k in range(16):
            y = 1.0 + k * 0.4
            z = 1.9 - (y - 0.55) / (H - 0.55) * 1.15
            rod(g, (sx * (X + 0.2), y, z - 0.18), (sx * (X + 0.2), y, z + 0.18), 0.014, "rust", sides=4)
    for sz in (-1, 1):                                   # two lattice girders
        z = sz * 0.75
        ibeam(g, (-X - 1.4, H, z), (X + 1.4, H, z), 0.24, 0.22, 0.03, 0.02, C, (0, 1, 0))
        ibeam(g, (-X - 1.4, H + 1.25, z), (X + 1.4, H + 1.25, z), 0.2, 0.18, 0.03, 0.02, C, (0, 1, 0))
        n = 12
        for k in range(n):
            xa, xb = -X - 1.3 + (2 * X + 2.6) * k / n, -X - 1.3 + (2 * X + 2.6) * (k + 1) / n
            beam(g, (xa, H + 0.1, z), (xb, H + 1.15, z) if k % 2 == 0 else (xa, H + 0.1, z), 0.09, 0.03, C, "metal", up=(0, 0, 1)) if k % 2 == 0 else beam(g, (xa, H + 1.15, z), (xb, H + 0.1, z), 0.09, 0.03, C, "metal", up=(0, 0, 1))
            beam(g, (xb, H + 0.1, z), (xb, H + 1.15, z), 0.06, 0.03, C, "metal", up=(0, 0, 1))
    for k in range(9):
        x = -X - 1.2 + (2 * X + 2.4) * k / 8
        beam(g, (x, H + 1.3, -0.75), (x, H + 1.3, 0.75), 0.1, 0.05, C, "metal")
    railing(g, [(-X - 1.3, H + 1.36, 0.85), (X + 1.3, H + 1.36, 0.85)], 0.95, "gold_dark", 2.0, toe=False)
    # trolley, chains and the ladle
    tx = 0.0
    bbox(g, (tx, H + 1.62, 0), (1.5, 0.42, 1.7), "gold_dark", "metal", 0.04)
    lathe(g, (tx - 0.4, H + 1.9, 0), [(0.24, -0.5), (0.24, 0.5)], "steel_dark", sides=14, axis=(0, 0, 1))
    for dx in (-0.32, 0.32):
        rod(g, (tx + dx, H + 1.4, 0), (tx + dx, 5.1, 0), 0.022, "steel_dark")
    bbox(g, (tx, 5.0, 0), (0.95, 0.3, 0.2), "gold_dark", "metal", 0.05)
    curve_tube(g, [(tx - 1.05, 3.75, 0), (tx - 1.05, 4.5, 0), (tx - 0.4, 4.9, 0), (tx + 0.4, 4.9, 0), (tx + 1.05, 4.5, 0), (tx + 1.05, 3.75, 0)], 0.06, "steel_dark", sides=6)
    lathe(g, (tx, 2.75, 0), [(0.0, 0.0), (0.55, 0.0), (0.72, 0.12), (0.84, 1.3), (0.9, 1.32), (0.9, 1.44), (0.76, 1.44), (0.7, 1.2)], "rust_dark", sides=22, crease=40)
    lathe(g, (tx, 2.75, 0), [(0.74, 1.24), (0.0, 1.24)], "glow_orange", "glow", sides=22)
    for y in (0.35, 0.85):
        lathe(g, (tx, 2.75 + y, 0), [(0.77 + y * 0.09, 0.0), (0.83 + y * 0.09, 0.02), (0.83 + y * 0.09, 0.09), (0.78 + y * 0.09, 0.11)], "steel_dark", sides=22)
    for sx in (-1, 1):
        lathe(g, (tx + sx * 0.86, 3.75, 0), [(0.1, 0.0), (0.1, 0.24), (0.0, 0.25)], "steel_dark", sides=10, axis=(sx, 0, 0))
    # the driver's cabin under one end
    bbox(g, (-X + 1.5, H - 1.15, 0.0), (1.7, 1.9, 1.7), "dark_green", "metal", 0.04)
    for zs in (-1, 1):
        qbox(g, (-X + 1.5, H - 0.95, zs * 0.86), (1.4, 0.9, 0.02), "glow_yellow" if zs > 0 else "window", "glow" if zs > 0 else "metal", "Zz")
    qbox(g, (-X + 2.36, H - 0.95, 0), (0.02, 0.9, 1.4), "window", "metal", "xX")
    P.weather(g, lambda col, c, n, a: ("rust" if col == C and rng.random() < 0.3 else "rust_dark" if col == C and rng.random() < 0.18 else None), mats=("metal",))
    save("portal_crane", g, *[((sx * X, 1.2, 0), (0.6, 2.4, 4.5)) for sx in (-1, 1)])


@tessellation(0.09, 14)
def pipe_bridge():
    """Pipes that cross a road on a lattice bridge, 21 m from tower to tower, 6.4 m clear: a fat gas main, two steam pipes
    in lagging, a catwalk, valves, a warning board."""
    g = Geo()
    rng = random.Random(73)
    C, X, Y = "steel_dark", 10.5, 6.5
    for sx in (-1, 1):
        for dx in (-0.55, 0.55):
            for sz in (-1, 1):
                ibeam(g, (sx * X + dx, 0.0, sz * 1.0), (sx * X + dx, Y + 1.5, sz * 0.9), 0.2, 0.16, 0.025, 0.02, C, (1, 0, 0))
        bbox(g, (sx * X, 0.18, 0), (1.9, 0.36, 2.7), "concrete_dark", "stone", 0.04)
        for y in (1.6, 3.2, 4.8):
            for sz in (-1, 1):
                beam(g, (sx * X - 0.55, y, sz * 0.98), (sx * X + 0.55, y, sz * 0.98), 0.09, 0.05, C, "metal")
                beam(g, (sx * X - 0.55, y - 1.5, sz * 0.98), (sx * X + 0.55, y, sz * 0.98), 0.06, 0.03, C, "metal")
    for sz in (-1, 1):
        for y in (Y, Y + 1.5):
            ibeam(g, (-X - 0.7, y, sz * 0.9), (X + 0.7, y, sz * 0.9), 0.2, 0.18, 0.03, 0.02, C, (0, 1, 0))
        n = 14
        for k in range(n):
            xa, xb = -X + 2 * X * k / n, -X + 2 * X * (k + 1) / n
            ya, yb = (Y + 0.1, Y + 1.4) if k % 2 == 0 else (Y + 1.4, Y + 0.1)
            beam(g, (xa, ya, sz * 0.9), (xb, yb, sz * 0.9), 0.08, 0.03, C, "metal", up=(0, 0, 1))
    for k in range(11):
        x = -X + 2 * X * k / 10
        beam(g, (x, Y + 0.05, -0.9), (x, Y + 0.05, 0.9), 0.12, 0.08, C, "metal")
        lathe(g, (x + 0.6, Y + 0.72, -0.3), [(0.52, -0.05), (0.57, -0.04), (0.57, 0.04), (0.52, 0.05)], "rust_dark", sides=16, axis=(1, 0, 0))
    pipe_run(g, [(-X - 0.2, 0.5, -0.3), (-X - 0.2, Y + 0.72, -0.3), (X + 0.2, Y + 0.72, -0.3), (X + 0.2, 0.5, -0.3)], 0.5, "rust", sides=16, bend=0.9)
    for z, r, col in ((0.42, 0.17, "asbestos"), (0.76, 0.12, "asbestos_dark")):
        pipe_run(g, [(-X - 0.3, 0.4, z), (-X - 0.3, Y + 0.4, z), (X + 0.3, Y + 0.4, z), (X + 0.3, 0.4, z)], r, col, "cloth", sides=10)
    handwheel(g, (-X - 0.3, 1.45, 1.0), (0, 0, 1), 0.24, "red_dark", 5)
    rod(g, (-X - 0.3, 1.45, 0.7), (-X - 0.3, 1.45, 1.0), 0.03, "steel")
    ladder(g, X + 0.75, 0.0, 0.2, Y + 2.3, (1, 0, 0))
    railing(g, [(-X, Y + 1.62, 0.9), (X, Y + 1.62, 0.9)], 0.95, "gold_dark", 2.1, toe=False)
    with frame(g, (0, Y + 0.7, 1.02), (1, 0, 0), (0, 0, 1)):
        qbox(g, (0, 0, 0), (3.4, 0.7, 0.04), "gold_dark", "metal", "ZzxXyY")
        for k in range(8):
            quad(g, [(-1.7 + k * 0.44, -0.35, 0.022), (-1.5 + k * 0.44, -0.35, 0.022), (-1.34 + k * 0.44, -0.24, 0.022), (-1.54 + k * 0.44, -0.24, 0.022)], "black", "metal")
        sign_text(g, rng, 0, 0.08, 0.024, 2.8, 0.3, "black", 9, "LIVE STEAM")
    P.weather(g, lambda col, c, n, a: ("rust" if col == C and rng.random() < 0.3 else "rust_dark" if col in (C, "rust") and rng.random() < 0.2 else None), mats=("metal",))
    save("pipe_bridge", g, *[((sx * X, 1.5, 0), (2.0, 3.0, 2.8)) for sx in (-1, 1)])


@tessellation(0.08, 14)
def quarry_derrick():
    """A timber derrick of the quarry: mast with a slewing jib, tackle with a dressed block in chains, a hand winch, guys."""
    g = Geo()
    rng = random.Random(79)
    beam(g, (0, 0, 0), (0, 8.2, 0), 0.34, 0.34, "wood_dark", "cloth", bevel=0.08)
    bbox(g, (0, 0.2, 0), (1.5, 0.4, 1.5), "concrete_dark", "stone", 0.05)
    for y in (1.0, 4.0, 7.6):
        lathe(g, (0, y, 0), [(0.25, 0.0), (0.27, 0.02), (0.27, 0.14), (0.25, 0.16)], "rust_dark", sides=10)
    tip = v3(0.0, 7.0, 5.2)
    beam(g, (0, 1.3, 0.2), tip, 0.26, 0.24, "wood", "cloth", bevel=0.06)
    for a in (40, 140, 220, 320):
        r = math.radians(a)
        p = v3(math.sin(r) * 7.0, 0.1, math.cos(r) * 7.0)
        if a in (140, 220):
            rod(g, (0, 8.0, 0), p, 0.02, "steel_dark", sides=4)
            bbox(g, p + v3(0, 0.1, 0), (0.6, 0.4, 0.6), "granite", "stone", 0.05, rot=euler_deg(0, a, 0))
        else:
            beam(g, (0, 6.6, 0), p * 0.6 + v3(0, 0.1, 0), 0.2, 0.2, "wood_dark", "cloth", bevel=0.05)
    rod(g, (0, 8.1, 0.1), tip, 0.018, "steel_dark", sides=4)
    lathe(g, tip + v3(0.1, -0.1, 0.1), [(0.2, -0.05), (0.15, -0.03), (0.15, 0.03), (0.2, 0.05), (0.0, 0.05)], "rust", sides=14, axis=(1, 0, 0))
    for dx in (-0.06, 0.06):
        rod(g, tip + v3(dx, -0.2, 0.15), (dx, 3.1, 5.35), 0.014, "steel_dark", sides=4)
    lathe(g, (0, 2.95, 5.35), [(0.16, -0.05), (0.16, 0.05), (0.0, 0.06)], "rust_dark", sides=12, axis=(1, 0, 0))
    b = v3(0, 1.55, 5.35)
    for s in ((-0.55, -0.35), (0.55, -0.35), (0.55, 0.35), (-0.55, 0.35)):
        rod(g, (0, 2.85, 5.35), b + v3(s[0], 0.45, s[1]), 0.016, "steel_dark", sides=4)
    bbox(g, b, (1.5, 0.85, 0.95), "rock", "stone", 0.05, rot=euler_deg(0, 12, 3))
    for sx in (-1, 1):                                   # winch at the foot
        bbox(g, (sx * 0.5, 0.95, -0.95), (0.1, 1.1, 0.7), "wood_dark", "cloth", 0.02)
    lathe(g, (-0.45, 1.2, -0.95), [(0.26, 0.0), (0.26, 0.06), (0.16, 0.07), (0.16, 0.83), (0.26, 0.84), (0.26, 0.9)], "rust_dark", sides=14, axis=(1, 0, 0))
    curve_tube(g, [(0.5, 1.2, -0.95), (0.72, 1.2, -0.95), (0.74, 1.58, -0.95), (0.98, 1.6, -0.95)], 0.022, "steel_dark", sides=6)
    rod(g, (0, 1.34, -0.8), (0, 7.8, 0.1), 0.014, "steel_dark", sides=4)
    save("quarry_derrick", g, ((0, 1.0, -0.3), (1.6, 2.0, 2.0)), ((0, 1.5, 5.35), (1.6, 1.0, 1.1)))


@tessellation(0.08, 12)
def stone_blocks():
    """Dressed and half-split blocks of granite, wedges still in the seam, a sledgehammer, a barrow with chips."""
    g = Geo()
    rng = random.Random(83)
    for c, s, r in (((-1.1, 0.45, 0), (1.5, 0.9, 1.0), 4), ((0.6, 0.45, 0.1), (1.6, 0.9, 1.05), -7), ((-0.35, 1.3, 0.05), (1.45, 0.78, 0.9), 10), ((1.9, 0.32, 0.9), (0.9, 0.64, 0.7), 34)):
        bbox(g, c, s, rng.choice(["rock", "rock", "concrete_stain"]), "stone", 0.05, rot=euler_deg(rng.uniform(-1.5, 1.5), r, rng.uniform(-1.5, 1.5)))
    for k in range(5):
        x = -0.75 + k * 0.2
        g.box((x, 1.72, 0.05), (0.03, 0.1, 0.06), "steel_dark", 0, "metal")
    for k in range(16):
        a, d = rng.uniform(0, 2 * math.pi), rng.uniform(1.2, 2.2)
        P.stone(g, (0.4 + math.cos(a) * d * 1.1, 0.05, 0.25 + math.sin(a) * d * 0.8), rng.uniform(0.07, 0.17), rng.choice(["granite", "concrete", "concrete_dark"]), rng, "stone", 0.7, 6, 4)
    beam(g, (0.9, 0.95, 0.75), (1.2, 0.05, 1.1), 0.035, 0.035, "wood", "cloth")
    g.box((0.9, 0.97, 0.74), (0.24, 0.1, 0.1), "steel_dark", 0, "metal", rot=euler_deg(0, 40, 0))
    save("stone_blocks", g, ((-0.25, 0.7, 0.05), (3.3, 1.4, 1.2)))


MODELS = ("car_black", "car_green", "car_red", "lorry_army", "lorry_open", "handcart", "bicycle", "ad_column", "wire_pole", "tram_mast", "tram_mast_2", "street_pump", "post_box", "bins",
          "coal_sacks", "crate_stack", "scaffold", "laundry_a", "laundry_b", "laundry_c", "iron_fence", "planter", "cafe_table", "street_clock", "metro_entrance", "triumph_arch", "monument_voice",
          "portal_crane", "pipe_bridge", "quarry_derrick", "stone_blocks")


# ---------------------------------------------------------------------------
# the old brickworks (training yard)
# ---------------------------------------------------------------------------

def brick_wall():
    """Yard wall of an old works, 10 m along x: brick panels between piers, a dogtooth course under a stone coping set with
    broken glass."""
    g = Geo()
    rng = random.Random(77)
    H = 4.2
    sbox(g, (0, 0.2, 0), (10, 0.4, 0.86), "concrete_dark", "stone", "zZY")
    sbox(g, (0, (H + 0.3) / 2, 0), (10, H - 0.3, 0.46), "brick", "stone", "zZ")
    for i in range(4):
        x = -5 + i * 2.5
        sbox(g, (x, H / 2, 0), (0.66, H, 0.74), "brick_dark", "stone", "xXzZ", bevel=0.02)
        sbox(g, (x, 0.55, 0), (0.78, 0.3, 0.88), "brick_dark", "stone", "xXzZY", bevel=0.02)
        bbox(g, (x, H + 0.3, 0), (0.86, 0.2, 0.94), "concrete", "stone", 0.05)
    for zs in (1, -1):
        for k in range(40):                              # dogtooth course: bricks laid on edge, their corners out
            x = -5 + (k + 0.5) * 0.25
            qbox(g, (x, H - 0.26, zs * 0.235), (0.15, 0.085, 0.15), rng.choice(["brick_raw", "brick_raw", "brick_burnt"]), "stone", "xXyYzZ", rot=euler_deg(0, 45, 0))
        qbox(g, (0, H - 0.1, zs * 0.26), (10, 0.2, 0.1), "brick_dark", "stone", "zZy")
    bbox(g, (0, H + 0.08, 0), (10, 0.16, 0.7), "concrete_light", "stone", 0.04, faces="zZyY")
    for k in range(70):                                  # broken bottles set in the mortar
        x, z = -5 + (k + rng.random()) / 7, rng.uniform(-0.22, 0.22)
        if min(abs(x + 5 - i * 2.5) for i in range(5)) < 0.46:
            continue
        h, w, a = rng.uniform(0.07, 0.19), rng.uniform(0.03, 0.06), rng.uniform(0, math.pi)
        d = v3(math.cos(a), 0, math.sin(a))
        c = v3(x, H + 0.155, z)
        tip = c + v3(rng.uniform(-0.03, 0.03), h, rng.uniform(-0.03, 0.03))
        n = v3(-math.sin(a), 0, math.cos(a))
        col = rng.choice(["dark_green", "dark_green", "leaf_dark", "bronze_dark"])
        for m in (n, -n):
            g._oriented([c - d * w, c + d * w, tip], m, col, 0, "metal")
    save("wall_brick", g, ((0, 2.2, 0), (10, 4.4, 0.8)))


def voussoirs(g, x, y, r, t, z0, z1, rng, n, cols=("brick_raw", "brick_raw", "brick_raw", "brick_burnt")):
    """Half a ring of wedge-shaped bricks over a round arch (wall frame): radii r … r + t, depth z0 … z1."""
    for k in range(n):
        a0, a1 = math.pi * (k + 0.05) / n, math.pi * (k + 0.95) / n
        z = z1 + rng.uniform(-0.012, 0.012)
        c = [(x + math.cos(a) * q, y + math.sin(a) * q) for a, q in ((a0, r), (a0, r + t), (a1, r + t), (a1, r))]
        col = rng.choice(cols)
        g._oriented([v3(p[0], p[1], z) for p in c], v3(0, 0, 1), col, 0, "stone")
        mid = v3(sum(p[0] for p in c) / 4, sum(p[1] for p in c) / 4, 0)
        for i in range(4):
            a, b = c[i], c[(i + 1) % 4]
            g._oriented([v3(a[0], a[1], z0), v3(b[0], b[1], z0), v3(b[0], b[1], z), v3(a[0], a[1], z)], v3((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 0) - mid, col, 0, "stone")


def kiln():
    """A round down-draught kiln of a brickworks: drum and dome of soot-stained brick held by iron hoops, fire holes with
    buttresses round the foot, an arched doorway half bricked up, loose bricks and ash in front of it (door towards +z)."""
    g = Geo()
    rng = random.Random(78)
    R0, HD = 3.7, 2.9

    def rad(a, y):
        if y <= HD:
            return R0 + 0.12 * (1 - y / HD)
        t = min(1.0, (y - HD) / 2.0)
        return R0 * math.sqrt(max(0.0, 1 - t * t * 0.985))

    prof = [(R0 + 0.35, 0.0), (R0 + 0.33, 0.42), (R0 + 0.12, 0.52)]
    prof += [(rad(0, y), y) for y in (0.9, 1.4, 1.9, 2.4, HD)]
    lathe(g, (0, 0, 0), prof, "brick", "stone", sides=44, crease=40)
    lathe(g, (0, 0, 0), [(R0 + 0.02, HD - 0.16), (R0 + 0.2, HD - 0.12), (R0 + 0.2, HD + 0.06), (R0 - 0.12, HD + 0.14)], "brick_dark", "stone", sides=44, crease=35)
    lathe(g, (0, 0, 0), [(rad(0, HD + 2.0 * k / 9), HD + 2.0 * k / 9) for k in range(9)] + [(0.75, HD + 1.985)], "brick", "stone", sides=44, crease=60)
    lathe(g, (0, HD + 1.93, 0), [(0.95, 0.0), (0.95, 0.24), (0.7, 0.3), (0.6, 0.3), (0.56, 0.05), (0.0, 0.02)], "iron", "metal", sides=20)
    for y in (0.72, 1.35, 2.0, 2.56):                    # iron hoops with their screw locks
        r = rad(0, y) + 0.02
        lathe(g, (0, y, 0), [(r, -0.06), (r + 0.035, -0.055), (r + 0.035, 0.055), (r, 0.06)], "rust_dark", "metal", sides=44, crease=30)
        for a in (0.62, 3.6):
            p = v3(math.sin(a) * (r + 0.07), y, math.cos(a) * (r + 0.07))
            bbox(g, p, (0.34, 0.16, 0.14), "iron", "metal", 0.02, rot=euler_deg(0, math.degrees(a), 0))

    def at(a, r=None):
        n = v3(math.sin(a), 0, math.cos(a))
        return n * (R0 if r is None else r), v3(math.cos(a), 0, -math.sin(a)), n

    for k in range(8):                                   # fire holes
        a = math.radians(45 * k + 22.5)
        o, r, n = at(a, R0 + 0.1)
        with frame(g, o, r, n):
            for sx in (-1, 1):
                bbox(g, (sx * 0.62, 0.6, 0.22), (0.36, 1.2, 0.62), "brick_dark", "stone", 0.02, faces="xXYZ")
            bbox(g, (0, 1.32, 0.16), (1.7, 0.26, 0.6), "brick", "stone", 0.03, faces="xXyYZ")
            qbox(g, (0, 0.6, 0.2), (0.9, 1.2, 0.02), "black", "stone", "Z")
            qbox(g, (0, 0.52, 0.27), (0.84, 0.05, 0.12), "iron", "metal", "xXyYZ")
            for i in range(5):
                rod(g, (-0.32 + i * 0.16, 0.04, 0.3), (-0.32 + i * 0.16, 0.5, 0.3), 0.018, "rust_dark")
            if k % 3:                                    # its iron door, ajar on some
                w = rng.choice([8, 70, 110])
                with frame(g, (-0.42, 0.0, 0.36), v3(math.cos(math.radians(w)), 0, math.sin(math.radians(w))), v3(-math.sin(math.radians(w)), 0, math.cos(math.radians(w)))):
                    bbox(g, (0.42, 0.84, 0), (0.82, 0.62, 0.05), "iron", "metal", 0.015)
                    for y in (0.64, 1.04):
                        qbox(g, (0.42, y, 0.035), (0.8, 0.06, 0.02), "rust_dark", "metal", "xXyYZ")
    o, r, n = at(0.0, R0 + 0.02)                         # the doorway ("wicket")
    with frame(g, o, r, n):
        for sx in (-1, 1):
            bbox(g, (sx * 0.98, 0.95, 0.14), (0.44, 1.9, 0.6), "brick_dark", "stone", 0.02, faces="xXYZ")
        voussoirs(g, 0, 1.42, 0.74, 0.3, 0.16, 0.44, rng, 19)
        ring = [(0.74 * math.cos(math.pi * k / 12), 1.42 + 0.74 * math.sin(math.pi * k / 12), 0.16) for k in range(13)]
        g._oriented([v3(p) for p in ring] + [v3(-0.74, 0, 0.16), v3(0.74, 0, 0.16)], v3(0, 0, 1), "black", 0, "stone")
        for row in range(9):                             # bricked up for the last firing, broken open again
            y = 0.05 + row * 0.1
            for c in range(6):
                x = -0.62 + c * 0.25 + (0.12 if row % 2 else 0.0)
                if abs(x) > 0.66 or (row > 5 and x > 0.1 - (row - 6) * 0.25) or (row > 7 and rng.random() < 0.5):
                    continue
                bbox(g, (x, y, 0.22 + rng.uniform(-0.02, 0.03)), (0.235, 0.09, 0.13), rng.choice(["brick_raw", "brick_raw", "brick_raw", "brick_burnt"]), "stone", 0.01, faces="xXyYZ", rot=euler_deg(0, rng.uniform(-4, 4), 0))
        for i in range(26):                              # and lying in front
            x, z = rng.gauss(0.3, 0.6), 0.55 + abs(rng.gauss(0, 0.7))
            bbox(g, (x, 0.05 + (0.09 if rng.random() < 0.25 else 0.0), z), (0.235, 0.08, 0.115), rng.choice(["brick_raw", "brick_raw", "brick_raw", "brick_burnt"]), "stone", 0.01, faces="xXyYzZ", rot=euler_deg(rng.uniform(-9, 9), rng.uniform(0, 180), rng.uniform(-9, 9)))
    save("kiln_round", g, ((0, 1.7, 0), (7.4, 3.4, 4.6)), ((0, 1.7, 0), (4.6, 3.4, 7.4)), ((0, 1.7, 0), (6.3, 3.4, 6.3)))


def brick_stack():
    """Bricks stacked for the lorry: two neat blocks and one half taken down, on planks, some lying about."""
    g = Geo()
    rng = random.Random(79)
    BL, BH, BW = 0.25, 0.075, 0.12
    for cx, nx, ny, nz in ((-0.82, 6, 15, 8), (0.86, 6, 8, 8)):
        w, d = nx * BL, nz * BW
        for z in (-0.32, 0.32):
            bbox(g, (cx, 0.05, z), (w + 0.1, 0.1, 0.12), "wood_dark", "cloth", 0.01)
        top = 0.1 + ny * BH
        bbox(g, (cx, (top + 0.1) / 2, 0), (w - 0.03, top - 0.1, d - 0.03), "brick", "stone", 0.01, faces="xXzZY")
        for lay in range(ny):                            # the bricks that stand out of the faces
            y = 0.1 + (lay + 0.5) * BH
            for side in range(4):
                n = nx if side < 2 else nz // 2
                for k in range(n):
                    if rng.random() > 0.3 and lay < ny - 1:
                        continue
                    out = rng.uniform(-0.004, 0.016)
                    col = rng.choice(["brick_raw", "brick_raw", "brick_raw", "brick_burnt"])
                    if side < 2:
                        s = 1 if side == 0 else -1
                        bbox(g, (cx - w / 2 + (k + 0.5) * BL, y, s * (d / 2 - BW / 2 + out)), (BL * 0.96, BH * 0.93, BW), col, "stone", 0.008, faces="xXyY" + ("Z" if s > 0 else "z"))
                    else:
                        s = 1 if side == 2 else -1
                        bbox(g, (cx + s * (w / 2 - BW / 2 + out), y, -d / 2 + (k + 0.5) * 2 * BW), (BW, BH * 0.93, 2 * BW * 0.96), col, "stone", 0.008, faces="yYzZ" + ("X" if s > 0 else "x"))
        for k in range(rng.randint(7, 12)):              # odd ones on top
            bbox(g, (cx + rng.uniform(-w / 2 + 0.15, w / 2 - 0.15), top + BH / 2, rng.uniform(-d / 2 + 0.1, d / 2 - 0.1)), (BL * 0.96, BH, BW * 0.96), rng.choice(["brick_raw", "brick_raw", "brick_burnt"]), "stone", 0.01, faces="xXYzZ", rot=euler_deg(0, rng.choice([0, 0, 90, 90, rng.uniform(0, 180)]), 0))
    for k in range(14):
        a = rng.uniform(0, 2 * math.pi)
        bbox(g, (0.4 + math.cos(a) * rng.uniform(0.9, 1.6), 0.045, 0.75 + abs(math.sin(a)) * rng.uniform(0.0, 0.5)), (BL * 0.96, BH, BW * 0.96), rng.choice(["brick_raw", "brick_raw", "brick_burnt"]), "stone", 0.01, rot=euler_deg(rng.uniform(-6, 6), rng.uniform(0, 180), rng.uniform(-6, 6)))
    save("brick_stack", g, ((0, 0.6, 0), (3.3, 1.2, 1.1)))


def build_all(out_dir, collide):
    global OUT, _collide
    OUT, _collide = out_dir, collide
    saloon("car_black", "lacquer_black", "lacquer_black", 11)
    saloon("car_green", "lacquer_green", "lacquer_black", 12)
    saloon("car_red", "lacquer_red", "lacquer_black", 13)
    saloon("car_wreck", "rust_dark", "soot", 14, burnt=True)
    lorry("lorry_army", "lacquer_army", "olive", 21, "crates")
    lorry("lorry_open", "lacquer_grey", None, 22, "sacks")
    handcart()
    bicycle()
    ad_column()
    wire_pole()
    tram_mast("tram_mast", 1)
    tram_mast("tram_mast_2", 2)
    street_pump()
    post_box()
    bins()
    coal_sacks()
    crate_stack()
    scaffold()
    laundry("laundry_a", 91, ["sheet", "shirt", "trousers", "towel", "sheet", "shirt"])
    laundry("laundry_b", 92, ["shirt", "shirt", "towel", "towel", "trousers", "sheet", "towel"])
    laundry("laundry_c", 93, ["sheet", "sheet", "towel", "shirt", "trousers"])
    iron_fence()
    planter()
    cafe_table()
    street_clock()
    metro_entrance()
    triumph_arch()
    monument_voice()
    portal_crane()
    pipe_bridge()
    quarry_derrick()
    stone_blocks()
    brick_wall()
    kiln()
    brick_stack()


if __name__ == "__main__":
    import sys
    out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "models")
    meta = {}
    P.OUT = out
    build_all(out, lambda name, *b: meta.__setitem__(name, b))
    print("street: %d models" % len(MODELS))
