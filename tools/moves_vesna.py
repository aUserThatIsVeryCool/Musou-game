"""Vesna Dray's moves with the two machetes (keyed as described in moves.py): low and quick, one hand after the other, never long in one place."""
import math

import numpy as np

import basics
from gen_characters import LEGS_NEUTRAL, merge
from gen_roster import VESNA_STANCE, VS
from glb import Anim, align, rot_x, rot_z, v3
from moves import Gait, Move, Style, _pose, smooth

S = {                           # crouched, the left foot ahead, both blades out in front of her like claws
    "root": (0, -0.185, 0), "hips": (6, -24, 0), "spine": (10, -4, 0), "chest": (13, -5, -1), "neck": (-10, 13, 0), "head": (-16, 21, 0),
    "upperarm_R": (-35, 18, -46), "forearm_R": (-51, 2, -1), "hand_R": (0, 0, 0), "weapon@aim": (-21, -20, 2),
    "upperarm_L": (16, 7, 36), "forearm_L": (-49, -33, 62), "hand_L": (0, 0, 0), "weaponL@aim": (66, -22, -6),
    "thigh_L": (-54, 23, 3), "shin_L": (73, 0, 0), "foot_L": (-24, 0, -5), "thigh_R": (-16, -20, -22), "shin_R": (61, 0, 0), "foot_R": (-38, 12, 15),
    "scale:satchel": VESNA_STANCE["scale:satchel"],
}
VESNA = Style(S, follow=(0.60, 0.38), weight=0.2, edge=-1, tip=0.5, second="weapon_L")

TUCK = {"thigh_L": (-96, 0, 10), "shin_L": (122, 0, 0), "foot_L": (20, 0, 0), "thigh_R": (-70, 0, -10), "shin_R": (118, 0, 0), "foot_R": (28, 0, 0)}
BALL = {"thigh_L": (-118, 0, 10), "shin_L": (132, 0, 0), "foot_L": (24, 0, 0), "thigh_R": (-112, 0, -10), "shin_R": (134, 0, 0), "foot_R": (28, 0, 0)}
POUNCE = {"thigh_L": (-84, 0, 12), "shin_L": (96, 0, 0), "foot_L": (24, 0, 0), "thigh_R": (-24, 0, -10), "shin_R": (88, 0, 0), "foot_R": (34, 0, 0)}
KNEE = {"thigh_L": (-72, 0, 8), "shin_L": (84, 0, 0), "foot_L": (30, 0, 0), "thigh_R": (14, 0, -6), "shin_R": (22, 0, 0), "foot_R": (46, 0, 0)}
TWIST = {"thigh_L": (-54, 0, 10), "shin_L": (92, 0, 0), "foot_L": (32, 0, 0), "thigh_R": (2, 0, -6), "shin_R": (24, 0, 0), "foot_R": (44, 0, 0)}
LAND = {"thigh_L": (-78, 0, 12), "shin_L": (88, 0, 0), "foot_L": (-8, 0, 0), "thigh_R": (-16, 0, -14), "shin_R": (80, 0, 0), "foot_R": (-26, 0, 0)}
QUICK = ("atk7", "atk8", "charge3", "charge4", "charge5", "charge7", "musou", "dodge", "dodge_back")       # twice as many frames: the legs turn too far in 1/30 s


def M(**ch):
    """The same with left and right changed about."""
    out = {}
    for n, v in ch.items():
        if n in ("r", "l"):
            out["l" if n == "r" else "r"] = (-v[0],) + tuple(v[1:])
        elif n in ("aim", "aimL"):
            out["aimL" if n == "aim" else "aim"] = (-v[0], v[1]) + tuple(-q for q in v[2:])
        elif n in ("hip", "che"):
            out[n] = (-v[0], v[1]) + tuple(-q for q in v[2:])
        elif n == "look":
            out[n] = (-v[0],) + tuple(v[1:])
        elif n in ("pel", "elR", "elL"):
            out[{"elR": "elL", "elL": "elR"}.get(n, n)] = (-v[0],) + tuple(v[1:])
        elif n == "turn":
            out[n] = -v
        elif n == "legs":
            out[n] = {b[:-1] + ("R" if b.endswith("L") else "L"): (x, -y, -z) for b, (x, y, z) in v.items()}
        else:
            out[n] = v
    return out


class Tumble(Move):
    """A Move that goes head over heels. One more channel, on top of all the others, which are keyed as if it stayed upright:

        flip    over, wheel    degrees: over the head (+ forwards), then round the line it flies along (+ to its left: a wheel)
        tilt    degrees        the head leans over to its left

    floor = [(t0, t1)]: meanwhile it rolls over the ground, with whatever part of it is the lowest."""

    pivot = 0.12                # what it turns about, above the pelvis (m)
    floor = ()

    def solve(self, sk, times):
        frames = super().solve(sk, times)
        k = float(sk.gpos["head"][1]) / 1.57
        tr, lean = self._tr.get("flip"), self._tr.get("tilt")
        out = []
        for (L, off), t in zip(frames, times):
            L = dict(L)
            if lean:
                a = math.radians(float(Anim.sample(lean, float(t))[0]))
                L["neck"], L["head"] = L["neck"] @ rot_z(0.45 * a), L["head"] @ rot_z(0.55 * a)
            x, z, _ = Anim.sample(tr, float(t)) if tr else (0.0, 0.0, 0.0)
            R = rot_x(math.radians(x)) @ rot_z(math.radians(z))
            c = L["hips"] @ v3(0, self.pivot * k, 0)
            off = np.asarray(off, float) + c - R @ c
            L["hips"] = R @ L["hips"]
            w = max([smooth(float(t), a - 0.03, a + 0.02) * (1.0 - smooth(float(t), b - 0.02, b + 0.04)) for a, b in self.floor] or [0.0])
            if w > 0.0:
                G, P = _pose(sk, L, off)
                low = min(float((q @ G[b][1]).min()) + P[b][1] for b, q in sk.hull.items() if b in G and not b.startswith("weapon") and b != "satchel")
                off = off - v3(0, low * w, 0)
            out.append((L, off))
        return out


def lay(a, bones, length):
    """A fall in which whatever is still in the hands stays above the ground, lies down with the hand that holds it, and on that hand's side of
    the body, never across underneath it."""
    fall, near, up = a.solve, math.radians(78), a.name.startswith("getup")

    def solve(sk, times):
        k = float(sk.gpos["head"][1]) / 1.57
        frames = fall(sk, times)
        gone = getattr(a, "drop", None)                         # (from then on the right one is on its own way)
        poses = [_pose(sk, {b: m for b, m in L.items() if np.shape(m) == (3, 3)}, off) for L, off in frames]
        out = [(dict(L), off) for L, off in frames]
        for b in bones:
            hand = sk.parent[b]
            P = poses[0 if up else -1][1]                       # as it lies there (getting up: as it lay)
            trunk = P["head"] - P["hips"]
            away = P[b] - P["chest"] + 0.5 * (P["upperarm" + hand[-2:]] - P["upperarm" + ("_L" if hand.endswith("_R") else "_R")])
            aside = math.atan2(-trunk[2], trunk[0]) + (0.0 if -trunk[2] * away[0] + trunk[0] * away[2] >= 0.0 else math.pi)      # straight out from the body
            yaw = []
            for G, P in poses:                                  # (straight up or down: where the hand points)
                yaw.append(math.atan2(G[b][0, 2] - 0.15 * G[hand][0, 1], G[b][2, 2] - 0.15 * G[hand][2, 1]) - aside)
            yaw = np.unwrap(yaw) if up else np.unwrap(yaw[::-1])[::-1]
            yaw = yaw - 2.0 * math.pi * round(float(yaw[0 if up else -1]) / (2.0 * math.pi))
            for i, ((G, P), t) in enumerate(zip(poses, times)):
                if b == "weapon" and gone is not None and t >= gone:
                    continue
                p, z, trunk = P[b], G[b][:, 2], P["head"] - P["hips"]
                low = max(-0.98, min(0.6, (0.012 * k - p[1]) / (length * k)))          # so much it slopes with the point on the ground
                w = smooth(0.46 * k - p[1], 0.0, 0.22 * k) * smooth(0.52 * k - P["hips"][1], 0.0, 0.2 * k)
                y = max(z[1], low) * (1.0 - w) + low * w
                w = smooth(0.80 * k - P["hips"][1], 0.0, 0.24 * k) * smooth(math.hypot(trunk[0], trunk[2]) / float(np.linalg.norm(trunk)), 0.25, 0.6)
                turn = (min(near, max(-near, yaw[i])) - yaw[i]) * w
                if abs(y - z[1]) < 1e-3 and abs(turn) < 1e-3:
                    continue
                q = yaw[i] + aside + turn
                r = math.sqrt(1.0 - y * y)
                out[i][0][b] = G[hand].T @ align(z, v3(math.sin(q) * r, y, math.cos(q) * r)) @ G[b]
        return out
    a.solve = solve
    return a


