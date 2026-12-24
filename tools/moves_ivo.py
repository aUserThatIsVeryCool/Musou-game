"""Ivo Raszek's moves (keyed as described in moves.py): a fencer and a rider. He stands upright behind the point of his sabre, the right foot
ahead, the revolver out of sight behind his hip until it is wanted; long clean lines, and a shot goes through all of him."""
import math

import numpy as np

import basics
import footwork
from gen_characters import LEGS_NEUTRAL, merge
from gen_recruits import IS, IVO_STANCE
from glb import Anim, Track, _set_hand, align, euler_deg, evaluate_pose, mat_to_quat, normalize, quat_to_mat, rot_x, slerp, v3
from moves import Gait, Move, Style, _Arm, _pose, elbow, smooth, turn_of, ypr
from moves_vesna import lay

S = {                           # en garde: side-on, the point at their eyes
    "root": (0, -0.09, 0), "hips": (0, 36, 0), "spine": (1, -2, 0), "chest": (1, -2, 0), "neck": (-1, -11, 1), "head": (-2, -19, 2),
    "upperarm_R": (-3, 1, -35), "forearm_R": (-76, 21, -23), "hand_R": (0, 0, 0), "weapon@aim": (-32, -36, 0),
    "upperarm_L": (14, 5, 28), "forearm_L": (-41, 9, -27), "hand_L": (0, 0, 0), "weapon_L": (0, 0, 0), "scale:weapon_L": IVO_STANCE["scale:weapon_L"],
    "thigh_L": (-6, 28, 14), "shin_L": (44, 0, 0), "foot_L": (-34, -4, -14), "thigh_R": (-33, -29, 0), "shin_R": (52, 0, 0), "foot_R": (-20, -4, 1)}
IVO = Style(S, follow=(0.55, 0.34), weight=0.4, edge=-1, tip=0.8)
ELBOW = (0.55, -0.15, -1.0)     # an arm that hangs or swings back has its elbow behind it


class Gun(Move):
    """A Move with the revolver in the left hand. Two channels more:

        gun    yaw, pitch, roll       where the barrel points (+ pitch down)
        arm    weight, reach, level   weight 1: the arm is stretched along the barrel, the hand so far (m) from the shoulder (0: it is where `l`
                                      says); level 1: the revolver upright, sights on top (0: it lies as the arm happens to turn the hand)

    kick(t, power) is a shot: the barrel jumps up, the elbow gives, the shoulder is thrown back and takes the hips along.
    twirl = [(t0, t1, turns)]: the revolver goes round on his finger."""

    twirl = ()

    def _from_pose(self, sk, pose, near):
        c = super()._from_pose(sk, pose, near)
        tr = {b: Track([(0.0, tuple(float(x) for x in v), "smooth")]) for b, v in {**self.style.stance, **pose}.items()}
        G, _ = _pose(sk, *evaluate_pose(sk, tr, (), 0.0))
        c["gun"] = ypr(G["hand_L"] @ rot_x(math.radians(90)), near.get("gun", (0, 0, 0)))
        c["arm"], c["elL"] = (0.0, 0.5, 0.0), ELBOW
        return c

    def leaves(self, sk, t):
        c = super().leaves(sk, t)
        turn = float(Anim.sample(self._tracks(sk)["turn"], t)[0])
        c["gun"] = ((c["gun"][0] + turn + 180.0) % 360.0 - 180.0,) + tuple(c["gun"][1:])
        return c

    def kick(self, t, p=1.0):
        for ch, amp, t0, t1, t2 in (("gun", (-2.0, -36.0, 5.0), 0.0, 0.030, 0.20), ("arm", (0.0, -0.13, 0.0), 0.0, 0.040, 0.21), ("l", (3.0, -0.07, 0.03), 0.0, 0.038, 0.20),
                                    ("che", (10.0, -7.0, -3.0), 0.008, 0.058, 0.27), ("hip", (4.5, -2.5, 0.0), 0.016, 0.075, 0.30), ("pel", (0.0, -0.010, -0.040), 0.012, 0.080, 0.31),
                                    ("look", (0.0, -4.5, 0.0), 0.012, 0.055, 0.24), ("r", (-3.0, 0.0, 0.014), 0.018, 0.075, 0.29), ("aim", (-4.0, -5.0, 0.0), 0.024, 0.085, 0.31)):
            self.extra.append((ch, basics.jolt(tuple(x * p for x in amp), t + t0, t + t1, t + t2)))
        self.hits.append(t)
        return self

    def solve(self, sk, times):
        frames = super().solve(sk, times)
        k = float(sk.gpos["head"][1]) / 1.57
        tr, arm, out = self._tr, _Arm(sk), []
        ua, fa, hd = "upperarm_L", "forearm_L", "hand_L"
        ru, rf = normalize(sk.local(fa)), normalize(sk.local(hd))

        def at(n, t, d=(0.0, 0.0, 0.0)):
            if n not in tr:
                return np.array(d, float)
            v = np.array(Anim.sample(tr[n], t % self.length if self.loop else min(max(t, 0.0), self.length)), float)
            for c, fn in self.extra:
                if c == n:
                    v = v + np.asarray(fn(t), float)
            return v
        for (L, off), t in zip(frames, times):
            t, L = float(t), dict(L)
            G, P = _pose(sk, L, off)
            turn = at("turn", t)[0]
            y, p, r = at("gun", t)
            A = turn_of(y + turn, p, r)
            c, (w, reach, level) = at("l", t), at("arm", t)
            a = math.radians(c[0] + turn)
            hand = 0.5 * (P[ua] + P["upperarm_R"]) + v3(math.sin(a) * c[1], c[2], math.cos(a) * c[1]) * k
            hand = hand * (1.0 - w) + (P[ua] + A[:, 2] * reach * k) * w
            up = A @ rot_x(math.radians(-90))
            pole = at("elL", t, ELBOW)
            if float(np.linalg.norm(pole - v3(ELBOW))) < 0.02:      # (nothing special: it turns with the arm)
                pole = elbow(G["chest"].T @ (hand - P[ua]), 1.0)
            arm(L, G, P, "L", hand, ("hand", up), pole)
            # the hand on that arm: turned as the arm has turned it, or level
            G, P = _pose(sk, L, off)
            Gp = G[sk.parent[ua]]
            G[ua] = align(Gp @ ru, P[fa] - P[ua]) @ Gp
            G[fa] = align(G[ua] @ rf, P[hd] - P[fa]) @ G[ua]
            loose = align(P[hd] - P[fa], A[:, 2]) @ G[fa]
            R = quat_to_mat(slerp(mat_to_quat(loose), mat_to_quat(up), min(1.0, max(0.0, level))))
            L[ua], L[fa] = Gp.T @ G[ua], G[ua].T @ G[fa]
            rel = G[fa].T @ R
            _set_hand(sk, L, G, "L", R, math.atan2(rel[0, 2] - rel[2, 0], rel[0, 0] + rel[2, 2]))
            for t0, t1, n in self.twirl:
                if t0 < t < t1:
                    L["weapon_L"] = rot_x(math.radians(-360.0 * n * smooth(t, t0, t1)))
            out.append((L, off))
        return out


