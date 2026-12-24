"""A long chain that is swung (the Houndmaster's): most of it is gathered in the fist, and it runs out as far as the swing
needs. Worked out frame by frame when the character is written (glb.write_character) and baked.

Its bones are not a line of joints like those of a hose (rope_anim): each hangs on the hips by itself and has a place, a turn
and a size of its own in every frame ("at:<bone>" and "size:<bone>" beside the rotations; skel.flat names them). On the hips
and not on the hand, because a fist turns quickly: what lies five metres away must not swing about with it between two frames.

    skel.chain = Chain(bones, link, hang, solids)
    an.whip = [(t, yaw, pitch, reach), ...]     where its end is: degrees to his left, degrees up (90: straight over him, more:
                                                behind him), metres from his chest
    an.led = [(t, w), ...]                      how far it follows that way (1) or just hangs from the hand (0)
    an.arm = [(t, w), ...]                      how far the arm goes with it (default: as an.led), see Reach
    an.lag                                      by how many seconds its end trails the hand
    an.sag                                      how much it hangs through (a share of its length)
    an.coil = [(t, metres), ...]                how much of it hangs down where nothing leads it (default: hang)
    an.lay = fn(t, hand) -> (points, w)         a line that it lies along instead, from the hand to its end, by the weight w
                                                (the finishers: round somebody's wrist)
"""
import math

import numpy as np

import rope_anim
from glb import Anim, Track, euler_deg, mat_to_quat, normalize, quat_to_mat, slerp, v3

POINTS = 49
R0 = 0.60                # how far the hand is from the chest while it swings the chain
ACROSS, BACK = 58.0, 118.0   # and how far it gets round the body: to the left, to the right


class Chain:
    """bones: from the hand to the end; link: how long each is; hang: how much of the chain hangs down when he only carries it;
    solids: what it lies against, as in rope_anim.Rope."""

    def __init__(self, bones, link, hang, solids=(), r=0.024, hand="weapon", parent="hips"):
        self.bones, self.link, self.hang, self.solids, self.r = list(bones), link, hang, list(solids), r
        self.hand, self.parent = hand, parent


def direction(yaw, pitch):
    y, p = math.radians(yaw), math.radians(pitch)
    return v3(math.sin(y) * math.cos(p), math.sin(p), math.cos(y) * math.cos(p))


