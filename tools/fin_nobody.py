"""The finishers of No. 307, "the Nobody": the drill of the Directorate, by numbers, against those who taught it to him. See
gen_finishers.py (OWN) for what a module like this holds, finisher_rig.py for the channels and finisher_shots.py for the films.

His rifle lies along its bone's +Z: the butt plate at -0.40, the bolt's knob beside the right hand, the left hand on the
fore-end at 0.42, the muzzle at 0.815 and the point of the bayonet at 1.01. Both hands stay on it; one of them lets go only for
the bolt, on the march (shouldered, or at the trail), and up on the car for the stick grenade.
"""
import math

import numpy as np

import gen_finishers as F
from finisher_rig import Act, _rot, align, euler_deg, euler_of, look_matrix, mat_to_quat, normalize, rad, sstep
from gen_finishers import LIE, fr, last_blow, lie_back, rig, throw_weapon, walk
from glb import rot_y, v3

POINT, FORE = 1.01, 0.42                          # the point of the bayonet, where the left hand holds
HEEL, PLATE = (0.0, 0.0, -0.40), (0.0, -0.05, -0.40)      # the upper corner of the butt, the middle of its plate
KNOB = (-0.066, 0.026, 0.03)                      # the hand on the bolt
GUARD = dict(RH=(-0.22, 0.12, 0.08), W=(4, -16, 0), shaft=(1, FORE), RP=(-0.7, -1.0, -0.5), LP=(0.6, -1.0, 0.0))      # on guard
SHOULDER = dict(RH=(-0.20, 0.27, 0.22), W=(4, -127, 0), shaft=(0, FORE), RP=(-0.6, -1.0, 0.1))                        # shouldered


def line(yaw, pitch):
    """The way the rifle points: pitch + down."""
    return v3(math.sin(rad(yaw)) * math.cos(rad(pitch)), -math.sin(rad(pitch)), math.cos(rad(yaw)) * math.cos(rad(pitch)))


def reach(target, u, RH, W, yaw=0.0):
    """Where his pelvis has to be so that the rifle, held like this, has its point u at the target."""
    return tuple(v3(target) - rot_y(rad(yaw)) @ (v3(RH) + euler_deg(W[1], W[0], W[2]) @ v3(u)))


def held(a, t):
    """Where the keys have the rifle: its grip and its axes."""
    P, H, _ = a._pelvis(t)
    return a._base_weapon(t, P, H)


def stuck(hit, d, t0, t1, deep, out=0.16, into=0.08):
    """The bayonet in him from t0 on, drawn out again at t1: for pin_weapon."""
    def fn(t):
        s, o = min(1.0, (t - t0) / into), sstep((t - t1) / out)
        return hit(min(t, t1)) + d * (deep * (1 - (1 - s) ** 3) * (1 - o) - 0.10 * o - POINT), look_matrix(d)
    return fn


LIMBS = {"arm": (("ua", "upperarm"), ("fa", "forearm"), ("ha", "hand")), "leg": (("th", "thigh"), ("sh", "shin"), ("fo", "foot"))}


def limp(b, t, limb, sides="LR"):
    """From t on his arms or legs hang from his body, and they begin just as they are at that moment."""
    own = {limb + s: 0 for s in sides}
    b.key(t, **own)
    b.solve()
    L = b.fr[int(t / b.dt + 1e-6)][0]
    b.key(t - 0.001, **own)
    b.key(t, **{q: 1 for q in own}, **{q + s: euler_of(L[f"{n}_{s}"]) for s in sides for q, n in LIMBS[limb]})


def rises(b, tp):
    """He gets up for his last blow (at tp) without sliding on his knee, and his free hand comes up well in front of him."""
    for t in (0.10 * tp / 0.6, 0.14 * tp / 0.6):
        b.key(t, **{c: b.at(c, 0.0) for c in ("pel", "fL", "liftL", "fR", "liftR")})
    b.key(tp - 0.34, fL=b.at("fL", 0.0))
    b.key(0.14 * tp / 0.6, LH=(0.24, 0.06, 0.44))
    b.key(tp - 0.24, LH=(0.46, 0.44, 0.56))


def bolt(a, t):
    """He works the bolt (the case flies at t): the left hand and the hip hold the rifle where the keys have it, the right hand
    lifts the knob, draws it back, pushes it home and is on the grip again."""
    up, back = (-0.056, 0.086, 0.03), (-0.056, 0.086, -0.085)
    way = ((-0.26, (0, 0, 0)), (-0.13, KNOB), (-0.07, up), (0.0, back), (0.08, back), (0.17, up), (0.23, KNOB), (0.36, (0, 0, 0)))

    def hand(s):
        g, G = held(a, s)
        for (t0, p), (t1, q) in zip(way, way[1:]):
            if s < t + t1 or t1 == way[-1][0]:
                u = sstep((s - t - t0) / (t1 - t0))
                return g + G @ (v3(p) * (1 - u) + v3(q) * u), G[:, 2]

    def fore(s):
        g, G = held(a, s)
        return g + G[:, 2] * FORE, G[:, 2]
    t0, t1 = t - 0.26, t + 0.36
    a.free_weapon(t0, t1, lambda s: held(a, s))
    a.pin_hand("R", t0 - 0.05, t1 + 0.05, hand, a=0.04, b=0.04, name="the bolt")
    a.pin_hand("L", t0 - 0.10, t1 + 0.10, fore, a=0.08, b=0.08, name="the fore-end")


# ---------------------------------------------------------------------------------------------------------------------------
# Between the frames
# ---------------------------------------------------------------------------------------------------------------------------

SOFT, SPREAD, SHORT = 2.5, 5, 10                  # frames: how far the smoothing reaches, half a change of grip, too short to be one


def steady(*acts):
    """The solver works out every frame for itself. Where an arm goes over the top, or a hand finds it easier to hold the shaft
    the other way round, a bone turns about itself by up to half a circle from one frame to the next. Each frame is right, but
    the game draws a curve through them, and between two of them the weapon would fly a loop. So when all is solved, the elbows
    and the turns of the bones about themselves get an even course. Shoulders, wrists, ankles and weapons stay where they are."""
    for act in acts:
        def solve(it=0, final=False, act=act, before=act.solve):
            before(it, final)
            if final:
                for s in "RL":
                    limb(act, f"upperarm_{s}", f"forearm_{s}", f"hand_{s}", s)
                    limb(act, f"thigh_{s}", f"shin_{s}", f"foot_{s}")
        act.solve = solve
    return acts


def even(x, w=1.0):
    """Numbers over time on an even course; w: how much each of them counts."""
    r = int(3 * SOFT) + 1
    bell = np.exp(-0.5 * (np.arange(-r, r + 1) / SOFT) ** 2)
    mean = lambda y: np.convolve(np.pad(y, r, mode="edge"), bell, "valid")
    w = np.broadcast_to(np.asarray(w, float), np.shape(x))
    return mean(np.asarray(x) * w) / mean(w)


def angle(n, a, b):
    return math.atan2(float(n @ np.cross(a, b)), float(a @ b))


def turned(M, rest, way):
    """A bone (its axes M, along `rest` in them) that points the given way and turns about itself evenly."""
    side = normalize(np.cross(rest, (0, 0, 1)))
    T, phi = [], []
    for G, d in zip(M, way):
        U = align(G @ rest, d) @ G
        T.append(align(T[-1] @ rest, d) @ T[-1] if T else U)
        phi.append(angle(d, T[-1] @ side, U @ side))
    return [_rot(d, q) @ G for d, q, G in zip(way, even(np.unwrap(phi)), T)]


def grips(act, s, R, W):
    """The hand's axes R, where it takes the shaft the other way round (W: its wrist): not at all if it goes back at once,
    otherwise it takes its time for it."""
    n, gp = act.n, act.gp
    armed = "weapon" in act.rig.sk.parent
    if s == "L" and armed:
        way = []
        for r, w, (G, P) in zip(R, W, gp):
            z = G["weapon"][:, 2]
            p = w - r[:, 1] * act.rig.sk.grip - P["weapon"]
            u, c = float(p @ z), float(r[:, 2] @ z)
            way.append(int(math.copysign(1, c)) if np.linalg.norm(p - z * u) < 0.03 and 0.15 < u < 0.9 and abs(c) > 0.6 else 0)
        while True:
            cut = [0] + [i for i in range(1, n) if way[i] != way[i - 1]] + [n]
            brief = [(j - i, i, j) for h, i, j in zip(cut, cut[1:], cut[2:]) if j < n and j - i < SHORT and way[i] and way[h] == way[j] == -way[i]]
            if not brief:
                break
            _, i, j = min(brief)
            for m in range(i, j):
                R[m], way[m] = R[m] * np.array([-1.0, 1.0, -1.0]), -way[m]

    def jump(i):
        """How the hand turns in this frame against his chest or the weapon, whichever is less."""
        out = []
        for b in ("chest", "weapon") if armed else ("chest",):
            q = mat_to_quat((gp[i - 1][0][b].T @ R[i - 1]).T @ (gp[i][0][b].T @ R[i]))
            q = q * math.copysign(1, q[3])
            out.append(q[:3] / max(np.linalg.norm(q[:3]), 1e-9) * 2 * math.acos(min(1.0, q[3])))
        return min(out, key=np.linalg.norm)
    for i in [i for i in range(1, n) if np.linalg.norm(jump(i)) > rad(40)]:
        v = jump(i)
        a = float(np.linalg.norm(v))
        for m in range(max(0, i - SPREAD), min(n, i + SPREAD) if a > 1e-6 else 0):
            u = sstep((m - i + SPREAD + 0.5) / (2 * SPREAD))
            R[m] = R[m] @ _rot(v / a, a * (u if m < i else u - 1))
    return R


def limb(act, upper, lower, end, s=None):
    """An even course for an arm (s: which) or a leg."""
    sk, gp = act.rig.sk, act.gp
    ru, rl = normalize(sk.local(lower)), normalize(sk.local(end))
    S, E, W = ([P[b] for _, P in gp] for b in (upper, lower, end))
    R = [G[end].copy() for G, _ in gp]
    if s:                                         # the elbow swings round the line from the shoulder to the wrist
        way = [normalize(w - q) for q, w in zip(S, W)]
        m = normalize(np.cross(way[0], (0.3, 0.5, 0.8)))
        ref, psi, far = [], [], []
        for i, d in enumerate(way):
            m = align(way[max(i - 1, 0)], d) @ m
            r = E[i] - S[i]
            r = r - d * float(r @ d)
            ref.append(m)
            psi.append(angle(d, m, r))
            far.append(float(np.linalg.norm(r)))
        psi = even(np.unwrap(psi), np.minimum(1.0, np.array(far) / 0.06) ** 2 + 1e-3)
        E = [q + d * float((e - q) @ d) + _rot(d, p) @ m * f for q, e, d, p, m, f in zip(S, E, way, psi, ref, far)]
        R = grips(act, s, R, W)
    d1, d2 = [normalize(e - q) for q, e in zip(S, E)], [normalize(w - e) for e, w in zip(E, W)]
    U = turned([G[upper] for G, _ in gp], ru, d1)
    if s:                                         # the forearm goes half the way with the hand
        B = [align(u @ rl, d) @ u for u, d in zip(U, d2)]
        rel = [b.T @ align(-r[:, 1], d) @ r for b, r, d in zip(B, R, d2)]
        half = even([0.5 * math.atan2(q[0, 2] - q[2, 0], q[0, 0] + q[2, 2]) for q in rel])
        V = [b @ _rot(rl, h if rl[1] > 0 else -h) for b, h in zip(B, half)]
    else:
        V = turned([G[lower] for G, _ in gp], rl, d2)
    for i, (L, off, tr) in enumerate(act.fr):
        G, P = gp[i]
        L, tr = dict(L), dict(tr)
        L[upper], L[lower], L[end] = G[sk.parent[upper]].T @ U[i], U[i].T @ V[i], V[i].T @ R[i]
        for b in ("weapon", "weapon_L"):
            if sk.parent.get(b) == end:
                L[b], tr[b] = R[i].T @ G[b], R[i].T @ (P[b] - P[end])
        act.fr[i] = (L, off, tr)
    act.gp = [act._place(f) for f in act.fr]


