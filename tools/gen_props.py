"""Static world props: buildings, the Ministry, walls, the dictator statue, street furniture,
vehicles and camp clutter of Kaldor. Everything is built from the primitives of glb.py.

Style: still clean low-poly, but closer to a real 1930s-1970s Eastern-European city: chamfered
edges, framed windows with mullions, sills and lintels, cornices and string courses, plinths,
balconies, drainpipes, roof furniture; props built from their real parts (planks, hoops, slats,
rivets, horns, tyres ...). Hidden faces are skipped where it is cheap to do so (qbox) to keep the
triangle counts of the 126 buildings of the city low.
"""
import json
import math
import os
import random
from contextlib import contextmanager

import numpy as np

from glb import Geo, euler_deg, normalize, v3, write_static

META = {}
UP = (0, 1, 0)


def collide(name, *boxes):
    """Register collision boxes: (center xyz, size xyz)."""
    META[name] = {"boxes": [{"c": [round(float(x), 3) for x in c], "s": [round(float(x), 3) for x in s]}
                            for c, s in boxes]}


# ---------------------------------------------------------------------------
# Geometry helpers (local to the props; glb.py is shared with the characters)
# ---------------------------------------------------------------------------

@contextmanager
def frame(geos, origin, right, normal, up=UP):
    """Local frame for all given Geos: x = right, y = up, z = normal (out of a wall), at origin."""
    if isinstance(geos, Geo):
        geos = [geos]
    R = np.column_stack([v3(right), v3(up), v3(normal)])
    assert np.linalg.det(R) > 0, "frame must be right-handed (right = up x normal)"
    for gg in geos:
        gg.push(R, origin)
    try:
        yield
    finally:
        for gg in geos:
            gg.pop()


_QF = {  # face key -> (axis, sign)
    "X": (0, 1), "x": (0, -1), "Y": (1, 1), "y": (1, -1), "Z": (2, 1), "z": (2, -1),
}


def qbox(g, c, size, color, mat="stone", faces="xXyYzZ", rot=None, colors=None):
    """Box that only emits the listed faces (X=+x, x=-x, Y=+y, ...): skips faces hidden against a wall."""
    c = v3(c)
    h = v3(size) / 2
    R = np.eye(3) if rot is None else np.array(rot)
    for f in faces:
        ax, sg = _QF[f]
        o = [i for i in range(3) if i != ax]
        pts = []
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            p = [0.0, 0.0, 0.0]
            p[ax] = sg * h[ax]
            p[o[0]] = a * h[o[0]]
            p[o[1]] = b * h[o[1]]
            pts.append(R @ v3(p) + c)
        d = [0.0, 0.0, 0.0]
        d[ax] = sg
        g._oriented(pts, R @ v3(d), (colors or {}).get(f, color), 0, mat)


def extrude(g, outline, y0, y1, color, mat="stone", side_color=None):
    """Extrude a star-shaped 2D outline [(x, z), ...] between y0 and y1 (caps fanned from the centroid)."""
    n = len(outline)
    area = sum(outline[i][0] * outline[(i + 1) % n][1] - outline[(i + 1) % n][0] * outline[i][1] for i in range(n))
    cx = sum(p[0] for p in outline) / n
    cz = sum(p[1] for p in outline) / n
    for y, s in ((y1, 1), (y0, -1)):
        for i in range(n):
            j = (i + 1) % n
            g._oriented([v3(cx, y, cz), v3(outline[i][0], y, outline[i][1]), v3(outline[j][0], y, outline[j][1])],
                        v3(0, s, 0), color, 0, mat)
    for i in range(n):
        j = (i + 1) % n
        ex, ez = outline[j][0] - outline[i][0], outline[j][1] - outline[i][1]
        nrm = v3(ez, 0, -ex) if area > 0 else v3(-ez, 0, ex)
        g._oriented([v3(outline[i][0], y0, outline[i][1]), v3(outline[j][0], y0, outline[j][1]),
                     v3(outline[j][0], y1, outline[j][1]), v3(outline[i][0], y1, outline[i][1])], nrm,
                    side_color or color, 0, mat)


def quad(g, pts, color, mat="stone", double=False):
    g.poly([v3(p) for p in pts], color, 0, mat)
    if double:
        g.poly([v3(p) for p in reversed(pts)], color, 0, mat)


def beam(g, p0, p1, w, t, color, mat="cloth", up=UP, bevel=0.0, faces=None):
    """Square timber / steel bar from p0 to p1, cross-section w (along `side`) x t."""
    p0, p1 = v3(p0), v3(p1)
    a = p1 - p0
    L = float(np.linalg.norm(a))
    a = a / L
    upv = v3(up)
    if abs(np.dot(upv, a)) > 0.95:
        upv = v3(0, 0, 1) if abs(a[2]) < 0.9 else v3(1, 0, 0)
    side = normalize(np.cross(upv, a))
    top = np.cross(a, side)
    R = np.column_stack([side, a, top])  # local y runs along the beam
    c = (p0 + p1) / 2
    if bevel > 0:
        g.rbox(c, (w, L, t), color, 0, mat, bevel=bevel, rot=R)
    else:
        qbox(g, c, (w, L, t), color, mat, faces or "xXzZyY", rot=R)


def rot_between(a, b):
    """Rotation matrix turning unit vector a onto b."""
    a, b = normalize(v3(a)), normalize(v3(b))
    v = np.cross(a, b)
    c = float(np.dot(a, b))
    if np.linalg.norm(v) < 1e-9:
        return np.eye(3) if c > 0 else euler_deg(180, 0, 0)
    vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + vx + vx @ vx * (1 / (1 + c))


def loft(g, rings, color, mat="cloth", smooth=True, close=True, cap0=False, cap1=False, colors=None,
         flip=False, inward=False, center=None):
    """Skin a sequence of rings (lists of equal length of 3D points). Closed rings face away from their
    centre (towards it with inward=True); open strips keep their winding (reversed with flip=True).
    Smooth normals are the average of the adjacent face normals. colors: one per ring gap.
    center: reference point for the orientation of closed shapes with flat ends (pillows)."""
    rings = [[v3(p) for p in r] for r in rings]
    nr, n = len(rings), len(rings[0])
    span = n if close else n - 1
    centers = [sum(r, v3(0, 0, 0)) / n for r in rings]
    fn = {}
    for i in range(nr - 1):
        m = (centers[i] + centers[i + 1]) / 2 if center is None else v3(center)
        for j in range(span):
            k = (j + 1) % n
            a, b, c, d = rings[i][j], rings[i][k], rings[i + 1][k], rings[i + 1][j]
            f = np.cross(c - a, d - b)
            if np.linalg.norm(f) < 1e-12:
                fn[(i, j)] = v3(0, 0, 0)
                continue
            f = normalize(f)
            if close:
                want = (a + b + c + d) / 4 - m
                if inward:
                    want = -want
                if np.dot(f, want) < 0:
                    f = -f
            elif flip:
                f = -f
            fn[(i, j)] = f
    vn = {}
    if smooth:
        for i in range(nr):
            for j in range(n):
                acc = v3(0, 0, 0)
                for di in (i - 1, i):
                    for dj in ((j - 1) % n if close else j - 1, j):
                        if (di, dj) in fn:
                            acc = acc + fn[(di, dj)]
                vn[(i, j)] = normalize(acc)
    for i in range(nr - 1):
        col = colors[i] if colors else color
        for j in range(span):
            k = (j + 1) % n
            pts = [rings[i][j], rings[i][k], rings[i + 1][k], rings[i + 1][j]]
            idx = [(i, j), (i, k), (i + 1, k), (i + 1, j)]
            out = fn[(i, j)]
            if np.linalg.norm(out) < 1e-9:
                continue
            if smooth:
                g._oriented(pts, out, col, 0, mat, normals=[vn[x] for x in idx])
            else:
                g._oriented(pts, out, col, 0, mat)
    if cap0:
        out = centers[0] - centers[1]
        g._oriented(rings[0], out, colors[0] if colors else color, 0, mat)
    if cap1:
        out = centers[-1] - centers[-2]
        g._oriented(rings[-1], out, colors[-1] if colors else color, 0, mat)


def ellipse_ring(c, rx, rz, n, y=None, phase=0.0, axis="y"):
    """Ring of n points: an ellipse around the y axis (or z axis) through c."""
    c = v3(c)
    out = []
    for i in range(n):
        a = phase + 2 * math.pi * i / n
        if axis == "y":
            out.append(c + v3(math.cos(a) * rx, 0, math.sin(a) * rz))
        else:  # around z: x/y ellipse
            out.append(c + v3(math.cos(a) * rx, math.sin(a) * rz, 0))
    return out


def rock(g, c, r, color, rng, mat="stone", flat=0.6, segs=6, rings=3):
    """Irregular stone: a jittered, flattened low-poly sphere with flat shading."""
    c = v3(c)
    pts = []
    for i in range(rings + 1):
        phi = math.pi * i / rings
        row = []
        for j in range(segs):
            th = 2 * math.pi * (j + 0.5 * (i % 2)) / segs
            k = rng.uniform(0.75, 1.15) if 0 < i < rings else 1.0
            row.append(c + v3(r * k * math.sin(phi) * math.cos(th), r * flat * math.cos(phi) * (1 if i else 1),
                              r * k * math.sin(phi) * math.sin(th)))
        pts.append(row)
    for i in range(rings):
        for j in range(segs):
            k = (j + 1) % segs
            quadp = [pts[i][j], pts[i][k], pts[i + 1][k], pts[i + 1][j]]
            cen = sum(quadp, v3(0, 0, 0)) / 4
            if i == 0:
                g._oriented([quadp[0], quadp[2], quadp[3]], cen - c, color, 0, mat)
            elif i == rings - 1:
                g._oriented([quadp[0], quadp[1], quadp[2]], cen - c, color, 0, mat)
            else:
                g._oriented([quadp[0], quadp[1], quadp[2]], cen - c, color, 0, mat)
                g._oriented([quadp[0], quadp[2], quadp[3]], cen - c, color, 0, mat)


def curve_tube(g, pts, r, color, mat="metal", sides=6, r_end=None, smooth=True):
    """Tube along a polyline (bent bars, ropes, branches)."""
    pts = [v3(p) for p in pts]
    r_end = r if r_end is None else r_end
    rings = []
    n = len(pts)
    for i, p in enumerate(pts):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == n - 1:
            t = pts[-1] - pts[-2]
        else:
            t = normalize(pts[i + 1] - pts[i]) + normalize(pts[i] - pts[i - 1])
        t = normalize(t)
        helper = v3(0, 1, 0) if abs(t[1]) < 0.9 else v3(1, 0, 0)
        if i == 0:
            u = normalize(np.cross(helper, t))
        else:  # parallel transport of the previous u
            u = normalize(u - t * np.dot(u, t))
        w = np.cross(t, u)
        rr = r + (r_end - r) * i / (n - 1)
        rings.append([p + (u * math.cos(2 * math.pi * j / sides) + w * math.sin(2 * math.pi * j / sides)) * rr
                      for j in range(sides)])
    loft(g, rings, color, mat, smooth=smooth, cap0=True, cap1=True)


def rivets(g, pts, normal, color="steel_dark", r=0.025, mat="metal"):
    """Tiny four-sided rivet heads (pyramids) on a plate."""
    nrm = normalize(v3(normal))
    for p in pts:
        p = v3(p)
        g.cone(p, p + nrm * r * 0.8, r, color, 0, mat, sides=4)


# ---------------------------------------------------------------------------
# Buildings
# ---------------------------------------------------------------------------

def pane_target(g, dark, rng, lit_chance):
    """Lit-at-start windows are glow geometry in the main mesh; the dark ones go to win_a (~62%, lit
    by the game when the district is liberated) or win_b. Curfew: most windows are dark."""
    if rng.random() < lit_chance * 0.45:
        return g, "glow_window", "glow"
    if dark is None:
        return g, "window", "metal"
    return (dark[0] if rng.random() < 0.62 else dark[1]), "window", "metal"


def window(g, dark, rng, x, yb, w, h, lit, sur=0.13, sur_col="concrete_dark", sur_d=0.1, sash="white",
           sill=True, hood=False, transom=0.7, curtains=0.3, shutters=None, mullion=True, keystone=False):
    """Framed window in a wall frame (x right, y up, z out of the wall surface at z=0).
    x: centre, yb: bottom of the opening. Surround (lintel, jambs), sill, sash with mullion and transom,
    one glass pane (lit / dark node), optional hood moulding, keystone, curtains and shutters."""
    tgt, col, mat = pane_target(g, dark, rng, lit)
    z = 0.012
    tgt.poly([v3(x - w / 2, yb, z), v3(x + w / 2, yb, z), v3(x + w / 2, yb + h, z), v3(x - w / 2, yb + h, z)],
             col, 0, mat)
    # sash: outer frame strips, mullion, transom
    s = 0.06
    sd = 0.035
    qbox(g, (x - w / 2 + s / 2, yb + h / 2, sd / 2), (s, h, sd), sash, "cloth", "ZX")
    qbox(g, (x + w / 2 - s / 2, yb + h / 2, sd / 2), (s, h, sd), sash, "cloth", "Zx")
    qbox(g, (x, yb + h - s / 2, sd / 2), (w - 2 * s, s, sd), sash, "cloth", "Zy")
    qbox(g, (x, yb + s / 2, sd / 2), (w - 2 * s, s, sd), sash, "cloth", "ZY")
    if transom:
        ty = yb + h * transom
        qbox(g, (x, ty, sd / 2), (w - 2 * s, s * 0.9, sd), sash, "cloth", "ZyY")
        if mullion:
            qbox(g, (x, yb + (ty - yb) / 2, sd / 2), (s * 0.8, ty - yb - s / 2, sd), sash, "cloth", "ZxX")
    elif mullion:
        qbox(g, (x, yb + h / 2, sd / 2), (s * 0.8, h - 2 * s, sd), sash, "cloth", "ZxX")
    if curtains and rng.random() < curtains:
        cw = w * rng.uniform(0.22, 0.4)
        cx = x - w / 2 + s + cw / 2 if rng.random() < 0.5 else x + w / 2 - s - cw / 2
        ccol = rng.choice(["cream", "plaster", "white", "khaki", "grey_light", "brown"])
        quad(g, [(cx - cw / 2, yb + s, 0.02), (cx + cw / 2, yb + s, 0.02), (cx + cw / 2, yb + h - s, 0.02),
                 (cx - cw / 2, yb + h - s, 0.02)], ccol, "cloth")
    if sur > 0:
        qbox(g, (x, yb + h + sur / 2, sur_d / 2), (w + 2 * sur, sur, sur_d), sur_col, "stone", "ZyYxX")
        qbox(g, (x - w / 2 - sur / 2, yb + h / 2, sur_d / 2), (sur, h, sur_d), sur_col, "stone", "ZxX")
        qbox(g, (x + w / 2 + sur / 2, yb + h / 2, sur_d / 2), (sur, h, sur_d), sur_col, "stone", "ZxX")
    if sill:
        qbox(g, (x, yb - 0.05, 0.09), (w + 2 * sur + 0.14, 0.1, 0.18), sur_col, "stone", "ZyYxX")
    if hood:
        hy = yb + h + sur
        qbox(g, (x, hy + 0.05, 0.08), (w + 2 * sur + 0.1, 0.1, 0.16), sur_col, "stone", "ZyxX")
        g.box((x, hy + 0.16, 0.1), (w + 2 * sur + 0.3, 0.12, 0.2), sur_col, 0, "stone", taper=(1.0, 0.6))
    if keystone:
        qbox(g, (x, yb + h + sur * 0.5, sur_d / 2 + 0.03), (0.22, sur * 1.6, sur_d + 0.06), sur_col, "stone",
             "ZyYxX", rot=None)
    if shutters:
        sw = w / 2
        for sx in (-1, 1):
            cx = x + sx * (w / 2 + sur + sw / 2 + 0.02)
            qbox(g, (cx, yb + h / 2, 0.03), (sw, h, 0.05), shutters, "cloth", "ZxX")
            for k in (1, 2):
                qbox(g, (cx, yb + h * k / 3, 0.056), (sw * 0.86, 0.035, 0.012), "black" if shutters != "black"
                     else "charcoal", "cloth", "Z")


def door(g, x, w, h, col="wood_dark", sur=0.16, sur_col="concrete_dark", glass="window", double=True,
         transom_h=0.0, frame_d=0.12, panels=True):
    """Framed entrance door (wall frame, wall surface at z=0, door at y=0)."""
    leaves = 2 if double else 1
    lw = w / leaves
    for i in range(leaves):
        cx = x - w / 2 + lw * (i + 0.5)
        qbox(g, (cx, h / 2, 0.02), (lw - 0.02, h, 0.04), col, "cloth", "ZxXy" + ("Y" if not transom_h else ""))
        # upper glazing and a raised lower panel
        if glass:
            quad(g, [(cx - lw * 0.32, h * 0.52, 0.042), (cx + lw * 0.32, h * 0.52, 0.042),
                     (cx + lw * 0.32, h * 0.9, 0.042), (cx - lw * 0.32, h * 0.9, 0.042)], glass, "metal")
        if panels:
            qbox(g, (cx, h * 0.25, 0.05), (lw * 0.64, h * 0.3, 0.02), col, "cloth", "ZyYxX")
        hx = cx + (lw * 0.36 if (i == 0 and leaves == 2) else -lw * 0.36) * (1 if leaves == 2 else -1)
        qbox(g, (hx, h * 0.48, 0.07), (0.03, 0.14, 0.04), "steel", "metal", "ZxXyY")
    if transom_h:
        quad(g, [(x - w / 2, h + 0.06, 0.02), (x + w / 2, h + 0.06, 0.02), (x + w / 2, h + transom_h, 0.02),
                 (x - w / 2, h + transom_h, 0.02)], glass or "window", "metal")
        qbox(g, (x, h + 0.03, 0.04), (w, 0.06, 0.06), col, "cloth", "ZyY")
        for k in (-1, 1):
            qbox(g, (x + k * w / 6, h + transom_h / 2, 0.03), (0.04, transom_h, 0.04), col, "cloth", "ZxX")
    th = h + transom_h
    if sur > 0:
        qbox(g, (x, th + sur / 2, frame_d / 2), (w + 2 * sur, sur, frame_d), sur_col, "stone", "ZyYxX")
        for sx in (-1, 1):
            qbox(g, (x + sx * (w / 2 + sur / 2), th / 2, frame_d / 2), (sur, th, frame_d), sur_col, "stone", "ZxXY")


def drainpipe(g, x, z, y0, y1, col="steel_dark"):
    """Round downpipe with a hopper head, a shoe and brackets (world/frame coords; pipe along y)."""
    g.tube((x, y0 + 0.15, z), (x, y1 - 0.25, z), 0.065, 0.065, col, 0, "metal", sides=6, caps=False, smooth=True)
    g.box((x, y1 - 0.12, z), (0.18, 0.25, 0.18), col, 0, "metal", taper=(1.35, 1.35))
    g.tube((x, y0 + 0.15, z), (x, y0 + 0.02, z + 0.12), 0.065, 0.07, col, 0, "metal", sides=6, smooth=True)
    for k in range(1, 4):
        y = y0 + (y1 - y0) * k / 4
        g.box((x, y, z), (0.16, 0.05, 0.16), "black", 0, "metal")


def antenna(g, x, y, z, rng, h=None):
    """Period TV antenna: mast with a fishbone of crossbars."""
    h = h or rng.uniform(2.0, 3.2)
    g.tube((x, y, z), (x, y + h, z), 0.035, 0.025, "steel_dark", 0, "metal", sides=5)
    yaw = rng.uniform(0, 180)
    R = euler_deg(0, yaw, 0)
    boom = R @ v3(0, 0, 1)
    side = R @ v3(1, 0, 0)
    top = v3(x, y + h - 0.1, z)
    g.tube(top - boom * 0.7, top + boom * 0.7, 0.015, 0.015, "steel_dark", 0, "metal", sides=4, caps=False)
    for k in range(5):
        p = top + boom * (-0.6 + 0.3 * k)
        L = 0.55 - 0.07 * k
        g.tube(p - side * L, p + side * L, 0.01, 0.01, "steel", 0, "metal", sides=3, caps=False)
    g.tube(v3(x, y + h * 0.6, z) - side * 0.35, v3(x, y + h * 0.6, z) + side * 0.35, 0.01, 0.01, "steel", 0,
           "metal", sides=3, caps=False)


def chimney(g, x, y, z, w=0.7, d=0.5, hh=1.3, col="brick_dark", pots=2):
    qbox(g, (x, y + hh / 2, z), (w, hh, d), col, "stone", "xXzZ")
    qbox(g, (x, y + hh + 0.06, z), (w + 0.14, 0.12, d + 0.14), "concrete_dark", "stone", "xXzZY")
    for i in range(pots):
        px = x + (i - (pots - 1) / 2) * (w / max(pots, 1)) * 0.9
        g.lathe((px, y + hh + 0.12, z), (0, 1, 0), [(0.09, 0), (0.08, 0.28), (0.1, 0.3), (0.1, 0.36)], "brick", 0,
                "stone", sides=5, caps=False)


