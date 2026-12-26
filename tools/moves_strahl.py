"""Chief Engineer Strahl and his lance (keyed as described in moves.py and haft.py). He is no brawler: he stands upright, measures the
distance, and lets the length of the lance, the weight of its copper and the current do the work.

All clips are played where he stands (an.travel is only what the game does to somebody who is struck). Where the lance stands by itself -
rammed into the ground, or upright on its foot - it stands still to the millimetre, and his hands go with it: Lance.pin."""
import math

import numpy as np

import basics
import footwork
import haft
import moves
from anchor_anim import Steps
from basics import jolt
from gen_characters import LEGS_NEUTRAL, merge
from glb import Anim, Track, mat_to_quat, normalize, quat_to_mat, rot_y, rot_z, slerp, v3
from haft import Haft, HaftFall, HaftGait, HaftRise, Tool
from moves import Style, smooth

TAU = 2 * math.pi
FORK, SPIKE, TIP = 1.290, -0.930, 1.450      # along the shaft from his right hand's usual place (see gen_strahl.py)
K = 1.17                                     # his size (gen_strahl.S)

# how he stands ready: as channels (moves.py), and the same worked out as joint angles
READY = dict(pel=(0.0, -0.045, -0.02), hip=(-30, 1, 0), che=(-42, 3, 0), look=(0, 0), r=(-52, 0.37, -0.41), aim=(20, -24, 0), on=(1, 0.40))
STANCE = {
    "root": (0.000, -0.053, -0.023), "hips": (1.0, -30.0, 0.0), "spine": (0.9, -5.4, 0.1), "chest": (1.1, -6.6, 0.2), "neck": (-0.8, 14.5, -1.4), "head": (-1.4, 23.6, -2.4),
    "upperarm_L": (-60.6, -19.1, 24.1), "forearm_L": (-9.6, 33.9, -9.0), "hand_L": (19.0, 34.1, 1.6),
    "upperarm_R": (-25.0, 48.4, -12.3), "forearm_R": (-36.2, 15.2, -12.5), "hand_R": (32.0, 5.1, -15.6),
    "thigh_L": (-21.2, 21.2, 7.8), "shin_L": (33.3, 0.0, 0.0), "foot_L": (-13.1, -1.4, -7.4), "thigh_R": (4.1, -25.2, -13.5), "shin_R": (17.0, 0.0, 0.0), "foot_R": (-18.9, 3.6, 12.5),
    "weapon@aim": (50.3, -24.6, -0.8), "ikL": (1, 0.400, 0)}
FL, FR = (0.171, 0.240, -7.5), (-0.149, -0.260, -51.5)              # the balls of his feet then: x, z, heading
READY_STAND = [(0.0, 0.50, 0.32)]
ST = Style(STANCE, hold=0.40, follow=(0.62, 0.42), weight=1.05, tip=1.40, lead=(0.045, 0.022))
ST.tool = Tool(FORK, (0.145, 0.022, 0.160), SPIKE, 0.028, bite=0.20)


# ---------------------------------------------------------------------------
# A lance that stands by itself, feet that are put down by hand
# ---------------------------------------------------------------------------

def track(rows, length, loop=False):
    """[(t, value ..[, ease])] -> fn(t)."""
    tr = Track([(float(r[0]), tuple(float(x) for x in r[1:] if not isinstance(x, str)), r[-1] if isinstance(r[-1], str) else "smooth") for r in rows])
    tr.loop = loop
    if len(tr) < 2 or tr[-1][0] < length:
        tr.append((length, tr[0][1] if loop else tr[-1][1], "smooth"))
    return lambda t: Anim.sample(tr, t)


def upright(x, z, lean=(0.0, 0.0), prongs=0.0, down=False, y=0.0, at=None):
    """The lance on its foot (or, down, on its fork): where it touches the ground (y: how deep it is in it), how far it leans over (metres a
    metre of height, x and z), which way the prongs stand apart (heading). Returns (axes, the place of his hand's usual hold), figure of 1.85 m."""
    d = normalize(v3(lean[0], 1.0, lean[1]))
    if down:
        d = -d
    h = v3(math.cos(math.radians(prongs)), 0, -math.sin(math.radians(prongs)))
    h = normalize(h - d * float(h @ d))
    G = np.column_stack([h, np.cross(d, h), d])
    return G, v3(x, y, z) - d * ((TIP if down else SPIKE) if at is None else at)


def stand(skel, frames, an):
    """The feet where an.feet puts them: {"L": [(x, z, heading), (t0, t1, x, z, heading[, lift]), ...] or fn(t) -> ((x, z, heading), height, pitch)},
    the balls of them, for a figure of 1.85 m. an.heel = {"R": [(t, degrees)]}: the heel off the ground. an.knees = [(t, up)]."""
    if not an.feet:
        return frames
    F, k = len(frames), float(skel.gpos["head"][1]) / 1.57
    dt = an.length / (F - 1)
    way = {s: r if callable(r) else Steps(r) for s, r in an.feet.items()}
    heel = {s: track(r, an.length, an.loop) for s, r in an.heel.items()}
    knees, feet_w = track(an.knees, an.length, an.loop), track(an.feet_w, an.length, an.loop)
    reach = (float(np.linalg.norm(skel.local("shin_L"))) + float(np.linalg.norm(skel.local("foot_L")))) * 0.992
    rows, drop = [], np.zeros(F)
    for f, (L, off) in enumerate(frames):
        t, row = f * dt, {}
        G, P = footwork.legs_only(skel, L, off)
        w = min(1.0, max(0.0, float(feet_w(t)[0])))
        for s, fn in way.items():
            p, lift, toe = fn(t)
            pit = toe + (float(heel[s](t)[0]) if s in heel else 0.0)
            A, R = footwork.ankle_at(skel, k, np.array([p[0], p[1]]) * k, p[2], lift * k, pit, s)
            v = A - P[f"thigh_{s}"]
            flat = math.hypot(v[0], v[2])
            if w > 0:
                drop[f] = max(drop[f], w * (-v[1] - math.sqrt(max(reach * reach - flat * flat, 0.04))))
            row[s] = A, R, p[2]
        rows.append((w, row))
    drop = footwork._even(np.maximum(drop, 0.0), an.loop)
    out = []
    for f, ((L, off), (w, row)) in enumerate(zip(frames, rows)):
        L, off = dict(L), np.asarray(off, float) - v3(0, drop[f], 0)
        if w > 0.0:
            G, P = footwork.legs_only(skel, L, off)
            hy = footwork.yaw_of(G["hips"])
            for s, (A, R, yaw) in row.items():
                q = math.radians(hy + 0.62 * max(-75.0, min(75.0, footwork.wrap(yaw - hy))) + (9.0 if s == "L" else -9.0))
                footwork.bend(skel, L, G, P, s, A, R, v3(math.sin(q), float(knees(f * dt)[0]), math.cos(q)), w)
        out.append((L, off))
    return out


def on_knee(x, z, yaw, pitch=76.0, shin=0.43, knee=0.066, ankle=0.10):
    """Where the ball of a foot is whose knee rests on the ground at (x, z)."""
    p = math.radians(pitch)
    ay = ankle * math.cos(p) + footwork.BALL * math.sin(p) + 0.62 * (footwork.TOE - footwork.BALL + 0.018) * math.sin(p)
    run = math.sqrt(max(0.0, shin ** 2 - (ay - knee) ** 2)) + ankle * math.sin(p) - footwork.BALL * math.cos(p)
    q = math.radians(yaw)
    return x - math.sin(q) * run, z - math.cos(q) * run, yaw


ARM_R = ("upperarm_R", "forearm_R", "hand_R")
MIX = lambda A, B, w: B if w >= 0.999 else A if w <= 0.001 else quat_to_mat(slerp(mat_to_quat(A), mat_to_quat(B), w))


