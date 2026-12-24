"""Halina Mur's moves with riot shield and baton (keyed as described in moves.py), and what the comrades of her Shield Wall have learned
of them.

l / aimL are the shield: where its grip is and how it is turned (0, 0, 0: upright, its face ahead; + pitch: the upper edge leans towards
the enemy, - pitch: the lower one comes up under him). r / aim are the baton."""
import math

import numpy as np

import basics
import footwork
from gen_characters import LEGS_NEUTRAL, merge
from gen_halina import HALINA_STANCE, SHIELD_HH, SHIELD_OFF, sh
from glb import Anim, _rot, mat_to_quat, normalize, quat_to_mat, slerp, v3
from moves import Fall, Gait, Move, Rise, Style, _Arm, _pose, lay, smooth, turn_of
from sprint import Sprint

S = HALINA_STANCE
HALINA = Style(S, follow=(0.55, 0.36), weight=0.95, second="shield_L", lead=(0.045, 0.022))

TUCK = {"thigh_L": (-92, 0, 10), "shin_L": (106, 0, 0), "foot_L": (20, 0, 0), "thigh_R": (-52, 0, -8), "shin_R": (104, 0, 0), "foot_R": (30, 0, 0)}
APART = {"thigh_L": (-62, 0, 34), "shin_L": (74, 0, 0), "foot_L": (-10, 0, 0), "thigh_R": (-62, 0, -34), "shin_R": (74, 0, 0), "foot_R": (-10, 0, 0)}
DIVE = {"thigh_L": (-30, 0, 12), "shin_L": (74, 0, 0), "foot_L": (40, 0, 0), "thigh_R": (8, 0, -12), "shin_R": (52, 0, 0), "foot_R": (40, 0, 0)}
KNEEL = {"thigh_L": (-64, 0, 20), "shin_L": (104, 0, 0), "foot_L": (34, 0, 0), "thigh_R": (-46, 0, -22), "shin_R": (88, 0, 0), "foot_R": (34, 0, 0)}
DOWN = {"thigh_L": (-74, 0, 10), "shin_L": (88, 0, 0), "foot_L": (-10, 0, 0), "thigh_R": (-14, 0, -12), "shin_R": (84, 0, 0), "foot_R": (-30, 0, 0)}


# ---------------------------------------------------------------------------------------------------------------------------
# The shield is a thing: it lies on the ground, not in it, and nobody's knee goes through it
# ---------------------------------------------------------------------------------------------------------------------------

ROUND, WIDE = 0.62, math.radians(29.0)          # the curve of the plate and half its width (gen_halina.shield_plate)
PLATE = np.array([(ROUND * math.sin(a), v, ROUND * (math.cos(a) - 1.0)) for a in np.linspace(-WIDE, WIDE, 7) for v in np.linspace(-SHIELD_HH, SHIELD_HH, 9)]) + v3(*SHIELD_OFF)
GRID = np.array([(ROUND * math.sin(a), v, ROUND * (math.cos(a) - 1.0)) for a in np.linspace(-WIDE, WIDE, 7) for v in np.linspace(-SHIELD_HH, SHIELD_HH, 13)]) + v3(*SHIELD_OFF)
FACE = PLATE + (PLATE - v3(SHIELD_OFF[0], 0, SHIELD_OFF[2] - ROUND)) * (1, 0, 1) * (0.022 / ROUND)      # with the ribs and the rolled edge
BODY = ("hips", "spine", "chest", "neck", "head", "thigh_L", "shin_L", "foot_L", "thigh_R", "shin_R", "foot_R")


def low(R, k):
    """How far the lowest point of a shield turned by R lies below its grip."""
    return -float((FACE @ R[1]).min()) * k


def poking(q):
    """How far a part of the body (points seen from the shield, figure of 1.85 m) comes out of its face."""
    x, y, z = (q - v3(*SHIELD_OFF)).T
    z = z + ROUND
    on = (np.abs(np.arctan2(x, z)) < WIDE + 0.02) & (np.abs(y) < SHIELD_HH + 0.01)
    if on.sum() < 2:
        return 0.0
    d = np.hypot(x, z)[on] - ROUND + 0.012
    return float(d.max()) if d.min() < 0.0 < d.max() < 0.26 else 0.0


