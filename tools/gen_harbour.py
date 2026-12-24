"""The docks of the harbour stage: the coastal gun and its emplacement, bridges, cranes, sheds, the Customs House, the
granary, the lighthouse and everything that lies about on a quay. Ships and boats: tools/gen_ships.py. The same palette and
parts as tools/gen_props.py.

Fronts and guns look along +z; the origin is on the ground in the middle of the footprint unless a model says otherwise.
"""
import math
import os
import random
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import gen_props as P
import gen_ships as S
from gen_props import (UP, bbox, beam, curve_tube, extrude, fillet_poly, frame, handwheel, ibeam, ladder, lettering, local_geo, loft, plank,
                       polygonal, qbox, quad, rivets, sbox, sweep, tessellation, torus, weather, wheel, wire)
from gen_ships import (DARK, LIGHT, RUST, SHIP, lathe, oriented, plate, rails, rod, save, scuttle, slab, soft_streak, stain, steel_door, tint, worn)
from glb import Geo, euler_deg, normalize, rot_x, rot_y, rot_z, v3


def side_frame(g, x=0.0):
    """Work in a side view: local x = along the model's z, local z = up, local y (extrusion) = the model's x, from x on."""
    return frame(g, (x, 0, 0), (0, 0, 1), (0, 1, 0), up=(1, 0, 0))


def iron_wheel(g, c, axis, r, w, spokes=8, col="iron", rim=0.045):
    """A spoked wheel with a flat iron tyre."""
    c, a = v3(c), normalize(v3(axis))
    lathe(g, c, [(r - rim, -w / 2), (r, -w / 2), (r, w / 2), (r - rim, w / 2), (r - rim, -w / 2)], col, "metal", sides=20, axis=a, crease=30)
    u = normalize(np.cross(a, UP if abs(a[1]) < 0.9 else v3(1, 0, 0)))
    v = np.cross(a, u)
    for k in range(spokes):
        t = 2 * math.pi * k / spokes
        with polygonal():
            g.tube(c, c + (u * math.cos(t) + v * math.sin(t)) * (r - rim * 0.6), rim * 0.42, rim * 0.34, col, 0, "metal", sides=4, caps=False)
    lathe(g, c, [(0.0, -w), (rim * 1.1, -w), (rim * 1.5, -w * 0.6), (rim * 1.5, w * 0.6), (rim * 1.1, w), (0.0, w)], col, "metal", sides=10, axis=a)


# ---------------------------------------------------------------------------
# the coastal battery
# ---------------------------------------------------------------------------

def shell(g, c, axis=(0, 0, 1), sides=12, body="steel_ship", nose="red_dark"):
    """A 24 cm shell, 1 m long, c: its middle; the nose along axis."""
    lathe(g, c, [(0.0, -0.5), (0.098, -0.5), (0.114, -0.475), (0.118, -0.42), (0.125, -0.405), (0.125, -0.335), (0.118, -0.32), (0.12, 0.08), (0.12, 0.13), (0.113, 0.24), (0.092, 0.36), (0.06, 0.445), (0.03, 0.47), (0.026, 0.5), (0.0, 0.502)],
          body, "cloth", sides=sides, axis=axis, crease=40, colors=[body, body, body, "bronze", "bronze", "bronze", body, "yellow", body, body, nose, nose, "bronze", "bronze"])


@tessellation(0.02, 18)
def heavy_shell():
    """One shell for the coastal gun, lying along +z."""
    g = Geo()
    shell(g, (0, 0, 0), sides=18)
    torus(g, (0, 0, -0.505), (0, 0, 1), 0.05, 0.008, "steel_dark", "cloth", seg=10, sides=4)
    save("heavy_shell", g, shade=dict(voxel=0.02, reach=0.2, strength=0.5, mottle=0.12))


@tessellation(0.04, 12)
def shell_rack():
    """Ten 24 cm shells standing in two rows on a timber bed, held by an angle-iron frame with chains."""
    g = Geo()
    rng = random.Random(41)
    for z in (-0.26, 0.0, 0.26):
        g.rbox((0, 0.07, z), (2.36, 0.14, 0.16), "wood_tar", 0, "cloth", bevel=0.02)
    for k in range(10):
        plank(g, (-1.06 + k * 0.236, 0.155, -0.36), (-1.06 + k * 0.236, 0.155, 0.36), 0.21, 0.035, "wood_dark", up=UP)
    for i in range(5):
        for z in (-0.17, 0.17):
            a = len(g.mats["cloth"]["pos"])
            shell(g, (-0.92 + i * 0.46 + rng.uniform(-0.012, 0.012), 0.675, z), (rng.uniform(-0.012, 0.012), 1, rng.uniform(-0.012, 0.012)), sides=12)
            worn(g, "cloth", a, rng.uniform(0.82, 1.0))
    for x in (-1.16, 1.16):
        for z in (-0.36, 0.36):
            g.rbox((x, 0.78, z), (0.06, 1.44, 0.06), "steel_ship_dk", 0, "cloth", bevel=0.01)
        for y in (0.5, 0.98, 1.47):
            g.rbox((x, y, 0), (0.045, 0.05, 0.72), "steel_ship_dk", 0, "cloth", bevel=0.01)
        beam(g, (x, 0.5, -0.34), (x, 1.45, 0.34), 0.012, 0.05, "steel_ship_dk", "cloth", up=(1, 0, 0), bevel=0)
    for z in (-0.36, 0.36):
        for y in (0.52, 1.0):
            g.rbox((0, y, z), (2.3, 0.06, 0.03), "steel_ship_dk", 0, "cloth", bevel=0.01)
        g.rbox((0, 1.47, z), (2.38, 0.06, 0.06), "steel_ship_dk", 0, "cloth", bevel=0.012)
    g.rbox((0, 0.76, 0), (2.2, 0.05, 0.03), "steel_ship_dk", 0, "cloth", bevel=0.01)
    for k in range(4):                                                            # chain hooks along the front
        a, b = v3(-1.12 + k * 0.56, 1.42, 0.41), v3(-1.12 + (k + 1) * 0.56, 1.42, 0.41)
        pts = [a + (b - a) * t + v3(0, -0.14 * (1 - (2 * t - 1) ** 2), 0) for t in np.linspace(0, 1, 9)]
        curve_tube(g, pts, 0.013, "steel_dark", "metal", sides=4, caps=False)
    S.quad_sign(g, (0, 1.24, 0.385), 0.5, 0.2, "yellow", "24 CM", "black")
    save("shell_rack", g, ((0, 0.75, 0), (2.4, 1.5, 0.8)), shade=dict(voxel=0.035, reach=0.9, floor=0.4, strength=0.9, mottle=0.12))


@tessellation(0.03, 16)
def shell_trolley():
    """A hand trolley for one shell: two spoked wheels, a cradle, a long handle resting on its prop."""
    g = Geo()
    for s in (-1, 1):
        iron_wheel(g, (s * 0.4, 0.3, 0.1), (1, 0, 0), 0.3, 0.05)
    rod(g, (-0.46, 0.3, 0.1), (0.46, 0.3, 0.1), 0.028, "steel_dark", sides=8)
    for s in (-1, 1):
        beam(g, (s * 0.17, 0.4, 0.72), (s * 0.14, 0.38, -0.55), 0.05, 0.07, "steel_ship_dk", "cloth", up=UP, bevel=0.012)
        curve_tube(g, [(s * 0.14, 0.38, -0.55), (s * 0.11, 0.5, -0.95), (s * 0.05, 0.86, -1.5)], 0.024, "steel_ship_dk", "cloth", sides=6)
        g.rbox((s * 0.25, 0.32, 0.1), (0.05, 0.12, 0.12), "steel_ship_dk", 0, "cloth", bevel=0.015)
    rod(g, (-0.22, 0.87, -1.51), (0.22, 0.87, -1.51), 0.022, "wood_dark", "cloth", sides=7, caps=True)
    curve_tube(g, [(0.0, 0.4, -0.6), (0.0, 0.05, -0.72)], 0.02, "steel_dark", "cloth", sides=5)
    g.rbox((0, 0.025, -0.73), (0.16, 0.05, 0.12), "steel_dark", 0, "cloth", bevel=0.015)
    for z in (-0.26, 0.36):                                                         # saddles
        pts = [v3(0.19 * math.cos(a), 0.62 + 0.15 * math.sin(a) - 0.0, z) for a in np.linspace(math.pi * 1.02, math.pi * 1.98, 9)]
        curve_tube(g, pts, 0.026, "steel_ship_dk", "cloth", sides=5)
        g.rbox((0, 0.435, z), (0.36, 0.05, 0.07), "steel_ship_dk", 0, "cloth", bevel=0.012)
    shell(g, (0, 0.625, 0.06), sides=14)
    beam(g, (-0.15, 0.62, 0.05), (0.15, 0.62, 0.05), 0.0, 0.0, "steel_dark", "cloth", up=UP, bevel=0) if False else None
    for s in (-1, 1):                                                                # strap over the shell
        pts = [v3(s * 0.13 * math.cos(a), 0.62 + 0.13 * math.sin(a), 0.05) for a in np.linspace(-0.4, math.pi / 2, 6)]
        curve_tube(g, pts, 0.013, "leather" if "leather" in S.PALETTE else "wood_dark", "cloth", sides=4, caps=False)
    save("shell_trolley", g, ((0, 0.4, -0.1), (0.95, 0.8, 1.5)), shade=dict(voxel=0.03, reach=0.6, floor=0.45, strength=0.8, mottle=0.12))


