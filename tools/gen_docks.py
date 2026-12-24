"""The buildings and cranes of the harbour stage: sheds, fish market, Customs House, granary, lighthouse, portal crane.

Fronts look along +z; the origin is on the ground in the middle of the footprint. Dark window panes go into the nodes
win_a / win_b as on every other building (the game lights them when a district is free). Quay furniture, bridges and the
battery: tools/gen_harbour.py; ships: tools/gen_ships.py.
"""
import math
import random

import numpy as np

import gen_harbour as H
import gen_props as P
import gen_ships as S
from gen_props import (UP, bbox, beam, curve_tube, frame, ibeam, ladder, lettering, polygonal, qbox, quad, rivets,
                       sbox, sweep, tessellation, torus)
from gen_ships import lathe, oriented, rod, save
from glb import Geo, normalize, rot_x, rot_y, rot_z, v3


def house(name, g, dark, *boxes):
    """Saves a building with its two groups of dark windows."""
    save(name, [("mesh", g, (0, 0, 0), [])] + [(n, d, (0, 0, 0), []) for n, d in zip(("win_a", "win_b"), dark) if d.arrays()], *boxes)


# ---------------------------------------------------------------------------
# parts of walls (all in a wall frame: x right, y up, z out of the wall)
# ---------------------------------------------------------------------------

def band(g, x0, x1, y, out=0.12, hgt=0.3, col="concrete_light"):
    """String course."""
    sweep(g, [v3(x0, y, 0), v3(x1, y, 0)], P.prof_band(out, hgt), col, "stone", axis=(0, 1, 0))


def pier(g, x, w, y0, y1, d=0.2, col="brick", cap="concrete_light"):
    """A flat brick pier with a sloping stone cap."""
    bbox(g, (x, (y0 + y1) / 2, d / 2), (w, y1 - y0, d), col, "stone", 0.03, "ZxX")
    if cap:
        q = [(x - w / 2 - 0.04, y1, d + 0.05), (x + w / 2 + 0.04, y1, d + 0.05), (x + w / 2 + 0.04, y1 + 0.24, 0.0), (x - w / 2 - 0.04, y1 + 0.24, 0.0)]
        oriented(g, q, (0, 1, 1), cap, "stone")
        qbox(g, (x, y1 - 0.06, d / 2 + 0.025), (w + 0.08, 0.12, d + 0.05), cap, "stone", "ZxXy")
        for s in (-1, 1):
            oriented(g, [(x + s * (w / 2 + 0.04), y1, 0.0), (x + s * (w / 2 + 0.04), y1, d + 0.05), (x + s * (w / 2 + 0.04), y1 + 0.24, 0.0)], (s, 0, 0), cap, "stone")


def boards(g, x, y0, w, h, col, z=0.05, n=None, brace=None, straps="iron", t=0.06):
    """A leaf of upright boards with ledges and an optional brace (1 / -1 = which way it rises)."""
    bbox(g, (x, y0 + h / 2, z), (w, h, t), col, "cloth", 0.012, "ZxXyY")
    f = z + t / 2
    n = n or max(3, int(round(w / 0.24)))
    for k in range(1, n):
        qbox(g, (x - w / 2 + w * k / n, y0 + h / 2, f + 0.001), (0.018, h - 0.03, 0.002), "black", "cloth", "Z")
    for yy in (0.12, 0.5, 0.88) if h > 2.6 else (0.16, 0.84):
        qbox(g, (x, y0 + h * yy, f + 0.018), (w - 0.06, 0.15 if h > 2 else 0.1, 0.036), col, "cloth", "ZyY")
    if brace:
        ya, yb = y0 + h * (0.12 if h > 2.6 else 0.16) + 0.08, y0 + h * (0.5 if h > 2.6 else 0.84) - 0.08
        beam(g, (x - brace * (w / 2 - 0.1), ya, f + 0.018), (x + brace * (w / 2 - 0.1), yb, f + 0.018), 0.036, 0.13, col, "cloth", up=(0, 1, 0), bevel=0, faces="xXyY")
        if h > 2.6:
            beam(g, (x - brace * (w / 2 - 0.1), y0 + h * 0.5 + 0.08, f + 0.018), (x + brace * (w / 2 - 0.1), y0 + h * 0.88 - 0.08, f + 0.018), 0.036, 0.13, col, "cloth", up=(0, 1, 0), bevel=0, faces="xXyY")


def sliding_doors(g, x, y0, w, h, col, open_=0.0, rail=None):
    """Two sliding leaves on a top rail with rollers, a dark opening behind; open_: how far (0..1) the right leaf is pushed
    aside."""
    quad(g, [(x - w / 2, y0, 0.012), (x + w / 2, y0, 0.012), (x + w / 2, y0 + h, 0.012), (x - w / 2, y0 + h, 0.012)], "black", "cloth")
    for s in (-1, 1):
        qbox(g, (x + s * (w / 2 + 0.09), y0 + h / 2, 0.08), (0.18, h, 0.16), "steel_ship_dk", "cloth", "ZxX")
    qbox(g, (x, y0 + h + 0.1, 0.08), (w + 0.36, 0.2, 0.16), "steel_ship_dk", "cloth", "ZyYxX")
    r0, r1 = x - w / 2 - 0.2, x + w / 2 + 0.2 + open_ * w / 2
    qbox(g, ((r0 + r1) / 2, y0 + h + 0.14, 0.3), (r1 - r0, 0.12, 0.09), "steel_dark", "cloth", "ZyYxXz")
    for s, dx in ((-1, 0.0), (1, open_ * w / 2)):
        c = x + s * w / 4 + dx
        boards(g, c, y0 + 0.05, w / 2 - 0.02, h, col, z=0.24, brace=-s)
        for q in (-1, 1):
            qbox(g, (c + q * w * 0.15, y0 + h + 0.08, 0.36), (0.1, 0.34, 0.03), "iron", "metal", "ZxXyY")
            lathe(g, (c + q * w * 0.15, y0 + h + 0.22, 0.32), [(0.0, 0.0), (0.09, 0.0), (0.09, 0.05), (0.0, 0.05)], "iron", "metal", sides=9, axis=(0, 0, 1))
        qbox(g, (c - s * (w / 4 - 0.18), y0 + 1.15, 0.33), (0.05, 0.34, 0.05), "steel_dark", "cloth", "ZxXyY")


def arch_window(g, dark, rng, x, yb, w, h, lit=0.15, arch=0.22, nx=3, ny=4, sur="brick_dark", sill="concrete_light", bar="steel_ship_dk", sw=0.2, key=None):
    """A window under a flat brick arch: panes behind iron bars, a brick surround standing out, a stone sill."""
    tgt, col, mat = P.pane_target(g, dark, rng, lit)
    tgt.poly(P.opening(x, yb, w, h, arch, 5, z=0.014), col, 0, mat)
    top = yb + h - arch
    for k in range(1, nx):
        xx = x - w / 2 + w * k / nx
        t = arch * (1 - (2 * abs(xx - x) / w) ** 2)
        qbox(g, (xx, (yb + top + t) / 2, 0.028), (0.045, top + t - yb, 0.028), bar, "cloth", "ZxX")
    for k in range(1, ny):
        qbox(g, (x, yb + (h - arch * 0.4) * k / ny, 0.028), (w, 0.04, 0.026), bar, "cloth", "ZyY")
    sweep(g, list(reversed(P.opening(x, yb, w, h, arch, 5))), [(0.07, 0.0), (0.07, 0.045), (0.0, 0.045)], bar, "cloth", axis=(0, 0, 1), closed=True, crease=50)
    if sur:
        sweep(g, P.opening(x, yb, w, h, arch, 5), [(sw, 0.0), (sw, 0.07), (0.0, 0.07), (0.0, 0.0)], sur, "stone", axis=(0, 0, 1), closed=False, caps=True, crease=30)
    if key:
        bbox(g, (x, yb + h + sw * 0.4, 0.06), (0.24, sw * 1.7, 0.14), key, "stone", 0.02, "ZyYxX")
    if sill:
        sweep(g, [v3(x - w / 2 - sw - 0.06, yb, 0), v3(x + w / 2 + sw + 0.06, yb, 0)], P.prof_sill(0.17, 0.12), sill, "stone", axis=(0, 1, 0))


def hoist(g, x, y, z1, rope_to, col="steel_ship_dk", hood="slate", w=1.1):
    """A cat-head: a beam out of the wall under a little gabled hood, a block with rope and hook."""
    ibeam(g, (x, y, -0.1), (x, y, z1), 0.3, 0.16, 0.025, 0.02, col, UP, "cloth")
    for s in (-1, 1):
        beam(g, (x + s * w * 0.42, y - 0.62, 0.03), (x + s * w * 0.42, y + 0.18, z1 - 0.25), 0.09, 0.09, "wood_dark", "cloth", up=UP, bevel=0.01)
        oriented(g, [(x, y + 0.85, 0.0), (x, y + 0.85, z1 + 0.12), (x + s * w * 0.72, y + 0.2, z1 + 0.12), (x + s * w * 0.72, y + 0.2, 0.0)], (s, 1, 0), hood, "stone")
        oriented(g, [(x, y + 0.79, 0.0), (x, y + 0.79, z1 + 0.12), (x + s * w * 0.72, y + 0.14, z1 + 0.12), (x + s * w * 0.72, y + 0.14, 0.0)], (-s, -1, 0), "wood_dark", "cloth")
        beam(g, (x, y + 0.8, z1 + 0.12), (x + s * w * 0.74, y + 0.14, z1 + 0.12), 0.05, 0.16, "wood_dark", "cloth", up=UP, bevel=0)
    oriented(g, [(x - w * 0.55, y + 0.24, z1), (x + w * 0.55, y + 0.24, z1), (x, y + 0.76, z1)], (0, 0, 1), "wood_dark", "cloth")
    zz = z1 - 0.22
    qbox(g, (x, y - 0.3, zz), (0.12, 0.34, 0.2), "steel_dark", "cloth")
    lathe(g, (x, y - 0.42, zz), [(0.0, -0.05), (0.17, -0.05), (0.13, 0.0), (0.17, 0.05), (0.0, 0.05)], "iron", "metal", sides=10, axis=(1, 0, 0))
    rod(g, (x, y - 0.5, zz + 0.15), (x, rope_to, zz + 0.15), 0.025, "rope", "cloth", sides=4)
    rod(g, (x, y - 0.5, zz - 0.15), (x, rope_to - 0.6, zz - 0.1), 0.02, "rope", "cloth", sides=4)
    lathe(g, (x, rope_to, zz + 0.15), [(0.0, -0.13), (0.07, -0.08), (0.07, 0.06), (0.0, 0.12)], "black", "cloth", sides=7)
    curve_tube(g, [(x, rope_to - 0.12, zz + 0.15), (x + 0.1, rope_to - 0.25, zz + 0.15), (x + 0.02, rope_to - 0.37, zz + 0.15), (x - 0.1, rope_to - 0.28, zz + 0.15)], 0.022, "iron", "metal", sides=5)


def gutter(g, a, b, r=0.09, col="steel_dark"):
    """A half-round gutter between two points."""
    a, b = v3(a), v3(b)
    d = normalize(b - a)
    s = normalize(np.cross(d, UP))
    pts = lambda c, q: [c + s * math.cos(t) * q + v3(0, math.sin(t) * q, 0) for t in np.linspace(math.pi, 2 * math.pi, 6)]
    for p0, p1, q0, q1 in zip(pts(a, r), pts(a, r)[1:], pts(b, r), pts(b, r)[1:]):
        m = (p0 + p1) / 2 - a
        oriented(g, [p0, p1, q1, q0], m, col, "metal")
        oriented(g, [p0, p1, q1, q0], -m, col, "metal")


def coping(g, a, b, w=0.44, t=0.16, col="concrete_light"):
    beam(g, a, b, w, t, col, "stone", up=UP, bevel=0.025)


