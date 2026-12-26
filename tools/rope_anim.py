"""How hoses and chains move: a line of bones that hangs from a point of the body. Its motion comes from a small simulation
when a character is written (glb.write_character), like that of loose cloth (cloth_anim), and is baked: the game plays it like
any other bone.

    skel.ropes = [Rope(...)]     the bones themselves are made with chain_bones()

A rope is tied at its start. Its end is tied as well (a hose: Rope.ties), hangs free, or is led (a chain that is swung:
Rope.led, see lead()).
"""
import math

import numpy as np

SUB = 8          # steps per frame
ROUNDS = 14      # how often the lengths are put right per step


def chain_bones(sk, name, parent, pts):
    """Adds the bones name1 .. nameN (one per link) from a line of points on the figure (already scaled)."""
    out = []
    for i, p in enumerate(pts[:-1]):
        out.append(f"{name}{i + 1}")
        sk.add(out[-1], parent if i == 0 else out[-2], p)
    return out


class Rope:
    """bones: the links from the start to the end; end: where the last one ends at rest.
    ties: [(bone, point on the figure at rest, the way the rope runs into it at rest)]: what its end is fixed to. With several
    of them pick(scales, frame) -> [weight ..] says which one holds it in a frame ({bone: [scale per frame]} are the bones an
    animation shows and hides).
    out: the way it leaves its start (at rest). top: how fast its points may get against the body (m/s). solids: [(bone, start, end, radius, radius)] in the bones' frames, what it lies
    against. bend: how far two links may fold up (0..2: the least distance of a point to the next but one, in links)."""

    def __init__(self, bones, end, ties=(), pick=None, out=None, solids=(), bend=1.72, damp=3.2, r=0.02, top=6.0, led=None):
        self.bones, self.end, self.ties, self.pick, self.out = list(bones), np.asarray(end, float), list(ties), pick, out
        self.solids, self.bend, self.damp, self.r, self.top, self.led = list(solids), bend, damp, r, top, led


def _arc(a, b):
    a, b = a / max(np.linalg.norm(a), 1e-9), b / max(np.linalg.norm(b), 1e-9)
    v, c = np.cross(a, b), float(a @ b)
    if c < -0.9999:
        x = np.cross(a, (1.0, 0, 0) if abs(a[0]) < 0.9 else (0, 1.0, 0))
        x /= np.linalg.norm(x)
        return 2 * np.outer(x, x) - np.eye(3)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)


def fit(x, a, b, L, rounds=40):
    """The points moved so that every link has its length again, from a on (and up to b, if it is tied there)."""
    x = x.copy()
    n = len(L)
    if b is not None and np.linalg.norm(b - a) > L.sum() * 0.999:       # out of reach: straight towards it
        d = (b - a) / np.linalg.norm(b - a)
        return np.vstack([a, a + np.cumsum(L)[:, None] * d])
    for _ in range(rounds if b is not None else 1):
        if b is not None:
            x[n] = b
            for i in range(n - 1, -1, -1):
                d = x[i] - x[i + 1]
                x[i] = x[i + 1] + d * (L[i] / max(np.linalg.norm(d), 1e-9))
        x[0] = a
        for i in range(n):
            d = x[i + 1] - x[i]
            x[i + 1] = x[i] + d * (L[i] / max(np.linalg.norm(d), 1e-9))
        if b is None or np.linalg.norm(x[n] - b) < 2e-4:
            break
    return x