@tessellation(0.05, 32)
def coast_gun():
    """The coastal gun: 24 cm, on a turntable behind a riveted shield. The mount turns, the barrel rises about its trunnions,
    the tube slides back in the cradle when it fires. Behind it: breech, loading tray, layers' seats, hand wheels, a shell crane."""
    rng = random.Random(42)
    trun = v3(0, 2.45, 0.1)
    # --- base: bedplate with its bolts, roller path, toothed ring
    b = Geo()
    lathe(b, (0, 0, 0), [(3.0, 0.0), (2.95, 0.16), (2.86, 0.2), (2.5, 0.2)], "concrete_light", "stone", sides=36)
    lathe(b, (0, 0, 0), [(2.62, 0.2), (2.62, 0.27), (2.42, 0.29), (2.36, 0.5), (2.2, 0.5)], DARK, "cloth", sides=36)
    for k in range(20):
        a = 2 * math.pi * k / 20
        with polygonal():
            lathe(b, (2.52 * math.cos(a), 0.28, 2.52 * math.sin(a)), [(0.055, 0.0), (0.055, 0.06), (0.0, 0.065)], "rust_dark", "cloth", sides=6)
    for k in range(60):                                                               # training rack
        a = 2 * math.pi * k / 60
        qbox(b, (2.43 * math.cos(a), 0.4, 2.43 * math.sin(a)), (0.1, 0.1, 0.12), "steel_dark", "metal", "xXzZY", rot=rot_y(-a))
    # --- mount
    m = Geo()
    lathe(m, (0, 0, 0), [(2.24, 0.42), (2.34, 0.52), (2.34, 0.66), (2.3, 0.7), (0.0, 0.7)], SHIP, "cloth", sides=36, colors=[DARK, SHIP, SHIP, DARK])
    for k in range(-4, 5):                                                             # tread bars on the deck
        w = math.sqrt(2.2 ** 2 - (k * 0.46) ** 2)
        for s in (-1, 1):
            m.rbox((s * (0.55 + w) / 2 + s * 0.25, 0.712, k * 0.46), (max(w - 1.0, 0.2), 0.02, 0.05), "steel_dark", 0, "cloth", bevel=0.006)
    for s in (-1, 1):                                                                   # the cheeks of the carriage
        with side_frame(m, s * 0.82 - 0.07):
            out = [tuple(p) for p in fillet_poly([(-1.75, 0.7), (1.3, 0.7), (1.05, 1.35), (0.55, 2.2), (0.55, 2.62), (0.28, 2.88), (-0.1, 2.88), (-0.36, 2.62), (-0.42, 2.2), (-1.35, 1.35)], [0.02, 0.02, 0.2, 0.3, 0.14, 0.1, 0.1, 0.14, 0.3, 0.25], 3)]
            extrude(m, out, 0.0, 0.14, SHIP, "cloth")
        with side_frame(m, s * 0.82 + s * 0.07 - 0.02):
            inner = [tuple(p) for p in fillet_poly([(-1.35, 0.86), (0.95, 0.86), (0.4, 1.9), (-0.3, 1.9)], 0.16, 3)]
            extrude(m, inner, 0.0, 0.04, DARK, "cloth")
        lathe(m, (s * 0.72, trun[1], trun[2]), [(0.36, 0.0), (0.36, 0.3 * 1), (0.3, 0.36), (0.12, 0.38), (0.0, 0.38)], LIGHT, "cloth", sides=18, axis=(s, 0, 0))
        for k in range(6):
            a = 2 * math.pi * k / 6
            rivets(m, [(s * 1.09, trun[1] + 0.23 * math.sin(a), trun[2] + 0.23 * math.cos(a))], (s, 0, 0), "steel_dark", 0.035, "cloth")
        rivets(m, [(s * 0.9, 0.98, z) for z in np.linspace(-1.5, 1.1, 9)], (s, 0, 0), DARK, 0.026, "cloth")
        m.rbox((s * 0.82, 0.78, -0.2), (0.34, 0.16, 3.1), DARK, 0, "cloth", bevel=0.04)
    for z, y, h in ((0.95, 1.05, 0.55), (-1.35, 0.98, 0.44)):
        m.rbox((0, y, z), (1.5, h, 0.14), SHIP, 0, "cloth", bevel=0.03)
    # shield: thick plates in a shallow V, sloping back, the port open to the top so that the barrel can rise
    top, foot, port = 3.55, 0.78, 0.66
    zf = lambda x, y: 1.72 - 0.16 * (abs(x) / 2.0) ** 2 * 3.0 - 0.3 * (y - foot) / (top - foot)
    for s in (-1, 1):
        face = [(s * port, foot), (s * 1.55, foot), (s * 1.55, 2.6), (s * 1.5, top - 0.06), (s * port, top)]
        pts = [v3(x, y, zf(x, y)) for x, y in face]
        plate(m, pts if s > 0 else pts[::-1], 0.09, LIGHT, bolts=0.3, bolt_col=DARK)
        wing = [v3(s * 1.55, foot, zf(1.55, foot)), v3(s * 2.02, foot, 0.35), v3(s * 2.02, 2.55, 0.2), v3(s * 1.96, 3.25, 0.35), v3(s * 1.5, top - 0.06, zf(1.5, top - 0.06)), v3(s * 1.55, 2.6, zf(1.55, 2.6))]
        w = [wing[0], wing[1], wing[2], wing[3], wing[4]]
        # the wing is folded along a line; two flat plates follow it
        for q in ([wing[0], wing[1], wing[2], wing[5]], [wing[5], wing[2], wing[3], wing[4]]):
            plate(m, q if s > 0 else q[::-1], 0.09, LIGHT, bolts=0.32, bolt_col=DARK)
        roof = [v3(s * port, top - 0.02, zf(port, top)), v3(s * 1.5, top - 0.06, zf(1.5, top)), v3(s * 1.96, 3.25, 0.35), v3(s * 1.7, 3.42, -0.55), v3(s * port, 3.6, -0.55)]
        plate(m, roof if s > 0 else roof[::-1], 0.07, LIGHT, bolts=0.4, bolt_col=DARK)
        m.rbox((s * 1.12, 2.52, zf(1.12, 2.52) + 0.05), (0.62, 0.42, 0.16), DARK, 0, "cloth", bevel=0.05)                 # sighting hoods
        qbox(m, (s * 1.12, 2.55, zf(1.12, 2.55) + 0.135), (0.44, 0.13, 0.01), "black", "cloth", "Z")
        m.rbox((s * 1.12, 2.76, zf(1.12, 2.76) + 0.14), (0.7, 0.05, 0.26), DARK, 0, "cloth", bevel=0.015, rot=rot_x(0.35))
        beam(m, (s * 0.95, 0.75, -0.6), (s * 1.02, 2.3, zf(1.0, 2.3) - 0.1), 0.09, 0.09, DARK, "cloth", up=(1, 0, 0), bevel=0.01)      # struts to the carriage
        beam(m, (s * 0.95, 0.75, 0.6), (s * 1.02, 1.6, zf(1.0, 1.6) - 0.1), 0.09, 0.09, DARK, "cloth", up=(1, 0, 0), bevel=0.01)
        for k in range(4):
            y = 0.95 + k * 0.33
            curve_tube(m, [(s * 2.03, y, 0.12 - 0.02 * k + 0.1), (s * 2.11, y, 0.02 + 0.1), (s * 2.11, y, -0.2 + 0.32), (s * 2.03, y, -0.3 + 0.3)][:3], 0.018, DARK, "cloth", sides=4)
    plate(m, [v3(-port - 0.02, foot, zf(0, foot) - 0.02), v3(port + 0.02, foot, zf(0, foot) - 0.02), v3(port + 0.02, 1.62, zf(0, 1.62) - 0.02), v3(-port - 0.02, 1.62, zf(0, 1.62) - 0.02)], 0.09, LIGHT, bolts=0.3, bolt_col=DARK)
    # the regime's emblem on the shield
    n = normalize(np.cross(v3(1.5, foot, zf(1.5, foot)) - v3(port, foot, zf(port, foot)), v3(port, top, zf(port, top)) - v3(port, foot, zf(port, foot))))
    with frame(m, v3(1.1, 1.62, zf(1.1, 1.62) + 0.015), (1, 0, 0), n):
        m.push(np.diag([1.0, 1.0, 0.25]), (0, 0, 0))
        P.emblem(m, (0, 0, 0), 0.4, (0, 0, 1), False)
        m.pop()
    # laying gear: wheels, gear boxes, dials, seats
    for s in (-1, 1):
        m.rbox((s * 1.2, 1.45, 0.15), (0.34, 0.5, 0.42), DARK, 0, "cloth", bevel=0.05)
        rod(m, (s * 1.2, 1.2, 0.15), (s * 1.2, 0.7, 0.15), 0.07, DARK, "cloth", sides=8)
        handwheel(m, (s * 1.2, 1.5, -0.2), (0, 0, -1), 0.27, "bronze" if s > 0 else "iron", 4)
        rod(m, (s * 1.2, 1.5, -0.2), (s * 1.2, 1.5, 0.0), 0.03, "steel_dark", sides=6)
        handwheel(m, (s * 1.45, 1.3, 0.12), (s, 0, 0), 0.2, "iron", 4)
        lathe(m, (s * 1.2, 1.86, -0.02), [(0.0, 0.0), (0.11, 0.0), (0.12, 0.03), (0.1, 0.05), (0.0, 0.045)], "bronze", "metal", sides=12, axis=(0, 0, -1), colors=["bronze", "bronze", "bronze", "cream"])
        rod(m, (s * 1.2, 1.7, 0.1), (s * 1.2, 1.86, 0.0), 0.022, "steel_dark", sides=5)
        curve_tube(m, [(s * 0.95, 0.95, -0.75), (s * 1.25, 0.95, -0.8), (s * 1.3, 1.12, -0.8)], 0.035, "steel_dark", "cloth", sides=6)
        lathe(m, (s * 1.3, 1.12, -0.8), [(0.05, 0.0), (0.17, 0.03), (0.2, 0.09), (0.17, 0.075), (0.0, 0.05)], "steel_dark", "cloth", sides=12)
    # platform behind, its rail, the loading tray on a bracket, the shell crane
    m.rbox((0, 0.63, -2.5), (2.5, 0.09, 1.1), DARK, 0, "cloth", bevel=0.02)
    for x in np.linspace(-1.1, 1.1, 8):
        m.rbox((x, 0.685, -2.55), (0.05, 0.025, 0.95), "steel_dark", 0, "cloth", bevel=0.006)
    for x in (-0.95, 0.95):
        beam(m, (x, 0.42, -2.9), (x, 0.6, -1.6), 0.1, 0.16, DARK, "cloth", up=UP, bevel=0.01)
        curve_tube(m, [(x * 1.27, 0.66, -1.95), (x * 1.27, 1.55, -1.95), (x * 1.27, 1.65, -2.05), (x * 1.27, 1.65, -2.9), (x * 1.27, 1.55, -3.0), (x * 1.27, 0.66, -3.0)], 0.024, LIGHT, "cloth", sides=6)
        rod(m, (x * 1.27, 1.15, -1.95), (x * 1.27, 1.15, -3.0), 0.018, LIGHT, "cloth", sides=5)
    beam(m, (0.62, 0.66, -2.75), (0.5, 1.5, -2.75), 0.1, 0.1, DARK, "cloth", up=(0, 0, 1), bevel=0.012)
    beam(m, (0.55, 1.42, -2.75), (0.0, 1.5, -2.75), 0.09, 0.09, DARK, "cloth", up=UP, bevel=0.012)
    prof = [v3(0.2 * math.cos(a), 1.72 + 0.17 * math.sin(a), 0) for a in np.linspace(math.pi * 1.0, math.pi * 2.0, 9)]
    for o, inn in ((0.0, False), (0.02, True)):
        rows = [[p * v3(1 - o * 4, 1, 1) + v3(0, o, z) for p in prof] for z in (-3.35, -2.15)]
        loft(m, rows, "steel_dark" if inn else SHIP, "cloth", smooth=True, close=False, flip=inn)
    for z in (-3.3, -2.75, -2.2):
        curve_tube(m, [p * v3(1.04, 1, 1) + v3(0, -0.01, z) for p in prof], 0.024, DARK, "cloth", sides=4)
    shell(m, (0, 1.72, -2.72), (0, 0, 1), sides=14)
    crane = [(-1.75, 0.68, -1.45), (-1.75, 2.9, -1.45), (-1.68, 3.35, -1.62), (-1.35, 3.6, -1.95), (-0.75, 3.66, -2.45)]
    curve_tube(m, crane, 0.065, SHIP, "cloth", sides=8, r_end=0.045)
    beam(m, (-1.75, 2.35, -1.45), (-1.3, 3.55, -2.0), 0.04, 0.04, DARK, "cloth", bevel=0)
    S.disc_wheel(m, (-0.72, 3.55, -2.48), (0.75, 0, 0.6), 0.12, 0.05, "iron", sides=10)
    rod(m, (-0.72, 3.45, -2.48), (-0.72, 2.75, -2.48), 0.012, "steel_dark", sides=4)
    curve_tube(m, [(-0.72, 2.76, -2.48), (-0.78, 2.62, -2.48), (-0.72, 2.52, -2.48), (-0.65, 2.6, -2.48)], 0.022, "iron", sides=5, r_end=0.012)
    m.rbox((-1.75, 1.5, -1.62), (0.26, 0.3, 0.24), DARK, 0, "cloth", bevel=0.03)
    handwheel(m, (-1.93, 1.5, -1.62), (-1, 0, 0), 0.17, "iron", 3)
    # --- barrel: cradle with trunnions, recoil cylinders, elevating arc, sights (turns about x)
    c = local_geo(trun)
    c.push(None, trun)
    lathe(c, (0, 0, 0), [(0.46, -1.05), (0.55, -1.0), (0.55, -0.72), (0.52, -0.66), (0.52, 0.95), (0.55, 1.0), (0.55, 1.22), (0.46, 1.28), (0.41, 1.28)], SHIP, "cloth", sides=24, axis=(0, 0, 1), crease=35)
    lathe(c, (0, 0, 0), [(0.2, -0.8), (0.2, 0.8)], "steel_dark", "metal", sides=16, axis=(1, 0, 0))
    for x, y, r, z0, z1 in ((-0.27, -0.62, 0.15, -1.15, 1.75), (0.27, -0.62, 0.15, -1.15, 1.75), (0.0, 0.66, 0.17, -0.95, 2.05)):
        lathe(c, (x, y, 0), [(0.0, z0 - 0.02), (r * 0.8, z0), (r, z0 + 0.05), (r, z1 - 0.25), (r * 1.15, z1 - 0.22), (r * 1.15, z1 - 0.04), (r * 0.8, z1), (0.0, z1 + 0.01)], LIGHT if y > 0 else SHIP, "cloth", sides=14, axis=(0, 0, 1))
        for z in (-0.86, 1.1):
            c.rbox((x, y * 0.86, z), (0.3, 0.3, 0.2), DARK, 0, "cloth", bevel=0.03)
    for s in (-1, 1):                                                                       # elevating arc under the cradle
        arc = [v3(s * 0.5, -1.05 * math.cos(a), 1.05 * math.sin(a) * -1) for a in np.linspace(-0.55, 0.75, 10)]
        rows = [[p + normalize(v3(0, p[1], p[2])) * k + v3(x, 0, 0) for x, k in ((-0.05, -0.08), (0.05, -0.08), (0.05, 0.06), (-0.05, 0.06))] for p in arc]
        loft(c, rows, "steel_dark", "metal", smooth=False, close=True, cap0=True, cap1=True)
        for a in np.linspace(-0.5, 0.7, 14):
            d = v3(0, -math.cos(a), -math.sin(a))
            qbox(c, v3(s * 0.5, 0, 0) + d * 1.13, (0.1, 0.07, 0.055), "steel_dark", "metal", "xXyYzZ", rot=rot_x(a))
        for a in (arc[0], arc[-1]):
            beam(c, v3(s * 0.5, 0, 0) + normalize(a - v3(s * 0.5, 0, 0)) * 0.45, a, 0.08, 0.12, DARK, "cloth", up=(1, 0, 0), bevel=0.01)
    for s in (-1, 1):                                                                        # telescopes at the layers' eyes
        rod(c, (s * 1.12, 0.12, -0.45), (s * 1.12, 0.12, 0.62), 0.055, "bronze", sides=10, caps=True)
        rod(c, (s * 1.12, 0.12, -0.62), (s * 1.12, 0.12, -0.42), 0.04, "black", "cloth", sides=10, caps=True)
        beam(c, (s * 0.8, 0.0, 0.0), (s * 1.12, 0.08, 0.0), 0.05, 0.07, "steel_dark", "cloth", up=UP, bevel=0.01)
    c.pop()
    # --- tube: slides back along the cradle; breech with its screw, lever and tray lip; bands towards the muzzle
    t = local_geo(trun)
    t.push(None, trun)
    L = 6.35
    lathe(t, (0, 0, 0), [(0.42, -1.45), (0.44, -1.4), (0.44, 1.75), (0.41, 1.8), (0.385, 1.95), (0.33, 3.9), (0.3, 3.95), (0.225, L - 0.62), (0.225, L - 0.5), (0.285, L - 0.36), (0.285, L - 0.03), (0.26, L), (0.125, L), (0.118, L - 0.12), (0.118, L - 1.1), (0.0, L - 1.1)],
          "steel_ship_dk", "cloth", sides=26, axis=(0, 0, 1), crease=35, colors=["steel_ship_dk"] * 11 + ["steel_dark", "black", "black", "black"])
    for z in (4.5, 4.72, 4.94):
        lathe(t, (0, 0, 0), [(0.33 - (z - 3.95) * 0.0425 - 0.028, z), (0.33 - (z - 3.95) * 0.0425 - 0.031, z + 0.09)], "steel_white", "cloth", sides=26, axis=(0, 0, 1))
    ring = fillet_poly([(-0.56, -0.52), (0.56, -0.52), (0.56, 0.52), (-0.56, 0.52)], 0.2, 4)
    loft(t, [[v3(p[0] * k, p[1] * k, z) for p in ring] for z, k in ((-2.12, 0.94), (-2.08, 1.0), (-1.45, 1.0), (-1.38, 0.9))], SHIP, "cloth", smooth=True, crease=35, cap1=True)
    pts = [v3(p[0] * 0.94, p[1] * 0.94, -2.12) for p in ring]
    hole = [v3(0.27 * math.cos(math.atan2(p[1], p[0])), 0.27 * math.sin(math.atan2(p[1], p[0])), -2.12) for p in pts]
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        oriented(t, [pts[i], pts[j], hole[j], hole[i]], (0, 0, -1), SHIP)
    lathe(t, (0, 0, 0), [(0.27, 2.12), (0.27, 2.16), (0.25, 2.2), (0.19, 2.22), (0.19, 2.3), (0.08, 2.32), (0.08, 2.4), (0.0, 2.41)], "steel_dark", "metal", sides=20, axis=(0, 0, -1), colors=["bronze", "steel_dark", "steel_dark", "steel_dark", "bronze", "steel_dark", "steel_dark"])
    beam(t, (0.05, 0.05, -2.3), (0.42, 0.34, -2.3), 0.05, 0.05, "bronze", "metal", up=(0, 0, 1), bevel=0.01)
    t.sphere((0.44, 0.355, -2.3), (0.05, 0.05, 0.05), "bronze", 0, "metal", n=6) if False else lathe(t, (0.44, 0.355, -2.34), [(0.0, 0.0), (0.045, 0.02), (0.045, 0.08), (0.0, 0.1)], "bronze", "metal", sides=8, axis=(0, 0, 1))
    t.rbox((0.5, 0.0, -2.17), (0.18, 0.42, 0.14), DARK, 0, "cloth", bevel=0.03)
    for y in (-0.13, 0.13):
        beam(t, (0.5, y, -2.2), (0.12, y * 0.6, -2.28), 0.05, 0.07, DARK, "cloth", up=UP, bevel=0.01)
    for x in (-0.27, 0.27):                                                                   # piston rods of the recoil cylinders
        rod(t, (x, -0.62, -1.95), (x, -0.62, -1.0), 0.05, "steel", "metal", sides=8, caps=True)
        t.rbox((x, -0.55, -1.8), (0.22, 0.34, 0.24), DARK, 0, "cloth", bevel=0.03)
    t.pop()

    for s in (-1, 1):
        for x, y, L_ in ((0.8, 1.5, 0.6), (1.35, 2.3, 0.8), (0.75, 3.1, 0.7), (1.45, 1.2, 0.35)):
            soft_streak(m, (s * x, y, zf(x, y) - 0.02), (1, 0, 0), n if s > 0 else (-n[0], n[1], n[2]), 0.12, L_, LIGHT, 0.7, lift=0.03)
    save("coast_gun", [("base", b, (0, 0, 0), []),
                       ("mount", m, (0, 0, 0), [("barrel", c, trun, [("tube", t, trun, [("muzzle", None, trun + v3(0, 0, L), [])])])])],
         ((0, 0.35, 0), (4.2, 0.7, 4.2)), ((0, 1.9, 0.4), (3.4, 2.6, 2.4)), ((0, 1.2, -2.0), (1.6, 1.4, 1.4)),
         shade=dict(voxel=0.06, reach=1.6, floor=0.42, strength=0.95, mottle=0.14))