# ---------------------------------------------------------------------------------------------------------------------------
# The bosses: parry, butt, thrust, fire
# ---------------------------------------------------------------------------------------------------------------------------

# u: where on their weapon the rifle stops it (m), gap: how far apart the middles of the two lie then
STOP = {"brask": (0.46, 0.100), "warden": (0.50, 0.075), "kreutz": (0.55, 0.065), "general": (0.66, 0.105)}


def boss(victim):
    T = 6.7
    a, b = Act(rig("nobody"), T), Act(rig(victim), T, breath=2.0)
    k = b.rig.k
    tp = fr(0.77)                                   # the blow stops on the rifle
    th = fr(tp + 0.43)                              # the butt turns it aside
    tu = fr(th + 0.37)                              # ... and comes up under his jaw
    ts = fr(tu + 0.90)                              # the bayonet
    tf = fr(ts + 1.03)                              # the shot
    tg = fr(tf + 0.50)                              # he lies on his back
    tk = fr(tf + 0.93)                              # the bolt
    # -- the boss ---------------------------------------------------------------------------------------------------------
    last_blow(b, tp)
    rises(b, tp)
    u, gap = STOP[victim]
    # straight down from above: caught on the rifle over the other's brow
    over = lambda dy, dz: v3(0.10, 1.70 + gap + dy, -0.90 * k - u * 0.95 + dz)
    hit = lambda y, z, dy, dz, w=(-6, -18, 0): dict(pel=(0.02 * k, y, z * k), **b.put(u, over(dy, dz), (0.02 * k, y, z * k), 180, w))
    b.key(tp, "in", hips=(12, 8, 2), spine=(14, 6, 2), chest=(8, 8, 2), **hit(0.83, -0.40, 0, 0))
    b.key(tp + 0.05, "out", **hit(0.83, -0.42, 0.01, 0.0, (-6, -22, 0)))
    b.key(tp + 0.17, hips=(15, 6, 2), spine=(15, 5, 2), **hit(0.82, -0.44, -0.07, -0.02))      # he leans on it
    b.key(tp + 0.31, hips=(16, 6, 2), spine=(16, 5, 2), **hit(0.82, -0.45, -0.06, -0.02))
    b.key(th - 0.18, shaft=b.at("shaft", th - 0.18))
    b.key(th - 0.05, shaft=(0, 0.3))
    b.hold(th + 0.01, "RH", "W", "LH", "chest", "neck", "head", "hips", "spine")
    # the weapon goes out to his right and takes him along: he bows deep, his chin comes to the front
    b.key(th + 0.17, "out", RH=(-0.50, 0.30, 0.22), W=(-98, 4, 0), hips=(20, -6, -4), spine=(18, -4, -4), chest=(8, -2, -4), LH=(0.42, 0.02, 0.44), LP=(1.0, -0.3, -0.5), RP=(-1.0, -0.4, -0.4),
          neck=(2, 0, 0), head=(-20, 12, 0))
    b.key(th + 0.22, "out", pel=(0.03 * k, 0.84, -0.52 * k))
    b.hold(tu + b.lead * 0.5, "pel", "hips", "spine", "chest", "neck", "head", "LH", "RH", "W")
    # the head goes back, and he after it: two steps
    b.key(tu + 0.12, "snap", pel=(0.05 * k, 0.93, -0.34 * k), hips=(-6, 0, 0), spine=(-11, 0, 0), chest=(-14, 0, 0), neck=(-22, 0, 0), head=(-30, 8, 0), LH=(0.46, 0.34, 0.12), RH=(-0.52, 0.40, 0.10),
          W=(-100, -20, 0), openL=1.0)
    b.step(tu + 0.05, tu + 0.25, "L", -0.17 * k, 0.08 * k, 172, h=0.05)
    b.step(tu + 0.23, tu + 0.43, "R", 0.20 * k, 0.70 * k, 156, h=0.05)
    b.key(tu + 0.46, "out", pel=(0.02 * k, 0.87, 0.40 * k), hips=(0, 6, 0), spine=(6, 4, 0), chest=(4, 0, 0), neck=(0, 0, 0), head=(6, 0, 0), LH=(0.34, 0.40, 0.24), RH=(-0.42, 0.10, 0.12))
    b.key(ts - 0.10, pel=(0.02 * k, 0.89, 0.38 * k), hips=(6, 0, 0), spine=(8, 0, 0), chest=(4, 0, 0), neck=(0, 0, 0), head=(4, 0, 0), LH=(0.36, 0.22, 0.28), RH=(-0.42, 0.14, 0.14))
    b.hold(ts + b.lead)
    # over the rifle; his hand closes round the barrel
    b.key(ts + 0.13, "snap", pel=(0.02 * k, 0.87, 0.45 * k), hips=(14, 0, 0), spine=(18, 0, 0), chest=(14, 0, 0), neck=(-6, 0, 0), head=(-14, 0, 0), LH=(0.30, 0.36, 0.44), RH=(-0.40, 0.24, 0.40))
    b.key(ts + 0.55, pel=(0.02 * k, 0.84, 0.42 * k), hips=(12, 0, 0), spine=(14, 0, 0), chest=(10, 0, 0), neck=(-4, 0, 0), head=(-12, 0, 0), RH=(-0.34, 0.06, 0.24), LH=(0.06, 0.20, 0.42))
    b.hold(tf + b.lead * 0.5)
    b.pin_hand("L", ts + 0.38, tf, lambda t: (a.wpt(0.70, t), a.ax("weapon", (0, 0, 1), t)), a=0.22, b=0.08, name="his hand on the barrel")
    # the shot takes him off the bayonet
    x1, z1 = 0.02 * k, 0.42 * k + 1.25
    p0 = b.at("pel", tf)
    b.path(tf + b.lead * 0.5, tg, lambda s: (x1, p0[1] + (LIE - p0[1]) * s * s + 4 * 0.13 * s * (1 - s), p0[2] + (z1 - p0[2]) * (1 - (1 - s) ** 1.4)))
    b.key(tf + 0.10, "snap", hips=(-10, 0, 0), spine=(18, 0, 0), chest=(16, 0, 0), neck=(16, 0, 0), head=(20, 0, 0), armL=1, uaL=(-84, 0, 24), faL=(-18, 0, 0))
    b.key(tf + 0.12, "out", uaR=(-88, 0, -28), faR=(-16, 0, 0), haR=(0, 0, 0))
    b.key(tf + 0.30, hips=(-52, 0, 0), spine=(8, 0, 0), chest=(4, 0, 0), neck=(12, 0, 0), head=(14, 0, 0), uaL=(-104, 0, 34), uaR=(-112, 0, -38), thL=(-50, 0, 12), shL=(56, 0, 0), foL=(20, 0, 0),
          thR=(-32, 0, -12), shR=(58, 0, 0), foR=(30, 0, 0))
    # (the front foot is dragged after him, the other one is the last to leave the ground)
    x, z, yaw = b.at("fL", tf)
    for s, dz, h, p in ((0.034, 0.10, 0.005, -2), (0.067, 0.20, 0.03, -6), (0.10, 0.27, 0.07, -8), (0.133, 0.31, 0.12, -8)):
        b.key(tf + s, "lin", fL=(x, z + dz * k, yaw), liftL=(h * k, p, 0))
    b.key(tf + 0.08, fR=b.at("fR", tf), liftR=(0, 0, 0))
    b.key(tf + 0.133, "in", fR=b.at("fR", tf), liftR=(0.01, -8, 0))
    lie_back(b, tg, x1, z1, 180, "lin", head=0, thL=(-50, 0, 10), shL=(40, 0, 0), thR=(-36, 0, -10), shR=(44, 0, 0), armL=1, armR=1, uaL=(-26, 0, 60), uaR=(-30, 0, -62), faL=(-10, 0, 0), faR=(-10, 0, 0))
    b.key(tg + 0.10, "out", pel=(x1, 0.20, z1 + 0.10), hips=(-81, 0, 0), thL=(-54, 0, 10), thR=(-42, 0, -10), neck=(-10, 0, 0), head=(-16, 0, 0))
    lie_back(b, tg + 0.30, x1, z1 + 0.18, 180, head=-28, armL=0.0, armR=0.0)
    b.key(0, breath=1.0)
    b.key(tf, breath=1.0)
    b.key(tf + 0.1, breath=0.0)
    throw_weapon(b, tu + 0.06, tu + 0.70, (1.45 * k, 0.05 * k, 0.45 * k), look_matrix((0.8, 0.0, 0.5)), top=0.6, turns=1.0, axis=(0.3, 0.2, 0.9))
    b.other = a
    limp(b, tf + b.lead * 0.5, "arm", "R")
    limp(b, fr(tf + 0.13), "leg")
    b.solve()
    # -- No. 307 ----------------------------------------------------------------------------------------------------------
    # one: the rifle goes up across, the blow stops on it
    across = lambda t: b.wpt(u, t) - v3(0, gap, 0)
    c = across(tp)
    xh, zh = c[0] + 0.03, c[2] - 0.34
    a.pose(0.0, {}, at=(xh, zh - 0.04), yaw=0)
    a.key(0.0, fL=(xh + 0.15, zh + 0.15, 3), fR=(xh - 0.16, zh - 0.31, -20), **GUARD)
    a.key(tp - 0.36, **GUARD)
    a.key(tp - 0.12, "smooth", pel=(xh, 0.88, zh - 0.02), hips=(-2, -4, 0), spine=(-2, 0, 0), RH=(-0.24, 0.62, 0.30), W=(72, -14, 0), RP=(-1.0, -0.8, 0.0), LP=(1.0, -0.8, 0.0))
    a.key(tp, "in", pel=(xh, 0.86, zh), hips=(0, 0, 0), spine=(0, 0, 0), chest=(0, 0, 0), neck=(-4, 0, 0), head=(-8, 0, 0), **a.put(0.21, c, (xh, 0.86, zh), 0, (90, -3, 0)))
    a.touch(tp, 0.21, across, before=0.12, after=0.10, hard=th - 0.13 - tp, name="stopped", tol=0.05)
    a.key(tp + 0.09, "out", pel=(xh, 0.77, zh - 0.04), hips=(4, 0, 0), spine=(6, 0, 0), chest=(2, 0, 0))
    a.key(tp + 0.30, pel=(xh, 0.77, zh - 0.01), hips=(4, -6, 0), spine=(6, -4, 0), **a.put(0.21, across(tp + 0.30), (xh, 0.77, zh - 0.01), 0, (92, 0, 0)))
    # two: the butt goes over it and throws it off to his left ...
    beat = lambda t: b.wpt(u, t) + v3(-0.05, 0.05, 0.0)
    q = (xh, 0.80, zh)
    a.key(th, "in", pel=q, hips=(4, 10, 0), spine=(4, 4, 0), chest=(0, 6, 0), **a.put(-0.22, beat(th), q, 0, (126, 26, 0)))
    a.touch(th, -0.22, beat, before=0.10, after=0.08, name="aside", tol=0.05)
    a.key(th + 0.12, "out", RH=(0.10, 0.50, 0.32), W=(150, 0, 0), hips=(6, 22, 0), chest=(0, 10, 0))
    # ... drops, and comes up under his chin: a short step, left foot first, as it is taught
    jaw = lambda t: b.pt("head", (0.0, -0.06, 0.085), t)
    j = jaw(tu)
    zu = j[2] - 0.84
    low = -22 + 14 * min(1.0, max(0.0, (j[1] - 1.50) / 0.2))
    a.step(th + 0.02, th + 0.21, "L", xh + 0.15, zu + 0.16, 3, h=0.05)
    a.step(th + 0.18, tu - 0.01, "R", xh - 0.16, zu - 0.28, -20, h=0.05)
    a.key(tu - 0.16, "smooth", pel=(xh - 0.01, 0.78, zu - 0.10), hips=(14, 0, 0), spine=(10, 0, 0), chest=(4, 0, 0), neck=(-8, 0, 0), head=(-12, 0, 0), RH=(0.06, 0.14, 0.28), W=(132, -66, 0), RP=(-0.8, -1.0, -0.4))
    q = (xh, 0.90, zu)
    a.key(tu, "in", pel=q, hips=(4, 26, 0), spine=(2, 8, 0), chest=(-2, 12, 0), neck=(-6, -10, 0), head=(-10, -20, 0), **a.put(HEEL, j, q, 0, (164, low, 0)))
    # first up along his breast, not through it, and forward only at the end (after the key above: his pelvis is on its way there)
    a.key(tu - 0.066, "in", **a.put(HEEL, j + v3(-0.02, -0.62, -0.19), a.at("pel", tu - 0.066), 0, (142, -56, 0)))
    a.key(tu - 0.033, "lin", **a.put(HEEL, j + v3(-0.02, -0.35, -0.22), a.at("pel", tu - 0.033), 0, (150, -44, 0)))
    a.touch(tu, HEEL, jaw, before=0.10, after=0.10, name="butt under the jaw", tol=0.05)
    a.key(tu + 0.13, "out", pel=(xh, 0.97, zu + 0.05), hips=(-4, 34, 0), spine=(-6, 8, 0), chest=(-6, 14, 0), RH=(0.00, 0.74, 0.40), W=(166, 40, 0))
    # three: after him by half a step, on guard again, and the long thrust
    wound = lambda t: b.pt("chest", (0.0, 0.02, 0.135), t)
    w = wound(ts)
    rise = math.degrees(math.asin(min(0.5, (w[1] - 1.12) / 0.98)))
    aim = (7, -rise, 0)
    d = line(7, -rise)
    deep, zs = 0.16, w[2] - 1.42
    a.key(tu + 0.28, "smooth", RH=(-0.10, 0.46, 0.26), W=(84, 8, 0), hips=(2, 0, 0), spine=(2, 0, 0), chest=(0, 0, 0), neck=(0, 0, 0), head=(0, 0, 0), RP=(-0.8, -1.0, -0.4), LP=(0.6, -1.0, 0.0))
    zr = min(zu, max(zu - 0.28, zs - 0.62))
    a.step(tu + 0.10, tu + 0.28, "L", xh + 0.15, zr + 0.44, 3, h=0.04)
    a.step(tu + 0.26, tu + 0.44, "R", xh - 0.16, zr, -20, h=0.04)
    a.key(tu + 0.46, pel=(xh, 0.89, zr + 0.25), hips=(2, -24, 0), spine=(4, -6, 0), chest=(0, -4, 0), RH=(-0.22, 0.14, 0.04), W=aim)
    a.key(ts - 0.17, "smooth", pel=(xh, 0.86, zr + 0.23), hips=(2, -44, 0), spine=(4, -10, 0), chest=(0, -8, 0), RH=(-0.24, 0.16, -0.10), W=aim)
    a.step(ts - 0.21, ts - 0.01, "L", xh + 0.13, zs + 0.45, 4, h=0.07)
    q = (xh, 0.80, zs + 0.13)
    a.key(ts, "in", pel=q, hips=(12, -30, 0), spine=(10, -4, 0), chest=(2, -4, 0), **a.put(POINT, w, q, 0, aim))
    a.touch(ts, POINT, wound, before=0.10, after=0.10, name="the thrust", tol=0.05)
    a.pin_weapon(ts, tf + 0.16, stuck(wound, d, ts, tf, deep), a=0.02, b=0.20)
    a.key(ts + 0.10, "out", pel=(xh, 0.78, zs + 0.18))
    # he stands up close behind it: the mask before the face
    a.step(ts + 0.05, ts + 0.36, "R", xh - 0.17, zs + 0.02, -22, h=0.06)
    a.key(ts + 0.50, "smooth", pel=(xh, 0.92, zs + 0.38), hips=(2, -18, 0), spine=(4, -4, 0), chest=(0, -4, 0), RH=(-0.20, 0.20, 0.20), W=aim)
    a.hold(tf)
    kick = lambda t, t0: math.exp(-((t - t0) / 0.10)) * sstep((t - t0) / 0.04) if t > t0 else 0.0
    a.extra.append(("chest", lambda t: (-5 * kick(t, tf), -6 * kick(t, tf), 0)))
    a.extra.append(("W", lambda t: (0, -7 * kick(t, tf), 0)))
    a.key(tf + 0.20, pel=(xh, 0.93, zs + 0.35), RH=(-0.23, 0.15, 0.06), W=(5, -14, 0))
    # the bolt, by numbers
    a.key(tk - 0.28, "smooth", pel=(xh, 0.94, zs + 0.34), hips=(0, -24, 0), spine=(4, -4, 0), chest=(0, -4, 0), RH=(-0.23, 0.13, 0.10), W=(6, -26, -10), RP=(-1.0, -0.6, -0.5))
    a.hold(tk + 0.42)
    bolt(a, tk)
    # shouldered; right about, and away
    z = zs + 0.34
    t0 = tk + 0.40
    a.key(t0 + 0.22, "smooth", pel=(xh, 0.96, z), hips=(0, -10, 0), spine=(2, 0, 0), chest=(0, 0, 0), RH=(-0.20, 0.26, 0.24), W=(8, -88, 0), RP=(-0.6, -1.0, 0.1), shaft=(1, FORE))
    a.key(t0 + 0.24, shaft=(1, FORE), armL=0, LH=(0.10, 0.40, 0.20))
    a.key(t0 + 0.38, "out", W=SHOULDER["W"], RH=SHOULDER["RH"])
    a.key(t0 + 0.44, shaft=(0, FORE), LH=(0.24, 0.10, 0.22), LP=(0.6, -0.8, -0.6))
    a.key(t0 + 0.40, yaw=0)
    a.key(t0 + 0.70, LH=(0.29, -0.09, 0.04), LP=(0.4, -0.5, -1.0))
    a.step(t0 + 0.36, t0 + 0.56, "R", xh - 0.05, z - 0.16, -70, h=0.05)
    a.step(t0 + 0.54, t0 + 0.74, "L", xh - 0.14, z - 0.14, -150, h=0.05)
    a.key(t0 + 0.86, "smooth", yaw=-180, pel=(xh - 0.06, 0.955, z - 0.16), hips=(0, 0, 0))
    a.step(t0 + 0.74, t0 + 0.98, "R", xh + 0.02, z - 0.50, -184, h=0.06)
    walk(a, t0 + 0.98, z - 0.50, -180, "L", x=xh - 0.06, sway=0.25)
    a.look_at(0.0, tu - 0.15, lambda t: b.pt("head", (0, 0.05, 0), t), b=0.12)
    a.look_at(tu + 0.3, tf + 0.2, lambda t: b.pt("head", (0, 0.05, 0), t), a=0.15, b=0.25)
    b.look_at(tu + 0.6, ts - 0.02, lambda t: a.pt("head", (0, 0.05, 0), t), a=0.15, b=0.05)
    b.look_at(ts + 0.36, tf - 0.01, lambda t: a.pt("head", (0, 0.05, 0), t), a=0.2, b=0.04)
    steady(a, b)
    return a, b, dict(parry=tp, aside=th, jaw=tu, stab=ts, blow=tf, thud=tg, rack=tk, about=t0 + 0.40)


