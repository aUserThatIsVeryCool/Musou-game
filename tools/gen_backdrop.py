"""The world past the edge of the maps: town houses, cottages, works, towers and landmarks for the ring and the skyline
of scripts/world/backdrop.gd. The same palette and surfaces as the houses on the map (tools/gen_props.py), but made of few
triangles (100 to 1500 each), with a plain back and no collision.

All of them are nodes of one file, backdrop.glb. A node's name is "<kind>_<letter>": the game picks from a kind. Every
model stands on y = 0, centred on its footprint, with its front towards +z.
"""
import math
import random

import gen_props as P
from gen_props import faces, frame, qbox, quad
from glb import Geo, euler_deg, normalize, v3

NODES = []


def add(name, g):
    NODES.append((name, g, (0, 0, 0), ()))


# ---------------------------------------------------------------------------
# parts
# ---------------------------------------------------------------------------

def pane(g, rng, x, yb, w, h, lit, z=0.03):
    """Window glass in a wall frame: dark, or a room with the light on."""
    col, mat = ("glow_window", "glow") if rng.random() < lit else ("window", "metal")
    quad(g, [(x - w / 2, yb, z), (x + w / 2, yb, z), (x + w / 2, yb + h, z), (x - w / 2, yb + h, z)], col, mat)


def win(g, rng, x, yb, w, h, lit, trim, sash="white", near=True, hood=False):
    """A framed window in a wall frame. near: a surround that stands out of the wall, with a sill; else a flat one."""
    pane(g, rng, x, yb, w, h, lit)
    s = 0.075
    quad(g, [(x - s / 2, yb, 0.045), (x + s / 2, yb, 0.045), (x + s / 2, yb + h, 0.045), (x - s / 2, yb + h, 0.045)], sash,
         "cloth")
    ty = yb + h * 0.68
    quad(g, [(x - w / 2, ty - s / 2, 0.045), (x + w / 2, ty - s / 2, 0.045), (x + w / 2, ty + s / 2, 0.045),
             (x - w / 2, ty + s / 2, 0.045)], sash, "cloth")
    b = 0.15
    if near:
        for sx in (-1, 1):
            qbox(g, (x + sx * (w / 2 + b / 2), yb + h / 2, 0.05), (b, h, 0.1), trim, "stone", "ZxX")
        qbox(g, (x, yb + h + b / 2, 0.06), (w + 2 * b, b, 0.12), trim, "stone", "ZyYxX")
        qbox(g, (x, yb - 0.06, 0.09), (w + 2 * b + 0.12, 0.12, 0.18), trim, "stone", "ZyYxX")
        if hood:
            qbox(g, (x, yb + h + b + 0.12, 0.14), (w + 2 * b + 0.2, 0.14, 0.28), trim, "stone", "ZyYxX")
    else:
        quad(g, [(x - w / 2 - b, yb - b, 0.012), (x + w / 2 + b, yb - b, 0.012), (x + w / 2 + b, yb + h + b, 0.012),
                 (x - w / 2 - b, yb + h + b, 0.012)], trim)


def steel_win(g, rng, x, yb, w, h, lit, nx=4, ny=5, trim="concrete_dark", glow="glow_orange", arch=False):
    """A big works window: glass behind a grid of steel bars; the light of the furnaces rather than of a room."""
    on = rng.random() < lit
    col, mat = (glow, "glow") if on else ("window", "metal")
    pts = P.opening(x, yb, w, h, w * 0.22 if arch else 0.0, 6, z=0.03)
    g.poly(pts, col, 0, mat)
    top = h - (w * 0.22 if arch else 0.0)
    for k in range(1, nx):
        xx = x - w / 2 + w * k / nx
        quad(g, [(xx - 0.035, yb, 0.05), (xx + 0.035, yb, 0.05), (xx + 0.035, yb + top, 0.05), (xx - 0.035, yb + top, 0.05)],
             "gunmetal", "metal")
    for k in range(1, ny + (1 if arch else 0)):
        yy = yb + top * k / ny
        quad(g, [(x - w / 2, yy - 0.035, 0.05), (x + w / 2, yy - 0.035, 0.05), (x + w / 2, yy + 0.035, 0.05),
                 (x - w / 2, yy + 0.035, 0.05)], "gunmetal", "metal")
    qbox(g, (x, yb - 0.1, 0.1), (w + 0.4, 0.2, 0.2), trim, "stone", "ZyYxX")
    if not arch:
        qbox(g, (x, yb + h + 0.14, 0.06), (w + 0.4, 0.28, 0.12), trim, "stone", "ZyYxX")


def walls(g, w, d, y0, y1, col, sides="FBLR"):
    for key, (o, r, n, width) in zip("FBRL", faces(w, d)):
        if key in sides:
            o, r = v3(o), v3(r)
            g._oriented([o + v3(0, y0, 0), o + r * width + v3(0, y0, 0), o + r * width + v3(0, y1, 0), o + v3(0, y1, 0)],
                        v3(n), col, 0, "stone")


def chimney(g, x, y0, y1, z, w=0.8, d=0.6, col="brick_dark"):
    qbox(g, (x, (y0 + y1) / 2, z), (w, y1 - y0, d), col, "stone", "xXzZ")
    qbox(g, (x, y1 + 0.07, z), (w + 0.2, 0.14, d + 0.2), "concrete_dark", "stone")
    for k in (-1, 1):
        qbox(g, (x + k * w * 0.22, y1 + 0.32, z), (0.2, 0.36, 0.2), "brick", "stone", "xXzZY")


def ridge_roof(g, w, d, y0, rh, col, wall, eave=0.5, verge=0.25, ridge="roof_dark"):
    """Gabled roof with the ridge along x and overhanging eaves. Returns the height of the slope at z."""
    E = w / 2 + verge
    F = d / 2 + eave
    ye = y0 - eave * rh / (d / 2)
    for s in (1, -1):
        g._oriented([(-E, ye, s * F), (E, ye, s * F), (E, y0 + rh, 0), (-E, y0 + rh, 0)], v3(0, d / 2, s * rh), col, 0, "stone")
        g._oriented([(-E, ye - 0.14, s * F), (E, ye - 0.14, s * F), (E, y0 - 0.14, s * d / 2), (-E, y0 - 0.14, s * d / 2)],
                    v3(0, -1, 0), "wood_dark", 0, "cloth")
        g._oriented([(-E, ye - 0.14, s * F), (E, ye - 0.14, s * F), (E, ye, s * F), (-E, ye, s * F)], v3(0, 0, s),
                    "steel_dark", 0, "metal")
        for sx in (-1, 1):   # barge boards
            g._oriented([(sx * E, ye - 0.2, s * F), (sx * E, y0 + rh - 0.2, 0), (sx * E, y0 + rh, 0), (sx * E, ye, s * F)],
                        v3(sx, 0, 0), "wood_dark", 0, "cloth")
    for sx in (-1, 1):
        g._oriented([(sx * w / 2, y0, -d / 2), (sx * w / 2, y0, d / 2), (sx * w / 2, y0 + rh, 0)], v3(sx, 0, 0), wall, 0,
                    "stone")
    qbox(g, (0, y0 + rh + 0.02, 0), (2 * E, 0.2, 0.3), ridge, "stone", "YzZxX")
    return lambda z: y0 + rh * (1 - abs(z) / (d / 2))


def hip_roof(g, w, d, y0, rh, col, eave=0.4):
    """Hipped roof (w >= d). Returns the height of the slope at z on the long sides."""
    E, F = w / 2 + eave, d / 2 + eave
    rl = max(E - F, 0.0)
    ye, yr = y0 - 0.05, y0 + rh
    c = [v3(-E, ye, F), v3(E, ye, F), v3(E, ye, -F), v3(-E, ye, -F)]
    r0, r1 = v3(-rl, yr, 0), v3(rl, yr, 0)
    g._oriented([c[0], c[1], r1, r0], v3(0, F, rh), col, 0, "stone")
    g._oriented([c[2], c[3], r0, r1], v3(0, F, -rh), col, 0, "stone")
    g._oriented([c[1], c[2], r1], v3(rh, F, 0), col, 0, "stone")
    g._oriented([c[3], c[0], r0], v3(-rh, F, 0), col, 0, "stone")
    g._oriented([c[0], c[1], c[2], c[3]], v3(0, -1, 0), "wood_dark", 0, "cloth")
    return lambda z: ye + rh * (1 - abs(z) / F)


def mansard(g, w, d, y0, lh, a, th, col):
    """Mansard roof: steep lower slopes (rise lh, run a), a zinc curb, a shallow hipped top."""
    E, F = w / 2, d / 2
    b = [v3(-E, y0, F), v3(E, y0, F), v3(E, y0, -F), v3(-E, y0, -F)]
    m = [v3(-E + a, y0 + lh, F - a), v3(E - a, y0 + lh, F - a), v3(E - a, y0 + lh, -F + a), v3(-E + a, y0 + lh, -F + a)]
    for i in range(4):
        j = (i + 1) % 4
        out = (b[i] + b[j]) / 2
        out[1] = 0.6
        g._oriented([b[i], b[j], m[j], m[i]], out, col, 0, "stone")
    qbox(g, (0, y0 + lh, 0), (w - 2 * a + 0.16, 0.16, d - 2 * a + 0.16), "zinc", "metal", "xXzZY")
    hip_roof(g, w - 2 * a, d - 2 * a, y0 + lh + 0.1, th, col, eave=0.0)


def dormer(g, rng, x, y, z, w, h, depth, wall, rcol, trim, lit, sash="white"):
    """A dormer with a little gable, its front in the plane z."""
    qbox(g, (x, y + h / 2, z - depth / 2), (w, h, depth), wall, "stone", "ZxX")
    with frame(g, (x, y, z), (1, 0, 0), (0, 0, 1)):
        win(g, rng, 0, 0.28, w - 0.55, h - 0.5, lit, trim, sash, near=False)
    rh = w * 0.4
    E = w / 2 + 0.18
    for s in (-1, 1):
        g._oriented([(x + s * E, y + h - 0.12, z + 0.2), (x, y + h + rh, z + 0.2), (x, y + h + rh, z - depth - 0.6),
                     (x + s * E, y + h - 0.12, z - depth)], v3(s * rh, E, 0), rcol, 0, "stone")
    g._oriented([(x - w / 2, y + h, z), (x + w / 2, y + h, z), (x, y + h + rh, z)], v3(0, 0, 1), wall, 0, "stone")