def _clear(skel, frames, an, body, hidden=None):
    """What haft.py does, but a lance that stands by itself is not pushed aside, nor the hands on it."""
    times = np.linspace(0.0, an.length, len(frames))
    fixed = an.fix(skel, frames, times)
    done = haft._clear(skel, fixed, an, body, hidden)
    out = []
    for t, (A, _), (B, off) in zip(times, fixed, done):
        w, wl = an.firmly(float(t))
        w = max([w] + [min(1.0, 4.0 * float(track(r, an.length, an.loop)(float(t))[0])) for r in an.over.values()])
        if w > 0.0 or wl > 0.0:
            B = dict(B)
            for bones, q in ((ARM_R + ("weapon",), w), (moves.ARM_L, max(wl, w * min(1.0, float(an._at("on", float(t))[0]))))):
                B.update({b: MIX(B[b], A[b], q) for b in bones})
            if "at:weapon" in A and w > 0.0:
                B["at:weapon"] = np.asarray(B.get("at:weapon", A["at:weapon"])) * (1 - w) + np.asarray(A["at:weapon"]) * w
        out.append((B, off))
    return out


class Lance(Haft):
    """A Haft that can stand by itself.

        a.pin(t0, t1, pose, a, b)   from t0 to t1 the lance is where pose says (upright(), or fn(t) -> the same), `a` seconds before
                                    it goes there, `b` seconds after it is let go
        a.left(t0, t1, fn, a, b)    his left palm on something else: fn(t) -> (place, axes of the hand or None)
        a.over = {"R": [(t, w)]}    1: that hand holds the shaft the other way round, the thumb towards its foot (as one holds a pole that
                                    stands on its head); between 0 and 1 it turns over
    """
    limbs, clear = staticmethod(stand), staticmethod(_clear)
    feet, slides = None, (-0.42, 0.62)

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.pins, self.lefts, self.heel, self.knees, self.feet_w, self.over = [], [], {}, [(0.0, 0.12)], [(0.0, 1.0)], {}

    def pin(self, t0, t1, pose, a=0.10, b=0.12):
        self.pins.append((t0, t1, a, b, pose if callable(pose) else (lambda t, p=pose: p)))
        return self

    def left(self, t0, t1, fn, a=0.15, b=0.20):
        self.lefts.append((t0, t1, a, b, fn))
        return self

    @staticmethod
    def _window(t, t0, t1, a, b):
        return min(smooth(t, t0 - a, t0) if a > 0 else float(t >= t0), 1.0 - smooth(t, t1, t1 + b) if b > 0 else float(t <= t1))

    def firmly(self, t):
        """How firmly the lance and the left hand are held somewhere at t."""
        return tuple(max([0.0] + [self._window(t, *r[:4]) for r in rows]) for rows in (self.pins, self.lefts))

    def _to_earth(self, sk, frames, T, k):
        more = super()._to_earth(sk, frames, T, k)
        return more * np.array([1.0 if self.firmly(float(t))[0] <= 0.0 else 0.0 for t in T])

    def fix(self, sk, frames, times):
        """The arms once more, for the lance where it stands and for hands that hold it the other way round."""
        over = {s: track(r, self.length, self.loop) for s, r in self.over.items()}
        if not self.pins and not self.lefts and not over:
            return frames
        k, arm, out = float(sk.gpos["head"][1]) / 1.57, haft._Thumbs(sk), []
        for (L, off), t in zip(frames, times):
            t = float(t)
            w, wl = self.firmly(t)
            turned = {s: min(1.0, max(0.0, float(over[s](t)[0]))) if s in over else 0.0 for s in "LR"}
            if w <= 0.0 and wl <= 0.0 and max(turned.values()) <= 0.0:
                out.append((L, off))
                continue
            L = dict(L)
            plain = lambda q=None: moves._pose(sk, {b: M for b, M in (q or L).items() if np.shape(M) == (3, 3)}, off)
            G, P = plain()
            C = G["chest"]

            def pole(s, place, shaft=None):
                sg = 1.0 if s == "L" else -1.0
                n = normalize(C.T @ (place - P[f"upperarm_{s}"]))
                e = np.array(self._at("el" + s, t), float)
                now = C.T @ (P[f"forearm_{s}"] - P[f"upperarm_{s}"])            # (as it was, where the lance is not firm yet)
                now = normalize(now - n * float(now @ n))
                e = e if float(np.linalg.norm(e)) > 0.5 else haft.elbow(n, sg, None if shaft is None else C.T @ shaft)
                q = max(w, wl, turned[s]) if s == "L" else max(w, turned[s])
                return normalize(now * (1.0 - q) + normalize(e) * q)

            def hold(Q, s, place, shaft):
                """The arm of Q with its hand round the shaft at a place."""
                q, e = turned[s], pole(s, place, shaft)
                R = []
                for sg in (1.0, -1.0) if 0.0 < q < 1.0 else (1.0 - 2.0 * q,):
                    Q3 = dict(Q)
                    arm(Q3, G, P, s, place, ("shaft", shaft * sg, False), e)
                    R.append(plain(Q3)[0][f"hand_{s}"])
                if len(R) == 2:                                                 # turning over: the forearm rolls outwards, the palm stays on the shaft
                    A = R[0] @ rot_y(-math.pi)
                    M = R[0] @ rot_y(-math.pi * q)
                    Q3 = dict(Q)
                    arm(Q3, G, P, s, place, ("hand", MIX(M, M @ (A.T @ R[1]), q)), e)
                Q.update({b: Q3[b] for b in (f"upperarm_{s}", f"forearm_{s}", f"hand_{s}")})
            if w > 0.0 or max(turned.values()) > 0.0:
                Gw, grip = G["weapon"], self._grip(t) * k
                hand = P["hand_R"] - G["hand_R"][:, 1] * sk.grip
                if w > 0.0:
                    t0, t1, a, b, fn = max(self.pins, key=lambda r: self._window(t, *r[:4]))
                    Gt, o = fn(min(max(t, t0), t1))
                    Gw = MIX(Gw, Gt, w)
                    hand = hand * (1 - w) + (v3(o) * k + Gt[:, 2] * grip) * w
                if w > 0.0 or turned["R"] > 0.0:
                    hold(L, "R", hand, Gw[:, 2])
                G1, P1 = plain()
                L["weapon"] = G1["hand_R"].T @ Gw
                L["at:weapon"] = G1["hand_R"].T @ (hand - Gw[:, 2] * grip - P1["hand_R"])
                on = self._at("on", t)
                if on[0] > 0.01 and (w > 0.0 or turned["L"] > 0.0):
                    was = float((P["hand_L"] - G["hand_L"][:, 1] * sk.grip - P["weapon"]) @ G["weapon"][:, 2])      # (where it had slid to)
                    at = on[1] * k * w + min(on[1] * k, was) * (1 - w)

                    def reached(d):
                        """The left hand on the shaft d from the place of the right one's usual hold; how far it falls short of it."""
                        L3 = dict(L)
                        hold(L3, "L", hand + Gw[:, 2] * (d - grip), Gw[:, 2])
                        G3, P3 = plain(L3)
                        q = P3["hand_L"] - G3["hand_L"][:, 1] * sk.grip - hand
                        return L3, float(np.linalg.norm(q - Gw[:, 2] * float(q @ Gw[:, 2])))
                    L3, short = reached(at)
                    if short > 0.004:                                           # too far for his arm: the hand slides towards the other one
                        a, b = at, grip + 0.15 * k
                        for _ in range(7):
                            m = 0.5 * (a + b)
                            Q, short = reached(m)
                            if short > 0.004:
                                a = m
                            else:
                                b, L3 = m, Q
                    L.update({b: MIX(L[b], L3[b], min(1.0, float(on[0]))) for b in moves.ARM_L})
            if wl > 0.0:
                t0, t1, a, b, fn = max(self.lefts, key=lambda r: self._window(t, *r[:4]))
                place, axes = fn(min(max(t, t0), t1))
                L3 = dict(L)
                arm(L3, G, P, "L", v3(place) * k, None if axes is None else ("hand", axes), pole("L", v3(place) * k))
                L.update({b: MIX(L[b], L3[b], wl) for b in moves.ARM_L})
            out.append((L, off))
        return out