def attacks():
    A = []
    back = dict(l=(140, 0.44, -0.40), gun=(150, 52))                  # the revolver out of the way behind him

    # 1  a cut from the right shoulder across, on a lunge of the front foot
    a = Gun("atk1", 0.55, IVO, tail=0.40)
    a.k(0.080, "out", pel=(-0.02, -0.10, -0.13), r=(-80, 0.42, 0.12), aim=(-146, -36), l=(108, 0.36, -0.44), gun=(60, 50), che=(-34, -4, -5), hip=(-6, 0, -1))
    a.k(0.160, "in", pel=(0.0, -0.19, 0.12), r=(-4, 0.66, -0.08), aim=(-6, 5), **back, che=(28, 14, 3), hip=(28, 6, 1))
    a.k(0.215, "lin", pel=(0.02, -0.20, 0.18), r=(46, 0.61, -0.16), aim=(76, 6), l=(150, 0.48, -0.34), gun=(158, 46), che=(54, 13, 6), hip=(40, 6, 2))
    a.k(0.310, "out", pel=(0.02, -0.18, 0.16), r=(74, 0.50, -0.18), aim=(122, 2), l=(152, 0.48, -0.34), gun=(160, 46), che=(66, 9, 7), hip=(45, 5, 2))
    a.k(0.55, pel=(0.02, -0.17, 0.13), r=(74, 0.49, -0.19), aim=(122, 4), l=(148, 0.46, -0.36), gun=(154, 50), che=(64, 9, 6), hip=(44, 5, 2))
    a.k(0.95, pose=S)
    a.front = [(0.0, "R")]
    a.stand = [(0.0, 0.54, 0.22), (0.05, 0.86, 0.22), (0.62, 0.54, 0.22)]
    a.hit(0.16)
    A.append(a)

    # 2  back the same way, over the front foot, the arm at full length
    a = Gun("atk2", 0.55, IVO, tail=0.40)
    a.k(0.075, "out", pel=(0.03, -0.20, -0.04), r=(78, 0.42, -0.08), aim=(146, -10), l=(136, 0.42, -0.42), gun=(140, 54), che=(70, 9, 7), hip=(50, 5, 2))
    a.k(0.160, "in", pel=(0.0, -0.19, 0.14), r=(6, 0.66, -0.06), aim=(6, 0), l=(104, 0.40, -0.40), gun=(84, 44), che=(14, 12, -1), hip=(22, 6, 0))
    a.k(0.215, "lin", pel=(-0.02, -0.17, 0.19), r=(-50, 0.68, 0.0), aim=(-80, -6), l=(84, 0.42, -0.38), gun=(56, 40), che=(-22, 8, -5), hip=(0, 4, -2))
    a.k(0.310, "out", pel=(-0.02, -0.14, 0.17), r=(-78, 0.64, 0.00), aim=(-122, -6), l=(78, 0.42, -0.40), gun=(46, 44), che=(-34, 3, -6), hip=(-6, 2, -2))
    a.k(0.55, pel=(-0.02, -0.14, 0.14), r=(-78, 0.62, -0.05), aim=(-122, -2), l=(80, 0.40, -0.42), gun=(48, 48), che=(-32, 3, -5), hip=(-4, 2, -2))
    a.k(0.95, pose=S)
    a.front = [(0.0, "R")]
    a.stand = [(0.0, 0.70, 0.22), (0.05, 0.86, 0.22), (0.62, 0.54, 0.22)]
    a.hit(0.16)
    A.append(a)

    # 3  the lunge: from the heel behind him to the point one line
    a = Gun("atk3", 0.60, IVO, tail=0.42)
    a.k(0.105, "out", pel=(-0.01, -0.12, -0.18), r=(-66, 0.34, -0.10), aim=(-4, -4), l=(112, 0.38, -0.36), gun=(80, 40), che=(-14, 0, -2), hip=(6, 2, 0))
    a.k(0.205, "in", pel=(0.0, -0.36, 0.38), r=(-3, 0.74, -0.03), aim=(0, 0), l=(166, 0.60, -0.10), gun=(172, 18), che=(62, 13, 0), hip=(50, 7, 0))
    a.k(0.300, "out", pel=(0.0, -0.38, 0.43), r=(-2, 0.76, -0.04), aim=(0, 1), l=(168, 0.61, -0.09), gun=(174, 16), che=(66, 14, 0), hip=(52, 7, 0))
    a.k(0.60, pel=(0.0, -0.34, 0.37), r=(-4, 0.72, -0.05), aim=(0, -1), l=(164, 0.58, -0.14), gun=(168, 22), che=(60, 11, 0), hip=(49, 6, 0))
    a.k(1.02, pose=S)
    a.steps = [("L", 0.0, 0.11, 0.09, -0.12, 60), ("R", 0.085, 0.205, -0.07, 0.62, 2), ("L", 0.20, 0.30, 0.10, -0.74, 62), ("L", 0.62, 0.78, 0.11, -0.26, 58), ("R", 0.76, 0.92, -0.08, 0.28, 3)]
    a.hit(0.21)
    A.append(a)

    # 4  once round on the front foot, the sabre carried all the way
    a = Gun("atk4", 0.75, IVO, tail=0.40)
    a.k(0.100, "out", pel=(0.02, -0.20, 0.12), r=(70, 0.40, -0.04), aim=(132, -8), l=(130, 0.40, -0.42), gun=(130, 54), che=(64, 8, 6), hip=(50, 5, 2), turn=0)
    a.k(0.195, "in", pel=(0.0, -0.16, 0.08), r=(-8, 0.66, -0.06), aim=(-2, 0), l=(118, 0.48, -0.30), gun=(112, 34), che=(8, 7, -3), hip=(8, 4, -1), turn=-110)
    a.k(0.300, "lin", pel=(0.0, -0.13, 0.05), r=(-60, 0.72, -0.04), aim=(-76, 0), l=(112, 0.56, -0.24), gun=(108, 24), che=(-12, 5, -4), hip=(-6, 3, -2), turn=-285)
    a.k(0.385, "out", pel=(-0.01, -0.17, 0.08), r=(-80, 0.72, 0.02), aim=(-108, -6), l=(104, 0.52, -0.30), gun=(92, 30), che=(-24, 7, -5), hip=(-4, 4, -2), turn=-360)
    a.k(0.75, pel=(-0.01, -0.13, 0.05), r=(-78, 0.66, -0.04), aim=(-104, -4), l=(100, 0.44, -0.38), gun=(80, 44), che=(-18, 5, -4), hip=(4, 3, -1), turn=-360)
    a.k(1.15, pose=S)
    a.front = [(0.0, "="), (0.3, "R")]
    a.stand = [(0.0, 0.64, 0.24), (0.34, 0.74, 0.30), (0.82, 0.54, 0.22)]
    a.hit(0.3)
    A.append(a)

    # 5  across, back again, and with the sabre still flying behind him the revolver comes up in front
    a = Gun("atk5", 0.85, IVO, tail=0.42)
    a.k(0.070, "out", pel=(-0.02, -0.13, -0.08), r=(-82, 0.42, 0.10), aim=(-144, -32), l=(104, 0.36, -0.44), gun=(56, 50), che=(-38, -2, -5), hip=(-12, 1, -2))
    a.k(0.150, "in", pel=(0.0, -0.19, 0.10), r=(-2, 0.65, -0.08), aim=(-4, 5), **back, che=(28, 13, 3), hip=(28, 6, 1))
    a.k(0.195, "lin", pel=(0.02, -0.20, 0.13), r=(46, 0.58, -0.14), aim=(78, 4), **back, che=(52, 12, 6), hip=(40, 5, 2))
    a.k(0.255, "out", pel=(0.02, -0.20, 0.10), r=(68, 0.46, -0.10), aim=(128, -6), l=(130, 0.40, -0.40), gun=(126, 50), che=(60, 9, 6), hip=(44, 5, 2))
    a.k(0.320, "in", pel=(0.0, -0.19, 0.14), r=(4, 0.66, -0.06), aim=(4, 0), l=(92, 0.36, -0.34), gun=(56, 34), che=(8, 11, -1), hip=(12, 5, 0))
    a.k(0.370, "lin", pel=(-0.01, -0.18, 0.16), r=(-54, 0.68, -0.02), aim=(-84, -4), l=(70, 0.34, -0.26), gun=(30, 14), che=(-32, 8, -5), hip=(-20, 4, -2))
    a.k(0.460, "out", pel=(-0.01, -0.15, 0.16), r=(-112, 0.62, -0.16), aim=(-148, 10), l=(46, 0.40, -0.12), gun=(6, 0), arm=(0.6, 0.46, 0.6), che=(-58, 2, -5), hip=(-42, 1, -2), look=(0, 1))
    a.k(0.555, "out", pel=(0.0, -0.17, 0.17), r=(-124, 0.62, -0.20), aim=(-160, 14), gun=(0, 0), arm=(1, 0.565, 1), che=(-64, 3, -3), hip=(-46, 2, -1), look=(0, 2))
    a.k(0.620, "lin", pel=(0.0, -0.17, 0.17), r=(-124, 0.62, -0.20), aim=(-160, 14), gun=(0, 0), arm=(1, 0.565, 1), che=(-64, 3, -3), hip=(-46, 2, -1), look=(0, 2))
    a.k(0.85, pel=(0.0, -0.15, 0.13), r=(-118, 0.58, -0.26), aim=(-150, 20), gun=(2, 6), arm=(1, 0.53, 1), che=(-58, 3, -3), hip=(-42, 2, -1), look=(0, 1))
    a.k(1.27, pose=S)
    a.kick(0.6, 1.25)
    a.front = [(0.0, "R"), (0.38, "L"), (0.94, "R")]
    a.stand = [(0.0, 0.54, 0.22), (0.04, 0.80, 0.22), (0.40, 0.78, 0.20), (0.96, 0.54, 0.22)]
    a.hit(0.15, 0.32)
    a.hits.sort()
    A.append(a)

    # 6  up from the right hip, round over his head, and down
    a = Gun("atk6", 0.90, IVO, tail=0.42)
    a.k(0.110, "out", pel=(-0.03, -0.25, -0.08), r=(-98, 0.50, -0.42), aim=(-146, 26), l=(92, 0.38, -0.42), gun=(40, 40), che=(-46, 18, -6), hip=(-18, 8, -2))
    a.k(0.215, "in", pel=(0.0, -0.13, 0.12), r=(-8, 0.66, -0.10), aim=(-8, -10), **back, che=(18, 5, 2), hip=(22, 3, 1))
    a.k(0.275, "lin", pel=(0.01, -0.02, 0.14), r=(26, 0.48, 0.38), aim=(44, -76), l=(146, 0.48, -0.34), gun=(150, 40), che=(38, -9, 4), hip=(34, -4, 1), look=(0, -6))
    a.k(0.400, "out", pel=(0.0, 0.01, 0.06), r=(-22, 0.18, 0.48), aim=(-14, -154), l=(134, 0.50, -0.28), gun=(136, 34), che=(0, -14, 0), hip=(16, -6, 0), look=(0, 3))
    a.k(0.525, "in", pel=(0.0, -0.33, 0.34), r=(-2, 0.66, -0.16), aim=(0, 18), l=(158, 0.58, -0.16), gun=(164, 22), che=(36, 30, 2), hip=(32, 13, 0), look=(0, 3))
    a.k(0.590, "out", pel=(0.0, -0.37, 0.37), r=(2, 0.60, -0.40), aim=(4, 40), l=(160, 0.58, -0.14), gun=(166, 20), che=(42, 33, 3), hip=(35, 14, 1), look=(0, 3))
    a.k(0.90, pel=(0.0, -0.30, 0.28), r=(0, 0.57, -0.40), aim=(4, 36), l=(156, 0.54, -0.20), gun=(160, 28), che=(38, 26, 3), hip=(33, 11, 1), look=(0, 2))
    a.k(1.32, pose=S)
    a.front = [(0.0, "R")]
    a.stand = [(0.0, 0.54, 0.22), (0.05, 0.74, 0.24), (0.42, 1.02, 0.22), (0.98, 0.54, 0.22)]
    a.hit(0.22, 0.53)
    A.append(a)

    # 7  Deserter's Verdict: low all the way round, then he draws himself up behind the revolver: left, centre, right
    a = Gun("atk7", 1.30, IVO, tail=0.45)
    a.k(0.110, "out", pel=(0.02, -0.32, 0.06), r=(66, 0.42, -0.26), aim=(130, 8), l=(128, 0.40, -0.42), gun=(128, 50), che=(62, 22, 7), hip=(48, 10, 3), turn=0)
    a.k(0.210, "in", pel=(0.0, -0.27, 0.05), r=(-8, 0.66, -0.24), aim=(-4, 6), l=(112, 0.50, -0.26), gun=(104, 24), che=(8, 14, -3), hip=(8, 7, -1), turn=-120)
    a.k(0.320, "lin", pel=(0.0, -0.20, 0.05), r=(-58, 0.72, -0.12), aim=(-72, 0), l=(100, 0.56, -0.18), gun=(94, 16), che=(-14, 8, -5), hip=(-8, 4, -2), turn=-290)
    a.k(0.420, "out", pel=(-0.01, -0.15, 0.08), r=(-98, 0.68, -0.06), aim=(-128, -2), l=(56, 0.46, -0.14), gun=(30, 4), arm=(0.4, 0.46, 0.4), che=(-46, 4, -6), hip=(-32, 2, -3), turn=-360)
    a.k(0.560, "out", pel=(0.0, -0.10, 0.08), r=(-126, 0.60, -0.24), aim=(-158, 22), gun=(0, 0), arm=(1, 0.575, 1), che=(-66, -1, -3), hip=(-48, 0, -1), look=(0, 1), turn=-360)
    a.k(1.060, "lin", pel=(0.0, -0.10, 0.08), r=(-126, 0.60, -0.24), aim=(-158, 22), gun=(0, 0), arm=(1, 0.575, 1), che=(-66, -1, -3), hip=(-48, 0, -1), look=(0, 1), turn=-360)
    a.k(1.30, "out", pel=(0.0, -0.08, 0.04), r=(-122, 0.54, -0.32), aim=(-150, 30), l=(34, 0.40, 0.02), gun=(4, -72), arm=(0, 0.5, 0), che=(-52, -3, -2), hip=(-36, -1, 0), look=(0, -2), turn=-360)
    a.k(1.75, pose=S)
    for t, p in ((0.66, 1.0), (0.84, 1.0), (1.02, 1.25)):
        a.kick(t, p)
    a.front = [(0.0, "R"), (0.34, "L"), (1.42, "R")]
    a.stand = [(0.0, 0.66, 0.26), (0.36, 0.62, 0.22), (1.44, 0.54, 0.22)]
    a.hit(0.32)
    a.hits.sort()
    A.append(a)
    return A


