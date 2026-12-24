"""August Brand's moves with the long fire axe and the hose (keyed as described in moves.py and haft.py).

Thirty years with the axe: no stroke more than it needs. The right hand slides up to the head to lift it, the knees and the back do the
work, and when the blade is in the wood he levers it out again. With the water on he stands broad and leans into it, because the hose
pushes back.

The nozzle hangs at his tank, behind the left shoulder. take() and put() are the moments when it goes into his left hand and back into
its clips: then the hand is there to the finger's breadth."""
import math

import numpy as np

import basics
import glb
import haft
from gen_august import HAFT, STANCE
from gen_characters import LEGS_NEUTRAL, merge
from glb import align, mat_to_quat, normalize, quat_to_mat, rot_x, slerp, v3
from haft import Haft, HaftGait, Tool
from moves import Style, _Arm, _pose, smooth

S = STANCE
AXE = Style(S, hold=HAFT, follow=(0.62, 0.42), weight=0.95, edge=-1, tip=0.80, lead=(0.048, 0.028))
PICK = Style(S, hold=HAFT, follow=(0.62, 0.42), weight=0.95, edge=1, tip=0.80, lead=(0.048, 0.028))        # the other end leads
CALM = Style(S, hold=HAFT, follow=(0.62, 0.42), weight=0.95, lead=(0.048, 0.028))
HOSE = Style(S, hold=HAFT, follow=(0.62, 0.42), weight=0.95, lead=(0.045, 0.025), second="weapon_L")
AXE.tool = PICK.tool = CALM.tool = HOSE.tool = Tool(0.80, (0.018, 0.215, 0.11), -0.435, 0.024, bite=0.09)

H, END = -0.37, -0.10            # where the left hand holds on, and where the right one is when the axe flies
TUCK = {"thigh_L": (-78, 0, 12), "shin_L": (100, 0, 0), "foot_L": (20, 0, 0), "thigh_R": (-30, 0, -10), "shin_R": (94, 0, 0), "foot_R": (26, 0, 0)}
ARCH = {"thigh_L": (8, 0, 10), "shin_L": (80, 0, 0), "foot_L": (34, 0, 0), "thigh_R": (24, 0, -10), "shin_R": (88, 0, 0), "foot_R": (36, 0, 0)}
# a leap flat over the ground: the push-off far behind him, then the other foot reaching for a hold
FLING = {"thigh_L": (-94, -12, 6), "shin_L": (78, 0, 0), "foot_L": (6, 0, 0), "thigh_R": (12, -10, -8), "shin_R": (20, 0, 0), "foot_R": (44, 0, 0)}
CATCH = {"thigh_L": (-98, -12, 6), "shin_L": (44, 0, 0), "foot_L": (-8, 0, 0), "thigh_R": (8, -10, -8), "shin_R": (48, 0, 0), "foot_R": (38, 0, 0)}
DOWN = {"thigh_L": (-78, 0, 12), "shin_L": (88, 0, 0), "foot_L": (-8, 0, 0), "thigh_R": (-8, 0, -12), "shin_R": (74, 0, 0), "foot_R": (-20, 0, 0)}
# the axe as it lies on his shoulder, in both ways of writing it: over the shoulder (from in front of him) and round behind him
OVER, ROUND = dict(pose=S, aim=(-28, -148, 90)), dict(pose=S, aim=(-208, -32, -90))
BITE = dict(earth=(1, -0.06))    # the blade is in the ground


