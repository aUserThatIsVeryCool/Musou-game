"""Blows, written the way a fencer thinks: where the hands go and where the blade points, how far hips and chest wind up, where the
weight is. The joints are solved from that (glb.Anim writes joint angles instead; both end up in the same model).

A Move is keyed in channels. Everything is seen from the figure's place on the ground, in metres of a figure of 1.85 m and
degrees; it looks along +z, x is its left, + turns left:

    pel     x, y, z      the pelvis from where it is upright (y < 0: knees bent, > 0.12: in the air)
    hip     yaw, pitch, roll    the pelvis: where it faces, + pitch leans forward, + roll leans to its left
    che     yaw, pitch, roll    the chest, likewise (not against the hips: from the ground)
    look    yaw, pitch, weight  where the head looks (0, 0: straight ahead, at whoever it fights); weight 0: with the chest
    r       angle, far, high    the right hand round the spine: 0 in front, + to the left; how far from it; above (+) the shoulders
    aim     yaw, pitch, roll    where the weapon points (+ pitch down)
    on      weight, along       the left hand holds the weapon too, so far from the right one
    l       angle, far, high    the left hand when it does not (or the second weapon's)
    aimL    yaw, pitch, roll    where the second weapon points
    turn    degrees             everything above turned with the body: spins are written as a turn, not in every channel
    elR elL x, y, z             which way the elbows point, seen from the chest
    legs    a pose written as joint angles, for legs in the air (only around the keys that name it)
    openL openR                 fingers 0 closed .. 1 flat

What is not keyed goes along: the chest follows the hands, the hips follow the chest, the weight goes with the blow.

The rig adds what a body does by itself: the hips move first, then the chest, then the hands and the weapon (lead); hips and
chest are heavy, so they start softly and swing a little past where they stop (soft); a cutting edge leads (Style.edge).
"""
import math

import numpy as np

import glb
from glb import Anim, Track, align, euler_deg, mat_to_quat, normalize, quat_to_mat, rot_y, rot_z, slerp, v3

LEGS = ("thigh_L", "shin_L", "foot_L", "thigh_R", "shin_R", "foot_R")
ARM_L = ("upperarm_L", "forearm_L", "hand_L")


class Style:
    """How a fighter moves: stance (a pose written as joint angles), hold: where along the weapon the left hand holds on (None: it
    does not), follow: how much chest and hips go along with the hands, weight: 0 light and quick .. 1.5 a sledgehammer."""

    def __init__(self, stance, hold=None, follow=(0.62, 0.40), weight=0.6, edge=0, flip=360.0, tip=1.2, lead=(0.040, 0.020), second=None, left=False):
        self.stance, self.hold, self.follow, self.weight, self.edge, self.flip, self.tip = dict(stance), hold, follow, weight, edge, flip, tip
        self.lead, self.second = lead, second
        self.left = left            # the left arm is keyed in joint angles (a shield strapped to it): upperarm_L, forearm_L, hand_L


def smooth(x, a=0.0, b=1.0):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def ypr(R, near=(0.0, 0.0, 0.0)):
    """(yaw, pitch, roll) of R = Ry Rx Rz, near the given one."""
    x = math.degrees(math.asin(max(-1.0, min(1.0, -float(R[1, 2])))))
    y = math.degrees(math.atan2(R[0, 2], R[2, 2]))
    z = math.degrees(math.atan2(R[1, 0], R[1, 1]))
    best = None
    for e in ((y, x, z), (y + 180.0, 180.0 - x, z + 180.0)):
        q = tuple(a - 360.0 * round((a - n) / 360.0) for a, n in zip(e, near))
        d = sum(abs(a - n) for a, n in zip(q, near))
        if best is None or d < best[0]:
            best = (d, q)
    return best[1]


def turn_of(yaw, pitch, roll=0.0):
    return euler_deg(pitch, yaw, roll)


class _Arm:
    """Lends the finisher rig's arm solver to a skeleton."""

    def __init__(self, sk):
        self.rig = type("Rig", (), {"sk": sk, "k": 1.0})()
        self.start = {}             # {side: (which way the forearm points, seen from the chest, 1 | -1 the shaft the other way round)}: see _paths
        self.asked = {}             # what an arm was asked for last

    def __call__(self, L, G, P, s, target, how, pole, w=1.0):
        import finisher_rig
        if how is not None and how[0] == "shaft":
            self.asked[s] = G[self.rig.sk.parent[f"upperarm_{s}"]], P[f"upperarm_{s}"], target, how, v3(pole)
        return finisher_rig.Act._arm(self, L, G, P, s, target, how, pole, w)


def _pose(sk, L, off, only=None):
    G, P = {}, {}
    for b in only or sk.names:
        p = sk.parent[b]
        if p is None:
            G[b], P[b] = L[b], sk.gpos[b] + off
        else:
            G[b] = G[p] @ L[b]
            P[b] = P[p] + G[p] @ sk.local(b)
    return G, P


BODY = ("hips", "spine", "chest", "neck", "head", "upperarm_L", "upperarm_R")
ARMS = ("hips", "spine", "chest", "upperarm_L", "upperarm_R", "forearm_L", "forearm_R", "hand_L", "hand_R")


def _glide(x, hold, near, dt, slow):
    """The values x (rows) without the jumps at the places `near` (0..1): between those they stay what they are."""
    n = len(x)
    A = np.zeros((n, n))
    A[np.arange(n), np.arange(n)] = hold
    for i in range(n - 1):
        lam = (slow / dt) ** 2 * smooth(max(near[i], near[i + 1]), 0.0, 0.6) + 1e-4
        A[i, i] += lam
        A[i + 1, i + 1] += lam
        A[i, i + 1] -= lam
        A[i + 1, i] -= lam
    return np.linalg.solve(A, hold[:, None] * x)


def _near(jumps, n, dt, reach):
    """1 at the places of the jumps, down to 0 so many seconds away from them."""
    return np.array([max(0.0, 1.0 - float(np.abs(jumps + 0.5 - i).min()) * dt / reach) for i in range(n)])


def elbow(n, side):
    """Which way an elbow points when nobody says, for a hand in the direction n from its shoulder (both seen from the chest; side: 1 the
    left arm). It turns with the arm: down for a hand in front, back when the arm hangs, ahead when it is up, out for a hand on the back."""
    return align(v3(0, 0, 1), normalize(n)) @ v3(0.46 * side, -0.89, 0.0)


def _swivel(a, b, side):
    """How far the elbow a is turned about the line from the shoulder to the wrist b (0: away from the body), how far it is from
    that line, and the two directions this is measured in."""
    n = normalize(b)
    e0 = align(v3(0, 0, 1), n) @ v3(side, 0, 0)
    e1 = np.cross(n, e0)
    e = a - n * float(a @ n)
    return math.atan2(float(e @ e1), float(e @ e0)), float(np.linalg.norm(e)), e0, e1


def _answers(sk, s, asked):
    """All the ways an arm can take hold of a shaft there: [(which way the forearm points, 1 | -1, elbow, wrist, twist)], seen from the chest."""
    Gp, S, target, how, pole = asked
    fa, hd, g = f"forearm_{s}", f"hand_{s}", sk.grip
    l1, l2 = float(np.linalg.norm(sk.local(fa))), float(np.linalg.norm(sk.local(hd)))
    ru, rf = normalize(sk.local(fa)), normalize(sk.local(hd))
    T, axis = Gp.T @ (target - S), Gp.T @ how[1]
    out = []
    for sg in (1.0, -1.0) if how[2] else (1.0,):
        for f in (normalize(T), v3(0, 1, 0), v3(0, -1, 0), v3(1, 0, 0), v3(-1, 0, 0), v3(0, 0, 1), v3(0, 0, -1)):
            Gfa = align(rf, f)
            for _ in range(40):
                R, tw = glb._hand_on(f, axis * sg, Gfa)
                W = T + R[:, 1] * g
                d = min(max(float(np.linalg.norm(W)), abs(l1 - l2) + 0.02), (l1 + l2) * 0.997)
                n = normalize(W)
                a = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
                q = pole - n * float(pole @ n)
                q = normalize(q) if np.linalg.norm(q) > 1e-3 else normalize(np.cross(n, v3(0, 0, 1)))
                E = n * a + q * math.sqrt(max(0.0, l1 * l1 - a * a))
                new = normalize(n * d - E)
                Gua = align(ru, E)
                Gfa = align(Gua @ rf, new) @ Gua
                done = float(np.linalg.norm(new - f)) < 2e-4
                f = normalize(f + new)
                if done:
                    break
            if done and not any(np.linalg.norm(E - o[2]) + np.linalg.norm(n * d - o[3]) < 0.04 and sg == o[1] for o in out):
                out.append((f, sg, E, n * d, tw))
    return out