def bend_in(g, tmp, r, a, y):
    """Lays flat lettering (x right, y up) on the inside of a round wall, its middle at angle a (0 = +z) and height y."""
    for mat, mm in tmp.mats.items():
        for k in range(0, len(mm["pos"]), 3):
            pts = [v3(r * math.sin(a - p[0] / r), y + p[1], r * math.cos(a - p[0] / r)) for p in mm["pos"][k:k + 3]]
            c = sum(pts) / 3
            g._oriented(pts, v3(-c[0], 0, -c[2]), "black", 0, mat)


def ring_pts(r, a0, a1, n, y=0.0):
    return [v3(r * math.sin(a), y, r * math.cos(a)) for a in np.linspace(a0, a1, n)]


@tessellation(0.08, 20)
def gun_pit():
    """The emplacement: a ring wall of concrete with a coping, open at the back, steps up to the parapet, steel lockers for the
    ready-use shells let into the wall, bearings painted round it, a paved floor with a drain."""
    g = Geo()
    rng = random.Random(43)
    R, r0 = 6.5, 5.3
    gap = math.asin(2.62 / 6.2)
    a1 = math.pi - gap
    n = 40
    prof = [(r0, 0.0, "concrete"), (r0, 0.56, "steel_white"), (r0, 0.8, "concrete"), (r0, 0.86, "concrete_light"), (r0 - 0.06, 0.88, "concrete_light"), (r0 - 0.06, 0.98, "concrete_light"), (r0 - 0.03, 1.0, "concrete_light"),
            (R - 0.09, 1.0, "concrete_light"), (R - 0.06, 0.98, "concrete_light"), (R - 0.06, 0.86, "concrete"), (R - 0.14, 0.84, "concrete"), (R, 0.0, None)]
    rows = [ring_pts(r, -a1, a1, n, y) for r, y, _ in prof]
    for i in range(len(rows) - 1):
        loft(g, rows[i:i + 2], prof[i][2], "stone", smooth=True, close=False, crease=40, flip=True)
    for e in (0, -1):                                                              # ends, hidden behind the piers
        ends = [rw[e] for rw in rows]
        c = sum(ends) / len(ends)
        for p, q in zip(ends, ends[1:]):
            oriented(g, [c, p, q], (ends[0] - rows[0][1 if e == 0 else -2]), "concrete", "stone")
    # painted band: ticks and bearings
    for k in range(-15, 16):
        a = math.radians(k * 10)
        if abs(a) > a1 - 0.12:
            continue
        d = v3(math.sin(a), 0, math.cos(a))
        t = np.cross(UP, d)
        big = k % 3 == 0
        hh = 0.2 if big else 0.1
        oriented(g, [d * (r0 - 0.012) + t * s * 0.025 + v3(0, y, 0) for s, y in ((-1, 0.8), (1, 0.8), (1, 0.8 - hh), (-1, 0.8 - hh))], -d, "black", "cloth")
        if big:
            tx = Geo()
            lettering(tx, str((k * 10) % 360), 0, 0, 0, 0.6, 0.17, "black", "cloth")
            bend_in(g, S.cut(tx, 2), r0 - 0.014, a + 0.055, 0.67)
    # piers at the opening, with warning stripes
    for s in (-1, 1):
        a = s * (a1 + 0.02)
        d = v3(math.sin(a), 0, math.cos(a))
        c = d * (R + r0) / 2
        Rm = np.column_stack([np.cross(UP, d), UP, d])
        g.rbox(c + v3(0, 0.62, 0), (0.62, 1.24, R - r0 + 0.12), "concrete", 0, "stone", bevel=0.05, rot=Rm)
        g.rbox(c + v3(0, 1.27, 0), (0.72, 0.1, R - r0 + 0.22), "concrete_light", 0, "stone", bevel=0.03, rot=Rm)
        t = np.cross(UP, d) * s
        f = c + t * 0.312
        hw = (R - r0 + 0.12) / 2 - 0.06
        for k in range(5):
            y0, y1 = 0.12 + k * 0.21, 0.12 + (k + 1) * 0.21
            col = "yellow" if k % 2 == 0 else "black"
            oriented(g, [f + d * -hw + v3(0, y0, 0) + t * 0.006, f + d * hw + v3(0, y0 + 0.0, 0) + t * 0.006, f + d * hw + v3(0, y1, 0) + t * 0.006, f + d * -hw + v3(0, y1, 0) + t * 0.006], t, col, "cloth")
    # lockers with double doors, one open with shells in it
    for k, deg in enumerate((-112, -62, 62, 112)):
        a = math.radians(deg)
        d = v3(math.sin(a), 0, math.cos(a))
        with frame(g, d * (r0 - 0.005), np.cross(UP, -d), -d):
            bbox(g, (0, 0.3, 0.02), (1.5, 0.62, 0.1), DARK, "cloth", 0.02, "ZxXyY")
            if k == 1:
                qbox(g, (0, 0.3, 0.073), (1.24, 0.46, 0.006), "black", "cloth", "Z")
                for i in range(4):
                    lathe(g, (-0.45 + i * 0.3, 0.2, 0.08), [(0.115, 0.0), (0.12, 0.01), (0.1, 0.03), (0.0, 0.035)], "bronze", "metal", sides=12, axis=(0, 0, 1))
                for i in range(3):
                    lathe(g, (-0.3 + i * 0.3, 0.41, 0.08), [(0.115, 0.0), (0.12, 0.01), (0.1, 0.03), (0.0, 0.035)], "steel_ship", "cloth", sides=12, axis=(0, 0, 1))
                for sx in (-1, 1):
                    g.push(rot_y(-sx * 1.95), v3(sx * 0.66, 0.3, 0.09))
                    bbox(g, (-sx * 0.31, 0, 0), (0.62, 0.5, 0.035), SHIP, "cloth", 0.012, "xXyYzZ")
                    g.pop()
            else:
                for sx in (-1, 1):
                    bbox(g, (sx * 0.32, 0.3, 0.085), (0.61, 0.5, 0.04), SHIP, "cloth", 0.012, "xXyYZ")
                    qbox(g, (sx * 0.09, 0.3, 0.12), (0.04, 0.22, 0.05), "steel_dark", "cloth")
                    for y in (0.14, 0.46):
                        qbox(g, (sx * 0.55, y, 0.115), (0.2, 0.05, 0.02), DARK, "cloth", "ZyYxX")
                oriented(g, [(-0.45, 0.3, 0.108), (-0.34, 0.41, 0.108), (-0.23, 0.3, 0.108), (-0.34, 0.19, 0.108)], (0, 0, 1), "yellow", "cloth")
    # steps up to the parapet
    for s in (-1, 1):
        a = s * math.radians(142)
        d = v3(math.sin(a), 0, math.cos(a))
        Rm = np.column_stack([np.cross(UP, d), UP, d])
        for i in range(3):
            h = 0.25 * (i + 1)
            g.rbox(d * (r0 - 0.9 + i * 0.3 + 0.15) + v3(0, h / 2, 0), (1.0, h, 0.32), "concrete_light" if i % 2 else "concrete", 0, "stone", bevel=0.025, rot=Rm)
    # floor: paving in rings, a painted circle, a drain, oil under the gun
    fl = [(0.0, 5.32)]
    for i, (ra, rb) in enumerate(((0.0, 1.8), (1.8, 3.4), (3.4, 5.32))):
        m = (8, 16, 24)[i]
        for k in range(m):
            t0, t1 = 2 * math.pi * k / m, 2 * math.pi * (k + 1) / m
            e = 0.012
            pts = []
            for rr, tt in ((ra + e, t0), (rb - e, t0), (rb - e, (t0 + t1) / 2), (rb - e, t1), (ra + e, t1)):
                off = e / max(rr, 0.2)
                tt = tt + off if tt == t0 else (tt - off if tt == t1 else tt)
                pts.append(v3(rr * math.sin(tt), 0.045 + rng.uniform(-0.004, 0.004), rr * math.cos(tt)))
            a = len(g.mats["stone"]["pos"])
            oriented(g, pts, UP, rng.choice(("concrete", "concrete", "concrete_light")), "stone")
            worn(g, "stone", a, rng.uniform(0.8, 1.0))
    oriented(g, ring_pts(5.33, 0, 2 * math.pi, 25, 0.03)[:-1], UP, "concrete_dark", "stone")
    for k in range(48):
        t0, t1 = 2 * math.pi * k / 48, 2 * math.pi * (k + 1) / 48
        if k % 12 < 11:
            oriented(g, [v3(rr * math.sin(t), 0.056, rr * math.cos(t)) for rr, t in ((4.3, t0), (4.42, t0), (4.42, t1), (4.3, t1))], UP, "steel_white", "cloth")
    for k in range(9):
        qbox(g, (-1.92 + k * 0.48, 0.055, -4.8), (0.44, 0.03, 0.26), "iron", "metal", "YxXzZ")
        for j in range(4):
            qbox(g, (-1.92 + k * 0.48 - 0.15 + j * 0.1, 0.072, -4.8), (0.04, 0.004, 0.2), "black", "cloth", "Y")
    for s in (-1, 1):                                                                       # run-off from the coping
        for _ in range(9):
            a = s * rng.uniform(0.1, a1 - 0.2)
            d = v3(math.sin(a), 0, math.cos(a))
            soft_streak(g, d * (R - 0.13) + v3(0, 0.82, 0), np.cross(UP, d), d + v3(0, 0.15, 0), rng.uniform(0.2, 0.6), rng.uniform(0.4, 0.75), "concrete", rng.uniform(0.3, 0.6), target=(60, 58, 50), lift=0.03, mat="stone")
    boxes = []
    m = 12
    for k in range(m):
        a = -a1 + 2 * a1 * (k + 0.5) / m
        L = 2 * a1 * 5.9 / m
        c, sn = abs(math.cos(a)), abs(math.sin(a))
        boxes.append(((5.9 * math.sin(a), 0.5, 5.9 * math.cos(a)), (min(1.2 * sn + L * c, 2.3) * 0.86, 1.0, min(1.2 * c + L * sn, 2.3) * 0.86)))
    for s in (-1, 1):
        a = s * a1
        boxes.append(((5.9 * math.sin(a), 0.62, 5.9 * math.cos(a)), (1.1, 1.24, 1.1)))
        a = s * math.radians(142)
        boxes.append((((r0 - 0.45) * math.sin(a), 0.19, (r0 - 0.45) * math.cos(a)), (1.1, 0.38, 1.1)))
    save("gun_pit", g, *boxes, shade=dict(voxel=0.1, reach=2.0, floor=0.5, strength=0.8, mottle=0.16))


