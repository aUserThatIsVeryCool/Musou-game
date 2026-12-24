"""Keeps weapons, hands and elbows out of their owner's body.

The poses are written as joint angles, so a shaft that swings from one side to the other cuts through the ribs now
and then and an elbow sinks into the coat. Once an animation is worked out (glb.write_character), this module looks at
every frame: the trunk, head and thighs are a stack of ellipsoids measured on the finished figure, a weapon is a row of
balls along its own axis. Where they meet,

  1. the weapon and the hands on it move aside together, by a path over the whole animation that is short, stays
     within reach of the arms and does not jump from one side of the body to the other;
  2. a free hand moves out of the body in the same way;
  3. the elbows swivel round the line from shoulder to wrist until the arm is clear.

Frames without contact stay exactly as they were written."""
import math

import numpy as np

TRUNK = ("hips", "spine", "chest", "neck", "head")
THIGHS = ("thigh_L", "thigh_R")
NDIR = 24                                    # directions a thing may move aside to
REACH = np.arange(0.0, 0.46, 0.01)           # and how far
SWIVEL = np.radians(np.arange(-120, 121, 10))


def _wpct(x, w, qs):
    o = np.argsort(x)
    c = np.cumsum(w[o])
    return np.interp(np.asarray(qs) * c[-1], c, x[o])


