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
from moves import Fall, Gait, Move, Rise, Style, _Arm, _pose, smooth, turn_of

S = HALINA_STANCE
HALINA = Style(S, follow=(0.55, 0.36), weight=0.95, second="shield_L", lead=(0.045, 0.022))

TUCK = {"thigh_L": (-92, 0, 10), "shin_L": (106, 0, 0), "foot_L": (20, 0, 0), "thigh_R": (-52, 0, -8), "shin_R": (104, 0, 0), "foot_R": (30, 0, 0)}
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

    def plant(self, t0, t1, x, z, aim=(0.0, 0.0, 0.0), before=0.04, after=0.18):
        """From t0 to t1 the shield stands on the ground, its grip over x, z (seen from where she is at t0)."""
        self.planted.append((t0, t1, x, z, aim, before, after))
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
        grips, turns, mids, aims, lift, out, held = [], [], [], [], np.zeros(n), np.zeros(n), np.zeros(n)
        for i, (L, off) in enumerate(done):
            t = float(times[i])
            G, P = _pose(sk, L, off)
            g, aim, tn = np.array(P["shield_L"]), now("aimL", t), float(now("turn", t)[0]) if "turn" in self._tr else 0.0
            for t0, t1, x, z, want, before, after in self.planted:
                w = smooth(t, t0 - before, t0) * (1.0 - smooth(t, t1, t1 + after))
                if w > 0.0:
                    d = np.array(want, float) - aim - (tn, 0, 0)
                    d[0] -= 360.0 * round(d[0] / 360.0)
                    aim = aim + d * w
                    R = turn_of(aim[0] + tn, aim[1], aim[2])
                    a, b = way(t0), way(t)
                    g = g * (1 - w) + np.array([x * k + a[0] - b[0], low(R, k), z * k + a[1] - b[1]]) * w
                    held[i] = max(held[i], w)
            R = turn_of(aim[0] + tn, aim[1], aim[2])
            if R[1, 2] > -0.5 and held[i] < 0.5:                      # (not while it is slapped on the ground)
                out[i] = max((poking(((P[b] + hull[b] @ G[b].T) - g) @ R / k) for b in BODY if b in hull), default=0.0)
            lift[i] = max(0.0, low(R, k) - g[1] - out[i] * k * R[1, 2])
            grips.append(g), turns.append((tn, R)), aims.append(aim), mids.append(0.5 * (P["upperarm_L"] + P["upperarm_R"]))
        lift, out = footwork._even(lift, self.loop), footwork._even(out, self.loop)
        dl, da = np.zeros((n, 3)), np.zeros((n, 3))
        for i in range(n):
            t = float(times[i])
            tn, R = turns[i]
            L, P = done[i][0], None
            g = grips[i] + R[:, 2] * out[i] * k * (1.0 - held[i]) + v3(0, lift[i], 0)
            if max(lift[i], out[i], held[i]) < 1e-3:
                continue
            q = (g - mids[i]) / k + R[:, 1] * 0.03                     # (the bone lies a little further down the fist than the palm)
            old = now("l", t)
            a = math.degrees(math.atan2(q[0], q[2])) - tn
            a -= 360.0 * round((a - old[0]) / 360.0)
            dl[i] = np.array([a, math.hypot(q[0], q[2]), q[1]]) - old
            da[i] = aims[i] - now("aimL", t)
        if np.abs(dl).max() < 0.004 and np.abs(da).max() < 0.5:
            return frames
        keep, T = self.extra, np.asarray(times, float)
        curve = lambda D: (lambda t: [np.interp(t, T, D[:, c]) for c in range(3)])
        self.extra = keep + [("l", curve(dl)), ("aimL", curve(da))]
        frames = super().solve(sk, times)
        self.extra = keep
        return frames


def swinging(sk, frames, times, firm, start=None, ground=True):
    """The shield on the arm of somebody who falls: a plate of 6.5 kg that hangs on her fist, swings, strikes the ground and her own body and
    comes to lie on them. firm: fn(t) -> how much the fist turns it (0: not at all .. 1); start: how it is turned at first.
    Returns new frames and how it is turned at the end."""
    k = float(sk.gpos["head"][1]) / 1.57
    n, T = len(frames), np.asarray(times, float)
    pose = [_pose(sk, L, off) for L, off in frames]
    palm = np.array([P["hand_L"] - G["hand_L"][:, 1] * sk.grip for G, P in pose])
    fist = [mat_to_quat(G["shield_L"]) for G, P in pose]
    limbs = (("hips", "chest", 0.14), ("chest", "neck", 0.14), ("neck", "head", 0.09), ("thigh_L", "shin_L", 0.085), ("shin_L", "foot_L", 0.065),
             ("thigh_R", "shin_R", 0.085), ("shin_R", "foot_R", 0.065))
    A = np.array([[P[a] for a, _, _ in limbs] + [P["head"]] for G, P in pose])
    B = np.array([[P[b] for _, b, _ in limbs] + [P["head"] + G["head"] @ v3(0, 0.14 * k, 0.01)] for G, P in pose])
    rad = np.array([r for _, _, r in limbs] + [0.11]) * k + 0.012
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
                F[:, 1] += f
                flat = np.hypot(vp[:, 0], vp[:, 2]) + 1e-6
                F[:, 0] -= 0.5 * f * np.tanh(flat / 0.1) / flat * vp[:, 0]
                F[:, 2] -= 0.5 * f * np.tanh(flat / 0.1) / flat * vp[:, 2]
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
            ln = math.sqrt(float(Fg @ Fg))
            Fg *= min(1.0, 2600.0 / max(ln, 1e-6))                       # (no arm holds more than that)
            torque = cross(r, F).sum(0) + cross(rg, Fg)
            hold = float(firm(t))
            e = quat_to_mat(slerp(q0, q1, u)) @ R.T
            ax = v3(e[2, 1] - e[1, 2], e[0, 2] - e[2, 0], e[1, 0] - e[0, 1])
            ln = math.sqrt(float(ax @ ax))
            if ln > 1e-6:
                torque = torque + ax / ln * min(math.acos(max(-1.0, min(1.0, (float(np.trace(e)) - 1.0) / 2.0))), 1.2) * 150.0 * hold
            slow = 1.0 + dt * (2.5 + 15.0 * math.sqrt(hold) + 6.0 * smooth(t, 0.6, 1.4))
            w = (w + torque / inert * dt) / slow
            v = (v + (F.sum(0) + Fg + v3(0, -11.0 * kg, 0)) / kg * dt) / (1.0 + dt * 1.0)
            sp = math.sqrt(float(w @ w))
            if sp > 25.0:
                w, sp = w * (25.0 / sp), 25.0
            c = c + v * dt
            if sp > 1e-7:
                R = _rot(w, sp * dt) @ R
        U, _, V = np.linalg.svd(R)
        R = U @ V
        out.append((R.copy(), c - R @ mid))
    arm = _Arm(sk)
    new = []
    for (L, off), (G, P), (R, g) in zip(frames, pose, out):
        L = dict(L)
        el = P["forearm_L"] - 0.5 * (P["upperarm_L"] + P["hand_L"])
        pole = G["chest"].T @ (normalize(el) if np.linalg.norm(el) > 0.02 else G["chest"][:, 0] - G["chest"][:, 1])
        arm(L, G, P, "L", g, ("shaft", R[:, 1], False), pole)
        G, P = _pose(sk, L, off)
        L["shield_L"] = G["hand_L"].T @ R
        new.append((L, off))
    return new, out[-1][0]