# ---------------------------------------------------------------------------------------------------------------------------
# Officers and duelists
# ---------------------------------------------------------------------------------------------------------------------------

def mini1(victim):
    """No parry, a step aside: the butt in the back of his neck as he stumbles past, and one shot when he turns round."""
    T = 3.1
    tp = fr(0.53)
    a, b, _ = F._mini("nobody", victim, T, tp)
    rises(b, tp)
    tb, tc = fr(tp + 0.36), fr(tp + 1.17)
    # -- a blow into nothing: he goes after it ------------------------------------------------------------------------------
    b.key(tp - 0.06, RH=(-0.10, 0.60, 0.46), W=(-14, -34, 0))
    b.key(tp, "lin", pel=(0.02, 0.84, -0.46), hips=(20, 14, 2), spine=(18, 12, 3), chest=(8, 12, 3), RH=(-0.02, 0.34, 0.56), W=(-10, 14, 0))
    b.key(tp + 0.11, "out", pel=(0.05, 0.80, -0.66), hips=(36, 12, 0), spine=(26, 10, 0), chest=(10, 10, 0), RH=(0.08, 0.04, 0.44), W=(-4, 40, 0), LH=(0.36, 0.10, -0.12))
    b.step(tp + 0.06, tp + 0.27, "R", 0.24, -1.16, 178, h=0.06)
    b.key(tb - 0.03, "lin", pel=(0.10, 0.83, -1.05), hips=(38, 0, 0), spine=(24, 0, 0), chest=(8, 0, 0), neck=(-6, 0, 0), head=(-6, 0, 0), RH=(-0.16, -0.02, 0.40), W=(-14, 30, 0))
    b.hold(tb + b.lead * 0.5, "hips", "spine", "chest", "neck", "head", "RH", "W")
    # the butt drives him on, he catches himself and comes round, the blade with him
    b.key(tb + 0.10, "snap", pel=(0.10, 0.76, -1.30), hips=(50, 0, 0), spine=(28, 0, 0), chest=(12, 0, 0), neck=(18, 0, 0), head=(22, 0, 0), RH=(-0.34, -0.06, 0.36), W=(-30, 24, 0), LH=(0.36, -0.10, 0.36))
    b.step(tb + 0.02, tb + 0.21, "L", 0.02, -1.86, 190, h=0.07)
    b.key(tb + 0.25, "lin", pel=(0.08, 0.78, -1.82), yaw=186, hips=(40, 0, 0), spine=(22, 0, 0), chest=(8, 0, 0), neck=(6, 0, 0), head=(4, 0, 0))
    b.step(tb + 0.19, tb + 0.45, "R", -0.10, -2.44, 292, h=0.08)
    b.key(tb + 0.46, pel=(0.08, 0.84, -2.18), yaw=290, hips=(14, 0, 0), spine=(12, 0, 0), chest=(4, 0, 0), neck=(-2, 0, 0), head=(-2, 20, 0), RH=(-0.40, 0.22, 0.20), W=(-46, -20, 0), LH=(0.34, 0.16, 0.26))
    b.step(tb + 0.44, tb + 0.62, "L", 0.34, -2.12, 330, h=0.06)
    b.key(tc - 0.10, pel=(0.10, 0.88, -2.22), yaw=330, hips=(4, -12, 0), spine=(4, -8, 0), chest=(0, -10, 0), head=(0, 20, 0), RH=(-0.40, 0.58, -0.10), W=(-150, -40, 0), RP=(-1.0, 0.0, -0.4))
    b.hold(tc + b.lead)
    b.key(tc + 0.10, "snap", pel=(0.20, 0.90, -2.42), hips=(-12, -10, 0), spine=(-2, -14, 0), chest=(4, -16, 0), neck=(12, 0, 0), head=(20, 0, 0), RH=(-0.54, 0.50, -0.06), W=(-130, -20, 0), LH=(0.42, 0.40, 0.34))
    F.drop_weapon(b, tc + 0.10, (-0.62, 0.04, -3.02), look_matrix((-0.7, 0.0, -0.6)), tc + 0.52, up=0.25)
    te = F.fall_back(b, tc + 0.14, 0.52, -2.98, 330, 0.54, head=26)
    b.solve()
    # -- No. 307 ----------------------------------------------------------------------------------------------------------
    x0, z0 = 0.06, -1.86
    a.pose(0.0, {}, at=(x0, z0), yaw=0)
    a.key(0.0, **GUARD)
    a.key(tp - 0.36, **GUARD)
    a.key(tp - 0.36, pel=(x0, 0.90, z0), yaw=0)
    a.step(tp - 0.36, tp - 0.17, "R", -0.70, -1.62, 28, h=0.06)
    a.step(tp - 0.20, tp - 0.02, "L", -0.46, -1.22, 64, h=0.06)
    a.key(tp - 0.04, "smooth", pel=(-0.52, 0.86, -1.46), yaw=46, hips=(0, 0, 0), spine=(0, 0, 0), chest=(0, 0, 0), RH=(-0.18, 0.16, 0.16), W=(40, -44, 0))
    # the butt goes up beside his ear and down on the neck that comes past
    nape = lambda t: b.pt("neck", (0.0, 0.03, -0.085), t)
    n = nape(tb)
    q = (n[0] - 0.66, 0.80, n[2] + 0.12)
    a.key(tp + 0.08, "smooth", RH=(0.02, 0.66, 0.16), W=(110, -78, 0), RP=(-1.0, -0.6, -0.2), LP=(1.0, -0.5, 0.0))
    a.key(tb - 0.13, "smooth", pel=(q[0] - 0.02, 0.95, q[2] + 0.04), yaw=84, hips=(-4, -12, 0), spine=(-6, -4, 0), chest=(-4, -4, 0), RH=(0.12, 0.74, 0.24), W=(156, -14, 0))
    a.key(tb, "in", pel=q, yaw=96, hips=(8, 18, 0), spine=(4, 6, 0), chest=(2, 8, 0), **a.put(PLATE, n, q, 96, (146, -50, 0)))
    a.touch(tb, PLATE, nape, before=0.10, after=0.07, name="butt in the neck", tol=0.05)
    p = (q[0], 0.79, q[2])
    a.key(tb + 0.10, "out", pel=p, yaw=100, hips=(8, 22, 0), spine=(4, 8, 0), chest=(2, 10, 0), **a.put(PLATE, nape(tb + 0.10) + v3(0, 0.08, 0.02), p, 100, (138, -52, 0)))
    a.key(tb + 0.18, **a.put(PLATE, nape(tb + 0.10) + v3(-0.10, 0.18, 0.08), p, 100, (132, -44, 0)))
    # a step back, and from the hip
    heart = lambda t: b.pt("chest", (0.02, 0.02, 0.13), t)
    c = heart(tc)
    q = (-0.80, 0.90, -0.94)
    yaw = math.degrees(math.atan2(c[0] - q[0], c[2] - q[2]))
    a.step(tb + 0.16, tb + 0.38, "R", -1.02, -0.68, yaw - 26, h=0.06)
    a.step(tb + 0.36, tb + 0.54, "L", -0.60, -1.14, yaw + 4, h=0.05)
    a.key(tb + 0.32, "smooth", pel=(-0.70, 0.89, -1.08), yaw=yaw - 14, hips=(4, 0, 0), spine=(4, 0, 0), chest=(0, 0, 0), RH=(-0.10, 0.34, 0.22), W=(96, 6, 0), RP=(-0.8, -1.0, -0.4))
    far = float(np.linalg.norm(c - v3(q[0], 1.02, q[2]))) - 0.10
    a.key(tc - 0.24, "smooth", pel=q, yaw=yaw, hips=(4, -22, 0), spine=(4, -6, 0), chest=(0, -4, 0), **a.put(far, c, q, yaw, (9, -8, 0)))
    a.touch(tc, far, heart, before=0.16, after=0.10, hard=0.02, name="the shot", tol=0.05)
    kick = lambda t, t0: math.exp(-((t - t0) / 0.10)) * sstep((t - t0) / 0.04) if t > t0 else 0.0
    a.extra.append(("chest", lambda t: (-5 * kick(t, tc), -6 * kick(t, tc), 0)))
    a.extra.append(("W", lambda t: (0, -7 * kick(t, tc), 0)))
    a.extra.append(("RH", lambda t: (0, 0, -0.07 * kick(t, tc))))
    # the bolt, before the other one has stopped moving
    tk = fr(tc + 0.86)
    a.key(tc + 0.24, RH=(-0.23, 0.15, 0.08), W=(6, -12, 0))
    a.key(tk - 0.27, "smooth", pel=(q[0], 0.93, q[2]), hips=(0, -24, 0), spine=(4, -4, 0), chest=(0, -4, 0), RH=(-0.23, 0.13, 0.10), W=(6, -26, -10), RP=(-1.0, -0.6, -0.5))
    a.hold(tk + 0.40)
    bolt(a, tk)
    a.look_at(0.0, T, lambda t: b.pt("chest", (0, 0.1, 0), t), w=0.9)
    steady(a, b)
    return a, b, dict(past=tp, butt=tb, blow=tc, thud=te, rack=tk)


