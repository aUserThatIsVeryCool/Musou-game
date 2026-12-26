"""The finishers of the Houndmaster (Radek Wolny): his chain catches, his dog Nine holds, and then all of the chain comes down. See
gen_finishers.py (OWN) for what a module like this holds, finisher_rig.py for the channels and finisher_shots.py for the films.

The chain leaves his right fist and goes where `swing` sends it (chain_anim: directions on the stage) or lies along a line of
`Lay`: between his fists, across a back. Nine is `a.pet` (finisher_rig.Pet): a path and her own clips. Her mouth is MOUTH from
where she stands.
"""
import math

import numpy as np

import gen_finishers as F
from chain_anim import along, direction
from finisher_rig import Act, Pet, look_matrix, rad, window
from gen_finishers import fr, last_blow, lie_back, rig, throw_weapon
from glb import normalize, rot_y, v3

READY = dict(RH=(-0.38, 0.04, 0.02), W=(-8, 74, 0), RP=(-0.7, -0.9, -0.5))            # the chain hangs at his side
SLEEVE = dict(armL=0, LH=(0.14, 0.34, 0.40), LP=(0.8, -0.9, 0.2), openL=0.2)          # the padded arm before him
MOUTH = {"tug": (0.0, 0.50, 0.54), "attack": (0.0, 0.86, 0.98)}                        # where her teeth are (attack: as they close)
PAT = v3(0.0, 1.02, 0.17)                                                              # ... and the top of her head while she sits


class Lay:
    """Lines the chain lies along, each for its time: on(from, to, fn(t, hand) -> points, seconds to get there, to leave)."""

    def __init__(self):
        self.parts = []

    def on(self, t0, t1, fn, a=0.08, b=0.12):
        self.parts.append((t0, t1, fn, a, b))
        return self

    def __call__(self, t, hand):
        got = [(window(t, t0 - a, t0, t1, t1 + b), fn, t0, t1) for t0, t1, fn, a, b in self.parts]
        got = [g for g in got if g[0] > 0.0]
        if not got:
            return None, 0.0
        s = sum(g[0] for g in got)
        return sum(along(np.asarray(fn(min(max(t, t0), t1 + 9.0), hand), float), 49) * w for w, fn, t0, t1 in got) / s, min(1.0, max(g[0] for g in got))


def swing(a, *keys, yaw=0.0, arm=True):
    """The chain's end goes this way: (time, yaw, pitch, metres[, ease]) from his chest, on the stage; pitch 90 is over his head, more
    is behind it. The fist goes with it as far as an arm reaches."""
    a.whip = sorted(getattr(a, "whip", None) or []) + list(keys)
    if arm:
        for key in keys:
            t, y, p = key[:3]
            e = key[4] if len(key) > 4 else "smooth"
            y -= yaw
            d = direction(y, p)
            h = v3(0.0, 0.44, 0.04) + d * 0.52
            if h[2] < 0.05 and h[1] < 0.80:                       # not through his own back: past his right side
                h[0] = min(h[0], -0.36)
            s = v3(-0.17, 0.49, 0.0)
            o = h - s
            n = float(np.linalg.norm(o))
            h = s + o * min(1.0, 0.56 / n)
            a.key(t, e, RH=tuple(h), W=(y, -p, 0), RP=(-0.9, -0.5, -0.4))
    return a


def way_to(a, p, pel, beyond=0.0, turn=0.0):
    """(yaw, pitch, reach) that brings the chain's end to p, for a pelvis at pel."""
    c = v3(pel[0], pel[1] * a.rig.k + 0.36 * a.rig.k, pel[2] + 0.04)
    d = v3(p) - c
    n = float(np.linalg.norm(d))
    return math.degrees(math.atan2(d[0], d[2])) + turn, math.degrees(math.asin(d[1] / n)), n / a.rig.k + beyond


def dog_at(p, yaw, clip="tug", low=0.0):
    """Where she stands when her teeth are at p: (x, y, z, yaw), never under the ground."""
    m = v3(MOUTH[clip])
    q = v3(p) - rot_y(rad(yaw)) @ m
    return float(q[0]), max(low, float(q[1])), float(q[2]), float(yaw)


def sits(a, t0, x, z, yaw):
    """She trots to his left side and sits there."""
    p = a.pet
    p.key(t0, x, z, yaw, e="smooth")
    p.play(t0 - 0.10, "sit", 0.0, 1.0, 0.25)


# ---------------------------------------------------------------------------------------------------------------------------
# The bosses: caught, disarmed, held - and all five metres of it
# ---------------------------------------------------------------------------------------------------------------------------

CATCH = {"brask": (0.45, 0.38, 0.0), "general": (1.07, 0.42, 0.85), "commodore": (0.20, 0.38, 0.0), "strahl": (0.70, 0.47, 0.85)}      # hammers: below the head (metres along the shaft, from it to his
# hips, how far behind he waits until the first swing is past)