def attacks():
    A = []

    # 1  the right blade from over the shoulder down to the left hip, a step with it, the other arm flung back
    a = Move("atk1", 0.42, VESNA, tail=0.36)
    a.k(0.055, "out", pel=(-0.05, -0.17, -0.10), r=(-76, 0.40, 0.34), aim=(-140, -56), l=(34, 0.50, -0.14), aimL=(30, -22), che=(-56, -3, -9), hip=(-34, 2, -3))
    a.k(0.120, "in", pel=(0.0, -0.19, 0.12), r=(-2, 0.62, -0.03), aim=(-4, 12), l=(84, 0.52, -0.20), aimL=(104, 6), che=(16, 27, 4), hip=(18, 12, 2))
    a.k(0.165, "lin", pel=(0.04, -0.25, 0.18), r=(46, 0.56, -0.38), aim=(60, 42), l=(112, 0.62, -0.14), aimL=(132, -4), che=(50, 32, 10), hip=(36, 13, 5))
    a.k(0.240, "out", pel=(0.05, -0.26, 0.18), r=(74, 0.46, -0.50), aim=(112, 46), l=(130, 0.68, -0.05), aimL=(148, -14), che=(62, 30, 11), hip=(42, 12, 5))
    a.k(0.42, pel=(0.05, -0.24, 0.14), r=(74, 0.45, -0.50), aim=(114, 44), l=(126, 0.64, -0.08), aimL=(144, -8), che=(60, 28, 10), hip=(40, 11, 5))
    a.k(0.78, pose=S)
    a.steps = [("R", 0.0, 0.130, -0.15, 0.44, 12), ("R", 0.46, 0.62, -0.17, -0.33, -44), ("L", 0.60, 0.73, 0.15, 0.33, 2)]
    a.hit(0.12)
    A.append(a)

    # 2  the left blade answers from far behind, flat and rising; the left foot comes through
    a = Move("atk2", 0.42, VESNA, tail=0.36)
    a.k(0.050, "out", pel=(0.05, -0.27, -0.02), l=(122, 0.62, -0.18), aimL=(146, 4), r=(56, 0.42, -0.42), aim=(90, 40), che=(62, 22, 9), hip=(42, 10, 4))
    a.k(0.120, "in", pel=(0.0, -0.20, 0.12), l=(10, 0.62, -0.14), aimL=(12, 2), r=(-50, 0.48, -0.34), aim=(-70, 34), che=(-8, 22, -2), hip=(-8, 9, 0))
    a.k(0.165, "lin", pel=(-0.04, -0.25, 0.20), l=(-42, 0.60, 0.04), aimL=(-66, -16), r=(-96, 0.58, -0.20), aim=(-118, 6), che=(-48, 22, -10), hip=(-34, 10, -4))
    a.k(0.240, "out", pel=(-0.05, -0.25, 0.19), l=(-72, 0.50, 0.18), aimL=(-120, -36), r=(-128, 0.70, -0.04), aim=(-148, -14), che=(-64, 20, -13), hip=(-44, 9, -5))
    a.k(0.42, pel=(-0.05, -0.24, 0.15), l=(-70, 0.48, 0.15), aimL=(-118, -31), r=(-124, 0.66, -0.07), aim=(-144, -9), che=(-61, 20, -12), hip=(-42, 9, -5))
    a.k(0.78, pose=S)
    a.steps = [("L", 0.0, 0.130, 0.15, 0.44, -10), ("R", 0.50, 0.62, -0.17, -0.33, -44), ("L", 0.61, 0.71, 0.15, 0.33, 2)]
    a.hit(0.12)
    A.append(a)

    # 3  rears up with both claws out, then right and left across each other, down to the knees
    a = Move("atk3", 0.52, VESNA, tail=0.38)
    a.k(0.075, "out", pel=(0.0, 0.0, -0.05), r=(-60, 0.42, 0.42), aim=(-134, -62), l=(58, 0.42, 0.42), aimL=(134, -62), che=(-10, -18, -2), hip=(-8, -7, 0), look=(0, 8))
    a.k(0.140, "in", pel=(0.0, -0.20, 0.10), r=(4, 0.60, -0.06), aim=(4, 22), l=(62, 0.42, 0.42), aimL=(138, -58), che=(24, 22, 5), hip=(18, 10, 2))
    a.k(0.185, "lin", pel=(0.03, -0.27, 0.16), r=(44, 0.52, -0.40), aim=(58, 46), l=(54, 0.40, 0.44), aimL=(134, -66), che=(40, 25, 8), hip=(28, 11, 3))
    a.k(0.260, "in", pel=(0.0, -0.30, 0.21), r=(52, 0.44, -0.46), aim=(82, 46), l=(-4, 0.60, -0.08), aimL=(-4, 24), che=(-18, 31, -4), hip=(-12, 14, -1))
    a.k(0.310, "lin", pel=(-0.03, -0.35, 0.24), r=(46, 0.44, -0.46), aim=(74, 44), l=(-46, 0.52, -0.40), aimL=(-60, 48), che=(-42, 36, -9), hip=(-28, 15, -4))
    a.k(0.390, "out", pel=(-0.03, -0.35, 0.23), r=(42, 0.44, -0.45), aim=(70, 42), l=(-62, 0.46, -0.46), aimL=(-98, 46), che=(-48, 34, -10), hip=(-32, 14, -4))
    a.k(0.52, pel=(-0.03, -0.31, 0.19), r=(38, 0.44, -0.44), aim=(64, 40), l=(-60, 0.45, -0.45), aimL=(-94, 44), che=(-45, 30, -9), hip=(-30, 13, -3))
    a.k(0.90, pose=S)
    a.front = [(0.0, "="), (0.05, "R"), (0.17, "L")]
    a.stand = [(0.0, 0.60, 0.30), (0.17, 0.92, 0.30), (0.58, 0.66, 0.32)]
    a.hit(0.14, 0.26)
    A.append(a)

    # 4  the crossed arms fly open: a turn to the right on one foot, the right blade ahead, the left one after it
    a = Move("atk4", 0.50, VESNA, tail=0.36)
    a.k(0.050, "out", pel=(0.02, -0.30, -0.02), r=(66, 0.42, -0.28), aim=(122, 6), l=(-38, 0.42, -0.34), aimL=(-92, 12), che=(50, 26, 7), hip=(36, 11, 3), turn=0)
    a.k(0.125, "in", pel=(0.0, -0.24, 0.03), r=(-28, 0.64, -0.10), aim=(-22, 0), l=(56, 0.60, -0.24), aimL=(60, 8), che=(4, 13, -5), hip=(4, 6, -2), turn=-120)
    a.k(0.215, "lin", pel=(0.0, -0.22, 0.05), r=(-66, 0.72, 0.0), aim=(-74, -6), l=(82, 0.70, -0.20), aimL=(92, 8), che=(-10, 10, -9), hip=(-6, 5, -4), turn=-292)
    a.k(0.290, "out", pel=(-0.02, -0.30, 0.08), r=(-108, 0.73, 0.04), aim=(-126, -12), l=(46, 0.62, -0.30), aimL=(54, 14), che=(-44, 24, -11), hip=(-30, 11, -5), turn=-360)
    a.k(0.360, "out", pel=(-0.02, -0.32, 0.08), r=(-120, 0.73, 0.08), aim=(-140, -16), l=(12, 0.56, -0.30), aimL=(6, 14), che=(-54, 27, -11), hip=(-36, 12, -5), turn=-360)
    a.k(0.50, pel=(-0.02, -0.29, 0.06), r=(-118, 0.70, 0.04), aim=(-138, -10), l=(16, 0.54, -0.30), aimL=(8, 14), che=(-52, 26, -10), hip=(-35, 11, -5), turn=-360)
    a.k(0.86, pose=S)
    a.stand = [(0.0, 0.60, 0.32), (0.26, 0.74, 0.42), (0.56, 0.66, 0.32)]
    a.front = [(0.0, "="), (0.24, "L"), (0.56, "=")]
    a.hit(0.2)
    A.append(a)

    # 5  three thrusts, right, left, right, each with a step of its own
    a = Move("atk5", 0.62, VESNA, tail=0.40)
    right = dict(pel=(0.02, -0.25, 0.14), r=(-4, 0.68, -0.08), aim=(0, 1), l=(108, 0.36, -0.24), aimL=(6, -2), che=(48, 22, 4), hip=(28, 10, 2))
    a.k(0.055, "out", pel=(-0.02, -0.21, -0.07), r=(-108, 0.36, -0.22), aim=(-4, -4), l=(26, 0.50, -0.14), aimL=(6, -10), che=(-50, 8, -5), hip=(-30, 4, -1))
    a.k(0.115, "in", **right)
    a.k(0.150, "lin", **{**right, "r": (0, 0.69, -0.08)})
    left = M(**right)
    left.update(pel=(-0.02, -0.27, 0.14), l=(4, 0.68, -0.14), aimL=(0, 4))
    a.k(0.235, "in", **left)
    a.k(0.270, "lin", **{**left, "l": (0, 0.69, -0.14)})
    last = {**right, "pel": (0.02, -0.33, 0.30), "r": (-2, 0.70, -0.04), "l": (132, 0.60, -0.10), "aimL": (150, -10), "che": (56, 30, 4), "hip": (34, 14, 2)}
    a.k(0.355, "in", **last)
    a.k(0.430, "out", **{**last, "pel": (0.02, -0.35, 0.34), "r": (0, 0.71, -0.05)})
    a.k(0.62, pel=(0.02, -0.30, 0.25), r=(-6, 0.64, -0.12), aim=(2, 4), l=(126, 0.56, -0.14), aimL=(142, -4), che=(46, 25, 4), hip=(28, 11, 2))
    a.k(1.02, pose=S)
    a.steps = [("R", 0.0, 0.115, -0.10, 0.50, 8), ("L", 0.095, 0.235, 0.10, 0.46, -6), ("R", 0.215, 0.355, -0.12, 0.54, 8), ("L", 0.36, 0.45, 0.12, -0.52, 38),
               ("L", 0.66, 0.84, 0.15, 0.33, 2), ("R", 0.82, 0.97, -0.17, -0.33, -44)]
    a.hit(0.12, 0.24, 0.36)
    A.append(a)

    # 6  a pounce: off the ground with both blades over her head, down with the right one, down with the left one
    a = Move("atk6", 0.65, VESNA, tail=0.42)
    a.k(0.075, "out", pel=(0.0, -0.36, -0.02), r=(-122, 0.56, -0.26), aim=(-150, -4), l=(122, 0.56, -0.26), aimL=(150, -4), che=(0, 46, 0), hip=(0, 20, 0), look=(0, -4))
    a.k(0.170, "out", pel=(0.0, 0.44, 0.10), r=(-34, 0.24, 0.42), aim=(-24, -132), l=(34, 0.24, 0.42), aimL=(24, -132), che=(-6, -22, 0), hip=(-4, -10, 0), look=(0, 14), legs=POUNCE)
    a.k(0.260, "in", pel=(0.0, -0.32, 0.30), r=(2, 0.60, -0.30), aim=(2, 26), l=(40, 0.30, 0.44), aimL=(40, -118), che=(20, 38, 4), hip=(12, 16, 1), look=(0, 2), legs=LAND)
    a.k(0.310, "lin", pel=(0.0, -0.40, 0.31), r=(26, 0.52, -0.50), aim=(30, 50), l=(38, 0.32, 0.46), aimL=(44, -116), che=(28, 40, 6), hip=(18, 17, 2), look=(0, 2))
    a.k(0.400, "in", pel=(0.0, -0.41, 0.32), r=(66, 0.44, -0.50), aim=(104, 40), l=(-2, 0.60, -0.34), aimL=(-2, 30), che=(-18, 46, -4), hip=(-12, 19, -1), look=(0, 2))
    a.k(0.460, "out", pel=(0.0, -0.45, 0.32), r=(68, 0.44, -0.48), aim=(110, 36), l=(-34, 0.52, -0.54), aimL=(-44, 50), che=(-30, 48, -7), hip=(-20, 20, -2), look=(0, 2))
    a.k(0.65, pel=(0.0, -0.38, 0.25), r=(62, 0.44, -0.46), aim=(100, 36), l=(-36, 0.50, -0.50), aimL=(-50, 46), che=(-28, 40, -6), hip=(-18, 17, -2), look=(0, 0))
    a.k(1.07, pose=S)
    a.front = [(0.0, "="), (0.2, "R"), (0.74, "=")]
    a.stand = [(0.0, 0.50, 0.32), (0.2, 0.74, 0.38), (0.74, 0.66, 0.32)]
    a.free = [(0.10, 0.235)]
    a.hit(0.26, 0.4)
    A.append(a)

    # 7  round and round with both blades out; down with the arms crossed; and open again with all she has
    a = Move("atk7", 0.90, VESNA, tail=0.42)
    a.k(0.065, "out", pel=(0.0, -0.28, -0.02), r=(-60, 0.60, -0.20), aim=(-112, 6), l=(-26, 0.42, -0.26), aimL=(-86, 8), che=(-52, 18, -5), hip=(-34, 8, -2), turn=0)
    a.k(0.160, "in", pel=(0.0, -0.21, 0.03), r=(-66, 0.72, -0.16), aim=(-78, 4), l=(66, 0.72, 0.0), aimL=(76, -4), che=(0, 8, 8), hip=(2, 4, 4), turn=135)
    a.k(0.320, "lin", pel=(0.0, -0.15, 0.04), r=(-68, 0.73, 0.04), aim=(-82, -8), l=(68, 0.73, -0.12), aimL=(82, 6), che=(0, 4, -8), hip=(2, 2, -4), turn=385)
    a.k(0.470, "lin", pel=(0.0, -0.20, 0.04), r=(-62, 0.70, -0.14), aim=(-74, 4), l=(66, 0.71, 0.02), aimL=(78, -6), che=(2, 10, 6), hip=(4, 5, 3), turn=610)
    a.k(0.585, "out", pel=(0.0, -0.42, 0.02), r=(54, 0.42, -0.24), aim=(96, 0), l=(-54, 0.42, -0.14), aimL=(-96, -8), che=(4, 44, 0), hip=(4, 20, 0), look=(0, 4), turn=720)
    a.k(0.660, "in", pel=(0.0, -0.32, 0.16), r=(-22, 0.64, -0.10), aim=(-30, -2), l=(22, 0.64, -0.02), aimL=(30, -6), che=(0, 26, 0), hip=(0, 12, 0), look=(0, 0), turn=720)
    a.k(0.710, "lin", pel=(0.0, -0.35, 0.21), r=(-78, 0.75, -0.02), aim=(-92, -8), l=(78, 0.75, 0.04), aimL=(92, -12), che=(-2, 30, 0), hip=(0, 14, 0), look=(0, -6), turn=720)
    a.k(0.780, "out", pel=(0.0, -0.40, 0.23), r=(-122, 0.72, 0.08), aim=(-146, -16), l=(122, 0.72, 0.14), aimL=(146, -20), che=(-6, 38, 0), hip=(-4, 17, 0), look=(0, -8), turn=720)
    a.k(0.90, pel=(0.0, -0.38, 0.20), r=(-122, 0.71, 0.05), aim=(-146, -12), l=(122, 0.71, 0.10), aimL=(146, -16), che=(-6, 36, 0), hip=(-4, 16, 0), look=(0, -8), turn=720)
    a.k(1.32, pose=S)
    a.stand = [(0.0, 0.50, 0.36), (0.46, 0.46, 0.52), (0.62, 0.84, 0.46), (0.98, 0.66, 0.32)]
    a.front = [(0.0, "="), (0.6, "L")]
    a.hit(0.18, 0.32, 0.46, 0.66)
    A.append(a)

    # 8  Cross Fang: both blades together, down, up, down, up, on the run; then a flip backwards that rips them up once more
    a = Tumble("atk8", 1.00, VESNA, tail=0.45)
    out = dict(r=(-58, 0.46, 0.38), aim=(-124, -58), l=(58, 0.46, 0.40), aimL=(124, -58))
    low = dict(r=(34, 0.52, -0.42), aim=(48, 42), l=(-34, 0.52, -0.34), aimL=(-48, 36))
    top = dict(r=(-40, 0.46, 0.44), aim=(-62, -82), l=(40, 0.46, 0.46), aimL=(62, -82))
    a.k(0.065, "out", pel=(0.0, -0.06, -0.06), **out, che=(0, -16, 0), hip=(0, -6, 0), look=(0, 8), flip=(0, 0))
    a.k(0.130, "in", pel=(0.0, -0.27, 0.10), **low, che=(8, 34, 0), hip=(8, 15, 0), look=(0, 0))
    a.k(0.200, "smooth", pel=(0.0, -0.10, 0.10), **top, che=(-6, -10, 0), hip=(-6, -4, 0), look=(0, 6))
    a.k(0.268, "in", pel=(0.0, -0.29, 0.16), **low, che=(-8, 36, 0), hip=(-8, 16, 0), look=(0, 0))
    a.k(0.335, "smooth", pel=(0.0, -0.10, 0.16), **top, che=(6, -12, 0), hip=(6, -5, 0), look=(0, 6))
    a.k(0.405, "out", pel=(0.0, -0.44, 0.14), r=(-88, 0.52, -0.46), aim=(-130, 34), l=(88, 0.52, -0.46), aimL=(130, 34), che=(0, 50, 0), hip=(0, 22, 0), look=(0, -8), flip=(0, 0))
    a.k(0.470, "in", pel=(0.0, 0.32, 0.10), r=(-10, 0.56, 0.36), aim=(-6, -48), l=(10, 0.56, 0.36), aimL=(6, -48), che=(0, -26, 0), hip=(0, -14, 0), look=(0, 24),
        legs={"thigh_L": (-16, 0, 8), "shin_L": (20, 0, 0), "foot_L": (40, 0, 0), "thigh_R": (12, 0, -8), "shin_R": (26, 0, 0), "foot_R": (44, 0, 0)}, flip=(-46, 0))
    a.k(0.555, "lin", pel=(0.0, 0.72, -0.14), r=(-54, 0.52, 0.10), aim=(-88, -20), l=(54, 0.52, 0.10), aimL=(88, -20), che=(0, 40, 0), hip=(0, 0, 0), look=(0, 40), legs=BALL, flip=(-196, 0))
    a.k(0.665, "lin", pel=(0.0, -0.30, -0.34), r=(-84, 0.68, 0.02), aim=(-104, -14), l=(84, 0.68, 0.02), aimL=(104, -14), che=(0, 42, 0), hip=(0, 18, 0), look=(0, 0), legs=LAND, flip=(-360, 0))
    a.k(0.730, "out", pel=(0.0, -0.48, -0.36), r=(-96, 0.66, -0.20), aim=(-118, 4), l=(96, 0.66, -0.20), aimL=(118, 4), che=(0, 50, 0), hip=(0, 21, 0), look=(0, -6), flip=(-360, 0))
    a.k(1.00, pel=(0.0, -0.36, -0.26), r=(-90, 0.60, -0.24), aim=(-104, 10), l=(78, 0.56, -0.28), aimL=(86, 12), che=(-10, 38, 0), hip=(-8, 16, 0), look=(0, -2))
    a.k(1.45, pose=S)
    a.front = [(0.0, "="), (0.50, "L")]
    a.stand = [(0.0, 0.62, 0.30), (0.36, 0.20, 0.36), (0.50, 0.56, 0.48), (1.06, 0.66, 0.32)]
    a.steps = [("R", 0.0, 0.125, -0.14, 0.38, 10), ("L", 0.115, 0.255, 0.14, 0.42, -8), ("R", 0.245, 0.375, -0.17, 0.10, 14), ("L", 0.335, 0.41, 0.17, 0.04, -14),
               ("R", 1.10, 1.24, -0.17, -0.33, -44), ("L", 1.23, 1.35, 0.15, 0.33, 2)]
    a.hit(0.12, 0.19, 0.26, 0.33, 0.46)
    A.append(a)
    return A


