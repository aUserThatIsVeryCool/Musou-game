"""Runa Lind's moves with the long rifle (keyed as described in moves.py). The Owl: she stands still and looks, only her head turns; then it
is sudden, and she is still again."""
import math

import numpy as np

import basics
from arms import chan, limb, place, pole
from basics import jolt
from gen_characters import LEGS_NEUTRAL, merge
from gen_runa import STANCE as S
from glb import Anim, Track, align, mat_to_quat, normalize, quat_to_mat, rot_x, rot_z, slerp, v3
from moves import Gait, Move, Style, _Arm, _pose, lay, smooth, turn_of, ypr

RUNA = Style(S, hold=0.40, follow=(0.60, 0.40), weight=0.35, tip=1.2)

# places on the rifle seen from the right hand, and on her (figure of 1.85 m): the middle of the butt plate; where the eye belongs behind
# the scope; the eye seen from the head's joint; where the butt sits seen from the shoulder's joint
BUTT, SIGHT, EYE, POCKET = v3(0, -0.055, -0.415), v3(0, 0.100, -0.135), v3(-0.035, 0.1415, 0.100), v3(-0.02, 0.075, 0.075)
TILT = 35.0                                 # how far the head leans over to the stock (degrees)
CRANE = math.cos(math.radians(46.0))        # and how far her neck may bend for it
ELBOW = (-1.0, -0.45, -0.25)                # her right elbow stands out to the side, so that the forearm lies across the rifle and not along it
# the way of the right hand when it works the bolt: up from the grip to the knob, lift, back, home, down, on the grip again
PATH = Track([(0.0, (0, 0, 0), "smooth"), (0.20, (-0.050, 0.030, 0.105), "smooth"), (0.33, (-0.034, 0.080, 0.100), "smooth"), (0.56, (-0.040, 0.088, -0.020), "smooth"),
              (0.75, (-0.034, 0.080, 0.100), "smooth"), (0.85, (-0.050, 0.030, 0.105), "smooth"), (1.0, (0, 0, 0), "smooth")])


class Rifle(Move):
    """A Move of somebody with a rifle. Two channels more:

        stock   weight      1: the butt sits in the right shoulder, whatever the shoulder does, and the cheek lies on the stock
        cock    degrees     the head tilts to her right, as an owl's does"""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.kicks, self.bolts = [], []

    def k(self, t, e="smooth", **ch):
        if "pose" in ch:
            ch.setdefault("stock", 0)
            ch.setdefault("cock", 0)
        return super().k(t, e, **ch)

    def shot(self, t, k=1.0, back=0.30, jump=None):
        """The rifle kicks at t: into the shoulder, the shoulder gives, hips and knees take the rest; the muzzle jumps (by `jump` degrees) and
        comes down."""
        self.fps = 60
        self.kicks.append((t, k, back))
        h, c = t + self.style.lead[0], t + self.style.lead[1]            # (hips and chest are ahead of the hands in a Move: here they are not)
        self.extra += [("aim", jolt((-1.5 * k, -(jump or 7.5 * k), 0.0), t, t + 0.055, t + back)), ("che", jolt((-7.0 * k, -5.0 * k, -8.0 * k), c, c + 0.045, c + back * 1.1)),
                       ("hip", jolt((-4.0 * k, -3.0 * k, -3.0 * k), h + 0.010, h + 0.065, h + back * 1.2)),
                       ("pel", jolt((0.0, -0.018 * k, -0.055 * k), h + 0.010, h + 0.070, h + back * 1.25))]
        return self

    def bolt(self, t0, t1, a=0.0, b=1.0):
        """She works the bolt from t0 to t1 (a, b: only that part of the movement); the rifle tips over a little towards her."""
        self.fps = 60
        self.bolts.append((t0, t1, a, b))
        u = lambda t: a + (b - a) * min(1.0, max(0.0, (t - t0) / (t1 - t0)))
        tip = lambda t: smooth(u(t), 0.05, 0.35) * smooth(u(t), 1.0, 0.70)
        self.extra.append(("aim", lambda t: (-3.0 * tip(t), -2.5 * tip(t) + 3.0 * smooth(u(t), 0.4, 0.56) * smooth(u(t), 0.76, 0.62), -17.0 * tip(t))))
        return self

    def _back(self, t):
        return sum(jolt((0.026 * k,), q, q + 0.035, q + b * 0.8)(t)[0] for q, k, b in self.kicks)

    def _tracks(self, sk):
        if self.after is None and not any(r[0] <= 0.0 for r in self.rows):
            self.k(0.0, pose={})
        return super()._tracks(sk)

    def solve(self, sk, times):
        out = []
        for (L, off), t in zip(super().solve(sk, times), times):
            t = float(t)
            w = min(1.0, max(0.0, float(chan(self, "stock", t)[0])))
            if w > 0.001:
                L = self._shouldered(sk, dict(L), off, t, w)
            c = float(chan(self, "cock", t)[0])
            if abs(c) > 0.01:
                L = dict(L, neck=L["neck"] @ rot_z(math.radians(0.4 * c)), head=L["head"] @ rot_z(math.radians(0.6 * c)))
            out.append((L, off))
        return out

    def _shouldered(self, sk, L, off, t, w):
        k = float(sk.gpos["head"][1]) / 1.57
        G, P = _pose(sk, L, off)
        C, Gw = G["chest"], G["weapon"]
        g = P["upperarm_R"] + C @ POCKET * k - Gw @ BUTT * k - Gw[:, 2] * self._back(t) * k
        # the head comes to the scope, and the scope a little to the head
        y, p, _ = ypr(Gw)
        Gh = turn_of(y, p) @ rot_z(math.radians(TILT))
        q = g + Gw @ SIGHT * k - Gh @ EYE * k - P["neck"]
        n, up = normalize(q), C[:, 1]
        c = float(n @ up)
        if c < CRANE:                                       # further than that no neck bends: the butt goes up in the shoulder instead
            n = up * CRANE + normalize(n - up * c) * math.sqrt(1.0 - CRANE * CRANE)
        miss = q - n * float(np.linalg.norm(sk.local("head")))
        miss *= min(0.9, 0.10 * k / max(float(np.linalg.norm(miss)), 1e-6))
        g, q = g - miss, normalize(q - miss)
        g = P["weapon"] * (1.0 - w) + g * w
        Gn = quat_to_mat(slerp(mat_to_quat(C), mat_to_quat(Gh), 0.45))
        Gn = align(Gn[:, 1], q) @ Gn
        Hh = quat_to_mat(slerp(mat_to_quat(G["head"]), mat_to_quat(Gh), w))
        L["neck"] = quat_to_mat(slerp(mat_to_quat(L["neck"]), mat_to_quat(C.T @ Gn), w))
        L["head"] = (C @ L["neck"]).T @ Hh
        self._arms(sk, L, off, t, g, Gw)
        return L

    def _arms(self, sk, L, off, t, g, Gw):
        """The right hand at g with the rifle, the left one where it holds on."""
        e = pole(self, "R", t)
        G, P = _pose(sk, L, off)
        _Arm(sk)(L, G, P, "R", g, ("shaft", Gw[:, 2], False), v3(ELBOW) if e is None else e)
        G, P = _pose(sk, L, off)
        L["weapon"] = G["hand_R"].T @ Gw
        on = chan(self, "on", t)
        if on[0] > 0.01:
            L.update(hold(sk, L, off, float(on[1])))