# ---------------------------------------------------------------------------
# the drawbridge to Battery Point
# ---------------------------------------------------------------------------

RACK_R = 3.4


def lattice(g, a0, a1, w0, w1, n, col, leg=0.16, lace=0.09, mat="cloth", seed=1):
    """A square lattice mast from a0 to a1, w0 / w1 (x, z) wide at foot and head: four angle-iron legs, struts and crossed
    diagonals on every side, gusset plates with rivets."""
    a0, a1 = v3(a0), v3(a1)
    w0, w1 = np.array(w0, float) / 2, np.array(w1, float) / 2

    def corner(t, sx, sz):
        w = w0 + (w1 - w0) * t
        c = a0 + (a1 - a0) * t
        return c + v3(sx * w[0], 0, sz * w[1])
    cs = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for sx, sz in cs:
        p, q = corner(0, sx, sz), corner(1, sx, sz)
        for (dx, dz), face in (((leg, 0.03), 0), ((0.03, leg), 1)):
            o = v3(-sx * dx / 2, 0, -sz * 0.015) if face == 0 else v3(-sx * 0.015, 0, -sz * dz / 2)
            beam(g, p + o, q + o, dx, dz, col, mat, up=(0, 0, 1), bevel=0, faces="xXyY")
    for i in range(4):
        s0, s1 = cs[i], cs[(i + 1) % 4]
        out = v3((s0[0] + s1[0]) / 2, 0, (s0[1] + s1[1]) / 2)
        for k in range(n):
            t0, t1 = k / n, (k + 1) / n
            p0, p1, q0, q1 = corner(t0, *s0), corner(t1, *s0), corner(t0, *s1), corner(t1, *s1)
            o = -out * 0.02
            beam(g, p1 + o, q1 + o, 0.03, lace, col, mat, up=UP, bevel=0, faces="xXyYzZ")
            beam(g, p0 + o, q1 + o, 0.02, lace * 0.8, col, mat, up=UP, bevel=0, faces="xXyY")
            beam(g, q0 + o * 2, p1 + o * 2, 0.02, lace * 0.8, col, mat, up=UP, bevel=0, faces="xXyY")
            u = normalize(q1 - p1)
            for e, sg in ((p1, 1), (q1, -1)):
                c = e + u * sg * 0.17 + out * 0.012
                R = np.column_stack([u, UP, out])
                R[:, 2] = np.cross(R[:, 0], R[:, 1])
                qbox(g, c, (0.26, 0.3, 0.012), col, mat, "zZxXyY", rot=R)
                rivets(g, [c + u * dx + v3(0, dy, 0) + out * 0.008 for dx in (-0.07, 0.07) for dy in (-0.09, 0.09)], out, "steel_dark", 0.02, mat)
    return corner