def charges():
    A = []

    # C1  out of a crouch both blades rip upwards and take her off the ground with them
    a = Move("charge1", 0.75, VESNA, tail=0.42)
    a.k(0.13, "out", pel=(0.0, -0.43, -0.08), r=(-116, 0.56, -0.38), aim=(-148, 26), l=(116, 0.56, -0.38), aimL=(148, 26), che=(-8, 54, -3), hip=(-6, 25, 0), look=(0, -10))
    a.k(0.25, "in", pel=(0.0, -0.08, 0.12), r=(-10, 0.62, -0.08), aim=(-8, -12), l=(8, 0.62, -0.14), aimL=(6, -8), che=(0, 8, 0), hip=(0, 4, 0), look=(0, -6))
    a.k(0.315, "lin", pel=(0.0, 0.24, 0.16), r=(6, 0.42, 0.42), aim=(8, -92), l=(-6, 0.42, 0.44), aimL=(-8, -92), che=(6, -20, 0), hip=(4, -12, 0), look=(0, -18), legs=KNEE)
    a.k(0.42, "out", pel=(0.0, 0.36, 0.16), r=(-34, 0.38, 0.50), aim=(-42, -122), l=(34, 0.38, 0.52), aimL=(42, -122), che=(6, -26, 0), hip=(4, -15, 0), look=(0, -20), legs=KNEE)
    a.k(0.56, "in", pel=(0.0, -0.28, 0.12), r=(-72, 0.62, -0.02), aim=(-96, -12), l=(72, 0.62, -0.06), aimL=(96, -10), che=(-8, 28, 0), hip=(-6, 12, 0), look=(0, 0), legs=LAND)
    a.k(0.75, pel=(0.0, -0.30, 0.08), r=(-82, 0.60, -0.16), aim=(-104, 4), l=(70, 0.56, -0.20), aimL=(88, 4), che=(-14, 30, 0), hip=(-10, 13, 0), look=(0, 0))
    a.k(1.17, pose=S)
    a.front = [(0.0, "="), (0.10, "L")]
    a.stand = [(0.0, 0.50, 0.34), (0.30, 0.62, 0.40), (0.80, 0.66, 0.32)]
    a.hit(0.26)
    A.append(a)

    # C2  a threshing machine: right, left, right, left, right from high outside, a step with each; the last one takes both blades across
    a = Move("charge2", 1.00, VESNA, tail=0.42)
    hits = [round(0.15 + 0.13 * i, 3) for i in range(6)]
    a.k(0.07, "out", pel=(-0.03, -0.14, -0.06), r=(-70, 0.42, 0.36), aim=(-134, -60), l=(48, 0.46, -0.06), aimL=(70, -30), che=(-46, -2, -7), hip=(-28, 2, -2))
    for i, h in enumerate(hits[:5]):
        side = (lambda **q: q) if i % 2 == 0 else M
        flat = 0.10 if i in (2, 3) else 0.0             # (the two in the middle are flatter)
        a.k(h, "in", **side(pel=(0.02, -0.24, 0.12), r=(-4, 0.61, -0.04 - flat), aim=(-6, 16 - 120 * flat), l=(62, 0.44, 0.14), aimL=(98, -36), che=(14, 24, 4), hip=(12, 11, 1)))
        a.k(h + 0.045, "lin", **side(pel=(0.03, -0.27, 0.15), r=(44, 0.52, -0.40 + flat), aim=(62, 44 - 150 * flat), l=(66, 0.42, 0.32), aimL=(122, -54), che=(40, 27, 7), hip=(26, 12, 3)))
    a.k(0.745, "out", pel=(0.05, -0.24, 0.02), r=(66, 0.44, -0.36), aim=(120, 20), l=(84, 0.52, 0.06), aimL=(138, -20), che=(62, 16, 9), hip=(44, 8, 4))
    a.k(0.80, "in", pel=(0.0, -0.30, 0.22), r=(6, 0.60, -0.24), aim=(4, 8), l=(14, 0.62, -0.02), aimL=(16, 0), che=(-6, 26, 0), hip=(-4, 12, 0))
    a.k(0.85, "lin", pel=(-0.03, -0.31, 0.27), r=(-60, 0.66, -0.14), aim=(-76, 2), l=(-40, 0.58, 0.06), aimL=(-62, -8), che=(-46, 22, -8), hip=(-30, 11, -4))
    a.k(0.92, "out", pel=(-0.03, -0.31, 0.27), r=(-100, 0.68, -0.08), aim=(-126, -6), l=(-66, 0.50, 0.12), aimL=(-112, -20), che=(-62, 19, -10), hip=(-42, 9, -5))
    a.k(1.00, pel=(-0.03, -0.29, 0.24), r=(-102, 0.67, -0.09), aim=(-128, -4), l=(-66, 0.49, 0.11), aimL=(-112, -18), che=(-62, 18, -10), hip=(-42, 9, -5))
    a.k(1.42, pose=S)
    a.steps = [("R" if i % 2 == 0 else "L", max(0.0, h - 0.145), h, -0.14 if i % 2 == 0 else 0.14, 0.40, 10 if i % 2 == 0 else -8) for i, h in enumerate(hits[:5])]
    a.steps += [("L", 0.655, 0.795, 0.15, 0.50, -10), ("R", 0.80, 0.88, -0.14, -0.46, -40), ("R", 1.06, 1.20, -0.17, -0.33, -44), ("L", 1.19, 1.31, 0.15, 0.33, 2)]
    a.hit(*hits)
    A.append(a)

    # C3  up and over, head first, and both blades come down with her
    a = Tumble("charge3", 0.90, VESNA, tail=0.45)
    a.k(0.105, "out", pel=(0.0, -0.42, -0.02), r=(-110, 0.54, -0.36), aim=(-146, 18), l=(110, 0.54, -0.36), aimL=(146, 18), che=(0, 50, 0), hip=(0, 23, 0), look=(0, -8), flip=(0, 0))
    a.k(0.200, "out", pel=(0.0, 0.44, 0.06), r=(-22, 0.34, 0.50), aim=(-12, -86), l=(22, 0.34, 0.50), aimL=(12, -86), che=(0, -4, 0), hip=(0, -4, 0), look=(0, 10), legs=KNEE, flip=(34, 0))
    a.k(0.310, "lin", pel=(0.0, 0.84, 0.12), r=(-26, 0.40, 0.34), aim=(-18, -92), l=(26, 0.40, 0.34), aimL=(18, -92), che=(0, 44, 0), hip=(0, 0, 0), look=(0, 40), legs=BALL, flip=(196, 0))
    a.k(0.410, "lin", pel=(0.0, 0.54, 0.20), r=(-24, 0.20, 0.46), aim=(-14, -146), l=(24, 0.20, 0.46), aimL=(14, -146), che=(0, -8, 0), hip=(0, 0, 0), look=(0, 14), legs=POUNCE, flip=(334, 0))
    a.k(0.500, "in", pel=(0.0, -0.40, 0.32), r=(-8, 0.60, -0.38), aim=(-6, 34), l=(8, 0.60, -0.38), aimL=(6, 34), che=(0, 50, 0), hip=(0, 22, 0), look=(0, 4), legs=LAND, flip=(360, 0))
    a.k(0.560, "out", pel=(0.0, -0.50, 0.32), r=(-12, 0.56, -0.50), aim=(-10, 42), l=(12, 0.56, -0.50), aimL=(10, 42), che=(0, 54, 0), hip=(0, 24, 0), look=(0, 4), flip=(360, 0))
    a.k(0.90, pel=(0.0, -0.40, 0.25), r=(-18, 0.54, -0.48), aim=(-18, 38), l=(18, 0.54, -0.48), aimL=(18, 38), che=(0, 42, 0), hip=(0, 19, 0), look=(0, 2))
    a.k(1.35, pose=S)
    a.front = [(0.0, "="), (0.25, "L")]
    a.stand = [(0.0, 0.50, 0.34), (0.30, 0.74, 0.44), (0.96, 0.66, 0.32)]
    a.free = [(0.13, 0.475)]
    a.hit(0.5)
    A.append(a)

    # C4  the arms crossed over the hilts, a dash through them close to the ground, and she stands behind them with both arms flung back
    a = Move("charge4", 0.80, VESNA, tail=0.50)
    a.k(0.035, "smooth", pel=(0.0, -0.28, -0.06), r=(20, 0.42, -0.34), aim=(46, 14), l=(-14, 0.42, -0.28), aimL=(-50, 8), che=(-10, 34, 0), hip=(-10, 14, 0))
    a.k(0.080, "out", pel=(0.0, -0.44, -0.08), r=(62, 0.40, -0.34), aim=(136, 6), l=(-62, 0.40, -0.26), aimL=(-136, 0), che=(0, 54, 0), hip=(0, 26, 0), look=(0, -8))
    a.k(0.160, "lin", pel=(0.0, -0.20, 0.12), r=(58, 0.42, -0.32), aim=(128, 4), l=(-58, 0.42, -0.24), aimL=(-128, -2), che=(0, 56, 0), hip=(0, 34, 0), look=(0, -10), legs=basics.LEAP)
    a.k(0.235, "in", pel=(0.0, -0.34, 0.20), r=(-30, 0.66, -0.10), aim=(-34, 0), l=(30, 0.66, -0.04), aimL=(34, -4), che=(0, 40, 0), hip=(0, 22, 0), look=(0, -8), legs=basics.REACH)
    a.k(0.280, "lin", pel=(0.0, -0.46, 0.24), r=(-92, 0.74, 0.02), aim=(-110, -8), l=(92, 0.74, 0.06), aimL=(110, -12), che=(0, 38, 0), hip=(0, 18, 0), look=(0, -8))
    a.k(0.360, "out", pel=(0.0, -0.50, 0.25), r=(-128, 0.72, 0.08), aim=(-152, -14), l=(128, 0.72, 0.12), aimL=(152, -18), che=(0, 44, 0), hip=(0, 20, 0), look=(0, -10))
    a.k(0.56, pel=(0.0, -0.49, 0.24), r=(-130, 0.71, 0.06), aim=(-154, -12), l=(130, 0.71, 0.10), aimL=(154, -16), che=(0, 42, 0), hip=(0, 19, 0), look=(0, -10))
    a.k(0.80, pel=(0.0, -0.36, 0.16), r=(-118, 0.66, -0.10), aim=(-138, 0), l=(108, 0.62, -0.08), aimL=(128, -2), che=(-8, 32, 0), hip=(-6, 14, 0), look=(0, -4))
    a.k(1.30, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.55, 0.28), (0.12, 1.12, 0.30), (0.62, 0.62, 0.30)]
    a.free = [(0.085, 0.225)]
    a.hit(0.24)
    A.append(a)

    # C5  a whirlwind that lifts her off the ground, and all of it comes down again on both blades
    a = Move("charge5", 1.10, VESNA, tail=0.45)
    a.k(0.075, "out", pel=(0.0, -0.40, 0.0), r=(-64, 0.56, -0.30), aim=(-120, 12), l=(-34, 0.44, -0.28), aimL=(-100, 8), che=(-58, 30, -6), hip=(-40, 14, -3), turn=0)
    a.k(0.200, "in", pel=(0.0, -0.14, 0.02), r=(-66, 0.73, -0.22), aim=(-78, 10), l=(66, 0.73, 0.0), aimL=(78, -4), che=(0, 6, 9), hip=(2, 3, 4), turn=190)
    a.k(0.360, "lin", pel=(0.0, 0.30, 0.03), r=(-68, 0.74, 0.06), aim=(-80, -10), l=(68, 0.74, -0.14), aimL=(80, 6), che=(0, 0, -8), hip=(2, 0, -4), turn=445, legs=TWIST)
    a.k(0.530, "lin", pel=(0.0, 0.56, 0.04), r=(-64, 0.70, 0.10), aim=(-78, -14), l=(64, 0.70, 0.24), aimL=(78, -24), che=(0, -4, 6), hip=(2, -2, 3), turn=715, legs=TWIST)
    a.k(0.690, "lin", pel=(0.0, 0.66, 0.05), r=(-56, 0.58, 0.34), aim=(-70, -44), l=(56, 0.58, 0.34), aimL=(70, -44), che=(0, -10, 0), hip=(2, -5, 0), turn=965, legs=TUCK)
    a.k(0.770, "out", pel=(0.0, 0.56, 0.08), r=(-26, 0.18, 0.46), aim=(-16, -146), l=(26, 0.18, 0.46), aimL=(16, -146), che=(0, -24, 0), hip=(0, -12, 0), look=(0, 16), turn=1080, legs=POUNCE)
    a.k(0.850, "in", pel=(0.0, -0.40, 0.18), r=(-16, 0.60, -0.38), aim=(-14, 34), l=(16, 0.60, -0.38), aimL=(14, 34), che=(0, 50, 0), hip=(0, 22, 0), look=(0, 2), turn=1080, legs=LAND)
    a.k(0.905, "out", pel=(0.0, -0.50, 0.18), r=(-30, 0.60, -0.48), aim=(-38, 36), l=(30, 0.60, -0.48), aimL=(38, 36), che=(0, 54, 0), hip=(0, 24, 0), look=(0, 2), turn=1080)
    a.k(1.10, pel=(0.0, -0.44, 0.15), r=(-34, 0.58, -0.47), aim=(-42, 34), l=(34, 0.58, -0.47), aimL=(42, 34), che=(0, 46, 0), hip=(0, 20, 0), look=(0, 0), turn=1080)
    a.k(1.55, pose=S)
    a.stand = [(0.0, 0.50, 0.36), (0.70, 0.60, 0.54), (1.16, 0.66, 0.32)]
    a.hit(0.2, 0.36, 0.53, 0.69, 0.85)
    A.append(a)

    # C6  a satchel charge off the belt, swung back and lobbed underhand, and away from it with a leap
    a = Move("charge6", 0.90, VESNA, tail=0.42)
    a.k(0.095, "out", pel=(0.04, -0.24, 0.0), r=(-46, 0.44, 0.02), aim=(-8, -40), l=(78, 0.30, -0.50), aimL=(140, 26), che=(18, 30, 9), hip=(14, 12, 4), look=(22, 26))
    a.k(0.150, pel=(0.04, -0.27, 0.0), r=(-46, 0.44, 0.02), aim=(-8, -40), l=(92, 0.34, -0.48), aimL=(150, 26), che=(28, 28, 9), hip=(18, 12, 4), look=(8, 8))
    a.k(0.245, "out", pel=(0.03, -0.30, -0.08), r=(-34, 0.48, 0.02), aim=(-2, -34), l=(138, 0.58, -0.30), aimL=(160, 24), che=(46, 20, 8), hip=(28, 9, 3), look=(0, 0))
    a.k(0.355, "in", pel=(0.0, -0.10, 0.08), r=(-64, 0.46, -0.10), aim=(-30, -30), l=(6, 0.64, -0.08), aimL=(24, -30), che=(-18, 6, -4), hip=(-12, 2, -1), look=(0, -6))
    a.k(0.420, "out", pel=(0.0, 0.16, 0.0), r=(-78, 0.52, -0.02), aim=(-54, -24), l=(-4, 0.50, 0.36), aimL=(26, -84), che=(-26, -8, -4), hip=(-14, -2, 0), look=(0, -10), legs=POUNCE)
    a.k(0.500, "lin", pel=(0.0, 0.20, -0.08), r=(-70, 0.56, 0.02), aim=(-60, -26), l=(48, 0.52, 0.12), aimL=(50, -40), che=(-10, 16, 0), hip=(-10, 6, 0), look=(0, -2), legs=TUCK)
    a.k(0.600, "in", pel=(0.0, -0.40, -0.12), r=(-40, 0.46, -0.06), aim=(38, -40), l=(24, 0.46, -0.10), aimL=(-46, -36), che=(-14, 42, 0), hip=(-10, 18, 0), look=(0, 0), legs=LAND)
    a.k(0.90, pel=(0.0, -0.42, -0.08), r=(-38, 0.46, -0.08), aim=(34, -36), l=(24, 0.46, -0.12), aimL=(-42, -32), che=(-14, 40, 0), hip=(-10, 17, 0), look=(0, 0))
    a.k(1.32, pose=S)
    a.show("satchel", (0.0, False), (0.12, True), (0.36, False))
    a.front = [(0.0, "="), (0.2, "R"), (0.3, "L")]
    a.stand = [(0.0, 0.52, 0.32), (0.5, 0.62, 0.42), (0.96, 0.66, 0.32)]
    a.free = [(0.375, 0.575)]
    a.hit(0.36)
    A.append(a)

    # C7  Wildcat Buzzsaw: hurls herself forward and turns about her line of flight like the blade of a circular saw, both arms out
    a = Tumble("charge7", 1.30, VESNA, tail=0.48)
    saw = dict(r=(-88, 0.76, 0.02), aim=(-90, 0), l=(88, 0.76, 0.02), aimL=(90, 0), che=(0, 34, 0), hip=(0, 4, 0), look=(0, 6), legs=BALL)
    a.k(0.130, "out", pel=(0.0, -0.46, -0.06), r=(-118, 0.56, -0.34), aim=(-150, 14), l=(118, 0.56, -0.34), aimL=(150, 14), che=(0, 56, 0), hip=(0, 26, 0), look=(0, -12), flip=(0, 0))
    a.k(0.235, "out", pel=(0.0, 0.58, 0.10), **saw, flip=(26, 96))
    a.k(0.850, "lin", pel=(0.0, 0.56, 0.12), **saw, flip=(26, 1020))
    a.k(0.905, "lin", pel=(0.0, 0.22, 0.14), r=(-40, 0.56, 0.24), aim=(-60, -30), l=(40, 0.56, 0.24), aimL=(60, -30), che=(0, 30, 0), hip=(0, 6, 0), look=(0, 0), legs=POUNCE, flip=(10, 1072))
    a.k(0.965, "in", pel=(0.0, -0.40, 0.18), r=(-44, 0.66, -0.34), aim=(-48, 12), l=(44, 0.66, -0.34), aimL=(48, 12), che=(0, 50, 0), hip=(0, 22, 0), look=(0, -4), legs=LAND, flip=(0, 1080))
    a.k(1.030, "out", pel=(0.0, -0.52, 0.18), r=(-108, 0.72, -0.20), aim=(-126, 0), l=(108, 0.72, -0.20), aimL=(126, 0), che=(0, 52, 0), hip=(0, 23, 0), look=(0, -8), flip=(0, 1080))
    a.k(1.30, pel=(0.0, -0.42, 0.14), r=(-104, 0.66, -0.22), aim=(-120, 4), l=(98, 0.64, -0.24), aimL=(112, 4), che=(-4, 44, 0), hip=(-4, 19, 0), look=(0, -4))
    a.k(1.78, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.50, 0.36), (0.80, 0.72, 0.52), (1.36, 0.66, 0.32)]
    a.free = [(0.155, 0.945)]
    a.hit(*[round(0.27 + 0.08 * i, 3) for i in range(8)], 0.97)
    A.append(a)
    return A


