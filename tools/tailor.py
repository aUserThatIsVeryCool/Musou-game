"""What is cut to measure on a dressed figure (tools/people.py): collars that grow out of the neckline, tunic
skirts and coats in one piece, capes and aprons, boots and moulded gas masks.

`Tailor` is a mixin of gen_characters.Body. Unlike the gear there, everything here works in the figure's own
space (unscaled metres, adult proportions) on its real surfaces, and is added whole with smooth weights.
Coats, capes and aprons hang from chains of bones; tools/cloth_anim.py works out how those swing in every
animation."""
import math

import numpy as np

import glb
import human as H
from glb import v3


def curve(x, pts):
    """Smooth interpolation through (x, y) points, flat at the ends (monotone cubic)."""
    from scipy.interpolate import PchipInterpolator
    xs, ys = zip(*pts)
    return PchipInterpolator(xs, ys)(np.clip(x, xs[0], xs[-1]))


class Surface:
    """A triangle surface to lay things on: nearest point, normal and weights."""

    def __init__(self, P, T, W):
        from scipy.spatial import cKDTree
        N = H.tri_normals(P, T)
        b = np.array([(1, 0, 0), (0, 1, 0), (0, 0, 1), (.5, .5, 0), (0, .5, .5), (.5, 0, .5), (1 / 3, 1 / 3, 1 / 3),
                      (.67, .165, .165), (.165, .67, .165), (.165, .165, .67)])
        self.P = np.einsum("kb,tbc->tkc", b, P[T]).reshape(-1, 3)
        n = np.einsum("kb,tbc->tkc", b, N[T]).reshape(-1, 3)
        self.N = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        self.W = np.einsum("kb,tbc->tkc", b, W[T]).reshape(-1, W.shape[1])
        self.tree = cKDTree(self.P)

    def near(self, p, k=4):
        """(point, normal, weights) of the surface nearest to every p."""
        p = np.asarray(p, float).reshape(-1, 3)
        d, i = self.tree.query(p, k=k)
        w = 1.0 / np.maximum(d, 1e-5)
        w /= w.sum(1, keepdims=True)
        mix = lambda A: np.einsum("nk,nkc->nc", w, A[i])
        n = mix(self.N)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        q = mix(self.P)
        q = p + n * np.einsum("ij,ij->i", q - p, n)[:, None]
        return q, n, mix(self.W)

    def march(self, p, d, dist, steps=10):
        """Points at `steps` equal distances up to `dist` (per point) from p along the surface in direction d."""
        q, n, _ = self.near(p)
        d = np.asarray(d, float)
        dist = np.broadcast_to(np.asarray(dist, float), (len(q),))
        out, nrm = [q], [n]
        for _ in range(steps):
            t = d - n * np.einsum("ij,ij->i", d, n)[:, None]
            t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
            q, n, _ = self.near(q + t * (dist / steps)[:, None])
            out.append(q)
            nrm.append(n)
        return np.array(out), np.array(nrm)