def mini2(victim):
    """Parried low; the toe of the butt fetches his front leg, he falls on his back, a short thrust, and out."""
    T = 2.9
    tp = fr(0.47)
    a, b, _ = F._mini("nobody", victim, T, tp)
    rises(b, tp)
    th = fr(tp + 0.37)
    tg, ti = fr(th + 0.44), fr(th + 0.87)
    tx = fr(ti + 0.42)
    # -- a low blow, beaten down past him ------------------------------------------------------------------------------------
    b.key(tp, "in", RH=(-0.04, 0.28, 0.56), W=(-34, 20, 0))
    b.hold(tp + 0.01, "RH", "W")
    b.key(tp + 0.12, "snap", RH=(-0.22, 0.10, 0.48), W=(-52, 44, 0), hips=(22, 0, 4), spine=(20, -4, 4), chest=(8, -6, 4), pel=(0.03, 0.80, -0.44))
    # (he draws the sabre back before he lifts it again)
    b.key(tp + 0.19, "lin", RH=(-0.46, 0.10, 0.24), W=(-84, 12, 0))
    b.key(th - 0.02, RH=(-0.46, 0.46, 0.06), W=(-70, -50, 0), hips=(4, -14, 0), spine=(4, -8, 0), chest=(0, -8, 0), pel=(0.03, 0.86, -0.30), RP=(-1.0, -0.4, -0.3))
    b.hold(th + b.lead)
    # the leg goes from under him, the other one after it
    z1 = 0.26
    b.key(th + 0.13, "out", fL=(-0.10, -1.00, 176), liftL=(0.46, -30, 0), hips=(-20, 6, 0), spine=(-4, 4, 0), chest=(4, 0, 0), neck=(10, 0, 0), head=(6, 0, 0), pel=(0.02, 0.82, -0.28), LH=(0.52, 0.42, 0.20),
          RH=(-0.52, 0.46, 0.20), W=(-70, -40, 0))
    b.hold(th + 0.16, "fR", "liftR")
    b.key(tg - 0.10, "in", pel=(0.02, 0.44, z1 - 0.12), hips=(-62, 0, 0), legL=1, thL=(-70, 0, 8), shL=(40, 0, 0), foL=(10, 0, 0), spine=(10, 0, 0), chest=(10, 0, 0), neck=(18, 0, 0), head=(16, 0, 0))
    b.key(tg - 0.05, "smooth", fR=(0.16, -0.10, 176), liftR=(0.10, 0, 0))
    lie_back(b, tg, 0.02, z1, 180, head=0, thL=(-64, 0, 9), shL=(40, 0, 0))
    b.key(tg, "out", thR=(-64, 0, -8), shR=(98, 0, 0), foR=(0, 0, 0))
    b.key(tg + 0.09, "out", pel=(0.02, 0.18, z1 + 0.04), hips=(-82, 0, 0), neck=(-4, 0, 0), head=(-10, 0, 0))
    throw_weapon(b, th + 0.12, tg + 0.12, (1.10, 0.04, 1.15), look_matrix((0.8, 0.0, 0.6)), top=0.5, turns=1.0, axis=(0.3, 0.2, 0.9))
    # he is already getting up again
    b.key(ti - 0.06, pel=(0.02, 0.135, z1 + 0.04), hips=(-76, 0, 0), spine=(14, 0, 0), chest=(12, 0, 0), neck=(16, 0, 0), head=(16, 0, 0), LH=(0.34, -0.02, -0.16), RH=(-0.36, -0.02, -0.20), thL=(-36, 0, 9), shL=(34, 0, 0),
          thR=(-60, 0, 2), shR=(98, 0, 0))
    b.hold(ti + 0.01)
    b.key(ti + 0.09, "snap", pel=(0.02, 0.125, z1 + 0.05), hips=(-88, 0, 0), spine=(8, 0, 0), chest=(10, 0, 0), neck=(18, 0, 0), head=(20, 0, 0), LH=(0.34, 0.34, -0.16), RH=(-0.36, 0.30, -0.18), thL=(-52, 0, 9), shL=(60, 0, 0),
          thR=(-62, 0, 2), shR=(100, 0, 0), foR=(20, 0, 0))
    lie_back(b, ti + 0.44, 0.02, z1 + 0.06, 180, head=30, thR=(-44, 0, 10), shR=(92, 0, 0), foR=(38, 0, 0))         # (the knee stays up: there stands the other one)
    b.key(0, breath=1.0)
    b.key(ti, breath=1.0)
    b.key(ti + 0.1, breath=0.0)
    limp(b, fr(th + 0.13), "leg", "L")
    limp(b, fr(tg - 0.10), "leg", "R")
    b.solve()
    # -- No. 307 ----------------------------------------------------------------------------------------------------------
    blade = lambda t: b.wpt(0.45, t) + v3(0, 0.04, 0)
    c = blade(tp)
    xh, zh = c[0] - 0.28, c[2] - 0.45
    a.pose(0.0, {}, at=(xh, zh - 0.10), yaw=0)
    a.key(0.0, **GUARD)
    a.key(tp - 0.26, pel=(xh, 0.90, zh - 0.10), RH=(-0.20, 0.24, 0.12), W=(-12, -34, 0))
    a.step(tp - 0.22, tp - 0.03, "L", xh + 0.12, zh + 0.26, 2, h=0.04)
    # the barrel comes down on the blade and takes it out to his left
    q = (xh, 0.84, zh)
    a.key(tp, "in", pel=q, hips=(6, 10, 0), spine=(6, 6, 0), chest=(0, 6, 0), **a.put(0.36, c, q, 0, (56, 14, 0)))
    a.touch(tp, 0.36, blade, before=0.12, after=0.04, name="parried low", tol=0.05)
    a.key(tp + 0.11, "out", pel=(xh, 0.80, zh + 0.04), hips=(8, 22, 0), spine=(8, 8, 0), chest=(2, 8, 0))
    for s, u, aim in ((0.033, 0.42, (65, 25, 0)), (0.066, 0.50, (73, 34, 0))):
        a.key(tp + s, "lin", **a.put(u, blade(tp + s), a.at("pel", tp + s + a.lead), 0, aim))
    # up goes the muzzle, down and forward the butt: past the inside of the leg, until it lies behind the calf
    toe = (0.0, 0.0, -0.35)
    leg = lambda t: b.pt("shin_L", (-0.036, -0.24, -0.067), t)
    low = dict(RH=(-0.22, -0.04, 0.50), W=(136, -36, -88))
    q = reach(leg(th), toe, **low)
    a.step(tp + 0.06, tp + 0.26, "L", q[0] + 0.10, q[2] + 0.34, 4, h=0.04)
    a.step(tp + 0.22, th - 0.01, "R", q[0] - 0.14, q[2] - 0.36, -24, h=0.04)
    a.key(th - 0.13, "smooth", pel=(q[0], q[1] + 0.10, q[2] - 0.08), hips=(6, -16, 0), spine=(6, -6, 0), chest=(2, -4, 0), RH=(-0.14, -0.02, 0.34), W=(104, -58, -50), RP=(-1.0, -0.8, -0.3), LP=(0.8, -0.8, 0.0))
    a.key(th, "in", pel=q, hips=(6, 30, 0), spine=(4, 10, 0), chest=(0, 8, 0), **low)
    a.key(th - 0.066, "smooth", **a.put(toe, leg(th) + line(*low["W"][:2]) * 0.24, a.at("pel", th - 0.066), 0, low["W"]))
    a.hold(th + a.lead, "pel", "hips", "spine", "chest")
    a.touch(th, toe, leg, before=0.04, after=0.08, hard=0.10, name="the leg", tol=0.05)
    for s in (0.035, 0.07, 0.105):                  # he pulls, and stands up with it
        w = s / 0.14
        p = (q[0] - 0.02 * w, q[1] + 0.06 * w, q[2] + 0.02 * w)
        a.key(th + s + a.lead, "lin", pel=p)
        a.key(th + s, "lin", **a.put(toe, leg(th + s), p, 0, (136, -36 + 10 * w, -88 + 20 * w)))
    a.key(th + 0.15, "out", hips=(0, 34, 0), spine=(0, 10, 0), chest=(0, 8, 0))
    a.key(th + 0.22, "out", pel=(q[0], 0.80, q[2] - 0.08), RH=(-0.02, 0.26, 0.28), W=(136, -44, -20))
    # after him: two short steps, and down
    heart = lambda t: b.pt("chest", (-0.02, 0.03, 0.13), t)
    c = heart(ti)
    pit = 48.0
    p = (c[0] + 0.44, 0.78, c[2] - 0.92)
    yaw = math.degrees(math.atan2(c[0] - p[0], c[2] - p[2]))
    d = line(yaw + 18, pit)
    a.step(th + 0.12, th + 0.30, "R", q[0] + 0.04, q[2] + 0.22, -30, h=0.06)
    a.step(th + 0.28, th + 0.47, "L", p[0] + 0.05, q[2] + 0.88, yaw + 2, h=0.07)
    a.step(th + 0.44, th + 0.62, "R", p[0] - 0.14, p[2] - 0.34, yaw - 26, h=0.06)
    a.step(th + 0.60, ti - 0.09, "L", p[0] + 0.05, p[2] + 0.28, yaw + 2, h=0.05)
    a.key(th + 0.12, yaw=0)
    a.key(ti - 0.20, "smooth", pel=(p[0], 0.92, p[2] - 0.10), yaw=yaw, hips=(-2, -30, 0), spine=(-2, -8, 0), chest=(-4, -6, 0), RH=(-0.26, 0.42, 0.04), W=(14, 42, 0), RP=(-1.0, -0.6, -0.4), LP=(0.8, -0.8, 0.0))
    a.key(ti, "in", pel=p, hips=(16, -30, 0), spine=(12, -4, 0), chest=(4, -4, 0), **a.put(POINT, c, p, yaw, (18, pit, 0)))
    a.hold(ti + a.lead, "pel", "hips", "spine", "chest")
    a.touch(ti, POINT, heart, before=0.10, after=0.08, name="the thrust", tol=0.05)
    a.pin_weapon(ti, tx + 0.16, stuck(heart, d, ti, tx, 0.13), a=0.02, b=0.18)
    a.key(ti + 0.11, "out", pel=(p[0], 0.75, p[2] + 0.05), hips=(20, -30, 0), spine=(14, -4, 0))
    a.key(tx + 0.04, pel=(p[0], 0.76, p[2] + 0.05))
    a.hold(tx + 0.04, "hips", "spine", "chest")
    a.key(tx + 0.24, "smooth", pel=(p[0], 0.90, p[2] - 0.04), hips=(2, -20, 0), spine=(4, -4, 0), chest=(0, -4, 0), RH=(-0.26, 0.22, 0.10), W=(10, 32, 0))
    a.key(T - 0.02, pel=(p[0], 0.93, p[2] - 0.02), hips=(0, -20, 0), **GUARD)
    a.look_at(0.0, tx + 0.1, lambda t: b.pt("chest", (0, 0.1, 0), t), w=0.9, b=0.25)
    steady(a, b)
    return a, b, dict(parry=tp, sweep=th, thud=tg, blow=ti, pull=tx)