def _paths(sk, frames, times, loop, asked, most=9.0):
    """A hand can take hold of a shaft in two ways, now and then: where the arm jumps between them from one picture to the next, it is
    looked for the way through the whole clip with the fewest jumps that still is what it was wherever possible.
    {side: [which answer in every frame (as for _Arm.start)]}."""
    dt = float(times[1] - times[0])
    rows = [_pose(sk, L, off, ARMS) for L, off in frames]
    N = len(rows) - 1 if loop else len(rows)
    out = {}
    for s, calls in asked.items():
        if len(calls) < len(rows):                      # (not on the shaft all the time)
            continue
        E = np.array([G["chest"].T @ (P[f"forearm_{s}"] - P[f"upperarm_{s}"]) for G, P in rows])
        W = np.array([G["chest"].T @ (P[f"hand_{s}"] - P[f"upperarm_{s}"]) for G, P in rows])
        if np.linalg.norm(np.diff(E, axis=0), axis=1).max() < most * dt:
            continue
        cand = [_answers(sk, s, calls[i]) for i in range(N)]
        if min(len(c) for c in cand) == 0 or max(len(c) for c in cand) < 2:
            continue
        order = list(range(N)) * (3 if loop else 1)
        cost, back = None, []
        for m, i in enumerate(order):
            own = np.array([min(0.3, float(np.linalg.norm(c[2] - E[i]) + np.linalg.norm(c[3] - W[i]))) * 13.0 + 3.0 * (c[4] / 1.75) ** 2 for c in cand[i]]) * dt
            if not loop and m in (0, len(order) - 1):
                own *= 40.0                             # it begins and ends as it was: there other clips go on
            if cost is None:
                cost = own
                continue
            p = cand[order[m - 1]]
            go = np.array([[6.0 * (float(np.linalg.norm(c[2] - b[2])) + float(np.linalg.norm(c[3] - b[3]))) for b in p] for c in cand[i]]) + cost
            back.append(go.argmin(1))
            cost = go.min(1) + own
        at = int(cost.argmin())
        way = [at]
        for b in reversed(back):
            at = int(b[at])
            way.append(at)
        way = way[::-1]
        way = way[N:2 * N] + way[N:N + 1] if loop else way
        out[s] = [cand[i % N][j][:2] for i, j in enumerate(way)]
    return out


def _calm_elbows(sk, frames, times, loop, most=5.5, slow=0.065):
    """Where a hand passes the way its elbow points to, the elbow jumps to the other side (faster than `most` metres a second). It should
    swing round instead, outside the body, and preferably while the arm is stretched. {side: which way it has to point for that}."""
    dt = float(times[1] - times[0])
    rows = [_pose(sk, L, off, ARMS) for L, off in frames]
    N = len(rows) - 1 if loop else len(rows)
    out = {}
    for s, sg in (("L", 1.0), ("R", -1.0)):
        a = [G["chest"].T @ (P[f"forearm_{s}"] - P[f"upperarm_{s}"]) for G, P in rows]
        n = [normalize(G["chest"].T @ (P[f"hand_{s}"] - P[f"upperarm_{s}"])) for G, P in rows]
        phi = np.array([_swivel(p, q, sg)[0] for p, q in zip(a, n)])            # (from outside the body, for the way round)
        e = [p - q * float(p @ q) for p, q in zip(a, n)]
        bend = np.array([float(np.linalg.norm(q)) for q in e])
        if loop:
            n, e, phi, bend = n[:N] * 3, e[:N] * 3, np.tile(phi[:N], 3), np.tile(bend[:N], 3)
        m = len(n)
        # the direction of the elbow is carried along from picture to picture; how far is it turned against that?
        base, psi, jump = [normalize(e[0]) if bend[0] > 1e-6 else elbow(n[0], sg)], np.zeros(m), np.zeros(m - 1, bool)
        for i in range(1, m):
            base.append(align(n[i - 1], n[i]) @ base[-1])
            if bend[i] < 1e-4:
                psi[i] = psi[i - 1]
                continue
            q = math.atan2(float(np.cross(base[i], e[i]) @ n[i]), float(e[i] @ base[i]))
            d = (q - psi[i - 1] + math.pi) % (2 * math.pi) - math.pi
            if 2.0 * math.sin(0.5 * abs(d)) * min(bend[i - 1], bend[i]) > most * dt:
                jump[i - 1] = True
                if min(n[i - 1][2], n[i][2]) > -0.92 and abs(phi[i] - phi[i - 1] - d) > math.pi:      # (the short way leads through the body)
                    d -= math.copysign(2 * math.pi, d)
            psi[i] = psi[i - 1] + d
        if not jump.any():
            continue
        psi = _glide(psi[:, None], (bend / 0.10) ** 2 + 0.02, _near(np.nonzero(jump)[0], m, dt, 0.16), dt, slow)[:, 0]
        way = [glb._rot(q, float(x)) @ b for q, x, b in zip(n, psi, base)]
        out[s] = way[N:2 * N] + way[2 * N:2 * N + 1] if loop else way
    return out


def calm(sk, frames, times, loop):
    """The same for a finished clip, however it was made: the elbows go round, the hands stay exactly where and how they are."""
    if len(times) < 4 or "hand_L" not in sk.parent:
        return frames
    s = getattr(getattr(sk, "chain", None), "leads", None)              # (a hand that a chain drags along, see anchor_anim.py)
    if s and not loop:
        frames = _calm_hand(sk, frames, times, np.zeros(len(times)), _Arm(sk), s, most=17.0)
    want = _calm_elbows(sk, frames, times, loop, most=6.5)
    if not want:
        return frames
    out = []
    for i, (L, off) in enumerate(frames):
        L = dict(L)
        G, P = _pose(sk, L, off, ARMS)
        C = G["chest"]
        for s, way in want.items():
            ua, fa, hd = f"upperarm_{s}", f"forearm_{s}", f"hand_{s}"
            n = normalize(P[hd] - P[ua])
            e, w = P[fa] - P[ua], C @ way[i]
            e, w = e - n * float(e @ n), w - n * float(w @ n)
            if np.linalg.norm(e) < 0.004 or np.linalg.norm(w) < 1e-6:
                continue
            R = glb._rot(n, math.atan2(float(np.cross(e, w) @ n), float(e @ w)))
            Gu, Gf = R @ G[ua], R @ G[fa]
            L[ua], L[fa], L[hd] = G[sk.parent[ua]].T @ Gu, Gu.T @ Gf, Gf.T @ G[hd]
        out.append((L, off))
    return out


