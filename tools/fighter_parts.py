"""Parts shared by the five fighters who joined later (Halina, the Nobody, August, Runa and Radek) and their concept
figures (tools/concepts): chains, rings, stencilled numbers, fleece, paint on a face, the soldiers' rifle with its bolt
knob where it belongs."""
import math

import numpy as np

import faces
import gen_characters as C
import glb
from gen_characters import frame, run_overlay, weapon_origin
from glb import Anim, euler_deg, normalize, rot_z, v3

# something painted on a face on top of the usual look, by the look's seed: fn(face, colour, roughness)
PAINT = {}
_paint = faces.Face.paint


def _painted(self):
    c, r = _paint(self)
    fn = PAINT.get(self.look["seed"])
    return fn(self, c, r) if fn else (c, r)


faces.Face.paint = _painted


def spline(pts, k=8):
    return np.array(C.H_spline([v3(p) for p in pts], k))


def even(P, step):
    """Points at equal distances along a line."""
    P = np.asarray(P, float)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    n = max(2, int(round(d[-1] / step)) + 1)
    t = np.linspace(0, d[-1], n)
    return np.stack([np.interp(t, d, P[:, i]) for i in range(3)], 1)


def links(b, pts, joint, step=0.034, w=0.030, r=0.0052, color="steel_dark", smooth=8):
    """A chain of round-wire links along a curve."""
    P = even(spline(pts, smooth) if smooth else pts, step)
    ref = v3(0, 0, 1)
    s = None
    for i in range(len(P) - 1):
        a, c = P[i], P[i + 1]
        d = normalize(c - a)
        if s is None:
            s = np.cross(d, ref) if abs(d @ ref) < 0.9 else np.cross(d, v3(1, 0, 0))
        s = normalize(s - d * (s @ d))
        u = s if i % 2 == 0 else np.cross(d, s)
        m = (a + c) / 2
        q = [m + d * math.cos(t) * step * 0.82 + u * math.sin(t) * w / 2 for t in np.linspace(0, 2 * math.pi, 11)]
        b.tube_path(q + [q[1]], [r] * 12, color, joint, "metal", sides=6)
    return P


def ring(b, c, n, R, r, color, joint, mat="metal", segs=26, sides=8, a0=0.0, a1=360.0):
    """A ring (or part of one) of round wire: centre c, axis n."""
    F = frame(normalize(v3(n)), (0, 1, 0) if abs(normalize(v3(n))[1]) < 0.9 else (0, 0, 1))
    q = [v3(c) + F @ v3(R * math.cos(t), R * math.sin(t), 0) for t in np.radians(np.linspace(a0, a1, segs + 1))]
    full = a1 - a0 >= 360
    b.tube_path(q + ([q[1]] if full else []), [r] * (len(q) + (1 if full else 0)), color, joint, mat, sides=sides, cap0=not full)


DIGITS = {
    "0": [[(0.5, 1), (0.12, 0.82), (0, 0.5), (0.12, 0.18), (0.5, 0), (0.88, 0.18), (1, 0.5), (0.88, 0.82), (0.5, 1)]],
    "3": [[(0.04, 0.9), (0.4, 1), (0.82, 0.92), (0.92, 0.74), (0.74, 0.56), (0.4, 0.52)], [(0.74, 0.54), (0.98, 0.32), (0.84, 0.08), (0.45, 0), (0.03, 0.1)]],
    "7": [[(0.0, 0.96), (0.98, 0.96), (0.42, 0.0)]],
    "9": [[(0.95, 0.72), (0.80, 0.50), (0.45, 0.42), (0.12, 0.56), (0.04, 0.78), (0.24, 0.96), (0.60, 1.0), (0.90, 0.88), (0.97, 0.62), (0.80, 0.24), (0.42, 0.0)]],
}


def service_rifle(b, cloth=None):
    """The soldiers' rifle, its bolt knob on the bolt."""
    ball = b.ball

    def fixed(c, *a, **k):
        o = weapon_origin(b)
        d = v3(c) - o
        if abs(d[2] - 0.03) < 1e-6 and abs(d[1] - 0.085) < 1e-6:
            c = o + v3(-0.050, 0.023, 0.03)
        ball(c, *a, **k)
    b.ball = fixed
    try:
        C.rifle(b, cloth=cloth)
    finally:
        b.ball = ball


