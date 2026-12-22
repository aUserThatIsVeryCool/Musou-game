"""Hair for the characters, built from combed locks (Body.hair() returns the comb).

    h = b.hair("hair_red")                      # colours: hair_red, hair_red_hi, hair_red_lo
    h.cap()                                     # a dark shell over the scalp, so no skin shows through
    h.gather((180, 33), 44, ...)                # locks combed from the hairline to a tie (ponytail, bun)
    h.crop(...), h.fall(...), h.tail(...), h.beard(...)

Directions on the head are (azimuth, elevation) in degrees from a point in the middle of the skull: azimuth 0 is
the front, + the wearer's left, 180 the back; elevation 90 the crown. Heights h are metres above the scalp.
Everything is modelled on the head before it is drawn larger (as hats are) and moves with the head bone, or with
the bones of a chain ("hair_1", "hair_2": glb.SPRINGS makes them swing). The hairline is the one painted on the
face (faces.Face.hairline), so Body.face() has to come first."""
import math

import numpy as np

import glb
import human as H


def rad(a):
    return np.radians(a)


def direction(az, el):
    az, el = np.broadcast_arrays(rad(np.asarray(az, float)), rad(np.asarray(el, float)))
    return np.stack([np.sin(az) * np.cos(el), np.sin(el), np.cos(az) * np.cos(el)], -1)


def angles(d):
    """(azimuth, elevation) of directions."""
    d = np.atleast_2d(d)
    return np.degrees(np.arctan2(d[:, 0], d[:, 2])), np.degrees(np.arcsin(np.clip(d[:, 1], -1, 1)))


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def slerp(a, b, t):
    """Great circle from direction a to direction b."""
    a, b = unit(a), unit(b)
    w = math.acos(max(-1.0, min(1.0, float(a @ b))))
    t = np.asarray(t, float)[:, None]
    if w < 1e-5:
        return np.repeat(a[None], len(t), 0)
    return unit((np.sin((1 - t) * w) * a + np.sin(t * w) * b) / math.sin(w))


class Skull:
    """The head without its ears as distances from a point inside it."""

    def __init__(self, P, T, centre):
        from scipy.spatial import cKDTree
        self.c = np.asarray(centre, float)
        b = np.array([(i, j, 4 - i - j) for i in range(5) for j in range(5 - i)], float) / 4
        X = np.einsum("kb,tbc->tkc", b, P[T]).reshape(-1, 3) - self.c
        r = np.linalg.norm(X, axis=1)
        d = X / r[:, None]
        # one value per direction: the outermost surface
        self.dirs = direction(*np.meshgrid(np.arange(-180, 180, 4.0), np.arange(-80, 91, 4.0))).reshape(-1, 3)
        near = cKDTree(d).query_ball_point(self.dirs, 0.05)
        R = np.array([np.quantile(r[i], 0.8) if len(i) else np.nan for i in near])
        ok = np.isfinite(R)
        t2 = cKDTree(self.dirs[ok])
        R[~ok] = R[ok][t2.query(self.dirs[~ok])[1]] if (~ok).any() else R[~ok]
        self.R = R
        self.tree = cKDTree(self.dirs)

    def r(self, d):
        d = np.atleast_2d(d)
        q, i = self.tree.query(d, k=5)
        w = 1.0 / np.maximum(q, 0.004) ** 2
        return (self.R[i] * w).sum(1) / w.sum(1)

    def at(self, d, h=0.0):
        d = np.atleast_2d(d)
        return self.c + d * (self.r(d) + h)[:, None]

    def height(self, p):
        """How far points are above the scalp."""
        v = np.atleast_2d(p) - self.c
        r = np.linalg.norm(v, axis=1)
        return r - self.r(v / r[:, None])