def _calm_hand(sk, frames, times, firm, arm, s="L", most=13.0, slow=0.045):
    """A hand that reaches for a shaft that flies past, or lets go of it, takes the short way: no faster than `most` metres a second.
    firm: how firmly it holds on (0..1) in every frame: there it stays where it is."""
    dt = float(times[1] - times[0])
    rows = [_pose(sk, L, off, ARMS) for L, off in frames]
    C = [G["chest"].T for G, _ in rows]
    W = np.array([c @ (P[f"hand_{s}"] - P[f"upperarm_{s}"]) for c, (G, P) in zip(C, rows)])
    f, n = np.asarray(firm, float), len(rows)
    jump = np.linalg.norm(np.diff(W, axis=0), axis=1) > most * dt
    jump &= (f[1:] < 0.98) | (f[:-1] < 0.98)
    if not jump.any():
        return frames
    near = _near(np.nonzero(jump)[0], n, dt, 0.12)
    q = np.array([mat_to_quat(c @ G[f"hand_{s}"]) for c, (G, _) in zip(C, rows)])
    for i in range(1, n):
        q[i] *= 1.0 if float(q[i] @ q[i - 1]) >= 0.0 else -1.0
    e = np.array([c @ (P[f"forearm_{s}"] - P[f"upperarm_{s}"]) for c, (G, P) in zip(C, rows)])
    e = np.array([normalize(a - normalize(b) * float(a @ normalize(b))) for a, b in zip(e, W)])
    way = _glide(np.concatenate([W, q, e], 1), np.where(f >= 0.98, 1e4, 1.0 + 60.0 * (1.0 - near) ** 4), near, dt, slow)
    out = []
    for i, (L, off) in enumerate(frames):
        if near[i] > 0.0 and f[i] < 0.98:
            L = dict(L)
            G, P = rows[i]
            Gc = G["chest"]
            R = Gc @ quat_to_mat(way[i, 3:7] / np.linalg.norm(way[i, 3:7]))
            arm(L, *_pose(sk, L, off), s, P[f"upperarm_{s}"] + Gc @ way[i, :3] - R[:, 1] * sk.grip, ("hand", R), way[i, 7:])
        out.append((L, off))
    return out