@tessellation(0.06, 24)
def drawbridge_frame():
    """The gate of the drawbridge: two riveted lattice towers with a cross girder over the roadway, the counterweights hanging
    in them, cable wheels on top, the pinions that drive the racks of the leaf, the bridge master's cabin on the right."""
    g = Geo()
    rng = random.Random(44)
    C = "steel_ship"
    H = 11.0
    X = 5.85
    for s in (-1, 1):
        g.rbox((s * X, 0.3, 1.2), (1.9, 0.6, 3.1), "granite", 0, "stone", bevel=0.06)
        g.rbox((s * X, 0.64, 1.2), (1.6, 0.1, 2.8), "concrete_light", 0, "stone", bevel=0.03)
        lattice(g, (s * X, 0.68, 1.2), (s * X, H, 1.2), (1.35, 2.5), (1.1, 1.7), 4, C, 0.17, 0.09)
        for dx in (-0.62, 0.62):                                                         # shoes with their bolts
            for dz in (-1.2, 1.2):
                g.rbox((s * X + dx * 0.98, 0.75, 1.2 + dz * 0.98), (0.34, 0.13, 0.34), DARK, 0, "cloth", bevel=0.03)
        # counterweight in its guides, on two cables from the wheel
        yc = 5.4
        for k in range(4):
            a = len(g.mats["cloth"]["pos"])
            g.rbox((s * X, yc + k * 0.36, 1.2), (0.86, 0.34, 1.25), "steel_ship_dk", 0, "cloth", bevel=0.05)
            worn(g, "cloth", a, rng.uniform(0.75, 1.0), rng.uniform(0.0, 0.5), "steel_ship_dk")
        for dz in (-0.7, 0.7):
            beam(g, (s * X, 0.7, 1.2 + dz), (s * X, H - 0.2, 1.2 + dz), 0.09, 0.06, "steel_dark", "cloth", up=(0, 0, 1), bevel=0)
        for dx in (-0.14, 0.14):
            rod(g, (s * X + dx, yc + 1.4, 1.2 + 0.32), (s * X + dx, H + 0.75, 1.2 + 0.32), 0.022, "steel_dark", sides=5)
            rod(g, (s * X + dx, 1.35, -0.12), (s * X + dx, H + 0.75, 1.2 - 0.98 + 0.3), 0.022, "steel_dark", sides=5)
        # head platform, cable wheel with spokes, its bearings, a little roof
        g.rbox((s * X, H + 0.06, 1.0), (1.7, 0.12, 2.6), DARK, 0, "cloth", bevel=0.02)
        wc = v3(s * X, H + 0.98, 0.87)
        for dx in (-0.14, 0.14):
            torus(g, wc + v3(dx, 0, 0), (1, 0, 0), 0.7, 0.065, "iron", "metal", seg=24, sides=6)
        S.lathe(g, wc, [(0.62, -0.2), (0.7, -0.2), (0.7, 0.2), (0.62, 0.2), (0.62, -0.2)], "iron", "metal", sides=24, axis=(1, 0, 0), crease=30)
        for k in range(6):
            a = math.pi * k / 3
            beam(g, wc, wc + v3(0, math.cos(a), math.sin(a)) * 0.64, 0.1, 0.07, "iron", "metal", up=(1, 0, 0), bevel=0)
        S.lathe(g, wc, [(0.0, -0.42), (0.1, -0.42), (0.1, -0.2), (0.17, -0.18), (0.17, 0.18), (0.1, 0.2), (0.1, 0.42), (0.0, 0.42)], "steel_dark", "metal", sides=12, axis=(1, 0, 0))
        for dx in (-0.36, 0.36):
            pts = [(wc[2] - 0.45, H + 0.12), (wc[2] + 0.45, H + 0.12), (wc[2] + 0.16, H + 1.14), (wc[2] - 0.16, H + 1.14)]
            with side_frame(g, s * X + dx - 0.045):
                extrude(g, [tuple(p) for p in fillet_poly(pts, [0.02, 0.02, 0.12, 0.12], 3)], 0.0, 0.09, C, "cloth")
        rails(g, [(s * (X - 0.8), H + 0.12, -0.25), (s * (X + 0.8), H + 0.12, -0.25), (s * (X + 0.8), H + 0.12, 2.25), (s * (X - 0.8), H + 0.12, 2.25)], h=0.95, step=1.3, col=LIGHT, wires=1, r=0.024, closed=True)
        ladder(g, s * (X + 0.7), 1.2, 0.7, H + 0.9, (s, 0, 0), 0.44, "steel_dark", cage_from=2.6 if s < 0 else None, standoff=0.12)
        # the pinion that turns the leaf's rack, on a bracket at the hinge line, its gear train and shaft
        py = RACK_R + 0.12 + 0.34
        for dz in (-0.0, 0.0):
            pass
        px = s * 4.86
        pc = v3(px, py, -1.0)
        S.lathe(g, pc, [(0.0, -0.17), (0.3, -0.17), (0.3, 0.17), (0.0, 0.17)], "steel_dark", "metal", sides=14, axis=(1, 0, 0), crease=30)
        for k in range(12):
            a = 2 * math.pi * k / 12
            qbox(g, pc + v3(0, math.cos(a), math.sin(a)) * 0.34, (0.3, 0.1, 0.08), "steel_dark", "metal", "xXyYzZ", rot=rot_x(a))
        rod(g, (s * 4.62, py, -1.0), (s * (X + 0.4), py, -1.0), 0.08, "steel_dark", "metal", sides=10, caps=True)
        for dx in (0.42, 1.35):
            beam(g, (s * (4.86 + dx), py - 0.12, -1.15), (s * (4.86 + dx), py - 0.3, 0.05), 0.12, 0.3, C, "cloth", up=UP, bevel=0.01)
            beam(g, (s * (4.86 + dx), py - 0.3, -0.95), (s * (4.86 + dx), 1.9, 0.02), 0.1, 0.12, C, "cloth", up=(0, 0, 1), bevel=0.01)
            g.rbox((s * (4.86 + dx), py, -1.0), (0.14, 0.3, 0.36), DARK, 0, "cloth", bevel=0.04)
        gc = v3(s * (X + 0.16), py, -1.0)                                                        # big gear beside the tower
        S.lathe(g, gc, [(0.46, -0.07), (0.56, -0.07), (0.56, 0.07), (0.46, 0.07), (0.46, -0.07)], "iron", "metal", sides=24, axis=(1, 0, 0), crease=30)
        for k in range(24):
            a = 2 * math.pi * k / 24
            qbox(g, gc + v3(0, math.cos(a), math.sin(a)) * 0.585, (0.13, 0.06, 0.07), "iron", "metal", "xXyYzZ", rot=rot_x(a))
        for k in range(4):
            a = math.pi * k / 4
            beam(g, gc - v3(0, math.cos(a), math.sin(a)) * 0.48, gc + v3(0, math.cos(a), math.sin(a)) * 0.48, 0.07, 0.08, "iron", "metal", up=(1, 0, 0), bevel=0)
        # steel wearing plates where the heel of the leaf turns
        qbox(g, (s * 4.86, 0.03, 0.8), (0.52, 0.04, 3.4), DARK, "cloth", "YxXzZ")
        g.rbox((s * 4.42, 0.02, -0.72), (0.5, 0.36, 0.5), "steel_dark", 0, "cloth", bevel=0.05)
        # red and white lamp on the tower, facing the road
        g.rbox((s * (X - 0.62), 3.4, 2.52), (0.42, 0.62, 0.22), "black", 0, "cloth", bevel=0.04)
        for dy, col in ((0.14, "glow_red"), (-0.14, "cream")):
            S.lathe(g, (s * (X - 0.62), 3.4 + dy, 2.63), [(0.12, 0.0), (0.13, 0.05), (0.1, 0.06), (0.0, 0.08)], "black", "cloth", sides=12, axis=(0, 0, 1), colors=["black", "black", col if col != "glow_red" else "red"])
    # cross girder: two booms with lacing, a walkway on top
    for z in (0.55, 1.85):
        for y in (H - 1.0, H - 0.06):
            beam(g, (-X + 0.5, y, z), (X - 0.5, y, z), 0.2, 0.14, C, "cloth", up=UP, bevel=0.01)
        m = 8
        for k in range(m):
            x0, x1 = -X + 0.7 + (2 * X - 1.4) * k / m, -X + 0.7 + (2 * X - 1.4) * (k + 1) / m
            y0, y1 = (H - 0.95, H - 0.12) if k % 2 else (H - 0.12, H - 0.95)
            beam(g, (x0, y0, z), (x1, y1, z), 0.05, 0.12, C, "cloth", up=(0, 0, 1), bevel=0)
            beam(g, (x1, H - 0.95, z), (x1, H - 0.12, z), 0.05, 0.09, C, "cloth", up=(0, 0, 1), bevel=0)
    for k in range(18):
        x = -X + 0.95 + (2 * X - 1.9) * k / 17
        plank(g, (x, H + 0.03, 0.5), (x, H + 0.03, 1.9), 0.52, 0.04, "wood_deck", up=UP)
    rails(g, [(-X + 0.85, H + 0.05, 0.5), (X - 0.85, H + 0.05, 0.5)], h=1.0, step=1.8, col=LIGHT, wires=1, r=0.024)
    rails(g, [(-X + 0.85, H + 0.05, 1.9), (X - 0.85, H + 0.05, 1.9)], h=1.0, step=1.8, col=LIGHT, wires=1, r=0.024)
    # height board
    g.rbox((0, H - 0.52, 1.95), (3.0, 0.62, 0.08), "black", 0, "cloth", bevel=0.02)
    with frame(g, (0, H - 0.52, 1.995), (1, 0, 0), (0, 0, 1)):
        lettering(g, "BATTERY POINT", 0, 0, 0, 2.8, 0.34, "cream", "cloth")
    # the bridge master's cabin: timber on a steel bracket, windows all round, a stair up to it
    cx, cy, cz = X + 2.05, 4.1, 1.15
    for z in (0.1, 2.2):
        beam(g, (X + 0.5, cy - 0.12, z), (cx + 1.25, cy - 0.12, z), 0.14, 0.2, C, "cloth", up=UP, bevel=0.01)
        beam(g, (X + 0.62, 2.0, z), (cx + 0.95, cy - 0.2, z), 0.12, 0.12, C, "cloth", up=(0, 0, 1), bevel=0.01)
    g.rbox((cx, cy, cz), (2.75, 0.12, 2.75), DARK, 0, "cloth", bevel=0.02)
    w = 2.2
    for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        g.rbox((cx + sx * w / 2, cy + 1.2, cz + sz * w / 2), (0.16, 2.3, 0.16), "wood_white", 0, "cloth", bevel=0.02)
    for right, nrm in (((1, 0, 0), (0, 0, 1)), ((-1, 0, 0), (0, 0, -1)), ((0, 0, -1), (1, 0, 0)), ((0, 0, 1), (-1, 0, 0))):
        with frame(g, v3(cx, cy, cz) + v3(nrm) * w / 2, right, nrm):
            for k in range(7):
                a = len(g.mats["cloth"]["pos"])
                bbox(g, (-w / 2 + 0.22 + k * 0.293, 0.58, 0), (0.285, 1.04, 0.05), "wood_green", "cloth", 0.008, "ZxXyY")
                worn(g, "cloth", a, rng.uniform(0.82, 1.0))
            bbox(g, (0, 1.13, 0.03), (w, 0.07, 0.16), "wood_white", "cloth", 0.015, "ZxXyY")
            bbox(g, (0, 2.24, 0.0), (w, 0.2, 0.1), "wood_white", "cloth", 0.015, "ZxXyY")
            qbox(g, (0, 1.65, -0.02), (w - 0.1, 1.0, 0.01), "window", "metal", "Z")
            for x in (-0.68, 0.0, 0.68):
                bbox(g, (x, 1.65, 0.0), (0.07, 1.0, 0.07), "wood_white", "cloth", 0.01, "ZxX")
            bbox(g, (0, 1.72, 0.0), (w - 0.1, 0.045, 0.05), "wood_white", "cloth", 0.008, "ZyY")
    P.hip_roof(g, cx, cz, 2.75, 2.75, cy + 2.36, 0.75) if False else None
    ro = [(cx - 1.42, cz - 1.42), (cx + 1.42, cz - 1.42), (cx + 1.42, cz + 1.42), (cx - 1.42, cz + 1.42)]
    e = [v3(x, cy + 2.36, z) for x, z in ro]
    loft(g, [[p - v3(0, 0.07, 0) for p in e], e], "wood_white", "cloth", smooth=False)
    ap = v3(cx, cy + 3.15, cz)
    for i in range(4):
        p, q = e[i], e[(i + 1) % 4]
        oriented(g, [p, q, ap], (p + q) / 2 - v3(cx, cy + 1.0, cz), "slate", "stone")
        oriented(g, [p - v3(0, 0.07, 0), q - v3(0, 0.07, 0), v3(cx, cy + 2.29, cz)], (0, -1, 0), "wood_white")
    S.lathe(g, ap - v3(0, 0.1, 0), [(0.12, 0.0), (0.09, 0.18), (0.04, 0.24), (0.05, 0.4), (0.0, 0.5)], "zinc", "metal", sides=8)
    curve_tube(g, [(cx + 0.7, cy + 2.4, cz - 0.6), (cx + 0.7, cy + 3.5, cz - 0.6)], 0.08, "rust_dark", "cloth", sides=8)
    S.lathe(g, (cx + 0.7, cy + 3.5, cz - 0.6), [(0.08, 0.0), (0.15, 0.05), (0.0, 0.18)], "rust_dark", "cloth", sides=8)
    rails(g, [(cx + 1.3, cy + 0.06, cz - 1.3), (cx + 1.3, cy + 0.06, cz + 1.3)], h=0.95, step=1.3, col=LIGHT, wires=1, r=0.024)
    S.ship_ladder(g, (cx + 0.3, 0.0, cz + 4.4), (cx + 0.3, cy + 0.06, cz + 1.35), 0.8, DARK)
    for sx in (-0.42, 0.42):
        rod(g, (cx + 0.3 + sx, 2.0, cz + 2.9), (cx + 0.3 + sx, 0.0, cz + 2.9), 0.05, C, "cloth", sides=6)

    save("drawbridge_frame", g, ((-X, 2.0, 1.2), (1.6, 4.0, 2.9)), ((X, 2.0, 1.2), (1.6, 4.0, 2.9)), ((cx + 0.3, 0.5, cz + 3.9), (0.9, 1.0, 1.0)),
         shade=dict(voxel=0.13, reach=2.4, floor=0.45, strength=0.9, mottle=0.14))


