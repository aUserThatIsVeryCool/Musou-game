"""Trees, firs, bushes and hedges, and the pictures of leaves they are made of.

  python3 -I tools/gen_plants.py pictures <folder with the unpacked leaf scans>
      Composes twigs, ivy, grass and weeds from scanned leaves (ambientCG, CC0; see credits) into one sheet,
      assets/textures/plants/leaves.webp, and photographs every tree of this file from the side for the ones that stand
      far away, assets/textures/plants/trees.webp. Only needed when a plant changes; the pictures are in the repository.
  build_all(out_dir)   (tools/build_assets.py props)
      Writes the models: a trunk with branches that have grown towards the light (space colonisation: branches reach for
      points spread through the crown and share them out), and leaves on cards. The colours of a leaf card's corners mean:
      r how far it swings in the wind, g its own beat, b how much light reaches it, a how yellow it is.
"""
import math
import os
import random
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from glb import GLTF, Geo, normalize, pal_uv, v3  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PICTURES = os.path.join(ROOT, "assets", "textures", "plants")

# the sheet of leaves: 4 x 4 pictures
CELLS = ["twig_a", "twig_b", "twig_c", "oak", "yellow", "brown", "hedge", "bare", "fir", "turf", "ivy_a", "ivy_b",
         "grass", "straw", "weed", "nettle"]
# the sheet of whole trees: 4 x 2 pictures, each a square of the metres given in FAR (scripts/world/plants.gd has the same)
TREES = ["tree", "tree_b", "tree_c", "poplar", "tree_yellow", "tree_dead", "pine_a", "pine_b"]