DASH = 0.17             # Player._vesna_musou_move: from 0.4 s on she darts off anew so often, 24 m/s that run out by the next time


def darts(t):
    z = 0.0
    for i in range(11):
        u = min(1.0, max(0.0, (min(t, 2.25) - 0.4 - DASH * i) / DASH))
        z += 24.0 * DASH * (u - 0.5 * u * u)
    return 0.0, z


def fury():
    """Rail Breaker: ten darts through the crowd, a cut in each (the game picks the direction and turns her), a leap, and the end of it."""
    a = Move("musou", 2.60, VESNA, tail=0.55)
    a.travel = darts
    a.k(0.13, "out", pel=(0.0, -0.46, 0.0), r=(52, 0.40, -0.20), aim=(96, -20), l=(-52, 0.40, -0.10), aimL=(-96, -28), che=(0, 50, 0), hip=(0, 24, 0), look=(0, -4))
    a.k(0.24, "in", pel=(0.0, -0.10, 0.02), r=(-70, 0.72, 0.18), aim=(-86, -20), l=(70, 0.72, 0.22), aimL=(86, -24), che=(0, -20, 0), hip=(0, -9, 0), look=(0, -12))
    a.k(0.33, "out", pel=(0.0, -0.12, 0.0), r=(-96, 0.70, 0.14), aim=(-120, -20), l=(96, 0.70, 0.18), aimL=(120, -24), che=(-6, -16, 0), hip=(-4, -7, 0), look=(0, -10))
    hits = [round(0.5 + DASH * i, 3) for i in range(10)]
    leg = M(legs=basics.LEAP)["legs"]                             # with the right blade the right leg goes ahead, with the left one the left
    for i, h in enumerate(hits):
        side = (lambda **q: q) if i % 2 == 0 else M
        t0 = h - 0.10
        high, low = ((0.30, -0.40), (0.0, 0.0), (-0.34, 0.24))[i % 3]           # downwards, level, upwards
        a.k(t0 + 0.012, "out", **side(pel=(0.0, -0.30, -0.06), r=(-84, 0.46, high), aim=(-138, -150 * high), l=(-20, 0.44, -0.20), aimL=(-70, 6), che=(-54, 28, -8), hip=(-34, 14, -3), look=(0, -4)))
        a.k(h - 0.035, "smooth", **side(pel=(0.0, -0.07, 0.08), r=(-46, 0.58, 0.6 * high), aim=(-76, -90 * high), l=(30, 0.52, -0.16), aimL=(20, 0), che=(-20, 34, -3), hip=(-10, 18, 0), look=(0, -6), legs=leg))
        a.k(h + 0.005, "lin", **side(pel=(0.0, -0.14, 0.14), r=(2, 0.64, 0.10 * high + 0.1 * low), aim=(6, 0), l=(82, 0.60, -0.10), aimL=(94, 0), che=(20, 34, 4), hip=(16, 16, 2), look=(0, -6), legs=leg))
        a.k(h + 0.045, "lin", **side(pel=(0.0, -0.32, 0.16), r=(52, 0.56, low), aim=(74, -90 * low), l=(118, 0.68, -0.02), aimL=(136, -10), che=(50, 32, 8), hip=(34, 14, 4), look=(0, -6)))
    a.k(2.13, "out", pel=(0.0, -0.40, 0.0), r=(-104, 0.56, -0.40), aim=(-140, 20), l=(104, 0.56, -0.40), aimL=(140, 20), che=(0, 50, 0), hip=(0, 24, 0), look=(0, -6))
    a.k(2.225, "out", pel=(0.0, 0.62, 0.06), r=(-26, 0.16, 0.48), aim=(-16, -152), l=(26, 0.16, 0.48), aimL=(16, -152), che=(0, -28, 0), hip=(0, -14, 0), look=(0, 20), legs=POUNCE)
    a.k(2.30, "in", pel=(0.0, -0.42, 0.22), r=(-14, 0.60, -0.40), aim=(-10, 36), l=(14, 0.60, -0.40), aimL=(10, 36), che=(0, 52, 0), hip=(0, 23, 0), look=(0, 4), legs=LAND)
    a.k(2.36, "out", pel=(0.0, -0.52, 0.22), r=(-24, 0.58, -0.50), aim=(-28, 35), l=(24, 0.58, -0.50), aimL=(28, 35), che=(0, 56, 0), hip=(0, 25, 0), look=(0, 4))
    a.k(2.60, pel=(0.0, -0.46, 0.19), r=(-28, 0.57, -0.49), aim=(-32, 38), l=(28, 0.57, -0.49), aimL=(32, 38), che=(0, 50, 0), hip=(0, 22, 0), look=(0, 2))
    a.k(3.15, pose=S)
    a.front = [(0.0, "=")] + [(h - 0.10, "R" if i % 2 == 0 else "L") for i, h in enumerate(hits)] + [(2.15, "L")]
    a.stand = [(0.0, 0.50, 0.44), (0.36, 0.86, 0.32), (2.15, 0.66, 0.52), (2.68, 0.66, 0.32)]
    a.free = [(h - 0.085, h + 0.035) for h in hits]
    a.hit(*hits, 2.3)
    return [a]