KNEE = {"thigh_R": (-76, 0, -8), "shin_R": (86, 0, 0), "foot_R": (28, 0, 0), "thigh_L": (12, 0, 6), "shin_L": (26, 0, 0), "foot_L": (44, 0, 0)}
TUCK = {"thigh_R": (-88, 0, -10), "shin_R": (104, 0, 0), "foot_R": (22, 0, 0), "thigh_L": (-52, 0, 10), "shin_L": (102, 0, 0), "foot_L": (28, 0, 0)}
OTHER = {"thigh_R": (-26, 0, -8), "shin_R": (88, 0, 0), "foot_R": (34, 0, 0), "thigh_L": (-70, 0, 8), "shin_L": (92, 0, 0), "foot_L": (26, 0, 0)}
LAND = {"thigh_R": (-76, 0, -10), "shin_R": (84, 0, 0), "foot_R": (-8, 0, 0), "thigh_L": (-12, 0, 14), "shin_L": (74, 0, 0), "foot_L": (-26, 0, 0)}
STRIDE = {"thigh_R": (-84, 0, -6), "shin_R": (72, 0, 0), "foot_R": (6, 0, 0), "thigh_L": (24, 0, 6), "shin_L": (26, 0, 0), "foot_L": (38, 0, 0)}
REACH = {"thigh_R": (-80, 0, -6), "shin_R": (30, 0, 0), "foot_R": (-8, 0, 0), "thigh_L": (20, 0, 6), "shin_L": (46, 0, 0), "foot_L": (36, 0, 0)}


