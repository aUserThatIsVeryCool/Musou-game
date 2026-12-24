"""How loose cloth and hair move: coats, capes, aprons, scarf ends and ponytails hang from chains of bones
(coat_fl1 - coat_fl2, cape_a1 - a2 - a3, scarf_1 .. scarf_4, hair_1 - hair_2 ...), and every animation gets their
motion from a small simulation when a character is written (glb.write_character).

Each chain is a string of points with the lengths of its bones. Gravity, the air (the wind of running, a light
breeze in the idle), a spring towards the shape the cloth was cut in and the points of the neighbouring chains act
on them; thighs, shins, hips and the back push them out. The result is baked: the game plays it like any other bone.

    skel.tips    {last bone of a chain: rest position of its end} (else the last link is as long as the one before)
    skel.solids  {bone: (radius at its start, radius at its end)} of the dressed body (people.People._measure)
    skel.limbs   the legs as they really are: [(bone, start in its frame, end, x axis, z axis, (half width, half depth) at
                 the start, at the end)]
    skel.loose   {kind: {what differs from KINDS}} for one figure (a heavy cloak, say)
    skel.cloth   {kind: (bone names, points of the cloth at rest, their weights)}: used to check that the finished cloth
                 does not cut into the legs in any frame; "back": the back and shoulders under a cape (clearance.Body)
"""
import math
import re

import numpy as np

# shape: pull of each link towards the cut of the cloth (1/s2); drag: how much the air takes it along (1/s); damp: its own
# stiffness against swinging (1/s); flutter: how much it flaps in the wind; hit: what it collides with; stretch: how
# far neighbouring chains let go of each other; cone: how far the first link may swing from the way it hangs, leaned
# outwards by the last number, and how far the next ones bend (degrees) - nothing winds itself round the wearer in a
# spin; pad: how far it stays off the legs, clear: how far at least once it is drawn
KINDS = {
    "coat": dict(shape=(46.0, 20.0), drag=1.5, damp=2.2, flutter=0.5, hit=("hips", "thigh", "shin"), stretch=1.12, cone=(78, 62, 0.5), pad=0.014),
    "cape": dict(shape=(30.0, 10.0, 5.0), drag=2.0, damp=1.8, flutter=0.8, hit=("torso", "hips", "thigh", "shin"), stretch=1.10, cone=(74, 55, 0.6), pad=0.010),
    "apron": dict(shape=(110.0, 70.0), drag=2.5, damp=8.0, flutter=0.3, hit=("hips", "thigh", "shin"), stretch=1.06, cone=(74, 45, 0.4), pad=0.018, clear=0.014),
    "scarf": dict(shape=(6.0, 2.0, 1.2, 0.8), drag=3.6, damp=1.6, flutter=0.45, hit=("torso", "hips", "thigh"), stretch=1.1, cone=(66, 64, 0.8)),
    "hair": dict(shape=(70.0, 26.0), drag=1.8, damp=2.6, flutter=0.45, hit=("torso",), stretch=1.1, cone=(58, 50, 0.6)),
}
ORDER = {"coat": ("fl", "sl", "bl", "br", "sr", "fr"), "apron": ("sl", "fl", "fr", "sr")}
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
    limbs = getattr(skel, "limbs", None) or ()
    g = skel.gpos
    k = float(g["head"][1]) / 1.57
    out = []
    for h in hit:
        if h in ("thigh", "shin") and limbs:
            for b, a, e, _, _, r0, r1 in limbs:
                if b.startswith(h):
                    out.append((b, a, e, (r0[0] + r0[1]) / 2 + 0.004 * k, (r1[0] + r1[1]) / 2 + 0.004 * k))
        elif h in ("thigh", "shin"):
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


def _arcs(a, b):
    """_arc for whole arrays (..., 3)."""
    a = a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)
    b = b / np.maximum(np.linalg.norm(b, axis=-1, keepdims=True), 1e-9)
    v = np.cross(a, b)
    c = np.maximum((a * b).sum(-1), -0.999)
    K = np.zeros(v.shape[:-1] + (3, 3))
    K[..., 0, 1], K[..., 0, 2], K[..., 1, 2] = -v[..., 2], v[..., 1], -v[..., 0]
    K[..., 1, 0], K[..., 2, 0], K[..., 2, 1] = v[..., 2], -v[..., 1], v[..., 0]
    return np.eye(3) + K + K @ K / (1 + c)[..., None, None]


