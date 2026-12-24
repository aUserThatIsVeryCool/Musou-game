"""Ships and boats of the harbour stage: the cruiser Obedience, the regime's landing barge, the hull on the slip, the
steamer Prosperity, two fishing cutters, a rowing boat and a steamer for the horizon. The same palette and parts as
tools/gen_props.py; tools/gen_harbour.py builds them together with the docks.

Bow towards +x, starboard towards +z, origin amidships on the waterline (the hull on the slip: on the ground). Every hull
is closed below the water, so a ship can list, settle and go down in front of the camera.
"""
import math
import os
import random

import numpy as np

import gen_props as P
import prop_ao
from gen_props import (UP, bar, bbox, beam, curve_tube, fillet_poly, frame, handwheel, ladder, lettering, local_geo, loft, plank,
                       polygonal, qbox, quad, rivets, sbox, tessellation, torus, weather)
from glb import GLTF, PALETTE, Geo, euler_deg, normalize, rot_x, rot_y, rot_z, v3

OUT = ""
_collide = None


# ---------------------------------------------------------------------------
# writing, small parts
# ---------------------------------------------------------------------------

def save(name, nodes, *boxes, shade=None):
    """Writes a model. nodes: a Geo, or [(node, geo, pivot, children), ...] as for gen_props.write_nodes. shade: settings of
    prop_ao.bake for things seen from afar (the fixed nodes darken each other, a moving one only itself)."""
    if isinstance(nodes, Geo):
        nodes = [("mesh", nodes, (0, 0, 0), [])]
    gl = GLTF()
    root = gl.node(name)
    tris = 0

    def add(parent, at, spec):
        nonlocal tris
        nm, geo, pivot, kids = spec[:4]
        pivot = v3(pivot)
        mesh = None
        if geo is not None and geo.arrays():
            tris += sum(len(a[0]) for a in geo.arrays().values()) // 3
            tex = spec[4] if len(spec) > 4 else None
            mesh = gl.mesh(nm, geo, textures=tex, extra=prop_ao.attributes(geo, tints=TINTS, **shade) if shade else None)
        idx = gl.node(nm, parent, translation=pivot - at, mesh=mesh)
        for k in kids:
            add(idx, pivot, k)

    for s in nodes:
        add(root, v3(0, 0, 0), s)
    gl.save(os.path.join(OUT, name + ".glb"))
    TRIS[name] = tris
    if boxes:
        _collide(name, *boxes)


TRIS = {}
TINTS = [(1.0, 1.0, 1.0)]          # stains: factors on the palette colour, picked per vertex through the row's joint number
_tint_of = {}


def tint(r, g=None, b=None):
    """Number of a stain (linear factors, 0..1)."""
    k = (round(min(r, 1.0), 2), round(min(r if g is None else g, 1.0), 2), round(min(r if b is None else b, 1.0), 2))
    if k not in _tint_of:
        _tint_of[k] = len(TINTS) if k != (1.0, 1.0, 1.0) else 0
        if _tint_of[k]:
            TINTS.append(k)
    return _tint_of[k]


def _lin(c):
    return tuple((x / 255 / 12.92) if x <= 10 else ((x / 255 + 0.055) / 1.055) ** 2.4 for x in c)


def blend(base, target, amount, shade=1.0):
    """Factors that turn palette colour `base` into the colour `target` (sRGB) by amount 0..1."""
    f = [min(t / max(b, 1e-4), 1.0) for b, t in zip(_lin(PALETTE[base]), _lin(target))]
    return tuple(shade * (1 + (x - 1) * amount) for x in f)


def stain(base, target, amount, shade=1.0):
    """The same as the number of a stain."""
    return tint(*blend(base, target, amount, shade))


RUST = (96, 52, 27)


def worn(g, mat, first, shade, rust=0.0, base=None):
    """Stains everything added to a material since row `first`: a shade, and a share of rust if the colour is given."""
    t = tint(shade, shade * (1 - 0.4 * rust), shade * (1 - 0.8 * rust)) if base is None else stain(base, RUST, rust, shade)
    m = g.mats[mat]
    for r in range(first, len(m["pos"])):
        m["jnt"][r] = t


def lathe(g, c, prof, color, mat="metal", sides=10, crease=50, axis=UP, **k):
    g.lathe(c, axis, prof, color, 0, mat, sides=sides, caps=False, crease=crease, **k)


def rod(g, a, b, r, color, mat="metal", sides=5, caps=False, r1=None):
    g.tube(a, b, r, r if r1 is None else r1, color, 0, mat, sides=sides, caps=caps)


def oriented(g, pts, out, col, mat="cloth", normals=None):
    g._oriented([v3(p) for p in pts], v3(out), col, 0, mat, normals=normals)


def slab(g, outline, y0, y1, col, mat="cloth", top=None, top_mat=None, bottom=False, crease=38, lip=0.0, lip_h=0.12):
    """A deckhouse, platform or roof: a convex outline [(x, z), ...] (counter-clockwise from above or not) drawn up from y0 to
    y1, its corners shaded round, with a deck of colour `top`. lip: how far the deck stands out over the walls."""
    a = sum(outline[i - 1][0] * outline[i][1] - outline[i][0] * outline[i - 1][1] for i in range(len(outline)))
    if a > 0:
        outline = outline[::-1]
    ring = lambda y, o=0.0: [v3(x, y, z) for x, z in (grow(outline, o) if o else outline)]
    if y1 - y0 > 1e-6:
        loft(g, [ring(y0), ring(y1)], col, mat, smooth=True, crease=crease)
    if lip:
        loft(g, [ring(y1), ring(y1, lip), ring(y1 + lip_h, lip)], col, mat, smooth=True, crease=crease)
        y1 += lip_h
    if top:
        pts = ring(y1, lip)
        c = sum(pts) / len(pts)
        for i in range(len(pts)):
            oriented(g, [c, pts[i], pts[(i + 1) % len(pts)]], UP, top, top_mat or mat)
    if bottom:
        pts = ring(y0)
        c = sum(pts) / len(pts)
        for i in range(len(pts)):
            oriented(g, [c, pts[i], pts[(i + 1) % len(pts)]], (0, -1, 0), col, mat)


def grow(outline, d):
    """A convex outline moved out by d (its corners mitred)."""
    n = len(outline)
    c = np.mean(np.array(outline), axis=0)
    out = []
    for i in range(n):
        p, a, b = np.array(outline[i]), np.array(outline[i - 1]), np.array(outline[(i + 1) % n])
        e0, e1 = p - a, b - p
        ns = []
        for e in (e0, e1):
            ln = np.linalg.norm(e)
            if ln < 1e-9:
                continue
            m = np.array([e[1], -e[0]]) / ln
            ns.append(m if m @ (p - c) > 0 else -m)
        if not ns:
            out.append(tuple(p))
            continue
        m = sum(ns)
        m = m / max(np.linalg.norm(m), 1e-9)
        out.append(tuple(p + m * d / max(float(m @ ns[0]), 0.4)))
    return out


def rounded(x0, x1, w0, w1, r0, r1, n=3):
    """Outline of a deckhouse: from x0 (width w0) to x1 (width w1), its corners rounded by r0 and r1."""
    pts = [(x0, -w0 / 2), (x1, -w1 / 2), (x1, w1 / 2), (x0, w0 / 2)]
    return [tuple(p) for p in fillet_poly(pts, [r0, r1, r1, r0], n)]


def bowed(x0, x1, w, bulge, r0=0.5, n=8):
    """Outline of a bridge: square at the back (x0), its front (x1) a flat curve that stands out by `bulge`."""
    pts = [tuple(p) for p in fillet_poly([(x1, -w / 2), (x0, -w / 2), (x0, w / 2), (x1, w / 2)], [0, r0, r0, 0], 2, closed=False)]
    for k in range(n + 1):
        a = math.pi * (0.5 - k / n)
        pts.append((x1 + bulge * math.cos(a), w / 2 * math.sin(a)))
    out = []
    for p in pts:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > 1e-3:
            out.append(p)
    return out


def along(outline, step, closed=True, start=0.0, skip=None):
    """Points on an outline [(x, z)] every `step` metres with the direction out of the wall: [(x, z, nx, nz), ...]."""
    pts = [np.array(p, float) for p in outline]
    c = sum(pts) / len(pts)
    if closed:
        pts.append(pts[0])
    out, left = [], start if start else step / 2
    for a, b in zip(pts, pts[1:]):
        e = b - a
        ln = float(np.linalg.norm(e))
        if ln < 1e-6:
            continue
        nrm = np.array([e[1], -e[0]]) / ln
        if nrm @ ((a + b) / 2 - c) < 0:
            nrm = -nrm
        while left <= ln:
            q = a + e * left / ln
            if skip is None or not skip(q[0], q[1]):
                out.append((q[0], q[1], nrm[0], nrm[1]))
            left += step
        left -= ln
    return out


def scuttle(g, p, n, r=0.17, rim="steel_ship_dk", glass="window", sides=8):
    """A porthole: dark glass in a rim with a rain ledge over it."""
    p, n = v3(p), normalize(v3(n))
    u = normalize(np.cross(v3(0, 1, 0), n))
    w = np.cross(n, u)
    ring = [p + n * 0.02 + (u * math.cos(2 * math.pi * k / sides) + w * math.sin(2 * math.pi * k / sides)) * r for k in range(sides)]
    g._oriented(ring, n, glass, 0, "metal")
    k0 = sides // 8
    arc = [(u * math.cos(a) + w * math.sin(a)) for a in [math.pi * (0.5 + s * 0.42) for s in (-1, -0.4, 0.4, 1)]]
    for a, b in zip(arc, arc[1:]):
        g._oriented([p + a * r * 1.25, p + b * r * 1.25, p + b * r * 1.25 + n * 0.09, p + a * r * 1.25 + n * 0.09], w, rim, 0, "cloth")


def steel_door(g, p, n, h=1.75, w=0.72, col="steel_ship_dk", open_=0.0):
    """A watertight door in a wall: rounded plate in a frame, hinges and dogs. p: on the wall at the foot of the door."""
    p, n = v3(p), normalize(v3(n[0], 0, n[2] if len(n) > 2 else n[1]))
    with frame(g, p, np.cross(UP, n), n):
        bbox(g, (0, h / 2 + 0.2, 0.02), (w + 0.16, h + 0.16, 0.05), "steel_ship_dk", "cloth", 0.02, "ZxXyY")
        bbox(g, (0, h / 2 + 0.2, 0.06), (w, h, 0.05), col, "cloth", 0.02, "ZxXyY")
        for sx in (-1, 1):
            for y in (0.45, h / 2 + 0.2, h - 0.05):
                qbox(g, (sx * w * 0.42, y, 0.1), (0.16, 0.06, 0.04), "steel_dark", "cloth", "ZyY")


def rails(g, pts, h=1.05, step=2.2, col="steel_ship_lt", wires=2, r=0.03, closed=False):
    """Guard rails along a line of deck points: thin stanchions and wires (three-sided, they are drawn from far away)."""
    pts = [v3(p) for p in pts]
    if closed:
        pts = pts + [pts[0]]
    cum = [0.0]
    for a, b in zip(pts, pts[1:]):
        cum.append(cum[-1] + float(np.linalg.norm(b - a)))
    n = max(1, int(round(cum[-1] / step)))
    for i in range(n + (0 if closed else 1)):
        s = cum[-1] * i / n
        k = max(j for j in range(len(cum) - 1) if cum[j] <= s + 1e-9)
        t = (s - cum[k]) / max(cum[k + 1] - cum[k], 1e-9)
        p = pts[k] + (pts[k + 1] - pts[k]) * t
        with polygonal():
            g.tube(p, p + v3(0, h, 0), r * 1.2, r, col, 0, "cloth", sides=3, caps=False, smooth=False)
    for w in range(wires + 1):
        y = h * (1 - w / (wires + 1))
        curve_tube(g, [p + v3(0, y, 0) for p in pts], r if w == 0 else r * 0.75, col, "cloth", sides=3, smooth=False, caps=False)


def vent(g, p, r=0.32, h=0.9, col="steel_ship_lt"):
    """A mushroom ventilator."""
    lathe(g, p, [(r * 0.62, 0.0), (r * 0.62, h - r * 0.6), (r * 1.15, h - r * 0.5), (r * 1.2, h - r * 0.2), (r * 0.7, h + r * 0.12), (0.0, h + r * 0.2)], col, "cloth",
          sides=8)


def cowl(g, p, r=0.35, h=1.5, face=(1, 0, 0), col="steel_ship_lt", inner="red_dark"):
    """A cowl ventilator: a pipe that opens like an ear towards `face`."""
    p, f = v3(p), normalize(v3(face))
    curve_tube(g, [p, p + v3(0, h * 0.62, 0), p + v3(0, h * 0.86, 0) + f * r * 0.35, p + v3(0, h, 0) + f * r * 1.0], r * 0.62, col, "cloth", sides=8, r_end=r * 0.95,
               caps=False)
    c = p + v3(0, h, 0) + f * r * 0.98
    lathe(g, c, [(r * 0.95, 0.0), (r * 1.12, 0.1), (r * 1.0, 0.13), (r * 0.55, -0.1), (0.0, -0.22)], col, "cloth", sides=9, axis=f, colors=[col, col, inner, "black"])


def bitts(g, p, d=(1, 0, 0), s=1.0, col="steel_ship_dk"):
    """A pair of bollards on a base plate, along direction d."""
    p, d = v3(p), normalize(v3(d))
    R = np.column_stack([d, v3(0, 1, 0), np.cross(d, v3(0, 1, 0))])
    g.rbox(p + v3(0, 0.05, 0), (1.5 * s, 0.1, 0.55 * s), col, 0, "cloth", bevel=0.03, rot=R)
    for k in (-1, 1):
        lathe(g, p + d * 0.45 * s * k, [(0.17 * s, 0.05), (0.15 * s, 0.12), (0.15 * s, 0.55 * s), (0.22 * s, 0.6 * s), (0.2 * s, 0.68 * s), (0.0, 0.7 * s)], col, "cloth", sides=8)


def disc_wheel(g, c, axis, r, w, col, mat="metal", sides=12, hub=0.25):
    lathe(g, c, [(0.0, -w * 0.6), (r * hub, -w * 0.6), (r * hub, -w / 2), (r * 0.82, -w * 0.32), (r, -w / 2), (r, w / 2), (r * 0.82, w * 0.32), (r * hub, w / 2), (r * hub, w * 0.6), (0.0, w * 0.6)],
          col, mat, sides=sides, axis=axis, crease=40)


def lifeboat(g, c, L=7.4, B=2.1, H=1.0, hull="steel_white", cover="canvas_tarp", trim="wood_dark", yaw=0.0):
    """A ship's boat under its canvas cover, keel along x, c: middle of the gunwale plane."""
    g.push(rot_y(yaw), v3(c))
    rows, lid = [], []
    n = 9
    for i in range(n):
        u = -1 + 2 * i / (n - 1)
        b = B / 2 * max(1 - abs(u) ** 2.6, 0.0) ** 0.75
        x = u * L / 2
        sheer = 0.22 * u * u
        dep = H * (1 - 0.45 * abs(u) ** 4)
        ring = []
        for a in (0, 20, 45, 70, 90, 110, 135, 160, 180):
            t = math.radians(a)
            ring.append(v3(x * (1 - 0.05 * math.sin(t)), sheer - dep * math.sin(t) ** 0.8, b * math.cos(t)))
        rows.append(ring)
        lid.append([v3(x, sheer + 0.03, b * 1.03), v3(x, sheer + 0.05 + 0.34 * (1 - u * u) ** 0.5, 0), v3(x, sheer + 0.03, -b * 1.03)])
    loft(g, rows, hull, "cloth", smooth=True, close=False, crease=60, flip=not _faces_down(rows))
    loft(g, lid, cover, "cloth", smooth=True, close=False, crease=80, flip=not _faces_up(lid))
    for s in (0, -1):
        curve_tube(g, [r[s] for r in lid], 0.05, trim, "cloth", sides=4, smooth=False, caps=False)
    for i in range(1, n - 1, 2):                                         # lashings over the cover
        q = lid[i]
        curve_tube(g, [q[0] + v3(0, 0.02, 0.02), q[1] + v3(0, 0.03, 0), q[2] + v3(0, 0.02, -0.02)], 0.025, "rope", "cloth", sides=3, smooth=False, caps=False)
    g.pop()