def charges():
    A = []

    # C1  out of a deep crouch the sabre rips upwards and takes him with it
    a = Gun("charge1", 0.80, IVO, tail=0.42)
    a.k(0.140, "out", pel=(-0.02, -0.36, -0.08), r=(-108, 0.50, -0.50), aim=(-152, 25), l=(100, 0.40, -0.40), gun=(50, 30), che=(-40, 36, -6), hip=(-14, 16, -2), look=(0, -6))
    a.k(0.265, "in", pel=(0.0, -0.10, 0.12), r=(-6, 0.66, -0.14), aim=(-6, -4), l=(140, 0.46, -0.36), gun=(146, 40), che=(18, 8, 2), hip=(20, 4, 1), look=(0, -4))
    a.k(0.330, "lin", pel=(0.01, 0.18, 0.16), r=(12, 0.46, 0.42), aim=(18, -92), l=(152, 0.54, -0.28), gun=(156, 26), che=(38, -16, 4), hip=(34, -8, 1), look=(0, -14), legs=KNEE)
    a.k(0.440, "out", pel=(0.01, 0.26, 0.16), r=(16, 0.34, 0.52), aim=(34, -116), l=(154, 0.56, -0.24), gun=(158, 22), che=(42, -20, 4), hip=(36, -10, 1), look=(0, -16), legs=KNEE)
    a.k(0.600, "in", pel=(0.0, -0.24, 0.10), r=(-2, 0.46, 0.16), aim=(10, -70), l=(142, 0.46, -0.36), gun=(146, 40), che=(34, 10, 2), hip=(34, 5, 0), look=(0, -2), legs=LAND)
    a.k(0.80, pel=(0.0, -0.18, 0.05), r=(-12, 0.50, -0.14), aim=(8, -48), l=(126, 0.40, -0.44), gun=(130, 54), che=(34, 6, 1), hip=(36, 3, 0), look=(0, 0))
    a.k(1.22, pose=S)
    a.front = [(0.0, "R")]
    a.stand = [(0.0, 0.54, 0.24), (0.3, 0.60, 0.28), (0.86, 0.54, 0.22)]
    a.hit(0.28)
    A.append(a)

    # C2  Six Shooter: the revolver at the hip, the heel of the sabre hand strikes the hammer back, six times; then it goes round on his finger
    a = Gun("charge2", 1.40, IVO, tail=0.42)
    hip = dict(pel=(0.02, -0.15, -0.02), hip=(-22, -2, 0), che=(-30, -5, 2), look=(0, 3), l=(40, 0.35, -0.38), gun=(0, 1), arm=(0, 0.5, 1))
    up, down = dict(r=(14, 0.40, -0.17), aim=(-104, -36)), dict(r=(24, 0.36, -0.27), aim=(-94, -20))
    a.k(0.130, "out", **{**hip, "pel": (0.02, -0.17, -0.02)}, r=(-46, 0.46, -0.10), aim=(-92, -44))
    a.k(0.225, "out", **hip, **up)
    hits = [round(0.3 + 0.1 * i, 3) for i in range(6)]
    for i, h in enumerate(hits):
        a.k(h - 0.035, "smooth", **hip, **up)
        a.k(h + 0.002, "in", **hip, **down)
        a.k(h + 0.030, "lin", **hip, r=(34, 0.27, -0.27), aim=(-88, -16))
        a.kick(h, 0.55 if i < 5 else 1.0)
    a.k(0.930, "out", **{**hip, "l": (38, 0.36, -0.34)}, r=(-64, 0.50, -0.24), aim=(-70, -34))
    a.k(1.200, **{**hip, "l": (44, 0.34, -0.38), "gun": (6, 8)}, r=(-72, 0.52, -0.30), aim=(-60, -30))
    a.k(1.40, pel=(0.01, -0.12, 0.0), hip=(-8, -1, 0), che=(-14, -3, 1), look=(0, 0), l=(56, 0.34, -0.44), gun=(12, 40), arm=(0, 0.5, 0), r=(-66, 0.52, -0.30), aim=(-40, -34))
    a.k(1.82, pose=S)
    a.twirl = [(0.93, 1.26, 2)]
    a.front = [(0.0, "R"), (0.04, "L"), (1.46, "R")]
    a.stand = [(0.0, 0.54, 0.22), (0.05, 0.62, 0.36), (1.48, 0.54, 0.22)]
    a.soft = False
    A.append(a)

    # C3  Cavalry Sweep: down on his haunches, the blade all the way round at the height of a horse's knees, and up with it
    a = Gun("charge3", 1.00, IVO, tail=0.44)
    a.k(0.140, "out", pel=(0.02, -0.43, 0.0), r=(66, 0.42, -0.34), aim=(134, 12), l=(120, 0.42, -0.38), gun=(120, 36), che=(60, 36, 7), hip=(46, 16, 3), look=(0, -4), turn=0)
    a.k(0.265, "in", pel=(0.0, -0.44, 0.04), r=(-6, 0.66, -0.46), aim=(-8, 12), l=(108, 0.54, -0.20), gun=(100, 10), che=(10, 32, -4), hip=(10, 14, -2), look=(0, -4), turn=-130)
    a.k(0.420, "lin", pel=(0.0, -0.40, 0.06), r=(-54, 0.73, -0.36), aim=(-68, 6), l=(96, 0.58, -0.10), gun=(92, 0), che=(-12, 24, -8), hip=(-8, 10, -3), look=(0, -4), turn=-318)
    a.k(0.525, "out", pel=(-0.01, -0.20, 0.08), r=(-78, 0.73, 0.02), aim=(-102, -22), l=(90, 0.54, -0.20), gun=(82, 16), che=(-26, 8, -8), hip=(-10, 4, -3), look=(0, -4), turn=-360)
    a.k(0.670, "out", pel=(-0.01, -0.10, 0.07), r=(-62, 0.36, 0.30), aim=(-128, -58), l=(84, 0.46, -0.30), gun=(56, 30), che=(-30, -5, -6), hip=(-10, -2, -2), look=(0, -3), turn=-360)
    a.k(1.00, pel=(-0.01, -0.12, 0.04), r=(-58, 0.33, 0.20), aim=(-122, -58), l=(86, 0.42, -0.36), gun=(56, 40), che=(-24, -2, -5), hip=(-4, -1, -1), look=(0, -1), turn=-360)
    a.k(1.44, pose=S)
    a.front = [(0.0, "="), (0.42, "R")]
    a.stand = [(0.0, 0.54, 0.26), (0.40, 0.84, 0.30), (1.06, 0.54, 0.22)]
    a.hit(0.42)
    A.append(a)

    # C4  Sabre Whirl: three times round with the blade level, then up, and the last cut splits the ground
    a = Gun("charge4", 1.50, IVO, tail=0.46)
    a.k(0.095, "out", pel=(-0.02, -0.18, -0.04), r=(-72, 0.46, -0.12), aim=(-130, 2), l=(86, 0.38, -0.40), gun=(40, 36), che=(-46, 6, -6), hip=(-22, 3, -2), turn=0)
    a.k(0.200, "in", pel=(0.0, -0.14, 0.02), r=(-22, 0.66, -0.16), aim=(-40, 4), l=(98, 0.52, -0.18), gun=(94, 12), che=(-8, 5, 6), hip=(0, 3, 3), turn=95)
    a.k(0.500, "lin", pel=(0.0, -0.10, 0.03), r=(-26, 0.69, -0.04), aim=(-42, -2), l=(104, 0.58, -0.06), gun=(104, 4), che=(-6, 1, 7), hip=(2, 1, 3), turn=560)
    a.k(0.800, "lin", pel=(0.0, -0.15, 0.03), r=(-26, 0.69, -0.14), aim=(-40, 3), l=(104, 0.57, -0.12), gun=(104, 8), che=(-4, 5, 6), hip=(4, 3, 3), turn=1010)
    a.k(0.865, "out", pel=(0.0, -0.38, 0.02), r=(-46, 0.44, -0.28), aim=(-60, -20), l=(110, 0.46, -0.30), gun=(110, 24), che=(-10, 30, 0), hip=(4, 14, 0), look=(0, -4), turn=1080)
    a.k(0.955, "out", pel=(0.0, 0.52, 0.10), r=(-20, 0.18, 0.50), aim=(-12, -152), l=(132, 0.56, -0.10), gun=(134, 8), che=(0, -22, 0), hip=(12, -10, 0), look=(0, 14), turn=1080, legs=TUCK)
    a.k(1.040, "in", pel=(0.0, -0.40, 0.34), r=(-2, 0.64, -0.24), aim=(0, 19), l=(158, 0.58, -0.10), gun=(164, 16), che=(34, 38, 2), hip=(30, 17, 0), look=(0, 4), turn=1080, legs=LAND)
    a.k(1.100, "out", pel=(0.0, -0.46, 0.36), r=(2, 0.58, -0.46), aim=(4, 27), l=(160, 0.58, -0.08), gun=(166, 14), che=(38, 42, 3), hip=(32, 18, 1), look=(0, 4), turn=1080)
    a.k(1.50, pel=(0.0, -0.37, 0.28), r=(0, 0.56, -0.45), aim=(4, 32), l=(156, 0.54, -0.16), gun=(160, 24), che=(34, 33, 2), hip=(31, 14, 0), look=(0, 2), turn=1080)
    a.k(1.96, pose=S)
    a.front = [(0.0, "="), (0.86, "R")]
    a.stand = [(0.0, 0.54, 0.30), (0.88, 1.00, 0.26), (1.56, 0.54, 0.22)]
    a.hit(0.24, 0.38, 0.52, 0.66, 0.8, 1.04)
    A.append(a)

    # C5  Lancer's Charge: through them behind the levelled sabre in two strides, then he reins himself in and cuts across
    a = Gun("charge5", 0.90, IVO, tail=0.46)
    a.k(0.085, "out", pel=(0.0, -0.30, -0.12), r=(-74, 0.34, -0.10), aim=(-4, 0), l=(118, 0.40, -0.38), gun=(100, 34), che=(-12, 24, -2), hip=(8, 12, 0), look=(0, -6))
    a.k(0.160, "in", pel=(0.0, -0.26, 0.12), r=(-4, 0.72, 0.0), aim=(0, 1), l=(162, 0.58, -0.06), gun=(168, 10), che=(52, 36, 0), hip=(38, 24, 0), look=(0, -8), legs=STRIDE)
    a.k(0.330, "lin", pel=(0.0, -0.28, 0.16), r=(-3, 0.74, -0.01), aim=(0, 1), l=(164, 0.59, -0.05), gun=(170, 8), che=(56, 34, 0), hip=(40, 22, 0), look=(0, -8), legs=REACH)
    a.k(0.400, "out", pel=(0.0, -0.36, 0.04), r=(-14, 0.64, -0.06), aim=(-6, -6), l=(140, 0.50, -0.26), gun=(140, 28), che=(34, 8, 0), hip=(30, 4, 0), look=(0, 0))
    a.k(0.520, "out", pel=(-0.02, -0.24, -0.08), r=(-82, 0.44, 0.14), aim=(-148, -36), l=(98, 0.38, -0.40), gun=(50, 42), che=(-36, -3, -6), hip=(-8, 0, -2), look=(0, 0))
    a.k(0.615, "in", pel=(0.0, -0.24, 0.16), r=(-4, 0.66, -0.10), aim=(-6, 6), l=(142, 0.48, -0.34), gun=(150, 44), che=(30, 18, 3), hip=(28, 8, 1), look=(0, 0))
    a.k(0.665, "lin", pel=(0.02, -0.26, 0.21), r=(46, 0.61, -0.18), aim=(76, 7), l=(152, 0.52, -0.28), gun=(160, 38), che=(54, 17, 6), hip=(40, 8, 2), look=(0, 0))
    a.k(0.760, "out", pel=(0.02, -0.24, 0.19), r=(74, 0.50, -0.20), aim=(122, 4), l=(154, 0.52, -0.28), gun=(162, 38), che=(66, 13, 7), hip=(45, 7, 2), look=(0, 0))
    a.k(0.90, pel=(0.02, -0.22, 0.16), r=(74, 0.49, -0.21), aim=(122, 6), l=(150, 0.49, -0.32), gun=(156, 44), che=(64, 12, 6), hip=(44, 6, 2), look=(0, 0))
    a.k(1.36, pose=S)
    a.front = [(0.0, "R")]
    a.stand = [(0.0, 0.56, 0.22), (0.12, 1.06, 0.20), (0.44, 0.74, 0.24), (0.54, 0.94, 0.24), (0.98, 0.54, 0.22)]
    a.free = [(0.10, 0.345)]
    a.hit(0.62)
    A.append(a)

    # C6  Execution: the thrust pins him, he pulls himself up to him by the blade, and the muzzle is on his chest
    a = Gun("charge6", 1.20, IVO, tail=0.46)
    a.k(0.125, "out", pel=(-0.01, -0.13, -0.18), r=(-68, 0.34, -0.10), aim=(-4, -4), l=(112, 0.38, -0.38), gun=(80, 42), che=(-16, 0, -2), hip=(6, 1, 0))
    a.k(0.265, "in", pel=(0.0, -0.36, 0.36), r=(-3, 0.74, -0.06), aim=(0, 0), l=(164, 0.58, -0.12), gun=(170, 20), che=(62, 14, 0), hip=(50, 7, 0))
    a.k(0.340, "out", pel=(0.0, -0.37, 0.41), r=(-2, 0.75, -0.07), aim=(0, 1), l=(164, 0.58, -0.12), gun=(170, 20), che=(65, 15, 0), hip=(52, 7, 0))
    a.k(0.500, pel=(0.0, -0.24, 0.52), r=(-22, 0.42, -0.16), aim=(-2, 2), l=(66, 0.36, -0.20), gun=(14, 6), che=(16, 16, 0), hip=(18, 8, 0), look=(0, 2))
    a.k(0.585, "out", pel=(0.0, -0.22, 0.56), r=(-40, 0.38, -0.20), aim=(-4, 2), gun=(0, 5), arm=(1, 0.44, 1), che=(-14, 16, 0), hip=(-4, 8, 0), look=(0, 5))
    a.k(0.625, "lin", pel=(0.0, -0.22, 0.57), r=(-40, 0.38, -0.20), aim=(-4, 2), gun=(0, 5), arm=(1, 0.45, 1), che=(-15, 16, 0), hip=(-5, 8, 0), look=(0, 5))
    a.k(0.780, "out", pel=(-0.01, -0.12, 0.30), r=(-72, 0.52, -0.18), aim=(-52, -10), gun=(2, -22), arm=(1, 0.47, 1), che=(-14, -6, 0), hip=(-6, -3, 0), look=(0, -1))
    a.k(1.20, pel=(-0.01, -0.12, 0.10), r=(-74, 0.52, -0.26), aim=(-62, -22), l=(48, 0.38, -0.20), gun=(6, -30), arm=(0, 0.47, 0), che=(-14, -2, 0), hip=(-2, -1, 0), look=(0, 0))
    a.k(1.66, pose=S)
    a.kick(0.62, 1.7)
    a.steps = [("L", 0.0, 0.11, 0.09, -0.20, 60), ("R", 0.11, 0.265, -0.07, 0.62, 2), ("L", 0.24, 0.36, 0.10, -0.74, 62), ("L", 0.40, 0.555, 0.16, 0.26, 8), ("R", 0.68, 0.80, -0.14, -0.34, -42),
               ("L", 1.28, 1.42, 0.11, -0.26, 58), ("R", 1.42, 1.56, -0.08, 0.28, 3)]
    a.hit(0.27)
    a.hits.sort()
    A.append(a)

    # C7  Iron Rain: up over their heads, round and round, all six chambers down into them, and the sabre when he comes down
    a = Gun("charge7", 1.70, IVO, tail=0.48)
    a.k(0.160, "out", pel=(0.0, -0.42, -0.02), r=(-96, 0.50, -0.44), aim=(-140, 28), l=(92, 0.40, -0.40), gun=(50, 40), che=(-30, 38, -4), hip=(-12, 18, 0), look=(0, -8), turn=0)
    a.k(0.300, "out", pel=(0.0, 0.88, 0.06), r=(-66, 0.52, 0.34), aim=(-76, -56), l=(70, 0.50, -0.06), gun=(60, 34), arm=(0.6, 0.52, 0.6), che=(-12, -8, 0), hip=(0, -4, 0), look=(10, 6), turn=40, legs=KNEE)
    hits = [round(0.42 + 0.1 * i, 3) for i in range(6)]
    for i, h in enumerate(hits):
        y = 1.18 + 0.20 * math.sin(math.pi * (i + 0.6) / 6.2)
        a.k(h, "lin", pel=(0.0, y, 0.08), r=(-82, 0.62, 0.30), aim=(-96, -30), gun=(52, 54), arm=(1, 0.56, 1), che=(6, 14, -8), hip=(4, 2, -4), look=(48, 26), turn=100 + 62 * i, legs=KNEE if i < 2 else TUCK if i < 4 else OTHER)
        a.kick(h, 0.45)
    a.k(1.020, "out", pel=(0.0, 1.00, 0.10), r=(-24, 0.18, 0.50), aim=(-14, -152), l=(118, 0.50, -0.10), gun=(120, 10), arm=(0, 0.5, 0), che=(0, -20, 0), hip=(10, -10, 0), look=(0, 20), turn=360, legs=TUCK)
    a.k(1.155, "in", pel=(0.0, -0.40, 0.32), r=(-2, 0.64, -0.24), aim=(0, 19), l=(158, 0.58, -0.10), gun=(164, 16), che=(34, 38, 2), hip=(30, 17, 0), look=(0, 4), turn=360, legs=LAND)
    a.k(1.220, "out", pel=(0.0, -0.47, 0.34), r=(2, 0.58, -0.47), aim=(4, 26), l=(160, 0.58, -0.08), gun=(166, 14), che=(38, 43, 3), hip=(32, 18, 1), look=(0, 4), turn=360)
    a.k(1.70, pel=(0.0, -0.36, 0.26), r=(0, 0.56, -0.45), aim=(4, 32), l=(156, 0.52, -0.18), gun=(158, 28), che=(34, 32, 2), hip=(31, 14, 0), look=(0, 2), turn=360)
    a.k(2.18, pose=S)
    a.front = [(0.0, "R")]
    a.stand = [(0.0, 0.54, 0.28), (0.9, 1.00, 0.28), (1.76, 0.54, 0.22)]
    a.free = [(0.185, 1.125)]
    a.hit(1.16)
    a.hits.sort()
    A.append(a)
    return A