def cell_uv(name):
    i = CELLS.index(name)
    return (i % 4) / 4.0, (i // 4) / 4.0


# ---------------------------------------------------------------------------
# growing a tree
# ---------------------------------------------------------------------------

class Tree:
    """Wood as chains of points with a radius, and leaf cards."""

    def __init__(self, seed):
        self.rng = np.random.default_rng(seed)
        self.pos, self.par, self.rad = [], [], []
        self.cards = []          # (base, axis, normal, width, height, cell, light, yellow)
        self.chains = []

    def trunk(self, h, lean, wobble=0.03, step=0.35):
        n = max(2, int(h / step))
        p = v3(0, -0.1, 0)
        d = normalize(v3(lean[0], 1, lean[1]))
        self.pos.append(p)
        self.par.append(-1)
        for _ in range(n):
            d = normalize(d + v3(*self.rng.normal(0, wobble, 3)) + v3(0, 0.05, 0))
            p = p + d * ((h + 0.1) / n)
            self.pos.append(p)
            self.par.append(len(self.pos) - 2)

    def colonise(self, centre, radii, count, step=0.34, reach=2.6, kill=0.62, lift=0.12, rough=0.18, bottom=-1.0, rounds=70):
        """Branches grow from the wood there is towards `count` points in an ellipsoid (dense near its skin)."""
        r = self.rng
        pts = []
        while len(pts) < count:
            u = normalize(r.normal(0, 1, 3))
            if u[1] < bottom:
                continue
            f = 0.3 + 0.7 * r.random() ** 0.55
            lump = 1.0 + 0.14 * math.sin(3 * math.atan2(u[2], u[0]) + 4 * u[1] + centre[1])   # not a perfect egg
            pts.append(v3(*centre) + u * v3(*radii) * f * lump)
        pts = np.array(pts)
        first = max(0, len(self.pos) - 3)
        for _ in range(rounds):
            if not len(pts):
                break
            nodes = np.array(self.pos)
            d = np.linalg.norm(pts[:, None, :] - nodes[None, first:, :], axis=2)
            near = d.argmin(1)
            dist = d[np.arange(len(pts)), near]
            pull = {}
            for i in np.nonzero(dist < reach)[0]:
                pull.setdefault(int(near[i]) + first, []).append(pts[i])
            if not pull:   # nothing in reach: the leader goes on up
                j = len(self.pos) - 1
                pull = {j: [v3(*centre)]}
            grown = 0
            for j, ps in pull.items():
                q = self.pos[j]
                d1 = normalize(sum(normalize(p - q) for p in ps) + v3(0, lift, 0) + r.normal(0, rough, 3))
                new = q + d1 * step
                if any(np.linalg.norm(new - self.pos[k]) < step * 0.45 for k in range(max(0, len(self.pos) - 60), len(self.pos))):
                    continue
                self.pos.append(new)
                self.par.append(j)
                grown += 1
            if not grown:
                break
            nodes = np.array(self.pos[-grown:])
            keep = np.linalg.norm(pts[:, None, :] - nodes[None], axis=2).min(1) > kill
            pts = pts[keep]

    def thicken(self, r_trunk, tip=0.011, power=2.35):
        n = len(self.pos)
        kids = [[] for _ in range(n)]
        for i in range(1, n):
            kids[self.par[i]].append(i)
        s = [0.0] * n
        for i in range(n - 1, -1, -1):
            s[i] = tip ** power if not kids[i] else sum(s[k] for k in kids[i])
        rad = np.array([x ** (1 / power) for x in s])
        k = r_trunk / rad[0]
        # the tips keep their size, the trunk gets the one asked for
        f = np.clip((np.log(rad) - math.log(tip)) / max(1e-6, math.log(rad[0]) - math.log(tip)), 0, 1)
        self.rad = rad * (1 + (k - 1) * f)
        self.kids = kids
        todo = [(0, None)]
        while todo:
            i, start = todo.pop()
            chain = [start, i] if start is not None else [i]
            while kids[i]:
                ks = sorted(kids[i], key=lambda q: -self.rad[q])
                for q in ks[1:]:
                    todo.append((q, i))
                i = ks[0]
                chain.append(i)
            self.chains.append(chain)

    # -- leaves --
    def card(self, base, axis, normal, w, h, cell, light=1.0, yellow=0.0):
        axis = normalize(axis)
        n = normal - axis * np.dot(normal, axis)
        if np.linalg.norm(n) < 1e-3:
            n = np.cross(axis, v3(1, 0, 0))
        self.cards.append((v3(*base), axis, normalize(n), w, h, cell, light, yellow))

    def leaves(self, centre, radii, cells, size, per_tip=1, inner=0.35, droop=0.15, yellow=0.12, thin=0.035):
        r = self.rng
        c = v3(*centre)

        def one(i, s):
            p = self.pos[i]
            d = normalize(p - self.pos[self.par[i]]) if self.par[i] >= 0 else v3(0, 1, 0)
            out = (p - c) / v3(*radii)
            k = float(np.linalg.norm(out))
            o = normalize(p - c + v3(0, 0.3, 0))
            ax = d * 0.7 + o * 0.45 + r.normal(0, 0.32, 3) + v3(0, -droop, 0)
            nn = o * 0.8 + v3(0, 0.45, 0) + r.normal(0, 0.5, 3)
            light = min(1.0, max(0.3, 0.32 + 0.62 * k ** 1.6 + 0.16 * out[1]))
            sz = s * r.uniform(0.8, 1.2)
            self.card(p - normalize(ax) * sz * 0.14, ax, nn, sz, sz, cells[r.integers(len(cells))], light,
                      min(1.0, max(0.0, r.normal(yellow, 0.12))))
        for i in range(1, len(self.pos)):
            if not self.kids[i]:
                for _ in range(per_tip):
                    one(i, size)
            elif self.rad[i] < thin and r.random() < inner:
                one(i, size * 0.9)

    # -- writing --
    def wood(self, g, color="bark", min_len=0.0, sides=(9, 6, 4, 3), keep=0.0, root=1.0):
        for chain in self.chains:
            pts = [self.pos[i] for i in chain]
            rad = [float(self.rad[i]) for i in chain]
            if len(chain) > 1 and chain[0] != 0:
                rad[0] = min(rad[0], rad[1] * 1.25)     # a side branch starts at its own width
            if rad[min(1, len(rad) - 1)] < keep:
                continue
            # fewer points where the branch runs straight
            idx = [0]
            for i in range(1, len(pts) - 1):
                a, b = pts[idx[-1]], pts[i + 1]
                off = np.linalg.norm(np.cross(b - a, pts[i] - a)) / max(1e-6, np.linalg.norm(b - a))
                if off > 0.045 or i - idx[-1] >= 5:
                    idx.append(i)
            idx.append(len(pts) - 1)
            pts, rad = [pts[i] for i in idx], [rad[i] for i in idx]
            if chain[0] == 0:                            # the foot of the trunk spreads into its roots
                pts = [pts[0], pts[0] + (pts[1] - pts[0]) * 0.18, pts[0] + (pts[1] - pts[0]) * 0.5] + pts[1:]
                rad = [rad[0] * (1 + 0.95 * root), rad[0] * (1 + 0.3 * root), rad[0] * (1 + 0.08 * root)] + rad[1:]
            m = max(rad)
            n = sides[0] if m > 0.12 else sides[1] if m > 0.05 else sides[2] if m > 0.022 else sides[3]
            tube(g, pts, rad, n, color, lobes=0.28 * root if chain[0] == 0 else 0.0)

    def write_cards(self, g):
        pos, nrm, uv, col = [], [], [], []
        c = self.crown
        for base, ax, n, w, h, cell, light, yellow in self.cards:
            side = np.cross(ax, n)
            u0, v0 = cell_uv(cell)
            e = 0.0025
            beat = (base[0] * 0.37 + base[2] * 0.53 + base[1] * 0.21) % 1.0
            rows = []
            for j, t in enumerate((0.0, 1.0)):
                row = []
                for i, s in enumerate((-0.5, 0.0, 0.5)):
                    fold = -0.16 * w * abs(s) * 2 - 0.1 * h * t * t
                    p = base + ax * h * t + side * w * s + n * fold
                    q = normalize(normalize(p - c + v3(0, 0.25, 0)) + n * 0.45)
                    row.append((p, q, (u0 + e + (s + 0.5) * (0.25 - 2 * e), v0 + e + (1 - t) * (0.25 - 2 * e)),
                                (t * 0.8 + 0.1, beat, light * (0.82 + 0.18 * t), yellow)))
                rows.append(row)
            for i in range(2):
                a, b, cc, d = rows[0][i], rows[0][i + 1], rows[1][i + 1], rows[1][i]
                for k in (a, b, cc, a, cc, d):
                    pos.append(k[0])
                    nrm.append(k[1])
                    uv.append(k[2])
                    col.append(k[3])
        if not pos:
            return {}
        g.add_mesh("leaf", np.array(pos), np.array(nrm), np.array(uv), np.ones((len(pos), 1)))
        return {"leaf": {"COLOR_0": np.array(col, np.float32)}}


def tube(g, pts, rad, sides, color, lobes=0.0):
    n = len(pts)
    u = None
    rings, nr = [], []
    for i in range(n):
        t = normalize(pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)])
        if u is None:
            u = normalize(np.cross(v3(0, 1, 0) if abs(t[1]) < 0.9 else v3(1, 0, 0), t))
        else:
            u = normalize(u - t * np.dot(u, t))
        w = np.cross(t, u)
        dirs = [u * math.cos(2 * math.pi * j / sides) + w * math.sin(2 * math.pi * j / sides) for j in range(sides)]
        k = [1 + lobes * max(0.0, math.cos(5 * 2 * math.pi * j / sides + 0.4)) * max(0.0, 1 - i / 2.0) for j in range(sides)]
        rings.append([pts[i] + d * rad[i] * k[j] for j, d in enumerate(dirs)])
        nr.append(dirs)
    for i in range(n - 1):
        for j in range(sides):
            k = (j + 1) % sides
            a, b, c, d = rings[i][j], rings[i][k], rings[i + 1][k], rings[i + 1][j]
            na, nb, nc, nd = nr[i][j], nr[i][k], nr[i + 1][k], nr[i + 1][j]
            g.tri(a, b, c, color, 0, "stone", normals=(na, nb, nc))
            g.tri(a, c, d, color, 0, "stone", normals=(na, nc, nd))


