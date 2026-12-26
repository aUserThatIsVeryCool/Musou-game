"""The Directorate's troops: every map has one of its own (scripts/data/uniforms.gd), a share of the rank and file there.

    soldier_works    Works Guard of the ironworks: stocky, a long leather apron, gauntlets, a flat round helmet, welding goggles over a scarf
    soldier_warder   warder of Blackwater: peaked cap, shoulder cape over the coat, a riveted half mask and dark glasses, keys and truncheon
    soldier_herald   propaganda company of Radio Kaldor: white helmet and parade mask, a loudspeaker horn on the back, rolled posters
    soldier_marine   marine of the harbour: round cap with ribbons, sailor collar, cork life vest, breathing mask, a boarding axe
    soldier_snow     mountain guard of the Kessel Dam: white hooded smock, snow goggles, a coil of rope, an ice axe, felt gaiters
    soldier_guard    Iron Guard of the city: long coat with red lapels, gorget, shoulder plates, a tall helmet with one glowing slit

They are riflemen like the others: the same bones, the same rifle, the same clips (gen_characters.soldier_anims("rifle")). None of them has a
face. Coats, trousers and hoods are in the colours the game repaints on every map (uniform, uniform_dark, trousers, hood_dark, army ...);
what must stay as it is everywhere (hide, white linen, fur, brass) has colours of its own.
"""
import math
from contextlib import contextmanager

import numpy as np

import gen_character_shading as CS
import gen_characters as C
import human as H
import people
import tailor
from fighter_parts import even, ring
from gen_characters import Body, armband, buckle, canteen, frame, lapels, make_skeleton, pouch, rifle, torso_strap
from glb import normalize, rot_x, rot_z, v3

LINEN = "stripe_white"          # white cotton and leather: a little duller than the palette's white, so that its folds show in the sun
ENAMEL = "insulator_white"      # white enamel: helmet and mask


# ---------------------------------------------------------------------------
# What several of them wear
# ---------------------------------------------------------------------------

def gear_badge(b: Body, c, n, r, joint, color="white", eye="red", up=(0, 1, 0), mat="cloth", teeth=8, h=0.0045):
    """The Directorate's gear wheel as a badge: c its middle on the surface, n the way it faces."""
    n = normalize(v3(n))
    F = frame(n, up)
    q = []
    for i in range(teeth):
        for f, k in ((-0.30, 0.78), (-0.20, 1.0), (0.20, 1.0), (0.30, 0.78)):
            a = 2 * math.pi * (i + f) / teeth
            q.append((r * k * math.cos(a), r * k * math.sin(a)))
    flat = lambda k, z: [v3(c) + F @ v3(x * k, y * k, z) for x, y in q]
    b.loft([flat(1.0, -0.002), flat(1.0, h * 0.7), flat(0.92, h), [v3(c) + F @ v3(0, 0, h)] * len(q)], color, joint, mat, smooth=False, subdiv=0)
    if eye:
        b.revolve(v3(c) + n * h, n, [(r * 0.46, -0.001), (r * 0.44, 0.0014), (0.0, 0.0020)], eye, joint, segs=12)


def cull(b: Body, chunks, gone, bones=None):
    """Leaves out the triangles of these pieces of the mesh of which gone(points in the figure's space) is true for all three corners: what
    is hidden for good under a gaiter or a mask. bones: only what hangs on these."""
    for c in chunks:
        n = len(c["pos"])
        if not n:
            continue
        out = gone(c["pos"].astype(float) / b.s).reshape(-1, 3).all(1)
        if bones:
            out &= np.isin(c["jnt"][::3], [b.J(q) for q in bones])
        keep = np.repeat(~out, 3)
        if keep.all():
            continue
        for k, v in c.items():
            if isinstance(v, np.ndarray) and len(v) == n:
                c[k] = v[keep]


def fill(b: Body, mat, pieces):
    """Closes the holes in these pieces of the mesh (taken together) with faces inside them, each hole drawn together in its middle. Nobody
    sees them; but the levels of detail Godot makes for the distance never thin out the corners along an open edge."""
    P = np.concatenate([c["pos"] for c in pieces]).astype(float)
    ids = np.unique(np.round(P / b.s * 5e4).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1)
    edge = {}
    for i, (u, v) in enumerate(zip(ids.tolist(), ids.reshape(-1, 3)[:, [1, 2, 0]].reshape(-1).tolist())):
        if u != v:
            edge[(u, v)] = i
    way = {}
    for (u, v), i in edge.items():
        if (v, u) not in edge:                      # i: the corner this open edge starts at; it is run back from v to u
            way.setdefault(v, []).append((u, i - i % 3 + (i + 1) % 3, i))
    nb = len(b.sk.names)
    W = np.zeros((len(P), nb))
    np.add.at(W, (np.arange(len(P))[:, None], np.concatenate([c["joints"] for c in pieces]).astype(int)), np.concatenate([c["weights"] for c in pieces]))
    uv, cls = np.concatenate([c["uv"] for c in pieces]), np.concatenate([c["cls"] for c in pieces])
    new = []
    while way:
        at, loop = next(iter(way)), []
        while at in way:
            u, i, j = way[at].pop()
            if not way[at]:
                del way[at]
            loop.append((i, j))
            at = u
        i, j = np.array(loop).T
        if len(i) < 3:
            continue
        c = P[i].mean(0)
        n = np.cross(P[j] - P[i], c - P[i])
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        k = len(i)
        new.append((np.stack([P[i], P[j], np.repeat(c[None], k, 0)], 1).reshape(-1, 3), np.repeat(n, 3, 0), np.repeat(uv[i], 3, 0),
                    np.stack([W[i], W[j], np.repeat(W[i].mean(0)[None], k, 0)], 1).reshape(-1, nb), np.repeat(cls[i], 3)))
    if new:
        b.g.add_mesh(mat, *[np.concatenate(q) for q in zip(*new)])
        if pieces[0].get("owner"):
            b.g.chunks[mat][-1]["owner"] = pieces[0]["owner"]


@contextmanager
def shut(b: Body):
    """What is made inside gets its holes closed (fill)."""
    n = {mat: len(c) for mat, c in b.g.chunks.items()}
    old = b.g.mats
    b.g.mats = type(old)(old.default_factory)
    try:
        yield
    finally:
        new, b.g.mats = b.g.mats, old
        for mat in list(new) + [m for m in b.g.chunks if m not in new]:
            q = b.g.chunks[mat][n.get(mat, 0):]
            m = new.get(mat)
            if m and m["pos"]:
                for k in m:
                    old[mat][k].extend(m[k])
                j = np.zeros((len(m["pos"]), 4), int)
                j[:, 0] = m["jnt"]
                q = q + [{"pos": np.array(m["pos"]), "uv": np.array(m["uv"]), "joints": j, "weights": np.eye(4)[np.zeros(len(j), int)], "cls": np.full(len(j), -1)}]
            if q:
                fill(b, mat, q)


def bare_under(b: Body, y0, y1, half):
    """The head under a mask from height y0 to y1 (as hats are modelled), as far round as `half` degrees, is left out."""
    k, o = b.head_k, b.fig.J["head"][1]

    def gone(p):
        y = (p[:, 1] - o) / k + o
        return (y > y0) & (y < y1) & (np.degrees(np.abs(np.arctan2(p[:, 0], p[:, 2] + 0.01))) < half)
    cull(b, [b.bare_head], gone)
    fill(b, "cloth", [b.bare_head])


@contextmanager
def hung(b: Body, at, kind="coat"):
    """What is made inside hangs, as one stiff piece, on the coat (or cape, apron) that was made before: it goes where the cloth goes at the
    point `at`."""
    names, P, W = b.sk.cloth[kind]
    q = v3(at[0], float(b.fy(at[1])), at[2]) * b.s
    d = np.linalg.norm(P - q, axis=1)
    i = np.argsort(d)[:5]
    k = 1.0 / (d[i] + 0.004)
    w = np.zeros(len(b.sk.names))
    for n, x in zip(names, (W[i] * k[:, None]).sum(0) / k.sum()):
        w[b.sk.idx(n)] = x
    old = b.g.mats
    b.g.mats = type(old)(old.default_factory)
    try:
        yield
    finally:
        new, b.g.mats = b.g.mats, old
        for mat, m in new.items():
            if m["pos"]:
                b.g.add_mesh(mat, np.array(m["pos"]), np.array(m["nrm"]), np.array(m["uv"]), np.repeat(w[None], len(m["pos"]), 0))
                b.g.chunks[mat][-1]["gear"] = True


def hat_grid(b: Body, R, color, mat="cloth", cls=None, joint="head", **kw):
    """A piece of cloth or sheet metal on the head from a grid of points as hats are modelled."""
    k, o = b.head_k, np.array([0.0, b.fig.J["head"][1], 0.0])
    G = (np.asarray(R, float) - o) * k + o
    W = np.zeros(G.shape[:2] + (len(b.sk.names),))
    W[..., b.sk.idx(joint)] = 1
    kw.setdefault("out", (0, 1.70, -0.02))
    b.grid(G, color, W=W, mat=mat, cls=None if cls is None else CS.C[cls], **kw)
    return R


def moulded(b: Body, A, Y, off, rounds, give=0.5, slack=0.002, flat=0.35, level=False):
    """Points of something pulled tight over the face, at the angles A (radians from the front) and heights Y (rows from below up, columns), and the
    way out from it. It spans the hollows, but where the skin stands out by more than `slack` it gives way (`give`: 1 not at all). off: how far
    outside it lies, a number, an array or f(degrees, heights). The head is pressed in under it, and b.mask_point finds places on it."""
    m = b.hs.m
    A, Y = np.broadcast_arrays(np.asarray(A, float), np.asarray(Y, float))
    r = np.array([[m.radius(math.pi / 2 - a, y) for a, y in zip(*q)] for q in zip(A, Y)])
    zc = np.array([[m.at(y)[4] for y in q] for q in Y])
    R = S = np.stack([r * np.sin(A), Y, zc + r * np.cos(A)], -1)
    far = lambda P: np.hypot(P[..., 0], P[..., 2] + 0.01)
    for _ in range(rounds):
        Q = R.copy()
        Q[1:-1, 1:-1] = (R[:-2, 1:-1] + R[2:, 1:-1] + R[1:-1, :-2] + R[1:-1, 2:]) / 4
        if level:
            Q[..., 1] = Y
        low = far(Q) < far(S) - slack
        Q[low] = give * Q[low] + (1 - give) * S[low]
        R = Q
    d = R - np.array([0, 0, -0.01])
    deg = np.degrees(np.arctan2(d[..., 0], d[..., 2]))
    d[..., 1] *= flat
    d /= np.maximum(np.linalg.norm(d, axis=2, keepdims=True), 1e-9)
    lift = off(deg, R[..., 1]) if callable(off) else np.broadcast_to(off, Y.shape)
    b._mask = R = R + d * lift[..., None]
    b._under_mask(R)
    return R, d


def eyepiece(b: Body, p, n, r, rim, lens, depth=0.012, pad=None, dome=0.0035, segs=16):
    """A round glass in its frame, on a padded cup if `pad`."""
    if pad:
        b.revolve(p, n, [(0.0, -0.014), (r * 1.02, -0.014), (r * 1.26, -0.006), (r * 1.26, 0.002), (r * 1.10, 0.005), (0.0, 0.0)], pad, "head", segs=segs)
    b.revolve(p, n, [(0.0, -0.006), (r * 1.08, -0.006), (r * 1.16, 0.0), (r * 1.16, depth * 0.8), (r * 1.08, depth), (r * 0.94, depth), (r * 0.92, depth * 0.72), (0.0, depth * 0.70)], rim, "head", "metal", segs=segs)
    b.revolve(p, n, [(0.0, depth * 0.70), (r * 0.94, depth * 0.76), (r * 0.62, depth * 0.76 + dome * 0.66), (r * 0.3, depth * 0.76 + dome * 0.94), (0.0, depth * 0.76 + dome)], lens, "head", "metal", segs=segs)


def head_strap(b: Body, y0, y1, a0, color, w=0.014, lift=0.004, thick=0.003):
    """A strap from beside the eyes (a0 degrees from the front, at height y0) round to the back of the head (height y1)."""
    for sx in (1, -1):
        pts = []
        for t in (0.0, 0.3, 0.65, 1.0):
            a = a0 + (180.0 - a0) * t
            pts.append(b.hs.point(math.radians(90 - sx * a), y0 + (y1 - y0) * t, lift))
        b.strap(pts, w, thick, color, "head", outs=[normalize(v3(q[0], 0, q[2] + 0.01)) for q in pts[1:]])


def lid(b: Body, c, R, rx, front, back, segs=16):
    """The dark lining across a helmet, facing down: seen from below there is something in it. c: its middle, R: how it is tilted."""
    rim = [v3(c) + R @ v3(rx * math.cos(a), 0, (front if math.sin(a) > 0 else back) * math.sin(a)) for a in 2 * math.pi * np.arange(segs) / segs]
    b.loft([rim, [v3(c) - R @ v3(0, 0.003, 0)] * segs], "black", "head", subdiv=0)


def brim_helmet(b: Body, prof, colors, base_y, tilt=-4.0, segs=26, kx=0.965, kf=1.03, kb=1.07):
    """A pressed helmet from its profile [(radius, height)]: first its inside, then the rim, the brim and the bowl. Returns its middle and how it
    is tilted."""
    R = rot_x(math.radians(tilt))
    base = v3(0, base_y, -0.008)
    rings = [[base + R @ v3(r * kx * math.cos(a), h, r * (kf if math.sin(a) > 0 else kb) * math.sin(a)) for a in 2 * math.pi * np.arange(segs) / segs] for r, h in prof]
    b.loft(rings, colors[-1], "head", "metal", subdiv=0, colors=colors)
    return base, R