def fury():
    """Deserter's Fury: cut and shot, cut and shot, always a step further in, and at the end the great cut all the way round."""
    a = Gun("musou", 2.40, IVO, tail=0.55)
    R0 = dict(r=(-82, 0.44, 0.14), aim=(-146, -36), che=(-40, 0, -6), hip=(-10, 1, -2), l=(96, 0.38, -0.40), gun=(46, 40), arm=(0, 0.5, 0))
    L0 = dict(r=(76, 0.42, -0.10), aim=(142, -10), che=(66, 8, 7), hip=(48, 4, 2), l=(130, 0.42, -0.40), gun=(130, 50), arm=(0, 0.5, 0))
    a.k(0.150, "out", pel=(0.0, -0.32, -0.04), r=(-104, 0.48, -0.40), aim=(-150, 24), l=(98, 0.40, -0.40), gun=(50, 40), che=(-38, 32, -5), hip=(-12, 15, -1), look=(0, -6))
    seq = [("cut", 0.32), ("shot", 0.48), ("back", 0.62), ("cut", 0.78), ("shot", 0.94), ("back", 1.10), ("duel", 1.26), ("cut", 1.42), ("shot", 1.58)]
    for kind, h in seq:
        if kind == "cut":
            a.k(h - 0.075, "out", pel=(-0.02, -0.14, -0.06), **R0)
            a.k(h, "in", pel=(0.0, -0.22, 0.14), r=(-4, 0.66, -0.10), aim=(-6, 6), l=(136, 0.46, -0.38), gun=(146, 50), che=(28, 16, 3), hip=(28, 7, 1))
            a.k(h + 0.045, "lin", pel=(0.02, -0.23, 0.17), r=(46, 0.60, -0.18), aim=(76, 7), l=(138, 0.44, -0.36), gun=(140, 46), che=(54, 14, 6), hip=(40, 6, 2))
        elif kind == "back":
            a.k(h - 0.070, "out", pel=(0.03, -0.18, -0.02), **L0)
            a.k(h, "in", pel=(0.0, -0.20, 0.14), r=(6, 0.66, -0.06), aim=(6, 0), l=(98, 0.38, -0.38), gun=(70, 40), che=(10, 12, -1), hip=(16, 5, 0))
            a.k(h + 0.045, "lin", pel=(-0.02, -0.19, 0.17), r=(-54, 0.68, 0.0), aim=(-86, -6), l=(80, 0.40, -0.36), gun=(40, 30), che=(-28, 8, -5), hip=(-10, 4, -2))
        elif kind == "shot":                    # past the arm that is still wound up at his left
            q = dict(pel=(0.02, -0.20, 0.12), r=(64, 0.44, -0.34), aim=(118, 22), gun=(0, 0), arm=(1, 0.52, 1), che=(16, 12, 3), hip=(18, 6, 1), look=(0, 2))
            a.k(h - 0.045, "out", **q)
            a.k(h + 0.005, "lin", **q)
            a.k(h + 0.035, "in", arm=(0.62, 0.48, 0.6), gun=(24, 8))       # (he does not snatch it back)
        else:                                   # side-on behind it
            q = dict(pel=(0.0, -0.18, 0.12), r=(-122, 0.62, -0.18), aim=(-156, 12), gun=(0, 0), arm=(1, 0.565, 1), che=(-60, 3, -3), hip=(-42, 2, -1), look=(0, 2))
            a.k(h - 0.045, "out", **q)
            a.k(h + 0.010, "lin", **q)
        if kind in ("shot", "duel"):
            a.kick(h, 1.1)
        else:
            a.hits.append(h)
    a.k(1.750, "out", pel=(0.02, -0.44, 0.02), r=(66, 0.42, -0.30), aim=(134, 10), l=(124, 0.42, -0.38), gun=(124, 40), arm=(0, 0.5, 0), che=(64, 32, 7), hip=(48, 15, 3), look=(0, -4), turn=0)
    a.k(1.860, "in", pel=(0.0, -0.36, 0.05), r=(-8, 0.66, -0.36), aim=(-6, 8), l=(110, 0.54, -0.18), gun=(102, 10), che=(10, 26, -4), hip=(10, 12, -2), look=(0, -4), turn=-130)
    a.k(1.960, "lin", pel=(0.0, -0.24, 0.07), r=(-56, 0.73, -0.14), aim=(-70, -2), l=(98, 0.58, -0.10), gun=(92, 2), che=(-12, 13, -8), hip=(-8, 6, -3), look=(0, -4), turn=-315)
    a.k(2.055, "out", pel=(-0.01, -0.15, 0.08), r=(-88, 0.70, 0.02), aim=(-118, -10), l=(90, 0.52, -0.22), gun=(78, 18), che=(-32, 5, -8), hip=(-14, 2, -3), look=(0, -4), turn=-360)
    a.k(2.200, "smooth", pel=(-0.01, -0.06, 0.06), r=(-92, 0.60, -0.34), aim=(-116, 34), l=(88, 0.44, -0.40), gun=(66, 46), che=(-30, -2, -4), hip=(-14, -1, -2), look=(0, -5), turn=-360)
    a.k(2.40, pel=(-0.01, -0.05, 0.05), r=(-92, 0.58, -0.38), aim=(-114, 38), l=(90, 0.40, -0.46), gun=(60, 56), che=(-28, -3, -3), hip=(-12, -1, -1), look=(0, -5), turn=-360)
    a.k(2.95, pose=S)
    a.steps = [("R", 0.185, 0.315, -0.10, 0.42, 6), ("L", 0.325, 0.470, 0.12, 0.38, -4), ("R", 0.475, 0.615, -0.10, 0.40, 6), ("L", 0.620, 0.775, 0.13, 0.38, -6),
               ("R", 0.780, 0.930, -0.10, 0.36, 6), ("L", 0.935, 1.090, 0.13, 0.36, -6), ("R", 1.085, 1.180, -0.13, -0.26, -44), ("L", 1.165, 1.255, 0.10, 0.40, -2),
               ("R", 1.260, 1.415, -0.10, 0.40, 6), ("L", 1.420, 1.570, 0.12, 0.34, -4), ("R", 1.580, 1.720, -0.16, 0.20, 12),
               ("L", 1.790, 1.900, -0.26, -0.10, 180), ("L", 1.915, 2.040, 0.11, -0.28, 58), ("R", 2.080, 2.200, -0.08, 0.28, 3)]
    a.hit(1.95)
    return [a]


