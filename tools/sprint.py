"""A run inside a move: a ram, a rush across no man's land.

footwork.py sets one foot before the other and carries each from here to there; at ten metres a second and more a leg cannot follow such a
path, it trails behind like a plank. Here the feet stand where the steps of the move put them (Move.steps), but in between they go the way
legs run: the heel comes up behind, the knee drives through, the foot reaches out and is already on its way back when it touches the ground.

Two entries more a step may have. An eighth: how many metres to the left (+) or to the right of the straight way it goes, round the other leg,
for a turn that is stepped and not spun on one foot (it turns with the body meanwhile). A ninth: True for the steps back into the stance, whose
x and z are seen from where the pelvis is at the end of the clip and not from where it is when the foot comes down.

Spins on one foot are still planned by footwork.py; Sprint.high says how high the foot comes that goes round (metres), and steps set by hand
may lead into such a spin and out of it again."""
import math

import numpy as np

import footwork
from glb import mat_to_quat, normalize, quat_to_mat, slerp, v3
from moves import Move, smooth

LEGS = ("thigh_L", "shin_L", "foot_L", "thigh_R", "shin_R", "foot_R")


class Round(footwork.Plan):
    """The plan of the feet, with steps that go round the other leg, and spins between steps set by hand."""

    def _by_hand(self, i, at, rows):
        spins = self._spins() if getattr(self.an, "high", None) else ()
        now = next((q for q in spins if q[0] - 1 <= i <= q[1] + 1), None)
        if now:
            return self._spin(i, now, at)
        nxt = next((q[0] - 1 for q in spins if q[0] - 1 > i), self.n)
        rows = [r for r in rows if int(round(r[2] / self.dt)) <= nxt]
        plain = []
        for r in rows:
            d = (self.hip[-1] - self.hip[min(int(round(r[2] / self.dt)), self.n - 1)]) / self.k if len(r) > 8 and r[8] else (0.0, 0.0, 0.0)
            plain.append((r[0], r[1], r[2], r[3] + d[0], r[4] + d[2]) + tuple(r[5:7]))
        b = super()._by_hand(i, at, plain)
        for r in rows:
            t0, t1 = int(round(r[1] / self.dt)), int(round(r[2] / self.dt))
            if len(r) < 8 or not r[7] or t0 < max(i, 1) or t1 >= b:
                continue
            f = self.feet[r[0]]
            y0, y1 = footwork.wrap(f.yaw[t0 - 1] - self.yaw[t0 - 1]), footwork.wrap(f.yaw[t1] - self.yaw[t1])
            for q in range(t0, t1):
                e = smooth((q - t0) / (t1 - t0))
                f.pos[q, 0] += r[7] * self.k * math.sin(math.pi * e)
                f.yaw[q] = self.yaw[q] + y0 + (y1 - y0) * e
        return min(b, nxt)

    def _spin(self, i, spin, at):
        end = super()._spin(i, spin, at)
        go = self.feet["R" if spin[2] > 0 else "L"]
        go.lift[i:end] *= (getattr(self.an, "high", None) or 0.06) / 0.06
        return end


class Sprint(Move):
    """A Move whose steps (set by hand) are strides between t0 and t1: a.sprint(t0, t1[, lift])."""

    span = high = None

    def sprint(self, t0, t1, lift=0.40):
        self.span = (t0, t1, lift)
        return self

    def solve(self, sk, times):
        self.footwork = None
        return self.tread(sk, super().solve(sk, times), times)

    def tread(self, sk, frames, times):
        """The legs for the steps of the move, if they are more than footwork.py can do by itself."""
        rows = getattr(self, "steps", None) or ()
        if not (rows and self.span) and not self.high and not any(len(r) > 7 for r in rows):
            return frames
        plain, footwork.Plan = footwork.Plan, Round
        try:
            done = footwork.apply(sk, [(dict(L), off) for L, off in frames], self)
        finally:
            footwork.Plan = plain
        if rows and self.span:
            done = strides(sk, frames, done, self, [float(t) for t in times], *self.span)
        self.footwork = False                        # (the feet are where they belong)
        return above_ground(sk, done, times, getattr(self, "free", None) or ())


def above_ground(sk, frames, times, free=()):
    """New frames in which no foot goes through the floor, whatever the rest of him does (a roll, a fall on one's own shield); where the legs are
    free (from, to) it does not drag over it either."""
    k, out = float(sk.gpos["head"][1]) / 1.57, []
    for (L, off), t in zip(frames, times):
        L, t = dict(L), float(t)
        room = max([0.0] + [0.025 * k * smooth(t, q[0], q[0] + 0.04) * (1.0 - smooth(t, q[1] - 0.04, q[1])) for q in free])
        for s in "LR":
            G, P = footwork.legs_only(sk, L, off)
            foot = f"foot_{s}"
            low = min(float((P[foot] + G[foot] @ v3(0, -float(sk.gpos[foot][1]), z * k))[1]) for z in (footwork.HEEL, footwork.TOE))
            if low < room - 0.004:
                knee = P[f"shin_{s}"] - 0.5 * (P[f"thigh_{s}"] + P[foot])
                footwork.bend(sk, L, G, P, s, P[foot] + v3(0, room - low, 0), G[foot], normalize(knee) if np.linalg.norm(knee) > 0.02 else G["hips"][:, 2], 1.0)
        out.append((L, off))
    return out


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
