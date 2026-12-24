"""The moves of No. 307, "the Nobody", with rifle and bayonet (keyed as described in moves.py): what the drill book taught him, done better than
anybody in the ranks does it. Straight lines, nothing twice, and the point is back on guard before the man falls.

Two channels more than other weapons need:

    grip    along         where along the rifle the right hand holds it: 0 the wrist of the stock (r is the hand all the same), 0.62 the barrel, when
                          he swings the butt like a club
    bolt    x, y, z       the right hand leaves the rifle where it is and works the bolt: how far from the wrist, seen from the rifle"""
import math

import numpy as np

import basics
import clearance
from gen_characters import LEGS_NEUTRAL, merge
from gen_nobody import STANCE as S
from glb import Anim, align, mat_to_quat, quat_to_mat, slerp, v3
from moves import Fall, Gait, Move, Rise, Style, _Arm, _pose, smooth
from sprint import Sprint

NOBODY = Style(S, hold=0.42, follow=(0.62, 0.40), weight=0.35, tip=1.0, lead=(0.036, 0.018))
BOTH = Style(S, hold=0.42, follow=(0.62, 0.40), weight=0.35, tip=1.0, lead=(0.036, 0.018), second="weapon_L")       # a grenade in the left hand

TUCK = {"thigh_L": (-108, 0, 8), "shin_L": (126, 0, 0), "foot_L": (24, 0, 0), "thigh_R": (-96, 0, -8), "shin_R": (128, 0, 0), "foot_R": (28, 0, 0)}
HOP = {"thigh_L": (-54, 0, 6), "shin_L": (52, 0, 0), "foot_L": (-4, 0, 0), "thigh_R": (-10, 0, -6), "shin_R": (50, 0, 0), "foot_R": (14, 0, 0)}

HOME = {"L": (0.212, 0.285, 0), "R": (-0.181, -0.226, -44)}     # where his feet stand on guard, seen from the pelvis


class Rifle(Sprint):
    """A Move in which the rifle may slide through his hands."""

    def solve(self, sk, times):
        frames = super().solve(sk, times)
        tr, k = self._tr, float(sk.gpos["head"][1]) / 1.57
        if "grip" not in tr and "bolt" not in tr:
            return frames
        at = lambda n, t: np.array(Anim.sample(tr[n], min(float(t), self.length)), float) if n in tr else np.zeros(3)
        arm, home, out = _Arm(sk), np.array(sk.local("weapon")), []
        for (L, off), t in zip(frames, times):
            d, b = float(at("grip", t)[0]), at("bolt", t)
            if abs(d) > 1e-3 or np.abs(b).max() > 1e-3:
                L = dict(L)
                G, P = _pose(sk, L, off)
                Gw, o = G["weapon"], np.array(P["weapon"])
                if np.abs(b).max() > 1e-3:                             # the rifle stays, the hand goes
                    palm = P["hand_R"] - G["hand_R"][:, 1] * sk.grip
                    arm(L, G, P, "R", palm + Gw @ (b * k), ("shaft", Gw[:, 2], False), v3(-1.0, -0.6, -0.2))
                    G, P = _pose(sk, L, off)
                    L["weapon"] = G["hand_R"].T @ Gw
                L["at:weapon"] = G["hand_R"].T @ (o - Gw[:, 2] * d * k - P["hand_R"]) if np.abs(b).max() > 1e-3 or abs(d) > 1e-3 else home
            out.append((L, off))
        return out


_aside = clearance.apply


def _apply(skel, frames, an, body, hidden=None):
    """clearance.apply looks for the rifle where the hand usually holds it; for these clips it is shown where it is."""
    if not isinstance(an, Rifle) or not any("at:weapon" in L for L, _ in frames):
        return _aside(skel, frames, an, body, hidden)
    plain = clearance._pose

    def shifted(sk, L, off):
        G, P = plain(sk, L, off)
        if "at:weapon" in L:
            P["weapon"] = P["hand_R"] + G["hand_R"] @ L["at:weapon"]
        return G, P
    clearance._pose = shifted
    try:
        return _aside(skel, frames, an, body, hidden)
    finally:
        clearance._pose = plain


clearance.apply = _apply


def way(pace, until):
    """How far the game's code has carried him by t (nobody_kit.gd, control()): pace(t) is the speed in metres a second."""
    T = np.linspace(0.0, until, 401)
    v = np.array([pace(float(t)) for t in T])
    z = np.concatenate([[0.0], np.cumsum(0.5 * (v[1:] + v[:-1]) * np.diff(T))])
    return lambda t: (0.0, float(np.interp(t, T, z)))


def steps(rows, *rest):
    """Steps set by hand (sprint.py): (foot, off, down, x, z[, yaw[, lift]]), x and z seen from the pelvis as it comes down; rest: (foot, off,
    down) back to where it stands on guard."""
    return list(rows) + [(s, t0, t1) + HOME[s] + (0.06, 0.0, True) for s, t0, t1 in rest]


# --- the drill book ------------------------------------------------------------------------------------------------------------------

def drawn(yaw=0.0, pitch=0.0, **more):
    """The rifle drawn back to the hip, the point still on the enemy."""
    return {**dict(pel=(-0.02, -0.12, -0.12), hip=(-42, 4, 0), che=(-60, 6, -3), look=(0, 0), r=(-108, 0.34, -0.25), aim=(4 + yaw, -2 + pitch), on=(1, 0.46)), **more}


def point(yaw=0.0, pitch=0.0, **more):
    """The thrust: both arms out, all of him in one line from the back heel to the tip."""
    return {**dict(pel=(0.0, -0.22, 0.28), hip=(-18, 12, 0), che=(-22, 25, -2), look=(0, 0), r=(-12, 0.52, -0.10), aim=(yaw, pitch), on=(1, 0.28)), **more}


def shouldered(**more):
    """Taking aim, the butt in the shoulder, his cheek on the wood."""
    return {**dict(pel=(-0.01, -0.08, -0.02), hip=(-34, 2, 0), che=(-44, 5, -2), look=(0, 3), r=(-28, 0.245, -0.055), aim=(0, 0), on=(1, 0.40), elR=(-1.0, -0.35, -0.2), bolt=(0, 0, 0)), **more}


def shot(a, h, pose, again=True):
    """Fires at h: the kick goes through him; again: and he works the bolt."""
    p = {**pose}
    y = p["pel"]
    a.k(h - 0.012, **p)
    a.k(h + 0.026, "out", **{**p, "pel": (y[0], y[1] + 0.004, y[2] - 0.05), "che": (p["che"][0] - 5, p["che"][1] - 9, p["che"][2] - 1), "r": (p["r"][0] - 7, p["r"][1] - 0.045, p["r"][2] + 0.02),
                              "aim": (-2, -10), "look": (0, -3)})
    if again:                                                          # up and back, home and down
        a.k(h + 0.072, "smooth", **{**p, "aim": (-1, -3, -6), "look": (0, 2), "bolt": (-0.075, 0.045, 0.085)})
        a.k(h + 0.112, "smooth", **{**p, "aim": (-3, -4, -14), "look": (0, 3), "che": (p["che"][0] - 3, p["che"][1] - 2, p["che"][2] - 1), "bolt": (-0.045, 0.085, -0.055)})
        a.k(h + 0.152, "smooth", **{**p, "aim": (-1, -1, -8), "bolt": (-0.055, 0.080, 0.085)})
        a.k(h + 0.186, "out", **{**p, "aim": (0, 0, -2), "bolt": (-0.030, 0.0, 0.040)})
        a.k(h + 0.212, "out", **p)