class Wall(Move):
    """A Move with the shield. Its edge does not go into the ground and her legs do not go through it; where it is planted it stands still
    while she moves behind it."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.planted = []

    def plant(self, t0, t1, aim=(0.0, 0.0, 0.0), before=0.04, after=0.18):
        """From t0 to t1 the shield stands on the ground (or lies there: pitch 90) where the keys have brought it at t0."""
        self.planted.append((t0, t1, aim, before, after))
        return self

    def solve(self, sk, times):
        frames = super().solve(sk, times)
        if "shield_L" not in sk.parent:
            return frames
        k, n = float(sk.gpos["head"][1]) / 1.57, len(frames)
        done = footwork.apply(sk, [(dict(L), off) for L, off in frames], self)          # (the feet decide how high she really stands)
        way = footwork.travel_fn(self)
        hull = getattr(sk, "hull", None) or {}
        now = lambda c, t: np.array(Anim.sample(self._tr[c], t), float) + sum((np.asarray(f(t), float) for q, f in self.extra if q == c), np.zeros(3))
        T = np.asarray(times, float)
        poses = [_pose(sk, L, off) for L, off in done]
        spot = {q[0]: np.array(poses[int(np.abs(T - q[0]).argmin())][1]["shield_L"]) for q in self.planted}
        grips, turns, mids, aims, lift, out, held = [], [], [], [], np.zeros(n), np.zeros(n), np.zeros(n)
        bone = sk.grip + float(sk.local("shield_L")[1])                    # from the bone the shield hangs on to the middle of the palm
        for i, (G, P) in enumerate(poses):
            t = float(times[i])
            g, aim, tn = np.array(P["shield_L"]), now("aimL", t), float(now("turn", t)[0]) if "turn" in self._tr else 0.0
            for t0, t1, want, before, after in self.planted:
                w = (smooth(t, t0 - before, t0) if before > 0 else 1.0) * ((1.0 - smooth(t, t1, t1 + after)) if after > 0 else 1.0)
                if w > 0.0:
                    d = np.array(want, float) - aim - (tn, 0, 0)
                    d[0] -= 360.0 * round(d[0] / 360.0)
                    aim = aim + d * w
                    R = turn_of(aim[0] + tn, aim[1], aim[2])
                    a, b = way(t0), way(t)
                    g = g * (1 - w) + np.array([spot[t0][0] + a[0] - b[0], low(R, k), spot[t0][2] + a[1] - b[1]]) * w
                    held[i] = max(held[i], w)
            R = turn_of(aim[0] + tn, aim[1], aim[2])
            if R[1, 2] > -0.5 and held[i] < 0.5:                      # (not while it is slapped on the ground)
                out[i] = max((poking(((P[b] + hull[b] @ G[b].T) - g) @ R / k) for b in BODY if b in hull), default=0.0)
            lift[i] = max(0.0, low(R, k) - g[1] - out[i] * k * R[1, 2])
            grips.append(g - G["hand_L"][:, 1] * bone), turns.append((tn, R)), aims.append(aim), mids.append(0.5 * (P["upperarm_L"] + P["upperarm_R"]))
        lift, out = footwork._even(lift, self.loop), footwork._even(out, self.loop)
        dl, da = np.zeros((n, 3)), np.zeros((n, 3))
        for i in range(n):
            t = float(times[i])
            tn, R = turns[i]
            g = grips[i] + R[:, 2] * out[i] * k * (1.0 - held[i]) + v3(0, lift[i], 0)
            if max(lift[i], out[i], held[i]) < 1e-3:
                continue
            q = (g - mids[i]) / k
            old = now("l", t)
            a = math.degrees(math.atan2(q[0], q[2])) - tn
            a -= 360.0 * round((a - old[0]) / 360.0)
            dl[i] = np.array([a, math.hypot(q[0], q[2]), q[1]]) - old
            da[i] = aims[i] - now("aimL", t)
        if np.abs(dl).max() < 0.004 and np.abs(da).max() < 0.5:
            return frames
        keep = self.extra
        curve = lambda D: (lambda t: [np.interp(t, T, D[:, c]) for c in range(3)])
        self.extra = keep + [("l", curve(dl)), ("aimL", curve(da))]
        frames = super().solve(sk, times)
        self.extra = keep
        return frames


class Ram(Sprint, Wall):
    """A Move with the shield whose steps are set by hand (sprint.py): she runs, or steps round while she turns."""


def swing(sk, frames, T, firm, start=None, ground=True):
    """The shield on the arm of somebody who falls: a plate of 6.5 kg that hangs on her fist, swings, strikes the ground and her own body and
    comes to lie on them. firm: fn(t) -> how much the fist turns it (0: not at all .. 1); start: how it is turned at first. Returns
    [(how it is turned, where its grip is)]."""
    k = float(sk.gpos["head"][1]) / 1.57
    n = len(frames)
    pose = [_pose(sk, L, off) for L, off in frames]
    palm = np.array([P["shield_L"] for G, P in pose])
    fist = [mat_to_quat(G["shield_L"]) for G, P in pose]
    limbs = (("hips", "chest", 0.14), ("chest", "neck", 0.14), ("neck", "head", 0.09), ("thigh_L", "shin_L", 0.10), ("shin_L", "foot_L", 0.085),
             ("thigh_R", "shin_R", 0.10), ("shin_R", "foot_R", 0.085))
    ends = (("head", (0, 0, 0), (0, 0.14, 0.01), 0.11), ("foot_L", (0, -0.05, -0.06), (0, -0.06, 0.15), 0.075), ("foot_R", (0, -0.05, -0.06), (0, -0.06, 0.15), 0.075))
    A = np.array([[P[a] for a, _, _ in limbs] + [P[b] + G[b] @ v3(*q) * k for b, q, _, _ in ends] for G, P in pose])
    B = np.array([[P[b] for _, b, _ in limbs] + [P[b] + G[b] @ v3(*q) * k for b, _, q, _ in ends] for G, P in pose])
    rad = np.array([r for _, _, r in limbs] + [r for _, _, _, r in ends]) * k + 0.012
    mid = v3(*SHIELD_OFF) * k
    pts = GRID * k - mid
    kg, inert = 6.5, 0.62 * k * k
    speed = np.gradient(palm, T, axis=0)
    R, w = quat_to_mat(fist[0]) if start is None else np.array(start, float), np.zeros(3)
    c, v = palm[0] + R @ mid, speed[0].copy()
    cross = lambda a, b: np.stack([a[..., 1] * b[..., 2] - a[..., 2] * b[..., 1], a[..., 2] * b[..., 0] - a[..., 0] * b[..., 2], a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]], -1)
    out = [(R.copy(), palm[0])]
    for i in range(1, n):
        m = max(1, int(math.ceil((T[i] - T[i - 1]) * 700.0)))
        dt = (T[i] - T[i - 1]) / m
        q0, q1 = fist[i - 1], fist[i] if float(fist[i] @ fist[i - 1]) >= 0 else -fist[i]
        for q in range(m):
            u = (q + 1) / m
            t = T[i - 1] + (T[i] - T[i - 1]) * u
            r = pts @ R.T
            p, vp = c + r, v + cross(w, r)
            F = np.zeros_like(p)
            if ground:
                d = np.maximum(0.004 - p[:, 1], 0.0)
                f = np.where(d > 0, np.maximum(9000.0 * d - 60.0 * vp[:, 1], 0.0), 0.0)
                flat = np.hypot(vp[:, 0], vp[:, 2]) + 1e-6
                rub = 0.5 * f * np.tanh(flat / 0.1) / flat
                F[:, 1] += f
                F[:, 0] -= rub * vp[:, 0]
                F[:, 2] -= rub * vp[:, 2]
            a, b = A[i - 1] * (1 - u) + A[i] * u, B[i - 1] * (1 - u) + B[i] * u
            s = b - a
            x = np.clip(((p[:, None] - a) * s).sum(2) / (s * s).sum(1), 0.0, 1.0)
            away = p[:, None] - (a + x[..., None] * s)
            far = np.sqrt((away * away).sum(2)) + 1e-9
            hit = far < rad
            if hit.any():
                nn = away / far[..., None]
                f = np.where(hit, np.maximum(9000.0 * (rad - far) - 60.0 * (nn * vp[:, None]).sum(2), 0.0), 0.0)
                F += (f[..., None] * nn).sum(1)
            g, vg = palm[i - 1] * (1 - u) + palm[i] * u, speed[i - 1] * (1 - u) + speed[i] * u
            rg = -(R @ mid)
            Fg = 5200.0 * (g - c - rg) + 190.0 * (vg - v - cross(w, rg))
            Fg *= min(1.0, 2600.0 / max(math.sqrt(float(Fg @ Fg)), 1e-6))                       # (no arm holds more than that)
            torque = cross(r, F).sum(0) + cross(rg, Fg)
            hold = float(firm(t))
            e = quat_to_mat(slerp(q0, q1, u)) @ R.T
            ax = v3(e[2, 1] - e[1, 2], e[0, 2] - e[2, 0], e[1, 0] - e[0, 1])
            ln = math.sqrt(float(ax @ ax))
            if ln > 1e-6:
                torque = torque + ax / ln * min(math.acos(max(-1.0, min(1.0, (float(np.trace(e)) - 1.0) / 2.0))), 1.2) * 150.0 * hold
            w = (w + torque / inert * dt) / (1.0 + dt * (2.5 + 15.0 * math.sqrt(hold) + 6.0 * smooth(t, 0.6, 1.4)))
            v = (v + (F.sum(0) + Fg + v3(0, -11.0 * kg, 0)) / kg * dt) / (1.0 + dt)
            sp = math.sqrt(float(w @ w))
            if sp > 25.0:
                w, sp = w * (25.0 / sp), 25.0
            c = c + v * dt
            if sp > 1e-7:
                R = _rot(w, sp * dt) @ R
        U, _, V = np.linalg.svd(R)
        R = U @ V
        out.append((R.copy(), c - R @ mid))
    return out


def carry(sk, frames, times, T, path, own=None, ground=True):
    """New frames in which the left hand holds the shield where swing() has brought it; own: fn(t) -> how far she carries it as she was told."""
    arm, k = _Arm(sk), float(sk.gpos["head"][1]) / 1.57
    new = []
    for (L, off), t in zip(frames, times):
        x = min(max(float(np.interp(float(t), T, np.arange(len(T)))), 0.0), len(T) - 1.0)
        i = min(int(x), len(T) - 2)
        (R0, g0), (R1, g1) = path[i], path[i + 1]
        R, g = quat_to_mat(slerp(mat_to_quat(R0), mat_to_quat(R1), x - i)), g0 + (g1 - g0) * (x - i)
        L = dict(L)
        G, P = _pose(sk, L, off)
        if own:
            u = own(float(t))
            R, g = quat_to_mat(slerp(mat_to_quat(R), mat_to_quat(G["shield_L"]), u)), g * (1 - u) + P["shield_L"] * u
        if ground:
            g = g + v3(0, max(0.0, low(R, k) - g[1]), 0)
        el = P["forearm_L"] - 0.5 * (P["upperarm_L"] + P["hand_L"])
        pole = G["chest"].T @ (normalize(el) if np.linalg.norm(el) > 0.02 else G["chest"][:, 0] - G["chest"][:, 1])
        to = g
        for _ in range(2):                                              # (the bone it hangs on is not quite the middle of the palm)
            arm(L, G, P, "L", to, ("shaft", R[:, 1], False), pole)
            G, P = _pose(sk, L, off)
            to = to + g - P["shield_L"]
        L["shield_L"] = G["hand_L"].T @ R
        new.append((L, off))
    return new


def sixty(length):
    return np.linspace(0.0, length, max(3, int(round(length * 60)) + 1))


class Toppled(Fall):
    """A fall with the shield still on her arm."""

    def path(self, sk):
        whole = Fall("x", self.clip, self.base, pose=self.pose, blend=self.blend, drop=self.drop, mirror=self.mirror)
        T, air = sixty(whole.length), self.clip.startswith("air")
        return T, swing(sk, whole.solve(sk, T), T, lambda t: 0.25 if air else 0.45 * (1.0 - smooth(t, 0.05, 0.45)) + 0.02, ground=not air)

    def solve(self, sk, times):
        frames = super().solve(sk, times)
        if "shield_L" not in sk.parent:
            return frames
        return carry(sk, frames, [float(t) * self.rate + self.at for t in times], *self.path(sk), ground=not self.clip.startswith("air"))


class Risen(Rise):
    """Getting up again: she pulls the shield towards her as she rises."""

    def solve(self, sk, times):
        frames = super().solve(sk, times)
        if "shield_L" not in sk.parent:
            return frames
        L = self.length
        T = sixty(L)
        lies = Toppled("x", self.clip, self.base, mirror=self.mirror, blend=0.0 if self.clip.startswith("land") else 0.10).path(sk)[1][-1][0]
        path = swing(sk, super().solve(sk, T), T, lambda t: 0.02 + 1.2 * smooth(t, 0.10 * L, 0.6 * L), start=lies)
        return carry(sk, frames, times, T, path, own=lambda t: smooth(t, 0.35 * L, 0.85 * L))


# ---------------------------------------------------------------------------------------------------------------------------
# Her moves
# ---------------------------------------------------------------------------------------------------------------------------

def way(pace, until):
    """How far the game's code has carried her by t (halina_kit.gd, control()): pace(t) is the speed in metres a second."""
    T = np.linspace(0.0, until, 401)
    v = np.array([pace(float(t)) for t in T])
    z = np.concatenate([[0.0], np.cumsum(0.5 * (v[1:] + v[:-1]) * np.diff(T))])
    return lambda t: (0.0, float(np.interp(t, T, z)))


# the baton beaten on the face of the shield: opened wide, and there
OPEN = dict(hip=(-8, -2, 0), che=(-16, -6, -2), l=(20, 0.42, -0.16), aimL=(-6, 0), r=(-74, 0.56, 0.16), aim=(-24, -56), look=(0, 0))
BEAT = dict(hip=(2, 5, 0), che=(12, 10, 0), l=(16, 0.44, -0.16), aimL=(-18, 0), r=(-42, 0.48, -0.04), aim=(74, -6), look=(0, 0))

# where her feet stand on guard, seen from the pelvis (for clips whose steps are set by hand)
HOME = {"L": (0.257, 0.366, -1), "R": (-0.090, -0.351, -45)}