def boss(victim):
    T = 6.6
    a, b = Act(rig("radek"), T), Act(rig(victim), T, breath=2.0)
    k, ka = b.rig.k, a.rig.k
    q = F.BOSS[victim]
    tp = fr(0.77)                                   # the blow stops in the chain between his fists
    tt = fr(tp + 0.42)                              # torn out of his hand
    tn = fr(tt + 0.42)                              # Nine has his arm
    tl = fr(tn + 0.66)                              # the chain across his jaw
    tk = fr(tl + 0.40)                              # down on his knees
    tb = fr(tk + 1.16)                              # all of it
    tg = fr(tb + 0.34)
    last_blow(b, tp)
    u, side, back = CATCH.get(victim, (q["u"], 0.36, 0.0))
    # -- the boss ---------------------------------------------------------------------------------------------------------
    b.key(tp + 0.05, "out", W=(q["hit"][0] + 4, q["hit"][1] - 6, 0))
    for i, dz in enumerate((-0.43, -0.40)):
        b.key(tp + 0.13 + 0.12 * i, pel=(0.02 * k, 0.81, dz * k), hips=(16 + 2 * i, 13, 2), spine=(16, 11, 3), W=(q["hit"][0] + 2, q["hit"][1], 0))
    b.key(tt - 0.24, shaft=b.at("shaft", tt - 0.24))
    b.key(tt - 0.10, shaft=(0, 0.3))
    b.hold(tt - 0.06, "RH", "W", "LH", "chest", "neck", "head", "pel", "hips", "spine")
    # it goes up and over the old man's shoulder, and he a step with it
    b.key(tt + 0.10, "out", RH=(-0.06, 0.58, 0.52), W=(-12, -38, 0), pel=(0.0, 0.84, -0.46 * k), hips=(16, 12, 0), spine=(8, 8, 0), chest=(0, 8, 0), neck=(-8, 0, 0), head=(-10, -10, 0), LH=(0.40, 0.18, 0.10),
          RP=(-1.0, -0.5, 0.0))
    b.step(tt + 0.04, tt + 0.24, "R", 0.18 * k, -0.42 * k, 170, h=0.05)
    # empty hands; he comes up, and there is a dog
    b.key(tn - 0.04, "smooth", pel=(0.03 * k, 0.88, -0.40 * k), hips=(4, -12, 0), spine=(4, -8, 0), chest=(-2, -10, 0), neck=(0, -14, 0), head=(0, -20, 0), RH=(-0.44, 0.34, 0.22), LH=(0.34, 0.34, 0.26), RP=(-1.0, -0.6, 0.0), openL=0.8)
    b.hold(tn + b.lead)
    b.key(tn + 0.12, "snap", pel=(0.10 * k, 0.84, -0.38 * k), hips=(8, -20, 12), spine=(10, -10, 16), chest=(6, -6, 12), neck=(0, -10, -6), head=(4, -24, 4), RH=(-0.56, 0.16, 0.12), LH=(0.44, 0.42, 0.10), RP=(-1.0, -0.2, 0.0))
    b.step(tn + 0.04, tn + 0.26, "R", 0.38 * k, -0.30 * k, 156, h=0.05)
    # she pulls; he tries to shake her off
    b.key(tn + 0.34, "smooth", pel=(0.17 * k, 0.78, -0.34 * k), hips=(18, -20, 12), spine=(16, -8, 14), chest=(8, 0, 8), RH=(-0.50, -0.06, 0.14), LH=(0.40, 0.30, 0.26), head=(10, -26, 0))
    b.key(tl - 0.10, "smooth", pel=(0.11 * k, 0.82, -0.36 * k), hips=(10, -8, 6), spine=(10, 0, 6), chest=(2, 4, 4), neck=(-4, 6, 0), head=(-4, 6, 0), RH=(-0.50, 0.00, 0.18), LH=(0.36, 0.50, 0.30))
    b.hold(tl + b.lead)
    # the head goes round, and the knees go
    b.key(tl + 0.11, "snap", hips=(4, -26, 10), spine=(4, -18, 12), chest=(2, -18, 12), neck=(-2, -16, 14), head=(-6, -34, 16), LH=(0.46, 0.26, 0.10), RH=(-0.50, -0.02, 0.12), pel=(0.16 * k, 0.80, -0.32 * k))
    xk, zk = 0.18 * k, -0.52 * k
    F.knees(b, tk, xk, zk, 180, h=0.52, e="in", hips=(18, -6, 4), spine=(24, 0, 6), chest=(14, 0, 4), neck=(12, 0, 0), head=(16, -10, 6), LH=(0.22, -0.18, 0.20), RH=(-0.46, -0.04, 0.16), shaft=(0, 0.3))
    F.knees(b, tk + 0.10, xk, zk, 180, h=0.47, e="out", hips=(24, -6, 4), spine=(28, 0, 6), chest=(16, 0, 4), neck=(14, 0, 0), head=(20, -10, 6), LH=(0.22, -0.18, 0.20), RH=(-0.46, -0.02, 0.18))
    F.knees(b, tk + 0.50, xk, zk, 180, h=0.51, hips=(14, -14, 8), spine=(20, -4, 8), chest=(10, 0, 4), neck=(6, 0, 0), head=(4, -14, 4), LH=(0.24, -0.10, 0.20), RH=(-0.48, 0.00, 0.16))
    # she lets go; he looks up
    F.knees(b, tb - 0.20, xk, zk, 180, h=0.53, hips=(4, -2, 0), spine=(10, 0, 0), chest=(4, 0, 0), neck=(-6, 0, 0), head=(-16, 0, 0), LH=(0.28, 0.12, 0.28), RH=(-0.32, 0.10, 0.24), openL=0.8)
    b.hold(tb + 0.01)
    # flat
    zf = zk - 0.40 * k
    F.fall_prone(b, tb + 0.02, xk - 0.02, zf, 180, tg - tb - 0.02, turn=44, side=6)
    b.key(0, breath=1.0)
    b.key(tb, breath=1.0)
    b.key(tb + 0.1, breath=0.0)
    to = fr(tt + 0.10)                              # out of his hand
    throw_weapon(b, to, to + 1.10, (-2.10, 0.05 * k, -5.0), look_matrix((-0.5, 0.0, 0.8)), top=2.1, turns=-1.0, axis=(1, 0, 0))
    b.other = a
    b.solve()
    # -- Radek ------------------------------------------------------------------------------------------------------------
    lay = a.lay = Lay()
    p = b.wpt(u, tp)
    bar = lambda t: b.ax("weapon", (0, 0, 1), t)
    d = bar(tp)
    away = normalize(np.cross(d, v3(0, 1, 0)))                  # the way the blow goes, level
    away = away if away[2] < 0 else -away
    room = 0.05 if victim == "commodore" else 0.0               # (iron as thick as a wrist)
    def fist(s, t):
        d = bar(t)
        up = v3(0.10, 1.0, -0.15) - d * float(d @ v3(0.10, 1.0, -0.15))
        return b.wpt(u, t) + normalize(up) * (0.19 + room if s > 0 else -0.20 - room) - away * 0.07
    xh, zh = p[0] + away[0] * side, p[2] + away[2] * side           # he turns to it: the steel goes by in front of his chest
    a.pose(0.0, {}, at=(xh - 0.10 * back, zh - back), yaw=6)
    a.key(0.0, **READY, **SLEEVE)
    if back:                                                         # out of the way of the first swing, then into the second
        a.key(0.22, pel=a.at("pel", 0.0))
        a.step(0.22, 0.46, "L", xh + 0.10, zh - 0.26, 12, h=0.07)
        a.step(0.42, tp - 0.06, "R", xh - 0.22, zh - 0.18, -24, h=0.07)
    else:
        a.step(tp - 0.42, tp - 0.20, "R", xh - 0.22, zh - 0.18, -24, h=0.05)
    a.step(tp - 0.22, tp, "L", xh + 0.21, zh + 0.17, 16, h=0.05)
    a.key(tp - 0.26, "smooth", pel=(xh - 0.02, 0.92, zh - 0.02 - 0.36 * back), hips=(2, 2, 0), spine=(2, 6, 0), chest=(-2, 6, 0), RH=(-0.06, 0.54, 0.40) if victim != "commodore" else (-0.12, 0.48, 0.24), W=(40, -40, 0), LH=(0.24, 0.28, 0.42), RP=(-0.7, 0.9, 0.0), LP=(0.6, -1.0, 0.0), openL=0.0)
    a.key(tp, "in", pel=(xh, 0.90, zh), hips=(2, 16, 0), spine=(3, 12, 0), chest=(0, 12, 0))
    a.pin_weapon(tp, tt - 0.07, lambda t: (fist(1, t), None), a=0.14, b=0.10)          # the right fist above it, the left one below
    a.pin_hand("L", tp, tt - 0.07, lambda t: (fist(-1, t), None), a=0.14, b=0.10, name="left fist", tol=0.06)
    a.key(tp + 0.08, "out", pel=(xh - 0.02, 0.85, zh - 0.01), hips=(5, 18, 0), spine=(4, 12, 0), chest=(0, 12, 0), neck=(-2, 0, 0), head=(-2, 0, 0))
    a.key(tt - 0.10, "smooth", pel=(xh, 0.84, zh + 0.02), hips=(5, 20, 0), spine=(4, 12, 0), RP=(-0.7, 0.9, 0.0))
    # up with it, over his right shoulder, and out of the man's hand
    a.key(to - 0.02, "smooth", pel=(xh, 0.93, zh - 0.02), hips=(-6, 4, 0), spine=(-8, 2, 0), chest=(-10, 0, 0), neck=(-6, 0, 0), head=(-6, 0, 0), RH=(-0.12, 0.86, 0.28), LH=(0.12, 0.66, 0.40), W=(-10, -40, 0))
    a.step(to - 0.14, to + 0.06, "R", xh - 0.26, zh - 0.42, -40, h=0.06)
    a.key(to + 0.13, "out", pel=(xh - 0.04, 0.84, zh - 0.16), hips=(2, -36, 0), spine=(4, -16, 0), chest=(-2, -14, 0), neck=(0, 22, 0), head=(0, 24, 0), RH=(-0.44, 0.56, -0.08), W=(-150, 20, 0), RP=(-1.0, -0.4, -0.5),
          LH=(0.02, 0.44, 0.38), LP=(0.9, -0.7, 0.2))

    def between(t, hand):
        l = a.pt("hand_L", (0, -0.075, 0.0), t)
        w = window(t, tp - 0.04, tp, to - 0.03, to + 0.04)
        m = (hand + l) / 2 * (1 - w) + (b.wpt(u, t) + away * 0.03) * w if w > 0.0 else (hand + l) / 2      # the blade stands in it
        return [hand, m, l, l + v3(0.05, -0.16, -0.04), l + v3(0.07, -0.55, -0.05)]
    lay.on(tp - 0.12, to + 0.08, between, a=0.16, b=0.16)
    # "Nine!"
    a.key(tn - 0.16, "snap", LH=(0.04, 0.46, 0.60), LP=(1.0, -0.6, 0.0), openL=1.0, pel=(xh - 0.08, 0.84, zh - 0.10), hips=(6, -24, 0), spine=(6, -8, 0), chest=(0, -8, 0), neck=(0, 14, 0), head=(0, 18, 0))
    a.key(tn + 0.06, LH=(0.06, 0.44, 0.58))
    # across his jaw, from his left
    jaw = lambda t: b.pt("head", (0.085, 0.00, 0.045), t)
    xl, zl = xh - 0.16, zh - 0.46
    j = jaw(tl)
    pl = (xl + 0.04, 0.86, zl + 0.04)
    y, pi, r = way_to(a, j, pl)
    a.step(tn - 0.02, tn + 0.18, "L", xl + 0.18, zl + 0.20, 6, h=0.05)
    a.step(tn + 0.16, tn + 0.34, "R", xl - 0.24, zl - 0.26, -40, h=0.05)
    a.key(tl - 0.28, "smooth", pel=(xl - 0.04, 0.84, zl - 0.06), yaw=0, hips=(4, -40, 0), spine=(4, -14, 0), chest=(-2, -14, 0), neck=(0, 22, 0), head=(0, 26, 0), LH=(0.18, 0.36, 0.42), openL=0.4)
    a.key(tl, "in", pel=pl, hips=(8, 8, 0), spine=(8, 6, 0), chest=(2, 6, 0), neck=(0, -4, 0), head=(0, -6, 0), LH=(0.40, 0.10, 0.10), LP=(0.8, -0.8, -0.6))
    a.key(tl + 0.13, "out", hips=(10, 30, 0), spine=(8, 14, 0), chest=(4, 12, 0), neck=(0, -14, 0), head=(0, -18, 0))
    swing(a, (tl - 0.36, -40, -70, 0.9), (tl - 0.24, -134, -8, 2.2), (tl - 0.10, y - 62, 2, r * 0.92, "lin"), (tl, y, pi, r, "lin"), (tl + 0.07, y + 46, pi + 5, r - 0.34, "lin"), (tl + 0.18, 122, 14, 2.6, "out"))
    lay.on(tl, tl, lambda t, h: [h, (h + jaw(t)) / 2 + v3(-0.03, -0.02, 0.0), jaw(t)], a=0.05, b=0.05)
    # back, and it goes round over his head: once, twice
    zb = zk - 3.05 * ka
    zs = lambda i: zl + (zb - zl) * i / 3.0
    xb = 0.10
    a.step(tl + 0.16, tl + 0.38, "L", xl + 0.14, zs(1) + 0.10, 8, h=0.06)
    a.step(tl + 0.38, tl + 0.62, "R", xb - 0.22, zs(2) - 0.14, -30, h=0.06)
    a.step(tl + 0.62, tl + 0.86, "L", xb + 0.12, zs(3) + 0.06, 6, h=0.06)
    a.step(tl + 0.84, tl + 1.04, "R", xb - 0.22, zs(3) - 0.40, -34, h=0.05)
    a.key(tl + 0.40, "smooth", pel=(xl + 0.02, 0.90, zs(1)), hips=(0, 6, 0), spine=(-2, 2, 0), chest=(-4, 0, 0), neck=(2, 0, 0), head=(4, 0, 0), LH=(0.42, 0.20, 0.16), openL=0.6)
    a.key(tl + 0.70, "smooth", pel=(xb, 0.90, zs(2)), hips=(-2, -8, 0), spine=(-2, -2, 0))
    a.key(tb - 0.52, "smooth", pel=(xb, 0.92, zs(3) - 0.10), hips=(-2, -4, 0), spine=(-4, 0, 0), chest=(-6, 0, 0))
    turn = lambda t: 122.0 + 1250.0 * (t - tl - 0.18)
    ring = [(tl + 0.18 + 0.12 * i, turn(tl + 0.18 + 0.12 * i), 22 + 3 * math.sin(i), 2.6 + min(1.5, 0.26 * i), "lin") for i in range(1, 40) if tl + 0.18 + 0.12 * i < tb - 0.42]
    swing(a, *ring, arm=False)
    for i in range(int((tb - 0.42 - tl - 0.18) / 0.06)):
        t = tl + 0.24 + 0.06 * i
        g = rad(turn(t))
        a.key(t, "lin", RH=(-0.14 + 0.13 * math.sin(g), 0.94, 0.10 + 0.13 * math.cos(g)), W=(turn(t), -24, 0), RP=(-1.0, 0.0, -0.2))
    # behind him, over him, down
    e = turn(tb - 0.44)
    base = 360.0 * math.floor(e / 360.0)
    shoulder = lambda t: b.pt("chest", (0.075, 0.175, -0.05), t)
    pb = (xb, 0.76, zb + 0.34)
    s0 = shoulder(tb)
    y, pi, r = way_to(a, s0, pb)
    swing(a, (tb - 0.34, base + 180 + y, 30, 4.1, "lin"), arm=False)
    swing(a, (tb - 0.3399, base + y, 150, 4.1, "lin"), (tb - 0.20, base + y, 112, 4.4, "lin"), (tb - 0.09, base + y, 52, 4.6, "lin"), (tb, base + y, pi, r + 0.55, "lin"), (tb + 0.12, base + y, pi - 12, r + 0.5, "out"), (tb + 0.60, base + y, -24, r), yaw=base, arm=False)
    a.key(tb - 0.42, W=(e, -24, 0))
    a.key(tb - 0.34, "smooth", RH=(-0.18, 0.96, -0.12), W=(base + 180 + y, -40, 0))
    a.key(tb - 0.3399, "lin", RH=(-0.18, 0.96, -0.12), W=(y, -140, 180))              # (the same, the other way to say it)
    a.key(tb - 0.20, "smooth", RH=(-0.18, 0.98, -0.02), W=(y, -110, 180), RP=(-1.0, 0.0, 0.0), pel=(xb, 0.96, zb + 0.02), hips=(-10, -16, 0), spine=(-12, -6, 0), chest=(-12, -6, 0), neck=(6, 6, 0), head=(8, 10, 0), LH=(0.30, 0.52, 0.36))
    a.step(tb - 0.22, tb - 0.02, "L", xb + 0.14, zb + 0.72, 4, h=0.08)
    a.key(tb, "in", RH=(-0.06, 0.44, 0.52), W=(y, 4, 180), RP=(-0.9, -0.6, 0.0), pel=pb, hips=(26, 12, 0), spine=(22, 8, 0), chest=(10, 8, 0), neck=(-14, -4, 0), head=(-16, -8, 0), LH=(0.42, -0.04, -0.10), LP=(0.8, -0.6, -0.8))
    a.key(tb + 0.12, "out", RH=(-0.04, 0.16, 0.54), W=(y, 18, 180), pel=(xb, 0.70, zb + 0.38), hips=(32, 16, 0), spine=(26, 8, 0))
    a.key(tb + 0.62, "smooth", RH=(-0.08, 0.12, 0.52), W=(y, 18, 180), pel=(xb, 0.73, zb + 0.36), hips=(26, 12, 0), spine=(20, 6, 0))

    def across(t, hand):                                        # over his shoulder and down his back
        s1, s2, s3 = b.pt("chest", (0.075, 0.175, -0.04), t), b.pt("chest", (0.05, 0.02, -0.20), t), b.pt("hips", (0.02, 0.05, -0.22), t)
        s1, s2, s3 = (v3(q[0], max(q[1], 0.03), q[2]) for q in (s1, s2, s3))
        o = normalize((s3 - hand) * v3(1, 0, 1))
        m = (hand + s1) / 2
        low = hand[1] * 0.5 + s1[1] * 0.5 - 0.10
        return [hand, v3(m[0], max(0.05, low), m[2]), s1, s2, s3, v3(s3[0], max(0.03, s3[1] - 0.20), s3[2]) + o * 0.32]
    lay.on(tb, tb + 0.86, across, a=0.055, b=0.30)
    # he hauls it in; she comes to his side
    a.key(tb + 1.12, "smooth", pel=(xb - 0.02, 0.90, zb + 0.20), hips=(6, -18, 0), spine=(6, -6, 0), chest=(0, -6, 0), neck=(0, 8, 0), head=(4, 10, 0), RH=(-0.42, 0.10, -0.04), W=(-10, 50, 0), RP=(-0.8, -0.8, -0.6), LH=(0.30, 0.02, 0.16), LP=(0.8, -0.8, -0.6), openL=0.4)
    a.step(tb + 0.96, tb + 1.24, "R", xb - 0.20, zb + 0.06, -24, h=0.05)
    te = tb + 1.62
    a.key(te, "smooth", pel=(xb, 0.965, zb + 0.24), yaw=0, hips=(2, -2, 0), spine=(3, 0, 0), chest=(-2, 0, 0), **READY)
    a.step(tb + 1.26, tb + 1.52, "L", xb + 0.12, zb + 0.30, 14, h=0.05)
    a.led = [(0.0, 0.0), (tl - 0.36, 0.0), (tl - 0.24, 1.0), (tb + 0.55, 1.0), (tb + 0.95, 0.0)]
    a.coil = [(0.0, 0.66), (tb + 0.9, 1.5), (te - 0.1, 0.66)]
    # -- Nine -------------------------------------------------------------------------------------------------------------
    dog = a.pet = Pet()
    dog.key(0.0, xh + 1.00, zh - 0.30, -8).play(0.0, "idle", 0.2)
    dog.play(0.10, "bark", 0.05).play(0.78, "bark", 0.05, 1.1)
    dog.key(tt + 0.02, xh + 1.00, zh - 0.24, -8)
    dog.play(tt + 0.02, "run", 0.0, 1.0, 0.08)
    arm = lambda t: b.pt("forearm_R", (0.0, -0.17, 0.0), t)
    g = arm(tn)
    dog.key(tn - 0.20, g[0] + 0.98, g[2] - 0.62, -58, 0.0, "in")
    dog.play(tn - 0.22, "attack", 0.10, 1.1, 0.06)

    def hang(t):
        w = window(t, tn, tn + 0.12, 99, 100)
        yaw = -62 - 24 * w
        m = {c: v3(MOUTH[c]) for c in MOUTH}
        o = m["attack"] * (1 - w) + m["tug"] * w
        x = arm(t) - rot_y(rad(yaw)) @ o
        return float(x[0]), max(0.0, float(x[1])), float(x[2]), yaw
    toff = tb - 0.44
    dog.pin(tn, toff, hang, a=0.14, b=0.16)
    dog.play(tn + 0.02, "tug", 0.0, 1.25, 0.10)
    h = hang(toff)
    dog.key(tn + 0.3, h[0], h[2], h[3])
    dog.key(toff, h[0], h[2], h[3])
    dog.key(toff + 0.34, h[0] + 0.62, h[2] + 0.10, -96, e="out")
    dog.play(toff + 0.02, "trot", 0.0, -1.2, 0.10).play(toff + 0.36, "bark", 0.05, 1.0, 0.10).play(toff + 1.04, "idle", 0.0, 1.0, 0.15)
    dog.key(tb + 0.72, h[0] + 0.62, h[2] + 0.10, -100)
    dog.play(tb + 0.70, "trot", 0.0, 1.25, 0.15)
    xs, zs_ = xb + 0.44, zb + 0.16
    dog.key(tb + 1.05, 1.30, (h[2] + zs_) / 2 + 0.3, -168, e="lin")
    dog.key(tb + 1.40, xs + 0.42, zs_ - 0.34, -150, e="lin")
    dog.key(tb + 1.72, xs, zs_, -372, e="smooth")
    dog.play(tb + 1.62, "sit", 0.0, 1.0, 0.25)
    head = lambda t: v3(xs, 0, zs_) + rot_y(rad(-12)) @ PAT
    a.pin_hand("L", tb + 2.06, T, lambda t: (head(t) + v3(0.0, 0.015 + 0.012 * math.sin(9.0 * t), 0.02 * math.sin(4.5 * t)), None), a=0.42, b=0.1, name="her head", tol=0.06)
    a.key(tb + 2.06, "smooth", pel=(xb + 0.01, 0.950, zb + 0.22), hips=(3, 4, -3), spine=(4, 4, -3), chest=(0, 2, 0), openL=0.8, LH=(0.36, 0.02, 0.10))
    a.look_at(0.0, tl + 0.2, lambda t: b.pt("head", (0, 0.05, 0), t), b=0.2)
    a.look_at(tl + 0.4, tb + 0.8, lambda t: b.pt("chest", (0, 0.1, 0), t), a=0.15, b=0.3)
    a.look_at(tb + 1.70, tb + 2.24, head, w=0.8, a=0.25, b=0.3)
    b.look_at(tn + 0.1, tl - 0.12, arm, w=0.7, a=0.12, b=0.1)
    b.look_at(tb - 0.36, tb - 0.02, lambda t: a.pt("head", (0, 0.05, 0), t), a=0.15, b=0.05)
    return a, b, dict(catch=tp, tear=tt, away=to, bite=tn, lash=tl, knees=tk, off=toff, blow=tb, thud=tg, sit=tb + 1.72)