def leg_wrap(b: Body, s, color, y0, y1, gap=0.005, grow=0.0, nr=7, nc=16, thick=0.005, cls=None, bulge=None, edge=None):
    """A gaiter round the shin and over the shoe, from height y1 (figure) down to y0. bulge(t): how much further out it stands (t: 0 at the top).
    Returns two functions, for what is put on it: on(height, angles in degrees, distance), points on the finished gaiter, and the weights at a height."""
    sx = 1.0 if s == "L" else -1.0
    axis, rad = b._leg_outline(s)
    n = b.sk
    under = list(b.g.chunks["cloth"])

    def at(y, a, off):
        y, a = np.broadcast_arrays(np.asarray(y, float), np.asarray(a, float))
        c, r, q = axis(y), rad(np.maximum(y, 0.124), a) + off, np.radians(a)
        p = np.stack([c[..., 0] + sx * r * np.sin(q), y, c[..., 1] + r * np.cos(q)], -1)
        k = H.smooth(0.134 - y, 0.0, 0.036)[..., None]          # round the ankle and the top of the shoe
        g = np.interp(y, (0.080, 0.105, 0.134), (1.0, 0.5, 0.0))
        e = np.stack([c[..., 0] + sx * (0.0430 + 0.002 * g + off) * np.sin(q), y, -0.018 + 0.012 * g + (0.0640 + 0.010 * g + off) * np.cos(q)], -1)
        return p * (1 - k) + e * k

    def weights(y):
        W = np.zeros(np.shape(y) + (len(n.names),))
        m = H.smooth(np.asarray(y, float), 0.075, 0.15)
        W[..., n.idx(f"shin_{s}")], W[..., n.idx(f"foot_{s}")] = m, 1 - m
        return W
    t = np.linspace(0, 1, nr)[:, None]
    a = (360.0 * np.arange(nc) / nc)[None]
    y = np.repeat(y1 + (y0 - y1) * t, nc, 1)
    off = gap + grow * t ** 2 + (0.0 if bulge is None else bulge(t))
    R = at(y, np.repeat(a, nr, 0), off)
    with shut(b):
        b.grid(R, color, thick=thick, closed=True, W=weights(y), out=v3(*axis(np.array(0.3))[[0]], 0.25, axis(np.array(0.3))[1]), inner=False, edge=edge,
               cls=None if cls is None else CS.C[cls])
    cull(b, under, lambda p: (p[:, 1] > y0 + 0.050) & (p[:, 1] < y1 - 0.030), (f"thigh_{s}", f"shin_{s}", f"foot_{s}"))       # boot and trouser leg in it

    def on(y, a, d):
        u, v = min(max((y1 - y) / (y1 - y0), 0.0), 0.9999) * (nr - 1), np.atleast_1d(a) % 360.0 / 360.0 * nc
        i, j = int(u), v.astype(int)
        f, g = u - i, (v - j)[:, None]
        q = lambda k: R[k, j % nc] * (1 - g) + R[k, (j + 1) % nc] * g
        P = q(i) * (1 - f) + q(i + 1) * f
        o = (P - np.insert(axis(np.array(y)), 1, y)) * (1, 0, 1)
        return P + o / np.linalg.norm(o, axis=1, keepdims=True) * d
    return on, weights


def spat(b: Body, s, color, reach=0.100, lift=0.006, cls=None):
    """The flap of a gaiter over the instep."""
    x0, sx = float(b.fig.J[f"foot_{s}"][0]), (1.0 if s == "L" else -1.0)
    z = np.linspace(0.012, reach, 5)
    last = np.array(b.LAST)
    hw = np.interp(z, last[:, 0], last[:, 1]) + lift * 0.8
    hh = np.interp(z, last[:, 0], last[:, 2]) + lift
    rows = []
    for k, (a, w, h) in enumerate(zip(z, hw, hh)):
        f = k / 4.0
        t = np.linspace(0.18 + 0.55 * f ** 2, math.pi - 0.18 - 0.55 * f ** 2, 7)
        c, sn = np.cos(t), np.sin(t)
        rows.append(np.stack([x0 + w * np.sign(c) * np.abs(c) ** 0.75 - 0.004 * sx * H.smooth(a, 0.05, 0.18), 0.022 + (h - 0.022) * np.abs(sn) ** 0.72, np.full(7, a)], 1))
    R = np.array(rows)
    W = np.zeros(R.shape[:2] + (len(b.sk.names),))
    W[..., b.sk.idx(f"foot_{s}")] = 1
    b.grid(R, color, thick=0.004, W=W, out=(x0, 0.02, 0.03), inner=False, cls=None if cls is None else CS.C[cls])


def gaiters(b: Body, color, y0=0.088, y1=0.365, buttons="black", strap="black", gap=0.0045, cls=None, count=5, reach=0.100):
    """Buttoned gaiters of canvas over shoe and trouser leg."""
    for s in ("L", "R"):
        on, _ = leg_wrap(b, s, color, y0, y1, gap=gap, grow=0.004, cls=cls, bulge=lambda t: 0.003 * np.exp(-t / 0.06))
        spat(b, s, color, reach=reach, cls=cls)
        if buttons:
            for i in range(count):
                y = y1 - 0.030 - (y1 - y0 - 0.050) * i / (count - 1)
                p = on(y, 78.0, 0.0010)[0]
                b.ball((p[0], float(people.mannequin_y(p[1])), p[2]), (0.0052, 0.0052, 0.0052), buttons, f"shin_{s}" if y > 0.12 else f"foot_{s}", "metal", rings=2, segs=6)
        if strap:       # under the sole, in front of the heel
            x0 = float(b.fig.J[f"foot_{s}"][0])
            q = [v3(x0 + 0.043 * c, y, 0.012) for c, y in ((-1, 0.055), (-1.02, 0.022), (1.02, 0.022), (1, 0.055))]
            for i, j in ((0, 1), (2, 3)):
                b.seg(q[i], q[j], 0.018, 0.004, strap, f"foot_{s}", out=(q[i][0] - x0, 0, 0))


def cuff(b: Body, s, color, t0, t1, flare=0.016, gap=0.006, rim=None):
    """The wide cuff of a gauntlet over the sleeve, open towards the elbow."""
    b.limb_band(s, "forearm", t0, t1, color, gap=gap, lip=0.004, grow0=flare, grow=0.002)
    if rim:
        L = b.limb_shape[f"forearm_{s}"].L
        b.limb_band(s, "forearm", t0 - 0.002 / L, t0 + 0.014 / L, rim, gap=gap + flare * 0.92, lip=0.003)


def stand_tabs(b: Body, color, pip="steel", at=0.42, w=0.17):
    """A patch on either side of a stand collar."""
    th, top = b._collar_top
    n0 = len(b.g.chunks["cloth"])
    for sx in (1, -1):
        a = np.linspace(sx * at - w, sx * at + w, 4)
        q = np.stack([np.interp(a, th[np.argsort(th)], top[np.argsort(th), k], period=2 * math.pi) for k in range(3)], -1)
        lo = b.neck_loop(a)
        out = np.stack([np.sin(a), np.full(4, 0.15), np.cos(a)], -1)
        R = np.stack([lo * (1 - t) + q * t + out * 0.0065 for t in (0.86, 0.58, 0.30)])
        W = np.zeros((3, 4, len(b.sk.names)))
        W[..., b.sk.idx("chest")], W[..., b.sk.idx("neck")] = 0.75, 0.25
        b.grid(R, color, thick=0.003, W=W, out=(0, R[1, 0, 1], b.neck_z), inner=False)
        c = 0.5 * (R[1, 1] + R[1, 2]) + out[1] * 0.002
        b.ball((c[0], float(people.mannequin_y(c[1])), c[2]), (0.0055, 0.0055, 0.0035), pip, "chest", "metal", rings=2, segs=6)
    for c in b.g.chunks["cloth"][n0:]:
        c["owner"] = "chest"


def cord(b: Body, pts, r, color, joint, mat="cloth", sides=5, twist=0.0, caps=True):
    """A cord, a rope or a fine chain through exactly these points (twist: it swells and narrows along its way)."""
    P = [v3(p) for p in pts]
    n = len(P)
    rows, u = [], None
    for i in range(n):
        d = normalize(P[min(i + 1, n - 1)] - P[max(i - 1, 0)])
        if u is None:
            u = normalize(np.cross(d, v3(1, 0, 0) if abs(d[0]) < 0.9 else v3(0, 1, 0)))
        u = normalize(u - d * float(u @ d))
        w = np.cross(d, u)
        q = r * (1.0 + twist * (1 if i % 2 else -1))
        rows.append([P[i] + (u * math.cos(a) + w * math.sin(a)) * q for a in 2 * math.pi * np.arange(sides) / sides])
    b.loft(rows, color, joint, mat, cap0=caps, cap1=caps, subdiv=0)


def wound(b: Body, color, dark, y0, y1, half=122.0, off=0.009, turns=3, h=0.0065, slant=0.006, seed=1, na=25):
    """Cloth wound round the lower face from height y0 to y1: `turns` turns, each lapping over the one below it, not quite level."""
    g = np.random.default_rng(seed)
    a = np.radians(np.linspace(-half, half, na))
    ph = g.uniform(0, 6, (turns + 1, 2))
    edge = lambda k: y0 + (y1 - y0) * k / turns + slant * (-1) ** k * np.sin(a) + 0.0035 * np.sin(2.2 * a + ph[k, 0]) * (0 < k < turns)
    Y, out, seam = [], [], []
    for k in range(turns):
        for t, d in ((0.0, 1.0), (0.12, 1.12), (0.55, 0.62), (1.0, 0.05)):
            Y.append(edge(k) + (edge(k + 1) - edge(k)) * t)
            out.append(off + h * d * (1.0 + 0.35 * np.sin(3.0 * a + ph[k, 1])))
            seam.append(t == 1.0 or (k == 0 and t == 0.0))
    R, _ = moulded(b, a[None], np.array(Y), np.array(out), 14, give=0.4, slack=0.001, flat=0.25, level=True)
    with shut(b):
        hat_grid(b, R[::-1], color, thick=0.007, edge=dark, inner=False, colors=lambda i, j: dark if seam[len(R) - 2 - i] else color)


def muffler(b: Body, color, dark, seed=5):
    """A long scarf wound three times over nose and mouth and once round the neck."""
    wound(b, color, dark, 1.566, 1.690, seed=seed)
    with shut(b):
        b.scarf(color, top=1.566, dark=dark, thick=0.036, spread=0.058, dip=0.018, gap=0.004, folds=3, amount=0.0060, seed=seed)


# ---------------------------------------------------------------------------
# 1. Works Guard
# ---------------------------------------------------------------------------

def spanner(b: Body, p, d, n, joint, L=0.38, color="steel"):
    """A big open-ended spanner lying along d from p (its lower end), its broad side facing n."""
    d, n = normalize(v3(d)), normalize(v3(n))
    F = np.column_stack([np.cross(d, n), d, n])
    q = lambda x, y, z=0.0: v3(p) + F @ v3(x, y, z)
    b.rbox(q(0, L / 2), (0.030, L - 0.030, 0.012), color, joint, "metal", bevel=0.004, rot=F)
    b.rbox(q(0, L / 2, 0.0062), (0.013, L - 0.130, 0.003), "steel_dark", joint, "metal", bevel=0.001, rot=F)
    for y, sg, k in ((0.0, -1, 1.0), (L, 1, 0.84)):
        Q = F @ rot_z(0.26 * sg)
        c = q(0, y)
        b.rbox(c, (0.068 * k, 0.034 * k, 0.017), color, joint, "metal", bevel=0.006, rot=Q)
        for sx in (1, -1):          # the two jaws
            b.rbox(c + Q @ v3(sx * 0.0255 * k, sg * 0.032 * k, 0), (0.021 * k, 0.056 * k, 0.017), color, joint, "metal", bevel=0.005, rot=Q @ rot_z(sx * sg * -0.06))


def lantern(b: Body, p, joint, k=1.0, metal="brass_helmet_dark", lit="glow_orange"):
    """A miner's lamp hanging from its ring at p."""
    Y = (0, 1, 0)
    o = v3(p) - v3(0, 0.205 * k, 0)
    b.revolve(o, Y, [(0.0, 0.0), (0.036 * k, 0.0), (0.039 * k, 0.004 * k), (0.039 * k, 0.040 * k), (0.033 * k, 0.047 * k), (0.030 * k, 0.048 * k)], metal, joint, "metal", segs=12)
    b.revolve(o, Y, [(0.0270 * k, 0.046 * k), (0.0285 * k, 0.060 * k), (0.0285 * k, 0.098 * k), (0.0270 * k, 0.112 * k)], lit, joint, "glow", segs=10)
    b.revolve(o, Y, [(0.036 * k, 0.108 * k), (0.039 * k, 0.112 * k), (0.037 * k, 0.122 * k), (0.022 * k, 0.142 * k), (0.022 * k, 0.154 * k), (0.026 * k, 0.158 * k), (0.012 * k, 0.168 * k), (0.0, 0.170 * k)],
              metal, joint, "metal", segs=12)
    for i in range(4):              # the bars of its cage
        a = math.pi * (0.25 + 0.5 * i)
        q = o + v3(math.cos(a), 0, math.sin(a)) * 0.0345 * k
        b.tube(q + v3(0, 0.042 * k, 0), q + v3(0, 0.114 * k, 0), 0.0030 * k, 0.0030 * k, "steel_dark", joint, "metal", sides=4, caps=False)
    ring(b, o + v3(0, 0.186 * k, 0), (0.3, 0, 1), 0.019 * k, 0.0030 * k, "steel_dark", joint, segs=10, sides=5)