def water_tank(g, x, y, z):
    for sx in (-1, 1):
        for sz in (-1, 1):
            beam(g, (x + sx * 0.6, y, z + sz * 0.6), (x + sx * 0.6, y + 1.0, z + sz * 0.6), 0.1, 0.1, "steel_dark",
                 "metal", faces="xXzZ")
    g.box((x, y + 1.0, z), (1.5, 0.08, 1.5), "steel_dark", 0, "metal")
    g.lathe((x, y + 1.04, z), (0, 1, 0), [(0.82, 0), (0.85, 0.06), (0.85, 1.4), (0.82, 1.45), (0.12, 1.75), (0.0, 1.78)],
            "rust", 0, "metal", sides=10, caps=True, crease=40,
            colors=["rust", "steel_dark", "rust", "rust", "steel_dark"])
    for k in (0.45, 0.95):
        g.lathe((x, y + 1.04 + k, z), (0, 1, 0), [(0.86, 0), (0.86, 0.05)], "steel_dark", 0, "metal", sides=10,
                caps=False)


def roof_box(g, x, z, y, w, d, h, col, rng, with_door=True):
    """Stair / lift housing on a flat roof: a small block with a steel door and a slab roof."""
    qbox(g, (x, y + h / 2, z), (w, h, d), col, "stone", "xXzZ")
    g.rbox((x, y + h + 0.08, z), (w + 0.3, 0.16, d + 0.3), "concrete_dark", 0, "stone", bevel=0.03)
    if not with_door:
        return
    with frame(g, (x, y, z + d / 2), (1, 0, 0), (0, 0, 1)):
        door(g, 0, 0.9, 1.95, col="steel_dark", sur=0.08, sur_col="concrete_dark", glass=None, double=False,
             panels=False)


def balcony(g, x, y, w, depth, rail="steel_dark", panel=None, slab="concrete_dark", rng=None, laundry=False):
    """Cantilevered balcony in a wall frame: slab, steel railing (or a solid parapet panel)."""
    g.rbox((x, y - 0.09, depth / 2), (w, 0.18, depth), slab, 0, "stone", bevel=0.03)
    hr = 1.0
    if panel:
        qbox(g, (x, y + hr / 2, depth - 0.04), (w, hr, 0.08), panel, "stone", "zZyYxX")
        for sx in (-1, 1):
            qbox(g, (x + sx * (w / 2 - 0.04), y + hr / 2, depth / 2 - 0.02), (0.08, hr, depth - 0.12), panel, "stone",
                 "xXY")
        g.rbox((x, y + hr + 0.03, depth - 0.04), (w + 0.04, 0.06, 0.14), "concrete", 0, "stone", bevel=0.02)
    else:
        # rails
        for yy in (0.1, hr):
            qbox(g, (x, y + yy, depth - 0.03), (w, 0.05, 0.05), rail, "metal", "zZyYxX")
            for sx in (-1, 1):
                qbox(g, (x + sx * (w / 2 - 0.025), y + yy, depth / 2), (0.05, 0.05, depth - 0.06), rail, "metal",
                     "xXyY")
        n = max(4, int(w / 0.3))
        for i in range(n + 1):
            bx = x - w / 2 + 0.025 + (w - 0.05) * i / n
            qbox(g, (bx, y + 0.55, depth - 0.03), (0.022, 0.9, 0.022), rail, "metal", "zZxX")
        for sx in (-1, 1):
            for k in (0.33, 0.66):
                qbox(g, (x + sx * (w / 2 - 0.025), y + 0.55, depth * k), (0.022, 0.9, 0.022), rail, "metal",
                     "zZxX")
    if laundry and rng is not None:
        ly = y + hr + 0.35
        g.tube((x - w / 2 + 0.05, ly, depth * 0.6), (x + w / 2 - 0.05, ly, depth * 0.6), 0.008, 0.008, "grey", 0,
               "cloth", sides=3, caps=False)
        cx = x - w / 2 + 0.3
        while cx < x + w / 2 - 0.35:
            cw = rng.uniform(0.3, 0.6)
            ch = rng.uniform(0.35, 0.7)
            col = rng.choice(["white", "cream", "denim", "red", "grey_light", "khaki"])
            quad(g, [(cx, ly - ch, depth * 0.6), (cx + cw, ly - ch, depth * 0.6), (cx + cw, ly, depth * 0.6),
                     (cx, ly, depth * 0.6)], col, "cloth", double=True)
            cx += cw + rng.uniform(0.08, 0.3)


def faces(w, d):
    """(origin, right, normal, width) for the 4 walls of a w x d footprint centred at 0.
    Order: front (+z), back (-z), right (+x), left (-x)."""
    return [
        ((-w / 2, 0, d / 2), (1, 0, 0), (0, 0, 1), w),
        ((w / 2, 0, -d / 2), (-1, 0, 0), (0, 0, -1), w),
        ((w / 2, 0, d / 2), (0, 0, -1), (1, 0, 0), d),
        ((-w / 2, 0, -d / 2), (0, 0, 1), (-1, 0, 0), d),
    ]


def with_windows(g, dark):
    """Main mesh plus the two dark-window groups as separate nodes (skipped when empty)."""
    parts = [("mesh", g)]
    for n, geo in zip(("win_a", "win_b"), dark):
        if geo.mats:
            parts.append((n, geo))
    return parts


def shopfront(g, dark, rng, x, w, h, lit, sign_col, frame_col="steel_dark", shutter=False):
    """Ground-floor shop window: stall riser, framed display glass, a fascia sign board."""
    riser = 0.6
    qbox(g, (x, riser / 2, 0.06), (w, riser, 0.12), "concrete_dark", "stone", "ZYxX")
    gh = h - riser - 0.55
    tgt, col, mat = pane_target(g, dark, rng, lit)
    tgt.poly([v3(x - w / 2, riser, 0.015), v3(x + w / 2, riser, 0.015), v3(x + w / 2, riser + gh, 0.015),
              v3(x - w / 2, riser + gh, 0.015)], col, 0, mat)
    if shutter:  # roller shutter half down
        sh = gh * rng.uniform(0.45, 1.0)
        top = riser + gh
        qbox(g, (x, top - sh / 2, 0.05), (w, sh, 0.04), "steel_dark", "metal", "ZxXy")
        for k in range(1, int(sh / 0.28) + 1):
            qbox(g, (x, top - k * 0.28, 0.075), (w, 0.03, 0.012), "gunmetal", "metal", "Zy")
    # frame and glazing bars
    for sx in (-1, 1):
        qbox(g, (x + sx * (w / 2 - 0.04), riser + gh / 2, 0.05), (0.08, gh, 0.1), frame_col, "metal", "ZxX")
    qbox(g, (x, riser + 0.04, 0.05), (w, 0.08, 0.1), frame_col, "metal", "ZY")
    qbox(g, (x, riser + gh - 0.04, 0.05), (w, 0.08, 0.1), frame_col, "metal", "Zy")
    qbox(g, (x, riser + gh * 0.5, 0.04), (0.05, gh, 0.06), frame_col, "metal", "ZxX")
    # fascia sign with "lettering"
    fy = riser + gh + 0.27
    g.rbox((x, fy, 0.08), (w + 0.2, 0.46, 0.16), sign_col, 0, "cloth", bevel=0.02)
    lc = "cream" if sign_col in ("black", "red_dark", "dark_green", "uniform_dark", "brown_dark") else "black"
    sign_text(g, rng, x, fy, 0.16, w * 0.8, 0.26, lc, rng.randint(4, 7))


GLYPHS = [  # block letters from strokes: (x0, y0, x1, y1) in a unit cell
    [(0, 0, .25, 1), (.75, 0, 1, 1), (0, .42, 1, .58)],                     # H
    [(0, 0, .25, 1), (.75, 0, 1, 1), (0, .8, 1, 1)],                        # P (pi)
    [(0, .8, 1, 1), (.38, 0, .62, 1)],                                      # T
    [(0, 0, .25, 1), (0, .8, 1, 1), (0, .42, .8, .58), (0, 0, 1, .2)],      # E
    [(0, 0, .25, 1), (.75, 0, 1, 1), (0, .8, 1, 1), (0, 0, 1, .2)],         # O
    [(0, 0, .25, 1), (0, .8, 1, 1)],                                        # G (gamma)
    [(0, 0, .22, 1), (.39, 0, .61, 1), (.78, 0, 1, 1), (0, 0, 1, .2)],      # SH
    [(0, 0, .25, 1), (0, 0, 1, .2), (0, .42, 1, .58), (.75, 0, 1, .5)],     # soft sign
    [(.38, 0, .62, 1)],                                                     # I
]


def sign_text(g, rng, x, y, z, width, height, col, n):
    """A row of n block letters (axis-aligned strokes) centred at (x, y) on a sign at depth z."""
    cell = width / n
    lw = min(cell * 0.72, height * 0.75)
    for i in range(n):
        cx = x - width / 2 + cell * (i + 0.5)
        for x0, y0, x1, y1 in rng.choice(GLYPHS):
            qbox(g, (cx - lw / 2 + lw * (x0 + x1) / 2, y - height / 2 + height * (y0 + y1) / 2, z + 0.006),
                 (lw * (x1 - x0), height * (y1 - y0), 0.012), col, "cloth", "Z")


def building_block(name, w, d, h, floors, wall, trim, seed, style, ground_col="concrete_dark", lit=0.18,
                   sash="white"):
    """Apartment block. style: dict with the facade options (balconies, lesenes, hoods, water tank ...)."""
    rng = random.Random(seed)
    g = Geo()
    dark = (Geo(), Geo())
    gf = 3.5  # ground floor (plinth) height
    fh = h / floors
    # --- volume
    qbox(g, (0, h / 2, 0), (w, h, d), wall, "stone", "xXzZ")
    qbox(g, (0, gf / 2, 0), (w + 0.3, gf, d + 0.3), ground_col, "stone", "xXzZY")  # ground floor plinth
    qbox(g, (0, 0.25, 0), (w + 0.44, 0.5, d + 0.44), "concrete_dark", "stone", "xXzZY")  # socle
    for k in range(1, 6):  # rustication grooves of the ground floor
        y = 0.5 + k * (gf - 0.5) / 6
        qbox(g, (0, y, 0), (w + 0.33, 0.045, d + 0.33), "black" if ground_col != "concrete_dark" else "charcoal",
             "stone", "xXzZ")
    # string course above the ground floor (two-step profile)
    qbox(g, (0, gf + 0.06, 0), (w + 0.4, 0.12, d + 0.4), trim, "stone", "xXzZyY")
    g.box((0, gf + 0.12, 0), (w + 0.4, 0.14, d + 0.4), trim, 0, "stone",
          taper=((w + 0.08) / (w + 0.4), (d + 0.08) / (d + 0.4)))
    # floor bands
    for i in range(2, floors):
        if style.get("bands", True):
            qbox(g, (0, i * fh, 0), (w + 0.1, 0.14, d + 0.1), trim, "stone", "xXzZyY")
    # corner lesenes
    for sx in (-1, 1):
        for sz in (-1, 1):
            qbox(g, (sx * (w / 2 - 0.24), gf + (h - gf) / 2, sz * (d / 2 - 0.24)), (0.64, h - gf, 0.64), trim,
                 "stone", "xXzZ")
    # --- roof line: frieze, bed moulding, corona, parapet ring with coping
    qbox(g, (0, h - 0.3, 0), (w + 0.12, 0.6, d + 0.12), trim, "stone", "xXzZy")
    g.box((0, h + 0.07, 0), (w + 0.12, 0.14, d + 0.12), trim, 0, "stone",
          taper=((w + 0.8) / (w + 0.12), (d + 0.8) / (d + 0.12)))
    qbox(g, (0, h + 0.24, 0), (w + 0.8, 0.2, d + 0.8), trim, "stone", "xXzZyY")
    pt = 0.28
    for o, r, n, width in faces(w, d):
        o, r, n = v3(o), v3(r), v3(n)
        mid = o + r * width / 2 - n * pt / 2
        with frame(g, mid, r, n):
            qbox(g, (0, h + 0.34 + 0.35, 0), (width - pt, 0.7, pt), wall, "stone", "zZ")
            g.rbox((0, h + 1.09, 0.02), (width + 0.02, 0.1, pt + 0.12), "concrete", 0, "stone", bevel=0.025)
    quad(g, [(-w / 2, h + 0.36, d / 2), (w / 2, h + 0.36, d / 2), (w / 2, h + 0.36, -d / 2), (-w / 2, h + 0.36, -d / 2)],
         "roof_dark", "stone")
    # --- facades
    for fi, (o, r, n, width) in enumerate(faces(w, d)):
        o, r, n = v3(o), v3(r), v3(n)
        cols = max(1, int(width / 2.6))
        cw = width / cols
        bal = style.get("balconies", {}) if fi == 0 else ({} if fi > 1 else style.get("back_balconies", {}))
        with frame([g, dark[0], dark[1]], o, r, n):
            for f in range(1, floors):
                for c in range(cols):
                    cx = (c + 0.5) * cw
                    y0 = f * fh
                    if c in bal.get("cols", ()) and f in bal.get("floors", ()):
                        bw = style.get("win_w", 1.1) + 1.2
                        balcony(g, cx, y0 + 0.02, bw, bal.get("depth", 1.0), panel=bal.get("panel"), rng=rng,
                                laundry=rng.random() < 0.3)
                        window(g, dark, rng, cx - 0.25, y0 + 0.08, 0.8, 2.2, lit, sur=0.1, sur_col=trim, sash=sash,
                               sill=False, transom=0.78, curtains=0.4)
                        window(g, dark, rng, cx + 0.45, y0 + 0.95, 0.5, 1.33, lit, sur=0.1, sur_col=trim, sash=sash,
                               sill=False, transom=0, mullion=False, curtains=0)
                        continue
                    ww, wh = style.get("win_w", 1.1), style.get("win_h", 1.45)
                    window(g, dark, rng, cx, y0 + 0.9, ww, wh, lit, sur=0.13, sur_col=trim, sash=sash,
                           hood=(f == 1 and style.get("hoods")) or style.get("all_hoods", False),
                           keystone=style.get("keystones", False) and f == 1)
                if style.get("lesenes") and fi < 2:
                    pass
            if style.get("lesenes") and fi < 2:
                for c in range(1, cols):
                    qbox(g, (c * cw, gf + (h - gf) / 2 - 0.1, 0.05), (0.36, h - gf - 0.2, 0.1), trim, "stone", "ZxX")
        # ground floor in the plinth's frame
        with frame([g, dark[0], dark[1]], o + n * 0.15 - r * 0.15, r, n):
            W = width + 0.3
            if fi == 0:  # front: entrance in the middle, shops either side
                door(g, W / 2, 1.7, 2.35, col=rng.choice(["wood_dark", "brown_dark", "steel_dark"]), sur=0.2,
                     sur_col=trim, transom_h=0.45)
                qbox(g, (W / 2, 0.075, 0.15), (2.4, 0.15, 0.3), "concrete", "stone", "ZYxX")  # step
                g.rbox((W / 2, 3.05, 0.45), (2.8, 0.14, 0.9), "concrete_dark", 0, "stone", bevel=0.03)  # canopy
                for sx in (-1, 1):
                    g.tube((W / 2 + sx * 1.25, 3.1, 0.85), (W / 2 + sx * 1.25, 3.4, 0.02), 0.015, 0.015, "steel_dark",
                           0, "metal", sides=4)
                qbox(g, (W / 2 + 1.35, 2.2, 0.02), (0.28, 0.2, 0.04), "white", "cloth", "ZxXyY")  # house number
                qbox(g, (W / 2 + 1.35, 2.2, 0.042), (0.14, 0.1, 0.005), "charcoal", "cloth", "Z")
                g.box((W / 2 - 1.35, 2.25, 0.1), (0.14, 0.2, 0.14), "glow_window" if rng.random() < 0.6 else "grey",
                      0, "glow", taper=(0.7, 0.7))
                qbox(g, (W / 2 - 1.35, 2.39, 0.09), (0.2, 0.06, 0.18), "black", "metal")
                bays = [b for b in range(max(1, int(W / 3.0)))]
                bw = W / len(bays)
                for b in bays:
                    bx = (b + 0.5) * bw
                    if abs(bx - W / 2) < 1.9:
                        continue
                    sw = min(2.3, bw - 0.6)
                    shopfront(g, dark, rng, bx, sw, 3.1, lit * 1.6,
                              rng.choice(["black", "red_dark", "dark_green", "cream", "uniform_dark"]),
                              shutter=rng.random() < 0.4)
            elif fi == 1:  # back: service door and small windows
                door(g, W * 0.3, 1.0, 2.2, col="steel_dark", sur=0.12, sur_col=trim, glass=None, double=False)
                for k in range(max(1, int(W / 3.5))):
                    wx = W * 0.3 + 1.6 + k * 2.6
                    if wx < W - 1.0:
                        window(g, dark, rng, wx, 1.6, 0.9, 0.9, lit, sur=0.1, sur_col=trim, sash=sash, transom=0,
                               curtains=0)
            else:  # sides: garage / workshop doors
                for k in range(max(1, int(W / 5.5))):
                    gx = (k + 0.5) * W / max(1, int(W / 5.5))
                    col = rng.choice(["steel_dark", "rust", "wood_dark", "army", "dark_green"])
                    qbox(g, (gx, 1.3, 0.04), (2.6, 2.6, 0.08), col, "metal", "ZxXY")
                    for j in range(1, 5):
                        qbox(g, (gx, j * 0.52, 0.085), (2.5, 0.04, 0.012), "black", "metal", "Zy")
                    qbox(g, (gx, 2.72, 0.06), (2.9, 0.24, 0.12), trim, "stone", "ZyYxX")
        # drainpipes on the corners of the long faces
        if fi < 2:
            with frame(g, o, r, n):
                for px in (0.55, width - 0.55):
                    drainpipe(g, px, 0.12, 0.0, h + 0.3)
    # --- roof furniture
    ry = h + 0.36
    roof_box(g, rng.uniform(-w / 4, w / 4), -d / 4, ry, 2.4, 2.6, 2.3, wall, rng)
    for _ in range(style.get("chimneys", 2)):
        chimney(g, rng.uniform(-w / 2 + 1.2, w / 2 - 1.2), ry, rng.choice([-1, 1]) * rng.uniform(1.0, d / 2 - 1.0),
                pots=rng.randint(1, 3))
    for _ in range(2):
        vx, vz = rng.uniform(-w / 2 + 1, w / 2 - 1), rng.uniform(-d / 2 + 1, d / 2 - 1)
        g.tube((vx, ry, vz), (vx, ry + 0.9, vz), 0.08, 0.08, "steel_dark", 0, "metal", sides=6, smooth=True)
        g.cone((vx, ry + 0.9, vz), (vx, ry + 1.1, vz), 0.15, "steel_dark", 0, "metal", sides=6)
    if style.get("water_tank"):
        water_tank(g, w / 4, ry, d / 5)
    for _ in range(style.get("antennas", 2)):
        antenna(g, rng.uniform(-w / 3, w / 3), ry, rng.uniform(-d / 3, d / 3), rng)
    write_static(os.path.join(OUT, f"{name}.glb"), with_windows(g, dark))
    collide(name, ((0, h / 2, 0), (w + 0.3, h, d + 0.3)))


def pitched_roof(g, w, d, y0, rh, roof, wall, eave=0.45, verge=0.3, courses=9):
    """Gabled roof with the ridge along x: slabs with tile courses, ridge cap, gables, barge boards and
    gutters. Returns a function giving the roof surface height at z."""
    run = d / 2 + eave
    L = math.hypot(run, rh)
    for s in (1, -1):
        dz = v3(0, -rh, s * run) / L
        ex = v3(1, 0, 0)
        ny = np.cross(dz, ex)
        R = np.column_stack([ex, ny, dz])
        ridge = v3(0, y0 + rh, 0)
        g.push(R, ridge)
        wx = w + 2 * verge
        qbox(g, (0, 0.06, L / 2), (wx, 0.12, L), roof, "stone", "yzZxX")  # slab (top covered by courses)
        for k in range(courses):
            z0, z1 = L * k / courses, L * (k + 1) / courses
            lift = 0.06
            col = roof if k % 2 else ("roof_dark" if roof == "roof" else "roof")
            g._oriented([v3(-wx / 2, 0.12, z0), v3(wx / 2, 0.12, z0), v3(wx / 2, 0.12 + lift, z1),
                         v3(-wx / 2, 0.12 + lift, z1)], v3(0, 1, 0), col, 0, "stone")
            g._oriented([v3(-wx / 2, 0.12 + lift, z1), v3(wx / 2, 0.12 + lift, z1), v3(wx / 2, 0.12, z1),
                         v3(-wx / 2, 0.12, z1)], v3(0, 0, 1), "roof_dark", 0, "stone")
            for sx in (-1, 1):  # verge side of the course
                g._oriented([v3(sx * wx / 2, 0.12, z0), v3(sx * wx / 2, 0.12 + lift, z1), v3(sx * wx / 2, 0.12, z1)],
                            v3(sx, 0, 0), col, 0, "stone")
        # barge boards along the verges
        for sx in (-1, 1):
            qbox(g, (sx * (wx / 2 + 0.03), 0.04, L / 2), (0.06, 0.26, L), "wood_dark", "cloth", "xXyYzZ")
        g.pop()
        # gutter along the eave
        gz = s * (run + 0.06)
        gy = y0 - 0.02
        g.tube((-w / 2 - verge, gy, gz), (w / 2 + verge, gy, gz), 0.08, 0.08, "steel_dark", 0, "metal", sides=6,
               caps=True, smooth=True)
    # ridge cap
    g.tube((-w / 2 - verge - 0.05, y0 + rh + 0.12, 0), (w / 2 + verge + 0.05, y0 + rh + 0.12, 0), 0.14, 0.14,
           "roof_dark", 0, "stone", sides=4, phase=math.pi / 4)
    yz = lambda z: y0 + rh * (1 - abs(z) / run)
    for sx in (-1, 1):  # gables
        x = sx * w / 2
        g._oriented([v3(x, y0, -d / 2), v3(x, y0, d / 2), v3(x, yz(d / 2), d / 2), v3(x, y0 + rh, 0),
                     v3(x, yz(d / 2), -d / 2)], v3(sx, 0, 0), wall, 0, "stone")
    return yz