# ---------------------------------------------------------------------------------------------------------------------------
# Officers and duelists: the chain round the boots, or the sleeve, the fist and the dog
# ---------------------------------------------------------------------------------------------------------------------------

def coils(hand, c, axis, u, ru, rv, turns, pitch=0.045):
    """The way from the fist to something and `turns` times round it: an oval (ru along u, rv across it) about c."""
    axis = normalize(axis)
    u = normalize(u - axis * float(u @ axis))
    v = np.cross(axis, u)
    d = hand - c
    q0 = math.atan2(float(d @ v) / rv, float(d @ u) / ru) + 0.9
    n = int(turns * 14)
    ring = [c + u * (ru * math.cos(q0 + 2 * math.pi * i / 14)) + v * (rv * math.sin(q0 + 2 * math.pi * i / 14)) + axis * pitch * (i / 14.0 - turns / 2) for i in range(n + 1)]
    return [hand] + ring


def boots(b, t, hand, turns=1.7, sag=0.0):
    """Round both his legs over the boots."""
    k = b.rig.k
    lo = [b.pt(f"shin_{s}", (0, -0.24, 0), t) for s in "LR"]
    up = [b.pt(f"shin_{s}", (0, 0.0, 0), t) for s in "LR"]
    c = (lo[0] + lo[1]) / 2
    w = lo[0] - lo[1]
    p = coils(hand, c, (up[0] + up[1]) / 2 - c, w, float(np.linalg.norm(w)) / 2 + 0.085 * k, 0.095 * k, turns)
    m = (p[0] + p[1]) / 2 - v3(0, sag, 0)
    return [p[0], v3(m[0], max(m[1], 0.03), m[2])] + [v3(q[0], max(q[1], 0.03), q[2]) for q in p[1:]]


def both_hands(a, t0, t1, to, a_=0.10, b_=0.16, gap=0.30):
    """The left hand takes hold of the taut chain `gap` metres ahead of the right one; to(t): where it goes."""
    def fn(t):
        h = a.pt("weapon", (0, 0, 0), t)
        d = normalize(to(t) - h)
        return h + d * gap, d
    a.pin_hand("L", t0, t1, fn, a=a_, b=b_, name="both hands on it", tol=0.08)