class Move(Anim):
    """A clip keyed in the channels above."""

    def __init__(self, name, length, style, loop=False, tail=0.0):
        super().__init__(name, length, style.stance, loop=loop)
        self.style, self.tail = style, tail
        self.rows = []              # (t, ease, {channel: value})
        self.chain = None
        self.soft = True
        self.auto = True            # chest and hips go along with the hands where they are not keyed
        self.items = {}             # "scale:<bone>": [(t, on)]
        self.extra = []             # (channel, fn(t) -> 3 values): added to the keys (breathing, swaying)
        self.after = None           # (move, t): begins where that one is at t (the next blow of a combo)

    # -- keys ------------------------------------------------------------------------------------------------------------------
    def k(self, t, e="smooth", **ch):
        """Keys channels at t. pose=<joint angles> keys all of them from a pose; what is named beside it goes before it."""
        self.rows.append((float(t), e, ch))
        return self

    def show(self, bone, *rows):
        """A thing in a hand appears or goes: (t, True | False)."""
        self.items["scale:" + bone] = rows
        return self

    # -- solving ---------------------------------------------------------------------------------------------------------------
    def _from_pose(self, sk, pose, near):
        """The channels of a pose written as joint angles."""
        k = float(sk.gpos["head"][1]) / 1.57
        p = {**self.style.stance, **pose}
        tr = {b: Track([(0.0, tuple(float(x) for x in v), "smooth")]) for b, v in p.items()}
        L, off = glb.evaluate_pose(sk, tr, (), 0.0)
        G, P = _pose(sk, L, off)
        c = {"pel": tuple(v3(p.get("root", (0, 0, 0))) / k)}
        c["hip"] = ypr(G["hips"], near.get("hip", (0, 0, 0)))
        c["che"] = ypr(G["chest"], near.get("che", (0, 0, 0)))
        h = ypr(G["head"], near.get("look", (0, 0, 0)))
        c["look"] = (h[0], h[1], 1.0)
        g = sk.grip
        mid = 0.5 * (P["upperarm_L"] + P["upperarm_R"])

        def hand(q, n):
            d = (q - mid) / k
            a = math.degrees(math.atan2(d[0], d[2]))
            return (a - 360.0 * round((a - n[0]) / 360.0), math.hypot(d[0], d[2]), float(d[1]))
        if "weapon" in P:
            c["r"] = hand(P["weapon"], near.get("r", (0, 0, 0)))
            c["aim"] = ypr(G["weapon"], near.get("aim", (0, 0, 0)))
        else:
            c["r"] = hand(P["hand_R"] - G["hand_R"][:, 1] * g, near.get("r", (0, 0, 0)))
        c["l"] = hand(P["hand_L"] - G["hand_L"][:, 1] * g, near.get("l", (0, 0, 0)))
        two = self.style.second
        if two and two in P:
            c["l"] = hand(P[two], near.get("l", (0, 0, 0)))
            c["aimL"] = ypr(G[two], near.get("aimL", (0, 0, 0)))
        ik = p.get("ikL", (0.0, 0.0, 0.0))
        c["on"] = (min(1.0, ik[0]), ik[1], 0.0) if ik[0] > 0 or self.style.hold is None else (0.0, self.style.hold, 0.0)
        c["turn"] = (0.0, 0.0, 0.0)
        for b in LEGS + (ARM_L if self.style.left else ()):
            c[b] = tuple(float(x) for x in p.get(b, (0, 0, 0)))
        return c

    def leaves(self, sk, t):
        """Its channels at t, for the move that goes on from there; whole turns are forgotten."""
        tr = self._tracks(sk)
        c = {n: tuple(float(x) for x in Anim.sample(q, t)) for n, q in tr.items()}
        rest = c.get("turn", (0.0,))[0]
        rest -= 360.0 * round(rest / 360.0)
        for n in ("hip", "che", "aim", "aimL", "r", "l", "look"):
            if n in c:
                c[n] = (c[n][0] + rest,) + c[n][1:]
        c["turn"] = (0.0, 0.0, 0.0)
        return c

    def _tracks(self, sk):
        rows = sorted(self.rows, key=lambda r: r[0])
        if self.after is not None and (not rows or rows[0][0] > 0.0):
            rows.insert(0, (0.0, "smooth", {"from": self.after[0].leaves(sk, self.after[1])}))
        if not rows or rows[0][0] > 0.0:
            rows.insert(0, (0.0, "smooth", {"pose": {}}))
        now, keys = {}, {}
        for t, e, ch in rows:
            c = {}
            if "from" in ch:                            # yaw angles near what comes next, not a whole turn away
                c = dict(ch["from"])
                nxt = next((r[2] for r in rows if r[0] > t), {})
                for n in ("aim", "aimL", "r", "l"):
                    if n in nxt and n in c:
                        c[n] = (c[n][0] - 360.0 * round((c[n][0] - nxt[n][0]) / 360.0),) + tuple(c[n][1:])
                for n, v in c.items():
                    keys.setdefault(n, []).append((t, v, e))
                    now[n] = v
                continue
            if "pose" in ch:
                c.update(self._from_pose(sk, ch["pose"], now))
                tn = now.get("turn", (0.0,))[0]
                full = 360.0 * round(tn / 360.0)
                c["turn"] = (full, 0.0, 0.0)            # (after a spin it stands as before, some turns on)
            for n, v in ch.items():
                if n == "pose":
                    continue
                if n == "legs":
                    c.update({b: tuple(float(x) for x in v[b]) for b in LEGS if b in v})
                    continue
                v = v if isinstance(v, (tuple, list, np.ndarray)) else (v,)
                old = now.get(n) if len(v) < 3 else None
                c[n] = tuple(float(x) for x in v) + (tuple(old[len(v):]) if old is not None and n not in ("on",) else (0.0,) * (3 - len(v)))
            if self.auto and "pose" not in ch and ("r" in ch or "l" in ch and self.style.second):
                f, (fc, fh) = self.style, self.style.follow
                a = c["r"][0] if "r" in ch else c["l"][0]
                if f.second and "r" in ch and "l" in ch:
                    a = 0.5 * (c["r"][0] + c["l"][0])
                if "che" not in ch:
                    c["che"] = (fc * a, 11.0, 0.10 * a)
                if "hip" not in ch:
                    c["hip"] = (fh * a, 4.0, 0.04 * a)
            if "legs" not in ch and "pose" not in ch and any(n in ch for n in ("pel", "hip", "che", "r", "l")):
                # on the ground the legs are worked out from the feet (footwork.py); a key that is only about the hands leaves them alone
                c.update({b: tuple(float(x) for x in self.style.stance.get(b, (0, 0, 0))) for b in LEGS})
            if "look" in c and len(ch.get("look", (0, 0, 0))) < 3:
                c["look"] = (c["look"][0], c["look"][1], 1.0)
            for n, v in c.items():
                keys.setdefault(n, []).append((t, v, e))
                now[n] = v
        out = {}
        for n, rs in keys.items():
            tr = Track(rs)
            tr.loop = self.loop
            if tr[-1][0] < self.length:
                tr.append((self.length, tr[0][1] if self.loop else tr[-1][1], "smooth"))
            out[n] = tr
        return out

    def _soften(self, tr, times):
        """Hips and chest as something heavy: they lag behind what is asked, are asked that much earlier, and swing past it."""
        w = self.style.weight
        L = self.length
        out = {}
        for n, (f, z) in (("pel", (5.6 - 1.4 * w, 0.62)), ("hip", (6.4 - 1.6 * w, 0.60)), ("che", (6.0 - 1.4 * w, 0.52))):
            if n not in tr:
                continue
            w0 = 2 * math.pi * f
            lag = 2 * z / w0 * 0.92
            h = 1.0 / 240.0
            m = int(round(L / h)) + 1
            T = np.arange(m) * h
            ask = np.array([Anim.sample(tr[n], (t + lag) % L if self.loop else min(t + lag, L)) for t in T])
            x, v = np.array(Anim.sample(tr[n], 0.0), float), np.zeros(3)
            X = np.zeros((m, 3))
            for q in range(3 if self.loop else 1):
                for i in range(m):
                    X[i] = x
                    a = w0 * w0 * (ask[i] - x) - 2 * z * w0 * v
                    v = v + a * h
                    x = x + v * h
            plain = np.array([Anim.sample(tr[n], t) for t in T])
            if self.loop:
                u = np.ones(m)
            else:                                     # begins and ends exactly as keyed
                a, b = min(0.05, 0.25 * L), min(0.16, 0.3 * L)
                u = np.array([smooth(t, 0.0, a) * smooth(L - t, 0.0, b) for t in T])
            out[n] = (T, plain + (X - plain) * u[:, None])
        return out

    def solve(self, sk, times):
        """[(local rotations, root offset)] for the times."""
        self._seen = {}
        frames = self._solve(sk, times)
        if len(times) < 4:
            return frames
        calm = {"start": _paths(sk, frames, times, self.loop, self._asked)}
        if calm["start"]:
            frames = self._solve(sk, times, calm)
        calm.update(_calm_elbows(sk, frames, times, self.loop))
        if len(calm) > 1:
            frames = self._solve(sk, times, calm)
        if self.loop or self.style.left or self.style.second in sk.parent:
            return frames
        return _calm_hand(sk, frames, times, [self._seen.get(i, (0.0,))[0] for i in range(len(times))], _Arm(sk))

    def _solve(self, sk, times, calm=None):
        """calm: {side: which way the elbow points in every frame, seen from the chest}, for a second go (_calm_elbows); "start": see _paths."""
        k = float(sk.gpos["head"][1]) / 1.57
        tr = self._tr = self._tracks(sk)
        soft = self._soften(tr, times) if self.soft and self.length > 0.2 else {}
        L_, st = self.length, self.style
        arm = _Arm(sk)
        if not calm:
            self._asked = {"R": {}, "L": {}}
        second = st.second if st.second in sk.parent else None
        ident = {b: np.eye(3) for b in sk.names}

        def at(n, t, d=(0.0, 0.0, 0.0)):
            if n not in tr:
                return np.array(d, float)
            t = t % L_ if self.loop else min(max(t, 0.0), L_)
            if n in soft:
                T, X = soft[n]
                v = np.array([np.interp(t, T, X[:, c]) for c in range(3)])
            else:
                v = np.array(Anim.sample(tr[n], t), float)
            for c, fn in self.extra:
                if c == n:
                    v = v + np.asarray(fn(t), float)
            return v
        frames = []
        lo = getattr(sk, "slide", None) or 0.14 * k
        for i, t in enumerate(times):
            t = float(t)
            w = 1.0 if self.loop else smooth(t, 0.0, 0.08) * smooth(L_ - t, 0.0, 0.12)
            tp, tc = t + st.lead[0] * w, t + st.lead[1] * w
            L = dict(ident)
            turn = lambda q: float(at("turn", q)[0])
            hy, hp, hr = at("hip", tp)
            cy, cp, cr = at("che", tc)
            Gh = turn_of(hy + turn(tp), hp, hr)
            Gc = turn_of(cy + turn(tc), cp, cr)
            L["hips"] = Gh
            rel = mat_to_quat(Gh.T @ Gc)
            one = np.array([0.0, 0.0, 0.0, 1.0])
            L["spine"] = quat_to_mat(slerp(one, rel, 0.45))
            L["chest"] = L["spine"].T @ (Gh.T @ Gc)
            off = at("pel", tp) * k
            for b in LEGS:
                if b in sk.parent:
                    L[b] = euler_deg(*at(b, t))
            G, P = _pose(sk, L, off, BODY)
            # the head looks at whoever stands ahead
            ly, lp, lw = at("look", t + 0.01 * w, (0.0, 0.0, 1.0))
            if lw > 0.0:
                R = Gc.T @ turn_of(ly + turn(t), lp)
                y, p, _ = ypr(R)
                y = 74.0 * math.tanh(y / 74.0) if abs(y) < 150.0 else 74.0 * math.copysign(1, y) * max(0.0, (180.0 - abs(y)) / 30.0)
                p = max(-42.0, min(40.0, p))
                for b, q in (("neck", 0.38), ("head", 0.62)):
                    L[b] = quat_to_mat(slerp(one, mat_to_quat(euler_deg(p * q, y * q, -0.10 * y * q)), min(1.0, lw)))
            G, P = _pose(sk, L, off)
            mid = 0.5 * (P["upperarm_L"] + P["upperarm_R"])
            tn = turn(t)

            def place(c):
                a = math.radians(c[0] + tn)
                return mid + v3(math.sin(a) * c[1], c[2], math.cos(a) * c[1]) * k
            def beside(q, s):
                """A free hand on its way from the front to the back goes round the shoulder, down past the hip, not through the armpit."""
                v = Gc.T @ (q - P[f"upperarm_{s}"])
                least, m = 0.36 * k * (1.0 - smooth(v[2] / k, 0.02, 0.16)), float(np.linalg.norm(v))
                if m >= least:
                    return q
                v = v + v3(0.10 if s == "L" else -0.10, -0.12, 0.0) * k * (1.0 - m / least)
                return P[f"upperarm_{s}"] + Gc @ normalize(v) * least
            armed = "weapon" in sk.parent
            rc = at("r", t)
            g = place(rc)
            high = smooth(rc[2], -0.10, 0.35)
            rp = at("elR", t)
            own = np.any(np.abs(rp) > 1e-3)
            rp = rp if np.any(np.abs(rp) > 1e-3) else v3(-0.75 - 0.15 * high, -1.0 + 1.1 * high, -0.55 + 1.1 * high)
            if calm and "R" in calm:
                rp = calm["R"][i]
            arm.start = {s: way[i] for s, way in calm["start"].items()} if calm else {}
            arm.asked = {}
            seen = self._seen.get(i) if calm else None
            if seen and seen[0] > 0.01:
                g = seen[1]
            if armed:
                ay, ap, ar = at("aim", t)
                Gw = turn_of(ay + tn, ap, ar)
                e, back = arm(L, G, P, "R", g, ("shaft", Gw[:, 2], False), rp)
                if e > 0:
                    g = g + back * e
                G, P = _pose(sk, L, off)
                L["weapon"] = G["hand_R"].T @ Gw
            else:
                g = beside(g, "R")
                arm(L, G, P, "R", g, None, rp if own or calm and "R" in calm else elbow(Gc.T @ (g - P["upperarm_R"]), -1.0))
            G, P = _pose(sk, L, off)
            lc = at("l", t)
            hl = smooth(lc[2], -0.10, 0.35)
            lpole = at("elL", t)
            own = np.any(np.abs(lpole) > 1e-3)
            lpole = lpole if np.any(np.abs(lpole) > 1e-3) else v3(0.75 + 0.15 * hl, -1.0 + 1.1 * hl, -0.50 + 1.1 * hl)
            if calm and "L" in calm:
                lpole = calm["L"][i]
            on = at("on", t)
            wl = min(1.0, max(0.0, on[0])) if armed else 0.0
            if st.left:
                L.update({b: euler_deg(*at(b, t)) for b in ARM_L})
                G, P = _pose(sk, L, off)
            elif second:
                y, p, r_ = at("aimL", t)
                Gl = turn_of(y + tn, p, r_)
                arm(L, G, P, "L", place(lc), ("shaft", Gl[:, 1 if second == "shield_L" else 2], False), lpole)
                G, P = _pose(sk, L, off)
                L[second] = G["hand_L"].T @ Gl
            elif wl < 0.999:
                q = beside(place(lc), "L")
                if not own and not (calm and "L" in calm):
                    e = elbow(Gc.T @ (q - P["upperarm_L"]), 1.0)
                    lpole = normalize(normalize(lpole) * wl + e * (1.0 - wl))
                arm(L, G, P, "L", q, None, lpole)
                G, P = _pose(sk, L, off)
            free = P["hand_L"], G["hand_L"]
            if wl > 0.01 and seen:
                arm(L, G, P, "L", P["weapon"] + G["weapon"][:, 2] * seen[2] * k, ("shaft", G["weapon"][:, 2], True), lpole)
            elif wl > 0.01:
                for _ in range(3):
                    best = None
                    sg = 1.0 if on[1] >= 0 else -1.0
                    for q in np.linspace(abs(on[1]), min(abs(on[1]), lo / k), 8):
                        L3 = dict(L)
                        e, back = arm(L3, G, P, "L", P["weapon"] + G["weapon"][:, 2] * sg * q * k, ("shaft", G["weapon"][:, 2], True), lpole)
                        if best is None or e < best[0] - 1e-4:
                            best = (e, back, L3, sg * q, arm.asked["L"])
                        if e <= 1e-4:
                            break
                    if best[0] < 0.004 or wl < 0.55:
                        break
                    g = g + best[1] * best[0] * smooth(wl, 0.55, 0.95)
                    arm(L, G, P, "R", g, ("shaft", Gw[:, 2], False), rp)
                    G, P = _pose(sk, L, off)
                    L["weapon"] = G["hand_R"].T @ Gw
                    G, P = _pose(sk, L, off)
                L.update({b: best[2][b] for b in ("upperarm_L", "forearm_L", "hand_L")})
                arm.asked["L"] = best[4]
                if not calm:
                    self._seen[i] = (wl, g, best[3])
            if 0.01 < wl < 0.999:                                       # part of the way there
                G, P = _pose(sk, L, off)
                R = quat_to_mat(slerp(mat_to_quat(free[1]), mat_to_quat(G["hand_L"]), wl))
                arm.start = {}
                arm(L, G, P, "L", free[0] + (P["hand_L"] - free[0]) * wl - R[:, 1] * sk.grip, ("hand", R), lpole)
            if not calm:
                for s, c in arm.asked.items():
                    self._asked[s][i] = c
            frames.append((L, off))
        if st.edge:
            self._edges(sk, frames, times, "weapon", st.edge, k)
            if second == "weapon_L":
                self._edges(sk, frames, times, "weapon_L", st.edge, k)
        self._fingers(sk, tr, frames, times, second)
        return frames

    def _fingers(self, sk, tr, frames, times, second):
        for S, (a, b, v) in getattr(sk, "open", {}).items():
            for (L, _), t in zip(frames, times):
                c = f"open{S}"
                if c in tr:
                    o = float(Anim.sample(tr[c], float(t))[0])
                elif S == "L":
                    o = 0.0 if second else 0.62 * (1.0 - min(1.0, max(0.0, float(Anim.sample(tr["on"], float(t))[0]))) if "on" in tr else 1.0)
                else:
                    o = 0.0 if "weapon" in sk.parent else 0.5
                ang = float(np.linalg.norm(v))
                L[f"fingers_{S}"] = rot_z(a * o)
                L[f"fingertips_{S}"] = rot_z(b * min(1.0, o * 0.92))
                L[f"thumb_{S}"] = glb._rot(v / max(ang, 1e-9), ang * min(1.0, o * 1.15)) if ang > 1e-6 else np.eye(3)

    def _edges(self, sk, frames, times, bone, edge, k):
        """Turns the blade so that its edge leads: a cut is a cut and no slap."""
        n = len(frames)
        dt = float(times[1] - times[0])
        gp = [_pose(sk, L, off) for L, off in frames]
        tip = np.array([P[bone] + G[bone][:, 2] * self.style.tip * k for G, P in gp])
        v = np.gradient(tip, dt, axis=0)
        z = np.array([G[bone][:, 2] for G, P in gp])
        v -= z * (v * z).sum(1)[:, None]
        sp = np.linalg.norm(v, axis=1)
        phi, w = np.zeros(n), np.zeros(n)
        last = 0.0
        for i in range(n):
            w[i] = smooth(sp[i], 4.0, 9.0)
            if w[i] <= 0:
                continue
            G = gp[i][0][bone]
            e = v[i] / sp[i] * edge
            a = math.degrees(math.atan2(-float(e @ G[:, 0]), float(e @ G[:, 1])))
            a -= self.style.flip * round((a - last) / self.style.flip)
            phi[i], last = a, a
        if w.max() <= 0:
            return
        lam = 5.0
        A, rhs = np.zeros((n, n)), w * phi
        for i in range(n):
            A[i, i] += w[i] + 0.02 * (1 - w[i]) + (1.0 if i in (0, n - 1) else 0.0)
            if i:
                A[i, i] += lam
                A[i - 1, i - 1] += lam
                A[i, i - 1] -= lam
                A[i - 1, i] -= lam
        x = np.linalg.solve(A, rhs)
        for i in range(n):
            frames[i][0][bone] = frames[i][0][bone] @ rot_z(math.radians(x[i]))

    def scaled(self, times):
        """{track: scales} of things that come and go."""
        out = {}
        for n, rows in self.items.items():
            v = []
            for t in times:
                on = rows[0][1]
                for q, o in rows:
                    if t >= q - 1e-6:
                        on = o
                v.append([1.0 if on else 0.001] * 3)
            out[n] = v
        return out