def tremble(t, k=1.0, f=(9, 13, 8)):
    """The current in his arms: a shiver that comes round every second."""
    return tuple(k * math.sin(TAU * q * t + p) - k * math.sin(p) for q, p in zip(f, (0.0, 1.1, 2.3)))


# ---------------------------------------------------------------------------
# His blows
# ---------------------------------------------------------------------------

# his right elbow: away from him, with the shaft under the arm; high behind the shaft; and where it is in the stance
OUT, HIGH, HOME = (-0.95, -0.32, 0.12), (-0.66, 0.66, 0.36), (0.30, -0.82, -0.49)


def attacks():
    A = []
    # (the long end behind his right hand has to get past him: from the right he keeps the lance across his chest and turns with it, from the
    # left it runs by his right hip)
    a = Lance("attack", 1.50, ST)                   # the lance goes right round behind him and comes back at the height of a chest; he hangs against it
    a.k(0.14, pel=(-0.02, -0.07, -0.05), r=(-34, 0.46, -0.04), aim=(2, -72), on=(1, 0.34), grip=-0.04, che=(-46, 3, -4), hip=(-32, 3, -2))
    a.k(0.24, pel=(-0.04, -0.09, -0.08), r=(-60, 0.47, -0.04), aim=(-112, -70), on=(1, 0.32), grip=-0.08, che=(-58, 2, -6), hip=(-40, 3, -3))
    a.k(0.34, pel=(-0.06, -0.13, -0.12), r=(-88, 0.45, -0.13), aim=(-134, -32), on=(1, 0.28), grip=-0.10, che=(-71, 3, -9), hip=(-48, 3, -4))
    a.k(0.47, pel=(-0.08, -0.17, -0.15), r=(-106, 0.42, -0.22), aim=(-146, -4), on=(1, 0.26), grip=-0.12, che=(-80, 4, -11), hip=(-54, 3, -5), look=(4, 0))
    a.k(0.65, "in", pel=(0.04, -0.25, 0.12), r=(16, 0.51, -0.24), aim=(-14, 3), on=(1, 0.26), grip=-0.16, che=(46, 16, 7), hip=(28, 9, 3))
    a.k(0.74, "lin", pel=(0.09, -0.24, 0.17), r=(46, 0.50, -0.22), aim=(17, 0), on=(1, 0.26), grip=-0.16, che=(75, 14, 11), hip=(46, 8, 5))
    a.k(0.88, "out", pel=(0.10, -0.18, 0.15), r=(61, 0.50, -0.09), aim=(7, -47), on=(1, 0.28), grip=-0.12, che=(82, 9, 11), hip=(50, 5, 6))
    a.k(1.00, pel=(0.08, -0.13, 0.10), r=(46, 0.54, 0.01), aim=(2, -79), on=(1, 0.32), grip=-0.08, che=(68, 5, 8), hip=(38, 4, 4))
    a.k(1.13, pel=(0.04, -0.11, 0.05), r=(10, 0.51, -0.02), aim=(92, -78), on=(1, 0.34), grip=-0.04, che=(32, 4, 4), hip=(16, 3, 2))
    a.k(1.32, pel=(0.01, -0.11, 0.01), r=(-30, 0.42, -0.26), aim=(42, -52), on=(1, 0.38), grip=0.0, che=(-16, 4, 0), hip=(-12, 2, 0))
    a.k(1.50, pose={})
    a.front = [(0.0, "L"), (0.40, "R"), (1.12, "L")]
    a.stand = [(0.0, 0.50, 0.32), (0.40, 0.66, 0.42), (1.14, 0.50, 0.32)]
    a.hit(0.65)
    A.append(a)

    a = Lance("attack2", 1.40, ST)                  # and back from the left, stepping into it
    a.k(0.0, pose={}, elR=HOME)
    a.k(0.10, elR=(-0.97, 0.05, 0.10))
    a.k(0.20, elR=HIGH, pel=(0.04, -0.13, -0.04), r=(-10, 0.42, -0.28), aim=(76, -8), on=(1, 0.36), grip=-0.04, che=(32, 7, 7), hip=(16, 4, 3))
    a.k(0.36, pel=(0.08, -0.19, -0.08), r=(26, 0.44, -0.26), aim=(124, 2), on=(1, 0.32), grip=-0.08, che=(62, 9, 11), hip=(38, 5, 5), look=(-4, 0))
    a.k(0.55, "in", pel=(0.0, -0.24, 0.18), r=(-42, 0.50, -0.26), aim=(4, 3), on=(1, 0.26), grip=-0.14, che=(-24, 16, -5), hip=(-14, 9, -2))
    a.k(0.64, "lin", pel=(-0.06, -0.22, 0.21), r=(-88, 0.48, -0.24), aim=(-42, 0), on=(1, 0.26), grip=-0.14, che=(-64, 12, -10), hip=(-40, 7, -4))
    a.k(0.82, "out", elR=HIGH, pel=(-0.08, -0.16, 0.16), r=(-108, 0.45, -0.22), aim=(-64, -16), on=(1, 0.30), grip=-0.10, che=(-80, 7, -10), hip=(-52, 4, -4))
    a.k(1.02, elR=(-0.97, -0.10, 0.15), pel=(-0.05, -0.12, 0.08), r=(-88, 0.40, -0.32), aim=(-28, -28), on=(1, 0.36), grip=-0.04, che=(-64, 6, -6), hip=(-42, 4, -2))
    a.k(1.14, elR=(-0.55, -0.75, -0.35))
    a.k(1.26, elR=(0.10, -0.85, -0.50))
    a.k(1.40, pose={}, elR=HOME)
    a.front = [(0.0, "L"), (0.14, "L"), (1.02, "L")]
    a.stand = [(0.0, 0.50, 0.32), (0.32, 0.78, 0.40), (1.02, 0.50, 0.32)]
    a.hit(0.55)
    A.append(a)

    a = Lance("attack3", 2.30, ST)                  # over his head and down, his right hand sliding back to the end of the shaft: the prongs go into the ground, and he has to work them loose
    a.k(0.30, pel=(-0.01, -0.16, -0.05), r=(-52, 0.47, -0.22), aim=(-4, -46, 0), on=(1, 0.36), grip=-0.04, che=(-44, 10, -4), hip=(-30, 7, -2), look=(0, 2))
    a.k(0.72, "out", elR=(0, 0, 0), pel=(0.0, 0.015, -0.13), r=(-26, 0.15, 0.42), aim=(-6, -112, 0), on=(1, 0.14), grip=-0.24, che=(-18, -19, -2), hip=(-14, -8, 0), look=(0, 14))
    a.k(0.96, elR=(-0.5, -0.4, 0.7), pel=(0.0, 0.025, -0.15), r=(-26, 0.13, 0.44), aim=(-6, -121, 0), on=(1, 0.12), grip=-0.26, che=(-18, -22, -2), hip=(-14, -10, 0), look=(0, 15))
    a.k(34 / 30, "in", elR=OUT, pel=(0.0, -0.30, 0.22), r=(-37, 0.38, -0.34), aim=(6, 30.5, 0), on=(1, 0.10), grip=-0.26, che=(-16, 35, -3), hip=(-10, 18, 0), look=(0, 3))
    a.k(1.23, "out", pel=(0.0, -0.36, 0.23), r=(-37, 0.37, -0.35), aim=(6, 30.5, 0), on=(1, 0.10), grip=-0.26, che=(-16, 38, -3), hip=(-10, 20, 0), look=(0, 3))
    a.k(1.42, pel=(0.0, -0.34, 0.19), r=(-38, 0.37, -0.34), aim=(6, 29.5, 0), on=(1, 0.10), grip=-0.28, che=(-17, 33, -3), hip=(-11, 17, 0), look=(0, 1))
    a.k(1.56, "out", pel=(-0.01, -0.36, 0.12), r=(-42, 0.36, -0.34), aim=(6, 28.5, 0), on=(1, 0.12), grip=-0.34, che=(-20, 28, -4), hip=(-14, 14, -1), look=(0, -1))      # he pulls: it does not come
    a.k(1.68, pel=(0.0, -0.35, 0.17), r=(-39, 0.37, -0.34), aim=(6, 29.5, 0), on=(1, 0.12), grip=-0.30, che=(-18, 32, -3), hip=(-12, 17, 0), look=(0, 3))
    a.k(1.84, "in", elR=(-1.0, -0.15, 0.0), pel=(-0.02, -0.34, 0.0), r=(-47, 0.37, -0.34), aim=(7, 25, 0), on=(1, 0.20), grip=-0.18, che=(-24, 20, -4), hip=(-19, 12, -2), look=(0, -1))        # once more, with his legs
    a.k(1.98, "out", elR=(-0.90, -0.35, -0.15), pel=(-0.02, -0.17, -0.07), r=(-52, 0.40, -0.30), aim=(10, -24, 0), on=(1, 0.36), grip=-0.04, che=(-42, 1, -4), hip=(-28, 1, -2), look=(0, 0))
    a.k(2.12, elR=(0.05, -0.8, -0.6))
    a.k(2.30, pose={}, elR=HOME)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.50, 0.32), (0.78, 0.86, 0.40), (1.86, 0.50, 0.32)]
    a.stuck = [(34 / 30, 1.80)]
    a.extra += [("aim", jolt((1.6, 0.0, 6.0), 34 / 30, 1.20, 1.50)),
                ("r", jolt((-8.0, 0.09, 0.0), 0.26, 0.43, 0.62)), ("r", jolt((-26.0, 0.07, 0.0), 0.965, 1.065, 1.14))]     # (the foot of the lance goes by outside his leg)
    a.hit(1.15)
    A.append(a)

    a = Lance("bash", 0.85, ST)                     # somebody too close: the shaft held across, and a step behind it
    a.k(0.20, pel=(-0.02, -0.13, -0.10), r=(-62, 0.33, -0.20), aim=(70, -10), on=(1, 0.46), che=(-20, 4, -2), hip=(-14, 4, 0), look=(0, 2))
    a.k(0.35, "in", pel=(0.0, -0.20, 0.24), r=(-24, 0.56, -0.10), aim=(84, -6), on=(1, 0.48), che=(4, 16, 0), hip=(4, 9, 0), look=(0, -2))
    a.k(0.44, "out", pel=(0.0, -0.20, 0.27), r=(-22, 0.57, -0.08), aim=(85, -6), on=(1, 0.48), che=(6, 15, 0), hip=(6, 9, 0), look=(0, -2))
    a.k(0.85, pose={})
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.50, 0.32), (0.16, 0.78, 0.34), (0.50, 0.50, 0.32)]
    a.hit(0.35)
    A.append(a)

    a = Lance("thrust", 2.00, ST)                   # the fork on them all the time: drawn back, held, and all of him goes in behind it
    back = dict(pel=(-0.03, -0.15, -0.20), r=(-104, 0.34, -0.40), aim=(3, -3, 0), on=(1, 0.40), che=(-70, 5, -4), hip=(-52, 3, -2), look=(0, 0))
    a.k(0.0, pose={}, elR=HOME)
    a.k(0.14, elR=(-0.97, -0.10, 0.10))
    a.k(0.36, elR=(-0.75, 0.50, 0.45), **back).k(0.90, elR=(-0.75, 0.50, 0.45), **{**back, "pel": (-0.03, -0.17, -0.215)})
    a.k(1.00, "in", pel=(0.02, -0.25, 0.46), r=(-38, 0.47, -0.27), aim=(4, 0, 0), on=(1, 0.10), grip=-0.30, che=(-22, 18, 0), hip=(-16, 11, 0), look=(0, 0), elR=HIGH)
    a.k(1.10, "out", pel=(0.02, -0.26, 0.50), r=(-37, 0.48, -0.27), aim=(4, 0, 0), on=(1, 0.10), grip=-0.30, che=(-19, 18, 0), hip=(-14, 11, 0), look=(0, 0))
    a.k(1.42, pel=(0.02, -0.25, 0.46), r=(-39, 0.47, -0.27), aim=(4, -1, 0), on=(1, 0.12), grip=-0.28, che=(-22, 17, 0), hip=(-16, 10, 0), look=(0, 0), elR=HIGH)
    a.k(1.68, pel=(0.0, -0.12, 0.14), r=(-52, 0.42, -0.34), aim=(8, -12, 0), on=(1, 0.36), grip=-0.06, che=(-38, 6, 0), hip=(-26, 4, 0), look=(0, 0), elR=(-0.85, 0.30, 0.40))
    a.k(1.78, elR=(-0.95, -0.15, 0.10))
    a.k(1.88, elR=(-0.40, -0.80, -0.40))
    a.k(2.00, pose={}, elR=HOME)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.50, 0.32), (0.88, 1.10, 0.30), (1.46, 0.50, 0.32)]
    hum = lambda t: smooth(t, 0.36, 0.50) * (1.0 - smooth(t, 0.86, 0.94))
    a.extra += [("aim", lambda t: (0.35 * hum(t) * math.sin(t * 71), 0.35 * hum(t) * math.sin(t * 83), 0.0))]
    a.hit(1.00)
    A.append(a)
    return A