def mini1(victim):
    """Low round the boots, off his feet, hauled in; Nine has the arm and he the fist with the chain round it."""
    tp = fr(0.47)
    a, b, k = F._mini("radek", victim, 2.95, tp)
    ka = a.rig.k
    tw = fr(tp + 0.27)                              # round his boots
    ty = fr(tw + 0.20)                              # and away with them
    tg = fr(ty + 0.42)
    tn = fr(tg + 0.24)                              # she has the arm
    ti = fr(tg + 0.86)
    # -- cuts the air, is caught, falls, is dragged ---------------------------------------------------------------------------
    b.key(tp + 0.05, shaft=b.at("shaft", tp + 0.05))
    b.key(tp + 0.12, shaft=(0, 0.3))
    b.key(tp + 0.15, "out", RH=(0.20, 0.12, 0.44), W=(58, 34, 0), hips=(16, 34, 0), spine=(18, 14, 0), chest=(8, 14, 0), LH=(0.38, 0.16, -0.06), RP=(-0.8, -0.8, 0.0))
    b.hold(tw + b.lead)
    b.key(tw + 0.12, "smooth", pel=(0.02, 0.86, -0.32 * k), hips=(4, 10, 0), spine=(6, 0, 0), chest=(0, 0, 0), RH=(-0.34, 0.28, 0.24), W=(20, 0, 0), neck=(8, 0, 0), head=(22, 0, 0), LH=(0.42, 0.20, 0.16))
    F.fall_back(b, ty, 0.04, -0.36, 180, tg - ty, head=20)
    zl = -1.02
    flat = dict(thL=(-12, 0, 2), shL=(16, 0, 0), foL=(20, 0, 0), thR=(-8, 0, -2), shR=(12, 0, 0), foR=(22, 0, 0))
    lie_back(b, tg + 0.10, 0.04, -0.44, 180, "out", head=0, pel=(0.04, 0.16, -0.44), **flat)
    lie_back(b, tg + 0.40, 0.02, zl, 180, "smooth", head=20, LH=(0.40, 0.04, -0.44), RH=(-0.62, 0.30, -0.46), RP=(-1.0, 0.2, 0.2), **flat)
    lie_back(b, ti - 0.16, 0.02, zl - 0.03, 180, head=-6, LH=(0.34, 0.30, -0.12), RH=(-0.62, 0.32, -0.44), RP=(-1.0, 0.2, 0.2), neck=(18, 0, 0), chest=(8, 0, 0), **flat)
    b.hold(ti + 0.01)
    b.key(ti + 0.09, "snap", spine=(12, 0, 0), chest=(16, 0, 0), neck=(16, 0, 0), head=(18, -10, 0), LH=(0.46, 0.30, -0.16), thL=(-42, 0, 4), shL=(44, 0, 0), thR=(-26, 0, -4), shR=(32, 0, 0))
    lie_back(b, ti + 0.44, 0.02, zl - 0.03, 180, head=-30, RH=(-0.60, 0.10, -0.48), RP=(-1.0, 0.0, 0.0), **flat)
    throw_weapon(b, ty + 0.10, tg + 0.12, (0.62, 0.04, 0.95), look_matrix((0.5, 0.0, 0.8)), top=0.5, turns=-1.0, axis=(1, 0, 0.2))
    b.key(0, breath=1.0)
    b.key(ti, breath=1.0)
    b.key(ti + 0.1, breath=0.0)
    b.solve()
    # -- Radek ------------------------------------------------------------------------------------------------------------
    lay = a.lay = Lay()
    legs = lambda t: (b.pt("shin_L", (0, -0.24, 0), t) + b.pt("shin_R", (0, -0.24, 0), t)) / 2
    xh, zh = -0.06, -2.62
    a.pose(0.0, {}, at=(xh, zh + 0.06), yaw=2)
    a.key(0.0, **READY, **SLEEVE)
    a.key(tp - 0.04, "smooth", pel=(xh, 0.84, zh - 0.12), hips=(0, -30, 0), spine=(-6, -8, 0), chest=(-4, -10, 0), neck=(4, 14, 0), head=(4, 16, 0), LH=(0.12, 0.44, 0.38))
    p = legs(tw)
    pw = (xh, 0.72, zh + 0.16)
    y, pi, r = way_to(a, p, pw)
    a.key(tw, "in", pel=pw, hips=(24, 6, 0), spine=(16, 6, 0), chest=(4, 6, 0), neck=(-8, 0, 0), head=(-10, -4, 0), LH=(0.36, 0.12, 0.10), LP=(0.8, -0.8, -0.6))
    a.step(tw - 0.22, tw - 0.02, "L", xh + 0.16, zh + 0.42, 4, h=0.05)
    swing(a, (0.08, -46, -70, 0.9), (tp - 0.10, -138, -20, 2.2), (tw - 0.12, -74, -26, r * 0.92, "lin"), (tw, y, pi, r + 1.1, "lin"))
    lay.on(tw, ti + 5.0, lambda t, h: boots(b, t, h, 1.7, 0.12 * window(t, tg + 0.36, tg + 0.7, 99, 100)), a=0.07)
    both_hands(a, ty - 0.02, tg + 0.30, legs, gap=0.24)
    a.key(ty - 0.03, "smooth", RH=(-0.10, 0.18, 0.34), W=(y, 20, 0), pel=(xh, 0.76, zh + 0.10), hips=(18, 8, 0), spine=(12, 4, 0))
    a.key(ty + 0.15, "out", RH=(-0.32, 0.14, 0.10), pel=(xh, 0.80, zh - 0.26), hips=(-4, -26, 0), spine=(-4, -10, 0), chest=(-6, -8, 0), neck=(2, 12, 0), head=(2, 14, 0), RP=(-0.9, -0.5, -0.6))
    a.step(ty + 0.00, ty + 0.18, "R", xh - 0.22, zh - 0.62, -34, h=0.05)
    a.key(tg - 0.02, "smooth", RH=(-0.10, 0.14, 0.26), pel=(xh, 0.76, zh - 0.16), hips=(18, -4, 0), spine=(14, 2, 0), chest=(4, 0, 0))
    a.key(tg + 0.30, "smooth", RH=(-0.28, 0.12, 0.02), pel=(xh, 0.80, zh - 0.34), hips=(6, -30, 0), spine=(6, -10, 0), chest=(0, -8, 0))
    # to his side, down on a knee, and the fist
    jaw = lambda t: b.pt("head", (0.02, -0.01, 0.115), t) + v3(0, 0.035, 0)
    c = jaw(ti)
    xs, zs, yw = c[0] - 0.52, c[2] - 0.24, 54
    a.step(tg + 0.28, tg + 0.46, "R", -0.42, zh + 0.34, -8, h=0.07)
    a.step(tg + 0.42, tg + 0.62, "L", -0.52, zh + 1.06, 14, h=0.07)
    a.key(tg + 0.32, yaw=2)
    a.key(tg + 0.60, "smooth", pel=(-0.44, 0.86, zh + 0.86), hips=(8, -24, 0), spine=(8, -8, 0), chest=(0, -8, 0), neck=(4, 10, 0), head=(6, 10, 0), RH=(-0.42, 0.22, -0.10), W=(-20, 60, 0), LH=(0.26, 0.30, 0.34), openL=0.3)
    F.kneel(a, ti - 0.06, xs, zs, yw, "R", h=0.50, e="in", front=0.36, hips=(20, 18, 0), spine=(20, 10, 0), chest=(8, 10, 0), neck=(-4, 0, 0), head=(0, 0, 0))
    a.key(ti - 0.20, "smooth", RH=(-0.36, 0.70, 0.02), W=(0, -30, 0), RP=(-1.0, 0.0, -0.4), LH=(0.30, 0.10, 0.34), LP=(1.0, -0.6, 0.0))
    a.key(ti - 0.03, "in", RH=(-0.10, -0.16, 0.60), W=(0, 60, 0), RP=(-1.0, -0.2, 0.0), hips=(34, 24, 0), spine=(26, 12, 0), chest=(12, 12, 0))
    a.touch(ti, 0.0, jaw, before=0.09, after=0.14, hard=0.10, name="the fist", tol=0.05)
    F.kneel(a, ti + 0.50, xs, zs, yw, "R", h=0.52, front=0.36, hips=(12, 4, 0), spine=(14, 2, 0), chest=(2, 2, 0), neck=(-4, -6, 0), head=(-6, -14, 0), RH=(-0.22, 0.10, 0.40), W=(0, 50, 0), LH=(0.28, 0.14, 0.36))
    a.led = [(0.0, 0.0), (tp - 0.18, 0.0), (tp - 0.06, 1.0)]
    a.look_at(0.0, tw, lambda t: b.pt("head", (0, 0.05, 0), t), b=0.2)
    a.look_at(ty, ti + 0.2, lambda t: b.pt("chest", (0, 0.1, 0), t), a=0.15, b=0.2)
    # -- Nine: round the other side, and the sword arm ------------------------------------------------------------------------
    dog = a.pet = Pet()
    dog.key(0.0, xh + 0.98, zh - 0.30, -6).play(0.0, "bark", 0.05).play(0.62, "run", 0.0, 1.0, 0.10)
    dog.key(0.62, xh + 0.98, zh - 0.30, -6)
    dog.key(ty + 0.16, 1.42, -1.10, 6, e="lin")
    arm = lambda t: b.pt("forearm_R", (0.0, -0.17, 0.0), t)
    hang = lambda t: dog_at(arm(t), -98 + 10 * math.sin(7.0 * t))
    g = hang(tn)
    dog.key(tn - 0.16, g[0] + 0.16, g[2] - 0.02, -84, e="lin")
    dog.pin(tn, a.length, hang, a=0.12, b=0.1)
    dog.key(tn + 0.1, g[0], g[2], -98)
    dog.play(tn - 0.04, "tug", 0.0, 1.2, 0.12)
    b.look_at(tn, ti - 0.14, lambda t: a.pt("head", (0, 0, 0), t), w=0.6, a=0.15, b=0.1)
    return a, b, dict(wrap=tw, yank=ty, thud=tg, bite=tn, blow=ti)