GUARD = {**S, "root": (0, -0.13, -0.05), "hips": (3, 24, 0), "spine": (2, -4, 0), "chest": (3, -4, 0), "neck": (-3, -6, 1), "head": (-4, -10, 1),      # the blade level before his eyes
         "upperarm_R": (-19, 14, -66), "forearm_R": (-123, -46, 30), "weapon@aim": (59, -16, -3), "upperarm_L": (25, 10, 36), "forearm_L": (-60, 30, -53),
         "thigh_L": (-7, 30, 19), "shin_L": (47, 0, 0), "foot_L": (-33, -3, -18), "thigh_R": (-44, -24, 1), "shin_R": (60, 0, 0), "foot_R": (-19, 0, 1)}


def others():
    a = basics.idle(IVO, 6.0, sway=0.9, grip=1.4)
    a.base = {**IVO_STANCE, "root": tuple(x * IS for x in IVO_STANCE["root"])}          # (what the finisher films begin with, tools/gen_finishers.py)
    A = [a]
    # the sabre on his shoulder, the revolver swings along
    a = Gait("walk", IVO, (0, 1.8), T=0.94, duty=0.60, stand=(0.0, 0.16), lift=0.080, bob=0.020, sway=0.022, twist=5.0, carry=0.5)
    a.k(0.0, pel=(0, -0.035, 0), r=(-40, 0.29, -0.18), aim=(12, -141), l=(84, 0.28, -0.60), hip=(0, 1, 0), che=(0, 1, 0), look=(0, -1))
    w = 2 * math.pi / a.length
    a.extra.append(("l", lambda t: (-30.0 * math.sin(w * (t - 0.30)), 0.03 * abs(math.sin(w * (t - 0.30))), 0.02 * math.cos(2 * w * (t - 0.30)))))
    A.append(a)
    steps = basics.guarded(IVO, GUARD, 2.4)
    for a in steps:
        if isinstance(a, Gait):
            a.stand = (-0.44, 0.30)                                                     # (he has the right foot ahead)
    A += steps
    A.append(basics.brake(IVO, v=6.8))

    # a slide under it on one thigh, the coat flying, the sabre along the ground behind him, and up again
    a = basics.dodge(IVO, 0.50, kind=Slide)
    a.k(0.09, "out", pel=(0.02, -0.65, -0.02), r=(-104, 0.60, -0.36), aim=(-150, 12), l=(48, 0.44, -0.20), che=(-26, -16, -8), hip=(-20, -22, -6), look=(0, 6), legs=SLIDE)
    a.k(0.25, pel=(0.02, -0.72, -0.02), r=(-108, 0.62, -0.32), aim=(-156, 4), l=(52, 0.46, -0.14), che=(-30, -20, -10), hip=(-24, -26, -8), look=(0, 8), legs=SLIDE)
    a.k(0.40, "out", pel=(0.0, -0.34, 0.02), r=(-84, 0.52, -0.30), aim=(-90, -6), l=(84, 0.40, -0.40), che=(-2, 16, -2), hip=(4, 8, -1), look=(0, 0))
    a.k(0.72, pose=S)
    a.front = [(0.0, "R")]
    a.stand = [(0.0, 0.54, 0.24), (0.36, 0.66, 0.26), (0.50, 0.54, 0.22)]
    a.free = [(0.03, 0.33)]
    A.append(a)
    # a fencer's leap back, the point stays on them
    a = basics.dodge(IVO, 0.50, back=True)
    a.k(0.07, "out", pel=(0.0, -0.24, 0.04), r=(-14, 0.52, -0.22), aim=(2, -14), l=(116, 0.38, -0.48), che=(36, 14, 0), hip=(36, 6, 0), look=(0, 0))
    a.k(0.18, "out", pel=(0.0, 0.10, -0.06), r=(-8, 0.62, -0.10), aim=(0, -4), l=(130, 0.46, -0.36), che=(46, 10, 0), hip=(42, 4, 0), look=(0, 0), legs=BACK)
    a.k(0.34, "in", pel=(0.0, -0.28, -0.03), r=(-8, 0.62, -0.12), aim=(2, -8), l=(124, 0.42, -0.42), che=(44, 14, 0), hip=(40, 6, 0), look=(0, 0), legs=LAND)
    a.k(0.72, pose=S)
    a.front = [(0.0, "R")]
    a.stand = [(0.0, 0.54, 0.22), (0.1, 0.62, 0.24), (0.50, 0.54, 0.22)]
    a.free = [(0.095, 0.30)]
    A.append(a)
    for n, yaw in (("hit", 0.0), ("hit_b", 180.0), ("hit_l", 90.0), ("hit_r", -90.0)):
        A.append(basics.flinch(IVO, n, 0.45, yaw, 1.0, travel=(2.4, 14.0)))
    for a in A:                                                                         # (they are no Gun: the revolver lies along the forearm)
        for _, _, ch in a.rows:
            ch.setdefault("elL", ELBOW)
    A += [waiting(), victory(), throw()]
    return A


