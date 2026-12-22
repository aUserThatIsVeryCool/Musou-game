"""Faces for the characters: painted skin, eyes, teeth, lashes and expressions (People.face in tools/people.py).

A face is the head of the public-domain base (tools/human.py) in a material of its own, "face": one painted
texture per character (colour, and how rough the skin is in the alpha channel) and blend shapes for blinking,
talking, shouting, anger and pain. The exporter writes it as a mesh of its own next to the body; the game plays
the shapes (scripts/units/face_life.gd).

Everything is painted from the place a texel has on the face, so nothing has to be drawn by hand: a `Look` says
what the person looks like (colours, brows, stubble, lines, freckles, dirt, scars).

Texture: the upper four fifths are the head unrolled round its axis, with most of the room for the front; below
it lie tiles for the eyes, the inside of the mouth, the teeth, the tongue and the lashes.
"""
import hashlib
import io
import math
import os

import numpy as np
from PIL import Image

import human as H

lin = lambda c: (np.asarray(c, float) / 255.0) ** 2.2


def smooth(x, a, b):
    return H.smooth(x, a, b)


# what an expression is made of: the base's facial action units
EXPRESSIONS = {
    "blink": {"eyeBlink": 1.0},
    "talk": {"jawOpen": 0.30, "mouthLowerDown": 0.25, "mouthUpperUp": 0.18, "mouthStretch": 0.1},
    "oh": {"jawOpen": 0.20, "mouthPucker": 0.45, "mouthFunnel": 0.35},
    "shout": {"jawOpen": 0.62, "browDown": 0.55, "noseSneer": 0.6, "mouthUpperUp": 0.45, "mouthStretch": 0.4,
              "eyeSquint": 0.15, "mouthLowerDown": 0.25},
    "angry": {"browDown": 0.75, "noseSneer": 0.4, "eyeSquint": 0.4, "mouthFrown": 0.35, "mouthPress": 0.4,
              "mouthStretch": 0.15},
    "pain": {"eyeBlink": 0.62, "eyeSquint": 0.6, "cheekSquint": 0.8, "browDown": 0.5, "browInnerUp": 0.45,
             "mouthStretch": 0.7, "jawOpen": 0.24, "mouthUpperUp": 0.35, "mouthLowerDown": 0.45},
    "smile": {"mouthSmile": 0.7, "cheekSquint": 0.45, "mouthDimple": 0.2, "eyeSquint": 0.15},
}
BOTH = {"eyeBlink", "mouthLowerDown", "mouthUpperUp", "mouthStretch", "browDown", "noseSneer", "eyeSquint", "mouthFrown",
        "mouthPress", "cheekSquint", "mouthSmile", "mouthDimple", "browOuterUp", "eyeWide"}


def units(fig, d):
    """Offsets of every vertex of the base for a mix of action units."""
    out = np.zeros_like(fig.V)
    for n, w in d.items():
        for q in ((n + "Left", n + "Right") if n in BOTH else (n,)):
            out += fig.unit(q, w)
    return out


# ---------------------------------------------------------------------------
# noise over 3D points
# ---------------------------------------------------------------------------

def noise(p, freq, seed=0):
    """Smooth value noise 0..1 at points (n, 3)."""
    q = np.asarray(p, float) * freq + seed * 17.31 + 1000.0
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3 - 2 * f)
    out = np.zeros(len(q))
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                h = (i[:, 0] + dx) * 73856093 ^ (i[:, 1] + dy) * 19349663 ^ (i[:, 2] + dz) * 83492791 ^ (seed * 2654435)
                h = (h ^ (h >> 13)) * 1274126177 & 0x7FFFFFFF
                h = (h ^ (h >> 16)) & 0xFFFF
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                out += w * (h / 65535.0)
    return out


def fbm(p, freq, seed=0, octaves=3):
    s, a, t = 0.0, 1.0, 0.0
    for k in range(octaves):
        s = s + a * noise(p, freq * 2 ** k, seed + k * 7)
        t += a
        a *= 0.5
    return s / t


# ---------------------------------------------------------------------------
# the layout
# ---------------------------------------------------------------------------

HEAD_V = 0.80          # the head takes the texture from 0 to here
TILE = {"eye": (0.10, 0.905), "mouth": (0.30, 0.905), "teeth": (0.50, 0.905), "tongue": (0.70, 0.905),
        "lash": (0.853, 0.857), "beard_lo": (0.948, 0.857), "beard": (0.853, 0.952), "beard_hi": (0.948, 0.952)}
TILE_R = 0.085
SMALL_R = 0.040        # of the last four