def stencil(b, text, x, y, h, color, joint, inflate=0.004, side=1, w=None, gap=0.3, wid=0.6, t=0.0016):
    """A number sprayed on cloth: x, y = its middle, h = its height."""
    w = w or h * 0.17
    n = len(text)
    W = h * wid
    tot = n * W + (n - 1) * W * gap
    for i, ch in enumerate(text):
        x0 = -tot / 2 + i * W * (1 + gap)
        for line in DIGITS[ch]:
            for (ax, ay), (bx, by) in zip(line[:-1], line[1:]):
                q = []
                for px, py in ((ax, ay), (bx, by)):
                    q.append(b.on(x + side * (x0 + px * W), y + (py - 0.5) * h, side, inflate))
                (p0, F0), (p1, F1) = q
                d = normalize(p1 - p0) * w * 0.32
                b.seg(p0 - d, p1 + d, w, t, color, joint, out=tuple(F0[:, 2] + F1[:, 2]), bevel=0.0)


def lumpy(geo, color, amount=0.004, freq=70.0, seed=3, mat="cloth"):
    """Wool: pushes every vertex of a colour in and out along its normal."""
    u = np.array(glb.pal_uv(color))
    for ch in geo.chunks.get(mat, []):
        uv = ch.get("uv")
        if uv is None or len(uv) == 0:
            continue
        on = np.all(np.abs(np.asarray(uv) - u) < 1e-4, axis=1)
        if on.any():
            P = np.asarray(ch["pos"], float)
            k = faces.noise(P[on], freq, seed) * 0.65 + faces.noise(P[on], freq * 2.1, seed + 5) * 0.35 - 0.42
            P[on] += np.asarray(ch["nrm"], float)[on] * (amount * 2 * k)[:, None]
            ch["pos"] = P.astype(np.asarray(ch["pos"]).dtype)


def blob(b, c, radii, rot, color, joint, mat="cloth", rings=4, segs=8):
    """An ellipsoid turned by rot."""
    b.g.push(rot=rot, offset=b.sc(c))
    try:
        b.ball((0, 0, 0), radii, color, joint, mat, rings=rings, segs=segs)
    finally:
        b.g.pop()


def wool(b, pts, r, joint, color="fur_fleece", seed=1, k=(0.75, 1.3), flat=0.75, segs=8, rings=4):
    """Fleece: overlapping tufts along points (point, outward direction)."""
    g = np.random.default_rng(seed)
    for p, n in pts:
        n = normalize(v3(n))
        q = v3(p) + n * r * g.uniform(-0.15, 0.25) + g.normal(0, r * 0.18, 3)
        f = g.uniform(*k, 3) * r
        blob(b, q, (f[0], f[1], f[2] * flat), frame(n, (0, 1, 0) if abs(n[1]) < 0.9 else (0, 0, 1)) @ rot_z(g.uniform(0, 3)), color,
             joint(q) if callable(joint) else joint, segs=segs, rings=rings)


def fleece(b, chunks, joint, r=0.011, per=5200, color="fur_fleece", seed=1, keep=None, dark=0.3, segs=7):
    """Tufts all over the outside of pieces just made (chunks of the mesh, in the figure's space): per = how many to the square metre."""
    g = np.random.default_rng(seed)
    import people
    for ch in chunks:
        P = np.asarray(ch["pos"], float).reshape(-1, 3, 3) / b.s
        N = np.asarray(ch["nrm"], float).reshape(-1, 3, 3).mean(1)
        A = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) / 2
        n = int(A.sum() * per)
        for t in g.choice(len(A), n, p=A / A.sum()):
            u, v = g.random(2)
            if u + v > 1:
                u, v = 1 - u, 1 - v
            q = P[t, 0] * (1 - u - v) + P[t, 1] * u + P[t, 2] * v
            if keep and not keep(q, N[t]):
                continue
            j = joint(q) if callable(joint) else joint
            if j in b._mann:
                q[1] = float(people.mannequin_y(q[1]))
            k = r * g.uniform(0.75, 1.3)
            blob(b, q + N[t] * k * 0.25, (k, k * g.uniform(0.8, 1.5), k * 0.8), frame(normalize(N[t]), (0, 1, 0) if abs(N[t][1]) < 0.9 else (0, 0, 1)) @ rot_z(g.uniform(0, 3)),
                 color + "_dark" if g.random() < dark else color, j, segs=segs, rings=3)