def _faces_up(rows):
    a, b, c = rows[0][0], rows[0][1], rows[1][0]
    a, b, c = rows[len(rows) // 2][0], rows[len(rows) // 2][1], rows[len(rows) // 2 + 1][0]
    d = rows[len(rows) // 2 + 1][1]
    return float(np.cross(d - a, c - b)[1]) > 0


def _faces_down(rows):
    m = len(rows) // 2
    k = len(rows[0]) // 2 - 1
    a, b, c, d = rows[m][k], rows[m][k + 1], rows[m + 1][k], rows[m + 1][k + 1]
    return float(np.cross(d - a, c - b)[1]) < 0


def carley(g, c, L=2.6, W=1.5, r=0.2, col="canvas_tarp", R=None):
    """A Carley float: an oval ring of copper tube in canvas with a grating in the middle. R: turns it (flat by default)."""
    g.push(np.eye(3) if R is None else np.array(R), v3(c))
    pts = []
    for k in range(17):
        a = 2 * math.pi * k / 16
        ca, sa = math.cos(a), math.sin(a)
        pts.append(v3(L / 2 * math.copysign(abs(ca) ** 0.55, ca), 0, W / 2 * math.copysign(abs(sa) ** 0.55, sa)))
    curve_tube(g, pts, r, col, "cloth", sides=6, caps=False, max_turn=60)
    for k in range(5):
        x = -L * 0.32 + k * L * 0.16
        qbox(g, (x, -0.02, 0), (0.1, 0.04, W * 0.9), "wood_deck", "cloth", "yYxX")
    for k in range(6):
        a = 2 * math.pi * (k + 0.5) / 6
        torus(g, pts[int((k + 0.5) / 6 * 16)], normalize(np.cross(UP, v3(math.cos(a), 0, math.sin(a)))), r * 1.06, 0.03, "rope", "cloth", seg=6, sides=3)
    g.pop()


# ---------------------------------------------------------------------------
# hulls
# ---------------------------------------------------------------------------

class Hull:
    """The outside of a ship as a function: how wide she is at every length and height. From x0 forward the breadth runs out
    into the stem, from x1 aft into the stern; both are curves x(y), so the plating follows them."""

    def __init__(self, beam, depth, x0, x1, stem, stern, deck, bow=(1.35, 2.3), aft=(1.7, 3.2), flat=6.0, bilge=2.3, stern_round=1.7, tumble=0.0, flare_y=6.0):
        self.beam, self.depth, self.x0, self.x1 = beam, depth, x0, x1
        self.stem, self.stern, self.deck = stem, stern, deck
        self.bow, self.aft, self.flat, self.bilge, self.stern_round, self.tumble, self.flare_y = bow, aft, flat, bilge, stern_round, tumble, flare_y

    def mid(self, y):
        """Half the breadth amidships at height y."""
        b = self.beam / 2
        if y >= 0:
            return b * (1 - self.tumble * (y / self.flare_y) ** 2)
        s = min(-y / self.depth, 1.0)
        return b * max(1 - s ** self.flat, 0.0) ** (1 / self.bilge)

    def _p(self, lohi, y):
        """How full the lines are at height y: fine below, full at the deck."""
        t = min(max((y + self.depth) / (self.depth + self.flare_y), 0.0), 1.0)
        return lohi[0] + (lohi[1] - lohi[0]) * t * t * (3 - 2 * t)

    def half(self, x, y):
        m = self.mid(y)
        if x > self.x0:
            v = min((x - self.x0) / max(self.stem(y) - self.x0, 1e-6), 1.0)
            return m * (1 - v ** self._p(self.bow, y))
        if x < self.x1:
            v = min((self.x1 - x) / max(self.x1 - self.stern(y), 1e-6), 1.0)
            return m * max(1 - v ** self._p(self.aft, y), 0.0) ** (1 / self.stern_round)
        return m

    def at(self, x, y, side):
        """The point on the plating and the direction out of it."""
        e = 0.05
        b = self.half(x, y)
        dx = (self.half(x + e, y) - self.half(x - e, y)) / (2 * e)
        dy = (self.half(x, y + e) - self.half(x, y - e)) / (2 * e)
        return v3(x, y, side * b), normalize(v3(-dx, -dy, side))

    def x_at(self, s, y):
        """Station s: -1 stern .. x1 .. x0 .. +1 stem, as a length at height y (the lines gather in the stem)."""
        if s > 0:
            return self.x0 + s * (self.stem(y) - self.x0)
        return self.x1 + s * (self.x1 - self.stern(y))

    def stations(self, fwd, mid, aft):
        """Stations from stern to stem: [(s, x or None), ...] (x for the straight middle)."""
        out = [(-math.sin(math.pi / 2 * k / aft), None) for k in range(aft, 0, -1)]
        out += [(0.0, self.x1 + (self.x0 - self.x1) * k / mid) for k in range(mid + 1)]
        out += [(math.sin(math.pi / 2 * k / fwd) ** 0.9, None) for k in range(1, fwd + 1)]
        return out

    def x_of(self, st, y):
        return st[1] if st[1] is not None else self.x_at(st[0], y)

    def skin(self, g, stations, levels, color, mat="cloth", offset=0.0, stains=None):
        """Plating between the height levels (each a number or a function of x): color(x, y, i, j) -> palette colour;
        stains(point, side, i, j, colour) -> stain of a corner of plate i, j."""
        for side in (-1, 1):
            grid = []
            for st in stations:
                col = []
                for lv in levels:
                    y = lv
                    if callable(lv):
                        y = lv(self.x_of(st, 0.0))
                        y = lv(self.x_of(st, y))
                    x = self.x_of(st, y)
                    p, n = self.at(x, y, side)
                    if st[0] == 1.0:                                        # the stem: both sides meet, the plating faces forward
                        n = normalize(v3(1.0, -0.25, side * 0.55))
                    elif st[0] == -1.0:
                        n = normalize(v3(-1.0, -0.35, side * 0.12))
                    if y <= -self.depth + 1e-6:
                        n = v3(0, -1, 0)
                    col.append((p + n * offset, n))
                grid.append(col)
            for i in range(len(stations) - 1):
                for j in range(len(levels) - 1):
                    q = [grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]]
                    pts = [a[0] for a in q]
                    c = sum(pts) / 4
                    out = sum(a[1] for a in q)
                    if np.linalg.norm(np.cross(pts[2] - pts[0], pts[3] - pts[1])) < 1e-8:
                        continue
                    colr = color(c[0], c[1], i, j)
                    # split along the shorter diagonal: no saw teeth where the lines gather
                    if np.linalg.norm(pts[0] - pts[2]) <= np.linalg.norm(pts[1] - pts[3]):
                        tri = ((0, 1, 2), (0, 2, 3))
                    else:
                        tri = ((0, 1, 3), (1, 2, 3))
                    for t in tri:
                        if np.linalg.norm(np.cross(pts[t[1]] - pts[t[0]], pts[t[2]] - pts[t[0]])) > 1e-9:
                            g._oriented([pts[k] for k in t], out, colr, 0, mat, normals=[q[k][1] for k in t])
                            if stains:
                                self._stain(g, mat, 3, lambda p: stains(p, side, i, j, colr))

    @staticmethod
    def _stain(g, mat, n, fn):
        """Gives the last n rows of a material their stains."""
        m = g.mats[mat]
        for k in range(len(m["pos"]) - n, len(m["pos"])):
            m["jnt"][k] = fn(m["pos"][k])

    def edge(self, stations, y, side, inset=0.0, dy=0.0):
        """The deck edge as a line of points."""
        out = []
        for st in stations:
            yy = y(self.x_of(st, 5.0)) if callable(y) else y
            x = self.x_of(st, yy)
            b = max(self.half(x, yy) - inset, 0.0)
            out.append(v3(x - (inset * 0.8 if st[0] == 1.0 else 0) + (inset * 0.8 if st[0] == -1.0 else 0), yy + dy, side * b))
        return out

    def floor(self, g, stations, y, color, mat="cloth", cols=(-1, -0.92, -0.46, 0, 0.46, 0.92, 1), edge="steel_ship_dk", camber=0.12, inset=0.0, up=1):
        """A deck: planks with a steel waterway along the edges."""
        rows = []
        for st in stations:
            yy = y(self.x_of(st, 5.0)) if callable(y) else y
            x = self.x_of(st, yy)
            b = max(self.half(x, yy) - inset, 0.0)
            rows.append([v3(x, yy + camber * (1 - c * c) * min(b / 5.0, 1.0), b * c) for c in cols])
        for i in range(len(rows) - 1):
            for j in range(len(cols) - 1):
                q = [rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]]
                if np.linalg.norm(np.cross(q[2] - q[0], q[3] - q[1])) < 1e-8:
                    continue
                g._oriented(q, v3(0, up, 0), edge if j in (0, len(cols) - 2) and edge else color, 0, mat, normals=[v3(0, up, 0)] * 4)

    def paint(self, g, tmp, side, x, y, lift=0.02):
        """Lays flat work (letters, an emblem: x right, y up, z out) onto the plating with its middle at (x, y). Seen from
        outside it reads from left to right on either side."""
        for mat, m in tmp.mats.items():
            pos, uv = m["pos"], m["uv"]
            for k in range(0, len(pos), 3):
                pts = []
                for p in pos[k:k + 3]:
                    q, n = self.at(x + p[0] * side, y + p[1], side)
                    pts.append(q + n * (lift + p[2]))
                a, b, c = pts
                nn = np.cross(b - a, c - a)
                if np.linalg.norm(nn) < 1e-12:
                    continue
                mm = g.mats[mat]
                nn = normalize(nn)
                for q, t in zip(pts, uv[k:k + 3]):
                    mm["pos"].append(q)
                    mm["nrm"].append(nn)
                    mm["uv"].append(t)
                    mm["jnt"].append(0)

    def round_stern(self, g, tmp, y0, lift=0.05):
        """Lays flat work round the stern, its middle on the centre line, following the plating at every height."""
        lines = {}

        def line(y):
            k = round(y, 2)
            if k not in lines:
                x0 = self.stern(k)
                xs = x0 + np.linspace(0.0, 1.0, 400) ** 2 * 9.0
                zs = np.array([self.half(x, k) for x in xs])
                lines[k] = (np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(xs), np.diff(zs)))]), xs, zs)
            return lines[k]
        for mat, mm in tmp.mats.items():
            for k in range(0, len(mm["pos"]), 3):
                pts = []
                for p in mm["pos"][k:k + 3]:
                    y = y0 + p[1]
                    s, xs, zs = line(y)
                    d = abs(p[0])
                    x, z = float(np.interp(d, s, xs)), float(np.interp(d, s, zs))
                    x1, z1 = float(np.interp(d + 0.12, s, xs)), float(np.interp(d + 0.12, s, zs))
                    side = 1 if p[0] > 0 else -1                        # seen from astern starboard (+z) is on the right
                    n = normalize(v3(z - z1, 0, x1 - x)) if d > 0.02 else v3(-1, 0, 0)
                    pts.append(v3(x, y, z * side) + v3(n[0], 0, n[2] * side) * lift)
                c = sum(pts) / 3
                g._oriented(pts, v3(-1, 0, c[2] * 0.4), "steel_white", 0, mat)

    def streaks(self, g, rng, side, spots, base="steel_ship", target=RUST, lift=0.02, around=0.93):
        """Stains run down the plating, strong at the top and fading out below and to both sides: [(x, y, width, length,
        strength), ...]. around: the stain of the plates they lie on: a number, or a function (point, side) -> factors."""
        rows = ((0.0, 0.55, 0.8), (0.06, 1.0, 1.0), (0.4, 0.8, 0.62), (1.0, 0.45, 0.0))
        for x, y, w, L, a in spots:
            ph = rng.uniform(0, 6)
            pts = []
            for t, ww, k in rows:
                xx = x + 0.035 * L * math.sin(ph + t * 3.5)
                line = []
                for sx in (-1, 0, 1):
                    p, n = self.at(xx + sx * w * ww * 0.6, y - L * t, side)
                    under = around(p, side) if callable(around) else (around,) * 3
                    line.append((p + n * lift, n, tint(*[u * f for u, f in zip(under, blend(base, target, a * k if sx == 0 else 0.0))])))
                pts.append(line)
            for r0, r1 in zip(pts, pts[1:]):
                for j in (0, 1):
                    q = [r0[j], r0[j + 1], r1[j + 1], r1[j]]
                    for t in ((0, 1, 2), (0, 2, 3)):
                        g._oriented([q[k][0] for k in t], q[0][1], base, 0, "cloth", normals=[q[k][1] for k in t])
                        m = g.mats["cloth"]
                        pos = m["pos"]
                        for r in range(len(pos) - 3, len(pos)):
                            m["jnt"][r] = min(((float(np.sum((pos[r] - q[k][0]) ** 2)), q[k][2]) for k in t))[1]


def quad_sign(g, c, w, h, col, text, tcol, n=(0, 0, 1)):
    """A small enamel plate with lettering."""
    n = normalize(v3(n))
    with frame(g, c, np.cross(UP, n), n):
        bbox(g, (0, 0, 0), (w, h, 0.02), col, "cloth", 0.005, "ZxXyY")
        lettering(g, text, 0, 0, 0.01, w * 0.86, h * 0.62, tcol, "cloth", depth=0.003)


def flat_text(text, height, col, width=40.0, depth=0.0, bold=0.19):
    t = Geo()
    lettering(t, text, 0, 0, 0, width, height, col, "cloth", bold=bold, depth=depth)
    return t


def cut(tmp, n=2):
    """Splits every triangle of a flat piece n times at its longest edge, so it can follow a curved hull."""
    out = Geo()
    for mat, m in tmp.mats.items():
        tris = [(m["pos"][k:k + 3], m["uv"][k]) for k in range(0, len(m["pos"]), 3)]
        for _ in range(n):
            new = []
            for (a, b, c), uv in tris:
                e = [np.linalg.norm(b - a), np.linalg.norm(c - b), np.linalg.norm(a - c)]
                k = int(np.argmax(e))
                if e[k] < 0.5:
                    new.append(((a, b, c), uv))
                    continue
                a, b, c = [(a, b, c), (b, c, a), (c, a, b)][k]
                h = (a + b) / 2
                new += [((a, h, c), uv), ((h, b, c), uv)]
            tris = new
        mm = out.mats[mat]
        for t, uv in tris:
            for p in t:
                mm["pos"].append(p)
                mm["nrm"].append(v3(0, 0, 1))
                mm["uv"].append(uv)
                mm["jnt"].append(0)
    return out


def seal(scale=1.0):
    """The regime's emblem as flat work for Hull.paint, less thick than on a building."""
    t = Geo()
    t.push(np.diag([1.0, 1.0, 0.35]), (0, 0, 0))
    P.emblem(t, (0, 0, 0), scale, (0, 0, 1), False)
    t.pop()
    return cut(t, 1)