def build_works():
    sk = make_skeleton(build="big")
    b = Body(sk)
    A, AF = "apron_hide", "apron_hide_fold"
    b.human(muscle=0.80, weight=0.62, arm=1.06, leg=1.04, width=1.05, depth=1.08, loose=1.2, folds=("work", "work"))
    b.torso("uniform", "uniform", "uniform_dark")
    b.limbs("uniform", "uniform", "leather", "trousers", "trousers", "black", boot_top=0.36, boot="laced", laces="charcoal", worn=True)
    # the apron, drawn in under the belt; its straps cross on the back
    b.belt(1.0, 1.052, 0.017, "black")
    b.apron(A, top=1.425, bib=0.128, waist=0.180, length=0.525, wrap=80.0, flare=0.050, folds=5, depth=0.010, thick=0.008, edge=AF, seed=8)
    for sx in (1, -1):
        torso_strap(b, sx * 0.104, 1.46, -sx * 0.085, 1.05, 0.034, "leather", inflate=0.0055 + 0.001 * sx, thick=0.006, front=1.405, over=1.62)
        q = b.drape([(sx * 0.080, 1.412), (sx * 0.080, 1.410)], gap=0.001, n=2)[0]
        b.ball(q, (0.010, 0.010, 0.006), "steel", "chest", "metal", rings=3, segs=8)
    buckle(b, 1.026, "steel", "spine", 0.021, w=0.056, h=0.046)
    for x, w in ((0.118, 0.072), (-0.118, 0.072)):
        pouch(b, x, 1.0, "black", "spine", 0.021, w=w, h=0.060, d=0.036)
    for x, y, w, h, t, j in ((0.062, 1.32, 0.056, 0.034, 0.5, "chest"), (-0.066, 1.20, 0.048, 0.044, -0.3, "spine")):
        b.patch(x, y, w, h, AF, j, inflate=0.0185, thick=0.002, tilt=t)     # scorched
    with shut(b):
        armband(b, "red", "white")
    # heavy gauntlets
    for s in ("L", "R"):
        cuff(b, s, "leather", 0.52, 1.02, flare=0.020, gap=0.007, rim="leather_worn")
    # head: a hood, a scarf wound over nose and mouth, the goggles over the eyes
    b.neck_head("hood_dark", face=False, ears=False, top=1.80, neck_r=1.12)
    muffler(b, "asbestos", "asbestos_dark")
    bare_under(b, 1.590, 1.672, 100)
    for sx in (1, -1):
        p = v3(sx * 0.0365, 1.702, b.hs.z(sx * 0.0365, 1.702) + 0.006)
        eyepiece(b, p, v3(sx * 0.20, 0.0, 1.0), 0.0275, "steel_dark", "lens_dark", depth=0.022, pad="leather", segs=18)
    p = v3(0, 1.706, b.hs.z(0, 1.706) + 0.018)
    b.tube(p - v3(0.012, 0, 0), p + v3(0.012, 0, 0), 0.0048, 0.0048, "steel_dark", "head", "metal", sides=6)
    head_strap(b, 1.703, 1.712, 34, "leather", w=0.024, lift=0.005)
    # a flat round steel helmet, a leather cloth at the neck
    base, R = brim_helmet(b, [(0.0, 0.010), (0.100, 0.004), (0.112, -0.006), (0.166, -0.030), (0.1705, -0.0285), (0.1695, -0.0245), (0.150, -0.0150), (0.1255, 0.0020), (0.1205, 0.0120), (0.1185, 0.030),
                              (0.111, 0.054), (0.094, 0.073), (0.064, 0.0865), (0.030, 0.0925), (0.0, 0.0935)], ["black", "black", "black", "gunmetal", "gunmetal"] + ["steel_dark"] * 9,
                          1.756, tilt=-3.0, segs=28)
    b.sheet([(1.744, 0, -0.010, 0.112, 0.120, 188, 352), (1.690, 0, -0.020, 0.119, 0.129, 190, 350), (1.625, 0, -0.030, 0.131, 0.142, 194, 346), (1.560, 0, -0.040, 0.146, 0.156, 197, 343)], A, "head",
            thick=0.008, segs=16, top=True)
    n = R @ normalize(v3(0, 0.42, 1))
    gear_badge(b, base + R @ v3(0, 0.040, 0.1175), n, 0.0215, "head", up=R @ v3(0, 1, 0))
    for sx in (1, -1):
        b.ball(base + R @ v3(sx * 0.1140, 0.022, 0.0), (0.005, 0.006, 0.006), "steel", "head", "metal", rings=2, segs=6)
    # on the belt: a lantern at the left side, a big spanner across the small of the back
    q = b.ts.point(math.radians(-16), 1.02, 0.050)
    b.strap([b.ts.point(math.radians(-16), 1.045, 0.020), b.ts.point(math.radians(-16), 1.035, 0.040), q + v3(0, -0.012, 0)], 0.018, 0.005, "leather", "hips", outs=[(1, 0.3, -0.2)] * 2)
    lantern(b, q, "hips", k=1.05)
    p0, F0 = b.on(-0.135, 0.945, -1, 0.029)
    p1, F1 = b.on(0.105, 1.165, -1, 0.029)
    n = normalize(F0[:, 2] + F1[:, 2])
    spanner(b, p0, p1 - p0, n, "spine", L=0.40)
    c = p0 + (p1 - p0) * 0.36                   # the loop that holds it at the belt
    b.strap([c + v3(-0.030, 0.030, 0.012), c + v3(-0.012, 0.016, 0) + n * 0.013, c + v3(0.012, -0.016, 0) + n * 0.013, c + v3(0.030, -0.030, 0.012)], 0.030, 0.005, "leather", "spine", outs=[tuple(n)] * 3)
    rifle(b)
    return sk, b.g


# ---------------------------------------------------------------------------
# 2. Warder of Blackwater Prison
# ---------------------------------------------------------------------------

def mantle(b: Body, color, hem=1.245, side=0.0, front=0.30, gap=0.014, folds=13, depth=0.010, flare=0.012, trim=None, seed=3, nr=9, nc=36):
    """A short cape round the shoulders, open in front (half the gap there in radians), down to the height `hem` (figure; `side`: how much
    higher it ends over the arms). It hangs from the outermost line of shoulders and arms and moves with whatever it lies on."""
    from scipy.ndimage import gaussian_filter
    D = b.dressed
    P = D.P[(D.P[:, 1] > hem - 0.05) & (D.P[:, 1] < 1.60)]
    z0 = b.neck_z
    ang, rad = np.arctan2(P[:, 0], P[:, 2] - z0), np.hypot(P[:, 0], P[:, 2] - z0)
    col = np.linspace(front, 2 * math.pi - front, nc)
    th = np.where(col > math.pi, col - 2 * math.pi, col)
    lp = b.neck_loop(th)
    rn = np.hypot(lp[:, 0], lp[:, 2] - z0)
    rows = []
    v = np.linspace(0, 1, nr)
    for j, t in enumerate(th):          # its line from the collar over the shoulder and down, spanning the hollows
        near = np.abs((ang - t + math.pi) % (2 * math.pi) - math.pi) < math.radians(8)
        q = np.stack([rad[near], P[near, 1]], 1)
        q = q[q[:, 0] > rn[j]]
        far = float(np.percentile(q[:, 0], 99.5))
        r = np.linspace(rn[j], far, 26)
        top = np.array([q[q[:, 0] >= x - 1e-6][:, 1].max() for x in r])
        top[0] = lp[j, 1]
        h = people.hull(np.concatenate([np.stack([r, top], 1), [[rn[j], 0.0], [far, 0.0]]]))
        up = h[(h[:, 1] > hem)]
        up = up[np.lexsort((-up[:, 1], up[:, 0]))]
        line = np.concatenate([up, [[far, hem]]])
        s_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
        rows.append(np.stack([np.interp(v * s_[-1], s_, line[:, k]) for k in (0, 1)], 1))
    L = np.array(rows).transpose(1, 0, 2)                    # (rows, columns, (radius, height))
    pad = np.concatenate([L[:, :1]] * 3 + [L] + [L[:, -1:]] * 3, 1)
    L = np.stack([gaussian_filter(pad[..., k], (0.7, 1.6), mode="nearest") for k in (0, 1)], -1)[:, 3:-3]
    L[-1, :, 1] = hem
    L[..., 1] = L[..., 1] + side * v[:, None] ** 1.5 * np.abs(np.sin(th))[None] ** 1.5
    g = np.random.default_rng(seed)
    ph = g.uniform(0, 6, 3)
    w = 0.5 * np.sin(folds * col + ph[0] + 0.7 * np.sin(2 * col + ph[1])) + 0.35 * np.sin(folds * 1.7 * col + ph[2])
    f = v[:, None] ** 1.6
    r = L[..., 0] + flare * f + depth * f * w[None]
    R = np.stack([r * np.sin(th), L[..., 1] + 0.004 * f * w[None], z0 + r * np.cos(th)], -1)
    for _ in range(3):                  # clear of everything under it
        q, n, _ = D.near(R.reshape(-1, 3))
        d = np.einsum("ij,ij->i", R.reshape(-1, 3) - q, n)
        need = np.where(np.linalg.norm(R.reshape(-1, 3) - q, axis=1) < 0.05, np.maximum(gap * np.repeat(0.35 + 0.65 * np.minimum(v * 4, 1), nc) - d, 0), 0)
        R = R + (n * need[:, None]).reshape(R.shape)
    W = D.near(R.reshape(-1, 3))[2].reshape(nr, nc, -1)
    for S, sx in (("L", 1.0), ("R", -1.0)):         # what hangs in front of an arm is lifted by it
        k = H.smooth(sx * th, math.radians(24), math.radians(58)) * (1 - H.smooth(sx * th, math.radians(96), math.radians(128)))
        k = k[None] * H.smooth(1.475 - R[..., 1], 0.0, 0.075)
        i = b.sk.idx(f"upperarm_{S}")
        have = W[..., i]
        k = np.maximum(k - have, 0) / np.maximum(1 - have, 1e-6)
        W = W * (1 - k)[..., None]
        W[..., i] += k
    W = gaussian_filter(np.concatenate([W[:, :1]] * 3 + [W] + [W[:, -1:]] * 3, 1), (0.8, 1.2, 0), mode="nearest")[:, 3:-3]
    for c in b.g.chunks["cloth"]:
        if c.get("off") is not None:
            p, n = c["pos"] / b.s, c["nrm"].astype(float)
            on = H.smooth(p[:, 1], hem + side * 0.6 - 0.01, hem + side * 0.6 + 0.05)
            c["off"] = c["off"] - n * (on * np.maximum(np.einsum("ij,ij->i", c["off"], n) + 0.011, 0) * b.s)[:, None]
    n0 = len(b.g.chunks["cloth"])
    b.grid(R, color, inner=C.FOLD.get(color, color), thick=0.005, W=W, out=(0, 1.40, z0), rim=0.45, edge=trim,
           colors=(lambda i, j: trim if trim and (i == nr - 2 or j in (0, nc - 2)) else color), cover=np.full((nr, nc), 0.010))
    for c in b.g.chunks["cloth"][n0:]:
        c["owner"] = "chest"            # it stays with the body, whatever happens to the arms (gen_gore)


def key_ring(b: Body, c, joint, out, n=5, R=0.044, metal="brass_helmet_dark"):
    """A gaoler's ring with old, big keys hanging from it."""
    ring(b, c, out, R, 0.0042, "steel", joint, segs=16, sides=5)
    F = frame(normalize(v3(out)), (0, 1, 0))
    for i in range(n):
        a = math.radians(-90 + (i - (n - 1) / 2) * 27)
        p = v3(c) + F @ v3(math.cos(a) * R, math.sin(a) * R, 0.004 * (i % 2))
        d = normalize(F @ v3(0.36 * math.cos(a), -1.0, 0.0))
        L = 0.078 + 0.012 * ((i * 2) % 3)
        col = metal if i % 2 else "steel"
        q = lambda t: p + d * t
        ring(b, q(0.013), F @ v3(0, 0, 1) if i % 2 else F @ v3(0.7, 0, 0.7), 0.0125, 0.0034, col, joint, segs=8, sides=4)
        b.tube(q(0.024), q(L), 0.0040, 0.0036, col, joint, "metal", sides=5)
        side = np.cross(d, F[:, 2])
        for t in (L - 0.006, L - 0.022):
            b.rbox(q(t) + side * 0.010, (0.016, 0.009, 0.0045), col, joint, "metal", bevel=0.001, rot=np.column_stack([side, d, np.cross(side, d)]))


def truncheon(b: Body, p, d, joint, L=0.36, color="black"):
    """A turned wooden truncheon hanging by its thong: p its upper end."""
    b.revolve(p, d, [(0.0, 0.0), (0.017, 0.003), (0.020, 0.012), (0.016, 0.022), (0.0145, 0.034), (0.016, 0.060), (0.0145, 0.086), (0.0165, 0.112), (0.021, 0.118), (0.0185, 0.126),
                     (0.0195, L - 0.030), (0.0165, L - 0.008), (0.0, L)], color, joint, "metal", segs=10,
              colors=[color] * 8 + ["steel"] + [color] * 3)