class Body:
    """The solid parts of a figure, measured on its finished surface at rest."""

    def __init__(self, skel, geo):
        arrs = geo.arrays()
        pos = np.concatenate([a[0] for a in arrs.values()]).astype(np.float64).reshape(-1, 3, 3)
        jnt = np.concatenate([a[3] for a in arrs.values()]).reshape(-1, 3)[:, 0]
        area = np.linalg.norm(np.cross(pos[:, 1] - pos[:, 0], pos[:, 2] - pos[:, 0]), axis=1) + 1e-12
        self.k = k = float(skel.gpos["head"][1]) / 1.57
        name = np.array(skel.names)[jnt]
        for b, hand in getattr(skel, "held_as", {}).items():     # drawn on a bone of its own, but it lies in the hand (anchor_anim)
            m = name == b
            pos[m] += skel.gpos[hand] - skel.gpos[b]
            name[m] = hand
        mid = pos.mean(1)
        bone, cen, semi = [], [], []

        def slices(on, step, half, owner=None):
            y = mid[on, 1]
            for yl in np.arange(y.min() + step / 2, y.max(), step):
                m = on & (np.abs(mid[:, 1] - yl) < step * 0.7)
                if m.sum() < 12:
                    continue
                w = area[m]
                x0, x1 = _wpct(mid[m, 0], w, (0.02, 0.98))
                z0, z1 = _wpct(mid[m, 2], w, (0.03, 0.97))
                # an ellipse through the surface as seen in 24 directions (not round it: shoulders are no corners)
                x, z = mid[m, 0] - (x0 + x1) / 2, mid[m, 2] - (z0 + z1) / 2
                sec = ((np.arctan2(z, x) / (2 * math.pi) + 0.5) * 24).astype(int) % 24
                rad = np.hypot(x, z)
                q = []
                for d in range(24):
                    on_d = sec == d
                    if on_d.sum() > 2:
                        r = _wpct(rad[on_d], w[on_d], [0.8])[0]
                        a = (d + 0.5) / 24 * 2 * math.pi - math.pi
                        q.append((r * math.cos(a), r * math.sin(a)))
                if len(q) > 8:
                    q = np.array(q)
                    ab, *_ = np.linalg.lstsq(q * q, np.ones(len(q)), rcond=None)
                    if (ab > 0).all():
                        rx, rz = min(float(ab[0]) ** -0.5, (x1 - x0) / 2), min(float(ab[1]) ** -0.5, (z1 - z0) / 2)
                        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
                        x0, x1, z0, z1 = cx - rx, cx + rx, cz - rz, cz + rz
                if owner:
                    b = owner
                else:
                    n, s = np.unique(name[m], return_inverse=True)
                    b = str(n[np.bincount(s, w).argmax()])
                bone.append(b)
                cen.append(np.array([(x0 + x1) / 2, yl, (z0 + z1) / 2]) - skel.gpos[b])
                semi.append([max((x1 - x0) / 2, 0.02), half, max((z1 - z0) / 2, 0.02)])
        slices(np.isin(name, TRUNK), 0.05 * k, 0.075 * k)
        self.trunk = len(bone)               # elbows and free hands only mind these
        for t in THIGHS:
            if (name == t).sum() > 40:
                slices(name == t, 0.08 * k, 0.11 * k, t)
        self.bone, self.cen, self.semi = bone, np.array(cen), np.array(semi)
        if "cape" in (getattr(skel, "cloth", None) or {}):
            self._back(skel, geo)
        # what the hands carry: balls along the thing's own z axis
        self.held = {}
        for w in ("weapon", "weapon_L"):
            m = name == w
            if m.sum() < 8:
                continue
            q = pos[m].reshape(-1, 3) - skel.gpos[w]
            rows = []
            for z in np.arange(q[:, 2].min() + 0.02 * k, q[:, 2].max(), 0.05 * k):
                s = q[np.abs(q[:, 2] - z) < 0.035 * k]
                if len(s) < 3:
                    continue
                lo, hi = s[:, :2].min(0), s[:, :2].max(0)
                rows.append([*(lo + hi) / 2, z, min(float(min(hi - lo)) / 2, 0.06 * k)])
            if rows:
                self.held[w] = np.array(rows)
        # how thick the arms are
        self.arm = {}
        for s in "LR":
            for b, e in ((f"upperarm_{s}", f"forearm_{s}"), (f"forearm_{s}", f"hand_{s}")):
                m = name == b
                if not m.any() or e not in skel.parent:
                    continue
                a, d = skel.gpos[b], skel.gpos[e] - skel.gpos[b]
                u = (mid[m] - a) @ d / (d @ d)
                r = np.linalg.norm(mid[m] - a - np.clip(u, 0, 1)[:, None] * d, axis=1)
                self.arm[b] = float(_wpct(r, area[m], [0.6])[0])

    def solids(self, G, P, n=None):
        n = n or len(self.bone)
        return (np.array([P[b] + G[b] @ c for b, c in zip(self.bone[:n], self.cen[:n])]),
                np.array([G[b] for b in self.bone[:n]]), self.semi[:n])

    def _back(self, skel, geo):
        """What a cape hangs over: the outermost point of the back and shoulders in every square of 2.5 cm, with its weights
        (cloth_anim keeps the cape clear of them)."""
        P, J, W = [], [], []
        for mat in geo.chunks:
            for c in geo.chunks[mat]:
                P.append(c["pos"])
                J.append(c["joints"])
                W.append(c["weights"])
        if not P:
            return
        P, J, W = np.concatenate(P).astype(np.float64), np.concatenate(J), np.concatenate(W).astype(np.float64)
        g, k = skel.gpos, self.k
        name = np.array(skel.names)[J[np.arange(len(J)), W.argmax(1)]]
        on = np.isin(name, ("hips", "spine", "chest", "upperarm_L", "upperarm_R", "shoulder_L", "shoulder_R"))
        on &= (P[:, 2] < g["chest"][2] - 0.03 * k) & (P[:, 1] < g["neck"][1] - 0.01 * k)
        at = np.nonzero(on)[0]
        at = at[np.argsort(P[at, 2])]                                            # the furthest behind first
        _, first = np.unique(np.floor(P[at][:, :2] / (0.025 * k)).astype(int), axis=0, return_index=True)
        at = at[first]
        w = np.zeros((len(at), len(skel.names)))
        for c in range(J.shape[1]):
            np.add.at(w, (np.arange(len(at)), J[at, c]), W[at, c])
        skel.cloth["back"] = (list(skel.names), P[at], w / np.maximum(w.sum(1, keepdims=True), 1e-9))



def _pose(skel, local, off):
    G, P = {}, {}
    for b in skel.names:
        p = skel.parent[b]
        if p is None:
            G[b], P[b] = local[b], skel.gpos[b] + off
        else:
            at = local.get("at:" + b)               # (a weapon that is not where the hand usually holds it)
            G[b] = G[p] @ local[b]
            P[b] = P[p] + G[p] @ (skel.local(b) if at is None else at)
    return G, P


def _rot(axis, ang):
    x, y, z = axis / max(np.linalg.norm(axis), 1e-9)
    c, s = math.cos(ang), math.sin(ang)
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + s * K + (1 - c) * K @ K