class Reach(Haft):
    """A move in which his left hand goes over the shoulder to the nozzle at the tank. Up there the arm turns joint by joint from one
    attitude to the next, always the same ones (the tank moves with his chest): worked out from the place of the hand it would roll over
    on the way, for an elbow that is straight above the shoulder has no side of its own."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.there = []                                 # (from, until, before, after): the hand is at the nozzle; how long it takes to get there and back
        self.shakes = lambda t: 0.0                     # by how many degrees he shakes the nozzle

    def _way(self, t):
        """How much the arm is led over the shoulder, and how far the hand is from there to the nozzle (0 .. 1)."""
        w = u = 0.0
        for t0, t1, b, a in self.there:
            x = 1.0 + (t - t0 + 0.006) / b if t < t0 else 1.0 - (t - t1 - 0.006) / a if t > t1 else 1.0
            w, u = max(w, smooth(x, 0.0, 0.62)), max(u, smooth(x, 0.32, 1.0))
        return w, u

    def firm(self, t):
        return self._way(t)[0]

    def solve(self, sk, times):
        frames, over, at = super().solve(sk, times), *_attitudes(sk)
        bones = [b for b in at if b != "weapon_L" or self.style.second]
        mix = lambda A, B, w: quat_to_mat(slerp(mat_to_quat(A), mat_to_quat(B), w))
        out = []
        for (L, off), t in zip(frames, times):
            w, u = self._way(float(t))
            if w > 0.0:
                L = {**L, **{b: mix(L[b], mix(over[b], at[b], u), w) for b in bones}}
                q = float(self.shakes(float(t)))
                if q:
                    L["nozzle"], L["forearm_L"] = rot_x(math.radians(q)), L["forearm_L"] @ rot_x(math.radians(0.6 * q))
            out.append((L, off))
        return out


def _attitudes(sk):
    """The left arm with the hand above the shoulder, and with the hand at the nozzle (and how that lies in the hand)."""
    k = float(sk.gpos["head"][1]) / 1.57
    out = []
    for up, way, tilt in ((v3(0.06, 0.22, 0.10), (0.8, 0.4, 0.6), -80), (v3(0, 0, 0), (0.6, 1.0, 0.45), -90)):
        L, zero = {b: np.eye(3) for b in sk.names}, v3(0, 0, 0)
        G, P = _pose(sk, L, zero)
        N, M = sk.gpos["nozzle"] + up * k, rot_x(math.radians(tilt))
        target = N.copy()
        for _ in range(5):
            Q = dict(L)
            _Arm(sk)(Q, G, P, "L", target, ("shaft", M[:, 2], False), v3(way))
            GQ, PQ = _pose(sk, Q, zero)
            target = target + N - PQ["weapon_L"]
        # the elbow is a hinge: the upper arm is turned about itself so that the forearm only bends at it
        a, b = sk.local("forearm_L"), sk.local("hand_L")
        u, f = normalize(PQ["forearm_L"] - PQ["upperarm_L"]), normalize(PQ["hand_L"] - PQ["forearm_L"])
        z = normalize(f - u * float(f @ u))
        A = np.column_stack([np.cross(-u, z), -u, z]) @ align(v3(0, -1, 0), normalize(a)).T
        B = align(A @ normalize(b), f) @ A
        out.append({"upperarm_L": A, "forearm_L": A.T @ B, "hand_L": B.T @ GQ["hand_L"], "weapon_L": GQ["hand_L"].T @ M})
    over, at = out
    over = {**at, "upperarm_L": over["upperarm_L"], "forearm_L": over["forearm_L"]}
    for q in (over, at):                                # half of the turn of the hand happens in the forearm
        H = q["hand_L"]
        half = glb._rot(normalize(sk.local("hand_L")), 0.5 * math.atan2(H[2, 0] - H[0, 2], H[0, 0] + H[2, 2]))
        q["forearm_L"], q["hand_L"] = q["forearm_L"] @ half, half.T @ H
    return over, at


class Hose(Reach):
    """A move with the nozzle in his left hand."""

    def __init__(self, name, length, tail=0.0, loop=False, held=False):
        super().__init__(name, length, HOSE, loop=loop, tail=tail)
        self.hand = [(0.0, held)]                       # when the nozzle is in it

    def take(self, t, after=0.17):
        self.k(t * 0.6, openL=0.6).k(t, openL=0.35).k(t + 0.05, openL=0.0)
        self.hand.append((t, True))
        self.there.append((t, t, t, after))
        return self

    def put(self, t, before=0.17, after=0.17):
        self.k(t, openL=0.0).k(t + 0.05, openL=0.55).k(t + after, openL=0.5)
        self.hand.append((t, False))
        self.there.append((t, t, before, after))
        return self

    def holds(self, t):
        return next(on for q, on in reversed(self.hand) if t >= q - 1e-6)

    def solve(self, sk, times):
        frames, still = super().solve(sk, times), _attitudes(sk)[1]["weapon_L"]
        for (L, _), t in zip(frames, times):
            if not self.holds(float(t)):                # nobody sees it: it keeps still in the hand (glb.steady_arms would turn the hand after it)
                L["weapon_L"] = still
        return frames

    def scaled(self, times):
        out = super().scaled(times)
        held = [self.holds(float(t)) for t in times]
        out["scale:weapon_L"] = [[1.0 if h else 0.001] * 3 for h in held]
        out["scale:nozzle"] = [[0.001 if h else 1.0] * 3 for h in held]
        return out


def shoulder(a, t, end, how=OVER):
    """The axe comes to rest on his shoulder at t."""
    a.k(t, **how).k(end, **how)
    j = basics.jolt
    a.extra += [("pel", j((0.0, -0.016, 0.0), t - 0.02, t + 0.05, end)), ("che", j((0.0, 2.5, -1.5), t - 0.02, t + 0.05, end)),
                ("r", j((0.0, 0.0, -0.012), t - 0.02, t + 0.04, end)), ("aim", j((0.0, -4.0, 0.0), t + 0.02, t + 0.07, end))]


def from_front(a, t, end):
    """The blade sits in the ground in front of him: he levers it loose with one jerk at the haft (from t on), and takes it up."""
    a.k(t, "out", pel=(0.0, -0.17, -0.05), hip=(-4, 9, 0), che=(-8, 13, -1), look=(0, 0), r=(-4, 0.50, -0.20), aim=(-6, 42, 0), on=(1, H), grip=END, **BITE)
    a.k(t + 0.13, pel=(-0.01, -0.13, -0.05), hip=(-12, 6, 0), che=(-20, 8, -2), look=(0, 0), r=(-22, 0.46, -0.12), aim=(-34, -30, 20), on=(1, H), grip=0.26)
    shoulder(a, end - 0.12, end)


def attacks():
    A = []

    # 1  a felling cut: off the right shoulder, down across to the left
    a = Haft("atk1", 0.66, AXE, tail=0.44)
    a.k(0.0, **ROUND)
    a.k(0.115, pel=(-0.04, -0.13, -0.11), hip=(-32, 1, -2), che=(-55, -5, -6), r=(-64, 0.38, 0.13), aim=(-142, -46, 66), on=(1, H), grip=0.14)
    a.k(0.236, "in", pel=(0.01, -0.19, 0.10), hip=(16, 8, 2), che=(4, 20, 2), r=(-6, 0.60, -0.16), aim=(-12, 12, 62), on=(1, H), grip=END)
    a.k(0.300, "lin", pel=(0.03, -0.23, 0.14), hip=(33, 8, 3), che=(42, 21, 4), r=(40, 0.58, -0.36), aim=(68, 32, 62), on=(1, H))
    a.k(0.410, "out", pel=(-0.02, -0.23, 0.09), hip=(41, 6, 0), che=(56, 14, -3), r=(60, 0.54, -0.44), aim=(108, 40, 72), on=(1, H))
    a.k(0.66, pel=(-0.01, -0.17, 0.05), hip=(30, 5, 0), che=(42, 12, 0), r=(56, 0.47, -0.42), aim=(102, 42, 80), on=(1, H))
    a.k(0.85, pel=(0.0, -0.14, -0.02), hip=(0, 6, 0), che=(2, 10, 0), r=(6, 0.43, -0.12), aim=(26, -40, 90), on=(1, H), grip=0.18)
    shoulder(a, 1.00, 1.10)
    a.front = [(0.0, "="), (0.05, "R"), (0.74, "=")]
    a.stand = [(0.0, 0.50, 0.32), (0.1, 0.56, 0.38), (0.82, 0.46, 0.30)]
    a.hit(0.24)
    A.append(a)

    # 2  and flat back again, from the hips
    a = Haft("atk2", 0.64, AXE, tail=0.42)
    a.k(0.10, pel=(0.05, -0.20, -0.05), hip=(42, 6, 2), che=(62, 11, 5), r=(68, 0.48, -0.26), aim=(136, 8, -90), on=(1, H))
    a.k(0.236, "in", pel=(-0.01, -0.19, 0.11), hip=(4, 6, 0), che=(6, 13, 0), r=(14, 0.60, -0.16), aim=(12, 5, -90), on=(1, H))
    a.k(0.300, "lin", pel=(-0.02, -0.17, 0.13), hip=(-26, 3, -2), che=(-38, 7, -2), r=(-40, 0.60, -0.06), aim=(-72, -2, -90), on=(1, H))
    a.k(0.410, "out", pel=(0.03, -0.16, 0.07), hip=(-37, 1, 0), che=(-56, 1, 4), r=(-62, 0.54, 0.0), aim=(-114, -8, -90), on=(1, H))
    a.k(0.64, pel=(0.01, -0.11, 0.03), hip=(-32, 0, 0), che=(-48, -1, 2), r=(-64, 0.42, 0.10), aim=(-138, -34, -90), on=(1, H), grip=0.0)
    shoulder(a, 0.94, 1.06, ROUND)
    a.front = [(0.0, "="), (0.04, "L")]
    a.stand = [(0.0, 0.54, 0.38), (0.72, 0.46, 0.30)]
    a.hit(0.24)
    A.append(a)

    # 3  the woodcutter: the right hand up at the head to lift it, down the haft while it falls, the knees give, the blade stays in
    a = Haft("atk3", 0.82, AXE, tail=0.46)
    a.k(0.10, pel=(-0.03, -0.15, -0.04), hip=(-16, 6, 0), che=(-26, 9, -3), r=(-36, 0.42, -0.02), aim=(-54, -58, 20), on=(1, H), grip=0.38)
    a.k(0.24, "out", pel=(0.0, 0.0, -0.07), hip=(-6, -9, 0), che=(-8, -21, 0), look=(0, 10), r=(-14, 0.14, 0.42), aim=(-6, -138, 0), on=(1, H), grip=0.42)
    a.k(0.363, "in", pel=(0.0, -0.31, 0.16), hip=(2, 22, 0), che=(2, 42, 0), look=(0, 4), r=(-4, 0.57, -0.38), aim=(0, 26, 0), on=(1, H), grip=END, **BITE)
    a.k(0.43, "out", pel=(0.0, -0.36, 0.15), hip=(2, 24, 0), che=(2, 46, 0), look=(0, 6), r=(-4, 0.55, -0.40), aim=(0, 24, 0), on=(1, H), **BITE)
    a.k(0.82, pel=(0.0, -0.27, 0.08), hip=(0, 17, 0), che=(0, 33, 0), look=(0, 2), r=(-5, 0.53, -0.34), aim=(-1, 30, 0), on=(1, H), **BITE)
    from_front(a, 0.93, 1.28)
    a.stuck = [(0.37, 0.95)]
    a.front = [(0.0, "="), (0.14, "R"), (0.94, "=")]
    a.stand = [(0.0, 0.46, 0.32), (0.2, 0.62, 0.42), (0.96, 0.46, 0.30)]
    a.hit(0.37)
    A.append(a)

    # 4  out of the ground with it, and the pick, from below, under whatever they wear: hooked, and up
    a = Haft("atk4", 0.78, PICK, tail=0.40)
    a.k(0.125, pel=(0.04, -0.33, -0.07), hip=(26, 14, 2), che=(40, 32, 4), look=(0, 0), r=(42, 0.52, -0.52), aim=(80, 36, 20), on=(1, H), grip=0.0)
    a.k(0.292, "in", pel=(0.0, -0.17, 0.12), hip=(4, 4, 0), che=(6, 10, 0), look=(0, -2), r=(8, 0.62, -0.26), aim=(6, 10, 0), on=(1, H), grip=END)
    a.k(0.355, "lin", pel=(-0.01, 0.0, 0.14), hip=(-14, -5, 0), che=(-18, -9, -2), look=(0, -8), r=(-10, 0.50, 0.26), aim=(-14, -70, 0), on=(1, H))
    a.k(0.465, "out", pel=(0.0, 0.02, 0.08), hip=(-20, -9, 0), che=(-26, -18, 0), look=(0, -12), r=(-26, 0.30, 0.46), aim=(-26, -118, 0), on=(1, H))
    a.k(0.78, pel=(0.0, -0.08, 0.02), hip=(-16, -2, 0), che=(-24, -6, -1), look=(0, -3), r=(-46, 0.30, 0.28), aim=(-30, -138, 40), on=(1, H), grip=0.0)
    shoulder(a, 1.06, 1.18)
    a.front = [(0.0, "="), (0.10, "L")]
    a.stand = [(0.0, 0.58, 0.40), (0.86, 0.46, 0.30)]
    a.hit(0.30)
    A.append(a)

    # 5  twice round: with both hands to begin with, then at the full length of one arm
    a = Haft("atk5", 1.0, AXE, tail=0.46)
    a.k(0.11, pel=(0.01, -0.20, -0.03), hip=(-42, 3, 0), che=(-60, 5, 0), r=(-66, 0.48, -0.16), aim=(-120, 2, 90), on=(1, H), grip=0.0, turn=0)
    a.k(0.24, "in", pel=(0.0, -0.20, -0.02), hip=(-2, -2, 2), che=(-8, 0, 4), r=(6, 0.60, -0.16), aim=(-16, 5, 90), on=(1, H), grip=END, turn=96)
    a.k(0.40, "lin", pel=(0.0, -0.18, -0.02), hip=(4, -3, 2), che=(-4, -4, 4), r=(-2, 0.62, -0.13), aim=(-10, 3, 90), on=(0, H), grip=END, l=(80, 0.52, -0.12), openL=0.6, turn=300)
    a.k(0.62, "lin", pel=(0.0, -0.18, -0.02), hip=(4, -3, 2), che=(-4, -4, 4), r=(0, 0.63, -0.12), aim=(-4, 3, 90), on=(0, H), l=(98, 0.56, -0.06), openL=0.6, turn=610)
    a.k(0.74, "out", pel=(0.02, -0.25, 0.0), hip=(24, 2, 2), che=(28, 5, 3), r=(26, 0.60, -0.24), aim=(42, 12, 86), on=(0.4, H), l=(96, 0.44, -0.24), turn=712)
    a.k(0.86, "out", pel=(-0.02, -0.25, 0.03), hip=(38, 4, 0), che=(52, 10, -3), r=(56, 0.54, -0.36), aim=(100, 28, 80), on=(1, H), turn=720)
    a.k(1.00, pel=(0.0, -0.20, 0.04), hip=(34, 4, 0), che=(46, 11, 0), r=(58, 0.49, -0.38), aim=(104, 34, 84), on=(1, H), turn=720)
    a.k(1.20, pel=(0.0, -0.15, -0.02), hip=(0, 6, 0), che=(2, 10, 0), r=(6, 0.43, -0.12), aim=(26, -40, 90), on=(1, H), grip=0.18, turn=720)
    shoulder(a, 1.35, 1.46)
    a.stand = [(0.0, 0.48, 0.42), (0.7, 0.44, 0.62), (1.10, 0.46, 0.30)]
    a.hit(0.32, 0.58)
    A.append(a)

    # 6  Break the Door: a hop and the boot, flat, with all his weight; then the axe through what is left of it
    a = Haft("atk6", 1.12, AXE, tail=0.46)
    a.travel = lambda t: (0.0, 7.5 * min(t, 0.24) + 6.0 * min(max(t - 0.40, 0.0), 0.26))         # (AugustKit.control)
    port = dict(on=(1, H), grip=0.22)
    a.k(0.05, pel=(0.0, -0.15, 0.04), hip=(-8, 4, 0), che=(-6, 14, 0), look=(0, 4), r=(-16, 0.40, -0.18), aim=(-50, -10, 30), **port)
    a.k(0.125, "in", pel=(0.0, 0.16, 0.02), hip=(-12, -10, 0), che=(-12, 0, 0), look=(0, 4), r=(-26, 0.36, -0.10), aim=(-66, -44, 40), **port,
        legs={"thigh_L": (-100, 0, 6), "shin_L": (106, 0, 0), "foot_L": (-10, 0, 0), "thigh_R": (14, 0, -8), "shin_R": (34, 0, 0), "foot_R": (40, 0, 0)})
    a.k(0.212, "in", pel=(0.0, 0.24, 0.12), hip=(-18, -24, 0), che=(-16, -20, 0), look=(0, 8), r=(-34, 0.38, -0.12), aim=(-70, -40, 40), **port,
        legs={"thigh_L": (-72, 8, 2), "shin_L": (4, 0, 0), "foot_L": (-14, 0, 0), "thigh_R": (10, 0, -8), "shin_R": (84, 0, 0), "foot_R": (30, 0, 0)})
    a.k(0.262, "out", pel=(0.0, 0.20, 0.10), hip=(-18, -20, 0), che=(-14, -14, 0), look=(0, 6), r=(-34, 0.38, -0.14), aim=(-70, -40, 40), **port,
        legs={"thigh_L": (-60, 8, 2), "shin_L": (30, 0, 0), "foot_L": (-10, 0, 0), "thigh_R": (-6, 0, -8), "shin_R": (52, 0, 0), "foot_R": (6, 0, 0)})
    a.k(0.36, pel=(0.0, -0.17, 0.02), hip=(-10, 6, 0), che=(-18, 12, 0), look=(0, 2), r=(-34, 0.42, -0.08), aim=(-52, -58, 20), on=(1, H), grip=0.36)
    a.k(0.53, "out", pel=(0.0, -0.02, -0.03), hip=(-6, -10, 0), che=(-8, -23, 0), look=(0, 12), r=(-14, 0.13, 0.43), aim=(-6, -144, 0), on=(1, H), grip=0.42)
    a.k(0.664, "in", pel=(0.0, -0.35, 0.28), hip=(2, 23, 0), che=(2, 46, 0), look=(0, 4), r=(-4, 0.58, -0.38), aim=(0, 24, 0), on=(1, H), grip=END, **BITE)
    a.k(0.735, "out", pel=(0.0, -0.42, 0.28), hip=(2, 26, 0), che=(2, 51, 0), look=(0, 8), r=(-4, 0.55, -0.40), aim=(0, 22, 0), on=(1, H), **BITE)
    a.k(1.12, pel=(0.0, -0.28, 0.14), hip=(0, 17, 0), che=(0, 34, 0), look=(0, 0), r=(-5, 0.53, -0.34), aim=(-1, 30, 0), on=(1, H), **BITE)
    from_front(a, 1.23, 1.58)
    a.stuck = [(0.68, 1.25)]
    a.front = [(0.0, "R"), (0.14, "L"), (0.46, "R"), (1.24, "=")]
    a.stand = [(0.0, 0.56, 0.30), (0.14, 0.50, 0.34), (0.48, 0.80, 0.42), (1.26, 0.46, 0.30)]
    a.hit(0.22, 0.67)
    A.append(a)

    # 7  Through the Roof: a leap, and all of him behind the blade; he comes down on one knee
    a = Haft("atk7", 1.34, AXE, tail=0.48)
    a.k(0.0, **ROUND)
    a.k(0.15, pel=(-0.04, -0.37, -0.04), hip=(-26, 18, -2), che=(-42, 36, -5), look=(0, -6), r=(-60, 0.44, -0.44), aim=(-128, 16, 60), on=(1, H), grip=0.10)
    a.k(0.27, "in", pel=(0.0, 0.10, 0.10), hip=(-14, 6, 0), che=(-20, 6, -2), look=(0, 0), r=(-24, 0.44, 0.08), aim=(-42, -64, 20), on=(1, H), grip=0.32)
    a.k(0.44, "out", pel=(0.0, 0.84, 0.22), hip=(-6, -12, 0), che=(-10, -28, 0), look=(0, 22), r=(-16, 0.08, 0.46), aim=(-6, -164, 0), on=(1, H), grip=0.30, legs=TUCK)
    a.k(0.58, pel=(0.0, 0.92, 0.32), hip=(-6, -20, 0), che=(-10, -38, 0), look=(0, 32), r=(-16, 0.02, 0.48), aim=(-6, -180, 0), on=(1, H), grip=0.26, legs=ARCH)
    a.k(0.736, "in", pel=(0.0, -0.40, 0.44), hip=(2, 23, 0), che=(2, 50, 0), look=(0, 6), r=(-4, 0.58, -0.38), aim=(0, 22, 0), on=(1, H), grip=END, legs=DOWN, **BITE)
    a.k(0.81, "out", pel=(0.0, -0.53, 0.44), hip=(2, 28, 0), che=(2, 58, 0), look=(0, 13), r=(-4, 0.54, -0.40), aim=(0, 20, 0), on=(1, H), **BITE)
    a.k(1.34, pel=(0.0, -0.37, 0.24), hip=(0, 20, 0), che=(0, 42, 0), look=(0, 0), r=(-5, 0.53, -0.36), aim=(-1, 28, 0), on=(1, H), **BITE)
    from_front(a, 1.46, 1.82)
    a.stuck = [(0.75, 1.48)]
    a.front = [(0.0, "="), (0.3, "L"), (1.46, "=")]
    a.stand = [(0.0, 0.60, 0.38), (0.45, 0.82, 0.46), (1.48, 0.46, 0.30)]
    a.hit(0.74)
    A.append(a)
    return A


def charges():
    A = []

    # C1  Fire Axe: low behind him, slowly; dragged through the dirt, and up through whatever they hold in front of them
    a = Haft("charge1", 1.14, AXE, tail=0.46)
    a.k(0.0, **ROUND)
    a.k(0.27, pel=(-0.06, -0.31, -0.13), hip=(-40, 12, -4), che=(-64, 28, -9), look=(0, 0), r=(-76, 0.48, -0.46), aim=(-154, 30, 150), on=(1, H), grip=0.0, earth=(1, 0.0))
    a.k(0.37, pel=(-0.07, -0.34, -0.16), hip=(-43, 13, -4), che=(-69, 31, -10), look=(0, 0), r=(-80, 0.48, -0.48), aim=(-160, 30, 160), on=(1, H), grip=-0.04, earth=(1, 0.0))
    a.k(0.455, "in", pel=(0.0, -0.31, 0.06), hip=(-6, 13, 0), che=(-18, 28, -2), look=(0, -2), r=(-26, 0.61, -0.46), aim=(-46, 34, 180), on=(1, H), grip=END, earth=(1, 0.0))
    a.k(0.518, "lin", pel=(0.0, -0.18, 0.15), hip=(8, 3, 0), che=(6, 9, 1), look=(0, -6), r=(0, 0.62, -0.22), aim=(0, 0, 180), on=(1, H))
    a.k(0.588, "lin", pel=(0.01, 0.04, 0.18), hip=(14, -8, 0), che=(16, -14, 2), look=(0, -12), r=(8, 0.46, 0.38), aim=(8, -86, 180), on=(1, H))
    a.k(0.69, "out", pel=(0.01, 0.08, 0.14), hip=(13, -12, 0), che=(16, -24, 2), look=(0, -16), r=(4, 0.26, 0.50), aim=(8, -126, 180), on=(1, H))
    a.k(0.84, pel=(0.0, 0.0, 0.10), hip=(6, -7, 0), che=(6, -18, 0), look=(0, -10), r=(-8, 0.24, 0.44), aim=(2, -136, 170), on=(1, H))
    a.k(1.14, pel=(0.0, -0.10, 0.03), hip=(-10, -1, 0), che=(-14, -5, 0), look=(0, -2), r=(-34, 0.28, 0.30), aim=(-14, -142, 130), on=(1, H), grip=0.0)
    shoulder(a, 1.46, 1.60)
    a.front = [(0.0, "="), (0.36, "R"), (1.22, "=")]
    a.stand = [(0.0, 0.66, 0.42), (0.40, 0.64, 0.38), (1.24, 0.46, 0.30)]
    a.hit(0.52)
    A.append(a)

    # C2  Water Cannon: across the whole front from right to left; the water shoves him, he leans into it and goes over from one leg to the
    # other. The axe slides off his shoulder and hangs from the right hand
    a = Hose("charge2", 1.62, tail=0.34)
    side = dict(r=(-98, 0.44, -0.50), aim=(-26, 44, 60), on=(0, H), grip=0.44)
    a.take(0.14).k(0.14, pel=(0.0, -0.10, -0.02), hip=(-12, 0, 0), che=(-16, -3, 0), look=(-10, 0))
    a.k(0.32, "out", pel=(-0.10, -0.24, 0.04), hip=(-26, 6, 0), che=(-44, 12, -4), look=(-44, 0), l=(-36, 0.50, -0.24), aimL=(-58, 5, 0), openL=0.0, r=(-118, 0.44, -0.48), aim=(-56, 40, 60), on=(0, H), grip=0.44)
    a.k(0.40, pel=(-0.11, -0.24, 0.05), hip=(-28, 6, 0), che=(-46, 13, -4), look=(-46, 0), l=(-40, 0.50, -0.24), aimL=(-62, 4, 0), r=(-120, 0.44, -0.48), aim=(-58, 40, 60))
    a.k(0.76, pel=(0.0, -0.26, 0.07), hip=(4, 9, 0), che=(-4, 18, 0), look=(0, 2), l=(14, 0.52, -0.26), aimL=(4, 5, 0), r=(-92, 0.44, -0.50), aim=(-16, 46, 60))
    a.k(1.14, pel=(0.11, -0.24, 0.04), hip=(34, 7, 0), che=(40, 14, 4), look=(52, 0), l=(62, 0.53, -0.22), aimL=(64, 4, 0), r=(-60, 0.46, -0.50), aim=(24, 44, 60))
    a.k(1.27, "out", pel=(0.08, -0.18, 0.0), hip=(30, 4, 0), che=(34, 6, 3), look=(40, 6), l=(64, 0.46, -0.30), aimL=(58, 26, 0), r=(-62, 0.44, -0.48), aim=(18, 42, 60))
    a.put(1.45).k(1.45, pel=(0.02, -0.09, 0.0), hip=(-2, 0, 0), che=(2, -2, 0), look=(4, 0), **side)
    home = dict(l=(66, 0.42, -0.40), r=(-66, 0.44, -0.26), aim=(-8, -34, 70), on=(0, H), grip=0.32)
    a.k(1.68, pel=(0.0, -0.08, 0.0), hip=(-9, 0, 0), che=(-13, 0, 0), look=(0, 2), **home)
    a.k(1.96, pose=S)
    push(a, 0.42, 1.17)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.52, 0.36), (0.18, 0.66, 0.56), (1.30, 0.46, 0.30)]
    a.hit(0.42, 0.56, 0.70, 0.84, 0.98, 1.12)
    A.append(a)

    # C3  Wet Powder: the nozzle up into the air, and once all the way round under it, so that it rains on everybody
    a = Hose("charge3", 1.58, tail=0.34)
    out = dict(r=(-104, 0.54, -0.30), aim=(-22, 24, 60), on=(0, H), grip=0.36)
    a.take(0.14).k(0.14, pel=(0.0, -0.10, -0.02), hip=(-12, 0, 0), che=(-16, -3, 0), look=(-10, 0))
    a.k(0.34, "out", pel=(0.0, -0.13, -0.03), hip=(-10, -5, 0), che=(-16, -13, 0), look=(-28, -20), l=(-14, 0.46, 0.06), aimL=(-30, -34, 0), openL=0.0, turn=0, **out)
    a.k(0.52, pel=(0.0, -0.05, -0.03), hip=(-10, -5, 0), che=(-16, -14, 0), look=(-28, -21), l=(-14, 0.46, 0.07), aimL=(-30, -34, 0), turn=81, **out)
    a.k(1.14, "lin", pel=(0.0, -0.06, -0.03), hip=(-8, -6, 0), che=(-14, -15, 0), look=(-26, -22), l=(-12, 0.47, 0.08), aimL=(-30, -34, 0), turn=360, **out)
    a.k(1.24, "out", pel=(0.0, -0.13, -0.02), hip=(-8, -1, 0), che=(-12, -4, 0), look=(-8, -4), l=(10, 0.44, -0.10), aimL=(-10, -16, 0), turn=360, **out)
    a.put(1.42).k(1.42, pel=(0.0, -0.09, -0.01), hip=(-12, 0, 0), che=(-14, -3, 0), look=(0, 0), turn=360, **side)
    a.k(1.65, pel=(0.0, -0.07, 0.0), hip=(-11, 0, 0), che=(-15, 0, 0), look=(0, 2), turn=360, **home)
    a.k(1.92, pose=S)
    push(a, 0.40, 1.17, 0.7)
    a.stand = [(0.0, 0.46, 0.40), (1.2, 0.46, 0.34)]
    a.hit(0.40, 0.55, 0.70, 0.85, 1.00, 1.14)
    A.append(a)

    # C4  Clear the Way: three turns, the axe a little higher with each, and a chop to end it
    a = Haft("charge4", 1.56, AXE, tail=0.46)
    a.k(0.0, **ROUND)
    a.k(0.13, pel=(0.01, -0.24, -0.03), hip=(-46, 5, 0), che=(-64, 8, 0), r=(-66, 0.50, -0.28), aim=(-126, 10, 90), on=(1, H), grip=0.0, turn=0)
    a.k(0.27, "in", pel=(0.0, -0.24, -0.03), hip=(-2, -1, 2), che=(-10, 2, 4), r=(8, 0.59, -0.26), aim=(-14, 12, 90), on=(1, H), grip=END, turn=126)
    a.k(0.98, "lin", pel=(0.0, -0.14, -0.03), hip=(4, -5, 2), che=(-2, -7, 3), r=(14, 0.60, -0.02), aim=(2, -4, 90), on=(1, H), turn=990)
    a.k(1.12, "out", pel=(0.0, -0.03, -0.02), hip=(-6, -9, 0), che=(-10, -21, 0), look=(0, 10), r=(-16, 0.16, 0.42), aim=(-10, -140, 10), on=(1, H), grip=0.10, turn=1080)
    a.k(1.244, "in", pel=(0.0, -0.33, 0.20), hip=(2, 22, 0), che=(2, 44, 0), look=(0, 4), r=(-4, 0.57, -0.38), aim=(0, 24, 0), on=(1, H), grip=END, turn=1080, **BITE)
    a.k(1.315, "out", pel=(0.0, -0.41, 0.20), hip=(2, 26, 0), che=(2, 50, 0), look=(0, 8), r=(-4, 0.55, -0.40), aim=(0, 22, 0), on=(1, H), turn=1080, **BITE)
    a.k(1.56, pel=(0.0, -0.32, 0.12), hip=(0, 20, 0), che=(0, 39, 0), look=(0, 2), r=(-5, 0.53, -0.36), aim=(-1, 28, 0), on=(1, H), turn=1080, **BITE)
    from_front(a, 1.68, 2.02)
    a.stuck = [(1.26, 1.70)]
    a.stand = [(0.0, 0.48, 0.42), (1.02, 0.64, 0.44), (1.72, 0.46, 0.30)]
    a.front = [(0.0, "="), (1.02, "R"), (1.70, "=")]
    a.hit(0.32, 0.45, 0.58, 0.71, 0.84, 0.97, 1.25)
    A.append(a)

    # C5  Burst Main: the pick turned down, through the cobbles and into the pipe; then he hangs on the haft and breaks it open
    a = Haft("charge5", 1.62, PICK, tail=0.50)
    a.k(0.17, pel=(-0.03, -0.20, -0.04), hip=(-14, 8, 0), che=(-22, 14, -3), look=(0, 6), r=(-30, 0.42, -0.06), aim=(-46, -50, 180), on=(1, H), grip=0.36)
    a.k(0.36, "out", pel=(0.0, 0.0, -0.08), hip=(-6, -11, 0), che=(-8, -25, 0), look=(0, 14), r=(-14, 0.11, 0.45), aim=(-6, -144, 180), on=(1, H), grip=0.42)
    a.k(0.48, pel=(0.0, 0.01, -0.10), hip=(-6, -16, 0), che=(-8, -32, 0), look=(0, 20), r=(-14, 0.04, 0.48), aim=(-6, -160, 180), on=(1, H), grip=0.36)
    a.k(0.606, "in", pel=(0.0, -0.36, 0.24), hip=(2, 23, 0), che=(2, 46, 0), look=(0, 4), r=(-4, 0.58, -0.36), aim=(0, 24, 180), on=(1, H), grip=END, **BITE)
    a.k(0.675, "out", pel=(0.0, -0.44, 0.24), hip=(2, 27, 0), che=(2, 53, 0), look=(0, 9), r=(-4, 0.55, -0.40), aim=(0, 22, 180), on=(1, H), **BITE)
    # he hauls at the haft with all of his back, and with every jerk that goes through it another length of pipe bursts
    a.k(0.92, pel=(0.0, -0.32, 0.08), hip=(-1, 12, 0), che=(-2, 24, 0), look=(0, 0), r=(-5, 0.52, -0.26), aim=(-1, 40, 180), on=(1, H), grip=END, **BITE)
    a.k(1.12, "in", pel=(0.0, -0.17, -0.06), hip=(-2, 0, 0), che=(-3, -2, 0), look=(0, -6), r=(-5, 0.50, -0.06), aim=(-1, 50, 180), on=(1, H), grip=END, **BITE)
    a.k(1.24, "out", pel=(0.0, -0.13, -0.15), hip=(-2, -8, 0), che=(-4, -17, 0), look=(0, -13), r=(-6, 0.48, 0.02), aim=(-2, 56, 180), on=(1, H), grip=END, **BITE)
    for i, t in enumerate((0.74, 0.86, 0.98, 1.10)):
        a.extra += [("che", basics.jolt((1.5 * (-1) ** i, -8.0, 2.0 * (-1) ** i), t - 0.045, t, t + 0.075)), ("pel", basics.jolt((0.0, 0.028, -0.035), t - 0.045, t, t + 0.075)),
                    ("r", basics.jolt((0.0, 0.0, 0.040), t - 0.045, t, t + 0.075)), ("look", basics.jolt((0.0, 7.0, 0.0), t - 0.045, t, t + 0.075))]
    a.k(1.62, pel=(0.0, -0.18, -0.03), hip=(-4, 4, 0), che=(-6, 8, 0), look=(0, -4), r=(-6, 0.47, -0.14), aim=(-3, 48, 180), on=(1, H), grip=END, **BITE)
    a.k(1.78, pel=(-0.01, -0.13, -0.05), hip=(-12, 6, 0), che=(-20, 8, -2), look=(0, 0), r=(-22, 0.46, -0.10), aim=(-34, -34, 150), on=(1, H), grip=0.26)
    shoulder(a, 2.00, 2.12)
    a.stuck = [(0.62, 1.66)]
    a.front = [(0.0, "="), (0.44, "R"), (1.68, "=")]
    a.stand = [(0.0, 0.46, 0.34), (0.46, 0.66, 0.48), (1.70, 0.46, 0.30)]
    a.hit(0.61, 0.74, 0.86, 0.98, 1.10)
    A.append(a)

    # C6  Water Lift: the nozzle at the ground, and up he goes, over their heads, holding on to it; the axe brings him down again
    a = Hose("charge6", 1.86, tail=0.46)
    a.travel = lambda t: (0.0, 5.0 * min(max(t - 0.95, 0.0), 0.25))                             # (AugustKit.control)
    kick = lambda x: {"thigh_L": (-24 - 26 * x, 0, 12), "shin_L": (46 + 16 * x, 0, 0), "foot_L": (30, 0, 0), "thigh_R": (-24 + 26 * x, 0, -12), "shin_R": (46 - 16 * x, 0, 0), "foot_R": (34, 0, 0)}
    a.take(0.13, after=0.13).k(0.13, pel=(0.0, -0.22, -0.02), hip=(-10, 6, 0), che=(-14, 10, 0), look=(-6, 6))
    a.k(0.275, "out", pel=(0.0, -0.38, 0.02), hip=(-6, 20, 0), che=(-6, 36, 0), look=(0, 14), l=(16, 0.36, -0.44), aimL=(6, 80, 0), openL=0.0, r=(-94, 0.52, -0.36), aim=(-22, 24, 60), on=(0, H), grip=0.36)
    fly = dict(l=(22, 0.24, -0.54), aimL=(4, 84, 0), on=(0, H), grip=0.30)
    a.k(0.44, "out", pel=(0.0, 0.80, 0.02), hip=(-4, 4, 3), che=(-4, 4, 6), look=(0, 14), r=(-90, 0.56, -0.02), aim=(-24, -40, 60), legs=kick(1.0), **fly)
    a.k(0.60, pel=(0.03, 1.52, 0.05), hip=(4, -4, -4), che=(6, -4, -7), look=(0, 22), r=(-84, 0.58, 0.06), aim=(-12, -56, 60), legs=kick(-0.8), **fly)
    a.k(0.76, "out", pel=(-0.02, 2.12, 0.10), hip=(-4, -4, 3), che=(-4, -6, 6), look=(0, 26), r=(-84, 0.54, 0.12), aim=(-20, -70, 60), legs=kick(0.6), **fly)
    a.put(0.88, before=0.17, after=0.13).k(0.88, pel=(0.0, 2.28, 0.14), hip=(-4, -6, 0), che=(-8, -12, 0), look=(0, 22), r=(-52, 0.38, 0.32), aim=(-26, -104, 40), on=(0, H), grip=0.36, legs=TUCK)
    a.k(1.02, pel=(0.0, 2.24, 0.24), hip=(-6, -20, 0), che=(-10, -36, 0), look=(0, 32), r=(-14, 0.05, 0.48), aim=(-6, -170, 0), on=(1, H), grip=0.26, l=(30, 0.4, 0.3), legs=ARCH)
    a.k(1.200, "in", pel=(0.0, -0.40, 0.42), hip=(2, 23, 0), che=(2, 50, 0), look=(0, 6), r=(-4, 0.58, -0.38), aim=(0, 22, 0), on=(1, H), grip=END, l=(20, 0.4, -0.3), legs=DOWN, **BITE)
    a.k(1.275, "out", pel=(0.0, -0.52, 0.42), hip=(2, 28, 0), che=(2, 56, 0), look=(0, 14), r=(-4, 0.54, -0.40), aim=(0, 20, 0), on=(1, H), **BITE)
    a.k(1.86, pel=(0.0, -0.36, 0.22), hip=(0, 20, 0), che=(0, 41, 0), look=(0, 0), r=(-5, 0.53, -0.36), aim=(-1, 28, 0), on=(1, H), **BITE)
    from_front(a, 1.96, 2.32)
    a.stuck = [(1.22, 1.98)]
    a.front = [(0.0, "="), (0.8, "L"), (1.96, "=")]
    a.stand = [(0.0, 0.50, 0.42), (0.80, 0.80, 0.46), (1.98, 0.46, 0.30)]
    a.hit(0.30, 0.46, 1.21, 1.34)
    A.append(a)

    # C7  Full Pressure: feet dug in, the axe slid off his shoulder and planted behind him as a prop, and everything the tank has; it shoves
    # him back step by step, and the last of it nearly takes him off his feet
    a = Hose("charge7", 2.10, tail=0.36)
    a.travel = lambda t: (0.0, -0.35 * (min(max(t, 0.44), 1.58) - 0.44))                        # (AugustKit.control)
    a.k(0.0, **ROUND)
    prop = dict(r=(-118, 0.50, -0.38), aim=(-150, 56, -90), on=(0, H), grip=0.0, earth=(1, -0.04))
    a.take(0.14).k(0.14, pel=(0.0, -0.12, -0.02), hip=(-6, 0, 0), che=(-10, -2, 0), look=(-6, 0), r=(-92, 0.48, -0.20), aim=(-172, 10, -90), on=(0, H), grip=0.06)
    jet = dict(aimL=(0, 2, 0), openL=0.0)
    a.k(0.35, "out", pel=(0.0, -0.32, 0.12), hip=(18, 14, 0), che=(20, 28, 0), look=(0, 4), l=(12, 0.52, -0.30), **jet, **prop)
    a.k(0.43, pel=(0.0, -0.32, 0.12), hip=(18, 14, 0), che=(20, 28, 0), look=(0, 4), l=(12, 0.52, -0.30), **jet, **prop)
    a.k(0.50, "out", pel=(0.0, -0.31, 0.02), hip=(16, 8, 0), che=(17, 17, 0), look=(0, 3), l=(16, 0.42, -0.30), **jet, **prop)
    a.k(0.80, pel=(0.0, -0.34, 0.12), hip=(18, 15, 0), che=(20, 29, 0), look=(0, 5), l=(13, 0.48, -0.30), **jet, **prop)
    a.k(1.42, pel=(0.0, -0.36, 0.15), hip=(18, 17, 0), che=(20, 33, 0), look=(0, 6), l=(12, 0.50, -0.30), **jet, **prop)
    a.k(1.50, "in", pel=(0.0, -0.33, 0.20), hip=(18, 17, 0), che=(20, 32, 0), look=(0, 5), l=(8, 0.58, -0.24), **jet, **prop)
    a.k(1.585, "out", pel=(0.0, -0.24, -0.10), hip=(10, -4, 0), che=(8, -9, 0), look=(0, -6), l=(18, 0.40, -0.10), aimL=(0, -26, 0), openL=0.0, r=(-108, 0.52, -0.30), aim=(-150, 36, -90), on=(0, H), grip=0.0)
    a.k(1.74, pel=(0.0, -0.20, -0.08), hip=(0, 2, 0), che=(-2, 3, 0), look=(0, 0), l=(40, 0.42, -0.26), aimL=(14, 20, 0), openL=0.0, r=(-100, 0.50, -0.34), aim=(-154, 34, -90), on=(0, H), grip=0.04)
    a.put(1.90).k(1.90, pel=(0.0, -0.11, -0.02), hip=(-8, 0, 0), che=(-10, -3, 0), look=(0, 0), r=(-92, 0.48, -0.22), aim=(-168, 14, -90), on=(0, H), grip=0.10)
    a.k(2.12, pel=(0.0, -0.07, 0.0), hip=(-10, 0, 0), che=(-15, 0, 0), look=(0, 2), l=(66, 0.42, -0.40), r=(-72, 0.46, -0.02), aim=(-192, -18, -90), on=(0, H), grip=0.06)
    a.k(2.38, **ROUND).k(2.46, **ROUND)
    push(a, 0.45, 1.56, 1.5)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.52, 0.36), (0.18, 0.92, 0.50), (1.55, 0.70, 0.46), (1.92, 0.46, 0.30)]
    a.hit(*[round(0.44 + 0.13 * i, 3) for i in range(8)], 1.50)
    A.append(a)

    # Fury, Hydrant: he splits the main under the street and works the haft like the handle of a pump, all his weight on it every time; then he
    # tears the axe out, and the whole street goes up
    a = Haft("musou", 2.90, AXE, tail=0.50)
    a.k(0.11, pel=(-0.03, -0.18, -0.04), hip=(-16, 7, 0), che=(-26, 12, -3), look=(0, 4), r=(-36, 0.42, -0.04), aim=(-54, -56, 20), on=(1, H), grip=0.36)
    a.k(0.27, "out", pel=(0.0, 0.0, -0.08), hip=(-6, -13, 0), che=(-8, -28, 0), look=(0, 16), r=(-14, 0.08, 0.46), aim=(-6, -150, 0), on=(1, H), grip=0.40)
    a.k(0.32, pel=(0.0, 0.01, -0.09), hip=(-6, -15, 0), che=(-8, -31, 0), look=(0, 18), r=(-14, 0.05, 0.47), aim=(-6, -156, 0), on=(1, H), grip=0.38)
    a.k(0.436, "in", pel=(0.0, -0.36, 0.24), hip=(2, 23, 0), che=(2, 46, 0), look=(0, 4), r=(-4, 0.58, -0.36), aim=(0, 24, 0), on=(1, H), grip=END, **BITE)
    a.k(0.505, "out", pel=(0.0, -0.44, 0.24), hip=(2, 27, 0), che=(2, 53, 0), look=(0, 9), r=(-4, 0.55, -0.40), aim=(0, 22, 0), on=(1, H), **BITE)
    for i, h in enumerate((0.84, 1.16, 1.48, 1.80)):
        a.k(h - 0.135, "smooth", pel=(0.0, -0.03, 0.04), hip=(-2, 0, 0), che=(-3, 4 - 2 * i, 0), look=(0, -4), r=(-6, 0.47, 0.0), aim=(-2, 56, 0), on=(1, H), grip=END, **BITE)
        a.k(h - 0.004, "in", pel=(0.0, -0.40 - 0.015 * i, 0.16), hip=(0, 24, 0), che=(1, 46, 0), look=(0, 6), r=(-4, 0.55, -0.40), aim=(0, 26, 0), on=(1, H), grip=END, **BITE)
        a.k(h + 0.055, "out", pel=(0.0, -0.45 - 0.015 * i, 0.16), hip=(0, 27, 0), che=(1, 50, 0), look=(0, 8), r=(-4, 0.54, -0.42), aim=(0, 24, 0), on=(1, H), grip=END, **BITE)
    a.k(2.12, pel=(0.0, -0.50, 0.06), hip=(-2, 26, 0), che=(-2, 48, 0), look=(0, 4), r=(-4, 0.58, -0.44), aim=(-1, 24, 0), on=(1, H), grip=0.10, **BITE)
    a.k(2.22, "in", pel=(0.0, -0.30, 0.0), hip=(0, 8, 0), che=(0, 14, 0), look=(0, 0), r=(0, 0.62, -0.26), aim=(0, 12, 90), on=(1, H), grip=0.10)
    a.k(2.34, "out", pel=(0.0, 0.07, 0.03), hip=(2, -11, 0), che=(2, -26, 0), look=(0, -20), r=(-44, 0.24, 0.56), aim=(-86, -8, 90), on=(1, H), grip=0.30, turn=0)
    a.k(2.56, pel=(0.0, 0.03, 0.02), hip=(2, -11, 0), che=(2, -28, 0), look=(0, -24), r=(-45, 0.22, 0.57), aim=(-88, -4, 90), on=(1, H), grip=0.30)
    a.k(2.90, pel=(0.0, -0.05, 0.01), hip=(-4, -4, 0), che=(-6, -12, 0), look=(0, -12), r=(-42, 0.28, 0.40), aim=(-84, -20, 90), on=(1, H), grip=0.28)
    a.k(3.14, pel=(0.0, -0.12, 0.0), hip=(-10, 3, 0), che=(-16, 5, 0), look=(0, 0), r=(-34, 0.40, 0.08), aim=(-60, -60, 90), on=(1, H), grip=0.24)
    shoulder(a, 3.28, 3.40)
    a.stuck = [(0.45, 2.13)]
    a.front = [(0.0, "="), (0.26, "R"), (3.0, "=")]
    a.stand = [(0.0, 0.46, 0.36), (0.28, 0.62, 0.50), (2.2, 0.30, 0.54), (3.02, 0.46, 0.30)]
    a.hit(0.44, 0.84, 1.16, 1.48, 1.80, 2.34)
    A.append(a)
    return A


def push(a, t0, t1, p=1.0):
    """The water shoves and shakes whoever holds the nozzle."""
    on = lambda t: smooth(t, t0, t0 + 0.04) * (1.0 - smooth(t, t1 - 0.05, t1 + 0.04)) * p
    kick = basics.jolt((0.0, 0.0, -0.05 * p), t0 - 0.01, t0 + 0.05, t0 + 0.30)
    a.extra += [("pel", kick), ("che", basics.jolt((0.0, -7.0 * p, 0.0), t0 - 0.01, t0 + 0.06, t0 + 0.32)), ("l", basics.jolt((0.0, -0.06 * p, 0.02), t0 - 0.01, t0 + 0.04, t0 + 0.26)),
                ("l", lambda t: (0.5 * math.sin(61 * t) * on(t), 0.005 * math.sin(83 * t) * on(t), 0.006 * math.sin(97 * t) * on(t))),
                ("aimL", lambda t: (0.9 * math.sin(57 * t) * on(t), 0.8 * math.sin(71 * t) * on(t), 0.0)),
                ("che", lambda t: (0.7 * math.sin(43 * t) * on(t), 0.8 * math.sin(59 * t) * on(t), 0.0)),
                ("pel", lambda t: (0.0, 0.004 * math.sin(47 * t) * on(t), 0.004 * math.sin(53 * t) * on(t)))]


# the haft level before his chest like the bar of a door, both hands far apart on it, the edge towards them
GUARD = dict(pel=(0, -0.15, -0.02), hip=(-10, 5, 0), che=(-10, 13, 0), look=(0, 2), r=(-40, 0.46, 0.04), aim=(-86, -8, 90), on=(1, -0.36), grip=0.30)
STRAP = dict(l=(30, 0.25, -0.13), elL=(1.0, -0.5, 0.1), openL=0.1)                      # his left hand at the strap that carries the tank


def others():
    A = [basics.idle(AXE, 6.0, breath=1.2, look=1.0, sway=0.9, grip=0.5), rests()]
    a = HaftGait("walk", AXE, (0, 1.65), T=0.96, duty=0.62, stand=(0.0, 0.20), lift=0.075, bob=0.022, sway=0.030, twist=5.0, carry=0.8)
    a.k(0.0, pose=S, pel=(0, -0.04, 0), hip=(0, 2, 0), che=(-3, 5, 0), **STRAP)
    A.append(a)
    A += haft.guarded(AXE, GUARD, 2.3)
    A.append(basics.brake(AXE, v=6.4, T=0.13, L=0.66))

    # shoulder first, the axe held to his chest
    a = dash(False)
    a.k(0.085, pel=(0.0, -0.26, 0.14), hip=(20, 30, 0), che=(36, 54, 7), look=(0, -14), r=(-20, 0.28, -0.20), aim=(-60, -24, 60), on=(1, H), grip=0.26, legs=FLING)
    a.k(0.20, pel=(0.0, -0.33, 0.16), hip=(22, 27, 0), che=(38, 50, 7), look=(0, -14), r=(-20, 0.28, -0.20), aim=(-60, -22, 60), on=(1, H), grip=0.26, legs=CATCH)
    a.k(0.31, "out", pel=(0.0, -0.42, 0.02), hip=(12, 15, 0), che=(20, 26, 4), look=(0, -6), r=(-26, 0.34, -0.20), aim=(-62, -28, 60), on=(1, H), grip=0.26)
    a.k(0.45, pel=(0.0, -0.24, -0.03), hip=(-4, 8, 0), che=(-10, 13, -2), look=(0, 0), r=(-40, 0.40, -0.06), aim=(-60, -56, 70), on=(1, H), grip=0.22)
    shoulder(a, 0.66, 0.78)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.52, 0.30), (0.05, 0.94, 0.32), (0.50, 0.46, 0.30)]
    a.free = [(0.0, 0.245)]
    A.append(a)
    # away from them, the bar before him
    a = dash(True)
    a.k(0.09, "out", pel=(0.0, -0.24, -0.06), hip=(-16, 11, 0), che=(-20, 24, -2), look=(0, 0), r=(-40, 0.42, -0.06), aim=(-86, -18, 90), on=(1, -0.36), grip=0.28)
    a.k(0.22, pel=(0.0, -0.11, -0.06), hip=(-16, 13, 0), che=(-18, 28, 0), look=(0, 0), r=(-38, 0.44, -0.02), aim=(-84, -18, 90), on=(1, -0.36), grip=0.28)
    a.k(0.40, "out", pel=(0.0, -0.33, -0.05), hip=(-18, 13, 0), che=(-22, 26, -2), look=(0, 0), r=(-42, 0.42, -0.10), aim=(-88, -24, 90), on=(1, -0.36), grip=0.26)
    shoulder(a, 0.66, 0.78)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.52, 0.32), (0.1, 0.58, 0.36), (0.48, 0.46, 0.30)]
    A.append(a)
    for n, yaw in (("hit", 0.0), ("hit_b", 180.0), ("hit_l", 90.0), ("hit_r", -90.0)):
        A.append(basics.flinch(AXE, n, 0.45, yaw, 0.95, travel=(2.3, 15.0)))

    # the fighter select: the axe on his shoulder, the nozzle ready in his left hand
    a = Hose("pose", 3.2, loop=True, held=True)
    a.k(0.0, pose=S, pel=(0.01, -0.035, 0.0), hip=(-12, -1, 0), che=(-17, -4, 0), look=(2, 0), l=(44, 0.42, -0.36), aimL=(20, 22, 0), openL=0.0)
    a.soft = False
    basics.live(a, 3.2, breath=1.4, look=0.5, sway=0.9, grip=0.6)
    A.append(a)

    # victory: the axe set down on its head, both hands on the end of the haft; he twirls his moustache, nods, and rocks on his heels
    a = Haft("victory", 3.2, CALM, loop=True)
    rest = dict(pel=(0.0, -0.015, -0.01), hip=(-4, -1, 0), che=(-6, -2, 0), r=(-10, 0.37, -0.20), aim=(-4, 86, 90), grip=-0.36, earth=(1, 0))
    cane = dict(on=(1, -0.43), l=(20, 0.30, 0.0), elL=(0, 0, 0), openL=0.1)
    curl = dict(on=(0, -0.43), l=(33, 0.185, 0.115), elL=(1.0, -0.25, 0.25), openL=0.25)
    a.k(0.0, look=(2, 2), **rest, **cane).k(0.45, look=(4, 0), **rest, **cane).k(0.90, look=(8, -4), **rest, **curl).k(1.75, look=(10, -5), **rest, **curl)
    a.k(2.20, look=(2, 0), **rest, **cane).k(2.42, look=(0, 13), **rest, **cane).k(2.66, look=(0, 0), **rest, **cane).k(3.2, look=(2, 2), **rest, **cane)
    a.soft = False
    a.front, a.stand = [(0.0, "L")], [(0.0, 0.08, 0.40)]
    w = 2 * math.pi / 3.2
    on = lambda t: smooth(t, 0.85, 1.0) * (1.0 - smooth(t, 1.62, 1.76))
    a.extra += [("l", lambda t: (7.0 * math.sin(2 * math.pi * 2.6 * t) * on(t), 0.012 * math.cos(2 * math.pi * 2.6 * t) * on(t), 0.016 * math.cos(2 * math.pi * 2.6 * t) * on(t))),
                ("pel", lambda t: (0.010 * math.sin(w * t), 0.004 * (math.cos(2 * w * t) - 1.0), 0.014 * math.sin(2 * w * t + 0.6) - 0.014 * math.sin(0.6))),
                ("che", lambda t: (0.0, -2.2 * math.sin(2 * w * t), 0.8 * math.sin(w * t)))]
    A.append(a)

    # a long swing past the ear, the way one gets a line up to a window; the axe stays on his shoulder
    a = Haft("throw", 0.9, AXE, tail=0.34)
    a.k(0.13, pose={}, pel=(-0.02, -0.10, -0.04), hip=(6, 2, 0), che=(10, 5, 1), look=(0, 2), l=(66, 0.46, -0.36), openL=0.2)
    a.k(0.29, "out", pose={}, pel=(-0.07, -0.17, -0.14), hip=(30, -5, 3), che=(52, -14, 9), look=(0, -4), l=(152, 0.46, 0.02), elL=(0.6, -0.3, 0.6), openL=0.1)
    a.k(0.38, "in", pose={}, pel=(0.0, -0.15, 0.03), hip=(6, 2, 0), che=(12, 0, 6), look=(0, -4), l=(92, 0.34, 0.36), elL=(1.0, 0.1, 0.3), openL=0.15)
    a.k(0.44, "lin", pose={}, pel=(0.0, -0.18, 0.13), hip=(-16, 8, 0), che=(-24, 20, -2), look=(0, 0), l=(16, 0.50, 0.24), elL=(0.9, -0.3, 0.2), openL=0.7)
    a.k(0.55, "out", pose={}, pel=(0.0, -0.21, 0.16), hip=(-24, 11, 0), che=(-38, 27, -5), look=(0, 0), l=(-14, 0.50, -0.24), elL=(0, 0, 0), openL=1.0)
    a.k(0.90, pose={}, pel=(0.0, -0.10, 0.04), hip=(-16, 4, 0), che=(-24, 9, -2), look=(0, 2), l=(30, 0.42, -0.40), openL=0.6)
    a.k(1.24, pose=S, openL=0.45)
    a.front = [(0.0, "="), (0.26, "L"), (0.98, "=")]
    a.stand = [(0.0, 0.46, 0.30), (0.28, 0.74, 0.34), (1.0, 0.46, 0.30)]
    a.hit(0.44)
    A.append(a)
    return A


def rests():
    """Nothing burns just now: he hitches the tank up on his shoulders, feels behind him whether the nozzle sits tight, looks at the sky for
    smoke, first here, then there - none, he nods - and shifts the axe on his shoulder."""
    a = Reach("idle_b", 4.4, AXE)
    a.k(0.0, pose=S, elL=(0, 0, 0), openL=0.45)
    a.k(0.42, pose=S, pel=(0.0, -0.05, 0.0), hip=(-12, 1, 0), che=(-17, 5, 0), look=(10, 22), **STRAP)
    a.k(0.60, pose=S, pel=(0.0, -0.10, 0.0), hip=(-12, 3, 0), che=(-17, 10, 0), look=(10, 20), **STRAP)                      # up with it, out of the knees
    a.k(0.74, "out", pose=S, pel=(0.0, 0.0, 0.0), hip=(-12, -2, 0), che=(-17, -7, 0), look=(6, 8), **{**STRAP, "l": (30, 0.25, -0.09)})
    a.k(0.88, "in", pose=S, pel=(0.0, -0.06, 0.0), hip=(-12, 1, 0), che=(-17, 3, 0), look=(6, 12), **STRAP)
    a.k(1.02, pose=S, pel=(0.0, -0.045, 0.0), hip=(-12, 0, 0), che=(-17, -1, 0), look=(8, 6), **STRAP)
    a.k(1.30, pose=S, pel=(0.02, -0.04, 0.0), hip=(-6, 0, 2), che=(-2, -4, 4), look=(46, 8), openL=0.35)
    a.k(1.52, pose=S, pel=(0.03, -0.045, 0.0), hip=(-4, 0, 2), che=(2, -5, 5), look=(64, 12), openL=0.15)
    a.k(1.86, pose=S, pel=(0.03, -0.045, 0.0), hip=(-4, 0, 2), che=(2, -5, 5), look=(66, 10), openL=0.1)
    a.k(2.12, pose=S, pel=(0.02, -0.04, 0.0), hip=(-8, 0, 1), che=(-8, -3, 2), look=(30, 0), openL=0.35)
    a.k(2.42, pose=S, pel=(-0.03, -0.03, -0.01), hip=(-20, -1, -1), che=(-40, -9, -1), look=(-58, -26), l=(46, 0.42, -0.48), elL=(0, 0, 0), openL=0.45)
    a.k(2.72, pose=S, pel=(-0.03, -0.03, -0.01), hip=(-20, -1, -1), che=(-42, -10, -1), look=(-62, -30), l=(44, 0.42, -0.48), openL=0.45)
    a.k(3.12, pose=S, pel=(0.03, -0.03, -0.01), hip=(-2, -1, 1), che=(8, -10, 1), look=(46, -28), l=(76, 0.42, -0.48), openL=0.45)
    a.k(3.38, pose=S, pel=(0.03, -0.03, -0.01), hip=(-2, -1, 1), che=(9, -9, 1), look=(50, -26), l=(76, 0.42, -0.48), openL=0.45)
    a.k(3.62, pose=S, look=(4, 0), openL=0.45).k(3.78, "out", pose=S, look=(2, 17), openL=0.45).k(3.98, pose=S, look=(0, 2), openL=0.45).k(4.4, pose=S, openL=0.45)
    a.there = [(1.50, 1.88, 0.44, 0.44)]
    a.soft = False
    j = basics.jolt
    a.shakes = lambda t: 5.0 * math.sin(2 * math.pi * 6.0 * (t - 1.56)) * smooth(t, 1.54, 1.60) * (1.0 - smooth(t, 1.80, 1.86))
    a.extra += [("pel", j((0.0, -0.018, 0.0), 4.02, 4.10, 4.36)), ("r", j((1.0, 0.0, 0.035), 3.88, 4.03, 4.16)), ("aim", j((0.0, 6.0, 0.0), 3.88, 4.03, 4.18)), ("che", j((0.0, -2.0, 3.0), 3.88, 4.03, 4.20))]
    return a


def dash(back):
    """basics.dodge for somebody with a long axe."""
    b = basics.dodge(AXE, 0.50, back=back)
    a = Haft(b.name, b.length, AXE, tail=0.28)
    a.travel = b.travel
    return a


def jogs():
    """He runs with his left hand at the strap, so that the tank does not dance on his back; the elbow works all the same."""
    base = merge(S, LEGS_NEUTRAL, {"root": (0, -0.035, 0), "hips": (2, 0, 0), "spine": (13, 0, 0), "chest": (2, 0, 0), "neck": (0, 0, 0), "head": (-11, 0, 0),
                                   "upperarm_L": (-21, -12, 51), "forearm_L": (-40.5, 84, -139), "hand_L": (0, 0, 0), "openL": (0.1, 0, 0)})
    A = []
    for a in basics.runs(base, 0.60, 6.4, amp=54, knee=100, arm=0, twist=9, bob=0.058, lean=5, sway=("weapon@aim", 3.0)):
        loco = a.overlays[0]
        loco.narrow, loco.sway, loco.roll = 0.72, 0.028, 5.0
        w, d = 2 * math.pi / a.length, loco.duty_pref
        side = lambda t, w=w, d=d: math.cos(w * t - math.pi * d)                 # +1: on the left foot
        down = lambda t, w=w, d=d: math.cos(2 * w * t - 2 * math.pi * d)         # +1: in the middle of either stance

        def f(bone, t, side=side, down=down):
            return {"spine": (2.0 * down(t), 0.0, 2.6 * side(t)), "chest": (1.2 * down(t - 0.02), 0.0, 1.6 * side(t - 0.02)), "head": (-2.2 * down(t), 0.0, -2.6 * side(t)),
                    "upperarm_L": (5.0 * side(t - 0.05), 0.0, 4.0 * down(t - 0.04)), "upperarm_R": (3.0 * down(t - 0.05), 0.0, 0.0),
                    "weapon@aim": (0.0, 4.0 * down(t - 0.07), 0.0)}.get(bone)
        a.overlay(f)
        A.append(a)
    return A


def moves():
    A = attacks() + charges() + others() + jogs() + haft.falls(AXE, rise=0.9, down=0.70, weapon_gone=0.50)
    for a in A:
        if a.name in ("atk5", "atk6", "atk7", "charge4"):
            a.fps = 60                                  # the feet are so quick there that they would go through the ground between two pictures
    return A