def mini2(victim):
    """The sleeve stops it, the fist sends him back, and then a word to the dog."""
    tp = fr(0.47)
    a, b, k = F._mini("radek", victim, 3.05, tp)
    ka = a.rig.k
    tb = fr(tp + 0.34)                              # the fist with the chain round it
    tn = fr(tb + 0.70)                              # Nine
    tg = fr(tn + 0.44)
    b.key(tp + 0.06, shaft=b.at("shaft", tp + 0.06))
    b.key(tp + 0.14, shaft=(0, 0.3))
    b.hold(tp + 0.12, "RH", "W", "LH")
    b.key(tp + 0.24, "snap", RH=(-0.52, 0.34, 0.12), W=(-104, -16, 0), LH=(0.36, 0.20, 0.20), chest=(0, -10, -2), RP=(-1.0, -0.5, -0.3))
    b.hold(tb + b.lead)
    b.key(tb + 0.10, "snap", pel=(0.04, 0.86, -0.22 * k), hips=(-4, -20, 8), spine=(-4, -18, 8), chest=(-4, -18, 8), neck=(-4, -14, 12), head=(-10, -34, 14), LH=(0.52, 0.26, 0.20), RH=(-0.50, 0.24, 0.08), W=(-84, 10, 0))
    b.step(tb + 0.04, tb + 0.22, "L", -0.14, 0.12 * k, 176, h=0.04)
    b.step(tb + 0.20, tb + 0.40, "R", 0.20, 0.52 * k, 150, h=0.05)
    b.key(tb + 0.42, "smooth", pel=(0.06, 0.86, 0.22 * k), hips=(10, -10, 4), spine=(12, -6, 4), chest=(6, -4, 2), neck=(4, 0, 4), head=(10, -8, 6), LH=(0.34, 0.24, 0.40), RH=(-0.42, 0.04, 0.14), W=(-50, 34, 0))
    # there she is
    b.key(tn - 0.06, "smooth", pel=(0.06, 0.88, 0.24 * k), hips=(-4, -6, 0), spine=(-6, -4, 0), chest=(-4, 0, 0), neck=(4, 0, 0), head=(6, 0, 0), LH=(0.28, 0.46, 0.42), RH=(-0.42, 0.42, 0.18), W=(-62, -72, 0))
    b.hold(tn + b.lead)
    b.key(tn + 0.10, "out", pel=(0.05, 0.80, 0.36 * k), hips=(-18, -4, 0), spine=(-10, -2, 0), chest=(-10, 0, 0), neck=(10, 0, 0), head=(14, 0, 0), LH=(0.34, 0.46, 0.32), RH=(-0.44, 0.34, 0.24))
    F.fall_back(b, tn + 0.10, -0.02, 1.02 * k, 180, tg - tn - 0.10, head=26, hands=((0.40, 0.42, 0.24), (-0.50, 0.34, 0.20)))
    lie_back(b, tg + 0.30, -0.02, 1.02 * k, 180, head=26, LH=(0.42, 0.20, -0.10), neck=(10, 0, 0))
    lie_back(b, tg + 0.78, -0.02, 1.02 * k, 180, head=30)
    throw_weapon(b, tn + 0.06, tg + 0.10, (1.00, 0.04, 1.30), look_matrix((0.7, 0.0, 0.7)), top=0.4, turns=1.0, axis=(0.3, 0.2, 0.9))
    b.key(0, breath=1.0)
    b.key(tg, breath=1.0)
    b.key(tg + 0.6, breath=0.0)
    b.solve()
    # -- Radek ------------------------------------------------------------------------------------------------------------
    cut = lambda t: b.wpt(0.46, t)
    c = cut(tp)
    xh, zh = c[0] - 0.16, c[2] - 0.48
    a.pose(0.0, {}, at=(xh, zh - 0.02), yaw=4)
    a.key(0.0, **READY, **SLEEVE)
    a.key(tp - 0.20, "smooth", pel=(xh, 0.90, zh - 0.04), hips=(2, -22, 0), spine=(2, -8, 0), chest=(0, -8, 0), LH=(0.12, 0.62, 0.36), LP=(0.8, -1.0, 0.2), openL=0.0)
    a.key(tp, "in", pel=(xh, 0.83, zh), hips=(8, -14, 0), spine=(8, -4, 0), chest=(2, -4, 0))
    a.pin_hand("L", tp, tp + 0.13, lambda t: (cut(t) + v3(-0.02, 0.23, -0.085), None), a=0.14, b=0.12, name="the sleeve", tol=0.06)
    a.key(tp + 0.08, "out", pel=(xh, 0.78, zh - 0.05), hips=(10, -16, 0))
    # off to his left with the blade, and in
    a.key(tp + 0.24, "snap", LH=(0.44, 0.42, 0.18), LP=(1.0, -0.6, -0.2))
    side = lambda t: b.pt("head", (0.085, -0.005, 0.05), t) + v3(-0.03, 0, -0.03)
    s0 = side(tb)
    zb = s0[2] - 0.80
    a.step(tp + 0.06, tp + 0.20, "R", -0.16, zb - 0.34, -28, h=0.05)
    a.step(tp + 0.17, tb - 0.02, "L", 0.18, zb + 0.24, 8, h=0.05)
    a.key(tb - 0.15, "smooth", pel=(xh * 0.5, 0.84, (zh + zb) / 2), yaw=2, hips=(4, -36, 0), spine=(4, -12, 0), chest=(0, -14, 0), neck=(2, 18, 0), head=(2, 22, 0), RH=(-0.48, 0.42, -0.10), W=(-60, 30, 0), RP=(-1.0, -0.2, -0.6))
    a.key(tb, "in", pel=(0.0, 0.89, zb), yaw=0, hips=(6, 18, 0), spine=(6, 12, 0), chest=(2, 14, 0), neck=(0, -14, 0), head=(0, -16, 0), RH=(-0.12, 0.58, 0.50), W=(20, 0, 0), RP=(-1.0, 0.1, 0.0), LH=(0.40, 0.18, 0.02))
    a.touch(tb, 0.0, side, before=0.09, after=0.08, name="the fist", tol=0.05)
    a.key(tb + 0.12, "out", hips=(8, 34, 0), spine=(8, 14, 0), chest=(2, 14, 0), RH=(0.12, 0.50, 0.42), W=(70, 20, 0))
    # "Nine!"
    ts = tn - 0.34
    a.key(ts, "snap", pel=(-0.04, 0.88, zb + 0.02), hips=(4, -18, 0), spine=(4, -6, 0), chest=(0, -6, 0), neck=(0, 8, 0), head=(0, 10, 0), LH=(-0.02, 0.48, 0.62), LP=(1.0, -0.6, 0.0), openL=1.0, RH=(-0.38, 0.06, 0.06), W=(-10, 66, 0), RP=(-0.8, -0.8, -0.6))
    a.key(tn + 0.10, LH=(0.00, 0.46, 0.60))
    a.key(tg - 0.06, "smooth", LH=(0.30, 0.02, 0.14), LP=(0.8, -0.8, -0.6), openL=0.4, **READY)
    z1 = b.pt("hips", (0, 0, 0), tg)[2]
    a.step(tn + 0.16, tn + 0.44, "R", -0.42, zb + 0.44, -14, h=0.07)
    a.step(tn + 0.44, tn + 0.72, "L", -0.36, z1 - 0.72, 10, h=0.07)
    a.step(tn + 0.70, tn + 0.96, "R", -0.60, z1 - 0.56, -20, h=0.06)
    a.key(tn + 0.44, "smooth", pel=(-0.28, 0.93, zb + 0.42), hips=(4, -4, 0), spine=(4, 0, 0), chest=(0, 0, 0), neck=(0, 0, 0), head=(4, 0, 0))
    a.key(tn + 0.90, "smooth", pel=(-0.46, 0.955, z1 - 0.68), yaw=14, hips=(2, -4, 0), spine=(4, 0, 0), chest=(0, 0, 0))
    a.look_at(0.0, tn, lambda t: b.pt("head", (0, 0.05, 0), t), b=0.2)
    # -- Nine -------------------------------------------------------------------------------------------------------------
    dog = a.pet = Pet()
    dog.key(0.0, xh + 1.05, zh - 0.42, -6).play(0.0, "idle", 0.2).play(tp - 0.12, "bark", 0.05, 1.1, 0.10)
    dog.key(tb + 0.10, xh + 1.05, zh - 0.42, -6)
    dog.play(tb + 0.10, "run", 0.0, 1.0, 0.10)
    breast = lambda t: b.pt("chest", (0.0, 0.05, 0.14), t)
    q = breast(tn)
    dog.key(tn - 0.20, q[0] + 0.88, q[2] - 1.50, -33, 0.0, "in")
    dog.play(tn - 0.24, "attack", 0.08, 1.05, 0.06)

    def ride(t):                                                # in the air with him, then her paws on his chest
        w = window(t, tn + 0.10, tg, 99, 100)
        o = v3(MOUTH["attack"]) * (1 - w) + v3(0.0, 0.20, 0.32) * w
        yaw = -33 - 4 * w
        p = breast(t) - rot_y(rad(yaw)) @ o
        return float(p[0]), max(0.0, float(p[1])), float(p[2]), yaw
    dog.pin(tn, a.length, ride, a=0.20, b=0.1)
    e = ride(tg)
    dog.key(tn + 0.2, e[0], e[2], e[3])
    dog.play(tn + 0.04, "attack", 0.38, 0.22, 0.10).play(tg - 0.12, "pin", 0.0, 1.0, 0.14)
    a.look_at(tn, a.length, lambda t: breast(t) + v3(0, 0.2, 0), a=0.2, b=0.0, w=0.9)
    b.look_at(tb + 0.34, tn, lambda t: v3(0.6, 0.8, -1.2), w=0.7, a=0.12, b=0.05)
    return a, b, dict(parry=tp, bash=tb, blow=tn, thud=tg)


# ---------------------------------------------------------------------------------------------------------------------------
# A rider, and the armoured car
# ---------------------------------------------------------------------------------------------------------------------------