class Tailor:
    """Mixin of gen_characters.Body, on top of people.People."""

    # -- surfaces ------------------------------------------------------------------------------------------
    @property
    def coat_surface(self):
        """The finished clothes (without their folds) as something to lay things on."""
        if getattr(self, "_cs", None) is None:
            s = self.surface
            aa = np.abs(s.f["arm"])
            self._cs = Surface(s.P, s.T[(aa[s.T] < 0.75).all(1)], self.sk_weights(s.W))
        return self._cs

    def grid(self, R, color, inner=None, thick=0.004, closed=False, W=None, mat="cloth", cls=None, out=None,
             edge=None, colors=None, ends=(True, True, True, True), up=None, rim=None, cover=None, turn=False):
        """A piece of cloth from a grid of points R (rows, columns, 3) in the figure's space: smooth, `thick`
        thick with closed edges. closed: the columns run all round. W: weights (rows, columns, bones), else
        those of the clothes underneath. out: a point on its inner side (which way is outside), or up: the
        direction its outside faces, for every row. inner: colour
        of the lining, edge: colour of the rim. colors(i, j): colour of single cells. ends: rims at the
        first row, last row, first column, last column. thick: one number, or one for every row. rim: how much of
        the edge light a wide loose piece takes on its outside (0..1; its inside gets none), else as much as the
        body: on a flat panel seen from the side it would not stay at the edge. cover (rows, columns): by how much
        more than usual the clothes under it are pressed in, for pieces that move against them. turn: it shows its
        face to the side where `out` is (a lining)."""
        R = np.asarray(R, float)
        nr, nc = R.shape[:2]
        nxt = (lambda j: (j + 1) % nc) if closed else (lambda j: min(j + 1, nc - 1))
        prv = (lambda j: (j - 1) % nc) if closed else (lambda j: max(j - 1, 0))
        jn, jp = [nxt(j) for j in range(nc)], [prv(j) for j in range(nc)]
        i1, i0 = np.minimum(np.arange(nr) + 1, nr - 1), np.maximum(np.arange(nr) - 1, 0)
        N = np.cross(R[i1] - R[i0], R[:, jn] - R[:, jp])
        ln = np.linalg.norm(N, axis=2, keepdims=True)
        N = N / np.maximum(ln, 1e-12)
        for i, k in ((0, 1), (nr - 1, nr - 2)):      # an end drawn together to a point looks where its rim looks
            if float(ln[i].max()) < 1e-9:
                q = N[k].mean(0)
                N[i] = q / max(np.linalg.norm(q), 1e-9)
        c = np.asarray(out, float) if out is not None else R.reshape(-1, 3).mean(0)
        flip = (float(np.einsum("ijk,ijk->ij", N, R - c if up is None else np.asarray(up)[:, None]).sum()) < 0) != turn
        if flip:
            N = -N
        if W is None:
            W = self.coat_surface.near(R.reshape(-1, 3))[2].reshape(nr, nc, -1)
        W = np.asarray(W, float)
        I = R - N * (thick if np.ndim(thick) == 0 else np.asarray(thick, float)[:, None, None])
        thick = float(np.max(thick))
        cols = nc if closed else nc - 1
        s = self.s
        groups = {}

        def quad(a, b, c_, d, na, nb, nc_, nd, wa, wb, wc, wd, col, lit=1.0, deep=(0.0, 0.0, 0.0, 0.0)):
            g = groups.setdefault(col, ([], [], [], [], []))
            g[3].extend([lit] * 6)
            g[4].extend(deep[q] for q in (0, 1, 2, 0, 2, 3))
            for tri in (((a, na, wa), (b, nb, wb), (c_, nc_, wc)), ((a, na, wa), (c_, nc_, wc), (d, nd, wd))):
                for p, n, w in tri:
                    g[0].append(p)
                    g[1].append(n)
                    g[2].append(w)

        def cell(i, j, P, NN, col, rev, lit=1.0):
            k = nxt(j)
            ids = [(i, j), (i, k), (i + 1, k), (i + 1, j)]
            if rev:
                ids = ids[::-1]
            quad(*[P[q] for q in ids], *[NN[q] for q in ids], *[W[q] for q in ids], col, lit,
                 (0.0,) * 4 if cover is None else [float(cover[q]) for q in ids])
        for i in range(nr - 1):
            for j in range(cols):
                col = colors(i, j) if colors else color
                cell(i, j, R, N, col, not flip, 1.0 if rim is None else rim)
                if inner is not False:
                    cell(i, j, I, -N, inner or color, flip, 1.0 if rim is None else 0.0)
        hem = edge or color

        def strip(ids, dirs):
            for (a, b), d in zip(zip(ids, ids[1:]), dirs):
                A, B, C, D = R[a], R[b], I[b], I[a]
                n = np.cross(B - A, C - A)
                q = [A, B, C, D]
                w = [W[a], W[b], W[b], W[a]]
                if float(np.dot(n, d)) < 0:
                    q, w = q[::-1], w[::-1]
                nn = d / max(np.linalg.norm(d), 1e-9)
                quad(*q, nn, nn, nn, nn, *w, hem)
        if thick > 0:
            ring = list(range(nc)) + ([0] if closed else [])
            if ends[0]:
                strip([(0, j) for j in ring], [R[0, j] - R[1, j] for j in ring[:-1]])
            if ends[1]:
                strip([(nr - 1, j) for j in ring], [R[-1, j] - R[-2, j] for j in ring[:-1]])
            if not closed:
                if ends[2]:
                    strip([(i, 0) for i in range(nr)], [R[i, 0] - R[i, 1] for i in range(nr - 1)])
                if ends[3]:
                    strip([(i, nc - 1) for i in range(nr)], [R[i, -1] - R[i, -2] for i in range(nr - 1)])
        for col, (p, n, w, lit, deep) in groups.items():
            self.g.add_mesh(mat, np.array(p) * s, np.array(n), glb.pal_uv(col), np.array(w), cls)
            self.g.chunks[mat][-1]["gear"] = True
            if cover is not None:
                self.g.chunks[mat][-1]["cover"] = np.array(deep) * s
            if rim is not None:
                self.g.chunks[mat][-1]["rim"] = np.array(lit, np.float32)

    # -- the belt, and what lies under it --------------------------------------------------------------------
    def belt(self, y0, y1, inflate, color, joint="spine", **kw):
        """A belt over everything: skirts, coats, aprons and straps made after it are drawn in under it."""
        kw.setdefault("segs", 44 if self.hi else 30)
        self.band(y0, y1, inflate, color, joint, **kw)
        self._belt = (float(self.fy(y0)), float(self.fy(y1)), inflate)
        self.g.belt = (self._belt[0] * self.s, self._belt[1] * self.s)     # for people.follow_host

    def _waist(self):
        """Height where a skirt begins: just inside the upper edge of the belt."""
        b = getattr(self, "_belt", None)
        return float(self.fy(1.045)) if b is None else b[1] - 0.008

    def under_belt(self, P, room=0.0065, up=0.35, least=-0.002):
        """Points pulled in so that they pass under the belt: at its height they stay `room` inside its outer
        face, above it they may stand off by `up` per metre more. least: how far into the jacket at most."""
        b = getattr(self, "_belt", None)
        P = np.array(P, float)
        if b is None:
            return P
        lo, hi, inflate = b
        q = P.reshape(-1, 3)
        r0, zc = self._girth(q[:, 1], q[:, 0], q[:, 2])
        lim = r0 + max(inflate - room, least) + np.maximum(q[:, 1] - hi - 0.003, 0) * up
        d = np.stack([q[:, 0], q[:, 2] - zc], 1)
        r = np.maximum(np.linalg.norm(d, axis=1), 1e-6)
        k = np.where(q[:, 1] > lo - 0.004, np.minimum(1.0, lim / r), 1.0)
        q[:, 0], q[:, 2] = d[:, 0] * k, zc + d[:, 1] * k
        return q.reshape(P.shape)

    def _girth(self, y, x, z):
        """(radius of the trunk's clothes in the direction of (x, z), depth of their middle) at heights y."""
        m = self.ts.m
        u = np.clip((y - m.ys[0]) / m.dy, 0, len(m.ys) - 1.000001)
        i = u.astype(int)
        f = u - i
        zc = m.zc[i] * (1 - f) + m.zc[i + 1] * f
        v = (np.arctan2(z - zc, x) / (2 * math.pi)) % 1.0 * m.nang
        j = np.floor(v).astype(int)
        g = v - j
        j0, j1 = j % m.nang, (j + 1) % m.nang
        R = m.R
        return (R[i, j0] * (1 - g) + R[i, j1] * g) * (1 - f) + (R[i + 1, j0] * (1 - g) + R[i + 1, j1] * g) * f, zc

    def _belted(self, R, W, y0):
        """Weights of a skirt or coat R: at the waist it moves with the belt and the jacket above, a hand's
        breadth further down as W says."""
        b = getattr(self, "_belt", None)
        lo = y0 - 0.012 if b is None else b[0]
        own = self._upright(self.coat_surface.near(R.reshape(-1, 3))[2]).reshape(W.shape)
        m = H.smooth(R[..., 1], lo - 0.055, lo + 0.002)[..., None]
        return W * (1 - m) + own * m

    def _upright(self, W):
        """Weights without the thighs, their share goes to the hips: a belt does not lean with a raised knee."""
        n = self.sk
        th = [n.idx("thigh_L"), n.idx("thigh_R")]
        W = np.array(W, float)
        W[..., n.idx("hips")] += W[..., th].sum(-1)
        W[..., th] = 0.0
        return W

    # -- sewn on ---------------------------------------------------------------------------------------------
    def overlay(self, s, color, lift=0.004, rim=True):
        """A piece of the clothes once more, `lift` further out, its edges closed down to the cloth: an armband or a
        stripe that folds and moves exactly like the sleeve or the trouser leg it is sewn to."""
        if not len(s.T):
            return
        s = s.compact()
        top = s.P + s.N * lift
        self.put(H.Surf(top, s.T, s.W, s.N, s.f), color)
        chunks = self.g.chunks["cloth"]
        chunks[-1]["lift"] = (s.N * lift * self.s)[s.T.reshape(-1)]   # people.settle keeps the cloth below under it
        if not rim:
            return
        e = np.concatenate([s.T[:, [0, 1]], s.T[:, [1, 2]], s.T[:, [2, 0]]])
        _, inv, c = np.unique(np.sort(e, 1), axis=0, return_inverse=True, return_counts=True)
        e = e[c[np.asarray(inv).reshape(-1)] == 1]
        ids, ii = np.unique(e, return_inverse=True)
        a, b = np.asarray(ii).reshape(-1, 2).T
        n = len(ids)
        d = np.cross(s.P[e[:, 1]] - s.P[e[:, 0]], s.N[e[:, 0]] + s.N[e[:, 1]])  # out of the piece, along the cloth
        D = np.stack([np.bincount(a, d[:, k], n) + np.bincount(b, d[:, k], n) for k in range(3)], 1)
        D /= np.maximum(np.linalg.norm(D, axis=1, keepdims=True), 1e-9)
        N = s.N[ids]
        two = lambda A: np.concatenate([A[ids], A[ids]])
        T = np.concatenate([np.stack([b, a, a + n], 1), np.stack([b, a + n, b + n], 1)])
        self.put(H.Surf(np.concatenate([top[ids], s.P[ids] - N * 0.002]), T, two(s.W), np.concatenate([D * 0.75 + N * 0.66, D]),
                        {k: two(v) for k, v in s.f.items()}), color)
        chunks[-1]["lift"] = (np.concatenate([N * lift, N * -0.002]) * self.s)[T.reshape(-1)]

    def arm_band(self, s, color, stripe=None, t0=0.38, t1=0.63, lift=0.004):
        """An armband round the upper arm between t0 and t1 of the way to the elbow, with a lighter stripe. It is a part of
        the sleeve, so it folds and moves exactly like it."""
        A = self._limb_part("arm", s, "upperarm", "forearm")
        w = (t1 - t0) * 0.36
        m0, m1 = t0 + w, t1 - w
        for t in (t0, t1) + ((m0, m1) if stripe else ()):
            A = A.cut("u", t)
        A = A.take(A.where("u", t0, t1))
        if not stripe:
            return self.overlay(A, color, lift)
        self.overlay(A.take(A.where("u", m0, m1)), stripe, lift, rim=False)
        for lo, hi in ((t0, m0), (m1, t1)):
            self.overlay(A.take(A.where("u", lo, hi)), color, lift)

    def front_strip(self, color, x0, x1, y0, y1, lift=0.0024):
        """A strip or panel down the front of the jacket from x0 to x1 (placket, zip, piping, waistcoat), a part of the cloth
        itself: it follows the chest and its folds. Heights as the mannequin's. x0, x1: numbers or [(height, x)]."""
        c = self.surface
        T = c.T
        A = c.take((np.abs(c.f["arm"][T]) < 0.4).all(1) & (c.N[T][:, :, 2].mean(1) > -0.5) & (c.P[T][:, :, 2].mean(1) > 0.0)).compact()
        for f, x in (("e0", x0), ("e1", x1)):
            A.f[f] = A.P[:, 0] - (x if np.isscalar(x) else np.interp(A.P[:, 1], [float(self.fy(q[0])) for q in x], [q[1] for q in x]))
        for f, lo, hi in (("e0", 0.0, 9.0), ("e1", -9.0, 0.0), ("y", float(self.fy(y0)), float(self.fy(y1)))):
            A = A.cut(f, lo).cut(f, hi)
            A = A.take(A.where(f, lo, hi))
        if "nl" in A.f:                       # not beyond the neckline
            A = A.cut("nl")
            A = A.take(~A.where("nl", 0.0))
        self.overlay(A, color, lift)

    def half_belt(self, y0, y1, color, reach=96.0, button=None, inflate=0.0065, thick=0.004):
        """A cloth belt sewn across the back of a jacket, over the seam of its skirt; its ends are buttoned down at the
        sides. reach: how far it goes round (degrees from the middle of the back)."""
        m = self._skirt_shape()
        ny, na = 5, 31 if self.hi else 21
        ys = np.linspace(float(self.fy(y0)), float(self.fy(y1)), ny)
        a = np.radians(np.linspace(180.0 - reach, 180.0 + reach, na))
        R = np.zeros((ny, na, 3))
        outl = [m.outline(float(y)) for y in ys]
        rad = [np.interp(np.where(a > math.pi, a - 2 * math.pi, a), q[0], q[1]) for q in outl]
        for i, y in enumerate(ys):
            r = np.maximum(rad[i], np.mean(rad, 0) - 0.002) + inflate
            R[i] = np.stack([r * np.sin(a), np.full(na, y), outl[i][2] + r * np.cos(a)], 1)
        self.grid(R, color, thick=thick, out=(0, (ys[0] + ys[-1]) / 2, 0))
        self.g.chunks["cloth"][-1]["gear"] = True
        if button:
            for j, k in ((1, 0), (na - 2, na - 1)):
                n = v3(R[2, j][0], 0.0, R[2, j][2] - outl[2][2])
                p = R[2, j] + n / np.linalg.norm(n) * 0.002
                p[1] = float(self._my(p[1]))
                self.ball(p, (0.009, 0.009, 0.009), button, "spine", rings=3, segs=7)

    def _my(self, y):
        import people
        return people.mannequin_y(y)

    def _limb_part(self, field, s, start, end):
        """The sleeve or trouser leg of side s with a field u: the way along the bone from its joint to the next, so that a
        cut at one u goes straight across the limb."""
        c = self.surface
        a, b = self.fig.J[f"{start}_{s}"], self.fig.J[f"{end}_{s}"]
        A = c.take((c.f[field][c.T] * (1.0 if s == "L" else -1.0) > 0.4).all(1)).compact()
        A.f["u"] = (A.P - a) @ (b - a) / float((b - a) @ (b - a))
        return A

    def knee_strap(self, s, color, t0=0.10, t1=0.15, lift=0.004):
        """A strap round the trouser leg just below the knee, between t0 and t1 of the way to the ankle."""
        A = self._limb_part("leg", s, "shin", "foot").cut("u", t0).cut("u", t1)
        self.overlay(A.take(A.where("u", t0, t1)), color, lift)

    def side_stripe(self, color, width=0.022, y0=None, y1=None, lift=0.0015):
        """A stripe down the outside of both trouser legs from height y1 to y0."""
        c = self.surface
        for S, sx in (("L", 1.0), ("R", -1.0)):
            J = [self.fig.J[f"{q}_{S}"] for q in ("foot", "shin", "thigh")]
            ax = lambda y, k: np.interp(y, [j[1] for j in J], [j[k] for j in J])
            A = c.take((c.f["leg"][c.T] * sx > 0.15).all(1)).compact()
            A.f["side"] = A.P[:, 2] - ax(A.P[:, 1], 2)
            A = A.take((A.P[A.T][:, :, 0].mean(1) - ax(A.P[A.T][:, :, 1].mean(1), 0)) * sx > 0.01)
            for v in (-width / 2, width / 2):
                A = A.cut("side", v)
            A = A.take(A.where("side", -width / 2, width / 2))
            for v, up in ((y0, True), (y1, False)):
                if v is not None:
                    A = A.cut("y", v)
                    A = A.take(A.where("y", v) if up else A.where("y", -np.inf, v))
            self.overlay(A, color, lift, rim=False)

    def knee_patch(self, s, color, w=0.094, h=0.120, drop=0.010, lift=0.0018):
        """A patch sewn on the knee of the trousers: it bends and folds with them."""
        c, sx = self.surface, 1.0 if s == "L" else -1.0
        J = [self.fig.J[f"{q}_{s}"] for q in ("foot", "shin", "thigh")]
        ax = lambda y, k: np.interp(y, [j[1] for j in J], [j[k] for j in J])
        A = c.take((c.f["leg"][c.T] * sx > 0.15).all(1)).compact()
        A = A.take(A.P[A.T][:, :, 2].mean(1) > ax(A.P[A.T][:, :, 1].mean(1), 2) + 0.004)
        A.f["px"] = A.P[:, 0] - ax(A.P[:, 1], 0)
        y = float(J[1][1]) - drop
        for f, lo, hi in (("px", -w / 2, w / 2), ("y", y - h / 2, y + h / 2)):
            A = A.cut(f, lo).cut(f, hi)
            A = A.take(A.where(f, lo, hi))
        self.overlay(A, color, lift)

    # -- armour ----------------------------------------------------------------------------------------------
    @property
    def dressed(self):
        """All the clothes, sleeves and trouser legs too, as something to lay things on."""
        if getattr(self, "_ds", None) is None:
            self._ds = Surface(self.surface.P, self.surface.T, self.sk_weights(self.surface.W))
        return self._ds

    def shoulder_cup(self, s, color, lame=None, edge=None, gap=0.007, rise=0.011, reach=(63.0, 66.0, 42.0), mat="metal", lame_t=(0.10, 0.47),
                     thick=0.005, wrap=92.0):
        """A shoulder plate moulded over the sleeve: a dome with a turned-out rim, and under it a second plate
        (lame) round the outside of the upper arm. reach: how far the dome comes down the arm, to the front and
        back, and up to the neck (degrees); wrap: how far the lame goes round the arm. Returns the dome's grid."""
        from scipy.ndimage import gaussian_filter
        from scipy.spatial import cKDTree
        sx = 1.0 if s == "L" else -1.0
        n0 = {m: len(c) for m, c in self.g.chunks.items()}
        C = np.asarray(self.fig.J[f"upperarm_{s}"], float) + (-sx * 0.012, -0.030, 0.0)
        u0 = v3(sx * 0.80, 0.60, 0.0)
        down = v3(sx * 0.60, -0.80, 0.0)
        q = self.dressed.P - C
        r = np.linalg.norm(q, axis=1)
        k = (r < 0.22) & (r > 0.02)
        q, r = q[k], r[k]
        tree = cKDTree(q / r[:, None])
        nr, nc = (9, 32) if self.hi else (7, 26)
        p = np.linspace(0, 1, nr) ** 0.85
        b = 2 * math.pi * np.arange(nc) / nc
        far = lambda cb: np.radians(reach[1] + (reach[0] - reach[1]) * np.clip(cb, 0, 1) + (reach[2] - reach[1]) * np.clip(-cb, 0, 1))
        cb = np.cos(b)
        amax = far(cb)
        a = p[:, None] * amax[None]
        d = np.cos(a)[..., None] * u0 + np.sin(a)[..., None] * (cb[:, None] * down + np.sin(b)[:, None] * v3(0, 0, 1))[None]
        # how far the clothes reach out in these directions: their outer limit, drawn smooth
        raw = np.array([r[i].max() if len(i) else np.nan for i in tree.query_ball_point(d.reshape(-1, 3), 0.085)]).reshape(nr, nc)
        raw = np.where(np.isfinite(raw), raw, np.nanmedian(raw))
        g = raw
        for _ in range(3):
            g = np.maximum(gaussian_filter(g, (1.0, 1.6), mode=("nearest", "wrap")), raw - 0.001)
        g[0] = g[0].mean()
        pp = p[:, None]
        rad = g + gap + rise * np.sqrt(np.maximum(1 - pp ** 2.4, 0)) + 0.006 * np.exp(-(1 - pp) / 0.10)
        R = C + d * rad[..., None]
        self.grid(R, color, thick=thick, closed=True, mat=mat, edge=edge or color, out=C, ends=(False, True, True, True), inner=False,
                  W=self.dressed.near(R.reshape(-1, 3))[2].reshape(nr, nc, -1))
        if lame:
            L = self.limb_shape[f"upperarm_{s}"]
            nt, na = (7, 21) if self.hi else (5, 15)
            t = np.linspace(lame_t[0], lame_t[1], nt)
            u = np.linspace(-1, 1, na)
            Q = np.zeros((nt, na, 3))
            for i, tt in enumerate(t):
                f = i / (nt - 1)
                for j, w in enumerate(u):
                    aa = math.radians(wrap * w)
                    ang = aa if sx > 0 else math.pi - aa
                    rr = max(L.m.radius(ang + e, tt + h) for e in (-0.2, 0.0, 0.2) for h in (0.0, 0.05))
                    lift = gap - 0.002 + 0.007 * f ** 1.5 + 0.003 * math.exp(-(1 - f) / 0.12)
                    tj = tt - f * (lame_t[1] - lame_t[0]) * 0.38 * abs(w) ** 3      # rounded corners
                    Q[i, j] = L.point(tj, ang, lift + rr - L.m.radius(ang, tj))
            # it slides under the dome and stays under it
            q = Q - C
            l = np.linalg.norm(q, axis=2)
            e = q / l[..., None]
            az = np.arctan2(e[..., 2], e @ down)
            f = np.arccos(np.clip(e @ u0, -1, 1)) / far(np.cos(az))
            v = az / (2 * math.pi) * nc
            j0 = np.floor(v).astype(int) % nc
            col = lambda j: np.stack([np.interp(f[i, k], p, rad[:, j[i, k]]) for i in range(nt) for k in range(na)]).reshape(nt, na)
            w = v - np.floor(v)
            roof = col(j0) * (1 - w) + col((j0 + 1) % nc) * w - thick - 0.0015 + 0.10 * np.maximum(f - 1.04, 0)
            Q = C + e * np.minimum(l, roof)[..., None]
            # under the dome it moves with the dome, below it with the arm
            stiff = np.zeros((nt, na, len(self.sk.names)))
            stiff[..., self.sk.idx(f"upperarm_{s}")] = 1.0
            m = H.smooth(f, 0.95, 1.55)[..., None]
            W = self.dressed.near(Q.reshape(-1, 3))[2].reshape(nt, na, -1) * (1 - m) + stiff * m
            self.grid(Q, lame, thick=thick * 0.8, mat=mat, edge=edge or lame, out=np.asarray(L.a) + L.d * (0.3 * L.L), inner=False, W=W)
        for m, c in self.g.chunks.items():
            for x in c[n0.get(m, 0):]:
                x["owner"] = f"upperarm_{s}"  # it goes with the arm (gen_gore)
        return R

    def worn(self, cloth=False):
        """The triangles (n, 3, 3) of everything put on the trunk so far, in the figure's space; cloth: the clothes too."""
        trunk = [self.sk.idx(b) for b in ("hips", "spine", "chest")]
        t = [np.zeros((0, 3, 3))]
        for m in self.g.mats.values():
            if len(m["pos"]):
                t.append(np.array(m["pos"], float).reshape(-1, 3, 3)[np.isin(np.array(m["jnt"])[::3], trunk)])
        for c in [c for cs in self.g.chunks.values() for c in cs]:
            if cloth or c.get("gear"):
                t.append(c["pos"].astype(float).reshape(-1, 3, 3)[np.isin(c["jnt"][::3], trunk)])
        return np.concatenate(t) / self.s

    # -- cords -----------------------------------------------------------------------------------------------
    def drape(self, pts, gap=0.004, n=15):
        """A line through the points (x, y), as the mannequin's heights are given, laid over the front of everything
        worn so far, `gap` in front of it: for cords and chains. They span the hollows."""
        from scipy.interpolate import CubicSpline
        pts = np.asarray(pts, float)
        u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
        c = CubicSpline(u, pts, bc_type="natural")(np.linspace(0, u[-1], n))
        t = self.worn(cloth=True)
        t = t[(t[..., 2].max(1) > 0) & (np.abs(t[..., 0]).min(1) < 0.24) & (t[..., 1].min(1) > 1.0) & (t[..., 1].max(1) < 1.58)]
        A, B, Cc = t[:, 0], t[:, 1], t[:, 2]
        den = (B[:, 1] - Cc[:, 1]) * (A[:, 0] - Cc[:, 0]) + (Cc[:, 0] - B[:, 0]) * (A[:, 1] - Cc[:, 1])
        ok = np.abs(den) > 1e-10
        A, B, Cc, den = A[ok], B[ok], Cc[ok], den[ok]
        z = np.zeros(n)
        for i, (x, y) in enumerate(c):
            best = -9.0
            for dx, dy in ((0, 0), (0.004, 0), (-0.004, 0), (0, 0.004), (0, -0.004)):
                px, py = x + dx, float(self.fy(y)) + dy
                l0 = ((B[:, 1] - Cc[:, 1]) * (px - Cc[:, 0]) + (Cc[:, 0] - B[:, 0]) * (py - Cc[:, 1])) / den
                l1 = ((Cc[:, 1] - A[:, 1]) * (px - Cc[:, 0]) + (A[:, 0] - Cc[:, 0]) * (py - Cc[:, 1])) / den
                m = (l0 >= 0) & (l1 >= 0) & (l0 + l1 <= 1)
                if m.any():
                    best = max(best, float((l0 * A[:, 2] + l1 * B[:, 2] + (1 - l0 - l1) * Cc[:, 2])[m].max()))
            z[i] = best if best > -9.0 else (z[i - 1] if i else 0.0)
        low = z.copy()
        for _ in range(12):
            z[1:-1] = np.maximum(0.5 * z[1:-1] + 0.25 * (z[:-2] + z[2:]), low[1:-1])
        return [v3(x, y, q + gap) for (x, y), q in zip(c, z)]

    # -- the neck --------------------------------------------------------------------------------------------
    def _neckline(self, cut):
        """Remembers where the clothes end round the neck (a Surf cut at its field nl = 0)."""
        T, P = cut.T, cut.P
        e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1)
        ue, c = np.unique(e, axis=0, return_counts=True)
        ue = ue[(c == 1)]
        on = ue[(np.abs(cut.f["nl"][ue]) < 1e-6).all(1)]
        q = P[np.unique(on)] if len(on) else P[np.argsort(-P[:, 1])[:20]]
        z0 = float((q[:, 2].max() + q[:, 2].min()) / 2)
        a = np.arctan2(q[:, 0], q[:, 2] - z0)
        o = np.argsort(a)
        a, q = a[o], q[o]
        a = np.concatenate([a - 2 * math.pi, a, a + 2 * math.pi])
        q = np.concatenate([q, q, q])
        self.neck_z = z0
        self.neck_loop = lambda t: np.stack([np.interp(t, a, q[:, k]) for k in range(3)], -1)

    def _neck_shape(self):
        if getattr(self, "_ns", None) is None:
            fig = self.fig
            T = fig.tris("head", 1)
            T = T[~fig.d["ear"][T].any(1) & ~fig.d["inner"][T].any(1)]
            self._ns = H.Measured(fig.P, T, 1.47, 1.615, dy=0.004, nang=72, blur=1)
        return self._ns

    def neck_ring(self, a, y, gap, tight=False):
        """Points round the neck at angles a (0 = front, + = left) and heights y, `gap` off the skin (tight: as narrow
        as the neck is further up, over sloping shoulders)."""
        m = self._neck_shape()
        out = []
        for t, h in zip(np.atleast_1d(a), np.broadcast_to(y, np.shape(np.atleast_1d(a)))):
            hh = min(max(float(h), m.ys[0]), m.ys[-1])
            zc = m.at(hh)[4]
            r = m.radius(math.pi / 2 - t, hh) + gap
            if tight:
                r = min([r] + [m.radius(math.pi / 2 - t, q) + gap for q in np.arange(hh, m.ys[-1], 0.01)])
            out.append((r * math.sin(t), h, zc + r * math.cos(t)))
        return np.array(out)

    def collar(self, color, h=0.042, gap=0.007, fall=None, front=0.0, thick=0.0035, lining=None, piping=None,
               slope=0.012, point=None, spread=0.35, n=44, lean=0.0, under=False):
        """A collar that grows out of the neckline of the clothes: a stand of height h closing round the neck
        (front: half the opening in front, radians). fall: turned down over the stand, so many metres long
        at the back; point: length of its points in front; spread: how far they point outwards. under: another
        collar goes over it, so its foot stays inside that one."""
        a = np.linspace(front, 2 * math.pi - front, n) if front > 0 else np.linspace(0, 2 * math.pi, n + 1)
        closed = front <= 0
        aa = a[:-1] if closed else a
        th = np.where(aa > math.pi, aa - 2 * math.pi, aa)
        base = self.neck_loop(th)
        top_y = base[:, 1].max() * 0.35 + base[:, 1] * 0.65 + h - slope * np.cos(th)
        top = self.neck_ring(th, top_y, gap)
        _, bn, _ = self.coat_surface.near(base)
        rows = [base - bn * 0.003 + v3(0, 0.004, 0), base - bn * 0.002 + v3(0, 0.008, 0)] if under else [base + bn * 0.001 - v3(0, 0.007, 0), base + bn * 0.004]
        for t in (0.3, 0.62, 0.88, 1.0):
            k = t * t * (3 - 2 * t)
            p = base * (1 - t) + top * t
            hor = base * (1 - k ** 0.7) + top * k ** 0.7
            p[:, 0], p[:, 2] = hor[:, 0], hor[:, 2]
            rows.append(p + bn * (0.004 - 0.006 * under) * (1 - t) + v3(0, 0.008 * under * (1 - t), 0))
        ctr = v3(0, float(base[:, 1].mean()), self.neck_z)
        W = np.zeros((1, len(self.sk.names)))
        W[0, self.sk.idx("chest")] = 0.72
        W[0, self.sk.idx("neck")] = 0.28
        cw = self.coat_surface.near(base)[2]
        wt = [cw * (1 - t) + W * t for t in (0.0, 0.2, 0.5, 0.8, 1.0, 1.0)]
        n0 = len(self.g.chunks["cloth"])
        self.grid(np.array(rows), color, inner=lining, thick=thick, closed=closed, W=np.array(wt), out=ctr)
        self._collar_top = (th, rows[-1])
        if piping:
            r = rows[-1]
            q = r - ctr
            q[:, 1] = 0
            q /= np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9)
            pr = np.array([r + q * 0.0025 + v3(0, -0.004, 0), r + q * 0.0035 + v3(0, 0.0005, 0), r + v3(0, 0.0025, 0),
                           r - q * 0.004 + v3(0, 0.0005, 0)])
            self.grid(pr, piping, thick=0.0, closed=closed, W=np.repeat(W[None], 4, 0).repeat(len(th), 1), out=ctr, inner=False)
        if fall:
            front_k = np.exp(-((np.pi - np.abs(np.abs(th) - np.pi)) - front) / 0.38) if front > 0 else np.exp(-np.abs(th) / 0.38)
            L = fall + ((point or fall * 1.45) - fall) * front_k
            radial = np.stack([np.sin(th), np.full(len(th), -0.35), np.cos(th)], 1)
            side = np.stack([np.sign(np.sin(th) + 1e-9), np.zeros(len(th)), np.zeros(len(th))], 1)
            d = radial + side * (spread * front_k)[:, None]
            m, mn = self.coat_surface.march(base, d, L, steps=6)
            t0 = rows[-1]
            o = t0 - ctr
            o[:, 1] = 0
            o /= np.maximum(np.linalg.norm(o, axis=1, keepdims=True), 1e-9)
            E, En = m[-1] + mn[-1] * 0.0065, mn[-1]
            mid, midn = m[3], mn[3]
            fr = [t0 + v3(0, 0.001, 0), t0 + o * 0.006 + v3(0, 0.0015, 0), t0 + o * 0.0105 - v3(0, 0.006, 0)]
            for t in (0.45, 0.75, 1.0):
                p = (t0 + o * 0.0105 - v3(0, 0.006, 0)) * (1 - t) + E * t
                p = p + (o * 0.6 + v3(0, 0.6, 0)) * (0.010 * math.sin(math.pi * t) * (L / fall)[:, None] ** 0.5)
                # never into the cloth
                q, qn, _ = self.coat_surface.near(p)
                dd = np.einsum("ij,ij->i", p - q, qn)
                p = p + qn * np.maximum(0.0065 - dd, 0)[:, None]
                fr.append(p)
            fw = [W.repeat(len(th), 0)] * 2 + [W * 0.8 + cw * 0.2] + [W * (1 - t) * 0.8 + cw * (1 - (1 - t) * 0.8) for t in (0.45, 0.75, 1.0)]
            self.grid(np.array(fr), color, inner=lining, thick=thick, closed=closed, W=np.array(fw), out=ctr)
            self.collar_edge = (th, E, En)
        for c in self.g.chunks["cloth"][n0:]:
            c["owner"] = "chest"        # it stays with the body, whatever happens to the head (gen_gore)

    def scarf(self, color, top=1.560, dark=None, thick=0.034, spread=0.052, dip=0.020, gap=0.004, folds=3, seed=1, rows=15, cols=56,
              amount=0.0045, turns=1.0, lean=0.0):
        """A scarf wound round the neck: it rests on the shoulders, bulges out and closes in under the chin. top:
        its height at the back; dip: how much lower it sits in front; thick: how far it stands off the neck;
        spread: how far it lies over the shoulders; folds, amount: ridges winding round it."""
        from scipy.ndimage import gaussian_filter1d, maximum_filter1d
        g = np.random.default_rng(seed)
        hi = self.hi
        rows, cols = (rows, cols) if hi else (max(8, rows * 2 // 3), cols * 5 // 9)
        th = np.linspace(0, 2 * math.pi, cols + 1)[:-1]
        t = np.where(th > math.pi, th - 2 * math.pi, th)
        fr = (1 + np.cos(t)) / 2
        ty = top - dip * fr ** 1.5 + 0.003 * np.sin(2 * t + seed)
        lp = self.neck_loop(t)
        up = gaussian_filter1d(maximum_filter1d(np.maximum(lp[:, 1] + 0.010 - ty, 0), 5, mode="wrap"), 2.0, mode="wrap")  # above the neckline
        ty = ty + up
        pinch = H.smooth(up, 0.0, 0.022)        # high on the shoulders: narrower there, and a little further off them
        inner = self.neck_ring(t, ty, gap, tight=True)
        ctr = np.array([0.0, 0.0, self.neck_z])
        rad = inner - ctr
        rad[:, 1] = 0
        ri = np.linalg.norm(rad, axis=1)
        u = rad / ri[:, None]
        # where it lies on the shoulders
        m, mn = self.coat_surface.march(lp, u + np.array([0, -0.25, 0]), spread * (0.62 + 0.38 * np.abs(np.sin(t))) * (1 - 0.75 * pinch), steps=6)
        end = m[-1] + mn[-1] * (0.005 + 0.003 * pinch)[:, None]
        ro = np.hypot(end[:, 0], end[:, 2] - self.neck_z)
        ue = np.stack([end[:, 0], np.zeros(cols), end[:, 2] - self.neck_z], 1) / ro[:, None]
        ys = end[:, 1]
        rb = np.maximum(ri + thick, ro * 0.97)
        ph = g.uniform(0, 6, 4)
        R = np.zeros((rows, cols, 3))
        for i in range(rows):
            v = i / (rows - 1)
            # outline of the roll: from the skin up and over, out, down to the shoulder
            out_ = math.sin(min(v / 0.62, 1.0) * math.pi / 2)
            k = float(H.smooth(v, 0.62, 1.0))
            r = (ri + (rb - ri) * out_) * (1 - k) + ro * k
            h0 = ty - ys
            y = ys + h0 * (0.86 + 0.14 * math.sin(v / 0.14 * math.pi / 2) if v < 0.14 else math.cos((v - 0.14) / 0.86 * math.pi / 2) ** 0.72)
            w = amount * math.sin(math.pi * min(1.0, v * 1.05)) ** 0.5
            f = np.sin(2 * math.pi * (folds * v + turns * th / (2 * math.pi)) + ph[0] + 0.7 * np.sin(2 * t + ph[1]))
            f = np.sign(f) * np.abs(f) ** 0.75 + 0.55 * np.sin(2 * math.pi * folds * 1.7 * v - 3 * t + ph[2]) + 0.4 * np.sin(5 * t + 9 * v + ph[3])
            r = r + w * f
            y = y + w * 0.5 * f * (1 - v)
            uu = u * (1 - k) + ue * k
            p = np.stack([r * uu[:, 0], y, self.neck_z + r * uu[:, 2]], 1)
            if v > 0.12:
                q, qn, _ = self.coat_surface.near(p)
                p = p + qn * np.maximum(0.0055 + 0.0035 * pinch - np.einsum("ij,ij->i", p - q, qn), 0)[:, None] * min(1.0, (v - 0.12) * 6)
            R[i] = p
        W = np.zeros((rows, cols, len(self.sk.names)))
        cw = self.coat_surface.near(R[-1])[2]
        n = np.zeros(len(self.sk.names))
        n[self.sk.idx("neck")], n[self.sk.idx("chest")] = 0.6, 0.4
        for i in range(rows):
            k = float(H.smooth(i / (rows - 1), 0.1, 0.85))
            W[i] = n[None] * (1 - k) + cw * k
        v = np.linspace(0, 1, rows)
        room = 0.002 + 0.004 * H.smooth(v, 0.1, 0.35) * (1 - H.smooth(v, 0.85, 1.0))     # it moves with the neck
        n0 = len(self.g.chunks["cloth"])
        self.grid(R, color, thick=0.0, closed=True, W=W, out=(0, float(ty.mean()) - 0.05, self.neck_z), inner=False,
                  colors=(lambda i, j: dark if dark and i in (0, 1) else color), cover=np.repeat(room[:, None], cols, 1))
        for c in self.g.chunks["cloth"][n0:]:
            c["low"] = True         # the clothes stay below it, also where a strap crosses it
        # its lining goes on down along the neck: seen when the neck turns away from the scarf
        L = np.stack([R[0]] + [self.neck_ring(t, R[0][:, 1] - d, gap, tight=True) for d in (0.020, 0.045)])
        W = np.zeros((3, 1, len(self.sk.names)))
        W[:, 0, self.sk.idx("neck")], W[:, 0, self.sk.idx("chest")] = (0.6, 0.4, 0.2), (0.4, 0.6, 0.8)
        self.grid(L, dark or color, thick=0.0, closed=True, W=np.repeat(W, cols, 1), out=ctr + v3(0, float(ty.mean()), 0), inner=False, turn=True)
        self.g.chunks["cloth"][-1]["gear"] = False    # (it lies under the clothes)
        for c in self.g.chunks["cloth"][n0:]:
            c["owner"] = "chest"    # it stays with the body, whatever happens to the head (gen_gore)
        self._scarf = (t, R)
        return R

    def cloth_strip(self, pts, widths, color, out, bones=None, folds=2, depth=0.006, thick=0.004, rows=16, cols=9, seed=1, inner=None,
                    fray=0.0, joint="chest"):
        """A long piece of cloth hanging along pts (figure space): the tail of a scarf, a sash end. out: which way
        its outside faces (one vector or one per point); bones: [(name, share of the length)] that take it over."""
        from scipy.interpolate import PchipInterpolator
        g = np.random.default_rng(seed)
        hi = self.hi
        rows, cols = (rows, cols) if hi else (max(6, rows * 2 // 3), max(5, cols * 2 // 3))
        pts = np.asarray(pts, float)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
        s /= s[-1]
        t = np.linspace(0, 1, rows)
        C = PchipInterpolator(s, pts)(t)
        wd = PchipInterpolator(np.linspace(0, 1, len(widths)), np.asarray(widths, float))(t)
        O = np.asarray(out, float)
        O = PchipInterpolator(s, O)(t) if O.ndim == 2 else np.repeat(O[None], rows, 0)
        d = np.gradient(C, axis=0)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        x = np.cross(d, O)
        x /= np.linalg.norm(x, axis=1, keepdims=True)
        n = np.cross(x, d)
        u = np.linspace(-1, 1, cols)
        ph = g.uniform(0, 6, 3)
        R = np.zeros((rows, cols, 3))
        for i in range(rows):
            k = depth * (0.35 + 0.65 * math.sin(math.pi * min(1.0, 0.15 + 0.7 * t[i])))
            f = np.sin(u * math.pi * folds + ph[0] + 1.3 * t[i]) + 0.45 * np.sin(u * math.pi * folds * 1.9 + ph[1] - 2 * t[i])
            sq = 1 - 0.05 * folds * depth / 0.006 * 0.5
            R[i] = C[i] + x[i] * (u * wd[i] / 2 * sq)[:, None] + n[i] * (k * f)[:, None]
            if fray and i == rows - 1:
                R[i] += d[i] * (g.uniform(-fray, fray, cols))[:, None]
        W = np.zeros((rows, cols, len(self.sk.names)))
        left = np.ones(rows)
        for name, at in (bones or [])[::-1]:
            k = H.smooth(t, at - 0.10, at + 0.12) if at > 0 else np.ones(rows)
            W[..., self.sk.idx(name)] = (left * k)[:, None]
            left = left * (1 - k)
        W[..., self.sk.idx(joint)] += left[:, None]
        self.grid(R, color, inner=inner, thick=thick, W=W, up=n, rim=0.45)
        return R

    # -- skirts of tunics and coats ---------------------------------------------------------------------------
    def hang(self, y0, y1, flare=0.03, folds=9, depth=0.010, seed=1, opening=0.05, overlap=0.0, rows=10, cols=56,
             vent=0.0, gap=0.006, back=0.0, front=0.0, side=0.0, wave=0.0, even=0.0):
        """Points of a skirt that hangs from the waist: rows from height y0 (at the clothes) down to y1, columns
        from the opening in front all the way round to the other edge. flare: how much wider it is at the hem;
        folds: how many vertical folds, depth: how deep at the hem; opening: gap between the front edges at the
        hem (m), overlap: how far the left edge lies over the right one at the waist (m). back/front/side:
        extra flare there. even: how far the outline is rounded off at the hem. Returns (points, angles)."""
        rng = np.random.default_rng(seed)
        m = self._skirt_shape()
        ph = np.cumsum(rng.uniform(0.75, 1.25, folds))
        ph = ph / ph[-1]
        R = np.zeros((rows, cols, 3))
        A = np.zeros((rows, cols))
        # down to the lower edge of the belt (without one: over the seam at the waist) it is held tight
        belt = getattr(self, "_belt", None)
        held = min(0.014 if belt is None else max(y0 - belt[0] + 0.003, 0.01), (y0 - y1) * 0.5)
        tight = 0.0025 if belt is None else 0.0035
        ys = np.concatenate([[y0], np.linspace(y0 - held, y1, rows - 1)])
        for i in range(rows):
            y = float(ys[i])
            s = max(0.0, (y0 - held - y) / (y0 - held - y1))
            q = m.outline(min(y0, max(y, m.low)))
            ref = m.outline(y0)
            # radius by angle: the body's own outline where there is one, never tighter than above
            ang = np.linspace(-math.pi, math.pi, 73)[:-1]
            r = np.interp(ang, q[0], q[1])
            r0 = np.interp(ang, ref[0], ref[1])
            r = np.maximum(r, r0 * (1.0 if s > 0 else 0))
            if i == 0:
                env = r
            env = np.maximum(env, r)
            zc = q[2] * (1 - s) + ref[2] * s if s < 0.3 else q[2]
            e = env + (tight if i or belt is not None else 0.0010) + (gap - tight) * float(H.smooth(s, 0.0, 0.12)) + flare * s ** 0.9
            e = e + (back * np.clip(-np.cos(ang), 0, 1) ** 1.5 + front * np.clip(np.cos(ang), 0, 1) ** 1.5
                     + side * np.abs(np.sin(ang)) ** 1.5) * s
            if even:
                mean = e.mean()
                e = e + (mean - e) * even * s
            circ = float(np.sum(np.hypot(np.diff(np.append(e, e[0])), 2 * math.pi / 72 * e)))
            rf = float(np.interp(0, ang, e))
            half = (opening * s - overlap * (1 - s) ** 0.7) / 2 / max(rf, 0.05)
            a = np.linspace(half, 2 * math.pi - half, cols)
            A[i] = a
            t = np.where(a > math.pi, a - 2 * math.pi, a)
            rr = np.interp(t, np.append(ang, math.pi), np.append(e, e[0]))
            u = (a - half) / (2 * math.pi - 2 * half)
            f = 0.0
            for k in range(folds):
                c = ph[k] - 0.5 / folds
                w = 0.42 / folds * rng_width(seed, k)
                f = f + np.exp(-((u - c) / w) ** 2) * (0.7 + 0.6 * ((k * 37 + seed) % 7) / 7.0)
            amp = depth * H.smooth(s, 0.05, 1.0) * (0.55 + 0.45 * s)
            rr = rr + amp * (f - 0.55) * (np.clip(np.minimum(u, 1 - u) / 0.03, 0.3, 1))
            if overlap > 0:  # the left edge lies over the right one
                rr = rr + 0.005 * H.smooth(-u, -0.07, -0.0) * (1 - s)
            R[i] = np.stack([rr * np.sin(t), np.full(cols, y) + wave * np.sin(3 * t + seed) * s, zc + rr * np.cos(t)], 1)
        R[:2] = self.under_belt(R[:2])
        return R, A

    def _skirt_shape(self):
        if getattr(self, "_sk_shape", None) is None:
            self._sk_shape = SkirtShape(self.surface)
        return self._sk_shape

    def thigh_weights(self, R, A, y0, y1, follow=0.62, tight=0.0):
        """Weights of a short skirt without bones of its own: the hips above, below it goes with the legs,
        each part of it with the leg it is in front of."""
        n = self.sk
        W = np.zeros(R.shape[:2] + (len(n.names),))
        t = np.where(A > math.pi, A - 2 * math.pi, A)
        s = np.clip((y0 - R[..., 1]) / (y0 - y1), 0, 1)
        left = 0.5 + 0.5 * np.sin(t) / np.maximum(np.abs(np.sin(t)) ** 0.35, 1e-3)
        low = np.maximum(float(self.fig.J["thigh_L"][1]) - R[..., 1], 0.0)     # the further below the hip, the more: a raised thigh takes it along
        k = np.minimum(follow + 2.8 * low, 0.96) * H.smooth(s, 0.0, 1.0)
        # never less than the trousers right under it: else a raised thigh comes through
        own = self.coat_surface.near(R.reshape(-1, 3))[2].reshape(W.shape)
        th = [n.idx("thigh_L"), n.idx("thigh_R")]
        W[..., th] = np.maximum(np.stack([k * left, k * (1 - left)], -1), own[..., th])
        W[..., th] /= np.maximum(W[..., th].sum(-1, keepdims=True), 1.0)
        W[..., n.idx("hips")] = 1 - W[..., th].sum(-1)
        # the middle of a short one lies on the trousers in front and goes with them there; a long one parts over the knee
        c = np.exp(-(t / 0.42) ** 2) * (1.0 - H.smooth(low, 0.02, 0.10)) * (1.0 - float(H.smooth(y0 - y1, 0.17, 0.22)))
        c = np.maximum(c, 1.0 - float(H.smooth(y0 - y1, 0.08, 0.12)))[..., None]       # a mere hem all of it
        return W * (1 - c) + own * c

    def tunic(self, color, length=0.17, flare=0.02, hem=None, y0=None, follow=0.62, folds=7, seed=2, depth=0.006,
              lining=None, opening=0.03, front=0.0, overlap=0.03):
        """The skirt of a uniform tunic below the belt: one piece, open in front (front: how much further it stands
        off there at the hem; overlap: below 0 it is open at the waist too)."""
        y0 = self._waist() if y0 is None else y0
        y1 = y0 - length
        hi = self.hi
        R, A = self.hang(y0, y1, flare=flare, folds=folds, depth=depth, seed=seed, opening=opening, overlap=overlap, front=front,
                         rows=10 if hi else 7, cols=52 if hi else 32)
        W = self._belted(R, self.thigh_weights(R, A, y0, y1, follow), y0)
        k = len(R) - 2
        # the trousers under it draw in, but not at its hem: there they can be seen
        cover = 0.016 * H.smooth(R[..., 1] - R[-1:, :, 1], 0.010, 0.045)
        if getattr(self, "_belt", None) is None:      # and not at the seam of the waist, where no belt hides it
            cover = cover * H.smooth(y0 - R[..., 1], 0.012, 0.060)
        self.grid(R, color, inner=lining, W=W, out=(0, y0, 0), ends=(False, True, True, True), thick=self._flush(len(R), 0.004),
                  cover=cover,
                  colors=(lambda i, j: hem if i >= k else color) if hem else None)
        return R

    def _flush(self, rows, thick):
        """Thickness of a skirt row by row: under a belt all the same, else it runs out at the top, so that no edge shows
        where it goes over into the jacket."""
        t = np.full(rows, thick)
        if getattr(self, "_belt", None) is None:
            t[:2] = 0.0004, thick * 0.6
        return t

    def fy(self, y):
        import people
        return people.figure_y(y)

    # -- boots ------------------------------------------------------------------------------------------------
    def _shin_skin(self, S):
        """The bare shin and calf, for boots that fit."""
        if S not in self._skin_shape:
            fig = self.fig
            sx = 1 if S == "L" else -1
            c = self.cloth
            P = c.S
            T = c.T0[(c.leg[c.T0] * sx > 0.4).all(1)]
            J = fig.J
            self._skin_shape[S] = H.LimbShape(P, T, J[f"shin_{S}"], J[f"foot_{S}"])
        return self._skin_shape[S]

    # heights and half widths of a shoe over the foot: (z, half width, height), z from heel to toe
    LAST = [(-0.092, 0.024, 0.045), (-0.084, 0.031, 0.074), (-0.062, 0.0365, 0.098), (-0.03, 0.0375, 0.108),
            (0.004, 0.0385, 0.100), (0.036, 0.042, 0.083), (0.07, 0.0475, 0.069), (0.105, 0.0505, 0.060),
            (0.14, 0.048, 0.053), (0.166, 0.040, 0.046), (0.182, 0.026, 0.037)]
    SOLE = [(-0.094, 0.020), (-0.088, 0.030), (-0.066, 0.036), (-0.03, 0.036), (0.004, 0.034), (0.036, 0.038),
            (0.07, 0.0465), (0.105, 0.051), (0.14, 0.0485), (0.166, 0.0405), (0.186, 0.024)]

    def boot(self, s, color, top, style="jack", lr=1.0, laces=None, sole="black", worn=False, tread_r=None):
        """Boot or shoe: an upper shaped over the foot, a welt and a sole with a heel; tall boots go on in one
        piece up the calf (top: height on the mannequin), with creases round the ankle."""
        fig = self.fig
        J = fig.J[f"foot_{s}"]
        x0, sx = float(J[0]), (1.0 if s == "L" else -1.0)
        hi = self.hi
        k = 0.94 + 0.06 * lr
        n = self.sk
        fo, sh = n.idx(f"foot_{s}"), n.idx(f"shin_{s}")
        base = 0.022
        before = {m: len(cs) for m, cs in self.g.chunks.items()}
        toe = lambda z: 0.004 * sx * H.smooth(z, 0.05, 0.18)  # the foot curves in a little

        def one(i, m):
            w = np.zeros(len(n.names))
            w[i] = m
            return w
        # the upper: arches over the foot from the welt on one side to the other
        z = np.array([q[0] for q in self.LAST])
        zz = np.linspace(z[0], z[-1], 17 if hi else 11)
        hw, hh = curve(zz, [(a, b) for a, b, _ in self.LAST]), curve(zz, [(a, c) for a, _, c in self.LAST])
        na = 15 if hi else 9
        rows = [np.array([[x0, base + 0.012, -0.0965 * k]] * na)]
        for a, w, h in zip(zz, hw * k, hh):
            t = np.linspace(-0.06, math.pi + 0.06, na)
            c, sn = np.cos(t), np.maximum(np.sin(t), -0.05)
            ex = 0.72 if a > 0.02 else 0.8
            px = w * np.sign(c) * np.abs(c) ** ex
            py = base + (h - base) * np.sign(sn) * np.abs(sn) ** (0.82 if a > 0.03 else 0.62)
            rows.append(np.stack([x0 + px - toe(a), py, np.full(na, a * k)], 1))
        rows.append(np.array([[x0 - toe(0.187), base + 0.010, 0.1875 * k]] * na))
        R = np.array(rows)
        W = np.zeros(R.shape[:2] + (len(n.names),))
        W[..., fo] = 1
        self.grid(R, color, thick=0.0, W=W, out=(x0, 0.03, 0.03), inner=False)
        # welt, sole and heel
        so = np.array(self.SOLE)
        za = np.linspace(so[0, 0], so[-1, 0], 15 if hi else 10)
        wa = curve(za, [tuple(q) for q in so]) * k
        rim = [(x0 - toe(a) + w, a * k) for a, w in zip(za, wa)] + [(x0 - toe(a) - w, a * k) for a, w in zip(za[::-1], wa[::-1])]
        rim = np.array(rim)
        mid = rim.mean(0)

        def slab(y0, y1, grow, keep=None, col=sole):
            q = rim if keep is None else rim[keep(rim[:, 1])]
            c = q.mean(0)
            u = q - c
            f = 1 + grow / np.maximum(np.linalg.norm(u, axis=1, keepdims=True), 1e-6)
            q = c + u * f
            lay = [np.stack([c[0] + (q[:, 0] - c[0]) * g, np.full(len(q), yy), c[1] + (q[:, 1] - c[1]) * g], 1)
                   for yy, g in ((y1, 0.0), (y1, 0.985), (y1 - 0.0015, 1.0), (y0 + 0.0015, 1.0), (y0, 0.985), (y0, 0.0))]
            RR = np.array(lay)
            WW = np.zeros(RR.shape[:2] + (len(n.names),))
            WW[..., fo] = 1
            self.grid(RR, col, thick=0.0, closed=True, W=WW, out=(c[0], (y0 + y1) / 2, c[1]), inner=False)
        slab(0.0155, 0.0245, 0.0045)
        slab(0.004, 0.0165, 0.002, lambda q: q > 0.012 * k)
        slab(0.0, 0.0165, 0.002, lambda q: q < -0.026 * k)
        if worn:
            slab(0.017, 0.0262, 0.0052, None, "mud")
        # the shaft, and the collar of a low shoe
        L = self._shin_skin(s)
        ys_top = float(self.fy(top)) if top > 0.16 else 0.118
        sy, fy = float(fig.J[f"shin_{s}"][1]), float(J[1])
        nr = (13 if hi else 8) if top > 0.16 else 3
        nc = 24 if hi else 14
        ys = np.concatenate([np.linspace(0.062, 0.118, 3)[:-1], np.linspace(0.118, ys_top, nr)]) if top > 0.16 else np.linspace(0.062, ys_top, 4)
        a = np.linspace(0, 2 * math.pi, nc + 1)[:-1]
        rows, wt = [], []
        jack = style == "jack"
        for y in ys:
            t = min(max((sy - y) / (sy - fy), -0.1), 1.0)
            c, d, xx, zzv, rx, rz = L.sec(t, 1.0)
            ring = np.array(L.ring(t, nc, 0.0, 1.0))
            u = ring - ring.mean(0)
            r = np.linalg.norm(u, axis=1)
            u = u / r[:, None]
            f = (y - 0.118) / max(ys_top - 0.118, 0.01)
            g = 0.0075 + 0.003 * (1 - max(f, 0))
            if jack:
                g += 0.006 * max(0.0, f) ** 2 + 0.007 * math.exp(-((f - 0.12) / 0.16) ** 2)
            # loose leather sinks into folds above the ankle
            ph = np.arctan2(u[:, 0], u[:, 2])
            cr = 0.0036 * math.exp(-((f - 0.16) / 0.13) ** 2) * np.sin(y * 210 + 1.3 * np.cos(ph + 0.5 * sx)) if hi and f > 0 else 0.0
            p = ring.mean(0) + u * (np.maximum(r, r.mean() * 0.93) + g + cr)[:, None]
            low = H.smooth(-y, -0.118, -0.07)
            if low > 0:  # into the upper
                q = np.stack([x0 + 0.036 * k * u[:, 0], np.full(nc, y), -0.018 + 0.056 * u[:, 2]], 1)
                p = p * (1 - low) + q * low
            if top <= 0.16:  # the collar of a shoe stays inside the trouser leg (people._shape_legs)
                k = np.maximum(np.hypot((p[:, 0] - x0) / 0.050, (p[:, 2] + 0.020) / 0.064), 1.0)
                p[:, 0], p[:, 2] = x0 + (p[:, 0] - x0) / k, -0.020 + (p[:, 2] + 0.020) / k
            p[:, 1] = y
            rows.append(p)
            m = float(H.smooth(y, 0.075, 0.15) if top > 0.16 else H.smooth(y, 0.064, 0.094))
            wt.append(np.repeat((one(sh, m) + one(fo, 1 - m))[None], nc, 0))
        self.grid(np.array(rows[::-1]), color, thick=0.004, closed=True, W=np.array(wt[::-1]), out=(x0, 0.2, -0.01),
                  inner="black", ends=(True, False, False, False))
        ctr = lambda y: rows[int(np.argmin(np.abs(ys - y)))]
        if laces:
            n_l = 3 if top <= 0.16 else 7 if hi else 5
            for i in range(n_l):
                f = i / max(n_l - 1, 1)
                if top > 0.16:
                    y = 0.088 + (min(ys_top, 0.118 + 0.2) - 0.03 - 0.088) * f
                    ring = np.array([[np.interp(y, ys, [q[j, m] for q in rows]) for m in range(3)] for j in range(nc)])
                    zf = ring[:, 2].max() + 0.0005 + 0.012 * H.smooth(-y, -0.13, -0.09)
                else:
                    y, zf = 0.094 - 0.02 * f, 0.008 + 0.034 * f
                w = 0.0165
                q = [v3(x0 - w, y, zf - 0.0035), v3(x0 - w * 0.4, y + 0.002, zf + 0.0005), v3(x0 + w * 0.4, y + 0.004, zf + 0.0005),
                     v3(x0 + w, y + 0.006, zf - 0.0035)]
                r = 0.0019
                RR = np.array([[p + v3(0, r * math.cos(b), r * math.sin(b)) for p in q] for b in np.linspace(0, 2 * math.pi, 6)])
                m = float(H.smooth(y, 0.075, 0.15))
                WW = np.broadcast_to(one(sh, m) + one(fo, 1 - m), RR.shape[:2] + (len(n.names),))
                self.grid(RR, laces, thick=0.0, W=WW, out=(x0, y, zf - 0.004), inner=False)
        for m, cs in self.g.chunks.items():      # trousers go into a boot and are pressed flat in it, but hang over a shoe
            for c in cs[before.get(m, 0):]:
                c["gear"] = top > 0.16

    # -- armour on the legs -------------------------------------------------------------------------------------
    def _leg_outline(self, s):
        """How far everything worn on a leg reaches out from its bones: (axis(y), radius(y, angle)); the angle is 0 in
        front and grows towards the outer side (degrees)."""
        from scipy.ndimage import gaussian_filter, maximum_filter
        from scipy.interpolate import RegularGridInterpolator
        sx = 1.0 if s == "L" else -1.0
        J = [self.fig.J[f"{q}_{s}"] for q in ("foot", "shin", "thigh")]
        axis = lambda y: np.stack([np.interp(y, [j[1] for j in J], [j[k] for j in J]) for k in (0, 2)], -1)
        P = [self.coat_surface.P]
        for c in self.g.chunks["cloth"]:      # boots
            if c.get("gear"):
                t = c["pos"].reshape(-1, 3, 3) / self.s
                P += [t.reshape(-1, 3), t.mean(1), (t[:, 0] + t[:, 1]) / 2, (t[:, 1] + t[:, 2]) / 2, (t[:, 2] + t[:, 0]) / 2]
        P = np.concatenate(P)
        y0, y1 = 0.08, J[2][1] - 0.12
        P = P[(P[:, 0] * sx > 0) & (P[:, 1] > y0 - 0.02) & (P[:, 1] < y1 + 0.02)]
        d = P[:, [0, 2]] - axis(P[:, 1])
        r, a = np.hypot(d[:, 0], d[:, 1]), np.degrees(np.arctan2(d[:, 0] * sx, d[:, 1]))
        keep = r < 0.15
        r, a, h = r[keep], a[keep], P[keep, 1]
        ys, st = np.linspace(y0, y1, int((y1 - y0) / 0.01) + 1), 10
        G = np.zeros((len(ys), 360 // st))
        i = np.clip(np.rint((h - y0) / (ys[1] - ys[0])).astype(int), 0, len(ys) - 1)
        np.maximum.at(G, (i, (np.rint(a / st).astype(int)) % G.shape[1]), r)
        G = maximum_filter(G, size=(3, 3), mode=("nearest", "wrap"))
        G = np.maximum(gaussian_filter(G, (1.4, 1.2), mode=("nearest", "wrap")), G * 0.985)
        G = gaussian_filter(G, (1.0, 0.8), mode=("nearest", "wrap"))
        f = RegularGridInterpolator((ys, np.arange(-1, G.shape[1] + 2) * st - 180.0),
                                    np.roll(G, 180 // st, 1)[:, np.arange(-1, G.shape[1] + 2) % G.shape[1]])

        def rad(y, q):
            y, q = np.broadcast_arrays(np.clip(y, y0, y1), (np.asarray(q, float) + 180.0) % 360.0 - 180.0)
            return f(np.stack([y.ravel(), q.ravel()], 1)).reshape(y.shape)
        return axis, rad

    def leg_guard(self, s, color, strap="black", y0=0.165, y1=0.418, wrap=74.0, ridge=0.006, gap=0.005, edge=None, mat="metal",
                  buckle="steel_dark"):
        """A moulded guard over the boot and the trousers from the instep to below the knee: a ridge down the shin,
        turned-out edges, two straps round the calf."""
        sx = 1.0 if s == "L" else -1.0
        axis, rad = self._leg_outline(s)
        n = len(self.sk.names)

        def at(y, a, off):
            y, a = np.broadcast_arrays(np.asarray(y, float), np.asarray(a, float))
            c, r = axis(y), rad(y, a) + off
            q = np.radians(a)
            return np.stack([c[..., 0] + sx * r * np.sin(q), y, c[..., 1] + r * np.cos(q)], -1)

        def bone(shape):
            W = np.zeros(shape + (n,))
            W[..., self.sk.idx(f"shin_{s}")] = 1
            return W
        nr, nc = (13, 19) if self.hi else (9, 13)
        t, u = np.linspace(0, 1, nr)[:, None], np.linspace(-1, 1, nc)[None]
        hi, lo = y1 - 0.040 * np.abs(u) ** 2.4, y0 + 0.030 * np.abs(u) ** 2.2
        y = hi + (lo - hi) * t
        a = u * wrap * (1.0 - 0.10 * t)
        # stiff: along the shin it is straighter than what it covers
        stiff = rad(y, a)
        line = np.linspace(stiff[0], stiff[-1], nr)
        off = gap + np.maximum(line - stiff, 0) * 0.6 + ridge * np.exp(-(a / 9.0) ** 2) * np.sin(np.pi * np.clip(t * 0.96 + 0.02, 0, 1)) ** 0.4
        off = off + 0.006 * np.exp(-t / 0.07) + 0.004 * np.exp(-(1 - t) / 0.06) + 0.0015 * np.exp(-(1 - np.abs(u)) / 0.08)
        R = at(y, a, off)
        self.grid(R, color, thick=0.005, W=bone(R.shape[:2]), mat=mat, edge=edge or color, out=np.append(axis(np.array(0.3)), 0)[[0, 2, 1]] + v3(0, 0.3, 0))
        for yy in (y1 - 0.075, y0 + 0.070):
            b = np.linspace(wrap * 0.86, 360.0 - wrap * 0.86, 21 if self.hi else 13)[None]
            h = np.array([0.011, 0.0, -0.011])[:, None]
            Q = at(yy + h - 0.010 * np.sin(np.radians((b - wrap) / (360 - 2 * wrap) * 180)), b, 0.0045 + 0.0006 * (h == 0))
            self.grid(Q, strap, thick=0.003, W=bone(Q.shape[:2]), out=v3(*axis(np.array(yy))[[0]], yy, axis(np.array(yy))[1]), inner=False)
            if buckle:        # a frame with its tongue on the outer side
                m = wrap + 26.0
                da = np.degrees(0.013 / float(rad(yy, m)))
                fr = [(-1, 1), (1, 1), (1, -1), (-1, -1)]
                out = np.array([at(yy + 0.016 * v - 0.002, m + da * w * 1.15, 0.0085) for w, v in fr])
                inn = np.array([at(yy + 0.010 * v - 0.002, m + da * w * 0.62, 0.0085) for w, v in fr])
                F = np.stack([out, inn], 0)[:, [0, 1, 2, 3]]
                self.grid(F, buckle, thick=0.003, closed=True, W=bone(F.shape[:2]), mat="metal", up=np.repeat((at(yy, m, 0.05) - at(yy, m, 0.0))[None], 2, 0))
                Q = at(yy - 0.002 + np.array([0.0016, -0.0016])[:, None], m + da * np.linspace(-1.1, 0.7, 4)[None], 0.0095)
                self.grid(Q, buckle, thick=0.002, W=bone(Q.shape[:2]), mat="metal", up=np.repeat((at(yy, m, 0.05) - at(yy, m, 0.0))[None], 2, 0), inner=False)

    def knee_cup(self, s, color, w=0.060, h=0.074, rise=0.020, gap=0.004, edge=None, mat="metal", drop=0.026):
        """A cup over the knee that follows it when it bends (it hangs half on the thigh, half on the shin)."""
        sx = 1.0 if s == "L" else -1.0
        axis, rad = self._leg_outline(s)
        ky = float(self.fig.J[f"shin_{s}"][1]) - drop
        nr, nc = (7, 20) if self.hi else (5, 14)
        p = np.array([0.0, 0.25, 0.48, 0.68, 0.84, 0.95, 1.0]) if self.hi else np.array([0.0, 0.40, 0.72, 0.93, 1.0])
        th = 2 * np.pi * np.arange(nc) / nc
        r0 = float(rad(ky, 0.0))
        y = ky + h * p[:, None] * np.cos(th)[None] * np.where(np.cos(th) > 0, 1.0, 0.92)[None]
        a = np.degrees(w * p[:, None] * np.sin(th)[None] / r0)
        base = rad(y, a)
        hug = H.smooth(p, 0.40, 1.0)[:, None]      # its rim lies on the leg, also where the leg gets narrower
        r = np.maximum(base, base.max() * 0.90 * (1 - hug)) + gap * (1 - 0.5 * hug) + rise * np.sqrt(np.maximum(1 - p[:, None] ** 2.6, 0.0))
        c = axis(y)
        q = np.radians(a)
        R = np.stack([c[..., 0] + sx * r * np.sin(q), y, c[..., 1] + r * np.cos(q)], -1)
        W = np.zeros(R.shape[:2] + (len(self.sk.names),))
        W[..., self.sk.idx(f"thigh_{s}")] = W[..., self.sk.idx(f"shin_{s}")] = 0.5
        self.grid(R, color, thick=0.0045, closed=True, W=W, mat=mat, edge=edge or color, out=v3(*axis(np.array(ky))[[0]], ky, axis(np.array(ky))[1]),
                  ends=(False, True, True, True), inner=False)

    # -- masks -----------------------------------------------------------------------------------------------------
    def face_piece(self, color, off=0.007, y0=1.585, y1=1.752, wrap=100.0, rounds=26, strap="black"):
        """The rubber of a gas mask, moulded over the face: taut from the brow over the nose to under the chin,
        and round to just in front of the ears, with a thick rim. Heights as hats are modelled."""
        fig, k = self.fig, self.head_k
        o = np.array([0.0, fig.J["head"][1], 0.0])
        m = self.hs.m
        ys = np.linspace(y0, y1, 15 if self.hi else 11)
        na = 27 if self.hi else 17
        rows = []
        for y in ys:
            t = (y - y0) / (y1 - y0)
            w = wrap * (0.52 + 0.48 * math.sin(math.pi * min(1.0, 0.18 + 0.72 * t)) ** 0.8)
            a = np.radians(np.linspace(-w, w, na))
            zc = m.at(y)[4]
            r = np.array([m.radius(math.pi / 2 - q, y) for q in a])
            rows.append(np.stack([r * np.sin(a), np.full(na, y), zc + r * np.cos(a)], 1))
        R = np.array(rows)
        S = R.copy()
        # pulled smooth over nose, lips and eye sockets
        for _ in range(rounds):
            Q = R.copy()
            Q[1:-1, 1:-1] = (R[:-2, 1:-1] + R[2:, 1:-1] + R[1:-1, :-2] + R[1:-1, 2:]) / 4
            low = np.hypot(Q[..., 0], Q[..., 2] + 0.01) < np.hypot(S[..., 0], S[..., 2] + 0.01) - 0.002
            Q[low] = 0.5 * Q[low] + 0.5 * S[low]
            R = Q
        d = R - np.array([0, 0, -0.01])
        d[..., 1] *= 0.35
        d /= np.maximum(np.linalg.norm(d, axis=2, keepdims=True), 1e-9)
        R = R + d * off
        self._mask = R
        self._under_mask(R)
        G = (R - o) * k + o
        W = np.zeros(R.shape[:2] + (len(self.sk.names),))
        W[..., self.sk.idx("head")] = 1
        self.grid(G[::-1], color, thick=0.006, W=W, out=(0, 1.68, -0.02), edge=strap)
        return R

    def _under_mask(self, R, depth=0.012, slope=0.012):
        """Presses the head in under the mask with the surface R (rows, columns, 3; as hats are modelled), so that
        neither nose nor brow nor cheek comes through it: `depth` deep, less towards its edge."""
        from scipy.interpolate import RegularGridInterpolator
        c = self.bare_head
        if c is None:
            return
        k, oy = self.head_k * self.s, self.fig.J["head"][1]
        P = c["pos"].astype(float)
        x, y, z = P[:, 0] / k, (P[:, 1] / self.s - oy) / self.head_k + oy, P[:, 2] / k
        a, r = np.arctan2(x, z + 0.01), np.hypot(x, z + 0.01)
        A, L = np.arctan2(R[..., 0], R[..., 2] + 0.01), np.hypot(R[..., 0], R[..., 2] + 0.01)
        t = np.linspace(-1.0, 1.0, 81)      # from one edge of the mask to the other
        half = np.minimum(A[:, -1], -A[:, 0])
        rows = np.array([np.interp(t * h, A[i], L[i]) for i, h in enumerate(half)])
        ys = R[..., 1].mean(1)
        h = np.interp(y, ys, half)
        inside = np.minimum(np.minimum(y - ys[0], ys[-1] - y), (h - np.abs(a)) * r)
        on = inside > 0
        lim = RegularGridInterpolator((ys, t), rows)(np.stack([y[on], a[on] / h[on]], 1))
        f = np.minimum(1.0, (lim - 0.0055 - (depth - 0.0055) * H.smooth(inside[on], 0.0, slope)) / r[on])
        P[on, 0] *= f
        P[on, 2] = ((z[on] + 0.01) * f - 0.01) * k
        c["pos"] = P.astype(c["pos"].dtype)

    def mask_point(self, x, y):
        """(point, frame) on the gas mask at (x, y), as hats are modelled."""
        R = self._mask
        d = (R[..., 0] - x) ** 2 + (R[..., 1] - y) ** 2 + 100 * (R[..., 2] < 0.0)
        i, j = np.unravel_index(np.argsort(d, axis=None)[:4], d.shape)
        w = 1 / np.maximum(d[i, j], 1e-7)
        w /= w.sum()
        p = (R[i, j] * w[:, None]).sum(0)
        i0, j0 = int(np.clip(i[0], 1, R.shape[0] - 2)), int(np.clip(j[0], 1, R.shape[1] - 2))
        n = np.cross(R[i0, j0 + 1] - R[i0, j0 - 1], R[i0 + 1, j0] - R[i0 - 1, j0])
        n = n / max(np.linalg.norm(n), 1e-9)
        if n[2] < 0:
            n = -n
        return v3(x, y, p[2]), n

    # -- coats, capes, aprons on chains of bones -----------------------------------------------------------------
    COAT = (("fl", 34.0), ("sl", 92.0), ("bl", 152.0), ("br", -152.0), ("sr", -92.0), ("fr", -34.0))

    def _along(self, R, col, at):
        """Points of a grid (rows from top to hem) in column `col` (a fraction) at heights `at`."""
        c = np.array([np.interp(col, np.arange(R.shape[1]), R[i][:, k]) for i in range(len(R)) for k in range(3)]).reshape(-1, 3)
        o = np.argsort(c[:, 1])
        return [np.array([np.interp(y, c[o, 1], c[o, k]) for k in range(3)]) for y in at]

    def coat(self, color, length=0.52, flare=0.09, folds=11, depth=0.022, lining=None, hem=None, seed=4, opening=0.10,
             overlap=0.05, y0=None, back=0.03, side=0.0, front=0.0, thick=0.005, edge=None, mat="cloth", ragged=0.0, hem_rows=1, pleat=0.16):
        """The skirt of a coat, one piece from the waist to the hem, on six chains of two bones that swing
        with every step (tools/cloth_anim.py). ragged: how deep its hem is torn; pleat: how far below the waist the
        pleat in the back begins (None: no pleat)."""
        y0 = self._waist() if y0 is None else y0
        y1 = y0 - length
        hi = self.hi
        rows, cols = (18, 72) if hi else (12, 44)
        R, A = self.hang(y0, y1, flare=flare, folds=folds, depth=depth, seed=seed, opening=opening, overlap=overlap,
                         rows=rows, cols=cols, back=back, side=side, front=front, even=0.25)
        if pleat is not None:  # its two edges fold inwards
            c = cols // 2
            m = H.smooth(y0 - R[:, 0, 1], pleat, pleat + 0.10)
            for j, sx in ((c - 1, 1.0), (c, -1.0)):
                R[:, j, 2] += 0.020 * m
                R[:, j, 0] = R[:, j, 0] * (1 - m) + (sx * 0.004) * m
        if ragged:
            g = np.random.default_rng(seed + 5)
            R[-1, :, 1] += g.uniform(-0.25, 0.25, cols) * ragged
            for c in g.integers(2, cols - 3, 5 if hi else 3):
                R[-1, c:c + 2, 1] += ragged * g.uniform(0.6, 1.0)
                R[-2, c:c + 2, 1] += ragged * 0.15
        t = np.degrees(np.where(A > math.pi, A - 2 * math.pi, A))
        jy = [y0 - 0.075, y0 - 0.075 - (length - 0.075) * 0.5, y1]
        for c, g in self.COAT:
            col = float(np.interp(g % 360, np.degrees(A[rows // 2]), np.arange(cols)))
            pts = self._along(R, col, jy)
            for p in pts:  # inside the folds
                p[[0, 2]] *= 0.985
            self.chain(f"coat_{c}", "hips", pts)
        n = self.sk
        W = np.zeros((rows, cols, len(n.names)))
        y = R[..., 1]
        a = H.smooth(-y, -(jy[0] + 0.045), -(jy[0] - 0.055))          # hips -> first segment
        b = H.smooth(-y, -(jy[1] + 0.07), -(jy[1] - 0.07))            # first -> second
        # round the body every column hangs between its two nearest chains; the front edges follow their own
        gs = np.array([34.0, 92.0, 152.0, 208.0, 268.0, 326.0])
        eye = np.eye(6)
        share = np.zeros((rows, cols, 6))
        for j in range(cols):
            q = np.clip(t[:, j] % 360, 34.0, 326.0)
            q = np.where(t[:, j] % 360 < 34.0, 34.0 if j < cols / 2 else 326.0, q)
            q = np.where(t[:, j] % 360 > 326.0, 326.0 if j >= cols / 2 else 34.0, q)
            k = np.clip(np.searchsorted(gs, q, side="right") - 1, 0, 4)
            f = H.smooth(q, gs[k], gs[k + 1])
            if pleat is not None:  # the two halves of the back part at the pleat
                hard = np.where(k == 2, (q > 180.0).astype(float), f)
                m = H.smooth(y0 - R[:, j, 1], pleat, pleat + 0.16)
                f = f * (1 - m) + hard * m
            share[:, j] = eye[k] * (1 - f)[:, None] + eye[k + 1] * f[:, None]
        W[..., n.idx("hips")] = 1 - a
        for k, (c, _) in enumerate(self.COAT):
            W[..., n.idx(f"coat_{c}1")] = share[..., k] * a * (1 - b)
            W[..., n.idx(f"coat_{c}2")] = share[..., k] * a * b
        W = self._belted(R, W, y0)
        kk = rows - 1 - hem_rows
        c = cols // 2 - 1
        slit = [pleat is not None and y0 - R[i + 1, 0, 1] > pleat for i in range(rows - 1)]
        # the trousers draw in under it at the hips, most of all in front, where a leg put forward would press through
        cover = (0.013 + 0.011 * H.smooth(np.cos(np.radians(t)), 0.35, 0.8)) * H.smooth(
            y0 - R[..., 1], 0.0 if getattr(self, "_belt", None) is not None else 0.012, 0.045) * (1.0 - H.smooth(y0 - R[..., 1], 0.15, 0.27))
        self.grid(R, color, inner=lining, W=W, out=(0, y0, 0), ends=(False, True, True, True), thick=self._flush(rows, thick), edge=edge, rim=0.3, cover=cover,
                  colors=lambda i, j: (lining or color) if j == c and slit[i] else hem if hem and i >= kk else color, mat=mat)
        self._swings("coat", R, W)
        return R

    def apron(self, color, top=1.42, bib=0.125, waist=0.16, length=0.50, wrap=74.0, flare=0.05, folds=5, depth=0.007, thick=0.006,
              gap=0.010, seed=6, edge=None, y0=None, mat="cloth"):
        """A leather apron in one piece: a bib on the chest (half widths `bib` at its top and `waist` at the
        belt) that spans the hollows of the body, and a skirt round the front of the legs on four chains: two
        ride on the thighs, two hang beside them."""
        hi = self.hi
        y0 = self._waist() if y0 is None else y0
        yt = float(self.fy(top))
        nb, ns, cols = (13, 15, 25) if hi else (8, 10, 15)
        u = np.linspace(-1, 1, cols)
        # the bib, pulled taut
        B = []
        for y in np.linspace(yt, y0, nb + 1)[:-1]:
            f = (yt - y) / (yt - y0)
            w = bib + (waist - bib) * float(H.smooth(f, 0.0, 1.0))
            x = u * w
            B.append(np.stack([x, np.full(cols, y), [self.ts.m.z(q, y, 1, gap) for q in x]], 1))
        B = np.array(B)
        low = B[..., 2].copy()
        for _ in range(30):
            z = B[..., 2].copy()
            z[1:-1, 1:-1] = (B[:-2, 1:-1, 2] + B[2:, 1:-1, 2] + B[1:-1, :-2, 2] + B[1:-1, 2:, 2]) / 4
            z[0, 1:-1] = (B[0, :-2, 2] + B[0, 2:, 2]) / 2
            B[..., 2] = np.maximum(z, low)
        # the skirt: the front of one that goes all round
        S, A = self.hang(y0, y0 - length, flare=flare, folds=folds * 2, depth=depth, seed=seed, opening=0.0, rows=ns, cols=121, gap=gap)
        out = []
        for i in range(ns):
            t = np.degrees(np.where(A[i] > math.pi, A[i] - 2 * math.pi, A[i]))
            o = np.argsort(t)
            f = i / (ns - 1)
            lim = wrap * (0.86 + 0.14 * f)
            a = u * lim
            out.append(np.stack([np.interp(a, t[o], S[i][o, k]) for k in range(3)], 1))
        S = np.array(out)
        # the bib's sides run into the skirt's
        for i in range(nb):
            k = float(H.smooth((i + 1) / nb, 0.55, 1.05))
            B[i, :, [0, 2]] = (B[i, :, [0, 2]].T * (1 - k) + S[0][:, [0, 2]] * k).T
        R = np.concatenate([self.under_belt(B, up=0.5), S])
        jy = [y0 - 0.07, y0 - 0.07 - (length - 0.07) * 0.5, y0 - length]
        hung = (("sr", -0.84), ("fr", -0.30), ("fl", 0.30), ("sl", 0.84))    # across the apron, + the wearer's left
        for c, g in hung:
            self.chain(f"apron_{c}", "hips", self._along(S, (g + 1) / 2 * (cols - 1), jy))
        n = self.sk
        W = np.zeros(R.shape[:2] + (len(n.names),))
        cw = self.coat_surface.near(R.reshape(-1, 3))[2].reshape(R.shape[0], cols, -1)
        y = R[..., 1]
        a = H.smooth(-y, -(jy[0] + 0.05), -(jy[0] - 0.05))
        b = H.smooth(-y, -(jy[1] + 0.07), -(jy[1] - 0.07))
        W[:] = cw * (1 - a)[..., None]
        for k, (c, _) in enumerate(hung):
            q = np.interp(u, [g for _, g in hung], np.eye(4)[k])[None]
            W[..., n.idx(f"apron_{c}1")] += a * (1 - b) * q
            W[..., n.idx(f"apron_{c}2")] += a * b * q
        last = (len(R) - 2, cols - 2)
        # as under a coat, but further down: the front of a raised thigh comes up right behind the top of it
        cover = 0.026 * H.smooth(y0 - y, 0.0, 0.03) * (1.0 - H.smooth(y0 - y, 0.29, 0.40))
        self.grid(R, color, thick=thick, W=W, out=(0, y0, -0.05), edge=edge, mat=mat, rim=0.3, cover=cover,
                  colors=(lambda i, j: edge if i in (0, last[0]) or j in (0, last[1]) else color) if edge else None)
        self._swings("apron", R, W)
        return R

    CAPE = (-48.0, -16.0, 16.0, 48.0)

    def cape(self, color, length=0.95, spread=68.0, flare=0.10, folds=7, depth=0.026, lining=None, hem=None, seed=9, thick=0.006,
             over=0.150, gap=0.012, start=0.012, edge=None, ragged=0.0, colors=None, turn=0.0):
        """A cape from the shoulders down the back, on four chains of three bones. spread: how far round it
        reaches (degrees from the middle of the back); over: how far it lies on the shoulders before it falls;
        length: from the neck down to the hem; turn: slung round towards the wearer's left by so many degrees."""
        g = np.random.default_rng(seed)
        hi = self.hi
        ns, nh, cols = (7, 17, 49) if hi else (4, 10, 29)
        u = np.linspace(-1, 1, cols)
        a = u * math.radians(spread) + math.radians(turn)  # 0 = the middle of the back, + the wearer's left
        d = np.stack([np.sin(a), np.zeros(cols), -np.cos(a)], 1)
        lp = self.neck_loop(np.where(a >= 0, math.pi - a, -math.pi - a))
        reach = over * (0.62 + 0.38 * np.abs(np.sin(a)))
        m, mn = self.coat_surface.march(lp + d * start, d + np.array([0, -0.45, 0]), reach, steps=ns)
        T = m + mn * gap
        last = T[-1]
        y1 = float(lp[:, 1].max()) - length
        ph = np.cumsum(g.uniform(0.75, 1.25, folds))
        ph = (ph - 0.5 * ph[0]) / ph[-1]
        R = [T[i] for i in range(ns + 1)]
        rad = np.hypot(last[:, 0], last[:, 2])
        h = np.stack([last[:, 0], np.zeros(cols), last[:, 2]], 1) / rad[:, None]
        env = rad.copy()
        for i in range(1, nh + 1):
            s = i / nh
            y = last[:, 1] + (y1 - last[:, 1]) * s
            f = np.zeros(cols)
            for k in range(folds):
                c = -1 + 2 * ph[k]
                f = f + np.exp(-((u - c) / (0.95 / folds * rng_width(seed, k))) ** 2) * (0.7 + 0.6 * ((k * 37 + seed) % 7) / 7.0)
            r = rad + flare * s ** 0.9 + depth * float(H.smooth(s, 0.0, 0.8)) * (f - 0.5)
            p = np.stack([h[:, 0] * r, y, h[:, 2] * r], 1)
            if ragged and i == nh:
                p[:, 1] += g.uniform(-ragged, ragged, cols)
            q, qn, _ = self.coat_surface.near(p)
            near = np.einsum("ij,ij->i", p - q, qn)
            p = p + h * np.maximum(gap - near, 0)[:, None] * (np.linalg.norm(p - q, axis=1) < 0.12)[:, None]
            env = np.maximum(env * 0.985, np.hypot(p[:, 0], p[:, 2]))
            p[:, [0, 2]] = (h * env[:, None])[:, [0, 2]]
            R.append(p)
        R = np.array(R)
        top = float(last[:, 1].min())
        jy = [top - 0.02, top - 0.02 - (top - 0.02 - y1) / 3, top - 0.02 - (top - 0.02 - y1) * 2 / 3, y1]
        for k, ang in enumerate(self.CAPE):
            col = float(np.interp(ang * spread / 68.0 + turn, np.degrees(a), np.arange(cols)))
            self.chain(f"cape_{'abcd'[k]}", "chest", self._along(R[ns:], col, jy))
        n = self.sk
        W = np.zeros(R.shape[:2] + (len(n.names),))
        cw = self.coat_surface.near(R.reshape(-1, 3))[2].reshape(len(R), cols, -1)
        ch = np.zeros(cw.shape[2])
        ch[n.idx("chest")] = 1
        y = R[..., 1]
        k0 = H.smooth(-y, -(jy[0] + 0.06), -(jy[0] - 0.05))
        k1 = H.smooth(-y, -(jy[1] + 0.09), -(jy[1] - 0.09))
        k2 = H.smooth(-y, -(jy[2] + 0.09), -(jy[2] - 0.09))
        W[:] = (cw * 0.5 + ch * 0.5) * (1 - k0)[..., None]
        ga = np.array(self.CAPE) * spread / 68.0 + turn
        dg = np.degrees(a)
        for k in range(4):
            sh = np.interp(dg, ga, np.eye(4)[k])
            for b, w in ((1, k0 * (1 - k1)), (2, k0 * k1 * (1 - k2)), (3, k0 * k1 * k2)):
                W[..., n.idx(f"cape_{'abcd'[k]}{b}")] += sh[None] * w
        rr = len(R) - 2
        self.cape_weights = W                   # for whatever is sewn onto it
        self.grid(R, color, inner=lining, W=W, out=(0, 1.1, 0.0), thick=thick, edge=edge, rim=0.3,
                  colors=colors or ((lambda i, j: hem if i >= rr or j in (0, cols - 2) else color) if hem else None))
        self._swings("cape", R, W)
        return R

    def _swings(self, kind, R, W):
        """Tells the simulation where this cloth is, so that it stays off the legs (cloth_anim._clear)."""
        if not hasattr(self.sk, "cloth"):
            self.sk.cloth = {}
        pick = np.zeros(R.shape[:2], bool)
        pick[::2, ::2] = pick[1::2, 1::2] = True
        self.sk.cloth[kind] = (list(self.sk.names), R[pick] * self.s, W[pick])


def rng_width(seed, k):
    return 0.8 + 0.5 * (((seed * 131 + k * 71) % 97) / 97.0)


class SkirtShape:
    """Outlines of the hips with the legs together, for skirts: (angles from the front, radii, middle z)."""

    def __init__(self, s):
        aa = np.abs(s.f["arm"])
        self.P, self.T = s.P, s.T[(aa[s.T] < 0.3).all(1)]
        self.low = 0.80
        self.cache = {}

    def outline(self, y):
        k = round(y, 3)
        if k not in self.cache:
            import people
            q = people.section(self.P, self.T, v3(0, y, 0), v3(0, 1, 0))
            h = people.hull(q[:, [0, 2]])
            zc = float((h[:, 1].max() + h[:, 1].min()) / 2)
            ang = np.linspace(-math.pi, math.pi, 73)[:-1]
            r = np.array([people.ray_hull(h, np.array([0.0, zc]), math.pi / 2 - a) for a in ang])
            self.cache[k] = (ang, r, zc)
        return self.cache[k]