def balcony(g, x, y, w, depth=0.95):
    """Slab and iron railing in a wall frame."""
    qbox(g, (x, y - 0.09, depth / 2), (w, 0.18, depth), "concrete_dark", "stone", "ZyYxX")
    qbox(g, (x, y + 1.0, depth - 0.04), (w, 0.06, 0.06), "steel_dark", "metal", "ZyY")
    n = max(4, int(w / 0.32))
    for i in range(n + 1):
        bx = x - w / 2 + 0.03 + (w - 0.06) * i / n
        quad(g, [(bx - 0.018, y, depth - 0.04), (bx + 0.018, y, depth - 0.04), (bx + 0.018, y + 1.0, depth - 0.04),
                 (bx - 0.018, y + 1.0, depth - 0.04)], "steel_dark", "metal", double=True)
    for sx in (-1, 1):
        qbox(g, (x + sx * (w / 2 - 0.03), y + 1.0, depth / 2), (0.06, 0.06, depth), "steel_dark", "metal", "xXyY")


def shop_row(g, rng, w, gf, lit, trim, door_at=0.5, signs=("black", "red_dark", "dark_green", "uniform_dark", "brown_dark")):
    """The ground floor of a front (wall frame): display windows under sign boards, awnings, the house door."""
    n = max(2, int(w / 4.2))
    bw = w / n
    di = int(n * door_at)
    for k in range(n):
        cx = (k + 0.5) * bw
        if k == di:
            dw = 1.5
            qbox(g, (cx, 1.35, 0.03), (dw, 2.7, 0.06), rng.choice(["wood_dark", "brown_dark", "dark_green"]), "cloth", "ZxXY")
            pane(g, rng, cx, 2.76, dw, 0.5, 0.5, 0.05)
            for sx in (-1, 1):
                qbox(g, (cx + sx * (dw / 2 + 0.14), 1.7, 0.09), (0.28, 3.4, 0.18), trim, "stone", "ZxXY")
            qbox(g, (cx, 3.5, 0.2), (dw + 0.9, 0.22, 0.4), trim, "stone", "ZyYxX")
            continue
        sw = bw - 0.9
        qbox(g, (cx, 0.35, 0.05), (sw + 0.2, 0.7, 0.1), "granite", "stone", "ZYxX")
        pane(g, rng, cx, 0.7, sw, gf - 1.75, lit, 0.05)
        for j in range(1, max(2, int(sw / 1.3))):
            xx = cx - sw / 2 + sw * j / max(2, int(sw / 1.3))
            quad(g, [(xx - 0.04, 0.7, 0.065), (xx + 0.04, 0.7, 0.065), (xx + 0.04, gf - 1.05, 0.065), (xx - 0.04, gf - 1.05, 0.065)],
                 "steel_dark", "metal")
        qbox(g, (cx, gf - 0.72, 0.1), (sw + 0.3, 0.6, 0.2), rng.choice(signs), "cloth", "ZyYxX")
        if rng.random() < 0.45:   # an awning
            c = rng.choice(["red_dark", "dark_green", "cream", "khaki"])
            y1, y0 = gf - 1.05, gf - 1.75
            quad(g, [(cx - sw / 2, y0, 1.3), (cx + sw / 2, y0, 1.3), (cx + sw / 2, y1, 0.08), (cx - sw / 2, y1, 0.08)], c, "cloth",
                 double=True)
            quad(g, [(cx - sw / 2, y0 - 0.24, 1.3), (cx + sw / 2, y0 - 0.24, 1.3), (cx + sw / 2, y0, 1.3), (cx - sw / 2, y0, 1.3)],
                 c, "cloth", double=True)


# ---------------------------------------------------------------------------
# town houses: closed rows of four to six floors
# ---------------------------------------------------------------------------

def city(name, w, d, floors, wall, trim, seed, roof="mansard", rcol="slate", sash="white", gf=4.2, fh=3.3, ground="granite",
         ww=1.15, wh=1.85, balc=None, bay=None, gable=None, lit=0.17, near=True, hoods=False, bands=True, flat_box=True):
    """near: with surrounds that stand out, balconies and shops, for the first row; else the same house in few triangles.
    balc: {"cols", "floors"}; bay: the column of a bay window; gable: the width of a gable over the front."""
    rng = random.Random(seed)
    g = Geo()
    h = gf + (floors - 1) * fh
    F = d / 2
    top = h + (1.0 if roof == "flat" else 0.0)
    walls(g, w, d, 0.0, top, wall)
    cols = max(2, int(w / 2.7))
    cw = w / cols
    qbox(g, (0, gf / 2, F + 0.03), (w, gf, 0.12), ground, "stone", "ZxX")
    qbox(g, (0, gf, F + 0.05), (w + 0.04, 0.32, 0.36), trim, "stone", "ZyYxX")
    qbox(g, (0, h - 0.34, 0), (w + 0.16, 0.5, d + 0.16), trim, "stone", "xXzZy")
    qbox(g, (0, h, 0), (w + 0.5, 0.24, d + 0.7), trim, "stone", "xXzZyY")
    if roof == "flat":
        qbox(g, (0, top + 0.05, 0), (w + 0.14, 0.12, d + 0.14), "concrete", "stone", "xXzZY")
        if flat_box:
            bx = rng.uniform(-w / 4, w / 4)
            qbox(g, (bx, top + 1.2, -d * 0.2), (3.2, 2.4, 3.0), wall, "stone", "xXzZ")
            qbox(g, (bx, top + 2.46, -d * 0.2), (3.5, 0.14, 3.3), "concrete_dark", "stone")
        if rng.random() < 0.5:
            tx = w * (0.28 if rng.random() < 0.5 else -0.28)
            for sx in (-1, 1):
                for sz in (-1, 1):
                    qbox(g, (tx + sx * 0.7, top + 0.6, sz * 0.7), (0.12, 1.2, 0.12), "steel_dark", "metal", "xXzZ")
            g.lathe((tx, top + 1.2, 0), (0, 1, 0), [(1.1, 0), (1.1, 1.7), (0.0, 2.2)], "rust", 0, "metal", sides=10, crease=40)
    elif roof == "mansard":
        mansard(g, w + 0.1, d + 0.1, h + 0.1, 2.9, 1.0, 1.1, rcol)
        for c in range(cols):
            if c % 2 == 0 or cols < 5:
                x = -w / 2 + (c + 0.5) * cw
                if abs(x) < w / 2 - 1.4 and not (gable and abs(x) < gable / 2 + 0.6):
                    dormer(g, rng, x, h + 0.35, F - 0.25, 1.4, 1.9, 1.2, wall, rcol, trim, lit, sash)
    elif roof == "gable":
        yz = ridge_roof(g, w, d, h + 0.1, d * 0.36, rcol, wall)
        for c in range(0, cols, 2):
            x = -w / 2 + (c + 0.5) * cw
            if abs(x) < w / 2 - 1.2 and not (gable and abs(x) < gable / 2 + 0.6):
                z = F * 0.62
                dormer(g, rng, x, yz(z) - 0.15, z, 1.35, 1.5, 1.7, wall, rcol, trim, lit, sash)
    else:
        hip_roof(g, w, d, h + 0.1, d * 0.34, rcol)
    ry = h + (4.2 if roof == "mansard" else (1.0 if roof == "flat" else d * 0.36))
    for k in range(rng.randint(2, 3)):
        x = rng.uniform(-w / 2 + 0.7, w / 2 - 0.7) if k else -w / 2 + 0.6
        chimney(g, x, h if roof != "mansard" else h + 1.5, ry + 1.2, rng.uniform(-d * 0.18, 0.3), w=rng.uniform(0.8, 1.4))
    if gable:   # a gable in the middle of the front, stepped or plain
        gw = gable
        y = h
        for k in range(3):
            sw = gw * (1 - k * 0.3)
            qbox(g, (0, y + 0.85, F - 0.2), (sw, 1.7, 0.5), wall, "stone", "zZxX")
            qbox(g, (0, y + 1.74, F - 0.2), (sw + 0.2, 0.16, 0.66), trim, "stone", "ZzyYxX")
            y += 1.7
        with frame(g, (0, h, F + 0.05), (1, 0, 0), (0, 0, 1)):
            win(g, rng, 0, 0.5, ww, 1.7, lit, trim, sash, near)
            win(g, rng, 0, 2.7, 0.8, 1.1, lit, trim, sash, False)
    # the front
    with frame(g, (-w / 2, 0, F), (1, 0, 0), (0, 0, 1)):
        if bands and near:
            for f in range(2, floors):
                qbox(g, (w / 2, gf + (f - 1) * fh, 0.03), (w, 0.16, 0.06), trim, "stone", "ZyY")
        for f in range(1, floors):
            y0 = gf + (f - 1) * fh
            for c in range(cols):
                x = (c + 0.5) * cw
                if bay is not None and c == bay:
                    continue
                if balc and near and c in balc["cols"] and f in balc["floors"]:
                    balcony(g, x, y0 + 0.02, 2.2)
                    win(g, rng, x, y0 + 0.1, 1.2, 2.4, lit, trim, sash, False)
                    continue
                win(g, rng, x, y0 + 0.75, ww, wh, lit, trim, sash, near, hood=hoods and f in (1, 2))
        if bay is not None:
            x = (bay + 0.5) * cw
            y0, y1 = gf + 0.3, h - 0.6
            qbox(g, (x, (y0 + y1) / 2, 0.45), (2.3, y1 - y0, 0.9), wall, "stone", "ZxXyY")
            qbox(g, (x, y0 - 0.15, 0.4), (1.7, 0.3, 0.8), trim, "stone", "ZxXy")
            qbox(g, (x, y1 + 0.1, 0.48), (2.6, 0.2, 1.05), "zinc", "metal", "ZxXyY")
            with frame(g, (0, 0, 0.9), (1, 0, 0), (0, 0, 1)):
                for f in range(1, floors):
                    win(g, rng, x, gf + (f - 1) * fh + 0.75, 1.3, wh, lit, trim, sash, False)
    with frame(g, (-w / 2, 0, F + 0.09), (1, 0, 0), (0, 0, 1)):
        if near:
            shop_row(g, rng, w, gf, 0.4, trim, rng.choice([0.0, 0.4, 0.99]))
        else:
            for c in range(cols):
                pane(g, rng, (c + 0.5) * cw, 0.8, cw * 0.62, gf - 1.7, 0.3)
    # the sides (seen from the side streets and over lower neighbours)
    sc = max(2, int(d / 3.4))
    for o, r, n, width in faces(w, d)[2:]:
        with frame(g, o, r, n):
            for f in range(1, floors):
                for c in range(sc):
                    if (c + f) % 3 != 2:
                        win(g, rng, (c + 0.5) * width / sc, gf + (f - 1) * fh + 0.8, 1.0, 1.6, lit, trim, sash, False)
    add(name, g)


# ---------------------------------------------------------------------------
# small houses at the edge of town
# ---------------------------------------------------------------------------