class Gait(Move):
    """Steps in any direction, over and over: a walk, a sidestep, backing off, the shuffle behind a raised guard.

    way = (x, z) metres a second (x to the left), T: seconds for two steps, duty: share of it a foot is on the ground. The upper
    body is keyed like any Move (at 0); swing: how far a free arm swings (degrees), carry: how much the weapon sways along."""

    def __init__(self, name, style, way, T=0.5, duty=0.55, stand=(0.45, 0.30), lift=0.07, bob=0.018, sway=0.018, twist=5.0, swing=0.0, carry=1.0, turn_out=(6.0, 30.0)):
        super().__init__(name, T, style, loop=True)
        self.way, self.duty, self.stand, self.lift, self.bob, self.sway = v3(way[0], 0, way[1]), duty, stand, lift, bob, sway
        self.twist, self.swing, self.carry, self.turn_out = twist, swing, carry, turn_out
        self.footwork = False
        self.soft = False
        speed = math.hypot(*way)
        self.meta["ground_speed"] = round(speed if way[1] >= -1e-6 or abs(way[0]) > abs(way[1]) else -speed, 3)
        if abs(way[0]) > 1e-6:
            self.meta["way"] = [round(float(q), 3) for q in way]

    def _phase(self, s, t):
        return (t / self.length + (0.0 if s == "L" else 0.5)) % 1.0

    def _foot(self, s, t, k):
        """Ball of the foot from the pelvis' place on the ground, height, pitch."""
        apart, wide = self.stand
        sg = 1.0 if s == "L" else -1.0
        ahead_ = float(self.way[2]) / max(float(np.linalg.norm(self.way)), 1e-6)
        home = v3(sg * wide / 2, 0, sg * apart / 2 - 0.075 * ahead_) * k      # (it reaches farther back, on the toes, than ahead)
        V, T, d = self.way, self.length, self.duty
        A = V * T * d * 0.5
        u = self._phase(s, t)
        speed = float(np.linalg.norm(V))
        ahead = float(V[2]) / max(speed, 1e-6)
        if u < d:
            q = u / d
            p = home + A * (1.0 - 2.0 * q)
            pit = max(0.0, ahead) * (34.0 * smooth(q, 0.55, 1.0) - 13.0 * (1.0 - smooth(q, 0.0, 0.16))) + max(0.0, -ahead) * 14.0 * (1.0 - smooth(q, 0.0, 0.3))
            pit += (1.0 - abs(ahead)) * 10.0 * smooth(q, 0.7, 1.0)
            return p, 0.0, pit
        q = (u - d) / (1.0 - d)
        e = 0.82 * smooth(q) + 0.18 * q
        p = home + A * (2.0 * e - 1.0)
        h = self.lift * k * math.sin(math.pi * q ** 0.8)
        pit = max(0.0, ahead) * (34.0 * (1.0 - smooth(q, 0.0, 0.55)) + 16.0 * math.sin(math.pi * q) * (1 - q) - 13.0 * smooth(q, 0.5, 1.0)) + max(0.0, -ahead) * 14.0 * smooth(q, 0.4, 1.0)
        pit += (1.0 - abs(ahead)) * 10.0 * (1.0 - smooth(q, 0.0, 0.4))
        return p, h, pit

    def solve(self, sk, times):
        import footwork
        k = float(sk.gpos["head"][1]) / 1.57
        T, d = self.length, self.duty
        w = 2 * math.pi / T
        mid = 0.5 * d * T                                  # the left foot is under the body, the right one swings
        ahead = float(self.way[2]) / max(float(np.linalg.norm(self.way)), 1e-6)
        tw = self.twist * abs(ahead)
        side = lambda t: math.cos(w * (t - mid))           # +1: the weight is on the left foot
        fore = lambda t: math.sin(w * (t - mid))           # +1: the right leg is ahead (it swings through after that)
        up = lambda t: -math.cos(2 * w * (t - mid))        # +1 between the feet
        sg = 1.0 if ahead >= 0 else -1.0
        add = [("pel", lambda t: (self.sway * side(t), -self.bob * (up(t) if d > 0.5 else -up(t)), 0.0)),
               ("hip", lambda t: (sg * tw * fore(t), 0.0, 1.8 * side(t))),
               ("che", lambda t: (-0.9 * sg * tw * fore(t), 0.8 * up(t), -1.2 * side(t))),
               ("look", lambda t: (0.0, -0.5 * up(t), 0.0)),
               ("r", lambda t: (-1.0 * sg * tw * self.carry * fore(t - 0.04), 0.0, 0.010 * self.carry * up(t - 0.05))),
               ("aim", lambda t: (-1.3 * sg * tw * self.carry * fore(t - 0.06), 1.4 * self.carry * up(t - 0.07), 0.0)),
               ("l", lambda t: (0.0, 0.0, 0.010 * up(t - 0.05)))]
        old, self.extra = self.extra, list(self.extra) + add
        frames = super().solve(sk, times)
        self.extra = old
        legs = (float(np.linalg.norm(sk.local("shin_L"))) + float(np.linalg.norm(sk.local("foot_L")))) * 0.990
        rows, drop = [], np.zeros(len(frames))
        for i, (L, off) in enumerate(frames):
            G, P = footwork.legs_only(sk, L, off)
            hy = footwork.yaw_of(G["hips"])
            base = 0.35 * float(Anim.sample(self._tr["hip"], 0.0)[0])
            row = {}
            for s in "LR":
                p, h, pit = self._foot(s, float(times[i]), k)
                sgn = 1.0 if s == "L" else -1.0
                front = (s == "L") == (self.stand[0] >= 0)
                yaw = base + sgn * (self.turn_out[0] if front or self.stand[0] < 0.2 else self.turn_out[1])
                ball = np.array([p[0], p[2]])
                a, R = footwork.ankle_at(sk, k, ball, yaw, h, pit, s)
                hip = P[f"thigh_{s}"]
                if np.linalg.norm(a - hip) > legs:
                    for q in np.arange(max(pit, 0.0) + 2.0, 56.0, 2.0) if ball[1] < 0.12 * k else ():
                        a, R = footwork.ankle_at(sk, k, ball, yaw, h, q, s)
                        if np.linalg.norm(a - hip) <= legs:
                            break
                    v = a - hip
                    flat = math.hypot(v[0], v[2])
                    if np.linalg.norm(v) > legs:
                        drop[i] = max(drop[i], -v[1] - math.sqrt(max(legs * legs - flat * flat, 0.04)))
                row[s] = (a, R, yaw, hy)
            rows.append(row)
        drop = footwork._even(np.maximum(drop, 0.0), True)
        out = []
        for i, (L, off) in enumerate(frames):
            off = np.asarray(off, float) - v3(0, drop[i], 0)
            G, P = footwork.legs_only(sk, L, off)
            for s, (a, R, yaw, hy) in rows[i].items():
                q = math.radians(hy + 0.6 * footwork.wrap(yaw - hy) + (8.0 if s == "L" else -8.0))
                footwork.bend(sk, L, G, P, s, a, R, v3(math.sin(q), 0.12, math.cos(q)), 1.0)
            out.append((L, off))
        return out


