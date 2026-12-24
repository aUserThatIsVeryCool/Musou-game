"""A run inside a move: a ram, a rush across no man's land.

footwork.py sets one foot before the other and carries each from here to there; at ten metres a second and more a leg cannot follow such a
path, it trails behind like a plank. Here the feet stand where the steps of the move put them (Move.steps), but in between they go the way
legs run: the heel comes up behind, the knee drives through, the foot reaches out and is already on its way back when it touches the ground."""
import math

import numpy as np

import footwork
from glb import mat_to_quat, quat_to_mat, slerp, v3
from moves import Move, smooth

LEGS = ("thigh_L", "shin_L", "foot_L", "thigh_R", "shin_R", "foot_R")


class Sprint(Move):
    """A Move whose steps (set by hand) are strides between t0 and t1: a.sprint(t0, t1[, lift])."""

    span = None

    def sprint(self, t0, t1, lift=0.40):
        self.span = (t0, t1, lift)
        return self

    def solve(self, sk, times):
        self.footwork = None
        frames = super().solve(sk, times)
        if self.span is None or not getattr(self, "steps", None):
            return frames
        done = footwork.apply(sk, [(dict(L), off) for L, off in frames], self)
        done = strides(sk, frames, done, self, [float(t) for t in times], *self.span)
        self.footwork = False                        # (the feet are where they belong)
        return done


def strides(sk, frames, done, an, times, t0, t1, high):
    plan = an.plan
    k = plan.k
    lim = plan.legs * 0.994
    hip = lambda t: np.array([np.interp(t, plan.t, plan.hip[:, c]) for c in (0, 2)])
    pace = lambda t: (hip(min(t + 0.01, plan.t[-1])) - hip(max(t - 0.01, 0.0))) / (min(t + 0.01, plan.t[-1]) - max(t - 0.01, 0.0))
    swings = {"L": [], "R": []}
    for s, a, b, x, z, *more in an.steps:
        if a >= t0 - 0.05 and b <= t1 + 0.05:
            p, yaw, *_ = plan.at(s, a - 1e-6)
            swings[s].append((a, b, p - hip(a), np.array([x, z]) * k, pace(a), pace(b), yaw, plan.at(s, b + 1e-6)[1]))
    out = []
    for (L0, off0), (L1, off1), t in zip(frames, done, times):
        w = smooth(t, t0, t0 + 0.05) * (1.0 - smooth(t, t1 - 0.05, t1))
        if w <= 0.0:
            out.append((L1, off1))
            continue
        L, off = dict(L1), np.array(off0, float)
        G, P = footwork.legs_only(sk, L, off)
        at = {}
        for s in "LR":
            ball, yaw, lift, pit, air = plan.at(s, t)
            ball = ball - hip(t) + np.array([P["hips"][0], P["hips"][2]])
            sw = next((q for q in swings[s] if q[0] <= t < q[1]), None)
            h = P[f"thigh_{s}"]
            if sw:
                a, b, p0, p1, v0, v1, y0, y1 = sw
                T, u = b - a, (t - a) / (b - a)
                m0, m1 = -v0 * T * 0.62, -v1 * T * 0.55
                ln = lambda m: m * min(1.0, 2.0 * k / max(float(np.linalg.norm(m)), 1e-6))
                m0, m1 = ln(m0), ln(m1)
                u2, u3 = u * u, u * u * u
                rel = (2 * u3 - 3 * u2 + 1) * p0 + (u3 - 2 * u2 + u) * m0 + (3 * u2 - 2 * u3) * p1 + (u3 - u2) * m1
                ball = rel + np.array([P["hips"][0], P["hips"][2]])
                lift = high * k * min(1.0, 0.35 + T / 0.40) * math.sin(math.pi * u ** 0.80) ** 1.15
                pit = 42.0 + 38.0 * math.sin(math.pi * min(1.0, u * 1.9)) if u < 0.30 else 78.0 * (1.0 - smooth(u, 0.30, 0.86)) - 9.0 * smooth(u, 0.70, 1.0)
                yaw = y0 + footwork.wrap(y1 - y0) * u
            else:
                back = -float((ball - np.array([h[0], h[2]])) @ np.array([math.sin(math.radians(yaw)), math.cos(math.radians(yaw))])) / k
                pit = max(pit, 44.0 * smooth(back, 0.05, 0.50))
            a, R = footwork.ankle_at(sk, k, ball, yaw, lift, pit, s)
            if not sw:
                for q in np.arange(max(pit, 0.0), 66.0, 2.0):
                    a, R = footwork.ankle_at(sk, k, ball, yaw, lift, q, s)
                    if np.linalg.norm(a - h) <= lim or ball[1] > h[2] + 0.1 * k:
                        break
            at[s] = (a, R, yaw)
        # the hips come down to the foot on the ground if they must
        drop = 0.0
        for s, (a, R, yaw) in at.items():
            d = a - P[f"thigh_{s}"]
            if a[1] < 0.24 * k and np.linalg.norm(d) > lim and not any(q[0] <= t < q[1] for q in swings[s]):
                flat = math.hypot(d[0], d[2])
                drop = max(drop, min(0.08 * k, -d[1] - math.sqrt(max(lim * lim - flat * flat, 0.04))))
        off = off - v3(0, max(0.0, drop), 0)
        G, P = footwork.legs_only(sk, L, off)
        hy = footwork.yaw_of(G["hips"])
        for s, (a, R, yaw) in at.items():
            d = a - P[f"thigh_{s}"]
            far = float(np.linalg.norm(d))
            if far > lim:
                a = P[f"thigh_{s}"] + d * (lim / far)
            q = math.radians(0.6 * hy + (5.0 if s == "L" else -5.0))
            footwork.bend(sk, L, G, P, s, a, R, v3(math.sin(q), 0.18, math.cos(q)), 1.0)
        if w < 1.0:
            for b in LEGS:
                L[b] = quat_to_mat(slerp(mat_to_quat(L1[b]), mat_to_quat(L[b]), w))
            off = np.asarray(off1, float) * (1 - w) + off * w
        out.append((L, off))
    return footwork.above(sk, out, plan)