def house(name, w, d, floors, wall, trim, seed, rcol="roof_red", sash="white", shutters=None, turned=False, porch=False,
          near=True, lit=0.22):
    """A cottage or small villa under a gabled roof. turned: its gable towards the street."""
    rng = random.Random(seed)
    g = Geo()
    fh = 3.0
    h = floors * fh + 0.4
    walls(g, w, d, 0.0, h, wall)
    qbox(g, (0, 0.25, 0), (w + 0.16, 0.5, d + 0.16), "concrete_dark", "stone", "xXzZ")
    rh = (d if not turned else w) * 0.42
    if turned:
        g.push(euler_deg(0, 90, 0), (0, 0, 0))
        ridge_roof(g, d, w, h, rh, rcol, wall)
        g.pop()
    else:
        yz = ridge_roof(g, w, d, h, rh, rcol, wall)
    F = d / 2
    cols = max(2, int(w / 3.0))
    cw = w / cols
    dc = rng.randrange(cols)
    with frame(g, (-w / 2, 0, F), (1, 0, 0), (0, 0, 1)):
        for f in range(floors):
            for c in range(cols):
                x = (c + 0.5) * cw
                if f == 0 and c == dc:
                    qbox(g, (x, 1.45, 0.04), (1.1, 2.3, 0.08), rng.choice(["wood_dark", "dark_green", "brown"]), "cloth", "ZxXY")
                    qbox(g, (x, 0.15, 0.4), (1.7, 0.3, 0.8), "granite", "stone", "ZYxX")
                    if porch:
                        for sx in (-1, 1):
                            qbox(g, (x + sx * 1.1, 1.5, 1.3), (0.14, 2.4, 0.14), "wood", "cloth", "zZxX")
                        quad(g, [(x - 1.5, 2.6, 1.6), (x + 1.5, 2.6, 1.6), (x + 1.5, 3.2, 0), (x - 1.5, 3.2, 0)], rcol, "stone",
                             double=True)
                    continue
                win(g, rng, x, f * fh + 1.2, 1.1, 1.35, lit, trim, sash, near)
                if shutters:
                    for sx in (-1, 1):
                        qbox(g, (x + sx * 1.0, f * fh + 1.88, 0.05), (0.5, 1.35, 0.06), shutters, "cloth", "ZxXyY")
        if turned:
            win(g, rng, w / 2, h + rh * 0.2, 0.9, 1.2, lit, trim, sash, near)
    for o, r, n, width in faces(w, d)[2:]:
        with frame(g, o, r, n):
            for f in range(floors):
                for c in range(2):
                    win(g, rng, (c + 0.5) * width / 2, f * fh + 1.2, 1.0, 1.3, lit, trim, sash, False)
            if not turned:
                win(g, rng, width / 2, h + rh * 0.2, 0.8, 1.0, lit, trim, sash, False)
    if not turned and w > 8.5:
        dormer(g, rng, -w * 0.2, yz(F * 0.6) - 0.1, F * 0.6, 1.5, 1.4, 1.8, wall, rcol, trim, lit, sash)
    chimney(g, w * 0.22 if not turned else 0.9, h + rh * 0.5, h + rh + 1.1, -0.5 if not turned else -d * 0.2)
    add(name, g)


def barn():
    """A long timber barn with a slate roof and big doors."""
    rng = random.Random(77)
    g = Geo()
    w, d, h = 16.0, 9.0, 4.4
    walls(g, w, d, 0.0, h, "wood_dark")
    qbox(g, (0, 0.4, 0), (w + 0.2, 0.8, d + 0.2), "concrete_dark", "stone", "xXzZ")
    ridge_roof(g, w, d, h, 4.2, "slate", "wood_dark", eave=0.8, verge=0.6)
    with frame(g, (-w / 2, 0, d / 2), (1, 0, 0), (0, 0, 1)):
        for x in (4.4, 11.6):
            for sx in (-1, 1):
                qbox(g, (x + sx * 1.0, 1.9, 0.08), (1.9, 3.7, 0.1), "wood", "cloth", "ZxXyY")
                P.beam(g, (x + sx * 0.2, 0.3, 0.16), (x + sx * 1.8, 3.4, 0.16), 0.16, 0.04, "brown_dark", "cloth", up=(0, 0, 1))
        for x in (8.0,):
            win(g, rng, x, 2.0, 1.0, 1.0, 0.3, "wood", "wood_dark", False)
    add("house_barn", g)


# ---------------------------------------------------------------------------
# works
# ---------------------------------------------------------------------------

def gabled_hall(name, w, d, h, wall, seed, bays, lantern=True, lit=0.3, rcol="asbestos_dark"):
    """A brick machine hall: pilasters, tall arched windows, a lantern along the ridge, a round window in the gable."""
    rng = random.Random(seed)
    g = Geo()
    walls(g, w, d, 0.0, h, wall)
    qbox(g, (0, 0.5, 0), (w + 0.24, 1.0, d + 0.24), "concrete_dark", "stone", "xXzZ")
    rh = d * 0.24
    ridge_roof(g, w, d, h + 0.2, rh, rcol, wall, eave=0.6, verge=0.3, ridge="iron")
    qbox(g, (0, h - 0.2, 0), (w + 0.36, 0.5, d + 0.36), "concrete_dark", "stone", "xXzZyY")
    for fi, (o, r, n, width) in enumerate(faces(w, d)):
        nb = bays if fi < 2 else max(2, int(width / 6.0))
        bw = width / nb
        with frame(g, o, r, n):
            for k in range(nb + 1):
                px = min(max(k * bw, 0.35), width - 0.35)
                qbox(g, (px, h / 2, 0.14), (0.7, h, 0.28), wall, "stone", "ZxX")
            if fi == 1:
                continue
            for k in range(nb):
                x = (k + 0.5) * bw
                if fi == 0 and k == nb // 2:
                    qbox(g, (x, 2.4, 0.1), (min(bw - 1.4, 4.4), 4.8, 0.14), "rust_dark", "metal", "ZxXY")
                    qbox(g, (x, 5.0, 0.2), (min(bw - 1.0, 5.0), 0.35, 0.4), "gunmetal", "metal", "ZyYxX")
                    steel_win(g, rng, x, 6.2, bw - 1.8, h - 7.4, lit, 4, 2)
                    continue
                steel_win(g, rng, x, 2.0, bw - 1.8, h - 3.4, lit, 4, 6, arch=True)
            if fi >= 2:
                yy = h + 0.2 + rh * 0.36
                g.lathe((width / 2, yy, 0.02), (0, 0, 1), [(1.5, 0.0), (1.5, 0.1)], "concrete_dark", 0, "stone", sides=16)
                g.lathe((width / 2, yy, 0.08), (0, 0, 1), [(1.2, 0.0), (1.2, 0.06)], "window", 0, "metal", sides=16)
    if lantern:
        y0 = h + 0.2 + rh * 0.8
        lw, ld = w * 0.72, d * 0.2
        walls(g, lw, ld, y0 - 0.6, y0 + 1.8, "gunmetal")
        for o, r, n, width in faces(lw, ld)[:2]:
            with frame(g, o, r, n):
                m = int(width / 4)
                for k in range(m):
                    steel_win(g, rng, (k + 0.5) * width / m, y0 + 0.3, width / m - 0.4, 1.2, lit + 0.2, 4, 1)
        ridge_roof(g, lw, ld, y0 + 1.8, 0.9, rcol, "gunmetal", eave=0.3, verge=0.2, ridge="iron")
    add(name, g)


def sawtooth_hall(name, w, d, h, teeth, wall, seed, lit=0.45):
    """A weaving-shed roof: glazed teeth facing the front, light behind them at night."""
    rng = random.Random(seed)
    g = Geo()
    walls(g, w, d, 0.0, h, wall)
    qbox(g, (0, 0.45, 0), (w + 0.24, 0.9, d + 0.24), "concrete_dark", "stone", "xXzZ")
    qbox(g, (0, h + 0.05, 0), (w + 0.3, 0.3, d + 0.3), "concrete_dark", "stone", "xXzZyY")
    tw = d / teeth
    th = 3.4
    for k in range(teeth):
        z1 = d / 2 - k * tw            # the glazed face
        z0 = z1 - tw
        with frame(g, (-w / 2, h + 0.2, z1 - 0.15), (1, 0, 0), (0, 0, 1)):
            m = max(3, int(w / 5))
            quad(g, [(0, 0, 0), (w, 0, 0), (w, th, 0), (0, th, 0)], "gunmetal", "metal")
            for j in range(m):
                steel_win(g, rng, (j + 0.5) * w / m, 0.45, w / m - 0.35, th - 0.9, lit, 5, 2, trim="iron", glow="glow_yellow")
        g._oriented([(-w / 2 - 0.2, h + 0.25 + th, z1), (w / 2 + 0.2, h + 0.25 + th, z1), (w / 2 + 0.2, h + 0.2, z0),
                     (-w / 2 - 0.2, h + 0.2, z0)], v3(0, tw, -th), "asbestos", 0, "metal")
        for sx in (-1, 1):
            g._oriented([(sx * w / 2, h, z1), (sx * w / 2, h, z0), (sx * w / 2, h + 0.2 + th, z1)], v3(sx, 0, 0), wall, 0, "stone")
    with frame(g, (-w / 2, 0, d / 2), (1, 0, 0), (0, 0, 1)):
        nb = max(4, int(w / 6))
        bw = w / nb
        for k in range(nb):
            x = (k + 0.5) * bw
            qbox(g, (k * bw + 0.3, h / 2, 0.12), (0.6, h, 0.24), wall, "stone", "ZxX")
            if k == 1:
                qbox(g, (x, 2.2, 0.08), (bw - 1.4, 4.4, 0.12), "army", "metal", "ZxXY")
            else:
                steel_win(g, rng, x, 1.8, bw - 1.6, h - 3.2, lit * 0.6, 5, 4)
    for o, r, n, width in faces(w, d)[2:]:
        with frame(g, o, r, n):
            for k in range(teeth):
                steel_win(g, rng, (k + 0.5) * tw, 1.8, tw - 1.8, h - 3.4, lit * 0.5, 4, 3)
    add(name, g)