def colours(head, foot, d, L, n=8, folds=0.24):
    """The regime's flag at its staff (from `head` to `foot`), blown out along d: red with black edges and the emblem, both
    sides. Returns a Geo with its origin at the head."""
    head, foot, d = v3(head), v3(foot), normalize(v3(d))
    g = local_geo(head)
    down = foot - head
    H = float(np.linalg.norm(down))
    out = normalize(np.cross(d, down))

    def at(u, v, lift=0.0):
        """u: 0..1 away from the staff, v: 0..1 down."""
        w = math.sin(u * 7.2 + v * 1.1 + 0.6) * folds * u ** 0.7 + 0.12 * math.sin(u * 13 + v * 3) * u
        return head + d * L * (u - 0.05 * u * u) + down * (v + 0.1 * u * u * (1 - 0.4 * v)) + out * (w + lift)

    def on(u, v, lift):
        """The same on the flat facets the cloth is made of."""
        k = min(int(u * n), n - 1)
        t = u * n - k
        v0, v1 = 0.12, 0.88
        s = (v - v0) / (v1 - v0)
        a, b = at(k / n, v0), at((k + 1) / n, v0)
        c, e = at(k / n, v1), at((k + 1) / n, v1)
        return (a * (1 - t) + b * t) * (1 - s) + (c * (1 - t) + e * t) * s + out * lift
    rows = ((0.0, "black"), (0.12, "red"), (0.88, "black"), (1.0, None))
    for i in range(n):
        for (v0, col), (v1, _) in zip(rows, rows[1:]):
            q = [(i / n, v0), ((i + 1) / n, v0), ((i + 1) / n, v1), (i / n, v1)]
            pts = [at(*p) for p in q]
            nn = normalize(np.cross(pts[1] - pts[0], pts[3] - pts[0]))
            for s in (1, -1):
                g._oriented([p + out * 0.01 * s for p in pts], nn * (s if nn @ out > 0 else -s), col, 0, "cloth")
    for s in (1, -1):
        for mat, mm in cut(seal(H * 0.36), 1).mats.items():
            for k in range(0, len(mm["pos"]), 3):
                pts = [on(0.47 + p[0] / L * s, 0.5 - p[1] / H, s * (0.045 + p[2])) for p in mm["pos"][k:k + 3]]
                c = np.cross(pts[1] - pts[0], pts[2] - pts[0])
                if np.linalg.norm(c) < 1e-12:
                    continue
                c = normalize(c)
                if c @ out * s < 0:
                    pts, c = pts[::-1], -c
                gm = g.mats["cloth"]
                for p in pts:
                    gm["pos"].append(g._xf(p))
                    gm["nrm"].append(c)
                    gm["uv"].append(mm["uv"][k])
                    gm["jnt"].append(0)
    return g


# ---------------------------------------------------------------------------
# the cruiser Obedience
# ---------------------------------------------------------------------------

SHIP, LIGHT, DARK, DECK = "steel_ship", "steel_ship_lt", "steel_ship_dk", "wood_deck"


def cruiser_hull():
    def stem(y):
        if y >= 0:
            return 57.0 + 5.0 * (y / 7.8) ** 1.2
        return 57.0 - 7.8 * (-y / 5.0) ** 1.9

    def stern(y):
        if y >= 0:
            return -60.6 - 1.4 * min(y / 4.8, 1.0) ** 0.6
        return -60.6 + 17.0 * (-y / 5.0) ** 1.25

    return Hull(14.0, 5.0, 14.0, -14.0, stem, stern, None, bow=(1.25, 2.35), aft=(1.5, 3.0), flat=6.0, bilge=2.4, stern_round=1.75, flare_y=7.6)


def quarterdeck(x):
    return 4.75 + 0.35 * max((-22.0 - x) / 40.0, 0.0) ** 2 + 0.7 * max((x + 22.0) / 84.0, 0.0) ** 1.5


def forecastle(x):
    return 6.95 + 0.95 * max(x / 62.0, 0.0) ** 2.0


BREAK = -21.0        # where the forecastle deck steps down to the quarterdeck


def turret(name, c, gun_l=8.6, seed=1):
    """A twin turret: a faceted gunhouse with rounded edges, two barrels in canvas blast bags, sighting hoods, periscopes,
    hatches and ladders. c: on the deck, on the turning axis; barrels towards +x. Returns the node."""
    c = v3(c)
    g = local_geo(c)
    g.push(None, c)
    # roller path and gunhouse
    lathe(g, (0, 0, 0), [(2.75, -0.05), (2.75, 0.34), (2.55, 0.42)], DARK, "cloth", sides=22)
    rings = []
    for x, w, y0, y1, r in ((-3.0, 3.6, 0.62, 2.05, 0.22), (-2.7, 4.3, 0.42, 2.42, 0.3), (-0.4, 5.3, 0.4, 2.62, 0.34), (1.9, 5.0, 0.4, 2.5, 0.34), (3.15, 4.1, 0.44, 1.75, 0.3), (3.4, 3.7, 0.62, 1.4, 0.2)):
        ring = fillet_poly([(-w / 2, y0), (w / 2, y0), (w / 2 * 0.99, y0 + (y1 - y0) * 0.62), (w / 2 * 0.86, y1), (-w / 2 * 0.86, y1), (-w / 2 * 0.99, y0 + (y1 - y0) * 0.62)], [r * 0.4, r * 0.4, r, r, r, r], 2)
        rings.append([v3(x, p[1], p[0]) for p in ring])
    loft(g, rings, LIGHT, "cloth", smooth=True, crease=32, cap0=True, cap1=True)
    # roof: a darker cover plate, hatches, periscopes, sighting hoods, vents
    for x, z in ((-1.7, 1.0), (-1.7, -1.0)):
        g.rbox((x, 2.58, z), (0.9, 0.12, 0.8), DARK, 0, "cloth", bevel=0.05, rot=euler_deg(0, 0, 4))
        rod(g, (x - 0.3, 2.66, z - 0.25), (x - 0.3, 2.66, z + 0.25), 0.03, "steel_dark")
    for z in (-1.85, 1.85):
        lathe(g, (0.7, 2.5, z), [(0.34, 0.0), (0.34, 0.24), (0.22, 0.4), (0.0, 0.43)], LIGHT, "cloth", sides=9)
        qbox(g, (1.02, 2.66, z), (0.08, 0.1, 0.34), "black", "cloth", "XyYzZ")
    lathe(g, (-0.4, 2.58, 0), [(0.24, 0.0), (0.24, 0.2), (0.34, 0.24), (0.3, 0.36), (0.0, 0.4)], LIGHT, "cloth", sides=8)
    for sz in (-1, 1):                                                        # range-finder ears, foot rungs, armour bolts
        g.rbox((-1.95, 1.75, sz * 2.45), (0.75, 0.5, 0.55), LIGHT, 0, "cloth", bevel=0.1)
        qbox(g, (-1.95, 1.78, sz * 2.735), (0.4, 0.22, 0.02), "black", "cloth", "zZ")
        for k in range(5):
            rod(g, (-0.95 - 0.18, 0.75 + k * 0.32, sz * 2.66), (-0.95 + 0.18, 0.75 + k * 0.32, sz * 2.66), 0.03, DARK)
        for k in range(7):
            rivets(g, [(0.1 + k * 0.32, 1.86, sz * 2.62), (0.1 + k * 0.32, 0.62, sz * 2.62)], (0, 0, sz), DARK, 0.045, "cloth")
    steel_door(g, (-3.02, 0.35, 0), (-1, 0, 0), h=1.25, w=0.62)
    # guns
    for sz in (-1, 1):
        z = sz * 0.95
        y = 1.34
        curve_tube(g, [(2.9, y, z), (3.6, y, z), (4.15, y + 0.015, z)], 0.58, "canvas_tarp", "cloth", sides=12, r_end=0.4, caps=False)
        for k in range(3):
            torus(g, (3.3 + k * 0.27, y, z), (1, 0, 0), 0.545 - k * 0.055, 0.05, "canvas_tarp", "cloth", seg=12, sides=4)
        L = gun_l + 2.4
        lathe(g, (0, y, z), [(0.37, 3.6), (0.37, 5.2), (0.33, 5.3), (0.29, 7.2), (0.255, 7.28), (0.2, L - 0.75), (0.2, L - 0.35), (0.245, L - 0.22), (0.245, L - 0.02), (0.215, L), (0.12, L), (0.11, L - 0.5), (0.0, L - 0.52)],
              LIGHT, "cloth", sides=12, axis=(1, 0, 0), crease=35, colors=[LIGHT] * 10 + ["black"] * 2)
        torus(g, (5.24, y, z), (1, 0, 0), 0.365, 0.035, DARK, "cloth", seg=12, sides=4)
    g.pop()
    muzzle = c + v3(gun_l + 2.4, 1.34, 0)

    def wear(col, p, n, a):
        return DARK if col == LIGHT and n[1] > 0.8 else None                       # roofs painted like the decks
    weather(g, wear, mats=("cloth",))
    return (name, g, c, [("muzzle", None, muzzle, [])])


def deck_gun(g, c, yaw, col=LIGHT):
    """A 10 cm gun behind an open shield on a pedestal, pointing along +x turned by yaw."""
    g.push(rot_y(yaw), v3(c))
    lathe(g, (0, 0, 0), [(1.0, 0.0), (1.0, 0.1), (0.5, 0.16), (0.42, 0.9), (0.6, 1.05)], DARK, "cloth", sides=12)
    sh = []
    for x, w, y0, y1 in ((-1.1, 1.05, 0.55, 2.15), (0.5, 1.15, 0.5, 2.2), (1.15, 0.8, 0.55, 1.55)):
        sh.append([v3(x, y0, -w), v3(x, y0 + (y1 - y0) * 0.7, -w), v3(x, y1, -w * 0.72), v3(x, y1, w * 0.72), v3(x, y0 + (y1 - y0) * 0.7, w), v3(x, y0, w)])
    loft(g, sh, col, "cloth", smooth=True, close=False, crease=25, flip=False)
    loft(g, sh, DARK, "cloth", smooth=True, close=False, crease=25, flip=True)
    f = sh[-1]
    oriented(g, f, (1, 0, 0), col)
    oriented(g, f, (-1, 0, 0), DARK)
    g.rbox((-0.1, 1.3, 0), (1.9, 0.5, 0.6), DARK, 0, "cloth", bevel=0.08)
    up = 0.1
    d = v3(math.cos(up), math.sin(up), 0)
    a = v3(0.9, 1.4, 0)
    g.lathe(a, d, [(0.2, 0.0), (0.17, 1.1), (0.11, 1.2), (0.085, 3.7), (0.115, 3.8), (0.115, 4.1), (0.0, 4.1)], col, 0, "cloth", sides=8, caps=False, crease=40)
    for z in (-0.62, 0.62):
        rod(g, (-0.3, 0.75, z), (-0.3, 1.5, z), 0.05, DARK)
        g.rbox((-0.6, 0.8, z), (0.4, 0.07, 0.35), DARK, 0, "cloth", bevel=0.02)
    g.pop()


def aa_tub(g, c, r=1.55, yaw=0.0, wall=1.05, col=LIGHT):
    """A round tub with twin light guns pointing up."""
    c = v3(c)
    lathe(g, c, [(r * 0.72, -0.5), (r, -0.1), (r, wall), (r - 0.07, wall + 0.03), (r - 0.09, wall), (r - 0.09, 0.05), (0.0, 0.05)], col, "cloth", sides=14, colors=[col, col, DARK, col, col, DARK])
    g.push(rot_y(yaw), c)
    lathe(g, (0, 0.05, 0), [(0.42, 0.0), (0.2, 0.25), (0.16, 0.95)], DARK, "cloth", sides=8)
    g.rbox((0, 1.15, 0), (0.7, 0.42, 0.5), DARK, 0, "cloth", bevel=0.06, rot=euler_deg(0, 0, 35))
    d = v3(math.cos(0.75), math.sin(0.75), 0)
    for z in (-0.17, 0.17):
        g.lathe(v3(0.1, 1.2, z), d, [(0.07, 0.0), (0.05, 0.6), (0.035, 1.9), (0.06, 1.95), (0.06, 2.1), (0.0, 2.1)], "steel_dark", 0, "metal", sides=6, caps=False)
    oriented(g, [(0.42, 1.0, -0.6), (0.42, 1.0, 0.6), (0.2, 1.75, 0.6), (0.2, 1.75, -0.6)], (1, 0.3, 0), col)
    oriented(g, [(0.42, 1.0, -0.6), (0.42, 1.0, 0.6), (0.2, 1.75, 0.6), (0.2, 1.75, -0.6)], (-1, -0.3, 0), DARK)
    g.pop()


def lamp_mount(g, c, yaw, r=0.62, col=LIGHT):
    """A searchlight on its fork, looking along +x turned by yaw."""
    g.push(rot_y(yaw), v3(c))
    lathe(g, (0, 0, 0), [(0.5, 0.0), (0.24, 0.12), (0.2, 0.35)], DARK, "cloth", sides=8)
    for z in (-1, 1):
        beam(g, (0, 0.35, z * 0.1), (0, 0.5 + r * 0.9, z * r * 1.12), 0.12, 0.1, DARK, "cloth", up=(1, 0, 0))
    c0 = v3(0, 0.55 + r, 0)
    d = v3(math.cos(0.12), math.sin(0.12), 0)
    g.lathe(c0, d, [(0.0, -r * 0.95), (r * 0.55, -r * 0.85), (r * 0.95, -r * 0.45), (r, 0.0), (r, r * 0.55), (r * 1.08, r * 0.6), (r * 1.08, r * 0.72), (r * 0.92, r * 0.72)], col, 0, "cloth", sides=12, caps=False)
    g.lathe(c0, d, [(r * 0.93, r * 0.62), (0.0, r * 0.66)], "window", 0, "metal", sides=12, caps=False)
    g.pop()


