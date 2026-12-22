"""Sculpting kit for the animals (the guard dog and the police horse).

A body is a signed distance field: tubes (trunk, neck, legs) and ellipsoids (muscles, skull, paws) melted together, so
there are no joins between a shoulder and the ribs. From the field come

  * one skin (a surface net, its corners moved exactly onto the surface), finer where it matters - boxes with a cell
    size of their own, e.g. for the head and the paws;
  * the normals (the field's gradient);
  * the bone weights: every shape belongs to a bone or a chain of them, and a point follows the shapes near it. They
    depend on the place alone, so neighbouring meshes and straps laid on the skin move together;
  * the coat: a texture painted by a function of the place, laid out in flat patches (Skin.finish).

Everything is modelled on the animal's left (x >= 0) and mirrored. Points are arrays (N, 3), metres, glTF axes."""
import io
import math

import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

X = np.array([1.0, 0.0, 0.0])


def a3(*p):
    return np.asarray(p if len(p) > 1 else p[0], np.float64)


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def spline(rows, k):
    """Catmull-Rom through rows (any columns), k points per span."""
    P = np.asarray(rows, np.float64)
    out = []
    for i in range(len(P) - 1):
        p0, p1, p2, p3 = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
        t = (np.arange(k) / k)[:, None]
        out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2 + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    return np.concatenate(out + [P[-1:]])


def chain(bones, joints, names):
    """Bone weights along a chain of bones: joints[i] = (point, direction, half width of the bend) between bones[i] and
    bones[i + 1]. Returns a function of the points."""
    ix = [names.index(b) for b in bones]

    def weights(P):
        W = np.zeros((len(P), len(names)))
        left = np.ones(len(P))
        W[:, ix[0]] = 1.0
        for (K, d, r), i in zip(joints, ix[1:]):
            d = a3(d) / np.linalg.norm(d)
            t = sstep(-r, r, (P - a3(K)) @ d)
            W *= (1 - t)[:, None]
            W[:, i] += t
        return W
    return weights


