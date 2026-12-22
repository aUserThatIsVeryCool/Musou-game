"""Hair for the characters, built from combed locks (Body.hair() returns the comb).

    h = b.hair("hair_red")                      # colours: hair_red, hair_red_hi, hair_red_lo
    h.cap()                                     # a dark shell over the scalp, so no skin shows through
    h.gather((180, 33), 44, ...)                # locks combed from the hairline to a tie (ponytail, bun)
    h.crop(...), h.fall(...), h.tail(...), h.beard(...)

Directions on the head are (azimuth, elevation) in degrees from a point in the middle of the skull: azimuth 0 is
the front, + the wearer's left, 180 the back; elevation 90 the crown. Heights h are metres above the scalp.
Everything is modelled on the head before it is drawn larger (as hats are) and moves with the head bone, or with
the bones of a chain ("hair_1", "hair_2": tools/cloth_anim.py makes them swing). Beards are part of the face, so
they go along when it talks or shouts. The hairline is the one painted on the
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
        # below the ears and at the nape the head does not widen again: that would be the neck
        az, el = angles(self.dirs)
        level = R[np.abs(el) < 0.1]
        at0 = np.interp(np.abs(az), np.linspace(0, 180, 91), np.interp(np.linspace(0, 180, 91), np.arange(0, 180, 4.0), level[45:45 + 45]))
        low = (el < 0) & (np.abs(az) > 50)
        R[low] = np.minimum(R[low], at0[low] * (1.04 + 0.10 * np.clip((np.abs(az[low]) - 100) / 80, 0, 1)))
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
            el = self._level(f.hairline, az)
        self._line = (az, np.array(el))
        # where the hair of a bald man ends (90: at the crown)
        self._end = None if f is None or f.look["bald"] is None else (az, np.array(self._level(f.bald, az)))
        self.chin = self.ey - (0.105 if f is None else (f.ey - f.cy) / k)
        # the neck, for hair that falls past it
        v = fig.P[np.unique(fig.tris("head", 1))]
        v = v[(v[:, 1] < fig.J["head"][1] + 0.02) & (v[:, 1] > fig.J["head"][1] - 0.05)]
        wide = [np.abs(v[np.abs(v[:, 1] - y) < 0.008, 0]) for y in fig.J["head"][1] + np.arange(-0.04, 0.011, 0.01)]
        self.neck_r = min([float(np.quantile(w, 0.95)) for w in wide if len(w) > 6] or [0.06])
        self.neck_z = float(v[:, 2].mean()) if len(v) else -0.01

    def _level(self, height, az):
        """Elevations at which the scalp is as high above the eyes as the face says (height(degrees from the front))."""
        f, k, out = self.face, self.b.head_k, []
        for a in az:
            lo, hi = -60.0, 80.0
            for _ in range(20):
                m = (lo + hi) / 2
                q = (self.skull.at(direction(a, m))[0] - self.o) * k + self.o
                ang = math.degrees(abs(math.atan2(q[0], q[2] - f.zc)))
                lo, hi = (m, hi) if q[1] < f.ey + float(height(ang)) else (lo, m)
            out.append(max(m, -47.0))
        return out

    def end(self, az):
        """Elevation where the hair ends towards the crown: 90, or the edge of a bald patch."""
        a = np.abs((np.asarray(az, float) + 180) % 360 - 180)
        return np.full(np.shape(a), 90.0) if self._end is None else np.interp(a, *self._end)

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
        bald = self._end is not None
        up = np.maximum(np.minimum(self.end(az), top), lo)
        for i in range(rows + 1):
            t = i / rows
            el = lo + (up - lo) * t
            d = direction(az, el)
            hh = edge + (h - edge) * min(1.0, t * 3.2) ** 0.7 + rough * np.sin(rad(az * 7.0) + i * 2.1) * min(1, t * 3)
            if bald:  # thin at its upper edge too, nothing where no hair grows
                hh = np.where(up - lo > 4, edge + (hh - edge) * min(1.0, (1 - t) * 3.0), -0.004)
            hh = np.maximum(self.limit(d, hh), -0.004 if bald else 0.0004)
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
            if float(self.line(az)) + rise - 1.0 < el <= min(top, float(self.end(az)) - (4 if self._end else 0)) and (low is None or el > low(az)):
                out.append((az, el))
        return sorted(out, key=lambda q: q[1])

    def crop(self, count=150, length=0.030, h=0.010, flow=None, width=0.017, lift=0.5, n=4, keep=None, colors=None, soft=0.55,
             rough=1.0, bulge=0.26, tip=0.0, rise=0.0, over=0.006):
        """Short hair: tufts all over the scalp, lying the way flow(az, el) -> (to the wearer's left, up) says.
        length, h and width may be functions of (az, el). keep(az, el): False where nothing grows (shaved sides,
        under a hat). lift: how far the tips stand off (as a share of h). over: how far they may hang over the hairline."""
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
            if over is not None:  # cut off over the ears and the nape
                q = np.linspace(0, 1, 16) * L
                qa, qe = angles(unit(d * np.cos(q / r)[:, None] + v * np.sin(q / r)[:, None]))
                past = np.nonzero(qe < self.line(qa))[0]
                if len(past):
                    L = min(L, float(q[past[0]]) + over)
                    if L < 0.007:
                        continue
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

    # -- styles ----------------------------------------------------------------------------------------------------------
    def drape(self, d0, d1, y, h=(0.002, 0.016, 0.018), width=0.030, n=(7, 6), weight=5.0, clear=None, curl=0.0, wave=0.0, bend=0.0, **kw):
        """A lock that lies on the head from direction d0 to d1 and hangs from there down to height y."""
        g = self.rng
        a = self.path(d0, d1, n[0], h, bend=bend)
        v = unit(a[-1] - a[-2])
        L = max(0.02, float(a[-1][1] - y))
        f = self.fall(a[-1], v, L, n[1], weight, clear if clear is not None else h[2], wave, g.uniform(0, 6), curl=curl)
        kw.setdefault("thick", 0.004)
        kw.setdefault("soft", 0.42)
        kw.setdefault("taper", (0.45, 1.0, 0.18))
        self.lock(np.concatenate([a, f[1:]]), width, **kw)

    def bob(self, y, part=16.0, count=(30, 40), h=0.018, width=0.030, side=1.0, tuck=95.0, curl=0.7, fringe=11, sweep=0.6, strand=True):
        """Straight hair to height y with a parting `part` degrees off the middle, on the wearer's left (side 1) or right
        (-1): an under layer, the hair combed from the parting to both sides, tucked behind the ear on the parting's
        side (`tuck`: from that azimuth on), and a fringe swept across the forehead."""
        g = self.rng
        lo, hi = -175.0, 175.0
        # what hangs below: from the back and the sides of the head
        for i in range(count[0]):
            a = lo + (hi - lo) * (i + 0.5) / count[0] + g.normal(0, 2)
            if abs(a) < 62 or (side * a > 0 and abs(a) < tuck + 6):
                continue
            e = float(self.line(a)) + g.uniform(10, 26)
            d = direction(a, e + 16)
            self.drape(d, direction(a, e), y + g.uniform(0.002, 0.016), (0.001, h * 0.35, h * 0.55), width, (3, 7), curl=curl)
        # over it, from the parting
        front = float(self.line(part)) + 3
        root = lambda u: slerp(direction(side * part, front), direction(side * 165.0, 70.0), [u])[0]
        for k, s_ in enumerate((-side, side)):
            n = count[1] if k == 0 else count[1] * 2 // 3
            a0 = 58.0 if k == 0 else tuck
            for i in range(n):
                t = (i + 0.5) / n
                a = a0 + (182.0 - a0) * t + g.normal(0, 1.5)
                u = min(1.0, max(0.0, (0.02 + 1.0 * t ** 0.9 if k == 0 else 0.12 + 0.9 * t ** 0.8) + g.normal(0, 0.03)))
                e = float(np.interp(a, [55, 75, 110, 150, 182], [10, 12, 8, -2, -6]))
                hh = h * g.uniform(0.85, 1.2)
                self.drape(root(u), direction(s_ * a, e), y + g.uniform(-0.006, 0.010), (0.003, hh, hh * (1.0 if k == 0 else 0.8)),
                           width * g.uniform(0.85, 1.2), curl=curl, bend=g.normal(0, 2))
        # the fringe, combed over the brow to the far temple
        for i in range(fringe):
            t = i / max(1, fringe - 1)
            u = 0.02 + 0.20 * t + g.normal(0, 0.01)
            a1 = 30.0 + 34.0 * t
            p = self.path(root(u), direction(-side * a1, float(self.line(a1)) + 5 - 6 * sweep), 7, (0.003, h * 0.85, h * 0.62), bend=-side * 6)
            v = unit(np.array([-side * 0.8, -0.75, 0.10]))
            f = self.fall(p[-1], v, 0.045 + 0.022 * t + g.uniform(-0.006, 0.006), 5, 4.0, h * 0.40)
            self.lock(np.concatenate([p, f[1:]]), 0.019, thick=0.003, soft=0.45, taper=(0.5, 1.0, 0.12))
        if not strand:
            return
        # a loose strand in front of the uncovered ear
        a = side * 60.0
        p = self.path(root(0.05), direction(a, float(self.line(a)) + 12), 5, (0.003, h * 0.7, h * 0.4))
        f = self.fall(p[-1], (side * 0.10, -1, 0.05), 0.075, 7, 6.0, 0.003, 0.003, curl=0.4)
        self.lock(np.concatenate([p, f[1:]]), 0.015, thick=0.003, soft=0.4, taper=(0.5, 1.0, 0.05))

    def comb_back(self, count=22, layers=4, spread=60.0, h=0.013, width=0.017, to=30.0, colors=None, rise=9.0, wave=0.02, flat=0.55):
        """Hair combed back from the forehead over the crown. rise: how far (degrees) each layer of roots starts behind the
        one in front of it; to: elevation at the back where the locks end."""
        g = self.rng
        for q in range(layers - 1, -1, -1):
            for i in range(count):
                a = -spread + 2 * spread * (i + 0.5 + 0.5 * (q % 2)) / count + g.normal(0, 1.2)
                d0 = direction(a, float(self.line(a)) + 1.5 + rise * q + g.uniform(-1.5, 1.5))
                e1 = to + g.uniform(-6, 8) + 6 * q
                d1 = direction((180.0 if a >= 0 else -180.0) - a * 0.86, e1)
                top = h * (1.0 - 0.10 * q) * g.uniform(0.85, 1.15) * (1 - 0.45 * (abs(a) / spread) ** 2)
                p = self.path(d0, d1, 10, (0.0015, top, top * flat), wave * g.uniform(-1, 1), g.uniform(0, 6))
                self.lock(p, width * g.uniform(0.8, 1.25), colors(a, 0) if colors else None, soft=0.5, bulge=0.24, taper=(0.55, 1.0, 0.15))

    def short(self, count=150, length=0.022, h=0.0065, width=0.013, below=90.0, colors=None, cap=0.005, tip=0.3, **kw):
        """Cropped hair, combed down at the sides and forward on top; below: only up to this elevation (under a hat)."""
        colors = colors or (lambda a, e: self.color if self.rng.random() < 0.62 else self.lo)
        self.cap(h=cap, top=min(90.0, below + 12))
        self.crop(count=count, length=length, h=h, width=width, tip=tip, colors=colors, keep=lambda a, e: e < below,
                  flow=lambda a, e: (0.35 if a > 0 else -0.35, -1.0), **kw)

    def moustache(self, length=0.030, count=34, width=0.010, h=0.006, **kw):
        """Only the hair on the upper lip."""
        f = self.face
        my = (f.my - f.ey) / f.k
        self.beard(chin=0.012, cheek=0.012, moustache=length, count=count, width=width, h=h,
                   bare=lambda x, y: (y < my + 0.0015) | (np.abs(x) > 0.031), **kw)

    # -- beards --------------------------------------------------------------------------------------------------------
    def beard(self, chin=0.06, cheek=0.020, moustache=0.030, count=150, width=0.012, h=0.006, lift=0.30, weight=2.4, comb=1.0,
              ragged=0.25, part=0.0, soft=0.45, curl=0.0, bare=None, level=None, n=6, shell=True, name="face", low=0.0, cols=None):
        """A beard of locks that grow where the face has its beard mask (faces.Face.beard_on) and move with it.
        chin / cheek / moustache: how long the hair is there (moustache 0: none); lift: how far it stands off the
        skin; comb: how much it is drawn together in front of the chin; part: how far the moustache is parted;
        low: how much of the throat stays free; cols: (dark, middle, light) colours; bare(x, y): True where nothing grows (points in metres from the middle
        between the eyes)."""
        b, f, g = self.b, self.face, self.rng
        pal = glb.PALETTE
        f.beard_cols = cols or (pal[self.lo], pal[self.color], pal[self.hi])
        fig = b.fig
        k = f.k
        T = fig.tris("head", b.lod["head"] if level is None else level)
        T = T[~fig.d["inner"][T].any(1)]
        mask = f.beard_on(fig.P)
        ang0 = np.degrees(np.arctan2(fig.P[:, 0], fig.P[:, 2] - f.zc))
        if low:
            mask = mask * H.smooth(fig.P[:, 1], f.cy - 0.03 * k, f.cy - 0.03 * k + low)
        if bare is not None:
            mask = np.where(bare(fig.P[:, 0] / k, (fig.P[:, 1] - f.ey) / k), 0.0, mask)
        P0 = f.P0
        moves = f.moves
        names = list(moves)
        D = np.stack([moves[q] for q in names], 1)      # (vertices, shapes, 3)
        W = np.zeros((1, len(b.sk.names)))
        W[0, b.sk.idx("head")] = 1
        import faces as F
        import gen_character_shading as S

        def emit(P, N, T, uv, dP):
            t = T.reshape(-1)
            z = np.zeros((len(t), 3))
            b.g.add_mesh(name, P[t] * b.s, N[t], uv[t], np.repeat(W, len(t), 0), S.C["hair"],
                         {q: (dP[t, i] * b.s, z) for i, q in enumerate(names)})
            self.count += len(T)
        if shell:
            Nv = H.tri_normals(P0, T)
            sf = H.Surf(P0, T, np.zeros((len(P0), 1)), Nv, {"m": mask, "d": D.reshape(len(D), -1)})
            # thicker where the hair is longer
            full = H.smooth(fig.P[:, 1], f.my + 0.01 * k, f.cy) * np.exp(-(ang0 / 60) ** 2)
            sf.f["h"] = h * (0.45 + 0.75 * full)
            sf = sf.cut("m", 0.62)
            sf = sf.take(sf.where("m", 0.62)).compact()
            up = sf.f["h"] * H.smooth(sf.f["m"], 0.62, 0.98) + 0.0004
            c = np.array(F.TILE["beard_lo"])
            uv = np.tile(c, (len(sf.P), 1))
            emit(sf.P + sf.N * up[:, None], sf.N, sf.T, uv, sf.f["d"].reshape(len(sf.P), len(names), 3))
        # where the locks grow: spread evenly over the mask
        Nv = H.tri_normals(P0, T)
        area = np.linalg.norm(np.cross(P0[T[:, 1]] - P0[T[:, 0]], P0[T[:, 2]] - P0[T[:, 0]]), axis=1)
        w = area * np.clip(mask[T].mean(1) - 0.15, 0, None)
        pick = g.choice(len(T), 4000, p=w / w.sum())
        r1, r2 = np.sqrt(g.random(4000)), g.random(4000)
        bc = np.stack([1 - r1, r1 * (1 - r2), r1 * r2], 1)
        at = lambda A: np.einsum("nk,nk...->n...", bc, A[T[pick]])
        X, NN, M, DD, B0 = at(P0), at(Nv), at(mask), at(D), at(fig.P)
        ok = M > 0.26
        X, NN, M, DD, B0 = X[ok], NN[ok], M[ok], DD[ok], B0[ok]
        chosen = [int(np.argmax(X[:, 1]))]
        dist = np.linalg.norm(X - X[chosen[0]], axis=1)
        while len(chosen) < min(count, len(X)):
            i = int(np.argmax(dist))
            chosen.append(i)
            dist = np.minimum(dist, np.linalg.norm(X - X[i], axis=1))
        inv = lambda q: (q - self.o) / b.head_k + self.o
        order = sorted(chosen, key=lambda i: X[i, 1])   # the lowest first, the ones above lie over them
        hk = k / b.head_k
        for i in order:
            x, y, z = B0[i]
            sx = 1.0 if x > 0 else -1.0
            up = (y - f.my) / k
            q, nn = inv(X[i]), unit(NN[i])
            a = math.degrees(abs(math.atan2(x, z - f.zc)))
            if up > 0.001 and abs(x) < 0.030 * k:            # the moustache
                if moustache <= 0:
                    continue
                L = moustache * g.uniform(0.8, 1.15)
                v = np.array([sx * (1.0 + part), -0.55, 0.10]) + nn * lift
                wd, wt, cl = width * 0.85, weight * 0.75, 0.0025 * hk + g.uniform(0, 0.4) * h
            else:
                c = float(H.smooth(-y, -(f.my + 0.012 * k), -(f.cy + 0.004 * k))) * math.exp(-(a / 40.0) ** 2)
                L = (cheek + (chin - cheek) * c) * g.uniform(1 - ragged, 1 + ragged)
                v = np.array([-x / k * 6.0 * comb * c, -1.0, 0.25 * c + 0.10]) + nn * lift * (0.6 + c)
                v = v + np.array([g.normal(0, 0.16), 0, g.normal(0, 0.08)])
                wd, wt, cl = width * (0.75 + 0.45 * c), weight, 0.0015 * hk + g.uniform(0.25, 1.0) * h * (0.45 + 0.75 * c)
            lip = up > 0.001 and abs(x) < 0.030 * k
            rim = 1.0 if lip else float(H.smooth(M[i], 0.24, 0.72))   # short, thin and flat where the beard begins
            L, wd, cl = L * (0.45 + 0.55 * rim), wd * (0.55 + 0.45 * rim), 0.0012 * hk + (cl - 0.0012 * hk) * rim
            pts = self.fall(q - nn * 0.001, v, L, n=n, weight=wt, clear=cl, curl=curl)
            self._shape_lock(pts, wd * g.uniform(0.8, 1.25), g, soft, DD[i], emit, F)

    def _shape_lock(self, pts, width, g, soft, d, emit, F):
        """One lock of a beard: like lock(), in the face's own mesh; d: how the skin at its root moves."""
        n = len(pts)
        tn = unit(np.gradient(pts, axis=0))
        up = unit(pts - self.skull.c)
        side = unit(np.cross(tn, up))
        nn = unit(np.cross(side, tn))
        r = g.normal(0, 0.16)
        side, nn = side * math.cos(r) + nn * math.sin(r), nn * math.cos(r) - side * math.sin(r)
        t = np.linspace(0, 1, n)
        w = np.where(t < 0.3, 0.6 + 0.4 * np.sin(np.minimum(t, 0.3) / 0.3 * math.pi / 2), 1.0 - 0.92 * (np.maximum(t - 0.3, 0) / 0.7) ** 1.8) * width
        u = np.array([-1.0, 0.0, 1.0])
        prof = 1 - u ** 2
        R = pts[:, None] + side[:, None] * (u[None, :, None] * w[:, None, None] / 2) + nn[:, None] * ((prof[None, :, None] - 0.45) * w[:, None, None] * 0.34)
        G = unit(nn[:, None] + side[:, None] * (u[None, :, None] * 1.0))
        G = unit(G * (1 - soft) + unit(R - self.skull.c) * soft)
        i, j = np.meshgrid(np.arange(n - 1), np.arange(2), indexing="ij")
        q = (i * 3 + j).reshape(-1)
        T = np.concatenate([np.stack([q, q + 1, q + 4], 1), np.stack([q, q + 4, q + 3], 1)])
        P, N = R.reshape(-1, 3), G.reshape(-1, 3)
        T = self._orient(P, N, T)
        z = g.random()
        c = np.array(F.TILE["beard_hi" if z < 0.24 else "beard_lo" if z < 0.46 else "beard"])
        uu = np.tile(u, n) * 0.35 + g.uniform(-0.5, 0.5)
        uv = np.stack([c[0] + uu * F.SMALL_R, np.full(len(P), c[1])], 1)
        # the under side, seen where the lock hangs free
        Pl = P - np.repeat(nn, 3, 0) * 0.0016
        P2, N2 = np.concatenate([P, Pl]), np.concatenate([N, -np.repeat(nn, 3, 0)])
        T2 = np.concatenate([T, T[:, ::-1] + len(P)])
        dP = np.repeat(d[None], len(P2), 0)
        emit(self.place(P2), N2, T2, np.concatenate([uv, uv]), dP)