def townhouse(name, w, d, h, floors, wall, roof, seed, lit=0.2, quoin="plaster", trim="plaster_dark", sash="white",
              shutters=None, dormer=True):
    rng = random.Random(seed)
    g = Geo()
    dark = (Geo(), Geo())
    fh = h / floors
    qbox(g, (0, h / 2, 0), (w, h, d), wall, "stone", "xXzZ")
    qbox(g, (0, 0.45, 0), (w + 0.2, 0.9, d + 0.2), "concrete_dark", "stone", "xXzZ")  # socle
    g.box((0, 0.95, 0), (w + 0.2, 0.1, d + 0.2), "concrete_dark", 0, "stone", taper=(w / (w + 0.2), d / (d + 0.2)))
    # quoins: alternating long and short stones on the corners
    k = 0
    y = 1.0
    while y < h - 0.6:
        ln = 0.75 if k % 2 == 0 else 0.45
        for sx in (-1, 1):
            for sz in (-1, 1):
                if k % 2 == 0:
                    sz_ = (ln, 0.52, 0.45)
                    c = (sx * (w / 2 - ln / 2 + 0.03), y + 0.26, sz * (d / 2 - 0.45 / 2 + 0.03))
                else:
                    sz_ = (0.45, 0.52, ln)
                    c = (sx * (w / 2 - 0.45 / 2 + 0.03), y + 0.26, sz * (d / 2 - ln / 2 + 0.03))
                qbox(g, c, sz_, quoin, "stone", "xXzZ")
        y += 0.6
        k += 1
    # floor band above the ground floor and the eaves cornice
    qbox(g, (0, fh + 0.0, 0), (w + 0.12, 0.16, d + 0.12), trim, "stone", "xXzZyY")
    qbox(g, (0, h - 0.2, 0), (w + 0.1, 0.4, d + 0.1), trim, "stone", "xXzZ")
    g.box((0, h + 0.08, 0), (w + 0.1, 0.16, d + 0.1), trim, 0, "stone", taper=((w + 0.6) / (w + 0.1), (d + 0.6) / (d + 0.1)))
    qbox(g, (0, h + 0.22, 0), (w + 0.62, 0.12, d + 0.62), trim, "stone", "xXzZyY")
    # pitched roof, chimney, dormer
    rh = 2.6
    y0 = h + 0.28
    yz = pitched_roof(g, w, d, y0, rh, roof, wall)
    chimney(g, w * 0.25, y0 + rh - 1.0, 0.55, w=0.8, d=0.6, hh=2.0, pots=2)
    if floors >= 3:
        chimney(g, -w * 0.3, y0 + rh - 1.0, -0.6, w=0.6, d=0.5, hh=1.8, pots=1)
    if dormer:
        dx = -w * 0.18
        zf = d / 2 - 0.55
        yf = yz(zf)
        hd = 1.35
        run = d / 2 + 0.45
        zb = run * (1 - (yf + hd + 0.12 - y0) / rh)
        dw = 1.5
        for sx in (-1, 1):
            g._oriented([v3(dx + sx * dw / 2, yf, zf), v3(dx + sx * dw / 2, yf + hd, zf),
                         v3(dx + sx * dw / 2, yz(zb) + 0.02, zb)], v3(sx, 0, 0), wall, 0, "stone")
        quad(g, [(dx - dw / 2, yf, zf), (dx + dw / 2, yf, zf), (dx + dw / 2, yf + hd, zf), (dx - dw / 2, yf + hd, zf)],
             wall, "stone")
        top0, top1 = v3(0, yf + hd, zf + 0.2), v3(0, yz(zb) + 0.06, zb)
        dirv = normalize(top1 - top0)
        R = np.column_stack([v3(1, 0, 0), np.cross(dirv, v3(1, 0, 0)), -dirv])
        g.rbox((dx, 0, 0) + (top0 + top1) / 2 + np.cross(dirv, v3(1, 0, 0)) * 0.06,
               (dw + 0.3, 0.1, float(np.linalg.norm(top1 - top0))), roof, 0, "stone", bevel=0.02, rot=R)
        with frame([g, dark[0], dark[1]], (dx, yf, zf), (1, 0, 0), (0, 0, 1)):
            window(g, dark, rng, 0, 0.25, 0.9, 0.9, lit, sur=0.08, sur_col=trim, sash=sash, sill=True, transom=0,
                   curtains=0.3)
    # facades
    ww = 1.0
    wh = min(1.9, fh - 1.4)
    for fi, (o, r, n, width) in enumerate(faces(w, d)):
        o, r, n = v3(o), v3(r), v3(n)
        cols = max(1, int(width / 2.4))
        cw = width / cols
        with frame([g, dark[0], dark[1]], o, r, n):
            for f in range(floors):
                for c in range(cols):
                    cx = (c + 0.5) * cw
                    if fi == 0 and f == 0 and abs(cx - width / 2) < 1.2:
                        continue  # the front door
                    if fi == 1 and f == 0 and abs(cx - width * 0.7) < 1.0:
                        continue  # the back door
                    if fi == 1 and f == 2 and c == cols // 2:
                        balcony(g, cx, f * fh + 0.02, 2.4, 1.0, rng=rng, laundry=rng.random() < 0.5)
                        window(g, dark, rng, cx, f * fh + 0.08, 0.9, 2.2, lit, sur=0.1, sur_col=trim, sash=sash,
                               sill=False, transom=0.78)
                        continue
                    sh = shutters if (shutters and fi < 2 and rng.random() < 0.75) else None
                    window(g, dark, rng, cx, f * fh + 0.9, ww, wh, lit, sur=0.12, sur_col=trim, sash=sash,
                           hood=(f == 1), keystone=(f == 0 and fi == 0), shutters=sh)
            if fi == 0:  # front door with steps and a hood on brackets
                door(g, width / 2, 1.15, 2.3, col=rng.choice(["wood_dark", "brown", "dark_green"]), double=False,
                     sur=0.16, sur_col=trim, transom_h=0.4)
                qbox(g, (width / 2, 0.075, 0.2), (1.9, 0.15, 0.4), "concrete", "stone", "ZYxX")
                qbox(g, (width / 2, 3.1, 0.3), (1.9, 0.12, 0.6), trim, "stone", "ZyYxX")
                for sx in (-1, 1):
                    g.box((width / 2 + sx * 0.8, 2.92, 0.2), (0.1, 0.24, 0.4), trim, 0, "stone", taper=(1, 0.3))
                g.box((width / 2 + 0.95, 2.3, 0.1), (0.12, 0.18, 0.12), "glow_window" if rng.random() < 0.5 else "grey",
                      0, "glow", taper=(0.7, 0.7))
                qbox(g, (width / 2 - 0.95, 2.2, 0.02), (0.26, 0.18, 0.04), "white", "cloth", "ZxXyY")
            if fi == 1:  # back door
                door(g, width * 0.7, 1.0, 2.2, col="wood_dark", double=False, sur=0.12, sur_col=trim, glass=None)
                qbox(g, (width * 0.7, 0.075, 0.15), (1.4, 0.15, 0.3), "concrete", "stone", "ZYxX")
            if fi == 1:
                drainpipe(g, 0.35, 0.12, 0, y0)
            if fi == 0:
                drainpipe(g, width - 0.35, 0.12, 0, y0)
            if fi == 2:  # utility box
                qbox(g, (width * 0.3, 1.4, 0.1), (0.5, 0.7, 0.2), "grey", "metal", "ZxXyY")
    write_static(os.path.join(OUT, f"{name}.glb"), with_windows(g, dark))
    collide(name, ((0, h / 2, 0), (w + 0.3, h, d + 0.3)))


def shop(name, w, d, h, wall, awning, seed):
    rng = random.Random(seed)
    g = Geo()
    dark = (Geo(), Geo())
    qbox(g, (0, h / 2, 0), (w, h, d), wall, "stone", "xXzZ")
    qbox(g, (0, 0.2, 0), (w + 0.16, 0.4, d + 0.16), "concrete_dark", "stone", "xXzZY")
    # flat roof: cornice, parapet with coping
    qbox(g, (0, h + 0.1, 0), (w + 0.3, 0.2, d + 0.3), "concrete_dark", "stone", "xXzZyY")
    qbox(g, (0, h + 0.45, 0), (w + 0.1, 0.5, d + 0.1), wall, "stone", "xXzZ")
    for o, r, n, width in faces(w, d):
        o, r, n = v3(o), v3(r), v3(n)
        with frame(g, o + r * width / 2 + n * 0.05, r, n):
            qbox(g, (0, h + 0.74, -0.1), (width + 0.3, 0.08, 0.36), "concrete", "stone", "ZYxX")
    quad(g, [(-w / 2, h + 0.5, d / 2), (w / 2, h + 0.5, d / 2), (w / 2, h + 0.5, -d / 2), (-w / 2, h + 0.5, -d / 2)],
         "roof_dark", "stone")
    for o, r, n, width in faces(w - 0.4, d - 0.4):  # inner face of the parapet
        o, r, n = v3(o), v3(r), v3(n)
        quad(g, [o + v3(0, h + 0.5, 0), o + r * width + v3(0, h + 0.5, 0), o + r * width + v3(0, h + 0.7, 0),
                 o + v3(0, h + 0.7, 0)][::-1], wall, "stone")
    # shopfront (+z): pilasters, two display windows either side of a glazed door, fascia sign, awning
    with frame([g, dark[0], dark[1]], (-w / 2, 0, d / 2), (1, 0, 0), (0, 0, 1)):
        lit_display = rng.random() < 0.5
        for sx in (-1, 1):
            qbox(g, (w / 2 + sx * (w / 2 - 0.3), 1.9, 0.08), (0.5, 3.8, 0.16), "concrete_dark", "stone", "ZxX")
        for cx in (w * 0.25, w * 0.75):
            qbox(g, (cx, 0.3, 0.05), (w * 0.4 - 0.4, 0.6, 0.1), "concrete_dark", "stone", "ZYxX")
            pts = [v3(cx - w * 0.2 + 0.2, 0.6, 0.02), v3(cx + w * 0.2 - 0.2, 0.6, 0.02),
                   v3(cx + w * 0.2 - 0.2, 3.0, 0.02), v3(cx - w * 0.2 + 0.2, 3.0, 0.02)]
            if lit_display:
                g.poly(pts, "glow_window", 0, "glow")
            else:
                dark[0].poly(pts, "window", 0, "metal")
            for xx in (cx - w * 0.2 + 0.2, cx + w * 0.2 - 0.2):
                qbox(g, (xx, 1.8, 0.06), (0.08, 2.4, 0.08), "steel_dark", "metal", "ZxX")
            qbox(g, (cx, 3.0, 0.06), (w * 0.4 - 0.4, 0.08, 0.08), "steel_dark", "metal", "Zy")
            qbox(g, (cx, 2.45, 0.05), (w * 0.4 - 0.4, 0.05, 0.06), "steel_dark", "metal", "ZyY")
            qbox(g, (cx, 1.55, 0.05), (0.05, 1.85, 0.06), "steel_dark", "metal", "ZxX")
        door(g, w / 2, 1.1, 2.4, col="steel_dark", sur=0.1, sur_col="steel_dark", double=False, transom_h=0.5)
        qbox(g, (w / 2, 0.06, 0.2), (1.6, 0.12, 0.4), "concrete", "stone", "ZYxX")
        # fascia sign board with raised letters
        g.rbox((w / 2, h - 0.8, 0.12), (w * 0.72, 0.75, 0.2), "black", 0, "cloth", bevel=0.03)
        qbox(g, (w / 2, h - 0.8, 0.2), (w * 0.68, 0.6, 0.04), "red_dark", "cloth", "ZyYxX")
        sign_text(g, rng, w / 2, h - 0.8, 0.22, w * 0.6, 0.36, "cream", 7)
        # awning: striped canvas on two steel arms with a scalloped valance
        top_y, out = 3.55, 1.8
        drop = out * math.tan(math.radians(18))
        n = int(w / 0.75)
        sw = (w - 0.4) / n
        for i in range(n):
            x0 = 0.2 + i * sw
            col = awning if i % 2 == 0 else "cream"
            quad(g, [(x0, top_y, 0.05), (x0, top_y - drop, out), (x0 + sw, top_y - drop, out), (x0 + sw, top_y, 0.05)],
                 col, "cloth", double=True)
            quad(g, [(x0, top_y - drop, out), (x0, top_y - drop - 0.3, out + 0.02), (x0 + sw, top_y - drop - 0.3, out + 0.02),
                     (x0 + sw, top_y - drop, out)], col, "cloth", double=True)
        g.tube((0.2, top_y + 0.02, 0.1), (w - 0.2, top_y + 0.02, 0.1), 0.07, 0.07, "steel_dark", 0, "metal", sides=6,
               smooth=True)
        for xx in (0.25, w - 0.25):
            g.tube((xx, top_y - drop, out), (xx, 2.6, 0.05), 0.025, 0.025, "steel_dark", 0, "metal", sides=4)
    # back and sides: small windows, service door, pipes and clutter so no side reads as a blank wall
    for o, r, n, width in faces(w, d)[1:]:
        o, r, n = v3(o), v3(r), v3(n)
        cols = max(1, int(width / 3.2))
        with frame([g, dark[0], dark[1]], o, r, n):
            for c in range(cols):
                cx = (c + 0.5) * width / cols
                if n[2] < -0.5 and abs(cx - (width / 2 - w * 0.22)) < 1.2:
                    continue
                window(g, dark, rng, cx, 2.3, 0.9, 1.0, 0.3, sur=0.1, sur_col="plaster_dark", sash="white",
                       transom=0, curtains=0.2)
    with frame(g, (w / 2, 0, -d / 2), (-1, 0, 0), (0, 0, -1)):
        x = w / 2 - w * 0.22
        door(g, x, 1.1, 2.2, col="steel_dark", sur=0.1, sur_col="concrete_dark", glass=None, double=False,
             panels=False)
        g.rbox((x, 2.55, 0.3), (1.6, 0.12, 0.6), "concrete_dark", 0, "stone", bevel=0.03)  # door canopy
        g.box((x, 2.38, 0.1), (0.16, 0.12, 0.14), "glow_window", 0, "glow", taper=(0.7, 0.7))  # door lamp
        for px in (0.3, w - 0.3):
            drainpipe(g, px, 0.12, 0, h + 0.2)
        # dumpster with lid and castors
        dx = w / 2 + w * 0.2
        g.box((dx, 0.62, 0.55), (1.6, 1.0, 0.85), "army", 0, "metal", taper=(1.06, 1.1))
        qbox(g, (dx, 1.16, 0.55), (1.75, 0.07, 0.98), "steel_dark", "metal", "xXyYzZ", rot=euler_deg(-6, 0, 0))
        for sx in (-1, 1):
            for sz in (-1, 1):
                qbox(g, (dx + sx * 0.6, 0.06, 0.55 + sz * 0.3), (0.06, 0.12, 0.12), "black", "metal", "xXzZ")
    with frame(g, (w / 2, 0, d / 2), (0, 0, -1), (1, 0, 0)):
        qbox(g, (d * 0.35, 3.3, 0.25), (0.9, 0.6, 0.5), "grey", "metal", "ZyYxX")  # wall vent unit
        for k in range(4):
            qbox(g, (d * 0.35, 3.12 + k * 0.12, 0.505), (0.8, 0.03, 0.01), "charcoal", "metal", "Z")
        qbox(g, (d * 0.7, 1.3, 0.1), (0.5, 0.7, 0.2), "grey", "metal", "ZxXyY")
    roof_box(g, 0, -d * 0.2, h + 0.5, 1.6, 1.2, 0.7, "concrete_dark", rng, with_door=False)
    chimney(g, w * 0.3, h + 0.5, d * 0.25, w=0.6, d=0.5, hh=1.1, pots=1)
    write_static(os.path.join(OUT, f"{name}.glb"), with_windows(g, dark))
    collide(name, ((0, h / 2, 0), (w + 0.3, h, d + 0.3)))


# ---------------------------------------------------------------------------
# The Ministry, walls, gate, statue
# ---------------------------------------------------------------------------

def fluted_shaft(g, base, height, r0, r1, color, flutes=16, mat="stone"):
    """Column shaft with flat-shaded flutes and a slight entasis."""
    base = v3(base)
    rings = []
    for t, rr in ((0.0, r0), (0.35, r0 * 1.015), (1.0, r1)):
        ring = []
        for i in range(flutes * 2):
            a = math.pi * i / flutes
            k = rr if i % 2 == 0 else rr * 0.9
            ring.append(base + v3(math.cos(a) * k, height * t, math.sin(a) * k))
        rings.append(ring)
    loft(g, rings, color, mat, smooth=False)


def column(g, x, y0, y1, z, r, color="marble", base_col="concrete", flutes=16):
    """Classical column: square plinth, Attic base (torus-scotia-torus), fluted shaft, Doric capital."""
    qbox(g, (x, y0 + 0.15, z), (r * 2.5, 0.3, r * 2.5), base_col, "stone", "xXzZY")
    g.lathe((x, y0 + 0.3, z), (0, 1, 0), [(r * 1.18, 0), (r * 1.22, 0.08), (r * 1.15, 0.16), (r * 1.02, 0.2),
                                          (r * 1.0, 0.26), (r * 1.08, 0.31), (r * 1.0, 0.37)],
            base_col, 0, "stone", sides=12, caps=False, crease=60)
    cap_h = 0.85
    fluted_shaft(g, (x, y0 + 0.67, z), y1 - y0 - 0.67 - cap_h, r, r * 0.86, color, flutes)
    yc = y1 - cap_h
    g.lathe((x, yc, z), (0, 1, 0), [(r * 0.88, 0), (r * 0.92, 0.06), (r * 0.88, 0.12), (r * 0.9, 0.3),
                                    (r * 1.15, 0.55), (r * 1.2, 0.6)], color, 0, "stone", sides=12, caps=False,
            crease=60)
    qbox(g, (x, y1 - 0.125, z), (r * 2.6, 0.25, r * 2.6), color, "stone", "xXzZyY")


def emblem(g, center, scale, depth_dir=(0, 0, 1), lit=True):
    """The Directorate's emblem in relief: white disc, black cog wheel, white field, black eye, red iris."""
    c = v3(center)
    with frame(g, c, (1, 0, 0), (0, -1, 0), up=depth_dir):
        # local: x right, y = out of the wall, z = -up
        g.lathe((0, 0, 0), (0, 1, 0), [(1.0 * scale, 0), (1.0 * scale, 0.12 * scale), (0.93 * scale, 0.16 * scale)],
                "white", 0, "stone", sides=24, caps=True, crease=40)
        teeth = 12
        outline = []
        for i in range(teeth * 4):
            a = 2 * math.pi * (i + 0.5) / (teeth * 4)
            rr = 0.82 if (i % 4) in (0, 1) else 0.68
            outline.append((math.cos(a) * rr * scale, math.sin(a) * rr * scale))
        extrude(g, outline, 0.16 * scale, 0.24 * scale, "black")
        g.lathe((0, 0.24 * scale, 0), (0, 1, 0), [(0.52 * scale, 0), (0.52 * scale, 0.02 * scale)], "white", 0, "stone",
                sides=20, caps=True)
        eye = []
        for i in range(16):
            t = i / 16
            eye.append((-0.44 + 0.88 * t, -0.25 * math.sin(math.pi * t)))
        for i in range(16):
            t = i / 16
            eye.append((0.44 - 0.88 * t, 0.25 * math.sin(math.pi * t)))
        extrude(g, [(px * scale, pz * scale) for px, pz in eye], 0.26 * scale, 0.3 * scale, "black")
        g.lathe((0, 0.3 * scale, 0), (0, 1, 0), [(0.21 * scale, 0), (0.2 * scale, 0.03 * scale)],
                "glow_red" if lit else "red", 0, "glow" if lit else "stone", sides=14, caps=True)
        g.lathe((0, 0.33 * scale, 0), (0, 1, 0), [(0.085 * scale, 0), (0.08 * scale, 0.02 * scale)], "black", 0,
                "stone", sides=10, caps=True)