def mill(name, w, d, floors, wall, seed, tank=True, lit=0.25, near=True):
    """A factory of many floors: big windows between piers, a stair tower with a water tank."""
    rng = random.Random(seed)
    g = Geo()
    fh = 4.0
    h = floors * fh + 0.8
    walls(g, w, d, 0.0, h + 0.8, wall)
    qbox(g, (0, h + 0.8, 0), (w + 0.4, 0.3, d + 0.4), "concrete_dark", "stone")
    nb = max(4, int(w / 5))
    for fi, (o, r, n, width) in enumerate(faces(w, d)):
        if fi == 1:
            continue
        m = nb if fi == 0 else max(2, int(width / 5))
        bw = width / m
        with frame(g, o, r, n):
            for k in range(m + 1):
                px = min(max(k * bw, 0.4), width - 0.4)
                qbox(g, (px, h / 2, 0.12), (0.8, h, 0.24), wall, "stone", "ZxX")
            for f in range(floors):
                for k in range(m):
                    steel_win(g, rng, (k + 0.5) * bw, f * fh + 1.1, bw - 1.5, 2.4, lit, 4 if near else 2, 3 if near else 1,
                              glow="glow_yellow")
    tx = w / 2 - 3.5
    g.push(None, (tx, 0, d / 2 - 1.0))
    walls(g, 6.0, 6.0, 0.0, h + 6.0, wall)
    qbox(g, (0, h + 6.0, 0), (6.6, 0.4, 6.6), "concrete_dark", "stone")
    with frame(g, (-3.0, 0, 3.0), (1, 0, 0), (0, 0, 1)):
        for f in range(floors + 1):
            win(g, rng, 3.0, f * fh + 2.6, 1.3, 2.0, lit, "concrete_dark", "gunmetal", False)
    if tank:
        for sx in (-1, 1):
            for sz in (-1, 1):
                qbox(g, (sx * 1.6, h + 7.7, sz * 1.6), (0.25, 3.0, 0.25), "steel_dark", "metal", "xXzZ")
        g.lathe((0, h + 9.2, 0), (0, 1, 0), [(0.0, -0.6), (2.6, 0.0), (2.6, 3.6), (2.8, 3.7), (0.0, 5.0)], "rust", 0, "metal",
                sides=12, crease=30)
    g.pop()
    add(name, g)


def store(name, w, d, h, wall, seed):
    """A low warehouse with a loading platform."""
    rng = random.Random(seed)
    g = Geo()
    walls(g, w, d, 0.0, h, wall)
    ridge_roof(g, w, d, h, d * 0.2, "asbestos_dark", wall, eave=1.0, verge=0.4, ridge="iron")
    qbox(g, (0, 0.55, d / 2 + 1.0), (w, 1.1, 2.0), "concrete_dark", "stone", "ZYxX")
    nb = int(w / 5)
    with frame(g, (-w / 2, 0, d / 2), (1, 0, 0), (0, 0, 1)):
        for k in range(nb):
            x = (k + 0.5) * w / nb
            if k % 2 == 0:
                qbox(g, (x, 2.6, 0.08), (3.0, 3.0, 0.12), rng.choice(["army", "rust_dark", "steel_dark"]), "metal", "ZxXY")
            else:
                steel_win(g, rng, x, 2.8, 2.6, 1.6, 0.3, 4, 2)
    add(name, g)


def stack(name, r, h, col="brick_dark", bands="concrete_dark", sides=12):
    """A works chimney: a square base, a tapering round shaft with iron bands, a sooty crown."""
    g = Geo()
    qbox(g, (0, h * 0.05, 0), (r * 3.0, h * 0.1, r * 3.0), col, "stone", "xXzZY")
    g.lathe((0, h * 0.1, 0), (0, 1, 0), [(r * 1.25, 0.0), (r * 1.2, 0.6), (r * 1.12, 0.6), (r * 0.72, h * 0.86), (r * 0.9, h * 0.875),
                                         (r * 0.9, h * 0.9), (r * 0.6, h * 0.9), (r * 0.6, h * 0.86)], col, 0, "stone",
            sides=sides, crease=30, caps=False, colors=[bands, bands, col, "soot", "soot", "soot", "black"])
    for k in range(1, 6):
        y = h * (0.1 + 0.15 * k)
        rr = r * (1.12 - 0.4 * (y - h * 0.1) / (h * 0.86)) + 0.03
        g.lathe((0, y, 0), (0, 1, 0), [(rr, 0.0), (rr, 0.22)], "rust_dark", 0, "metal", sides=sides, caps=False)
    add(name, g)


def gasholder():
    """A telescoping gas holder in its guide frame."""
    g = Geo()
    R, H = 14.0, 25.0
    g.lathe((0, 0, 0), (0, 1, 0), [(R - 0.6, 0.0), (R - 0.6, 7.5), (R - 0.9, 7.7), (R - 1.0, 8.0), (R - 1.0, 14.5), (R - 1.4, 15.0),
                                  (R * 0.6, 16.6), (0.0, 17.4)], "rust", 0, "metal", sides=28, crease=25, caps=False,
            colors=["iron", "steel_dark", "steel_dark", "rust", "steel_dark", "iron", "iron"])
    n = 14
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        p0, p1 = v3(math.cos(a0) * R, 0, math.sin(a0) * R), v3(math.cos(a1) * R, 0, math.sin(a1) * R)
        g.tube(p0, p0 + v3(0, H, 0), 0.32, 0.26, "gunmetal", 0, "metal", sides=4, caps=False)
        for y in (8.5, 16.5, H - 0.3):
            g.tube(p0 + v3(0, y, 0), p1 + v3(0, y, 0), 0.2, 0.2, "gunmetal", 0, "metal", sides=4, caps=False)
        for y0, y1 in ((0.0, 8.5), (8.5, 16.5), (16.5, H - 0.3)):
            g.tube(p0 + v3(0, y0, 0), p1 + v3(0, y1, 0), 0.05, 0.05, "steel_dark", 0, "metal", sides=3, caps=False)
            g.tube(p1 + v3(0, y0, 0), p0 + v3(0, y1, 0), 0.05, 0.05, "steel_dark", 0, "metal", sides=3, caps=False)
    add("works_gasholder", g)


def cooling_tower():
    g = Geo()
    H = 62.0
    prof = []
    for k in range(13):
        t = k / 12
        y = 5.0 + (H - 5.0) * t
        r = 14.2 * math.sqrt(1.0 + ((t - 0.74) / 0.62) ** 2)
        prof.append((r, y))
    prof += [(prof[-1][0] - 0.7, H), (prof[-2][0] - 0.7, H - 6.0)]
    g.lathe((0, 0, 0), (0, 1, 0), prof, "concrete", 0, "stone", sides=32, crease=40, caps=False,
            colors=["concrete_stain"] + ["concrete"] * 10 + ["concrete_stain", "concrete_dark", "soot"])
    n = 20
    r0, r1 = prof[0][0] + 1.6, prof[0][0]
    for k in range(n):
        a = 2 * math.pi * k / n
        for s in (-1, 1):
            b = a + s * math.pi / n
            g.tube((math.cos(a) * r0, 0, math.sin(a) * r0), (math.cos(b) * r1, 5.2, math.sin(b) * r1), 0.35, 0.35, "concrete_dark", 0,
                   "stone", sides=4, caps=False)
    g.lathe((0, 0, 0), (0, 1, 0), [(r1 - 1.5, 0.0), (r1 - 1.5, 5.0)], "black", 0, "stone", sides=20, caps=False)
    add("works_cooling", g)


def water_tower():
    g = Geo()
    H = 24.0
    for k in range(8):
        a = 2 * math.pi * k / 8
        b = 2 * math.pi * (k + 1) / 8
        p0, p1 = v3(math.cos(a) * 5.2, 0, math.sin(a) * 5.2), v3(math.cos(a) * 4.0, H, math.sin(a) * 4.0)
        q0, q1 = v3(math.cos(b) * 5.2, 0, math.sin(b) * 5.2), v3(math.cos(b) * 4.0, H, math.sin(b) * 4.0)
        g.tube(p0, p1, 0.4, 0.34, "concrete", 0, "stone", sides=4, caps=False)
        for t in (0.34, 0.67):
            g.tube(p0 + (p1 - p0) * t, q0 + (q1 - q0) * t, 0.24, 0.24, "concrete_dark", 0, "stone", sides=4, caps=False)
    g.lathe((0, H - 1.5, 0), (0, 1, 0), [(0.0, 0.0), (2.0, 0.2), (6.0, 3.0), (6.3, 3.4), (6.3, 9.6), (6.7, 9.8), (6.7, 10.2), (3.0, 12.6),
                                       (0.8, 13.2), (0.8, 14.6), (0.0, 15.4)], "concrete", 0, "stone", sides=20, crease=25,
            colors=["concrete_dark", "concrete_dark", "concrete", "concrete", "concrete_dark", "concrete_dark", "slate", "slate",
                    "concrete", "slate"])
    qbox(g, (0, H / 2, 0), (1.6, H, 1.6), "concrete_dark", "stone", "xXzZ")
    add("works_watertower", g)


def silos():
    rng = random.Random(5)
    g = Geo()
    for k in range(4):
        x = -12.0 + k * 8.0
        g.lathe((x, 0, 0), (0, 1, 0), [(3.9, 0.0), (3.9, 25.0)], "concrete", 0, "stone", sides=18, caps=False)
    walls_h = 25.0
    g.push(None, (0, walls_h, 0))
    walls(g, 33.0, 6.6, 0.0, 5.0, "concrete_stain")
    qbox(g, (0, 5.1, 0), (33.6, 0.3, 7.2), "concrete_dark", "stone")
    qbox(g, (0, 0.0, 0), (33.6, 0.4, 8.4), "concrete_dark", "stone")
    with frame(g, (-16.5, 0, 3.3), (1, 0, 0), (0, 0, 1)):
        for k in range(9):
            steel_win(g, rng, 2.4 + k * 3.55, 1.5, 2.2, 2.0, 0.3, 3, 2, glow="glow_yellow")
    g.pop()
    g.push(None, (18.6, 0, 0))
    walls(g, 6.0, 7.0, 0.0, 36.0, "concrete")
    qbox(g, (0, 36.1, 0), (6.6, 0.4, 7.6), "concrete_dark", "stone")
    with frame(g, (-3.0, 0, 3.5), (1, 0, 0), (0, 0, 1)):
        for k in range(8):
            win(g, rng, 3.0, 3.0 + k * 4.0, 1.4, 2.0, 0.3, "concrete_dark", "gunmetal", False)
    g.pop()
    add("works_silos", g)