def attacks():
    A = []

    # 1  the long point: out and back again
    a = Rifle("atk1", 0.50, NOBODY, tail=0.38)
    a.k(0.060, "out", **drawn(pel=(-0.02, -0.09, -0.13)))
    a.k(0.150, "in", **point(pel=(0.0, -0.15, 0.26)))
    a.k(0.205, "out", **point(pel=(0.0, -0.21, 0.32), r=(-10, 0.56, -0.09), che=(-18, 27, -2)))
    a.k(0.320, pel=(-0.01, -0.16, 0.19), hip=(-34, 7, 0), che=(-46, 12, -2), r=(-82, 0.36, -0.22), aim=(3, -4), on=(1, 0.42))
    a.k(0.50, pel=(0.0, -0.12, 0.11), hip=(-26, 4, 0), che=(-36, 9, -1), r=(-86, 0.28, -0.32), aim=(4, -14), on=(1, 0.42))
    a.k(0.88, pose=S)
    a.steps = steps([("L", 0.0, 0.13, 0.12, 0.56, 0, 0.08), ("R", 0.05, 0.22, -0.12, -0.56, -38, 0.06)], ("R", 0.53, 0.66), ("L", 0.65, 0.78))
    a.hit(0.16)
    A.append(a)

    # 2  the point comes round: a slash from the right shoulder, flat and to the left
    a = Rifle("atk2", 0.52, NOBODY, tail=0.40)
    a.k(0.085, "out", pel=(-0.05, -0.12, -0.03), hip=(-38, 2, -3), che=(-62, 2, -7), look=(0, 0), r=(-80, 0.38, 0.0), aim=(-104, -30), on=(1, 0.40))
    a.k(0.175, "in", pel=(0.0, -0.18, 0.14), hip=(10, 7, 1), che=(4, 17, 2), r=(-10, 0.52, -0.14), aim=(-20, 2), on=(1, 0.36))
    a.k(0.235, "lin", pel=(0.04, -0.19, 0.18), hip=(32, 8, 3), che=(46, 18, 8), r=(36, 0.46, -0.24), aim=(66, 16), on=(1, 0.34))
    a.k(0.330, "out", pel=(0.05, -0.16, 0.15), hip=(38, 6, 3), che=(56, 13, 8), r=(54, 0.40, -0.26), aim=(98, 16), on=(1, 0.34))
    a.k(0.52, pel=(0.04, -0.14, 0.11), hip=(32, 5, 2), che=(46, 10, 6), r=(44, 0.38, -0.28), aim=(86, 6), on=(1, 0.36))
    a.k(0.92, pose=S)
    a.front = [(0.0, "="), (0.02, "L"), (0.60, "=")]
    a.stand = [(0.02, 0.62, 0.30), (0.60, None)]
    a.hit(0.18)
    A.append(a)

    # 3  over the point with the butt, into the jaw: the right foot steps through
    a = Rifle("atk3", 0.54, NOBODY, tail=0.42)
    a.k(0.080, "out", pel=(0.02, -0.17, -0.02), hip=(2, 6, 1), che=(4, 12, 1), look=(0, 0), r=(-50, 0.32, -0.26), aim=(104, -34), on=(1, 0.40))
    a.k(0.180, "in", pel=(0.0, -0.17, 0.18), hip=(36, 8, 2), che=(46, 17, 6), r=(0, 0.50, 0.0), aim=(162, -16), on=(1, 0.36))
    a.k(0.240, "lin", pel=(0.03, -0.16, 0.22), hip=(48, 7, 3), che=(66, 16, 9), r=(26, 0.50, 0.03), aim=(200, -10), on=(1, 0.36))
    a.k(0.330, "out", pel=(0.04, -0.14, 0.20), hip=(52, 5, 3), che=(74, 11, 9), r=(42, 0.44, 0.02), aim=(220, -10), on=(1, 0.36))
    a.k(0.54, pel=(0.03, -0.12, 0.14), hip=(44, 4, 2), che=(62, 9, 7), r=(34, 0.38, -0.04), aim=(200, -26), on=(1, 0.38))
    a.k(0.72, pel=(0.01, -0.09, 0.06), hip=(10, 3, 1), che=(12, 7, 2), r=(-24, 0.28, -0.20), aim=(100, -60), on=(1, 0.40))
    a.k(0.96, pose=S)
    a.front = [(0.0, "="), (0.02, "R"), (0.60, "=")]
    a.stand = [(0.02, 0.66, 0.28), (0.60, None)]
    a.hit(0.19)
    A.append(a)

    # 4  the muzzle up at his shoulder, and the bayonet down through whatever is left standing
    a = Rifle("atk4", 0.62, NOBODY, tail=0.42)
    a.k(0.125, "out", pel=(0.03, -0.01, -0.08), hip=(34, -4, 3), che=(50, -12, 6), look=(0, 6), r=(14, 0.20, 0.34), aim=(92, -98), on=(1, 0.40))
    a.k(0.235, "in", pel=(0.0, -0.25, 0.24), hip=(4, 13, 0), che=(6, 32, 0), look=(0, 3), r=(-4, 0.52, -0.22), aim=(8, 20), on=(1, 0.34))
    a.k(0.295, "lin", pel=(-0.02, -0.30, 0.27), hip=(-14, 15, -2), che=(-22, 37, -4), look=(0, 3), r=(-26, 0.48, -0.42), aim=(-26, 46), on=(1, 0.34))
    a.k(0.380, "out", pel=(-0.03, -0.29, 0.26), hip=(-20, 13, -2), che=(-34, 34, -5), look=(0, 2), r=(-42, 0.42, -0.46), aim=(-44, 48), on=(1, 0.34))
    a.k(0.62, pel=(-0.02, -0.23, 0.19), hip=(-20, 10, -1), che=(-32, 25, -4), look=(0, 1), r=(-52, 0.38, -0.44), aim=(-34, 34), on=(1, 0.36))
    a.k(1.04, pose=S)
    a.front = [(0.0, "="), (0.10, "L"), (0.70, "=")]
    a.stand = [(0.10, 0.88, 0.28), (0.70, None)]
    a.hit(0.24)
    A.append(a)

    # 5  low, then high: under the shield and over it
    a = Rifle("atk5", 0.80, NOBODY, tail=0.42)
    a.k(0.065, "out", **drawn(pitch=8, pel=(-0.02, -0.12, -0.08), che=(-58, 16, -3), r=(-106, 0.34, -0.36)))
    a.k(0.140, "in", **point(pitch=12, pel=(0.0, -0.23, 0.22), hip=(-20, 16, 0), che=(-24, 36, -2), r=(-14, 0.52, -0.28)))
    a.k(0.190, "out", **point(pitch=13, pel=(0.0, -0.32, 0.26), hip=(-18, 16, 0), che=(-20, 37, -2), r=(-12, 0.55, -0.28)))
    a.k(0.285, "smooth", **drawn(pitch=-6, pel=(-0.02, -0.17, 0.04), che=(-58, 6, -3), r=(-104, 0.34, -0.24)))
    a.k(0.380, "in", **point(pitch=-15, pel=(0.0, -0.17, 0.34), hip=(-14, 6, 0), che=(-16, 13, 0), r=(-10, 0.54, 0.06), on=(1, 0.28)))
    a.k(0.440, "out", **point(pitch=-20, pel=(0.0, -0.14, 0.39), hip=(-12, 4, 0), che=(-12, 9, 0), r=(-8, 0.56, 0.12), on=(1, 0.28), look=(0, -4)))
    a.k(0.80, pel=(0.0, -0.15, 0.24), hip=(-24, 4, 0), che=(-34, 9, -1), look=(0, 0), r=(-74, 0.32, -0.20), aim=(3, -14), on=(1, 0.42))
    a.k(1.22, pose=S)
    a.steps = steps([("L", 0.0, 0.13, 0.12, 0.56, 0, 0.07), ("R", 0.075, 0.225, -0.10, 0.04, -34, 0.09), ("L", 0.225, 0.375, 0.12, 0.62, 0, 0.08), ("R", 0.32, 0.47, -0.12, -0.56, -36, 0.05)],
                    ("R", 0.84, 0.97), ("L", 0.96, 1.10))
    a.hit(0.15, 0.39)
    A.append(a)

    # 6  he takes it by the barrel, and the butt goes round, once and two thirds
    a = Rifle("atk6", 0.92, NOBODY, tail=0.42)
    a.k(0.03, "smooth", r=(-40, 0.42, -0.02), aim=(20, -14), on=(1, 0.36), grip=0.0)
    a.k(0.115, "out", pel=(-0.04, -0.18, -0.04), hip=(-38, 4, -3), che=(-64, 6, -7), look=(0, 0), r=(-76, 0.44, 0.0), aim=(46, 6), on=(1, 0.11), grip=0.62, turn=0)
    a.k(0.235, "in", pel=(0.0, -0.17, 0.05), hip=(2, 6, 1), che=(-8, 12, 2), r=(-12, 0.58, -0.08), aim=(156, 0), on=(1, 0.11), grip=0.62, turn=70)
    a.k(0.38, "lin", pel=(0.0, -0.13, 0.06), hip=(6, 4, 2), che=(4, 8, 4), r=(-6, 0.60, -0.04), aim=(166, -2), on=(1, 0.11), turn=215)
    a.k(0.51, "lin", pel=(0.0, -0.18, 0.08), hip=(10, 5, 2), che=(12, 10, 5), r=(4, 0.60, -0.10), aim=(180, 2), on=(1, 0.11), turn=338)
    a.k(0.60, "out", pel=(0.04, -0.21, 0.10), hip=(34, 6, 3), che=(54, 12, 8), r=(50, 0.52, -0.14), aim=(262, 4), on=(1, 0.11), grip=0.62, turn=360)
    a.k(0.70, pel=(0.04, -0.18, 0.09), hip=(38, 5, 3), che=(60, 10, 8), r=(62, 0.44, -0.16), aim=(296, 2), on=(1, 0.12), grip=0.56)
    a.k(0.92, "smooth", pel=(0.0, -0.10, 0.03), hip=(-2, 3, 0), che=(-4, 8, 1), r=(-44, 0.30, -0.26), aim=(356, -18), on=(1, 0.42), grip=0.0)
    a.k(1.34, pose=S, grip=0.0)
    a.steps = steps([("R", 0.10, 0.285, 0.08, 0.18, 130, 0.07, -0.16), ("L", 0.30, 0.475, 0.12, 0.36, 8, 0.08, -0.36)], ("L", 0.86, 0.99), ("R", 0.98, 1.10))
    a.hit(0.24, 0.38, 0.52)
    A.append(a)

    # 7  Last Round: a thrust to the hilt - and a shot to get the blade out again
    a = Rifle("atk7", 1.16, NOBODY, tail=0.42)
    a.k(0.095, "out", **drawn(pel=(-0.02, -0.10, -0.16), hip=(-46, 4, 0), che=(-66, 5, -4)), grip=0.0)
    a.k(0.182, "in", **point(pel=(0.0, -0.17, 0.36), hip=(-14, 14, 0), che=(-16, 28, 0), r=(-10, 0.54, -0.08), on=(1, 0.26)))
    a.k(0.245, "out", **point(pel=(0.0, -0.27, 0.43), hip=(-12, 14, 0), che=(-12, 30, 0), r=(-8, 0.57, -0.07), on=(1, 0.26)))
    a.k(0.40, pel=(0.0, -0.25, 0.38), hip=(-18, 11, 0), che=(-24, 21, -1), look=(0, 2), r=(-22, 0.46, -0.06), aim=(0, -4), on=(1, 0.32))
    a.k(0.515, pel=(0.0, -0.25, 0.37), hip=(-20, 10, 0), che=(-27, 20, -1), look=(0, 3), r=(-26, 0.45, -0.05), aim=(0, -4), on=(1, 0.32))
    a.k(0.565, "out", pel=(-0.01, -0.13, 0.06), hip=(-32, -4, 0), che=(-50, -10, -5), look=(0, -5), r=(-64, 0.34, -0.02), aim=(-4, -30), on=(1, 0.38))
    a.k(0.66, "out", pel=(-0.01, -0.10, -0.02), hip=(-34, -5, 0), che=(-54, -12, -5), look=(0, -4), r=(-72, 0.32, 0.02), aim=(-6, -38), on=(1, 0.40))
    a.k(0.86, pel=(0.0, -0.10, 0.0), hip=(-28, 0, 0), che=(-42, -1, -3), look=(0, 0), r=(-80, 0.27, -0.16), aim=(0, -24), on=(1, 0.42))
    a.k(1.16, pel=(0.0, -0.08, 0.01), hip=(-20, 1, 0), che=(-30, 5, -1), r=(-85, 0.24, -0.33), aim=(4, -20), on=(1, 0.42))
    a.k(1.58, pose=S)
    a.steps = steps([("L", 0.0, 0.165, 0.12, 0.66, 0, 0.09), ("R", 0.045, 0.25, -0.12, -0.60, -36, 0.07), ("L", 0.52, 0.65, 0.13, 0.36, 0, 0.09), ("R", 0.60, 0.72, -0.12, -0.36, -40, 0.06)],
                    ("R", 1.20, 1.32), ("L", 1.32, 1.44))
    a.hit(0.19, 0.53)
    A.append(a)

    # C1  Butt Stroke: from the ground up, under the chin
    a = Rifle("charge1", 0.86, NOBODY, tail=0.42)
    a.k(0.135, "out", pel=(-0.05, -0.20, -0.03), hip=(-36, 16, -2), che=(-56, 36, -5), look=(0, -4), r=(-94, 0.36, -0.50), aim=(16, -44), on=(1, 0.42))
    a.k(0.225, "in", pel=(-0.01, -0.15, 0.08), hip=(-6, 8, 0), che=(-8, 16, 0), look=(0, -4), r=(-40, 0.44, -0.40), aim=(10, -124), on=(1, 0.42))
    a.k(0.290, "lin", pel=(0.0, -0.06, 0.19), hip=(18, -3, 0), che=(26, -4, 4), look=(0, -6), r=(-4, 0.48, -0.02), aim=(6, -194), on=(1, 0.40))
    a.k(0.365, "out", pel=(0.0, 0.05, 0.23), hip=(28, -10, 1), che=(42, -22, 5), look=(0, -16), r=(6, 0.36, 0.30), aim=(4, -242), on=(1, 0.40))
    a.k(0.58, pel=(0.0, 0.0, 0.18), hip=(24, -6, 1), che=(36, -13, 4), look=(0, -10), r=(4, 0.34, 0.24), aim=(4, -230), on=(1, 0.40))
    a.k(0.86, pel=(0.0, -0.09, 0.08), hip=(2, 2, 0), che=(0, 5, 0), look=(0, -2), r=(-34, 0.30, 0.0), aim=(6, -104), on=(1, 0.42))
    a.k(1.28, pose=S)
    a.steps = steps([("L", 0.04, 0.15, 0.12, 0.26, 6, 0.06), ("R", 0.11, 0.285, -0.10, 0.34, -10, 0.13), ("L", 0.25, 0.38, 0.12, -0.32, 30, 0.08)], ("R", 0.80, 0.94), ("L", 0.94, 1.08))
    a.hit(0.29)
    A.append(a)

    # C2  Bayonet Drill: in, out, in, out - high, low, left, right - and one with everything he has
    a = Rifle("charge2", 1.46, NOBODY, tail=0.42)
    a.travel = way(lambda t: 12.0 if 0.93 < t < 1.07 else (2.2 if t < 0.9 else 0.0), 1.07)
    a.k(0.085, "out", **drawn(pel=(-0.02, -0.16, -0.08)))
    t, hits = 0.12, []
    where = ((0, 4, 0.0), (11, -9, 0.06), (-12, 7, -0.06), (8, 13, -0.12), (-8, -11, 0.07), (1, 1, 0.0))
    for i, (y, p, h) in enumerate(where):
        a.k(t + 0.050, "snap", **point(yaw=y, pitch=p, pel=(0.0, -0.20, 0.17), hip=(-16, 10, 0), che=(-20, 20 + 0.4 * p, -1), r=(-14 + 0.4 * y, 0.51, -0.11 + h)))
        hits.append(round(t + 0.05, 3))
        if i < 5:
            n = where[i + 1]
            a.k(t + 0.112, "smooth", **drawn(yaw=n[0] * 0.5 - 2, pitch=n[1] * 0.6, pel=(-0.01, -0.17, 0.02), hip=(-34, 6, 0), che=(-50, 9 + 0.3 * n[1], -2), r=(-98, 0.33, -0.22 + 0.5 * n[2])))
        t += 0.135
    a.k(0.925, "out", **drawn(pel=(-0.03, -0.13, -0.12), hip=(-48, 8, 0), che=(-70, 10, -5), r=(-114, 0.36, -0.26), aim=(5, 0)))
    a.k(1.01, "smooth", pel=(-0.01, -0.09, 0.16), hip=(-30, 10, 0), che=(-44, 18, -2), r=(-80, 0.42, -0.18), aim=(3, 0), on=(1, 0.38))
    a.k(1.078, "in", **point(pel=(0.0, -0.16, 0.46), hip=(-10, 14, 0), che=(-12, 30, 0), r=(-8, 0.55, -0.08), on=(1, 0.26)))
    a.k(1.15, "out", **point(pel=(0.0, -0.31, 0.58), hip=(-8, 16, 0), che=(-6, 33, 0), r=(-7, 0.57, -0.08), on=(1, 0.26)))
    a.k(1.46, pel=(0.0, -0.25, 0.42), hip=(-22, 10, 0), che=(-30, 20, -1), r=(-56, 0.38, -0.20), aim=(2, -4), on=(1, 0.38))
    a.k(1.88, pose=S)
    a.steps = steps([("L", 0.02, 0.155, 0.11, 0.42, 0, 0.05), ("R", 0.17, 0.29, -0.10, -0.24, -36, 0.04), ("L", 0.30, 0.425, 0.11, 0.42, 0, 0.05), ("R", 0.44, 0.56, -0.10, -0.24, -36, 0.04),
                     ("L", 0.57, 0.695, 0.11, 0.42, 0, 0.05), ("R", 0.71, 0.83, -0.10, -0.22, -36, 0.04), ("L", 0.92, 1.07, 0.12, 0.74, 0, 0.12), ("R", 0.955, 1.16, -0.12, -0.66, -36, 0.09)],
                    ("R", 1.50, 1.63), ("L", 1.62, 1.76))
    a.sprint(0.91, 1.17, 0.30)
    a.hit(*hits, 1.085)
    A.append(a)

    # C3  Stick Grenade: out of the belt, the cord, and over
    a = Rifle("charge3", 1.12, BOTH, tail=0.40)
    a.show("weapon_L", (0.0, False), (0.12, True), (0.495, False))
    side = dict(r=(-88, 0.32, -0.40), aim=(-6, -14), on=(0, 0.42))
    a.k(0.115, "out", pel=(0.0, -0.06, 0.0), hip=(-6, 3, 1), che=(-4, 10, 3), look=(18, 22), l=(52, 0.24, -0.50), aimL=(20, 74), openL=0.3, **side)
    a.k(0.225, "smooth", pel=(0.0, -0.05, 0.0), hip=(-10, 1, 0), che=(-14, 5, 0), look=(-2, 14), l=(-2, 0.30, -0.10), aimL=(-34, -66), openL=0.0, **side)
    a.k(0.270, "out", pel=(0.0, -0.05, -0.01), hip=(-6, 1, 0), che=(-4, 2, 1), look=(0, 8), l=(20, 0.36, -0.02), aimL=(0, -80), openL=0.0, **side)
    a.k(0.370, "out", pel=(0.02, -0.14, -0.13), hip=(36, -2, 4), che=(56, -11, 9), look=(0, -4), l=(130, 0.42, 0.18), aimL=(176, -42), elL=(1, 0.25, -0.3), openL=0.0, r=(-46, 0.44, -0.24), aim=(6, -24), on=(0, 0.42))
    a.k(0.485, "in", pel=(0.0, -0.16, 0.18), hip=(-14, 10, -2), che=(-18, 19, -4), look=(0, -4), l=(10, 0.44, 0.34), aimL=(10, -34), elL=(1, 0.6, 0.4), openL=0.4, r=(-96, 0.38, -0.34), aim=(-26, -2), on=(0, 0.42))
    a.k(0.575, "out", pel=(0.0, -0.20, 0.23), hip=(-30, 14, -3), che=(-46, 32, -8), look=(0, -3), l=(-30, 0.45, -0.24), aimL=(-30, 40), openL=0.9, r=(-112, 0.40, -0.36), aim=(-50, 4), on=(0, 0.42))
    a.k(0.78, pel=(0.0, -0.14, 0.13), hip=(-24, 8, -1), che=(-34, 17, -4), look=(0, -1), l=(-14, 0.38, -0.30), aimL=(0, 20), openL=0.6, r=(-98, 0.32, -0.34), aim=(-18, -10), on=(0.0, 0.42))
    a.k(1.12, pel=(0.0, -0.08, 0.04), hip=(-18, 2, 0), che=(-28, 8, -1), look=(0, 0), r=(-88, 0.25, -0.36), aim=(2, -20), on=(1, 0.42), openL=0.0)
    a.k(1.52, pose=S, openL=0.0)
    a.front = [(0.0, "="), (0.30, "R"), (0.86, "=")]
    a.stand = [(0.30, 0.78, 0.28), (0.86, None)]
    a.hit(0.49)
    A.append(a)

    # C4  Trench Sweep: the rifle by its barrel, four times round, low to high, and the butt comes straight down
    a = Rifle("charge4", 1.44, NOBODY, tail=0.44)
    a.k(0.03, "smooth", r=(-44, 0.42, -0.06), aim=(18, -12), on=(1, 0.36), grip=0.0)
    a.k(0.13, "out", pel=(-0.05, -0.27, -0.04), hip=(-40, 8, -3), che=(-68, 14, -8), look=(0, 0), r=(-78, 0.44, -0.10), aim=(46, 0), on=(1, 0.11), grip=0.62, turn=0)
    a.k(0.27, "in", pel=(0.0, -0.27, 0.04), hip=(2, 9, 1), che=(-6, 19, 3), r=(-10, 0.60, -0.24), aim=(158, -12), on=(1, 0.11), grip=0.62, turn=100)
    a.k(0.58, "lin", pel=(0.0, -0.19, 0.06), hip=(4, 6, 2), che=(0, 11, 4), r=(-8, 0.61, -0.12), aim=(164, -4), on=(1, 0.11), turn=725)
    a.k(0.89, "lin", pel=(0.0, -0.12, 0.08), hip=(6, 2, 2), che=(4, 3, 4), r=(-6, 0.60, 0.04), aim=(168, 6), on=(1, 0.11), turn=1330)
    a.k(1.02, "out", pel=(0.0, -0.01, 0.04), hip=(-4, -8, 0), che=(-6, -22, 0), look=(0, 12), r=(-14, 0.14, 0.42), aim=(178, 128), on=(1, 0.11), grip=0.62, turn=1440)
    a.k(1.122, "in", pel=(0.0, -0.36, 0.28), hip=(0, 18, 0), che=(2, 46, 0), look=(0, 2), r=(-6, 0.52, -0.28), aim=(180, -32), on=(1, 0.11), grip=0.62, turn=1440)
    a.k(1.20, "out", pel=(0.0, -0.40, 0.28), hip=(0, 20, 0), che=(2, 50, 0), look=(0, 2), r=(-6, 0.50, -0.30), aim=(180, -36), on=(1, 0.11), grip=0.62, turn=1440)
    a.k(1.40, pel=(0.0, -0.30, 0.18), hip=(-6, 13, 0), che=(-8, 32, 0), look=(0, 1), r=(-26, 0.40, -0.32), aim=(180, -66, 60), on=(1, 0.12), grip=0.50, turn=1440)
    a.k(1.60, pel=(0.0, -0.14, 0.05), hip=(-12, 5, 0), che=(-18, 13, 0), look=(0, 0), r=(-66, 0.28, -0.32), aim=(182, -122, 150), on=(1, 0.30), grip=0.08, turn=1440)
    a.k(1.88, pose=S, grip=0.0)
    a.high = 0.13
    a.steps = steps([("R", 0.985, 1.11, -0.13, 0.42, -6, 0.13)], ("R", 1.48, 1.62), ("L", 1.61, 1.74))
    a.hit(0.28, 0.46, 0.64, 0.82, 1.13)
    A.append(a)

    # C5  Five Rounds: down on one knee, shot, bolt, shot, bolt ... as fast as the book allows, and a little faster
    a = Rifle("charge5", 1.62, NOBODY, tail=0.42)
    knee = shouldered(pel=(-0.02, -0.46, -0.02), hip=(-34, 6, 0), che=(-44, 10, -2), elL=(0.35, -1.0, 0.1))
    a.k(0.13, "out", pel=(-0.01, -0.24, -0.02), hip=(-30, 6, 0), che=(-38, 12, -1), look=(0, 2), r=(-50, 0.27, -0.16), aim=(3, -14), on=(1, 0.41), bolt=(0, 0, 0))
    a.k(0.235, "out", **knee)
    hits = [round(0.30 + 0.24 * i, 3) for i in range(5)]
    for i, h in enumerate(hits):
        shot(a, h, knee, again=i < 4)
    a.k(1.36, "smooth", **knee)
    a.k(1.62, pel=(-0.01, -0.22, 0.0), hip=(-26, 4, 0), che=(-34, 10, -1), look=(0, 0), r=(-68, 0.25, -0.24), aim=(3, -18), on=(1, 0.42), bolt=(0, 0, 0))
    a.k(2.04, pose=S)
    a.front = [(0.0, "="), (0.04, "L"), (1.70, "=")]
    a.stand = [(0.04, 0.66, 0.26), (1.70, None)]
    a.hit(*hits)
    A.append(a)

    # C6  Over the Top: out of the trench and across no man's land behind the point of the bayonet
    a = Rifle("charge6", 1.10, NOBODY, tail=0.44)
    a.travel = way(lambda t: 17.0 * smooth(t, 0.20, 0.28) * (1.0 - smooth(t, 0.66, 0.76)), 0.76)
    level = dict(hip=(-20, 20, 0), che=(-24, 38, -2), look=(0, 0), r=(-72, 0.30, -0.26), aim=(2, 2), on=(1, 0.42))
    a.k(0.13, "out", pel=(0.0, -0.36, -0.10), hip=(-26, 20, 0), che=(-34, 40, -2), look=(0, -4), r=(-96, 0.32, -0.32), aim=(4, -2), on=(1, 0.44))
    a.k(0.27, "in", pel=(0.0, -0.16, 0.12), **level)
    a.k(0.62, "lin", pel=(0.0, -0.14, 0.14), **level)
    a.k(0.675, "smooth", **drawn(pel=(-0.01, -0.12, 0.12), hip=(-36, 12, 0), che=(-52, 18, -3), r=(-104, 0.34, -0.26), aim=(3, 0)))
    a.k(0.745, "in", **point(pel=(0.0, -0.18, 0.42), hip=(-10, 15, 0), che=(-10, 33, 0), r=(-8, 0.55, -0.08), on=(1, 0.26)))
    a.k(0.83, "out", **point(pel=(0.0, -0.31, 0.50), hip=(-8, 16, 0), che=(-6, 34, 0), r=(-7, 0.57, -0.08), on=(1, 0.26)))
    a.k(1.10, pel=(0.0, -0.25, 0.38), hip=(-20, 10, 0), che=(-28, 21, -1), look=(0, 0), r=(-50, 0.40, -0.18), aim=(2, -4), on=(1, 0.36))
    a.k(1.54, pose=S)
    a.steps = steps([("L", 0.19, 0.305, 0.09, 0.42, 0, 0.12), ("R", 0.235, 0.42, -0.09, 0.44, -4, 0.2), ("L", 0.352, 0.535, 0.09, 0.44, 0, 0.2), ("R", 0.466, 0.645, -0.09, 0.42, -6, 0.2),
                     ("L", 0.580, 0.745, 0.11, 0.78, 0, 0.14), ("R", 0.70, 0.84, -0.12, -0.60, -34, 0.05)], ("R", 1.16, 1.28), ("L", 1.28, 1.40))
    a.sprint(0.19, 0.72, 0.46)
    beat = math.pi / 0.115
    on_run = lambda t: smooth(t, 0.24, 0.32) * (1.0 - smooth(t, 0.62, 0.70))
    a.extra += [("pel", lambda t: (0.015 * math.cos(beat * (t - 0.33)) * on_run(t), 0.018 * math.cos(2 * beat * (t - 0.36)) * on_run(t), 0.0)),
                ("hip", lambda t: (-10.0 * math.cos(beat * (t - 0.305)) * on_run(t), 0.0, 3.0 * math.cos(beat * (t - 0.34)) * on_run(t))),
                ("che", lambda t: (7.0 * math.cos(beat * (t - 0.32)) * on_run(t), 0.0, 0.0)), ("aim", lambda t: (0.0, 2.0 * math.cos(2 * beat * (t - 0.40)) * on_run(t), 0.0))]
    a.hit(0.24, 0.75)
    A.append(a)

    # C7  Bundle Charge: six heads wired round one stick; once round with it, and flat behind whatever is left
    a = Rifle("charge7", 1.60, BOTH, tail=0.44)
    for t, s in ((0.0, 0.001), (0.139, 0.001), (0.14, 1.5), (0.855, 1.5), (0.856, 0.001)):
        a.key(t, {"scale:weapon_L": (s, 0, 0)}, "lin")
    a.k(0.135, "out", pel=(0.0, -0.08, 0.0), hip=(-4, 4, 2), che=(0, 14, 5), look=(20, 24), l=(56, 0.25, -0.50), aimL=(20, 74), openL=0.3, **side)
    a.k(0.30, "smooth", pel=(0.0, -0.06, 0.0), hip=(-10, 2, 0), che=(-14, 7, 0), look=(-2, 16), l=(2, 0.34, -0.14), aimL=(-30, -64), openL=0.0, **side)
    a.k(0.37, "out", pel=(0.0, -0.08, -0.02), hip=(-2, 2, 0), che=(4, 4, 2), look=(2, 8), l=(30, 0.42, -0.10), aimL=(10, -60), openL=0.0, **side)
    a.k(0.52, "smooth", pel=(0.05, -0.25, -0.05), hip=(44, 8, 5), che=(70, 16, 10), look=(0, 0), l=(126, 0.52, -0.42), aimL=(150, 24), openL=0.0, r=(-10, 0.46, -0.16), aim=(20, -30), on=(0, 0.42), turn=0)
    a.k(0.66, "in", pel=(0.0, -0.21, 0.02), hip=(20, 6, 3), che=(34, 10, 9), l=(100, 0.58, -0.14), aimL=(104, 4), openL=0.0, r=(-72, 0.50, -0.18), aim=(-84, -10), on=(0, 0.42), turn=-120)
    a.k(0.845, "lin", pel=(-0.01, -0.12, 0.20), hip=(-14, 4, -2), che=(-18, 6, -5), l=(18, 0.52, 0.26), aimL=(18, -30), openL=0.3, r=(-108, 0.44, -0.26), aim=(-140, 0), on=(0, 0.42), turn=-360)
    a.k(0.93, "out", pel=(-0.02, -0.20, 0.24), hip=(-32, 12, -3), che=(-52, 26, -8), look=(0, -6), l=(-34, 0.44, -0.10), aimL=(-30, 20), openL=0.9, r=(-118, 0.42, -0.30), aim=(-160, 6), on=(0, 0.42), turn=-360)
    duck = dict(pel=(0.0, -0.50, 0.02), hip=(-20, 26, 0), che=(-26, 66, 0), look=(10, 44), l=(6, 0.20, 0.17), aimL=(-60, 0), elL=(0.8, 0.5, 0.6), r=(-58, 0.24, -0.28), aim=(30, -52), on=(0, 0.42), turn=-360)
    a.k(1.10, "smooth", openL=0.7, **duck)
    a.k(1.32, openL=0.7, **{**duck, "pel": (0.0, -0.53, 0.02), "che": (-26, 70, 0)})
    a.k(1.60, pel=(0.0, -0.26, 0.02), hip=(-18, 12, 0), che=(-26, 28, 0), look=(0, 4), l=(20, 0.40, -0.20), aimL=(4, -20), r=(-80, 0.24, -0.34), aim=(8, -28), on=(0.6, 0.42), openL=0.2, turn=-360)
    a.k(2.04, pose=S, openL=0.0)
    a.stand = [(0.40, 0.50, 0.34), (0.72, 0.74, 0.30), (1.0, 0.46, 0.34), (1.62, None)]
    a.front = [(0.0, "="), (0.72, "R"), (1.62, "=")]
    a.hit(0.85)
    A.append(a)

    # Fury, Mutiny: the red rag on the rifle goes up, and up again, and they come over; two volleys, and he goes first
    a = Rifle("musou", 2.70, NOBODY, tail=0.5)
    a.travel = way(lambda t: 9.0 if 2.02 < t < 2.24 else 0.0, 2.24)
    for h, y in ((0.28, 26), (0.58, -30), (0.88, 0)):                   # to those on the left, to those on the right, to all of them
        a.k(h - 0.13, "smooth" if h > 0.3 else "out", pel=(0.0, -0.13, -0.01), hip=(0.4 * y, 4, 0), che=(0.7 * y - 6, 8, 0), look=(y, 2), r=(-40 + 0.5 * y, 0.32, 0.12), aim=(y - 10, -66), on=(0, 0.42),
            l=(40 + 0.7 * y, 0.46, -0.06), openL=0.6)
        a.k(h - 0.005, "in", pel=(0.0, 0.03, 0.02), hip=(0.4 * y, -4, 0), che=(0.8 * y - 10, -14, -3), look=(y, -14), r=(-30 + 0.6 * y, 0.16, 0.62), aim=(y - 6, -84), on=(0, 0.42), l=(30 + 0.8 * y, 0.28, 0.02), openL=0.1)
        a.k(h + 0.07, "out", pel=(0.0, 0.0, 0.01), hip=(0.4 * y, -3, 0), che=(0.8 * y - 10, -12, -3), look=(y, -12), r=(-30 + 0.6 * y, 0.17, 0.59), aim=(y - 6, -80), on=(0, 0.42), l=(30 + 0.8 * y, 0.27, 0.0), openL=0.1)
    volley = shouldered(pel=(-0.01, -0.13, -0.02))
    a.k(1.22, "out", openL=0.0, **volley)
    shot(a, 1.40, volley)
    shot(a, 1.82, volley, again=False)
    a.k(1.92, "smooth", openL=0.0, **volley)
    a.k(2.05, "out", **drawn(pel=(-0.03, -0.13, -0.14), hip=(-48, 8, 0), che=(-70, 9, -5), r=(-112, 0.36, -0.26), aim=(5, 0)), bolt=(0, 0, 0))
    a.k(2.18, "smooth", pel=(-0.01, -0.10, 0.16), hip=(-30, 10, 0), che=(-44, 18, -2), r=(-82, 0.42, -0.18), aim=(3, 0), on=(1, 0.38))
    a.k(2.262, "in", **point(pel=(0.0, -0.17, 0.46), hip=(-10, 14, 0), che=(-12, 31, 0), r=(-8, 0.55, -0.08), on=(1, 0.26)))
    a.k(2.34, "out", **point(pel=(0.0, -0.31, 0.56), hip=(-8, 16, 0), che=(-6, 34, 0), r=(-7, 0.57, -0.08), on=(1, 0.26)))
    a.k(2.70, pel=(0.0, -0.26, 0.42), hip=(-20, 10, 0), che=(-28, 21, -1), r=(-50, 0.40, -0.18), aim=(2, -4), on=(1, 0.36))
    a.k(3.20, pose=S)
    a.steps = steps([("R", 0.05, 0.17, -0.13, -0.06, -14, 0.04), ("L", 0.98, 1.14, 0.15, 0.30, -6, 0.06), ("R", 1.02, 1.20, -0.13, -0.30, -46, 0.05), ("L", 1.98, 2.09, 0.12, 0.34, 0, 0.08),
                     ("R", 2.03, 2.15, -0.10, 0.10, -20, 0.09), ("L", 2.12, 2.24, 0.12, 0.74, 0, 0.09), ("R", 2.17, 2.33, -0.12, -0.62, -36, 0.08)], ("R", 2.80, 2.93), ("L", 2.92, 3.06))
    a.hit(0.28, 0.58, 0.88, 1.40, 1.82, 2.27)
    A.append(a)
    return A