def _simulate(rope, x0, L, A, A1, B, B1, C0, C1, R0, R1, dt, loop, floor, k, carry=None, loose=None):
    """Positions (frames, points, 3). A: its start, A1: its second point (or None), B, B1: its end and last but one. carry:
    [(rotation, place)] of the bone it hangs from: it is damped against that one's motion, not against the still air. loose: the
    frame from which on its end is tied to nothing any more."""
    F, n = len(A), len(L)
    h = dt / SUB
    g = np.array([0.0, -9.81 * k, 0.0]) * h * h
    keep = math.exp(-rope.damp * h)
    fold = rope.bend * 0.5 * (L[1:] + L[:-1])
    x, old = x0.copy(), x0.copy()
    free = np.ones(n + 1, bool)
    free[0] = False
    if A1 is not None:
        free[1] = False
    if B is not None:
        free[n] = False
        if B1 is not None:
            free[n - 1] = False
    inv = free.astype(float)
    even = [np.arange(s, n, 2) for s in (0, 1)]
    third = [np.arange(s, n - 1, 3) for s in (0, 1, 2)]

    def pins(y, u, i0, i1):
        mix = lambda Z: Z[i0] * (1 - u) + Z[i1] * u
        y[0] = mix(A)
        if A1 is not None:
            y[1] = mix(A1)
        if B is not None and not free[n]:
            y[n] = mix(B)
            if B1 is not None:
                y[n - 1] = mix(B1)
        return mix(C0), mix(C1)

    def pull(y, i, j, want, least):
        d = y[j] - y[i]
        l = np.maximum(np.sqrt((d * d).sum(1)), 1e-9)
        w = inv[i] + inv[j]
        e = (l - want) / l / np.maximum(w, 1e-9)
        e = np.where((w > 0) & ((l < want) | (not least)), e, 0.0)
        y[i] += d * (e * inv[i])[:, None]
        y[j] -= d * (e * inv[j])[:, None]

    drift = np.zeros((F, 4, 3))                                             # per step of a frame: how the carrier takes a point along
    if carry is not None:
        for i in range(1, F):
            G0, P0 = carry[i - 1]
            G1, P1 = carry[i]
            M = G1 @ G0.T - np.eye(3)
            drift[i, :3], drift[i, 3] = M / SUB, (P1 - G1 @ G0.T @ P0) / SUB
    still = np.zeros((4, 3))

    ground = floor if np.isscalar(floor) else float(floor[0])        # (or one height for each frame)

    def step(u, i0, i1):
        nonlocal x, old
        D = drift[i1] if i1 != i0 else still
        w = x @ D[:3].T + D[3]                                              # the carrier's own step here
        v = np.sqrt((w * w).sum(1))
        w = w * np.minimum(1.0, 7.0 * h / np.maximum(v, 1e-9))[:, None]
        y = x + w + (x - old - w) * keep + g
        y = np.where(free[:, None], y, x)
        c0, c1 = pins(y, u, i0, i1)
        ab = c1 - c0
        aa = np.maximum((ab * ab).sum(1), 1e-9)
        for it in range(ROUNDS):
            for s in even:
                pull(y, s, s + 1, L[s], False)
            for s in third:
                pull(y, s, s + 2, fold[s], True)
            if it % 3 == 2 or it == ROUNDS - 1:
                if len(R0):
                    t = np.clip(((y[:, None] - c0[None]) * ab[None]).sum(2) / aa[None], 0, 1)
                    d = y[:, None] - (c0[None] + t[..., None] * ab[None])
                    l = np.maximum(np.sqrt((d * d).sum(2)), 1e-9)
                    dep = np.maximum(R0[None] + (R1 - R0)[None] * t - l, 0) * inv[:, None]
                    c = dep.argmax(1)
                    q = np.arange(n + 1)
                    y += d[q, c] * (dep[q, c] / l[q, c])[:, None]
                y[:, 1] = np.where(free, np.maximum(y[:, 1], ground), y[:, 1])
        v = y - x - w
        s = np.sqrt((v * v).sum(1))
        far = s > rope.top * h
        if far.any():
            v[far] *= (rope.top * h / s[far])[:, None]
        old, x = y - v - w, y

    for i in range(int(1.0 / h)):                                          # hangs still in the first pose
        step(1.0, 0, 0)
        if i % 5 == 0:
            old = x.copy()
    X = np.zeros((F, n + 1, 3))
    X[0] = x
    last = F - 1
    for p in range(3 if loop else 1):
        for i in range(1, F):
            if i == loose:
                free[n - 1:], inv[n - 1:] = True, 1.0
            if not np.isscalar(floor):
                ground = float(floor[i])
            for s in range(SUB):
                step((s + 1) / SUB, i - 1, i)
            X[i] = x
        if loop and p < 2:                                                  # on from the last frame, which is the first
            X[0] = x
    if loop:
        e = X[last] - X[0]                                                  # whatever is left between the two is spread
        for i in range(F):
            X[i] += e * (0.5 - i / last) if last else 0
        X[last] = X[0]
    else:                                                                  # the last pose may be held: at rest in it
        m = min(last, max(1, int(round(0.30 / dt))))
        for i in range(int(getattr(rope, "rest", 1.0) / h)):
            step(1.0, last, last)
            if i % 5 == 0:
                old = x + (old - x) * 0.6 ** (240.0 * h)
        for i in range(last - m, F):
            t = (i - (last - m)) / m
            t = t * t * (3 - 2 * t)
            X[i] = X[i] * (1 - t) + x * t
    return X