def _drawn(skel, kind, poses):
    """The cloth of this kind as the game will draw it: (frames, points, 3), or None."""
    stuff = (getattr(skel, "cloth", None) or {}).get(kind)
    if stuff is None:
        return None
    names, R, W = stuff
    p = np.zeros((len(poses), len(R), 3))
    for i, b in enumerate(names):
        if W[:, i].max() > 1e-4:
            G, P = np.array([q[0][b] for q in poses]), np.array([q[1][b] for q in poses])
            p += W[:, i][None, :, None] * (P[:, None] + np.einsum("fij,nj->fni", G, R - skel.gpos[b]))
    return p


def _behind(p, over, out, k, floor, round_=True):
    """How far a cape must move back to hang over what is under it. p: its points, over: those of the coat (frames,
    points, 3; round_: it goes all the way round, only its back half counts), out: the way back (frames, 3)."""
    e = np.zeros_like(p)
    for f in range(len(p)):
        n = out[f]
        x = np.cross((0.0, 1.0, 0.0) if abs(n[1]) < 0.9 else (1.0, 0.0, 0.0), n)
        x /= np.linalg.norm(x)
        y = np.cross(n, x)
        q = over[f]
        d = q @ n
        if round_:
            back = d > np.median(d)                                              # the half that hangs behind
            q, d = q[back], d[back]
        pd = p[f] @ n
        r = np.hypot((p[f] @ x)[:, None] - (q @ x)[None], (p[f] @ y)[:, None] - (q @ y)[None])
        lim = np.where(r < 0.10 * k, d[None] - 1.2 * np.maximum(r - 0.030 * k, 0), -1e9).max(1)
        need = lim + 0.016 * k - pd
        need = np.where((need > 0) & (need < 0.32 * k), need, 0.0)
        if n[1] < -0.05:                                                         # not into the ground they lie on
            need = np.minimum(need, np.maximum(p[f][:, 1] - floor, 0) / -n[1])
        e[f] = n * need[:, None]
    return e


