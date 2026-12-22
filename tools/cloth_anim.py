"""How loose cloth and hair move: coats, capes, aprons, scarf ends and ponytails hang from chains of bones
(coat_fl1 - coat_fl2, cape_a1 - a2 - a3, scarf_1 - scarf_2, hair_1 - hair_2 ...), and every animation gets their
motion from a small simulation when a character is written (glb.write_character).

Each chain is a string of points with the lengths of its bones. Gravity, the air (the wind of running, a light
breeze in the idle), a spring towards the shape the cloth was cut in and the points of the neighbouring chains act
on them; thighs, shins, hips and the back push them out. The result is baked: the game plays it like any other bone.

    skel.tips    {last bone of a chain: rest position of its end} (else the last link is as long as the one before)
    skel.solids  {bone: (radius at its start, radius at its end)} of the dressed body (people.People._measure)
"""
import math
import re

import numpy as np

# shape: pull of each link towards the cut of the cloth (1/s2); drag: how much the air takes it along (1/s); damp: its own
# stiffness against swinging (1/s); flutter: how much it flaps in the wind; hit: what it collides with; stretch: how
# far neighbouring chains let go of each other
KINDS = {
    "coat": dict(shape=(46.0, 20.0), drag=1.5, damp=2.2, flutter=0.5, hit=("hips", "thigh", "shin"), stretch=1.12),
    "cape": dict(shape=(30.0, 10.0, 5.0), drag=2.0, damp=1.8, flutter=0.8, hit=("torso", "hips", "thigh", "shin"), stretch=1.10),
    "apron": dict(shape=(36.0, 14.0), drag=1.5, damp=2.4, flutter=0.5, hit=("hips", "thigh", "shin"), stretch=1.05),
    "scarf": dict(shape=(5.0, 1.0), drag=3.6, damp=1.0, flutter=1.0, hit=("torso", "hips", "thigh"), stretch=1.1),
    "hair": dict(shape=(70.0, 26.0), drag=1.8, damp=2.6, flutter=0.45, hit=("torso",), stretch=1.1),
}
ORDER = {"coat": ("fl", "sl", "bl", "br", "sr", "fr")}
NAME = re.compile(r"^(coat|cape|apron|scarf|hair)_([a-z]*)(\d)$")
SUB = 6            # steps per frame
BREEZE = (0.25, 0.0, -0.45)


def chains(skel):
    """{kind: [[bone, bone ..] ..]} in the order they hang round the body."""
    if "thigh_L" not in skel.gpos:
        return {}
    found = {}
    for n in skel.names:
        m = NAME.match(n)
        if m:
            found.setdefault(m[1], {}).setdefault(m[2], []).append((int(m[3]), n))
    out = {}
    for kind, d in found.items():
        ids = [i for i in ORDER.get(kind, ()) if i in d] or sorted(d)
        out[kind] = [[n for _, n in sorted(d[i])] for i in ids]
    return out


def bones(skel):
    return {n for cs in chains(skel).values() for c in cs for n in c}


def _solids(skel, hit):
    """Capsules [(bone, start in the bone's frame, end, radius, radius)]."""
    S = getattr(skel, "solids", None) or {}
    g = skel.gpos
    k = float(g["head"][1]) / 1.57
    out = []
    for h in hit:
        if h in ("thigh", "shin"):
            for s in ("L", "R"):
                a, b = f"{h}_{s}", ("shin_" if h == "thigh" else "foot_") + s
                r = S.get(a, (0.092 * k, 0.066 * k) if h == "thigh" else (0.066 * k, 0.05 * k))
                out.append((a, np.zeros(3), g[b] - g[a], *r))
        elif h == "hips":
            r = S.get("hips", (0.12 * k, 0.12 * k))
            out.append(("hips", np.array([0.05 * k, 0.03 * k, 0.0]), np.array([-0.05 * k, 0.03 * k, 0.0]), *r))
        elif h == "torso":
            r = S.get("torso", (0.115 * k, 0.125 * k))
            out.append(("spine", np.array([0.06 * k, 0, 0.0]), np.array([0.075 * k, g["neck"][1] - g["spine"][1] - 0.06 * k, 0.0]), *r))
            out.append(("spine", np.array([-0.06 * k, 0, 0.0]), np.array([-0.075 * k, g["neck"][1] - g["spine"][1] - 0.06 * k, 0.0]), *r))
    return out


def _pose(skel, local, off):
    G, P = {}, {}
    for b in skel.names:
        p = skel.parent[b]
        if p is None:
            G[b], P[b] = local[b], skel.gpos[b] + off
        else:
            G[b] = G[p] @ local[b]
            P[b] = P[p] + G[p] @ skel.local(b)
    return G, P