def half_mask(b: Body, color="steel_dark", rivets="steel", trim="gunmetal"):
    """A plate of steel over nose, mouth and jaw, riveted along its edge, with a round grille to speak and breathe through."""
    na, nr = 23, 9
    ang = np.linspace(-90, 90, na)
    lo = 1.572 + 0.034 * (np.abs(ang) / 90.0) ** 2.0
    hi = 1.686 - 0.026 * np.minimum(np.abs(ang) / 60.0, 1.0) ** 1.5 + 0.008 * np.exp(-(ang / 15.0) ** 2)
    keel = 0.007 * np.exp(-(ang / 13.0) ** 2)[None] * np.sin(np.linspace(0.15, 0.85, nr) * math.pi)[:, None]
    R, d = moulded(b, np.radians(ang)[None], lo + (hi - lo) * np.linspace(0, 1, nr)[:, None], 0.0095 + keel, 60, give=0.6, slack=0.001, flat=0.30)
    hat_grid(b, R[::-1], color, "metal", thick=0.005, edge=trim, inner="black")
    for i, j in [(0, k) for k in range(2, na - 2, 3)] + [(nr - 1, k) for k in range(1, na - 1, 3)] + [(3, 0), (6, 0), (3, na - 1), (6, na - 1)]:
        jj = min(max(j, 1), na - 2)
        p = R[i, jj] * 0.78 + R[min(max(i, 1), nr - 2), jj] * 0.22
        b.ball(p + d[i, jj] * 0.0008, (0.0046, 0.0046, 0.0046), rivets, "head", "metal", rings=2, segs=6)
    p, n = b.mask_point(0.0, 1.628)
    n = normalize(n * 0.4 + v3(0, -0.10, 1.0) * 0.6)
    F = frame(n, (0, 1, 0))
    b.revolve(p - n * 0.006, n, [(0.0285, 0.0), (0.0300, 0.005), (0.0300, 0.010), (0.0275, 0.013), (0.0235, 0.013), (0.0225, 0.010)], rivets, "head", "metal", segs=18)
    b.revolve(p + n * 0.0035, n, [(0.0230, 0.0), (0.012, 0.0024), (0.0, 0.0030)], "black", "head", segs=14)
    for k in range(-2, 3):          # the bars of the grille
        x = 0.0075 * k
        w = math.sqrt(0.0225 ** 2 - x * x)
        b.rbox(p + F @ v3(0, x, 0.0070), (2 * w, 0.0026, 0.0026), rivets, "head", "metal", bevel=0.0008, rot=F)


def spectacles(b: Body, r=0.0255, lens="lens_dark", rim="steel", x=0.0345, y=1.703):
    """Round dark glasses with thin steel rims."""
    for sx in (1, -1):
        p = v3(sx * x, y, b.hs.z(sx * x, y) + 0.013)
        n = normalize(v3(sx * 0.13, 0.03, 1))
        F = frame(n, (0, 1, 0))
        b.revolve(p, n, [(0.0, -0.0014), (r * 0.96, -0.0012), (r * 0.96, -0.0010), (r * 0.66, 0.0026), (r * 0.33, 0.0044), (0.0, 0.0050)], lens, "head", "metal", segs=16)
        ring(b, p, n, r, 0.0024, rim, "head", segs=16, sides=5)
        q = [p + F @ v3(sx * r * 0.99, 0.004, -0.001)] + [b.hs.point(math.radians(90 - sx * a), 1.708 - 0.00005 * a, 0.004) for a in (62, 82, 104)]
        b.tube_path(q, [0.0021] * 4, rim, "head", "metal", sides=5)
    z = b.hs.z(0, y) + 0.016
    b.tube_path([v3(-0.0105, y + 0.004, z - 0.002), v3(0, y + 0.009, z + 0.002), v3(0.0105, y + 0.004, z - 0.002)], [0.0023] * 3, rim, "head", "metal", sides=5)


def build_warder():
    sk = make_skeleton()
    b = Body(sk)
    b.human(muscle=0.55, weight=0.25, loose=1.15, folds=("heavy", "uniform"))
    b.torso("uniform", "uniform", "uniform_dark")
    b.limbs("uniform", "uniform", "black", "trousers", "trousers", "black", boot_top=0.42, cuff="uniform_dark")
    b.belt(1.0, 1.058, 0.012, "black")
    with shut(b):
        b.coat("uniform", length=0.50, flare=0.074, folds=8, depth=0.028, lining="uniform_dark", hem="uniform_dark", opening=0.085, back=0.040, pleat=None, seed=11)
    for sx in (1, -1):
        for y, j in ((1.10, "spine"), (1.175, "spine"), (1.25, "chest"), (1.325, "chest")):
            b.button(sx * 0.044, y, "steel", j, 0.0082, inflate=0.001)
    buckle(b, 1.029, "steel", "spine", 0.016, w=0.054, h=0.046)
    pouch(b, 0.108, 1.0, "black", "spine", 0.016, w=0.070, h=0.060, d=0.038)
    pouch(b, -0.108, 1.0, "black", "spine", 0.016, w=0.070, h=0.060, d=0.038)
    b.collar("uniform_dark", h=0.058, gap=0.011, thick=0.005, piping="red_dark")
    mantle(b, "army", hem=1.255, side=0.050, front=0.20, gap=0.017, trim="red_dark", seed=4)
    with shut(b):
        armband(b, "red", "white", drop=0.145)
    # the whistle on its chain
    line = b.drape([(-0.092, 1.350), (-0.040, 1.300), (0.030, 1.312), (0.086, 1.372)], gap=0.006, n=17)
    cord(b, line, 0.0036, "steel", "chest", "metal", sides=5, twist=0.30)
    p = line[7] + v3(0, -0.004, 0.004)
    b.capsule(p, p + v3(0.004, -0.040, 0.006), 0.0085, 0.0085, "steel", "chest", "metal", sides=8, rings=1)
    b.rbox(p + v3(0.012, -0.030, 0.008), (0.018, 0.016, 0.012), "steel", "chest", "metal", bevel=0.003)
    # head: a hood, glasses, the steel over the mouth, the cap
    b.neck_head("hood_dark", face=False, ears=False, top=1.80, neck_r=1.12)
    half_mask(b)
    spectacles(b)
    head_strap(b, 1.655, 1.690, 92, "black", w=0.018, lift=0.004)
    b.peaked_cap("uniform", "army", "black", None, h=0.112, top_r=0.146, saddle=0.034, piping="red_dark", base_y=1.768, cord="steel")
    R = rot_x(math.radians(-3.0))
    gear_badge(b, v3(0, 1.768, -0.004) + R @ v3(0, 0.0240, 0.1150), R @ v3(0, 0.02, 1.0), 0.0200, "head")
    # keys and truncheon, both on the left side (the right one belongs to the rifle): they hang on the coat and swing with it
    q = b.ts.point(math.radians(27), 1.0, 0.026)
    out = normalize(v3(math.cos(math.radians(27)), 0.1, math.sin(math.radians(27))))
    b.strap([q + v3(0, 0.050, 0) - out * 0.006, q + out * 0.004, q + v3(0, -0.028, 0) + out * 0.012], 0.022, 0.005, "leather", "hips", outs=[tuple(out)] * 2)
    with hung(b, q + v3(0, -0.090, 0)):
        key_ring(b, q + v3(0, -0.060, 0) + out * 0.022, "hips", out)
    a = math.radians(-24)
    q, out = b.ts.point(a, 1.02, 0.032), v3(math.cos(a), 0, math.sin(a))
    side = v3(-out[2], 0, out[0])
    with hung(b, q + v3(0, -0.130, 0)):
        truncheon(b, q + v3(0, 0.055, 0), v3(0.17, -1.0, -0.12), "hips")
    b.strap([q - out * 0.006 + side * 0.022 + v3(0, 0.026, 0), q + out * 0.024 + v3(0, 0.006, 0), q - out * 0.006 - side * 0.022 + v3(0, 0.026, 0)], 0.026, 0.005, "leather", "hips",
            outs=[tuple(out + side * 0.6), tuple(out - side * 0.6)])
    rifle(b)
    return sk, b.g


# ---------------------------------------------------------------------------
# 3. Propaganda company of Radio Kaldor
# ---------------------------------------------------------------------------

class Hinge:
    """The loudspeaker on its bracket: when its bearer falls on his back it folds down over his left shoulder, so that it neither props him up
    nor sticks in the ground (glb._finish asks skel.chain)."""

    def __init__(self, bone, points, way, to):
        """points: the horn at rest; way: where it points then, to: where it points folded up."""
        self.bone, self.points = bone, np.asarray(points, float)
        a, c = normalize(v3(way)), normalize(v3(to))
        self.axis, self.most = normalize(np.cross(a, c)), math.acos(float(a @ c))

    def shown(self, an, times):
        return {}

    def turn(self, t):
        x, y, z = self.axis
        K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
        return np.eye(3) + math.sin(t) * K + (1 - math.cos(t)) * K @ K

    def apply(self, skel, frames, an):
        P = self.points - skel.gpos[self.bone]
        turns = np.linspace(0.0, self.most, 15)
        Q = np.stack([P @ self.turn(t).T for t in turns])           # (turns, points, 3)
        up = [self.bone]
        while skel.parent[up[-1]] is not None:
            up.append(skel.parent[up[-1]])
        want = []
        for local, off in frames:
            G, p = local[up[-1]], skel.gpos[up[-1]] + off
            for b in up[-2::-1]:
                p = p + G @ skel.local(b)
                G = G @ (local[b] if b != self.bone else np.eye(3))
            low = (p[1] + Q @ G[1]).min(1) - 0.012                  # how high its lowest point is at every turn
            ok = np.nonzero(low >= 0)[0]
            want.append(turns[ok[0]] if len(ok) else turns[-1])
        w = np.array(want)
        if w.max() < 1e-3:
            return frames
        k = max(1, int(round(0.05 * (len(frames) - 1) / an.length)))
        wide = np.array([w[max(0, i - k):i + k + 1].max() for i in range(len(w))])
        ker = np.exp(-0.5 * (np.arange(-2 * k, 2 * k + 1) / (0.8 * k)) ** 2)
        w = np.convolve(np.pad(wide, 2 * k, mode="edge"), ker / ker.sum(), "valid")
        return [({**local, self.bone: self.turn(float(t)) @ local[self.bone]}, off) for (local, off), t in zip(frames, w)]


def parade_mask(b: Body, color=ENAMEL):
    """A smooth enamelled face without a mouth, two narrow slits to look through."""
    #        height, half width, depth in front
    prof = ((1.564, 0.036, 0.086), (1.578, 0.056, 0.104), (1.602, 0.0755, 0.1165), (1.640, 0.0905, 0.1240), (1.676, 0.0990, 0.1265), (1.706, 0.1015, 0.1245), (1.736, 0.0995, 0.1195), (1.762, 0.0950, 0.1125))
    ys = np.interp(np.linspace(0, 1, 17), np.linspace(0, 1, len(prof)), [q[0] for q in prof])
    sw, fd = (tailor.curve(ys, [(q[0], q[k]) for q in prof]) for k in (1, 2))
    bell = lambda x, w: np.exp(-(x / w) ** 2)

    def at(a, y, up=0.0):
        """Where the mask is at `a` degrees from the front and height y, `up` in front of it."""
        a, y = np.broadcast_arrays(np.asarray(a, float), np.asarray(y, float))
        q = np.radians(a)
        d = 0.0065 * bell(a, 8.0) * np.clip((1.714 - y) / 0.055, 0, 1) * np.clip((y - 1.640) / 0.012, 0, 1)          # the bridge of the nose
        d = d + 0.0045 * bell(y - 1.7235, 0.008) * bell(np.abs(a) - 22, 22.0) - 0.0055 * bell(y - 1.7005, 0.0105) * bell(np.abs(a) - 20, 13.0)
        d = d + 0.0035 * bell(y - 1.590, 0.012) * bell(a, 17.0) + up
        return np.stack([np.interp(y, ys, sw) * np.sin(q) + d * np.sin(q), y, -0.004 + np.interp(y, ys, fd) * np.cos(q) + d * np.cos(q)], -1)
    R = at(np.linspace(-97, 97, 25)[None], ys[:, None])
    b._mask = R
    b._under_mask(R)
    hat_grid(b, R[::-1], color, "metal", thick=0.007, inner="black", edge="black")
    for sx in (1, -1):
        u = np.linspace(-1, 1, 9)
        half = 0.0050 * np.maximum(1 - np.abs(u) ** 2.4, 0) ** 0.6
        Q = np.stack([at(sx * (20.5 + 12.5 * u), 1.7005 + 0.0028 * u + v * half, 0.0028) for v in (1.0, 0.0, -1.0)])
        hat_grid(b, Q[:, ::sx], "black", thick=0.0, inner=False, out=(0, 1.70, 0.0))


def poster_quiver(b: Body, c, d, joint, color="leather", L=0.27, r=0.052):
    """A round case with rolled posters standing in it: c its foot, d the way it points."""
    d = normalize(v3(d))
    band = lambda h: [(r, h), (r * 1.06, h + 0.002), (r * 1.06, h + 0.020), (r, h + 0.022)]
    b.revolve(c, d, [(0.0, 0.0), (r * 0.90, 0.002), (r, 0.012)] + band(L * 0.18) + band(L * 0.80) + [(r * 1.02, L), (r * 0.93, L + 0.002), (r * 0.90, L - 0.03), (0.0, L - 0.03)], color, joint, segs=12,
              colors=[color] * 3 + ["black"] * 3 + [color] + ["black"] * 3 + [color, "brown_dark", "black", "black"])
    F = frame(d, (0, 0, 1) if abs(d[2]) < 0.9 else (1, 0, 0))
    for x, y, h, k, col in ((0.026, 0.004, 0.150, 1.05, "red"), (-0.018, 0.022, 0.185, 1.12, "red_dark"), (0.004, -0.026, 0.125, 1.05, "red_dark"), (-0.027, -0.012, 0.140, 0.95, "red")):
        o = v3(c) + d * (L - 0.05) + F @ v3(x, y, 0)
        e = normalize(d + F @ v3(x, y, 0) * 1.6)
        q = 0.0175 * k
        t = h * 0.55 + 0.05
        b.revolve(o, e, [(0.0, 0.0), (q, 0.0), (q, t), (q + 0.0016, t + 0.001), (q + 0.0016, t + 0.013), (q, t + 0.014), (q, h + 0.05), (q * 0.86, h + 0.0515), (q * 0.80, h + 0.030), (0.0, h + 0.028)],
                  "paint_cream", joint, segs=9, colors=["paint_cream"] * 2 + [col] * 3 + ["paint_cream"] * 2 + ["cream_fold", "black"])


