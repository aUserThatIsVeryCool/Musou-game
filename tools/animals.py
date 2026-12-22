"""The animals' bodies: the Directorate's guard dog and the police horse, sculpted with sculpt.py (one smooth skin over
muscles and bone, a painted coat, round eyes under lids, hollow ears). Skeletons, animations and gear stay where they
were: tools/gen_characters_extra.py (dog) and tools/gen_cavalry.py (horse)."""
import functools
import math

import numpy as np
from scipy.interpolate import PchipInterpolator

import gen_character_shading as shading
from sculpt import Field, Skin, a3, chain, fbm, noise, spline, sstep

HAIR, FUR, COAT, EYE, SKIN, MOUTH, LEATHER = (shading.C[c] for c in ("hair", "fur", "coat", "eye", "skin", "mouth", "leather"))
SWAP = lambda names: {n: n[:-1] + ("R" if n.endswith("_L") else "L") for n in names if n.endswith(("_L", "_R"))}


def frame(axis, front):
    """Rotation whose columns are across, along `axis`, and as near as possible to `front`."""
    y = a3(axis) / np.linalg.norm(axis)
    x = np.cross(y, a3(front))
    x /= np.linalg.norm(x)
    return np.stack([x, y, np.cross(x, y)], 1)


def mixc(a, b, t):
    t = np.asarray(t)[..., None]
    return np.asarray(a) * (1 - t) + np.asarray(b) * t


def eye(skin, W, c, r, look, up, group="eye", rows=7, cols=16, dens=2.2):
    """The front half of an eyeball."""
    R = frame(up, look)
    th = np.linspace(0.0, math.radians(100), rows)
    ph = np.linspace(0, 2 * math.pi, cols, endpoint=False)
    G = np.array([[c + R @ (r * a3(math.sin(t) * math.cos(p), math.sin(t) * math.sin(p), math.cos(t))) for p in ph] for t in th])
    skin.grid(G, W, group, EYE, dens, close=True, normals=np.concatenate([(G - c), (G - c)[:, :1]], 1))


def seat(skull, p, look, r, out=0.55):
    """Where the middle of an eyeball of radius r sits, below the skin at p."""
    look = a3(look) / np.linalg.norm(look)
    return skull.cast(a3(p) - look * 0.03, look, far=0.08)[0] - look * r * out


def lids(skin, skull, c, r, look, up, width, upper, lower, reach=(1.12, 0.98), group="lid", cls=SKIN, n=28, dens=1.6, tilt=0.0, thick=0.0016,
         puff=0.0012, bones=None):
    """The lids round an eye: from an almond opening on the ball out onto the skin of the head. width: half angle to the
    corners, upper / lower: how far the lids stand open, reach: where they end (all radians). skull: the head without the
    hole for the eye."""
    R = frame(up, look)
    ph = np.linspace(0, 2 * math.pi, n, endpoint=False)
    ca, sa = np.cos(ph), np.sin(ph)
    x = width * ca
    y = np.where(sa > 0, upper, lower) * np.sign(sa) * np.abs(sa) ** 1.15 + tilt * ca
    at = lambda f, rr: c + (rr * _dir(x * f, y * f)) @ R.T
    d = _dir(reach[0] * ca, reach[1] * sa + tilt * ca) @ R.T
    o = skull.cast(np.broadcast_to(c, d.shape), d, far=r * 2.4) - c
    o *= np.minimum(1.0, 1.42 * r / np.linalg.norm(o, axis=1, keepdims=True))      # a lid, not a wing over the nose
    o = skull.onto(c + o, 0.0003, steps=4)
    edge, lip = at(1.0, r + thick * 0.5), at(1.10, r + thick * 1.3)
    m = [lip * (1 - t) + o * t for t in (0.36, 0.72)]
    for i, k in enumerate((puff, puff * 0.6)):                                     # over the ball, never through it
        ln = np.linalg.norm(m[i] - c, axis=1, keepdims=True)
        m[i] = c + (m[i] - c) / ln * np.maximum(ln + k, r + thick * (1.5 - 0.3 * i))
    G = np.array([at(0.97, r * 0.97), edge, lip] + m + [o])
    N = np.cross(np.gradient(np.concatenate([G[:, -1:], G, G[:, :1]], 1), axis=1)[:, 1:-1], np.gradient(G, axis=0))
    N *= np.sign((N[3:4] * (G[3:4] - c)).sum(2, keepdims=True).mean())
    N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9)
    N[0] = N[1]
    N[-1] = skull.normal(o)
    W = skull.weights(o).mean(0) if bones is None else bones
    skin.grid(G, W, group, cls, dens, close=True, normals=np.concatenate([N, N[:, :1]], 1))


def _dir(x, y):
    return np.stack([np.sin(x) * np.cos(y), np.sin(y), np.cos(x) * np.cos(y)], 1)