# ---------------------------------------------------------------------------
# the plants
# ---------------------------------------------------------------------------

def leafy(seed, h, r_trunk, fork, crown, radii, points, cells, size, **kw):
    t = Tree(seed)
    t.crown = v3(crown[0], crown[1] - radii[1] * 0.25, crown[2])
    t.trunk(fork, kw.get("lean", (0.03, 0.02)))
    t.colonise(crown, radii, points, step=kw.get("step", 0.36), reach=kw.get("reach", 2.8), kill=kw.get("kill", 0.7),
               bottom=kw.get("bottom", -0.75), lift=kw.get("lift", 0.12))
    t.thicken(r_trunk, tip=kw.get("tip", 0.012))
    t.leaves(crown, radii, cells, size, kw.get("per_tip", 1), kw.get("inner", 0.3), kw.get("droop", 0.15),
             kw.get("yellow", 0.12))
    t.height = h
    t.color = kw.get("color", "bark")
    t.keep = kw.get("keep", 0.014)
    return t


def fir(seed, h, r_trunk, spread, first, cells=("fir",), gap=0.62, ragged=0.15):
    """A spruce: a straight trunk with whorls of drooping boughs, shorter towards the top."""
    t = Tree(seed)
    r = t.rng
    t.crown = v3(0, h * 0.35, 0)
    p = v3(0, -0.1, 0)
    n = 9
    t.pos, t.par = [p], [-1]
    for i in range(n):
        p = p + v3(r.normal(0, 0.012) * h / 6, (h + 0.1) / n, r.normal(0, 0.012) * h / 6)
        t.pos.append(p)
        t.par.append(i)
    t.kids = [[i + 1] for i in range(n)] + [[]]
    t.rad = np.array([r_trunk * (1 - 0.93 * i / n) for i in range(n + 1)])
    t.chains = [list(range(n + 1))]
    y = first
    turn = 0.0
    while y < h * 0.985:
        f = (y - first) / (h - first)
        length = spread * (1 - f) ** 0.8 * r.uniform(1 - ragged, 1 + ragged) + 0.28
        if y < first + 0.5:
            length *= 0.8
        k = max(3, int(round(4 + 3.0 * (1 - f))))
        turn += 2.4
        for j in range(k):
            if r.random() < 0.06:
                continue
            a = turn + 2 * math.pi * (j + r.uniform(-0.22, 0.22)) / k
            out = v3(math.cos(a), 0, math.sin(a))
            i = min(n - 1, int(y / h * n))
            c = t.pos[i] + (t.pos[i + 1] - t.pos[i]) * (y / h * n - i)
            down = -0.32 * (1 - f) + 0.55 * f ** 2 + r.normal(0, 0.08)
            ax = out + v3(0, down, 0)
            t.card(c + out * 0.02, ax, v3(0, 1, 0) + out * 0.35 + r.normal(0, 0.28, 3), length * 0.92, length, cells[r.integers(len(cells))],
                   min(1.0, 0.5 + 0.4 * f + r.uniform(-0.1, 0.12)), 0.0)
        y += gap * (1 - 0.45 * f) * r.uniform(0.85, 1.15)
    t.height = h
    t.color = "bark"
    t.keep = 0.0
    return t


def bush(seed, h, w, cells, count, size, yellow=0.1):
    t = Tree(seed)
    r = t.rng
    t.crown = v3(0, h * 0.25, 0)
    t.kids = []
    for i in range(count):
        a = 2.39996 * i
        f = math.sqrt((i + 0.5) / count)
        up = 1.0 - 0.75 * f
        d = normalize(v3(math.cos(a) * f, up + 0.15, math.sin(a) * f))
        s = size * r.uniform(0.8, 1.2)
        base = v3(d[0] * w * 0.5, 0, d[2] * w * 0.5) * r.uniform(0.35, 0.72) + v3(0, max(0.0, d[1] * h * r.uniform(0.3, 1.0) - s * 0.45), 0)
        t.card(base, d + v3(0, 0.55, 0) + r.normal(0, 0.25, 3), d + r.normal(0, 0.35, 3), s, s, cells[r.integers(len(cells))],
               min(1.0, 0.45 + 0.5 * base[1] / h + 0.3 * f), min(1, max(0, r.normal(yellow, 0.1))))
    t.height = h
    t.color = None
    return t