class Field:
    """Shapes melted together. Every shape: k how softly it melts into the ones before it, bone a name or a function
    (chain), group a word for the painter."""

    def __init__(self, names, mid=0.004, blend=0.012):
        self.names = names
        self.shapes = []
        self.fur = None         # function of the points: how far the coat stands out there
        self.mid = mid          # rounds the crease the mirror leaves between the two halves
        self.blend = blend      # how gradually the bones of neighbouring shapes take over

    # --- shapes ---------------------------------------------------------------------------------------------------
    def tube(self, rows, bone, k=0.02, group="body", n=2.2, cap=0.6, pinch=(0.0, 0.0), sub=5, across=X):
        """rows: (x, y, z, half width, height above the axis, below it); above is where across x direction points.
        pinch: how much narrower it is at the top and at the bottom."""
        R = spline(rows, sub)
        R[:, 3:] = np.maximum(R[:, 3:], 1e-4)
        A, B = R[:-1, :3], R[1:, :3]
        d = B - A
        T = np.gradient(R[:, :3], axis=0)
        T /= np.linalg.norm(T, axis=1, keepdims=True)
        up = np.cross(T, across)
        up /= np.linalg.norm(up, axis=1, keepdims=True)
        L2 = (d * d).sum(1)
        L = np.sqrt(L2)
        ends = [min(R[0, 3:]) * cap * 1.6, min(R[-1, 3:]) * cap * 1.6]

        def dist(P):
            u = np.clip(((P[:, None] - A[None]) * d[None]).sum(2) / L2, 0, 1)
            q = P[:, None] - (A[None] + d[None] * u[..., None])
            i = (q * q).sum(2).argmin(1)
            f = i + u[np.arange(len(P)), i]
            for turn in range(5):                       # on to where the axis is square to the point: no jump between pieces
                i = np.minimum(f.astype(int), len(R) - 2)
                w = (f - i)[:, None]
                S = R[i] * (1 - w) + R[i + 1] * w
                t = T[i] * (1 - w) + T[i + 1] * w
                t /= np.linalg.norm(t, axis=1, keepdims=True)
                if turn < 4:
                    f = np.clip(f + np.clip(((P - S[:, :3]) * t).sum(1) / L[i], -0.7, 0.7), 0.0, len(R) - 1.0)
            v = up[i] * (1 - w) + up[i + 1] * w
            q = P - S[:, :3]
            ax = (q * t).sum(1)
            ax = np.where((f <= 0) & (ax < 0), -ax, np.where((f >= len(R) - 1) & (ax > 0), ax, 0.0))
            b = (q * v).sum(1)
            a = np.abs((q * np.cross(v, t)).sum(1))
            hb = np.where(b > 0, S[:, 4], S[:, 5])
            b = np.abs(b)
            s = np.clip(b / hb, 0, 1)
            hw = S[:, 3] * (1 - np.where((q * v).sum(1) > 0, pinch[0], pinch[1]) * s)
            hc = np.where(f <= 0, ends[0], ends[1])
            return _super(np.stack([a, b, ax], 1), np.stack([hw, hb, hc], 1), n)
        r = R[:, 3:].max(1, keepdims=True) + max(ends)
        self._add(dist, bone, k, group, ((R[:, :3] - r).min(0), (R[:, :3] + r).max(0)))
        return R

    def ball(self, c, r, bone, k=0.02, group="body", R=None, n=2.0):
        """Ellipsoid with half axes r, turned by R (columns: its axes)."""
        c, r = a3(c), a3(r)
        self._add(lambda P: _super(np.abs((P - c) if R is None else (P - c) @ R), r[None], n), bone, k, group, _box(c, r, R))

    def cut(self, c, r, k=0.004, R=None, n=2.0):
        """Takes an ellipsoid away again."""
        c, r = a3(c), a3(r)
        self.shapes.append((lambda P: _super(np.abs((P - c) if R is None else (P - c) @ R), r[None], n), None, k, None, _box(c, r, R)))

    def cut_tube(self, rows, k=0.004, n=2.2, cap=0.6, sub=5):
        self.tube(rows, self.names[0], k, "body", n, cap, sub=sub)
        f, _, _, _, box = self.shapes.pop()
        self.shapes.append((f, None, k, None, box))

    def _add(self, dist, bone, k, group, box):
        if not callable(bone):
            i = self.names.index(bone)

            def one(P, i=i):
                W = np.zeros((len(P), len(self.names)))
                W[:, i] = 1.0
                return W
            bone = one
        self.shapes.append((dist, bone, k, group, box))

    # --- what comes out of it ---------------------------------------------------------------------------------------
    def fold(self, P):
        P = np.array(P, np.float64)
        P[:, 0] = np.sqrt(P[:, 0] ** 2 + self.mid ** 2) - self.mid * 0.5
        return P

    def __call__(self, P):
        P = np.atleast_2d(P)
        if len(P) > CHUNK:
            return np.concatenate([self(P[i:i + CHUNK]) for i in range(0, len(P), CHUNK)])
        P = self.fold(P)
        d = np.full(len(P), 9.0)
        for f, bone, k, _, box in self.shapes:
            far = _away(P, box)
            m = far < (d + k if bone is not None else k - d)
            if not m.any():
                continue
            e, dm = _beyond(f(P[m]), far[m]), d[m]
            if bone is None:                 # cut: the larger of the body and the hole's outside
                h = np.maximum(k - np.abs(dm + e), 0.0) / k
                d[m] = np.maximum(dm, -e) + h * h * k * 0.25
            else:
                h = np.maximum(k - np.abs(dm - e), 0.0) / k
                d[m] = np.minimum(dm, e) - h * h * k * 0.25
        if self.fur is not None:
            m = np.abs(d) < 0.03
            if m.any():
                d[m] -= self.fur(P[m])
        return d

    def without(self, first):
        """The same body with the shapes from number `first` on left out (e.g. before the holes for the eyes)."""
        f = Field(self.names, self.mid, self.blend)
        f.shapes, f.fur = self.shapes[:first], self.fur
        return f

    def slope(self, P, e=4e-4):
        """(distance, gradient) from four points round each one."""
        d = np.stack([self(P + e * t) for t in TETRA], 1)
        return d.mean(1), d @ TETRA * (0.75 / e)

    def grad(self, P, e=4e-4):
        return self.slope(P, e)[1]

    def normal(self, P, e=8e-4):
        g = self.grad(P, e)
        n = np.linalg.norm(g, axis=1, keepdims=True)
        return np.where(n > 1e-6, g / np.maximum(n, 1e-9), [0.0, 1.0, 0.0])

    def onto(self, P, level=0.0, steps=5, most=0.02):
        """Moves points onto the surface (or `level` above it)."""
        P = np.array(P, np.float64)
        for _ in range(steps):
            d, g = self.slope(P)
            s = (d - level) / np.maximum((g * g).sum(1), 0.05)
            P -= np.clip(s[:, None] * g, -most, most)
        return P

    def lift(self, P, level=0.0):
        """Points that sank below the surface are brought back up to it, the others stay."""
        d, g = self.slope(P)
        return P + g * (np.maximum(level - d, 0.0) / np.maximum((g * g).sum(1), 0.05))[:, None]

    def cast(self, O, D, level=0.0, far=0.5):
        """From far out along the directions D back towards O: where the body begins."""
        O, D = np.broadcast_arrays(np.atleast_2d(np.asarray(O, np.float64)), np.atleast_2d(np.asarray(D, np.float64)))
        D = D / np.linalg.norm(D, axis=1, keepdims=True)
        t = np.full(len(D), far)
        for _ in range(60):
            t -= np.maximum(self(O + D * t[:, None]) - level, 0.0) * 0.7
        return O + D * np.maximum(t, 0.0)[:, None]

    def weights(self, P):
        P = self.fold(P)
        use, D = self._each(P)
        q = np.exp(-(D - D.min(1, keepdims=True)) / self.blend)
        q[q < 0.02] = 0.0
        W = np.zeros((len(P), len(self.names)))
        for i, (_, bone, *_) in enumerate(use):
            m = q[:, i] > 0
            if m.any():
                W[m] += bone(P[m]) * q[m, i][:, None]
        return W / W.sum(1, keepdims=True)

    def group(self, P):
        use, D = self._each(self.fold(P))
        return np.array([s[3] for s in use])[D.argmin(1)]

    def shares(self, P, groups, soft=0.018):
        """How much of every group a point is (n, len(groups)): for colours that run into each other."""
        use, D = self._each(self.fold(P))
        q = np.exp(-(D - D.min(1, keepdims=True)) / soft)
        out = np.stack([sum([q[:, i] for i, s in enumerate(use) if s[3] == g], np.zeros(len(D))) for g in groups], 1)
        return out / np.maximum(out.sum(1, keepdims=True), 1e-9)

    def _each(self, P):
        """The distance to every shape by itself (far ones: to their box)."""
        use = [s for s in self.shapes if s[1] is not None]
        D = np.stack([_away(P, s[4]) for s in use], 1)
        near = D.min(1) + 0.08
        for i, s in enumerate(use):
            m = D[:, i] < near
            if m.any():
                D[m, i] = _beyond(s[0](P[m]), D[m, i])
        return use, D

    def skin(self, boxes, relax=6):
        """Meshes of the left half: boxes = [(low corner, high corner, cell size)], the finest first; each box leaves out
        what an earlier one covers. Returns [(vertices, faces, cell size)]."""
        out = []
        for i, (lo, hi, h) in enumerate(boxes):
            V, F = _net(self, a3(lo) - 1.5 * h, a3(hi) + 1.5 * h, h)
            if not len(F):
                continue
            V = self.onto(V, most=0.4 * h)
            V[np.abs(V[:, 0]) < 1e-9 + 0.02 * h, 0] = 0.0
            V = self._even(V, F, relax, h)
            c = V[F].mean(1)
            keep = ((c >= a3(lo)) & (c <= a3(hi))).all(1)
            for l2, h2, _ in boxes[:i]:       # a small overlap, both lie on the same surface
                keep &= ~((c > a3(l2) + [-9, 0.6 * h, 0.6 * h]) & (c < a3(h2) - 0.6 * h)).all(1)
            F = F[keep]
            u, F = np.unique(F, return_inverse=True)
            out.append((V[u], F.reshape(-1, 3), h))
        return out

    def _even(self, V, F, n, h):
        """Spreads the corners evenly over the surface."""
        e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
        e = np.concatenate([e, e[:, ::-1]])
        N = len(V)
        M = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (N, N)).tocsr()
        M.data[:] = 1.0
        deg = np.maximum(np.asarray(M.sum(1)).ravel(), 1)[:, None]
        mid = V[:, 0] == 0.0
        for _ in range(n):
            d = (M @ V) / deg - V
            nr = self.normal(V)
            d -= nr * (d * nr).sum(1, keepdims=True)
            d[mid, 0] = 0.0
            V = self.onto(V + 0.5 * d, steps=2, most=0.3 * h)
            V[mid, 0] = 0.0
        return V