def _arc(a, b):
    a, b = a / max(np.linalg.norm(a), 1e-9), b / max(np.linalg.norm(b), 1e-9)
    v, c = np.cross(a, b), float(a @ b)
    if c < -0.9999:
        x = np.cross(a, (1.0, 0, 0) if abs(a[0]) < 0.9 else (0, 1.0, 0))
        x /= np.linalg.norm(x)
        return 2 * np.outer(x, x) - np.eye(3)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)


def _depth(q, r, solid):
    """How deep balls sit in the ellipsoids (0: clear): (balls,)."""
    C, R, semi = solid
    s = semi[None] + r[:, None, None]
    u = np.einsum("kei,eij->kej", q[:, None] - C[None], R) / s
    n = np.linalg.norm(u, axis=2)
    return ((1.0 - n) * s.min(2)).max(1).clip(0.0)


def _exit(q, r, solid, D):
    """How far balls have to move along each direction D until all of them are clear: (directions,)."""
    C, R, semi = solid
    s = semi[None] + r[:, None, None]
    u = np.einsum("kei,eij->kej", q[:, None] - C[None], R) / s
    near = np.linalg.norm(u, axis=2) < 1.0 + REACH[-1] / s.min(2)
    k, e = np.nonzero(near)
    if not len(k):
        return np.zeros(len(D))
    u, s = u[k, e], s[k, e]
    w = np.einsum("di,nij->dnj", D, R[e]) / s[None]
    a, b, c = (w * w).sum(2), (w * u[None]).sum(2), (u * u).sum(1)[None] - 1.0
    disc = b * b - a * c
    root = np.sqrt(np.maximum(disc, 0.0))
    t0, t1 = (-b - root) / a, (-b + root) / a
    t0 = np.where(disc > 0, t0, 9.0)
    t1 = np.where(disc > 0, t1, -9.0)
    hit = ((t0[:, None] < REACH[None, :, None]) & (t1[:, None] > REACH[None, :, None])).any(2)
    first = np.where(hit.all(1), len(REACH) - 1, (~hit).argmax(1))
    # exactly to the edge of the last ball that was in the way
    out = REACH[first]
    for d in np.nonzero(first > 0)[0]:
        e1 = t1[d][(t0[d] < out[d]) & (t1[d] <= out[d]) & (t1[d] > out[d] - 0.0101)]
        if len(e1) and not hit[d].all():
            out[d] = max(0.0, float(e1.max()))
    return out


def _fan(axis):
    """NDIR directions round an axis."""
    a = axis / max(np.linalg.norm(axis), 1e-9)
    x = np.cross(a, (0, 1.0, 0) if abs(a[1]) < 0.9 else (1.0, 0, 0))
    x /= np.linalg.norm(x)
    y = np.cross(a, x)
    t = np.linspace(0, 2 * math.pi, NDIR, endpoint=False)
    return np.cos(t)[:, None] * x + np.sin(t)[:, None] * y


def _best_path(cost, step, loop):
    """Cheapest way through the states of all frames: cost (frames, states), step(f) (states before, states) the
    price of a change. Returns the state of every frame."""
    F = len(cost)
    lap = 2 if loop else 1                   # a loop is walked twice, the second round counts
    acc, back = cost[0].copy(), []
    for i in range(1, F * lap):
        f = i % F
        m = acc[:, None] + step((f - 1) % F, f)
        back.append(m.argmin(0))
        acc = m.min(0) + cost[f]
    s = [int(acc.argmin())]
    for b in reversed(back):
        s.append(int(b[s[-1]]))
    s = s[::-1]
    return np.array(s[-F:])


def _smooth(x, sigma, loop):
    if len(x) < 3:
        return x
    n = max(1, int(math.ceil(3 * sigma)))
    k = np.exp(-0.5 * (np.arange(-n, n + 1) / sigma) ** 2)
    k /= k.sum()
    if loop:                                 # first and last frame are the same moment
        body = x[:-1]
        reps = int(math.ceil(n / len(body)))
        p = np.concatenate([np.tile(body, (reps, 1))[-n:], body, np.tile(body, (reps, 1))[:n]])
        y = np.stack([np.convolve(p[:, c], k, "valid") for c in range(x.shape[1])], 1)
        return np.concatenate([y, y[:1]])
    p = np.pad(x, ((n, n), (0, 0)), mode="edge")
    return np.stack([np.convolve(p[:, c], k, "valid") for c in range(x.shape[1])], 1)