def make(name):
    twigs = ("twig_a", "twig_b", "twig_c")
    if name == "tree":            # a park lime
        return leafy(177, 8.6, 0.185, 2.7, (0, 5.7, 0), (2.9, 2.9, 2.9), 480, twigs, 1.3, bottom=-0.6, per_tip=2, inner=0.5)
    if name == "tree_b":          # an old oak, broader than high
        return leafy(23, 9.2, 0.27, 2.3, (0.2, 6.0, 0), (4.1, 3.1, 3.9), 600, ("oak", "oak", "twig_b"), 1.5, bottom=-0.45, yellow=0.2, per_tip=2, inner=0.4)
    if name == "tree_c":          # a clipped street tree
        return leafy(64, 5.7, 0.095, 2.3, (0, 4.1, 0), (1.65, 1.6, 1.65), 230, twigs, 0.95, step=0.26, kill=0.5, reach=2.0, tip=0.01, per_tip=2, inner=0.6)
    if name == "poplar":
        return leafy(91, 13.0, 0.19, 2.0, (0, 7.4, 0), (1.3, 5.6, 1.3), 520, twigs, 1.15, bottom=-0.95, lift=0.9, reach=2.2,
                     droop=-0.6, kill=0.55, per_tip=2, inner=0.6)
    if name == "tree_yellow":     # a lime in autumn, already thin
        return leafy(312, 8.0, 0.175, 2.6, (0.1, 5.4, 0), (2.7, 2.6, 2.8), 400, ("yellow", "yellow", "brown"), 1.25, bottom=-0.6, inner=0.45)
    if name == "tree_dead":       # bare since the winter of the first arrests
        t = leafy(8, 7.6, 0.2, 2.1, (0.2, 5.0, 0), (2.9, 2.9, 2.8), 320, ("bare",), 1.25, bottom=-0.55, inner=0.4, keep=0.0,
                  droop=-0.1, yellow=0.0)
        t.cards = [(b, a, n, w, h, c, max(l, 0.75), 0.0) for b, a, n, w, h, c, l, y in t.cards]
        return t
    if name == "pine_a":
        return fir(804, 10.5, 0.17, 2.7, 1.1)
    if name == "pine_b":
        return fir(805, 13.5, 0.21, 3.0, 2.0, gap=0.72, ragged=0.24)
    if name == "bush_a":
        return bush(5, 1.5, 2.0, twigs, 34, 0.95)
    if name == "bush_b":
        return bush(6, 1.0, 1.5, twigs, 24, 0.75, 0.3)
    if name == "bush_c":
        return bush(7, 1.1, 1.5, ("nettle", "nettle", "weed", "grass"), 26, 0.95, 0.15)
    raise KeyError(name)


def hedge(g, length=4.0, w=0.95, h=1.25, seed=9):
    """A clipped hedge: a dark core under a skin of leaf cards."""
    t = Tree(seed)
    r = t.rng
    t.crown = v3(0, 0.1, 0)
    uv0 = cell_uv("hedge")
    pos, nrm, uv, col = [], [], [], []

    def face(o, u, v, n, lu, lv):
        nu, nv = max(1, round(lu / 1.25)), max(1, round(lv / 1.25))
        for i in range(nu):
            for j in range(nv):
                q = []
                for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    p = o + u * lu * (i + a) / nu + v * lv * (j + b) / nv
                    bulge = n * 0.04 * math.sin(p[0] * 2.1 + p[1] * 3.0)
                    q.append((p + bulge, (uv0[0] + 0.01 + 0.23 * a, uv0[1] + 0.24 - 0.23 * b), p[1] / h))
                for k in (0, 1, 2, 0, 2, 3):
                    pos.append(q[k][0])
                    nrm.append(normalize(n + v3(0, 0.35, 0)))
                    uv.append(q[k][1])
                    col.append((0.05, 0.3, 0.4 + 0.5 * q[k][2], 0.05))
    hx, hz = length / 2, w / 2
    face(v3(-hx, 0, hz), v3(1, 0, 0), v3(0, 1, 0), v3(0, 0, 1), length, h)
    face(v3(hx, 0, -hz), v3(-1, 0, 0), v3(0, 1, 0), v3(0, 0, -1), length, h)
    face(v3(-hx, h, hz), v3(1, 0, 0), v3(0, 0, -1), v3(0, 1, 0), length, w)
    face(v3(hx, 0, hz), v3(0, 0, -1), v3(0, 1, 0), v3(1, 0, 0), w, h)
    face(v3(-hx, 0, -hz), v3(0, 0, 1), v3(0, 1, 0), v3(-1, 0, 0), w, h)
    g.add_mesh("leaf", np.array(pos), np.array(nrm), np.array(uv), np.ones((len(pos), 1)))
    # loose twigs that stick out of the top and the sides
    for i in range(int(length * 5)):
        x = r.uniform(-hx, hx)
        side = r.integers(3)
        n = (v3(0, 0.6, 1), v3(0, 0.6, -1), v3(0, 1, 0))[side]
        p = v3(x, r.uniform(0.3, h * 0.9), hz * 0.8) if side == 0 else v3(x, r.uniform(0.3, h * 0.9), -hz * 0.8) if side == 1 \
            else v3(x, h - 0.16, r.uniform(-hz, hz) * 0.8)
        s = r.uniform(0.3, 0.42)
        t.card(p, n + r.normal(0, 0.3, 3), v3(r.normal(0, 0.5), 0.5, 0.2 if side != 1 else -0.2), s, s, "twig_c", 0.85, 0.08)
    more = t.write_cards(g)
    return {"leaf": {"COLOR_0": np.concatenate([np.array(col, np.float32), more["leaf"]["COLOR_0"]])}}


def model(name):
    g = Geo()
    if name == "hedge":
        return g, hedge(g)
    t = make(name)
    if t.color:
        t.wood(g, t.color, keep=t.keep)
    return g, t.write_cards(g)


MODELS = TREES + ["bush_a", "bush_b", "bush_c", "hedge"]
TRUNKS = {"tree": 0.6, "tree_b": 0.85, "tree_c": 0.4, "poplar": 0.6, "tree_yellow": 0.55, "tree_dead": 0.6, "pine_a": 0.5, "pine_b": 0.55}


