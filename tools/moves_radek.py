"""Radek Wolny's moves with the kennel chain (keyed as described in moves.py). Sixty years old and broad: he does not hurry, he puts his weight
into it. Hips and shoulders start the swing, the arm goes after them, and once five metres of chain are on their way he hangs back against
them. The padded left arm stays between him and whatever comes."""
import math

import numpy as np

import basics
import chain_anim
from gen_characters import LEGS_NEUTRAL, merge
from gen_radek import STANCE as S
from glb import Anim, align, normalize, v3
from moves import Fall, Gait, Move, Style, _pose, smooth

RADEK = Style(S, hold=None, follow=(0.55, 0.36), weight=1.0, lead=(0.050, 0.028))
MOUTH = (28, 0.15, 0.185)                   # two fingers at his lips


# --- his arms -------------------------------------------------------------------------------------------------------------------------

def elbow(n, sg):
    """Which way the elbow points when the hand lies in the direction n from the shoulder (both seen from the chest; sg: 1 left, -1 right): down
    when the hand is ahead, back when it hangs, ahead when it is overhead. Carried along from one direction to the next, so that it never
    jumps; the only place where it could is behind his back."""
    return align(normalize(v3(0.55 * sg, 0.0, 0.84)), n) @ v3(0.60 * sg, -1.0, 0.0)


def limb(sk, L, G, P, s, palm, pole=None):
    """Puts a palm somewhere. The elbow is a hinge (the upper arm rolls so that the forearm bends the way it can) and the fist goes on from the
    forearm, as it does when something heavy pulls at it."""
    ua, fa, hd = f"upperarm_{s}", f"forearm_{s}", f"hand_{s}"
    a0, f0 = sk.local(fa), sk.local(hd)
    la, lf = float(np.linalg.norm(a0)), float(np.linalg.norm(f0)) + sk.grip
    A, C = P[ua], G[sk.parent[ua]]
    d = palm - A
    far = float(np.linalg.norm(d))
    n = d / max(far, 1e-9)
    far = min(max(far, abs(la - lf) + 0.05), (la + lf) * 0.992)
    e = C @ (elbow(C.T @ n, 1.0 if s == "L" else -1.0) if pole is None else pole)
    e = normalize(e - n * float(e @ n))
    x = (la * la - lf * lf + far * far) / (2 * far)
    E = A + n * x + e * math.sqrt(max(la * la - x * x, 1e-8))
    u, v = normalize(E - A), normalize(A + n * far - E)
    bend = normalize(u * float(e @ u) - e)
    a, z = normalize(a0), v3(0, 0, 1)
    z = normalize(z - a * float(z @ a))
    Gu = np.column_stack([u, bend, np.cross(u, bend)]) @ np.column_stack([a, z, np.cross(a, z)]).T
    L[ua], L[fa], L[hd] = C.T @ Gu, Gu.T @ align(Gu @ normalize(f0), v) @ Gu, np.eye(3)


def chan(an, n, t, d=(0.0, 0.0, 0.0)):
    v = np.array(Anim.sample(an._tr[n], t) if n in an._tr else d, float)
    for c, fn in an.extra:
        if c == n:
            v = v + np.asarray(fn(t), float)
    return v


def arms(sk, frames, an):
    """Where his hands are, worked out once more with these arms (an.limbs, see glb._finish): the right one where the swing of the chain needs
    it, the left one where it is keyed, or on the chain beside the other (channel `on`)."""
    k = float(sk.gpos["head"][1]) / 1.57
    dt = an.length / (len(frames) - 1)
    way = led = None
    if getattr(an, "whip", None):
        way, led = chain_anim.way(an)
    own = chain_anim._of(an, "arm", (0.0,)) if getattr(an, "arm", None) else None
    out = []
    for i, (L, off) in enumerate(frames):
        t = i * dt
        L = dict(L)
        G, P = _pose(sk, L, off)
        palm, pull = P["weapon"].copy(), v3(0, -1, 0)
        w = min(1.0, max(0.0, led(t))) if led else 0.0
        if w > 0.0:
            y, p, _ = way(t + an.lag)
            pull = normalize(pull * (1.0 - w) + chain_anim.direction(y, p) * w + 1e-6)
            w = min(1.0, max(0.0, float(own(t)[0]))) if own else w
            if w > 0.0:
                palm = palm * (1.0 - w) + reach(an, t, k, P, G["chest"], y, p) * w
        rest = P["hand_L"] - G["hand_L"][:, 1] * sk.grip
        el = [chan(an, "el" + s, t) for s in "LR"]
        limb(sk, L, G, P, "R", palm, el[1] if float(np.abs(el[1]).max()) > 1e-3 else None)
        on = chan(an, "on", t)
        b = min(1.0, max(0.0, float(on[0])))
        if b > 0.0:                                          # it takes hold of the chain
            G2, P2 = _pose(sk, L, off)
            rest = rest * (1.0 - b) + (P2["hand_R"] - G2["hand_R"][:, 1] * sk.grip + pull * float(on[1]) * k) * b
        limb(sk, L, G, P, "L", rest, el[0] if float(np.abs(el[0]).max()) > 1e-3 else None)
        L["weapon"] = np.eye(3)
        out.append((L, off))
    return out


def reach(an, t, k, P, C, y, p):
    """Where the right hand has to be for a chain that swings in the direction y, p (degrees): that way from the chest, but no further round the
    body than an arm gets and never behind his back; or on a small circle over his head, well ahead of the chain (channel `aloft`)."""
    d = chain_anim.direction(y, p)
    low = max(0.0, math.cos(math.radians(p)))
    if low > 0.0:
        face = math.degrees(math.atan2(C[0, 2], C[2, 2]))
        r = (y - face + 180.0) % 360.0 - 180.0
        y = face + r + (min(chain_anim.ACROSS, max(-chain_anim.BACK, r)) - r) * min(1.0, low * 1.6 - 0.35 if low > 0.22 else 0.0)
    q = C.T @ (chain_anim.direction(y, p) * float(chan(an, "out", t, (chain_anim.R0,))[0]))
    s = chain_anim._step(0.16, -0.08, q[2]) * chain_anim._step(0.46, 0.26, q[1])
    q[0] += (min(q[0], -0.32) - q[0]) * s
    at = P["chest"] + C @ q * k
    a = min(1.0, max(0.0, float(chan(an, "aloft", t)[0])))
    if a > 0.0:
        c = chain_anim.direction(math.degrees(math.atan2(d[0], d[2])) + 55.0, 0.0)
        mid = 0.5 * (P["upperarm_L"] + P["upperarm_R"]) + C @ v3(-0.13, 0.0, 0.02) * k
        at = at * (1.0 - a) + (mid + v3(0, 0.50 * k, 0) + c * 0.13 * k) * a
    return at