def _arc(a, b):
    """Rotation matrix that turns direction a into b the shortest way."""
    a, b = a / max(np.linalg.norm(a), 1e-9), b / max(np.linalg.norm(b), 1e-9)
    v = np.cross(a, b)
    c = float(a @ b)
    if c < -0.9999:
        x = np.cross(a, (1.0, 0, 0) if abs(a[0]) < 0.9 else (0, 1.0, 0))
        x /= np.linalg.norm(x)
        return 2 * np.outer(x, x) - np.eye(3)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)


def _simulate(kind, A, T, O, C0, C1, R0, R1, L, near, wind, dt, loop, floor, gust, k):
    """Positions (frames, chains, links, 3). A: anchors, T: where the points would be if the cloth were stiff, O:
    outward directions, C0/C1/R0/R1: capsules, L: link lengths, near: distances to the next chain."""
    q = KINDS[kind]
    F, nc, m = T.shape[:3]
    shape = np.array(q["shape"][:m])[None, :, None]
    h = dt / SUB
    g = np.array([0.0, -9.81, 0.0]) * k
    dmp = math.exp(-q["damp"] * h)
    x = T[0].copy()
    v = np.zeros_like(x)
    X = np.zeros((F, nc, m, 3))
    dR = R1 - R0
    ncap = len(R0)

    def push(p, c0, c1, out, share=1.0):
        """Out of the capsules (p: (nc, 3))."""
        if not ncap:
            return p
        ab = c1 - c0
        t = np.clip(((p[:, None] - c0[None]) * ab[None]).sum(2) / np.maximum((ab * ab).sum(1), 1e-9)[None], 0, 1)
        d = p[:, None] - (c0[None] + t[..., None] * ab[None])
        r = R0[None] + dR[None] * t
        l = np.sqrt((d * d).sum(2))
        dep = r - l
        for c in np.nonzero((dep > 0).any(0))[0]:
            hit = dep[:, c] > 0
            n = d[hit, c] + out[hit] * (0.45 * r[hit, c])[:, None]   # always to the side it hangs on
            n /= np.maximum(np.sqrt((n * n).sum(1)), 1e-9)[:, None]
            p = p.copy()
            p[hit] += n * (dep[hit, c] * share)[:, None]
        return p

    def step(a, t_, o, c0, c1, w):
        nonlocal x, v
        acc = g + shape * (t_ - x) + q["drag"] * (w - v)
        v = (v + acc * h) * dmp
        y = x + v * h
        for _ in range(3):
            if near is not None and nc > 1:
                for i in range(m):
                    d = y[1:, i] - y[:-1, i]
                    l = np.sqrt((d * d).sum(1))
                    lim = near[:, i] * q["stretch"]
                    e = np.where(l > lim, l - lim, np.where(l < near[:, i] * 0.55, l - near[:, i] * 0.55, 0.0)) / np.maximum(l, 1e-6)
                    y[:-1, i] += d * (e * 0.35)[:, None]
                    y[1:, i] -= d * (e * 0.35)[:, None]
            prev = a
            for i in range(m):
                y[:, i] = push(y[:, i], c0, c1, o)
                mid = (y[:, i] + prev) / 2
                y[:, i] += (push(mid, c0, c1, o) - mid) * 1.4
                d = y[:, i] - prev
                l = np.sqrt((d * d).sum(1))
                y[:, i] = prev + d * (L[:, i] / np.maximum(l, 1e-6))[:, None]
                prev = y[:, i]
            low = y[..., 1] < floor
            if low.any():
                y[..., 1] = np.where(low, floor, y[..., 1])
        v = (y - x) / h
        sp = np.sqrt((v * v).sum(2, keepdims=True))
        v = v * np.minimum(1.0, 12.0 / np.maximum(sp, 1e-6))
        x = y

    def air(t):
        return wind[None, None] + gust(t)

    # hang still in the first pose, then run
    for i in range(int(0.9 / h)):
        step(A[0], T[0], O[0], C0[0], C1[0], air(0.0))
        if i % 4 == 0:
            v *= 0.9
    last = F - 1 if loop else F
    passes = 3 if loop else 1
    X[0] = x
    for p in range(passes):
        for i in range(0 if p else 1, last + (1 if loop and p < passes - 1 else 0)):
            i1 = i % (F - 1) if loop else i
            i0 = (i1 - 1) % (F - 1) if loop else i1 - 1
            for s in range(SUB):
                u = (s + 1) / SUB
                mix = lambda B: B[i0] * (1 - u) + B[i1] * u
                step(mix(A), mix(T), mix(O), mix(C0), mix(C1), air(((i0 if i1 else i1 - 1) + u) * dt))
            X[i1] = x
    if loop:
        X[F - 1] = X[0]
    else:  # the last pose is often held: let the cloth come to rest in it
        n = min(F - 1, max(1, int(round(0.28 / dt))))
        for i in range(int(1.2 / h)):
            step(A[-1], T[-1], O[-1], C0[-1], C1[-1], air(F * dt))
            if i % 4 == 0:
                v *= 0.93
        for i in range(F - 1 - n, F):
            t = (i - (F - 1 - n)) / n
            t = t * t * (3 - 2 * t)
            X[i] = X[i] * (1 - t) + x * t
    return X