def hold(sk, L, off, along):
    """The left arm holding the rifle, so far from the right hand, or as near to that as it reaches: {bone: rotation}."""
    k = float(sk.gpos["head"][1]) / 1.57
    arm = _Arm(sk)
    G, P = _pose(sk, L, off)
    z = G["weapon"][:, 2]
    best = None
    for q in np.linspace(along, min(along, 0.14), 8):
        L2 = dict(L)
        e, _ = arm(L2, G, P, "L", P["weapon"] + z * q * k, ("shaft", z, True), v3(0.45, -1.0, -0.2))
        if best is None or e < best[0] - 1e-4:
            best = (e, L2)
        if e <= 1e-4:
            break
    return {b: best[1][b] for b in ("upperarm_L", "forearm_L", "hand_L")}


def left(sk, frames, an):
    """Her left hand when it lets go of the rifle (an.limbs, see glb._finish)."""
    dt = an.length / (len(frames) - 1)
    out = []
    for i, (L, off) in enumerate(frames):
        t = i * dt
        on = chan(an, "on", t)
        w = min(1.0, max(0.0, float(on[0])))
        if w < 0.999:
            G, P = _pose(sk, L, off)
            a = dict(L)
            limb(sk, a, G, P, "L", place(an, sk, P, chan(an, "l", t), t), pole(an, "L", t))
            if w > 0.001:
                b = hold(sk, L, off, float(on[1]))
                a = {**a, **{n: quat_to_mat(slerp(mat_to_quat(a[n]), mat_to_quat(b[n]), w)) for n in b}}
            L = a
        out.append((L, off))
    return out


class BoltHand:
    """The last thing done to a clip (skel.chain, see glb._finish): the right hand lets go of the grip and works the bolt, while the rifle stays
    where it is, in the shoulder and in the left hand."""

    def shown(self, an, times):
        return {}

    def apply(self, skel, frames, an, places=None):
        rows = getattr(an, "bolts", None)
        if not rows or len(frames) < 2:
            return frames
        k = float(skel.gpos["head"][1]) / 1.57
        arm = _Arm(skel)
        dt = an.length / (len(frames) - 1)
        out = []
        for i, (L, off) in enumerate(frames):
            u = next((a + (b - a) * (i * dt - t0) / (t1 - t0) for t0, t1, a, b in rows if t0 <= i * dt <= t1), 0.0)
            h = Anim.sample(PATH, u)
            if float(np.linalg.norm(h)) > 1e-4:
                L = dict(L)
                G, P = _pose(skel, L, off)
                at, Gw = P["weapon"].copy(), G["weapon"].copy()
                arm(L, G, P, "R", at + Gw @ (h * k), ("shaft", Gw[:, 2], False), v3(-1.0, -0.35, -0.10))
                G, P = _pose(skel, L, off)
                L["weapon"], L["at:weapon"] = G["hand_R"].T @ Gw, G["hand_R"].T @ (at - P["hand_R"])
            out.append((L, off))
        return out


def leaning(v, p):
    """Hips or chest (yaw, pitch, roll) with the whole figure tipped forward by p degrees."""
    return ypr(rot_x(math.radians(p)) @ turn_of(*v), v)


def during(t0, t1, speed, soft=0.07, n=400, T=2.2):
    """How far the game carries her while it moves her with `speed` from t0 to t1 (RunaKit._during): fn(t) -> (0, z)."""
    q = np.linspace(0.0, T, n + 1)
    v = np.array([smooth(x, t0, t0 + soft) * (1.0 - smooth(x, t1 - soft, t1)) for x in q]) * speed
    z = np.r_[0.0, np.cumsum(0.5 * (v[1:] + v[:-1]) * (T / n))]
    return lambda t: (0.0, float(np.interp(t, q, z)))


# the rifle at her shoulder, her left side to whoever she looks at
AIM = dict(pel=(0.0, -0.10, 0.02), hip=(-42, 3, 4), che=(-66, 6, 8), look=(0, 0), r=(-37, 0.29, 0.10), aim=(0, 0), on=(1, 0.40), stock=1)
LOW = {**AIM, "pel": (0.0, -0.25, 0.08), "hip": (-44, 6, 5), "che": (-66, 8, 9)}
KNEEL = {**AIM, "pel": (0.0, -0.48, 0.02), "hip": (-38, 4, 0), "che": (-64, 7, 6)}          # on the right knee, the shin across behind her
BLADED = [(0.0, 0.56, 0.24)]


def knee(t0, t1, up0, up1):
    """Her steps when she goes down on the right knee from t0 to t1 and gets up again from up0 to up1."""
    return [("R", t0, t1, 0.05, -0.25, -39.0, 0.035), ("R", up0, up1, -0.11, -0.27, -48.0, 0.07)]


