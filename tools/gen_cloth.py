"""Folds for the clothes of every character, from a cloth simulation.

The clothing layer of the human base (tools/human.py Cloth) is the same mesh on every figure, so one garment
simulated once fits everybody: a jacket and trousers cut longer and wider than the body are hung on a standing
figure and settle under gravity against the skin (projective dynamics: springs along the threads and across them,
bending stiffness, contact with the body). What is left when they come to rest are the folds.

    python3 tools/gen_cloth.py            simulate, then bake

writes tools/data/cloth.npz (the folds as offsets of the mesh) and assets/textures/cloth_folds.png (what is finer
than the mesh: a texture array of normals and wear, see bake()).
"""
import math
import os
import sys
import time

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu

import human as H
import people

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data", "cloth.npz")
TEX = os.path.join(HERE, "..", "assets", "textures", "cloth_folds.png")

# How each garment is cut: extra length along the body and round it per part (upper / lower sleeve, chest /
# belly, thigh / shin), how stiff the cloth is, and the seed of its chance creases.
CUTS = {
    # a woollen uniform: medium folds, stacked at the elbows and above the boots
    "uniform": dict(arm=((0.05, 0.08), (0.14, 0.08)), trunk=((0.022, 0.02), (0.085, 0.035)),
                    leg=((0.07, 0.06), (0.14, 0.07)), stiff=2.0, tether=0.009, boots=True, seed=3),
    # soft worn working clothes: more and smaller folds
    "work": dict(arm=((0.09, 0.09), (0.17, 0.10)), trunk=((0.045, 0.045), (0.11, 0.055)),
                 leg=((0.09, 0.07), (0.17, 0.08)), stiff=1.0, tether=0.009, boots=False, seed=11),
    # heavy coats and leather: few, broad folds
    "heavy": dict(arm=((0.05, 0.08), (0.12, 0.08)), trunk=((0.02, 0.03), (0.06, 0.03)),
                  leg=((0.06, 0.06), (0.12, 0.06)), stiff=6.0, tether=0.006, boots=False, seed=7),
}
KINDS = list(CUTS)  # order of the layers in the texture


STIFF = 900.0    # threads against mass: about 2 % give under the garment's own weight
LOOSE = 1.3      # ease of the cut
BEND = 0.15      # bending against stretching
GRAVITY = 0.6    # only the balance of weight and thread stiffness counts for cloth at rest
SPREAD = 22.0  # degrees the arms are held away from the body while the sleeves settle


def figure():
    J = {n: p for n, _, p in people.joints("man")}
    f = H.Figure(J, muscle=0.4, hand=1.08)
    return f


def spread(P, arm, pivot, back=False):
    """Lifts the arms to the side about the shoulder joints (or puts them back). Vertices follow by their
    share of the arm."""
    out = P.copy()
    for sg in (1.0, -1.0):
        a = np.clip(arm * sg, 0, 1)
        a = a * a * (3 - 2 * a)
        ang = np.radians(SPREAD) * a * sg * (-1 if back else 1)
        c, s = np.cos(ang), np.sin(ang)
        x, y = out[:, 0] - pivot[0] * sg, out[:, 1] - pivot[1]
        on = a > 0
        out[on, 0] = (c * x - s * y)[on] + pivot[0] * sg
        out[on, 1] = (s * x + c * y)[on] + pivot[1]
    return out