# ---------------------------------------------------------------------------
# The lance in the ground, and what the current does to him
# ---------------------------------------------------------------------------

SLAM = upright(-0.40, 0.31, lean=(-0.03, 0.02), y=-0.045)                   # its foot struck on the ground beside him (roar, entrance)
PLANTED = dict(pel=(0.0, -0.170, 0.03), hip=(-8, 11, 0), che=(-10, 24, 0), look=(0, 8), r=(-4, 0.42, 0.02), aim=(0, 87, 0), on=(1, 0.27), grip=0.0)
PLANT_FEET = {"L": (0.215, 0.255, 8.0), "R": (-0.225, -0.270, -36.0)}
CHARGED = dict(pel=(0.0, -0.020, -0.01), hip=(-6, -5, 0), che=(-4, -15, 0), look=(0, -30), r=(-90, 0.66, -0.06), aim=(0, -89, 0), on=(0, 0.40), grip=0.46, l=(84, 0.52, -0.16), elL=(0.35, -1.0, -0.25), openL=0.9)
CHARGE_FEET = {"L": (0.205, 0.130, 14.0), "R": (-0.205, -0.090, -24.0)}
AT_SIDE = upright(-0.700, 0.050, lean=(0.03, 0.0), y=-0.040)
KNEE_FEET = {"L": (0.165, 0.400, 6.0), "R": on_knee(-0.125, 0.000, -14.0)}
SPENT = dict(pel=(-0.01, -0.468, -0.03), hip=(-8, 9, 0), che=(-12, 27, -4), look=(4, 26), r=(-44, 0.44, 0.02), aim=(0, -88, 0), on=(0, 0.60), grip=0.10, elR=(-1.0, -0.55, -0.35), l=(30, 0.44, -0.62), openL=0.45)
CRUTCH = upright(-0.270, 0.430, lean=(-0.02, -0.10), y=-0.050)
KNEE_HAND = (0.165, 0.610, 0.300)                                          # his left palm on his left knee