CHUNK = 20000
TETRA = np.array([[1, 1, 1], [1, -1, -1], [-1, 1, -1], [-1, -1, 1]], np.float64) / math.sqrt(3)


def _box(c, r, R):
    e = r if R is None else np.sqrt(((R * r) ** 2).sum(1))
    return c - e, c + e


def _away(P, box):
    q = np.maximum(np.maximum(box[0] - P, P - box[1]), 0.0)
    return np.sqrt((q * q).sum(1))


def _beyond(d, far):
    """A shape is never nearer than its box (so nothing jumps where far shapes are left out)."""
    return np.where(far > 0, np.maximum(d, far), d)


def _super(q, r, n):
    """Distance to a superellipsoid with half axes r (first order: exact at its surface). q >= 0."""
    a = np.maximum(q, 0.0) / r
    if n == 2.0:
        m = np.sqrt((a * a).sum(1))
        g = np.sqrt(((a / r) ** 2).sum(1)) / np.maximum(m, 1e-9)
    else:
        s = (a ** n).sum(1)
        m = s ** (1.0 / n)
        g = np.sqrt((((a ** (n - 1)) / r) ** 2).sum(1)) * np.maximum(m, 1e-9) ** (1 - n)
    small = np.broadcast_to(r, q.shape).min(1)
    return np.where(m < 0.05, -small, np.maximum((m - 1.0) / np.maximum(g, 1e-9), -small))