def _untwist(D, Q, loop, wide=6):
    """A link carried along the rope can turn about its own length from one frame to the next when a loop swings over. That
    turn is spread over the frames before and after, so that nothing spins between two frames."""
    F, n = Q.shape[:2]
    if F < 4:
        return
    a = np.zeros((F, n))
    for f in range(1, F):
        for i in range(n):
            M = _arc(D[f - 1, i], D[f, i]) @ Q[f - 1, i]
            e = M.T @ Q[f, i]                                              # a turn about the link, seen in its own frame
            w = np.array([e[2, 1] - e[1, 2], e[0, 2] - e[2, 0], e[1, 0] - e[0, 1]])
            ang = math.acos(max(-1.0, min(1.0, (np.trace(e) - 1) / 2)))
            a[f, i] = math.copysign(ang, float(M @ w @ D[f, i]) or 1.0)
    T = np.cumsum(a, 0)
    k = 2 * wide + 1
    win = np.hanning(k + 2)[1:-1]
    win /= win.sum()
    for i in range(n):
        t = T[:, i]
        if loop:                                                            # once round it must come out the same
            turn = t[-1]
            p = np.concatenate([t[-1 - wide:-1] - turn, t, t[1:wide + 1] + turn])
        else:
            p = np.concatenate([np.full(wide, t[0]), t, np.full(wide, t[-1])])
        soft = np.convolve(p, win, "valid")
        for f in range(F):
            q = float(soft[f] - t[f])
            if abs(q) > 1e-4:
                x, y, z = D[f, i]
                K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
                Q[f, i] = (np.eye(3) + math.sin(q) * K + (1 - math.cos(q)) * K @ K) @ Q[f, i]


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


def apply(skel, frames, an, scales=None):
    """New frames [(local rotations, root offset)] with the bones of all ropes set."""
    ropes = getattr(skel, "ropes", None)
    if not ropes or len(frames) < 2:
        return frames
    F = len(frames)
    dt = an.length / (F - 1)
    g = skel.gpos
    k = float(g["head"][1]) / 1.57
    poses = [_pose(skel, *f) for f in frames]
    out = [(dict(l), o) for l, o in frames]
    for r in ropes:
        n = len(r.bones)
        rest = np.array([g[b] for b in r.bones] + [r.end])
        L = np.linalg.norm(rest[1:] - rest[:-1], axis=1)
        par = skel.parent[r.bones[0]]
        at = lambda b, p: np.array([P[b] + G[b] @ (np.asarray(p, float) - g[b]) for G, P in poses])
        A = at(par, rest[0])
        A1 = None if r.out is None else A + np.array([G[par] @ np.asarray(r.out, float) for G, P in poses]) * L[0]
        B = B1 = None
        if r.ties:
            W = np.ones((F, 1)) if r.pick is None else np.array([r.pick(scales or {}, f) for f in range(F)], float)
            W = W / np.maximum(W.sum(1, keepdims=True), 1e-9)
            if len(r.ties) > 1 and F > 4:                                   # from one hand to the other within a few frames
                Z = np.pad(W, ((1, 1), (0, 0)), mode="wrap" if an.loop else "edge")
                W = (Z[:-2] + 2 * Z[1:-1] + Z[2:]) / 4
            B = sum(W[:, i:i + 1] * at(b, p) for i, (b, p, _) in enumerate(r.ties))
            D = sum(W[:, i:i + 1] * np.array([G[b] @ np.asarray(d, float) for G, P in poses]) for i, (b, _, d) in enumerate(r.ties))
            B1 = B - D / np.maximum(np.linalg.norm(D, axis=1, keepdims=True), 1e-9) * L[-1]
        C0 = np.array([[P[b] + G[b] @ np.asarray(a, float) for b, a, *_ in r.solids] for G, P in poses]).reshape(F, -1, 3)
        C1 = np.array([[P[b] + G[b] @ np.asarray(e, float) for b, _, e, *_ in r.solids] for G, P in poses]).reshape(F, -1, 3)
        R0, R1 = np.array([s[3] for s in r.solids]) + r.r, np.array([s[4] for s in r.solids]) + r.r
        if r.led is not None:
            X = r.led(skel, r, an, frames, poses, rest, L, A)
        else:
            x0 = fit((rest - rest[0]) @ poses[0][0][par].T + A[0], A[0], None if B is None else B[0], L)
            X = _simulate(r, x0, L, A, A1, B, B1, C0, C1, R0, R1, dt, an.loop, r.r + 0.004, k, [(G[par], P[par]) for G, P in poses])
        D = np.zeros((F, n, 3))                                             # which way every link points
        Q = np.zeros((F, n, 3, 3))                                         # and how it is turned: carried along the rope link by link
        for f in range(F):
            X[f] = fit(X[f], A[f], None if B is None else B[f], L)
            Gb = poses[f][0][par]
            for i in range(n):
                d = X[f, i + 1] - X[f, i]
                D[f, i] = d / max(np.linalg.norm(d), 1e-9)
                Gb = Q[f, i] = _arc(Gb @ (rest[i + 1] - rest[i]), d) @ Gb
        _untwist(D, Q, an.loop)
        for f in range(F):
            Gb, local = poses[f][0][par], out[f][0]
            for i, b in enumerate(r.bones):
                local[b] = Gb.T @ Q[f, i]
                Gb = Q[f, i]
    return out