def ministry():
    """The Directorate's Ministry of Order: final objective building."""
    g = Geo()
    w, d, h = 40, 18, 18
    fh = 3.6
    rng = random.Random(77)
    qbox(g, (0, h / 2, 0), (w, h, d), "concrete_light", "stone", "xXzZ")
    # rusticated ground floor and socle
    qbox(g, (0, fh / 2, 0), (w + 0.3, fh, d + 0.3), "concrete", "stone", "xXzZY")
    qbox(g, (0, 0.35, 0), (w + 0.5, 0.7, d + 0.5), "concrete_dark", "stone", "xXzZY")
    for k in range(1, 6):
        qbox(g, (0, 0.7 + k * (fh - 0.7) / 6, 0), (w + 0.34, 0.05, d + 0.34), "concrete_dark", "stone", "xXzZ")
    qbox(g, (0, fh + 0.1, 0), (w + 0.5, 0.2, d + 0.5), "concrete", "stone", "xXzZyY")
    g.box((0, fh + 0.28, 0), (w + 0.5, 0.16, d + 0.5), "concrete", 0, "stone", taper=((w + 0.1) / (w + 0.5),
                                                                                    (d + 0.1) / (d + 0.5)))
    qbox(g, (0, 4 * fh - 0.1, 0), (w + 0.16, 0.2, d + 0.16), "concrete", "stone", "xXzZyY")  # attic band
    # crowning entablature: architrave, frieze, dentils, corona, attic with coping
    qbox(g, (0, h - 0.35, 0), (w + 0.2, 0.7, d + 0.2), "concrete", "stone", "xXzZy")
    g.box((0, h + 0.1, 0), (w + 0.2, 0.2, d + 0.2), "concrete", 0, "stone", taper=((w + 1.2) / (w + 0.2),
                                                                                (d + 1.2) / (d + 0.2)))
    qbox(g, (0, h + 0.4, 0), (w + 1.4, 0.4, d + 1.4), "concrete", "stone", "xXzZyY")
    for i in range(int((w + 0.8) / 0.55)):
        x = -(w + 0.8) / 2 + 0.3 + i * 0.55
        for zs in (1, -1):
            qbox(g, (x, h + 0.08, zs * (d / 2 + 0.38)), (0.26, 0.2, 0.3), "concrete", "stone", "yxX" + ("Z" if zs > 0 else "z"))
    qbox(g, (0, h + 1.2, 0), (w + 0.4, 1.2, d + 0.4), "concrete_light", "stone", "xXzZY")
    qbox(g, (0, h + 1.86, 0), (w + 0.7, 0.12, d + 0.7), "concrete", "stone", "xXzZyY")
    # giant pilasters and windows in bays
    for fi, (o, r, n, width) in enumerate(faces(w, d)):
        o, r, n = v3(o), v3(r), v3(n)
        bays = 10 if width > 30 else 4
        bw = width / bays
        with frame(g, o, r, n):
            for b in range(bays + 1):
                px = b * bw
                if b in (0, bays):
                    px = 0.5 if b == 0 else width - 0.5
                qbox(g, (px, fh + 0.4 + (h - 0.7 - fh - 0.4) / 2, 0.14), (0.8, h - 0.7 - fh - 0.4, 0.28), "concrete",
                     "stone", "ZxX")
                qbox(g, (px, fh + 0.5, 0.2), (1.0, 0.3, 0.4), "concrete", "stone", "ZYxX")
                qbox(g, (px, h - 0.85, 0.2), (1.0, 0.3, 0.4), "concrete", "stone", "ZyYxX")
            for b in range(bays):
                cx = (b + 0.5) * bw
                for f in range(5):
                    if fi == 0 and f == 0 and abs(cx - width / 2) < 4:
                        continue  # the great door
                    if f == 0:
                        window(g, None, rng, cx, 1.2, 1.3, 1.8, 0.35, sur=0.16, sur_col="concrete_dark", sash="charcoal",
                               keystone=True, curtains=0.2)
                    elif f == 4:
                        window(g, None, rng, cx, f * fh + 0.7, 1.4, 1.4, 0.35, sur=0.14, sur_col="concrete",
                               sash="charcoal", transom=0, curtains=0.2)
                    else:
                        window(g, None, rng, cx, f * fh + 0.75, 1.4, 2.3, 0.35, sur=0.16, sur_col="concrete",
                               sash="charcoal", hood=(f == 1), curtains=0.35)
                        if f == 1:  # panel under the piano nobile windows
                            qbox(g, (cx, f * fh + 0.35, 0.04), (1.6, 0.55, 0.08), "concrete", "stone", "ZyYxX")
    # the great door
    with frame(g, (0, 0, d / 2 + 0.15), (1, 0, 0), (0, 0, 1)):
        qbox(g, (0, 2.6, -0.1), (5.4, 5.2, 0.2), "black", "stone", "Z")
        for sx in (-1, 1):
            cx = sx * 1.25
            qbox(g, (cx, 2.3, 0.04), (2.44, 4.6, 0.08), "bronze_dark", "metal", "ZxXY")
            for row in range(3):
                qbox(g, (cx, 0.75 + row * 1.45, 0.1), (1.8, 1.15, 0.05), "bronze", "metal", "ZyYxX")
            qbox(g, (sx * 0.15, 2.3, 0.15), (0.06, 0.5, 0.06), "gold", "metal", "ZyYxX")
        quad(g, [(-2.5, 4.65, 0.02), (2.5, 4.65, 0.02), (2.5, 5.2, 0.02), (-2.5, 5.2, 0.02)], "glow_window", "glow")
        for k in range(-3, 4):
            qbox(g, (k * 0.7, 4.92, 0.05), (0.06, 0.55, 0.06), "bronze_dark", "metal", "ZxX")
        for sx in (-1, 1):
            qbox(g, (sx * 2.85, 2.8, 0.15), (0.5, 5.6, 0.3), "marble", "stone", "ZxXY")
            g.box((sx * 3.6, 3.4, 0.25), (0.3, 0.5, 0.3), "black", 0, "metal", taper=(1.3, 1.3))  # lanterns
            g.box((sx * 3.6, 3.75, 0.25), (0.32, 0.25, 0.32), "glow_window", 0, "glow")
            g.cone((sx * 3.6, 3.88, 0.25), (sx * 3.6, 4.15, 0.25), 0.24, "black", 0, "metal", sides=4)
        qbox(g, (0, 5.75, 0.2), (6.3, 0.5, 0.4), "marble", "stone", "ZyYxX")
        g.box((0, 6.15, 0.25), (6.7, 0.3, 0.5), "marble", 0, "stone", taper=(0.92, 0.5))
    # portico: ten fluted columns on the top step, entablature with dentils
    zc = d / 2 + 3.2
    for i in range(10):
        column(g, -13.5 + i * 3, 1.6, h - 2.2, zc, 0.72)
    qbox(g, (0, h - 1.85, zc), (31.4, 0.7, 2.6), "concrete_light", "stone", "xXzZyY")  # architrave
    qbox(g, (0, h - 1.5 + 0.02, zc + 0.02), (31.5, 0.05, 2.62), "concrete", "stone", "xXzZ")
    qbox(g, (0, h - 1.15, zc), (31.4, 0.7, 2.6), "concrete_light", "stone", "xXzZ")  # frieze
    for i in range(18):
        x = -15.3 + i * 1.8
        qbox(g, (x, h - 1.15, zc + 1.32), (0.55, 0.62, 0.06), "concrete", "stone", "ZxXyY")  # triglyphs
    qbox(g, (0, h - 1.15, zc + 1.32), (7.0, 0.5, 0.06), "black", "stone", "ZxXyY")  # inscription panel
    sign_text(g, rng, 0, h - 1.15, zc + 1.36, 6.2, 0.32, "gold", 9)
    g.box((0, h - 0.7, zc), (31.4, 0.2, 2.6), "concrete", 0, "stone", taper=(32.6 / 31.4, 3.8 / 2.6))
    for i in range(54):
        x = -16.0 + 0.6 * i + 0.3
        qbox(g, (x, h - 0.7, zc + 1.6), (0.28, 0.2, 0.3), "concrete", "stone", "yxXZ")
    qbox(g, (0, h - 0.35, zc), (33, 0.5, 3.8), "concrete", "stone", "xXzZyY")
    g.box((0, h - 0.05, zc - 0.2), (33, 0.15, 3.4), "concrete_light", 0, "stone", taper=(1, 0.6))
    for i in range(4):  # steps (Level.step_lift relies on them: do not change)
        g.box((0, 0.2 + i * 0.4, d / 2 + 3.9 + (3 - i) * 0.8 - 0.8), (34 - i * 0.6, 0.4, 1.6 + (3 - i) * 1.6),
              "concrete", 0, "stone")
    # central tower with the emblem
    ty = h + 1.5
    qbox(g, (0, ty + 2.0, -2), (14, 4, 10), "concrete_light", "stone", "xXzZ")
    for sx in (-1, 1):
        for sz in (-1, 1):
            qbox(g, (sx * 6.7, ty + 2.0, -2 + sz * 4.7), (0.9, 4, 0.9), "concrete", "stone", "xXzZ")
    for sx in (-1, 1):  # tall slit windows on the tower sides
        with frame(g, (sx * 7, ty, -2), (0, 0, -sx), (sx, 0, 0)):
            for k in (-2.5, 0, 2.5):
                window(g, None, rng, k, 0.8, 0.7, 2.4, 0.5, sur=0.12, sur_col="concrete", sash="charcoal", transom=0,
                       curtains=0)
    qbox(g, (0, ty + 4.1, -2), (14.4, 0.2, 10.4), "concrete", "stone", "xXzZy")
    g.box((0, ty + 4.3, -2), (14.4, 0.2, 10.4), "concrete", 0, "stone", taper=(15.2 / 14.4, 11.2 / 10.4))
    qbox(g, (0, ty + 4.6, -2), (15.2, 0.4, 11.2), "concrete", "stone", "xXzZyY")
    for sx in (-1, 1):  # radio masts
        g.tube((sx * 4.5, ty + 4.8, -5), (sx * 4.5, ty + 10.5, -5), 0.09, 0.05, "steel_dark", 0, "metal", sides=5)
        for k in range(3):
            y = ty + 6.5 + k * 1.4
            g.tube((sx * 4.5 - 0.9 + k * 0.2, y, -5), (sx * 4.5 + 0.9 - k * 0.2, y, -5), 0.025, 0.025, "steel_dark", 0,
                   "metal", sides=3)
        g.box((sx * 4.5, ty + 10.6, -5), (0.16, 0.16, 0.16), "glow_red", 0, "glow")
    emblem(g, (0, h + 3.5, 3.0), 3.0)
    write_static(os.path.join(OUT, "ministry.glb"), g)
    collide("ministry", ((0, h / 2, 0), (w, h, d)), ((0, h / 2, d / 2 + 3.2), (32, h, 2.4)))


def wall_segment():
    """Concrete perimeter wall of the Ministry district: footing, panels with pilasters, coping,
    Y-outriggers with barbed wire strands and a concertina coil."""
    g = Geo()
    rng = random.Random(21)
    qbox(g, (0, 0.25, 0), (10, 0.5, 1.3), "concrete_dark", "stone", "zZY")
    g.box((0, 0.55, 0), (10, 0.1, 1.3), "concrete_dark", 0, "stone", taper=(1, 1.0 / 1.3))
    qbox(g, (0, 2.8, 0), (10, 4.5, 0.9), "concrete", "stone", "zZ")
    for i in range(6):
        x = -5 + i * 2
        qbox(g, (x, 2.75, 0), (0.42, 4.5, 1.12), "concrete_light", "stone", "xXzZ")
        qbox(g, (x, 0.75, 0), (0.52, 0.3, 1.22), "concrete_dark", "stone", "xXzZY")
    for i in range(5):  # panel joints and rain streaks under the coping
        x = -4 + i * 2
        for zs in (1, -1):
            for k in range(2):
                sx = x + rng.uniform(-0.7, 0.7)
                sl = rng.uniform(0.8, 2.2)
                quad(g, [(sx - 0.06, 4.95 - sl, zs * 0.452), (sx + 0.06, 4.95 - sl, zs * 0.452),
                         (sx + 0.12, 4.95, zs * 0.452), (sx - 0.12, 4.95, zs * 0.452)][::zs], "concrete_dark", "stone")
    g.rbox((0, 5.11, 0), (10.1, 0.22, 1.3), "concrete_dark", 0, "stone", bevel=0.04, taper=(1, 0.8))
    # outriggers and wire
    for i in range(6):
        x = -5 + i * 2
        beam(g, (x, 5.15, 0), (x, 5.85, 0), 0.05, 0.05, "steel_dark", "metal", faces="xXzZY")
        for zs in (1, -1):
            beam(g, (x, 5.55, 0), (x, 6.0, zs * 0.42), 0.04, 0.04, "steel_dark", "metal", faces="xXzZY")
    for k in range(3):
        for zs in (1, -1):
            t = 0.33 + 0.33 * k
            g.tube((-5, 5.55 + 0.45 * t, zs * 0.42 * t), (5, 5.55 + 0.45 * t, zs * 0.42 * t), 0.012, 0.012, "steel", 0,
                   "metal", sides=3, caps=False)
    g.tube((-5, 5.84, 0), (5, 5.84, 0), 0.012, 0.012, "steel", 0, "metal", sides=3, caps=False)
    pts = []
    loops, seg = 14, 6
    for i in range(loops * seg + 1):
        a = 2 * math.pi * i / seg
        pts.append((-5 + 10 * i / (loops * seg), 6.1 + math.sin(a) * 0.27, math.cos(a) * 0.27))
    curve_tube(g, pts, 0.012, "steel", sides=3, smooth=False)
    write_static(os.path.join(OUT, "wall.glb"), g)
    collide("wall", ((0, 2.5, 0), (10, 5, 1.0)))


def ashlar(g, width, y0, y1, course, rng, col, joint_d=0.05, start=0):
    """Chamfered ashlar blocks in courses on a wall frame (x 0..width, surface at z=0)."""
    k = start
    y = y0
    while y < y1 - 0.05:
        yh = min(course, y1 - y)
        n = max(1, int(round(width / 1.6)))
        off = 0.5 if k % 2 else 0.0
        edges = sorted({0.0, width} | {min(width, max(0.0, (i + off) * width / n)) for i in range(n + 1)})
        for a, b in zip(edges[:-1], edges[1:]):
            if b - a < 0.2:
                continue
            r = rng.random()
            c = col if r < 0.8 else ("asbestos" if r < 0.91 else "concrete_light")
            bv = joint_d
            x0, x1, ya, yb = a, b, y, y + yh
            f = [v3(x0 + bv, ya + bv, bv), v3(x1 - bv, ya + bv, bv), v3(x1 - bv, yb - bv, bv), v3(x0 + bv, yb - bv, bv)]
            e = [v3(x0, ya, 0), v3(x1, ya, 0), v3(x1, yb, 0), v3(x0, yb, 0)]
            g._oriented(f, v3(0, 0, 1), c, 0, "stone")
            for i in range(4):
                j = (i + 1) % 4
                mid = (f[i] + f[j]) / 2 - (f[0] + f[2]) / 2
                g._oriented([e[i], e[j], f[j], f[i]], normalize(mid) + v3(0, 0, 1), c, 0, "stone")
        y += yh
        k += 1


def gate():
    """Fortified gate: two ashlar towers with a machicolated parapet, a lintel with the emblem and two
    riveted steel doors (separate nodes: the game sinks them into the ground to open the gate)."""
    tw = Geo()
    rng = random.Random(31)
    for sx in (-1, 1):
        x = sx * 7
        qbox(tw, (x, 5, 0), (3.9, 10, 3.9), "concrete_dark", "stone", "xXzZ")  # core (joints)
        g0 = tw
        qbox(g0, (x, 0.4, 0), (4.4, 0.8, 4.4), "concrete_dark", "stone", "xXzZY")  # battered plinth
        g0.box((x, 0.95, 0), (4.4, 0.3, 4.4), "concrete_dark", 0, "stone", taper=(4.0 / 4.4, 4.0 / 4.4))
        for o, r, n, width in faces(4.0, 4.0):
            o, r, n = v3(o) + v3(x, 0, 0), v3(r), v3(n)
            inner = (n[0] * sx < -0.5)
            y1 = 8.0 if inner else 10.0
            with frame(tw, o, r, n):
                ashlar(tw, width, 1.1, y1, 0.75, rng, "concrete")
                if not inner and abs(n[2]) > 0.5:  # embrasures
                    for yy in (4.2, 7.0):
                        qbox(tw, (2.0, yy, 0.01), (0.22, 1.0, 0.02), "black", "stone", "Z")
                        qbox(tw, (2.0, yy - 0.58, 0.08), (0.5, 0.12, 0.16), "concrete_dark", "stone", "ZYxX")
        # corbels, parapet band and merlons
        for o, r, n, width in faces(4.0, 4.0):
            o, r, n = v3(o) + v3(x, 0, 0), v3(r), v3(n)
            with frame(tw, o, r, n):
                for i in range(5):
                    tw.box((0.4 + i * 0.8, 9.85, 0.15), (0.3, 0.3, 0.3), "concrete_dark", 0, "stone", taper=(1, 1.8))
        qbox(tw, (x, 10.4, 0), (4.6, 0.8, 4.6), "concrete", "stone", "xXzZyY")
        for o, r, n, width in faces(4.6, 4.6):
            o, r, n = v3(o) + v3(x, 0, 0), v3(r), v3(n)
            with frame(tw, o, r, n):
                for i in range(4):
                    qbox(tw, (0.45 + i * 1.23, 11.2, -0.2), (0.7, 0.8, 0.4), "concrete", "stone", "xXyzZ")
                    tw.rbox((0.45 + i * 1.23, 11.64, -0.2), (0.8, 0.08, 0.5), "concrete_dark", 0, "stone", bevel=0.02)
        # warning lamp and a floodlight on the roof
        tw.rbox((x, 7.5, 2.1), (1.3, 0.5, 0.2), "black", 0, "metal", bevel=0.04)
        qbox(tw, (x, 7.5, 2.2), (1.1, 0.32, 0.05), "glow_red", "glow", "ZyYxX")
        tw.tube((x + sx * 1.2, 10.8, 1.6), (x + sx * 1.2, 11.6, 1.6), 0.06, 0.06, "steel_dark", 0, "metal", sides=5)
        tw.lathe((x + sx * 1.2, 11.75, 1.55), (0, -0.3, 1), [(0.0, -0.3), (0.18, -0.28), (0.22, 0.0), (0.24, 0.12)],
                 "gunmetal", 0, "metal", sides=10, caps=False)
        tw.lathe((x + sx * 1.2, 11.75, 1.55), (0, -0.3, 1), [(0.22, 0.12), (0.0, 0.14)], "glow_white", 0, "glow",
                 sides=10, caps=False)
        # guard door on the inner (Ministry) side, set in a projecting concrete portal over the plinth
        lx = 2.0 - sx * 0.9
        with frame(tw, (x + 2.0, 0, -2.0), (-1, 0, 0), (0, 0, -1)):
            qbox(tw, (lx, 1.4, 0.13), (1.7, 2.8, 0.26), "concrete_dark", "stone", "ZxXy")
            qbox(tw, (lx, 0.08, 0.36), (1.4, 0.16, 0.2), "concrete", "stone", "ZxXy")
        with frame(tw, (x + 2.0, 0, -2.26), (-1, 0, 0), (0, 0, -1)):
            door(tw, lx, 1.0, 2.1, col="steel_dark", sur=0.1, sur_col="steel_dark", glass=None,
                 double=False, panels=False, frame_d=0.06)
            qbox(tw, (lx, 2.45, 0.1), (0.3, 0.14, 0.2), "black", "metal", "ZxXyY")
            qbox(tw, (lx, 2.37, 0.12), (0.22, 0.04, 0.14), "glow_window", "glow", "y")
    # lintel: ashlar front and back, soffit, emblem
    qbox(tw, (0, 9, 0), (10, 2, 2.9), "concrete_dark", "stone", "yY")
    for zs in (1, -1):
        with frame(tw, (-5 * zs, 8, zs * 1.5), (zs, 0, 0), (0, 0, zs)):
            ashlar(tw, 10, 0, 2.0, 1.0, rng, "concrete", start=1)
    qbox(tw, (0, 10.1, 0), (10.4, 0.2, 3.2), "concrete", "stone", "xXzZyY")
    tw.rbox((0, 9, 1.6), (4.2, 1.7, 0.12), "white", 0, "stone", bevel=0.03)
    emblem(tw, (0, 9, 1.62), 0.78)
    dl, dr = Geo(), Geo()
    for dg, sx in ((dl, -1), (dr, 1)):
        cx = sx * 2.5
        qbox(dg, (cx, 4, 0), (4.96, 8, 0.4), "steel_dark", "metal", "xXyYzZ")
        for zs in (1, -1):
            zf = zs * 0.2
            # frame channels, stiffeners and a diagonal brace
            for xx in (cx - 2.35, cx + 2.35):
                qbox(dg, (xx, 4, zf + zs * 0.06), (0.25, 7.9, 0.12), "gunmetal", "metal", "xXyY" + ("Z" if zs > 0 else "z"))
            for yy in (0.2, 2.7, 5.3, 7.8):
                qbox(dg, (cx, yy, zf + zs * 0.06), (4.45, 0.25, 0.12), "gunmetal", "metal", "xXyY" + ("Z" if zs > 0 else "z"))
            for y0, y1 in ((0.32, 2.58), (2.82, 5.18), (5.42, 7.68)):
                a = v3(cx - sx * 2.1, y0, zf + zs * 0.05)
                b = v3(cx + sx * 2.1, y1, zf + zs * 0.05)
                beam(dg, a, b, 0.2, 0.1, "gunmetal", "metal", up=(0, 0, zs), faces="xXzZ")
            if zs > 0:
                rv = []
                for yy in (0.2, 2.7, 5.3, 7.8):
                    for k in range(8):
                        rv.append((cx - 2.0 + k * 0.57, yy, zf + 0.12))
                for xx in (cx - 2.35, cx + 2.35):
                    for k in range(1, 9):
                        rv.append((xx, k * 0.9 - 0.15, zf + 0.12))
                rivets(dg, rv, (0, 0, 1), "steel_dark", 0.03)
        # massive locking bar bracket on the meeting edge
        for yy in (2.0, 6.0):
            qbox(dg, (sx * 0.25, yy, 0.32), (0.4, 0.3, 0.24), "black", "metal", "xXyYZ")
    write_static(os.path.join(OUT, "gate.glb"), [("towers", tw), ("door_L", dl), ("door_R", dr)])
    collide("gate", ((-7, 5, 0), (4, 10, 4)), ((7, 5, 0), (4, 10, 4)))