# wood and steel slantwise before him
GUARD = dict(pel=(0.0, -0.17, -0.03), hip=(-10, 6, 0), che=(-10, 17, 0), look=(0, 0), r=(-44, 0.40, -0.08), aim=(70, -34), on=(1, 0.52))


class Roll(Rifle):
    """Head over heels: what is lowest of him touches the ground, not less and not more."""

    def solve(self, sk, times):
        rows, self.steps = self.steps, None
        frames = super().solve(sk, times)
        self.steps = rows
        t0, t1 = self.free[0]
        low = np.zeros(len(frames))
        for i, ((L, off), t) in enumerate(zip(frames, times)):
            if t0 <= t <= t1:
                G, P = _pose(sk, L, off)
                low[i] = Fall._lowest(sk, G, P) * smooth(float(t), t0, t0 + 0.05) * (1.0 - smooth(float(t), t1 - 0.04, t1))
        return self.tread(sk, [(L, np.asarray(off, float) - v3(0, d, 0)) for (L, off), d in zip(frames, low)], times)


def others():
    A = [basics.idle(NOBODY)]
    a = Gait("walk", NOBODY, (0, 1.7), T=0.92, duty=0.60, stand=(0.0, 0.17), lift=0.08, bob=0.020, sway=0.026, twist=5.0)
    a.k(0.0, pel=(0, -0.035, 0), hip=(0, 2, 0), che=(-4, 5, 0), look=(0, 0), r=(-62, 0.28, -0.42), aim=(30, -30), on=(1, 0.42))
    A.append(a)
    # hidden: heels together, the rifle before the chest, one of them - only that his head hangs a little
    a = Move("hide", 5.2, NOBODY, loop=True)
    a.k(0.0, pel=(0.0, 0.0, 0.0), hip=(0, -1, 0), che=(0, -1, 0), look=(0, 11), r=(-34, 0.24, -0.34), aim=(64, -52), on=(1, 0.42))
    a.soft = False
    basics.live(a, 5.2, breath=0.7, look=0.0, sway=0.25, grip=0.25)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.0, 0.17)]
    A.append(a)
    # in step with all the others, legs like a pair of compasses
    a = Gait("march", NOBODY, (0, 2.4), T=0.74, duty=0.55, stand=(0.0, 0.15), lift=0.08, bob=0.016, sway=0.016, twist=6.0, carry=0.8)
    a.k(0.0, pel=(0, -0.01, 0), hip=(0, 0, 0), che=(0, 0, 0), look=(0, 10), r=(-34, 0.25, -0.33), aim=(62, -52), on=(1, 0.42))
    A.append(a)
    G = basics.guarded(NOBODY, {}, 2.4)
    for a in G:
        a.rows = [(0.0, "smooth", GUARD)]
    A += G
    A.append(basics.brake(NOBODY, v=7.2))

    # over the shoulder, the rifle along the body
    a = basics.dodge(NOBODY, 0.50)
    a.__class__ = Roll
    hug = dict(r=(-24, 0.24, -0.16), aim=(40, -30), on=(1, 0.40))
    a.k(0.06, "out", pel=(0.0, -0.24, 0.10), hip=(-6, 40, 0), che=(-8, 74, 0), look=(0, 0, 0.3), legs=basics.LEAP, **hug)
    a.k(0.14, "lin", pel=(0.0, -0.50, 0.16), hip=(-6, 118, 0), che=(-10, 172, 0), look=(0, 0, 0.0), legs=TUCK, **hug)
    a.k(0.25, "lin", pel=(0.0, -0.62, 0.20), hip=(-4, 262, 0), che=(-8, 318, 0), look=(0, 0, 0.0), legs=TUCK, **hug)
    a.k(0.36, "out", pel=(0.0, -0.44, 0.12), hip=(-8, 376, 0), che=(-14, 406, 0), look=(0, 0, 0.6), r=(-60, 0.28, -0.24), aim=(16, -18), on=(1, 0.42), legs={"thigh_L": (-86, 0, 8), "shin_L": (92, 0, 0), "foot_L": (0, 0, 0), "thigh_R": (-20, 0, -8), "shin_R": (100, 0, 0), "foot_R": (20, 0, 0)})
    a.k(0.50, pel=(0.0, -0.20, 0.04), hip=(-14, 366, 0), che=(-24, 376, 0), look=(0, 0), r=(-80, 0.25, -0.32), aim=(6, -20), on=(1, 0.42))
    a.k(0.72, pose=S)
    a.stand = [(0.0, 0.55, 0.26)]
    a.front = [(0.0, "L")]
    a.free = [(0.03, 0.37)]
    a.steps = steps([], ("R", 0.44, 0.56), ("L", 0.56, 0.68))
    A.append(a)
    # a spring back, the point stays on them
    a = basics.dodge(NOBODY, 0.50, back=True)
    a.k(0.05, "out", pel=(0.0, -0.17, 0.0), hip=(-26, 8, 0), che=(-34, 20, 0), look=(0, 0), r=(-70, 0.32, -0.22), aim=(3, -4), on=(1, 0.42))
    a.k(0.13, pel=(0.0, 0.0, -0.04), hip=(-26, 4, 0), che=(-34, 16, 0), look=(0, 0), r=(-60, 0.38, -0.18), aim=(2, 0), on=(1, 0.40))
    a.k(0.22, "in", pel=(0.0, -0.13, -0.02), hip=(-26, 12, 0), che=(-34, 26, 0), look=(0, 0), r=(-64, 0.36, -0.22), aim=(2, 0), on=(1, 0.40))
    a.k(0.34, "out", pel=(0.0, -0.29, 0.03), hip=(-26, 14, 0), che=(-36, 28, 0), look=(0, 0), r=(-74, 0.32, -0.28), aim=(3, -4), on=(1, 0.42))
    a.k(0.72, pose=S)
    a.steps = steps([("R", 0.015, 0.19, -0.11, -0.30, -38, 0.17), ("L", 0.04, 0.245, 0.12, 0.08, 0, 0.17), ("R", 0.25, 0.37, -0.11, -0.36, -38, 0.06)], ("L", 0.46, 0.58), ("R", 0.57, 0.69))
    A.append(a)
    for n, yaw in (("hit", 0.0), ("hit_b", 180.0), ("hit_l", 90.0), ("hit_r", -90.0)):
        A.append(basics.flinch(NOBODY, n, 0.45, yaw, 1.05, travel=(2.6, 16.0)))
    A += [victory(), restless(), throw()]
    return A