def attacks():
    A = []

    # 1  up to the shoulder, and a shot
    a = Rifle("atk1", 0.60, RUNA, tail=0.45)
    a.k(0.115, "out", **AIM)
    a.k(0.62, **AIM)
    a.k(1.05, pose=S)
    a.stand = BLADED
    a.shot(0.15, 1.25, 0.27).bolt(0.26, 0.52)
    a.hit(0.15)
    A.append(a)

    # 2  a long step, lower, and the next one
    a = Rifle("atk2", 0.66, RUNA, tail=0.45)
    a.k(0.08, "smooth", **{**LOW, "pel": (0.03, -0.17, 0.0), "aim": (6, 8)})
    a.k(0.165, "out", **{**LOW, "pel": (0.05, -0.32, 0.12), "che": (-66, 9, 12)})
    a.k(0.66, **{**LOW, "pel": (0.05, -0.29, 0.09), "che": (-66, 8, 10)})
    a.k(1.11, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.56, 0.24), (0.03, 1.04, 0.30), (0.72, 0.56, 0.24)]
    a.bolt(-0.05, 0.11).shot(0.19, 1.3, 0.28).bolt(0.36, 0.62)
    a.hit(0.19)
    A.append(a)

    # 3  too close: the bayonet from right to left, the butt swings out behind it
    a = Rifle("atk3", 0.62, RUNA, tail=0.42)
    a.fps = 60
    a.k(0.095, "out", pel=(-0.06, -0.21, -0.12), r=(-40, 0.27, -0.24), aim=(-100, -24, -20), on=(1, 0.38), stock=0, che=(-68, 4, -10), hip=(-44, 3, -5), look=(0, 2))
    a.k(0.19, "in", pel=(0.0, -0.27, 0.12), r=(-42, 0.31, -0.20), aim=(-16, 3, 0), on=(1, 0.36), che=(-8, 21, 0), hip=(4, 10, 0), look=(0, 0))
    a.k(0.25, "lin", pel=(0.05, -0.26, 0.20), r=(-16, 0.32, -0.20), aim=(66, 6, 10), on=(1, 0.34), che=(42, 19, 10), hip=(30, 8, 4))
    a.k(0.36, "out", pel=(0.07, -0.22, 0.18), r=(10, 0.29, -0.18), aim=(124, 6, 14), on=(1, 0.32), che=(66, 13, 11), hip=(42, 6, 4))
    a.k(0.62, pel=(0.07, -0.19, 0.15), r=(12, 0.28, -0.20), aim=(132, 10, 10), on=(1, 0.32), che=(62, 12, 9), hip=(39, 5, 4))
    a.k(1.04, pose=S)
    a.front = [(0.0, "="), (0.03, "R"), (0.70, "=")]
    a.stand = [(0.0, 0.62, 0.32), (0.72, 0.50, 0.26)]
    a.hit(0.19)
    A.append(a)

    # 4  down on one knee where she stands: a shot from below that takes them off their feet
    up = {**KNEEL, "pel": (0.0, -0.475, 0.0), "hip": (-14, 3, 2), "che": (-62, 1, 5), "aim": (0, -9)}
    a = Rifle("atk4", 0.80, RUNA, tail=0.50)
    a.k(0.09, "smooth", pel=(0.02, -0.30, 0.06), r=(-46, 0.36, -0.24), aim=(46, 6, 0), on=(1, 0.36), stock=0, che=(-10, 14, 2), hip=(4, 6, 0), look=(0, 0))
    a.k(0.195, "out", **up)
    a.k(0.80, **{**up, "aim": (0, -5)})
    a.k(1.30, pose=S)
    a.front = [(0.0, "R"), (0.88, "=")]
    a.stand = [(0.0, 0.62, 0.30), (0.88, 0.56, 0.26)]
    a.shot(0.24, 1.4, 0.30).bolt(0.42, 0.70)
    a.hit(0.24)
    A.append(a)

    # 5  off with both feet, backwards, and a shot out of the air
    a = Rifle("atk5", 0.86, RUNA, tail=0.45)
    way = during(0.08, 0.46, -11.0)
    a.travel = way
    legs = {"thigh_L": (-72, 30, 10), "shin_L": (62, 0, 0), "foot_L": (26, 0, 0), "thigh_R": (-40, 20, -10), "shin_R": (78, 0, 0), "foot_R": (30, 0, 0)}
    a.k(0.075, "out", **{**AIM, "pel": (0.0, -0.34, 0.04), "che": (-58, 20, 10), "hip": (-38, 12, 4), "aim": (0, 9), "stock": 0.8})
    a.k(0.235, "out", **{**AIM, "pel": (0.0, 0.40, -0.10), "che": leaning((-66, 6, 8), -8), "hip": leaning((-42, 0, 2), -14), "aim": (0, 12)}, legs=legs)
    a.k(0.36, "smooth", **{**AIM, "pel": (0.0, 0.30, -0.16), "che": leaning((-66, 6, 8), -12), "hip": leaning((-42, 0, 2), -20), "aim": (0, 8)}, legs={**legs, "thigh_L": (-60, 30, 10), "shin_L": (30, 0, 0), "thigh_R": (-20, 20, -10), "shin_R": (50, 0, 0)})
    a.k(0.49, "in", **{**LOW, "pel": (0.0, -0.36, -0.10), "aim": (0, 6), "che": (-64, 14, 9)})
    a.k(0.60, "out", **{**LOW, "pel": (0.0, -0.38, -0.06), "aim": (0, 3)})
    a.k(0.86, **{**LOW, "pel": (0.0, -0.28, 0.0), "aim": (0, 2)})
    a.k(1.31, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.50, 0.30), (0.40, 0.92, 0.32), (0.94, 0.56, 0.26)]
    a.bolt(-0.02, 0.15).shot(0.25, 1.9, 0.26).bolt(0.42, 0.68)
    a.hit(0.25)
    A.append(a)

    # 6  one to the left, one to the right: the muzzle goes up over their heads and comes down on the next one
    a = Rifle("atk6", 1.02, RUNA, tail=0.45)
    a.k(0.13, "out", **{**AIM, "pel": (0.03, -0.08, 0.0)})
    a.k(0.27, "smooth", **{**AIM, "pel": (0.02, -0.08, -0.03)})
    a.k(0.37, "smooth", **{**AIM, "pel": (-0.02, -0.10, -0.05), "aim": (26, -26), "che": (-44, -4, 0), "hip": (-24, 0, 0), "stock": 0.75})
    a.k(0.495, "out", **{**LOW, "pel": (-0.06, -0.30, 0.10)})
    a.k(1.02, **{**LOW, "pel": (-0.05, -0.26, 0.06)})
    a.k(1.47, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.50, 0.24), (0.34, 1.00, 0.32), (1.08, 0.56, 0.26)]
    a.bolt(-0.06, 0.09).shot(0.17, 1.25, 0.24).bolt(0.24, 0.45).shot(0.52, 1.5, 0.28).bolt(0.66, 0.92)
    a.hit(0.17, 0.52)
    A.append(a)

    # 7  Held Breath: she stands quite still. Then the big one, and it throws her back
    big = {**AIM, "pel": (0.0, -0.09, 0.07), "che": (-67, 5, 11), "hip": (-44, 2, 6)}
    a = Rifle("atk7", 1.26, RUNA, tail=0.50)
    a.k(0.15, "out", **big)
    a.k(0.38, **{**big, "che": (-67, 7.5, 11), "aim": (0, 0.6)})
    a.k(0.475, **big)
    a.k(0.565, "out", **{**big, "pel": (0.0, -0.16, -0.20), "che": (-74, -2, -4), "hip": (-50, -4, -2)})
    a.k(0.74, **{**big, "pel": (0.0, -0.20, -0.17), "che": (-70, 4, 4), "hip": (-46, 1, 2), "aim": (0, -2)})
    a.k(1.26, **{**big, "pel": (0.0, -0.14, -0.10), "che": (-66, 6, 6)})
    a.k(1.76, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.62, 0.24), (0.46, 0.86, 0.28), (1.34, 0.56, 0.26)]
    a.bolt(-0.09, 0.13).shot(0.44, 1.5, 0.42, jump=20).bolt(0.62, 0.94)
    a.hit(0.44)
    A.append(a)

    # Talon: the bayonet from the ground up, with the legs behind it
    a = Rifle("charge1", 0.88, RUNA, tail=0.45)
    a.fps = 60
    a.k(0.15, "out", pel=(-0.03, -0.36, -0.06), r=(-62, 0.28, -0.02), aim=(10, 52, 0), on=(1, 0.40), che=(-46, 34, -4), hip=(-28, 16, -2), look=(0, -4))
    a.k(0.25, "in", pel=(0.0, -0.24, 0.12), r=(-46, 0.34, -0.26), aim=(4, 6, 0), on=(1, 0.38), che=(-24, 18, 0), hip=(-14, 8, 0), look=(0, -6))
    a.k(0.32, "lin", pel=(0.0, 0.05, 0.20), r=(-30, 0.36, 0.08), aim=(2, -64, 0), on=(1, 0.38), che=(-8, -10, 2), hip=(-2, -6, 0), look=(0, -18))
    a.k(0.42, "out", pel=(0.0, 0.085, 0.18), r=(-20, 0.28, 0.24), aim=(6, -102, 0), on=(1, 0.36), che=(2, -23, 3), hip=(6, -12, 0), look=(0, -24))
    a.k(0.60, pel=(0.0, 0.03, 0.14), r=(-24, 0.27, 0.17), aim=(4, -96, 0), on=(1, 0.36), che=(-4, -16, 2), hip=(0, -8, 0), look=(0, -16))
    a.k(0.88, pel=(0.0, -0.08, 0.08), r=(-48, 0.24, -0.08), aim=(2, -44, 0), on=(1, 0.38), che=(-20, 2, 0), hip=(-14, 1, 0), look=(0, -2))
    a.k(1.33, pose=S)
    a.front = [(0.0, "L"), (0.17, "R"), (0.95, "=")]
    a.stand = [(0.0, 0.70, 0.28), (0.24, 0.56, 0.26)]
    a.hit(0.27)
    A.append(a)

    # Through and Through: on one knee, half a breath out, and through all of them
    a = Rifle("charge2", 1.46, RUNA, tail=0.50)
    a.k(0.20, "out", **KNEEL)
    a.k(0.42, **{**KNEEL, "che": (-64, 9.5, 6), "aim": (0.4, 1.0)})
    a.k(0.625, **KNEEL)
    a.k(0.71, "out", **{**KNEEL, "pel": (0.0, -0.45, -0.12), "che": (-72, 0, -4), "hip": (-44, -2, -3)})
    a.k(0.90, **{**KNEEL, "pel": (0.0, -0.47, -0.08), "che": (-68, 5, 3)})
    a.k(1.46, **{**KNEEL, "pel": (0.0, -0.46, -0.04)})
    a.k(1.96, pose=S)
    a.stand = [(0.0, 0.72, 0.26)]
    a.steps = knee(0.03, 0.18, 1.54, 1.76)
    a.shot(0.59, 1.4, 0.42, jump=17).bolt(0.96, 1.26)
    a.hit(0.59)
    A.append(a)

    # Tripwire: down, two stakes and a wire in a moment, and away from it
    a = Rifle("charge3", 1.24, RUNA, tail=0.45)
    hold = dict(r=(-96, 0.36, -0.36), aim=(-24, -6), on=(0, 0.40))
    a.travel = during(0.44, 0.78, -14.5)
    a.k(0.10, "out", pel=(0.0, -0.34, 0.02), che=(14, 34, 4), hip=(8, 16, 0), l=(84, 0.24, -0.48), look=(6, 24), **hold)
    a.k(0.21, "out", pel=(0.02, -0.52, 0.14), che=(26, 64, 4), hip=(14, 32, 0), l=(34, 0.56, -0.50), look=(16, 40), **hold)
    a.k(0.35, "smooth", pel=(-0.02, -0.52, 0.14), che=(-14, 62, -4), hip=(-6, 32, 0), l=(-26, 0.56, -0.50), look=(-14, 40), **hold)
    a.k(0.455, "smooth", pel=(0.0, -0.42, 0.0), che=(-30, 26, 0), hip=(-20, 14, 0), r=(-60, 0.26, -0.24), aim=(4, 6), on=(0.8, 0.40), l=(-20, 0.44, -0.30), look=(0, 4))
    a.k(0.60, "out", **{**AIM, "pel": (0.0, 0.42, -0.10), "che": leaning((-60, 8, 6), -10), "hip": leaning((-38, 0, 2), -16), "aim": (0, 14), "stock": 0.7}, legs=legs)
    a.k(0.69, "smooth", **{**AIM, "pel": (0.0, 0.24, -0.14), "che": leaning((-64, 8, 8), -8), "hip": leaning((-40, 0, 2), -14), "aim": (0, 12)}, legs={**legs, "thigh_L": (-60, 30, 10), "shin_L": (30, 0, 0), "thigh_R": (-20, 20, -10), "shin_R": (50, 0, 0)})
    a.k(0.80, "in", **{**LOW, "pel": (0.0, -0.38, -0.10), "aim": (0, 9), "che": (-64, 14, 9)})
    a.k(0.92, "out", **{**LOW, "pel": (0.0, -0.40, -0.04), "aim": (0, 7)})
    a.k(1.24, **{**LOW, "pel": (0.0, -0.30, 0.0), "aim": (0, 6)})
    a.k(1.69, pose=S)
    a.front = [(0.0, "="), (0.04, "R"), (0.5, "L")]
    a.stand = [(0.0, 0.70, 0.34), (0.42, 0.40, 0.34), (0.70, 0.92, 0.32), (1.32, 0.56, 0.26)]
    a.hit(0.36)
    A.append(a)

    # Marked: the first shot is hers. Then the call of an owl, and all the others know whom she means
    a = Rifle("charge4", 1.52, RUNA, tail=0.45)
    rest = dict(r=(-78, 0.34, -0.40), aim=(-14, -52), stock=0, on=(0, 0.40))
    a.k(0.14, "out", **AIM)
    a.k(0.40, **AIM)
    a.k(0.56, "smooth", pel=(0.0, -0.06, -0.02), hip=(-20, 0, 0), che=(-20, 2, 0), l=(8, 0.21, 0.13), look=(0, -2), **rest)
    a.k(0.66, "smooth", pel=(0.0, -0.03, -0.03), hip=(-18, -3, 0), che=(-16, -8, 0), l=(6, 0.20, 0.16), look=(0, -14), **rest)
    a.k(0.77, "smooth", pel=(0.0, -0.04, -0.03), hip=(-18, -3, 0), che=(-16, -7, 0), l=(6, 0.20, 0.16), look=(0, -12), **rest)
    a.k(0.88, "in", pel=(0.02, -0.24, 0.20), hip=(12, 9, 0), che=(24, 20, 4), l=(16, 0.50, -0.27), look=(0, 0), r=(-104, 0.40, -0.34), aim=(-40, -14), stock=0, on=(0, 0.40))
    a.k(1.22, pel=(0.02, -0.22, 0.18), hip=(12, 8, 0), che=(22, 17, 4), l=(10, 0.50, -0.29), look=(0, 0), r=(-104, 0.40, -0.36), aim=(-40, -12), stock=0, on=(0, 0.40))
    a.k(1.52, pel=(0.0, -0.14, 0.08), hip=(-6, 4, 0), che=(-4, 9, 0), l=(16, 0.42, -0.24), look=(0, 0), r=(-90, 0.30, -0.28), aim=(-14, -6), stock=0, on=(0.2, 0.40))
    a.k(1.97, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.56, 0.24), (0.42, 0.34, 0.26), (0.78, 0.92, 0.28), (1.56, 0.56, 0.26)]
    a.shot(0.24, 1.4, 0.24).bolt(0.27, 0.47)
    a.hit(0.24, 0.87)
    A.append(a)

    # Silent Wings: up, over them all without a sound, and down on whoever looks up
    a = Rifle("charge5", 1.52, RUNA, tail=0.50)
    a.meta["wind"] = 4.0
    a.travel = during(0.14, 1.08, 8.8)
    tail = {"thigh_L": (14, 0, 9), "shin_L": (22, 0, 0), "foot_L": (48, 0, 0), "thigh_R": (22, 0, -9), "shin_R": (34, 0, 0), "foot_R": (50, 0, 0)}

    def fly(y, p, pitch, z=0.0):
        return {**AIM, "pel": (0.0, y, z), "hip": leaning((-34, 0, 0), p), "che": leaning((-62, 0, 4), p - 6), "aim": (0, pitch)}
    a.k(0.13, "out", **{**AIM, "pel": (0.0, -0.46, 0.0), "che": (-40, 36, 4), "hip": (-28, 20, 0), "aim": (4, 20), "stock": 0.2, "look": (0, -10)})
    a.k(0.32, "out", **{**fly(1.25, 22, 12), "stock": 0.8}, legs={**tail, "thigh_L": (-52, 0, 9), "shin_L": (86, 0, 0)})
    a.k(0.47, "smooth", **fly(1.80, 62, 58), legs=tail)
    a.k(0.68, "smooth", **fly(1.88, 72, 64), legs=tail)
    a.k(0.86, "smooth", **fly(1.66, 66, 62), legs=tail)
    a.k(0.98, "smooth", **{**fly(0.80, 30, 34), "stock": 0.5}, legs={"thigh_L": (-66, 0, 9), "shin_L": (60, 0, 0), "foot_L": (10, 0, 0), "thigh_R": (-10, 0, -9), "shin_R": (56, 0, 0), "foot_R": (30, 0, 0)})
    a.k(1.10, "in", pel=(0.0, -0.44, 0.06), hip=(-22, 16, 0), che=(-34, 34, 0), look=(0, 0), r=(-80, 0.24, -0.26), aim=(8, 6), on=(1, 0.40), stock=0)
    a.k(1.20, "out", pel=(0.0, -0.50, 0.06), hip=(-22, 18, 0), che=(-34, 40, 0), look=(0, -2), r=(-82, 0.24, -0.26), aim=(8, 8), on=(1, 0.40), stock=0)
    a.k(1.52, pel=(0.0, -0.40, 0.04), hip=(-22, 13, 0), che=(-32, 28, 0), look=(0, 0), r=(-84, 0.23, -0.24), aim=(8, 8), on=(1, 0.40), stock=0)
    a.k(2.02, pose=S)
    a.front = [(0.0, "="), (0.9, "L")]
    a.stand = [(0.0, 0.46, 0.34), (0.9, 0.80, 0.40), (1.60, 0.56, 0.26)]
    for t, k in ((0.50, 1.2), (0.68, 1.2), (0.86, 1.6)):
        a.shot(t, k, 0.16)
    a.bolt(0.55, 0.665).bolt(0.73, 0.845)
    a.hit(0.50, 0.68, 0.86)
    A.append(a)

    # Feather Storm: the blade and the cloak go round three times; whoever is left at the end gets the shot
    a = Rifle("charge6", 1.52, RUNA, tail=0.45)
    a.travel = lambda t: (0.0, 0.0)
    a.k(0.125, "out", pel=(-0.04, -0.27, -0.04), r=(-42, 0.27, -0.24), aim=(-100, -6), on=(1, 0.36), che=(-64, 12, -8), hip=(-46, 6, -3), look=(-10, 0), turn=0)
    a.k(0.24, "in", pel=(0.0, -0.25, 0.03), r=(-36, 0.42, -0.24), aim=(-46, 4), on=(1, 0.28), che=(-22, 14, 6), hip=(-10, 7, 3), look=(0, 2), turn=140)
    a.k(0.50, "lin", pel=(0.0, -0.18, 0.04), r=(-34, 0.44, -0.18), aim=(-38, -4), on=(1, 0.26), che=(-18, 9, 9), hip=(-6, 5, 5), look=(0, 2), turn=580)
    a.k(0.78, "lin", pel=(0.0, -0.22, 0.03), r=(-36, 0.40, -0.18), aim=(-34, 0), on=(1, 0.28), che=(-24, 10, 7), hip=(-12, 5, 3), look=(0, 0), turn=1020)
    a.k(0.92, "out", **{**LOW, "pel": (0.0, -0.26, 0.0), "aim": (-8, 3)}, turn=1080)
    a.k(1.03, **LOW)
    a.k(1.52, **{**LOW, "pel": (0.0, -0.24, 0.0)})
    a.k(1.97, pose=S)
    a.front = [(0.0, "="), (0.80, "L")]
    a.stand = [(0.0, 0.50, 0.40), (0.80, 0.92, 0.28), (1.60, 0.56, 0.26)]
    a.shot(1.045, 2.0, 0.34).bolt(1.24, 1.48)
    a.hit(0.29, 0.48, 0.67, 1.045)
    A.append(a)

    # Helmet to Helmet: one cartridge out of the bandolier, a breath on it, into the chamber. She only needs the one
    a = Rifle("charge7", 1.66, RUNA, tail=0.50)
    carry = dict(r=(-66, 0.30, -0.46), aim=(44, -14, -20), stock=0, on=(0, 0.12))
    a.k(0.13, "out", pel=(0.0, -0.05, 0.0), hip=(-16, 1, 0), che=(-14, 6, 0), l=(-4, 0.20, -0.14), look=(0, 22), **carry)               # the bandolier
    a.k(0.18, pel=(0.0, -0.05, 0.0), hip=(-16, 1, 0), che=(-14, 7, 0), l=(-6, 0.20, -0.16), look=(0, 22), **carry)
    a.k(0.31, pel=(0.0, -0.03, -0.01), hip=(-15, -1, 0), che=(-12, 2, 0), l=(4, 0.20, 0.14), look=(0, 14), cock=0, **carry)                # her lips
    a.k(0.43, pel=(0.0, -0.03, -0.01), hip=(-15, -1, 0), che=(-12, 0, 0), l=(4, 0.20, 0.15), look=(0, 10), cock=0, **carry)
    a.k(0.57, "smooth", pel=(0.0, -0.06, 0.0), hip=(-20, 2, 0), che=(-24, 9, 0), l=(2, 0.34, -0.20), look=(0, 26), r=(-54, 0.28, -0.32), aim=(30, -14, -34), stock=0, on=(1, 0.12))
    a.k(0.62, "smooth", pel=(0.0, -0.07, 0.0), hip=(-24, 2, 0), che=(-30, 9, 1), l=(2, 0.34, -0.10), look=(0, 16), r=(-50, 0.28, -0.22), aim=(20, -14, -20), stock=0.1, on=(1, 0.16))
    a.k(0.76, "out", **AIM)
    a.k(0.955, **AIM)
    a.k(1.04, "out", **{**AIM, "pel": (0.0, -0.13, -0.10), "che": (-72, 1, -1), "hip": (-46, -1, 0)})
    a.k(1.16, "smooth", **{**AIM, "pel": (0.0, -0.12, -0.05)})
    a.k(1.38, **{**AIM, "pel": (0.0, -0.11, -0.04)})
    a.k(1.52, "smooth", **{**AIM, "pel": (0.0, -0.09, -0.03), "che": (-58, 3, 4), "aim": (2, 10), "stock": 0.15}, cock=22)                # and looks over the scope
    a.k(1.80, **{**AIM, "pel": (0.0, -0.09, -0.03), "che": (-54, 4, 3), "aim": (3, 13), "stock": 0.1}, cock=22)
    a.k(2.16, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.34, 0.24), (0.60, 0.60, 0.24), (1.72, 0.56, 0.26)]
    a.shot(0.92, 1.9, 0.36).bolt(1.18, 1.44)
    a.hit(0.92)
    A.append(a)

    # Forty-One. 0.50 is the pose she waits in, 0.50 - 0.76 is one shot (RunaKit plays it over and over while time stands almost still);
    # from 0.80 on the last one
    a = Rifle("musou", 2.50, RUNA, tail=0.50)
    fury = {**AIM, "pel": (0.0, -0.17, 0.05), "che": (-66, 7, 10)}
    a.k(0.11, "out", pel=(0.0, -0.10, 0.0), hip=(-4, 4, 0), che=(10, 8, 0), l=(-36, 0.34, -0.10), look=(0, 6), r=(-86, 0.30, -0.36), aim=(-6, -30), stock=0, on=(0, 0.40))
    a.k(0.27, "out", pel=(0.0, -0.05, -0.02), hip=(-22, -3, 0), che=(-8, -12, 3), l=(96, 0.54, -0.06), look=(0, -8), r=(-94, 0.36, -0.36), aim=(-18, -34), stock=0, on=(0, 0.40))      # the cloak thrown back
    a.k(0.45, "out", **fury)
    a.k(0.84, **fury)
    a.k(1.02, "smooth", **KNEEL)
    a.k(1.26, **{**KNEEL, "che": (-64, 9.5, 6), "aim": (0.4, 1.0)})
    a.k(1.395, **KNEEL)
    a.k(1.49, "out", **{**KNEEL, "pel": (0.0, -0.42, -0.18), "che": (-76, -4, -8), "hip": (-48, -5, -5)})
    a.k(1.72, **{**KNEEL, "pel": (0.0, -0.46, -0.13), "che": (-70, 4, 2)})
    a.k(2.02, "smooth", **{**KNEEL, "pel": (0.0, -0.45, -0.08), "che": (-56, 8, 3), "aim": (4, 14), "stock": 0.1}, cock=18)
    a.k(2.46, **{**KNEEL, "pel": (0.0, -0.42, -0.06), "che": (-52, 8, 2), "aim": (5, 16), "stock": 0.0}, cock=18)
    a.k(3.00, pose=S)
    a.stand = [(0.0, 0.50, 0.28)]
    a.steps = [("L", 0.26, 0.40, 0.13, 0.36, 4.0, 0.07)] + knee(0.84, 1.01, 2.54, 2.78)
    a.shot(0.50, 1.15, 0.20).bolt(0.575, 0.735).shot(1.36, 1.5, 0.46, jump=24)
    a.hit(1.36)
    A.append(a)
    return A