HORN = (0.36, 0.76, -0.54)       # where the horn points: up and back, a little to the left, so that it shows beside his head


def loudspeaker(b: Body):
    """The horn on its frame: amplifier and batteries in a case on the back, the horn on a bracket over the left shoulder blade (bone "horn"),
    looking up and back."""
    p, R = b.on(0, 1.285, -1, 0.0)
    q = lambda x, y, z: p + R @ v3(x, y, z)
    for sx in (1, -1):              # the tubes of the frame
        b.tube(q(sx * 0.115, -0.205, 0.020), q(sx * 0.115, 0.185, 0.020), 0.0095, 0.0095, "steel_dark", "chest", "metal", sides=6)
    for y in (-0.195, 0.175):
        b.tube(q(-0.115, y, 0.020), q(0.115, y, 0.020), 0.0085, 0.0085, "steel_dark", "chest", "metal", sides=6)
    b.rbox(q(0, -0.075, 0.082), (0.255, 0.215, 0.105), "uniform_dark", "chest", "metal", bevel=0.014, rot=R)
    b.rbox(q(0, -0.075, 0.135), (0.205, 0.165, 0.008), "steel_dark", "chest", "metal", bevel=0.004, rot=R)
    for x, y, r_ in ((-0.060, -0.045, 0.024), (0.0, -0.045, 0.018), (0.055, -0.045, 0.018)):        # dials
        b.revolve(q(x, y, 0.139), R[:, 2], [(r_, 0.0), (r_, 0.005), (r_ * 0.82, 0.007), (0.0, 0.0075)], "steel", "chest", "metal", segs=10, colors=["steel", "steel", "white" if x < 0 else "black"])
    for k in range(4):              # cooling slots
        b.rbox(q(-0.045 + 0.030 * k, -0.115, 0.1395), (0.015, 0.045, 0.003), "black", "chest", bevel=0.001, rot=R)
    b.rbox(q(0, 0.060, 0.070), (0.230, 0.050, 0.085), "army", "chest", bevel=0.014, rot=R)          # a pouch of cable over it
    # the bracket and the horn itself
    o = b.sk.gpos["horn"] / b.s
    o = v3(o[0], float(people.mannequin_y(o[1])), o[2])
    b.tube(q(-0.045, 0.075, 0.060), o + v3(-0.026, -0.012, 0), 0.0085, 0.0085, "steel_dark", "chest", "metal", sides=6)
    b.tube(q(0.045, 0.075, 0.060), o + v3(0.026, -0.012, 0), 0.0085, 0.0085, "steel_dark", "chest", "metal", sides=6)
    b.capsule(o + v3(-0.036, 0, 0), o + v3(0.036, 0, 0), 0.0125, 0.0125, "steel", "horn", "metal", sides=8, rings=1)
    ax = normalize(v3(HORN))
    k0 = o - ax * 0.070
    b.revolve(k0, ax, [(0.0, 0.0), (0.040, 0.002), (0.046, 0.010), (0.046, 0.062), (0.040, 0.072), (0.020, 0.080)], "gunmetal", "horn", "metal", segs=14)
    prof = [(0.0195, 0.072), (0.0230, 0.120), (0.0310, 0.175), (0.0440, 0.225), (0.0660, 0.272), (0.0980, 0.312), (0.1380, 0.340), (0.1660, 0.352)]
    lip = [(0.1705, 0.354), (0.1715, 0.359), (0.1670, 0.362)]
    ins = [(r_ - 0.004, h + 0.006) for r_, h in prof[::-1][:-1]] + [(0.0, 0.130)]
    al = prof + lip + ins
    n = len(prof)
    b.revolve(k0, ax, al, "white", "horn", "metal", segs=22, colors=["grey_light"] * (n - 1) + ["red"] * len(lip) + ["uniform_dark"] * (len(ins) - 2) + ["black"] * 2)
    F = frame(ax, (0, 1, 0))
    b.revolve(k0 + ax * 0.250, ax, [(0.0, 0.0), (0.015, 0.0), (0.022, 0.030), (0.017, 0.052), (0.0, 0.060)], "steel", "horn", "metal", segs=10)      # the driver's plug
    pts = [k0 + ax * h + F @ v3(math.cos(t) * r_, math.sin(t) * r_, 0) for r_, h in al[:n + 3] for t in np.linspace(0, 2 * math.pi, 9)[:-1]]
    # its cable
    c = [k0 + v3(0.030, 0.0, 0.0), k0 + v3(0.075, -0.045, -0.004), q(0.105, 0.010, 0.110), q(0.110, -0.050, 0.120)]
    cord(b, C.H_spline(c, 4), 0.0065, "black", "chest", sides=6)
    return [v3(x[0], float(people.figure_y(x[1])), x[2]) * b.s for x in pts]


def build_herald():
    sk = make_skeleton(extra=[("horn", "chest", (0.040, 1.440, -0.225))])
    b = Body(sk)
    b.human(muscle=0.40, weight=-0.10, loose=1.12, folds=("uniform", "uniform"))
    b.torso("uniform", "uniform", "uniform_dark")
    b.limbs("uniform", "uniform", LINEN, "trousers", "trousers", "black", boot_top=0.24, cuff="uniform_dark")
    b.belt(1.0, 1.058, 0.012, LINEN)
    with shut(b):
        b.tunic("uniform", length=0.20, flare=0.024, hem="uniform_dark")
    b.collar("uniform_dark", h=0.050, gap=0.009, piping=LINEN)
    for y, j in ((1.13, "spine"), (1.22, "spine"), (1.31, "chest"), (1.40, "chest")):
        b.button(0, y, "steel", j, 0.0072)
    # white belts crossed on the chest under a plate with the gear
    torso_strap(b, 0.112, 1.46, -0.128, 1.05, 0.044, LINEN, inflate=0.0085, thick=0.006)
    torso_strap(b, -0.112, 1.46, 0.128, 1.05, 0.044, LINEN, inflate=0.0135, thick=0.006)
    p, F = b.on(0, 1.268, 1, 0.0200)
    b.rbox(p, (0.060, 0.052, 0.007), "steel", "chest", "metal", bevel=0.004, rot=F)
    gear_badge(b, p + F[:, 2] * 0.0035, F[:, 2], 0.0205, "chest", color="red", eye="white")
    buckle(b, 1.029, "steel", "spine", 0.016, w=0.056, h=0.048)
    for x in (0.112, -0.112):
        pouch(b, x, 1.0, LINEN, "spine", 0.016, w=0.066, h=0.060, d=0.036)
    with shut(b):
        armband(b, "red", "white")
    stand_tabs(b, "red_dark")
    gaiters(b, LINEN, y1=0.385, buttons="black")
    # head: white all over
    b.neck_head("hood_dark", face=False, ears=False, top=1.772, neck_r=1.12)
    parade_mask(b)
    bare_under(b, 1.602, 1.755, 82)
    head_strap(b, 1.690, 1.705, 98, LINEN, w=0.016, lift=0.004)
    C.soldier_helmet(b, color=ENAMEL, decal=None)
    R = rot_x(math.radians(-7.0))
    lid(b, (0, 1.742, -0.008), R, 0.101, 0.111, 0.117)
    gear_badge(b, v3(0, 1.742, -0.008) + R @ v3(0, 0.055, 0.1205), R @ normalize(v3(0.0, 0.40, 1)), 0.0225, "head", color="red", eye="white")
    b.sk.chain = Hinge("horn", loudspeaker(b), HORN, (0.78, 0.58, 0.22))
    poster_quiver(b, v3(0.176, 0.905, -0.105), (0.16, 1.0, -0.26), "hips")
    rifle(b)
    return sk, b.g


# ---------------------------------------------------------------------------
# 4. Marine of the harbour
# ---------------------------------------------------------------------------

def sailor_cap(b: Body, top=LINEN, band="uniform_dark", ribbon="black"):
    """A flat round cap: a stiff band, a wide plate-shaped crown, two ribbons at the back."""
    R = rot_z(math.radians(-5.0)) @ rot_x(math.radians(-4.0))
    base = v3(0.004, 1.766, -0.004)
    prof = [(0.0, 0.010), (0.094, 0.004), (0.1010, -0.010), (0.1060, -0.012), (0.1075, -0.006), (0.1080, 0.024), (0.1090, 0.0265), (0.1090, 0.0300), (0.1100, 0.0320), (0.1260, 0.0370), (0.1420, 0.0450), (0.1470, 0.0520),
            (0.1480, 0.0560), (0.1455, 0.0605), (0.1330, 0.0665), (0.1080, 0.0700), (0.0700, 0.0705), (0.0300, 0.0700), (0.0, 0.0700)]
    cols = ["black", "black", "black", band, band, band, "red", band] + [top] * 10
    segs = 28
    rows = []
    for r, h in prof:
        k = min(1.0, max(0.0, (h - 0.032) / 0.02)) * min(1.0, r / 0.10)
        row = []
        for j in range(segs):
            a = 2 * math.pi * j / segs
            c, sn = math.cos(a), math.sin(a)
            row.append(base + R @ v3(r * 0.95 * c, h + k * (0.006 * sn + 0.0025 * math.sin(3 * a + 1.0)), r * (1.03 if sn > 0 else 1.06) * sn + 0.006 * k))
        rows.append(row)
    b.loft(rows, top, "head", subdiv=0, colors=cols)
    for sx in (1, -1):              # the ribbons
        q = [base + R @ v3(sx * 0.010, 0.012, -0.1165), base + R @ v3(sx * 0.018, -0.030, -0.128), v3(sx * 0.030 + 0.004, 1.660, -0.134), v3(sx * 0.040 + 0.004, 1.596, -0.150)]
        b.strap(q, 0.024, 0.003, ribbon, "head", outs=[(0, 0.1, -1)] * 3, widths=[0.020, 0.024, 0.026, 0.029])
        b.seg(q[3] + v3(0, 0.014, -0.002), q[3] + v3(sx * 0.002, 0.004, -0.0035), 0.030, 0.0035, "gold_dark", "head", out=(0, 0.1, -1))
    b.ball(base + R @ v3(0, 0.010, -0.1150), (0.013, 0.010, 0.006), ribbon, "head", rings=3, segs=8)
    gear_badge(b, base + R @ v3(0, 0.0095, 0.1112), R @ v3(0, 0.03, 1), 0.0195, "head")


def sailor_collar(b: Body, color, trim, half=0.150, depth=0.165, front=0.285, gap=0.008, nc=45):
    """A sailor's collar: a square flap on the back, narrowing in front to a point on the chest, with two lines of piping along its edge."""
    col = np.linspace(0.045, 2 * math.pi - 0.045, nc)
    th = np.where(col > math.pi, col - 2 * math.pi, col)
    base = b.neck_loop(th)
    rn = np.hypot(base[:, 0], base[:, 2] - b.neck_z)
    L = np.zeros(nc)
    for j, t in enumerate(np.abs(th)):
        if t > math.pi / 2:         # behind: how far it is to the edge of the square
            f = math.pi - t
            L[j] = min((half - rn[j] * math.sin(f)) / max(math.sin(f), 1e-6), (depth + rn[j] * (1 - math.cos(f)) * 0.9) / max(math.cos(f), 1e-6))
        else:                       # in front: to the line from the shoulder to the point
            k = (half - 0.016) / front
            L[j] = (half - rn[j] * math.sin(t) - k * rn[j] * math.cos(t)) / (math.sin(t) + k * math.cos(t))
    d = np.stack([np.sin(th), np.full(nc, -0.30), np.cos(th)], 1)
    M, N = b.coat_surface.march(base + v3(0, 0.002, 0), d, L, steps=24)
    v = np.array([0.0, 0.12, 0.32, 0.52, 0.66, 0.745, 0.80, 0.875, 0.93, 1.0])
    at = v * 24
    i = np.minimum(at.astype(int), 23)
    f = (at - i)[:, None, None]
    lift = gap * np.minimum(0.45 + v * 3, 1.0)[:, None, None]
    R = M[i] * (1 - f) + M[i + 1] * f + N[i] * lift
    with shut(b):
        b.grid(R, color, thick=0.004, inner=False, out=(0, 1.35, b.neck_z), edge=color, colors=lambda i, j: trim if i in (4, 6) else color)


def hose(b: Body, pts, r, color, bones, ribs, sides=8):
    """A corrugated rubber hose (`ribs` rings) through points of the figure's space; bones: [(bone, share of the length from which it goes with
    it)], first the one at its start."""
    P = np.array(C.H_spline([v3(p) for p in pts], 6))
    P = even(P, float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum()) / (2 * ribs))
    n = len(P)
    t = np.linspace(0, 1, n)
    rows, u = [], None
    for i in range(n):
        d = normalize(P[min(i + 1, n - 1)] - P[max(i - 1, 0)])
        if u is None:
            u = normalize(np.cross(d, v3(1, 0, 0) if abs(d[0]) < 0.8 else v3(0, 0, 1)))
        u = normalize(u - d * float(u @ d))
        w = np.cross(d, u)
        rows.append([P[i] + (u * math.cos(a) + w * math.sin(a)) * r * (1.10 if i % 2 else 0.88) for a in 2 * math.pi * np.arange(sides) / sides])
    W = np.zeros((n, sides, len(b.sk.names)))
    left = np.ones(n)
    for name, at in bones[::-1]:
        k = H.smooth(t, at - 0.16, at + 0.16) if at > 0 else np.ones(n)
        W[..., b.sk.idx(name)] += (left * k)[:, None]
        left = left * (1 - k)
    with shut(b):
        b.grid(np.array(rows), color, thick=0.0, closed=True, W=W, inner=False)