def sring(c, rx, rz, n, p=2.0, phase=0.0):
    """Superellipse ring around the y axis (p=2: ellipse, larger p: squarer)."""
    c = v3(c)
    out = []
    for i in range(n):
        a = phase + 2 * math.pi * i / n
        ca, sa = math.cos(a), math.sin(a)
        x = rx * math.copysign(abs(ca) ** (2 / p), ca)
        z = rz * math.copysign(abs(sa) ** (2 / p), sa)
        out.append(c + v3(x, 0, z))
    return out


def statue():
    """Statue of the Supreme Director: a stepped marble pedestal and a bronze figure in greatcoat,
    peaked cap and riding boots, right arm raised and pointing ahead. The figure is a separate node so
    the game can topple it (pivot at its feet, y = 3.25; ropes are tied round its chest)."""
    base = Geo()
    base.rbox((0, 0.15, 0), (6.4, 0.3, 6.4), "concrete", 0, "stone", bevel=0.04)
    base.rbox((0, 0.45, 0), (5.9, 0.3, 5.9), "concrete", 0, "stone", bevel=0.04)
    qbox(base, (0, 0.72, 0), (5.2, 0.24, 5.2), "marble", "stone", "xXzZY")
    base.box((0, 0.92, 0), (5.2, 0.16, 5.2), "marble", 0, "stone", taper=(4.8 / 5.2, 4.8 / 5.2))
    qbox(base, (0, 1.85, 0), (4.8, 1.9, 4.8), "marble", "stone", "xXzZ")
    base.box((0, 2.9, 0), (4.8, 0.2, 4.8), "marble", 0, "stone", taper=(5.5 / 4.8, 5.5 / 4.8))
    base.rbox((0, 3.12, 0), (5.6, 0.26, 5.6), "concrete", 0, "stone", bevel=0.04)
    for zs in (1, -1):  # dedication plaque and a bronze emblem
        with frame(base, (0, 0, zs * 2.4), (zs, 0, 0), (0, 0, zs)):
            base.rbox((0, 1.45, 0.03), (3.0, 0.8, 0.06), "bronze_dark", 0, "metal", bevel=0.02)
            sign_text(base, random.Random(9), 0, 1.55, 0.06, 2.4, 0.22, "gold", 8)
            sign_text(base, random.Random(10), 0, 1.25, 0.06, 1.6, 0.14, "gold", 7)
    emblem(base, (0, 2.35, 2.41), 0.42, lit=False)
    # --- figure
    fig = Geo()
    s = 3.0  # 3x human scale
    B, D = "bronze", "bronze_dark"
    y0 = 3.25
    P = lambda x, y, z: v3(x * s, y0 + y * s, z * s)
    with frame(fig, (0, y0, 0), (s, 0, 0), (0, 0, s), up=(0, s, 0)):
        # boots and feet
        for sx, fz in ((1, 0.05), (-1, -0.04)):
            fx = 0.12 * sx
            fig.capsule((fx, 0.1, fz), (fx, 0.47, fz - 0.01), 0.062, 0.074, B, 0, "metal", sides=10, rings=2)
            fig.lathe((fx, 0.44, fz - 0.01), (0, 1, 0), [(0.08, 0), (0.082, 0.05), (0.07, 0.06)], D, 0, "metal",
                      sides=10, caps=False)
            fig.rbox((fx, 0.045, fz + 0.06), (0.11, 0.09, 0.27), B, 0, "metal", bevel=0.03, taper=(0.9, 0.8))
            fig.rbox((fx, 0.012, fz + 0.06), (0.12, 0.024, 0.29), D, 0, "metal", bevel=0.008)
        # greatcoat: superellipse rings from the flared hem up to the collar
        rings = []
        spec = [(0.38, 0.27, 0.21, 0.0, 2.0), (0.6, 0.235, 0.17, 0.0, 2.1), (0.85, 0.2, 0.135, 0.0, 2.2),
                (1.0, 0.172, 0.118, 0.0, 2.3), (1.17, 0.19, 0.125, 0.01, 2.4), (1.31, 0.215, 0.12, 0.005, 2.8),
                (1.41, 0.225, 0.105, -0.01, 3.2), (1.465, 0.15, 0.085, -0.01, 2.6), (1.5, 0.07, 0.065, 0.0, 2.0)]
        for y, rx, rz, cz, p in spec:
            rings.append(sring((0, y, cz), rx, rz, 16, p))
        loft(fig, rings, B, "metal", smooth=True, cap0=True, colors=[B] * 8)
        fig._oriented(sring((0, 0.381, 0), 0.268, 0.208, 16), v3(0, -1, 0), D, 0, "metal")
        # coat skirt split at the front and the hem seam
        quad(fig, [(-0.012, 0.38, 0.212), (0.012, 0.38, 0.212), (0.012, 0.98, 0.122), (-0.012, 0.98, 0.122)], D, "metal")
        # belt with buckle, cross strap
        loft(fig, [sring((0, 0.975, 0.0), 0.178, 0.124, 16, 2.3), sring((0, 1.03, 0.0), 0.18, 0.126, 16, 2.3)], D,
             "metal", smooth=True)
        fig.rbox((0, 1.0, 0.128), (0.06, 0.05, 0.02), B, 0, "metal", bevel=0.006)
        curve_tube(fig, [(-0.17, 1.0, 0.06), (-0.1, 1.15, 0.12), (0.0, 1.3, 0.128), (0.12, 1.42, 0.1)], 0.008, D,
                   sides=4)
        # double row of buttons, pocket flaps, shoulder boards
        for row in range(4):
            for sx in (-1, 1):
                fig.sphere((sx * 0.06, 0.62 + row * 0.12 if row < 2 else 1.08 + (row - 2) * 0.12,
                            0.17 - row * 0.012 if row < 2 else 0.128), 0.012, D, 0, "metal", rings=3, segs=5)
        for sx in (-1, 1):
            fig.rbox((sx * 0.12, 0.83, 0.13), (0.1, 0.035, 0.03), D, 0, "metal", bevel=0.008,
                     rot=euler_deg(-20, sx * -25, 0))
            fig.rbox((sx * 0.17, 1.445, -0.005), (0.11, 0.02, 0.07), D, 0, "metal", bevel=0.006,
                     rot=euler_deg(0, 0, sx * -12))
        # medals
        for k in range(3):
            fig.lathe((0.08 + k * 0.035, 1.25 - k * 0.005, 0.124), (0, 0.1, 1), [(0.014, 0), (0.014, 0.01)], "gold", 0,
                      "metal", sides=6)
        # turned-down collar
        loft(fig, [sring((0, 1.46, -0.005), 0.1, 0.085, 12), sring((0, 1.535, -0.005), 0.078, 0.07, 12),
                   sring((0, 1.5, -0.01), 0.11, 0.09, 12)], D, "metal", smooth=False)
        # neck and head
        fig.capsule((0, 1.5, 0.0), (0, 1.6, 0.01), 0.05, 0.05, B, 0, "metal", sides=8, rings=1)
        fig.sphere((0, 1.68, 0.012), (0.092, 0.112, 0.103), B, 0, "metal", rings=7, segs=10, smooth=True)
        fig.sphere((0, 1.62, 0.035), (0.075, 0.06, 0.078), B, 0, "metal", rings=4, segs=8, smooth=True)  # jaw
        fig.box((0, 1.672, 0.112), (0.032, 0.06, 0.035), B, 0, "metal", taper=(0.6, 0.3))  # nose
        fig.box((0, 1.712, 0.095), (0.12, 0.022, 0.03), D, 0, "metal")  # brow
        for sx in (-1, 1):
            fig.sphere((sx * 0.094, 1.68, 0.0), (0.016, 0.032, 0.022), B, 0, "metal", rings=3, segs=6, smooth=True)
        # peaked cap: band, raised crown, visor, badge
        loft(fig, [sring((0, 1.735, 0.005), 0.1, 0.11, 14), sring((0, 1.785, 0.008), 0.106, 0.117, 14),
                   sring((0, 1.83, 0.02), 0.135, 0.15, 14), sring((0, 1.852, 0.018), 0.126, 0.14, 14)], D, "metal",
             smooth=True, cap1=True, colors=[D, B, B])
        vis = [v3(0, 1.738, 0.1)]
        for i in range(9):
            a = math.pi * i / 8
            vis.append(v3(math.cos(a) * 0.1, 1.735 - math.sin(a) * 0.035, 0.1 + math.sin(a) * 0.09))
        for i in range(8):
            fig._oriented([vis[0], vis[i + 1], vis[i + 2]], v3(0, 1, 0.3), D, 0, "metal")
            fig._oriented([vis[0], vis[i + 1], vis[i + 2]], v3(0, -1, -0.3), D, 0, "metal")
        fig.lathe((0, 1.8, 0.125), (0, 0.2, 1), [(0.022, 0), (0.022, 0.012)], "gold", 0, "metal", sides=8)
        # right arm raised, pointing forward-up (the figure's right is -x)
        sh = v3(-0.2, 1.4, 0.0)
        el = v3(-0.28, 1.6, 0.21)
        wr = v3(-0.32, 1.76, 0.43)
        fig.capsule(sh, el, 0.068, 0.06, B, 0, "metal", sides=10, rings=2)
        fig.capsule(el, wr, 0.058, 0.05, B, 0, "metal", sides=10, rings=2)
        fig.lathe(wr - normalize(wr - el) * 0.06, wr - el, [(0.062, 0), (0.064, 0.05), (0.056, 0.06)], D, 0, "metal",
                  sides=10, caps=False)
        hd = normalize(wr - el)
        fig.rbox(wr + hd * 0.05, (0.07, 0.085, 0.06), B, 0, "metal", bevel=0.018, rot=rot_between((0, 1, 0), hd))
        fig.capsule(wr + hd * 0.08 + v3(0.01, 0.01, 0.0), wr + hd * 0.17 + v3(0.012, 0.012, 0.0), 0.013, 0.011, B, 0,
                    "metal", sides=6, rings=1)  # pointing index finger
        fig.capsule(wr + hd * 0.05 + v3(0.035, -0.01, 0.0), wr + hd * 0.09 + v3(0.03, 0.02, 0.0), 0.012, 0.011, B, 0,
                    "metal", sides=6, rings=1)  # thumb
        # left arm akimbo, fist on the hip
        sh = v3(0.2, 1.4, 0.0)
        el = v3(0.32, 1.18, -0.06)
        wr = v3(0.21, 1.03, 0.04)
        fig.capsule(sh, el, 0.068, 0.06, B, 0, "metal", sides=10, rings=2)
        fig.capsule(el, wr, 0.058, 0.05, B, 0, "metal", sides=10, rings=2)
        fig.lathe(wr - normalize(wr - el) * 0.06, wr - el, [(0.062, 0), (0.064, 0.05), (0.056, 0.06)], D, 0, "metal",
                  sides=10, caps=False)
        fig.sphere(wr + normalize(wr - el) * 0.04, (0.045, 0.05, 0.05), B, 0, "metal", rings=4, segs=7, smooth=True)
    write_static(os.path.join(OUT, "statue.glb"), [("pedestal", base), ("figure", fig)])
    collide("statue", ((0, 1.5, 0), (6.4, 3, 6.4)))


# ---------------------------------------------------------------------------
# Fortifications and street furniture
# ---------------------------------------------------------------------------

def pillow(g, c, size, color, rot=None, mat="cloth", segs=8, rings=5, e=0.35, sag=0.0):
    """Filled sack: a superellipsoid (rounded box) with smooth normals. size = full extents."""
    c = v3(c)
    hx, hy, hz = [s / 2 for s in size]
    R = np.eye(3) if rot is None else np.array(rot)
    f = lambda v, p: math.copysign(abs(v) ** p, v)
    rings_pts = []
    for i in range(rings + 1):
        phi = -math.pi / 2 + math.pi * i / rings
        row = []
        for j in range(segs):
            th = 2 * math.pi * j / segs
            x = hx * f(math.cos(phi), e) * f(math.cos(th), e)
            z = hz * f(math.cos(phi), e) * f(math.sin(th), e)
            y = hy * f(math.sin(phi), e)
            if sag and y > 0:  # the top settles in the middle
                y -= sag * (1 - (x / hx) ** 2)
            row.append(R @ v3(x, y, z) + c)
        rings_pts.append(row)
    # merge the pole rings into single points so the ends close
    rings_pts[0] = [sum(rings_pts[0], v3(0, 0, 0)) / segs] * segs
    rings_pts[-1] = [sum(rings_pts[-1], v3(0, 0, 0)) / segs] * segs
    loft(g, rings_pts, color, mat, smooth=True, center=c)


def sandbags():
    """Curved sandbag emplacement: four courses of individual filled bags in running bond."""
    g = Geo()
    rng = random.Random(3)
    r = 3.0
    for row in range(4):
        n = 7 - (row % 2)
        span = 70 if row < 3 else 62
        for i in range(n):
            a = math.radians(-span / 2 + span * (i + 0.5 + 0.5 * (row % 2) - 0.25 * (row % 2) * 2) / 7)
            x, z = math.sin(a) * r, math.cos(a) * r - r
            col = "sandbag" if rng.random() < 0.6 else "sandbag_dark"
            yaw = math.degrees(a) + rng.uniform(-4, 4)
            pillow(g, (x + rng.uniform(-0.02, 0.02), 0.13 + row * 0.245, z + rng.uniform(-0.03, 0.03)),
                   (0.82, 0.27, 0.5), col, rot=euler_deg(rng.uniform(-3, 3), yaw, rng.uniform(-3, 3)), sag=0.03)
            # tied end flap
            R = euler_deg(0, yaw, 0)
            end = v3(x, 0.13 + row * 0.245, z) + R @ v3(0.42 * (1 if i % 2 else -1), 0.02, 0)
            g.box(end, (0.06, 0.08, 0.16), col, 0, "cloth", rot=R, taper=(0.5, 0.7))
    write_static(os.path.join(OUT, "sandbags.glb"), g)
    collide("sandbags", ((0, 0.5, -0.4), (3.4, 1.0, 1.2)))


def plank(g, p0, p1, w, t, color, rng=None, up=(0, 0, 1)):
    beam(g, p0, p1, w, t, color, "cloth", up=up)


def barricade():
    """Makeshift street barricade: two timber trestles, nailed planks, a broken striped road barrier,
    an upturned table, a door, a chair and a tyre."""
    g = Geo()
    rng = random.Random(12)
    for sx in (-1, 1):  # X-trestles
        x = sx * 1.55
        for zs in (-1, 1):
            beam(g, (x, 0.0, zs * 0.45), (x, 1.15, -zs * 0.15), 0.1, 0.1, "wood_dark", "cloth", up=(1, 0, 0))
        beam(g, (x - 0.08, 0.55, -0.35), (x - 0.08, 0.55, 0.35), 0.06, 0.12, "wood", "cloth")
    # planks across the trestles
    for k, (y, tilt, col) in enumerate(((0.3, 2, "wood"), (0.62, -3, "wood_dark"), (0.98, 4, "wood"))):
        dy = math.tan(math.radians(tilt)) * 1.9
        plank(g, (-1.85, y - dy, 0.16), (1.85, y + dy, 0.16), 0.22, 0.04, col, up=(0, 0, 1))
    # striped road barrier plank (red / white), fixed slanted
    pts = [v3(-1.8, 0.72, 0.24), v3(1.7, 1.05, 0.24)]
    n = 7
    for i in range(n):
        a = pts[0] + (pts[1] - pts[0]) * i / n
        b = pts[0] + (pts[1] - pts[0]) * (i + 1) / n
        beam(g, a, b, 0.2, 0.06, "red" if i % 2 == 0 else "white", "cloth", up=(0, 0, 1))
    # upturned table behind: top vertical, legs pointing back
    g.rbox((-0.6, 0.55, -0.18), (1.2, 0.9, 0.05), "wood_dark", 0, "cloth", bevel=0.015, rot=euler_deg(-8, 0, 0))
    for sx in (-1, 1):
        for sy in (0.2, 0.92):
            g.tube((-0.6 + sx * 0.5, sy, -0.2), (-0.6 + sx * 0.5, sy + 0.03, -0.75), 0.03, 0.025, "wood", 0, "cloth",
                   sides=4)
    # an old panelled door leaning against the planks
    R = euler_deg(14, 8, 0)
    g.rbox(v3(0.9, 0.95, 0.3), (0.8, 1.9, 0.05), "dark_green", 0, "cloth", bevel=0.015, rot=R)
    for py in (0.55, 1.35):
        g.box(v3(0.9, 0.0, 0.3) + R @ v3(0, py, 0.03), (0.55, 0.55, 0.02), "olive_dark", 0, "cloth", rot=R)
    g.box(v3(0.9, 0.0, 0.3) + R @ v3(0.3, 0.95, 0.04), (0.04, 0.12, 0.04), "steel", 0, "metal", rot=R)
    # a chair on top, a tyre at the foot
    Rc = euler_deg(0, 25, 70)
    cpos = v3(-1.05, 1.32, -0.05)
    g.box(cpos, (0.42, 0.04, 0.42), "wood", 0, "cloth", rot=Rc)
    for sx in (-1, 1):
        for sz in (-1, 1):
            g.box(cpos + Rc @ v3(sx * 0.18, -0.22, sz * 0.18), (0.035, 0.44, 0.035), "wood_dark", 0, "cloth", rot=Rc)
    g.box(cpos + Rc @ v3(0, 0.25, -0.19), (0.4, 0.5, 0.03), "wood", 0, "cloth", rot=Rc)
    g.lathe((1.45, 0.12, -0.25), (0.15, 1, 0.1), [(0.2, -0.1), (0.3, -0.12), (0.34, -0.05), (0.34, 0.05), (0.3, 0.12),
                                                 (0.2, 0.1)], "tire", 0, "cloth", sides=10, caps=False, crease=70)
    # barbed wire draped along the top
    pts = [(-1.8, 1.12 + 0.05 * math.sin(i), 0.2 + 0.08 * math.cos(i * 1.7)) for i in range(0, 1)]
    pts = [(-1.8 + 3.6 * i / 12, 1.12 + 0.06 * math.sin(i * 1.3), 0.18 + 0.07 * math.cos(i * 1.9)) for i in range(13)]
    curve_tube(g, pts, 0.012, "steel", sides=3, smooth=False)
    write_static(os.path.join(OUT, "barricade.glb"), g)
    collide("barricade", ((0, 0.6, 0), (3.6, 1.2, 0.6)))


def ibeam(g, p0, p1, h, b, tf, tw, color, up, mat="metal"):
    """Steel I-beam from p0 to p1: web height h (along `up`), flange width b."""
    p0, p1 = v3(p0), v3(p1)
    a = normalize(p1 - p0)
    upv = normalize(v3(up) - a * np.dot(v3(up), a))
    side = np.cross(a, upv)
    for s in (1, -1):  # flanges
        o = upv * s * (h / 2 - tf / 2)
        beam(g, p0 + o, p1 + o, b, tf, color, mat, up=upv)
    beam(g, p0, p1, tw, h - 2 * tf, color, mat, up=upv, faces="xXzZ")


def hedgehog():
    """Czech hedgehog: three riveted steel I-beams crossing at right angles, gusset plates in the middle."""
    g = Geo()
    L = 2.0
    R = rot_between(v3(1, 1, 1), v3(0, 1, 0))
    c = v3(0, 0.6, 0)
    axes = [R @ v3(1, 0, 0), R @ v3(0, 1, 0), R @ v3(0, 0, 1)]
    cols = ["rust", "iron", "rust"]
    rng = random.Random(4)
    for i, a in enumerate(axes):
        up = axes[(i + 1) % 3]
        ibeam(g, c - a * L / 2, c + a * L / 2, 0.16, 0.12, 0.022, 0.014, cols[i], up)
        for t in (-0.75, 0.75):  # rivet rows near the ends
            p = c + a * t * L / 2
            sd = np.cross(a, up)
            rivets(g, [p + up * 0.081 + sd * 0.035, p + up * 0.081 - sd * 0.035,
                       p - up * 0.081 + sd * 0.035, p - up * 0.081 - sd * 0.035], up, "iron", 0.018)
        # rust streaks: a few darker plates on the webs
        sd = np.cross(a, up)
        for _ in range(2):
            t = rng.uniform(-0.8, 0.8)
            p = c + a * t * L / 2 + sd * 0.009
            beam(g, p - a * 0.15, p + a * 0.15, 0.002, 0.09, "brown_dark", "metal", up=up, faces="xX")
    # gusset plates bolted where the beams cross
    for i, a in enumerate(axes):
        g.box(c + a * 0.09, (0.22, 0.22, 0.03), "iron", 0, "metal", rot=rot_between(v3(0, 0, 1), a))
    rivets(g, [c + a * 0.105 + axes[(i + 1) % 3] * 0.06 for i, a in enumerate(axes)], (0, 1, 0), "iron", 0.02)
    write_static(os.path.join(OUT, "hedgehog.glb"), g)
    collide("hedgehog", ((0, 0.6, 0), (1.2, 1.2, 1.2)))