class Slide(Move):
    """The leg he slides on lies folded on the ground, its foot under the other knee."""

    def solve(self, sk, times):
        k, out = float(sk.gpos["head"][1]) / 1.57, []
        for (L, off), t in zip(super().solve(sk, times), times):
            w = smooth(float(t), 0.03, 0.10) * (1.0 - smooth(float(t), 0.24, 0.36))
            if w > 0.0:
                L = dict(L)
                G, P = footwork.legs_only(sk, L, off)
                H, low = P["thigh_L"], 0.075 * k
                T = v3(P["thigh_R"][0] + 0.03 * k, low, H[2] + 0.18 * k)
                l1, l2, d = float(np.linalg.norm(sk.local("shin_L"))), float(np.linalg.norm(sk.local("foot_L"))), float(np.linalg.norm(T - H))
                n = (T - H) / d
                x = (l1 * l1 - l2 * l2 + d * d) / (2.0 * d)
                h = math.sqrt(max(l1 * l1 - x * x, 1e-6))
                up = normalize(v3(0, 1, 0) - n * n[1])
                side = normalize(np.cross(up, v3(0, 0, 1)))                                 # to his left
                side = normalize(side - n * float(side @ n) - up * float(side @ up))
                s = max(-1.0, min(1.0, (low - H[1] - n[1] * x) / (h * up[1])))               # the knee is on the ground as well
                footwork.bend(sk, L, G, P, "L", T, G["foot_L"], side * math.sqrt(1.0 - s * s) + up * s, w)
                L["foot_L"] = quat_to_mat(slerp(mat_to_quat(L["foot_L"]), mat_to_quat(euler_deg(48, 0, 0)), w))
            out.append((L, off))
        return out


SLIDE = {"thigh_R": (-59, 0, -6), "shin_R": (9, 0, 0), "foot_R": (-12, 0, 0), "thigh_L": (-52, 34, 34), "shin_L": (128, 0, 0), "foot_L": (24, 0, 0)}
BACK = {"thigh_R": (-46, 0, -6), "shin_R": (40, 0, 0), "foot_R": (24, 0, 0), "thigh_L": (-10, 16, 10), "shin_L": (62, 0, 0), "foot_L": (34, 0, 0)}