class Body:
    """Signed distance to the skin and its direction, from a grid."""

    def __init__(self, S, T, cell=0.006, pad=0.06):
        from scipy.spatial import cKDTree
        from scipy.ndimage import gaussian_filter
        P, Q = S, T
        pts, nrm = [S], [H.tri_normals(S, T)]
        N = nrm[0]
        rng = np.random.default_rng(1)
        for _ in range(12):  # points spread over the triangles
            b = rng.dirichlet((1, 1, 1), len(T))
            pts.append(np.einsum("ij,ijk->ik", b, S[T]))
            nrm.append(np.einsum("ij,ijk->ik", b, N[T]))
        pts, nrm = np.concatenate(pts), np.concatenate(nrm)
        self.lo = S.min(0) - pad
        n = np.ceil((S.max(0) + pad - self.lo) / cell).astype(int) + 1
        self.cell = cell
        g = np.stack(np.meshgrid(*[np.arange(k) for k in n], indexing="ij"), -1).reshape(-1, 3) * cell + self.lo
        d, i = cKDTree(pts).query(g, k=6, workers=4)
        v = g[:, None] - pts[i]
        sd = np.einsum("ijk,ijk->ij", v, nrm[i]).mean(1)
        f = np.where(sd < 0, -1.0, 1.0) * d[:, 0]
        f = gaussian_filter(f.reshape(n), 0.7)
        G = np.stack(np.gradient(f, cell), -1)
        G /= np.maximum(np.linalg.norm(G, axis=-1, keepdims=True), 1e-9)
        self.f, self.G = f.astype(np.float32), G.astype(np.float32)

    def __call__(self, p):
        q = (p - self.lo) / self.cell
        n = np.array(self.f.shape) - 2
        i = np.clip(np.floor(q).astype(np.int64), 0, n)
        w = np.clip(q - i, 0, 1)
        d, g = 0.0, 0.0
        for a in (0, 1):
            for b in (0, 1):
                for c in (0, 1):
                    k = (np.where(a, w[:, 0], 1 - w[:, 0]) * np.where(b, w[:, 1], 1 - w[:, 1])
                         * np.where(c, w[:, 2], 1 - w[:, 2]))
                    ix = (i[:, 0] + a, i[:, 1] + b, i[:, 2] + c)
                    d = d + k * self.f[ix]
                    g = g + k[:, None] * self.G[ix]
        return d, g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)


def subdivide(P, Q, arrays, n):
    for _ in range(n):
        P, Q, arrays = H.refine(P, Q, arrays)
    return P, Q, arrays