def ear(skin, W, root, tip, face, width, depth, group, cls=(FUR, SKIN), n=13, m=11, open_=1.9, lean=0.0, thick=0.004, dens=1.5):
    """A hollow ear: a leaf rolled round its long axis, open towards `face`. width: half the leaf at its widest."""
    root, tip = a3(root), a3(tip)
    ax = tip - root
    L = np.linalg.norm(ax)
    R = frame(ax, face)
    v = np.linspace(0, 1, m) ** 0.9
    u = np.linspace(-1, 1, n)
    _leaf = PchipInterpolator([0, 0.14, 0.32, 0.52, 0.72, 0.87, 0.96, 1.0], [0.42, 0.80, 1.0, 0.95, 0.74, 0.46, 0.22, 0.05])
    out, inn = [], []
    for t in v:
        w = width * float(_leaf(t))
        a = open_ * (1.0 - 0.45 * t)                      # half the angle the leaf is rolled
        rr = w / math.sin(min(a, math.pi / 2)) if a < math.pi / 2 else w
        q = u * a
        x, z = rr * np.sin(q), -rr * np.cos(q) * depth / width + rr * 0.35 * depth / width
        mid = root + ax * t + R[:, 2] * (lean * math.sin(math.pi * t) * L)
        p = mid + np.outer(x, R[:, 0]) + np.outer(z, R[:, 2])
        nrm = np.outer(np.sin(q), R[:, 0]) - np.outer(np.cos(q), R[:, 2])
        k = thick * (1 - 0.75 * t) * (1 - 0.8 * np.abs(u) ** 3)
        out.append(p)
        inn.append(p - nrm * k[:, None])
    out, inn = np.array(out), np.array(inn)
    side = np.cross(np.gradient(out, axis=1), np.gradient(out, axis=0))
    flip = (side[m // 3, n // 2] @ -R[:, 2]) < 0
    skin.grid(out, W, group, cls[0], dens, flip=flip)
    skin.grid(inn, W, group + "_in", cls[1], dens, flip=not flip)
    for s in (0, -1):                                    # the rims
        skin.grid(np.stack([out[:, s], inn[:, s]], 1), W, group, cls[0], dens, flip=flip if s == 0 else not flip)


def tufts(skin, field, count, density, flow, size, keep=None, seed=1, rise=0.2, cls=FUR, dens=0.8):
    """Locks of fur that break the outline: thin leaves lying along the coat, their tips a little off the skin. density,
    flow (which way the hair lies) and size (length, width) are functions of (points, normals, shares)."""
    rng = np.random.default_rng(seed)
    rows = [r for r in skin.rows if isinstance(r["g"][0], str) and r["g"][0] in skin.groups]
    P = np.concatenate([r["P"] for r in rows])
    C, E = P.mean(1), np.concatenate([r["E"] for r in rows]).mean(1)
    N = np.concatenate([r["N"] for r in rows]).mean(1)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    area = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1)
    q = area * np.maximum(density(C, N, E), 0.0)
    pick = rng.choice(len(q), size=count * 6, p=q / q.sum())
    u = rng.random((len(pick), 2))
    u = np.where(u.sum(1, keepdims=True) > 1, 1 - u, u)
    X0 = P[pick, 0] + (P[pick, 1] - P[pick, 0]) * u[:, :1] + (P[pick, 2] - P[pick, 0]) * u[:, 1:]
    N, E = N[pick], E[pick]
    ln, wd = size(X0, N, E)
    ln = ln * rng.uniform(0.75, 1.25, len(ln))
    got = []
    for i in range(len(X0)):                    # evenly spread
        if len(got) < count and (not got or (np.linalg.norm(X0[got] - X0[i], axis=1) > 0.8 * wd[i]).all()):
            got.append(i)
    X0, N, E, ln, wd = X0[got], N[got], E[got], ln[got], wd[got]
    F = flow(X0, N, E) + rng.normal(0, 0.10, X0.shape)
    F -= N * (F * N).sum(1, keepdims=True)
    F /= np.linalg.norm(F, axis=1, keepdims=True)
    ts, ws, hs = (0.0, 0.52, 1.0), (0.85, 0.90, 0.05), (-0.12, 0.60, 1.0)
    p, L = X0.copy(), []
    n = N
    for i, t in enumerate(ts):
        if i:
            p = field.onto(p + F * (ln * (t - ts[i - 1]))[:, None], steps=2)
            n = field.normal(p)
            F = F - n * (F * n).sum(1, keepdims=True)
            F /= np.linalg.norm(F, axis=1, keepdims=True)
        across = np.cross(n, F) * (wd * ws[i] / 2)[:, None]
        q = p + n * (ln * rise * hs[i])[:, None]
        L.append(np.stack([q - across, q + across * 0.0 + n * (wd * ws[i] * 0.14)[:, None], q + across], 1))
        if i == 0:
            n0 = n
    L = np.stack(L, 1)                          # (locks, rows, 3, xyz)
    ok = np.ones(len(L), bool) if keep is None else keep(L.reshape(len(L), -1, 3))
    ok &= (L[:, :, :, 0] > 0.002).all((1, 2)) | (np.abs(X0[:, 0]) > 0.004)
    L, E, N = L[ok], E[ok], n0[ok]
    k = len(L)
    m = 3 * len(ts)
    base = np.arange(m).reshape(-1, 3)
    f = np.array([(base[a, b], base[a, b + 1], base[a + 1, b + 1]) for a in range(len(ts) - 1) for b in range(2)]
                 + [(base[a, b], base[a + 1, b + 1], base[a + 1, b]) for a in range(len(ts) - 1) for b in range(2)])
    V = L.reshape(-1, 3)
    Nv = field.normal(field.onto(V, steps=2))
    side = np.cross(V[f[0, 1]] - V[f[0, 0]], V[f[0, 2]] - V[f[0, 0]]) @ Nv[f[0, 0]]
    F3 = (f[None] + m * np.arange(k)[:, None, None]).reshape(-1, 3)
    if side < 0:
        F3 = F3[:, ::-1]
    W = np.repeat(field.weights(L[:, 0, 1]), m, 0)
    skin.add(V, F3, Nv, W, "tuft", cls, dens, True, np.repeat(E, m, 0), two=True)
    return k


def patch(skin, field, c, r, W, group, cls, R=None, rows=7, cols=10, dens=1.5):
    """A whole ellipsoid as a mesh of its own (a tongue, a tooth's gum)."""
    R = np.eye(3) if R is None else R
    th = np.linspace(-math.pi / 2, math.pi / 2, rows)
    ph = np.linspace(0, 2 * math.pi, cols, endpoint=False)
    G = np.array([[a3(c) + R @ (a3(r) * a3(math.cos(t) * math.cos(p), math.sin(t), math.cos(t) * math.sin(p))) for p in ph] for t in th])
    N = np.array([[R @ (a3(math.cos(t) * math.cos(p), math.sin(t), math.cos(t) * math.sin(p)) / a3(r)) for p in ph] for t in th])
    N /= np.linalg.norm(N, axis=2, keepdims=True)
    skin.grid(G, W, group, cls, dens, flip=True, close=True, normals=np.concatenate([N, N[:, :1]], 1))


# ---------------------------------------------------------------------------
# the guard dog: a shepherd, 0.7 m at the withers
# ---------------------------------------------------------------------------

DOG_EYE_R = 0.0116
DOG_LOOK = a3(0.52, 0.10, 0.85) / math.sqrt(0.52 ** 2 + 0.10 ** 2 + 0.85 ** 2)
DOG_GROUPS = ("body", "neck", "head", "muzzle", "jaw", "front", "hind", "tail", "nose")


def dog_z(z):
    """The muzzle was laid out a fifth too long: where a place along it really is."""
    return z if z < 0.50 else 0.50 + (z - 0.50) * 0.80


def _mz(rows):
    return [(r[0], r[1], dog_z(r[2])) + tuple(r[3:]) for r in rows]


def _head_weights(names):
    """The neck bends into the head over a hand's breadth, not at one line."""
    return chain(["chest", "neck", "head"], [((0, 0.655, 0.275), (0, 0.75, 0.66), 0.075), ((0, 0.845, 0.400), (0, 0.80, 0.60), 0.045)], names)


def _dog_fur(P):
    x, y, z = P.T
    a = 0.0032 * sstep(0.30, 0.42, y) * sstep(0.83, 0.76, y) * sstep(0.0, 0.03, x + 0.02) + 0.0045 * sstep(-0.42, -0.45, z)
    return a * (fbm(P, (0.026, 0.060, 0.040), 21, 2) - 0.5) * 2.0


def dog_field(names):
    f = Field(names)
    f.fur = _dog_fur
    trunk = chain(["hips", "spine", "chest"], [((0, 0.6, -0.11), (0, 0, 1), 0.08), ((0, 0.6, 0.05), (0, 0, 1), 0.08)], names)
    # (x, y, z, half width, up, down)
    rows = [(0, 0.605, -0.392, 0.040, 0.036, 0.044), (0, 0.592, -0.35, 0.066, 0.063, 0.070), (0, 0.585, -0.28, 0.082, 0.084, 0.085),
            (0, 0.588, -0.20, 0.084, 0.087, 0.090), (0, 0.590, -0.12, 0.083, 0.084, 0.098), (0, 0.585, -0.04, 0.093, 0.090, 0.122),
            (0, 0.575, 0.04, 0.106, 0.106, 0.156), (0, 0.565, 0.12, 0.112, 0.125, 0.176), (0, 0.560, 0.20, 0.106, 0.140, 0.178),
            (0, 0.560, 0.27, 0.090, 0.130, 0.156), (0, 0.560, 0.325, 0.068, 0.095, 0.114), (0, 0.555, 0.365, 0.038, 0.048, 0.062)]
    f.tube(rows, trunk, group="body", n=2.15, pinch=(0.22, 0.20), cap=0.7)
    both = _head_weights(names)
    # neck, thick with fur
    f.tube([(0, 0.590, 0.205, 0.094, 0.116, 0.120), (0, 0.650, 0.265, 0.091, 0.108, 0.114), (0, 0.720, 0.318, 0.083, 0.096, 0.100),
            (0, 0.785, 0.360, 0.072, 0.083, 0.086), (0, 0.850, 0.400, 0.058, 0.058, 0.064)], both, k=0.055, group="neck", n=2.1, cap=0.5)
    _dog_head(f)
    # tail, bushy
    tail = chain(["hips", "tail_1", "tail_2"], [((0, 0.615, -0.385), (0, -0.55, -0.8), 0.03), ((0, 0.505, -0.455), (0, -1, -0.2), 0.045)], names)
    f.tube([(0, 0.622, -0.36, 0.030, 0.030, 0.030), (0, 0.585, -0.412, 0.032, 0.030, 0.036), (0, 0.510, -0.452, 0.039, 0.034, 0.046),
            (0, 0.420, -0.474, 0.042, 0.035, 0.052), (0, 0.330, -0.468, 0.038, 0.032, 0.046), (0, 0.262, -0.440, 0.028, 0.024, 0.034),
            (0, 0.222, -0.408, 0.013, 0.012, 0.015)], tail, k=0.03, group="tail", n=2.0, across=(1, 0, 0))
    # --- front leg: blade and upper arm over the ribs, elbow, forearm, wrist, paw
    x = 0.086
    fl = chain(["chest", "front_upper_L", "front_lower_L", "front_paw_L"],
               [((0, 0.555, 0.24), (0.25, -0.95, -0.1), 0.065), ((x, 0.360, 0.190), (0, -1, 0.02), 0.035), ((x, 0.092, 0.200), (0, -0.9, 0.4), 0.022)], names)
    f.ball((0.078, 0.590, 0.215), (0.036, 0.100, 0.052), fl, 0.045, "body", frame((0, 0.85, -0.52), (0, 0.5, 0.85)))      # shoulder blade
    f.ball((0.080, 0.500, 0.262), (0.036, 0.055, 0.050), fl, 0.035, "body")                                              # point of the shoulder
    f.ball((0.085, 0.455, 0.205), (0.032, 0.090, 0.052), fl, 0.035, "front", frame((0, 0.88, -0.35), (0, 0.35, 0.88)))   # upper arm
    f.tube([(x, 0.425, 0.195, 0.032, 0.044, 0.045), (x + 0.001, 0.355, 0.186, 0.0295, 0.038, 0.040), (x + 0.001, 0.280, 0.190, 0.0255, 0.030, 0.030),
            (x, 0.200, 0.194, 0.0215, 0.0235, 0.0235), (x, 0.140, 0.196, 0.0225, 0.0240, 0.0240), (x, 0.095, 0.201, 0.0205, 0.0205, 0.0225),
            (x, 0.055, 0.214, 0.0210, 0.0190, 0.0210)], fl, k=0.028, group="front", n=2.1, cap=0.5)
    f.ball((x, 0.118, 0.172), (0.010, 0.013, 0.010), fl, 0.012, "front")                                                  # the pad behind the wrist
    paw(f, (x, 0.0, 0.232), fl, "front", 1.0)
    # --- hind leg: broad thigh, knee, second thigh, hock with its tendon, paw
    bl = chain(["hips", "back_upper_L", "back_lower_L", "back_paw_L"],
               [((0, 0.545, -0.27), (0.3, -0.93, 0.15), 0.07), ((x, 0.360, -0.160), (0, -0.95, -0.30), 0.045), ((x, 0.158, -0.318), (0, -0.95, 0.05), 0.026)], names)
    f.ball((0.066, 0.505, -0.268), (0.050, 0.135, 0.092), bl, 0.05, "hind", frame((0, 0.94, -0.30), (0, 0.3, 0.94)))
    f.ball((0.080, 0.415, -0.205), (0.040, 0.090, 0.068), bl, 0.045, "hind", frame((0, 0.80, -0.55), (0, 0.55, 0.80)))
    f.tube([(0.082, 0.405, -0.200, 0.038, 0.050, 0.056), (0.086, 0.335, -0.215, 0.032, 0.040, 0.046), (0.087, 0.262, -0.256, 0.024, 0.028, 0.031),
            (0.086, 0.200, -0.298, 0.019, 0.022, 0.021), (0.086, 0.160, -0.320, 0.020, 0.021, 0.022), (0.086, 0.110, -0.314, 0.0185, 0.019, 0.019),
            (0.086, 0.060, -0.298, 0.020, 0.019, 0.020)], bl, k=0.035, group="hind", n=2.1, cap=0.5)
    f.tube([(0.086, 0.315, -0.268, 0.009, 0.010, 0.010), (0.086, 0.235, -0.318, 0.0075, 0.008, 0.008), (0.086, 0.178, -0.344, 0.011, 0.012, 0.012)], bl,
           k=0.018, group="hind", n=2.0)
    paw(f, (0.086, 0.0, -0.283), bl, "hind", 0.95)
    # the fold of skin between belly and thigh
    f.ball((0.060, 0.470, -0.150), (0.020, 0.050, 0.055), bl, 0.05, "body", frame((0, 0.7, -0.7), (0, 0.7, 0.7)))
    return f


def paw(f, c, bone, group, s):
    c = a3(c)
    f.ball(c + a3(0, 0.030, -0.004) * s, (0.026 * s, 0.024 * s, 0.034 * s), bone, 0.02, group)
    for x, z, w in ((-0.0215, 0.012, 0.0115), (-0.0082, 0.026, 0.0125), (0.0082, 0.026, 0.0125), (0.0215, 0.012, 0.0115)):
        f.tube([(*(c + a3(x * 0.75, 0.034, z - 0.016) * s), w * s, 0.013 * s, 0.013 * s), (*(c + a3(x, 0.031, z + 0.004) * s), w * s, 0.0145 * s, 0.014 * s),
                (*(c + a3(x * 1.06, 0.017, z + 0.020) * s), w * 0.88 * s, 0.0125 * s, 0.0125 * s)], bone, k=0.006, group=group, n=2.0, cap=0.7, sub=3)


def _dog_head(f):
    H = "head"
    f.ball((0, 0.876, 0.436), (0.063, 0.054, 0.074), H, 0.030, "head")                                   # skull
    f.ball((0.037, 0.856, 0.444), (0.036, 0.044, 0.052), H, 0.022, "head")                               # jaw muscle
    f.ball((0.038, 0.8670, 0.476), (0.021, 0.0125, 0.038), H, 0.020, "head", frame((0.1, 0.98, -0.1), (0.35, 0, 0.93)))   # cheek bone
    f.tube(_mz([(0, 0.866, 0.462, 0.049, 0.043, 0.036), (0, 0.861, 0.500, 0.039, 0.034, 0.036), (0, 0.854, 0.540, 0.0325, 0.028, 0.0325),
                (0, 0.851, 0.585, 0.0290, 0.0240, 0.0295), (0, 0.849, 0.622, 0.0250, 0.0205, 0.0265), (0, 0.848, 0.645, 0.0165, 0.0145, 0.0180)]), H,
           k=0.030, group="muzzle", n=2.5, pinch=(0.30, 0.0), cap=0.7)
    f.ball((0.031, 0.9060, 0.4775), (0.021, 0.0115, 0.025), H, 0.016, "head", frame((0.3, 0.95, 0), (0.45, 0, 0.9)))      # brow
    f.ball((0.0195, 0.828, dog_z(0.575)), (0.0130, 0.0120, 0.044), H, 0.010, "muzzle", frame((0, 1, 0), (-0.09, 0, 1)))    # the lip hangs over the jaw
    f.ball((0.043, 0.906, 0.420), (0.026, 0.020, 0.021), H, 0.030, "head")                               # root of the ear
    f.cut((0, 0.925, 0.4860), (0.0070, 0.0165, 0.034), 0.030, frame((0, 0.92, 0.38), (0, -0.38, 0.92)))      # furrow between the eyes
    # the hollow under the palate, the jaw lies in it
    f.cut_tube(_mz([(0, 0.8130, 0.462, 0.022, 0.010, 0.022), (0, 0.8130, 0.520, 0.0195, 0.0105, 0.022), (0, 0.8130, 0.580, 0.0165, 0.0095, 0.022),
                    (0, 0.8130, 0.618, 0.0110, 0.0085, 0.020)]), 0.003, n=2.6, cap=0.6)
    z = dog_z(0.6470)
    f.ball((0, 0.8605, z), (0.0175, 0.0130, 0.0125), H, 0.005, "nose", n=2.3)
    f.cut((0.0082, 0.8600, z + 0.0125), (0.0044, 0.0038, 0.0064), 0.003, frame((0.35, 0.93, 0), (0.25, 0, 0.97)))
    f.cut((0.0142, 0.8590, z + 0.0060), (0.0064, 0.0015, 0.0052), 0.002)
    f.cut((0, 0.8470, z + 0.0130), (0.0012, 0.0100, 0.0060), 0.002)                                      # the cleft below the nose
    f.skull = len(f.shapes)                                                                              # from here on: the holes for the eyes
    f.eye = seat(f.without(f.skull), (0.036, 0.890, 0.490), DOG_LOOK, DOG_EYE_R)
    f.cut(f.eye + DOG_LOOK * 0.004, (0.0128, 0.0092, 0.0125), 0.002, frame((0, 1, 0), DOG_LOOK))


def dog_jaw(names):
    f = Field(names)
    J = "jaw"
    f.tube(_mz([(0, 0.8080, 0.440, 0.036, 0.016, 0.024), (0, 0.8060, 0.480, 0.0305, 0.0130, 0.0240), (0, 0.8050, 0.525, 0.0235, 0.0110, 0.0215),
                (0, 0.8060, 0.575, 0.0200, 0.0095, 0.0185), (0, 0.8075, 0.612, 0.0165, 0.0085, 0.0155), (0, 0.8085, 0.634, 0.0095, 0.0060, 0.0095)]), J, group="jaw",
           n=2.4, cap=0.7)
    f.cut_tube(_mz([(0, 0.8175, 0.470, 0.0165, 0.010, 0.0075), (0, 0.8165, 0.530, 0.0155, 0.010, 0.0070), (0, 0.8165, 0.585, 0.0125, 0.010, 0.0060),
                    (0, 0.8165, 0.614, 0.0082, 0.010, 0.0045)]), 0.003, n=2.3, cap=0.6)
    return f


def dog_paint(eye_at):
    TAN, CREAM, SABLE, BLACK = a3(0.600, 0.430, 0.265), a3(0.735, 0.605, 0.445), a3(0.310, 0.215, 0.140), a3(0.080, 0.068, 0.062)

    def paint(P, N, g, E):
        """A shepherd's coat: black saddle, sable flanks, tan legs, dark mask."""
        x, y, z = P.T
        n = len(P)
        sh = {k: E[:, i:i + 1] for i, k in enumerate(DOG_GROUPS)}
        flow = fbm(P, (0.020, 0.012, 0.060), 3)                    # tufts lying along the body
        down = fbm(P, (0.013, 0.050, 0.013), 5)                    # and down the legs
        fine = noise(P, (0.0035, 0.0035, 0.020), 11)
        q = np.clip(sh["front"] + sh["hind"] + sh["tail"], 0, 1)[:, 0]
        t = flow * (1 - q) + down * q
        # trunk: how high up the side
        mid = np.interp(z, [-0.4, -0.2, 0.0, 0.2, 0.36], [0.600, 0.590, 0.580, 0.565, 0.570])
        up = (y - mid) / 0.11 + (t - 0.5) * 0.9
        body = mixc(mixc(TAN, SABLE, sstep(-0.85, -0.20, up)), BLACK, sstep(-0.18, 0.28, up))
        body = mixc(body, CREAM, sstep(0.25, 0.9, -N[:, 1]) * sstep(0.62, 0.48, y) * 0.55)                # belly
        chest = sstep(0.27, 0.35, z + (t - 0.5) * 0.05) * sstep(0.70, 0.60, y)
        body = mixc(body, mixc(TAN, CREAM, 0.35 + 0.3 * t), chest * 0.9)
        # neck: dark along the nape, sable sides, light throat
        back = (0.75 * (y - 0.72) - 0.66 * (z - 0.318)) / 0.085 + (t - 0.5) * 0.9
        neck = mixc(mixc(CREAM, TAN, sstep(-1.0, -0.3, back)), SABLE, sstep(-0.50, 0.10, back))
        neck = mixc(neck, BLACK, sstep(0.20, 0.75, back))
        # tail: dark above, tan below, black tip
        tail = mixc(mixc(TAN, SABLE, 0.35 + 0.6 * sstep(0.35, 0.65, t)), BLACK,
                    np.maximum(sstep(0.37, 0.27, y + (t - 0.5) * 0.08), sstep(0.2, 0.95, -N[:, 2] + (t - 0.5))))
        # legs: tan, darker outside above
        leg = mixc(mixc(TAN, CREAM, 0.25 * t + 0.30 * sstep(0.12, 0.02, y)), SABLE, sstep(0.40, 0.56, y + (t - 0.5) * 0.12) * sstep(-0.2, 0.5, N[:, 0]) * 0.9)
        # head
        zz = np.where(z < 0.5, z, 0.5 + (z - 0.5) / 0.8)           # along the muzzle as it was laid out
        crown = sstep(0.880, 0.918, y + (t - 0.5) * 0.02 - 0.20 * np.maximum(zz - 0.47, 0))
        head = mixc(mixc(TAN, CREAM, 0.45 * sstep(0.86, 0.82, y)), SABLE, crown * 0.80)
        head = mixc(head, BLACK, crown * sstep(0.40, 0.75, t) * 0.65)
        mask = sstep(0.500, 0.560, zz + (t - 0.5) * 0.026 + 0.35 * np.maximum(0.84 - y, 0))        # dark muzzle
        head = mixc(head, BLACK, mask * 0.92)
        r = np.linalg.norm(P - eye_at, axis=1)
        head = mixc(head, BLACK, sstep(0.021, 0.013, r + (t - 0.5) * 0.004) * 0.85)               # dark round the eyes
        spot = np.linalg.norm((P - (eye_at + a3(-0.007, 0.0215, -0.002))) / a3(0.010, 0.0085, 0.013), axis=1)
        head = mixc(head, mixc(TAN, CREAM, 0.3), sstep(1.30, 0.6, spot) * 0.70)                    # and the light spots above them
        hd = sh["head"] + sh["muzzle"] + sh["jaw"] + sh["nose"]
        back_ = sstep(0.375, 0.425, z)[:, None]                                                   # the nape runs on into the crown
        c = sh["body"] * body + sh["neck"] * neck + sh["tail"] * tail + (sh["front"] + sh["hind"]) * leg + hd * (head * back_ + neck * (1 - back_))
        c = np.where((g == "lid")[:, None], head, c)
        c = c * (0.84 + 0.20 * fine + 0.14 * t)[:, None]
        tip = g == "tuft"
        c = np.where(tip[:, None], c * (0.93 + 0.16 * down)[:, None], c)
        rough = np.full(n, 0.66) + 0.10 * (t - 0.5)
        # bare skin, inside the mouth, eyes
        lip = (g == "muzzle") & (y < 0.8195) & (zz > 0.47) | (g == "jaw") & (y > 0.8085)
        c = np.where(lip[:, None], a3(0.075, 0.052, 0.050), c)
        rough = np.where(lip, 0.42, rough)
        inside = ((g == "muzzle") | (g == "head")) & (x < np.interp(zz, [0.46, 0.52, 0.58, 0.62], [0.0225, 0.0190, 0.0160, 0.0105])) & (N[:, 1] < -0.35) \
            & (y > 0.806) & (y < 0.8285) & (zz > 0.455) | (g == "jaw") & (x < np.interp(zz, [0.46, 0.53, 0.585, 0.615], [0.0165, 0.0152, 0.0122, 0.0078])) & (N[:, 1] > 0.3)
        c = np.where(inside[:, None], a3(0.50, 0.200, 0.190) * (0.85 + 0.3 * noise(P, (0.03, 0.03, 0.006), 4))[:, None], c)
        rough = np.where(inside, 0.30, rough)
        m = sstep(0.40, 0.60, sh["nose"][:, 0])                           # leather, not fur
        c = mixc(c, a3(0.052, 0.045, 0.047) * (0.75 + 0.5 * noise(P, 0.0016, 7))[:, None], m)
        rough = rough * (1 - m) + 0.34 * m
        m = g == "tongue"
        c = np.where(m[:, None], a3(0.76, 0.34, 0.35) * (0.86 + 0.2 * noise(P, (0.002, 0.002, 0.004), 8) - 0.18 * sstep(0.003, 0.0, x))[:, None], c)
        rough = np.where(m, 0.28, rough)
        m = g == "web"
        c = np.where(m[:, None], a3(0.115, 0.060, 0.058), c)
        rough = np.where(m, 0.35, rough)
        m = g == "ear"
        c = np.where(m[:, None], mixc(BLACK, SABLE, sstep(0.45, 0.8, t) * 0.8 * sstep(1.0, 0.92, y)) * (0.8 + 0.4 * fine)[:, None], c)
        m = g == "ear_in"
        v = sstep(0.93, 1.02, y)
        ci = mixc(mixc(a3(0.46, 0.31, 0.24), a3(0.66, 0.54, 0.40), sstep(0.30, 0.8, fbm(P, (0.004, 0.030, 0.004), 9)) * 0.85), a3(0.20, 0.14, 0.11), v * 0.7)
        c = np.where(m[:, None], ci, c)
        rough = np.where(m, 0.6, rough)
        m = g == "eye"
        c = np.where(m[:, None], iris(P, eye_at, DOG_EYE_R, DOG_LOOK, a3(0.54, 0.315, 0.115), a3(0.27, 0.135, 0.045), rim=0.76, white=(0.34, 0.27, 0.24)), c)
        rough = np.where(m, 0.08, rough)
        m = (g == "lid") & (r < DOG_EYE_R + 0.0024)                       # black rims
        c = np.where(m[:, None], a3(0.040, 0.030, 0.029), c)
        rough = np.where(m, 0.35, rough)
        return c, rough
    return paint


def iris(P, c, r, look, light, dark, pupil=(0.30, 0.30), rim=0.66, white=(0.62, 0.55, 0.50)):
    """Colour of an eyeball: a round (or, pupil=(wide, high), long) pupil in a rayed iris, a dark ring, a little white."""
    q = (P - c) @ frame((0, 1, 0), look) / r
    d = np.linalg.norm(q[:, :2], axis=1)
    a = np.arctan2(q[:, 1], q[:, 0])
    ray = noise(np.stack([np.cos(a) * 6, np.sin(a) * 6, d * 0.5], 1), 1.0, 2)
    p = np.linalg.norm(q[:, :2] / a3(pupil), axis=1)
    out = mixc(light, dark, np.clip(sstep(0.30, rim, d) * 0.75 + 0.35 * (ray - 0.4), 0, 1))
    out = mixc(out, a3(0.010, 0.008, 0.008), sstep(1.12, 0.94, p))
    out = mixc(out, a3(0.045, 0.028, 0.020), sstep(rim - 0.05, rim + 0.02, d))
    out = mixc(out, a3(white), sstep(rim + 0.05, rim + 0.13, d))
    return np.where((q[:, 2] < 0)[:, None], a3(white), out)


def _add_field(skin, f, boxes, group_cls, dens, relax=6):
    for (V, F, h), dn in zip(f.skin(boxes, relax), dens):
        N = f.normal(V)
        N[V[:, 0] == 0.0, 0] = 0.0
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        g = f.group(V[F].mean(1)).astype(object)
        skin.add(V, F, N, f.weights(V), g, [group_cls.get(k, FUR) for k in g], dn, share=f.shares(V, skin.groups))


def _rigid(names, bone):
    W = np.zeros(len(names))
    W[names.index(bone)] = 1.0
    return W


def _dog_tufts(skin, f):
    ix = {k: i for i, k in enumerate(DOG_GROUPS)}
    s = lambda E, k: E[:, ix[k]]

    def density(P, N, E):                           # where the outline shows: nape, throat, chest, belly, breeches, tail
        x, y, z = P.T
        edge = sstep(0.75, 0.45, np.abs(N[:, 0]))
        d = s(E, "neck") * edge * sstep(0.86, 0.82, y)
        d = d + s(E, "tail") * 1.5
        d = d + s(E, "hind") * sstep(0.45, 0.8, -N[:, 2]) * sstep(0.26, 0.34, y) * 1.6
        d = d + s(E, "front") * sstep(0.45, 0.8, -N[:, 2]) * sstep(0.18, 0.24, y) * 1.1
        d = d + s(E, "body") * edge * (0.45 + 0.8 * sstep(0.26, 0.34, z) * sstep(0.2, 0.7, N[:, 2]) + 0.6 * sstep(0.5, 0.9, -N[:, 1]))
        return d + s(E, "head") * sstep(0.445, 0.420, z) * sstep(0.88, 0.86, y) * edge

    def flow(P, N, E):
        x, y, z = P.T
        o = np.ones(len(P))
        lay = lambda v: np.outer(o, v)
        chest = (sstep(0.28, 0.34, z) * sstep(0.68, 0.62, y))[:, None]
        body = lay((0, -0.35, -1.0)) * (1 - chest) + lay((0.1, -1.0, -0.15)) * chest
        tail = np.stack([0 * y, -np.ones(len(y)), np.interp(y, [0.26, 0.34, 0.45, 0.58], [0.75, 0.25, -0.15, -0.9])], 1)
        return (s(E, "body")[:, None] * body + s(E, "neck")[:, None] * lay((0.05, -0.90, -0.42)) + s(E, "tail")[:, None] * tail
                + s(E, "hind")[:, None] * lay((0, -0.95, -0.30)) + s(E, "front")[:, None] * lay((0, -0.95, -0.35))
                + (s(E, "head") + s(E, "muzzle"))[:, None] * lay((0.1, -0.55, -0.85)))

    def size(P, N, E):
        ln = (0.050 * s(E, "neck") + 0.060 * s(E, "tail") + 0.046 * s(E, "hind") + 0.032 * s(E, "front") + 0.042 * s(E, "body")
              + 0.030 * (s(E, "head") + s(E, "muzzle") + s(E, "jaw")) + 0.02)
        return ln, 0.36 * ln

    def keep(L):                                    # not where the straps run
        a = np.abs((L - a3(0, 0.742, 0.339)) @ a3(0, 0.80, 0.60)) < 0.030
        neck = a & (L[:, :, 2] > 0.20) & (L[:, :, 1] > 0.60)
        girth = (np.abs((L - a3(0, 0.575, 0.098)) @ a3(0, 0.0995, 0.995)) < 0.032) & (L[:, :, 1] > 0.36)
        breast = (np.abs((L - a3(0, 0.592, 0.180)) @ a3(0, 0.9326, 0.361)) < 0.028) & (L[:, :, 2] > 0.06)
        pad = (L[:, :, 1] > 0.60) & (L[:, :, 2] > -0.03) & (L[:, :, 2] < 0.21) & (L[:, :, 1] > 0.58)
        return ~(neck | girth | breast | pad).any(1)
    return tufts(skin, f, 210, density, flow, size, keep, seed=4)


@functools.lru_cache(None)
def dog(names):
    """(body field, jaw field, (positions, normals, uv, weights, classes, PNG)) for the bones `names` (a tuple)."""
    names = list(names)
    f, jaw = dog_field(names), dog_jaw(names)
    skin = Skin(names, DOG_GROUPS)
    hj = {"front": HAIR, "hind": HAIR, "tail": HAIR, "nose": SKIN}
    boxes = [((0, 0.80, 0.452), (0.09, 0.945, 0.70), 0.0068),            # face
             ((0, 0.77, 0.33), (0.12, 0.99, 0.70), 0.0115),              # the rest of the head
             ((0, -0.02, 0.10), (0.2, 0.075, 0.36), 0.0096), ((0, -0.02, -0.40), (0.2, 0.075, -0.17), 0.0096),   # paws
             ((0, -0.02, 0.10), (0.2, 0.36, 0.36), 0.0145), ((0, -0.02, -0.385), (0.2, 0.34, -0.17), 0.0145),     # legs
             ((0, 0.10, -0.60), (0.1, 0.58, -0.385), 0.0170),            # tail
             ((0, -0.02, -0.55), (0.3, 0.95, 0.50), 0.0250)]
    _add_field(skin, f, boxes, hj, (2.4, 1.6, 1.5, 1.5, 1.2, 1.2, 1.0, 1.0))
    _dog_tufts(skin, f)
    _add_field(skin, jaw, [((0, 0.75, 0.40), (0.06, 0.86, 0.66), 0.0070)], {"jaw": SKIN}, (1.8,))
    H, J = _rigid(names, "head"), _rigid(names, "jaw")
    skull = f.without(f.skull)
    eye(skin, H, f.eye, DOG_EYE_R, DOG_LOOK, (0, 1, 0), dens=3.6)
    web = []                                         # the skin between the jaws at the corner of the mouth
    for y, dx, z1 in ((0.8200, 0.0, 0.506), (0.8165, 0.0030, 0.484), (0.8125, 0.0035, 0.482), (0.8085, 0.0015, 0.504)):
        zs = np.linspace(0.450, z1, 5)
        web.append(np.stack([np.interp(zs, [0.450, 0.506], [0.0275, 0.0240]) - dx, np.full(5, y), zs], 1))
    web = np.array(web)
    t = np.array([0.0, 0.34, 0.67, 1.0])[:, None, None]
    skin.grid(web, np.broadcast_to(H * (1 - t) + J * t, (4, 5, len(names))), "web", SKIN, 1.0, two=True)
    lids(skin, skull, f.eye, DOG_EYE_R, DOG_LOOK, (0, 1, 0), 0.86, 0.35, 0.40, tilt=-0.15, bones=H)
    patch(skin, f, (0, 0.8155, dog_z(0.548)), (0.0135, 0.0042, 0.052), J, "tongue", SKIN)
    ear(skin, H, (0.041, 0.888, 0.424), (0.069, 1.018, 0.412), (0.42, 0.05, 0.9), 0.0325, 0.034, "ear", dens=1.5)
    return f, jaw, skin.finish(dog_paint(f.eye), 1024, 900.0, SWAP(names))


# ---------------------------------------------------------------------------
# the police horse: a heavy bay, 1.62 m at the withers (gen_cavalry builds it a little larger)
# ---------------------------------------------------------------------------

HEAD_O, HEAD_A, HEAD_N = a3(0, 2.06, 1.05), a3(0, -0.47, 0.45) / math.hypot(0.47, 0.45), a3(0, 0.45, 0.47) / math.hypot(0.47, 0.45)
HORSE_EYE_R = 0.0215
HORSE_LOOK = a3(0.90, 0.18, 0.40) / math.sqrt(0.90 ** 2 + 0.18 ** 2 + 0.40 ** 2)
HORSE_GROUPS = ("body", "neck", "head", "front", "hind", "muzzle")
WRAP_TOP = {"front": 0.475, "back": 0.485}     # the bandages reach from the fetlock up to here


def on_head(s, f=0.0, x=0.0):
    """A place on the horse's head: s along it from the poll, f towards the face."""
    return HEAD_O + HEAD_A * s + HEAD_N * f + a3(x, 0, 0)


def horse_field(names):
    f = Field(names, mid=0.010, blend=0.025)
    trunk = chain(["horse_hind", "horse"], [((0, 1.3, -0.24), (0, 0, 1), 0.17)], names)

    def rows(q):                                    # (z, top, bottom, half width)
        return [(0, (t + b) / 2, z, w, (t - b) / 2, (t - b) / 2) for z, t, b, w in q]
    f.tube(rows([(-0.800, 1.500, 1.200, 0.085), (-0.740, 1.560, 1.130, 0.150), (-0.640, 1.585, 1.080, 0.200), (-0.520, 1.598, 1.050, 0.232),
                 (-0.400, 1.592, 1.030, 0.252), (-0.280, 1.570, 1.000, 0.272), (-0.140, 1.548, 0.955, 0.300), (0.020, 1.535, 0.925, 0.314),
                 (0.180, 1.550, 0.908, 0.306), (0.320, 1.592, 0.903, 0.272), (0.450, 1.612, 0.915, 0.236), (0.580, 1.560, 0.950, 0.215),
                 (0.700, 1.460, 1.000, 0.195), (0.790, 1.380, 1.050, 0.160)]), trunk, k=0.05, group="body", n=2.2, pinch=(0.30, 0.10), cap=0.55)
    # croup, point of the hip, loin muscles
    f.ball((0.115, 1.470, -0.520), (0.120, 0.120, 0.250), "horse_hind", 0.09, "body", frame((0, 0.97, 0.22), (0, -0.22, 0.97)))
    f.ball((0.205, 1.470, -0.330), (0.045, 0.045, 0.065), "horse_hind", 0.08, "body")
    f.tube([(0.060, 1.500, -0.35, 0.045, 0.040, 0.040), (0.060, 1.482, -0.05, 0.050, 0.040, 0.040), (0.058, 1.520, 0.25, 0.045, 0.040, 0.040)], trunk, k=0.07,
           group="body")
    # --- neck: deep and narrow, a thin crest
    both = chain(["horse", "horse_neck", "horse_head"], [((0, 1.44, 0.62), (0, 0.78, 0.62), 0.20), ((0, 1.965, 1.020), (0, 0.55, 0.83), 0.09)], names)
    top = [(0.30, 1.575), (0.44, 1.640), (0.58, 1.745), (0.72, 1.862), (0.85, 1.975), (0.96, 2.058), (1.03, 2.092)]
    bot = [(0.62, 1.120), (0.77, 1.205), (0.862, 1.335), (0.935, 1.485), (0.990, 1.630), (1.030, 1.762), (1.060, 1.860)]
    R = []
    for (z0, y0), (z1, y1), w in zip(top, bot, (0.200, 0.172, 0.142, 0.118, 0.102, 0.093, 0.086)):
        h = math.hypot(z0 - z1, y0 - y1) / 2
        R.append((0, (y0 + y1) / 2, (z0 + z1) / 2, w, h, h))
    f.tube(R, both, k=0.07, group="neck", n=2.1, pinch=(0.52, 0.22), cap=0.4)
    f.tube([(0.050, 1.290, 0.845, 0.034, 0.040, 0.040), (0.052, 1.500, 0.905, 0.030, 0.034, 0.034), (0.054, 1.720, 0.985, 0.026, 0.030, 0.030)], both, k=0.05,
           group="neck")                                                                        # the muscle along the throat
    _horse_head(f)
    # --- front leg
    x = 0.155
    fl = chain(["horse", "front_upper_L", "front_lower_L", "front_pastern_L", "front_paw_L"],
               [((0, 1.13, 0.62), (0.25, -0.96, -0.05), 0.15), ((x, 0.540, 0.620), (0, -1, 0), 0.050), ((x, 0.200, 0.625), (0, -0.95, 0.3), 0.035),
                ((x, 0.092, 0.685), (0, -0.8, 0.5), 0.020)], names)
    f.ball((0.122, 1.375, 0.555), (0.058, 0.205, 0.115), fl, 0.10, "body", frame((0.10, 0.83, -0.55), (0, 0.55, 0.83)))       # shoulder blade
    f.ball((0.150, 1.235, 0.705), (0.070, 0.090, 0.095), fl, 0.07, "body")                                                 # point of the shoulder
    f.ball((0.160, 1.135, 0.530), (0.064, 0.165, 0.130), fl, 0.11, "body", frame((0, 0.90, 0.43), (0, -0.43, 0.90)))          # triceps
    f.ball((0.078, 1.190, 0.765), (0.066, 0.115, 0.078), "horse", 0.09, "body", frame((0, 0.92, 0.39), (0, -0.39, 0.92)))   # breast
    f.ball((0.110, 1.075, 0.690), (0.050, 0.095, 0.060), fl, 0.08, "body", frame((0.25, 0.90, 0.35), (0, -0.36, 0.93)))    # and into the foreleg
    f.tube([(x, 1.060, 0.580, 0.070, 0.105, 0.105), (x, 0.960, 0.592, 0.069, 0.092, 0.098), (x, 0.850, 0.603, 0.060, 0.074, 0.080),
            (x, 0.730, 0.612, 0.048, 0.057, 0.060), (x, 0.640, 0.617, 0.0430, 0.049, 0.050), (x, 0.580, 0.622, 0.0460, 0.052, 0.050),
            (x, 0.530, 0.622, 0.0455, 0.050, 0.050), (x, 0.470, 0.618, 0.0350, 0.041, 0.047), (x, 0.380, 0.617, 0.0305, 0.036, 0.046),
            (x, 0.280, 0.617, 0.0320, 0.037, 0.047), (x, 0.205, 0.625, 0.0395, 0.043, 0.050), (x, 0.150, 0.653, 0.0345, 0.036, 0.038),
            (x, 0.105, 0.680, 0.0450, 0.044, 0.044), (x, 0.080, 0.692, 0.0480, 0.046, 0.046)], fl, k=0.05, group="front", n=2.3, cap=0.4)
    f.ball((x, 0.610, 0.565), (0.018, 0.034, 0.016), fl, 0.025, "front")                                                   # the bone behind the knee
    f.ball((x, 0.196, 0.578), (0.022, 0.026, 0.018), fl, 0.020, "front")                                                   # ergot and fetlock hair
    f.ball((0.112, 1.000, 0.640), (0.045, 0.090, 0.060), fl, 0.05, "front")
    # --- hind leg
    x = 0.158
    bl = chain(["horse_hind", "back_upper_L", "back_lower_L", "back_pastern_L", "back_paw_L"],
               [((0, 1.24, -0.56), (0.25, -0.96, 0.05), 0.17), ((x, 0.600, -0.780), (0, -0.97, 0.05), 0.060), ((x, 0.200, -0.750), (0, -0.95, 0.3), 0.035),
                ((x, 0.092, -0.690), (0, -0.8, 0.5), 0.020)], names)
    f.ball((0.125, 1.270, -0.595), (0.122, 0.270, 0.215), bl, 0.10, "hind", frame((0.10, 0.96, -0.12), (0, 0.12, 0.96)))      # the great thigh muscles
    f.ball((0.105, 1.280, -0.775), (0.085, 0.215, 0.080), bl, 0.07, "hind", frame((0.05, 0.98, -0.15), (0, 0.15, 0.98)))      # buttock
    f.ball((0.180, 1.070, -0.445), (0.062, 0.120, 0.085), bl, 0.08, "hind", frame((0, 0.88, -0.47), (0, 0.47, 0.88)))         # stifle
    f.tube([(0.165, 1.120, -0.560, 0.095, 0.170, 0.170), (0.172, 0.980, -0.590, 0.080, 0.125, 0.125), (0.170, 0.870, -0.640, 0.062, 0.088, 0.090),
            (0.164, 0.765, -0.700, 0.046, 0.060, 0.063), (0.160, 0.680, -0.748, 0.0400, 0.050, 0.052), (x, 0.605, -0.778, 0.0440, 0.050, 0.058),
            (x, 0.540, -0.778, 0.0400, 0.047, 0.052), (x, 0.460, -0.772, 0.0330, 0.040, 0.046), (x, 0.360, -0.764, 0.0320, 0.038, 0.047),
            (x, 0.275, -0.757, 0.0335, 0.039, 0.047), (x, 0.205, -0.750, 0.0400, 0.044, 0.050), (x, 0.150, -0.722, 0.0345, 0.036, 0.038),
            (x, 0.105, -0.694, 0.0450, 0.044, 0.044), (x, 0.080, -0.683, 0.0480, 0.046, 0.046)], bl, k=0.05, group="hind", n=2.3, cap=0.4)
    f.tube([(0.168, 0.930, -0.690, 0.030, 0.050, 0.045), (0.164, 0.840, -0.722, 0.0175, 0.052, 0.045), (0.161, 0.760, -0.765, 0.0125, 0.046, 0.044),
            (0.159, 0.690, -0.805, 0.0135, 0.038, 0.042), (0.158, 0.640, -0.822, 0.0170, 0.030, 0.034)], bl, k=0.030, group="hind", n=2.0)      # tendon and point of the hock
    f.ball((x, 0.196, -0.797), (0.022, 0.026, 0.018), bl, 0.020, "hind")
    # the fold between flank and stifle
    f.ball((0.150, 1.080, -0.320), (0.050, 0.100, 0.110), bl, 0.09, "body", frame((0, 0.7, -0.7), (0, 0.7, 0.7)))
    # dock of the tail
    f.ball((0, 1.525, -0.830), (0.045, 0.045, 0.060), "tail_1", 0.04, "body")
    return f


def _horse_head(f):
    H, P = "horse_head", on_head
    AN = np.stack([a3(1, 0, 0), HEAD_A, HEAD_N], 1)                     # columns: across, along, towards the face

    def rows(q, off=0.0):
        return [(*P(s, off), w, u, d) for s, w, u, d in q]
    f.tube(rows([(-0.035, 0.052, 0.040, 0.070), (0.020, 0.078, 0.074, 0.105), (0.090, 0.096, 0.092, 0.112), (0.160, 0.100, 0.097, 0.110),
                 (0.235, 0.084, 0.094, 0.098), (0.310, 0.066, 0.087, 0.084), (0.390, 0.055, 0.081, 0.073), (0.470, 0.0500, 0.077, 0.067),
                 (0.540, 0.0510, 0.074, 0.066), (0.600, 0.0520, 0.066, 0.064), (0.636, 0.0400, 0.046, 0.048)]), H, k=0.05, group="head", n=2.45,
           pinch=(0.16, 0.12), cap=0.7)
    f.ball(P(0.115, -0.082, 0.046), (0.040, 0.118, 0.102), H, 0.030, "head", AN)                                             # the round jowl
    f.tube([(*P(0.205, 0.004, 0.092), 0.010, 0.010, 0.010), (*P(0.290, 0.002, 0.072), 0.0095, 0.0095, 0.0095), (*P(0.370, -0.004, 0.054), 0.008, 0.008, 0.008)], H,
           k=0.022, group="head", n=2.0)                                                                                    # the ridge of the cheek bone
    f.ball(P(0.150, 0.070, 0.082), (0.024, 0.042, 0.020), H, 0.022, "head", AN)                                              # brow
    f.ball(P(0.085, 0.050, 0.070), (0.030, 0.050, 0.030), H, 0.030, "head", AN)                                              # temple
    f.ball(P(0.010, 0.052, 0.050), (0.028, 0.030, 0.026), H, 0.030, "head", AN)                                              # root of the ear
    # muzzle: nostrils, upper lip, lower lip and chin
    f.ball(P(0.585, 0.030, 0.043), (0.021, 0.036, 0.032), H, 0.020, "muzzle", AN)
    f.ball(P(0.628, -0.006, 0), (0.046, 0.030, 0.040), H, 0.020, "muzzle", AN)
    f.ball(P(0.566, -0.078, 0), (0.034, 0.040, 0.022), H, 0.022, "muzzle", AN)
    f.ball(P(0.614, -0.064, 0), (0.035, 0.030, 0.0185), H, 0.007, "muzzle", AN)
    f.cut(P(0.596, 0.036, 0.064), (0.017, 0.024, 0.0125), 0.007, AN @ _spin(0.5))                                            # nostril
    f.skull = len(f.shapes)
    f.eye = seat(f.without(f.skull), P(0.168, 0.046, 0.090), HORSE_LOOK, HORSE_EYE_R, 0.50)
    f.cut(f.eye + HORSE_LOOK * 0.006, (0.0240, 0.0170, 0.0220), 0.003, frame(-HEAD_A * 0.2 + HEAD_N, HORSE_LOOK))


def _spin(a):
    """Turns the second and third column of a frame into each other."""
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def horse_paint(eye_at):
    BAY, DARK, LIGHT, BLACK, GREY = a3(0.400, 0.222, 0.128), a3(0.235, 0.130, 0.082), a3(0.530, 0.330, 0.205), a3(0.072, 0.058, 0.054), a3(0.170, 0.142, 0.135)

    def paint(P, N, g, E):
        """A bay: warm brown, darker along the back, black legs, mane and tail, a grey muzzle and a star."""
        x, y, z = P.T
        n = len(P)
        sh = {k: E[:, i:i + 1] for i, k in enumerate(HORSE_GROUPS)}
        big, mid = fbm(P, 0.16, 3), fbm(P, 0.045, 5)
        fine = noise(P, (0.006, 0.006, 0.045), 11)
        c = mixc(BAY, DARK, sstep(0.35, 1.0, N[:, 1]) * 0.45 + 0.22 * sstep(0.45, 0.85, big))
        c = mixc(c, LIGHT, sstep(0.2, 0.9, -N[:, 1]) * 0.30 + 0.30 * sstep(0.60, 0.80, fbm(P, 0.075, 8)) * sstep(0.9, 1.15, y))     # dapples
        neck = mixc(BAY, DARK, 0.25 + 0.2 * sstep(0.45, 0.85, big))
        c = c * (1 - sh["neck"]) + neck * sh["neck"]
        # points: the legs turn black from the knee and the hock down
        leg = (sh["front"] + sh["hind"])[:, 0]
        low = sstep(0.78, 0.56, y + (mid - 0.5) * 0.16) * sstep(0.2, 0.6, leg)
        c = mixc(c, BLACK, low * 0.94)
        dust = sstep(0.24, 0.10, y) * leg
        c = mixc(c, a3(0.36, 0.30, 0.24), dust * (0.25 + 0.35 * mid))
        # head
        s, f = (P - HEAD_O) @ HEAD_A, (P - HEAD_O) @ HEAD_N
        hd = (sh["head"] + sh["muzzle"])[:, 0]
        muz = sstep(0.42, 0.57, s + (mid - 0.5) * 0.05) * hd
        c = mixc(c, GREY, muz * 0.92)
        c = mixc(c, a3(0.34, 0.255, 0.235), muz * sstep(0.60, 0.64, s) * sstep(0.35, 0.65, mid) * 0.5)
        r = np.linalg.norm(P - eye_at, axis=1)
        c = mixc(c, BLACK, sstep(0.046, 0.026, r + (mid - 0.5) * 0.010) * hd * 0.80)
        star = np.hypot((s - 0.135) / 0.050, x / 0.026) + (mid - 0.5) * 0.9 + (fine - 0.5) * 0.3
        c = mixc(c, a3(0.82, 0.79, 0.75), sstep(1.08, 0.80, star) * hd * sstep(0.05, 0.08, f))
        c = np.where((g == "lid")[:, None], mixc(c, BLACK, 0.6), c)
        c = c * (0.86 + 0.18 * fine + 0.10 * mid)[:, None]
        rough = 0.50 + 0.10 * (mid - 0.5) + 0.14 * low + 0.18 * dust
        rough = rough * (1 - muz) + 0.62 * muz
        slot = P - on_head(0.596, 0.036, 0.064)
        c = mixc(c, a3(0.045, 0.028, 0.028), sstep(1.15, 0.85, np.sqrt((slot @ HEAD_A / 0.021) ** 2 + (slot @ HEAD_N / 0.0135) ** 2 + (slot[:, 0] / 0.012) ** 2)))
        lip = sstep(0.0085, 0.0045, np.abs(f + 0.0465)) * sstep(0.535, 0.550, s) * hd
        c = mixc(c, a3(0.050, 0.034, 0.034), lip)
        m = np.isin(g, ("mane", "tail"))
        strand = noise(P, (0.005, 0.10, 0.005), 13)
        c = np.where(m[:, None], mixc(a3(0.050, 0.041, 0.038), a3(0.190, 0.125, 0.090), sstep(0.55, 1.0, strand) * 0.75) * (0.8 + 0.5 * fine)[:, None], c)
        rough = np.where(m, 0.46, rough)
        m = g == "ear"
        c = np.where(m[:, None], mixc(mixc(BAY, DARK, 0.4), BLACK, sstep(2.17, 2.24, y)) * (0.85 + 0.3 * fine)[:, None], c)
        m = g == "ear_in"
        c = np.where(m[:, None], mixc(a3(0.40, 0.29, 0.22), a3(0.12, 0.085, 0.07), sstep(0.35, 0.75, fbm(P, (0.006, 0.05, 0.006), 9))), c)
        rough = np.where(m, 0.7, rough)
        m = g == "eye"
        c = np.where(m[:, None], iris(P, eye_at, HORSE_EYE_R, HORSE_LOOK, a3(0.235, 0.120, 0.055), a3(0.105, 0.052, 0.030), pupil=(0.46, 0.24), rim=0.80,
                                      white=(0.20, 0.15, 0.13)), c)
        rough = np.where(m, 0.06, rough)
        m = (g == "lid") & (r < HORSE_EYE_R + 0.0042)
        c = np.where(m[:, None], a3(0.040, 0.030, 0.029), c)
        rough = np.where(m, 0.35, rough)
        return c, rough
    return paint


def ribbon(skin, line, across, out, widths, W, group, cls=HAIR, dens=0.45, both=True, cup=0.22):
    """A lock of long hair: a thin band along `line` (n, 3), its edges bent back. across, out: unit vectors per point."""
    L, A, O = np.asarray(line, np.float64), np.asarray(across, np.float64), np.asarray(out, np.float64)
    w = np.asarray(widths, np.float64)[:, None] / 2
    G = np.stack([L - A * w - O * w * cup, L + O * w * cup, L + A * w - O * w * cup], 1)
    N = np.stack([O * 0.8 - A * 0.6, O, O * 0.8 + A * 0.6], 1)
    N /= np.linalg.norm(N, axis=2, keepdims=True)
    skin.grid(G, np.repeat(np.asarray(W)[:, None], 3, 1), group, cls, dens, both=both, normals=N, two=True)


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def _mane(skin, f, names):
    """Falls to the right of the crest; a forelock between the ears."""
    rng = np.random.default_rng(3)
    top = np.array([(0, 1.600, 0.36), (0, 1.660, 0.46), (0, 1.755, 0.59), (0, 1.870, 0.73), (0, 1.980, 0.86), (0, 2.062, 0.967), (0, 2.095, 1.030)])
    crest = f.onto(spline(top, 6), 0.0, steps=8)

    def lock(q, ln, w, lift, slant, dark=1.0):
        i = min(int(q), len(crest) - 2)
        p = crest[i] * (1 - q + i) + crest[i + 1] * (q - i)
        tan = _unit(crest[i + 1] - crest[i])
        line, nrm = [p + a3(-0.012, -0.014, 0)], [a3(-0.3, 0.95, 0)]
        c, d = p.copy(), a3(1.0, 0.25, 0.0) - tan * 0.15
        for j, step in enumerate((0.10, 0.18, 0.24, 0.26, 0.22)):
            c = f.onto((c + _unit(d) * ln * step)[None], steps=4)[0]
            n = f.normal(c[None])[0]
            line.append(c + n * lift * (0.6, 1.0, 1.0, 0.9, 0.7)[j])
            nrm.append(n)
            g = a3(0.10, -1.0, -0.10 + slant)
            d = g - n * float(np.dot(g, n))
        line, nrm = np.array(line), _unit(np.array(nrm))
        along = _unit(np.gradient(line, axis=0))
        W = np.repeat(f.weights(line[1:2]), len(line), 0)
        ribbon(skin, line, _unit(np.cross(nrm, along)), nrm, w * np.array([0.9, 1.0, 1.05, 1.0, 0.72, 0.10]), W, "mane", both="right", cup=0.12)
    last = len(crest) - 1.001
    for q in np.linspace(0, last, 26):
        lock(q, 0.185 + 0.05 * math.sin(math.pi * q / last), 0.074, 0.006, 0.0)
    for q in np.linspace(0, last, 40) + rng.uniform(-0.35, 0.35, 40):
        q = min(max(q, 0.0), last)
        lock(q, (0.19 + 0.07 * math.sin(math.pi * q / last)) * rng.uniform(0.75, 1.15), rng.uniform(0.034, 0.062), rng.uniform(0.010, 0.019),
             rng.uniform(-0.16, 0.16))
    H = _rigid(names, "horse_head")
    for k, (x, ln, lift) in enumerate(((0.0, 0.200, 0.016), (0.018, 0.180, 0.011), (-0.018, 0.185, 0.012), (0.034, 0.140, 0.007), (-0.034, 0.150, 0.007))):
        s = np.array([-0.035, 0.015, 0.075, 0.13, 0.19]) * (ln / 0.19)
        q = np.array([on_head(a, 0.06, x * (0.8 + 1.6 * a)) for a in s])
        q = f.cast(q - HEAD_N * 0.05, np.repeat(HEAD_N[None], 5, 0), far=0.3)
        n = f.normal(q)
        line = q + n * (lift * np.array([0.3, 1.0, 1.0, 0.9, 0.6]))[:, None]
        along = _unit(np.gradient(line, axis=0))
        ribbon(skin, line, _unit(np.cross(n, along)), n, 0.040 * np.array([0.8, 1.0, 0.95, 0.7, 0.1]), np.repeat(H[None], 5, 0), "mane", both=False)


def _horse_tail(skin, f, names):
    """Long hair from the dock down to the hocks round a dark core."""
    rng = np.random.default_rng(8)
    core = spline([(0, 1.545, -0.835, 0.034), (0, 1.520, -0.900, 0.042), (0, 1.400, -0.955, 0.050), (0, 1.200, -0.985, 0.060), (0, 0.980, -0.995, 0.058),
                   (0, 0.780, -0.985, 0.040), (0, 0.660, -0.972, 0.012)], 2)
    wt = chain(["tail_1", "tail_2"], [((0, 1.33, -0.95), (0, -1, -0.1), 0.10)], names)
    axis = _unit(np.gradient(core[:, :3], axis=0))
    back = _unit(np.cross(axis, a3(1, 0, 0)))
    back *= np.sign(-back[:, 2:3])
    ang = np.linspace(0, 2 * math.pi, 10, endpoint=False)
    G = np.array([[c[:3] + (a3(1, 0, 0) * math.cos(a) + b * math.sin(a)) * c[3] * 0.85 for a in ang] for c, b in zip(core, back)])
    skin.grid(G, wt(G.reshape(-1, 3)).reshape(len(core), 10, -1), "tail", HAIR, 0.5, close=True, both=False,
              normals=np.concatenate([G - core[:, None, :3], (G - core[:, None, :3])[:, :1]], 1))
    n = 30
    for k in range(n):
        a = 2 * math.pi * (k * 0.618034 % 1.0)
        i0, i1 = rng.uniform(0, 3.0), rng.uniform(9.2, 12.0)
        t = np.linspace(i0, i1, 7)
        q = np.stack([np.interp(t, np.arange(len(core)), core[:, j]) for j in range(4)], 1)
        b = _unit(np.stack([np.interp(t, np.arange(len(core)), back[:, j]) for j in range(3)], 1))
        w_ = a + rng.uniform(-0.3, 0.3) * np.linspace(0, 1, 7)
        o = a3(1, 0, 0) * np.cos(w_)[:, None] + b * np.sin(w_)[:, None]
        out = 1.0 + 0.22 * rng.random() + 0.25 * np.linspace(0, 1, 7) ** 2
        line = q[:, :3] + o * (np.maximum(q[:, 3], 0.020) * out)[:, None]
        along = _unit(np.gradient(line, axis=0))
        ribbon(skin, line, _unit(np.cross(o, along)), o, rng.uniform(0.038, 0.054) * np.array([0.7, 1.0, 1.0, 1.0, 0.9, 0.7, 0.1]), wt(q[:, :3]), "tail", both=False)


@functools.lru_cache(None)
def horse(names):
    """(field, (positions, normals, uv, weights, classes, PNG)) of the horse for the bones `names` (a tuple)."""
    names = list(names)
    f = horse_field(names)
    skin = Skin(names, HORSE_GROUPS)
    boxes = [(*_around(f.eye, (0.030, 0.036, 0.036)), 0.0105),                                              # round the eye
             (*_around([on_head(a, b) for a in (0.505, 0.690) for b in (-0.120, 0.080)], (0.11, 0.0, 0.0)), 0.0092),     # muzzle
             ((0, 1.44, 0.98), (0.2, 2.25, 1.70), 0.0190),                                                  # head
             ((0, 0.05, 0.42), (0.3, 0.86, 0.82), 0.0215), ((0, 0.05, -1.0), (0.3, 0.86, -0.45), 0.0215),     # legs
             ((0, 0.60, -1.05), (0.5, 2.25, 1.30), 0.0430)]
    _add_field(skin, f, boxes, {g: COAT for g in HORSE_GROUPS}, (1.7, 1.6, 1.3, 1.0, 1.0, 0.9))
    for r in skin.rows:                             # nothing is seen under the bandages
        c = r["P"].mean(1)
        top = np.where(c[:, 2] > 0, WRAP_TOP["front"], WRAP_TOP["back"])
        hid = (c[:, 1] < top - 0.02) & (c[:, 1] > 0.225)
        for k in ("P", "N", "W", "E", "g", "c", "d", "both", "two"):
            r[k] = r[k][~hid]
    H = _rigid(names, "horse_head")
    eye(skin, H, f.eye, HORSE_EYE_R, HORSE_LOOK, (0, 1, 0), dens=5.0)
    lids(skin, f.without(f.skull), f.eye, HORSE_EYE_R, HORSE_LOOK, -HEAD_A * 0.35 + HEAD_N, 0.98, 0.52, 0.46, tilt=0.05, thick=0.0026, puff=0.002, bones=H, cls=COAT, dens=3.0)
    ear(skin, H, on_head(0.012, 0.040, 0.046), on_head(0.012, 0.040, 0.046) + a3(0.028, 0.178, 0.012), (0.55, 0.05, 0.83), 0.030, 0.030, "ear", cls=(COAT, FUR), dens=1.3,
        thick=0.005)
    _mane(skin, f, names)
    _horse_tail(skin, f, names)
    out = skin.finish(horse_paint(f.eye), 1024, 620.0, SWAP(names))
    return f, out


def _around(points, pad):
    P = np.atleast_2d(points)
    lo, hi = P.min(0) - pad, P.max(0) + pad
    lo[0] = max(lo[0], 0.0)
    return tuple(lo), tuple(hi)


# ---------------------------------------------------------------------------
# what they wear: straps laid tight over the body
# ---------------------------------------------------------------------------

def taut(field, c, u, w, n, angles=None, bridge=True, far=0.5):
    """Points where a strap round the body lies on the skin: in the plane through c spanned by u and w, one per direction
    (closed ring, or the given angles in degrees; 0 = u, 90 = w). bridge: tight across hollows."""
    from scipy.spatial import ConvexHull
    c, u, w = a3(c), a3(u) / np.linalg.norm(u), a3(w) / np.linalg.norm(w)
    full = np.linspace(0, 2 * math.pi, 96, endpoint=False)
    D = np.outer(np.cos(full), u) + np.outer(np.sin(full), w)
    r = np.linalg.norm(field.cast(c, D, far=far) - c, axis=1)
    a = np.linspace(0, 2 * math.pi, n, endpoint=False) if angles is None else np.radians(angles)
    if bridge:
        q = np.stack([r * np.cos(full), r * np.sin(full)], 1)
        eq = ConvexHull(q).equations                  # n . p + d <= 0
        dirs = np.stack([np.cos(a), np.sin(a)], 1)
        s = dirs @ eq[:, :2].T
        r = np.where(s > 1e-9, -eq[:, 2] / np.maximum(s, 1e-9), np.inf).min(1)
    else:
        r = np.interp(a % (2 * math.pi), np.append(full, 2 * math.pi), np.append(r, r[0]))
    return c + (np.outer(np.cos(a), u) + np.outer(np.sin(a), w)) * r[:, None]


def sheet(geo, G, W, color, mat="cloth", cls=None, close=False, out=None):
    """A grid of points as a mesh in palette colours: one, or color(row, column) for every cell. W: weights per point or
    for all; out: which way it faces (one vector, or one per point)."""
    import glb
    G = np.asarray(G, np.float64)
    if close:
        G = np.concatenate([G, G[:, :1]], 1)
    nr, nc = G.shape[:2]
    du, dv = np.gradient(G, axis=1), np.gradient(G, axis=0)
    if close:
        du[:, 0] = du[:, -1] = (G[:, 1] - G[:, -2]) / 2
    N = np.cross(du, dv)
    if out is not None:
        o = np.broadcast_to(out, G[:, :-1].shape if close else G.shape)
        if (N[:, :o.shape[1]] * o).sum() < 0:
            N = -N
    N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-12)
    W = np.asarray(W, np.float64)
    if W.ndim == 1:
        W = np.broadcast_to(W, (nr, nc, len(W)))
    elif close:
        W = np.concatenate([W, W[:, :1]], 1)
    i, j = np.meshgrid(np.arange(nr - 1), np.arange(nc - 1), indexing="ij")
    k = (i * nc + j).ravel()
    F = np.concatenate([np.stack([k, k + 1, k + nc + 1], 1), np.stack([k, k + nc + 1, k + nc], 1)])
    uv = np.array([glb.pal_uv(color(a, b) if callable(color) else color) for a, b in zip(i.ravel(), j.ravel())] * 2)
    V, N, W = G.reshape(-1, 3), N.reshape(-1, 3), W.reshape(nr * nc, -1)
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    ok = np.linalg.norm(fn, axis=1) > 1e-12
    F, uv = F[ok], uv[ok]
    if (fn[ok] * N[F].sum(1)).sum() < 0:
        F = F[:, ::-1]
    F = F.ravel()
    geo.add_mesh(mat, V[F], N[F], np.repeat(uv, 3, 0), W[F], None if cls is None else shading.C[cls])