def cork_vest(b: Body, color="canvas_jute", tape="canvas_hose", n=6, w=0.0473, deep=0.036):
    """A life vest: two rows of cork blocks sewn into canvas, in front and behind (there it is lower, below the flap of the collar), held by tapes
    over the shoulders and round the chest."""
    X, D = [], []
    for k in range(n):
        for u, d in ((-0.0237, 0.10), (-0.0185, 0.76), (-0.0110, 1.0), (0.0110, 1.0), (0.0185, 0.76)):
            X.append((k - (n - 1) / 2) * w + u)
            D.append(d)
    X, D = X + [n * w / 2], D + [0.10]
    for side, (y0, y1, y2) in ((1, (1.124, 1.256, 1.382)), (-1, (1.122, 1.220, 1.314))):
        H_, E, S = [], [], []           # height, how thick it is there, how much of it goes with the chest
        for a, z, c in ((y0, y1, 0.0), (y1, y2, 1.0)):
            for t, d in ((0.0, 0.10), (0.035, 0.76), (0.12, 1.0), (0.88, 1.0), (0.965, 0.76)):
                H_.append(a + (z - a) * t)
                E.append(d)
                S.append(0.5 if t == 0.0 and c else c)
        H_, E, S = H_ + [y2], E + [0.10], S + [1.0]
        R, W = np.zeros((len(H_), len(X), 3)), np.zeros((len(H_), len(X), len(b.sk.names)))
        for i, (h, e, c) in enumerate(zip(H_, E, S)):
            for j, (x, d) in enumerate(zip(X, D)):
                cut = 0.024 * max(0.0, (h - y1) / (y2 - y1)) * (side > 0) * (abs(x) > 0.0940)           # shorter below the arms
                p = b.on(x, h - cut, side, 0.004 + deep * min(d, e))[0]
                R[i, j] = (p[0], float(b.fy(p[1])), p[2])
            W[i, :, b.sk.idx("chest")], W[i, :, b.sk.idx("spine")] = c, 1 - c
        with shut(b):
            b.grid(R, color, thick=0.0, W=W, inner=False, out=(0, R[..., 1].mean(), 0))
    for y, k in ((1.284, -0.14), (1.174, -0.03)):                    # tapes round it
        loop = b.loop(v3(0, float(b.fy(y)), 0), (0, 1, k), 0.026, 0.003, segs=22, over=b.worn())
        b.ribbon(loop, 0.004, tape, True)
    for sx in (1, -1):
        torso_strap(b, sx * 0.100, 1.46, sx * 0.082, 1.05, 0.034, tape, inflate=0.006, thick=0.005, front=1.175, rear=1.168, over=True)


def breathing_mask(b: Body, body="rubber_mask", metal="brass_helmet_dark", glass="lens_blue"):
    """A rubber mask with two round windows and a pair of hoses to the breathing bag under the vest."""
    with shut(b):
        b.face_piece(body)
    for sx in (1, -1):
        p, n = b.mask_point(sx * 0.0355, 1.700)
        n = normalize(n * 0.6 + v3(sx * 0.18, 0.0, 1.0) * 0.4)
        eyepiece(b, p, n, 0.0265, metal, glass, depth=0.013, segs=16)
    for y0, y1, a0 in ((1.730, 1.745, 78), (1.660, 1.695, 94)):
        head_strap(b, y0, y1, a0, "black", w=0.014, lift=0.0045)
    p, n = b.mask_point(0.0, 1.632)
    ax = normalize(v3(0, -0.30, 1))
    o = p - ax * 0.010
    b.revolve(o, ax, [(0.0, 0.0), (0.036, 0.0), (0.040, 0.008), (0.037, 0.024), (0.030, 0.032), (0.0, 0.032)], body, "head", segs=16)
    b.revolve(o + ax * 0.030, ax, [(0.0, 0.0), (0.026, 0.0), (0.031, 0.002), (0.031, 0.014), (0.026, 0.018), (0.012, 0.0195), (0.0, 0.0195)], metal, "head", "metal", segs=14,
              colors=[metal, metal, metal, metal, "black", metal])
    for sx in (1, -1):
        c = o + ax * 0.016 + v3(sx * 0.030, -0.004, 0)
        b.revolve(c, (sx * 1.0, -0.30, 0.10), [(0.0, 0.0), (0.0165, 0.0), (0.0185, 0.004), (0.0185, 0.014), (0.0150, 0.016), (0.0, 0.016)], metal, "head", "metal", segs=10)
        c = b.head_warp(c + v3(sx * 0.014, -0.004, 0.0015))
        y = lambda q: float(b.fy(q))
        e0, e1 = b.on(sx * 0.105, 1.405, 1, 0.030)[0], b.on(sx * 0.088, 1.340, 1, 0.020)[0]
        pts = [c, c + v3(sx * 0.030, -0.030, 0.006), v3(sx * 0.112, y(1.485), 0.115), v3(e0[0], y(e0[1]), e0[2] + 0.012), v3(e1[0], y(e1[1]), e1[2])]
        hose(b, pts, 0.0150, "black", [("head", 0.0), ("neck", 0.22), ("chest", 0.46)], ribs=10, sides=7)


def boarding_axe(b: Body, p, d, n, joint, L=0.60):
    """A boarding axe: ash haft, a broad blade to one side and a spike to the other. p: foot of the haft, d: along it, n: its broad side."""
    d, n = normalize(v3(d)), normalize(v3(n) - normalize(v3(d)) * float(v3(n) @ normalize(v3(d))))
    u = np.cross(d, n)                  # towards the edge
    q = lambda x, y, z=0.0: v3(p) + u * x + d * y + n * z
    sec = lambda y, w, t: [q(w * math.cos(a), y, t * math.sin(a)) for a in 2 * math.pi * np.arange(8) / 8]
    b.loft([sec(y, w, t) for y, w, t in ((0.0, 0.017, 0.013), (0.02, 0.019, 0.015), (0.08, 0.015, 0.012), (0.30, 0.0145, 0.0115), (L - 0.06, 0.016, 0.012), (L + 0.03, 0.017, 0.012))], "wood", joint,
           cap0=True, cap1=True, subdiv=0)
    y = L - 0.030
    b.rbox(q(0.0, y), (0.046, 0.058, 0.032), "steel_dark", joint, "metal", bevel=0.006, rot=np.column_stack([u, d, n]))
    S = [[q(x, y + h0, t), q(x, y + h1, t), q(x, y + h1, -t), q(x, y + h0, -t)] for x, h0, h1, t in ((0.018, -0.024, 0.024, 0.0115), (0.060, -0.030, 0.034, 0.0080), (0.105, -0.058, 0.052, 0.0052))]
    b.loft(S, "steel_dark", joint, "metal", smooth=False, cap0=True, subdiv=0)
    E = [[q(x, y + h0, t), q(x + bow, y, t), q(x, y + h1, t), q(x, y + h1, -t), q(x + bow, y, -t), q(x, y + h0, -t)] for x, bow, h0, h1, t in ((0.105, 0.0, -0.058, 0.052, 0.0052), (0.118, 0.010, -0.066, 0.060, 0.0006))]
    b.loft(E, "steel_edge", joint, "metal", smooth=False, cap1=True, subdiv=0)
    T = [[q(x, y + w, w * 0.8), q(x, y + w, -w * 0.8), q(x, y - w, -w * 0.8), q(x, y - w, w * 0.8)] for x, w in ((-0.020, 0.0130), (-0.055, 0.0095))] + [[q(-0.120, y - 0.016)] * 4]
    b.loft(T, "steel", joint, "metal", smooth=False, cap0=True, subdiv=0)


def build_marine():
    sk = make_skeleton()
    b = Body(sk)
    b.human(muscle=0.65, weight=0.15, arm=1.03, loose=1.18, folds=("heavy", "uniform"))
    b.torso("uniform", "uniform", "uniform_dark")
    b.limbs("uniform", "uniform", "black", "trousers", "trousers", "black", boot_top=0.24, cuff="uniform_dark")
    b.belt(1.0, 1.058, 0.013, "black")
    with shut(b):
        b.tunic("uniform", length=0.215, flare=0.036, folds=6, seed=7)
    for sx in (1, -1):              # what shows of the pea jacket's two rows of buttons
        b.button(sx * 0.052, 1.095, "gold_dark", "spine", 0.0090, inflate=0.001)
    buckle(b, 1.029, "gold_dark", "spine", 0.017, w=0.058, h=0.048)
    pouch(b, 0.108, 1.0, "black", "spine", 0.017, w=0.070, h=0.060, d=0.036)
    pouch(b, -0.108, 1.0, "black", "spine", 0.017, w=0.070, h=0.060, d=0.036)
    b.collar("charcoal", h=0.040, gap=0.006, n=26, under=True)       # a seaman's jersey
    sailor_collar(b, "uniform_dark", LINEN)
    cork_vest(b)
    with shut(b):
        armband(b, "red", "white", drop=0.03)
    gaiters(b, LINEN, y1=0.375, buttons="gold_dark")
    # head: hood, breathing mask, the round cap
    b.neck_head("hood_dark", face=False, ears=False, top=1.782, neck_r=1.12)
    breathing_mask(b)
    bare_under(b, 1.600, 1.740, 68)
    sailor_cap(b)
    # the boarding axe across the back, a knife at the belt
    p0, F0 = b.on(0.120, 1.105, -1, 0.066)
    p1, F1 = b.on(-0.112, 1.440, -1, 0.066)
    n = normalize(F0[:, 2] + F1[:, 2])
    boarding_axe(b, p0 - normalize(p1 - p0) * 0.060, p1 - p0, n, "chest", L=0.56)
    canteen(b, (0.168, 0.9, -0.080), "hips", cover="army")
    C.bayonet_frog(b, (-0.150, 0.99, -0.075), "hips")
    rifle(b)
    return sk, b.g


# ---------------------------------------------------------------------------
# 5. Mountain guard of the Kessel Dam
# ---------------------------------------------------------------------------

def fur_edge(b: Body, pts, r=0.021, color="fur_fleece", dark="fur_fleece_dark", sides=9, seed=1):
    """A roll of long-haired fur along a line on the head."""
    g = np.random.default_rng(seed)
    P = even(np.array(pts), 0.0125)
    n = len(P)
    rows, u = [], None
    for i in range(n):
        d = normalize(P[min(i + 1, n - 1)] - P[max(i - 1, 0)])
        if u is None:
            u = normalize(np.cross(d, v3(0, 0, 1)))
        u = normalize(u - d * float(u @ d))
        w = np.cross(d, u)
        k = min(1.0, 0.45 + 0.22 * min(i, n - 1 - i))
        a0 = g.uniform(0, 1)
        rows.append([P[i] + (u * math.cos(a) + w * math.sin(a)) * r * k * g.uniform(0.74, 1.24) + d * g.uniform(-0.004, 0.004) for a in 2 * math.pi * (np.arange(sides) + a0 * 0.3) / sides])
    mid = P.mean(0)

    def tone(i, j):         # darker where it faces the head
        q = 0.25 * (rows[i][j] + rows[i][(j + 1) % sides] + rows[i + 1][j] + rows[i + 1][(j + 1) % sides]) - 0.5 * (P[i] + P[i + 1])
        e = normalize((mid - P[i]) * v3(1, 1, 0)) + v3(0, 0, -0.5)
        return dark if float(normalize(q) @ e) > 0.55 else color
    b.loft(rows, color, "head", cap0=True, cap1=True, subdiv=0, colors=tone)


def rope_coil(b: Body, sx=1, n=4, r=0.0125, color="rope", tie="brown_dark"):
    """A climbing rope laid in long turns and slung over one shoulder, across chest and back."""
    runs = []
    torso_strap(b, sx * 0.108, 1.46, -sx * 0.121, 1.085, 0.080, color, inflate=0.004, thick=0.005, front=1.09, rear=1.09)      # what is left of it in the coarse meshes
    for k in range(n):
        o = 0.0245 * (k - (n - 1) / 2)
        F = [(0.108 + o * 0.35, 1.462), (0.066 + o * 0.80, 1.375), (0.006 + o * 0.86, 1.275), (-0.056 + o * 0.86, 1.175), (-0.118 + o * 0.72, 1.090 - 0.004 * k)]
        lift = 0.006 + r + 0.0045 * (k % 2)
        front = [b.on(sx * x, y, 1, lift)[0] for x, y in F]
        back = [b.on(sx * x, y, -1, lift + 0.010 * (y > 1.45))[0] for x, y in F]
        xt = 0.114 + o * 0.62
        over = [v3(sx * xt, b.top(sx * xt, z) + lift + up, z) for z, up in ((0.050, 0.004), (-0.005, 0.006), (-0.060, 0.010))]
        hip = b.ts.point(math.pi if sx > 0 else 0.0, 1.050 - 0.020 * (k - (n - 1) / 2), 0.012 + r)
        pts = [v3(q) for q in C.H_spline([hip] + front[::-1] + over + back + [hip], 3)]
        runs.append(np.array(pts))
        cord(b, pts, r * 0.96, color, lambda p: b.J("chest") if p[1] > 1.22 * b.s else b.J("spine"), sides=6, twist=0.05)
    for y in (1.330, 1.180):         # the turns that bind it
        Q, N = [], []
        for pts in runs:
            on = [i for i in range(len(pts) - 1) if pts[i][2] > 0 and (pts[i][1] - y) * (pts[i + 1][1] - y) <= 0]
            q = pts[on[0]]
            Q.append(q)
            N.append(b.on(q[0], q[1], 1, 0)[1][:, 2])
        o = np.argsort([q[0] for q in Q])
        Q, N = [Q[i] for i in o], [N[i] for i in o]
        ac = normalize(Q[-1] - Q[0])
        w = r + 0.004
        path = [Q[0] - ac * w - N[0] * 0.006, Q[0] - ac * w * 0.6 + N[0] * w * 0.8] + [q + m * w for q, m in zip(Q, N)] + [Q[-1] + ac * w * 0.6 + N[-1] * w * 0.8, Q[-1] + ac * w - N[-1] * 0.006]
        outs = [normalize(N[0] - ac), normalize(N[0] - ac * 0.4)] + [N[i] for i in range(len(N))] + [normalize(N[-1] + ac * 0.4), normalize(N[-1] + ac)]
        b.strap(path, 0.034, 0.005, tie, "chest" if y > 1.23 else "spine", outs=[tuple(m) for m in outs[:len(path) - 1]])