def apply(skel, frames, an, speed=None):
    """New frames [(local rotations, root offset)] with the chains' bones set. speed: how fast the animation
    walks or runs (m/s), the wind it makes."""
    cs = chains(skel)
    if not cs or len(frames) < 2:
        return frames
    F = len(frames)
    dt = an.length / (F - 1)
    k = float(skel.gpos["head"][1]) / 1.57
    poses = [_pose(skel, *f) for f in frames]
    g = skel.gpos
    tips = getattr(skel, "tips", None) or {}
    sp = float(speed or 0.0) if an.loop else float(an.meta.get("wind", 0.0))
    out = [(dict(l), o) for l, o in frames]
    for kind, rows in cs.items():
        q = KINDS[kind]
        m = max(len(c) for c in rows)
        nc = len(rows)
        rest = np.zeros((nc, m + 1, 3))
        for i, c in enumerate(rows):
            pts = [g[b] for b in c]
            pts.append(tips.get(c[-1], pts[-1] + (pts[-1] - pts[-2]) if len(pts) > 1 else pts[-1] - np.array([0, 0.3 * k, 0])))
            rest[i, :len(pts)] = pts
        par = [skel.parent[c[0]] for c in rows]
        A = np.array([[P[c[0]] for c in rows] for G, P in poses])
        T = np.array([[P[p] + (rest[i, 1:] - g[p]) @ G[p].T for i, p in enumerate(par)] for G, P in poses])
        o = rest[:, 1] - np.array([0, 0, 0.0])
        o = np.stack([o[:, 0], np.zeros(nc), o[:, 2]], 1)
        if kind in ("scarf", "hair", "cape"):
            o = np.repeat([[0.0, 0.0, -1.0]], nc, 0)
        o /= np.maximum(np.linalg.norm(o, axis=1, keepdims=True), 1e-9)
        O = np.array([[G[p] @ o[i] for i, p in enumerate(par)] for G, P in poses])
        caps = _solids(skel, q["hit"])
        C0 = np.array([[P[b] + G[b] @ a for b, a, *_ in caps] for G, P in poses])
        C1 = np.array([[P[b] + G[b] @ e for b, _, e, *_ in caps] for G, P in poses])
        R0, R1 = np.array([c[3] for c in caps]), np.array([c[4] for c in caps])
        # nothing may stick in the body at rest already
        pts = np.concatenate([rest[:, 1:].reshape(-1, 3), ((rest[:, 1:] + rest[:, :-1]) / 2).reshape(-1, 3)])
        for j, (b, a, e, r0, r1) in enumerate(caps):
            p0, ab = g[b] + a, e - a
            t = np.clip((pts - p0) @ ab / max(ab @ ab, 1e-9), 0, 1)
            d = np.linalg.norm(pts - (p0 + t[:, None] * ab), axis=1) - 0.002
            f = min(1.0, float((d / (r0 + (r1 - r0) * t)).min()))
            R0[j], R1[j] = R0[j] * max(f, 0.3), R1[j] * max(f, 0.3)
        L = np.linalg.norm(rest[:, 1:] - rest[:, :-1], axis=2)
        near = np.linalg.norm(rest[1:, 1:] - rest[:-1, 1:], axis=2) if nc > 1 and kind in ("coat", "cape") else None
        wind = np.array([0.0, 0.0, -sp]) + np.array(BREEZE) * (1.0 if abs(sp) < 1 else 0.4)
        cyc = lambda f: max(1, round(f * an.length)) / an.length if an.loop else f
        f1, f2 = cyc(0.7 + 0.42 * abs(sp)), cyc(0.4 + 0.27 * abs(sp))
        amp = q["flutter"] * (0.55 + 0.42 * abs(sp))
        ph = np.arange(nc)[:, None] * 1.7 + np.arange(m)[None] * -1.35

        def gust(t):
            a, b = 2 * math.pi * f1 * t + ph, 2 * math.pi * f2 * t + ph * 0.6 + 1.0
            return amp * np.stack([0.9 * np.sin(b), 0.8 * np.sin(a), 0.6 * np.sin(a + 1.3)], 2)
        X = _simulate(kind, A, T, O, C0, C1, R0, R1, L, near, wind, dt, an.loop, 0.014 * k, gust, k)
        for f in range(F):
            G, P = poses[f]
            local = out[f][0]
            for i, c in enumerate(rows):
                Gp = G[par[i]]
                Gb = Gp
                a = A[f, i]
                for j, b in enumerate(c):
                    d0 = Gb @ (rest[i, j + 1] - rest[i, j])
                    Gn = _arc(d0, X[f, i, j] - a) @ Gb
                    local[b] = Gb.T @ Gn
                    Gb = Gn
                    a = X[f, i, j]
    return out