def strides(rows, *rest):
    """Steps set by hand (sprint.py): (foot, off, down, x, z[, yaw[, lift]]), x and z seen from the pelvis as it comes down; rest: (foot, off,
    down) back to where it stands on guard."""
    return list(rows) + [(s, t0, t1) + HOME[s] + (0.05, 0.0, True) for s, t0, t1 in rest]


def attacks():
    A = []

    # 1  the shield punched straight ahead, all of her behind it
    a = Wall("atk1", 0.56, HALINA, tail=0.42)
    a.k(0.085, "out", pel=(-0.03, -0.15, -0.14), hip=(6, 6, 2), che=(18, 8, 4), l=(40, 0.32, -0.24), aimL=(8, 2), r=(-104, 0.42, -0.34), aim=(-140, 24))
    a.k(0.165, "in", pel=(0.02, -0.24, 0.24), hip=(-26, 10, -2), che=(-40, 20, -3), l=(4, 0.66, -0.12), aimL=(0, -2), r=(-118, 0.44, -0.40), aim=(-168, 24))
    a.k(0.24, "out", pel=(0.02, -0.26, 0.31), hip=(-30, 10, -2), che=(-46, 19, -3), l=(2, 0.71, -0.10), aimL=(0, -7), r=(-122, 0.44, -0.40), aim=(-174, 20))
    a.k(0.56, pel=(0.01, -0.21, 0.21), hip=(-26, 8, -1), che=(-36, 13, -2), l=(5, 0.61, -0.15), aimL=(0, -2), r=(-112, 0.44, -0.38), aim=(-160, 16))
    a.k(0.98, pose=S)
    a.front = [(0.0, "="), (0.03, "L"), (0.62, "=")]
    a.stand = [(0.03, 0.95, 0.30), (0.62, None)]
    a.hit(0.17)
    A.append(a)

    # 2  the shield swings open and the baton comes round its edge, right to left, a step behind it
    a = Wall("atk2", 0.60, HALINA, tail=0.42)
    a.k(0.10, "out", pel=(-0.05, -0.17, -0.02), hip=(-38, 5, -3), che=(-60, 5, -7), r=(-96, 0.50, 0.0), aim=(-150, -14), l=(8, 0.46, -0.20), aimL=(-6, 4))
    a.k(0.205, "in", pel=(0.0, -0.20, 0.14), hip=(10, 8, 1), che=(10, 17, 2), r=(-10, 0.66, -0.06), aim=(-16, 4), l=(84, 0.50, -0.26), aimL=(78, 0))
    a.k(0.27, "lin", pel=(0.04, -0.21, 0.18), hip=(34, 7, 3), che=(52, 16, 8), r=(46, 0.60, -0.12), aim=(84, 10), l=(118, 0.46, -0.30), aimL=(122, 0))
    a.k(0.38, "out", pel=(0.05, -0.18, 0.16), hip=(42, 6, 3), che=(68, 12, 9), r=(74, 0.48, -0.14), aim=(132, 6), l=(130, 0.42, -0.30), aimL=(140, 0))
    a.k(0.60, pel=(0.05, -0.16, 0.13), hip=(40, 5, 3), che=(62, 9, 8), r=(74, 0.46, -0.16), aim=(136, 2), l=(130, 0.42, -0.31), aimL=(138, 0))
    a.k(1.02, pose=S)
    a.front = [(0.0, "="), (0.03, "R"), (0.68, "=")]
    a.hit(0.21)
    A.append(a)

    # 3  the shield thrown shut like a gate, left to right, its edge first
    a = Ram("atk3", 0.62, HALINA, tail=0.42)
    a.k(0.10, "out", pel=(0.05, -0.21, -0.02), hip=(40, 6, 3), che=(66, 8, 8), l=(114, 0.50, -0.08), aimL=(134, 0, -8), r=(20, 0.34, -0.28), aim=(60, 20))
    a.k(0.205, "in", pel=(0.0, -0.21, 0.14), hip=(-4, 8, 0), che=(-4, 16, 0), l=(18, 0.62, -0.08), aimL=(58, 0, 0), r=(-74, 0.42, -0.32), aim=(-110, 24))
    a.k(0.27, "lin", pel=(-0.04, -0.21, 0.18), hip=(-28, 7, -3), che=(-44, 15, -6), l=(-14, 0.58, -0.06), aimL=(4, 0, 4), r=(-112, 0.44, -0.32), aim=(-158, 14))
    a.k(0.38, "out", pel=(-0.05, -0.18, 0.16), hip=(-37, 5, -3), che=(-60, 10, -8), l=(-27, 0.52, -0.05), aimL=(-28, 0, 6), r=(-120, 0.44, -0.28), aim=(-172, 6))
    a.k(0.62, pel=(-0.05, -0.16, 0.13), hip=(-35, 5, -3), che=(-56, 8, -7), l=(-25, 0.51, -0.08), aimL=(-26, 0, 3), r=(-120, 0.44, -0.30), aim=(-174, 6))
    a.k(1.04, pose=S)
    a.steps = strides([("L", 0.03, 0.19, 0.14, 0.42, -8, 0.09), ("R", 0.11, 0.24, -0.11, -0.42, -50, 0.05)], ("L", 0.70, 0.83), ("R", 0.84, 0.97))
    a.hit(0.21)
    A.append(a)

    # 4  overhead with the baton over the lowered shield, her whole weight behind it
    a = Wall("atk4", 0.72, HALINA, tail=0.42)
    a.k(0.16, "out", pel=(-0.02, 0.0, -0.10), hip=(-26, -6, -2), che=(-42, -14, -6), r=(-46, 0.18, 0.44), aim=(-30, -150), l=(18, 0.46, -0.24), aimL=(4, -6), look=(0, 6))
    a.k(0.275, "in", pel=(0.0, -0.27, 0.26), hip=(10, 14, 0), che=(18, 34, 2), r=(-2, 0.62, -0.16), aim=(0, 22), l=(90, 0.46, -0.30), aimL=(86, 6), look=(0, 3))
    a.k(0.35, "out", pel=(0.0, -0.32, 0.28), hip=(14, 16, 1), che=(27, 39, 4), r=(6, 0.56, -0.38), aim=(4, 50), l=(106, 0.44, -0.30), aimL=(106, 6), look=(0, 3))
    a.k(0.72, pel=(0.0, -0.25, 0.21), hip=(12, 12, 1), che=(21, 27, 3), r=(4, 0.54, -0.38), aim=(4, 40), l=(100, 0.44, -0.32), aimL=(98, 4), look=(0, 3))
    a.k(1.14, pose=S)
    a.front = [(0.0, "="), (0.16, "R"), (0.80, "=")]
    a.stand = [(0.2, 0.85, 0.34), (0.80, None)]
    a.hit(0.28)
    A.append(a)

    # 5  three strides behind the shield, both arms in it, and at the end of them the whole lot shovelled up and away
    a = Ram("atk5", 0.86, HALINA, tail=0.44)
    a.k(0.09, "smooth", pel=(0.0, -0.17, 0.02), hip=(-10, 14, 0), che=(-12, 28, -2), l=(14, 0.36, -0.14), aimL=(4, 8), r=(-52, 0.32, -0.18), aim=(-12, -78))
    a.k(0.235, "in", pel=(0.0, -0.15, 0.17), hip=(-14, 18, -1), che=(-16, 34, -2), l=(7, 0.50, -0.08), aimL=(0, 9), r=(-26, 0.42, -0.04), aim=(-4, -86))
    a.k(0.385, "smooth", pel=(0.0, -0.32, 0.12), hip=(-14, 20, 0), che=(-16, 38, -2), l=(8, 0.46, -0.42), aimL=(0, -12), r=(-54, 0.40, -0.30), aim=(-40, -40), look=(0, -2))
    a.k(0.495, "in", pel=(0.0, -0.14, 0.30), hip=(-24, 4, 0), che=(-34, 6, -3), l=(0, 0.66, 0.06), aimL=(0, -32), r=(-108, 0.46, -0.36), aim=(-158, 20), look=(0, -3))
    a.k(0.58, "out", pel=(0.0, -0.09, 0.33), hip=(-27, 0, 0), che=(-41, -2, -4), l=(0, 0.62, 0.24), aimL=(0, -46), r=(-116, 0.46, -0.32), aim=(-172, 10), look=(0, -6))
    a.k(0.86, pel=(0.0, -0.12, 0.22), hip=(-22, 2, 0), che=(-32, 2, -3), l=(6, 0.55, 0.0), aimL=(2, -24), r=(-104, 0.46, -0.30), aim=(-140, -8), look=(0, -2))
    a.k(1.30, pose=S)
    a.steps = strides([("L", 0.0, 0.12, 0.11, 0.36, 0, 0.16), ("R", 0.07, 0.25, -0.10, 0.36, -8, 0.20), ("L", 0.20, 0.37, 0.12, 0.62, 0, 0.17), ("R", 0.36, 0.50, -0.14, -0.50, -32, 0.05)],
                      ("R", 0.90, 1.04), ("L", 1.04, 1.18))
    a.sprint(-0.05, 0.42, 0.32)
    a.extra.append(("l", basics.jolt((0.0, -0.09, 0.02), 0.235, 0.265, 0.36)))
    a.hit(0.24, 0.50)
    A.append(a)

    # 6  the baton there and back, and the rim of the shield up under the chin
    a = Wall("atk6", 0.98, HALINA, tail=0.42)
    a.k(0.07, "out", pel=(-0.04, -0.16, 0.0), hip=(-32, 5, -2), che=(-54, 6, -6), r=(-94, 0.46, 0.02), aim=(-144, -16), l=(10, 0.46, -0.20), aimL=(-2, 2))
    a.k(0.145, "in", pel=(0.0, -0.18, 0.10), hip=(8, 7, 1), che=(12, 16, 2), r=(-4, 0.64, -0.06), aim=(0, 4), l=(88, 0.48, -0.26), aimL=(84, 0))
    a.k(0.205, "out", pel=(0.03, -0.17, 0.13), hip=(30, 6, 3), che=(52, 12, 7), r=(58, 0.52, -0.06), aim=(110, 0), l=(118, 0.44, -0.30), aimL=(120, 0))
    a.k(0.26, "smooth", pel=(0.03, -0.17, 0.13), hip=(32, 5, 3), che=(56, 9, 7), r=(68, 0.42, 0.04), aim=(138, -18), l=(120, 0.42, -0.30), aimL=(122, 0))
    a.k(0.335, "in", pel=(0.0, -0.17, 0.17), hip=(0, 7, 0), che=(2, 15, 0), r=(8, 0.64, -0.04), aim=(6, 0), l=(70, 0.46, -0.28), aimL=(66, 0))
    a.k(0.395, "lin", pel=(-0.02, -0.20, 0.17), hip=(-22, 8, -2), che=(-38, 14, -5), r=(-54, 0.62, 0.02), aim=(-86, -8), l=(34, 0.44, -0.34), aimL=(28, -4))
    a.k(0.485, "out", pel=(0.0, -0.40, 0.08), hip=(-8, 22, 0), che=(-10, 42, -2), r=(-92, 0.46, -0.22), aim=(-138, 0), l=(12, 0.42, -0.50), aimL=(0, 2), look=(0, -6))
    a.k(0.595, "in", pel=(0.0, 0.0, 0.22), hip=(-20, -4, 0), che=(-28, -10, -3), r=(-108, 0.46, -0.30), aim=(-168, 8), l=(4, 0.52, 0.32), aimL=(0, -12), look=(0, -12))
    a.k(0.68, "out", pel=(0.0, 0.01, 0.24), hip=(-22, -8, 0), che=(-32, -18, -4), r=(-112, 0.46, -0.26), aim=(-174, 2), l=(3, 0.42, 0.48), aimL=(0, -18), look=(0, -20))
    a.k(0.98, pel=(0.0, -0.06, 0.15), hip=(-18, -2, 0), che=(-26, -4, -3), r=(-98, 0.44, -0.22), aim=(-130, -34), l=(12, 0.46, 0.06), aimL=(4, -8), look=(0, -8))
    a.k(1.40, pose=S)
    a.front = [(0.0, "="), (0.02, "R"), (0.42, "L"), (1.02, "=")]
    a.stand = [(0.02, 0.52, 0.30), (0.46, 0.66, 0.34), (1.02, None)]
    a.hit(0.15, 0.34, 0.60)
    A.append(a)

    # 7  Gate Breaker: the shield goes up in both hands as high as she can reach and comes down on its edge
    a = Ram("atk7", 1.25, HALINA, tail=0.45)
    a.k(0.15, "out", pel=(0.0, -0.32, -0.04), hip=(-8, 16, 0), che=(-10, 36, 0), l=(20, 0.42, -0.46), aimL=(8, 10), r=(-62, 0.36, -0.36), aim=(-30, -30), look=(0, -4))
    a.k(0.40, "out", pel=(0.0, 0.01, 0.04), hip=(-8, -10, 0), che=(-12, -22, 0), l=(10, 0.24, 0.50), aimL=(0, -16), r=(-56, 0.24, 0.42), aim=(-8, -98), look=(0, 12))
    a.k(0.50, "smooth", pel=(0.0, 0.0, 0.08), hip=(-8, -13, 0), che=(-10, -30, 0), l=(10, 0.14, 0.55), aimL=(0, -28), r=(-74, 0.21, 0.44), aim=(-8, -112), look=(0, 16))
    a.k(0.615, "in", pel=(0.0, -0.42, 0.34), hip=(-6, 20, 0), che=(-8, 44, 0), l=(8, 0.50, -0.30), aimL=(0, 4), r=(-34, 0.42, -0.18), aim=(-6, -82), look=(0, 0))
    a.k(0.70, "out", pel=(0.0, -0.48, 0.33), hip=(-6, 22, 0), che=(-8, 48, 0), l=(8, 0.48, -0.26), aimL=(0, 4), r=(-34, 0.42, -0.16), aim=(-6, -82), look=(0, -2))
    a.k(0.95, pel=(0.0, -0.44, 0.31), hip=(-6, 20, 0), che=(-8, 42, 0), l=(8, 0.48, -0.28), aimL=(0, 4), r=(-36, 0.42, -0.18), aim=(-6, -82), look=(0, -2))
    a.k(1.25, pel=(0.0, -0.22, 0.12), hip=(-12, 9, 0), che=(-16, 18, 0), l=(18, 0.45, -0.28), aimL=(6, 2), r=(-64, 0.40, -0.14), aim=(-16, -92), look=(0, 0))
    a.k(1.70, pose=S)
    a.plant(0.62, 0.98, (0, 4, 0))
    a.steps = strides([("L", 0.11, 0.265, 0.20, 0.32, 0, 0.09), ("R", 0.17, 0.41, -0.13, 0.10, -24, 0.12), ("L", 0.40, 0.59, 0.20, 0.48, 0, 0.20)], ("L", 1.18, 1.32), ("R", 1.33, 1.47))
    a.hit(0.62)
    A.append(a)

    # C1  Heave: down behind the shield until its rim is under them, then everything up
    a = Ram("charge1", 0.88, HALINA, tail=0.45)
    a.k(0.155, "out", pel=(0.0, -0.36, -0.02), hip=(-4, 20, 0), che=(-4, 44, 0), l=(18, 0.46, -0.56), aimL=(2, -18), r=(-94, 0.44, -0.34), aim=(-146, 12), look=(0, -8))
    a.k(0.275, "in", pel=(0.0, -0.02, 0.20), hip=(-22, -6, 0), che=(-30, -12, -3), l=(2, 0.60, 0.30), aimL=(0, -54), r=(-110, 0.48, -0.30), aim=(-170, 6), look=(0, -10))
    a.k(0.36, "out", pel=(0.0, 0.07, 0.22), hip=(-24, -10, 0), che=(-34, -24, -4), l=(0, 0.46, 0.49), aimL=(0, -76), r=(-114, 0.48, -0.24), aim=(-176, 0), look=(0, -20))
    a.k(0.56, pel=(0.0, -0.01, 0.17), hip=(-22, -6, 0), che=(-32, -14, -4), l=(2, 0.48, 0.40), aimL=(0, -62), r=(-112, 0.48, -0.26), aim=(-170, -4), look=(0, -14))
    a.k(0.88, pel=(0.0, -0.10, 0.08), hip=(-18, 0, 0), che=(-26, 2, -2), l=(18, 0.47, -0.10), aimL=(6, -14), r=(-92, 0.44, -0.18), aim=(-100, -64), look=(0, -4))
    a.k(1.33, pose=S)
    a.steps = strides([("R", 0.03, 0.165, -0.13, 0.08, -34, 0.07), ("L", 0.15, 0.28, 0.19, 0.34, -4, 0.11), ("R", 0.24, 0.36, -0.15, -0.36, -48, 0.05)], ("L", 0.93, 1.06), ("R", 1.07, 1.20))
    a.hit(0.28)
    A.append(a)

    # C2  Battering Ram: a run low behind the shield, both arms in it; every stride drives it into them, and the last one throws the lot off
    a = Ram("charge2", 1.60, HALINA, tail=0.45)
    a.travel = way(lambda t: 10.6 * smooth(t, 0.24, 0.40) * (1.0 - smooth(t, 1.00, 1.12)), 1.12)
    a.k(0.18, "out", pel=(0.0, -0.30, -0.10), hip=(-12, 16, 0), che=(-12, 34, 0), l=(14, 0.34, -0.14), aimL=(4, 8), r=(-42, 0.32, -0.12), aim=(-10, -88), look=(0, 0))
    ram = dict(hip=(-12, 22, 0), che=(-10, 40, 0), l=(7, 0.46, -0.08), aimL=(0, 12), r=(-26, 0.42, -0.02), aim=(-4, -88), look=(0, 2))
    a.k(0.34, "in", pel=(0.0, -0.19, 0.12), **ram)
    a.k(1.04, "lin", pel=(0.0, -0.19, 0.14), **ram)
    a.k(1.17, "out", pel=(0.0, -0.38, 0.04), hip=(-10, 18, 0), che=(-10, 40, 0), l=(10, 0.44, -0.42), aimL=(0, -10), r=(-46, 0.40, -0.26), aim=(-24, -56), look=(0, -4))
    a.k(1.275, "in", pel=(0.0, -0.14, 0.36), hip=(-24, 4, 0), che=(-34, 6, -3), l=(0, 0.68, 0.06), aimL=(0, -32), r=(-110, 0.48, -0.34), aim=(-164, 18), look=(0, -4))
    a.k(1.37, "out", pel=(0.0, -0.10, 0.40), hip=(-29, -1, 0), che=(-44, -4, -4), l=(0, 0.62, 0.28), aimL=(0, -52), r=(-118, 0.48, -0.30), aim=(-176, 8), look=(0, -8))
    a.k(1.60, pel=(0.0, -0.13, 0.26), hip=(-24, 1, 0), che=(-34, 1, -3), l=(6, 0.55, 0.02), aimL=(2, -26), r=(-104, 0.46, -0.28), aim=(-140, -14), look=(0, -4))
    a.k(2.05, pose=S)
    legs = [("R", 0.17, 0.335, -0.10, 0.38, -4, 0.16), ("L", 0.30, 0.515, 0.10, 0.42, 0, 0.22), ("R", 0.415, 0.695, -0.10, 0.42, -4, 0.26), ("L", 0.595, 0.875, 0.10, 0.42, 0, 0.26),
            ("R", 0.775, 1.055, -0.11, 0.36, -10, 0.22), ("L", 0.955, 1.25, 0.12, 0.62, 0, 0.16), ("R", 1.20, 1.32, -0.14, -0.42, -34, 0.05)]
    a.steps = strides(legs, ("R", 1.66, 1.80), ("L", 1.80, 1.94))
    a.sprint(0.24, 1.12)
    beat = math.pi / 0.18                                              # one stride
    on_run = lambda t: smooth(t, 0.26, 0.40) * (1.0 - smooth(t, 1.0, 1.12))
    a.extra += [("pel", lambda t: (0.02 * math.cos(beat * (t - 0.61)) * on_run(t), -0.022 * math.cos(2 * beat * (t - 0.56)) * on_run(t), 0.0)),
                ("hip", lambda t: (-9.0 * math.cos(beat * (t - 0.52)) * on_run(t), 0.0, 3.0 * math.cos(beat * (t - 0.57)) * on_run(t))),
                ("che", lambda t: (7.0 * math.cos(beat * (t - 0.54)) * on_run(t), 0.0, 0.0))]
    for h in (0.34, 0.52, 0.70, 0.88, 1.06):                           # they are hit one after the other
        a.extra += [("l", basics.jolt((0.0, -0.075, 0.015), h, h + 0.028, h + 0.14)), ("aimL", basics.jolt((0.0, -9.0, 0.0), h, h + 0.03, h + 0.15)),
                    ("r", basics.jolt((0.0, -0.06, 0.01), h, h + 0.028, h + 0.14)), ("che", basics.jolt((0.0, -4.0, 0.0), h, h + 0.04, h + 0.15)), ("look", basics.jolt((0.0, 4.0, 0.0), h, h + 0.04, h + 0.15))]
    a.hit(0.34, 0.52, 0.70, 0.88, 1.06, 1.28)
    A.append(a)

    # C3  Stamp: a jump, and with both feet the flat of the shield slapped on the ground
    a = Ram("charge3", 1.05, HALINA, tail=0.45)
    a.k(0.14, "out", pel=(0.0, -0.36, -0.02), hip=(-8, 18, 0), che=(-10, 38, -2), l=(24, 0.42, -0.42), aimL=(10, 8), r=(-90, 0.42, -0.34), aim=(-140, 10), look=(0, -6))
    a.k(0.33, "out", pel=(0.0, 0.62, 0.14), hip=(-6, -14, 0), che=(-8, -30, 0), l=(6, 0.20, 0.52), aimL=(0, -38), r=(-60, 0.36, 0.36), aim=(-50, -80), look=(0, 24), legs=TUCK)
    a.k(0.495, "in", pel=(0.0, -0.50, 0.04), hip=(0, 42, 0), che=(0, 78, 6), l=(-18, 0.26, -0.62), aimL=(0, 88), r=(-74, 0.52, 0.10), aim=(-84, -44), look=(0, 14), legs=APART)
    a.k(0.58, "out", pel=(0.0, -0.57, 0.03), hip=(0, 46, 0), che=(0, 86, 15), l=(-18, 0.24, -0.62), aimL=(0, 90), r=(-76, 0.52, 0.18), aim=(-88, -54), look=(0, 18))
    a.k(0.80, pel=(0.0, -0.57, 0.03), hip=(0, 46, 0), che=(0, 86, 15), l=(-18, 0.24, -0.62), aimL=(0, 90), r=(-74, 0.52, 0.12), aim=(-84, -46), look=(0, 10))
    a.k(1.05, pel=(0.0, -0.26, 0.06), hip=(-8, 14, 0), che=(-12, 26, 0), l=(18, 0.46, -0.40), aimL=(6, 26), r=(-80, 0.44, -0.12), aim=(-40, -80), look=(0, 0))
    a.k(1.50, pose=S)
    a.plant(0.50, 0.80, (0, 90, 0), before=0.03, after=0.14)
    a.front = [(0.0, "="), (0.3, "L")]
    a.stand = [(0.3, 0.12, 1.02)]
    a.steps = strides([], ("L", 0.92, 1.09), ("R", 1.08, 1.25))
    a.hit(0.50)
    A.append(a)

    # C4  Shield Throw: once round like a hammer thrower, the shield flies out flat - and comes back to her hand
    a = Ram("charge4", 1.50, HALINA, tail=0.45)
    a.high = 0.11
    a.show("shield_L", (0.0, True), (0.395, False), (1.195, True))
    a.k(0.12, "out", pel=(0.05, -0.28, -0.04), hip=(36, 8, 4), che=(62, 14, 8), l=(116, 0.56, -0.20), aimL=(30, -66), r=(-20, 0.44, -0.10), aim=(-10, -40), turn=0, openL=0.0)
    a.k(0.25, "in", pel=(0.0, -0.22, 0.02), hip=(20, 8, 2), che=(34, 10, 8), l=(98, 0.62, -0.08), aimL=(12, -78), r=(-70, 0.52, -0.16), aim=(-90, -6), turn=-140)
    a.k(0.385, "lin", pel=(-0.02, -0.24, 0.20), hip=(-20, 10, -2), che=(-26, 18, -4), l=(8, 0.68, -0.06), aimL=(-82, -76), r=(-108, 0.50, -0.26), aim=(-160, 6), turn=-360)
    a.k(0.46, "out", pel=(-0.03, -0.25, 0.25), hip=(-36, 10, -3), che=(-58, 18, -8), l=(-38, 0.50, -0.26), aimL=(-110, -60), r=(-122, 0.48, -0.22), aim=(-176, 0), openL=0.35)
    a.k(0.62, pel=(-0.02, -0.20, 0.18), hip=(-33, 8, -2), che=(-52, 12, -6), l=(-44, 0.36, -0.42), aimL=(-60, -20), r=(-112, 0.46, -0.20), aim=(-150, -20), openL=0.2)
    a.k(0.90, pel=(0.0, -0.13, 0.05), hip=(-18, 2, 0), che=(-26, 4, 0), l=(30, 0.42, -0.30), aimL=(0, 0), r=(-80, 0.42, -0.10), aim=(-24, -98), openL=0.5)
    a.k(1.15, pel=(0.0, -0.18, 0.10), hip=(-22, 5, 0), che=(-34, 9, 0), l=(10, 0.58, -0.22), aimL=(0, -20), r=(-84, 0.42, -0.08), aim=(-24, -102), openL=0.9)
    a.k(1.20, "lin", pel=(0.0, -0.19, 0.10), hip=(-20, 5, 0), che=(-30, 9, 0), l=(10, 0.57, -0.22), aimL=(0, -16), r=(-84, 0.42, -0.08), aim=(-24, -102), openL=0.0)
    a.k(1.29, "out", pel=(0.02, -0.24, -0.14), hip=(6, 0, 2), che=(18, -6, 5), l=(46, 0.36, -0.18), aimL=(18, -12), r=(-92, 0.48, -0.06), aim=(-56, -80), openL=0.0, look=(0, 2))
    a.k(1.50, pel=(0.01, -0.17, -0.08), hip=(-6, 1, 1), che=(-4, 2, 2), l=(36, 0.41, -0.28), aimL=(12, 0), r=(-84, 0.42, -0.10), aim=(-30, -98), openL=0.0)
    a.k(1.95, pose=S)
    a.steps = strides([("L", 0.44, 0.545, 0.27, 0.30, 0, 0.08), ("R", 0.52, 0.64, -0.10, -0.44, -44, 0.05), ("R", 1.20, 1.32, -0.12, -0.42, -42, 0.06)], ("L", 1.56, 1.69), ("R", 1.70, 1.83))
    a.hit(0.39, 1.20)
    A.append(a)

    # C5  Turnstile: four turns with the shield out to the left and the baton to the right, and the edge of the shield to stop
    a = Ram("charge5", 1.52, HALINA, tail=0.45)
    a.high = 0.12
    a.k(0.13, "out", pel=(0.03, -0.24, 0.0), hip=(34, 6, 3), che=(56, 8, 6), l=(112, 0.54, -0.10), aimL=(40, -10), r=(-10, 0.40, -0.10), aim=(30, -20), turn=0)
    a.k(0.26, "in", pel=(0.0, -0.18, 0.02), hip=(4, 4, 3), che=(8, 5, 5), l=(92, 0.60, -0.08), aimL=(8, 0), r=(-94, 0.60, -0.04), aim=(-104, -4), turn=-110)
    a.k(0.84, "lin", pel=(0.0, -0.13, 0.05), hip=(4, 2, 3), che=(8, 2, 5), l=(90, 0.60, -0.02), aimL=(4, 0), r=(-94, 0.60, 0.0), aim=(-100, -8), turn=-1140)
    a.k(1.02, "out", pel=(0.0, -0.01, 0.08), hip=(-8, -10, 0), che=(-12, -26, 0), l=(10, 0.20, 0.52), aimL=(0, -20), r=(-66, 0.23, 0.42), aim=(-8, -108), look=(0, 14), turn=-1440)
    a.k(1.135, "in", pel=(0.0, -0.42, 0.30), hip=(-6, 20, 0), che=(-8, 44, 0), l=(8, 0.50, -0.30), aimL=(0, 4), r=(-34, 0.42, -0.18), aim=(-6, -82), look=(0, 0), turn=-1440)
    a.k(1.22, "out", pel=(0.0, -0.48, 0.29), hip=(-6, 22, 0), che=(-8, 48, 0), l=(8, 0.48, -0.26), aimL=(0, 4), r=(-34, 0.42, -0.16), aim=(-6, -82), look=(0, -2), turn=-1440)
    a.k(1.52, pel=(0.0, -0.34, 0.20), hip=(-8, 14, 0), che=(-10, 32, 0), l=(12, 0.46, -0.30), aimL=(2, 4), r=(-46, 0.42, -0.16), aim=(-10, -86), look=(0, -2), turn=-1440)
    a.k(1.97, pose=S)
    a.plant(1.14, 1.40, (0, 4, 0))
    a.steps = strides([("L", 0.995, 1.12, 0.20, 0.44, 0, 0.12), ("R", 1.08, 1.21, -0.14, -0.44, -40, 0.05)], ("L", 1.56, 1.70), ("R", 1.70, 1.84))
    a.hit(0.28, 0.46, 0.64, 0.82, 1.14)
    A.append(a)

    # C6  Make Way: two beats of the baton on the steel, her foot stamps with them, then she leans into it with both arms
    a = Ram("charge6", 1.30, HALINA, tail=0.45)
    a.k(0.09, "out", pel=(-0.03, -0.05, -0.04), **OPEN)
    a.k(0.175, "in", pel=(0.0, -0.17, 0.03), **BEAT)
    a.k(0.27, "smooth", pel=(-0.03, -0.05, -0.04), **OPEN)
    a.k(0.355, "in", pel=(0.0, -0.18, 0.03), **BEAT)
    a.k(0.53, "out", pel=(0.0, -0.32, -0.20), hip=(4, 12, 0), che=(4, 24, 0), l=(22, 0.32, -0.14), aimL=(0, 6), r=(-46, 0.30, -0.12), aim=(-10, -88), look=(0, 0))
    a.k(0.655, "in", pel=(0.0, -0.28, 0.42), hip=(-6, 20, 0), che=(-6, 29, 0), l=(8, 0.58, -0.08), aimL=(0, 0), r=(-20, 0.55, -0.06), aim=(-2, -88), look=(0, 0))
    a.k(0.74, "out", pel=(0.0, -0.28, 0.50), hip=(-8, 20, 0), che=(-8, 28, 0), l=(8, 0.61, -0.03), aimL=(0, -7), r=(-20, 0.56, -0.02), aim=(-2, -92), look=(0, 0))
    a.k(1.00, pel=(0.0, -0.26, 0.42), hip=(-8, 18, 0), che=(-8, 25, 0), l=(8, 0.58, -0.06), aimL=(0, -4), r=(-22, 0.54, -0.04), aim=(-2, -92), look=(0, 0))
    a.k(1.30, pel=(0.0, -0.18, 0.17), hip=(-12, 9, 0), che=(-16, 14, 0), l=(18, 0.50, -0.20), aimL=(4, 0), r=(-56, 0.42, -0.10), aim=(-14, -96), look=(0, 0))
    a.k(1.75, pose=S)
    a.steps = strides([("L", 0.05, 0.175, 0.25, 0.38, 0, 0.13), ("L", 0.24, 0.355, 0.24, 0.40, 0, 0.13), ("L", 0.49, 0.645, 0.18, 0.60, 0, 0.12), ("R", 0.60, 0.72, -0.14, -0.56, -38, 0.05)],
                      ("L", 1.36, 1.50), ("R", 1.50, 1.64))
    a.hit(0.18, 0.36, 0.66)
    A.append(a)

    # C7  The Wall Falls: up over their heads, and down flat on the shield with all of her
    a = Ram("charge7", 1.75, HALINA, tail=0.5)
    a.k(0.18, "out", pel=(0.0, -0.42, -0.06), hip=(-6, 22, 0), che=(-8, 46, 0), l=(20, 0.42, -0.48), aimL=(8, 10), r=(-94, 0.44, -0.34), aim=(-150, 14), look=(0, -10))
    a.k(0.46, "out", pel=(0.0, 1.30, 0.12), hip=(-4, -14, 0), che=(-6, -30, 0), l=(6, 0.22, 0.51), aimL=(0, -34), r=(-56, 0.34, 0.40), aim=(-40, -84), look=(0, 10), legs=TUCK)
    a.k(0.66, "smooth", pel=(0.0, 1.55, 0.16), hip=(-2, 6, 0), che=(-4, -6, 0), l=(4, 0.34, 0.46), aimL=(0, 4), r=(-60, 0.42, 0.40), aim=(-56, -74), look=(0, 24), legs=TUCK)
    a.k(0.85, "smooth", pel=(0.0, 1.14, 0.20), hip=(0, 50, 0), che=(0, 68, 0), l=(-2, 0.50, -0.30), aimL=(0, 78), r=(-64, 0.46, 0.10), aim=(-70, -50), look=(0, 40), legs=DIVE)
    a.k(0.995, "in", pel=(0.0, -0.46, 0.20), hip=(0, 54, 0), che=(0, 84, 6), l=(-14, 0.32, -0.60), aimL=(0, 90), r=(-52, 0.50, -0.46), aim=(-70, 4), look=(0, 26), legs=KNEEL)
    a.k(1.08, "out", pel=(0.0, -0.52, 0.20), hip=(0, 57, 0), che=(0, 95, 10), l=(-14, 0.28, -0.60), aimL=(0, 90), r=(-52, 0.50, -0.42), aim=(-70, 4), look=(0, 30), legs=KNEEL)
    a.k(1.36, pel=(0.0, -0.52, 0.20), hip=(0, 57, 0), che=(0, 95, 10), l=(-14, 0.28, -0.60), aimL=(0, 90), r=(-52, 0.50, -0.46), aim=(-70, 2), look=(0, 16), legs=KNEEL)
    a.k(1.75, pel=(0.0, -0.34, 0.12), hip=(-6, 20, 0), che=(-10, 38, 0), l=(18, 0.44, -0.44), aimL=(6, 34), r=(-76, 0.44, -0.20), aim=(-50, -50), look=(0, 0))
    a.k(2.25, pose=S)
    a.plant(1.00, 1.34, (0, 90, 0), before=0.03, after=0.20)
    a.free = [(0.86, 1.38)]
    a.stand = [(0.8, 0.60, 0.46)]
    a.steps = strides([], ("L", 1.42, 1.66), ("R", 1.68, 1.88))
    a.hit(1.00)
    A.append(a)

    # Fury, Shield Wall: she beats the call, the others line up, then all of them go forward together, three times, and the wall comes down
    a = Ram("musou", 2.60, HALINA, tail=0.5)
    a.travel = way(lambda t: 4.4 if 1.0 < t < 2.1 else 0.0, 2.1)
    a.k(0.14, "out", pel=(-0.03, -0.04, -0.05), **OPEN)
    for h in (0.24, 0.46, 0.68):
        a.k(h - 0.005, "in", pel=(0.0, -0.18, 0.03), **BEAT)
        a.k(h + 0.12, "smooth", pel=(-0.03, -0.04, -0.05), **OPEN)
    a.k(0.95, "out", pel=(0.0, 0.0, 0.0), hip=(-8, -8, 0), che=(-14, -20, -2), l=(24, 0.42, -0.24), aimL=(10, 0), r=(-30, 0.20, 0.60), aim=(-8, -92), look=(0, -20))
    a.k(1.10, pel=(0.0, -0.02, 0.0), hip=(-8, -8, 0), che=(-14, -20, -2), l=(24, 0.42, -0.24), aimL=(10, 0), r=(-30, 0.19, 0.61), aim=(-8, -90), look=(0, -20))
    for h in (1.36, 1.64, 1.92):
        a.k(h - 0.12, "out" if h < 1.4 else "smooth", pel=(0.0, -0.18, -0.10), hip=(-4, 10, 0), che=(-2, 20, 0), l=(22, 0.32, -0.16), aimL=(4, 6), r=(-60, 0.34, -0.14), aim=(-20, -90), look=(0, 0))
        a.k(h - 0.005, "in", pel=(0.0, -0.24, 0.24), hip=(-20, 14, 0), che=(-30, 24, -2), l=(5, 0.63, -0.10), aimL=(0, -2), r=(-76, 0.38, -0.16), aim=(-44, -80), look=(0, 0))
    a.k(2.03, "smooth", pel=(0.0, -0.22, 0.04), hip=(-10, 8, 0), che=(-14, 14, 0), l=(14, 0.36, 0.10), aimL=(2, -4), r=(-64, 0.32, 0.10), aim=(-20, -96), look=(0, 4))
    a.k(2.135, "out", pel=(0.0, 0.44, 0.12), hip=(-8, -12, 0), che=(-10, -30, 0), l=(10, 0.15, 0.55), aimL=(0, -28), r=(-72, 0.21, 0.44), aim=(-8, -112), look=(0, 18), legs=TUCK)
    a.k(2.235, "in", pel=(0.0, -0.42, 0.32), hip=(-6, 20, 0), che=(-8, 44, 0), l=(8, 0.50, -0.30), aimL=(0, 4), r=(-34, 0.42, -0.18), aim=(-6, -82), look=(0, 0), legs=DOWN)
    a.k(2.32, "out", pel=(0.0, -0.49, 0.32), hip=(-6, 22, 0), che=(-8, 48, 0), l=(8, 0.48, -0.26), aimL=(0, 4), r=(-34, 0.42, -0.16), aim=(-6, -82), look=(0, -2))
    a.k(2.60, pel=(0.0, -0.42, 0.27), hip=(-7, 18, 0), che=(-9, 38, 0), l=(9, 0.47, -0.28), aimL=(0, 4), r=(-38, 0.42, -0.18), aim=(-8, -84), look=(0, -2))
    a.k(3.10, pose=S)
    a.plant(2.24, 2.62, (0, 4, 0))
    a.steps = strides([("L", h - 0.125, h, 0.25, 0.38, 0, 0.13) for h in (0.24, 0.46, 0.68)]
                      + [("L", 1.02, 1.15, 0.14, 0.34, 0, 0.08), ("R", 1.09, 1.22, -0.12, -0.02, -30, 0.07), ("L", 1.23, 1.35, 0.14, 0.50, 0, 0.09), ("R", 1.37, 1.49, -0.12, 0.10, -34, 0.07),
                         ("L", 1.51, 1.63, 0.14, 0.50, 0, 0.09), ("R", 1.65, 1.77, -0.12, 0.10, -34, 0.07), ("L", 1.79, 1.91, 0.14, 0.50, 0, 0.09), ("R", 1.93, 2.04, -0.12, 0.06, -20, 0.07),
                         ("L", 2.20, 2.24, 0.16, 0.42, 0, 0.02), ("R", 2.20, 2.26, -0.16, -0.44, -34, 0.02)], ("R", 2.72, 2.86), ("L", 2.86, 3.00))
    a.hit(0.24, 0.46, 0.68, 1.36, 1.64, 1.92, 2.24)
    A.append(a)
    for a in A:
        if a.name not in ("atk2", "atk3", "atk4"):
            a.fps = 60                                  # her feet are too quick there for thirty pictures a second
    return A