def grounded(x, z, up=0.40, pitch=-89.0):
    """The butt on the ground at x, z, the right hand `up` from the wrist of the stock. For shoulders at 1.36 m or so."""
    return dict(r=(math.degrees(math.atan2(x, z)), math.hypot(x, z), 0.40 + up - 1.36), aim=(8, pitch), on=(0, 0.42), grip=up)


def victory():
    """The rifle grounded; he looks at the letters he would not burn, puts them back, and lifts the rifle with the rest of them."""
    a = Rifle("victory", 6.0, NOBODY, loop=True)
    ground = grounded(-0.33, 0.12, 0.46)
    ease = dict(pel=(0.02, -0.02, 0.0), hip=(-3, 0, 2), che=(-2, -1, 0), look=(4, 2), l=(64, 0.24, -0.56), openL=0.5, **ground)
    a.k(0.0, **ease)
    a.k(0.7, pel=(0.025, -0.025, 0.0), hip=(-2, 1, 2), che=(0, 5, 1), look=(4, 26), l=(-8, 0.19, -0.18), openL=0.2, **ground)
    a.k(1.9, pel=(0.025, -0.028, 0.0), hip=(-2, 1, 2), che=(0, 6, 1), look=(2, 30), l=(-8, 0.19, -0.18), openL=0.2, **ground)
    a.k(2.45, pel=(0.02, -0.02, 0.0), hip=(-3, 0, 2), che=(-3, 0, 0), look=(2, -2), l=(56, 0.26, -0.50), openL=0.4, **ground)
    left = dict(l=(70, 0.25, -0.52), openL=0.1)
    up = dict(pel=(0.0, 0.01, 0.0), hip=(-6, -2, 0), che=(-14, -10, -3), look=(2, -14), r=(-34, 0.18, 0.56), aim=(-4, -84), on=(0, 0.42), grip=0.28, **left)
    dn = dict(pel=(0.0, -0.05, 0.0), hip=(-5, 2, 0), che=(-10, 3, -1), look=(2, -6), r=(-50, 0.29, 0.10), aim=(-6, -78), on=(0, 0.42), grip=0.30, **left)
    a.k(2.9, "smooth", **dn).k(3.14, "out", **up).k(3.5, "smooth", **dn).k(3.74, "out", **up).k(4.5, "smooth", **up)
    a.k(5.25, "smooth", **ease)
    a.k(6.0, **ease)
    a.soft = False
    basics.live(a, 6.0, breath=1.0, look=0.3, sway=0.3, grip=0.0)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.06, 0.34)]
    return a