def rider():
    """The chain round his chest, out of the saddle, and once more from above."""
    a, b, ev, chest = F.thrown("radek")
    th, tg, ti, T = ev["hook"], ev["thud"], ev["blow"], a.length
    lay = a.lay = Lay()
    mid = lambda t: b.pt("chest", (0, 0.02, 0.0), t)

    def bound(t, hand):
        c = mid(t)
        ax = b.pt("chest", (0, 0.2, 0), t) - c
        u = b.pt("chest", (0.2, 0, 0), t) - c
        p = coils(hand, c, ax, u, 0.215, 0.185, 1.6, 0.06)
        return [v3(q[0], max(q[1], 0.03), q[2]) for q in p]
    p = mid(th)
    x0, z0 = p[0] - 0.06, p[2] - 2.35
    a.pose(0.0, {}, at=(x0, z0 - 0.30), yaw=0)
    a.key(0.0, **READY, **SLEEVE)
    a.step(0.10, 0.34, "R", x0 - 0.20, z0 - 0.34, -26, h=0.07)
    a.step(0.34, th - 0.04, "L", x0 + 0.14, z0 + 0.26, 4, h=0.07)
    a.key(th - 0.24, "smooth", pel=(x0, 0.92, z0 - 0.22), hips=(-4, -34, 0), spine=(-4, -10, 0), chest=(-4, -12, 0), neck=(-4, 16, 0), head=(-6, 18, 0), LH=(0.12, 0.60, 0.44), openL=0.5)
    ph = (x0, 0.93, z0)
    a.key(th, "in", pel=ph, hips=(2, 8, 0), spine=(0, 6, 0), chest=(-4, 8, 0), neck=(-8, 0, 0), head=(-12, 0, 0), LH=(0.40, 0.16, 0.06), LP=(0.8, -0.8, -0.6))
    y, pi, r = way_to(a, p, ph)
    swing(a, (0.04, -44, -72, 0.9), (0.24, -128, -6, 2.0), (th - 0.22, -170, 18, 2.8, "lin"), (th - 0.11, -78, 24, r, "lin"), (th, y, pi, r + 1.0, "lin"))
    lay.on(th, tg - 0.02, bound, a=0.07, b=0.16)
    both_hands(a, th + 0.12, tg - 0.10, mid)
    a.key(th + 0.10, "smooth", RH=(-0.10, 0.52, 0.46), W=(y, -pi, 0))
    a.key(th + 0.30, "out", RH=(-0.30, 0.20, 0.08), W=(y, -14, 0), pel=(x0, 0.80, z0 - 0.42), hips=(-2, -28, 0), spine=(-2, -10, 0), chest=(-6, -8, 0), neck=(0, 12, 0), head=(-2, 14, 0), RP=(-0.9, -0.5, -0.6))
    a.step(th + 0.10, th + 0.30, "R", x0 - 0.26, z0 - 0.80, -34, h=0.05)
    # it comes loose, back over his shoulder, down
    c = chest(ti)
    zs = c[2] - 1.45
    xs = c[0] + 0.05
    pb = (xs, 0.78, zs + 0.18)
    y, pi, r = way_to(a, c, pb)
    a.key(tg + 0.08, "smooth", pel=(x0 - 0.10, 0.88, zs - 0.10), hips=(6, -20, 0), spine=(6, -6, 0), chest=(0, -6, 0), LH=(0.24, 0.30, 0.34), openL=0.2)
    a.step(tg - 0.06, tg + 0.16, "R", xs - 0.24, zs - 0.26, -28, h=0.06)
    a.key(ti - 0.20, "smooth", pel=(xs, 0.95, zs - 0.02), hips=(-8, -16, 0), spine=(-10, -6, 0), chest=(-10, -6, 0), neck=(6, 6, 0), head=(8, 8, 0), LH=(0.30, 0.50, 0.34))
    a.step(ti - 0.24, ti - 0.04, "L", xs + 0.16, zs + 0.52, 4, h=0.07)
    a.key(ti, "in", pel=pb, hips=(24, 10, 0), spine=(20, 6, 0), chest=(8, 6, 0), neck=(-12, 0, 0), head=(-14, -4, 0), LH=(0.42, -0.02, -0.08), LP=(0.8, -0.6, -0.8))
    a.key(ti + 0.14, "out", pel=(xs, 0.73, zs + 0.22), hips=(30, 12, 0))
    swing(a, (tg + 0.02, -10, -30, 2.0), (tg + 0.18, -14, 236, 2.0), (ti - 0.24, y, 172, 2.6, "lin"), (ti - 0.10, y, 88, r + 0.5, "lin"), (ti, y, pi, r + 0.6, "lin"), (ti + 0.14, y, pi - 8, r + 0.5, "out"), (ti + 0.60, y, -34, r))

    def across(t, hand):
        c = chest(t)
        o = normalize((c - hand) * v3(1, 0, 1))
        far = c + o * 0.30
        return [hand, (hand + c) / 2 - v3(0, 0.08, 0), c, v3(far[0], 0.05, far[2]), v3(far[0], 0.03, far[2]) + o * 0.5]
    lay.on(ti, ti + 0.55, across, a=0.05, b=0.30)
    a.key(T, "smooth", pel=(xs, 0.92, zs + 0.10), hips=(6, -10, 0), spine=(6, 0, 0), chest=(0, 0, 0), neck=(0, 0, 0), head=(4, 0, 0), LH=(0.30, 0.06, 0.18), **READY)
    a.led = [(0.0, 0.0), (0.12, 0.0), (0.22, 1.0), (ti + 0.5, 1.0), (T - 0.1, 0.0)]
    a.look_at(0.0, ti + 0.3, lambda t: b.pt("chest", (0, 0.1, 0), t), w=0.9)
    # -- Nine sees to the horse ---------------------------------------------------------------------------------------------
    dog = a.pet = Pet()
    dog.key(0.0, x0 + 1.05, z0 - 0.40, 4).play(0.0, "run", 0.0, 1.0)
    dog.key(0.42, 1.55, -1.55, 6, e="lin")
    dog.play(0.42, "bark", 0.0, 1.1, 0.08).play(1.08, "bark", 0.0, 1.1, 0.05)
    dog.key(1.30, 1.55, -1.50, 10)
    dog.play(1.64, "trot", 0.0, 1.2, 0.12).play(T - 0.12, "idle", 0.0, 1.0, 0.12)
    dog.key(1.62, 1.55, -1.50, 10)
    dog.key(1.94, 1.86, -1.90, 150)
    dog.key(2.44, 1.36, zs + 0.05, 250, e="lin")
    dog.key(T, xs + 0.72, zs + 0.02, 300)
    return a, b, ev


CALM = dict(armL=0, LH=(0.30, 0.10, 0.20), openL=0.2, **READY)


def hatch(a, s):
    """The chain round the handle, and all his weight on the other end. Returns when the lid flies."""
    x, z = s.x, s.zb - 0.22
    ring = s.hat + v3(0, 0.09, -0.02)
    lay = a.lay = Lay()
    tw = s.tb - 0.20
    dog = a.pet = Pet()                             # she runs with him as far as she can, and has her say
    dog.key(0.0, x + 1.02, -6.35, 0).play(0.0, "run", 0.0, 1.0)
    dog.key(0.52, x + 1.10, -4.10, 0, e="lin")
    dog.play(0.50, "bark", 0.0, 1.0, 0.10).play(1.30, "bark", 0.05, 1.0, 0.06).play(2.06, "idle", 0.0, 1.0, 0.12)

    def tied(t, hand):
        p = coils(hand, ring, v3(0, 1, 0), v3(1, 0, 0), 0.10, 0.10, 1.4, 0.03)
        return p + [p[-1] + v3(0.20, -0.08, 0.10)]
    a.item(0.0, "weapon", True) if "scale:weapon" in a.rig.stance else None
    a.key(s.t2 + 0.26, pel=(x, s.h0, z), hips=(0, -20, 0), spine=(-2, -8, 0), chest=(-4, -8, 0), LH=(0.26, 0.40, 0.36))
    a.key(tw, "in", pel=(x, s.h0 - 0.10, z + 0.02), hips=(20, 8, 0), spine=(18, 4, 0), chest=(6, 4, 0), neck=(-4, 0, 0), head=(-2, 0, 0), RH=(-0.10, 0.34, 0.50), W=(0, 20, 0))
    a.whip = [(0.0, -20, -84, 0.9), (s.t2 + 0.04, -20, -84, 0.9), (tw - 0.26, -20, 205, 1.7), (tw - 0.10, -8, 92, 2.0, "lin"), (tw, 0, -30, 1.5, "lin")]
    a.key(tw - 0.26, "smooth", RH=(-0.42, 0.30, -0.10), W=(0, 150, 0))
    a.key(tw - 0.12, "smooth", RH=(-0.20, 0.92, 0.10), W=(0, 250, 0), RP=(-1.0, -0.2, 0.0))
    a.key(tw, "in", W=(0, 380, 0))
    lay.on(tw, s.tb + 0.12, tied, a=0.06, b=0.14)
    both_hands(a, tw + 0.08, s.tb + 0.08, lambda t: ring, gap=0.13, a_=0.08)
    a.key(tw + 0.08, "smooth", RH=(-0.14, 0.16, 0.40), W=(0, 370, 0), pel=(x, s.h0 - 0.16, z), hips=(18, 0, 0), spine=(14, 0, 0))
    a.key(s.tb + 0.02, "in", RH=(-0.10, 0.30, 0.13), W=(0, 390, 0), pel=(x, s.h0 - 0.16, z - 0.20), hips=(-22, -24, 0), spine=(-12, -8, 0), chest=(-8, 0, 0), neck=(6, 0, 0), head=(8, 0, 0), RP=(-0.9, -0.4, -0.5))
    a.key(s.tb + 0.16, "out", RH=(-0.32, 0.50, -0.06), pel=(x, s.h0 - 0.08, z - 0.18), hips=(-14, -14, 0))
    a.whip += [(s.tb + 0.10, 0, 20, 1.4), (s.tb + 0.22, -20, 110, 1.6), (s.tb + 0.40, -30, 220, 1.1), (s.tb + 0.56, -20, 276, 0.9)]
    a.led = [(0.0, 0.0), (s.t2 + 0.06, 0.0), (tw - 0.26, 1.0), (s.tb + 0.30, 1.0), (s.tb + 0.56, 0.0)]
    a.key(s.tb + 0.46, "smooth", RH=(-0.40, 0.04, 0.02), W=(-8, 434, 0), RP=(-0.7, -0.9, -0.5), pel=(x, s.h0 - 0.02, z), hips=(4, -8, 0), spine=(6, 0, 0), chest=(0, 0, 0), neck=(0, 0, 0), head=(0, 0, 0))
    return s.tb + 0.03


def away(a, s):
    """She is back at his side before the car has burned out."""
    k = a.rig.k
    dog = a.pet
    dog.play(s.tt - 0.10, "run", 0.0, 1.0, 0.10)
    dog.key(s.tt - 0.10, s.x + 1.10, -4.10, 0)
    dog.key(s.tt + 0.30, s.x + 1.30, -5.00, 150, e="lin")
    dog.key(s.tl - 0.05, s.x + 0.96, s.zl - 0.80, 184, e="lin")
    dog.play(s.tl - 0.05, "idle", 0.0, 1.0, 0.15)
    dog.key(s.te + 0.06, s.x + 0.96, s.zl - 0.86, 184)
    dog.key(s.te + 0.30, s.x + 0.98, s.zl - 1.00, 330, e="out")       # she looks round at it once
    dog.play(s.te + 0.30, "bark", 0.0, 1.0, 0.10)
    dog.key(s.te + 0.92, s.x + 0.98, s.zl - 1.00, 330)
    dog.play(s.te + 0.92, "trot", 0.0, 1.1, 0.15)
    dog.key(s.te + 1.30, s.x + 0.90, s.zl - 1.20, 184 + 0, e="smooth")
    dog.key(a.length, s.x + 0.86, a.at("pel", a.length)[2] - 0.35, 180, e="lin")
    a.key(s.te + 0.66, **{c: v for c, v in READY.items()})