# ---------------------------------------------------------------------------------------------------------------------
# animation helpers
# ---------------------------------------------------------------------------------------------------------------------
class Grounded:
    """An overlay that keeps the feet of a move on the floor: the hips are set to the height the bent legs leave them, so
    no foot sinks in or floats. A pose that is written well above the floor (a jump) or lying down stays as it is."""
    BONES = ("hips", "thigh_L", "shin_L", "foot_L", "thigh_R", "shin_R", "foot_R")

    def __init__(self, an):
        self.an, self.sk = an, None

    def bind(self, sk):
        self.sk = sk
        self.k = float(sk.gpos["foot_L"][1]) / 0.10
        self.tracks = self.an.resolved(self.BONES)

    def _at(self, bone, t):
        e = np.array(Anim.sample(self.tracks[bone], t), float)
        for fn in self.an.overlays:
            d = fn(bone, t) if fn is not self else None
            if d is not None:
                e = e + np.array(d)
        return e

    def __call__(self, bone, t):
        if bone != "root" or self.sk is None:
            return None
        sk, k = self.sk, self.k
        H = euler_deg(*self._at("hips", t))
        up = float(H[1, 1])
        if up < 0.55:
            return None
        top = float(sk.gpos["hips"][1] + self._at("root", t)[1])
        low = 9.0
        for s in "LR":
            G, y = H, top
            for b, c in ((f"thigh_{s}", f"shin_{s}"), (f"shin_{s}", f"foot_{s}")):
                if b.startswith("thigh"):
                    y += float((G @ sk.local(b))[1])
                G = G @ euler_deg(*self._at(b, t))
                y += float((G @ sk.local(c))[1])
                if c.startswith("shin"):
                    low = min(low, y - 0.062 * k)          # the knee on the floor
            G = G @ euler_deg(*self._at(f"foot_{s}", t))
            for z, h in ((-0.055, 0.10), (0.085, 0.10), (0.165, 0.090)):
                low = min(low, y + float((G @ (v3(0, -h, z) * k))[1]))
        w = 1.0 if low <= 0.0 else 1.0 - min(1.0, max(0.0, (low - 0.10 * k) / (0.14 * k)))
        return (0.0, -low * w * min(1.0, (up - 0.55) / 0.25), 0.0)


def grounded(A, but=("idle", "run")):
    """Keeps the feet on the floor in all moves but those with a stride of their own."""
    for a in A:
        if a.name not in but:
            a.overlay(Grounded(a))
    return A


def lunge(front=78, knee=84, back=36, kback=26, turn=0.0, spread=9, lead="L", heel=0.0):
    """Legs of a step: `lead` in front, the other behind, for hips turned by `turn` (so that the step still goes straight
    ahead). heel: how far the rear heel comes off the ground (degrees)."""
    o = "R" if lead == "L" else "L"
    a = 1 if lead == "L" else -1
    return {f"thigh_{lead}": (-front, -turn, a * spread), f"shin_{lead}": (knee, 0, 0), f"foot_{lead}": (front - knee, 0, 0),
            f"thigh_{o}": (back, -turn * 0.55, -a * spread), f"shin_{o}": (kback, 0, 0), f"foot_{o}": (-(back + kback) + heel, 0, 0)}


def torso(turn=0.0, lean=0.0, twist=0.0, root=(0, 0, 0), look=0.0, nod=0.0):
    """Hips turned by `turn`, the chest by `twist` more, leaning forward by `lean`; the head looks to `look` (0: straight ahead)."""
    y = turn + twist - look
    return {"root": root, "hips": (0, turn, 0), "spine": (lean * 0.75, twist * 0.45, 0), "chest": (lean * 0.25, twist * 0.55, 0),
            "neck": (0, -y * 0.42, 0), "head": (-lean * 0.62 + nod, -y * 0.5, 0)}


def scaled_roots(A, k):
    """The root offsets grow with a figure built at scale k."""
    for a in A:
        a.base["root"] = tuple(x * k for x in a.base.get("root", (0, 0, 0)))
        a.keys = [(t, {b: (tuple(x * k for x in v) if b == "root" else v) for b, v in p.items()}, e) for t, p, e in a.keys]
    return A


def stride_keys(a, t0, t1, pose, cycle=0.40, turn=0.0, z=(0.0, 0.0), step=0.04, drop=0.0, amp=62, knee=96, spread=5.0, start=0.08):
    """Keys of a run inside a move: `pose` for the upper body, the legs from a stride, turned against hips that are turned by
    `turn`; z: how far the body gets away from its place meanwhile (the game moves the fighter)."""
    ro = run_overlay(cycle, amp=amp, knee=knee, bob=0.04, arm=0, twist=0, lean=0, duty=0.26, speed=8.0)
    n = max(2, int(round((t1 - t0) / step)))
    for i in range(n + 1):
        t = t0 + (t1 - t0) * i / n
        u = (t - t0) / cycle + start
        legs, low = {}, []
        for s, du in (("L", 0.0), ("R", 0.5)):
            th, kn, ft = ro.leg(u + du)
            legs[f"thigh_{s}"], legs[f"shin_{s}"], legs[f"foot_{s}"] = (th, -turn, (1 if s == "L" else -1) * spread), (kn, 0, 0), (ft, 0, 0)
            low.append(0.425 * (1 - math.cos(math.radians(th))) + 0.43 * (1 - math.cos(math.radians(th + kn))))
        a.key(round(t, 4), {**pose, **legs, "root": (0, -min(low) - drop, z[0] + (z[1] - z[0]) * i / n)}, "smooth")