# ---------------------------------------------------------------------------------------------------------------------------
# A rider, and the armoured car
# ---------------------------------------------------------------------------------------------------------------------------

# out of the saddle like a sheaf on a fork: seconds from the hook on, where the rifle points (yaw, pitch), his pelvis
FORK = ((0.00, 14, -38, -0.12, 0.94, -1.34), (0.08, 15, -40, -0.10, 0.89, -1.42), (0.16, 18, -40, -0.07, 0.85, -1.51), (0.24, 22, -38, -0.04, 0.82, -1.64),
        (0.32, 24, -33, -0.06, 0.82, -1.80), (0.36, 25, -30, -0.08, 0.83, -1.87), (0.40, 22, -25, -0.09, 0.84, -1.93), (0.43, 18, -17, -0.10, 0.85, -1.98),
        (0.47, 13, -6, -0.11, 0.87, -2.03), (0.50, 8, 9, -0.12, 0.88, -2.06))


def rider():
    """In under the raised arm, the bayonet high in his side: levered out of the saddle, and down after him."""
    a, b, ev, chest = F.thrown("nobody", -1.30)
    th, tg, ti, T = ev["hook"], ev["thud"], ev["blow"], a.length
    # (he tears his left arm up before his face as well)
    b.key(th - 0.12, LH=(0.34, 0.50, 0.26), LP=(1.0, 0.0, 0.2))
    b.hold(th + b.lead, "LH", "LP")
    b.solve()
    side = lambda t: b.pt("chest", (0.125, 0.05, 0.03), t)
    # -- the hook, and back with his whole weight: the butt goes past his hip, the man takes the point down with him and slides
    #    off it by his own weight ------------------------------------------------------------------------------------------------
    way = np.array(FORK)
    aim = lambda t: tuple(np.interp(t - th, way[:, 0], way[:, i]) for i in (1, 2)) + (0.0,)
    grip = lambda t: POINT - float(np.interp(t - th, (0.0, 0.06, 0.40, 0.50), (0.0, 0.10, 0.10, 0.01)))

    def fork(t):
        d = line(*aim(t)[:2])
        return side(t) - d * grip(t), look_matrix(d)
    q, t1 = way[0, 3:], th + way[-1, 0]
    a.pose(0.0, {}, at=(q[0], q[2] - 0.72), yaw=0)
    a.key(0.0, **GUARD)
    a.key(0.10, **GUARD)
    a.step(0.06, 0.28, "R", q[0] - 0.17, q[2] - 0.36, -20, h=0.07)
    a.step(0.27, 0.49, "L", q[0] + 0.12, q[2] + 0.20, 2, h=0.07)
    a.key(th - 0.16, "smooth", pel=(q[0], 0.84, q[2] - 0.20), hips=(6, -34, 0), spine=(2, -8, 0), chest=(-4, -8, 0), neck=(-6, 0, 0), head=(-8, 0, 0), RH=(-0.24, 0.24, 0.06), W=(10, -40, 0))
    a.key(th, "in", hips=(0, -10, 0), spine=(-2, -4, 0), chest=(-4, -4, 0), RP=(-1.0, -0.6, -0.2), LP=(0.8, -1.0, 0.0))
    a.hold(th + a.lead, "hips", "spine", "chest")
    for i, (s, _, _, *p) in enumerate(way):
        t = th + s
        a.key(t, "lin" if i else "in", **a.put(grip(t), side(t), p, 0, aim(t)))
        if not i:
            a.key(t, "in", pel=p)
        a.key(t + a.lead, "lin", pel=p)
    a.touch(th, POINT, side, before=0.12, after=0.10, name="under his arm", tol=0.05)
    a.pin_weapon(th, t1, fork, a=0.02, b=0.09)
    a.key(th + 0.22, "smooth", hips=(-4, -40, 0), spine=(-4, -8, 0), chest=(-4, -6, 0), neck=(0, 0, 0), head=(0, 0, 0), RP=(-1.0, -0.2, -0.8))
    a.hold(t1, "hips", "spine", "chest")
    a.step(th + 0.04, th + 0.24, "R", q[0] - 0.20, -2.12, -34, h=0.05)
    a.step(th + 0.22, th + 0.42, "L", q[0] + 0.10, -1.88, -4, h=0.06)
    # he lies: by numbers, down and out again
    c = chest(ti)
    pit = 48.0
    p = (c[0] + 0.36, 0.79, c[2] - 0.94)
    yaw = math.degrees(math.atan2(c[0] - p[0], c[2] - p[2]))
    d = line(yaw + 18, pit)
    tx = fr(ti + 0.42)
    a.key(tg + 0.08, "smooth", pel=(q[0] - 0.02, 0.90, -2.14), yaw=0, hips=(4, -30, 0), spine=(6, -6, 0), chest=(0, -4, 0), RH=(-0.28, 0.24, -0.04), W=(4, 12, 0), RP=(-1.0, -0.6, -0.4), LP=(0.8, -0.8, 0.0))
    a.step(tg + 0.02, tg + 0.23, "R", p[0] - 0.16, p[2] - 0.33, yaw - 26, h=0.06)
    a.step(tg + 0.22, tg + 0.40, "L", p[0] + 0.05, p[2] + 0.28, yaw + 2, h=0.05)
    a.key(ti - 0.20, "smooth", pel=(p[0], 0.92, p[2] - 0.10), yaw=yaw, hips=(-2, -30, 0), spine=(-2, -8, 0), chest=(-4, -6, 0), RH=(-0.26, 0.42, 0.04), W=(14, 42, 0))
    a.key(ti, "in", pel=p, hips=(16, -30, 0), spine=(12, -4, 0), chest=(4, -4, 0), **a.put(POINT, c, p, yaw, (18, pit, 0)))
    a.hold(ti + a.lead, "pel", "hips", "spine", "chest")
    a.touch(ti, POINT, chest, before=0.10, after=0.08, name="the thrust", tol=0.05)
    a.pin_weapon(ti, tx + 0.16, stuck(chest, d, ti, tx, 0.13), a=0.02, b=0.18)
    a.key(ti + 0.11, "out", pel=(p[0], 0.76, p[2] + 0.05), hips=(20, -30, 0), spine=(14, -4, 0))
    a.key(tx + 0.04, pel=(p[0], 0.77, p[2] + 0.05))
    a.hold(tx + 0.04, "hips", "spine", "chest")
    a.key(tx + 0.24, "smooth", pel=(p[0], 0.90, p[2] - 0.04), hips=(2, -20, 0), spine=(4, -4, 0), chest=(0, -4, 0), RH=(-0.26, 0.22, 0.10), W=(10, 32, 0))
    a.key(T - 0.02, pel=(p[0], 0.93, p[2] - 0.02), hips=(0, -20, 0), **GUARD)
    a.look_at(0.0, tx + 0.1, lambda t: b.pt("chest", (0, 0.1, 0), t), w=0.9, b=0.25)
    ev.update(pull=tx)
    steady(a, b)
    return a, b, ev