def _step(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def _track(keys, default):
    out = Track()
    for k in keys or [(0.0, *default)]:
        e = k[-1] if isinstance(k[-1], str) else "smooth"
        v = k[1:-1] if isinstance(k[-1], str) else k[1:]
        out.append((k[0], tuple(float(x) for x in v), e))
    return out


def _of(an, name, default):
    """A track given as an attribute of the animation (keys, or a function of the time), as fn(t)."""
    keys = getattr(an, name, None)
    if callable(keys):
        return lambda t: np.asarray(keys(t), float)
    tr = _track(keys, default)
    if len(tr) < 2:
        v = np.array(tr[0][1])
        return lambda t: v
    L, loop = an.length, an.loop
    return lambda t: Anim.sample(tr, t % L if loop else t)


def way(an):
    """fn(t) -> (yaw, pitch, reach) of the chain's end, fn(t) -> weight."""
    led = _of(an, "led", (1.0 if getattr(an, "whip", None) else 0.0,))
    return _of(an, "whip", (0.0, 0.0, 1.0)), lambda t: float(led(t)[0])


class Reach:
    """An overlay: the right arm holds the hand where the chain's swing needs it, and the fist turns with it. elbow: which way
    the elbow points, seen from the chest."""

    def __init__(self, an, elbow=(-0.55, -0.75, -0.35)):
        self.an, self.elbow, self.sk = an, v3(elbow), None

    def bind(self, sk):
        self.sk = sk
        self.k = float(sk.gpos["head"][1]) / 1.57
        self.tracks = self.an.resolved(list(sk.names) + ["weapon@aim"])
        self.way, self.led = way(self.an)
        self.arm = self.led
        if getattr(self.an, "arm", None):
            fn = _of(self.an, "arm", (0.0,))
            self.arm = lambda t: float(fn(t)[0])
        self.memo = {}

    def _euler(self, bone, t):
        e = np.array(Anim.sample(self.tracks[bone], t), float)
        for fn in self.an.overlays:
            d = fn(bone, t) if fn is not self else None
            if d is not None:
                e = e + np.array(d)
        return e

    @staticmethod
    def _angles(R):
        return np.array([math.degrees(q) for q in (math.asin(max(-1.0, min(1.0, -R[1, 2]))), math.atan2(R[0, 2], R[2, 2]), math.atan2(R[1, 0], R[1, 1]))])

    def _mix(self, bone, t, R, w):
        """What has to be added to the written angles of a bone for the rotation R, by the share w."""
        e0 = self._euler(bone, t)
        if w < 0.999:
            q0, q1 = mat_to_quat(euler_deg(*e0)), mat_to_quat(R)
            R = quat_to_mat(slerp(q0, q1, w))
        return self._angles(R) - e0

    def solve(self, t):
        t = round(t, 5)
        if t in self.memo:
            return self.memo[t]
        sk, k = self.sk, self.k
        w, wl = (min(1.0, max(0.0, fn(t))) for fn in (self.arm, self.led))
        got = self.memo[t] = {}
        if max(w, wl) <= 0.001:
            return got
        up = []
        b = sk.parent["upperarm_R"]
        while b is not None:
            up.append(b)
            b = sk.parent[b]
        G, P = np.eye(3), None
        for b in reversed(up):
            P = sk.gpos[b] + self._euler("root", t) if P is None else P + G @ sk.local(b)
            G = G @ euler_deg(*self._euler(b, t))
            if b == "hips":
                H = G.copy()
            if b == "chest":
                C, GC = P.copy(), G.copy()
        y, p, _ = self.way(t + getattr(self.an, "lag", 0.045))
        # the fist lies along the chain
        d, u = H.T @ direction(y, p), H.T @ direction(y, p + 90.0)         # (its back stays up, also when the chain goes over his head)
        aim = np.column_stack([np.cross(u, d), u, d])
        e0 = self._euler("weapon@aim", t)                                  # (yaw, pitch, roll)
        q0, q1 = mat_to_quat(euler_deg(e0[1], e0[0], e0[2])), mat_to_quat(aim)
        e = self._angles(quat_to_mat(slerp(q0, q1, wl)))
        got["weapon@aim"] = np.array([e[1], e[0], e[2]]) - e0
        if w <= 0.001:
            return got
        # no further round the body than an arm gets, unless it goes over the head
        low = max(0.0, math.cos(math.radians(p)))
        if low > 0.0:
            face = math.degrees(math.atan2(GC[0, 2], GC[2, 2]))
            r = (y - face + 180.0) % 360.0 - 180.0
            y = face + r + (min(ACROSS, max(-BACK, r)) - r) * min(1.0, low * 1.6 - 0.35 if low > 0.22 else 0.0)
        sh = P + G @ sk.local("upperarm_R")
        goal = C + direction(y, p) * R0 * k
        g = GC.T @ (goal - C) / k                                          # never behind his back: past his right side
        s = _step(0.16, -0.08, g[2]) * _step(0.46, 0.26, g[1])
        g[0] += (min(g[0], -0.32) - g[0]) * s
        goal = C + GC @ g * k
        a0, f0 = sk.local("forearm_R"), sk.gpos["weapon"] - sk.gpos["forearm_R"]
        la, lf = np.linalg.norm(a0), np.linalg.norm(f0)
        d = goal - sh
        far = min(max(np.linalg.norm(d), 0.26 * k), (la + lf) * 0.985)
        d = normalize(d)
        x = (la * la - lf * lf + far * far) / (2 * far)
        h = math.sqrt(max(la * la - x * x, 1e-6))
        e = GC @ self.elbow                                                # the elbow: down and back, square to the line from the shoulder to the hand
        e = e - d * (e @ d)
        if np.linalg.norm(e) < 0.12:
            e = np.cross(d, GC @ v3(0, 0, 1))
        E = sh + d * x + normalize(e) * h
        u, v = normalize(E - sh), normalize(sh + d * far - E)
        ahead = GC @ v3(0, 0, 1)
        bend = v - u * (v @ u)
        bend = normalize(bend if np.linalg.norm(bend) > 0.02 else ahead - u * (ahead @ u))
        a, z = normalize(a0), v3(0, 0, 1)
        z = normalize(z - a * (z @ a))
        F0 = np.column_stack([a, z, np.cross(a, z)])
        F1 = np.column_stack([u, bend, np.cross(u, bend)])
        Gu = F1 @ F0.T
        s = np.linspace(0, 150, 301)                                      # how far the elbow has to bend for the hand to be there
        n = normalize(f0)
        c, q = np.cos(np.radians(s)), np.sin(np.radians(s))
        way_ = np.stack([np.full_like(s, n[0]), n[1] * c + n[2] * q, -n[1] * q + n[2] * c], 1) @ Gu.T
        ang = -float(s[int(np.argmin(((way_ - v) ** 2).sum(1)))])
        got["upperarm_R"] = self._mix("upperarm_R", t, G.T @ Gu, w)
        got["forearm_R"] = self._mix("forearm_R", t, euler_deg(ang, 0, 0), w)
        return got

    def __call__(self, bone, t):
        if bone not in ("upperarm_R", "forearm_R", "weapon@aim") or self.sk is None:
            return None
        d = self.solve(t).get(bone)
        return None if d is None else tuple(d)


def _solids(ch, poses, F):
    C0 = np.array([[P[b] + G[b] @ np.asarray(a, float) for b, a, *_ in ch.solids] for G, P in poses]).reshape(F, -1, 3)
    C1 = np.array([[P[b] + G[b] @ np.asarray(e, float) for b, _, e, *_ in ch.solids] for G, P in poses]).reshape(F, -1, 3)
    return C0, C1, np.array([s[3] for s in ch.solids]) + ch.r, np.array([s[4] for s in ch.solids]) + ch.r


def along(p, n):
    """n points evenly along a line of points."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    q = np.linspace(0, s[-1], n)
    return np.stack([np.interp(q, s, p[:, c]) for c in range(3)], 1)


def _keep_out(x, c0, c1, r0, r1, floor):
    """Points moved out of the body and up onto the ground."""
    if len(r0):
        ab = c1 - c0
        aa = np.maximum((ab * ab).sum(1), 1e-9)
        q = np.arange(len(x))
        for _ in range(3):
            t = np.clip(((x[:, None] - c0[None]) * ab[None]).sum(2) / aa[None], 0, 1)
            d = x[:, None] - (c0[None] + t[..., None] * ab[None])
            l = np.maximum(np.sqrt((d * d).sum(2)), 1e-9)
            dep = np.maximum(r0[None] + (r1 - r0)[None] * t - l, 0)
            c = dep.argmax(1)
            x[1:] += (d[q, c] * (dep[q, c] / l[q, c])[:, None])[1:]
    x[:, 1] = np.maximum(x[:, 1], floor)
    return x


def apply(skel, frames, an):
    """New frames with the places, turns and sizes of the chain's bones set."""
    ch = getattr(skel, "chain", None)
    if ch is None or len(frames) < 2:
        return frames
    F, N = len(frames), len(ch.bones)
    dt = an.length / (F - 1)
    k = float(skel.gpos["head"][1]) / 1.57
    poses = [rope_anim._pose(skel, *f) for f in frames]
    par, hand = ch.parent, ch.hand
    A = np.array([P[hand] for G, P in poses])
    C0, C1, S0, S1 = _solids(ch, poses, F)
    floor = ch.r
    us = np.linspace(0, 1, POINTS)
    # as it hangs
    n = 7
    coil = _of(an, "coil", (ch.hang,))
    hang = [float(coil(i * dt)[0]) for i in range(F)]
    L = np.full(n, max(hang) / n)
    x0 = A[0] + np.arange(n + 1)[:, None] * v3(0, -L[0], 0)
    rope = rope_anim.Rope([f"_{i}" for i in range(n)], x0[-1], bend=1.5, damp=getattr(an, "damp", 2.4), r=ch.r, top=7.0)
    rope.rest = 2.2
    H = rope_anim._simulate(rope, x0, L, A, None, None, None, C0, C1, S0, S1, dt, an.loop, floor, k, [(G["chest"], P["chest"]) for G, P in poses])
    led = bool(getattr(an, "whip", None))
    if led:
        W, wl = way(an)
        lag, sag = getattr(an, "lag", 0.045), getattr(an, "sag", 0.03)
    lay = getattr(an, "lay", None)
    X = np.zeros((F, POINTS, 3))
    for f in range(F):
        t = f * dt
        q = us * hang[f] / L[0]                                             # the line through the points that hang, as long as it is let down
        i = np.minimum(q.astype(int), n - 1)
        x = H[f][i] + (H[f][i + 1] - H[f][i]) * (q - i)[:, None]
        w = min(1.0, max(0.0, wl(t))) if led else 0.0
        if w > 0.0:
            c = poses[f][1]["chest"]
            reach = float(W(t)[2])
            y = np.zeros((POINTS, 3))
            for j, u in enumerate(us):
                yaw, pitch, _ = W(t + lag * (1 - u))
                y[j] = c + direction(yaw, pitch) * (R0 + (reach - R0) * u) * k
            y[:, 1] -= sag * reach * k * 4 * us * (1 - us)
            y += (A[f] - y[0]) * ((1 - us) ** 2)[:, None]
            x = x * (1 - w) + y * w
        if lay is not None:
            y, w = lay(t, A[f])
            if w > 0.0:
                x = x * (1 - w) + along(np.asarray(y, float), POINTS) * w
        x = _keep_out(x, C0[f], C1[f], S0, S1, floor)
        for _ in range(2):
            x[1:-1] = (x[:-2] + 2 * x[1:-1] + x[2:]) / 4
        x[0] = A[f]
        X[f] = x
    T = N * ch.link
    D, Q = np.zeros((F, N, 3)), np.zeros((F, N, 3, 3))
    at, size = np.zeros((F, N, 3)), np.zeros((F, N))
    for f in range(F):
        x = X[f]
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(x, axis=0), axis=1))]
        E = s[-1]
        if E > T * 1.05:                                                    # longer than the whole chain: its end stays behind
            x, s = x[0] + (x - x[0]) * (T * 1.05 / E), s * (T * 1.05 / E)
            E = s[-1]
        k1 = max(1.0, E / T)
        on = lambda q: np.array([np.interp(q, s, x[:, c]) for c in range(3)])
        G = poses[f][0][par]
        prev, R = G @ v3(0, 0, 1), G
        for i in range(N):
            e1 = E - (N - 1 - i) * ch.link * k1
            e0 = max(e1 - ch.link * k1, 0.0)
            p0, p1 = on(e0), on(max(e1, 0.0))
            size[f, i] = min(max((e1 - e0) / ch.link, 0.0012), 1.06) if e1 > 0 else 0.0012
            d = p1 - p0
            if e1 <= 0.004 or np.linalg.norm(d) < 1e-4:
                d = on(0.03) - on(0.0)
            d = d / max(np.linalg.norm(d), 1e-9)
            R = rope_anim._arc(prev, d) @ R
            prev = d
            D[f, i], Q[f, i], at[f, i] = d, R, p0
    rope_anim._untwist(D, Q, an.loop)
    out = []
    for f, (local, off) in enumerate(frames):
        l = dict(local)
        G, P = poses[f][0][par], poses[f][1][par]
        for i, b in enumerate(ch.bones):
            l[b] = G.T @ Q[f, i]
            l["at:" + b] = G.T @ (at[f, i] - P)
            l["size:" + b] = float(size[f, i])
        out.append((l, off))
    return out