def _aside(balls, axes, solids, chest, dt, loop, reach):
    """The path that keeps a thing out of the body. balls: per frame (positions, radii); axes: the direction it
    lies along; reach(f, moves) (states,) what it costs the arms. Returns the moves (frames, 3) or None."""
    F = len(balls)
    if max(float(_depth(q, r, s).max(initial=0.0)) for (q, r), s in zip(balls, solids)) < 0.004:
        return None
    dirs = [_fan(a) for a in axes]
    t = np.array([_exit(q, r, s, D) for (q, r), s, D in zip(balls, solids, dirs)])
    mv = t[:, :, None] * np.array(dirs)
    cost = (t / 0.05) ** 2 + np.array([reach(f, mv[f]) for f in range(F)])
    own = np.einsum("fdi,fij->fdj", mv, chest)  # seen from the chest, so a spin costs nothing

    def step(a, b):
        return (np.linalg.norm(own[a][:, None] - own[b][None], axis=2) / (2.0 * dt)) ** 2
    s = _best_path(cost, step, loop)
    v = own[np.arange(F), s]
    for sigma in (0.045 / dt, 0.035 / dt, 0.03 / dt):
        v = _smooth(v, sigma, loop)
        for f in range(F):                   # what the smoothing cut off, once more
            q, r = balls[f]
            w = chest[f] @ v[f]
            if _depth(q + w, r, solids[f]).max() < 0.003:
                continue
            D = dirs[f]
            n = np.linalg.norm(w)
            e = _exit(q + w, r, solids[f], D)
            pull = e if n < 0.004 else e * (1.6 - 0.6 * (D @ (w / n)))  # rather on along the same way
            j = int(np.argmin(pull))
            v[f] = v[f] + chest[f].T @ (D[j] * e[j])
    return np.einsum("fij,fj->fi", chest, _smooth(v, 0.018 / dt, loop))


def _bend(skel, local, G, P, side, W2, phi):
    """Puts the wrist at W2 with the elbow turned by phi round the line from shoulder to wrist. The hand keeps its
    direction; half of the turn the wrist would have to take goes into the forearm."""
    ua, fa, hd = f"upperarm_{side}", f"forearm_{side}", f"hand_{side}"
    S, E, W = P[ua], P[fa], P[hd]
    l1, l2 = float(np.linalg.norm(E - S)), float(np.linalg.norm(W - E))
    n0 = (W - S) / max(np.linalg.norm(W - S), 1e-9)
    T = _rot(n0, phi)
    d_vec = W2 - S
    d = min(max(float(np.linalg.norm(d_vec)), abs(l1 - l2) + 1e-3), l1 + l2 - 1e-3)
    n = d_vec / max(np.linalg.norm(d_vec), 1e-9)
    a = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    h = math.sqrt(max(0.0, l1 * l1 - a * a))
    out = _arc(n0, n) @ T @ (E - S)
    out = out - n * float(out @ n)
    m = np.linalg.norm(out)
    if m < 1e-4:
        return P[hd]
    E2, W3 = S + n * a + out / m * h, S + n * d
    Gua = _arc(T @ (E - S), E2 - S) @ T @ G[ua]
    Gfa = _arc(T @ (W - E), W3 - E2) @ T @ G[fa]
    Gh = G[hd]
    rest = skel.gpos[hd] - skel.gpos[fa]
    rest = rest / np.linalg.norm(rest)
    turn = lambda F_: (lambda q: math.atan2(q[0, 2] - q[2, 0], q[0, 0] + q[2, 2]))(F_.T @ Gh)
    dt = turn(Gfa) - turn(G[fa])
    dt = (dt + math.pi) % (2 * math.pi) - math.pi
    Gfa = Gfa @ _rot(rest, -0.5 * dt if rest[1] < 0 else 0.5 * dt)
    local[ua] = G[skel.parent[ua]].T @ Gua
    local[fa] = Gua.T @ Gfa
    local[hd] = Gfa.T @ Gh
    G[ua], G[fa] = Gua, Gfa
    P[fa], P[hd] = E2, W3
    return W3