def build_all(out, collide=None):
    total = {}
    for name in MODELS:
        g, extra = model(name)
        f = GLTF()
        f.j["scenes"][0]["nodes"].append(f.node(name, mesh=f.mesh(name, g, extra=extra)))
        f.save(os.path.join(out, name + ".glb"))
        total[name] = {m: len(a[0]) // 3 for m, a in g.arrays().items()}
        if collide:
            if name in TRUNKS:
                collide(name, ((0, 1.5, 0), (TRUNKS[name], 3.0, TRUNKS[name])))
            elif name == "hedge":
                collide(name, ((0, 0.62, 0), (4.0, 1.25, 0.95)))
    print("plants:", ", ".join(f"{n} {sum(t.values())} ({t.get('stone', 0)} wood)" for n, t in total.items()))


# ---------------------------------------------------------------------------
# the pictures
# ---------------------------------------------------------------------------

def scans(src, name, tall=0):
    """The single leaves of a scan sheet, cut out, as RGBA pictures."""
    from PIL import Image
    from scipy import ndimage as nd
    d = os.path.join(src, name)
    c = Image.open(os.path.join(d, name + "_2K-PNG_Color.png")).convert("RGB")
    a = Image.open(os.path.join(d, name + "_2K-PNG_Opacity.png")).convert("L")
    A = np.asarray(a)
    lab, n = nd.label(A > 110)
    out = []
    for i, s in enumerate(nd.find_objects(lab)):
        hh, ww = s[0].stop - s[0].start, s[1].stop - s[1].start
        if hh * ww < 9000 or hh < tall:
            continue
        m = np.where(lab[s] == i + 1, A[s], 0).astype(np.uint8)
        im = np.dstack([np.asarray(c)[s], m])
        out.append(((s[0].start // 120, s[1].start), Image.fromarray(im, "RGBA")))
    out.sort(key=lambda e: e[0])
    return [e[1] for e in out]


class Canvas:
    """Leaves laid over each other from the back to the front, each with a soft shadow on those below."""

    def __init__(self, size=1024):
        from PIL import Image
        self.size = size
        self.im = Image.new("RGBA", (size, size), (0, 0, 0, 0))

    def put(self, leaf, x, y, length, angle, shade=1.0, tint=(1, 1, 1), stem="down", squeeze=1.0, shadow=0.35):
        """x, y: where the stem's foot sits (0..1, y up from the bottom); angle: degrees from straight up, clockwise."""
        from PIL import Image, ImageFilter
        L = leaf
        if stem == "right":
            L = L.rotate(-90, expand=True)
        elif stem == "left":
            L = L.rotate(90, expand=True)
        k = length * self.size / L.height
        L = L.resize((max(2, int(L.width * k * squeeze)), max(2, int(L.height * k))), Image.LANCZOS)
        pad = int(math.hypot(L.width, L.height)) + 8
        big = Image.new("RGBA", (pad * 2, pad * 2), (0, 0, 0, 0))
        big.paste(L, (pad - L.width // 2, pad - L.height))
        big = big.rotate(-angle, Image.BICUBIC)
        px = int(x * self.size) - pad
        py = int((1 - y) * self.size) - pad
        arr = np.asarray(big).astype(np.float32)
        arr[..., :3] = np.clip(arr[..., :3] * shade * np.array(tint, np.float32), 0, 255)
        big = Image.fromarray(arr.astype(np.uint8), "RGBA")
        layer = Image.new("RGBA", self.im.size, (0, 0, 0, 0))
        if shadow > 0:
            a = big.split()[3].filter(ImageFilter.GaussianBlur(self.size * 0.006))
            sh = Image.new("L", self.im.size, 0)
            sh.paste(a, (px + int(self.size * 0.004), py + int(self.size * 0.009)))
            base = np.asarray(self.im).astype(np.float32)
            base[..., :3] *= 1 - shadow * (np.asarray(sh)[..., None] / 255.0)
            self.im = Image.fromarray(base.astype(np.uint8), "RGBA")
        layer.paste(big, (px, py))
        self.im = Image.alpha_composite(self.im, layer)

    def line(self, pts, width, color):
        from PIL import Image, ImageDraw
        layer = Image.new("RGBA", self.im.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        P = [(x * self.size, (1 - y) * self.size) for x, y in pts]
        w0, w1 = width
        for i in range(len(P) - 1):
            w = max(1, int((w0 + (w1 - w0) * i / max(1, len(P) - 2)) * self.size))
            d.line([P[i], P[i + 1]], fill=color + (255,), width=w)
            d.ellipse([P[i + 1][0] - w / 2, P[i + 1][1] - w / 2, P[i + 1][0] + w / 2, P[i + 1][1] + w / 2], fill=color + (255,))
        self.im = Image.alpha_composite(self.im, layer)


def curve(x0, y0, ang, length, bend, n=9):
    pts = [(x0, y0)]
    a = math.radians(ang)
    for _ in range(n):
        a += math.radians(bend) / n
        x0 += math.sin(a) * length / n
        y0 += math.cos(a) * length / n
        pts.append((x0, y0))
    return pts


def twig(leaves, seed, length=0.13, tint=(0.62, 0.68, 0.5), stem="down", every=0.036, width=0.42, bark=(66, 54, 40), odd=None):
    """A twig with side twigs, leaves on both sides of each, darker towards the back."""
    r = random.Random(seed)
    c = Canvas()
    stems = [curve(0.5, 0.0, r.uniform(-6, 6), 0.86, r.uniform(-16, 16), 14)]
    main = stems[0]
    for k, t in enumerate((0.16, 0.3, 0.42, 0.54, 0.66, 0.78)):
        x, y = main[int(t * (len(main) - 1))]
        s = 1 if k % 2 else -1
        stems.append(curve(x, y, s * r.uniform(42, 62), width * (1.08 - 0.62 * t) * r.uniform(0.85, 1.1), -s * r.uniform(5, 28), 8))
    todo = []
    for i, st in enumerate(stems):
        L = sum(math.dist(st[j], st[j + 1]) for j in range(len(st) - 1))
        n = max(2, int(L / every))
        for j in range(n + 1):
            t = j / n
            if i == 0 and t < 0.2:
                continue
            f = t * (len(st) - 1)
            q = min(len(st) - 2, int(f))
            x = st[q][0] + (st[q + 1][0] - st[q][0]) * (f - q)
            y = st[q][1] + (st[q + 1][1] - st[q][1]) * (f - q)
            a = math.degrees(math.atan2(st[q + 1][0] - st[q][0], st[q + 1][1] - st[q][1]))
            s = 1 if j % 2 else -1
            ang = a if j == n else a + s * r.uniform(32, 68)
            todo.append((r.random(), x, y, length * r.uniform(0.72, 1.1) * (1 - 0.25 * t), ang))
    for st in stems:
        c.line(st, (0.011 if st is main else 0.007, 0.004), bark)
    todo.sort()
    for d, x, y, L, ang in todo:
        k = 0.58 + 0.5 * d
        tt = [tint[0] * r.uniform(0.9, 1.12), tint[1] * r.uniform(0.92, 1.08), tint[2] * r.uniform(0.85, 1.1)]
        if odd and r.random() < odd[0]:
            tt = [a * b for a, b in zip(tt, odd[1])]
        c.put(r.choice(leaves), x, y, L, ang, k, tt, stem, r.uniform(0.72, 1.0))
    return c.im


def bough(sprigs, seed, tint=(0.62, 0.68, 0.62)):
    """A flat fir bough: sprigs in a herringbone, longest near the trunk, their tips hanging a little."""
    r = random.Random(seed)
    c = Canvas()
    main = curve(0.5, 0.0, r.uniform(-4, 4), 0.8, r.uniform(-8, 8), 12)
    c.line(main, (0.016, 0.005), (62, 48, 36))
    todo = []
    n = 13
    for j in range(n):
        t = 0.03 + 0.93 * j / (n - 1)
        f = t * (len(main) - 1)
        q = min(len(main) - 2, int(f))
        x = main[q][0] + (main[q + 1][0] - main[q][0]) * (f - q)
        y = main[q][1] + (main[q + 1][1] - main[q][1]) * (f - q)
        for s in (-1, 1):
            L = (0.5 * (1 - t) ** 0.65 + 0.12) * r.uniform(0.82, 1.1)
            todo.append((r.random(), x, y, L, s * (62 - 22 * t + r.uniform(-7, 7))))
    todo.append((1.2, main[-2][0], main[-2][1], 0.2, 0))
    todo.sort()
    for d, x, y, L, a in todo:
        c.put(r.choice(sprigs), x, y, L, a, 0.6 + 0.45 * min(d, 1), tint, "right", r.uniform(0.8, 1.1), 0.3)
    return c.im


def ivy(leaves, seed):
    r = random.Random(seed)
    c = Canvas()
    stems = [curve(0.5 + r.uniform(-0.12, 0.12), 0.02, a, 0.86, r.uniform(-25, 25), 12) for a in (-26, 2, 24)]
    todo = []
    for st in stems:
        c.line(st, (0.008, 0.004), (74, 62, 44))
        for j in range(1, len(st)):
            for _ in range(5):
                x, y = st[j][0] + r.uniform(-0.12, 0.12), st[j][1] + r.uniform(-0.07, 0.09)
                if 0.1 < x < 0.9 and 0.1 < y < 0.95:
                    todo.append((r.random(), x, y, r.uniform(0.1, 0.17), r.uniform(-80, 80) + (180 if r.random() < 0.7 else 0)))
    todo.sort()
    for d, x, y, L, a in todo:
        t = r.uniform(0.85, 1.1)
        c.put(r.choice(leaves), x, y, L, a, 0.5 + 0.55 * d, (0.62 * t, 0.68 * t, 0.55 * t), "down", r.uniform(0.75, 1.0), 0.45)
    return c.im


def hedge_skin(leaves, seed):
    """Leaves edge to edge (the sheet's edges wrap round)."""
    r = random.Random(seed)
    c = Canvas()
    from PIL import Image
    c.im = Image.new("RGBA", c.im.size, (18, 24, 12, 255))
    todo = [(r.random(), r.random(), r.random(), r.uniform(0.07, 0.12), r.uniform(0, 360)) for _ in range(620)]
    todo.sort()
    for d, x, y, L, a in todo:
        t = r.uniform(0.85, 1.12)
        leaf = r.choice(leaves)
        for ox in (-1, 0, 1):
            for oy in (-1, 0, 1):
                if -0.13 < x + ox < 1.13 and -0.13 < y + oy < 1.13:
                    c.put(leaf, x + ox, y + oy, L, a, 0.4 + 0.62 * d, (0.55 * t, 0.63 * t, 0.42 * t), "down", 0.9, 0.4)
    return c.im


def tuft(blades, seed, count, tint, spread=34, heads=(), head_tint=(0.8, 0.74, 0.6), tall=(0.45, 0.95), width=1.5):
    r = random.Random(seed)
    c = Canvas()
    todo = []
    for i in range(count):
        a = r.gauss(0, 1) * spread * 0.6
        todo.append((r.random(), 0.5 + r.uniform(-0.2, 0.2) * (0.4 + abs(a) / spread * 0.4), r.uniform(*tall) * (1 - abs(a) / 130), a, r.choice(blades), tint, width))
    for i in range(len(heads) and count // 5):
        a = r.gauss(0, 1) * spread * 0.4
        todo.append((0.6 + r.random() * 0.5, 0.5 + r.uniform(-0.12, 0.12), r.uniform(0.75, 0.97), a, r.choice(heads), head_tint, 1.25))
    todo.sort(key=lambda e: e[0])
    for d, x, L, a, b, tt, w in todo:
        k = r.uniform(0.85, 1.12)
        c.put(b, x, -0.02, L, a, 0.5 + 0.55 * min(d, 1), [q * k for q in tt], "down", w, 0.25)
    # the foot of the tuft lies in its own shadow
    arr = np.asarray(c.im).astype(np.float32)
    y = np.linspace(1, 0, arr.shape[0])[:, None, None]
    arr[..., :3] *= 0.5 + 0.5 * np.clip(y / 0.35, 0, 1)
    from PIL import Image
    return Image.fromarray(arr.astype(np.uint8), "RGBA")


def turf(blades, seed):
    """Short grass right across the card, so that cards side by side make a meadow."""
    r = random.Random(seed)
    c = Canvas()
    todo = []
    blades = [b for b in blades if b.width < b.height * 0.16]      # straight ones
    for _ in range(420):
        k = r.uniform(0.75, 1.15)
        dry = r.random() < 0.4
        tint = (1.25 * k, 1.05 * k, 0.8 * k) if dry else (0.92 * k, 0.74 * k, 0.72 * k)
        x = r.uniform(0.04, 0.96)
        hill = 1.0 - 0.75 * abs(2.0 * x - 1.0) ** 2.6            # low at the sides: no card edge shows
        todo.append((r.random(), x, r.uniform(0.25, 0.66) * (1.3 if dry else 1.0) * hill, r.gauss(0, 13) - (x - 0.5) * 34, r.choice(blades), tint))
    todo.sort(key=lambda e: e[0])
    for d, x, L, a, b, tint in todo:
        c.put(b, x, -0.03, L, a, 0.6 + 0.45 * d, tint, "down", 0.8, 0.12)
    return dull(c.im, 0.5)


def dull(im, k):
    """Town grass, not a golf course: part of the green goes towards the colour of dry earth."""
    from PIL import Image
    a = np.asarray(im).astype(np.float32)
    luma = a[..., :3] @ np.array([0.3, 0.6, 0.1], np.float32)
    a[..., :3] = a[..., :3] * (1 - k) + luma[..., None] * np.array([1.08, 0.98, 0.66], np.float32) * k
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


def rosette(leaves, seed):
    r = random.Random(seed)
    c = Canvas()
    todo = [(r.random(), 0.5 + r.uniform(-0.05, 0.05), r.uniform(0.3, 0.46), r.uniform(-84, 84)) for _ in range(30)]
    todo.sort()
    for d, x, L, a in todo:
        c.put(r.choice(leaves), x, 0.01, L, a, 0.55 + 0.5 * d, (0.85, 0.8, 0.7), "left", r.uniform(0.7, 1.0), 0.4)
    return c.im


def nettle(leaves, seed):
    r = random.Random(seed)
    c = Canvas()
    for x0, h, a in ((0.36, 0.62, -13), (0.64, 0.72, 11), (0.45, 0.8, -4), (0.56, 0.9, 3)):
        st = curve(x0, 0.0, a, h, r.uniform(-10, 10), 12)
        c.line(st, (0.011, 0.005), (74, 84, 44))
        for j in range(2, len(st)):
            t = j / (len(st) - 1)
            for s in (-1, 1):
                c.put(r.choice(leaves), st[j][0], st[j][1], (0.19 - 0.11 * t) * r.uniform(0.65, 1.2), s * r.uniform(48, 118) * (1 - 0.35 * t), r.uniform(0.5, 0.8) + 0.3 * t,
                      (0.5, 0.6, 0.42), "down", 0.62, 0.4)
    return c.im


def bare_twig(seed):
    r = random.Random(seed)
    c = Canvas()

    def grow(x, y, a, L, w, depth):
        st = curve(x, y, a, L, r.uniform(-30, 30), 6)
        t = r.uniform(0.85, 1.2)
        c.line(st, (w, w * 0.45), (int(74 * t), int(64 * t), int(54 * t)))
        if depth == 0:
            return
        for j in range(1, len(st)):
            for s in ((-1, 1) if depth > 1 else (r.choice((-1, 1)),)):
                if r.random() < 0.8:
                    grow(st[j][0], st[j][1], a + s * r.uniform(24, 56), L * r.uniform(0.36, 0.56), w * 0.55, depth - 1)
    grow(0.5, 0.0, 0, 0.62, 0.016, 3)
    return c.im


def pictures(src):
    from concurrent.futures import ProcessPoolExecutor
    from PIL import Image
    os.makedirs(PICTURES, exist_ok=True)
    beech, elm, oak = scans(src, "LeafSet024")[:6], scans(src, "LeafSet014"), scans(src, "LeafSet016")
    maple, fallen, vine = scans(src, "LeafSet021"), scans(src, "LeafSet012"), scans(src, "LeafSet017")
    sprig, lion = scans(src, "LeafSet019"), scans(src, "LeafSet026")
    blade, blade2 = scans(src, "Foliage001", 900), scans(src, "Foliage006", 700)
    ears, ears2 = scans(src, "Foliage002", 1000), scans(src, "Foliage004", 600)
    print({k: len(v) for k, v in dict(beech=beech, elm=elm, oak=oak, maple=maple, fallen=fallen, vine=vine, sprig=sprig, lion=lion, blade=blade,
                                      blade2=blade2, ears=ears, ears2=ears2).items()})
    green = (0.60, 0.70, 0.48)
    gold = (0.12, (1.7, 1.25, 0.6))
    jobs = [
        (twig, (beech, 1), dict(tint=green, odd=gold)),
        (twig, (beech + elm, 2), dict(tint=green, length=0.12, odd=gold)),
        (twig, (elm, 3), dict(tint=(0.5, 0.58, 0.42), length=0.145, odd=gold)),
        (twig, (oak, 4), dict(tint=(0.46, 0.5, 0.4), length=0.155, every=0.046, odd=(0.2, (1.5, 1.05, 0.6)))),
        (twig, (maple, 5), dict(tint=(0.8, 0.72, 0.6), length=0.19, every=0.058, odd=(0.35, (1.05, 0.72, 0.5)))),
        (twig, (fallen, 6), dict(tint=(0.72, 0.66, 0.6), length=0.16, every=0.06, stem="right")),
        (hedge_skin, (beech, 7), {}),
        (bare_twig, (8,), {}),
        (bough, (sprig, 9), {}),
        (turf, (blade + blade2, 10), {}),
        (ivy, (vine, 11), {}),
        (ivy, (vine, 12), {}),
        (tuft, (blade + blade2, 13, 40, (0.95, 0.9, 0.62)), dict(spread=36)),
        (tuft, (blade, 14, 34, (1.5, 1.2, 0.78)), dict(heads=ears + ears2[:4], spread=30)),
        (rosette, (lion, 15), {}),
        (nettle, (elm, 16), {}),
    ]
    sheet = Image.new("RGBA", (2048, 2048), (0, 0, 0, 0))
    with ProcessPoolExecutor(4) as ex:
        for i, im in enumerate(ex.map(run, jobs)):
            sheet.paste(im.resize((512, 512), Image.LANCZOS), ((i % 4) * 512, (i // 4) * 512))
    fill(sheet).save(os.path.join(PICTURES, "leaves.webp"), quality=86, alpha_quality=92, method=6)
    trees()


def run(job):
    return job[0](*job[1], **job[2])


def fill(im):
    """The colour of the nearest leaf in the clear parts, so that small mipmaps do not pick up black."""
    from PIL import Image
    from scipy import ndimage as nd
    a = np.asarray(im).copy()
    idx = nd.distance_transform_edt(a[..., 3] < 128, return_distances=False, return_indices=True)
    a[..., :3] = np.where((a[..., 3] < 250)[..., None], a[..., :3][idx[0], idx[1]], a[..., :3])
    return Image.fromarray(a, "RGBA")


FAR = {"tree": 10.2, "tree_b": 11.6, "tree_c": 7.2, "poplar": 15.0, "tree_yellow": 9.6, "tree_dead": 9.4, "pine_a": 11.2, "pine_b": 14.4}


def trees():
    """Every tree from the side, 512 pixels for the FAR metres of its square."""
    from concurrent.futures import ProcessPoolExecutor
    from PIL import Image
    sheet = Image.new("RGBA", (2048, 1024), (0, 0, 0, 0))
    with ProcessPoolExecutor(4) as ex:
        for i, im in enumerate(ex.map(portrait, TREES)):
            sheet.paste(im, ((i % 4) * 512, (i // 4) * 512))
    fill(sheet).save(os.path.join(PICTURES, "trees.webp"), quality=86, alpha_quality=90, method=6)


def portrait(name, px=1024):
    from PIL import Image, ImageDraw
    src = Image.open(os.path.join(PICTURES, "leaves.webp")).convert("RGBA")
    t = make(name)
    m = FAR[name]
    k = px / m
    out = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    jobs = []
    for chain in t.chains:
        for a, b in zip(chain, chain[1:]):
            jobs.append((t.pos[a][2], "wood", (t.pos[a], t.pos[b], t.rad[a], t.rad[b])))
    for c in t.cards:
        jobs.append(((c[0] + c[1] * c[4] * 0.5)[2], "leaf", c))
    jobs.sort(key=lambda j: j[0])
    XY = lambda p: (px / 2 + p[0] * k, px - (p[1]) * k)
    zs = [j[0] for j in jobs]
    for z, kind, d in jobs:
        depth = 0.62 + 0.38 * (z - zs[0]) / max(1e-6, zs[-1] - zs[0])
        if kind == "wood":
            a, b, ra, rb = d
            lay = ImageDraw.Draw(out)
            s = depth * 0.85
            pa, pb, ha, hb = XY(a), XY(b), max(0.5, ra * k), max(0.5, rb * k)
            q = np.array([pb[1] - pa[1], pa[0] - pb[0]])
            q = q / max(1e-6, np.linalg.norm(q))
            ink = (int(70 * s), int(60 * s), int(50 * s), 255)
            lay.polygon([(pa[0] + q[0] * ha, pa[1] + q[1] * ha), (pb[0] + q[0] * hb, pb[1] + q[1] * hb), (pb[0] - q[0] * hb, pb[1] - q[1] * hb),
                         (pa[0] - q[0] * ha, pa[1] - q[1] * ha)], fill=ink)
            lay.ellipse([pb[0] - hb, pb[1] - hb, pb[0] + hb, pb[1] + hb], fill=ink)
            continue
        base, ax, n, w, h, cell, light, yellow = d
        side = np.cross(ax, n)
        i = CELLS.index(cell)
        pic = src.crop(((i % 4) * 512, (i // 4) * 512, (i % 4) * 512 + 512, (i // 4) * 512 + 512))
        o, eu, ev = np.array(XY(base - side * w * 0.5 + ax * h)), (side * w)[:2] * v3(1, -1, 0)[:2] * k, (-ax * h)[:2] * v3(1, -1, 0)[:2] * k
        M = np.column_stack([eu, ev])
        if abs(np.linalg.det(M)) < (0.12 * w * k) * (h * k):   # seen edge-on: turn it a little
            ev = ev + np.array([-eu[1], eu[0]]) * 0.25
            M = np.column_stack([eu, ev])
            if abs(np.linalg.det(M)) < 4:
                continue
        inv = np.linalg.inv(M) * 512
        corners = [o, o + eu, o + ev, o + eu + ev]
        x0, y0 = [int(math.floor(min(c[q] for c in corners))) for q in (0, 1)]
        x1, y1 = [int(math.ceil(max(c[q] for c in corners))) for q in (0, 1)]
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(px, x1), min(px, y1)
        if x1 <= x0 or y1 <= y0:
            continue
        off = inv @ (np.array([x0, y0]) - o)
        # minified by a third or so: take the picture at half size first
        pic = pic.resize((256, 256), Image.LANCZOS)
        im = pic.transform((x1 - x0, y1 - y0), Image.AFFINE, (inv[0, 0] / 2, inv[0, 1] / 2, off[0] / 2, inv[1, 0] / 2, inv[1, 1] / 2, off[1] / 2),
                           Image.BILINEAR)
        arr = np.asarray(im).astype(np.float32)
        s = depth * (0.5 + 0.5 * light)
        arr[..., :3] *= s * (np.array([1, 1, 1]) * (1 - yellow) + np.array([1.55, 1.15, 0.6]) * yellow)
        im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
        out.alpha_composite(im, (x0, y0))
    out = out.resize((512, 512), Image.LANCZOS)
    return out


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "pictures":
        pictures(sys.argv[2])
    elif len(sys.argv) > 1 and sys.argv[1] == "trees":
        trees()
    else:
        build_all(os.path.join(ROOT, "assets", "models"))