def funnel(g, x, y0, y1, rx, rz, rake=0.075, band=None, cap="black", n=20):
    """An oval funnel, open at the top: casing, rounded foot, bands, a black cap with a cowl, a dark shaft inside with its grid,
    steam pipes with their whistle, rungs and a walkway."""
    H = y1 - y0
    cx = lambda y: x - rake * (y - y0)
    ring = lambda y, k=1.0: [v3(cx(y) + rx * k * math.cos(2 * math.pi * i / n), y, rz * k * math.sin(2 * math.pi * i / n)) for i in range(n)]
    lv = [(y0, 1.16, DARK), (y0 + 0.35, 1.05, SHIP), (y0 + 0.8, 1.0, LIGHT)]
    if band:
        lv += [(y1 - 4.3, 1.0, band), (y1 - 2.5, 1.0, LIGHT)]
    lv += [(y1 - 2.0, 1.0, cap), (y1 - 0.35, 1.0, cap), (y1 - 0.18, 1.09, cap), (y1, 1.1, cap), (y1 + 0.02, 0.98, "soot"), (y1 - 0.5, 0.94, "soot"), (y1 - 2.6, 0.93, "soot")]
    rows = [ring(y, k) for y, k, _ in lv]
    outer = [i for i in range(len(lv)) if lv[i][0] <= y1 + 1e-6][:len(lv) - 3 + 1]
    m = len(lv) - 3
    loft(g, rows[:m + 1], LIGHT, "cloth", smooth=True, crease=42, colors=[c for _, _, c in lv[:m]])
    loft(g, rows[m:], "soot", "cloth", smooth=True, inward=True, crease=60)
    c0 = v3(cx(y1 - 2.6), y1 - 2.6, 0)
    for i in range(n):
        g._oriented([c0, rows[-1][i], rows[-1][(i + 1) % n]], v3(0, 1, 0), "black", 0, "cloth")
    for k in range(-2, 3):                                                    # the grid over the shaft
        zz = k * rz * 0.36
        hx = rx * 0.94 * math.sqrt(max(1 - (zz / rz) ** 2, 0))
        beam(g, (cx(y1) - hx, y1 - 0.35, zz), (cx(y1) + hx, y1 - 0.35, zz), 0.09, 0.12, "steel_dark", "cloth", up=UP, bevel=0)
    for y, w in ((y0 + 2.4, 0.05), (y0 + H * 0.52, 0.05), (y1 - 2.3, 0.07)):                                      # hoops
        rr = ring(y, 1.015)
        curve_tube(g, rr + [rr[0]], w, DARK, "cloth", sides=4, smooth=False, caps=False)
    # steam pipes before and behind, the whistle, rungs
    for sx, dz in ((1, 0.32), (1, -0.32), (-1, 0.36), (-1, -0.36), (-1, 0.0)):
        px = rx * 1.1 * math.sqrt(max(1 - (dz / rz) ** 2, 0)) + 0.06
        p0, p1 = v3(cx(y0) + sx * px, y0, dz), v3(cx(y1) + sx * px, y1 + 0.5 - 0.35 * abs(dz), dz)
        rod(g, p0, p1, 0.12 if dz else 0.16, SHIP, "cloth", sides=7)
        lathe(g, p1, [(0.12, 0.0), (0.16, 0.02), (0.16, 0.16), (0.1, 0.2), (0.0, 0.2)], "black", "cloth", sides=7)
        for y in (y0 + 2.2, y0 + H * 0.55, y1 - 1.4):
            qbox(g, (cx(y) + sx * (px - 0.06), y, dz), (0.2, 0.1, 0.3), DARK, "cloth")
    lathe(g, (cx(y0 + H * 0.62) + rx * 1.1 + 0.42, y0 + H * 0.62, 0), [(0.05, 0.0), (0.05, 0.25), (0.16, 0.28), (0.16, 0.8), (0.05, 0.9), (0.0, 0.95)], "bronze", "metal", sides=8)
    for sz in (-1, 1):
        for k in range(int(H / 0.45)):
            y = y0 + 0.6 + k * 0.45
            if y < y1 - 0.4:
                rod(g, (cx(y) - 0.2, y, sz * (rz * 1.0 + 0.09)), (cx(y) + 0.2, y, sz * (rz * 1.0 + 0.09)), 0.028, DARK, "cloth", sides=3)
        if band:                                                                 # the emblem on the band
            t = Geo()
            t.push(np.diag([1.0, 1.0, 0.3]), (0, 0, 0))
            P.emblem(t, (0, 0, 0), 0.82, (0, 0, 1), False)
            t.pop()
            yb = y1 - 3.4
            for mat, mm in cut(t, 1).mats.items():
                for k in range(0, len(mm["pos"]), 3):
                    pts = []
                    for p in mm["pos"][k:k + 3]:
                        xx = p[0] * sz
                        zz = rz * math.sqrt(max(1 - (xx / rx) ** 2, 0.0))
                        nn = normalize(v3(xx / rx ** 2, 0, sz * zz / rz ** 2))
                        pts.append(v3(cx(yb + p[1]) + xx, yb + p[1], sz * zz) + nn * (0.03 + p[2]))
                    nn = np.cross(pts[1] - pts[0], pts[2] - pts[0])
                    if np.linalg.norm(nn) > 1e-12:
                        for p in pts:
                            gm = g.mats[mat]
                            gm["pos"].append(g._xf(p))
                            gm["nrm"].append(normalize(nn))
                            gm["uv"].append(mm["uv"][k])
                            gm["jnt"].append(0)
    return cx


def ship_ladder(g, a, b, w=0.75, col=DARK):
    """A steep companion ladder with treads and hand rails from a (foot) to b (head)."""
    a, b = v3(a), v3(b)
    d = b - a
    flat = normalize(v3(d[0], 0, d[2]))
    side = np.cross(flat, UP)
    for s in (-1, 1):
        beam(g, a + side * s * w / 2, b + side * s * w / 2, 0.05, 0.2, col, "cloth", up=UP, bevel=0)
        rod(g, a + side * s * w / 2 + v3(0, 0.95, 0), b + side * s * w / 2 + v3(0, 0.95, 0), 0.03, LIGHT, "cloth", sides=3)
        for t in (0.08, 0.92):
            p = a + d * t + side * s * w / 2
            rod(g, p, p + v3(0, 0.95, 0), 0.03, LIGHT, "cloth", sides=3)
    n = max(3, int(abs(d[1]) / 0.3))
    R = np.column_stack([flat, v3(0, 1, 0), side])
    for k in range(1, n):
        qbox(g, a + d * k / n, (0.24, 0.05, w), col, "cloth", "xXyY", rot=R)