def conveyor():
    """A coal bunker with an inclined conveyor bridge on trestles."""
    rng = random.Random(6)
    g = Geo()
    g.push(None, (17.0, 0, 0))
    walls(g, 11.0, 10.0, 8.0, 27.0, "brick_dark")
    for sx in (-1, 1):
        for sz in (-1, 1):
            qbox(g, (sx * 4.8, 4.0, sz * 4.3), (1.1, 8.0, 1.1), "concrete_dark", "stone", "xXzZ")
    g._oriented([(-5.5, 8, -5), (5.5, 8, -5), (5.5, 8, 5), (-5.5, 8, 5)], v3(0, -1, 0), "concrete_dark", 0, "stone")
    ridge_roof(g, 11.0, 10.0, 27.0, 2.2, "asbestos_dark", "brick_dark", ridge="iron")
    with frame(g, (-5.5, 0, 5.0), (1, 0, 0), (0, 0, 1)):
        for f in range(3):
            for k in range(3):
                steel_win(g, rng, 2.0 + k * 3.5, 11.0 + f * 5.0, 2.2, 2.6, 0.4, 3, 2)
    g.pop()
    p0, p1 = v3(-24.0, 2.0, 0), v3(12.0, 23.0, 0)
    P.beam(g, p0, p1, 3.0, 3.0, "asbestos", "metal")
    P.beam(g, p0 + v3(0, 1.62, 0), p1 + v3(0, 1.62, 0), 3.4, 0.16, "iron", "metal")
    for t in (0.3, 0.62):
        q = p0 + (p1 - p0) * t
        for sz in (-1, 1):
            g.tube((q[0] - 1.2, 0, sz * 2.4), (q[0], q[1] - 1.5, sz * 1.1), 0.24, 0.2, "gunmetal", 0, "metal", sides=4, caps=False)
            g.tube((q[0] + 1.2, 0, sz * 2.4), (q[0], q[1] - 1.5, sz * 1.1), 0.24, 0.2, "gunmetal", 0, "metal", sides=4, caps=False)
    d = normalize(p1 - p0)
    n = v3(-d[1], d[0], 0)
    for k in range(9):
        q = p0 + (p1 - p0) * ((k + 0.6) / 9.5)
        a, b = q - d * 0.8 + v3(0, 0, 1.52) - n * 0.2, q + d * 0.8 + v3(0, 0, 1.52) - n * 0.2
        g._oriented([a, b, b + n * 0.9, a + n * 0.9], v3(0, 0, 1), *(("glow_yellow", 0, "glow") if rng.random() < 0.4 else
                                                                    ("window", 0, "metal")))
    add("works_conveyor", g)


def furnace_far():
    """A blast furnace on the skyline: the stack in its frame, the skip bridge, three stoves, a flare at the top."""
    g = Geo()
    g.lathe((0, 0, 0), (0, 1, 0), [(5.6, 0.0), (5.6, 6.0), (6.4, 12.0), (4.6, 27.0), (4.6, 30.0), (2.0, 33.0), (2.0, 36.0)], "rust", 0,
            "metal", sides=16, crease=30, colors=["iron", "rust_dark", "rust", "rust_dark", "iron", "iron"])
    for y, r in ((12.0, 7.4), (20.0, 6.8), (28.0, 6.4), (36.0, 5.4)):
        g.lathe((0, y, 0), (0, 1, 0), [(r, 0.0), (r, 0.35), (1.0, 0.35)], "steel_dark", 0, "metal", sides=12, caps=False, crease=30)
    for sx in (-1, 1):
        for sz in (-1, 1):
            g.tube((sx * 8.0, 0, sz * 7.0), (sx * 5.0, 38.0, sz * 4.6), 0.42, 0.34, "gunmetal", 0, "metal", sides=4, caps=False)
        for y in (12.0, 24.0):
            t = y / 38.0
            g.tube((sx * (8 - 3 * t), y, 7 - 2.4 * t), (sx * (8 - 3 * t), y, -(7 - 2.4 * t)), 0.24, 0.24, "gunmetal", 0, "metal",
                   sides=4, caps=False)
    for y in (12.0, 24.0, 36.0):
        t = y / 38.0
        for sz in (-1, 1):
            g.tube((-(8 - 3 * t), y, sz * (7 - 2.4 * t)), (8 - 3 * t, y, sz * (7 - 2.4 * t)), 0.24, 0.24, "gunmetal", 0, "metal",
                   sides=4, caps=False)
    P.beam(g, (30.0, 1.0, 0), (4.0, 39.0, 0), 2.6, 1.6, "iron", "metal")
    g.tube((18.0, 0, 0), (16.6, 19.0, 0), 0.5, 0.4, "gunmetal", 0, "metal", sides=4, caps=False)
    for k in range(3):
        x = -15.0 - k * 7.5
        g.lathe((x, 0, 0), (0, 1, 0), [(3.0, 0.0), (3.0, 24.0), (2.6, 25.8), (1.4, 27.2), (0.0, 27.8)], "iron", 0, "metal", sides=14,
                crease=30, colors=["steel_dark", "steel_dark", "iron", "iron"])
        g.tube((x, 27.6, 0), (x, 30.0, 0), 0.7, 0.7, "rust", 0, "metal", sides=6, caps=False)
    g.tube((-30.0, 30.0, 0), (-3.0, 33.0, 0), 0.9, 0.9, "rust", 0, "metal", sides=8, caps=False)
    g.lathe((0, 36.0, 0), (0, 1, 0), [(1.1, 0.0), (1.1, 6.0)], "iron", 0, "metal", sides=8, caps=False)
    g.lathe((0, 42.0, 0), (0, 1, 0), [(0.7, 0.0), (1.2, 1.4), (0.8, 3.0), (0.0, 5.0)], "glow_orange", 0, "glow", sides=8, caps=False)
    add("works_furnace", g)


def headframe():
    """The winding tower of a pit, with its engine house."""
    rng = random.Random(8)
    g = Geo()
    for sz in (-1, 1):
        g.tube((-3.0, 0, sz * 3.0), (-1.4, 30.0, sz * 1.8), 0.4, 0.34, "gunmetal", 0, "metal", sides=4, caps=False)
        g.tube((3.0, 0, sz * 3.0), (1.4, 30.0, sz * 1.8), 0.4, 0.34, "gunmetal", 0, "metal", sides=4, caps=False)
        g.tube((20.0, 0, sz * 3.6), (1.4, 29.0, sz * 1.8), 0.5, 0.4, "gunmetal", 0, "metal", sides=4, caps=False)
        for k in range(6):
            y0, y1 = k * 5.0, (k + 1) * 5.0
            x0, x1 = 3.0 - 1.6 * y0 / 30, 3.0 - 1.6 * y1 / 30
            z0, z1 = sz * (3.0 - 1.2 * y0 / 30), sz * (3.0 - 1.2 * y1 / 30)
            g.tube((-x0, y0, z0), (x1, y1, z1), 0.12, 0.12, "steel_dark", 0, "metal", sides=3, caps=False)
            g.tube((x0, y0, z0), (-x1, y1, z1), 0.12, 0.12, "steel_dark", 0, "metal", sides=3, caps=False)
            g.tube((-x1, y1, z1), (x1, y1, z1), 0.16, 0.16, "steel_dark", 0, "metal", sides=4, caps=False)
    qbox(g, (0, 30.2, 0), (5.0, 0.4, 5.2), "iron", "metal")
    for sz in (-1, 1):
        for k in range(16):   # the winding wheels
            a0, a1 = 2 * math.pi * k / 16, 2 * math.pi * (k + 1) / 16
            c = v3(0, 33.0, sz * 1.0)
            g.tube(c + v3(math.cos(a0) * 2.6, math.sin(a0) * 2.6, 0), c + v3(math.cos(a1) * 2.6, math.sin(a1) * 2.6, 0), 0.16, 0.16,
                   "rust_dark", 0, "metal", sides=4, caps=False)
            if k % 2 == 0:
                g.tube(c, c + v3(math.cos(a0) * 2.6, math.sin(a0) * 2.6, 0), 0.07, 0.07, "rust_dark", 0, "metal", sides=3, caps=False)
    for sx in (-1, 1):
        g.tube((sx * 2.0, 30.2, 0), (0, 36.6, 0), 0.24, 0.2, "gunmetal", 0, "metal", sides=4, caps=False)
    g.tube((0, 35.4, 0), (30.0, 8.0, 0), 0.05, 0.05, "black", 0, "metal", sides=3, caps=False)
    g.push(None, (34.0, 0, 0))
    walls(g, 12.0, 14.0, 0.0, 9.0, "brick")
    ridge_roof(g, 12.0, 14.0, 9.0, 3.4, "slate", "brick")
    with frame(g, (-6.0, 0, 7.0), (1, 0, 0), (0, 0, 1)):
        for k in range(3):
            steel_win(g, rng, 2.0 + 4.0 * k, 2.0, 2.4, 5.0, 0.4, 3, 5, arch=True)
    g.pop()
    add("works_headframe", g)


def dock_crane():
    """A luffing crane on a portal."""
    rng = random.Random(9)
    g = Geo()
    for sx in (-1, 1):
        for sz in (-1, 1):
            g.tube((sx * 5.0, 0, sz * 4.0), (sx * 3.0, 14.0, sz * 2.6), 0.5, 0.4, "army", 0, "metal", sides=4, caps=False)
        g.tube((sx * 4.2, 6.0, -3.4), (sx * 4.2, 6.0, 3.4), 0.3, 0.3, "army", 0, "metal", sides=4, caps=False)
    qbox(g, (0, 14.4, 0), (8.0, 1.0, 7.0), "army", "metal")
    g.lathe((0, 14.9, 0), (0, 1, 0), [(2.4, 0.0), (2.4, 1.0)], "gunmetal", 0, "metal", sides=12)
    qbox(g, (-1.6, 18.4, 0), (7.0, 5.0, 4.4), "army", "metal")
    qbox(g, (-1.6, 21.0, 0), (7.6, 0.3, 5.0), "iron", "metal")
    quad(g, [(1.95, 17.4, 1.8), (1.95, 17.4, -1.8), (1.95, 19.8, -1.8), (1.95, 19.8, 1.8)], "glow_yellow", "glow")
    tip = v3(26.0, 42.0, 0)
    for sz in (-1, 1):
        g.tube((1.8, 16.6, sz * 1.6), tip + v3(0, 0, sz * 0.4), 0.3, 0.2, "army", 0, "metal", sides=4, caps=False)
        g.tube((-3.4, 21.0, sz * 1.4), (-1.0, 32.0, sz * 0.3), 0.28, 0.22, "army", 0, "metal", sides=4, caps=False)
    for k in range(10):
        a, b = v3(1.8, 16.6, 1.6), tip + v3(0, 0, 0.4)
        c, e = v3(1.8, 16.6, -1.6), tip + v3(0, 0, -0.4)
        t0, t1 = k / 10, (k + 1) / 10
        g.tube(a + (b - a) * t0, c + (e - c) * t1, 0.1, 0.1, "army", 0, "metal", sides=3, caps=False)
    g.tube((-1.0, 32.0, 0), tip, 0.07, 0.07, "black", 0, "metal", sides=3, caps=False)
    g.tube(tip, tip - v3(0, 26.0, 0), 0.06, 0.06, "black", 0, "metal", sides=3, caps=False)
    qbox(g, tip - v3(0, 26.4, 0), (0.8, 1.0, 0.8), "yellow", "metal")
    qbox(g, (-5.4, 18.0, 0), (2.4, 3.4, 4.0), "concrete_dark", "stone")
    add("works_crane", g)


# ---------------------------------------------------------------------------
# the skyline of the city
# ---------------------------------------------------------------------------