def crate():
    """Wooden supply crate: planked faces, edge battens, a diagonal brace, steel corners and a stencil."""
    g = Geo()
    s = 1.0
    h = s / 2
    qbox(g, (0, h, 0), (0.96, 0.96, 0.96), "brown_dark", "cloth")  # dark core shows in the plank gaps
    rng = random.Random(6)
    for o, r, n, width in faces(s, s):
        o, r, n = v3(o), v3(r), v3(n)
        with frame(g, o + n * -0.02, r, n):
            for k in range(4):  # vertical planks with gaps
                col = "wood" if rng.random() < 0.7 else "wood_dark"
                qbox(g, (0.125 + k * 0.25, h, 0.01), (0.235, 0.98, 0.02), col, "cloth", "ZxX")
            for y in (0.07, 0.93):  # battens
                g.rbox((0.5, y, 0.04), (0.98, 0.12, 0.04), "wood_dark", 0, "cloth", bevel=0.008)
            beam(g, (0.12, 0.13, 0.035), (0.88, 0.87, 0.035), 0.1, 0.03, "wood_dark", "cloth", up=(0, 0, 1),
                 faces="xXzZ")
            if n[2] > 0.5:  # stencil plate on the front
                qbox(g, (0.5, 0.5, 0.054), (0.42, 0.18, 0.005), "black", "cloth", "Z")
                sign_text(g, rng, 0.5, 0.5, 0.056, 0.36, 0.1, "cream", 4)
    # lid planks
    for k in range(4):
        qbox(g, (-0.375 + k * 0.25, s + 0.01, 0), (0.235, 0.02, 0.98), "wood" if k % 2 else "wood_dark", "cloth", "YxX")
    for z in (-0.43, 0.43):
        g.rbox((0, s + 0.035, z), (1.0, 0.03, 0.12), "wood_dark", 0, "cloth", bevel=0.008)
    # steel corner brackets (L-plates on the battens)
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                cy = 0.5 + sy * 0.5 - sy * 0.075
                qbox(g, (sx * 0.547, cy, sz * 0.47), (0.012, 0.15, 0.15), "steel_dark", "metal", "xXyYzZ")
                qbox(g, (sx * 0.47, cy, sz * 0.547), (0.15, 0.15, 0.012), "steel_dark", "metal", "xXyYzZ")
                if sy > 0:
                    qbox(g, (sx * 0.47, 1.056, sz * 0.47), (0.15, 0.012, 0.15), "steel_dark", "metal", "xXyYzZ")
    write_static(os.path.join(OUT, "crate.glb"), g)
    collide("crate", ((0, 0.5, 0), (1, 1, 1)))


def barrel():
    """200-litre oil drum: chimes, two rolling hoops, a recessed lid with bungs, hazard label, scuffs."""
    g = Geo()
    R0 = 0.37
    prof = [(R0 - 0.01, 0.0), (R0 + 0.012, 0.01), (R0 + 0.012, 0.035), (R0, 0.05), (R0, 0.33), (R0 + 0.016, 0.345),
            (R0 + 0.016, 0.37), (R0, 0.385), (R0, 0.71), (R0 + 0.016, 0.725), (R0 + 0.016, 0.75), (R0, 0.765),
            (R0, 1.05), (R0 + 0.012, 1.065), (R0 + 0.012, 1.09), (R0 - 0.005, 1.1), (R0 - 0.02, 1.08), (0.0, 1.08)]
    cols = []
    for i in range(len(prof) - 1):
        cols.append("barrel_red")
    g.lathe((0, 0, 0), (0, 1, 0), prof, "barrel_red", 0, "metal", sides=16, caps=True, crease=35, colors=cols)
    # bungs on the lid
    g.lathe((0.2, 1.08, 0.05), (0, 1, 0), [(0.045, 0), (0.045, 0.02), (0.03, 0.025)], "steel_dark", 0, "metal",
            sides=8)
    g.lathe((-0.22, 1.08, -0.08), (0, 1, 0), [(0.03, 0), (0.03, 0.015)], "steel_dark", 0, "metal", sides=6)
    # hazard label (wrapped on the drum) and a white band
    cyl = lambda ang, y, rr=R0 + 0.003: v3(math.sin(ang) * rr, y, math.cos(ang) * rr)
    dlt = 0.13
    ca = dlt / R0
    corners = [cyl(-ca, 0.56), cyl(0, 0.56 - dlt), cyl(ca, 0.56), cyl(0, 0.56 + dlt)]
    for i in range(4):
        g._oriented([cyl(0, 0.56), corners[i], corners[(i + 1) % 4]], v3(0, 0, 1), "yellow", 0, "cloth")
    quad(g, [cyl(-0.09, 0.51, R0 + 0.005), cyl(0.09, 0.51, R0 + 0.005), cyl(0.09, 0.6, R0 + 0.005),
             cyl(-0.09, 0.6, R0 + 0.005)], "black", "cloth")
    g.lathe((0, 0.86, 0), (0, 1, 0), [(R0 + 0.002, 0), (R0 + 0.002, 0.06)], "white", 0, "metal", sides=16, caps=False)
    # rust / scuff patches
    rng = random.Random(2)
    for _ in range(5):
        a = rng.uniform(0, 2 * math.pi)
        y = rng.uniform(0.08, 1.0)
        n = v3(math.sin(a), 0, math.cos(a))
        r = n.copy()
        r = v3(math.cos(a), 0, -math.sin(a))
        c = n * (R0 + 0.003) + v3(0, y, 0)
        sz = rng.uniform(0.04, 0.09)
        quad(g, [c - r * sz - v3(0, sz * 0.7, 0), c + r * sz - v3(0, sz, 0), c + r * sz * 0.8 + v3(0, sz * 0.8, 0),
                 c - r * sz * 0.6 + v3(0, sz * 0.6, 0)], rng.choice(["rust", "brown_dark"]), "metal")
    write_static(os.path.join(OUT, "barrel.glb"), g)
    collide("barrel", ((0, 0.55, 0), (0.76, 1.1, 0.76)))


def lamp():
    """Cast-iron street lamp: moulded base, fluted lower shaft, collars, a swan-neck arm with a scroll
    and a bell shade with a glowing glass bowl (head at ~5 m, 0.9 m out over the street, +z)."""
    g = Geo()
    C = "black"
    g.lathe((0, 0, 0), (0, 1, 0), [(0.22, 0.0), (0.22, 0.08), (0.19, 0.12), (0.17, 0.3), (0.2, 0.36), (0.13, 0.48),
                                   (0.11, 0.62), (0.14, 0.68), (0.1, 0.74)], C, 0, "metal", sides=10, caps=False,
            crease=45)
    fluted_shaft(g, (0, 0.74, 0), 1.3, 0.09, 0.08, C, flutes=8, mat="metal")
    g.lathe((0, 2.02, 0), (0, 1, 0), [(0.08, 0), (0.115, 0.04), (0.115, 0.08), (0.075, 0.13)], C, 0, "metal", sides=8,
            caps=False)
    g.lathe((0, 2.15, 0), (0, 1, 0), [(0.072, 0), (0.055, 2.9)], C, 0, "metal", sides=8, caps=False)
    g.lathe((0, 3.6, 0), (0, 1, 0), [(0.065, 0), (0.09, 0.04), (0.065, 0.08)], C, 0, "metal", sides=8, caps=False)
    g.lathe((0, 5.05, 0), (0, 1, 0), [(0.055, 0), (0.085, 0.05), (0.06, 0.12), (0.04, 0.22), (0.0, 0.32)], C, 0,
            "metal", sides=8, caps=False)  # finial
    # swan neck to the head
    pts = []
    for i in range(9):
        t = i / 8
        a = math.pi * t
        pts.append((0, 4.9 + math.sin(a) * 0.32 + t * 0.1, (1 - math.cos(a)) * 0.45))
    curve_tube(g, pts, 0.04, C, sides=6, r_end=0.035)
    # decorative scroll under the arm
    sc = []
    for i in range(13):
        t = i / 12
        a = math.pi * 1.6 * t
        rr = 0.16 * (1 - 0.6 * t)
        sc.append((0, 4.75 + 0.12 * t + math.sin(a) * rr, 0.06 + t * 0.35 + (1 - math.cos(a)) * rr * 0.6))
    curve_tube(g, sc, 0.017, C, sides=4)
    # head: bell shade with a glowing bowl underneath
    hx, hz = 0.0, 0.9
    g.lathe((hx, 5.0, hz), (0, 1, 0), [(0.06, 0.38), (0.06, 0.32), (0.1, 0.28), (0.24, 0.12), (0.3, 0.04), (0.31, 0.0),
                                       (0.28, -0.01)], C, 0, "metal", sides=12, caps=False, crease=50)
    g.lathe((hx, 5.0, hz), (0, 1, 0), [(0.27, -0.005), (0.22, 0.1), (0.0, 0.14)], "charcoal", 0, "metal", sides=12,
            caps=False)  # inside of the shade
    g.lathe((hx, 5.0, hz), (0, 1, 0), [(0.0, -0.17), (0.12, -0.15), (0.2, -0.08), (0.22, 0.0)], "glow_window", 0,
            "glow", sides=12, caps=False)
    g.lathe((hx, 5.38, hz), (0, 1, 0), [(0.03, 0), (0.0, 0.08)], C, 0, "metal", sides=6, caps=False)
    write_static(os.path.join(OUT, "lamp.glb"), g)
    collide("lamp", ((0, 2.5, 0), (0.3, 5, 0.3)))


def horn_speaker(g, base, direction, length, mouth, col="army"):
    """Re-entrant horn loudspeaker: driver housing at the back, flared bell, hollow mouth with a lip."""
    d = normalize(v3(direction))
    base = v3(base)
    prof = [(0.07, -0.22), (0.1, -0.2), (0.11, -0.12), (0.09, -0.05), (0.075, 0.0)]
    g.lathe(base, d, prof, "gunmetal", 0, "metal", sides=10, caps=True, crease=60)
    out = []
    for i in range(7):
        t = i / 6
        out.append((0.075 + (mouth - 0.075) * t ** 2.2, length * t))
    out.append((mouth + 0.02, length + 0.01))
    out.append((mouth - 0.01, length + 0.005))
    g.lathe(base, d, out, col, 0, "metal", sides=12, caps=False, crease=60)
    inner = [(mouth - 0.01, length + 0.005)]
    for i in range(6, -1, -1):
        t = i / 6
        inner.append((max(0.04, 0.06 + (mouth - 0.075) * t ** 2.2 - 0.012), length * t - 0.01))
    g.lathe(base, d, inner, "olive_dark", 0, "metal", sides=12, caps=False, crease=60)


def loudspeaker():
    """Propaganda loudspeaker pole: flanged steel pole, a yoke with two horn speakers at ~6 m,
    a junction box with conduit and the regime's plate."""
    g = Geo()
    g.lathe((0, 0, 0), (0, 1, 0), [(0.26, 0.0), (0.26, 0.04), (0.16, 0.06), (0.14, 0.4), (0.1, 0.46)], "steel_dark",
            0, "metal", sides=10, caps=False, crease=45)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        g.lathe((math.cos(a) * 0.2, 0.04, math.sin(a) * 0.2), (0, 1, 0), [(0.025, 0), (0.025, 0.03), (0.0, 0.04)],
                "gunmetal", 0, "metal", sides=6, caps=False)
    g.lathe((0, 0.46, 0), (0, 1, 0), [(0.09, 0), (0.07, 6.1), (0.0, 6.12)], "steel_dark", 0, "metal", sides=8,
            caps=False, crease=60)
    for y in (2.6, 4.2):
        g.lathe((0, y, 0), (0, 1, 0), [(0.09, 0), (0.1, 0.03), (0.1, 0.09), (0.085, 0.12)], "gunmetal", 0, "metal",
                sides=8, caps=False)
    # yoke and the horns
    beam(g, (-0.55, 5.86, 0), (0.55, 5.86, 0), 0.07, 0.07, "steel_dark", "metal", up=(0, 0, 1))
    for sx in (-1, 1):
        x = sx * 0.45
        beam(g, (x, 5.86, 0), (x, 6.08, 0), 0.04, 0.04, "steel_dark", "metal", up=(0, 0, 1))
        horn_speaker(g, (x, 5.96, -0.02), (sx * 0.12, 0.05, 1.0), 0.75, 0.33)
    # junction box with conduit up the pole
    g.rbox((0, 2.2, 0.15), (0.36, 0.48, 0.18), "army", 0, "metal", bevel=0.02)
    qbox(g, (0, 2.2, 0.241), (0.3, 0.42, 0.005), "olive_dark", "metal", "Z")
    qbox(g, (0.12, 2.2, 0.25), (0.03, 0.08, 0.02), "steel", "metal")
    g.box((0, 2.32, 0.244), (0.12, 0.12, 0.004), "yellow", 0, "cloth", rot=euler_deg(0, 0, 45))
    g.tube((0.06, 2.44, 0.12), (0.06, 5.82, 0.09), 0.018, 0.018, "black", 0, "metal", sides=4)
    for sx in (-1, 1):
        curve_tube(g, [(0.06, 5.82, 0.09), (sx * 0.2, 5.92, 0.0), (sx * 0.4, 5.92, -0.2)], 0.014, "black", sides=4)
    # the regime plate
    g.rbox((0, 4.75, 0.11), (0.62, 0.62, 0.04), "red", 0, "metal", bevel=0.015)
    emblem(g, (0, 4.75, 0.13), 0.24)
    for sy in (-1, 1):
        beam(g, (0, 4.75 + sy * 0.2, 0.0), (0, 4.75 + sy * 0.2, 0.1), 0.05, 0.03, "steel_dark", "metal")
    write_static(os.path.join(OUT, "loudspeaker.glb"), g)
    collide("loudspeaker", ((0, 3.0, 0), (0.3, 6, 0.3)))


def watchtower():
    """Timber guard tower. Two nodes at the model origin for the collapse effect: "base" (footings, legs,
    cross-bracing, ladder: everything below the platform) and "top" (deck, parapet, roof posts, roof,
    searchlight). The deck is at 7.225 m (a sniper stands on it)."""
    b = Geo()
    rng = random.Random(14)
    legs = []
    for sx in (-1, 1):
        for sz in (-1, 1):
            p0, p1 = v3(sx * 1.6, 0.3, sz * 1.6), v3(sx * 1.22, 7.0, sz * 1.22)
            legs.append((p0, p1))
            b.rbox((sx * 1.6, 0.18, sz * 1.6), (0.55, 0.36, 0.55), "concrete", 0, "stone", bevel=0.04,
                   taper=(0.8, 0.8))
            beam(b, p0 - v3(0, 0.25, 0), p1, 0.2, 0.2, "wood_dark", "cloth")
            for y in (0.5, 0.62):  # steel shoe bolts
                p = p0 + (p1 - p0) * ((y - 0.3) / 6.7)
                b.tube(p - v3(0.13 * sx, 0, 0), p + v3(0.13 * sx, 0, 0), 0.02, 0.02, "steel_dark", 0, "metal", sides=4)
    lp = lambda i, y: legs[i][0] + (legs[i][1] - legs[i][0]) * ((y - 0.3) / 6.7)
    sides = [(0, 1), (1, 3), (3, 2), (2, 0)]
    tiers = [0.9, 3.0, 5.0, 6.9]
    for ia, ib in sides:  # girts and X-bracing per tier
        for t, y in enumerate(tiers):
            pa, pb = lp(ia, y), lp(ib, y)
            out = normalize((pa + pb) / 2 * v3(1, 0, 1)) * 0.13
            beam(b, pa + out, pb + out, 0.16, 0.09, "wood", "cloth", up=(0, 1, 0))
            if t < 3:
                y2 = tiers[t + 1]
                for p, q in ((lp(ia, y), lp(ib, y2)), (lp(ib, y), lp(ia, y2))):
                    beam(b, p + out * 1.6, q + out * 1.6, 0.13, 0.06, "wood_dark" if t % 2 else "wood", "cloth",
                         up=(0, 1, 0))
    # ladder on the -z side, up to a hatch in the deck
    lz = -1.0
    for sx in (-0.25, 0.25):
        beam(b, (sx, 0.0, lz - 0.55), (sx, 7.0, lz + 0.35), 0.07, 0.09, "wood", "cloth")
    for k in range(1, 21):
        t = k / 21
        beam(b, (-0.25, 7.0 * t, lz - 0.55 + 0.9 * t), (0.25, 7.0 * t, lz - 0.55 + 0.9 * t), 0.045, 0.045, "wood_dark",
             "cloth", up=(0, 1, 0))
    t = Geo()
    # deck: joists, planks with gaps, trap door
    for k in (-1.4, 0.0, 1.4):
        beam(t, (-1.75, 6.98, k), (1.75, 6.98, k), 0.12, 0.2, "wood_dark", "cloth", up=(0, 1, 0))
    n = 12
    for i in range(n):
        x = -1.8 + 3.6 * (i + 0.5) / n
        col = "wood" if rng.random() < 0.7 else "wood_dark"
        qbox(t, (x, 7.15, 0), (3.6 / n - 0.03, 0.15, 3.6), col, "cloth", "YyxXzZ")
    qbox(t, (0, 7.12, 0), (3.6, 0.12, 3.6), "brown_dark", "cloth", "y")
    qbox(t, (0, 7.228, -0.85), (0.8, 0.01, 0.7), "wood_dark", "cloth", "Y")  # hatch
    # parapet: posts, rails and horizontal boards (low, so the sniper stays visible)
    for o, r, nn, width in faces(3.6, 3.6):
        o, r, nn = v3(o), v3(r), v3(nn)
        with frame(t, o + v3(0, 7.225, 0), r, nn):
            for k in range(3):
                qbox(t, (1.8, 0.12 + k * 0.2, -0.04), (3.6, 0.17, 0.05), "wood_dark" if k % 2 else "wood", "cloth",
                     "zZyYxX")
            qbox(t, (1.8, 0.7, -0.03), (3.7, 0.08, 0.14), "wood", "cloth", "zZyYxX")
            qbox(t, (1.2, 0.3, 0.0), (0.12, 0.6, 0.03), "wood_dark", "cloth", "ZxX")
    for sx in (-1, 1):
        for sz in (-1, 1):
            beam(t, (sx * 1.72, 7.0, sz * 1.72), (sx * 1.72, 9.75, sz * 1.72), 0.13, 0.13, "wood_dark", "cloth")
            for d in ((1, 0), (0, 1)):  # knee braces under the roof
                p = v3(sx * 1.72, 9.2, sz * 1.72)
                q = v3(sx * 1.72 - d[0] * sx * 0.55, 9.72, sz * 1.72 - d[1] * sz * 0.55)
                beam(t, p, q, 0.08, 0.08, "wood", "cloth")
    for o, r, nn, width in faces(3.44, 3.44):  # roof plates
        o, r, nn = v3(o), v3(r), v3(nn)
        mid = o + r * width / 2 + v3(0, 9.78, 0)
        beam(t, mid - r * 1.78, mid + r * 1.78, 0.12, 0.16, "wood_dark", "cloth", up=(0, 1, 0))
    # pyramid roof of corrugated sheet with overhang
    apex = v3(0, 10.75, 0)
    eav = 2.35
    cs = [v3(-eav, 9.82, -eav), v3(eav, 9.82, -eav), v3(eav, 9.82, eav), v3(-eav, 9.82, eav)]
    for i in range(4):
        a, c2 = cs[i], cs[(i + 1) % 4]
        nn = normalize(np.cross(c2 - a, apex - a))
        if nn[1] < 0:
            nn = -nn
        for k in range(8):  # corrugation ridges
            t0, t1 = k / 8, (k + 1) / 8
            pa, pb = a + (c2 - a) * t0, a + (c2 - a) * t1
            pm = (pa + pb) / 2 + nn * 0.04
            col = "roof_dark" if k % 2 else "iron"
            for p, q in ((pa, pm), (pm, pb)):
                tp = apex + (p - apex) * 0.02
                tq = apex + (q - apex) * 0.02
                t._oriented([p, q, tq, tp], nn, col, 0, "metal")
        t._oriented([a, apex, c2], -nn, "brown_dark", 0, "cloth")  # underside
    t.lathe((0, 10.72, 0), (0, 1, 0), [(0.09, 0), (0.0, 0.12)], "iron", 0, "metal", sides=6, caps=True)
    # searchlight on a yoke at the front corner
    sp = v3(1.25, 7.95, 1.25)
    beam(t, (1.25, 7.0, 1.72), (1.25, 7.85, 1.72), 0.1, 0.1, "steel_dark", "metal")
    t.lathe(sp + v3(0, -0.1, 0), (0, 1, 0), [(0.12, 0), (0.12, 0.08)], "steel_dark", 0, "metal", sides=8)
    for sx in (-1, 1):
        beam(t, sp + v3(sx * 0.3, -0.05, 0), sp + v3(sx * 0.3, 0.35, 0), 0.05, 0.05, "steel_dark", "metal")
    lc = sp + v3(0, 0.3, 0)
    ld = normalize(v3(0.6, -0.25, 1.0))
    t.lathe(lc - ld * 0.3, ld, [(0.0, -0.02), (0.15, 0.0), (0.24, 0.12), (0.27, 0.45), (0.29, 0.5), (0.28, 0.53)],
            "gunmetal", 0, "metal", sides=12, caps=False, crease=50)
    t.lathe(lc - ld * 0.3, ld, [(0.26, 0.515), (0.0, 0.5)], "glow_white", 0, "glow", sides=12, caps=False)
    t.tube(lc - ld * 0.3 + v3(0, 0.0, 0), lc - ld * 0.3 + v3(0, -0.12, 0) - ld * 0.1, 0.04, 0.03, "steel_dark", 0,
           "metal", sides=5)
    write_static(os.path.join(OUT, "watchtower.glb"), [("base", b), ("top", t)])
    collide("watchtower", ((0, 3.5, 0), (3.0, 7, 3.0)))