def apply(skel, frames, an, body, hidden=None):
    """New frames [(local rotations, root offset)]. hidden: {bone: size of the thing per frame}."""
    if "hand_L" not in skel.parent or "hand_R" not in skel.parent or len(frames) < 2:
        return frames
    F, loop, dt = len(frames), bool(an.loop), an.length / (len(frames) - 1)
    k, g = body.k, getattr(skel, "grip", 0.09)
    out = [(dict(l), o) for l, o in frames]
    poses = [_pose(skel, *f) for f in out]
    chest = np.array([G["chest"] for G, P in poses])
    full = [body.solids(G, P) for G, P in poses]
    trunk = [body.solids(G, P, body.trunk) for G, P in poses]
    wrist = {s: np.array([P[f"hand_{s}"] for G, P in poses]) for s in "LR"}
    grip = {s: np.array([P[f"hand_{s}"] - G[f"hand_{s}"][:, 1] * g for G, P in poses]) for s in "LR"}
    sh = {s: np.array([P[f"upperarm_{s}"] for G, P in poses]) for s in "LR"}
    span = {s: sum(float(np.linalg.norm(skel.gpos[b] - skel.gpos[a])) for a, b in
                   ((f"upperarm_{s}", f"forearm_{s}"), (f"forearm_{s}", f"hand_{s}"))) for s in "LR"}
    move = {s: np.zeros((F, 3)) for s in "LR"}
    hand_r = 0.030 * k
    easy = 0.93                              # an arm stretched further than this looks strained

    def seen(b, f):
        return b in body.held and (not hidden or b not in hidden or hidden[b][f] > 0.5)

    # how far the left hand may slide along the shaft towards the right one, and which way
    along = np.zeros((F, 3))
    room = np.zeros(F)

    def reach(sides):
        def cost(f, mv):
            c = 0.0
            for s, w in sides(f):
                W = wrist[s][f] + mv - sh[s][f]
                far = np.linalg.norm(W, axis=1)
                if s == "L" and room[f] > 0.0:
                    W = W[:, None] + along[f] * (np.linspace(0.0, room[f], 6)[:, None])
                    far = np.linalg.norm(W, axis=2).min(1)
                was = max(0.0, float(np.linalg.norm(wrist[s][f] - sh[s][f])) - easy * span[s])
                c = c + w * ((far - easy * span[s] - was).clip(0.0) / 0.015) ** 2
            return c
        return cost

    def arm(s, f):
        """The hand and the lower half of the forearm behind it: they have to come out of the body with the weapon."""
        W, El = wrist[s][f], poses[f][1][f"forearm_{s}"]
        r = max(0.012 * k, body.arm.get(f"forearm_{s}", 0.045 * k) - 0.035 * k)
        return [(W, hand_r), (grip[s][f], hand_r), (W + (El - W) * 0.25, r), (W + (El - W) * 0.5, r)]

    # the weapon, with the hand that carries it and the other one where it holds on
    hold = np.zeros(F)
    if "weapon" in body.held:
        h = body.held["weapon"]
        balls, axes = [], []
        for f, (G, P) in enumerate(poses):
            ax = G["weapon"][:, 2]
            q = P["weapon"] + h[:, :3] @ G["weapon"].T
            rel = grip["L"][f] - P["weapon"]
            u = float(np.clip(rel @ ax, h[0, 2], h[-1, 2]))
            off = float(np.linalg.norm(rel - ax * u))
            hold[f] = np.clip((0.085 * k - off) / (0.05 * k), 0.0, 1.0)
            along[f] = -ax * np.sign(u)
            room[f] = max(0.0, abs(u) - (getattr(skel, "slide", None) or abs(u)))
            r = h[:, 3]
            hands = arm("R", f)
            if hold[f] > 0.5:
                hands += arm("L", f)
            balls.append((np.concatenate([q, [p for p, _ in hands]]), np.concatenate([r, [x for _, x in hands]])))
            axes.append(ax)
        v = _aside(balls, axes, full, chest, dt, loop, reach(lambda f: [("R", 1.0), ("L", float(hold[f]))]))
        if v is not None:
            slide = np.zeros((F, 1))
            for _ in range(2):               # no further than both arms reach: a hand off the grip is worse than a touch
                for f in range(F):
                    W = wrist["R"][f] + v[f] - sh["R"][f]
                    most = max(0.97 * span["R"], float(np.linalg.norm(wrist["R"][f] - sh["R"][f])))
                    v[f] -= W * (1.0 - min(1.0, most / max(float(np.linalg.norm(W)), 1e-6)))
                    if hold[f] <= 0.0:
                        continue
                    most = max(0.97 * span["L"], float(np.linalg.norm(wrist["L"][f] - sh["L"][f])))
                    d = np.linspace(0.0, room[f], 25)
                    W = wrist["L"][f] + v[f] - sh["L"][f] + along[f] * d[:, None]
                    far = np.linalg.norm(W, axis=1)
                    i = int((far <= most).argmax()) if (far <= most).any() else int(far.argmin())
                    slide[f] = d[i]
                    v[f] -= hold[f] * W[i] * (1.0 - min(1.0, most / max(float(far[i]), 1e-6)))
                v = _smooth(v, 0.02 / dt, loop)
                slide = _smooth(slide, 0.02 / dt, loop)
            move["R"] = v
            move["L"] = (v + along * slide) * hold[:, None]
    # hands of their own
    for s in "LR":
        b = "weapon" if s == "R" else "weapon_L"
        if s == "R" and "weapon" in body.held:
            continue
        balls, axes = [], []
        for f, (G, P) in enumerate(poses):
            q, r = [p for p, _ in arm(s, f)], [x for _, x in arm(s, f)]
            if seen(b, f):
                h = body.held[b]
                q, r = q + list(P[b] + h[:, :3] @ G[b].T), r + list(h[:, 3])
                axes.append(G[b][:, 2])
            else:
                axes.append(wrist[s][f] - sh[s][f])
            free = hold[f] < 0.5 if s == "L" else True
            balls.append((np.array(q), np.array(r)) if free else (np.array([[0, -9.0, 0]]), np.array([0.01])))
        v = _aside(balls, axes, trunk, chest, dt, loop, reach(lambda f, s=s: [(s, 1.0)]))
        if v is not None:
            move[s] = move[s] + v * (1.0 - hold[:, None] if s == "L" else 1.0)
    # the elbows
    changed = False
    for s in "LR":
        ua, fa, hd = f"upperarm_{s}", f"forearm_{s}", f"hand_{s}"
        slack = 0.018 * k
        rad = np.array([body.arm.get(ua, 0.05) - slack] * 3 + [body.arm.get(fa, 0.045) - slack] * 3).clip(0.01)
        pen = np.zeros((F, len(SWIVEL)))
        for f, (G, P) in enumerate(poses):
            S, E, W = P[ua], P[fa], P[hd]
            W2 = W + move[s][f]
            l1, l2 = float(np.linalg.norm(E - S)), float(np.linalg.norm(W - E))
            d = min(max(float(np.linalg.norm(W2 - S)), abs(l1 - l2) + 1e-3), l1 + l2 - 1e-3)
            n0, n = (W - S) / np.linalg.norm(W - S), (W2 - S) / np.linalg.norm(W2 - S)
            a = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
            hh = math.sqrt(max(0.0, l1 * l1 - a * a))
            o = _arc(n0, n) @ (E - S)
            o = o - n * float(o @ n)
            o /= max(np.linalg.norm(o), 1e-6)
            o2 = np.cross(n, o)
            El = S + n * a + hh * (np.cos(SWIVEL)[:, None] * o + np.sin(SWIVEL)[:, None] * o2)
            Wr = S + n * d
            q = np.concatenate([S + (El - S) * t for t in (0.62, 0.82, 1.0)] + [El + (Wr - El) * t for t in (0.25, 0.5, 0.75)])
            pen[f] = (_depth(q, np.repeat(rad, len(SWIVEL)), trunk[f]).reshape(6, -1) ** 2).sum(0)
        zero = len(SWIVEL) // 2
        if math.sqrt(float(pen[:, zero].max())) > 0.012 * k:
            cost = pen / 0.012 ** 2 + 0.5 * (SWIVEL / math.radians(40)) ** 2
            turn = (np.subtract.outer(SWIVEL, SWIVEL) / (math.radians(420) * dt)) ** 2
            phi = SWIVEL[_best_path(cost, lambda a, b: turn, loop)]
            phi = _smooth(phi[:, None], 0.035 / dt, loop)[:, 0]
        else:
            phi = np.zeros(F)
        if not np.any(np.abs(phi) > 1e-3) and not np.any(np.abs(move[s]) > 1e-4):
            continue
        changed = True
        for f, (G, P) in enumerate(poses):
            if abs(phi[f]) > 1e-3 or np.any(np.abs(move[s][f]) > 1e-4):
                _bend(skel, out[f][0], G, P, s, P[hd] + move[s][f], float(phi[f]))
    return out if changed else frames