def tall(name, steps, wall, trim, seed, lit=0.2, crown=None, emblem_y=None, strips=False, gf=6.0, fh=3.6):
    """A big block or tower of stepped boxes: steps = [(w, d, y0, y1), ...]. crown: "spire", "mast" or None. strips: window
    bays run through as vertical strips between piers (the Directorate's towers)."""
    rng = random.Random(seed)
    g = Geo()
    for i, (w, d, y0, y1) in enumerate(steps):
        walls(g, w, d, y0, y1, wall)
        qbox(g, (0, y1, 0), (w + 0.8, 0.7, d + 0.8), trim, "stone")
        qbox(g, (0, y1 + 0.75, 0), (w, 0.9, d), wall, "stone", "xXzZY")
        for fi, (o, r, n, width) in enumerate(faces(w, d)):
            if fi == 1:
                continue
            m = max(2, int(width / 4.2))
            bw = width / m
            a = y0 + (gf if i == 0 else 1.2)
            nf = max(1, int((y1 - a - 0.6) / fh))
            with frame(g, o, r, n):
                if i == 0:
                    qbox(g, (width / 2, gf / 2, 0.12), (width + 0.2, gf - 0.6, 0.24), "granite", "stone", "ZYxX")
                    for k in range(m):
                        pane(g, rng, (k + 0.5) * bw, 1.0, bw * 0.55, gf - 2.4, 0.5, 0.26)
                if strips:
                    for k in range(m + 1):
                        px = min(max(k * bw, 0.4), width - 0.4)
                        qbox(g, (px, (a + y1) / 2, 0.2), (0.8, y1 - a, 0.4), trim, "stone", "ZxX")
                for f in range(nf):
                    for k in range(m):
                        if strips:
                            pane(g, rng, (k + 0.5) * bw, a + f * fh + 0.7, bw - 1.2, fh - 1.1, lit)
                        else:
                            win(g, rng, (k + 0.5) * bw, a + f * fh + 0.7, 1.7, 2.0, lit, trim, "white", False)
    w, d, _, top = steps[-1]
    top += 1.2
    if crown == "spire":
        g.lathe((0, top, 0), (0, 1, 0), [(w * 0.36, 0.0), (w * 0.36, 4.0), (w * 0.4, 4.4), (w * 0.26, 7.0), (w * 0.24, 10.0), (0.5, 17.0),
                                         (0.25, 26.0), (0.0, 30.0)], "verdigris", 0, "metal", sides=8, crease=20, caps=False,
                colors=[wall, trim, "verdigris", "verdigris", "verdigris", "steel_dark", "steel_dark"])
        g.sphere((0, top + 30.2, 0), 0.5, "glow_red", 0, "glow", rings=4, segs=8)
    elif crown == "mast":
        for sx in (-1, 1):
            for sz in (-1, 1):
                g.tube((sx * 1.6, top, sz * 1.6), (0, top + 22.0, 0), 0.16, 0.1, "steel_dark", 0, "metal", sides=4, caps=False)
        for k in range(1, 6):
            y = k * 3.6
            r = 1.6 * (1 - y / 22.0)
            qbox(g, (0, top + y, 0), (2 * r + 0.2, 0.14, 2 * r + 0.2), "steel_dark", "metal", "xXzZyY")
        g.sphere((0, top + 22.3, 0), 0.45, "glow_red", 0, "glow", rings=4, segs=8)
    if emblem_y is not None:   # the gear of the Directorate on the front
        w0, d0 = next((w, d) for w, d, y0, y1 in steps if y0 <= emblem_y <= y1)
        c = v3(0, emblem_y, d0 / 2 + 0.5)
        g.lathe(c, (0, 0, 1), [(4.4, 0.0), (4.4, 0.3)], "red_dark", 0, "metal", sides=24)
        for k in range(12):
            a = 2 * math.pi * k / 12
            qbox(g, c + v3(math.cos(a) * 3.3, math.sin(a) * 3.3, 0.4), (0.9, 0.9, 0.3), "gold", "metal", "ZxXyY", rot=euler_deg(0, 0,
                                                                                                                math.degrees(a)))
        g.lathe(c + v3(0, 0, 0.3), (0, 0, 1), [(3.0, 0.0), (3.0, 0.2), (1.7, 0.2), (1.7, 0.0)], "gold", 0, "metal", sides=24, crease=20,
                caps=False)
        g.lathe(c + v3(0, 0, 0.3), (0, 0, 1), [(0.8, 0.0), (0.8, 0.25)], "gold", 0, "metal", sides=12)
    add(name, g)


def spire(g, x, z, y0, r, h, col="verdigris", sides=8):
    g.lathe((x, y0, z), (0, 1, 0), [(r * 1.12, 0.0), (r * 0.72, h * 0.16), (r * 0.36, h * 0.5), (0.0, h)], col, 0, "stone", sides=sides,
            smooth=False, caps=False)
    g.tube((x, y0 + h * 0.96, z), (x, y0 + h * 1.08, z), 0.08, 0.05, "gold_dark", 0, "metal", sides=4)


def clock_face(g, x, y, r, lit):
    """A round clock on a wall frame, ten past ten: milk glass with a lamp behind it, or a painted board."""
    g.lathe((x, y, 0.02), (0, 0, 1), [(r * 1.13, 0.0), (r * 1.13, 0.2), (r, 0.2), (r, 0.1)], "iron", 0, "metal", sides=20, caps=False,
            crease=40)
    g.lathe((x, y, 0.02), (0, 0, 1), [(r, 0.0), (r, 0.1)], "glow_white" if lit else "cream", 0, "glow" if lit else "stone", sides=20)
    for k in range(12):
        a = k * math.pi / 6
        ln = r * (0.3 if k % 3 == 0 else 0.17)
        qbox(g, (x + math.sin(a) * (r * 0.93 - ln / 2), y + math.cos(a) * (r * 0.93 - ln / 2), 0.14), (r * (0.11 if k % 3 == 0 else 0.075), ln, 0.02),
             "black", "stone", "Z", rot=euler_deg(0, 0, -math.degrees(a)))
    for deg, ln, t in ((305.0, r * 0.52, r * 0.13), (60.0, r * 0.8, r * 0.09)):
        a = math.radians(deg)
        qbox(g, (x + math.sin(a) * ln * 0.42, y + math.cos(a) * ln * 0.42, 0.17), (t, ln, 0.02), "black", "stone", "Z", rot=euler_deg(0, 0, -deg))


def belfry(g, rng, x, z, w, h, wall, trim, clock=True):
    """A square church tower with louvred openings under the top and a clock on its front."""
    g.push(None, (x, 0, z))
    walls(g, w, w, 0.0, h, wall)
    for y in (h * 0.36, h * 0.66):
        qbox(g, (0, y, 0), (w + 0.4, 0.4, w + 0.4), trim, "stone", "xXzZyY")
    qbox(g, (0, h, 0), (w + 0.8, 0.6, w + 0.8), trim, "stone")
    for fi, (o, r, n, width) in enumerate(faces(w, w)):
        if fi == 1:
            continue
        with frame(g, o, r, n):
            g.poly(P.opening(width / 2, h * 0.72, w * 0.36, h * 0.2, w * 0.18, 6, z=0.04), "black", 0, "stone")
            g.poly(P.opening(width / 2, h * 0.44, w * 0.2, h * 0.14, w * 0.1, 6, z=0.04), "window", 0, "metal")
            if clock:
                clock_face(g, width / 2, h * 0.62, w * 0.22, fi == 0)
    g.pop()


def nave(g, rng, w, d, h, rh, wall, trim, rcol, z=0.0, lit=0.25, buttress=True):
    """The long house of a church: ridge along z, tall pointed windows between buttresses."""
    g.push(None, (0, 0, z))
    walls(g, w, d, 0.0, h, wall)
    g.push(euler_deg(0, 90, 0), (0, 0, 0))
    ridge_roof(g, d, w, h, rh, rcol, wall)
    g.pop()
    m = max(3, int(d / 4.4))
    for o, r, n, width in faces(w, d)[2:]:
        with frame(g, o, r, n):
            for k in range(m):
                x = (k + 0.5) * width / m
                on = rng.random() < lit
                g.poly(P.opening(x, 2.0, 1.5, h - 3.2, 0.75, 6, z=0.04), "glow_orange" if on else "window", 0, "glow" if on else "metal")
                if buttress:
                    qbox(g, (k * width / m, h * 0.42, 0.5), (0.7, h * 0.84, 1.0), trim, "stone", "ZxXY")
    g.pop()


def church(name, seed, wall="plaster", trim="concrete_light", rcol="roof_red", tower=26.0, sp=16.0):
    rng = random.Random(seed)
    g = Geo()
    nave(g, rng, 11.0, 24.0, 9.0, 6.0, wall, trim, rcol, z=-6.0)
    belfry(g, rng, 0.0, 9.0, 6.4, tower, wall, trim)
    spire(g, 0.0, 9.0, tower + 0.3, 4.2, sp)
    with frame(g, (-3.2, 0, 12.2), (1, 0, 0), (0, 0, 1)):
        g.poly(P.opening(3.2, 0.0, 2.2, 4.4, 1.1, 6, z=0.05), "wood_dark", 0, "cloth")
    add(name, g)


def cathedral():
    """Twin towers with tall spires, a rose window, flying buttresses, a slender crossing turret."""
    rng = random.Random(31)
    g = Geo()
    nave(g, rng, 14.0, 52.0, 22.0, 11.0, "ashlar", "concrete_light", "slate", z=-14.0, lit=0.5, buttress=False)
    for sx in (-1, 1):
        g.push(None, (sx * 11.5, 0, -14.0))
        walls(g, 9.0, 50.0, 0.0, 11.0, "ashlar")
        g._oriented([(sx * 4.8, 10.8, -25.2), (sx * 4.8, 10.8, 25.2), (-sx * 4.5, 15.0, 25.2), (-sx * 4.5, 15.0, -25.2)],
                    v3(sx * 4, 9, 0), "slate", 0, "stone")
        g.pop()
        for k in range(7):
            z = -36.0 + k * 7.2
            qbox(g, (sx * 16.6, 7.5, z), (1.6, 15.0, 1.2), "ashlar", "stone", "xXzZY")
            g.tube((sx * 16.4, 14.6, z), (sx * 7.0, 19.0, z), 0.5, 0.5, "concrete_light", 0, "stone", sides=4, caps=False)
            g.cone((sx * 16.6, 15.0, z), (sx * 16.6, 18.4, z), 0.9, "verdigris", 0, "stone", sides=4)
        belfry(g, rng, sx * 9.6, 16.0, 9.6, 44.0, "ashlar", "concrete_light", clock=sx > 0)
        spire(g, sx * 9.6, 16.0, 44.3, 6.2, 30.0)
        for cx in (-1, 1):
            for cz in (-1, 1):
                g.cone((sx * 9.6 + cx * 4.4, 44.3, 16.0 + cz * 4.4), (sx * 9.6 + cx * 4.4, 52.0, 16.0 + cz * 4.4), 0.9, "verdigris", 0,
                       "stone", sides=6)
    with frame(g, (-7.0, 0, 12.2), (1, 0, 0), (0, 0, 1)):
        g.lathe((7.0, 18.0, 0.0), (0, 0, 1), [(3.9, 0.0), (3.9, 0.3), (3.3, 0.3), (3.3, 0.0)], "concrete_light", 0, "stone", sides=20,
                crease=20, caps=False)
        g.lathe((7.0, 18.0, 0.0), (0, 0, 1), [(3.3, 0.0), (3.3, 0.1)], "glow_orange", 0, "glow", sides=20)
        for k in range(8):
            a = math.pi * k / 8
            qbox(g, (7.0, 18.0, 0.16), (6.6, 0.24, 0.1), "concrete_light", "stone", "Z", rot=euler_deg(0, 0, math.degrees(a)))
        g.poly(P.opening(7.0, 0.0, 4.4, 8.4, 2.2, 6, z=0.05), "wood_dark", 0, "cloth")
        g.poly(P.opening(7.0, 0.0, 6.0, 9.6, 3.0, 6, z=0.02), "concrete_light", 0, "stone")
    spire(g, 0.0, -14.0, 32.0, 1.8, 18.0)
    add("land_cathedral", g)