# behind the shield: only her eyes above the rim, the baton ready to come over it
GUARD = dict(pel=(0.0, -0.22, -0.02), hip=(-18, 10, 0), che=(-22, 22, 0), look=(0, 0), l=(16, 0.42, -0.14), aimL=(4, 4), r=(-74, 0.34, 0.16), aim=(-30, -112))


def guarded(G):
    A = basics.guarded(HALINA, {}, 2.9)
    for a in A:
        a.rows = [(0.0, "smooth", G)]
    return A


def others():
    A = [basics.idle(HALINA)]
    # nobody to hold back: the shield is set down with a thump and she leans on it, rolls her shoulders, raps twice on the rim - and up it goes
    a = Wall("idle_b", 4.3, HALINA)
    a.k(0.0, pose=S)
    lean = dict(pel=(0.02, -0.25, 0.05), hip=(-10, 16, 2), l=(12, 0.32, -0.53), aimL=(4, 0))
    a.k(0.26, "out", pel=(0.0, -0.05, -0.02), hip=(-16, 2, 0), che=(-22, 3, 0), look=(0, 2), l=(20, 0.44, -0.08), aimL=(8, -4), r=(-82, 0.38, -0.14), aim=(-14, -92))
    a.k(0.50, "in", che=(-8, 38, 9), look=(0, 4), r=(-80, 0.40, -0.20), aim=(-10, -40), **lean)
    a.k(0.95, "out", che=(-10, 36, 10), look=(2, -4), r=(-84, 0.36, -0.42), aim=(-4, 30), **lean)
    a.k(1.32, che=(-24, 32, 7), look=(-38, 2), r=(-102, 0.32, -0.24), aim=(-20, 20), **lean)
    a.k(1.70, che=(4, 37, 12), look=(34, 2), r=(-74, 0.38, -0.32), aim=(0, 14), **lean)
    a.k(2.02, "out", che=(-6, 36, 10), look=(4, 8), r=(-52, 0.40, 0.14), aim=(56, -46), **lean)
    a.k(2.17, "in", che=(0, 39, 10), look=(6, 12), r=(-42, 0.375, 0.05), aim=(80, 7), **lean)
    a.k(2.33, "out", che=(-6, 36, 10), look=(4, 10), r=(-52, 0.40, 0.14), aim=(56, -46), **lean)
    a.k(2.47, "in", che=(0, 39, 10), look=(6, 12), r=(-42, 0.375, 0.05), aim=(80, 7), **lean)
    a.k(2.88, "smooth", che=(-14, 36, 8), look=(0, 0), r=(-76, 0.38, -0.08), aim=(-6, -86), **lean)
    a.k(3.18, "out", pel=(0.0, -0.20, -0.04), hip=(-15, 10, 0), che=(-20, 20, 2), look=(0, 0), l=(16, 0.36, -0.44), aimL=(8, 6), r=(-82, 0.40, -0.10), aim=(-24, -98))
    a.k(3.54, "out", pel=(0.0, -0.05, 0.01), hip=(-17, 1, 0), che=(-26, 3, 0), look=(0, 1), l=(23, 0.46, -0.24), aimL=(8, 0), r=(-80, 0.38, -0.10), aim=(-26, -102))
    a.k(4.3, pose=S)
    a.plant(0.51, 2.96, (4, 0, 0), before=0.12, after=0.30)
    a.steps = []
    A.append(a)
    a = Gait("walk", HALINA, (0, 1.7), T=0.98, duty=0.61, stand=(0.0, 0.20), lift=0.075, bob=0.022, sway=0.034, twist=6.0)
    a.k(0.0, pel=(0, -0.045, 0), hip=(0, 2, 0), che=(4, 5, 0), l=(48, 0.40, -0.36), aimL=(26, 4), r=(-78, 0.34, -0.50), aim=(-4, 48))
    w = 2 * math.pi / a.length                               # (the arm with the baton swings against the right leg)
    a.extra += [("r", lambda t: (26.0 * math.sin(w * (t - 0.36)), 0.03 * abs(math.sin(w * (t - 0.36))), 0.02 * math.sin(w * (t - 0.36)))),
                ("aim", lambda t: (6.0 * math.sin(w * (t - 0.40)), -16.0 * math.sin(w * (t - 0.40)), 0.0)),
                ("aimL", lambda t: (2.0 * math.sin(w * (t - 0.2)), 2.0 * math.sin(2 * w * (t - 0.1)), 1.5 * math.sin(w * (t - 0.1))))]
    A.append(a)
    A += guarded(GUARD)
    A.append(basics.brake(HALINA, v=6.2))

    # Perfect Block: met at the right moment and thrown back
    a = Wall("parry", 0.42, HALINA)
    a.k(0.0, **GUARD)
    a.k(0.075, "out", pel=(0.0, -0.20, 0.24), hip=(-24, 10, 0), che=(-38, 10, -3), look=(0, 0), l=(2, 0.66, 0.02), aimL=(0, -20), r=(-104, 0.44, -0.10), aim=(-130, -40))
    a.k(0.18, pel=(0.0, -0.18, 0.22), hip=(-24, 8, 0), che=(-38, 6, -3), look=(0, 0), l=(2, 0.64, 0.06), aimL=(0, -24), r=(-104, 0.44, -0.08), aim=(-130, -44))
    a.k(0.42, **GUARD)
    a.front = [(0.0, "L")]
    A.append(a)

    # no roll with that thing on her arm: three quick strides, low behind the shield, and it takes whatever stands in the way
    a = basics.dodge(HALINA, 0.50)
    a.__class__, a.planted = Ram, []
    a.k(0.07, "out", pel=(0.0, -0.22, 0.10), hip=(-24, 22, 0), che=(-34, 40, -4), l=(8, 0.46, -0.12), aimL=(2, 12), r=(-104, 0.46, -0.30), aim=(-160, 10), look=(0, -6))
    a.k(0.22, pel=(0.0, -0.25, 0.12), hip=(-20, 20, 0), che=(-34, 38, -4), l=(6, 0.48, -0.12), aimL=(2, 12), r=(-108, 0.46, -0.30), aim=(-168, 8), look=(0, -6))
    a.k(0.38, "out", pel=(0.0, -0.36, 0.02), hip=(-22, 12, 0), che=(-30, 24, -2), l=(14, 0.44, -0.20), aimL=(4, 2), r=(-96, 0.44, -0.24), aim=(-120, -20), look=(0, 0))
    a.k(0.72, pose=S)
    a.steps = strides([("L", 0.0, 0.13, 0.14, 0.42, 0, 0.12), ("R", 0.04, 0.225, -0.12, 0.16, -20, 0.2), ("L", 0.17, 0.32, 0.16, 0.44, 0, 0.14)], ("R", 0.46, 0.57), ("L", 0.58, 0.69))
    a.sprint(0.0, 0.33, 0.22)
    a.fps = 60
    A.append(a)
    # a hop back behind it, and the feet dig in
    a = basics.dodge(HALINA, 0.50, back=True)
    a.__class__, a.planted = Ram, []
    a.k(0.05, "out", pel=(0.0, -0.18, 0.0), hip=(-20, 12, 0), che=(-26, 26, 0), l=(16, 0.40, -0.12), aimL=(4, 4), r=(-84, 0.42, -0.10), aim=(-40, -96), look=(0, 0))
    a.k(0.13, pel=(0.0, 0.0, -0.03), hip=(-20, 6, 0), che=(-26, 22, 0), l=(14, 0.48, -0.10), aimL=(4, 2), r=(-90, 0.46, -0.02), aim=(-50, -88), look=(0, 0))
    a.k(0.225, "in", pel=(0.0, -0.17, -0.02), hip=(-20, 16, 0), che=(-26, 34, 0), l=(14, 0.46, -0.16), aimL=(4, 8), r=(-86, 0.44, -0.06), aim=(-44, -92), look=(0, 0))
    a.k(0.35, "out", pel=(0.0, -0.35, 0.02), hip=(-20, 18, 0), che=(-26, 36, 0), l=(16, 0.42, -0.24), aimL=(4, 10), r=(-82, 0.40, -0.12), aim=(-36, -100), look=(0, 0))
    a.k(0.72, pose=S)
    a.steps = strides([("R", 0.015, 0.19, -0.13, -0.30, -40, 0.15), ("L", 0.04, 0.25, 0.16, 0.10, 0, 0.15), ("R", 0.255, 0.38, -0.12, -0.40, -42, 0.06)], ("L", 0.46, 0.58), ("R", 0.58, 0.69))
    a.fps = 60
    A.append(a)
    for n, yaw in (("hit", 0.0), ("hit_b", 180.0), ("hit_l", 90.0), ("hit_r", -90.0)):
        a = basics.flinch(HALINA, n, 0.45, yaw, 0.9, travel=(1.8, 16.0))
        a.__class__, a.planted = Ram, []
        a.steps = strides([], ("R", 0.13, 0.26), ("L", 0.26, 0.39)) if n != "hit_b" else strides([], ("L", 0.08, 0.21), ("R", 0.22, 0.35))
        A.append(a)

    # the shield hangs at her side; the baton goes up, twice, and comes to rest on her shoulder
    a = Wall("victory", 5.2, HALINA, loop=True)
    by = dict(l=(72, 0.34, -0.62), aimL=(24, 0, -28))
    rest = dict(pel=(0.05, -0.045, 0.0), hip=(2, -1, 4), che=(0, -3, 9), look=(-4, -6), r=(-46, 0.30, -0.02), aim=(-14, -142), **by)
    up = dict(pel=(0.05, -0.035, 0.0), hip=(0, -3, 4), che=(-10, -10, 12), look=(-6, -18), r=(-34, 0.18, 0.61), aim=(-16, -94), **by)
    low = dict(pel=(0.05, -0.075, 0.0), hip=(2, 1, 4), che=(-4, 1, 9), look=(-4, -6), r=(-48, 0.30, 0.22), aim=(-14, -116), **by)
    a.k(0.0, **rest).k(0.34, "smooth", **low).k(0.62, "out", **up).k(0.98, "smooth", **low).k(1.26, "out", **up).k(2.05, "smooth", **up).k(2.75, "smooth", **rest).k(5.2, **rest)
    a.soft = False
    basics.live(a, 5.2, breath=1.4, look=0.6, sway=0.35, grip=0.2)
    a.front = [(0.0, "R")]
    a.stand = [(0.0, 0.14, 0.46)]
    A.append(a)

    # overhand with the right hand, the baton hung on her belt meanwhile
    a = Wall("throw", 0.90, HALINA, tail=0.35)
    a.show("weapon", (0.0, True), (0.13, False), (0.73, True))
    a.k(0.12, "out", pel=(0.0, -0.10, -0.02), hip=(-20, 2, 0), che=(-34, 6, 0), l=(24, 0.44, -0.26), aimL=(8, 2), r=(-96, 0.26, -0.50), aim=(-20, 80), look=(0, 0))
    a.k(0.32, "out", pel=(-0.03, -0.14, -0.12), hip=(-36, 0, -2), che=(-62, -8, -6), l=(4, 0.50, -0.14), aimL=(0, 0), r=(-116, 0.36, 0.30), aim=(-60, -100), look=(0, -2))
    a.k(0.435, "in", pel=(0.0, -0.20, 0.16), hip=(4, 12, 0), che=(8, 26, 0), l=(74, 0.46, -0.26), aimL=(70, 0), r=(-10, 0.58, 0.30), aim=(0, -40), look=(0, 0))
    a.k(0.53, "out", pel=(0.0, -0.22, 0.18), hip=(14, 14, 1), che=(26, 30, 3), l=(92, 0.44, -0.30), aimL=(88, 0), r=(18, 0.50, -0.26), aim=(20, 40), look=(0, 0))
    a.k(0.72, pel=(0.0, -0.14, 0.08), hip=(-6, 6, 0), che=(-10, 12, 0), l=(56, 0.44, -0.30), aimL=(48, 0), r=(-88, 0.28, -0.50), aim=(-10, 70), look=(0, 0))
    a.k(0.90, pel=(0.0, -0.10, 0.04), hip=(-14, 2, 0), che=(-22, 6, 0), l=(38, 0.44, -0.31), aimL=(20, 1), r=(-80, 0.36, -0.36), aim=(-16, -10), look=(0, 0))
    a.k(1.25, pose=S)
    a.front = [(0.0, "="), (0.24, "R"), (0.84, "=")]
    a.hit(0.44)
    A.append(a)
    return A