class Face:
    """The head of a figure laid out, painted and given its expressions. look: see DEFAULT."""

    DEFAULT = dict(
        skin=(226, 176, 142), lips=None, lip_k=0.75, blush=0.35, brows=(70, 48, 34), brow_w=1.0, brow_y=0.0, brow_tilt=0.0,
        brow_len=1.0, brow_k=0.95, iris=(96, 72, 48), freckles=0, stubble=0.0, stubble_col=(52, 40, 34), moustache=True,
        lines=0.0, tired=0.15, dirt=0.0, scars=(), lash=0.6, hairline=0.076, temples=0.060, sideburn=-0.004, nape=-0.075,
        hair=(48, 34, 26), scalp=0.92, gloss=0.0, liner=0.0, seed=1, recede=0.0, bald=None)

    def __init__(self, fig, look, size):
        self.fig = fig
        self.look = dict(self.DEFAULT)
        unknown = set(look) - set(self.look)
        if unknown:
            raise KeyError(f"face: {sorted(unknown)}")
        self.look.update(look)
        self.size = size
        self.beard_cols = None  # (dark, middle, light) of a beard of locks (hair.Hair.beard)
        self.landmarks()

    # -- where things are ----------------------------------------------------------------------------------------
    def landmarks(self):
        fig, d = self.fig, self.fig.d
        P = fig.P
        k = self.k = fig.head_s / 1.16  # lengths below are for a head as large as the fighters'
        le = np.unique(d["quads_eye_l"])
        c = (P[le].min(0) + P[le].max(0)) / 2
        self.ex, self.ey, self.ez = c
        self.er = float((P[le].max(0) - P[le].min(0)).max() / 2)
        # the lips: what the targets for their volume move
        mv = np.zeros(len(P))
        for t in ("mouth/mouth-upperlip-volume-incr", "mouth/mouth-lowerlip-volume-incr"):
            i, v = d["targets"][t]
            mv[i] += np.linalg.norm(v, axis=1)
        self.lip = np.clip(mv / (mv.max() * 0.42), 0, 1)
        mv = np.zeros(len(P))
        for t in ("ears/l-ear-scale-incr", "ears/r-ear-scale-incr"):
            i, v = d["targets"][t]
            mv[i] += np.linalg.norm(v, axis=1)
        self.ear = smooth(mv, mv.max() * 0.16, mv.max() * 0.34)
        head = np.unique(d["quads_head"])
        on = head[(self.lip[head] > 0.3) & ~d["inner"][head]]
        self.my = float(np.average(P[on, 1], weights=self.lip[on]))
        self.mx = float(np.abs(P[on, 0]).max())
        mid = head[(np.abs(P[head, 0]) < 0.006 * k)]
        nose = mid[(P[mid, 1] > self.my + 0.012 * k) & (P[mid, 1] < self.ey)]
        tip = nose[np.argmax(P[nose, 2])]
        self.ny, self.nz = float(P[tip, 1]), float(P[tip, 2])
        low = mid[(P[mid, 1] < self.my) & (P[mid, 2] > self.nz - 0.045 * k)]
        self.cy = float(P[low, 1].min())
        self.zc = 0.012 * k
        self.top = float(P[head, 1].max())
        self.bottom = float(P[head, 1].min())

    def uv(self, P):
        """Place in the texture for points of the head at rest."""
        a = np.arctan2(P[:, 0], P[:, 2] - self.zc)
        t = np.abs(a) / math.pi
        u = 0.5 + 0.5 * np.sign(a) * (1 - (1 - t) ** 2.8)
        k = self.k
        ys = [self.bottom - 0.002, self.cy - 0.014 * k, self.ey + 0.034 * k, self.top + 0.002]
        v = np.interp(P[:, 1], ys, [HEAD_V - 0.004, 0.68, 0.17, 0.006])
        return np.stack([u, v], 1)

    # -- texels ---------------------------------------------------------------------------------------------------
    def raster(self, uv, T, A, depth):
        """Attributes A (per vertex) over the texture; of triangles on top of each other the outermost shows."""
        n = self.size
        out = np.zeros((n, n, A.shape[1]))
        zb = np.full((n, n), -1e9)
        for t in T:
            q = uv[t].copy()
            shifts = (0.0,)
            if np.ptp(q[:, 0]) > 0.5:  # across the seam at the back
                q[q[:, 0] < 0.5, 0] += 1.0
                shifts = (0.0, -1.0)
            for sh in shifts:
                p = (q + (sh, 0.0)) * n - 0.5
                x0, y0 = np.floor(p.min(0)).astype(int)
                x1, y1 = np.ceil(p.max(0)).astype(int)
                x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, n - 1), min(y1, n - 1)
                if x1 < x0 or y1 < y0:
                    continue
                d = (p[1, 1] - p[2, 1]) * (p[0, 0] - p[2, 0]) + (p[2, 0] - p[1, 0]) * (p[0, 1] - p[2, 1])
                if abs(d) < 1e-9:
                    continue
                X, Y = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
                a = ((p[1, 1] - p[2, 1]) * (X - p[2, 0]) + (p[2, 0] - p[1, 0]) * (Y - p[2, 1])) / d
                b = ((p[2, 1] - p[0, 1]) * (X - p[2, 0]) + (p[0, 0] - p[2, 0]) * (Y - p[2, 1])) / d
                c = 1 - a - b
                e = -0.02
                m = (a >= e) & (b >= e) & (c >= e)
                if not m.any():
                    continue
                z = a * depth[t[0]] + b * depth[t[1]] + c * depth[t[2]]
                m &= z > zb[y0:y1 + 1, x0:x1 + 1]
                if not m.any():
                    continue
                zb[y0:y1 + 1, x0:x1 + 1][m] = z[m]
                w = np.stack([a[m], b[m], c[m]], 1)
                out[y0:y1 + 1, x0:x1 + 1][m] = w @ A[t]
        return out, zb > -1e8

    # -- painting ----------------------------------------------------------------------------------------------------
    def texture(self):
        """The painted texture as PNG bytes. With FACE_CACHE set to a folder, finished ones are kept there."""
        fig, d, L, k = self.fig, self.fig.d, self.look, self.k
        cache = os.environ.get("FACE_CACHE")
        if cache:
            with open(__file__, "rb") as fh:
                src = fh.read()
            key = hashlib.md5(src + repr(sorted(L.items())).encode() + np.round(fig.P[np.unique(d["quads_head"])], 5).tobytes()
                              + repr((self.size, self.beard_cols)).encode()).hexdigest()
            cache = os.path.join(cache, f"face_{key}.png")
            if os.path.exists(cache):
                with open(cache, "rb") as fh:
                    return fh.read()
        n = self.size
        P = fig.P
        T = H.quads_to_tris(d["quads_head"])
        T = T[~d["inner"][T].any(1)]
        uv = self.uv(P)
        N = H.tri_normals(P, H.quads_to_tris(d["quads_head"]))
        depth = np.hypot(P[:, 0], P[:, 2] - self.zc)
        A = np.concatenate([P, N, self.lip[:, None], self.ear[:, None]], 1)
        img, on = self.raster(uv, T, A, depth)
        # texels between the islands take the nearest painted one
        from scipy.ndimage import distance_transform_edt
        hv = int(HEAD_V * n)
        idx = distance_transform_edt(~on[:hv], return_distances=False, return_indices=True)
        img = img[:hv][idx[0], idx[1]]
        sh = img.shape[:2]
        a = img.reshape(-1, img.shape[2])
        self.p, self.nr, self.lp, self.earm = a[:, :3], a[:, 3:6], a[:, 6], a[:, 7]
        C, R = self.paint()
        out = np.zeros((n, n, 4))
        out[:hv, :, :3] = np.clip(C, 0, 1).reshape(sh + (3,)) ** (1 / 2.2)
        out[:hv, :, 3] = np.clip(R, 0, 1).reshape(sh)
        self.tiles(out)
        im = Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")
        buf = io.BytesIO()
        im.save(buf, "PNG", optimize=True)
        self.image = im
        if cache:
            with open(cache, "wb") as fh:
                fh.write(buf.getvalue())
        return buf.getvalue()

    def paint(self):
        L, k = self.look, self.k
        p = self.p
        x, y, z = p.T
        ax = np.abs(x)
        S = lin(L["skin"])
        seed = L["seed"]
        rng = np.random.default_rng(seed + 100)
        C = np.tile(S, (len(p), 1))
        R = np.full(len(p), 0.52)
        front = smooth(z, 0.030 * k, 0.055 * k)
        ex, ey, my, ny, cy = self.ex, self.ey, self.my, self.ny, self.cy
        ang = np.degrees(np.abs(np.arctan2(x, z - self.zc)))
        g = lambda dx, dy: np.exp(-(dx * dx + dy * dy))

        def mix(m, c):
            nonlocal C
            m = np.clip(m, 0, 1)[:, None]
            C = C * (1 - m) + np.asarray(c) * m
        flush = S * np.array([1.0, 0.70, 0.62])
        cool = S * np.array([0.74, 0.66, 0.70])
        # complexion: blotches, warmer where the blood is close, cooler round the eyes
        n1, n2 = fbm(p, 26, seed), fbm(p, 95, seed + 3)
        C *= (1 + 0.16 * (n1 - 0.5) + 0.10 * (n2 - 0.5))[:, None]
        mix((n1 - 0.45) * 0.5 * front, flush)
        mix(L["blush"] * g((ax - 0.047 * k) / (0.023 * k), (y - (ey - 0.030 * k)) / (0.018 * k)) * front, flush)
        mix(L["blush"] * 0.9 * g(x / (0.017 * k), (y - ny) / (0.013 * k)) * smooth(z, self.nz - 0.03 * k, self.nz - 0.012 * k), flush)
        mix(0.35 * L["blush"] * g(x / (0.02 * k), (y - (cy + 0.018 * k)) / (0.012 * k)) * front, flush)
        mix(self.earm * 0.30, flush)
        sock = g((ax - ex) / (0.025 * k), (y - (ey + 0.007 * k)) / (0.011 * k)) * front
        mix(sock * 0.34, S * np.array([0.66, 0.52, 0.50]))
        bag = g((ax - (ex - 0.002 * k)) / (0.018 * k), (y - (ey - 0.0145 * k)) / (0.0065 * k)) * front
        mix(bag * L["tired"], cool * 0.72)
        mix(smooth(-y, -(cy + 0.004 * k), -(cy - 0.02 * k)) * 0.22, S * np.array([0.72, 0.64, 0.62]))  # under the jaw
        R -= 0.10 * g(x / (0.014 * k), (y - (ny + 0.012 * k)) / (0.022 * k)) * front + 0.05 * g(x / (0.03 * k), (y - (ey + 0.045 * k)) / (0.014 * k))
        # freckles
        if L["freckles"]:
            fx = rng.normal(0, 0.030 * k, L["freckles"])
            fy = ey - 0.023 * k + rng.normal(0, 0.010 * k, L["freckles"])
            fr = rng.uniform(0.0007, 0.0015, L["freckles"]) * k
            sel = np.nonzero((front > 0.3) & (ax < 0.08 * k) & (y < ey + 0.02 * k) & (y > ey - 0.06 * k))[0]
            f = np.zeros(len(sel))
            for a, b, r in zip(fx, fy, fr):
                f = np.maximum(f, np.exp(-(((x[sel] - a) ** 2 + (y[sel] - b) ** 2) / (r * r))) * rng.uniform(0.35, 0.7))
            m = np.zeros(len(p))
            m[sel] = f
            mix(m, S * np.array([0.66, 0.44, 0.36]))
        # age lines
        if L["lines"]:
            self._lines(mix, L["lines"], S, front)
        for sc in L["scars"]:
            self._scar(mix, sc, S)
        # stubble, shaved skin
        beard = self.beard_mask(ang)
        if L["stubble"]:
            hc = lin(L["stubble_col"])
            sh = 0.20 + 0.35 * L["stubble"]
            mix(beard * sh * (0.75 + 0.5 * n1), S * 0.45 + hc * 0.35)
            dots = noise(p, 1050 / k, seed + 9) * 0.6 + noise(p, 620 / k, seed + 11) * 0.4
            mix(beard * smooth(dots, 0.62 - 0.22 * L["stubble"], 0.74 - 0.18 * L["stubble"]) * (0.35 + 0.5 * L["stubble"]), hc * 1.15)
            R += 0.10 * beard
        # lips
        lc = lin(L["lips"]) if L["lips"] else S * np.array([0.78, 0.50, 0.50])
        lp = np.clip(self.lp, 0, 1) ** 1.4 * front
        mix(lp * L["lip_k"], lc * (1 + 0.25 * (n2 - 0.5))[:, None])
        R -= 0.16 * lp
        # brows, hair by hair
        self._brows(mix, front)
        # lids: the line of the lashes
        self._lids(mix, L)
        # the scalp under the hair
        if L["scalp"]:
            m = self.scalp_mask(ang)
            strands = noise(p * np.array([1.0, 0.18, 1.0]), 900 / k, seed + 21)
            edge = np.clip(m * 1.25 - 0.25 * strands * (1 - m) * 4 * m, 0, 1)
            mix(edge * L["scalp"], lin(L["hair"]) * (0.62 + 0.35 * strands)[:, None])
            R += 0.2 * m
        if L["dirt"]:
            d = fbm(p, 20, seed + 31, 4)
            m = smooth(d, 0.56 - 0.10 * L["dirt"], 0.74 - 0.10 * L["dirt"]) * (0.35 + 0.4 * noise(p, 160, seed + 5))
            m *= 1 - 0.75 * np.exp(-(((ax - ex) / (0.02 * k)) ** 2 + ((y - ey) / (0.011 * k)) ** 2))
            m *= 1 - 0.7 * self.scalp_mask(ang)      # in cropped hair dirt looks like bald patches
            mix(m * min(1.0, 0.5 + 0.5 * L["dirt"]) * 0.75, (0.040, 0.034, 0.028))
            R += 0.2 * m
        return C, R - L["gloss"]

    def beard_on(self, P):
        """beard_mask for the vertices of the base (P: all of them at rest)."""
        self.p, self.lp, self.earm = P, self.lip, self.ear
        return self.beard_mask(np.degrees(np.abs(np.arctan2(P[:, 0], P[:, 2] - self.zc))))

    def beard_mask(self, ang):
        """Where a beard grows, 0..1."""
        k, x, y = self.k, self.p[:, 0], self.p[:, 1]
        ey, my, ny, cy = self.ey, self.my, self.ny, self.cy
        base = ny - 0.012 * k
        up = np.interp(ang, [0, 11, 19, 27, 45, 66, 84, 92], [base, base - 0.001 * k, my + 0.012 * k, my + 0.012 * k, my + 0.022 * k,
                                                             my + 0.036 * k, ey - 0.006 * k, ey + 0.012 * k])
        m = smooth(up - y, -0.003 * k, 0.007 * k) * smooth(y, cy - 0.055 * k, cy - 0.022 * k)
        m = m * (1 - smooth(ang, 90, 99)) * (1 - np.clip(self.lp * 1.6, 0, 1)) * (1 - self.earm)
        below = g2(x / (0.0125 * k), (y - (my - 0.013 * k)) / (0.0035 * k))  # bare just below the lower lip's corners
        m = m * (1 - 0.35 * below)
        if not self.look["moustache"]:
            m = m * (1 - smooth(y, my - 0.002 * k, my + 0.004 * k) * (ang < 30))
        return m

    def hairline(self, ang):
        """Height above the eyes at which the hair begins, `ang` degrees from the front round the head."""
        L, k = self.look, self.k
        rec = L["recede"] * 0.03 * np.exp(-((ang - 34) / 14) ** 2)
        line = np.interp(ang, [0, 22, 40, 50, 58, 65, 72, 82, 92, 106, 120, 138, 180],
                         [L["hairline"], L["hairline"] - 0.001, L["temples"] + 0.004, L["temples"] - 0.012, 0.018, 0.004, L["sideburn"],
                          L["sideburn"] - 0.002, 0.014, 0.006, -0.024, L["nape"] + 0.008, L["nape"]])
        return (line + rec) * k

    def bald(self, ang):
        """Height above the eyes at which the hair of a bald man ends (look["bald"]: its height at the back)."""
        b = self.look["bald"]
        return 1.0 if b is None else np.interp(ang, [0, 58, 70, 95, 130, 180], [-0.2, -0.2, b * 0.45, b * 0.75, b * 0.95, b]) * self.k

    def scalp_mask(self, ang):
        """Where hair grows on the head, 0..1."""
        L, k = self.look, self.k
        wob = (noise(self.p, 210, L["seed"] + 41) - 0.5) * 0.007 * k
        m = smooth(self.p[:, 1] - self.ey - self.hairline(ang) + wob, -0.003 * k, 0.005 * k) * (1 - self.earm * 0.95)
        if L["bald"] is not None:
            m = m * (1 - smooth(self.p[:, 1] - self.ey - self.bald(ang) + wob, -0.012 * k, 0.010 * k))
        return m

    # -- strokes -----------------------------------------------------------------------------------------------------------
    def _seg(self, sel, a, b):
        """Distance of the texels sel to the segment a-b (x, y) and the place along it 0..1."""
        q = self.p[sel][:, :2] - a
        d = np.asarray(b, float) - a
        L2 = max(float(d @ d), 1e-12)
        t = np.clip(q @ d / L2, 0, 1)
        r = q - t[:, None] * d
        return np.hypot(r[:, 0], r[:, 1]), t

    def _polyline(self, sel, pts):
        best = np.full(len(sel), 9.0)
        at = np.zeros(len(sel))
        n = len(pts) - 1
        for i in range(n):
            d, t = self._seg(sel, np.asarray(pts[i], float), np.asarray(pts[i + 1], float))
            m = d < best
            best[m], at[m] = d[m], (i + t[m]) / n
        return best, at

    def _line(self, mix, pts, w, dark, front, light=0.35):
        """A crease: a dark line with a light lower edge, fading at its ends."""
        pts = np.asarray(pts, float)
        lo, hi = pts.min(0) - 3.5 * w, pts.max(0) + 3.5 * w
        x, y = self.p[:, 0], self.p[:, 1]
        sel = np.nonzero((x > lo[0]) & (x < hi[0]) & (y > lo[1]) & (y < hi[1]) & (front > 0.05))[0]
        if not len(sel):
            return
        d, t = self._polyline(sel, pts)
        fade = np.sin(np.clip(t, 0.02, 0.98) * math.pi) ** 0.6
        m = np.zeros(len(x))
        m[sel] = np.exp(-(d / w) ** 2) * fade * dark
        S = lin(self.look["skin"])
        mix(m, S * np.array([0.42, 0.30, 0.27]))

    def _lines(self, mix, k_, S, front):
        k, ex, ey, my, ny = self.k, self.ex, self.ey, self.my, self.ny
        rng = np.random.default_rng(self.look["seed"] + 5)
        arc = lambda f, x0, x1, n=9: [(x0 + (x1 - x0) * i / (n - 1), f(x0 + (x1 - x0) * i / (n - 1))) for i in range(n)]
        for i, h in enumerate((0.036, 0.0445, 0.053)):
            ph = rng.uniform(0, 6)
            for sx in (1, -1):
                self._line(mix, arc(lambda q: ey + h * k + 0.0016 * k * math.sin(q * 160 + ph) - 0.10 * abs(q) * (i == 0), sx * 0.002 * k,
                                    sx * (0.034 - 0.003 * i) * k), 0.00085 * k, 0.55 * k_, front)
        for sx in (1, -1):
            for a, b in (((0.0235, 0.004), (0.0345, 0.010)), ((0.0245, 0.000), (0.0365, 0.001)), ((0.0235, -0.004), (0.0345, -0.009))):
                self._line(mix, [(sx * (ex + a[0] * k), ey + a[1] * k), (sx * (ex + b[0] * k), ey + b[1] * k)], 0.0007 * k, 0.5 * k_, front)
            self._line(mix, [(sx * 0.0165 * k, ny + 0.002 * k), (sx * 0.024 * k, ny - 0.008 * k), (sx * 0.0305 * k, my + 0.008 * k),
                             (sx * 0.0335 * k, my - 0.006 * k)], 0.0013 * k, 0.7 * k_, front)
            self._line(mix, [(sx * 0.0065 * k, ey + 0.012 * k), (sx * 0.0058 * k, ey + 0.020 * k), (sx * 0.0072 * k, ey + 0.028 * k)], 0.0009 * k,
                       0.6 * k_, front)
            self._line(mix, [(sx * (ex - 0.015 * k), ey - 0.010 * k), (sx * (ex - 0.004 * k), ey - 0.0155 * k), (sx * (ex + 0.010 * k), ey - 0.0135 * k)],
                       0.0009 * k, 0.45 * k_, front)
            if k_ > 0.5:
                self._line(mix, [(sx * (self.mx + 0.002 * k), my - 0.004 * k), (sx * (self.mx + 0.004 * k), my - 0.018 * k)], 0.001 * k, 0.5 * k_, front)

    def _scar(self, mix, sc, S):
        """sc: points (x, y) in metres from the point between the eyes, on the wearer's left with +x."""
        k = self.k
        pts = np.array([(a * k, self.ey + b * k) for a, b in sc])
        lo, hi = pts.min(0) - 0.006 * k, pts.max(0) + 0.006 * k
        x, y, z = self.p.T
        sel = np.nonzero((x > lo[0]) & (x < hi[0]) & (y > lo[1]) & (y < hi[1]) & (z > 0.03 * k))[0]
        d, t = self._polyline(sel, pts)
        w = (0.0011 + 0.0007 * np.sin(t * 9)) * k * np.sin(np.clip(t, 0.04, 0.96) * math.pi) ** 0.4
        m = np.zeros(len(x))
        m[sel] = np.exp(-(d / (w * 2.2)) ** 2) * 0.45
        mix(m, S * np.array([0.62, 0.36, 0.33]))
        m[sel] = np.exp(-(d / w) ** 2) * 0.8
        mix(m, np.minimum(S * np.array([1.12, 0.98, 0.95]) + 0.03, 1))

    def brow_line(self, t):
        """Middle of the (left) brow at t 0..1 from its inner end, and its half height."""
        L, k = self.look, self.k
        t = np.asarray(t, float)
        x = self.ex + (-0.0185 + 0.0455 * L["brow_len"] * t) * k
        y = self.ey + (0.0180 + L["brow_y"] + 0.0068 * np.sin(np.pi * np.clip(t * 0.95, 0, 1) ** 0.85) - 0.0065 * t ** 3 + L["brow_tilt"] * (t - 0.35)) * k
        return x, y, 0.0049 * k * L["brow_w"] * (1 - 0.72 * t ** 1.6) * np.minimum(1, 0.6 + t * 6)

    def _brows(self, mix, front):
        L, k = self.look, self.k
        if not L["brow_k"]:
            return
        col = lin(L["brows"])
        rng = np.random.default_rng(L["seed"] + 77)
        x, y = self.p[:, 0], self.p[:, 1]
        total = np.zeros(len(x))
        for sx in (1, -1):
            X, Y, Hh = self.brow_line(np.linspace(0, 1, 24))
            lo = (X.min() - 0.005 * k, Y.min() - 0.009 * k)
            hi = (X.max() + 0.005 * k, Y.max() + 0.009 * k)
            sel = np.nonzero((x * sx > lo[0]) & (x * sx < hi[0]) & (y > lo[1]) & (y < hi[1]) & (front > 0.05))[0]
            q = np.stack([x[sel] * sx, y[sel]], 1)
            # a soft base ...
            t = np.clip((q[:, 0] - X[0]) / (X[-1] - X[0]), 0, 1)
            bx, by, bh = self.brow_line(t)
            v = (q[:, 1] - by) / np.maximum(bh, 1e-6)
            base = np.exp(-(np.abs(v) / 0.95) ** 3) * smooth(q[:, 0], X[0] - 0.001 * k, X[0] + 0.005 * k) * (1 - smooth(q[:, 0], X[-1] - 0.006 * k, X[-1] + 0.001 * k))
            m = base * min(0.86, 0.68 * L["brow_w"] ** 0.6)
            # ... and the hairs
            nh = int(200 * L["brow_w"] ** 0.5)
            for _ in range(nh):
                t0 = rng.uniform(0, 1) ** 1.1
                cx, cy, ch = self.brow_line(t0)
                o = np.array([cx, cy + rng.uniform(-0.85, 0.55) * ch])
                lean = math.radians(np.interp(t0, [0, 0.15, 0.4, 1.0], [82, 58, 26, -14]) + rng.normal(0, 9))
                ln = rng.uniform(0.0045, 0.0075) * k * (1 - 0.35 * t0)
                e = o + ln * np.array([math.cos(lean), math.sin(lean)])
                near = np.nonzero(np.abs(q - (o + e) / 2).max(1) < ln)[0]
                r = q[near] - o
                dd = e - o
                tt = np.clip(r @ dd / float(dd @ dd), 0, 1)
                dist = np.linalg.norm(r - tt[:, None] * dd, axis=1)
                w = 0.00038 * k * (1.1 - 0.7 * tt)
                m[near] = np.maximum(m[near], np.exp(-(dist / w) ** 2) * rng.uniform(0.7, 1.0))
            total[sel] = np.maximum(total[sel], m)
        mix(total * L["brow_k"], col)

    def _lids(self, mix, L):
        """The line of the lashes along the lids, a little make-up with liner > 0."""
        fig, d, k = self.fig, self.fig.d, self.k
        P = fig.P
        p = self.p
        from scipy.spatial import cKDTree
        for s, sx in (("l", 1), ("r", -1)):
            c = P[np.unique(d[f"quads_eye_{s}"])]
            c = (c.min(0) + c.max(0)) / 2
            for part, w, dark in (("up", 0.0013 + 0.0012 * L["liner"], 0.45 + 0.4 * L["lash"]), ("low", 0.0009 + 0.0005 * L["liner"], 0.12 + 0.35 * L["lash"])):
                roots = self.lash_roots(f"quads_lash_{part}_{s}", c)
                sel = np.nonzero((np.abs(p[:, 0] - c[0]) < 0.030 * k) & (np.abs(p[:, 1] - c[1]) < 0.02 * k) & (p[:, 2] > 0.04 * k))[0]
                # finely along the roots
                o = roots[np.argsort(roots[:, 0])]
                t = np.linspace(0, 1, 90)
                s_ = np.linspace(0, 1, len(o))
                fine = np.stack([np.interp(t, s_, o[:, q]) for q in range(3)], 1)
                dist = cKDTree(fine).query(p[sel])[0]
                m = np.zeros(len(p))
                m[sel] = np.exp(-(dist / (w * k)) ** 2) * dark
                mix(m, lin((44, 28, 24)))

    def lash_roots(self, name, c):
        d, P = self.fig.d, self.fig.P
        v = np.unique(d[name])
        r = np.linalg.norm(P[v] - c, axis=1)
        return P[v[r < r.min() + 0.4 * (r.max() - r.min())]]

    # -- eyes and mouth --------------------------------------------------------------------------------------------------------------
    def tiles(self, out):
        n, L = self.size, self.look
        rng = np.random.default_rng(L["seed"] + 9)
        Y, X = np.mgrid[0:n, 0:n]
        X, Y = (X + 0.5) / n, (Y + 0.5) / n

        def area(name, pad=1.12):
            cx, cy = TILE[name]
            u, v = (X - cx) / TILE_R, (cy - Y) / TILE_R
            m = (np.abs(u) < pad) & (np.abs(v) < pad)
            return u[m], v[m], m
        enc = lambda c: np.clip(c, 0, 1) ** (1 / 2.2)
        # the eye from the front: u to the wearer's left, v up, 1 = its radius
        u, v, m = area("eye")
        r = np.hypot(u, v)
        phi = np.arctan2(v, u)
        # life-size iris: 11.8 mm across an eye of 24 mm
        ir, pr = 0.47, 0.20
        C = np.tile(lin((214, 206, 196)), (len(u), 1))
        mix = lambda C, k, c: C * (1 - np.clip(k, 0, 1)[:, None]) + np.asarray(c) * np.clip(k, 0, 1)[:, None]
        C = mix(C, smooth(np.abs(u), 0.45, 1.0) * 0.45, lin((196, 140, 128)))
        veins = np.zeros(len(u))
        for _ in range(14):
            a, w = rng.uniform(0, 2 * math.pi), rng.uniform(0.010, 0.02)
            wob = 0.10 * np.sin(r * 9 + rng.uniform(0, 6))
            veins = np.maximum(veins, np.exp(-((np.angle(np.exp(1j * (phi - a - wob))) * r) / w) ** 2) * smooth(r, 0.55, 0.95))
        C = mix(C, veins * 0.30, lin((170, 70, 60)))
        base = lin(L["iris"])
        fib = sum(np.sin(phi * f + rng.uniform(0, 6) + 2.0 * np.sin(r * 11 + f)) for f in (23, 37, 61)) / 3
        q = np.clip((r - pr) / (ir - pr), 0, 1)
        iris = base[None] * (1.15 + 0.45 * fib - 0.35 * q)[:, None] * (1 + 0.6 * np.exp(-((v + 0.28) / 0.22) ** 2))[:, None]
        iris = iris * (1 - 0.8 * smooth(q, 0.78, 1.0))[:, None] + lin((120, 84, 44)) * (0.35 * np.exp(-((q - 0.12) / 0.14) ** 2))[:, None]
        C = mix(C, 1 - smooth(r, ir - 0.02, ir + 0.025), iris)
        C = mix(C, 1 - smooth(r, pr - 0.015, pr + 0.02), (0.004, 0.004, 0.004))
        C = C * (1 - 0.62 * smooth(v, 0.10, 0.62))[:, None]  # the shadow of the upper lid and the lashes
        rough = np.where(r < 0.55, 0.08, 0.16)
        out[m] = np.concatenate([enc(C), rough[:, None]], 1)
        # inside the mouth: dark towards the throat
        u, v, m = area("mouth")
        t = smooth(-u, -1, 1)[:, None]
        out[m] = np.concatenate([enc(lin((96, 34, 32)) * (1 - t) + lin((18, 6, 6)) * t), np.full((len(u), 1), 0.6)], 1)
        u, v, m = area("teeth")
        gap = np.zeros(len(u))
        for i in range(-5, 6):
            gap = np.maximum(gap, np.exp(-((u - i * 0.19) / 0.016) ** 2))
        C = np.tile(lin((214, 200, 172)), (len(u), 1)) * (0.92 + 0.10 * np.cos(u * 2.2))[:, None]
        C = C * (1 - 0.62 * smooth(np.abs(u), 0.45, 1.0))[:, None]
        C = mix(C, gap * 0.7, lin((92, 66, 48)))
        out[m] = np.concatenate([enc(C), np.full((len(u), 1), 0.25)], 1)
        u, v, m = area("tongue")
        C = np.tile(lin((168, 82, 78)), (len(u), 1)) * (0.8 + 0.25 * np.abs(u))[:, None]
        out[m] = np.concatenate([enc(C), np.full((len(u), 1), 0.35)], 1)
        cols = dict(zip(("beard_lo", "beard", "beard_hi"), self.beard_cols or ((30, 20, 18),) * 3), lash=(30, 20, 18))
        for name, col in cols.items():
            cx, cy = TILE[name]
            m = (np.abs(X - cx) < 0.047) & (np.abs(Y - cy) < 0.047)
            u = (X[m] - cx) / SMALL_R
            C = np.tile(lin(col), (len(u), 1))
            if name != "lash":  # single hairs side by side
                C = C * (0.72 + 0.56 * np.random.default_rng(L["seed"] + len(name)).uniform(0, 1, 24)[np.clip(((u + 1.2) / 2.4 * 24).astype(int), 0, 23)])[:, None]
            out[m] = np.concatenate([enc(C), np.full((len(u), 1), 0.7 if name == "lash" else 0.58)], 1)

    # -- the mesh ----------------------------------------------------------------------------------------------------------------------
    def parts(self, level, mood, shapes=tuple(EXPRESSIONS), lash_len=1.0, gone=None):
        """[(P, T, N, corner uv, class name, {shape: (dP, dN)})] of the whole face. mood: action units that are
        always on. gone(P): which triangles to leave out (under a hat or a mask)."""
        fig, d = self.fig, self.fig.d
        base = fig.P
        dm = units(fig, mood or {})
        P0 = base + dm
        moves = {n: units(fig, EXPRESSIONS[n]) for n in shapes}
        self.P0, self.moves = P0, moves
        out = []

        def emit(T, uvc, cls, extraN=None, lash=False):
            TN = T if extraN is None else np.concatenate([T, extraN])
            Q0 = self._lash(P0, T, lash_len) if lash else P0
            N0 = H.tri_normals(Q0, TN)
            sh = {}
            for n, dv in moves.items():
                Q = self._lash(P0 + dv, T, lash_len) if lash else P0 + dv
                sh[n] = ((Q - Q0)[T].reshape(-1, 3), (H.tri_normals(Q, TN) - N0)[T].reshape(-1, 3))
            out.append((Q0, T, N0, uvc, cls, sh))
        T = fig.tris("head", level)
        if gone is not None:
            T = T[~gone(base)[T].all(1)]
        inside = d["inner"][T].any(1)
        uv = self.uv(base)
        c = uv[T].copy()
        wrap = np.ptp(c[:, :, 0], axis=1) > 0.5
        c[wrap] = np.where((c[wrap][:, :, :1] < 0.5), c[wrap] + (1.0, 0.0), c[wrap])
        # the inside of the mouth and of the lids: how far behind the lips it lies
        cx, cy = TILE["mouth"]
        zz = base[:, 2]
        t = np.clip((self.nz - 0.012 * self.k - zz) / (0.045 * self.k), 0, 1)
        eyeside = np.abs(base[:, 1] - self.ey) < 0.02 * self.k
        t = np.where(eyeside, 0.05, t)
        m = np.stack([cx + (t * 2 - 1) * TILE_R * 0.9, np.full(len(t), cy)], 1)
        c[inside] = m[T[inside]]
        throat = inside & ~eyeside[T].any(1)
        near = fig.tris("chest", 0)
        emit(T[~throat], c[~throat].reshape(-1, 2), "skin", np.concatenate([T[throat], near]))
        emit(T[throat], c[throat].reshape(-1, 2), "mouth", np.concatenate([T[~throat], near]))
        # the cheeks and lips from inside: seen past the teeth when the mouth is wide open
        k = self.k
        mid = base[T].mean(1)
        lining = T[~inside & (np.abs(mid[:, 0]) < 0.047 * k) & (np.abs(mid[:, 1] - self.my) < 0.036 * k) & (mid[:, 2] > 0.030 * k)][:, ::-1]
        emit(lining, np.tile((cx + 0.35 * TILE_R, cy), (len(lining) * 3, 1)), "mouth")
        lv = 0 if level <= 1 else 1
        for s in ("l", "r"):
            T = fig.tris(f"eye_{s}", lv)
            v = np.unique(d[f"quads_eye_{s}"])
            ctr = (base[v].min(0) + base[v].max(0)) / 2
            r = float((base[v].max(0) - base[v].min(0)).max() / 2)
            q = (base - ctr) / r
            q = q[:, :2] * np.minimum(1, 1 / np.maximum(np.hypot(q[:, 0], q[:, 1]), 1e-6))[:, None]
            c = np.array(TILE["eye"]) + q * (TILE_R, -TILE_R)
            T = T[(base[T][:, :, 2].mean(1) > ctr[2])]
            emit(T, c[T].reshape(-1, 2), "eye")
        for g in ("teeth_up", "teeth_low"):
            T = fig.tris(g, 0)
            v = np.unique(T)
            w = np.abs(base[v, 0]).max()
            T = T[np.abs(base[T][:, :, 0]).mean(1) < 0.86 * w]  # the last ones would show at the corners of the mouth
            c = np.stack([TILE["teeth"][0] + base[:, 0] / w * TILE_R * 0.95, np.full(len(base), TILE["teeth"][1])], 1)
            emit(T, c[T].reshape(-1, 2), "mouth")
        T = fig.tris("tongue", lv)
        w = np.abs(base[np.unique(T), 0]).max()
        c = np.stack([TILE["tongue"][0] + base[:, 0] / w * TILE_R * 0.9, np.full(len(base), TILE["tongue"][1])], 1)
        emit(T, c[T].reshape(-1, 2), "mouth")
        if level <= 1:
            for s in ("l", "r"):
                T = H.quads_to_tris(d[f"quads_lash_up_{s}"])
                emit(T, np.tile(TILE["lash"], (len(T) * 3, 1)), "hair", lash=True)
        return out

    def _lash(self, P, T, k):
        """Lashes drawn shorter (k < 1) towards the lid."""
        if k == 1.0:
            return P
        v = np.unique(T)
        c = P[v].mean(0)
        s = "l" if c[0] > 0 else "r"
        e = P[np.unique(self.fig.d[f"quads_eye_{s}"])]
        e = (e.min(0) + e.max(0)) / 2
        r = np.linalg.norm(P[v] - e, axis=1)
        root = v[r < r.min() + 0.4 * (r.max() - r.min())]
        from scipy.spatial import cKDTree
        near = cKDTree(P[root]).query(P[v])[1]
        Q = P.copy()
        Q[v] = P[root][near] + (P[v] - P[root][near]) * k
        return Q


def g2(a, b):
    return np.exp(-(a * a + b * b))
