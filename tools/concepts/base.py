"""Shared parts of the concept figures (mockups for a fifth fighter), made with the game's own character generator.
The finished figures go to build/concepts (or $CONCEPTS_OUT)."""
import inspect
import math
import os
import sys

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.abspath(os.environ.get("CONCEPTS_OUT") or os.path.join(ROOT, "build", "concepts"))
os.makedirs(os.path.join(OUT, "glb"), exist_ok=True)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np  # noqa: E402

import glb  # noqa: E402

# colours only these figures need (appended, so that no other colour's cell moves)
glb.PALETTE.update({
    "navy": (40, 50, 78), "navy_dark": (25, 31, 50), "suede_sheep": (112, 78, 52), "suede_sheep_dark": (76, 52, 36),
    "fur_fleece": (206, 190, 160), "fur_fleece_dark": (168, 148, 116), "canvas_jute": (176, 148, 98), "canvas_jute_dark": (120, 98, 62),
    "canvas_owl": (128, 116, 96), "canvas_owl_dark": (80, 73, 62), "canvas_owl_light": (190, 178, 152),
    "rubber_red": (112, 38, 30), "brass_helmet": (196, 150, 66), "brass_helmet_dark": (132, 96, 42),
    "glass_serum": (110, 170, 90), "glass_clear": (170, 190, 195), "canvas_hose": (188, 176, 146), "canvas_hose_dark": (140, 128, 104),
    "paint_cream": (222, 212, 184), "blood_dry": (96, 14, 16), "coat_white": (214, 210, 200), "coat_white_dark": (170, 166, 156), "soldier_mark": (196, 192, 180), "hair_blonde": (164, 126, 78), "hair_blonde_hi": (204, 168, 112), "hair_blonde_lo": (120, 88, 52),
    "hair_fair": (196, 178, 146), "hair_fair_hi": (224, 210, 182), "hair_fair_lo": (150, 132, 102), "lens_shard": (120, 136, 138), "silk_black": (26, 26, 32), "lens_blue": (52, 66, 82),
})
glb.PAL_INDEX.update(glb._palette_index())
assert len(glb.PALETTE) <= 256
glb._PAL_PNG, glb._PAL_SIZE = glb.palette_png()

import faces  # noqa: E402
import gen_character_shading as CS  # noqa: E402
import gen_characters as C  # noqa: E402
import gen_characters_extra as X  # noqa: E402
import gen_recruits as N  # noqa: E402
import gen_roster as V  # noqa: E402
import tailor  # noqa: E402
from gen_characters import (Body, armband, bandolier, buckle, canteen, collar, frame, holster, lapels, make_skeleton, mask_case, merge,  # noqa: E402,F401
                            place, pouch, sect, torso_strap, weapon_origin, wrap, blade_sec, edged, SINGLE_EDGE, DOUBLE_EDGE, diamond,
                            breathe_overlay, LEGS_STANCE, LEGS_WIDE, LEGS_SQUAT, sweep_arm, kerchief, shoulder_boards, collar_tabs)
from gen_roster import posed, whistle, twisted_bun  # noqa: E402,F401
from glb import Anim, normalize, rot_x, rot_y, rot_z, v3, write_character  # noqa: E402,F401
from hair import direction  # noqa: E402,F401

CS.class_map().save(os.path.join(OUT, "classes.png"))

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


def still(name, pose, breathe=1.4, length=1.0):
    a = Anim(name, length, pose, loop=True)
    a.chain = None
    if breathe:
        a.overlay(breathe_overlay(length, amt=breathe))
    return a


def save(name, sk, b, pose, breathe=1.4):
    path = os.path.join(OUT, "glb", name + ".glb")
    write_character(path, sk, b.g, [still("pose", pose, breathe)])
    print(name, "->", path, sum(len(a[0]) for a in b.g.arrays().values()) // 3, "tris", flush=True)


def blob(b, c, radii, rot, color, joint, mat="cloth", rings=4, segs=8):
    """An ellipsoid turned by rot."""
    b.g.push(rot=rot, offset=b.sc(c))
    try:
        b.ball((0, 0, 0), radii, color, joint, mat, rings=rings, segs=segs)
    finally:
        b.g.pop()


def wool(b, pts, r, joint, color="fur_fleece", seed=1, k=(0.75, 1.3), flat=0.75, segs=8):
    """Fleece: overlapping tufts along points (point, outward direction)."""
    g = np.random.default_rng(seed)
    for p, n in pts:
        n = normalize(v3(n))
        q = v3(p) + n * r * g.uniform(-0.15, 0.25) + g.normal(0, r * 0.18, 3)
        f = g.uniform(*k, 3) * r
        blob(b, q, (f[0], f[1], f[2] * flat), frame(n, (0, 1, 0) if abs(n[1]) < 0.9 else (0, 0, 1)) @ rot_z(g.uniform(0, 3)), color,
             joint(q) if callable(joint) else joint, segs=segs)


def fleece(b, chunks, joint, r=0.011, per=5200, color="fur_fleece", seed=1, keep=None, dark=0.3):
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
                 color + "_dark" if g.random() < dark else color, j, segs=7, rings=3)


def main(name, build, poses, breathe=1.4, clear=True):
    """Builds the poses named on the command line (or all of them). clear=False: the pose stays exactly as written (props stand in its world)."""
    if not clear:
        import clearance
        clearance.apply = lambda skel, frames, *a, **k: frames
    want = [a for a in sys.argv[1:] if a in poses] or list(poses)
    for w in want:
        sk, b = build(w)
        save(f"{name}_{w}", sk, b, poses[w], breathe)