class Sim:
    """One garment on the figure at a level of refinement."""

    def __init__(self, cloth, cut, level, body=None, h=1.0 / 24.0):
        self.cut = cut
        c = cloth
        piv = self.pivot = c.fig.J["upperarm_L"]
        fields = [spread(c.S, c.arm, piv), np.stack([c.arm, c.leg, c.t], 1), c.fig.d["V"][c.ids]]
        self.P0, self.Q, (self.S, f, self.B) = subdivide(spread(c.P, c.arm, piv), c.Q, fields, level)
        self.arm, self.leg, self.t = f.T
        self.aa, self.ll = np.abs(self.arm), np.abs(self.leg)
        self.body = body
        self.T = H.quads_to_tris(self.Q)
        self.NS = H.tri_normals(self.S, self.T)
        self.N0 = H.tri_normals(self.P0, self.T)
        n = self.n = len(self.P0)
        Q = self.Q
        E = np.concatenate([Q[:, [0, 1]], Q[:, [1, 2]], Q[:, [2, 3]], Q[:, [3, 0]], Q[:, [0, 2]], Q[:, [1, 3]]])
        self.E = np.unique(np.sort(E, 1), axis=0)
        # threads: longer along the limb and round it than the body
        d = self.P0[self.E[:, 1]] - self.P0[self.E[:, 0]]
        up = d[:, 1]
        rd = np.sqrt(np.maximum((d * d).sum(1) - up * up, 0))
        rnd = np.random.default_rng(cut["seed"] + level)
        w = noise3(self.P0 + rnd.random(3) * 5.0, 0.11, cut["seed"] + 20, 2)
        ex = self._extra() * np.clip(1.0 + 3.2 * (w - 0.5), 0.35, 1.7)[:, None]
        el, ec = ex[self.E].mean(1).T
        self.L0 = np.sqrt((up * (1 + el)) ** 2 + (rd * (1 + ec)) ** 2)
        size = float(np.median(np.sqrt((d * d).sum(1))))
        m = self.m = 1.0
        self.h = h
        ne = len(self.E)
        D = sp.coo_matrix((np.r_[-np.ones(ne), np.ones(ne)], (np.r_[np.arange(ne), np.arange(ne)],
                                                              np.r_[self.E[:, 0], self.E[:, 1]])), shape=(ne, n)).tocsr()
        ke = self.ke = STIFF / (h * h)
        # bending: the change of the surface's curvature; the finer the mesh, the more curvature per fold
        Lb = sp.identity(n) - H.adjacency(self._quad_edges_as_tris(), n)
        kb = self.kb = ke * BEND * cut["stiff"] * (0.0125 / size) ** 2
        self.Lb = Lb.tocsr()
        self.lap0 = self.Lb @ self.P0
        border = H.Cloth._border(self.T, n)
        self.pin = np.full(n, ke * cut["tether"])  # pull back to the cut: many small folds, not one big one
        self.pin[border] = ke * 4
        # the belt holds the cloth at the waist
        y = self.P0[:, 1]
        w = people.figure_y(1.03)
        belt = np.exp(-((y - w) / 0.016) ** 2) * (self.aa < 0.3)
        self.pin += belt * ke * 1.2
        self.goal = self.P0.copy()
        b = belt[:, None]
        self.goal = self.goal * (1 - b) + (self.S + self.NS * 0.004) * b
        # cuffs and the trouser ends in the boots stay gathered
        cuff = H.smooth(self.t, 1.86, 1.93) * (self.aa > 0.5)
        if cut["boots"]:  # tucked in; otherwise only the hem is held
            boot = H.smooth(-y, -people.figure_y(0.36), -people.figure_y(0.30)) * (self.ll > 0.5)
        else:
            boot = H.smooth(self.t, 1.90, 1.97) * (self.ll > 0.5)
        self.pin += np.maximum(cuff, boot) * ke * 1.5
        self.D, self.Dt = D, D.T.tocsr()
        A = sp.diags(np.full(n, m / (h * h)) + self.pin) + ke * (self.Dt @ D) + kb * (self.Lb.T @ self.Lb)
        self.lu = splu(A.tocsc(), permc_spec="MMD_AT_PLUS_A", options=dict(SymmetricMode=True), diag_pivot_thresh=0.0)
        self.kbLt = kb * (self.Lb.T @ self.lap0)

    def _quad_edges_as_tris(self):
        Q = self.Q
        E = np.concatenate([Q[:, [0, 1]], Q[:, [1, 2]], Q[:, [2, 3]], Q[:, [3, 0]]])
        return np.concatenate([E, E[:, :1]], 1)

    def _extra(self):
        c = self.cut
        (a0, a1), (l0, l1), (tt, tb) = c["arm"], c["leg"], c["trunk"]
        t = self.t
        y = self.P0[:, 1]
        lo = H.smooth(t, 0.75, 1.25)[:, None]
        arm = np.array(a0) * (1 - lo) + np.array(a1) * lo
        leg = np.array(l0) * (1 - lo) + np.array(l1) * lo
        k = H.smooth(y, 1.18, 1.32)[:, None]
        trunk = np.array(tb) * (1 - k) + np.array(tt) * k
        a, l = self.aa[:, None], self.ll[:, None]
        return trunk * np.maximum(0, 1 - a - l) + arm * a + leg * l

    def run(self, x, steps, inner=6, gap=0.003, quiet=False):
        v = np.zeros_like(x)
        g = np.array([0.0, -GRAVITY, 0.0]) * self.h * self.h
        M = self.m / (self.h * self.h)
        t0 = time.time()
        for it in range(steps):
            y = x + v * 0.92 + g
            z = y.copy()
            for _ in range(inner):
                d = self.D @ z
                L = np.sqrt((d * d).sum(1))
                p = d * (self.L0 / np.maximum(L, 1e-9))[:, None]
                rhs = M * y + self.ke * (self.Dt @ p) + self.kbLt + self.pin[:, None] * self.goal
                z = self.lu.solve(rhs)
                dist, nrm = self.body(z)
                pen = np.maximum(gap - dist, 0.0)
                on = pen > 0
                z += nrm * pen[:, None]
                # friction: where it lies on the body it does not slide freely
                m = z[on] - x[on]
                mn = np.einsum("ij,ij->i", m, nrm[on])[:, None] * nrm[on]
                z[on] = x[on] + mn + (m - mn) * 0.45
            v = np.clip(z - x, -0.004, 0.004)
            x = z
            if not quiet and it % 25 == 24:
                print(f"   step {it + 1}: moving {np.abs(v).max() * 1000:.2f} mm, folds +-"
                      f"{np.percentile(np.abs(np.einsum('ij,ij->i', x - self.P0, self.N0)), 98) * 1000:.1f} mm, "
                      f"{time.time() - t0:.0f} s", flush=True)
        return x