def planted(t=0.0, k=0.0):
    """The lance upright, the fork in the ground to the yoke; k: how much its foot shivers."""
    a, b, _ = tremble(t, k * 0.0035)
    return upright(0.0, 0.590, lean=(0.012 + a, -0.020 + b), down=True, y=-0.165)


def shiver(a, on, k=1.0, f=(9, 13, 8)):
    """The current runs through him: on(t) 0..1."""
    for ch, amp in (("che", (0.9, 1.1, 1.0)), ("look", (1.6, 1.8, 0.0)), ("pel", (0.0022, 0.0016, 0.0022))):
        a.extra.append((ch, lambda t, amp=amp: tuple(q * w * on(t) for q, w in zip(amp, tremble(t, k, f)))))


def currents():
    A = []
    a = Lance("roar", 2.10, ST)                     # the lance's foot struck on the ground: whoever stands near feels it in his teeth
    a.k(0.34, pel=(0.0, -0.035, -0.02), hip=(-24, -1, 0), che=(-32, -3, 0), look=(0, -2), r=(-52, 0.44, -0.12), aim=(10, -66, 0), on=(0.2, 0.44), grip=0.10, l=(20, 0.46, -0.24), openL=0.3)
    a.k(0.70, "out", pel=(0.0, 0.020, -0.03), hip=(-16, -5, 0), che=(-20, -12, 0), look=(0, -6), r=(-54, 0.48, 0.12), aim=(2, -86, 0), on=(0, 0.44), grip=0.22, l=(62, 0.50, -0.18), openL=0.5)
    a.k(0.90, "in", pel=(0.0, -0.110, 0.03), hip=(-12, 5, 0), che=(-14, 11, 0), look=(0, 2), r=(-53, 0.49, -0.30), aim=(0, -88, 0), on=(0, 0.44), grip=0.22, l=(58, 0.50, -0.34), openL=0.3)
    a.k(1.08, "out", pel=(0.0, -0.040, 0.0), hip=(-10, -4, 0), che=(-10, -11, 0), look=(0, -12), r=(-53, 0.49, -0.30), aim=(0, -88, 0), on=(0, 0.44), grip=0.22, l=(76, 0.54, -0.26), openL=0.75)
    a.k(1.50, pel=(0.0, -0.045, 0.0), hip=(-12, -3, 0), che=(-13, -9, 0), look=(0, -10), r=(-53, 0.49, -0.30), aim=(0, -88, 0), on=(0, 0.44), grip=0.22, l=(72, 0.52, -0.30), openL=0.6)
    a.k(1.74, pel=(0.0, -0.050, -0.01), hip=(-24, 0, 0), che=(-32, 1, 0), look=(0, 0), r=(-52, 0.42, -0.26), aim=(12, -56, 0), on=(0.6, 0.44), grip=0.06, l=(16, 0.46, -0.26), openL=0.2)
    a.k(2.10, pose={}, openL=0.0)
    a.pin(0.90, 1.50, SLAM, a=0.07, b=0.12)
    shiver(a, lambda t: smooth(t, 0.92, 1.05) * (1.0 - smooth(t, 1.35, 1.55)), 0.9)
    a.hit(0.90)
    A.append(a)

    # -- the fork rammed into the ground: he stands on the end of the current himself
    a = Lance("plant_in", 1.20, ST)
    a.k(0.0, pose={}, elR=HOME)
    a.k(0.15, elR=(0.28, -0.75, -0.60))
    a.k(0.24, pel=(0.0, -0.040, -0.04), hip=(-22, -1, 0), che=(-30, -3, 0), look=(0, 0), r=(-46, 0.43, -0.09), aim=(11, 4, 0), on=(1, 0.38), grip=0.0, elR=(0.05, -0.90, -0.40))
    a.k(0.35, elR=(-0.60, -0.78, 0.10))
    a.k(0.45, elR=(-0.86, -0.31, 0.40))
    a.k(0.60, "smooth", elR=(0, 0, 0), pel=(0.0, 0.035, -0.03), hip=(-10, -5, 0), che=(-12, -9, 0), look=(0, 16), r=(-12, 0.36, 0.40), aim=(0, 82, 0), on=(1, 0.28), grip=0.0)
    a.k(0.70, pel=(0.0, 0.035, -0.03), hip=(-10, -5, 0), che=(-12, -10, 0), look=(0, 18), r=(-11, 0.36, 0.41), aim=(0, 85, 0), on=(1, 0.28), grip=0.0)
    a.k(0.85, "in", **{**PLANTED, "pel": (0.0, -0.160, 0.04), "che": (-10, 21, 0), "look": (0, 14)})
    a.k(0.95, "out", **{**PLANTED, "pel": (0.0, -0.225, 0.05), "che": (-10, 30, 0), "look": (0, 16)})
    a.k(1.20, **PLANTED)
    a.pin(0.85, 9.0, planted(), a=0.07, b=0)
    a.over = {"R": [(0.0, 0.0), (0.04, 0.0), (0.27, 1.0)], "L": [(0.0, 0.0), (0.37, 0.0), (0.53, 1.0)]}
    a.feet = {"L": [FL, (0.52, 0.80, *PLANT_FEET["L"])], "R": [FR, (0.12, 0.36, *PLANT_FEET["R"])]}
    a.heel = {"L": [(0, 0), (0.40, 0)], "R": [(0, 0), (0.44, 0), (0.64, 12), (0.72, 12), (0.84, 0)]}
    a.hit(0.85)
    A.append(a)
    a = Lance("plant", 1.00, ST, loop=True)
    a.k(0.0, **PLANTED)
    a.soft = False
    a.pin(0.0, 9.0, lambda t: planted(t, 1.0), a=0, b=0)
    a.over = {"R": [(0.0, 1.0)], "L": [(0.0, 1.0)]}
    a.feet = {s: [p] for s, p in PLANT_FEET.items()}
    shiver(a, lambda t: 1.0, 1.15)
    a.extra.append(("pel", lambda t: (0.0, -0.010 * math.sin(TAU * t), 0.004 * math.sin(TAU * t))))
    A.append(a)
    a = Lance("plant_out", 1.00, ST)
    a.k(0.0, elR=(0, 0, 0), **PLANTED)
    a.k(0.18, **{**PLANTED, "pel": (0.0, -0.250, 0.02), "hip": (-10, 16, 0), "che": (-14, 29, 0), "look": (0, 14)})
    a.k(0.38, "in", pel=(0.0, -0.050, -0.05), hip=(-14, 0, 0), che=(-18, -5, -2), look=(0, 10), r=(-15, 0.37, 0.28), aim=(0, 80, 0), on=(1, 0.30), grip=0.0, elR=(0, 0, 0))
    a.k(0.50, elR=(-0.75, -0.62, 0.20))
    a.k(0.60, elR=(-0.35, -0.90, -0.15))
    a.k(0.72, "smooth", pel=(0.0, -0.055, -0.06), hip=(-24, -1, 0), che=(-34, -4, -2), look=(0, 0), r=(-47, 0.43, -0.11), aim=(11, 2, 0), on=(1, 0.38), grip=0.0, elR=(0.10, -0.88, -0.45))
    a.k(0.84, elR=(0.28, -0.75, -0.60))
    a.k(1.00, pose={}, elR=HOME)
    a.pin(0.0, 0.26, planted(), a=0, b=0.10)
    a.over = {"R": [(0.0, 1.0), (0.40, 1.0), (0.76, 0.0)], "L": [(0.0, 1.0), (0.36, 1.0), (0.66, 0.0)]}
    a.feet = {"L": [PLANT_FEET["L"], (0.62, 0.84, *FL)], "R": [PLANT_FEET["R"], (0.44, 0.66, *FR)]}
    A.append(a)

    # -- he lets the coils fill: the lance upright at arm's length, the other hand open, the head back
    a = Lance("charge_in", 1.30, ST)
    a.k(0.32, pel=(0.0, -0.040, -0.02), hip=(-20, 0, 0), che=(-26, -2, 0), look=(0, 0), r=(-62, 0.46, -0.10), aim=(8, -64, 0), on=(0.1, 0.46), grip=0.16, l=(26, 0.46, -0.26), openL=0.3)
    a.k(0.60, pel=(-0.01, -0.050, 0.0), hip=(-12, 0, 0), che=(-14, 2, -2), look=(0, 0), r=(-86, 0.62, -0.10), aim=(0, -87, 0), on=(0, 0.46), grip=0.42, l=(52, 0.44, -0.36), openL=0.4)
    a.k(0.74, "out", pel=(0.0, -0.065, 0.0), hip=(-10, 2, 0), che=(-10, 5, 0), look=(0, 4), r=(-89, 0.65, -0.08), aim=(0, -89, 0), on=(0, 0.46), grip=0.46, l=(66, 0.46, -0.34), openL=0.5)
    a.k(1.12, **{**CHARGED, "che": (-4, -18, 0), "look": (0, -34), "pel": (0.0, 0.0, -0.015)})
    a.k(1.30, **CHARGED)
    a.pin(0.62, 9.0, AT_SIDE, a=0.10, b=0)
    a.feet = {"L": [FL, (0.36, 0.60, *CHARGE_FEET["L"])], "R": [FR, (0.12, 0.36, *CHARGE_FEET["R"])]}
    shiver(a, lambda t: smooth(t, 0.70, 1.30), 1.1, (10, 15, 5))
    A.append(a)
    a = Lance("charge", 1.20, ST, loop=True)
    a.k(0.0, **CHARGED)
    a.soft = False
    a.pin(0.0, 9.0, AT_SIDE, a=0, b=0)
    a.feet = {s: [p] for s, p in CHARGE_FEET.items()}
    n = 1.0 / 1.2
    shiver(a, lambda t: 1.0, 1.1, (10 * n, 15 * n, 5 * n))
    w = TAU / 1.2
    a.extra += [("che", lambda t: (0.0, -2.0 * math.sin(w * t), 0.0)), ("l", lambda t: (3.0 * math.sin(w * t), 0.0, 0.016 * math.sin(w * t))), ("look", lambda t: (0.0, -2.0 * math.sin(w * t), 0.0))]
    A.append(a)
    a = Lance("charge_out", 2.00, ST)               # and all of it goes into the ground before him
    a.k(0.0, **CHARGED)
    a.k(0.20, pel=(-0.02, -0.110, -0.05), hip=(-18, 4, -2), che=(-26, 2, -4), look=(0, 0), r=(-58, 0.44, 0.02), aim=(0, -84, 0), on=(0.5, 0.40), grip=0.14, l=(10, 0.44, 0.02), elL=(0, 0, 0), openL=0.3)
    a.k(0.30, pel=(-0.02, -0.090, -0.07), hip=(-18, 1, -2), che=(-24, -6, -3), look=(0, 2), r=(-48, 0.34, 0.20), aim=(-4, -96, 0), on=(1, 0.32), grip=-0.04, elL=(0, 0, 0), openL=0.0)
    a.k(0.50, "out", elR=(-0.5, -0.4, 0.7), pel=(0.0, 0.050, -0.10), hip=(-10, -11, 0), che=(-12, -24, -2), look=(0, 15), r=(-28, 0.15, 0.45), aim=(-4, -122, 0), on=(1, 0.12), grip=-0.26)
    a.k(0.70, "in", elR=OUT, pel=(0.0, -0.400, 0.24), hip=(-10, 24, 0), che=(-16, 40, -3), look=(0, 6), r=(-38, 0.38, -0.33), aim=(6, 25, 0), on=(1, 0.10), grip=-0.28)
    a.k(0.80, "out", pel=(0.0, -0.470, 0.25), hip=(-10, 27, 0), che=(-16, 44, -3), look=(0, 8), r=(-38, 0.38, -0.33), aim=(6, 25, 0), on=(1, 0.10), grip=-0.28)
    a.k(1.24, pel=(0.0, -0.455, 0.22), hip=(-11, 24, 0), che=(-17, 40, -3), look=(0, 2), r=(-39, 0.38, -0.33), aim=(6, 25, 0), on=(1, 0.10), grip=-0.28)
    a.k(1.52, "in", elR=(-1.0, -0.15, 0.0), pel=(-0.01, -0.300, 0.08), hip=(-18, 13, -1), che=(-24, 21, -4), look=(0, 0), r=(-47, 0.37, -0.34), aim=(7, 21, 0), on=(1, 0.20), grip=-0.18)
    a.k(1.68, "out", elR=(-0.90, -0.35, -0.15), pel=(-0.01, -0.150, -0.03), hip=(-28, 2, -2), che=(-40, 2, -4), look=(0, 0), r=(-52, 0.40, -0.30), aim=(12, -18, 0), on=(1, 0.36), grip=-0.04)
    a.k(1.82, elR=(0.05, -0.8, -0.6))
    a.k(2.00, pose={}, elR=HOME)
    a.pin(0.0, 0.06, AT_SIDE, a=0, b=0.10)
    a.feet = {"L": [CHARGE_FEET["L"], (0.44, 0.68, 0.190, 0.640, 6.0), (1.52, 1.80, *FL)], "R": [CHARGE_FEET["R"], (0.12, 0.34, -0.170, -0.280, -40.0), (1.66, 1.88, *FR)]}
    a.heel = {"R": [(0, 0), (0.40, 0), (0.52, 22), (0.70, 62), (1.26, 62), (1.50, 8), (1.62, 0)], "L": [(0, 0), (0.36, 0), (0.46, 12), (0.70, 0)]}
    a.stuck = [(0.70, 1.46)]
    a.extra.append(("r", jolt((-26.0, 0.07, 0.0), 0.51, 0.62, 0.71)))
    shiver(a, lambda t: (1.0 - smooth(t, 0.05, 0.25)) + 0.8 * smooth(t, 0.70, 0.80) * (1.0 - smooth(t, 1.05, 1.25)), 1.1, (10, 15, 5))
    a.hit(0.70)
    A.append(a)

    # -- the condenser bursts
    a = Lance("spent_in", 1.00, ST)
    a.k(0.075, "snap", pel=(0.0, -0.070, 0.13), hip=(-24, 4, 0), che=(-34, -6, 3), look=(6, -26), r=(-40, 0.46, -0.18), aim=(18, -46, 0), on=(1, 0.40), grip=0.0)
    a.k(0.26, pel=(0.03, -0.190, 0.13), hip=(-18, 16, 2), che=(-22, 33, 6), look=(4, 14), r=(-46, 0.46, -0.20), aim=(6, -78, 0), on=(0.2, 0.44), grip=0.08, l=(30, 0.46, -0.20), openL=0.4)
    a.k(0.48, pel=(0.02, -0.260, 0.05), hip=(-12, 15, 0), che=(-14, 31, 0), look=(0, 22), r=(-46, 0.46, -0.20), aim=(0, -86, 0), on=(0, 0.60), grip=0.12, elR=(-1.0, -0.55, -0.35), l=(44, 0.46, -0.40), openL=0.6)
    a.k(0.72, "in", **{**SPENT, "pel": (0.0, -0.475, -0.02), "che": (-10, 34, -2), "look": (2, 34)})
    a.k(1.00, **SPENT)
    a.pin(0.46, 9.0, CRUTCH, a=0.12, b=0)
    a.left(0.80, 9.0, lambda t: (KNEE_HAND, None), a=0.22, b=0)
    a.feet = {"L": [FL, (0.08, 0.30, *KNEE_FEET["L"])], "R": [FR, (0.30, 0.56, *KNEE_FEET["R"], 0.05)]}
    a.heel = {"R": [(0, 0), (0.24, 10), (0.56, 44), (0.72, 76), (1.0, 76)]}
    A.append(a)
    a = Lance("spent", 2.40, ST, loop=True)
    a.k(0.0, **SPENT)
    a.soft = False
    a.pin(0.0, 9.0, CRUTCH, a=0, b=0)
    a.left(0.0, 9.0, lambda t: (KNEE_HAND, None), a=0, b=0)
    a.feet, a.heel = {s: [p] for s, p in KNEE_FEET.items()}, {"R": [(0, 76)]}
    w = TAU / 1.2
    q = lambda t: math.sin(w * t)
    a.extra += [("che", lambda t: (1.2 * math.sin(TAU * t / 2.4), -4.6 * q(t), 1.0 * math.sin(TAU * t / 2.4))), ("pel", lambda t: (0.004 * math.sin(TAU * t / 2.4), 0.008 * q(t), 0.0)),
                ("look", lambda t: (5.0 * math.sin(TAU * t / 2.4), -5.0 * q(t - 0.10) - 5.0 * q(0.10) - 9.0 * smooth(math.sin(TAU * t / 2.4 - 0.5), 0.6, 0.98), 0.0))]
    A.append(a)
    a = Lance("spent_out", 1.10, ST)
    a.k(0.0, **SPENT)
    a.k(0.20, **{**SPENT, "pel": (0.0, -0.450, 0.06), "hip": (-8, 20, 0), "che": (-10, 40, -2), "look": (2, 10)})
    a.k(0.56, pel=(0.0, -0.170, 0.04), hip=(-14, 10, 0), che=(-18, 18, 0), look=(0, 2), r=(-46, 0.46, -0.28), aim=(0, -86, 0), on=(0, 0.50), grip=0.14, elR=(-1.0, -0.55, -0.35), l=(36, 0.42, -0.40), openL=0.3)
    a.k(0.78, pel=(0.0, -0.080, 0.0), hip=(-24, 3, 0), che=(-32, 5, 0), look=(0, 0), r=(-50, 0.42, -0.26), aim=(10, -58, 0), on=(0.7, 0.44), grip=0.06, elR=(0, 0, 0), l=(18, 0.46, -0.26), openL=0.1)
    a.k(1.10, pose={}, openL=0.0)
    a.pin(0.0, 0.58, CRUTCH, a=0, b=0.12)
    a.left(0.0, 0.24, lambda t: (KNEE_HAND, None), a=0, b=0.20)
    a.feet = {"L": [KNEE_FEET["L"], (0.66, 0.90, *FL)], "R": [KNEE_FEET["R"], (0.30, 0.56, *FR, 0.06)]}
    a.heel = {"R": [(0, 76), (0.18, 74), (0.42, 34), (0.56, 0)]}
    A.append(a)

    # out of breath: he hangs on the lance
    a = Lance("dazed", 2.40, ST, loop=True)
    a.k(0.0, pel=(0.0, -0.150, -0.06), hip=(-6, 16, 0), che=(-8, 37, -3), look=(3, 32), r=(-26, 0.44, -0.12), aim=(0, -84, 0), on=(1, 0.46), grip=0.20)
    a.soft = False
    a.pin(0.0, 9.0, upright(-0.130, 0.560, lean=(0.0, -0.11), y=-0.045), a=0, b=0)
    a.feet = {"L": [(0.250, 0.130, 18.0)], "R": [(-0.245, -0.090, -26.0)]}
    s = lambda t: math.sin(TAU * t / 2.4)
    a.extra += [("che", lambda t: (1.6 * s(t), -4.2 * q(t), 1.2 * s(t))), ("pel", lambda t: (0.016 * s(t), 0.010 * q(t) - 0.004 * s(t) ** 2, 0.0)), ("hip", lambda t: (2.4 * s(t), 0.0, 1.2 * s(t))),
                ("look", lambda t: (7.0 * s(t), -4.0 * q(t - 0.10) - 4.0 * q(0.10), 0.0))]
    A.append(a)
    return A