def booth():
    """Guard booth with a boom barrier: plinth, banded walls with framed windows, a door, a flat roof with a
    drip edge and a lamp; striped boom on a post with counterweight and a fork rest."""
    g = Geo()
    rng = random.Random(15)
    qbox(g, (0, 0.1, 0), (2.4, 0.2, 2.4), "concrete_dark", "stone", "xXzZY")
    qbox(g, (0, 1.4, 0), (2.2, 2.4, 2.2), "white", "stone", "xXzZ")
    for y in (0.65, 1.0):
        qbox(g, (0, y, 0), (2.24, 0.18, 2.24), "red", "stone", "xXzZyY")
    for i, (o, r, n, width) in enumerate(faces(2.2, 2.2)):
        o, r, n = v3(o), v3(r), v3(n)
        with frame(g, o, r, n):
            if i == 1:
                door(g, 1.1, 0.8, 2.0, col="steel_dark", sur=0.06, sur_col="black", double=False, glass="window",
                     panels=False, frame_d=0.06)
                continue
            window(g, None, rng, 1.1, 1.35, 1.5, 0.85, 0.5, sur=0.06, sur_col="black", sash="black", sill=True,
                   transom=0, curtains=0)
    g.rbox((0, 2.68, 0), (2.9, 0.16, 2.9), "black", 0, "stone", bevel=0.03)
    qbox(g, (0, 2.79, 0), (2.5, 0.08, 2.5), "charcoal", "stone", "xXzZY")
    g.box((0.9, 2.45, 1.32), (0.2, 0.12, 0.2), "glow_window", 0, "glow", taper=(0.7, 0.7))
    g.box((0.9, 2.53, 1.25), (0.26, 0.06, 0.34), "black", 0, "metal")
    # boom barrier
    g.rbox((1.4, 0.55, 1.5), (0.3, 1.1, 0.3), "black", 0, "metal", bevel=0.03)
    g.tube((1.4, 1.0, 1.32), (1.4, 1.0, 1.68), 0.07, 0.07, "steel_dark", 0, "metal", sides=8)
    g.rbox((1.0, 1.0, 1.5), (0.6, 0.3, 0.2), "black", 0, "metal", bevel=0.03)  # counterweight
    for i in range(6):
        x0 = 1.55 + i * 0.68
        g.tube((x0, 1.0, 1.5), (x0 + 0.68, 1.0, 1.5), 0.06, 0.055, "red" if i % 2 == 0 else "white", 0, "cloth",
               sides=8, smooth=True, caps=(i == 5))
    beam(g, (5.6, 0.0, 1.5), (5.6, 0.88, 1.5), 0.08, 0.08, "black", "metal")
    for sz in (-1, 1):
        beam(g, (5.6, 0.86, 1.5 + sz * 0.06), (5.6, 1.06, 1.5 + sz * 0.1), 0.03, 0.03, "black", "metal")
    write_static(os.path.join(OUT, "booth.glb"), g)
    collide("booth", ((0, 1.3, 0), (2.3, 2.6, 2.3)))


# ---------------------------------------------------------------------------
# Vehicles
# ---------------------------------------------------------------------------

def hull_ring(z, yb, xb, y1, x1, yf, xf, yt, xt):
    """Armoured hull cross-section at z (12 points, chamfered sponson and roof edges)."""
    half = [(xb, yb), (x1, y1), (xf, yf - 0.03), (xf - 0.03, yf + 0.04), (xt + 0.05, yt - 0.05), (xt, yt)]
    pts = half + [(-x, y) for x, y in reversed(half)]
    return [v3(x, y, z) for x, y in pts]


def wheel(g, c, side, r=0.55, w=0.36, tyre="tire", hub="army", rim_r=0.33, sides=10, flat=False):
    """Tyre (lathe round the axle) with a stepped hub; `side` = +1 / -1 is the outward x direction."""
    ax = v3(side, 0, 0)
    c = v3(c)
    k = 0.92 if flat else 1.0
    prof = [(rim_r, -w / 2 + 0.01), (r * 0.9, -w / 2), (r * k, -w * 0.28), (r * k, w * 0.28), (r * 0.9, w / 2),
            (rim_r, w / 2 - 0.01)]
    g.lathe(c, ax, prof, tyre, 0, "cloth", sides=sides, caps=False, crease=55)
    g.lathe(c, ax, [(rim_r, w / 2 - 0.01), (rim_r * 0.45, w / 2 + 0.03), (0.0, w / 2 + 0.07)], hub, 0, "metal",
            sides=sides, caps=False, crease=30)


def apc():
    """Eight-wheeled armoured car of the Directorate (cover / wreck / the "Iron Fist" mid-boss):
    sloped and chamfered armour plates, vision blocks, hatches, headlights, tools, exhaust, jerry cans.
    The turret is a separate node centred on x = z = 0 so the game can rotate it."""
    g = Geo()
    A = "army"
    secs = [
        hull_ring(-2.95, 0.78, 0.78, 1.02, 1.0, 1.3, 1.28, 2.02, 0.96),
        hull_ring(-2.72, 0.52, 0.85, 0.96, 1.15, 1.33, 1.4, 2.3, 1.08),
        hull_ring(1.25, 0.52, 0.85, 0.96, 1.15, 1.33, 1.4, 2.3, 1.08),
        hull_ring(2.25, 0.56, 0.85, 0.98, 1.13, 1.32, 1.38, 1.76, 1.04),
        hull_ring(2.92, 0.98, 0.78, 1.1, 1.02, 1.3, 1.2, 1.46, 0.92),
    ]
    loft(g, secs, A, "metal", smooth=False, cap0=True, cap1=True)
    # wheels
    for sx in (-1, 1):
        for z in (-2.05, -0.95, 0.75, 1.85):
            wheel(g, (sx * 1.2, 0.55, z), sx)
        # mudflaps behind each axle pair and a side door between the axle pairs
        for z in (-2.62, 0.18):
            qbox(g, (sx * 1.25, 0.72, z), (0.3, 0.38, 0.03), "rubber", "cloth", "xXyzZ")
        with frame(g, (sx * 1.38, 0, -0.1), (0, 0, -sx), (sx, 0, 0)):
            g._oriented([v3(-0.45, 1.36, 0.0), v3(0.45, 1.36, 0.0), v3(0.4, 2.05, -0.08), v3(-0.4, 2.05, -0.08)],
                        v3(0, 0.1, 1), A, 0, "metal")
            qbox(g, (0.3, 1.6, 0.02), (0.08, 0.1, 0.04), "steel_dark", "metal", "ZxXyY")
        # firing ports and vision blocks along the upper side
        for z in (-1.9, -1.1, 0.7):
            p = v3(sx * 1.235, 1.82, z)
            g.box(p, (0.06, 0.13, 0.13), "gunmetal", 0, "metal", rot=euler_deg(0, 0, sx * 17), taper=(0.6, 0.7))
        # tools: shovel and crowbar on the side
        beam(g, (sx * 1.3, 1.52, -1.6), (sx * 1.3, 1.52, -0.3), 0.04, 0.04, "wood", "cloth", up=(sx, 0, 0))
        g.box((sx * 1.31, 1.52, -1.75), (0.02, 0.18, 0.3), "steel_dark", 0, "metal")
        beam(g, (sx * 1.3, 1.62, 0.2), (sx * 1.3, 1.62, 1.3), 0.035, 0.035, "steel_dark", "metal", up=(sx, 0, 0))
        # tactical number
        with frame(g, (sx * 1.255, 0, 1.6), (0, 0, -sx), (sx, 0, 0)):
            sign_text(g, random.Random(40 + sx), 0.0, 1.95, -0.04, 0.6, 0.16, "white", 3)
    # front: vision blocks with armoured covers, headlights with guards, tow hooks, marker light
    for sx in (-1, 1):
        p = v3(sx * 0.45, 1.95, 2.55)
        qbox(g, p, (0.42, 0.12, 0.1), "black", "metal", "xXyYZ", rot=euler_deg(-45, 0, 0))
        qbox(g, p + v3(0, 0.09, -0.06), (0.5, 0.05, 0.22), A, "metal", "xXyYzZ", rot=euler_deg(-30, 0, 0))
        hl = v3(sx * 0.82, 1.42, 2.84)
        g.lathe(hl, (0, -0.1, 1), [(0.0, -0.1), (0.1, -0.09), (0.12, 0.0)], "gunmetal", 0, "metal", sides=8)
        g.lathe(hl, (0, -0.1, 1), [(0.11, 0.0), (0.0, 0.01)], "glow_white", 0, "glow", sides=8, caps=False)
        g.tube(hl + v3(-0.14, 0.1, 0.0), hl + v3(-0.14, -0.1, 0.06), 0.012, 0.012, "steel_dark", 0, "metal", sides=4)
        g.tube(hl + v3(0.14, 0.1, 0.0), hl + v3(0.14, -0.1, 0.06), 0.012, 0.012, "steel_dark", 0, "metal", sides=4)
        qbox(g, (sx * 0.55, 0.95, 2.93), (0.12, 0.14, 0.1), "black", "metal", "xXyYZ")
        qbox(g, (sx * 0.6, 0.85, -2.98), (0.12, 0.14, 0.1), "black", "metal", "xXyYz")
    g.box((-0.95, 1.36, 2.85), (0.1, 0.07, 0.06), "glow_red", 0, "glow")  # convoy marker light
    # roof: driver and commander hatches, troop hatches, intake grille, antenna mount
    for x, z, r in ((-0.45, 1.75, 0.26), (0.45, 1.75, 0.26), (-0.5, -1.4, 0.3), (0.5, -1.4, 0.3)):
        g.lathe((x, 2.3 if z < 1.3 else 2.3 - (z - 1.25) * 0.54, z), (0, 1, 0.0 if z < 1.3 else 0.5),
                [(r, 0), (r - 0.03, 0.06), (0.0, 0.07)], A, 0, "metal", sides=8, caps=False, crease=45)
    for k in range(6):
        qbox(g, (0, 2.31, -2.1 + k * 0.12), (1.2, 0.03, 0.05), "black", "metal", "YzZ")
    # rear: exhaust, jerry cans, spare wheel holder
    g.tube((1.0, 1.5, -2.86), (1.0, 2.0, -2.9), 0.09, 0.09, "rust", 0, "metal", sides=8, smooth=True)
    g.tube((1.0, 2.0, -2.9), (1.0, 2.2, -2.9), 0.06, 0.05, "black", 0, "metal", sides=6)
    for x in (-0.75, -0.35):
        g.rbox((x, 1.45, -2.98), (0.34, 0.46, 0.15), "olive_dark", 0, "metal", bevel=0.03)
    beam(g, (-0.9, 1.72, -2.98), (-0.2, 1.72, -2.98), 0.04, 0.04, "steel_dark", "metal")
    g.tube((-0.7, 2.0, -2.5), (-0.7, 3.8, -2.55), 0.015, 0.01, "steel_dark", 0, "metal", sides=4)
    # turret: separate node centred on x = z = 0
    t = Geo()
    t.lathe((0, 2.28, 0), (0, 1, 0), [(0.86, 0.0), (0.86, 0.06), (0.8, 0.1), (0.62, 0.6), (0.52, 0.7), (0.0, 0.72)],
            A, 0, "metal", sides=12, smooth=False, caps=False)
    t.lathe((0.15, 2.96, -0.25), (0, 1, 0), [(0.36, 0), (0.36, 0.13), (0.32, 0.16), (0.3, 0.2), (0.0, 0.21)],
            "steel_dark", 0, "metal", sides=10, caps=False, crease=45)  # commander's cupola and hatch
    t.box((0.15, 3.2, -0.55), (0.1, 0.12, 0.08), "steel_dark", 0, "metal")
    for a in (-0.5, 0.0, 0.5):
        pp = v3(math.sin(a) * 0.48, 2.93, math.cos(a) * 0.48)
        t.box(pp, (0.12, 0.1, 0.08), "black", 0, "metal", rot=euler_deg(0, math.degrees(a), 0))
    # mantlet, heavy machine gun with a perforated jacket, coaxial gun
    t.rbox((0, 2.68, 0.62), (0.5, 0.36, 0.3), A, 0, "metal", bevel=0.05)
    t.lathe((0.0, 2.68, 0.75), (0, 0, 1), [(0.1, 0), (0.09, 0.1), (0.07, 0.12), (0.07, 0.75), (0.055, 0.78),
                                          (0.045, 1.65), (0.06, 1.68), (0.06, 1.78), (0.03, 1.8)], "gunmetal", 0,
            "metal", sides=6, caps=True, crease=45)
    for k in range(3):
        t.lathe((0.0, 2.68, 0.98 + k * 0.18), (0, 0, 1), [(0.075, 0), (0.075, 0.05)], "black", 0, "metal", sides=6,
                caps=False)
    t.tube((0.18, 2.62, 0.7), (0.18, 2.62, 1.45), 0.03, 0.025, "gunmetal", 0, "metal", sides=6)
    # smoke dischargers and a turret searchlight
    for sx in (-1, 1):
        for k in range(2):
            a = sx * (1.2 + k * 0.18)
            p = v3(math.sin(a) * 0.68, 2.7, math.cos(a) * 0.68)
            t.tube(p, p + v3(math.sin(a) * 0.18, 0.12, math.cos(a) * 0.18), 0.045, 0.045, "steel_dark", 0, "metal",
                   sides=5)
    t.lathe((-0.55, 2.86, 0.32), (0, 0, 1), [(0.0, -0.12), (0.1, -0.1), (0.12, 0.05)], "gunmetal", 0, "metal",
            sides=8)
    t.lathe((-0.55, 2.86, 0.32), (0, 0, 1), [(0.11, 0.05), (0.0, 0.06)], "glow_white", 0, "glow", sides=8,
            caps=False)
    t.box((0, 3.0, -0.6), (0.08, 0.12, 0.08), "steel_dark", 0, "metal")  # antenna base
    t.tube((0.3, 2.95, -0.55), (0.3, 4.6, -0.62), 0.015, 0.008, "steel_dark", 0, "metal", sides=4)
    write_static(os.path.join(OUT, "apc.glb"), [("body", g), ("turret", t)])
    collide("apc", ((0, 1.4, 0), (3.2, 2.8, 6.2)))


def car_ring(z, yb, xs, ysh, xsh, yt, xt):
    """Saloon body cross-section: sill, bulging side, shoulder (belt line) and the top."""
    half = [(xs * 0.92, yb), (xs, yb + 0.12), (xs * 1.0, (yb + ysh) * 0.5 + 0.04), (xsh, ysh), (xt, yt)]
    pts = [(0.0, yb - 0.02)] + half + [(0.0, yt + 0.02)] + [(-x, y) for x, y in reversed(half)]
    return [v3(x, y, z) for x, y in pts]


def car_wreck():
    """Burnt-out 1950s saloon: pontoon body with rounded wings, a glassless greenhouse with pillars,
    chrome bumpers and grille, round headlights, a missing wheel (it lists to one side)."""
    g = Geo()
    rng = random.Random(23)
    g.push(euler_deg(1.8, 0, -3.2), (0, 0.0, 0))
    body = "rust"
    rings = [
        car_ring(-2.12, 0.42, 0.78, 0.86, 0.72, 0.92, 0.5),
        car_ring(-1.95, 0.36, 0.86, 0.9, 0.84, 0.98, 0.62),
        car_ring(-1.2, 0.33, 0.9, 0.96, 0.87, 1.0, 0.66),
        car_ring(0.6, 0.33, 0.9, 0.96, 0.87, 1.0, 0.66),
        car_ring(1.55, 0.33, 0.9, 0.94, 0.86, 0.98, 0.64),
        car_ring(1.98, 0.38, 0.86, 0.86, 0.82, 0.9, 0.58),
        car_ring(2.14, 0.45, 0.76, 0.78, 0.7, 0.8, 0.45),
    ]
    loft(g, rings, body, "metal", smooth=True, cap0=True, cap1=True,
         colors=[body, body, "brown_dark", body, body, body])
    # greenhouse: dark void (the glass is gone), roof panel and pillars in body colour
    cab = []
    for z, yb, ytop, wb, wt in ((-1.2, 0.99, 1.0, 0.8, 0.8), (-0.75, 0.99, 1.47, 0.8, 0.64),
                                (0.3, 0.99, 1.47, 0.8, 0.64), (0.82, 0.99, 1.0, 0.8, 0.8)):
        cab.append([v3(wb, yb, z), v3(wt, ytop - 0.03, z), v3(0, ytop, z), v3(-wt, ytop - 0.03, z), v3(-wb, yb, z)])
    loft(g, cab, "black", "metal", smooth=False, close=False)
    roof = []
    for z, y in ((-0.82, 1.475), (-0.7, 1.5), (0.25, 1.5), (0.38, 1.475)):
        roof.append([v3(0.67, y - 0.04, z), v3(0.4, y, z), v3(0, y + 0.01, z), v3(-0.4, y, z), v3(-0.67, y - 0.04, z)])
    loft(g, roof, body, "metal", smooth=True, close=False)
    for sx in (-1, 1):  # pillars
        for a, b in (((0.8, 0.99, 0.82), (0.64, 1.45, 0.32)), ((0.8, 0.99, -0.2), (0.65, 1.47, -0.2)),
                     ((0.8, 0.99, -1.2), (0.64, 1.45, -0.74))):
            beam(g, (sx * a[0], a[1], a[2]), (sx * b[0], b[1], b[2]), 0.09, 0.06, body, "metal", up=(sx, 0.3, 0))
    # wheel arches (dark), wheels (front left one missing, hub on the ground)
    for sx in (-1, 1):
        for z in (-1.32, 1.3):
            c = v3(sx * 0.905, 0.42, z)
            pts = [c + v3(0, 0.0, 0)]
            for i in range(9):
                a = math.pi * i / 8
                pts.append(c + v3(sx * 0.0, math.sin(a) * 0.4 - 0.02, math.cos(a) * 0.42))
            for i in range(8):
                g._oriented([pts[0], pts[i + 1], pts[i + 2]], v3(sx, 0, 0), "black", 0, "metal")
            if sx < 0 and z > 0:
                continue
            wheel(g, (sx * 0.78, 0.33, z), sx, r=0.33, w=0.2, hub="steel" if rng.random() < 0.6 else "rust",
                  rim_r=0.2, sides=10, flat=(sx > 0 and z < 0))
    g.lathe((-0.6, 0.02, 1.0), (0.1, 1, 0.2), [(0.22, 0), (0.2, 0.06), (0.0, 0.08)], "rust", 0, "metal", sides=8)
    # bumpers, grille, headlights, tail lights
    for zs, y in ((1, 0.48), (-1, 0.5)):
        z = zs * 2.2
        g.capsule((-0.82, y, z - zs * 0.05), (0.82, y, z - zs * 0.05), 0.07, 0.07, "steel", 0, "metal", sides=6,
                  rings=1)
        for sx in (-0.45, 0.45):
            g.capsule((sx, y, z - zs * 0.05), (sx, y + 0.12, z), 0.05, 0.035, "steel", 0, "metal", sides=6, rings=1)
    g.rbox((0, 0.68, 2.12), (0.95, 0.22, 0.08), "black", 0, "metal", bevel=0.02)
    for k in range(7):
        qbox(g, (-0.39 + k * 0.13, 0.68, 2.165), (0.025, 0.2, 0.02), "steel", "metal", "ZxX")
    for sx in (-1, 1):
        g.lathe((sx * 0.6, 0.74, 2.06), (0, 0, 1), [(0.13, 0), (0.13, 0.05), (0.1, 0.08)], "steel", 0, "metal",
                sides=10, caps=False)
        g.lathe((sx * 0.6, 0.74, 2.12), (0, 0, 1), [(0.1, 0.0), (0.0, 0.0)], "black", 0, "metal", sides=10, caps=False)
        g.rbox((sx * 0.65, 0.72, -2.14), (0.14, 0.2, 0.06), "red_dark", 0, "metal", bevel=0.02)
    # bonnet sprung open a little
    g.box((0, 1.04, 1.35), (1.2, 0.03, 1.1), "brown_dark", 0, "metal", rot=euler_deg(-6, 0, 2))
    g.pop()
    write_static(os.path.join(OUT, "car_wreck.glb"), g)
    collide("car_wreck", ((0, 0.8, 0), (1.9, 1.6, 4.3)))


# ---------------------------------------------------------------------------
# Debris, camp and park
# ---------------------------------------------------------------------------