def dome():
    """The old parliament: a columned portico, wings, a drum and a big green dome with a lantern."""
    rng = random.Random(32)
    g = Geo()
    W, D, H = 58.0, 24.0, 17.0
    walls(g, W, D, 0.0, H, "ashlar")
    qbox(g, (0, H, 0), (W + 1.4, 1.0, D + 1.4), "concrete_light", "stone")
    qbox(g, (0, H + 1.1, 0), (W + 0.2, 1.4, D + 0.2), "ashlar", "stone", "xXzZY")
    for fi, (o, r, n, width) in enumerate(faces(W, D)):
        if fi == 1:
            continue
        m = int(width / 4.4)
        with frame(g, o, r, n):
            qbox(g, (width / 2, 5.4, 0.2), (width, 0.6, 0.4), "concrete_light", "stone", "ZyY")
            for k in range(m):
                x = (k + 0.5) * width / m
                win(g, rng, x, 1.4, 1.8, 2.8, 0.35, "concrete_light", "white", False)
                win(g, rng, x, 7.2, 1.8, 3.6, 0.35, "concrete_light", "white", False)
                win(g, rng, x, 12.6, 1.8, 2.2, 0.2, "concrete_light", "white", False)
    qbox(g, (0, 1.2, 15.0), (24.0, 2.4, 7.0), "granite", "stone", "ZYxX")
    for k in range(8):
        x = -10.5 + k * 3.0
        g.lathe((x, 2.4, 17.2), (0, 1, 0), [(0.9, 0.0), (0.72, 0.5), (0.62, 12.2), (0.95, 12.9)], "marble", 0, "stone", sides=10, caps=False,
                crease=30)
    qbox(g, (0, 16.2, 15.2), (24.4, 1.8, 6.6), "concrete_light", "stone")
    g._oriented([(-12.4, 17.1, 18.6), (12.4, 17.1, 18.6), (0, 21.4, 18.6)], v3(0, 0, 1), "ashlar", 0, "stone")
    for s in (-1, 1):
        g._oriented([(s * 12.8, 17.0, 18.9), (0, 21.7, 18.9), (0, 21.7, 6.0), (s * 12.8, 17.0, 6.0)], v3(s * 4.4, 12, 0), "verdigris", 0, "metal")
    g.lathe((0, H + 1.8, 0), (0, 1, 0), [(11.6, 0.0), (11.6, 1.6), (10.4, 1.6), (10.4, 9.0), (11.2, 9.4), (11.2, 10.0)], "ashlar", 0, "stone",
            sides=24, crease=25, caps=False, colors=["concrete_light", "concrete_light", "ashlar", "concrete_light", "concrete_light"])
    for k in range(16):
        a = 2 * math.pi * k / 16
        d = v3(math.sin(a), 0, math.cos(a))
        with frame(g, d * 10.42 + v3(0, H + 1.8, 0), (d[2], 0, -d[0]), d):
            on = rng.random() < 0.5
            g.poly(P.opening(0.0, 3.0, 1.6, 4.6, 0.8, 5, z=0.05), "glow_yellow" if on else "window", 0, "glow" if on else "metal")
    prof = [(10.8 * math.cos(math.radians(a)), 10.8 * 1.12 * math.sin(math.radians(a))) for a in (0, 14, 28, 42, 55, 67, 78)]
    g.lathe((0, H + 11.8, 0), (0, 1, 0), prof, "verdigris", 0, "metal", sides=24, caps=False)
    g.lathe((0, H + 23.4, 0), (0, 1, 0), [(2.4, 0.0), (2.4, 0.5), (1.8, 0.5), (1.8, 3.6), (2.2, 3.9), (1.2, 5.6), (0.2, 6.6), (0.1, 10.0)],
            "ashlar", 0, "stone", sides=12, crease=25, caps=False,
            colors=["concrete_light", "concrete_light", "ashlar", "concrete_light", "verdigris", "verdigris", "gold_dark"])
    add("land_dome", g)


def town_hall():
    """A town hall with a clock tower and a steep roof."""
    rng = random.Random(33)
    g = Geo()
    walls(g, 30.0, 14.0, 0.0, 14.0, "brick")
    qbox(g, (0, 14.0, 0), (30.8, 0.6, 14.8), "concrete_light", "stone")
    yz = ridge_roof(g, 30.0, 14.0, 14.2, 8.0, "verdigris", "brick")
    with frame(g, (-15.0, 0, 7.0), (1, 0, 0), (0, 0, 1)):
        for f in range(3):
            for k in range(8):
                if 3 <= k <= 4:
                    continue
                win(g, rng, 1.9 + k * 3.74, 1.4 + f * 4.4, 1.6, 2.6, 0.3, "concrete_light", "white", False)
    for x in (-9.5, 9.5):
        dormer(g, rng, x, yz(4.4) - 0.2, 4.4, 2.4, 2.2, 2.4, "brick", "verdigris", "concrete_light", 0.4)
    belfry(g, rng, 0.0, 5.0, 7.6, 38.0, "brick", "concrete_light")
    spire(g, 0.0, 5.0, 38.3, 5.0, 14.0)
    add("land_townhall", g)


def castle():
    """A ruined fortress on its rock, for the hills above Blackwater."""
    rng = random.Random(34)
    g = Geo()
    n = 22
    ring = []
    for k in range(n):
        a = 2 * math.pi * k / n
        ring.append((math.cos(a) * 46 * rng.uniform(0.86, 1.12), math.sin(a) * 34 * rng.uniform(0.86, 1.12)))
    levels = [(1.0, 0.0), (0.8, 10.0), (0.66, 22.0), (0.52, 27.0)]
    pts = [[v3(x * s + rng.uniform(-2.4, 2.4), y + rng.uniform(-2.0, 2.0) * (y > 0), z * s + rng.uniform(-2.4, 2.4)) for x, z in ring]
           for s, y in levels]
    for a, b in zip(pts[:-1], pts[1:]):
        for k in range(n):
            j = (k + 1) % n
            out = (a[k] + a[j]) / 2
            out[1] = 6.0
            g._oriented([a[k], a[j], b[j]], out, "rock", 0, "stone")
            g._oriented([a[k], b[j], b[k]], out, "rock", 0, "stone")
    c = v3(0, 27.5, 0)
    for k in range(n):
        g._oriented([pts[-1][k], pts[-1][(k + 1) % n], c], v3(0, 1, 0), "leaf_dark", 0, "cloth")
    g.push(None, (0, 26.0, 0))
    for x, z, r, h in ((-15, 6, 4.4, 15), (14, 7, 5.0, 11), (4, -10, 6.0, 24), (-6, -9, 3.6, 9)):
        g.lathe((x, 0, z), (0, 1, 0), [(r * 1.08, 0.0), (r, 2.0), (r, h), (r * 1.12, h + 0.6), (r * 1.12, h + 1.6)], "masonry", 0, "stone",
                sides=12, crease=30, caps=False)
        for k in range(8):
            a = 2 * math.pi * k / 8
            qbox(g, (x + math.cos(a) * r, h + 2.2, z + math.sin(a) * r), (1.2, 1.4, 1.2), "masonry", "stone",
                 rot=euler_deg(0, -math.degrees(a), 0))
        g.poly([v3(x + math.cos(2 * math.pi * k / 12) * r, h + 1.0, z - math.sin(2 * math.pi * k / 12) * r) for k in range(12)], "black", 0,
               "stone")
    for (x0, z0), (x1, z1), h in (((-15, 6), (14, 7), 8.0), ((14, 7), (4, -10), 9.0), ((-6, -9), (-15, 6), 6.0)):
        P.beam(g, (x0, h / 2, z0), (x1, h / 2, z1), 1.6, h, "masonry", "stone")
    P.qbox(g, (0, 6.0, -4.0), (13.0, 12.0, 9.0), "masonry", "stone", "xXzZ")
    g._oriented([(-6.5, 12.0, 0.5), (-6.5, 18.0, -4.0), (-6.5, 12.0, -8.5)], v3(-1, 0, 0), "masonry", 0, "stone")
    g._oriented([(-6.5, 12.0, 0.5), (-6.5, 18.0, -4.0), (-6.5, 12.0, -8.5)], v3(1, 0, 0), "masonry", 0, "stone")
    with frame(g, (-6.5, 0, 0.5), (1, 0, 0), (0, 0, 1)):
        for k in range(4):
            g.poly(P.opening(1.8 + k * 3.1, 6.0, 1.2, 3.4, 0.6, 5, z=0.05), "black", 0, "stone")
    g.pop()
    add("land_castle", g)