def _clear(skel, kind, rows, rest, X, A, poses, o, margin, over=()):
    """The cloth as it will be drawn must not cut into the legs (or, a cape, into what is under it, over: [(points, whether
    they go all the way round)]): moves the links of the chains until it does not."""
    stuff = (getattr(skel, "cloth", None) or {}).get(kind)
    limbs = getattr(skel, "limbs", None)
    if stuff is None or not limbs:
        return X
    names, R, W = stuff
    F, nc, m = X.shape[:3]
    g = skel.gpos
    ix = {b: i for i, b in enumerate(names)}
    own = {b for c in rows for b in c}
    w = np.stack([np.stack([W[:, ix[b]] for b in c], 1) for c in rows], 1)       # (points, chains, links)
    s = np.zeros_like(w)
    for i in range(nc):
        for j in range(m):
            d = rest[i, j + 1] - rest[i, j]
            s[:, i, j] = np.clip((R - rest[i, j]) @ d / (d @ d), 0, 1.4)
    J = w * s                                                                    # how a point follows the end of each link
    J[..., :-1] += w[..., 1:] * (1 - s[..., 1:])
    keep = (J ** 2).sum((1, 2)) > 0.08
    R, W, w, J = R[keep], W[keep], w[keep], J[keep]
    if not len(R):
        return X
    jj = (J ** 2).sum((1, 2))
    fix = np.zeros((F, len(R), 3))
    for b in names:
        if b not in own and W[:, ix[b]].max() > 1e-4:
            G, P = np.array([q[0][b] for q in poses]), np.array([q[1][b] for q in poses])
            fix += W[:, ix[b]][None, :, None] * (P[:, None] + np.einsum("fij,nj->fni", G, R - g[b]))
    Gp = np.array([[q[0][skel.parent[c[0]]] for c in rows] for q in poses])      # (frames, chains, 3, 3)
    side = R * (1.0, 0.0, 1.0)
    side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-6)
    if kind == "cape":
        side[:] = (0, 0, -1.0)
    out = np.einsum("fij,nj->fni", Gp[:, 0], side)
    legs = []
    for b, a, e, xx, zz, r0, r1 in limbs:
        G, P = np.array([q[0][b] for q in poses]), np.array([q[1][b] for q in poses])
        legs.append((P + G @ a, G @ (np.asarray(e) - a), G @ xx, G @ zz, np.array(r0) + margin, np.array(r1) + margin))

    def drawn(X):
        p = fix.copy()
        for i in range(nc):
            Gb, a = Gp[:, i], A[:, i]
            for j in range(m):
                Gb = _arcs(Gb @ (rest[i, j + 1] - rest[i, j]), X[:, i, j] - a) @ Gb
                p += w[:, i, j][None, :, None] * (a[:, None] + np.einsum("fij,nj->fni", Gb, R - rest[i, j]))
                a = X[:, i, j]
        return p

    def out_of_legs(p):
        p0 = p
        for c, ab, xx, zz, r0, r1 in legs:
            t = np.clip(((p - c[:, None]) * ab[:, None]).sum(2) / np.maximum((ab * ab).sum(1), 1e-9)[:, None], 0, 1)
            d = p - c[:, None] - ab[:, None] * t[..., None]
            l = np.sqrt((d * d).sum(2)) + 1e-9
            rx, rz = r0[0] + (r1[0] - r0[0]) * t, r0[1] + (r1[1] - r0[1]) * t
            u, v = (d * xx[:, None]).sum(2) / l, (d * zz[:, None]).sum(2) / l
            r = 1 / np.sqrt((u / rx) ** 2 + (v / rz) ** 2 + (1 - u * u - v * v).clip(0) / (rx * rz))
            hit = l < r
            if hit.any():                                                        # outwards, as far as the surface of the leg
                ax = ab / np.maximum(np.linalg.norm(ab, axis=1, keepdims=True), 1e-9)
                n = out - ax[:, None] * (out * ax[:, None]).sum(2)[..., None] + d * (0.35 / l)[..., None]
                n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)
                dn = (d * n).sum(2)
                go = -dn + np.sqrt(np.maximum(dn * dn + r * r - l * l, 0))
                p = p + n * (np.minimum(go, 0.09) * hit)[..., None]
        return p - p0

    L = np.linalg.norm(rest[:, 1:] - rest[:, :-1], axis=2)
    X0 = X
    size = float(g["head"][1]) / 1.57
    for it in range(14 if over else 9):
        p = drawn(X)
        e = out_of_legs(p)
        for under, round_ in over:
            e += _behind(p + e, under, out[:, 0], size, 0.014 * size, round_)
        q = np.linalg.norm(e, axis=2)
        if q.max() < 0.0015:
            break
        k = (q ** 1.5)[..., None, None] * J[None]                                # the deepest points count most
        D = np.einsum("fnij,nij,fnc->fijc", k, J / (jj + 0.22)[:, None, None], e) / np.maximum(k.sum(1), 1e-9)[..., None]
        Y = X + D * 1.1
        if it in (3, 6) and F > 4:                                               # no jerks: neighbouring frames follow
            d = Y - X0
            d[1:-1] = np.maximum(np.abs(d[1:-1]), 0) * np.sign(d[1:-1]) * 0.5 + (d[:-2] + d[2:]) * 0.25
            Y = X0 + d
        a, a0 = A, A
        for j in range(m):
            v, v0 = Y[:, :, j] - a, X0[:, :, j] - a0
            v = v / np.maximum(np.linalg.norm(v, axis=2, keepdims=True), 1e-6)
            v = _within(v.reshape(-1, 3), (v0 / L[None, :, j, None]).reshape(-1, 3), math.cos(math.radians(34))).reshape(v.shape)
            a, a0 = a + v * L[None, :, j, None], X0[:, :, j]
            Y[:, :, j] = a
        X = Y
    return X


def _within(d, a, c):
    """Directions d turned back into the cones round the directions a; c: cosine of their half angle."""
    q = (d * a).sum(1)
    far = q < c
    if not far.any():
        return d
    side = d - a * q[:, None]
    n = np.sqrt((side * side).sum(1))[:, None]
    side = np.where(n > 1e-6, side / np.maximum(n, 1e-6), np.roll(a, 1, 1))
    return np.where(far[:, None], a * c + side * math.sqrt(1 - c * c), d)


def _between(rest, o):
    """Points of the cloth between neighbouring chains, where it could sink into a leg: (first chain, second chain,
    share of the second, how far the cloth bulges out there per link, outward direction)."""
    nc = len(rest)
    I, F, S, D = [], [], [], []
    for i in range(nc - 1):
        for f in (1 / 3, 2 / 3):
            p = rest[i, 1:] * (1 - f) + rest[i + 1, 1:] * f
            r = np.hypot(rest[i, 1:, 0], rest[i, 1:, 2]) * (1 - f) + np.hypot(rest[i + 1, 1:, 0], rest[i + 1, 1:, 2]) * f
            I.append(i)
            F.append(f)
            S.append(np.maximum(r - np.hypot(p[:, 0], p[:, 2]), 0))
            d = o[i] * (1 - f) + o[i + 1] * f
            D.append(d / max(np.linalg.norm(d), 1e-9))
    return np.array(I), np.array(F), np.array(S), np.array(D)