_FALLS = None


def falls():
    """The falls worked out by tools/falls.py: {name: (rotations, pelvis, weapon, lowest point)}, frames a second, bones."""
    global _FALLS
    if _FALLS is None:
        import os
        z = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "falls.npz"))
        names = sorted({n.split("/")[0] for n in z.files if "/" in n})
        _FALLS = {n: tuple(z[f"{n}/{c}"].astype(float) for c in "qpwh") for n in names}, float(z["fps"]), [str(b) for b in z["bones"]]
    return _FALLS


class Fall(Anim):
    """A simulated fall (tools/falls.py) on this figure: it starts from the figure's own stance (or `pose`), lies on the ground as thick as
    the figure and its kit are, and a weapon that is let go (`drop`: when) lies where it fell."""

    def __init__(self, name, clip, stance, length=None, pose=None, blend=0.10, drop=None, mirror=False, at=0.0, rate=1.0, loop=False):
        rows, fps, _ = falls()
        whole = (len(rows[clip][0]) - 1) / fps
        super().__init__(name, length or (whole - at) / rate, stance, loop=loop)
        self.clip, self.pose, self.blend, self.drop, self.mirror, self.at, self.rate = clip, dict(pose or stance), blend, drop, mirror, at, rate
        self.footwork, self.springs = False, False
        self.lost = ("weapon",) if drop is not None else ()

    def scaled(self, times):
        return {}

    def _packed(self, sk):
        """Whether something thick hangs on the figure's back, which it would lie on."""
        k = float(sk.gpos["head"][1]) / 1.57
        h = getattr(sk, "hull", None) or {}
        back = [float((q[:, 2] + sk.gpos[b][2]).min()) for b, q in h.items() if b in ("chest", "spine")]
        return bool(back) and min(back) < -0.205 * k

    def solve(self, sk, times):
        rows, fps, bones = falls()
        Q, P_, W, H = rows[self.clip + "_flat" if self.clip + "_flat" in rows and not self._packed(sk) else self.clip]
        k = float(sk.gpos["head"][1]) / 1.57
        tr = {b: Track([(0.0, tuple(float(x) for x in v), "smooth")]) for b, v in self.pose.items()}
        L0, off0 = glb.evaluate_pose(sk, tr, (), 0.0)
        G0, P0 = _pose(sk, L0, off0)
        flip = np.diag([-1.0, 1.0, 1.0])
        other = lambda b: b[:-1] + ("R" if b.endswith("L") else "L") if b.endswith(("_L", "_R")) else b
        armed = "weapon" in sk.parent
        # the weapon in this figure's hand is not the rifle of the simulation: the difference between them wears off once it is let go
        diff = None
        frames, low = [], []
        for t in times:
            x = min(max((float(t) * self.rate + self.at) * fps, 0.0), len(Q) - 1.0)
            i = min(int(x), len(Q) - 2)
            u = x - i
            w = smooth(float(t), 0.0, self.blend) if self.blend > 0 else 1.0
            L = dict(L0)
            for j, b in enumerate(bones):
                q = slerp(Q[i][j], Q[i + 1][j], u)
                R = quat_to_mat(q)
                b_ = b
                if self.mirror:
                    R, b_ = flip @ R @ flip, other(b)
                if b_ in sk.parent:
                    L[b_] = quat_to_mat(slerp(mat_to_quat(L0[b_]), mat_to_quat(R), w))
            p = P_[i] * (1 - u) + P_[i + 1] * u
            if self.mirror:
                p = p * v3(-1, 1, 1)
            off = np.asarray(off0, float) * (1 - w) + p * k * w
            G, P = _pose(sk, L, off)
            if armed:
                g = W[i] * (1 - u) + W[i + 1] * u
                Rg = quat_to_mat(slerp(W[i][3:], W[i + 1][3:], u))
                at = g[:3] * k
                if self.mirror:
                    Rg, at = flip @ Rg @ flip, at * v3(-1, 1, 1)
                held = 1.0 if self.drop is None else 1.0 - smooth(float(t), self.drop, self.drop + 0.10)
                own = G["hand_R"] @ L0["weapon"]                      # as it lies in the hand
                if held >= 1.0:
                    L["weapon"], L["at:weapon"] = L0["weapon"], np.array(sk.local("weapon"))
                else:
                    if diff is None:
                        diff = mat_to_quat(Rg.T @ own), P["weapon"] - at
                    fade_ = 1.0 - smooth(float(t), self.drop, self.drop + 0.45)
                    Rw = Rg @ quat_to_mat(slerp(np.array([0.0, 0.0, 0.0, 1.0]), diff[0], fade_))
                    pw = at + diff[1] * fade_
                    L["weapon"] = G["hand_R"].T @ Rw
                    L["at:weapon"] = G["hand_R"].T @ (pw - P["hand_R"])
            for S, (a, b, v) in getattr(sk, "open", {}).items():
                o = 0.62 if S == "L" else (0.0 if self.drop is None else 0.55 * smooth(float(t), self.drop, self.drop + 0.08))
                ang = float(np.linalg.norm(v))
                L[f"fingers_{S}"], L[f"fingertips_{S}"] = rot_z(a * o), rot_z(b * min(1.0, o * 0.92))
                L[f"thumb_{S}"] = glb._rot(v / max(ang, 1e-9), ang * min(1.0, o * 1.15)) if ang > 1e-6 else np.eye(3)
            frames.append((L, off))
            h = (H[i] * (1 - u) + H[i + 1] * u) * k
            low.append(self._lowest(sk, G, P) - h)
        # as high above the ground as the simulated body was
        low = np.array(low)
        ker = np.exp(-0.5 * (np.arange(-3, 4) / 1.4) ** 2)
        low = np.convolve(np.pad(low, 3, mode="edge"), ker / ker.sum(), "valid")
        out = []
        for (L, off), d, t in zip(frames, low, times):
            d = d * smooth(float(t), 0.0, 0.05)
            if "at:weapon" in L and self.drop is not None and float(t) > self.drop:
                G, P = _pose(sk, L, off)
                L["at:weapon"] = L["at:weapon"] + G["hand_R"].T @ v3(0, d * smooth(float(t), self.drop, self.drop + 0.1), 0)
            out.append((L, off - v3(0, d, 0)))
        return out

    @staticmethod
    def _lowest(sk, G, P):
        hull = getattr(sk, "hull", None)
        if not hull:
            return 0.0
        return min(float((q @ G[b][1]).min()) + P[b][1] for b, q in hull.items() if b in G)