def level(a, t0, t1, s, end=0.0):
    """A step up there: the foot comes down on the roof and not a hand's breadth under it."""
    for u, lift in ((0.0, 0.0), (0.86, end + 0.012), (1.0, end)):
        a.key(t0 + (t1 - t0) * u, "smooth", **{f"lift{s}": (F.DECK + lift, 0, 0)})


CALM = dict(RH=(-0.36, 0.00, 0.06), W=(6, 8, 0), shaft=(0, FORE), armL=0, LH=(0.30, 0.06, 0.16))      # at the trail, in the right hand
# his right foot in the leap, from behind him and under him on top of the cans: how far on its way, z, height, heel
LEAP = ((0.22, -4.42, 0.48, 40), (0.42, -3.90, 1.02, 30), (0.62, -3.48, 1.52, 14), (0.86, -3.14, F.CAN + 0.10, 4), (1.0, -3.06, F.CAN, 6))


def hatch(a, s):
    """The butt down on the lock, the bayonet under the rim, and over with it. Returns when the lid flies."""
    x, z, tb = s.x, s.zt - 0.10, s.tb
    lock, rim = s.hat + v3(-0.06, -0.01, -0.22), s.hat + v3(0, -0.05, -0.30)
    tr = fr(tb + 0.36)
    topen = fr(tr + 0.10)
    up = lambda h: (F.DECK + h * s.k) / s.k
    for u, zf, h, heel in LEAP:
        a.key(0.46 + (s.t2 - 0.80) * u, "lin", fR=(x - 0.04, zf, 0), liftR=(h, heel, 0))
    a.key(s.t2 - 0.04, fR=(x - 0.04, LEAP[-1][1], 0))
    # (his left foot stands until the leg is long, and is drawn up after him)
    for t, h, heel in ((0.40, 0.0, 0), (0.4264, 0.0, 6), (0.46, 0.0, 34), (0.50, 0.12, 50)):
        a.key(t, "lin", fL=(x + 0.08, -3.95, 0), liftL=(h, heel, 0))
    a.key(0.46, legL=0)
    a.key(0.62, thL=(12, 0, 6), shL=(40, 0, 0))
    # the bayonet goes over the edge before him
    a.hold(s.t2 - 0.70, "RH", "W", "LH")
    a.key(s.t2 - 0.50, RH=(-0.34, 0.06, 0.12), W=(6, -50, 0))
    a.key(s.t2 - 0.24, shaft=(0, FORE), RH=(-0.29, 0.10, 0.15), W=(12, -40, 0))
    a.hold(s.t2 - 0.30, "LH")
    # both hands on the rifle, the butt goes up high over the lock
    a.key(s.t2 - 0.06, shaft=(1, FORE), RH=(-0.22, 0.16, 0.20), W=(0, -38, 0))
    a.key(s.t2 + 0.20, RH=(-0.10, 0.30, 0.32), W=(-30, -68, 0))
    a.key(tb - 0.20, "smooth", pel=(x, up(0.95), z), hips=(-4, 8, 0), spine=(-6, 0, 0), chest=(-6, 0, 0), neck=(6, 0, 0), head=(10, 0, 0), RH=(0.10, 0.48, 0.36), W=(-55, -100, 0),
          RP=(-1.0, -0.5, 0.0), LP=(1.0, -0.4, 0.0))
    # one: straight down, he goes into his knees with it
    q = (x, up(0.62), z)
    a.key(tb, "in", pel=q, hips=(26, 18, 0), spine=(18, 4, 0), chest=(8, 4, 0), neck=(-10, 0, 0), head=(-10, 0, 0), **a.put(PLATE, lock, q, 0, (-80, -112, 0)))
    a.hold(tb + a.lead, "pel", "hips", "spine", "chest")
    a.touch(tb, PLATE, lambda t: lock, before=0.10, after=0.10, hard=0.05, name="the lock", tol=0.05)
    a.key(tb + 0.12, "out", pel=(x, up(0.66), z - 0.04), hips=(20, 8, 0), RH=(0.06, -0.02, 0.36), W=(-66, -98, 0))
    a.step(tb + 0.08, tb + 0.28, "R", x - 0.26, -2.28, -34, h=F.DECK + 0.05)
    level(a, tb + 0.08, tb + 0.28, "R")
    # two: the rifle turns over, the point goes under the rim
    q = (x, up(0.70), z - 0.14)
    a.key(tb + 0.22, "smooth", RH=(-0.22, 0.24, 0.34), W=(12, -36, 0), RP=(-1.0, -0.8, -0.3), LP=(0.8, -0.8, 0.0))
    a.key(tr, "in", pel=q, hips=(26, -26, 0), spine=(18, -4, 0), chest=(6, -4, 0), **a.put(POINT, rim, q, 0, (24, 58, 0)))
    a.hold(tr + a.lead, "pel", "hips", "spine", "chest")
    a.touch(tr, POINT, lambda t: rim, before=0.08, after=0.06, hard=0.03, name="under the rim", tol=0.05)
    # three: up with it
    a.key(topen, "in", pel=(x, up(0.76), z - 0.12), RH=(-0.20, 0.12, 0.04), W=(16, 36, 0))
    a.key(topen + 0.13, "out", pel=(x, up(0.90), z - 0.02), hips=(2, -14, 0), spine=(2, -2, 0), chest=(-2, 0, 0), neck=(0, 0, 0), head=(0, 0, 0), RH=(-0.16, 0.26, 0.20), W=(-14, -40, 0))
    return topen


def throw(a, s):
    """The stick grenade from his belt: its cord goes round the knob of the bolt, one jerk; he holds it over the hole and lets go."""
    x, z, t0, tt = s.x, s.z1, s.topen, s.tt
    up = lambda h: (F.DECK + h * s.k) / s.k
    tc = fr(t0 + 0.46)
    name = "weapon_L"
    level(a, t0 + 0.16, t0 + 0.36, "R")
    a.item(0.0, name, False)
    a.item(t0 + 0.27, name, True)
    # the rifle comes across, in the right hand alone; the left one is at the belt
    a.key(t0 + 0.11, shaft=(1, FORE), openL=0.0)
    a.key(t0 + 0.20, LH=(0.20, 0.12, 0.20), LP=(0.9, -0.6, -0.4))
    a.key(t0 + 0.27, shaft=(0, FORE))
    a.key(t0 + 0.27, LH=(0.24, -0.06, 0.04), WL=(30, -60, 0))
    a.key(t0 + 0.34, "smooth", pel=(x, up(0.90), z), hips=(6, -4, 0), spine=(8, 0, 0), chest=(2, 0, 0), neck=(4, 0, 0), head=(6, 0, 0), RH=(-0.18, 0.02, 0.24), W=(60, -10, 0), RP=(-1.0, -0.8, -0.4))
    a.hold(tc + 0.06, "RH", "W", "pel")
    # the end of the handle to the knob, and off
    knob = v3(-0.18, 0.02, 0.24) + euler_deg(-10, 60, 0) @ v3(KNOB)
    d = line(96, -58)
    a.key(tc - 0.05, "smooth", LH=tuple(knob + d * 0.10), WL=(96, -58, 0))
    a.key(tc, LH=tuple(knob + d * 0.10), WL=(96, -58, 0))
    a.key(tc + 0.08, "out", LH=tuple(knob + d * 0.10 + v3(0.26, 0.16, 0.08)), WL=(96, -50, 0), LP=(1.0, -0.4, -0.4))
    # over the hole, like a letter over the slot of the box
    c = s.hat + v3(0, 0.64, -0.04)
    q = (x, up(0.78), z + 0.02)
    a.key(tt - 0.05, "smooth", pel=q, hips=(20, -12, 0), spine=(16, -6, 0), chest=(6, -4, 0), neck=(4, 0, 0), head=(8, 0, 0), LH=tuple((c - v3(q[0], q[1] * s.k, q[2])) / s.k), WL=(0, 76, 0), LP=(0.9, -0.6, 0.0),
          RH=(-0.35, 0.02, 0.02), W=(-10, 4, 0))
    a.hold(tt + 0.06, "pel", "hips", "spine", "chest", "LH", "WL", "RH", "W")
    a.key(tt, openL=0.0)
    a.key(tt + 0.06, openL=1.0)
    g0, G0 = a._base_weapon(tt, *a._pelvis(tt)[:2], name)
    drop = lambda t: (g0 - v3(0, 4.9 * (t - tt) ** 2, 0), G0)
    a.free_weapon(tt, tt + 0.50, drop, name)
    a.item(tt + 0.40, name, False)