def waiting():
    """Nobody comes: he lets the point sink, turns the cylinder under his thumb, chamber by chamber, sights along the barrel, and is on guard again."""
    a = Gun("idle_b", 4.5, IVO)
    a.soft = False
    ease = dict(pel=(0.03, -0.055, -0.03), hip=(30, -1, 2), r=(-62, 0.46, -0.46), aim=(-26, 46))
    look_at = dict(l=(56, 0.42, -0.07), gun=(-22, -30, 16), arm=(0, 0.5, 0.8), elL=(0.6, -1.0, -0.3))          # (out at his left: one sees it from behind)
    a.k(0.0, pose=S)
    a.k(0.62, **ease, che=(24, 0, 1), look=(0, 0), l=(70, 0.34, -0.40), gun=(20, 40), arm=(0, 0.5, 0.3))
    a.k(1.05, **ease, **look_at, che=(36, 3, 1), look=(48, 20, 1))
    for i in range(6):                                           # click, click
        a.extra.append(("gun", basics.jolt((3.0, -5.0, 11.0), 1.18 + 0.16 * i, 1.215 + 0.16 * i, 1.31 + 0.16 * i)))
        a.extra.append(("l", basics.jolt((0.0, 0.0, 0.010), 1.18 + 0.16 * i, 1.215 + 0.16 * i, 1.31 + 0.16 * i)))
    a.k(2.15, **ease, **look_at, che=(38, 4, 1), look=(46, 21, 1))
    a.k(2.55, pel=(0.02, -0.05, 0.0), hip=(6, -1, 0), che=(-20, 0, 0), look=(3, 1, 1), l=(12, 0.46, 0.03), gun=(4, -1, 0), arm=(0, 0.5, 1), elL=(0.5, -1.0, -0.2), r=(-74, 0.46, -0.46), aim=(-44, 46))
    a.k(3.20, pel=(0.02, -0.05, 0.0), hip=(6, -1, 0), che=(-21, 0, 0), look=(5, 1, 1), l=(12, 0.46, 0.03), gun=(9, 0, 0), arm=(0, 0.5, 1), elL=(0.5, -1.0, -0.2), r=(-74, 0.46, -0.46), aim=(-44, 45))
    a.k(3.62, pel=(0.01, -0.06, 0.0), hip=(20, 0, 0), che=(8, 0, 0), look=(0, -1, 1), l=(60, 0.36, -0.32), gun=(12, 8), arm=(0, 0.5, 0.6), elL=ELBOW, r=(-66, 0.48, -0.40), aim=(-60, 24))
    a.k(3.98, pel=(0.0, -0.08, 0.0), hip=(32, 0, 0), che=(26, 1, 0), look=(0, -1, 1), l=(98, 0.35, -0.50), gun=(40, 60), arm=(0, 0.5, 0), r=(-34, 0.46, -0.20), aim=(-30, -74))
    a.k(4.50, pose=S)
    a.twirl = [(3.34, 3.86, 2)]
    w = 2 * math.pi / 2.3                                        # he breathes meanwhile
    a.extra += [("che", lambda t: (0.0, -1.3 * math.sin(w * t), 0.0)), ("r", lambda t: (0.0, 0.0, 0.006 * math.sin(w * t)))]
    return a


def victory():
    """The fencer's greeting: the hilt to the chin, the blade upright, then swept down and out; the revolver goes round his finger, and the sabre is back on his shoulder."""
    a = Gun("victory", 6.0, IVO, loop=True)
    a.soft = False
    rest = dict(pel=(-0.02, -0.02, 0.0), hip=(14, -1, -2), che=(8, -4, 1), look=(0, -5), r=(-42, 0.29, -0.17), aim=(12, -141), l=(78, 0.30, -0.56), gun=(24, 66))
    chin = dict(pel=(0.0, -0.005, 0.0), hip=(8, -1, 0), che=(4, -6, 0), look=(0, -6), r=(-10, 0.25, 0.02), aim=(0, -88), l=(80, 0.28, -0.58), gun=(20, 72))
    down = dict(pel=(0.0, -0.02, 0.0), hip=(4, 0, 0), che=(-6, -4, -2), look=(0, -6), r=(-74, 0.52, -0.46), aim=(-58, 38), l=(80, 0.28, -0.58), gun=(20, 72))
    a.k(0.0, **rest).k(1.5, **rest)
    a.k(2.0, **chin).k(2.7, **chin)
    a.k(2.98, "out", **down)
    a.k(3.4, **{**down, "l": (52, 0.34, -0.34), "gun": (8, 4)})
    a.k(4.1, **{**down, "l": (52, 0.34, -0.33), "gun": (8, 2)})
    a.k(4.7, **{**down, "r": (-70, 0.46, -0.34), "aim": (-50, 0)})
    a.k(5.3, **rest).k(6.0, **rest)
    a.twirl = [(3.42, 4.02, 3)]
    basics.live(a, 6.0, breath=1.4, look=0.8, sway=0.6, grip=0.2)
    a.stand = [(0.0, 0.14, 0.30)]
    return a


def throw():
    """The revolver goes into the holster, the hand comes up with what he throws, and fetches it again."""
    a = Gun("throw", 0.90, IVO, tail=0.36)
    a.k(0.115, "out", pel=(0.02, -0.12, 0.0), r=(-30, 0.48, -0.18), aim=(-4, -34), l=(74, 0.25, -0.50), gun=(10, 78), che=(22, 4, 4), hip=(26, 2, 1), look=(0, 0))
    a.k(0.300, "out", pel=(-0.02, -0.13, -0.12), r=(-10, 0.58, -0.08), aim=(0, -12), l=(130, 0.44, 0.30), gun=(170, -60), elL=(1.0, 0.1, 0.0), che=(56, -8, 7), hip=(44, -2, 2), look=(0, -4))
    a.k(0.435, "in", pel=(0.0, -0.18, 0.16), r=(-74, 0.50, -0.22), aim=(-74, -4), l=(8, 0.62, 0.30), gun=(0, -14), elL=(1.0, 0.1, 0.2), che=(-16, 18, -4), hip=(-6, 8, 0), look=(0, -2))
    a.k(0.520, "out", pel=(0.0, -0.20, 0.19), r=(-100, 0.56, -0.20), aim=(-118, 0), l=(-24, 0.54, -0.18), gun=(-20, 34), che=(-38, 24, -6), hip=(-18, 10, -1), look=(0, 0))
    a.k(0.715, pel=(0.02, -0.14, 0.06), r=(-84, 0.52, -0.26), aim=(-84, -8), l=(74, 0.25, -0.50), gun=(10, 78), che=(-6, 6, 2), hip=(6, 3, 1), look=(0, 0))
    a.k(0.90, pel=(0.01, -0.11, 0.02), r=(-54, 0.51, -0.28), aim=(-40, -22), l=(94, 0.32, -0.50), gun=(40, 60), che=(10, 4, 1), hip=(20, 2, 0), look=(0, 0))
    a.k(1.26, pose=S)
    a.show("weapon_L", (0.0, True), (0.13, False), (0.73, True))
    a.front = [(0.0, "R"), (0.24, "L"), (0.80, "R")]
    a.stand = [(0.0, 0.54, 0.22), (0.25, 0.80, 0.24), (0.82, 0.54, 0.22)]
    a.hit(0.44)
    return a


def moves():
    A = attacks() + charges() + fury() + others()
    base = merge(S, LEGS_NEUTRAL, {"root": (0, -0.04, 0), "hips": (5, 0, 0), "spine": (13, 0, 0), "chest": (3, 0, 0), "neck": (0, 0, 0), "head": (-16, 0, 0),
                                   "upperarm_R": (-8, 2, -26), "forearm_R": (-116, 45, -26), "weapon@aim": (26, -143, 1),
                                   "upperarm_L": (4, 0, 12), "forearm_L": (-44, 0, 0), "hand_L": (0, 0, 0)})
    A += basics.runs(base, 0.54, 7.4, amp=62, knee=112, arm=42, sway=("weapon@aim", 3.0))
    A += [lay(a, ("weapon",), 1.0) for a in basics.falls(S, rise=0.9)]
    for a in A:
        if a.name == "knockdown" or a.name == "knockdown_f":
            a.length, a.tail = 0.7, a.length + a.tail - 0.7                     # (the game counts from 0.7 s on until he gets up)
        if a.name in ("atk3", "atk7", "charge1", "charge3", "charge4", "charge5", "charge7", "dodge", "dodge_back"):
            a.fps = 60                                                                  # (legs too quick for 30)
    return A