def tube(b, rope_pts, radius, color, bones, first=None, step=0.030, sides=10, colors=None, mat="cloth", cls=None):
    """The skin of a hose along its line at rest (points of the figure before scaling), bending softly from bone to bone.
    first: the bone its start is fixed to (the weights run over to it in the first half link). colors(row, rows): colour of
    single rings. Returns the smooth line."""
    import glb
    P = np.array([np.asarray(p, float) for p in rope_pts])
    names = b.sk.names
    n = len(P) - 1
    pts, S = [], []
    m = max(2, int(math.ceil(np.linalg.norm(P[1] - P[0]) / step)))
    for i in range(n):                                                      # a smooth line through the joints
        p0, p1, p2, p3 = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, n)]
        for q in range(m):
            t = q / m
            pts.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
            S.append(i + t)
    pts.append(P[n])
    S.append(float(n))
    pts = np.array(pts)
    k = len(pts)
    N, W = np.zeros((k, sides, 3)), np.zeros((k, len(names)))
    u = None
    a = np.linspace(0, 2 * math.pi, sides, endpoint=False)[:, None]
    for i in range(k):
        t = pts[min(i + 1, k - 1)] - pts[max(i - 1, 0)]
        t /= np.linalg.norm(t)
        if u is None:
            u = np.cross(t, (1.0, 0, 0) if abs(t[0]) < 0.9 else (0, 1.0, 0))
        u = u - t * (u @ t)
        u /= np.linalg.norm(u)
        N[i] = np.cos(a) * u + np.sin(a) * np.cross(t, u)
        c = S[i] - 0.5                                                      # the middle of link j is at j + 0.5
        j = int(math.floor(c))
        f = c - j
        f = f * f * (3 - 2 * f)
        for q, v in ((j, 1 - f), (j + 1, f)):
            W[i, names.index((first or bones[0]) if q < 0 else bones[min(q, n - 1)])] += v
    R = (pts[:, None] + N * (radius if np.ndim(radius) == 0 else np.asarray(radius, float)[:, None, None])) * b.s
    groups = {}
    for i in range(k - 1):
        col = colors(i, k - 1) if colors else color
        g = groups.setdefault(col, ([], [], []))
        for j in range(sides):
            e = (j + 1) % sides
            q = [(i, j), (i, e), (i + 1, e), (i + 1, j)]
            if np.cross(R[q[1]] - R[q[0]], R[q[2]] - R[q[0]]) @ N[i, j] < 0:
                q = q[::-1]
            for c in (0, 1, 2, 0, 2, 3):
                g[0].append(R[q[c]])
                g[1].append(N[q[c]])
                g[2].append(W[q[c][0]])
    for col, (p, nn, w) in groups.items():
        b.g.add_mesh(mat, np.array(p), np.array(nn), glb.pal_uv(col), np.array(w), cls)
        b.g.chunks[mat][-1]["gear"] = True
    return pts