def _net(f, lo, hi, h):
    """Surface net of f = 0 in a box; the x planes lie at (i - 1/2) h, so its cells sit astride the middle."""
    nx = int(math.ceil(hi[0] / h)) + 2
    i0 = max(0, int(math.floor(lo[0] / h)))
    x = (np.arange(i0, nx) - 0.5) * h
    y = np.arange(math.floor(lo[1] / h), math.ceil(hi[1] / h) + 1) * h
    z = np.arange(math.floor(lo[2] / h), math.ceil(hi[2] / h) + 1) * h
    G = np.stack(np.meshgrid(x, y, z, indexing="ij"), -1)
    g = 4                                      # first every fourth point: the rest only near the surface
    ax = [np.unique(np.append(np.arange(0, len(v), g), len(v) - 1)) for v in (x, y, z)]
    C = G[np.ix_(*ax)]
    c = f(C.reshape(-1, 3)).reshape(C.shape[:3])
    D = c
    for i in range(3):
        n = G.shape[i]
        t = np.interp(np.arange(n), ax[i], np.arange(len(ax[i])))
        a = np.minimum(t.astype(int), len(ax[i]) - 2) if len(ax[i]) > 1 else np.zeros(n, int)
        w = (t - a).reshape([-1 if k == i else 1 for k in range(3)])
        D = np.take(D, a, i) * (1 - w) + np.take(D, np.minimum(a + 1, len(ax[i]) - 1), i) * w
    m = np.abs(D) < 2.6 * g * h
    D[m] = f(G[m])
    S = D < 0
    c = tuple(s - 1 for s in D.shape)
    acc, cnt = np.zeros(c + (3,)), np.zeros(c)
    corner = [(a, b, e) for a in (0, 1) for b in (0, 1) for e in (0, 1)]
    at = lambda A, o: A[o[0]:o[0] + c[0], o[1]:o[1] + c[1], o[2]:o[2] + c[2]]
    for o in corner:
        for ax in range(3):
            if o[ax]:
                continue
            p = tuple(v + (1 if i == ax else 0) for i, v in enumerate(o))
            d0, d1 = at(D, o), at(D, p)
            m = (d0 < 0) != (d1 < 0)
            t = np.where(m, d0 / np.where(m, d0 - d1, 1.0), 0.0)[..., None]
            acc += np.where(m[..., None], at(G, o) * (1 - t) + at(G, p) * t, 0.0)
            cnt += m
    on = cnt > 0
    idx = np.full(c, -1)
    idx[on] = np.arange(on.sum())
    V = acc[on] / cnt[on][:, None]
    faces = []
    for ax in range(3):
        b1, b2 = (ax + 1) % 3, (ax + 2) % 3
        o0 = [slice(None)] * 3
        o1 = [slice(None)] * 3
        o0[ax], o1[ax] = slice(0, -1), slice(1, None)
        flip = S[tuple(o0)] != S[tuple(o1)]
        E = np.argwhere(flip)
        E = E[(E[:, b1] > 0) & (E[:, b2] > 0) & (E[:, b1] < D.shape[b1] - 1) & (E[:, b2] < D.shape[b2] - 1)]
        if not len(E):
            continue
        q = []
        for da, db in ((-1, -1), (0, -1), (0, 0), (-1, 0)):
            k = E.copy()
            k[:, b1] += da
            k[:, b2] += db
            q.append(idx[k[:, 0], k[:, 1], k[:, 2]])
        q = np.stack(q, 1)
        inside = S[E[:, 0], E[:, 1], E[:, 2]]
        q[~inside] = q[~inside][:, ::-1]
        faces.append(q[(q >= 0).all(1)])
    if not faces:
        return V, np.zeros((0, 3), int)
    Q = np.concatenate(faces)
    short = np.linalg.norm(V[Q[:, 0]] - V[Q[:, 2]], axis=1) <= np.linalg.norm(V[Q[:, 1]] - V[Q[:, 3]], axis=1)
    A, B = Q[short], Q[~short]
    return V, np.concatenate([A[:, [0, 1, 2]], A[:, [0, 2, 3]], B[:, [0, 1, 3]], B[:, [1, 2, 3]]])