_stand = None


def stand():
    """The figure the garments hang on: (cut, distance field of the body)."""
    global _stand
    if _stand is None:
        fig = figure()
        cloth = H.Cloth(fig, loose=LOOSE, taut=30)
        _stand = cloth, Body(spread(cloth.S, cloth.arm, fig.J["upperarm_L"]), cloth.T0)
    return _stand


def simulate(name, levels=((1, 45), (2, 36))):
    cut = CUTS[name]
    cloth, body = stand()
    rnd = np.random.default_rng(cut["seed"])
    x = None
    for level, steps in levels:
        t = time.time()
        s = Sim(cloth, cut, level, body)
        print(f"{name}: level {level}, {s.n} points, set up in {time.time() - t:.1f} s", flush=True)
        if x is None:  # chance: a slow random swell to start from
            A = H.adjacency(s.T, s.n)
            w = rnd.normal(size=s.n)
            for _ in range(6):
                w = 0.4 * w + 0.6 * (A @ w)
            w /= np.percentile(np.abs(w), 98)
            x = s.P0 + s.N0 * (0.007 * np.clip(w, -1.5, 1.5) + 0.004)[:, None]
        else:  # carry the coarse folds over
            d = x - old.P0
            q = old.Q
            e = np.concatenate([q[:, [0, 1]], q[:, [1, 2]], q[:, [2, 3]], q[:, [3, 0]]])
            ue = np.unique(np.sort(e, 1), axis=0)
            x = s.P0 + np.concatenate([d, d[q].mean(1), d[ue].mean(1)])
        x = s.run(x, steps)
        old = s
    return s, x


# ---------------------------------------------------------------------------
# what the generator and the shader need
# ---------------------------------------------------------------------------

def results(name):
    """The simulated garment hanging on a figure with its arms down: dict of vertex arrays."""
    s, x = simulate(name)
    P0, X = spread(s.P0, s.arm, s.pivot, True), spread(x, s.arm, s.pivot, True)
    return dict(P0=P0, X=X, Q=s.Q, B=s.B, arm=s.arm, leg=s.leg, t=s.t)


def noise3(P, cell, seed, octaves=3):
    """Smooth noise 0..1 at points P."""
    from scipy.ndimage import map_coordinates
    rng = np.random.default_rng(seed)
    out, amp, tot = 0.0, 1.0, 0.0
    for _ in range(octaves):
        V = rng.random((32, 32, 32)).astype(np.float32)
        out = out + amp * map_coordinates(V, np.moveaxis(P / cell, -1, 0), order=1, mode="grid-wrap")
        tot += amp
        amp *= 0.55
        cell *= 0.5
    return out / tot


def smooth_field(A, f, n):
    for _ in range(n):
        f = 0.5 * f + 0.5 * (A @ f)
    return f


def comb(P0, X, T, least=0.4, rounds=80):
    """Where cloth was crushed onto itself (between the legs, in the armpits) its surface lies the wrong way
    round, which shades as jagged marks: there the folds are eased until all of it faces outwards again."""
    A = H.adjacency(T, len(P0))
    n0, d = H.tri_normals(P0, T), X - P0
    for _ in range(rounds):
        bad = np.einsum("ij,ij->i", H.tri_normals(P0 + d, T), n0) < least
        if not bad.any():
            break
        w = np.clip(3.0 * smooth_field(A, bad.astype(float), 4), 0.0, 1.0)[:, None]
        d = (1.0 - w) * d + w * (A @ d)
    return P0 + d