def gaits():
    A = []
    v, T = 1.85, 0.74
    for n, way, T_ in (("walk", (0, v * 1.12), T * 1.36), ("side_l", (v, 0), T), ("side_r", (-v, 0), T), ("backstep", (0, -v * 0.9), T)):
        a = HaftGait(n, ST, way, T=T_, duty=0.60, stand=(0.44, 0.34) if way[0] or way[1] < 0 else (0.0, 0.20), lift=0.070, bob=0.020, sway=0.026, twist=4.0, carry=0.7)
        if n == "walk":                             # upright, the lance before him, the fork on whoever he is walking towards
            a.k(0.0, **{**READY, "hip": (-14, 2, 0), "che": (-28, 3, 0), "pel": (0.0, -0.045, 0.0)})
        else:
            a.k(0.0, **READY)
        a.extra.append(("pel", lambda t: (0.0, -0.025, 0.0)))
        A.append(a)
    from gen_characters import run_overlay
    base = merge(STANCE, LEGS_NEUTRAL, {"root": (0, -0.05, 0), "hips": (4, -10, 0), "spine": (9, -6, 0), "chest": (3, -8, 0), "neck": (0, 10, 0), "head": (-10, 12, 0),
                                        "weapon@aim": (34, -16, 0)})
    a = Anim("run", 0.70, base, loop=True)
    a.overlay(run_overlay(0.70, amp=50, knee=94, bob=0.066, arm=0, twist=7, lean=3, duty=0.29, speed=4.8))
    A.append(a)
    return A