def restless():
    """Nobody near: the butt on the ground, two fingers feel whether the bayonet sits, and he looks over one shoulder and the other - is
    anybody following?"""
    a = Rifle("idle_b", 4.4, NOBODY)
    a.k(0.0, pose=S, grip=0.0)
    butt = grounded(-0.16, 0.34, 0.40)
    a.k(0.38, "smooth", pel=(0.0, -0.05, 0.0), hip=(-12, 3, 0), che=(-18, 9, 0), look=(2, 12), r=(-40, 0.32, -0.40), aim=(10, -64), on=(1, 0.24), grip=0.22)
    a.k(0.66, "in", pel=(0.0, -0.09, 0.01), hip=(-10, 4, 0), che=(-10, 13, 0), look=(-4, 18), l=(-14, 0.36, -0.36), openL=0.3, **butt)
    a.k(1.00, "out", pel=(0.0, -0.08, 0.01), hip=(-10, 4, 0), che=(-8, 11, 1), look=(-12, 16), l=(-22, 0.37, -0.17), openL=0.35, **butt)
    a.k(1.18, pel=(0.0, -0.08, 0.01), hip=(-10, 4, 0), che=(-7, 12, 1), look=(-12, 17), l=(-22, 0.37, -0.22), openL=0.15, **butt)
    a.k(1.36, pel=(0.0, -0.08, 0.01), hip=(-10, 4, 0), che=(-8, 11, 1), look=(-12, 16), l=(-22, 0.37, -0.17), openL=0.35, **butt)
    a.k(1.80, pel=(0.02, -0.07, 0.0), hip=(0, 3, 1), che=(20, 6, 2), look=(84, 2), l=(20, 0.30, -0.46), openL=0.3, **butt)
    a.k(2.30, pel=(0.02, -0.07, 0.0), hip=(0, 3, 1), che=(24, 6, 2), look=(94, 4), l=(24, 0.29, -0.47), openL=0.3, **butt)
    a.k(2.86, pel=(-0.02, -0.07, 0.0), hip=(-22, 3, -1), che=(-40, 6, -2), look=(-98, 2), l=(6, 0.32, -0.44), openL=0.3, **butt)
    a.k(3.26, pel=(-0.02, -0.07, 0.0), hip=(-22, 3, -1), che=(-43, 6, -2), look=(-104, 4), l=(4, 0.32, -0.44), openL=0.3, **butt)
    a.k(3.72, "smooth", pel=(0.0, -0.06, 0.0), hip=(-15, 2, 0), che=(-26, 8, 0), look=(-4, 2), r=(-64, 0.27, -0.36), aim=(8, -46), on=(1, 0.36), openL=0.0, grip=0.10)
    a.k(4.4, pose=S, openL=0.0, grip=0.0)
    a.steps = []
    return a