# ---------------------------------------------------------------------------------------------------------------------------
# The films
# ---------------------------------------------------------------------------------------------------------------------------

def end_of_chain(a, off=0.3):
    return lambda t: a.pt("chain_20", (0, 0, off), t)


def _dog(a, t):
    """Where her voice comes from."""
    way = a.pet["way"]
    x, y, z, yaw = way[min(max(int(round(t / a.length * (len(way) - 1))), 0), len(way) - 1)]
    return v3(x, y + 0.8, z) + rot_y(rad(yaw)) @ v3(0, 0, 0.5)


def film_boss(f, k):
    a, b, m = f.a, f.b, f.m
    tp, tt, to, tn, tl, tk, toff, tb, tg = (m[n] for n in ("catch", "tear", "away", "bite", "lash", "knees", "off", "blow", "thud"))
    g = 3.0 * max(0.0, k - 1.17)
    zr, kn = a.pt("hips", (0, 0, 0), tp)[2], b.pt("hips", (0, 0, 0), tb - 0.1)
    # beside him: it comes down
    f.shot(0.0, tp - 0.05, ((-1.75, 1.22, zr - 1.65), (-1.62, 1.30, zr - 1.40 - 0.2 * g)), f.mix(f.B("head"), f.A("head"), 0.42), (45, 41), "")
    # the chain, the steel in it and two faces
    f.shot(tp - 0.05, tt - 0.06, ((-1.62, 1.24, zr + 1.35), (-1.40, 1.36, zr + 1.18)), f.mix(f.A("head", (0, -0.03, 0)), f.B("head"), 0.36), (43, 38), "a", hand=1.4)
    # up and over
    f.shot(tt - 0.06, tt + 0.34, ((-2.55, 0.42, zr + 0.80), (-2.70, 0.36, zr + 0.70)), f.mix(f.A("head", (0, 0.25, 0), 0.3), f.B("head", r=0.3), 0.5), (56, 58), "", hand=1.3)
    # "Nine!"
    f.shot(tt + 0.34, tn + 0.44, ((1.95, 0.62, zr - 0.95), (2.05, 0.72, zr - 0.35)), f.mix(f.B("chest", r=0.3), f.B("forearm_R", r=0.25), 0.5), (50, 44), "b")
    # past his shoulder: the chain round the jaw
    f.shot(tn + 0.44, tl + 0.16, ((1.62, 1.46, zr - 1.85), (1.78, 1.50, zr - 1.70)), f.mix(f.B("head", r=0.3), f.A("head", r=0.3), 0.26), (42, 38), "b")
    f.shot(tl + 0.16, tk + 0.26, ((-1.12, 0.46, zr - 0.42), (-1.24, 0.42, zr - 0.30)), f.mix(f.B("chest", r=0.25), f.B("head", r=0.25), 0.5), (50, 46), "b")
    # from behind him: the old man, and the circle over his head
    f.shot(tk + 0.26, tb - 0.36, (v3(-0.62 * k, 0.86 * k, kn[2] + 1.15 * k), v3(-0.70 * k, 0.80 * k, kn[2] + 0.98 * k)), f.mix(f.A("head", (0, 0.22, 0), 0.35), f.B("head", r=0.35), 0.16), (50, 45), "a", keep="ab")
    # all of it
    f.shot(tb - 0.36, tb + 0.66, ((-3.55, 0.78, (kn[2] + a.pt("hips", (0, 0, 0), tb)[2]) / 2 + 0.25), (-3.35, 0.62, (kn[2] + a.pt("hips", (0, 0, 0), tb)[2]) / 2)), f.mix(f.A("chest", r=0.4), f.B("chest", r=0.35), 0.5), (56, 50), "", hand=1.4)
    e = a.pt("hips", (0, 0, 0), f.T)
    dog = lambda t: v3(e[0] + 0.40, 0.72, e[2] - 0.05)
    f.shot(tb + 0.66, f.T, (v3(e[0] - 0.75, 0.52, e[2] + 2.75), v3(e[0] - 0.42, 0.66, e[2] + 2.35)), f.mix(f.A("chest", r=0.5), dog, 0.42), (44, 37), "a", blur=0.9)
    f.flow(1.15, (tp, 0.24, 0.08, 0.05, 0.14), (tt + 0.02, 0.36, 0.08, 0.10, 0.12), (tn, 0.26, 0.10, 0.05, 0.14), (tl, 0.20, 0.09, 0.04, 0.14), (tb - 0.22, 0.62, 0.14, 0.02, 0.08), (tb, 0.16, 0.06, 0.05, 0.22))
    mouth = lambda t: _dog(a, t)
    f.ev(0.10, "gasp_b", f.eB(0.1)).ev(0.18, "bark", mouth(0.2)).ev(tp - 0.24, "swing_b", b.wpt(0.6, tp - 0.24)).ev(tp, "wrap", b.wpt(0.6, tp), (0.3, 0.8, -0.3), 1.0, 0.06).ev(tp + 0.10, "effort_b", f.eB(tp + 0.1))
    f.ev(tp + 0.16, "growl", mouth(tp)).ev(tt - 0.04, "effort_a", f.eA(tt)).ev(tt + 0.02, "yank", b.wpt(0.6, tt), (0, 1, -0.4), 1.0).ev(tt + 0.24, "shout_a", f.eA(tt + 0.2)).ev(tt + 0.14, "bark", mouth(tt + 0.1))
    f.ev(tn, "bite", b.pt("forearm_R", (0, -0.17, 0), tn), (0.5, 0.4, -0.6), 0.8, 0.05).ev(tn + 0.05, "pain_b", f.eB(tn)).ev(min(to + 1.1, f.T), "clang", b.pt("weapon", (0, 0, 0.3), to + 1.1)).ev(tn + 0.40, "growl", mouth(tn + 0.4))
    f.ev(tl - 0.18, "swing_a", end_of_chain(a), power=0.8).ev(tl - 0.16, "effort_a", f.eA(tl)).ev(tl, "lash", b.pt("head", (0.09, -0.01, 0.06), tl), (-0.8, 0.3, -0.3), 0.45, 0.06).ev(tl + 0.03, "pain_b", f.eB(tl))
    f.ev(tk, "kneel", v3(kn[0], 0.0, kn[2] - 0.2), power=1.0)
    for i in range(1, 4):
        f.ev(tl + 0.18 + 0.29 * i, "swing_a", end_of_chain(a), power=0.55 + 0.08 * i)
    f.ev(tb - 0.30, "shout_a", f.eA(tb - 0.3)).ev(tb - 0.20, "swing_a", end_of_chain(a), power=1.0).ev(tb, "lash", b.pt("chest", (0.075, 0.16, -0.03), tb), (0, 0.9, 0.4), 1.0, 0.10).ev(tb + 0.03, "ko_b", f.eB(tb))
    f.ev(tg, "fall", b.pt("chest", (0, 0, 0), tg) * v3(1, 0, 1), power=1.3).ev(tb + 0.92, "yank", a.pt("hand_R", (0, 0, 0), tb + 0.9), power=0.15)
    f.steps(tb + 0.9)
    f.face(0.0, "b", "pain", 0.35).face(0.35, "b", "shout", 0.6).face(tp + 0.1, "b", "angry", tn - tp - 0.1).face(tn, "b", "shout", 0.55).face(tl, "b", "pain", tb - tl + 0.1).face(tb + 0.12, "b", "dead", 60.0)
    f.face(0.0, "a", "angry", tt).face(tt - 0.04, "a", "shout", 0.7).face(tn + 0.2, "a", "angry", tb - tn - 0.55).face(tb - 0.34, "a", "shout", 0.55).face(tb + 0.24, "a", "angry", 0.9)


def film_mini1(f, k):
    from finisher_shots import _faces
    a, b, m = f.a, f.b, f.m
    tw, ty, tg, tn, ti = m["wrap"], m["yank"], m["thud"], m["bite"], m["blow"]
    mouth = lambda t: _dog(a, t)
    c = b.pt("chest", (0, 0, 0), ti)
    f.shot(0.0, tw - 0.14, ((-1.75, 1.18, -3.55), (-1.60, 1.10, -3.25)), f.mix(f.B("head"), f.A("head"), 0.40), (46, 42), "")
    # down by the boots
    f.shot(tw - 0.14, ty + 0.06, ((-1.35, 0.26, -1.55), (-1.25, 0.30, -1.35)), f.mix(f.B("shin_L", r=0.3), f.B("chest", r=0.3), 0.42), (56, 52), "b", keep="")
    f.shot(ty + 0.06, tg + 0.42, ((-3.05, 0.55, -1.55), (-3.10, 0.50, -1.75)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.25), 0.5), (52, 50), "", keep="ab")
    f.shot(tg + 0.42, f.T, (v3(c[0] + 0.92, 0.74, c[2] + 1.95), v3(c[0] + 0.78, 0.66, c[2] + 1.62)), f.mix(f.mix(f.A("chest", r=0.35), f.B("chest", r=0.3), 0.30), lambda t: mouth(t), 0.30), (54, 48), "a", blur=0.7, keep="a")
    f.flow(1.14, (tw, 0.26, 0.08, 0.05, 0.12), (ty + 0.10, 0.50, 0.08, 0.05, 0.12), (ti, 0.17, 0.12, 0.05, 0.20))
    f.ev(tw - 0.42, "swing_b", b.wpt(0.6, tw - 0.4)).ev(tw - 0.50, "bark", mouth(0.2)).ev(tw - 0.14, "swing_a", end_of_chain(a), power=0.8).ev(tw, "wrap", b.pt("shin_L", (0, -0.25, 0), tw), (0, 0.6, -0.4), 1.0, 0.04)
    f.ev(ty - 0.02, "effort_a", f.eA(ty)).ev(ty, "yank", a.pt("hand_R", (0, 0, 0), ty), power=1.0).ev(ty + 0.05, "gasp_b", f.eB(ty)).ev(tg, "fall", b.pt("chest", (0, 0, 0), tg) * v3(1, 0, 1), power=1.2).ev(tg + 0.12, "clang", b.pt("weapon", (0, 0, 0.3), tg + 0.12))
    f.ev(tg + 0.14, "yank", a.pt("hand_R", (0, 0, 0), tg + 0.1), power=0.3).ev(tn, "bite", b.pt("forearm_R", (0, -0.17, 0), tn), (0.4, 0.6, 0), 0.6, 0.03).ev(tn + 0.04, "pain_b", f.eB(tn))
    f.ev(ti - 0.18, "shout_a", f.eA(ti)).ev(ti - 0.12, "swing_s", a.pt("hand_R", (0, 0, 0), ti - 0.1), power=1.0).ev(ti, "smash", b.pt("head", (0.02, 0.0, 0.12), ti), (0.2, 0.9, 0.2), 0.9, 0.09).ev(ti + 0.04, "ko_b", f.eB(ti)).ev(ti + 0.42, "growl", mouth(ti))
    _faces(f, ti, ti + 0.15, 0.2)