# ---------------------------------------------------------------------------
# noise for the painters
# ---------------------------------------------------------------------------

def _hash(i, j, k, seed):
    h = (i * 374761393 + j * 668265263 + k * 2147483647 + seed * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0


def noise(P, size, seed=0):
    """Smooth value noise 0..1; size: the grain in metres, one number or one per axis."""
    q = P / np.asarray(size, np.float64)
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3 - 2 * f)
    out = 0.0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                w = np.where(a, f[:, 0], 1 - f[:, 0]) * np.where(b, f[:, 1], 1 - f[:, 1]) * np.where(c, f[:, 2], 1 - f[:, 2])
                out = out + w * _hash(i[:, 0] + a, i[:, 1] + b, i[:, 2] + c, seed)
    return out


def fbm(P, size, seed=0, octaves=3):
    s = np.asarray(size, np.float64)
    return sum(noise(P, s / 2 ** o, seed + o) * 0.5 ** o for o in range(octaves)) / sum(0.5 ** o for o in range(octaves))


# ---------------------------------------------------------------------------
# the painted skin
# ---------------------------------------------------------------------------

class Skin:
    """Collects the painted meshes of the left half and lays them out in one texture. groups: the words whose shares
    (Field.shares) the painter gets for every texel."""

    def __init__(self, names, groups=()):
        self.names, self.groups, self.rows = names, list(groups), []

    def add(self, V, F, N, W, group, cls, dens=1.0, both=True, share=None, two=False):
        """V, N, W, share per vertex; group (a word, or one per face) and cls (a class number, or one per face).
        both: mirrored onto the right side as well ("right": only there); two: seen from both sides."""
        n = len(F)
        g = np.broadcast_to(np.asarray(group, dtype=object), (n,)).copy()
        E = np.zeros((n, 3, len(self.groups)))
        if share is not None:
            E = share[F]
        else:
            for i, w in enumerate(self.groups):
                E[g == w, :, i] = 1.0
        self.rows.append(dict(P=V[F], N=N[F], W=W[F], g=g, E=E, two=np.full(n, two),
                              c=np.broadcast_to(np.asarray(cls), (n,)).astype(np.int32).copy(), d=np.full(n, float(dens)),
                              both=np.full(n, {True: 1, False: 0, "right": 2}[both]), part=len(self.rows)))

    def grid(self, G, W, group, cls, dens=1.0, flip=False, both=True, close=False, normals=None, two=False, share=None):
        """A sheet through a grid of points G (rows, columns, 3); W: weights (bones,) or per point."""
        G = np.asarray(G, np.float64)
        nr, nc = G.shape[:2]
        if close:
            G = np.concatenate([G, G[:, :1]], 1)
            nc += 1
        du = np.gradient(G, axis=1)
        if close:
            du[:, 0] = du[:, -1] = (G[:, 1] - G[:, -2]) / 2
        dv = np.gradient(G, axis=0)
        N = np.cross(du, dv) * (-1.0 if flip else 1.0)
        if normals is not None:
            N = np.asarray(normals, np.float64)
        ln = np.linalg.norm(N, axis=2, keepdims=True)
        if (ln < 1e-12).any():                # a row drawn together to a point: the next row's normal
            for i in range(nr):
                if (ln[i] < 1e-12).any():
                    o = i + 1 if i + 1 < nr else i - 1
                    N[i] = N[o].mean(0)
            ln = np.linalg.norm(N, axis=2, keepdims=True)
        N = N / np.maximum(ln, 1e-12)
        i = np.arange((nr - 1) * nc).reshape(nr - 1, nc)[:, :-1].ravel()
        F = np.concatenate([np.stack([i, i + 1, i + nc + 1], 1), np.stack([i, i + nc + 1, i + nc], 1)])
        if flip:
            F = F[:, ::-1]
        V = G.reshape(-1, 3)
        fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
        a = np.linalg.norm(fn, axis=1)
        if normals is not None and (fn * N.reshape(-1, 3)[F].sum(1)).sum() < 0:
            F = F[:, ::-1]
        F = F[a > 1e-12]
        W = np.asarray(W, np.float64)
        W = np.broadcast_to(W, (len(V), W.shape[-1])) if W.ndim == 1 else np.concatenate([W, W[:, :1]], 1).reshape(len(V), -1) if close else W.reshape(len(V), -1)
        self.add(V, F, N.reshape(-1, 3), W, group, cls, dens, both, None if share is None else np.broadcast_to(share, (len(V), len(self.groups))), two)

    def finish(self, paint, size, density, swap):
        """Paints the texture and returns (positions, normals, uv, weights, class per corner, PNG bytes). paint(P, N, group,
        shares) -> (colour 0..1 sRGB (n, 3), roughness (n,)). density: texels per metre at most. swap: {bone: bone of the
        other side}."""
        get = lambda k: np.concatenate([r[k] for r in self.rows])
        P, N, W, E, g, c, two = (get(k) for k in ("P", "N", "W", "E", "g", "c", "two"))
        part = np.concatenate([np.full(len(r["P"]), r["part"]) for r in self.rows])
        uv, self.scale = _layout(P, N, g, part, get("d"), size, density)        # texels per metre at density 1
        png = _paint(P, N, g, E, uv, paint, size)
        if two.any():
            P, N, W, uv = (np.concatenate([q, q[two][:, ::-1]]) for q in (P, N, W, uv))
            c = np.concatenate([c, c[two]])
        m = get("both") != 0                                                    # what the right half gets
        left = get("both") != 2
        m, left = np.concatenate([m, m[two]]), np.concatenate([left, left[two]])
        sw = [self.names.index(swap.get(b, b)) for b in self.names]
        Pm, Nm, Wm, um = (q[m][:, ::-1] for q in (P, N, W, uv))
        flip = np.array([-1.0, 1.0, 1.0])
        P2 = np.concatenate([P[left], Pm * flip]).reshape(-1, 3)
        N2 = np.concatenate([N[left], Nm * flip]).reshape(-1, 3)
        W2 = np.concatenate([W[left], Wm[:, :, sw]]).reshape(len(P2), -1)
        u2 = np.concatenate([uv[left], um]).reshape(-1, 2)
        return P2, N2, u2 / size, W2, np.repeat(np.concatenate([c[left], c[m]]), 3), png