def lay(a, bones=("weapon",)):
    """A fall (or a Rise from it) in which whatever is still in the hands lies down with them (laid, below)."""
    a.lays = bones
    return a


def laid(a, sk, solved, times):
    """What somebody who lies there holds has its point on the ground, on that hand's side of the body: a sabre does not stand upright in the
    fist of a man who lies on his face."""
    up, near = isinstance(a, Rise), math.radians(80)
    k = float(sk.gpos["head"][1]) / 1.57
    frames = [(dict(L), off) for L, off in solved]
    poses = [_pose(sk, {b: M for b, M in L.items() if np.shape(M) == (3, 3)}, off) for L, off in frames]
    gone = getattr(a, "drop", None)
    for b in a.lays:
        if b not in sk.parent:
            continue
        hand = sk.parent[b]
        length = max(0.35 * k, getattr(sk, "reach", {}).get(b, (0.0, 0.9 * k))[1])
        P = poses[0 if up else -1][1]
        trunk = P["head"] - P["hips"]
        away = P[b] - P["chest"] + 0.5 * (P["upperarm" + hand[-2:]] - P["upperarm" + ("_L" if hand.endswith("_R") else "_R")])
        aside = math.atan2(-trunk[2], trunk[0]) + (0.0 if -trunk[2] * away[0] + trunk[0] * away[2] >= 0.0 else math.pi)      # straight out from the body
        yaw = [math.atan2(G[b][0, 2] - 0.15 * G[hand][0, 1], G[b][2, 2] - 0.15 * G[hand][2, 1]) - aside for G, _ in poses]
        yaw = np.unwrap(yaw) if up else np.unwrap(yaw[::-1])[::-1]
        yaw = yaw - 2.0 * math.pi * round(float(yaw[0 if up else -1]) / (2.0 * math.pi))
        for (L, _), (G, P), t, y0 in zip(frames, poses, times, yaw):
            if b == "weapon" and gone is not None and t >= gone:            # (from then on it is on its own way)
                continue
            p, z, trunk = P[b], G[b][:, 2], P["head"] - P["hips"]
            low = max(-0.98, min(0.6, (0.015 * k - p[1]) / length))         # it slopes so much with its point on the ground
            w = smooth(0.46 * k - p[1], 0.0, 0.22 * k) * smooth(0.52 * k - P["hips"][1], 0.0, 0.2 * k)
            y = max(z[1], low) * (1.0 - w) + low * w
            w = smooth(0.80 * k - P["hips"][1], 0.0, 0.24 * k) * smooth(math.hypot(trunk[0], trunk[2]) / float(np.linalg.norm(trunk)), 0.25, 0.6)
            if up:                                                          # (while he rises he brings it round himself)
                w *= 1.0 - smooth(float(t), 0.16 * a.length, 0.42 * a.length)
            turn = (min(near, max(-near, y0)) - y0) * w
            if abs(y - z[1]) < 1e-3 and abs(turn) < 1e-3:
                continue
            q, r = y0 + aside + turn, math.sqrt(1.0 - y * y)
            L[b] = G[hand].T @ align(z, v3(math.sin(q) * r, y, math.cos(q) * r)) @ G[b]
    return frames