def cliff(name, w, h, d, seed, steps=5):
    """A face of a quarry: benches cut into broken rock, rubble at the foot of every one, and the hillside running back
    behind the top edge."""
    rng = random.Random(seed)
    g = Geo()
    nx = int(w / 2.3)

    def blocks():
        """Where the rock broke: every block stands a little further out or back and is a little higher or lower."""
        out, x = [], -w / 2 - 2.0
        while x < w / 2 + 2.0:
            x += rng.uniform(2.6, 9.0)
            out.append((x, rng.uniform(-1.3, 1.3), rng.uniform(-1.5, 0.7), rng.uniform(-0.12, 0.12)))
        return out

    prof = []                                       # (height, depth, row of which bench, how much of the block's offset, what)
    bh = h / steps
    z = 0.0
    for k in range(steps):
        y = k * bh
        low = rng.uniform(0.9, 2.2)
        prof += [(y - (1.0 if k == 0 else 0.0), z + rng.uniform(1.6, 2.6), k, 0.25, "ledge"), (y + low, z + 0.2, k, 0.8, "heap"),
                 (y + bh * 0.52, z - 0.4, k, 1.0, "face"), (y + bh * 0.82, z - 0.7, k, 1.05, "face"), (y + bh, z - 1.3, k, 0.8, "face")]
        z -= rng.uniform(4.0, 7.0)
    prof += [(h + 1.2, z - 2.0, steps - 1, 0.2, "top"), (h + 6.0, z - d * 0.75, steps - 1, 0.0, "top")]
    cuts = [blocks() for _ in range(steps)]
    rows = []
    for yy, zz, k, share, what in prof:
        row = []
        for i in range(nx + 1):
            x = -w / 2 + w * i / nx
            f = abs(2 * i / nx - 1)
            turn = f ** 7                           # the ends turn back into the hill
            _, dz, dy, lean = next(c for c in cuts[k] if x < c[0])
            hill = (0.72 + 0.28 * math.sin(math.pi * (0.12 + 0.76 * i / nx))) * (1 - 0.8 * turn)
            jig = 0.0 if what == "top" else 1.0
            px = x + rng.uniform(-0.7, 0.7) * (0 < i < nx)
            py = yy if yy < 0 else yy * hill + (dy * share if what == "face" else 0.0) + rng.uniform(-0.45, 0.45) * jig
            pz = (zz + dz * share + lean * (yy - k * bh) * share + rng.uniform(-0.4, 0.4)) * (1 - turn) - (d + 9.0) * turn
            row.append(v3(px, py, pz))
        rows.append((row, what))
    for (a, _), (b, what) in zip(rows[:-1], rows[1:]):
        c, m = ("leaf_dark", "cloth") if what == "top" else ("rock", "stone")
        for i in range(nx):
            if rng.random() < 0.5:
                tris = ([a[i], a[i + 1], b[i + 1]], [a[i], b[i + 1], b[i]])
            else:
                tris = ([a[i], a[i + 1], b[i]], [a[i + 1], b[i + 1], b[i]])
            for t in tris:
                g._oriented(t, v3(0, 0.6, 1), c, 0, m)
    for _ in range(int(w / 5)):                      # what came down lies at the foot
        r = rng.uniform(0.35, 1.0) if rng.random() < 0.75 else rng.uniform(1.0, 1.7)
        P.rock_smooth(g, (rng.uniform(-0.4, 0.4) * w, r * 0.22, rng.uniform(1.6, 3.8)), r, "rock", rng, flat=rng.uniform(0.6, 0.85))
    add(name, g)


# ---------------------------------------------------------------------------
# along the roads that leave the map
# ---------------------------------------------------------------------------

def road_lamp():
    g = Geo()
    g.tube((0, 0, 0), (0, 5.0, 0), 0.09, 0.06, "black", 0, "metal", sides=5, caps=False)
    g.lathe((0, 0, 0), (0, 1, 0), [(0.2, 0.0), (0.12, 0.8)], "black", 0, "metal", sides=6, caps=False)
    g.tube((0, 4.9, 0), (0, 5.2, 0.9), 0.05, 0.04, "black", 0, "metal", sides=4, caps=False)
    g.lathe((0, 5.0, 0.95), (0, 1, 0), [(0.34, 0.0), (0.1, 0.26)], "black", 0, "metal", sides=8, caps=False)
    g.sphere((0, 4.98, 0.95), 0.2, "glow_yellow", 0, "glow", rings=3, segs=6)
    add("road_lamp", g)


def telegraph_pole():
    g = Geo()
    g.tube((0, 0, 0), (0, 8.4, 0), 0.15, 0.1, "bark", 0, "cloth", sides=6)
    for y in (7.9, 7.3):
        P.beam(g, (-1.0, y, 0.1), (1.0, y, 0.1), 0.1, 0.12, "wood_dark", "cloth")
        for x in (-0.9, -0.5, 0.5, 0.9):
            g.tube((x, y + 0.06, 0.1), (x, y + 0.24, 0.1), 0.045, 0.03, "white", 0, "stone", sides=5)
    add("road_pole", g)


def garden_wall():
    g = Geo()
    qbox(g, (0, 0.8, 0), (8.0, 1.6, 0.3), "brick", "stone", "zZ")
    qbox(g, (0, 1.66, 0), (8.1, 0.14, 0.46), "concrete_dark", "stone")
    for x in (-4.0, 0.0, 4.0):
        qbox(g, (x, 0.95, 0), (0.5, 1.9, 0.5), "brick", "stone", "xXzZ")
        qbox(g, (x, 1.96, 0), (0.64, 0.14, 0.64), "concrete_dark", "stone")
    add("road_wall", g)


def board_fence():
    rng = random.Random(3)
    g = Geo()
    for k in range(20):
        h = 1.7 + rng.uniform(-0.1, 0.1)
        qbox(g, (-3.9 + k * 0.41, h / 2, rng.uniform(-0.01, 0.01)), (0.36, h, 0.05), rng.choice(["wood", "wood_dark", "brown_dark"]),
             "cloth", "zZY")
    for y in (0.5, 1.3):
        qbox(g, (0, y, -0.06), (8.2, 0.12, 0.08), "wood_dark", "cloth", "zYy")
    add("road_fence", g)


def build_all(out_dir=None):
    """The models stand far off: round parts keep exactly the few sides they are given."""
    with P.polygonal():
        _build(out_dir)


def _build(out_dir):
    if out_dir:
        P.OUT = out_dir
    NODES.clear()
    first = {   # name: arguments of city()
        "a": dict(w=14, d=12, floors=5, wall="stucco_cream", trim="concrete_light", roof="mansard", rcol="slate", hoods=True,
                  balc={"cols": (1, 3), "floors": (2, 3)}),
        "b": dict(w=12, d=12, floors=6, wall="brick", trim="concrete_light", roof="flat", sash="cream", ground="concrete_dark"),
        "c": dict(w=17, d=12, floors=4, wall="stucco_grey", trim="concrete_light", roof="hip", rcol="roof_red", bay=1, hoods=True),
        "d": dict(w=11, d=12, floors=5, wall="stucco_rose", trim="plaster", roof="gable", rcol="roof_red", gable=6.0),
        "e": dict(w=19, d=12, floors=5, wall="stucco_ochre", trim="concrete_light", roof="mansard", rcol="slate", bay=5, sash="wood_dark",
                  balc={"cols": (1, 2), "floors": (1, 2, 3)}),
        "f": dict(w=16, d=12, floors=6, wall="stucco_blue", trim="concrete", roof="flat", sash="gunmetal", ww=2.0, wh=1.6, bands=True),
        "g": dict(w=13, d=12, floors=5, wall="brick_dark", trim="concrete_dark", roof="gable", rcol="slate", sash="wood_dark",
                  ground="concrete_dark", balc={"cols": (2,), "floors": (2, 3, 4)}),
        "h": dict(w=15, d=12, floors=4, wall="stucco_umber", trim="plaster", roof="mansard", rcol="roof_dark", gable=5.0),
    }
    for k, (key, a) in enumerate(first.items()):
        city(f"city_{key}", seed=100 + k, **a)
        city(f"cityfar_{key}", seed=200 + k, near=False, **{**a, "floors": a["floors"] + k % 3, "balc": None})
    house("house_a", 9, 8, 2, "stucco_cream", "white", 301, "roof_red", shutters="dark_green")
    house("house_b", 8, 9, 2, "brick", "concrete_light", 302, "slate", turned=True)
    house("house_c", 11, 8, 1, "plaster", "plaster_dark", 303, "roof_red", porch=True, sash="wood_dark")
    house("house_d", 9, 9, 3, "stucco_rose", "concrete_light", 304, "roof_dark", turned=True, shutters="brown_dark")
    house("house_e", 10, 8, 2, "stucco_grey", "concrete_light", 305, "roof_dark", porch=True)
    barn()
    gabled_hall("hall_a", 36, 20, 12, "brick", 401, 6)
    gabled_hall("hall_b", 26, 16, 10, "brick_dark", 402, 5, lantern=False, rcol="slate")
    sawtooth_hall("hall_c", 38, 24, 8, 4, "brick", 403)
    mill("hall_d", 34, 15, 5, "brick_dark", 404)
    mill("hall_e", 26, 14, 4, "concrete_stain", 405, tank=False)
    store("hall_f", 30, 13, 6, "brick_dark", 406)
    stack("stack_a", 1.9, 42.0)
    stack("stack_b", 2.5, 58.0, "brick")
    stack("stack_c", 2.9, 66.0, "concrete_stain", "concrete_dark")
    gasholder()
    cooling_tower()
    water_tower()
    silos()
    conveyor()
    furnace_far()
    headframe()
    dock_crane()
    tall("tall_a", [(30, 18, 0, 34)], "stucco_grey", "concrete_light", 501)
    tall("tall_b", [(24, 18, 0, 30), (16, 14, 30, 44)], "stucco_ochre", "concrete_light", 502)
    tall("tall_c", [(40, 18, 0, 26), (18, 16, 26, 36)], "brick_dark", "concrete_dark", 503)
    tall("tall_d", [(20, 18, 0, 40)], "concrete_stain", "concrete_light", 504, strips=True, crown="mast")
    tall("tower_a", [(34, 30, 0, 26), (22, 20, 26, 54), (14, 13, 54, 70)], "ashlar", "concrete_light", 505, strips=True, crown="spire",
         emblem_y=46.0, lit=0.3)
    tall("tower_b", [(26, 24, 0, 18), (18, 17, 18, 60), (12, 12, 60, 66)], "granite", "concrete_dark", 506, strips=True, crown="mast",
         lit=0.3)
    church("church_a", 601)
    church("church_b", 602, "ashlar", "concrete_dark", "slate", 22.0, 12.0)
    church("church_c", 603, "brick", "concrete_light", "slate", 32.0, 20.0)
    cathedral()
    dome()
    town_hall()
    castle()
    cliff("cliff_a", 70.0, 26.0, 26.0, 701)
    cliff("cliff_b", 54.0, 18.0, 22.0, 702, steps=4)
    cliff("cliff_c", 84.0, 34.0, 30.0, 703, steps=6)
    road_lamp()
    telegraph_pole()
    garden_wall()
    board_fence()
    P.write_nodes("backdrop", NODES)
    tris = {n: sum(len(a[0]) // 3 for a in g.arrays().values()) for n, g, _, _ in NODES}
    print("backdrop:", len(NODES), "models,", sum(tris.values()), "triangles;", ", ".join(f"{n} {t}" for n, t in tris.items()))


if __name__ == "__main__":
    import os
    build_all(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "models"))