def strap(geo, field, rings, thick, color, cls="leather", mat="cloth", close=True, weights=None):
    """A band over the skin: rings = its outline from one edge to the other, each (n, 3) on the skin (taut)."""
    R = np.asarray(rings, np.float64)
    m = len(R)
    mid = R.mean(1 if close else (0, 1), keepdims=True)
    out = R - mid
    if close:                                          # away from the middle of the body
        t = R[-1] - R[0]
        t = (t / np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9))[None]
        out = out - (out * t).sum(2, keepdims=True) * t
    else:
        out = field.normal(R.reshape(-1, 3)).reshape(R.shape)
    out /= np.maximum(np.linalg.norm(out, axis=2, keepdims=True), 1e-9)
    f = np.linspace(0, 1, m)
    rows = [R[0] - out[0] * 0.003, R[0] + out[0] * thick * 0.7]
    rows += [R[i] * 1.0 + out[i] * thick * (1.0 + 0.12 * math.sin(math.pi * f[i])) for i in range(1, m - 1)]
    if m == 2:
        for q in (0.14, 0.86):
            rows.append(R[0] * (1 - q) + R[1] * q + (out[0] * (1 - q) + out[1] * q) * thick)
    rows += [R[-1] + out[-1] * thick * 0.7, R[-1] - out[-1] * 0.003]
    G = np.array(rows)
    W = field.weights(R.mean(0)) if weights is None else np.broadcast_to(weights, (R.shape[1], len(weights)))
    limb = np.array([str(n).endswith(("_L", "_R")) for n in field.names])
    W = np.where(limb, W * 0.35, W)
    W = W / W.sum(1, keepdims=True)
    o = np.array([out[min(int(q * m), m - 1)] for q in np.linspace(0, 1, len(G))])
    sheet(geo, G, np.broadcast_to(W, (len(G),) + W.shape), color, mat, cls, close, o)


def cord(geo, line, r, W, color, cls="leather", mat="cloth", sides=7):
    """A round cord through the points of `line`, W: weights per point."""
    L = np.asarray(line, np.float64)
    t = np.gradient(L, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    u = np.cross(t, a3(0, 1, 0))
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    v = np.cross(u, t)
    a = np.linspace(0, 2 * math.pi, sides, endpoint=False)
    o = u[:, None] * np.cos(a)[None, :, None] + v[:, None] * np.sin(a)[None, :, None]
    sheet(geo, L[:, None] + o * r, np.repeat(np.asarray(W)[:, None], sides, 1), color, mat, cls, close=True, out=o)


def trunk_weights(field, P):
    """The body's bone weights at P, the legs' share taken over by the trunk: for what is strapped on."""
    P = np.asarray(P, np.float64)
    W = field.weights(P.reshape(-1, 3))
    W = np.where([str(n).endswith(("_L", "_R")) for n in field.names], W * 0.05, W)
    return (W / W.sum(1, keepdims=True)).reshape(P.shape[:-1] + (-1,))