@tessellation(0.08, 24)
def drawbridge_leaf():
    """The leaf: timber deck on steel cross beams between two riveted plate girders, a toothed rack and a counterweight at
    either heel. Origin on the hinge, deck towards -z; positive rotation.x raises it."""
    g = Geo()
    rng = random.Random(45)
    C = "steel_ship"
    L, W = 18.0, 4.32
    # plate girders: web, flanges, stiffeners, rivets; a rounded nose at the free end
    for s in (-1, 1):
        x = s * W
        out = [(0.55, -0.55), (0.55, 0.85), (0.1, 1.24), (-L + 1.3, 1.24), (-L + 0.05, 0.55), (-L + 0.05, -0.5)]
        poly = [tuple(p) for p in fillet_poly(out, [0.1, 0.5, 0.35, 0.8, 0.3, 0.15], 4)]
        with side_frame(g, x - 0.025):
            extrude(g, poly, 0.0, 0.05, C, "cloth")
        ring = [v3(x, p[1], p[0]) for p in poly]
        n = len(ring)
        for i in range(n):                                                                   # flange follows the outline
            a, b = ring[i], ring[(i + 1) % n]
            if np.linalg.norm(b - a) < 0.02:
                continue
            d = normalize(b - a)
            o = normalize(np.cross(d, v3(1, 0, 0)))
            mid = (a + b) / 2
            o = o if o @ (mid - v3(x, 0.3, -L / 2)) > 0 or abs(o[1]) > 0.7 and o[1] * (mid[1] - 0.3) > 0 else -o
            q = [a + v3(sx * 0.17, 0, 0) + o * h for sx, h in ((-1, 0.0), (1, 0.0), (1, 0.035), (-1, 0.035))]
            r = [b + v3(sx * 0.17, 0, 0) + o * h for sx, h in ((-1, 0.0), (1, 0.0), (1, 0.035), (-1, 0.035))]
            for j in range(4):
                k = (j + 1) % 4
                c = (q[j] + q[k]) / 2 - mid
                oriented(g, [q[j], r[j], r[k], q[k]], [-o, v3(1, 0, 0), o, v3(-1, 0, 0)][j], C)
        for k in range(13):
            z = -0.5 - k * 1.4
            top = 1.22 if z > -L + 1.6 else 0.9
            for sx in (-1, 1):
                beam(g, (x + sx * 0.075, -0.52, z), (x + sx * 0.075, top, z), 0.1, 0.05, C, "cloth", up=(0, 0, 1), bevel=0)
                rivets(g, [(x + sx * 0.03, y, z + 0.09) for y in np.linspace(-0.4, top - 0.1, 6)], (sx, 0, 0), DARK, 0.022, "cloth")
        for sx in (-1, 1):
            rivets(g, [(x + sx * 0.03, 1.12, z) for z in np.arange(-L + 1.6, 0.0, 0.35)], (sx, 0, 0), DARK, 0.022, "cloth")
        # rack on a quarter ring about the hinge, spokes, counterweight at its end
        px = s * 4.86
        A = np.radians(np.linspace(4, 98, 22))
        P0 = lambda a, r: v3(px, r * math.sin(a), -r * math.cos(a))
        rows = [[P0(a, r) + v3(dx, 0, 0) for dx, r in ((-0.11, RACK_R - 0.24), (0.11, RACK_R - 0.24), (0.11, RACK_R), (-0.11, RACK_R))] for a in A]
        loft(g, rows, "steel_ship_dk", "cloth", smooth=False, close=True, cap0=True, cap1=True)
        for a in np.radians(np.arange(5.5, 97, 3.4)):
            qbox(g, P0(a, RACK_R + 0.05), (0.2, 0.13, 0.1), "steel_dark", "metal", "xXyYzZ", rot=rot_x(math.pi / 2 - a))
        for deg in (34, 66, 94):
            a = math.radians(deg)
            beam(g, P0(a, 0.2), P0(a, RACK_R - 0.2), 0.14, 0.22, C, "cloth", up=(1, 0, 0), bevel=0.012)
        for a0, a1 in ((34, 66), (66, 94)):
            beam(g, P0(math.radians(a0), 1.9), P0(math.radians(a1), 1.9), 0.08, 0.12, C, "cloth", up=(1, 0, 0), bevel=0)
        S.lathe(g, (px, 0, 0), [(0.0, -0.18), (0.4, -0.18), (0.42, -0.12), (0.42, 0.12), (0.4, 0.18), (0.0, 0.18)], DARK, "cloth", sides=18, axis=(1, 0, 0), crease=30)
        beam(g, (s * 4.2, 0, 0), (s * 5.05, 0, 0), 0.24, 0.24, "steel_dark", "metal", up=UP, bevel=0.05)
        beam(g, (px, 0.05, -0.2), (px, 0.18, -RACK_R + 0.1), 0.14, 0.26, C, "cloth", up=UP, bevel=0.012)
        cw = [P0(math.radians(d), r) for d, r in ((78, 2.95), (96, 3.02), (96, 1.6), (72, 1.6))]
        lo = [p + v3(-0.17, 0, 0) for p in cw]
        hi = [p + v3(0.17, 0, 0) for p in cw]
        a = len(g.mats["cloth"]["pos"])
        loft(g, [lo, hi], "steel_ship_dk", "cloth", smooth=False, cap0=True, cap1=True)
        worn(g, "cloth", a, 0.95, 0.35, "steel_ship_dk")
    # cross beams, stringers, end beam
    for k in range(9):
        z = -0.3 - k * 2.17
        ibeam(g, (-W, -0.36, z), (W, -0.36, z), 0.4, 0.2, 0.03, 0.025, C, UP, "cloth")
        for s in (-1, 1):
            oriented(g, [(s * (W - 0.03), -0.18, z), (s * (W - 0.75), -0.18, z), (s * (W - 0.03), 0.75, z)], (0, 0, 1), C)
            oriented(g, [(s * (W - 0.03), -0.18, z), (s * (W - 0.75), -0.18, z), (s * (W - 0.03), 0.75, z)], (0, 0, -1), C)
    for k in range(8):                                                                          # crossed wind bracing underneath
        z0, z1 = -0.3 - k * 2.17, -0.3 - (k + 1) * 2.17
        for a, b in ((-W, 0.0), (0.0, W)):
            beam(g, (a, -0.53, z0), (b, -0.53, z1), 0.1, 0.02, C, "cloth", up=UP, bevel=0)
            beam(g, (b, -0.55, z0), (a, -0.55, z1), 0.1, 0.02, C, "cloth", up=UP, bevel=0)
    for x in (-3.2, -1.9, -0.65, 0.65, 1.9, 3.2):
        beam(g, (x, -0.13, 0.0), (x, -0.13, -L + 0.1), 0.1, 0.12, "wood_tar", "cloth", up=UP, bevel=0, faces="xXyzZ")
    ibeam(g, (-W, -0.3, -L + 0.14), (W, -0.3, -L + 0.14), 0.5, 0.2, 0.035, 0.03, DARK, UP, "cloth")
    # deck: planks across, two worn wheel tracks, kerbs, a chequered toe plate at each end
    n = 76
    for k in range(n):
        z = -0.25 - (L - 0.55) * (k + 0.5) / n
        a = len(g.mats["cloth"]["pos"])
        e = rng.uniform(-0.02, 0.02)
        plank(g, (-W + 0.2 + e, -0.035 + rng.uniform(-0.005, 0.005), z), (W - 0.2 + e, -0.035 + rng.uniform(-0.005, 0.005), z), (L - 0.55) / n - 0.018, 0.07, "wood_deck", up=UP)
        worn(g, "cloth", a, rng.uniform(0.55, 0.95), rng.uniform(0.0, 0.1))
    for x in (-1.5, 1.5):
        for k in range(3):
            z0, z1 = -0.35 - k * 5.8, -0.35 - (k + 1) * 5.8 + 0.03
            for dx in (-0.24, 0.0, 0.24):
                a = len(g.mats["cloth"]["pos"])
                plank(g, (x + dx, 0.012, z0), (x + dx, 0.012, z1), 0.225, 0.035, "wood_deck", up=UP)
                worn(g, "cloth", a, rng.uniform(0.75, 1.0), 0.05)
    for s in (-1, 1):
        g.rbox((s * (W - 0.36), 0.07, -L / 2), (0.2, 0.18, L - 0.5), "wood_tar", 0, "cloth", bevel=0.03)
        for k in range(9):
            rivets(g, [(s * (W - 0.36), 0.16, -0.8 - k * 2.05)], UP, "steel_dark", 0.035, "cloth")
    for z in (-0.12, -L + 0.12):
        bbox(g, (0, -0.005, z), (2 * W - 0.36, 0.03, 0.42), DARK, "cloth", 0.008, "YyzZ")
        for k in range(28):
            qbox(g, (-W + 0.45 + k * 0.288, 0.014, z), (0.05, 0.012, 0.3), "steel_dark", "cloth", "YzZxX", rot=rot_y(0.5 if k % 2 else -0.5))

    for s in (-1, 1):
        for k in range(14):
            z = -0.9 - k * 1.2 + rng.uniform(-0.3, 0.3)
            for sx in (-1, 1):
                soft_streak(g, (s * W + sx * 0.03, 1.1, z), (0, 0, 1), (sx, 0, 0), rng.uniform(0.12, 0.3), rng.uniform(0.4, 1.0), C, rng.uniform(0.4, 0.9))
    save("drawbridge_leaf", g, ((-W, 0.65, -9.0), (0.4, 1.3, 18.0)), ((W, 0.65, -9.0), (0.4, 1.3, 18.0)),
         shade=dict(voxel=0.12, reach=2.2, floor=0.45, strength=0.9, mottle=0.12))


MODELS = [heavy_shell, shell_rack, shell_trolley, coast_gun, gun_pit, drawbridge_frame, drawbridge_leaf]


def _build(job):
    """One model in a process of its own: (what to print, its collision boxes)."""
    out, name = job
    boxes = []
    S.OUT, S._collide = out, lambda n, *b: boxes.append((n, b))
    S.TRIS.clear()
    fn = next(f for f in S.MODELS + MODELS if f.__name__ == name)
    fn()
    return ", ".join(f"{n}: {t} tris" for n, t in S.TRIS.items()), boxes


def build_all(out, collide, only=None):
    """Every ship and every piece of the docks, several at a time. collide(name, *boxes) takes their collision boxes."""
    names = [f.__name__ for f in S.MODELS + MODELS if only is None or f.__name__ in only]
    with ProcessPoolExecutor(max_workers=min(os.cpu_count() or 2, len(names))) as pool:
        for line, boxes in pool.map(_build, [(out, n) for n in names]):
            print(line, flush=True)
            for n, b in boxes:
                collide(n, *b)