class Hair:
    # elevation of the hairline by azimuth for heads without a painted face
    HAIRLINE = [(0, 35), (22, 34), (40, 25), (50, 18), (58, 8), (65, 0), (72, -8), (82, -10), (92, 2), (106, -6), (120, -24), (138, -34), (180, -38)]

    def __init__(self, body, color, hi=None, lo=None, seed=1, joint="head"):
        self.b = body
        pal = glb.PALETTE
        self.color = color
        self.hi = hi or (color + "_hi" if color + "_hi" in pal else color)
        self.lo = lo or (color + "_lo" if color + "_lo" in pal else color)
        self.rng = np.random.default_rng(seed)
        fig, k = body.fig, body.head_k
        self.o = np.array([0.0, fig.J["head"][1], 0.0])
        P = (fig.P - self.o) / k + self.o
        T = fig.tris("head", 1)
        T = T[~fig.d["ear"][T].any(1) & ~fig.d["inner"][T].any(1)]
        eye = P[np.unique(fig.d["quads_eye_l"])]
        self.ex = float((eye[:, 0].min() + eye[:, 0].max()) / 2)
        self.ey = float((eye[:, 1].min() + eye[:, 1].max()) / 2)
        low = P[T][:, :, 1].min(1)
        T = T[low > self.ey - np.where(P[T][:, :, 2].mean(1) > 0.0, 0.13, 0.092)]  # without the neck
        self.skull = Skull(P, T, (0.0, self.ey + 0.022, -0.008))
        self.joint = joint
        self.press = None   # press(d) -> greatest height of the hair in direction d (under a band or a hat)
        self.fine = body.hi
        self.count = 0
        f = getattr(body, "face_paint", None)
        self.face = f
        az = np.arange(0.0, 181.0, 4.0)
        if f is None:
            el = np.interp(az, *zip(*self.HAIRLINE))
        else:
            el = []
            for a in az:
                lo_, hi_ = -60.0, 80.0
                for _ in range(20):
                    m = (lo_ + hi_) / 2
                    q = (self.skull.at(direction(a, m))[0] - self.o) * k + self.o
                    ang = math.degrees(abs(math.atan2(q[0], q[2] - f.zc)))
                    lo_, hi_ = (m, hi_) if q[1] < f.ey + float(f.hairline(ang)) else (lo_, m)
                el.append(max(m, -47.0))
        self._line = (az, np.array(el))
        self.chin = self.ey - (0.105 if f is None else (f.ey - f.cy) / k)
        # the neck, for hair that falls past it
        v = fig.P[np.unique(fig.tris("head", 1))]
        v = v[(v[:, 1] < fig.J["head"][1] - 0.01) & (v[:, 1] > fig.J["head"][1] - 0.05)]
        self.neck_r = float(np.quantile(np.abs(v[:, 0]), 0.9)) if len(v) else 0.06
        self.neck_z = float(v[:, 2].mean()) if len(v) else -0.01

    # -- output ----------------------------------------------------------------------------------------------
    def place(self, P):
        """Head space -> the finished figure."""
        return (np.asarray(P, float) - self.o) * self.b.head_k + self.o

    def _emit(self, P, N, T, color, W=None):
        b = self.b
        G = self.place(P)
        t = T.reshape(-1)
        if W is None:
            w = np.zeros((1, len(b.sk.names)))
            w[0, b.sk.idx(self.joint)] = 1
            W = np.repeat(w, len(t), 0)
        else:
            W = W[t]
        b.g.add_mesh("cloth", G[t] * b.s, N[t], glb.pal_uv(color), W)
        self.count += len(T)

    def _orient(self, P, N, T):
        f = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
        bad = np.einsum("ij,ij->i", f, N[T].sum(1)) < 0
        T[bad] = T[bad][:, ::-1]
        return T[np.linalg.norm(f, axis=1) > 1e-10]

    def lock(self, pts, width, color=None, out=None, bulge=0.32, across=3, thick=0.0, soft=0.5, roll=0.0, taper=(0.55, 1.0, 0.0),
             W=None, cupped=True):
        """One lock along pts (n, 3): a ribbon as wide as `width` (a number, or one per point) with a rounded back.
        out: which way is up, per point (default: away from the head). taper: width at the root, its widest and
        at the tip (as shares). thick > 0 closes it below (hanging locks are seen from both sides). soft: how
        much its light follows the head instead of the single lock. roll: turned about its length (radians)."""
        pts = np.asarray(pts, float)
        n = len(pts)
        if n < 2:
            return
        tn = unit(np.gradient(pts, axis=0))
        up = unit(pts - self.skull.c) if out is None else unit(np.broadcast_to(np.asarray(out, float), (n, 3)))
        side = unit(np.cross(tn, up))
        nn = unit(np.cross(side, tn))
        if roll:
            c, s_ = math.cos(roll), math.sin(roll)
            side, nn = side * c + nn * s_, nn * c - side * s_
        t = np.linspace(0, 1, n)
        a, m, e = taper
        w = np.where(t < 0.3, a + (m - a) * np.sin(np.minimum(t, 0.3) / 0.3 * math.pi / 2),
                     m + (e - m) * (np.maximum(t - 0.3, 0) / 0.7) ** 1.7) * np.asarray(width, float)
        u = np.linspace(-1, 1, across)
        prof = (1 - u ** 2)   # rounded back: the middle stands out, the edges lie on the hair below
        R = pts[:, None] + side[:, None] * (u[None, :, None] * w[:, None, None] / 2) + nn[:, None] * (
            (prof[None, :, None] - (0.6 if cupped else 0.0)) * w[:, None, None] * bulge)
        G = unit(nn[:, None] + side[:, None] * (u[None, :, None] * 1.1))
        G = unit(G * (1 - soft) + unit(R - self.skull.c) * soft) if soft else G
        cols = across
        P, N = [R.reshape(-1, 3)], [G.reshape(-1, 3)]
        i, j = np.meshgrid(np.arange(n - 1), np.arange(cols - 1), indexing="ij")
        q = (i * cols + j).reshape(-1)
        T = np.concatenate([np.stack([q, q + 1, q + cols + 1], 1), np.stack([q, q + cols + 1, q + cols], 1)])
        if thick > 0:
            o = len(P[0])
            low = R - nn[:, None] * (thick * np.minimum(1, (w / max(float(np.max(width)), 1e-6)) * 1.5)[:, None, None] * (0.35 + 0.65 * prof[None, :, None]))
            P.append(low.reshape(-1, 3))
            N.append(unit(-nn[:, None] + side[:, None] * (u[None, :, None] * 1.1)).reshape(-1, 3))
            T = np.concatenate([T, T[:, ::-1] + o])
        P, N = np.concatenate(P), np.concatenate(N)
        T = self._orient(P, N, T)
        if W is not None:
            W = np.repeat(np.asarray(W, float), cols, 0)
            W = np.concatenate([W, W]) if thick > 0 else W
        self._emit(P, N, T, color or self.pick(), W)

    def pick(self, hi=0.20, lo=0.24):
        q = self.rng.random()
        return self.hi if q < hi else self.lo if q < hi + lo else self.color

    # -- where hair grows -----------------------------------------------------------------------------------------
    def line(self, az):
        """Elevation of the hairline."""
        a = np.abs((np.asarray(az, float) + 180) % 360 - 180)
        return np.interp(a, *self._line)

    def limit(self, d, h):
        """Heights after a band or hat has pressed the hair down."""
        return h if self.press is None else np.minimum(h, self.press(np.atleast_2d(d)))

    def cap(self, h=0.007, color=None, edge=0.0004, top=90.0, rows=9, cols=44, rough=0.0012, rise=0.0):
        """A shell over the scalp that thins out towards the hairline (rise: starts so many degrees above it)."""
        az = np.linspace(-180, 180, cols + 1)
        R = []
        lo = self.line(az) + rise
        for i in range(rows + 1):
            t = i / rows
            el = lo + (top - lo) * t
            d = direction(az, el)
            hh = edge + (h - edge) * min(1.0, t * 3.2) ** 0.7 + rough * np.sin(rad(az * 7.0) + i * 2.1) * min(1, t * 3)
            hh = np.maximum(self.limit(d, hh), 0.0004)
            q = self.skull.at(d, hh)
            q[-1] = q[0]
            R.append(q)
        R = np.array(R)
        c = cols + 1
        i, j = np.meshgrid(np.arange(rows), np.arange(cols), indexing="ij")
        q = (i * c + j).reshape(-1)
        T = np.concatenate([np.stack([q, q + 1, q + c + 1], 1), np.stack([q, q + c + 1, q + c], 1)])
        P = R.reshape(-1, 3)
        N = unit(P - self.skull.c)
        self._emit(P, N, self._orient(P, N, T), color or self.lo)

    # -- a band or a hat on it --------------------------------------------------------------------------------------
    def belt(self, y0, slope):
        """Elevations (by azimuth) of a line round the head: y0 above the eyes in front, y0 + slope at the back."""
        az = np.arange(-180.0, 181.0, 6.0)
        y = self.ey + y0 + slope * (1 - np.cos(rad(az))) / 2
        lo, hi = np.full(len(az), -70.0), np.full(len(az), 89.0)
        for _ in range(22):
            m = (lo + hi) / 2
            low = self.skull.at(direction(az, m), 0.01)[:, 1] < y
            lo, hi = np.where(low, m, lo), np.where(low, hi, m)
        return az, (lo + hi) / 2

    def under(self, line, width, h, ease=0.016, over=0.05):
        """Presses the hair down under a band lying along `line` (Hair.belt): no higher than h there."""
        def press(d):
            a, e = angles(d)
            dy = np.abs(e - np.interp(a, *line)) * math.pi / 180 * 0.105 - width / 2
            return h + (over - h) * H.smooth(dy, 0.001, ease)
        self.press = press

    def band(self, line, width, color, h=0.018, thick=0.004, cols=44, sag=0.0015):
        """A cloth band tied round the head over the hair, along `line`."""
        az = np.linspace(-180, 180, cols + 1)[:-1]
        el = np.interp(az, *line)
        rows = []
        for dv, hh in ((-0.5, h - 0.006), (-0.47, h + thick * 0.5), (-0.25, h + thick), (0.0, h + thick - sag), (0.25, h + thick),
                       (0.47, h + thick * 0.5), (0.5, h - 0.006)):
            w = width * (1 + 0.10 * np.sin(rad(az * 3 + 40)) + 0.06 * np.sin(rad(az * 7)))
            rows.append(self.skull.at(direction(az, el + np.degrees(dv * w / 0.105)), hh))
        R = np.array(rows)
        W = np.zeros(R.shape[:2] + (len(self.b.sk.names),))
        W[..., self.b.sk.idx("head")] = 1
        self.b.grid(self.place(R)[::-1], color, thick=0.0, closed=True, W=W, out=self.place(self.skull.c), inner=False)
        return R

    # -- ways to wear it ---------------------------------------------------------------------------------------------
    def path(self, d0, d1, n=7, h=(0.002, 0.014, 0.010), wave=0.0, phase=0.0, bend=0.0):
        """Points of a lock combed over the head from one direction to another; h: its height at the root, on the
        way and at the end; bend: sideways bow (degrees)."""
        t = np.linspace(0, 1, n)
        d = slerp(d0, d1, t)
        if bend or wave:
            side = unit(np.cross(unit(d0), unit(d1)))
            d = unit(d + side * (math.radians(bend) * np.sin(math.pi * t) + wave * np.sin(6.0 * t + phase))[:, None])
        hh = np.interp(t, [0, 0.12, 0.35, 1.0], [h[0], h[0] * 0.45 + h[1] * 0.55, h[1], h[2]])
        return self.skull.at(d, np.maximum(self.limit(d, hh), 0.0008))

    def gather(self, tie, count, h=(0.0005, 0.011, 0.014), fill=1.6, start=(0.0, 0.0), n=9, bend=3.0, skip=None, wave=0.0,
               soft=0.5, across=3, colors=None, stop=0.96, bulge=0.26):
        """Hair combed tight from the whole hairline to a tie at (azimuth, elevation). count: locks round the tie;
        fill: how much they overlap; start: how far above the hairline they begin (from, to) in degrees; skip(az):
        True where none begins."""
        g = self.rng
        t0 = unit(direction(*tie))
        e1 = unit(np.cross(t0, [0.0, 1.0, 0.0]))
        e2 = np.cross(e1, t0)
        off = g.uniform(0, 1)
        s = np.radians(np.arange(4.0, 172.0, 1.5))
        for i in range(count):
            a = 2 * math.pi * (i + off + g.normal(0, 0.12)) / count
            v = e1 * math.cos(a) + e2 * math.sin(a)
            d = np.outer(np.cos(s), t0) + np.outer(np.sin(s), v)
            az, el = angles(d)
            low = np.nonzero(el < self.line(az))[0]
            if not len(low) or low[0] < 4:
                continue
            k = low[0]
            back = int(g.uniform(*start) / 1.5)
            k = max(3, k - back)
            if skip and skip(float(az[k])):
                continue
            p = self.path(d[k], slerp(d[k], t0, [stop])[0], n, (h[0], h[1] * g.uniform(0.85, 1.25), h[2]), wave, g.uniform(0, 6), g.normal(0, bend))
            dist = s[k] * (1 - np.linspace(0, stop, n))
            w = np.maximum(2 * math.pi / count * 0.105 * np.sin(np.minimum(dist, 2.2)) * fill, 0.007) * g.uniform(0.85, 1.2)
            self.lock(p, w, colors, soft=soft, across=across, roll=g.normal(0, 0.10), taper=(0.35, 1.0, 1.0), bulge=bulge)

    def fall(self, p, v, length, n=7, weight=2.2, clear=0.006, wave=0.0, phase=0.0, sway=(0, 0, 0), curl=0.0):
        """Points of a lock that leaves p in direction v and falls under its own weight, staying outside the
        head and the neck. curl: turns in (+) or out (-) at the end."""
        q = np.asarray(p, float)
        v = unit(v)
        step = length / (n - 1)
        out = [q]
        for i in range(1, n):
            pull = np.array([0, -1.0, 0]) * weight * step * 9 + np.asarray(sway) * step * 9
            if curl:
                inward = -unit(np.array([q[0], 0.0, q[2] + 0.01]))
                pull = pull + inward * curl * (i / (n - 1)) ** 2 * step * 60
            v = unit(v + pull)
            q = q + v * step
            if q[1] > self.chin + 0.01:
                h = float(self.skull.height(q)[0])
                if h < clear:
                    q = q + unit(q - self.skull.c) * (clear - h)
            else:
                r = np.array([q[0], 0.0, q[2] - self.neck_z])
                rr = float(np.linalg.norm(r))
                if rr < self.neck_r + clear:  # gently, or the lock gets a kink
                    q = q + r / max(rr, 1e-6) * min(self.neck_r + clear - rr, 0.35 * step)
            out.append(q)
        out = np.array(out)
        if wave:
            t = np.linspace(0, 1, n)
            up = unit(out - self.skull.c)
            side = unit(np.cross(unit(np.gradient(out, axis=0)), up))
            out = out + side * (wave * np.sin(7 * t + phase) * t)[:, None]
        return out

    def spread(self, count, low=None, top=90.0, rise=0.0):
        """`count` points spread evenly over the hairy scalp: [(azimuth, elevation)], lowest first."""
        out = []
        golden = math.pi * (3 - math.sqrt(5))
        N = int(count * 2.4)
        for i in range(N):
            y = 1 - 1.75 * (i + 0.5) / N
            el = math.degrees(math.asin(max(-1, min(1, y))))
            az = (math.degrees(i * golden) + 180) % 360 - 180
            if float(self.line(az)) + rise - 1.0 < el <= top and (low is None or el > low(az)):
                out.append((az, el))
        return sorted(out, key=lambda q: q[1])

    def crop(self, count=150, length=0.030, h=0.010, flow=None, width=0.017, lift=0.5, n=4, keep=None, colors=None, soft=0.55,
             rough=1.0, bulge=0.26, tip=0.0, high=None, rise=0.0):
        """Short hair: tufts all over the scalp, lying the way flow(az, el) -> (to the wearer's left, up) says.
        length, h and width may be functions of (az, el). keep(az, el): False where nothing grows (shaved sides,
        under a hat). lift: how far the tips stand off (as a share of h)."""
        g = self.rng
        val = lambda f, a, e: f(a, e) if callable(f) else f
        flow = flow or (lambda a, e: (0.0, -1.0))
        for az, el in self.spread(count, rise=rise):
            if keep is not None and not keep(az, el):
                continue
            az += g.normal(0, 2.5) * rough
            fa, fe = flow(az, el)
            d = direction(az, el)
            e1 = np.array([math.cos(math.radians(az)), 0.0, -math.sin(math.radians(az))])
            e2 = np.cross(d, e1)
            e2 = e2 if e2[1] > 0 else -e2
            v = unit(e1 * fa + e2 * fe + (e1 * g.normal(0, 0.20) + e2 * g.normal(0, 0.12)) * rough)
            L = val(length, az, el) * g.uniform(0.8, 1.2)
            hh = val(h, az, el) * g.uniform(0.85, 1.15)
            t = np.linspace(0, 1, n)
            r = float(self.skull.r(d)[0])
            dd = unit(d * np.cos(t * L / r)[:, None] + v * np.sin(t * L / r)[:, None])
            H_ = np.interp(t, [0, 0.4, 1], [0.0006, hh, hh * (0.4 + lift)])
            H_ = np.maximum(self.limit(dd, H_), 0.0008)
            self.lock(self.skull.at(dd, H_), val(width, az, el) * g.uniform(0.85, 1.2), colors(az, el) if callable(colors) else colors, soft=soft,
                      bulge=bulge, taper=(0.75, 1.0, tip), roll=g.normal(0, 0.12) * rough)

    def tail(self, line, radius, count=22, width=0.030, bones=None, seed=5, color=None, twist=0.9, thick=0.006, n=12, loose=1.0, ragged=0.22):
        """A bundle of long locks along a centre line [(x, y, z) ...] with a radius per point: a ponytail or a plait.
        bones: [(name, share of the length where it takes over)]."""
        g = np.random.default_rng(seed)
        line = np.asarray(line, float)
        s = np.linspace(0, 1, len(line))
        t = np.linspace(0, 1, n)
        from scipy.interpolate import PchipInterpolator
        C = PchipInterpolator(s, line)(t)
        Rr = PchipInterpolator(s, np.asarray(radius, float))(t)
        tn = unit(np.gradient(C, axis=0))
        side = unit(np.cross(tn, np.array([1.0, 0, 0]) + 1e-6))
        for i in range(1, n):  # carried along without twisting
            side[i] = unit(side[i - 1] - tn[i] * float(side[i - 1] @ tn[i]))
        other = np.cross(tn, side)
        for i in range(count):
            a0 = 2 * math.pi * i / count + g.normal(0, 0.15)
            ring = 1.0 if i % 3 else 0.55
            end = 1.0 - g.uniform(0, ragged)
            tt = t * end
            m = lambda A: np.stack([np.interp(tt, t, A[:, q]) for q in range(3)], 1)
            c, sd, ot = m(C), m(side), m(other)
            r = np.interp(tt, t, Rr) * ring * (0.86 + 0.1 * np.sin(tt * 9 + i)) * (1 + 0.25 * loose * np.sin(math.pi * tt) * g.uniform(-0.3, 1))
            a = a0 + twist * tt + 0.10 * np.sin(tt * 7 + i * 1.7) * loose
            o = sd * np.cos(a)[:, None] + ot * np.sin(a)[:, None]
            W = None
            if bones:
                W = np.zeros((n, len(self.b.sk.names)))
                left = np.ones(n)
                for name, at in bones[::-1]:
                    k = H.smooth(tt, at - 0.10, at + 0.16) if at > 0 else np.ones(n)
                    W[:, self.b.sk.idx(name)] = left * k
                    left = left * (1 - k)
                W[:, self.b.sk.idx(self.joint)] += left
            self.lock(c + o * r[:, None], width * g.uniform(0.8, 1.25), color, out=o, thick=thick, soft=0.0, bulge=0.30, taper=(0.6, 1.0, 0.0), W=W,
                      cupped=False)