def skylight(g, dark, rng, p, u, d, w, ln, n=3):
    """A raised roof light: p its middle on the slope, u along the ridge, d down the slope."""
    p, u, d = v3(p), normalize(v3(u)), normalize(v3(d))
    nn = normalize(np.cross(u, d))
    nn = nn if nn[1] > 0 else -nn
    c = [p + u * a * w / 2 + d * b * ln / 2 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for a, b in zip(c, c[1:] + c[:1]):
        oriented(g, [a, b, b + nn * 0.16, a + nn * 0.16], (a + b) / 2 - p, "steel_dark", "metal")
    tgt, col, mat = P.pane_target(g, dark, rng, 0.1)
    tgt._oriented([q + nn * 0.15 for q in c], nn, col, 0, mat)
    for k in range(n + 1):
        q = p + u * (-w / 2 + w * k / n)
        beam(g, q - d * ln / 2 + nn * 0.17, q + d * ln / 2 + nn * 0.17, 0.05, 0.04, "steel_dark", "metal", up=nn, bevel=0, faces="xXyY")
    for s in (-1, 1):
        beam(g, p - u * w / 2 + d * s * ln / 2 + nn * 0.17, p + u * w / 2 + d * s * ln / 2 + nn * 0.17, 0.07, 0.05, "steel_dark", "metal", up=nn, bevel=0)


# ---------------------------------------------------------------------------
# sheds
# ---------------------------------------------------------------------------

@tessellation(0.12, 14)
def dock_shed_a():
    """Shed 3: a brick warehouse with two gables to the quay, three floors of loading doors under cat-heads, a loading stage
    with ramp and steps, iron-barred windows, slate roofs with lights and ventilators."""
    rng = random.Random(1701)
    g, dark = Geo(), (Geo(), Geo())
    ZF, ZB, EV, RG = 6.0, -7.0, 8.0, 11.45
    BR, TR, ST = "brick", "brick_dark", "concrete_light"
    walls = [((-14, 0, ZF), (1, 0, 0), (0, 0, 1), 28.0), ((14, 0, ZB), (-1, 0, 0), (0, 0, -1), 28.0), ((14, 0, ZF), (0, 0, -1), (1, 0, 0), ZF - ZB), ((-14, 0, ZB), (0, 0, 1), (-1, 0, 0), ZF - ZB)]
    for fi, (o, r, n, width) in enumerate(walls):
        with frame([g, dark[0], dark[1]], o, r, n):
            qbox(g, (width / 2, 0.5, 0.06), (width + 0.12, 1.0, 0.12), "granite", "stone", "ZxXY")
            if fi < 2:
                for c in (7.0, 21.0):
                    oriented(g, [(c - 7, 0, 0), (c + 7, 0, 0), (c + 7, EV, 0), (c, RG, 0), (c - 7, EV, 0)], (0, 0, 1), BR, "stone")
                    for s in (-1, 1):
                        coping(g, (c + s * 7.06, EV + 0.08, -0.06), (c, RG + 0.12, -0.06))
                        bbox(g, (c + s * 6.95, EV + 0.05, -0.04), (0.62, 0.42, 0.56), ST, "stone", 0.03)
                        pier(g, c + s * (6.55 if s * (c - 14) > 0 else 6.7), 0.9, 1.0, EV - 0.25, 0.22, BR)
                        pier(g, c + s * 2.75, 0.62, 1.0, EV + 0.55, 0.22, BR)
                        # stepped brick arcading under the coping
                        for k in range(8):
                            t = (k + 0.9) / 9.0
                            qbox(g, (c + s * 6.6 * (1 - t), EV - 0.1 + (RG - EV) * t - 0.28, 0.05), (0.34, 0.3, 0.1), TR, "stone", "ZxXy")
                    bbox(g, (c, RG + 0.28, -0.06), (0.5, 0.36, 0.5), ST, "stone", 0.05)
                    band(g, c - 7, c + 7, 4.72)
                    if fi == 0:
                        sliding_doors(g, c, 1.02, 3.6, 3.1, "wood_teal", 0.62 if c < 10 else 0.0)
                        # iron awning over the loading door
                        q = [(c - 2.6, 4.72, 0.02), (c + 2.6, 4.72, 0.02), (c + 2.6, 4.42, 0.98), (c - 2.6, 4.42, 0.98)]
                        oriented(g, q, (0, 1, 0.3), "asbestos_dark", "metal")
                        oriented(g, [v3(p) - v3(0, 0.03, 0) for p in q], (0, -1, 0), "asbestos_dark", "metal")
                        qbox(g, (c, 4.4, 0.98), (5.24, 0.12, 0.05), "steel_ship_dk", "cloth", "ZzyYxX")
                        for s in (-1.0, 1.0):
                            beam(g, (c + s * 2.45, 3.72, 0.05), (c + s * 2.45, 4.38, 0.92), 0.06, 0.06, "steel_ship_dk", "cloth", up=UP, bevel=0)
                            beam(g, (c + s * 2.45, 4.62, 0.05), (c + s * 2.45, 4.38, 0.92), 0.06, 0.06, "steel_ship_dk", "cloth", up=UP, bevel=0)
                    else:
                        arch_window(g, dark, rng, c, 1.7, 1.9, 2.3, 0.1, 0.3, 4, 4)
                    # hatches above, one over the other, and the cat-head
                    for y, w, h in ((5.25, 1.9, 2.15), (8.45, 1.5, 1.75)):
                        if fi == 0 or y > 8:
                            quad(g, [(c - w / 2, y, 0.012), (c + w / 2, y, 0.012), (c + w / 2, y + h, 0.012), (c - w / 2, y + h, 0.012)], "black", "cloth")
                            sweep(g, P.opening(c, y, w, h, 0.0), [(0.24, 0.0), (0.24, 0.08), (0.0, 0.08), (0.0, 0.0)], TR, "stone", axis=(0, 0, 1), closed=False, caps=True, crease=30)
                            bbox(g, (c, y + h + 0.2, 0.06), (w + 0.7, 0.32, 0.18), ST, "stone", 0.03, "ZyYxX")
                            qbox(g, (c, y - 0.07, 0.14), (w + 0.5, 0.12, 0.28), "wood_tar_x", "cloth", "ZyYxX")
                            if fi == 0 and y < 6 and c > 10:                                      # one pair stands open
                                for s in (-1, 1):
                                    boards(g, c + s * (w / 2 + 0.52), y + 0.02, w / 2 - 0.05, h - 0.05, "wood_teal", z=0.17)
                                rod(g, (c - w / 2, y + 1.0, 0.05), (c + w / 2, y + 1.0, 0.05), 0.025, "steel_dark", "metal", sides=5)
                            else:
                                for s in (-1, 1):
                                    boards(g, c + s * w / 4, y + 0.02, w / 2 - 0.02, h - 0.03, "wood_teal", z=0.04, brace=s)
                        else:
                            arch_window(g, dark, rng, c, y + 0.1, 1.5, 1.9, 0.15, 0.25)
                    if fi == 0:
                        hoist(g, c, RG - 0.95, 1.35, 6.6 if c < 10 else 4.95)
                    for s in (-1, 1):
                        arch_window(g, dark, rng, c + s * 4.65, 1.75, 1.45, 2.3, 0.2)
                        arch_window(g, dark, rng, c + s * 4.65, 5.4, 1.45, 1.9, 0.2)
                        for y in (1.75, 5.4):
                            for k in (-1, 1):                                                         # iron shutters, folded back
                                qbox(g, (c + s * 4.65 + k * 1.17, y + 0.92, 0.09), (0.5, 1.8, 0.03), "steel_green", "cloth", "ZxXyY")
                                for yy in (0.3, 1.5):
                                    qbox(g, (c + s * 4.65 + k * 1.17, y + yy, 0.112), (0.5, 0.06, 0.014), "steel_ship_dk", "cloth", "Z")
                if fi == 0:                                                                              # the shed's name between the gables
                    bbox(g, (14, 8.62, -0.12), (5.5, 1.9, 0.5), BR, "stone", 0.03, "ZzxX")
                    coping(g, (11.1, 9.66, -0.12), (16.9, 9.66, -0.12), 0.7, 0.2)
                    bbox(g, (14, 8.72, 0.17), (4.9, 1.2, 0.08), "black", "cloth", 0.015, "ZxXyY")
                    for x0, y0, x1, y1 in ((11.62, 8.2, 16.38, 8.2), (11.62, 9.24, 16.38, 9.24)):
                        qbox(g, ((x0 + x1) / 2, y0, 0.215), (x1 - x0, 0.03, 0.008), "cream", "cloth", "Z")
                    lettering(g, "SHED 3", 14, 8.72, 0.21, 4.4, 0.78, "cream", "cloth", raised=0.03)
                    for x in (3.0, 25.0):
                        P.wall_lamp(g, x + (0.55 if x < 14 else -0.55), 4.1)
                    for x in (0.35, 14.0, 27.65):
                        P.drainpipe(g, x, 0.3, 1.0, EV - 0.2)
            else:
                quad(g, [(0, 0, 0), (width, 0, 0), (width, EV, 0), (0, EV, 0)], BR, "stone")
                for x in (0.45, 4.35, 8.65, width - 0.45):
                    pier(g, x, 0.9 if x < 1 or x > 12 else 0.7, 1.0, EV - 0.5, 0.22, BR)
                band(g, 0, width, 4.72)
                for k in range(26):                                                                      # corbels under the eaves
                    qbox(g, (0.25 + k * 0.5, EV - 0.26, 0.07), (0.22, 0.3, 0.14), TR, "stone", "ZxXy")
                for i, x in enumerate((2.4, 6.5, 10.65)):
                    if i == 1 and fi == 2:
                        P.door(g, x, 1.3, 2.4, col="steel_green", sur=0.18, sur_col=ST, glass=None, double=False)
                        P.wall_lamp(g, x, 3.6)
                    else:
                        arch_window(g, dark, rng, x, 1.75, 1.6, 2.3, 0.15)
                    arch_window(g, dark, rng, x, 5.4, 1.6, 1.8, 0.15)
                P.drainpipe(g, 4.35, 0.33, 0.0, EV - 0.1)
    # the loading stage with its ramp and steps
    bbox(g, (1.1, 0.44, 6.5), (23.0, 0.88, 1.0), TR, "stone", 0.02, "ZxX")
    bbox(g, (1.1, 0.94, 6.5), (23.1, 0.14, 1.02), "concrete", "stone", 0.02, "ZYxXy")
    g.rbox((1.1, 0.78, 7.02), (22.9, 0.22, 0.1), "wood_tar_x", 0, "cloth", bevel=0.025)
    for x in np.arange(-9.0, 12.0, 3.4):
        qbox(g, (x, 0.42, 7.005), (1.3, 0.5, 0.01), "black", "cloth", "Z")
        for k in range(5):
            qbox(g, (x - 0.5 + k * 0.25, 0.42, 7.012), (0.03, 0.5, 0.012), "iron", "metal", "ZxX")
    oriented(g, [(-14, 0.02, 6.0), (-14, 0.02, 7.0), (-10.4, 1.01, 7.0), (-10.4, 1.01, 6.0)], UP, "concrete", "stone")
    oriented(g, [(-14, 0.0, 7.0), (-10.4, 0.0, 7.0), (-10.4, 1.01, 7.0), (-14, 0.02, 7.0)], (0, 0, 1), TR, "stone")
    for k in range(4):
        sbox(g, (12.6 + 0.175 + k * 0.35, (0.8 - 0.2 * k) / 2, 6.5), (0.35, 0.8 - 0.2 * k, 1.0), "concrete", "stone")
    for x in (-10.3, 12.5):
        lathe(g, (x, 1.0, 6.88), [(0.09, 0.0), (0.09, 0.5), (0.05, 0.6), (0.0, 0.62)], "iron", "metal", sides=9)
    for x, z, s, yaw in ((-3.6, 6.45, (1.0, 0.9, 0.8), 0.06), (-2.7, 6.5, (0.7, 0.6, 0.7), -0.2), (-3.5, 6.45, (0.7, 0.55, 0.6), 0.3), (3.7, 6.5, (1.1, 0.8, 0.8), 0.0)):
        S.crate_box(g, (x, 1.01 if s[0] != 0.7 or x > -3 else 1.91, z), s, "wood", yaw, rng)
    # roofs: two ridges running back from the quay
    for c in (-7.0, 7.0):
        for s in (-1, 1):
            outer = s * c > 0
            e = 7.42 if outer else 7.0
            f = lambda q: RG - 0.1 - (RG - 0.1 - EV) * q / 7.0
            q = [(c, f(0), ZF - 0.1), (c, f(0), ZB + 0.1), (c + s * e, f(e), ZB + 0.1), (c + s * e, f(e), ZF - 0.1)]
            oriented(g, q, (s * 0.5, 1, 0), "slate", "stone")
            if outer:
                oriented(g, [(c + s * 7.0, f(e) - 0.12, ZF - 0.1), (c + s * 7.0, f(e) - 0.12, ZB + 0.1), (c + s * e, f(e) - 0.12, ZB + 0.1), (c + s * e, f(e) - 0.12, ZF - 0.1)], (0, -1, 0), "wood_dark", "cloth")
                oriented(g, [(c + s * e, f(e) - 0.12, ZF - 0.1), (c + s * e, f(e) - 0.12, ZB + 0.1), (c + s * e, f(e), ZB + 0.1), (c + s * e, f(e), ZF - 0.1)], (s, 0, 0), "wood_dark", "cloth")
                gutter(g, (c + s * (e + 0.07), f(e) - 0.05, ZF - 0.1), (c + s * (e + 0.07), f(e) - 0.05, ZB + 0.1))
            d = v3(s * 7.0, -(RG - 0.1 - EV), 0)
            for z in (-3.9, 0.0, 3.6):
                skylight(g, dark, rng, (c + s * 3.3, f(3.3), z), (0, 0, 1), d, 1.7, 1.9)
        qbox(g, (c, RG - 0.06, (ZF + ZB) / 2), (0.34, 0.12, ZF - ZB - 0.3), "zinc", "metal", "xXY")
        for z in (-4.3, 0.9):                                                                              # ventilators on the ridge
            bbox(g, (c, RG + 0.3, z), (1.0, 0.95, 1.7), "wood_dark", "cloth", 0.02, "xXzZ")
            for k in range(4):
                for s in (-1, 1):
                    oriented(g, [(c + s * 0.5, RG + 0.16 + k * 0.17, z - 0.72), (c + s * 0.5, RG + 0.16 + k * 0.17, z + 0.72), (c + s * 0.6, RG + 0.06 + k * 0.17, z + 0.72), (c + s * 0.6, RG + 0.06 + k * 0.17, z - 0.72)], (s, 0.6, 0), "wood_deck", "cloth")
            for s in (-1, 1):
                oriented(g, [(c, RG + 1.22, z - 1.05), (c, RG + 1.22, z + 1.05), (c + s * 0.78, RG + 0.74, z + 1.05), (c + s * 0.78, RG + 0.74, z - 1.05)], (s, 1, 0), "slate", "stone")
                oriented(g, [(c - 0.5, RG + 0.77, z + s * 0.85), (c + 0.5, RG + 0.77, z + s * 0.85), (c, RG + 1.2, z + s * 0.85)], (0, 0, s), "wood_dark", "cloth")
    oriented(g, [(-0.4, EV + 0.05, ZF - 0.3), (0.4, EV + 0.05, ZF - 0.3), (0.4, EV + 0.05, ZB), (-0.4, EV + 0.05, ZB)], UP, "zinc", "metal")
    house("dock_shed_a", g, dark, ((0, 6.0, -0.5), (28.0, 12.0, 13.0)), ((0, 0.5, 6.5), (28.0, 1.0, 1.0)))


@tessellation(0.12, 14)
def dock_shed_b():
    """Shed 7: a transit shed of corrugated iron on a timber frame: three sliding doors under a long awning (the middle one
    stands open), a louvred ridge, the number painted on the gables, patched sheets, fire buckets."""
    rng = random.Random(1702)
    g, dark = Geo(), (Geo(), Geo())
    ZF, ZB, EV, RG, X = 5.0, -6.0, 5.3, 7.15, 11.0
    C, T = "asbestos_teal", "wood_white"
    zc = (ZF + ZB) / 2
    walls = [((-X, 0, ZF), (1, 0, 0), (0, 0, 1), 2 * X), ((X, 0, ZB), (-1, 0, 0), (0, 0, -1), 2 * X), ((X, 0, ZF), (0, 0, -1), (1, 0, 0), ZF - ZB), ((-X, 0, ZB), (0, 0, 1), (-1, 0, 0), ZF - ZB)]
    for fi, (o, r, n, width) in enumerate(walls):
        with frame([g, dark[0], dark[1]], o, r, n):
            hole = [(9.0, 0.0, 13.0, 4.0)] if fi == 0 else []
            P.holed_wall(g, 0, width, 0.5, EV, hole, C, "metal")
            P.holed_wall(g, 0, width, 0.0, 0.5, hole, "concrete", "stone", z=0.06)
            for a, b in ((0, 9.0), (13.0, width)) if fi == 0 else ((0, width),):
                qbox(g, ((a + b) / 2, 0.5, 0.03), (b - a, 0.02, 0.06), "concrete", "stone", "Y")
            for k in range(rng.randint(3, 5)):                                                      # newer and rustier sheets
                x, y = rng.uniform(1.0, width - 1.0), rng.choice((0.55, 2.4))
                w = rng.choice((0.9, 1.8))
                if fi == 0 and abs(x - width / 2) < 3:
                    continue
                qbox(g, (min(x, width - 1.0), y + 0.9, 0.012), (w, 1.8, 0.012), rng.choice(("asbestos", "asbestos_dark", "asbestos_dark")), "metal", "ZxXyY")
            for x in (0.07, width - 0.07):
                bbox(g, (x, EV / 2, 0.05), (0.24, EV, 0.1), T, "cloth", 0.02, "ZxX")
            if fi == 0:
                for c, op in ((4.2, 0.0), (17.8, 0.0)):
                    sliding_doors(g, c, 0.06, 4.0, 3.9, "wood_ox", op)
                    for k in range(4):
                        P.steel_window(g, dark, rng, c - 1.5 + k, 4.42, 0.9, 0.62, 0.2, broken=0.0, boarded=0.0, vent=0.0, lintel=False)
                c = 11.0                                                                                # the open door: a dark room with goods
                for s in (-1, 1):
                    oriented(g, [(c + s * 2.0, 0, 0), (c + s * 2.0, 4.0, 0), (c + s * 2.0, 4.0, -2.6), (c + s * 2.0, 0, -2.6)], (-s, 0, 0), "wood_tar", "cloth")
                    qbox(g, (c + s * 2.09, 2.0, 0.08), (0.18, 4.0, 0.16), "steel_ship_dk", "cloth", "ZxX")
                    boards(g, c + s * 3.05, 0.1, 1.98, 3.9, "wood_ox", z=0.24, brace=-s)
                oriented(g, [(c - 2, 0.02, 0.1), (c + 2, 0.02, 0.1), (c + 2, 0.02, -2.6), (c - 2, 0.02, -2.6)], UP, "wood_dark", "cloth")
                oriented(g, [(c - 2, 4.0, 0), (c + 2, 4.0, 0), (c + 2, 4.0, -2.6), (c - 2, 4.0, -2.6)], (0, -1, 0), "wood_tar", "cloth")
                oriented(g, [(c - 2, 0, -2.6), (c + 2, 0, -2.6), (c + 2, 4.0, -2.6), (c - 2, 4.0, -2.6)], (0, 0, 1), "black", "cloth")
                qbox(g, (c, 4.1, 0.08), (4.36, 0.2, 0.16), "steel_ship_dk", "cloth", "ZyYxX")
                qbox(g, (c, 4.14, 0.3), (8.2, 0.12, 0.09), "steel_dark", "cloth", "ZyYxXz")
                for x, y, z, s, yaw in ((c - 1.2, 0.03, -1.5, (1.2, 1.1, 1.2), 0.05), (c - 1.1, 1.13, -1.6, (1.0, 0.8, 1.0), -0.12), (c + 1.1, 0.03, -1.7, (1.3, 0.9, 1.1), 0.1), (c + 0.1, 0.03, -2.0, (0.9, 0.7, 0.8), 0.3)):
                    S.crate_box(g, (x, y, z), s, "wood", yaw, rng)
                g.rbox((c, 0.06, 0.55), (4.0, 0.1, 1.1), "wood_deck", 0, "cloth", bevel=0.02)
                # the board on the edge of the roof
                for s in (-1, 1):
                    beam(g, (c + s * 2.2, 5.0, 0.32), (c + s * 2.2, 6.5, 0.32), 0.12, 0.12, "wood_dark", "cloth", up=(0, 0, 1), bevel=0.012)
                    beam(g, (c + s * 2.2, 6.35, 0.3), (c + s * 2.2, 5.65, -0.9), 0.08, 0.08, "wood_dark", "cloth", up=UP, bevel=0)
                bbox(g, (c, 6.05, 0.41), (5.6, 1.08, 0.07), "black", "cloth", 0.015, "zZxXyY")
                for y in (5.57, 6.53):
                    qbox(g, (c, y, 0.449), (5.4, 0.03, 0.008), "cream", "cloth", "Z")
                lettering(g, "SHED 7", c, 6.05, 0.445, 4.9, 0.72, "cream", "cloth", raised=0.03)
                # the long awning on brackets and posts
                q = [(0.2, 5.12, 0.05), (21.8, 5.12, 0.05), (21.8, 4.78, 1.0), (0.2, 4.78, 1.0)]
                rs = 12
                for k in range(rs):
                    a, b = 0.2 + 21.6 * k / rs, 0.2 + 21.6 * (k + 1) / rs
                    col = rng.choice(("asbestos", "asbestos_dark", "asbestos"))
                    lift = 0.012 * (k % 2)
                    p = [(a, 5.12 + lift, 0.05), (b, 5.12 + lift, 0.05), (b, 4.78 + lift, 1.0), (a, 4.78 + lift, 1.0)]
                    oriented(g, p, (0, 1, 0.3), col, "metal")
                    oriented(g, [v3(e) - v3(0, 0.02, 0) for e in p], (0, -1, 0), "asbestos_dark", "metal")
                qbox(g, (11, 4.72, 0.95), (21.7, 0.14, 0.08), "wood_dark_x", "cloth", "ZzyYxX")
                for x in (0.4, 6.8, 15.2, 21.6):
                    beam(g, (x, 0.0, 0.86), (x, 4.68, 0.86), 0.16, 0.16, T, "cloth", up=(0, 0, 1), bevel=0.02)
                    bbox(g, (x, 0.2, 0.86), (0.3, 0.4, 0.3), "concrete", "stone", 0.03)
                    beam(g, (x, 4.0, 0.86), (x, 4.62, 0.3), 0.08, 0.1, T, "cloth", up=UP, bevel=0)
                    beam(g, (x, 4.68, 0.86), (x, 5.02, 0.02), 0.09, 0.12, "wood_dark", "cloth", up=UP, bevel=0)
            elif fi == 1:
                for x in (3.4, 8.2, 13.8, 18.6):
                    P.steel_window(g, dark, rng, x, 2.0, 2.4, 1.7, 0.15, lintel=False)
                sliding_doors(g, 11.0, 0.06, 2.4, 3.0, "wood_ox")
                P.drainpipe(g, 0.5, 0.1, 0.0, EV)
            else:                                                                                       # gables with the number
                oriented(g, [(0, EV, 0), (width, EV, 0), (width / 2, RG, 0)], (0, 0, 1), C, "metal")
                for s in (-1, 1):
                    beam(g, (width / 2 + s * (width / 2 + 0.3), EV - 0.12, 0.1), (width / 2, RG + 0.02, 0.1), 0.2, 0.2, T, "cloth", up=UP, bevel=0.015)
                lettering(g, "7", width / 2, 3.55, 0.012, 3.0, 2.3, "white", "cloth", bold=0.16)
                g.rbox((width / 2, 6.05, 0.05), (1.1, 0.9, 0.1), T, 0, "cloth", bevel=0.02)
                for k in range(5):
                    oriented(g, [(width / 2 - 0.45, 5.78 + k * 0.14, 0.1), (width / 2 + 0.45, 5.78 + k * 0.14, 0.1), (width / 2 + 0.45, 5.7 + k * 0.14, 0.15), (width / 2 - 0.45, 5.7 + k * 0.14, 0.15)], (0, 0.5, 1), "wood_dark", "cloth")
                P.door(g, 2.0, 1.1, 2.2, col="wood_ox", sur=0.12, sur_col="concrete", glass=None, double=False, panels=False)
                P.wall_lamp(g, 2.0, 3.0)
                P.steel_window(g, dark, rng, width - 2.4, 1.8, 2.2, 1.5, 0.2, lintel=False)
                bx = 4.0                                                                                 # fire buckets on their board
                bbox(g, (bx, 1.5, 0.04), (1.5, 0.3, 0.05), "white", "cloth", 0.01, "ZxXyY")
                for k in range(3):
                    lathe(g, (bx - 0.45 + k * 0.45, 1.02, 0.2), [(0.0, 0.0), (0.11, 0.0), (0.15, 0.3), (0.135, 0.3), (0.13, 0.24), (0.0, 0.24)], "red", "metal", sides=10, colors=["red", "red", "red", "dirt", "dirt"])
                    curve_tube(g, [(bx - 0.595 + k * 0.45, 1.3, 0.2), (bx - 0.45 + k * 0.45, 1.47, 0.14), (bx - 0.305 + k * 0.45, 1.3, 0.2)], 0.008, "steel_dark", "metal", sides=4)
    # roof: lapped sheets, rust, patches, a louvred ridge
    F = (ZF - ZB) / 2 + 0.45
    drop = (RG - EV) / ((ZF - ZB) / 2) * F
    for s in (-1, 1):
        P.sheet_rows(g, (-X - 0.4, RG + 0.06, zc), (X + 0.4, RG + 0.06, zc), (-X - 0.4, RG + 0.06 - drop, zc + s * F), 4, ["asbestos", "asbestos_dark"], rng, lift=0.03, patch_cols=("asbestos_dark", "asbestos_teal", "asbestos"), patches=9)
        oriented(g, [(-X - 0.4, RG, zc), (X + 0.4, RG, zc), (X + 0.4, RG - drop, zc + s * F), (-X - 0.4, RG - drop, zc + s * F)], (0, -1, 0), "wood_dark", "cloth")
        gutter(g, (-X - 0.3, RG - drop + 0.0, zc + s * (F + 0.06)), (X + 0.3, RG - drop + 0.0, zc + s * (F + 0.06)))
        for x in (-6.5, 2.0, 7.6):
            p = v3(x, RG + 0.06 - drop * 0.55, zc + s * F * 0.55)
            skylight(g, dark, rng, p, (1, 0, 0), (0, -drop, s * F), 2.2, 1.7)
        oriented(g, [(-6.6, RG + 0.62, zc + s * 0.75), (6.6, RG + 0.62, zc + s * 0.75), (6.6, RG - 0.3, zc + s * 0.75), (-6.6, RG - 0.3, zc + s * 0.75)], (0, 0, s), "wood_tar", "cloth")
        for k in range(4):
            y = RG + 0.6 - k * 0.14
            oriented(g, [(-6.5, y, zc + s * 0.76), (6.5, y, zc + s * 0.76), (6.5, y - 0.1, zc + s * 0.88), (-6.5, y - 0.1, zc + s * 0.88)], (0, 0.6, s), "wood_deck_x", "cloth")
        for x in np.arange(-6.6, 6.7, 2.2):
            beam(g, (x, RG - 0.1, zc + s * 0.84), (x, RG + 0.66, zc + s * 0.84), 0.12, 0.12, T, "cloth", up=(0, 0, 1), bevel=0)
        oriented(g, [(-6.9, RG + 1.0, zc), (6.9, RG + 1.0, zc), (6.9, RG + 0.6, zc + s * 1.15), (-6.9, RG + 0.6, zc + s * 1.15)], (0, 1, s * 0.3), "asbestos", "metal")
        oriented(g, [(-6.9, RG + 0.97, zc), (6.9, RG + 0.97, zc), (6.9, RG + 0.57, zc + s * 1.15), (-6.9, RG + 0.57, zc + s * 1.15)], (0, -1, 0), "wood_dark", "cloth")
        oriented(g, [(s * 6.6, RG - 0.2, zc - 0.75), (s * 6.6, RG - 0.2, zc + 0.75), (s * 6.6, RG + 0.62, zc + 0.75), (s * 6.6, RG + 0.95, zc), (s * 6.6, RG + 0.62, zc - 0.75)], (s, 0, 0), C, "metal")
    house("dock_shed_b", g, dark, ((0, 4.0, zc), (2 * X, 8.0, ZF - ZB)), *[((x, 2.4, 5.86), (0.28, 4.8, 0.28)) for x in (-10.6, -4.2, 4.2, 10.6)])


# ---------------------------------------------------------------------------
# fish market
# ---------------------------------------------------------------------------

def market_column(g, x, z, h, col="steel_green"):
    """Cast-iron column: a stone foot, a ringed shaft, a bell capital."""
    qbox(g, (x, 0.14, z), (0.44, 0.28, 0.44), "granite", "stone", "xXYzZ")
    k = h - 0.28
    with polygonal():
        lathe(g, (x, 0.28, z), [(0.18, 0.0), (0.18, 0.06), (0.13, 0.12), (0.105, 0.86), (0.13, 0.9), (0.13, 0.96), (0.095, 1.0), (0.08, k - 0.54), (0.11, k - 0.5), (0.085, k - 0.43),
                                (0.1, k - 0.26), (0.18, k - 0.08), (0.18, k)], col, "cloth", sides=8, crease=35)


def spandrel(g, p, d, r, col="steel_green"):
    """A pierced iron bracket in the corner under a beam: p the corner, d the way along the beam."""
    p, d = v3(p), normalize(v3(d))
    pts = [p + d * (r - r * math.cos(a)) * 1.0 - v3(0, r * (1 - math.sin(a)), 0) for a in np.linspace(0, math.pi / 2, 6)]
    n = np.cross(d, UP)
    for a, b in zip(pts, pts[1:]):
        beam(g, a, b, 0.05, 0.07, col, "cloth", up=n, bevel=0, faces="xXzZ")
    with polygonal():
        torus(g, p + (d - v3(0, 1, 0)) * r * 0.185, n, r * 0.15, 0.022, col, "cloth", seg=9, sides=3)
        torus(g, p + d * r * 0.46 - v3(0, r * 0.095, 0), n, r * 0.075, 0.02, col, "cloth", seg=6, sides=3)


def fish(g, p, d, L, rng, col=None):
    """One fish lying on its side: p its middle, d where the head points."""
    p, d = v3(p), normalize(v3(d))
    back = col or rng.choice(("steel_ship", "steel_ship", "steel_ship_dk", "bronze"))
    u = normalize(np.cross(UP, d)) * rng.choice((-1, 1))
    top = [p + d * L * a for a in (0.5, 0.36, 0.1, -0.2, -0.4)]
    w = [0.012, 0.062, 0.088, 0.05, 0.018]
    ridge = [t + v3(0, a * L * 0.9, 0) + u * a * L * 0.25 for t, a in zip(top, w)]
    for k in range(4):
        for s, c in ((1, back), (-1, "steel_white")):
            m = [u * s * 0.35 + v3(0, 1, 0), u * s * 0.35 + v3(0, 1, 0), u * s + v3(0, 0.15, 0), u * s + v3(0, 0.15, 0)]
            oriented(g, [ridge[k], ridge[k + 1], top[k + 1] + u * s * w[k + 1] * L, top[k] + u * s * w[k] * L], u * s + v3(0, 1, 0), c, "metal", normals=[normalize(x) for x in m])
    q = p - d * L * 0.4 + v3(0, 0.014 * L, 0)
    oriented(g, [q, q - d * L * 0.14 + u * L * 0.075, q - d * L * 0.07], UP, back, "metal")
    oriented(g, [q, q - d * L * 0.14 - u * L * 0.075, q - d * L * 0.07], UP, back, "metal")


def fish_table(g, rng, c, L, W, yaw=0.0, boxes=0.42):
    """A stone table of the market: a marble slab with a rim on brick pedestals, ice, fish and boxes on it."""
    g.push(rot_y(yaw), v3(c))
    n = max(2, int(round(L / 1.9)))
    for k in range(n):
        x = -L / 2 + 0.4 + (L - 0.8) * k / (n - 1)
        bbox(g, (x, 0.42, 0), (0.42, 0.84, W - 0.24), "brick_dark", "stone", 0.02, "xXzZ")
    bbox(g, (0, 0.9, 0), (L, 0.13, W), "marble", "stone", 0.03)
    for s in (-1, 1):
        bbox(g, (0, 0.985, s * (W / 2 - 0.05)), (L, 0.06, 0.1), "marble", "stone", 0.02, "ZzY")
    x = -L / 2 + 0.12
    while x < L / 2 - 0.7:
        w = rng.uniform(1.0, 1.7)
        w = min(w, L / 2 - 0.1 - x)
        if rng.random() < boxes and w > 0.75:
            S.fish_box(g, (x + 0.38, 0.965, rng.uniform(-0.06, 0.06)), rng.uniform(-0.1, 0.1), True, rng, (0.7, 0.17, min(W - 0.3, 0.5)))
            if rng.random() < 0.4:
                S.fish_box(g, (x + 0.4, 1.14, 0.02), rng.uniform(-0.25, 0.25), False, rng, (0.7, 0.17, min(W - 0.3, 0.5)))
            x += 0.86
        else:                                                                     # a bed of ice with big fish
            hw = W / 2 - 0.12
            oriented(g, [(x, 0.972, hw), (x + w - 0.1, 0.972, hw), (x + w - 0.16, 1.05, hw - 0.08), (x + 0.06, 1.05, hw - 0.08)], (0, 0.6, 1), "steel_white", "cloth")
            oriented(g, [(x, 0.972, -hw), (x + w - 0.1, 0.972, -hw), (x + w - 0.16, 1.05, -hw + 0.08), (x + 0.06, 1.05, -hw + 0.08)], (0, 0.6, -1), "steel_white", "cloth")
            oriented(g, [(x + 0.06, 1.05, hw - 0.08), (x + w - 0.16, 1.05, hw - 0.08), (x + w - 0.16, 1.05, -hw + 0.08), (x + 0.06, 1.05, -hw + 0.08)], UP, "steel_white", "cloth")
            for s, o in ((1, (0, 0)), (-1, (0, 0))):
                e = x + (0.06 if s < 0 else w - 0.16)
                oriented(g, [(e, 1.05, hw - 0.08), (e, 1.05, -hw + 0.08), (e + s * 0.06, 0.972, -hw), (e + s * 0.06, 0.972, hw)], (s, 0.5, 0), "steel_white", "cloth")
            big = rng.random() < 0.4
            step = 0.17 if big else 0.105
            for k in range(int((w - 0.3) / step)):
                fish(g, (x + 0.2 + k * step, 1.06, rng.uniform(-0.03, 0.03)), (rng.uniform(-0.12, 0.12), 0, 1), (0.72 if big else 0.46) * rng.uniform(0.85, 1.05), rng)
            x += w + rng.uniform(0.02, 0.2)
    g.pop()


def hanging_scale(g, x, y0, z):
    """A dial scale on a rod with its pan on three chains, y0: where the rod hangs."""
    rod(g, (x, y0, z), (x, 2.42, z), 0.012, "steel_dark", "metal", sides=4)
    lathe(g, (x, 2.24, z - 0.05), [(0.0, 0.0), (0.17, 0.0), (0.185, 0.02), (0.185, 0.08), (0.165, 0.1)], "bronze", "metal", sides=14, axis=(0, 0, 1))
    lathe(g, (x, 2.24, z + 0.045), [(0.165, 0.0), (0.0, 0.0)], "white", "cloth", sides=14, axis=(0, 0, 1))
    beam(g, (x, 2.24, z + 0.05), (x - 0.09, 2.34, z + 0.05), 0.012, 0.004, "black", "cloth", up=(0, 0, 1), bevel=0)
    for k in range(3):
        a = 2 * math.pi * k / 3 + 0.4
        rod(g, (x, 2.06, z), (x + math.cos(a) * 0.21, 1.5, z + math.sin(a) * 0.21), 0.006, "steel_dark", "metal", sides=3)
    lathe(g, (x, 1.42, z), [(0.0, 0.0), (0.12, 0.01), (0.2, 0.05), (0.225, 0.085), (0.2, 0.075), (0.11, 0.03), (0.0, 0.022)], "steel", "metal", sides=14)


def pendant(g, x, y0, y, z, lit=True):
    """An enamelled lamp on a rod."""
    rod(g, (x, y0, z), (x, y + 0.06, z), 0.012, "steel_dark", "metal", sides=3)
    with polygonal():
        lathe(g, (x, y, z), [(0.3, -0.16), (0.12, -0.02), (0.06, 0.04), (0.0, 0.06)], "dark_green", "metal", sides=10)
        lathe(g, (x, y, z), [(0.06, -0.01), (0.27, -0.13), (0.29, -0.155)], "white", "metal", sides=10)
        lathe(g, (x, y - 0.06, z), [(0.0, -0.1), (0.07, -0.05), (0.03, 0.02)], "glow_yellow" if lit else "grey_light", "glow" if lit else "metal", sides=6)


def stepped(levels, n=6):
    """Outline of a gable from (y, half width) levels; a level (y, w, "in") reaches the next one in a hollow curve,
    "out" in a round one. Returns the full list of (y, w)."""
    out = []
    for i, l in enumerate(levels):
        out.append((l[0], l[1]))
        if len(l) > 2:
            y0, w0, (y1, w1) = l[0], l[1], levels[i + 1][:2]
            for k in range(1, n):
                a = math.pi / 2 * k / n
                if l[2] == "in":
                    out.append((y0 + (y1 - y0) * (1 - math.cos(a)), w0 + (w1 - w0) * math.sin(a)))
                else:
                    out.append((y0 + (y1 - y0) * math.sin(a), w1 + (w0 - w1) * math.cos(a)))
    return out


def gable_wall(g, x, levels, z0, z1, col, cap, over=0.12, capw=0.1, back=True, sides=True):
    """A free-standing gable in a wall frame from half widths by height; the coping follows its outline."""
    for (ya, wa), (yb, wb) in zip(levels, levels[1:]):
        if yb - ya < 1e-4:
            continue
        for z, s in ((z1, 1), (z0, -1)) if back else ((z1, 1),):
            q = [(x - wa, ya, z), (x + wa, ya, z), (x + wb, yb, z), (x - wb, yb, z)]
            oriented(g, q[:3] if wb < 1e-4 else q, (0, 0, s), col, "stone")
        if sides:
            for s in (-1, 1):
                oriented(g, [(x + s * wa, ya, z0), (x + s * wa, ya, z1), (x + s * wb, yb, z1), (x + s * wb, yb, z0)], (s, 0.2, 0), col, "stone")
    pts = [v3(x + w, y, (z0 + z1) / 2) for y, w in levels] + [v3(x - w, y, (z0 + z1) / 2) for y, w in reversed(levels) if w > 1e-4]
    keep = [pts[0]]
    for p in pts[1:]:
        if np.linalg.norm(p - keep[-1]) > 1e-3:
            keep.append(p)
    hz = (z1 - z0) / 2 + capw
    sweep(g, keep, [(0.0, -hz), (over, -hz), (over, hz), (0.0, hz)], cap, "stone", axis=(0, 0, 1), crease=30)


@tessellation(0.09, 14)
def fish_hall():
    """The fish market: an open hall of cast iron with a louvred lantern, stone tables full of fish between the columns and
    along the middle aisle, and a brick portal with a curved gable, a clock and a fish for a weathervane."""
    rng = random.Random(1703)
    g, dark = Geo(), (Geo(), Geo())
    I, B, ST = "steel_green", "brick", "concrete_light"
    bbox(g, (0, 0.0, 0), (26.0, 0.08, 14.0), "granite", "stone", 0.02, "xXYzZ")
    for x in (-2.3, 2.3):                                                        # gutters along the aisle
        qbox(g, (x, 0.041, -0.4), (0.18, 0.004, 13.0), "concrete_dark", "stone", "Y")
    H = 4.3
    edge = [(sx * x, 6.6) for sx in (-1, 1) for x in (8.95, 12.6)] + [(x, -6.6) for x in (-12.6, -8.95, -5.3, -1.75, 1.75, 5.3, 8.95, 12.6)] + [(sx * 12.6, z) for sx in (-1, 1) for z in (-2.2, 2.2)]
    for x, z in edge:
        market_column(g, x, z, H, I)
    inner = [(sx * x, z) for sx in (-1, 1) for x in (3.0, 8.2) for z in (-2.2, 2.2)]
    for x, z in inner:
        market_column(g, x, z, 7.05, I)
    # beams and brackets
    front = [(-12.6, -8.95), (-8.95, -5.2), (5.2, 8.95), (8.95, 12.6)]
    rear = [(-12.6, -8.95), (-8.95, -5.3), (-5.3, -1.75), (-1.75, 1.75), (1.75, 5.3), (5.3, 8.95), (8.95, 12.6)]
    for z, bays in ((6.6, front), (-6.6, rear)):
        for a, b in bays:
            ibeam(g, (a, H + 0.17, z), (b, H + 0.17, z), 0.34, 0.2, 0.03, 0.02, I, UP, "cloth")
            for p, d in ((a, 1), (b, -1)):
                spandrel(g, (p + d * 0.1, H, z), (d, 0, 0), 1.35 if b - a > 3 else 1.1, I)
    for sx in (-1, 1):
        for a, b in ((-6.6, -2.2), (-2.2, 2.2), (2.2, 6.6)):
            ibeam(g, (sx * 12.6, H + 0.17, a), (sx * 12.6, H + 0.17, b), 0.34, 0.2, 0.03, 0.02, I, UP, "cloth")
            for p, d in ((a, 1), (b, -1)):
                spandrel(g, (sx * 12.6, H, p + d * 0.1), (0, 0, d), 1.5, I)
    for z in (-2.2, 2.2):
        ibeam(g, (-8.3, 7.2, z), (8.3, 7.2, z), 0.3, 0.2, 0.03, 0.02, I, UP, "cloth")
        for x in (-8.2, -3.0, 3.0, 8.2):
            ibeam(g, (x, H + 0.6, z), (x, H + 0.4, math.copysign(6.6, z)), 0.22, 0.12, 0.02, 0.015, I, UP, "cloth")
    for x in (-8.2, -3.0, 3.0, 8.2):                                             # lattice tie between the tall columns
        for y in (4.95, 5.5):
            beam(g, (x, y, -2.2), (x, y, 2.2), 0.1, 0.06, I, "cloth", up=UP, bevel=0, faces="xXzZ")
        for k in range(8):
            z0, z1 = -2.2 + k * 0.55, -2.2 + (k + 1) * 0.55
            beam(g, (x, 4.95 if k % 2 else 5.5, z0), (x, 5.5 if k % 2 else 4.95, z1), 0.05, 0.03, I, "cloth", up=UP, bevel=0, faces="xXzZ")
    # parapets with iron railings at the back and the sides
    def fence(a, b, n):
        a, b, n = v3(a), v3(b), v3(n)
        L = np.linalg.norm(b - a)
        with frame(g, a, normalize(b - a), n):
            bbox(g, (L / 2, 0.45, 0.0), (L, 0.9, 0.3), B, "stone", 0.02, "zZxX")
            bbox(g, (L / 2, 0.95, 0.0), (L, 0.12, 0.4), ST, "stone", 0.03, "zZyYxX")
            m = int(L / 0.24)
            for k in range(m + 1):
                x = 0.06 + (L - 0.12) * k / m
                beam(g, (x, 1.0, 0), (x, 2.45, 0), 0.026, 0.026, I, "cloth", up=(0, 0, 1), bevel=0, faces="xXzZ")
                oriented(g, [(x - 0.03, 2.44, 0.0), (x + 0.03, 2.44, 0.0), (x, 2.6, 0.0)], (0, 0, 1), I, "cloth")
                oriented(g, [(x - 0.03, 2.44, 0.0), (x + 0.03, 2.44, 0.0), (x, 2.6, 0.0)], (0, 0, -1), I, "cloth")
            for y in (1.14, 2.3):
                beam(g, (0, y, 0), (L, y, 0), 0.05, 0.05, I, "cloth", up=UP, bevel=0)
    for a, b in rear:
        fence((b - 0.2, 0, -6.6), (a + 0.2, 0, -6.6), (0, 0, -1))
    for sx in (-1, 1):
        for a, b in ((-6.6, -2.2), (-2.2, 2.2), (2.2, 6.6)):
            fence((sx * 12.6, 0, b - 0.2) if sx > 0 else (sx * 12.6, 0, a + 0.2), (sx * 12.6, 0, a + 0.2) if sx > 0 else (sx * 12.6, 0, b - 0.2), (sx, 0, 0))
    # eaves: scalloped boards all round
    E, F, ye = 13.55, 7.55, 4.98
    for a, b, n in (((-E, F), (-5.3, F), (0, 0, 1)), ((5.3, F), (E, F), (0, 0, 1)), ((E, -F), (-E, -F), (0, 0, -1)), ((E, F), (E, -F), (1, 0, 0)), ((-E, -F), (-E, F), (-1, 0, 0))):
        p, q = v3(a[0], 0, a[1]), v3(b[0], 0, b[1])
        L = np.linalg.norm(q - p)
        m = int(L / 0.3)
        d = (q - p) / m
        for k in range(m):
            o = p + d * (k + 0.03)
            e = p + d * (k + 0.97)
            c = (o + e) / 2
            pts = [o + v3(0, 5.02, 0), e + v3(0, 5.02, 0), e + v3(0, 4.62, 0), c + v3(0, 4.5, 0), o + v3(0, 4.62, 0)]
            oriented(g, pts, n, "wood_white", "cloth")
            oriented(g, pts, tuple(-t for t in n), "wood_white", "cloth")
        beam(g, p + v3(0, 4.78, 0) + v3(n) * 0.015, q + v3(0, 4.78, 0) + v3(n) * 0.015, 0.03, 0.05, I, "cloth", up=UP, bevel=0)
        gutter(g, p + v3(n) * 0.1 + v3(0, 5.02, 0), q + v3(n) * 0.1 + v3(0, 5.02, 0), 0.09)
    # roof: a hipped skirt, the lantern, its own roof
    X1, Z1, y1 = 8.35, 2.35, 7.32
    eave = [v3(-E, ye, F), v3(E, ye, F), v3(E, ye, -F), v3(-E, ye, -F)]
    top = [v3(-X1, y1, Z1), v3(X1, y1, Z1), v3(X1, y1, -Z1), v3(-X1, y1, -Z1)]
    for k in range(4):
        a, b, c, d = eave[k], eave[(k + 1) % 4], top[(k + 1) % 4], top[k]
        o = (a + b) / 2
        oriented(g, [a, b, c, d], (o[0], 12, o[2]), "zinc", "metal")
        oriented(g, [p - v3(0, 0.1, 0) for p in (a, b, c, d)], (-o[0] * 0.1, -5, -o[2] * 0.1), "wood_white" if k % 2 == 0 else "wood_white_x", "cloth")
        oriented(g, [a, b, b - v3(0, 0.1, 0), a - v3(0, 0.1, 0)], o * v3(1, 0, 1), "wood_dark", "cloth")
        u = normalize(b - a)
        L = np.linalg.norm(b - a)
        inset = (L - np.linalg.norm(c - d)) / 2
        n = normalize(np.cross(b - a, d - a))
        n = n if n[1] > 0 else -n
        m = int(L / 0.95)
        for j in range(1, m):                                                    # standing seams
            s = L * j / m
            t = 1.0 if inset < s < L - inset else (s / inset if s < inset else (L - s) / inset)
            p = a + u * s
            slope = (d - a) - u * np.dot(d - a, u)
            if k == 0 and abs(p[0]) < 5.2:
                f0 = 0.27
                if t <= f0:
                    continue
                p0 = p + slope * f0
            else:
                p0 = p
            beam(g, p0 + n * 0.02, p + slope * t + n * 0.02, 0.035, 0.06, "zinc", "metal", up=n, bevel=0, faces="xXzZ")
        beam(g, a + v3(0, 0.03, 0), d + v3(0, 0.03, 0), 0.16, 0.1, "zinc", "metal", up=UP, bevel=0.02)
    for o, r, n, width in P.faces(2 * X1, 2 * Z1):
        with frame([g, dark[0], dark[1]], o, r, n):
            m = max(3, int(round(width / 1.4)))
            quad(g, [(0, 7.2, -0.02), (width, 7.2, -0.02), (width, 8.12, -0.02), (0, 8.12, -0.02)], "black", "cloth")
            for k in range(m):
                x0, x1 = width * k / m + 0.06, width * (k + 1) / m - 0.06
                for j in range(5):
                    y = 7.46 + j * 0.14
                    oriented(g, [(x0, y, -0.01), (x1, y, -0.01), (x1, y - 0.12, 0.09), (x0, y - 0.12, 0.09)], (0, 0.5, 1), "wood_white_x", "cloth")
                qbox(g, (width * k / m, 7.7, 0.03), (0.12, 0.9, 0.14), I, "cloth", "ZxX")
            qbox(g, (width - 0.0, 7.7, 0.03), (0.12, 0.9, 0.14), I, "cloth", "ZxX")
    g.push(None, (0, 0, 0))
    P.hip_roof(g, 2 * X1 + 0.9, 2 * Z1 + 0.9, 8.12, 0.95, "slate", "zinc")
    oriented(g, [(-X1 - 0.45, 8.1, 2.8), (X1 + 0.45, 8.1, 2.8), (X1 + 0.45, 8.1, -2.8), (-X1 - 0.45, 8.1, -2.8)], (0, -1, 0), "wood_dark", "cloth")
    g.pop()
    # the portal
    ZP, ZI, YS, RISE, HW, TOP = 7.0, 5.7, 3.0, 1.35, 2.45, 4.9
    with frame([g, dark[0], dark[1]], (0, 0, ZP), (1, 0, 0), (0, 0, 1)):
        arch = [p for p in P.opening(0.0, 0.0, 2 * HW, YS + RISE, RISE, 10)][1:-1]
        for z, s in ((0.0, 1), (ZI - ZP, -1)):
            for sx in (-1, 1):
                x0, x1 = sx * HW, sx * 5.2
                oriented(g, [(x0, 0, z), (x1, 0, z), (x1, TOP, z), (x0, TOP, z)], (0, 0, s), B, "stone")
            for a, b in zip(arch, arch[1:]):
                oriented(g, [(a[0], a[1], z), (b[0], b[1], z), (b[0], TOP, z), (a[0], TOP, z)], (0, 0, s), B, "stone")
        sweep(g, P.opening(0.0, 0.0, 2 * HW, YS + RISE, RISE, 10), [(0.0, 0.0), (0.0, ZI - ZP)], "brick_dark", "stone", axis=(0, 0, 1), caps=False)
        for sx in (-1, 1):
            oriented(g, [(sx * 5.2, 0, 0), (sx * 5.2, 0, ZI - ZP), (sx * 5.2, TOP, ZI - ZP), (sx * 5.2, TOP, 0)], (sx, 0, 0), B, "stone")
            bbox(g, (sx * 3.83, 0.45, -0.65), (2.86, 0.9, 1.42), "granite", "stone", 0.04, "xXzZY")
            for k in range(9):                                                   # stone quoins
                w = 0.62 if k % 2 else 0.42
                y = 1.14 + k * 0.42
                e = 1.04 - w
                bbox(g, (sx * (5.26 - w / 2), y, 0.06 - e / 2), (w, 0.4, e), ST, "stone", 0.02, "ZxXyYz")
            lathe(g, (sx * 3.83, 2.55, 0.0), [(0.78, 0.0), (0.78, 0.06), (0.62, 0.09), (0.6, 0.05)], ST, "stone", sides=18, axis=(0, 0, 1))   # a round window
            lathe(g, (sx * 3.83, 2.55, 0.03), [(0.62, 0.0), (0.0, 0.0)], "window", "metal", sides=18, axis=(0, 0, 1))
            for a in (0, 1):
                qbox(g, (sx * 3.83, 2.55, 0.05), (1.24, 0.05, 0.03) if a else (0.05, 1.24, 0.03), I, "cloth", "ZxXyY")
        sweep(g, P.opening(0.0, 0.9, 2 * HW, YS + RISE - 0.9, RISE, 10), [(0.42, 0.0), (0.42, 0.09), (0.0, 0.09), (0.0, 0.0)], ST, "stone", axis=(0, 0, 1), caps=True, crease=30)
        bbox(g, (0, YS + RISE + 0.2, 0.1), (0.42, 0.66, 0.26), ST, "stone", 0.03, "ZxXyY")
        band(g, -5.3, 5.3, TOP, 0.18, 0.34)
        lv = stepped([(TOP + 0.05, 5.2), (7.35, 5.2), (7.35, 4.75), (7.7, 4.75), (7.7, 4.4, "in"), (9.25, 2.45), (9.6, 2.45), (9.6, 1.8), (10.95, 1.8), (10.95, 1.62, "out"), (11.75, 0.0)])
        gable_wall(g, 0.0, lv, -0.5, 0.0, B, ST)
        for sx, t in ((-1, "FISH"), (1, "MARKET")):
            bbox(g, (sx * 3.2, 6.28, 0.04), (3.7, 1.06, 0.1), "black", "cloth", 0.015, "ZxXyY")
            for y in (5.82, 6.74):
                qbox(g, (sx * 3.2, y, 0.095), (3.52, 0.03, 0.008), "gold", "metal", "Z")
            lettering(g, t, sx * 3.2, 6.28, 0.09, 3.3, 0.66, "cream", "cloth", raised=0.035)
        P.tower_clock(g, (0.0, 10.35), 0.72)
        for sx in (-1, 1):                                                       # balls on the shoulders
            lathe(g, (sx * 4.98, 7.47, -0.25), [(0.2, 0.0), (0.2, 0.1), (0.08, 0.2), (0.12, 0.26), (0.24, 0.42), (0.24, 0.52), (0.12, 0.7), (0.0, 0.74)], ST, "stone", sides=12)
            lathe(g, (sx * 2.15, 9.72, -0.25), [(0.16, 0.0), (0.16, 0.08), (0.06, 0.16), (0.1, 0.2), (0.19, 0.34), (0.19, 0.42), (0.1, 0.56), (0.0, 0.6)], ST, "stone", sides=12)
        rod(g, (0, 11.8, -0.25), (0, 13.0, -0.25), 0.035, "steel_dark", "metal", sides=6, caps=True)      # the fish on top turns with the wind
        for k, (a, b) in enumerate((((-0.32, 0), (0.32, 0)), ((0, -0.32), (0, 0.32)))):
            beam(g, (a[0], 12.35, -0.25 + a[1]), (b[0], 12.35, -0.25 + b[1]), 0.03, 0.03, "steel_dark", "metal", up=UP, bevel=0)
        g.push(rot_y(0.5), v3(0, 13.05, -0.25))
        body = [(-0.6, 0.0), (-0.42, 0.13), (-0.1, 0.2), (0.2, 0.17), (0.42, 0.06), (0.62, 0.2), (0.58, 0.0), (0.62, -0.2), (0.42, -0.06), (0.2, -0.13), (-0.1, -0.15), (-0.42, -0.1)]
        for s in (-1, 1):
            for i0, i1, i2, i3 in ((0, 1, 11, 11), (1, 2, 10, 11), (2, 3, 9, 10), (3, 4, 8, 9), (4, 5, 6, 6), (6, 7, 8, 4)):
                oriented(g, [(body[i][0], body[i][1], s * 0.02) for i in dict.fromkeys((i0, i1, i2, i3))], (0, 0, s), "gold", "metal")
        g.pop()
    # the roof behind the gable
    k = (y1 - ye) / (F - Z1)
    zr = F - (7.1 - ye) / k
    yv = ye + (F - 6.5) * k
    for sx in (-1, 1):
        oriented(g, [(0, 7.1, 6.5), (0, 7.1, zr), (sx * 4.3, yv, 6.5)], (sx, 3, 0), "zinc", "metal")
    # tables, scales, lamps, goods
    for sx in (-1, 1):
        fish_table(g, rng, (sx * 7.07, 0, 6.25), 3.3, 1.0, 0.0)
        fish_table(g, rng, (sx * 10.8, 0, 6.25), 3.2, 1.0, 0.0)
        for z in (2.6, -2.0):
            fish_table(g, rng, (sx * 3.1, 0, z), 4.0, 1.05, math.pi / 2)
        hanging_scale(g, sx * 3.05, 4.95, 0.35)
        hanging_scale(g, sx * 8.95, 4.3, 6.1)
        for x, z in ((3.0, 4.4), (3.0, -4.0), (8.95, 3.0), (8.95, -3.6)):
            pendant(g, sx * x, 4.9, 3.1, z, (x, z) in ((3.0, 4.4), (8.95, -3.6)))
        for k in range(5):
            x, z = sx * (6.0 + 1.15 * k), rng.uniform(-5.6, -4.6)
            for j in range(rng.randint(1, 4)):
                S.fish_box(g, (x + rng.uniform(-0.04, 0.04), 0.05 + j * 0.2, z), rng.uniform(-0.12, 0.12), False, rng)
        lathe(g, (sx * 11.6, 0.04, 3.4), [(0.0, 0.0), (0.27, 0.0), (0.34, 0.42), (0.27, 0.86), (0.25, 0.84), (0.3, 0.42), (0.0, 0.7)], "wood_dark", "cloth", sides=14)
        for y in (0.16, 0.42, 0.7):
            torus(g, (sx * 11.6, 0.04 + y, 3.4), UP, 0.3 + 0.05 * (1 - abs(y - 0.42) / 0.42), 0.015, "iron", seg=14, sides=3)
    S.crate_box(g, (-7.4, 0.04, 1.0), (1.1, 0.8, 0.8), "wood", 0.2, rng)
    S.crate_box(g, (7.9, 0.04, 0.4), (0.9, 0.7, 0.8), "wood_dark", -0.3, rng)
    house("fish_hall", g, dark, ((-7.75, 2.4, 0), (10.5, 4.8, 14.0)), ((7.75, 2.4, 0), (10.5, 4.8, 14.0)), ((0, 1.3, -6.6), (5.0, 2.6, 0.4)), ((0, 7.0, 0), (26.0, 4.0, 14.0)))


# ---------------------------------------------------------------------------
# Customs House
# ---------------------------------------------------------------------------

def stone_window(g, dark, rng, x, yb, w, h, lit, sash="white", hood=None, arch=0.0, col="concrete_light"):
    """A tall sash window set back into a plastered wall: moulded surround, sill, glazing bars; hood: None, "flat" or
    "gable" (a small pediment on consoles)."""
    tgt, pc, mat = P.pane_target(g, dark, rng, lit)
    out = P.opening(x, yb, w, h, arch, 6)
    tgt.poly([v3(p[0], p[1], 0.014) for p in out], pc, 0, mat)
    top = yb + h - arch
    for k in (0, 1) if w > 0.9 else (0,):
        xx = x + (k * 2 - 1) * w * 0.25 if w > 0.9 else x
        qbox(g, (xx, (yb + top) / 2, 0.026), (0.03, top - yb, 0.022), sash, "cloth", "ZxX")
    qbox(g, (x, (yb + top) / 2, 0.034), (0.075, top - yb, 0.04), sash, "cloth", "ZxX")
    n = max(2, int(round((top - yb) / 0.62)))
    for k in range(1, n):
        t = 0.09 if k == n - 1 and n > 2 else 0.03
        qbox(g, (x, yb + (top - yb) * k / n, 0.03), (w, t, 0.024 + t * 0.2), sash, "cloth", "ZyY")
    if arch:
        qbox(g, (x, top, 0.034), (w, 0.08, 0.04), sash, "cloth", "ZyY")
    sweep(g, list(reversed(out)), [(0.065, 0.0), (0.065, 0.04), (0.0, 0.04)], sash, "cloth", axis=(0, 0, 1), closed=True, crease=50)
    sweep(g, out, [(0.2, 0.0), (0.2, 0.06), (0.14, 0.1), (0.03, 0.08), (0.0, 0.0)], col, "stone", axis=(0, 0, 1), closed=False, caps=False, crease=30)
    s = w / 2 + 0.28
    sweep(g, [v3(x - s, yb, 0), v3(x + s, yb, 0)], P.prof_sill(0.2, 0.14), col, "stone", axis=(0, 1, 0))
    if hood:
        y = yb + h + 0.24
        qbox(g, (x, y - 0.03, 0.05), (w + 0.4, 0.14, 0.1), col, "stone", "ZxX")
        sweep(g, [v3(x - s, y, 0), v3(x + s, y, 0)], [(0.0, 0.0), (0.12, 0.03), (0.2, 0.08), (0.2, 0.14), (0.0, 0.2)], col, "stone", axis=(0, 1, 0), crease=30)
        for q in (-1, 1):
            bbox(g, (x + q * (w / 2 + 0.12), y - 0.2, 0.07), (0.13, 0.4, 0.14), col, "stone", 0.02, "ZxXy")
        if hood == "gable":
            for q in (-1, 1):
                beam(g, (x + q * (s + 0.02), y + 0.2, 0.1), (x, y + 0.2 + s * 0.42, 0.1), 0.2, 0.1, col, "stone", up=UP, bevel=0, faces="xXzZ")
            oriented(g, [(x - s, y + 0.18, 0.04), (x + s, y + 0.18, 0.04), (x, y + 0.18 + s * 0.42, 0.04)], (0, 0, 1), col, "stone")


def quoins(g, x, side, y0, y1, d, col="concrete_light", h=0.44):
    """Corner stones up an edge of a wall frame, side: +1 when the wall ends to the right; d: how far round the corner."""
    n = int(round((y1 - y0) / h))
    h = (y1 - y0) / n
    for k in range(n):
        w = 0.66 if k % 2 else 0.44
        qbox(g, (x - side * (w / 2 - 0.06), y0 + (k + 0.5) * h, 0.03), (w, h - 0.035, 0.06), col, "stone", "ZxXyY")


@tessellation(0.09, 18)
def customs_house():
    """The Customs House: a plastered palace on a rusticated ground floor, hooded windows, a porch between two columns, and a
    clock tower with a copper dome and a time ball that ships in the roads set their clocks by."""
    rng = random.Random(1704)
    g, dark = Geo(), (Geo(), Geo())
    W, ZF, ZB, ZP, RX = 13.0, 6.4, -7.0, 7.0, 3.3
    WALL, ST, YC, Y1, Y2 = "stucco_cream", "concrete_light", 11.9, 4.75, 8.75
    walls = [((-W, 0, ZF), (1, 0, 0), (0, 0, 1), 2 * W), ((W, 0, ZB), (-1, 0, 0), (0, 0, -1), 2 * W), ((W, 0, ZF), (0, 0, -1), (1, 0, 0), ZF - ZB), ((-W, 0, ZB), (0, 0, 1), (-1, 0, 0), ZF - ZB)]
    for fi, (o, r, n, width) in enumerate(walls):
        with frame([g, dark[0], dark[1]], o, r, n):
            spans = [(0.0, W - RX), (W + RX, 2 * W)] if fi == 0 else [(0.0, width)]
            for a, b in spans:
                bbox(g, ((a + b) / 2, 0.45, 0.1), (b - a + (0.2 if fi else 0.1), 0.9, 0.2), "granite", "stone", 0.03, "ZYxX")
                quad(g, [(a, 0.9, 0.06), (b, 0.9, 0.06), (b, Y1, 0.06), (a, Y1, 0.06)], "ashlar", "stone")
                quad(g, [(a, Y1, 0.0), (b, Y1, 0.0), (b, YC, 0.0), (a, YC, 0.0)], WALL, "stone")
                sweep(g, [v3(a, Y1 - 0.12, 0), v3(b, Y1 - 0.12, 0)], [(0.06, 0.0), (0.16, 0.05), (0.2, 0.12), (0.2, 0.24), (0.1, 0.3), (0.0, 0.36)], ST, "stone", axis=(0, 1, 0), crease=30)
                sweep(g, [v3(a, Y2 + 0.05, 0), v3(b, Y2 + 0.05, 0)], P.prof_band(0.1, 0.22), ST, "stone", axis=(0, 1, 0))
            n_ = 8 if fi == 1 else 4 if fi > 1 else 6
            if fi == 0:
                xs = [1.75, 4.85, 7.95, 2 * W - 7.95, 2 * W - 4.85, 2 * W - 1.75]
            else:
                xs = [width * (k + 0.5) / n_ for k in range(n_)]
            for k, x in enumerate(xs):
                if fi == 1 and k in (3, 4):
                    if k == 3:
                        P.door(g, width / 2, 1.8, 2.7, col="wood_dark", sur=0.2, sur_col=ST, glass=None)
                        P.wall_lamp(g, width / 2, 3.6)
                else:
                    stone_window(g, dark, rng, x, 1.35, 1.3, 2.55, 0.35, arch=0.4)
                    bbox(g, (x, 4.02, 0.1), (0.26, 0.46, 0.2), ST, "stone", 0.02, "ZxXyY")
                    if fi == 0 or fi > 1:                                                 # iron bars before the strong rooms
                        for q in range(5):
                            beam(g, (x - 0.5 + q * 0.25, 1.4, 0.12), (x - 0.5 + q * 0.25, 3.72, 0.12), 0.025, 0.025, "iron", "metal", up=(0, 0, 1), bevel=0, faces="xXzZ")
                        for y in (1.75, 2.65, 3.45):
                            qbox(g, (x, y, 0.12), (1.24, 0.05, 0.02), "iron", "metal", "ZyY")
                stone_window(g, dark, rng, x, 5.45, 1.25, 2.3, 0.3, hood="gable" if (k % 2 == (0 if x < W or fi else 1)) and fi != 1 else "flat")
                stone_window(g, dark, rng, x, 9.4, 1.15, 1.65, 0.2)
            for x, s in ((0.0, -1), (width, 1)):
                quoins(g, x, s, Y1 + 0.3, YC, 0.6)
            if fi == 0:
                P.drainpipe(g, 0.72, 0.13, 0.2, YC)
                P.drainpipe(g, width - 0.72, 0.13, 0.2, YC)
            elif fi == 1:
                for x in (W * 0.75, W * 1.25):
                    P.drainpipe(g, x, 0.13, 0.2, YC)
    # the middle bay with the porch
    with frame([g, dark[0], dark[1]], (0, 0, ZP), (1, 0, 0), (0, 0, 1)):
        hw, ys, rise = 1.35, 2.75, 1.35
        arch = P.opening(0.0, 0.0, 2 * hw, ys + rise, rise, 12)[1:-1]
        for s in (-1, 1):
            oriented(g, [(s * hw, 0, 0.0), (s * RX, 0, 0.0), (s * RX, Y1, 0.0), (s * hw, Y1, 0.0)], (0, 0, 1), "ashlar", "stone")
            oriented(g, [(s * RX, 0, 0.0), (s * RX, 0, ZF - ZP), (s * RX, Y1, ZF - ZP), (s * RX, Y1, 0.0)], (s, 0, 0), "ashlar", "stone")
            oriented(g, [(s * RX, Y1, 0.0), (s * RX, Y1, ZF - ZP), (s * RX, YC, ZF - ZP), (s * RX, YC, 0.0)], (s, 0, 0), WALL, "stone")
            bbox(g, (s * (RX + hw + 0.05) / 2, 0.45, -0.25), (RX - hw + 0.1, 0.9, 0.7), "granite", "stone", 0.03, "ZYxX")
            # Tuscan half columns either side of the arch
            x = s * 2.32
            bbox(g, (x, 1.06, 0.16), (0.7, 0.34, 0.5), ST, "stone", 0.03, "ZxXY")
            lathe(g, (x, 1.23, 0.14), [(0.31, 0.0), (0.33, 0.06), (0.3, 0.12), (0.25, 0.17), (0.255, 1.0), (0.215, 2.75), (0.25, 2.79), (0.22, 2.84), (0.3, 2.94), (0.3, 2.99)], ST, "stone", sides=16, crease=35)
            bbox(g, (x, 4.29, 0.17), (0.68, 0.14, 0.52), ST, "stone", 0.02, "ZxXyY")
            quoins(g, s * RX, s, Y1 + 0.3, YC, 0.6)
        for a, b in zip(arch, arch[1:]):
            oriented(g, [(a[0], a[1], 0), (b[0], b[1], 0), (b[0], Y1, 0), (a[0], Y1, 0)], (0, 0, 1), "ashlar", "stone")
        sweep(g, P.opening(0.0, 0.0, 2 * hw, ys + rise, rise, 12), [(0.0, 0.0), (0.0, -1.25)], "ashlar", "stone", axis=(0, 0, 1), caps=False)
        sweep(g, P.opening(0.0, 0.95, 2 * hw, ys + rise - 0.95, rise, 12), [(0.3, 0.0), (0.3, 0.07), (0.24, 0.1), (0.04, 0.08), (0.0, 0.0)], ST, "stone", axis=(0, 0, 1), crease=30)
        bbox(g, (0, 4.25, 0.1), (0.36, 0.5, 0.24), ST, "stone", 0.03, "ZxXyY")
        sweep(g, [v3(-RX - 0.0, Y1 - 0.42, 0), v3(RX + 0.0, Y1 - 0.42, 0)], [(0.0, 0.0), (0.44, 0.0), (0.44, 0.24), (0.5, 0.28), (0.62, 0.4), (0.62, 0.5), (0.0, 0.62)], ST, "stone", axis=(0, 1, 0), crease=30)
        quad(g, [(-RX, Y1, 0), (RX, Y1, 0), (RX, YC, 0), (-RX, YC, 0)], WALL, "stone")
        for k in range(3):                                                                 # steps up into the porch
            sbox(g, (0, 0.085 + k * 0.17, -0.2 - k * 0.3 - (0.65 - k * 0.15)), (2 * hw, 0.17, 1.3 - k * 0.3), "granite", "stone", "ZY")
        with frame(g, (0, 0.51, -1.25), (1, 0, 0), (0, 0, 1)):
            quad(g, [(-hw, -0.51, 0), (hw, -0.51, 0), (hw, 3.7, 0), (-hw, 3.7, 0)], "ashlar", "stone")
            P.door(g, 0.0, 1.75, 2.35, col="wood_teal", sur=0.16, sur_col=ST, glass="window", transom_h=0.62)
        for s in (-1, 1):                                                                  # lanterns, notice boards
            curve_tube(g, [(s * 1.72, 3.45, 0.02), (s * 1.72, 3.62, 0.2), (s * 1.72, 3.5, 0.42)], 0.025, "iron", "metal", sides=5)
            with polygonal():
                lathe(g, (s * 1.72, 3.02, 0.42), [(0.0, 0.0), (0.09, 0.02), (0.09, 0.05), (0.0, 0.05)], "iron", "metal", sides=6)
                lathe(g, (s * 1.72, 3.07, 0.42), [(0.08, 0.0), (0.13, 0.3)], "glow_yellow", "glow", sides=6)
                lathe(g, (s * 1.72, 3.37, 0.42), [(0.16, 0.0), (0.05, 0.12), (0.0, 0.16)], "iron", "metal", sides=6)
    # entablature: a plain frieze, brackets, cornice, attic
    path = [(-W, ZF), (-RX, ZF), (-RX, ZP), (RX, ZP), (RX, ZF), (W, ZF), (W, ZB), (-W, ZB)]
    pts = [v3(x, YC, z) for x, z in path]
    for a, b in zip(pts, pts[1:] + pts[:1]):
        t = normalize(b - a)
        oriented(g, [a, b, b + v3(0, 0.7, 0), a + v3(0, 0.7, 0)], np.cross(t, UP), ST, "stone")
    sweep(g, pts, [(0.0, 0.0), (0.09, 0.02), (0.09, 0.08), (0.0, 0.12)], ST, "stone", closed=True)
    sweep(g, [p + v3(0, 0.62, 0) for p in pts], P.prof_cornice(0.62, 0.55), ST, "stone", closed=True)
    for a, b in zip(pts, pts[1:] + pts[:1]):
        L = np.linalg.norm(b - a)
        if L < 1.0:
            continue
        t = (b - a) / L
        n = np.cross(t, UP)
        m = int(L / 0.62)
        for k in range(m + 1):
            c = a + t * (0.2 + (L - 0.4) * k / m) + n * 0.2 + v3(0, 0.73, 0)
            qbox(g, c, (0.2, 0.16, 0.36), ST, "stone", "zZxXy", rot=np.column_stack([t, v3(0, 1, 0), np.cross(t, v3(0, 1, 0))]))
    with frame(g, (0, 0, ZP), (1, 0, 0), (0, 0, 1)):
        bbox(g, (0, YC + 0.33, 0.06), (6.3, 0.62, 0.1), "black", "cloth", 0.015, "ZxXyY")
        lettering(g, "CUSTOMS HOUSE", 0.0, YC + 0.33, 0.11, 5.9, 0.46, "cream", "cloth", raised=0.03)
    YR = YC + 1.14
    # roof with dormers and chimneys
    g.push(None, (0, 0, (ZF + ZB) / 2))
    D = ZF - ZB + 0.7
    P.hip_roof(g, 2 * W + 0.7, D, YR, 2.95, "slate", "zinc")
    g.pop()
    slope = lambda y: 0.35 - (y - YR) / 2.95 * D / 2
    with frame([g, dark[0], dark[1]], (0, 0, ZF), (1, 0, 0), (0, 0, 1)):
        for x in (-9.4, -5.6, 5.6, 9.4):
            P.dormer(g, dark, rng, x, -0.7, YR + 0.42, YR + 1.62, slope, 0.8, 1.0, "zinc", "slate", "white", 0.25, gable=True)
    with frame([g, dark[0], dark[1]], (0, 0, ZB), (-1, 0, 0), (0, 0, -1)):
        for x in (-7.5, -2.5, 2.5, 7.5):
            P.dormer(g, dark, rng, x, -0.7, YR + 0.42, YR + 1.62, slope, 0.8, 1.0, "zinc", "slate", "white", 0.2, gable=True)
    for x, z in ((-7.4, -0.3), (7.4, -0.3), (-10.2, -2.6), (10.2, -2.6)):
        P.chimney(g, x, YR + 1.4, z, 1.2, 0.6, 2.3, "brick_dark", 3)
    # the clock tower
    T, zc = 2.75, ZP - 0.15 - 2.75
    yt0, yt1 = YR - 0.1, 19.0
    tw = [((-T, 0, zc + T), (1, 0, 0), (0, 0, 1)), ((T, 0, zc - T), (-1, 0, 0), (0, 0, -1)), ((T, 0, zc + T), (0, 0, -1), (1, 0, 0)), ((-T, 0, zc - T), (0, 0, 1), (-1, 0, 0))]
    bbox(g, (0, yt0 + 0.4, zc), (2 * T + 0.4, 0.8, 2 * T + 0.4), ST, "stone", 0.05, "xXzZY")
    for fi, (o, r, n) in enumerate(tw):
        with frame([g, dark[0], dark[1]], o, r, n):
            quad(g, [(0, yt0, 0), (2 * T, yt0, 0), (2 * T, yt1, 0), (0, yt1, 0)], WALL, "stone")
            for s in (-1, 1):
                x = T + s * (T - 0.42)
                bbox(g, (x, (yt0 + 0.8 + yt1) / 2, 0.05), (0.6, yt1 - yt0 - 0.8, 0.16), ST, "stone", 0.025, "ZxX")
                bbox(g, (x, yt1 - 0.2, 0.08), (0.74, 0.18, 0.24), ST, "stone", 0.02, "ZxXyY")
                bbox(g, (x, yt0 + 0.92, 0.08), (0.74, 0.24, 0.24), ST, "stone", 0.02, "ZxXyY")
            P.tower_clock(g, (T, 17.1), 1.2)
            lathe(g, (T, 17.1, 0.0), [(1.62, 0.0), (1.62, 0.07), (1.5, 0.12), (1.38, 0.08), (1.36, 0.0)], ST, "stone", sides=24, axis=(0, 0, 1))
            if fi != 1:                                                                    # louvred sound holes under the clock
                y = yt0 + 1.0
                sweep(g, P.opening(T, y, 1.3, 1.5, 0.4, 6), [(0.16, 0.0), (0.16, 0.08), (0.0, 0.08), (0.0, 0.0)], ST, "stone", axis=(0, 0, 1), closed=True, crease=30)
                g.poly(P.opening(T, y, 1.3, 1.5, 0.4, 6, z=0.008), "black", 0, "cloth")
                for k in range(8):
                    yy = y + 0.16 + k * 0.16
                    w = 0.63 if yy < y + 1.1 else 0.63 * math.sqrt(max(0.0, 1 - ((yy - y - 1.1) / 0.45) ** 2))
                    if w > 0.1:
                        oriented(g, [(T - w, yy, 0.012), (T + w, yy, 0.012), (T + w, yy - 0.13, 0.085), (T - w, yy - 0.13, 0.085)], (0, 0.5, 1), "wood_white_x", "cloth")
    ring = [v3(-T, yt1, zc + T), v3(T, yt1, zc + T), v3(T, yt1, zc - T), v3(-T, yt1, zc - T)]
    sweep(g, ring, P.prof_cornice(0.5, 0.7), ST, "stone", closed=True)
    oriented(g, [p + v3(0, 0.7, 0) for p in ring], UP, "zinc", "metal")
    yb = yt1 + 0.7
    for (o, r, n) in tw:                                                                   # balustrade round the platform
        with frame(g, o, r, n):
            bbox(g, (T, yb + 0.08, 0.05), (2 * T - 0.4, 0.16, 0.26), ST, "stone", 0.02, "ZzY")
            bbox(g, (T, yb + 0.82, 0.05), (2 * T - 0.4, 0.14, 0.3), ST, "stone", 0.03, "ZzYy")
            with polygonal():
                for k in range(11):
                    x = 0.55 + (2 * T - 1.1) * k / 10
                    lathe(g, (x, yb + 0.16, 0.05), [(0.06, 0.0), (0.1, 0.16), (0.05, 0.4), (0.075, 0.6)], ST, "stone", sides=6)
    for x in (-1, 1):
        for z in (-1, 1):
            p = v3(x * (T - 0.02), yb, zc + z * (T - 0.02))
            bbox(g, p + v3(0, 0.48, 0), (0.46, 0.96, 0.46), ST, "stone", 0.03, "xXzZY")
            lathe(g, p + v3(0, 0.96, 0), [(0.2, 0.0), (0.2, 0.08), (0.07, 0.16), (0.12, 0.24), (0.21, 0.42), (0.2, 0.52), (0.1, 0.7), (0.03, 0.82), (0.0, 0.86)], ST, "stone", sides=12)
    # open lantern of eight columns, copper dome, mast and ball
    with polygonal():
        lathe(g, (0, yb, zc), [(1.95, 0.0), (1.95, 0.6), (1.8, 0.68), (0.0, 0.68)], ST, "stone", sides=8, crease=30)
        lathe(g, (0, yb + 0.68, zc), [(0.95, 0.0), (0.95, 2.0)], "wood_teal", "cloth", sides=8, crease=20)
        lathe(g, (0, yb + 2.62, zc), [(1.42, 0.0), (1.75, 0.0), (1.75, 0.22), (1.98, 0.34), (1.98, 0.44), (1.72, 0.5)], ST, "stone", sides=8, crease=30)
        lathe(g, (0, yb + 2.62, zc), [(0.0, 0.0), (1.42, 0.0)], "wood_dark", "cloth", sides=8, crease=30)
    for k in range(8):
        a = math.pi / 8 + k * math.pi / 4 + math.pi / 8
        c = v3(math.cos(a) * 1.56, yb + 0.68, zc + math.sin(a) * 1.56)
        with polygonal():
            lathe(g, c, [(0.19, 0.0), (0.19, 0.07), (0.14, 0.13), (0.12, 1.72), (0.19, 1.86), (0.19, 1.94)], ST, "stone", sides=10, crease=35)
    lathe(g, (0, yb + 3.1, zc), [(1.86, 0.0), (1.8, 0.1), (1.72, 0.5), (1.5, 0.95), (1.15, 1.3), (0.7, 1.52), (0.42, 1.6), (0.42, 1.86), (0.5, 1.92), (0.3, 2.05), (0.12, 2.12)], "verdigris", "metal", sides=24, crease=35)
    for k in range(12):                                                                    # ribs of the dome
        a = 2 * math.pi * k / 12
        pr = [(1.83, 0.1), (1.75, 0.5), (1.53, 0.95), (1.17, 1.32), (0.7, 1.55), (0.45, 1.62)]
        q = [v3(math.cos(a) * r, yb + 3.1 + y, zc + math.sin(a) * r) for r, y in pr]
        for p0, p1 in zip(q, q[1:]):
            beam(g, p0, p1, 0.07, 0.05, "verdigris", "metal", up=v3(math.cos(a), 0.4, math.sin(a)), bevel=0, faces="xXzZ")
    ym = yb + 5.1
    rod(g, (0, ym, zc), (0, 28.0, zc), 0.055, "steel_dark", "metal", sides=8, caps=True, r1=0.03)
    for y in (ym + 0.3, 27.35):
        torus(g, (0, y, zc), UP, 0.09, 0.03, "gold", seg=10, sides=4)
    for a in (0, 1):
        d = v3(1, 0, 0) if a else v3(0, 0, 1)
        beam(g, v3(0, 27.45, zc) - d * 0.55, v3(0, 27.45, zc) + d * 0.55, 0.035, 0.035, "steel_dark", "metal", up=UP, bevel=0)
    lathe(g, (0, 25.62, zc), [(0.0, -0.52)] + [(0.52 * math.sin(t), -0.52 * math.cos(t)) for t in np.linspace(0.25, math.pi - 0.25, 9)] + [(0.0, 0.52)], "steel_red", "cloth", sides=18, crease=60)
    torus(g, (0, 25.62, zc), UP, 0.525, 0.02, "gold", seg=20, sides=3)
    house("customs_house", g, dark, ((0, 8.0, 0), (26.0, 16.0, 14.0)), ((0, 22.0, zc), (2 * T, 12.0, 2 * T)))


# ---------------------------------------------------------------------------
# granary
# ---------------------------------------------------------------------------

def hatch_window(g, dark, rng, x, y, w, h, state, sh="wood_dark", sur="brick_dark"):
    """A small granary window under a flat arch; state: "shut", "bars", "open" (shutters folded back) or "half"."""
    out = P.opening(x, y, w, h, 0.14, 3)
    if state == "shut":
        g.poly([v3(p[0], p[1], 0.03) for p in out], sh, 0, "cloth")
        qbox(g, (x, y + h * 0.48, 0.032), (0.025, h * 0.96, 0.004), "black", "cloth", "Z")
        for k in (0.22, 0.74):
            qbox(g, (x, y + h * k, 0.045), (w - 0.06, 0.07, 0.03), "iron", "metal", "ZyY")
    else:
        if state == "bars":
            tgt, col, mat = P.pane_target(g, dark, rng, 0.12)
        else:
            tgt, col, mat = g, "black", "cloth"
        tgt.poly([v3(p[0], p[1], 0.012) for p in out], col, 0, mat)
        for k in range(3 if state == "bars" else 0):
            qbox(g, (x - w * 0.25 + k * w * 0.25, y + h * 0.48, 0.03), (0.03, h * 0.96, 0.02), "iron", "metal", "ZxX")
        if state == "bars":
            qbox(g, (x, y + h * 0.5, 0.034), (w, 0.04, 0.02), "iron", "metal", "ZyY")
        for s in (-1, 1) if state == "open" else ((1,) if state == "half" else ()):
            bbox(g, (x + s * (w * 0.77 + 0.1), y + h * 0.47, 0.11), (w / 2, h * 0.92, 0.035), sh, "cloth", 0.008, "ZxXyY")
            for k in (0.22, 0.74):
                qbox(g, (x + s * (w * 0.77 + 0.1), y + h * k, 0.135), (w / 2 - 0.04, 0.06, 0.016), "iron", "metal", "ZyY")
        if state == "half":
            qbox(g, (x - w / 4, y + h * 0.46, 0.04), (w / 2 - 0.01, h * 0.92, 0.03), sh, "cloth", "ZxX")
    sweep(g, out, [(0.13, 0.0), (0.13, 0.05), (0.0, 0.05), (0.0, 0.0)], sur, "stone", axis=(0, 0, 1), closed=False, caps=False, crease=30)
    qbox(g, (x, y - 0.05, 0.06), (w + 0.34, 0.1, 0.12), "concrete_light", "stone", "ZxXyY")


def wall_anchor(g, x, y, z=0.0, s=0.42, kind="x"):
    """Iron tie plate on the brickwork."""
    if kind == "x":
        for a in (-1, 1):
            beam(g, (x - s * 0.7, y - a * s, z + 0.03), (x + s * 0.7, y + a * s, z + 0.03), 0.06, 0.11, "iron", "metal", up=(1, 0, 0), bevel=0, faces="xXzZyY")
    else:
        beam(g, (x, y - s * 1.1, z + 0.03), (x, y + s * 1.1, z + 0.03), 0.09, 0.06, "iron", "metal", up=(0, 0, 1), bevel=0)
    with polygonal():
        lathe(g, (x, y, z + 0.05), [(0.09, 0.0), (0.07, 0.05), (0.0, 0.06)], "iron", "metal", sides=6, axis=(0, 0, 1))


@tessellation(0.12, 14)
def granary():
    """Kaldor Granary: seven floors of brick with rows of shuttered hatches, stepped gables, a steep tiled roof with louvred
    dormers and a hoist tower whose cat-head serves a door on every floor; a grain spout and gates at the bottom."""
    rng = random.Random(1705)
    g, dark = Geo(), (Geo(), Geo())
    W, D, EV, RG = 15.0, 8.0, 18.9, 26.4
    B, T_, ST = "brick", "brick_dark", "concrete_light"
    FY = [4.45 + 2.85 * k for k in range(5)]                                     # window sills of the upper floors
    hx, hw = 7.5, 2.25                                                             # the hoist tower's bay, centre and half width
    def state():
        return rng.choice(("shut", "shut", "shut", "bars", "bars", "bars", "open", "half", "black"))
    for fi, (o, r, n, width) in enumerate(P.faces(2 * W, 2 * D)):
        with frame([g, dark[0], dark[1]], o, r, n):
            quad(g, [(0, 0, -0.2), (width, 0, -0.2), (width, EV, -0.2), (0, EV, -0.2)], B, "stone")
            bbox(g, (width / 2, 0.6, 0.0), (width + 0.1, 1.2, 0.3), "granite", "stone", 0.03, "ZYxX")
            nb = 6 if fi < 2 else 3
            bw = width / nb
            for k in range(nb + 1):                                              # brick piers, joined by arches under the eaves
                x = min(max(k * bw, 0.4), width - 0.4)
                qbox(g, (x, (1.2 + EV) / 2, -0.1), (0.8, EV - 1.2, 0.2), B, "stone", "ZxX")
            for k in range(nb):
                a = (k * bw if k else 0.4) + 0.4
                b = ((k + 1) * bw if k < nb - 1 else width - 0.4) - 0.4
                arc = P.opening((a + b) / 2, EV - 2.2, b - a, 1.6, 0.75, 6)[1:-1]
                for p, q in zip(arc, arc[1:]):
                    oriented(g, [(p[0], p[1], 0), (q[0], q[1], 0), (q[0], EV, 0), (p[0], EV, 0)], (0, 0, 1), B, "stone")
                    oriented(g, [(p[0], p[1], 0), (q[0], q[1], 0), (q[0], q[1], -0.2), (p[0], p[1], -0.2)], (0, -1, 0), T_, "stone")
            for y in (3.85, 9.6, 15.3):
                sweep(g, [v3(0, y, 0), v3(width, y, 0)], P.prof_band(0.1, 0.24), ST if y < 5 else T_, "stone", axis=(0, 1, 0))
            for k in range(1, nb):                                               # ties at the floors
                for j, y in enumerate(FY[1:]):
                    if fi == 0 and k == 3 and y < 13:
                        continue
                    wall_anchor(g, k * bw, y - 0.62, 0.0, 0.4, "x" if j % 2 else "i")
            for k in range(nb):
                c = (k + 0.5) * bw
                if fi == 0 and k == 1:
                    continue
                for j, y in enumerate(FY):
                    if fi == 0 and j == 3 and k > 1:                              # here stands the name
                        continue
                    for s in (-1, 1):
                        with_z = -0.2
                        with frame([g, dark[0], dark[1]], (c + s * 0.98, 0, with_z), (1, 0, 0), (0, 0, 1)):
                            hatch_window(g, dark, rng, 0.0, y, 0.86, 1.12, state())
            if fi == 0:
                # the name on a plastered field
                x0, x1, y0, y1 = 2 * bw + 0.45, width - 0.5, FY[3] - 0.45, FY[3] + 1.5
                bbox(g, ((x0 + x1) / 2, (y0 + y1) / 2, -0.06), (x1 - x0, y1 - y0, 0.2), "plaster", "stone", 0.02, "ZxXyY")
                for a, b, c, d in ((x0 + 0.14, y0 + 0.14, x1 - 0.14, y0 + 0.22), (x0 + 0.14, y1 - 0.22, x1 - 0.14, y1 - 0.14)):
                    qbox(g, ((a + c) / 2, (b + d) / 2, 0.043), (c - a, d - b, 0.004), "black", "cloth", "Z")
                lettering(g, "KALDOR GRANARY", (x0 + x1) / 2, (y0 + y1) / 2, 0.042, x1 - x0 - 1.4, 1.08, "black", "cloth")
                # gates
                for k in (0, 3, 4):
                    c = (k + 0.5) * bw + (0.0 if k != 3 else 0.35)
                    out = P.opening(c, 0.0, 3.0, 3.5, 0.55, 8)
                    g.poly([v3(p[0], p[1], 0.17) for p in out], "black", 0, "cloth")
                    sweep(g, out, [(0.34, 0.0), (0.34, 0.24), (0.0, 0.24), (0.0, 0.12)], T_, "stone", axis=(0, 0, 1), closed=False, caps=True, crease=30)
                    if k == 4:                                                     # one gate stands open: sacks inside
                        for s in (-1, 1):
                            boards(g, c + s * 2.32, 0.08, 1.4, 2.9, "wood_ox", z=0.3, brace=-s)
                        for j, (sx, sy) in enumerate(((-0.9, 0), (-0.3, 0), (0.35, 0), (0.95, 0), (-0.6, 1), (0.05, 1), (0.65, 1), (-0.25, 2), (0.3, 2))):
                            p = v3(c + sx, 0.2 + sy * 0.34, 0.3)
                            g.rbox(p, (0.6, 0.36, 0.3), "sandbag", 0, "cloth", bevel=0.12, rot=rot_z(rng.uniform(-0.06, 0.06)))
                    else:
                        for s in (-1, 1):
                            boards(g, c + s * 0.745, 0.04, 1.47, 2.95, "wood_ox", z=0.21, brace=-s)
                        arc = [p for p in out if p[1] > 2.94]
                        g.poly([v3(c + 1.48, 2.98, 0.2)] + [v3(p[0], p[1], 0.2) for p in arc] + [v3(c - 1.48, 2.98, 0.2)], "wood_ox", 0, "cloth")
                    if k == 4:
                        P.wall_lamp(g, c, 4.35, 0.7)
                # a small door, posters' space, the scale house window
                c = 5.55 * bw
                bbox(g, (c, 1.24, 0.02), (1.72, 2.48, 0.34), T_, "stone", 0.02, "ZxXY")
                with frame(g, (0, 0, 0.19), (1, 0, 0), (0, 0, 1)):
                    P.door(g, c, 1.1, 2.15, col="wood_ox", sur=0.14, sur_col=ST, glass=None, double=False)
                # the grain spout
                c = 4.5 * bw + 2.45
                curve_tube(g, [(c, 8.3, -0.15), (c, 8.05, 0.5), (c, 7.4, 1.0), (c, 5.9, 1.7), (c, 4.6, 2.25)], 0.17, "steel_dark", "metal", sides=10)
                lathe(g, (c, 4.62, 2.24), [(0.17, 0.0), (0.24, 0.05), (0.24, 0.3), (0.2, 0.75), (0.17, 0.75)], "canvas_tarp", "cloth", sides=10, axis=(0, -1, 0.1))
                bbox(g, (c, 8.3, -0.05), (0.7, 0.7, 0.3), "steel_ship_dk", "cloth", 0.02, "ZxXyY")
                for s in (-1, 1):
                    rod(g, (c + s * 0.3, 8.9, -0.18), (c + s * 0.1, 5.95, 1.7), 0.015, "steel_dark", "metal", sides=3)
            else:
                if fi == 1:
                    for k in (1, 4):
                        c = (k + 0.5) * bw
                        out = P.opening(c, 0.0, 2.8, 3.3, 0.5, 8)
                        sweep(g, out, [(0.34, 0.0), (0.34, 0.24), (0.0, 0.24), (0.0, 0.12)], T_, "stone", axis=(0, 0, 1), closed=False, caps=True, crease=30)
                        g.poly([v3(p[0], p[1], 0.17) for p in out], "wood_ox", 0, "cloth")
                        for s in (-1, 1):
                            boards(g, c + s * 0.695, 0.04, 1.37, 2.8, "wood_ox", z=0.2, brace=-s)
                for k in range(nb):
                    if fi == 1 and k in (1, 4):
                        continue
                    arch_window(g, dark, rng, (k + 0.5) * bw, 1.75, 1.5, 1.7, 0.2, 0.25, 3, 3)
            # corbel table and eaves
            if fi < 2:
                sweep(g, [v3(0, EV - 0.05, 0), v3(width, EV - 0.05, 0)], [(0.0, 0.0), (0.1, 0.0), (0.1, 0.14), (0.2, 0.14), (0.2, 0.3), (0.32, 0.3), (0.32, 0.5), (0.0, 0.5)], T_, "stone", axis=(0, 1, 0))
                gutter(g, (0.2, EV + 0.4, 0.44), (width - 0.2, EV + 0.4, 0.44), 0.11)
                for x in (0.85, width - 0.85):
                    P.drainpipe(g, x, 0.1, 0.3, EV + 0.1)
            else:                                                                  # stepped gable
                lv = [(EV, D)]
                m = 6
                for k in range(m):
                    y1 = EV + 1.5 + (RG + 1.0 - EV - 1.5) * k / (m - 1)
                    wk = D - (D - 1.0) * k / (m - 1)
                    lv += [(lv[-1][0], wk), (y1, wk)]
                lv += [(lv[-1][0], 0.0)]
                gable_wall(g, D, lv, -0.62, 0.0, B, ST, 0.12, 0.08)
                for y, xs in ((EV + 0.9, (-3.9, -1.3, 1.3, 3.9)), (EV + 3.4, (-1.3, 1.3)), (EV + 5.6, (0.0,))):
                    for x in xs:
                        with frame([g, dark[0], dark[1]], (D + x, 0, 0), (1, 0, 0), (0, 0, 1)):
                            hatch_window(g, dark, rng, 0.0, y, 0.8, 1.05, state())
                for x, y in ((-2.6, EV + 2.75), (2.6, EV + 2.75), (0.0, EV + 0.4)):
                    wall_anchor(g, D + x, y, 0.0, 0.42, "x")
    # roof
    F = D + 0.32
    k = (RG - EV - 0.45) / F
    y_at = lambda z: RG - abs(z) * k
    for s in (-1, 1):
        oriented(g, [(-W + 0.5, RG, 0), (W - 0.5, RG, 0), (W - 0.5, y_at(F), s * F), (-W + 0.5, y_at(F), s * F)], (0, 1, s), "roof_red", "stone")
        for y, m in ((EV + 1.6, 6), (EV + 4.2, 5)):
            for j in range(m):
                x = -W + 2 * W * (j + 0.5) / m
                if s > 0 and abs(x + hx) < 3.2:
                    continue
                z0 = (RG - y) / k                                                  # a louvred dormer with a lean-to roof
                w, h = 1.25, 0.95
                z1 = (RG - (y + h)) / k
                zf = z0 + 0.05
                oriented(g, [(x - w / 2, y - 0.1, s * zf), (x + w / 2, y - 0.1, s * zf), (x + w / 2, y + h, s * zf), (x - w / 2, y + h, s * zf)], (0, 0, s), "black", "cloth")
                for q in (-1, 1):
                    oriented(g, [(x + q * w / 2, y - 0.1, s * zf), (x + q * w / 2, y + h, s * zf), (x + q * w / 2, y + h, s * z1)], (q, 0, 0), "wood_dark", "cloth")
                    qbox(g, (x + q * (w / 2 - 0.05), y + h / 2 - 0.05, s * (zf + 0.03)), (0.1, h + 0.1, 0.07), "wood_white", "cloth", "xXzZ")
                for q in range(6):
                    yy = y + 0.12 + q * 0.15
                    oriented(g, [(x - w / 2 + 0.1, yy, s * (zf + 0.01)), (x + w / 2 - 0.1, yy, s * (zf + 0.01)), (x + w / 2 - 0.1, yy - 0.12, s * (zf + 0.08)), (x - w / 2 + 0.1, yy - 0.12, s * (zf + 0.08))], (0, 0.6, s), "wood_deck_x", "cloth")
                zt = (RG - (y + h + 0.55)) / k
                oriented(g, [(x - w / 2 - 0.16, y + h - 0.02, s * (zf + 0.26)), (x + w / 2 + 0.16, y + h - 0.02, s * (zf + 0.26)), (x + w / 2 + 0.16, y + h + 0.57, s * zt), (x - w / 2 - 0.16, y + h + 0.57, s * zt)], (0, 1, s * 0.3), "roof_red", "stone")
                qbox(g, (x, y + h - 0.05, s * (zf + 0.25)), (w + 0.34, 0.1, 0.04), "wood_dark", "cloth", "zZyY")
                for q in (-1, 1):
                    oriented(g, [(x + q * (w / 2 + 0.16), y + h - 0.1, s * (zf + 0.26)), (x + q * (w / 2 + 0.16), y + h, s * (zf + 0.26)), (x + q * (w / 2 + 0.16), y + h + 0.57, s * zt)], (q, 0, 0), "wood_dark", "cloth")
    g.tube((-W + 0.5, RG + 0.02, 0), (W - 0.5, RG + 0.02, 0), 0.17, 0.17, "roof_dark", 0, "stone", sides=6, smooth=True)
    # the hoist tower: runs up through the eaves into a gable of its own
    TOP, RT, zt = 23.2, 25.3, D + 0.0
    back = (RG - TOP) / k
    with frame([g, dark[0], dark[1]], (-hx, 0, zt), (1, 0, 0), (0, 0, 1)):
        quad(g, [(-hw, 0, 0.02), (hw, 0, 0.02), (hw, TOP, 0.02), (-hw, TOP, 0.02)], B, "stone")
        bbox(g, (0, 0.6, 0.05), (2 * hw + 0.1, 1.2, 0.24), "granite", "stone", 0.03, "ZYxX")
        oriented(g, [(-hw, TOP, 0.02), (hw, TOP, 0.02), (0, RT, 0.02)], (0, 0, 1), B, "stone")
        for s in (-1, 1):
            pier(g, s * (hw - 0.3), 0.6, 1.2, TOP - 0.3, 0.2, B, None)
            oriented(g, [(s * hw, EV, 0.02), (s * hw, TOP, 0.02), (s * hw, TOP, back - zt), (s * hw, EV + 0.4, F - zt)], (s, 0, 0), B, "stone")
            coping(g, (s * (hw + 0.14), TOP - 0.06, -0.12), (0, RT + 0.1, -0.12), 0.56, 0.16)
            oriented(g, [(0, RT, -0.3), (0, RT, (RG - RT) / k - zt), (s * (hw + 0.25), TOP - 0.2, (RG - TOP + 0.2) / k - zt), (s * (hw + 0.25), TOP - 0.2, -0.3)], (s, 1.2, 0), "roof_red", "stone")
        for j, y in enumerate([1.25] + FY + [EV + 1.55]):
            h = 1.95
            quad(g, [(-0.75, y, 0.03), (0.75, y, 0.03), (0.75, y + h, 0.03), (-0.75, y + h, 0.03)], "black", "cloth")
            sweep(g, P.opening(0.0, y, 1.5, h, 0.0), [(0.18, 0.0), (0.18, 0.1), (0.0, 0.1), (0.0, 0.0)], T_, "stone", axis=(0, 0, 1), closed=False, caps=True, crease=30)
            bbox(g, (0, y + h + 0.16, 0.09), (2.0, 0.28, 0.18), ST, "stone", 0.02, "ZyYxX")
            qbox(g, (0, y - 0.07, 0.2), (1.9, 0.14, 0.36), "wood_tar_x", "cloth", "ZyYxX")
            if j in (2, 6):
                for s in (-1, 1):
                    boards(g, s * 1.2, y + 0.02, 0.72, h - 0.05, "wood_ox", z=0.26)
                rod(g, (-0.75, y + 1.0, 0.08), (0.75, y + 1.0, 0.08), 0.025, "steel_dark", "metal", sides=4)
                g.rbox((0.2, y + 0.2, 0.08), (0.7, 0.36, 0.14), "sandbag", 0, "cloth", bevel=0.06)
            else:
                for s in (-1, 1):
                    boards(g, s * 0.375, y + 0.02, 0.73, h - 0.03, "wood_ox", z=0.06, brace=s)
        hoist(g, 0.0, TOP + 0.35, 1.9, 12.6, hood="roof_red", w=1.5)
        bbox(g, (0.0, 11.75, 1.68), (0.9, 0.62, 0.62), "sandbag", "cloth", 0.18)              # a sack on its way up
        for s in (-1, 1):
            rod(g, (s * 0.3, 11.98, 1.68), (0, 12.28, 1.83), 0.02, "rope", "cloth", sides=4)
    house("granary", g, dark, ((0, 14.0, 0), (30.0, 28.0, 16.0)))


# ---------------------------------------------------------------------------
# lighthouse
# ---------------------------------------------------------------------------

@tessellation(0.12, 28)
def lighthouse():
    """The light on Battery Point: a riveted iron tower in white and red bands on a granite drum, gallery, lantern with its
    ring lens (node `lamp`, the part that glows), and the keeper's house at its foot."""
    rng = random.Random(1706)
    g, dark, lamp = Geo(), (Geo(), Geo()), Geo()
    WH, RD, ST = "steel_white", "steel_red", "concrete_light"
    # granite drum with a sloping cap and the steps to the door
    lathe(g, (0, 0, 0), [(3.2, 0.0), (3.2, 0.32), (3.05, 0.36), (2.98, 1.12), (3.08, 1.16), (3.08, 1.32), (2.62, 1.44)], "granite", "stone", sides=24, crease=30)
    rad = lambda y: 1.72 + 0.86 * (1 - (y - 1.4) / 16.2) ** 1.35
    ys = [1.4 + 16.2 * k / 20 for k in range(21)]
    lathe(g, (0, 0, 0), [(rad(y), y) for y in ys], WH, "cloth", sides=28, crease=60, colors=[WH if (k // 4) % 2 == 0 else RD for k in range(20)])
    for k in range(0, 21, 2):                                                    # flanges of the iron rings and their bolts
        y = ys[k]
        r = rad(y)
        if k in (0, 20):
            continue
        lathe(g, (0, y, 0), [(r - 0.02, -0.07), (r + 0.045, -0.07), (r + 0.045, 0.07), (r - 0.02, 0.07)], WH if ((k - 1) // 4) % 2 == 0 else RD, "cloth", sides=28, crease=30)
        for j in range(28):
            a = 2 * math.pi * (j + 0.5) / 28
            n = v3(math.cos(a), 0, math.sin(a))
            rivets(g, [n * (r + 0.045) + v3(0, y, 0)], n, "steel_dark", 0.028, "cloth")
    # door and windows, each in a little iron hood
    def port(yaw, y, w=0.62, h=1.0, door=False):
        n = v3(math.sin(yaw), 0, math.cos(yaw))
        r = v3(math.cos(yaw), 0, -math.sin(yaw))
        with frame([g, dark[0], dark[1]], n * (rad(y + h / 2) - 0.02), r, n):
            if door:
                bbox(g, (0, y + h / 2 + 0.1, 0.12), (w + 0.5, h + 0.35, 0.34), ST, "stone", 0.04, "ZxXyY")
                with frame(g, (0, y, 0.29), (1, 0, 0), (0, 0, 1)):
                    P.door(g, 0.0, w, h, col="steel_green", sur=0.0, glass=None, double=False)
            else:
                bbox(g, (0, y + h / 2, 0.08), (w + 0.26, h + 0.26, 0.22), WH, "cloth", 0.03, "ZxXyY")
                tgt, col, mat = P.pane_target(g, dark, rng, 0.8)
                tgt.poly(P.opening(0.0, y, w, h, w / 2, 6, z=0.197), col, 0, mat)
                sweep(g, P.opening(0.0, y, w, h, w / 2, 6), [(0.07, 0.19), (0.07, 0.24), (0.0, 0.24), (0.0, 0.19)], "steel_dark", "cloth", axis=(0, 0, 1), closed=True, crease=30)
                qbox(g, (0, y + h / 2, 0.21), (0.04, h, 0.02), "steel_dark", "cloth", "ZxX")
                qbox(g, (0, y + h * 0.5, 0.21), (w, 0.04, 0.02), "steel_dark", "cloth", "ZyY")
    port(0.0, 1.42, 1.0, 2.1, True)
    for k, yaw in enumerate((0.0, 1.9, 3.8, 0.4, 2.3, 4.4)):
        port(yaw, (5.1, 6.3, 8.6, 9.6, 12.2, 14.6)[k])
    for k in range(6):                                                           # steps
        sbox(g, (0, 0.118 * (6 - k), 3.05 + 0.15 + k * 0.29), (1.7, 0.236 * (6 - k), 0.29), "granite", "stone", "ZYxX")
    for s in (-1, 1):
        S.rails(g, [(s * 0.78, 0.236, 4.75), (s * 0.78, 1.42, 3.3), (s * 0.78, 1.42, 2.75)], 0.95, 0.9, WH, 1, 0.022)
    # gallery on brackets
    yg = 17.6
    lathe(g, (0, yg, 0), [(1.72, 0.0), (1.86, 0.06), (1.98, 0.3), (2.35, 0.58), (2.78, 0.66), (2.84, 0.7), (2.84, 0.84), (1.5, 0.86)], RD, "cloth", sides=28, crease=35)
    for k in range(14):
        a = 2 * math.pi * k / 14
        n, u = v3(math.cos(a), 0, math.sin(a)), v3(-math.sin(a), 0, math.cos(a))
        for s in (-1, 1):
            oriented(g, [n * 1.76 + v3(0, yg - 0.75, 0) + u * s * 0.045, n * 2.72 + v3(0, yg + 0.55, 0) + u * s * 0.045, n * 2.72 + v3(0, yg + 0.68, 0) + u * s * 0.045, n * 1.76 + v3(0, yg + 0.3, 0) + u * s * 0.045], u * s, RD, "cloth")
        oriented(g, [n * 1.76 + v3(0, yg - 0.75, 0) - u * 0.045, n * 1.76 + v3(0, yg - 0.75, 0) + u * 0.045, n * 2.72 + v3(0, yg + 0.55, 0) + u * 0.045, n * 2.72 + v3(0, yg + 0.55, 0) - u * 0.045], n - v3(0, 1, 0), RD, "cloth")
    y1 = yg + 0.86
    for k in range(20):
        a = 2 * math.pi * k / 20
        rod(g, (math.cos(a) * 2.7, y1 - 0.03, math.sin(a) * 2.7), (math.cos(a) * 2.7, y1 + 1.05, math.sin(a) * 2.7), 0.026, WH, "cloth", sides=5)
    for y, r in ((1.05, 0.032), (0.7, 0.018), (0.36, 0.018)):
        torus(g, (0, y1 + y, 0), UP, 2.7, r, WH, "cloth", seg=32, sides=4)
    # watch room, second ledge, lantern
    lathe(g, (0, y1, 0), [(1.62, 0.0), (1.62, 1.55), (1.7, 1.6), (1.98, 1.68), (1.98, 1.78), (1.5, 1.8)], WH, "cloth", sides=24, crease=35)
    with frame(g, (0, y1, 1.6), (1, 0, 0), (0, 0, 1)):
        P.door(g, 0.0, 0.7, 1.4, col="steel_green", sur=0.07, sur_col="steel_dark", glass=None, double=False)
    for k in range(3):
        a = math.pi / 2 + (k + 1) * math.pi / 2
        n = v3(math.cos(a), 0, math.sin(a))
        S.scuttle(g, n * 1.61 + v3(0, y1 + 0.95, 0), n, 0.2, "bronze_dark", "glow_window" if k == 1 else "window")
    y2 = y1 + 1.8
    N = 12
    with polygonal():
        lathe(g, (0, y2, 0), [(1.42, 0.0), (1.42, 0.5), (1.5, 0.52), (1.5, 0.6), (1.34, 0.62)], RD, "cloth", sides=N, crease=20)
        lathe(g, (0, y2, 0), [(1.3, 0.08), (0.0, 0.08)], "steel_dark", "cloth", sides=N, crease=20)
        lathe(g, (0, y2, 0), [(1.34, 0.6), (1.34, 0.1)], WH, "cloth", sides=N, crease=20)
    q = [v3(math.cos(2 * math.pi * k / N) * 1.42, y2 + 0.6, math.sin(2 * math.pi * k / N) * 1.42) for k in range(N)]
    HL = 1.95
    for k in range(N):                                                           # glazing bars: uprights and slanting astragals
        a, b = q[k], q[(k + 1) % N]
        rod(g, a, a + v3(0, HL, 0), 0.032, "steel_dark", "cloth", sides=4)
        up = v3(0, HL / 2, 0)
        for c, d in ((a, b + up), (b, a + up), (a + up, b + up * 2), (b + up, a + up * 2)):
            rod(g, c, d, 0.018, "steel_dark", "cloth", sides=3)
    for y, r in ((0.6, 0.04), (0.6 + HL, 0.05)):
        torus(g, (0, y2 + y, 0), UP, 1.42, r, "steel_dark", "cloth", seg=N, sides=4)
    yd = y2 + 0.6 + HL
    lathe(g, (0, yd, 0), [(1.4, -0.05), (1.62, -0.06), (1.66, 0.04), (1.5, 0.12), (1.36, 0.34), (1.02, 0.62), (0.55, 0.82), (0.28, 0.88), (0.24, 1.02), (0.3, 1.06), (0.36, 1.2), (0.3, 1.36), (0.12, 1.44), (0.0, 1.46)], RD, "cloth", sides=24, crease=40)
    lathe(g, (0, yd, 0), [(0.0, 0.5), (0.9, 0.42), (1.38, 0.0)], "steel_dark", "cloth", sides=16, crease=60)
    for p in lathe_ribs(12, [(1.52, 0.14), (1.38, 0.36), (1.04, 0.64), (0.57, 0.84)]):
        for c, d in zip(p, p[1:]):
            beam(g, c + v3(0, yd, 0), d + v3(0, yd, 0), 0.05, 0.04, RD, "cloth", up=UP, bevel=0, faces="xXzZ")
    rod(g, (0, yd + 1.4, 0), (0, yd + 2.6, 0), 0.03, "steel_dark", "metal", sides=5, caps=True, r1=0.012)
    g.push(rot_y(0.7), v3(0, yd + 1.85, 0))                                            # weathervane: an arrow
    beam(g, (-0.55, 0, 0), (0.5, 0, 0), 0.03, 0.03, "steel_dark", "metal", up=UP, bevel=0)
    for s in (-1, 1):
        oriented(g, [(0.75, 0, s * 0.01), (0.46, 0.14, s * 0.01), (0.46, -0.14, s * 0.01)], (0, 0, s), "gold", "metal")
        oriented(g, [(-0.4, 0, s * 0.01), (-0.75, 0.2, s * 0.01), (-0.9, 0.2, s * 0.01), (-0.6, 0, s * 0.01), (-0.9, -0.2, s * 0.01), (-0.75, -0.2, s * 0.01)][:4], (0, 0, s), "gold", "metal")
        oriented(g, [(-0.4, 0, s * 0.01), (-0.75, -0.2, s * 0.01), (-0.9, -0.2, s * 0.01), (-0.6, 0, s * 0.01)], (0, 0, s), "gold", "metal")
    g.pop()
    # the lens: rings of prisms round a drum with four bull's eyes; its brass frame stays in the main mesh
    yl = y2 + 0.6 + HL / 2
    prof = [(0.0, -0.8), (0.42, -0.8)]
    for k in range(5):
        y = -0.8 + k * 0.13
        r = 0.42 + 0.055 * k
        prof += [(r + 0.06, y + 0.02), (r + 0.03, y + 0.12)]
    prof += [(0.74, -0.14), (0.78, 0.0), (0.74, 0.14)]
    for k in range(5):
        y = 0.8 - (4 - k) * 0.13
        r = 0.42 + 0.055 * (4 - k)
        prof += [(r + 0.03, y - 0.12), (r + 0.06, y - 0.02)]
    prof += [(0.42, 0.8), (0.0, 0.8)]
    lathe(lamp, (0, 0, 0), prof, "glow_white", "glow", sides=20, crease=30)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        n = v3(math.cos(a), 0, math.sin(a))
        lathe(lamp, n * 0.72, [(0.3, 0.0), (0.27, 0.08), (0.14, 0.15), (0.0, 0.17)], "glow_white", "glow", sides=14, axis=n, crease=50)
        u = v3(-math.sin(a), 0, math.cos(a))
        for s in (-1, 1):
            p = [n * (r * 0.72) + u * s * r * 0.69 + v3(0, yl + y, 0) for r, y in ((0.5, -0.82), (0.86, -0.15), (0.86, 0.15), (0.5, 0.82))]
            for c, d in zip(p, p[1:]):
                rod(g, c, d, 0.02, "gold", "metal", sides=4)
    lathe(g, (0, yl, 0), [(0.42, -1.52), (0.42, -1.46), (0.26, -1.4), (0.3, -0.94), (0.56, -0.9), (0.56, -0.82), (0.0, -0.82)], "bronze", "metal", sides=16, crease=35)
    torus(g, (0, yl + 0.84, 0), UP, 0.46, 0.03, "gold", seg=16, sides=4)
    # fog bell and lifebelt on the gallery
    b = v3(-1.9, y1 + 1.75, 1.75)
    rod(g, (-2.3, y1, 1.4), (-2.3, y1 + 1.95, 1.4), 0.04, "steel_dark", "cloth", sides=5)
    beam(g, (-2.34, y1 + 1.93, 1.37), (-1.82, y1 + 1.93, 1.82), 0.05, 0.08, "steel_dark", "cloth", up=UP, bevel=0)
    lathe(g, b, [(0.0, -0.02), (0.1, -0.16), (0.18, -0.33), (0.2, -0.32), (0.13, -0.16), (0.11, 0.0), (0.07, 0.08), (0.0, 0.1)], "bronze", "metal", sides=14)
    # the keeper's house
    X0, X1, Z0, Z1, EH, RH = -4.95, -1.35, -4.9, 0.35, 2.75, 4.5
    xm = (X0 + X1) / 2
    sides = [((X0, 0, Z1), (1, 0, 0), (0, 0, 1), X1 - X0), ((X1, 0, Z0), (-1, 0, 0), (0, 0, -1), X1 - X0), ((X1, 0, Z1), (0, 0, -1), (1, 0, 0), Z1 - Z0), ((X0, 0, Z0), (0, 0, 1), (-1, 0, 0), Z1 - Z0)]
    for fi, (o, r, n, w) in enumerate(sides):
        with frame([g, dark[0], dark[1]], o, r, n):
            pts = [(0, 0, 0), (w, 0, 0), (w, EH, 0)] + ([(w / 2, RH, 0)] if fi < 2 else []) + [(0, EH, 0)]
            oriented(g, pts, (0, 0, 1), "stucco_cream", "stone")
            bbox(g, (w / 2, 0.25, 0.04), (w + 0.1, 0.5, 0.1), "granite", "stone", 0.03, "ZYxX")
            if fi == 0:
                P.door(g, 1.15, 0.95, 2.05, col="wood_teal", sur=0.13, sur_col=ST, glass="window", double=False)
                P.wall_lamp(g, 1.15, 2.75, 0.5)
                lathe(g, (w / 2, 3.45, 0.0), [(0.34, 0.0), (0.34, 0.06), (0.24, 0.08), (0.24, 0.02)], ST, "stone", sides=14, axis=(0, 0, 1))
                lathe(g, (w / 2, 3.45, 0.02), [(0.24, 0.0), (0.0, 0.0)], "window", "metal", sides=14, axis=(0, 0, 1))
            elif fi == 1:
                P.window(g, dark, rng, w / 2, 1.0, 1.0, 1.15, 0.3, sur_col=ST, shutters="wood_teal")
            elif fi == 3:
                for x in (1.3, 3.9):
                    P.window(g, dark, rng, x, 1.0, 0.9, 1.15, 0.5, sur_col=ST, shutters="wood_teal")
            elif fi == 2:
                P.window(g, dark, rng, w - 1.0, 1.0, 0.8, 1.15, 0.3, sur_col=ST)
    hw = (X1 - X0) / 2
    f = lambda q: RH - (RH - EH) * q / hw
    for s in (-1, 1):
        e = hw + 0.28
        a, b = Z1 + 0.2 if Z1 + 0.2 < 0.7 else Z1, Z0 - 0.05
        oriented(g, [(xm, RH + 0.1, a), (xm, RH + 0.1, b), (xm + s * e, f(e) + 0.1, b), (xm + s * e, f(e) + 0.1, a)], (s, 1.2, 0), "roof_red", "stone")
        oriented(g, [(xm, RH, a), (xm, RH, b), (xm + s * e, f(e), b), (xm + s * e, f(e), a)], (-s, -1.2, 0), "wood_dark", "cloth")
        for z in (a, b):
            beam(g, (xm, RH + 0.02, z), (xm + s * e, f(e) + 0.02, z), 0.06, 0.2, "wood_dark", "cloth", up=UP, bevel=0)
        gutter(g, (xm + s * (e + 0.06), f(e) + 0.04, a), (xm + s * (e + 0.06), f(e) + 0.04, b), 0.07)
    g.tube((xm, RH + 0.12, Z1 + 0.2), (xm, RH + 0.12, Z0 - 0.05), 0.1, 0.1, "roof_dark", 0, "stone", sides=6, smooth=True)
    P.chimney(g, xm + 0.45, 3.9, Z0 + 1.3, 0.6, 0.5, 1.35, "brick_dark", 2)
    lathe(g, (-4.66, 0.0, 0.68), [(0.0, 0.0), (0.22, 0.0), (0.28, 0.36), (0.23, 0.74), (0.21, 0.72), (0.25, 0.4), (0.0, 0.62)], "wood_dark", "cloth", sides=12)      # rain butt
    for y in (0.14, 0.36, 0.6):
        torus(g, (-4.66, y, 0.68), UP, 0.245 + 0.04 * (1 - abs(y - 0.37) / 0.37), 0.013, "iron", seg=12, sides=3)
    P.drainpipe(g, -4.99, 0.45, 0.75, 2.85)
    save("lighthouse", [("mesh", g, (0, 0, 0), [])] + [(n, d, (0, 0, 0), []) for n, d in zip(("win_a", "win_b"), dark) if d.arrays()] + [("lamp", lamp, (0, yl, 0), [])],
         ((0, 9.0, 0), (5.6, 18.0, 5.6)), ((xm, 2.2, (Z0 + Z1) / 2), (X1 - X0, 4.4, Z1 - Z0)), ((0, 0.7, 3.7), (1.7, 1.4, 2.0)))


def lathe_ribs(n, prof):
    """n copies of a profile [(r, y), ...] round the y axis, as polylines."""
    return [[v3(math.cos(2 * math.pi * k / n) * r, y, math.sin(2 * math.pi * k / n) * r) for r, y in prof] for k in range(n)]


# ---------------------------------------------------------------------------
# cranes
# ---------------------------------------------------------------------------

def bogie(g, c, col="steel_green"):
    """The foot of a crane's leg: a rocking beam on two double-flanged wheels, a guard and a buffer at each end. c: on the
    rail, the wheels run along z."""
    c = v3(c)
    r = 0.33
    for s in (-1, 1):
        H.iron_wheel(g, c + v3(0, r, s * 0.48), (1, 0, 0), r, 0.14, 0, "steel", 0.05)
        S.disc_wheel(g, c + v3(0, r, s * 0.48), (1, 0, 0), r * 0.9, 0.1, "steel_dark", "metal", 14)
        for q in (-1, 1):
            lathe(g, c + v3(q * 0.085, r, s * 0.48), [(0.0, -0.012), (r + 0.045, -0.012), (r + 0.045, 0.012), (0.0, 0.012)], "steel_dark", "metal", sides=16, axis=(1, 0, 0), crease=30)
            lathe(g, c + v3(q * 0.21, r, s * 0.48), [(0.0, -0.05 * q), (0.08, -0.05 * q), (0.08, 0.05 * q), (0.0, 0.05 * q)] if q > 0 else [(0.0, -0.05), (0.08, -0.05), (0.08, 0.05), (0.0, 0.05)], "iron", "metal", sides=8, axis=(1, 0, 0), crease=30)
        qbox(g, c + v3(0, 0.3, s * 0.95), (0.42, 0.34, 0.05), "yellow", "cloth")                # rail guard
        lathe(g, c + v3(0, 0.58, s * 0.93), [(0.07, 0.0), (0.07, 0.16), (0.12, 0.17), (0.12, 0.21), (0.0, 0.22)], "steel_dark", "metal", sides=9, axis=(0, 0, s))
    for q in (-1, 1):
        out = [(-0.92, 0.42), (0.92, 0.42), (0.92, 0.62), (0.4, 0.92), (-0.4, 0.92), (-0.92, 0.62)]
        P.extrude_x(g, [(c[2] + z, c[1] + y) for z, y in out], c[0] + q * 0.17 - 0.02, c[0] + q * 0.17 + 0.02, col, "cloth")
        for sx in (-1, 1):
            oriented(g, [(c[0] + q * 0.17 + sx * 0.02, c[1] + y, c[2] + z) for z, y in out], (sx, 0, 0), col, "cloth")
        rivets(g, [c + v3(q * 0.19, y, z) for z, y in ((-0.8, 0.52), (-0.6, 0.52), (-0.3, 0.52), (0, 0.52), (0.3, 0.52), (0.6, 0.52), (0.8, 0.52), (-0.36, 0.84), (-0.12, 0.84), (0.12, 0.84), (0.36, 0.84))], (q, 0, 0), "steel_dark", 0.022, "cloth")
    qbox(g, c + v3(0, 0.6, 0), (0.32, 0.06, 1.8), col, "cloth", "yYzZ")
    lathe(g, c + v3(0, 0.8, 0), [(0.0, -0.27), (0.1, -0.27), (0.1, 0.27), (0.0, 0.27)], "steel_dark", "metal", sides=10, axis=(1, 0, 0), crease=30)


def box_leg(g, a, b, w0, w1, col, flange=0.05):
    """A riveted box column from a to b, w0 / w1: (x, z) widths at its foot and head: plates, corner angles, rivets."""
    a, b = v3(a), v3(b)
    ring = lambda p, w: [p + v3(sx * w[0] / 2, 0, sz * w[1] / 2) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    n = 3
    R = [ring(a + (b - a) * k / n, [w0[i] + (w1[i] - w0[i]) * k / n for i in (0, 1)]) for k in range(n + 1)]
    for i in range(4):
        for k in range(n):
            q = [R[k][i], R[k][(i + 1) % 4], R[k + 1][(i + 1) % 4], R[k + 1][i]]
            m = sum(q) / 4 - (a + (b - a) * (k + 0.5) / n)
            oriented(g, q, m, col, "cloth")
        o = normalize((R[0][i] - a) * v3(1, 0, 1))
        beam(g, R[0][i] + o * 0.005, R[n][i] + o * 0.005, flange * 1.6, flange * 1.6, col, "cloth", up=(0, 0, 1), bevel=0, faces="xXyY")
        j = (i + 1) % 4
        out = v3(*[(R[0][i] + R[0][j] - 2 * a)[t] if t != 1 else 0 for t in range(3)])
        out = normalize(out)
        for e, f in ((i, j), (j, i)):
            pts = []
            L = np.linalg.norm(R[n][e] - R[0][e])
            m = int(L / 0.3)
            for t in range(m + 1):
                p = R[0][e] + (R[n][e] - R[0][e]) * (0.03 + 0.94 * t / m)
                d = normalize(R[0][f] - R[0][e])
                pts.append(p + d * 0.1 + out * 0.004)
            rivets(g, pts, out, "steel_dark", 0.02, "cloth")


@tessellation(0.08, 20)
def dock_crane():
    """A harbour crane: a portal on four legs over the quay's track, a turning house with winches, cabin and counterweight, and
    a lattice jib that two toothed racks push out and pull in (so nothing goes slack when the game turns it)."""
    rng = random.Random(1707)
    C, HC, DK = "steel_green", "steel_buff", "steel_ship_dk"
    g = Geo()
    # --- portal
    X, Z, YD = 5.0, 3.1, 6.95
    for sx in (-1, 1):
        for sz in (-1, 1):
            c = v3(sx * X, 0.06, sz * Z)
            bogie(g, c, C)
            box_leg(g, (sx * X, 0.92, sz * Z), (sx * X, 5.9, sz * (Z - 0.25)), (0.46, 0.6), (0.6, 0.95), C)
            for k in range(6):                                                    # black and yellow bands
                y = 1.0 + k * 0.2
                qbox(g, (sx * X, y + 0.1, sz * (Z - 0.02)), (0.53, 0.2, 0.7), "yellow" if k % 2 else "black", "cloth", "xXzZ")
            # knee braces towards the middle and along the rails
            beam(g, (sx * (X - 0.2), 4.5, sz * (Z - 0.2)), (sx * (X - 1.0), 5.72, sz * (Z - 0.6)), 0.16, 0.16, C, "cloth", up=(0, 0, 1), bevel=0.0)
            beam(g, (sx * X, 4.4, sz * (Z - 0.4)), (sx * X, 5.75, sz * (Z - 1.7)), 0.16, 0.16, C, "cloth", up=(1, 0, 0), bevel=0.0)
        # side beam along the rail with the crossed bracing under it
        ibeam(g, (sx * X, 6.3, -3.5), (sx * X, 6.3, 3.5), 0.9, 0.5, 0.05, 0.05, C, UP, "cloth")
        for z in np.arange(-3.2, 3.3, 0.8):
            for q in (-1, 1):
                qbox(g, (sx * X + q * 0.13, 6.3, z), (0.2, 0.8, 0.04), C, "cloth", "xXzZ")
                rivets(g, [(sx * X + q * 0.03, 6.0 + 0.15 * j, z + 0.09) for j in range(5)], (q, 0, 0), "steel_dark", 0.018, "cloth")
        rod(g, (sx * X, 3.0, -Z + 0.3), (sx * X, 3.0, Z - 0.3), 0.05, C, "cloth", sides=6)
    for z in (-1.55, 1.55):                                                       # the two main girders across
        ibeam(g, (-X, 6.22, z), (X, 6.22, z), 1.1, 0.46, 0.05, 0.05, C, UP, "cloth")
        for x in np.arange(-4.2, 4.3, 0.84):
            for q in (-1, 1):
                qbox(g, (x, 6.22, z + q * 0.12), (0.04, 1.0, 0.18), C, "cloth", "zZxX")
                rivets(g, [(x + 0.09, 5.88 + 0.17 * j, z + q * 0.03) for j in range(5)], (0, 0, q), "steel_dark", 0.018, "cloth")
        lathe(g, (0, 5.74, z), [(0.09, -0.16), (0.13, -0.1), (0.1, -0.02), (0.0, 0.0)], "steel_dark", "metal", sides=10)          # lamps under the portal
        lathe(g, (0, 5.58, z), [(0.0, -0.06), (0.07, -0.03), (0.085, 0.02)], "glow_yellow", "glow", sides=8)
    qbox(g, (0, YD - 0.03, 0), (2 * X + 0.9, 0.06, 7.3), "steel_dark", "cloth", "yYxXzZ")
    for x in np.arange(-5.0, 5.1, 1.0):
        qbox(g, (x, YD - 0.12, 0), (0.08, 0.14, 7.2), C, "cloth", "xXyzZ")
    S.rails(g, [(-X - 0.38, YD, -3.58), (X + 0.38, YD, -3.58), (X + 0.38, YD, 3.58), (-X - 0.38, YD, 3.58)], 1.05, 1.45, "steel_ship_lt", 2, 0.024, closed=True)
    for a, b in (((-X - 0.4, 3.6), (X + 0.4, 3.6)), ((-X - 0.4, -3.6), (X + 0.4, -3.6))):
        beam(g, (a[0], YD + 0.05, a[1]), (b[0], YD + 0.05, b[1]), 0.02, 0.12, "steel_ship_lt", "cloth", up=UP, bevel=0)
    ladder(g, X + 0.26, Z - 0.16, 0.7, YD + 1.0, (1, 0, 0), 0.46, "steel_ship_lt", 2.8)
    # slewing ring: rail, rollers, toothed ring
    lathe(g, (0, YD, 0), [(1.9, 0.0), (1.9, 0.12), (1.72, 0.14), (1.72, 0.2), (1.5, 0.2), (1.5, 0.0)], "steel_dark", "metal", sides=30, crease=30)
    with polygonal():
        for k in range(44):
            a = 2 * math.pi * k / 44
            qbox(g, (math.cos(a) * 1.94, YD + 0.06, math.sin(a) * 1.94), (0.12, 0.11, 0.12), "steel_dark", "metal", "xyYzZX", rot=rot_y(-a))
        for k in range(14):
            a = 2 * math.pi * (k + 0.5) / 14
            n = v3(math.cos(a), 0, math.sin(a))
            lathe(g, n * 1.45 + v3(0, YD + 0.29, 0), [(0.0, 0.0), (0.1, 0.0), (0.09, 0.2), (0.0, 0.2)], "steel", "metal", sides=8, axis=n, crease=30)
    # a motor and a switch box on one leg
    bbox(g, (-X + 0.02, 1.75, Z - 0.62), (0.4, 0.62, 0.3), "steel_dark", "cloth", 0.03)
    lathe(g, (X, 1.62, -Z + 0.36), [(0.0, 0.0), (0.2, 0.0), (0.2, 0.5), (0.0, 0.52)], "steel_green", "cloth", sides=12, axis=(0, 0, 1))
    # --- house
    h = Geo()
    ZB, ZE = -4.3, 0.35                                                         # machinery house, back and front
    lathe(h, (0, 0.0, 0), [(0.0, 0.0), (1.75, 0.0), (1.75, 0.16), (0.0, 0.16)], "steel_dark", "metal", sides=30, crease=30)
    for sx in (-1, 1):
        ibeam(h, (sx * 1.1, 0.3, ZB - 0.9), (sx * 1.1, 0.3, 2.2), 0.34, 0.24, 0.035, 0.03, C, UP, "cloth")
    for z in (ZB - 0.6, -2.6, -0.6, 1.0, 2.1):
        ibeam(h, (-1.75, 0.3, z), (2.9 if z in (-0.6, 1.0, 2.1) else 1.75, 0.3, z), 0.3, 0.16, 0.03, 0.025, C, UP, "cloth")
    qbox(h, (0, 0.485, (ZB + 2.25) / 2), (3.6, 0.05, 2.25 - ZB), "steel_dark", "cloth")
    qbox(h, (2.35, 0.485, 0.75), (1.2, 0.05, 3.0), "steel_dark", "cloth")
    y0, y1, W = 0.51, 3.05, 1.42
    walls = [((-W, y0, ZE), (1, 0, 0), (0, 0, 1), 2 * W), ((W, y0, ZB), (-1, 0, 0), (0, 0, -1), 2 * W), ((W, y0, ZE), (0, 0, -1), (1, 0, 0), ZE - ZB), ((-W, y0, ZB), (0, 0, 1), (-1, 0, 0), ZE - ZB)]
    HH = y1 - y0
    for fi, (o, r, n, w) in enumerate(walls):
        with frame(h, o, r, n):
            quad(h, [(0, 0, 0), (w, 0, 0), (w, HH, 0), (0, HH, 0)], HC, "cloth")
            if fi < 2:
                pts = [(w / 2 + W * math.cos(a), HH + 0.62 * math.sin(a), 0) for a in np.linspace(0, math.pi, 9)]
                h.poly([v3(*p) for p in pts], HC, 0, "cloth")
            for x in (0.05, w - 0.05):
                qbox(h, (x, HH / 2, 0.03), (0.1, HH, 0.06), HC, "cloth", "ZxX")
            m = int(round(w / 1.1))
            for k in range(1, m):
                qbox(h, (w * k / m, HH / 2, 0.02), (0.07, HH, 0.04), HC, "cloth", "ZxX")
                rivets(h, [(w * k / m, 0.12 + 0.24 * j, 0.04) for j in range(10)], (0, 0, 1), "steel_dark", 0.016, "cloth")
            if fi >= 2:
                for k in (0, 2, 3) if fi == 2 else (1, 2, 3):
                    x = w * (k + 0.5) / 4
                    qbox(h, (x, 1.75, 0.025), (0.72, 0.62, 0.05), DK, "cloth", "ZxXyY")
                    qbox(h, (x, 1.75, 0.052), (0.6, 0.5, 0.01), "window", "metal", "Z")
                    for q in (-0.1, 0.1):
                        qbox(h, (x + q, 1.75, 0.062), (0.03, 0.5, 0.02), DK, "cloth", "ZxX")
                if fi == 2:
                    bbox(h, (w * 0.375, 1.0, 0.03), (0.78, 1.92, 0.06), "wood_teal", "cloth", 0.012, "ZxXyY")
                else:
                    bbox(h, (w * 0.125, 1.3, 0.04), (0.7, 0.9, 0.08), DK, "cloth", 0.012, "ZxXyY")          # louvres of the motor
                    for k in range(6):
                        oriented(h, [(w * 0.125 - 0.3, 0.98 + k * 0.13, 0.085), (w * 0.125 + 0.3, 0.98 + k * 0.13, 0.085), (w * 0.125 + 0.3, 0.88 + k * 0.13, 0.13), (w * 0.125 - 0.3, 0.88 + k * 0.13, 0.13)], (0, 0.5, 1), DK, "cloth")
                bbox(h, (w * 0.56, 0.62, 0.035), (2.1, 0.56, 0.05), "black", "cloth", 0.01, "ZxXyY")
                lettering(h, "5 TONS", w * 0.56, 0.62, 0.062, 1.85, 0.38, "cream", "cloth")
            if fi == 0:
                quad(h, [(0.5, 0.75, 0.012), (w - 0.5, 0.75, 0.012), (w - 0.5, 2.0, 0.012), (0.5, 2.0, 0.012)], "black", "cloth")      # slot the hoisting ropes run through
                for q in ((0.45, 1.38, 0.1, 1.35), (w - 0.45, 1.38, 0.1, 1.35)):
                    qbox(h, (q[0], q[1], 0.03), (q[2], q[3], 0.06), DK, "cloth", "ZxX")
                for y in (0.72, 2.04):
                    qbox(h, (w / 2, y, 0.03), (w - 0.8, 0.1, 0.06), DK, "cloth", "ZyY")
    arc = [(W + 0.12) * v3(math.cos(a), 0, 0) + v3(0, y1 + 0.02 + 0.68 * math.sin(a), 0) for a in np.linspace(-0.06, math.pi + 0.06, 13)]
    for a, b in zip(arc, arc[1:]):
        m = (a + b) / 2 - v3(0, y1 - 1.2, 0)
        na, nb = [normalize(v3(p[0] * 0.55, p[1] - y1 + 0.35, 0)) for p in (a, b)]
        z0_, z1_ = v3(0, 0, ZE + 0.18), v3(0, 0, ZB - 0.18)
        oriented(h, [a + z0_, b + z0_, b + z1_, a + z1_], m, "asbestos_dark", "metal", normals=[na, nb, nb, na])
        oriented(h, [a + z0_ - v3(0, 0.03, 0), b + z0_ - v3(0, 0.03, 0), b + z1_ - v3(0, 0.03, 0), a + z1_ - v3(0, 0.03, 0)], -m, "steel_dark", "cloth")
    for z in (-3.2, -1.2):                                                       # roof ventilators
        lathe(h, (0, y1 + 0.66, z), [(0.16, 0.0), (0.16, 0.24), (0.3, 0.26), (0.24, 0.4), (0.0, 0.5)], "steel_dark", "metal", sides=12, crease=35)
    # counterweight at the back
    bbox(h, (0, 1.2, ZB - 0.62), (2.9, 1.7, 0.84), "concrete", "stone", 0.05)
    for s in (-1, 1):
        qbox(h, (s * 0.85, 1.2, ZB - 0.62), (0.12, 1.76, 0.9), DK, "cloth")
        for k in range(5):
            a = 0.42 + k * 0.34
            oriented(h, [(s * 1.46, a, ZB - 0.21), (s * 1.46, a + 0.17, ZB - 0.21), (s * 1.46, a + 0.17, ZB - 1.03), (s * 1.46, a, ZB - 1.03)], (s, 0, 0), "yellow" if k % 2 else "black", "cloth")
    # the driver's cabin, to the right of the jib
    cx, cz, cw, cd = 2.2, 0.95, 1.3, 1.75
    fr = [((cx - cw / 2, y0, cz + cd / 2), (1, 0, 0), (0, 0, 1), cw), ((cx + cw / 2, y0, cz - cd / 2), (-1, 0, 0), (0, 0, -1), cw), ((cx + cw / 2, y0, cz + cd / 2), (0, 0, -1), (1, 0, 0), cd), ((cx - cw / 2, y0, cz - cd / 2), (0, 0, 1), (-1, 0, 0), cd)]
    for fi, (o, r, n, w) in enumerate(fr):
        with frame(h, o, r, n):
            low = 0.55 if fi == 0 else 0.85
            quad(h, [(0, 0, 0), (w, 0, 0), (w, low, 0), (0, low, 0)], HC, "cloth")
            if fi == 1:
                quad(h, [(0, low, 0), (w, low, 0), (w, 2.15, 0), (0, 2.15, 0)], HC, "cloth")
            else:
                quad(h, [(0.05, low, 0.0), (w - 0.05, low, 0.0), (w - 0.05, 1.95, 0.0), (0.05, 1.95, 0.0)], "glow_window" if fi == 2 else "window", "glow" if fi == 2 else "metal")
                quad(h, [(0, 1.95, 0), (w, 1.95, 0), (w, 2.15, 0), (0, 2.15, 0)], HC, "cloth")
                m = 2 if w < 1.5 else 3
                for k in range(m + 1):
                    qbox(h, (min(max(w * k / m, 0.04), w - 0.04), (low + 1.95) / 2, 0.015), (0.08 if k in (0, m) else 0.045, 1.95 - low, 0.05), DK, "cloth", "ZxX")
                for y in (low, 1.55, 1.95):
                    qbox(h, (w / 2, y, 0.015), (w, 0.05, 0.05), DK, "cloth", "ZyY")
    bbox(h, (cx, y0 + 2.2, cz + 0.08), (cw + 0.3, 0.1, cd + 0.42), "steel_dark", "cloth", 0.03)
    S.rails(h, [(cx + cw / 2 + 0.05, y0, ZE - 1.0), (cx + cw / 2 + 0.05, y0, cz - cd / 2)], 1.0, 1.0, "steel_ship_lt", 2, 0.022)
    S.rails(h, [(-1.72, y0, ZB), (-1.72, y0, 2.15), (-1.25, y0, 2.15)], 1.0, 1.3, "steel_ship_lt", 2, 0.022)
    lathe(h, (cx + 0.3, y0 + 2.42, cz + 0.85), [(0.0, -0.1), (0.12, -0.08), (0.17, 0.08), (0.15, 0.09)], "steel_dark", "metal", sides=12, axis=(0, -0.45, 1))        # working lamp
    lathe(h, (cx + 0.3, y0 + 2.42, cz + 0.85), [(0.14, 0.07), (0.0, 0.09)], "glow_yellow", "glow", sides=12, axis=(0, -0.45, 1))
    # the head frame with the rack drive: jib foot F, rack through HD, square to F-HD, so the racks run straight through
    FT = v3(0, 0.98, 1.55)
    tilt = math.radians(40.0)
    L = 21.4
    u = v3(0, math.cos(tilt), math.sin(tilt))                                       # along the jib at rest
    HDr = v3(0, 6.2, -0.663)
    HD = FT + HDr
    ph = u * 9.0
    e = normalize(ph - HDr)
    for sx in (-1, 1):
        top = HD + v3(sx * 0.62, 0.1, 0)
        ft = v3(sx * 1.12, 0.5, 0.95)
        bk = v3(sx * 1.12, 0.5, ZB + 0.25)
        beam(h, ft, top + v3(0, 0, 0.12), 0.2, 0.2, C, "cloth", up=(1, 0, 0), bevel=0)
        beam(h, bk, top - v3(0, 0, 0.12), 0.2, 0.2, C, "cloth", up=(1, 0, 0), bevel=0)
        for t0, t1 in ((0.45, 0.3), (0.45, 0.62), (0.78, 0.62), (0.78, 0.86)):
            beam(h, ft + (top - ft) * t0, bk + (top - bk) * t1, 0.07, 0.07, C, "cloth", up=(1, 0, 0), bevel=0, faces="xXzZ")
        # bearing plates of the pinion
        P.extrude_x(h, [(HD[2] + z, HD[1] + y) for z, y in ((-0.55, -0.6), (0.55, -0.6), (0.62, 0.0), (0.4, 0.45), (-0.4, 0.45), (-0.62, 0.0))], sx * 0.62 - 0.03, sx * 0.62 + 0.03, C, "cloth")
        for q in (-1, 1):
            oriented(h, [(sx * 0.62 + q * 0.03, HD[1] + y, HD[2] + z) for z, y in ((-0.55, -0.6), (0.55, -0.6), (0.62, 0.0), (0.4, 0.45), (-0.4, 0.45), (-0.62, 0.0))], (q, 0, 0), C, "cloth")
        rivets(h, [(sx * 0.65, HD[1] + y, HD[2] + z) for z, y in ((-0.45, -0.5), (-0.15, -0.5), (0.15, -0.5), (0.45, -0.5), (0.5, 0.0), (-0.5, 0.0), (0.32, 0.36), (-0.32, 0.36))], (sx, 0, 0), "steel_dark", 0.025, "cloth")
        # pinion under the rack, two rollers over it
        x = sx * 0.4
        lathe(h, (x, HD[1] - 0.42, HD[2]), [(0.0, -0.1), (0.24, -0.1), (0.24, 0.1), (0.0, 0.1)], "steel_dark", "metal", sides=14, axis=(1, 0, 0), crease=30)
        for k in range(12):
            a = 2 * math.pi * k / 12
            qbox(h, (x, HD[1] - 0.42 + math.sin(a) * 0.26, HD[2] + math.cos(a) * 0.26), (0.18, 0.07, 0.08), "steel_dark", "metal", rot=rot_x(-a))
        for z in (-0.36, 0.36):
            p = HD + v3(x, 0.12 + 0.1, 0) + e * z
            lathe(h, p, [(0.0, -0.11), (0.1, -0.11), (0.1, 0.11), (0.0, 0.11)], "steel", "metal", sides=10, axis=(1, 0, 0), crease=30)
    for y, z in ((-0.42, 0.0), (0.24, 0.36), (0.2, -0.36)):
        rod(h, HD + v3(-0.7, y, z), HD + v3(0.7, y, z), 0.05, "steel_dark", "metal", sides=8, caps=True)
    for t in (0.2, 0.62):
        for f0, s0 in ((v3(1.12, 0.5, 0.95), 0.12), (v3(1.12, 0.5, ZB + 0.25), -0.12)):
            p = f0 + (HD + v3(0.62, 0.1, s0) - f0) * t
            beam(h, p * v3(-1, 1, 1), p, 0.1, 0.1, C, "cloth", up=(0, 0, 1), bevel=0, faces="xXzZ")
    bbox(h, HD + v3(0.98, -0.42, 0), (0.62, 0.42, 0.42), "steel_green", "cloth", 0.05)                      # the drive's motor
    lathe(h, HD + v3(1.3, -0.42, 0), [(0.0, 0.0), (0.17, 0.0), (0.17, 0.42), (0.1, 0.5), (0.0, 0.5)], "steel_dark", "cloth", sides=12, axis=(1, 0, 0))
    qbox(h, HD + v3(1.05, -0.76, -0.1), (1.35, 0.05, 1.2), "steel_dark", "cloth")
    S.rails(h, [HD + v3(0.72, -0.73, 0.48), HD + v3(1.7, -0.73, 0.48), HD + v3(1.7, -0.73, -0.68), HD + v3(0.72, -0.73, -0.68)], 0.95, 1.2, "steel_ship_lt", 1, 0.02)
    # winches seen through the slot, bearings of the jib
    for sx in (-1, 1):
        bbox(h, FT + v3(sx * 1.16, -0.18, 0), (0.24, 0.7, 0.62), C, "cloth", 0.03)
        lathe(h, FT + v3(sx * 1.16, 0, 0), [(0.0, -0.17), (0.2, -0.17), (0.2, 0.17), (0.0, 0.17)], "steel_dark", "metal", sides=14, axis=(1, 0, 0), crease=30)
    # --- jib, built along u from its foot
    j = Geo()
    nb = v3(0, math.sin(tilt), -math.cos(tilt))                                     # its upper (back) side
    knots = [(0.0, 0.95, 0.12), (4.6, 0.82, 0.62), (9.0, 0.72, 0.62), (L - 0.6, 0.26, 0.24)]         # along, half width, half depth
    def sect(s):
        for (s0, a0, b0), (s1, a1, b1) in zip(knots, knots[1:]):
            if s <= s1 + 1e-6:
                t = (s - s0) / (s1 - s0)
                return a0 + (a1 - a0) * t, b0 + (b1 - b0) * t
        return knots[-1][1:]
    def corner(s, sx, sb):
        a, b = sect(s)
        return u * s + v3(sx * a, 0, 0) + nb * sb * b
    st = [0.0, 1.5, 3.05, 4.6, 6.1, 7.6, 9.0, 10.45, 11.9, 13.3, 14.7, 16.05, 17.35, 18.6, 19.75, L - 0.6]
    for sx in (-1, 1):
        for sb in (-1, 1):
            for (s0, _, _), (s1, _, _) in zip(knots, knots[1:]):
                beam(j, corner(s0, sx, sb), corner(s1, sx, sb), 0.13, 0.13, C, "cloth", up=nb, bevel=0)
    for k, (s0, s1) in enumerate(zip(st, st[1:])):
        t = 0.075 if s1 < 12 else 0.06
        for (a, b, out) in ((((-1, 1), (1, 1), nb)), ((-1, -1), (1, -1), -nb), ((1, -1), (1, 1), v3(1, 0, 0)), ((-1, -1), (-1, 1), v3(-1, 0, 0))):
            if s0 < 1 and abs(out[0]) < 0.5:
                continue
            p0, p1, q0, q1 = corner(s0, *a), corner(s1, *a), corner(s0, *b), corner(s1, *b)
            beam(j, p1, q1, t, t, C, "cloth", up=u, bevel=0, faces="xXzZ")
            if k % 2:
                p0, q0, p1, q1 = q0, p0, q1, p1
            beam(j, p0, q1, t, t * 0.6, C, "cloth", up=out, bevel=0, faces="xXzZ")
            if s1 < 14:                                                           # gussets
                d = normalize(q1 - p1)
                for c_, sg in ((p1, 1), (q1, -1)):
                    c0 = c_ + out * 0.068
                    j._oriented([c0 - u * 0.17, c0 + u * 0.17, c0 + u * 0.08 + d * sg * 0.24, c0 - u * 0.08 + d * sg * 0.24], out, C, 0, "cloth")
    beam(j, corner(0, -1, 0), corner(0, 1, 0), 0.16, 0.16, DK, "metal", up=u, bevel=0)
    # the racks
    for sx in (-1, 1):
        x = v3(sx * 0.4, 0, 0)
        a, b = HDr - e * 2.75 + x, ph - e * 0.1 + x
        n = normalize(np.cross(e, v3(1, 0, 0)))
        n = n if n[1] < 0 else -n                                                   # towards the pinion
        up_ = -n
        beam(j, a + up_ * 0.02, b + up_ * 0.02, 0.17, 0.2, C, "cloth", up=up_, bevel=0)
        m = 34
        for k in range(m):
            c = HDr + x + e * (-2.6 + 4.95 * k / (m - 1)) + n * 0.11
            qbox(j, c, (0.15, 0.09, 0.075), "steel_dark", "metal", "xXzZyY", rot=np.column_stack([v3(1, 0, 0), n, np.cross(v3(1, 0, 0), n)]))
        for c in (a, b):
            qbox(j, c + up_ * 0.02, (0.24, 0.28, 0.05), DK, "cloth", rot=np.column_stack([v3(1, 0, 0), up_, np.cross(v3(1, 0, 0), up_)]))
        lathe(j, ph + x, [(0.0, -0.16), (0.13, -0.16), (0.13, 0.16), (0.0, 0.16)], "steel_dark", "metal", sides=12, axis=(1, 0, 0), crease=30)
        for q in (-1, 1):                                                          # brackets carrying the pin
            beam(j, ph + x + v3(q * 0.14, 0, 0), corner(9.0, sx, q), 0.05, 0.12, C, "cloth", up=u, bevel=0)
    beam(j, ph - v3(0.72, 0, 0), ph + v3(0.72, 0, 0), 0.12, 0.12, C, "cloth", up=u, bevel=0)
    # head: cheek plates, two sheaves, a lamp, a small platform
    T = u * L
    for sx in (-1, 1):
        pts = [u * (L - 1.05) + nb * 0.3, u * (L - 1.05) - nb * 0.3, T - nb * 0.34 - u * 0.1, T - nb * 0.2 + u * 0.32, T + nb * 0.12 + u * 0.36, T + nb * 0.34]
        for q in (-1, 1):
            oriented(j, [p + v3(sx * 0.29 + q * 0.02, 0, 0) for p in pts], (q, 0, 0), C, "cloth")
        for a, b in zip(pts, pts[1:] + pts[:1]):
            m = (a + b) / 2 - sum(pts) / 6
            oriented(j, [a + v3(sx * 0.29 - 0.02, 0, 0), a + v3(sx * 0.29 + 0.02, 0, 0), b + v3(sx * 0.29 + 0.02, 0, 0), b + v3(sx * 0.29 - 0.02, 0, 0)], m, C, "cloth")
        lathe(j, T + v3(sx * 0.13, 0, 0), [(0.0, -0.07), (0.44, -0.07), (0.44, -0.05), (0.36, 0.0), (0.44, 0.05), (0.44, 0.07), (0.0, 0.07)], "steel_dark", "metal", sides=20, axis=(1, 0, 0), crease=30)
    rod(j, T - v3(0.36, 0, 0), T + v3(0.36, 0, 0), 0.07, "steel", "metal", sides=8, caps=True)
    lathe(j, u * (L - 1.5) - nb * 0.42, [(0.0, 0.0), (0.12, 0.02), (0.2, 0.2), (0.18, 0.21)], "steel_dark", "metal", sides=12, axis=(0, -1, 0.2))
    lathe(j, u * (L - 1.5) - nb * 0.42, [(0.17, 0.18), (0.0, 0.2)], "glow_yellow", "glow", sides=10, axis=(0, -1, 0.2))
    # hoisting ropes from the slot in the house over the jib's back to the head, a rope guide half way
    for sx in (-1, 1):
        p0 = v3(sx * 0.13, 0.55, -1.5)
        p1 = T + nb * 0.4 + v3(sx * 0.13, 0, 0)
        g1 = u * 9.0 + nb * 0.9 + v3(sx * 0.13, 0, 0)
        rod(j, p0, g1, 0.022, "black", "metal", sides=4)
        rod(j, g1, p1, 0.022, "black", "metal", sides=4)
        beam(j, corner(9.0, sx, 1), u * 9.0 + nb * 0.95 + v3(sx * 0.2, 0, 0), 0.06, 0.06, C, "cloth", up=u, bevel=0)
    lathe(j, u * 9.0 + nb * 0.84, [(0.0, -0.24), (0.06, -0.24), (0.06, 0.24), (0.0, 0.24)], "steel_dark", "metal", sides=8, axis=(1, 0, 0), crease=30)
    # the hook block, hauled right up
    tip = T + v3(0, 0.0, 0.43)
    for sx in (-1, 1):
        rod(j, tip + v3(sx * 0.13, 0.0, 0), tip + v3(sx * 0.08, -1.0, 0), 0.02, "black", "metal", sides=4)
    bbox(j, tip + v3(0, -1.22, 0), (0.24, 0.5, 0.4), "yellow", "cloth", 0.05)
    lathe(j, tip + v3(0, -1.22, 0), [(0.0, -0.17), (0.12, -0.17), (0.12, 0.17), (0.0, 0.17)], "steel_dark", "metal", sides=10, axis=(1, 0, 0), crease=30)
    lathe(j, tip + v3(0, -1.47, 0), [(0.05, -0.32), (0.14, -0.27), (0.17, -0.16), (0.14, -0.05), (0.06, 0.0)], "black", "cloth", sides=12)
    curve_tube(j, [tip + v3(0, -1.78, 0), tip + v3(0.0, -1.9, 0.02), tip + v3(0, -1.98, 0.13), tip + v3(0, -2.12, 0.14), tip + v3(0, -2.2, 0.02), tip + v3(0, -2.15, -0.1), tip + v3(0, -2.05, -0.12)], 0.035, "iron", "metal", sides=6, r_end=0.015)
    boxes = [((sx * X, 2.9, sz * (Z - 0.05)), (0.55, 5.8, 0.95)) for sx in (-1, 1) for sz in (-1, 1)]
    boxes += [((sx * X, 0.45, sz * Z), (0.44, 0.9, 2.0)) for sx in (-1, 1) for sz in (-1, 1)]
    turn = v3(0, YD + 0.42, 0)
    save("dock_crane", [("portal", g, (0, 0, 0), []), ("house", h, turn, [("jib", j, turn + FT, [("tip", None, turn + FT + tip, [])])])],
         *boxes, shade=dict(voxel=0.16, reach=1.4, floor=0.5, strength=0.9, mottle=0.06))


@tessellation(0.05, 12)
def crane_load():
    """A cargo net on the hook, bulging with crates and sacks. Origin: the ring on top, where the rope ends."""
    rng = random.Random(1708)
    g = Geo()
    torus(g, (0, -0.02, 0), (0, 0, 1), 0.13, 0.03, "iron", seg=14, sides=6)
    torus(g, (0, -0.24, 0), (1, 0, 0), 0.09, 0.025, "iron", seg=12, sides=6)
    floor = -2.52
    a = len(g.mats["cloth"]["pos"]) if "cloth" in g.mats else 0
    for x, z, y, s, c, yaw in ((-0.55, -0.32, 0.0, (1.0, 0.72, 0.72), "wood", 0.04), (0.52, -0.3, 0.0, (0.95, 0.66, 0.74), "wood_deck", -0.06), (-0.62, 0.42, 0.0, (0.86, 0.6, 0.66), "wood_dark", -0.05),
                               (-0.3, -0.2, 0.74, (0.92, 0.56, 0.7), "wood", 0.12), (0.62, -0.22, 0.68, (0.66, 0.5, 0.6), "wood_dark", -0.2)):
        S.crate_box(g, (x, floor + y, z), s, c, yaw, rng)
    for x, y, z, yaw, t in ((0.3, 0.2, 0.46, 0.2, 0.0), (0.72, 0.22, 0.44, -0.3, 0.1), (0.42, 0.52, 0.42, 0.9, 0.05), (-0.45, 0.76, 0.46, 0.1, 0.0), (0.05, 0.98, 0.42, -0.4, -0.15), (0.05, 1.42, -0.1, 0.5, 0.1), (-0.4, 1.4, 0.05, 1.3, 0.0)):
        R = rot_y(yaw) @ rot_z(t)
        g.rbox((x, floor + y, z), (0.78, 0.34, 0.44), "sandbag" if rng.random() < 0.6 else "canvas_jute_dark", 0, "cloth", bevel=0.14, rot=R)
        for s in (-1, 1):
            e = R @ v3(s * 0.38, 0, 0)
            g.lathe(v3(x, floor + y, z) + e, tuple(normalize(e)), [(0.05, -0.04), (0.035, 0.02), (0.09, 0.09), (0.0, 0.08)], "sandbag_dark", 0, "cloth", sides=7, caps=False)
    # the net: ropes both ways, drawn tight over the goods (their widest reach in every direction), gathered at the ring
    goods = np.concatenate([np.asarray(m["pos"], float).reshape(-1, 3) for m in g.mats.values()])
    goods = goods[goods[:, 1] < -0.5]
    tri = goods[: len(goods) // 3 * 3].reshape(-1, 3, 3)
    goods = np.concatenate([goods, tri.mean(1), (tri[:, 0] + tri[:, 1]) / 2, (tri[:, 1] + tri[:, 2]) / 2, (tri[:, 2] + tri[:, 0]) / 2])
    ytop = float(goods[:, 1].max())
    ys = np.linspace(floor, ytop, 9)
    na = 36
    reach = np.zeros((9, na))
    for i, y in enumerate(ys):
        near = goods[np.abs(goods[:, 1] - y) < 0.3]
        for k in range(na):
            a_ = 2 * math.pi * k / na
            reach[i, k] = max(0.25, float((near[:, 0] * math.cos(a_) + near[:, 2] * math.sin(a_)).max())) + 0.03
    for _ in range(2):                                                            # hangs in straight lines from one edge to the next
        reach = np.maximum(reach, (np.roll(reach, 1, 1) + np.roll(reach, -1, 1)) / 2 * 0.985)
        reach[1:-1] = np.maximum(reach[1:-1], (reach[:-2] + reach[2:]) / 2)

    def girth(phi, y):
        """How far the net lies from the middle in the direction phi at height y (from the support distances)."""
        f = min(max((y - floor) / (ytop - floor), 0.0), 1.0) * 8
        i = min(int(f), 7)
        row = reach[i] * (1 - (f - i)) + reach[i + 1] * (f - i)
        best = 9.0
        for k in range(na):
            c_ = math.cos(phi - 2 * math.pi * k / na)
            if c_ > 0.2:
                best = min(best, row[k] / c_)
        return best

    def at(phi, t):                                                               # t: 0 bottom .. 1 ring
        ph_ = v3(math.cos(phi), 0, math.sin(phi))
        if t < 0.26:
            k = t / 0.26
            return ph_ * girth(phi, floor) * k ** 0.75 + v3(0, floor - 0.06 * (1 - k * k) - 0.02, 0)
        if t < 0.72:
            y = floor - 0.02 + (ytop - floor) * 0.86 * (t - 0.26) / 0.46
            return ph_ * girth(phi, y) + v3(0, y, 0)
        k = (t - 0.72) / 0.28
        y0_ = floor - 0.02 + (ytop - floor) * 0.86
        r = girth(phi, y0_)
        return ph_ * (r * (1 - k) ** 1.15 + 0.03 * k) + v3(0, y0_ + (-0.27 - y0_) * k, 0)
    N, K = 15, 13
    with polygonal():
        for sg in (-1, 1):
            for k in range(N):
                ph = 2 * math.pi * k / N
                pts = [at(ph + sg * (i / K) * 1.45, 0.05 + 0.95 * i / K) for i in range(K + 1)]
                for p, q in zip(pts, pts[1:]):
                    g.tube(p, q, 0.016, 0.016, "rope", 0, "cloth", sides=4, caps=False, smooth=True)
        rim = [at(2 * math.pi * k / 24, 0.72) for k in range(25)]
        for p, q in zip(rim, rim[1:]):
            g.tube(p, q, 0.028, 0.028, "rope", 0, "cloth", sides=5, caps=False, smooth=True)
    save("crane_load", g, shade=dict(voxel=0.06, reach=0.5, floor=0.4, strength=1.0, mottle=0.1))


MODELS = [dock_crane, crane_load, lighthouse, dock_shed_a, dock_shed_b, fish_hall, customs_house, granary]