def reach(g, panel, B, arm, leg, T, rows=6):
    """The vertices a panel is baked from: its own triangles and some rows round them, as long as they do not run
    back over the panel."""
    share = np.stack([g.weight(p, arm, leg)[T].mean(1) for p in g.NAMES], 1)
    mine = share.argmax(1) == g.NAMES.index(panel)
    th, v = g.coords(panel, B)
    a, b = th[T], v[T]
    a = a - np.round(a - a[:, :1])
    turn = (a[:, 1] - a[:, 0]) * (b[:, 2] - b[:, 0]) - (a[:, 2] - a[:, 0]) * (b[:, 1] - b[:, 0])
    right = turn * np.sign(np.median(turn[mine])) > 0
    on = np.zeros(len(B), bool)
    on[T[mine & right]] = True
    for _ in range(rows):
        on[T[on[T].any(1) & right]] = True
    return np.nonzero(on)[0]


def bake(name, r):
    """The two layers of a garment kind: (folds: change of the normal in the rest pose, cavity),
    (dirt, wear, seams, -)."""
    from scipy.interpolate import LinearNDInterpolator
    from scipy.ndimage import gaussian_filter
    g = H.garment()
    W, Hh = g.SIZE
    P0, X, Q, B, arm, leg, t = [r[k] for k in ("P0", "X", "Q", "B", "arm", "leg", "t")]
    T = H.quads_to_tris(Q)
    n = len(P0)
    X = comb(P0, X, T)
    n0, n1 = H.tri_normals(P0, T), H.tri_normals(X, T)
    A = H.adjacency(T, n)
    h = np.einsum("ij,ij->i", X - P0, n0)
    relief = (h - smooth_field(A, h, 40)) * 1000.0  # mm above its surroundings
    fine = (h - smooth_field(A, h, 8)) * 1000.0
    farm, fleg = smooth_field(A, arm, 6), smooth_field(A, leg, 6)
    vals = np.concatenate([n1 - n0, n0, P0, B, np.stack([relief, fine, farm, fleg, t], 1)], 1)
    folds = np.zeros((Hh, W, 4), np.float32)
    folds[..., 3] = 1.0
    wear = np.zeros((Hh, W, 4), np.float32)
    seed = CUTS[name]["seed"]
    for panel in g.NAMES:
        m = reach(g, panel, B, arm, leg, T)
        th, v = g.coords(panel, B[m])
        lo, hi = g.range[panel]
        ok = (v > lo - 0.03) & (v < hi + 0.03)
        m, th, v = m[ok], th[ok], v[ok]
        pts, idx = [], []
        for k in (-1, 0, 1):
            on = np.abs(th + k) < 0.5 + g.MARGIN + 0.03
            pts.append(np.stack([th[on] + k, v[on]], 1))
            idx.append(m[on])
        pts, idx = np.concatenate(pts), np.concatenate(idx)
        (x0, y0, x1, y1), _ = g.PANELS[panel]
        c0, c1, r0, r1 = int(x0 * W) - 3, int(x1 * W) + 3, int(y0 * Hh) - 3, int(y1 * Hh) + 3
        uu, vv = np.meshgrid((np.arange(c0, c1) + 0.5) / W, (np.arange(r0, r1) + 0.5) / Hh)
        span = 1.0 + 2 * g.MARGIN
        TH = (uu - x0) / (x1 - x0) * span - 0.5 - g.MARGIN
        VV = lo + (vv - y0) / (y1 - y0) * (hi - lo)
        k = np.array([0.6, 1.0])  # a turn against a metre: about the panel's real proportions
        F = LinearNDInterpolator(pts * k, vals[idx])(TH * k[0], VV * k[1])
        hole = np.isnan(F[..., 0])
        F[hole] = 0.0
        dn, N, P, Bp = F[..., 0:3], F[..., 3:6], F[..., 6:9], F[..., 9:12]
        rel, fin, fa, fl, tt = [F[..., i] for i in range(12, 17)]
        # tangents of the panel in space, for the reliefs added below
        Tu, Tv = np.gradient(P, axis=1), np.gradient(P, axis=0)
        lu, lv = np.maximum((Tu ** 2).sum(-1), 1e-10), np.maximum((Tv ** 2).sum(-1), 1e-10)
        mu, mv = np.sqrt(lu), np.sqrt(lv)  # metres per pixel

        def emboss(height):
            gu, gv = np.gradient(height, axis=1), np.gradient(height, axis=0)
            return -(gu / lu)[..., None] * Tu - (gv / lv)[..., None] * Tv

        def line(f, at, per_u=None):
            """Distance (m) to the line f = at."""
            gu, gv = np.gradient(f, axis=1) / mu, np.gradient(f, axis=0) / mv
            return np.abs(f - at) / np.maximum(np.hypot(gu, gv), 1e-3)
        turn = lambda a: np.abs((TH - a + 0.5) % 1.0 - 0.5) * (mu / np.maximum(np.gradient(TH, axis=1), 1e-9))
        seams = []
        limb = np.maximum(np.abs(fa), np.abs(fl))
        by = Bp[..., 1]
        if panel == "trunk":
            belt = 0.115  # height of the waist on the base
            up = by > belt - 0.02
            seams += [np.where(np.abs(fa) < 0.62, turn(0.25), 9), np.where(np.abs(fa) < 0.62, turn(-0.25), 9)]
            seams += [line(np.abs(fa), 0.5)]
            seams += [np.where(up, 9, turn(0.0)), np.where(up, 9, turn(0.5))]
            seams += [line(by, belt)]
            back = np.abs(np.abs(TH) - 0.5) < 0.2
            seams += [np.where(back, line(VV, lo + 0.17), 9)]  # yoke over the shoulder blades
        elif panel.startswith("arm"):
            seams += [turn(0.5), line(np.abs(fa), 0.5), line(tt, 1.84)]
        else:
            seams += [turn(0.25), turn(-0.25), line(tt, 1.93)]
        d = np.min(seams, 0)
        d[hole] = 9
        groove = np.exp(-(d / 0.0016) ** 2)
        welt = np.exp(-((d - 0.0055) / 0.003) ** 2)
        stitch = np.exp(-((d - 0.0075) / 0.0011) ** 2)
        fray = noise3(Bp, 0.03, seed + 1)
        relief2 = 0.0011 * (0.55 * welt - groove)
        # tiny creases between the folds, and puckers along the seams
        nz = noise3(Bp * np.array([1.0, 1.7, 1.0]), 0.022, seed + 2, 3) - 0.5
        pk = noise3(Bp, 0.014, seed + 3, 2) - 0.5
        relief2 += 0.0035 * nz * (0.5 + 0.5 * np.clip(np.abs(rel) / 3, 0, 1)) + 0.0025 * pk * np.exp(-(d / 0.014) ** 2)
        if name == "heavy":
            relief2 *= 0.6
        dn = dn + emboss(gaussian_filter(relief2, 0.6))
        deep = np.maximum(-(rel + 1.5 * fin), 0)
        cav = 1.0 - 0.68 * (1 - np.exp(-deep / 7.0))
        # where cloth gets dirty and where it wears thin
        dust = noise3(Bp, 0.16, seed + 4, 4)
        spot = noise3(Bp, 0.05, seed + 5, 4)
        front = np.cos(TH * 2 * math.pi)
        bump = lambda q, c, s: np.exp(-((q - c) / s) ** 2)
        if panel == "trunk":
            dirt = 0.22 * H.smooth(-by, -0.16, 0.12) + 0.10
            worn = 0.35 * bump(by, 0.0, 0.10) * (front < -0.2) + 0.45 * bump(np.abs(fa), 0.4, 0.3) * H.smooth(by, 0.3, 0.42) + 0.12
        elif panel.startswith("arm"):
            dirt = 0.12 + 0.35 * bump(tt, 1.05, 0.25) + 0.5 * H.smooth(tt, 1.45, 1.9)
            worn = 0.15 + 0.6 * bump(tt, 1.02, 0.22) + 0.45 * H.smooth(tt, 1.6, 1.9)
        else:
            dirt = 0.12 + 0.55 * bump(tt, 0.98, 0.16) * np.clip(front, 0, 1) + 0.85 * H.smooth(tt, 1.05, 1.9)
            worn = 0.12 + 0.75 * bump(tt, 0.96, 0.17) * np.clip(front + 0.15, 0, 1) + 0.35 * bump(tt, 0.3, 0.3) * np.clip(front, 0, 1)
        dirt = np.clip(dirt * (0.35 + 1.5 * dust) + 0.55 * H.smooth(spot, 0.60, 0.70) * (0.35 + dirt)
                       + 0.25 * (1 - cav) * (0.4 + dirt) - 0.12, 0, 1)
        ridge = 1 - np.exp(-np.maximum(rel + 1.2 * fin, 0) / 5.0)
        worn = np.clip(worn * (0.35 + 0.75 * ridge) * (0.5 + dust) + 0.35 * welt * fray * (0.4 + worn) + 0.18 * ridge, 0, 1)
        seam = np.clip(groove * 0.9 + 0.45 * stitch * H.smooth(np.abs(((TH * 600 + VV * 260) % 1.0) - 0.5), 0.12, 0.3), 0, 1)
        keep = ~hole
        sub = folds[r0:r1, c0:c1]
        sub[keep] = np.concatenate([np.clip(dn, -1, 1) * 0.5 + 0.5, cav[..., None]], -1)[keep]
        sub[hole] = (0.5, 0.5, 0.5, 1.0)
        sub = wear[r0:r1, c0:c1]
        sub[keep] = np.stack([dirt, worn, seam, np.ones_like(dirt)], -1)[keep]
    empty = folds[..., 0] == 0
    folds[empty] = (0.5, 0.5, 0.5, 1.0)
    wear[..., 3] = 1.0
    to8 = lambda im: (np.clip(im, 0, 1) * 255 + 0.5).astype(np.uint8)
    return to8(folds), to8(wear)