GUARD = {**S, "root": (0, -0.235, -0.03), "hips": (8, -14, 0), "spine": (10, 0, 0), "chest": (12, 0, 0), "neck": (-11, 6, 0), "head": (-19, 10, 0),       # the blades crossed
         "upperarm_R": (-62, 37, -50), "forearm_R": (-73, -48, 66), "weapon@aim": (100, -55, -14), "upperarm_L": (-16, -10, 59), "forearm_L": (-132, 64, -35),
         "weaponL@aim": (-73, -57, 13), "thigh_L": (-63, 17, 5), "shin_L": (83, 0, 0), "foot_L": (-28, -3, -4), "thigh_R": (-19, -24, -21), "shin_R": (71, 0, 0), "foot_R": (-45, 11, 15)}


def others():
    a = basics.idle(VESNA, 5.0, sway=1.5, grip=2.2)                     # never quite still: she rocks on her toes, the blades feel their way
    a.base = {**VESNA_STANCE, "root": tuple(x * VS for x in VESNA_STANCE["root"])}      # (what the finisher films begin with, tools/gen_finishers.py)
    w = 2 * math.pi / a.length
    a.extra += [("pel", lambda t: (0.0, -0.011 * (1 - math.cos(4 * w * t)), 0.006 * math.sin(2 * w * t))),
                ("r", lambda t: (2.5 * math.sin(2 * w * t), 0.0, 0.016 * math.sin(2 * w * t + 1.2) - 0.016 * math.sin(1.2))),
                ("l", lambda t: (-2.5 * math.sin(2 * w * t), 0.0, 0.016 * math.sin(2 * w * t - 1.9) - 0.016 * math.sin(-1.9))),
                ("aim", lambda t: (6.0 * math.sin(2 * w * t), 5.0 * (1 - math.cos(2 * w * t)), 0.0)),
                ("aimL", lambda t: (5.0 * math.sin(2 * w * t), 5.0 * math.sin(3 * w * t), 0.0))]
    A = [a]
    a = Gait("walk", VESNA, (0, 1.8), T=0.84, duty=0.60, stand=(0.0, 0.13), lift=0.08, bob=0.018, sway=0.030, twist=8.0)
    a.k(0.0, pel=(0, -0.11, 0), r=(-76, 0.42, -0.50), aim=(-40, 40), l=(74, 0.41, -0.50), aimL=(40, 40), hip=(0, 5, 0), che=(0, 19, 0), look=(0, -1))
    w = 2 * math.pi / a.length
    for ch, aim, sg in (("l", "aimL", 1.0), ("r", "aim", -1.0)):        # the arms swing against the legs, the blades a little later
        a.extra += [(ch, lambda t, sg=sg: (-24.0 * math.sin(w * (t - 0.27)), 0.0, 0.02 * math.cos(2 * w * (t - 0.27)))),
                    (aim, lambda t, sg=sg: (-12.0 * math.sin(w * (t - 0.32)), 9.0 * sg * math.sin(w * (t - 0.36)), 0.0))]
    A.append(a)
    A += basics.guarded(VESNA, GUARD, 2.6)
    A.append(basics.brake(VESNA, v=7.6))

    # over the shoulder and on, the blades out to the sides like the scythes on a chariot
    a = Tumble("dodge", 0.42, VESNA, tail=0.24)
    a.travel = lambda t: (0.0, 17.0 * (min(t, 0.36) - min(t, 0.36) ** 2 / 0.72))
    curl = dict(r=(-58, 0.40, -0.16), aim=(-92, 0), l=(58, 0.40, -0.16), aimL=(92, 0), look=(0, 40))
    a.k(0.045, "out", pel=(0.0, -0.36, 0.10), r=(-50, 0.46, -0.20), aim=(-80, 6), l=(50, 0.46, -0.20), aimL=(80, 6), che=(0, 66, 0), hip=(0, 38, 0), look=(0, 34), flip=(0, 0))
    a.k(0.085, "lin", pel=(0.0, -0.27, 0.14), **curl, che=(0, 74, 0), hip=(0, 20, 0), legs=BALL, flip=(58, 0))
    a.k(0.130, "lin", pel=(0.0, -0.36, 0.16), **curl, che=(0, 74, 0), hip=(0, 8, 0), legs=BALL, flip=(136, 0))
    a.k(0.235, "lin", pel=(0.0, -0.36, 0.16), **curl, che=(0, 74, 0), hip=(0, 6, 0), legs=BALL, flip=(290, 0))
    a.k(0.325, "out", pel=(0.0, -0.52, 0.10), r=(-70, 0.56, -0.26), aim=(-100, 4), l=(70, 0.56, -0.26), aimL=(100, 4), che=(0, 62, 0), hip=(0, 26, 0), look=(0, -4), legs=LAND, flip=(360, 0))
    a.k(0.42, pel=(0.0, -0.42, 0.06), r=(-78, 0.54, -0.28), aim=(-80, 14), l=(58, 0.50, -0.30), aimL=(56, 16), che=(-10, 44, 0), hip=(-8, 18, 0), look=(0, 0), flip=(360, 0))
    a.k(0.66, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.50, 0.32), (0.36, 0.56, 0.34)]
    a.free = [(0.03, 0.30)]
    a.floor = [(0.115, 0.30)]
    A.append(a)

    # a cat's leap backwards, eyes on them, down on all fours but for the blades
    a = basics.dodge(VESNA, 0.42, back=True)
    a.k(0.06, "out", pel=(0.0, -0.34, 0.02), r=(-40, 0.52, -0.22), aim=(-28, 6), l=(40, 0.52, -0.22), aimL=(28, 6), che=(0, 40, 0), hip=(0, 16, 0), look=(0, -4))
    a.k(0.17, "out", pel=(0.0, 0.20, -0.04), r=(-62, 0.62, 0.06), aim=(-66, -20), l=(62, 0.62, 0.10), aimL=(66, -24), che=(0, 34, 0), hip=(0, 30, 0), look=(0, -6), legs=TUCK)
    a.k(0.31, "in", pel=(0.0, -0.44, -0.02), r=(-54, 0.62, -0.36), aim=(-66, 18), l=(54, 0.62, -0.36), aimL=(66, 18), che=(0, 54, 0), hip=(0, 26, 0), look=(0, -10), legs=LAND)
    a.k(0.42, "out", pel=(0.0, -0.46, 0.0), r=(-60, 0.60, -0.38), aim=(-74, 18), l=(56, 0.60, -0.38), aimL=(70, 18), che=(0, 50, 0), hip=(0, 23, 0), look=(0, -8))
    a.k(0.64, pose=S)
    a.stand = [(0.0, 0.50, 0.34), (0.1, 0.60, 0.44), (0.48, 0.66, 0.32)]
    a.free = [(0.085, 0.285)]
    A.append(a)
    for n, yaw in (("hit", 0.0), ("hit_b", 180.0), ("hit_l", 90.0), ("hit_r", -90.0)):
        A.append(basics.flinch(VESNA, n, 0.36, yaw, 1.05, travel=(2.6, 16.0)))

    # she cannot stand still: a blade goes round her hand, her neck cracks, she is up on her toes, and down again like a spring
    a = Tumble("idle_b", 4.4, VESNA)
    a.soft = False
    a.k(0.0, pose=S, tilt=0)
    a.k(0.42, pel=(0.03, -0.12, -0.02), hip=(-18, 3, 2), che=(-30, 14, -2), look=(-30, 8, 1), r=(-72, 0.52, -0.20), aim=(-38, -34), l=(74, 0.42, -0.46), aimL=(44, 6))
    a.k(1.22, "lin", pel=(0.035, -0.11, -0.02), hip=(-18, 3, 2), che=(-32, 13, -2), look=(-34, 4, 1), r=(-74, 0.54, -0.14), aim=(-46, -700), l=(76, 0.41, -0.48), aimL=(46, 10))
    a.k(1.42, "out", pel=(0.03, -0.14, -0.01), hip=(-18, 4, 2), che=(-28, 17, -2), look=(-26, 10, 1), r=(-70, 0.52, -0.27), aim=(-40, -742), l=(74, 0.42, -0.46), aimL=(42, 4))
    a.k(1.80, pel=(0.0, -0.09, -0.01), hip=(-10, 2, 0), che=(-10, 9, 4), look=(10, 4, 1), tilt=0, r=(-80, 0.44, -0.48), aim=(-50, -690), l=(80, 0.42, -0.48), aimL=(50, 24))
    a.k(2.12, "out", pel=(-0.01, -0.085, -0.01), hip=(-10, 2, 0), che=(-10, 8, 7), look=(12, 2, 1), tilt=27, r=(-82, 0.43, -0.46), aim=(-54, -690), l=(82, 0.42, -0.50), aimL=(54, 26))
    a.k(2.52, "out", pel=(0.02, -0.085, -0.01), hip=(-10, 2, 0), che=(-10, 8, -7), look=(-10, 2, 1), tilt=-27, r=(-80, 0.43, -0.50), aim=(-54, -688), l=(80, 0.42, -0.46), aimL=(54, 26))
    a.k(2.80, pel=(0.0, -0.10, 0.0), hip=(-14, 3, 0), che=(-14, 12, 0), look=(0, 0, 1), tilt=0, r=(-80, 0.44, -0.46), aim=(-52, -692), l=(76, 0.43, -0.46), aimL=(50, 22))
    for i in range(4):                                            # bouncing: hips up, the arms hang and shake
        t, s = 2.80 + 0.26 * i, (1 if i % 2 else -1)
        a.k(t + 0.11, "out", pel=(0.030 * s, 0.035, 0.0), hip=(-14 + 3 * s, 3, 1.5 * s), che=(-14 - 3 * s, 11, -s), r=(-82, 0.45, -0.42), aim=(-56, -696 - 10 * s), l=(78, 0.44, -0.42), aimL=(54, 16 + 10 * s))
        a.k(t + 0.26, "in", pel=(0.030 * s, -0.115, 0.0), hip=(-14 + 2 * s, 4, s), che=(-14 - 2 * s, 14, -s), r=(-80, 0.44, -0.48), aim=(-52, -688 + 8 * s), l=(76, 0.43, -0.48), aimL=(50, 26 - 8 * s))
    a.k(4.02, "out", pel=(0.0, -0.225, 0.01), hip=(-22, 8, 0), che=(-32, 34, -3), look=(0, -2, 1), r=(-90, 0.56, -0.34), aim=(-58, -728), l=(62, 0.55, -0.32), aimL=(50, -14))
    a.k(4.40, pose=S)
    w = 2 * math.pi / 2.2
    a.extra.append(("che", lambda t: (0.0, -1.4 * math.sin(w * t), 0.0)))
    A.append(a)

    # one blade over the shoulder, a fist on the hip; now and then she lets both of them go round
    a = Move("victory", 5.0, VESNA, loop=True)
    a.soft = False
    ease = dict(pel=(0.035, -0.035, 0.0), hip=(-16, -2, 5), che=(-6, -5, -4), look=(6, -7), r=(-52, 0.33, -0.10), aim=(-14, -164), l=(78, 0.31, -0.50), aimL=(146, 44), elL=(1.0, -0.3, -0.5))
    a.k(0.0, **ease).k(3.05, **ease)
    a.k(3.30, "out", **{**ease, "pel": (0.0, -0.06, 0.0), "che": (-10, 4, -2), "hip": (-14, 1, 2), "look": (0, -2), "r": (-74, 0.52, -0.16), "aim": (-14, -60), "l": (70, 0.50, -0.20), "aimL": (30, 10)})
    a.k(3.72, "lin", pel=(0.0, -0.05, 0.0), che=(-2, 2, 1), hip=(-10, 0, 0), look=(0, -4), r=(-78, 0.55, -0.12), aim=(-10, 300), l=(74, 0.54, -0.14), aimL=(14, 340), elL=(0.8, -0.8, -0.5))
    a.k(4.16, "lin", pel=(0.01, -0.05, 0.0), che=(-4, 0, 0), hip=(-12, 0, 2), look=(2, -5), r=(-72, 0.50, -0.10), aim=(-12, 540), l=(78, 0.48, -0.24), aimL=(60, 724), elL=(0.9, -0.6, -0.5))
    a.k(4.42, "out", **{**ease, "aim": (-14, 556), "aimL": (146, 764)})
    a.k(5.0, **{**ease, "aim": (-14, 556), "aimL": (146, 764)})
    basics.live(a, 5.0, breath=1.7, look=1.2, sway=0.6, grip=0.2)
    a.stand = [(0.0, 0.10, 0.34)]
    A.append(a)

    # overhand with the left hand, its blade turned out of the way, the right one points out whom she means
    a = Move("throw", 0.62, VESNA, tail=0.36)
    a.k(0.150, "out", pel=(-0.03, -0.20, -0.12), r=(-12, 0.58, -0.10), aim=(-4, -6), l=(130, 0.44, 0.26), aimL=(150, -30), elL=(1.0, 0.1, 0.0), che=(50, -8, 9), hip=(30, -2, 3), look=(0, -4))
    a.k(0.275, "in", pel=(0.0, -0.22, 0.16), r=(-70, 0.50, -0.24), aim=(-70, 4), l=(10, 0.62, 0.26), aimL=(70, -44), elL=(1.0, 0.1, 0.2), che=(-18, 20, -4), hip=(-14, 9, 0), look=(0, -2))
    a.k(0.360, "out", pel=(0.0, -0.27, 0.20), r=(-104, 0.60, -0.18), aim=(-122, 0), l=(-28, 0.52, -0.24), aimL=(-20, 20), che=(-44, 30, -7), hip=(-28, 13, -2), look=(0, 0))
    a.k(0.62, pel=(0.0, -0.23, 0.12), r=(-98, 0.56, -0.24), aim=(-104, 10), l=(-10, 0.48, -0.30), aimL=(0, 20), che=(-38, 26, -5), hip=(-25, 11, -1), look=(0, 0))
    a.k(0.98, pose=S)
    a.front = [(0.0, "="), (0.12, "L")]
    a.stand = [(0.0, 0.66, 0.32), (0.13, 0.84, 0.30), (0.68, 0.66, 0.32)]
    a.hit(0.28)
    A.append(a)
    return A


def moves():
    A = attacks() + charges() + fury() + others()
    base = merge(S, LEGS_NEUTRAL, {"root": (0, -0.05, 0), "hips": (6, 0, 0), "spine": (20, 0, 0), "chest": (6, 0, 0), "neck": (0, 0, 0), "head": (-26, 0, 0),
                                   "upperarm_R": (18, 0, -26), "forearm_R": (-34, 0, 0), "weapon@aim": (-118, 26, 0),
                                   "upperarm_L": (18, 0, 26), "forearm_L": (-34, 0, 0), "weaponL@aim": (118, 26, 0)})
    for a in basics.runs(base, 0.50, 8.3, amp=64, knee=118, arm=36, arms_free=True, twist=11):
        ride = a.overlays[0]                                   # (the blades follow the shoulders half as far: more turns the wrists over)
        a.overlay(lambda b, t, ride=ride: (-0.55 * ride(b, t)[0], 0, 0) if b in ("weapon@aim", "weaponL@aim") else None)
        A.append(a)
    A += [lay(a, ("weapon", "weapon_L"), 0.62) for a in basics.falls(S, rise=0.7)]
    for a in A:
        if a.name in QUICK:
            a.fps = 60
    return A