def throw():
    """Overhand with the left hand, the rifle at the trail in his right."""
    a = Move("throw", 0.90, NOBODY, tail=0.38)
    a.k(0.12, "out", pel=(0.0, -0.06, 0.0), hip=(-4, 3, 1), che=(-2, 9, 3), look=(12, 14), r=(-88, 0.32, -0.40), aim=(-6, -14), on=(0, 0.42), l=(60, 0.26, -0.48), openL=0.3)
    a.k(0.32, "out", pel=(0.02, -0.13, -0.12), hip=(36, -2, 4), che=(54, -10, 8), look=(0, -4), r=(-48, 0.44, -0.24), aim=(4, -24), on=(0, 0.42), l=(130, 0.42, 0.18), elL=(1, 0.25, -0.3), openL=0.1)
    a.k(0.435, "in", pel=(0.0, -0.15, 0.17), hip=(-14, 10, -2), che=(-18, 18, -4), look=(0, -3), r=(-96, 0.38, -0.34), aim=(-26, -2), on=(0, 0.42), l=(10, 0.44, 0.33), elL=(1, 0.6, 0.4), openL=0.7)
    a.k(0.53, "out", pel=(0.0, -0.19, 0.21), hip=(-30, 14, -3), che=(-44, 31, -8), look=(0, -3), r=(-110, 0.40, -0.36), aim=(-46, 4), on=(0, 0.42), l=(-30, 0.45, -0.24), openL=0.9)
    a.k(0.90, pel=(0.0, -0.10, 0.07), hip=(-20, 5, 0), che=(-30, 11, -2), look=(0, 0), r=(-90, 0.27, -0.35), aim=(-4, -16), on=(0.5, 0.42), l=(-8, 0.38, -0.26), openL=0.3)
    a.k(1.28, pose=S, openL=0.0)
    a.front = [(0.0, "="), (0.24, "R"), (0.74, "=")]
    a.stand = [(0.24, 0.74, 0.28), (0.74, None)]
    a.hit(0.44)
    return a