def _layout(P, N, g, part, dens, size, density):
    """Texture places (texels) for all triangles: flat patches seen along the axis they face, packed on shelves."""
    n = len(P)
    fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-15)
    ax = np.abs(fn).argmax(1)
    side = ax * 2 + (np.take_along_axis(fn, ax[:, None], 1)[:, 0] < 0)
    key = np.round(P.reshape(-1, 3) * 1e6).astype(np.int64)
    _, vid = np.unique(key, axis=0, return_inverse=True)
    vid = vid.reshape(-1, 3)
    # neighbours over edges
    e = np.sort(np.concatenate([vid[:, [0, 1]], vid[:, [1, 2]], vid[:, [2, 0]]]), 1)
    t = np.tile(np.arange(n), 3)
    o = np.lexsort((e[:, 1], e[:, 0]))
    e, t = e[o], t[o]
    same = (e[1:] == e[:-1]).all(1)
    A, B = t[:-1][same], t[1:][same]
    _, gi = np.unique(g.astype(str), return_inverse=True)
    ok = (part[A] == part[B]) & (gi[A] == gi[B])
    A, B = A[ok], B[ok]
    # single triangles that face another way than all round them join their neighbours
    for _ in range(4):
        votes = np.zeros((n, 6))
        np.add.at(votes, (A, side[B]), 1)
        np.add.at(votes, (B, side[A]), 1)
        votes[np.arange(n), side] += 0.9
        dirs = np.repeat(np.eye(3), 2, 0) * np.tile([1.0, -1.0], 3)[:, None]
        votes[(fn @ dirs.T) < 0.30] = -1
        side = votes.argmax(1)
    m = side[A] == side[B]
    k, comp = connected_components(coo_matrix((np.ones(m.sum()), (A[m], B[m])), (n, n)), directed=False)
    proj = np.array([[2, 1], [2, 1], [0, 2], [0, 2], [0, 1], [0, 1]])[side]
    q = np.take_along_axis(P, proj[:, None, :].repeat(3, 1), 2)
    lo, hi, dn = np.full((k, 2), 9.0), np.full((k, 2), -9.0), np.zeros(k)
    for i in range(3):
        np.minimum.at(lo, comp, q[:, i])
        np.maximum.at(hi, comp, q[:, i])
    np.maximum.at(dn, comp, dens)
    pad = 3

    def pack(s):
        wh = np.ceil((hi - lo) * (dn * s)[:, None]).astype(int) + 2 * pad + 1
        o = np.argsort(-wh[:, 1], kind="stable")
        pos = np.zeros((k, 2))
        x = y = row = 0
        for i in o:
            if wh[i, 0] > size:
                return None
            if x + wh[i, 0] > size:
                x, y, row = 0, y + row, 0
            pos[i] = (x, y)
            x += wh[i, 0]
            row = max(row, wh[i, 1])
        return pos if y + row <= size else None
    a, b = 0.0, density
    best = pack(density)
    if best is None:
        for _ in range(18):
            m_ = (a + b) / 2
            r = pack(m_)
            if r is None:
                b = m_
            else:
                a, best = m_, r
        s = a
    else:
        s = density
    return (q - lo[comp][:, None]) * (dn[comp] * s)[:, None, None] + (best[comp] + pad)[:, None], s