def runs():
    """Heavy feet, the shield held against the wind, the baton going like a piston."""
    base = merge(S, LEGS_NEUTRAL, sh(0.03, -0.25, 0.37, yaw=22, pitch=-6), {
        "root": (0, -0.06, 0), "hips": (7, 0, 0), "spine": (14, 0, 0), "chest": (6, 0, 0), "neck": (-2, 0, 0), "head": (-20, 0, 0),
        "upperarm_R": (16, 0, -16), "forearm_R": (-66, 0, 0), "weapon@aim": (0, -52, 0)})
    A = basics.runs(base, 0.58, 6.3, amp=56, knee=104, arm=40, arms_free=True, twist=10, bob=0.055, lean=5)
    for a in A:
        q, w = (1.0 if a.name == "run" else 0.7), 2 * math.pi / a.length
        jog = lambda bone, t, q=q, w=w: {"shield@aim": (3.0 * q * math.sin(w * t + 0.5), 3.2 * q * math.sin(2 * w * t + 0.4), 2.0 * q * math.sin(w * t)),
                                         "shield@at": (0.0, 0.016 * q * math.sin(2 * w * t - 0.4), 0.02 * q * math.sin(w * t + 0.8))}.get(bone)
        a.overlay(jog)
    return A


def falls():
    A = basics.falls(S, rise=0.9)
    for a in A:
        a.__class__ = {Fall: Toppled, Rise: Risen}.get(type(a), type(a))
        if a.name in ("knockdown", "knockdown_f"):              # she stays down as long as she always did
            a.length, a.tail = 0.7, a.length + a.tail - 0.7
    return [a if a.name == "air" else lay(a) for a in A]