def floors(an, F, up):
    """How high the ground is: at 0, or where an.floor = [(t, metres), ...] says (somebody who climbs out of a harbour)."""
    if not getattr(an, "floor", None):
        return up
    t, y = np.array(an.floor, float).T
    return np.interp(np.linspace(0, an.length, F), t, y) + up


def _simulate(q, A, T, O, B, C0, C1, R0, R1, L, near, mids, wind, dt, loop, floor, gust, k):
    """Positions (frames, chains, links, 3). A: anchors, T: where the points would be if the cloth were stiff, O:
    outward directions, B: axes of the cones, C0/C1/R0/R1: capsules, L: link lengths, near: distances to the next chain,
    mids: what lies between the chains (_between, the directions per frame)."""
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
    cone = [math.cos(math.radians(a)) for a in q["cone"][:2]]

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

    if mids is not None:
        I1, fm, sag, om = mids
        I2 = I1 + 1
        q1, q2 = (1 - fm) / ((1 - fm) ** 2 + fm ** 2), fm / ((1 - fm) ** 2 + fm ** 2)

    def clear(y, prev, i, c0, c1, u):
        """Pushes neighbouring chains so that the cloth between them stays off the legs."""
        for along in (1.0, 0.5):
            z = y[:, i] * along + prev * (1 - along)
            m_ = z[I1] * (1 - fm)[:, None] + z[I2] * fm[:, None] + u * sag[:, i][:, None]
            e = (push(m_, c0, c1, u) - m_) * (0.75 / along)
            if e.any():
                np.add.at(y[:, i], I1, e * q1[:, None])
                np.add.at(y[:, i], I2, e * q2[:, None])

    ground = floor if np.isscalar(floor) else float(floor[0])        # (or one height for each frame)

    def step(a, t_, o, b, c0, c1, w, u=None):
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
            prev, way = a, b
            for i in range(m):
                y[:, i] = push(y[:, i], c0, c1, o)
                mid = (y[:, i] + prev) / 2
                y[:, i] += (push(mid, c0, c1, o) - mid) * 1.4
                if u is not None:
                    clear(y, prev, i, c0, c1, u)
                d = y[:, i] - prev
                d = d / np.maximum(np.sqrt((d * d).sum(1)), 1e-6)[:, None]
                way = _within(d, way, cone[min(i, 1)])
                y[:, i] = prev + way * L[:, i][:, None]
                prev = y[:, i]
            low = y[..., 1] < ground
            if low.any():
                y[..., 1] = np.where(low, ground, y[..., 1])
        v = (y - x) / h
        sp = np.sqrt((v * v).sum(2, keepdims=True))
        v = v * np.minimum(1.0, 12.0 / np.maximum(sp, 1e-6))
        x = y

    def air(t):
        return wind[None, None] + gust(t)

    # hang still in the first pose, then run
    for i in range(int(0.9 / h)):
        step(A[0], T[0], O[0], B[0], C0[0], C1[0], air(0.0), om[0] if mids else None)
        if i % 4 == 0:
            v *= 0.9
    last = F - 1 if loop else F
    passes = 3 if loop else 1
    X[0] = x
    for p in range(passes):
        for i in range(0 if p else 1, last + (1 if loop and p < passes - 1 else 0)):
            i1 = i % (F - 1) if loop else i
            i0 = (i1 - 1) % (F - 1) if loop else i1 - 1
            if not np.isscalar(floor):
                ground = float(floor[i1])
            for s in range(SUB):
                u = (s + 1) / SUB
                mix = lambda Z: Z[i0] * (1 - u) + Z[i1] * u
                b = mix(B)
                b = b / np.sqrt((b * b).sum(1))[:, None]
                step(mix(A), mix(T), mix(O), b, mix(C0), mix(C1), air(((i0 if i1 else i1 - 1) + u) * dt), mix(om) if mids else None)
            X[i1] = x
    if loop:
        X[F - 1] = X[0]
    else:  # the last pose is often held: let the cloth come to rest in it
        n = min(F - 1, max(1, int(round(0.28 / dt))))
        for i in range(int(1.2 / h)):
            step(A[-1], T[-1], O[-1], B[-1], C0[-1], C1[-1], air(F * dt), om[-1] if mids else None)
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
    for kind, rows in sorted(cs.items(), key=lambda c: c[0] == "cape"):             # the cape last: it hangs over the coat
        q = {**KINDS[kind], **(getattr(skel, "loose", None) or {}).get(kind, {})}
        m = max(len(c) for c in rows)
        nc = len(rows)
        rest = np.zeros((nc, m + 1, 3))
        for i, c in enumerate(rows):
            pts = [g[b] for b in c]
            end = pts[-1] + (pts[-1] - pts[-2]) if len(pts) > 1 else pts[-1] - np.array([0, 0.3 * k, 0])
            pts.append(tips.get(c[-1], end))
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
        d = rest[:, 1] - rest[:, 0]
        d = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9) + o * q["cone"][2]
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        B = np.array([[G[p] @ d[i] for i, p in enumerate(par)] for G, P in poses])
        caps = _solids(skel, q["hit"])
        C0 = np.array([[P[b] + G[b] @ a for b, a, *_ in caps] for G, P in poses])
        C1 = np.array([[P[b] + G[b] @ e for b, _, e, *_ in caps] for G, P in poses])
        R0, R1 = np.array([c[3] for c in caps]), np.array([c[4] for c in caps])
        R0, R1 = R0 + q.get("pad", 0.0) * k, R1 + q.get("pad", 0.0) * k
        # nothing may stick in the body at rest already: there the capsules are made thinner, each at the end where it is
        pts = np.concatenate([rest[:, 1:].reshape(-1, 3), ((rest[:, 1:] + rest[:, :-1]) / 2).reshape(-1, 3)])
        mids = None
        if kind in ("coat", "cape", "apron") and nc > 1:
            I, f_, sag, dm = _between(rest, o)
            pm = rest[I, 1:] * (1 - f_)[:, None, None] + rest[I + 1, 1:] * f_[:, None, None] + dm[:, None] * sag[..., None]
            pts = np.concatenate([pts, pm.reshape(-1, 3)])
            mids = (I, f_, sag, np.array([[G[par[0]] @ d for d in dm] for G, P in poses]))
        for j, (b, a, e, *_) in enumerate(caps):
            p0, ab = g[b] + a, e - a
            t = np.clip((pts - p0) @ ab / max(ab @ ab, 1e-9), 0, 1)
            over = np.maximum(R0[j] + (R1[j] - R0[j]) * t - (np.linalg.norm(pts - (p0 + t[:, None] * ab), axis=1) - 0.002), 0)
            w = over / ((1 - t) ** 2 + t ** 2)
            R0[j], R1[j] = max(R0[j] - float((w * (1 - t)).max()), 0.3 * R0[j]), max(R1[j] - float((w * t).max()), 0.3 * R1[j])
        L = np.linalg.norm(rest[:, 1:] - rest[:, :-1], axis=2)
        near = np.linalg.norm(rest[1:, 1:] - rest[:-1, 1:], axis=2) if nc > 1 and kind in ("coat", "cape", "apron") else None
        wind = np.array([0.0, 0.0, -sp]) + np.array(BREEZE) * (1.0 if abs(sp) < 1 else 0.4)
        cyc = lambda f: max(1, round(f * an.length)) / an.length if an.loop else f
        f1, f2 = cyc(0.7 + 0.42 * abs(sp)), cyc(0.4 + 0.27 * abs(sp))
        amp = q["flutter"] * (0.55 + 0.42 * abs(sp))
        ph = np.arange(nc)[:, None] * 1.7 + np.arange(m)[None] * -1.35

        def gust(t):
            a, b = 2 * math.pi * f1 * t + ph, 2 * math.pi * f2 * t + ph * 0.6 + 1.0
            return amp * np.stack([0.9 * np.sin(b), 0.8 * np.sin(a), 0.6 * np.sin(a + 1.3)], 2)
        X = _simulate(q, A, T, O, B, C0, C1, R0, R1, L, near, mids, wind, dt, an.loop, floors(an, F, 0.014 * k), gust, k)
        over = []
        if kind == "cape":
            now = [_pose(skel, *f) for f in out]
            under = [u for u in ("coat", "back") if u in (getattr(skel, "cloth", None) or {}) and (u == "back" or u in cs)]
            over = [(_drawn(skel, u, now), u == "coat") for u in under]
        X = _clear(skel, kind, rows, rest, X, A, poses, o, q.get("clear", 0.004) * k, over)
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