def leave(a, s):
    """Over the tail like the others, but clear of the aerial. Behind him it burns; he shoulders the rifle and marches off."""
    x = s.x + 0.18
    tj, tl, te = F._over_the_tail(a, "nobody", None, CALM, x, s.h0, s.z1, s.tt)
    level(a, s.tt + 0.10, s.tt + 0.28, "L")
    level(a, s.tt + 0.26, s.tt + 0.42, "R")
    # turned about, he has his left foot at his left, up here as well as down there. The last step is on top of the rolled
    # tarpaulin; the other foot stays where it is until then
    level(a, s.tt + 0.42, tj, "L", 0.24)
    roll, zl = (x - 0.08, -2.46, 182), a.at("pel", tl)[2]
    for t in (s.tt + 0.28, s.tt + 0.42):
        a.key(t, fL=(x - 0.12, -2.34, 110))
    a.key(tj - 0.04, fL=roll, liftL=(F.DECK + 0.24, 0, 0))
    a.key(tj, fL=roll, liftL=(F.DECK + 0.24, 0, 0))
    a.key(tj + 0.06, legL=0, fL=roll, liftL=(F.DECK + 0.25, 24, 0))
    for t in (s.tt + 0.42, tj - 0.08):
        a.key(t, legR=0, fR=(x + 0.10, -2.16, 180), liftR=(F.DECK, 0, 0))
    a.key(tj + 0.02, legR=0.7)
    for t in (tl - 0.05, te + 0.62):
        a.key(t, fL=(x - 0.10, zl + 0.46, 180))
    for t in (tl - 0.05, te + 0.96):
        a.key(t, fR=(x + 0.10, zl - 0.22, 184))
    # ... and comes down on the knee of it
    a.key(tl + 0.10, "out", liftL=(0, 80, 0))
    a.key(te + 0.12, "out", pel=(x, 0.49, zl - 0.04), liftL=(0, 80, 0))
    a.key(tl - 0.085, liftR=(0.07, 0, 0), liftL=(0.10, 26, 0))
    a.key(s.tt + 0.36, RH=(-0.34, 0.04, 0.10), W=(8, -6, 0), RP=(-0.8, -0.8, -0.6))
    for t in (s.tt + 0.34, tj + 0.05):                 # (the arm close to his body, until he is past it)
        a.key(t, LH=(0.14, 0.16, 0.24), LP=(0.3, -1.0, -0.3))
    t = te + 0.66
    a.key(t, RH=(-0.24, 0.18, 0.28), W=(8, -62, 0), RP=(-0.6, -1.0, 0.1))
    for u in (t + 0.24, t + 0.76, a.length):
        a.key(u, RH=SHOULDER["RH"], W=SHOULDER["W"])
    steady(a)
    return tj, tl, te


# ---------------------------------------------------------------------------------------------------------------------------
# How they are filmed
# ---------------------------------------------------------------------------------------------------------------------------

def film_boss(f, k):
    a, b, m = f.a, f.b, f.m
    tp, th, tu, ts, tf, tg, tk, tr = (m[n] for n in ("parry", "aside", "jaw", "stab", "blow", "thud", "rack", "about"))
    g = 4.0 * max(0.0, k - 1.2)
    h = a.pt("hips", (0, 0, 0), tp)
    # low, from his left: the blow comes down on the rifle over his brow
    f.shot(0.0, tp + 0.24, (v3(2.30 + 0.7 * g, 0.62, h[2] - 0.20), v3(2.15 + 0.7 * g, 0.58, h[2] + 0.42)), f.mix(f.A("head"), f.B("head"), 0.42), (48, 44), "")
    # from his right: aside, and the butt comes up
    f.shot(tp + 0.24, tu + 0.24, (v3(-2.55 - 0.4 * g, 0.80, h[2] + 0.42), v3(-2.30 - 0.4 * g, 0.72, h[2] + 0.62)), f.mix(f.A("head", r=0.3), f.B("head", r=0.3), 0.5), (46, 43), "")
    # over the other's shoulder: a man on guard, as from the book
    f.shot(tu + 0.24, ts - 0.03, (v3(-1.18 * k, 1.34 * k, 1.12 * k), v3(-1.06 * k, 1.34 * k, 1.00 * k)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.30), (44, 40), "a")
    # the thrust, and then nobody moves
    f.shot(ts - 0.03, tf - 0.16, (v3(-2.25 - 0.3 * g, 0.95, -0.42), v3(-1.55 - 0.3 * g, 1.22, -0.36)), f.mix(f.A("head", r=0.35), f.B("chest", (0, 0.10, 0), 0.35), 0.5), (44, 40), "")
    # he fires
    f.shot(tf - 0.16, tg + 0.16, ((-2.85 - 0.4 * g, 0.42, 0.10), (-3.05 - 0.4 * g, 0.36, 0.62)), f.mix(f.A("chest", r=0.35), f.B("chest", r=0.25), 0.62), (52, 50), "b")
    # the bolt
    c = a.pt("chest", (0, 0, 0), tk)
    f.shot(tg + 0.16, tr - 0.34, (c + v3(-1.02, 0.02, 0.92), c + v3(-0.94, 0.06, 0.80)), f.mix(f.A("head", r=0.4), lambda t: a.wpt(0.05, t), 0.45), (40, 37), "a", blur=0.9)
    # right about; he does not look back
    e = a.pt("hips", (0, 0, 0), f.T)
    f.shot(tr - 0.34, f.T, (v3(-0.55, 0.50, e[2] - 1.75), v3(-0.62, 0.55, e[2] - 2.25)), f.mix(f.A("chest", (0, 0.1, 0), 0.4), f.B("chest", r=0.4), 0.08), (40, 37), "a", blur=1.0)
    f.flow(1.16, (tp, 0.24, 0.08, 0.06, 0.14), (th, 0.55, 0.06, 0.03, 0.10), (tu, 0.22, 0.09, 0.05, 0.14), (ts, 0.26, 0.09, 0.05, 0.14), (tf, 0.16, 0.05, 0.10, 0.30), (tk, 0.80, 0.10, 0.08, 0.10))
    wound = b.pt("chest", (0.0, 0.02, 0.135), ts)
    f.ev(0.10, "gasp_b", f.eB(0.1)).ev(tp - 0.24, "swing_b", b.wpt(0.6, tp - 0.24)).ev(tp, "clash", a.wpt(0.21, tp) + v3(0, 0.05, 0), (0.2, 0.6, -0.4), 1.0, 0.07).ev(tp + 0.16, "effort_b", f.eB(tp + 0.2))
    f.ev(th - 0.08, "swing_s", a.wpt(-0.35, th - 0.08), power=0.8).ev(th, "scrape", a.wpt(-0.22, th), (0.8, 0.4, -0.2), 0.8)
    f.ev(tu - 0.12, "swing_s", a.wpt(-0.35, tu - 0.1), power=1.0).ev(tu - 0.06, "effort_a", f.eA(tu)).ev(tu, "butt", b.pt("head", (0, -0.05, 0.10), tu), (0, 1.0, 0.4), 0.9, 0.06).ev(tu + 0.03, "pain_b", f.eB(tu))
    f.ev(tu + 0.72, "clang", b.pt("weapon", (0, 0, 0.3), tu + 0.72))
    f.ev(ts - 0.11, "swing_a", a.wpt(0.9, ts - 0.1), power=0.9).ev(ts, "stab", wound, a.ax("weapon", (0, 0, 1), ts), 0.8, 0.06).ev(ts + 0.04, "gasp_b", f.eB(ts)).ev(ts + 0.38, "grab", a.wpt(0.70, ts + 0.38), power=0.5)
    f.ev(tf, "shot", b.pt("chest", (0.0, 0.02, 0.10), tf), a.ax("weapon", (0, 0, 1), tf), 1.0, 0.10).ev(tf + 0.05, "ko_b", f.eB(tf)).ev(tg, "fall", b.pt("chest", (0, 0, 0), tg) * v3(1, 0, 1), power=1.3)
    f.ev(tk, "rack", a.wpt(0.06, tk) + v3(-0.03, 0.05, 0), (-0.9, 0.7, -0.1))
    f.steps(tr - 0.02)
    f.face(0.0, "b", "pain", 0.35).face(0.35, "b", "shout", 0.6).face(tp, "b", "angry", tu - tp).face(tu, "b", "pain", ts - tu + 0.7).face(ts + 0.7, "b", "pain", tf - ts - 0.6).face(tf + 0.12, "b", "dead", 60.0)
    f.face(0.0, "a", "angry", 5.0)


def film_mini1(f, k):
    from finisher_shots import _faces
    a, b, m = f.a, f.b, f.m
    tp, tb, tc, tg, tk = (m[n] for n in ("past", "butt", "blow", "thud", "rack"))
    # behind his place, until he is no longer there: the blade comes down on it
    f.shot(0.0, tp + 0.12, ((1.02, 1.16, -3.40), (0.72, 1.08, -3.40)), f.mix(f.B("head", r=0.3), f.A("head", r=0.4), 0.36), (44, 41), "b")
    # the butt, from where the other one is stumbling to
    f.shot(tp + 0.12, tb + 0.24, ((0.62, 1.16, -3.85), (0.50, 1.02, -3.70)), f.mix(f.B("head", r=0.3), f.A("head", r=0.4), 0.45), (40, 37), "")
    # he turns round: one shot from the hip
    f.shot(tb + 0.24, tg - 0.05, ((-2.62, 1.18, -3.10), (-2.40, 1.06, -2.95)), f.mix(f.B("chest", r=0.4), f.A("chest", r=0.4), 0.45), (45, 42), "")
    # over the fallen man: the bolt
    f.shot(tg - 0.05, f.T, ((1.72, 0.56, -4.25), (1.46, 0.74, -3.95)), f.mix(f.A("chest", (0, 0.05, 0), 0.5), f.B("hips", r=0.5), 0.42), (42, 33), "a")
    f.flow(1.10, (tp, 0.55, 0.08, 0.04, 0.10), (tb, 0.24, 0.09, 0.05, 0.14), (tc, 0.16, 0.06, 0.08, 0.22), (tk, 0.85, 0.10, 0.05, 0.10))
    f.ev(tp - 0.12, "swing_b", b.wpt(0.7, tp - 0.1), power=1.1).ev(tp - 0.16, "effort_b", f.eB(tp - 0.1)).ev(tp - 0.02, "step", a.pt("foot_L", (0, -0.08, 0), tp), power=0.8)
    f.ev(tb - 0.12, "swing_s", a.wpt(-0.35, tb - 0.1), power=1.0).ev(tb, "butt", b.pt("neck", (0, 0.03, -0.06), tb), (0.2, -0.6, -0.8), 0.8, 0.06).ev(tb + 0.03, "pain_b", f.eB(tb))
    f.ev(tc - 0.34, "effort_b", f.eB(tc - 0.3), power=0.7)
    f.ev(tc, "shot", b.pt("chest", (0.02, 0.02, 0.10), tc), a.ax("weapon", (0, 0, 1), tc), 1.0, 0.09).ev(tc + 0.04, "ko_b", f.eB(tc))
    f.ev(tc + 0.52, "clang", b.pt("weapon", (0, 0, 0.3), tc + 0.52)).ev(tg, "fall", b.pt("chest", (0, 0, 0), tg) * v3(1, 0, 1), power=0.9)
    f.ev(tk, "rack", a.wpt(0.06, tk) + v3(0, 0.05, 0), (-0.6, 0.7, -0.6))
    _faces(f, tc, tc + 0.10, 0.4)
    f.face(tb, "b", "pain", 0.45)