def runs():
    """Long flat strides, the rifle across him, the point never far from where he is going."""
    base = merge(S, LEGS_NEUTRAL, {"root": (0, -0.04, 0), "hips": (7, 0, 0), "spine": (14, 0, 0), "chest": (4, 0, 0), "neck": (0, 0, 0), "head": (-18, 0, 0),
                                   "upperarm_R": (6, 0, -14), "forearm_R": (-80, 0, 0), "weapon@aim": (44, -24, 0)})
    A = basics.runs(base, 0.54, 7.2, amp=62, knee=112, arm=0, twist=9, bob=0.055, lean=5)
    for a in A:
        q, w = (1.0 if a.name == "run" else 0.7), 2 * math.pi / a.length
        a.overlay(lambda b, t, q=q, w=w: {"weapon@aim": (3.0 * q * math.sin(w * t), 4.0 * q * math.sin(2 * w * t + 0.3), 0), "upperarm_R": (4.0 * q * math.sin(2 * w * t + 0.6), 0, 0)}.get(b))
    return A


TIP, HEEL = 1.04, -0.42                 # the ends of the rifle, seen from the wrist of its stock


def lay(sk, frames, held=lambda i: 1.0):
    """The rifle of a man who lies on the ground lies on it too, not in it: it turns in his fist, and his wrist gives a little. held: fn(number
    of the frame) -> 1 while he has it in his hand, 0 once he has let go of it."""
    k = float(sk.gpos["head"][1]) / 1.57
    home, out = np.array(sk.local("weapon")), []
    for i, (L, off) in enumerate(frames):
        L = dict(L)
        for _ in range(3):
            G, P = _pose(sk, L, off)
            Gh, Gw = G["hand_R"], G["weapon"]
            at = P["hand_R"] + Gh @ L.get("at:weapon", home)
            z, y = Gw[:, 2], at[1] / k - 0.028                     # (so thick is it)
            up = min(max(z[1], -y / TIP), max(y, 0.0) / -HEEL)
            flat = math.hypot(z[0], z[2])
            if abs(up - z[1]) < 0.004 or flat < 1e-3:
                break
            s = math.sqrt(1.0 - up * up) / flat
            R = align(z, v3(z[0] * s, up, z[2] * s))
            q = mat_to_quat(R)
            ang = 2.0 * math.degrees(math.acos(min(1.0, abs(float(q[3])))))
            Gw = R @ Gw
            Gn = quat_to_mat(slerp(np.array([0.0, 0.0, 0.0, 1.0]), q, min(1.0, 26.0 / max(ang, 1e-6)) * held(i))) @ Gh
            L["hand_R"] = G["forearm_R"].T @ Gn
            L["weapon"] = Gn.T @ Gw
            if held(i) < 1.0:
                L["at:weapon"] = Gn.T @ (Gh @ L.get("at:weapon", home) * (1.0 - held(i)) + Gn @ L.get("at:weapon", home) * held(i))
        out.append((L, off))
    return out


class Down(Fall):
    """A fall with the rifle in his hand (or, at the end, out of it)."""

    def solve(self, sk, times):
        frames = super().solve(sk, times)
        gone = self.drop
        return lay(sk, frames, (lambda i: 1.0) if gone is None else lambda i: 1.0 - smooth(float(times[i]), gone, gone + 0.25))


class Up(Rise):
    """Getting up again with it."""

    def solve(self, sk, times):
        return lay(sk, super().solve(sk, times))


def falls():
    A = basics.falls(S, rise=0.9)
    for a in A:
        a.__class__ = {Fall: Down, Rise: Up}.get(type(a), type(a))
        if a.name in ("knockdown", "knockdown_f"):              # he stays down as long as he always did
            a.length, a.tail = 0.7, a.length + a.tail - 0.7
    return A


def moves():
    return attacks() + others() + runs() + falls()