def _paint(P, N, g, E, uv, paint, size):
    pos, nrm, ex = np.zeros((size, size, 3)), np.zeros((size, size, 3)), np.zeros((size, size, E.shape[2]), np.float32)
    who = np.full((size, size), -1)
    for t in range(len(P)):
        a, b, c = uv[t]
        d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(d) < 1e-9:
            continue
        lo = np.maximum(np.floor(uv[t].min(0) - 0.8).astype(int), 0)
        hi = np.minimum(np.ceil(uv[t].max(0) + 0.8).astype(int), size - 1)
        x, y = np.meshgrid(np.arange(lo[0], hi[0] + 1) + 0.5, np.arange(lo[1], hi[1] + 1) + 0.5)
        w1 = ((x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y - a[1])) / d
        w2 = ((b[0] - a[0]) * (y - a[1]) - (x - a[0]) * (b[1] - a[1])) / d
        w0 = 1 - w1 - w2
        e = 0.75 / max(math.sqrt(abs(d)), 0.75)     # half a texel over the edge
        m = (w0 > -e) & (w1 > -e) & (w2 > -e)
        if not m.any():
            continue
        yy, xx = np.nonzero(m)
        ww = np.stack([w0[m], w1[m], w2[m]], 1)
        yy += lo[1]
        xx += lo[0]
        pos[yy, xx] = ww @ P[t]
        nrm[yy, xx] = ww @ N[t]
        ex[yy, xx] = ww @ E[t]
        who[yy, xx] = t
    on = who >= 0
    n = nrm[on]
    col, rough = paint(pos[on], n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9), g[who[on]], ex[on])
    img = np.zeros((size, size, 4))
    img[on] = np.concatenate([np.clip(col, 0, 1), np.clip(rough, 0, 1)[:, None]], 1)
    i = ndimage.distance_transform_edt(~on, return_distances=False, return_indices=True)
    img = img[i[0], i[1]]
    out = io.BytesIO()
    Image.fromarray((img * 255 + 0.5).astype(np.uint8), "RGBA").save(out, "PNG", optimize=True)
    return out.getvalue()