class Toppled(Fall):
    """A fall with the shield still on her arm."""

    def solve(self, sk, times):
        frames = super().solve(sk, times)
        if "shield_L" not in sk.parent or len(frames) < 3:
            return frames
        loose = (lambda t: 0.25) if self.clip.startswith("air") else (lambda t: 0.45 * (1.0 - smooth(t, 0.05, 0.45)) + 0.02)
        return swinging(sk, frames, times, loose, ground=not self.clip.startswith("air"))[0]


class Risen(Rise):
    """Getting up again: she pulls the shield towards her as she rises."""

    def solve(self, sk, times):
        frames = super().solve(sk, times)
        if "shield_L" not in sk.parent or len(frames) < 3:
            return frames
        end = Toppled("x", self.clip, self.base, mirror=self.mirror)
        lies = swinging(sk, Fall.solve(end, sk, np.linspace(0.0, end.length, int(end.length * 30) + 1)), np.linspace(0.0, end.length, int(end.length * 30) + 1),
                        lambda t: 0.45 * (1.0 - smooth(t, 0.05, 0.45)) + 0.02)[1]
        L = self.length
        return swinging(sk, frames, times, lambda t: 0.02 + 1.6 * smooth(t, 0.10 * L, 0.75 * L), start=lies)[0]


# ---------------------------------------------------------------------------------------------------------------------------
# Her moves
# ---------------------------------------------------------------------------------------------------------------------------

def way(pace, until):
    """How far the game's code has carried her by t (halina_kit.gd, control()): pace(t) is the speed in metres a second."""
    T = np.linspace(0.0, until, 401)
    v = np.array([pace(float(t)) for t in T])
    z = np.concatenate([[0.0], np.cumsum(0.5 * (v[1:] + v[:-1]) * np.diff(T))])
    return lambda t: (0.0, float(np.interp(t, T, z)))