def moves():
    return attacks() + others() + runs() + falls()


def rebels():
    """The comrades of her Shield Wall: they stand and shove the way she has shown them, and are hit and fall like everybody else."""
    import moves_soldiers as R
    A = []
    for a in R.common("shield", S, HALINA):
        a.__class__ = {Fall: Toppled, Rise: Risen, Move: Wall}.get(type(a), type(a))
        if isinstance(a, Wall):
            a.planted = []
        # as long as it has always taken them (a little longer than the other rebels: the shield)
        if a.name.startswith("knockdown"):
            a.length, a.tail = 0.7, a.length + a.tail - 0.7
        elif a.name.startswith("getup"):
            a.rows, a.length = [(t * 0.9 / a.length, p) for t, p in a.rows], 0.9
        elif a.name.startswith("hit"):
            a.length = 0.45
        A.append(a)
    A += [a for a in runs() if a.name == "run"] + [a for a in guarded(GUARD) if a.name in ("guard", "guard_hit")]
    for a in attacks():
        if a.name in ("atk1", "atk2"):                       # the shove, and the baton round the edge of the shield
            a.name = {"atk1": "attack2", "atk2": "attack"}[a.name]
            A.append(a)
    up = dict(pel=(0, -0.01, 0), hip=(-6, -2, 0), che=(-14, -10, -3), look=(0, -16), l=(30, 0.42, -0.36), aimL=(14, 0), r=(-34, 0.18, 0.61), aim=(-10, -92))
    dn = dict(pel=(0, -0.08, 0), hip=(-6, 3, 0), che=(-10, 5, -1), look=(0, -6), l=(28, 0.42, -0.38), aimL=(12, 0), r=(-48, 0.30, 0.22), aim=(-14, -108))
    A.append(R.cheering(HALINA, up, dn))
    return A