def rubble():
    """Pile of collapsed masonry: a low mound, broken slabs with bent rebar, chunks and loose bricks."""
    g = Geo()
    rng = random.Random(5)
    # mound: jittered rings
    rings = []
    for i, (rx, rz, y) in enumerate(((1.55, 1.2, 0.0), (1.3, 1.0, 0.22), (0.9, 0.7, 0.45), (0.4, 0.3, 0.62))):
        ring = []
        for j in range(10):
            a = 2 * math.pi * j / 10
            k = rng.uniform(0.85, 1.12) if i else 1.0
            ring.append(v3(math.cos(a) * rx * k, y + (rng.uniform(-0.04, 0.05) if i else 0), math.sin(a) * rz * k))
        rings.append(ring)
    loft(g, rings, "concrete_dark", "stone", smooth=False, cap1=True,
         colors=["concrete_dark", "asbestos_dark", "concrete_dark"])
    # broken slabs with rebar sticking out
    for k in range(3):
        x, z = rng.uniform(-0.9, 0.9), rng.uniform(-0.6, 0.6)
        R = euler_deg(rng.uniform(-25, 25), rng.uniform(0, 180), rng.uniform(-30, 30))
        sz = (rng.uniform(0.8, 1.3), 0.14, rng.uniform(0.5, 0.8))
        c = v3(x, 0.35 + k * 0.05, z)
        g.rbox(c, sz, "concrete", 0, "stone", bevel=0.03, rot=R)
        for j in range(2):
            p = c + R @ v3(sz[0] / 2 - 0.02, 0, (j - 0.5) * sz[2] * 0.6)
            d = R @ v3(1, 0, 0)
            q = p + d * rng.uniform(0.25, 0.45)
            curve_tube(g, [p, q, q + v3(rng.uniform(-0.2, 0.2), rng.uniform(0.05, 0.3), rng.uniform(-0.2, 0.2))],
                       0.012, "rust", sides=4, smooth=False)
    # chunks
    for _ in range(12):
        a = rng.uniform(0, 2 * math.pi)
        rr = rng.uniform(0.2, 1.4)
        x, z = math.cos(a) * rr, math.sin(a) * rr * 0.8
        h = 0.6 * (1 - rr / 1.6)
        rock(g, (x, h + 0.05, z), rng.uniform(0.14, 0.32), rng.choice(["concrete", "concrete_dark", "asbestos",
                                                                       "plaster_dark"]), rng, flat=0.65)
    # loose bricks, some still mortared in pairs
    for _ in range(16):
        a = rng.uniform(0, 2 * math.pi)
        rr = rng.uniform(0.2, 1.55)
        x, z = math.cos(a) * rr, math.sin(a) * rr * 0.8
        h = max(0.04, 0.52 * (1 - rr / 1.6))
        R = euler_deg(rng.uniform(-30, 30), rng.uniform(0, 180), rng.uniform(-30, 30))
        col = rng.choice(["brick", "brick", "brick_dark"])
        qbox(g, (x, h + 0.03, z), (0.25, 0.065, 0.12), col, "stone", rot=R)
        if rng.random() < 0.3:
            qbox(g, v3(x, h + 0.03, z) + R @ v3(0, 0.075, 0.0), (0.25, 0.065, 0.12), col, "stone", rot=R)
    # a twisted steel window frame
    curve_tube(g, [(-1.2, 0.05, 0.6), (-0.8, 0.3, 0.5), (-0.5, 0.32, 0.1), (-0.6, 0.6, -0.2)], 0.018, "steel_dark",
               sides=4, smooth=False)
    write_static(os.path.join(OUT, "rubble.glb"), g)
    collide("rubble", ((0, 0.35, 0), (3.0, 0.7, 2.4)))


def tent():
    """Military wall tent: sagging canvas over a ridge pole, side walls, end poles, the front door
    flaps rolled and tied back, guy ropes to pegs."""
    g = Geo()
    w, d, h = 3.2, 4.0, 2.2
    wall_h = 0.55
    zs = [-d / 2, -d / 4, 0.0, d / 4, d / 2]
    sag = [0.0, 0.06, 0.08, 0.06, 0.0]
    outer, inner = [], []
    for z, s in zip(zs, sag):
        ring = [v3(-w / 2, 0.0, z), v3(-w / 2 - 0.02, wall_h - s * 0.5, z), v3(-w / 4, (wall_h + h) / 2 - s * 1.4, z),
                v3(0, h - s, z), v3(w / 4, (wall_h + h) / 2 - s * 1.4, z), v3(w / 2 + 0.02, wall_h - s * 0.5, z),
                v3(w / 2, 0.0, z)]
        outer.append(ring)
    loft(g, outer, "olive", "cloth", smooth=False, close=False, flip=True,
         colors=["olive", "olive_dark", "olive", "olive_dark"])
    loft(g, outer, "olive_dark", "cloth", smooth=False, close=False)
    # back wall (both sides) and the front gable around the door opening
    back = outer[0]
    for side in (1, -1):
        g._oriented(back, v3(0, 0, -side), "olive_dark", 0, "cloth")
    fr = outer[-1]
    for sx in (-1, 1):
        door_x = 0.35
        pts = [v3(sx * w / 2, 0, d / 2), v3(sx * w / 2 + sx * 0.02, wall_h, d / 2), v3(sx * w / 4, (wall_h + h) / 2,
                                                                                      d / 2),
               v3(sx * door_x, h - 0.35, d / 2), v3(sx * door_x, 0, d / 2)]
        g._oriented(pts, v3(0, 0, 1), "olive", 0, "cloth")
        g._oriented(pts, v3(0, 0, -1), "olive_dark", 0, "cloth")
        # rolled flap tied at the door side
        g.capsule((sx * (door_x + 0.08), 0.15, d / 2 + 0.06), (sx * (door_x + 0.03), h - 0.4, d / 2 + 0.06), 0.07,
                  0.05, "olive_dark", 0, "cloth", sides=6, rings=1)
        g.tube((sx * (door_x + 0.04), 1.2, d / 2 + 0.12), (sx * (door_x + 0.12), 1.2, d / 2 + 0.12), 0.015, 0.015,
               "rope", 0, "cloth", sides=3)
    g._oriented([v3(-door_x, h - 0.35, d / 2), v3(door_x, h - 0.35, d / 2), v3(0, h, d / 2)], v3(0, 0, 1), "olive", 0,
                "cloth")
    g._oriented([v3(-door_x, h - 0.35, d / 2), v3(door_x, h - 0.35, d / 2), v3(0, h, d / 2)], v3(0, 0, -1),
                "olive_dark", 0, "cloth")
    # dark interior floor
    g._oriented([v3(-w / 2, 0.02, -d / 2), v3(w / 2, 0.02, -d / 2), v3(w / 2, 0.02, d / 2), v3(-w / 2, 0.02, d / 2)],
                v3(0, 1, 0), "brown_dark", 0, "cloth")
    # poles: end poles and the ridge pole
    for z in (-d / 2 - 0.04, d / 2 + 0.04):
        g.tube((0, 0, z), (0, h + 0.28, z), 0.04, 0.035, "wood_dark", 0, "cloth", sides=6)
        g.sphere((0, h + 0.3, z), 0.05, "wood_dark", 0, "cloth", rings=3, segs=6)
    g.tube((0, h + 0.03, -d / 2 - 0.1), (0, h + 0.03, d / 2 + 0.1), 0.035, 0.035, "wood_dark", 0, "cloth", sides=5)
    # guy ropes and pegs
    ropes = [((0, h + 0.25, d / 2 + 0.04), (0.0, 0, d / 2 + 1.5)), ((0, h + 0.25, -d / 2 - 0.04), (0, 0, -d / 2 - 1.5))]
    for z in (-d / 2 + 0.2, 0.0, d / 2 - 0.2):
        for sx in (-1, 1):
            ropes.append(((sx * (w / 2 + 0.02), wall_h, z), (sx * (w / 2 + 0.9), 0, z)))
    for a, b in ropes:
        a, b = v3(a), v3(b)
        g.tube(a, b + v3(0, 0.08, 0), 0.01, 0.01, "rope", 0, "cloth", sides=3, caps=False)
        g.box(b + v3(0, 0.08, 0), (0.04, 0.2, 0.04), "wood", 0, "cloth", rot=rot_between((0, 1, 0), a - b))
    write_static(os.path.join(OUT, "tent.glb"), g)
    collide("tent", ((0, 1.0, 0), (w, 2.0, d)))


def campfire():
    """Camp fire: a ring of field stones, charred logs in a teepee over glowing embers and ash, flames,
    and a cooking tripod with a hanging pot."""
    g = Geo()
    rng = random.Random(9)
    for i in range(11):
        a = 2 * math.pi * i / 11 + rng.uniform(-0.1, 0.1)
        rr = 0.55 + rng.uniform(-0.03, 0.05)
        rock(g, (math.cos(a) * rr, 0.07, math.sin(a) * rr), rng.uniform(0.11, 0.16),
             rng.choice(["concrete_dark", "grey", "concrete", "charcoal"]), rng, flat=0.7)
    g.lathe((0, 0.0, 0), (0, 1, 0), [(0.48, 0.0), (0.4, 0.03), (0.2, 0.05), (0.0, 0.055)], "charcoal", 0, "stone",
            sides=10, caps=False, colors=["charcoal", "black", "black"])
    for _ in range(7):  # embers
        a = rng.uniform(0, 2 * math.pi)
        rr = rng.uniform(0.0, 0.3)
        rock(g, (math.cos(a) * rr, 0.06, math.sin(a) * rr), rng.uniform(0.04, 0.07),
             rng.choice(["glow_orange", "glow_red"]), rng, mat="glow", flat=0.6, segs=5, rings=2)
    for i in range(5):  # logs leaning together
        a = 2 * math.pi * i / 5 + 0.3
        p0 = v3(math.cos(a) * 0.42, 0.06, math.sin(a) * 0.42)
        p1 = v3(math.cos(a) * 0.06, 0.48, math.sin(a) * 0.06)
        g.tube(p0, p1, 0.055, 0.045, "wood_dark", 0, "cloth", sides=6, smooth=True, caps=False)
        g.lathe(p0, p0 - p1, [(0.055, 0), (0.0, 0.005)], "wood", 0, "cloth", sides=6, caps=False)
        g.lathe(p1, p1 - p0, [(0.045, 0), (0.03, 0.03), (0.0, 0.04)], "black", 0, "cloth", sides=6, caps=False)
    # flames
    for k, (dx, dz, hgt, r, col) in enumerate(((0.0, 0.0, 0.85, 0.22, "glow_orange"), (0.1, 0.05, 0.6, 0.14, "glow_orange"),
                                               (-0.08, -0.06, 0.55, 0.13, "glow_red"),
                                               (0.0, 0.0, 0.5, 0.1, "glow_white"))):
        g.lathe((dx, 0.05, dz), (rng.uniform(-0.1, 0.1), 1, rng.uniform(-0.1, 0.1)),
                [(r * 0.6, 0.0), (r, hgt * 0.25), (r * 0.6, hgt * 0.6), (0.0, hgt)], col, 0, "glow", sides=6,
                caps=False, phase=k * 0.5)
    # cooking tripod with a pot
    top = v3(0.0, 1.25, 0.0)
    for i in range(3):
        a = 2 * math.pi * i / 3 + 0.5
        foot = v3(math.cos(a) * 0.62, 0.0, math.sin(a) * 0.62)
        g.tube(foot, top + (top - foot) * 0.08, 0.025, 0.02, "wood_dark", 0, "cloth", sides=5)
    g.tube(top, top - v3(0, 0.45, 0), 0.006, 0.006, "iron", 0, "metal", sides=3)
    g.lathe(top - v3(0, 0.75, 0), (0, 1, 0), [(0.0, 0.0), (0.12, 0.01), (0.16, 0.08), (0.16, 0.22), (0.17, 0.23),
                                              (0.14, 0.23), (0.14, 0.12)], "iron", 0, "metal", sides=10, caps=False,
            colors=["black", "iron", "iron", "iron", "iron", "black"])
    g.lathe(top - v3(0, 0.75 - 0.2, 0), (0, 1, 0), [(0.14, 0), (0.0, 0.0)], "dark_green", 0, "metal", sides=10,
            caps=False)
    curve_tube(g, [top - v3(0.16, 0.53, 0), top - v3(0.1, 0.45, 0), top - v3(0, 0.45, 0), top - v3(-0.1, 0.45, 0),
                   top - v3(-0.16, 0.53, 0)], 0.008, "iron", sides=3)
    write_static(os.path.join(OUT, "campfire.glb"), g)
    collide("campfire", ((0, 0.2, 0), (1.3, 0.4, 1.3)))


def tree_dead():
    """Dead tree: flared trunk with roots and recursively forking, tapering branches."""
    g = Geo()
    rng = random.Random(8)
    col = "wood_dark"
    # roots
    for i in range(5):
        a = 2 * math.pi * i / 5 + rng.uniform(-0.3, 0.3)
        L = rng.uniform(0.5, 0.8)
        curve_tube(g, [(math.cos(a) * 0.1, 0.35, math.sin(a) * 0.1), (math.cos(a) * L * 0.5, 0.12, math.sin(a) * L * 0.5),
                       (math.cos(a) * L, -0.03, math.sin(a) * L)], 0.11, col, sides=5, r_end=0.03)

    def branch(p0, d, L, r, depth):
        d = normalize(d)
        pts = [v3(p0)]
        p = v3(p0)
        for k in range(3):
            d = normalize(d + v3(rng.uniform(-0.25, 0.25), rng.uniform(-0.05, 0.15), rng.uniform(-0.25, 0.25)))
            p = p + d * L / 3
            pts.append(p)
        r_end = r * 0.62
        curve_tube(g, pts, r, col, sides=6 if depth < 2 else 4, r_end=r_end)
        if depth >= 3:
            return
        n = 2 if depth > 0 else 3
        for i in range(n):
            ax = np.cross(d, v3(0, 1, 0))
            if np.linalg.norm(ax) < 1e-3:
                ax = v3(1, 0, 0)
            yaw = rng.uniform(0, 2 * math.pi) if depth == 0 else (i * math.pi + rng.uniform(-0.6, 0.6))
            spread = rng.uniform(0.45, 0.8)
            side = normalize(np.cross(d, ax)) * math.cos(yaw) + normalize(ax) * math.sin(yaw)
            nd = normalize(d * math.cos(spread) + side * math.sin(spread) + v3(0, 0.15, 0))
            start = pts[-1] if i == 0 else pts[-2] + (pts[-1] - pts[-2]) * rng.uniform(0.3, 0.8)
            branch(start, nd, L * rng.uniform(0.55, 0.75), r_end * rng.uniform(0.75, 0.95), depth + 1)

    branch((0, 0, 0), (0.05, 1, 0.0), 3.0, 0.22, 0)
    write_static(os.path.join(OUT, "tree_dead.glb"), g)
    collide("tree_dead", ((0, 1.5, 0), (0.5, 3, 0.5)))


def fountain():
    """Plaza fountain: a moulded round basin with stagnant water, a baluster pedestal carrying a fluted
    upper bowl and a bronze finial."""
    g = Geo()
    # outer basin: plinth, wall, rolled coping, inner wall down to the water
    g.lathe((0, 0, 0), (0, 1, 0), [(5.05, 0.0), (5.05, 0.1), (4.95, 0.16), (4.95, 0.58), (5.12, 0.64), (5.14, 0.74),
                                   (5.04, 0.82), (4.62, 0.84), (4.52, 0.78), (4.5, 0.55)], "concrete", 0, "stone",
            sides=28, caps=False, crease=40,
            colors=["concrete_dark", "concrete_dark", "concrete", "concrete", "concrete_light", "concrete_light",
                    "concrete_light", "concrete", "dark_green"])
    g.lathe((0, 0, 0), (0, 1, 0), [(4.5, 0.55), (0.0, 0.55)], "dark_green", 0, "metal", sides=28, caps=False)
    # pedestal
    g.lathe((0, 0.55, 0), (0, 1, 0), [(0.75, 0.0), (0.75, 0.22), (0.55, 0.3), (0.45, 0.65), (0.58, 1.0), (0.42, 1.38),
                                      (0.5, 1.5), (0.36, 1.65)], "concrete", 0, "stone", sides=14, caps=False,
            crease=45)
    # upper bowl (underside with flutes suggested by facets, rim, inner wall, water)
    g.lathe((0, 2.2, 0), (0, 1, 0), [(0.36, 0.0), (1.1, 0.08), (1.7, 0.28), (1.86, 0.38), (1.84, 0.46), (1.7, 0.47),
                                     (1.62, 0.42), (1.6, 0.34)], "concrete_light", 0, "stone", sides=18, caps=False,
            smooth=False)
    g.lathe((0, 2.54, 0), (0, 1, 0), [(1.6, 0.0), (0.0, 0.0)], "dark_green", 0, "metal", sides=18, caps=False)
    # finial: small bowl and a bronze pine cone spout
    g.lathe((0, 2.54, 0), (0, 1, 0), [(0.2, 0.0), (0.16, 0.3), (0.42, 0.42), (0.46, 0.48), (0.38, 0.5), (0.2, 0.46),
                                      (0.0, 0.46)], "concrete", 0, "stone", sides=12, caps=False, crease=40)
    g.lathe((0, 3.0, 0), (0, 1, 0), [(0.12, 0.0), (0.16, 0.12), (0.14, 0.3), (0.06, 0.48), (0.0, 0.55)],
            "bronze_dark", 0, "metal", sides=8, caps=False, smooth=False)
    # small spouts round the pedestal
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        p = v3(math.cos(a) * 0.55, 1.55, math.sin(a) * 0.55)
        g.tube(p, p + v3(math.cos(a) * 0.25, -0.08, math.sin(a) * 0.25), 0.05, 0.035, "bronze_dark", 0, "metal",
               sides=6)
    write_static(os.path.join(OUT, "fountain.glb"), g)
    collide("fountain", ((0, 0.7, 0), (9.0, 1.4, 9.0)))


def bench():
    """Park bench: cast-iron side frames with scrolled arms, slatted seat and back."""
    g = Geo()
    C = "black"
    for sx in (-0.78, 0.78):
        beam(g, (sx, 0.0, 0.22), (sx, 0.42, 0.2), 0.05, 0.05, C, "metal", up=(0, 0, 1))  # front leg
        curve_tube(g, [(sx, 0.0, -0.3), (sx, 0.25, -0.24), (sx, 0.42, -0.2), (sx, 0.62, -0.27), (sx, 0.88, -0.34)],
                   0.025, C, sides=4, smooth=False)  # rear leg and back support
        beam(g, (sx, 0.4, 0.24), (sx, 0.4, -0.22), 0.05, 0.04, C, "metal", up=(0, 1, 0))  # seat rail
        curve_tube(g, [(sx, 0.4, 0.2), (sx, 0.62, 0.22), (sx, 0.66, 0.1), (sx, 0.64, -0.12), (sx, 0.62, -0.26)], 0.02,
                   C, sides=4, smooth=False)  # arm rest
        curve_tube(g, [(sx, 0.62, 0.22), (sx, 0.58, 0.28), (sx, 0.53, 0.24), (sx, 0.56, 0.2)], 0.015, C, sides=4,
                   smooth=False)  # scroll
        g.rbox((sx, 0.015, 0.22), (0.1, 0.03, 0.12), C, 0, "metal", bevel=0.01)
        g.rbox((sx, 0.015, -0.3), (0.1, 0.03, 0.12), C, 0, "metal", bevel=0.01)
    beam(g, (-0.78, 0.15, 0.0), (0.78, 0.15, 0.0), 0.03, 0.03, C, "metal", up=(0, 1, 0))  # stretcher
    for k in range(4):  # seat slats
        z = 0.2 - k * 0.13
        g.rbox((0, 0.44, z), (1.8, 0.035, 0.1), "wood", 0, "cloth", bevel=0.01)
    for k in range(3):  # back slats
        y = 0.56 + k * 0.12
        z = -0.24 - (y - 0.5) * 0.3
        g.rbox((0, y, z), (1.8, 0.1, 0.03), "wood", 0, "cloth", bevel=0.01, rot=euler_deg(-17, 0, 0))
    write_static(os.path.join(OUT, "bench.glb"), g)
    collide("bench", ((0, 0.4, 0), (1.8, 0.8, 0.6)))


def build_all(out_dir):
    global OUT
    OUT = out_dir
    building_block("bld_block_a", 14, 10, 15, 5, "concrete", "concrete_dark", 1, lit=0.18, sash="white",
                   style={"balconies": {"cols": (1, 3), "floors": (2, 3, 4), "depth": 1.0},
                          "chimneys": 2, "antennas": 2})
    building_block("bld_block_b", 10, 10, 21, 7, "concrete_light", "concrete", 2, lit=0.25, sash="wood_dark",
                   style={"balconies": {"cols": (1,), "floors": (2, 3, 4, 5, 6), "depth": 1.1, "panel": "concrete"},
                          "back_balconies": {"cols": (0, 2), "floors": (3, 5), "depth": 0.9},
                          "lesenes": True, "bands": False, "water_tank": True, "chimneys": 1, "antennas": 3})
    building_block("bld_block_c", 15, 9, 12, 4, "plaster_dark", "concrete_dark", 3, ground_col="brick_dark",
                   sash="cream", style={"hoods": True, "keystones": True, "chimneys": 3, "antennas": 1,
                                        "win_h": 1.6})
    townhouse("bld_house_a", 8, 8, 9, 3, "brick", "roof", 4, quoin="plaster", trim="plaster", sash="white")
    townhouse("bld_house_b", 9, 7, 11, 3, "plaster", "roof_dark", 5, quoin="plaster_dark", trim="plaster_dark",
              sash="wood_dark", shutters="dark_green")
    townhouse("bld_house_c", 7, 9, 8, 2, "brick_dark", "roof", 6, quoin="concrete_light", trim="concrete_light",
              sash="cream", dormer=False, shutters="brown_dark")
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