def film_mini2(f, k):
    from finisher_shots import _faces
    a, b, m = f.a, f.b, f.m
    tp, tb, tn, tg = m["parry"], m["bash"], m["blow"], m["thud"]
    mouth = lambda t: _dog(a, t)
    c = b.pt("chest", (0, 0, 0), tg)
    f.shot(0.0, tp + 0.16, ((-1.85, 1.22, -2.75), (-1.72, 1.26, -2.45)), f.mix(f.B("head"), f.A("head"), 0.45), (45, 41), "")
    f.shot(tp + 0.16, tb + 0.20, ((-1.75, 1.15, -0.95), (-1.85, 1.20, -0.70)), f.mix(f.A("head", r=0.3), f.B("head", r=0.3), 0.55), (46, 43), "b", keep="ab")
    # the word, and she comes past him
    f.shot(tb + 0.20, tn - 0.12, ((0.98, 0.66, 0.42), (0.92, 0.72, 0.52)), f.mix(f.A("head", r=0.35), lambda t: mouth(t), 0.42), (56, 52), "a")
    f.shot(tn - 0.10, tg + 0.22, ((2.65, 0.62, -0.65), (2.75, 0.52, -0.15)), f.mix(f.B("chest", r=0.25), lambda t: mouth(t), 0.35), (52, 48), "b", keep="b")
    f.shot(tg + 0.22, f.T, (v3(c[0] + 1.05, 0.38, c[2] + 1.65), v3(c[0] + 0.85, 0.44, c[2] + 1.40)), f.mix(f.A("chest", r=0.4), lambda t: mouth(t), 0.45), (48, 43), "a", blur=0.8)
    f.flow(1.14, (tp, 0.32, 0.07, 0.03, 0.08), (tb, 0.24, 0.08, 0.04, 0.12), (tn + 0.02, 0.18, 0.10, 0.06, 0.18))
    f.ev(tp - 0.2, "swing_b", b.wpt(0.6, tp - 0.2)).ev(tp, "grab", a.pt("forearm_L", (0, -0.13, 0), tp), (0.3, 0.3, 0.6), 1.0, 0.04).ev(tp + 0.02, "scrape", b.wpt(0.46, tp), (0.4, 0.5, 0.4), 0.7).ev(tb - 0.10, "swing_s", a.pt("hand_R", (0, 0, 0), tb - 0.1), power=1.0)
    f.ev(tb - 0.12, "effort_a", f.eA(tb)).ev(tb, "ram", b.pt("head", (0.09, -0.01, 0.05), tb), (0.8, 0.3, 0.4), 0.8, 0.06).ev(tb + 0.03, "pain_b", f.eB(tb)).ev(tn - 0.40, "shout_a", f.eA(tn - 0.4)).ev(tn - 0.24, "bark", mouth(tn - 0.2))
    f.ev(tn, "bite", b.pt("chest", (0.05, 0.12, 0.12), tn), (0, 0.3, 0.8), 0.9, 0.08).ev(tn + 0.05, "ko_b", f.eB(tn)).ev(tg, "fall", b.pt("chest", (0, 0, 0), tg) * v3(1, 0, 1), power=1.2).ev(tg + 0.10, "clang", b.pt("weapon", (0, 0, 0.3), tg + 0.1)).ev(tg + 0.45, "growl", mouth(tg + 0.4))
    _faces(f, tn, tg + 0.55, 0.2)


def film_rider(f, k):
    from finisher_shots import _faces
    a, b, m = f.a, f.b, f.m
    th, tg, ti = m["hook"], m["thud"], m["blow"]
    c = b.pt("chest", (0, 0, 0), ti)
    e = a.pt("hips", (0, 0, 0), ti)
    mouth = lambda t: _dog(a, t)
    f.shot(0.0, th + 0.12, ((-1.65, 0.95, -4.15), (-1.45, 1.05, -3.75)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.62), (54, 50), "b")
    f.shot(th + 0.12, tg + 0.24, ((-3.25, 0.62, -1.95), (-3.05, 0.50, -2.05)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.25), 0.55), (54, 52), "b", keep="ab")
    f.shot(tg + 0.24, f.T, (v3(c[0] + 1.75, 0.42, c[2] + 0.95), v3(c[0] + 1.55, 0.48, c[2] + 0.80)), f.mix(f.A("chest", r=0.35), f.B("chest", r=0.3), 0.30), (52, 46), "a", blur=0.8)
    f.flow(1.14, (th, 0.28, 0.08, 0.04, 0.12), (ti, 0.17, 0.12, 0.05, 0.20))
    f.ev(th - 0.14, "swing_a", end_of_chain(a), power=0.8).ev(th - 0.12, "effort_a", f.eA(th)).ev(th, "wrap", b.pt("chest", (0, 0.05, -0.12), th), (0, 0.4, -0.8), 1.0, 0.05).ev(th + 0.03, "gasp_b", f.eB(th)).ev(th + 0.10, "bark", mouth(th)).ev(m["bolt"], "bolt")
    f.ev(th + 0.16, "yank", a.pt("hand_R", (0, 0, 0), th + 0.1), power=1.0).ev(tg, "fall", b.pt("chest", (0, 0, 0), tg) * v3(1, 0, 1), power=1.1).ev(tg + 0.04, "pain_b", f.eB(tg)).ev(tg + 0.06, "bark", mouth(tg)).ev(ti - 0.20, "swing_a", end_of_chain(a), power=1.0)
    f.ev(ti - 0.24, "shout_a", f.eA(ti)).ev(ti, "lash", b.pt("chest", (0.02, 0.04, 0.13), ti), (-0.3, 0.9, 0.2), 0.9, 0.09).ev(ti + 0.04, "ko_b", f.eB(ti))
    del e
    _faces(f, ti, ti + 0.3, 0.0)


def film_car(f, k):
    a, m = f.a, f.m
    tj, t1, t2, tb, topen, tt, toff, tl, te = (m[n] for n in ("leap", "cans", "roof", "hatch", "open", "charge", "off", "land", "boom"))
    hat = v3(-0.5, 2.4, -1.4)
    mouth = lambda t: _dog(a, t)
    f.shot(0.0, t2 - 0.02, ((-3.25, 0.62, -6.75), (-3.35, 1.05, -5.45)), f.A("chest", r=0.3), (52, 47), "a")
    f.shot(t2 - 0.02, topen + 0.20, ((2.15, 3.25, -2.85), (1.95, 3.05, -2.35)), f.mix(f.A("chest", r=0.3), lambda t: hat, 0.38), (52, 46), "a")
    f.shot(topen + 0.20, tt + 0.16, ((-2.45, 2.78, -0.55), (-2.20, 2.80, -0.70)), f.mix(f.A("head", r=0.3), lambda t: hat, 0.38), (46, 42), "a")
    # off the car, and she is waiting
    e = a.pt("hips", (0, 0, 0), te)
    f.shot(tt + 0.16, tl + 0.10, ((2.55, 0.55, -7.65), (2.25, 0.60, -7.95)), f.mix(f.A("chest", r=0.3), lambda t: v3(0, 1.4, -2.9), 0.16), (52, 48), "a")
    f.shot(tl + 0.10, f.T, (v3(e[0] - 0.65, 0.62, e[2] - 2.75), v3(e[0] - 0.80, 0.82, e[2] - 4.35)), f.mix(f.A("chest", (0, 0.05, 0), 0.4), lambda t: mouth(t), 0.30), (48, 42), "a", hand=1.5, blur=0.7)
    f.flow(1.18, (t1 - 0.12, 0.75, 0.1, 0.06, 0.1), (tb - 0.20, 0.45, 0.10, 0.04, 0.08), (tb, 0.32, 0.06, 0.03, 0.12), (toff + 0.28, 0.50, 0.14, 0.12, 0.12), (te, 0.18, 0.06, 0.12, 0.34))
    f.ev(0.06, "bark", mouth(0.1)).ev(tj, "effort_a", f.eA(tj)).ev(t1, "roof", a.pt("foot_R", (0, 0, 0), t1), power=0.7).ev(t2, "roof", a.pt("foot_L", (0, 0, 0), t2), power=1.0).ev(tb - 0.34, "swing_a", end_of_chain(a), power=0.8)
    f.ev(tb - 0.20, "wrap", hat, (0, 1, -0.3), 0.9, 0.03).ev(tb - 0.10, "shout_a", f.eA(tb)).ev(tb - 0.02, "yank", a.pt("hand_R", (0, 0, 0), tb), power=0.8).ev(tb, "hatch", hat, (0, 1, 0), 0.9, 0.05).ev(topen, "open", hat, (0.2, 1, 0.5))
    hand = lambda t: a.pt("hand_L", (0, -0.09, 0), t)
    f.ev(topen + 0.32, "take", hand(topen + 0.3)).ev(tt + 0.08, "throw", hand(tt + 0.08), hat - hand(tt + 0.08)).ev(tt - 0.3, "bark", mouth(tt - 0.3))
    f.ev(toff - 0.02, "roof", a.pt("foot_L", (0, 0, 0), toff), power=0.6).ev(toff, "effort_a", f.eA(toff)).ev(tl, "land", a.pt("hips", (0, 0, 0), tl) * v3(1, 0, 1), power=1.2)
    f.ev(te, "boom", (0, 1.6, 0), (0, 0, -1), 1.0, 0.0).ev(te + 0.42, "bark", mouth(te + 0.4)).ev(te + 0.70, "bark", mouth(te + 0.7))
    f.steps(0.0, tj + 0.02).steps(te + 0.6)
    f.face(0.0, "a", "angry", tb - 0.2).face(tb - 0.2, "a", "shout", 0.45).face(tb + 0.3, "a", "angry", te - tb - 0.3).face(te, "a", "pain", 0.45).face(te + 0.6, "a", "angry", 1.4)