def attacks():
    A = []

    # 1  the shield punched straight ahead, all of her behind it
    a = Wall("atk1", 0.56, HALINA, tail=0.42)
    a.k(0.085, "out", pel=(-0.03, -0.17, -0.14), hip=(6, 6, 2), che=(16, 10, 4), l=(40, 0.30, -0.24), aimL=(8, 4), r=(-104, 0.42, -0.36), aim=(-150, 34))
    a.k(0.165, "in", pel=(0.02, -0.25, 0.24), hip=(-26, 10, -2), che=(-38, 20, -3), l=(4, 0.66, -0.12), aimL=(0, -4), r=(-118, 0.44, -0.40), aim=(-170, 24))
    a.k(0.24, "out", pel=(0.02, -0.26, 0.30), hip=(-30, 10, -2), che=(-44, 19, -3), l=(2, 0.70, -0.10), aimL=(0, -8), r=(-122, 0.44, -0.40), aim=(-174, 20))
    a.k(0.56, pel=(0.01, -0.22, 0.22), hip=(-26, 8, -1), che=(-36, 14, -2), l=(4, 0.62, -0.14), aimL=(0, -4), r=(-112, 0.44, -0.38), aim=(-160, 20))
    a.k(0.98, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.55, 0.30), (0.08, 0.95, 0.30), (0.62, 0.60, 0.30)]
    a.hit(0.17)
    A.append(a)

    # 2  the shield swings open and the baton comes round its edge, right to left, a step behind it
    a = Wall("atk2", 0.60, HALINA, tail=0.42)
    a.k(0.10, "out", pel=(-0.05, -0.17, -0.02), hip=(-38, 5, -3), che=(-60, 5, -7), r=(-96, 0.50, -0.02), aim=(-150, -8), l=(8, 0.46, -0.20), aimL=(-6, 4))
    a.k(0.205, "in", pel=(0.0, -0.20, 0.14), hip=(10, 8, 1), che=(10, 17, 2), r=(-10, 0.66, -0.08), aim=(-16, 6), l=(84, 0.50, -0.26), aimL=(78, 0))
    a.k(0.27, "lin", pel=(0.04, -0.20, 0.18), hip=(34, 7, 3), che=(52, 15, 8), r=(46, 0.60, -0.12), aim=(84, 8), l=(118, 0.46, -0.30), aimL=(122, 0))
    a.k(0.38, "out", pel=(0.05, -0.17, 0.15), hip=(42, 5, 3), che=(66, 10, 8), r=(72, 0.48, -0.12), aim=(128, 0), l=(130, 0.42, -0.30), aimL=(138, 0))
    a.k(0.60, pel=(0.05, -0.16, 0.13), hip=(41, 5, 3), che=(64, 9, 8), r=(74, 0.47, -0.13), aim=(134, 0), l=(130, 0.42, -0.30), aimL=(138, 0))
    a.k(1.02, pose=S)
    a.front = [(0.0, "="), (0.03, "R"), (0.68, "=")]
    a.hit(0.21)
    A.append(a)

    # 3  the shield thrown shut like a gate, left to right, its edge first
    a = Wall("atk3", 0.62, HALINA, tail=0.42)
    a.k(0.10, "out", pel=(0.05, -0.21, -0.02), hip=(40, 6, 3), che=(64, 8, 8), l=(112, 0.48, -0.10), aimL=(132, 0, 0), r=(20, 0.34, -0.28), aim=(60, 20))
    a.k(0.205, "in", pel=(0.0, -0.21, 0.14), hip=(-4, 8, 0), che=(-4, 16, 0), l=(18, 0.62, -0.08), aimL=(56, 0, 0), r=(-74, 0.42, -0.32), aim=(-110, 24))
    a.k(0.27, "lin", pel=(-0.04, -0.20, 0.18), hip=(-28, 7, -3), che=(-42, 14, -6), l=(-14, 0.58, -0.06), aimL=(4, 0, 0), r=(-112, 0.44, -0.32), aim=(-158, 14))
    a.k(0.38, "out", pel=(-0.05, -0.17, 0.15), hip=(-36, 5, -3), che=(-58, 9, -7), l=(-26, 0.52, -0.06), aimL=(-24, 0, 0), r=(-120, 0.44, -0.30), aim=(-172, 8))
    a.k(0.62, pel=(-0.05, -0.16, 0.13), hip=(-35, 5, -3), che=(-57, 8, -7), l=(-26, 0.51, -0.07), aimL=(-26, 0, 0), r=(-120, 0.44, -0.30), aim=(-174, 8))
    a.k(1.04, pose=S)
    a.front = [(0.0, "="), (0.02, "L")]
    a.hit(0.21)
    A.append(a)

    # 4  overhead with the baton over the lowered shield, her whole weight behind it
    a = Wall("atk4", 0.72, HALINA, tail=0.42)
    a.k(0.16, "out", pel=(-0.02, 0.0, -0.10), hip=(-26, -6, -2), che=(-42, -14, -6), r=(-46, 0.18, 0.44), aim=(-30, -150), l=(18, 0.46, -0.24), aimL=(4, -6), look=(0, 6))
    a.k(0.275, "in", pel=(0.0, -0.28, 0.26), hip=(10, 14, 0), che=(18, 34, 2), r=(-2, 0.62, -0.16), aim=(0, 22), l=(90, 0.46, -0.30), aimL=(86, 6), look=(0, 3))
    a.k(0.35, "out", pel=(0.0, -0.33, 0.28), hip=(14, 16, 1), che=(26, 38, 4), r=(6, 0.56, -0.38), aim=(4, 48), l=(104, 0.44, -0.32), aimL=(104, 6), look=(0, 3))
    a.k(0.72, pel=(0.0, -0.27, 0.22), hip=(12, 13, 1), che=(22, 30, 3), r=(4, 0.54, -0.38), aim=(4, 42), l=(100, 0.44, -0.32), aimL=(98, 4), look=(0, 3))
    a.k(1.14, pose=S)
    a.front = [(0.0, "="), (0.16, "R"), (0.80, "=")]
    a.stand = [(0.0, 0.55, 0.30), (0.2, 0.85, 0.34), (0.82, 0.60, 0.30)]
    a.hit(0.28)
    A.append(a)

    # 5  three strides behind the shield, the shoulder in it, and a heave at the end of them
    a = Wall("atk5", 0.86, HALINA, tail=0.42)
    a.k(0.09, "out", pel=(0.0, -0.26, -0.06), hip=(-16, 12, 0), che=(-20, 26, -3), l=(16, 0.36, -0.14), aimL=(4, 8), r=(-60, 0.32, -0.22), aim=(-14, -70))
    a.k(0.235, "in", pel=(0.0, -0.24, 0.16), hip=(-20, 16, -2), che=(-24, 30, -3), l=(6, 0.48, -0.10), aimL=(0, 8), r=(-30, 0.40, -0.06), aim=(-4, -84))
    a.k(0.39, "smooth", pel=(0.0, -0.36, 0.12), hip=(-16, 18, 0), che=(-18, 34, -2), l=(8, 0.46, -0.40), aimL=(0, -10), r=(-60, 0.40, -0.30), aim=(-60, -40))
    a.k(0.495, "in", pel=(0.0, -0.10, 0.28), hip=(-24, 0, 0), che=(-34, 0, -3), l=(0, 0.62, 0.18), aimL=(0, -40), r=(-108, 0.46, -0.34), aim=(-160, 16), look=(0, -4))
    a.k(0.58, "out", pel=(0.0, -0.06, 0.30), hip=(-26, -4, 0), che=(-38, -8, -4), l=(0, 0.56, 0.34), aimL=(0, -56), r=(-114, 0.46, -0.32), aim=(-170, 8), look=(0, -8))
    a.k(0.86, pel=(0.0, -0.10, 0.22), hip=(-22, 0, 0), che=(-32, -2, -3), l=(4, 0.54, 0.14), aimL=(0, -34), r=(-104, 0.46, -0.32), aim=(-150, 0), look=(0, -4))
    a.k(1.28, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.60, 0.28), (0.44, 0.90, 0.30), (0.92, 0.60, 0.30)]
    a.hit(0.24, 0.50)
    A.append(a)

    # 6  the baton there and back, and the rim of the shield up under the chin
    a = Wall("atk6", 0.98, HALINA, tail=0.42)
    a.k(0.07, "out", pel=(-0.04, -0.16, 0.0), hip=(-32, 5, -2), che=(-52, 6, -6), r=(-94, 0.46, 0.0), aim=(-142, -12), l=(10, 0.46, -0.20), aimL=(-2, 2))
    a.k(0.145, "in", pel=(0.0, -0.18, 0.10), hip=(8, 7, 1), che=(12, 16, 2), r=(-4, 0.64, -0.06), aim=(0, 4), l=(88, 0.48, -0.26), aimL=(84, 0))
    a.k(0.205, "out", pel=(0.03, -0.17, 0.13), hip=(30, 6, 3), che=(50, 12, 7), r=(58, 0.52, -0.06), aim=(110, 0), l=(118, 0.44, -0.30), aimL=(120, 0))
    a.k(0.26, "smooth", pel=(0.03, -0.17, 0.13), hip=(32, 5, 3), che=(54, 9, 7), r=(68, 0.42, 0.02), aim=(136, -14), l=(120, 0.42, -0.30), aimL=(122, 0))
    a.k(0.335, "in", pel=(0.0, -0.17, 0.17), hip=(0, 7, 0), che=(2, 15, 0), r=(8, 0.64, -0.04), aim=(6, 0), l=(70, 0.46, -0.28), aimL=(66, 0))
    a.k(0.395, "lin", pel=(-0.02, -0.20, 0.17), hip=(-22, 8, -2), che=(-36, 14, -5), r=(-54, 0.62, 0.02), aim=(-86, -8), l=(34, 0.44, -0.34), aimL=(28, -4))
    a.k(0.48, "out", pel=(0.0, -0.40, 0.08), hip=(-10, 22, 0), che=(-14, 42, -2), r=(-92, 0.46, -0.24), aim=(-140, 10), l=(14, 0.44, -0.52), aimL=(0, -14), look=(0, -6))
    a.k(0.595, "in", pel=(0.0, -0.02, 0.22), hip=(-20, -4, 0), che=(-28, -12, -3), r=(-108, 0.46, -0.30), aim=(-168, 8), l=(2, 0.58, 0.30), aimL=(0, -48), look=(0, -10))
    a.k(0.68, "out", pel=(0.0, 0.03, 0.24), hip=(-22, -8, 0), che=(-32, -20, -4), r=(-112, 0.46, -0.28), aim=(-174, 2), l=(0, 0.48, 0.44), aimL=(0, -64), look=(0, -16))
    a.k(0.98, pel=(0.0, -0.04, 0.16), hip=(-18, -3, 0), che=(-26, -8, -3), r=(-100, 0.46, -0.30), aim=(-146, -10), l=(6, 0.50, 0.12), aimL=(2, -36), look=(0, -8))
    a.k(1.40, pose=S)
    a.front = [(0.0, "="), (0.02, "R"), (0.42, "L")]
    a.stand = [(0.0, 0.52, 0.30), (0.46, 0.66, 0.34), (1.04, 0.60, 0.30)]
    a.hit(0.15, 0.34, 0.60)
    A.append(a)

    # 7  Gate Breaker: the shield goes up in both hands as high as she can reach and comes down on its edge
    a = Wall("atk7", 1.25, HALINA, tail=0.45)
    a.k(0.15, "out", pel=(0.0, -0.32, -0.04), hip=(-8, 16, 0), che=(-10, 36, 0), l=(20, 0.42, -0.46), aimL=(8, 10), r=(-70, 0.38, -0.40), aim=(-60, 10), look=(0, -4))
    a.k(0.40, "out", pel=(0.0, 0.08, 0.04), hip=(-8, -10, 0), che=(-12, -22, 0), l=(10, 0.24, 0.50), aimL=(0, -16), r=(-40, 0.26, 0.46), aim=(-8, -84), look=(0, 12))
    a.k(0.50, "smooth", pel=(0.0, 0.11, 0.08), hip=(-8, -13, 0), che=(-10, -28, 0), l=(10, 0.16, 0.54), aimL=(0, -26), r=(-44, 0.20, 0.50), aim=(-8, -92), look=(0, 16))
    a.k(0.615, "in", pel=(0.0, -0.44, 0.34), hip=(-6, 20, 0), che=(-8, 44, 0), l=(8, 0.50, -0.30), aimL=(0, 4), r=(-34, 0.44, -0.18), aim=(-6, -80), look=(0, 0))
    a.k(0.70, "out", pel=(0.0, -0.48, 0.34), hip=(-6, 22, 0), che=(-8, 47, 0), l=(8, 0.48, -0.26), aimL=(0, 6), r=(-34, 0.44, -0.18), aim=(-6, -80), look=(0, -2))
    a.k(0.95, pel=(0.0, -0.45, 0.32), hip=(-6, 20, 0), che=(-8, 43, 0), l=(8, 0.48, -0.28), aimL=(0, 5), r=(-36, 0.44, -0.20), aim=(-6, -80), look=(0, -2))
    a.k(1.25, pel=(0.0, -0.24, 0.12), hip=(-12, 9, 0), che=(-16, 20, 0), l=(20, 0.44, -0.30), aimL=(6, 2), r=(-62, 0.40, -0.20), aim=(-14, -84), look=(0, 0))
    a.k(1.70, pose=S)
    a.front = [(0.0, "="), (0.16, "R"), (0.44, "L")]
    a.stand = [(0.0, 0.52, 0.32), (0.45, 0.90, 0.36), (1.12, 0.60, 0.30)]
    a.hit(0.62)
    A.append(a)

    # C1  Heave: down behind the shield until its rim is under them, then everything up
    a = Wall("charge1", 0.88, HALINA, tail=0.45)
    a.k(0.155, "out", pel=(0.0, -0.42, -0.02), hip=(-4, 22, 0), che=(-4, 46, 0), l=(18, 0.46, -0.56), aimL=(2, -16), r=(-94, 0.44, -0.36), aim=(-150, 24), look=(0, -8))
    a.k(0.275, "in", pel=(0.0, -0.02, 0.20), hip=(-22, -6, 0), che=(-30, -12, -3), l=(2, 0.60, 0.30), aimL=(0, -52), r=(-110, 0.48, -0.30), aim=(-170, 6), look=(0, -10))
    a.k(0.36, "out", pel=(0.0, 0.05, 0.22), hip=(-24, -10, 0), che=(-34, -22, -4), l=(0, 0.48, 0.47), aimL=(0, -72), r=(-114, 0.48, -0.26), aim=(-176, 0), look=(0, -18))
    a.k(0.58, pel=(0.0, 0.0, 0.18), hip=(-22, -7, 0), che=(-32, -16, -4), l=(2, 0.48, 0.42), aimL=(0, -64), r=(-112, 0.48, -0.28), aim=(-172, 2), look=(0, -14))
    a.k(0.88, pel=(0.0, -0.08, 0.10), hip=(-18, -1, 0), che=(-26, -2, -2), l=(16, 0.48, 0.0), aimL=(6, -24), r=(-96, 0.46, -0.24), aim=(-120, -30), look=(0, -6))
    a.k(1.33, pose=S)
    a.front = [(0.0, "="), (0.16, "L")]
    a.stand = [(0.0, 0.50, 0.34), (0.18, 0.72, 0.32), (0.94, 0.60, 0.30)]
    a.hit(0.28)
    A.append(a)

    # C2  Battering Ram: a run low behind the shield, both arms on it, that takes everybody along, and a heave that throws the lot off
    a = Wall("charge2", 1.60, HALINA, tail=0.45)
    a.travel = way(lambda t: 10.6 * smooth(t, 0.24, 0.40) * (1.0 - smooth(t, 1.00, 1.12)), 1.12)
    a.k(0.17, "out", pel=(0.0, -0.32, -0.12), hip=(-14, 16, 0), che=(-14, 32, 0), l=(14, 0.34, -0.14), aimL=(4, 6), r=(-40, 0.34, -0.12), aim=(-10, -84), look=(0, 0))
    ram = dict(hip=(-14, 20, 0), che=(-14, 36, 0), l=(6, 0.44, -0.10), aimL=(0, 10), r=(-28, 0.42, -0.04), aim=(-4, -84), look=(0, 2))
    a.k(0.32, "in", pel=(0.0, -0.28, 0.12), **ram)
    a.k(1.02, "lin", pel=(0.0, -0.28, 0.14), **ram)
    a.k(1.17, "out", pel=(0.0, -0.42, 0.02), hip=(-10, 16, 0), che=(-10, 36, 0), l=(10, 0.42, -0.38), aimL=(0, -8), r=(-44, 0.40, -0.26), aim=(-20, -60), look=(0, -4))
    a.k(1.275, "in", pel=(0.0, -0.14, 0.36), hip=(-24, 2, 0), che=(-34, 4, -3), l=(0, 0.66, 0.10), aimL=(0, -36), r=(-110, 0.48, -0.32), aim=(-165, 14), look=(0, -4))
    a.k(1.37, "out", pel=(0.0, -0.12, 0.38), hip=(-28, -2, 0), che=(-42, -4, -4), l=(0, 0.60, 0.26), aimL=(0, -52), r=(-116, 0.48, -0.30), aim=(-174, 8), look=(0, -8))
    a.k(1.60, pel=(0.0, -0.14, 0.26), hip=(-24, 0, 0), che=(-34, 0, -3), l=(4, 0.56, 0.08), aimL=(2, -32), r=(-104, 0.46, -0.30), aim=(-150, -6), look=(0, -4))
    a.k(2.05, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.60, 0.28), (1.08, 0.92, 0.32), (1.66, 0.60, 0.30)]
    a.hit(0.34, 0.52, 0.70, 0.88, 1.06, 1.28)
    A.append(a)

    # C3  Stamp: a jump, and the flat of the shield slapped on the ground
    a = Wall("charge3", 1.05, HALINA, tail=0.45)
    a.k(0.14, "out", pel=(0.0, -0.38, -0.02), hip=(-8, 18, 0), che=(-10, 38, -2), l=(24, 0.42, -0.44), aimL=(10, 8), r=(-90, 0.42, -0.36), aim=(-140, 20), look=(0, -6))
    a.k(0.33, "out", pel=(0.0, 0.58, 0.16), hip=(-6, -14, 0), che=(-8, -28, 0), l=(10, 0.22, 0.50), aimL=(0, -34), r=(-60, 0.36, 0.34), aim=(-50, -70), look=(0, 22), legs=TUCK)
    a.k(0.495, "in", pel=(0.0, -0.46, 0.30), hip=(-2, 28, 0), che=(-4, 60, 0), l=(10, 0.46, -0.58), aimL=(0, 84), r=(-72, 0.46, -0.10), aim=(-80, -20), look=(0, 6), legs=DOWN)
    a.k(0.58, "out", pel=(0.0, -0.50, 0.30), hip=(-2, 30, 0), che=(-4, 64, 0), l=(10, 0.46, -0.58), aimL=(0, 88), r=(-72, 0.46, -0.06), aim=(-80, -26), look=(0, 6))
    a.k(0.74, pel=(0.0, -0.48, 0.30), hip=(-2, 28, 0), che=(-4, 61, 0), l=(10, 0.46, -0.58), aimL=(0, 87), r=(-72, 0.46, -0.10), aim=(-80, -20), look=(0, 4))
    a.k(1.05, pel=(0.0, -0.28, 0.14), hip=(-8, 14, 0), che=(-14, 28, 0), l=(24, 0.46, -0.40), aimL=(8, 24), r=(-80, 0.44, -0.20), aim=(-50, -50), look=(0, 0))
    a.k(1.50, pose=S)
    a.stand = [(0.0, 0.50, 0.32), (0.4, 0.60, 0.48), (1.10, 0.60, 0.30)]
    a.hit(0.50)
    A.append(a)

    # C4  Shield Throw: once round like a hammer thrower, the shield flies out flat - and comes back to her hand
    a = Wall("charge4", 1.50, HALINA, tail=0.45)
    a.show("shield_L", (0.0, True), (0.395, False), (1.195, True))
    a.k(0.12, "out", pel=(0.05, -0.28, -0.04), hip=(36, 8, 4), che=(60, 14, 8), l=(118, 0.52, -0.20), aimL=(30, -70), r=(-20, 0.44, -0.14), aim=(-10, -30), turn=0, openL=0.0)
    a.k(0.25, "in", pel=(0.0, -0.22, 0.02), hip=(20, 8, 2), che=(34, 10, 8), l=(100, 0.60, -0.10), aimL=(12, -80), r=(-60, 0.50, -0.20), aim=(-80, 0), turn=-140)
    a.k(0.385, "lin", pel=(-0.02, -0.24, 0.20), hip=(-20, 10, -2), che=(-26, 18, -4), l=(8, 0.68, -0.06), aimL=(-82, -76), r=(-108, 0.50, -0.26), aim=(-160, 6), turn=-360)
    a.k(0.46, "out", pel=(-0.03, -0.25, 0.24), hip=(-34, 10, -3), che=(-54, 18, -7), l=(-34, 0.52, -0.20), aimL=(-110, -60), r=(-122, 0.48, -0.24), aim=(-176, 4), openL=0.5)
    a.k(0.62, pel=(-0.02, -0.20, 0.18), hip=(-32, 8, -2), che=(-50, 12, -5), l=(-40, 0.40, -0.36), aimL=(-60, -20), r=(-110, 0.46, -0.24), aim=(-150, -10), openL=0.3)
    a.k(0.90, pel=(0.0, -0.15, 0.06), hip=(-20, 3, 0), che=(-28, 6, 0), l=(24, 0.46, -0.24), aimL=(0, 0), r=(-80, 0.42, -0.14), aim=(-24, -84), openL=0.6)
    a.k(1.15, pel=(0.0, -0.18, 0.10), hip=(-22, 5, 0), che=(-32, 9, 0), l=(8, 0.60, -0.22), aimL=(0, -20), r=(-84, 0.42, -0.14), aim=(-24, -84), openL=0.9)
    a.k(1.20, "lin", pel=(0.0, -0.19, 0.10), hip=(-20, 5, 0), che=(-28, 9, 0), l=(8, 0.58, -0.22), aimL=(0, -14), r=(-84, 0.42, -0.14), aim=(-24, -84), openL=0.0)
    a.k(1.29, "out", pel=(0.02, -0.24, -0.10), hip=(4, 2, 2), che=(14, -4, 4), l=(44, 0.36, -0.18), aimL=(16, -8), r=(-92, 0.46, -0.10), aim=(-50, -70), openL=0.0)
    a.k(1.50, pel=(0.01, -0.17, -0.06), hip=(-6, 2, 1), che=(-4, 3, 2), l=(38, 0.40, -0.28), aimL=(12, 0), r=(-84, 0.42, -0.12), aim=(-30, -84), openL=0.0)
    a.k(1.95, pose=S)
    a.front = [(0.0, "=")]
    a.stand = [(0.0, 0.50, 0.34), (0.36, 0.80, 0.32), (0.80, 0.60, 0.30)]
    a.hit(0.39, 1.20)
    A.append(a)

    # C5  Turnstile: four turns with the shield out to the left and the baton to the right, and the edge of the shield to stop
    a = Wall("charge5", 1.52, HALINA, tail=0.45)
    a.k(0.13, "out", pel=(0.03, -0.24, 0.0), hip=(34, 6, 3), che=(54, 8, 6), l=(118, 0.50, -0.16), aimL=(40, 0), r=(-10, 0.40, -0.10), aim=(30, -10), turn=0)
    a.k(0.26, "in", pel=(0.0, -0.18, 0.02), hip=(4, 4, 3), che=(8, 5, 5), l=(92, 0.58, -0.10), aimL=(8, 0), r=(-94, 0.60, -0.06), aim=(-104, 0), turn=-110)
    a.k(0.84, "lin", pel=(0.0, -0.14, 0.05), hip=(4, 2, 3), che=(8, 2, 5), l=(90, 0.58, -0.04), aimL=(4, 0), r=(-94, 0.60, -0.02), aim=(-100, -4), turn=-1140)
    a.k(1.02, "out", pel=(0.0, 0.06, 0.08), hip=(-8, -10, 0), che=(-12, -24, 0), l=(10, 0.22, 0.51), aimL=(0, -18), r=(-42, 0.24, 0.48), aim=(-8, -86), look=(0, 14), turn=-1440)
    a.k(1.135, "in", pel=(0.0, -0.44, 0.30), hip=(-6, 20, 0), che=(-8, 44, 0), l=(8, 0.50, -0.30), aimL=(0, 4), r=(-34, 0.44, -0.18), aim=(-6, -80), look=(0, 0), turn=-1440)
    a.k(1.22, "out", pel=(0.0, -0.48, 0.30), hip=(-6, 22, 0), che=(-8, 47, 0), l=(8, 0.48, -0.26), aimL=(0, 6), r=(-34, 0.44, -0.18), aim=(-6, -80), look=(0, -2), turn=-1440)
    a.k(1.52, pel=(0.0, -0.40, 0.24), hip=(-7, 17, 0), che=(-9, 37, 0), l=(10, 0.47, -0.29), aimL=(0, 5), r=(-40, 0.43, -0.20), aim=(-8, -80), look=(0, -2), turn=-1440)
    a.k(1.97, pose=S)
    a.stand = [(0.0, 0.50, 0.36), (1.0, 0.86, 0.36), (1.58, 0.60, 0.30)]
    a.front = [(0.0, "="), (0.95, "L")]
    a.hit(0.28, 0.46, 0.64, 0.82, 1.14)
    A.append(a)

    # C6  Make Way: two beats of the baton on the steel, then she leans into it with both arms
    a = Wall("charge6", 1.30, HALINA, tail=0.45)
    off = dict(hip=(-6, 0, 0), che=(-8, -2, 0), l=(18, 0.42, -0.16), aimL=(-10, 0), r=(-66, 0.50, 0.08), aim=(4, -46), look=(0, 0))
    on = dict(hip=(0, 4, 0), che=(8, 8, 0), l=(16, 0.44, -0.16), aimL=(-16, 0), r=(-42, 0.48, -0.06), aim=(74, -6), look=(0, 0))
    a.k(0.09, "out", pel=(-0.02, -0.08, -0.03), **off)
    a.k(0.175, "in", pel=(0.0, -0.15, 0.02), **on)
    a.k(0.27, "smooth", pel=(-0.02, -0.08, -0.03), **off)
    a.k(0.355, "in", pel=(0.0, -0.15, 0.02), **on)
    a.k(0.53, "out", pel=(0.0, -0.32, -0.20), hip=(4, 12, 0), che=(4, 24, 0), l=(22, 0.30, -0.16), aimL=(0, 6), r=(-46, 0.32, -0.12), aim=(-10, -84), look=(0, 0))
    a.k(0.655, "in", pel=(0.0, -0.28, 0.42), hip=(-6, 20, 0), che=(-6, 28, 0), l=(8, 0.58, -0.08), aimL=(0, 0), r=(-20, 0.58, -0.06), aim=(-2, -84), look=(0, 0))
    a.k(0.74, "out", pel=(0.0, -0.28, 0.48), hip=(-8, 20, 0), che=(-8, 28, 0), l=(8, 0.60, -0.04), aimL=(0, -6), r=(-20, 0.59, -0.02), aim=(-2, -86), look=(0, 0))
    a.k(1.00, pel=(0.0, -0.27, 0.42), hip=(-8, 18, 0), che=(-8, 25, 0), l=(8, 0.58, -0.06), aimL=(0, -4), r=(-22, 0.57, -0.04), aim=(-2, -86), look=(0, 0))
    a.k(1.30, pel=(0.0, -0.19, 0.18), hip=(-12, 9, 0), che=(-16, 14, 0), l=(18, 0.50, -0.18), aimL=(4, 0), r=(-54, 0.44, -0.10), aim=(-12, -86), look=(0, 0))
    a.k(1.75, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.55, 0.32), (0.52, 1.05, 0.32), (1.36, 0.60, 0.30)]
    a.hit(0.18, 0.36, 0.66)
    A.append(a)

    # C7  The Wall Falls: up over their heads, and down flat on the shield with all of her
    a = Wall("charge7", 1.75, HALINA, tail=0.5)
    a.k(0.18, "out", pel=(0.0, -0.44, -0.06), hip=(-6, 22, 0), che=(-8, 46, 0), l=(20, 0.42, -0.50), aimL=(8, 10), r=(-94, 0.44, -0.36), aim=(-150, 24), look=(0, -10))
    a.k(0.46, "out", pel=(0.0, 1.30, 0.12), hip=(-4, -14, 0), che=(-6, -30, 0), l=(10, 0.24, 0.50), aimL=(0, -30), r=(-50, 0.34, 0.40), aim=(-40, -80), look=(0, 10), legs=TUCK)
    a.k(0.66, "smooth", pel=(0.0, 1.55, 0.16), hip=(-2, 6, 0), che=(-4, -6, 0), l=(10, 0.36, 0.44), aimL=(0, 6), r=(-56, 0.40, 0.40), aim=(-50, -70), look=(0, 24), legs=TUCK)
    a.k(0.84, "smooth", pel=(0.0, 1.20, 0.22), hip=(0, 46, 0), che=(0, 66, 0), l=(10, 0.48, -0.30), aimL=(0, 76), r=(-60, 0.44, 0.10), aim=(-60, -40), look=(0, 40), legs=TUCK)
    a.k(0.995, "in", pel=(0.0, -0.52, 0.34), hip=(0, 44, 0), che=(0, 76, 0), l=(10, 0.42, -0.58), aimL=(0, 90), r=(-50, 0.46, -0.50), aim=(-70, 0), look=(0, 20), legs=DOWN)
    a.k(1.08, "out", pel=(0.0, -0.58, 0.34), hip=(0, 46, 0), che=(0, 80, 0), l=(10, 0.42, -0.56), aimL=(0, 90), r=(-50, 0.46, -0.48), aim=(-70, 0), look=(0, 24))
    a.k(1.34, pel=(0.0, -0.56, 0.34), hip=(0, 44, 0), che=(0, 76, 0), l=(10, 0.42, -0.58), aimL=(0, 90), r=(-50, 0.46, -0.50), aim=(-70, 0), look=(0, 10))
    a.k(1.75, pel=(0.0, -0.36, 0.18), hip=(-6, 20, 0), che=(-10, 40, 0), l=(20, 0.44, -0.46), aimL=(6, 40), r=(-76, 0.44, -0.24), aim=(-60, -30), look=(0, 0))
    a.k(2.25, pose=S)
    a.stand = [(0.0, 0.50, 0.32), (0.8, 0.60, 0.46), (1.80, 0.60, 0.30)]
    a.hit(1.00)
    A.append(a)

    # Fury, Shield Wall: she beats the call, the others line up, then all of them go forward together, three times, and the wall comes down
    a = Wall("musou", 2.60, HALINA, tail=0.5)
    a.travel = way(lambda t: 4.4 if 1.0 < t < 2.1 else 0.0, 2.1)
    a.k(0.14, "out", pel=(-0.02, -0.06, -0.04), **off)
    for h in (0.24, 0.46, 0.68):
        a.k(h - 0.005, "in", pel=(0.0, -0.16, 0.03), **on)
        a.k(h + 0.12, "smooth", pel=(-0.02, -0.06, -0.04), **off)
    a.k(0.95, "out", pel=(0.0, 0.0, 0.0), hip=(-8, -8, 0), che=(-14, -20, -2), l=(24, 0.42, -0.24), aimL=(10, 0), r=(-30, 0.20, 0.60), aim=(-8, -92), look=(0, -20))
    a.k(1.10, pel=(0.0, -0.02, 0.0), hip=(-8, -8, 0), che=(-14, -20, -2), l=(24, 0.42, -0.24), aimL=(10, 0), r=(-30, 0.19, 0.61), aim=(-8, -90), look=(0, -20))
    for h in (1.36, 1.64, 1.92):
        a.k(h - 0.12, "out" if h < 1.4 else "smooth", pel=(0.0, -0.24, -0.08), hip=(-4, 10, 0), che=(-2, 20, 0), l=(24, 0.32, -0.16), aimL=(4, 6), r=(-60, 0.36, -0.16), aim=(-20, -80), look=(0, 0))
        a.k(h - 0.005, "in", pel=(0.0, -0.26, 0.24), hip=(-22, 14, 0), che=(-32, 24, -2), l=(4, 0.62, -0.10), aimL=(0, -2), r=(-80, 0.40, -0.20), aim=(-60, -60), look=(0, 0))
    a.k(2.11, "out", pel=(0.0, 0.07, 0.06), hip=(-8, -10, 0), che=(-12, -26, 0), l=(10, 0.20, 0.52), aimL=(0, -22), r=(-42, 0.23, 0.49), aim=(-8, -88), look=(0, 14))
    a.k(2.235, "in", pel=(0.0, -0.44, 0.34), hip=(-6, 20, 0), che=(-8, 44, 0), l=(8, 0.50, -0.30), aimL=(0, 4), r=(-34, 0.44, -0.18), aim=(-6, -80), look=(0, 0))
    a.k(2.32, "out", pel=(0.0, -0.48, 0.34), hip=(-6, 22, 0), che=(-8, 47, 0), l=(8, 0.48, -0.26), aimL=(0, 6), r=(-34, 0.44, -0.18), aim=(-6, -80), look=(0, -2))
    a.k(2.60, pel=(0.0, -0.42, 0.28), hip=(-7, 18, 0), che=(-9, 39, 0), l=(9, 0.47, -0.28), aimL=(0, 5), r=(-38, 0.43, -0.20), aim=(-8, -80), look=(0, -2))
    a.k(3.10, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.55, 0.32), (1.2, 0.80, 0.30), (2.0, 0.90, 0.36), (2.66, 0.60, 0.30)]
    a.hit(0.24, 0.46, 0.68, 1.36, 1.64, 1.92, 2.24)
    A.append(a)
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
    a = Gait("walk", HALINA, (0, 1.7), T=0.96, duty=0.61, stand=(0.0, 0.20), lift=0.075, bob=0.022, sway=0.030, twist=5.0)
    a.k(0.0, pel=(0, -0.045, 0), hip=(0, 2, 0), che=(6, 5, 0), l=(56, 0.40, -0.36), aimL=(34, 2), r=(-70, 0.36, -0.46), aim=(-6, 30))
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

    # no roll with that thing on her arm: low behind the shield, and it takes whatever stands in the way
    a = basics.dodge(HALINA, 0.50)
    a.k(0.08, "out", pel=(0.0, -0.26, 0.10), hip=(-24, 22, 0), che=(-34, 40, -4), l=(8, 0.46, -0.12), aimL=(2, 12), r=(-104, 0.46, -0.30), aim=(-160, 10), look=(0, -6), legs=basics.LEAP)
    a.k(0.22, pel=(0.0, -0.30, 0.12), hip=(-26, 20, 0), che=(-38, 38, -4), l=(6, 0.48, -0.12), aimL=(2, 12), r=(-108, 0.46, -0.30), aim=(-168, 8), look=(0, -6), legs=basics.REACH)
    a.k(0.38, "out", pel=(0.0, -0.38, 0.02), hip=(-22, 12, 0), che=(-30, 24, -2), l=(14, 0.44, -0.20), aimL=(4, 2), r=(-96, 0.44, -0.24), aim=(-120, -20), look=(0, 0))
    a.k(0.72, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.55, 0.28), (0.05, 0.96, 0.28), (0.46, 0.60, 0.30)]
    a.free = [(0.02, 0.24)]
    A.append(a)
    a = basics.dodge(HALINA, 0.50, back=True)
    a.k(0.08, "out", pel=(0.0, -0.22, -0.06), hip=(-20, 12, 0), che=(-26, 26, 0), l=(16, 0.42, -0.14), aimL=(4, 6), r=(-84, 0.42, -0.10), aim=(-40, -90), look=(0, 0))
    a.k(0.21, pel=(0.0, -0.08, -0.06), hip=(-20, 14, 0), che=(-26, 28, 0), l=(14, 0.46, -0.12), aimL=(4, 4), r=(-88, 0.44, -0.06), aim=(-46, -86), look=(0, 0))
    a.k(0.40, "out", pel=(0.0, -0.32, -0.04), hip=(-20, 14, 0), che=(-26, 28, 0), l=(16, 0.42, -0.20), aimL=(4, 6), r=(-84, 0.42, -0.10), aim=(-40, -90), look=(0, 0))
    a.k(0.72, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.55, 0.30), (0.1, 0.62, 0.32), (0.48, 0.60, 0.30)]
    A.append(a)
    for n, yaw in (("hit", 0.0), ("hit_b", 180.0), ("hit_l", 90.0), ("hit_r", -90.0)):
        a = basics.flinch(HALINA, n, 0.45, yaw, 0.9, travel=(1.8, 16.0))
        a.extra.append(("aimL", basics.jolt((18.0, -12.0, 8.0), 0.0, 0.11, 0.42)))
        A.append(a)

    # the shield planted before her, the baton goes up and comes to rest on her shoulder
    a = Wall("victory", 5.2, HALINA, loop=True)
    rest = dict(pel=(0.0, -0.01, 0.0), hip=(-4, -1, 0), che=(-6, -5, 0), look=(4, -8), l=(6, 0.42, -0.78), aimL=(4, -4), r=(-46, 0.30, -0.04), aim=(-10, -140))
    up = dict(pel=(0.0, 0.0, 0.0), hip=(-6, -4, 0), che=(-14, -14, -3), look=(2, -18), l=(6, 0.42, -0.78), aimL=(4, -4), r=(-34, 0.18, 0.62), aim=(-10, -96))
    a.k(0.0, **rest).k(0.55, "smooth", **up).k(1.7, "smooth", **up).k(2.4, "smooth", **rest).k(5.2, **rest)
    a.soft = False
    basics.live(a, 5.2, breath=1.4, look=0.6, sway=0.5, grip=0.2)
    a.stand = [(0.0, 0.10, 0.40)]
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
    base = merge(S, LEGS_NEUTRAL, sh(0.03, -0.27, 0.27, yaw=30, pitch=4), {
        "root": (0, -0.06, 0), "hips": (4, 0, 0), "spine": (14, 0, 0), "chest": (4, 0, 0), "neck": (0, 0, 0), "head": (-16, 0, 0),
        "upperarm_R": (10, 0, -16), "forearm_R": (-70, 0, 0), "weapon@aim": (0, -58, 0)})
    return basics.runs(base, 0.58, 6.3, amp=54, knee=100, arm=34, arms_free=True, sway=("shield@aim", 3.0), twist=8, bob=0.05)


def falls():
    A = basics.falls(S, rise=0.9)
    for a in A:
        a.__class__ = {Fall: Toppled, Rise: Risen}.get(type(a), type(a))
        if a.name in ("knockdown", "knockdown_f"):              # she stays down as long as she always did
            a.length, a.tail = 0.7, a.length + a.tail - 0.7
    return A


def moves():
    return attacks() + others() + runs() + falls()