def clips():
    A = [idle()]
    A += gaits()
    A += attacks()
    A += currents()
    A += beaten()
    A.append(entrance())
    return A


def entrance():
    """He has just closed a sluice: his back half turned, the left hand still on its wheel, the lance upright in the right one. He looks over
    his shoulder, lets go, turns round and strikes the lance on the ground. The wheel is the game's: see WHEEL."""
    a = Lance("entrance", 4.50, ST)
    T = -138.0                                      # which way he faces at first
    at = lambda q, x, z: (x * math.cos(math.radians(q)) + z * math.sin(math.radians(q)), -x * math.sin(math.radians(q)) + z * math.cos(math.radians(q)))
    calm = dict(pel=(0.02, -0.018, 0.0), hip=(0, 1, 1), che=(2, 5, 0), r=(-66, 0.44, -0.14), aim=(0, -88, 0), on=(0, 0.50), grip=0.34, l=(38, 0.50, -0.44), openL=0.38)
    a.k(0.0, turn=T, look=(14, 20), **calm)
    a.k(0.62, turn=T, look=(16, 21), **calm)
    a.k(1.20, turn=T, look=(98, 3), **{**calm, "che": (20, 3, 0), "hip": (7, 1, 1)})              # he has heard them
    a.k(1.62, turn=T, look=(100, 0), **{**calm, "che": (22, 2, 0), "hip": (8, 1, 1)})
    a.k(1.96, turn=T + 16, look=(92, 0), pel=(0.0, -0.030, 0.0), hip=(10, 2, 0), che=(20, 4, 0), r=(-64, 0.44, -0.14), aim=(0, -86, 0), on=(0, 0.50), grip=0.32, l=(56, 0.42, -0.44), openL=0.4)
    a.k(2.40, "smooth", turn=-62, look=(56, 0), pel=(0.0, -0.045, 0.0), hip=(8, 2, 0), che=(10, 4, 0), r=(-62, 0.42, -0.10), aim=(0, -84, 0), on=(0, 0.50), grip=0.30, l=(40, 0.38, -0.50), openL=0.4)
    a.k(2.86, turn=-10, look=(9, 0), pel=(0.0, -0.045, 0.0), hip=(-8, 2, 0), che=(-10, 4, 0), r=(-58, 0.42, -0.10), aim=(0, -84, 0), on=(0, 0.50), grip=0.28, l=(28, 0.38, -0.48), openL=0.35)
    a.k(3.04, turn=0, look=(0, 0), pel=(0.0, -0.050, 0.0), hip=(-16, 1, 0), che=(-20, 2, 0), r=(-56, 0.44, -0.08), aim=(0, -84, 0), on=(0, 0.50), grip=0.26, l=(26, 0.40, -0.46), openL=0.3)
    a.k(3.38, "out", turn=0, look=(0, -5), pel=(0.0, 0.012, -0.03), hip=(-16, -4, 0), che=(-20, -10, 0), r=(-54, 0.48, 0.10), aim=(2, -86, 0), on=(0, 0.50), grip=0.22, l=(44, 0.46, -0.38), openL=0.3)
    a.k(3.60, "in", turn=0, look=(0, 3), pel=(0.0, -0.105, 0.03), hip=(-12, 5, 0), che=(-14, 11, 0), r=(-53, 0.49, -0.30), aim=(0, -88, 0), on=(0, 0.50), grip=0.22, l=(48, 0.46, -0.44), openL=0.2)
    a.k(3.76, "out", turn=0, look=(0, -8), pel=(0.0, -0.030, 0.0), hip=(-12, -2, 0), che=(-14, -7, 0), r=(-53, 0.49, -0.30), aim=(0, -88, 0), on=(0, 0.50), grip=0.22, l=(46, 0.44, -0.48), openL=0.3)
    a.k(3.98, turn=0, look=(0, -5), pel=(0.0, -0.035, 0.0), hip=(-14, -1, 0), che=(-18, -5, 0), r=(-53, 0.49, -0.30), aim=(0, -88, 0), on=(0, 0.50), grip=0.22, l=(42, 0.43, -0.48), openL=0.3)
    a.k(4.20, turn=0, look=(0, 0), pel=(0.0, -0.045, -0.01), hip=(-25, 0, 0), che=(-33, 1, 0), r=(-52, 0.42, -0.26), aim=(12, -56, 0), on=(0.7, 0.44), grip=0.06, l=(16, 0.46, -0.26), openL=0.1)
    a.k(4.50, pose={}, openL=0.0)
    x, z = at(T, -0.450, 0.130)
    a.pin(0.0, 1.86, upright(x, z, lean=(-0.02, 0.0), prongs=T, y=-0.012), a=0, b=0.12)
    a.pin(3.60, 3.98, SLAM, a=0.07, b=0.12)
    a.left(0.0, 1.56, lambda t: (WHEEL["palm"], palm_down(WHEEL["heading"])), a=0, b=0.26)
    a.feet = {"L": [(*at(T, 0.130, 0.190), T + 10.0), (1.72, 2.02, *at(-86, 0.170, 0.160), -62.0), (2.36, 2.68, *at(-12, 0.180, 0.230), -4.0), (2.92, 3.10, *FL)],
              "R": [(*at(T, -0.140, 0.040), T - 20.0), (2.02, 2.36, *at(-40, -0.170, 0.060), -52.0), (2.70, 2.96, *FR)]}
    a.hit(3.60)
    return a