def ice_axe(b: Body, p, d, n, joint, L=0.66):
    """An ice axe, spike down: a curved pick to one side, the adze to the other. p: its spike, d: along the shaft, n: its broad side."""
    d = normalize(v3(d))
    n = normalize(v3(n) - d * float(v3(n) @ d))
    u = np.cross(d, n)
    q = lambda x, y, z=0.0: v3(p) + u * x + d * y + n * z
    sec = lambda y, w, t: [q(w * math.cos(a), y, t * math.sin(a)) for a in 2 * math.pi * np.arange(8) / 8]
    b.loft([[q(0, 0.0)] * 8, sec(0.050, 0.0085, 0.0070)], "steel", joint, "metal", subdiv=0)
    b.loft([sec(y, w, t) for y, w, t in ((0.048, 0.0135, 0.0115), (0.052, 0.0150, 0.0125), (0.100, 0.0150, 0.0125), (0.104, 0.0135, 0.0110))], "steel_dark", joint, "metal", cap0=True, cap1=True, subdiv=0)
    b.loft([sec(y, w, t) for y, w, t in ((0.102, 0.0130, 0.0105), (0.30, 0.0145, 0.0115), (L - 0.02, 0.0150, 0.0120))], "wood", joint, cap0=True, subdiv=0)
    b.rbox(q(0, L), (0.036, 0.050, 0.028), "steel", joint, "metal", bevel=0.006, rot=np.column_stack([u, d, n]))
    bar = lambda x, y, h, t: [q(x, y + h, t), q(x, y - h, t), q(x, y - h, -t), q(x, y + h, -t)]
    b.loft([bar(0.012, L + 0.004, 0.0130, 0.0060), bar(0.075, L - 0.002, 0.0110, 0.0050), bar(0.135, L - 0.020, 0.0080, 0.0040), [q(0.185, L - 0.050)] * 4], "steel", joint, "metal", smooth=False, cap0=True, subdiv=0)
    b.loft([[q(-0.012, L + 0.010, z) for z in (0.010, -0.010)] + [q(-0.012, L - 0.008, z) for z in (-0.010, 0.010)],
            [q(-0.060, L + 0.006, z) for z in (0.020, -0.020)] + [q(-0.060, L - 0.002, z) for z in (-0.020, 0.020)],
            [q(-0.095, L - 0.006, z) for z in (0.030, -0.030)] + [q(-0.095, L - 0.008, z) for z in (-0.030, 0.030)]], "steel", joint, "metal", smooth=False, cap0=True, cap1=True, subdiv=0)


def snow_goggles(b: Body, frame_="brown_dark", glass="lens_amber", strap="leather"):
    """Broad snow goggles: one curved pane in a padded frame, a wide strap over the balaclava."""
    y0, r = 1.7015, 0.1235
    rim = lambda a, d=0.0: v3((r + d) * math.sin(a) * 0.98, 0, (r + d) * math.cos(a))
    n = 26
    q = []
    for t in 2 * math.pi * np.arange(n) / n:            # its outline: flat above, hollowed out over the nose
        x, y = math.cos(t), math.sin(t)
        q.append((math.radians(47) * math.copysign(abs(x) ** 0.72, x), 0.0235 * math.copysign(abs(y) ** 0.80, y) + (0.0125 * math.exp(-(x / 0.24) ** 2) if y < 0 else 0.0)))
    at = lambda k, d: [rim(a * k, d=d) + v3(0, y0 + y * k, 0) for a, y in q]
    face = []                                           # where the padding lies on the face
    for a, y in q:
        a2, y2 = a * 1.14, y0 + y * 1.36
        face.append(v3(b.hs.m.radius(math.pi / 2 - a2, y2) * 0.99 * math.sin(a2), y2, b.hs.m.at(y2)[4] + b.hs.m.radius(math.pi / 2 - a2, y2) * 0.99 * math.cos(a2)))
    mid = [0.35 * f + 0.65 * v3(p) for f, p in zip(face, at(1.17, 0.0))]
    with shut(b):
        b.loft([face, mid, at(1.15, 0.001), at(1.08, 0.0055), at(0.98, 0.0045), at(0.95, 0.0005)], frame_, "head", subdiv=0)
        b.loft([at(0.97, 0.001), at(0.62, 0.0022), at(0.28, 0.0028), [rim(0.0, d=0.003) + v3(0, y0 + 0.001, 0)] * n], glass, "head", "metal", subdiv=0)
    for sx in (1, -1):
        p = [rim(sx * math.radians(51), d=-0.006) + v3(0, y0, 0)] + [b.hs.point(math.radians(90 - sx * a), y0 + 0.0001 * a, 0.008) for a in (74, 108, 145, 180)]
        b.strap(p, 0.028, 0.004, strap, "head", outs=[normalize(v3(x[0], 0, x[2] + 0.01)) for x in p[1:]])


def big_hood(b: Body, color, lining, r=0.139, seed=6, nc=31):
    """The hood of a smock drawn over a helmet: it grows out of the neckline, gathered there, is round over the crown and open in front.
    Returns the line of its edge."""
    g = np.random.default_rng(seed)
    ph = g.uniform(0, 6, 4)
    #        height, width, front, back, half of the opening (degrees)
    prof = [(1.492, 0.0, 0.0, 0.0, 9), (1.500, 0.0, 0.0, 0.0, 9), (1.524, 0.109, 0.106, 0.121, 13), (1.554, 0.113, 0.113, 0.129, 24), (1.590, 0.119, 0.119, 0.137, 37), (1.632, 0.128, 0.128, 0.146, 47),
            (1.676, 0.136, 0.136, 0.152, 51), (1.718, r, 0.142, 0.154, 51), (1.752, 0.138, 0.144, 0.153, 47), (1.778, 0.1335, 0.1435, 0.148, 39), (1.797, 0.127, 0.139, 0.142, 26), (1.808, 0.121, 0.133, 0.136, 11),
            (1.814, 0.117, 0.129, 0.132, 0), (1.838, 0.092, 0.101, 0.106, 0), (1.854, 0.059, 0.065, 0.068, 0), (1.861, 0.026, 0.029, 0.030, 0), (1.862, 0.0, 0.0, 0.0, 0)]
    o = b.fig.J["head"][1]
    n, sk = len(prof), b.sk
    R, W = np.zeros((n, nc, 3)), np.zeros((n, nc, len(sk.names)))
    chest = np.eye(len(sk.names))[sk.idx("chest")]
    for i, (y, rx, zf, zb, w) in enumerate(prof):
        a = np.radians(w + (360 - 2 * w) * np.arange(nc) / (nc - 1))
        c, s = np.cos(a), np.sin(a)
        if i < 2:                       # sewn to the neckline
            th = np.where(a > math.pi, a - 2 * math.pi, a)
            q = b.neck_loop(th)
            m, mn, mw = b.coat_surface.near(q)
            R[i] = q + mn * (0.001 if i == 0 else 0.007) + v3(0, -0.006 if i == 0 else 0.004, 0)
            W[i] = 0.5 * mw + 0.5 * chest
            continue
        soft = float(H.smooth(1.80 - y, 0.0, 0.12))
        f = 0.0035 * soft * np.sin(9 * a + ph[0] + 22 * y) + 0.0036 * float(H.smooth(1.66 - y, 0.0, 0.08)) * np.sin(17 * a + ph[1])
        f = f + 0.0050 * math.exp(-((y - 1.600) / 0.030) ** 2) * np.exp(-((a - math.pi) / 0.9) ** 2) * np.sin((y - 1.55) * 230 + 2.0 * np.cos(a))       # wrinkles at the nape
        rad = 1.0 + f / max(rx, 0.02)
        k = 1.0 + (b.head_k - 1.0) * float(H.smooth(y, 1.50, 1.575))
        yy = (y - o) * k + o + 0.004 * soft * np.sin(5 * a + ph[2])
        R[i] = np.stack([rx * rad * s * k, yy, (-0.006 + (np.where(c > 0, zf, zb) * rad * c)) * k], 1)
        h, m = float(H.smooth(y, 1.535, 1.600)), float(H.smooth(y, 1.495, 1.545))
        W[i, :, sk.idx("head")], W[i, :, sk.idx("neck")], W[i, :, sk.idx("chest")] = h, m * (1 - h), (1 - m) * (1 - h)
    n0 = len(b.g.chunks["cloth"])
    d = (R - (0, 0, -0.006)) * (1, 0, 1)
    I = R - d / np.maximum(np.linalg.norm(d, axis=2, keepdims=True), 1e-6) * 0.007
    b.grid(R, color, inner=False, thick=0.007, W=W, out=(0, 1.70, -0.01), ends=(False, False, True, True))      # (its open edges keep it in shape far off)
    for q in (slice(0, 7), slice(nc - 7, nc)):          # lined as far in as one sees
        b.grid(I[1:-3, q], lining, thick=0.0, W=W[1:-3, q], inner=False, out=(0, 1.70, -0.01), turn=True)
    for c in b.g.chunks["cloth"][n0:]:
        c["owner"] = "neck"             # it goes with the head (gen_gore)
    k = b.head_k
    back = lambda p: v3(p[0] / k, (p[1] - o) / k + o, p[2] / k)                 # as things on the head are modelled
    top = [i for i in range(n) if 1.55 < prof[i][0] < 1.812]
    return [back(R[i, 0]) for i in top] + [back(0.5 * (R[top[-1] + 1, 0] + R[top[-1], 0]))] + [back(R[i, -1]) for i in top[::-1]]


def build_snow():
    sk = make_skeleton()
    b = Body(sk)
    S, SF = LINEN, LINEN + "_fold"
    b.human(muscle=0.60, weight=0.35, arm=1.04, loose=1.30, folds=("heavy", "uniform"))
    b.torso(S, S, S)
    b.limbs(S, S, "brown_dark", "trousers", "trousers", "black", boot_top=0.24)
    b.belt(1.0, 1.058, 0.014, "black")
    with shut(b):
        b.tunic(S, length=0.275, flare=0.052, folds=9, depth=0.014, lining=SF, hem=SF, opening=0.0, overlap=0.0, seed=4, front=0.010)
    buckle(b, 1.029, "steel", "spine", 0.018, w=0.056, h=0.048)
    pouch(b, 0.108, 1.0, "black", "spine", 0.018, w=0.070, h=0.060, d=0.038)
    pouch(b, -0.108, 1.0, "black", "spine", 0.018, w=0.070, h=0.060, d=0.038)
    # the smock is laced at the neck
    b.front_strip(SF, -0.013, 0.013, 1.28, 1.47, lift=0.0024)
    for i in range(4):
        y = 1.310 + 0.040 * i
        p0, p1 = b.on(-0.016, y, 1, 0.005)[0], b.on(0.016, y + 0.012, 1, 0.005)[0]
        b.seg(p0, p1, 0.0060, 0.0035, "brown_dark", "chest", out=(0, 0, 1))
    with shut(b):
        armband(b, "red", "white")
    for s in ("L", "R"):            # mittens with a fur cuff
        cuff(b, s, "brown_dark", 0.72, 1.02, flare=0.012, gap=0.006)
        b.limb_band(s, "forearm", 0.665, 0.745, "fur_fleece", gap=0.015, lip=0.010)
    # head: a woollen balaclava, goggles, the helmet, the hood drawn over it
    b.neck_head("hood_dark", face=False, ears=False, top=1.758, neck_r=1.12)
    b.g.chunks["cloth"][-1]["cls"][:] = CS.C["knit"]
    n0 = len(b.g.chunks["cloth"])
    b.collar("hood_dark", h=0.048, gap=0.006, n=30)         # its roll neck closes the neckline
    for c in b.g.chunks["cloth"][n0:]:
        c["cls"][:] = CS.C["knit"]
    y = np.linspace(1.572, 1.70, 11)[:, None]
    R, _ = moulded(b, np.radians(np.interp(y, (1.572, 1.60, 1.70), (92, 104, 106)) * np.linspace(-1, 1, 17)[None]), y, lambda a, y: 0.0070 + 0.0012 * np.sin(y * 700), 34)
    with shut(b):
        hat_grid(b, R[::-1], "hood_dark", cls="knit", thick=0.005, inner=False)
    o = b.fig.J["head"][1]
    cull(b, [b.bare_head], lambda p: (p[:, 2] < -0.045) & (p[:, 1] > o + 0.02))       # nobody sees the back of the head in the hood
    bare_under(b, 1.590, 1.690, 88)
    snow_goggles(b)
    a = np.radians(np.linspace(-98, 98, 21))            # what shows of the helmet (the coarse meshes for the distance have room for the hood round it)
    R = [[v3(0, 1.744, -0.006) + rot_x(math.radians(-6)) @ v3(r * 0.94 * math.sin(t), h, r * 1.05 * math.cos(t)) for t in a]
         for r, h in ((0.1130, -0.003), (0.1180, -0.010), (0.1230, -0.006), (0.1190, 0.012), (0.1060, 0.030), (0.0860, 0.046))]
    with shut(b):
        hat_grid(b, R, "steel_dark", "metal", thick=0.0, inner=False, out=(0, 1.72, -0.02))
    line = big_hood(b, S, SF)
    fur_edge(b, C.H_spline(line, 3), r=0.0205, seed=3)
    rope_coil(b, n=4, r=0.0125)
    # the ice axe on the back, felt gaiters with straps
    p0, F0 = b.on(-0.035, 1.040, -1, 0.040)
    p1, F1 = b.on(-0.095, 1.420, -1, 0.042)
    ice_axe(b, p0 - normalize(p1 - p0) * 0.115, p1 - p0, F0[:, 2] + F1[:, 2], "chest", L=0.59)       # its head stays below the hood
    for s in ("L", "R"):
        on, W = leg_wrap(b, s, "asbestos", 0.090, 0.415, gap=0.0125, cls="knit", edge="asbestos_dark", nr=9,
                         bulge=lambda t: 0.004 * np.sin(np.pi * np.clip(t * 1.15, 0, 1)) + 0.005 * np.exp(-t / 0.05))
        spat(b, s, "asbestos", lift=0.011, cls="knit")
        for y in (0.375, 0.262, 0.150):
            Q = np.stack([on(y + dy, np.arange(16) * 22.5, d) for dy, d in ((0.0105, -0.001), (0.009, 0.0040), (-0.009, 0.0040), (-0.0105, -0.001))])
            with shut(b):
                b.grid(Q, "leather", thick=0.0, closed=True, W=W(Q[..., 1]), out=v3(*b.fig.J[f"shin_{s}"][[0]], y, 0), inner=False)
    canteen(b, (0.168, 0.9, -0.085), "hips", cover="army")
    rifle(b)
    return sk, b.g


