"""What is cut to measure on a dressed figure (tools/people.py): collars that grow out of the neckline, tunic
skirts and coats in one piece, capes and aprons, boots and moulded gas masks.

`Tailor` is a mixin of gen_characters.Body. Unlike the gear there, everything here works in the figure's own
space (unscaled metres, adult proportions) on its real surfaces, and is added whole with smooth weights.
Coats, capes and aprons hang from chains of bones; glb.write_character works out how those swing in every
animation (glb.apply_cloth)."""
import math

import numpy as np

import glb
import human as H
from glb import v3


def lerp(a, b, t):
    return a + (b - a) * t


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
             edge=None, colors=None, ends=(True, True, True, True), up=None):
        """A piece of cloth from a grid of points R (rows, columns, 3) in the figure's space: smooth, `thick`
        thick with closed edges. closed: the columns run all round. W: weights (rows, columns, bones), else
        those of the clothes underneath. out: a point on its inner side (which way is outside), or up: the
        direction its outside faces, for every row. inner: colour
        of the lining, edge: colour of the rim. colors(i, j): colour of single cells. ends: rims at the
        first row, last row, first column, last column."""
        R = np.asarray(R, float)
        nr, nc = R.shape[:2]
        nxt = (lambda j: (j + 1) % nc) if closed else (lambda j: min(j + 1, nc - 1))
        prv = (lambda j: (j - 1) % nc) if closed else (lambda j: max(j - 1, 0))
        jn, jp = [nxt(j) for j in range(nc)], [prv(j) for j in range(nc)]
        i1, i0 = np.minimum(np.arange(nr) + 1, nr - 1), np.maximum(np.arange(nr) - 1, 0)
        N = np.cross(R[i1] - R[i0], R[:, jn] - R[:, jp])
        ln = np.linalg.norm(N, axis=2, keepdims=True)
        N = N / np.maximum(ln, 1e-12)
        c = np.asarray(out, float) if out is not None else R.reshape(-1, 3).mean(0)
        flip = float(np.einsum("ijk,ijk->ij", N, R - c if up is None else np.asarray(up)[:, None]).sum()) < 0
        if flip:
            N = -N
        if W is None:
            W = self.coat_surface.near(R.reshape(-1, 3))[2].reshape(nr, nc, -1)
        W = np.asarray(W, float)
        I = R - N * thick
        cols = nc if closed else nc - 1
        s = self.s
        groups = {}

        def quad(a, b, c_, d, na, nb, nc_, nd, wa, wb, wc, wd, col):
            g = groups.setdefault(col, ([], [], []))
            for tri in (((a, na, wa), (b, nb, wb), (c_, nc_, wc)), ((a, na, wa), (c_, nc_, wc), (d, nd, wd))):
                for p, n, w in tri:
                    g[0].append(p)
                    g[1].append(n)
                    g[2].append(w)

        def cell(i, j, P, NN, col, rev):
            k = nxt(j)
            ids = [(i, j), (i, k), (i + 1, k), (i + 1, j)]
            if rev:
                ids = ids[::-1]
            quad(*[P[q] for q in ids], *[NN[q] for q in ids], *[W[q] for q in ids], col)
        for i in range(nr - 1):
            for j in range(cols):
                col = colors(i, j) if colors else color
                cell(i, j, R, N, col, not flip)
                if inner is not False:
                    cell(i, j, I, -N, inner or color, flip)
        rim = edge or color

        def strip(ids, dirs):
            for (a, b), d in zip(zip(ids, ids[1:]), dirs):
                A, B, C, D = R[a], R[b], I[b], I[a]
                n = np.cross(B - A, C - A)
                q = [A, B, C, D]
                w = [W[a], W[b], W[b], W[a]]
                if float(np.dot(n, d)) < 0:
                    q, w = q[::-1], w[::-1]
                nn = d / max(np.linalg.norm(d), 1e-9)
                quad(*q, nn, nn, nn, nn, *w, rim)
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
        for col, (p, n, w) in groups.items():
            self.g.add_mesh(mat, np.array(p) * s, np.array(n), glb.pal_uv(col), np.array(w), cls)
            self.g.chunks[mat][-1]["gear"] = True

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
            self._ns = H.Measured(fig.P, T, 1.47, 1.60, dy=0.004, nang=72, blur=1)
        return self._ns

    def neck_ring(self, a, y, gap):
        """Points round the neck at angles a (0 = front, + = left) and heights y, `gap` off the skin."""
        m = self._neck_shape()
        out = []
        for t, h in zip(np.atleast_1d(a), np.broadcast_to(y, np.shape(np.atleast_1d(a)))):
            hh = min(max(float(h), m.ys[0]), m.ys[-1])
            zc = m.at(hh)[4]
            r = m.radius(math.pi / 2 - t, hh) + gap
            out.append((r * math.sin(t), h, zc + r * math.cos(t)))
        return np.array(out)

    def collar(self, color, h=0.042, gap=0.007, fall=None, front=0.0, thick=0.0035, lining=None, piping=None,
               slope=0.012, point=None, spread=0.35, n=44, lean=0.0):
        """A collar that grows out of the neckline of the clothes: a stand of height h closing round the neck
        (front: half the opening in front, radians). fall: turned down over the stand, so many metres long
        at the back; point: length of its points in front; spread: how far they point outwards."""
        a = np.linspace(front, 2 * math.pi - front, n) if front > 0 else np.linspace(0, 2 * math.pi, n + 1)
        closed = front <= 0
        aa = a[:-1] if closed else a
        th = np.where(aa > math.pi, aa - 2 * math.pi, aa)
        base = self.neck_loop(th)
        top_y = base[:, 1].max() * 0.35 + base[:, 1] * 0.65 + h - slope * np.cos(th)
        top = self.neck_ring(th, top_y, gap)
        _, bn, _ = self.coat_surface.near(base)
        rows = [base + bn * 0.001 - v3(0, 0.007, 0), base + bn * 0.004]
        for t in (0.3, 0.62, 0.88, 1.0):
            k = t * t * (3 - 2 * t)
            p = base * (1 - t) + top * t
            hor = base * (1 - k ** 0.7) + top * k ** 0.7
            p[:, 0], p[:, 2] = hor[:, 0], hor[:, 2]
            rows.append(p + bn * 0.004 * (1 - t))
        ctr = v3(0, float(base[:, 1].mean()), self.neck_z)
        W = np.zeros((1, len(self.sk.names)))
        W[0, self.sk.idx("chest")] = 0.72
        W[0, self.sk.idx("neck")] = 0.28
        cw = self.coat_surface.near(base)[2]
        wt = [cw * (1 - t) + W * t for t in (0.0, 0.2, 0.5, 0.8, 1.0, 1.0)]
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

    def shoulder_y(self, x, z):
        """Height of the clothes on neck and shoulders above (x, z), in the figure's space (arrays)."""
        if getattr(self, "_sy", None) is None:
            from scipy.spatial import cKDTree
            cs = self.coat_surface
            up = (cs.N[:, 1] > 0.12) & (cs.P[:, 1] > 1.30)
            self._sy = (cKDTree(cs.P[up][:, [0, 2]]), cs.P[up][:, 1])
        q = np.stack([np.ravel(x), np.ravel(z)], 1)
        d, i = self._sy[0].query(q, k=4)
        w = 1.0 / np.maximum(d, 1e-4)
        return ((self._sy[1][i] * w).sum(1) / w.sum(1)).reshape(np.shape(x))

    def scarf(self, color, top=1.560, dark=None, thick=0.034, spread=0.052, dip=0.020, gap=0.004, folds=3, seed=1, rows=15, cols=56,
              amount=0.0045, turns=1.0, lean=0.0):
        """A scarf wound round the neck: it rests on the shoulders, bulges out and closes in under the chin. top:
        its height at the back; dip: how much lower it sits in front; thick: how far it stands off the neck;
        spread: how far it lies over the shoulders; folds, amount: ridges winding round it."""
        g = np.random.default_rng(seed)
        hi = self.hi
        rows, cols = (rows, cols) if hi else (max(8, rows * 2 // 3), cols * 5 // 9)
        th = np.linspace(0, 2 * math.pi, cols + 1)[:-1]
        t = np.where(th > math.pi, th - 2 * math.pi, th)
        fr = (1 + np.cos(t)) / 2
        ty = top - dip * fr ** 1.5 + 0.003 * np.sin(2 * t + seed)
        inner = self.neck_ring(t, ty, gap)
        ctr = np.array([0.0, 0.0, self.neck_z])
        rad = inner - ctr
        rad[:, 1] = 0
        ri = np.linalg.norm(rad, axis=1)
        u = rad / ri[:, None]
        # where it lies on the shoulders
        lp = self.neck_loop(t)
        m, mn = self.coat_surface.march(lp, u + np.array([0, -0.25, 0]), spread * (0.62 + 0.38 * np.abs(np.sin(t))), steps=6)
        end = m[-1] + mn[-1] * 0.005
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
                p = p + qn * np.maximum(0.0055 - np.einsum("ij,ij->i", p - q, qn), 0)[:, None] * min(1.0, (v - 0.12) * 6)
            R[i] = p
        W = np.zeros((rows, cols, len(self.sk.names)))
        cw = self.coat_surface.near(R[-1])[2]
        n = np.zeros(len(self.sk.names))
        n[self.sk.idx("neck")], n[self.sk.idx("chest")] = 0.6, 0.4
        for i in range(rows):
            k = float(H.smooth(i / (rows - 1), 0.1, 0.85))
            W[i] = n[None] * (1 - k) + cw * k
        self.grid(R, color, thick=0.0, closed=True, W=W, out=(0, float(ty.mean()) - 0.05, self.neck_z), inner=False,
                  colors=(lambda i, j: dark if dark and i in (0, 1) else color))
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
        self.grid(R, color, inner=inner, thick=thick, W=W, up=n)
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
        for i in range(rows):
            s = i / (rows - 1)
            y = y0 + (y1 - y0) * s
            q = m.outline(min(y0, max(y, m.low)))
            ref = m.outline(y0)
            # radius by angle: the body's own outline where there is one, never tighter than above
            ang = np.linspace(-math.pi, math.pi, 73)[:-1]
            r = np.interp(ang, q[0], q[1])
            r0 = np.interp(ang, ref[0], ref[1])
            r = np.maximum(r, r0 * (1.0 if s > 0 else 0))
            if not hasattr(self, "_hang_env") or i == 0:
                env = r
            env = np.maximum(env, r)
            zc = q[2] * (1 - s) + ref[2] * s if s < 0.3 else q[2]
            e = env + gap + flare * s ** 0.9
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
            if overlap:  # the left edge lies over the right one
                rr = rr + 0.005 * H.smooth(-u, -0.07, -0.0) * (1 - s)
            R[i] = np.stack([rr * np.sin(t), np.full(cols, y) + wave * np.sin(3 * t + seed) * s, zc + rr * np.cos(t)], 1)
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
        k = follow * H.smooth(s, 0.0, 1.0)
        W[..., n.idx("hips")] = 1 - k
        W[..., n.idx("thigh_L")] = k * left
        W[..., n.idx("thigh_R")] = k * (1 - left)
        return W

    def tunic(self, color, length=0.17, flare=0.02, hem=None, y0=None, follow=0.62, folds=7, seed=2, depth=0.006,
              lining=None, opening=0.03, vent=False):
        """The skirt of a uniform tunic below the belt: one piece, open in front."""
        y0 = float(self.fy(1.045)) if y0 is None else y0
        y1 = y0 - length
        hi = self.hi
        R, A = self.hang(y0, y1, flare=flare, folds=folds, depth=depth, seed=seed, opening=opening, overlap=0.03,
                         rows=9 if hi else 6, cols=52 if hi else 32)
        W = self.thigh_weights(R, A, y0, y1, follow)
        k = len(R) - 2
        self.grid(R, color, inner=lining, W=W, out=(0, y0, 0), ends=(False, True, True, True),
                  colors=(lambda i, j: hem if i >= k else color) if hem else None)
        return R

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
            p[:, 1] = y
            rows.append(p)
            m = float(H.smooth(y, 0.075, 0.15))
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
        self.g.chunks["cloth"][-1]["gear"] = True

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
        G = (R - o) * k + o
        W = np.zeros(R.shape[:2] + (len(self.sk.names),))
        W[..., self.sk.idx("head")] = 1
        self.grid(G[::-1], color, thick=0.006, W=W, out=(0, 1.68, -0.02), edge=strap)
        return R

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

    def coat(self, color, length=0.52, flare=0.09, folds=11, depth=0.022, lining=None, hem=None, seed=4, opening=0.10,
             overlap=0.05, y0=None, back=0.03, side=0.0, front=0.0, vent=True, thick=0.005, edge=None):
        """The skirt of a coat, one piece from the waist to the hem, on six chains of two bones
        (coat_bones() adds them to the skeleton)."""
        y0 = float(self.fy(1.045)) if y0 is None else y0
        y1 = y0 - length
        hi = self.hi
        rows, cols = (17, 72) if hi else (11, 44)
        R, A = self.hang(y0, y1, flare=flare, folds=folds, depth=depth, seed=seed, opening=opening, overlap=overlap,
                         rows=rows, cols=cols, back=back, side=side, front=front, even=0.25)
        n = self.sk
        W = np.zeros((rows, cols, len(n.names)))
        t = np.degrees(np.where(A > math.pi, A - 2 * math.pi, A))
        jy = [float(n.gpos[f"coat_fl{k}"][1]) / self.s for k in (1, 2)]
        y = R[..., 1]
        a = H.smooth(-y, -(jy[0] + 0.045), -(jy[0] - 0.055))          # hips -> first segment
        b = H.smooth(-y, -(jy[1] + 0.07), -(jy[1] - 0.07))            # first -> second
        ang = np.array([g for _, g in self.COAT])
        share = np.zeros((rows, cols, 6))
        for i in range(rows):
            for j in range(cols):
                q = t[i, j]
                left = j < cols / 2
                if abs(q) <= 34.0:  # in front of the front chains: the panel follows its own edge
                    share[i, j, 0 if left else 5] = 1
                elif abs(q) >= 152.0:
                    f = (180.0 - abs(q)) / 28.0 * 0.5 + 0.5  # 1 at the chain, half and half in the middle
                    own, other = (2, 3) if q > 0 else (3, 2)
                    share[i, j, own], share[i, j, other] = f, 1 - f
                else:
                    ks = (0, 1, 2) if q > 0 else (5, 4, 3)
                    ga = [34.0, 92.0, 152.0]
                    k = 0 if abs(q) < 92 else 1
                    f = (abs(q) - ga[k]) / (ga[k + 1] - ga[k])
                    f = f * f * (3 - 2 * f)
                    share[i, j, ks[k]], share[i, j, ks[k + 1]] = 1 - f, f
        W[..., n.idx("hips")] = 1 - a
        for k, (c, _) in enumerate(self.COAT):
            W[..., n.idx(f"coat_{c}1")] = share[..., k] * a * (1 - b)
            W[..., n.idx(f"coat_{c}2")] = share[..., k] * a * b
        kk = rows - 2
        self.grid(R, color, inner=lining, W=W, out=(0, y0, 0), ends=(False, True, True, True), thick=thick, edge=edge,
                  colors=(lambda i, j: hem if i >= kk else color) if hem else None)
        self._coat_grid = (R, A, W)
        return R


def rng_width(seed, k):
    return 0.8 + 0.5 * (((seed * 131 + k * 71) % 97) / 97.0)


def coat_bones(length=0.52, build="man", drop=0.075, r=0.165):
    """Bones for Tailor.coat() (given in the mannequin's space for make_skeleton(extra=...)): six chains of
    two from just below the waist."""
    import people
    y0 = float(people.figure_y(1.045))
    top, mid = y0 - drop, y0 - drop - (length - drop) * 0.5
    out = []
    sh, th = people.BUILDS[build] if isinstance(build, str) else build
    k = th / 0.098
    for c, a in Tailor.COAT:
        t = math.radians(a)
        d = (math.sin(t) * r * k, math.cos(t) * (r - 0.03))
        for i, y in ((1, top), (2, mid)):
            f = 1.0 + 0.10 * (i - 1)
            out.append((f"coat_{c}{i}", "hips" if i == 1 else f"coat_{c}1",
                        (d[0] * f, float(people.mannequin_y(y)), d[1] * f)))
    return out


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