def film_mini2(f, k):
    from finisher_shots import _faces
    a, b, m = f.a, f.b, f.m
    tp, th, tg, ti, tx = (m[n] for n in ("parry", "sweep", "thud", "blow", "pull"))
    # from his right: the blade goes down past him
    f.shot(0.0, tp + 0.16, ((-2.55, 1.02, -1.75), (-2.35, 0.92, -1.55)), f.mix(f.B("chest", r=0.35), f.A("chest", r=0.35), 0.50), (46, 43), "")
    # on the ground, where the butt goes
    f.shot(tp + 0.16, tg - 0.06, ((-2.10, 0.36, -0.62), (-2.20, 0.44, -0.16)), f.mix(f.B("hips", r=0.4), f.A("hips", r=0.4), 0.42), (50, 48), "")
    # beside the fallen man: he comes after him, and down
    f.shot(tg - 0.06, tx - 0.10, ((-1.95, 0.50, 1.55), (-1.70, 0.58, 1.42)), f.mix(f.A("chest", r=0.4), f.B("chest", r=0.4), 0.48), (46, 41), "b")
    # out again, and on guard for the next one
    f.shot(tx - 0.10, f.T, ((-0.34, 0.46, 2.55), (-0.22, 0.62, 2.35)), f.mix(f.A("chest", (0, 0.08, 0), 0.4), f.B("chest", r=0.4), 0.25), (40, 36), "a")
    f.flow(1.12, (tp, 0.40, 0.07, 0.03, 0.09), (th, 0.26, 0.08, 0.10, 0.14), (ti, 0.20, 0.08, 0.07, 0.18), (tx, 0.75, 0.10, 0.05, 0.10))
    f.ev(0.10, "gasp_b", f.eB(0.1)).ev(tp - 0.12, "swing_b", b.wpt(0.7, tp - 0.1), power=0.9).ev(tp - 0.10, "effort_b", f.eB(tp - 0.1)).ev(tp, "clash", a.wpt(0.36, tp), (0.6, 0.2, -0.4), 0.7, 0.04)
    f.ev(tp + 0.06, "scrape", a.wpt(0.5, tp + 0.06), (0.7, -0.4, 0.2), 0.6)
    f.ev(th - 0.12, "swing_s", a.wpt(-0.35, th - 0.1), power=0.9).ev(th, "bash", b.pt("shin_L", (0, -0.26, 0), th), (0.2, 0.4, -1.0), 0.7, 0.05).ev(th + 0.05, "gasp_b", f.eB(th))
    f.ev(tg, "fall", b.pt("chest", (0, 0, 0), tg) * v3(1, 0, 1), power=1.0).ev(tg + 0.02, "pain_b", f.eB(tg)).ev(tg + 0.12, "clang", b.pt("weapon", (0, 0, 0.3), tg + 0.12))
    f.ev(ti - 0.10, "swing_a", a.wpt(0.9, ti - 0.1), power=0.8).ev(ti, "stab", b.pt("chest", (-0.02, 0.03, 0.13), ti), a.ax("weapon", (0, 0, 1), ti), 0.9, 0.09).ev(ti + 0.04, "ko_b", f.eB(ti))
    f.ev(tx + 0.03, "pull", b.pt("chest", (-0.02, 0.03, 0.13), tx), -a.ax("weapon", (0, 0, 1), tx), 0.5)
    f.steps(0.0, tp)
    f.steps(th + 0.12, ti)
    _faces(f, ti, ti + 0.25, 0.3)
    f.face(tp, "b", "angry", th - tp).face(th, "b", "pain", ti - th + 0.25)


def film_rider(f, k):
    from finisher_shots import _faces
    a, b, m = f.a, f.b, f.m
    th, tg, ti, tx = (m[n] for n in ("hook", "thud", "blow", "pull"))
    # from behind him, low: a man on a horse, and the arm goes up
    f.shot(0.0, th - 0.14, ((0.66, 0.50, -3.95), (0.52, 0.56, -3.65)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.25), 0.62), (46, 43), "b")
    # the bayonet goes in under it, and out of the saddle he comes, over the rifle
    f.shot(th - 0.14, tg + 0.26, ((-2.80, 1.12, -1.20), (-2.65, 0.66, -1.45)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.25), 0.5), (43, 46), "")
    # over the fallen man: down ...
    f.shot(tg + 0.26, ti + 0.30, ((0.45, 0.58, -0.52), (0.30, 0.48, -0.58)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.36), (46, 42), "")
    # ... and out again, on guard
    f.shot(ti + 0.30, f.T, ((-1.85, 0.42, -1.40), (-1.66, 0.50, -1.34)), f.mix(f.A("chest", (0, 0.06, 0), 0.4), f.B("chest", r=0.4), 0.16), (44, 38), "a", blur=0.8)
    f.flow(1.12, (th, 0.26, 0.08, 0.05, 0.14), (ti, 0.19, 0.10, 0.06, 0.18), (tx, 0.75, 0.10, 0.05, 0.10))
    rib = b.pt("chest", (0.125, 0.05, 0.03), th)
    f.ev(0.18, "effort_b", f.eB(0.2)).ev(th - 0.12, "swing_a", a.wpt(0.9, th - 0.1), power=0.9).ev(th, "hook", rib, a.ax("weapon", (0, 0, 1), th), 0.9, 0.06).ev(th + 0.03, "pain_b", f.eB(th))
    f.ev(m["bolt"], "bolt").ev(tg, "fall", b.pt("chest", (0, 0, 0), tg) * v3(1, 0, 1), power=1.1).ev(tg + 0.03, "gasp_b", f.eB(tg)).ev(th + 0.75, "clang", b.pt("weapon", (0, 0, 0.3), th + 0.75))
    f.ev(ti - 0.10, "swing_a", a.wpt(0.9, ti - 0.1), power=0.8).ev(ti, "stab", b.pt("chest", (0.02, 0.05, 0.13), ti), a.ax("weapon", (0, 0, 1), ti), 0.9, 0.09).ev(ti + 0.04, "ko_b", f.eB(ti))
    f.ev(tx + 0.03, "pull", b.pt("chest", (0.02, 0.05, 0.13), tx), -a.ax("weapon", (0, 0, 1), tx), 0.5)
    f.steps(0.0, th)
    f.steps(tg + 0.05, ti)
    _faces(f, ti, ti + 0.25, 0.0)
    f.face(th, "b", "pain", ti - th + 0.25)


def film_car(f, k):
    a, m = f.a, f.m
    tj, t1, t2, tb, topen, tt, toff, tl, te = (m[n] for n in ("leap", "cans", "roof", "hatch", "open", "charge", "off", "land", "boom"))
    tr, tc = fr(tb + 0.36), fr(topen + 0.46)
    hat = v3(F.HATCH)
    # beside the car's tail, low: the bayonet comes first
    f.shot(0.0, t1 - 0.08, ((1.00, 0.32, -4.10), (1.20, 0.46, -4.35)), f.A("chest", (0, -0.12, 0), 0.3), (56, 54), "a")
    # from beside the turret: the bayonet and then a mask come up over the edge
    f.shot(t1 - 0.08, t2 + 0.26, ((0.92, 2.84, -0.72), (1.06, 2.78, -0.62)), f.A("chest", (0, 0.04, 0), 0.35), (50, 54), "a")
    # across the roof: the butt on the lock, the bayonet under the rim, over with it
    f.shot(t2 + 0.26, topen + 0.12, ((-2.62, 2.84, -1.36), (-2.42, 2.74, -1.16)), f.mix(f.A("chest", (0, 0.05, 0), 0.35), lambda t: hat, 0.26), (52, 48), "a")
    # the cord on the bolt; his hand goes out over the hole, and opens
    f.shot(topen + 0.12, tt + 0.28, ((-1.44, 3.18, -0.94), (-1.84, 2.92, -0.76)), (f.A("chest", (0, 0.09, 0), 0.3), f.mix(f.A("chest", (0, 0.05, 0), 0.3), lambda t: hat, 0.32)), (44, 52), "a", blur=0.9)
    # off the tail
    f.shot(tt + 0.28, tl + 0.04, ((2.30, 0.72, -5.35), (2.45, 0.48, -6.15)), f.mix(f.A("chest", r=0.3), lambda t: v3(0, 1.4, -2.9), 0.12), (54, 50), "a")
    # behind his back it goes up
    f.shot(tl + 0.04, te + 0.60, ((-1.30, 0.48, -7.85), (-1.36, 0.56, -8.15)), f.mix(f.A("chest", r=0.35), lambda t: v3(0, 1.9, -2.0), 0.24), (46, 44), "a", hand=1.6, blur=0.5)
    # the rifle on his shoulder, and off he marches
    f.shot(te + 0.60, f.T, ((-0.26, 1.04, -9.55), (-0.24, 1.22, -9.35)), f.mix(f.A("chest", (0, 0.08, 0), 0.4), lambda t: v3(0, 1.9, -2.0), 0.14), (33, 30), "a", blur=0.9)
    f.flow(1.16, (t1 - 0.12, 0.75, 0.10, 0.06, 0.10), (tb, 0.28, 0.08, 0.04, 0.12), (tr, 0.60, 0.06, 0.05, 0.06), (tc, 0.60, 0.10, 0.06, 0.10), (tt + 0.04, 0.55, 0.08, 0.08, 0.12), (toff + 0.28, 0.50, 0.14, 0.12, 0.12),
           (te, 0.18, 0.06, 0.12, 0.34))
    f.ev(t1, "roof", a.pt("foot_R", (0, 0, 0), t1), power=0.7).ev(t2, "roof", a.pt("foot_L", (0, 0, 0), t2), power=1.0)
    f.ev(tb - 0.12, "swing_s", a.wpt(-0.35, tb - 0.1), power=1.0).ev(tb, "hatch", a.wpt(-0.40, tb), (0, 1, 0), 1.0, 0.06).ev(tr, "hook", a.wpt(POINT, tr), (0, 0.6, -0.8), 0.6).ev(topen - 0.04, "open", hat, (-0.4, 1, 0.3))
    f.ev(tc, "cord", a.pt("hand_L", (0, -0.09, 0), tc)).ev(tt + 0.36, "drop", hat)
    f.ev(toff + 0.04, "roof", a.pt("foot_L", (0, 0, 0), toff), power=0.6).ev(tl, "land", a.pt("hips", (0, 0, 0), tl) * v3(1, 0, 1), power=1.2).ev(te, "boom", (0, 1.6, 0), (0, 0, -1), 1.0, 0.0)
    f.steps(0.0, tj + 0.02)
    f.steps(te + 0.5)
    f.face(0.0, "a", "angry", 5.0)