# ---------------------------------------------------------------------------
# 6. Iron Guard of the city
# ---------------------------------------------------------------------------

def gorget(b: Body, color="steel", badge="red", y0=1.372, y1=1.476, half=0.098):
    """A crescent of polished steel on the breast, hanging from a chain."""
    nu, nv = 17, 5
    R = np.zeros((nv, nu, 3))
    fy = lambda y: float(b.fy(y))
    for j, u in enumerate(np.linspace(-1, 1, nu)):
        sn, cs = math.sin(u * math.pi / 2), max(math.cos(u * math.pi / 2), 0.0)
        xo, yo = half * sn, y1 - (y1 - y0) * cs ** 0.85          # outer edge
        xi, yi = half * 0.70 * sn, y1 + 0.006 - (y1 - y0) * 0.44 * cs ** 0.9
        for i, v in enumerate(np.linspace(0, 1, nv)):
            x, y = xi + (xo - xi) * v, yi + (yo - yi) * v
            R[i, j] = (x, fy(y), b.drape([(x, y), (x, y - 0.0005)], gap=0.0, n=2)[0][2])
    from scipy.ndimage import gaussian_filter
    z = gaussian_filter(R[..., 2], (0.8, 1.8), mode="nearest")
    v = np.linspace(0, 1, nv)[:, None]
    R[..., 2] = np.maximum(z, R[..., 2] - 0.002) + 0.0065 + 0.0055 * np.sin(np.pi * v) ** 0.6
    W = np.zeros((nv, nu, len(b.sk.names)))
    W[..., b.sk.idx("chest")] = 1
    b.grid(R, color, thick=0.004, W=W, mat="metal", out=(0, 1.42, -0.1), edge="steel_edge", inner=False)
    mid = R[nv // 2, nu // 2]
    c = v3(0, float(people.mannequin_y(mid[1])), mid[2] + 0.001)
    gear_badge(b, c, (0, 0.22, 1), 0.0245, "chest", color=badge, eye="white", mat="cloth")
    for sx, j in ((1, nu - 2), (-1, 1)):
        q = R[1, j]
        q = v3(q[0], float(people.mannequin_y(q[1])), q[2])
        b.ball(q + v3(0, 0, 0.003), (0.0075, 0.0075, 0.005), "steel_dark", "chest", "metal", rings=3, segs=8)
        t = [q + v3(0, 0, 0.003)] + [v3(sx * x, b.top(sx * x, z) + 0.0085, z) for x, z in ((0.090, 0.062), (0.104, 0.024), (0.106, -0.020), (0.094, -0.058), (0.062, -0.088))]
        P = even(np.array(C.H_spline(t, 6)), 0.0095)
        cord(b, P, 0.0046, "steel", "chest", "metal", sides=5, twist=0.32)
    return R


def iron_helmet(b: Body, color="steel_dark", trim="steel", slit="glow_red"):
    """A tall closed helmet: the bowl with a low comb, a visor drawn forward to a keel with one narrow slit, lames over the neck."""
    base = v3(0, 1.700, -0.004)
    segs = 28

    def ring_at(h, rx, zf, zb):
        return [base + v3(rx * math.cos(a), h, (zf if math.sin(a) > 0 else zb) * math.sin(a)) for a in 2 * math.pi * np.arange(segs) / segs]
    # the bowl, down to the nape and the ears
    b.loft([ring_at(*q) for q in ((-0.020, 0.104, 0.104, 0.112), (-0.026, 0.118, 0.120, 0.128), (-0.022, 0.1215, 0.1235, 0.1315), (0.020, 0.1205, 0.1225, 0.1300), (0.060, 0.1170, 0.1190, 0.1265), (0.100, 0.1070, 0.1090, 0.1165),
                                  (0.136, 0.0880, 0.0910, 0.0980), (0.162, 0.0600, 0.0630, 0.0690), (0.176, 0.0300, 0.0320, 0.0350), (0.180, 0.0, 0.0, 0.0))], color, "head", "metal", subdiv=0,
           colors=["black", "black"] + [color] * 7)
    b.loft([ring_at(h, r, r + 0.002, r + 0.010) for h, r in ((0.034, 0.1200), (0.036, 0.1235), (0.050, 0.1225), (0.052, 0.1185))], trim, "head", "metal", subdiv=0)      # a band round it
    lid(b, base + v3(0, -0.044, 0), np.eye(3), 0.120, 0.124, 0.132, segs=20)
    # the comb
    prof = [(0.066, 0.1180), (0.100, 0.1090), (0.136, 0.0910), (0.162, 0.0630), (0.176, 0.0320), (0.180, 0.0)]
    line = [v3(0, h, r) for h, r in prof] + [v3(0, h, -r * 1.075) for h, r in prof[-2::-1]] + [v3(0, 0.040, -0.1290)]
    P = even(np.array(C.H_spline(line, 4)), 0.021)
    arc = []
    for i, q in enumerate(P):
        t = normalize(P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)])
        o = v3(0, t[2], -t[1])                  # out of the bowl
        o = o if o @ (q - v3(0, 0.04, 0)) > 0 else -o
        h = 0.004 + 0.021 * math.sin(math.pi * i / (len(P) - 1)) ** 0.55
        arc.append([base + q - o * 0.004 + v3(0.0120, 0, 0), base + q + o * h + v3(0.0045, 0, 0), base + q + o * h - v3(0.0045, 0, 0), base + q - o * 0.004 - v3(0.0120, 0, 0)])
    b.loft(arc, trim, "head", "metal", smooth=False, cap0=True, cap1=True, subdiv=0)
    # the visor: two plates with the slit between them
    def plate(rows):
        R = []
        for h, r, keel, w in rows:
            row = []
            for u in np.linspace(-1, 1, 23):
                a = math.radians(82.0 * w * u)
                k = keel * math.exp(-(math.degrees(a) / 15.0) ** 2)
                row.append(base + v3((r - 0.004) * math.sin(a), h - 0.010 * (1 - math.cos(a)) * 0.5, (r + k) * math.cos(a) * 1.02))
            R.append(row)
        hat_grid(b, R, color, "metal", thick=0.006, inner="black" if len(rows) > 3 else False, edge=trim)
    plate(((0.046, 0.1265, 0.004, 1.0), (0.030, 0.1300, 0.007, 1.0), (0.0105, 0.1325, 0.011, 1.0)))
    plate(((-0.0015, 0.1330, 0.012, 1.0), (-0.030, 0.1335, 0.015, 0.99), (-0.062, 0.1300, 0.015, 0.94), (-0.094, 0.1200, 0.012, 0.84), (-0.122, 0.1040, 0.007, 0.68)))
    R = []
    for h in (0.0125, -0.0035):     # the glow in the slit
        R.append([base + v3(0.1235 * math.sin(math.radians(a)), h - 0.005 * (1 - math.cos(math.radians(a))), (0.1270 + 0.010 * math.exp(-(a / 15.0) ** 2)) * math.cos(math.radians(a)) * 1.02) for a in np.linspace(-58, 58, 17)])
    hat_grid(b, R, slit, "glow", thick=0.0, inner=False)
    for h0, h1 in ((0.0150, 0.0100), (-0.0010, -0.0060)):           # its shine on the edges of the plates
        R = []
        for h in (h0, h1):
            R.append([base + v3((0.1335 - 0.004) * math.sin(math.radians(a)), h - 0.005 * (1 - math.cos(math.radians(a))), (0.1343 + 0.0118 * math.exp(-(a / 15.0) ** 2)) * math.cos(math.radians(a)) * 1.02)
                      for a in np.linspace(-60, 60, 17)])
        hat_grid(b, R, "red_bright", thick=0.0, inner=False)
    for sx in (1, -1):              # pivots, holes to breathe through
        b.revolve(base + v3(sx * 0.1225, 0.018, 0.018), (sx, 0, 0.12), [(0.0185, 0.0), (0.0185, 0.0085), (0.0130, 0.0120), (0.0, 0.0125)], trim, "head", "metal", segs=12)
        for i in range(3):
            for k in range(2):
                a = math.radians(sx * (13 + 9 * i))
                h = -0.052 - 0.021 * k - 0.002 * i
                r = 0.1335 - 0.010 * k + 0.0135 * math.exp(-((13 + 9 * i) / 15.0) ** 2)
                p = base + v3((r - 0.004) * math.sin(a), h, r * math.cos(a) * 1.02)
                b.rbox(p, (0.0085, 0.0115, 0.0040), "black", "head", bevel=0.0015, rot=frame(v3(math.sin(a), -0.10, math.cos(a)), (0, 1, 0)))
    for i, (h, r) in enumerate(((-0.030, 0.128), (-0.066, 0.134), (-0.100, 0.142))):                # lames over the neck
        b.sheet([(base[1] + h + 0.014, 0, base[2] - 0.004, r - 0.008, r - 0.002, 163, 377), (base[1] + h - 0.012, 0, base[2] - 0.006, r - 0.002, r + 0.005, 166, 374),
                 (base[1] + h - 0.030, 0, base[2] - 0.008, r + 0.003, r + 0.011, 170, 370)], color, "head", thick=0.005, segs=14, mat="metal", top=True)


def build_guard():
    sk = make_skeleton(build="big")
    b = Body(sk)
    b.human(muscle=0.75, weight=0.10, arm=1.03, width=1.02, depth=1.03, loose=1.10, folds=("heavy", "uniform"))
    b.torso("uniform", "uniform", "uniform")
    b.limbs("uniform", "uniform", LINEN, "trousers", "trousers", "black", boot_top=0.46, cuff="red_dark", blouse=False)
    b.belt(1.0, 1.060, 0.013, "black")
    with shut(b):
        b.coat("uniform", length=0.640, flare=0.088, folds=10, depth=0.036, lining="red_dark", hem="uniform_dark", opening=0.120, back=0.040, seed=14)
    b.collar("red_dark", h=0.046, gap=0.010, piping="steel")
    lapels(b, "red_dark", low=1.215, w=1.08, inflate=0.005, thick=0.010, edge="uniform_dark", top=1.480)
    for sx in (1, -1):              # double-breasted
        for y, j in ((1.090, "spine"), (1.150, "spine"), (1.210, "spine"), (1.270, "chest")):
            b.button(sx * (0.062 + 0.014 * (y > 1.2) + 0.012 * (y > 1.25)), y, "steel", j, 0.0100, inflate=0.003 if y < 1.2 else 0.016)
    buckle(b, 1.030, "steel", "spine", 0.017, w=0.064, h=0.052)
    for x in (0.118, -0.118):
        pouch(b, x, 1.0, "black", "spine", 0.017, w=0.066, h=0.060, d=0.036)
    gorget(b)
    for s in ("L", "R"):
        b.shoulder_cup(s, "steel_dark", lame="steel_dark", edge="steel", rise=0.012)
    with shut(b):
        armband(b, "red", "white", drop=0.130)
    b.neck_head("hood_dark", face=False, ears=False, top=1.652, neck_r=1.12)
    iron_helmet(b)
    b.half_belt(1.095, 1.135, "uniform_dark", reach=62.0, button="steel", inflate=0.005)
    rifle(b)
    return sk, b.g


TROOPS = {"soldier_works": build_works, "soldier_warder": build_warder, "soldier_herald": build_herald, "soldier_marine": build_marine, "soldier_snow": build_snow,
          "soldier_guard": build_guard}