# behind the rifle, muzzle up to her left, the cloak round her
GUARD = merge(S, {"root": (0, -0.15, 0), "hips": (0, -20, 0), "spine": (14, -2, 0), "chest": (4, -4, 0), "neck": (0, 10, 0), "head": (-14, 12, 0), "upperarm_R": (-34, 16, -22),
                  "forearm_R": (-84, 0, 0), "weapon@aim": (84, -36, 0), "ikL": (1, 0.40, 0)})


def snaps(*rows, quick=0.13):
    """fn(t): from one value to the next at once, and there it stays: (t, value), ..."""
    def f(t):
        v = np.zeros(3)
        for q, x in rows:
            v = v + (np.asarray(x, float) - v) * smooth(t, q, q + quick)
        return tuple(v)
    return f


def others():
    A = []
    # she stands as still as the thing she waits for. Now and then her head snaps round and rests there
    a = Rifle("idle", 5.2, RUNA, loop=True)
    a.k(0.0, pose={})
    a.soft = False
    basics.live(a, 5.2, breath=0.8, look=0.0, sway=0.45, grip=0.5)
    a.extra += [("look", snaps((1.90, (58, 2, 0)), (3.06, (-16, 2, 0)), (4.30, (0, 0, 0)))), ("cock", snaps((3.06, (-17, 0, 0)), (4.30, (0, 0, 0)))),
                ("che", snaps((1.94, (7, 0, 0)), (3.10, (0, 0, 0)), quick=0.3))]
    A.append(a)

    # nothing to do: the rifle comes up, and she goes along the horizon with the scope, slowly; once she stops for a moment. Then she lets it
    # sink, and her head tips over to one side
    a = Rifle("idle_b", 4.4, RUNA)

    def scan(yaw, pitch=0.0):
        return {**AIM, "pel": (-0.0006 * yaw, -0.07, 0.01), "hip": (-42 + 0.55 * yaw, 2, 2), "che": (-66 + 0.95 * yaw, 5, 6), "aim": (yaw, pitch)}
    a.k(0.0, pose=S)
    a.k(0.50, "smooth", **scan(-24, 1))
    a.k(0.72, **scan(-24, 0))
    a.k(1.62, **scan(9, -2))
    a.k(1.98, **scan(10, -2))
    a.k(2.72, **scan(40, 0))
    a.k(2.90, **scan(41, 0))
    a.k(3.20, "smooth", pel=(-0.01, -0.045, 0.0), hip=(-16, 0, 0), che=(-20, 4, 0), look=(26, 2), r=(-88, 0.22, -0.18), aim=(14, 10), on=(1, 0.40), stock=0)
    a.k(4.40, pose=S)
    a.extra += [("cock", snaps((3.18, (26, 0, 0)), (3.86, (0, 0, 0)))), ("look", snaps((3.18, (8, 0, 0)), (3.86, (0, 0, 0))))]
    a.steps = []
    A.append(a)

    # stalking: low, softly, the muzzle ahead of her
    a = Gait("walk", RUNA, (0, 1.8), T=0.94, duty=0.62, stand=(0.0, 0.15), lift=0.075, bob=0.014, sway=0.020, twist=5.0, carry=0.8)
    a.k(0.0, pel=(0, -0.09, 0), hip=(-10, 5, 0), che=(-20, 14, 0), look=(0, 0), r=(-92, 0.22, -0.24), aim=(12, 14), on=(1, 0.40))
    A.append(a)
    A += basics.guarded(RUNA, GUARD, 2.3)
    A.append(basics.brake(RUNA, v=6.8))

    # low over the ground, once round, and the cloak goes with her; the rifle close to her
    a = basics.dodge(RUNA, 0.50)
    tuck = {"thigh_L": (-78, 0, 14), "shin_L": (92, 0, 0), "foot_L": (24, 0, 0), "thigh_R": (-30, 0, -14), "shin_R": (92, 0, 0), "foot_R": (34, 0, 0)}
    near = dict(r=(-46, 0.24, -0.20), aim=(34, -48), on=(1, 0.36), look=(0, 0))
    a.k(0.05, "out", pel=(0.0, -0.17, 0.06), hip=(16, 20, 4), che=(28, 34, 8), turn=20, legs=basics.LEAP, **near)
    a.k(0.13, "lin", pel=(0.0, -0.08, 0.10), hip=(10, 20, 6), che=(18, 32, 12), turn=145, legs=tuck, **near)
    a.k(0.21, "lin", pel=(0.0, -0.12, 0.10), hip=(0, 16, 2), che=(0, 28, 6), turn=285, legs=tuck, **near)
    a.k(0.27, "out", pel=(0.0, -0.24, 0.04), hip=(-16, 12, 0), che=(-24, 24, 0), turn=350, legs=basics.REACH, **near)
    a.k(0.36, "out", pel=(0.0, -0.42, -0.06), hip=(-22, 13, 0), che=(-32, 28, -2), look=(0, 0), r=(-74, 0.24, -0.24), aim=(12, 0), on=(1, 0.40), turn=360)
    a.k(0.50, pel=(0.0, -0.33, -0.02), hip=(-22, 9, 0), che=(-30, 18, 0), look=(0, 0), r=(-86, 0.22, -0.22), aim=(8, 6), on=(1, 0.40), turn=360)
    a.k(0.72, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.56, 0.30), (0.20, 0.86, 0.34), (0.54, 0.56, 0.26)]
    a.free = [(0.0, 0.27)]                      # (she turns from the very start: that is no spin on the ground)
    a.fps = 60
    A.append(a)
    # a leap back, the rifle at the hip and on them
    a = basics.dodge(RUNA, 0.50, back=True)
    hipshot = dict(r=(-82, 0.24, -0.30), aim=(6, 0), on=(1, 0.40), look=(0, 0))
    off = {"thigh_L": (-70, 20, 10), "shin_L": (46, 0, 0), "foot_L": (20, 0, 0), "thigh_R": (-68, 16, -10), "shin_R": (104, 0, 0), "foot_R": (0, 0, 0)}
    a.k(0.05, "out", pel=(0.0, -0.09, -0.02), hip=(-26, 10, 0), che=(-34, 26, 0), legs=off, **hipshot)
    a.k(0.14, "smooth", pel=(0.0, -0.05, -0.08), hip=(-26, -4, 0), che=(-34, 8, 0), legs=off, **hipshot)
    a.k(0.23, "smooth", pel=(0.0, -0.14, -0.08), hip=(-26, 0, 0), che=(-34, 14, 0), legs={**off, "thigh_L": (-58, 20, 10), "shin_L": (30, 0, 0), "foot_L": (6, 0, 0), "thigh_R": (-34, 16, -10), "shin_R": (84, 0, 0), "foot_R": (0, 0, 0)}, **hipshot)
    a.k(0.35, "out", pel=(0.0, -0.40, -0.06), hip=(-26, 14, 0), che=(-36, 32, 0), **hipshot)
    a.k(0.50, pel=(0.0, -0.32, -0.02), hip=(-26, 10, 0), che=(-34, 22, 0), **hipshot)
    a.k(0.72, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.50, 0.28), (0.18, 0.86, 0.34), (0.54, 0.56, 0.26)]
    a.free = [(0.0, 0.25)]
    a.fps = 60
    A.append(a)
    for n, yaw in (("hit", 0.0), ("hit_b", 180.0), ("hit_l", 90.0), ("hit_r", -90.0)):
        a = basics.flinch(RUNA, n, 0.45, yaw, 1.05, travel=(2.4, 15.0))
        a.extra = [q for q in a.extra if q[0] != "r"] + [("r", jolt((30.0, 0.09, -0.02), 0.0, 0.095, 0.41))]      # (the grip is close to her shoulder: it goes out, not up)
        A.append(a)

    # the rifle stands before her, butt up: two strokes through a notch in the stock, and a look over her shoulder
    a = Rifle("victory", 3.6, RUNA, loop=True)
    a.k(0.0, pel=(0.01, -0.02, 0.0), hip=(-12, 0, -1), che=(-8, 5, 0), look=(2, 26), r=(-16, 0.33, -0.27), aim=(-34, 62, 0), on=(0, 0.40), l=(22, 0.34, 0.05))
    a.soft = False
    basics.live(a, 3.6, breath=0.9, look=0.0, sway=0.4, grip=0.2)
    for t in (0.50, 1.00):
        a.extra += [("l", jolt((8.0, 0.0, 0.07), t - 0.18, t, t + 0.10)), ("l", jolt((-14.0, 0.0, -0.10), t + 0.01, t + 0.13, t + 0.42)), ("look", jolt((0.0, 3.0, 0.0), t, t + 0.12, t + 0.4)),
                    ("che", jolt((3.0, 1.5, 0.0), t, t + 0.12, t + 0.4))]
    a.extra += [("look", snaps((1.86, (62, -24, 0)), (2.78, (-22, -26, 0)), (3.28, (0, 0, 0)))), ("cock", snaps((1.86, (8, 0, 0)), (2.78, (-20, 0, 0)), (3.28, (0, 0, 0)))),
                ("che", snaps((1.90, (12, -4, 0)), (2.84, (-2, -4, 0)), (3.30, (0, 0, 0)), quick=0.3))]
    a.stand = [(0.0, 0.18, 0.30)]
    A.append(a)

    # how she waits in the fighter select: the rifle upright in the crook of her arm
    a = Rifle("pose", 4.0, RUNA, loop=True)
    a.k(0.0, pel=(-0.02, -0.03, 0.0), hip=(-20, 0, -2), che=(-22, 2, 0), look=(2, 2), r=(-66, 0.32, -0.34), aim=(-6, -76), on=(0, 0.40), l=(-28, 0.28, -0.20))
    a.soft = False
    basics.live(a, 4.0, breath=1.0, look=0.0, sway=0.6, grip=0.2)
    a.extra += [("look", snaps((1.70, (56, 0, 0)), (2.84, (0, 0, 0)))), ("cock", snaps((1.70, (12, 0, 0)), (2.84, (0, 0, 0))))]
    a.stand = [(0.0, 0.30, 0.28)]
    A.append(a)

    # overhand with the left hand, the rifle low in the right one
    a = Move("throw", 0.9, RUNA, tail=0.35)
    low = dict(on=(0, 0.40), aim=(-14, -8))
    a.k(0.12, "out", pel=(0.0, -0.10, -0.02), r=(-84, 0.30, -0.40), l=(96, 0.22, -0.46), che=(-4, 8, 0), hip=(-4, 4, 0), look=(0, 6), **low)
    a.k(0.21, "smooth", pel=(-0.02, -0.12, -0.08), r=(-80, 0.33, -0.39), l=(118, 0.54, -0.12), elL=(1, -0.4, -0.3), che=(26, 0, 5), hip=(14, 1, 2), look=(0, 0), **low)
    a.k(0.32, "smooth", pel=(-0.04, -0.14, -0.13), r=(-78, 0.34, -0.38), l=(128, 0.52, 0.20), elL=(1, -0.4, -0.3), che=(52, -10, 9), hip=(32, -3, 4), look=(0, -4), **low)
    a.k(0.44, "in", pel=(0.0, -0.20, 0.17), r=(-98, 0.36, -0.36), l=(12, 0.56, 0.24), che=(-18, 24, -4), hip=(-12, 10, 0), look=(0, 0), on=(0, 0.40), aim=(-30, -4))
    a.k(0.54, "out", pel=(0.0, -0.22, 0.20), r=(-102, 0.38, -0.36), l=(-16, 0.50, -0.24), che=(-36, 28, -6), hip=(-22, 12, 0), on=(0, 0.40), aim=(-36, -2))
    a.k(0.90, pel=(0.0, -0.13, 0.08), r=(-100, 0.24, -0.26), l=(4, 0.42, -0.30), che=(-30, 14, -2), hip=(-22, 6, 0), on=(0.3, 0.40), aim=(0, 8))
    a.k(1.25, pose=S)
    a.front = [(0.0, "="), (0.14, "L")]
    a.stand = [(0.0, 0.56, 0.26), (0.34, 0.86, 0.28), (0.98, 0.56, 0.26)]
    a.hit(0.44)
    A.append(a)
    return A


def moves():
    A = attacks() + others()
    # the rifle across her chest, the way one runs with a long gun
    base = merge(S, LEGS_NEUTRAL, {"root": (0, -0.05, 0), "hips": (6, 0, 0), "spine": (18, 0, 0), "chest": (4, 0, 0), "neck": (0, 0, 0), "head": (-20, 0, 0),
                                   "upperarm_R": (2, 6, -18), "forearm_R": (-84, 0, 0), "weapon@aim": (54, -30, 0)})
    A += basics.runs(base, 0.55, 7.2, amp=61, knee=110, arm=0, sway=("weapon@aim", 4.0), twist=11, bob=0.05)
    A += [a if a.name == "air" else lay(a) for a in basics.falls(S, rise=0.9)]             # (the rifle lies on the ground with her)
    for a in A:
        if isinstance(a, Move):
            a.limbs = left
            if not any("elR" in r[2] for r in a.rows):
                a.k(0.001, elR=ELBOW)                       # (not at 0: a blow of the combo begins where the last one is)
    return A