def pose_of(L, off, k=1.0):
    """A solved figure as joint angles again: {bone: (x, y, z)} and the root."""
    out = {b: (lambda q: (q[1], q[0], q[2]))(ypr(M)) for b, M in L.items() if np.shape(M) == (3, 3)}
    out["root"] = tuple(float(x) / k for x in off)
    return out


class Rise(Anim):
    """Getting up: from where a fall ended through a few poses (joint angles) into the stance. The trunk turns from one to the next by the
    shortest way. The feet are drawn up over the ground first; then the one that stands in front stays there, and the other is swept back (or
    forward) under the body to its place while a hand and the front foot carry it."""

    def __init__(self, name, clip, stance, rows, length, mirror=False):
        super().__init__(name, length, stance)
        self.clip, self.rows, self.mirror = clip, rows, mirror
        self.springs = False
        self.footwork = False

    def scaled(self, times):
        return {}

    def solve(self, sk, times):
        import footwork
        k = float(sk.gpos["head"][1]) / 1.57
        end = Fall("x", self.clip, self.base, mirror=self.mirror, blend=0.0)
        L0, off0 = end.solve(sk, [end.length])[0]
        L0 = {b: M for b, M in L0.items() if np.shape(M) == (3, 3)}

        def posed(p):
            q = {**self.base, **p}
            tr = {b: Track([(0.0, tuple(float(x) for x in v), "smooth")]) for b, v in q.items()}
            tr["root"] = Track([(0.0, tuple(float(x) * k for x in q.get("root", (0, 0, 0))), "smooth")])
            L, off = glb.evaluate_pose(sk, tr, (), 0.0)
            return L, np.asarray(off, float)
        # which foot stands in front, and where both stand in the end: just as they do when he stands there (footwork.py)
        S = posed({})
        L, off = footwork.apply(sk, [(dict(S[0]), S[1].copy()) for _ in range(5)], Anim("stand", 0.4, self.base))[0]
        S = {**S[0], **{b: L[b] for b in LEGS if b in L}}, np.asarray(off, float)
        G, P = footwork.legs_only(sk, *S)
        ball = {s: P[f"foot_{s}"] + G[f"foot_{s}"] @ v3(0, -float(sk.gpos[f"foot_{s}"][1]), footwork.BALL * k) for s in "LR"}
        front = "L" if ball["L"][2] >= ball["R"][2] else "R"
        rows = []
        for t, p in self.rows:                                  # (the poses are written with the left foot in front)
            if front == "R":
                p = {**p, **{b: tuple(x * c for x, c in zip(p[b[:-1] + ("R" if b[-1] == "L" else "L")], (1, -1, -1))) for b in LEGS if b in p}}
            rows.append((t, *posed(p)))
        keys = [(0.0, L0, np.asarray(off0, float))] + rows + [(self.length, *S)]
        out = []
        for t in times:
            t = float(t)
            i = max(0, min(len(keys) - 2, sum(1 for q in keys if q[0] <= t) - 1))
            (t0, A, a), (t1, B, b) = keys[i], keys[i + 1]
            u = (t - t0) / (t1 - t0)
            e = smooth(u) * 0.65 + u * 0.35 if 0 < i < len(keys) - 2 else (u * u * (1.5 - 0.5 * u) if i == 0 else 1 - (1 - u) ** 2 * (1 + 0.5 * u) if u < 1 else 1.0)
            L = {c: quat_to_mat(slerp(mat_to_quat(A.get(c, np.eye(3))), mat_to_quat(B[c]), e)) for c in B}
            out.append((L, a * (1 - e) + b * e))
        # what lies on the ground lies on it, not in it
        fixed = []
        for (L, off), t in zip(out, times):
            G, P = _pose(sk, L, off)
            low = Fall._lowest(sk, {b: M for b, M in G.items() if t < 1e-3 or not b.startswith(("shin", "foot"))}, P)
            w = 1.0 - smooth(float(t), 0.55 * self.length, 0.75 * self.length)
            fixed.append(low * (w if low > 0 else 1.0) if G["hips"][1, 1] < 0.8 and t < 1e-3 else min(low, 0.0))
        ker = np.exp(-0.5 * (np.arange(-3, 4) / 1.4) ** 2)
        fixed = np.convolve(np.pad(fixed, 3, mode="edge"), ker / ker.sum(), "valid")
        out = [(L, off - v3(0, d, 0)) for (L, off), d in zip(out, fixed)]
        # the feet
        t1 = rows[0][0]
        ways = {}
        for s in "LR":
            q = []
            for L, off in ((L0, np.asarray(off0, float)), rows[0][1:]):
                G, P = footwork.legs_only(sk, L, off)
                H, K, A = P[f"thigh_{s}"], P[f"shin_{s}"], P[f"foot_{s}"]
                n = normalize(A - H)
                v = (K - H) - n * float((K - H) @ n)
                q.append((A, mat_to_quat(G[f"foot_{s}"]), normalize(v) if np.linalg.norm(v) > 0.01 else normalize(G[f"thigh_{s}"][:, 2])))
            G, P = footwork.legs_only(sk, *S)
            H, K, A = P[f"thigh_{s}"], P[f"shin_{s}"], P[f"foot_{s}"]
            n = normalize(A - H)
            v = (K - H) - n * float((K - H) @ n)
            a = math.radians(footwork.yaw_of(G[f"foot_{s}"]))
            q.append((A, mat_to_quat(G[f"foot_{s}"]), normalize(v) if np.linalg.norm(v) > 0.02 else normalize(v3(math.sin(a), 0.12, math.cos(a)))))
            off_, down = (0.62, 0.88) if s == front else (0.40, 0.72)
            ways[s] = q, max(t1, off_ * self.length), down * self.length
        done = []
        for (L, off), t in zip(out, times):
            t = float(t)
            for s in "LR":
                (lie, sit, stand), ta, tb = ways[s]
                if t <= t1:
                    (A, a, x), (B, b, y), u, up = lie, sit, t / t1, (0.09, 0.22)
                else:
                    (A, a, x), (B, b, y), u, up = sit, stand, min(1.0, max(0.0, (t - ta) / (tb - ta))), (0.13, 0.30)
                e = smooth(u)
                far = math.hypot(B[0] - A[0], B[2] - A[2])
                C = A * (1 - e) + B * e + v3(0, min(up[0] * k, up[1] * far) * math.sin(math.pi * u), 0)
                Rf = quat_to_mat(slerp(a, b, e))
                sole = min(float((Rf @ (v3(0, 0, z) * k - v3(0, float(sk.gpos[f"foot_{s}"][1]), 0)))[1]) for z in (footwork.HEEL, footwork.TOE))
                C[1] = max(C[1], 0.004 - sole)
                G, P = footwork.legs_only(sk, L, off)
                footwork.bend(sk, L, G, P, s, C, Rf, normalize(x * (1 - e) + y * e + v3(0, 1e-3, 0)), 1.0)
            done.append((L, off))
        return done


def chain(A, names, cancels):
    """The blows of a combo go on from each other: each begins where the last one is when the game lets the next one start."""
    by = {a.name: a for a in A}
    for one, two in zip(names, names[1:]):
        if one in by and two in by and one in cancels and isinstance(by[one], Move) and isinstance(by[two], Move):
            by[two].after = (by[one], cancels[one] + 0.02)
    return A