def pack(name, r):
    """The folds as offsets of the mesh, at the base's own vertices and refined once."""
    P0, X, Q = r["P0"], r["X"], r["Q"]
    d = X - P0
    A = H.adjacency(H.quads_to_tris(Q), len(P0))
    n0 = len(np.unique(H.data()["quads_tights"]))
    n1 = n0 + len(H.data()["quads_tights"]) + _edges(H.data()["quads_tights"])
    fine, coarse = smooth_field(A, d, 3)[:n1], smooth_field(A, d, 14)[:n0]
    q = lambda a: np.round(a * 20000).astype(np.int16)  # 0.05 mm
    return {f"{name}_fine": q(fine), f"{name}_coarse": q(coarse)}


def _edges(Q):
    Q = Q.astype(np.int64)
    E = np.concatenate([Q[:, [0, 1]], Q[:, [1, 2]], Q[:, [2, 3]], Q[:, [3, 0]]])
    return len(np.unique(np.sort(E, 1), axis=0))


def one(name):
    keep = os.environ.get("CLOTH_CACHE")  # a folder: keeps the simulations while the bake is being worked on
    path = keep and os.path.join(keep, f"cloth_{name}.npz")
    if path and os.path.exists(path):
        r = dict(np.load(path))
    else:
        r = results(name)
        if path:
            np.savez(path, **r)
    a, b = bake(name, r)
    return name, a, b, pack(name, r)


if __name__ == "__main__":
    from multiprocessing import Pool
    from PIL import Image
    if not os.environ.get("CLOTH_CACHE"):
        stand()  # shared by the three processes
    with Pool(3) as pool:
        res = {r[0]: r for r in pool.imap_unordered(one, KINDS)}
    layers, data = [], {}
    for k in KINDS:
        _, a, b, p = res[k]
        layers += [a, b]
        data.update(p)
    Image.fromarray(np.concatenate(layers), "RGBA").save(TEX, optimize=True)
    np.savez_compressed(OUT, **data)
    print("wrote", os.path.getsize(TEX) // 1024, "KB texture,", os.path.getsize(OUT) // 1024, "KB offsets")