class Swing(Move):
    """A Move whose right hand swings the long chain. Where the end of the chain is over time says swing() (whip, led, arm, lag, sag and coil as
    in chain_anim.py). The hand goes ahead of it (arms), and the body leans away from where it pulls. Two channels more:

        out     metres      how far the hand is from the chest while it swings the chain (chain_anim.R0 if not keyed)
        aloft   weight      1: the hand circles over his head instead"""

    def __init__(self, name, length, style=RADEK, **kw):
        super().__init__(name, length, style, **kw)
        self._grid = None

    def swing(self, path, led=None, lag=0.045, sag=0.03, arm=None, coil=None, back=1.0):
        """back: how much he hangs back against the pull."""
        self.whip, self.lag, self.sag, self.fps = path, lag, sag, 60
        for n, v in (("led", led), ("arm", arm), ("coil", coil)):
            if v is not None:
                setattr(self, n, v)
        self.extra += [("pel", lambda t: self._pull(t, 0, back)), ("hip", lambda t: self._pull(t, 1, back)), ("che", lambda t: self._pull(t, 2, back))]
        return self

    def _pull(self, t, what, back):
        """What the pull of the chain does to pelvis, hips and chest at t."""
        if self._grid is None or self._grid[0][-1] < self.length - 1e-6:
            way, led = chain_anim.way(self)
            T = np.linspace(0.0, self.length, max(3, int(self.length * 200)))
            q = np.array([way(min(x + self.lag, self.length)) for x in T])
            d = np.array([chain_anim.direction(*x[:2]) for x in q])
            v = np.linalg.norm(np.gradient(d, T, axis=0), axis=1)
            s = np.clip(v / 15.0, 0.0, 1.0) * np.clip(q[:, 2] / 5.0, 0.0, 1.0) * np.array([min(1.0, max(0.0, led(x))) for x in T])
            p = d * s[:, None]
            n = max(1, int(0.040 / (T[1] - T[0])))
            g = np.exp(-0.5 * (np.arange(-3 * n, 3 * n + 1) / n) ** 2)
            self._grid = T, np.stack([np.convolve(np.pad(p[:, c], 3 * n, mode="edge"), g / g.sum(), "valid") for c in range(3)], 1)
        T, p = self._grid
        x, y, z = (float(np.interp(t, T, p[:, c])) * back for c in range(3))
        if what == 0:
            return (-0.085 * x, -0.030 * math.hypot(x, z), -0.085 * z)
        turn = float(Anim.sample(self._tr["turn"], t)[0]) if "turn" in self._tr else 0.0
        h = math.radians(float(Anim.sample(self._tr["che" if what == 2 else "hip"], t)[0]) + turn)
        a = -(13.0 if what == 2 else 5.0)
        return (0.0, a * (x * math.sin(h) + z * math.cos(h)), a * (x * math.cos(h) - z * math.sin(h)))

    def _tracks(self, sk):
        tr = super()._tracks(sk)
        for n, v in (("aloft", 0.0), ("out", chain_anim.R0)):                     # what they are before the first key that names them
            if n in tr and tr[n][0][0] > 0.0:
                tr[n].insert(0, (0.0, (v, 0.0, 0.0), "smooth"))
        return tr


# --- his blows ------------------------------------------------------------------------------------------------------------------------