@tessellation(0.22, 28)
def cruiser():
    """The light cruiser Obedience, 124 m long, flagship of Commodore Skarn: raked stem and round stern, forecastle deck to
    the main mast, two twin turrets forward (b over a) and one aft, a tower bridge with a director on top, two funnels, tripod masts, boats
    in davits, light guns in tubs, torpedo tubes, anchors, rails, rigging, screws and rudder. Grey over red-brown bottom
    paint, with rust below everything that drips."""
    h = cruiser_hull()
    g = Geo()
    rng = random.Random(1201)
    st = h.stations(15, 9, 13)
    # --- plating -------------------------------------------------------------------------------------------------
    patches = {}

    def plate(x, y, i, j):
        if y < -0.35:
            return "steel_boot"
        if y < 0.12:
            return "steel_weed"
        if y < 0.95:
            return "steel_boot"
        return SHIP

    def dirt(p, side, i, j, col):
        """Plates of slightly different paint, dirt and rust creeping up from the water, drips below the deck edge."""
        k = ((i + 3 * j) // 2, j, side)
        if k not in patches:
            patches[k] = 0.8 + 0.2 * rng.random() ** 0.6
        a = patches[k] * (0.94 + 0.06 * math.sin(p[0] * 1.9 + side) * math.sin(p[1] * 1.3))
        if col != SHIP:
            return (a, a, a)
        low = max(1.0 - (p[1] - 0.95) / 1.6, 0.0)
        n = 0.5 + 0.5 * math.sin(p[0] * 0.9 + side * 2) * math.sin(p[0] * 0.23 + 1.0)
        return blend(SHIP, (80, 64, 50), 0.75 * low * n, a * (1 - 0.12 * low))

    def under(p, side):
        """The stains of the plate at a point of the hull."""
        x, y = p[0], p[1]
        q = quarterdeck(x)
        if y > q - 0.05:
            i = [h.x_of(s, y) for s in fst]
            return dirt(p, side, max(sum(1 for v in i if v <= x) - 1, 0) + 100, (0 if y < mid(x) else 1) + 50, SHIP)
        i = [h.x_of(s, y) for s in st]
        lv = [v(x) if callable(v) else v for v in low + up[1:]]
        return dirt(p, side, max(sum(1 for v in i if v <= x) - 1, 0), max(sum(1 for v in lv if v <= y) - 1, 0), SHIP)
    low = [-5.0, -4.9, -4.55, -3.7, -2.4, -1.2, -0.35, 0.12, 0.95]
    up = [0.95, lambda x: 0.95 + (quarterdeck(x) - 0.95) * 0.36, lambda x: 0.95 + (quarterdeck(x) - 0.95) * 0.7, quarterdeck]
    h.skin(g, st, low + up[1:], plate, stains=lambda *a: tint(*dirt(*a)))
    # the forecastle's side: from the break to the stem, one strake higher; the break itself sweeps down in a curve
    fs = [(0.0, BREAK), (0.0, BREAK + 3.5)] if BREAK >= h.x1 else None
    sb = -(h.x1 - BREAK) / (h.x1 - h.stern(5.0))
    fst = [(sb, None), (sb * 0.5, None)] + [s for s in st if s[0] > 0 or s[1] is not None]
    mid = lambda x: (quarterdeck(x) + forecastle(x)) / 2
    h.skin(g, fst, [quarterdeck, mid, forecastle], lambda x, y, i, j: plate(x, y, i, j), stains=lambda p, side, i, j, c: tint(*dirt(p, side, i + 100, j + 50, c)))
    for side in (-1, 1):
        prev = None
        for k in range(9):                                                      # the sweep down to the quarterdeck
            t = k / 8
            x = BREAK - 4.6 * t
            y = quarterdeck(x) + (forecastle(BREAK) - quarterdeck(x)) * (1 - math.sin(math.pi / 2 * t))
            a, n = h.at(x, quarterdeck(x), side)
            b, _ = h.at(x, y, side)
            if prev:
                for s, inn in ((1, 0.0), (-1, 0.05)):
                    off = -n * inn
                    oriented(g, [prev[0] + off, a + off, b + off, prev[1] + off], n * s, SHIP)
            prev = (a, b)
    # stem bar, rubbing strake at the deck edges, bilge keels, armour belt
    ys = [forecastle(62) + 0.05, 6.4, 4.8, 3.2, 1.6, 0.4, -0.6, -1.8, -3.0, -4.0, -4.7, -4.95]
    curve_tube(g, [(h.stem(y) - 0.02, y, 0) for y in ys if y > 0.9], 0.17, SHIP, "cloth", sides=6)
    curve_tube(g, [(h.stem(y) - 0.02, y, 0) for y in ys if y < 1.0], 0.17, "steel_boot", "cloth", sides=6)
    for side in (-1, 1):
        q = [s for s in st if s[0] == -1.0 or h.x_of(s, 5.0) <= BREAK + 0.3]
        curve_tube(g, h.edge(q, quarterdeck, side, 0.0, 0.02), 0.09, DARK, "cloth", sides=5, smooth=False)
        curve_tube(g, h.edge(fst, forecastle, side, 0.0, 0.02), 0.09, DARK, "cloth", sides=5, smooth=False)
        rows = []
        for k in range(15):
            x = -27 + 52 * k / 14
            end = 0.0 if k in (0, 14) else 1.0
            row = []
            for y, o in ((-1.6, 0.0), (-1.5, 0.12 * end), (1.9, 0.12 * end), (2.05, 0.0)):
                p, n = h.at(x, y, side)
                row.append(p + n * (o + 0.005))
            rows.append(row)
        for k in range(14):
            for j, c in ((1, None), (2, SHIP)):
                ys2 = [rows[k][j], rows[k + 1][j], rows[k + 1][j + 1], rows[k][j + 1]]
                if j == 2:
                    oriented(g, ys2, (0, 1, side * 0.6), SHIP)
                    continue
                # the belt is painted like the hull behind it
                for y0, y1, cc in ((-1.5, -0.35, "steel_boot"), (-0.35, 0.12, "steel_weed"), (0.12, 0.95, "steel_boot"), (0.95, 1.9, SHIP)):
                    f0, f1 = (y0 + 1.5) / 3.4, (y1 + 1.5) / 3.4
                    a0, a1 = rows[k][1] + (rows[k][2] - rows[k][1]) * f0, rows[k][1] + (rows[k][2] - rows[k][1]) * f1
                    b0, b1 = rows[k + 1][1] + (rows[k + 1][2] - rows[k + 1][1]) * f0, rows[k + 1][1] + (rows[k + 1][2] - rows[k + 1][1]) * f1
                    oriented(g, [a0, b0, b1, a1], (0, 0, side), cc)
                    h._stain(g, "cloth", 6, lambda p: tint(*dirt(p, side, k + 200, 60, cc)))
            oriented(g, [rows[k][0], rows[k + 1][0], rows[k + 1][1], rows[k][1]], (0, -1, side * 0.4), "steel_boot")
        for k in range(8):                                                      # bilge keel
            x0, x1 = -20 + 5 * k, -20 + 5 * (k + 1)
            a, n = h.at(x0, -3.9, side)
            b, n2 = h.at(x1, -3.9, side)
            d = normalize(v3(0, -0.8, side))
            oriented(g, [a, b, b + d * 0.6, a + d * 0.6], (0, 1, side), "steel_boot")
            oriented(g, [a, b, b + d * 0.6, a + d * 0.6], (0, -1, -side), "steel_boot")
    _cruiser_side(g, h, rng, under)
    _cruiser_bottom(g, h)
    # --- decks ------------------------------------------------------------------------------------------------------
    qst = [s for s in st if h.x_of(s, 5.0) < BREAK + 0.3] + [(sb, None)]
    h.floor(g, qst, quarterdeck, DECK)
    h.floor(g, fst, forecastle, DECK)
    bh = [(BREAK, h.half(BREAK, 5.5) * k / 6) for k in range(-6, 7)]
    for (x0, z0), (x1, z1) in zip(bh, bh[1:]):                                   # the bulkhead at the break
        oriented(g, [(x0, quarterdeck(x0), z0), (x1, quarterdeck(x1), z1), (x1, forecastle(x1) + 0.12 * (1 - (z1 / 7) ** 2), z1), (x0, forecastle(x0) + 0.12 * (1 - (z0 / 7) ** 2), z0)], (-1, 0, 0), SHIP)
    _cruiser_forecastle(g, h, rng)
    _cruiser_middle(g, h, rng)
    _cruiser_bridge(g, h, rng)
    _cruiser_aft(g, h, rng)
    _cruiser_masts(g, h, rng)
    # guard rails along the deck edges
    for side in (-1, 1):
        run = [s for s in fst if h.x_of(s, 7.0) < 59.6]
        rails(g, h.edge(run, forecastle, side, 0.22), step=2.4)
        run = [s for s in st if h.x_of(s, 5.0) < BREAK - 4.2 and s[0] > -0.999]
        rails(g, h.edge(run, quarterdeck, side, 0.22) + [v3(BREAK - 4.4, quarterdeck(BREAK - 4.4), side * (h.half(BREAK - 4.4, 5.0) - 0.22))], step=2.4)

    a, b = v3(-60.7, quarterdeck(-60.7), 0), v3(-62.9, quarterdeck(-60.7) + 6.2, 0)
    ensign = colours(a + (b - a) * 0.97, a + (b - a) * 0.52, v3(-0.96, -0.1, 0.27), 4.4)
    ta = turret("turret_a", (38.0, forecastle(38.0) + 0.1, 0), seed=1)
    tb = turret("turret_b", (29.0, 9.9, 0), seed=2)
    tc = turret("turret_c", (-45.5, quarterdeck(-45.5) + 0.1, 0), seed=3)
    save("cruiser", [("hull", g, (0, 0, 0), []), ta, tb, tc, ("ensign", ensign, a + (b - a) * 0.97, [])], shade=dict(voxel=0.3, reach=9.0, floor=0.4, strength=1.15, mottle=0.16))


def _cruiser_side(g, h, rng, under):
    """What is on the ship's side: portholes, name, emblem, anchors, scuppers, rust, ladders, boat booms."""
    hawse = (53.2, 5.3)
    for side in (-1, 1):
        rust = []
        for x in np.arange(-17.0, 43.5, 2.15):                                     # two rows forward, one aft
            for y in (5.75, 3.35):
                if y > 5 and 30.5 < x < 43.5 or rng.random() < 0.1 or y < 5 and x > 45:
                    continue
                yy = y + 0.75 * max(x / 62.0, 0) ** 2
                p, n = h.at(x, yy, side)
                scuttle(g, p, n, 0.21)
                if rng.random() < 0.3:
                    rust.append((x, yy - 0.16, 0.24, rng.uniform(0.8, 2.6), rng.uniform(0.4, 0.8)))
        for x in np.arange(-56.5, -23.0, 2.15):
            if rng.random() < 0.1 or -57.5 < x < -46.5:
                continue
            p, n = h.at(x, 3.3, side)
            scuttle(g, p, n, 0.21)
            if rng.random() < 0.3:
                rust.append((x, 3.14, 0.24, rng.uniform(0.6, 1.8), rng.uniform(0.4, 0.8)))
        # name, emblem
        h.paint(g, cut(flat_text("OBEDIENCE", 1.25, "steel_white", 11.0, 0.0, 0.2), 1), side, 36.4, 5.55, 0.03)
        h.paint(g, seal(1.45), side, 47.4, 4.9, 0.02)
        # hawse pipe, anchor, its chain hole on deck
        p, n = h.at(*hawse, side)
        u = normalize(np.cross(UP, n))
        w = np.cross(n, u)
        R = np.column_stack([u, w, n])
        g.push(R, p)
        lathe(g, (0, 0, 0), [(0.95, -0.12), (0.95, 0.1), (0.8, 0.22), (0.62, 0.2), (0.45, -0.05), (0.0, -0.08)], DARK, "cloth", sides=14, axis=(0, 0, 1), colors=[SHIP, SHIP, DARK, "black", "black"])
        g.rbox((0, 0.15, 0.3), (0.3, 1.5, 0.28), "black", 0, "cloth", bevel=0.06)                                 # stockless anchor: shank, crown, flukes
        g.rbox((0, -0.78, 0.34), (1.55, 0.42, 0.4), "black", 0, "cloth", bevel=0.1)
        for s in (-1, 1):
            pts = [(s * 0.72, -0.72, 0.36), (s * 0.95, -0.3, 0.42), (s * 0.9, 0.35, 0.44)]
            curve_tube(g, pts, 0.24, "black", "cloth", sides=6, r_end=0.07)
        g.pop()
        rust += [(hawse[0] - 0.75, hawse[1] - 0.7, 0.7, 3.2, 0.95), (hawse[0] - 0.05, hawse[1] - 0.95, 1.0, 3.9, 1.0), (hawse[0] + 0.6, hawse[1] - 0.8, 0.6, 2.8, 0.9)]
        # scuppers with pipes down the side, and what runs out of them
        for x in (-51, -40, -31, -18.5, -9.5, 1.5, 12.5, 24.5, 33.0):
            top = quarterdeck(x) if x < BREAK else forecastle(x)
            p, n = h.at(x, top - 0.35, side)
            qbox(g, p + n * 0.05, (0.42, 0.24, 0.12), DARK, "cloth", rot=np.column_stack([normalize(np.cross(UP, n)), np.cross(n, normalize(np.cross(UP, n))), n]))
            rust.append((x, top - 0.42, rng.uniform(0.5, 0.85), rng.uniform(2.0, 4.2), rng.uniform(0.7, 1.0)))
        for _ in range(30):                                                       # here and there from the seams of the plates
            x = rng.uniform(-56, 50)
            top = quarterdeck(x) if x < BREAK else forecastle(x)
            L = rng.uniform(0.8, 2.4)
            rust.append((x, rng.uniform(1.6 + L * 0.6, top - 0.1), rng.uniform(0.2, 0.6), L, rng.uniform(0.35, 0.85)))
        h.streaks(g, rng, side, rust, around=under)
        # draught marks at the stem and the stern
        for x0 in (53.4, -52.0):
            for k in range(6):
                y = 0.35 + k * 0.55
                h.paint(g, flat_text(str((k * 2 + 4) % 10), 0.34, "steel_white", 2.0), side, x0 + (0.45 * k if x0 > 0 else 0) * 0.6, y, 0.05)
        # accommodation ladder from the quarterdeck to the water, on its davit
        a, n = h.at(-33.5, quarterdeck(-33.5), side)
        b, _ = h.at(-25.0, 0.8, side)
        a, b = a + n * 0.75, b + n * 0.75
        for s in (-0.4, 0.4):
            beam(g, a + n * s, b + n * s, 0.06, 0.26, LIGHT, "cloth", up=UP, bevel=0)
            rod(g, a + n * s + v3(0, 0.95, 0), b + n * s + v3(0, 0.95, 0), 0.035, LIGHT, "cloth", sides=3)
        for k in range(1, 18):
            q = a + (b - a) * k / 18
            qbox(g, q, (0.26, 0.05, 0.8), "wood_deck", "cloth", "xXyY")
            if k % 4 == 0:
                for s in (-0.4, 0.4):
                    rod(g, q + n * s, q + n * s + v3(0, 0.95, 0), 0.03, LIGHT, "cloth", sides=3)
        for q, sx in ((a, -1), (b, 1)):
            sbox(g, q + v3(sx * 0.7, -0.06, 0), (1.5, 0.12, 1.25), "wood_deck", "cloth")
        rod(g, a + v3(0.6, 0, 0), a + v3(0.6, 3.2, 0), 0.07, LIGHT, "cloth")
        rod(g, a + v3(0.6, 3.2, 0), b + v3(0.2, 0.9, 0), 0.03, "steel_dark", "cloth", sides=3)
        # boat boom swung out amidships
        p, n = h.at(-3.0, 6.2, side)
        rod(g, p, p + v3(1.0, 0.5, side * 6.5), 0.13, "wood_deck", "cloth", sides=6, caps=True, r1=0.08)
        rod(g, p + v3(0.2, 3.4, 0.0), p + v3(1.0, 0.5, side * 6.4), 0.03, "steel_dark", "cloth", sides=3)
        for t in (0.55, 0.95):
            q = p + v3(1.0, 0.5, side * 6.5) * t
            rod(g, q, q - v3(0, 4.2, 0), 0.025, "rope", "cloth", sides=3)
    # the name round the stern
    h.round_stern(g, cut(flat_text("OBEDIENCE", 0.95, "steel_white", 7.6, 0.0, 0.2), 1), 3.15)


def _cruiser_bottom(g, h):
    """Screws, shafts and rudder, for the moment she rolls over."""
    B = "steel_boot"
    for s in (-1, 1):
        z = s * 2.9
        a, b = v3(-36.0, -3.6, z * 0.9), v3(-48.5, -3.75, z)
        rod(g, a, b, 0.2, B, "cloth", sides=7)
        for dz in (0.0, -1.7 * s):
            beam(g, (-47.2, -3.75, z), (-46.6, -1.6, z + dz), 0.1, 0.5, B, "cloth", up=(0, 0, 1), bevel=0)
        lathe(g, b, [(0.34, 0.6), (0.36, 0.2), (0.3, -0.3), (0.0, -0.75)], "bronze", "metal", sides=9, axis=(1, 0, 0))
        for k in range(3):
            w = 2 * math.pi * k / 3 + 0.4 * s
            d = v3(0, math.cos(w), math.sin(w))
            t = v3(0, -math.sin(w), math.cos(w)) * s
            rows = []
            for r, wd, tw in ((0.25, 0.32, 0.9), (0.8, 0.62, 0.62), (1.3, 0.62, 0.42), (1.68, 0.2, 0.34)):
                e = normalize(t * math.cos(tw) + v3(1, 0, 0) * math.sin(tw))
                rows.append([b + d * r - e * wd / 2 * 1.4, b + d * r + e * wd / 2 * 1.4])
            for r0, r1 in zip(rows, rows[1:]):
                for q in (1, -1):
                    oriented(g, [r0[0], r0[1], r1[1], r1[0]], v3(q, 0, 0), "bronze", "metal")
    rud = [(-50.4, -1.3), (-51.0, -4.7), (-53.6, -4.7), (-54.6, -1.0)]
    for s in (-1, 1):
        oriented(g, [(x, y, s * 0.2) for x, y in rud], (0, 0, s), B)
    for (x0, y0), (x1, y1) in zip(rud, rud[1:] + rud[:1]):
        oriented(g, [(x0, y0, -0.2), (x0, y0, 0.2), (x1, y1, 0.2), (x1, y1, -0.2)], (y0 - y1, x1 - x0, 0) if False else ((x0 + x1) / 2 + 52.4, (y0 + y1) / 2 + 3, 0), B)


def _cruiser_forecastle(g, h, rng):
    """The deck before the bridge: jackstaff, capstans and chains, breakwater, bollards, hatches, floats."""
    F = forecastle
    rod(g, (60.6, F(60.6), 0), (61.6, F(60.6) + 3.6, 0), 0.05, LIGHT, "cloth")
    lathe(g, (61.6, F(60.6) + 3.6, 0), [(0.05, 0), (0.1, 0.06), (0.0, 0.16)], "gold_dark", "metal", sides=6)
    for sz in (-1, 1):
        # chain from the hawse to the capstan and down its pipe
        a, b = v3(53.0, F(53) + 0.2, sz * 1.75), v3(49.7, F(49.7) + 0.24, sz * 0.95)
        n = 15
        for k in range(n):
            q = a + (b - a) * (k + 0.5) / n
            torus(g, q, normalize(np.cross(b - a, UP)) if k % 2 else UP, 0.13, 0.045, "black", "cloth", seg=6, sides=3)
        lathe(g, a + v3(0.3, -0.14, 0.05 * sz), [(0.5, -0.1), (0.46, 0.12), (0.3, 0.13), (0.24, 0.0), (0.0, -0.02)], DARK, "cloth", sides=10, colors=[DARK, DARK, "black", "black"])
        lathe(g, (49.0, F(49), sz * 1.0), [(0.72, 0.0), (0.68, 0.14), (0.4, 0.22), (0.34, 0.6), (0.5, 0.92), (0.52, 1.05), (0.0, 1.12)], DARK, "cloth", sides=12)
        bitts(g, (55.6, F(55.6), sz * 1.6), (1, 0, -sz * 0.42))
        bitts(g, (44.8, F(44.8), sz * 4.35), (1, 0, -sz * 0.16))
        bitts(g, (31.0, F(31), sz * 5.55), (1, 0, -sz * 0.05))
        vent(g, (47.0, F(47), sz * 2.4), 0.3, 0.85)
        carley(g, (34.6, F(34.6) + 0.42, sz * 4.6), 2.6, 1.5, 0.18)
        # breakwater: two plates in a V with brackets behind
        rows = []
        for k in range(6):
            t = k / 5
            x = 45.0 - 2.6 * t
            z = sz * (0.0 + 4.75 * t)
            hh = 1.15 - 0.5 * t * t
            rows.append((v3(x, F(x) + 0.05, z), v3(x + 0.3, F(x) + hh, z)))
        for (a0, a1), (b0, b1) in zip(rows, rows[1:]):
            oriented(g, [a0, b0, b1, a1], (1, 0.2, sz * 0.4), LIGHT)
            oriented(g, [a0, b0, b1, a1], (-1, -0.2, -sz * 0.4), DARK)
            m = (a0 + b0) / 2
            oriented(g, [m, m - v3(0.7, 0, 0), (a1 + b1) / 2], (0, 0, 1), DARK)
            oriented(g, [m, m - v3(0.7, 0, 0), (a1 + b1) / 2], (0, 0, -1), DARK)
        curve_tube(g, [r[1] for r in rows], 0.045, LIGHT, "cloth", sides=4, smooth=False)
    for x, z, w, d in ((51.8, 0.0, 1.3, 1.1), (42.6, 0.0, 1.6, 1.3)):                                          # hatches
        g.rbox((x, F(x) + 0.32, z), (w, 0.5, d), LIGHT, 0, "cloth", bevel=0.07, taper=(0.95, 0.95))
        g.rbox((x, F(x) + 0.6, z), (w + 0.1, 0.1, d + 0.1), DARK, 0, "cloth", bevel=0.03)
    # barbette and house under turret b
    slab(g, rounded(24.0, 32.4, 8.2, 6.4, 0.6, 2.4, 4), F(29) - 0.15, 9.45, LIGHT, top=DARK, lip=0.25, lip_h=0.13)
    lathe(g, (29.0, 9.55, 0), [(2.95, -0.1), (2.95, 0.34), (2.7, 0.35)], LIGHT, "cloth", sides=24)
    for x, z, nx, nz in along(rounded(24.0, 32.4, 8.2, 6.4, 0.6, 2.4, 4), 1.75, start=0.9):
        if nz * nz > 0.5:
            scuttle(g, (x, 8.55, z), (nx, 0, nz), 0.18)
    for sz in (-1, 1):
        steel_door(g, (25.4, F(25), sz * 4.02), (0.05, 0, sz))
        carley(g, (28.6, 8.35, sz * 3.92), 2.4, 1.25, 0.15, R=rot_x(math.pi / 2 * sz) @ np.eye(3))


def boat_deck(x):
    return 9.6


def _cruiser_middle(g, h, rng):
    """Deckhouse and boat deck between the bridge and the break, funnels, boats, light guns, ventilators, lockers."""
    house = rounded(-19.6, 24.6, 8.6, 8.8, 0.8, 0.6, 3)
    slab(g, house, 6.9, 9.45, SHIP)
    deck = rounded(-20.4, 25.0, 11.2, 11.2, 1.2, 0.6, 3)
    slab(g, deck, 9.45, 9.6, DARK, top=DARK, bottom=True)
    # planking on the boat deck, pillars under its overhang
    for x0 in np.arange(-19.5, 11.0, 5.0):
        for z0 in (-5.1, -2.55, 0.0, 2.55):
            quad(g, [(x0, 9.615, z0 + 2.55), (x0 + 5.0, 9.615, z0 + 2.55), (x0 + 5.0, 9.615, z0), (x0, 9.615, z0)], DECK, "cloth")
    for x in np.arange(-19.4, 24.5, 4.1):
        for sz in (-1, 1):
            rod(g, (x, forecastle(x), sz * 5.4), (x, 9.5, sz * 5.4), 0.08, LIGHT, "cloth", sides=5)
            beam(g, (x, 9.35, sz * 4.3), (x, 9.35, sz * 5.55), 0.1, 0.22, SHIP, "cloth", up=UP, bevel=0)
    for sz in (-1, 1):
        for x in np.arange(-18.2, 23.5, 2.6):
            if abs((x + 18.2) % 10.4 - 5.2) < 0.4:
                steel_door(g, (x, 6.95, sz * 4.36), (0, 0, sz))
            else:
                scuttle(g, (x, 8.45, sz * 4.36), (0, 0, sz), 0.2)
        for x in (-15.0, 3.6, 14.0):                                           # hose reels and lockers along the wall
            g.rbox((x, 7.35, sz * 4.62), (1.5, 0.8, 0.5), DARK, 0, "cloth", bevel=0.06)
        run = [(-20.1, 9.6, sz * 5.4), (2.0, 9.6, sz * 5.4)]
        rails(g, run, step=2.3)
        rails(g, [(12.2, 9.6, sz * 5.4), (24.6, 9.6, sz * 5.4)], step=2.3)
    rails(g, [(-20.2, 9.6, -5.2), (-20.2, 9.6, 5.2)], step=2.2)
    ship_ladder(g, (-23.8, quarterdeck(-23) + 0.05, 5.0), (BREAK, forecastle(BREAK), 5.0))
    ship_ladder(g, (-23.8, quarterdeck(-23) + 0.05, -5.0), (BREAK, forecastle(BREAK), -5.0))
    # funnels, with their casings
    for x, rx, rz, top, band in ((4.6, 2.35, 1.55, 20.6, "red_dark"), (-9.2, 2.35, 1.55, 19.7, None)):
        slab(g, rounded(x - 3.4, x + 3.3, 4.4, 4.4, 1.2, 1.2, 4), 9.6, 11.6, LIGHT, top=DARK, lip=0.08, lip_h=0.08)
        for sz in (-1, 1):
            for k in range(4):                                                  # louvres
                for j in range(4):
                    qbox(g, (x - 1.65 + k * 1.1, 10.4 + j * 0.24, sz * 2.21), (0.86, 0.1, 0.05), "black", "cloth", "zZyY")
        cx = funnel(g, x, 11.66, top, rx, rz, band=band)
        for sx in (-1, 1):                                                      # stays
            for sz in (-1, 1):
                rod(g, (cx(top - 1.6) + sx * rx * 0.62, top - 1.6, sz * rz * 0.8), (x + sx * 4.6, 9.7, sz * 5.1), 0.03, "steel_dark", "cloth", sides=3)
    # between the funnels: the light guns' director, ventilators, skylight
    slab(g, rounded(-3.9, -1.0, 2.6, 2.6, 0.5, 0.5), 9.6, 12.0, LIGHT, top=DARK, lip=0.35, lip_h=0.12)
    aa_tub(g, (-2.45, 12.6, 0), 1.45, 0.4)
    for sz in (-1, 1):
        ladder(g, -2.4, sz * 1.31, 9.6, 12.2, (0, 0, sz), 0.5, DARK, standoff=0.16)
        for x, r, hh in ((0.4, 0.42, 2.0), (-5.2, 0.42, 2.0), (-13.6, 0.36, 1.7)):
            cowl(g, (x, 9.6, sz * 2.9), r, hh, (1, 0, sz * 0.25))
        for x in (9.6, -0.4, -6.4):
            vent(g, (x, 9.6, sz * 1.0), 0.34, 1.1)
        deck_gun(g, (-1.0, 9.62, sz * 4.1), -sz * math.pi / 2 + sz * 0.45)
        deck_gun(g, (-16.6, 9.62, sz * 3.9), -sz * math.pi / 2 - sz * 0.5)
        for x in (1.9, -13.2):                                                 # ready-use lockers
            g.rbox((x, 10.05, sz * 4.9), (1.1, 0.85, 0.6), SHIP, 0, "cloth", bevel=0.06)
        # boats in their davits, swung in over the deck edge
        for x, L in ((7.0, 8.4), (-8.9, 8.4)):
            c = v3(x, 11.55, sz * 5.35)
            lifeboat(g, c, L, 2.3, 1.15)
            for sx in (-1, 1):
                q = v3(x + sx * L * 0.36, 0, 0)
                curve_tube(g, [q + v3(0, 9.6, sz * 5.15), q + v3(0, 12.3, sz * 5.0), q + v3(0, 13.5, sz * 5.15), q + v3(0, 13.7, sz * 5.7)], 0.13, LIGHT, "cloth", sides=6, r_end=0.09)
                for dz in (-0.06, 0.06):
                    rod(g, q + v3(dz, 13.6, sz * 5.55), q + v3(dz, 11.7, sz * 5.4), 0.025, "rope", "cloth", sides=3)
                g.rbox(q + v3(0, 9.95, sz * 5.35), (0.3, 0.7, 1.5), DARK, 0, "cloth", bevel=0.04, taper=(1, 0.8))
        carley(g, (-6.0, 8.35, sz * 4.5), 2.6, 1.4, 0.16, R=rot_x(math.pi / 2 * sz))
        carley(g, (11.0, 8.35, sz * 4.5), 2.6, 1.4, 0.16, R=rot_x(math.pi / 2 * sz))
        # torpedo tubes: three in a row on a turntable, abreast of the main mast on the quarterdeck
        z = sz * 4.75
        lathe(g, (-28.3, quarterdeck(-28) + 0.05, z), [(1.0, 0.0), (1.0, 0.25), (0.8, 0.45)], DARK, "cloth", sides=12)
        for k in (-1, 0, 1):
            y = quarterdeck(-28) + 0.85 + (0.0 if k else 0.12)
            lathe(g, (-28.3, y, z + k * 0.62), [(0.0, -3.4), (0.33, -3.36), (0.33, 2.9), (0.38, 2.95), (0.38, 3.15), (0.3, 3.15), (0.28, 2.7), (0.0, 2.6)], SHIP, "cloth", sides=9, axis=(1, 0, 0),
                  colors=[DARK, SHIP, SHIP, DARK, DARK, "black", "black"])
        g.rbox((-28.6, quarterdeck(-28) + 1.45, z), (1.0, 0.7, 1.1), LIGHT, 0, "cloth", bevel=0.1)


def _cruiser_bridge(g, h, rng):
    """The tower: armoured conning tower, three storeys with wings, the open bridge, the director with its range-finder."""
    W = "steel_ship_lt"
    levels = [(12.2, 23.4, 8.2, 1.7, 9.6, 12.2), (12.6, 22.4, 7.4, 1.6, 12.35, 14.8), (13.0, 21.6, 6.6, 1.6, 14.95, 17.5)]
    for i, (x0, x1, w, b, y0, y1) in enumerate(levels):
        o = bowed(x0, x1, w, b, 0.6, 9)
        slab(g, o, y0, y1, W, top=DARK, lip=0.35 if i < 2 else 0.5, lip_h=0.15)
        if i < 2:
            for x, z, nx, nz in along(o, 1.55, start=1.0):
                if nx > -0.5:
                    scuttle(g, (x, (y0 + y1) / 2 + 0.25, z), (nx, 0, nz), 0.19)
            rails(g, [(x, y1 + 0.15, z) for x, z in grow(bowed(x0, x1, w, b, 0.6, 9), 0.28)][2:-1], step=2.0, wires=2)
    # wheelhouse windows: a band of panes under a visor
    x0, x1, w, b, y0, y1 = levels[2]
    o = bowed(x0 + 3.4, x1, w, b, 0.05, 11)
    for (xa, za), (xb, zb) in zip(o[1:], o[2:] + o[:1]):
        a, c = v3(xa, 0, za), v3(xb, 0, zb)
        ln = float(np.linalg.norm(c - a))
        if ln < 0.3 or (xa < x0 + 3.6 and xb < x0 + 3.6):
            continue
        m = max(1, int(round(ln / 0.95)))
        d = (c - a) / ln
        n = normalize(np.cross(UP, d))
        if n[0] * ((xa + xb) / 2 - 17.0) + n[2] * (za + zb) / 2 < 0:
            n = -n
        for k in range(m):
            p, q = a + (c - a) * (k + 0.1) / m, a + (c - a) * (k + 0.9) / m
            oriented(g, [p + n * 0.03 + v3(0, 16.05, 0), q + n * 0.03 + v3(0, 16.05, 0), q + n * 0.03 + v3(0, 17.05, 0), p + n * 0.03 + v3(0, 17.05, 0)], n, "window", "metal")
        oriented(g, [a + v3(0, 17.2, 0), c + v3(0, 17.2, 0), c + n * 0.45 + v3(0, 17.02, 0), a + n * 0.45 + v3(0, 17.02, 0)], (0, 1, 0), W)
        oriented(g, [a + v3(0, 17.2, 0), c + v3(0, 17.2, 0), c + n * 0.45 + v3(0, 17.02, 0), a + n * 0.45 + v3(0, 17.02, 0)], (0, -1, 0), DARK)
    # open bridge on top: bulwark with a wind screen, compass, chart table
    o = grow(bowed(13.0, 21.6, 6.6, 1.6, 0.6, 9), 0.42)
    top = 17.65
    for a, c in zip(o, o[1:] + o[:1]):
        pa, pc = v3(a[0], top, a[1]), v3(c[0], top, c[1])
        if np.linalg.norm(pa - pc) < 1e-3 or (a[0] < 13.2 and c[0] < 13.2):
            continue
        n = normalize(np.cross(UP, pc - pa))
        n = n if n[0] * ((a[0] + c[0]) / 2 - 17.3) + n[2] * (a[1] + c[1]) / 2 > 0 else -n
        oriented(g, [pa, pc, pc + v3(0, 1.25, 0), pa + v3(0, 1.25, 0)], n, W)
        oriented(g, [pa - n * 0.06, pc - n * 0.06, pc - n * 0.06 + v3(0, 1.25, 0), pa - n * 0.06 + v3(0, 1.25, 0)], -n, W)
        oriented(g, [pa + v3(0, 1.25, 0), pc + v3(0, 1.25, 0), pc + n * 0.25 + v3(0, 1.45, 0), pa + n * 0.25 + v3(0, 1.45, 0)], n + v3(0, 0.6, 0), W)
        oriented(g, [pa + v3(0, 1.25, 0), pc + v3(0, 1.25, 0), pc + n * 0.25 + v3(0, 1.45, 0), pa + n * 0.25 + v3(0, 1.45, 0)], -n - v3(0, 0.6, 0), DARK)
    lathe(g, (21.0, top, 0), [(0.3, 0.0), (0.2, 0.2), (0.2, 1.0), (0.3, 1.1), (0.26, 1.4), (0.0, 1.5)], "bronze", "metal", sides=9)
    # bridge wings: platforms out to the ship's side with a bulwark and a signal lamp
    for sz in (-1, 1):
        o = [(15.6, sz * 3.2), (19.4, sz * 3.2), (19.2, sz * 6.1), (18.4, sz * 6.7), (16.4, sz * 6.7), (15.7, sz * 6.1)]
        slab(g, o, 14.8, 14.96, DARK, top=DARK, bottom=True)
        for a, c in zip(o[1:], o[2:] + o[:1]):
            pa, pc = v3(a[0], 14.96, a[1]), v3(c[0], 14.96, c[1])
            n = normalize(np.cross(UP, pc - pa))
            n = n if n[2] * sz + (0.3 if (a[0] + c[0]) / 2 > 17.4 else -0.3) * n[0] > 0 else -n
            oriented(g, [pa, pc, pc + v3(0, 1.15, 0), pa + v3(0, 1.15, 0)], n, W)
            oriented(g, [pa - n * 0.05, pc - n * 0.05, pc - n * 0.05 + v3(0, 1.15, 0), pa - n * 0.05 + v3(0, 1.15, 0)], -n, DARK)
        for x in (16.4, 18.6):
            beam(g, (x, 14.8, sz * 6.3), (x, 12.6, sz * 3.75), 0.14, 0.14, SHIP, "cloth", bevel=0)
        lamp_mount(g, (17.4, 14.98, sz * 5.5), -sz * math.pi / 2 + sz * 0.3, 0.5)
        aa_tub(g, (22.6, 12.9, sz * 4.5), 1.3, -sz * 0.7)
        beam(g, (22.6, 12.4, sz * 4.4), (22.0, 10.6, sz * 3.8), 0.3, 0.3, SHIP, "cloth", bevel=0)
        # flag lockers and signal halyard cleats behind the bridge
        g.rbox((13.6, 13.25, sz * 4.0), (2.2, 1.3, 0.6), W, 0, "cloth", bevel=0.04)
        for k in range(5):
            for j in range(2):
                qbox(g, (12.75 + k * 0.42, 12.95 + j * 0.5, sz * 4.31), (0.34, 0.4, 0.02), ("red_dark", "cream", "navy", "yellow", "black")[(k * 2 + j) % 5], "cloth", "zZ")
        ship_ladder(g, (10.4, 9.62, sz * 3.4), (12.9, 12.35, sz * 3.4), 0.7)
    # conning tower in front, with slits
    lathe(g, (24.1, 9.6, 0), [(1.9, 0.0), (1.9, 2.6), (1.75, 2.85), (0.0, 2.95)], W, "cloth", sides=16)
    for k in range(-2, 3):
        a = k * 0.55
        d = v3(math.cos(a), 0, math.sin(a))
        R = np.column_stack([np.cross(UP, d), v3(0, 1, 0), d])
        qbox(g, v3(24.1, 11.75, 0) + d * 1.905, (0.62, 0.16, 0.03), "black", "cloth", "Z", rot=R)
    # director tower: round trunk, turning hood with the arms of the range-finder
    lathe(g, (15.6, top, 0), [(1.5, 0.0), (1.35, 0.4), (1.3, 2.2), (1.75, 2.45), (1.75, 2.6)], W, "cloth", sides=16)
    rings = []
    for x, w, y0, y1 in ((-1.7, 2.5, 0.05, 1.7), (-1.2, 3.1, 0.0, 2.05), (0.9, 3.0, 0.0, 2.1), (1.75, 2.3, 0.1, 1.5)):
        rings.append([v3(15.6 + x, 20.3 + p[1], p[0]) for p in fillet_poly([(-w / 2, y0), (w / 2, y0), (w / 2 * 0.9, y1), (-w / 2 * 0.9, y1)], 0.25, 2)])
    loft(g, rings, W, "cloth", smooth=True, crease=32, cap0=True, cap1=True)
    lathe(g, (15.7, 21.3, 0), [(0.0, -4.0), (0.36, -3.95), (0.42, -3.7), (0.42, -3.2), (0.3, -3.1), (0.3, 3.1), (0.42, 3.2), (0.42, 3.7), (0.36, 3.95), (0.0, 4.0)], SHIP, "cloth", sides=10, axis=(0, 0, 1))
    for sz in (-1, 1):
        qbox(g, (16.13, 21.3, sz * 3.45), (0.04, 0.3, 0.36), "window", "metal", "X")
        qbox(g, (17.42, 21.35, sz * 0.55), (0.05, 0.3, 0.6), "black", "cloth", "X", rot=euler_deg(0, 0, 12))
    ladder(g, 14.25, 0, 17.7, 20.2, (-1, 0, 0), 0.45, DARK, standoff=0.14)


def _cruiser_aft(g, h, rng):
    """After superstructure with the second range-finder, light guns, capstan, skylights, ensign staff."""
    Q = quarterdeck
    slab(g, rounded(-33.6, BREAK - 0.05, 6.2, 6.6, 1.3, 0.2, 4), Q(-28) - 0.1, 6.95, SHIP, top=DARK, lip=0.2, lip_h=0.12)
    o = rounded(-31.6, -20.6, 4.8, 5.0, 1.0, 0.6, 4)
    slab(g, o, 7.0, 9.45, LIGHT, top=DARK, lip=0.3, lip_h=0.14)
    for x, z, nx, nz in along(o, 1.8, start=1.1):
        if nx < 0.5:
            scuttle(g, (x, 8.5, z), (nx, 0, nz), 0.18)
    for sz in (-1, 1):
        steel_door(g, (-30.6, Q(-30), sz * 3.12), (0, 0, sz))
        steel_door(g, (-23.4, 7.05, sz * 2.52), (0, 0, sz))
        for x in (-28.4, -26.2, -24.0):
            scuttle(g, (x, 6.15, sz * 3.18), (0, 0, sz), 0.2)
        rails(g, [(-33.2, 7.05, sz * 1.9), (-32.2, 7.05, sz * 3.1), (-21.2, 7.05, sz * 3.25)], step=2.0)
        aa_tub(g, (-30.4, 10.0, sz * 3.1), 1.35, -sz * 2.2)
        beam(g, (-30.4, 9.55, sz * 2.9), (-30.0, 7.9, sz * 2.4), 0.26, 0.26, SHIP, "cloth", bevel=0)
        lamp_mount(g, (-22.6, 9.6, sz * 1.9), -sz * 1.9, 0.6)
        bitts(g, (-50.5, Q(-50.5), sz * 4.55), (1, 0, sz * 0.12))
        bitts(g, (-36.5, Q(-36.5), sz * 5.7), (1, 0, sz * 0.05))
        vent(g, (-35.6, Q(-35.6), sz * 2.6), 0.36, 1.1)
        vent(g, (-52.5, Q(-52), sz * 2.4), 0.3, 0.9)
        carley(g, (-34.9, Q(-35) + 0.5, sz * 4.5), 2.3, 1.4, 0.17)
    # after control: a small tower with a range-finder
    lathe(g, (-28.4, 9.6, 0), [(1.35, 0.0), (1.25, 0.3), (1.2, 1.7), (1.5, 1.9), (1.5, 2.0)], LIGHT, "cloth", sides=14)
    g.rbox((-28.4, 12.5, 0), (2.5, 1.15, 2.2), LIGHT, 0, "cloth", bevel=0.25, taper=(0.9, 0.92))
    lathe(g, (-28.4, 12.55, 0), [(0.0, -2.9), (0.34, -2.85), (0.34, -2.35), (0.24, -2.25), (0.24, 2.25), (0.34, 2.35), (0.34, 2.85), (0.0, 2.9)], SHIP, "cloth", sides=9, axis=(0, 0, 1))
    # quarterdeck: skylight, hatch, capstan, warping chocks, ensign staff
    for x, w, d in ((-38.0, 2.2, 1.5), (-52.8, 1.5, 1.3)):
        g.rbox((x, Q(x) + 0.35, 0), (w, 0.5, d), LIGHT, 0, "cloth", bevel=0.06)
        for sz in (-1, 1):
            oriented(g, [(x - w * 0.46, Q(x) + 0.62, sz * d * 0.46), (x + w * 0.46, Q(x) + 0.62, sz * d * 0.46), (x + w * 0.46, Q(x) + 1.0, 0), (x - w * 0.46, Q(x) + 1.0, 0)], (0, 1, sz), "window", "metal")
        for sx in (-1, 1):
            oriented(g, [(x + sx * w * 0.46, Q(x) + 0.6, -d * 0.46), (x + sx * w * 0.46, Q(x) + 0.6, d * 0.46), (x + sx * w * 0.46, Q(x) + 1.0, 0)], (sx, 0, 0), LIGHT)
    lathe(g, (-55.6, Q(-55.6), 0), [(0.7, 0.0), (0.66, 0.14), (0.4, 0.22), (0.34, 0.6), (0.5, 0.92), (0.52, 1.05), (0.0, 1.12)], DARK, "cloth", sides=12)
    a, b = v3(-60.7, Q(-60.7), 0), v3(-62.9, Q(-60.7) + 6.2, 0)
    rod(g, a, b, 0.09, "wood_deck", "cloth", sides=7, r1=0.055)
    lathe(g, b, [(0.055, 0), (0.13, 0.05), (0.13, 0.15), (0.0, 0.26)], "gold_dark", "metal", sides=7)
    for sz in (-1, 1):
        rod(g, (-59.4, Q(-60), sz * 0.8), a + (b - a) * 0.4, 0.04, LIGHT, "cloth", sides=4)


def _cruiser_masts(g, h, rng):
    """Tripod foremast with its spotting top and yards, tripod main mast with the boat derrick, aerials and signal lines."""
    S = "steel_ship_dk"
    # foremast
    x = 10.9
    rod(g, (x, 9.6, 0), (x - 0.1, 25.0, 0), 0.36, SHIP, "cloth", sides=9, r1=0.26)
    for sz in (-1, 1):
        rod(g, (8.6, 9.6, sz * 2.3), (x - 0.35, 21.2, sz * 0.32), 0.24, SHIP, "cloth", sides=8, r1=0.18)
    for y, r in ((15.5, 0.0), (19.0, 0.0)):
        t = (y - 9.6) / 11.6
        for sz in (-1, 1):
            rod(g, (x, y, 0), (8.6 + (x - 0.35 - 8.6) * t, y, sz * (2.3 - 1.98 * t)), 0.1, SHIP, "cloth", sides=5)
    lathe(g, (x + 0.1, 21.6, 0), [(0.45, -0.9), (1.75, 0.0), (1.75, 1.15), (1.68, 1.18), (1.66, 0.12), (0.0, 0.1)], LIGHT, "cloth", sides=16, colors=[SHIP, LIGHT, DARK, LIGHT, DARK])
    for k in range(5):
        a = 2 * math.pi * k / 5
        rod(g, (x + 0.1 + math.cos(a) * 1.6, 22.7, math.sin(a) * 1.6), (x + 0.1 + math.cos(a) * 1.6, 23.9, math.sin(a) * 1.6), 0.05, LIGHT, "cloth", sides=4)
    lathe(g, (x + 0.1, 23.9, 0), [(1.95, 0.0), (1.95, 0.1), (0.5, 0.42), (0.0, 0.42)], DARK, "cloth", sides=16)
    rod(g, (x - 0.5, 23.6, 0), (x - 0.8, 32.0, 0), 0.17, SHIP, "cloth", sides=7, r1=0.07)
    lathe(g, (x - 0.8, 32.0, 0), [(0.07, 0.0), (0.16, 0.05), (0.16, 0.12), (0.0, 0.2)], DARK, "cloth", sides=7)
    for y, w in ((26.3, 5.0), (29.2, 3.3)):
        xx = x - 0.62 - (y - 25) * 0.035
        lathe(g, (xx, y, 0), [(0.03, -w), (0.11, -w * 0.3), (0.11, w * 0.3), (0.03, w)], SHIP, "cloth", sides=6, axis=(0, 0, 1))
        for sz in (-1, 1):
            rod(g, (xx, y + 1.3, 0), (xx, y, sz * w * 0.8), 0.025, "steel_dark", "cloth", sides=3)
    lathe(g, (x - 0.55, 25.2, 0), [(0.55, 0.0), (0.55, 0.12), (0.2, 0.2), (0.0, 0.2)], DARK, "cloth", sides=9)
    torus(g, (x + 1.0, 26.0, 0), (0, 0, 1), 0.62, 0.05, "bronze", "metal", seg=14, sides=4)                       # direction finder
    rod(g, (x + 1.0, 24.3, 0), (x + 1.0, 25.4, 0), 0.07, SHIP, "cloth")
    ladder(g, x - 0.33, 0, 10.0, 21.0, (-1, 0, 0), 0.4, DARK, standoff=0.12, rung=0.42)
    # signal lines from the lower yard to the flag deck, a hoist of signal flags on one of them
    for sz in (-1, 1):
        for k, z in enumerate((4.5, 3.6, 2.7)):
            a, b = v3(x - 0.68, 26.25, sz * z), v3(13.0, 12.6, sz * (4.15 - 0.3 * k))
            rod(g, a, b, 0.02, "rope", "cloth", sides=3)
            if k == 0:
                for j, col in enumerate(("red", "cream", "navy", "yellow")):
                    t = 0.1 + j * 0.085
                    p = a + (b - a) * t
                    q = a + (b - a) * (t + 0.062)
                    d = v3(-1.15, -0.12, 0.18 * math.sin(j * 2.1))
                    m0, m1 = p + d * 0.5 + v3(0, 0, 0.14), q + d * 0.5 + v3(0, 0, 0.14)
                    for s in (1, -1):
                        oriented(g, [p, q, m1, m0], (0, 0, s), col)
                        oriented(g, [m0, m1, q + d, p + d], (0, 0, s), col)
    # main mast
    x = -20.2
    rod(g, (x, 9.5, 0), (x - 0.3, 22.5, 0), 0.3, SHIP, "cloth", sides=8, r1=0.2)
    rod(g, (x - 0.6, 21.4, 0), (x - 0.9, 28.6, 0), 0.13, SHIP, "cloth", sides=6, r1=0.06)
    for sz in (-1, 1):
        rod(g, (x - 2.6, 9.55, sz * 1.9), (x - 0.35, 18.6, sz * 0.25), 0.2, SHIP, "cloth", sides=7, r1=0.15)
    lathe(g, (x - 0.35, 18.7, 0), [(0.3, -0.5), (1.35, 0.0), (1.35, 0.1), (0.0, 0.12)], DARK, "cloth", sides=12)
    rails(g, [(x - 0.35 + 1.25 * math.cos(2 * math.pi * k / 10), 18.8, 1.25 * math.sin(2 * math.pi * k / 10)) for k in range(10)], h=1.0, step=1.6, closed=True)
    lamp_mount(g, (x + 0.35, 18.82, 0), 0.0, 0.42)
    lathe(g, (x - 0.55, 24.0, 0), [(0.03, -3.6), (0.1, -1.0), (0.1, 1.0), (0.03, 3.6)], SHIP, "cloth", sides=6, axis=(0, 0, 1))
    a, b = v3(x + 0.5, 10.6, 0), v3(-10.6 + 0.0, 15.6, 3.2)                                                                       # boat derrick, topped up over the port boats
    rod(g, a, b, 0.17, LIGHT, "cloth", sides=7, r1=0.1, caps=True)
    for q in (0.6, 1.0):
        rod(g, v3(x - 0.2, 21.0, 0), a + (b - a) * q, 0.03, "steel_dark", "cloth", sides=3)
    rod(g, b, b - v3(0, 2.4, 0), 0.03, "steel_dark", "cloth", sides=3)
    lathe(g, b - v3(0, 2.6, 0), [(0.0, -0.2), (0.14, -0.1), (0.14, 0.12), (0.0, 0.22)], "black", "cloth", sides=6)
    # aerials between the masts, with their insulators, and stays
    top_f, top_m = v3(10.0, 31.0, 0), v3(-21.1, 28.0, 0)
    for z in (-1.4, 0.0, 1.4):
        rod(g, v3(top_f[0], 29.2, z * 1.6), v3(top_m[0] + 0.3, 24.0, z * 1.8) if z else top_m, 0.022, "steel_dark", "cloth", sides=3)
    rod(g, top_f, (60.8, forecastle(60) + 1.0, 0), 0.026, "steel_dark", "cloth", sides=3)
    rod(g, top_m, (-60.2, quarterdeck(-60) + 1.0, 0), 0.026, "steel_dark", "cloth", sides=3)
    for sz in (-1, 1):
        for xx in (6.8, 9.0):
            rod(g, (10.6, 25.2, 0), (xx, 9.7, sz * 5.2), 0.028, "steel_dark", "cloth", sides=3)
        rod(g, (-20.6, 21.8, 0), (-18.4, 9.7, sz * 5.2), 0.028, "steel_dark", "cloth", sides=3)


# ---------------------------------------------------------------------------
# the landing barge
# ---------------------------------------------------------------------------

def tyre(g, c, axis, r=0.42, t=0.15, rope=None):
    """An old motor tyre as a fender, hanging on a rope from the point `rope`."""
    c, a = v3(c), normalize(v3(axis))
    lathe(g, c, [(r * 0.56, -t * 0.62), (r * 0.8, -t), (r * 0.97, -t * 0.72), (r, 0.0), (r * 0.97, t * 0.72), (r * 0.8, t), (r * 0.56, t * 0.62), (r * 0.52, 0.0), (r * 0.56, -t * 0.62)],
          "black", "cloth", sides=11, axis=a, crease=50)
    if rope is not None:
        q = v3(rope)
        for d in (-0.05, 0.05):
            u = normalize(np.cross(a, UP)) * d
            rod(g, q + u, c + v3(0, r * 0.75, 0) + u * 2, 0.022, "rope", "cloth", sides=4)


def plate(g, pts, t, col, mat="cloth", bolts=0.0, bolt_col="steel_ship_dk"):
    """A steel plate with a bevelled rim: pts: its outer face, seen from outside; t: thickness (inwards)."""
    pts = [v3(p) for p in pts]
    n = normalize(np.cross(pts[1] - pts[0], pts[2] - pts[0]))
    c = sum(pts) / len(pts)
    b = min(t * 0.4, 0.03)
    ring = lambda k, d: [p + normalize(c - p) * k + n * d for p in pts]
    loft(g, [ring(0.0, -t), ring(0.0, -b), ring(b * 1.2, 0.0)], col, mat, smooth=False)
    a, z = ring(b * 1.2, 0.0), ring(0.0, -t)
    for i in range(1, len(pts) - 1):
        oriented(g, [a[0], a[i], a[i + 1]], n, col, mat)
        oriented(g, [z[0], z[i], z[i + 1]], -n, col, mat)
    if bolts:
        for i in range(len(pts)):
            p, q = pts[i], pts[(i + 1) % len(pts)]
            ln = float(np.linalg.norm(q - p))
            m = max(1, int(round(ln / bolts)))
            e = normalize(np.cross(n, q - p))
            e = e if e @ (c - p) > 0 else -e
            rivets(g, [p + (q - p) * (k + 0.5) / m + e * 0.09 for k in range(m)], n, bolt_col, 0.026, mat)


@tessellation(0.05, 20)
def landing_barge():
    """The regime's landing barge: a steel lighter with a raked bow under its ramp, a planked well for a dozen men behind
    bulwarks hung with armour, an armoured wheelhouse aft, the engine under its casing, tyres along the sides."""
    g = Geo()
    rng = random.Random(1202)
    S, L, D = SHIP, LIGHT, DARK
    # --- hull: a box with rounded bilges, the bottom rising to the bow; round corners aft
    xs = (-7.5, -7.42, -7.2, -6.6, -4.5, -1.5, 1.5, 3.8, 5.2, 6.4, 7.5)

    def section(x):
        w = 2.4 if x > -6.6 else 2.4 - 0.75 * (1 - math.sqrt(max(1 - ((-6.6 - x) / 0.9) ** 2, 0.0)))
        w -= 0.12 * max((x - 5.0) / 2.5, 0.0) ** 2
        yb = -0.9 + 1.42 * max((x - 3.8) / 3.7, 0.0) ** 1.5 + 0.5 * max((-6.6 - x) / 0.9, 0.0) ** 2
        return w, yb
    lines = []
    for x in xs:
        w, yb = section(x)
        line = [v3(x, 0.9, w), v3(x, max(0.22, yb + 0.3), w - 0.03), v3(x, max(-0.12, yb + 0.24), w - 0.045), v3(x, yb + 0.2, w - 0.07), v3(x, yb + 0.05, w - 0.2), v3(x, yb, w - 0.42), v3(x, yb, 0)]
        lines.append(line)
    cols = [S, "steel_weed", "steel_boot", "steel_boot", "steel_boot", "steel_boot"]
    for s in (1, -1):
        for a, b in zip(lines, lines[1:]):
            for j in range(6):
                q = [a[j], b[j], b[j + 1], a[j + 1]]
                q = [v3(p[0], p[1], p[2] * s) for p in q]
                m = sum(q) / 4
                nn = [normalize(v3(0, -0.02 if j < 3 else -0.75, s * (1 if j < 3 else 0.6))) if j < 5 else v3(0, -1, 0)] * 4
                oriented(g, q, v3(0, -0.3 if j > 3 else 0, s) if j < 5 else (0, -1, 0), cols[j])
        for pts, n in ((lines[0], (-1, 0, 0)), (lines[-1], (1, 0, 0))):
            c = v3(pts[0][0], 0.9, 0)
            for a, b in zip(pts, pts[1:]):
                oriented(g, [c, v3(a[0], a[1], a[2] * s), v3(b[0], b[1], b[2] * s)], n, S)
    # rubbing strakes, seams, bitts, screw and rudder
    for s in (1, -1):
        edge = [v3(x, 0.74, s * (section(x)[0] + 0.03)) for x in xs[2:]]
        sweep_box(g, edge, 0.13, 0.24, "wood_tar", s)
        for x in (-5.0, -2.5, 0.0, 2.5, 5.0):
            qbox(g, (x, 0.42, s * 2.39), (0.05, 0.4, 0.05), D, "cloth", "zZxX")
        for x in (-6.75, 6.75):
            bitts(g, (x, 0.9, s * 1.78 if x < 0 else s * 2.02), (1, 0, 0), 0.42)
    lathe(g, (-7.3, -0.5, 0), [(0.14, 0.4), (0.12, 0.0), (0.0, -0.18)], "bronze", "metal", sides=8, axis=(1, 0, 0))
    for k in range(3):
        a = 2 * math.pi * k / 3
        oriented(g, [(-7.3, -0.5, 0), (-7.36, -0.5 + 0.36 * math.cos(a - 0.4), 0.36 * math.sin(a - 0.4)), (-7.22, -0.5 + 0.36 * math.cos(a + 0.4), 0.36 * math.sin(a + 0.4))], (1, 0, 0), "bronze", "metal")
        oriented(g, [(-7.3, -0.5, 0), (-7.36, -0.5 + 0.36 * math.cos(a - 0.4), 0.36 * math.sin(a - 0.4)), (-7.22, -0.5 + 0.36 * math.cos(a + 0.4), 0.36 * math.sin(a + 0.4))], (-1, 0, 0), "bronze", "metal")
    g.rbox((-7.72, -0.2, 0), (0.5, 1.2, 0.07), "steel_boot", 0, "cloth", bevel=0.025)
    # --- deck: steel aft, planks in the well, foot battens
    for x0, x1 in ((-7.4, -5.7), (-5.7, -2.1), (6.98, 7.5)):
        w = 2.3 if x0 > -7 else 1.95
        qbox(g, ((x0 + x1) / 2, 0.88, 0), (x1 - x0, 0.05, w * 2), D, "cloth", "Y")
    for s in (1, -1):                                                           # waterways between the planks and the ship's side
        for a, b in zip(lines, lines[1:]):
            q = [a[0], b[0], v3(b[0][0], 0.9, 0.0 if b[0][0] <= -7.4 else 2.1), v3(a[0][0], 0.9, 0.0 if a[0][0] <= -7.4 else 2.1)]
            oriented(g, [v3(p[0], 0.895, p[2] * s) for p in q], UP, D)
    n = 14
    for k in range(n):                                                          # planks run fore and aft
        z = -2.16 + 4.32 * (k + 0.5) / n
        x0, x1 = -2.1, 6.98
        a = len(g.mats["cloth"]["pos"])
        plank(g, (x0, 0.875 + rng.uniform(-0.006, 0.006), z), (x1, 0.875 + rng.uniform(-0.006, 0.006), z), 4.32 / n - 0.02, 0.05, "wood_deck", up=UP)
        worn(g, "cloth", a, rng.uniform(0.62, 1.0), rng.uniform(0.0, 0.12))
    qbox(g, (2.44, 0.862, 0), (9.1, 0.02, 4.4), "black", "cloth", "Y")
    for x in np.arange(-1.2, 6.9, 1.05):
        g.rbox((x, 0.91, 0), (0.09, 0.045, 3.5), "wood_tar", 0, "cloth", bevel=0.015)
    # --- bulwarks with their stays and cap rails, armour hung outside
    for s in (1, -1):
        z = 2.26
        for x0, x1 in ((-2.1, 7.2),):
            bbox(g, ((x0 + x1) / 2, 1.35, s * z), (x1 - x0, 0.92, 0.06), S, "cloth", 0.01, "xXYzZ")
            g.rbox(((x0 + x1) / 2, 1.83, s * z), (x1 - x0 + 0.06, 0.07, 0.16), D, 0, "cloth", bevel=0.025)
        for x in np.arange(-1.7, 7.1, 1.24):
            oriented(g, [(x, 0.9, s * (z - 0.03)), (x, 0.9, s * (z - 0.36)), (x, 1.75, s * (z - 0.03))], (1, 0, 0), D)
            oriented(g, [(x, 0.9, s * (z - 0.03)), (x, 0.9, s * (z - 0.36)), (x, 1.75, s * (z - 0.03))], (-1, 0, 0), D)
        for k, x in enumerate((-1.05, 1.15, 3.35, 5.55)):
            lean = 0.05
            y0, y1 = 1.02 + rng.uniform(-0.02, 0.02), 2.2 + rng.uniform(-0.03, 0.03)
            zz = s * (z + 0.07)
            w = 1.02
            pts = [(x - w, y0, zz), (x + w, y0, zz), (x + w, y1 - 0.12, zz + s * lean), (x + w - 0.14, y1, zz + s * lean), (x - w + 0.14, y1, zz + s * lean), (x - w, y1 - 0.12, zz + s * lean)]
            if s < 0:
                pts = [pts[1], pts[0], pts[5], pts[4], pts[3], pts[2]]
            plate(g, pts, 0.045, (D, L, S, D)[(k + (s > 0)) % 4], bolts=0.34, bolt_col="steel_dark")
            qbox(g, (x, 2.03, zz + s * (lean + 0.004)), (0.62, 0.07, 0.02), "black", "cloth", "zZ")                 # firing slit
            for sx in (-0.7, 0.7):
                qbox(g, (x + sx, 1.86, s * (z - 0.0)), (0.09, 0.12, 0.24), "steel_dark", "cloth")
        if True:                                                                 # emblem and number on the bow plates
            fr = ((5.55, 1.5, s * (z + 0.1)), (s, 0, 0), (0, 0, s))
            with frame(g, fr[0], fr[1], fr[2]):
                g.push(np.diag([1.0, 1.0, 0.3]), (0, 0, 0))
                P.emblem(g, (0, 0, 0), 0.4, (0, 0, 1), False)
                g.pop()
            with frame(g, (1.15, 1.42, s * (z + 0.105)), (s, 0, 0), (0, 0, s)):
                lettering(g, "L 6", 0, 0, 0, 1.3, 0.42, "steel_white", "cloth", depth=0.004)
        for x in (-6.0, -3.1, -0.1, 2.3, 4.6):                                     # tyres
            tyre(g, (x, 0.34, s * 2.62), (0, 0, 1), 0.4, 0.14, (x, 0.95, s * 2.42))
    # stern: low rail
    pts = [v3(-2.2, 0.9, 2.2), v3(-6.4, 0.9, 2.2), v3(-7.15, 0.9, 1.75), v3(-7.3, 0.9, 0.0), v3(-7.15, 0.9, -1.75), v3(-6.4, 0.9, -2.2), v3(-2.2, 0.9, -2.2)]
    rails(g, pts, h=0.85, step=1.15, col=L, wires=1, r=0.024)
    # --- wheelhouse: armoured box with slits, a lamp, a mast, life-belts
    x0, x1, hw = -5.5, -3.3, 1.2
    slab(g, [tuple(p) for p in fillet_poly([(x0, -hw), (x1 - 0.35, -hw), (x1, -hw * 0.72), (x1, hw * 0.72), (x1 - 0.35, hw), (x0, hw)], 0.08, 1)], 0.88, 2.9, S, top=D, lip=0.1, lip_h=0.08, crease=25)
    plate(g, [(x1 + 0.06, 1.95, hw * 0.7), (x1 + 0.06, 1.95, -hw * 0.7), (x1 + 0.03, 2.78, -hw * 0.7), (x1 + 0.03, 2.78, hw * 0.7)], 0.05, D, bolts=0.3, bolt_col="steel_dark")
    for z in (-0.42, 0.42):
        qbox(g, (x1 + 0.055, 2.46, z), (0.03, 0.1, 0.56), "black", "cloth", "X")
    for s in (1, -1):
        qbox(g, (x0 + 1.0, 2.4, s * (hw + 0.012)), (0.8, 0.42, 0.03), D, "cloth", "zZxXyY")
        qbox(g, (x0 + 1.0, 2.42, s * (hw + 0.03)), (0.62, 0.1, 0.01), "black", "cloth", "zZ")
        c = v3(x0 + 1.0, 1.55, s * (hw + 0.07))
        for k in range(8):                                                       # life-belt, white and red
            a0, a1 = 2 * math.pi * k / 8, 2 * math.pi * (k + 1) / 8
            pp = [c + v3(math.cos(a0 + (a1 - a0) * t / 2) * 0.27, math.sin(a0 + (a1 - a0) * t / 2) * 0.27, 0) for t in range(3)]
            curve_tube(g, pp, 0.065, "red" if k % 2 else "white", "cloth", sides=6, caps=False)
    steel_door(g, (x0 - 0.0, 0.72, 0.35), (-1, 0, 0), h=1.6, w=0.66)
    rod(g, (x0 + 0.5, 2.95, 0), (x0 + 0.35, 5.6, 0), 0.05, L, "cloth", sides=6, r1=0.03)
    rod(g, (x0 + 0.42, 4.5, -0.7), (x0 + 0.42, 4.5, 0.7), 0.025, L, "cloth", sides=5)
    for z in (-0.62, 0.62):
        rod(g, (x0 + 0.42, 4.5, z), (x0 + 0.5, 2.95, z * 1.6), 0.01, "steel_dark", "cloth", sides=3)
    lathe(g, (x0 + 0.4, 5.0, 0), [(0.0, -0.02), (0.07, 0.0), (0.07, 0.12), (0.0, 0.15)], "cream", "metal", sides=7)
    lamp_mount(g, (x1 - 0.45, 2.98, 0.55), 0.0, 0.2)
    lathe(g, (x1 - 0.4, 2.98, -0.6), [(0.05, 0.0), (0.05, 0.2), (0.11, 0.24), (0.13, 0.44), (0.0, 0.46)], "bronze", "metal", sides=7)
    # --- engine casing, exhaust, ventilators, rope, boat hook, cans
    g.rbox((-6.5, 1.28, 0), (1.35, 0.8, 1.75), L, 0, "cloth", bevel=0.08, taper=(0.94, 0.92))
    for s in (1, -1):
        for k in range(5):
            qbox(g, (-6.9 + k * 0.2, 1.36, s * 0.845), (0.11, 0.34, 0.02), "black", "cloth", "zZ")
        cowl(g, (-6.0, 1.62, s * 0.55), 0.17, 0.75, (1, 0, s * 0.3), L)
    curve_tube(g, [(-6.9, 1.6, 0), (-6.9, 2.9, 0), (-7.0, 3.15, 0), (-7.25, 3.3, 0)], 0.09, "rust_dark", "cloth", sides=8, caps=False)
    torus(g, (-6.75, 0.97, 1.45), UP, 0.22, 0.05, "rope", "cloth", seg=12, sides=5)
    torus(g, (-6.75, 1.05, 1.45), UP, 0.19, 0.05, "rope", "cloth", seg=12, sides=5)
    for x, z in ((-2.75, 1.75), (-2.5, 1.8), (-2.7, -1.78)):
        g.rbox((x, 1.12, z), (0.18, 0.44, 0.34), "army" if "army" in PALETTE else "olive", 0, "metal", bevel=0.03)
    # --- posts at the bow with the sheaves for the ramp
    for s in (1, -1):
        g.rbox((7.12, 1.75, s * 2.13), (0.2, 1.75, 0.2), D, 0, "cloth", bevel=0.03)
        disc_wheel(g, (7.12, 2.7, s * 2.13), (0, 0, 1), 0.17, 0.1, "iron", sides=10)
        curve_tube(g, [(7.12, 2.86, s * 2.13), (4.9, 1.95, s * 2.12)], 0.016, "steel_dark", "cloth", sides=4)
        g.rbox((4.7, 1.93, s * 2.1), (0.34, 0.2, 0.2), D, 0, "cloth", bevel=0.03)
        with polygonal():
            handwheel(g, (4.7, 2.0, s * 1.95), (0, 0, s), 0.17, "iron", 3)
    lathe(g, (7.32, 0.86, 0), [(0.055, -1.9), (0.055, 1.9)], "steel_dark", "cloth", sides=8, axis=(0, 0, 1))
    # rust from the bolts of the armour and the scuppers
    for s in (1, -1):
        for _ in range(13):
            x, y = rng.uniform(-6.3, 4.6), rng.uniform(0.5, 0.66)
            soft_streak(g, (x, y, s * 2.4), (s, 0, 0), (0, 0, s), rng.uniform(0.12, 0.3), rng.uniform(0.2, y - 0.24), S, rng.uniform(0.6, 1.0))
        for i, x in enumerate((-1.05, 1.15, 3.35, 5.55)):
            for k in range(2 if i < 3 else 0):
                soft_streak(g, (x + rng.uniform(0.3, 0.8) * (1 if k else -1), 1.9, s * 2.375), (s, 0, 0), (0, 0, s), 0.1, rng.uniform(0.4, 0.7), (D, L, S, D)[(i + (s > 0)) % 4], rng.uniform(0.6, 0.9), lift=0.012)

    # --- the ramp, upright; its hinge at the deck
    hinge = v3(7.32, 0.9, 0)
    r = local_geo(hinge)
    H, W = 2.15, 1.98
    r.push(None, hinge)
    bbox(r, (0.0, H / 2 + 0.03, 0), (0.07, H, W * 2), S, "cloth", 0.02, "xXyYzZ")
    for z in np.linspace(-W + 0.12, W - 0.12, 5):                                 # stiffeners outside
        r.rbox((0.085, H / 2 + 0.03, z), (0.1, H - 0.1, 0.09), D, 0, "cloth", bevel=0.02)
    for y in (0.12, H - 0.06):
        r.rbox((0.09, y, 0), (0.11, 0.1, W * 2 - 0.05), D, 0, "cloth", bevel=0.02)
    for k in range(7):                                                              # treads inside
        r.rbox((-0.055, 0.25 + k * 0.28, 0), (0.05, 0.06, W * 2 - 0.35), "wood_tar", 0, "cloth", bevel=0.012)
    for s in (1, -1):
        r.rbox((-0.07, H / 2, s * (W - 0.06)), (0.12, H - 0.05, 0.08), D, 0, "cloth", bevel=0.02)
        torus(r, (-0.02, H - 0.05, s * (W - 0.02)), (0, 0, 1), 0.08, 0.022, "iron", "cloth", seg=8, sides=4)
        for z in (0.5, 1.4):
            lathe(r, (0, -0.02, s * z), [(0.085, -0.16), (0.085, 0.16)], "steel_dark", "cloth", sides=8, axis=(0, 0, 1))
    with frame(r, (0.05, 1.12, 0), (0, 0, -1), (1, 0, 0)):
        r.push(np.diag([1.0, 1.0, 0.45]), (0, 0, 0))
        P.emblem(r, (0, 0, 0.06), 0.72, (0, 0, 1), False)
        r.pop()
    r.pop()
    save("landing_barge", [("hull", g, (0, 0, 0), []), ("ramp", r, hinge, [])], shade=dict(voxel=0.09, reach=2.2, floor=0.45, strength=0.95, mottle=0.14))


def sweep_box(g, path, w, h, col, side, mat="cloth"):
    """A square rubbing strake with rounded edges along a line, standing out to `side` (+z or -z)."""
    prof = [(0.0, -h / 2), (w * 0.7, -h / 2), (w, -h / 4), (w, h / 4), (w * 0.7, h / 2), (0.0, h / 2)]
    rows = []
    for i, p in enumerate(path):
        a, b = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
        d = normalize(b - a)
        o = normalize(np.cross(UP, d))
        o = o if o[2] * side > 0 else -o
        rows.append([p + o * u + v3(0, v, 0) for u, v in prof])
    n = normalize(np.cross(rows[0][1] - rows[0][0], rows[1][0] - rows[0][0]))
    loft(g, rows, col, mat, smooth=True, close=False, crease=35, flip=bool(n[1] > 0))
    for r, d in ((rows[0], path[0] - path[1]), (rows[-1], path[-1] - path[-2])):
        for k in range(1, len(r) - 1):
            oriented(g, [r[0], r[k], r[k + 1]], d, col, mat)


def soft_streak(g, top, right, normal, w, L, base, a, target=RUST, lift=0.012, around=0.93, mat="cloth"):
    """A stain run down a flat wall from the point `top`, fading out below and to both sides."""
    top, right, normal = v3(top), normalize(v3(right)), normalize(v3(normal))
    down = normalize(np.cross(right, normal))
    down = down if down[1] < 0 else -down
    rows = []
    for t, ww, k in ((0.0, 0.5, 0.75), (0.08, 1.0, 1.0), (0.45, 0.8, 0.6), (1.0, 0.4, 0.0)):
        rows.append([(top + right * sx * w * ww / 2 + down * L * t + normal * lift, stain(base, target, a * k if sx == 0 else 0.0, around)) for sx in (-1, 0, 1)])
    for r0, r1 in zip(rows, rows[1:]):
        for j in (0, 1):
            q = [r0[j], r0[j + 1], r1[j + 1], r1[j]]
            for t in ((0, 1, 2), (0, 2, 3)):
                g._oriented([q[k][0] for k in t], normal, base, 0, mat)
                m = g.mats[mat]
                pos = m["pos"]
                for r in range(len(pos) - 3, len(pos)):
                    m["jnt"][r] = min(((float(np.sum((pos[r] - g._xf(q[k][0])) ** 2)), q[k][1]) for k in t))[1]


MODELS = [cruiser, landing_barge]