# where his left palm lies on the wheel in "entrance" (metres of a figure of 1.85 m; times K in the game), and the way his fingers point
WHEEL = {"palm": (-0.545, 0.962, -0.030), "heading": -108.0}


def palm_down(heading):
    """The axes of a left hand that lies on something, palm down, the fingers along the heading."""
    q = math.radians(heading)
    f, x = v3(math.sin(q) * 0.97, -0.24, math.cos(q) * 0.97), v3(0, 1, 0)
    f = normalize(f)
    x = normalize(x - f * float(x @ f))
    return np.column_stack([x, -f, np.cross(x, -f)])


class LanceFall(HaftFall):
    """The fork is flat: it comes to lie on both prongs, not on one of them (haft.HaftFall thinks of a hammer, which lies on its cheek). The
    shaft slips forward through his fist, so that the long end behind it lies beside his hip and not across him. And the coils on his back
    prop him up where he lies on them: his legs hang down to the ground from there."""

    long, slip = True, staticmethod(lambda t: -0.56 * smooth(t, 0.10, 0.55))

    @staticmethod
    def bulk(sk, G, P, k):
        c, r = haft._bulk(sk, G, P, k)
        return np.vstack([c, [P["chest"] + G["chest"] @ v3(0, y, -0.25) * k for y in (0.06, -0.12)]]), np.append(r, [0.17 * k] * 2)

    def solve(self, sk, times):
        k, out = float(sk.gpos["head"][1]) / 1.57, []
        for (L, off), t in zip(super().solve(sk, times), times):
            G, P = footwork.legs_only(sk, L, off)
            w = smooth(float(t), 0.62, 1.05) * smooth(-G["hips"][1, 1] + 0.75, 0.0, 0.35) * smooth(float(G["hips"][1, 2]), 0.45, 0.80)      # (he lies on his back)
            if w > 0.0:
                L = dict(L)
                for s in "LR":
                    f = f"foot_{s}"
                    ends = [G[f] @ v3(0, -float(sk.gpos[f][1]), z * k) for z in (footwork.HEEL - 0.03, footwork.TOE)] + [G[f] @ v3(0, -0.02 * k, (footwork.HEEL - 0.03) * k)]
                    low = P[f][1] + min(float(q[1]) for q in ends)
                    if low <= 0.012:
                        continue
                    knee = P[f"shin_{s}"] - 0.5 * (P[f"thigh_{s}"] + P[f])
                    footwork.bend(sk, L, G, P, s, P[f] - v3(0, (low - 0.012) * w, 0), G[f], normalize(knee * 0.3 + G["hips"][:, 2] * 0.25), 1.0)
            out.append((L, off))
        return out

    def _iron(self, palm, gp, first, times, k, sk):
        t = self.tool
        self.tool = Tool(t.head, t.size[[1, 0, 2]], t.end, t.thick, t.bite)
        try:
            return [(M @ rot_z(-math.pi / 2), at, held) for M, at, held in super()._iron(palm, gp, first @ rot_z(math.pi / 2), times, k, sk)]
        finally:
            self.tool = t


class LanceRise(HaftRise):
    """Getting up from a LanceFall."""

    slide, slid = (-0.62, 0.55), LanceFall.slip(9.0)

    def solve(self, sk, times):
        old, haft.HaftFall = haft.HaftFall, LanceFall
        try:
            return super().solve(sk, times)
        finally:
            haft.HaftFall = old


def beaten():
    """Struck, thrown down, up again, the end."""
    import moves_soldiers as R
    A = []
    for n, yaw, p in (("hit", 6.0, 0.9), ("hit2", -28.0, 1.05), ("hit_b", 180.0, 0.9), ("hit_l", 90.0, 0.9), ("hit_r", -90.0, 0.9)):
        a = basics.flinch(ST, n, 0.46, yaw, p, travel=(2.0, 16.0))
        a.__class__ = Haft
        A.append(a)
    a = LanceFall("knockdown", "knockdown", ST)
    a.tail, a.length = a.length - 0.90, 0.90
    A.append(a)
    A.append(LanceRise("getup", "knockdown", ST, [(0.46, R.SIT_UP), (0.90, R.SQUAT)], 1.35))
    A.append(LanceFall("death", "death_knees", ST, drop=0.62, length=3.0))
    return A


def idle():
    a = Haft("idle", 6.0, ST, loop=True)
    a.k(0.0, pose={})
    a.soft = False
    return basics.live(a, 6.0, breath=1.1, look=0.8, sway=0.9, grip=1.0)