def attacks():
    A = []

    # 1  right to left at the height of a chest: he turns into it with his whole back
    a = Swing("atk1", 0.62, tail=0.42)
    a.k(0.085, "out", pel=(-0.09, -0.16, -0.13), hip=(-42, 3, -4), che=(-68, 6, -10), l=(14, 0.48, -0.06), out=0.52)
    a.k(0.175, "in", pel=(0.0, -0.23, 0.08), hip=(0, 8, 0), che=(-14, 14, 0), l=(40, 0.46, -0.10), out=0.62)
    a.k(0.24, "lin", pel=(0.05, -0.23, 0.15), hip=(28, 7, 3), che=(32, 10, 6), l=(96, 0.42, -0.16), out=0.66)
    a.k(0.34, "out", pel=(0.08, -0.19, 0.12), hip=(44, 4, 4), che=(64, 5, 9), l=(132, 0.40, -0.22), out=0.60, r=(40, 0.44, -0.30))
    a.k(0.62, pel=(0.05, -0.13, 0.06), hip=(22, 3, 2), che=(28, 6, 4), l=(80, 0.38, -0.24), r=(-62, 0.42, -0.42))
    a.k(1.04, pose=S)
    a.front = [(0.0, "="), (0.04, "R"), (0.70, "=")]
    a.stand = [(0.0, 0.60, 0.36), (0.70, 0.44, 0.30)]
    a.swing([(0.0, -50, -60, 0.9), (0.09, -132, -14, 2.6), (0.17, -84, -3, 4.5, "lin"), (0.24, 0, 0, 5.2, "lin"), (0.30, 78, -1, 4.9, "lin"), (0.40, 138, -12, 3.0, "out"), (0.52, 150, -34, 1.3, "smooth"),
             (0.62, 120, -50, 0.9)], [(0.0, 0.0), (0.07, 1.0), (0.42, 1.0), (0.58, 0.0)])
    a.hit(0.24)
    A.append(a)

    # 2  and back: the chain comes round from behind his left shoulder, the arm opens after the chest
    a = Swing("atk2", 0.60, tail=0.42)
    a.k(0.075, "out", pel=(0.09, -0.20, -0.02), hip=(46, 5, 4), che=(72, 8, 10), l=(136, 0.40, -0.26), out=0.58)
    a.k(0.165, "in", pel=(0.02, -0.23, 0.12), hip=(10, 7, 0), che=(20, 12, 0), l=(104, 0.40, -0.20), out=0.62)
    a.k(0.23, "lin", pel=(-0.04, -0.21, 0.16), hip=(-22, 6, -3), che=(-26, 8, -6), l=(52, 0.44, -0.12), out=0.66)
    a.k(0.33, "out", pel=(-0.08, -0.17, 0.12), hip=(-42, 3, -4), che=(-62, 3, -9), l=(16, 0.48, -0.08), out=0.62, r=(-118, 0.48, -0.24))
    a.k(0.60, pel=(-0.05, -0.12, 0.06), hip=(-28, 2, -2), che=(-42, 5, -4), l=(8, 0.50, -0.12), r=(-110, 0.46, -0.40))
    a.k(1.02, pose=S)
    a.front = [(0.0, "="), (0.03, "L")]
    a.stand = [(0.0, 0.62, 0.36), (0.68, 0.44, 0.30)]
    a.swing([(0.0, 118, -9, 3.5), (0.09, 128, -10, 2.8), (0.16, 84, -2, 4.5, "lin"), (0.23, 0, 1, 5.2, "lin"), (0.29, -78, 0, 4.9, "lin"), (0.39, -138, -12, 3.0, "out"), (0.50, -146, -36, 1.3),
             (0.60, -110, -60, 0.9)], [(0.0, 1.0), (0.41, 1.0), (0.56, 0.0)])
    a.hit(0.23)
    A.append(a)

    # 3  over his shoulder and down: he bends back like a tree, then all of him goes after it
    a = Swing("atk3", 0.72, tail=0.42)
    a.k(0.11, "out", pel=(-0.06, -0.16, -0.18), hip=(-34, -4, -3), che=(-52, -10, -8), l=(6, 0.52, 0.06), out=0.56)
    a.k(0.215, "smooth", pel=(-0.02, -0.02, -0.02), hip=(-18, -12, -2), che=(-26, -24, -4), l=(6, 0.54, 0.12), look=(0, 6), out=0.56)
    a.k(0.32, "in", pel=(0.02, -0.33, 0.24), hip=(14, 18, 2), che=(20, 42, 4), l=(120, 0.38, -0.28), look=(0, 4), out=0.66)
    a.k(0.42, "out", pel=(0.02, -0.37, 0.25), hip=(16, 20, 2), che=(24, 45, 4), l=(126, 0.38, -0.32), look=(0, 4), out=0.62, r=(-6, 0.50, -0.40))
    a.k(0.72, pel=(0.0, -0.22, 0.12), hip=(2, 10, 0), che=(2, 24, 0), l=(70, 0.40, -0.30), look=(0, 0), r=(-60, 0.46, -0.46))
    a.k(1.14, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.62, 0.32), (0.22, 0.98, 0.36), (0.80, 0.44, 0.30)]
    a.swing([(0.0, 58, 189, 3.4), (0.10, -10, 205, 2.8), (0.19, -14, 128, 4.2, "lin"), (0.255, -8, 58, 5.1, "lin"), (0.32, 0, -9, 5.3, "lin"), (0.42, 0, -13, 5.0, "out"), (0.55, -10, -34, 2.2), (0.72, -20, -84, 0.9)],
            [(0.0, 1.0), (0.50, 1.0), (0.66, 0.0)], back=0.6)
    a.hit(0.32)
    A.append(a)

    # 4  low round his ankles and theirs, once all the way round, sitting back against the weight
    a = Swing("atk4", 0.92, tail=0.42)
    a.k(0.11, "out", pel=(-0.06, -0.28, -0.06), hip=(-46, 10, -4), che=(-72, 22, -10), l=(10, 0.50, -0.14), out=0.58, turn=0)
    a.k(0.24, "in", pel=(0.0, -0.36, 0.02), hip=(-6, 12, 0), che=(-10, 22, 2), l=(66, 0.52, -0.02), out=0.64, turn=44, look=(0, 6))
    a.k(0.37, "lin", pel=(0.0, -0.36, 0.02), hip=(4, 11, 2), che=(2, 20, 4), l=(96, 0.56, 0.06), out=0.66, turn=150, look=(0, 6))
    a.k(0.55, "lin", pel=(0.0, -0.32, 0.02), hip=(2, 9, 2), che=(0, 17, 4), l=(100, 0.54, 0.02), out=0.66, turn=312, look=(0, 4))
    a.k(0.68, "out", pel=(0.0, -0.22, 0.03), hip=(-6, 5, 0), che=(-8, 11, 0), l=(56, 0.44, -0.12), out=0.58, turn=360, look=(0, 0), r=(-64, 0.48, -0.36))
    a.k(0.92, pel=(0.0, -0.14, 0.02), hip=(-14, 3, 0), che=(-20, 9, 0), l=(24, 0.48, -0.16), r=(-90, 0.46, -0.42), turn=360)
    a.k(1.34, pose=S)
    a.stand = [(0.0, 0.62, 0.44), (0.62, 0.56, 0.38), (1.0, 0.44, 0.30)]
    a.swing([(0.0, -4, -13, 4.8), (0.11, -128, -18, 3.2), (0.24, -60, -9, 5.0, "lin"), (0.36, 60, -9, 5.4, "lin"), (0.54, 240, -9, 5.4, "lin"), (0.64, 316, -13, 4.2, "out"), (0.76, 336, -34, 1.6), (0.92, 330, -70, 0.9)],
            [(0.0, 1.0), (0.68, 1.0), (0.84, 0.0)], lag=0.040, back=1.2)
    a.hit(0.36)
    A.append(a)

    # 5  a cross: from the right shoulder to the left foot, and the other way, a step with each
    a = Swing("atk5", 1.00, tail=0.42)
    a.k(0.10, "out", pel=(-0.08, -0.10, -0.12), hip=(-38, -2, -3), che=(-60, -10, -9), l=(8, 0.52, 0.02), out=0.56)
    a.k(0.27, "in", pel=(0.05, -0.27, 0.16), hip=(24, 12, 3), che=(26, 26, 6), l=(100, 0.42, -0.16), out=0.66)
    a.k(0.39, "out", pel=(0.08, -0.17, 0.08), hip=(44, 0, 4), che=(66, -6, 11), l=(134, 0.40, -0.18), out=0.58)
    a.k(0.55, "in", pel=(-0.04, -0.29, 0.18), hip=(-20, 13, -3), che=(-24, 28, -6), l=(56, 0.44, -0.14), out=0.66)
    a.k(0.66, "out", pel=(-0.07, -0.24, 0.16), hip=(-40, 9, -4), che=(-58, 18, -9), l=(18, 0.50, -0.10), out=0.60, r=(-112, 0.48, -0.34))
    a.k(1.00, pel=(-0.04, -0.14, 0.07), hip=(-26, 4, -2), che=(-38, 9, -3), l=(8, 0.50, -0.14), r=(-104, 0.46, -0.44))
    a.k(1.42, pose=S)
    a.front = [(0.0, "="), (0.08, "R"), (0.36, "L")]
    a.stand = [(0.0, 0.66, 0.36), (0.36, 0.76, 0.36), (1.06, 0.44, 0.30)]
    a.swing([(0.0, -70, -11, 4.4), (0.11, -128, 34, 3.2), (0.19, -72, 40, 4.6, "lin"), (0.27, 0, 0, 5.2, "lin"), (0.33, 62, -14, 4.8, "lin"), (0.40, 128, 8, 3.6, "lin"), (0.47, 74, 40, 4.4, "lin"), (0.55, 0, 0, 5.2, "lin"),
             (0.61, -66, -14, 4.8, "lin"), (0.71, -134, -14, 2.8, "out"), (0.84, -146, -40, 1.2), (1.0, -110, -70, 0.9)], [(0.0, 1.0), (0.74, 1.0), (0.92, 0.0)])
    a.hit(0.27, 0.55)
    A.append(a)

    # 6  the padded arm into somebody's face, his shoulder behind it; then the chain for those behind them
    a = Swing("atk6", 1.06, tail=0.42)
    a.k(0.095, "out", pel=(0.05, -0.16, -0.12), hip=(22, 4, 2), che=(44, 4, 6), l=(76, 0.30, -0.06), elL=(1.0, -0.2, -0.6), r=(-60, 0.40, -0.34))
    a.k(0.205, "in", pel=(0.0, -0.26, 0.14), hip=(-24, 14, -2), che=(-34, 24, -6), l=(-22, 0.40, 0.09), elL=(0.8, -0.1, 0.6), r=(-122, 0.44, -0.36), look=(0, -2))
    a.k(0.30, "out", pel=(-0.02, -0.28, 0.18), hip=(-30, 14, -3), che=(-44, 22, -7), l=(-30, 0.40, 0.08), elL=(0.8, -0.1, 0.6), r=(-130, 0.46, -0.34), out=0.50)
    a.k(0.45, "smooth", pel=(-0.09, -0.20, 0.06), hip=(-46, 5, -4), che=(-72, 8, -10), l=(6, 0.50, -0.06), elL=(0.75, -0.8, -0.3), out=0.54)
    a.k(0.57, "in", pel=(0.0, -0.26, 0.14), hip=(0, 9, 0), che=(-10, 15, 0), l=(44, 0.46, -0.10), out=0.64)
    a.k(0.64, "lin", pel=(0.05, -0.26, 0.18), hip=(30, 8, 3), che=(36, 12, 7), l=(100, 0.42, -0.16), out=0.67)
    a.k(0.75, "out", pel=(0.09, -0.21, 0.15), hip=(46, 5, 5), che=(68, 6, 11), l=(134, 0.40, -0.22), out=0.60, r=(44, 0.44, -0.30))
    a.k(1.06, pel=(0.05, -0.14, 0.07), hip=(22, 3, 2), che=(28, 6, 4), l=(80, 0.38, -0.24), r=(-62, 0.42, -0.42))
    a.k(1.48, pose=S)
    a.stand = [(0.0, 0.62, 0.32)]
    a.steps = [("R", 0.02, 0.215, -0.16, 0.34, 6.0, 0.10), ("L", 0.19, 0.37, 0.20, -0.36, 34.0, 0.05), ("R", 1.12, 1.25, -0.18, -0.21, -36.0, 0.05), ("L", 1.25, 1.39, 0.17, 0.21, 6.0, 0.05)]
    a.swing([(0.0, -132, -15, 2.8), (0.12, -112, -50, 1.3), (0.28, -100, -70, 0.9), (0.42, -146, -12, 2.8), (0.55, -90, 4, 4.9, "lin"), (0.64, 0, 1, 5.4, "lin"), (0.71, 84, -1, 5.0, "lin"), (0.82, 144, -14, 2.8, "out"), (0.94, 150, -40, 1.2),
             (1.06, 120, -60, 0.9)], [(0.0, 1.0), (0.14, 0.0), (0.27, 0.0), (0.38, 1.0), (0.84, 1.0), (1.01, 0.0)])
    a.hit(0.22, 0.64)
    A.append(a)

    # 7  Come to Heel: twice round over his head, his hips going against it, then both hands bring all of it down on the stones
    a = Swing("atk7", 1.36, tail=0.45)
    a.k(0.09, "smooth", pel=(0.05, -0.12, -0.04), hip=(14, 0, 2), che=(16, -4, 4), l=(70, 0.54, 0.02), look=(0, -4), aloft=1)
    a.k(0.28, "smooth", pel=(0.0, -0.10, 0.0), hip=(-10, 0, 0), che=(-10, -6, 0), l=(74, 0.58, 0.02), look=(0, -4), aloft=1)
    a.k(0.50, "smooth", pel=(0.0, -0.08, 0.0), hip=(-10, -2, 0), che=(-12, -8, 0), l=(70, 0.58, 0.06), look=(0, -4), aloft=1)
    a.k(0.66, "smooth", pel=(-0.02, 0.02, -0.08), hip=(-14, -10, 0), che=(-20, -26, -3), l=(12, 0.24, 0.50), look=(0, 8), aloft=1, on=(0, 0.10))
    a.k(0.80, "in", pel=(0.0, -0.42, 0.24), hip=(4, 22, 0), che=(8, 50, 2), l=(6, 0.50, -0.30), look=(0, 6), aloft=0, on=(1, 0.10), out=0.66)
    a.k(0.88, "out", pel=(0.0, -0.46, 0.24), hip=(4, 24, 0), che=(8, 53, 2), look=(0, 6), aloft=0, on=(1, 0.10), out=0.62, r=(-6, 0.50, -0.42))
    a.k(1.06, pel=(0.0, -0.42, 0.21), hip=(4, 22, 0), che=(6, 46, 2), look=(0, 4), on=(1, 0.10), r=(-8, 0.50, -0.44))
    a.k(1.36, pel=(0.0, -0.24, 0.10), hip=(-4, 11, 0), che=(-6, 24, 0), l=(20, 0.42, -0.32), look=(0, 0), on=(0, 0.10), r=(-62, 0.46, -0.46))
    a.k(1.81, pose=S)
    a.front = [(0.0, "="), (0.60, "L")]
    a.stand = [(0.0, 0.36, 0.44), (0.62, 0.98, 0.40), (1.42, 0.44, 0.30)]
    a.swing([(0.0, 140, -13, 3.0), (0.09, 150, 6, 2.6), (0.18, 236, 24, 3.1), (0.28, 360, 30, 3.8, "lin"), (0.46, 720, 32, 4.5, "lin"), (0.55, 900, 36, 4.8, "lin"), (0.5501, 720, 144, 4.8, "lin"), (0.66, 720, 104, 5.0, "lin"), (0.74, 720, 48, 5.2, "lin"),
             (0.80, 720, -8, 5.4, "lin"), (0.96, 720, -12, 5.1, "out"), (1.12, 710, -34, 2.2), (1.36, 700, -84, 0.9)], [(0.0, 1.0), (1.06, 1.0), (1.26, 0.0)], back=1.8)
    a.hit(0.80)
    A.append(a)

    # Rising Lash: from the ground up under their chins, out of the knees
    a = Swing("charge1", 0.94, tail=0.45)
    a.k(0.13, "out", pel=(-0.08, -0.38, -0.12), hip=(-34, 14, -4), che=(-56, 34, -10), l=(8, 0.50, -0.10), out=0.60, look=(0, -4))
    a.k(0.24, "in", pel=(-0.02, -0.34, 0.08), hip=(-14, 14, 0), che=(-22, 28, -2), l=(24, 0.48, -0.10), out=0.62, look=(0, -6))
    a.k(0.33, "lin", pel=(0.02, -0.04, 0.18), hip=(16, -4, 2), che=(20, -4, 5), l=(104, 0.42, -0.22), out=0.66, look=(0, -10))
    a.k(0.45, "out", pel=(0.03, 0.05, 0.16), hip=(24, -12, 2), che=(32, -26, 6), l=(118, 0.46, -0.28), out=0.62, look=(0, -20), r=(-30, 0.22, 0.50))
    a.k(0.66, pel=(0.02, -0.03, 0.12), hip=(14, -6, 1), che=(18, -12, 3), l=(90, 0.42, -0.28), look=(0, -10), r=(-54, 0.42, 0.14))
    a.k(0.94, pel=(0.0, -0.09, 0.05), hip=(-6, 0, 0), che=(-10, 3, 0), l=(34, 0.46, -0.20), look=(0, 0), r=(-90, 0.44, -0.36))
    a.k(1.39, pose=S)
    a.front = [(0.0, "L"), (0.20, "R"), (1.0, "=")]
    a.stand = [(0.0, 0.70, 0.36), (0.26, 0.56, 0.32), (1.0, 0.44, 0.30)]
    a.swing([(0.0, -22, -86, 0.9), (0.12, -28, -158, 2.3), (0.20, -20, -98, 1.15, "lin"), (0.26, -12, -26, 3.8, "lin"), (0.33, -4, 20, 5.3, "lin"), (0.40, 0, 66, 5.2, "lin"), (0.50, 0, 100, 4.4, "out"), (0.68, -10, 128, 2.2), (0.94, -20, 150, 1.0)],
            [(0.0, 0.0), (0.09, 1.0), (0.56, 1.0), (0.78, 0.0)], arm=[(0.0, 0.0), (0.09, 1.0), (0.40, 1.0), (0.52, 0.0)])
    a.hit(0.33)
    A.append(a)

    # "Nine, hold!": the chain cracks on the stones beside him, the padded arm goes out and down: there, and stay
    a = Swing("charge2", 1.10, tail=0.45)
    a.k(0.13, "out", pel=(-0.05, -0.10, -0.12), hip=(-30, -2, -2), che=(-44, -6, -6), l=(0, 0.38, 0.02), out=0.54, look=(0, -4))
    a.k(0.255, "smooth", pel=(-0.02, -0.04, -0.05), hip=(-22, -8, -2), che=(-30, -18, -4), l=(4, 0.36, 0.08), out=0.56, look=(0, 0))
    a.k(0.36, "in", pel=(0.02, -0.28, 0.20), hip=(6, 14, 1), che=(10, 32, 3), l=(6, 0.62, -0.20), out=0.64, look=(0, 0), r=(-46, 0.50, -0.36))
    a.k(0.46, "out", pel=(0.02, -0.30, 0.21), hip=(8, 15, 1), che=(12, 33, 3), l=(6, 0.60, -0.27), out=0.60, look=(0, 0), r=(-48, 0.50, -0.40))
    a.k(0.74, pel=(0.02, -0.28, 0.19), hip=(8, 14, 1), che=(12, 30, 3), l=(6, 0.60, -0.26), look=(0, 0), r=(-56, 0.48, -0.44))
    a.k(1.10, pel=(0.0, -0.15, 0.08), hip=(-6, 5, 0), che=(-8, 13, 0), l=(6, 0.52, -0.20), look=(0, 0), r=(-90, 0.46, -0.44))
    a.k(1.55, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.44, 0.30), (0.24, 0.92, 0.34), (1.16, 0.44, 0.30)]
    a.swing([(0.0, -34, 268, 0.9), (0.12, -38, 200, 2.2), (0.22, -40, 122, 3.6, "lin"), (0.30, -36, 46, 4.2, "lin"), (0.36, -30, -14, 4.2, "lin"), (0.48, -30, -17, 3.9, "out"), (0.66, -36, -40, 1.6), (0.92, -40, -84, 0.9)],
            [(0.0, 0.0), (0.10, 1.0), (0.58, 1.0), (0.80, 0.0)], back=0.5)
    a.hit(0.36)
    A.append(a)

    # Chain Sweep: all of it, and three times round; he hangs in it like a hammer thrower
    a = Swing("charge3", 1.50, tail=0.45)
    a.k(0.15, "out", pel=(-0.07, -0.22, -0.06), hip=(-46, 5, -4), che=(-76, 12, -10), l=(6, 0.50, -0.06), out=0.58, turn=0)
    a.k(0.33, "in", pel=(0.0, -0.24, 0.0), hip=(-4, 5, 0), che=(-6, 9, 0), l=(60, 0.54, 0.02), out=0.66, turn=52)
    a.k(0.60, "lin", pel=(0.0, -0.20, 0.0), hip=(4, 3, 0), che=(4, 5, 0), l=(92, 0.58, 0.08), out=0.68, turn=400)
    a.k(0.92, "lin", pel=(0.0, -0.22, 0.0), hip=(2, 4, 0), che=(2, 6, 0), l=(94, 0.58, 0.06), out=0.68, turn=812)
    a.k(1.16, "out", pel=(0.02, -0.24, 0.0), hip=(4, 6, 2), che=(8, 12, 4), l=(84, 0.48, -0.10), out=0.60, turn=1072, r=(-50, 0.48, -0.36))
    a.k(1.50, pel=(0.0, -0.13, 0.0), hip=(-12, 3, 0), che=(-18, 8, 0), l=(24, 0.46, -0.18), r=(-92, 0.46, -0.44), turn=1080)
    a.k(1.95, pose=S)
    a.stand = [(0.0, 0.52, 0.42), (1.0, 0.44, 0.60), (1.56, 0.44, 0.30)]
    a.swing([(0.0, -60, -60, 0.9), (0.14, -140, -20, 2.8), (0.34, 0, -4, 5.2, "in"), (0.90, 720, -2, 5.4, "lin"), (1.00, 850, -2, 5.2, "lin"), (1.14, 990, -14, 3.0, "out"), (1.30, 1060, -45, 1.1),
             (1.50, 1064, -60, 0.9)], [(0.0, 0.0), (0.10, 1.0), (1.16, 1.0), (1.38, 0.0)], lag=0.040, back=1.35)
    a.hit(0.34, 0.62, 0.90)
    A.append(a)

    # Hailstorm: cross after cross, faster than anyone can look; hips and shoulders do it, and a short step with every other one
    a = Swing("charge4", 1.86, tail=0.45)
    T0, DT, N = 0.32, 0.165, 7
    a.k(0.13, "out", pel=(-0.07, -0.13, -0.12), hip=(-38, 0, -3), che=(-60, -6, -9), l=(8, 0.52, 0.0), out=0.56)
    path = [(0.0, -40, -70, 0.9), (0.13, -132, 30, 2.4)]
    for i in range(N):
        t, q = T0 + DT * i, 1 if i % 2 == 0 else -1
        last = i == N - 1
        path += [(t - 0.045, -q * 52, 38, 4.6, "lin"), (t, 0, 1 - (i % 3), 5.2, "lin"), (t + 0.035, q * 52, -15, 4.7, "lin"), (t + 0.075, q * 124, 4, 3.4, "lin")]
        z = 0.05 + 0.018 * i
        a.k(t - 0.005, "in" if i == 0 else "smooth", pel=(q * 0.02, -0.23 - 0.04 * last, z + 0.04), hip=(q * 14, 10, q * 2), che=(q * 16, 21 + 5 * last, q * 5), l=(62 + q * 30, 0.44, -0.14), out=0.66)
        a.k(t + 0.072, "smooth", pel=(q * 0.06, -0.17 - 0.05 * last, z), hip=(q * 32, 4, q * 3), che=(q * 50, 4 + 6 * last, q * 9), l=(62 + q * 58, 0.44, -0.16), out=0.58)
    e = T0 + DT * (N - 1)
    path += [(e + 0.17, 146, -18, 2.0, "out"), (e + 0.30, 140, -48, 1.0), (1.86, 110, -70, 0.9)]
    a.k(e + 0.15, "out", pel=(0.09, -0.21, 0.14), hip=(44, 6, 5), che=(66, 10, 11), l=(132, 0.40, -0.22), out=0.58, r=(44, 0.44, -0.30))
    a.k(1.86, pel=(0.05, -0.13, 0.06), hip=(16, 3, 2), che=(20, 6, 3), l=(72, 0.38, -0.24), r=(-66, 0.42, -0.42))
    a.k(2.31, pose=S)
    a.front = [(0.0, "="), (0.22, "R"), (0.44, "L"), (0.78, "R"), (1.10, "L"), (1.26, "R"), (1.92, "=")]
    a.stand = [(0.0, 0.54, 0.38), (1.24, 0.74, 0.40), (1.92, 0.44, 0.30)]
    a.swing(path, [(0.0, 0.0), (0.10, 1.0), (e + 0.19, 1.0), (e + 0.36, 0.0)], lag=0.030)
    a.hit(*[round(T0 + DT * i, 3) for i in range(N)])
    A.append(a)

    # Fetch: two fingers at his lips, a whistle, and the arm sends her off, from the hip and with all of him behind it
    a = Move("charge5", 1.16, RADEK, tail=0.45)
    a.k(0.15, "out", pel=(-0.01, -0.04, -0.05), hip=(-16, -2, 0), che=(-20, -6, 0), l=MOUTH, look=(0, -5), r=(-100, 0.46, -0.44))
    a.k(0.27, pel=(-0.01, -0.03, -0.06), hip=(-16, -3, 0), che=(-20, -10, 0), l=MOUTH, look=(0, -10), r=(-100, 0.46, -0.44))
    a.k(0.325, "smooth", pel=(-0.02, -0.07, -0.09), hip=(-12, 0, 0), che=(-6, -2, 2), l=(66, 0.46, -0.04), look=(0, -4), r=(-98, 0.46, -0.43))
    a.k(0.39, "smooth", pel=(-0.02, -0.16, -0.10), hip=(-4, 4, 0), che=(12, 9, 4), l=(100, 0.46, -0.40), look=(0, 0), r=(-96, 0.46, -0.42))
    a.k(0.47, "in", pel=(0.03, -0.28, 0.20), hip=(12, 14, 1), che=(12, 32, 3), l=(24, 0.54, -0.52), look=(0, 0), r=(-104, 0.48, -0.34))
    a.k(0.58, "out", pel=(0.03, -0.29, 0.22), hip=(8, 14, 1), che=(2, 32, 2), l=(-2, 0.55, -0.40), look=(0, 0), r=(-108, 0.48, -0.34))
    a.k(0.82, pel=(0.03, -0.26, 0.19), hip=(9, 12, 1), che=(4, 27, 2), l=(2, 0.53, -0.41), look=(0, 0), r=(-106, 0.48, -0.36))
    a.k(1.16, pel=(0.0, -0.13, 0.08), hip=(-8, 4, 0), che=(-10, 11, 0), l=(4, 0.51, -0.20), look=(0, 0), r=(-100, 0.48, -0.42))
    a.k(1.61, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.34, 0.30), (0.36, 0.92, 0.32), (1.22, 0.44, 0.30)]
    a.hit(0.45)
    A.append(a)

    # Leash: the collar flies out and closes; both hands haul it in, all his weight behind his heels; and the padded arm waits for them
    a = Swing("charge6", 1.62, tail=0.45)
    a.k(0.13, "out", pel=(-0.08, -0.14, -0.15), hip=(-42, 0, -4), che=(-68, -4, -10), l=(6, 0.52, 0.0), out=0.56)
    a.k(0.31, "in", pel=(0.03, -0.26, 0.22), hip=(20, 12, 2), che=(26, 24, 5), l=(98, 0.42, -0.18), out=0.68)
    a.k(0.41, "smooth", pel=(0.0, -0.24, 0.10), hip=(-4, 5, 0), che=(-8, 8, 0), l=(8, 0.60, -0.14), on=(0.7, 0.30), out=0.60, r=(-14, 0.52, -0.18))
    a.k(0.61, "out", pel=(-0.04, -0.37, -0.32), hip=(-40, -18, -5), che=(-62, -34, -12), on=(1, 0.24), l=(-20, 0.42, -0.20), r=(-84, 0.36, -0.30), look=(0, 6))
    a.k(0.73, "smooth", pel=(0.05, -0.24, -0.14), hip=(18, 0, 2), che=(42, -4, 6), on=(0, 0.30), l=(84, 0.34, -0.06), elL=(1.0, -0.2, -0.6), r=(-66, 0.42, -0.36), look=(0, 0))
    a.k(0.86, "in", pel=(0.0, -0.31, 0.28), hip=(-28, 14, -2), che=(-40, 26, -7), l=(-24, 0.42, 0.08), elL=(0.8, -0.1, 0.6), r=(-126, 0.46, -0.34), look=(0, -2))
    a.k(0.95, "out", pel=(-0.02, -0.33, 0.30), hip=(-34, 14, -3), che=(-52, 24, -8), l=(-34, 0.42, 0.06), elL=(0.8, -0.1, 0.6), r=(-134, 0.46, -0.32), look=(0, 0))
    a.k(1.20, pel=(-0.02, -0.28, 0.24), hip=(-30, 11, -2), che=(-46, 20, -6), l=(-24, 0.42, 0.02), elL=(0.8, -0.3, 0.4), r=(-128, 0.46, -0.36), look=(0, 0))
    a.k(1.62, pel=(0.0, -0.14, 0.08), hip=(-22, 4, 0), che=(-32, 10, 0), l=(0, 0.50, -0.10), elL=(0.75, -0.8, -0.3), r=(-106, 0.46, -0.43), look=(0, 0))
    a.k(2.07, pose=S)
    a.stand = [(0.0, 0.50, 0.34)]
    a.steps = [("L", 0.15, 0.30, 0.15, 0.40, 8.0, 0.07), ("L", 1.62, 1.78, 0.16, 0.18, 6.0, 0.05), ("R", 1.80, 1.95, -0.18, -0.20, -36.0, 0.05)]
    a.swing([(0.0, -30, -70, 0.9), (0.13, -150, 16, 2.4), (0.22, -70, 14, 3.8, "lin"), (0.31, 0, 1, 5.5, "lin"), (0.42, 0, -3, 5.4, "smooth"), (0.60, -6, -8, 2.0, "in"), (0.72, -20, -30, 1.3), (1.0, -40, -60, 0.9)],
            [(0.0, 0.0), (0.10, 1.0), (0.62, 1.0), (0.80, 0.0)], arm=[(0.0, 0.0), (0.10, 1.0), (0.36, 1.0), (0.46, 0.0)])
    a.hit(0.31, 0.86)
    A.append(a)

    # Full Length: twice round at his side, a leap, and all five metres of it on the ground
    a = Swing("charge7", 1.96, tail=0.50)
    a.travel = lambda t: (0.0, 4.5 * min(0.24, max(0.0, t - 0.74)))
    a.k(0.14, "out", pel=(-0.07, -0.16, -0.10), hip=(-36, 3, -3), che=(-56, 8, -8), l=(6, 0.52, -0.04), out=0.56)
    for i in range(2):                                    # the shoulder rolls with it, the knees give each time it passes below
        t = 0.21 + 0.27 * i
        a.k(t, "smooth", pel=(-0.05, -0.24 - 0.02 * i, -0.02), hip=(-26, 7, -2), che=(-40, 17, -5), l=(6, 0.52, -0.08), out=0.58)
        a.k(t + 0.135, "smooth", pel=(-0.05, -0.10 - 0.02 * i, -0.05), hip=(-28, -4, -2), che=(-44, -9, -6), l=(4, 0.52, 0.0), out=0.60)
    a.k(0.74, "smooth", pel=(-0.02, -0.38, -0.02), hip=(-20, 15, -2), che=(-30, 32, -4), l=(10, 0.46, -0.20), out=0.60, look=(0, -6))
    a.k(0.87, "out", pel=(0.0, 0.46, 0.06), hip=(-8, -14, 0), che=(-14, -30, -2), l=(20, 0.26, 0.48), look=(0, 14), r=(-24, 0.14, 0.50),
        legs={"thigh_L": (-40, 0, 9), "shin_L": (76, 0, 0), "foot_L": (26, 0, 0), "thigh_R": (14, 0, -9), "shin_R": (84, 0, 0), "foot_R": (34, 0, 0)})
    a.k(1.00, "in", pel=(0.0, -0.46, 0.26), hip=(4, 26, 0), che=(6, 56, 2), l=(4, 0.52, -0.30), look=(0, 8), on=(1, 0.10), r=(-6, 0.54, -0.34), out=0.66)
    a.k(1.09, "out", pel=(0.0, -0.51, 0.26), hip=(4, 28, 0), che=(6, 60, 2), look=(0, 8), on=(1, 0.10), r=(-6, 0.50, -0.42))
    a.k(1.34, pel=(0.0, -0.47, 0.23), hip=(4, 26, 0), che=(5, 52, 2), look=(0, 5), on=(1, 0.10), r=(-8, 0.50, -0.44))
    a.k(1.60, pel=(0.0, -0.33, 0.14), hip=(-2, 16, 0), che=(-4, 33, 0), l=(16, 0.44, -0.34), look=(0, 0), on=(0, 0.10), r=(-50, 0.48, -0.46))
    a.k(1.96, pel=(0.0, -0.18, 0.06), hip=(-10, 7, 0), che=(-14, 16, 0), l=(10, 0.48, -0.24), look=(0, 0), on=(0, 0.10), r=(-86, 0.46, -0.45))
    a.k(2.46, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.52, 0.38), (0.90, 1.0, 0.44), (2.02, 0.44, 0.30)]
    path = [(0.0, -24, -86, 0.9), (0.13, -28, -160, 2.2)]
    for i in range(2):                                    # up past his front, over him, down behind him
        t = 0.21 + 0.27 * i
        path += [(t, -26, -90 + 360 * i, 1.15, "lin"), (t + 0.065, -26, 360 * i, 4.2 + 0.4 * i, "lin"), (t + 0.135, -24, 90 + 360 * i, 4.8, "lin"), (t + 0.205, -26, 180 + 360 * i, 3.4, "lin")]
    path += [(0.75, -24, 630, 1.15, "lin"), (0.80, -18, 700, 3.4, "lin"), (0.86, -10, 800, 4.6, "lin")]
    back = [(0.8601, -10, 80, 4.6, "lin"), (0.94, -4, 44, 5.3, "lin"), (1.00, 0, -6, 5.5, "lin"), (1.26, 0, -9, 5.4, "out"), (1.50, -10, -30, 2.4), (1.80, -20, -84, 0.9)]
    a.swing(path + back, [(0.0, 0.0), (0.10, 1.0), (1.40, 1.0), (1.70, 0.0)], lag=0.036, arm=[(0.0, 0.0), (0.10, 1.0), (0.74, 1.0), (0.84, 0.0), (1.96, 0.0)], back=0.8)
    a.hit(1.00)
    A.append(a)

    # The Pack: a long whistle, and they come; he stands in the middle of them and whirls the chain, and brings it down
    a = Swing("musou", 3.20, tail=0.50)
    a.k(0.17, "out", pel=(0.0, -0.03, -0.04), hip=(-10, -3, 0), che=(-14, -10, 0), l=MOUTH, look=(0, -8), r=(-100, 0.46, -0.44))
    a.k(0.32, pel=(0.0, -0.03, -0.04), hip=(-10, -3, 0), che=(-14, -13, 0), l=MOUTH, look=(0, -12), r=(-100, 0.46, -0.44))
    a.k(0.47, pel=(0.0, -0.01, -0.06), hip=(-8, -7, 0), che=(-10, -21, 0), l=(26, 0.15, 0.195), look=(0, -22), r=(-102, 0.46, -0.42))
    a.k(0.61, "smooth", pel=(0.03, -0.14, -0.04), hip=(-20, 1, -2), che=(-28, 0, -4), l=(66, 0.52, -0.02), look=(0, -2), aloft=0.6, r=(-120, 0.40, 0.10))
    a.k(0.80, "smooth", pel=(0.0, -0.15, 0.0), hip=(-10, 0, 0), che=(-12, -5, 0), l=(76, 0.58, 0.0), look=(0, -4), aloft=1, r=(-60, 0.16, 0.46))
    a.k(1.40, "smooth", pel=(0.0, -0.12, 0.0), hip=(-10, -1, 0), che=(-12, -7, 0), l=(80, 0.60, 0.06), look=(0, -5), aloft=1, r=(-60, 0.16, 0.46))
    a.k(1.98, "smooth", pel=(0.0, -0.17, 0.0), hip=(-12, 1, 0), che=(-14, -4, 0), l=(70, 0.58, 0.02), look=(0, -4), aloft=1, r=(-60, 0.16, 0.46))
    a.k(2.09, "smooth", pel=(0.0, -0.40, -0.02), hip=(-14, 14, 0), che=(-20, 26, -2), l=(40, 0.46, -0.06), look=(0, -10), aloft=1, r=(-40, 0.16, 0.48))
    a.k(2.24, "out", pel=(0.0, 0.46, 0.05), hip=(-8, -15, 0), che=(-12, -31, -2), l=(20, 0.26, 0.48), look=(0, 14), aloft=0, r=(-24, 0.14, 0.50),
        legs={"thigh_L": (-40, 0, 9), "shin_L": (76, 0, 0), "foot_L": (26, 0, 0), "thigh_R": (14, 0, -9), "shin_R": (84, 0, 0), "foot_R": (34, 0, 0)})
    a.k(2.40, "in", pel=(0.0, -0.47, 0.26), hip=(4, 26, 0), che=(6, 57, 2), l=(4, 0.52, -0.30), look=(0, 8), on=(1, 0.10), r=(-6, 0.54, -0.34), aloft=0)
    a.k(2.49, "out", pel=(0.0, -0.52, 0.26), hip=(4, 28, 0), che=(6, 61, 2), look=(0, 8), on=(1, 0.10), r=(-6, 0.50, -0.42))
    a.k(2.76, pel=(0.0, -0.48, 0.23), hip=(4, 26, 0), che=(5, 53, 2), look=(0, 4), on=(1, 0.10), r=(-8, 0.50, -0.44))
    a.k(3.20, pel=(0.0, -0.22, 0.09), hip=(-8, 9, 0), che=(-12, 20, 0), l=(10, 0.48, -0.26), look=(0, 0), on=(0, 0.10), r=(-84, 0.46, -0.45))
    a.k(3.70, pose=S)
    a.front = [(0.0, "="), (2.1, "L")]
    a.stand = [(0.0, 0.30, 0.34), (0.55, 0.34, 0.52), (2.28, 1.0, 0.44), (3.26, 0.44, 0.30)]
    turn = 360 / 0.25
    path = [(0.0, -60, -70, 0.9), (0.46, -60, -70, 0.9), (0.60, -150, 6, 2.6)]
    path += [(0.72, 0, 16, 4.2, "lin"), (1.98, 0 + turn * 1.26, 20, 5.3, "lin")]
    y1 = turn * 1.26
    base = 360 * math.floor(y1 / 360)
    t1 = 1.98 + (base + 540 - y1) / turn                        # when it is behind him
    path += [(t1, base + 540, 34, 5.0, "lin"), (t1 + 0.0001, base + 360, 146, 5.0, "lin"), (2.30, base + 360, 84, 5.0, "lin"), (2.40, base + 360, -6, 5.5, "lin"), (2.68, base + 360, -9, 5.4, "out"),
             (2.88, base + 350, -34, 2.2), (3.10, base + 340, -84, 0.9)]
    a.swing(path, [(0.0, 0.0), (0.48, 0.0), (0.62, 1.0), (2.76, 1.0), (3.02, 0.0)], lag=0.036, arm=[(0.0, 0.0), (0.48, 0.0), (0.62, 1.0), (2.08, 1.0), (2.20, 0.0), (3.2, 0.0)], back=1.8)
    a.hit(0.80, 1.05, 1.30, 1.55, 1.80, 2.40)
    A.append(a)
    return A


def moves():
    A = attacks()
    for a in A:
        if isinstance(a, Move):
            a.limbs = arms
    return A
